# Live hosted qualification

**No-go for hosted serving.** Groq accepted 14 of 15 dispatched requests. The first HTTP 400 stopped the frozen runner on the fixed-evidence `STORAGES` comparison. It dispatched 15 of 40 eligible pairs, with no retries. The other 25 include every BM25 pair and the fixed-evidence prose case that could establish a gain over G3. The run therefore demonstrates limited fixed-evidence feasibility and a fail-closed stop, with incremental capability unmeasured. [Run configuration](../evals/receipts/hosted-qualification/live/run.json) · [Raw public replies and sanitized traces](../evals/receipts/hosted-qualification/live/outputs.jsonl)

## Frozen methodology and coverage

Kun's initial critique was to count provider failures and abstentions separately, compare the same eligible pairs against the frozen baselines, review claim support independently of citations, and require supported value beyond G3 before enabling serving. The dry and live matrices matched exactly. The preflight records the source, runner, and prompt-code hashes, per-pair request hashes, and the operator-confirmed Free quotas. The only runner change before freezing was an explicit HTTP 402 stop and regression test. [Frozen preflight](../evals/receipts/hosted-qualification/live/preflight.json)

| Group | Eligible | Dispatched | Supported candidates | Eligible left undispatched |
| --- | ---: | ---: | ---: | ---: |
| Fixed seed | 12 | 12 | 11 | 0 |
| Fixed extension | 9 | 3 | 1 | 6 |
| BM25 seed | 11 | 0 | — | 11 |
| BM25 extension | 8 | 0 | — | 8 |
| Total | 40 | 15 | 12 | 25 |

The 16 other opportunities remained local. Eight used private or deployment-specific questions, four had unresolved release selectors, two lacked enough evidence for a comparison, and two had no eligible BM25 passage. The latter were answerable benchmark questions, including `InMemoryStorage`. They are retrieval misses. All 40 outbound-eligible cases were answerable. The model had no live unanswerable cases on which to demonstrate correct abstention. No dispatched response was a model abstention.

## Matched results

Counts show fully correct and supported results, followed by coverage. For prose coverage, the numerator counts proposals that passed deterministic gates. The hosted grades are provisional document-based judgments. In the 40-pair column, the 25 undispatched pairs contribute no coverage. The attempted column controls for that early stop.

| Method | Same eligible pairs, correct · covered | Same dispatched pairs, correct · covered |
| --- | ---: | ---: |
| Groq GPT-OSS-120B prose | 12/40 · 12/40 | 12/15 · 12/15 |
| Qwen G1 constrained prose | 22/40 · 31/40 | 12/15 · 14/15 |
| Qwen G2 citation array | 33/40 · 33/40 | 12/15 · 12/15 |
| Qwen G2 per-side selection | 38/40 · 38/40 | 14/15 · 14/15 |
| G3 deterministic | 39/40 · 39/40 | 15/15 · 15/15 |
| Qwen G0 original source and prompts | 9/23 · 12/23 | 5/12 · 7/12 |
| Qwen G0 bridge with current BM25 | 6/11 · 9/11 | No matched Groq dispatches |

G0 has seed-only comparisons. Across its 23 eligible seed pairs, Groq covered and passed 11/23, with all of those coming from fixed evidence. On the 12 fixed seed pairs actually dispatched to both, Groq passed 11/12 and G0 passed 5/12. The frozen G0 BM25 corpus differs from today's BM25. The fixed Groq injection case also excluded the synthetic passage used by the historical Qwen setup. These are matched questions with differing evidence or answer contracts. [Per-case matched comparison](../evals/receipts/hosted-qualification/live/matched-comparison.json)

All 17 raw material claims across 14 HTTP 200 replies were provisionally factual and semantically supported. All 17 citations matched an eligible pinned passage, release, and verbatim quote. The 12 gate-passing candidates contained 14/14 supported material claims. There were zero wrong-version replies across nine dispatched version-sensitive cases and zero contradictions across the 14 replies. The results provide no evidence about the unattempted cases. [Provisional grades](../evals/receipts/hosted-qualification/live/prose-grades.jsonl) · [Independent source-span audit](../evals/receipts/hosted-qualification/live/provenance-audit.json)

- **Correct version comparison.** The model stated that the `USE_TZ` framework default was False in Django 4.2.0 and True in Django 5.0.0. Each side cited its own normative default.
- **Correct prose rejected.** For `TIME_ZONE`, the prose and citations supported America/Chicago for the framework and UTC for the generated template. The typed fields contained bare text instead of Python string literals. Two replies failed this gate, including the single-value TIME_ZONE case.
- **Provider rejection.** Groq returned HTTP 400 on the fixed `STORAGES` comparison. G3 answered from the same fixed-evidence condition. The runner kept the status and sanitized quotas but discarded the provider error body, so the specific cause is unknown. The 25 skipped rows carry the same stop reason and `attempted: false`. They are undispatched cases, not 25 additional provider failures. [Groq API errors](https://console.groq.com/docs/errors)

## Operations and final Kun critique

The 15 HTTP attempts had p50/p95 latency of 0.984/1.746 seconds. On the 14 HTTP 200 responses, p50/p95 was 0.966/1.351 seconds. Those responses reported 7,302 prompt and 2,522 completion tokens, totaling 9,824. Usage for HTTP 400 was unreported. The first dispatch to final response took 7 minutes 2 seconds, including approximately 407 seconds of local quota pacing. The peak rolling minute reserved 7,988 of 8,000 tokens and 2 of 10 requests. There were no 429s, payment-required responses, timeouts, or retries. The ledger stands at 15/60 attempts. Additional expenditure was ₹0 under the operator-confirmed Free plan, without an independent invoice check. [Transport and budget receipt](../evals/receipts/hosted-qualification/live/transport-summary.json)

Kun's final review identified three limits on interpretation. First, operational coverage of 12/40 reflects both the model and the runner's stopping behavior. The completed head-to-head is 12/15 for Groq versus 15/15 for G3. Second, the direct prose opportunity stayed undispatched, and no BM25 output or live abstention was observed. Third, the missing sanitized provider error code prevents assigning the 400 to schema, model, quota or billing. The unchanged runner has no resume or subset option, and restarting would replay completed pairs. The original qualification run was preserved as recorded. Normal serving stays evidence-only, and Section 3 remains outside this review.

## One diagnostic retry

The operator supplied the original request ID for correlation. The dashboard showed the ID with no error body. The documented Chat Completions API offered no way to retrieve that failed response by request ID. A separate diagnostic runner verified the frozen request hash and captured only allowlisted error fields if an error recurred. It dispatched exactly one unchanged request under the confirmed Free quota. [Groq API reference](https://console.groq.com/docs/api-reference) · [Diagnostic receipt](../evals/receipts/hosted-qualification/diagnostic-storages/result.json)

The retry returned HTTP 200 in 1.167 seconds and reported 912 prompt and 384 completion tokens. Its conclusion that the `STORAGES` defaults match was factually correct, and both machine-readable values matched the pinned defaults. Its sole citation came from Django 4.2.0, leaving the Django 5.2.0 half unsupported by that citation. The verifier returned `wrong_release` for that attribution failure. Independent Kun review confirmed the distinction. The retry left the original HTTP 400 unexplained. [Provisional diagnostic grade](../evals/receipts/hosted-qualification/diagnostic-storages/provisional-grade.json)

The diagnostic stays separate from the scored matrix. The budget now stands at **16/60**, including **one diagnostic retry**, with additional expenditure still ₹0 on the confirmed Free plan. The no-go recommendation stands.
