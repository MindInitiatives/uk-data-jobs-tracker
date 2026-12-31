from functools import partial

import httpx
import pytest

from jobs_tracker import cli
from jobs_tracker import collect as collect_module
from jobs_tracker.config import MissingSettingError, Settings
from jobs_tracker.reed import search


def test_check_passes_without_printing_keys(monkeypatch, capsys):
    monkeypatch.setattr(cli, "load_settings", lambda: Settings("my-key"))
    assert cli.main(["check"]) == 0
    output = capsys.readouterr().out
    assert "key is set" in output
    assert "my-key" not in output


def test_check_fails_when_a_key_is_missing(monkeypatch, capsys):
    def fail():
        raise MissingSettingError("Missing REED_API_KEY.")

    monkeypatch.setattr(cli, "load_settings", fail)
    assert cli.main(["check"]) == 1
    assert "Missing REED_API_KEY" in capsys.readouterr().err


def use_fake_reed(monkeypatch, handler):
    """Run the real client against a mock transport, with an invented key."""
    monkeypatch.setattr(cli, "load_settings", lambda: Settings("my-key"))
    fake = partial(search, transport=httpx.MockTransport(handler), sleep=lambda _: None)
    monkeypatch.setattr(cli, "search", fake)


def use_fake_collection(monkeypatch, handler):
    monkeypatch.setattr(cli, "load_settings", lambda: Settings("my-key"))
    fake = partial(search, transport=httpx.MockTransport(handler), sleep=lambda _: None)
    monkeypatch.setattr(collect_module, "search", fake)
    monkeypatch.setattr(collect_module.time, "sleep", lambda _: None)


def test_fetch_prints_counts_and_five_adverts_and_saves_nothing(monkeypatch, capsys, tmp_path):
    adverts = [
        {"jobTitle": f"Role {n}", "employerName": f"Employer {n}", "locationName": "Testford"}
        for n in range(7)
    ]
    del adverts[1]["employerName"]
    body = {"totalResults": 1234, "results": adverts}
    use_fake_reed(monkeypatch, lambda request: httpx.Response(200, json=body))
    monkeypatch.chdir(tmp_path)

    assert cli.main(["fetch", "data analyst", "--pages", "1"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[:3] == [
        "Total results: 1234",
        "Fetched: 7",
        "Role 0 | Employer 0 | Testford",
    ]
    assert lines[3] == "Role 1 | (not given) | Testford"
    assert len(lines) == 7
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("failure", ["http", "connection"])
def test_fetch_failure_does_not_print_the_key(monkeypatch, capsys, failure):
    def handler(request):
        header = request.headers["Authorization"]
        if failure == "connection":
            raise httpx.ConnectError(header, request=request)
        return httpx.Response(401, text=header)

    use_fake_reed(monkeypatch, handler)
    assert cli.main(["fetch", "data analyst"]) == 1
    output = capsys.readouterr()
    shown = output.out + output.err
    assert "Reed" in output.err
    assert "my-key" not in shown
    assert "Basic " not in shown


def test_fetch_rejects_a_page_limit_below_one(capsys):
    with pytest.raises(SystemExit):
        cli.main(["fetch", "data analyst", "--pages", "0"])
    assert "must be at least 1" in capsys.readouterr().err


def test_collect_prints_a_summary(monkeypatch, capsys, tmp_path):
    advert = {"jobId": 1}
    body = {"totalResults": 40, "results": [advert]}
    use_fake_collection(monkeypatch, lambda request: httpx.Response(200, json=body))

    assert cli.main(["collect", "--pages", "1", "--output", str(tmp_path)]) == 0
    output = capsys.readouterr().out
    assert "data analyst: 1 rows, 40 results" in output
    assert f"Adverts file: {tmp_path}" in output
    assert f"Summary file: {tmp_path / 'runs'}" in output


def test_collect_reports_failed_terms_without_the_key(monkeypatch, capsys, tmp_path):
    def handler(request):
        if request.url.params["keywords"] == "AI engineer":
            return httpx.Response(401, text=request.headers["Authorization"])
        return httpx.Response(200, json={"totalResults": 0, "results": []})

    use_fake_collection(monkeypatch, handler)

    assert cli.main(["collect", "--pages", "1", "--output", str(tmp_path)]) == 1
    output = capsys.readouterr()
    assert "Failed terms: AI engineer" in output.err
    assert "my-key" not in output.out + output.err
    assert "Basic " not in output.out + output.err


def test_collect_saves_to_data_raw_by_default(monkeypatch, tmp_path):
    body = {"totalResults": 0, "results": []}
    use_fake_collection(monkeypatch, lambda request: httpx.Response(200, json=body))
    monkeypatch.chdir(tmp_path)

    assert cli.main(["collect", "--pages", "1"]) == 0
    assert len(list((tmp_path / "data" / "raw").glob("*.parquet"))) == 1


def test_collect_requires_a_page_limit(capsys):
    with pytest.raises(SystemExit):
        cli.main(["collect"])
    assert "--pages" in capsys.readouterr().err
