"""Version snapshot/diff structure, tied to `CircuitPayload.version` and
the PATCH/approve flow (PROJECT_CONTEXT.md §4 / §6 item 3).

Stored in SurrealDB. IDs follow the project-wide stable-string-ID
convention (PROJECT_CONTEXT.md §3.4) so references survive partial
updates.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional
from uuid import uuid4

from pydantic import BaseModel, Field

from app.schemas.circuit_payload import CircuitPayload, SourceType


def _new_id(prefix: str) -> str:
    return f"{prefix}_{uuid4().hex[:8]}"


class VersionSnapshot(BaseModel):
    """A single point-in-time capture of a CircuitPayload."""

    id: str = Field(default_factory=lambda: _new_id("snap"))
    circuit_id: str
    version: int
    payload_snapshot: dict[str, Any]
    change_summary: str
    changed_by_source: SourceType
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    @classmethod
    def from_payload(
        cls,
        payload: CircuitPayload,
        change_summary: str,
        changed_by_source: SourceType,
    ) -> "VersionSnapshot":
        return cls(
            circuit_id=payload.id,
            version=payload.version,
            payload_snapshot=payload.model_dump(mode="json"),
            change_summary=change_summary,
            changed_by_source=changed_by_source,
        )

    def to_payload(self) -> CircuitPayload:
        return CircuitPayload.model_validate(self.payload_snapshot)


class VersionHistoryRecord(BaseModel):
    """The SurrealDB record for a circuit's full version history."""

    id: str = Field(default_factory=lambda: _new_id("history"))
    circuit_id: str
    snapshots: list[VersionSnapshot] = Field(default_factory=list)

    def append(
        self,
        payload: CircuitPayload,
        change_summary: str,
        changed_by_source: SourceType,
    ) -> VersionSnapshot:
        if payload.id != self.circuit_id:
            raise ValueError(
                f"Payload circuit id {payload.id!r} does not match history "
                f"record's circuit id {self.circuit_id!r}"
            )
        snap = VersionSnapshot.from_payload(payload, change_summary, changed_by_source)
        self.snapshots.append(snap)
        return snap

    def latest(self) -> Optional[VersionSnapshot]:
        return self.snapshots[-1] if self.snapshots else None

    def get_version(self, version: int) -> Optional[VersionSnapshot]:
        for snap in self.snapshots:
            if snap.version == version:
                return snap
        return None

    def diff(self, version_a: int, version_b: int) -> dict[str, Any]:
        snap_a = self.get_version(version_a)
        snap_b = self.get_version(version_b)
        if snap_a is None or snap_b is None:
            missing = version_a if snap_a is None else version_b
            raise ValueError(f"No snapshot found for version {missing}")

        payload_a = snap_a.to_payload()
        payload_b = snap_b.to_payload()

        result: dict[str, Any] = {}
        for field_name in ("components", "wires", "nodes"):
            result[field_name] = self._diff_collection(
                getattr(payload_a, field_name), getattr(payload_b, field_name)
            )

        result["review_approved"] = (
            None
            if payload_a.review_approved == payload_b.review_approved
            else {"from": payload_a.review_approved, "to": payload_b.review_approved}
        )
        result["stage"] = (
            None
            if payload_a.stage == payload_b.stage
            else {"from": payload_a.stage.value, "to": payload_b.stage.value}
        )
        return result

    @staticmethod
    def _diff_collection(coll_a: list[BaseModel], coll_b: list[BaseModel]) -> dict[str, list]:
        by_id_a = {item.id: item for item in coll_a}
        by_id_b = {item.id: item for item in coll_b}

        added = [iid for iid in by_id_b if iid not in by_id_a]
        removed = [iid for iid in by_id_a if iid not in by_id_b]
        changed = [
            iid
            for iid in by_id_a
            if iid in by_id_b and by_id_a[iid].model_dump() != by_id_b[iid].model_dump()
        ]
        return {"added": added, "removed": removed, "changed": changed}
