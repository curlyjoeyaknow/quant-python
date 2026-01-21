"""Leaderboard screen showing optimization results ranking."""

from datetime import datetime
from typing import List, Dict, Any, Optional

from textual.app import ComposeResult
from textual.containers import Container, Horizontal, Vertical, ScrollableContainer
from textual.widgets import Static, DataTable, Label, Button, ProgressBar
from textual.reactive import reactive

from dal.trials_repository import TrialsRepository


class LeaderboardScreen(Container):
    """Screen showing optimization leaderboard."""
    
    def __init__(self, db_path: str):
        """Initialize leaderboard screen.
        
        Args:
            db_path: Path to DuckDB database
        """
        super().__init__()
        self.db_path = db_path
        self.trials_repo = TrialsRepository()
        self.sort_by = "robust_score"
        self.show_only_passing = False
    
    def compose(self) -> ComposeResult:
        """Compose the leaderboard layout."""
        yield Static("🏆 [bold cyan]Optimization Leaderboard[/bold cyan]", classes="section-header")
        
        # Controls
        with Horizontal(id="leaderboard-controls"):
            yield Static("Sort by:", classes="control-label")
            yield Button("Robust Score", id="sort-robust", variant="primary")
            yield Button("Test Return", id="sort-test-r")
            yield Button("Sharpe", id="sort-sharpe")
            yield Button("Win Rate", id="sort-win-rate")
            yield Button("Toggle Passing Only", id="toggle-passing")
            yield Button("Refresh", id="refresh-btn", variant="success")
        
        # Champions table
        yield Static("\n🥇 [bold]Top Champions[/bold]")
        champions_table = DataTable(id="champions-table", cursor_type="row")
        champions_table.add_columns(
            "Rank",
            "Champion ID",
            "Island",
            "Score",
            "Test R",
            "Gates",
            "Parameters"
        )
        yield champions_table
        
        # Trials table
        yield Static("\n📊 [bold]Top Trials[/bold]")
        trials_table = DataTable(id="trials-table", cursor_type="row")
        trials_table.add_columns(
            "Rank",
            "Trial ID",
            "Robust Score",
            "Test R",
            "Train R",
            "Ratio",
            "Gates",
            "Parameters"
        )
        yield trials_table
        
        # Details panel
        with ScrollableContainer(id="leaderboard-details"):
            yield Static("[dim]Select a champion or trial to view details[/dim]", id="details-content")
    
    def on_mount(self) -> None:
        """Load data when screen is mounted."""
        self.refresh_data()
    
    def on_button_pressed(self, event: Button.Pressed) -> None:
        """Handle button presses."""
        button_id = event.button.id
        
        if button_id == "sort-robust":
            self.sort_by = "robust_score"
            self._update_sort_buttons("sort-robust")
        elif button_id == "sort-test-r":
            self.sort_by = "test_r"
            self._update_sort_buttons("sort-test-r")
        elif button_id == "sort-sharpe":
            self.sort_by = "sharpe_ratio"
            self._update_sort_buttons("sort-sharpe")
        elif button_id == "sort-win-rate":
            self.sort_by = "win_rate"
            self._update_sort_buttons("sort-win-rate")
        elif button_id == "toggle-passing":
            self.show_only_passing = not self.show_only_passing
            button = self.query_one("#toggle-passing", Button)
            button.variant = "primary" if self.show_only_passing else "default"
        elif button_id == "refresh-btn":
            self.refresh_data()
            return
        
        self.refresh_data()
    
    def _update_sort_buttons(self, active_id: str) -> None:
        """Update sort button styles."""
        for button_id in ["sort-robust", "sort-test-r", "sort-sharpe", "sort-win-rate"]:
            button = self.query_one(f"#{button_id}", Button)
            if button_id == active_id:
                button.variant = "primary"
            else:
                button.variant = "default"
    
    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        """Handle row selection."""
        table = event.data_table
        row_key = event.row_key
        
        if table.id == "champions-table":
            # Get champion_id from the second column
            champion_id_cell = table.get_cell(row_key, "Champion ID")
            if champion_id_cell:
                self._show_champion_details(str(champion_id_cell))
        elif table.id == "trials-table":
            # Get trial_id from the second column
            trial_id_cell = table.get_cell(row_key, "Trial ID")
            if trial_id_cell:
                self._show_trial_details(str(trial_id_cell))
    
    def _show_champion_details(self, champion_id_short: str) -> None:
        """Show detailed information for a champion.
        
        Args:
            champion_id_short: Shortened champion ID from table
        """
        try:
            self.trials_repo.connect()
            
            # Query champion details
            sql = """
            SELECT c.*, i.centroid_json, i.n_members, i.mean_robust_score
            FROM optimizer.champions c
            LEFT JOIN optimizer.islands i ON c.island_id = i.island_id
            WHERE c.champion_id LIKE ?
            """
            
            if self.trials_repo._client:
                rows = self.trials_repo._client.query(sql, [f"{champion_id_short}%"])
                
                if not rows:
                    self._update_details("Champion not found")
                    return
                
                champion = rows[0]
                
                # Format details
                details = []
                details.append(f"[bold cyan]Champion Details[/bold cyan]\n")
                details.append(f"[bold]Champion ID:[/bold] {champion.get('champion_id')}")
                details.append(f"[bold]Island ID:[/bold] {champion.get('island_id')}")
                details.append(f"[bold]Run ID:[/bold] {champion.get('run_id')}")
                details.append(f"[bold]Phase:[/bold] {champion.get('phase_id', 'N/A')}")
                
                # Scores
                details.append(f"\n[bold cyan]Performance Metrics[/bold cyan]")
                details.append(f"[bold]Discovery Score:[/bold] {champion.get('discovery_score', 0):.4f}")
                details.append(f"[bold]Median Test R:[/bold] {champion.get('median_test_r', 0):.4f}")
                
                passes = champion.get('passes_gates', False)
                status = "[green]PASS[/green]" if passes else "[red]FAIL[/red]"
                details.append(f"[bold]Gates Status:[/bold] {status}")
                
                details.append(f"[bold]Validation Status:[/bold] {champion.get('validation_status', 'N/A')}")
                
                # Parameters
                import json
                params = json.loads(champion.get('params_json', '{}'))
                if params:
                    details.append(f"\n[bold cyan]Parameters[/bold cyan]")
                    for key, value in params.items():
                        if isinstance(value, float):
                            details.append(f"[bold]{key}:[/bold] {value:.6f}")
                        else:
                            details.append(f"[bold]{key}:[/bold] {value}")
                
                # Island info
                details.append(f"\n[bold cyan]Island Information[/bold cyan]")
                details.append(f"[bold]Island Size:[/bold] {champion.get('n_members', 'N/A')}")
                details.append(f"[bold]Island Mean Score:[/bold] {champion.get('mean_robust_score', 0):.4f}")
                
                # Stress lane results
                stress_sql = """
                SELECT lane_name, test_r, passes_gates
                FROM optimizer.stress_lane_results
                WHERE champion_id = ?
                ORDER BY lane_name
                """
                stress_rows = self.trials_repo._client.query(stress_sql, [champion.get('champion_id')])
                
                if stress_rows:
                    details.append(f"\n[bold cyan]Stress Lane Results[/bold cyan]")
                    for stress in stress_rows:
                        lane = stress.get('lane_name', 'unknown')
                        test_r = stress.get('test_r', 0)
                        passes = stress.get('passes_gates', False)
                        status = "[green]✓[/green]" if passes else "[red]✗[/red]"
                        details.append(f"{status} [bold]{lane}:[/bold] {test_r:.4f}")
                
                self._update_details("\n".join(details))
        
        except Exception as e:
            self._update_details(f"[red]Error loading champion details: {e}[/red]")
        finally:
            self.trials_repo.close()
    
    def _show_trial_details(self, trial_id_short: str) -> None:
        """Show detailed information for a trial.
        
        Args:
            trial_id_short: Shortened trial ID from table
        """
        try:
            self.trials_repo.connect()
            
            # Query trial details
            sql = "SELECT * FROM optimizer.trials WHERE trial_id LIKE ?"
            
            if self.trials_repo._client:
                rows = self.trials_repo._client.query(sql, [f"{trial_id_short}%"])
                
                if not rows:
                    self._update_details("Trial not found")
                    return
                
                trial = rows[0]
                
                # Format details
                details = []
                details.append(f"[bold cyan]Trial Details[/bold cyan]\n")
                details.append(f"[bold]Trial ID:[/bold] {trial.get('trial_id')}")
                details.append(f"[bold]Run ID:[/bold] {trial.get('run_id')}")
                
                # Scores
                details.append(f"\n[bold cyan]Performance Metrics[/bold cyan]")
                details.append(f"[bold]Robust Score:[/bold] {trial.get('robust_score', 0):.4f}")
                details.append(f"[bold]Train R:[/bold] {trial.get('train_r', 0):.4f}")
                details.append(f"[bold]Test R:[/bold] {trial.get('test_r', 0):.4f}")
                details.append(f"[bold]Median Test R:[/bold] {trial.get('median_test_r', 0):.4f}")
                details.append(f"[bold]Pessimistic R:[/bold] {trial.get('pessimistic_r', 0):.4f}")
                details.append(f"[bold]Ratio:[/bold] {trial.get('ratio', 0):.4f}")
                
                passes = trial.get('passes_gates', False)
                status = "[green]PASS[/green]" if passes else "[red]FAIL[/red]"
                details.append(f"[bold]Gates Status:[/bold] {status}")
                
                # Gate failures
                import json
                gate_failures = json.loads(trial.get('gate_failures_json', '[]'))
                if gate_failures:
                    details.append(f"\n[bold red]Gate Failures[/bold red]")
                    for failure in gate_failures:
                        details.append(f"  • {failure}")
                
                # Risk metrics
                details.append(f"\n[bold cyan]Risk Metrics[/bold cyan]")
                details.append(f"[bold]Median DD Pre-2x:[/bold] {trial.get('median_dd_pre2x', 0):.4f}")
                details.append(f"[bold]P75 DD Pre-2x:[/bold] {trial.get('p75_dd_pre2x', 0):.4f}")
                details.append(f"[bold]Hit 2x %:[/bold] {trial.get('hit2x_pct', 0):.2f}%")
                
                # Parameters
                params = json.loads(trial.get('params_json', '{}'))
                if params:
                    details.append(f"\n[bold cyan]Parameters[/bold cyan]")
                    for key, value in params.items():
                        if isinstance(value, float):
                            details.append(f"[bold]{key}:[/bold] {value:.6f}")
                        else:
                            details.append(f"[bold]{key}:[/bold] {value}")
                
                self._update_details("\n".join(details))
        
        except Exception as e:
            self._update_details(f"[red]Error loading trial details: {e}[/red]")
        finally:
            self.trials_repo.close()
    
    def _update_details(self, content: str) -> None:
        """Update details panel content."""
        details = self.query_one("#details-content", Static)
        details.update(content)
    
    def refresh_data(self) -> None:
        """Refresh leaderboard data."""
        try:
            self.trials_repo.connect()
            
            self._update_champions_table()
            self._update_trials_table()
        
        except Exception as e:
            self.notify(f"Error loading leaderboard: {e}", severity="error")
        finally:
            self.trials_repo.close()
    
    def _update_champions_table(self) -> None:
        """Update champions leaderboard table."""
        try:
            table = self.query_one("#champions-table", DataTable)
            table.clear()
            
            # Query champions
            passing_filter = "AND passes_gates = TRUE" if self.show_only_passing else ""
            sql = f"""
            SELECT champion_id, island_id, discovery_score, median_test_r, passes_gates, params_json
            FROM optimizer.champions
            WHERE discovery_score IS NOT NULL
            {passing_filter}
            ORDER BY {self.sort_by} DESC
            LIMIT 50
            """
            
            if self.trials_repo._client:
                rows = self.trials_repo._client.query(sql, [])
                
                import json
                for rank, row in enumerate(rows, 1):
                    champion_id = row.get("champion_id", "")[:12]
                    island_id = row.get("island_id", "")[:8]
                    score = row.get("discovery_score", 0)
                    test_r = row.get("median_test_r", 0)
                    passes = row.get("passes_gates", False)
                    
                    # Format parameters
                    params = json.loads(row.get("params_json", "{}"))
                    params_str = ", ".join([f"{k}={v:.3f}" if isinstance(v, float) else f"{k}={v}" 
                                           for k, v in list(params.items())[:3]])
                    if len(params) > 3:
                        params_str += "..."
                    
                    # Style gates status
                    gates_str = "[green]PASS[/green]" if passes else "[red]FAIL[/red]"
                    
                    # Add medal for top 3
                    rank_str = str(rank)
                    if rank == 1:
                        rank_str = "🥇"
                    elif rank == 2:
                        rank_str = "🥈"
                    elif rank == 3:
                        rank_str = "🥉"
                    
                    table.add_row(
                        rank_str,
                        champion_id,
                        island_id,
                        f"{score:.4f}",
                        f"{test_r:.4f}",
                        gates_str,
                        params_str
                    )
        
        except Exception as e:
            self.notify(f"Error updating champions table: {e}", severity="warning")
    
    def _update_trials_table(self) -> None:
        """Update trials leaderboard table."""
        try:
            table = self.query_one("#trials-table", DataTable)
            table.clear()
            
            # Query trials
            passing_filter = "AND passes_gates = TRUE" if self.show_only_passing else ""
            sql = f"""
            SELECT trial_id, robust_score, test_r, train_r, ratio, passes_gates, params_json
            FROM optimizer.trials
            WHERE robust_score IS NOT NULL
            {passing_filter}
            ORDER BY {self.sort_by} DESC
            LIMIT 50
            """
            
            if self.trials_repo._client:
                rows = self.trials_repo._client.query(sql, [])
                
                import json
                for rank, row in enumerate(rows, 1):
                    trial_id = row.get("trial_id", "")[:12]
                    robust_score = row.get("robust_score", 0)
                    test_r = row.get("test_r", 0)
                    train_r = row.get("train_r", 0)
                    ratio = row.get("ratio", 0)
                    passes = row.get("passes_gates", False)
                    
                    # Format parameters
                    params = json.loads(row.get("params_json", "{}"))
                    params_str = ", ".join([f"{k}={v:.3f}" if isinstance(v, float) else f"{k}={v}" 
                                           for k, v in list(params.items())[:2]])
                    if len(params) > 2:
                        params_str += "..."
                    
                    # Style gates status
                    gates_str = "[green]✓[/green]" if passes else "[red]✗[/red]"
                    
                    table.add_row(
                        str(rank),
                        trial_id,
                        f"{robust_score:.4f}",
                        f"{test_r:.4f}",
                        f"{train_r:.4f}",
                        f"{ratio:.4f}",
                        gates_str,
                        params_str
                    )
        
        except Exception as e:
            self.notify(f"Error updating trials table: {e}", severity="warning")

