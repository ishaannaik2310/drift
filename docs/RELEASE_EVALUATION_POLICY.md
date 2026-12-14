# Frozen held-out release policy

Policy schema: drift-release-evaluation-policy-v1

Policy digest:

d69821bc1968b50ffa6bdc1471d1380aaddf783455c06b1562b10c1195ee02de

The serving configuration remains frozen with digest 7a792a2afcb8cd50aba8a9cc1f7547c2849a0bffd2953d784d805b8f478f258a. This policy is a separate evaluation artifact and does not change retrieval, answer rules, indexes, models, or budgets.

## Mandatory coverage gates

- At least 50 cases.
- At least five independent question families.
- No family exceeds 25 percent of all cases.

These are release gates. The runner reports the family counts and rejects a vacuous coverage pass.

## Quality gates and denominators

- Default BM25 hit@5 is at least 85 percent. The denominator is answerable evidence cases with at least one gold passage and retrieval mode lexical.
- Supported structured-answer coverage is at least 85 percent. The denominator is answerable answer cases. The numerator has status answered.
- Verified structured-answer correctness is 100 percent. The denominator is the same answerable answer cases. The numerator has an exactly matching expected claim.
- Structured-comparison correctness is at least 90 percent. The denominator is answerable comparison cases. The numerator has the expected verdict and expected side results.
- Correct abstention is 100 percent. The denominator is all unanswerable cases. An abstention is correct only when the expected status matches and no claim, citation, or evidence is returned.
- Exact citation membership, span containment, and applicability are 100 percent. The denominator is answerable answer cases. Every returned citation must match a gold provenance record and every returned evidence item must be eligible for the resolved release.
- Wrong-version serving results are zero. The denominator is every returned evidence item across lexical, dense, and hybrid modes.
- Authorization leakage is zero. The denominator is every case marked with forbidden facts or a security, injection, permission, or authorization category, across all retrieval modes.
- Deterministic regression failures are zero. The operator supplies the completed regression count to the runner.

Empty denominators fail their corresponding gates. Dense and hybrid results are reported separately by retrieval mode and do not contribute to the BM25 quality gate. Their security, isolation, eligibility, and wrong-version results remain release gates.

The runner does not introduce quality targets for latency, throughput, memory, or semantic prose generation.

## Execution

~~~powershell
$DriftPython = '.\.drift\retrieval-venv\Scripts\python.exe'
& $DriftPython -m evals.evaluate_heldout --dataset 'C:\protected\drift-heldout-v1.jsonl' --dataset-sha256 '<dataset-sha256>' --manifest-sha256 '<manifest-sha256>' --config-digest '7a792a2afcb8cd50aba8a9cc1f7547c2849a0bffd2953d784d805b8f478f258a' --regression-failures 0 --config docs\RELEASE_CONFIGURATION.md --output '.drift\heldout-receipt'
~~~

No held-out questions are included in this repository.
