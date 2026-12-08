"""D-only synthetic transport/SPI support; C's approved support stays unchanged."""

from copy import deepcopy
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from io import StringIO
import json

from django.core.management import call_command

from project_management.tests.provider_list_approval_proposal_support import Scenario, uid
from project_management.tests.project_run_fixtures import ProjectRunPort
from project_management.tests.spreadsheet_fixtures import workbook_bytes
from provider_sync.tests.capture_gateway_fixtures import issue, page


@dataclass(slots=True)
class Pipeline:
    archive: object
    access: object
    capture: object


@dataclass(slots=True)
class ReparseStatus:
    """Filesystem SPI observation; no real junction or shared-desktop link is made."""

    original: object
    st_file_attributes: int = 0x400

    def __getattr__(self, name):
        return getattr(self.original, name)


class CaptureScenario(Scenario):
    def __init__(self, root, monkeypatch):
        from project_management.app.api import provider_lists

        self.metadata_status = {}
        self.detail_status = {}
        self.metadata_reads = []
        super().__init__(provider_lists, root, monkeypatch)

    def respond(self, path, params):
        if path.endswith('/myself'):
            return 200, {'key': self.principal}
        assert '/search' not in path, 'Fixed population must not expand live JQL'
        if path.endswith('/comment'):
            return 200, page([], name='comments')
        assert '/issue/' in path, 'Unexpected synthetic provider resource'
        token = path.rsplit('/', 1)[-1]
        detail = params.get('fields') == '*all'
        if not detail:
            self.metadata_reads.append(token)
        status = (self.detail_status if detail else self.metadata_status).get(token, 200)
        if status != 200:
            return status, {'errorMessages': ['Synthetic unavailable record']}
        row = next((row for row in self.issues if token in (row['id'], row['key'])), None)
        if row is None:
            return 404, {'errorMessages': ['Synthetic missing record']}
        result = deepcopy(row)
        if not detail:
            selected = params.get('fields', '').split(',')
            result['fields'] = {key: value for key, value in result['fields'].items() if key in selected}
        return 200, result

    def approve(self, ids=('101', '102'), *, profile='alpha-jira', online=False, key='release'):
        self.issues = [issue(value, status='Open', resolution=None) for value in ids]
        self.path.write_bytes(workbook_bytes([['label', 'id'], *[['item', value] for value in ids]]))
        context = self.context() if online else None
        preview = self.service.preview_spreadsheet_list(
            self.actor, self.project.id, profile, self.load,
            selection=self.selection, online_resolution=context,
        )
        return self.confirm(preview, key=key, profile_id=profile, online_resolution=context)

    def pipeline(self, *, adapters=None):
        from project_management.app.api.capture_archive import ArchiveStorageConfig, CaptureArchiveService
        from project_management.out.capture_archive import LocalArchiveRepositoryFactory
        from project_management.services.capture import ProjectCaptureService
        from project_management.tests.history_persistence_fixtures import archive_limits
        from provider_sync.app.api.access import ProviderAccessService
        from provider_sync.out.jira_capture import JiraCaptureAdapter

        archive = CaptureArchiveService(
            self.api, LocalArchiveRepositoryFactory(),
            ArchiveStorageConfig(self.archive_root, 'D Oracle', 'd-oracle@example.test', archive_limits()),
        )
        access = ProviderAccessService(
            self.api, self.connection(self.registry()),
            {'jira': JiraCaptureAdapter()} if adapters is None else adapters, archive,
            reader_factory=self.reader, profile_registry=self.registry(),
        )
        return Pipeline(archive, access, ProjectCaptureService(self.api, access, archive))

    def capture_context(self, stage, **changes):
        from provider_sync.app.api.access_contracts import AccessContext, CaptureLimits

        values = dict(actor=self.actor, project_id=self.project.id, stage_id=stage.id,
                      capture_id=uid(), request_id=uid(),
                      deadline_at=datetime.now(UTC) + timedelta(minutes=4), limits=CaptureLimits())
        values.update(changes)
        return AccessContext(**values)

    def key(self, stage, stable_id):
        from project_management.app.api.capture_archive import SourceChainKey

        return SourceChainKey('jira', self.population(stage).metadata.profile.endpoint_id,
                              stable_id, self.principal, stage.definition_hash)

    def principal_value(self):
        from project_management.app.domain.task_runs import TaskPrincipal

        return TaskPrincipal(subject=self.actor.subject, runtime_subject='synthetic-runtime',
                             display_name='D Oracle', anonymous=False)

    def report(self, stage):
        report = self.report_services(stage)
        port = SummaryPort(report.summary_contract)
        report.run.analysis_service.task_run_port = port
        report.run.task_profile = report.summary_contract.profile
        report.run.principal_resolver = lambda *args: self.principal_value()
        notifications = []
        report.run.notifier = lambda *args: notifications.append(args)
        return report, port


