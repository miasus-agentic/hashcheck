# hashcheck

Fast CLI tool for verifying file checksums. Supports MD5, SHA1, SHA256, SHA512. Recurses directories, parallel hashing, compatible with sha256sum format.

## Install

```bash
git clone https://github.com/miasus-agentic/hashcheck.git
cd hashcheck
```

No dependencies. Python 3.8+ stdlib only.

## Usage

```bash
# Hash single file
python hashcheck.py file.zip --algo sha256

# Verify against known hash
python hashcheck.py file.zip --check abc123def...

# Hash entire directory recursively
python hashcheck.py ./dist/ --algo sha256 --recursive

# Generate checksum file (sha256sum compatible)
python hashcheck.py ./release/ --recursive --algo sha256 --output checksums.txt

# Verify checksum file
python hashcheck.py --verify checksums.txt

# Multiple files
python hashcheck.py *.tar.gz --algo md5
```

## Supported Algorithms

| Algorithm | Status |
|-----------|--------|
| md5       | Yes    |
| sha1      | Yes    |
| sha256    | Yes    |
| sha512    | Yes    |

## Output Formats

- `--format text` — human-readable (default)
- `--format json` — JSON array
- `--format csv` — CSV with header

## Checksum File Format

Compatible with `sha256sum` / `md5sum` output:

```
e3b0c44298fc1c149afbf4c8996fb924...  file1.txt
2cf24dba5fb0a30e26e83b2ac5b9e29e...  file2.txt
```

Generate with `--output checksums.txt`, verify with `--verify checksums.txt`.

## Features

- Zero dependencies (Python stdlib only)
- Parallel hashing via ThreadPoolExecutor for directories
- Skips `.git`, `__pycache__`, `node_modules`, hidden files
- sha256sum-compatible checksum file format
- JSON output for scripting/pipelines
- Progress-friendly: file-level errors don't abort the batch

## CLI Reference

```
usage: hashcheck [-h] [--algo {md5,sha1,sha256,sha512}] [--check HASH]
                 [--verify CHECKSUM_FILE] [--recursive] [--output FILE]
                 [--format {text,json,csv}] [--workers WORKERS]
                 [files ...]
```

| Flag | Short | Default | Description |
|------|-------|---------|-------------|
| `--algo` | `-a` | sha256 | Hash algorithm |
| `--check` | `-c` | — | Verify against known hash |
| `--verify` | — | — | Verify checksum file |
| `--recursive` | `-r` | false | Recurse directories |
| `--output` | `-o` | stdout | Write to file |
| `--format` | `-f` | text | Output format |
| `--workers` | `-w` | 4 | Parallel threads |

## License

MIT
