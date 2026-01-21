"""Utility functions for the TUI."""

from datetime import datetime, timezone
from typing import Any, Optional


def format_datetime(dt: Any, format_str: str = "%Y-%m-%d %H:%M:%S") -> str:
    """Format a datetime object or ISO string.
    
    Args:
        dt: Datetime object or ISO string
        format_str: Format string for output
    
    Returns:
        Formatted datetime string or "N/A"
    """
    if not dt:
        return "N/A"
    
    try:
        if isinstance(dt, str):
            dt = datetime.fromisoformat(dt.replace("Z", "+00:00"))
        return dt.strftime(format_str)
    except Exception:
        return "N/A"


def format_duration(start: Any, end: Any) -> str:
    """Format duration between two datetimes.
    
    Args:
        start: Start datetime
        end: End datetime
    
    Returns:
        Formatted duration string (e.g., "1h 23m 45s")
    """
    if not start or not end:
        return "N/A"
    
    try:
        if isinstance(start, str):
            start = datetime.fromisoformat(start.replace("Z", "+00:00"))
        if isinstance(end, str):
            end = datetime.fromisoformat(end.replace("Z", "+00:00"))
        
        delta = end - start
        total_seconds = int(delta.total_seconds())
        
        hours, remainder = divmod(total_seconds, 3600)
        minutes, seconds = divmod(remainder, 60)
        
        if hours > 0:
            return f"{hours}h {minutes}m {seconds}s"
        elif minutes > 0:
            return f"{minutes}m {seconds}s"
        else:
            return f"{seconds}s"
    except Exception:
        return "N/A"


def format_number(value: Any, decimals: int = 2, suffix: str = "") -> str:
    """Format a number with specified decimals and optional suffix.
    
    Args:
        value: Number to format
        decimals: Number of decimal places
        suffix: Optional suffix (e.g., "%", "ms")
    
    Returns:
        Formatted number string
    """
    if value is None:
        return "N/A"
    
    try:
        if isinstance(value, (int, float)):
            formatted = f"{value:.{decimals}f}"
            return f"{formatted}{suffix}"
        return str(value)
    except Exception:
        return "N/A"


def format_percentage(value: Any, decimals: int = 2) -> str:
    """Format a value as percentage.
    
    Args:
        value: Value to format (0.15 -> 15%)
        decimals: Number of decimal places
    
    Returns:
        Formatted percentage string
    """
    if value is None:
        return "N/A"
    
    try:
        pct = float(value) * 100
        return f"{pct:.{decimals}f}%"
    except Exception:
        return "N/A"


def format_large_number(value: Any) -> str:
    """Format large numbers with K, M, B suffixes.
    
    Args:
        value: Number to format
    
    Returns:
        Formatted number with suffix
    """
    if value is None:
        return "N/A"
    
    try:
        num = float(value)
        
        if abs(num) >= 1_000_000_000:
            return f"{num / 1_000_000_000:.2f}B"
        elif abs(num) >= 1_000_000:
            return f"{num / 1_000_000:.2f}M"
        elif abs(num) >= 1_000:
            return f"{num / 1_000:.2f}K"
        else:
            return f"{num:.2f}"
    except Exception:
        return "N/A"


def format_currency(value: Any, currency: str = "$", decimals: int = 2) -> str:
    """Format a value as currency.
    
    Args:
        value: Value to format
        currency: Currency symbol
        decimals: Number of decimal places
    
    Returns:
        Formatted currency string
    """
    if value is None:
        return "N/A"
    
    try:
        num = float(value)
        formatted = f"{abs(num):,.{decimals}f}"
        sign = "-" if num < 0 else ""
        return f"{sign}{currency}{formatted}"
    except Exception:
        return "N/A"


def truncate_string(text: str, max_length: int = 50, suffix: str = "...") -> str:
    """Truncate a string to maximum length.
    
    Args:
        text: String to truncate
        max_length: Maximum length
        suffix: Suffix to add if truncated
    
    Returns:
        Truncated string
    """
    if not text:
        return ""
    
    if len(text) <= max_length:
        return text
    
    return text[: max_length - len(suffix)] + suffix


