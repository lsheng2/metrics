"""Pending client orchestration and authentication, using an independent byte peer."""
import base64

import pytest

from service_lifecycle_engine.tests.owner_wire_support import (
    ClientPeer, expected_request, invoke, make_client,
)
from service_lifecycle_engine.tests.test_owner_host_lifetime_proposal import reject_native_io


@pytest.mark.xfail(reason="OWNER-WIRE-4 pending exact CP1")
@pytest.mark.parametrize("sequence", [3, 17])
def test_authenticated_client_persists_exact_request_before_send(tmp_path, sequence):
    from service_lifecycle_engine import OwnerReceipt

    client, peer, transport = make_client(tmp_path)
    peer.sequence = sequence
    saved = []

    def persist(body):
        saved.append(body)
        peer.events.append("persist")

    result = invoke(client, persist)
    assert result == OwnerReceipt(True, "ready", "gen-1", "ready")
    assert saved == [expected_request(sequence=sequence)] and peer.messages[1:] == saved
    assert peer.events == ["hello", "persist", "request"]
    assert peer.closed and transport.connections == 1
    assert set(peer.client_hello) == {"type", "schema_version", "namespace", "client_nonce"}


@pytest.mark.xfail(reason="OWNER-WIRE-5 pending exact CP1")
def test_each_connection_uses_a_fresh_32_byte_nonce(tmp_path):
    client, first, transport = make_client(tmp_path)
    assert invoke(client, lambda body: None).accepted
    second = ClientPeer(first.binding)
    transport.peer = second
    assert invoke(client, lambda body: None).accepted
    nonces = [peer.client_hello["client_nonce"] for peer in (first, second)]
    for nonce in nonces:
        decoded = base64.b64decode(nonce, altchars=b"-_", validate=True)
        assert len(decoded) == 32
        assert base64.urlsafe_b64encode(decoded).decode("ascii") == nonce
    assert nonces[0] != nonces[1]
    assert first.closed and second.closed and transport.connections == 2


@pytest.mark.xfail(reason="OWNER-WIRE-4 pending exact CP1")
def test_persistence_failure_propagates_unchanged_without_request_send(tmp_path):
    client, peer, _ = make_client(tmp_path)
    failure = OSError("Synthetic durable write failure")

    def persist(body):
        assert body == expected_request()
        raise failure

    with pytest.raises(OSError) as caught:
        invoke(client, persist)
    assert caught.value is failure
    assert peer.events == ["hello"] and len(peer.messages) == 1 and peer.closed


@pytest.mark.xfail(reason="OWNER-WIRE-5 pending exact CP1")
@pytest.mark.parametrize("field,value", [
    ("offered_sequence", 8), ("server_monotonic_now", 20.0),
    ("max_frame_bytes", 32768), ("server_instance_id", "foreign-server"),
], ids=["sequence", "clock", "limit", "instance"])
def test_tampered_server_hello_cannot_authorize_persistence_or_send(tmp_path, field, value):
    from service_lifecycle_engine import OwnerTransportRefusal

    client, peer, _ = make_client(tmp_path)
    peer.hello_change = lambda envelope: envelope["hello"].update({field: value})
    saved = []
    result = invoke(client, saved.append)
    assert isinstance(result, OwnerTransportRefusal)
    assert result.reason == "server_identity_mismatch" and not result.accepted
    assert saved == [] and peer.events == ["hello"] and peer.closed


@pytest.mark.xfail(reason="OWNER-WIRE-5 pending exact CP1")
@pytest.mark.parametrize("scope,field,value", [
    ("client_hello", "client_nonce", "foreign-nonce"),
    ("binding", "pipe_name", "\\\\.\\pipe\\foreign"),
    ("binding", "expected_peer_sid", "S-1-5-21-9-9-9-1001"),
    ("binding", "namespace", {"workspace_key": "foreign", "instance_key": "b", "epoch_id": "c"}),
], ids=["nonce", "pipe", "sid", "namespace"])
def test_valid_signature_for_another_context_is_not_server_authentication(
        tmp_path, scope, field, value):
    from service_lifecycle_engine import OwnerTransportRefusal

    client, peer, _ = make_client(tmp_path)
    peer.hello_signing_change = lambda payload: payload[scope].update({field: value})
    saved = []
    result = invoke(client, saved.append)
    assert isinstance(result, OwnerTransportRefusal)
    assert result.reason == "server_identity_mismatch"
    assert saved == [] and peer.events == ["hello"] and peer.closed


@pytest.mark.xfail(reason="OWNER-WIRE-6 pending exact CP1")
@pytest.mark.parametrize("failure,reason", [
    ("send", "request_send_attempt_failed"),
    ("timeout", "reply_timeout"),
    ("reply", "reply_frame_invalid"),
    ("digest", "reply_frame_invalid"),
], ids=["send", "timeout", "reply", "digest"])
def test_post_send_loss_remains_unknown_without_retry(tmp_path, failure, reason):
    from service_lifecycle_engine import OwnerTransportUnknown

    client, peer, transport = make_client(tmp_path)
    if failure == "send":
        peer.send_failure = OSError("Synthetic partial request write")
    elif failure == "timeout":
        peer.lose_reply = True
    elif failure == "reply":
        peer.reply_change = lambda envelope: envelope["reply"].update(state="stopped")
    else:
        peer.reply_change = lambda envelope: envelope.update(request_sha256="0" * 64)
    saved = []
    result = invoke(client, saved.append)
    assert isinstance(result, OwnerTransportUnknown) and result.dispatch_may_have_occurred
    assert result.reason == reason and result.saved_request == expected_request()
    assert saved == [expected_request()] and peer.messages[1:] == saved
    assert transport.connections == 1 and peer.closed


@pytest.mark.xfail(reason="OWNER-WIRE-6 pending exact CP1")
@pytest.mark.parametrize("scope", ["nonce", "hello"])
def test_reply_signed_for_another_handshake_cannot_resolve_unknown(tmp_path, scope):
    from service_lifecycle_engine import OwnerTransportUnknown

    client, peer, _ = make_client(tmp_path)
    if scope == "nonce":
        peer.reply_signing_change = lambda payload: payload["client_hello"].update(
            client_nonce="foreign-nonce")
    else:
        peer.reply_signing_change = lambda payload: payload["server_hello"]["hello"].update(
            offered_sequence=999)
    result = invoke(client, lambda body: None)
    assert isinstance(result, OwnerTransportUnknown) and result.dispatch_may_have_occurred
    assert result.reason == "reply_frame_invalid"
    assert result.saved_request == expected_request() and peer.closed


@pytest.mark.xfail(reason="OWNER-WIRE-7 pending exact CP1")
def test_replay_preserves_old_sequence_and_deadline_despite_new_offer(tmp_path):
    from service_lifecycle_engine import OwnerReceipt

    client, peer, transport = make_client(tmp_path)
    peer.sequence = 42
    saved = expected_request(sequence=1, deadline=9.0)
    result = client.replay(saved, transport_deadline=15.0)
    assert result == OwnerReceipt(True, "ready", "gen-1", "ready")
    assert peer.messages[1:] == [saved]
    assert transport.connections == 1 and peer.closed
