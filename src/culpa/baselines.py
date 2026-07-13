"""Reference methods the culpa score must beat — and what each represents.

- ``flag_all``: what assertion frameworks (Great Expectations-style) give
  you: the set of records touched by any failed check, unranked.
- ``count_rank``: the obvious upgrade — rank records by how many
  violations they appear in. Coverage without scope weighting or repair
  reasoning.
- ``zscore_rank``: invariant-blind statistical outlier detection over the
  numeric fields. Represents "just run anomaly detection on it".
- ``random_rank``: seeded shuffle of the flagged records; the floor.
"""

from __future__ import annotations

from collections import defaultdict

import numpy as np

from .invariants import Invariant
from .stream import EventStream
from .violations import evaluate


def flag_all(stream: EventStream, invariants: list[Invariant]) -> set[int]:
    flagged: set[int] = set()
    for v in evaluate(stream, invariants):
        flagged.update(v.scope)
    return flagged


def count_rank(stream: EventStream, invariants: list[Invariant]) -> list[int]:
    counts: dict[int, int] = defaultdict(int)
    for v in evaluate(stream, invariants):
        for r in v.scope:
            counts[r] += 1
    return sorted(counts, key=lambda r: (-counts[r], r))


def zscore_rank(stream: EventStream, numeric_fields: list[str]) -> list[int]:
    """Rank every record by its max |z| across the numeric fields."""
    n = len(stream)
    scores = np.zeros(n)
    for f in numeric_fields:
        col = np.array([float(stream[i][f]) for i in range(n)])
        sd = col.std()
        if sd > 0:
            scores = np.maximum(scores, np.abs(col - col.mean()) / sd)
    return list(np.argsort(-scores, kind="stable"))


def random_rank(stream: EventStream, invariants: list[Invariant], seed: int = 0) -> list[int]:
    flagged = sorted(flag_all(stream, invariants))
    rng = np.random.default_rng(seed)
    rng.shuffle(flagged)
    return flagged
