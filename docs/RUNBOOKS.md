# Operational and incident response runbooks
## Setup and deployment
Prerequisites: Docker Desktop / Docker Engine with Compose v2, Python 3 and curl. Use only synthetic data. Run from repository root.
1. `python scripts/init-env.py` creates random URL-safe hexadecimal secrets (ignored). Do not overwrite an existing .env; the database is initialized only once. For a clean disposable environment, back up first and explicitly delete the volume only with approval.
2. `bash scripts/deploy.sh` builds and starts stack with health checks. Browse http://127.0.0.1:8080; register a fictional email with a generated password. Generate a prompt and wait 30–90s (unless queue delay). Observe reservation, final status, credit deduction and download.
3. `docker compose ps`; `docker compose logs -f --tail=100 api worker edge monitor`; http://127.0.0.1:9095 for independent dashboard, 9090 for Prometheus, 9093 for Alertmanager, 3000 for Grafana (admin password from .env, do not share).
4. `docker compose exec -T api python - < scripts/postgres-check.py` tests RLS independent of API owner filters and real separate worker. It creates synthetic accounts/one job; expected PASS after up to 120 seconds.
5. `docker compose down` stops services, retains DB. Do NOT use -v on valued data.
Deployment and rollback: run tests and scanners before promotion; `bash scripts/deploy.sh <version>` records a tag after smoke test. Roll back using `bash scripts/rollback.sh <known-good-tag>`. Keep DB schema backwards compatible; backup before migrations. Deployment script intentionally reports failures instead of automatically rolling back unknown data/schema changes. A real release requires CI-success branch protection and immutable image digest, HTTPS, backup and on-call routing. This loopback demo is not Internet-ready.

## Health and incident response
1. Triage: verify alert label, affected users/routes, release tag and time. Open logs and dashboard; compare queue age, 5xx and worker heartbeat. Correlate request IDs with job IDs. Never log credentials/prompt text.
2. Contain: rollback broken frontend; disable new generation or throttle abusive clients at edge while keeping status available; revoke compromised sessions/rotate secret if needed. Preserve account balances and job ledger.
3. Preserve evidence: save relevant structured logs, alert snapshot, image digest, database backup and redacted request samples with UTC timestamps; restrict access, record evidence hashes; no customer data in repository.
4. Remediate: check JS same-origin path, health, auth and ownership; patch cause, run tests and scan; inspect expired leases, reconcile abandoned reservations. Use approved compensating ledger events for captured credit refunds, not direct ad hoc edits.
5. Recover: deploy known-good image, verify browser smoke, anonymous/other-user denied, create/status/download flow, reservation and capture, worker heartbeat and queue drainage. Observe alerts resolved.
6. Communicate: internal incident owner, product/support/finance; affected users get factual impact and credit restoration updates. Escalate to privacy/security personnel if needed. Follow-up action owners and due dates.

## Queue intervention
Worker heartbeats expire after 15s; jobs claim leases for 120s. Default generation 30–90s, three attempts, exponential retry delays 2/4s. Failed terminal or queued older than 1h releases reserved credit. A stale completion cannot settle a re-leased job. Restart workers and allow periodic reconciliation; inspect logs before altering DB. Do not manually requeue succeeded jobs. Long real work needs renewable leases and external provider idempotency; here work is simulated. Pending jobs may outlive client disconnect safely.

## Load test using k6
Generate short-lived tokens only on owned demo, never commit them:
```sh
umask 077
docker compose exec -T api python - < scripts/seed-load.py > scripts/load-accounts.json
k6 run scripts/load.js --summary-export docs/evidence/k6-summary.json
rm scripts/load-accounts.json
```
Watch queue and worker dashboard while 50 VUs submit one job each. Allow 50 jobs to drain (4 workers, 30–90s each, can take >10 minutes). A runnable Python comparison uses accelerated 0.5s generation explicitly; do not equate those results to default timing. CI runs PostgreSQL check at 1s for speed. Actual Locust comparison now fulfills the named load-tool requirement; see RECHECK_REPORT.md. See [CI verification](CI_VERIFICATION.md) for subsequent full Compose, monitor and scan tests.

## Full-stack smoke verification
After deployment use python scripts/compose-smoke.py from repository root (requires httpx). It checks edge health and protections, worker/monitor, Prometheus scrape targets, Grafana and Alertmanager readiness. CI executes this script and tests the native alert path with scripts/compose-alert-check.py on a disposable stack; see [CI verification](CI_VERIFICATION.md). Never stop a worker on production for this experiment.
