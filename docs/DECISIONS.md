# DRIFT decisions

Recorded 2026-12-13. [PROJECT_BRIEF.md](../PROJECT_BRIEF.md) preserves the original discovery handoff. The developer approved the foundational documents and subsequently authorized the first bounded implementation slice.

## Approved decisions and how the specification applies them

| ID | Decision | Rationale or deviation from the original proposal |
| --- | --- | --- |
| D1 | Use official Django settings, file storage and relevant release-note sources at the three pinned final release commits below. | One corpus supports a narrow benchmark with real defaults, removals and cross-version differences. Corpus content and parser fidelity remain to be verified. |
| D2 | Python 3.12, SQLite FTS5 BM25, CLI and loopback FastAPI. | SQLite replaces the prior PostgreSQL/pgvector candidate for this scale. One shared application core. No external index service. |
| D3 | BGE-small-en-v1.5, CPU ONNX Runtime, exact NumPy similarity and RRF are provisional. | Exact filtered search keeps the comparison inspectable. A higher-complexity ranker should first address a measured failure. |
| D4 | CPU llama.cpp with Qwen2.5-1.5B-Instruct is the first generation candidate. | Qualification moves ahead of further feature expansion. Human facts, memory, latency and grounding results determine whether it becomes the release model. |
| D5 | Use trusted public/internal fixture profiles and physically separate FTS5 indexes per release and profile. | A shared index with a query filter cannot isolate corpus-level lexical ranking statistics. Store source snapshot and claim applicability separately and test both boundaries. |
| D6 | Resolve versions explicitly, clarify or abstain as needed, and cite each comparison side separately. | Specification rule treats the shipped short tags as exact final-release aliases. A missing patch never resolves to a nearby tag. Version ranges prompt for a choice. |
| D7 | Keep all brief requirements for reproducible evaluation, safety and reporting. Add BM25-G to B0–B3. | A filtered lexical system with the same generator is a credible competitor. Use human-reviewed facts and family-disjoint locked evaluation data. |
| D8 | Local Windows-only development with Codex, zero additional spend, Firstmate inactive, Git publishing and hooks opt-in. | Defer generated-code execution, hosted infrastructure, enterprise IAM and elaborate frontend. Start with the native local quality gate. |
| D9 | Support verified incremental updates through validated index generations. | Reuse processing artifacts and rebuild affected small partitions. This keeps rollback, delete handling, and rank isolation auditable without an index service. This is a specification choice for review. |
| D10 | Implement Section 1 for the `USE_TZ` default on 4.2.0 and 5.0.0. Acquire only the necessary official files and notices. | 5.2.0 retains a reserved pin. Establish proposed development labels from the sources before retrieval work. The developer reviews the labels and authorizes any later phase separately. |

D11 (2026-12-14). The developer independently verified and approved the four USE_TZ facts. The [review record](../evals/use_tz.review.json) binds approval to the original proposal digest and six revalidated spans. Authorization covers one local CPU generation candidate and development-only paired qualification. Additional facts and semantic grades remain provisional pending human review.

D12. The developer accepted the [Section 2 no-go](CPU_QUALIFICATION.md). Preserve the raw runs, measurements, grades and artifacts as the immutable initial baseline. Move the approved bounded ingestion and lexical expansion ahead of any further generation experiment or Section 3. Add Django 5.2.0 and use the same development questions for the paired measurement. New facts remain provisional.

Section 2a uses source-derived symbols, conservative RST and Python extraction, and rule-specific lexical eligibility over six physical FTS5 indexes. A release event carries its event version separately from its pinned source snapshot. The old lexical results and qualification receipts are retained. [Measurement and remaining limits](LEXICAL_EXPANSION.md)

D13. The developer accepted the lexical measurements and approved the development facts. Revalidation checked 35 label-to-span references against 23 unique spans in the pinned corpus. The developer approved one final lexical slice for structured comparisons, multiline literals and citation-instruction handling. The dataset and earlier receipts remain archived as recorded. [Factual review receipt](../evals/retrieval.review.json)

D14. The developer accepted Section 2b, left new comparison labels provisional, and closed lexical development. Run the retrieval-only part of Section 4 ahead of Section 3. Evaluate R0 BM25, R1 offline mixed-version public dense, R2 eligible dense and R3 eligible hybrid on the existing corpus. The Qwen no-go still governs generated answers. R0–R3 produce evidence rankings only.

Section 4a matched the BM25 baseline on the established set and recovered six provisional challenge cases with dense or hybrid ranking. Fusion added no challenge hits beyond dense retrieval, and hybrid returned more evidence for unanswerable requests than BM25. The recommendation for review is to keep BM25 as the default and expose the other two modes explicitly. [Dense and hybrid report](DENSE_RETRIEVAL.md)

