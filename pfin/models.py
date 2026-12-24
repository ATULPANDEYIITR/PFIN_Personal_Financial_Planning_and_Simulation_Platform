"""Validated input models for PFIN."""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Any, ClassVar, Mapping


@dataclass(frozen=True, slots=True)
class FinancialPlan:
    """User-supplied assumptions for a long-term savings simulation.

    All monetary values use the same currency unit. Rates are decimals, not
    percentages (for example, 0.06 means 6%).
    """

    monthly_income: float = 100_000.0
    monthly_expenses: float = 65_000.0
    initial_balance: float = 500_000.0
    monthly_contribution: float = 20_000.0
    target_amount: float = 5_000_000.0
    years: int = 15
    annual_return: float = 0.07
    annual_volatility: float = 0.12
    annual_inflation: float = 0.04
    annual_fee: float = 0.005
    simulations: int = 2_000
    seed: int = 42

    MAX_MONEY: ClassVar[float] = 1.0e15

    @classmethod
    def from_mapping(cls, raw: Mapping[str, Any]) -> "FinancialPlan":
        if not isinstance(raw, Mapping):
            raise ValueError("Plan must be a JSON object")
        allowed = set(cls.__dataclass_fields__) - {"MAX_MONEY"}
        unknown = set(raw) - allowed
        if unknown:
            raise ValueError("Unknown plan field(s): " + ", ".join(sorted(map(str, unknown))))
        try:
            plan = cls(**raw)
        except TypeError as exc:
            raise ValueError(f"Invalid plan fields: {exc}") from exc
        plan.validate()
        return plan

    @classmethod
    def from_json_file(cls, path: str) -> "FinancialPlan":
        import json

        try:
            with open(path, "r", encoding="utf-8") as file:
                raw = json.load(file)
        except FileNotFoundError as exc:
            raise ValueError(f"Plan file not found: {path}") from exc
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSON in {path}: {exc.msg}") from exc
        return cls.from_mapping(raw)

    def validate(self) -> None:
        money_fields = (
            "monthly_income", "monthly_expenses", "initial_balance",
            "monthly_contribution", "target_amount",
        )
        for name in money_fields:
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise ValueError(f"{name} must be a finite number")
            if value < 0 or value > self.MAX_MONEY:
                raise ValueError(f"{name} must be between 0 and {self.MAX_MONEY:g}")

        rate_bounds = {
            "annual_return": (-0.95, 1.0, False),
            "annual_volatility": (0.0, 1.0, True),
            "annual_inflation": (0.0, 0.5, True),
            "annual_fee": (0.0, 0.1, True),
        }
        for name, (minimum, maximum, inclusive_minimum) in rate_bounds.items():
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise ValueError(f"{name} must be a finite number")
            valid_minimum = value >= minimum if inclusive_minimum else value > minimum
            if not valid_minimum or value > maximum:
                bracket = "inclusive" if inclusive_minimum else "exclusive"
                raise ValueError(f"{name} must be {bracket} in [{minimum}, {maximum}]")

        if isinstance(self.years, bool) or not isinstance(self.years, int) or not 1 <= self.years <= 60:
            raise ValueError("years must be an integer between 1 and 60")
        if isinstance(self.simulations, bool) or not isinstance(self.simulations, int) or not 100 <= self.simulations <= 50_000:
            raise ValueError("simulations must be an integer between 100 and 50000")
        if isinstance(self.seed, bool) or not isinstance(self.seed, int) or not 0 <= self.seed <= 2**32 - 1:
            raise ValueError("seed must be an integer between 0 and 4294967295")
