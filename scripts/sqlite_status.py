#!/usr/bin/env python3
"""Summarize SQLite queue and analysis counts without printing stored content."""
import argparse
import json
import sqlite3
from contextlib import closing
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path, help="path to the service SQLite database")
    parser.add_argument("--json", action="store_true", help="print machine-readable JSON")
    args = parser.parse_args()
    if not args.database.is_file():
        parser.error(f"database does not exist: {args.database}")
    uri = args.database.resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        result = {}
        for table in ("analyses", "inbox", "latest_success"):
            result[table] = db.execute('SELECT COUNT(*) FROM "' + table + '"').fetchone()[0] if table in tables else None
        result["categories"] = dict(db.execute("SELECT COALESCE(category, '(pending)'), COUNT(*) FROM analyses GROUP BY category ORDER BY category")) if "analyses" in tables else {}
    if args.json:
        print(json.dumps(result, sort_keys=True))
    else:
        for table, count in result.items():
            if table == "categories":
                for category, category_count in count.items():
                    print(f"category {category}: {category_count}")
            else:
                print(f"{table}: {count} rows" if count is not None else f"{table}: table missing")


if __name__ == "__main__":
    main()
