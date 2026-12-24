"""Command-line interface for PFIN."""

from __future__ import annotations

import argparse
import json
import sys
from typing import Sequence

from .models import FinancialPlan
from .simulator import run_simulation


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pfin",
        description="Run a reproducible personal savings simulation from a JSON plan.",
    )
    parser.add_argument("--plan", default="examples/sample_plan.json", help="Path to a plan JSON file")
    parser.add_argument("--format", choices=("text", "json"), default="text", help="Output format")
    parser.add_argument("--output", help="Optional output file; stdout is used when omitted")
    return parser


def format_text(result: dict) -> str:
    probability = result["goal_probability"] * 100.0
    savings_rate = result["savings_rate"]
    savings_text = "not available" if savings_rate is None else f"{savings_rate * 100:.1f}%"
    lines = [
        "PFIN | PERSONAL FINANCIAL SIMULATION",
        "=" * 42,
        f"Goal success probability : {probability:.1f}%",
        f"Final median balance     : {result['final_median']:,.2f}",
        f"10th-90th percentile     : {result['final_percentile_10']:,.2f} - {result['final_percentile_90']:,.2f}",
        f"Inflation-adjusted median: {result['inflation_adjusted_median']:,.2f}",
        f"Total contributions      : {result['total_contributions']:,.2f}",
        f"Monthly cash-flow surplus: {savings_text}",
        "",
        "Annual path range (10th / median / 90th percentile)",
        "Year       10th percentile       Median       90th percentile",
    ]
    for row in result["projections"]:
        lines.append(
            f"{row['year']:>4} {row['percentile_10']:>20,.2f}"
            f" {row['median']:>14,.2f} {row['percentile_90']:>19,.2f}"
        )
    lines.extend(["", "Educational simulation only. Not a forecast or financial advice."])
    return "\n".join(lines) + "\n"


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        plan = FinancialPlan.from_json_file(args.plan)
        result = run_simulation(plan).to_dict()
        output = json.dumps(result, indent=2, sort_keys=True) + "\n" if args.format == "json" else format_text(result)
        if args.output:
            with open(args.output, "w", encoding="utf-8", newline="\n") as file:
                file.write(output)
        else:
            sys.stdout.write(output)
        return 0
    except (OSError, ValueError) as exc:
        print(f"pfin: error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
