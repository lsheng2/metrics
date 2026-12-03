"""Pure payload checks; no child process or Windows Job is created."""
import json
import os
import time
from types import SimpleNamespace

import pytest

from service_lifecycle_engine.tests import owned_native_payload_proposal as payload


@pytest.mark.parametrize("stay", [False, True])
def test_root_ready_preserves_distinct_creator_and_actor_through_hold(
    tmp_path, monkeypatch, stay,
):
    monkeypatch.setattr(payload.subprocess, "Popen",
                        lambda *args, **kwargs: SimpleNamespace(pid=202))
    (tmp_path / "child-ready").write_text('{"pid": 303}', encoding="utf-8")
    (tmp_path / "root-stop").touch()

    payload.root_with_child(tmp_path, time.monotonic() + 1, stay=stay)

    assert json.loads((tmp_path / "root-ready").read_text(encoding="utf-8")) == {
        "pid": os.getpid(), "child_creation_pid": 202, "child_pid": 303,
    }
