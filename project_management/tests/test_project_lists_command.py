"""CLI admission regressions against the real list service; only OS SPI is scripted."""

from io import StringIO
import ctypes
import json
import os

from django.core.management import call_command, CommandError
import pytest

from project_management.tests.provider_list_capture_proposal_support import (
    CaptureScenario, ReparseStatus, assert_redacted, base_args, command, confirm_args,
    selection_args,
)
from project_management.tests.spreadsheet_fixtures import workbook_bytes


pytestmark = pytest.mark.django_db(transaction=True)


def refuse(s, instance, *argv, code='INVALID_SELECTION'):
    before = s.inventory()
    stdout, stderr = StringIO(), StringIO()
    with pytest.raises(CommandError) as caught:
        call_command(instance, *argv, stdout=stdout, stderr=stderr)
    value = json.loads(str(caught.value))
    assert value['schema_version'] == 1 and value['result'] is None
    assert value['error']['code'] == code
    assert_redacted(str(caught.value) + stdout.getvalue() + stderr.getvalue(), s)
    assert s.inventory() == before
    assert s.credentials == [] and s.transport.requests == []


@pytest.mark.parametrize('flag', [
    '--max-requests', '--max-download-bytes', '--max-response-bytes', '--max-items',
])
@pytest.mark.parametrize('value', ['0', '-1'])
def test_nonpositive_limit_refuses_without_source_io(tmp_path, monkeypatch, flag, value):
    s = CaptureScenario(tmp_path, monkeypatch)
    instance = command(s)
    s.path.unlink()
    refuse(s, instance, 'preview', *base_args(s), *selection_args(), flag, value)


@pytest.mark.parametrize('target', ['parent', 'grandparent'])
def test_reparse_ancestor_refuses_before_open(tmp_path, monkeypatch, target):
    s = CaptureScenario(tmp_path, monkeypatch)
    instance = command(s)
    ancestor = s.path.parent if target == 'parent' else s.path.parent.parent
    original = os.lstat

    def lstat(path, *args, **kwargs):
        result = original(path, *args, **kwargs)
        return ReparseStatus(result) if os.fspath(path) == str(ancestor) else result

    def unexpected_open(*args, **kwargs):
        pytest.fail('Reparse ancestry must be refused before opening source bytes')

    with monkeypatch.context() as metadata:
        metadata.setattr(os, 'lstat', lstat)
        metadata.setattr(os, 'open', unexpected_open)
        refuse(s, instance, 'inspect', *base_args(s))


def test_replacement_between_admission_and_open_cannot_be_confirmed(tmp_path, monkeypatch):
    s = CaptureScenario(tmp_path, monkeypatch)
    instance = command(s)
    preview = s.preview()
    replacement = tmp_path / 'replacement.xlsx'
    replacement.write_bytes(s.path.read_bytes())
    original = os.open

    def open_replaced(path, *args, **kwargs):
        if os.fspath(path) == str(s.path):
            os.replace(replacement, s.path)
        return original(path, *args, **kwargs)

    with monkeypatch.context() as metadata:
        metadata.setattr(os, 'open', open_replaced)
        refuse(s, instance, 'confirm-stage', *confirm_args(s, preview))


def test_source_mutation_during_read_cannot_be_confirmed(tmp_path, monkeypatch):
    s = CaptureScenario(tmp_path, monkeypatch)
    instance = command(s)
    preview = s.preview()
    original = os.read

    def read_changed(fd, count):
        result = original(fd, count)
        # Same bytes/identity still cannot hide a changed observation during the read.
        status = os.stat(s.path)
        os.utime(s.path, ns=(status.st_atime_ns, status.st_mtime_ns + 1_000_000_000))
        return result

    with monkeypatch.context() as metadata:
        metadata.setattr(os, 'read', read_changed)
        refuse(s, instance, 'confirm-stage', *confirm_args(s, preview))


def test_oversized_file_is_refused_before_workbook_parsing(tmp_path, monkeypatch):
    s = CaptureScenario(tmp_path, monkeypatch)
    instance = command(s)
    s.path.write_bytes(b'x' * (512 * 1024 + 1))
    refuse(s, instance, 'inspect', *base_args(s))


def test_confirm_rechecks_actual_bytes_not_supplied_hash(tmp_path, monkeypatch):
    s = CaptureScenario(tmp_path, monkeypatch)
    instance = command(s)
    preview = s.preview()
    s.path.write_bytes(workbook_bytes([['label', 'id'], ['changed', '103']]))
    refuse(s, instance, 'confirm-stage', *confirm_args(s, preview), code='SOURCE_CHANGED')


@pytest.mark.skipif(os.name != 'nt', reason='Windows mapped drive metadata SPI')
def test_mapped_network_volume_refuses_before_file_open(tmp_path, monkeypatch):
    s = CaptureScenario(tmp_path, monkeypatch)
    instance = command(s)
    # Windows drive metadata SPI, without creating or accessing a network mapping.
    monkeypatch.setattr(ctypes.windll.kernel32, 'GetDriveTypeW', lambda root: 4)
    refuse(s, instance, 'inspect', *base_args(s))


def test_ancestor_becoming_reparse_at_open_refuses_before_read(tmp_path, monkeypatch):
    s = CaptureScenario(tmp_path, monkeypatch)
    instance = command(s)
    opened = False
    original_open, original_lstat = os.open, os.lstat

    def open_source(path, *args, **kwargs):
        nonlocal opened
        fd = original_open(path, *args, **kwargs)
        opened = True
        return fd

    def lstat(path, *args, **kwargs):
        status = original_lstat(path, *args, **kwargs)
        if opened and os.fspath(path) == str(s.path.parent):
            return ReparseStatus(status)
        return status

    def unexpected_read(*args, **kwargs):
        pytest.fail('Changed ancestry must be refused before reading source bytes')

    with monkeypatch.context() as metadata:
        metadata.setattr(os, 'open', open_source)
        metadata.setattr(os, 'lstat', lstat)
        metadata.setattr(os, 'read', unexpected_read)
        refuse(s, instance, 'inspect', *base_args(s))
