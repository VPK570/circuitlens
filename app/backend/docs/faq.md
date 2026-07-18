# FAQ

## Why is there no ML yet?

The ML/CV pipeline (YOLO detection, leg detection, wire segmentation) is deferred. Current scope is the schema, netlist generation, simulation, and chatbot — all testable with hand-built payloads. ML will be added once the infra skeleton is stable.

## Do I need ngspice?

Not for development. Simulation is in the optional `simulation` dependency group. Without it, you can still create circuits, run the netlist generator, and use the chatbot. `SpiceRunner.executor` is injectable for testing.

## How do I add a capacitor?

See [docs/extending.md](extending.md) — three steps: add enum value, write generator function, add registry entry.

## What about the Flutter frontend?

The Flutter app is a separate repository that consumes this API. No frontend code lives here.

## Why string IDs instead of integers?

Stable string IDs (`comp_a1b2c3d4`) survive partial updates without invalidating references in netlists, chat history, or version history. Array indices would shift when items are added or removed.

## Why can't the ML set ground/power?

By design. The Human Review Gate ensures that ground and power assignments — which affect the entire simulation — are only set by a human reviewer with `SourceType.HUMAN` provenance. ML can suggest via `suggested_ground`/`suggested_power`.

## Why are some component types commented out?

Resistor, LED, and battery are the three types modeled end-to-end. Other component types have generator functions written and tested in isolation but their registry entries are commented out to prevent accidental activation. Uncomment when needed.
