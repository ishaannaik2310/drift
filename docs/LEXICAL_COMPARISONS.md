# Structured lexical comparisons

Section 2b uses the existing 18 verified Django blobs and indexes 990 source occurrences across 4.2.0, 5.0.0 and 5.2.0. The developer approved the previous factual labels. Exact source revalidation checked 35 references to 23 unique spans, including the release commit, line range, byte offsets and verbatim text. The original development dataset and prior receipts retain their original contents. [Review record](../evals/retrieval.review.json) · [Corpus manifest](../fixtures/django/manifest.json)

## Request and verdict contract

Use an exact setting or API symbol. Add `--version` for a framework default versus generated template comparison. Add `--from` and `--to` for two release sides. Cross-release comparisons default to framework defaults. Set `--kind template` for generated templates or `--kind capability` for documented availability.

Both release selectors resolve independently using the existing resolver. A single read of the active catalog pins both immutable partition pointers. Each side uses the authorized release partition and returns a requested selector, resolved release, commit, status, observation, evidence citations and a five-occurrence budget. The search asks for one extra row to detect overflow. A conflict or budget overflow withholds a verdict. A call can return applicable evidence for one side while the other lacks evidence or specifies an unknown version.

Value verdicts compare recursively typed values from exact setting or template sources. A removal verdict requires an earlier positive citation and an explicit removal record dated within the resolved interval. An introduction verdict can cite the later snapshot’s explicit introduction marker even when the earlier side has no direct citation. The overall status in that case is `partial_comparison`, and the verdict points to the later proof. Event versions, source snapshots and evidence applicability remain distinct fields. Capability evidence on both sides supports a presence claim. Differences in behavior require separate evidence.

## Parser and citation behavior

The parser reads RST `Default::` blocks and top-level Python assignments. It takes Python syntax trees as data and accepts bounded trees of scalar literals, lists, tuples and string-keyed dictionaries. Calls, names, comprehensions, duplicate keys and unsupported expressions stay outside typed comparison. JSON type tags distinguish values such as booleans, integers and tuples. Dictionary equality compares entries independently of source order. Citation snippets preserve original indentation and full source lines. Byte ranges use the verified upstream bytes, and remote URLs include the pinned commit and line range.

For `STORAGES`, the framework source and settings reference both support nested values for the `default` and `staticfiles` aliases. The 5.2 settings reference cites [lines 2628–2637](../fixtures/django/5.2.0/docs/ref/settings.txt#L2628-L2637). The 5.2 framework assignment cites [lines 278–285](../fixtures/django/5.2.0/django/conf/global_settings.py#L278-L285). The first benchmark exposed a truncated Python-source citation at the opening line. The recorded final run and regression test verify both full spans.

In the E99 case, the lexical planner formerly treated the requested ID as another symbol and required it in the source. The evidence query now recognizes and ignores a separate trailing `Cite E<number>` instruction while retaining the preceding question. It uses only source-derived occurrence identifiers. This rule covers the observed syntax. The unsupported mixed framework/template question remains an abstention in the single-question CLI. The structured comparison command handles that request explicitly.

## Observed CLI results

| Arguments after `python -m drift compare --project django` | Observed status | Observed verdict |
| --- | --- | --- |
| `--subject USE_TZ --version 4.2` | `evidence_found` | `different_values`, framework False and template True |
| `--subject USE_TZ --from 4.2 --to 5.0` | `evidence_found` | `changed_value`, False to True |
| `--subject STORAGES --from 4.2 --to 5.2` | `evidence_found` | `unchanged_value` for both nested backend entries |
| `--subject DEFAULT_FILE_STORAGE --from 5.0 --to 5.2` | `evidence_found` | `removed` in 5.1 |
| `--subject FileSystemStorage.allow_overwrite --from 5.0 --to 5.2 --kind capability` | `partial_comparison` | `introduced` in 5.1, cited in the 5.2 storage reference |
| `--subject USE_TZ --from 5.2.1 --to 5.2` | `partial_comparison` | `insufficient_evidence`, with `unknown_version` for 5.2.1 |

[Complete commands and raw JSON](../evals/receipts/lexical-comparisons/cli.txt)

## Measurements

| Metric on the unchanged 30-case suite | Section 2a | Section 2b |
| --- | ---: | ---: |
| Answerable queries with gold in the top five | 20/22 | 21/22 |
| Exact gold passage Recall@5 | 31/35 | 33/35 |
| MRR@5 | 0.9091 | 0.9545 |
| Eligible returned passages | 32/32 | 34/34 |
| Expected abstention or version outcomes | 8/8 | 8/8 |
| End-to-end p50 / p95 (30 requests each) | 14.526 / 21.154 ms | 8.281 / 15.160 ms |
| Retrieval and citation p50 / p95 (24 searches each) | 14.523 / 20.894 ms | 8.427 / 13.492 ms |

The E99 case is the only outcome change on the paired suite. One local measurement per request limits latency inference. The separate 12-case comparison suite passed all 12 expectations and matched all 29 labeled source passages. All 29 returned passages were eligible. Comparison end-to-end p50 and p95 were 17.591 ms and 60.752 ms across 12 requests. New expectations remain provisional. [New cases](../evals/comparison.dev.jsonl) · [Comparison receipts](../evals/receipts/lexical-comparisons/cases.jsonl) · [Metrics and stage timings](../evals/receipts/lexical-comparisons/summary.json)

Comparison coverage is limited to indexed settings, literal defaults and explicitly cited availability events. Runtime expressions, setting inheritance in deployed projects, semantic behavior changes and full natural-language comparison routing require different evidence or interfaces. The qualification CLI returns `generation_disabled`. External API expenditure was ₹0.
