"""Serve one authenticated request without taking over owner policy authority."""
from contextlib import contextmanager
import logging

from ._owner_host_values import OwnerHostServeResult, OwnerTransportRefusal, OwnerTransportUnknown
from ._owner_wire_auth import server_hello, server_reply, verify_client_hello
from ._owner_wire_codec import (
    OwnerFrameCodec, OwnerProtocolError, decode_owner_json, encode_owner_json,
)


@contextmanager
def connection_lifetime(connection):
    try:
        yield connection
    except BaseException as original:
        try:
            connection.close()
        except BaseException as cleanup:
            original.add_note("Connection cleanup also failed: " + type(cleanup).__name__)
        raise
    else:
        try:
            connection.close()
        except Exception as cleanup:
            logging.getLogger(__name__).warning(
                "Owner connection cleanup failed; established outcome retained",
                extra={"event": "owner_connection_cleanup_failed",
                       "cleanup_error_type": type(cleanup).__name__},
            )


def refuse(reason):
    return OwnerTransportRefusal(False, "unknown", None, reason)


def serve_connection(connection, binding, owner, clock, deadline):
    def refusal(reason):
        return OwnerHostServeResult(False, False, refuse(reason))

    codec = OwnerFrameCodec()
    with connection_lifetime(connection):
        if connection.is_local() is not True:
            return refusal("remote_client_refused")
        if connection.peer_sid() != binding.expected_peer_sid:
            return refusal("peer_principal_mismatch")
        try:
            client_hello = decode_owner_json(codec.read_frame(connection, deadline=deadline))
            verify_client_hello(binding, client_hello)
            offer = owner.peek_next_sequence()
            if not offer.accepted:
                return refusal(offer.reason)
            hello = server_hello(binding, client_hello, offer.offered_sequence, clock())
            codec.write_frame(connection, encode_owner_json(hello), deadline=deadline)
            request = codec.read_frame(connection, deadline=deadline)
            payload = decode_owner_json(request)
        except OwnerProtocolError:
            return refusal("invalid_frame")
        except (OSError, TimeoutError):
            return refusal("owner_unavailable")
        try:
            receipt = owner.dispatch(payload, peer_principal=binding.expected_peer_sid)
            reply = server_reply(binding, client_hello, hello, request, receipt)
            codec.write_frame(connection, encode_owner_json(reply), deadline=deadline)
        except Exception as error:
            return OwnerHostServeResult(True, False, OwnerTransportUnknown(
                request, "reply_send_failed", errors=(type(error).__name__,)))
        return OwnerHostServeResult(True, True, receipt)
