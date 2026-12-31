from dataclasses import replace
from datetime import UTC, datetime, timedelta
import threading
import time
import unittest

from ai_base_runtime import start_blocking
from ai_base_runtime.spi import HostConfig, LifecycleLimits, PROVIDER_OPENAI_COMPATIBLE
from ai_base_runtime.testkit import InMemoryHost, scripted_model_endpoint

from ai_host.package import METRICS_APP
from ai_host.settings import RUNTIME_START_SECONDS, build_runtime_settings
from ai_host.task_runs import RuntimeTaskRunPort
from ai_host.tests.test_summary_runtime_join import ADMISSION, completion
from project_management.services.summary_analysis import SummaryAnalysisService
from project_management.tests.summary_fixtures import SummaryScenario


class TestSummaryUsageJoin(SummaryScenario, unittest.TestCase):
    def test_provider_reported_usage_survives_acceptance_and_original_attempt_reopen(self):
        threads = {thread.ident for thread in threading.enumerate()}
        with self.archive_service() as (root, archive):
            source_key = self.capture_source(archive)
            service = SummaryAnalysisService(archive, self.contract, None)
            prepared = service.prepare(
                self.actor, self.project.id, self.stage.id, source_key,
                principal=self.principal(), deadline_at=datetime.now(UTC) + timedelta(minutes=5),
            )
            response = completion(self.output(prepared.attempt.prepared))
            response['usage'] = {'prompt_tokens': 101, 'completion_tokens': 37, 'total_tokens': 138}
            state_dir = root.parent / 'usage-runtime-state'
            state_dir.mkdir()
            with scripted_model_endpoint([response]) as endpoint:
                config = HostConfig(
                    state_dir=state_dir, allowed_hosts=('127.0.0.1',),
                    lifecycle=LifecycleLimits(stop_timeout_seconds=1.0),
                    model=replace(endpoint.model, provider=PROVIDER_OPENAI_COMPATIBLE),
                )
                with start_blocking(
                    build_runtime_settings(), InMemoryHost(config), [METRICS_APP],
                    start_timeout=RUNTIME_START_SECONDS,
                ) as handle:
                    port = RuntimeTaskRunPort(handle.blocking.task_runs, admission_metadata=ADMISSION)
                    service = SummaryAnalysisService(archive, self.contract, port)
                    deadline = time.monotonic() + 60
                    while True:
                        step = service.advance(
                            self.actor, self.project.id, self.stage.id, prepared.attempt.attempt_id,
                            principal=self.principal(),
                        )
                        if step.state not in {'queued', 'running'}:
                            break
                        self.assertLess(time.monotonic(), deadline)
                    self.assertEqual('accepted', step.state)
                    expected = {
                        'input_tokens': 101, 'output_tokens': 37, 'total_tokens': 138,
                        'source': 'provider_reported',
                    }
                    self.assertEqual(expected, step.accepted.run_result['usage'])
                    reopened = type(archive)(archive.project_api, archive.repository_factory, archive.config)
                    recovered = SummaryAnalysisService(reopened, self.contract, port).advance(
                        self.actor, self.project.id, self.stage.id, prepared.attempt.attempt_id,
                        principal=self.principal(),
                    )
                    self.assertEqual('accepted', recovered.state)
                    self.assertEqual(step.accepted.summary_id, recovered.accepted.summary_id)
                    self.assertEqual(expected, recovered.accepted.run_result['usage'])
                    stored = reopened.read_analysis_attempt(
                        self.actor, self.project.id, self.stage.id, prepared.attempt.attempt_id,
                    )
                    self.assertEqual(prepared.attempt.request, stored.request)
                    self.assertEqual(1, len(endpoint.requests))
                self.assertTrue(handle.stop_result.completed)
                self.assertTrue(handle.stop_result.persistent_state_flushed)
                self.assertEqual((), handle.stop_result.unclosed_resources)
            self.assertEqual([], [thread.name for thread in threading.enumerate()
                                  if thread.ident not in threads])


if __name__ == '__main__':
    unittest.main()
