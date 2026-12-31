# Shell Execution Policy

Use the shell the current tool actually runs. Windows does not imply PowerShell: this client may
provide Git Bash. Do not mix shell syntaxes or use another shell to evade a denied action.

- Use direct, quoted commands and the task's selected interpreter. Reporting/UI/project-management
  validation resolves through [reporting validation](../../docs/development/reporting-delivery.md);
  ambient Python or the retained legacy `.venv` is not a substitute.
- Static/read-only review does not permit importing candidate modules as a side effect. When a
  specific interpreter inspection is authorized, isolate it and prevent bytecode writes as required
  by that lane. Pure JSON/XML/hash inspection should not import application code.
- Never print credentials, cookies or authorization headers. A tool refusal is not a failed
  network call; diagnose the actual boundary rather than trying another tool or account.
- Preserve owned process/port/interpreter isolation. Do not use WSL for a Windows qualification
  or target an unrelated running service unless the task explicitly requires and permits it.
- For pinned qualification inputs, authenticate the candidate/grant/interpreter before importing.
  Extra files are not covered by old hashes. Preserve contaminated candidates; do not remove
  artifacts just to obtain a passing integrity check.
- Inspect shell/path errors before modifying code. Use focused validation before broad runs.

Common document checks are `scripts/check_file_size_limits.py --include-untracked` and
`scripts/check_diff_whitespace.py --include-untracked`, invoked with the selected interpreter.
Actual execution permissions and runtime limits remain those of the current task, not this page.
