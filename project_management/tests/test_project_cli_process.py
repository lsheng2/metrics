from contextlib import ExitStack
import json
import os
from pathlib import Path
import runpy
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from environs import Env
import pytest


class TestProjectCliProcess(TestCase):
    def test_shouldPersistBetweenSeparateLocalCliProcesses(self):
        root = Path(__file__).resolve().parents[2]
        with TemporaryDirectory() as directory:
            env = {**os.environ, 'PM_TEST_DATABASE': str(Path(directory) / 'catalog.sqlite3'),
                   'DJANGO_SETTINGS_MODULE': 'project_management.tests.process_settings'}

            def run(*arguments):
                return subprocess.run(
                    [sys.executable, '-I', '-B', str(root / 'manage.py'), *arguments], cwd=root, env=env,
                    stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=40, check=False,
                    creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0,
                )

            migration = run('migrate', 'project_management', '--noinput')
            self.assertEqual(0, migration.returncode, migration.stderr)
            created = run('project_catalog', 'create', '--key', 'standalone', '--name', 'Standalone')
            self.assertEqual(0, created.returncode, created.stderr)
            identity = json.loads(created.stdout)['result']['id']
            read = run('project_catalog', 'show', identity)
            self.assertEqual(0, read.returncode, read.stderr)
            self.assertEqual('standalone', json.loads(read.stdout)['result']['project']['key'])
            invalid = run('project_catalog', 'create', '--key', '../unsafe', '--name', 'Invalid')
            self.assertNotEqual(0, invalid.returncode)
            self.assertIn('"code": "INVALID_PROJECT"', invalid.stderr)
            self.assertNotIn('../unsafe', invalid.stderr)


def test_child_cli_settings_isolate_state_and_deny_dotenv_and_network(tmp_path, monkeypatch):
    def forbidden_dotenv(*args, **kwargs):
        raise AssertionError("Child CLI attempted to read dotenv")

    def forbidden_io(*args, **kwargs):
        raise RuntimeError("Child CLI reached real network IO")

    monkeypatch.setattr(Env, "read_env", forbidden_dotenv)
    monkeypatch.setattr(socket.socket, "connect", forbidden_io)
    monkeypatch.setattr(socket.socket, "connect_ex", forbidden_io)
    monkeypatch.setattr(socket, "create_connection", forbidden_io)
    monkeypatch.setattr(socket, "getaddrinfo", forbidden_io)
    monkeypatch.setattr(socket, "socketpair", forbidden_io)
    database = tmp_path / "catalog.sqlite3"
    with patch.dict(os.environ, {
        "PM_TEST_DATABASE": str(database),
        "METRICS_JIRA_API_TOKEN": "synthetic-must-not-be-inherited",
    }, clear=True), patch.dict(sys.modules), ExitStack() as imported_attributes:
        for name in ("metrics.settings.defaults", "metrics.settings.defaults_metrics",
                     "metrics.settings.development"):
            package = sys.modules["metrics.settings"]
            attribute = name.rsplit(".", 1)[1]
            imported_attributes.enter_context(patch.object(
                package, attribute, getattr(package, attribute, None), create=True))
            sys.modules.pop(name, None)
        values = runpy.run_path(str(Path(__file__).with_name("process_settings.py")))
        try:
            assert values["DATABASES"]["default"]["NAME"] == str(database)
            assert Path(values["METRICS_STATE_DIR"]).is_relative_to(tmp_path)
            assert values["METRICS_JIRA_API_TOKEN"] == "synthetic-only-token"
            for operation in (
                lambda: socket.socket.connect(None, ("127.0.0.1", 9)),
                lambda: socket.socket.connect_ex(None, ("127.0.0.1", 9)),
                lambda: socket.create_connection(("example.invalid", 443)),
                lambda: socket.getaddrinfo("example.invalid", 443),
            ):
                with pytest.raises(AssertionError, match="Networking is forbidden"):
                    operation()
        finally:
            values["_temporary_data"].cleanup()


def test_cli_fixture_uses_isolated_explicit_entry_without_a_console(monkeypatch):
    root = Path(__file__).resolve().parents[2]
    calls = []

    def run(argv, **kwargs):
        assert argv[:4] == [sys.executable, "-I", "-B", str(root / "manage.py")]
        assert kwargs["cwd"] == root and kwargs["timeout"] == 40
        assert kwargs["stdin"] == subprocess.DEVNULL
        assert kwargs["creationflags"] == (subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
        environment = kwargs["env"]
        assert Path(environment["PM_TEST_DATABASE"]).is_absolute()
        assert environment["DJANGO_SETTINGS_MODULE"] == "project_management.tests.process_settings"
        command = argv[4:]
        calls.append(command)
        if command == ["project_catalog", "show", "synthetic-project"]:
            return subprocess.CompletedProcess(argv, 0, '{"result":{"project":{"key":"standalone"}}}', "")
        if "../unsafe" in command:
            return subprocess.CompletedProcess(argv, 1, "", '{"code": "INVALID_PROJECT"}')
        return subprocess.CompletedProcess(argv, 0, '{"result":{"id":"synthetic-project"}}', "")

    monkeypatch.setattr(subprocess, "run", run)
    TestProjectCliProcess().test_shouldPersistBetweenSeparateLocalCliProcesses()
    assert len(calls) == 4
