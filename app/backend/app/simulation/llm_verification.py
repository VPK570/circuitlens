"""
LLM-based post-simulation verification using Google Gemini.

Takes a SimulationResult + the originating CircuitPayload and asks Gemini
to flag physically implausible values (e.g. LED current > 100 mA, negative
voltages on non-inverting rails, open-circuit nodes at unexpected voltages).

Returns an updated SimulationResult with any new warnings appended.
Does NOT modify node_voltages or branch_currents — read-only analysis.
"""

from __future__ import annotations

import json
import logging

import google.generativeai as genai

from app.config import get_settings
from app.schemas.circuit_payload import CircuitPayload, SimulationResult, SourceType, Provenance

logger = logging.getLogger(__name__)


def _build_verification_prompt(payload: CircuitPayload, result: SimulationResult) -> str:
    components_summary = [
        {
            "id": c.id,
            "type": c.type.value,
            "value": c.value,
            "value_unit": c.value_unit,
        }
        for c in payload.components
    ]
    return f"""You are a circuit simulation verification assistant.

A breadboard circuit has been simulated. Your job is to identify physically
implausible or suspicious values in the simulation results.

## Circuit components
{json.dumps(components_summary, indent=2)}

## Simulation results
Node voltages (V): {json.dumps(result.node_voltages, indent=2)}
Branch currents (A): {json.dumps(result.branch_currents, indent=2)}
Existing warnings: {json.dumps(result.warnings)}

## Task
List any physically implausible results as short warning strings.
Examples of issues to flag:
- LED current > 100 mA (likely burnout)
- Any node voltage > supply voltage
- Negative voltages on non-inverting nodes
- Open-circuit nodes at unexpected floating voltages
- Branch currents of exactly 0 A where current is expected

If everything looks reasonable, return an empty list.

Respond with ONLY a JSON array of warning strings, no explanation, no markdown.
Example: ["LED D1 current 250mA exceeds safe limit", "Node N2 voltage 15V exceeds supply"]
If no issues: []
"""


def verify_simulation(
    payload: CircuitPayload,
    result: SimulationResult,
) -> SimulationResult:
    """
    Run Gemini verification over simulation results.
    Appends any new warnings to result.warnings.
    Returns a new SimulationResult (does not mutate in place).
    """
    settings = get_settings()
    genai.configure(api_key=settings.google_api_key)
    model = genai.GenerativeModel(settings.gemini_verification_model)

    prompt = _build_verification_prompt(payload, result)

    try:
        response = model.generate_content(prompt)
        raw = response.text.strip()

        # Strip accidental markdown fences
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
            raw = raw.strip()

        new_warnings: list[str] = json.loads(raw)
        if not isinstance(new_warnings, list):
            raise ValueError("Expected a JSON array")

    except Exception as exc:
        logger.warning("Gemini verification failed: %s", exc)
        new_warnings = [f"LLM verification unavailable: {exc}"]

    combined_warnings = list(result.warnings) + [
        f"[llm-verify] {w}" for w in new_warnings
    ]

    return result.model_copy(
        update={
            "warnings": combined_warnings,
            "provenance": Provenance(
                source=SourceType.SIMULATED,
                confidence=1.0,
                model_name=settings.gemini_verification_model,
            ),
        }
    )
