"""Takes `generate_netlist()` output, runs it via PySpice/ngspice, and
parses results into `SimulationResult`.

PySpice/ngspice live in the optional `simulation` dependency group
(PROJECT_CONTEXT.md §2) — this module must import cleanly even when that
group isn't installed; the ngspice-specific import only happens inside
`_run_with_pyspice`, so callers that inject a stub executor (tests) never
need PySpice present at all.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Callable, Optional

from app.config import settings
from app.schemas.circuit_payload import Provenance, SimulationResult, SourceType

RawAnalysis = object
NetlistExecutor = Callable[[str, int], RawAnalysis]


class SpiceRunnerError(Exception):
    """Raised when the netlist could not be simulated at all (ngspice
    missing, ngspice process failure, malformed netlist rejected by the
    simulator). Distinct from NetlistGenerationError, which is a failure
    *before* simulation is even attempted."""


@dataclass
class SpiceRunner:
    """Thin wrapper around an ngspice invocation.

    `executor` is injectable so unit tests don't need ngspice/PySpice
    installed — see tests/conftest.py for the stub used in CI.
    """

    executor: Optional[NetlistExecutor] = None
    timeout_seconds: int = settings.spice_timeout_seconds

    def run(self, netlist_text: str, netlist_warnings: list[str]) -> SimulationResult:
        executor = self.executor or self._run_with_pyspice
        try:
            raw = executor(netlist_text, self.timeout_seconds)
        except SpiceRunnerError:
            raise
        except Exception as exc:
            raise SpiceRunnerError(f"ngspice invocation failed: {exc}") from exc

        node_voltages, branch_currents, raw_text = self._parse_analysis(raw)

        return SimulationResult(
            netlist_text=netlist_text,
            node_voltages=node_voltages,
            branch_currents=branch_currents,
            warnings=list(netlist_warnings),
            raw_output=raw_text,
            provenance=Provenance(
                source=SourceType.SIMULATED,
                confidence=1.0,
                model_name="ngspice",
            ),
        )

    def _run_with_pyspice(self, netlist_text: str, timeout_seconds: int) -> RawAnalysis:
        try:
            import PySpice.Logging.Logging as _Logging  # noqa: F401
            from PySpice.Spice.Parser import SpiceParser
        except ImportError as exc:
            raise SpiceRunnerError(
                "PySpice is not installed. Install the 'simulation' optional "
                "dependency group to run real simulations."
            ) from exc

        parser = SpiceParser(source=netlist_text)
        circuit = parser.build_circuit()
        simulator = circuit.simulator(temperature=settings.spice_default_temp_celsius)
        try:
            analysis = simulator.operating_point()
        except Exception as exc:
            raise SpiceRunnerError(f"ngspice operating-point analysis failed: {exc}") from exc
        return analysis

    def _parse_analysis(self, raw: RawAnalysis) -> tuple[dict[str, float], dict[str, float], str]:
        if isinstance(raw, dict):
            nodes = raw.get("nodes", {})
            branches = raw.get("branches", {})
            raw_text = raw.get("raw_output", str(raw))
            return (
                {k: float(v) for k, v in nodes.items()},
                {k: float(v) for k, v in branches.items()},
                raw_text,
            )

        node_voltages: dict[str, float] = {}
        branch_currents: dict[str, float] = {}

        nodes = getattr(raw, "nodes", {}) or {}
        for name, waveform in nodes.items():
            node_voltages[str(name)] = self._to_float(waveform)

        branches = getattr(raw, "branches", {}) or {}
        for name, waveform in branches.items():
            branch_currents[str(name)] = self._to_float(waveform)

        return node_voltages, branch_currents, str(raw)

    @staticmethod
    def _to_float(waveform) -> float:
        try:
            return float(waveform[0])
        except (TypeError, IndexError):
            return float(waveform)


_NUMBER_RE = re.compile(r"[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?")


def parse_raw_ngspice_text(raw_output: str) -> dict[str, float]:
    """Best-effort parser for raw ngspice CLI 'print all' style text
    output (used as a fallback when PySpice's structured analysis isn't
    available). Returns {name: value} pairs found on lines of the form
    'name = value' or 'name value'."""
    values: dict[str, float] = {}
    for line in raw_output.splitlines():
        line = line.strip()
        if not line or line.startswith("*"):
            continue
        parts = re.split(r"[=\s]+", line)
        if len(parts) >= 2:
            name, candidate = parts[0], parts[1]
            match = _NUMBER_RE.fullmatch(candidate)
            if match:
                values[name] = float(candidate)
    return values


def run_simulation(
    netlist_text: str,
    warnings: list[str],
    executor: Optional[NetlistExecutor] = None,
) -> SimulationResult:
    """Convenience entry point: `spice_runner.run_simulation(*generate_netlist(payload))`."""
    return SpiceRunner(executor=executor).run(netlist_text, warnings)
