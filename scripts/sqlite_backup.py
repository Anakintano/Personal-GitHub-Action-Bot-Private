#!/usr/bin/env python3
"""Create a consistent SQLite snapshot without modifying the source database."""
import argparse
import os
import sqlite3
from contextlib import closing
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="source SQLite database")
    parser.add_argument("destination", type=Path, help="new snapshot path")
    args = parser.parse_args()
    if not args.source.is_file():
        parser.error(f"source database does not exist: {args.source}")
    args.destination.parent.mkdir(parents=True, exist_ok=True)
    source_uri = args.source.resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(source_uri, uri=True)) as source:
        try:
            os.close(os.open(args.destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600))
        except FileExistsError:
            parser.error(f"destination already exists: {args.destination}")
        try:
            with closing(sqlite3.connect(args.destination)) as destination:
                source.backup(destination)
        except Exception:
            args.destination.unlink(missing_ok=True)
            raise


if __name__ == "__main__":
    main()
