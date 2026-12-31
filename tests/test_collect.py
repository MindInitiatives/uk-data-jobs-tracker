"""All adverts here are invented. A mock transport stands in for Reed."""

import json
from datetime import UTC, date, datetime, timedelta, timezone
from functools import partial
from pathlib import Path

import duckdb
import httpx
import pytest

from jobs_tracker import collect as collect_module
from jobs_tracker import storage
from jobs_tracker.collect import collect
from jobs_tracker.config import SEARCH_TERMS
from jobs_tracker.reed import SearchResult, search

KEY = "invented-secret-key"
FIXTURE = json.loads((Path(__file__).parent / "fixtures" / "reed_search.json").read_text())
ADVERTS = FIXTURE["results"]
MORNING = datetime(2026, 1, 15, 8, 0, tzinfo=UTC)
EVENING = datetime(2026, 1, 15, 20, 0, tzinfo=UTC)
FAILING = "data engineer"


@pytest.fixture
def reed(monkeypatch):
    """Set what each term returns: a list of adverts, or an HTTP status to fail with."""
    replies: dict[str, list | int] = {term: ADVERTS for term in SEARCH_TERMS}

    def handle(request):
        reply = replies[request.url.params["keywords"]]
        if isinstance(reply, int):
            return httpx.Response(reply, text=request.headers["Authorization"])
        # ASCII escapes, so the fake can send text that is not valid UTF-8 once decoded.
        body = json.dumps({"totalResults": len(reply) + 10, "results": reply})
        return httpx.Response(200, content=body.encode("ascii"))

    transport = httpx.MockTransport(handle)
    fake = partial(search, transport=transport, sleep=lambda _: None)
    monkeypatch.setattr(collect_module, "search", fake)
    monkeypatch.setattr(collect_module.time, "sleep", lambda _: None)
    return replies


def read(path: Path) -> list[dict]:
    with duckdb.connect() as connection:
        cursor = connection.execute("SELECT * FROM read_parquet(?)", [str(path)])
        names = [column[0] for column in cursor.description]
        return [dict(zip(names, row, strict=True)) for row in cursor.fetchall()]


def by_term(path: Path) -> dict[str, dict]:
    return {row["search_term"]: row for row in read(path)}


def test_saves_every_row_under_every_term(reed, tmp_path):
    run = collect(KEY, 1, tmp_path, now=MORNING)
    rows = read(run.adverts_file)

    assert run.adverts_file == tmp_path / "2026-01-15.parquet"
    assert len(rows) == len(SEARCH_TERMS) * len(ADVERTS)
    assert [row["job_id"] for row in rows].count(1) == len(SEARCH_TERMS)
    assert rows[0]["collection_date"] == date(2026, 1, 15)
    assert rows[0]["collected_at_utc"] == datetime(2026, 1, 15, 8, 0)
    assert rows[0]["total_results"] == len(ADVERTS) + 10
    assert isinstance(rows[0]["job_id"], int)


def test_advert_json_reads_back_exactly(reed, tmp_path):
    odd = {
        "jobId": 99,
        "jobTitle": 'Analyste données, £ and 🚀 "quoted"\nnew line',
        "minimumSalary": None,
        "maximumSalary": 0,
        "aNewField": {"nested": [1, 2.5, True, ""]},
    }
    broken = {"jobId": 100, "jobDescription": "cut off \ud83d"}
    reed[SEARCH_TERMS[0]] = [*ADVERTS, odd, broken]

    run = collect(KEY, 1, tmp_path, now=MORNING)
    saved = [
        json.loads(row["advert_json"])
        for row in read(run.adverts_file)
        if row["search_term"] == SEARCH_TERMS[0]
    ]
    assert saved == [*ADVERTS, odd, broken]


def test_date_and_time_are_utc(reed, tmp_path):
    british_summer = timezone(timedelta(hours=1))
    run = collect(KEY, 1, tmp_path, now=datetime(2026, 7, 2, 0, 30, tzinfo=british_summer))
    assert run.adverts_file.name == "2026-07-01.parquet"
    assert read(run.adverts_file)[0]["collected_at_utc"] == datetime(2026, 7, 1, 23, 30)


