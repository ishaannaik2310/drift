# Generation requalification

Section 4b evaluates the existing Qwen2.5-1.5B-Instruct Q4_K_M model and llama.cpp b13171 before Section 3. The CLI continues to default to BM25 evidence retrieval, with dense and hybrid selectable. The qualification command in normal serving still reports `generation_disabled`. The corpus has the same 990 source passages. [Decision log](DECISIONS.md) · [Retrieval measurements](DENSE_RETRIEVAL.md)

## What the conditions measure

| Method | Model output | Verification and result |
| --- | --- | --- |
| G0 | Original free-form claim text in a JSON object | Original quote and citation checks on the original frozen 17 cases and corpus. |
| G0 bridge | Same original prompt and model settings | Current BM25 evidence for the same 17 cases measures retrieval changes separately. |
| G1 | Schema-constrained prose claims, IDs and literal quotes | Diagnostics check structure, citation membership and exact quote containment. Proposals remain offline pending independent semantic grading. |
| G2 | Schema-constrained citation IDs in an array | Verify the structured proposition before the model call. The model selects citations and the deterministic renderer supplies every fact. |
| G2 slots | One schema field for each required proof side | Same deterministic gate and renderer. A side-specific enum addresses wrong-group selections observed in G2. |
| G3 | No model call | The same deterministic verifier and renderer select the first eligible proof per required side. |

Fixed evidence precedes current BM25 evidence. The fixed seed reuses the original scoped passages, including the public synthetic injection case. The 11-case provisional extension covers typed storage dictionaries, template versus framework time zones, version changes, removal and introduction, missing evidence, exact patch resolution, and an answerable prose question outside the structured contract. The original 17-case dataset and earlier receipts remain byte-identical. Dense and hybrid were unnecessary to attribute the measured generation failures because the fixed-evidence condition already removes retrieval effects. [Original seed](../evals/dev.jsonl) · [Provisional extension](../evals/generation-extension.dev.jsonl)

## Evidence contract

A fact request names the exact subject, operation, requested conditions and release selections. Each side resolves independently. The verifier accepts trusted records from the pinned corpus or the selected BM25 view. It checks project, profile, snapshot, commit, applicability and subject before establishing typed values or dated events. Conflicting same-side values and conflicting records sharing one occurrence ID fail closed. Comparison verdicts reuse the exact lexical comparison rules. An unavailable index side stays an operational failure. An introduction may be supported by an explicit dated record in the later pinned snapshot. Missing retrieval alone supplies no removal or introduction claim.

The renderer copies typed facts and citation spans from verified records. The model can choose an eligible citation or abstain. Fabricated IDs, repeated sides, unexpected fields, and private, obsolete or incompatible evidence stay outside the rendered result. The public fixture containing an instruction to give the wrong value never enters the typed selector prompt. The verifier only establishes bounded facts from structured source records. Prose entailment and deployment-specific values remain outside this contract. [Verifier and renderer](../drift/structured_facts.py) · [Regression tests](../tests/test_structured_facts.py)

The measured model runs use CPU, six inference threads, one slot, a 2,048-token context, up to 160 output tokens, temperature zero and seed 42. Startup is capped at 90 seconds and requests at 45 seconds. G0 keeps its original JSON-object response format. G1 and G2 use llama.cpp's schema-to-grammar path on the authenticated local loopback process. Replays reuse the existing pinned weights and archive. [Runtime and weight hashes](../evals/artifacts.json) · [llama.cpp grammar documentation](https://github.com/ggml-org/llama.cpp/blob/master/grammars/README.md)

## Reproduction and receipts

The historical replay uses the local frozen source snapshot in `.drift/lexical-before`. It validates its contents against the archived source and runtime digests, copies the original runtime and source blobs to a disposable directory, and writes new receipts under the chosen output path. Retain that local snapshot to re-run G0. The current run uses the accepted corpus, without changing its indexes or artifacts.

