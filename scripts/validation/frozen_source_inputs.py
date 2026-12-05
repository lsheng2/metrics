"""Read-only bootstrap guards for qualification source snapshots."""
import hashlib
from pathlib import Path
import stat
import sys


def require_qualification_interpreter(executable):
    if (sys.version_info[:3] != (3, 13, 10) or not sys.flags.isolated
            or sys.flags.optimize or sys.dont_write_bytecode is not True):
        raise ValueError("Qualification requires pinned Python3.13.10 with -I -B and no optimization")
    if Path(sys.executable).resolve(strict=True) != Path(executable).resolve(strict=True):
        raise ValueError("Qualification interpreter differs from the frozen wrapper")


def verify_source_tree(source, bindings):
    source = Path(source)
    if not source.is_absolute() or source.resolve(strict=True) != source or not source.is_dir():
        raise ValueError("Frozen source must be a canonical directory")
    expected = {Path(name).relative_to(source): digest for name, digest in bindings.items()
                if Path(name).is_relative_to(source)}
    if not expected:
        raise ValueError("Frozen source inventory cannot be empty")
    directories = {parent for path in expected for parent in path.parents}
    pending, seen = [source], set()
    while pending:
        for path in pending.pop().iterdir():
            relative = path.relative_to(source)
            if path.is_symlink() or path.is_junction() or path.resolve(strict=True) != path:
                raise ValueError(f"Unbound source redirection: {relative}")
            if path.is_dir():
                if relative not in directories:
                    raise ValueError(f"Unbound source directory: {relative}")
                pending.append(path)
                continue
            if not path.is_file() or relative not in expected:
                raise ValueError(f"Unbound source file: {relative}")
            metadata = path.stat()
            if metadata.st_nlink != 1 or metadata.st_mode & stat.S_IWRITE:
                raise ValueError(f"Source file is not a private read-only input: {relative}")
            with path.open("rb") as stream:
                actual = hashlib.file_digest(stream, "sha256").hexdigest()
            if actual != expected[relative]:
                raise ValueError(f"Frozen source bytes changed: {relative}")
            seen.add(relative)
    if seen != set(expected):
        raise ValueError("Frozen source inputs are missing")
    return len(seen)
