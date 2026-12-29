# Private GitHub Actions verification — 29 December 2026 (IST)

The assistant performed the tests using the candidate-authorized private repository, not the candidate's Windows laptop. All environments used fictional synthetic data and isolated loopback services. No public deployment, third-party test, real payment, or form submission. The results below complement the measured local tests in [RECHECK_REPORT.md](RECHECK_REPORT.md).

## Actual workflow history

| Run | Tests | Dependency scan | Secret scan | Application image scan |
|---|---|---|---|---|
| [52504194642](https://github.com/VinayAcharya18/secure-ai-studio/actions/runs/52504194642) | PASS — 10 tests and full Compose smoke | PASS | FAIL — 3 candidates | FAIL — 53 HIGH, 0 CRITICAL (Debian base) |
| [52504926809](https://github.com/VinayAcharya18/secure-ai-studio/actions/runs/52504926809) | FAIL — Nginx startup connection reset during second deployment | PASS | FAIL — same 3 candidates, identified by redacted verbose scan | PASS — no HIGH/CRITICAL; 5 MEDIUM and 1 LOW in pip |
| [52505412697](https://github.com/VinayAcharya18/secure-ai-studio/actions/runs/52505412697) | PASS — 10 tests, deploy/rollback, RLS, edge controls, monitoring and native alert delivery/recovery | PASS | PASS — 4 commits scanned, no remaining reported leaks after 3 precisely reviewed historical exceptions | PASS — both blocking and warning scans reported 0 vulnerabilities in the application image |

The initial failures are preserved in workflow history and not hidden. No severity gate was relaxed.

## Remediations
- Replaced the Debian slim app image with Alpine and patched installed OS packages using apk; subsequent image scan had zero HIGH/CRITICAL results. Removed pip and its bootstrap bundle after installing runtime dependencies; the final Trivy scan reported zero vulnerabilities of the scanned severities across the app image OS and Python package targets. This is a point-in-time scanner result, not proof of absence of vulnerabilities. Other third-party Compose service images were not scanned by this workflow.
- Three Gitleaks matches were hashes of already reviewed non-secret candidates in the detect-secrets JSON report. Kept evidence, added exactly those historical fingerprints to .gitleaksignore, retained all rules, and ran the complete Git-history scan. See [triage](evidence/recheck-secret-review.md). No live credential was identified.
- The extended deployment experiment exposed a brief edge startup race. Both deploy and rollback now recreate the edge to refresh its upstream DNS and run a bounded readiness loop for API health and same-origin frontend. The workflow tests these actual scripts with distinct tags, records a prior job count, rolls back, and checks the job count retained. The tag rehearsal uses the same source at two tags, not two different production builds.

## Verified initial Compose checks
The first CI run passed 10 Python tests, compile checks, Compose configuration, the PostgreSQL RLS/worker credit-settlement check, edge health, same-origin UI, blocked public metrics and .env path, denied anonymous access, healthy independent monitor, API and monitor Prometheus scrapes, Alertmanager readiness and Grafana database health. The initial CI was nevertheless red because both security scans failed.

## Latest extended test results
Run 52505412697 on application commit `33deb7c642ac98a6fedb004e137578a4984d3b44` passed **all four jobs**. The following selected job-log lines are actual execution output (UTC timestamps retained); see the [tests job](https://github.com/VinayAcharya18/secure-ai-studio/actions/runs/52505412697/job/162437654785).

```text
10:55:29 Ran 10 tests in 2.787s
10:55:29 OK
10:56:37 Deployment smoke check passed: ci-previous
10:56:40 PostgreSQL RLS, cross-user denial, separate worker, credit settlement: PASS
10:57:05 Deployment smoke check passed: ci-current
10:57:29 Rollback smoke check passed. DB volumes retained.
10:57:30 PASS: database job count preserved through deploy and rollback
10:57:32 PostgreSQL RLS, cross-user denial, separate worker, credit settlement: PASS
10:57:32 PASS: Nginx -> API health
10:57:32 PASS: same-origin frontend, metrics blocked, secret path blocked, anonymous API denied
10:57:32 PASS: Nginx rejects oversized request (413)
10:57:32 PASS: Nginx rate-limits bounded burst (429)
10:57:32 PASS: live monitor connected and healthy worker
10:57:32 PASS: Prometheus ready
10:57:34 PASS: Prometheus scraping API
10:57:34 PASS: Prometheus scraping monitor
10:57:34 PASS: Alertmanager ready
10:57:34 PASS: Grafana database healthy
10:57:34 Full Compose smoke checks passed.
10:59:14 PASS: native Prometheus WorkerUnavailable firing
10:59:20 PASS: native Alertmanager webhook delivered
10:59:30 PASS: worker healthy after restart
10:59:45 PASS: native Prometheus WorkerUnavailable recovered
10:59:45 Native alert firing, webhook delivery and recovery verified.
```

The run also passed the [dependency job](https://github.com/VinayAcharya18/secure-ai-studio/actions/runs/52505412697/job/162437654377), [Gitleaks job](https://github.com/VinayAcharya18/secure-ai-studio/actions/runs/52505412697/job/162437654910), and [Trivy job](https://github.com/VinayAcharya18/secure-ai-studio/actions/runs/52505412697/job/162437654830). Gitleaks log states "4 commits scanned" and "no leaks found" after the reviewed fingerprint exclusions. Trivy scanned Alpine 3.25.1 and installed Python package metadata with zero findings in both configured scans. Neither tool establishes that a system is risk-free.

## Assignment acceptance matrix

| PDF task | Result | Evidence |
|---|---|---|
| 1. Background job queue | PASS — actual separate worker and transactional credit handling, durable SQL queue, 30-second simulation, retry/failure release and PostgreSQL worker integration | [Local report](TEST_REPORT.md), [recheck](RECHECK_REPORT.md), CI tests |
| 2. Infrastructure and deployment | PASS — eight Compose services, secret generation, reproducible deploy and tag rollback, retained job count | CI tests, [runbooks](RUNBOOKS.md) |
| 3. Monitoring and alerting | PASS — actual dashboard browser screenshot, simulated frontend fault alert and recovery, native Prometheus scrape, Alertmanager delivery, native worker alert recovery | [Dashboard](evidence/recheck-live-monitor-browser.png), [alert](evidence/recheck-alert-browser.png), CI tests |
| 4. Load test | PASS — Locust 50 users, both phases 50/50 HTTP successes and completed jobs, measured p95 8500 vs 540 ms at accelerated timing | [Locust report](RECHECK_REPORT.md), [raw results](evidence/locust-comparison.json) |
| 5. Postmortem | COMPLETE — fictional incident, 2 pages, credit refund plan, owners and priorities | [PDF](POSTMORTEM.pdf) |
| 6. Application / IP security | PASS — cross-user/anonymous/privileged access checks, before/after scraper and owner checks, direct PostgreSQL RLS/grants tests; real Nginx 403/404/413/429 controls | [Security register](SECURITY.md), [risk visual](risk-assessment.png), CI tests |
| 7. DevSecOps | PASS — functioning blocking pipeline, image scan, dependency scan and secret scan; two configured security alerts, IR runbook, documented initial failures and fixes | CI jobs, [runbooks](RUNBOOKS.md), [security policy](SECURITY.md) |

The native alert delivery test exercised WorkerUnavailable; the fictional frontend incident was independently tested with the local live dashboard, not a native Prometheus frontend alert injection. Production external paging and all other infrastructure security remain outside scope.

## Submission notes
All seven assignment implementations are present. The earlier 50-user Locust comparison uses accelerated synthetic generation outside Compose; the normal 30-second simulation and real browser workflow were independently measured in the earlier assessment environment. The actual independent-monitor screenshots, diagrams, findings, test methodology and 2-page postmortem are included. No production SLA claims are made. Production requires TLS, hardened distributed bot protection, immutable dependency/image locks, external paging, backups and approval controls. The repository is private for verification. The PDF asks for a public repo; the candidate decides when to publish after review and disclosure. Confirm that this EDXSO-branded brief is the intended assignment for the Conversely email.
