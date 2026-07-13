"""Seeded corruption injection: ground truth for localization benchmarks.

Take a clean stream, corrupt a known set of records, and you can measure
exactly how well any method finds them. Corruption kinds mirror what real
feeds do:

- ``perturb``: a numeric field bumped by a small +/- integer (off-by-one
  scores, fat-fingered totals);
- ``flip``: a 0/1 flag inverted (wrong winner, wrong server);
- ``swap``: one field's values exchanged with the previous row (ordering
  glitches). A swap corrupts *two* records, and both enter the truth set.

Row insertion/deletion corruptions are real too but make ground truth
ambiguous (identical duplicates are interchangeable; a dropped row isn't
in the stream to point at). They are deliberately out of scope for v1 and
discussed in docs/METHOD.md.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .stream import EventStream


@dataclass(frozen=True)
class Corruption:
    record: int
    kind: str
    detail: str


@dataclass
class InjectionResult:
    stream: EventStream
    truth: set[int]  # every record whose stored values differ from clean
    log: list[Corruption]


def _eligible(stream: EventStream) -> list[int]:
    """Targets must not open a group (swap needs a predecessor) and groups
    must be long enough that chain invariants can see the damage."""
    out = []
    for idx in stream.groups():
        if len(idx) >= 3:
            out.extend(idx[1:])
    return out


def inject(
    stream: EventStream,
    *,
    n: int,
    seed: int,
    numeric_fields: list[str] | None = None,
    flag_fields: list[str] | None = None,
    swap_fields: list[str] | None = None,
) -> InjectionResult:
    """Corrupt `n` well-separated records of a clean stream, reproducibly."""
    rng = np.random.default_rng(seed)
    kinds: list[str] = []
    if numeric_fields:
        kinds.append("perturb")
    if flag_fields:
        kinds.append("flip")
    if swap_fields:
        kinds.append("swap")
    if not kinds:
        raise ValueError("no corruption kinds enabled")

    eligible = _eligible(stream)
    if n > len(eligible):
        raise ValueError(f"cannot corrupt {n} of {len(eligible)} eligible records")
    # Targets stay >3 apart so each corruption's evidence is separable;
    # overlapping corruption is a harder setting, left to future work.
    targets: list[int] = []
    pool = list(eligible)
    while len(targets) < n and pool:
        t = int(pool[int(rng.integers(len(pool)))])
        targets.append(t)
        pool = [p for p in pool if abs(p - t) > 3]
    if len(targets) < n:
        raise ValueError("could not place that many well-separated corruptions")

    records = [dict(r) for r in stream.records]
    truth: set[int] = set()
    log: list[Corruption] = []
    for t in sorted(targets):
        kind = kinds[int(rng.integers(len(kinds)))]
        if kind == "perturb":
            assert numeric_fields is not None
            f = numeric_fields[int(rng.integers(len(numeric_fields)))]
            bump = int(rng.integers(1, 4)) * (1 if rng.random() < 0.5 else -1)
            records[t][f] = records[t][f] + bump
            truth.add(t)
            log.append(Corruption(t, "perturb", f"{f} += {bump}"))
        elif kind == "flip":
            assert flag_fields is not None
            f = flag_fields[int(rng.integers(len(flag_fields)))]
            records[t][f] = 1 - records[t][f]
            truth.add(t)
            log.append(Corruption(t, "flip", f))
        else:
            assert swap_fields is not None
            f = swap_fields[int(rng.integers(len(swap_fields)))]
            if records[t][f] == records[t - 1][f]:
                # A no-op swap corrupts nothing; degrade to a perturb/flip
                # on the same field to keep n corruptions real.
                if isinstance(records[t][f], int) and records[t][f] in (0, 1):
                    records[t][f] = 1 - records[t][f]
                else:
                    records[t][f] = records[t][f] + 1
                truth.add(t)
                log.append(Corruption(t, "flip", f"{f} (degenerate swap)"))
            else:
                records[t][f], records[t - 1][f] = records[t - 1][f], records[t][f]
                truth.update((t - 1, t))
                log.append(Corruption(t, "swap", f"{f} with row {t - 1}"))

    return InjectionResult(
        stream=EventStream(records, group_by=stream.group_by),
        truth=truth,
        log=log,
    )
