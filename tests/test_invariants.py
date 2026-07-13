"""Invariant checks and their repair-story proposals."""

from culpa import (
    EventStream,
    RowRule,
    evaluate,
    monotone,
    running_total,
    scored_turns,
    turn_taking,
)
from culpa.invariants import FREE


def test_running_total():
    inv = running_total("bal", "amt")
    ok = ({"bal": 10, "amt": 5}, {"bal": 13, "amt": 3})
    bad = ({"bal": 10, "amt": 5}, {"bal": 14, "amt": 3})
    assert inv.check(ok)
    assert not inv.check(bad)
    # Repair stories: fix cur's total OR cur's delta; fix prev's total.
    assert inv.propose(bad, 1) == [{"bal": 13}, {"amt": 4}]
    assert inv.propose(bad, 0) == [{"bal": 11}]


def test_turn_taking():
    inv = turn_taking("srv", "win")
    bad = ({"srv": 0, "win": 1}, {"srv": 0, "win": 0})
    assert not inv.check(bad)
    assert inv.propose(bad, 1) == [{"srv": 1}]
    assert inv.propose(bad, 0) == [{"win": 0}]


def test_scored_turns():
    inv = scored_turns("pa", "pb", "wa")
    ok = ({"pa": 3, "pb": 2, "wa": 1}, {"pa": 4, "pb": 2, "wa": 0})
    assert inv.check(ok)
    bad = ({"pa": 3, "pb": 2, "wa": 0}, {"pa": 4, "pb": 2, "wa": 0})
    assert not inv.check(bad)
    # Trusting cur's scores, prev's winner flag should have been 1; or
    # prev's scores were wrong.
    assert {"wa": 1} in inv.propose(bad, 0)
    assert inv.propose(bad, 1) == [{"pa": 3, "pb": 3}]


def test_monotone_and_rowrule():
    mono = monotone("ts")
    assert mono.check(({"ts": 1}, {"ts": 1}))
    assert not monotone("ts", strict=True).check(({"ts": 1}, {"ts": 1}))
    assert mono.propose(({"ts": 2}, {"ts": 1}), 0) is FREE
    rule = RowRule(rule=lambda r: 0 <= r["p"] <= 25, name="range")
    stream = EventStream([{"p": 5}, {"p": 40}])
    vs = evaluate(stream, [rule])
    assert len(vs) == 1 and vs[0].scope == (1,)


def test_evaluate_clean_and_dirty():
    records = [
        {"bal": 10, "amt": 10, "ts": 1},
        {"bal": 15, "amt": 5, "ts": 2},
        {"bal": 12, "amt": -3, "ts": 3},
    ]
    invs = [running_total("bal", "amt"), monotone("ts")]
    assert evaluate(EventStream(records), invs) == []
    records[1]["bal"] = 16
    vs = evaluate(EventStream(records), invs)
    assert [v.scope for v in vs] == [(0, 1), (1, 2)]
