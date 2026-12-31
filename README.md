# UK Data Jobs Tracker

Which skills do UK employers ask for in data and AI roles, and what do those roles pay?

This project will collect job adverts every day from the Reed.co.uk Jobseeker API, model them with SQL and dbt,
and report the answer in plain English.

**Status:** in development. No real data has been collected, so there are no findings yet.
Progress is in [docs/ROADMAP.md](docs/ROADMAP.md).

## Setup

You need [uv](https://docs.astral.sh/uv/) and a free [Reed API key](https://www.reed.co.uk/developers/jobseeker).

```bash
uv sync
cp .env.example .env      # then add your Reed API key
uv run jobs-tracker check
uv run jobs-tracker fetch "data analyst" --pages 1   # live call, saves nothing
uv run jobs-tracker collect --pages 1               # live calls, saves to data/raw/
uv run pytest
```

## Daily collection

A scheduled GitHub Action in a separate private repo runs `collect` each morning. The workflow and
the setup steps are in [deploy/data-repo/](deploy/data-repo/README.md).

## Findings

None yet. This section stays empty until there is enough real data to support it.

## Data source

Vacancy and salary data will come from the [Reed.co.uk](https://www.reed.co.uk/) Jobseeker API.
Results describe adverts on Reed, not the whole UK job market.
This repo publishes code and aggregated results only, not the adverts themselves.
