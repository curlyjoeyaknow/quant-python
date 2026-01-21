"""Results Repository - Data Access Layer for backtest results.

This repository manages backtest results storage and retrieval.
"""

import json
import logging
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from adapters.duckdb_writer import DuckDBWriter
from dal.base import BaseRepository

logger = logging.getLogger(__name__)


class ResultsRepository(BaseRepository):
    """Repository for backtest results in DuckDB."""

    def __init__(self):
        """Initialize results repository."""
        super().__init__()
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
        """Ensure results schema exists."""
        if not self._client:
            return

        schema_sql = """
        -- Create schema if not exists
        CREATE SCHEMA IF NOT EXISTS backtest;
        
        CREATE TABLE IF NOT EXISTS backtest.results (
            result_id TEXT PRIMARY KEY,
            run_id TEXT NOT NULL,
            result_type TEXT NOT NULL,
            artifact_path TEXT NOT NULL,
            artifact_type TEXT NOT NULL,
            fingerprint TEXT,
            schema_version TEXT,
            row_count INTEGER,
            min_ts TIMESTAMP,
            max_ts TIMESTAMP,
            metadata_json TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (run_id) REFERENCES backtest.runs(run_id)
        );

        CREATE INDEX IF NOT EXISTS idx_results_run_id ON backtest.results(run_id);
        CREATE INDEX IF NOT EXISTS idx_results_type ON backtest.results(result_type);
        """

        try:
            self._client.execute(schema_sql)
            logger.debug("Results schema ensured")
        except Exception as e:
            logger.error(f"Failed to ensure results schema: {e}")
            raise

    def store_result(
        self,
        run_id: str,
        result_type: str,
        artifact_path: str,
        artifact_type: str,
        fingerprint: Optional[str] = None,
        schema_version: Optional[str] = None,
        row_count: Optional[int] = None,
        min_ts: Optional[datetime] = None,
        max_ts: Optional[datetime] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> str:
        """Store result artifact metadata."""
        if not self._client:
            raise RuntimeError("Repository not connected")

        result_id = f"{run_id}_{result_type}"
        metadata_json = json.dumps(metadata or {}, separators=(",", ":"))

        sql = """
        INSERT OR REPLACE INTO backtest.results
        (result_id, run_id, result_type, artifact_path, artifact_type,
         fingerprint, schema_version, row_count, min_ts, max_ts, metadata_json, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """

        now = datetime.now(timezone.utc).isoformat()
        self._client.execute(
            sql,
            [
                result_id,
                run_id,
                result_type,
                artifact_path,
                artifact_type,
                fingerprint,
                schema_version,
                row_count,
                min_ts.isoformat() if min_ts else None,
                max_ts.isoformat() if max_ts else None,
                metadata_json,
                now,
            ],
        )

        return result_id

    def get_results(self, run_id: str) -> List[Dict[str, Any]]:
        """Get all results for a run."""
        if not self._client:
            raise RuntimeError("Repository not connected")

        sql = "SELECT * FROM backtest.results WHERE run_id = ? ORDER BY created_at"
        rows = self._client.query(sql, [run_id])

        results = []
        for row in rows:
            results.append(
                {
                    "result_id": row["result_id"],
                    "run_id": row["run_id"],
                    "result_type": row["result_type"],
                    "artifact_path": row["artifact_path"],
                    "artifact_type": row["artifact_type"],
                    "fingerprint": row.get("fingerprint"),
                    "schema_version": row.get("schema_version"),
                    "row_count": row.get("row_count"),
                    "min_ts": row.get("min_ts"),
                    "max_ts": row.get("max_ts"),
                    "metadata": json.loads(row.get("metadata_json") or "{}"),
                    "created_at": row.get("created_at"),
                }
            )

        return results

    def get_result(self, run_id: str, result_type: str) -> Optional[Dict[str, Any]]:
        """Get a specific result for a run."""
        if not self._client:
            raise RuntimeError("Repository not connected")

        sql = "SELECT * FROM backtest.results WHERE run_id = ? AND result_type = ?"
        rows = self._client.query(sql, [run_id, result_type])

        if not rows:
            return None

        row = rows[0]
        return {
            "result_id": row["result_id"],
            "run_id": row["run_id"],
            "result_type": row["result_type"],
            "artifact_path": row["artifact_path"],
            "artifact_type": row["artifact_type"],
            "fingerprint": row.get("fingerprint"),
            "schema_version": row.get("schema_version"),
            "row_count": row.get("row_count"),
            "min_ts": row.get("min_ts"),
            "max_ts": row.get("max_ts"),
            "metadata": json.loads(row.get("metadata_json") or "{}"),
            "created_at": row.get("created_at"),
        }

