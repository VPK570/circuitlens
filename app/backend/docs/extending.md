# Extending CircuitLens

## Adding a New Component Type

### 1. Add the enum value

In `app/schemas/circuit_payload.py`, add to `ComponentType`:

```python
class ComponentType(str, Enum):
    RESISTOR = "resistor"
    CAPACITOR = "capacitor"  # new
```

### 2. Write the netlist generator

In `app/simulation/netlist_generator.py`, write a function matching the signature `(comp: Component, ctx: NetlistContext) -> None`:

```python
def _gen_capacitor(comp: Component, ctx: NetlistContext) -> None:
    ref = ctx.next_ref("C")
    n1 = ctx.node_name(ctx.pin_node_id(comp, 0))
    n2 = ctx.node_name(ctx.pin_node_id(comp, 1))
    value = _resolve_value(comp, default="1u", ctx=ctx)
    ctx.lines.append(f"{ref} {n1} {n2} {value}")
```

### 3. Register it

Add the registry entry:

```python
_GENERATORS = {
    ComponentType.RESISTOR: _gen_resistor,
    ComponentType.CAPACITOR: _gen_capacitor,  # new
    ...
}
```

That's it — no if/elif chains, no switch statements.

## Adding a New Detector Stub

Pipeline detector stubs live in `app/pipeline/breadboard/detector.py`, `app/pipeline/components/detector.py`, `app/pipeline/wires/detector.py`.

Each stub currently hardcodes a single entity and advances the pipeline stage. To make it real, replace the hardcoded return with your model's output.

## Swapping the Repository Backend

1. Implement the `CircuitRepository` Protocol (see `app/db/repositories/circuit_repo.py`)
2. Wire it into `app/dependencies.py` by replacing the `InMemoryCircuitRepo` instance
3. All API endpoints reference `CircuitRepoDep`, so no endpoint code changes

## Overriding VLM Fallback

The VLM fallback lives in `app/pipeline/vlm/fallback.py`. It calls Gemini Vision with low-confidence items. To use a different provider:

1. Set `VLM_PROVIDER` to your provider identifier
2. Create a client module under `app/pipeline/vlm/`
3. Wire it into the orchestrator at `app/pipeline/orchestrator.py`
