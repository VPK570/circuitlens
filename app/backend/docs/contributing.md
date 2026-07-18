# Contributing

## Workflow

1. Create a branch from `main`
2. Make changes
3. Run lint, format, typecheck, and tests
4. Open a PR

## Code Style

```sh
ruff check app/          # lint (E, F, I, UP, B, SIM, line-length=100)
ruff format --check app/ # format check
mypy app/                # typecheck (Pydantic plugin, py311)
```

Run all four before pushing. Config is in `pyproject.toml`.

## Test Conventions

Tests live in `tests/unit/` and `tests/integration/`. Run:

```sh
pytest -m unit            # fast unit tests (no infra needed)
pytest -m integration     # needs Redis/SurrealDB
pytest                    # default: -v --tb=short --strict-markers, asyncio_mode=auto
```

Naming: `test_<thing>_<scenario>` (e.g. `test_netlist_generator_resistor_simple`).

Guidelines:

- Prefer `assert`-based tests, no heavy test frameworks or fixtures
- Use `SpiceRunner` with injectable `executor` for simulation tests — never need real ngspice
- Test against hand-built `CircuitPayload` objects (ML pipeline not required for unit tests)
- Repository tests use `InMemoryCircuitRepo`, not real SurrealDB
- Integration tests that need Redis use `fakeredis` for local runs

## PR Template

```
## Summary
<1-3 bullet points describing the change>

## Test Plan
- [ ] Unit tests pass
- [ ] Integration tests pass (if applicable)
- [ ] `ruff check` and `mypy` are clean
```
