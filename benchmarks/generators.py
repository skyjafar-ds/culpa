"""Clean stream generators (synthetic) + the real-data adapter."""

from __future__ import annotations

import csv
from pathlib import Path

import numpy as np

from culpa import EventStream, evaluate, scored_turns, turn_taking
from culpa.invariants import Invariant, monotone, running_total


def rally_stream(n_sets: int, seed: int) -> tuple[EventStream, list[Invariant]]:
    """Volleyball-like rally states: winner serves next, winner's score
    increments. Scores are the state *before* the rally, like real feeds."""
    rng = np.random.default_rng(seed)
    records = []
    for s in range(n_sets):
        pa = pb = 0
        server = int(rng.integers(2))  # team id serving; team 1's points are pa
        while max(pa, pb) < 25 or abs(pa - pb) < 2:
            server_holds = rng.random() < 0.40  # rally scoring: receiver favored
            winner = server if server_holds else 1 - server
            records.append(
                {"set": s, "pa": pa, "pb": pb, "server": server, "winner": winner}
            )
            pa, pb = pa + winner, pb + (1 - winner)
            server = winner
    stream = EventStream(records, group_by=("set",))
    invs = [scored_turns("pa", "pb", "winner"), turn_taking("server", "winner")]
    assert evaluate(stream, invs) == [], "generator must produce clean streams"
    return stream, invs


def ledger_stream(n_accounts: int, n_tx: int, seed: int) -> tuple[EventStream, list[Invariant]]:
    """Account ledgers: balance_after = prev balance + amount; time moves forward."""
    rng = np.random.default_rng(seed)
    records = []
    for a in range(n_accounts):
        balance = int(rng.integers(100, 1000))
        ts = int(rng.integers(0, 10_000))
        for _ in range(n_tx):
            amount = int(rng.integers(-200, 201))
            balance += amount
            ts += int(rng.integers(1, 500))
            records.append({"acct": a, "ts": ts, "amount": amount, "balance": balance})
    stream = EventStream(records, group_by=("acct",))
    invs = [running_total("balance", "amount"), monotone("ts")]
    assert evaluate(stream, invs) == [], "generator must produce clean streams"
    return stream, invs


def real_rally_stream(
    csv_path: str | Path, max_sets: int, seed: int
) -> tuple[EventStream, list[Invariant], dict]:
    """NCAA men's volleyball rally states (SixTwo's livewp_states.csv).

    Uses only sets that are already violation-free under the declared
    invariants, so injected corruption is the *only* corruption present
    and ground truth is exact. Reports how many real sets failed that
    screen — a data-quality statistic in its own right.
    """
    rows = []
    with open(csv_path) as f:
        for row in csv.DictReader(f):
            rows.append(
                {
                    "key": (row["contest_id"], row["set_no"]),
                    "pa": int(float(row["pts_h"])),
                    "pb": int(float(row["pts_a"])),
                    "server": int(row["srv_h"]),
                    "winner": int(row["winner_h"]),
                }
            )
    by_set: dict = {}
    for r in rows:
        by_set.setdefault(r["key"], []).append(r)

    invs = [scored_turns("pa", "pb", "winner"), turn_taking("server", "winner")]
    rng = np.random.default_rng(seed)
    keys = list(by_set)
    rng.shuffle(keys)
    clean_sets: list[list[dict]] = []
    screened = 0
    for key in keys:
        recs = [{"set": "|".join(key), **{k: v for k, v in r.items() if k != "key"}}
                for r in by_set[key]]
        if len(recs) < 10:
            continue
        screened += 1
        if not evaluate(EventStream(recs, group_by=("set",)), invs):
            clean_sets.append(recs)
            if len(clean_sets) == max_sets:
                break
    records = [r for recs in clean_sets for r in recs]
    stream = EventStream(records, group_by=("set",))
    info = {
        "sets_used": len(clean_sets),
        "sets_screened": screened,
        "clean_rate": len(clean_sets) / screened if screened else 0.0,
        "n_records": len(records),
    }
    return stream, invs, info
