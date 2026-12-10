"""Public protection boundary; inactive recovery does not grant live authority."""
from project_management.app.domain.protection import (
    MaterialAudit, MetadataChange, ProtectionError, ProtectionIdentity, ProtectionLimits,
    ProtectionReceipt, RestoreReceipt, RetentionPreview, TargetApproval, TargetPreview,
)


def build_protection_service(*, project_api, archive, identity, quiescence, control_root, owner_subject):
    from project_management.services.protection import ProtectionService
    return ProtectionService(project_api=project_api, archive=archive, identity=identity,
                             quiescence=quiescence, control_root=control_root, owner_subject=owner_subject)


def hold_source_directory(root):
    from project_management.storage.protection_native import NativeTree
    return NativeTree(root)
