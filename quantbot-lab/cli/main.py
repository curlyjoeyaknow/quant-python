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
            for key, value in summary.get("run_metadata", {}).items():
                meta_table.add_row(key, str(value))
            console.print(meta_table)

            console.print("\n[bold]Capital[/bold]")
            capital_table = Table(show_header=False)
            capital_table.add_column("Key", style="cyan")
            capital_table.add_column("Value")
            for key, value in summary.get("capital", {}).items():
                capital_table.add_row(key, str(value))
            console.print(capital_table)

            console.print("\n[bold]Metrics[/bold]")
            metrics_table = Table(show_header=True)
            metrics_table.add_column("Metric", style="cyan")
            metrics_table.add_column("Value", justify="right")
            for key, value in summary.get("metrics", {}).items():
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
def version():
    """Show version information."""
    console.print("[bold blue]QuantBot Backtesting Lab[/bold blue]")
    console.print("Version: 1.0.0")
    console.print("Engine: Python-only backtesting platform")
    console.print("Status: Phase 8 (CLI) in progress")


if __name__ == "__main__":
    app()
