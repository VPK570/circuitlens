# API Reference

Base URL: `http://localhost:8000/api/v1`

Auth: `X-API-Key` header (leave `API_KEY` empty in `.env` to disable).

## Circuits

### `GET /circuits`

List all circuits.

```sh
curl localhost:8000/api/v1/circuits
```

### `POST /circuits`

Create a new circuit (empty shell).

```sh
curl -X POST localhost:8000/api/v1/circuits \
  -H "Content-Type: application/json" \
  -d '{"image_url": "https://example.com/photo.jpg"}'
```

Returns `CircuitPayload` with stage `uploaded`.

### `GET /circuits/{id}`

Fetch a single circuit.

### `PATCH /circuits/{id}`

Apply human edits. Body is `CircuitPayloadPatch` with optional lists:

```json
{
  "add_components": [...],
  "update_components": [...],
  "remove_component_ids": [...],
  "add_wires": [...],
  "update_wires": [...],
  "remove_wire_ids": [...]
}
```

### `DELETE /circuits/{id}`

Delete a circuit. Returns 204.

## Human Review Gate

### `POST /circuits/{id}/approve`

**The only way** to set `is_ground`/`is_power` on nodes. Body:

```json
{
  "confirmed_ground_node_id": "node_abc123",
  "confirmed_power_node_ids": ["node_def456"],
  "reviewer_notes": "LED orientation looks correct"
}
```

Sets provenance to `human` and advances stage to `pending_review`.

## Netlist & Simulation

### `POST /circuits/{id}/netlist`

Generate SPICE netlist from approved circuit.

```sh
curl -X POST localhost:8000/api/v1/circuits/{id}/netlist \
  -H "Content-Type: application/json" \
  -d '{"force": false}'
```

Returns `{ "circuit_id": "...", "version": 2, "netlist_text": "...", "warnings": [] }`.

### `POST /circuits/{id}/simulate`

Run ngspice on generated netlist.

```sh
curl -X POST localhost:8000/api/v1/circuits/{id}/simulate \
  -H "Content-Type: application/json" \
  -d '{"force": false}'
```

Returns node voltages, branch currents, raw output.

## Pipeline

### `POST /circuits/{id}/process`

Enqueue the full ML pipeline via Celery. Returns a `job_id` for status polling.

### `GET /circuits/{id}/status/{job_id}`

Poll job status. Returns `pending | running | success | failure | revoked`.

## Chat

### `POST /circuits/{id}/chat`

Send a message about a circuit (RAG over simulation results).

```sh
curl -X POST localhost:8000/api/v1/circuits/{id}/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "Why is the LED voltage only 1.2V?"}'
```

Returns `{ "circuit_id": "...", "reply": "...", "history": [...] }`.

### `DELETE /circuits/{id}/chat/history`

Clear chat history for a circuit. Returns 204.

## Health

### `GET /health`

```sh
curl localhost:8000/api/v1/health
# {"status":"ok","version":"0.1.0"}
```
