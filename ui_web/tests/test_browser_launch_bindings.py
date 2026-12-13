import ast
from copy import deepcopy
import hashlib
from pathlib import Path
from types import SimpleNamespace

import pytest

from ui_web.tests import report_authoring_browser_support as support
from ui_web.tests import browser_launch_policy


ROOT = Path(__file__).parent
ENVIRONMENT = ("AUTHORING_UI_EVIDENCE_ROOT", "AUTHORING_UI_CHROME_EXECUTABLE",
               "AUTHORING_UI_CHROME_SHA256")


def is_launch(node):
    return (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
            and node.func.attr == "launch" and isinstance(node.func.value, ast.Attribute)
            and node.func.value.attr == "chromium")


def launches():
    programs = []
    paths = [*ROOT.glob("*.py"),
             ROOT.parents[1] / "ai_host/tests/test_workbench_browser_join.py"]
    for path in sorted(paths):
        if path.name == "report_authoring_browser_support.py":
            continue
        tree = ast.parse(path.read_bytes())
        expected = {id(node) for node in ast.walk(tree) if is_launch(node)}
        found = set()
        for parent in ast.walk(tree):
            body = getattr(parent, "body", None)
            if not isinstance(body, list):
                continue
            for index, statement in enumerate(body):
                prefix = []
                if index and isinstance(body[index - 1], ast.Assign):
                    value = body[index - 1].value
                    if isinstance(value, ast.Call) and isinstance(value.func, ast.Name) \
                            and value.func.id == "browser_launch_options":
                        prefix = [body[index - 1]]
                if isinstance(statement, ast.Assign) and isinstance(statement.value, ast.Call):
                    call = statement.value
                    if (isinstance(call.func, ast.Attribute) and call.func.attr == "start"
                            and isinstance(call.func.value, ast.Call)
                            and isinstance(call.func.value.func, ast.Name)
                            and call.func.value.func.id == "sync_playwright"
                            and index + 1 < len(body) and isinstance(body[index + 1], ast.Assign)
                            and is_launch(body[index + 1].value)):
                        found.add(id(body[index + 1].value))
                        programs.append((path, [*prefix, statement, body[index + 1]]))
                elif isinstance(statement, ast.With) and statement.body:
                    context = statement.items[0].context_expr
                    first = statement.body[0]
                    if (isinstance(context, ast.Call) and isinstance(context.func, ast.Name)
                            and context.func.id == "sync_playwright"
                            and isinstance(first, ast.Assign) and is_launch(first.value)):
                        found.add(id(first.value))
                        owned = deepcopy(statement)
                        owned.body = [deepcopy(first)]
                        programs.append((path, [*prefix, owned]))
        assert expected == found, f"Unclassified browser launch in {path.name}"
    assert programs, "Browser binding guard cannot be vacuous"
    return programs


class PlaywrightBoundary:
    def __init__(self):
        self.started = False
        self.options = []
        self.chromium = SimpleNamespace(launch=self.launch)

    def start(self):
        self.started = True
        return self

    __enter__ = start

    def __exit__(self, *args):
        return False

    def launch(self, **options):
        self.options.append(options)
        return object()


def execute(path, statements, boundary):
    code = compile(ast.Module(body=deepcopy(statements), type_ignores=[]), str(path), "exec")
    exec(code, {"sync_playwright": lambda: boundary,
                "browser_launch_options": support.browser_launch_options})


@pytest.fixture(autouse=True)
def no_ambient_binding(monkeypatch):
    for name in ENVIRONMENT:
        monkeypatch.delenv(name, raising=False)


def test_all_direct_launchers_consume_qualified_executable(monkeypatch, tmp_path):
    executable = tmp_path / "chrome.exe"
    executable.write_bytes(b"synthetic image; never executed")
    for name, value in zip(ENVIRONMENT, (
        str(tmp_path), str(executable), hashlib.sha256(executable.read_bytes()).hexdigest(),
    )):
        monkeypatch.setenv(name, value)
    for path, statements in launches():
        boundary = PlaywrightBoundary()
        execute(path, statements, boundary)
        assert boundary.options == [{"headless": True, "executable_path": str(executable)}], path.name


def test_partial_binding_refuses_every_direct_launcher_before_start(monkeypatch, tmp_path):
    monkeypatch.setenv(ENVIRONMENT[0], str(tmp_path))
    for path, statements in launches():
        boundary = PlaywrightBoundary()
        with pytest.raises(ValueError, match="Complete qualified browser binding"):
            execute(path, statements, boundary)
        assert boundary.started is False and boundary.options == [], path.name


