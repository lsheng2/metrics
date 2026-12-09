"""Owned linked-item grant authority; capture transport is a separate capability."""

from project_management.app.domain.input_grants import (
    DependencyEvidence, DependencyRead, InputGrant, InputGrantAuthority, InputGrantError, LinkedItemGrantRequest,
)
from project_management.app.domain.summary_use import (
    SummaryUseGrantRequest, SummaryUseSelection, SummaryUseGrant,
)
from project_management.app.domain.attachment_grants import (
    AttachmentMetadata, AttachmentGrantRequest, AttachmentRead, AttachmentGrant, AttachmentEvidence,
)
from project_management.container import (
    SupplementalInputService, build_supplemental_input_service as _build,
)


def build_supplemental_input_service():
    return _build()


__all__ = [
    'DependencyEvidence', 'DependencyRead', 'InputGrant', 'InputGrantAuthority', 'InputGrantError',
    'LinkedItemGrantRequest', 'SupplementalInputService', 'build_supplemental_input_service',
    'SummaryUseGrantRequest', 'SummaryUseSelection', 'SummaryUseGrant',
    'AttachmentMetadata', 'AttachmentGrantRequest', 'AttachmentRead', 'AttachmentGrant', 'AttachmentEvidence',
]
