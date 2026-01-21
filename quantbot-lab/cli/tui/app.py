"""Main TUI application for QuantBot Lab.

This module provides an interactive terminal UI with:
- Dashboard showing recent runs
- Leaderboard for optimization results
- Live progress tracking
- Detailed metrics views
"""

from pathlib import Path

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Container, Horizontal, Vertical
from textual.widgets import Footer, Header, TabbedContent, TabPane

from cli.tui.screens.dashboard import DashboardScreen
from cli.tui.screens.leaderboard import LeaderboardScreen
from cli.tui.screens.optimization import OptimizationMonitorScreen
from cli.tui.screens.runs import RunsListScreen


class QuantBotTUI(App):
    """Main TUI application for QuantBot Lab."""

    # Load CSS from file
    CSS_PATH = Path(__file__).parent / "styles.tcss"

    TITLE = "QuantBot Backtesting Lab"
    SUB_TITLE = "Interactive Dashboard & Monitoring"
    
    BINDINGS = [
        Binding("q", "quit", "Quit", priority=True),
        Binding("d", "show_dashboard", "Dashboard"),
        Binding("r", "show_runs", "Runs"),
        Binding("l", "show_leaderboard", "Leaderboard"),
        Binding("o", "show_optimization", "Optimization"),
        Binding("f5", "refresh", "Refresh"),
    ]

    def __init__(self, db_path: str = "data/alerts.duckdb"):
        """Initialize TUI application.
        
        Args:
            db_path: Path to DuckDB database
        """
        super().__init__()
        self.db_path = db_path

    def compose(self) -> ComposeResult:
        """Compose the UI layout."""
        yield Header()
        
        with TabbedContent(initial="dashboard"):
            with TabPane("Dashboard", id="dashboard"):
                yield DashboardScreen(db_path=self.db_path)
            
            with TabPane("Recent Runs", id="runs"):
                yield RunsListScreen(db_path=self.db_path)
            
            with TabPane("Leaderboard", id="leaderboard"):
                yield LeaderboardScreen(db_path=self.db_path)
            
            with TabPane("Optimization", id="optimization"):
                yield OptimizationMonitorScreen(db_path=self.db_path)
        
        yield Footer()

    def action_show_dashboard(self) -> None:
        """Switch to dashboard tab."""
        tabbed = self.query_one(TabbedContent)
        tabbed.active = "dashboard"

    def action_show_runs(self) -> None:
        """Switch to runs tab."""
        tabbed = self.query_one(TabbedContent)
        tabbed.active = "runs"

    def action_show_leaderboard(self) -> None:
        """Switch to leaderboard tab."""
        tabbed = self.query_one(TabbedContent)
        tabbed.active = "leaderboard"

    def action_show_optimization(self) -> None:
        """Switch to optimization tab."""
        tabbed = self.query_one(TabbedContent)
        tabbed.active = "optimization"

    def action_refresh(self) -> None:
        """Refresh current view."""
        # Get active tab and refresh its content
        tabbed = self.query_one(TabbedContent)
        active_pane = tabbed.get_pane(tabbed.active)
        if active_pane:
            # Refresh the screen in the active pane
            for widget in active_pane.query("*"):
                if hasattr(widget, "refresh_data"):
                    widget.refresh_data()


def run_tui(db_path: str = "data/alerts.duckdb") -> None:
    """Run the TUI application.
    
    Args:
        db_path: Path to DuckDB database
    """
    app = QuantBotTUI(db_path=db_path)
    app.run()

