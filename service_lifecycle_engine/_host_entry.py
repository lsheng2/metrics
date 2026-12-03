"""One-shot verification at the library-owned admission boundary."""
import json
from pathlib import Path
import re
from threading import RLock

from . import _entry_facts, _host_job
from ._owned_values import EntryProofError


_admission_state = "new"
_admission_lock = RLock()


def _policy_directory():
    return Path(__file__).resolve().parent.parent / "ops" / "entry"


def _read_entry_profile(entry_file):
    with (_policy_directory() / "windows-isolated-serve-v1.json").open(
            "r", encoding="utf-8") as stream:
        return json.load(stream, object_pairs_hook=_unique_fields)


def _unique_fields(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate entry profile field")
        result[key] = value
    return result


def _read_current_entry_facts(entry_file):
    return _entry_facts.read_current(entry_file, _policy_directory())


def _enter_host_observer(entry_file):
    return _host_job.enter()


def _digest(value):
    return isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value) is not None


def _profile_valid(profile):
    keys = {"schema_version", "profile_id", "platform", "python_version",
            "executable_sha256", "bootstrap_files", "entry_files"}
    if not isinstance(profile, dict) or set(profile) != keys:
        return False
    if (type(profile["schema_version"]) is not int or profile["schema_version"] != 1
            or profile["profile_id"] != "windows-isolated-serve-v1"
            or profile["platform"] != "win32"
            or not _digest(profile["executable_sha256"])):
        return False
    version = profile["python_version"]
    if (not isinstance(version, list) or len(version) != 3
            or any(type(value) is not int or value < 0 for value in version)):
        return False
    for key in ("bootstrap_files", "entry_files"):
        values = profile[key]
        if (not isinstance(values, dict) or not values
                or any(not isinstance(path, str) or not path or "\0" in path
                       or not _digest(digest) for path, digest in values.items())):
            return False
    return all(Path(path).is_absolute() for path in profile["entry_files"])


def _verify(profile, facts, entry):
    if not isinstance(facts, dict):
        raise EntryProofError("entry_bootstrap_unknown")
    if any(facts.get(flag) is not True for flag in (
            "isolated", "ignore_environment", "no_user_site", "safe_path")):
        raise EntryProofError("entry_not_isolated")
    if (facts.get("bootstrap_complete") is not True
            or facts.get("customization_modules") != []):
        raise EntryProofError("entry_bootstrap_unknown")
    if (facts.get("invocation") != "direct-file"
            or facts.get("original_entry_file") != str(entry)
            or facts.get("entry_file") != str(entry)):
        raise EntryProofError("entry_not_direct")
    if (any(facts.get(key) != profile[key] for key in (
            "platform", "python_version", "executable_sha256", "bootstrap_files"))
            or profile["entry_files"].get(str(entry)) != facts.get("entry_sha256")
            or str(entry) not in profile["entry_files"]):
        raise EntryProofError("entry_profile_mismatch")
    if facts.get("phase") == "application":
        raise EntryProofError("entry_not_fresh")
    if facts.get("phase") != "entry-prelude":
        raise EntryProofError("entry_bootstrap_unknown")


def enter(entry_file):
    global _admission_state
    if not isinstance(entry_file, Path) or not entry_file.is_absolute() or "\0" in str(entry_file):
        raise EntryProofError("entry_not_direct")
    entry_file = entry_file.resolve()
    with _admission_lock:
        if _admission_state != "new":
            raise EntryProofError("entry_not_fresh")
        try:
            profile = _read_entry_profile(entry_file)
        except OSError as cause:
            raise EntryProofError("entry_profile_unavailable") from cause
        except (ValueError, UnicodeError) as cause:
            raise EntryProofError("entry_profile_invalid") from cause
        if not _profile_valid(profile):
            raise EntryProofError("entry_profile_invalid")
        try:
            facts = _read_current_entry_facts(entry_file)
        except EntryProofError:
            raise
        except Exception as cause:
            raise EntryProofError("entry_bootstrap_unknown") from cause
        _verify(profile, facts, entry_file)
        # No retry after any native attempt, including interruptions and failed release.
        _admission_state = "attempted"
        try:
            observer = _enter_host_observer(entry_file)
        except Exception as cause:
            raise EntryProofError("entry_observation_failed") from cause
        _admission_state = "admitted"
        return observer
