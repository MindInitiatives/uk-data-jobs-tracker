# Decisions

Short notes on choices I may need to defend. Newest first.

## Keep adverts as Reed sent them, and fail on an unexpected response

The client changes and drops nothing, so cleaning rules can be changed later without collecting
again. A response without `totalResults` or `results` is an error, because reporting zero would look
like a real result. A live check of 200 adverts in December 2026 found salary fields present as
`null` (40 adverts) or 0 (5 adverts), never left out.

## httpx for the API client, with limited retries

`httpx` has a mock transport, so tests check the real request without the network. `urllib` would
add no dependency but need more code. Rate limits, server errors and connection failures are retried
three times. A bad key is not. Errors are built from fixed text and status codes, so they cannot
show the key.

## Reed instead of Adzuna

In December 2026 Adzuna's API needed a paid plan after 25 test calls, which breaks the no-cost rule.
Reed's Jobseeker API gives a free key. The cost is coverage: one job board instead of an aggregator.

## DuckDB as the main warehouse, parquet as the permanent record

BigQuery's free sandbox deletes tables after 60 days, and removing that limit needs a billing
account. Parquet files keep the history for free and DuckDB queries them directly. BigQuery will
hold a copy for reporting that can be rebuilt at any time.

## Code in a public repo, raw adverts in a private one

Employers can read the code, while the adverts themselves are not republished.
