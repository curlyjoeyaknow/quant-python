"""Optimization Layer for three-layer backtesting architecture.

This module provides optimization algorithms for finding optimal trading policies:
- Grid search over parameter space
- Random search
- Constraint-based filtering
- Scoring functions
- Parameter Island Gates Workflow (discovery, clustering, champion selection)
"""

from simulator.optimization.champion_selection import ChampionSelectionPhase, ChampionSelector
from simulator.optimization.clustering import ClusteringPhase, ParameterClusterer
from simulator.optimization.discovery import DiscoveryPhase, ParameterSampler, WalkForwardValidator
from simulator.optimization.final_selection import FinalSelectionPhase, MaximinSelector
from simulator.optimization.gates import FeasibilityGate, GateChecker
from simulator.optimization.grid_search import GridSearchOptimizer
from simulator.optimization.robust_scoring import RobustScorer
from simulator.optimization.scoring import HardContractScorer
from simulator.optimization.stress_validation import StressValidationPhase, StressValidator
from simulator.optimization.workflow import ParameterIslandGatesWorkflow

__all__ = [
    # Legacy optimization
    "GridSearchOptimizer",
    "HardContractScorer",
    # Discovery phase
    "DiscoveryPhase",
    "ParameterSampler",
    "WalkForwardValidator",
    "GateChecker",
    "FeasibilityGate",
    "RobustScorer",
    # Clustering phase
    "ClusteringPhase",
    "ParameterClusterer",
    # Champion selection phase
    "ChampionSelectionPhase",
    "ChampionSelector",
    # Stress validation phase
    "StressValidationPhase",
    "StressValidator",
    # Final selection phase
    "FinalSelectionPhase",
    "MaximinSelector",
    # Complete workflow
    "ParameterIslandGatesWorkflow",
]

