"""Optimization Layer for three-layer backtesting architecture.

This module provides optimization algorithms for finding optimal trading policies:
- Grid search over parameter space
- Random search
- Constraint-based filtering
- Scoring functions
- Parameter Island Gates Workflow (discovery, clustering, champion selection)
"""

from simulator.optimization.discovery import DiscoveryPhase, ParameterSampler, WalkForwardValidator
from simulator.optimization.gates import FeasibilityGate, GateChecker
from simulator.optimization.grid_search import GridSearchOptimizer
from simulator.optimization.robust_scoring import RobustScorer
from simulator.optimization.scoring import HardContractScorer

__all__ = [
    "GridSearchOptimizer",
    "HardContractScorer",
    "DiscoveryPhase",
    "ParameterSampler",
    "WalkForwardValidator",
    "GateChecker",
    "FeasibilityGate",
    "RobustScorer",
]

