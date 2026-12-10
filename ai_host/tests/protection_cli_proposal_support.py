"""Only owned synthetic producers. Default protection composition is never replaced."""
from contextlib import contextmanager
from io import StringIO
import json
from pathlib import Path
import subprocess
from types import SimpleNamespace

from django.core.management import call_command
from django.db import connections
from django.test import override_settings

from project_management.app.api import ApiForProjectManagement, ProjectActor, ScopeSelection
from project_management.app.api.capture_archive import ArchiveStorageConfig, CaptureArchiveService
from project_management.app.api import reports
from project_management.out.capture_archive import LocalArchiveRepositoryFactory
from project_management.tests.protection_proposal_support import (
    SyntheticCatalog, command, observe, payload_bytes,
)
from project_management.tests.report_source_fixtures import ReportSourceScenario
from project_management.tests.report_draft_fixtures import FixedClock, draft_note
from project_management.tests.report_render_fixtures import daily_template
from project_management.tests.test_report_template_compilation import schema1_document


def local_project(tmp_path):
    case = ReportSourceScenario()
    case.setUp()
    case.actor = ProjectActor('local_operator')
    api = ApiForProjectManagement(SyntheticCatalog(case.stage.descriptor))
    case.project = api.create_project(case.actor, key='local-protection', name='Local protection')
    case.stage = api.add_stage(case.actor, case.project.id, key='release', name='Release',
                              selection=ScopeSelection('alpha-jira', 1))
    root = tmp_path / 'source-archive'
    root.mkdir()
    archive = CaptureArchiveService(
        api, LocalArchiveRepositoryFactory(),
        ArchiveStorageConfig(root, 'Synthetic Protection', 'protection@example.test', case.limits()),
    )
    archive.initialize_stage(case.actor, case.project.id, case.stage.id)
    captured = case.capture_summary_source(archive)
    case.accept_summary(archive, captured.source_key)
    service = reports.ReportDraftService(
        archive, reports.ReportSourceReader(archive, case.contract), reports.ReportRenderer(), clock=FixedClock(),
    )
    draft = service.create(case.actor, case.project.id, case.stage.id, command_id=command(),
                           selection=reports.ReportSelection(capture_id=captured.capture_id), template=daily_template())
    draft = service.save(case.actor, case.project.id, case.stage.id, draft.draft_id,
                         command_id=command(), expected_revision=draft.revision,
                         edits=(draft_note(1),), template=daily_template())
    publication = service.finalize_and_commit(case.actor, case.project.id, case.stage.id, draft.draft_id,
                                             command_id=command(), expected_revision=draft.revision)
    template = reports.ReportTemplateService().create(
        case.actor, case.project.id, command_id=command(), name='Local template',
        document=schema1_document(), fill_policy={'schema_version': 1, 'instructions': {}},
    )
    fixture = SimpleNamespace(
        case=case, api=api, archive=archive, reports=service, captured=captured, root=root,
        publications=[publication], draft=draft, template=template, actor=case.actor, project_id=case.project.id,
    )
    fixture.expected, fixture.original_bytes = observe(fixture), payload_bytes(root)
    return fixture


def stopped_owner(root):
    from ai_base_runtime import StopResult
    from ai_host.package import METRICS_APP
    from ai_host.receiver_binding import authorize_receiver_transition, guarded_runtime
    from ai_host.tests.test_receiver_binding_amendment import RuntimeBoundary, host

    boundary, selected = RuntimeBoundary(), host(root)

    @contextmanager
    def external_sdk(*args, **kwargs):
        with boundary(*args, **kwargs) as handle:
            yield handle
        handle.stop_result = StopResult(True, False, True, (), (), (), 0.0)

    # Actual receiver owner writes dirty -> safe_transition; no installed runtime starts.
    with guarded_runtime(None, selected, (METRICS_APP,), start_timeout=1, runtime_factory=external_sdk) as handle:
        authorize_receiver_transition(handle, timeout=2)
    return selected, external_sdk, boundary


