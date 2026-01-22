"""Trials Repository - Data Access Layer for optimization trial data.

This repository manages the trial ledger for the Parameter Island Gates Workflow,
storing trial results, islands, champions, and stress lane validation results.
"""

import json
import logging
import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from adapters.duckdb_writer import DuckDBWriter
from contracts.exceptions import SchemaError, ConnectionError as QuantBotConnectionError
from dal.base import BaseRepository

logger = logging.getLogger(__name__)


class TrialsRepository(BaseRepository):
    """Repository for optimization trial data in DuckDB.

    Manages the trial ledger schema and operations for:
    - Optimization runs
    - Trial results
    - Parameter islands
    - Island champions
    - Stress lane validation results
    """

    def __init__(self, timeout: float = 30.0):
        """Initialize trials repository.
        
        Args:
            timeout: Connection timeout in seconds (default: 30.0)
        """
        super().__init__(timeout=timeout)
        self._client: Optional[DuckDBWriter] = None

    def connect(self) -> None:
        """Connect to DuckDB and ensure schema exists."""
        if self._connected:
            return

        db_path = (
            os.environ.get("QUANTBOT_DUCKDB_PATH")
            or os.environ.get("DUCKDB_PATH")
            or "data/alerts.duckdb"
        )

        self._client = DuckDBWriter(database_path=db_path)
        self._client.connect()
        self._ensure_schema()
        super().connect()

    def close(self) -> None:
        """Close DuckDB connection."""
        if self._client:
            self._client.close()
            self._client = None
        super().close()

    def _ensure_schema(self) -> None:
        """Ensure trial ledger schema exists."""
        if not self._client:
            return

        schema_sql = """
        -- Create schema if not exists
        CREATE SCHEMA IF NOT EXISTS optimizer;
        
        -- Optimization runs
        CREATE TABLE IF NOT EXISTS optimizer.runs (
            run_id TEXT PRIMARY KEY,
            mode TEXT NOT NULL DEFAULT 'island-gates',
            status TEXT NOT NULL DEFAULT 'pending',
            current_phase TEXT,
            config_json TEXT,
            n_trials INTEGER DEFAULT 200,
            n_clusters INTEGER DEFAULT 3,
            stress_lanes_preset TEXT DEFAULT 'full',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            completed_at TIMESTAMP
        );

        -- Trial results
        CREATE TABLE IF NOT EXISTS optimizer.trials (
            trial_id TEXT PRIMARY KEY,
            run_id TEXT NOT NULL,
            params_json TEXT NOT NULL,
            train_r DOUBLE,
            test_r DOUBLE,
            median_test_r DOUBLE,
            robust_score DOUBLE,
            pessimistic_r DOUBLE,
            ratio DOUBLE,
            passes_gates BOOLEAN DEFAULT FALSE,
            gate_failures_json TEXT,
            median_dd_pre2x DOUBLE,
            p75_dd_pre2x DOUBLE,
            hit2x_pct DOUBLE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (run_id) REFERENCES optimizer.runs(run_id)
        );

        -- Parameter islands
        CREATE TABLE IF NOT EXISTS optimizer.islands (
            island_id TEXT PRIMARY KEY,
            run_id TEXT NOT NULL,
            phase_id TEXT,
            cluster_num INTEGER NOT NULL,
            centroid_json TEXT NOT NULL,
            param_spread_json TEXT,
            n_members INTEGER NOT NULL,
            members_json TEXT,
            mean_robust_score DOUBLE,
            median_robust_score DOUBLE,
            best_robust_score DOUBLE,
            mean_median_test_r DOUBLE,
            mean_ratio DOUBLE,
            pct_pass_gates DOUBLE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (run_id) REFERENCES optimizer.runs(run_id)
        );

        -- Island champions
        CREATE TABLE IF NOT EXISTS optimizer.champions (
            champion_id TEXT PRIMARY KEY,
            run_id TEXT NOT NULL,
            phase_id TEXT,
            island_id TEXT NOT NULL,
            params_json TEXT NOT NULL,
            discovery_score DOUBLE,
            median_test_r DOUBLE,
            passes_gates BOOLEAN DEFAULT FALSE,
            island_size INTEGER,
            island_centroid_json TEXT,
            validation_status TEXT DEFAULT 'pending',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (run_id) REFERENCES optimizer.runs(run_id),
            FOREIGN KEY (island_id) REFERENCES optimizer.islands(island_id)
        );

        -- Stress lane validation results
        CREATE TABLE IF NOT EXISTS optimizer.stress_lane_results (
            result_id TEXT PRIMARY KEY,
            run_id TEXT NOT NULL,
            phase_id TEXT,
            champion_id TEXT NOT NULL,
            island_id TEXT NOT NULL,
            lane_name TEXT NOT NULL,
            lane_config_json TEXT,
            test_r DOUBLE NOT NULL,
            ratio DOUBLE,
            passes_gates BOOLEAN DEFAULT FALSE,
            summary_json TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (run_id) REFERENCES optimizer.runs(run_id),
            FOREIGN KEY (champion_id) REFERENCES optimizer.champions(champion_id),
            FOREIGN KEY (island_id) REFERENCES optimizer.islands(island_id)
        );

        -- Phase tracking
        CREATE TABLE IF NOT EXISTS optimizer.phases (
            phase_id TEXT PRIMARY KEY,
            run_id TEXT NOT NULL,
            phase_name TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending',
            config_json TEXT,
            input_phase_id TEXT,
            input_summary_json TEXT,
            output_summary_json TEXT,
            started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            completed_at TIMESTAMP,
            failed_at TIMESTAMP,
            error_message TEXT,
            FOREIGN KEY (run_id) REFERENCES optimizer.runs(run_id)
        );

        -- Create indexes
        CREATE INDEX IF NOT EXISTS idx_trials_run_id ON optimizer.trials(run_id);
        CREATE INDEX IF NOT EXISTS idx_islands_run_id ON optimizer.islands(run_id);
        CREATE INDEX IF NOT EXISTS idx_champions_run_id ON optimizer.champions(run_id);
        CREATE INDEX IF NOT EXISTS idx_champions_island_id ON optimizer.champions(island_id);
        CREATE INDEX IF NOT EXISTS idx_stress_lane_results_run_id ON optimizer.stress_lane_results(run_id);
        CREATE INDEX IF NOT EXISTS idx_stress_lane_results_champion ON optimizer.stress_lane_results(champion_id);
        CREATE INDEX IF NOT EXISTS idx_phases_run_id ON optimizer.phases(run_id);
        """

        try:
            self._client.execute(schema_sql)
            logger.debug("Trial ledger schema ensured")
        except (RuntimeError, ValueError, OSError) as e:
            logger.error(f"Failed to ensure trial ledger schema: {e}", exc_info=True)
            raise SchemaError(
                "Failed to create optimization trial ledger schema",
                context={"database": "optimization.duckdb"}
            ) from e

    def store_optimization_run(
        self,
        run_id: str,
        mode: str = "island-gates",
        config: Optional[Dict[str, Any]] = None,
        n_trials: int = 200,
        n_clusters: int = 3,
        stress_lanes_preset: str = "full",
    ) -> None:
        """Store optimization run metadata."""
        if not self._client:
            raise RuntimeError("Repository not connected")

        config_json = json.dumps(config or {}, separators=(",", ":"))
        now = datetime.now(timezone.utc).isoformat()

        sql = """
        INSERT OR REPLACE INTO optimizer.runs
        (run_id, mode, status, config_json, n_trials, n_clusters, stress_lanes_preset, created_at)
        VALUES (?, ?, 'pending', ?, ?, ?, ?, ?)
        """

        self._client.execute(
            sql, [run_id, mode, config_json, n_trials, n_clusters, stress_lanes_preset, now]
        )

    def get_optimization_run(self, run_id: str) -> Optional[Dict[str, Any]]:
        """Get optimization run metadata."""
        if not self._client:
            raise RuntimeError("Repository not connected")

        sql = "SELECT * FROM optimizer.runs WHERE run_id = ?"
        rows = self._client.query(sql, [run_id])

        if not rows:
            return None

        row = rows[0]
        return {
            "run_id": row["run_id"],
            "mode": row["mode"],
            "status": row["status"],
            "current_phase": row.get("current_phase"),
            "config": json.loads(row.get("config_json") or "{}"),
            "n_trials": row.get("n_trials"),
            "n_clusters": row.get("n_clusters"),
            "stress_lanes_preset": row.get("stress_lanes_preset"),
            "created_at": row.get("created_at"),
            "completed_at": row.get("completed_at"),
        }

    def update_run_status(
        self, run_id: str, status: str, current_phase: Optional[str] = None
    ) -> None:
        """Update optimization run status."""
        if not self._client:
            raise RuntimeError("Repository not connected")

        sql = "UPDATE optimizer.runs SET status = ?, current_phase = ? WHERE run_id = ?"
        self._client.execute(sql, [status, current_phase, run_id])

    def store_trial(
        self,
        trial_id: str,
        run_id: str,
        params: Dict[str, Any],
        train_r: Optional[float] = None,
        test_r: Optional[float] = None,
        median_test_r: Optional[float] = None,
        robust_score: Optional[float] = None,
        pessimistic_r: Optional[float] = None,
        ratio: Optional[float] = None,
        passes_gates: bool = False,
        gate_failures: Optional[List[str]] = None,
        median_dd_pre2x: Optional[float] = None,
        p75_dd_pre2x: Optional[float] = None,
        hit2x_pct: Optional[float] = None,
    ) -> None:
        """Store a trial result."""
        if not self._client:
            raise RuntimeError("Repository not connected")

        params_json = json.dumps(params, separators=(",", ":"))
        gate_failures_json = json.dumps(gate_failures or [], separators=(",", ":"))

        sql = """
        INSERT OR REPLACE INTO optimizer.trials
        (trial_id, run_id, params_json, train_r, test_r, median_test_r, robust_score,
         pessimistic_r, ratio, passes_gates, gate_failures_json, median_dd_pre2x,
         p75_dd_pre2x, hit2x_pct, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """

        now = datetime.now(timezone.utc).isoformat()
        self._client.execute(
            sql,
            [
                trial_id,
                run_id,
                params_json,
                train_r,
                test_r,
                median_test_r,
                robust_score,
                pessimistic_r,
                ratio,
                passes_gates,
                gate_failures_json,
                median_dd_pre2x,
                p75_dd_pre2x,
                hit2x_pct,
                now,
            ],
        )

    def get_trials(self, run_id: str) -> List[Dict[str, Any]]:
        """Get all trials for a run."""
        if not self._client:
            raise RuntimeError("Repository not connected")

        sql = "SELECT * FROM optimizer.trials WHERE run_id = ? ORDER BY created_at"
        rows = self._client.query(sql, [run_id])

        results = []
        for row in rows:
            results.append(
                {
                    "trial_id": row["trial_id"],
                    "run_id": row["run_id"],
                    "params": json.loads(row.get("params_json") or "{}"),
                    "train_r": row.get("train_r"),
                    "test_r": row.get("test_r"),
                    "median_test_r": row.get("median_test_r"),
                    "robust_score": row.get("robust_score"),
                    "pessimistic_r": row.get("pessimistic_r"),
                    "ratio": row.get("ratio"),
                    "passes_gates": bool(row.get("passes_gates") or False),
                    "gate_failures": json.loads(row.get("gate_failures_json") or "[]"),
                    "median_dd_pre2x": row.get("median_dd_pre2x"),
                    "p75_dd_pre2x": row.get("p75_dd_pre2x"),
                    "hit2x_pct": row.get("hit2x_pct"),
                    "created_at": row.get("created_at"),
                }
            )

        return results

    def store_phase(
        self,
        phase_id: str,
        run_id: str,
        phase_name: str,
        status: str = "pending",
        config: Optional[Dict[str, Any]] = None,
        input_phase_id: Optional[str] = None,
        input_summary: Optional[Dict[str, Any]] = None,
        output_summary: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Store phase tracking information."""
        if not self._client:
            raise RuntimeError("Repository not connected")

        config_json = json.dumps(config or {}, separators=(",", ":"))
        input_summary_json = json.dumps(input_summary or {}, separators=(",", ":"))
        output_summary_json = json.dumps(output_summary or {}, separators=(",", ":"))

        sql = """
        INSERT OR REPLACE INTO optimizer.phases
        (phase_id, run_id, phase_name, status, config_json, input_phase_id,
         input_summary_json, output_summary_json, started_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """

        now = datetime.now(timezone.utc).isoformat()
        self._client.execute(
            sql,
            [
                phase_id,
                run_id,
                phase_name,
                status,
                config_json,
                input_phase_id,
                input_summary_json,
                output_summary_json,
                now,
            ],
        )

    def complete_phase(
        self, phase_id: str, output_summary: Optional[Dict[str, Any]] = None
    ) -> None:
        """Mark phase as complete."""
        if not self._client:
            raise RuntimeError("Repository not connected")

        output_summary_json = json.dumps(output_summary or {}, separators=(",", ":"))
        now = datetime.now(timezone.utc).isoformat()

        sql = """
        UPDATE optimizer.phases
        SET status = 'complete', output_summary_json = ?, completed_at = ?
        WHERE phase_id = ?
        """

        self._client.execute(sql, [output_summary_json, now, phase_id])

    def get_phase_status(self, run_id: str) -> Optional[Dict[str, Any]]:
        """Get current phase status for a run."""
        if not self._client:
            raise RuntimeError("Repository not connected")

        sql = """
        SELECT * FROM optimizer.phases
        WHERE run_id = ? AND status != 'complete'
        ORDER BY started_at DESC
        LIMIT 1
        """

        rows = self._client.query(sql, [run_id])
        if not rows:
            return None

        row = rows[0]
        return {
            "phase_id": row["phase_id"],
            "run_id": row["run_id"],
            "phase_name": row["phase_name"],
            "status": row["status"],
            "config": json.loads(row.get("config_json") or "{}"),
            "input_phase_id": row.get("input_phase_id"),
            "input_summary": json.loads(row.get("input_summary_json") or "{}"),
            "output_summary": json.loads(row.get("output_summary_json") or "{}"),
            "started_at": row.get("started_at"),
            "completed_at": row.get("completed_at"),
        }

    def store_island(
        self,
        run_id: str,
        island_id: str,
        cluster_num: int,
        centroid: Dict[str, float],
        members: List[str],
        param_spread: Optional[Dict[str, Any]] = None,
        mean_robust_score: Optional[float] = None,
        median_robust_score: Optional[float] = None,
        best_robust_score: Optional[float] = None,
        mean_median_test_r: Optional[float] = None,
        mean_ratio: Optional[float] = None,
        pct_pass_gates: Optional[float] = None,
    ) -> None:
        """Store parameter island."""
        if not self._client:
            raise RuntimeError("Repository not connected")

        centroid_json = json.dumps(centroid, separators=(",", ":"))
        param_spread_json = json.dumps(param_spread or {}, separators=(",", ":"))
        members_json = json.dumps(members, separators=(",", ":"))

        sql = """
        INSERT OR REPLACE INTO optimizer.islands
        (island_id, run_id, cluster_num, centroid_json, param_spread_json,
         n_members, members_json, mean_robust_score, median_robust_score,
         best_robust_score, mean_median_test_r, mean_ratio, pct_pass_gates, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """

        now = datetime.now(timezone.utc).isoformat()
        self._client.execute(
            sql,
            [
                island_id,
                run_id,
                cluster_num,
                centroid_json,
                param_spread_json,
                len(members),
                members_json,
                mean_robust_score,
                median_robust_score,
                best_robust_score,
                mean_median_test_r,
                mean_ratio,
                pct_pass_gates,
                now,
            ],
        )

    def store_champion(
        self,
        run_id: str,
        champion_id: str,
        island_id: str,
        params: Dict[str, Any],
        discovery_score: Optional[float] = None,
        median_test_r: Optional[float] = None,
        passes_gates: bool = False,
        island_size: Optional[int] = None,
        island_centroid: Optional[Dict[str, float]] = None,
    ) -> None:
        """Store island champion."""
        if not self._client:
            raise RuntimeError("Repository not connected")

        params_json = json.dumps(params, separators=(",", ":"))
        island_centroid_json = json.dumps(island_centroid or {}, separators=(",", ":"))

        sql = """
        INSERT OR REPLACE INTO optimizer.champions
        (champion_id, run_id, island_id, params_json, discovery_score,
         median_test_r, passes_gates, island_size, island_centroid_json,
         validation_status, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """

        now = datetime.now(timezone.utc).isoformat()
        self._client.execute(
            sql,
            [
                champion_id,
                run_id,
                island_id,
                params_json,
                discovery_score,
                median_test_r,
                passes_gates,
                island_size,
                island_centroid_json,
                "pending",
                now,
            ],
        )

    def store_stress_lane_result(
        self,
        run_id: str,
        result_id: str,
        champion_id: str,
        island_id: str,
        lane_name: str,
        lane_config: Dict[str, Any],
        test_r: float,
        ratio: Optional[float] = None,
        passes_gates: bool = False,
        summary: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Store stress lane validation result."""
        if not self._client:
            raise RuntimeError("Repository not connected")

        lane_config_json = json.dumps(lane_config, separators=(",", ":"))
        summary_json = json.dumps(summary or {}, separators=(",", ":"))

        sql = """
        INSERT OR REPLACE INTO optimizer.stress_lane_results
        (result_id, run_id, champion_id, island_id, lane_name, lane_config_json,
         test_r, ratio, passes_gates, summary_json, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """

        now = datetime.now(timezone.utc).isoformat()
        self._client.execute(
            sql,
            [
                result_id,
                run_id,
                champion_id,
                island_id,
                lane_name,
                lane_config_json,
                test_r,
                ratio,
                passes_gates,
                summary_json,
                now,
            ],
        )

