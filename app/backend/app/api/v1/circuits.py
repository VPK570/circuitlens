"""
Circuits API — core CRUD + review gate + netlist/simulation triggers.

Endpoints:
  GET    /circuits                    list circuits
  POST   /circuits                    create (empty shell, image_url required)
  GET    /circuits/{id}               fetch single circuit
  PATCH  /circuits/{id}               apply CircuitPayloadPatch (human edits)
  DELETE /circuits/{id}               delete circuit
  POST   /circuits/{id}/approve       human review gate — sets ground/power nodes
  POST   /circuits/{id}/netlist       generate SPICE netlist (must be approved)
  POST   /circuits/{id}/simulate      run ngspice on existing netlist
"""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from fastapi import APIRouter, HTTPException, status

from app.core.exceptions import (
    CircuitNotFoundError,
    CircuitNotReadyError,
    DatabaseError,
    InvalidPatchError,
    NetlistGenerationError,
    ReviewAlreadyApprovedError,
    SpiceRunnerError,
)
from app.dependencies import CircuitRepoDep
from app.schemas.circuit_payload import (
    CircuitPayload,
    CircuitPayloadPatch,
    PipelineStage,
    Provenance,
    ReviewApproval,
    SourceType,
)
from app.schemas.netlist import NetlistGenerateRequest, NetlistResponse
from app.schemas.simulation import SimulationResponse, SimulationRunRequest
from app.simulation.netlist_generator import generate_netlist
from app.simulation.spice_runner import run_simulation

router = APIRouter(prefix="/circuits", tags=["circuits"])


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _http_from(exc: Exception) -> HTTPException:
    """Map domain exceptions to FastAPI HTTP responses."""
    if isinstance(exc, CircuitNotFoundError):
        return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    if isinstance(exc, CircuitNotReadyError):
        return HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))
    if isinstance(exc, ReviewAlreadyApprovedError):
        return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
    if isinstance(exc, InvalidPatchError):
        return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    if isinstance(exc, (NetlistGenerationError, SpiceRunnerError)):
        return HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))
    if isinstance(exc, DatabaseError):
        return HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database error — try again later.",
        )
    # unexpected
    raise exc


# ---------------------------------------------------------------------------
# Circuit CRUD
# ---------------------------------------------------------------------------

from pydantic import BaseModel


class CircuitCreateBody(BaseModel):
    image_url: str


@router.get("", response_model=list[CircuitPayload])
async def list_circuits(
    repo: CircuitRepoDep,
    limit: int = 50,
    offset: int = 0,
) -> list[CircuitPayload]:
    try:
        return await repo.list_all(limit=limit, offset=offset)
    except DatabaseError as exc:
        raise _http_from(exc)


@router.post("", response_model=CircuitPayload, status_code=status.HTTP_201_CREATED)
async def create_circuit(
    body: CircuitCreateBody,
    repo: CircuitRepoDep,
) -> CircuitPayload:
    payload = CircuitPayload(
        id=f"circuit_{uuid4().hex[:8]}",
        image_url=body.image_url,
        stage=PipelineStage.UPLOADED,
        version=1,
    )
    try:
        return await repo.save(payload)
    except DatabaseError as exc:
        raise _http_from(exc)


@router.get("/{circuit_id}", response_model=CircuitPayload)
async def get_circuit(circuit_id: str, repo: CircuitRepoDep) -> CircuitPayload:
    try:
        return await repo.get(circuit_id)
    except (CircuitNotFoundError, DatabaseError) as exc:
        raise _http_from(exc)


@router.patch("/{circuit_id}", response_model=CircuitPayload)
async def patch_circuit(
    circuit_id: str,
    patch: CircuitPayloadPatch,
    repo: CircuitRepoDep,
) -> CircuitPayload:
    try:
        payload = await repo.get(circuit_id)
    except (CircuitNotFoundError, DatabaseError) as exc:
        raise _http_from(exc)

    try:
        # Apply patch ----------------------------------------------------
        # Add components
        existing_comp_ids = {c.id for c in payload.components}
        for comp in patch.add_components:
            if comp.id in existing_comp_ids:
                raise InvalidPatchError(f"Component '{comp.id}' already exists.")
            payload.components.append(comp)

        # Update components
        comp_map = {c.id: c for c in payload.components}
        for update in patch.update_components:
            if update.id not in comp_map:
                raise InvalidPatchError(f"Component '{update.id}' not found.")
            comp_map[update.id] = update
        payload.components = list(comp_map.values())

        # Remove components
        remove_set = set(patch.remove_component_ids)
        payload.components = [c for c in payload.components if c.id not in remove_set]

        # Add wires
        existing_wire_ids = {w.id for w in payload.wires}
        for wire in patch.add_wires:
            if wire.id in existing_wire_ids:
                raise InvalidPatchError(f"Wire '{wire.id}' already exists.")
            payload.wires.append(wire)

        # Update wires
        wire_map = {w.id: w for w in payload.wires}
        for update in patch.update_wires:
            if update.id not in wire_map:
                raise InvalidPatchError(f"Wire '{update.id}' not found.")
            wire_map[update.id] = update
        payload.wires = list(wire_map.values())

        # Remove wires
        remove_wire_set = set(patch.remove_wire_ids)
        payload.wires = [w for w in payload.wires if w.id not in remove_wire_set]

        payload.version += 1

    except InvalidPatchError as exc:
        raise _http_from(exc)

    try:
        return await repo.save(payload)
    except DatabaseError as exc:
        raise _http_from(exc)


