# Node Toolchain

## Current Windows Baseline

- Project Node: **26.13.1**. Both frontend package roots declare this exact
  `engines.node` value and retain their committed dependency lockfiles.
- Python: **3.13 or later**, subject to the selected runtime qualification.
  Use the interpreter in [reporting delivery](reporting-delivery.md), not the
  retained legacy `.venv`.
- The JQL loader admits only `provider_sync/out/_jql/manifest.json`'s
  `node_tested` value. It still checks bundle/license hashes and uses the bounded
  Windows process runner. A different Node executable is not a fallback.
- Python Playwright owns its bundled driver runtime. That internal executable
  is not the project's Node executable and must not be substituted for JQL.

These are Windows development/validation instructions. They do not qualify the
deferred Linux or container deployment lanes, restart a service, or authorize
access to real providers and models.

## Install And Build

Run from the checkout being prepared. Each checkout installs its own ignored
`node_modules`; do not copy another checkout's dependencies or credentials.
The standard npm cache may be reused.

```powershell
node --version
npm --version
npm --prefix ui_web/frontend ci --engine-strict --no-audit --no-fund
npm --prefix ui_web/editor_build ci --engine-strict --no-audit --no-fund
npm --prefix ui_web/frontend run build
& $PY -I scripts/validation/build_report_editor_vendor.py
npm --prefix ui_web/frontend run check
& $PY -I -m pip check
```

The builds regenerate the asset manifests that bind the package manifests,
lockfiles and first-party editor inputs. Do not hand-edit generated manifests
or bundles. An npm lifecycle-script warning is not approval to enable scripts
globally; the actual build and its hash checks must succeed.

## Qualify JQL

Before a new Node version is admitted, validate the retained artifact using the
production parser and Windows process limits:

```powershell
& $PY -I scripts/validation/qualify_jql_runtime.py --version 26.13.1 --output <new-receipt.json>
```

This checks real filter/function extraction, malformed input, a wrong runtime
version, and tampered bundle/license bytes on a private candidate. It does not
alter the current manifest. Add `--write` only for an approved runtime change;
the tool then updates `node_tested` after all checks pass. `--output` requires a
new file in an existing owned directory.

Qualification retains the exact parser bundle, licenses and donor build
provenance. It is not a parser rebuild or a dependency-version upgrade.
Historical source-import records, including
`openspec/changes/archive/2026-12-31-add-provider-neutral-project-reporting/provider-capture-source.json`,
remain unchanged; their Node 22.18.0 field describes the original import.

The production regression is `provider_sync/tests/test_jql_runtime.py`; the
qualifier's write/refusal checks are in
`scripts/tests/test_jql_runtime_qualification.py`. Run them through the isolated
no-dotenv entry before capture integration tests.

## Test Language Isolation

`ui_web/tests/conftest.py` starts each UI test in the configured Django language
and restores the previous language afterward. A language-changing client
request must not influence a later test. Tests that intentionally assert another
language still use Django's `translation.override`.

The regression deliberately leaves a different language active in one case and
checks the next case's starting language. Also run the language POST in
`test_report_query_views.py` immediately before `test_report_history_template.py`;
changing test order is not a substitute for isolation.
