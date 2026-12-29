# Assignment 1 — historical local environment re-verification

**Update:** This report preserves the original local test environment and measurements. The subsequent private GitHub Actions runs supersede its container and CI pending statuses. See [CI verification](CI_VERIFICATION.md) for actual container, deployment, security scan and operational test results.
**Date:** 29 December 2026 (IST). Scope: checksum-verified saved project copied into a fresh isolated test directory, fictional data only, no third-party systems tested. This supplements the original measured tests. It is not a claim that the candidate personally executed the tests.

## Executive outcome
The application, real database policy isolation, worker, browser workflow, independent monitoring dashboard and alert, supported Locust load comparison, and local dependency/secret scans have genuinely executed. All seven task implementations are present. **Full Docker Compose execution, Nginx runtime checks, Prometheus/Grafana/Alertmanager runtime and Trivy container-image scan remain unverified because no Docker engine is available.** Gitleaks Git-history scanning and actual GitHub CI execution are also pending. No public repository has been created or submitted.

## Assignment requirement audit
| Task | Requirement and evidence | Status |
|---|---|---|
| 1 | POST immediately accepts; separate worker; real 30.13s simulated job in first run, safe reserve/capture/release; unit suite and actual PostgreSQL worker checked, browser generated and downloaded result. | Passed in local non-container environment; worker container pending |
| 2 | Compose defines API/worker/database/edge/monitoring, secret references and network, .env example, deployment and rollback docs. Static parsing passed, actual database init script executed on real PostgreSQL. | Configured; full Compose, deployment and rollback not run |
| 3 | Actual independent monitoring dashboard (PDF allows equivalent tool), JSON correlated logs, alert rules, browser screenshots. Real frontend alert fired in 1.3s in accelerated test, restored healthy; previous test also observed authorization and abnormal-volume alerts. | Local monitor verified; native Prometheus/Grafana/Alertmanager pending |
| 4 | Locust 2.48.0 with 50 simultaneous synthetic users, baseline vs async, both 50/50 jobs processed. CSV, JSON queue samples and logs included. | Passed; accelerated local load, not a production performance result |
| 5 | PDF postmortem: 2 pages, fictional 312 failures, timeline/root cause/detection gap, refund plan, seven action owners/priorities. | Verified |
| 6 | Owner/non-admin/unauthenticated denied; before/after scrape controls; browser source and routes inspected; real PostgreSQL RLS and restricted grants tested. Private synthetic manifests only. Nginx WAF-style rules configured, not executed. | Core controls passed; native edge testing pending |
| 7 | Local pip-audit and detect-secrets executed; actual 15 runtime Python packages audited with no known vulnerabilities reported; 2 unique secret candidate strings reviewed, both non-secret; final rescan flagged its repeated review label as well. CI includes Gitleaks and Trivy gates; no GitHub Actions/image scan run. Two security alerts configured and observed in original monitor state. | Partial: CI/Gitleaks/image scan pending |

## Real PostgreSQL and browser
PostgreSQL 16.2 (embedded distribution, actual server, TCP loopback with SCRAM authentication) initialized from the same db/init.sh commands and schema.sql. A separate worker process ran with its own role; API and observer had distinct generated test credentials. The deployed container image tag is PostgreSQL 16-alpine, not the embedded executable, so this establishes real SQL policy behavior, not container deployment parity. [Postgres check](evidence/recheck-postgres-check.log) and [raw results](evidence/recheck-results.json).
- Direct foreign-owner and unset-owner queries denied by RLS.
- Non-owner accounts inaccessible; owned record visible.
- API role could not insert admin role, update jobs, or read heartbeats.
- Observer could not read prompt; worker could not read password field.
- Independent worker settled reservation, balance 99 reserved 0.
- Browser registered fictional user, solved challenge, logged in, generated a prompt, waited for success, downloaded owned JSON artifact, and signed out.
- Actual browser screenshots: [application](evidence/recheck-browser-app.png), [live monitor](evidence/recheck-live-monitor-browser.png), [firing alert](evidence/recheck-alert-browser.png). The alert was observed in 1.30 seconds with 1-second test sampling after injecting the fictional localhost frontend defect. Original bytes restored and probe recovered. Native Prometheus alert evaluation is not part of this measured latency. [Browser network route/status report](evidence/recheck-browser-network.json); no header credentials or response bodies saved. Earlier rendered snapshots remain labeled and distinguishable from the new real screenshots.

