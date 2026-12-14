# Hosted qualification continuation

**No-go for hosted serving.** The continuation dispatched all 25 previously undispatched eligible pairs exactly once. GPT-OSS-120B passed verification and provisional semantic review on 20/25. Across the whole 40-pair qualification, it scored 32/40 against G3’s 39/40. The one observed gain was a supported fixed-evidence explanation of `InMemoryStorage`. Eight cases that G3 answered failed hosted qualification. The diagnostic retry remains separate. [Matched comparison and per-case outcomes](../evals/receipts/hosted-qualification/continuation/matched-comparison.json)

## Scope and execution

The prior outputs, scores, diagnostic receipts, prompts, schemas, labels and verifier were preserved. The continuation reconstructed the original request hashes and verified that the 25 dispatches did not overlap prior attempts. The recorded order was fixed-evidence `InMemoryStorage`, all 19 eligible current BM25 pairs, then the other five fixed-evidence pairs. The user reconfirmed the same Groq Free organization and project, with paid billing disabled and effective limits of 10 requests/minute, 100 requests/day, 8,000 tokens/minute and 200,000 tokens/day. [Ordered preflight](../evals/receipts/hosted-qualification/continuation/preflight.json) · [Quota confirmation](../evals/receipts/hosted-qualification/continuation/quota-confirmation.json)

The continuation kept the existing transport, persistent ledger and deterministic verifier. It would continue after an allowlisted case-specific generated-JSON or transient error with no retry. Account, quota, billing, security, shared request-schema and unclassified rejections stop dispatch. The error capture keeps allowlisted code/type and stable descriptions. All 25 continuation responses were HTTP 200, so no live continuation error body was captured. The original run's unexplained HTTP 400 is its only provider rejection. [Continuation raw replies and sanitized traces](../evals/receipts/hosted-qualification/continuation/outputs.jsonl) · [Original run and diagnostic](HOSTED_LIVE_QUALIFICATION.md)

## Matched results

Cells show correct and fully supported results followed by coverage. Hosted and Qwen prose coverage counts gate-passing candidates. Original columns use the 15 attempts rather than treating the 25 then-undispatched pairs as model failures. Combined results describe the two separately executed runs. G0 is seed-only. The G0 bridge uses current BM25 and has only the 11 eligible BM25 seed pairs.

| Method | Original, matched attempts | Continuation, matched attempts | Combined, eligible pairs |
| --- | ---: | ---: | ---: |
| Hosted GPT-OSS-120B | 12/15 · 12/15 | 20/25 · 20/25 | 32/40 · 32/40 |
| Qwen G0 frozen | 5/12 · 7/12 | 4/11 · 5/11 | 9/23 · 12/23 |
| Qwen G0 current BM25 bridge | — | 6/11 · 9/11 | 6/11 · 9/11 |
| Qwen G1 constrained prose | 12/15 · 14/15 | 10/25 · 17/25 | 22/40 · 31/40 |
| Qwen G2 citation array | 12/15 · 12/15 | 21/25 · 21/25 | 33/40 · 33/40 |
| Qwen G2 per-side selection | 14/15 · 14/15 | 24/25 · 24/25 | 38/40 · 38/40 |
| G3 deterministic | 15/15 · 15/15 | 24/25 · 24/25 | 39/40 · 39/40 |

All 35 continuation claims and all 52 combined raw claims were provisionally factual and semantically supported. Each of the 52 citations was exact and applicable in the source audit. The 32 gate-passing proposals contained 40 supported material claims. No wrong-version answers were observed on the 25 version-sensitive pairs, no contradictions appeared in the 39 replies, and no model abstentions appeared in the 40 attempts. Every eligible pair was answerable, so the study offers no hosted estimate of correct abstention. The single HTTP 400 and seven typed verification failures account for the eight non-passing pairs. [Provisional continuation grades](../evals/receipts/hosted-qualification/continuation/prose-grades.jsonl) · [Source and transport audit](../evals/receipts/hosted-qualification/continuation/transport-summary.json)

