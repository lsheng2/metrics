import os
from pathlib import Path
import socket
from tempfile import TemporaryDirectory

from scripts.validation.run_report_authoring_tests import (
    guarded_connect,
    guarded_create_connection,
    guarded_getaddrinfo,
    guarded_socketpair,
    test_settings,
)


socket.socket.connect = guarded_connect(socket.socket.connect, allow_loopback=False)
socket.socket.connect_ex = guarded_connect(
    socket.socket.connect_ex, allow_loopback=False, operation="connect_ex")
socket.create_connection = guarded_create_connection(socket.create_connection, allow_loopback=False)
socket.getaddrinfo = guarded_getaddrinfo(socket.getaddrinfo, allow_loopback=False)
socket.socketpair = guarded_socketpair(socket.socketpair)

_database = Path(os.environ["PM_TEST_DATABASE"])
_temporary_data = TemporaryDirectory(prefix="project-cli-settings-", dir=_database.parent)
globals().update(test_settings(Path(_temporary_data.name)))
DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": str(_database)}}