## Locust before and after (actual)
50 independent synthetic sessions with a start barrier. Each phase uses fresh SQLite WAL, 1 API process, separate four-thread worker, 0.5-second simulated job delay and 20s Locust test window. The isolated synchronous fixture waits for completion; the hardened API returns acceptance immediately. The synchronous wrapper introduces proxy/polling overhead; comparison does not isolate synchrony alone.

| Metric | Synchronous | Async |
|---|---:|---:|
| Locust HTTP successes | 50/50 | 50/50 |
| Locust HTTP failures | 0 | 0 |
| Avg latency (ms) | 4,794.16 | 408.65 |
| p95 latency (ms; Locust approximated) | 8,500 | 540 |
| Response throughput (Locust req/s) | 5.47 | 76.42 |
| Peak queued | 46 | 46 |
| Peak running | 4 | 4 |
| Final succeeded | 50 | 50 |
| Final failed | 0 | 0 |

P95 acceptance/completion response latency decreased 93.6%; no final failures. Queue capacity remains unchanged and the backlog reveals worker throughput limits. Do not claim improved generation speed or production throughput. [Locust results and queue samples](evidence/locust-comparison.json); [baseline log](evidence/locust-baseline-run.log), [hardened log](evidence/locust-hardened-run.log); scripts/locust-compare.py and scripts/locustfile.py.

## DevSecOps verification
- [Exact runtime package list](evidence/recheck-runtime-requirements.txt) and [pip-audit result](evidence/recheck-runtime-audit.json): 15 installed runtime and transitive Python dependencies, 0 known vulnerabilities reported at scan time. The requirements-resolution scan and explicit Psycopg scan are separately preserved. This does not rule out future findings or vulnerabilities in containers/OS.
- [Local secret scan](evidence/recheck-secret-scan.json) and [review](evidence/recheck-secret-review.md): two unique candidate strings (three flags including a repeat in the review itself), all reviewed and not credentials. Not a replacement for Gitleaks on Git history.
- [Rerun unit tests](evidence/recheck-unit-tests.log): 10/10 passed.
- Nginx connection cap adjusted from 30 to 75 to fit the 50-user load goal, with 429 status for exceeding concurrent connection cap. This is a reviewed config change, not a measured Nginx result.
- Added full-stack smoke script to CI, not executed here. It verifies edge routing/denial, healthy independent monitor, native Prometheus scrape targets, Grafana health, and Alertmanager readiness after the full stack starts.

## Final acceptance gates (unresolved)
1. Install/start Docker or use a candidate-owned private GitHub repo/Codespace. Run python scripts/init-env.py, then bash scripts/deploy.sh (or docker compose up -d --build --wait in PowerShell) and python scripts/compose-smoke.py.
2. Exercise deployment/rollback and real Nginx rate/body/path controls on owned synthetic demo. Record Nginx and native Grafana/Prometheus/Alertmanager evidence; configure external on-call delivery for production.
3. Run CI, confirm all blocking jobs; Gitleaks and Trivy require actual execution, not just workflow code. Fix findings or report unresolved risks. Never claim image scanned in this environment.
4. Candidate personally verifies and updates AI disclosure; confirm recruiter name mismatch (Conversely email vs EDXSO brief). Create public links only after the candidate is satisfied and decides to submit.

No other company's systems were accessed. All accounts, jobs, prompts and manifests are fictional. This evidence is useful but does not warrant claiming full container deployment or complete CI verification.
