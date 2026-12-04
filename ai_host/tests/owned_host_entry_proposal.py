"""Audited test-only direct entry for N5/N6. Never run during proposal checks.

No profile is generated here. The fixed deployment artifacts must admit these
exact bytes in a qualification copy; production MUST exclude this entry.
"""
import sys
from pathlib import Path


ENTRY = Path(__file__).resolve()
ROOT = ENTRY.parents[2]


def publish(directory, name, value):
    import json
    temporary = directory / (name + ".tmp")
    temporary.write_text(json.dumps(value), encoding="utf-8")
    temporary.replace(directory / name)


def read(directory, name, deadline):
    import json
    import time
    path = directory / name
    while not path.exists():
        if time.monotonic() >= deadline:
            raise TimeoutError(name)
        time.sleep(0.01)
    return json.loads(path.read_text(encoding="utf-8"))


def respond(directory, name, deadline):
    import os
    import time
    seen = None
    while time.monotonic() < deadline:
        path = directory / (name + "-challenge")
        if path.exists():
            nonce = path.read_text(encoding="utf-8")
            if nonce != seen:
                publish(directory, name + "-ack", {"pid": os.getpid(), "nonce": nonce})
                seen = nonce
        time.sleep(0.01)
    raise TimeoutError("qualification payload lifetime")


def spawn_child(directory, deadline, mode):
    import subprocess
    return subprocess.Popen(
        [sys.executable, "-I", str(ENTRY), mode, str(directory), str(deadline)],
        cwd=ROOT, close_fds=True, stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )


def late_child(directory, deadline):
    # The SAME listed entry bytes have already admitted the parent. This new
    # process has not admitted at all, and now actually crosses the app boundary.
    import django.core.handlers.wsgi
    import ai_host.state
    from ai_host import entry_admission
    from service_lifecycle_engine import EntryProofError, HostObservationScope
    from service_lifecycle_engine import _host_entry as verifier
    import os

    profile = verifier._read_entry_profile(ENTRY)
    facts = verifier._read_current_entry_facts(ENTRY)
    assert facts["phase"] == "application"
    assert facts["entry_file"] == facts["original_entry_file"] == str(ENTRY)
    assert facts["entry_sha256"] == profile["entry_files"][str(ENTRY)]
    assert facts["bootstrap_files"] == profile["bootstrap_files"]
    assert facts["bootstrap_complete"] is True
    assert facts["invocation"] == "direct-file"
    assert all(facts[key] is True for key in (
        "isolated", "ignore_environment", "no_user_site", "safe_path",
    ))
    assert facts["customization_modules"] == []
    assert facts["executable_sha256"] == profile["executable_sha256"]
    assert facts["platform"] == profile["platform"]
    assert facts["python_version"] == profile["python_version"]
    assert entry_admission._admitted_entry is None
    attempts = []
    original_enter = verifier._enter_host_observer

    def witnessed_enter(verified):
        # Transparent attempted-native-call spy, not an admission replacement.
        # A wrong implementation still reaches the real native method and fails
        # this oracle; no made-up observer or success receipt is returned.
        attempts.append(True)
        return original_enter(verified)

    verifier._enter_host_observer = witnessed_enter
    try:
        try:
            HostObservationScope.enter(ENTRY)
        except EntryProofError as error:
            library_code = error.code
        else:
            raise AssertionError("late direct-library entry was admitted")
        assert library_code == "entry_not_fresh"
        try:
            entry_admission.admit_current_entry(ENTRY)
        except entry_admission.EntryAdmissionError as error:
            code = error.code
        else:
            raise AssertionError("late child was admitted")
    finally:
        verifier._enter_host_observer = original_enter
    assert code == "entry_not_fresh"
    assert attempts == [] and entry_admission._admitted_entry is None
    publish(directory, "late-refusal", {
        "pid": os.getpid(), "code": code, "phase": facts["phase"],
        "direct_library_code": library_code,
        "entry_listed_and_matching": True, "native_admission_attempts": len(attempts),
        "admitted_entry_absent": entry_admission._admitted_entry is None,
    })
    respond(directory, "child", deadline)


