"""Command line entry point."""

import argparse
import sys
from pathlib import Path

from jobs_tracker.collect import collect
from jobs_tracker.config import SEARCH_TERMS, MissingSettingError, load_settings
from jobs_tracker.reed import DEFAULT_MAX_PAGES, ReedError, search

PREVIEW_LINES = 5
DEFAULT_OUTPUT = Path("data/raw")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="jobs-tracker")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("check", help="confirm that the Reed API key is set")
    fetch = commands.add_parser("fetch", help="fetch adverts for one search term, saving nothing")
    fetch.add_argument("term", help='search term, for example "data analyst"')
    fetch.add_argument(
        "--pages",
        type=_positive_int,
        default=DEFAULT_MAX_PAGES,
        help="most pages of 100 adverts to fetch (default: %(default)s)",
    )
    collect_all = commands.add_parser("collect", help="save the adverts for every search term")
    collect_all.add_argument(
        "--pages",
        type=_positive_int,
        required=True,
        help="most pages of 100 adverts to fetch for each term",
    )
    collect_all.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="folder for the Parquet files (default: %(default)s)",
    )
    args = parser.parse_args(argv)

    try:
        settings = load_settings()
    except MissingSettingError as error:
        print(error, file=sys.stderr)
        return 1

    if args.command == "check":
        print(f"Reed API key is set. {len(SEARCH_TERMS)} search terms configured.")
        return 0
    if args.command == "collect":
        return _collect(settings.reed_api_key, args.pages, args.output)
    return _fetch(settings.reed_api_key, args.term, args.pages)


def _fetch(api_key: str, term: str, pages: int) -> int:
    try:
        result = search(api_key, term, pages)
    except ReedError as error:
        print(error, file=sys.stderr)
        return 1

    print(f"Total results: {result.total_results}")
    print(f"Fetched: {len(result.adverts)}")
    for advert in result.adverts[:PREVIEW_LINES]:
        fields = ("jobTitle", "employerName", "locationName")
        print(" | ".join(str(advert.get(name) or "(not given)") for name in fields))
    return 0


def _collect(api_key: str, pages: int, output: Path) -> int:
    run = collect(api_key, pages, output)
    for outcome in run.outcomes:
        if outcome.ok:
            print(f"{outcome.term}: {len(outcome.adverts)} rows, {outcome.total_results} results")
        else:
            print(f"{outcome.term}: FAILED. {outcome.error}", file=sys.stderr)

    if run.adverts_file:
        print(f"Adverts file: {run.adverts_file}")
    else:
        print("Adverts file not changed: nothing new to save.", file=sys.stderr)
    print(f"Summary file: {run.summary_file}")

    failed = [outcome.term for outcome in run.outcomes if not outcome.ok]
    if failed:
        print(f"Failed terms: {', '.join(failed)}", file=sys.stderr)
        return 1
    return 0


def _positive_int(text: str) -> int:
    number = int(text)
    if number < 1:
        raise argparse.ArgumentTypeError("must be at least 1")
    return number


if __name__ == "__main__":
    raise SystemExit(main())