def test_rerun_replaces_the_day_and_leaves_other_days_alone(reed, tmp_path):
    earlier = collect(KEY, 1, tmp_path, now=MORNING - timedelta(days=1))
    earlier_bytes = earlier.adverts_file.read_bytes()
    collect(KEY, 1, tmp_path, now=MORNING)
    reed[FAILING] = ADVERTS[:1]
    run = collect(KEY, 1, tmp_path, now=EVENING)

    rows = read(run.adverts_file)
    assert len(rows) == (len(SEARCH_TERMS) - 1) * len(ADVERTS) + 1
    assert {row["collected_at_utc"] for row in rows} == {datetime(2026, 1, 15, 20, 0)}
    assert len(read(run.summary_file)) == len(SEARCH_TERMS)
    assert earlier.adverts_file.read_bytes() == earlier_bytes


def test_a_failed_term_does_not_stop_the_others(reed, tmp_path):
    reed[FAILING] = 500
    run = collect(KEY, 3, tmp_path, now=MORNING)

    assert [o.term for o in run.outcomes if not o.ok] == [FAILING]
    assert FAILING not in by_term(run.adverts_file)
    assert len(read(run.adverts_file)) == (len(SEARCH_TERMS) - 1) * len(ADVERTS)

    summary = by_term(run.summary_file)
    assert run.summary_file == tmp_path / "runs" / "2026-01-15.parquet"
    assert len(summary) == len(SEARCH_TERMS)
    assert summary[FAILING]["status"] == "failed"
    assert summary[FAILING]["rows_saved"] == 0
    assert summary[FAILING]["total_results"] is None
    assert summary[FAILING]["error"] == "Reed returned HTTP 500."
    assert summary[FAILING]["pages_requested"] == 3
    assert summary[SEARCH_TERMS[0]]["status"] == "ok"
    assert summary[SEARCH_TERMS[0]]["rows_saved"] == len(ADVERTS)
    assert summary[SEARCH_TERMS[0]]["error"] is None


def test_a_failure_on_rerun_keeps_the_earlier_success(reed, tmp_path):
    collect(KEY, 1, tmp_path, now=MORNING)
    reed[FAILING] = 500
    run = collect(KEY, 1, tmp_path, now=EVENING)

    kept = [row for row in read(run.adverts_file) if row["search_term"] == FAILING]
    assert len(kept) == len(ADVERTS)
    assert kept[0]["collected_at_utc"] == datetime(2026, 1, 15, 8, 0)
    assert by_term(run.summary_file)[FAILING]["status"] == "ok"
    assert by_term(run.summary_file)[FAILING]["collected_at_utc"] == datetime(2026, 1, 15, 8, 0)
    assert [o.term for o in run.outcomes if not o.ok] == [FAILING]  # still reported


def test_a_success_on_rerun_replaces_the_earlier_failure(reed, tmp_path):
    reed[FAILING] = 500
    collect(KEY, 1, tmp_path, now=MORNING)
    reed[FAILING] = ADVERTS
    run = collect(KEY, 1, tmp_path, now=EVENING)

    assert by_term(run.summary_file)[FAILING]["status"] == "ok"
    assert by_term(run.summary_file)[FAILING]["error"] is None
    assert len(read(run.adverts_file)) == len(SEARCH_TERMS) * len(ADVERTS)


def test_every_term_failing_writes_only_the_summary(reed, tmp_path):
    for term in SEARCH_TERMS:
        reed[term] = 401
    run = collect(KEY, 1, tmp_path, now=MORNING)

    assert run.adverts_file is None
    assert not (tmp_path / "2026-01-15.parquet").exists()
    assert {row["status"] for row in read(run.summary_file)} == {"failed"}
    assert all(KEY not in str(row) and "Basic " not in str(row) for row in read(run.summary_file))


def test_a_term_with_no_adverts_is_recorded(reed, tmp_path):
    collect(KEY, 1, tmp_path, now=MORNING)
    for term in SEARCH_TERMS:
        reed[term] = []
    run = collect(KEY, 1, tmp_path, now=EVENING)

    assert read(run.adverts_file) == []
    summary = by_term(run.summary_file)[FAILING]
    assert (summary["status"], summary["rows_saved"], summary["total_results"]) == ("ok", 0, 10)


