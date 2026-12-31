"""Command line entry point."""

import argparse
import sys

from jobs_tracker.config import SEARCH_TERMS, MissingSettingError, load_settings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="jobs-tracker")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("check", help="confirm that the Reed API key is set")
    parser.parse_args(argv)

    try:
        load_settings()
    except MissingSettingError as error:
        print(error, file=sys.stderr)
        return 1
    print(f"Reed API key is set. {len(SEARCH_TERMS)} search terms configured.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
