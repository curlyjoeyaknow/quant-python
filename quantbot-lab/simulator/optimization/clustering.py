"""Clustering phase for Parameter Island Gates Workflow.

This module implements Phase 2: Clustering, which forms parameter "islands"
by clustering candidates in parameter space using K-means.
"""

import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

from contracts.schemas import ParameterIsland, TrialResult
from dal.trials_repository import TrialsRepository

logger = logging.getLogger(__name__)


class ParameterClusterer:
    """Clusters parameters into islands using K-means."""

    def __init__(self, n_clusters: int = 3, random_state: Optional[int] = None):
        """Initialize parameter clusterer.

        Args:
            n_clusters: Number of clusters (islands) to form
            random_state: Random state for reproducibility
        """
        self.n_clusters = n_clusters
        self.random_state = random_state

    def _normalize_params(
        self,
        params_list: List[Dict[str, float]],
    ) -> tuple[np.ndarray, List[str], Dict[str, tuple[float, float]]]:
        """Normalize parameters to [0, 1] range for clustering.

        Args:
            params_list: List of parameter dictionaries

        Returns:
            Tuple of (normalized_array, param_names, param_ranges)
        """
        if not params_list:
            raise ValueError("params_list is empty")

        # Get parameter names (sorted for consistency)
        param_names = sorted(params_list[0].keys())

        # Convert to numpy array
        params_array = np.array([[p[name] for name in param_names] for p in params_list])

        # Compute min/max for normalization
        param_ranges = {}
        for i, name in enumerate(param_names):
            min_val = params_array[:, i].min()
            max_val = params_array[:, i].max()
            param_ranges[name] = (min_val, max_val)

        # Normalize to [0, 1]
        normalized = np.zeros_like(params_array)
        for i, name in enumerate(param_names):
            min_val, max_val = param_ranges[name]
            if max_val > min_val:
                normalized[:, i] = (params_array[:, i] - min_val) / (max_val - min_val)
            else:
                normalized[:, i] = 0.5  # All same value

        return normalized, param_names, param_ranges

    def _denormalize_centroid(
        self,
        centroid: np.ndarray,
        param_names: List[str],
        param_ranges: Dict[str, tuple[float, float]],
    ) -> Dict[str, float]:
        """Denormalize centroid back to original parameter space.

        Args:
            centroid: Normalized centroid array
            param_names: Parameter names
            param_ranges: Parameter ranges for denormalization

        Returns:
            Denormalized centroid dictionary
        """
        denormalized = {}
        for i, name in enumerate(param_names):
            min_val, max_val = param_ranges[name]
            if max_val > min_val:
                denormalized[name] = centroid[i] * (max_val - min_val) + min_val
            else:
                denormalized[name] = min_val

        return denormalized

    def cluster(
        self,
        trials: List[TrialResult],
    ) -> List[tuple[int, List[TrialResult]]]:
        """Cluster trials into parameter islands.

        Args:
            trials: List of TrialResult objects

        Returns:
            List of (cluster_id, trials_in_cluster) tuples
        """
        if len(trials) < self.n_clusters:
            logger.warning(
                f"Fewer trials ({len(trials)}) than clusters ({self.n_clusters}). "
                f"Using {len(trials)} clusters."
            )
            n_clusters = len(trials)
        else:
            n_clusters = self.n_clusters

        # Extract parameters
        params_list = [trial.params for trial in trials]

        # Normalize parameters
        normalized, param_names, param_ranges = self._normalize_params(params_list)

        # Run K-means clustering
        try:
            from sklearn.cluster import KMeans

            kmeans = KMeans(
                n_clusters=n_clusters,
                random_state=self.random_state,
                n_init=10,
            )
            labels = kmeans.fit_predict(normalized)
            centroids = kmeans.cluster_centers_

        except ImportError:
            logger.warning("scikit-learn not available, using simple clustering")
            # Fallback to simple random assignment
            labels = np.random.randint(0, n_clusters, size=len(trials))
            centroids = np.zeros((n_clusters, len(param_names)))

        # Group trials by cluster
        clusters = []
        for cluster_id in range(n_clusters):
            cluster_trials = [trial for i, trial in enumerate(trials) if labels[i] == cluster_id]
            if cluster_trials:
                clusters.append((cluster_id, cluster_trials))

        logger.info(f"Formed {len(clusters)} parameter islands")
        return clusters


