"""Synthetic native-IO records for pure evidence/wiring tests only."""
from copy import deepcopy


def descriptor():
    return {
        "creator": {"path": r"C:\synthetic\creator.exe", "sha256": "1" * 64},
        "actor": {"path": r"C:\synthetic\actor.exe", "sha256": "2" * 64},
        "helper": {"path": r"C:\synthetic\conhost.exe", "sha256": "3" * 64},
    }


def record(scope, *, creation, actor, deadline):
    pins = descriptor()
    before, after = deepcopy(scope), deepcopy(scope)
    after.update(phase="observe", observed_from=before["observed_through"],
                 observed_through=before["observed_through"])
    rows = []
    for pid in before["member_pids"]:
        role = "actor" if pid in {before["self_pid"], actor} else "creator" if pid == creation else None
        image = pins[role] if role else {"path": r"C:\synthetic\unclassified.exe", "sha256": "4" * 64}
        value = {"pid": pid, "creation_filetime": pid * 100,
                 "image_path": image["path"], "image_sha256": image["sha256"]}
        rows.append({"pid": pid, "initial": value, "recheck": value.copy(), "released": True})
    return {
        "schema_version": 1, "qualification_passed": False, "complete": True,
        "errors": [], "deadline": deadline, "started_at": before["observed_through"],
        "finished_at": after["observed_through"], "before": before, "after": after, "members": rows,
    }
