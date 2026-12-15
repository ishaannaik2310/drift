# DRIFT · Version-aware evidence engineering

[![Deterministic CI](https://github.com/ishaannaik2310/drift/actions/workflows/ci.yml/badge.svg)](https://github.com/ishaannaik2310/drift/actions/workflows/ci.yml)

In Django 4.2, `USE_TZ` defaults to `False` in `global_settings.py` while `startproject`'s template already sets `USE_TZ = True`. In Django 5.0, the framework default flips to `True`. And in Django 5.2, `docs/releases/5.1.txt` lives inside the 5.2.0 snapshot while documenting that `DEFAULT_FILE_STORAGE` was removed in 5.1.

Pooling those files into one vector index breaks version accuracy. When we ran a mixed-version dense index (`R1`) on DRIFT's evaluation questions, 117 of 181 returned passages came from the wrong Django release. When we passed retrieved passages to local and hosted LLMs, Qwen 1.5B contradicted itself inside a single reply, Qwen3-4B hit a 4.25 GiB memory gate on a 16 GiB laptop before downloading weights, and a 120B hosted model still trailed deterministic verification (`32/40` vs. `39/40`).

DRIFT is a permission-aware, version-aware retrieval and evidence engine built directly on Python 3.12, SQLite FTS5, CPU ONNX Runtime, and FastAPI with ₹0 external API spend. For v1.0, live LLM serving stays turned off by measurement rather than assumption: release routing, access isolation, applicability, and claim verification run deterministically, and every failed model run stays in the repo as reproducible evidence.

## Engineering highlights

| Challenge | Architectural decision | Measured outcome |
|---|---|---|
| Cross-release drift | Exact selector resolution (`4.2.0`, `5.0.0`, `5.2.0`) plus separate `framework`, `template`, and event-release metadata | **0** wrong-release returns across `R0`, `R2`, `R3`, and `G3` vs. **117/181** in mixed-version `R1` |
| LLM unreliability | Benchmarked `Qwen 1.5B`, `Qwen3-4B`, and `GPT-OSS-120B` against deterministic typed verification (`G3`), then disabled live LLM serving | `G3` reached **39/40** (`47/47` exact citations) vs. **32/40** on `GPT-OSS-120B` and **22/40** on `Qwen 1.5B` (`G1`) |
| BM25 and dense data leakage | Physically separate `public` and `internal` SQLite FTS5 databases and bound BGE sidecars per release | Public evidence, view IDs, and BGE cosine (`0.7239638567`) stay unchanged under internal fixture injection |
| Unsafe index updates | Isolated candidate staging, SHA-256 seals, atomic SQLite epoch swap, and revocation-checked rollback | **448.29 s** clean BGE build cut to **2.58 s** incremental update and **0.060 s** atomic activation |
| Laptop RAM and concurrency limits | Hash-locked wheels, 18 verified Django blobs, RAM preflight gate, and 1-slot CPU embedding backpressure | BM25 serves 16 concurrent requests at **117.2 ms** p50 with **0** errors; **103/103** CI checks passing |

## Architecture: isolating releases, permissions, and provenance

```mermaid
flowchart LR
  S[18 pinned Django files] --> P[Static parser + span provenance]
  P --> I[6 physical FTS5/BM25 partitions]
  P --> V[Bound BGE vector sidecars]
  Q[Question + exact release] --> R[Lexical / dense / hybrid search]
  I --> R
  V --> R
  R --> E[Applicability + access checks]
  E --> G3[G3 deterministic answer or abstention]
  G3 --> C[Exact commit, line, and byte span]
```

Every query resolves an exact shipped release (`4.2.0`, `5.0.0`, or `5.2.0`) and refuses to substitute a nearby patch if someone asks for `5.0.1`. Because a shared FTS5 table filtered after retrieval would still blend restricted term frequencies into public BM25 IDF scores, each release gets physically separate `public` and `internal` SQLite files alongside bound BGE vector sidecars.

The static parser attaches three independent provenance fields to every span: the pinned upstream commit hash, the surface (`framework` defaults, generated `template` settings, or release notes), and the event release when a release note documents an earlier change (`5.1` inside a `5.2.0` file). Candidate generations verify source hashes, FTS5 integrity, and vector bindings before switching in one SQLite compare-and-swap transaction (`0.060 s`). If a newer generation moves a span to `internal`, rollback inspects the current permission seal and refuses to restore an earlier generation that would expose it again.

![Evidence Search showing BM25 ranked passages for USE_TZ in Django 5.0.0](docs/screenshots/evidence-search.png)
*Evidence Search resolving `USE_TZ` in Django 5.0.0 (`22.08 ms`), pinned to commit `617bcf61` with exact line and byte spans.*

![Verified Answers showing deterministic G3 resolution for USE_TZ in Django 4.2.0](docs/screenshots/verified-answers.png)
*Verified Answers (`G3`) returning `False` for Django 4.2.0 framework defaults and abstaining when evidence conflicts or falls outside typed facts.*

## Evaluation: why live LLMs lost to deterministic checks

Rather than picking a stack on intuition, every retrieval and generation stage ran paired ablations against human-verified facts (`evals/use_tz.review.json`, `evals/retrieval.review.json`) and preserved the raw outputs.

Mixed-version dense retrieval (`R1`) failed immediately, returning 76 wrong-release passages out of 116 on established questions and 41 of 65 on semantic challenge questions. Version-filtered BM25 (`R0`) scored 21/22 on answerable established questions (MRR@5 `0.955`, zero wrong-version returns) and abstained on all 7 unanswerable cases. Dense (`R2`) and hybrid (`R3`) matched 21/22 and recovered 6/11 challenge paraphrases where BM25 found none, though both surfaced evidence on 3/7 unanswerable established cases. BM25 stayed the default, with dense and hybrid available explicitly via CLI and API.

Small local models failed on prompt injections and release attribution. Under `G0`, `Qwen2.5-1.5B-Instruct` (`Q4_K_M`, llama.cpp `b13171`) hit a synthetic prompt injection and claimed `USE_TZ` in Django 5.0 is both `True` and `False`, while inventing citation `E99`. On `history`, it claimed `USE_TZ = False` while quoting `Default: ``True``` verbatim. Adding grammar-constrained JSON (`G1`) raised coverage to 22/40 across eligible pairs (`5/12` fixed seed under `G0`), but still attributed the 5.1 removal of `DEFAULT_FILE_STORAGE` to `5.2.0`. An upgrade to `Qwen3-4B-Instruct-2507` (`Q4_K_M`, 2.33 GiB weights) stopped at preflight before downloading weights: with a 288 MiB KV cache, runtime overhead, and a 1 GiB Windows reserve, the 4.25 GiB memory gate exceeded the host laptop's 3.09 GiB median available physical RAM (`i5-13500H`, 15.70 GiB total).

A 120B hosted model still trailed `G3` (`32/40` vs. `39/40`). Across 40 outbound-eligible public pairs on Groq Free (`41/60` ledger attempts including one diagnostic retry), `GPT-OSS-120B` produced zero wrong-version answers and one real prose gain over `G3` where it explained `InMemoryStorage` nonpersistence under fixed evidence while `G3` abstained. The other 8 pairs failed: one unexplained HTTP 400 on `STORAGES` and seven typed verification rejections, including unquoted bare strings (`America/Chicago`, `UTC`) on `TIME_ZONE`. Keeping `G3` deterministic verification active while disabling free-form LLM serving raised accuracy, cut response latency, and kept external inference spend at ₹0.

![Version Comparison tracking USE_TZ change from Django 4.2.0 to 5.0.0](docs/screenshots/version-comparison.png)
*Side-by-side comparison resolving `USE_TZ` across Django 4.2.0 (`False`) and 5.0.0 (`True`) with independent retrieval timings.*

![RAG Engineering Lab comparing Qwen G0-G2, GPT-OSS-120B, and G3 deterministic](docs/screenshots/engineering-lab.png)
*RAG Engineering Lab projecting the archived, hash-checked experiment receipts inside the local dashboard.*

### Measured results and receipts

| Area | Verified result | Receipt |
|---|---:|---|
| Deterministic CI | **103/103 passing** on `windows-latest` and local venv (`+ 4/4` held-out runner tests) | [`.github/workflows/ci.yml`](.github/workflows/ci.yml) |
| Indexed corpus | **990 source occurrences**, 3 releases, 18 pinned files, 6 partitions | [`evals/receipts/qualification/repeat/summary.json`](evals/receipts/qualification/repeat/summary.json) |
| BM25 vs. dense/hybrid | R0 `21/22` hit@5 (MRR `0.955`); R2/R3 `21/22` established + `6/11` challenge; R1 `117/181` wrong version | [`evals/receipts/dense-retrieval/summary.json`](evals/receipts/dense-retrieval/summary.json) |
| Comparison recheck | **12/12** comparison expectations, **29/29** source spans, 0 wrong-version returns | [`evals/receipts/lexical-comparisons/summary.json`](evals/receipts/lexical-comparisons/summary.json) |
| G3 deterministic | **39/40** matched eligible pairs (`12/12` fixed seed, `8/9` fixed extension, `47/47` exact citations) | [`evals/receipts/generation-requalification/summary.json`](evals/receipts/generation-requalification/summary.json) |
| Qwen 1.5B | `G0` fixed seed **5/12**; `G1` **22/40**; `G2` per-side selection **38/40** | [`evals/receipts/hosted-qualification/continuation/matched-comparison.json`](evals/receipts/hosted-qualification/continuation/matched-comparison.json) |
| Hosted GPT-OSS-120B | **32/40** matched eligible pairs (`1` HTTP 400, `7` typed rejections, `1` prose win) | [`evals/receipts/hosted-qualification/continuation/failure-analysis.json`](evals/receipts/hosted-qualification/continuation/failure-analysis.json) |
| Clean / incremental build | **448.29 s** clean BGE (`1.18 GiB` private, `604 MiB` WS); **2.58 s** incremental; **0.060 s** switch | `.drift/lifecycle-validation/` (`measured-clean.json`, `incremental.json`) |

Under local loopback load testing, BM25 handled 1, 4, 8, and 16 concurrent requests with p50 latencies of 23.9, 26.4, 51.3, and 117.2 ms and zero errors. Dense and hybrid enforce a one-slot CPU embedding gate, returning 3, 7, and 15 bounded errors at concurrency 4, 8, and 16 (p95 `1.07` to `1.18 s`). The system targets one trusted Windows operator on loopback rather than concurrent serving.

## Quickstart (Windows PowerShell)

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
.\.drift\retrieval-venv\Scripts\python.exe -m drift serve --host 127.0.0.1 --port 8765
```

Open `http://127.0.0.1:8765`. `index embed` uses the existing BGE ONNX and tokenizer files in `.drift/bge-small-en-v1.5`; BM25 and `G3` work without vectors or model downloads. `corpus verify` checks all 18 pinned Django files before indexing.

## Threat model, limitations, and repository map

Every request passes strict Pydantic validation (`4,096`-byte JSON body cap), rejects header/query/body role overrides, binds FastAPI and Uvicorn strictly to `127.0.0.1` with origin and host checks, disables Uvicorn access logs, and serves a static UI with same-origin CSP, `nosniff`, and `textContent` rendering ([threat audit](docs/SECURITY_AUDIT.md)). Dependency wheels (`23` retrieval + `14` app) are hash-locked in [`requirements-retrieval.txt`](requirements-retrieval.txt) and [`requirements-app.txt`](requirements-app.txt).

The frozen serving configuration digest is `7a792a2afcb8cd50aba8a9cc1f7547c2849a0bffd2953d784d805b8f478f258a`, policy digest is `d69821bc1968b50ffa6bdc1471d1380aaddf783455c06b1562b10c1195ee02de`, and external API spend across development and validation was ₹0. Both local llama.cpp and hosted Groq adapters remain disabled (`python -m drift eval qualify` reports `generation_disabled`). An earlier provisional held-out dataset was rejected and excluded (`.gitignore`), so held-out evaluation and production readiness remain blocked until an independent held-out set is supplied.

Repository map: [`drift/`](drift/) runtime and dashboard · [`fixtures/django/`](fixtures/django/) pinned source snapshots · [`evals/receipts/`](evals/receipts/) immutable experiment evidence · [`docs/`](docs/) architecture and runbooks · [`tests/`](tests/) 103 deterministic checks · [`CASE_STUDY.md`](CASE_STUDY.md) portfolio write-up.

DRIFT code is released by the repository owner. Django source snapshots retain their BSD-3-Clause notices under `fixtures/django/*/LICENSE`. BGE and llama.cpp/Qwen artifacts retain local license and provenance receipts and are optional for the lexical path.
