"""Evaluate invariants over a stream, producing the conflict hypergraph."""

from __future__ import annotations

from dataclasses import dataclass

from .invariants import Invariant
from .stream import EventStream


@dataclass(frozen=True)
class Violation:
    vid: int
    invariant: str
    scope: tuple[int, ...]  # record indices this check read


def evaluate(stream: EventStream, invariants: list[Invariant]) -> list[Violation]:
    """Every failed invariant window, in stream order."""
    out: list[Violation] = []
    vid = 0
    for inv in invariants:
        for scope in stream.windows(inv.window):
            window = tuple(stream[i] for i in scope)
            if not inv.check(window):
                out.append(Violation(vid=vid, invariant=inv.name, scope=scope))
                vid += 1
    return out
