from project_management.app.api.capture_archive import PartCoverage
from provider_sync.app.api.access_contracts import AccessError, MembershipObservation, MissingMember
from provider_sync.out.jira_pages import identifier
from provider_sync.out.jira_scope import LIGHT_FIELDS, marker
from provider_sync.services.capture_session import fingerprint


def enumerate_fixed(descriptor, principal, session, population):
    members, missing = [], []
    prior = len(session.page_ids)
    for identity in population:
        try:
            value = session.get_json(
                f'/rest/api/2/issue/{identifier(identity.stable_id)}', {'fields': LIGHT_FIELDS},
                item=identity, page_key=f'member:{identity.stable_id}:{session.usage.requests + 1}',
            ).value
        except AccessError as error:
            if error.provider_status not in (403, 404):
                raise
            missing.append(MissingMember(identity, error.code))
            continue
        observed = marker(value, principal)
        if (observed.identity.provider_id, observed.identity.endpoint_id, observed.identity.stable_id) != (
                identity.provider_id, identity.endpoint_id, identity.stable_id):
            raise AccessError('PROVIDER_RECORD_INVALID')
        members.append(observed)
    coverage = PartCoverage('complete', fingerprint([
        (row.provider_id, row.endpoint_id, row.stable_id) for row in population
    ]), len(population), len(population), None)
    return MembershipObservation(
        tuple(members), coverage, session.page_ids[prior:], descriptor.definition_hash(),
        session.usage, population, tuple(missing),
    )