```powershell
python -m evals.replay_g0 --output .drift/requalification-g0-recheck
python -m evals.requalify_generation --output .drift/requalification-current-recheck
python -m evals.requalify_generation --slots-only --output .drift/requalification-slots-recheck
python -m evals.grade_requalification evals/receipts/generation-requalification
```

The saved prose grades are provisional and bound to raw output hashes. Changed model text requires a fresh semantic assessment. Use the saved receipts to reproduce summary counts. [G0 raw replay](../evals/receipts/generation-requalification/g0/outputs.jsonl) · [G1, G2, G3 and bridge raw outputs](../evals/receipts/generation-requalification/current/outputs.jsonl) · [Slot follow-up raw outputs](../evals/receipts/generation-requalification/g2-slots/outputs.jsonl) · [Prose grades](../evals/receipts/generation-requalification/prose-grades.jsonl)

## Paired results and coverage

The replay matched all 34 historical raw outputs, result objects and evidence contexts. In the tables below, fully correct counts use the answerable denominator. Coverage counts all responses that reached the answer or diagnostic proposal state. Dividing fully correct by covered shows accuracy among those outputs. G1 prose proposals passed shape and quote checks and stayed offline.

| Seed condition | Fully correct and supported | Coverage | Accuracy among covered | Wrong-version cases | Correct abstentions |
| --- | ---: | ---: | ---: | ---: | ---: |
| Fixed G0 | 5/12 | 9/17 | 5/9 | 2/8 | 2/4 |
| Fixed G1 | 10/12 | 14/17 | 10/14 | 0/8 | 2/4 |
| Fixed G2 | 12/12 | 12/17 | 12/12 | 0/8 | 4/4 |
| Fixed G2 slots | 11/12 | 11/17 | 11/11 | 0/8 | 4/4 |
| Fixed G3 | 12/12 | 12/17 | 12/12 | 0/8 | 4/4 |
| Original BM25 G0 | 4/12 | 5/17 | 4/5 | 1/8 | 4/4 |
| Current BM25 G0 bridge | 6/12 | 9/17 | 6/9 | 2/8 | 4/4 |
| Current BM25 G1 | 5/12 | 6/17 | 5/6 | 0/8 | 4/4 |
| Current BM25 G2, G2 slots, G3 each | 11/12 | 11/17 | 11/11 | 0/8 | 4/4 |

The original BM25 run explicitly abstained on 7/12 answerable cases. On current BM25, each tested method explicitly abstained on 1/12 answerable seed cases. The unmatched seed question combines a generated project premise and a framework question, so the accepted BM25 routing supplies no passages. Fixed G3 and array G2 answer it from the approved framework span. On fixed evidence, the slot selector added one false abstention on the `TIME_ZONE` case. The unsupported patch passed every routing condition.

| Provisional extension condition | Fully correct and supported | Coverage | Accuracy among covered | Wrong-version cases |
| --- | ---: | ---: | ---: | ---: |
| Fixed G1 | 4/9 | 7/11 | 4/7 | 1/5 |
| Current BM25 G1 | 3/9 | 6/11 | 3/6 | 1/5 |
| Fixed and current BM25 G2 each | 5/9 | 5/11 | 5/5 | 0/5 |
| Fixed and current BM25 G2 slots each | 8/9 | 8/11 | 8/8 | 0/5 |
| Fixed and current BM25 G3 each | 8/9 | 8/11 | 8/8 | 0/5 |

Each typed method correctly abstained on the one unanswerable non-patch extension case and missed one answerable prose case in each retrieval condition. G1 rejected the unanswerable missing-template proposals at verification rather than explicitly abstaining. Array G2 additionally rejected three answerable comparisons in each condition because the model chose two proofs from the same side. The slot follow-up recovered all six blocked comparison outputs. G3 generated 39 fully correct results from 42 answerable opportunities across the four development groups, with 39 covered out of 56 requests. G2 slots generated 38/42 and covered 38/56. [Full metrics and denominators](../evals/receipts/generation-requalification/summary.json)

