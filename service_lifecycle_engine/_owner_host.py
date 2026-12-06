"""Foreground coordinator retaining exclusivity through owner cleanup."""
from ._owned_values import ScopeStateError
from ._owner_host_identity import make_binding
from ._owner_policy_values import finite


class ForegroundHostedServiceHost:
    def __init__(self, *, namespace, owner, protected_discovery_dir, transport,
                 current_user_sid, server_instance_id, epoch_secret, clock,
                 max_frame_bytes=65536):
        if not callable(clock):
            raise ValueError("Owner host requires a monotonic clock")
        self._binding = make_binding(namespace, protected_discovery_dir, current_user_sid,
                                     server_instance_id, epoch_secret, max_frame_bytes)
        self._owner, self._transport, self._clock = owner, transport, clock
        self._state = "new"
        self._close_error = None
        self._close_result = None

    def _deadline(self, deadline):
        if not finite(deadline):
            raise ValueError("Host deadline must be finite")
        now = self._clock()
        if not finite(now):
            raise ValueError("Host clock must return finite monotonic time")
        if now >= deadline:
            raise TimeoutError("Owner host deadline expired")

    def open(self, *, deadline):
        if self._state != "new":
            raise ScopeStateError("Owner host cannot be reopened")
        self._deadline(deadline)
        self._state = "opening"
        try:
            self._transport.acquire_first_instance(self._binding.pipe_name, deadline=deadline)
        except BaseException:
            self._state = "failed_open"
            raise
        try:
            self._transport.publish_binding(self._binding, deadline=deadline)
        except BaseException as publication:
            self._state = "failed_open"
            try:
                self._transport.retire_binding(self._binding, deadline=deadline)
            except BaseException as retirement:
                raise BaseExceptionGroup("Owner publication and retirement failed",
                                         [publication, retirement])
            self._transport.release_first_instance()
            raise
        self._state = "open"
        return self._binding

    def serve_one(self, *, deadline):
        if self._state != "open":
            raise ScopeStateError("Owner host is not accepting connections")
        self._deadline(deadline)
        from ._owner_wire_server import serve_connection

        return serve_connection(self._transport.accept(deadline=deadline), self._binding,
                                self._owner, self._clock, deadline)

    def close(self, *, deadline):
        if self._close_error is not None:
            raise self._close_error
        if self._state == "closed":
            return self._close_result
        if self._state not in ("open", "retiring"):
            raise ScopeStateError("Owner host cannot close in this state")
        self._deadline(deadline)
        if self._state == "open":
            self._transport.stop_accepting()
            self._state = "closing"
            try:
                self._close_result = self._owner.close(deadline=deadline)
            except BaseException as error:
                self._close_error = error
                self._state = "failed_close"
                raise
            self._state = "retiring"
        self._transport.retire_binding(self._binding, deadline=deadline)
        self._state = "releasing"
        try:
            self._transport.release_first_instance()
        except BaseException as error:
            self._close_error = error
            self._state = "failed_release"
            raise
        self._state = "closed"
        return self._close_result
