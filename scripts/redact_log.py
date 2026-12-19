#!/usr/bin/env python3
"""Redact and trim a CI log using the same pipeline as the service."""
import argparse
import sys
from pathlib import Path

from log_processor import trim_log


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", nargs="?", type=Path, help="log file (defaults to stdin)")
    parser.add_argument("--max-bytes", type=int, default=24_000, help="output budget (default: 24000)")
    args = parser.parse_args()
    if args.max_bytes < 1:
        parser.error("--max-bytes must be positive")
    text = args.log.read_text(encoding="utf-8", errors="replace") if args.log else sys.stdin.read()
    sys.stdout.write(trim_log(text, max_bytes=args.max_bytes))


if __name__ == "__main__":
    main()
