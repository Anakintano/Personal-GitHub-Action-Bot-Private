#!/usr/bin/env python3
"""Summarize SQLite queue and analysis counts without printing stored content."""
import argparse
import sqlite3
from contextlib import closing
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path, help="path to the service SQLite database")
    args = parser.parse_args()
    if not args.database.is_file():
        parser.error(f"database does not exist: {args.database}")
    uri = args.database.resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        for table in ("analyses", "inbox", "latest_success"):
            if table not in tables:
                print(f"{table}: table missing")
                continue
            count = db.execute("SELECT COUNT(*) FROM \"" + table + "\"").fetchone()[0]
            print(f"{table}: {count} rows")
        if "analyses" in tables:
            for category, count in db.execute("SELECT COALESCE(category, '(pending)'), COUNT(*) FROM analyses GROUP BY category ORDER BY category"):
                print(f"category {category}: {count}")


if __name__ == "__main__":
    main()
