"""Project settings. Secrets come from the environment and are never printed."""

import os
from collections.abc import Mapping
from dataclasses import dataclass, field

from dotenv import load_dotenv

SEARCH_TERMS = (
    "data analyst",
    "data scientist",
    "analytics engineer",
    "data engineer",
    "machine learning engineer",
    "AI engineer",
)


class MissingSettingError(RuntimeError):
    """A required environment variable is missing or blank."""


@dataclass(frozen=True)
class Settings:
    # repr=False keeps the key out of logs and tracebacks.
    reed_api_key: str = field(repr=False)


def load_settings(env: Mapping[str, str] | None = None) -> Settings:
    """Read settings from `env`, or from the process environment and .env file."""
    if env is None:
        load_dotenv()
        env = os.environ

    key = env.get("REED_API_KEY", "").strip()
    if not key:
        raise MissingSettingError("Missing REED_API_KEY. Copy .env.example to .env and fill it in.")
    return Settings(key)
