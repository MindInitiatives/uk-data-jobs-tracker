# Decisions

Short notes on choices I may need to defend. Newest first.

## One parquet file per day, not one per month

A rerun rewrites only that day's file, so a bug cannot damage earlier days. The private data repo
also stores each day's data once, where a monthly file would be stored again, larger, every day. The
cost is many small files. A rerun replaces the rows of the terms that succeeded and keeps the rest,
so the latest successful run of a term wins. The new file is written beside the old one and then
swapped in. DuckDB writes the files, because it is needed from milestone 4 anyway.

## Daily collection from a private repo, with every page

A scheduled workflow in the private data repo checks out the latest code and runs `collect --pages
100`. Reed sorts by relevance, so a partial collection would miss adverts unpredictably. The largest
term had 4,978 results on 31 December 2026, too close to the 5,000 that 50 pages allows. A term that
reaches the limit is marked as failed, its rows are still saved, and the run exits non-zero.

## zstd level 19, and one full file per day for now

On 31 December 2026 a day's file was 3.46 MB with the default compression (about 1.26 GB a year) and
0.80 MB with zstd level 19 (about 290 MB a year). Saving an advert only when new or changed would be
far smaller, but needs more code and makes days depend on each other. Revisit after milestone 4.

## A run summary file, and no advert without a jobId

Each day also has a summary of every term: totals, rows saved and whether it failed, so a missing
term can be told apart from one with no adverts. A rerun never replaces a fuller result with a
lesser one, so that it matches the adverts file, so the summary is not a full history of failures. An advert without a whole-number
`jobId` fails its term, because later steps identify adverts by it. The other terms are still saved.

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
