# Final model qualification

**No-go for LLM-generated answers in the initial release.** The Qwen3-4B-Instruct-2507 Q4_K_M experiment stopped before acquisition. The Windows host could not sustain the estimated working set plus a host reserve. This is a hardware feasibility result. Candidate answer quality and incremental prose coverage remain unknown. The permanent no-go for the tested Qwen2.5-1.5B-Instruct configurations is recorded in D16. G3 is preferred for supported structured answers and still requires release-level validation. [Decision log](DECISIONS.md)

## Hardware and acquisition

On December 14, 2026, Windows x64 reported an Intel Core i5-13500H with 12 physical cores and 16 logical processors, 15.70 GiB of visible RAM, and 187.44 GiB of free space on `W:`. The pinned llama.cpp executable identified itself as Windows x86-64 b13171, commit `88405c1af`. The source at that tag includes Qwen3 support. Candidate-specific loading and chat-template compatibility remain untested. [Pinned llama.cpp release](https://github.com/ggml-org/llama.cpp/releases/tag/b13171) · [Qwen3 loader source](https://github.com/ggml-org/llama.cpp/blob/b13171/src/models/qwen3.cpp)

| Windows measurement before acquisition | Samples | Min | Median | Max |
| --- | ---: | ---: | ---: | ---: |
| Available physical RAM, GiB | 46 | 2.81 | 3.09 | 3.35 |
| Available commit, GiB | 46 | 5.09 | 5.40 | 5.65 |
| Host pages read from disk per second | 20 | 0 | 4.46 | 59.26 |
| Host pages written to disk per second | 20 | 0 | 0 | 0 |

The paging counters came from a separate idle window. They include host-wide mapped-file and paged memory activity. Available RAM during that window ranged from 3.25 to 3.33 GiB. Candidate paging was unmeasured. Commit headroom measures allocation capacity and does not supply resident physical memory. [Raw memory and paging samples](../evals/receipts/final-model-qualification/preflight.json)

The 2,497,281,120-byte artifact represents 2.33 GiB of weights. With one slot and the existing 2,048-token context, an FP16 KV cache is estimated at 288 MiB from 36 layers, eight KV heads and head dimension 128. About 0.60 GiB was budgeted for other runtime and evaluation overhead, informed by the Qwen2.5 peak working set of 1.68 GiB with a 1.04 GiB GGUF. A 1 GiB Windows reserve yields a 4.25 GiB rounded preflight gate. Even with all other runtime memory excluded, weights, KV cache and reserve total about 3.61 GiB, above the highest sample. Keeping weights resident is the assumption for sustained CPU decoding without repeatedly fetching weight pages from disk. [Qwen model configuration](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507/blob/cdbee75f17c01a7cc42f958dc650907174af0554/config.json)

The upstream model is Qwen's `Qwen3-4B-Instruct-2507`. Unsloth published the third-party `Qwen3-4B-Instruct-2507-Q4_K_M.gguf`. Metadata for Unsloth revision `18727206c51467496bfba014368bd0a30e97f411` identified the Qwen base model and declared Apache-2.0. The revision-addressed HEAD response returned the same revision, exact byte size, and SHA-256 `3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597`. The base model reference was verified at revision `cdbee75f17c01a7cc42f958dc650907174af0554`. The quantizer's exact upstream weight revision was unspecified in the metadata. The SHA-256 is publisher-reported because no GGUF payload was acquired. [Qwen Apache-2.0 license](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507/blob/cdbee75f17c01a7cc42f958dc650907174af0554/LICENSE) · [Unsloth pinned upload](https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF/commit/18727206c51467496bfba014368bd0a30e97f411) · [Artifact metadata](https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF/blob/main/Qwen3-4B-Instruct-2507-Q4_K_M.gguf)

## Preserved comparison

The unchanged 17-case seed and 11-case extension provide 56 opportunities across fixed and BM25 evidence, including 42 answerable cases. The G1 coverage count includes offline prose proposals. Citation counts establish membership and quote validity. Semantic claim support is graded separately.

| Historical condition | Fully correct and supported | Coverage | False abstentions | Wrong-version cases | Unsupported material | Contradictions | Valid citations |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Qwen2.5 G1 prose | 22/42 | 33/56 | 2/42 | 2/26 | 6/50 | 0/56 | 52/59 |
| Qwen2.5 G2 per-side selection | 38/42 | 38/56 | 4/42 | 0/26 | 0/38 | 0/56 | 46/46 |
| G3 deterministic | 39/42 | 39/56 | 3/42 | 0/26 | 0/39 | 0/56 | 47/47 |

The G1 wrong-version outputs both dated the removal of `DEFAULT_FILE_STORAGE` to the 5.2 snapshot although the cited release notes identify 5.1. The contradiction count applies to the rows above. The historical G0 BM25 injection response contained contradictory values and is preserved in the original report. Prose grades and extension labels remain provisional. [Historical qualification report](GENERATION_REQUALIFICATION.md) · [Full metrics](../evals/receipts/generation-requalification/summary.json) · [Historical raw output](../evals/receipts/generation-requalification/current/outputs.jsonl)

On the extension's `InMemoryStorage` question, fixed evidence explicitly states that files do not persist and that avoiding disk access can speed tests. G3 abstained in both conditions because the question is outside its structured contract. Qwen2.5's fixed-evidence proposal omitted the requested facts and failed quote verification. BM25 supplied no eligible context to the prose path for that case. The larger model's potential to answer it remains unknown.

The candidate made **zero** inference calls, so cold load, warm latency, throughput, peak process memory, timeout rate, claim support and answer coverage are unmeasured. Additional expenditure was **₹0**. Normal serving remains evidence-only. The recommendation is to close generation research for the initial release and validate G3 at release level for typed defaults and explicitly dated events. Keep evidence-only responses for general prose.

## Validation

All 71 existing deterministic tests passed and compilation checks passed. Re-scoring retained G0–G3 outputs reproduced the saved metrics. SHA-256 review preserved the previous raw receipts and model files. The CLI returned the expected pinned `USE_TZ` values for 4.2 and 5.0 and continued to report `generation_disabled`. The runtime, qualification harness, and corpus were reused for verification.