def observer_close(observer, directory, deadline):
    from dataclasses import asdict
    import os
    child = spawn_child(directory, deadline, "child")
    child_pid = read(directory, "child-ready", deadline)["pid"]
    before = observer.snapshot(deadline=deadline - 5, phase="observe")
    publish(directory, "before-close-observation", {
        "pid": os.getpid(), "child_pid": child_pid, "child_creation_pid": child.pid,
        "deadline": deadline, "observation_deadline": deadline - 5,
        "snapshot": asdict(before),
    })
    assert before.role == "host" and before.self_pid == os.getpid()
    from ai_host.tests.host_member_classification import assert_host_members
    assert_host_members(
        observer, before, child_creation_pid=child.pid, child_actor_pid=child_pid,
        deadline=deadline - 5, output=directory / "before-close-members.json",
    )
    publish(directory, "before-close", {
        "pid": os.getpid(), "child_pid": child_pid, "child_creation_pid": child.pid,
        "scope_id": before.scope_id, "coverage_start": before.coverage_start,
    })
    read(directory, "close-observer", deadline - 5)
    observer.close()
    publish(directory, "observer-closed", {"pid": os.getpid()})
    respond(directory, "host", deadline)


_late_directory = None
_late_deadline = None


def late_finalizer():
    import uuid
    import time
    child = spawn_child(_late_directory, _late_deadline, "late-child")
    refusal = read(_late_directory, "late-refusal", _late_deadline - 5)
    assert refusal["code"] == "entry_not_fresh"
    nonce = uuid.uuid4().hex
    (_late_directory / "child-challenge").write_text(nonce, encoding="utf-8")
    while True:
        ack = read(_late_directory, "child-ack", _late_deadline - 5)
        if ack["nonce"] == nonce:
            assert ack["pid"] == refusal["pid"]
            break
        assert time.monotonic() < _late_deadline - 5
        time.sleep(0.01)
    publish(_late_directory, "finalizer-return", {
        "child_pid": refusal["pid"], "child_creation_pid": child.pid, "nonce": nonce,
    })


def finalizer_late_child(observer, directory, deadline):
    import weakref
    from django.conf import settings as django_settings
    django_settings.configure(
        DATABASES={"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}},
        INSTALLED_APPS=[], SECRET_KEY="qualification-no-services",
    )
    from django.core.management.base import OutputWrapper
    from ai_host import settings, serve_exit
    from ai_host._producer_fence import begin_command
    global _late_directory, _late_deadline
    _late_directory, _late_deadline = directory, deadline
    fence = begin_command()
    # Actual test-only startup failure before any producer is attempted.
    # This uses the real zero-producer rollback rule, not sealed=True.
    try:
        raise RuntimeError("qualification_before_producers")
    except RuntimeError:
        fence.startup_failed("qualification_before_producers", rollback_result=None)
    assert fence.snapshot().state == "sealed"
    before = observer.snapshot(deadline=deadline - 5, phase="pre-cleanup")
    assert before.complete and before.state == "complete-empty"
    assert before.role == "host" and before.member_pids == (before.self_pid,)
    publish(directory, "before-finalizer", {
        "scope_id": before.scope_id, "coverage_start": before.coverage_start,
        "self_pid": before.self_pid, "member_pids": before.member_pids,
    })

    class Resource:
        pass

    resource = Resource()
    settings.HOST_EXIT_FINALIZERS = (*settings.HOST_EXIT_FINALIZERS,
                                    ("__main__", "late_finalizer", "required"))
    finalizer = weakref.finalize(resource, late_finalizer)
    # Bind the existing absolute cleanup budget through the host's private
    # registration seam. No watchdog thread, timer extension or public seal.
    from ai_host._producer_fence import bind_exit_deadline
    bind_exit_deadline(lambda: deadline - 5)
    assert finalizer.alive
    # Keep the real capture, callbacks, resource reader, finalizer runner and
    # final verdict. Startup would exit1 without a late cleanup error.
    from ai_host.tests.host_member_classification import final_membership_witness
    with final_membership_witness(observer, directory):
        serve_exit.explicit_exit(1, OutputWrapper(sys.stdout), OutputWrapper(sys.stderr))
    raise AssertionError("explicit_exit returned")


def main():
    if len(sys.argv) != 4 or sys.argv[1] not in {"n5", "n6", "child", "late-child"}:
        raise SystemExit("not a qualification invocation")
    sys.path.insert(0, str(ROOT))
    mode, directory, deadline = sys.argv[1], Path(sys.argv[2]), float(sys.argv[3])
    if mode == "child":
        import os
        publish(directory, "child-ready", {"pid": os.getpid()})
        respond(directory, "child", deadline)
        return
    from ai_host.exit_inventory import install_exit_capture
    install_exit_capture()
    from ai_host.entry_admission import admit_current_entry
    if mode == "late-child":
        late_child(directory, deadline)
        return
    observer = admit_current_entry(ENTRY)
    if mode == "n5":
        observer_close(observer, directory, deadline)
    else:
        finalizer_late_child(observer, directory, deadline)


if __name__ == "__main__":
    main()
