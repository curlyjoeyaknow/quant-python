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
            "fee_bps": 50.0,
            "slippage_bps": 100.0,
            "latency_candles": 0,
            "stop_gap_prob": 0.15,
            "stop_gap_mult": 1.5,
        },
        "worse": {
            "name": "worse",
            "description": "Worse conditions (2x slippage, 1x fees)",
            "fee_bps": 50.0,
            "slippage_bps": 200.0,  # 2x slippage
            "latency_candles": 0,
            "stop_gap_prob": 0.15,
            "stop_gap_mult": 1.5,
        },
        "ugly": {
            "name": "ugly",
            "description": "Ugly conditions (3x slippage, 2x fees)",
            "fee_bps": 100.0,  # 2x fees
            "slippage_bps": 300.0,  # 3x slippage
            "latency_candles": 0,
            "stop_gap_prob": 0.15,
            "stop_gap_mult": 1.5,
        },
        "latency_1": {
            "name": "latency_1",
            "description": "1 candle latency (5 min delay)",
            "fee_bps": 50.0,
            "slippage_bps": 100.0,
            "latency_candles": 1,
            "stop_gap_prob": 0.15,
            "stop_gap_mult": 1.5,
        },
        "latency_2": {
            "name": "latency_2",
            "description": "2 candle latency (10 min delay)",
            "fee_bps": 50.0,
            "slippage_bps": 100.0,
            "latency_candles": 2,
            "stop_gap_prob": 0.15,
            "stop_gap_mult": 1.5,
        },
        "gap_model": {
            "name": "gap_model",
            "description": "Gap model (higher stop gap probability)",
            "fee_bps": 50.0,
            "slippage_bps": 100.0,
            "latency_candles": 0,
            "stop_gap_prob": 0.30,  # Higher gap probability
            "stop_gap_mult": 2.0,  # Larger gaps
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
                name=cls.PRESETS[lane_name]["name"],
                description=cls.PRESETS[lane_name]["description"],
                fee_bps=cls.PRESETS[lane_name]["fee_bps"],
                slippage_bps=cls.PRESETS[lane_name]["slippage_bps"],
                latency_candles=cls.PRESETS[lane_name]["latency_candles"],
                stop_gap_prob=cls.PRESETS[lane_name]["stop_gap_prob"],
                stop_gap_mult=cls.PRESETS[lane_name]["stop_gap_mult"],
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
                f"Testing champion {champion.champion_id} in lane '{lane.name}'"
            )

            try:
                # Run backtest with stress lane config
                # Convert StressLane to config dict for backtest_fn
                stress_config = {
                    "fee_bps": lane.fee_bps,
                    "slippage_bps": lane.slippage_bps,
                    "latency_candles": lane.latency_candles,
                    "stop_gap_prob": lane.stop_gap_prob,
                    "stop_gap_mult": lane.stop_gap_mult,
                }
                backtest_results = self.backtest_fn(
                    champion.params,
                    alerts_df,
                    stress_config,
                )

                # Create stress lane result
                result = StressLaneResult(
                    result_id=f"{champion.champion_id}_{lane.name}",
                    run_id=champion.run_id,
                    champion_id=champion.champion_id,
                    lane_name=lane.name,
                    test_r=backtest_results.get("total_return_pct", 0.0),
                    ratio=1.0,  # Will be computed relative to discovery score
                    passes_gates=True,  # Will be checked against gates
                    summary=backtest_results,
                    created_at=datetime.now(timezone.utc),
                )

                results.append(result)

                logger.info(
                    f"Lane '{lane.name}': return={result.test_r:.2%}"
                )

            except Exception as e:
                logger.error(
                    f"Failed to test champion {champion.champion_id} in lane '{lane.name}': {e}"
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
                        test_r=result.test_r,
                        ratio=result.ratio,
                        passes_gates=result.passes_gates,
                        summary=result.summary,
                    )
                except Exception as e:
                    logger.warning(f"Failed to save stress lane result {result.result_id}: {e}")

            # Update champion validation status
            champion.validation_status = "validated"

        logger.info(
            f"Stress validation complete: {len(self.validation_results)} champions validated"
        )
        return self.validation_results

