"""Optimization monitor screen with live progress tracking."""

from datetime import datetime
from typing import List, Dict, Any, Optional
import time

from textual.app import ComposeResult
from textual.containers import Container, Horizontal, Vertical, ScrollableContainer, Grid
from textual.widgets import Static, DataTable, Label, Button, ProgressBar
from textual.reactive import reactive
from textual.timer import Timer

from dal.trials_repository import TrialsRepository


class PhaseProgress(Container):
    """Widget showing progress for a single optimization phase."""
    
    def __init__(self, phase_name: str, phase_id: str = ""):
        """Initialize phase progress widget.
        
        Args:
            phase_name: Name of the phase
            phase_id: ID of the phase
        """
        super().__init__(classes="phase-progress")
        self.phase_name = phase_name
        self.phase_id = phase_id
        self.status = "pending"
        self.progress = 0.0
    
    def compose(self) -> ComposeResult:
        """Compose the phase progress widget."""
        yield Static(f"[bold]{self.phase_name}[/bold]", classes="phase-name")
        yield ProgressBar(total=100, show_eta=False, id=f"progress-{self.phase_id}")
        yield Static("Pending...", id=f"status-{self.phase_id}", classes="phase-status")
    
    def update_progress(self, progress: float, status: str, message: str = "") -> None:
        """Update phase progress.
        
        Args:
            progress: Progress percentage (0-100)
            status: Status string
            message: Optional status message
        """
        self.progress = progress
        self.status = status
        
        # Update progress bar
        try:
            bar = self.query_one(f"#progress-{self.phase_id}", ProgressBar)
            bar.update(progress=progress)
        except:
            pass
        
        # Update status text
        try:
            status_widget = self.query_one(f"#status-{self.phase_id}", Static)
            status_text = f"{status}"
            if message:
                status_text += f" - {message}"
            
            # Color code status
            if status == "complete":
                status_text = f"[green]{status_text}[/green]"
            elif status == "running":
                status_text = f"[yellow]{status_text}[/yellow]"
            elif status == "failed":
                status_text = f"[red]{status_text}[/red]"
            
            status_widget.update(status_text)
        except:
            pass


