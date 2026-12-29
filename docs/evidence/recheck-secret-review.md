# Local source secret scan
Tool: detect-secrets (PyPI release, executed against all readable repository files except binary PNG/PDF, cached Python bytecode and manifest checksums).
Two unique candidate strings were inspected (the final rescan also flagged the first phrase repeated in this review document):
- docs/evidence/recheck-results.json line 9: the phrase "worker_cannot_read_passwords": "PASS" is a verification label, not a credential.
- scripts/init-env.py line 9: a static newline-separated port and timing configuration string; actual passwords are randomly generated at runtime and written only to ignored .env.
Confirmed secret findings: 0. This is a real local scan, not a Git-history scan. Gitleaks in CI and image scanning with Trivy remain pending.

## Git-history Gitleaks triage (private CI)

The first run failed, and the verbose redacted follow-up run 52504926809 identified exactly three generic-api-key candidates in the historical commit 4c3d3a686d074f0d053f2775c11330ea1246abce, all at lines 136, 145 and 154 of this scan's JSON evidence. Each matched a detect-secrets `hashed_secret` field: hashes of the reviewed non-credential labels/configuration above, not live credentials. The first two are identical because the first non-credential label appeared twice. The raw evidence was retained; only these exact historical fingerprints were placed in .gitleaksignore. No rule, directory, future occurrence, or other secret is excluded. All additional findings continue to fail CI. Run 52505412697 subsequently passed the Git-history scan (4 commits scanned; no remaining reported leaks).
