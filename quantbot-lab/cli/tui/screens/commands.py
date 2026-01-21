"""Commands screen for executing CLI commands interactively."""

from datetime import datetime
from typing import Optional, Dict, Any, List
import subprocess
import threading

from textual.app import ComposeResult
from textual.containers import Container, Horizontal, Vertical, ScrollableContainer
from textual.widgets import (
    Static, Button, Input, Select, Label, TextArea, 
    ListView, ListItem, ProgressBar
)
from textual.reactive import reactive


class CommandForm(Container):
    """Form for building and executing CLI commands."""
    
    def __init__(self, command_type: str):
        """Initialize command form.
        
        Args:
            command_type: Type of command (run, optimize, validate, etc.)
        """
        super().__init__(classes="command-form")
        self.command_type = command_type
        self.command_params: Dict[str, Any] = {}
    
    def compose(self) -> ComposeResult:
        """Compose the command form based on type."""
        yield Static(f"[bold cyan]{self.command_type.upper()} Command[/bold cyan]", 
                    classes="form-title")
        
        if self.command_type == "run":
            yield from self._compose_run_form()
        elif self.command_type == "optimize":
            yield from self._compose_optimize_form()
        elif self.command_type == "validate":
            yield from self._compose_validate_form()
        elif self.command_type == "report":
            yield from self._compose_report_form()
        elif self.command_type == "path-only":
            yield from self._compose_path_only_form()
        elif self.command_type == "truth-leaderboard":
            yield from self._compose_truth_leaderboard_form()
        elif self.command_type == "compare-runs":
            yield from self._compose_compare_runs_form()
        
        # Command preview and execute
        yield Static("\n[bold]Command Preview:[/bold]")
        yield Static("", id="command-preview", classes="command-preview")
        
        with Horizontal(classes="form-actions"):
            yield Button("Execute", id="execute-btn", variant="primary")
            yield Button("Clear", id="clear-btn")
            yield Button("Cancel", id="cancel-btn")
    
    def _compose_run_form(self) -> ComposeResult:
        """Compose run command form."""
        yield Label("From Date (YYYY-MM-DD):")
        yield Input(placeholder="2024-01-01", id="from-date")
        
        yield Label("To Date (YYYY-MM-DD):")
        yield Input(placeholder="2024-01-31", id="to-date")
        
        yield Label("Caller (optional):")
        yield Input(placeholder="caller_name", id="caller")
        
        yield Label("Token (optional):")
        yield Input(placeholder="SOL", id="token")
        
        yield Label("Interval:")
        yield Select(
            [("5m", "5m"), ("15m", "15m"), ("1h", "1h"), ("4h", "4h"), ("1d", "1d")],
            value="5m",
            id="interval"
        )
        
        yield Label("Output Directory:")
        yield Input(value="./runs", id="output-dir")
        
        yield Label("Seed (optional):")
        yield Input(placeholder="42", id="seed")
    
    def _compose_optimize_form(self) -> ComposeResult:
        """Compose optimize command form."""
        yield Label("From Date (YYYY-MM-DD):")
        yield Input(placeholder="2024-01-01", id="from-date")
        
        yield Label("To Date (YYYY-MM-DD):")
        yield Input(placeholder="2024-01-31", id="to-date")
        
        yield Label("Policy:")
        yield Select(
            [("FixedStop", "FixedStop"), ("TrailingStop", "TrailingStop")],
            value="FixedStop",
            id="policy"
        )
        
        yield Label("Parameter Space (JSON):")
        yield TextArea(
            '{"stop_loss_pct": [0.02, 0.10], "take_profit_pct": [0.05, 0.20]}',
            id="param-space"
        )
        
        yield Label("Number of Trials:")
        yield Input(value="200", id="n-trials")
        
        yield Label("Number of Clusters:")
        yield Input(value="3", id="n-clusters")
        
        yield Label("Number of Folds:")
        yield Input(value="5", id="n-folds")
        
        yield Label("Stress Preset:")
        yield Select(
            [("minimal", "minimal"), ("standard", "standard"), ("full", "full")],
            value="full",
            id="stress-preset"
        )
        
        yield Label("Seed (optional):")
        yield Input(placeholder="42", id="seed")
        
        yield Label("Database Path:")
        yield Input(value="./data/optimization.duckdb", id="db-path")
    
    def _compose_validate_form(self) -> ComposeResult:
        """Compose validate command form."""
        yield Label("Run Folder:")
        yield Input(placeholder="./runs/run_001", id="run-folder")
        
        yield Label("Strict Mode:")
        yield Select(
            [("Yes", True), ("No", False)],
            value=True,
            id="strict"
        )
    
    def _compose_report_form(self) -> ComposeResult:
        """Compose report command form."""
        yield Label("Run Folder:")
        yield Input(placeholder="./runs/run_001", id="run-folder")
        
        yield Label("Format:")
        yield Select(
            [("table", "table"), ("json", "json")],
            value="table",
            id="format"
        )
    
    def _compose_path_only_form(self) -> ComposeResult:
        """Compose path-only command form."""
        yield Label("Alerts File:")
        yield Input(placeholder="alerts.parquet", id="alerts-file")
        
        yield Label("Candles File:")
        yield Input(placeholder="candles.parquet", id="candles-file")
        
        yield Label("Output File:")
        yield Input(value="truth_layer.parquet", id="output-file")
        
        yield Label("Lookforward Days (optional):")
        yield Input(placeholder="7", id="lookforward-days")
    
    def _compose_truth_leaderboard_form(self) -> ComposeResult:
        """Compose truth-leaderboard command form."""
        yield Label("Truth File:")
        yield Input(placeholder="truth_layer.parquet", id="truth-file")
        
        yield Label("Sort By:")
        yield Select(
            [("hit_2x_rate", "hit_2x_rate"), ("median_return", "median_return")],
            value="hit_2x_rate",
            id="sort-by"
        )
        
        yield Label("Top N (optional):")
        yield Input(placeholder="10", id="top-n")
    
    def _compose_compare_runs_form(self) -> ComposeResult:
        """Compose compare-runs command form."""
        yield Label("Run ID 1:")
        yield Input(placeholder="run_abc123", id="run-id-1")
        
        yield Label("Run ID 2:")
        yield Input(placeholder="run_def456", id="run-id-2")
        
        yield Label("Runs Directory:")
        yield Input(value="./runs", id="runs-dir")
    
    def build_command(self) -> str:
        """Build command string from form inputs."""
        cmd_parts = ["quantbot", self.command_type]
        
        # Get all input values
        inputs = {}
        for widget in self.query(Input):
            if widget.value:
                inputs[widget.id] = widget.value
        
        for widget in self.query(Select):
            inputs[widget.id] = widget.value
        
        for widget in self.query(TextArea):
            if widget.text:
                inputs[widget.id] = widget.text
        
        # Build command based on type
        if self.command_type == "run":
            if "from-date" in inputs:
                cmd_parts.extend(["--from", inputs["from-date"]])
            if "to-date" in inputs:
                cmd_parts.extend(["--to", inputs["to-date"]])
            if "caller" in inputs:
                cmd_parts.extend(["--caller", inputs["caller"]])
            if "token" in inputs:
                cmd_parts.extend(["--token", inputs["token"]])
            if "interval" in inputs:
                cmd_parts.extend(["--interval", inputs["interval"]])
            if "output-dir" in inputs:
                cmd_parts.extend(["--output-dir", inputs["output-dir"]])
            if "seed" in inputs:
                cmd_parts.extend(["--seed", inputs["seed"]])
        
        elif self.command_type == "optimize":
            if "from-date" in inputs:
                cmd_parts.extend(["--from", inputs["from-date"]])
            if "to-date" in inputs:
                cmd_parts.extend(["--to", inputs["to-date"]])
            if "policy" in inputs:
                cmd_parts.extend(["--policy", inputs["policy"]])
            if "param-space" in inputs:
                cmd_parts.extend(["--param-space", f"'{inputs['param-space']}'"])
            if "n-trials" in inputs:
                cmd_parts.extend(["--n-trials", inputs["n-trials"]])
            if "n-clusters" in inputs:
                cmd_parts.extend(["--n-clusters", inputs["n-clusters"]])
            if "n-folds" in inputs:
                cmd_parts.extend(["--n-folds", inputs["n-folds"]])
            if "stress-preset" in inputs:
                cmd_parts.extend(["--stress-preset", inputs["stress-preset"]])
            if "seed" in inputs:
                cmd_parts.extend(["--seed", inputs["seed"]])
            if "db-path" in inputs:
                cmd_parts.extend(["--db-path", inputs["db-path"]])
        
        elif self.command_type == "validate":
            if "run-folder" in inputs:
                cmd_parts.append(inputs["run-folder"])
            if "strict" in inputs and not inputs["strict"]:
                cmd_parts.append("--no-strict")
        
        elif self.command_type == "report":
            if "run-folder" in inputs:
                cmd_parts.append(inputs["run-folder"])
            if "format" in inputs:
                cmd_parts.extend(["--format", inputs["format"]])
        
        elif self.command_type == "path-only":
            if "alerts-file" in inputs:
                cmd_parts.extend(["--alerts", inputs["alerts-file"]])
            if "candles-file" in inputs:
                cmd_parts.extend(["--candles", inputs["candles-file"]])
            if "output-file" in inputs:
                cmd_parts.extend(["--output", inputs["output-file"]])
            if "lookforward-days" in inputs:
                cmd_parts.extend(["--lookforward-days", inputs["lookforward-days"]])
        
        elif self.command_type == "truth-leaderboard":
            if "truth-file" in inputs:
                cmd_parts.extend(["--truth", inputs["truth-file"]])
            if "sort-by" in inputs:
                cmd_parts.extend(["--sort-by", inputs["sort-by"]])
            if "top-n" in inputs:
                cmd_parts.extend(["--top-n", inputs["top-n"]])
        
        elif self.command_type == "compare-runs":
            if "run-id-1" in inputs:
                cmd_parts.append(inputs["run-id-1"])
            if "run-id-2" in inputs:
                cmd_parts.append(inputs["run-id-2"])
            if "runs-dir" in inputs:
                cmd_parts.extend(["--runs-dir", inputs["runs-dir"]])
        
        return " ".join(cmd_parts)
    
    def on_input_changed(self, event: Input.Changed) -> None:
        """Update command preview when inputs change."""
        self._update_preview()
    
    def on_select_changed(self, event: Select.Changed) -> None:
        """Update command preview when selects change."""
        self._update_preview()
    
    def _update_preview(self) -> None:
        """Update the command preview."""
        try:
            preview = self.query_one("#command-preview", Static)
            command = self.build_command()
            preview.update(f"[cyan]{command}[/cyan]")
        except:
            pass


