"""CLI entry point for QuantBot Backtesting Lab."""

import typer

app = typer.Typer(
    name="backtest",
    help="QuantBot Backtesting Lab - Python-only backtesting platform",
    add_completion=False,
)


@app.command()
def run(
    from_date: str = typer.Option(..., "--from", help="Start date (YYYY-MM-DD)"),
    to_date: str = typer.Option(..., "--to", help="End date (YYYY-MM-DD)"),
    caller: str = typer.Option(None, "--caller", help="Filter by caller name"),
    token: str = typer.Option(None, "--token", help="Filter by token mint"),
    interval: str = typer.Option("5m", "--interval", help="Candle interval"),
    output_dir: str = typer.Option("./runs", "--output-dir", help="Output directory"),
):
    """Run a backtest."""
    typer.echo("Backtest command - Coming soon!")
    typer.echo(f"From: {from_date}, To: {to_date}")
    if caller:
        typer.echo(f"Caller: {caller}")
    if token:
        typer.echo(f"Token: {token}")
    typer.echo(f"Interval: {interval}")
    typer.echo(f"Output: {output_dir}")


@app.command()
def results(
    runspec_id: str = typer.Argument(None, help="RunSpec ID"),
    format: str = typer.Option("table", "--format", help="Output format"),
):
    """Query and analyze results."""
    typer.echo("Results command - Coming soon!")
    if runspec_id:
        typer.echo(f"RunSpec ID: {runspec_id}")
    typer.echo(f"Format: {format}")


@app.command()
def materialize(
    from_date: str = typer.Option(..., "--from", help="Start date (YYYY-MM-DD)"),
    to_date: str = typer.Option(..., "--to", help="End date (YYYY-MM-DD)"),
    caller: str = typer.Option(None, "--caller", help="Filter by caller name"),
    token: str = typer.Option(None, "--token", help="Filter by token mint"),
    interval: str = typer.Option("5m", "--interval", help="Candle interval"),
    output_dir: str = typer.Option("./runs", "--output-dir", help="Output directory"),
):
    """Materialize inputs without running simulation."""
    typer.echo("Materialize command - Coming soon!")
    typer.echo(f"From: {from_date}, To: {to_date}")


if __name__ == "__main__":
    app()

