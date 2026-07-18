"""CircuitLens application exceptions."""

from __future__ import annotations


class CircuitLensError(Exception):
    """Base exception for all CircuitLens errors."""


class CircuitNotFoundError(CircuitLensError):
    def __init__(self, circuit_id: str) -> None:
        self.circuit_id = circuit_id
        super().__init__(f"Circuit '{circuit_id}' not found.")


class CircuitNotReadyError(CircuitLensError):
    def __init__(self, reasons: list[str]) -> None:
        self.reasons = reasons
        super().__init__("Circuit not ready: " + "; ".join(reasons))


class ReviewAlreadyApprovedError(CircuitLensError):
    def __init__(self, circuit_id: str) -> None:
        self.circuit_id = circuit_id
        super().__init__(f"Circuit '{circuit_id}' is already approved.")


class InvalidPatchError(CircuitLensError):
    def __init__(self, detail: str) -> None:
        super().__init__(detail)


class NetlistGenerationError(CircuitLensError):
    """Structural failure during netlist generation."""


class SpiceRunnerError(CircuitLensError):
    """ngspice execution or result-parsing failure."""


class DatabaseError(CircuitLensError):
    """SurrealDB or Redis operation failed."""
