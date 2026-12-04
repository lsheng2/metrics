"""Exercise frozen CLI-only interpreter links without starting a process."""
import hashlib
import json

import pytest

from scripts.tests.test_owned_qualification_packet import wired


NAMES = ("python.exe", "pythonw.exe", "python3.dll", "python313.dll",
         "vcruntime140.dll", "vcruntime140_1.dll")


def direct_packet(monkeypatch, tmp_path):
    subject, manifest, output, calls, state, data = wired(monkeypatch, tmp_path)
    base, scripts = tmp_path / "base", tmp_path / "venv" / "Scripts"
    base.mkdir()
    scripts.mkdir(parents=True)
    config = scripts.parent / "pyvenv.cfg"
    config.write_text("synthetic-private-venv")
    data["bindings"][str(config)] = hashlib.sha256(config.read_bytes()).hexdigest()
    links = {}
    for name in NAMES:
        target, link = base / name, scripts / name
        target.write_bytes(b"synthetic-image")
        link.symlink_to(target)
        digest = hashlib.sha256(target.read_bytes()).hexdigest()
        links[str(link)] = {"target": str(target), "sha256": digest}
        data["bindings"].update({str(link): digest, str(target): digest})
    data.update(schema_version=2, python=str(scripts / "python.exe"), interpreter_links=links)
    manifest.write_text(json.dumps(data))
    return subject, manifest, output, calls, state, data, scripts, base


def test_direct_packet_preserves_lexical_venv_entry(monkeypatch, tmp_path):
    subject, manifest, output, calls, _, data, _, _ = direct_packet(monkeypatch, tmp_path)
    assert subject.run_next(manifest, output)["passed"]
    assert calls[0][0].argv[0] == data["python"]
    assert calls[0][0].argv[0] != data["interpreter_links"][data["python"]]["target"]


@pytest.mark.parametrize("fault", ["copy", "retarget", "unbound-target", "missing-link"])
def test_direct_packet_refuses_unbound_link_before_dispatch(monkeypatch, tmp_path, fault):
    subject, manifest, output, calls, _, data, scripts, base = direct_packet(monkeypatch, tmp_path)
    link = scripts / "python.exe"
    if fault == "copy":
        link.unlink()
        link.write_bytes(b"synthetic-image")
    elif fault == "retarget":
        replacement = base / "replacement.exe"
        replacement.write_bytes(b"synthetic-image")
        link.unlink()
        link.symlink_to(replacement)
    elif fault == "unbound-target":
        del data["bindings"][str(base / "python.exe")]
    else:
        del data["interpreter_links"][str(scripts / "python3.dll")]
    manifest.write_text(json.dumps(data))
    with pytest.raises(ValueError):
        subject.run_next(manifest, output)
    assert calls == []


def test_direct_packet_rechecks_link_identity_after_execution(monkeypatch, tmp_path):
    subject, manifest, output, calls, _, _, scripts, base = direct_packet(monkeypatch, tmp_path)
    original = subject.run_owned_job

    def run(*args, **kwargs):
        result = original(*args, **kwargs)
        replacement = base / "replacement.exe"
        replacement.write_bytes(b"synthetic-image")
        link = scripts / "python.exe"
        link.unlink()
        link.symlink_to(replacement)
        return result

    monkeypatch.setattr(subject, "run_owned_job", run)
    with pytest.raises(ValueError):
        subject.run_next(manifest, output)
    assert len(calls) == 1
    assert json.loads((output / "state.json").read_text())["failed"]
