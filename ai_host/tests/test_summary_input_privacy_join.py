from collections.abc import Mapping
from dataclasses import replace
from datetime import UTC, datetime, timedelta
import json
import os
import threading
import time
import unittest
from unittest.mock import patch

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
from project_management.services.summary_analysis import SummaryAnalysisService
from project_management.tests.summary_fixtures import SummaryScenario


class TestSummaryInputPrivacyJoin(SummaryScenario, unittest.TestCase):
    def test_model_input_preserves_long_evidence_without_host_secrets_or_private_paths(self):
        tracker_secret = 'SYNTHETIC_TRACKER_SECRET_NOT_MODEL_INPUT'
        model_secret = 'SYNTHETIC_MODEL_SECRET_TRANSPORT_ONLY'
        private_path_marker = 'SYNTHETIC_PRIVATE_RUNTIME_PATH_NOT_MODEL_INPUT'
        original = 'LONG_ORIGINAL_START_' + 'x' * 13000 + '_原文_END'
        threads = {thread.ident for thread in threading.enumerate()}
        with override_settings(METRICS_JIRA_API_TOKEN=tracker_secret), \
                patch.dict(os.environ, {'METRICS_JIRA_API_TOKEN': tracker_secret}):
            with self.archive_service() as (root, archive):
                _, snapshot = self.summary_source()
                comments = dict(snapshot.comments_by_id)
                comments['202'] = {**comments['202'], 'body': original}
                source_key = self.capture_source(archive, replace(snapshot, comments_by_id=comments))
                service = SummaryAnalysisService(archive, self.contract, None)
                prepared = service.prepare(
                    self.actor, self.project.id, self.stage.id, source_key,
                    principal=self.principal(), deadline_at=datetime.now(UTC) + timedelta(minutes=5),
                )
                state_dir = root.parent / private_path_marker
                state_dir.mkdir()
                with scripted_model_endpoint([completion(self.output(prepared.attempt.prepared))]) as endpoint:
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
                        self.assertEqual(1, len(endpoint.requests))
                        wire = endpoint.requests[0]
                        pending, transmitted_strings = [wire], []
                        while pending:
                            value = pending.pop()
                            if isinstance(value, str):
                                transmitted_strings.append(value)
                            elif isinstance(value, Mapping):
                                pending.extend(value.keys())
                                pending.extend(value.values())
                            elif isinstance(value, (tuple, list)):
                                pending.extend(value)
                            else:
                                self.assertIsInstance(value, (type(None), bool, int, float))
                        prepared_input = prepared.attempt.prepared.input_content
                        expected = json.loads(prepared_input)
                        retained_comments = {row['ref_id']: row['value'] for row in expected['evidence']
                                             if row['kind'] == 'comment'}
                        self.assertEqual(original, retained_comments['comment:202']['body'])
                        self.assertEqual('Bob (qa-b), please rerun validation on build r8.',
                                         retained_comments['comment:203']['body'])
                        decoder, delivered = json.JSONDecoder(), False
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
                                delivered = delivered or value == expected
                        self.assertTrue(delivered, 'The exact prepared input must reach the model.')
                        assert_output_schema_delivered(wire, self.contract.profile.output_schema)
                        for canary in (tracker_secret, model_secret, private_path_marker):
                            with self.subTest(canary=canary):
                                self.assertNotIn(canary, prepared_input)
                                self.assertTrue(all(canary not in text for text in transmitted_strings))
                        stored = archive.read_analysis_attempt(
                            self.actor, self.project.id, self.stage.id, prepared.attempt.attempt_id,
                        )
                        self.assertEqual(prepared.attempt.request, stored.request)
                    self.assertTrue(handle.stop_result.completed)
                    self.assertTrue(handle.stop_result.persistent_state_flushed)
                    self.assertEqual((), handle.stop_result.unclosed_resources)
                self.assertEqual([], [thread.name for thread in threading.enumerate()
                                      if thread.ident not in threads])
