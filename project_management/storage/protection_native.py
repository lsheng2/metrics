"""Retained Windows file/directory capabilities for project protection only."""
from contextlib import ExitStack, contextmanager
import os
from pathlib import Path

from project_management.app.domain.protection import ProtectionError
from project_management.storage.paths import safe_relative_path
from project_management.app.domain.captures import ArchiveError


def fail(code='PROTECTION_UNSAFE_PATH'):
    raise ProtectionError(code)


def windows():
    if os.name != 'nt':
        fail('PROTECTION_PLATFORM_UNSUPPORTED')
    import win32file
    import win32security
    return win32file, win32security


def current_sid():
    import win32api
    import win32con
    _, security = windows()
    token = security.OpenProcessToken(win32api.GetCurrentProcess(), win32con.TOKEN_QUERY)
    try:
        return security.GetTokenInformation(token, security.TokenUser)[0]
    finally:
        token.Close()


def protected_attributes():
    import pywintypes
    _, security = windows()
    sid = current_sid()
    acl = security.ACL()
    for allowed in (sid, security.CreateWellKnownSid(security.WinLocalSystemSid),
                    security.CreateWellKnownSid(security.WinBuiltinAdministratorsSid)):
        acl.AddAccessAllowedAce(security.ACL_REVISION, 0x1F01FF, allowed)
    descriptor = security.SECURITY_DESCRIPTOR()
    descriptor.SetSecurityDescriptorOwner(sid, False)
    descriptor.SetSecurityDescriptorDacl(True, acl, False)
    descriptor.SetSecurityDescriptorControl(security.SE_DACL_PROTECTED, security.SE_DACL_PROTECTED)
    attributes = pywintypes.SECURITY_ATTRIBUTES()
    attributes.SECURITY_DESCRIPTOR = descriptor
    return attributes


def canonical(path):
    path = Path(path)
    if (not path.is_absolute() or path.drive.startswith('\\\\')
            or '..' in path.parts or str(path).startswith('\\\\?\\')):
        fail()
    for part in path.parts[1:]:
        try:
            safe_relative_path(part)
        except ArchiveError:
            fail()
    return path


class NativeHandle:
    def __init__(self, path, *, directory=False, create=False, writable=False, metadata=False):
        self.path, self.handle = canonical(path), None
        self.api, self.security = windows()
        access = 0x20080 if directory or metadata else 0x80020080
        if writable:
            access |= 0x40000000
        self.handle = self.api.CreateFile(
            str(self.path), access, 3 if metadata else 1, protected_attributes() if create else None,
            1 if create else 3, 0x02200000 if directory else 0x00200080, None,
        )
        try:
            self._validate(directory)
        except BaseException:
            self.close()
            raise

    def _validate(self, directory):
        info = self.api.GetFileInformationByHandle(self.handle)
        if bool(info[0] & 0x10) != directory or info[0] & 0x400:
            fail()
        if not directory and info[7] != 1:
            fail()
        actual = self.api.GetFinalPathNameByHandle(self.handle, 0)
        if actual.startswith('\\\\?\\'):
            actual = actual[4:]
        if actual.casefold() != str(self.path).casefold():
            fail()
        self.identity = f'{info[4]:08x}:{info[8]:08x}{info[9]:08x}'
        self.size = (info[5] << 32) | info[6]

    @classmethod
    def created_directory(cls, path, parent):
        from project_management.storage.protection_directory import create_directory
        result = cls.__new__(cls)
        result.path, result.api = canonical(path), windows()[0]
        result.security = windows()[1]
        result.handle = create_directory(parent.handle, path.name, protected_attributes().SECURITY_DESCRIPTOR)
        try:
            result._validate(True)
            result.check_security()
            return result
        except BaseException:
            result.close()
            raise

    def check_security(self):
        security = self.security
        descriptor = security.GetSecurityInfo(self.handle, security.SE_FILE_OBJECT, 5)
        sid = current_sid()
        if str(descriptor.GetSecurityDescriptorOwner()) != str(sid):
            fail('PROTECTION_OWNER_UNAVAILABLE')
        if not descriptor.GetSecurityDescriptorControl()[0] & security.SE_DACL_PROTECTED:
            fail('PROTECTION_OWNER_UNAVAILABLE')
        acl = descriptor.GetSecurityDescriptorDacl()
        acl = acl[1] if isinstance(acl, tuple) else acl
        if acl is None or acl.GetAceCount() == 0:
            fail('PROTECTION_OWNER_UNAVAILABLE')
        allowed = {str(sid), str(security.CreateWellKnownSid(security.WinLocalSystemSid)),
                   str(security.CreateWellKnownSid(security.WinBuiltinAdministratorsSid))}
        owner_access = False
        for index in range(acl.GetAceCount()):
            ace = acl.GetAce(index)
            if ace[0][0] != security.ACCESS_ALLOWED_ACE_TYPE or ace[0][1] & 0x10 or str(ace[-1]) not in allowed:
                fail('PROTECTION_OWNER_UNAVAILABLE')
            owner_access |= str(ace[-1]) == str(sid) and ace[1] & 0x1F01FF == 0x1F01FF
        if not owner_access:
            fail('PROTECTION_OWNER_UNAVAILABLE')

    def read(self, limit=512 * 1024**2, *, check=None):
        if check is not None:
            check()
        self._validate(False)
        if self.size > limit:
            fail('PROTECTION_LIMIT_EXCEEDED')
        self.api.SetFilePointer(self.handle, 0, 0)
        chunks, remaining = [], self.size
        while remaining:
            if check is not None:
                check()
            _, data = self.api.ReadFile(self.handle, min(remaining, 65536))
            if not data:
                fail('PROTECTION_SOURCE_CHANGED')
            chunks.append(data)
            remaining -= len(data)
        if check is not None:
            check()
        return b''.join(chunks)

    def write(self, raw):
        view = memoryview(raw)
        while view:
            _, written = self.api.WriteFile(self.handle, bytes(view[:65536]))
            if not 0 < written <= len(view):
                fail('PROTECTION_IO_UNKNOWN')
            view = view[written:]
        self.api.FlushFileBuffers(self.handle)

    def close(self):
        if self.handle is not None:
            self.handle.Close()
            self.handle = None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


