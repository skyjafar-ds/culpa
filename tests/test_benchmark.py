"""End-to-end: on seeded injected corruption, localize must beat the baselines.

This pins the paper claim. If a refactor makes the method worse than
count_rank, these tests fail before the README gets a chance to lie.
"""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "benchmarks"))
from generators import ledger_stream, rally_stream  # noqa: E402

from culpa import average_precision, inject, rank  # noqa: E402
from culpa.baselines import count_rank, flag_all, random_rank, zscore_rank  # noqa: E402

EVAL_SEEDS = tuple(range(20, 26))


def _aps(build, config, seeds=EVAL_SEEDS, n=8):
    sleuth_aps, count_aps, z_aps = [], [], []
    for seed in seeds:
        stream, invs = build(seed)
        inj = inject(stream, n=n, seed=seed + 1, **config)
        sleuth_aps.append(average_precision(rank(inj.stream, invs), inj.truth))
        count_aps.append(average_precision(count_rank(inj.stream, invs), inj.truth))
        numeric = config.get("numeric_fields") or []
        if numeric:
            z_aps.append(average_precision(zscore_rank(inj.stream, numeric), inj.truth))
    return np.mean(sleuth_aps), np.mean(count_aps), (np.mean(z_aps) if z_aps else None)


def test_sleuth_beats_baselines_on_rally_streams():
    s, c, z = _aps(
        lambda seed: rally_stream(12, seed),
        {"numeric_fields": ["pa", "pb"], "flag_fields": ["winner", "server"],
         "swap_fields": ["winner"]},
    )
    assert s > 0.9
    assert s > c + 0.05
    assert z is not None and z < 0.2  # invariant-blind outliers are hopeless here


def test_sleuth_beats_baselines_on_ledgers():
    s, c, _ = _aps(
        lambda seed: ledger_stream(8, 40, seed),
        {"numeric_fields": ["balance", "amount"], "swap_fields": ["amount", "ts"]},
    )
    assert s > 0.85
    assert s > c + 0.05


def test_flag_all_has_high_recall_low_precision():
    stream, invs = rally_stream(12, seed=42)
    inj = inject(
        stream, n=8, seed=43,
        numeric_fields=["pa", "pb"], flag_fields=["winner", "server"],
    )
    flagged = flag_all(inj.stream, invs)
    recall = len(flagged & inj.truth) / len(inj.truth)
    precision = len(flagged & inj.truth) / len(flagged)
    assert recall > 0.9
    assert precision < 0.7  # the point: assertion tools over-flag


def test_random_rank_is_worse_than_sleuth():
    stream, invs = rally_stream(12, seed=7)
    inj = inject(stream, n=8, seed=8, flag_fields=["winner", "server"])
    ap_s = average_precision(rank(inj.stream, invs), inj.truth)
    ap_r = average_precision(random_rank(inj.stream, invs, seed=0), inj.truth)
    assert ap_s > ap_r
