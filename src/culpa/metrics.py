"""Localization metrics: how good is a ranking at finding the truth?"""

from __future__ import annotations

import numpy as np


def average_precision(ranking: list[int], truth: set[int]) -> float:
    """Mean of precision@k over the ranks where true culprits appear.

    Truth records missing from the ranking contribute zero (they were
    never found), so AP rewards both finding and front-loading.
    """
    if not truth:
        raise ValueError("empty truth set")
    hits = 0
    precisions = []
    for k, rec in enumerate(ranking, 1):
        if rec in truth:
            hits += 1
            precisions.append(hits / k)
    return float(sum(precisions) / len(truth))


def precision_recall_at(ranking: list[int], truth: set[int], k: int) -> tuple[float, float]:
    top = set(ranking[:k])
    tp = len(top & truth)
    return tp / k if k else 0.0, tp / len(truth)


def effort(ranking: list[int], truth: set[int], n_records: int) -> float:
    """Fraction of the stream you must inspect, following the ranking,
    to find every corruption. Truth never ranked = inspect everything."""
    found = 0
    for k, rec in enumerate(ranking, 1):
        if rec in truth:
            found += 1
            if found == len(truth):
                return k / n_records
    return 1.0


def flagged_set_f1(flagged: set[int], truth: set[int]) -> tuple[float, float, float]:
    """Precision/recall/F1 for unranked flag sets (assertion-tool style)."""
    tp = len(flagged & truth)
    precision = tp / len(flagged) if flagged else 0.0
    recall = tp / len(truth)
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return precision, recall, f1


def summarize(values: list[float]) -> str:
    arr = np.asarray(values)
    return f"{arr.mean():.3f} ± {arr.std(ddof=1) / np.sqrt(len(arr)):.3f}"
