"""Parameter Island Gates Workflow orchestrator.

This module orchestrates the complete 5-phase optimization workflow:
1. Discovery: Random search with walk-forward validation
2. Clustering: Form parameter islands using K-means
3. Champion Selection: Select best candidate from each island
4. Stress Validation: Test champions across stress lanes
5. Final Selection: Identify maximin winner
"""

import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd

from contracts.schemas import IslandChampion, OptimizationRun, ParameterIsland, TrialResult
from dal.trials_repository import TrialsRepository
from simulator.optimization.champion_selection import ChampionSelectionPhase
from simulator.optimization.clustering import ClusteringPhase
from simulator.optimization.discovery import DiscoveryPhase
from simulator.optimization.final_selection import FinalSelectionPhase
from simulator.optimization.stress_validation import StressValidationPhase

logger = logging.getLogger(__name__)


class ParameterIslandGatesWorkflow:
    """Complete Parameter Island Gates Workflow orchestrator.

    Coordinates all 5 phases of the optimization workflow:
    - Discovery → Clustering → Champion Selection → Stress Validation → Final Selection
    """

    def __init__(
        self,
        param_space: Dict[str, tuple[float, float]],
        backtest_fn: callable,
        n_trials: int = 200,
        n_clusters: int = 3,
        n_folds: int = 5,
        stress_lanes_preset: str = "full",
        seed: Optional[int] = None,
        repository: Optional[TrialsRepository] = None,
    ):
        """Initialize workflow.

        Args:
            param_space: Parameter space definition
            backtest_fn: Function that runs backtest: (params, alerts_df, stress_config) -> results_dict
            n_trials: Number of random trials in discovery phase
            n_clusters: Number of parameter islands to form
            n_folds: Number of walk-forward validation folds
            stress_lanes_preset: Stress lanes preset ("minimal", "standard", "full")
            seed: Random seed for reproducibility
            repository: Optional trials repository for persistence
        """
        self.param_space = param_space
        self.backtest_fn = backtest_fn
        self.n_trials = n_trials
        self.n_clusters = n_clusters
        self.n_folds = n_folds
        self.stress_lanes_preset = stress_lanes_preset
        self.seed = seed
        self.repository = repository or TrialsRepository()

        # Phase orchestrators
        self.discovery = DiscoveryPhase(
            param_space=param_space,
            backtest_fn=backtest_fn,
            n_trials=n_trials,
            n_folds=n_folds,
            seed=seed,
            repository=self.repository,
        )

        self.clustering = ClusteringPhase(
            n_clusters=n_clusters,
            random_state=seed,
            repository=self.repository,
        )

        self.champion_selection = ChampionSelectionPhase(
            prefer_gate_passers=True,
            repository=self.repository,
        )

        self.stress_validation = StressValidationPhase(
            backtest_fn=backtest_fn,
            stress_lanes_preset=stress_lanes_preset,
            repository=self.repository,
        )

        self.final_selection = FinalSelectionPhase(
            metric="total_return",
        )

        # Results storage
        self.run_id: Optional[str] = None
        self.trials: List[TrialResult] = []
        self.islands: List[ParameterIsland] = []
        self.champions: List[IslandChampion] = []
        self.winner: Optional[IslandChampion] = None

    def run(
        self,
        alerts_df: pd.DataFrame,
        run_id: Optional[str] = None,
        progress_callback: Optional[callable] = None,
    ) -> Dict[str, Any]:
        """Run complete Parameter Island Gates Workflow.

        Args:
            alerts_df: DataFrame with alerts for backtesting
            run_id: Optional optimization run ID (generated if None)

        Returns:
            Dictionary with workflow results:
            - run_id: Optimization run ID
            - trials: List of TrialResult objects
            - islands: List of ParameterIsland objects
            - champions: List of IslandChampion objects
            - winner: Winning IslandChampion
            - summary: Summary statistics
        """
        import uuid

        self.run_id = run_id or str(uuid.uuid4())
        start_time = datetime.now(timezone.utc)

        logger.info(
            f"Starting Parameter Island Gates Workflow: run_id={self.run_id}, "
            f"n_trials={self.n_trials}, n_clusters={self.n_clusters}"
        )

        # Ensure repository is connected
        if not self.repository.is_connected:
            self.repository.connect()

        # Save optimization run
        try:
            self.repository.store_optimization_run(
                run_id=self.run_id,
                mode="island-gates",
                config={
                    "param_space": self.param_space,
                    "n_trials": self.n_trials,
                    "n_clusters": self.n_clusters,
                    "n_folds": self.n_folds,
                    "stress_lanes_preset": self.stress_lanes_preset,
                    "seed": self.seed,
                },
                n_trials=self.n_trials,
                n_clusters=self.n_clusters,
                stress_lanes_preset=self.stress_lanes_preset,
            )
        except Exception as e:
            logger.warning(f"Failed to save optimization run: {e}")

        try:
            # Phase 1: Discovery
            logger.info("=" * 60)
            logger.info("PHASE 1: DISCOVERY")
            logger.info("=" * 60)
            self.trials = self.discovery.run(alerts_df, run_id=self.run_id, progress_callback=progress_callback)
            passing_trials = [t for t in self.trials if t.passes_gates]
            logger.info(
                f"Discovery complete: {len(self.trials)} trials, "
                f"{len(passing_trials)} pass gates ({len(passing_trials)/len(self.trials)*100:.1f}%)"
            )

            # Update run status
            try:
                self.repository.update_optimization_run_status(
                    run_id=self.run_id,
                    status="clustering",
                    current_phase="clustering",
                )
            except Exception as e:
                logger.warning(f"Failed to update run status: {e}")

            # Phase 2: Clustering
            logger.info("=" * 60)
            logger.info("PHASE 2: CLUSTERING")
            logger.info("=" * 60)
            # Use only passing trials for clustering (or all if none pass)
            trials_to_cluster = passing_trials if passing_trials else self.trials
            self.islands = self.clustering.run(trials_to_cluster, run_id=self.run_id)
            logger.info(f"Clustering complete: {len(self.islands)} islands formed")

            # Update run status
            try:
                self.repository.update_optimization_run_status(
                    run_id=self.run_id,
                    status="champion_selection",
                    current_phase="champion_selection",
                )
            except Exception as e:
                logger.warning(f"Failed to update run status: {e}")

            # Phase 3: Champion Selection
            logger.info("=" * 60)
            logger.info("PHASE 3: CHAMPION SELECTION")
            logger.info("=" * 60)
            self.champions = self.champion_selection.run(
                self.islands,
                self.trials,
                run_id=self.run_id,
            )
            logger.info(f"Champion selection complete: {len(self.champions)} champions selected")

            # Update run status
            try:
                self.repository.update_optimization_run_status(
                    run_id=self.run_id,
                    status="stress_validation",
                    current_phase="stress_validation",
                )
            except Exception as e:
                logger.warning(f"Failed to update run status: {e}")

            # Phase 4: Stress Validation
            logger.info("=" * 60)
            logger.info("PHASE 4: STRESS VALIDATION")
            logger.info("=" * 60)
            validation_results = self.stress_validation.run(
                self.champions,
                alerts_df,
                run_id=self.run_id,
            )
            logger.info(
                f"Stress validation complete: {len(validation_results)} champions validated"
            )

            # Update run status
            try:
                self.repository.update_optimization_run_status(
                    run_id=self.run_id,
                    status="final_selection",
                    current_phase="final_selection",
                )
            except Exception as e:
                logger.warning(f"Failed to update run status: {e}")

            # Phase 5: Final Selection
            logger.info("=" * 60)
            logger.info("PHASE 5: FINAL SELECTION")
            logger.info("=" * 60)
            self.winner = self.final_selection.run(
                self.champions,
                validation_results,
                run_id=self.run_id,
            )

            # Update run status
            try:
                self.repository.update_optimization_run_status(
                    run_id=self.run_id,
                    status="complete",
                    current_phase="complete",
                )
            except Exception as e:
                logger.warning(f"Failed to update run status: {e}")

            # Compute summary
            end_time = datetime.now(timezone.utc)
            duration = (end_time - start_time).total_seconds()

            summary = {
                "run_id": self.run_id,
                "duration_seconds": duration,
                "n_trials": len(self.trials),
                "n_passing_gates": len(passing_trials),
                "pass_rate": len(passing_trials) / len(self.trials) if self.trials else 0.0,
                "n_islands": len(self.islands),
                "n_champions": len(self.champions),
                "winner": {
                    "champion_id": self.winner.champion_id,
                    "island_id": self.winner.island_id,
                    "params": self.winner.params,
                    "discovery_score": self.winner.discovery_score,
                    "passes_gates": self.winner.passes_gates,
                } if self.winner else None,
                "rankings": self.final_selection.get_rankings(),
            }

            logger.info("=" * 60)
            logger.info("WORKFLOW COMPLETE")
            logger.info("=" * 60)
            logger.info(f"Duration: {duration:.1f}s")
            logger.info(f"Trials: {len(self.trials)} ({len(passing_trials)} pass gates)")
            logger.info(f"Islands: {len(self.islands)}")
            logger.info(f"Champions: {len(self.champions)}")
            if self.winner:
                logger.info(f"Winner: {self.winner.champion_id} with params {self.winner.params}")

            return summary

        except Exception as e:
            logger.error(f"Workflow failed: {e}")
            # Update run status to failed
            try:
                self.repository.update_optimization_run_status(
                    run_id=self.run_id,
                    status="failed",
                    current_phase="failed",
                )
            except Exception:
                pass
            raise

