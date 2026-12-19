"""Preview the rule hint for a CI log without contacting any service."""

import argparse
import sys
from pathlib import Path

from analyze import rules
from log_processor import trim_log


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", nargs="?", type=Path, help="log file (defaults to stdin)")
    args = parser.parse_args()
    raw = args.log.read_text(encoding="utf-8", errors="replace") if args.log else sys.stdin.read()
    evidence = trim_log(raw)
    hint = next((name for name, pattern in rules().items() if pattern.search(evidence)), None)
    print(hint or "No matching rule")


if __name__ == "__main__":
    main()
