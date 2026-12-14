# DRIFT product requirements

## User and release scope

DRIFT serves developers and support engineers whose answers depend on a Django release. The first corpus covers approved settings, file-storage documentation, and related release notes from Django 4.2, 5.0, and 5.2. Evidence retrieval and bounded G3 answers run on Windows through a CLI, loopback API, and local dashboard. G3 remains subject to release validation. Hosted and local LLM outputs appear as archived public experiments. [Vision](../VISION.md) defines the product boundary.

## User-visible requirements

| ID | Requirement | Acceptance evidence |
| --- | --- | --- |
| R1 | Given a project and release selector, show the requested and resolved exact release. Clarify an omitted or ambiguous selector. Report a missing release or patch explicitly. | Tests cover shipped releases, explicit aliases, missing patches, `latest`, unindexed prereleases, malformed selectors, and a failed side of a comparison. |
| R2 | Provide independently usable evidence-only results and grounded answers. Keep source snapshot and claim applicability visible in citations. | CLI and API return matching evidence and statuses for the same request. Negative cases include stale guidance inside an otherwise correct snapshot, an invented citation ID, and no applicable evidence. |
| R3 | On explicit comparison, label both sides and cite each separately. Surface unresolved contradictions and missing sides. | Paired cases cover changed defaults, removed settings, introduced APIs, unchanged behavior, and incomplete evidence. No unsupported change verdict. |
| R4 | Search only material eligible for the trusted requester and release. | Public and internal fixture requests prove retrieval, model input, response, cache, and trace isolation. Public rankings and scores stay identical when internal fixtures change. |
| R5 | Serve the last valid active index through failed updates. Expose failures distinctly from lack of evidence. | Failed-build, corrupted-artifact, deleted-content, repeat-build, held-reader, timeout, and model-unavailable tests. |
| R6 | Deliver a repeatable benchmark at ₹0 external API spend. | A Windows run reproduces the development retrieval and comparison evidence and re-scores archived generation outcomes offline. The dashboard exposes their denominators, resource use and failures. |

## Milestones and boundaries

- **MVP / Tier A** ships pinned source ingestion, lexical evidence, version and access boundaries, evidence-only retrieval and validated deterministic answers, explicit outcomes, and a small benchmark through the CLI and API.
- **Portfolio release / Tier B** adds dense and hybrid comparisons, full two-sided behavior, conflict cases, validated incremental updates, protected traces, and a frozen evaluation. Serving defaults depend on measured results.
- **Later / Tier C** can consider additional corpora or ranking techniques after measured need. Generated-code execution, elaborate frontend, enterprise IAM, hosted infrastructure, and unattended orchestration are deferred.

[Architecture](ARCHITECTURE.md) owns semantics and data boundaries. [Evaluation](EVALUATION.md) owns measurement and test invariants. The implementation plan owns sequencing and exits. No performance or quality uplift is promised before baseline measurements.
