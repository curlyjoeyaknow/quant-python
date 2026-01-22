"""Custom exception classes for QuantBot Lab.

This module defines structured exception hierarchy for better error handling
and debugging. All custom exceptions should inherit from QuantBotError.
"""


class QuantBotError(Exception):
    """Base exception for all QuantBot errors."""
    
    def __init__(self, message: str, context: dict = None):
        """Initialize exception with message and optional context.
        
        Args:
            message: Human-readable error message
            context: Optional dictionary with additional context (run_id, params, etc.)
        """
        super().__init__(message)
        self.message = message
        self.context = context or {}
    
    def __str__(self) -> str:
        """String representation with context."""
        if self.context:
            context_str = ", ".join(f"{k}={v}" for k, v in self.context.items())
            return f"{self.message} (context: {context_str})"
        return self.message


# Data Layer Exceptions
class DataLayerError(QuantBotError):
    """Base exception for data layer errors."""
    pass


class ConnectionError(DataLayerError):
    """Raised when database connection fails."""
    pass


class SchemaError(DataLayerError):
    """Raised when schema validation fails."""
    pass


class CoverageError(DataLayerError):
    """Raised when data coverage is insufficient."""
    pass


class InsufficientCoverageError(CoverageError):
    """Raised when OHLCV coverage is below threshold."""
    pass


# Materialization Exceptions
class MaterializationError(QuantBotError):
    """Base exception for materialization errors."""
    pass


class FingerprintMismatchError(MaterializationError):
    """Raised when fingerprint validation fails."""
    pass


# Plugin Exceptions
class PluginError(QuantBotError):
    """Base exception for plugin errors."""
    pass


class PluginNotFoundError(PluginError):
    """Raised when plugin is not found in registry."""
    pass


class PluginExecutionError(PluginError):
    """Raised when plugin execution fails."""
    pass


class NonDeterministicPluginError(PluginError):
    """Raised when plugin produces non-deterministic results."""
    pass


# Simulation Exceptions
class SimulationError(QuantBotError):
    """Base exception for simulation errors."""
    pass


class ExecutionError(SimulationError):
    """Raised when trade execution fails."""
    pass


class PositionError(SimulationError):
    """Raised when position state is invalid."""
    pass


# Optimization Exceptions
class OptimizationError(QuantBotError):
    """Base exception for optimization errors."""
    pass


class TrialExecutionError(OptimizationError):
    """Raised when optimization trial fails."""
    pass


class GateFailureError(OptimizationError):
    """Raised when trial fails feasibility gates."""
    pass


class ClusteringError(OptimizationError):
    """Raised when parameter clustering fails."""
    pass


class ValidationError(OptimizationError):
    """Raised when stress lane validation fails."""
    pass


# Contract Exceptions
class ContractError(QuantBotError):
    """Base exception for contract violations."""
    pass


class RunSpecError(ContractError):
    """Raised when RunSpec is invalid."""
    pass


class ReproductionError(ContractError):
    """Raised when reproduction fails."""
    pass


# Configuration Exceptions
class ConfigError(QuantBotError):
    """Base exception for configuration errors."""
    pass


class InvalidParameterError(ConfigError):
    """Raised when parameter value is invalid."""
    pass


# I/O Exceptions
class FileOperationError(QuantBotError):
    """Base exception for file operation errors."""
    pass


class ParquetReadError(FileOperationError):
    """Raised when Parquet file cannot be read."""
    pass


class ParquetWriteError(FileOperationError):
    """Raised when Parquet file cannot be written."""
    pass

