"""Stress validation phase for Parameter Island Gates Workflow.

This module implements Phase 4: Stress Validation, which runs champions
through various "stress lanes" (different market conditions, slippage, latency, etc.).
"""

import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import pandas as pd

from contracts.schemas import IslandChampion, StressLane, StressLaneResult
from dal.trials_repository import TrialsRepository

logger = logging.getLogger(__name__)


class StressLaneConfig:
    """Configuration for stress lane testing."""

    # Predefined stress lane presets
    PRESETS = {
        "baseline": {
            "name": "baseline",
            "description": "Baseline conditions (no stress)",
            "slippage_mult": 1.0,
            "latency_ms": 0,
            "fee_mult": 1.0,
            "gap_model": "none",
        },
        "worse": {
            "name": "worse",
            "description": "Worse conditions (2x slippage, 1x fees)",
            "slippage_mult": 2.0,
            "latency_ms": 0,
            "fee_mult": 1.0,
            "gap_model": "none",
        },
        "ugly": {
            "name": "ugly",
            "description": "Ugly conditions (3x slippage, 2x fees)",
            "slippage_mult": 3.0,
            "latency_ms": 0,
            "fee_mult": 2.0,
            "gap_model": "none",
        },
        "latency_1": {
            "name": "latency_1",
            "description": "1 candle latency (5 min delay)",
            "slippage_mult": 1.0,
            "latency_ms": 300000,  # 5 minutes
            "fee_mult": 1.0,
            "gap_model": "none",
        },
        "latency_2": {
            "name": "latency_2",
            "description": "2 candle latency (10 min delay)",
            "slippage_mult": 1.0,
            "latency_ms": 600000,  # 10 minutes
            "fee_mult": 1.0,
            "gap_model": "none",
        },
        "gap_model": {
            "name": "gap_model",
            "description": "Gap model (entry at next candle open)",
            "slippage_mult": 1.0,
            "latency_ms": 0,
            "fee_mult": 1.0,
            "gap_model": "next_open",
        },
    }

    @classmethod
    def get_preset(cls, preset_name: str) -> List[StressLane]:
        """Get stress lanes for a preset.

        Args:
            preset_name: Preset name ("minimal", "standard", "full")

        Returns:
            List of StressLane objects
        """
        if preset_name == "minimal":
            # Just baseline
            lanes = ["baseline"]
        elif preset_name == "standard":
            # Baseline + worse + latency
            lanes = ["baseline", "worse", "latency_1"]
        elif preset_name == "full":
            # All lanes
            lanes = ["baseline", "worse", "ugly", "latency_1", "latency_2", "gap_model"]
        else:
            raise ValueError(f"Unknown preset: {preset_name}")

        return [
            StressLane(
                lane_name=lane_name,
                description=cls.PRESETS[lane_name]["description"],
                config=cls.PRESETS[lane_name],
            )
            for lane_name in lanes
        ]


class StressValidator:
    """Runs champions through stress lanes."""

    def __init__(self, backtest_fn: callable):
        """Initialize stress validator.

        Args:
            backtest_fn: Function that runs backtest with stress lane config:
                        (params, alerts_df, stress_config) -> results_dict
        """
        self.backtest_fn = backtest_fn

    def validate_champion(
        self,
        champion: IslandChampion,
        stress_lanes: List[StressLane],
        alerts_df: pd.DataFrame,
    ) -> List[StressLaneResult]:
        """Validate champion across stress lanes.

        Args:
            champion: IslandChampion to validate
            stress_lanes: List of stress lanes to test
            alerts_df: DataFrame with alerts for backtesting

        Returns:
            List of StressLaneResult objects
        """
        results = []

        for lane in stress_lanes:
            logger.info(
                f"Testing champion {champion.champion_id} in lane '{lane.lane_name}'"
            )

            try:
                # Run backtest with stress lane config
                backtest_results = self.backtest_fn(
                    champion.params,
                    alerts_df,
                    lane.config,
                )

                # Create stress lane result
                result = StressLaneResult(
                    result_id=f"{champion.champion_id}_{lane.lane_name}",
                    champion_id=champion.champion_id,
                    lane_name=lane.lane_name,
                    lane_config=lane.config,
                    metrics=backtest_results,
                    total_return=backtest_results.get("total_return_pct"),
                    sharpe_ratio=backtest_results.get("sharpe_ratio"),
                    max_drawdown=backtest_results.get("max_drawdown"),
                    win_rate=backtest_results.get("win_rate"),
                    num_trades=backtest_results.get("num_trades"),
                    created_at=datetime.now(timezone.utc),
                )

                results.append(result)

                logger.info(
                    f"Lane '{lane.lane_name}': return={result.total_return:.2%}, "
                    f"sharpe={result.sharpe_ratio:.2f}, dd={result.max_drawdown:.2%}"
                )

            except Exception as e:
                logger.error(
                    f"Failed to test champion {champion.champion_id} in lane '{lane.lane_name}': {e}"
                )
                continue

        return results


class StressValidationPhase:
    """Stress validation phase orchestrator.

    Runs champions through various stress lanes to test robustness.
    """

    def __init__(
        self,
        backtest_fn: callable,
        stress_lanes_preset: str = "full",
        repository: Optional[TrialsRepository] = None,
    ):
        """Initialize stress validation phase.

        Args:
            backtest_fn: Function that runs backtest with stress config
            stress_lanes_preset: Stress lanes preset ("minimal", "standard", "full")
            repository: Optional trials repository for persistence
        """
        self.backtest_fn = backtest_fn
        self.stress_lanes_preset = stress_lanes_preset
        self.repository = repository or TrialsRepository()

        self.validator = StressValidator(backtest_fn=backtest_fn)
        self.stress_lanes = StressLaneConfig.get_preset(stress_lanes_preset)

        # Results storage
        self.validation_results: Dict[str, List[StressLaneResult]] = {}

    def run(
        self,
        champions: List[IslandChampion],
        alerts_df: pd.DataFrame,
        run_id: str,
    ) -> Dict[str, List[StressLaneResult]]:
        """Run stress validation phase.

        Args:
            champions: List of IslandChampion objects from champion selection
            alerts_df: DataFrame with alerts for backtesting
            run_id: Optimization run ID

        Returns:
            Dictionary mapping champion_id to list of StressLaneResult objects
        """
        logger.info(
            f"Starting stress validation phase: run_id={run_id}, "
            f"n_champions={len(champions)}, n_lanes={len(self.stress_lanes)}"
        )

        # Ensure repository is connected
        if not self.repository.is_connected:
            self.repository.connect()

        # Validate each champion
        for champion in champions:
            results = self.validator.validate_champion(
                champion,
                self.stress_lanes,
                alerts_df,
            )

            self.validation_results[champion.champion_id] = results

            # Save results to repository
            for result in results:
                try:
                    self.repository.store_stress_lane_result(
                        champion_id=champion.champion_id,
                        result_id=result.result_id,
                        lane_name=result.lane_name,
                        lane_config=result.lane_config,
                        metrics=result.metrics,
                    )
                except Exception as e:
                    logger.warning(f"Failed to save stress lane result {result.result_id}: {e}")

            # Update champion validation status
            champion.validation_status = "validated"

        logger.info(
            f"Stress validation complete: {len(self.validation_results)} champions validated"
        )
        return self.validation_results

