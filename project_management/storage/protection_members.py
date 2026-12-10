"""Explicit member grammar of PM's archive writers, never an arbitrary subtree copy."""
import re

from project_management.app.domain.protection import ProtectionError


UUID = r'[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}'
HASH = r'[a-f0-9]{64}'
REV = r'[0-9]{8}'
REPORT = r'(?:snapshot|template|edits|manifest)\.json|report\.(?:html|txt)'
CAPTURE = (
    rf'(?:manifest|admission|page-intents|pages|supplemental|attachments)\.json|'
    rf'snapshots/{HASH}\.json'
)
ARCHIVE = (
    rf'\.gitattributes',
    rf'bootstrap/stages/{UUID}\.json',
    rf'captures/{UUID}/(?:{CAPTURE})',
    rf'source_resolution/first\.json',
    rf'analysis_attempts/{UUID}/(?:(?:intent|dispatch|cancel|settlement)\.json|observations/{REV}\.json)',
    rf'(?:accepted_summaries|analysis_adoptions)/{HASH}/{REV}\.json',
    rf'report_publications/{UUID}/(?:{REPORT})',
    rf'history_imports/{HASH}/manifest\.json',
)
PENDING = (
    rf'(?:intent|receipt|reservation|dependency-intent|attachment-intent|finalize-manifest)\.json|'
    rf'pages/{HASH}/(?:intent|receipt)\.json|snapshots/{HASH}\.json|'
    rf'dependencies/{UUID}\.json'
)
RUNTIME = (
    r'active-capture\.json',
    r'finalize/source_resolution/first\.json(?:\.candidate)?',
    rf'index-[a-f0-9]{{32}}',
    rf'finalize/(?:captures|bootstrap|source_resolution|analysis_attempts|accepted_summaries|'
    rf'analysis_adoptions|report_publications|history_imports)/[a-f0-9]+\.json(?:\.candidate)?',
    rf'pending/{UUID}/(?:{PENDING})',
    rf'report-drafts/{UUID}/(?:(?:intent|snapshot|current|finalization|finalized|preparation-binding)\.json|'
    rf'commands/{UUID}\.json|revisions/{REV}\.json|recovery/{UUID}\.json|'
    rf'finalization-files/{UUID}/(?:{REPORT}))',
    rf'report-preparations/{UUID}/(?:intent|context)\.json',
    rf'(?:report-preparation-commands|report-preparation-slots|attachment-captures)/{UUID}\.json',
    rf'attachment-requests/[a-f0-9-]+\.json',
    rf'operations/(?:active\.json|{UUID}/(?:(?:request|state|draft-selection)\.json|events/{REV}\.json))',
)


def require_member(area, path):
    choices = ARCHIVE if area == 'archive' else RUNTIME
    if not any(re.fullmatch(pattern, path) for pattern in choices):
        raise ProtectionError('PROTECTION_ARCHIVE_INVALID')
