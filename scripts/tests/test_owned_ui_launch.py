"""Packet-to-browser consumption checks; every process/browser IO boundary is fake."""
import hashlib

import pytest

from scripts.validation.windows_qualification_inputs import QualificationError
from ui_web.tests import report_authoring_browser_support as browser_support
from ui_web.tests.test_report_browser_lifecycle import BrowserResources


def packet_fixture(tmp_path):
    source = tmp_path / "source"
    (source / "scripts/validation").mkdir(parents=True)
    (source / "scripts/validation/run_report_authoring_tests.py").write_text("# not executed\n")
    (source / "ui_web/tests").mkdir(parents=True)
    (source / "ui_web/tests/test_synthetic.py").write_text("# not executed\n")
    browser = tmp_path / "browser.exe"
    browser.write_bytes(b"synthetic pinned browser, never executed")
    output = tmp_path / "run-once"
    output.mkdir()
    packet = {
        "schema_version": 2,
        "source_root": str(source), "output_root": str(output),
        "actor_python": str(tmp_path / "python.exe"),
        "chrome_executable": str(browser),
        "bindings": {str(browser): hashlib.sha256(browser.read_bytes()).hexdigest()},
        "console_role": "worker",
        "nodes": ["ui_web/tests/test_synthetic.py::test_browser"],
    }
    return packet, output, browser


def test_packet_pin_reaches_actual_fixture_launcher_without_ambient_discovery(monkeypatch, tmp_path):
    from scripts.validation import owned_ui_launch as subject

    packet, output, browser = packet_fixture(tmp_path)
    resources = BrowserResources(None)
    monkeypatch.setattr(browser_support, "sync_playwright", lambda: resources)
    calls = []
    receipt = {"passed": True}

    def original_job(spec, *, artifacts, deadline):
        calls.append((artifacts, deadline))
        assert spec.console_role == "worker"
        assert spec.stdio.stdin == "null"
        assert spec.stdio.stdout == output / "stdout.log"
        assert spec.argv[:2] == (packet["actor_python"], "-I")
        assert str(output / "junit.xml") in spec.argv
        environment = dict(spec.environment)
        assert environment["LOCALAPPDATA"] == str(output / "localappdata")
        assert environment["AUTHORING_UI_EVIDENCE_ROOT"] == str(output)
        assert environment["AUTHORING_UI_CHROME_EXECUTABLE"] == str(browser)
        assert environment["AUTHORING_UI_CHROME_SHA256"] == packet["bindings"][str(browser)]
        assert "PROGRAMFILES" not in environment
        for key, value in environment.items():
            monkeypatch.setenv(key, value)
        with browser_support.BrowserPage("http://127.0.0.1:1/"):
            pass
        return receipt

    monkeypatch.setattr(subject, "run_owned_job", original_job)
    result = subject.run_ui_job(
        packet, system_environment={"SYSTEMROOT": str(tmp_path)}, artifacts=output, deadline=1234.5,
    )

    assert result is receipt
    assert calls == [(output, 1234.5)]
    assert resources.launch_arguments == [{"headless": True, "executable_path": str(browser)}]
    assert resources.stops == 1


@pytest.mark.parametrize("fault", [
    "missing-binding", "changed-browser", "allocator", "host-node", "ambient-environment", "overlap",
    "old-schema", "host-via-parent",
])
def test_invalid_ui_plan_refuses_before_any_job_or_directory_creation(monkeypatch, tmp_path, fault):
    from scripts.validation import owned_ui_launch as subject

    packet, output, browser = packet_fixture(tmp_path)
    environment = {"SYSTEMROOT": str(tmp_path)}
    if fault == "missing-binding":
        packet["bindings"].clear()
    elif fault == "changed-browser":
        browser.write_bytes(b"changed after issuance")
    elif fault == "allocator":
        packet["console_role"] = "allocator"
    elif fault == "host-node":
        packet["nodes"] = ["ai_host/tests/test_synthetic.py::test_wrong_lane"]
    elif fault == "host-via-parent":
        path = tmp_path / "source/ai_host/tests/test_synthetic.py"
        path.parent.mkdir(parents=True)
        path.write_text("# not executed\n")
        packet["nodes"] = ["ui_web/tests/../../ai_host/tests/test_synthetic.py::test_wrong_lane"]
    elif fault == "ambient-environment":
        environment["HTTP_PROXY"] = "http://synthetic.example.test"
    elif fault == "overlap":
        packet["source_root"] = str(output)
    else:
        packet["schema_version"] = 1
    calls = []
    monkeypatch.setattr(subject, "run_owned_job", lambda *args, **kwargs: calls.append(args))

    with pytest.raises((ValueError, QualificationError)):
        subject.run_ui_job(packet, system_environment=environment, artifacts=output, deadline=1234.5)

    assert calls == []
    assert list(output.iterdir()) == []


def test_static_plan_materialization_does_not_create_dispatch_output(tmp_path):
    from scripts.validation import owned_ui_launch as subject

    packet, output, browser = packet_fixture(tmp_path)
    output.rmdir()

    spec = subject.build_ui_launch_spec(
        packet, system_environment={"SYSTEMROOT": str(tmp_path)}, artifacts=output,
    )

    assert not output.exists()
    assert dict(spec.environment)["AUTHORING_UI_CHROME_EXECUTABLE"] == str(browser)


def test_browser_rechecks_pin_if_bytes_change_after_plan_construction(monkeypatch, tmp_path):
    from scripts.validation import owned_ui_launch as subject

    packet, output, browser = packet_fixture(tmp_path)
    resources = BrowserResources(None)
    monkeypatch.setattr(browser_support, "sync_playwright", lambda: resources)

    def original_job(spec, **kwargs):
        for key, value in spec.environment:
            monkeypatch.setenv(key, value)
        browser.write_bytes(b"changed before fixture consumption")
        with browser_support.BrowserPage("http://127.0.0.1:1/"):
            pytest.fail("Changed browser must not reach the page")

    monkeypatch.setattr(subject, "run_owned_job", original_job)
    with pytest.raises(ValueError, match="browser"):
        subject.run_ui_job(
            packet, system_environment={"SYSTEMROOT": str(tmp_path)}, artifacts=output, deadline=1234.5,
        )

    assert resources.launch_arguments == []
    assert resources.stops == 0
