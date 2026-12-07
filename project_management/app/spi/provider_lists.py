from typing import Any, Protocol

from project_management.app.domain.contracts import ProjectActor
from project_management.app.domain.provider_lists import SafeListProfile


class ListIdentityResolver(Protocol):
    """Return the provider-owned receipt unchanged; B owns full identity validation."""

    def resolve(self, context: object, *, profile_id: str, provider_id: str,
                expected_endpoint_url: str, identifiers: tuple[str, ...],
                online: bool = False) -> Any: ...


class ListContextValidator(Protocol):
    def __call__(self, context: object, *, actor: ProjectActor, project_id: str,
                 profile: SafeListProfile) -> None: ...
