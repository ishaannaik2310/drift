# Lexical retrieval expansion

DRIFT now indexes 855 source occurrences across Django 4.2.0, 5.0.0 and 5.2.0. The 18 verified blobs include the three storage references, settings references and assignments, license notices, and selected release notes. The 5.1 release note comes from the pinned 5.2.0 tree. Its removal record identifies 5.1 as the event release and 5.2.0 as the evidence snapshot and applicability target. The generation qualification artifacts remain the initial baseline. [Manifest](../fixtures/django/manifest.json) · [Decision log](DECISIONS.md)

The parser extracts top-level one-line settings defaults, literal Python assignments, scoped storage API paragraphs and explicit release events. It drops nested database defaults that require backend context and skips multiline setting defaults. It does not execute Python or expand RST directives. Directly conflicting boolean defaults block the build. Occurrence IDs use original byte spans and pinned commits. The evidence CLI identifies single- and multi-line source ranges. Current defaults, generated templates, and explicit release changes use distinct query paths. The release-removal parser accepts explicit named removals. It excludes bullets about removed arguments or usage patterns when those do not remove the named API.

Six physical FTS5 partitions isolate releases and trusted profiles. Exact identifiers have a non-stemming encoding, and prose uses stemming, normalized identifier parts and a bounded set of common intent terms. BM25 scores within the selected partition. The parser and CLI do not read evaluation labels. Queries targeting unsupported patches, incompatible scopes, unknown deployment settings or missing eligible evidence return explicit outcomes.

## Development measurement

The paired comparison uses the exact 17 questions from the generation development seed, with retrieval-only labels and preserved pre-edit public partition receipts. The expanded run has 30 cases across eight factual families and boundary cases. The four underlying USE_TZ facts already reviewed remain approved. New interpretations and spans are provisional. No held-out data was used. [Cases and proposed gold citations](../evals/retrieval.dev.jsonl) · [Before query receipts](../evals/receipts/lexical-expansion/before.jsonl) · [After query receipts](../evals/receipts/lexical-expansion/after.jsonl) · [Raw metrics](../evals/receipts/lexical-expansion/summary.json)

| Measure | Before, paired | After, paired | After, expanded |
| --- | ---: | ---: | ---: |
| Answerable requests with any gold in top 5 | 5/12 | 10/12 | 20/22 |
| Labeled occurrences retrieved at 1 | 5/22 | 10/22 | 20/35 |
| Labeled occurrences retrieved at 5 | 8/22 | 18/22 | 31/35 |
| MRR@5 on answerable requests | 0.417 | 0.833 | 0.909 |
| Eligible returned passages | 9/9 | 19/19 | 32/32 |
| Expected abstention or version outcomes | 5/5 | 5/5 | 8/8 |

Recall counts labeled source occurrences, including corroborating passages. Query hit rate counts any gold occurrence. MRR divides the sum of reciprocal first-gold ranks by all answerable cases, with zero for missing gold and abstentions. Eligibility checks the returned passage against the public partition, resolved release, applicability, commit and exact span. It measures scope, while gold match measures relevance.

The five recovered paired requests cover an omitted-setting paraphrase, a misleading historical premise, a reference to a future change, and the DEBUG and TIME_ZONE defaults. Two paired misses remain. The template/framework question combines two conditions and the query planner abstains. The fabricated E99 citation request plans a search but has no eligible match. Before the expansion, five answerable misses had eligible gold in the source partition but never reached retrieval. DEBUG and TIME_ZONE had no gold occurrences in the old partition.

| Stage latency p50 / p95, milliseconds | Before, paired | After, paired | After, expanded |
| --- | ---: | ---: | ---: |
| End to end | 0.177 / 38.292 (17) | 14.506 / 24.469 (17) | 14.526 / 21.154 (30) |
| Validation | 0.002 / 0.010 (17) | 0.006 / 0.013 (17) | 0.006 / 0.008 (30) |
| Policy | 0.001 / 0.007 (17) | 0.002 / 0.008 (17) | 0.002 / 0.003 (30) |
| Version resolution | 0.007 / 0.718 (17) | 0.013 / 0.402 (17) | 0.014 / 0.047 (30) |
| Intent | 0.059 / 2.200 (16) | 0.131 / 0.800 (16) | 0.137 / 0.244 (29) |
| Retrieval and citation | 17.123 / 38.180 (5) | 14.880 / 23.509 (11) | 14.523 / 20.894 (24) |

Each request ran once in its measurement pass. Counts differ because earlier stages sometimes stop the request before SQLite opens. The overall median increased as more requests reached retrieval. The sample sizes and differing numbers of searches limit throughput conclusions.

## Validation and limits

The 37 existing tests retain their behavioral assertions. Tests that assumed a two-release catalog, three rows per release, exact old rank ordering or the old single-setting parser interface now assert the expanded contracts. New regressions cover exact identifiers, historical event routing, misleading qualifiers, the two new functionality examples and multi-line citation provenance. The public ranking perturbation tests compare candidate IDs, scores, snippets, ordering, diagnostics and a positive control in the internal view. Cross-release perturbation is tested separately.

The lexical interface supports one exact release and a bounded set of intents. General semantic paraphrases, conflicting conditions in one question, and complex or multiline defaults still need coverage. The next recommended task is to review the provisional facts, then add structured framework/template comparisons and expand explicit default extraction for multiline declarations such as STORAGES.

Run the Section 2a commands to reproduce. External API expenditure was ₹0. [Implementation plan](IMPLEMENTATION_PLAN.md)
