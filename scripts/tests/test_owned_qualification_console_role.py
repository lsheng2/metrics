"""All eight real controller steps choose roles at the creation boundary."""
import pytest

from scripts.tests.test_owned_qualification_packet import wired

pytestmark = pytest.mark.xfail(reason="OWN-QUAL-CONSOLE-ROLE exact contract pending implementation")


def test_only_host_actor_requests_allocator_and_all_original_deadlines_are_retained(monkeypatch, tmp_path):
    subject, manifest, output, calls, _, _ = wired(monkeypatch, tmp_path)
    for _ in range(8):
        assert subject.run_next(manifest, output)["passed"]
    assert [spec.console_role for spec, _ in calls] == [
        "worker", "worker", "worker", "worker", "worker", "worker", "allocator", "worker",
    ]
    assert [deadline for _, deadline in calls] == [
        120., 122., 124., 126., 128., 130., 712., 2814.,
    ]
    assert all(spec.stdio.stdin == "null" and spec.stdio.stdout != "inherit"
               and spec.stdio.stderr != "inherit" for spec, _ in calls)
