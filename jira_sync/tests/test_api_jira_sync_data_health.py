from datetime import datetime, timezone
from unittest.mock import patch

from django.test import TestCase

from bug_metrics.models import BugTrendAuditEvent, JiraScopeConfig
from jira_history.models import JiraIssue
from jira_sync.app.api import jira_sync_api
from jira_sync.models import JiraSyncCursor


class TestJiraSyncHealthApi(TestCase):
    def test_shouldRegisterDeleteCounterWithoutQueriesOrInvalidReplacement(self):
        from django.apps import apps
        from bug_metrics.app.api import delete_impact

        with patch.object(delete_impact, '_scope_counter', None):
            with self.assertNumQueries(0):
                apps.get_app_config('jira_sync').ready()
                apps.get_app_config('jira_sync').ready()
                with self.assertRaises(TypeError):
                    delete_impact.register_scope_delete_counter(None)
            self.assertEqual({'sync_cursors': 0}, delete_impact.scope_delete_counts(0))

    def test_shouldCountScopeDeleteImpactThroughRegisteredOwner(self):
        from bug_metrics.app.api.scope_config import ScopeConfigService

        scope = JiraScopeConfig.objects.create(name='Synthetic delete', jql='project = SYNTH', enabled=False)
        other = JiraScopeConfig.objects.create(name='Synthetic other', jql='project = OTHER', enabled=False)
        JiraSyncCursor.objects.create(scope=scope)
        JiraSyncCursor.objects.create(scope=other)
        JiraIssue.objects.create(scope=scope, issue_key='SYNTH-1', issue_type='Bug')
        JiraIssue.objects.create(scope=other, issue_key='OTHER-1', issue_type='Bug')

        impact = ScopeConfigService().get_scope_delete_impact(scope.id)

        self.assertEqual({
            'scope_id': scope.id, 'scope_name': 'Synthetic delete', 'enabled': False,
            'calculation_runs': 0, 'trend_buckets': 0, 'bucket_issues': 0, 'jira_issues': 1,
            'jira_snapshots': 0, 'jira_transitions': 0, 'sync_cursors': 1,
            'provider_bindings': 0, 'audit_events': 0,
        }, impact.to_dict())
        self.assertEqual(2, JiraSyncCursor.objects.count())

    def test_shouldRefuseScopeDeletionWithoutCompleteOwnerCounts(self):
        from bug_metrics.app.api import delete_impact
        from bug_metrics.app.api.scope_config import ScopeConfigService

        scope = JiraScopeConfig.objects.create(name='Synthetic refusal', jql='project = SYNTH', enabled=False)
        service = ScopeConfigService()
        for name, counter in (
            ('unregistered', None), ('incomplete', lambda _: {}),
            ('negative', lambda _: {'sync_cursors': -1}), ('boolean', lambda _: {'sync_cursors': False}),
        ):
            with self.subTest(counter=name), patch.object(delete_impact, '_scope_counter', counter):
                with self.assertRaises(RuntimeError):
                    service.get_scope_delete_impact(scope.id)
                with self.assertRaises(RuntimeError):
                    service.delete_archived_scope_config(scope.id, 'DELETE Synthetic refusal')
            self.assertTrue(JiraScopeConfig.objects.filter(pk=scope.pk).exists())
            self.assertFalse(BugTrendAuditEvent.objects.filter(scope=scope).exists())

    def test_shouldExposeLatestSyncHealthFromCursorWithoutWrites(self):
        # Given
        scope = JiraScopeConfig.objects.create(
            name='STDEL sync health',
            jql='project = STDEL',
            bug_type_values=['Bug'],
        )
        JiraSyncCursor.objects.create(
            scope=scope,
            status=JiraSyncCursor.STATUS_FAILED,
            last_successful_sync_at=datetime(2026, 8, 19, 1, 2, tzinfo=timezone.utc),
            last_jira_updated_cutoff=datetime(2026, 8, 19, 3, 4, tzinfo=timezone.utc),
            earliest_reliable_bucket_start=datetime(2026, 8, 1, tzinfo=timezone.utc).date(),
            latest_reliable_bucket_end=datetime(2026, 8, 9, tzinfo=timezone.utc).date(),
            changelog_coverage_status='partial',
            materialized_config_version_hash='old-hash',
            last_error='Jira timeout',
        )
        before_counts = self._counts()

        # When
        result = jira_sync_api.list_sync_health()

        # Then
        self.assertEqual(before_counts, self._counts())
        self.assertEqual(1, len(result))
        health = result[0]
        self.assertEqual(scope.id, health.scope_id)
        self.assertEqual('STDEL sync health', health.scope_name)
        self.assertEqual(JiraSyncCursor.STATUS_FAILED, health.status)
        self.assertEqual('2026-08-19T01:02:00+00:00', health.last_successful_sync_at)
        self.assertEqual('2026-08-19T03:04:00+00:00', health.last_jira_updated_cutoff)
        self.assertEqual('2026-08-01', health.earliest_reliable_bucket_start)
        self.assertEqual('2026-08-09', health.latest_reliable_bucket_end)
        self.assertEqual('partial', health.changelog_coverage_status)
        self.assertEqual('old-hash', health.materialized_config_version_hash)
        self.assertEqual(scope.config_version_hash, health.current_config_version_hash)
        self.assertEqual('Jira timeout', health.last_error)

    def _counts(self):
        return {
            'scopes': JiraScopeConfig.objects.count(),
            'cursors': JiraSyncCursor.objects.count(),
        }
