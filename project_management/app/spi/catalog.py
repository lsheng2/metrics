from typing import Protocol

from ..domain.contracts import ProjectActor, ScopeDescriptor, ScopeSelection


class ScopeCatalog(Protocol):
    def resolve(self, actor: ProjectActor, project_id: str, selection: ScopeSelection) -> ScopeDescriptor: ...
