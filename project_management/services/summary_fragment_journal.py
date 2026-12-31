from dataclasses import replace
from datetime import UTC, datetime
import uuid

from project_management.app.api.ai_profiles import load_fragment_recipe
from project_management.app.domain.capture_values import canonical_bytes, content_hash, decode_json
from project_management.app.domain.summary_contracts import AnalysisError, AnalysisPreparation
from project_management.app.domain.task_run_observations import execution_is_settled
from project_management.app.domain.summary_delta import build_analysis_input
from project_management.app.domain.summary_fragment_contracts import (
    FragmentAnalysisAttempt, FragmentBudget, FragmentReceipt, FragmentAcceptedSummary, FragmentRunError, RECIPE,
    MAX_TASK_BYTES,
)
from project_management.app.domain.summary_fragment_plan import build_fragment_plan
from project_management.app.domain.task_input_budget import escaped_task_size
from project_management.app.domain.summary_fragment_claims import assemble_summary_projection, validate_fragment_claims
from project_management.services.summary_dependencies import require_fragment_execution_identity
from project_management.services.summary_fragment_records import (
    attempt_payload, child_request, contract_for_request, observed_fact, read_observation_material, read_runs, run_prefix,
)


class FragmentJournal:
    def prepare_fragment_analysis(self, actor, project_id, stage_id, source_key, principal, deadline_at,
                                  recipe, budget, *, cancel_requested=None, expected_capture_id=None,
                                  supplemental_uses=(), merge_supplemental_uses=(), model_identity=None):
        from project_management.services.summary_material import verified_accepted_material
        if recipe != load_fragment_recipe() or not isinstance(budget, FragmentBudget):
            raise AnalysisError('ANALYSIS_CONTRACT_INVALID')
        with self._analysis_repository(actor, project_id, stage_id) as repository:
            chain, snapshots = self._analysis_source(repository, source_key)
            if expected_capture_id is not None and chain[-1].capture_id != expected_capture_id:
                raise AnalysisError('ANALYSIS_SOURCE_CHANGED')
            material = verified_accepted_material(self, repository, source_key, None, chain, snapshots)
            revision = material[-1].summary.revision if material else 0
            baseline = self._trusted_analysis_baseline(repository, source_key, material, recipe=recipe,
                                                       model_identity=model_identity)
            prepared = build_analysis_input(project_id, repository.stage, source_key, chain, snapshots,
                                            RECIPE, baseline, expected_revision=revision)
            from project_management.services.summary_supplemental import append_fragment_supplemental

            prepared = append_fragment_supplemental(
                getattr(self, '_summary_authority', None), actor, project_id, stage_id, prepared,
                supplemental_uses, merge_supplemental_uses, recipe=recipe, model_identity=model_identity,
            )
            self._require_fragment_current_use(repository, prepared, model_identity, recipe)
            attempt_id = str(uuid.uuid5(uuid.UUID(stage_id), prepared.input_hash))
            path = f'analysis_attempts/{attempt_id}/intent.json'
            if path in repository.list_files(f'analysis_attempts/{attempt_id}'):
                existing = self._analysis_attempt(repository, attempt_id)
                if not isinstance(existing, FragmentAnalysisAttempt) or existing.principal != principal:
                    raise AnalysisError('ANALYSIS_PRINCIPAL_MISMATCH')
                if (existing.budget != budget
                        or load_fragment_recipe(plan_json=existing.plan.canonical_json) != recipe):
                    raise AnalysisError('ANALYSIS_CONTRACT_INVALID')
                return AnalysisPreparation('ready', existing)
            self._require_no_pending_analysis(repository, source_key, None, material, chain[-1].capture_id)
            self._cancel_if_requested(cancel_requested)
            self._analysis_deadline(deadline_at)
            plan = build_fragment_plan(prepared.input_content, recipe=recipe, parent_key=attempt_id,
                                       principal=principal, deadline_at=deadline_at)
            if len(plan.fragments) + 1 > budget.max_starts:
                raise AnalysisError('ANALYSIS_INPUT_LIMIT')
            attempt = FragmentAnalysisAttempt(attempt_id, project_id, stage_id, source_key, principal,
                                               prepared, plan, deadline_at, budget)
            self._append_fragment(repository, attempt_id, 'intent', attempt_payload(attempt), path)
            return AnalysisPreparation('ready', self._analysis_attempt(repository, attempt_id))

    def _append_fragment(self, repository, attempt_id, kind, payload, path, *, expected_head=...):
        envelope = self._analysis_event(attempt_id, kind, payload)
        envelope['schema_version'] = 3
        record_id = str(uuid.uuid5(uuid.UUID(attempt_id), path))
        self._commit_analysis_event(repository, record_id, 'analysis_attempts', path, envelope,
                                    expected_head=expected_head)

    def _require_fragment_current_use(self, repository, prepared, model_identity, recipe):
        from project_management.app.domain.summary_use import SummaryUseError

        dependencies = self._summary_dependencies(repository, prepared)
        profiles = {(f'{profile.id}@{profile.version}', profile.definition_sha256)
                    for profile in (recipe.fragment, recipe.merge)}
        if dependencies and (model_identity is None or any(
                (row.get('profile_revision'), row.get('profile_definition_sha256')) not in profiles
                for row in dependencies)):
            raise SummaryUseError('INPUT_MODEL_USE_SCOPE_MISMATCH')
        self._require_summary_current(repository, dependencies, model_identity=model_identity)
        return dependencies

    def _fragment_current(self, repository, attempt, *, model_identity=None):
        from project_management.services.summary_material import verified_accepted_material
        from project_management.services.summary_dependencies import historical_supplemental
        chain, snapshots = self._analysis_source(repository, attempt.source_key)
        if (chain[-1].capture_id != attempt.prepared.target_capture_id
                or chain[-1].source_hash != attempt.prepared.source_hash):
            raise AnalysisError('ANALYSIS_SOURCE_CHANGED')
        material = verified_accepted_material(self, repository, attempt.source_key, None, chain, snapshots)
        revision = material[-1].summary.revision if material else 0
        if revision != attempt.prepared.expected_revision:
            raise AnalysisError('ANALYSIS_ACCEPTANCE_CONFLICT')
        recipe = load_fragment_recipe(plan_json=attempt.plan.canonical_json)
        dependencies = self._require_fragment_current_use(repository, attempt.prepared, model_identity, recipe)
        baseline = self._trusted_analysis_baseline(repository, attempt.source_key, material, recipe=recipe,
                                                   model_identity=model_identity)
        rebuilt = build_analysis_input(repository.project.id, repository.stage, attempt.source_key, chain, snapshots,
                                       RECIPE, baseline, expected_revision=revision)
        rebuilt = historical_supplemental(self, repository, rebuilt, attempt.prepared, recipe=recipe)
        if rebuilt != attempt.prepared:
            raise AnalysisError('ANALYSIS_ACCEPTANCE_CONFLICT')
        return dependencies

    def read_analysis_receipts(self, actor, project_id, stage_id, attempt_id):
        with self._summary_boundary(actor, project_id):
            repository = self._read_repository(actor, project_id, stage_id)
            attempt = self._analysis_attempt(repository, attempt_id)
            if not isinstance(attempt, FragmentAnalysisAttempt):
                raise AnalysisError('ANALYSIS_INVALID')
            dependencies = self._summary_dependencies(repository, attempt.prepared)
            self._require_summary_current(repository, dependencies)
            receipts = read_runs(self, repository, attempt)[0]
            require_fragment_execution_identity(dependencies, receipts)
            return receipts

    def _fragment_progress(self, actor, project_id, stage_id, attempt_id, principal):
        repository = self._read_repository(actor, project_id, stage_id)
        attempt = self._analysis_attempt(repository, attempt_id)
        if attempt.principal != principal:
            raise AnalysisError('ANALYSIS_PRINCIPAL_MISMATCH')
        for accepted, record in self._analysis_accepted_history(repository, attempt.source_key):
            if record['attempt_id'] == attempt_id:
                item, _ = self._verified_summary_by_id(repository, accepted.summary_id)
                self._require_summary_current(repository, item.dependencies)
                return attempt, (), None, item.summary
        receipts, active = read_runs(self, repository, attempt)
        return attempt, receipts, active, None

    def claim_fragment_dispatch(self, actor, project_id, stage_id, attempt_id, principal, *, cancel_requested=None,
                                model_identity=None):
        with self._analysis_repository(actor, project_id, stage_id) as repository:
            expected_head = repository.head()
            attempt = self._analysis_attempt(repository, attempt_id)
            if attempt.principal != principal:
                raise AnalysisError('ANALYSIS_PRINCIPAL_MISMATCH')
            receipts, active = read_runs(self, repository, attempt)
            if active is not None:
                return active[0], False
            if attempt.cancel_requested:
                raise AnalysisError('ANALYSIS_CANCELED')
            self._cancel_if_requested(cancel_requested)
            self._analysis_deadline(attempt.deadline_at)
            dependencies = self._fragment_current(repository, attempt, model_identity=model_identity)
            require_fragment_execution_identity(dependencies, receipts)
            if len(receipts) >= attempt.budget.max_starts:
                raise AnalysisError('ANALYSIS_INPUT_LIMIT')
            ceiling = attempt.budget.max_total_tokens
            if ceiling is not None:
                usages = [receipt.result.usage for receipt in receipts]
                if any(usage is None or usage.source != 'provider_reported' or usage.total_tokens is None for usage in usages):
                    raise AnalysisError('ANALYSIS_BUDGET_UNKNOWN')
                if sum(usage.total_tokens for usage in usages) >= ceiling:
                    raise AnalysisError('ANALYSIS_BUDGET_EXHAUSTED')
            request = child_request(attempt, len(receipts), receipts)
            if escaped_task_size(decode_json(request.input_json.encode('utf-8'))) > MAX_TASK_BYTES:
                raise AnalysisError('ANALYSIS_INPUT_LIMIT')
            prefix = f'analysis_attempts/{attempt_id}'
            intent = self._analysis_envelope(repository, prefix + '/intent.json', 'intent')
            self._append_fragment(repository, attempt_id, 'fragment_request',
                                  {'intent_hash': content_hash(intent), 'request': request},
                                  run_prefix(attempt, request.client_run_key) + '/request.json',
                                  expected_head=expected_head)
            return request, True

    def record_fragment_observation(self, actor, project_id, stage_id, attempt_id, principal, request, snapshot):
        with self._analysis_repository(actor, project_id, stage_id, observation=True) as repository:
            expected_head = repository.head()
            attempt, receipts, active = read_observation_material(self, repository, attempt_id, principal)
            if active is None or active[0] != request:
                if any(row.request == request and row.snapshot == snapshot for row in receipts):
                    return
                raise AnalysisError('ANALYSIS_RESULT_INVALID')
            if active[1] == snapshot:
                return
            prefix = run_prefix(attempt, request.client_run_key) + '/observations'
            count = len(repository.list_files(prefix))
            if isinstance(snapshot, FragmentRunError):
                kind, settled = 'error', snapshot.rejected
            else:
                contract_for_request(request).validate_snapshot(request, snapshot)
                kind, settled = 'snapshot', execution_is_settled(snapshot)
            observed_fact(active[1], snapshot)
            if count >= 16 and not settled:
                return
            if count >= 17:
                raise AnalysisError('ANALYSIS_OBSERVATION_LIMIT')
            self._append_fragment(repository, attempt_id, 'fragment_observation',
                                  {'request_hash': content_hash(request), kind: snapshot},
                                  prefix + f'/{count + 1:08d}.json', expected_head=expected_head)

    def record_fragment_receipt(self, actor, project_id, stage_id, attempt_id, principal, request, snapshot, result):
        with self._analysis_repository(actor, project_id, stage_id, observation=True) as repository:
            expected_head = repository.head()
            attempt = self._analysis_attempt(repository, attempt_id)
            if attempt.principal != principal:
                raise AnalysisError('ANALYSIS_PRINCIPAL_MISMATCH')
            receipts, active = read_runs(self, repository, attempt)
            receipt = FragmentReceipt(request, snapshot, result)
            if any(row == receipt for row in receipts):
                return
            if (active is None or active[0] != request or isinstance(active[1], FragmentRunError)
                    or active[1] is not None and active[1].run_id != snapshot.run_id):
                raise AnalysisError('ANALYSIS_RESULT_INVALID')
            output = contract_for_request(request).validate_result_envelope(request, snapshot, result)
            if request.client_run_key != attempt.plan.merge_key:
                validate_fragment_claims(attempt.plan, request.client_run_key, output)
            self._append_fragment(repository, attempt_id, 'fragment_receipt', receipt,
                                  run_prefix(attempt, request.client_run_key) + '/receipt.json',
                                  expected_head=expected_head)

    def accept_fragment_analysis(self, actor, project_id, stage_id, attempt_id, principal, *, cancel_requested=None,
                                 model_identity=None):
        with self._analysis_repository(actor, project_id, stage_id) as repository:
            expected_head = repository.head()
            attempt = self._analysis_attempt(repository, attempt_id)
            if attempt.principal != principal:
                raise AnalysisError('ANALYSIS_PRINCIPAL_MISMATCH')
            for accepted, record in self._analysis_accepted_history(repository, attempt.source_key):
                if record['attempt_id'] == attempt_id:
                    item, _ = self._verified_summary_by_id(repository, accepted.summary_id)
                    self._require_summary_current(repository, item.dependencies, model_identity=model_identity)
                    return item.summary
            if attempt.cancel_requested:
                raise AnalysisError('ANALYSIS_CANCELED')
            self._cancel_if_requested(cancel_requested)
            self._analysis_deadline(attempt.deadline_at)
            dependencies = self._fragment_current(repository, attempt, model_identity=model_identity)
            receipts, active = read_runs(self, repository, attempt)
            if active is not None or len(receipts) != len(attempt.plan.fragments) + 1:
                raise AnalysisError('ANALYSIS_RESULT_INVALID')
            require_fragment_execution_identity(dependencies, receipts)
            claims = tuple(claim for row in receipts[:-1] for claim in validate_fragment_claims(
                attempt.plan, row.request.client_run_key, decode_json(row.result.content_json.encode()),
            ))
            projection = assemble_summary_projection(attempt.plan, claims, decode_json(receipts[-1].result.content_json.encode()))
            accepted = FragmentAcceptedSummary(
                str(uuid.uuid5(uuid.UUID(attempt_id), 'accepted')), attempt.prepared.expected_revision + 1,
                attempt.prepared.target_capture_id, attempt.prepared.source_hash, attempt.prepared.input_hash,
                attempt.plan.plan_digest, projection.candidate, projection.projection_sha256,
                projection.projection_schema_sha256, projection.inherited_lineage, receipts[:-1], receipts[-1].result,
            )
            key_hash = content_hash(attempt.source_key)
            envelope = self._analysis_event(attempt_id, 'accepted', {'summary': accepted})
            envelope.update(schema_version=3, source_key_hash=key_hash, revision=accepted.revision)
            record_id = str(uuid.uuid5(uuid.UUID(stage_id), f'accepted:{key_hash}:{accepted.revision:08d}'))
            self._commit_analysis_event(repository, record_id, 'accepted_summaries',
                                        f'accepted_summaries/{key_hash}/{accepted.revision:08d}.json', envelope,
                                        expected_head=expected_head)
            return accepted
