# Commonplace

Commonplace is a simple social feed for text posts. Anyone can read the feed. Signed-in users can publish posts, view their profile, and delete posts they wrote.

[Live app](https://commonplace.hyperlune.tech/) · [GitHub repository](https://github.com/joel-baby/social-media) · [CI runs](https://github.com/joel-baby/social-media/actions)

## Stack

- React and Vite for the frontend
- FastAPI and SQLAlchemy for the API
- PostgreSQL and Alembic for storage and migrations
- `uv` for Python dependencies and npm for frontend dependencies

## Run locally

Install Python 3.12 or newer, `uv`, Node.js 22.13 or newer, and PostgreSQL. Create an empty PostgreSQL database and a role that can manage its schema.

In PowerShell, start the backend from the repository root:

```powershell
Set-Location backend
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
# Edit .env to set DATABASE_URL for your PostgreSQL instance.
uv sync --locked
uv run --locked alembic upgrade head
uv run --locked uvicorn app.main:app --reload
```

In a separate terminal, start the frontend from the repository root:

```powershell
Set-Location frontend
npm ci
npm run dev
```

Open [the local app](http://localhost:5173/) or [the interactive API docs](http://127.0.0.1:8000/docs). Vite forwards requests under `/api` to FastAPI. Local HTTP development uses `SESSION_COOKIE_SECURE=false` in `backend/.env`. Hosted environments use secure cookies over HTTPS.

## Run tests

Use a disposable PostgreSQL database for integration tests. Set `DATABASE_URL` in the test shell and run the migrations on that database before running tests.

```powershell
# From backend
uv run --locked alembic upgrade head
uv run --locked python -m unittest discover -s tests -v
```

```powershell
# From frontend, with DATABASE_URL still set to a migrated test database
npm ci
npx playwright install chromium
npx playwright test
npm run build
```

GitHub Actions runs the backend integration tests, the Chromium smoke test, and the frontend production build.

## Deployment

Vercel serves the React build and routes `/api` to FastAPI on Render. Render connects to Neon PostgreSQL. Production and staging use separate databases, and the staging site requires Vercel sign-in.
