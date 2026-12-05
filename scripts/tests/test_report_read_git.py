import hashlib
from types import SimpleNamespace

import pytest

from project_management.app.domain.captures import ArchiveError
from project_management.storage.git import GitResult
from project_management.storage import repository as storage
from scripts.validation.report_read_git import fast_import_records


INITIAL = "a" * 40
IMPORTED = "b" * 40
PRIOR = b"previous capture"


class NativeGitBoundary:
    def __init__(self, untracked=False):
        self.head = self.index = INITIAL
        self.untracked = untracked

    def run(self, arguments, **kwargs):
        command = arguments[0]
        if command == "rev-parse":
            return GitResult(0, self.head.encode() + b"\n")
        if command == "fast-import":
            assert isinstance(kwargs["input_data"], bytes)
            self.head = IMPORTED
            return GitResult(0, b"")
        if command == "ls-tree":
            assert arguments[-1] == INITIAL
            oid = hashlib.sha1(b"blob 16\0" + PRIOR).hexdigest()
            return GitResult(0, f"100644 blob {oid}\tcaptures/prior.json\0".encode())
        if command == "diff-index":
            assert arguments[-2] == INITIAL
            return GitResult(0 if self.index == INITIAL else 1, b"")
        if command == "ls-files":
            return GitResult(0, b"foreign.json\0" if self.untracked else b"")
        if command == "read-tree":
            assert arguments == ["read-tree", IMPORTED]
            self.index = IMPORTED
            return GitResult(0, b"")
        raise AssertionError(f"Unexpected Git operation: {arguments}")


def fixture(tmp_path, monkeypatch, *, untracked=False):
    git = NativeGitBoundary(untracked)
    monkeypatch.setattr(storage, "GitRunner", lambda root, hooks: git)
    repository = storage.CaptureArchiveRepository(
        SimpleNamespace(root=tmp_path),
        SimpleNamespace(id="10000000-0000-4000-8000-000000000001"),
        SimpleNamespace(id="20000000-0000-4000-8000-000000000002"),
        "synthetic-owner",
    )
    (repository.archive / ".git").mkdir(parents=True)
    (repository.archive / "captures").mkdir()
    (repository.archive / "captures/prior.json").write_bytes(PRIOR)

    def unavailable_view():
        raise ArchiveError("ARCHIVE_QUOTA_EXCEEDED")

    monkeypatch.setattr(repository, "open_read_view", unavailable_view)
    records = [
        ("one", {"report_publications/one/data.json": b"first"}, "1" * 64, "1" * 40),
        ("two", {"report_publications/two/data.json": b"second"}, "2" * 64, "2" * 40),
    ]
    return repository, git, records


def test_bulk_fixture_materializes_writer_bytes_without_request_read_budget(tmp_path, monkeypatch):
    repository, git, records = fixture(tmp_path, monkeypatch)

    fast_import_records(repository, records)

    assert (repository.archive / "captures/prior.json").read_bytes() == PRIOR
    assert (repository.archive / "report_publications/one/data.json").read_bytes() == b"first"
    assert (repository.archive / "report_publications/two/data.json").read_bytes() == b"second"
    assert git.index == IMPORTED


@pytest.mark.parametrize("fault", ["changed-parent", "foreign-untracked"])
def test_bulk_fixture_keeps_checkout_conflict_checks(tmp_path, monkeypatch, fault):
    repository, git, records = fixture(tmp_path, monkeypatch, untracked=fault == "foreign-untracked")
    if fault == "changed-parent":
        (repository.archive / "captures/prior.json").write_bytes(b"changed by another writer")
    else:
        (repository.archive / "foreign.json").write_bytes(b"unowned content")

    with pytest.raises(ValueError, match="not materialized"):
        fast_import_records(repository, records)

    assert not (repository.archive / "report_publications").exists()
    assert git.index == INITIAL
    if fault == "foreign-untracked":
        assert (repository.archive / "foreign.json").read_bytes() == b"unowned content"
