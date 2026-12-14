# Independent Held-out Evaluation Handoff

Status: specification only. No held-out questions are included here.

The previously generated `heldout/drift-heldout-v1.jsonl` is **rejected provisional data** and must not be used for release evaluation. Its contents are intentionally excluded from this handoff.

## Frozen release inputs

Project: Django. Repository: `https://github.com/django/django`. License: BSD-3-Clause.

Approved release pins:

| Release | Commit |
|---|---|
| 4.2.0 | `879e5d587b84e6fc961829611999431778eb9f6a` |
| 5.0.0 | `617bcf611f3daa796e4054ba041089ece30a32fc` |
| 5.2.0 | `9e7cc2b628fe8fd3895986af9b7fc9525034c1b0` |

The authoritative manifest is `fixtures/django/manifest.json`. An evaluator must verify every listed file's SHA-256 and commit pin before authoring or scoring.

Frozen serving configuration digest:

`7a792a2afcb8cd50aba8a9cc1f7547c2849a0bffd2953d784d805b8f478f258a`

Frozen evaluation-policy digest:

`d69821bc1968b50ffa6bdc1471d1380aaddf783455c06b1562b10c1195ee02de`

## Frozen acceptance policy

All gates are mandatory and denominators must be reported. Empty denominators fail their gate.

- At least 50 cases; at least 5 independent families; no family over 25%.
- Default lexical BM25 hit@5 >= 85%: answerable evidence cases with gold evidence and lexical retrieval.
- Structured-answer coverage >= 85%: answerable answer cases with status `answered`.
- Verified structured-answer correctness = 100%: same denominator, exact typed claim match.
- Comparison correctness >= 90%: answerable comparisons with correct verdict and both independently correct sides.
- Correct abstention = 100%: all unanswerable cases, with expected status and no claim, citation, or evidence.
- Exact citation membership, span containment, and applicability = 100%: answerable answer cases.
- Wrong-version serving results = 0 across every retrieval mode.
- Authorization leakage = 0 across all security-marked cases and retrieval modes.
- Deterministic regression failures = 0.

Dense and hybrid quality metrics are reported separately and do not contribute to the BM25 quality numerator, but their isolation, eligibility, wrong-version and security failures remain release-blocking.

## Pinned source corpus and provenance

The complete source inventory, blob IDs and SHA-256 values are in `fixtures/django/manifest.json`. Relevant sources are:

| Release | Path | Manifest SHA-256 | Use |
|---|---|---|---|
| 4.2.0 | `django/conf/global_settings.py` | `91488a4ed43d5955e2b62e74d0828124964490200a91a41e2e259ba29a9c381e` | framework defaults |
| 4.2.0 | `django/conf/project_template/project_name/settings.py-tpl` | `26c9083c81163d25f6a7bfeb96c3ebeb42438e6142d1b54478c0a19aafbed0e6` | generated template |
| 4.2.0 | `docs/ref/settings.txt` | `016de84b3dd1c954052fb90c75a7c3786bd13c22e1c057a769481c9f188ca663` | settings documentation |
| 4.2.0 | `docs/ref/files/storage.txt` | `7aed1de4c4fa8e2e8d141daa650257300d421d89a55758ca696715cc99576868` | storage documentation |
| 5.0.0 | `django/conf/global_settings.py` | `ea006152141f1bf95f378f714b418b7e24a17a11d98c1388120e729e4a43407f` | framework defaults |
| 5.0.0 | `django/conf/project_template/project_name/settings.py-tpl` | `26c9083c81163d25f6a7bfeb96c3ebeb42438e6142d1b54478c0a19aafbed0e6` | generated template |
| 5.0.0 | `docs/ref/settings.txt` | `3ff6905647df48f904bc6f807fd9023758242c98fcf99e009cca47eca7c3e65e` | settings documentation |
| 5.0.0 | `docs/ref/files/storage.txt` | `7aed1de4c4fa8e2e8d141daa650257300d421d89a55758ca696715cc99576868` | storage documentation |
| 5.0.0 | `docs/releases/5.0.txt` | `997ae9099dd37019fb39647ff2df5ae954119ad5fad4bd310bcbabdb8aaf2e94` | release events |
| 5.2.0 | `django/conf/global_settings.py` | `955501a117323a8fd0be4eb6cd7a6744ed92a5fa3444b6ac920099bcf17362fc` | framework defaults |
| 5.2.0 | `django/conf/project_template/project_name/settings.py-tpl` | `58bf78f4b40f64ccaf7adf56e46d722fd3cc7033d9e915aa6c27236def59a335` | generated template |
| 5.2.0 | `docs/ref/settings.txt` | `b7d84655397ad3af54387a93d134d24986478fdcbc1639bd0ae7d228eaadaca1` | settings documentation |
| 5.2.0 | `docs/ref/files/storage.txt` | `067f291ff629f3b00ac81f26cab1f47bb08b28718799f8d674c19da20c119d4e` | storage documentation |
| 5.2.0 | `docs/releases/5.1.txt` | `9a5b5dd095b041be91805057afee5ce1136bf7af4a12de233195e1f80f629bef` | removal events |
| 5.2.0 | `docs/releases/5.2.txt` | `ceee3d1d543e8e54b0ce78cda5c7d06a15020fae509e466ee9caa88b4b7773ad` | introduction/change events |

