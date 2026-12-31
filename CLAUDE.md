# Instructions for Claude Code

## The project

A daily pipeline that collects UK data and AI job adverts and shows which skills employers ask for
and what the roles pay. It is a portfolio project for data analyst and data scientist applications.
I must be able to explain every part of it in an interview.

Read `docs/ROADMAP.md` before starting work. Work on one milestone at a time.

## How we work

1. Start with a short plan: files to change, choices to make, how it will be tested. Then stop and
   wait for my approval.
2. Build only the approved milestone. Suggest extra ideas, but do not build them.
3. Run the checks below and fix any failures.
4. Finish with the review report below, then stop. Do not commit yet.
5. I give feedback. Make the changes and report again.
6. When I say "approved, commit", tick the milestone in `docs/ROADMAP.md`, add any real decision to
   `docs/DECISIONS.md`, and commit. Push only when I ask.

### Review report

- What changed, file by file, in one line each
- Commands run and their actual results
- What has NOT been tested, especially anything that needs the live API
- Choices I should be able to defend, with the alternative you rejected
- Two questions an interviewer might ask about this code
- Problems, doubts or anything to decide next

## Commit messages

- One line only, no body.
- Format: `type: short description`, lower case, no full stop, under 72 characters.
- Types: `feat` (new behaviour), `fix` (bug fix), `test` (tests only), `docs` (documentation only),
  `refactor` (no behaviour change), `chore` (setup, config, dependencies), `ci` (workflows).
- No `Co-Authored-By` lines and no mention of Claude or AI tools.
- Example: `feat: add reed client with paging and retries`

## Checks

```bash
uv run ruff check .
uv run ruff format --check .
uv run pytest
```

## Rules

- **No cost.** Nothing may need a payment card, subscription or paid API. Never link a Google Cloud
  billing account. BigQuery is sandbox only, so no DML and no streaming inserts.
- **Secrets.** Never read, print or commit `.env`. Reed takes the key by HTTP basic auth, so never
  log request headers or the auth object, and never let an error show them.
- **Raw adverts stay private.** They go in `data/`, which Git ignores, and later in a separate
  private repo. This repo holds code and aggregates only. Test fixtures must be invented.
- **Honest results.** Never invent findings, metrics or sample output. Say clearly when something
  ran only on invented data. The README's Findings section stays empty until I have real results.
- **Tests never use the network.** I run live API calls myself, or you ask me first.
- Keep it simple: plain functions, type hints, few dependencies. Explain each new dependency.
- British spelling and plain English in documentation. No em dashes.
