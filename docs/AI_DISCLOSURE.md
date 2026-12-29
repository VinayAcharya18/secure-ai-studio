# AI assistance disclosure (candidate to review before submission)
ChatGPT (GPT-6.2) was used extensively to interpret the assignment, design the architecture, generate and revise application/worker/frontend code, database schema and RLS policies, Docker Compose, monitoring, CI/CD configurations, tests, baseline fixtures, diagrams and documentation; it also executed the available local tests, recorded measured outputs, and prepared the packaged repository. Code and reports are substantially AI-assisted. This is not a claim that Vinay authored or independently verified these items personally.

Verified by the AI in its evaluation environment: see docs/RECHECK_REPORT.md. Original SQLite tests and measured load, additional real PostgreSQL 16.2 RLS/grant checks, actual browser registration/generation/download/logout, actual live independent-monitor and alert screenshots, Locust before/after, pip-audit and detect-secrets were executed. The local environment had no Docker engine, so the assistant subsequently uploaded the project to the candidate-authorized private GitHub repository and ran actual GitHub Actions with Docker Compose, native Nginx/Prometheus/Grafana/Alertmanager, Gitleaks Git history, Trivy image scanning and dependency scanning. The assistant corrected findings and readiness failures; exact run outcomes and limitations are in [CI verification](CI_VERIFICATION.md). The candidate did not conduct or personally verify these tests merely by authorizing the assistant. The original monitor visual snapshots were state renders, the later recheck-*browser.png files are actual browser captures. Extended live worker verification also ran (three attempts, terminal failure, unchanged balance).

Candidate independent verification (fill only after you actually do it):
- [ ] Read and understand the code and architectural decisions; explain why a transactional SQL queue was chosen.
- [ ] Run the local tests and review raw results.
- [ ] Bring up Compose; inspect PostgreSQL role/RLS results and real edge behavior.
- [ ] Rerun Locust or k6, check Grafana and Prometheus/Alertmanager and review actual dashboard and alert screenshots.
- [ ] Run CI scans, review findings, resolve blocking failures or report them.
- [ ] Review and edit reports, confirm accuracy and understand outstanding risks.
- [ ] Record your own date, environment, specific commands and evidence honestly.

Only submit material you have personally reviewed, understand, and are permitted to submit under the assessment rules. Do not fill checkboxes for work you have not performed.
