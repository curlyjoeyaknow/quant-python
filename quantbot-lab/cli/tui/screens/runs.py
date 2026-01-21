"""Runs list screen showing detailed run information."""

from datetime import datetime
from typing import List, Dict, Any, Optional

from textual.app import ComposeResult
from textual.containers import Container, Horizontal, Vertical, ScrollableContainer
from textual.widgets import Static, DataTable, Label, Button, Input, Select
from textual.reactive import reactive

from dal.runs_repository import RunsRepository
from dal.results_repository import ResultsRepository


class RunsListScreen(Container):
    """Screen showing list of backtest runs with filtering."""
    
    def __init__(self, db_path: str):
        """Initialize runs list screen.
        
        Args:
            db_path: Path to DuckDB database
        """
        super().__init__()
        self.db_path = db_path
        self.runs_repo = RunsRepository()
        self.results_repo = ResultsRepository()
        self.selected_status: Optional[str] = None
    
    def compose(self) -> ComposeResult:
        """Compose the runs list layout."""
        yield Static("🏃 [bold cyan]Backtest Runs[/bold cyan]", classes="section-header")
        
        # Filters
        with Horizontal(id="filters-bar"):
            yield Static("Filter by status:", classes="filter-label")
            yield Button("All", id="filter-all", variant="primary")
            yield Button("Running", id="filter-running")
            yield Button("Complete", id="filter-complete")
            yield Button("Failed", id="filter-failed")
            yield Button("Refresh", id="refresh-btn", variant="success")
        
        # Runs table
        table = DataTable(id="runs-table", cursor_type="row")
        table.add_columns(
            "Run ID",
            "Status",
            "Started",
            "Completed",
            "Duration",
            "Candles",
            "Trades",
            "Return %",
            "Sharpe"
        )
        yield table
        
        # Details panel
        with ScrollableContainer(id="run-details"):
            yield Static("[dim]Select a run to view details[/dim]", id="details-content")
    
    def on_mount(self) -> None:
        """Load data when screen is mounted."""
        self.refresh_data()
    
    def on_button_pressed(self, event: Button.Pressed) -> None:
        """Handle button presses."""
        button_id = event.button.id
        
        if button_id == "filter-all":
            self.selected_status = None
            self._update_filter_buttons("filter-all")
        elif button_id == "filter-running":
            self.selected_status = "running"
            self._update_filter_buttons("filter-running")
        elif button_id == "filter-complete":
            self.selected_status = "complete"
            self._update_filter_buttons("filter-complete")
        elif button_id == "filter-failed":
            self.selected_status = "failed"
            self._update_filter_buttons("filter-failed")
        elif button_id == "refresh-btn":
            self.refresh_data()
            return
        
        self.refresh_data()
    
    def _update_filter_buttons(self, active_id: str) -> None:
        """Update filter button styles."""
        for button_id in ["filter-all", "filter-running", "filter-complete", "filter-failed"]:
            button = self.query_one(f"#{button_id}", Button)
            if button_id == active_id:
                button.variant = "primary"
            else:
                button.variant = "default"
    
    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        """Handle row selection."""
        table = event.data_table
        row_key = event.row_key
        
        # Get run_id from the first column
        run_id_cell = table.get_cell(row_key, "Run ID")
        if run_id_cell:
            self._show_run_details(str(run_id_cell))
    
    def _show_run_details(self, run_id_short: str) -> None:
        """Show detailed information for a run.
        
        Args:
            run_id_short: Shortened run ID from table
        """
        try:
            self.runs_repo.connect()
            self.results_repo.connect()
            
            # Find full run_id
            runs = self.runs_repo.list_runs(limit=1000)
            full_run_id = None
            for run in runs:
                if run.get("run_id", "").startswith(run_id_short):
                    full_run_id = run.get("run_id")
                    break
            
            if not full_run_id:
                self._update_details("Run not found")
                return
            
            # Get run details
            run = self.runs_repo.get_run(full_run_id)
            if not run:
                self._update_details("Run not found")
                return
            
            # Get results
            results = self.results_repo.get_results(full_run_id)
            
            # Format details
            details = []
            details.append(f"[bold cyan]Run Details[/bold cyan]\n")
            details.append(f"[bold]Run ID:[/bold] {run.get('run_id')}")
            details.append(f"[bold]Status:[/bold] {run.get('status')}")
            details.append(f"[bold]Spec Hash:[/bold] {run.get('spec_hash', 'N/A')}")
            
            if run.get("started_at"):
                details.append(f"[bold]Started:[/bold] {run['started_at']}")
            if run.get("completed_at"):
                details.append(f"[bold]Completed:[/bold] {run['completed_at']}")
            if run.get("failed_at"):
                details.append(f"[bold]Failed:[/bold] {run['failed_at']}")
            if run.get("error_message"):
                details.append(f"[bold red]Error:[/bold red] {run['error_message']}")
            
            # Run spec
            run_spec = run.get("run_spec", {})
            if run_spec:
                details.append(f"\n[bold cyan]Run Specification[/bold cyan]")
                if "universe" in run_spec:
                    universe = run_spec["universe"]
                    if universe.get("mints"):
                        details.append(f"[bold]Tokens:[/bold] {', '.join(universe['mints'])}")
                    if universe.get("callers"):
                        details.append(f"[bold]Callers:[/bold] {', '.join(universe['callers'])}")
                
                if "time_range" in run_spec:
                    tr = run_spec["time_range"]
                    details.append(f"[bold]Time Range:[/bold] {tr.get('start_ts')} to {tr.get('end_ts')}")
                
                if "data" in run_spec:
                    data = run_spec["data"]
                    details.append(f"[bold]Interval:[/bold] {data.get('candle_interval', 'N/A')}")
            
            # Summary metrics
            summary = run.get("summary", {})
            if summary:
                details.append(f"\n[bold cyan]Metrics Summary[/bold cyan]")
                
                if "capital" in summary:
                    capital = summary["capital"]
                    details.append(f"[bold]Initial Capital:[/bold] ${capital.get('initial', 0):,.2f}")
                    details.append(f"[bold]Final Capital:[/bold] ${capital.get('final', 0):,.2f}")
                
                if "metrics" in summary:
                    metrics = summary["metrics"]
                    for key, value in metrics.items():
                        if isinstance(value, (int, float)):
                            details.append(f"[bold]{key}:[/bold] {value:.4f}")
                        else:
                            details.append(f"[bold]{key}:[/bold] {value}")
            
            # Results artifacts
            if results:
                details.append(f"\n[bold cyan]Result Artifacts[/bold cyan]")
                for result in results:
                    details.append(f"\n[bold]{result['result_type']}[/bold]")
                    details.append(f"  Path: {result['artifact_path']}")
                    details.append(f"  Type: {result['artifact_type']}")
                    if result.get("row_count"):
                        details.append(f"  Rows: {result['row_count']:,}")
                    if result.get("fingerprint"):
                        details.append(f"  Fingerprint: {result['fingerprint'][:16]}...")
            
            self._update_details("\n".join(details))
        
        except Exception as e:
            self._update_details(f"[red]Error loading details: {e}[/red]")
        finally:
            self.runs_repo.close()
            self.results_repo.close()
    
    def _update_details(self, content: str) -> None:
        """Update details panel content."""
        details = self.query_one("#details-content", Static)
        details.update(content)
    
    def refresh_data(self) -> None:
        """Refresh runs list."""
        try:
            self.runs_repo.connect()
            
            # Get runs
            runs = self.runs_repo.list_runs(
                status=self.selected_status,
                limit=100
            )
            
            # Update table
            table = self.query_one("#runs-table", DataTable)
            table.clear()
            
            for run in runs:
                run_id = run.get("run_id", "")[:12]
                status = run.get("status", "unknown")
                started = run.get("started_at", "N/A")
                completed = run.get("completed_at", "N/A")
                
                # Format times
                if started and started != "N/A":
                    try:
                        dt = datetime.fromisoformat(started.replace("Z", "+00:00"))
                        started = dt.strftime("%Y-%m-%d %H:%M")
                    except:
                        pass
                
                if completed and completed != "N/A":
                    try:
                        dt = datetime.fromisoformat(completed.replace("Z", "+00:00"))
                        completed = dt.strftime("%Y-%m-%d %H:%M")
                    except:
                        pass
                
                # Calculate duration
                duration = "N/A"
                if run.get("started_at") and run.get("completed_at"):
                    try:
                        start = datetime.fromisoformat(run["started_at"].replace("Z", "+00:00"))
                        end = datetime.fromisoformat(run["completed_at"].replace("Z", "+00:00"))
                        delta = end - start
                        duration = f"{delta.total_seconds():.1f}s"
                    except:
                        pass
                
                # Extract metrics
                candles = "N/A"
                trades = "N/A"
                return_pct = "N/A"
                sharpe = "N/A"
                
                summary = run.get("summary", {})
                if isinstance(summary, dict):
                    if "candles_count" in summary:
                        candles = str(summary["candles_count"])
                    if "trade_count" in summary:
                        trades = str(summary["trade_count"])
                    
                    if "metrics" in summary:
                        m = summary["metrics"]
                        if "total_return" in m:
                            return_pct = f"{m['total_return']:.2f}"
                        if "sharpe_ratio" in m:
                            sharpe = f"{m['sharpe_ratio']:.2f}"
                
                # Style status
                status_styled = status
                if status == "running":
                    status_styled = f"[yellow]{status}[/yellow]"
                elif status == "complete":
                    status_styled = f"[green]{status}[/green]"
                elif status == "failed":
                    status_styled = f"[red]{status}[/red]"
                
                table.add_row(
                    run_id,
                    status_styled,
                    started,
                    completed,
                    duration,
                    candles,
                    trades,
                    return_pct,
                    sharpe
                )
        
        except Exception as e:
            self.notify(f"Error loading runs: {e}", severity="error")
        finally:
            self.runs_repo.close()

