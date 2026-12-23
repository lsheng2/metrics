# Pre-fix fragment identity fixtures

These are entirely synthetic plans and original first-child requests generated before the native-byte-budget repair, with the planner blob from engineering commit `34a4a52caa600b0c82df35772717e923a625812d` unchanged. They contain no enterprise inputs or credentials. Each JSON file records the producer blob, decoded length, SHA-256 identities and original fragment/native byte counts.

The gzip+base64 payload keeps repetitive synthetic Unicode fixtures small in Git; it is compression, not encryption or a permission workaround. Tests decode with a strict size bound and verify the retained hashes before exercising the production readers. Do not regenerate these from a repaired builder to make a history regression pass.

- `legacy_ascii`: two source/native-bounded children; existing identity control.
- `legacy_unicode`: source-bounded Unicode children whose first native encoding exceeds the admitted limit. Preserve the original plan/request for historical reading, not new dispatch.
- `legacy_native_expansion`: a 12-child old plan whose native escaping requires more than 16 new children. Reading the original history must not require successful replanning under the new admission budget.

The frozen owner acceptance tests and registered profile identities are unchanged. These fixtures do not claim that an oversized historical request was accepted by the real runtime or that any real model was called.
