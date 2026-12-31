import pytest

from jobs_tracker.config import SEARCH_TERMS, MissingSettingError, load_settings


def test_loads_the_key():
    assert load_settings({"REED_API_KEY": " key "}).reed_api_key == "key"


def test_names_the_missing_key():
    with pytest.raises(MissingSettingError, match="Missing REED_API_KEY"):
        load_settings({"REED_API_KEY": " "})


def test_key_stays_out_of_repr():
    assert "my-key" not in repr(load_settings({"REED_API_KEY": "my-key"}))


def test_search_terms_are_unique():
    assert len(SEARCH_TERMS) == len(set(SEARCH_TERMS)) == 6
