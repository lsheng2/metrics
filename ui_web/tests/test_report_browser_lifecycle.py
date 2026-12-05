import hashlib
import socket
from types import SimpleNamespace
import unittest

import pytest

from ui_web.tests import report_authoring_browser_support as support
from ui_web.tests import test_report_completion_browser as completion_tests
from ui_web.tests import test_report_template_browser as templates


@pytest.fixture(autouse=True)
def isolated_browser_binding(monkeypatch):
    for name in ("AUTHORING_UI_EVIDENCE_ROOT", "AUTHORING_UI_CHROME_EXECUTABLE", "AUTHORING_UI_CHROME_SHA256"):
        monkeypatch.delenv(name, raising=False)


def qualified_browser(monkeypatch, tmp_path):
    executable = tmp_path / "pinned-chrome.exe"
    executable.write_bytes(b"synthetic browser image, never executed")
    monkeypatch.setenv("AUTHORING_UI_EVIDENCE_ROOT", str(tmp_path))
    monkeypatch.setenv("AUTHORING_UI_CHROME_EXECUTABLE", str(executable))
    monkeypatch.setenv("AUTHORING_UI_CHROME_SHA256", hashlib.sha256(executable.read_bytes()).hexdigest())
    return executable


class InjectedFailure(RuntimeError):
    pass


class BrowserResources:
    def __init__(self, stage):
        self.stage = stage
        self.active = False
        self.stops = 0
        self.launch_arguments = []
        self.page = SimpleNamespace(
            route=lambda *args: None,
            goto=lambda *args, **kwargs: self.fail("goto"),
            wait_for_selector=lambda *args: self.fail("wait"),
        )
        self.context = SimpleNamespace(
            new_page=self.new_page, add_cookies=lambda *args: None,
        )
        self.browser = SimpleNamespace(new_context=self.new_context, close=self.close_browser)
        self.chromium = SimpleNamespace(launch=self.launch)

    def fail(self, stage):
        if self.stage == stage:
            raise InjectedFailure(stage)

    def __enter__(self):
        self.fail("start")
        self.active = True
        return self

    def start(self):
        return self.__enter__()

    def __exit__(self, *args):
        self.stop()

    def stop(self):
        if self.active:
            self.stops += 1
            self.active = False

    def launch(self, **kwargs):
        self.launch_arguments.append(kwargs)
        self.fail("launch")
        return self.browser

    def new_context(self, **kwargs):
        self.fail("context")
        return self.context

    def new_page(self):
        self.fail("page")
        return self.page

    def close_browser(self):
        assert self.active, "The browser must close before its driver"
        self.fail("close")


CASES = [
    (kind, stage) for kind in ("browser", "project")
    for stage in (None, "body", "start", "launch", "context", "page", "goto", "close")
] + [("browser", "wait")]


@pytest.mark.parametrize(("kind", "stage"), CASES)
def test_report_browser_cleanup_survives_every_owned_failure(monkeypatch, kind, stage):
    resources = BrowserResources(stage)
    original_connect = socket.socket.connect
    monkeypatch.setattr(support, "sync_playwright", lambda: resources)
    factory = support.BrowserPage if kind == "browser" else templates.ProjectPage
    try:
        if stage is None:
            with factory("http://127.0.0.1:1/") as page:
                assert page is resources.page
        else:
            with pytest.raises(InjectedFailure, match=stage):
                with factory("http://127.0.0.1:1/") as page:
                    assert page is resources.page
                    resources.fail("body")
        assert resources.active is False
        assert resources.stops == (0 if stage == "start" else 1)
        assert socket.socket.connect is original_connect
    finally:
        resources.stop()
        socket.socket.connect = original_connect


def test_browser_observer_is_installed_before_first_navigation(monkeypatch):
    resources = BrowserResources(None)
    events = []
    resources.page.goto = lambda *args, **kwargs: events.append("goto")
    monkeypatch.setattr(support, "sync_playwright", lambda: resources)

    with support.BrowserPage("http://127.0.0.1:1/", before_goto=lambda page: events.append("observer")):
        assert events == ["observer", "goto"]

    assert resources.stops == 1


def test_browser_observer_failure_releases_browser_and_driver_before_navigation(monkeypatch):
    resources = BrowserResources(None)
    navigation = []
    original_connect = socket.socket.connect
    resources.page.goto = lambda *args, **kwargs: navigation.append("goto")
    monkeypatch.setattr(support, "sync_playwright", lambda: resources)

    def fail_observer(page):
        raise InjectedFailure("observer")

    with pytest.raises(InjectedFailure, match="observer"):
        with support.BrowserPage("http://127.0.0.1:1/", before_goto=fail_observer):
            pytest.fail("A failed observer must not enter the body")

    assert navigation == []
    assert resources.active is False
    assert resources.stops == 1
    assert socket.socket.connect is original_connect


