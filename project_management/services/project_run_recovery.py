from dataclasses import replace

from project_management.app.domain.capture_values import content_hash
from project_management.app.domain.captures import ArchiveError
from project_management.app.domain.contracts import ProjectActor
from project_management.app.domain.run_admission_values import original_operation_from_record, validate_stored_request
from project_management.app.domain.run_contracts import RunError
from project_management.app.domain.run_values import TERMINAL_STATES, validate_uuid_text
from project_management.app.domain.summary_contracts import AnalysisError
from project_management.app.domain.summary_fragment_contracts import FragmentAnalysisAttempt
from project_management.storage.project_operation_discovery import (
    list_operation_locations,
    read_operation_recovery_candidate,
)


class ProjectRunRecoveryService:
    def __init__(self, run_service):
        self.run_service = run_service

    def recover_attempt(self, actor, project_id, stage_id, operation_id, attempt_id, *, expected_revision):
        arguments = actor, project_id, stage_id
        operation = self.run_service.get(*arguments, operation_id)
        validate_uuid_text(attempt_id)
        if type(expected_revision) is not int:
            raise RunError('RUN_INVALID')
        if operation.revision != expected_revision:
            raise RunError('RUN_REVISION_CONFLICT')
        if operation.state not in TERMINAL_STATES:
            raise RunError('RUN_BUSY')
        item = next((row for row in operation.item_results if row.attempt_id == attempt_id), None)
        if item is None:
            raise RunError('RUN_NOT_FOUND')
        if item.state in {'accepted', 'no_work'}:
            raise RunError('RUN_INVALID')
        analysis = self.run_service.analysis_service
        if analysis is None:
            raise RunError('RUN_UNAVAILABLE')
        attempt = self.run_service.archive.read_analysis_attempt(*arguments, attempt_id)
        if isinstance(attempt, FragmentAnalysisAttempt):
            # Existing project operations carry a single-profile binding, not a fragment recipe.
            raise AnalysisError('ANALYSIS_CONTRACT_INVALID')
        if not attempt.dispatched:
            raise AnalysisError('ANALYSIS_ATTEMPT_PENDING')
        if item.source_key_hash != content_hash(attempt.source_key):
            raise RunError('RUN_STORAGE_INVALID')
        binding = self.run_service.operation_request(*arguments, operation_id)[2]
        if binding is None or (
            binding.profile_id, binding.profile_version,
            binding.profile_definition_sha256, binding.output_schema_sha256,
        ) != (
            attempt.request.profile_id, attempt.request.profile_version,
            attempt.profile_definition_hash, attempt.output_schema_hash,
        ):
            raise AnalysisError('ANALYSIS_CONTRACT_INVALID')
        with self.run_service.execution_lock(*arguments):
            if self.run_service.get(*arguments, operation_id) != operation:
                raise RunError('RUN_REVISION_CONFLICT')
            if operation.cancel_requested:
                self.run_service.archive.request_analysis_cancel(*arguments, attempt_id)
            return analysis.recover(*arguments, attempt_id, principal=binding.principal)

    def reconcile_interrupted(self) -> tuple[str, ...]:
        root = self.run_service.archive.config.root
        limits = self.run_service.archive.config.limits
        changed = []
        for location in list_operation_locations(root):
            candidate = read_operation_recovery_candidate(root, location, limits)
            actor = ProjectActor(candidate.actor_subject)
            store = self.run_service.archive.project_operation_repository(
                actor,
                location.project_id,
                location.stage_id,
                write=True,
                initialize=False,
            )
            if not candidate.has_initial_event:
                self._repair_request_only(store, location.operation_id)
                continue
            if self._interrupt_if_unlocked(store, actor, location):
                changed.append(location.operation_id)
        return tuple(changed)

    def _repair_request_only(self, store, operation_id):
        lock = store.execution_lock()
        try:
            lock.__enter__()
        except ArchiveError as error:
            if error.code == 'ARCHIVE_BUSY':
                return False
            raise RunError('RUN_STORAGE_INVALID') from None
        except RunError as error:
            if error.code == 'RUN_BUSY':
                return False
            raise
        try:
            record = store._required_request(operation_id)
            request, policy, backend, request_hash, capture_limits = validate_stored_request(record)
            operation = original_operation_from_record(record)
            store.submit(operation, request, policy, backend, request_hash, capture_limits)
            return True
        finally:
            lock.__exit__(None, None, None)

    def _interrupt_if_unlocked(self, store, actor, location):
        lock = store.execution_lock()
        try:
            lock.__enter__()
        except ArchiveError as error:
            if error.code == 'ARCHIVE_BUSY':
                return False
            raise RunError('RUN_STORAGE_INVALID') from None
        except RunError as error:
            if error.code == 'RUN_BUSY':
                return False
            raise
        try:
            current = store.current(location.operation_id)
            if current.state not in {'capturing', 'analyzing', 'cancel_requested'}:
                return False
            candidate = replace(
                current,
                state='interrupted',
                revision=current.revision + 1,
                error_code='RUN_INTERRUPTED',
            )
            store.transition(candidate, expected_revision=current.revision)
            return True
        finally:
            lock.__exit__(None, None, None)
