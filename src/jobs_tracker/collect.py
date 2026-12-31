"""Collect every search term and save the results."""

import time
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from jobs_tracker import storage
from jobs_tracker.config import SEARCH_TERMS
from jobs_tracker.reed import ReedError, search

TERM_DELAY_SECONDS = 1.0


@dataclass(frozen=True)
class TermOutcome:
    term: str
    total_results: int | None = None  # None if the term failed
    adverts: list[dict[str, Any]] = field(default_factory=list)
    error: str | None = None  # safe to print and save: never built from the request

    @property
    def ok(self) -> bool:
        return self.error is None


@dataclass(frozen=True)
class CollectionRun:
    outcomes: list[TermOutcome]
    adverts_file: Path | None  # None if every term failed, so the file was left alone
    summary_file: Path


def collect(api_key: str, pages: int, folder: Path, now: datetime | None = None) -> CollectionRun:
    """Search each term, then save the adverts and a summary of the run under `folder`."""
    # One timestamp per run, stored without a zone and always UTC.
    collected_at = (now or datetime.now(UTC)).astimezone(UTC).replace(tzinfo=None)

    outcomes = []
    for number, term in enumerate(SEARCH_TERMS):
        if number:
            time.sleep(TERM_DELAY_SECONDS)
        outcomes.append(_search_term(api_key, term, pages))

    adverts_file = _save_adverts(folder, collected_at, outcomes)
    summary_file = _save_summary(folder, collected_at, outcomes, pages)
    return CollectionRun(outcomes, adverts_file, summary_file)


def _search_term(api_key: str, term: str, pages: int) -> TermOutcome:
    try:
        result = search(api_key, term, pages)
    except ReedError as error:
        return TermOutcome(term, error=str(error))
    if not all(storage.has_job_id(advert) for advert in result.adverts):
        return TermOutcome(term, error="An advert had no whole-number jobId.")
    return TermOutcome(term, result.total_results, result.adverts)


def _save_adverts(folder: Path, collected_at: datetime, outcomes: list[TermOutcome]) -> Path | None:
    succeeded = [outcome for outcome in outcomes if outcome.ok]
    if not succeeded:
        return None
    rows = [
        (
            collected_at.date(),
            collected_at,
            outcome.term,
            outcome.total_results,
            advert["jobId"],
            storage.to_json(advert),
        )
        for outcome in succeeded
        for advert in outcome.adverts
    ]
    path = storage.adverts_path(folder, collected_at)
    storage.replace_terms(path, storage.ADVERT_COLUMNS, rows, {o.term for o in succeeded})
    return path


def _save_summary(
    folder: Path, collected_at: datetime, outcomes: list[TermOutcome], pages: int
) -> Path:
    path = storage.summary_path(folder, collected_at)
    # A failure must not overwrite an earlier success: its adverts are still in the adverts file.
    already_ok = storage.terms_saved_ok(path)
    recorded = [o for o in outcomes if o.ok or o.term not in already_ok]
    rows = [
        (
            collected_at.date(),
            collected_at,
            o.term,
            o.total_results,
            len(o.adverts),
            pages,
            "ok" if o.ok else "failed",
            o.error,
        )
        for o in recorded
    ]
    storage.replace_terms(path, storage.SUMMARY_COLUMNS, rows, {o.term for o in recorded})
    return path
