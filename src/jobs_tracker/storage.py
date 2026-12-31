"""Save one day's collection as Parquet files.

There is one adverts file and one summary file per UTC day. Running again on the same day replaces
the rows of a term only if the new result for it is at least as complete as the saved one.
"""

import json
import os
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path
from typing import Any

import duckdb

ADVERT_COLUMNS = {
    "collection_date": "DATE",
    "collected_at_utc": "TIMESTAMP",
    "search_term": "VARCHAR",
    "total_results": "BIGINT",
    "job_id": "BIGINT",
    "advert_json": "VARCHAR",
}
SUMMARY_COLUMNS = {
    "collection_date": "DATE",
    "collected_at_utc": "TIMESTAMP",
    "search_term": "VARCHAR",
    "total_results": "BIGINT",
    "rows_saved": "BIGINT",
    "pages_requested": "BIGINT",
    "status": "VARCHAR",
    "error": "VARCHAR",
}


def adverts_path(folder: Path, collected_at: datetime) -> Path:
    return folder / f"{collected_at.date().isoformat()}.parquet"


def summary_path(folder: Path, collected_at: datetime) -> Path:
    return folder / "runs" / f"{collected_at.date().isoformat()}.parquet"


# How complete a term's saved result is. A less complete one never replaces a more complete one.
NOTHING, PARTIAL, COMPLETE = 0, 1, 2


def has_job_id(advert: dict[str, Any]) -> bool:
    job_id = advert.get("jobId")
    return isinstance(job_id, int) and not isinstance(job_id, bool)


def to_json(advert: dict[str, Any]) -> str:
    """Keep every field and value. Non-English text stays readable."""
    text = json.dumps(advert, ensure_ascii=False)
    try:
        text.encode()
    except UnicodeEncodeError:  # half of an emoji, for example, cannot be stored as UTF-8
        text = json.dumps(advert)
    return text


def replace_terms(
    path: Path, columns: dict[str, str], rows: Sequence[tuple], terms: set[str]
) -> None:
    """Rewrite `path` with its rows for other terms, plus `rows` in place of those for `terms`.

    The new file is written beside the old one and then swapped in, so a failure part way through
    leaves the old file as it was.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    with duckdb.connect() as connection:
        schema = ", ".join(f"{name} {kind}" for name, kind in columns.items())
        connection.execute(f"CREATE TABLE day ({schema})")
        if path.exists():
            connection.execute(
                "INSERT INTO day BY NAME SELECT * FROM read_parquet(?) "
                "WHERE NOT list_contains(?::VARCHAR[], search_term)",
                [str(path), sorted(terms)],
            )
        if rows:
            # One list per column: much faster than inserting row by row.
            values = ", ".join(f"unnest(?::{kind}[])" for kind in columns.values())
            connection.execute(
                f"INSERT INTO day SELECT {values}",
                [list(column) for column in zip(*rows, strict=True)],
            )
        try:
            # zstd level 19 writes more slowly than the default, but the files are far smaller.
            connection.execute(
                "COPY day TO ? (FORMAT parquet, COMPRESSION zstd, COMPRESSION_LEVEL 19)",
                [str(temporary)],
            )
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)


def saved_completeness(path: Path) -> dict[str, int]:
    """How complete each term is, according to the summary file."""
    if not path.exists():
        return {}
    with duckdb.connect() as connection:
        found = connection.execute(
            "SELECT search_term, status, rows_saved FROM read_parquet(?)", [str(path)]
        ).fetchall()
    return {
        term: COMPLETE if status == "ok" else PARTIAL if rows_saved else NOTHING
        for term, status, rows_saved in found
    }