class CommandExecutor(Container):
    """Widget for executing commands and showing output."""
    
    def __init__(self):
        """Initialize command executor."""
        super().__init__(classes="command-executor")
        self.process: Optional[subprocess.Popen] = None
        self.output_lines: List[str] = []
    
    def compose(self) -> ComposeResult:
        """Compose the executor widget."""
        yield Static("[bold cyan]Command Execution[/bold cyan]", classes="section-header")
        
        with Horizontal(classes="executor-controls"):
            yield Static("Status:", classes="status-label")
            yield Static("Ready", id="exec-status", classes="status-value")
            yield Button("Stop", id="stop-btn", variant="error", disabled=True)
        
        yield Static("\n[bold]Output:[/bold]")
        yield TextArea("", id="command-output", read_only=True)
        
        yield Static("\n[bold]Progress:[/bold]")
        yield ProgressBar(id="exec-progress", show_eta=False)
    
    def execute_command(self, command: str) -> None:
        """Execute a command in a subprocess.
        
        Args:
            command: Command string to execute
        """
        self.output_lines = []
        
        # Update status
        status = self.query_one("#exec-status", Static)
        status.update("[yellow]Running...[/yellow]")
        
        # Enable stop button
        stop_btn = self.query_one("#stop-btn", Button)
        stop_btn.disabled = False
        
        # Clear output
        output = self.query_one("#command-output", TextArea)
        output.text = ""
        
        # Start progress
        progress = self.query_one("#exec-progress", ProgressBar)
        progress.update(total=None)  # Indeterminate
        
        # Execute in thread
        def run_command():
            try:
                self.process = subprocess.Popen(
                    command,
                    shell=True,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    bufsize=1
                )
                
                # Read output line by line
                for line in self.process.stdout:
                    self.output_lines.append(line.rstrip())
                    self.call_from_thread(self._update_output)
                
                # Wait for completion
                self.process.wait()
                
                # Update status
                if self.process.returncode == 0:
                    self.call_from_thread(self._on_success)
                else:
                    self.call_from_thread(self._on_error)
            
            except Exception as e:
                self.output_lines.append(f"Error: {e}")
                self.call_from_thread(self._on_error)
        
        thread = threading.Thread(target=run_command, daemon=True)
        thread.start()
    
    def _update_output(self) -> None:
        """Update output display."""
        output = self.query_one("#command-output", TextArea)
        output.text = "\n".join(self.output_lines)
        # Scroll to bottom
        output.scroll_end()
    
    def _on_success(self) -> None:
        """Handle successful completion."""
        status = self.query_one("#exec-status", Static)
        status.update("[green]✓ Complete[/green]")
        
        stop_btn = self.query_one("#stop-btn", Button)
        stop_btn.disabled = True
        
        progress = self.query_one("#exec-progress", ProgressBar)
        progress.update(progress=100)
        
        self.notify("Command completed successfully!", severity="information")
    
    def _on_error(self) -> None:
        """Handle error completion."""
        status = self.query_one("#exec-status", Static)
        status.update("[red]✗ Failed[/red]")
        
        stop_btn = self.query_one("#stop-btn", Button)
        stop_btn.disabled = True
        
        self.notify("Command failed!", severity="error")
    
    def on_button_pressed(self, event: Button.Pressed) -> None:
        """Handle button presses."""
        if event.button.id == "stop-btn":
            self.stop_command()
    
    def stop_command(self) -> None:
        """Stop the running command."""
        if self.process and self.process.poll() is None:
            self.process.terminate()
            self.output_lines.append("\n[Command terminated by user]")
            self._update_output()
            self._on_error()


