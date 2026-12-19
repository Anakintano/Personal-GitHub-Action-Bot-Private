#!/usr/bin/env python3
"""Run SQLite quick_check without displaying stored database content."""
import argparse
import sqlite3
from contextlib import closing
from pathlib import Path
import sys


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    args = parser.parse_args()
    if not args.database.is_file():
        parser.error(f"database does not exist: {args.database}")
    uri = args.database.resolve().as_uri() + "?mode=ro"
    try:
        with closing(sqlite3.connect(uri, uri=True)) as db:
            results = [row[0] for row in db.execute("PRAGMA quick_check")]
    except sqlite3.DatabaseError as error:
        print(f"SQLite check could not complete ({type(error).__name__})", file=sys.stderr)
        return 2
    if results == ["ok"]:
        print("SQLite quick_check: ok")
        return 0
    print(f"SQLite quick_check: {len(results)} integrity issue(s)")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
