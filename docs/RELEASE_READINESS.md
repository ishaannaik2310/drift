# Release readiness report

Date of the release-candidate freeze: 2026-12-15. The initial Kun review recommended freezing the smallest supported local contract, treating resource protection as an explicit boundary, and refusing production claims that the measurements cannot support. The final review is pending after the gates below.

## Configuration and development evidence

The frozen material digest is recorded in [RELEASE_CONFIGURATION.md](RELEASE_CONFIGURATION.md). The Django manifest digest is `e169501ef2226867a3ac13ead8139c2cc2c14bb3b4e695c21f8249d59138612a`. Development dataset digests are `cfddc46c2c305471d49a2379d3b6bf9fa369388cf3ca1aa8535932fba9088122` for the seed, `7a9025ebdd7beefb44c134d8cd83888c0cdcf5a058d59f69d60b2726ee305eea` for retrieval, `10195172e04cdfca20e57af94b883359aa65fa6ee3574859dcf18228fbd6b6f2` for comparisons, and `fbeae8305e9f3154f10ca46c5fe85cfc5b392bf8ccf19659432734bb198e5add` for the challenge set.

The clean and incremental lifecycle receipts remain in `.drift/lifecycle-validation`. They verified all six lexical partitions, all six BGE matrices, source provenance, exact occurrence identity, vector rebinding, activation, rollback, interruption recovery, and public/internal isolation. The full test suite passed 99/99. Compilation, JavaScript syntax, whitespace and browser checks passed.

## Operational measurements

The test used the installed Windows loopback application on the isolated catalog at port 8768. Each row is one request, with sample counts equal to the concurrency column. p99 is the nearest-rank value for that sample set.

| Method | Concurrency | Samples | p50 ms | p95 ms | p99 ms | Errors |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| BM25 | 1 | 1 | 23.9 | 23.9 | 23.9 | 0 |
| BM25 | 4 | 4 | 26.4 | 34.9 | 34.9 | 0 |
| BM25 | 8 | 8 | 51.3 | 59.5 | 59.5 | 0 |
| BM25 | 16 | 16 | 117.2 | 127.4 | 127.4 | 0 |
| Dense | 1 | 1 | 1,195.0 | 1,195.0 | 1,195.0 | 0 |
| Dense | 4 | 4 | 15.1 | 1,073.9 | 1,073.9 | 3 |
| Dense | 8 | 8 | 26.6 | 1,140.1 | 1,140.1 | 7 |
| Dense | 16 | 16 | 46.6 | 1,149.8 | 1,149.8 | 15 |
| Hybrid | 1 | 1 | 1,324.3 | 1,324.3 | 1,324.3 | 0 |
| Hybrid | 4 | 4 | 19.8 | 1,180.7 | 1,180.7 | 3 |
| Hybrid | 8 | 8 | 25.5 | 1,146.9 | 1,146.9 | 7 |
| Hybrid | 16 | 16 | 54.0 | 1,149.1 | 1,149.1 | 15 |

The dense and hybrid error pattern is the existing one-slot embedding backpressure, which returns a bounded operational error to excess concurrent callers. BM25 sustained all tested requests. No throughput target was invented. The clean BGE build measured 448.29 seconds, 1.18 GiB peak private memory, 604 MiB peak working set, and 2.63 GiB minimum available host memory. The system has no distributed queue, cache, or autoscaling contract.

## Held-out gate

No held-out evaluation set or independently verifiable held-out digest exists in the repository or approved local store. The available files are development, challenge, comparison, retrieval, and historical qualification artifacts. Held-out evaluation was therefore not opened and no held-out metrics are reported. This blocks a production-readiness claim that requires held-out evidence.

## Readiness decision

The supported local evidence and deterministic-answer contract is technically exercised and security-hardened for a single trusted Windows operator. The release is **not production-ready under the requested release contract** because the independent held-out gate is blocked and because dense/hybrid concurrent requests intentionally reject excess work. The next release candidate must supply an independently hashed held-out set, run it against this unchanged configuration, and decide whether the one-slot backpressure behavior is acceptable for the intended local workload.
