"""Progress tracking utilities for CLI workflows.

This module provides progress bars and status updates
for long-running operations.
"""

import logging
from typing import Any, Callable, Dict, List, Optional

from rich.console import Console
from rich.progress import (
    BarColumn,
    MofNCompleteColumn,
    Progress,
    SpinnerColumn,
    TaskID,
    TextColumn,
    TimeElapsedColumn,
    TimeRemainingColumn,
)

logger = logging.getLogger(__name__)


class WorkflowProgress:
    """Progress tracker for multi-phase workflows."""

    def __init__(self, console: Optional[Console] = None):
        """Initialize workflow progress.

        Args:
            console: Optional Rich console (creates new if None)
        """
        self.console = console or Console()
        self.progress = Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            MofNCompleteColumn(),
            TextColumn("•"),
            TimeElapsedColumn(),
            TextColumn("•"),
            TimeRemainingColumn(),
            console=self.console,
        )
        self.tasks: Dict[str, TaskID] = {}

    def add_phase(self, phase_name: str, total: int) -> TaskID:
        """Add a phase to track.

        Args:
            phase_name: Phase name
            total: Total number of items in phase

        Returns:
            Task ID
        """
        task_id = self.progress.add_task(
            f"[cyan]{phase_name}[/cyan]",
            total=total,
        )
        self.tasks[phase_name] = task_id
        return task_id

    def update_phase(self, phase_name: str, advance: int = 1) -> None:
        """Update phase progress.

        Args:
            phase_name: Phase name
            advance: Number of items to advance
        """
        if phase_name in self.tasks:
            self.progress.update(self.tasks[phase_name], advance=advance)

    def complete_phase(self, phase_name: str) -> None:
        """Mark phase as complete.

        Args:
            phase_name: Phase name
        """
        if phase_name in self.tasks:
            task_id = self.tasks[phase_name]
            self.progress.update(task_id, completed=self.progress.tasks[task_id].total)

    def start(self) -> None:
        """Start progress display."""
        self.progress.start()

    def stop(self) -> None:
        """Stop progress display."""
        self.progress.stop()

    def __enter__(self):
        """Context manager entry."""
        self.start()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.stop()
        return False


def with_progress(
    description: str,
    total: int,
    console: Optional[Console] = None,
) -> Callable:
    """Decorator for adding progress bar to function.

    Args:
        description: Progress description
        total: Total number of items
        console: Optional Rich console

    Returns:
        Decorated function

    Example:
        @with_progress("Processing items", total=100)
        def process_items(items, progress_callback=None):
            for item in items:
                # ... process item ...
                if progress_callback:
                    progress_callback()
    """
    def decorator(func: Callable) -> Callable:
        def wrapper(*args, **kwargs):
            _console = console or Console()
            with Progress(console=_console) as progress:
                task_id = progress.add_task(description, total=total)

                def progress_callback():
                    progress.update(task_id, advance=1)

                kwargs["progress_callback"] = progress_callback
                return func(*args, **kwargs)

        return wrapper

    return decorator

