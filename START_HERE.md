# Candidate review guide

This package is a substantially AI-assisted implementation of all seven assignment tasks, not yet a fully runtime-verified production submission. Read docs/AI_DISCLOSURE.md before submitting. Updated real PostgreSQL, Locust, browser and scan evidence is in docs/RECHECK_REPORT.md; remaining container and CI gates are clearly marked.

## Step 1 — Open the project
Extract the ZIP, open the secure-ai-studio directory in VS Code, and open a terminal. Start with README.md, then docs/TEST_REPORT.md, docs/SECURITY.md, and the architecture visuals. Do not publish .env or temporary load tokens.

## Step 2 — Run locally without Docker (Windows PowerShell)
```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install fastapi uvicorn httpx
python -m unittest discover -s tests -v
python -m uvicorn studio.api:app --host 127.0.0.1 --port 8000 --no-access-log
```
Open two more activated terminals in the same project directory:
```powershell
python -m studio.worker
```
```powershell
python -m studio.monitor
```
Open http://127.0.0.1:8000 (app) and http://127.0.0.1:9095 (monitor). Register a new synthetic email (example: candidate@example.test) with your own generated password. Generate a fictional product concept; record response, reservation, completion, and download. Do not use a real payment or customer data.

## Step 3 — Run the required Docker verification
With Docker Desktop running, use Git Bash or WSL:
```bash
python scripts/init-env.py
bash scripts/deploy.sh
docker compose ps
docker compose exec -T api python - < scripts/postgres-check.py
python scripts/compose-smoke.py
```
See docs/RUNBOOKS.md for dashboard links, k6, alert capture, rollback, and cleanup. The Docker run is a gate: verify all services and fix/retest failures if they occur. Confirm PostgreSQL RLS in Docker and real Nginx behavior. Actual independent monitor browser screenshots already exist; optionally capture native Grafana and Alertmanager evidence.

## Step 4 — Verify scans and upload (only after review)
The project has been uploaded to the candidate-authorized private repository. GitHub Actions has executed tests, Compose integration, dependency, secret and image scans; see [CI verification](docs/CI_VERIFICATION.md). Review results and source code personally. Resolve or document findings; require successful blocking checks. When satisfied, make links viewable as instructed by the recruiter and submit yourself.

The recruiter email says Conversely but the supplied PDF says EDXSO. Confirm this is the intended assignment. The repository remains private. No repository has been made public and no form has been submitted by the assistant.

## What you should be able to explain
- Why durable SQL queue + separate worker, not two-phase Redis publication; exactly-once credit settlement, not guaranteed exactly-once processing.
- Why queued jobs reserve credits, terminal success captures them, failed/abandoned jobs release them.
- Why owner checks and PostgreSQL RLS differ, and why the SQLite test cannot prove RLS.
- How the synthetic frontend probe catches localhost config while normal health still works.
- What scraping controls do and cannot do.
- Which pipeline failures block release, and what tests are still pending.