D15. The developer accepted Section 4a and its measurements. BM25 remains the default, dense and hybrid are selectable, and R1 stays in the offline public evaluator. The developer closed retrieval development and authorized bounded G0–G3 requalification of the existing Qwen model before Section 3. Normal serving stays evidence-only. Comparison and semantic challenge labels remain provisional.

Section 4b reproduced G0, and schema-constrained prose still made material errors. Deterministic rendering matched or exceeded model-assisted selection coverage on the bounded facts. The recommendation is to keep free-form Qwen generation disabled and review an explicitly scoped evidence-first contract. [Requalification results](GENERATION_REQUALIFICATION.md)

D16. The developer accepted the permanent no-go for the tested Qwen2.5-1.5B-Instruct configurations and chose G3 for supported structured facts, subject to release-level validation. The final approved candidate was Unsloth Qwen3-4B-Instruct-2507 Q4_K_M under the existing CPU runtime. The preflight stopped before acquiring weights because available physical RAM could not cover the candidate and a Windows reserve. The recommendation is to close generation research for the initial release and keep serving evidence-only until G3 release validation is approved and complete. [Final qualification report](FINAL_MODEL_QUALIFICATION.md)

D17. The developer permits opt-in, zero-cost Groq generation qualification on approved public development questions and pinned public evidence. Use GPT-OSS-120B with strict schema, a persistent 60-attempt cap and measured comparisons against Qwen and G3. The latest direction withholds inference calls. Serving remains evidence-only. [Kun critique, review and qualification report](HOSTED_GENERATION.md)

D18. The developer accepted the hosted integration and authorized one live Groq Free experiment on the 40 eligible pairs. The other 16 remain local. Use the frozen dataset, prompts, and thresholds, and preserve the persistent 60-attempt budget. Hosted serving and Section 3 remain outside this authorization. [Frozen live preflight](../evals/receipts/hosted-qualification/live/preflight.json)

The live runner stopped after 15 attempts on the first HTTP 400. Twelve replies passed deterministic verification and provisional semantic grading. No BM25 generation or direct prose incremental result was obtained. Keep hosted serving disabled. [Live outcome and Kun review](HOSTED_LIVE_QUALIFICATION.md)

D19. The developer authorized one unchanged diagnostic retry. It returned HTTP 200 and failed cross-release attribution. The original HTTP 400 remains unexplained. The qualification results are preserved and the ledger is at 16/60. Hosted serving stays disabled. [Diagnostic receipt](../evals/receipts/hosted-qualification/diagnostic-storages/result.json)

D20. The developer accepted the no-go for hosted serving and authorized one continuation covering only the 25 previously undispatched eligible pairs. Reconfirmed Free with paid billing disabled and the same effective quotas. Dispatch fixed InMemoryStorage first, then BM25 in original order, then the remaining fixed cases in original order. Use the original request hashes and verification. Continue after an allowlisted case-specific generation or transient failure without retrying it. Stop for account, quota, sensitive-response, shared schema, or unclassified request failures. Keep all earlier artifacts and the 60-attempt ledger. Kun’s critique prioritizes the one supported prose opportunity, separate cohort scores, and claim support independent of citation validity. [Recorded continuation order](../evals/receipts/hosted-qualification/continuation/preflight.json)

The continuation dispatched all 25 remaining pairs exactly once and passed 20. The combined hosted result was 32/40 versus G3 39/40, with one fixed-evidence prose gain and eight paired losses. The persistent ledger is at 41/60. Keep hosted serving disabled. [Completed qualification and final Kun review](HOSTED_CONTINUATION.md)

D21. The developer accepted the completed hosted no-go and closed generation research for the initial release. Revised Section 3 serves evidence independently and uses G3 for bounded structured answers, subject to release validation. Use one shared CLI/API boundary, FastAPI bound to Windows loopback, and a plain browser dashboard. Dense and hybrid stay selectable with existing BGE; BM25 stays the default. Surface archived RAG outcomes using an integrity-checked public projection. Keep the local and hosted LLM adapters offline and preserve all prior receipts. [Section 3 architecture review and runbook](SECTION3_APPLICATION.md)

