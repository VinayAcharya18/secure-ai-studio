# Blameless incident postmortem
**Case:** fictional EDXSO studio incident supplied in Assignment 1 (not an observed company event).  
**Severity:** High / customer-facing revenue and trust impact. **Time zone:** IST.

## Summary and impact
A manually deployed frontend pointed to a development address rather than the production API. Sign-up remained available but all Generate Video clicks failed; credits were deducted despite failure. Restoration occurred at 14:10. The supplied case records 312 failed generations with credits not yet refunded. The number of distinct affected users, amount of money, and exact credit quantity are unknown. Do not assume 312 unique users or 312 billable credits; reconcile authoritative ledger events. The impact window from first observed failure to rollback is 3 hours 50 minutes; detection via customer complaint took 2 hours 20 minutes.

## Timeline (fictional case)
| IST | Event |
|---|---|
| 10:05 | New frontend version manually deployed Friday. |
| 10:20 | Sign-ups work; Generate Video fails while credits are deducted. |
| 12:40 | First customer complaint via WhatsApp. |
| 13:30 | Developer identifies frontend calling http://localhost:8000/api. |
| 14:10 | Previous version manually restored; 312 failed generations; refunds outstanding. |

## Root cause and contributing factors
Direct cause: frontend environment configuration embedded a localhost URL into the production artifact. A browser resolves localhost to the visitor's own device, not the production backend. Credit deduction was not coupled to successful job completion. Contributing system conditions: manual release without immutable artifact promotion, no browser-path smoke test, no request/job correlation or credit reconciliation, and no synthetic monitoring of the generation entry path. Sign-up health was insufficient to indicate generation health. No individual is blamed; exact deployment and billing implementation are unknown.

## Detection and prevention
The demo uses same-origin /api, atomic job + credit reservation, and transactional success capture/release. A probe fetches the deployed HTML and JS, verifies the configured relative path and checks edge health every 15 seconds; Prometheus evaluates a 30-second alert threshold on a 15-second cadence. Expected configuration-failure detection is under 1 minute when services and scraper are healthy. Local accelerated alert evidence is in evaluation.json. This is a configuration and health probe, not a complete authenticated generation journey; add a dedicated production synthetic canary with test-only credits, status polling and final balance assertions. An API-only health check cannot see browser misconfiguration.

## Reconcile and refund affected users
1. Freeze unsafe deduction or route to prior build; preserve deployment digest, UTC/IST logs, request IDs and ledger snapshot with access controls.
2. Query attempts within 10:05–14:10 IST plus a bounded buffer; join generation IDs, user IDs, payment/credit events and success artifacts. Identify failed/no-success jobs with an unreversed debit. Deduplicate by generation ID and ledger event, not user.
3. Compare 312 known failures with the extracted attempts; investigate missing client-side requests or duplicated retries. Validate successful jobs and legitimate charges; do not refund them automatically.
4. Dry-run a reconciliation report for finance/product approval. For each confirmed wrongly charged job use a transaction and unique refund reference (incident+original debit ID); lock account, insert compensating entry, increment balance; never delete original ledger records. For reserved but not captured credits, release instead. Retry safely; audit actor, timestamp and reason.
5. Re-run dry run until no unmatched failures remain; compare balance deltas with refund ledger sum. Notify affected users privately, explain fix, credit restoration and contact channel. Do not promise exact money without billing verification.
6. For this demo: db.reconcile requeues expired leases, releases abandoned jobs or exhausted attempts; capture/release shares transaction with final job status. No real charges or refunds occur.

## Corrective action plan
| Priority | Owner (proposed role) | Action / validation |
|---|---|---|
| P0 | Release engineer | Roll back, block browser localhost config; same-origin build smoke test. |
| P0 | Backend engineer | Transactional reserve/capture/release with idempotency and lease fencing; concurrency tests. |
| P0 | Product/finance | Audit failed generation ledger, approve idempotent refund plan; verify balances. |
| P1 | SRE | Probe deployed frontend + authenticated generation canary; alert in 5 minutes, drill. |
| P1 | DevOps | CI gates, versioned image promotion, staging test, rollback tag, branch protection. |
| P1 | Security | Owner-scoped RLS, private artifacts, rate limits, secret/image/dependency scans. |
| P2 | Support lead | Status updates, incident contact channel, runbook practice and review after 7 days. |

## Follow-up and learning
Schedule a blameless review after reconciliation; confirm refunds, corrective action owners, evidence and deadlines. Track time to detect/mitigate, terminal failure rate, outstanding reservations, webhook routing and customer follow-up. Real deployment needs TLS, backed-up DB, alert delivery to on-call and restore exercises. All events in the source case are fictional.
