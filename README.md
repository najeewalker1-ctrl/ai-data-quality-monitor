# AI Data Quality Monitor

Upload a CSV. Get real, pandas-computed data quality checks, a plain-English explanation from Claude Fable 5, and a 3D view of which rows are the problem.

Portfolio piece #3 (of 5) -- unlike the other two apps (Next.js/TypeScript), this one is **pure Python end to end**, including the UI, to showcase the pandas/numpy foundation that actual Data Engineering work is built on rather than a TypeScript reimplementation of it.

## Architecture

- **[Reflex](https://reflex.dev)** -- a full-stack Python framework that compiles state + components into a React frontend. No JavaScript/TypeScript is written by hand anywhere in this app.
- **pandas** (`quality/checks.py`) for deterministic data quality checks: null rates per column, exact-duplicate row detection, outliers via the standard 1.5x IQR rule, and schema/dtype drift against a prior upload of the same filename.
- **scikit-learn's PCA** + a z-score-based anomaly metric (`quality/pca.py`) reduce the dataset's numeric columns to 3D and score each row, for the scatter view.
- **Claude Fable 5** (`ai/explain_quality.py`, official `anthropic` Python SDK) explains the findings in plain English and suggests fixes -- it is only ever shown the *computed statistics*, never the raw data, and is never asked to detect issues itself; pandas is the sole source of truth for numbers.
- **3D scatter** (`state/results_state.py`'s `scatter_figure` + `components/quality_scene.py`) via `rx.plotly` -- rows plotted in PCA space, colored by anomaly score on a sequential single-hue scale (magnitude, not category).
- **Google Sign-In** via [`reflex-google-auth`](https://github.com/masenf/reflex-google-auth) (Reflex has no built-in OAuth; this is the standard community solution).
- **Postgres** via plain SQLModel classes (`models.py`) + Alembic migrations (`reflex db migrate`) -- *not* the deprecated `rx.Model` (Reflex deprecated it in 0.9.2 in favor of using the ORM layer directly).
- **posthog-python** for analytics.
- **GitHub Actions CI** + **Reflex Cloud** for deployment (Reflex needs a persistent process for its WebSocket-based state sync, so it doesn't fit a serverless host like Vercel the way the other two apps do).

## Local setup

Requires Python 3.10+ (3.11+ recommended -- Reflex has deprecated 3.10 support) and a local Postgres.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 1. Database

```bash
createdb ai_data_quality_dev
export DATABASE_URL="postgresql://<you>@localhost:5432/ai_data_quality_dev"
reflex db init      # first time only -- creates alembic/ and the initial migration
reflex db migrate
```

### 2. Google OAuth

1. Google Cloud Console -> **OAuth consent screen** -> External -> Testing (unverified is fine for a demo) -> add your own email as a test user.
2. **Credentials -> Create OAuth client ID** -> Web application -> **Authorized JavaScript origins**: `http://localhost:3000` (and your production domain). `reflex-google-auth` uses Google Identity Services' client-side sign-in flow, so this is an authorized *origin*, not a redirect callback path.
3. Set `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI` (your app's own origin, e.g. `http://localhost:3000`).

### 3. Anthropic

```bash
export ANTHROPIC_API_KEY="sk-ant-..."
```

Claude Fable 5 requires the org's data retention to be **30+ days** -- a zero-data-retention org gets a 400 on every request.

### 4. PostHog (optional)

```bash
export POSTHOG_API_KEY="phc_..."
```

Safe to leave unset -- analytics calls no-op without a key.

### Run it

```bash
reflex run
```

## Testing

```bash
ruff check .
pytest -q
```

`quality/checks.py` and `quality/pca.py` are pure, unit-tested with crafted DataFrames -- no database or network dependency. `scripts/manual_verify.py` is a rerunnable end-to-end script (real seeded CSV -> pandas checks -> PCA/anomaly scoring -> a real Claude Fable 5 call -> Postgres persist + read-back) for verifying the full pipeline outside the browser/OAuth layer, which needs a real Google sign-in to exercise directly.

## Deployment

Deployed via [Reflex Cloud](https://reflex.dev/hosting/) (`reflex deploy`), not Vercel -- Reflex needs a persistent process for its WebSocket-based state sync rather than serverless functions. Push to GitHub; CI (`.github/workflows/ci.yml`) lints, tests, migrates against a real Postgres service container, and smoke-tests that the app boots and serves pages in production mode.

**Known behavior**: dynamic routes (`/results/[run_id]`) are served as a 404-status SPA fallback shell in static export mode -- the same technique as GitHub Pages' `404.html` trick. A real browser's client-side router still renders the page correctly once JS loads; only a raw HTTP status-code check (like `curl`) sees the 404.
