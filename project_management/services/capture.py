from datetime import UTC, datetime

from bug_metrics.app.api.provider_connections import ConnectionError
from project_management.app.domain.capture_values import content_hash
from project_management.app.domain.captures import ArchiveError, CaptureIntent, MembershipInput, PartCoverage
from project_management.app.domain.contracts import ProjectError
from project_management.services.dependency_capture import DependencyCapture
from project_management.services.capture_attachment_selection import admit_attachment_selection
from project_management.services.input_grants import SupplementalInputService
from provider_sync.app.api.access import ArchivePageSink, ProviderAccessService
from provider_sync.app.api.access_contracts import AccessError, validate_context


class ProjectCaptureService:
    def __init__(self, project_api, provider_access, archive, clock=None, *,
                 required_parts=('facts', 'comments', 'history'), supplemental_inputs=None):
        self.project_api = project_api
        self.provider_access = provider_access
        self.archive = archive
        self.clock = clock or (lambda: datetime.now(UTC))
        self.required_parts = required_parts
        self.supplemental_inputs = supplemental_inputs

    @classmethod
    def _with_supplemental_inputs(cls, project_api, selected, archive):
        authority = SupplementalInputService(project_api, archive)
        access = ProviderAccessService(
            project_api, selected.connection_resolver, selected.adapter_registry, archive,
            clock=selected.clock, reader_factory=selected.reader_factory,
            profile_registry=selected.profile_registry, grant_authority=authority,
        )
        return cls(project_api, access, archive, supplemental_inputs=authority)

    def capture(self, context, *, cancel_requested=None, dependency_reads=(), attachment_reads=()):
        validate_context(context)
        self.project_api.get_project(context.actor, context.project_id)
        if context.deadline_at <= self.clock():
            raise AccessError('CAPTURE_DEADLINE_EXPIRED')
        if attachment_reads:
            admit_attachment_selection(self.supplemental_inputs, context, attachment_reads, dependency_reads)
            # No provider lease or admission until binary/current-read/replay fences ship together.
            raise AccessError('CAPABILITY_UNAVAILABLE')
        dependencies = (DependencyCapture(self.supplemental_inputs, context, dependency_reads)
                        if dependency_reads else None)
        with self.provider_access.open_capture(context, online=True, cancel_requested=cancel_requested) as lease:
            if dependencies:
                dependencies.recheck(lease.source_identity)
            self.archive.bind_source_resolution(context.actor, context.project_id, context.stage_id, lease.resolved_scope)
            input_value = {'context': context, 'resolution': lease.resolved_scope, 'required_parts': self.required_parts}
            if dependencies:
                input_value['dependency_reads'] = dependencies.reads
            intent = CaptureIntent(
                context.project_id, context.stage_id, context.capture_id, context.request_id, lease.source_identity,
                content_hash(input_value),
                self.required_parts, context.deadline_at,
            )
            if dependencies:
                self.archive.prepare(context.actor, intent, dependency_input=input_value)
                self.archive.prepare_dependencies(context.actor, intent, input_value, dependencies.grants)
            else:
                self.archive.prepare(context.actor, intent)
            membership = MembershipInput((), PartCoverage('partial', None, 0, None, 'CAPTURE_NOT_STARTED'), ())
            failure = None
            try:
                lease.attach_archive_sink(ArchivePageSink(intent, lambda page: self.archive.append_page(context.actor, intent, page)))
                observed = lease.enumerate()
                population = (observed.fixed_population if observed.fixed_population is not None
                              else tuple(row.identity for row in observed.members))
                membership = MembershipInput(population,
                                             observed.coverage, observed.raw_page_ids)
                failure = observed.coverage.reason_code if observed.coverage.state != 'complete' else None
                if observed.coverage.state != 'complete':
                    failure = failure or 'PROVIDER_PAGE_INVALID'
                else:
                    failure = self._capture_details(context, intent, lease, observed)
                    if failure is None and dependencies:
                        failure = dependencies.capture(self.provider_access, self.archive, intent, lease, observed)
                    if failure is None:
                        lease.verify_final()
                    if failure is None and dependencies:
                        with self.supplemental_inputs._authority_boundary(context.actor, context.project_id):
                            dependencies.recheck(lease.source_identity)
                            result = self.archive.finalize(context.actor, intent, membership, complete=True)
                            dependencies.recheck(lease.source_identity)
                            return result
            except (AccessError, ConnectionError, ProjectError, ArchiveError) as error:
                failure = error.code
            if failure is not None:
                return self.archive.finalize_partial(
                    context.actor, context.project_id, context.stage_id, context.capture_id,
                    failure_code=failure, membership=membership,
                )
            return self.archive.finalize(context.actor, intent, membership, complete=True)

    def _capture_details(self, context, intent, lease, membership):
        failure = ('CAPTURE_DETAILS_PENDING'
                   if membership.missing_members or len(membership.members) > context.limits.max_details else None)
        for marker in membership.members[:context.limits.max_details]:
            result = lease.capture_item(marker)
            if result.snapshot is not None:
                self.archive.append_snapshot(context.actor, intent, result.snapshot)
            complete = (result.snapshot is not None and result.snapshot.consistent
                        and all(getattr(result.coverage, part).state == 'complete' for part in self.required_parts))
            if not complete and failure is None:
                failure = next(iter(result.failures), 'PROVIDER_RESPONSE_INVALID')
        return failure