def configured(fixture, tmp_path, *, enabled=True):
    source = subprocess.run(
        ['git', '--no-replace-objects', '-C', str(Path(__file__).resolve().parents[2]),
         'rev-parse', '--verify', 'HEAD^{commit}'],
        capture_output=True, check=True, timeout=5,
    )
    source_commit = source.stdout.decode('ascii').strip()
    if len(source_commit) != 40 or any(char not in '0123456789abcdef' for char in source_commit):
        raise ValueError('Owned fixture HEAD must be a full ASCII commit identity')
    return override_settings(
        METRICS_PROJECT_PROTECTION_ENABLED=enabled,
        METRICS_PROJECT_PROTECTION_CONTROL_ROOT=str(tmp_path / 'owner-control'),
        METRICS_PROJECT_PROTECTION_SOURCE_COMMIT=source_commit,
        METRICS_STATE_DIR=str(tmp_path / 'host-state'),
        METRICS_PROJECT_ARCHIVE_ROOT=str(fixture.root),
        METRICS_PROJECT_ARCHIVE_AUTHOR_NAME=fixture.archive.config.author_name,
        METRICS_PROJECT_ARCHIVE_AUTHOR_EMAIL=fixture.archive.config.author_email,
        METRICS_PROJECT_RUN_ENABLED=False,
    )


def cli(project_id, action, *args):
    output = StringIO()
    call_command('project_protection', action, '--project', project_id, *map(str, args), stdout=output)
    result = json.loads(output.getvalue())
    assert result['schema_version'] == 1 and result['error'] is None
    assert 'synthetic-only-token' not in output.getvalue()
    return result['result']


def approved(project_id, target, purpose, *, backup_command=None):
    args = ['--target', target, '--purpose', purpose]
    if backup_command is not None:
        args += ['--backup-command', backup_command]
    preview = cli(project_id, 'preview', *args)
    return cli(project_id, 'approve', *args, '--preview-hash', preview['preview_hash'])


def assert_control_owner(control):
    import win32api
    import win32con
    import win32security

    token = win32security.OpenProcessToken(win32api.GetCurrentProcess(), win32con.TOKEN_QUERY)
    try:
        current = win32security.GetTokenInformation(token, win32security.TokenUser)[0]
    finally:
        token.Close()
    record = json.loads((control / 'owner.json').read_bytes())
    assert set(record) == {'schema_version', 'kind', 'os_owner_sid', 'control_root', 'control_root_identity'}
    assert record['schema_version'] == 1 and record['kind'] == 'metrics.project-protection.owner'
    assert record['os_owner_sid'] == str(current)
    assert record['control_root'] == str(control.resolve()) and record['control_root_identity']
    security = win32security.GetNamedSecurityInfo(
        str(control), win32security.SE_FILE_OBJECT,
        win32security.OWNER_SECURITY_INFORMATION | win32security.DACL_SECURITY_INFORMATION,
    )
    assert str(security.GetSecurityDescriptorOwner()) == str(current)
    assert security.GetSecurityDescriptorControl()[0] & win32security.SE_DACL_PROTECTED
    dacl = security.GetSecurityDescriptorDacl()
    dacl = dacl[1] if isinstance(dacl, tuple) else dacl
    assert dacl is not None
    allowed = {str(current), *(str(win32security.CreateWellKnownSid(kind)) for kind in (
        win32security.WinLocalSystemSid, win32security.WinBuiltinAdministratorsSid,
    ))}
    for index in range(dacl.GetAceCount()):
        ace = dacl.GetAce(index)
        assert not ace[0][1] & 0x10
        assert ace[0][0] == win32security.ACCESS_ALLOWED_ACE_TYPE and str(ace[-1]) in allowed


@contextmanager
def source_lost(fixture, tmp_path):
    db = Path(connections['default'].settings_dict['NAME']).resolve()
    assert db.is_file() and not str(db).startswith('file:')
    connections.close_all()
    parked = tmp_path / 'unavailable-source'
    parked.mkdir()
    members = [path for path in (db, Path(str(db) + '-wal'), Path(str(db) + '-shm')) if path.exists()]
    for path in members:
        path.rename(parked / path.name)
    fixture.root.rename(parked / 'archive')
    db.mkdir()  # Original DB path cannot silently recreate an empty source database.
    fixture.root.write_bytes(b'not an archive directory')
    try:
        yield db
    finally:
        connections.close_all()
        assert db.is_dir() and not tuple(db.iterdir())
        db.rmdir()
        fixture.root.unlink()
        for path in members:
            (parked / path.name).rename(path)
        (parked / 'archive').rename(fixture.root)
