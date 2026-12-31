# Roadmap

Tick a milestone only after it has been reviewed and approved.

- [x] **0. Starter.** Environment works, checks pass, first commit pushed, CI is green.
- [x] **1. Reed client.** Fetch one search term with paging, retries and safe errors. One small
      live run checked by hand.
- [x] **2. Raw storage.** Save every search term to daily parquet files with the collection time.
      Running twice on one day must not double the data.
- [x] **3. Daily collection.** A scheduled GitHub Action in a private data repo, with an alert if it
      fails. **Real data collection starts here, so reach this first.**
- [ ] **4. dbt staging.** DuckDB and dbt. One row per advert, with first seen, last seen and times seen.
- [ ] **5. Skill matching.** A seed file of skills and patterns, and an advert-to-skill table.
- [ ] **6. Reporting tables.** Skill demand by week, role and region. Salary by role and region, with
      a minimum advert count.
- [ ] **7. Accuracy check.** Label about 100 real adverts by hand and measure the skill matching.
- [ ] **8. Report.** BigQuery sandbox copy and a public Data Studio report.
- [ ] **9. Write-up.** Question, method, findings, limits and recommendation, after at least six
      weeks of real data.

## Limits to remember

- Reed search results carry a shortened description. Full text needs one extra call per advert,
  so skill counts from search results alone will be too low.
- The data covers one job board, Reed, so results describe Reed adverts, not the UK market.
- We collect up to a set number of pages per term, and a term that reaches it is marked as failed.
  "Last seen" means last seen in our results. It does not mean that the vacancy closed.
- Reed sorts search results by relevance, not date, so every page must be collected each day.
- Posted dates arrive as text in UK format, for example "17/12/2026".
- Agencies often post the same role more than once.
- Hidden salaries arrive as `null` in Reed's salary fields, and some salaries arrive as 0. Treat
  both as missing from staging onwards.
- Six weeks of data supports a snapshot, not a trend.
