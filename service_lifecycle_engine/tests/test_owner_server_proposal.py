"""Pending host dispatch-boundary oracles with byte streams and real owner policy."""
import json

import pytest

from service_lifecycle_engine.tests.hosted_owner_policy_support import request
from service_lifecycle_engine.tests.owner_wire_support import (
    NAMESPACE, SID, canonical, frame, reply_envelope, server_hello_envelope,
)
from service_lifecycle_engine.tests.test_owner_host_lifetime_proposal import (
    make_host, reject_native_io,
)


class ServerPeer:
    def __init__(self, payloads):
        self.input = b"".join(payloads)
        self.messages = []
        self.closed = False
        self.reads = 0
        self.sid = SID
        self.local = True
        self.lose_reply = False

    def is_local(self):
        return self.local

    def peer_sid(self):
        return self.sid

    def read_bytes(self, count, *, deadline):
        assert deadline == 15.0
        self.reads += 1
        value, self.input = self.input[:count], self.input[count:]
        return value

    def write_bytes(self, payload, *, deadline):
        assert deadline == 15.0
        assert int.from_bytes(payload[:4], "big") == len(payload) - 4
        if self.lose_reply and self.messages:
            raise OSError("Synthetic reply delivery failure")
        self.messages.append(json.loads(payload[4:]))

    def close(self):
        self.closed = True


def hello():
    return {"type": "owner_host_client_hello", "schema_version": 1,
            "namespace": NAMESPACE, "client_nonce": "eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHg="}


@pytest.mark.xfail(reason="OWNER-WIRE-8 pending exact CP1")
@pytest.mark.parametrize("failure,reason", [
    ("peer", "peer_principal_mismatch"), ("remote", "remote_client_refused"),
    ("malformed", "invalid_frame"),
], ids=["peer", "remote", "malformed"])
def test_pre_handshake_refusal_closes_connection_without_signed_reply(tmp_path, failure, reason):
    host, owner, transport = make_host(tmp_path)
    body = frame(hello())
    if failure == "malformed":
        raw = b'{"type":"a","type":"b"}'
        body = len(raw).to_bytes(4, "big") + raw
    peer = ServerPeer([body])
    if failure == "peer":
        peer.sid = "S-1-5-21-9-9-9-1001"
    elif failure == "remote":
        peer.local = False
    transport.accept = lambda *, deadline: peer
    host.open(deadline=15.0)
    try:
        result = host.serve_one(deadline=15.0)
        assert not result.dispatch_called and not result.reply_delivered
        assert result.result.reason == reason and not result.result.accepted
        assert peer.closed and peer.messages == []
        if failure != "malformed":
            assert peer.reads == 0
        assert owner.close_calls == 0 and transport.held
    finally:
        host.close(deadline=15.0)


def make_policy_host(tmp_path):
    from service_lifecycle_engine import (
        ForegroundHostedServiceHost, HostedServiceOwner, OwnerNamespace, RegisteredWorkloadPlan,
    )
    from service_lifecycle_engine.tests.owner_wire_support import SECRET
    from service_lifecycle_engine.tests.test_owner_host_lifetime_proposal import Transport
    import base64

    def forbidden(*args):
        raise AssertionError("Expired request must not create a native service")

    namespace = OwnerNamespace(**NAMESPACE)
    owner = HostedServiceOwner(namespace, SID, {
        "api": RegisteredWorkloadPlan("a" * 64, forbidden, forbidden,
                                      {"start": 30.0, "status": 1.0, "stop": 15.0}),
    }, 8, lambda: 10.0, 5.0)
    transport = Transport()
    host = ForegroundHostedServiceHost(
        namespace=namespace, owner=owner, protected_discovery_dir=str(tmp_path),
        transport=transport, current_user_sid=SID, server_instance_id="server-1",
        epoch_secret=base64.urlsafe_b64encode(SECRET).decode("ascii"), clock=lambda: 10.0,
    )
    return host, owner, transport


@pytest.mark.xfail(reason="OWNER-WIRE-9 pending exact CP1")
def test_host_forwards_replay_to_policy_and_authenticates_exact_receipt(tmp_path):
    host, owner, transport = make_policy_host(tmp_path)
    payload = request(1, deadline=9.0)
    binding = host.open(deadline=15.0)
    try:
        results = []
        for offered_sequence in (1, 2):
            peer = ServerPeer([frame(hello()), frame(payload)])
            transport.accept = lambda *, deadline: peer
            result = host.serve_one(deadline=15.0)
            results.append(result.result)
            assert result.dispatch_called and result.reply_delivered and peer.closed
            assert len(peer.messages) == 2
            expected_hello = server_hello_envelope(binding, hello(), offered_sequence)
            assert peer.messages[0] == expected_hello
            reply = {"kind": "owner_receipt", "accepted": False, "state": "unknown",
                     "generation_id": None, "reason": "deadline", "normal": None,
                     "forced": False, "cleanup_complete": None, "errors": []}
            assert peer.messages[1] == reply_envelope(
                binding, hello(), expected_hello, canonical(payload), reply)
        assert results[0] == results[1] and results[0].reason == "deadline"
        assert owner.peek_next_sequence().offered_sequence == 2
    finally:
        host.close(deadline=15.0)


@pytest.mark.xfail(reason="OWNER-WIRE-9 pending exact CP1")
def test_lost_server_reply_does_not_claim_no_dispatch_or_undo_receipt(tmp_path):
    from service_lifecycle_engine import OwnerTransportUnknown

    host, owner, transport = make_policy_host(tmp_path)
    payload = request(1, deadline=9.0)
    peer = ServerPeer([frame(hello()), frame(payload)])
    peer.lose_reply = True
    transport.accept = lambda *, deadline: peer
    host.open(deadline=15.0)
    try:
        result = host.serve_one(deadline=15.0)
        assert result.dispatch_called and not result.reply_delivered
        assert isinstance(result.result, OwnerTransportUnknown)
        assert result.result.saved_request == canonical(payload)
        assert result.result.reason == "reply_send_failed"
        assert result.result.dispatch_may_have_occurred and peer.closed
        retained = owner.dispatch(payload, peer_principal=SID)
        assert retained.reason == "deadline"
        assert owner.peek_next_sequence().offered_sequence == 2 and transport.held
    finally:
        host.close(deadline=15.0)
