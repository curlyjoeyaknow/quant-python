"""Custom widgets for the TUI."""

from datetime import datetime
from typing import Optional

from textual.app import ComposeResult
from textual.containers import Container, Horizontal, Vertical
from textual.widgets import Static, Label, ProgressBar
from textual.reactive import reactive


class SparklineWidget(Static):
    """A simple ASCII sparkline chart widget."""
    
    def __init__(self, values: list[float], width: int = 40, height: int = 5):
        """Initialize sparkline widget.
        
        Args:
            values: List of values to plot
            width: Width of the sparkline
            height: Height of the sparkline
        """
        super().__init__()
        self.values = values
        self.width = width
        self.height = height
    
    def render(self) -> str:
        """Render the sparkline."""
        if not self.values:
            return "No data"
        
        # Normalize values to height
        min_val = min(self.values)
        max_val = max(self.values)
        range_val = max_val - min_val if max_val != min_val else 1
        
        # Create sparkline characters
        chars = ["▁", "▂", "▃", "▄", "▅", "▆", "▇", "█"]
        
        sparkline = ""
        for val in self.values[-self.width:]:
            normalized = (val - min_val) / range_val
            char_idx = min(int(normalized * len(chars)), len(chars) - 1)
            sparkline += chars[char_idx]
        
        return sparkline


class MetricDisplay(Container):
    """A widget displaying a metric with label, value, and optional trend."""
    
    value = reactive("0")
    trend = reactive(0.0)
    
    def __init__(
        self,
        label: str,
        value: str = "0",
        trend: float = 0.0,
        unit: str = "",
        classes: str = "",
    ):
        """Initialize metric display.
        
        Args:
            label: Metric label
            value: Metric value
            trend: Trend indicator (positive/negative)
            unit: Unit string (e.g., "%", "ms")
            classes: CSS classes
        """
        super().__init__(classes=f"metric-display {classes}")
        self.label_text = label
        self.value = value
        self.trend = trend
        self.unit = unit
    
    def compose(self) -> ComposeResult:
        """Compose the metric display."""
        with Vertical():
            yield Label(self.label_text, classes="metric-label")
            with Horizontal():
                yield Label(self.value, classes="metric-value", id=f"value-{id(self)}")
                if self.unit:
                    yield Label(self.unit, classes="metric-unit")
            if self.trend != 0:
                trend_text = f"{'↑' if self.trend > 0 else '↓'} {abs(self.trend):.1f}%"
                trend_class = "trend-up" if self.trend > 0 else "trend-down"
                yield Label(trend_text, classes=f"metric-trend {trend_class}")
    
    def update_value(self, value: str, trend: Optional[float] = None) -> None:
        """Update the metric value.
        
        Args:
            value: New value
            trend: Optional new trend
        """
        self.value = value
        if trend is not None:
            self.trend = trend
        
        # Update the value label
        try:
            value_label = self.query_one(f"#value-{id(self)}", Label)
            value_label.update(value)
        except:
            pass


class StatusIndicator(Static):
    """A status indicator with color coding."""
    
    status = reactive("unknown")
    
    def __init__(self, status: str = "unknown", classes: str = ""):
        """Initialize status indicator.
        
        Args:
            status: Status string
            classes: CSS classes
        """
        super().__init__(classes=f"status-indicator {classes}")
        self.status = status
    
    def render(self) -> str:
        """Render the status indicator."""
        status_map = {
            "running": "🟡 Running",
            "complete": "🟢 Complete",
            "failed": "🔴 Failed",
            "pending": "⚪ Pending",
            "success": "✅ Success",
            "error": "❌ Error",
            "warning": "⚠️ Warning",
        }
        
        return status_map.get(self.status.lower(), f"⚪ {self.status}")
    
    def update_status(self, status: str) -> None:
        """Update the status.
        
        Args:
            status: New status
        """
        self.status = status
        self.refresh()


class TimerWidget(Static):
    """A widget displaying elapsed time."""
    
    def __init__(self, start_time: Optional[datetime] = None):
        """Initialize timer widget.
        
        Args:
            start_time: Start time for the timer
        """
        super().__init__()
        self.start_time = start_time or datetime.now()
    
    def render(self) -> str:
        """Render the timer."""
        elapsed = datetime.now() - self.start_time
        hours, remainder = divmod(int(elapsed.total_seconds()), 3600)
        minutes, seconds = divmod(remainder, 60)
        
        if hours > 0:
            return f"⏱️ {hours:02d}:{minutes:02d}:{seconds:02d}"
        else:
            return f"⏱️ {minutes:02d}:{seconds:02d}"
    
    def reset(self, start_time: Optional[datetime] = None) -> None:
        """Reset the timer.
        
        Args:
            start_time: New start time
        """
        self.start_time = start_time or datetime.now()
        self.refresh()


class ProgressCard(Container):
    """A card showing progress with multiple metrics."""
    
    def __init__(
        self,
        title: str,
        total: int = 100,
        current: int = 0,
        status: str = "pending",
    ):
        """Initialize progress card.
        
        Args:
            title: Card title
            total: Total items
            current: Current progress
            status: Status string
        """
        super().__init__(classes="progress-card")
        self.title = title
        self.total = total
        self.current = current
        self.status = status
    
    def compose(self) -> ComposeResult:
        """Compose the progress card."""
        yield Label(f"[bold]{self.title}[/bold]", classes="card-title")
        yield ProgressBar(total=self.total, show_eta=True, id=f"progress-{id(self)}")
        with Horizontal(classes="card-footer"):
            yield Label(f"{self.current}/{self.total}", id=f"count-{id(self)}")
            yield StatusIndicator(self.status, id=f"status-{id(self)}")
    
    def update_progress(self, current: int, status: Optional[str] = None) -> None:
        """Update the progress.
        
        Args:
            current: New current value
            status: Optional new status
        """
        self.current = current
        if status:
            self.status = status
        
        # Update progress bar
        try:
            progress_bar = self.query_one(f"#progress-{id(self)}", ProgressBar)
            progress_bar.update(progress=current)
        except:
            pass
        
        # Update count label
        try:
            count_label = self.query_one(f"#count-{id(self)}", Label)
            count_label.update(f"{self.current}/{self.total}")
        except:
            pass
        
        # Update status
        if status:
            try:
                status_indicator = self.query_one(f"#status-{id(self)}", StatusIndicator)
                status_indicator.update_status(status)
            except:
                pass


class InfoPanel(Container):
    """An information panel with key-value pairs."""
    
    def __init__(self, title: str, data: dict[str, str], classes: str = ""):
        """Initialize info panel.
        
        Args:
            title: Panel title
            data: Dictionary of key-value pairs
            classes: CSS classes
        """
        super().__init__(classes=f"info-panel {classes}")
        self.title = title
        self.data = data
    
    def compose(self) -> ComposeResult:
        """Compose the info panel."""
        yield Label(f"[bold cyan]{self.title}[/bold cyan]", classes="panel-title")
        
        for key, value in self.data.items():
            with Horizontal(classes="info-row"):
                yield Label(f"{key}:", classes="info-key")
                yield Label(str(value), classes="info-value")
    
    def update_data(self, data: dict[str, str]) -> None:
        """Update the panel data.
        
        Args:
            data: New data dictionary
        """
        self.data = data
        # Recompose the panel
        self.remove_children()
        self.mount(*self.compose())

