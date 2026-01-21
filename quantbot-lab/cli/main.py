"""CLI entry point for QuantBot Backtesting Lab.

This module provides the command-line interface for:
- Running backtests
- Validating run folders
- Generating reports
- Listing plugins
"""

import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
from uuid import uuid4

import typer
from rich.console import Console
from rich.table import Table

import pandas as pd

from cli.pipeline import PipelineExecutor
from contracts.run_folder import validate_run_folder
from contracts.schemas import (
    DataConfig,
    RunMeta,
    RunSpec,
    TimeRange,
    Universe,
)
from features.base import FeaturePluginRegistry
from metrics.base import MetricPluginRegistry
from reports.summary import SummaryGenerator
from signals.base import SignalPluginRegistry
from simulator.execution.base import ExecutionPolicyPluginRegistry
from simulator.fills.base import FillModelPluginRegistry

# Import plugins to trigger registration
import features.plugins  # noqa: F401
import metrics.plugins  # noqa: F401
import signals.plugins  # noqa: F401
import simulator.execution.plugins  # noqa: F401
import simulator.fills.plugins  # noqa: F401

# Initialize Rich console
console = Console()

# Initialize Typer app
app = typer.Typer(
    name="quantbot",
    help="QuantBot Backtesting Lab - Python-only backtesting platform",
    add_completion=False,
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


@app.command()
def run(
    from_date: str = typer.Option(..., "--from", help="Start date (YYYY-MM-DD)"),
    to_date: str = typer.Option(..., "--to", help="End date (YYYY-MM-DD)"),
    caller: Optional[str] = typer.Option(None, "--caller", help="Filter by caller name"),
    token: Optional[str] = typer.Option(None, "--token", help="Filter by token mint"),
    interval: str = typer.Option("5m", "--interval", help="Candle interval"),
    output_dir: str = typer.Option("./runs", "--output-dir", help="Output directory"),
    seed: Optional[int] = typer.Option(None, "--seed", help="Random seed for determinism"),
):
    """Run a backtest.

    Example:
        quantbot run --from 2024-01-01 --to 2024-01-31 --token SOL --seed 42
    """
    console.print("[bold blue]QuantBot Backtesting Lab[/bold blue]")
    console.print("[green]Starting backtest...[/green]")

    try:
        # Parse dates
        start_ts = datetime.strptime(from_date, "%Y-%m-%d").replace(tzinfo=timezone.utc)
        end_ts = datetime.strptime(to_date, "%Y-%m-%d").replace(tzinfo=timezone.utc)

        # Create RunSpec
        runspec = RunSpec(
            run_meta=RunMeta(
                run_id=uuid4(),
                engine_version="1.0.0",
                seed=seed,
            ),
            universe=Universe(
                mints=[token] if token else None,
                callers=[caller] if caller else None,
            ),
            time_range=TimeRange(start_ts=start_ts, end_ts=end_ts),
            data=DataConfig(candle_interval=interval),
        )

        console.print(f"[cyan]Run ID:[/cyan] {runspec.run_meta.run_id}")
        console.print(f"[cyan]Time Range:[/cyan] {from_date} to {to_date}")
        console.print(f"[cyan]Interval:[/cyan] {interval}")
        if seed:
            console.print(f"[cyan]Seed:[/cyan] {seed}")

        # Execute pipeline
        output_path = Path(output_dir)
        executor = PipelineExecutor(runspec, output_path, console)
        results = executor.execute()

        # Display results
        console.print("\n[bold]Results Summary[/bold]")
        console.print(f"  • Candles: {results.get('candles_count', 0)}")
        console.print(f"  • Features: {results.get('feature_count', 0)}")
        console.print(f"  • Signals: {results.get('signal_count', 0)}")
        console.print(f"  • Events: {results.get('event_count', 0)}")
        console.print(f"  • Trades: {results.get('trade_count', 0)}")
        console.print(f"\n[cyan]Output:[/cyan] {results['run_folder']}")
        console.print(f"[green]Run 'quantbot report {results['run_folder']}' to view metrics[/green]")

    except Exception as e:
        console.print(f"[red]Error:[/red] {e}")
        raise typer.Exit(code=1) from e


@app.command()
def validate(
    run_folder: str = typer.Argument(..., help="Path to run folder"),
    strict: bool = typer.Option(True, "--strict/--no-strict", help="Strict validation mode"),
):
    """Validate a run folder contract.

    Example:
        quantbot validate ./runs/run_001
        quantbot validate ./runs/run_001 --no-strict
    """
    console.print("[bold blue]Validating Run Folder[/bold blue]")
    console.print(f"[cyan]Path:[/cyan] {run_folder}")
    console.print(f"[cyan]Mode:[/cyan] {'Strict' if strict else 'Non-strict'}")

    try:
        run_path = Path(run_folder)
        is_valid = validate_run_folder(run_path, strict=strict)

        if is_valid:
            console.print("\n[bold green]✓ Validation passed[/bold green]")
        else:
            console.print("\n[bold red]✗ Validation failed[/bold red]")
            raise typer.Exit(code=1)

    except Exception as e:
        console.print(f"\n[red]Error:[/red] {e}")
        raise typer.Exit(code=1) from e


@app.command()
def report(
    run_folder: str = typer.Argument(..., help="Path to run folder"),
    format: str = typer.Option("table", "--format", help="Output format (table, json)"),
):
    """Generate report from a run folder.

    Example:
        quantbot report ./runs/run_001
        quantbot report ./runs/run_001 --format json
    """
    console.print("[bold blue]Generating Report[/bold blue]")
    console.print(f"[cyan]Path:[/cyan] {run_folder}")

    try:
        run_path = Path(run_folder)
        summary_path = run_path / "summary.json"
        metrics_summary_path = run_path / "metrics" / "summary.json"

        if not summary_path.exists() and metrics_summary_path.exists():
            summary_path = metrics_summary_path

        if not summary_path.exists():
            console.print(f"[red]Error:[/red] summary.json not found in {run_folder}")
            raise typer.Exit(code=1)

        # Load summary
        generator = SummaryGenerator()
        summary = generator.load_summary(summary_path)

        if format == "json":
            # Print JSON
            console.print_json(data=summary)
        else:
            # Print table
            console.print("\n[bold]Run Metadata[/bold]")
            meta_table = Table(show_header=False)
            meta_table.add_column("Key", style="cyan")
            meta_table.add_column("Value")
            for key, value in sorted(summary.get("run_metadata", {}).items()):
                meta_table.add_row(key, str(value))
            console.print(meta_table)

            console.print("\n[bold]Capital[/bold]")
            capital_table = Table(show_header=False)
            capital_table.add_column("Key", style="cyan")
            capital_table.add_column("Value")
            for key, value in sorted(summary.get("capital", {}).items()):
                capital_table.add_row(key, str(value))
            console.print(capital_table)

            console.print("\n[bold]Metrics[/bold]")
            metrics_table = Table(show_header=True)
            metrics_table.add_column("Metric", style="cyan")
            metrics_table.add_column("Value", justify="right")
            for key, value in sorted(summary.get("metrics", {}).items()):
                metrics_table.add_row(key, str(value))
            console.print(metrics_table)

    except Exception as e:
        console.print(f"[red]Error:[/red] {e}")
        raise typer.Exit(code=1) from e


@app.command()
def list_plugins(
    plugin_type: str = typer.Argument(
        "all", help="Plugin type (feature, signal, execution, fill, metric, all)"
    ),
):
    """List available plugins.

    Example:
        quantbot list-plugins
        quantbot list-plugins feature
        quantbot list-plugins signal
    """
    console.print("[bold blue]Available Plugins[/bold blue]\n")

    if plugin_type in ["feature", "all"]:
        console.print("[bold cyan]FeaturePlugins:[/bold cyan]")
        plugins = FeaturePluginRegistry.list_plugins()
        for plugin in plugins:
            console.print(f"  • {plugin}")
        console.print()

    if plugin_type in ["signal", "all"]:
        console.print("[bold cyan]SignalPlugins:[/bold cyan]")
        plugins = SignalPluginRegistry.list_plugins()
        for plugin in plugins:
            console.print(f"  • {plugin}")
        console.print()

    if plugin_type in ["execution", "all"]:
        console.print("[bold cyan]ExecutionPolicyPlugins:[/bold cyan]")
        plugins = ExecutionPolicyPluginRegistry.list_plugins()
        for plugin in plugins:
            console.print(f"  • {plugin}")
        console.print()

    if plugin_type in ["fill", "all"]:
        console.print("[bold cyan]FillModelPlugins:[/bold cyan]")
        plugins = FillModelPluginRegistry.list_plugins()
        for plugin in plugins:
            console.print(f"  • {plugin}")
        console.print()

    if plugin_type in ["metric", "all"]:
        console.print("[bold cyan]MetricPlugins:[/bold cyan]")
        plugins = MetricPluginRegistry.list_plugins()
        for plugin in plugins:
            console.print(f"  • {plugin}")
        console.print()


@app.command()
def path_only(
    alerts_file: str = typer.Option(..., "--alerts", help="Path to alerts.parquet"),
    candles_file: str = typer.Option(..., "--candles", help="Path to candles.parquet"),
    output_file: str = typer.Option("truth_layer.parquet", "--output", help="Output file"),
    lookforward_days: Optional[int] = typer.Option(None, "--lookforward-days", help="Lookforward window (days)"),
):
    """Run path-only backtest (Truth Layer).

    Computes raw path metrics without applying any trading policy.

    Example:
        quantbot path-only --alerts alerts.parquet --candles candles.parquet --output truth.parquet
    """
    console.print("[bold blue]Truth Layer: Path-Only Backtest[/bold blue]")

    try:
        from datetime import timedelta
        from simulator.path_metrics import compute_truth_layer_from_files

        lookforward_window = timedelta(days=lookforward_days) if lookforward_days else None

        console.print(f"[green]Computing truth layer metrics...[/green]")
        console.print(f"  Alerts: {alerts_file}")
        console.print(f"  Candles: {candles_file}")
        console.print(f"  Output: {output_file}")

        metadata = compute_truth_layer_from_files(
            alerts_file=alerts_file,
            candles_file=candles_file,
            output_file=output_file,
            lookforward_window=lookforward_window,
        )

        console.print(f"[bold green]✓ Truth layer complete[/bold green]")
        console.print(f"  Rows: {metadata['row_count']}")
        console.print(f"  Fingerprint: {metadata['fingerprint'][:16]}...")

    except Exception as e:
        console.print(f"[bold red]✗ Error: {e}[/bold red]")
        raise typer.Exit(1)


@app.command()
def optimize(
    alerts_file: str = typer.Option(..., "--alerts", help="Path to alerts.parquet"),
    candles_file: str = typer.Option(..., "--candles", help="Path to candles.parquet"),
    param_space: str = typer.Option(..., "--param-space", help="Parameter space JSON"),
    n_trials: int = typer.Option(200, "--n-trials", help="Number of trials"),
    n_clusters: int = typer.Option(3, "--n-clusters", help="Number of clusters"),
    n_folds: int = typer.Option(5, "--n-folds", help="Number of validation folds"),
    stress_preset: str = typer.Option("full", "--stress-preset", help="Stress lanes preset"),
    seed: Optional[int] = typer.Option(None, "--seed", help="Random seed"),
    output_dir: str = typer.Option("./optimization", "--output-dir", help="Output directory"),
):
    """Run Parameter Island Gates optimization workflow.

    Runs the complete 5-phase optimization workflow:
    1. Discovery (random search + walk-forward validation)
    2. Clustering (form parameter islands)
    3. Champion Selection (select best from each island)
    4. Stress Validation (test across stress lanes)
    5. Final Selection (maximin winner)

    Example:
        quantbot optimize --alerts alerts.parquet --candles candles.parquet \\
                         --param-space '{"tp_mult": [1.5, 5.0], "sl_mult": [0.1, 0.5]}' \\
                         --n-trials 200 --n-clusters 3 --seed 42
    """
    console.print("[bold blue]Parameter Island Gates Workflow[/bold blue]")

    try:
        import json
        from simulator.optimization.workflow import ParameterIslandGatesWorkflow

        # Parse parameter space
        param_space_dict = json.loads(param_space)

        console.print(f"[green]Starting optimization workflow...[/green]")
        console.print(f"  Alerts: {alerts_file}")
        console.print(f"  Candles: {candles_file}")
        console.print(f"  Trials: {n_trials}")
        console.print(f"  Clusters: {n_clusters}")
        console.print(f"  Folds: {n_folds}")
        console.print(f"  Stress preset: {stress_preset}")

        # Load data
        alerts_df = pd.read_parquet(alerts_file)
        console.print(f"  Loaded {len(alerts_df)} alerts")

        # Define backtest function (placeholder - needs actual implementation)
        def backtest_fn(params, alerts_df, stress_config=None):
            # This would call the actual backtest with params
            # For now, return mock results
            return {
                "total_return_pct": 0.15,
                "sharpe_ratio": 1.5,
                "max_drawdown": 0.20,
                "win_rate": 0.55,
                "num_trades": 25,
            }

        # Create workflow
        workflow = ParameterIslandGatesWorkflow(
            param_space=param_space_dict,
            backtest_fn=backtest_fn,
            n_trials=n_trials,
            n_clusters=n_clusters,
            n_folds=n_folds,
            stress_lanes_preset=stress_preset,
            seed=seed,
        )

        # Run workflow
        summary = workflow.run(alerts_df)

        console.print(f"[bold green]✓ Optimization complete[/bold green]")
        console.print(f"  Run ID: {summary['run_id']}")
        console.print(f"  Duration: {summary['duration_seconds']:.1f}s")
        console.print(f"  Trials: {summary['n_trials']} ({summary['n_passing_gates']} pass gates)")
        console.print(f"  Islands: {summary['n_islands']}")
        console.print(f"  Champions: {summary['n_champions']}")

        if summary['winner']:
            console.print(f"[bold yellow]Winner:[/bold yellow]")
            console.print(f"  Champion: {summary['winner']['champion_id']}")
            console.print(f"  Params: {summary['winner']['params']}")
            console.print(f"  Score: {summary['winner']['discovery_score']:.4f}")

    except Exception as e:
        console.print(f"[bold red]✗ Error: {e}[/bold red]")
        raise typer.Exit(1)


@app.command()
def truth_leaderboard(
    truth_file: str = typer.Option(..., "--truth", help="Path to truth_layer.parquet"),
    sort_by: str = typer.Option("hit_2x_rate", "--sort-by", help="Metric to sort by"),
    top_n: Optional[int] = typer.Option(None, "--top-n", help="Show top N callers"),
):
    """View truth leaderboard (caller comparison).

    Example:
        quantbot truth-leaderboard --truth truth_layer.parquet --sort-by hit_2x_rate --top-n 10
    """
    console.print("[bold blue]Truth Layer Leaderboard[/bold blue]")

    try:
        import pandas as pd
        from reports.leaderboard import TruthLeaderboard

        # Load truth layer data
        truth_df = pd.read_parquet(truth_file)
        console.print(f"[green]Loaded {len(truth_df)} alerts[/green]")

        # Generate leaderboard
        leaderboard_gen = TruthLeaderboard()
        leaderboard = leaderboard_gen.generate_leaderboard(
            truth_df,
            sort_by=sort_by,
            top_n=top_n,
        )

        # Display as table
        table = Table(title="Truth Layer Leaderboard")
        for col in leaderboard.columns:
            table.add_column(col, style="cyan")

        for _, row in leaderboard.iterrows():
            table.add_row(*[str(v) for v in row])

        console.print(table)

    except Exception as e:
        console.print(f"[bold red]✗ Error: {e}[/bold red]")
        raise typer.Exit(1)


@app.command()
def compare_runs(
    run_id1: str = typer.Argument(..., help="First run ID"),
    run_id2: str = typer.Argument(..., help="Second run ID"),
    runs_dir: str = typer.Option("./runs", "--runs-dir", help="Runs directory"),
):
    """Compare two backtest runs side-by-side.

    Example:
        quantbot compare-runs run_abc123 run_def456
    """
    console.print("[bold blue]Run Comparison[/bold blue]")

    try:
        from pathlib import Path

        run1_path = Path(runs_dir) / run_id1
        run2_path = Path(runs_dir) / run_id2

        if not run1_path.exists():
            console.print(f"[bold red]✗ Run {run_id1} not found[/bold red]")
            raise typer.Exit(1)

        if not run2_path.exists():
            console.print(f"[bold red]✗ Run {run_id2} not found[/bold red]")
            raise typer.Exit(1)

        # Load summaries
        summary1_path = run1_path / "derived" / "summary.json"
        summary2_path = run2_path / "derived" / "summary.json"

        if summary1_path.exists() and summary2_path.exists():
            import json

            with open(summary1_path) as f:
                summary1 = json.load(f)
            with open(summary2_path) as f:
                summary2 = json.load(f)

            # Display comparison table
            table = Table(title=f"Comparison: {run_id1} vs {run_id2}")
            table.add_column("Metric", style="cyan")
            table.add_column(run_id1, style="green")
            table.add_column(run_id2, style="yellow")

            metrics = ["total_return", "sharpe_ratio", "max_drawdown", "win_rate", "num_trades"]
            for metric in metrics:
                val1 = summary1.get(metric, "N/A")
                val2 = summary2.get(metric, "N/A")
                table.add_row(metric, str(val1), str(val2))

            console.print(table)
        else:
            console.print("[yellow]Summary files not found, showing basic comparison[/yellow]")
            console.print(f"Run 1: {run1_path}")
            console.print(f"Run 2: {run2_path}")

    except Exception as e:
        console.print(f"[bold red]✗ Error: {e}[/bold red]")
        raise typer.Exit(1)


@app.command()
def optimize(
    from_date: str = typer.Option(..., "--from", help="Start date (YYYY-MM-DD)"),
    to_date: str = typer.Option(..., "--to", help="End date (YYYY-MM-DD)"),
    caller: Optional[str] = typer.Option(None, "--caller", help="Filter by caller name"),
    token: Optional[str] = typer.Option(None, "--token", help="Filter by token mint"),
    interval: str = typer.Option("5m", "--interval", help="Candle interval"),
    policy: str = typer.Option("FixedStop", "--policy", help="Execution policy plugin to optimize"),
    param_space: str = typer.Option(
        '{"stop_loss_pct": [0.02, 0.10], "take_profit_pct": [0.05, 0.20]}',
        "--param-space",
        help="Parameter space as JSON string",
    ),
    n_trials: int = typer.Option(200, "--n-trials", help="Number of random trials"),
    n_clusters: int = typer.Option(3, "--n-clusters", help="Number of parameter islands"),
    n_folds: int = typer.Option(5, "--n-folds", help="Number of walk-forward folds"),
    stress_preset: str = typer.Option("full", "--stress-preset", help="Stress lanes preset (minimal, standard, full)"),
    output_dir: str = typer.Option("./runs", "--output-dir", help="Output directory"),
    seed: Optional[int] = typer.Option(None, "--seed", help="Random seed for determinism"),
    db_path: str = typer.Option("./data/optimization.duckdb", "--db-path", help="DuckDB path for optimization storage"),
):
    """Run Parameter Island Gates optimization workflow.
    
    This command runs the complete 5-phase optimization workflow:
    1. Discovery: Random search with walk-forward validation
    2. Clustering: Form parameter islands using K-means
    3. Champion Selection: Select best candidate from each island
    4. Stress Validation: Test champions across stress lanes
    5. Final Selection: Identify maximin winner
    
    Example:
        quantbot optimize --from 2024-01-01 --to 2024-01-31 --policy FixedStop --n-trials 100
    """
    import json
    from typing import Dict, Tuple
    
    import pandas as pd
    
    from adapters.clickhouse_reader import ClickHouseReader
    from adapters.duckdb_reader import DuckDBReader
    from contracts.schemas import Alert, AlertFilters, TimeRange
    from dal.trials_repository import TrialsRepository
    from materializer.materializer import Materializer
    from simulator.execution.base import ExecutionPolicyPluginRegistry
    from simulator.fills.plugins.close_price_fill import ClosePriceFill
    from simulator.optimization.workflow import ParameterIslandGatesWorkflow
    from simulator.policy_backtest import PolicyBacktest
    
    console.print("[bold blue]Parameter Island Gates Optimization[/bold blue]")
    console.print("[green]Starting optimization workflow...[/green]")
    
    try:
        # Parse dates
        start_ts = datetime.strptime(from_date, "%Y-%m-%d").replace(tzinfo=timezone.utc)
        end_ts = datetime.strptime(to_date, "%Y-%m-%d").replace(tzinfo=timezone.utc)
        
        # Parse parameter space
        try:
            param_space_dict = json.loads(param_space)
            # Convert to (min, max) tuples format expected by workflow
            param_space_tuples = {}
            for key, value in param_space_dict.items():
                if isinstance(value, list) and len(value) == 2:
                    param_space_tuples[key] = (float(value[0]), float(value[1]))
                else:
                    raise ValueError(f"Parameter {key} must be [min, max] list")
        except (json.JSONDecodeError, ValueError) as e:
            console.print(f"[red]Error parsing param-space:[/red] {e}")
            raise typer.Exit(code=1) from e
        
        console.print(f"[cyan]Parameter Space:[/cyan] {param_space_tuples}")
        console.print(f"[cyan]Trials:[/cyan] {n_trials}, [cyan]Clusters:[/cyan] {n_clusters}, [cyan]Folds:[/cyan] {n_folds}")
        
        # Load data
        console.print("\n[bold]Loading data...[/bold]")
        clickhouse_reader = ClickHouseReader()
        duckdb_reader = DuckDBReader()
        
        # Materialize inputs
        materializer = Materializer(output_dir=Path(output_dir))
        
        # Get alerts
        alert_filters = AlertFilters(
            caller_name=caller,
            mint=token,
        )
        time_range = TimeRange(start_ts=start_ts, end_ts=end_ts)
        
        alerts_result = materializer.materialize_alerts(
            duckdb_reader=duckdb_reader,
            filters=alert_filters,
        )
        alerts_df = pd.read_parquet(alerts_result["file_path"])
        
        # Get candles
        tokens = alerts_df["mint"].unique().tolist() if not token else [token]
        candles_result = materializer.materialize_ohlcv(
            clickhouse_reader=clickhouse_reader,
            tokens=tokens,
            time_range=time_range,
            interval=interval,
        )
        candles_df = pd.read_parquet(candles_result["file_path"])
        
        console.print(f"[green]Loaded:[/green] {len(alerts_df)} alerts, {len(candles_df)} candles")
        
        # Create backtest function wrapper
        def create_backtest_fn(candles_df: pd.DataFrame):
            """Create backtest function for workflow."""
            def backtest_fn(params: Dict[str, float], alerts_df: pd.DataFrame, stress_config: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
                """Run backtest with given parameters.
                
                Args:
                    params: Parameter dictionary (e.g., {"stop_loss_pct": 0.05})
                    alerts_df: DataFrame with alerts
                    stress_config: Optional stress configuration
                
                Returns:
                    Dictionary with backtest results
                """
                # Get policy plugin class
                policy_class = ExecutionPolicyPluginRegistry.get(policy)
                if policy_class is None:
                    raise ValueError(f"Policy plugin '{policy}' not found")
                
                # Create execution policy with params
                execution_policy = policy_class(
                    name=policy,
                    version="1.0.0",
                    priority=1,
                    params=params,
                )
                
                # Create fill model
                fill_model = ClosePriceFill(name="ClosePriceFill", version="1.0.0")
                
                # Create policy backtest
                policy_backtest = PolicyBacktest(
                    execution_policies=[execution_policy],
                    fill_model=fill_model,
                    initial_capital=10000.0,
                    seed=seed,
                    apply_costs=stress_config is not None,  # Apply costs if stress config provided
                )
                
                # Run backtest
                alerts_list = []
                for _, row in alerts_df.iterrows():
                    try:
                        alert = Alert(
                            id=row.get("id", str(uuid4())),
                            caller_name=row.get("caller_name", "unknown"),
                            mint=row.get("mint", ""),
                            alert_timestamp=pd.to_datetime(row.get("alert_timestamp", datetime.now(timezone.utc))),
                            side=row.get("side", "buy"),
                            raw_payload=row.get("raw_payload", {}),
                        )
                        alerts_list.append(alert)
                    except Exception as e:
                        logger.warning(f"Skipping invalid alert row: {e}")
                        continue
                
                results = policy_backtest.run(
                    alerts=alerts_list,
                    candles_df=candles_df,
                )
                
                # Derive trades and compute metrics
                from metrics.trades import TradeDeriver
                events_df = results["events_df"]
                
                if events_df.empty:
                    return {
                        "total_return_pct": 0.0,
                        "sharpe_ratio": 0.0,
                        "max_drawdown": 0.0,
                        "win_rate": 0.0,
                        "num_trades": 0,
                    }
                
                # Derive trades
                deriver = TradeDeriver()
                trades_df = deriver.derive_trades(events_df)
                
                if trades_df.empty:
                    return {
                        "total_return_pct": 0.0,
                        "sharpe_ratio": 0.0,
                        "max_drawdown": 0.0,
                        "win_rate": 0.0,
                        "num_trades": 0,
                    }
                
                # Compute basic metrics
                total_pnl = trades_df["pnl"].sum() if "pnl" in trades_df.columns else 0.0
                total_return_pct = total_pnl / 10000.0  # Assuming initial capital
                num_trades = len(trades_df)
                win_rate = (trades_df["pnl"] > 0).mean() if "pnl" in trades_df.columns else 0.0
                
                # Compute max drawdown (simplified)
                cumulative_pnl = trades_df["pnl"].cumsum() if "pnl" in trades_df.columns else pd.Series([0.0])
                running_max = cumulative_pnl.expanding().max()
                drawdown = (cumulative_pnl - running_max) / (running_max + 10000.0)
                max_drawdown = abs(drawdown.min()) if len(drawdown) > 0 else 0.0
                
                # Compute Sharpe ratio (simplified)
                returns = trades_df["pnl"] / 10000.0 if "pnl" in trades_df.columns else pd.Series([0.0])
                sharpe_ratio = returns.mean() / returns.std() if returns.std() > 0 else 0.0
                
                return {
                    "total_return_pct": float(total_return_pct),
                    "sharpe_ratio": float(sharpe_ratio),
                    "max_drawdown": float(max_drawdown),
                    "win_rate": float(win_rate),
                    "num_trades": int(num_trades),
                }
            
            return backtest_fn
        
        # Create backtest function
        backtest_fn = create_backtest_fn(candles_df)
        
        # Initialize repository
        repository = TrialsRepository(db_path=db_path)
        repository.connect()
        
        # Create workflow
        workflow = ParameterIslandGatesWorkflow(
            param_space=param_space_tuples,
            backtest_fn=backtest_fn,
            n_trials=n_trials,
            n_clusters=n_clusters,
            n_folds=n_folds,
            stress_lanes_preset=stress_preset,
            seed=seed,
            repository=repository,
        )
        
        # Run workflow
        console.print("\n[bold]Running optimization workflow...[/bold]")
        summary = workflow.run(alerts_df)
        
        # Display results
        console.print("\n[bold green]Optimization Complete![/bold green]")
        console.print(f"\n[bold]Summary[/bold]")
        console.print(f"  • Run ID: {summary['run_id']}")
        console.print(f"  • Duration: {summary.get('duration_seconds', 0):.1f}s")
        console.print(f"  • Trials: {summary['n_trials']} ({summary.get('n_passing_gates', 0)} pass gates)")
        console.print(f"  • Pass Rate: {summary.get('pass_rate', 0):.1%}")
        console.print(f"  • Islands: {summary['n_islands']}")
        console.print(f"  • Champions: {summary['n_champions']}")
        
        if summary.get("winner"):
            winner = summary["winner"]
            console.print(f"\n[bold green]Winner[/bold green]")
            console.print(f"  • Champion ID: {winner['champion_id']}")
            console.print(f"  • Island ID: {winner['island_id']}")
            console.print(f"  • Parameters: {winner['params']}")
            console.print(f"  • Discovery Score: {winner.get('discovery_score', 0):.4f}")
            console.print(f"  • Passes Gates: {winner.get('passes_gates', False)}")
        
        console.print(f"\n[cyan]Results stored in:[/cyan] {db_path}")
        
    except Exception as e:
        console.print(f"[red]Error:[/red] {e}")
        logger.exception("Optimization failed")
        raise typer.Exit(code=1) from e


@app.command()
def dashboard(
    db_path: str = typer.Option("./data/alerts.duckdb", "--db-path", help="Path to DuckDB database"),
):
    """Launch interactive TUI dashboard.
    
    The dashboard provides:
    - Overview of recent runs and optimizations
    - Leaderboard for optimization results
    - Live progress monitoring
    - Detailed metrics and visualizations
    
    Example:
        quantbot dashboard
        quantbot dashboard --db-path ./data/optimization.duckdb
    """
    try:
        from cli.tui.app import run_tui
        
        console.print("[bold blue]Launching QuantBot Dashboard...[/bold blue]")
        run_tui(db_path=db_path)
    
    except ImportError as e:
        console.print("[red]Error:[/red] TUI dependencies not installed")
        console.print("Install with: pip install textual plotext")
        raise typer.Exit(code=1) from e
    except Exception as e:
        console.print(f"[red]Error launching dashboard:[/red] {e}")
        raise typer.Exit(code=1) from e


@app.command()
def version():
    """Show version information."""
    console.print("[bold blue]QuantBot Backtesting Lab[/bold blue]")
    console.print("Version: 1.0.0")
    console.print("Engine: Python-only backtesting platform")
    console.print("Status: Phase 3 (Parameter Island Gates) complete")


if __name__ == "__main__":
    app()
