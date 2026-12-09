"""Summary-only local command: no project report worker or implicit report copy."""

from dataclasses import dataclass
from datetime import UTC, datetime
import json
import math
import time

from django.conf import settings
from django.core.management.base import CommandError

from project_management.app.api.capture_archive import SourceChainKey
from project_management.app.api.factories import build_capture_archive_service, build_project_api
from project_management.app.api.ai_profiles import load_task_contract
from project_management.app.api.project_runs import RunError, get_project_runtime
from project_management.app.api.summary_analysis import AnalysisError, SummaryAnalysisService
from project_management.app.api.supplemental_inputs import SupplementalInputService, SummaryUseSelection
from project_management.app.api.task_runtime import open_local_task_run_port


def syntax_error(message):
    error = RunError('RUN_INVALID')
    raise CommandError(json.dumps({
        'schema_version': 1, 'result': None, 'error': {'code': error.code, 'message': error.message},
    }), returncode=1)


def add_arguments(commands):
    for name in ('summary-start', 'summary-observe'):
        parser = commands.add_parser(name, allow_abbrev=False)
        parser.error = syntax_error
        for flag in ('project-id', 'stage-id'):
            parser.add_argument('--' + flag, required=True)
        parser.add_argument('--execute-local', action='store_true', required=True)
        parser.add_argument('--wait-seconds', required=True, type=float)
        if name == 'summary-observe':
            parser.add_argument('--attempt-id', required=True)
            continue
        for flag in ('expected-stage-hash', 'capture-id', 'stable-id', 'deadline-at'):
            parser.add_argument('--' + flag, required=True)
        selection = parser.add_mutually_exclusive_group(required=True)
        selection.add_argument('--without-supplemental', action='store_true')
        selection.add_argument('--use-id')
        parser.add_argument('--use-revision', type=int)


@dataclass(frozen=True, slots=True)
class SummaryCommandResult:
    attempt_id: str
    state: str
    summary_id: str | None
    deadline_at: datetime


def run(actor, options, contexts):
    wait = options['wait_seconds']
    if (not options.get('execute_local') or type(wait) not in (int, float)
            or not math.isfinite(wait) or not 0 < wait <= 60):
        raise RunError('RUN_INVALID')
    start = options['operation'] == 'summary-start'
    deadline = None
    if start:
        use, revision = options.get('use_id'), options.get('use_revision')
        if (bool(use) == bool(options.get('without_supplemental'))
                or (use is None and revision is not None)
                or (use is not None and (type(revision) is not int or revision < 1))):
            raise RunError('RUN_INVALID')
        try:
            deadline = datetime.fromisoformat(options['deadline_at'])
            remaining = (deadline - datetime.now(UTC)).total_seconds()
            if not 0 < remaining <= 600:
                raise ValueError
        except (TypeError, ValueError):
            raise RunError('RUN_INVALID') from None
    if not getattr(settings, 'METRICS_PROJECT_RUN_ENABLED', False):
        raise RunError('RUN_UNAVAILABLE')
    if get_project_runtime() is not None:
        raise RunError('RUN_BUSY')
    api = build_project_api()
    detail = api.get_project(actor, options['project_id'])
    stage = next((row for row in detail.stages if row.id == options['stage_id']), None)
    if stage is None:
        raise RunError('RUN_NOT_FOUND')
    archive = build_capture_archive_service(project_api=api)
    authority = SupplementalInputService(api, archive)
    args = (actor, options['project_id'], options['stage_id'])
    key = None
    if start:
        if stage.definition_hash != options['expected_stage_hash']:
            raise AnalysisError('ANALYSIS_SOURCE_CHANGED')
        capture = archive.read_capture(*args, options['capture_id'])
        source = capture.intent.source
        if not capture.complete:
            raise AnalysisError('ANALYSIS_SOURCE_INCOMPLETE')
        if not any(row.stable_id == options['stable_id'] for row in capture.membership.items):
            raise AnalysisError('ANALYSIS_SOURCE_CHANGED')
        key = SourceChainKey(source.provider_id, source.endpoint_id, options['stable_id'],
                             source.principal_id, source.rule_hash)
        chain = archive.source_chain(*args, key)
        if chain.next_cursor is not None or not chain.items or chain.items[-1].capture_id != options['capture_id']:
            raise AnalysisError('ANALYSIS_SOURCE_CHANGED')
    local = contexts.enter_context(open_local_task_run_port())
    principal = local.principal_resolver(actor)
    service = SummaryAnalysisService(
        archive, load_task_contract('metrics.project_summary'), local.task_runs, supplemental_inputs=authority,
    )
    if start:
        selections = () if not options.get('use_id') else (
            SummaryUseSelection(options['use_id'], options['use_revision'], options['capture_id']),
        )
        prepared = service.prepare(*args, key, principal=principal, deadline_at=deadline,
                                   supplemental_uses=selections, expected_capture_id=options['capture_id'])
        attempt = prepared.attempt
        if prepared.kind == 'no_work':
            return SummaryCommandResult(attempt.attempt_id, 'accepted', prepared.accepted.summary_id,
                                        attempt.request.deadline_at)
    else:
        attempt = archive._read_analysis_for_observation(*args, options['attempt_id'], principal=principal)
    # Admission/CAS/Git use the service's existing exchange budget. The CLI wait
    # option bounds additional polling, not runtime startup or local journal IO.
    step = (service.advance(*args, attempt.attempt_id, principal=principal) if start
            else service.recover(*args, attempt.attempt_id, principal=principal))
    operation_end = time.monotonic() + wait

    def remaining():
        return min(operation_end - time.monotonic(), (attempt.request.deadline_at - datetime.now(UTC)).total_seconds())

    while step.state in {'queued', 'running'} and remaining() > 0:
        time.sleep(min(0.1, max(0, remaining())))
        if remaining() > 0:
            step = service.recover(*args, attempt.attempt_id, principal=principal, observation_budget=remaining)
    return SummaryCommandResult(attempt.attempt_id, step.state,
                                None if step.accepted is None else step.accepted.summary_id,
                                attempt.request.deadline_at)
