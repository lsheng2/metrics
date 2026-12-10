"""Optional file read-port composition, independent of framework and authority policy."""
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
from typing import Protocol


class FileReadPort(Protocol):
    def read(self, path: Path, *, limit: int, expected_size: int | None) -> bytes: ...


_READ_PORT: ContextVar[FileReadPort | None] = ContextVar('archive_file_read_port', default=None)


def current_read_port():
    return _READ_PORT.get()


@contextmanager
def using_read_port(port: FileReadPort):
    token = _READ_PORT.set(port)
    try:
        yield
    finally:
        _READ_PORT.reset(token)
