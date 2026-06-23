"""
Converts an approved CircuitPayload into a SPICE netlist (ngspice-compatible
syntax). Assumes payload.is_ready_for_netlist() has already returned True —
this module does NOT re-check human approval; that's the API layer's job
(see api/v1/simulate.py). This module only refuses to run on structurally
invalid graphs (dangling pins, no ground), which is a different kind of
error than "unapproved."

Design: a registry of per-ComponentType generator functions, so adding a
new component (e.g. inductor, IC subckt) means adding one function + one
registry entry, not touching a big if/elif chain.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from app.schemas.circuit_payload import (
    CircuitPayload,
    Component,
    ComponentType,
    Node,
)


class NetlistGenerationError(Exception):
    """Raised for structural problems that make netlist generation impossible
    (as opposed to ones that just need a human warning)."""


@dataclass
class NetlistContext:
    """Accumulates netlist lines + bookkeeping while walking components."""

    payload: CircuitPayload
    lines: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    _ref_counters: dict[str, int] = field(default_factory=dict)

    def next_ref(self, prefix: str) -> str:
        """SPICE reference names: R1, R2, LED1, Q1... per-prefix counters."""
        self._ref_counters[prefix] = self._ref_counters.get(prefix, 0) + 1
        return f"{prefix}{self._ref_counters[prefix]}"

    def node_name(self, node_id: str | None) -> str:
        """Maps an internal Node.id to a SPICE node name. Ground is always
        '0' per SPICE convention, regardless of our internal label."""
        if node_id is None:
            raise NetlistGenerationError("Encountered a pin with no resolved node.")
        node = next((n for n in self.payload.nodes if n.id == node_id), None)
        if node is None:
            raise NetlistGenerationError(f"Node id {node_id} not found in payload.")
        if node.is_ground:
            return "0"
        # Use the human-readable label if set, else the raw id — must be a
        # valid SPICE identifier (no spaces); ids are already safe (uuid hex).
        return node.label or node.id

    def pin_node_id(self, component: Component, pin_index: int) -> str | None:
        """Resolve which Node a given pin belongs to, by checking which
        node's member_pin_ids contains this pin's id."""
        pin = next((p for p in component.pins if p.pin_index == pin_index), None)
        if pin is None:
            return None
        for node in self.payload.nodes:
            if pin.id in node.member_pin_ids:
                return node.id
        return None


# Per-component generator functions

def _gen_resistor(comp: Component, ctx: NetlistContext) -> None:
    ref = ctx.next_ref("R")
    n1 = ctx.node_name(ctx.pin_node_id(comp, 0))
    n2 = ctx.node_name(ctx.pin_node_id(comp, 1))
    value = _resolve_value(comp, default="1k", ctx=ctx)
    ctx.lines.append(f"{ref} {n1} {n2} {value}")


def _gen_capacitor(comp: Component, ctx: NetlistContext) -> None:
    ref = ctx.next_ref("C")
    n1 = ctx.node_name(ctx.pin_node_id(comp, 0))
    n2 = ctx.node_name(ctx.pin_node_id(comp, 1))
    value = _resolve_value(comp, default="1u", ctx=ctx)
    ctx.lines.append(f"{ref} {n1} {n2} {value}")


def _gen_diode(comp: Component, ctx: NetlistContext) -> None:
    ref = ctx.next_ref("D")
    # SPICE diode order is Anode, Cathode — pin_role disambiguates orientation
    # since we can't assume pin_index 0/1 maps to anode/cathode reliably.
    anode_idx, cathode_idx = _resolve_polarity_pins(comp, ctx, role_a="anode", role_b="cathode")
    n_a = ctx.node_name(ctx.pin_node_id(comp, anode_idx))
    n_k = ctx.node_name(ctx.pin_node_id(comp, cathode_idx))
    model = "D1N4148"  # generic default; swap if value specifies a model
    ctx.lines.append(f"{ref} {n_a} {n_k} {model}")


def _gen_led(comp: Component, ctx: NetlistContext) -> None:
    ref = ctx.next_ref("LED")
    anode_idx, cathode_idx = _resolve_polarity_pins(comp, ctx, role_a="anode", role_b="cathode")
    n_a = ctx.node_name(ctx.pin_node_id(comp, anode_idx))
    n_k = ctx.node_name(ctx.pin_node_id(comp, cathode_idx))
    # Model LEDs as an ideal diode + forward voltage approximation via a
    # generic diode model; refine later with proper LED .model cards.
    model = "DLED"
    ctx.lines.append(f"{ref} {n_a} {n_k} {model}")


def _gen_transistor_npn(comp: Component, ctx: NetlistContext) -> None:
    ref = ctx.next_ref("Q")
    c_idx = _pin_index_for_role(comp, "collector", default=0)
    b_idx = _pin_index_for_role(comp, "base", default=1)
    e_idx = _pin_index_for_role(comp, "emitter", default=2)
    n_c = ctx.node_name(ctx.pin_node_id(comp, c_idx))
    n_b = ctx.node_name(ctx.pin_node_id(comp, b_idx))
    n_e = ctx.node_name(ctx.pin_node_id(comp, e_idx))
    model = comp.value or "QNPN_GENERIC"  # e.g. "BC547" if value carries it
    ctx.lines.append(f"{ref} {n_c} {n_b} {n_e} {model}")


def _gen_transistor_pnp(comp: Component, ctx: NetlistContext) -> None:
    ref = ctx.next_ref("Q")
    c_idx = _pin_index_for_role(comp, "collector", default=0)
    b_idx = _pin_index_for_role(comp, "base", default=1)
    e_idx = _pin_index_for_role(comp, "emitter", default=2)
    n_c = ctx.node_name(ctx.pin_node_id(comp, c_idx))
    n_b = ctx.node_name(ctx.pin_node_id(comp, b_idx))
    n_e = ctx.node_name(ctx.pin_node_id(comp, e_idx))
    model = comp.value or "QPNP_GENERIC"
    ctx.lines.append(f"{ref} {n_c} {n_b} {n_e} {model}")


def _gen_battery(comp: Component, ctx: NetlistContext) -> None:
    ref = ctx.next_ref("V")
    pos_idx = _pin_index_for_role(comp, "positive", default=0)
    neg_idx = _pin_index_for_role(comp, "negative", default=1)
    n_pos = ctx.node_name(ctx.pin_node_id(comp, pos_idx))
    n_neg = ctx.node_name(ctx.pin_node_id(comp, neg_idx))
    voltage = _resolve_value(comp, default="9", ctx=ctx)
    ctx.lines.append(f"{ref} {n_pos} {n_neg} DC {voltage}")


def _gen_switch(comp: Component, ctx: NetlistContext) -> None:
    ref = ctx.next_ref("SW")
    n1 = ctx.node_name(ctx.pin_node_id(comp, 0))
    n2 = ctx.node_name(ctx.pin_node_id(comp, 1))
    # Model as a switch with a control voltage source; default closed.
    ctx.lines.append(f"{ref} {n1} {n2} SCLOSED")
    ctx.warnings.append(
        f"{ref}: switch state assumed CLOSED — no UI control wired yet."
    )


def _gen_potentiometer(comp: Component, ctx: NetlistContext) -> None:
    # Model as two series resistors split at wiper position (default midpoint
    # until the editor exposes a wiper-position control).
    ref = ctx.next_ref("RPOT")
    n1 = ctx.node_name(ctx.pin_node_id(comp, 0))
    wiper = ctx.node_name(ctx.pin_node_id(comp, 1))
    n2 = ctx.node_name(ctx.pin_node_id(comp, 2))
    total = _resolve_value(comp, default="10k", ctx=ctx)
    ctx.lines.append(f"{ref}A {n1} {wiper} {total}/2")
    ctx.lines.append(f"{ref}B {wiper} {n2} {total}/2")
    ctx.warnings.append(f"{ref}: wiper position assumed at midpoint (50%).")


def _gen_photoresistor(comp: Component, ctx: NetlistContext) -> None:
    ref = ctx.next_ref("RLDR")
    n1 = ctx.node_name(ctx.pin_node_id(comp, 0))
    n2 = ctx.node_name(ctx.pin_node_id(comp, 1))
    # LDR resistance is light-dependent — no sensor input in a static sim,
    # so default to a mid-range dark-ish resistance and warn.
    value = _resolve_value(comp, default="10k", ctx=ctx)
    ctx.lines.append(f"{ref} {n1} {n2} {value}")
    ctx.warnings.append(
        f"{ref}: photoresistor modeled as a fixed resistor ({value}) — "
        "light-dependent behavior is not simulated."
    )


_GENERATORS = {
    ComponentType.RESISTOR: _gen_resistor,
    ComponentType.LED: _gen_led,
    ComponentType.BATTERY: _gen_battery,  # needed as the power source for any test circuit
    # --- Deferred: implemented below but not yet registered. Uncomment as
    # each component type is actually needed. Keeping the functions defined
    # (not deleted) so this is a one-line change later, not a rewrite. ---
    # ComponentType.CAPACITOR: _gen_capacitor,
    # ComponentType.DIODE: _gen_diode,
    # ComponentType.TRANSISTOR_NPN: _gen_transistor_npn,
    # ComponentType.TRANSISTOR_PNP: _gen_transistor_pnp,
    # ComponentType.SWITCH: _gen_switch,
    # ComponentType.POTENTIOMETER: _gen_potentiometer,
    # ComponentType.PHOTORESISTOR: _gen_photoresistor,
}


# Helpers

def _resolve_value(comp: Component, default: str, ctx: NetlistContext) -> str:
    if comp.value:
        return comp.value
    ctx.warnings.append(
        f"{comp.id} ({comp.type.value}): no value detected, defaulting to {default}."
    )
    return default


def _pin_index_for_role(comp: Component, role: str, default: int) -> int:
    pin = next((p for p in comp.pins if p.pin_role == role), None)
    return pin.pin_index if pin else default


def _resolve_polarity_pins(
    comp: Component, ctx: NetlistContext, role_a: str, role_b: str
) -> tuple[int, int]:
    idx_a = next((p.pin_index for p in comp.pins if p.pin_role == role_a), None)
    idx_b = next((p.pin_index for p in comp.pins if p.pin_role == role_b), None)
    if idx_a is None or idx_b is None:
        ctx.warnings.append(
            f"{comp.id}: polarity ({role_a}/{role_b}) not confirmed — "
            "assuming pin order 0/1, may be reversed."
        )
        return 0, 1
    return idx_a, idx_b


# Entry point

def generate_netlist(payload: CircuitPayload, title: str | None = None) -> tuple[str, list[str]]:
  
    if not any(n.is_ground for n in payload.nodes):
        raise NetlistGenerationError(
            "No ground node present — netlist generation requires an "
            "approved ground node. Call /approve before generating."
        )

    ctx = NetlistContext(payload=payload)
    ctx.lines.append(f"* {title or payload.id} — generated by circuitlens")
    ctx.lines.append(f"* version {payload.version}")

    for comp in payload.components:
        generator = _GENERATORS.get(comp.type)
        if generator is None:
            ctx.warnings.append(
                f"{comp.id}: no netlist generator for type '{comp.type.value}' — skipped."
            )
            continue
        try:
            generator(comp, ctx)
        except NetlistGenerationError:
            raise
        except Exception as exc:  # noqa: BLE001 — convert unexpected errors to a clear one
            raise NetlistGenerationError(
                f"Failed generating netlist for {comp.id} ({comp.type.value}): {exc}"
            ) from exc

    # Default analysis — operating point. Transient/AC analyses can be added
    # later as optional params once the editor exposes simulation controls.
    ctx.lines.append(".op")
    ctx.lines.append(".end")

    return "\n".join(ctx.lines), ctx.warnings
