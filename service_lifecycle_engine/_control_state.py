"""Process-local serialization for the trusted private-console composition."""
from contextvars import ContextVar
from dataclasses import dataclass
from threading import RLock

from ._owned_values import ScopeStateError

lock = RLock()
active = None
attempted = False
launching = ContextVar("console_scope_launch", default=None)


@dataclass(slots=True)
class LaunchPermit:
    scope: object
    consumed: bool = False


def check_launch(scope):
    if active is not None:
        permit = launching.get()
        if permit is None or permit.scope is not scope or permit.consumed:
            raise ScopeStateError("creation outside the active console lease")
        permit.consumed = True
