# DRIFT release candidate configuration

This is the frozen configuration for the supported Windows-local release candidate. It was recorded before any held-out evaluation access. The configuration-material digest is `7a792a2afcb8cd50aba8a9cc1f7547c2849a0bffd2953d784d805b8f478f258a`. It covers the pinned manifest, dependency locks, runtime source, and development dataset files listed in the release receipt.

## Supported contract

- Python 3.12 on native Windows.
- Django snapshots `4.2.0`, `5.0.0`, and `5.2.0`, with the exact commit pins in `fixtures/django/manifest.json`.
- Public serving profile only. Internal fixtures are available to trusted offline tests.
- Version-filtered BM25 is the default. Version-filtered BGE cosine and BM25 plus BGE RRF are selectable evidence modes.
- BGE-small-en-v1.5, ONNX Runtime CPU, NumPy 2.2.6, tokenizers 0.22.1, 384 dimensions, 512 input tokens, four intra-op threads, one inter-op thread, batch size 16.
- Five returned passages. Dense and hybrid candidate depth 20. RRF constant 60.
- G3 deterministic answers only for supported typed settings and explicitly dated events. Unsupported, conflicting, unauthorized, or insufficient evidence produces abstention.
- Free-form local and hosted LLM serving is disabled.
- Six physically separate FTS5 partitions and partition-bound vector sidecars. Candidate generations are sealed before atomic activation. Rollback refuses to restore evidence restricted by the current generation.
- FastAPI and Uvicorn bind to `127.0.0.1`. JSON requests are limited to 4,096 bytes. Browser assets are same-origin and protected by CSP, `nosniff`, referrer and cache headers.

## Resource and request limits

The application has no production traffic promise. The measured release envelope is one BGE request in flight, the existing adapter lock, five returned passages, 512-token encoder input and a 20-candidate dense or hybrid budget. Requests outside the schema or body limit fail closed. A local operator must keep the host within the measured memory envelope and stop the process if available memory falls materially below the clean-build minimum recorded in the release receipt.

## Acceptance gates

The release candidate may be called ready for the supported local deployment only if all of these gates are recorded.

1. The 99 deterministic tests, compilation, JavaScript syntax, whitespace, source-pin and clean-rebuild checks pass.
2. All six lexical partitions remain physically separate and public ranking is invariant under internal and other-release fixture perturbation.
3. Candidate activation, rollback, interrupted staging, failed catalog transactions, corrupted artifacts, invalid seals, stale vectors and mixed-access rollback all fail closed.
4. Browser smoke checks show UTF-8 decoding, four-section navigation, safe text rendering, loopback-only requests, latency-scope labels and no browser exceptions.
5. Operational measurements report cold and warm BM25, dense and hybrid p50, p95 and p99 with sample counts, throughput, errors, resource use, and behavior during preparation and rollback.
6. Held-out evaluation has an independently verifiable digest and is run only against this frozen configuration. Missing or unverifiable held-out data blocks the readiness claim.

Thresholds for quality, latency, throughput and memory remain evidence-based. No arbitrary performance target is introduced without a measured baseline and explicit review.
