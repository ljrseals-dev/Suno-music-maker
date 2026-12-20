"""Versioned, JSON-only composition checkpoints.

No pickle or executable deserialization is used. The serialized RNG state is
validated as JSON data and reconstructed only through random.Random.setstate.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
import json
import os
from pathlib import Path
import random
import tempfile
from typing import Any

SCHEMA = "smm.composition-state.v1"
MAX_STATE_BYTES = 8 * 1024 * 1024
MAX_COLLECTION_ITEMS = 100_000
MAX_DEPTH = 32


def _json_value(value: Any, depth: int = 0) -> Any:
    if depth > MAX_DEPTH:
        raise ValueError("checkpoint nesting exceeds limit")
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, float):
        if not (float("-inf") < value < float("inf")):
            raise ValueError("checkpoint contains a non-finite number")
        return value
    if isinstance(value, (list, tuple)):
        if len(value) > MAX_COLLECTION_ITEMS:
            raise ValueError("checkpoint collection exceeds limit")
        return [_json_value(item, depth + 1) for item in value]
    if isinstance(value, dict):
        if len(value) > MAX_COLLECTION_ITEMS or any(not isinstance(k, str) for k in value):
            raise ValueError("checkpoint mappings require bounded string keys")
        return {k: _json_value(v, depth + 1) for k, v in value.items()}
    raise ValueError(f"unsupported checkpoint value type: {type(value).__name__}")


def _tuple_tree(value: Any) -> Any:
    if isinstance(value, list):
        return tuple(_tuple_tree(item) for item in value)
    if isinstance(value, dict):
        raise ValueError("RNG state cannot contain mappings")
    return value


def migrate_c11_checkpoint(data: dict[str, Any]) -> dict[str, Any]:
    """Apply the additive C11→C12 checkpoint migration without changing v1 schema.

    C12 model fingerprints are optional arrangement metadata. Existing C11
    checkpoints omit these keys and are upgraded in-memory to explicit nulls.
    """
    if not isinstance(data, dict) or data.get("schema") != SCHEMA:
        raise ValueError("only C11 composition-state.v1 checkpoints can be migrated")
    migrated = dict(data)
    arrangement = migrated.get("arrangement_state", {})
    if not isinstance(arrangement, dict):
        raise ValueError("checkpoint arrangement_state must be an object")
    arrangement = dict(arrangement)
    arrangement.setdefault("rhythm_model_sha256", None)
    arrangement.setdefault("duration_model_sha256", None)
    migrated["arrangement_state"] = arrangement
    return migrated


@dataclass
class CompositionState:
    master_seed: int
    current_tick: int = 0
    current_bar: int = 0
    current_section: str = "intro"
    current_chord: dict[str, Any] = field(default_factory=dict)
    current_key: str = "C"
    current_mode: str = "major"
    current_tempo: int = 120
    current_groove: dict[str, Any] = field(default_factory=dict)
    active_motifs: list[dict[str, Any]] = field(default_factory=list)
    instrument_states: dict[str, Any] = field(default_factory=dict)
    markov_model_ids: list[str] = field(default_factory=list)
    transition_history: list[dict[str, Any]] = field(default_factory=list)
    arrangement_state: dict[str, Any] = field(default_factory=dict)
    pending_events: list[dict[str, Any]] = field(default_factory=list)
    rng_state: list[Any] = field(default_factory=list)
    schema: str = SCHEMA

    def validate_state(self) -> None:
        if self.schema != SCHEMA:
            raise ValueError(f"unsupported composition-state schema: {self.schema}")
        for name, value in (("master_seed", self.master_seed), ("current_tick", self.current_tick),
                            ("current_bar", self.current_bar), ("current_tempo", self.current_tempo)):
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                raise ValueError(f"{name} must be a non-negative integer")
        if self.current_tick > 2**53 or self.current_bar > 2**53:
            raise ValueError("composition position exceeds supported range")
        if not 20 <= self.current_tempo <= 300:
            raise ValueError("current_tempo must be between 20 and 300 BPM")
        if not all(isinstance(x, str) for x in (self.current_section, self.current_key, self.current_mode)):
            raise ValueError("section, key and mode must be strings")
        if not all(isinstance(x, str) for x in self.markov_model_ids):
            raise ValueError("Markov model identifiers must be strings")
        payload = self.to_dict(include_rng=True)
        _json_value(payload)
        if self.rng_state:
            state = _tuple_tree(self.rng_state)
            probe = random.Random()
            try:
                probe.setstate(state)
            except (TypeError, ValueError) as exc:
                raise ValueError("invalid random generator state") from exc

    def to_dict(self, *, include_rng: bool = True) -> dict[str, Any]:
        value = asdict(self)
        if not include_rng:
            value["rng_state"] = []
        return _json_value(value)

    def save_state(self, path: str | Path) -> Path:
        self.validate_state()
        target = Path(path)
        if target.is_symlink():
            raise ValueError("refusing to write checkpoint through a symlink")
        if not target.parent.exists():
            raise ValueError("checkpoint parent directory does not exist")
        encoded = json.dumps(self.to_dict(), sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        if len(encoded) > MAX_STATE_BYTES:
            raise ValueError("checkpoint exceeds maximum serialized size")
        fd, temporary = tempfile.mkstemp(prefix=f".{target.name}.", suffix=".tmp", dir=target.parent)
        try:
            with os.fdopen(fd, "wb") as stream:
                stream.write(encoded)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, target)
        except Exception:
            try:
                os.unlink(temporary)
            except FileNotFoundError:
                pass
            raise
        return target

    @classmethod
    def load_state(cls, path: str | Path) -> "CompositionState":
        target = Path(path)
        if target.is_symlink() or not target.is_file():
            raise ValueError("checkpoint must be a regular, non-symlink file")
        size = target.stat().st_size
        if size > MAX_STATE_BYTES:
            raise ValueError("checkpoint exceeds maximum serialized size")
        raw = target.read_bytes()
        try:
            data = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError("checkpoint is not valid UTF-8 JSON") from exc
        if not isinstance(data, dict) or data.get("schema") != SCHEMA:
            raise ValueError("unsupported or malformed checkpoint schema")
        data = migrate_c11_checkpoint(data)
        allowed = set(cls.__dataclass_fields__)
        if set(data) != allowed:
            raise ValueError("checkpoint fields do not match the schema")
        state = cls(**data)
        state.validate_state()
        return state

    def checkpoint(self, path: str | Path) -> Path:
        return self.save_state(path)

    def resume(self, rng: random.Random | None = None) -> random.Random:
        self.validate_state()
        if not self.rng_state:
            raise ValueError("checkpoint has no random generator state")
        generator = rng if rng is not None else random.Random()
        generator.setstate(_tuple_tree(self.rng_state))
        return generator

    @classmethod
    def capture_rng(cls, master_seed: int, rng: random.Random, **values: Any) -> "CompositionState":
        state = cls(master_seed=master_seed, rng_state=_json_value(rng.getstate()), **values)
        state.validate_state()
        return state
