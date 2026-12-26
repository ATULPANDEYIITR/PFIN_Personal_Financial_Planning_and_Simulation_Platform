"""JSON command-line interface for PFIN's advanced planning calculators."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any, Sequence

from .planning import calculate_emergency_fund, compare_debt_payoff, required_monthly_contribution, simulate_retirement_drawdown


def calculate_advanced_plan(raw: Mapping[str, Any]) -> dict[str, Any]:
    if not isinstance(raw, Mapping):
        raise ValueError("Advanced plan must be a JSON object")
    allowed = {"goal", "emergency_fund", "debts", "extra_monthly_payment", "months_limit", "retirement"}
    unknown = set(raw) - allowed
    if unknown:
        raise ValueError("Unknown advanced plan field(s): " + ", ".join(sorted(map(str, unknown))))
    if not any(key in raw for key in ("goal", "emergency_fund", "debts", "retirement")):
        raise ValueError("Provide at least one of goal, emergency_fund, debts or retirement")
    if ("extra_monthly_payment" in raw or "months_limit" in raw) and "debts" not in raw:
        raise ValueError("extra_monthly_payment and months_limit require a debts list")

    result: dict[str, Any] = {}
    if "goal" in raw:
        if not isinstance(raw["goal"], Mapping):
            raise ValueError("goal must be a JSON object")
        try:
            result["goal"] = required_monthly_contribution(**raw["goal"])
        except TypeError as exc:
            raise ValueError(f"Invalid goal fields: {exc}") from exc
    if "emergency_fund" in raw:
        if not isinstance(raw["emergency_fund"], Mapping):
            raise ValueError("emergency_fund must be a JSON object")
        try:
            result["emergency_fund"] = calculate_emergency_fund(**raw["emergency_fund"])
        except TypeError as exc:
            raise ValueError(f"Invalid emergency_fund fields: {exc}") from exc
    if "debts" in raw:
        try:
            result["debt_payoff"] = compare_debt_payoff(
                raw["debts"],
                extra_monthly_payment=raw.get("extra_monthly_payment", 0.0),
                months_limit=raw.get("months_limit", 600),
            )
        except TypeError as exc:
            raise ValueError(f"Invalid debt planning fields: {exc}") from exc
    if "retirement" in raw:
        if not isinstance(raw["retirement"], Mapping):
            raise ValueError("retirement must be a JSON object")
        try:
            result["retirement"] = simulate_retirement_drawdown(**raw["retirement"])
        except TypeError as exc:
            raise ValueError(f"Invalid retirement fields: {exc}") from exc
    return result


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pfin-planning",
        description="Run goal, emergency-reserve, debt-payoff and retirement drawdown calculators from JSON.",
    )
    parser.add_argument("--input", default="examples/advanced_plan.json", help="Advanced plan JSON file")
    parser.add_argument("--output", help="Optional output JSON file; stdout is used when omitted")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        with Path(args.input).open("r", encoding="utf-8") as file:
            raw = json.load(file)
        result = calculate_advanced_plan(raw)
        output = json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n"
        if args.output:
            Path(args.output).write_text(output, encoding="utf-8")
        else:
            sys.stdout.write(output)
        return 0
    except FileNotFoundError:
        print(f"pfin-planning: error: input file not found: {args.input}", file=sys.stderr)
        return 2
    except json.JSONDecodeError as exc:
        print(f"pfin-planning: error: invalid JSON: {exc.msg}", file=sys.stderr)
        return 2
    except (OSError, ValueError, TypeError, OverflowError) as exc:
        print(f"pfin-planning: error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