D22 (2026-12-15). The developer accepted revised Section 3 and authorized the index lifecycle part of Section 5 and two dashboard corrections. Use independent candidates, one transactional catalog switch, and a sealed previous generation for rollback. Reuse exact parse inputs and partition-local embedding inputs. Reject rollback that would restore evidence restricted by the current generation, including changed spans in a mixed-access source. Keep the existing catalog and historical artifacts during verification. Use the installed BGE only and leave the held-out release gate pending separate approval. [Lifecycle runbook](IMPLEMENTATION_PLAN.md#5-harden-updates-and-verify-the-release)

D23 (2026-12-15). The developer authorized release freeze, security, operational reliability and held-out gates. The frozen local contract is recorded in [RELEASE_CONFIGURATION.md](RELEASE_CONFIGURATION.md), with configuration-material digest `7a792a2afcb8cd50aba8a9cc1f7547c2849a0bffd2953d784d805b8f478f258a`. The threat audit and Windows load measurements are recorded in [SECURITY_AUDIT.md](SECURITY_AUDIT.md) and [RELEASE_READINESS.md](RELEASE_READINESS.md). The held-out set is absent, so production readiness is blocked without inventing results. Live LLM serving remains disabled.

## Verified Django release pins

The official tags are annotated. The hashes below are the **resolved commit SHAs**, distinct from annotated tag object or tree IDs. Use commit-addressed source URLs and verify the commit again during the approved acquisition step.

| Release | Upstream tag | Commit SHA |
| --- | --- | --- |
| 4.2.0 | `4.2` | [`879e5d587b84e6fc961829611999431778eb9f6a`](https://github.com/django/django/commit/879e5d587b84e6fc961829611999431778eb9f6a) |
| 5.0.0 | `5.0` | [`617bcf611f3daa796e4054ba041089ece30a32fc`](https://github.com/django/django/commit/617bcf611f3daa796e4054ba041089ece30a32fc) |
| 5.2.0 | `5.2` | [`9e7cc2b628fe8fd3895986af9b7fc9525034c1b0`](https://github.com/django/django/commit/9e7cc2b628fe8fd3895986af9b7fc9525034c1b0) |

The architecture review resolved the tag metadata. Section 1 subsequently acquired and verified the bounded source files below. [Official Django license](https://github.com/django/django/blob/main/LICENSE)

## Section 1 implementation record

On 2026-12-14 local time, acquisition resolved both shipped annotated tags again and verified the returned commit targets. Each snapshot contributes its settings reference, framework settings source, project template and original license notice. The [offline manifest](../fixtures/django/manifest.json) records upstream Git blob IDs, raw SHA-256 digests and the UTC acquisition date. The upstream URL for each file is the repository URL followed by `/blob/{commit}/{path}`. The package pins the canonical file-list digest independently of the manifest. A CRLF working copy is accepted only if recovering LF recreates the pinned bytes. The snapshots retain the Django Software Foundation and individual contributors' BSD-3-Clause notices.

The parser accepts three single-line claims per release. It recognizes the normative default field under the exact RST setting heading, a framework assignment and a conditional template assignment. Other spans are outside its grammar. Source lines are one-based, and byte spans are zero-based with an exclusive end in the upstream blob. Only the evidence text between those offsets is quoted. The search field also includes setting, condition and heading terms. Simple lexical intent routing selects framework or template evidence before top-k. This is a bounded query interface. The runtime never reads development labels.

Each clean build writes six immutable SQLite partitions under ignored `.drift/` and activates them together in a local catalog transaction. Production CLI queries select the public view. Trusted offline tests add synthetic records and supply the internal profile. The initial build has three public records per release and no synthetic records. Sealed candidate generations support incremental reuse, activation, rollback and reader-safe retention. Automated pruning remains deferred. Request traces expose only stage outcomes and elapsed microseconds. Index view IDs hash that view's configuration and eligible canonical records. Timings and request IDs vary across runs.

## Architecture challenge and open decisions

- **The weakest part is applicability.** A change note can cite obsolete guidance inside a correct snapshot. Use a small, auditable classification policy and human-labeled counterexamples. A general-purpose claim-lineage graph would add work before proving a failure that spans and explicit applicability cannot handle.
- **The strongest rival is BM25-G.** Let it win if the data supports it. Keep hybrid as a reproducible comparison and choose the serving default after measured results.
- **A valid citation can still fail to support the answer.** Keep deterministic citation checks and a separate human-judged semantic measure. Qualify model quality using human-selected evidence before blaming retrieval.
- **Caches and mutable indexes are early complexity risks.** Skip runtime query caches and use rebuild parity before adding faster update paths. Preserve sensitive corpus-stat isolation even if it duplicates the tiny lexical index.
- **Pending evidence.** Parser/include fidelity, CPU model headroom, qualification thresholds, fusion settings, and serving default remain open. Hosted CI remains conditional on repository publication approval and verified zero spend.

The challenge reflects the refreshed Kun material as applied to DRIFT. It is a critique, not an external benchmark or approval. [Kun](https://github.com/kunchenguid/kun) · [Evaluation and review principles](https://x.com/kunchenguid/status/2102239379536433551)
