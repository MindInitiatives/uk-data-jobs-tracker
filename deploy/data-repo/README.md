# Setting up the private data repo

These steps are done once, by hand. The code repo's `main` branch on GitHub must already contain the
`collect` command, including the page limit check, because the workflow installs from there.

## 1. Create the repo

On GitHub, create a repository called `uk-data-jobs-tracker-data`. Choose **Private** and tick
**Add a README file**, so that it has a `main` branch.

## 2. Add the key as a secret

In the new repo: **Settings > Secrets and variables > Actions > New repository secret**. Name it
`REED_API_KEY` and paste the key as the value. Do not put the key in any file.

## 3. Add the workflow

Run these from the folder that holds your `uk-data-jobs-tracker` folder. Replace `YOUR-ACCOUNT` with
the account that owns the data repo.

```bash
git clone https://github.com/YOUR-ACCOUNT/uk-data-jobs-tracker-data.git
cd uk-data-jobs-tracker-data
mkdir -p .github/workflows
cp ../uk-data-jobs-tracker/deploy/data-repo/collect.yml .github/workflows/
echo "*.tmp" > .gitignore
git add .github .gitignore
git commit -m "ci: add daily collection workflow"
git push
```

GitHub may ask for extra permission to push a workflow file. If you use a personal access token, it
needs the `workflow` scope.

## 4. Optional: keep the files from your first full run

```bash
mkdir -p raw/runs
cp ../uk-data-jobs-tracker/data/raw/*.parquet raw/
cp ../uk-data-jobs-tracker/data/raw/runs/*.parquet raw/runs/
git add raw
git commit -m "chore: add raw data from the first full run"
git push
```

Check first that those files are from a full run, not a small test.

## 5. Turn on failure emails

In your GitHub account (not the repo): **Settings > Notifications > System > Actions**. Turn on
email, and choose to be notified only for failed workflows.

GitHub sends scheduled run notifications to whoever created the workflow, or last changed its
schedule. Push step 3 from your own account.

## 6. First run

In the data repo: **Actions > Collect adverts > Run workflow**. Then check that:

- the run is green;
- the log shows six terms, each with rows equal to results, and no key;
- there is a new commit by `github-actions[bot]` with files under `raw/` and `raw/runs/`.

If the push step fails with error 403, set **Settings > Actions > General > Workflow permissions** to
**Read and write permissions** and run it again.

## 7. Test that a failure reaches you

Change the `REED_API_KEY` secret to `wrong`, then run the workflow by hand. The run should be red and
you should get an email. **Put the real key back**, then run it once more and check that it is green.

## Keeping an eye on it

GitHub can delay or drop scheduled runs, and a run that never starts sends no email. For the first
few weeks, check once a week that there is a commit for every day.
