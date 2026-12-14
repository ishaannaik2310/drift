# DRIFT implementation plan

Sections 1–2b, 4a, 4b and revised Section 3 are accepted. The larger local model stopped at its hardware gate. The hosted qualification closed generation research for the initial release. D22 authorizes the Section 5 lifecycle slice and dashboard corrections. Held-out evaluation and publication require separate authorization. Run commands from the project root in Windows PowerShell.

## 1. Reproducible lexical evidence

**Depends on** approval of this specification and explicit approval to acquire the pinned source slice. Start with the `USE_TZ` framework default in Django 4.2 and 5.0. Verify it independently from the generated project template setting. Record [proposed development passages and facts](../evals/use_tz.proposed.json) before parsing and submit them for human review. Add the three commit pins, source allowlist, license capture and corpus manifest. Build the smallest slice of parsing, version resolution, trusted principal selection, physically separate FTS5 partitions, and CLI evidence output that exercises real fixtures. Cover exact releases, unsupported patch versions and initial applicability classification.

```powershell
python -m drift corpus verify --manifest fixtures/django/manifest.json
python -m drift index build --manifest fixtures/django/manifest.json
python -m drift query --project django --version 4.2.0 --mode evidence --query "What is the default for USE_TZ?"
python -m drift query --project django --version 5.0.0 --mode evidence --query "What is the default for USE_TZ?"
python -m unittest tests.test_ingest tests.test_versions tests.test_lexical tests.test_authorization
```

**Exit and failure handling.** Produce a citable real passage with commit, heading and span. The same question on both versions yields different correct applicability evidence. Both trusted profiles resolve to distinct physical indexes. Public BM25 score and rank invariance passes. A clean rebuild preserves IDs across source checkout line endings. A missing or changed source pin, lost evidence, path escape or required parse failure blocks the build. If reStructuredText fidelity is inadequate, show concrete losses and seek approval for a narrower parser input or revised scope.

## 2. Qualify CPU generation

**Depends on** a working lexical slice, approved local runtime/model acquisition, and human approval of development-only gold evidence and facts. Run the provisional llama.cpp CPU and Qwen2.5-1.5B-Instruct model with fixed evidence and then lexical evidence, following [Evaluation](EVALUATION.md). Try missing-model, timeout and invalid-output paths.

```powershell
python -m drift eval qualify --dataset evals/dev.jsonl --config evals/qualification.json
python -m unittest tests.test_generation tests.test_citations
```

**Exit and failure handling.** Record exact binary/weights and config hashes, memory and latency measurements, and per-case human grading. Obtain a model go/no-go from those measurements before proceeding with the generative MVP. A failed candidate leaves retrieval usable. Pause the generation gate and bring the evidence back for review before trying another model. No paid fallback.

## 2a. Expand and measure lexical retrieval

The Section 2 candidate received a no-go. Build and validate an evidence-only corpus across the three approved release commits. Compare the development questions against the frozen Section 1 retrieval results. Review the provisional facts and remaining misses before choosing the next task. The prior qualification command now returns `generation_disabled`.

```powershell
python -m drift corpus verify --manifest fixtures/django/manifest.json
python -m drift index build --manifest fixtures/django/manifest.json
python -m evals.evaluate_retrieval --output .drift/lexical-recheck
python -m unittest discover -s tests -v
```

## 2b. Compare evidence and parse multiline literals

Revalidate the approved Section 2a facts against the pinned bytes. Compare framework and template literals within one release, or compare explicit release sides using one catalog read and separate evidence budgets. Keep event versions distinct from citations and applicability. Use the existing source corpus and record new development cases separately from the paired lexical measurement. [Comparison results](LEXICAL_COMPARISONS.md)

```powershell
python -m drift corpus verify
python -m drift index build
python -m drift compare --project django --subject STORAGES --from 4.2 --to 5.2
python -m evals.evaluate_comparisons --output .drift/lexical-comparison-recheck
python -m unittest discover -s tests -v
python -m compileall -q drift tests evals
```

