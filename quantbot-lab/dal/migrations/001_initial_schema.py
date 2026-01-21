"""Initial schema migration.

This migration creates the initial database schemas for:
- optimizer (optimization runs, trials, islands, champions, stress lanes)
- backtest (runs, results)
"""

version = 1
name = "initial_schema"


def up(client):
    """Apply initial schema migration."""
    sql = """
    -- Optimization runs schema
    CREATE SCHEMA IF NOT EXISTS optimizer;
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

    -- Trial results schema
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

    -- Parameter islands schema
    CREATE TABLE IF NOT EXISTS optimizer.islands (
        island_id TEXT PRIMARY KEY,
        run_id TEXT NOT NULL,
        cluster_num INTEGER NOT NULL,
        centroid_json TEXT NOT NULL,
        members_json TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (run_id) REFERENCES optimizer.runs(run_id)
    );

    -- Island champions schema
    CREATE TABLE IF NOT EXISTS optimizer.champions (
        champion_id TEXT PRIMARY KEY,
        run_id TEXT NOT NULL,
        island_id TEXT NOT NULL,
        params_json TEXT NOT NULL,
        discovery_score DOUBLE,
        validation_score DOUBLE,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (run_id) REFERENCES optimizer.runs(run_id),
        FOREIGN KEY (island_id) REFERENCES optimizer.islands(island_id)
    );

    -- Stress lane results schema
    CREATE TABLE IF NOT EXISTS optimizer.stress_lane_results (
        result_id TEXT PRIMARY KEY,
        champion_id TEXT NOT NULL,
        lane_name TEXT NOT NULL,
        lane_config_json TEXT NOT NULL,
        metrics_json TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (champion_id) REFERENCES optimizer.champions(champion_id)
    );

    -- Backtest runs schema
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

    -- Backtest results schema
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

    -- Create indexes
    CREATE INDEX IF NOT EXISTS idx_trials_run_id ON optimizer.trials(run_id);
    CREATE INDEX IF NOT EXISTS idx_trials_passes_gates ON optimizer.trials(passes_gates);
    CREATE INDEX IF NOT EXISTS idx_islands_run_id ON optimizer.islands(run_id);
    CREATE INDEX IF NOT EXISTS idx_champions_run_id ON optimizer.champions(run_id);
    CREATE INDEX IF NOT EXISTS idx_champions_island_id ON optimizer.champions(island_id);
    CREATE INDEX IF NOT EXISTS idx_stress_lane_results_champion_id ON optimizer.stress_lane_results(champion_id);
    CREATE INDEX IF NOT EXISTS idx_runs_status ON backtest.runs(status);
    CREATE INDEX IF NOT EXISTS idx_runs_created_at ON backtest.runs(created_at);
    CREATE INDEX IF NOT EXISTS idx_results_run_id ON backtest.results(run_id);
    CREATE INDEX IF NOT EXISTS idx_results_type ON backtest.results(result_type);
    """
    client.execute(sql)


def down(client):
    """Rollback initial schema migration."""
    sql = """
    DROP TABLE IF EXISTS optimizer.stress_lane_results;
    DROP TABLE IF EXISTS optimizer.champions;
    DROP TABLE IF EXISTS optimizer.islands;
    DROP TABLE IF EXISTS optimizer.trials;
    DROP TABLE IF EXISTS optimizer.runs;
    DROP SCHEMA IF EXISTS optimizer;

    DROP TABLE IF EXISTS backtest.results;
    DROP TABLE IF EXISTS backtest.runs;
    DROP SCHEMA IF EXISTS backtest;
    """
    client.execute(sql)

