"""PFIN: Personal Financial Planning and Simulation Platform."""

from .models import FinancialPlan
from .simulator import SimulationResult, run_simulation

__all__ = ["FinancialPlan", "SimulationResult", "run_simulation"]
__version__ = "1.0.0"