class ClusteringPhase:
    """Clustering phase orchestrator for Parameter Island Gates Workflow.

    Forms parameter islands by clustering candidates in parameter space.
    """

    def __init__(
        self,
        n_clusters: int = 3,
        random_state: Optional[int] = None,
        repository: Optional[TrialsRepository] = None,
    ):
        """Initialize clustering phase.

        Args:
            n_clusters: Number of clusters (islands) to form
            random_state: Random state for reproducibility
            repository: Optional trials repository for persistence
        """
        self.n_clusters = n_clusters
        self.random_state = random_state
        self.repository = repository or TrialsRepository()

        self.clusterer = ParameterClusterer(
            n_clusters=n_clusters,
            random_state=random_state,
        )

        # Results storage
        self.islands: List[ParameterIsland] = []

    def run(
        self,
        trials: List[TrialResult],
        run_id: str,
    ) -> List[ParameterIsland]:
        """Run clustering phase.

        Args:
            trials: List of TrialResult objects from discovery phase
            run_id: Optimization run ID

        Returns:
            List of ParameterIsland objects
        """
        logger.info(f"Starting clustering phase: run_id={run_id}, n_trials={len(trials)}")

        # Ensure repository is connected
        if not self.repository.is_connected:
            self.repository.connect()

        # Cluster trials
        clusters = self.clusterer.cluster(trials)

        # Create island objects
        for cluster_id, cluster_trials in clusters:
            island_id = f"{run_id}_island_{cluster_id}"

            # Compute island statistics
            robust_scores = [t.robust_score for t in cluster_trials if t.robust_score is not None]
            median_test_rs = [t.median_test_r for t in cluster_trials if t.median_test_r is not None]
            ratios = [t.ratio for t in cluster_trials if t.ratio is not None]
            passing_gates = [t for t in cluster_trials if t.passes_gates]

            # Compute centroid (mean of parameters)
            param_names = sorted(cluster_trials[0].params.keys())
            centroid = {}
            param_spread = {}

            for param_name in param_names:
                values = [t.params[param_name] for t in cluster_trials]
                centroid[param_name] = float(np.mean(values))
                param_spread[param_name] = {
                    "min": float(np.min(values)),
                    "max": float(np.max(values)),
                    "std": float(np.std(values)),
                }

            # Create island
            island = ParameterIsland(
                island_id=island_id,
                run_id=run_id,
                cluster_num=cluster_id,
                centroid=centroid,
                param_spread=param_spread,
                n_members=len(cluster_trials),
                members=[
                    {
                        "trial_id": t.trial_id,
                        "params": t.params,
                        "robust_score": t.robust_score,
                        "passes_gates": t.passes_gates,
                    }
                    for t in cluster_trials
                ],
                mean_robust_score=float(np.mean(robust_scores)) if robust_scores else None,
                median_robust_score=float(np.median(robust_scores)) if robust_scores else None,
                best_robust_score=float(np.max(robust_scores)) if robust_scores else None,
                mean_median_test_r=float(np.mean(median_test_rs)) if median_test_rs else None,
                mean_ratio=float(np.mean(ratios)) if ratios else None,
                pct_pass_gates=len(passing_gates) / len(cluster_trials) if cluster_trials else 0.0,
                created_at=datetime.now(timezone.utc),
            )

            self.islands.append(island)

            # Save to repository
            try:
                self.repository.store_island(
                    run_id=run_id,
                    island_id=island_id,
                    cluster_num=cluster_id,
                    centroid=centroid,
                    members=[t.trial_id for t in cluster_trials],
                )
            except Exception as e:
                logger.warning(f"Failed to save island {island_id}: {e}")

        logger.info(f"Clustering phase complete: {len(self.islands)} islands formed")
        return self.islands

