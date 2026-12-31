"""All adverts here are invented. A mock transport stands in for Reed."""

import base64
import json
import logging
import traceback
from pathlib import Path

import httpx
import pytest

from jobs_tracker.reed import ReedError, search

KEY = "invented-secret-key"
ENCODED_KEY = base64.b64encode(f"{KEY}:".encode()).decode()
FIXTURE = json.loads((Path(__file__).parent / "fixtures" / "reed_search.json").read_text())


def page(count: int, total: int = 1000) -> httpx.Response:
    adverts = [{"jobId": number} for number in range(count)]
    return httpx.Response(200, json={"totalResults": total, "results": adverts})


class FakeReed:
    """Answer each request with the next reply, and record the requests and waits."""

    def __init__(self, *replies):
        self.replies = list(replies)
        self.requests: list[httpx.Request] = []
        self.waits: list[float] = []

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        reply = self.replies.pop(0)
        if isinstance(reply, type):  # an httpx error class to raise
            raise reply(
                f"failed with Authorization: {request.headers['Authorization']}", request=request
            )
        return reply

    def search(self, **options):
        options.setdefault("sleep", self.waits.append)
        transport = httpx.MockTransport(self.handle)
        return search(KEY, "data analyst", transport=transport, **options)


def test_sends_the_key_as_the_username_with_an_empty_password():
    reed = FakeReed(page(1))
    reed.search()
    assert reed.requests[0].headers["Authorization"] == f"Basic {ENCODED_KEY}"


def test_requests_the_search_endpoint_with_paging_parameters():
    reed = FakeReed(page(100), page(100))
    reed.search()
    first, second = (request.url for request in reed.requests)
    assert first.copy_with(query=None) == "https://www.reed.co.uk/api/1.0/search"
    assert dict(first.params) == {
        "keywords": "data analyst",
        "resultsToTake": "100",
        "resultsToSkip": "0",
    }
    assert second.params["resultsToSkip"] == "100"


def test_stops_at_two_pages_by_default_and_reports_the_total():
    reed = FakeReed(page(100), page(100))
    result = reed.search()
    assert len(reed.requests) == 2
    assert len(result.adverts) == 200
    assert result.total_results == 1000


def test_page_limit_is_configurable():
    reed = FakeReed(page(100), page(100), page(100))
    assert len(reed.search(max_pages=3).adverts) == 300


@pytest.mark.parametrize("last_page_size", [0, 99])
def test_stops_early_when_a_page_is_not_full(last_page_size):
    reed = FakeReed(page(100), page(last_page_size))
    result = reed.search(max_pages=5)
    assert len(reed.requests) == 2
    assert len(result.adverts) == 100 + last_page_size


def test_page_limit_must_be_at_least_one():
    with pytest.raises(ValueError):
        FakeReed().search(max_pages=0)


def test_waits_between_pages_but_not_before_or_after():
    reed = FakeReed(page(100), page(100), page(1))
    reed.search(max_pages=3)
    assert reed.waits == [1.0, 1.0]


def test_page_delay_is_configurable():
    reed = FakeReed(page(100), page(1))
    reed.search(page_delay=0.25)
    assert reed.waits == [0.25]


def test_adverts_are_returned_as_sent():
    result = FakeReed(httpx.Response(200, json=FIXTURE)).search()
    assert result.adverts == FIXTURE["results"]
    assert "minimumSalary" not in result.adverts[1]
    assert result.adverts[2]["minimumSalary"] is None


@pytest.mark.parametrize(
    "failure",
    [
        httpx.Response(429),
        httpx.Response(500),
        httpx.Response(503),
        httpx.ConnectError,
        httpx.ReadTimeout,
    ],
)
def test_retries_temporary_failures(failure):
    reed = FakeReed(failure, page(1))
    assert len(reed.search().adverts) == 1
    assert reed.waits == [1]


def test_gives_up_after_three_retries_with_increasing_waits():
    reed = FakeReed(*[httpx.Response(500)] * 4)
    with pytest.raises(ReedError, match="HTTP 500"):
        reed.search()
    assert len(reed.requests) == 4
    assert reed.waits == [1, 2, 4]


@pytest.mark.parametrize(
    ("status", "retry_after", "expected_wait"),
    [
        (429, "7", 7),
        (429, "3600", 60),
        (429, "Thu, 31 Dec 2026 12:00:00 GMT", 1),
        (429, "-5", 1),
        (503, "7", 1),
    ],
)
def test_retry_after_is_used_only_for_429_and_is_capped(status, retry_after, expected_wait):
    failure = httpx.Response(status, headers={"Retry-After": retry_after})
    reed = FakeReed(failure, page(1))
    reed.search()
    assert reed.waits == [expected_wait]


@pytest.mark.parametrize("status", [400, 401, 403, 404, 302])
def test_does_not_retry_other_statuses(status):
    reed = FakeReed(httpx.Response(status))
    with pytest.raises(ReedError, match=f"HTTP {status}"):
        reed.search()
    assert len(reed.requests) == 1
    assert reed.waits == []


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(200, text="<html>not JSON</html>"),
        httpx.Response(200, json=[]),
        httpx.Response(200, json={"results": []}),
        httpx.Response(200, json={"totalResults": 3}),
        httpx.Response(200, json={"totalResults": 1, "results": ["not an advert"]}),
    ],
)
def test_unexpected_response_is_an_error_not_an_empty_result(response):
    with pytest.raises(ReedError, match="expected totalResults and results"):
        FakeReed(response).search()


@pytest.mark.parametrize(
    "replies",
    [
        # An HTTP error whose body and headers repeat the credentials.
        [httpx.Response(401, text=f"bad key {KEY}", headers={"X-Echo": ENCODED_KEY})],
        [httpx.Response(500, text=f"Basic {ENCODED_KEY}")] * 4,
        # A connection error whose own message contains the auth header.
        [httpx.ConnectError] * 4,
        [httpx.DecodingError],
        [httpx.Response(200, text=f"not JSON {KEY}")],
    ],
    ids=["bad-key", "server-error", "connection-error", "decoding-error", "bad-body"],
)
def test_errors_never_show_the_key_or_auth_header(replies, caplog):
    caplog.set_level(logging.DEBUG)
    with pytest.raises(ReedError) as caught:
        FakeReed(*replies).search()

    error = caught.value
    # `from None`: the httpx error is not attached as cause or context.
    assert error.__cause__ is None
    assert error.__context__ is None
    assert error.__suppress_context__

    shown = "".join(traceback.format_exception(error)) + repr(error) + caplog.text
    assert KEY not in shown
    assert ENCODED_KEY not in shown
    assert "During handling of the above exception" not in shown
