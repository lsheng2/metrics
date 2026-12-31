# Closure Verification Policy

Report what the evidence supports for the current scope and inputs, not what the process intended.
This is shared guidance; the domain's commands, user authority and acceptance owner remain binding.

- A broad “all sites/class fixed” claim needs bounded enumeration or an API that excludes the
  failure. Otherwise say which sites were checked. Name material producers and consumers.
- A boundary fix includes callers that derive values before invoking the callee. Choose a check
  that could reject a wrong implementation, not just syntax or a matching source-text string.
- Empty checks, skips, diagnostic success and emergency cleanup do not establish acceptance.
  Preserve original failures and disclose unrun or mismatched environments.
- Evidence freshness follows source, fixtures, environment and the claim. Unchanged valid results
  can be cited in a later message; relevant input changes require applicable checks again.
- Prefer focused owner/consumer checks before an expensive final suite. One complete run may
  meet several gates; do not repeat it only to change its label or to express satisfaction.
- Before review/commit, use scoped size/whitespace checks and inspect owned changes. Django
  integration needs the isolated `check` specified by its current guide. Pure docs do not trigger
  product/browser/native suites. Respect [validation lanes](validation-lane-policy.md).
- Source review and independent test execution are distinct. Use an independent reviewer when
  required or useful; review relevant implementation/evidence/next-boundary readiness together
  rather than duplicating unchanged work. Ordinary review closes blockers and records justified
  residuals; explicitly chosen exact-pass and safety protocols keep their own definitions.
- A machine feature counter reports only what its supplied JUnit supports. Mid-change OPEN
  features outside the current milestone are progress, not a failed milestone. Whole-change
  acceptance still requires its agreed full evidence and human acceptance.
- Do not call a focused result “Full Local Gate” or “release-ready”. Those claims keep their
  [normative coverage](../../openspec/specs/repository-test-gates/spec.md) and declared release gates.

When a check cannot run, name the blocker and the remaining claim—not a manufactured PASS.
