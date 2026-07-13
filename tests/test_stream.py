"""EventStream grouping and windowing."""

import pytest

from culpa import EventStream


def test_windows_respect_group_boundaries():
    records = [{"g": 0, "x": i} for i in range(3)] + [{"g": 1, "x": i} for i in range(2)]
    s = EventStream(records, group_by=("g",))
    assert list(s.windows(2)) == [(0, 1), (1, 2), (3, 4)]
    assert list(s.windows(1)) == [(0,), (1,), (2,), (3,), (4,)]


def test_no_group_by_is_one_sequence():
    s = EventStream([{"x": i} for i in range(4)])
    assert list(s.windows(2)) == [(0, 1), (1, 2), (2, 3)]


def test_windows_wider_than_group_yield_nothing():
    s = EventStream([{"g": 0}, {"g": 1}], group_by=("g",))
    assert list(s.windows(2)) == []


def test_validation():
    with pytest.raises(ValueError):
        EventStream([])
    with pytest.raises(ValueError):
        EventStream([{"x": 1}], group_by=("missing",))