Stop for review of the new comparison cases and evidence contract before the next phase.

## 4a. Measure dense and hybrid evidence retrieval

Use the approved BAAI model, CPU ONNX Runtime, exact cosine and RRF. Measure R0–R3 with the same evidence-only top-k budget and the unchanged lexical benchmark plus a separately labeled development challenge set. Record truncation, resources, ranking quality and partition-isolation tests. Review the results before choosing a serving default or continuing to Section 3.

```powershell
$DriftPython = '.\.drift\retrieval-venv\Scripts\python.exe'
& $DriftPython -m drift index embed
& $DriftPython -m drift query --project django --version 5.2 --mode evidence --query "What is the default for USE_TZ?" --retrieval hybrid
& $DriftPython -m evals.evaluate_dense --output .drift/retrieval-eval-recheck
& $DriftPython -m unittest discover -s tests -v
```

## 4b. Requalify generation on bounded structured facts

Replay G0 with the frozen original inputs. Compare schema-constrained prose (G1), model-assisted citation selection with deterministic verification and rendering (G2), and deterministic rendering alone (G3). Use the unchanged qualification seed and a separate provisional extension. Run fixed inputs first and then the accepted BM25 evidence path. Keep all conditions outside normal serving while the developer reviews coverage and errors.

```powershell
python -m evals.replay_g0 --output .drift/requalification-g0-recheck
python -m evals.requalify_generation --output .drift/requalification-current-recheck
python -m evals.requalify_generation --slots-only --output .drift/requalification-slots-recheck
python -m unittest discover -s tests -v
```

## 4c. Final larger-model qualification

The developer authorized one Qwen3-4B-Instruct-2507 Q4_K_M experiment with the existing G1 and G2 per-side contracts, contingent on native Windows memory headroom. Keep the same 17-case seed and 11-case development extension, fixed evidence and current BM25, and G3 comparison. The pre-acquisition RAM check failed. Release validation for bounded deterministic answers requires separate approval. [Hardware receipt and disposition](FINAL_MODEL_QUALIFICATION.md)

## 4d. Hosted generation experiment

Stage the opt-in Free Groq GPT-OSS-120B experiment on the pinned development seed and extension. Compare fixed and BM25 evidence with the existing Qwen and G3 receipts. Audit egress, rate limits, verification, and coverage before any serving decision. The latest developer direction allows metadata discovery and local qualification checks, with live calls paused. [Hosted qualification protocol](HOSTED_GENERATION.md)

## 3. Deliver the end-to-end local MVP

D21 closes generation research for this release. Use approved pinned application wheels, shared public CLI and FastAPI wiring, and G3 for supported exact defaults and dated events. Serve evidence independently, preserve two-sided comparisons, and render the four dashboard views with local static assets. The RAG Engineering Lab reads a fixed public projection from reviewed receipts. Expose bounded statuses, safe trace timings, release pins and readiness.

```powershell
$DriftPython = '.\.drift\retrieval-venv\Scripts\python.exe'
& $DriftPython -m pip install --require-hashes -r requirements-app.txt
& $DriftPython -m drift serve --host 127.0.0.1 --port 8765
# Use another PowerShell session for checks.
Invoke-RestMethod http://127.0.0.1:8765/readyz
& $DriftPython -m unittest discover -s tests -v
& $DriftPython -m compileall -q drift tests evals
```

**Exit and failure handling.** Validate API/CLI parity, evidence scope, conflict and abstention handling, unavailable vector artifacts, and disabled LLM generation. Re-run development retrieval and comparisons to a fresh destination and re-score archived generation receipts offline. Exercise all four dashboard views in a local Windows browser. Review the result before release hardening. [Application runbook](SECTION3_APPLICATION.md)

## 4. Measure dense and hybrid retrieval

