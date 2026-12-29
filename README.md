# Secure AI Studio
**Assignment 1 — production readiness, DevSecOps and product security**  
Original demonstration using fictional data, simulated video manifests and synthetic credits. No real payments, external AI, third-party testing or public deployment.

## Quick start (Docker Compose)
```sh
python scripts/init-env.py
bash scripts/deploy.sh
```
Open **http://127.0.0.1:8080** and register with a fictional email and a generated password. Generate a concept; a job ID returns immediately, the separate worker simulates 30–90 seconds, and credits are reserved then captured only on success. Download the privately authorized JSON simulation manifest. Sign out revokes the session.

Monitoring: independent live dashboard **http://127.0.0.1:9095**, Grafana **http://127.0.0.1:3000**, Prometheus **http://127.0.0.1:9090**, Alertmanager **http://127.0.0.1:9093**. Grafana credentials are generated in ignored .env. All published ports bind to loopback; database, API and worker have no host port.

## Why SQL queue instead of Redis / Celery?
The brief permits an equivalent queue. A durable PostgreSQL job table with transaction-based claim and SKIP LOCKED eliminates the dual-write gap: job insert and credit reserve commit together. A separate worker container claims queued jobs with lease tokens, retry/backoff, periodic reconciliation and atomic settlement. No broker sync/infrastructure overhead. SQLite WAL provides a runnable evaluation path when Docker/PostgreSQL are unavailable. SQLite is not production RLS and its throughput is not a PostgreSQL performance result.

## Local (no Docker) review
Requires Python 3.12, FastAPI, Uvicorn and httpx. Install `pip install fastapi uvicorn httpx` in a virtual environment. Linux/macOS:
```sh
export SQLITE_PATH=data/studio.db
python -m uvicorn studio.api:app --host 127.0.0.1 --port 8000 --no-access-log
# separate terminals, same directory and SQLITE_PATH:
python -m studio.worker
python -m studio.monitor
```
Windows PowerShell: use `$env:SQLITE_PATH="data/studio.db"` separately in each terminal (or leave the default). App http://127.0.0.1:8000, monitor http://127.0.0.1:9095. Local API has no Nginx and its metrics endpoint is directly reachable on loopback. Never expose this profile to Internet.

## Verification
```sh
python -m unittest discover -s tests -v
python scripts/evaluate.py
python scripts/extra-evaluation.py
```
The evaluator uses temporary DBs, separate processes, 50 simultaneous threads, an isolated intentionally insecure/synchronous baseline, and real local monitor state. It needs httpx and optionally Playwright + a working Chromium executable (set CHROMIUM_PATH). If browser is unavailable it renders actual monitor JSON to a labeled visual snapshot using Pillow. Unit/evaluation test data are synthetic and passwords are ephemeral. Accelerated load uses 0.5s jobs; separate normal test uses 30s. Do not present accelerated timings as default-production measurements.

See [re-verification report](docs/RECHECK_REPORT.md) for new actual PostgreSQL, Locust, browser screenshots, and local dependency/secret scanning results. The PDF accepts Locust. See the private GitHub Actions verification evidence in [CI verification](docs/CI_VERIFICATION.md).

## Task mapping
| Task | Implementation and evidence |
|---|---|
| 1 Background jobs | studio/db.py, studio/worker.py, studio/api.py, unit and evaluation tests |
| 2 IaC and deployment | compose.yaml, Dockerfile, db/init.sh, .env.example, scripts/deploy.sh, scripts/rollback.sh |
| 3 Monitoring | studio/monitor.py, Prometheus/Grafana/Alertmanager provisioning, actual live-state evidence |
| 4 Load | scripts/evaluate.py, scripts/load.js, scripts/locustfile.py, scripts/locust-compare.py, docs/RECHECK_REPORT.md |
| 5 Postmortem | docs/POSTMORTEM.pdf and editable docs/POSTMORTEM.md |
| 6 Security/IP | docs/SECURITY.md, risk assessment, diagrams, isolated before/after proof and RLS integration test |
| 7 DevSecOps | .github/workflows/ci.yml, local alert rules and runbook |

## Deliverables
- [Final GitHub Actions verification and assignment acceptance matrix](docs/CI_VERIFICATION.md): all four CI jobs passed, real Compose deployment/rollback, edge controls, native alerts and security scans.
- [Latest re-verification report](docs/RECHECK_REPORT.md): real PostgreSQL and Locust results, browser screenshots and scan output.
- [System architecture](docs/system-architecture.png) and [trust boundaries](docs/security-architecture.png), editable Graphviz DOT sources.
- [Security assessment and findings](docs/SECURITY.md), [risk visual](docs/risk-assessment.png).
- [Test report](docs/TEST_REPORT.md), [raw measurements](docs/evidence/evaluation.json) and logs.
- [Incident postmortem](docs/POSTMORTEM.pdf), [runbooks](docs/RUNBOOKS.md).
- [AI disclosure and independent verification checklist](docs/AI_DISCLOSURE.md).

## Limitations
Loopback demo, no public TLS, production auth and bot protection need hardening; proof-of-work is not proof of humanity. API process-local counters/challenges are not distributed. Actual PostgreSQL 16.2 role/RLS tests, browser workflow, live independent-monitor browser screenshots, Locust, pip-audit and detect-secrets were verified in a non-container recheck. The full Compose stack, native edge and monitoring services, GitHub Actions and security scanning were subsequently exercised on the private repository; see [CI verification](docs/CI_VERIFICATION.md) for the exact results and limitations. No fabricated evidence. Earlier rendered snapshots remain labeled as such. Default Docker images and dependency constraints are not immutable lockfiles; release requires vulnerability review, pinned image digests/actions and backups. No real billing or AI service. Read AI disclosure before submission.
