"""Verify the explicit standard-venv links without relaxing other path checks."""
from pathlib import Path

from scripts.validation.windows_qualification_inputs import canonical, digest_file


NAMES = frozenset(("python.exe", "pythonw.exe", "python3.dll", "python313.dll",
                   "vcruntime140.dll", "vcruntime140_1.dll"))


def verify_interpreter(data):
    links, bindings = data["interpreter_links"], data["bindings"]
    if not isinstance(links, dict) or not isinstance(bindings, dict):
        raise ValueError("Invalid interpreter link bindings")
    if not links:
        return canonical(data["python"])
    python = Path(data["python"])
    directory = canonical(python.parent)
    if python != directory / "python.exe" or set(links) != {
            str(directory / name) for name in NAMES}:
        raise ValueError("Only the complete standard CLI venv link set is accepted")
    config = canonical(directory.parent / "pyvenv.cfg")
    if str(config) not in bindings:
        raise ValueError("The lexical venv configuration must be bound")
    for name, binding in links.items():
        if not isinstance(binding, dict) or set(binding) != {"target", "sha256"}:
            raise ValueError("Invalid interpreter link record")
        link, target = Path(name), canonical(binding["target"])
        if (not link.is_symlink()
                or Path(str(link.readlink()).removeprefix("\\\\?\\")) != target
                or link.resolve(strict=True) != target
                or bindings.get(str(link)) != binding["sha256"]
                or bindings.get(str(target)) != binding["sha256"]
                or digest_file(target) != binding["sha256"]):
            raise ValueError("Frozen interpreter link identity changed")
    return python
