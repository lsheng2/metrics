"""Default command discovery/composition; only external HTTP is scripted."""

from io import StringIO
import json
import requests
import pytest
from django.core.management import call_command, CommandError

from project_management.tests.attachment_proposal_support import (
    ATTACHMENT_ID, CONTENT, PAYLOAD, binary_requests, grant, setup_authority, source_factory,
)

pytestmark = pytest.mark.django_db(transaction=True)


def test_default_capture_and_read_file_use_real_composition(source_factory, monkeypatch, settings):
    s = source_factory()
    service, _ = setup_authority(s)
    granted = grant(s, service)
    settings.METRICS_PROJECT_ARCHIVE_ROOT = str(s.archive_root)
    settings.METRICS_PROJECT_ARCHIVE_AUTHOR_NAME = s.pipeline_value.archive.config.author_name
    settings.METRICS_PROJECT_ARCHIVE_AUTHOR_EMAIL = s.pipeline_value.archive.config.author_email
    monkeypatch.setattr(requests.Session, 'send',
                        lambda self, request, **options: s.transport.send(request, **options))
    context = s.capture_context(s.stage)

    def cli(*args):
        output = StringIO()
        call_command('project_inputs', *map(str, args), stdout=output)
        assert CONTENT not in output.getvalue() and 'synthetic-only-token' not in output.getvalue()
        assert 'ATTACHMENT ORIGINAL' not in output.getvalue()
        return json.loads(output.getvalue())['result']

    common = ('--project-id', s.project.id, '--stage-id', s.stage.id,
              '--grant-id', granted.grant_id, '--expected-revision', 1, '--capture-id', context.capture_id)
    capture_args = ('capture-attachment', *common, '--parent-id', '101', '--attachment-id', ATTACHMENT_ID,
                    '--request-id', context.request_id, '--deadline-at', context.deadline_at.isoformat(),
                    '--expected-stage-hash', s.stage.definition_hash, '--execute-local')
    result = cli(*capture_args)
    assert result['complete'] is True and len(binary_requests(s)) == 1
    before = len(s.transport.sent)
    assert cli(*capture_args) == result and len(s.transport.sent) == before
    target = s.root / 'chosen.bin'
    read_args = ('read-attachment-file', *common, '--output', target)
    result = cli(*read_args)
    assert target.read_bytes() == PAYLOAD and result['size_bytes'] == len(PAYLOAD)
    with pytest.raises(CommandError) as denied:
        cli(*read_args)
    assert json.loads(str(denied.value))['error']['code'] == 'INPUT_ATTACHMENT_OUTPUT_EXISTS'
    assert target.read_bytes() == PAYLOAD
    changed = list(capture_args)
    changed[changed.index('--expected-stage-hash') + 1] = '0' * 64
    before = len(s.transport.sent), s.inventory()
    with pytest.raises(CommandError) as denied:
        cli(*changed)
    assert json.loads(str(denied.value))['error']['code'] == 'SOURCE_CHANGED'
    with pytest.raises(CommandError):
        cli(*capture_args[:-1])
    assert (len(s.transport.sent), s.inventory()) == before

    from project_management.management import _attachment_file
    from project_management.tests.attachment_proposal_support import revoke
    publish = _attachment_file.NativeLeaf.publish
    revoked_output = s.root / 'revoked-at-publication.bin'

    def revoke_before_publication(leaf, destination):
        revoke(s, service, granted)
        publish(leaf, destination)

    monkeypatch.setattr(_attachment_file.NativeLeaf, 'publish', revoke_before_publication)
    with pytest.raises(CommandError) as denied:
        cli('read-attachment-file', *common, '--output', revoked_output)
    assert json.loads(str(denied.value))['error']['code'] == 'INPUT_GRANT_REVOKED'
    assert not revoked_output.exists() and target.read_bytes() == PAYLOAD
