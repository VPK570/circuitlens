"""Prompt construction for the RAG chatbot."""

from __future__ import annotations

import json

from app.schemas.chat import ChatMessage
from app.schemas.circuit_payload import CircuitPayload


SYSTEM_PROMPT = """You are CircuitLens Assistant, an expert in electronics and breadboard circuits.

You help users understand, debug, and improve their circuits. You have access to:
- The full circuit topology (components, wires, nodes)
- SPICE simulation results (node voltages, branch currents)
- The conversation history

Guidelines:
- Be concise and technically accurate
- Reference specific component IDs and node labels from the circuit when relevant
- If simulation results are available, use them to ground your answers in measured values
- If asked about something outside the circuit context, answer from general electronics knowledge
- Never suggest changes that would violate the human review gate (ground/power reassignment must go through the review flow)
"""


def build_user_message(
    payload: CircuitPayload,
    history: list[ChatMessage],
    user_message: str,
) -> str:
    components_summary = [
        {
            "id": c.id,
            "type": c.type.value,
            "value": f"{c.value} {c.value_unit}" if c.value else "unknown",
        }
        for c in payload.components
    ]

    nodes_summary = [
        {
            "id": n.id,
            "label": n.label,
            "is_ground": n.is_ground,
            "is_power": n.is_power,
        }
        for n in payload.nodes
    ]

    sim_summary = None
    if payload.simulation and payload.simulation.success:
        sim_summary = {
            "node_voltages": payload.simulation.node_voltages,
            "branch_currents": payload.simulation.branch_currents,
            "warnings": payload.simulation.warnings,
        }

    context = {
        "circuit_id": payload.id,
        "stage": payload.stage.value,
        "components": components_summary,
        "nodes": nodes_summary,
        "simulation": sim_summary,
    }

    history_text = ""
    if history:
        history_text = "\n## Conversation so far\n"
        for msg in history[-10:]:
            history_text += f"{msg.role.value.upper()}: {msg.content}\n"

    return f"""## Circuit context
{json.dumps(context, indent=2)}
{history_text}
## User question
{user_message}
"""