**Depends on** the working MVP and approved project-local dense dependencies and artifacts. Implement CPU ONNX embeddings, eligible exact NumPy similarity, and RRF with explicit config. Add the B1 public-only offline control and keep B0 and BM25-G selectable. Freeze the candidate methods and record tuning on development families only.

```powershell
python -m drift eval run --dataset evals/dev.jsonl --baselines B0,B1,B2,B3,BM25-G
python -m unittest tests.test_dense tests.test_fusion tests.test_authorization
```

**Exit and failure handling.** All five runs complete over comparable cases with ranked evidence, memory and latency receipts. Tests prove that the dense and fused paths never score or return out-of-scope candidates. If hybrid adds little, preserve the benchmark and report the negative result. Adopt a serving default only with developer approval based on evidence.

## 5. Harden updates and verify the release

**Authorized lifecycle slice.** Run from the project root with the existing Windows Python 3.12 environment and BGE assets. Use a new local catalog path to verify both rebuild and rollback independently of the application store.

```powershell
$DriftPython = '.\.drift\retrieval-venv\Scripts\python.exe'
$IndexRoot = ".drift/lifecycle-demo-$([guid]::NewGuid().ToString('N'))"
& $DriftPython -m drift corpus verify
& $DriftPython -m drift --root $IndexRoot index build --with-embeddings
$Candidate = & $DriftPython -m drift --root $IndexRoot index prepare | ConvertFrom-Json
& $DriftPython -m drift --root $IndexRoot index status
& $DriftPython -m drift --root $IndexRoot index activate $Candidate.generation
& $DriftPython -m drift --root $IndexRoot index rollback
& $DriftPython -m drift --root $IndexRoot query --project django --version 5.0 --mode evidence --retrieval hybrid --query 'What is the default for USE_TZ?'
& $DriftPython -m unittest discover -s tests -v
& $DriftPython -m compileall -q drift tests evals
node --check drift/dashboard/app.js
git diff --check
```

**Exit and failure handling.** Incremental results match a clean rebuild including deletion. A failed prepare leaves the active pointers intact. After `catalog_changed`, prepare again from the new active generation. After an active artifact fails integrity checks, roll back to the previous valid generation where its permission scope allows it, or prepare with `--rebuild` to skip artifact reuse. Rollback checks the current permission record and refuses to restore revoked public evidence. Unsealed legacy catalogs remain readable and have no managed rollback target until two sealed generations have been activated. Interrupted scratch directories and retired artifacts remain outside the active pointers. Keep them available until readers have finished. Automated pruning and abrupt power-loss validation are deferred.

**Separate release gate.** Freeze the evaluation inputs and approve thresholds before accessing the held-out set. Run the full threat-model and [release invariants](EVALUATION.md) checks before publishing. Record configurations, costs, case-level failures and absolute outcomes. A safety regression blocks release. After held-out-informed changes, use a fresh held-out set for another generalization claim.

## Local quality gate and zero-cost CI

For each code slice, run targeted tests and the full small deterministic suite, compile the package, check whitespace changes and review the full diff including new files. Use fixture-backed API, policy, parser, cache and generation-stub tests without models or external services. Keep the full native model run as a local release gate. Pin approved project dependencies and record how to reproduce the environment. A lint/type-check tool may be considered only after approval and an identified need.

Use those same deterministic commands for CI. Keep the local Windows gate authoritative for private development and any workflow with uncertain billing. If GitHub publication and CI are later approved, run one short fixture-only Python 3.12 job on a standard GitHub-hosted Windows runner in an approved public repository. Use read-only job permissions, pinned action SHAs, a timeout, no model downloads, no secrets, and no paid runner, artifact or cache requirements. Do not activate hosted CI on a private repository unless a hard zero-spend configuration is independently verified. [GitHub Actions billing](https://docs.github.com/en/billing/concepts/product-billing/github-actions) · [Actions security](https://docs.github.com/en/actions/reference/security/secure-use)
