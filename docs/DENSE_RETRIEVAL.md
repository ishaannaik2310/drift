# Dense and hybrid evidence retrieval

Section 4a evaluates retrieval while generation remains disabled. The same 990 occurrences and 18 pinned Django source blobs back all four methods. Structured comparisons still resolve both sides on one lexical generation, with exact literal and event evidence and separate budgets. [Approved sequence](IMPLEMENTATION_PLAN.md) · [Decision log](DECISIONS.md)

## Windows setup and artifacts

The Windows 11 x64 host has an Intel Core i5-13500H, 16 logical processors and 15.70 GiB of visible RAM. Before acquisition Windows reported 4.86 GiB available and 187.82 GiB free on W:. The project-local Python 3.12 environment is at `.drift/retrieval-venv`. Its primary pins are NumPy 2.2.6, ONNX Runtime 1.23.2 CPU and Tokenizers 0.22.1. All 23 wheel digests were checked against PyPI release metadata. The offline installation enforced the lock hashes and passed `pip check`. [Dependency lock](../requirements-retrieval.txt) · [Wheel provenance and notices](../evals/retrieval-wheels.json)

The official BAAI BGE-small-en-v1.5 ONNX is 133,093,490 bytes. The BAAI publisher mirror’s bytes match the Hugging Face-published LFS SHA-256. The tokenizer and tokenizer configuration also match the official Git blob IDs. The publisher model card identifies the model license as MIT. Files and notices are in the ignored `.drift/bge-small-en-v1.5` cache. The runtime verifies model and tokenizer digests before opening the graph. [Exact artifact pins and configuration](../evals/embedding-artifacts.json) · [Official model card](https://huggingface.co/BAAI/bge-small-en-v1.5)

## Ranking and eligibility

- ONNX Runtime runs the CPU provider with four intra-op threads, one inter-op thread and sequential graph execution. Batch size is 16. Tokenizer truncation is on the right at 512 tokens including special tokens. Padding is on the right within each batch.
- A passage is its source-derived subject, heading and exact snippet on separate lines. The documented BGE query instruction is prepended only to queries. The adapter pools the final CLS token and L2-normalizes the 384-dimensional float32 vector. Exact cosine is a dot product of unit vectors. Equal scores break by occurrence ID.
- Each release/profile pair has its own vector sidecar. The immutable lexical generation, view identity, ordered occurrence IDs, release, profile, model configuration, dimensions and vector byte digest bind the sidecar. The loader rehashes the lexical payload and rejects missing, stale, corrupt and incompatible sidecars. A build checks that active catalog entries remained stable before reporting success.
- The query resolves a release and profile before reading a partition. It applies the same surface intent as lexical retrieval but can score the full eligible partition independently of exact identifiers and lexical matches. Hybrid combines independently retrieved lists with equal-weight reciprocal rank fusion. The default is 20 candidates from each list, rank constant 60 and five returned passages. Candidate depth and rank constant are configurable.
- R0 is version-filtered BM25. R1 ranks mixed-version evidence from offline public fixture indexes only. R2 is version-filtered dense. R3 fuses version-filtered BM25 and dense. Neither R1 nor a profile override is a CLI option. No cosine or RRF cutoff was fitted on these development cases.

## Build and isolation measurements

The first six-partition build completed in 95.230 s. A repeat with process and host sampling took 328.965 s under a different Windows load. Peak working set was 599 MiB, peak sampled private bytes were 1,202 MiB and minimum available host RAM was 3.04 GiB on the monitored repeat. The six files total 3,227,648 bytes, of which 3,041,280 are float32 matrix data. The public views contain 990 unique occurrences and 33,592 input tokens. The maximum passage input was 315 tokens. No passage was truncated and no tokens were discarded. [Monitored build receipt](../evals/receipts/dense-retrieval/build.json)

In a real BGE perturbation test, adding a restricted passage left the public evidence, score and view identifier exactly equal for dense and hybrid. The existing public cosine stayed 0.7239638567. The internal candidate count rose from one to two and the added passage was returned. Deterministic tests also inject authorization and release perturbations and exercise missing, stale, corrupt, mismatched and misrouted vectors. [Real BGE isolation receipt](../evals/receipts/dense-retrieval/real-isolation.json) · [Deterministic isolation tests](../tests/test_dense.py)

## Commands

Run from W:\DRIFT with the project-local interpreter. The artifact manifest records the downloadable files. Put the ONNX and tokenizer files in the listed ignored cache and verify their digests before use. An offline wheel install uses the pinned lock and the verified local wheel directory.

```powershell
$DriftPython = '.\.drift\retrieval-venv\Scripts\python.exe'
& $DriftPython -m pip install --no-index --find-links .drift/wheels --require-hashes -r requirements-retrieval.txt
& $DriftPython -m drift index build
& $DriftPython -m drift index embed
& $DriftPython -m drift query --project django --version 5.2 --mode evidence --query "Which storage backend avoids writing to disk and does not persist data?" --retrieval hybrid
& $DriftPython -m evals.evaluate_dense --output .drift/retrieval-eval-recheck
& $DriftPython -m unittest discover -s tests -v
```

Use `--retrieval lexical`, `dense` or `hybrid`. The plain standard-library interpreter still serves lexical evidence. Rebuild vectors after activating a new lexical generation. A dense or hybrid artifact fault returns `embeddings_unavailable` with its reason. [Actual CLI outputs](../evals/receipts/dense-retrieval/cli.txt)

## Measured retrieval quality

All four methods ran once on the same 30 established cases and 15 provisional challenge cases after warmup. Each ran against the same public fixture corpus, with the original one-passage public injection perturbation used only for its established case. R0 reproduced every accepted lexical status, candidate ID, order and BM25 score. R1 scored all three public release partitions. R2 and R3 scored only the resolved release. Within those pools, the dense list applies the request’s surface intent without requiring any lexical matches. Eligibility in the tables means public access, correct resolved release and applicable scope. It measures provenance and policy, while gold matches measure relevance.

| Set and method | Query hit@5 | Passage Recall@1 | Passage Recall@5 | MRR@5 | Wrong release / returned | Eligible / returned |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Existing R0 BM25 | 21/22 (95.5%) | 21/35 (60.0%) | 33/35 (94.3%) | 0.955 | 0/34 | 34/34 |
| Existing R1 mixed public dense | 20/22 (90.9%) | 11/35 (31.4%) | 23/35 (65.7%) | 0.674 | 76/116 (65.5%) | 40/116 |
| Existing R2 dense | 21/22 (95.5%) | 19/35 (54.3%) | 33/35 (94.3%) | 0.902 | 0/116 | 116/116 |
| Existing R3 hybrid | 21/22 (95.5%) | 21/35 (60.0%) | 33/35 (94.3%) | 0.955 | 0/116 | 116/116 |
| Challenge R0 BM25 | 0/11 (0%) | 0/14 (0%) | 0/14 (0%) | 0.000 | 0/0 | 0/0 |
| Challenge R1 mixed public dense | 4/11 (36.4%) | 2/14 (14.3%) | 4/14 (28.6%) | 0.258 | 41/65 (63.1%) | 24/65 |
| Challenge R2 dense | 6/11 (54.5%) | 4/14 (28.6%) | 7/14 (50.0%) | 0.417 | 0/65 | 65/65 |
| Challenge R3 hybrid | 6/11 (54.5%) | 4/14 (28.6%) | 7/14 (50.0%) | 0.417 | 0/65 | 65/65 |

On the established set, R0 correctly abstained on 7/7 unanswerable cases. R1, R2 and R3 each abstained on 4/7 and returned evidence for three unanswerable questions. All methods explicitly abstained on 1/22 answerable cases and routed the single unsupported patch correctly. On the challenge set, R0 correctly abstained on 4/4 unanswerable cases and falsely abstained on 11/11 answerable cases. R1–R3 each correctly abstained on 1/4 and falsely abstained on 1/11. An evidence response with no gold hit is a ranking miss rather than an explicit abstention.

| Provisional challenge category | R0 hits | R1 hits | R2 and R3 hits |
| --- | ---: | ---: | ---: |
| Version-sensitive | 0/4 | 1/4 | 2/4 |
| Framework/template scope paraphrase | 0/2 | 1/2 | 2/2 |
| Other paraphrase | 0/3 | 2/3 | 2/3 |
| Near-duplicate release passages | 0/2 | 0/2 | 0/2 |

Dense retrieval found the composite primary key release note at rank one for the question about identifying a database row by more than one column. It missed both in-memory storage paraphrases, and both releases’ timezone-awareness paraphrases. The local-filesystem default question hit a conservative default-intent guard and abstained. On the older-release composite question, R2 and R3 returned passages about other features despite correct version isolation. The mixed-version control returned 117/181 wrong-release results across the sets. No method returned restricted content.

R3 tied R0 on the established gold metrics and matched R2’s exact ordered candidates on all 15 challenge cases. BM25 returned no candidates on the challenge set, so the new hits there all came from dense retrieval. Keep R0 as the default and use dense or hybrid explicitly for evidence exploration. The measured gains support semantic retrieval for some paraphrases. This run provides no evidence of a fusion benefit on that set, and the weaker abstention results weigh against making hybrid the default. [Raw case results](../evals/receipts/dense-retrieval/cases.jsonl) · [Per-method and category metrics](../evals/receipts/dense-retrieval/summary.json) · [Provisional challenge labels](../evals/semantic-challenge.dev.jsonl)

## Latency and runtime memory

| Method | Fresh adapter, one query | Established p50 / p95, 30 | Challenge p50 / p95, 15 |
| --- | ---: | ---: | ---: |
| R0 | 8.8 ms | 6.57 / 7.79 ms | 6.82 / 7.93 ms |
| R1 | 1,012.3 ms | 24.31 / 33.06 ms | 23.22 / 28.69 ms |
| R2 | 988.5 ms | 19.89 / 24.29 ms | 19.58 / 23.36 ms |
| R3 | 953.2 ms | 24.63 / 30.85 ms | 25.14 / 30.95 ms |

The fresh-adapter runs used a running Python process after the corpus build. They include new ONNX sessions and unpopulated embedding caches. Windows file caches may already be warm. Warm timings include early abstentions. On the established set, R3 reached its ranking stages for 24 requests. Embedding p50/p95 was 15.19/18.70 ms, artifact lookup 1.12/1.71 ms, cosine 1.34/2.39 ms and fusion 0.10/0.21 ms. The full receipt records each stage and sample count for each set and method.

The offline public-only builds took 206.51 s for the canonical fixture and 151.20 s for the injection fixture. The query process peaked at 607 MiB working set and 734 MiB sampled private bytes, with at least 3.62 GiB host RAM available. Query monitoring covers cold and warm passes together. Times varied across builds and are local observations. Actual additional expenditure was ₹0.

The deterministic suite passed 62/62 tests, including the original 52 behaviors. Compilation checks passed. The 990 passages, earlier lexical and generation receipts, and installed qualification artifacts were checked against their pre-slice SHA-256 fingerprints. Git has no staged files or remotes.
