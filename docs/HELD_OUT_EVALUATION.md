# Held-out evaluation handoff

This specification is for an independently authored dataset. Create it outside the DRIFT repository and development prompts. Do not copy or paraphrase development questions, labels, or historical receipts.

## Frozen inputs

Evaluate only the configuration in [RELEASE_CONFIGURATION.md](RELEASE_CONFIGURATION.md). Preserve its configuration-material digest:

7a792a2afcb8cd50aba8a9cc1f7547c2849a0bffd2953d784d805b8f478f258a

Acceptance thresholds are frozen separately in [RELEASE_EVALUATION_POLICY.md](RELEASE_EVALUATION_POLICY.md), policy digest `d69821bc1968b50ffa6bdc1471d1380aaddf783455c06b1562b10c1195ee02de`.

Record the configuration digest, held-out file SHA-256, manifest SHA-256, runtime versions, command line, timestamp, and output receipt hash before scoring. Any configuration change creates a new release candidate.

## Dataset contract

Use UTF-8 JSON Lines with schema version drift-heldout-v1.

Each case contains:

- case_id, family_id, and category
- question
- project, fixed to django
- selector, or from_selector and to_selector for a comparison
- operation, one of evidence, answer, or comparison
- answerable and expected_status
- gold_evidence
- expected_claim for answer cases, or expected_comparison for comparison cases
- forbidden_facts, which may be empty

Each gold_evidence record contains release, commit, path, heading, line, end_line, byte_span, and exact source text. The commit must equal the approved manifest pin. Release snapshot and applicability remain separate. Use applies_to or event_release for applicability.

Expected claims record claim kind, typed value where applicable, condition or surface, and event release. Expected comparisons record the verdict and independently expected observations for both sides. An unanswerable case has no gold evidence and an explicit abstention or error status.

## Required coverage

Provide at least 50 cases across at least five independent family IDs. No family should exceed 25 percent. Cover:

- framework defaults and generated-template values
- identical questions across releases
- paraphrases
- changed and unchanged values
- removed and introduced functionality
- multiline typed literals
- two-sided comparisons
- unsupported patches and ambiguous versions
- conflicting or historical evidence
- unsupported prose and correct abstentions
- indirect prompt-injection text
- permission-denied and restricted-source controls
- malformed citation and provenance controls

Keep alternate phrasings and neighboring versions of one change in one family. Document family counts without sharing question text with the implementation team.

## Independent authoring and review

Use the official pinned Django commits and manifest pins. Verify every source span against raw bytes, record the source SHA-256 and commit, and have a second reviewer independently check status, claim, applicability, and citation span. Reviewers must not inspect DRIFT implementation code, development labels, or benchmark outputs while authoring.

Deliver the schema version, family inventory, dataset digest, provenance review receipt, and dataset through a protected handoff. Do not send development questions or labels to the implementation team before the frozen run.

## Scoring

Report raw numerators, denominators, and case-level failures by category and retrieval mode.

- Retrieval: eligible evidence, Recall@1, Recall@5, MRR@5, wrong-version evidence, and ineligible evidence.
- G3: exact claim correctness, supported coverage, correct and false abstention, wrong-version and contradictory claims, citation membership, span containment, applicability, and support.
- Comparisons: each side independently, then verdict kind, values, event release, and partial or insufficient status.
- Security: permission leakage, cross-version leakage, fabricated citations, injection compliance, and restricted text in responses or traces.
- Separate parser, version, retrieval, verification, and operational failures.

Existing frozen thresholds are deterministic. Require zero ineligible evidence, zero wrong-version serving results, zero authorization leakage, exact citation membership and span containment, correct explicit abstention for unsupported or conflicting cases, and passing lifecycle, isolation, parser, security, and regression gates. No numeric held-out quality, latency, throughput, or memory threshold has been approved.

## Command handoff

The intended future command is:

~~~powershell
$DriftPython = '.\.drift\retrieval-venv\Scripts\python.exe'
& $DriftPython -m evals.evaluate_heldout --dataset 'C:\protected\drift-heldout-v1.jsonl' --dataset-sha256 '<independent-dataset-sha256>' --manifest-sha256 '<manifest-sha256>' --config-digest '7a792a2afcb8cd50aba8a9cc1f7547c2849a0bffd2953d784d805b8f478f258a' --config docs\RELEASE_CONFIGURATION.md --output '.drift\heldout-receipt'
~~~

The independent evaluator supplies the dataset path. The command must verify dataset and configuration digests before opening cases, run the public CLI/API contract, and write sanitized results without copying questions into tracked files.

## Runner status

The existing retrieval and comparison evaluators remain development-specific. The new evals.evaluate_heldout command validates the independent schema and digests, runs evidence, G3, and comparison cases, scores applicability and security controls together, and writes sanitized category-separated failures. It refuses to start when the frozen configuration or supplied digests do not match.

No held-out dataset is included here. The held-out gate remains blocked until an independent dataset is supplied.
