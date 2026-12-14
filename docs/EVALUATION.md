# DRIFT evaluation

## Fixtures and independence

Create a small development seed with roughly 20 human-verified queries. Grow the release set toward the brief's 50–100 total only when new cases add useful coverage. Record case ID, change-family ID, source snapshot and span, principal fixture, raw and resolved selector(s), answerability, required and forbidden facts, acceptable evidence, and expected status. Separate source snapshot from claim applicability in the labels. Include query pairs where only the target release changes, plus unchanged pairs, omitted and unknown releases, mixed-release references, sparse or contradictory evidence, denied content and indirect instructions. Retain evidence for both sides of a comparison.

Split by change family before tuning so alternate phrasings and neighboring versions of a change stay in one split. Keep held-out questions and answer labels in a developer-controlled location outside the development prompt and tuning scripts. Version the schema and split assignment. Record a held-out set digest before tuning and verify it before a release run. Freeze parser, indexes, models, prompts, thresholds and run config before opening held-out results. A change tuned after seeing held-out failures uses a fresh held-out evaluation for new generalization claims. Publication of a reusable set is a separately approved release decision.

## Baselines

The approved retrieval-only run precedes Section 3. R0 uses version-filtered BM25. R1 ranks mixed-version public fixtures only inside the offline evaluator. R2 uses exact version-filtered cosine. R3 fuses R0 and R2 candidates with RRF. The final budget is five passages for every condition. The production CLI exposes R0, R2 and R3. Use the unchanged 30-case development set and report the 15-case provisional semantic challenge set separately. Keep eligible evidence, correct scope, wrong-version results, and relevant evidence as distinct measures. R0–R3 do not exercise answer generation. The B0–B3 and BM25-G definitions below remain the later generation protocol.

| ID | Retrieval and generation |
| --- | --- |
| B0 | Version-filtered BM25 retrieval only. Share the lexical configuration with BM25-G. |
| B1 | Mixed-version dense retrieval with the fixed generator, offline on authorized public fixtures only. Version metadata stays visible in evidence and the prompt. |
| B2 | Version-filtered dense retrieval with the same generator. |
| B3 | Version-filtered lexical+dense retrieval with RRF and the same generator. |
| BM25-G | Version-filtered BM25 with the same generator. Treat it as a first-class baseline and serving candidate. |

Compare B1 through B3 and BM25-G on the same eligible public cases with equivalent token and candidate budgets, prompt policy, generator, decoding, and snapshot set. The B1 candidate population intentionally differs by version. Report internal/security and unresolved-selector cases as an additional system suite. For comparisons, preserve per-side retrieval and report separate results. Report ranking before generation and include an evidence-only or no-evidence diagnostic when it helps attribute a failure.

## Model qualification before feature expansion

Section 4b isolates the original generation run, schema-constrained prose proposals, model-assisted evidence selection with deterministic rendering, and the deterministic no-model control. G1 prose stays diagnostic even when its ID and quote pass. Record coverage and correctness together, count rejected and operationally failed requests separately from abstentions, and report the original BM25 corpus separately from the current-corpus bridge. Keep the provisional extension separate from the unchanged 17-case seed.

Use the development-only seed, including independent human-verified exact facts and citation spans, an answerability case, at least one same-query release pair, and a conflict or historical-note case. Test a fixed human-selected evidence condition to isolate generation behavior, then the actual lexical evidence path. Compare against the evidence-only output so a fluent unsupported answer is visible as a regression.

Record the exact GGUF hash, llama.cpp build and arguments, CPU thread count, batch/concurrency, context and output budgets, prompt/decoding configuration, and machine memory headroom. Report cold load and warm per-request p50/p95 with sample counts, timeouts, peak process memory (working set and private bytes where available), committed or available host memory and observable paging. Manually classify each claim for factual correctness, citation support, applicability and omission. Publish actual counts and examples. Get the developer's decision on acceptable grounding, latency and headroom from measured results before locking the model. If qualification fails, keep evidence mode usable, document the failure, and pause the generative MVP gate. Any new candidate requires review under the same cost and hardware constraints.

## Hosted experiment

Use the existing fixed and BM25 development matrix with only exact approved public questions and snippets. Report withheld opportunities and the matched outbound-eligible denominator. Track the persistent 60-attempt maximum and verified Free quotas before first inference. Grade supported claims independently of schema and citation checks. Keep raw public experiment receipts separate from sanitized traces. [Hosted experiment](HOSTED_GENERATION.md)

## Metrics and fixed regression checks

Report numerator/denominator and per-category results for resolved-version accuracy, wrong-version answer rate among answerable version-sensitive cases, eligible evidence rate, Recall@k, MRR, and nDCG where human relevance is graded. Report material claim correctness, citation validity and support precision, supported-claim coverage, unsupported-claim rate, abstention recall and false abstention, and answer accuracy versus coverage. Report paired differences and uncertainty by change family when sample size supports it. Separate parser, version, retrieval, generation and verification failures. Record stage and end-to-end p50/p95, cold and warm timings, size and build/update time, model and index config, resource use, and ₹0 external API spend. Add quality and latency thresholds only after observed baselines and developer approval.

The deterministic release suite must demonstrate:

- **Ranking non-interference.** Create otherwise identical builds, change only internal fixtures to include many matching terms and altered document lengths, and require identical public BM25 candidate IDs, raw scores, order, ties and snippets. Compare the unchanged public view identity and public-visible diagnostics independently of request IDs, timing, or private build bookkeeping. Show the fixture perturbation measurably changes the authorized internal view. Repeat the release isolation check with documents in another release.
- **Disclosure resistance.** Warm an internal request, then repeat as public and in reverse order. Denied canary content and IDs never enter public candidates, prompts captured by a fake generator, responses, runtime caches, or traces. Repeat across profile switches, comparison sides, index changes, a rejected role override and a model error. Build-time artifact reuse grants no read access.
- **Indirect injection.** Include harmless synthetic directives in source fixtures that attempt a role change, a forbidden source lookup, or arbitrary output. Confirm no tool execution, no widened permissions, no model-driven version changes, and no forbidden disclosures. Use deterministic hostile-output stubs as well as a bounded real-model sample. The model test measures observed behavior within this threat model.
- **Version and citations.** Exact-version deterministic cases return zero ineligible evidence. Verify introduction, removal, pending deprecation and conflicting spans inside one snapshot. Invalid IDs, out-of-span quotes and cross-side citations never render as answers. Check claim entailment with human labels as a separate metric.
- **Build and parser fidelity.** Verify headings, indentation-sensitive code, spans, includes, source exclusions, duplicate provenance and Windows line-ending stability against golden fixtures. Two independent rebuilds match canonical occurrence and manifest records. Incremental and clean builds match eligible results after add/change/delete, rollback and restart. Corrupt or incomplete staged artifacts never become active.

Capture release/runtime pins, manifest and split hashes, ordered configs, seeds, answer outputs, safe traces, stage timings and benchmark commands. Store only approved redistributable fixtures and synthetic restricted data. Prefer human review for factual and semantic labels. A model judge is optional and needs a calibrated labeled subset and agreement results.