class NativeTree:
    def __init__(self, root, *, create=False, protected=False):
        self.root = canonical(root)
        self.create, self.protected = create, protected
        self.stack = ExitStack()
        self.directories = {}

    def __enter__(self):
        try:
            for path in (*reversed(self.root.parents), self.root):
                if path == self.root and self.create and not path.exists():
                    self._mkdir(path)
                self._pin(path)
            self.owner = self.directories[self.root]
            if self.protected:
                self.owner.check_security()
            return self
        except BaseException:
            self.stack.close()
            raise

    def _mkdir(self, path):
        created = NativeHandle.created_directory(path, self.directories[path.parent])
        self.directories[path] = self.stack.enter_context(created)

    def _pin(self, path):
        if path not in self.directories:
            self.directories[path] = self.stack.enter_context(NativeHandle(path, directory=True))
        return self.directories[path]

    def child(self, relative, *, make_parents=False):
        parts = safe_relative_path(relative)
        parent = self.root
        for part in parts[:-1]:
            parent /= part
            if make_parents and not parent.exists():
                self._mkdir(parent)
            self._pin(parent)
        return parent / parts[-1]

    def open_read(self, relative):
        return NativeHandle(self.child(relative))

    def metadata(self, relative):
        return NativeHandle(self.child(relative), metadata=True)

    def write(self, relative, raw):
        with NativeHandle(self.child(relative, make_parents=True), create=True, writable=True) as handle:
            handle.write(raw)
            return handle.identity

    def ensure_directory(self, relative):
        self.child(relative + '/.directory-sentinel', make_parents=True)

    def empty(self):
        return not any(self.root.iterdir())

    def __exit__(self, *exc):
        self.stack.close()


@contextmanager
def git_read_address(root):
    """Derive a reader spelling, not new authority; retain both directory handles."""
    import win32api
    with NativeTree(root) as tree:
        original = tree._pin(tree.root / '.git')
        spelling = Path(win32api.GetShortPathName(str(tree.root)))
        api, _ = windows()
        handle = api.CreateFile(str(spelling / '.git'), 0x20080, 1, None, 3, 0x02200000, None)
        try:
            info = api.GetFileInformationByHandle(handle)
            identity = f'{info[4]:08x}:{info[8]:08x}{info[9]:08x}'
            final = api.GetFinalPathNameByHandle(handle, 0)
            if (identity != original.identity or info[0] & 0x400
                    or final.removeprefix('\\\\?\\').casefold() != str(original.path).casefold()):
                fail()
            yield spelling
        finally:
            handle.Close()
