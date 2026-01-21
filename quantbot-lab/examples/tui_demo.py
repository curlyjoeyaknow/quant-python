#!/usr/bin/env python3
"""Demo script to populate sample data for TUI testing.

This script creates sample backtest runs and optimization trials
in the database so you can test the TUI with realistic data.

Usage:
    python examples/tui_demo.py
    
Then launch the TUI:
    quantbot dashboard
"""

import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

from dal.runs_repository import RunsRepository
from dal.trials_repository import TrialsRepository


def create_sample_runs(repo: RunsRepository, count: int = 10) -> None:
    """Create sample backtest runs.
    
    Args:
        repo: RunsRepository instance
        count: Number of sample runs to create
    """
    print(f"Creating {count} sample backtest runs...")
    
    statuses = ["complete", "running", "failed", "pending"]
    tokens = ["SOL", "BTC", "ETH", "USDC"]
    
    for i in range(count):
        run_id = str(uuid4())
        
        # Random status
        status = random.choice(statuses)
        
        # Random time range
        days_ago = random.randint(1, 30)
        start_time = datetime.now(timezone.utc) - timedelta(days=days_ago)
        end_time = start_time + timedelta(hours=random.randint(1, 24))
        
        # Create run spec
        run_spec = {
            "run_meta": {
                "run_id": run_id,
                "engine_version": "1.0.0",
                "seed": random.randint(1, 10000),
            },
            "universe": {
                "mints": [random.choice(tokens)],
                "callers": None,
            },
            "time_range": {
                "start_ts": start_time.isoformat(),
                "end_ts": end_time.isoformat(),
            },
            "data": {
                "candle_interval": "5m",
            },
        }
        
        # Create spec hash
        spec_hash = f"hash_{run_id[:8]}"
        
        # Store run
        repo.store_run(run_id, run_spec, spec_hash, status)
        
        # Update status with timestamps
        if status == "running":
            repo.update_run_status(run_id, "running")
        elif status == "complete":
            # Create summary
            summary = {
                "candles_count": random.randint(1000, 10000),
                "trade_count": random.randint(10, 100),
                "metrics": {
                    "total_return": random.uniform(-0.2, 0.5),
                    "sharpe_ratio": random.uniform(-1.0, 3.0),
                    "max_drawdown": random.uniform(0.05, 0.3),
                    "win_rate": random.uniform(0.3, 0.7),
                },
                "capital": {
                    "initial": 10000.0,
                    "final": 10000.0 * (1 + random.uniform(-0.2, 0.5)),
                },
            }
            repo.update_run_status(run_id, "complete", summary=summary)
        elif status == "failed":
            repo.update_run_status(
                run_id, "failed", error_message="Sample error for testing"
            )
    
    print(f"✓ Created {count} sample runs")


