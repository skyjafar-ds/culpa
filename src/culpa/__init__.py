"""culpa: declare sequence invariants; find WHICH rows broke them.

Assertion frameworks tell you *that* a data-quality check failed.
culpa tells you *which records* to blame: it builds the conflict
hypergraph of invariant violations and ranks culprits by coverage plus a
repair-consistency test. See README.md and docs/METHOD.md.
"""

from .inject import InjectionResult, inject
from .invariants import (
    FREE,
    INFEASIBLE,
    Chain,
    Invariant,
    RowRule,
    monotone,
    running_total,
    scored_turns,
    turn_taking,
)
from .localize import Suspect, localize, rank
from .metrics import average_precision, effort, flagged_set_f1, precision_recall_at
from .stream import EventStream
from .violations import Violation, evaluate

__version__ = "0.1.0"

__all__ = [
    "FREE",
    "INFEASIBLE",
    "Chain",
    "EventStream",
    "InjectionResult",
    "Invariant",
    "RowRule",
    "Suspect",
    "Violation",
    "__version__",
    "average_precision",
    "effort",
    "evaluate",
    "flagged_set_f1",
    "inject",
    "monotone",
    "precision_recall_at",
    "rank",
    "running_total",
    "scored_turns",
    "localize",
    "turn_taking",
]
