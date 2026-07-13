"""The culpa benchmark: methods x datasets x corruption seeds.

Usage:
    python benchmarks/run_benchmark.py                       # synthetic only
    python benchmarks/run_benchmark.py --real path/to.csv    # + real NCAA data

Writes benchmarks/RESULTS.md. Deterministic given the seed set.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from generators import ledger_stream, rally_stream, real_rally_stream  # noqa: E402

from culpa import average_precision, effort, flagged_set_f1, inject, rank  # noqa: E402
from culpa.baselines import count_rank, flag_all, random_rank, zscore_rank  # noqa: E402
from culpa.metrics import summarize  # noqa: E402

SEEDS = list(range(100, 110))  # evaluation seeds (dev tuning used 0-9)
N_CORRUPT = 12


def corruption_config(dataset: str) -> dict:
    if dataset == "ledger":
        return {"numeric_fields": ["balance", "amount"], "swap_fields": ["amount", "ts"]}
    return {
        "numeric_fields": ["pa", "pb"],
        "flag_fields": ["winner", "server"],
        "swap_fields": ["winner"],
    }


def run_dataset(name: str, build, config: dict) -> dict:
    """build(seed) -> (stream, invariants). Returns metric lists per method."""
    out: dict[str, dict[str, list[float]]] = {
        m: {"ap": [], "effort": []} for m in ("localize", "count_rank", "zscore", "random")
    }
    flagset = {"precision": [], "recall": [], "f1": []}
    numeric = config.get("numeric_fields", [])
    for seed in SEEDS:
        stream, invs = build(seed)
        inj = inject(stream, n=N_CORRUPT, seed=seed * 7 + 1, **config)
        rankings = {
            "localize": rank(inj.stream, invs),
            "count_rank": count_rank(inj.stream, invs),
            "zscore": zscore_rank(inj.stream, numeric) if numeric else [],
            "random": random_rank(inj.stream, invs, seed=seed),
        }
        for m, r in rankings.items():
            out[m]["ap"].append(average_precision(r, inj.truth))
            out[m]["effort"].append(effort(r, inj.truth, len(inj.stream)))
        p, rcl, f1 = flagged_set_f1(flag_all(inj.stream, invs), inj.truth)
        flagset["precision"].append(p)
        flagset["recall"].append(rcl)
        flagset["f1"].append(f1)
    return {"methods": out, "flag_all": flagset}


def render(results: dict[str, dict], real_info: dict | None) -> str:
    lines = [
        "# culpa benchmark results",
        "",
        f"{N_CORRUPT} corruptions per trial (perturb/flip/swap), {len(SEEDS)} seeded "
        "trials per dataset; corruptions well-separated. AP = average precision of "
        "the ranking against the true corrupted records; effort = fraction of the "
        "stream inspected (following the ranking) to find every corruption. "
        "mean ± s.e.",
        "",
    ]
    for name, res in results.items():
        lines += [f"## {name}", "", "| method | AP ↑ | effort ↓ |", "|---|---|---|"]
        for m, vals in res["methods"].items():
            if not vals["ap"]:
                continue
            label = "**culpa (ours)**" if m == "localize" else m
            lines.append(f"| {label} | {summarize(vals['ap'])} | {summarize(vals['effort'])} |")
        fa = res["flag_all"]
        lines += [
            "",
            f"`flag_all` (assertion-tool behavior, unranked): precision "
            f"{summarize(fa['precision'])}, recall {summarize(fa['recall'])}, "
            f"F1 {summarize(fa['f1'])}.",
            "",
        ]
    if real_info:
        lines += [
            "## Real-data screening note",
            "",
            f"Of {real_info['sets_screened']} real NCAA sets screened, "
            f"{100 * real_info['clean_rate']:.1f}% satisfied both invariants exactly; "
            f"benchmark ran on {real_info['sets_used']} clean sets "
            f"({real_info['n_records']:,} rally records) with corruption injected. "
            "The screen-failure rate is itself a measure of feed quality.",
            "",
        ]
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--real", help="path to livewp_states.csv (optional)")
    ap.add_argument("--real-sets", type=int, default=150)
    ap.add_argument("--out", default=str(Path(__file__).parent / "RESULTS.md"))
    args = ap.parse_args()

    results: dict[str, dict] = {}
    results["synthetic rally streams (30 sets/trial)"] = run_dataset(
        "rally", lambda s: rally_stream(30, s), corruption_config("rally")
    )
    results["synthetic ledgers (20 accounts x 60 tx)"] = run_dataset(
        "ledger", lambda s: ledger_stream(20, 60, s), corruption_config("ledger")
    )
    real_info = None
    if args.real:
        stream, invs, real_info = real_rally_stream(args.real, args.real_sets, seed=1)
        print(f"real data: {real_info}")
        results[f"REAL NCAA rally states ({real_info['n_records']:,} records)"] = run_dataset(
            "rally", lambda s: (stream, invs), corruption_config("rally")
        )
    text = render(results, real_info)
    Path(args.out).write_text(text)
    print(text)


if __name__ == "__main__":
    main()
