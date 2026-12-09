"""ATTACH-H proposal only: genuine D/E producers; only HTTP responses are scripted."""

from copy import deepcopy
from dataclasses import replace
from io import StringIO
import hashlib
import json

from django.core.management import call_command
import pytest
from urllib3.exceptions import ProtocolError

from project_management.app.api.project_capture import ProjectCaptureService
from project_management.models import Project
from project_management.tests.provider_list_capture_proposal_support import CaptureScenario, assert_closed
from project_management.tests.provider_list_approval_proposal_support import uid
from project_management.tests.supplemental_input_proposal_support import configured_access
from provider_sync.tests.capture_gateway_fixtures import FixtureHttpAdapter


PAYLOAD = b'\x00ATTACHMENT ORIGINAL\xff\r\nnot model input\x00'
ATTACHMENT_ID = '10000'
CONTENT = 'https://tracker.example.test/jira/attachments/10000'
PATH = '/jira/attachments/10000'
METADATA_PATH = '/jira/rest/api/2/attachment/10000'


def metadata(payload=PAYLOAD):
    # URI is synthetic observed data based on the official example, never a route builder.
    return dict(id=ATTACHMENT_ID, filename='../not-a-path.bin', size=len(payload),
                mimeType='application/octet-stream', content=CONTENT)


class InterruptingStream:
    def __init__(self, stream):
        self.stream, self.reads = stream, 0

    @property
    def closed(self):
        return self.stream.closed

    def read(self, count, **kwargs):
        self.reads += 1
        if self.reads > 1:
            raise ProtocolError('Synthetic interrupted HTTP body')
        return self.stream.read(min(count, 3), **kwargs)

    def close(self):
        self.stream.close()


class AttachmentHttp(FixtureHttpAdapter):
    def __init__(self, scenario):
        self.scenario = scenario
        self.sent = []
        self.interrupt = False
        self.fail_close = False
        self.on_binary = None
        self.on_read = None
        self.status = 200
        self.headers = {'Content-Type': 'application/octet-stream'}
        self.body = PAYLOAD
        super().__init__(self.respond)

    def respond(self, path, params):
        if path == METADATA_PATH:
            return 200, deepcopy(self.scenario.issues[0]['fields']['attachment'][0])
        if path == PATH:
            if self.on_binary:
                self.on_binary()
            return self.status, self.body, self.headers
        return self.scenario.respond(path, params)

    def send(self, request, **kwargs):
        self.sent.append((request.url, dict(request.headers), dict(kwargs)))
        response = super().send(request, **kwargs)
        if request.url.split('?', 1)[0] == CONTENT:
            if self.fail_close:
                close = response.raw.close

                def failed_close():
                    close()
                    raise OSError('Synthetic HTTP response close failure')

                response.raw.close = failed_close
            if self.interrupt:
                response.raw = InterruptingStream(response.raw)
            elif self.on_read:
                original, hook = response.raw.read, self.on_read

                def read(*args, **options):
                    value = original(*args, **options)
                    if value:
                        hook()
                    return value

                response.raw.read = read
        return response


@pytest.fixture
def source_factory(tmp_path, monkeypatch):
    # No ORM/list/Git setup until the test's missing-interface import has succeeded.
    def make(payload=PAYLOAD):
        s = CaptureScenario(tmp_path, monkeypatch)
        s.stage = s.approve(ids=('101',))
        s.issues[0]['fields']['attachment'] = [metadata(payload)]
        s.transport = AttachmentHttp(s)
        s.transport.body = payload
        s.pipeline_value = s.pipeline()
        s.original = s.pipeline_value.capture.capture(s.capture_context(s.stage))
        assert s.original.complete and s.original.failure_code is None
        s.parent_snapshot = s.pipeline_value.archive.read_snapshot(
            s.actor, s.project.id, s.stage.id, s.original.capture_id, s.key(s.stage, '101'),
        )
        assert s.parent_snapshot.attachments_by_id[ATTACHMENT_ID] == metadata(payload)
        assert s.parent_snapshot.coverage.attachments.reason_code == 'BODY_NOT_REQUESTED'
        assert not binary_requests(s)
        assert_closed(s)
        return s

    return make