def colorize_value(
    value: Any,
    good_threshold: Optional[float] = None,
    bad_threshold: Optional[float] = None,
    reverse: bool = False,
) -> str:
    """Add color markup to a value based on thresholds.
    
    Args:
        value: Value to colorize
        good_threshold: Threshold for good (green) values
        bad_threshold: Threshold for bad (red) values
        reverse: Reverse the color logic (lower is better)
    
    Returns:
        String with color markup
    """
    if value is None:
        return "N/A"
    
    try:
        num = float(value)
        value_str = str(value)
        
        if good_threshold is not None and bad_threshold is not None:
            if not reverse:
                if num >= good_threshold:
                    return f"[green]{value_str}[/green]"
                elif num <= bad_threshold:
                    return f"[red]{value_str}[/red]"
                else:
                    return f"[yellow]{value_str}[/yellow]"
            else:
                if num <= good_threshold:
                    return f"[green]{value_str}[/green]"
                elif num >= bad_threshold:
                    return f"[red]{value_str}[/red]"
                else:
                    return f"[yellow]{value_str}[/yellow]"
        
        return value_str
    except Exception:
        return str(value)


def format_status(status: str) -> str:
    """Format status with color and icon.
    
    Args:
        status: Status string
    
    Returns:
        Formatted status with markup
    """
    status_lower = status.lower()
    
    status_map = {
        "running": "[yellow]🟡 Running[/yellow]",
        "complete": "[green]🟢 Complete[/green]",
        "failed": "[red]🔴 Failed[/red]",
        "pending": "[dim]⚪ Pending[/dim]",
        "success": "[green]✅ Success[/green]",
        "error": "[red]❌ Error[/red]",
        "warning": "[yellow]⚠️ Warning[/yellow]",
    }
    
    return status_map.get(status_lower, status)


def format_boolean(value: bool, true_text: str = "Yes", false_text: str = "No") -> str:
    """Format boolean as text.
    
    Args:
        value: Boolean value
        true_text: Text for True
        false_text: Text for False
    
    Returns:
        Formatted boolean string
    """
    return true_text if value else false_text


def format_gate_status(passes: bool) -> str:
    """Format gate validation status.
    
    Args:
        passes: Whether gates passed
    
    Returns:
        Formatted status with icon and color
    """
    if passes:
        return "[green]✓ PASS[/green]"
    else:
        return "[red]✗ FAIL[/red]"


def format_rank(rank: int) -> str:
    """Format rank with medal emoji for top 3.
    
    Args:
        rank: Rank number
    
    Returns:
        Formatted rank string
    """
    if rank == 1:
        return "🥇"
    elif rank == 2:
        return "🥈"
    elif rank == 3:
        return "🥉"
    else:
        return str(rank)


def format_params_dict(params: dict[str, Any], max_items: int = 3) -> str:
    """Format parameters dictionary as compact string.
    
    Args:
        params: Parameters dictionary
        max_items: Maximum number of items to show
    
    Returns:
        Formatted parameters string
    """
    if not params:
        return "N/A"
    
    items = []
    for i, (key, value) in enumerate(params.items()):
        if i >= max_items:
            items.append("...")
            break
        
        if isinstance(value, float):
            items.append(f"{key}={value:.3f}")
        else:
            items.append(f"{key}={value}")
    
    return ", ".join(items)


def calculate_trend(current: float, previous: float) -> float:
    """Calculate percentage trend between two values.
    
    Args:
        current: Current value
        previous: Previous value
    
    Returns:
        Percentage change
    """
    if previous == 0:
        return 0.0
    
    return ((current - previous) / previous) * 100


def get_progress_color(progress: float) -> str:
    """Get color for progress value.
    
    Args:
        progress: Progress percentage (0-100)
    
    Returns:
        Color name
    """
    if progress >= 75:
        return "green"
    elif progress >= 50:
        return "yellow"
    elif progress >= 25:
        return "orange"
    else:
        return "red"


def format_elapsed_time(start_time: datetime) -> str:
    """Format elapsed time from start.
    
    Args:
        start_time: Start datetime
    
    Returns:
        Formatted elapsed time
    """
    elapsed = datetime.now(timezone.utc) - start_time
    return format_duration(start_time, datetime.now(timezone.utc))

