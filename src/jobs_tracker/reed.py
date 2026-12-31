"""Client for the Reed Jobseeker API search endpoint.

Error messages are built from fixed text and status codes only, never from the request, so the
API key and the auth header cannot reach a log or a traceback.
"""

import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import httpx

SEARCH_URL = "https://www.reed.co.uk/api/1.0/search"
PAGE_SIZE = 100  # Reed's maximum for resultsToTake
DEFAULT_MAX_PAGES = 2
TIMEOUT_SECONDS = 30.0
PAGE_DELAY_SECONDS = 1.0
RETRY_WAITS = (1, 2, 4)  # one retry after each wait
MAX_RETRY_AFTER_SECONDS = 60


class ReedError(RuntimeError):
    """A search failed. The message is safe to print and log."""


@dataclass(frozen=True)
class SearchResult:
    total_results: int  # how many adverts Reed says match, not how many we fetched
    adverts: list[dict[str, Any]]  # exactly as Reed sent them


def search(
    api_key: str,
    term: str,
    max_pages: int = DEFAULT_MAX_PAGES,
    *,
    page_delay: float = PAGE_DELAY_SECONDS,
    sleep: Callable[[float], None] = time.sleep,
    transport: httpx.BaseTransport | None = None,
) -> SearchResult:
    """Fetch up to `max_pages` pages of adverts for `term`.

    `sleep` and `transport` exist so that tests can run without waiting or using the network.
    """
    if max_pages < 1:
        raise ValueError("max_pages must be at least 1")

    adverts: list[dict[str, Any]] = []
    total_results = 0
    auth = httpx.BasicAuth(api_key, "")
    with httpx.Client(auth=auth, timeout=TIMEOUT_SECONDS, transport=transport) as client:
        for page in range(max_pages):
            if page:
                sleep(page_delay)
            params = {
                "keywords": term,
                "resultsToTake": PAGE_SIZE,
                "resultsToSkip": page * PAGE_SIZE,
            }
            total_results, results = _read_page(_get(client, params, sleep))
            adverts.extend(results)
            if len(results) < PAGE_SIZE:
                break
    return SearchResult(total_results, adverts)


def _get(
    client: httpx.Client, params: dict[str, str | int], sleep: Callable[[float], None]
) -> httpx.Response:
    """Request one page, retrying rate limits, server errors and connection failures."""
    for wait in (*RETRY_WAITS, None):  # None marks the last attempt
        response = None
        retry = True
        try:
            response = client.get(SEARCH_URL, params=params)
        except httpx.TransportError as error:  # includes timeouts
            problem = f"Could not reach Reed ({type(error).__name__})."
        except httpx.HTTPError as error:
            problem = f"The request to Reed failed ({type(error).__name__})."
            retry = False

        if response is not None:
            status = response.status_code
            if status == 200:
                return response
            problem = f"Reed returned HTTP {status}."
            if status in (401, 403):
                problem += " Check REED_API_KEY."
            retry = status == 429 or status >= 500

        if not retry or wait is None:
            break
        sleep(_retry_delay(response, wait))

    # The httpx error holds the request, and so the auth header. `from None` keeps it out.
    raise ReedError(problem) from None


def _retry_delay(response: httpx.Response | None, backoff: float) -> float:
    """Use Retry-After on a 429 if it is a whole number of seconds, otherwise the backoff."""
    if response is not None and response.status_code == 429:
        header = response.headers.get("Retry-After", "").strip()
        if header.isdecimal():
            return min(int(header), MAX_RETRY_AFTER_SECONDS)
    return backoff


def _read_page(response: httpx.Response) -> tuple[int, list[dict[str, Any]]]:
    """Return the total count and the adverts, refusing to guess if either is missing."""
    try:
        body = response.json()
    except ValueError:
        body = None

    if isinstance(body, dict):
        total = body.get("totalResults")
        results = body.get("results")
        if (
            isinstance(total, int)
            and isinstance(results, list)
            and all(isinstance(advert, dict) for advert in results)
        ):
            return total, results

    raise ReedError("Reed sent a response without the expected totalResults and results.") from None
