# Python 3.14 Windows Qualification

## Version Selection

As of 2027-01-01, prefer **CPython 3.14.11, Windows x64** for new isolated
Windows development environments, within the qualification scope below.

- Django remains **6.0.7**. Django 6.0 officially supports Python 3.12, 3.13 and
  3.14; the latest Python release is not automatically a supported Django target.
- `ai-base-runtime==0.1.1.dev12` requires Python **>=3.13**. Its immutable wheel,
  package-file manifest and the repository's dependency pins are unchanged.
- Python **3.15.3** was the newest stable release at this check, but is outside
  Django 6.0's documented compatibility table. This change does not upgrade Django
  or claim Python 3.15 support.
- The existing released-dev12 environment on Python **3.13.7** and the separate
  private Python 3.13.10 lane retain their original evidence and scope. Do not
  reinterpret their pinned qualifications as Python 3.14 results.

The dependency minimum remains 3.13; the preferred new development candidate is
3.14.11. No existing service, data directory, scheduler or system interpreter was
migrated or activated by this qualification.

## Qualified Local Environment

Artifact root: `D:/AIGC/scrum-dashboard-python314-20270101-01`.

| Item | Path relative to the artifact root |
| --- | --- |
| Official CPython base | `extracted/python-nuget/tools/python.exe` |
| Qualified application environment | `venv-python314-r2/Scripts/python.exe` |
| Exact wheel inventory | `inputs/wheelhouse-lock.json` |
| Installation inputs | `inputs/install-python314-r2.json` |
| Installation receipt | `evidence/install-python314-r2.json` |
| Consumer results | `evidence/consumer-validation.json` |
| Qualification summary | `evidence/qualification-summary.json` |

The official NuGet `python` 3.14.11 package was checked against the NuGet catalog's
SHA512 and size. `python.exe` and `python314.dll` had valid Python Software
Foundation Authenticode signatures. `evidence/python-package.json` and
`evidence/python-identity.json` retain the source, exact version and hashes.
The package was extracted side by side; no system Python installer, registry
association or persistent PATH change was used.

The wheelhouse contains 85 distributions at the original versions: 74 unchanged
universal wheels, nine compatible downloaded native wheels, and two locally built
native wheels. Build-only setuptools/wheel artifacts are kept out of this runtime
wheelhouse; the dedicated build environment is separate.

`rcssmin==1.3.0` and `rjsmin==1.3.0` lacked published Windows CPython 3.14 wheels.
Their PyPI sdists were hash-verified and explicitly approved for offline source
builds. `SETUP_CEXT_REQUIRED=1` prohibited a silent pure-Python fallback. The
resulting `cp314-cp314-win_amd64` wheels and installed `.pyd` modules were verified,
including actual CSS/JavaScript minification. Their source SHA256 values are:

- rcssmin: `ff15a3890eb350f1aa9ec34998f914c4e2fb13f949496f7c25e807578281adcf`
- rjsmin: `7c2ef57d55e2d76db0c0d0f7399c6c5efde995c677b190ba30fb94019f94a07e`

Use the qualified interpreter explicitly, from the repository root:

```powershell
$artifacts = 'D:/AIGC/scrum-dashboard-python314-20270101-01'
$reportingPython = Join-Path $artifacts 'venv-python314-r2/Scripts/python.exe'
& $reportingPython -I -B -c "import sys; assert sys.version_info[:3] == (3, 14, 11); print(sys.version)"
& $reportingPython -I -B scripts/validation/run_report_authoring_tests.py --django-check
```

To qualify another installation, use the existing
[`windows_install_smoke.py`](../../scripts/validation/windows_install_smoke.py)
entry with a **new** owned root/environment/output and an exact wheelhouse lock.
Use the same 3.14.11 base interpreter for the controller and bootstrap. Recreate
inputs for that root; do not rerun the retained inputs against their existing venv,
copy a Python 3.13 venv, reuse CPython-specific 3.13 wheels, or overwrite receipts.
The installer installs the verified runtime wheel by file path before requirements
and enforces offline resolution, private configuration, provenance and source
stability. A requirements-only installation is not equivalent.

## Verification Results

All listed final checks passed without skipped tests. Host and nonhost consumers
ran in separate no-dotenv processes; external provider/model traffic was not used.

| Check | Result | Evidence under the artifact root |
| --- | --- | --- |
| Installer regression, Python 3.13.7 | 40 passed | `evidence/installer-green-313.xml` |
| Installer regression, Python 3.14.11 | 40 passed | `evidence/installer-green-314.xml` |
| Fresh offline installation, admission and real host | 19 passed | `evidence/install-python314-r2.json` |
| Isolated Django system check | PASS | `evidence/django-check-receipt.json` |
| Installed runtime summary/report consumers | 2 passed | `evidence/runtime-consumers.xml` |
| Exit inventory, entry and resource boundaries | 69 passed | `evidence/exit-boundaries.xml` |
| Workbench actions and report exports | 21 passed | `evidence/nonhost-consumers.xml` |
| Native minifier execution | PASS | `evidence/native-minifier-probe.json` |

The real host returned 200 for `/`, `/ai/` and its actual JavaScript/CSS assets,
then exited normally with code 0 and no forced cleanup. Summary/report tests used
scripted loopback endpoints and real synthetic data-Git persistence. The existing
3.13.7 environment's interpreter and distribution RECORD identities were unchanged.

This is **not** the Full Local Gate, ordinary-entry F1/manual Ctrl+C acceptance,
full-week, full native conformance, browser, performance or production qualification.
Those release-specific guards, receipts and pending work remain unchanged. In
particular, this result does not promote a different runtime package or prove the
root cause of an earlier native crash was fixed.

## Failures And Narrow Tooling Fix

Earlier failures remain in the artifact root; final passes do not erase them:

- The preparation helper initially counted vendored setuptools metadata as separate
  wheel identities. It now reads top-level wheel metadata and excludes unselected
  build-only tools; no product dependency version changed.
- Compiler discovery first lacked `ProgramFiles`, then `ProgramData`/`ALLUSERSPROFILE`
  in the private builder environment. A read-only `vswhere` comparison isolated the
  missing environment metadata. The existing compiler was not replaced; successful
  native builds are recorded in `evidence/native-wheel-build-r3.json`.
- The first V1 run passed installation/admission and 18 tests, but its real host
  fixture failed private-console allocation. The installer omitted the already
  supported `--owned-console-actor` test entry. The same environment's real host
  passed with that entry; the installer now uses it. No native ownership or cleanup
  guard was relaxed.
- The installer test fixture assumed `python313.zip`. It now follows the controller's
  actual minor version, with an additional negative case rejecting another stdlib
  version. The causal run recorded three failures and 36 passes in
  `evidence/installer-red.xml`, before both 40-case interpreter regressions passed.

The final installation and consumer runs used stable execution inputs. Subsequent
README/qualification-document edits do not change executed code, fixtures,
dependencies or environment, so they do not invalidate those results.

## Official References

- [Python 3.14.11 release](https://www.python.org/downloads/release/python-31411/)
- [Python downloads and release status](https://www.python.org/downloads/)
- [Django 6.0 Python compatibility](https://docs.djangoproject.com/en/6.0/faq/install/)
- [Official Python Windows NuGet packages](https://docs.python.org/3.14/using/windows.html#the-nuget-org-packages)
