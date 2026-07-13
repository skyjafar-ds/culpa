"""The culpa score on hand-crafted cases where the culprit is known."""

import pytest

from culpa import EventStream, localize, scored_turns, turn_taking
from culpa.localize import rank


def make_rally_stream(winners: list[int], first_server: int = 1) -> list[dict]:
    records = []
    pa = pb = 0
    server = first_server
    for w in winners:
        records.append({"pa": pa, "pb": pb, "server": server, "winner": w})
        pa, pb = pa + w, pb + (1 - w)
        server = w
    return records


INVS = [scored_turns("pa", "pb", "winner"), turn_taking("server", "winner")]
WINNERS = [1, 1, 0, 1, 0, 0, 1, 1, 1, 0, 0, 1]


def test_clean_stream_has_no_suspects():
    s = EventStream(make_rally_stream(WINNERS))
    assert localize(s, INVS) == []


@pytest.mark.parametrize("target", [2, 4, 7, 10])
def test_flipped_winner_is_top_suspect_with_correct_repair(target):
    records = make_rally_stream(WINNERS)
    original = records[target]["winner"]
    records[target]["winner"] = 1 - original
    top = localize(EventStream(records), INVS)[0]
    assert top.record == target
    assert top.repair_hint == {"winner": original}
    assert top.corroboration == 1.0


@pytest.mark.parametrize("target", [3, 6, 9])
def test_perturbed_score_is_top_suspect_with_correct_repair(target):
    records = make_rally_stream(WINNERS)
    true_pa = records[target]["pa"]
    records[target]["pa"] += 2
    top = localize(EventStream(records), INVS)[0]
    assert top.record == target
    assert top.repair_hint["pa"] == true_pa


def test_innocent_neighbor_is_ranked_below_culprit():
    records = make_rally_stream(WINNERS)
    records[5]["server"] = 1 - records[5]["server"]
    ranking = rank(EventStream(records), INVS)
    assert ranking[0] == 5
    assert 4 in ranking  # the innocent neighbor is implicated but ranked lower
    assert ranking.index(4) > 0


def test_two_separated_corruptions_are_both_found_first():
    records = make_rally_stream(WINNERS)
    records[2]["winner"] = 1 - records[2]["winner"]
    records[9]["pa"] += 1
    ranking = rank(EventStream(records), INVS)
    assert set(ranking[:2]) == {2, 9}


def test_full_ranking_includes_all_implicated_records():
    records = make_rally_stream(WINNERS)
    records[4]["pa"] += 1
    suspects = localize(EventStream(records), INVS)
    flagged = {r for s in suspects for r in [s.record]}
    # Neighbors 3 and 5 share violating windows with 4; all must be ranked.
    assert {3, 4, 5} <= flagged


def test_max_suspects_caps_output():
    records = make_rally_stream(WINNERS)
    records[2]["winner"] = 1 - records[2]["winner"]
    records[9]["pa"] += 1
    assert len(localize(EventStream(records), INVS, max_suspects=1)) == 1
