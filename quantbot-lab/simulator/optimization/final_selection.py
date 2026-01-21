"""Final selection phase for Parameter Island Gates Workflow.

This module implements Phase 5: Final Selection, which identifies the "maximin winner"
— the champion that performs best under worst-case stress lane conditions.
"""

import logging
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from contracts.schemas import IslandChampion, StressLaneResult

logger = logging.getLogger(__name__)


class MaximinSelector:
    """Selects winner using maximin strategy.

    Maximin strategy: Select the candidate that performs best in its worst-case scenario.
    This promotes anti-fragility and robustness across different market conditions.
    """

    def __init__(self, metric: str = "total_return"):
        """Initialize maximin selector.

        Args:
            metric: Metric to use for selection ("total_return", "sharpe_ratio", "profit_factor")
        """
        self.metric = metric

    def compute_worst_case_score(
        self,
        champion_id: str,
        stress_results: List[StressLaneResult],
    ) -> float:
        """Compute worst-case score for a champion.

        Args:
            champion_id: Champion ID
            stress_results: List of StressLaneResult objects for this champion

        Returns:
            Worst-case score (minimum across all stress lanes)
        """
        if not stress_results:
            logger.warning(f"No stress results for champion {champion_id}")
            return -float("inf")

        # Extract metric values
        scores = []
        for result in stress_results:
            if self.metric == "total_return":
                score = result.test_r or -float("inf")
            elif self.metric == "sharpe_ratio":
                score = result.summary.get("sharpe_ratio", -float("inf"))
            elif self.metric == "profit_factor":
                score = result.summary.get("profit_factor", -float("inf"))
            else:
                score = result.test_r or -float("inf")

            scores.append(score)

        # Worst-case = minimum score
        worst_case = min(scores)

        logger.debug(
            f"Champion {champion_id}: worst_case={worst_case:.4f} "
            f"(min of {len(scores)} lanes)"
        )

        return worst_case

    def select_maximin_winner(
        self,
        champions: List[IslandChampion],
        validation_results: Dict[str, List[StressLaneResult]],
    ) -> Optional[IslandChampion]:
        """Select maximin winner from champions.

        Args:
            champions: List of IslandChampion objects
            validation_results: Dictionary mapping champion_id to stress results

        Returns:
            Winning IslandChampion or None if no valid champions
        """
        if not champions:
            logger.warning("No champions to select from")
            return None

        # Compute worst-case score for each champion
        champion_scores = []
        for champion in champions:
            stress_results = validation_results.get(champion.champion_id, [])
            worst_case_score = self.compute_worst_case_score(
                champion.champion_id,
                stress_results,
            )
            champion_scores.append((champion, worst_case_score))

        # Select champion with best worst-case score (maximin)
        winner, best_worst_case = max(
            champion_scores,
            key=lambda x: x[1],
        )

        logger.info(
            f"Maximin winner selected: champion_id={winner.champion_id}, "
            f"worst_case_score={best_worst_case:.4f}, "
            f"params={winner.params}"
        )

        return winner


class FinalSelectionPhase:
    """Final selection phase orchestrator.

    Identifies the maximin winner from validated champions.
    """

    def __init__(self, metric: str = "total_return"):
        """Initialize final selection phase.

        Args:
            metric: Metric to use for maximin selection
        """
        self.metric = metric
        self.selector = MaximinSelector(metric=metric)

        # Results storage
        self.winner: Optional[IslandChampion] = None
        self.rankings: List[Tuple[IslandChampion, float]] = []

    def run(
        self,
        champions: List[IslandChampion],
        validation_results: Dict[str, List[StressLaneResult]],
        run_id: str,
    ) -> Optional[IslandChampion]:
        """Run final selection phase.

        Args:
            champions: List of IslandChampion objects from champion selection
            validation_results: Dictionary mapping champion_id to stress results
            run_id: Optimization run ID

        Returns:
            Winning IslandChampion or None if no valid champions
        """
        logger.info(
            f"Starting final selection phase: run_id={run_id}, "
            f"n_champions={len(champions)}"
        )

        # Compute worst-case scores for all champions
        champion_scores = []
        for champion in champions:
            stress_results = validation_results.get(champion.champion_id, [])
            worst_case_score = self.selector.compute_worst_case_score(
                champion.champion_id,
                stress_results,
            )
            champion_scores.append((champion, worst_case_score))

        # Sort by worst-case score (descending)
        champion_scores.sort(key=lambda x: x[1], reverse=True)
        self.rankings = champion_scores

        # Select winner
        if champion_scores:
            self.winner = champion_scores[0][0]
            logger.info(
                f"Final selection complete: winner={self.winner.champion_id}, "
                f"worst_case_score={champion_scores[0][1]:.4f}"
            )
        else:
            logger.warning("No valid champions found")
            self.winner = None

        return self.winner

    def get_rankings(self) -> List[Dict[str, Any]]:
        """Get full rankings of all champions.

        Returns:
            List of champion rankings with scores
        """
        return [
            {
                "rank": i + 1,
                "champion_id": champion.champion_id,
                "island_id": champion.island_id,
                "params": champion.params,
                "worst_case_score": score,
                "discovery_score": champion.discovery_score,
                "passes_gates": champion.passes_gates,
            }
            for i, (champion, score) in enumerate(self.rankings)
        ]

