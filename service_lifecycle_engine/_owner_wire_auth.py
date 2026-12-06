"""Domain-separated authentication for canonical owner envelopes."""
import base64
from dataclasses import asdict
import hashlib
import hmac

from ._owner_host_identity import decode_token
from ._owner_policy_values import OwnerReceipt, finite, text
from ._owner_wire_codec import OwnerProtocolError, encode_owner_json

HELLO_DOMAIN = "service_lifecycle_engine.owner_host.server_hello.v1"
REPLY_DOMAIN = "service_lifecycle_engine.owner_host.reply.v1"


def public_binding(binding):
    return {name: getattr(binding, name) for name in (
        "transport", "pipe_name", "expected_peer_sid", "server_instance_id", "max_frame_bytes",
    )} | {"namespace": asdict(binding.namespace)}


def auth(binding, domain, payload):
    digest = hmac.new(decode_token(binding.epoch_secret),
                      encode_owner_json({"domain": domain, **payload}), hashlib.sha256).digest()
    return {"algorithm": "HMAC-SHA256", "payload_domain": domain,
            "digest": base64.urlsafe_b64encode(digest).decode("ascii")}


def fields(value, names):
    if type(value) is not dict or set(value) != set(names.split()):
        raise OwnerProtocolError("invalid_frame")


def envelope(value, kind, names):
    fields(value, "type schema_version " + names)
    if (value["type"] != kind or type(value["schema_version"]) is not int
            or value["schema_version"] != 1):
        raise OwnerProtocolError("invalid_frame")


def verify_auth(binding, domain, payload, received):
    fields(received, "algorithm payload_domain digest")
    expected = auth(binding, domain, payload)
    try:
        valid = (received["algorithm"] == expected["algorithm"]
                 and received["payload_domain"] == domain
                 and hmac.compare_digest(decode_token(received["digest"]),
                                         decode_token(expected["digest"])))
    except ValueError:
        valid = False
    if not valid:
        raise OwnerProtocolError("invalid_frame")


def verify_client_hello(binding, message):
    envelope(message, "owner_host_client_hello", "namespace client_nonce")
    if message["namespace"] != asdict(binding.namespace):
        raise OwnerProtocolError("invalid_frame")
    try:
        decode_token(message["client_nonce"])
    except ValueError as error:
        raise OwnerProtocolError("invalid_frame") from error


def hello_payload(binding, client_hello, hello):
    return {"binding": public_binding(binding), "client_hello": client_hello, "hello": hello}


def server_hello(binding, client_hello, sequence, now):
    if type(sequence) is not int or sequence < 1 or not finite(now):
        raise OwnerProtocolError("invalid_frame")
    hello = {"schema_version": 1, "namespace": asdict(binding.namespace),
             "server_instance_id": binding.server_instance_id, "offered_sequence": sequence,
             "server_monotonic_now": now, "max_frame_bytes": binding.max_frame_bytes}
    return {"type": "owner_host_server_hello", "schema_version": 1, "hello": hello,
            "auth": auth(binding, HELLO_DOMAIN, hello_payload(binding, client_hello, hello))}


def verify_server_hello(binding, client_hello, message):
    envelope(message, "owner_host_server_hello", "hello auth")
    hello = message["hello"]
    fields(hello, "schema_version namespace server_instance_id offered_sequence "
                 "server_monotonic_now max_frame_bytes")
    if (type(hello["schema_version"]) is not int or hello["schema_version"] != 1
            or hello["namespace"] != asdict(binding.namespace)
            or hello["server_instance_id"] != binding.server_instance_id
            or type(hello["offered_sequence"]) is not int or hello["offered_sequence"] < 1
            or not finite(hello["server_monotonic_now"])
            or type(hello["max_frame_bytes"]) is not int
            or hello["max_frame_bytes"] != binding.max_frame_bytes):
        raise OwnerProtocolError("invalid_frame")
    verify_auth(binding, HELLO_DOMAIN, hello_payload(binding, client_hello, hello), message["auth"])


def reply_payload(binding, client_hello, hello, request_digest, reply):
    return {
        "binding": public_binding(binding), "client_hello": client_hello,
        "server_hello": {**hello, "auth": {
            key: value for key, value in hello["auth"].items() if key != "digest"}},
        "request_sha256": request_digest, "reply": reply,
    }


def server_reply(binding, client_hello, hello, request, receipt):
    reply = {"kind": "owner_receipt", **asdict(receipt)}
    reply["errors"] = list(reply["errors"])
    digest = hashlib.sha256(request).hexdigest()
    return {"type": "owner_host_reply", "schema_version": 1,
            "request_sha256": digest, "reply": reply,
            "auth": auth(binding, REPLY_DOMAIN,
                         reply_payload(binding, client_hello, hello, digest, reply))}


def verify_reply(binding, client_hello, hello, request, message):
    envelope(message, "owner_host_reply", "request_sha256 reply auth")
    digest = hashlib.sha256(request).hexdigest()
    if message["request_sha256"] != digest:
        raise OwnerProtocolError("invalid_frame")
    reply = message["reply"]
    fields(reply, "kind accepted state generation_id reason normal forced cleanup_complete errors")
    if (reply["kind"] != "owner_receipt" or type(reply["accepted"]) is not bool
            or type(reply["forced"]) is not bool or not text(reply["state"])
            or not text(reply["reason"])
            or reply["generation_id"] is not None and not text(reply["generation_id"])
            or any(reply[key] is not None and type(reply[key]) is not bool
                   for key in ("normal", "cleanup_complete"))
            or type(reply["errors"]) is not list
            or not all(text(error) for error in reply["errors"])):
        raise OwnerProtocolError("invalid_frame")
    verify_auth(binding, REPLY_DOMAIN,
                reply_payload(binding, client_hello, hello, digest, reply), message["auth"])
    return OwnerReceipt(**{key: value for key, value in reply.items() if key not in ("kind", "errors")},
                        errors=tuple(reply["errors"]))
