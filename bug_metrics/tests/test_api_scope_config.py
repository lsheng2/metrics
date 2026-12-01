from datetime import date

from django.core.exceptions import ObjectDoesNotExist
from django.test import TestCase

from bug_metrics.app.api import bug_trend_api
from bug_metrics.app.api.scope_config import SavedScopeConfig
from bug_metrics.models import BugTrendAuditEvent, BugTrendBucket, BugTrendBucketIssue, BugTrendCalculationRun, BugTrendScopeProviderBinding, JiraScopeConfig
from jira_history.models import JiraIssue
from jira_sync.models import JiraSyncCursor


class TestScopeConfigApi(TestCase):
    def test_shouldUsePublicScopeValuesForModesAndExplicitBinding(self):
        from bug_metrics.app.api import scope_config as public
        from bug_metrics.app.api.scope_provider_binding import ScopeProviderBindingResolution

        for mode, expected in (
            (public.SOURCE_MODE_CUSTOM_JQL, 'custom_jql'),
            (public.SOURCE_MODE_QUERY_BUILDER, 'query_builder'),
        ):
            config = public.saved_scope_config_from_dict({
                'source_mode': mode,
                'bucket_granularity': public.GRANULARITY_WEEKLY,
            })
            self.assertEqual(expected, config.source_mode)
            self.assertEqual('weekly', config.bucket_granularity)

        binding = ScopeProviderBindingResolution(
            '7', 'synthetic-profile', 'jira', public.BINDING_STATUS_EXPLICIT, {}, [],
        )
        self.assertEqual('explicit', binding.status)
        self.assertTrue(binding.is_resolved)

    def test_shouldLoadSavedScopeConfigFromJiraScopeConfigAuthority(self):
        # Given
        scope = self._create_scope(name='STDEL load', critical_high_values=['P1-Critical'])

        # When
        config = bug_trend_api.get_scope_config(scope.id)

        # Then
        self.assertEqual(scope.id, config.id)
        self.assertEqual('STDEL load', config.name)
        self.assertEqual(['P1-Critical'], config.critical_high_values)
        self.assertEqual(JiraScopeConfig.SOURCE_MODE_CUSTOM_JQL, config.source_mode)
        self.assertEqual({}, config.query_builder_state)
        self.assertEqual(scope.config_version_hash, config.config_version_hash)

    def test_shouldPersistQueryBuilderStateAndGeneratedJqlAsScopeAuthority(self):
        # Given
        config = self._scope_config(name='STDEL query builder', jql='project = STDEL')
        config.source_mode = JiraScopeConfig.SOURCE_MODE_QUERY_BUILDER
        config.query_builder_state = {
            'project': 'STDEL',
            'issue_types': ['Story'],
            'components': ['team_int_prc'],
        }

        # When
        saved = bug_trend_api.save_scope_config(config)
        scope = JiraScopeConfig.objects.get(id=saved.id)

        # Then
        self.assertEqual(JiraScopeConfig.SOURCE_MODE_QUERY_BUILDER, scope.source_mode)
        self.assertEqual(config.query_builder_state, scope.query_builder_state)
        self.assertEqual('project = STDEL', scope.jql)

    def test_shouldValidateRequiredFieldsAndSemanticShapesBeforeSave(self):
        # Given
        config = self._scope_config(name='', jql='', bucket_granularity='monthly')
        config.bug_type_values = []
        config.open_status_values = []
        config.fixed_status_values = []
        config.closed_status_values = []
        config.severity_field = ''
        config.critical_high_values = []
        config.medium_low_values = []
        config.timezone = 'Mars/Olympus'
        config.enabled = True

        # When
        result = bug_trend_api.validate_scope_config(config)

        # Then
        self.assertFalse(result.valid)
        self.assertEqual('Scope name is required.', result.errors['name'])
        self.assertEqual('JQL is required.', result.errors['jql'])
        self.assertEqual('At least one bug type value is required.', result.errors['bug_type_values'])
        self.assertEqual('At least one open status value is required.', result.errors['open_status_values'])
        self.assertEqual('At least one fixed or closed status value is required.', result.errors['fixed_status_values'])
        self.assertEqual('Severity field is required for critical/high and medium/low trend metrics.', result.errors['severity_field'])
        self.assertEqual('At least one critical/high value is required.', result.errors['critical_high_values'])
        self.assertEqual('At least one medium/low value is required.', result.errors['medium_low_values'])
        self.assertEqual('Bucket granularity must be daily or weekly.', result.errors['bucket_granularity'])
        self.assertEqual('Timezone must be a valid IANA timezone name.', result.errors['timezone'])

    def test_shouldNormalizeSemanticListsWhenSavingScopeConfig(self):
        # Given
        config = self._scope_config(name='STDEL normalized')
        config.critical_high_values = [r'P1-Critical\nP2-High', 'Critical, High', 'P2-High']
        config.medium_low_values = 'P3-Medium\nP4-Low'
        config.fixed_status_values = [r'Fixed\nResolved\nDone']

        # When
        saved = bug_trend_api.save_scope_config(config)
        scope = JiraScopeConfig.objects.get(id=saved.id)

        # Then
        self.assertEqual(['P1-Critical', 'P2-High', 'Critical', 'High'], scope.critical_high_values)
        self.assertEqual(['P3-Medium', 'P4-Low'], scope.medium_low_values)
        self.assertEqual(['Fixed', 'Resolved', 'Done'], scope.fixed_status_values)
        self.assertEqual(scope.critical_high_values, saved.critical_high_values)

    def test_shouldNormalizeSemanticListsWhenSavingModelDirectly(self):
        # Given / When
        scope = JiraScopeConfig.objects.create(
            name='STDEL direct normalized',
            jql='project = STDEL AND issuetype = Bug',
            bug_type_values=['Bug'],
            fixed_status_values=[r'Fixed\nResolved\nDone'],
            critical_high_values=[r'P1-Critical\nP2-High'],
            medium_low_values=['P3-Medium,P4-Low'],
        )

        # Then
        self.assertEqual(['Fixed', 'Resolved', 'Done'], scope.fixed_status_values)
        self.assertEqual(['P1-Critical', 'P2-High'], scope.critical_high_values)
        self.assertEqual(['P3-Medium', 'P4-Low'], scope.medium_low_values)

    def test_shouldNotPersistDraftValidationBeforeExplicitSave(self):
        # Given
        config = self._scope_config(name='STDEL draft', critical_high_values=['P1-Critical'])

        # When
        result = bug_trend_api.validate_scope_config(config)

        # Then
        self.assertTrue(result.valid)
        self.assertFalse(JiraScopeConfig.objects.filter(name='STDEL draft').exists())

    def test_shouldSaveSemanticChangesThroughJiraScopeConfigAndUpdateHash(self):
        # Given
        scope = self._create_scope(name='STDEL semantic', critical_high_values=['P1-Critical'])
        original_hash = scope.config_version_hash
        config = bug_trend_api.get_scope_config(scope.id)
        config.critical_high_values = ['P1-Critical', 'P2-High']

        # When
        saved = bug_trend_api.save_scope_config(config)
        scope.refresh_from_db()

        # Then
        self.assertEqual(['P1-Critical', 'P2-High'], scope.critical_high_values)
        self.assertNotEqual(original_hash, scope.config_version_hash)
        self.assertEqual(scope.config_version_hash, saved.config_version_hash)
        event = BugTrendAuditEvent.objects.get(event_type='scope_saved', scope=scope)
        self.assertEqual(original_hash, event.request_summary['previous_config_version_hash'])
        self.assertEqual(scope.config_version_hash, event.request_summary['current_config_version_hash'])
        self.assertTrue(event.request_summary['semantic_hash_changed'])

    def test_shouldChangeSemanticHashWhenQueryBuilderSelectionChanges(self):
        # Given
        scope = self._create_scope(name='STDEL builder hash')
        original_hash = scope.config_version_hash
        config = bug_trend_api.get_scope_config(scope.id)
        config.source_mode = JiraScopeConfig.SOURCE_MODE_QUERY_BUILDER
        config.query_builder_state = {
            'project': 'STDEL',
            'issue_types': ['Story'],
        }

        # When
        saved = bug_trend_api.save_scope_config(config)
        scope.refresh_from_db()

        # Then
        self.assertNotEqual(original_hash, scope.config_version_hash)
        self.assertEqual(scope.config_version_hash, saved.config_version_hash)

    def test_shouldKeepSemanticHashWhenOnlyDisplayIdentityChanges(self):
        # Given
        scope = self._create_scope(name='STDEL identity', ip='old-ip')
        original_hash = scope.config_version_hash
        config = bug_trend_api.get_scope_config(scope.id)
        config.ip = 'new-ip'
        config.project_label = 'Project Label'

        # When
        saved = bug_trend_api.save_scope_config(config)
        scope.refresh_from_db()

        # Then
        self.assertEqual('new-ip', scope.ip)
        self.assertEqual(original_hash, scope.config_version_hash)
        self.assertEqual(original_hash, saved.config_version_hash)

    def test_shouldRequireExplicitActivationBeforeScopeAppearsAsEnabled(self):
        # Given
        saved = bug_trend_api.save_scope_config(self._scope_config(name='STDEL activation', enabled=False))

        # When
        enabled_before = bug_trend_api.list_enabled_scopes()
        activated = bug_trend_api.activate_scope_config(saved.id)
        enabled_after = bug_trend_api.list_enabled_scopes()

        # Then
        self.assertEqual([], enabled_before)
        self.assertTrue(activated.enabled)
        self.assertEqual(['STDEL activation'], [scope.name for scope in enabled_after])
        event = BugTrendAuditEvent.objects.get(event_type='scope_activated', scope_id=saved.id)
        self.assertFalse(event.request_summary['was_enabled'])
        self.assertEqual(activated.config_version_hash, event.request_summary['current_config_version_hash'])

    def test_shouldListDisabledScopeConfigsForOperatorLibrary(self):
        # Given
        bug_trend_api.save_scope_config(self._scope_config(name='STDEL disabled library', enabled=False))
        bug_trend_api.save_scope_config(self._scope_config(name='STDEL enabled library', enabled=True))

        # When
        scopes = bug_trend_api.list_scope_configs()

        # Then
        self.assertEqual(['STDEL disabled library', 'STDEL enabled library'], [scope.name for scope in scopes])

    def test_shouldDisableScopeWithoutDeletingPersistedConfig(self):
        # Given
        saved = bug_trend_api.save_scope_config(self._scope_config(name='STDEL disable action', enabled=True))

        # When
        disabled = bug_trend_api.disable_scope_config(saved.id)

        # Then
        self.assertFalse(disabled.enabled)
        self.assertEqual([], [scope.name for scope in bug_trend_api.list_enabled_scopes()])
        self.assertEqual('STDEL disable action', bug_trend_api.get_scope_config(saved.id).name)
        event = BugTrendAuditEvent.objects.get(event_type='scope_disabled', scope_id=saved.id)
        self.assertTrue(event.request_summary['was_enabled'])

    def test_shouldRejectActivationWhenScopeFailsDeploymentValidation(self):
        # Given
        scope = JiraScopeConfig.objects.create(
            name='STDEL invalid deploy',
            jql='project = STDEL',
            bug_type_values=[],
            open_status_values=[],
            fixed_status_values=[],
            closed_status_values=[],
            severity_field='',
            critical_high_values=[],
            medium_low_values=[],
            enabled=False,
        )

        # When / Then
        with self.assertRaises(ValueError):
            bug_trend_api.activate_scope_config(scope.id)
        scope.refresh_from_db()
        self.assertFalse(scope.enabled)

    def test_shouldExportScopeConfigWithoutHistoricalFacts(self):
        # Given
        scope = self._create_scope(name='STDEL export scope')
        binding = BugTrendScopeProviderBinding.objects.create(
            scope=scope,
            profile_id='chiplet-2a-jira',
            provider_id='jira',
            status=BugTrendScopeProviderBinding.STATUS_EXPLICIT,
            provenance={'matched_by': 'test'},
        )
        run = BugTrendCalculationRun.objects.create(
            scope=scope,
            status=BugTrendCalculationRun.STATUS_COMPLETED,
            config_version_hash=scope.config_version_hash,
            source_coverage_start=date(2026, 8, 1),
            source_coverage_end=date(2026, 8, 31),
            bucket_granularity=JiraScopeConfig.GRANULARITY_WEEKLY,
        )
        bucket = BugTrendBucket.objects.create(
            calculation_run=run,
            scope=scope,
            bucket_start=date(2026, 8, 3),
            bucket_end=date(2026, 8, 9),
            granularity=JiraScopeConfig.GRANULARITY_WEEKLY,
        )
        BugTrendBucketIssue.objects.create(scope=scope, bucket=bucket, calculation_run=run, series_name='all_open_bugs', issue_key='STDEL-1')
        JiraIssue.objects.create(scope=scope, issue_key='STDEL-1', issue_type='Bug')
        JiraSyncCursor.objects.create(scope=scope, status=JiraSyncCursor.STATUS_SUCCESS)

        # When
        package = bug_trend_api.export_scope_config_package(scope.id)

        # Then
        self.assertEqual('metrics.scope-config', package['format'])
        self.assertEqual('STDEL export scope', package['scope']['name'])
        self.assertEqual(binding.profile_id, package['provider_binding']['profile_id'])
        self.assertIn('calculation_runs', package['excludes'])
        self.assertNotIn('bucket_issues', package)
        self.assertNotIn('jira_issues', package)

    def test_shouldImportScopePackageAsArchivedCopy(self):
        # Given
        scope = self._create_scope(name='STDEL import source')
        BugTrendScopeProviderBinding.objects.create(
            scope=scope,
            profile_id='chiplet-2a-jira',
            provider_id='jira',
            status=BugTrendScopeProviderBinding.STATUS_EXPLICIT,
        )
        package = bug_trend_api.export_scope_config_package(scope.id)

        # When
        imported = bug_trend_api.import_scope_config_package(package)

        # Then
        self.assertFalse(imported.enabled)
        self.assertEqual('STDEL import source imported', imported.name)
        imported_binding = BugTrendScopeProviderBinding.objects.get(scope_id=imported.id)
        self.assertEqual('chiplet-2a-jira', imported_binding.profile_id)
        self.assertEqual('scope_config_import', imported_binding.provenance['source'])

    def test_shouldOnlyHardDeleteArchivedScopeWithConfirmation(self):
        # Given
        enabled_scope = self._create_scope(name='STDEL enabled delete')
        archived_scope = self._create_scope(name='STDEL archived delete')
        archived_scope.enabled = False
        archived_scope.save()
        JiraIssue.objects.create(scope=archived_scope, issue_key='STDEL-2001', issue_type='Bug')

        # When / Then
        with self.assertRaises(ValueError):
            bug_trend_api.delete_archived_scope_config(enabled_scope.id, 'DELETE STDEL enabled delete')
        with self.assertRaises(ValueError):
            bug_trend_api.delete_archived_scope_config(archived_scope.id, 'wrong')

        impact = bug_trend_api.delete_archived_scope_config(archived_scope.id, 'DELETE STDEL archived delete')
        self.assertEqual(1, impact['jira_issues'])
        self.assertFalse(JiraScopeConfig.objects.filter(id=archived_scope.id).exists())
        self.assertTrue(JiraScopeConfig.objects.filter(id=enabled_scope.id).exists())

    def test_shouldNotLoadDisabledScopeThroughChartScopeLookupBeforeActivation(self):
        # Given
        saved = bug_trend_api.save_scope_config(self._scope_config(name='STDEL disabled', enabled=False))

        # When / Then
        with self.assertRaises(ObjectDoesNotExist):
            bug_trend_api.get_scope(saved.id)

    def test_shouldMapAuditValueAfterSavingThroughScopeConfigWorkflow(self):
        # Given
        scope = self._create_scope(name='STDEL audit handoff', critical_high_values=['P2-High'])
        JiraIssue.objects.create(
            scope=scope,
            issue_key='STDEL-5001',
            issue_type='Bug',
            status='New',
            severity_value='P1-Stopper',
        )
        before = bug_trend_api.get_scope_audit(scope.id)
        config = bug_trend_api.get_scope_config(scope.id)
        config.critical_high_values = ['P2-High', 'P1-Stopper']

        # When
        bug_trend_api.save_scope_config(config)
        after = bug_trend_api.get_scope_audit(scope.id)

        # Then
        before_values = {(value.category, value.value): value for value in before.observed_values}
        after_values = {(value.category, value.value): value for value in after.observed_values}
        self.assertFalse(before_values[('severity', 'P1-Stopper')].mapped)
        self.assertTrue(after_values[('severity', 'P1-Stopper')].mapped)
        self.assertEqual('critical_high', after_values[('severity', 'P1-Stopper')].mapping_group)

    def _create_scope(self, name='STDEL', ip='', critical_high_values=None):
        return JiraScopeConfig.objects.create(
            name=name,
            ip=ip,
            jql='project = STDEL AND issuetype = Bug',
            bug_type_values=['Bug'],
            open_status_values=['New', 'In Progress'],
            fixed_status_values=['Fixed'],
            closed_status_values=['Closed'],
            severity_field='priority',
            critical_high_values=critical_high_values or ['P1-Critical'],
            medium_low_values=['P3-Medium'],
        )

    def _scope_config(self, name='STDEL config', jql='project = STDEL AND issuetype = Bug',
                      bucket_granularity=JiraScopeConfig.GRANULARITY_WEEKLY, critical_high_values=None,
                      enabled=False):
        return SavedScopeConfig(
            id=None,
            name=name,
            ip='STDEL',
            project_label='Emulation',
            jql=jql,
            bug_type_values=['Bug'],
            open_status_values=['New', 'In Progress'],
            fixed_status_values=['Fixed'],
            closed_status_values=['Closed'],
            terminal_excluded_status_values=[],
            fixed_resolution_values=['Fixed'],
            closed_resolution_values=['Done'],
            reopen_status_values=['Reopened'],
            severity_field='priority',
            critical_high_values=critical_high_values or ['P1-Critical'],
            medium_low_values=['P3-Medium'],
            component_field='components',
            owner_field='assignee',
            team_field='',
            milestone_field='fixVersions',
            fix_version_field='fixVersions',
            package_version_field='',
            display_fields=['priority', 'components'],
            timezone='UTC',
            bucket_granularity=bucket_granularity,
            enabled=enabled,
        )
