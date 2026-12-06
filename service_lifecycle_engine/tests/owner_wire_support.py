"""Independent wire peer for pending client oracles; no production codec reuse."""
import base64
import hashlib
import hmac
import json

from service_lifecycle_engine.tests.hosted_owner_policy_support import request


SID = "S-1-5-21-1-2-3-1001"
SECRET = b"synthetic-owner-host-secret-0001"
assert len(SECRET) == 32
HELLO_DOMAIN = "service_lifecycle_engine.owner_host.server_hello.v1"
REPLY_DOMAIN = "service_lifecycle_engine.owner_host.reply.v1"
NAMESPACE = {"workspace_key": "workspace-a", "instance_key": "instance-a", "epoch_id": "epoch-a"}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode("utf-8")


def frame(value):
    body = canonical(value)
    return len(body).to_bytes(4, "big") + body


def public_binding(binding):
    return {
        "transport": binding.transport, "pipe_name": binding.pipe_name,
        "expected_peer_sid": binding.expected_peer_sid,
        "server_instance_id": binding.server_instance_id,
        "namespace": NAMESPACE, "max_frame_bytes": binding.max_frame_bytes,
    }


def authentication(domain, payload):
    digest = hmac.new(SECRET, canonical({"domain": domain, **payload}), hashlib.sha256).digest()
    return {"algorithm": "HMAC-SHA256", "payload_domain": domain,
            "digest": base64.urlsafe_b64encode(digest).decode("ascii")}


def server_hello_envelope(binding, client_hello, sequence):
    hello = {
        "schema_version": 1, "namespace": NAMESPACE,
        "server_instance_id": binding.server_instance_id,
        "offered_sequence": sequence, "server_monotonic_now": 10.0,
        "max_frame_bytes": 65536,
    }
    return {
        "type": "owner_host_server_hello", "schema_version": 1, "hello": hello,
        "auth": authentication(HELLO_DOMAIN, {
            "binding": public_binding(binding), "client_hello": client_hello, "hello": hello,
        }),
    }


def reply_envelope(binding, client_hello, server_hello, body, reply, signing_change=None):
    hello_without_digest = {
        **server_hello,
        "auth": {key: value for key, value in server_hello["auth"].items() if key != "digest"},
    }
    digest = hashlib.sha256(body).hexdigest()
    payload = {
        "binding": public_binding(binding), "client_hello": client_hello,
        "server_hello": hello_without_digest, "request_sha256": digest, "reply": reply,
    }
    if signing_change:
        payload = json.loads(canonical(payload))
        signing_change(payload)
    return {
        "type": "owner_host_reply", "schema_version": 1,
        "request_sha256": digest, "reply": reply,
        "auth": authentication(REPLY_DOMAIN, payload),
    }


class ClientPeer:
    def __init__(self, binding):
        self.binding = binding
        self.input = b""
        self.messages = []
        self.events = []
        self.closed = False
        self.sequence = 7
        self.hello_change = None
        self.hello_signing_change = None
        self.reply_change = None
        self.reply_signing_change = None
        self.send_failure = None
        self.lose_reply = False

    def read_bytes(self, count, *, deadline):
        assert deadline == 15.0
        if self.lose_reply and len(self.messages) == 2:
            raise TimeoutError("Synthetic reply timeout")
        value, self.input = self.input[:count], self.input[count:]
        return value

    def write_bytes(self, payload, *, deadline):
        assert deadline == 15.0
        size = int.from_bytes(payload[:4], "big")
        assert size == len(payload) - 4
        body = payload[4:]
        self.messages.append(body)
        if len(self.messages) == 1:
            self.events.append("hello")
            self.client_hello = json.loads(body)
            hello = {
                "schema_version": 1, "namespace": NAMESPACE,
                "server_instance_id": self.binding.server_instance_id,
                "offered_sequence": self.sequence,
                "server_monotonic_now": 10.0, "max_frame_bytes": 65536,
            }
            payload = {
                "binding": public_binding(self.binding),
                "client_hello": self.client_hello, "hello": hello,
            }
            if self.hello_signing_change:
                payload = json.loads(canonical(payload))
                self.hello_signing_change(payload)
            self.server_hello = {
                "type": "owner_host_server_hello", "schema_version": 1, "hello": hello,
                "auth": authentication(HELLO_DOMAIN, payload),
            }
            if self.hello_change:
                self.hello_change(self.server_hello)
            self.input = frame(self.server_hello)
        else:
            self.events.append("request")
            if self.send_failure:
                raise self.send_failure
            reply = reply_envelope(self.binding, self.client_hello, self.server_hello, body, {
                "kind": "owner_receipt", "accepted": True, "state": "ready",
                "generation_id": "gen-1", "reason": "ready", "normal": None,
                "forced": False, "cleanup_complete": None, "errors": [],
            }, self.reply_signing_change)
            if self.reply_change:
                self.reply_change(reply)
            self.input = frame(reply)

    def close(self):
        self.closed = True


class ClientTransport:
    def __init__(self, peer):
        self.peer = peer
        self.connections = 0

    def read_binding(self, discovery_path, *, deadline):
        assert discovery_path == self.peer.binding.discovery_path and deadline == 15.0
        return self.peer.binding

    def connect(self, binding, *, deadline):
        assert binding == self.peer.binding and deadline == 15.0
        self.connections += 1
        return self.peer


def make_client(tmp_path):
    from service_lifecycle_engine import HostedServiceClient, OwnerHostBinding, OwnerNamespace

    identity = hashlib.sha256(canonical({
        "workspace_key": "workspace-a", "instance_key": "instance-a", "expected_peer_sid": SID,
    })).hexdigest()
    namespace = OwnerNamespace(**NAMESPACE)
    binding = OwnerHostBinding(
        schema_version=1, namespace=namespace, transport="windows_named_pipe",
        discovery_path=str(tmp_path / (identity + ".json")),
        pipe_name="\\\\.\\pipe\\metrics-owner-" + identity,
        expected_peer_sid=SID, server_instance_id="server-1",
        epoch_secret=base64.urlsafe_b64encode(SECRET).decode("ascii"), max_frame_bytes=65536,
    )
    peer = ClientPeer(binding)
    transport = ClientTransport(peer)
    client = HostedServiceClient(
        namespace=namespace, protected_discovery_dir=str(tmp_path), transport=transport,
        current_user_sid=SID, clock=lambda: 10.0,
    )
    return client, peer, transport


def invoke(client, persist):
    return client.invoke("start", "api", "a" * 64, None, absolute_deadline=11.0,
                         transport_deadline=15.0, persist_request=persist)


def expected_request(sequence=7, deadline=11.0):
    return canonical(request(sequence, deadline=deadline))
