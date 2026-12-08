# Supplemental linked-item grants

## Shipped boundary

Project Management owns durable permission for **one observed Jira stable item
linked from one captured parent**, scoped to the project, stage, owner and captured
source identity. A link is not permission by itself. Wildcards, URLs, display keys,
attachment IDs and unobserved targets are rejected. HSD supplemental grants remain
unqualified and are rejected before credential or provider access.

This capability records authority only. It does **not** capture dependencies,
download attachment bodies, expand stage membership, expose a supplemental evidence
read API, or admit any body into `metrics.project_summary@3`. Provider/archive
dependency transport and future model-profile eligibility remain separate work.

## Public owner API

Import from `project_management.app.api.supplemental_inputs`:

- `SupplementalInputService(project_api, archive)`.
- `LinkedItemGrantRequest(request_id, evidence_capture_id, parent_stable_id,
  target_stable_id)`.
- `grant_linked_item(actor, project_id, stage_id, request,
  expected_project_revision=...)` returns an immutable `InputGrant`.
- `revoke(actor, project_id, grant_id, request_id=..., expected_revision=...,
  expected_project_revision=...)` returns the revoked revision.
- `history(actor, project_id, grant_id)` returns immutable revisions in order.
- `require_current_dependency(actor, project_id, stage_id, grant_id=...,
  expected_revision=..., parent_source_key=..., target_stable_id=...)` implements
  `InputGrantAuthority`: success returns `None`; denial raises `ProjectError`.

The current-authority method checks the exact source key, current owner, revision,
stage and current profile/endpoint eligibility without selecting credentials.
It does not prove live provider permission or today's parent relation. Future
capture consumers must verify those through their own retained provider lease.
`DependencyRead` and `DependencyEvidence` are value contracts for that next slice,
not an implemented transport or evidence-read service.

Source fields are derived from the owned retained capture, never caller URLs or
principals. Current authority and append-only revision records share the Project
revision/CAS transaction with `input_granted` / `input_revoked` audit events.
An audit failure rolls back the command, authority transition and project revision.
The same project/request key with different payload or expected revisions raises
`INPUT_GRANT_REVISION_CONFLICT`. Exact replay is owner-gated and returns **current**
authority, including revoked state; replay creates no audit or revision.
There is no renewal/regrant operation. A new request cannot reactivate a revoked
parent/target relation.

## Trusted local command

`project_inputs` uses the real PM container composition by default and derives
`ProjectActor('local_operator')`. It is not a multi-user authentication interface.
Use the existing isolated archive root and its exact configured Git author identity.
No token, URL, actor override, recursive option or alternate provider is accepted.

```text
manage.py project_inputs grant-linked-item --project-id PROJECT --stage-id STAGE
  --request-id REQUEST --evidence-capture-id CAPTURE --parent-id 101 --target-id 201
  --expected-project-revision REVISION

manage.py project_inputs revoke --project-id PROJECT --grant-id GRANT
  --request-id REQUEST --expected-revision GRANT_REVISION
  --expected-project-revision PROJECT_REVISION
```

Each example is one command, wrapped here for readability. Supply the observed
durable `Project.revision`; grant revisions are returned by the API/command.
Successful mutations increment the project revision once. Keep the original
request and revisions when retrying an uncertain result. Output uses the redacted
`{schema_version: 1, result, error}` envelope, consistent with `project_lists`.

Migration `0006_project_input_grants` registers the two PM tables. Validation applies
it only in isolated test databases; this increment does not authorize migration of
an existing user database or activation of real provider/model access.

## Evidence and remaining work

Focused implementation tests are `project_management/tests/test_input_grants.py`
and `test_input_grant_schema.py`; frozen E1/E6 acceptance is in
`test_supplemental_input_proposal.py`. Current outcome and any release/gate blocker
belong to the [sole task frontier](../../changes/add-provider-neutral-project-reporting/tasks.md).
The [approved contract](../../changes/add-provider-neutral-project-reporting/supplemental-input-approval.md)
records future capture/read requirements, not additional shipped capabilities.
