"""Independent protected owner/finite command records, never source DB authority."""
from contextlib import contextmanager
import json

import portalocker
import pywintypes

from project_management.app.domain.protection import ProtectionError
from project_management.storage.protection_native import NativeHandle, NativeTree, current_sid
from project_management.storage.protection_wire import raw


class ControlStore:
    def __init__(self, root, owner_subject):
        self.root, self.owner_subject = root, owner_subject

    @contextmanager
    def acquire(self, *, create=False):
        if not self.root.exists() and not create:
            raise ProtectionError('PROTECTION_OWNER_UNAVAILABLE')
        try:
            with NativeTree(self.root, create=create, protected=True) as tree:
                owner_path = tree.root / 'owner.json'
                if not owner_path.exists():
                    if not create or not tree.empty():
                        raise ProtectionError('PROTECTION_OWNER_UNAVAILABLE')
                    tree.write('owner.json', raw(self._owner(tree)))
                held = HeldControl(tree)
                if {path.name for path in tree.root.iterdir()} - {'owner.json', 'control.lock', 'targets', 'commands'}:
                    raise ProtectionError('PROTECTION_OWNER_UNAVAILABLE')
                record = held.read('owner.json')
                if (type(record) is not dict or type(record.get('schema_version')) is not int
                        or record != self._owner(tree)):
                    raise ProtectionError('PROTECTION_OWNER_UNAVAILABLE')
                if not (tree.root / 'control.lock').exists():
                    if not create:
                        raise ProtectionError('PROTECTION_OWNER_UNAVAILABLE')
                    tree.write('control.lock', b'')
                with NativeHandle(tree.root / 'control.lock', metadata=True):
                    with portalocker.Lock(tree.root / 'control.lock', mode='a+b', timeout=0,
                                          flags=portalocker.LOCK_EX | portalocker.LOCK_NB):
                        tree.owner.check_security()
                        yield held
                        tree.owner.check_security()
        except portalocker.exceptions.LockException:
            raise ProtectionError('PROTECTION_BUSY') from None
        except (OSError, pywintypes.error):
            raise ProtectionError('PROTECTION_OWNER_UNAVAILABLE') from None

    def _owner(self, tree):
        return dict(schema_version=1, kind='metrics.project-protection.owner',
                    os_owner_sid=str(current_sid()), control_root=str(tree.root),
                    control_root_identity=tree.owner.identity)


class HeldControl:
    def __init__(self, tree):
        self.tree = tree

    def read(self, path, *, limit=1024 * 1024):
        with self.tree.open_read(path) as handle:
            handle.check_security()
            try:
                return json.loads(handle.read(limit))
            except (ValueError, UnicodeError):
                raise ProtectionError('PROTECTION_RECORD_INVALID') from None

    def exists(self, path):
        try:
            return self.tree.child(path).exists()
        except pywintypes.error as error:
            if error.winerror in (2, 3):
                return False
            raise ProtectionError('PROTECTION_OWNER_UNAVAILABLE') from None

    def write(self, path, value):
        try:
            self.tree.write(path, raw(value))
        except (OSError, pywintypes.error):
            raise ProtectionError('PROTECTION_IO_UNKNOWN') from None
