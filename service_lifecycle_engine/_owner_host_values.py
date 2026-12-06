"""Public immutable values for the authenticated owner channel."""
from dataclasses import dataclass, field

from ._owner_policy_values import OwnerNamespace, OwnerReceipt


@dataclass(frozen=True, slots=True)
class OwnerHostBinding:
    schema_version: int
    namespace: OwnerNamespace
    transport: str
    discovery_path: str
    pipe_name: str
    expected_peer_sid: str
    server_instance_id: str
    epoch_secret: str = field(repr=False)
    max_frame_bytes: int = 65536


@dataclass(frozen=True, slots=True)
class OwnerTransportRefusal:
    accepted: bool
    state: str
    generation_id: None
    reason: str
    normal: None = None
    forced: bool = False
    cleanup_complete: None = None
    errors: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class OwnerTransportUnknown:
    saved_request: bytes
    reason: str
    dispatch_may_have_occurred: bool = True
    errors: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class OwnerHostServeResult:
    dispatch_called: bool
    reply_delivered: bool
    result: OwnerReceipt | OwnerTransportRefusal | OwnerTransportUnknown
