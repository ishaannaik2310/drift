# DRIFT v1.0 engineering case study

## Problem

A documentation assistant must distinguish a framework default from a generated template, a source snapshot from claim applicability, and public evidence from restricted evidence. DRIFT was built to make those distinctions executable and auditable.

## Architecture and decisions

The parser produces immutable occurrences with commit, path, heading, byte span, applicability and authorization metadata. SQLite FTS5/BM25 provides the default lexical path. BGE-small-en-v1.5 supplies optional CPU dense candidates; RRF supplies hybrid ranking. Eligibility is checked after retrieval, and G3 deterministic answering emits only typed claims whose citations match request-local evidence exactly.

The release corpus contains 990 occurrences across Django 4.2.0, 5.0.0 and 5.2.0. Six physical lexical/vector partitions prevent restricted documents from influencing public ranking statistics. Lifecycle receipts show a 448.29-second clean BGE rebuild, a 2.58-second incremental update, 0.060-second activation, and successful rollback/failure-pointer preservation.

## What the measurements taught us

| Experiment | Result | Lesson |
|---|---:|---|
| BM25 comparison recheck | 21/22 hit@5, MRR 0.955 | Strongest default for exact technical facts |
| Dense R2 | 21/22 hit@5, MRR 0.902 | Useful paraphrase candidate generator, CPU-costly |
| Hybrid R3 | 21/22 hit@5, MRR 0.955 | No demonstrated release-level advantage over BM25 |
| G3 fixed seed | 12/12 fully correct | Verification-friendly structured answering |
| Qwen 1.5B | 5/12 complete supported fixed answers | Fluency did not imply grounding |
| GPT-OSS-120B hosted | 11/12 fixed candidates fully correct, one verification failure | Better candidate quality, but not a safe enabled backend |

The LLM experiments were deliberately retained as failures and comparisons. Qwen produced wrong-version and unsupported outputs; hosted GPT-OSS also encountered transport/provider failures on the extension set. G3 remained preferable because it can abstain deterministically and expose exact support boundaries.

## Reproducibility and operations

The project targets a single Windows developer machine. The pinned requirements, manifest verification, index build, optional embedding build and loopback FastAPI launch are documented in [README.md](README.md). The deterministic suite passes 103/103 locally in the project virtual environment. CI configuration exists but GitHub-hosted CI has not yet run.

## Limitations and release posture

Independent held-out evaluation is unavailable; the provisional internal dataset was rejected. Live LLM serving is disabled. Dense/hybrid embedding work is CPU-bound and backpressure-limited. No production-readiness claim is made, and host compromise, timing side channels, distributed operation and autoscaling are outside the threat model.

## Resume bullets

- Built and validated a Windows-native, version-aware RAG system over **990 pinned occurrences** with physically isolated release/permission indexes and **103/103** deterministic tests passing.
- Implemented reproducible index lifecycle controls with a **448.29 s** clean rebuild, **2.58 s** incremental update, **0.060 s** atomic activation, vector rebinding and rollback recovery.
- Compared BM25, BGE dense/hybrid retrieval and local/hosted LLMs; achieved **21/22 BM25 hit@5**, **12/12 G3 fixed-seed correctness**, and preserved an evidence-first release after LLM grounding failures.
