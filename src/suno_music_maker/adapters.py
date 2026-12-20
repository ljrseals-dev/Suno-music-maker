"""Evidence-gated adapter contracts and readiness assessment."""
from __future__ import annotations
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Protocol, Any
from .checkpoint import sha256_file

class Readiness(str, Enum):
    UNAVAILABLE = "unavailable"
    DISCOVERED = "discovered"
    LICENSE_BLOCKED = "license_blocked"
    DEPENDENCY_MISSING = "dependency_missing"
    MODEL_MISSING = "model_missing"
    HASH_MISMATCH = "hash_mismatch"
    STRUCTURALLY_VERIFIED = "structurally_verified"
    RUNTIME_VERIFIED = "runtime_verified"
    BENCHMARKED = "benchmarked"
    PRODUCTION_APPROVED = "production_approved"

@dataclass(frozen=True)
class AdapterSpec:
    adapter_id: str
    version: str
    capabilities: tuple[str, ...]
    license_status: str
    dependencies: tuple[str, ...] = ()
    model_path: str | None = None
    expected_sha256: str | None = None
    enabled: bool = False

@dataclass(frozen=True)
class AdapterAssessment:
    adapter_id: str
    readiness: Readiness
    enabled: bool
    reasons: tuple[str, ...]
    def to_dict(self) -> dict[str, Any]:
        return {"adapter_id": self.adapter_id, "readiness": self.readiness.value,
                "enabled": self.enabled, "reasons": list(self.reasons)}

class Adapter(Protocol):
    adapter_id: str
    version: str
    capabilities: tuple[str, ...]
    license_status: str
    readiness: Readiness
    def inspect(self) -> dict[str, Any]: ...
    def validate(self, request: Any) -> list[str]: ...
    def execute(self, request: Any, cancel_token: Any = None) -> Any: ...

def assess_adapter(spec: AdapterSpec, *, installed_dependencies: set[str] | None = None) -> AdapterAssessment:
    """Assess local evidence only. An enabled flag never overrides a failed gate."""
    if not spec.adapter_id.strip() or not spec.version.strip():
        raise ValueError("adapter_id and version are required")
    if spec.license_status not in {"approved", "blocked", "unknown"}:
        raise ValueError("license_status must be approved, blocked, or unknown")
    if spec.license_status != "approved":
        state = Readiness.LICENSE_BLOCKED if spec.license_status == "blocked" else Readiness.DISCOVERED
        return AdapterAssessment(spec.adapter_id, state, False, ("license is not approved",))
    available = installed_dependencies or set()
    missing = sorted(set(spec.dependencies) - available)
    if missing:
        return AdapterAssessment(spec.adapter_id, Readiness.DEPENDENCY_MISSING, False,
                                 ("missing dependencies: " + ", ".join(missing),))
    if spec.model_path is not None:
        path = Path(spec.model_path)
        if path.is_symlink() or not path.is_file():
            return AdapterAssessment(spec.adapter_id, Readiness.MODEL_MISSING, False,
                                     ("model must be a present regular non-symlink file",))
        if spec.expected_sha256:
            try:
                actual = sha256_file(path)
            except (OSError, ValueError) as exc:
                return AdapterAssessment(spec.adapter_id, Readiness.MODEL_MISSING, False, (str(exc),))
            if actual.lower() != spec.expected_sha256.lower():
                return AdapterAssessment(spec.adapter_id, Readiness.HASH_MISMATCH, False,
                                         ("model SHA-256 does not match manifest",))
        return AdapterAssessment(spec.adapter_id, Readiness.DISCOVERED, False,
                                 ("model file verified; architecture and inference are not verified",))
    return AdapterAssessment(spec.adapter_id, Readiness.DISCOVERED, False,
                             ("adapter contract discovered; runtime evidence not supplied",))
