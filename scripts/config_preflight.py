#!/usr/bin/env python3
"""Check required service environment settings without showing their values."""
import os
import sys


def main() -> int:
    required = ("GITHUB_APP_ID", "GITHUB_APP_BOT_LOGIN", "GITHUB_APP_PRIVATE_KEY", "GITHUB_WEBHOOK_SECRET", "GITHUB_INSTALLATION_IDS", "NVIDIA_API_KEY")
    missing = [name for name in required if not os.getenv(name, "").strip()]
    invalid = []
    app_id = os.getenv("GITHUB_APP_ID", "").strip()
    if app_id and (not app_id.isascii() or not app_id.isdecimal() or not app_id.strip("0")):
        invalid.append("GITHUB_APP_ID")
    raw_installations = os.getenv("GITHUB_INSTALLATION_IDS", "").strip()
    installations = [value.strip() for value in raw_installations.split(",") if value.strip()]
    if raw_installations and (not installations or any(
        not value.isascii() or not value.isdecimal() or value.startswith("0")
        for value in installations
    )):
        invalid.append("GITHUB_INSTALLATION_IDS")
    limit = os.getenv("DAILY_ANALYSIS_LIMIT", "20").strip()
    if not limit.isascii() or not limit.isdecimal() or len(limit) > 18:
        invalid.append("DAILY_ANALYSIS_LIMIT")
    if missing:
        print("Missing: " + ", ".join(missing))
    if invalid:
        print("Invalid: " + ", ".join(invalid))
    if not missing and not invalid:
        print("Required settings and numeric values are present")
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
