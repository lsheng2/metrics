"""Pure endpoint identity derivation; filesystem protection belongs to transport."""
import base64
import binascii
from hashlib import sha256
from pathlib import Path
import re

from ._owner_host_values import OwnerHostBinding
from ._owner_policy_values import OwnerNamespace, text
from ._owner_wire_codec import encode_owner_json


def decode_token(value):
    if type(value) is not str:
        raise ValueError("Owner token must be canonical base64url")
    try:
        decoded = base64.b64decode(value, altchars=b"-_", validate=True)
    except (ValueError, binascii.Error) as error:
        raise ValueError("Owner token must be canonical base64url") from error
    if len(decoded) != 32 or base64.urlsafe_b64encode(decoded).decode("ascii") != value:
        raise ValueError("Owner token must contain exactly 32 bytes")
    return decoded


def endpoint(namespace, directory, sid, max_frame_bytes):
    if (not isinstance(namespace, OwnerNamespace) or not text(sid)
            or re.fullmatch(r"S-\d+(?:-\d+)+", sid) is None
            or not text(directory) or not Path(directory).is_absolute()
            or type(max_frame_bytes) is not int or max_frame_bytes != 65536):
        raise ValueError("Invalid owner channel configuration")
    identity = sha256(encode_owner_json({
        "workspace_key": namespace.workspace_key,
        "instance_key": namespace.instance_key, "expected_peer_sid": sid,
    })).hexdigest()
    return "\\\\.\\pipe\\metrics-owner-" + identity, str(Path(directory) / (identity + ".json"))


def make_binding(namespace, directory, sid, instance, secret, max_frame_bytes):
    pipe, discovery = endpoint(namespace, directory, sid, max_frame_bytes)
    if not text(instance):
        raise ValueError("Owner server instance is required")
    decode_token(secret)
    return OwnerHostBinding(1, namespace, "windows_named_pipe", discovery, pipe, sid,
                            instance, secret, max_frame_bytes)
