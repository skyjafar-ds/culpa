# culpa benchmark results

12 corruptions per trial (perturb/flip/swap), 10 seeded trials per dataset; corruptions well-separated. AP = average precision of the ranking against the true corrupted records; effort = fraction of the stream inspected (following the ranking) to find every corruption. mean ± s.e.

## synthetic rally streams (30 sets/trial)

| method | AP ↑ | effort ↓ |
|---|---|---|
| **culpa (ours)** | 0.993 ± 0.007 | 0.109 ± 0.099 |
| count_rank | 0.787 ± 0.018 | 0.117 ± 0.098 |
| zscore | 0.015 ± 0.004 | 0.921 ± 0.017 |
| random | 0.461 ± 0.016 | 0.119 ± 0.098 |

`flag_all` (assertion-tool behavior, unranked): precision 0.459 ± 0.014, recall 0.993 ± 0.007, F1 0.626 ± 0.012.

## synthetic ledgers (20 accounts x 60 tx)

| method | AP ↑ | effort ↓ |
|---|---|---|
| **culpa (ours)** | 0.915 ± 0.007 | 0.025 ± 0.000 |
| count_rank | 0.794 ± 0.017 | 0.024 ± 0.001 |
| zscore | 0.020 ± 0.001 | 0.956 ± 0.021 |
| random | 0.700 ± 0.034 | 0.024 ± 0.001 |

`flag_all` (assertion-tool behavior, unranked): precision 0.609 ± 0.012, recall 1.000 ± 0.000, F1 0.757 ± 0.009.

## REAL NCAA rally states (6,586 records)

| method | AP ↑ | effort ↓ |
|---|---|---|
| **culpa (ours)** | 0.994 ± 0.006 | 0.102 ± 0.100 |
| count_rank | 0.818 ± 0.009 | 0.104 ± 0.100 |
| zscore | 0.003 ± 0.001 | 0.912 ± 0.020 |
| random | 0.517 ± 0.025 | 0.104 ± 0.100 |

`flag_all` (assertion-tool behavior, unranked): precision 0.476 ± 0.017, recall 0.994 ± 0.006, F1 0.641 ± 0.016.

## Real-data screening note

Of 159 real NCAA sets screened, 94.3% satisfied both invariants exactly; benchmark ran on 150 clean sets (6,586 rally records) with corruption injected. The screen-failure rate is itself a measure of feed quality.