class CommandsScreen(Container):
    """Screen for interactive command execution."""
    
    def __init__(self, db_path: str):
        """Initialize commands screen.
        
        Args:
            db_path: Path to DuckDB database
        """
        super().__init__()
        self.db_path = db_path
        self.current_form: Optional[CommandForm] = None
    
    def compose(self) -> ComposeResult:
        """Compose the commands screen."""
        yield Static("⚡ [bold cyan]Interactive Commands[/bold cyan]", classes="section-header")
        
        # Command selection
        yield Static("\n[bold]Select Command:[/bold]")
        with Horizontal(id="command-buttons", classes="command-buttons"):
            yield Button("Run Backtest", id="cmd-run", variant="primary")
            yield Button("Optimize", id="cmd-optimize", variant="primary")
            yield Button("Validate", id="cmd-validate")
            yield Button("Report", id="cmd-report")
            yield Button("Path-Only", id="cmd-path-only")
            yield Button("Truth Leaderboard", id="cmd-truth-leaderboard")
            yield Button("Compare Runs", id="cmd-compare-runs")
            yield Button("List Plugins", id="cmd-list-plugins")
        
        # Form container
        with ScrollableContainer(id="form-container"):
            yield Static("[dim]Select a command to configure[/dim]", id="form-placeholder")
        
        # Executor container
        with Container(id="executor-container"):
            yield CommandExecutor()
    
    def on_button_pressed(self, event: Button.Pressed) -> None:
        """Handle button presses."""
        button_id = event.button.id
        
        if button_id and button_id.startswith("cmd-"):
            command_type = button_id[4:]  # Remove "cmd-" prefix
            self._show_command_form(command_type)
        
        elif button_id == "execute-btn":
            self._execute_current_command()
        
        elif button_id == "clear-btn":
            self._clear_form()
        
        elif button_id == "cancel-btn":
            self._hide_form()
    
    def _show_command_form(self, command_type: str) -> None:
        """Show form for specific command.
        
        Args:
            command_type: Type of command
        """
        # Handle special commands
        if command_type == "list-plugins":
            self._execute_simple_command("quantbot list-plugins")
            return
        
        # Remove placeholder
        container = self.query_one("#form-container", ScrollableContainer)
        container.remove_children()
        
        # Create and mount form
        self.current_form = CommandForm(command_type)
        container.mount(self.current_form)
    
    def _execute_current_command(self) -> None:
        """Execute the current form's command."""
        if not self.current_form:
            self.notify("No command selected", severity="warning")
            return
        
        command = self.current_form.build_command()
        
        # Get executor
        executor = self.query_one(CommandExecutor)
        executor.execute_command(command)
    
    def _execute_simple_command(self, command: str) -> None:
        """Execute a simple command without form.
        
        Args:
            command: Command string
        """
        executor = self.query_one(CommandExecutor)
        executor.execute_command(command)
    
    def _clear_form(self) -> None:
        """Clear form inputs."""
        if self.current_form:
            for widget in self.current_form.query(Input):
                widget.value = ""
    
    def _hide_form(self) -> None:
        """Hide the current form."""
        container = self.query_one("#form-container", ScrollableContainer)
        container.remove_children()
        container.mount(Static("[dim]Select a command to configure[/dim]", 
                              id="form-placeholder"))
        self.current_form = None
    
    def refresh_data(self) -> None:
        """Refresh screen data (no-op for commands screen)."""
        pass