def create_sample_optimization(repo: TrialsRepository, count: int = 5) -> None:
    """Create sample optimization runs with trials.
    
    Args:
        repo: TrialsRepository instance
        count: Number of optimization runs to create
    """
    print(f"Creating {count} sample optimization runs...")
    
    for i in range(count):
        run_id = str(uuid4())
        
        # Create optimization run
        config = {
            "param_space": {
                "stop_loss_pct": [0.02, 0.10],
                "take_profit_pct": [0.05, 0.20],
            }
        }
        
        status = random.choice(["complete", "running", "pending"])
        
        repo.store_optimization_run(
            run_id=run_id,
            mode="island-gates",
            config=config,
            n_trials=200,
            n_clusters=3,
            stress_lanes_preset="full",
        )
        
        # Update status
        if status == "running":
            current_phase = random.choice([
                "discovery",
                "clustering",
                "champion_selection",
                "stress_validation",
                "final_selection",
            ])
            repo.update_run_status(run_id, "running", current_phase)
        elif status == "complete":
            repo.update_run_status(run_id, "complete")
        
        # Create sample trials
        n_trials = random.randint(50, 200)
        print(f"  Creating {n_trials} trials for run {i+1}...")
        
        for j in range(n_trials):
            trial_id = f"{run_id[:8]}_trial_{j}"
            
            # Random parameters
            params = {
                "stop_loss_pct": random.uniform(0.02, 0.10),
                "take_profit_pct": random.uniform(0.05, 0.20),
            }
            
            # Random metrics
            train_r = random.uniform(-0.1, 0.3)
            test_r = random.uniform(-0.1, 0.3)
            median_test_r = test_r * random.uniform(0.8, 1.2)
            robust_score = (train_r + test_r) / 2
            ratio = test_r / train_r if train_r > 0 else 0
            
            # Random gate status
            passes_gates = random.random() > 0.7  # 30% pass rate
            gate_failures = [] if passes_gates else ["ratio_too_low", "test_r_negative"]
            
            repo.store_trial(
                trial_id=trial_id,
                run_id=run_id,
                params=params,
                train_r=train_r,
                test_r=test_r,
                median_test_r=median_test_r,
                robust_score=robust_score,
                pessimistic_r=min(train_r, test_r),
                ratio=ratio,
                passes_gates=passes_gates,
                gate_failures=gate_failures,
                median_dd_pre2x=random.uniform(0.05, 0.2),
                p75_dd_pre2x=random.uniform(0.1, 0.3),
                hit2x_pct=random.uniform(20, 80),
            )
        
        # Create sample islands (for completed runs)
        if status == "complete":
            n_islands = 3
            print(f"  Creating {n_islands} islands...")
            
            for k in range(n_islands):
                island_id = f"{run_id[:8]}_island_{k}"
                
                centroid = {
                    "stop_loss_pct": random.uniform(0.02, 0.10),
                    "take_profit_pct": random.uniform(0.05, 0.20),
                }
                
                # Store island (using direct SQL since no store_island method)
                if repo._client:
                    sql = """
                    INSERT OR REPLACE INTO optimizer.islands
                    (island_id, run_id, cluster_num, centroid_json, n_members,
                     mean_robust_score, median_robust_score, best_robust_score,
                     mean_median_test_r, mean_ratio, pct_pass_gates)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """
                    
                    repo._client.execute(
                        sql,
                        [
                            island_id,
                            run_id,
                            k,
                            json.dumps(centroid),
                            random.randint(10, 50),
                            random.uniform(0.05, 0.15),
                            random.uniform(0.05, 0.15),
                            random.uniform(0.1, 0.2),
                            random.uniform(0.05, 0.15),
                            random.uniform(0.5, 1.5),
                            random.uniform(0.2, 0.5),
                        ],
                    )
                
                # Create champion for this island
                champion_id = f"{island_id}_champion"
                
                if repo._client:
                    sql = """
                    INSERT OR REPLACE INTO optimizer.champions
                    (champion_id, run_id, island_id, params_json, discovery_score,
                     median_test_r, passes_gates, island_size, validation_status)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """
                    
                    repo._client.execute(
                        sql,
                        [
                            champion_id,
                            run_id,
                            island_id,
                            json.dumps(centroid),
                            random.uniform(0.1, 0.2),
                            random.uniform(0.05, 0.15),
                            random.random() > 0.5,
                            random.randint(10, 50),
                            "complete",
                        ],
                    )
    
    print(f"✓ Created {count} optimization runs with trials and islands")


def main():
    """Main demo script."""
    print("=" * 60)
    print("QuantBot Lab TUI Demo Data Generator")
    print("=" * 60)
    print()
    
    # Initialize repositories
    runs_repo = RunsRepository()
    trials_repo = TrialsRepository()
    
    try:
        # Connect to database
        print("Connecting to database...")
        runs_repo.connect()
        trials_repo.connect()
        print("✓ Connected")
        print()
        
        # Create sample data
        create_sample_runs(runs_repo, count=15)
        print()
        create_sample_optimization(trials_repo, count=5)
        print()
        
        print("=" * 60)
        print("✓ Demo data created successfully!")
        print("=" * 60)
        print()
        print("Next steps:")
        print("1. Launch the TUI: quantbot dashboard")
        print("2. Press 'd' for Dashboard")
        print("3. Press 'r' for Runs List")
        print("4. Press 'l' for Leaderboard")
        print("5. Press 'o' for Optimization Monitor")
        print()
        print("Enjoy exploring the TUI!")
        
    except Exception as e:
        print(f"✗ Error: {e}")
        raise
    
    finally:
        # Clean up
        runs_repo.close()
        trials_repo.close()


if __name__ == "__main__":
    main()

