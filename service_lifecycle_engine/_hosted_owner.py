"""Serialized owner policy; transport and hosting are separate capabilities."""
from collections import OrderedDict
from dataclasses import replace
from threading import RLock
from uuid import uuid4

from ._owned_cleanup import raise_failures
from ._owned_values import LaunchSpec, ScopeStateError
from ._ownership import WorkloadScope
from ._owner_policy_values import (
    Generation, OwnerHostOffer, OwnerNamespace, OwnerReceipt, RegisteredWorkloadPlan, RequestRecord,
    finite, parse_request, positive, text,
)


class HostedServiceOwner:
    def __init__(self, namespace, principal, plans, receipt_capacity, clock, cleanup_seconds):
        if (not isinstance(namespace, OwnerNamespace) or not text(principal)
                or type(receipt_capacity) is not int or receipt_capacity < 1
                or not callable(clock) or not positive(cleanup_seconds)):
            raise ValueError("Invalid owner policy configuration")
        registered = dict(plans)
        if not registered or any(
            not text(name) or not isinstance(plan, RegisteredWorkloadPlan)
            for name, plan in registered.items()
        ):
            raise ValueError("Owner requires registered workload plans")
        self._namespace, self._principal, self._plans = namespace, principal, registered
        self._capacity, self._clock, self._cleanup_seconds = receipt_capacity, clock, cleanup_seconds
        self._lock = RLock()
        self._busy = self._closed = False
        self._high_water = 0
        self._receipts = OrderedDict()
        self._generations = {}
        self._now()

    def _now(self):
        now = self._clock()
        if not finite(now):
            raise ValueError("Owner clock must return finite monotonic time")
        return now

    def peek_next_sequence(self):
        if not self._lock.acquire(blocking=False):
            return OwnerHostOffer(False, "owner_busy", None)
        try:
            if self._closed:
                return OwnerHostOffer(False, "owner_closed", None)
            if self._busy:
                return OwnerHostOffer(False, "owner_busy", None)
            return OwnerHostOffer(True, "ok", self._high_water + 1)
        finally:
            self._lock.release()

    @staticmethod
    def _refuse(reason):
        return OwnerReceipt(False, "unknown", None, reason)

    def dispatch(self, request_mapping, *, peer_principal):
        with self._lock:
            if self._closed:
                return self._refuse("owner_closed")
            if not text(peer_principal) or peer_principal != self._principal:
                return self._refuse("principal_mismatch")
            parsed = parse_request(request_mapping)
            if parsed is None:
                return self._refuse("invalid_request")
            request, identity = parsed
            if any(request[name] != getattr(self._namespace, name)
                   for name in ("workspace_key", "instance_key", "epoch_id")):
                return self._refuse("namespace_mismatch")
            sequence = request["sequence"]
            existing = self._receipts.get(sequence)
            if existing is not None:
                return (existing.receipt if existing.identity == identity
                        else self._refuse("request_conflict"))
            if sequence <= self._high_water:
                return self._refuse("receipt_evicted")
            if sequence != self._high_water + 1:
                return self._refuse("sequence_gap")
            if self._busy:
                return self._refuse("owner_busy")
            plan = self._plans.get(request["service_name"])
            if plan is None or request["plan_digest"] != plan.plan_digest:
                return self._refuse("unknown_plan")
            now = self._now()
            if request["deadline"] > now + plan.limits[request["operation"]]:
                return self._refuse("deadline_limit")
            if len(self._receipts) >= self._capacity:
                removable = next((key for key, item in self._receipts.items()
                                  if not item.pending), None)
                if removable is None:
                    return self._refuse("receipt_capacity")
                del self._receipts[removable]
            record = RequestRecord(identity, OwnerReceipt(True, "unknown", None, "in_progress"))
            self._receipts[sequence] = record
            self._high_water = sequence
            self._busy = True
            previous = self._generations.get(request["service_name"])
            previous_receipt = previous.receipt if previous is not None else None
            try:
                if request["deadline"] <= now:
                    record.receipt = self._refuse("deadline")
                else:
                    record.receipt = self._execute(request, plan)
                return record.receipt
            except BaseException as error:
                generation = self._generations.get(request["service_name"])
                changed = generation is not None and (
                    generation is not previous or generation.receipt is not previous_receipt)
                if changed and generation.receipt.state in ("unknown", "aborted"):
                    record.receipt = generation.receipt
                else:
                    affected = generation is not None and (
                        request["operation"] != "start" or generation is not previous)
                    record.receipt = OwnerReceipt(
                        True, "unknown", generation.identity if affected else None,
                        "dispatch_failed", False, errors=(type(error).__name__,))
                    if affected:
                        generation.receipt = record.receipt
                if not isinstance(error, Exception):
                    raise
                return record.receipt
            finally:
                record.pending = False
                self._busy = False

    def _execute(self, request, plan):
        service = request["service_name"]
        generation = self._generations.get(service)
        if request["operation"] == "start":
            if generation is not None and not (
                    generation.closed and generation.receipt.cleanup_complete is True):
                return self._refuse("generation_live" if generation.receipt.state == "ready"
                                    else "generation_uncertain")
            return self._start(service, request["deadline"], plan)
        if generation is None or request["generation_id"] != generation.identity:
            return self._refuse("generation_mismatch")
        if request["operation"] == "status":
            return self._status(generation, request["deadline"])
        if generation.receipt.state == "stopped":
            return replace(generation.receipt, reason="already_stopped")
        if generation.receipt.state != "ready":
            return self._refuse("generation_uncertain")
        return self._stop(generation, request["deadline"])

    def _check_deadline(self, deadline):
        if self._now() >= deadline:
            raise TimeoutError("operation deadline")

    def _start(self, service, deadline, plan):
        identity = uuid4().hex
        generation = Generation(identity, OwnerReceipt(True, "starting", identity, "starting"))
        self._generations[service] = generation
        try:
            spec = plan.build_launch_spec(identity)
            if not isinstance(spec, LaunchSpec) or spec.stop is None or spec.console_role != "worker":
                generation.closed = True
                generation.receipt = OwnerReceipt(
                    False, "aborted", identity, "unsupported_stop_protocol", False,
                    cleanup_complete=True)
                return generation.receipt
            self._check_deadline(deadline)
            generation.open_attempted = True
            generation.scope = WorkloadScope.open()
            self._check_deadline(deadline)
            generation.root = generation.scope.launch(spec)
            generation.scope.seal()
            self._check_deadline(deadline)
            if plan.readiness(generation.root, deadline) is not True:
                raise ValueError("readiness refused")
            self._check_deadline(deadline)
            observed = generation.root.poll()
            snapshot = generation.scope.snapshot(deadline=deadline, phase="observe")
            self._check_deadline(deadline)
            if (observed.state != "running" or not snapshot.complete
                    or snapshot.state != "complete-nonempty"):
                raise ValueError("readiness ownership unknown")
            generation.receipt = OwnerReceipt(True, "ready", identity, "ready")
        except BaseException as error:
            self._fail(generation, "startup_failed", error)
            if not isinstance(error, Exception):
                raise
        return generation.receipt

    def _status(self, generation, deadline):
        if generation.receipt.state != "ready":
            return generation.receipt
        try:
            observed = generation.root.poll()
            snapshot = generation.scope.snapshot(deadline=deadline, phase="observe")
            self._check_deadline(deadline)
            if (observed.state != "running" or not snapshot.complete
                    or snapshot.state != "complete-nonempty"):
                generation.receipt = OwnerReceipt(
                    True, "unknown", generation.identity, "observation_unknown", False,
                    errors=tuple(observed.errors) + tuple(snapshot.errors))
        except BaseException as error:
            generation.receipt = OwnerReceipt(
                True, "unknown", generation.identity, "observation_unknown", False,
                errors=(type(error).__name__,))
            if not isinstance(error, Exception):
                raise
        return generation.receipt

    def _stop(self, generation, deadline):
        try:
            requested = generation.root.request_stop("owner_stop", deadline=deadline)
            if requested.state not in ("requested", "already-exited"):
                raise ValueError("stop delivery unknown")
            self._check_deadline(deadline)
            observed = generation.root.wait(deadline)
            self._check_deadline(deadline)
            if observed.state != "exited" or observed.exit is None or observed.exit.code != 0:
                raise ValueError("original root did not exit normally")
            verdict = generation.scope.normal_result(generation.root, deadline=deadline)
            self._check_deadline(deadline)
            if not verdict.normal:
                raise ValueError("owned scope did not complete normally")
            generation.scope.close()
            generation.closed = True
            self._check_deadline(deadline)
            generation.receipt = OwnerReceipt(
                True, "stopped", generation.identity, "stop_file", True, False, True)
        except BaseException as error:
            self._fail(generation, "stop_failed", error)
            if not isinstance(error, Exception):
                raise
        return generation.receipt

    def _fail(self, generation, reason, error):
        errors = list(generation.receipt.errors) + [type(error).__name__]
        release_errors = []
        complete = not generation.open_attempted
        forced = generation.receipt.forced
        if generation.scope is not None and not generation.closed:
            try:
                cleanup = generation.scope.abort(reason, deadline=self._now() + self._cleanup_seconds)
                complete, forced = cleanup.cleanup_complete, forced or cleanup.requested
                errors.extend(cleanup.errors)
            except BaseException as cleanup_error:
                complete = False
                errors.append(type(cleanup_error).__name__)
                release_errors.append(cleanup_error)
            try:
                generation.scope.close()
                generation.closed = True
            except BaseException as close_error:
                complete = False
                errors.append(type(close_error).__name__)
                release_errors.append(close_error)
        elif generation.closed:
            complete = generation.receipt.cleanup_complete is True
        else:
            generation.closed = not generation.open_attempted
        generation.receipt = OwnerReceipt(
            True, "aborted", generation.identity, reason, False, forced, complete,
            tuple(dict.fromkeys(errors)),
        )
        if release_errors:
            raise_failures("Owner failure and cleanup errors", [error, *release_errors])

    def close(self, *, deadline):
        with self._lock:
            if not finite(deadline):
                raise ValueError("Cleanup requires a finite deadline")
            if self._busy:
                raise ScopeStateError("Owner dispatch is active")
            self._closed = True
            cleanup_deadline = min(deadline, self._now() + self._cleanup_seconds)
            results = []
            release_errors = []
            for generation in self._generations.values():
                if generation.scope is not None and not generation.closed:
                    errors = list(generation.receipt.errors)
                    forced, complete = generation.receipt.forced, False
                    try:
                        cleanup = generation.scope.abort("owner_closed", deadline=cleanup_deadline)
                        forced = forced or cleanup.requested
                        complete = cleanup.cleanup_complete
                        errors.extend(cleanup.errors)
                    except BaseException as error:
                        errors.append(type(error).__name__)
                        release_errors.append(error)
                    try:
                        generation.scope.close()
                        generation.closed = True
                    except BaseException as error:
                        complete = False
                        errors.append(type(error).__name__)
                        release_errors.append(error)
                    generation.receipt = OwnerReceipt(
                        True, "aborted", generation.identity, "owner_closed", False,
                        forced, complete, tuple(dict.fromkeys(errors)),
                    )
                results.append(generation.receipt)
            raise_failures("Owner close errors", release_errors)
            return tuple(results)
