# Decisions

Short notes on choices I may need to defend. Newest first.

## Reed instead of Adzuna

In December 2026 Adzuna's API needed a paid plan after 25 test calls, which breaks the no-cost rule.
Reed's Jobseeker API gives a free key. The cost is coverage: one job board instead of an aggregator.

## DuckDB as the main warehouse, parquet as the permanent record

BigQuery's free sandbox deletes tables after 60 days, and removing that limit needs a billing
account. Parquet files keep the history for free and DuckDB queries them directly. BigQuery will
hold a copy for reporting that can be rebuilt at any time.

## Code in a public repo, raw adverts in a private one

Employers can read the code, while the adverts themselves are not republished.