@pytest.mark.parametrize("bad", [{}, {"jobId": None}, {"jobId": "7"}, {"jobId": True}])
def test_an_advert_without_a_job_id_fails_its_term(reed, tmp_path, bad):
    reed[FAILING] = [*ADVERTS, bad]
    run = collect(KEY, 1, tmp_path, now=MORNING)

    assert FAILING not in by_term(run.adverts_file)
    assert by_term(run.summary_file)[FAILING]["error"] == "An advert had no whole-number jobId."


@pytest.mark.parametrize("name", ["2026-01-15.parquet", "runs/2026-01-15.parquet"])
def test_an_interrupted_write_leaves_the_old_file(reed, tmp_path, monkeypatch, name):
    collect(KEY, 1, tmp_path, now=MORNING)
    target = tmp_path / name
    before = target.read_bytes()
    real_replace = storage.os.replace

    def fail_for_target(source, destination):
        if Path(destination) == target:
            raise OSError("disk full")
        real_replace(source, destination)

    monkeypatch.setattr(storage.os, "replace", fail_for_target)
    with pytest.raises(OSError):
        collect(KEY, 1, tmp_path, now=EVENING)

    assert target.read_bytes() == before
    assert list(tmp_path.rglob("*.tmp")) == []


def numbered(count):
    return [{"jobId": number} for number in range(count)]


def test_reaching_the_page_limit_fails_the_term_but_saves_its_rows(reed, tmp_path):
    reed[FAILING] = numbered(100)  # the fake reports 110 results
    run = collect(KEY, 1, tmp_path, now=MORNING)

    outcome = next(o for o in run.outcomes if o.term == FAILING)
    assert not outcome.ok
    summary = by_term(run.summary_file)[FAILING]
    assert summary["status"] == "failed"
    assert (summary["rows_saved"], summary["total_results"]) == (100, 110)
    assert summary["error"].startswith("Reached the page limit: fetched 100 of 110 results.")
    assert sum(row["search_term"] == FAILING for row in read(run.adverts_file)) == 100


def test_a_short_page_below_the_total_is_not_the_page_limit(reed, tmp_path):
    reed[FAILING] = numbered(99)  # fewer than a full page, though the fake reports 109
    run = collect(KEY, 1, tmp_path, now=MORNING)
    assert all(o.ok for o in run.outcomes)


def test_a_full_last_page_that_reaches_the_total_is_ok(monkeypatch, reed, tmp_path):
    result = SearchResult(total_results=100, adverts=numbered(100))
    monkeypatch.setattr(collect_module, "search", lambda *args: result)
    run = collect(KEY, 1, tmp_path, now=MORNING)
    assert all(o.ok for o in run.outcomes)


@pytest.mark.parametrize(
    ("first", "second", "status", "rows"),
    [
        (ADVERTS, numbered(100), "ok", len(ADVERTS)),  # capped does not replace complete
        (numbered(100), 500, "failed", 100),  # an error does not replace capped
        (numbered(100), ADVERTS, "ok", len(ADVERTS)),  # complete replaces capped
        (500, numbered(100), "failed", 100),  # capped replaces an error
    ],
)
def test_a_rerun_never_replaces_a_fuller_result(reed, tmp_path, first, second, status, rows):
    reed[FAILING] = first
    collect(KEY, 1, tmp_path, now=MORNING)
    reed[FAILING] = second
    run = collect(KEY, 1, tmp_path, now=EVENING)

    summary = by_term(tmp_path / "runs" / "2026-01-15.parquet")[FAILING]
    assert (summary["status"], summary["rows_saved"]) == (status, rows)
    saved = read(tmp_path / "2026-01-15.parquet")
    assert sum(row["search_term"] == FAILING for row in saved) == rows
    assert run.summary_file.exists()


def test_files_are_compressed_with_zstd(reed, tmp_path):
    run = collect(KEY, 1, tmp_path, now=MORNING)
    for path in (run.adverts_file, run.summary_file):
        with duckdb.connect() as connection:
            codecs = connection.execute(
                "SELECT DISTINCT compression FROM parquet_metadata(?)", [str(path)]
            ).fetchall()
        assert codecs == [("ZSTD",)]
