"""Unfrozen ai_host-only FRAG06/07 draft using installed dev12 and loopback.

Expected-failure collection does not qualify the future native joined body.
Run separately from non-host tests; no newer source-tree AIB interface is used.
"""
from collections.abc import Mapping
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from importlib.metadata import version
import json
import os
import threading
import time
from unittest.mock import patch

import pytest

from project_management.tests.summary_fragment_support import (
    ACTION, FRAGMENT_PROFILE, MERGE_PROFILE, POSITION, VERIFICATION, WHAT,
    arguments, capture_large, expected_outputs, persisted_request, reopen, scenario,
)


def delivered_input(wire, expected):
    decoder = json.JSONDecoder()
    for message in wire['messages']:
        if message['role'] != 'user' or not isinstance(message['content'], str):
            continue
        for index, character in enumerate(message['content']):
            if character != '{':
                continue
            try:
                value, _ = decoder.raw_decode(message['content'], index)
            except ValueError:
                continue
            if value == expected:
                return True
    return False


def all_strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, Mapping):
        for key, item in value.items():
            yield from all_strings(key)
            yield from all_strings(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            yield from all_strings(item)


class RecordingNativePort:
    """Observation-only wrapper; installed runtime supplies every execution fact."""
    def __init__(self, native, root, attempt):
        self.native, self.root, self.attempt = native, root, attempt
        self.starts, self.results = [], {}

    def admission_metadata(self):
        return self.native.admission_metadata()

    def start(self, principal, request, *, timeout=None):
        persisted_request(self.root, self.attempt.attempt_id, request)
        assert request.deadline_at == self.attempt.deadline_at
        assert request.client_run_key not in [row.client_run_key for row in self.starts]
        self.starts.append(request)
        return self.native.start(principal, request, timeout=timeout)

    def lookup(self, principal, request, *, timeout=None):
        return self.native.lookup(principal, request, timeout=timeout)

    def get(self, principal, request, run_id, *, timeout=None):
        return self.native.get(principal, request, run_id, timeout=timeout)

    def result(self, principal, request, run_id, *, timeout=None):
        result = self.native.result(principal, request, run_id, timeout=timeout)
        self.results[request.client_run_key] = result
        return result

    def cancel(self, principal, run_id, *, timeout=None):
        return self.native.cancel(principal, run_id, timeout=timeout)


@pytest.mark.xfail(reason='W5.FRAG-06/07: draft installed-dev12 fragmented journal and privacy join')
def test_installed_dev12_accepts_one_reopenable_projection_and_excludes_host_secrets():
    from ai_base_runtime import start_blocking
    from ai_base_runtime.spi import HostConfig, LifecycleLimits, PROVIDER_OPENAI_COMPATIBLE
    from ai_base_runtime.testkit import InMemoryHost, scripted_model_endpoint
    from django.test import override_settings
    from pydantic import SecretStr
    from ai_host.package import METRICS_APP
    from ai_host.settings import RUNTIME_START_SECONDS, build_runtime_settings
    from ai_host.task_runs import RuntimeTaskRunPort
    from ai_host.tests.output_schema_wire import assert_output_schema_delivered
    from ai_host.tests.test_summary_runtime_join import ADMISSION, completion
    from project_management.app.api.ai_profiles import load_fragment_recipe, load_task_profile
    from project_management.app.domain.summary_fragment_contracts import FragmentBudget
    from project_management.app.domain.report_contracts import ReportSelection
    from project_management.services.report_sources import ReportSourceReader
    from project_management.services.summary_analysis import SummaryAnalysisService

    assert version('ai-base-runtime') == '0.1.1.dev12'
    tracker_secret = 'SYNTHETIC_FRAGMENT_TRACKER_SECRET_NOT_INPUT'
    model_secret = 'SYNTHETIC_FRAGMENT_MODEL_SECRET_TRANSPORT_ONLY'
    path_secret = 'SYNTHETIC_FRAGMENT_PRIVATE_STATE_NOT_INPUT'
    case = scenario()
    threads = {thread.ident for thread in threading.enumerate()}
    with override_settings(METRICS_JIRA_API_TOKEN=tracker_secret), \
            patch.dict(os.environ, {'METRICS_JIRA_API_TOKEN': tracker_secret}):
        with case.archive_service() as (root, archive):
            key = capture_large(case, archive)
            analysis = SummaryAnalysisService(archive, case.contract, None)
            prepared = analysis.prepare(
                *arguments(case), key, principal=case.principal(),
                deadline_at=datetime.now(UTC) + timedelta(seconds=240),
                recipe=load_fragment_recipe(),
                budget=FragmentBudget(max_starts=17, max_total_tokens=None),
            )
            attempt = prepared.attempt
            assert len(attempt.plan.fragments) >= 2
            outputs, merge = expected_outputs(attempt.plan, attempt.prepared.input_content)
            state_dir = root.parent / path_secret
            state_dir.mkdir()
            with scripted_model_endpoint([completion(row) for row in outputs + [merge]]) as endpoint:
                config = HostConfig(
                    state_dir=state_dir, allowed_hosts=('127.0.0.1',),
                    lifecycle=LifecycleLimits(stop_timeout_seconds=1.0),
                    model=replace(endpoint.model, provider=PROVIDER_OPENAI_COMPATIBLE,
                                  api_key=SecretStr(model_secret)),
                )
                with start_blocking(
                    build_runtime_settings(), InMemoryHost(config), [METRICS_APP],
                    start_timeout=RUNTIME_START_SECONDS,
                ) as handle:
                    port = RecordingNativePort(
                        RuntimeTaskRunPort(handle.blocking.task_runs,
                                           admission_metadata=replace(ADMISSION, runtime_version='0.1.1.dev12')),
                        root, attempt,
                    )
                    analysis = SummaryAnalysisService(archive, case.contract, port)
                    limit = time.monotonic() + 60
                    while True:
                        step = analysis.advance(*arguments(case), attempt.attempt_id, principal=case.principal())
                        if step.state == 'accepted':
                            break
                        assert step.state in {'queued', 'running'}, (step.state, step.error_code)
                        assert time.monotonic() < limit
                    accepted = step.accepted
                    assert accepted.revision == 1
                    assert accepted.input_hash == attempt.plan.logical_input_sha256
                    assert accepted.candidate['what'] == WHAT
                    assert accepted.candidate['current_position'] == POSITION
                    assert accepted.candidate['verification'] == VERIFICATION
                    assert accepted.candidate['next_actions'][0]['action'] == ACTION['action']
                    assert accepted.candidate['next_actions'][0]['owner_confirmed'] is False
                    assert json.loads(accepted.merge_result.content_json) == merge
                    assert accepted.merge_result == port.results[attempt.plan.merge_key]
                    assert len(accepted.child_receipts) == len(attempt.plan.fragments)
                    for receipt in accepted.child_receipts:
                        assert receipt.result == port.results[receipt.request.client_run_key]
                        assert receipt.result.usage.total_tokens == 138
                        assert receipt.result.usage.source == 'provider_reported'
                        assert receipt.result.source_input_sha256 == receipt.request.input_sha256
                    assert accepted.merge_result.usage.total_tokens == 138
                    assert accepted.merge_result.usage.source == 'provider_reported'
                    assert len(port.starts) == len(attempt.plan.fragments) + 1
                    assert len(endpoint.requests) == len(port.starts)
                    assert [row.profile_id for row in port.starts] == (
                        [FRAGMENT_PROFILE] * len(attempt.plan.fragments) + [MERGE_PROFILE]
                    )
                    for request, wire in zip(port.starts, endpoint.requests, strict=True):
                        assert delivered_input(wire, json.loads(request.input_json))
                        profile = load_task_profile(request.profile_id, version=request.profile_version,
                                                    definition_sha256=request.profile_definition_sha256)
                        assert_output_schema_delivered(wire, profile.output_schema)
                        for canary in (tracker_secret, model_secret, path_secret):
                            assert canary not in request.input_json
                            assert all(canary not in text for text in all_strings(wire))
                    reopened = reopen(archive)
                    snapshot = ReportSourceReader(reopened, case.contract).read(
                        *arguments(case), ReportSelection(attempt.prepared.target_capture_id, purpose='standup'),
                    )
                    assert len(snapshot.rows) == 1
                    row = snapshot.rows[0]
                    assert row.status == 'Fixed' and row.what == WHAT
                    assert row.summary_ref.summary_id == accepted.summary_id
                    assert row.summary_ref.output_sha256 == accepted.merge_result.output_sha256
                    assert row.summary_ref.projection_sha256 == accepted.projection_sha256
                    review = reopened.read_analysis_review(*arguments(case), accepted.summary_id)
                    assert review.trust_level == 'system_validated'
                    assert review.candidate == accepted.candidate
                    repeat = SummaryAnalysisService(reopened, case.contract, port).advance(
                        *arguments(case), attempt.attempt_id, principal=case.principal(),
                    )
                    assert repeat.state == 'accepted' and repeat.accepted == accepted
                    repository = reopened._read_repository(*arguments(case))
                    assert len(reopened._analysis_accepted_history(repository, key)) == 1
                    assert len(port.starts) == len(attempt.plan.fragments) + 1
                assert handle.stop_result.completed
                assert handle.stop_result.persistent_state_flushed
                assert handle.stop_result.unclosed_resources == ()
            assert [thread.name for thread in threading.enumerate() if thread.ident not in threads] == []
