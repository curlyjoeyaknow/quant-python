"""Dashboard screen showing overview of recent activity."""

from datetime import datetime, timezone
from typing import List, Dict, Any

from textual.app import ComposeResult
from textual.containers import Container, Grid, Horizontal, Vertical
from textual.widgets import Static, DataTable, Label, ProgressBar
from textual.reactive import reactive

from dal.runs_repository import RunsRepository
from dal.trials_repository import TrialsRepository


class MetricCard(Static):
    """A card displaying a single metric."""
    
    def __init__(self, label: str, value: str, classes: str = ""):
        """Initialize metric card.
        
        Args:
            label: Metric label
            value: Metric value
            classes: CSS classes
        """
        super().__init__(classes=f"metric-card {classes}")
        self.label_text = label
        self.value_text = value
    
    def compose(self) -> ComposeResult:
        """Compose the metric card."""
        yield Label(self.label_text, classes="metric-label")
        yield Label(self.value_text, classes="metric-value")


class DashboardScreen(Container):
    """Dashboard screen showing system overview."""
    
    def __init__(self, db_path: str):
        """Initialize dashboard screen.
        
        Args:
            db_path: Path to DuckDB database
        """
        super().__init__()
        self.db_path = db_path
        self.runs_repo = RunsRepository()
        self.trials_repo = TrialsRepository()
    
    def compose(self) -> ComposeResult:
        """Compose the dashboard layout."""
        yield Static("📊 [bold cyan]System Overview[/bold cyan]", classes="section-header")
        
        # Metrics grid
        with Grid(id="metrics-grid"):
            yield MetricCard("Total Runs", "0", "metric-total-runs")
            yield MetricCard("Running", "0", "metric-running")
            yield MetricCard("Completed", "0", "metric-completed")
            yield MetricCard("Failed", "0", "metric-failed")
        
        yield Static("\n🏃 [bold cyan]Recent Runs[/bold cyan]", classes="section-header")
        
        # Recent runs table
        table = DataTable(id="recent-runs-table")
        table.add_columns("Run ID", "Status", "Started", "Duration", "Metrics")
        yield table
        
        yield Static("\n🎯 [bold cyan]Recent Optimizations[/bold cyan]", classes="section-header")
        
        # Recent optimizations table
        opt_table = DataTable(id="recent-opt-table")
        opt_table.add_columns("Run ID", "Phase", "Trials", "Champions", "Status")
        yield opt_table
    
    def on_mount(self) -> None:
        """Load data when screen is mounted."""
        self.refresh_data()
    
    def refresh_data(self) -> None:
        """Refresh dashboard data."""
        try:
            # Connect to repositories
            self.runs_repo.connect()
            self.trials_repo.connect()
            
            # Update metrics
            self._update_metrics()
            
            # Update recent runs
            self._update_recent_runs()
            
            # Update recent optimizations
            self._update_recent_optimizations()
            
        except Exception as e:
            self.notify(f"Error loading data: {e}", severity="error")
        finally:
            self.runs_repo.close()
            self.trials_repo.close()
    
    def _update_metrics(self) -> None:
        """Update metric cards."""
        try:
            runs = self.runs_repo.list_runs(limit=1000)
            
            total = len(runs)
            running = sum(1 for r in runs if r.get("status") == "running")
            completed = sum(1 for r in runs if r.get("status") == "complete")
            failed = sum(1 for r in runs if r.get("status") == "failed")
            
            # Update metric cards
            metrics = {
                "metric-total-runs": str(total),
                "metric-running": str(running),
                "metric-completed": str(completed),
                "metric-failed": str(failed),
            }
            
            for class_name, value in metrics.items():
                cards = self.query(f".{class_name}")
                for card in cards:
                    if isinstance(card, MetricCard):
                        value_label = card.query_one(".metric-value", Label)
                        value_label.update(value)
        
        except Exception as e:
            self.notify(f"Error updating metrics: {e}", severity="warning")
    
    def _update_recent_runs(self) -> None:
        """Update recent runs table."""
        try:
            table = self.query_one("#recent-runs-table", DataTable)
            table.clear()
            
            runs = self.runs_repo.list_runs(limit=10)
            
            for run in runs:
                run_id = run.get("run_id", "")[:12]
                status = run.get("status", "unknown")
                started = run.get("started_at", "N/A")
                
                # Format started time
                if started and started != "N/A":
                    try:
                        dt = datetime.fromisoformat(started.replace("Z", "+00:00"))
                        started = dt.strftime("%Y-%m-%d %H:%M")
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
                
                # Get metrics summary
                metrics = "N/A"
                summary = run.get("summary", {})
                if isinstance(summary, dict):
                    if "metrics" in summary:
                        m = summary["metrics"]
                        if "total_return" in m:
                            metrics = f"Return: {m['total_return']:.2%}"
                
                # Style status
                status_styled = status
                if status == "running":
                    status_styled = f"[yellow]{status}[/yellow]"
                elif status == "complete":
                    status_styled = f"[green]{status}[/green]"
                elif status == "failed":
                    status_styled = f"[red]{status}[/red]"
                
                table.add_row(run_id, status_styled, started, duration, metrics)
        
        except Exception as e:
            self.notify(f"Error updating runs table: {e}", severity="warning")
    
    def _update_recent_optimizations(self) -> None:
        """Update recent optimizations table."""
        try:
            table = self.query_one("#recent-opt-table", DataTable)
            table.clear()
            
            # Get recent optimization runs
            self.trials_repo.connect()
            
            # Query recent optimization runs
            sql = """
            SELECT run_id, status, current_phase, n_trials, n_clusters, created_at
            FROM optimizer.runs
            ORDER BY created_at DESC
            LIMIT 10
            """
            
            if self.trials_repo._client:
                rows = self.trials_repo._client.query(sql, [])
                
                for row in rows:
                    run_id = row.get("run_id", "")[:12]
                    status = row.get("status", "unknown")
                    phase = row.get("current_phase", "N/A")
                    n_trials = row.get("n_trials", 0)
                    n_clusters = row.get("n_clusters", 0)
                    
                    # Get champion count
                    champion_sql = "SELECT COUNT(*) as count FROM optimizer.champions WHERE run_id = ?"
                    champion_rows = self.trials_repo._client.query(champion_sql, [row.get("run_id")])
                    n_champions = champion_rows[0].get("count", 0) if champion_rows else 0
                    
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
                        phase or "N/A",
                        str(n_trials),
                        str(n_champions),
                        status_styled
                    )
        
        except Exception as e:
            self.notify(f"Error updating optimizations table: {e}", severity="warning")
        finally:
            self.trials_repo.close()