@router.delete("/{circuit_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_circuit(circuit_id: str, repo: CircuitRepoDep) -> None:
    try:
        await repo.delete(circuit_id)
    except (CircuitNotFoundError, DatabaseError) as exc:
        raise _http_from(exc)


# ---------------------------------------------------------------------------
# Human Review Gate
# ---------------------------------------------------------------------------

@router.post("/{circuit_id}/approve", response_model=CircuitPayload)
async def approve_circuit(
    circuit_id: str,
    approval: ReviewApproval,
    repo: CircuitRepoDep,
) -> CircuitPayload:
    try:
        payload = await repo.get(circuit_id)
    except (CircuitNotFoundError, DatabaseError) as exc:
        raise _http_from(exc)

    if payload.review_approved:
        raise _http_from(ReviewAlreadyApprovedError(circuit_id))

    # Validate ground node exists in payload
    node_map = {n.id: n for n in payload.nodes}
    if approval.confirmed_ground_node_id not in node_map:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Ground node '{approval.confirmed_ground_node_id}' not found in circuit.",
        )
    for pid in approval.confirmed_power_node_ids:
        if pid not in node_map:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Power node '{pid}' not found in circuit.",
            )

    human_provenance = Provenance(source=SourceType.HUMAN, confidence=1.0)

    # Set ground
    ground_node = node_map[approval.confirmed_ground_node_id]
    ground_node.is_ground = True
    ground_node.provenance = human_provenance

    # Set power nodes
    for pid in approval.confirmed_power_node_ids:
        node_map[pid].is_power = True
        node_map[pid].provenance = human_provenance

    payload.nodes = list(node_map.values())
    payload.review_approved = True
    payload.reviewed_at = datetime.now(timezone.utc)
    payload.reviewer_notes = approval.reviewer_notes
    payload.stage = PipelineStage.PENDING_REVIEW  # gate passed — caller triggers netlist next
    payload.version += 1

    try:
        return await repo.save(payload)
    except DatabaseError as exc:
        raise _http_from(exc)


# ---------------------------------------------------------------------------
# Netlist generation
# ---------------------------------------------------------------------------

@router.post("/{circuit_id}/netlist", response_model=NetlistResponse)
async def generate_circuit_netlist(
    circuit_id: str,
    body: NetlistGenerateRequest,
    repo: CircuitRepoDep,
) -> NetlistResponse:
    try:
        payload = await repo.get(circuit_id)
    except (CircuitNotFoundError, DatabaseError) as exc:
        raise _http_from(exc)

    ready, reasons = payload.is_ready_for_netlist()
    if not ready:
        raise _http_from(CircuitNotReadyError(reasons))

    try:
        netlist_text, warnings = generate_netlist(payload)
    except NetlistGenerationError as exc:
        raise _http_from(exc)

    payload.stage = PipelineStage.NETLIST_GENERATED
    payload.version += 1

    try:
        await repo.save(payload)
    except DatabaseError as exc:
        raise _http_from(exc)

    return NetlistResponse(
        circuit_id=circuit_id,
        version=payload.version,
        netlist_text=netlist_text,
        warnings=warnings,
    )


# ---------------------------------------------------------------------------
# Simulation
# ---------------------------------------------------------------------------

@router.post("/{circuit_id}/simulate", response_model=SimulationResponse)
async def simulate_circuit(
    circuit_id: str,
    body: SimulationRunRequest,
    repo: CircuitRepoDep,
) -> SimulationResponse:
    try:
        payload = await repo.get(circuit_id)
    except (CircuitNotFoundError, DatabaseError) as exc:
        raise _http_from(exc)

    if payload.stage not in (
        PipelineStage.NETLIST_GENERATED,
        PipelineStage.SIMULATED,
        PipelineStage.VERIFIED,
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Netlist must be generated before simulation. POST /netlist first.",
        )

    if payload.simulation is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="No netlist text found on payload. Generate netlist first.",
        )

    try:
        result = run_simulation(payload.simulation.netlist_text)
    except SpiceRunnerError as exc:
        raise _http_from(exc)

    payload.simulation = result
    payload.stage = PipelineStage.SIMULATED
    payload.version += 1

    try:
        await repo.save(payload)
    except DatabaseError as exc:
        raise _http_from(exc)

    return SimulationResponse(
        circuit_id=circuit_id,
        version=payload.version,
        success=result.success,
        node_voltages=result.node_voltages,
        branch_currents=result.branch_currents,
        warnings=result.warnings,
        errors=result.errors,
        raw_output=result.raw_output,
    )
