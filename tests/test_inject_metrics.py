"""Injector ground truth and metric arithmetic."""

import pytest

from culpa import (
    EventStream,
    average_precision,
    effort,
    evaluate,
    flagged_set_f1,
    inject,
    precision_recall_at,
    running_total,
)


def ledger(n=40):
    records = []
    bal = 100
    ts = 0
    for i in range(n):
        amt = (-1) ** i * (5 + i)
        bal += amt
        ts += 3
        records.append({"acct": 0, "ts": ts, "amount": amt, "balance": bal})
    return EventStream(records, group_by=("acct",))


def test_injection_is_seeded_and_grounded():
    a = inject(ledger(), n=4, seed=9, numeric_fields=["balance", "amount"])
    b = inject(ledger(), n=4, seed=9, numeric_fields=["balance", "amount"])
    assert a.truth == b.truth
    assert [c.detail for c in a.log] == [c.detail for c in b.log]
    # Every corruption is detectable by the invariant.
    vs = evaluate(a.stream, [running_total("balance", "amount")])
    flagged = {r for v in vs for r in v.scope}
    assert a.truth <= flagged
    # And a different seed corrupts different records.
    c = inject(ledger(), n=4, seed=10, numeric_fields=["balance", "amount"])
    assert c.truth != a.truth


def test_swap_marks_both_records():
    res = inject(ledger(), n=2, seed=3, swap_fields=["amount"])
    for c in res.log:
        if c.kind == "swap":
            assert c.record in res.truth and (c.record - 1) in res.truth


def test_injection_validation():
    with pytest.raises(ValueError):
        inject(ledger(), n=1, seed=0)  # no kinds enabled
    with pytest.raises(ValueError):
        inject(ledger(4), n=50, seed=0, numeric_fields=["balance"])


def test_average_precision():
    assert average_precision([1, 2, 3], {1}) == 1.0
    assert average_precision([9, 1], {1}) == pytest.approx(0.5)
    assert average_precision([9, 8], {1}) == 0.0
    # Perfect front-loading of two truths.
    assert average_precision([1, 2, 7], {1, 2}) == 1.0
    with pytest.raises(ValueError):
        average_precision([1], set())


def test_precision_recall_effort():
    ranking = [5, 1, 9, 2]
    truth = {1, 2}
    p, r = precision_recall_at(ranking, truth, 2)
    assert (p, r) == (0.5, 0.5)
    assert effort(ranking, truth, n_records=10) == pytest.approx(0.4)
    assert effort([5], truth, n_records=10) == 1.0  # never found -> full scan


def test_flagged_set_f1():
    p, r, f1 = flagged_set_f1({1, 2, 3, 4}, {1, 2})
    assert (p, r) == (0.5, 1.0)
    assert f1 == pytest.approx(2 * 0.5 / 1.5)
