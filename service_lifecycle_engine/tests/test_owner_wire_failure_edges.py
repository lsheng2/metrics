"""Supplemental failures at the discovery, handshake and persistence boundaries."""
from dataclasses import replace

import pytest

from service_lifecycle_engine.tests.owner_wire_support import invoke, make_client
from service_lifecycle_engine.tests.test_owner_host_lifetime_proposal import reject_native_io


@pytest.mark.parametrize("schema", [True, 1.0])
def test_discovery_schema_rejects_numeric_lookalikes_before_connect(tmp_path, schema):
    client, peer, transport = make_client(tmp_path)
    peer.binding = replace(peer.binding, schema_version=schema)
    saved = []
    result = invoke(client, saved.append)
    assert not result.accepted and result.reason == "server_identity_mismatch"
    assert transport.connections == 0 and saved == []


def test_handshake_eof_is_unavailable_not_an_authenticated_refusal(tmp_path):
    client, peer, transport = make_client(tmp_path)
    peer.read_bytes = lambda count, *, deadline: b""
    saved = []
    result = invoke(client, saved.append)
    assert not result.accepted and result.reason == "owner_unavailable"
    assert transport.connections == 1 and peer.closed
    assert saved == [] and peer.events == ["hello"]


def test_connection_cleanup_cannot_replace_durable_write_failure(tmp_path):
    client, peer, _ = make_client(tmp_path)
    original = OSError("Synthetic persistence failure")

    def persist(body):
        raise original

    def close():
        raise RuntimeError("Synthetic disconnect failure")

    peer.close = close
    with pytest.raises(OSError) as caught:
        invoke(client, persist)
    assert caught.value is original
    assert any("RuntimeError" in note for note in original.__notes__)
    assert peer.events == ["hello"]


def test_cleanup_failure_preserves_authenticated_client_receipt(tmp_path, caplog):
    from service_lifecycle_engine import OwnerReceipt

    client, peer, _ = make_client(tmp_path)

    def close():
        raise OSError("Synthetic disconnect failure")

    peer.close = close
    result = invoke(client, lambda body: None)
    assert result == OwnerReceipt(True, "ready", "gen-1", "ready")
    assert not peer.closed
    records = [record for record in caplog.records
               if getattr(record, "event", None) == "owner_connection_cleanup_failed"]
    assert len(records) == 1 and records[0].cleanup_error_type == "OSError"


def test_cleanup_failure_preserves_host_dispatch_and_delivery_facts(tmp_path, caplog):
    from service_lifecycle_engine.tests.hosted_owner_policy_support import request
    from service_lifecycle_engine.tests.owner_wire_support import frame
    from service_lifecycle_engine.tests.test_owner_server_proposal import (
        ServerPeer, hello, make_policy_host,
    )

    host, _, transport = make_policy_host(tmp_path)
    peer = ServerPeer([frame(hello()), frame(request(1, deadline=9.0))])

    def close():
        raise OSError("Synthetic disconnect failure")

    peer.close = close
    transport.accept = lambda *, deadline: peer
    host.open(deadline=15.0)
    try:
        result = host.serve_one(deadline=15.0)
        assert result.dispatch_called and result.reply_delivered
        assert result.result.reason == "deadline" and result.result.errors == ()
        assert len(peer.messages) == 2 and not peer.closed
        records = [record for record in caplog.records
                   if getattr(record, "event", None) == "owner_connection_cleanup_failed"]
        assert len(records) == 1 and records[0].cleanup_error_type == "OSError"
    finally:
        host.close(deadline=15.0)