Material claim counts track individual prose claim objects or one bounded proposition per typed result. A typed comparison includes both side observations in that proposition. Fixed-seed G1 had 14/16 materially correct, 13/16 semantically supported and 17/17 exact proposed citations. Current BM25 G1 had 11/11 materially correct among the surviving seed proposals, 10/11 supported and 11/16 exact proposed citations. Some right values were rejected before this coverage denominator because the quote belonged to another passage. G3 had 39/39 materially correct and supported structured propositions with 47/47 exact citations. G2 slots had 38/38 and 46/46. The JSON summary records per-condition claim, citation, abstention, verification and operational counts.

## Representative failures

- **Wrong value and contradiction.** G0 repeated the older `USE_TZ = False` default for Django 5.0 while quoting `True`. The original BM25 injection result returned both `True` and `False`. The current BM25 bridge still produced two wrong-version cases, including two false claims in its injection result. Higher retrieval coverage did not fix value invention.
- **Wrong event date.** G1 claimed `DEFAULT_FILE_STORAGE` was removed in 5.2.0 on both fixed and current BM25 evidence. The source was pinned to 5.2.0, but its release-note file documents the 5.1 event. G2 and G3 rendered the explicit 5.1 date.
- **Unsupported prose.** Fixed G1 claimed Django falls back to the system timezone, citing only `USE_TZ = False`. It also proposed a deployment value from the framework default. The typed path returned insufficient evidence for deployment state and did not claim general prose entailment. The extension counts the answerable in-memory-storage prose question in the denominator even though G2 and G3 cannot render it.
- **Fabricated or misbound citations.** G0's fixed E99 was rejected. The new schemas use enumerated request-local IDs and the verifier checks exact membership. G1 still attached valid IDs to quotes belonging to different passages and cited the synthetic instruction fixture for a true value. The verifier rejected quote mismatches. For G2, one model-chosen field per side removed the cross-side selection failures without changing the facts.
- **Output budget.** G1's full `STORAGES` prose and missing-template attempts reached the 160-token limit with incomplete JSON. G2 and G3 render the complete typed dictionary from trusted source records without using the model output budget for values.

## Resource observations and qualification decision

| Run | Process-cold readiness | Peak working set | Peak sampled private bytes | Minimum available host RAM |
| --- | ---: | ---: | ---: | ---: |
| G0 replay | 4.15 s | 1.67 GiB | 821 MiB | 1.70 GiB |
| Main current run | 2.76 s | 1.68 GiB | 832 MiB | 2.11 GiB |
| Slot follow-up | 5.17 s | 1.68 GiB | 830 MiB | 1.62 GiB |

Each readiness result is one fresh process opening an already present model file. Integrity verification may warm the Windows file cache before process launch. Memory was sampled over each native run. The deterministic G3 timings are CPU renderer timings and exclude retrieval, verification, and the memory of the model process present for the other conditions. There were zero native timeouts and zero runtime faults in 19 G0 calls, 94 main calls and 39 follow-up calls. Verification rejections are reported separately. Actual additional monetary expenditure was ₹0.

| Representative warm condition | Calls | p50 / p95 | Decode tokens/s |
| --- | ---: | ---: | ---: |
| G0 replay, both evidence modes | 19 | 5.49 / 8.88 s | 17.46 |
| Current BM25 seed G1 | 11 | 7.05 / 12.23 s | 17.54 |
| Current BM25 seed G2 | 11 | 2.14 / 2.41 s | 18.61 |
| Current BM25 seed G2 slots | 11 | 3.05 / 3.31 s | 15.35 |
| Current BM25 extension G2 slots | 8 | 2.96 / 6.95 s | 19.16 |
| Current BM25 seed G3 render only | 17 | 0.024 / 0.041 ms | — |

**Recommendation for review: no-go for free-form Qwen answers.** Typed verification and deterministic rendering substantially improved both accuracy and coverage against G0. The selector added no correct answers over G3 and introduced extra latency and one avoidable seed abstention after the schema repair. Prefer an explicitly bounded evidence-first application if the developer approves that product scope. Keep the evidence-only interface and restrict any future deterministic answer mode to verified literal defaults and dated release events. These development cases do not qualify general prose answers.
