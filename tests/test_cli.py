from jobs_tracker import cli
from jobs_tracker.config import MissingSettingError, Settings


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
