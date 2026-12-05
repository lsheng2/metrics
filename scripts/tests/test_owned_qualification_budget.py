"""Approved cumulative policy cannot reset spend or shorten a declared job."""
import json

import pytest

from scripts.tests.test_owned_qualification_packet import wired


@pytest.mark.parametrize("prior", [4000.0, 8000.0])
def test_supplement_preserves_prior_spend_and_original_native_ceiling(monkeypatch, tmp_path, prior):
    subject, manifest, output, calls, _, data = wired(monkeypatch, tmp_path)
    data["prior_seconds"] = prior
    manifest.write_text(json.dumps(data))
    result = subject.run_next(manifest, output)
    assert result["consumed_seconds"] == prior + 2.0
    assert len(calls) == 1 and calls[0][1] == 120.0
    assert result["cumulative_seconds"] == 9000


@pytest.mark.parametrize("limit", [3600, 7200, 9000])
@pytest.mark.parametrize("index,seconds", [(0, 20), (6, 600), (7, 2700)])
def test_partial_remaining_budget_never_clips_a_declared_job(
        monkeypatch, tmp_path, limit, index, seconds):
    subject, manifest, output, calls, _, data = wired(monkeypatch, tmp_path)
    monkeypatch.setattr(subject, "CUMULATIVE_SECONDS", limit, raising=False)
    data["prior_seconds"] = limit - seconds - 4.0
    manifest.write_text(json.dumps(data))
    output.mkdir()
    subject.save(output / "state.json", {
        "manifest_sha256": subject.digest(manifest),
        "consumed_seconds": data["prior_seconds"],
        "next_index": index, "failed": False, "inflight": None,
    })

    def forbidden_dispatch(spec, *, artifacts, deadline):
        calls.append((spec, deadline))
        raise AssertionError("Declared job was dispatched with only a partial budget")

    monkeypatch.setattr(subject, "run_owned_job", forbidden_dispatch)
    with pytest.raises(TimeoutError):
        subject.run_next(manifest, output)
    assert calls == []
    assert not (output / data["jobs"][index]["id"]).exists()
    assert json.loads((output / "state.json").read_text())["next_index"] == index


@pytest.mark.parametrize("prior", [-1, True, 9000, 9001, float("inf"), float("nan")])
def test_unapproved_or_invalid_prior_is_refused_before_creation(monkeypatch, tmp_path, prior):
    subject, manifest, output, calls, _, data = wired(monkeypatch, tmp_path)
    data["prior_seconds"] = prior
    manifest.write_text(json.dumps(data))
    with pytest.raises(ValueError):
        subject.run_next(manifest, output)
    assert calls == []


def test_exceeding_granted_cumulative_limit_is_sticky_even_with_green_junit(monkeypatch, tmp_path):
    subject, manifest, output, calls, state, _ = wired(monkeypatch, tmp_path)
    original = subject.run_owned_job

    def delayed(*args, **kwargs):
        result = original(*args, **kwargs)
        state["now"] = 9300.0
        return result

    monkeypatch.setattr(subject, "run_owned_job", delayed)
    with pytest.raises(TimeoutError):
        subject.run_next(manifest, output)
    recorded = json.loads((output / "state.json").read_text())
    assert recorded["failed"] is True and recorded["next_index"] == 0
    with pytest.raises(RuntimeError):
        subject.run_next(manifest, output)
    assert len(calls) == 1
