from functools import partial

import httpx
import pytest

from jobs_tracker import cli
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
