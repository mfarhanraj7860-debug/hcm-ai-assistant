# HCM AI Assistant

An AI assistant inside an HCM system that answers policy questions, looks up HR data, exports leads, runs approval workflows, and keeps audit records.

## Docker development setup

Prerequisite: Docker Compose. Create `.env` from `.env.example` once and add any
required secrets; Docker Compose reads that file without copying it into the image.

Run the full development stack from the project root:

```bash
docker compose up -d --wait
```

This starts PostgreSQL, the mock backend on port `9000`, the agent on port `8000`,
and the dashboard on port `8080`. The agent applies pending migrations before it
starts. The Python services mount the project directory and use Uvicorn reload, so
code changes take effect automatically.

Open `http://127.0.0.1:8080/login` and use one of the mock development tokens:
`employee`, `credit-manager`, or `product-owner`.

Open **Chat** to ask a question about an active policy in your company. The
assistant returns matching policy text with its name, version, and page. A
search uses the configured Standard credit price and is recorded in the audit
log. The conversation stays on the open page; reloading starts a new one.

Follow all service logs:

```bash
docker compose logs -f
```

Follow one service:

```bash
docker compose logs -f agent
```

Run the test suite inside the agent container:

```bash
docker compose exec agent python -m pytest -q
```

Stop the stack while keeping the database volume:

```bash
docker compose down
```

Reset the complete stack, including all database data:

```bash
docker compose down -v
```

## Local Python development

### Windows without Docker

From PowerShell in the project folder, start the mock backend, API, dashboard,
and project-local PostgreSQL database with:

```powershell
.\.venv-win\Scripts\python.exe -m scripts.run_windows
```

Open `http://127.0.0.1:8080/login` and sign in with `employee`, `credit-manager`,
or `product-owner`. Keep the startup terminal open. Press Ctrl+C to stop the
stack. The database persists under `.hcm-local/data` and listens on port `55432`.
The PostgreSQL log is at `.hcm-local/postgresql.log`.
For tests run directly on Windows, set `DATABASE_URL` in `.env` to use
`127.0.0.1:55432` instead of the Docker port `5432`, then run
`.\.venv-win\Scripts\python.exe -m pytest -q` while the local database is
running. Tests create and migrate a separate `hcm_ai_test` database, leaving
the dashboard's policies alone. The suite also selects the Windows event loop
required by psycopg.

For a new Windows x64 checkout, set up the local dependencies first. These steps
require Python 3.12, internet access, and the Windows `curl.exe` command:

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
python -m venv .venv-win
.\.venv-win\Scripts\python.exe -m pip install -r requirements.txt
New-Item -ItemType Directory -Force .hcm-local | Out-Null
curl.exe --fail --location --output .hcm-local/micromamba.exe https://github.com/mamba-org/micromamba-releases/releases/latest/download/micromamba-win-64
$runtime = (Resolve-Path .hcm-local).Path
.\.hcm-local\micromamba.exe --no-rc --root-prefix "$runtime/mamba" create --yes --prefix "$runtime/postgresql" --override-channels --channel https://conda.anaconda.org/conda-forge "postgresql=16" "pgvector=0.8.6"
```

If you created `.env` from the example, generate a local session secret with
`python -c "import secrets; print(secrets.token_urlsafe(32))"` and set
`DASHBOARD_SESSION_SECRET` in `.env` to that value before starting the stack.

### Linux and macOS

The existing `.env` values continue to use localhost for running services outside
Docker. Prerequisites: Python 3.11 or newer and PostgreSQL.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Start the database and apply migrations before running the apps or tests:

```bash
docker compose up -d --wait db
python -m scripts.migrate
python -m pytest -q
```

Run one harmless live Gemini embedding check after setting `GEMINI_API_KEY` in
`.env`:

```bash
python -m scripts.check_gemini
```

Policy uploads are embedded by numbered section where possible. If chunking
changes after a policy was uploaded, rebuild that active policy's search chunks
from its stored original file without creating a new version:

```bash
python -m scripts.reindex_policy <policy-uuid>
```

The command requires `DATABASE_URL` and `GEMINI_API_KEY` in `.env`. It replaces
the selected policy's chunks in one database transaction.

## Structure

- `agent_instructions/` - AI agent configuration files
- `app/` - Python FastAPI application
- `mock_data/` - Mock JSON data for testing
- `dashboard/` - Python/Jinja2/HTMX administration dashboard

See Agent.md for detailed documentation.
