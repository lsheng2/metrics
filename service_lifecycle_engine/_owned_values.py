"""Neutral immutable workload inputs and observation receipts."""
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal


class UnsupportedProfileError(ValueError):
    pass


class ScopeOpenError(RuntimeError):
    pass


class ScopeStateError(RuntimeError):
    pass


class EntryProofError(RuntimeError):
    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


class AdmissionError(RuntimeError):
    def __init__(self, code: str, phase: str, native_error: int | None):
        self.code, self.phase, self.native_error = code, phase, native_error
        super().__init__(f"{code}: {phase}: {native_error}")


def _absolute(path: Path) -> None:
    if not isinstance(path, Path) or not path.is_absolute() or "\0" in str(path):
        raise ValueError("An absolute Path without NUL is required")


@dataclass(frozen=True, slots=True)
class StdioSpec:
    stdin: str = "null"
    stdout: str | Path = "inherit"
    stderr: str | Path = "inherit"

    def __post_init__(self):
        if self.stdin not in ("null", "inherit"):
            raise ValueError("stdin must be null or inherit")
        for name, value in (("stdout", self.stdout), ("stderr", self.stderr)):
            if isinstance(value, Path):
                _absolute(value)
            elif value not in (("null", "inherit", "stdout") if name == "stderr"
                               else ("null", "inherit")):
                raise ValueError(f"Invalid {name} binding")


@dataclass(frozen=True, slots=True)
class StopFile:
    path: Path

    def __post_init__(self):
        _absolute(self.path)


@dataclass(frozen=True, slots=True)
class LaunchSpec:
    argv: tuple[str, ...]
    cwd: Path
    environment: tuple[tuple[str, str], ...]
    stdio: StdioSpec
    stop: StopFile | None = None
    console_role: Literal["worker", "allocator"] = field(default="worker", kw_only=True)

    def __post_init__(self):
        if (type(self.argv) is not tuple or not self.argv or not self.argv[0]
                or any(not isinstance(arg, str) or "\0" in arg for arg in self.argv)):
            raise ValueError("argv must be a nonempty tuple of NUL-free strings")
        _absolute(self.cwd)
        if type(self.environment) is not tuple:
            raise TypeError("environment must be an explicit immutable tuple")
        seen = set()
        for pair in self.environment:
            if (type(pair) is not tuple or len(pair) != 2
                    or any(not isinstance(item, str) or "\0" in item for item in pair)):
                raise ValueError("Invalid environment pair")
            key, _ = pair
            if not key or "=" in key or key.upper() in seen:
                raise ValueError("Environment keys must be nonempty and case-insensitively unique")
            seen.add(key.upper())
        if not isinstance(self.stdio, StdioSpec):
            raise TypeError("stdio must be StdioSpec")
        if self.stop is not None and not isinstance(self.stop, StopFile):
            raise TypeError("stop must be StopFile or None")
        if type(self.console_role) is not str or self.console_role not in ("worker", "allocator"):
            raise ValueError("console_role must be worker or allocator")
        if self.console_role == "allocator" and "inherit" in (
                self.stdio.stdin, self.stdio.stdout, self.stdio.stderr):
            raise ValueError("A console allocator requires explicit non-inherited stdio")


@dataclass(frozen=True, slots=True)
class NativeExit:
    kind: str
    code: int | None
    signal: int | None
    manager_result: str | None


@dataclass(frozen=True, slots=True)
class RootObservation:
    state: Literal["running", "exited", "timeout", "unknown"]
    exit: NativeExit | None
    errors: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class StopRequest:
    state: Literal["requested", "already-exited", "unsupported", "unknown"]
    errors: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ControlReceipt:
    state: Literal["requested", "already-exited", "unknown"]
    event: Literal["break", "interrupt"]
    sequence: int
    sent_at: float | None
    errors: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ProcessScopeSnapshot:
    state: Literal["complete-empty", "complete-nonempty", "unknown"]
    member_pids: tuple[int, ...]
    errors: tuple[str, ...]
    complete: bool
    role: Literal["workload", "host"]
    scope_id: str
    self_pid: int | None
    coverage_start: float
    observed_from: float
    observed_through: float
    phase: Literal["observe", "pre-cleanup", "final"]


@dataclass(frozen=True, slots=True)
class WorkloadResult:
    normal: bool
    errors: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class AbortResult:
    reason: str
    requested: bool
    observed_effect: str
    cleanup_complete: bool
    errors: tuple[str, ...]
