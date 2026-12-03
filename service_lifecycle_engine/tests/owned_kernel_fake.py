"""Raw Win32 boundary double. Never binds kernel32 or starts a process."""
import ctypes


class Kernel:
    def __init__(self, native):
        self.native = native
        self.events = []
        self.failure = None
        self.closed = []
        self.next_handle = 300
        self.wait_status = 0
        self.exit_code = 0
        self.attributes = {}
        self.environment = None
        self.flags = None
        self.startup = None

    def fail(self, name):
        if self.failure == name:
            ctypes.set_last_error(5)
            return True
        return False

    def CreateJobObjectW(self, security, name):
        assert security is None and name is None
        self.events.append("job")
        return 0 if self.fail("job") else 100

    def SetInformationJobObject(self, handle, kind, buffer, length):
        assert handle == 100 and kind == 9
        limits = ctypes.cast(buffer, ctypes.POINTER(self.native.JOB_LIMITS)).contents
        assert limits.BasicLimitInformation.LimitFlags == 0x2000
        return not self.fail("limits")

    def SetHandleInformation(self, handle, mask, flags):
        assert mask == 1 and flags == 0
        self.events.append(("noninherit", handle))
        return not self.fail("noninherit")

    def CloseHandle(self, handle):
        self.closed.append(handle)
        return not self.fail("close")

    def GetCurrentProcess(self):
        return -1

    def GetStdHandle(self, which):
        return {-10: 10, -11: 11, -12: 12}[which]

    def DuplicateHandle(self, source_process, source, target_process, output,
                        access, inherit, options):
        assert source_process == target_process == -1 and inherit and options == 2
        if self.fail("duplicate"):
            return False
        self.next_handle += 1
        ctypes.cast(output, ctypes.POINTER(ctypes.c_void_p))[0] = self.next_handle
        return True

    def CreateFileW(self, path, access, sharing, security, disposition, flags, template):
        attributes = ctypes.cast(
            security, ctypes.POINTER(self.native.SECURITY_ATTRIBUTES)).contents
        assert attributes.bInheritHandle == 1
        self.events.append(("file", path, access, disposition))
        if self.fail("file"):
            return ctypes.c_void_p(-1).value
        self.next_handle += 1
        return self.next_handle

    def InitializeProcThreadAttributeList(self, buffer, count, flags, size):
        assert count == 2 and flags == 0
        if buffer is None:
            ctypes.cast(size, ctypes.POINTER(ctypes.c_size_t))[0] = 128
            ctypes.set_last_error(122)
            return False
        return not self.fail("initialize")

    def UpdateProcThreadAttribute(self, buffer, flags, attribute, value, size, old, returned):
        members = tuple(ctypes.cast(value, ctypes.POINTER(ctypes.c_void_p))[
            i] for i in range(size // ctypes.sizeof(ctypes.c_void_p)))
        self.attributes[attribute] = members
        return not self.fail("attributes")

    def DeleteProcThreadAttributeList(self, buffer):
        self.events.append("delete-attributes")

    def CreateProcessW(self, application, command, process_security, thread_security,
                       inherit, flags, environment, cwd, startup, information):
        assert application is None and process_security is None and thread_security is None
        assert inherit and cwd == "C:\\owned"
        self.events.append("create")
        self.flags = flags
        self.startup = ctypes.cast(
            startup, ctypes.POINTER(self.native.STARTUPINFOEX)).contents
        # Retain actual strings before ctypes temporary storage goes away.
        chars = ctypes.cast(environment, ctypes.POINTER(ctypes.c_wchar))
        text = ""
        for index in range(1000):
            text += chars[index]
            if text.endswith("\0\0"):
                break
        self.environment = text
        if self.fail("create"):
            return False
        info = ctypes.cast(
            information, ctypes.POINTER(self.native.PROCESS_INFORMATION)).contents
        info.hProcess, info.hThread = 200, 201
        info.dwProcessId, info.dwThreadId = 987, 988
        return True

    def WaitForSingleObject(self, handle, milliseconds):
        assert handle == 200
        self.events.append(("wait", milliseconds))
        if self.fail("wait"):
            return 0xFFFFFFFF
        return self.wait_status

    def GetExitCodeProcess(self, handle, code):
        assert handle == 200
        ctypes.cast(code, ctypes.POINTER(ctypes.c_uint32))[0] = self.exit_code
        return not self.fail("exit")

    def TerminateJobObject(self, handle, code):
        assert handle == 100
        self.events.append(("terminate", handle))
        return not self.fail("terminate")
