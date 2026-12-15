# DRIFT: Version-Isolated Evidence and Deterministic Verification Engine

[![Deterministic CI](https://github.com/ishaannaik2310/drift/actions/workflows/ci.yml/badge.svg)](https://github.com/ishaannaik2310/drift/actions/workflows/ci.yml)

Standard RAG assumes all chunks in a documentation corpus belong to the same world state. Software versions break that assumption:

- In Django `4.2.0`, `USE_TZ` defaults to `False` in `global_settings.py`, while `startproject`'s generated template sets `USE_TZ = True`.
- In Django `5.0.0`, the framework default flips to `True`.
- In Django `5.2.0`, `docs/releases/5.1.txt` ships inside the `5.2.0` tree while documenting an event (`DEFAULT_FILE_STORAGE` removed) that took effect in `5.1`.

Pooling those files into one shared vector index caused mixed-version dense retrieval (`R1`) to return **117 wrong-release passages out of 181** across evaluation queries (`76/116` on established questions, `41/65` on semantic challenge queries). Passing retrieved snippets to local and hosted LLMs did not save it: `Qwen2.5-1.5B-Instruct` contradicted itself inside one answer (`G0`), `Qwen3-4B-Instruct` stopped at preflight before weights could load on a 16 GiB laptop, and hosted `GPT-OSS-120B` still trailed deterministic AST/literal verification (**32/40** vs. **39/40**).

So v1.0 ships with live LLM inference disabled. Release resolution, partition routing, applicability checks, access isolation, and literal extraction stay in deterministic Python, SQLite FTS5, and local CPU ONNX (`BAAI/bge-small-en-v1.5`), with every failed model run preserved in [`evals/receipts/`](evals/receipts/) alongside the passing configuration. External inference spend: `₹0`.

## Architecture and partition isolation

```mermaid
flowchart LR
  S[18 pinned Django files] --> P[Static parser + span provenance]
  P --> I[6 physical FTS5/BM25 DBs]
  P --> V[Bound BGE vector sidecars]
  Q[Query + exact release] --> R[Lexical / dense / hybrid]
  I --> R
  V --> R
  R --> E[Applicability + role checks]
  E --> G3[G3 literal verifier or abstain]
  G3 --> C[Commit + file + line/byte span]
```

**No release substitution, no shared FTS tables.** Querying `5.0.1` fails closed instead of falling back to `5.0.0`. Every release (`4.2.0`, `5.0.0`, `5.2.0`) owns separate `public` and `internal` SQLite FTS5 files rather than a single table filtered by `WHERE role = 'public'`. Even with post-filtering, FTS5 mixes term frequencies from restricted rows into public BM25 IDF statistics. Physical separation keeps public ranks, view IDs, and BGE cosine similarities (`0.7239638567` in regression checks) bit-identical under internal fixture injection.

**Independent provenance per span.** Static parsing records three orthogonal fields on every extracted occurrence (`990` total across `18` pinned source blobs): the pinned upstream Git commit hash, surface kind (`framework`, `template`, or release note), and `event_release` when a release note documents an earlier milestone inside a newer tree.

**Staged builds and revocation-checked rollback.** Candidate index builds run in isolation, verify source SHA-256 hashes, FTS5 integrity, and embedding dimension bindings, and swap in one atomic SQLite transaction (**448.29 s** clean BGE build peaking at `1.18 GiB` private bytes / `604 MiB` working set; **2.58 s** incremental rebuild; **0.060 s** atomic activation). Rollback checks the current permission seal and refuses to reactivate an older generation if a span has since moved to `internal`.

![Evidence Search showing BM25 ranked passages for USE_TZ in Django 5.0.0](docs/screenshots/evidence-search.png)
*Evidence Search resolving `USE_TZ` in Django 5.0.0 (`22.08 ms`), pinned to commit `617bcf61` with exact line and byte spans and an interactive 3D partition map.*

![Verified Answers showing deterministic G3 resolution for USE_TZ in Django 4.2.0](docs/screenshots/verified-answers.png)
*Deterministic `G3` verification resolving `USE_TZ = False` for Django 4.2.0 (`framework`), with full provenance inspection and abstention on unsupported claims.*

## Why v1.0 disables live LLMs

Rather than tuning prompts on intuition, I kept raw paired runs across fixed development questions (`evals/use_tz.review.json`, `evals/retrieval.review.json`) and evaluated every retrieval and generation candidate against exact human-verified citations and values:

1. **Small local models broke under injection and cross-release events.** Under `G0`, quantized `Qwen2.5-1.5B-Instruct` (`Q4_K_M`, llama.cpp `b13171`) followed an injected instruction inside a fixture, emitted contradictory defaults (`True` and `False`) for Django 5.0 in one reply, and invented citation `E99`. On `history`, it wrote `USE_TZ = False` while quoting ``Default: ``True```` right underneath. Constrained grammar (`G1`) lifted coverage to **22/40** matched pairs (**5/12** fixed seed on `G0`), and per-side evidence selection (`G2`) reached **38/40**, yet still attributed `5.1` removals to `5.2.0`. Stepping up to `Qwen3-4B-Instruct-2507` (`Q4_K_M`, `2.33 GiB` weights + `288 MiB` KV cache + `1 GiB` OS reserve) tripped a deterministic **4.25 GiB** RAM gate on a laptop with **3.09 GiB** median available physical RAM (`i5-13500H`, `15.70 GiB` total) before weight download.
2. **A 120B hosted model still lost to typed checks.** Over `40` eligible public pairs (`41/60` hosted attempts including one diagnostic retry on Groq Free), `GPT-OSS-120B` produced zero wrong-release citations and beat `G3` once on free-form prose (`InMemoryStorage` nonpersistence, where `G3` abstained by design). The remaining 8 misses were one upstream HTTP `400` on `STORAGES` and 7 typed contract rejections such as unquoted bare strings (`America/Chicago`, `UTC`) for `TIME_ZONE`.
3. **Deterministic `G3` won on accuracy, citation fidelity, and latency scope.** Typed AST/literal verification scored **39/40** on matched pairs (**12/12** fixed seed, **8/9** fixed extension) with **47/47** valid exact citations, zero wrong-version attributions, and `0.024 ms` renderer p50 latency (measured strictly on render stage scope; local Qwen CPU inference ran `2,135.8 ms–5,487.1 ms` p50 and Groq HTTP `997.7 ms` p50).

![Version Comparison tracking USE_TZ change from Django 4.2.0 to 5.0.0](docs/screenshots/version-comparison.png)
*Version Comparison resolving Django 4.2.0 (`False`) and 5.0.0 (`True`) independently across their isolated indexes.*

![RAG Engineering Lab comparing Qwen G0-G2, GPT-OSS-120B, and G3 deterministic](docs/screenshots/engineering-lab.png)
*RAG Engineering Lab surfacing archived `G0–G3`, `GPT-OSS-120B`, retrieval ablation (`R0–R3`), and latency-scope receipts with explicit denominators.*

## Measured tradeoffs and benchmarks

| Evaluation slice | Result | Receipt |
|---|---|---|
| CI & synthetic held-out guard | **103/103** deterministic unit tests + **4/4** synthetic held-out runner checks (`windows-latest`) | [`.github/workflows/ci.yml`](.github/workflows/ci.yml) |
| Lexical retrieval (`R0` default) | **21/22** Hit@5 (MRR@5 `0.955`), **0** wrong-version passages, abstained on **7/7** unanswerable | [`evals/receipts/dense-retrieval/summary.json`](evals/receipts/dense-retrieval/summary.json) |
| Dense (`R2`) & hybrid (`R3`) | **21/22** established Hit@5 + **6/11** semantic challenge vs. `0/11` BM25; false matches on **3/7** unanswerable | [`evals/receipts/dense-retrieval/summary.json`](evals/receipts/dense-retrieval/summary.json) |
| Unfiltered dense control (`R1`) | **117/181** wrong-release passages returned (`76/116` established, `41/65` challenge) | [`evals/receipts/dense-retrieval/summary.json`](evals/receipts/dense-retrieval/summary.json) |
| Cross-release comparison | **12/12** comparison verdicts verified, **29/29** source spans exact, **0** wrong-version returns | [`evals/receipts/lexical-comparisons/summary.json`](evals/receipts/lexical-comparisons/summary.json) |
| Answering (`G3` vs. LLMs) | `G3` **39/40** (`47/47` citations) vs. `GPT-OSS-120B` **32/40** vs. `Qwen 1.5B` `G1` **22/40** | [`evals/receipts/generation-requalification/summary.json`](evals/receipts/generation-requalification/summary.json) |

**Why BM25 remains default over dense/hybrid:**
1. **Unanswerable false-positive rate:** `R2` and `R3` recovered `6/11` semantic paraphrases where BM25 returned nothing, but also surfaced distracting passages on `3/7` unanswerable development questions where `R0` cleanly returned zero. Dense and hybrid stay available explicitly via CLI (`--mode` / retrieval selector) and `/v1/query`.
2. **Concurrency backpressure:** Under loopback load, BM25 handled 1, 4, 8, and 16 concurrent queries with `23.9`, `26.4`, `51.3`, and `117.2 ms` p50 and **0** errors. Local BGE embedding enforces a 1-slot CPU execution gate (`1.07–1.18 s` p95), shedding `3`, `7`, and `15` requests with bounded HTTP `503` at concurrency `4`, `8`, and `16`.

## Local runbook (Windows PowerShell)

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

Open `http://127.0.0.1:8765`. BM25 and `G3` run with no embedding runtime; `index embed` uses pre-staged BGE ONNX/tokenizer files in `.drift/bge-small-en-v1.5` without downloading models.

## Security boundaries and what stays disabled

- **Loopback & request hardening:** Binds strictly to `127.0.0.1` (FastAPI + Uvicorn, access logs off), enforces origin/host validation, caps request JSON at `4,096` bytes via Pydantic, rejects header/query/body role overrides (`public` only in server wiring), and serves vanilla HTML/JS with `textContent` rendering and strict same-origin CSP ([`docs/SECURITY_AUDIT.md`](docs/SECURITY_AUDIT.md)). Dependency wheels (`23` retrieval + `14` app) are hash-pinned.
- **Frozen runtime boundaries:** Serving configuration digest is `7a792a2afcb8cd50aba8a9cc1f7547c2849a0bffd2953d784d805b8f478f258a`; policy digest is `d69821bc1968b50ffa6bdc1471d1380aaddf783455c06b1562b10c1195ee02de`. Both local llama.cpp and hosted Groq generation remain off (`python -m drift eval qualify` fails closed with `generation_disabled`). An earlier provisional held-out dataset was rejected and excluded via `.gitignore`, so independent held-out evaluation remains open before broader deployment.
- **Repository map:** [`drift/`](drift/) runtime and UI · [`fixtures/django/`](fixtures/django/) pinned source snapshots · [`evals/receipts/`](evals/receipts/) raw immutable experiment ledgers · [`tests/`](tests/) 103 deterministic checks · [`DESIGN.md`](DESIGN.md) & [`PRODUCT.md`](PRODUCT.md) frontend spec · [`CASE_STUDY.md`](CASE_STUDY.md) detailed engineering writeup.
