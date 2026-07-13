"""The culpa score: ranked culprit localization on the conflict hypergraph.

Two signals, both computed from the declared invariants:

1. **Coverage** (classical): records touching many violations, weighted by
   1/|scope| so being one of two suspects in a tight window counts more
   than being one of many. Greedy selection by coverage is the standard
   greedy minimal-hitting-set heuristic on the conflict hypergraph — in
   the database-repair literature, minimal repairs *are* minimal hitting
   sets of this hypergraph.

2. **Counterfactual corroboration** (the contribution): every violating
   window *proposes* repair stories for each record in its scope — the
   single-record edits that would satisfy it. Each story is then applied
   hypothetically and re-checked against **all** windows touching the
   record, including the ones that currently pass. A true culprit has a
   story that fixes its violations with no collateral damage (ratio 1.0);
   an innocent neighbor's stories break windows that were fine. This
   resolves the pair ambiguity that pure coverage cannot: a single broken
   window implicates two records equally, but only one of them has a
   clean counterfactual.

The final score multiplies coverage by a corroboration factor; greedy
selection discharges explained violations so multiple corruptions are
recovered in turn; ties prefer the more parsimonious repair (fewer fields
— Fellegi-Holt's minimal-change principle). The ranking is completed with
the never-selected flagged records ordered by their initial scores, so
downstream metrics see every implicated record.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

from .invariants import FREE, INFEASIBLE, Invariant
from .stream import EventStream
from .violations import Violation, evaluate

# The corroboration ratio scales coverage between FLOOR and 1: proposals
# are heuristic, so even a record with no clean counterfactual keeps a
# floor rather than vanishing.
CORROBORATION_FLOOR = 0.25
_NEUTRAL = 0.5  # ratio used when no window offers any repair story


@dataclass
class Suspect:
    record: int
    score: float
    n_violations: int
    explains: list[int]  # violation vids discharged when this suspect was accepted
    repair_hint: dict = field(default_factory=dict)
    corroboration: float = _NEUTRAL


def _touching_windows(
    stream: EventStream, invariants: list[Invariant], flagged: set[int]
) -> dict[int, list[tuple[Invariant, tuple[int, ...]]]]:
    """Every invariant window (passing or failing) that reads a flagged record."""
    out: dict[int, list[tuple[Invariant, tuple[int, ...]]]] = defaultdict(list)
    for inv in invariants:
        for scope in stream.windows(inv.window):
            for r in scope:
                if r in flagged:
                    out[r].append((inv, scope))
    return out


def _assess(
    stream: EventStream,
    record: int,
    violating: list[Violation],
    inv_by_name: dict[str, Invariant],
    touching: list[tuple[Invariant, tuple[int, ...]]],
) -> tuple[float, dict]:
    """Best counterfactual ratio over this record's repair stories."""
    stories: list[dict] = []
    for v in violating:
        window = tuple(stream[i] for i in v.scope)
        proposal = inv_by_name[v.invariant].propose(window, v.scope.index(record))
        if proposal is FREE or proposal is INFEASIBLE:
            continue
        for story in proposal:
            if story not in stories:
                stories.append(story)
    if not stories:
        return _NEUTRAL, {}
    best_ratio, best_story = -1.0, {}
    for story in stories:
        patched = {**stream[record], **story}
        ok = 0
        for inv, scope in touching:
            window = tuple(patched if i == record else stream[i] for i in scope)
            if inv.check(window):
                ok += 1
        ratio = ok / len(touching)
        if ratio > best_ratio or (ratio == best_ratio and len(story) < len(best_story)):
            best_ratio, best_story = ratio, story
    return best_ratio, best_story


def localize(
    stream: EventStream,
    invariants: list[Invariant],
    *,
    max_suspects: int | None = None,
) -> list[Suspect]:
    """Ranked culprits: greedy accept-best, discharge, repeat; then append
    the remaining implicated records by their initial scores."""
    violations = evaluate(stream, invariants)
    inv_by_name = {inv.name: inv for inv in invariants}
    flagged = {r for v in violations for r in v.scope}
    touching = _touching_windows(stream, invariants, flagged)
    active: dict[int, Violation] = {v.vid: v for v in violations}
    suspects: list[Suspect] = []
    initial_scores: dict[int, tuple] = {}
    cap = max_suspects if max_suspects is not None else len(stream)

    first_pass = True
    while active and len(suspects) < cap:
        touches: dict[int, list[Violation]] = defaultdict(list)
        for v in active.values():
            for r in v.scope:
                touches[r].append(v)
        best: Suspect | None = None
        best_key: tuple | None = None
        for r, vs in touches.items():
            coverage = sum(1.0 / len(v.scope) for v in vs)
            ratio, story = _assess(stream, r, vs, inv_by_name, touching[r])
            score = coverage * (
                CORROBORATION_FLOOR + (1 - CORROBORATION_FLOOR) * ratio
            )
            # Ties: Fellegi-Holt parsimony (fewer repaired fields), then
            # stream order for determinism.
            key = (score, -len(story) if story else -99, -r)
            if first_pass:
                initial_scores[r] = key
            if best_key is None or key > best_key:
                best_key = key
                best = Suspect(
                    record=r,
                    score=score,
                    n_violations=len(vs),
                    explains=[v.vid for v in vs],
                    repair_hint=story,
                    corroboration=ratio,
                )
        first_pass = False
        assert best is not None
        suspects.append(best)
        for vid in best.explains:
            active.pop(vid, None)
    # Complete the ranking: implicated records never selected, by initial score.
    chosen = {s.record for s in suspects}
    rest = sorted(
        (r for r in flagged if r not in chosen),
        key=lambda r: initial_scores.get(r, (0.0, -99, -r)),
        reverse=True,
    )
    for r in rest:
        if len(suspects) >= cap:
            break
        key = initial_scores.get(r, (0.0, -99, -r))
        suspects.append(
            Suspect(record=r, score=key[0], n_violations=0, explains=[])
        )
    return suspects


def rank(
    stream: EventStream,
    invariants: list[Invariant],
) -> list[int]:
    """Just the record ranking (best suspect first)."""
    return [s.record for s in localize(stream, invariants)]