def revision(s):
    return Project.objects.get(pk=s.project.id).revision


def binary_requests(s):
    return [request for request in s.transport.sent if request[0].split('?', 1)[0] == CONTENT]


def setup_authority(s):
    from project_management.app.api.supplemental_inputs import SupplementalInputService

    service = SupplementalInputService(s.api, s.pipeline_value.archive)
    owner = ProjectCaptureService(
        s.api, configured_access(s, service), s.pipeline_value.archive, supplemental_inputs=service,
    )
    return service, owner


def grant(s, service, **changes):
    from project_management.app.api.supplemental_inputs import AttachmentGrantRequest

    fields = dict(request_id=uid(), evidence_capture_id=s.original.capture_id,
                  parent_stable_id='101', attachment_id=ATTACHMENT_ID)
    fields.update(changes)
    return service.grant_attachment(s.actor, s.project.id, s.stage.id, AttachmentGrantRequest(**fields),
                                    expected_project_revision=revision(s))


def selection(granted):
    from project_management.app.api.supplemental_inputs import AttachmentRead

    return AttachmentRead(granted.grant_id, granted.revision, '101', ATTACHMENT_ID)


def capture(s, owner, granted, context=None):
    return owner.capture(context or s.capture_context(s.stage), attachment_reads=(selection(granted),))


def read(s, service, granted, receipt):
    return service.read_attachment(
        s.actor, s.project.id, s.stage.id, receipt.capture_id,
        grant_id=granted.grant_id, expected_revision=granted.revision,
    )


def revoke(s, service, granted):
    return service.revoke_attachment(
        s.actor, s.project.id, granted.grant_id, request_id=uid(),
        expected_revision=granted.revision, expected_project_revision=revision(s),
    )


def raw_read(s, receipt, page_id):
    return s.pipeline_value.archive.read_page(
        s.actor, s.project.id, s.stage.id, receipt.capture_id, page_id,
    )


def cli(command, *args):
    out, err = StringIO(), StringIO()
    call_command(command, *map(str, args), stdout=out, stderr=err)
    assert not err.getvalue()
    value = json.loads(out.getvalue())
    assert value['schema_version'] == 1 and value['error'] is None
    assert 'ATTACHMENT ORIGINAL' not in out.getvalue()
    return value['result']


def assert_bytes(s, service, granted, receipt):
    assert receipt.complete and receipt.failure_code is None
    evidence = read(s, service, granted, receipt)
    assert evidence.payload == PAYLOAD
    assert evidence.raw_page.sha256 == hashlib.sha256(PAYLOAD).hexdigest()
    assert evidence.raw_page.size_bytes == len(PAYLOAD)
    assert evidence.metadata.attachment_id == ATTACHMENT_ID
    assert evidence.parent_source_key == s.key(s.stage, '101')
    assert evidence.grant_id == granted.grant_id and evidence.grant_revision == granted.revision
    assert raw_read(s, receipt, evidence.raw_page.page_id) == PAYLOAD
    manifest = s.pipeline_value.archive.read_capture(s.actor, s.project.id, s.stage.id, receipt.capture_id)
    assert [row.stable_id for row in manifest.membership.items] == ['101']
    assert [row.identity.stable_id for row in manifest.snapshots] == ['101']
    assert manifest.intent.required_parts == ('facts', 'comments', 'history')
    assert_closed(s)
    return evidence


def corrupt_index(s, receipt, mutate):
    """Mutate a genuinely produced archive using its own Git, not a fake read seam."""
    archive = s.pipeline_value.archive
    detail = s.api.get_project(s.actor, s.project.id)
    repository = archive.repository_factory.open(archive.config, detail.project, s.stage, s.actor.subject)
    path = f'captures/{receipt.capture_id}/attachments.json'
    value = json.loads(repository.read_file(path))
    mutate(value)
    target = repository.archive / path
    target.write_text(json.dumps(value, sort_keys=True, separators=(',', ':')), encoding='utf-8')
    repository.git.run(['add', '--', path])
    repository.git.run(['commit', '-m', 'Synthetic attachment index corruption'])
    return repository