def test_browser_consumes_explicit_frozen_executable_without_channel_discovery(monkeypatch, tmp_path):
    resources = BrowserResources(None)
    executable = qualified_browser(monkeypatch, tmp_path)
    monkeypatch.setattr(support, "sync_playwright", lambda: resources)

    with support.BrowserPage("http://127.0.0.1:1/"):
        pass

    assert resources.launch_arguments == [{
        "headless": True, "executable_path": str(executable),
    }]


@pytest.mark.parametrize("executable", ["", "relative-chrome.exe"])
def test_invalid_explicit_browser_path_refuses_without_discovery(monkeypatch, tmp_path, executable):
    resources = BrowserResources(None)
    original_connect = socket.socket.connect
    qualified_browser(monkeypatch, tmp_path)
    monkeypatch.setenv("AUTHORING_UI_CHROME_EXECUTABLE", executable)
    monkeypatch.setattr(support, "sync_playwright", lambda: resources)

    with pytest.raises(ValueError, match="absolute"):
        with support.BrowserPage("http://127.0.0.1:1/"):
            pytest.fail("Invalid explicit browser path must not enter the body")

    assert resources.launch_arguments == []
    assert resources.stops == 0
    assert socket.socket.connect is original_connect


@pytest.mark.parametrize("missing", [
    ("AUTHORING_UI_CHROME_EXECUTABLE", "AUTHORING_UI_CHROME_SHA256"),
    ("AUTHORING_UI_CHROME_EXECUTABLE",),
    ("AUTHORING_UI_CHROME_SHA256",),
    ("AUTHORING_UI_EVIDENCE_ROOT",),
])
def test_partial_qualification_context_refuses_before_driver_start(monkeypatch, tmp_path, missing):
    qualified_browser(monkeypatch, tmp_path)
    for name in missing:
        monkeypatch.delenv(name)
    resources = BrowserResources(None)
    monkeypatch.setattr(support, "sync_playwright", lambda: resources)

    with pytest.raises(ValueError, match="binding"):
        with support.BrowserPage("http://127.0.0.1:1/"):
            pytest.fail("Partial qualification must not fall back to browser discovery")

    assert resources.launch_arguments == []
    assert resources.stops == 0


@pytest.mark.parametrize("fault", ["changed", "missing", "malformed-hash"])
def test_qualified_browser_integrity_refuses_before_driver_start(monkeypatch, tmp_path, fault):
    executable = qualified_browser(monkeypatch, tmp_path)
    if fault == "changed":
        executable.write_bytes(b"different synthetic image")
    elif fault == "missing":
        executable.unlink()
    else:
        monkeypatch.setenv("AUTHORING_UI_CHROME_SHA256", "not-a-sha256")
    resources = BrowserResources(None)
    monkeypatch.setattr(support, "sync_playwright", lambda: resources)

    with pytest.raises(ValueError, match="browser"):
        with support.BrowserPage("http://127.0.0.1:1/"):
            pytest.fail("An unverified browser must not be launched")

    assert resources.launch_arguments == []
    assert resources.stops == 0


@pytest.mark.parametrize("method_name", [
    "test_shouldKeepPageGetAndNonTriggerTextLookupFree",
    "test_shouldKeepMountedHeadingCodeAndLinkLookupFree",
])
def test_mounted_boundary_loop_stops_on_first_failure_without_success_marker(monkeypatch, capsys, method_name):
    attempts = []

    class FailingBrowser:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            attempts.append("launch")
            raise InjectedFailure("browser precondition")

        def __exit__(self, *args):
            return False

    monkeypatch.setattr(completion_tests, "BrowserPage", FailingBrowser)
    monkeypatch.setattr(completion_tests, "browser_page", FailingBrowser)
    case = completion_tests.TestReportCompletionBrowser(method_name)
    case.setUp = lambda: None
    case.tearDown = lambda: None
    case.create_draft = lambda *args: SimpleNamespace(draft_id="synthetic-draft")
    case.editor_url = lambda *args: "http://127.0.0.1:1/"
    case.completion = SimpleNamespace(reference_reader=SimpleNamespace(calls=[]))
    result = unittest.TestResult()

    case.run(result)

    assert not result.wasSuccessful()
    assert attempts == ["launch"]
    assert "MOUNTED_NO_QUERY_" not in capsys.readouterr().out
