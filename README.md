# culpa

[![CI](https://github.com/skyjafar-ds/culpa/actions/workflows/ci.yml/badge.svg)](https://github.com/skyjafar-ds/culpa/actions/workflows/ci.yml)

**Assertion frameworks tell you THAT a data-quality check failed.
culpa tells you WHICH rows to blame.**

Declare the invariants your event stream must obey — running totals that
must add up, turn-taking rules, monotone timestamps, anything you can
write as a window predicate. When they break, culpa ranks the records
most likely to be corrupt, tells you the violations each one explains, and
proposes the minimal repair — instead of dumping every row that any failed
check happened to touch.

```python
import culpa as rs

stream = rs.EventStream(records, group_by=("account",))
invariants = [
    rs.running_total("balance", "amount"),   # balance must follow amounts
    rs.monotone("timestamp"),                # time moves forward
]

for suspect in rs.culpa(stream, invariants)[:5]:
    print(suspect.record, suspect.score, suspect.repair_hint)
# -> the row index, how implicated it is, and the edit that would fix it
```

## The method (and what's new about it)

A failed pairwise check implicates *two* rows — which one is guilty?
culpa's score combines two signals:

1. **Coverage** — greedy selection on the conflict hypergraph (records =
   nodes, violations = hyperedges), scope-weighted. This part is classical:
   in database-repair theory, minimal repairs are exactly minimal hitting
   sets of this hypergraph.
2. **Counterfactual corroboration** — the contribution. Every violating
   window *proposes* the single-record edits that would satisfy it
   (a broken running total is fixable through the total *or* the delta —
   both stories are considered). Each story is then applied hypothetically
   and re-checked against **every window touching that record, including
   the ones that currently pass**. The true culprit has a story that fixes
   its violations with zero collateral damage; the innocent neighbor's
   stories break windows that were fine. Ties prefer the fewest-field
   repair (Fellegi–Holt's minimal-change principle).

The counterfactual is what resolves the two-suspect ambiguity that pure
coverage provably cannot — and the benchmark shows exactly that gap.

## Benchmark (reproducible: `python benchmarks/run_benchmark.py`)

12 injected corruptions per trial (off-by-N numerics, flipped flags,
neighbor swaps), 10 seeded trials per dataset. AP = average precision of
the ranking against the true corrupted rows. Baselines: `count_rank`
(rank rows by violation count), `zscore` (invariant-blind outlier
detection), `random` (shuffled flagged rows).

| dataset | **culpa (ours)** | count_rank | zscore | random |
|---|---|---|---|---|
| synthetic rally streams | **0.993 ± 0.007** | 0.787 ± 0.018 | 0.015 | 0.461 |
| synthetic ledgers | **0.915 ± 0.007** | 0.794 ± 0.017 | 0.020 | 0.700 |
| **real NCAA volleyball rally states** (6,586 records) | **0.994 ± 0.006** | 0.818 ± 0.009 | 0.003 | 0.517 |

Two side findings worth reading in [benchmarks/RESULTS.md](benchmarks/RESULTS.md):

- The assertion-tool behavior (`flag_all`) has ~99% recall but ~46-61%
  precision — it makes you inspect roughly twice as many rows as needed.
  Ranking is the point.
- Screening the real NCAA feed found **5.7% of real sets already violate
  the invariants** — genuine feed corruption, quantified for free by the
  same machinery.
- The z-score row is the quiet lesson: statistical outlier detection is
  *hopeless* on structural corruption (AP ≤ 0.02). An off-by-one score is
  invisible in a histogram; it screams against an invariant.

## What culpa is not

- **Not an anomaly detector.** It finds violations of invariants you
  declare, not statistical weirdness. (The benchmark shows why that's a
  feature.)
- **Not an auto-repairer.** `repair_hint` is evidence, not an action;
  fixing data without a human is how feeds get worse.
- **Not novel theory end to end** — and the docs say which part is which.
  Conflict hypergraphs and hitting-set repairs come from database research
  (see [docs/METHOD.md](docs/METHOD.md) for citations to HoloClean, denial
  constraints, and Fellegi–Holt); the counterfactual corroboration test,
  the sequence-invariant framing, and the injected-corruption localization
  benchmark are, to our knowledge, the new parts. The honest development
  story — including the version of the method that *lost* to a baseline
  and why — is in METHOD.md too.

## Install & use

```bash
pip install git+https://github.com/skyjafar-ds/culpa
```

Pure Python + NumPy. Built-in invariants: `running_total`, `turn_taking`,
`scored_turns` (rally-sport score chains), `monotone`, `RowRule`
(per-record predicates), and a `Chain` factory for custom pairwise rules —
custom invariants get coverage-based localization for free and full
corroboration if they implement repair proposals (two small functions).

The corruption injector and metrics are exported too, so you can measure
localization quality on *your* data before trusting it:

```python
result = rs.inject(clean_stream, n=20, seed=0, numeric_fields=["balance"])
ranking = [s.record for s in rs.culpa(result.stream, invariants)]
rs.average_precision(ranking, result.truth)
```

## Provenance

Generalized from the QC layer of [SixTwo](https://github.com/skyjafar-ds/sixtwo),
which validated 667k NCAA volleyball rally states with exactly these
invariants — by hand. culpa is what that experience looks like as a
method. Sibling projects: [rallycast](https://github.com/skyjafar-ds/rallycast),
[RallyBench](https://github.com/skyjafar-ds/rallybench).

## License

MIT.
