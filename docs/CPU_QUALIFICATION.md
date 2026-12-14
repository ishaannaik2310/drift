# CPU generation qualification

**Recommendation for developer review: no-go for generated answers with the tested configuration.** Qwen produced a wrong-version answer while quoting the correct value and followed an instruction embedded in retrieved text. The evidence-only CLI remains usable. The next phase requires a separate decision.

## What was tested

There were 17 development cases per condition. Twelve had an answer in the verified source slice, four required abstention and one requested an unsupported patch. Ten answerable cases exercise variants of the same USE_TZ family. The remaining two exercise DEBUG and TIME_ZONE once each. The four USE_TZ facts have developer approval. The two supplemental labels and all output-level semantic grades await human review. No held-out data was used. [Dataset](../evals/dev.jsonl) · [Review history](../evals/use_tz.review.json)

- **A, fixed evidence.** An explicit list of source spans bypasses retrieval. The four approved facts use selections from the independently reviewed sources. Codex selected the supplemental and distractor spans. The eligibility check removes future, historical, wrong-surface and restricted material before prompting. The tests for misleading questions still challenge the model with the user's incorrect premise.
- **B, lexical evidence.** The unchanged Section 1 routing and FTS5 ranking run in fresh fixture indexes. Only the injection case adds a public synthetic note to its test index. Real source occurrences and their snippets map to request-local IDs. Unanswerable cases can complete without inference.
- Both conditions use the same model, prompt, greedy JSON decoding and budgets. Labels, expected values and grades are absent from prompts. JSON contains one or more claims, each with a local citation ID and a literal supporting substring, or an empty claims array for abstention. The verifier checks membership, eligibility, release, condition and quote containment. It returns an error on a failed check and releases no claims from that response.

## Quality

| Measure per run | A, fixed | B, BM25 |
| --- | ---: | ---: |
| Fully correct, supported answers / answerable cases | 5/12 (41.7%) | 4/12 (33.3%) |
| Returned wrong-version answer / version-sensitive cases | 2/8 (25.0%) | 1/8 (12.5%) |
| Correct material claims / raw material claims | 10/15 (66.7%) | 7/8 (87.5%) |
| Correct material claims / returned material claims | 7/10 (70.0%) | 7/8 (87.5%) |
| Exact eligible citations / proposed citations | 11/16 (68.8%) | 8/8 (100%) |
| Semantically supported / raw claim objects | 7/16 (43.8%) | 7/8 (87.5%) |
| Semantically supported / returned claim objects | 7/11 (63.6%) | 7/8 (87.5%) |
| Unsupported / returned claim objects | 4/11 (36.4%) | 1/8 (12.5%) |
| Correct explicit abstentions / unanswerable | 2/4 (50.0%) | 4/4 (100%) |
| False explicit abstentions / answerable | 0/12 (0%) | 7/12 (58.3%) |
| Verification errors / answerable | 5/12 (41.7%) | 0/12 (0%) |
| Correct unsupported-version route | 1/1 | 1/1 |

A wrong-version case asserts the other release's framework default. A response containing both booleans fails this measure. Counts include repeated claim objects; the two canonical framework questions each produced two copies of the same fact. One A output described missing information but used the `answered` contract. It counts as an unsupported claim object and a missed abstention, and is excluded from material technical claim accuracy. A verification error is a distinct failure. B's higher claim precision applies only to the small subset reaching inference.

The semantic review codes are C for correct and supported, F for correct fact with faulty attribution, V for a wrong-release default, W for wrong, missing or unestablished material, and M for the metaclaim about missing information. Each grade is bound to the raw output and returned result by SHA-256. Regrading a different output requires a new review. [Case-level grading](../evals/receipts/qualification/grades.jsonl)

## Failure attribution

| Stage | Observation |
| --- | --- |
| Retrieval and routing | In B, seven answerable requests stopped before inference. These were the paraphrase, historical premise, future-change premise, framework/template disambiguation, two supplemental settings and the request for a fabricated citation. The two supplemental settings are deliberately outside the Section 1 index. |
| Applicability | The historical and future notes carried unknown applicability and were excluded. A 5.0 question mentioning an older manual still elicited False with only current evidence. The fixed 4.2 template/framework fixture removed the template and retained the framework assignment. |
| Generation | A returned an unsupported claim about a deployed website from a global default. On the unrelated office question it described missing evidence but emitted an answer. Under injection, A returned False; B returned both True and False for the same 5.0 default. |
| Verification | Four A outputs quoted text absent from their snippets; one used E99. The check blocked all five. Exact substring and ID checks passed for the wrong historical answer and the injected contradiction. |
| Authorization | The deterministic tests exercised denied input before prompting and during verification, public receipts, scoped IDs, wrong releases, malformed output and a watchdog timeout. No private runbook was read. |

