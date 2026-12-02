from dataclasses import replace
import unittest
from unittest.mock import patch

from project_management.storage.git import GitRunner
from project_management.tests.summary_fixtures import SummaryScenario


class TestSummarySourceReads(SummaryScenario, unittest.TestCase):
    def test_shouldReadCompleteSourceChainInOneBoundedBatchPhase(self):
        with self.archive_service() as (_, archive):
            source_key = self.capture_source(archive)
            _, source = self.summary_source()
            self.capture_source(archive, replace(source, facts=dict(source.facts, status='Reopened')))
            repository = archive._read_repository(self.actor, self.project.id, self.stage.id)
            original = GitRunner.run
            commands = []

            def measured(runner, arguments, **kwargs):
                commands.append(tuple(arguments))
                return original(runner, arguments, **kwargs)

            with patch.object(GitRunner, 'run', measured):
                chain, snapshots = archive._analysis_source(repository, source_key)

            self.assertEqual([1, 2], [item.sequence for item in chain])
            self.assertEqual(['Fixed', 'Reopened'], [item.facts['status'] for item in snapshots])
            self.assertEqual(chain[0].capture_id, chain[1].previous_capture_id)
            self.assertEqual([item.identity for item in chain], [item.identity for item in snapshots])
            print(f'summary source phase: {len(commands)} Git calls; {commands}')
            self.assertLessEqual(len(commands), 5, commands)
            self.assertEqual(1, sum(command[0] == 'log' for command in commands))
            self.assertFalse(any(command[0] == 'show' for command in commands), commands)

            with repository.open_read_view() as view:
                head = view.head()
                again = archive._analysis_source(view, source_key)
                self.assertEqual((chain, snapshots), again)
                self.assertEqual(head, view.head())
