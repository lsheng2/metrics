"""Trusted local output using existing physical-path and no-replace primitives."""

from contextlib import contextmanager
import ctypes
from ctypes import wintypes
import os
import stat
from uuid import uuid4

from project_management.app.api import ProjectError
from project_management.app.api.capture_archive import ArchiveError
from project_management.app.api.supplemental_inputs import InputGrantError
from project_management.app.domain.capture_values import content_hash
from project_management.management._attachment_native import NativeLeaf
from project_management.management._list_file import _identity, _path
from project_management.storage.paths import controlled_path


def _unsafe():
    raise InputGrantError('INPUT_ATTACHMENT_OUTPUT_UNSAFE')


@contextmanager
def _pinned_parents(path):
    # Deny write/delete sharing on physical ancestors throughout publication.
    # Unsupported native platforms refuse rather than silently weaken this boundary.
    if os.name != 'nt':
        _unsafe()
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    create = kernel.CreateFileW
    create.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
                       wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    create.restype = wintypes.HANDLE
    close = kernel.CloseHandle
    close.argtypes, close.restype = [wintypes.HANDLE], wintypes.BOOL
    handles = []
    try:
        for parent in (*reversed(path.parent.parents), path.parent):
            before = os.lstat(parent)
            if (not stat.S_ISDIR(before.st_mode) or stat.S_ISLNK(before.st_mode)
                    or getattr(before, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
                _unsafe()
            handle = create(str(parent), 0x80, 1, None, 3, 0x02200000, None)
            if handle == ctypes.c_void_p(-1).value:
                _unsafe()
            handles.append(handle)
            after = os.lstat(parent)
            if (_identity(before) != _identity(after)
                    or getattr(after, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
                _unsafe()
        yield
    finally:
        failures = [handle for handle in reversed(handles) if not close(handle)]
        if failures:
            _unsafe()


def _cleanup(leaf):
    leaf.discard()


def _publish_bytes(output, payload, recheck):
    try:
        try:
            target = _path(output)
        except ProjectError:
            _unsafe()
        with _pinned_parents(target):
            controlled_path(target.parent, target.name)
            if target.exists():
                raise InputGrantError('INPUT_ATTACHMENT_OUTPUT_EXISTS')
            temporary = target.with_name(f'.{target.name}.{uuid4().hex}.tmp')
            leaf = None
            try:
                leaf = NativeLeaf(temporary)
                data = memoryview(payload)
                while data:
                    count = leaf.write(data[:65536])
                    data = data[count:]
                leaf.flush()
                controlled_path(target.parent, target.name)
                recheck()
                try:
                    leaf.publish(target)
                except FileExistsError:
                    raise InputGrantError('INPUT_ATTACHMENT_OUTPUT_EXISTS') from None
                recheck()
                leaf.close()
            except BaseException:
                # Both leaf and ancestors stay held until handle-scoped failure cleanup finishes.
                if leaf is not None:
                    try:
                        _cleanup(leaf)
                    finally:
                        leaf.close()
                raise
    except BaseException as error:
        if isinstance(error, (OSError, ArchiveError, ValueError, TypeError)):
            raise InputGrantError('INPUT_ATTACHMENT_OUTPUT_UNSAFE') from None
        raise


def write_attachment_file(service, actor, project_id, stage_id, capture_id, *,
                          grant_id, expected_revision, output):
    with service._authority_boundary(actor, project_id):
        evidence = service.read_attachment(
            actor, project_id, stage_id, capture_id, grant_id=grant_id, expected_revision=expected_revision,
        )

        def recheck():
            service.require_current_attachment(
                actor, project_id, stage_id, grant_id=grant_id, expected_revision=expected_revision,
                parent_source_key=evidence.parent_source_key, attachment_id=evidence.metadata.attachment_id,
                metadata_sha256=content_hash(evidence.metadata),
            )

        _publish_bytes(output, evidence.payload, recheck)
        return dict(capture_id=capture_id, grant_id=grant_id, grant_revision=evidence.grant_revision,
                    sha256=evidence.raw_page.sha256, size_bytes=evidence.raw_page.size_bytes)
