"""Truth leaderboard for caller comparison.

This module provides leaderboard functionality for comparing callers
based on Truth Layer metrics.
"""

import logging
from pathlib import Path
from typing import Dict, List, Optional

import pandas as pd

from metrics.caller_analytics import CallerAnalytics

logger = logging.getLogger(__name__)


class TruthLeaderboard:
    """Truth leaderboard for caller comparison.
    
    Ranks callers based on Truth Layer performance metrics.
    """

    def __init__(self):
        """Initialize TruthLeaderboard."""
        self.analytics = CallerAnalytics()

    def generate_leaderboard(
        self,
        truth_df: pd.DataFrame,
        sort_by: str = "hit_2x_rate",
        top_n: Optional[int] = None,
    ) -> pd.DataFrame:
        """Generate truth leaderboard from Truth Layer data.

        Args:
            truth_df: DataFrame with Truth Layer metrics
            sort_by: Metric to sort by (default: "hit_2x_rate")
            top_n: Optional limit to top N callers

        Returns:
            DataFrame with leaderboard (sorted by metric)
        """
        logger.info("Generating truth leaderboard")

        # Aggregate by caller
        caller_df = self.analytics.aggregate_by_caller(truth_df)

        if caller_df.empty:
            return pd.DataFrame()

        # Validate sort_by column exists
        if sort_by not in caller_df.columns:
            logger.warning(f"Sort column '{sort_by}' not found, using 'hit_2x_rate'")
            sort_by = "hit_2x_rate"

        # Sort by metric (descending)
        leaderboard = caller_df.sort_values(sort_by, ascending=False)

        # Limit to top N if specified
        if top_n:
            leaderboard = leaderboard.head(top_n)

        # Add rank column
        leaderboard.insert(0, "rank", range(1, len(leaderboard) + 1))

        logger.info(f"Generated leaderboard with {len(leaderboard)} callers")

        return leaderboard

    def compare_callers(
        self,
        truth_df: pd.DataFrame,
        caller1: str,
        caller2: str,
    ) -> Dict[str, any]:
        """Compare two callers side-by-side.

        Args:
            truth_df: DataFrame with Truth Layer metrics
            caller1: First caller name
            caller2: Second caller name

        Returns:
            Dictionary with comparison metrics
        """
        logger.info(f"Comparing callers: {caller1} vs {caller2}")

        # Filter data for each caller
        caller1_df = truth_df[truth_df["caller_name"] == caller1]
        caller2_df = truth_df[truth_df["caller_name"] == caller2]

        if caller1_df.empty:
            logger.warning(f"No data found for caller: {caller1}")
            return {"error": f"No data for {caller1}"}

        if caller2_df.empty:
            logger.warning(f"No data found for caller: {caller2}")
            return {"error": f"No data for {caller2}"}

        # Aggregate each caller
        caller1_metrics = self.analytics.aggregate_by_caller(caller1_df).iloc[0].to_dict()
        caller2_metrics = self.analytics.aggregate_by_caller(caller2_df).iloc[0].to_dict()

        # Calculate differences
        comparison = {
            "caller1": caller1,
            "caller2": caller2,
            "caller1_metrics": caller1_metrics,
            "caller2_metrics": caller2_metrics,
            "differences": {},
        }

        # Calculate percentage differences for key metrics
        for metric in ["hit_2x_rate", "hit_3x_rate", "avg_max_multiple", "avg_max_drawdown"]:
            val1 = caller1_metrics.get(metric, 0)
            val2 = caller2_metrics.get(metric, 0)
            
            if val2 != 0:
                pct_diff = ((val1 - val2) / val2) * 100
            else:
                pct_diff = None
            
            comparison["differences"][metric] = {
                "caller1": val1,
                "caller2": val2,
                "difference": val1 - val2,
                "pct_difference": pct_diff,
            }

        return comparison

    def get_top_callers(
        self,
        truth_df: pd.DataFrame,
        metric: str = "hit_2x_rate",
        top_n: int = 10,
    ) -> List[str]:
        """Get top N callers by metric.

        Args:
            truth_df: DataFrame with Truth Layer metrics
            metric: Metric to rank by
            top_n: Number of top callers to return

        Returns:
            List of caller names (sorted by metric, descending)
        """
        leaderboard = self.generate_leaderboard(truth_df, sort_by=metric, top_n=top_n)
        
        if leaderboard.empty:
            return []

        return leaderboard["caller_name"].tolist()

    def generate_leaderboard_summary(
        self,
        truth_df: pd.DataFrame,
        top_n: int = 10,
    ) -> str:
        """Generate human-readable leaderboard summary.

        Args:
            truth_df: DataFrame with Truth Layer metrics
            top_n: Number of top callers to include

        Returns:
            Formatted string with leaderboard
        """
        leaderboard = self.generate_leaderboard(truth_df, top_n=top_n)

        if leaderboard.empty:
            return "No data available for leaderboard"

        lines = ["Truth Leaderboard (Top Callers)", "=" * 60, ""]

        for idx, row in leaderboard.iterrows():
            lines.append(f"#{row['rank']} {row['caller_name']}")
            lines.append(f"  Alerts: {row['total_alerts']}")
            lines.append(f"  Hit 2x: {row['hit_2x_count']} ({row['hit_2x_rate']*100:.1f}%)")
            lines.append(f"  Hit 3x: {row['hit_3x_count']} ({row['hit_3x_rate']*100:.1f}%)")
            lines.append(f"  Avg Max Multiple: {row['avg_max_multiple']:.2f}x")
            if row.get("avg_time_to_2x_hours"):
                lines.append(f"  Avg Time to 2x: {row['avg_time_to_2x_hours']:.1f} hours")
            lines.append("")

        return "\n".join(lines)


def generate_leaderboard_from_truth_file(
    truth_file: Path,
    output_file: Optional[Path] = None,
    top_n: int = 10,
) -> pd.DataFrame:
    """Generate leaderboard from Truth Layer file.

    Args:
        truth_file: Path to truth_layer.parquet
        output_file: Optional output file for leaderboard
        top_n: Number of top callers

    Returns:
        DataFrame with leaderboard
    """
    logger.info("Generating leaderboard from Truth Layer file")

    # Load Truth Layer data
    truth_df = pd.read_parquet(truth_file)

    # Generate leaderboard
    leaderboard_gen = TruthLeaderboard()
    leaderboard = leaderboard_gen.generate_leaderboard(truth_df, top_n=top_n)

    # Write to file if specified
    if output_file:
        output_file = Path(output_file)
        output_file.parent.mkdir(parents=True, exist_ok=True)
        leaderboard.to_parquet(output_file)
        logger.info(f"Leaderboard saved to {output_file}")

    return leaderboard

