"""One actual command-discovery/default-composition oracle; external port only."""

from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from io import StringIO
import json

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import override_settings
import pytest

from project_management.tests.provider_list_approval_proposal_support import uid
from project_management.tests.supplemental_ai_proposal_support import (
    SupplementalPort, capture_example, execution_contract, revision, source,  # noqa: F401
)

pytestmark = pytest.mark.django_db(transaction=True)


def cli(name, *arguments):
    output = StringIO()
    call_command(name, *arguments, stdout=output)
    response = json.loads(output.getvalue())
    assert response['schema_version'] == 1 and response['error'] is None
    return response['result']


@pytest.mark.xfail(reason='INPUT-G-8 trusted-local summary commands pending', strict=False)
def test_default_commands_grant_start_observe_and_revoke_the_same_summary(source, monkeypatch):
    contract = execution_contract()  # Missing decided API stops before capture.
    example = capture_example(source)
    s = example.scenario
    port, lifecycle = SupplementalPort(contract), []
    from project_management.app.api import task_runtime

    @contextmanager
    def external_port():
        lifecycle.append('open')
        try:
            yield task_runtime.LocalTaskRunPort(port, lambda *args: s.principal_value())
        finally:
            lifecycle.append('closed')

    monkeypatch.setattr(task_runtime, '_LOCAL_FACTORY', external_port)
    with override_settings(
        METRICS_PROJECT_RUN_ENABLED=True, METRICS_PROJECT_ARCHIVE_ROOT=str(s.archive_root),
        METRICS_PROJECT_ARCHIVE_AUTHOR_NAME='D Oracle',
        METRICS_PROJECT_ARCHIVE_AUTHOR_EMAIL='d-oracle@example.test',
    ):
        use = cli(
            'project_inputs', 'grant-summary-use', '--project-id', s.project.id,
            '--stage-id', s.stage.id, '--request-id', uid(), '--grant-id', example.grant.grant_id,
            '--expected-grant-revision', str(example.grant.revision),
            '--expected-project-revision', str(revision(s)),
            '--profile-revision', contract.profile_ref,
            '--profile-definition-sha256', contract.definition_hash,
            '--model-provider', 'typed-test-port', '--model-name', 'scripted',
        )
        deadline = (datetime.now(UTC) + timedelta(seconds=240)).isoformat()
        common = ('--project-id', s.project.id, '--stage-id', s.stage.id,
                  '--execute-local', '--wait-seconds', '5')
        started = cli(
            'project_run', 'summary-start', *common,
            '--expected-stage-hash', s.stage.definition_hash,
            '--capture-id', example.receipt.capture_id, '--stable-id', '101',
            '--use-id', use['use_id'], '--use-revision', str(use['revision']),
            '--deadline-at', deadline,
        )
        assert started['state'] == 'accepted' and started['summary_id']
        observed = cli('project_run', 'summary-observe', *common,
                       '--attempt-id', started['attempt_id'])
        assert observed == started
        assert port.requests.count(('POST', '/api/runs')) == 1
        retained = s.pipeline_value.archive.read_analysis_attempt(
            s.actor, s.project.id, s.stage.id, started['attempt_id'],
        )
        assert retained.request.deadline_at == datetime.fromisoformat(deadline)
        assert retained.request.profile_version == '4'
        assert 'EXACT DEPENDENCY BODY' in retained.request.input_json
        assert json.loads(retained.request.input_json)['supplemental'][0]['use_id'] == use['use_id']
        revoked = cli(
            'project_inputs', 'revoke-summary-use', '--project-id', s.project.id,
            '--use-id', use['use_id'], '--request-id', uid(),
            '--expected-revision', str(use['revision']),
            '--expected-project-revision', str(revision(s)),
        )
        assert revoked['state'] == 'revoked'
        with pytest.raises(CommandError) as denied:
            cli('project_run', 'summary-observe', *common, '--attempt-id', started['attempt_id'])
        assert json.loads(str(denied.value))['error']['code'] == 'INPUT_MODEL_USE_REVOKED'
        assert port.requests.count(('POST', '/api/runs')) == 1
        assert 'EXACT DEPENDENCY BODY' not in json.dumps(started)
        from project_management.app.api.reports import ReportDraftService, ReportRenderer
        from project_management.services.report_sources import ReportSourceReader

        archive = s.pipeline_value.archive
        drafts = ReportDraftService(archive, ReportSourceReader(archive, contract), ReportRenderer())
        assert drafts.list_drafts(s.actor, s.project.id, s.stage.id).items == ()
    assert lifecycle.count('open') >= 2
    assert lifecycle == ['open', 'closed'] * lifecycle.count('open')
