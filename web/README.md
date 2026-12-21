# Seedface web app

A private Next.js screen for Seedface, built for a phone:

- **Home**: today's signals and the latest results at a glance.
- **Results**: every backtest run, with the account-value chart, a side-by-side
  table, year-by-year returns, the worst drop and the trade lists.
- **Run**: pick all five strategies, one strategy or walk-forward, type the
  tickers, tap **Run on GitHub**. The app starts the `backtest` workflow and
  opens the result when it is ready (usually 1 to 4 minutes).
- **Signals**: what the daily scan found after the US close, with entry, stop,
  target and a share count sized to risk 1% of the account.
- **Login**: one password, so only you can see it or start runs.

The Python engine still does all the maths on GitHub Actions. The workflows
write JSON and push it to a separate branch, `seedface-data`:

```
seedface-data
├── runs/<id>.json             full result of one backtest run
├── runs-meta/<id>.json        short summary for the Results list
└── signals/latest.json        newest daily scan (signals/history/<date>.json for older days)
```

The app reads those files through the GitHub API and starts runs with
`workflow_dispatch`. It has no database. Keeping results on their own branch
means a new result never redeploys the app.

## Set it up on Vercel (one time, free plan)

1. **Merge the pull request** so `main` has `web/` and the updated workflows.
2. **Make a GitHub token** for the app: GitHub > Settings > Developer settings >
   Personal access tokens > **Fine-grained tokens** > Generate new token.
   - Repository access: **Only select repositories** > `seedface`.
   - Repository permissions: **Actions: Read and write** (to start runs and
     see their progress) and **Contents: Read-only** (to read results).
     Leave everything else as "No access".
   - Pick an expiry you're happy with (for example 1 year) and put a reminder
     in your calendar to renew it.
3. **Import the repo in Vercel**: vercel.com > Add New > Project > Import
   `seedface`. Set **Root Directory** to `web`. Framework: Next.js (found by
   itself). If you already have an old Vercel project for this repo (the shop
   site), change its Root Directory to `web` instead, or delete it.
4. **Environment variables** (Project > Settings > Environment Variables):

   | Name | Value |
   |---|---|
   | `SEEDFACE_PASSWORD` | the password you'll type to sign in (12+ characters; a few random words works well) |
   | `SESSION_SECRET` | a long random string, at least 32 characters. Changing it signs you out everywhere. |
   | `SEEDFACE_GITHUB_TOKEN` | the token from step 2 |
   | `SEEDFACE_REPO` | `mvonombogho/seedface` (this is the default, so optional) |

   Optional: `SEEDFACE_DATA_BRANCH` (default `seedface-data`),
   `SEEDFACE_WORKFLOW` (default `backtest.yml`), `SEEDFACE_WORKFLOW_REF`
   (default `main`).
5. **Deploy**. Open the site on your phone, sign in, and use the browser's
   "Add to Home screen" so it opens like an app.

The first results appear after the first run: tap **Run** in the app, or on
GitHub open Actions > backtest > Run workflow. The Signals page fills after
the next daily scan (weekdays, 1:30 AM Nairobi).

`web/vercel.json` tells Vercel not to build the `seedface-data` branch. If Vercel
still tries, set Project > Settings > Git > Ignored Build Step to
"Only build production".

## Try it on a computer

```bash
cd web
npm install
SEEDFACE_PASSWORD=pick-a-password SESSION_SECRET=any-string-at-least-32-characters-long \
SEEDFACE_LOCAL_DATA=./sample-data npm run dev
```

`SEEDFACE_LOCAL_DATA` reads made-up results from `web/sample-data/` (fake
tickers AAA, BBB...) instead of GitHub, so no token is needed. A yellow
"Sample data" note shows on every page in this mode, and Vercel ignores
this setting, so the live app only shows real results. Runs can't be
started in this mode. `npm test` checks the login and ticker parsing,
`npm run build` checks everything compiles.

## Security notes

- The repo is public, so anyone can see the code and the `seedface-data`
  branch (backtests on public prices, nothing personal). The login protects
  the app and, more importantly, the Run button, which uses your token.
- Never put the token or password in the repo. They live only in Vercel's
  environment variables.
- The token can only touch this one repo, and only start workflows and read
  files. If it leaks, delete it on GitHub and make a new one.
- Seedface is advisory only. It never places trades.
