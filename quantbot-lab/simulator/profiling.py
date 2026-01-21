"""Performance profiling utilities for simulator.

This module provides performance profiling capabilities to identify
bottlenecks and optimize the simulation pipeline.
"""

import cProfile
import logging
import pstats
import time
from contextlib import contextmanager
from functools import wraps
from pathlib import Path
from typing import Any, Callable, Dict, Optional, TextIO

logger = logging.getLogger(__name__)


class PerformanceProfiler:
    """Performance profiler for simulation operations.
    
    Provides timing and profiling capabilities for identifying
    performance bottlenecks in the simulation pipeline.
    """
    
    def __init__(
        self,
        enable_profiling: bool = True,
        profile_output_dir: Optional[Path] = None,
    ):
        """Initialize PerformanceProfiler.
        
        Args:
            enable_profiling: Enable profiling (default: True)
            profile_output_dir: Directory to save profile data (default: current directory)
        """
        self.enable_profiling = enable_profiling
        self.profile_output_dir = profile_output_dir or Path.cwd() / "profiles"
        self.profile_output_dir.mkdir(parents=True, exist_ok=True)
        
        self.timings: Dict[str, float] = {}
        self.call_counts: Dict[str, int] = {}
        self.profiler = cProfile.Profile() if enable_profiling else None
        
        logger.info(
            f"Initialized PerformanceProfiler: "
            f"enable_profiling={enable_profiling}, "
            f"output_dir={self.profile_output_dir}"
        )
    
    @contextmanager
    def time_operation(self, operation_name: str):
        """Context manager to time an operation.
        
        Args:
            operation_name: Name of the operation being timed
        
        Example:
            >>> profiler = PerformanceProfiler()
            >>> with profiler.time_operation("feature_computation"):
            ...     compute_features()
        """
        start_time = time.perf_counter()
        
        try:
            yield
        finally:
            elapsed = time.perf_counter() - start_time
            
            # Track timing
            if operation_name not in self.timings:
                self.timings[operation_name] = 0.0
                self.call_counts[operation_name] = 0
            
            self.timings[operation_name] += elapsed
            self.call_counts[operation_name] += 1
            
            logger.debug(f"Operation '{operation_name}' took {elapsed:.4f}s")
    
    def profile_function(self, func: Callable) -> Callable:
        """Decorator to profile a function.
        
        Args:
            func: Function to profile
        
        Returns:
            Wrapped function with profiling enabled
        
        Example:
            >>> profiler = PerformanceProfiler()
            >>> @profiler.profile_function
            ... def my_function():
            ...     pass
        """
        @wraps(func)
        def wrapper(*args, **kwargs):
            if not self.enable_profiling:
                return func(*args, **kwargs)
            
            operation_name = f"{func.__module__}.{func.__name__}"
            
            with self.time_operation(operation_name):
                if self.profiler:
                    self.profiler.enable()
                    try:
                        result = func(*args, **kwargs)
                    finally:
                        self.profiler.disable()
                    return result
                else:
                    return func(*args, **kwargs)
        
        return wrapper
    
    @contextmanager
    def profile_block(self, block_name: str):
        """Context manager to profile a code block.
        
        Args:
            block_name: Name of the code block
        
        Example:
            >>> profiler = PerformanceProfiler()
            >>> with profiler.profile_block("simulation"):
            ...     run_simulation()
        """
        if not self.enable_profiling or not self.profiler:
            yield
            return
        
        self.profiler.enable()
        
        try:
            with self.time_operation(block_name):
                yield
        finally:
            self.profiler.disable()
    
    def get_timing_summary(self) -> Dict[str, Any]:
        """Get timing summary statistics.
        
        Returns:
            Dictionary with timing statistics
        """
        if not self.timings:
            return {}
        
        total_time = sum(self.timings.values())
        
        # Sort by time (descending)
        sorted_timings = sorted(
            self.timings.items(),
            key=lambda x: x[1],
            reverse=True
        )
        
        summary = {
            "total_time": total_time,
            "operations": [],
        }
        
        for operation_name, elapsed in sorted_timings:
            call_count = self.call_counts.get(operation_name, 1)
            avg_time = elapsed / call_count if call_count > 0 else 0
            percentage = (elapsed / total_time * 100) if total_time > 0 else 0
            
            summary["operations"].append({
                "name": operation_name,
                "total_time": elapsed,
                "call_count": call_count,
                "avg_time": avg_time,
                "percentage": percentage,
            })
        
        return summary
    
    def save_profile_stats(self, filename: str = "profile_stats.stats") -> Path:
        """Save cProfile statistics to file.
        
        Args:
            filename: Output filename
        
        Returns:
            Path to saved profile file
        """
        if not self.profiler:
            logger.warning("Profiler not enabled, cannot save stats")
            return None
        
        profile_path = self.profile_output_dir / filename
        self.profiler.dump_stats(str(profile_path))
        logger.info(f"Saved profile stats to {profile_path}")
        return profile_path
    
    def print_profile_stats(
        self,
        sort_by: str = "cumulative",
        limit: int = 20,
        output: Optional[TextIO] = None,
    ) -> None:
        """Print cProfile statistics.
        
        Args:
            sort_by: Sort key ("cumulative", "time", "calls", etc.)
            limit: Number of lines to print
            output: Output stream (default: stdout)
        """
        if not self.profiler:
            logger.warning("Profiler not enabled, cannot print stats")
            return
        
        stats = pstats.Stats(self.profiler, stream=output)
        stats.sort_stats(sort_by)
        stats.print_stats(limit)
    
    def save_timing_report(self, filename: str = "timing_report.txt") -> Path:
        """Save timing report to file.
        
        Args:
            filename: Output filename
        
        Returns:
            Path to saved report file
        """
        summary = self.get_timing_summary()
        
        if not summary:
            logger.warning("No timing data available")
            return None
        
        report_path = self.profile_output_dir / filename
        
        with open(report_path, "w") as f:
            f.write("Performance Timing Report\n")
            f.write("=" * 80 + "\n\n")
            f.write(f"Total Time: {summary['total_time']:.4f}s\n\n")
            f.write("Operations (sorted by time):\n")
            f.write("-" * 80 + "\n")
            f.write(f"{'Operation':<50} {'Total':>12} {'Calls':>8} {'Avg':>12} {'%':>6}\n")
            f.write("-" * 80 + "\n")
            
            for op in summary["operations"]:
                f.write(
                    f"{op['name']:<50} "
                    f"{op['total_time']:>12.4f}s "
                    f"{op['call_count']:>8} "
                    f"{op['avg_time']:>12.4f}s "
                    f"{op['percentage']:>5.1f}%\n"
                )
        
        logger.info(f"Saved timing report to {report_path}")
        return report_path
    
    def reset(self) -> None:
        """Reset profiling data."""
        self.timings.clear()
        self.call_counts.clear()
        if self.profiler:
            self.profiler = cProfile.Profile()
        logger.debug("Profiling data reset")
    
    def __repr__(self) -> str:
        """String representation."""
        return (
            f"PerformanceProfiler("
            f"enable_profiling={self.enable_profiling}, "
            f"operations_tracked={len(self.timings)})"
        )


# Global profiler instance
_global_profiler: Optional[PerformanceProfiler] = None


def get_profiler() -> PerformanceProfiler:
    """Get or create global profiler instance.
    
    Returns:
        Global PerformanceProfiler instance
    """
    global _global_profiler
    
    if _global_profiler is None:
        _global_profiler = PerformanceProfiler()
    
    return _global_profiler


def set_profiler(profiler: PerformanceProfiler) -> None:
    """Set global profiler instance.
    
    Args:
        profiler: PerformanceProfiler instance
    """
    global _global_profiler
    _global_profiler = profiler


@contextmanager
def profile_operation(operation_name: str):
    """Context manager to profile an operation using global profiler.
    
    Args:
        operation_name: Name of the operation
    
    Example:
        >>> with profile_operation("my_operation"):
        ...     do_work()
    """
    profiler = get_profiler()
    with profiler.profile_block(operation_name):
        yield


def profile(func: Callable) -> Callable:
    """Decorator to profile a function using global profiler.
    
    Args:
        func: Function to profile
    
    Returns:
        Wrapped function
    
    Example:
        >>> @profile
        ... def my_function():
        ...     pass
    """
    profiler = get_profiler()
    return profiler.profile_function(func)