class SummaryPort(ProjectRunPort):
    """Only the model SPI is scripted; acceptance and storage are real."""

    def output(self, request):
        value = json.loads(request.input_json)
        return {
            'kind': 'summary', 'binding': value['binding'],
            'profile_revision': value['profile_revision'],
            'base_summary_id': value['baseline']['summary_id'],
            'target_capture_id': value['target_capture_id'], 'output_language': 'en',
            'what': 'Synthetic issue under investigation.',
            'current_position': 'The captured status is Open.',
            'verification': 'No verification result is recorded.',
            'next_actions': [], 'blockers': [], 'limitations': [], 'evidence': ['fields'],
        }


def command(scenario, *, limits=None):
    # The only new command composition interface. Never replace a service method.
    from project_management.management.commands.project_lists import Command
    from provider_sync.app.api.access_contracts import CaptureLimits

    return Command(list_service=scenario.service, limits=limits or CaptureLimits())


def cli(instance, *argv):
    stdout, stderr = StringIO(), StringIO()
    call_command(instance, *argv, stdout=stdout, stderr=stderr)
    assert stderr.getvalue() == ''
    value = json.loads(stdout.getvalue())
    assert value['schema_version'] == 1 and value['error'] is None
    return value['result'], stdout.getvalue()


def base_args(scenario):
    return ['--project-id', scenario.project.id, '--profile-id', 'alpha-jira',
            '--file', str(scenario.path)]


def selection_args():
    return ['--sheet', 'Scope', '--column', 'B', '--first-row', '2']


def confirm_args(scenario, preview):
    return [*base_args(scenario), *selection_args(), '--key', 'release', '--name', 'Release',
            '--source-sha256', preview.inspection.source_sha256,
            '--approval-hash', preview.approval_hash]


def assert_redacted(text, scenario):
    for private in (str(scenario.path), scenario.path.name, 'synthetic-only-token'):
        assert private not in text


def stable_key(identity):
    return identity.provider_id, identity.endpoint_id, identity.stable_id


def assert_partition(observation, population):
    approved = [stable_key(item) for item in population.identities]
    fixed = [stable_key(item) for item in observation.fixed_population]
    observed = [stable_key(item.identity) for item in observation.members]
    missing = [stable_key(item.identity) for item in observation.missing_members]
    assert fixed == approved
    assert len(observed) == len(set(observed)) and len(missing) == len(set(missing))
    assert set(observed).isdisjoint(missing)
    assert set(observed) | set(missing) == set(approved)
    assert (observation.coverage.state, observation.coverage.observed_count,
            observation.coverage.total_count) == ('complete', len(approved), len(approved))


def assert_closed(scenario):
    assert all(response.raw.closed for response in scenario.transport.responses)
    assert all(method == 'GET' for method, _, _ in scenario.transport.requests)
    assert all('/search' not in path for _, path, _ in scenario.transport.requests)