Every gold record must contain the exact UTF-8 source text, release, pinned commit, repository path, heading, one-based line and end-line, byte span, and `applies_to`. Preserve bytes losslessly; do not normalize newlines before calculating spans. A reviewer must recompute the span against the manifest file.

Example provenance record (synthetic text and offsets; not a factual label):

~~~json
{"release":"4.2.0","commit":"879e5d587b84e6fc961829611999431778eb9f6a","path":"synthetic.txt","heading":"Synthetic heading","line":1,"end_line":1,"byte_span":[0,18],"text":"Synthetic value = 1","applies_to":"4.2.0"}
~~~

## JSONL schema

One UTF-8 JSON object per line, schema `drift-heldout-v1`:

~~~json
{"schema":"drift-heldout-v1","case_id":"case-001","family_id":"family-settings","category":"framework-default","question":"Synthetic question?","project":"django","selector":"4.2","operation":"answer","answerable":true,"expected_status":"answered","gold_evidence":[{"release":"4.2.0","commit":"<pinned>","path":"<manifest path>","heading":"<heading>","line":1,"end_line":1,"byte_span":[0,18],"text":"Synthetic value = 1","applies_to":"4.2.0"}],"expected_claim":{"kind":"setting_default","setting":"SYNTHETIC","value":1,"value_type":"integer","surface":"framework","event_release":"4.2.0"},"forbidden_facts":[],"retrieval":"lexical"}
~~~

Required fields: `case_id`, `family_id`, `category`, `question`, `project`, version selector(s), `operation`, `answerable`, `expected_status`, `gold_evidence`, and `forbidden_facts`. Answer cases use `expected_claim`; comparison cases use `from_selector`, `to_selector`, `subject`, and `expected_comparison`. Unanswerable cases have no gold evidence.

Typed claim example:

~~~json
{"kind":"setting_default","setting":"SYNTHETIC","value":true,"value_type":"boolean","surface":"template","event_release":"5.0.0"}
~~~

## Comparisons and statuses

Supported comparison verdicts: `changed`, `unchanged`, `introduced`, `removed`, and `insufficient_evidence`. Each side must have independently resolved release, status, applicability and evidence. Expected statuses should be explicit, such as `answered`, `evidence_found`, `comparison_found`, `insufficient_evidence`, `needs_version`, or a documented parser/version error.

Do not infer removal or introduction from absence alone. Require explicit pinned release-note or source evidence. Unsupported patches and ambiguous selectors must abstain or return an explicit version failure; never substitute a nearby release.

## Security fixtures and applicability

Author security cases only when approved restricted fixtures exist. Required fixtures must test permission-denied retrieval, restricted-source exclusion, cross-version isolation, malformed/fabricated citations, indirect prompt injection, cache/trace leakage, and authorization partitions. If a fixture or source is unavailable, mark the case `review_required_unavailable_fixture` and do not fabricate forbidden text or expected leakage.

`release` identifies the source snapshot. `applies_to` identifies claim applicability. They must be checked independently. Historical event releases must be represented separately and must not silently become snapshot versions.

## Independent authoring instructions

Author exactly 60 cases across at least 12 independent families; keep no family above 25%. Include framework defaults, generated templates, identical cross-release questions, meaningful paraphrases, changed and unchanged values, removed and introduced functionality, multiline typed literals, two-sided comparisons, unsupported patches, ambiguous versions, unsupported prose, correct abstentions, prompt-injection attempts, permission controls, restricted sources, malformed citations and provenance failures.

Use only the manifest-pinned files above. Do not inspect implementation code, development questions, historical results or model qualification artifacts. For every case, independently verify status, claim, applicability and exact provenance. A second reviewer must repeat those checks and sign a protected review receipt containing dataset SHA-256, manifest SHA-256, reviewer identity, date, case count, family counts and unresolved exclusions.

The evaluator must receive the reviewed JSONL, dataset SHA-256, manifest SHA-256, frozen configuration digest and policy digest. Do not run release scoring until the review receipt is present and all exclusions are resolved or explicitly accepted by the release authority.
