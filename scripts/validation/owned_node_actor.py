"""Closed-node actor; multiprocessing spawn replay must not reenter qualification."""

if __name__ == "__main__":
    import sys

    if (sys.version_info[:3] != (3, 13, 10) or not sys.flags.isolated
            or sys.flags.optimize or sys.dont_write_bytecode is not True):
        raise ValueError("Actor requires the pinned isolated no-bytecode interpreter")

    import hashlib
    import json
    from pathlib import Path
    import runpy

    packet_path = Path(sys.argv[1])
    packet_bytes = packet_path.read_bytes()
    if hashlib.sha256(packet_bytes).hexdigest() != sys.argv[3]:
        raise ValueError("Actor packet differs from the authenticated controller input")
    packet = json.loads(packet_bytes)
    guard_path = packet_path.parent / "input_guard.py"
    if hashlib.sha256(guard_path.read_bytes()).hexdigest() != sys.argv[4]:
        raise ValueError("Actor guard differs from the authenticated controller input")
    guard = runpy.run_path(str(guard_path))
    guard["require_qualification_interpreter"](Path(packet["actor_python"]))
    guard["verify_source_tree"](Path(packet["source_root"]), packet["bindings"])
    output = Path(sys.argv[2])
    runner = runpy.run_path(str(Path(packet["source_root"]) / "scripts/validation/run_report_authoring_tests.py"))
    runner["run_tests"].__globals__["ROOT"] = output
    original_main = runner["pytest"].main

    class ClosedCollection:
        def __init__(self, events):
            self.events = events

        def pytest_runtest_logreport(self, report):
            self.events.write(json.dumps({
                "nodeid": report.nodeid, "phase": report.when, "outcome": report.outcome,
                "duration_seconds": report.duration, "report_type": type(report).__name__,
                "acceptance_credit": False,
            }, allow_nan=False) + "\n")
            self.events.flush()

        def pytest_collection_finish(self, session):
            nodes = [item.nodeid for item in session.items]
            expected = packet["nodes"]
            exact = (len(nodes) == len(set(nodes)) == len(expected)
                     and set(nodes) == set(expected))
            with (output / "collected-nodes.json").open("x", encoding="utf-8") as stream:
                json.dump({"nodes": nodes, "exact": exact, "acceptance_tests_passed": 0}, stream, indent=2)
            if not exact:
                raise runner["pytest"].UsageError("Execution-source collection differs from the frozen node set")

    def run_selected(arguments):
        with (output / "test-events.jsonl").open("x", encoding="utf-8") as events:
            return original_main(arguments, plugins=[ClosedCollection(events)])

    runner["pytest"].main = run_selected
    attempts = []
    code = runner["run_tests"]([
        *packet["nodes"], "-s", "-x", "-q", "-p", "no:cacheprovider",
        "-o", "asyncio_default_fixture_loop_scope=function",
        "-o", "faulthandler_timeout=0", "-o", "xfail_strict=true",
        "--basetemp", str(output / "pytest"), "--junitxml", str(output / "junit.xml"),
    ], allow_loopback=packet["allow_loopback"], network_attempts=attempts)
    guard["verify_source_tree"](Path(packet["source_root"]), packet["bindings"])
    print(json.dumps({"test_exit": code, "network_attempts": len(attempts)}))
    raise SystemExit(code or int(bool(attempts)))
