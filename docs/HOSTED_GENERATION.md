# Hosted generation qualification

## Initial Kun architecture critique

A larger hosted model is worth testing only for supported explanations and synthesis beyond G3. Moving evidence off the machine adds a disclosure boundary, provider dependency, and organization-wide quotas. Keep version resolution, authorization, exact evidence, typed answers and fallback deterministic. Add one structured completion interface with one new adapter and an offline qualification runner. Keep the historical local backend usable through the same interface. Avoid a provider registry, automatic fallback, tools and an online judge.

A valid citation can accompany a wrong statement. Check shape, applicability, exact quote and machine-readable typed assertions locally. Require independent claim-level grading for prose. The evaluation needs paired fixed and BM25 inputs, published omissions, and a measured prose gain over G3. Separate provider failures from abstentions and verification failures. Treat a quota limit as a stopping condition and count each attempt before dispatch.

DRIFT adopts those recommendations with two scope choices. The external experiment accepts only approved questions from the pinned development datasets and exact public corpus passages. It does not rely on public-profile membership to classify the query or trust synthetic records. Hosted candidates stay offline because general prose entailment has no deterministic verifier. The run uses a single structured prose condition, preserving the scarce quota for the full paired matrix. Existing selection baselines remain local. No new service, queue or framework is needed.

[Kun reference](https://github.com/kunchenguid/kun) · [Prior qualification](GENERATION_REQUALIFICATION.md)

## Implemented boundary

The experimental runner is separate from normal serving. The existing local adapter and Groq implement `complete(messages, schema)`. Groq uses the Windows system TLS client with a fixed HTTPS endpoint, no redirects, tools, streaming, automatic retries, or paid fallback. Authentication uses the Windows process key, with the configured Windows user variable as fallback. The key is passed to the client on stdin for the HTTP authorization header. It is excluded from prompts, arguments, traces and receipts. A live run binds one key to its model check and subsequent attempts.

Each outgoing question must match a pinned development case approved for public use. Passages must match exact pinned public evidence, with valid release and applicability. Payloads contain the question, release and side labels, public excerpts and request-local IDs. Corpus paths, hashes, index diagnostics, role metadata, labels and any synthetic/private fixture stay local. The provider receives no tool definitions. Groq documents limited retention for security and reliability and provides separate organization data controls. This experiment assumes public data can leave the machine. [Groq data controls](https://console.groq.com/docs/your-data)

The adapter requests strict JSON Schema on `openai/gpt-oss-120b`, with a 6,000-byte serialized request ceiling, a 512-completion-token ceiling and a 25-second transport deadline. A SQLite ledger reserves one attempt before dispatch and persists the manual 60-attempt cap across output directories. A run requires operator-confirmed Free status and exact effective limits. It enforces request and reserved-token budgets across rolling minute/day windows. A provider 429 ends live dispatch and records its numeric `Retry-After`. Latency is measured around HTTP separately from local quota pacing. Remote inference is never retried automatically. [Strict structured outputs](https://console.groq.com/docs/structured-outputs) · [Groq limits and headers](https://console.groq.com/docs/rate-limits)

Local checks reject invalid IDs, quote mismatches, incompatible releases and event dates, claimed literals inconsistent with trusted typed evidence, and recognizable conflicting assignments. Prose that passes remains an offline candidate awaiting independent semantic review. G3 and evidence mode remain usable regardless of provider failures. The configured schema and model behavior still need an authorized live test.

## Observations with zero inference

An authenticated metadata GET confirmed that the configured key can access `openai/gpt-oss-120b`. It did not generate tokens. Public Free-plan availability is documented. The key's actual plan and organization/project limits were not verified and cannot be inferred from model discovery. No credential values, prompts, or raw model replies were written. Additional expenditure was ₹0. [Model discovery](../evals/receipts/hosted-qualification/model-access.json) · [Model documentation](https://console.groq.com/docs/model/openai/gpt-oss-120b)

| Condition | Matrix rows | Eligible outbound | Historical G1 fully correct | Historical G3 fully correct |
| --- | ---: | ---: | ---: | ---: |
| Fixed seed | 17 | 12 | 10/12 | 12/12 |
| Fixed extension | 11 | 9 | 4/9 | 8/9 |
| BM25 seed | 17 | 11 | 5/12 | 11/12 |
| BM25 extension | 11 | 8 | 3/9 | 8/9 |

The 16 withheld opportunities include eight local-only questions, four unresolved exact releases, two insufficient comparisons and two with no eligible context. The two injection opportunities drop the synthetic passage, so they do not reproduce the historical model prompt. The fixed `InMemoryStorage` case is the direct prose opportunity beyond G3. BM25 supplies no eligible context for that same question. Hosted correctness, version and contradiction rates, citation semantics, performance and incremental value are unmeasured. [Dry-run summary](../evals/receipts/hosted-qualification/dry-run/summary.json) · [All 56 local rows](../evals/receipts/hosted-qualification/dry-run/outputs.jsonl) · [Historical G0–G3 results](../evals/receipts/generation-requalification/summary.json)

## Post-implementation Kun review

Independent review found four material gaps. Retrieval faults could resemble empty context, rejected wrong-release outputs could vanish from aggregate counts, escaped credentials could survive the response filter, and reported latency could include quota sleep. The runner now keeps operational statuses, lists deterministic rejection reasons separately from semantic grades, checks decoded response content before recording it, and measures HTTP time independently. Planning also shares the transport byte ceiling, and successful results require the expected model and terminal completion status. Review confirmed that model discovery cannot verify account billing or current quota.

The benchmark reports both the full matrix and outbound-eligible paired gains/losses when independent grades are supplied. A single eligible prose miss is insufficient to qualify broad synthesis. General entailment, actual provider errors and account-specific pacing remain unresolved until a live run is authorized.

## Windows operation

Install the key through **Edit environment variables for your account** in Windows. Add `GROQ_API_KEY` as a user variable and paste its value directly into the dialog. Do not source the key from a project file. Verify the Free plan and effective limits for the key's organization and project in the Groq console. The quota JSON takes positive values for `requests_per_minute`, `requests_per_day`, `tokens_per_minute`, and `tokens_per_day`. Supply `input_tokens_per_minute` and `output_tokens_per_minute` together when the console displays a split. Keep the non-secret quota file under `.drift`.

Use the existing Windows Python environment. The metadata and default planning commands make zero inference calls.

```powershell
$DriftPython = '.\.drift\retrieval-venv\Scripts\python.exe'
& $DriftPython -m evals.qualify_groq --check-model
& $DriftPython -m evals.qualify_groq --output .drift/hosted-plan
& $DriftPython -m unittest discover -s tests -v
& $DriftPython -m compileall -q drift tests evals
```

After express authorization for inference and verification of the Free plan and quotas, the runner requires `--run-hosted`, `--confirm-free-tier` and `--quota` together. A later `--grades` pass binds provisional reviewer marks to raw output hashes, compares with G3, and reuses the original historical scoring logic.

**Release disposition.** Hosted generation is a no-go for serving until the live evaluation is authorized, completed, reviewed, and demonstrates supported additional capability. The initial release recommendation remains evidence-first with G3 for supported structured facts after release validation.
