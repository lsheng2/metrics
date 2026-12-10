from project_management.storage.repository import CaptureArchiveRepository
from project_management.storage.protection_read_scope import bound_read_repository


class LocalArchiveRepositoryFactory:
    def open(self, config, project, stage, owner_subject):
        return bound_read_repository(CaptureArchiveRepository(config, project, stage, owner_subject))
