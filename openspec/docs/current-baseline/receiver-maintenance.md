# Receiver binding and explicit maintenance

Both `serve` and local task execution acquire the same non-reentrant binding lock
before the installed runtime factory can initialize or recover retained work.
The binding records canonical state-root, receiver and registered-profile digests,
an epoch and a lifecycle generation. It is `active_dirty` before initialization.
Normal stop without a verified maintenance drain leaves it dirty.

Receiver identity uses validated nonsecret provider, model and base URL. A changed
URL with identical provider/model labels is still a change. URL userinfo, query and
fragment are rejected. API keys are not part of the fingerprint. This is explicit
installation-admin trust, not endpoint allowlisting or proof of tenant identity:
key rotation at the same endpoint can change a tenant.

## Bound stores

Use the existing ordinary-host maintenance drain:

```text
manage.py serve --host 127.0.0.1 --port OWNED_PORT
  --stop-file ABSOLUTE_OWNED_STOP_FILE --drain-timeout-seconds N
```

Keep the original receiver configuration until drain and confirmed stop finish.
HTTP admission/listener/channels, project producers and runtime work are all
included. Public runtime inventory must show no task/chat IDs, admissions,
pending cleanup or exposed IDs. The runtime must then actually finish with a
completed, flushed stop and no unclosed resources. Only this sequence yields
`safe_transition`; the next start consumes it by writing dirty state first.
Timeout, body/startup/stop failure, outstanding exposure or a missing proof does
not authorize a changed receiver/profile. No database transaction spans model IO.

## Previously unbound stores

A nonempty store without `receiver-binding.json` is not fresh. Ordinary and local
startup refuse it before the factory. Never delete/reset the store, choose another
root, fabricate a new request key or generate prior identity from current settings
to bypass this refusal.

`receiver_maintenance enroll` requires two **independently preserved, trusted prior
owner receipts**, pinned by their raw-file SHA256, plus an independent stopped-store
backup. Hashes prove consistency/integrity, not authenticity or historical truth.
The operator must establish the receipts' original provenance and stop all old
owners. If that provenance or the prior receiver is unknown, enrollment is blocked.
The command does not create/backfill receipts from the current configuration.

Prior-launch receipt (schema 1, kind `metrics.receiver.prior-launch`) has exactly:

- `app_id: "metrics"`, a UUID `launch_id`, and the original installed `runtime_version`;
- `root_sha256`: the existing canonical root digest used by the binding;
- `receiver_sha256` and `profiles_sha256`: the prior owner's nonsecret identity and
  exact registered profile catalogue digests;
- `profiles`: the exact list of `{id, version, definition_sha256}` entries.

Prior-stop receipt (schema 1, kind `metrics.receiver.prior-stop`) has exactly:

- the same `launch_id`, `launch_sha256` linking the pinned prior-launch bytes,
  and `root_sha256`;
- `stop_result`: all fields of the admitted public `StopResult`; `completed` and
  `persistent_state_flushed` must be true, `timed_out` false, with no unclosed
  resources or error codes. Unfinished retained execution IDs are not drain proof;
- `inventory`: every stopped SDK file as a relative-path mapping to
  `{bytes, sha256}`. The binding lock/binding/enrollment control files are excluded.

The current declared receiver is compared with the preserved prior identity, not
assumed to be it. Prior profile definitions are loaded by their exact immutable
versions/digests; missing definitions or changed catalogue membership refuse.
The runtime release must match the admitted candidate; this is not an AIB upgrade.
Both live and backup file inventories must match the pinned stop receipt.
Symlinks/junctions, overlapping roots and hardlinked live/backup files are rejected.
Receipts are bounded to128KiB; inventories to256 files and512MiB, with no truncation.

```text
manage.py receiver_maintenance enroll
  --prior-launch ABSOLUTE_LAUNCH_JSON --prior-launch-sha256 LAUNCH_SHA256
  --prior-stop ABSOLUTE_STOP_JSON --prior-stop-sha256 STOP_SHA256
  --backup-root ABSOLUTE_INDEPENDENT_BACKUP
```

This command holds the binding lock, writes only `active_dirty` binding and a
host-owned `receiver-enrollment.json` provenance receipt, and **does not start the
runtime or recover work**. It does not authorize profile/receiver changes.
Existing bindings are not overwritten. Preserve the input receipts and backup.
An uncertain partial enrollment must be diagnosed, not retried with a reset root.

## Drain under the actual prior catalogue

After enrollment, current default4 must not initialize a prior3 store directly.
Restore the known prior receiver configuration and use its pinned launch receipt:

```text
manage.py receiver_maintenance drain
  --prior-launch ABSOLUTE_LAUNCH_JSON --prior-launch-sha256 LAUNCH_SHA256
  --timeout-seconds N
```

This opens the original catalogue through the guard in the same store/App ID.
Automatic recovery can therefore use only that original bound receiver. The command
pauses admission and uses existing public inventory/drain/stop operations. It has
no HTTP listener, report worker, custom RPC or new task submission path.
`N` is positive and at most600; startup and stop retain their existing limits.
Unknown exposures block transition and are not resolved by a timeout.
After successful flushed stop, the receipt state is `safe_transition`; the ordinary
current host may then consume that transition. Old keys, inputs and result bytes
are not rewritten. Rollback also requires drain/stop and supported exact definitions.

Local commands conflict with a resident owner rather than opening a second store.
Output is schema1 `{result,error}` with redacted codes, not source bodies or keys.
No actual user-store adoption, live-model qualification or deployment approval is
implied by the repository's owned synthetic runtime witnesses.
