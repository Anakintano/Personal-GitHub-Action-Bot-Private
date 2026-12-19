#!/usr/bin/env python3
"""Preview or clear old stored log excerpts while retaining analysis records."""
import argparse
import sqlite3
from contextlib import closing
from datetime import date
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path, help="existing service SQLite database")
    parser.add_argument("cutoff", help="UTC date; clear excerpts charged before this date")
    parser.add_argument("--apply", action="store_true", help="clear matching excerpts")
    args = parser.parse_args()
    try:
        cutoff = date.fromisoformat(args.cutoff).isoformat()
    except ValueError:
        parser.error("cutoff must be a YYYY-MM-DD date")
    if not args.database.is_file():
        parser.error(f"database does not exist: {args.database}")
    mode = "rw" if args.apply else "ro"
    uri = args.database.resolve().as_uri() + f"?mode={mode}"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        if args.apply:
            db.execute("BEGIN IMMEDIATE")
        count = db.execute(
            "SELECT COUNT(*) FROM analyses WHERE trimmed_log IS NOT NULL AND charged_day IS NOT NULL AND charged_day < ?",
            (cutoff,),
        ).fetchone()[0]
        if args.apply:
            db.execute(
                "UPDATE analyses SET trimmed_log = NULL WHERE trimmed_log IS NOT NULL AND charged_day IS NOT NULL AND charged_day < ?",
                (cutoff,),
            )
            db.commit()
    action = "Cleared" if args.apply else "Would clear"
    print(f"{action} log excerpts: {count}")


if __name__ == "__main__":
    main()
