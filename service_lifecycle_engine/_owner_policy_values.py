"""Values and strict admission parsing for the in-process owner policy."""
from collections.abc import Callable, Mapping
from dataclasses import dataclass
import json
import math
import re
from types import MappingProxyType

from ._owned_values import LaunchSpec
from ._ownership import OwnedRoot, WorkloadScope


OPERATIONS = frozenset(("start", "status", "stop"))
REQUEST_FIELDS = frozenset((
    "schema_version", "workspace_key", "instance_key", "epoch_id", "sequence",
    "operation", "service_name", "plan_digest", "generation_id", "deadline",
))


def text(value):
    return type(value) is str and bool(value) and "\0" not in value


def finite(value):
    try:
        return type(value) in (int, float) and math.isfinite(value)
    except OverflowError:
        return False


def positive(value):
    return finite(value) and value > 0


def digest(value):
    return type(value) is str and re.fullmatch("[0-9a-f]{64}", value) is not None


@dataclass(frozen=True, slots=True)
class OwnerNamespace:
    workspace_key: str
    instance_key: str
    epoch_id: str

    def __post_init__(self):
        if not all(text(value) for value in (
                self.workspace_key, self.instance_key, self.epoch_id)):
            raise ValueError("Owner namespace must contain nonempty identifiers")


@dataclass(frozen=True, slots=True)
class RegisteredWorkloadPlan:
    plan_digest: str
    build_launch_spec: Callable[[str], LaunchSpec]
    readiness: Callable[[OwnedRoot, float], bool]
    limits: Mapping[str, float]

    def __post_init__(self):
        if (not digest(self.plan_digest) or not callable(self.build_launch_spec)
                or not callable(self.readiness)):
            raise ValueError("Invalid registered workload plan")
        values = dict(self.limits)
        if set(values) != OPERATIONS or not all(positive(value) for value in values.values()):
            raise ValueError("Each operation requires a positive finite limit")
        object.__setattr__(self, "limits", MappingProxyType(values))


@dataclass(frozen=True, slots=True)
class OwnerHostOffer:
    accepted: bool
    reason: str
    offered_sequence: int | None


@dataclass(frozen=True, slots=True)
class OwnerReceipt:
    accepted: bool
    state: str
    generation_id: str | None
    reason: str
    normal: bool | None = None
    forced: bool = False
    cleanup_complete: bool | None = None
    errors: tuple[str, ...] = ()


@dataclass(slots=True)
class Generation:
    identity: str
    receipt: OwnerReceipt
    scope: WorkloadScope | None = None
    root: OwnedRoot | None = None
    closed: bool = False
    open_attempted: bool = False


@dataclass(slots=True)
class RequestRecord:
    identity: str
    receipt: OwnerReceipt
    pending: bool = True


def parse_request(payload):
    if type(payload) is not dict or set(payload) != REQUEST_FIELDS:
        return None
    value = payload.copy()
    if (type(value["schema_version"]) is not int or value["schema_version"] != 1
            or type(value["sequence"]) is not int or value["sequence"] < 1
            or type(value["operation"]) is not str or value["operation"] not in OPERATIONS
            or not all(text(value[key]) for key in (
                "workspace_key", "instance_key", "epoch_id", "service_name"))
            or not digest(value["plan_digest"]) or not finite(value["deadline"])):
        return None
    generation = value["generation_id"]
    if (value["operation"] == "start" and generation is not None
            or value["operation"] != "start" and not text(generation)):
        return None
    value["deadline"] = float(value["deadline"])
    return value, json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