def test_ordinary_direct_launchers_keep_their_bundled_browser():
    for path, statements in launches():
        boundary = PlaywrightBoundary()
        execute(path, statements, boundary)
        assert boundary.options == [{"headless": True}], path.name


def test_metadata_consumers_restrict_routes_before_navigation():
    path = ROOT / "test_bug_trend_scope_metadata_views.py"
    tree = ast.parse(path.read_bytes())
    methods = [node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)
               and node.name in {"_exercise_htmx_refresh", "_loaded_hint_text"}]
    assert len(methods) == 2
    origin = "http://127.0.0.1:54321"
    for method in methods:
        block = next(node for node in ast.walk(method) if isinstance(node, ast.Try))
        statements = []
        for statement in block.body:
            statements.append(statement)
            if (isinstance(statement, ast.Expr) and isinstance(statement.value, ast.Call)
                    and isinstance(statement.value.func, ast.Attribute)
                    and statement.value.func.attr == "goto"):
                break
        routes = []

        def route(pattern, callback):
            assert pattern == "**/*"
            routes.append(callback)

        def goto(url, **kwargs):
            assert url == origin + "/metadata" and len(routes) == 1
            for address, expected in (
                (origin + "/api", "continue"),
                ("http://127.0.0.1:3001/", "abort"),
                ("http://127.0.0.1:8017/", "abort"),
                ("http://127.0.0.1:54321.evil.invalid/", "abort"),
                ("http://127.0.0.1:54321@evil.invalid/", "abort"),
                ("https://external.invalid/", "abort"),
                ("data:text/plain,owned", "continue"),
                (f"blob:{origin}/owned", "continue"),
            ):
                actions = []
                request = SimpleNamespace(
                    request=SimpleNamespace(url=address),
                    continue_=lambda: actions.append("continue"),
                    abort=lambda: actions.append("abort"),
                )
                routes[0](request)
                assert actions == [expected], address

        page = SimpleNamespace(route=route, goto=goto)
        namespace = {
            "browser": SimpleNamespace(new_page=lambda **kwargs: page),
            "self": SimpleNamespace(live_server_url=origin), "url": origin + "/metadata",
            "route_owned_origin": browser_launch_policy.route_owned_origin,
        }
        exec(compile(ast.Module(body=deepcopy(statements), type_ignores=[]), str(path), "exec"), namespace)


def test_workbench_consumer_restricts_routes_before_navigation():
    path = ROOT.parents[1] / "ai_host/tests/test_workbench_browser_join.py"
    tree = ast.parse(path.read_bytes())
    block = next(node for node in ast.walk(tree) if isinstance(node, ast.With)
                 and isinstance(node.items[0].context_expr, ast.Call)
                 and isinstance(node.items[0].context_expr.func, ast.Name)
                 and node.items[0].context_expr.func.id == "sync_playwright")
    statements = []
    for statement in block.body[1:]:
        if isinstance(statement, ast.Try):
            statements.append(statement.body[0])
            break
        statements.append(statement)
    origin = "http://127.0.0.1:54321"
    routes = []

    def route(pattern, callback):
        assert pattern == "**/*"
        routes.append(callback)

    def goto(url):
        assert url == origin + "/workbench/?scope_id=1&begin=2026-08-03&end=2026-08-09"
        assert len(routes) == 1
        for address, expected in (
            (origin + "/ai/assets/chat.js", "continue"),
            ("http://127.0.0.1:8017/", "abort"),
            ("http://127.0.0.1:54321.evil.invalid/", "abort"),
            ("http://127.0.0.1:54321@evil.invalid/", "abort"),
            ("https://external.invalid/", "abort"),
            ("data:text/plain,owned", "continue"),
            (f"blob:{origin}/owned", "continue"),
        ):
            actions = []
            routes[0](SimpleNamespace(
                request=SimpleNamespace(url=address),
                continue_=lambda: actions.append("continue"),
                abort=lambda: actions.append("abort"),
            ))
            assert actions == [expected], address
        return SimpleNamespace(status=200)

    page = SimpleNamespace(route=route, goto=goto,
                           set_default_timeout=lambda timeout: None, on=lambda *args: None)
    namespace = {"browser": SimpleNamespace(new_page=lambda **kwargs: page),
                 "base": origin, "scopes": {"scope": 1},
                 "route_owned_origin": browser_launch_policy.route_owned_origin}
    exec(compile(ast.Module(body=deepcopy(statements), type_ignores=[]), str(path), "exec"), namespace)
