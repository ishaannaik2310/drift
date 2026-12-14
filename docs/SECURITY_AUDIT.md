# DRIFT release threat-model gate

Scope is the single-user, Windows-native loopback deployment described in `RELEASE_CONFIGURATION.md`. This audit does not claim multi-tenant, internet-facing, OS-isolated, or timing-side-channel security.

| Attack surface | Protection tested or architectural control | Result and residual risk |
| --- | --- | --- |
| Cross-version contamination | Exact version resolution, per-release partitions, comparison snapshot tests | Passed. Mixed-version offline R1 remains evaluator-only. |
| Restricted-source leakage | Separate public/internal FTS5 and vector files, trusted profile, perturbation tests, rollback revocation checks | Passed. A local OS user with file access can read ignored artifacts. |
| Permission escalation | Request role headers, query fields and body overrides rejected | Passed. Internal profile is trusted launcher/test wiring. |
| Prompt or document injection | Source parsing is static, directives are inert, G3 ignores prose instructions, hostile citation tests | Passed for the bounded deterministic contract. No LLM serving is enabled. |
| Citation manipulation | Membership, exact span, applicability, release and side validation | Passed in deterministic tests. Human entailment remains separate. |
| Path traversal | Manifest allowlist, resolved paths, artifact path validation and no browser-controlled paths | Passed. Direct filesystem access is outside the application boundary. |
| Malformed and oversized requests | Strict Pydantic schemas, forbidden extra fields, 4,096-byte JSON limit, bounded fields | Passed. Sustained load still requires the operational receipt. |
| Browser XSS and unsafe rendering | `textContent`, same-origin assets, CSP, no inline script, `nosniff` | Passed in browser smoke checks. Browser and OS remain trusted. |
| Cross-origin and exposure | Loopback client and host checks, same-origin policy, no CORS, loopback Uvicorn binding | Passed. Host compromise is out of scope. |
| Credential exposure | No credentials in runtime path, traces, lab archive or responses, hosted and local LLM disabled | Passed by inspection and tests. Environment secrets are outside DRIFT’s boundary. |
| Logs and errors | Bounded status, request ID, safe stage and reason fields, raw exceptions suppressed | Passed. Query text is not logged by the application logger. |
| Dependency risk | Exact hashed requirements recorded; local package inspection | Versions are pinned. A fresh vulnerability database scan is unavailable without adding a service or tool. |
| Resource exhaustion | Body and field limits, one embedding slot, bounded candidate and token budgets, failure receipts | Partial. No distributed queue or host-level quota is claimed. |
| Concurrent activation | Catalog epoch compare-and-swap and one SQLite transaction | Passed, including Windows child-process interruption. |
| Revoked rollback | Sealed current permission record and mixed-access source checks | Passed in focused tests and Kun review. |
| Corrupted artifacts and vectors | Seal hashes, FTS integrity, lexical identity and vector binding checks | Passed. Power-loss durability remains untested. |

The remaining risks are local filesystem access, host-level denial of service, dependency advisories that require an external scanner, and abrupt power loss. These are release limitations rather than unverified security claims.
