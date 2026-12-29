# Security assessment and findings
Scope: our owned local fictional studio only, ports 18700-18702 during evaluation. No third-party, EDXSO, Conversely, production or customer systems were tested. Threat model: unauthenticated browser, a registered user attempting cross-account access, automated scraping, a compromised release/dependency, and an internal service compromise.

## Attack surface and trust boundaries
| Asset / entry | Threat | Control | Evidence |
|---|---|---|---|
| /, /app.js, /style.css | exposed prompt logic, endpoints, token | public source only, CSP, no embedded secrets; app tokens in memory only | unit test and bundle checks |
| /api/challenge, /register, /login | bot signup, credential guessing | short-lived, single-use SHA-256 proof-of-work challenge; body limits, per-route throttling, PBKDF2, generic login errors | challenge and replay tests |
| /api/generate | credit abuse, duplicate submits, invalid input | bearer auth; server-side price 1; key required; atomic reserve; per-user throttle | concurrency/idempotency unit test |
| /api/jobs, /jobs/{id}, /download | horizontal escalation, bulk extraction | owner filter, bounded listing, 404 for other owner; PostgreSQL RLS; no public object path | before/after security test, real PostgreSQL RLS test passed |
| /api/admin/stats | vertical escalation | admin-only role check; no public admin provisioning | 403 retest |
| /api/me, /logout | account/session theft | opaque random token hash in DB, expiration, revocation; no persisted browser token | logout unit test |
| /metrics, monitor pages | internal operational data leak | edge blocks metrics; monitoring ports loopback; observer only job status and timestamps | full Compose test: blocked metrics and secret path |
| Database / queue / worker | unauthorized rows, tampering, credit race | separate roles, RLS on jobs/accounts/ledger, transaction atomicity, worker-only status mutation, lease fencing | SQLite logic verified; real PostgreSQL 16.2 grants and RLS passed |
| Internal manifest storage | public storage leakage | result stored in job row; authenticated owner download; no external object store or presigned URL | owner and cross-owner download test |
| CI / build / secrets | leaked secrets, vulnerable artifacts | ignored generated .env, scans fail closed, container user non-root, security gates | private CI executed; see CI_VERIFICATION.md |
| Third-party services | credential/data exposure | none used; simulation runs entirely locally | no external integrations |

Browser visibility: route names, public configuration, HTTP status, its own prompt and jobs are observable and not secrets. A bearer session is sensitive and exists in browser memory; XSS can still steal it. Backend implementation, stored artifacts belonging to other users, paid logic and database credentials are not returned to browser. Network responses and public JS can be inspected by any browser agent, so never put proprietary workflows or secrets there. Public content remains copyable; rate limits and lightweight proof-of-work raise scraping cost, not guarantee prevention. IP throttling can impact shared NAT and distributed bots can evade it; add adaptive edge controls/managed WAF, verified account controls, central Redis or DB quotas across API replicas and tailored bot challenges for internet deployments.

## Findings register
Baseline B1/B2 is an explicitly isolated, fictional insecure comparison fixture in scripts/evaluate.py, never part of the deployable image. It demonstrates control effect, not a vulnerability found in someone else's application.
| ID | Severity | Asset | Evidence/impact | Remediation/owner | Retest status |
|---|---|---|---|---|---|
| F-01 | High | Job/artifact | Missing owner check in B1 returns a foreign record (200), exposing IP | Backend: owner predicate and PG RLS; auth download | SQLite/API denied 404; real PostgreSQL RLS passed |
| F-02 | High | API/content | B2 serves all bulk requests with no limit; scraping and resource abuse | Platform: Nginx and API throttling; bounded listing; challenge | Local API and Nginx bounded burst both produced 429; Nginx 413 body limit passed |
| F-03 | High | Credits | Synchronous charge design risks lost credit and retry double charge | Backend: transaction+unique ledger+idempotency+lease token | Unit tests pass |
| F-04 | High | Frontend config | localhost route can break generation while signup functions | DevOps: relative path, smoke and independent probe | Alert and restore exercised |
| F-05 | High | PG permissions | RLS only effective with non-owner roles and correct policies | DBA: separate role grants, force RLS, direct policy test | Actual PostgreSQL direct role tests and Compose RLS test passed |
| F-06 | Medium | Sessions | Replay/stolen token risk | Backend: random token, hash, time expiry, logout; add TLS/MFA for production | Revocation tested; TLS not configured |
| F-07 | Medium | Dependencies/images | Known vulnerabilities may ship | DevSecOps: pip-audit and Trivy gates, Gitleaks | All three CI scans passed; original image findings fixed and 3 exact scan-report hash matches triaged |
| F-08 | Medium | Bot detection | Challenge only increases cost; distributed scraping remains possible | Platform: adaptive bot signals, central counters, WAF | Local challenge validated; residual risk |
| F-09 | Medium | Secrets | Demo .env and privileged DB role exposure if host compromised | Platform: random credentials and separate roles; use secret manager, rotate | Config review only |
| F-10 | Medium | Internal monitoring | No production paging or retention policy | SRE: Alertmanager local webhook; external on-call integration and retention | Local monitor fired; native WorkerUnavailable firing, webhook and recovery verified |

## Test method
1. Execute unit test suite on fresh SQLite files; use two synthetic users and runtime-generated passwords. Exercise authentication, logout, IDOR, admin access, credits, idempotency, retries, stale leases, oversized input, path block, bot challenge and public source.
2. Run baseline fixture then hardened API with one owned job, use other user's bearer; test status/download/admin and unauthenticated route.
3. Access baseline public fixture and hardened authenticated listing 130 times sequentially over loopback. Record accepted/429; no distributed load, no real systems or bypasses.
4. Inspect /app.js for DB URIs/password references/internal workflow marker and broken localhost. Public relative API config is not secret.
5. Inject bad frontend API_BASE into own local file, wait for independent monitor alert, then restore original bytes; record time and recovery.
6. PostgreSQL Compose integration: run scripts/postgres-check.py, which intentionally omits owner predicate to demonstrate RLS policy, with different owner and no owner context. Actually run on PostgreSQL 16.2 with separate roles and process; see RECHECK_REPORT.md. Subsequent Compose container RLS check passed.
7. Scan full Git history and built image/requirements in CI. Scanner failures must block release. Local pip-audit and detect-secrets scan results are attached; no vulnerability-free claim is made.

## Release policy
Block: failed tests, incorrect frontend path, PG RLS test failure, any untriaged or genuine secret finding, any pip-audit vulnerability, HIGH/CRITICAL Trivy result or failed blocking scanner. Report LOW/MEDIUM image findings as warnings for owner review. Pin approved digest and third-party action SHAs in production; configure branch protection with required checks and manual deployment approval. No CI workflow automatically publishes/deploys externally.

## Updated verification
See [re-verification report](RECHECK_REPORT.md) for actual PostgreSQL role/RLS, browser, Locust, dependency scan and secret-scan evidence. See [CI verification](CI_VERIFICATION.md) for subsequent actual container and scanner verification.
