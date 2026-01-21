"""Runs Repository - Data Access Layer for backtest run metadata.

This repository manages backtest run metadata (not optimization runs,
which are handled by TrialsRepository).
"""

import json
import logging
import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from uuid import UUID

from adapters.duckdb_writer import DuckDBWriter
from dal.base import BaseRepository

logger = logging.getLogger(__name__)


class RunsRepository(BaseRepository):
    """Repository for backtest run metadata in DuckDB."""

    def __init__(self):
        """Initialize runs repository."""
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
        """Ensure runs schema exists."""
        if not self._client:
            return

        schema_sql = """
        -- Create schema if not exists
        CREATE SCHEMA IF NOT EXISTS backtest;
        
        CREATE TABLE IF NOT EXISTS backtest.runs (
            run_id TEXT PRIMARY KEY,
            run_spec_json TEXT NOT NULL,
            spec_hash TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending',
            started_at TIMESTAMP,
            completed_at TIMESTAMP,
            failed_at TIMESTAMP,
            error_message TEXT,
            summary_json TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE INDEX IF NOT EXISTS idx_runs_status ON backtest.runs(status);
        CREATE INDEX IF NOT EXISTS idx_runs_created_at ON backtest.runs(created_at);
        """

        try:
            self._client.execute(schema_sql)
            logger.debug("Runs schema ensured")
        except Exception as e:
            logger.error(f"Failed to ensure runs schema: {e}")
            raise

    def store_run(
        self,
        run_id: str,
        run_spec: Dict[str, Any],
        spec_hash: str,
        status: str = "pending",
    ) -> None:
        """Store backtest run metadata."""
        if not self._client:
            raise RuntimeError("Repository not connected")

        run_spec_json = json.dumps(run_spec, separators=(",", ":"))
        now = datetime.now(timezone.utc).isoformat()

        sql = """
        INSERT OR REPLACE INTO backtest.runs
        (run_id, run_spec_json, spec_hash, status, created_at)
        VALUES (?, ?, ?, ?, ?)
        """

        self._client.execute(sql, [run_id, run_spec_json, spec_hash, status, now])

    def get_run(self, run_id: str) -> Optional[Dict[str, Any]]:
        """Get backtest run metadata."""
        if not self._client:
            raise RuntimeError("Repository not connected")

        sql = "SELECT * FROM backtest.runs WHERE run_id = ?"
        rows = self._client.query(sql, [run_id])

        if not rows:
            return None

        row = rows[0]
        return {
            "run_id": row["run_id"],
            "run_spec": json.loads(row.get("run_spec_json") or "{}"),
            "spec_hash": row.get("spec_hash"),
            "status": row.get("status"),
            "started_at": row.get("started_at"),
            "completed_at": row.get("completed_at"),
            "failed_at": row.get("failed_at"),
            "error_message": row.get("error_message"),
            "summary": json.loads(row.get("summary_json") or "{}"),
            "created_at": row.get("created_at"),
        }

    def update_run_status(
        self,
        run_id: str,
        status: str,
        summary: Optional[Dict[str, Any]] = None,
        error_message: Optional[str] = None,
    ) -> None:
        """Update backtest run status."""
        if not self._client:
            raise RuntimeError("Repository not connected")

        now = datetime.now(timezone.utc).isoformat()
        summary_json = json.dumps(summary or {}, separators=(",", ":"))

        if status == "running":
            sql = "UPDATE backtest.runs SET status = ?, started_at = ? WHERE run_id = ?"
            self._client.execute(sql, [status, now, run_id])
        elif status == "complete":
            sql = """
            UPDATE backtest.runs
            SET status = ?, completed_at = ?, summary_json = ?
            WHERE run_id = ?
            """
            self._client.execute(sql, [status, now, summary_json, run_id])
        elif status == "failed":
            sql = """
            UPDATE backtest.runs
            SET status = ?, failed_at = ?, error_message = ?
            WHERE run_id = ?
            """
            self._client.execute(sql, [status, now, error_message, run_id])
        else:
            sql = "UPDATE backtest.runs SET status = ? WHERE run_id = ?"
            self._client.execute(sql, [status, run_id])

    def list_runs(
        self,
        status: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[Dict[str, Any]]:
        """List backtest runs."""
        if not self._client:
            raise RuntimeError("Repository not connected")

        if status:
            sql = """
            SELECT * FROM backtest.runs
            WHERE status = ?
            ORDER BY created_at DESC
            LIMIT ? OFFSET ?
            """
            rows = self._client.query(sql, [status, limit, offset])
        else:
            sql = """
            SELECT * FROM backtest.runs
            ORDER BY created_at DESC
            LIMIT ? OFFSET ?
            """
            rows = self._client.query(sql, [limit, offset])

        results = []
        for row in rows:
            results.append(
                {
                    "run_id": row["run_id"],
                    "run_spec": json.loads(row.get("run_spec_json") or "{}"),
                    "spec_hash": row.get("spec_hash"),
                    "status": row.get("status"),
                    "started_at": row.get("started_at"),
                    "completed_at": row.get("completed_at"),
                    "created_at": row.get("created_at"),
                }
            )

        return results

