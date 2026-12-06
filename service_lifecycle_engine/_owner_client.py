"""Short-lived client preserving durable request identity across transport loss."""
import base64
from dataclasses import asdict
import secrets

from ._owner_host_identity import endpoint, make_binding
from ._owner_host_values import OwnerHostBinding, OwnerTransportUnknown
from ._owner_policy_values import finite, parse_request
from ._owner_wire_auth import verify_reply, verify_server_hello
from ._owner_wire_codec import (
    OwnerFrameCodec, OwnerProtocolError, decode_owner_json, encode_owner_json,
)
from ._owner_wire_server import connection_lifetime, refuse


class HostedServiceClient:
    def __init__(self, *, namespace, protected_discovery_dir, transport,
                 current_user_sid, clock, max_frame_bytes=65536):
        _, self._discovery = endpoint(namespace, protected_discovery_dir,
                                      current_user_sid, max_frame_bytes)
        if not callable(clock):
            raise ValueError("Owner client requires a monotonic clock")
        self._namespace, self._directory = namespace, protected_discovery_dir
        self._transport, self._sid, self._clock = transport, current_user_sid, clock
        self._max_frame_bytes = max_frame_bytes

    def invoke(self, operation, service_name, plan_digest, generation_id, *,
               absolute_deadline, transport_deadline, persist_request):
        if not callable(persist_request):
            raise ValueError("A durable request persistence callback is required")
        fields = {"operation": operation, "service_name": service_name,
                  "plan_digest": plan_digest, "generation_id": generation_id,
                  "deadline": absolute_deadline}
        return self._exchange(None, fields, persist_request, transport_deadline)

    def replay(self, saved_request, *, transport_deadline):
        return self._exchange(saved_request, None, None, transport_deadline)

    def _read_binding(self, deadline):
        binding = self._transport.read_binding(self._discovery, deadline=deadline)
        if (not isinstance(binding, OwnerHostBinding)
                or type(binding.schema_version) is not int
                or type(binding.max_frame_bytes) is not int):
            raise OwnerProtocolError("invalid_frame")
        expected = make_binding(self._namespace, self._directory, self._sid,
                                binding.server_instance_id, binding.epoch_secret,
                                self._max_frame_bytes)
        if binding != expected:
            raise OwnerProtocolError("invalid_frame")
        return binding

    def _validate_request(self, body):
        value = decode_owner_json(body)
        if (parse_request(value) is None
                or any(value[name] != expected
                       for name, expected in asdict(self._namespace).items())):
            raise OwnerProtocolError("invalid_frame")

    def _exchange(self, saved, fields, persist, deadline):
        if not finite(deadline):
            raise ValueError("Transport deadline must be finite")
        phase = "binding"
        codec = OwnerFrameCodec()
        try:
            now = self._clock()
            if not finite(now):
                raise ValueError("Client clock must return finite monotonic time")
            if now >= deadline:
                return refuse("owner_unavailable")
            binding = self._read_binding(deadline)
            connection = self._transport.connect(binding, deadline=deadline)
            with connection_lifetime(connection):
                phase = "hello"
                client_hello = {
                    "type": "owner_host_client_hello", "schema_version": 1,
                    "namespace": asdict(self._namespace),
                    "client_nonce": base64.urlsafe_b64encode(secrets.token_bytes(32)).decode("ascii"),
                }
                codec.write_frame(connection, encode_owner_json(client_hello), deadline=deadline)
                hello = decode_owner_json(codec.read_frame(connection, deadline=deadline))
                verify_server_hello(binding, client_hello, hello)
                phase = "request_build"
                if fields is not None:
                    saved = encode_owner_json({
                        "schema_version": 1, **asdict(self._namespace),
                        "sequence": hello["hello"]["offered_sequence"], **fields,
                    })
                self._validate_request(saved)
                if fields is not None:
                    phase = "persist"
                    persist(saved)
                phase = "request_send"
                codec.write_frame(connection, saved, deadline=deadline)
                phase = "reply"
                reply = decode_owner_json(codec.read_frame(connection, deadline=deadline))
                return verify_reply(binding, client_hello, hello, saved, reply)
        except Exception as error:
            if phase == "persist":
                raise
            if phase == "request_send":
                return OwnerTransportUnknown(saved, "request_send_attempt_failed",
                                             errors=(type(error).__name__,))
            if phase == "reply":
                reason = ("reply_timeout" if isinstance(error, TimeoutError) else
                          "reply_frame_invalid" if isinstance(error, (OwnerProtocolError, ValueError))
                          else "connection_lost_after_send")
                return OwnerTransportUnknown(saved, reason, errors=(type(error).__name__,))
            if phase == "request_build":
                return refuse("invalid_frame")
            if (phase == "hello" and isinstance(error, OwnerProtocolError)
                    and error.code == "frame_truncated"):
                return refuse("owner_unavailable")
            if isinstance(error, (OwnerProtocolError, ValueError)):
                return refuse("server_identity_mismatch")
            return refuse("owner_unavailable")
