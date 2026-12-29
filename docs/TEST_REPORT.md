# Original test report — actual local execution
**Update:** The latest real PostgreSQL, Locust, actual browser visual evidence and local scan results supersede earlier pending statuses. See the [re-verification report](RECHECK_REPORT.md). Historical results below are retained without altering measurements. Subsequent [private GitHub Actions verification](CI_VERIFICATION.md) supersedes earlier Docker and scan statuses.
**Scope:** synthetic, owned loopback demo. Date: 29 December 2026. No real systems tested. Raw output: [evaluation.json](evidence/evaluation.json), [unit-test log](evidence/unit-tests.log), [static checks](evidence/static-check.log).

## Result summary
| Verification | Result |
|---|---|
| Python unit/integration (SQLite + FastAPI test client) | 10/10 passed |
| Static Python, JS, YAML, JSON, shell parsing | Passed 26 input files |
| Local API + worker + monitor (separate processes) | Passed |
| 30-second simulated generation | Accepted 15.07 ms; completed 30.13 s |
| Credit handling | Balance 100, reserved 1 while queued; balance 99, reserved 0 after success |
| Local controlled scraping and cross-user tests | Passed |
| Extended live worker retry/failure test | 12 jobs: 11 succeeded, 1 failed after 3 attempts; failed job balance unchanged |
| Limited local secret hygiene | Passed pattern and ignored-file checks (not full Gitleaks) |
| Synthetic frontend misconfiguration alert and recovery | Fired in 1.02 s at 1s test sampling; recovered on restore |
| Docker/PostgreSQL/RLS, Nginx, Prometheus, Grafana, Alertmanager | Not executed (binaries/container engine unavailable) |
| k6 / pip-audit / Gitleaks / Trivy | Scripts/configuration prepared; not executed here |
| Browser UI screenshot | Chromium executable unavailable; real monitor JSON and visual render included instead |

## Exact environment and methodology
Python 3.12.16, Linux workspace, installed FastAPI/Uvicorn/httpx, durable SQLite WAL per phase. Four worker threads in separate worker process. One API process, independent monitor process polling every second for evaluation (default 15s). 50 synthetic users, independent ephemeral bearer sessions, 50 concurrent clients synchronized by barrier. No external requests. Baseline: standalone loopback-only synchronous wrapper submits to the same API then holds HTTP response until job success. Hardened: asynchronous POST returns 202 immediately. Both use 0.5s fixed simulated generation, FIFO acquisition with polling, 50 jobs and identical worker count. These numbers measure this environment only, not real AI or production throughput. The comparison wrapper adds proxy/polling overhead, so it does not isolate just synchrony. Initial preliminary run encountered 12 client errors due to the comparison fixture's small socket backlog; we corrected the fixture's listen backlog to 128 and reran both phases. Final results below supersede the preliminary run.

| Metric | Synchronous baseline | Async hardened |
|---|---:|---:|
| HTTP successful responses | 50/50 | 50/50 |
| HTTP failed responses | 0 | 0 |
| HTTP response wall time | 8.784 s | 0.677 s |
| Response throughput | 5.69/s | 73.81/s |
| Mean response time | 4,798.22 ms | 369.76 ms |
| p50 response time | 4,652.89 ms | 365.10 ms |
| p95 response time | 8,679.56 ms | 499.44 ms |
| Max response time | 8,723.67 ms | 540.10 ms |
| Peak sampled queued jobs | 46 | 46 |
| Peak running | 4 | 4 |
| Final succeeded | 50 | 50 |
| Final failed | 0 | 0 |
| End-to-end harness time incl. observation | 8.79 s | 9.74 s |

**Bottleneck:** synchronous request time grows with queue wait; four workers saturate and queued work peaks at 46. No final comparison failure after harness correction. Async reduces HTTP waiting, not job generation time: p95 fell approximately 94.2%, and response throughput increased, while the worker remains the constrained processing resource. Asynchronous response is acceptance, not generation completion. Drain wall time includes measurement/snapshot overhead; do not infer actual production job speed from it. If business SLA requires more throughput, scale worker count after measuring CPU, queue age, DB contention and external AI rate/cost limits. Alert on backlog and age. For default simulation the single-job test completed in 30.13s.

## Security before/after (controlled isolated fixture)
| Test | Before | After | Result |
|---|---|---|---|
| Foreign job read | HTTP 200, baseline omitted ownership | 404, owner-scoped hardened query | Pass |
| Scraping 130 sequential bounded reads | 130 HTTP 200 | 120 HTTP 200 + 10 HTTP 429 | Pass |
| Other user's artifact | Not applicable | 404 | Pass |
| Owner artifact | Not applicable | 200 | Pass |
| Non-admin privileged endpoint | Not applicable | 403 | Pass |
| Anonymous job read | Not applicable | 401 | Pass |
| Bot challenge invalid | Not applicable | 403 | Pass |
| Public JS markers (DB URL, secret names, localhost, private simulation marker) | Not applicable | All absent | Pass |
| Fictional frontend localhost deploy injection | Probe failed; critical alert in 1.02s | Original bytes restored, probe healthy | Pass |

Additional real worker check: [extended-worker-test.json](evidence/extended-worker-test.json) and [active queue visual](evidence/active-queue-snapshot.png). The worker attempted an explicitly synthetic failure input three times, then released its reservation, leaving balance 100 and reserved 0. Eleven other jobs succeeded.

Security evidence: [raw state](evidence/alert-firing-state.json), [live monitor snapshot](evidence/live-dashboard-snapshot.png), [firing alert snapshot](evidence/alert-firing-snapshot.png), local logs. Snapshots are faithful renders of captured real monitor state, **not browser screenshots**. See security assessment for threat model, findings register and limitations. PG RLS and edge mitigation must be independently verified under Compose. The local test tested API throttle, not Nginx.

## Remaining acceptance gates
1. Start full Compose stack; run scripts/postgres-check.py; confirm worker/default generation and same-origin edge routes.
2. Capture real browser screenshot of live Grafana or independent monitor and a fired alert. To inject safely only in disposable local demo: temporarily replace same-origin API_BASE in a test build, monitor alert, then restore and redeploy. Alternatively stop worker alone, observe alert after heartbeat expires, then restart. Never test production systems.
3. Run k6 with synthetic seeds; record actual default timing, metrics, queue and failure counts. Preserve measured results without overwriting local comparison.
4. Push to a candidate-owned repository only after reviewing AI disclosure. Run GitHub Actions scans and resolve blockers. Never claim a vulnerability-free image or completed CI while unexecuted.
