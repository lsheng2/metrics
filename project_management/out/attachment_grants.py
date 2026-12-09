from project_management.app.domain.attachment_grants import AttachmentGrant, AttachmentMetadata
from project_management.out.input_grants import OrmInputGrantRepository


class OrmAttachmentGrantRepository(OrmInputGrantRepository):
    kind = 'attachment'
    granted_event = 'input_attachment_granted'
    revoked_event = 'input_attachment_revoked'

    def _decode(self, payload):
        return AttachmentGrant(**{**payload, 'metadata': AttachmentMetadata(**payload['metadata'])})

    def _target(self, value):
        return value.attachment_id
