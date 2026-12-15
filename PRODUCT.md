# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

Primary users are software engineers, platform engineers, and technical reviewers running DRIFT locally on Windows to inspect Django documentation evidence, verify release-specific defaults and deprecations, and audit archived RAG evaluation results.

## Product Purpose

Provide a single-operator local loopback interface for version-isolated Django evidence search, deterministic `G3` structured verification, side-by-side version and surface comparisons, and transparent inspection of archived retrieval and generation benchmark receipts.

## Positioning

DRIFT replaces opaque LLM synthesis with deterministic release routing, physically isolated public/internal SQLite FTS5 partitions, bound BGE vector sidecars, and exact span verification. Live local and hosted LLM serving stay disabled for v1.0 because measured qualification receipts showed deterministic `G3` answering outperforming both local quantized models and hosted `GPT-OSS-120B` (`39/40` vs. `32/40`).

## Operating Context

- Single-operator Windows 11 loopback deployment served by FastAPI and Uvicorn on `127.0.0.1:8765`.
- Strict `Content-Security-Policy` (`default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'`) with zero external CDNs, zero external fonts, and zero JavaScript frameworks.
- Backend Python code (`drift/web.py`, retrieval, indexing, verification) and archived receipts (`evals/receipts/`) are frozen and immutable during this frontend redesign.

## Capabilities and Constraints

- **Four workspace views:** Evidence Search (`#evidence` -> `POST /v1/query`), Verified Answers (`#answers` -> `POST /v1/answers`), Version Comparison (`#compare` -> `POST /v1/compare`), and RAG Engineering Lab (`#lab` -> `GET /v1/lab`), backed by `/readyz` and `/v1/releases`.
- **Pinned releases:** `4.2.0`, `5.0.0`, `5.2.0` (exact resolution; unsupported patches fail closed with `unknown_version`).
- **Retrieval modes:** `lexical` (BM25 default), `dense` (BGE cosine), and `hybrid` (RRF).
- **Generation policy:** `llm_generation` remains `disabled`; answers use deterministic `G3` verification or abstain explicitly.
- **No fabricated data:** Every displayed metric, citation, timing, and error comes verbatim from the FastAPI responses or archived `/v1/lab` receipts.

## Brand Commitments

- **Visual world:** Technical survey instrumentation (`Hallmark Furrow`), archival reference publications, and hardware CAD drawings.
- **Palette & materials:** Crisp light survey paper ground (`#F3F6F9`), white `#FFFFFF` record sheets, procedural sienna-slate contour isolines, forest-green verification signals, moulded tangerine actions with dark charcoal ink, and a lifted dark 3D spatial chamber.
- **Anti-references:** Do not imitate cream/beige AI slop templates, nested boxed-card SaaS dashboards, Linear, Vercel, shadcn, Stripe, glassmorphism, or decorative capsule-badge clutter.

## Evidence on Hand

- Live API endpoints: `/readyz`, `/v1/releases`, `/v1/query`, `/v1/answers`, `/v1/compare`, `/v1/lab`.
- Archived receipts verified by SHA-256 in [`drift/lab.py`](drift/lab.py): `G0`–`G3` (`evals/receipts/generation-requalification/`), `GPT-OSS-120B` (`evals/receipts/hosted-qualification/`), and `R0`–`R3` (`evals/receipts/dense-retrieval/`).
- Operational and readiness documentation: [`docs/RELEASE_READINESS.md`](docs/RELEASE_READINESS.md), [`docs/SECURITY_AUDIT.md`](docs/SECURITY_AUDIT.md).

## Product Principles

1. Release and permission boundaries are enforced deterministically and displayed transparently.
2. Verified claims lead visually; raw provenance and stage timings support inspection without obscuring the verdict.
3. Incompatible metric scopes (renderer-only G3 latency vs. local inference vs. hosted HTTP latency, and seed-only G0 vs. 40-pair eligible denominators) must never appear equivalent.
4. Every interactive state (loading, empty, abstention, backpressure `503`, and validation error) communicates exact cause and recovery.

## Accessibility & Inclusion

- WCAG 2.2 AA contrast across all text (`>= 4.5:1` normal, `>= 3.0:1` large text and interactive component boundaries).
- Full keyboard navigation (`Tab`, `Shift+Tab`, `Enter`, `Space`), visible `:focus-visible` rings, skip link, semantic landmarks, and minimum `12px` functional text floor.
- Responsive reflow across desktop (`1440px`), tablet (`768px`–`1024px`), and mobile (`390px`) with `>= 44px` touch targets and zero horizontal overflow.
