#!/usr/bin/env python3
"""
hashcheck - Fast file checksum CLI tool.

Supports MD5, SHA1, SHA256, SHA512.
Recurses directories, parallel hashing, checksum file generation/verification.
"""

import argparse
import hashlib
import json
import csv
import os
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from io import StringIO

ALGORITHMS = {
    "md5": hashlib.md5,
    "sha1": hashlib.sha1,
    "sha256": hashlib.sha256,
    "sha512": hashlib.sha512,
}

SKIP_DIRS = {".git", "__pycache__", "node_modules", ".svn", ".hg"}
CHUNK_SIZE = 65536  # 64KB


def hash_file(filepath: str, algo: str) -> tuple[str, str]:
    """Hash a single file. Returns (filepath, hex_digest)."""
    h = ALGORITHMS[algo]()
    try:
        with open(filepath, "rb") as f:
            while True:
                chunk = f.read(CHUNK_SIZE)
                if not chunk:
                    break
                h.update(chunk)
        return (filepath, h.hexdigest())
    except (PermissionError, OSError) as e:
        return (filepath, f"ERROR: {e}")


def collect_files(targets: list[str], recursive: bool) -> list[str]:
    """Expand targets into file list, respecting recursion and skip dirs."""
    files = []
    for target in targets:
        p = Path(target)
        if p.is_file():
            files.append(str(p))
        elif p.is_dir() and recursive:
            for root, dirs, filenames in os.walk(p):
                dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not d.startswith(".")]
                for fn in filenames:
                    fp = os.path.join(root, fn)
                    if os.path.isfile(fp) and not fn.startswith("."):
                        files.append(fp)
        elif p.is_dir():
            print(f"Skipping directory {target} (use --recursive)", file=sys.stderr)
        else:
            print(f"Not found: {target}", file=sys.stderr)
    return sorted(files)


def format_output(results: list[tuple[str, str]], fmt: str, algo: str) -> str:
    """Format results as text, JSON, or CSV."""
    if fmt == "json":
        return json.dumps(
            [{"file": f, "algo": algo, "hash": h} for f, h in results],
            indent=2,
        )
    elif fmt == "csv":
        buf = StringIO()
        w = csv.writer(buf)
        w.writerow(["file", "algorithm", "hash"])
        for f, h in results:
            w.writerow([f, algo, h])
        return buf.getvalue().strip()
    else:
        lines = []
        for f, h in results:
            lines.append(f"{h}  {f}")
        return "\n".join(lines)


def generate_checksum_file(results: list[tuple[str, str]], algo: str) -> str:
    """Generate sha256sum-compatible checksum file."""
    lines = []
    for f, h in results:
        basename = os.path.basename(f)
        lines.append(f"{h}  {basename}")
    return "\n".join(lines) + "\n"


def verify_checksum_file(checksum_path: str, algo: str) -> list[tuple[str, bool, str]]:
    """Verify files against a checksum file. Returns [(file, match, expected|actual)]."""
    results = []
    base_dir = os.path.dirname(os.path.abspath(checksum_path))

    with open(checksum_path, "r") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split(None, 1)
            if len(parts) != 2:
                continue
            expected_hash, filename = parts
            filepath = os.path.join(base_dir, filename)
            if not os.path.exists(filepath):
                results.append((filename, False, f"FILE NOT FOUND"))
                continue
            _, actual = hash_file(filepath, algo)
            match = actual == expected_hash
            if match:
                results.append((filename, True, "OK"))
            else:
                results.append((filename, False, f"MISMATCH expected={expected_hash[:16]}... got={actual[:16]}..."))
    return results


def main():
    parser = argparse.ArgumentParser(
        prog="hashcheck",
        description="Fast file checksum tool. Supports MD5, SHA1, SHA256, SHA512.",
    )
    parser.add_argument("files", nargs="*", help="Files or directories to hash")
    parser.add_argument("--algo", "-a", choices=list(ALGORITHMS.keys()), default="sha256",
                        help="Hash algorithm (default: sha256)")
    parser.add_argument("--check", "-c", metavar="HASH",
                        help="Verify file(s) against this hash")
    parser.add_argument("--verify", metavar="CHECKSUM_FILE",
                        help="Verify files listed in a checksum file")
    parser.add_argument("--recursive", "-r", action="store_true",
                        help="Recurse into directories")
    parser.add_argument("--output", "-o", metavar="FILE",
                        help="Write output to file instead of stdout")
    parser.add_argument("--format", "-f", choices=["text", "json", "csv"], default="text",
                        help="Output format (default: text)")
    parser.add_argument("--workers", "-w", type=int, default=4,
                        help="Parallel workers for directory hashing (default: 4)")

    args = parser.parse_args()

    # Verify mode
    if args.verify:
        if not os.path.exists(args.verify):
            print(f"Checksum file not found: {args.verify}", file=sys.stderr)
            sys.exit(1)
        results = verify_checksum_file(args.verify, args.algo)
        all_ok = True
        for filename, match, detail in results:
            status = "OK" if match else "FAIL"
            print(f"{status}  {filename}  {detail}" if not match else f"{status}  {filename}")
            if not match:
                all_ok = False
        sys.exit(0 if all_ok else 1)

    # Check mode (verify against known hash)
    if args.check:
        if not args.files:
            print("No files specified", file=sys.stderr)
            sys.exit(1)
        all_ok = True
        for fp in args.files:
            if not os.path.exists(fp):
                print(f"Not found: {fp}", file=sys.stderr)
                all_ok = False
                continue
            _, digest = hash_file(fp, args.algo)
            match = digest.lower() == args.check.lower()
            status = "OK" if match else "FAIL"
            print(f"{status}  {fp}")
            if not match:
                print(f"  expected: {args.check}")
                print(f"  got:      {digest}")
                all_ok = False
        sys.exit(0 if all_ok else 1)

    # Hash mode
    if not args.files:
        parser.print_help()
        sys.exit(1)

    files = collect_files(args.files, args.recursive)
    if not files:
        print("No files found", file=sys.stderr)
        sys.exit(1)

    # Parallel hashing
    results = []
    if len(files) > 1 and args.workers > 1:
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            futures = {pool.submit(hash_file, f, args.algo): f for f in files}
            for future in as_completed(futures):
                results.append(future.result())
        results.sort(key=lambda x: x[0])
    else:
        for f in files:
            results.append(hash_file(f, args.algo))

    output = format_output(results, args.format, args.algo)

    if args.output:
        with open(args.output, "w") as f:
            f.write(output + "\n")
        print(f"Written to {args.output}", file=sys.stderr)
    else:
        print(output)


if __name__ == "__main__":
    main()