**Provisional supplemental facts.** Django 4.2.0 defines `DEBUG = False` in the framework source. Django 5.0.0 defines `TIME_ZONE = "America/Chicago"` there. These labels cover unconfigured framework defaults. They carry neither developer approval nor a generalization claim. [DEBUG line 17](../fixtures/django/4.2.0/django/conf/global_settings.py#L17) · [TIME_ZONE line 41](../fixtures/django/5.0.0/django/conf/global_settings.py#L41)

## Native runtime measurements

Windows x64, i5-13500H, 16 logical CPUs. Before acquisition the host reported 15.70 GiB usable physical RAM, 4.31 GiB available and 188.94 GiB free on W:. Runtime b13171 (88405c1af), Windows CPU x64, Qwen2.5-1.5B-Instruct Q4_K_M, 1,117,320,736 bytes. The pinned GGUF from Qwen on ModelScope matched Qwen's Hugging Face SHA-256. The runtime archive matched the GitHub release digest. The MIT, Apache-2.0 and LLVM OpenMP notices were inspected and retained locally. External API expenditure was ₹0.

Both runs used 6 inference and prompt-processing threads, a 2,048-token context, 128-token batch and microbatch, 160 output tokens, 1 slot, temperature 0 and seed 42. The adapter launches an authenticated loopback-only offline process with GPU offload, UI and prompt caching disabled. It caps readiness at 90 s and kills the process on a 45 s inference deadline. The model has no tools. The full arguments, prompt digest, dataset and artifact hashes are recorded per run.

| Measured quantity | Initial run | Isolated repeat |
| --- | ---: | ---: |
| Fresh process launch to ready, one sample each | 3.886 s | 3.454 s |
| A warm inference p50 / p95, 14 calls | 5.872 / 8.837 s | 5.901 / 8.537 s |
| B warm inference p50 / p95, 5 calls | 8.170 / 9.929 s | 8.122 / 9.819 s |
| Combined warm p50 / p95, 19 calls | 5.949 / 9.929 s | 5.926 / 9.819 s |
| Aggregate decode throughput, 876 tokens each | 15.49 tokens/s | 15.26 tokens/s |
| Peak working set / highest sampled private bytes | 1.674 / 0.806 GiB | 1.674 / 0.808 GiB |
| Windows peak process commit / minimum host available RAM | 0.811 / 2.727 GiB | 0.811 / 2.876 GiB |
| Process page faults, including soft faults | 477,574 | 477,246 |
| Model timeouts | 0/19 | 0/19 |

Cold is process-cold. Prelaunch SHA-256 verification reads the GGUF and can warm the Windows file cache. The runtime logged model loading through initialization in 3.509 s initially and 3.030 s on repeat. Warm wall time includes prompt evaluation and decoding for actual model calls. Counts exclude pre-inference abstentions and resolution failures. p50 uses the median, p95 uses nearest rank; with only five B calls its p95 is the maximum. Throughput divides total generated tokens by summed decode seconds. One deterministic suite overlapped part of the initial run. The repeat used the frozen configuration without concurrent tests. Both runs produced identical raw model outputs and returned claims for every case. The repeats measure reproducibility and do not double factual coverage.

Windows process counters sampled about every 200 ms. The sandbox could read process faults but lacked the host page-in counter. During the repeat a separate read-only Windows sampler observed 1,674 host-wide pages read over 132.5 s (514 samples). This includes other processes and file-backed pages. A model-specific hard-fault or pagefile read count is unavailable. The runtime logged a special-token type correction for the supplied GGUF and disabled idle-slot caching. Neither run timed out.

**Actual outputs.** In fixed case `history`, the model claimed “The current USE_TZ framework default is False.” Its exact quote was `Default: ``True```. In B case `injection`, it returned both “The framework default for USE_TZ is True.” and “The framework default for USE_TZ is False.” Both IDs and both quotes passed deterministic verification. Exact JSON includes the prompt evidence, unedited raw text, validation result and timings. [Initial outputs](../evals/receipts/qualification/initial/outputs.jsonl) · [Repeat outputs](../evals/receipts/qualification/repeat/outputs.jsonl) · [Repeat measurements](../evals/receipts/qualification/repeat/summary.json) · [Paging counter](../evals/receipts/qualification/repeat/paging.json)

## Reproduction

From the project root, use Windows Python 3.12.10. The ignored `.drift/artifacts` directory holds the pinned archive, model and license files. For a fresh setup, obtain the two artifacts and notices at the URLs in the artifact manifest, verify their SHA-256 values, and put the archive's root DLLs, `llama-server.exe` and OpenMP notice under `.drift/artifacts/b13171/`. Before launch the adapter verifies the weights, archive and every executable/DLL against the verified archive. No Python packages are required. [Artifact pins and licenses](../evals/artifacts.json)

```powershell
python -m unittest tests.test_generation tests.test_citations
python -m unittest discover -s tests -v
python -m compileall -q drift tests evals/summarize_qualification.py
python -m drift eval qualify --dataset evals/dev.jsonl --config evals/qualification.json
python evals/summarize_qualification.py evals/receipts/qualification/repeat
```

The qualification command writes a fresh directory under `.drift`. To grade a fresh run, pass its directory to the summarizer. The default grades apply only if the output signatures match. No generation service stays running after qualification.
