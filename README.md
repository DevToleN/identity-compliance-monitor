# Automated Identity, Patch & Backup Compliance Monitor

A local full-stack dashboard for ICT teams to find dormant accounts, overdue critical patches, and backup failures or verification gaps. It stores check history as immutable audit snapshots and provides a plain-English weekly report with a CSV export.

## Architecture

```text
React + TypeScript + Tailwind (Vite / Nginx)
                  │ /api
                  ▼
          FastAPI + SQLAlchemy
                  │
                  ▼
        SQLite (persistent volume)
```

```text
identity-compliance-monitor/
├── backend/
│   ├── app/
│   │   ├── compliance_engine.py
│   │   ├── database.py
│   │   ├── main.py
│   │   └── models.py
│   ├── tests/
│   ├── seed_data.py
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── src/
│   ├── Dockerfile
│   ├── nginx.conf
│   └── package.json
├── docker-compose.yml
└── README.md
```

### Data and policy

SQLAlchemy models cover `users`, `endpoints`, `patch_logs`, `backup_jobs`, and `audit_logs`. Set `DATABASE_URL` to a SQLAlchemy-compatible URL to use another database; SQLite is the local default. The PostgreSQL driver is included; use a URL such as `postgresql+psycopg://user:password@host/database`. The seed script creates 28 sample users, 12 endpoints, 20 patch records, and 8 backup jobs across multiple departments. It runs only when the users table is empty.

The check engine applies these rules:

- Accounts not marked disabled and without a sign-in in the last 30 days are flagged.
- Unapplied critical patches past their due date are flagged.
- Failed backups, backups older than 48 hours, and recent backups without verified integrity are flagged.
- The score is the percentage of evaluated user, critical-patch, and backup controls without a finding. If no controls exist, the score is 100%.

Every manual or initial scan creates a timestamped audit snapshot. SQLite triggers reject updates and deletes to that table. The weekly summary uses the latest scan recorded in the preceding seven days.

## Run with Docker

Requirements: Docker Desktop with Docker Compose.

```powershell
docker compose up --build
```

Open the dashboard at <http://localhost:8080>. The API and interactive OpenAPI docs are at <http://localhost:8000/api/health> and <http://localhost:8000/docs>. The named `compliance-data` volume preserves the SQLite database across container restarts.

Stop the services with `Ctrl+C`, or run `docker compose down`. The named data volume is not removed by `down`.

## Run locally

Requirements: Python 3.11+ and Node.js 20+.

Backend, from the `backend` directory:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload
```

The API starts at <http://localhost:8000>; first startup creates the database, seeds sample records, and records an initial scan.

Frontend, from the `frontend` directory:

```powershell
npm install
npm run dev
```

Open <http://localhost:5173>. Vite forwards `/api` requests to the local backend. To use a non-default database, set `DATABASE_URL` before starting the API, for example:

```powershell
$env:DATABASE_URL = "sqlite:///./data/compliance.db"
```

## API

| Method | Route | Description |
| --- | --- | --- |
| `GET` | `/api/summary` | Score, category counts, backup health, and seven-day scan trend |
| `GET` | `/api/violations` | Current findings; optional `category` and `severity` filters |
| `POST` | `/api/checks/run` | Run an on-demand scan and record an audit snapshot |
| `GET` | `/api/report/weekly` | Plain-English report as JSON |
| `GET` | `/api/report/weekly?format=csv` | Download report counts as CSV |

Example:

```powershell
Invoke-RestMethod http://localhost:8000/api/summary
Invoke-RestMethod -Method Post http://localhost:8000/api/checks/run
```

## Tests and build

```powershell
cd backend
pip install -r requirements.txt
pytest
```

```powershell
cd frontend
npm install
npm run build
```

## Screenshot and sample output

Dashboard screenshot placeholder: capture the running dashboard and save it as `docs/screenshots/dashboard.png`.

Example executive summary:

> Weekly technology safeguards report. Several routine technology safeguards need attention to reduce avoidable risk. The current compliance score is 76%. There are 5 user accounts that need review, 3 overdue critical software updates, and 4 backup concerns. IT should review these items with their owners and confirm they are resolved.

Actual values are calculated from the latest scan and the seeded sample records.

## Operational note

This starter application has no sign-in or role-based access control. Run it only in a trusted local or protected network environment; add authentication, authorization, retention controls, and an approved secrets/configuration process before exposing it to production users or sensitive operational data.
