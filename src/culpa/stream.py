"""An event stream: ordered records, optionally partitioned into groups.

Records are plain dicts. A stream may contain many independent sequences
(matches, accounts, sessions) interleaved or concatenated; ``group_by``
names the fields that identify a sequence, and invariants never reach
across group boundaries. Record identity is the index in the stream.
"""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field


@dataclass
class EventStream:
    records: list[dict]
    group_by: Sequence[str] = ()
    _groups: list[list[int]] = field(default_factory=list, repr=False)

    def __post_init__(self) -> None:
        self.records = list(self.records)
        if not self.records:
            raise ValueError("stream has no records")
        self._groups = self._compute_groups()

    def _compute_groups(self) -> list[list[int]]:
        if not self.group_by:
            return [list(range(len(self.records)))]
        groups: dict[tuple, list[int]] = {}
        for i, rec in enumerate(self.records):
            try:
                key = tuple(rec[k] for k in self.group_by)
            except KeyError as e:
                raise ValueError(f"record {i} is missing group_by field {e}") from None
            groups.setdefault(key, []).append(i)
        # Groups keep first-appearance order; records keep stream order.
        return list(groups.values())

    def __len__(self) -> int:
        return len(self.records)

    def __getitem__(self, i: int) -> dict:
        return self.records[i]

    def groups(self) -> Iterator[list[int]]:
        yield from self._groups

    def windows(self, width: int) -> Iterator[tuple[int, ...]]:
        """All contiguous index windows of `width` that stay inside one group."""
        for idx in self._groups:
            for j in range(len(idx) - width + 1):
                yield tuple(idx[j : j + width])