class OptimizationMonitorScreen(Container):
    """Screen for monitoring optimization runs with live progress."""
    
    def __init__(self, db_path: str):
        """Initialize optimization monitor screen.
        
        Args:
            db_path: Path to DuckDB database
        """
        super().__init__()
        self.db_path = db_path
        self.trials_repo = TrialsRepository()
        self.selected_run_id: Optional[str] = None
        self.auto_refresh = True
        self.refresh_timer: Optional[Timer] = None
    
    def compose(self) -> ComposeResult:
        """Compose the optimization monitor layout."""
        yield Static("🎯 [bold cyan]Optimization Monitor[/bold cyan]", classes="section-header")
        
        # Controls
        with Horizontal(id="monitor-controls"):
            yield Button("Select Run", id="select-run-btn", variant="primary")
            yield Button("Auto Refresh: ON", id="toggle-refresh-btn", variant="success")
            yield Button("Refresh Now", id="refresh-now-btn")
            yield Static("", id="last-refresh-time")
        
        # Active runs list
        with Horizontal(id="monitor-layout"):
            # Left panel - runs list
            with Vertical(id="runs-panel"):
                yield Static("[bold]Active Optimization Runs[/bold]")
                runs_table = DataTable(id="active-runs-table", cursor_type="row")
                runs_table.add_columns("Run ID", "Phase", "Status", "Progress")
                yield runs_table
            
            # Right panel - selected run details
            with ScrollableContainer(id="run-monitor-panel"):
                yield Static("[dim]Select a run to monitor[/dim]", id="monitor-content")
        
        # Phase progress section
        yield Static("\n📈 [bold cyan]Phase Progress[/bold cyan]", id="phase-header")
        with Vertical(id="phases-container"):
            yield PhaseProgress("1. Discovery", "phase-1")
            yield PhaseProgress("2. Clustering", "phase-2")
            yield PhaseProgress("3. Champion Selection", "phase-3")
            yield PhaseProgress("4. Stress Validation", "phase-4")
            yield PhaseProgress("5. Final Selection", "phase-5")
        
        # Live metrics
        yield Static("\n📊 [bold cyan]Live Metrics[/bold cyan]", id="metrics-header")
        with Grid(id="live-metrics-grid"):
            yield Static("Trials: [bold]0[/bold]", id="metric-trials")
            yield Static("Passing: [bold]0[/bold]", id="metric-passing")
            yield Static("Islands: [bold]0[/bold]", id="metric-islands")
            yield Static("Champions: [bold]0[/bold]", id="metric-champions")
            yield Static("Best Score: [bold]N/A[/bold]", id="metric-best-score")
            yield Static("Avg Score: [bold]N/A[/bold]", id="metric-avg-score")
        
        # Recent trials
        yield Static("\n🔬 [bold cyan]Recent Trials[/bold cyan]", id="trials-header")
        trials_table = DataTable(id="recent-trials-table")
        trials_table.add_columns("Trial ID", "Score", "Test R", "Gates", "Time")
        yield trials_table
    
    def on_mount(self) -> None:
        """Start auto-refresh when mounted."""
        self.refresh_data()
        if self.auto_refresh:
            self.refresh_timer = self.set_interval(5.0, self.refresh_data)
    
    def on_unmount(self) -> None:
        """Stop auto-refresh when unmounted."""
        if self.refresh_timer:
            self.refresh_timer.stop()
    
    def on_button_pressed(self, event: Button.Pressed) -> None:
        """Handle button presses."""
        button_id = event.button.id
        
        if button_id == "toggle-refresh-btn":
            self.auto_refresh = not self.auto_refresh
            button = self.query_one("#toggle-refresh-btn", Button)
            
            if self.auto_refresh:
                button.label = "Auto Refresh: ON"
                button.variant = "success"
                if not self.refresh_timer:
                    self.refresh_timer = self.set_interval(5.0, self.refresh_data)
            else:
                button.label = "Auto Refresh: OFF"
                button.variant = "default"
                if self.refresh_timer:
                    self.refresh_timer.stop()
                    self.refresh_timer = None
        
        elif button_id == "refresh-now-btn":
            self.refresh_data()
        
        elif button_id == "select-run-btn":
            # Show run selection dialog (simplified - just refresh for now)
            self.refresh_data()
    
    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        """Handle row selection in active runs table."""
        if event.data_table.id == "active-runs-table":
            table = event.data_table
            row_key = event.row_key
            
            # Get run_id from the first column
            run_id_cell = table.get_cell(row_key, "Run ID")
            if run_id_cell:
                self.selected_run_id = str(run_id_cell)
                self.refresh_data()
    
    def refresh_data(self) -> None:
        """Refresh optimization monitor data."""
        try:
            self.trials_repo.connect()
            
            # Update last refresh time
            try:
                time_widget = self.query_one("#last-refresh-time", Static)
                time_widget.update(f"Last refresh: {datetime.now().strftime('%H:%M:%S')}")
            except:
                pass
            
            # Update active runs list
            self._update_active_runs()
            
            # If a run is selected, update its details
            if self.selected_run_id:
                self._update_run_details()
                self._update_phase_progress()
                self._update_live_metrics()
                self._update_recent_trials()
        
        except Exception as e:
            self.notify(f"Error refreshing monitor: {e}", severity="error")
        finally:
            self.trials_repo.close()
    
    def _update_active_runs(self) -> None:
        """Update active runs table."""
        try:
            table = self.query_one("#active-runs-table", DataTable)
            table.clear()
            
            # Query active optimization runs
            sql = """
            SELECT run_id, status, current_phase, created_at
            FROM optimizer.runs
            WHERE status IN ('pending', 'running')
            ORDER BY created_at DESC
            LIMIT 20
            """
            
            if self.trials_repo._client:
                rows = self.trials_repo._client.query(sql, [])
                
                for row in rows:
                    run_id = row.get("run_id", "")[:12]
                    status = row.get("status", "unknown")
                    phase = row.get("current_phase", "N/A")
                    
                    # Calculate progress based on phase
                    progress = "0%"
                    if phase:
                        phase_map = {
                            "discovery": "20%",
                            "clustering": "40%",
                            "champion_selection": "60%",
                            "stress_validation": "80%",
                            "final_selection": "100%",
                        }
                        progress = phase_map.get(phase, "0%")
                    
                    # Style status
                    status_styled = status
                    if status == "running":
                        status_styled = f"[yellow]{status}[/yellow]"
                    elif status == "complete":
                        status_styled = f"[green]{status}[/green]"
                    
                    table.add_row(run_id, phase or "N/A", status_styled, progress)
                
                # Auto-select first run if none selected
                if not self.selected_run_id and rows:
                    self.selected_run_id = rows[0].get("run_id", "")[:12]
        
        except Exception as e:
            self.notify(f"Error updating active runs: {e}", severity="warning")
    
    def _update_run_details(self) -> None:
        """Update selected run details."""
        try:
            if not self.selected_run_id:
                return
            
            # Find full run_id
            sql = "SELECT * FROM optimizer.runs WHERE run_id LIKE ?"
            
            if self.trials_repo._client:
                rows = self.trials_repo._client.query(sql, [f"{self.selected_run_id}%"])
                
                if not rows:
                    return
                
                run = rows[0]
                
                # Format details
                details = []
                details.append(f"[bold cyan]Optimization Run Details[/bold cyan]\n")
                details.append(f"[bold]Run ID:[/bold] {run.get('run_id')}")
                details.append(f"[bold]Mode:[/bold] {run.get('mode', 'N/A')}")
                details.append(f"[bold]Status:[/bold] {run.get('status', 'N/A')}")
                details.append(f"[bold]Current Phase:[/bold] {run.get('current_phase', 'N/A')}")
                details.append(f"[bold]Trials Target:[/bold] {run.get('n_trials', 0)}")
                details.append(f"[bold]Clusters:[/bold] {run.get('n_clusters', 0)}")
                details.append(f"[bold]Stress Preset:[/bold] {run.get('stress_lanes_preset', 'N/A')}")
                
                # Config
                import json
                config = json.loads(run.get('config_json', '{}'))
                if config:
                    details.append(f"\n[bold cyan]Configuration[/bold cyan]")
                    for key, value in config.items():
                        details.append(f"[bold]{key}:[/bold] {value}")
                
                # Update monitor content
                content_widget = self.query_one("#monitor-content", Static)
                content_widget.update("\n".join(details))
        
        except Exception as e:
            self.notify(f"Error updating run details: {e}", severity="warning")
    
    def _update_phase_progress(self) -> None:
        """Update phase progress indicators."""
        try:
            if not self.selected_run_id:
                return
            
            # Query phases for this run
            sql = """
            SELECT phase_id, phase_name, status, started_at, completed_at
            FROM optimizer.phases
            WHERE run_id LIKE ?
            ORDER BY started_at
            """
            
            if self.trials_repo._client:
                rows = self.trials_repo._client.query(sql, [f"{self.selected_run_id}%"])
                
                # Map phase names to widgets
                phase_map = {
                    "discovery": "phase-1",
                    "clustering": "phase-2",
                    "champion_selection": "phase-3",
                    "stress_validation": "phase-4",
                    "final_selection": "phase-5",
                }
                
                for row in rows:
                    phase_name = row.get("phase_name", "")
                    phase_widget_id = phase_map.get(phase_name)
                    
                    if not phase_widget_id:
                        continue
                    
                    status = row.get("status", "pending")
                    
                    # Calculate progress
                    progress = 0.0
                    if status == "complete":
                        progress = 100.0
                    elif status == "running":
                        # Estimate progress based on time
                        progress = 50.0
                    
                    # Update phase widget
                    try:
                        phase_widgets = self.query(PhaseProgress)
                        for widget in phase_widgets:
                            if widget.phase_id == phase_widget_id:
                                widget.update_progress(progress, status)
                    except:
                        pass
        
        except Exception as e:
            self.notify(f"Error updating phase progress: {e}", severity="warning")
    
    def _update_live_metrics(self) -> None:
        """Update live metrics display."""
        try:
            if not self.selected_run_id:
                return
            
            # Query metrics
            if self.trials_repo._client:
                # Total trials
                sql = "SELECT COUNT(*) as count FROM optimizer.trials WHERE run_id LIKE ?"
                rows = self.trials_repo._client.query(sql, [f"{self.selected_run_id}%"])
                total_trials = rows[0].get("count", 0) if rows else 0
                
                # Passing trials
                sql = "SELECT COUNT(*) as count FROM optimizer.trials WHERE run_id LIKE ? AND passes_gates = TRUE"
                rows = self.trials_repo._client.query(sql, [f"{self.selected_run_id}%"])
                passing_trials = rows[0].get("count", 0) if rows else 0
                
                # Islands
                sql = "SELECT COUNT(*) as count FROM optimizer.islands WHERE run_id LIKE ?"
                rows = self.trials_repo._client.query(sql, [f"{self.selected_run_id}%"])
                total_islands = rows[0].get("count", 0) if rows else 0
                
                # Champions
                sql = "SELECT COUNT(*) as count FROM optimizer.champions WHERE run_id LIKE ?"
                rows = self.trials_repo._client.query(sql, [f"{self.selected_run_id}%"])
                total_champions = rows[0].get("count", 0) if rows else 0
                
                # Best score
                sql = "SELECT MAX(robust_score) as max_score FROM optimizer.trials WHERE run_id LIKE ?"
                rows = self.trials_repo._client.query(sql, [f"{self.selected_run_id}%"])
                best_score = rows[0].get("max_score") if rows else None
                
                # Average score
                sql = "SELECT AVG(robust_score) as avg_score FROM optimizer.trials WHERE run_id LIKE ? AND robust_score IS NOT NULL"
                rows = self.trials_repo._client.query(sql, [f"{self.selected_run_id}%"])
                avg_score = rows[0].get("avg_score") if rows else None
                
                # Update metrics
                try:
                    self.query_one("#metric-trials", Static).update(f"Trials: [bold]{total_trials}[/bold]")
                    
                    pass_pct = (passing_trials / total_trials * 100) if total_trials > 0 else 0
                    self.query_one("#metric-passing", Static).update(
                        f"Passing: [bold]{passing_trials}[/bold] ([green]{pass_pct:.1f}%[/green])"
                    )
                    
                    self.query_one("#metric-islands", Static).update(f"Islands: [bold]{total_islands}[/bold]")
                    self.query_one("#metric-champions", Static).update(f"Champions: [bold]{total_champions}[/bold]")
                    
                    if best_score is not None:
                        self.query_one("#metric-best-score", Static).update(
                            f"Best Score: [bold green]{best_score:.4f}[/bold green]"
                        )
                    
                    if avg_score is not None:
                        self.query_one("#metric-avg-score", Static).update(
                            f"Avg Score: [bold]{avg_score:.4f}[/bold]"
                        )
                except:
                    pass
        
        except Exception as e:
            self.notify(f"Error updating live metrics: {e}", severity="warning")
    
    def _update_recent_trials(self) -> None:
        """Update recent trials table."""
        try:
            if not self.selected_run_id:
                return
            
            table = self.query_one("#recent-trials-table", DataTable)
            table.clear()
            
            # Query recent trials
            sql = """
            SELECT trial_id, robust_score, test_r, passes_gates, created_at
            FROM optimizer.trials
            WHERE run_id LIKE ?
            ORDER BY created_at DESC
            LIMIT 10
            """
            
            if self.trials_repo._client:
                rows = self.trials_repo._client.query(sql, [f"{self.selected_run_id}%"])
                
                for row in rows:
                    trial_id = row.get("trial_id", "")[:12]
                    score = row.get("robust_score", 0)
                    test_r = row.get("test_r", 0)
                    passes = row.get("passes_gates", False)
                    created = row.get("created_at", "")
                    
                    # Format time
                    time_str = "N/A"
                    if created:
                        try:
                            dt = datetime.fromisoformat(created.replace("Z", "+00:00"))
                            time_str = dt.strftime("%H:%M:%S")
                        except:
                            pass
                    
                    # Style gates
                    gates_str = "[green]✓[/green]" if passes else "[red]✗[/red]"
                    
                    # Color score
                    score_str = f"{score:.4f}" if score else "N/A"
                    if score and score > 0:
                        score_str = f"[green]{score_str}[/green]"
                    
                    table.add_row(trial_id, score_str, f"{test_r:.4f}", gates_str, time_str)
        
        except Exception as e:
            self.notify(f"Error updating recent trials: {e}", severity="warning")

