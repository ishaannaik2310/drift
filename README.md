# DRIFT · Version-aware evidence engineering

[![Deterministic CI](https://github.com/ishaannaik2310/drift/actions/workflows/ci.yml/badge.svg)](https://github.com/ishaannaik2310/drift/actions/workflows/ci.yml)

DRIFT is a Windows-native technical documentation retrieval system that answers supported Django questions with deterministic, source-grounded evidence. It is a v1.0 engineering release for bounded single-user local deployment—not a hosted product or a production-readiness claim.

![RAG Engineering Lab](docs/screenshots/engineering-lab.png)
![Version comparison](docs/screenshots/version-comparison.png)
![Verified answers](docs/screenshots/verified-answers.png)
![Evidence search](docs/screenshots/evidence-search.png)

## Why this project

Documentation answers become unsafe when a passage from one release is ranked for another release, when an internal fixture changes public BM25 statistics, or when a fluent model invents a citation. DRIFT treats release snapshot, claim applicability, authorization, provenance and verification as separate contracts.

```mermaid
flowchart LR
  S[Pinned Django commits] --> P[Static parser + provenance]
  P --> I[Separate FTS5/BM25 partitions]
  P --> V[BGE vector sidecars]
  Q[Question + exact release] --> R[Lexical / dense / hybrid retrieval]
  I --> R
  V --> R
  R --> E[Eligibility + applicability]
  E --> G3[G3 deterministic structured answer]
  G3 --> C[Exact citation and span verification]
```

## Measured release evidence

| Area | Verified result | Receipt |
|---|---:|---|
| Deterministic regression suite | **103/103 passing** | local venv run |
| Indexed corpus | **990 source occurrences**, 3 releases, 6 lexical/vector partitions | `evals/receipts/qualification/repeat/summary.json` |
| BM25 lexical expansion | hit@5 **10/12** paired seed; **20/22** expanded; MRR@5 **0.833 / 0.909** | `evals/receipts/lexical-expansion/summary.json` |
| BM25 comparison recheck | hit@5 **21/22**, MRR@5 **0.955**, 0 wrong-version results | `evals/receipts/lexical-comparisons/summary.json` |
| Dense R2 ablation | hit@5 **21/22**, MRR@5 **0.902**, 0 wrong-version results | `evals/receipts/dense-retrieval/summary.json` |
| Hybrid R3 ablation | hit@5 **21/22**, MRR@5 **0.955**, 0 wrong-version results | same receipt |
| G3 fixed evidence | **12/12** fully correct on seed; **8/9** on extension | `evals/receipts/generation-requalification/summary.json` |
| Qwen 1.5B | fixed seed **5/12** complete supported answers; 2 wrong-version returns; 5 verification failures | same receipt |
| Hosted GPT-OSS-120B | fixed seed **11/12** fully correct candidates; one deterministic verification failure; extension transport failures remained | `evals/receipts/hosted-qualification/live/summary.json` |
| Clean rebuild | 990 occurrences; **448.29 s** wall time; 1.18 GiB peak private; 604 MiB working set | `.drift/lifecycle-validation/measured-clean.json` |
| Incremental update | **2.58 s** seed update; 994 source occurrences; unchanged partitions reused | `.drift/lifecycle-validation/incremental.json` |
| Atomic activation | **0.060 s** activation; rollback and failed-build pointers preserved | `.drift/lifecycle-validation/incremental.json` |

The ablation receipt reports R0 lexical, R1 mixed-version lexical, R2 dense and R3 hybrid. R1 intentionally demonstrates why mixed-version ranking is not the default: it returned 76 wrong-version candidates. Dense/hybrid remain optional and CPU-bound.

Operationally, BM25 sustained 1/4/8/16 concurrent requests with p50 latencies of 23.9/26.4/51.3/117.2 ms and no errors. Dense and hybrid are protected by a one-slot embedding budget: at concurrency 4/8/16 they produced 3/7/15 bounded errors respectively, with p95 latency around 1.07–1.18 s. This is why v1.0 targets one trusted local operator rather than a throughput SLA.

## Engineering decisions

- Exact release resolution never silently substitutes a patch.
- Framework defaults and generated project-template settings are separate surfaces.
- Public and internal indexes are physically separate, so restricted fixtures cannot alter public ranking statistics.
- Every result carries pinned commit, path, heading, line/byte span, applicability and permission metadata.
- G3 emits bounded structured claims; unsupported or conflicting questions abstain.
- LLM generation research is preserved as reproducible evidence, but live serving is disabled because fluent outputs did not meet deterministic support requirements.
- Catalog generations build independently, validate provenance/vectors, activate atomically and roll back to the previous validated generation.

## Installation and operation (Windows PowerShell)

From `W:\DRIFT`:

```powershell
py -3.12 -m venv .drift\retrieval-venv
.\.drift\retrieval-venv\Scripts\python.exe -m pip install --require-hashes -r requirements-retrieval.txt
.\.drift\retrieval-venv\Scripts\python.exe -m pip install --require-hashes -r requirements-app.txt
.\.drift\retrieval-venv\Scripts\python.exe -m drift corpus verify --manifest fixtures\django\manifest.json
.\.drift\retrieval-venv\Scripts\python.exe -m drift index build --manifest fixtures\django\manifest.json
.\.drift\retrieval-venv\Scripts\python.exe -m drift index embed --manifest fixtures\django\manifest.json
.\.drift\retrieval-venv\Scripts\python.exe -m drift query --project django --version 4.2.0 --mode evidence --query "What is the default for USE_TZ?"
.\.drift\retrieval-venv\Scripts\python.exe -m drift compare --project django --subject USE_TZ --from 4.2 --to 5.0
.\.drift\retrieval-venv\Scripts\python.exe -m drift.web
```

Open `http://127.0.0.1:8765`. `index embed` requires the already-approved local BGE files under `.drift/bge-small-en-v1.5`; BM25/G3 work without vectors. Corpus preparation is manifest-driven and verifies all 18 pinned files before indexing. No model or cloud service is downloaded by these commands.

## Evaluation and limitations

The frozen serving configuration digest is `7a792a2afcb8cd50aba8a9cc1f7547c2849a0bffd2953d784d805b8f478f258a`; policy digest is `d69821bc1968b50ffa6bdc1471d1380aaddf783455c06b1562b10c1195ee02de`. Independent held-out evaluation remains unavailable. The previously generated provisional dataset was rejected and is not a release benchmark. Do not claim independent review or held-out acceptance.

Live local and hosted LLM serving remains disabled. The tested Qwen and GPT-OSS experiments are historical qualification artifacts, not enabled runtime backends. Operational measurements show bounded single-user local behavior: BM25 is lightweight, while BGE embedding work is serialized/backpressure-limited and has no distributed queue, cache or autoscaling contract. GitHub-hosted CI has not executed. Production readiness has not been established.

## Repository map

`drift/` runtime and dashboard · `fixtures/django/` pinned corpus · `evals/receipts/` immutable experiment evidence · `docs/` architecture/runbooks · `tests/` deterministic checks · `CASE_STUDY.md` portfolio narrative.

## License and attribution

DRIFT code is released by the repository owner. Django source snapshots retain their BSD-3-Clause notices under `fixtures/django/*/LICENSE`. BGE and llama.cpp/Qwen artifacts retain their local license/provenance receipts and are not required for the lexical-only path.
