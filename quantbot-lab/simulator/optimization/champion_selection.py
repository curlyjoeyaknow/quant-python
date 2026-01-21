"""Champion selection phase for Parameter Island Gates Workflow.

This module implements Phase 3: Champion Selection, which selects the best
candidate from each parameter island based on robust score and gate passing.
"""

import logging
from datetime import datetime, timezone
from typing import List, Optional

from contracts.schemas import IslandChampion, ParameterIsland, TrialResult
from dal.trials_repository import TrialsRepository

logger = logging.getLogger(__name__)


class ChampionSelector:
    """Selects champion from each parameter island."""

    def __init__(self, prefer_gate_passers: bool = True):
        """Initialize champion selector.

        Args:
            prefer_gate_passers: Whether to prefer candidates that pass gates
        """
        self.prefer_gate_passers = prefer_gate_passers

    def select_champion(
        self,
        island: ParameterIsland,
        trials: List[TrialResult],
    ) -> Optional[TrialResult]:
        """Select champion from island.

        Args:
            island: ParameterIsland object
            trials: List of all TrialResult objects

        Returns:
            Champion TrialResult or None if island is empty
        """
        # Get trials in this island
        island_trial_ids = {member["trial_id"] for member in island.members}
        island_trials = [t for t in trials if t.trial_id in island_trial_ids]

        if not island_trials:
            logger.warning(f"Island {island.island_id} has no trials")
            return None

        # Filter by gate passing if preferred
        if self.prefer_gate_passers:
            passing_trials = [t for t in island_trials if t.passes_gates]
            if passing_trials:
                island_trials = passing_trials
            else:
                logger.warning(
                    f"Island {island.island_id}: No trials pass gates, "
                    f"selecting from all {len(island_trials)} trials"
                )

        # Select trial with best robust score
        champion = max(
            island_trials,
            key=lambda t: t.robust_score if t.robust_score is not None else -float("inf"),
        )

        logger.info(
            f"Selected champion from island {island.island_id}: "
            f"trial_id={champion.trial_id}, robust_score={champion.robust_score:.4f}, "
            f"passes_gates={champion.passes_gates}"
        )

        return champion


class ChampionSelectionPhase:
    """Champion selection phase orchestrator.

    Selects the best candidate from each parameter island.
    """

    def __init__(
        self,
        prefer_gate_passers: bool = True,
        repository: Optional[TrialsRepository] = None,
    ):
        """Initialize champion selection phase.

        Args:
            prefer_gate_passers: Whether to prefer candidates that pass gates
            repository: Optional trials repository for persistence
        """
        self.prefer_gate_passers = prefer_gate_passers
        self.repository = repository or TrialsRepository()

        self.selector = ChampionSelector(prefer_gate_passers=prefer_gate_passers)

        # Results storage
        self.champions: List[IslandChampion] = []

    def run(
        self,
        islands: List[ParameterIsland],
        trials: List[TrialResult],
        run_id: str,
    ) -> List[IslandChampion]:
        """Run champion selection phase.

        Args:
            islands: List of ParameterIsland objects from clustering phase
            trials: List of all TrialResult objects from discovery phase
            run_id: Optimization run ID

        Returns:
            List of IslandChampion objects
        """
        logger.info(
            f"Starting champion selection phase: run_id={run_id}, "
            f"n_islands={len(islands)}"
        )

        # Ensure repository is connected
        if not self.repository.is_connected:
            self.repository.connect()

        # Select champion from each island
        for island in islands:
            champion_trial = self.selector.select_champion(island, trials)

            if champion_trial is None:
                logger.warning(f"No champion selected for island {island.island_id}")
                continue

            # Create champion object
            champion_id = f"{run_id}_champion_{island.cluster_num}"
            champion = IslandChampion(
                champion_id=champion_id,
                run_id=run_id,
                island_id=island.island_id,
                params=champion_trial.params,
                discovery_score=champion_trial.robust_score,
                median_test_r=champion_trial.median_test_r,
                passes_gates=champion_trial.passes_gates,
                island_size=island.n_members,
                island_centroid=island.centroid,
                validation_status="pending",
                created_at=datetime.now(timezone.utc),
            )

            self.champions.append(champion)

            # Save to repository
            try:
                self.repository.store_champion(
                    run_id=run_id,
                    island_id=island.island_id,
                    champion_id=champion_id,
                    params=champion_trial.params,
                    discovery_score=champion_trial.robust_score,
                    validation_score=None,  # Will be computed in stress validation
                )
            except Exception as e:
                logger.warning(f"Failed to save champion {champion_id}: {e}")

        logger.info(f"Champion selection complete: {len(self.champions)} champions selected")
        return self.champions