The 16 excluded opportunities stayed local. Eight concerned private or deployment-specific questions, four had unresolved release selectors, two lacked evidence for a comparison, and two were answerable cases for which BM25 supplied no eligible passage. Neither retrieval miss entered a hosted prompt. The historical synthetic injection passage stayed local in both live conditions. The comparison tests therefore differ from the historical model prompt when that fixture was present.

## Incremental capability and failures

- **Supported prose.** GPT-OSS-120B correctly explained that `InMemoryStorage` does not persist files and can speed tests by avoiding disk access. The one exact Django 5.2 source supports both clauses. G3 abstained in that fixed condition. BM25 returned no eligible passage for the same question. The observed gain is one passage-grounded explanation, with no BM25 gain over G3.
- **Multi-passage comparison.** The model passed the two release-side `USE_TZ` comparisons, with separate applicable citations in fixed and BM25 conditions. G3 already passed both. Among eight eligible pairs that supply both sides for the framework/template `TIME_ZONE`, release `USE_TZ`, unchanged `STORAGES`, or removed storage setting comparisons, Groq passed 2/8 and G3 passed 8/8. Five had correct prose and exact side citations but failed typed checks. The remaining case was the original fixed `STORAGES` HTTP 400. The distinct diagnostic response reached the right conclusion with incomplete two-sided citation coverage and does not replace that outcome.
- **Typed contract.** The two `TIME_ZONE` questions emitted bare string values with fixed and BM25 evidence, for four rejected replies. The frozen literal reader rejected `America/Chicago` and `UTC` as unquoted expressions. A diagnostic parse of explicit quoted literals recovered the intended value types, with all grades and results preserved. In the other rejections, BM25 `STORAGES` emitted escaped dictionary quotes, BM25 removal emitted a bare backend string, and fixed-evidence removal supplied the setting identifier in place of the old backend value. Strict JSON structure was respected in the continued HTTP 200 replies. Checking the content of their typed fields remains necessary. [Typed and transport failure breakdown](../evals/receipts/hosted-qualification/continuation/failure-analysis.json)

## Operations and final Kun review

The continuation’s 25 HTTP 200 attempts had **1.016 s p50 / 1.675 s p95** and reported **19,803 tokens**. The original phase had **0.984 s p50 / 1.746 s p95** across 15 attempts and reported **9,824 tokens** across 14 successes. Across 40 qualification attempts, latency was **0.998 s p50 / 1.675 s p95** and observed usage was **29,627 tokens** across 39 responses. Provider usage for the original HTTP 400 was unavailable. The diagnostic’s 1,296 tokens remain separate. Peak continuation rolling reservations were 2 requests and 7,988 tokens per minute. Local quota pacing accounted for about 694 of 721 seconds. The persistent budget stands at **41/60** attempts including the one diagnostic retry. Additional expenditure was **₹0** on the operator-confirmed Free plan. [Transport measurements](../evals/receipts/hosted-qualification/continuation/transport-summary.json)

Kun’s final review verified the undispatched set and confirmed one paired gain, eight losses and 31 ties against G3. The original interruption and revised order, frozen contract differences across Qwen methods, question families repeated across conditions, and the absence of hosted negative controls limit generalization. The most important new capability is narrow and depends on fixed evidence. Broad prose and multi-passage improvement remain unsupported by this benchmark. Keep hosted serving disabled and retain G3 as the preferred structured answer approach subject to release-level validation. Section 3 remains outside this review.

## Verification

All 84 deterministic tests passed, including the 83 existing behaviors and one continuation stop-policy test. Compilation and whitespace checks passed. Hash checks verified the frozen requests and original receipts, and historical re-scoring reproduced the stored results. The ledger and receipts showed exactly 25 unique new dispatches. The normal CLI still reports `generation_disabled`.
