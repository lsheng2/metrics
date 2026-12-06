from pathlib import Path
import runpy
import sys

import pytest


ACTOR = Path(__file__).resolve().parents[1] / "validation" / "owned_node_actor.py"


@pytest.mark.parametrize("module_name", ["__mp_main__", "actor_inspection"])
def test_spawn_replay_does_not_reenter_packet_or_pytest(monkeypatch, tmp_path, module_name):
    calls = []

    def forbidden_packet_read(path):
        calls.append(("packet", str(path)))
        raise AssertionError("Spawn replay must not read an execution packet")

    def forbidden_pytest(*args, **kwargs):
        calls.append(("pytest",))
        raise AssertionError("Spawn replay must not start another pytest run")

    monkeypatch.setattr(sys, "argv", [
        str(ACTOR), str(tmp_path / "packet.json"), str(tmp_path / "output"),
        "0" * 64, "0" * 64,
    ])
    monkeypatch.setattr(Path, "read_bytes", forbidden_packet_read)
    monkeypatch.setattr(pytest, "main", forbidden_pytest)

    runpy.run_path(str(ACTOR), run_name=module_name)

    assert calls == []
    assert not (tmp_path / "output").exists()
