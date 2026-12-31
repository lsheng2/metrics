"""Installed dev12 receives the dual-authorized retained input and derived claims."""
from dataclasses import replace
from importlib.metadata import version
import threading
import time

import pytest

from project_management.tests.supplemental_ai_proposal_support import capture_example, source  # noqa: F401
from project_management.tests.summary_fragment_support import reopen
from project_management.tests.test_summary_fragment_authority_proposal import (
    FRAGMENT_PROFILE, MERGE_PROFILE, QUOTE, TEXT, actor_arguments, setup, use_for,
)


@pytest.mark.django_db(transaction=True)
def test_installed_dev12_dual_consent_acceptance_reopens_for_review_and_report(source):
    from ai_base_runtime import start_blocking
    from ai_base_runtime.spi import HostConfig, LifecycleLimits, PROVIDER_OPENAI_COMPATIBLE
    from ai_base_runtime.testkit import InMemoryHost, scripted_model_endpoint
    from ai_host.package import METRICS_APP
    from ai_host.settings import RUNTIME_START_SECONDS, build_runtime_settings
    from ai_host.task_runs import RuntimeTaskRunPort
    from ai_host.tests.test_summary_runtime_join import ADMISSION, completion
    from ai_host.tests.test_summary_fragment_runtime_join_proposal import RecordingNativePort
    from project_management.app.api.ai_profiles import load_fragment_recipe, load_task_profile
    from project_management.app.api.reports import ReportSelection
    from project_management.services.report_sources import ReportSourceReader
    from project_management.services.summary_analysis import SummaryAnalysisService

    assert version('ai-base-runtime') == '0.1.1.dev12'
    example = capture_example(source)
    fragment = use_for(example, load_task_profile(FRAGMENT_PROFILE))
    merge = use_for(example, load_task_profile(MERGE_PROFILE))
    case, archive, service, scripted, attempt = setup(example, load_fragment_recipe(), fragment, merge)
    outputs, merged = scripted.planned_outputs()
    threads = {thread.ident for thread in threading.enumerate()}
    root = archive.config.root
    state_dir = root.parent / 'synthetic-i2-native-state'
    state_dir.mkdir()
    with scripted_model_endpoint([completion(row) for row in outputs + [merged]]) as endpoint:
        config = HostConfig(
            state_dir=state_dir, allowed_hosts=('127.0.0.1',),
            lifecycle=LifecycleLimits(stop_timeout_seconds=1.0),
            model=replace(endpoint.model, provider=PROVIDER_OPENAI_COMPATIBLE),
        )
        with start_blocking(build_runtime_settings(), InMemoryHost(config), [METRICS_APP],
                            start_timeout=RUNTIME_START_SECONDS) as handle:
            port = RecordingNativePort(
                RuntimeTaskRunPort(handle.blocking.task_runs,
                                  admission_metadata=replace(ADMISSION, runtime_version='0.1.1.dev12')),
                root, attempt,
            )
            service = SummaryAnalysisService(archive, service.contract, port, supplemental_inputs=example.authority)
            limit = time.monotonic() + 60
            while True:
                step = service.advance(*actor_arguments(example), attempt.attempt_id, principal=case.principal())
                if step.state == 'accepted':
                    break
                assert step.state in {'queued', 'running'}, (step.state, step.error_code)
                assert time.monotonic() < limit
            accepted = step.accepted
            assert accepted.revision == 1 and accepted.candidate['what'] == TEXT
            assert len(endpoint.requests) == len(port.starts) == len(attempt.plan.fragments) + 1
            assert any(QUOTE in request.input_json for request in port.starts if request.profile_id == FRAGMENT_PROFILE)
            assert TEXT in port.starts[-1].input_json and port.starts[-1].profile_id == MERGE_PROFILE
            assert accepted.merge_result == port.results[attempt.plan.merge_key]
            assert all(row.result.usage.total_tokens == 138 for row in accepted.child_receipts)
        assert handle.stop_result.completed and handle.stop_result.persistent_state_flushed
        assert handle.stop_result.unclosed_resources == ()
    assert [thread.name for thread in threading.enumerate() if thread.ident not in threads] == []
    reopened = reopen(archive)
    SummaryAnalysisService(reopened, service.contract, port, supplemental_inputs=example.authority)
    args = actor_arguments(example)
    assert reopened.read_analysis_review(*args, accepted.summary_id).candidate == accepted.candidate
    material = ReportSourceReader(reopened, service.contract).read(*args, ReportSelection(example.receipt.capture_id))
    assert material.rows[0].summary_ref.summary_id == accepted.summary_id
    assert material.rows[0].what == TEXT
