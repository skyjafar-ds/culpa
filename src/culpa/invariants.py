"""Sequence invariants: the domain knowledge you declare about a stream.

An invariant checks a sliding window of records. Beyond ``check``, an
invariant may implement ``propose(window, free_pos)``: *if the record at
free_pos were the corrupt one, which single-record edits would fix this
window?* Three possible returns:

- a list of dicts, each a candidate repair story (field -> value) — e.g.
  a broken running total is fixable through the total OR through the
  delta, and both stories are proposed;
- ``FREE``  (any value for the free record satisfies this window),
- ``INFEASIBLE``  (no value for the free record alone can fix this window).

Proposals feed the counterfactual corroboration test in
:mod:`culpa.localize`: each story is *applied* and re-checked against
every window touching the record — including the ones that currently
pass. A true culprit has a story that fixes its violations without
breaking anything; an innocent neighbor's stories create collateral
damage. The single-record-edit framing is the classical Fellegi–Holt
error-localization idea turned sideways: across records in a sequence
instead of across fields in one record.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass


class _Sentinel:
    def __init__(self, name: str) -> None:
        self.name = name

    def __repr__(self) -> str:
        return self.name


FREE = _Sentinel("FREE")
INFEASIBLE = _Sentinel("INFEASIBLE")

Proposal = list[dict] | _Sentinel


class Invariant:
    """Base class. Subclass or use the factories below."""

    name: str = "invariant"
    window: int = 2

    def check(self, window: tuple[dict, ...]) -> bool:
        raise NotImplementedError

    def propose(self, window: tuple[dict, ...], free_pos: int) -> Proposal:
        return FREE  # default: no repair information


@dataclass
class RowRule(Invariant):
    """A per-record predicate, e.g. a value-range check."""

    rule: Callable[[dict], bool]
    name: str = "row_rule"
    window: int = 1

    def check(self, window: tuple[dict, ...]) -> bool:
        return bool(self.rule(window[0]))

    def propose(self, window: tuple[dict, ...], free_pos: int) -> Proposal:
        return FREE  # some value presumably satisfies the rule


@dataclass
class Chain(Invariant):
    """A pairwise invariant linking consecutive records.

    ``check(prev, cur)`` decides validity; ``solve_cur``/``solve_prev``
    (optional) return the field values forced on one record when the other
    is trusted — or INFEASIBLE when no single-record edit can help.
    """

    check_fn: Callable[[dict, dict], bool]
    name: str = "chain"
    solve_cur: Callable[[dict, dict], Proposal] | None = None
    solve_prev: Callable[[dict, dict], Proposal] | None = None
    window: int = 2

    def check(self, window: tuple[dict, ...]) -> bool:
        return bool(self.check_fn(window[0], window[1]))

    def propose(self, window: tuple[dict, ...], free_pos: int) -> Proposal:
        prev, cur = window
        if free_pos == 1 and self.solve_cur is not None:
            return self.solve_cur(prev, cur)
        if free_pos == 0 and self.solve_prev is not None:
            return self.solve_prev(prev, cur)
        return FREE


def running_total(total: str, delta: str, name: str | None = None) -> Chain:
    """cur[total] == prev[total] + cur[delta] (ledgers, counters, scores)."""

    def check(prev: dict, cur: dict) -> bool:
        return cur[total] == prev[total] + cur[delta]

    def solve_cur(prev: dict, cur: dict) -> Proposal:
        # Two single-field stories: cur's total is wrong, or cur's delta is.
        return [
            {total: prev[total] + cur[delta]},
            {delta: cur[total] - prev[total]},
        ]

    def solve_prev(prev: dict, cur: dict) -> Proposal:
        return [{total: cur[total] - cur[delta]}]

    inv = Chain(check_fn=check, solve_cur=solve_cur, solve_prev=solve_prev)
    inv.name = name or f"running_total({total})"
    return inv


def turn_taking(actor: str, winner: str, name: str | None = None) -> Chain:
    """cur[actor] == prev[winner] (rally scoring: the winner serves next)."""

    def check(prev: dict, cur: dict) -> bool:
        return cur[actor] == prev[winner]

    def solve_cur(prev: dict, cur: dict) -> Proposal:
        return [{actor: prev[winner]}]

    def solve_prev(prev: dict, cur: dict) -> Proposal:
        return [{winner: cur[actor]}]

    inv = Chain(check_fn=check, solve_cur=solve_cur, solve_prev=solve_prev)
    inv.name = name or f"turn_taking({actor}<-{winner})"
    return inv


def monotone(field_name: str, strict: bool = False, name: str | None = None) -> Chain:
    """cur[field] >= prev[field] (timestamps, cumulative counters)."""

    def check(prev: dict, cur: dict) -> bool:
        return cur[field_name] > prev[field_name] if strict else cur[field_name] >= prev[field_name]

    # A single out-of-order value can always be repaired on either side,
    # but the violation pins no unique value — so proposals stay FREE.
    inv = Chain(check_fn=check)
    inv.name = name or f"monotone({field_name})"
    return inv


def scored_turns(
    pts_a: str, pts_b: str, winner_is_a: str, name: str | None = None
) -> Chain:
    """Rally-score chain: exactly the winner's score increments by 1.

    ``winner_is_a`` is a 0/1 field on the *previous* record (who won that
    rally); the current record's scores must reflect it.
    """

    def check(prev: dict, cur: dict) -> bool:
        da, db = cur[pts_a] - prev[pts_a], cur[pts_b] - prev[pts_b]
        return (da, db) == ((1, 0) if prev[winner_is_a] else (0, 1))

    def solve_cur(prev: dict, cur: dict) -> Proposal:
        if prev[winner_is_a]:
            return [{pts_a: prev[pts_a] + 1, pts_b: prev[pts_b]}]
        return [{pts_a: prev[pts_a], pts_b: prev[pts_b] + 1}]

    def solve_prev(prev: dict, cur: dict) -> Proposal:
        stories: list[dict] = []
        da, db = cur[pts_a] - prev[pts_a], cur[pts_b] - prev[pts_b]
        # Trusting cur's scores, prev's winner flag must match the increments.
        if (da, db) == (1, 0):
            stories.append({winner_is_a: 1})
        if (da, db) == (0, 1):
            stories.append({winner_is_a: 0})
        # Or prev's scores are what moved (cur and prev's flag both trusted).
        stories.append(
            {pts_a: cur[pts_a] - (1 if prev[winner_is_a] else 0),
             pts_b: cur[pts_b] - (0 if prev[winner_is_a] else 1)}
        )
        return stories

    inv = Chain(check_fn=check, solve_cur=solve_cur, solve_prev=solve_prev)
    inv.name = name or "scored_turns"
    return inv
