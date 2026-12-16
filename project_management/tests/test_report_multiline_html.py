"""Email line structure must survive a receiver ignoring whitespace CSS."""
from copy import deepcopy
from dataclasses import replace
import re

from bs4 import BeautifulSoup
import pytest

from project_management.app.domain.report_authoring_fragments import plain_text_fragment
from project_management.reporting.export_excel import visible_text
from project_management.reporting.fragment_renderers import rich_fragment_to_html, rich_fragment_to_plain_text
from project_management.tests.test_report_authoring_content import (
    authored_note, build_service, builtin_template, fragment, paragraph, rich_link, rich_text,
)
from project_management.tests.report_draft_fixtures import DraftArchive, draft_command, draft_selection
from project_management.tests.report_render_fixtures import source_key_hash


def _without_whitespace_css(element):
    # Model only HTML's collapsing text whitespace, not any particular mail client.
    for text in tuple(element.find_all(string=True)):
        text.replace_with(re.sub(r'[\t\r\n ]+', ' ', str(text)))
    for br in tuple(element.find_all('br')):
        br.replace_with('\n')
    return element.get_text()


@pytest.mark.parametrize('newline', ['\n', '\r\n', '\r'], ids=['LF', 'CRLF', 'CR'])
def test_rich_literal_line_boundaries_do_not_depend_on_css(newline):
    value = newline.join(('First <br> &', '', '第二行 <script>literal</script>', ''))
    source = plain_text_fragment(value)
    before = deepcopy(source)
    html = rich_fragment_to_html(source)
    soup = BeautifulSoup(html, 'html.parser')
    assert _without_whitespace_css(soup.p) == 'First <br> &\n\n第二行 <script>literal</script>\n'
    assert not soup.find(['script', 'img'])
    assert source == before
    assert rich_fragment_to_plain_text(source) == value


def test_rich_marked_link_retains_line_structure_and_literal_text():
    source = fragment(paragraph(rich_link(
        'https://example.invalid/synthetic',
        rich_text('Decision &\n第二行', marks=('strong',), foreground='#d22f27'),
    )))
    soup = BeautifulSoup(rich_fragment_to_html(source), 'html.parser')
    assert soup.a['href'] == 'https://example.invalid/synthetic'
    assert soup.strong['style'] == 'color:#d22f27;'
    assert _without_whitespace_css(soup.p) == 'Decision &\n第二行'
    assert rich_fragment_to_plain_text(source) == 'Decision &\n第二行'


def test_explicit_breaks_and_code_blocks_are_not_double_converted():
    source = fragment(
        paragraph(rich_text('First'), {'type': 'break'}, rich_text('Second')),
        {'type': 'code', 'text': 'code <br>\n  indented', 'language': ''},
    )
    soup = BeautifulSoup(rich_fragment_to_html(source), 'html.parser')
    assert len(soup.p.find_all('br')) == 1
    assert _without_whitespace_css(soup.p) == 'First\nSecond'
    assert soup.pre.get_text() == 'code <br>\n  indented'
    assert not soup.pre.find('br')


def test_excel_projection_does_not_duplicate_structural_line_breaks():
    html = rich_fragment_to_html(plain_text_fragment('First\n\n第二行'))
    cell = BeautifulSoup('<td><span style="white-space:pre-wrap;">' + html + '</span></td>', 'html.parser').td
    assert len(cell.find_all('br')) == 2
    assert visible_text(cell) == 'First\n\n第二行'


def test_saved_authored_note_families_preserve_lines_without_rewriting_revision(tmp_path):
    environment = DraftArchive(tmp_path / 'archive')
    service = build_service(environment)
    draft = service.create_authored(
        environment.actor, environment.project.id, environment.stage.id,
        command_id=draft_command(810), selection=draft_selection(), template=builtin_template(),
    )
    row = draft.snapshot.rows[0]
    edits = tuple(replace(
        authored_note(index, plain_text_fragment(label + '\n第二行\nThird')),
        target=target,
    ) for index, label, target in (
        (811, 'Report note', {'scope': 'report'}),
        (812, 'Issue note', {'scope': 'issue', 'source_key_hash': source_key_hash(row.source_key)}),
        (813, 'Action note', {'scope': 'action', 'source_key_hash': source_key_hash(row.source_key),
                              'summary_id': row.summary_ref.summary_id, 'action_index': 0}),
    ))
    saved = service.save_authored(
        environment.actor, environment.project.id, environment.stage.id, draft.draft_id,
        command_id=draft_command(814), expected_revision=draft.revision,
        expected_revision_hash=draft.revision_hash, edits=edits,
    )
    rendered = service.render(environment.actor, environment.project.id, environment.stage.id,
                              draft.draft_id, revision=saved.revision)
    reopened = service.get(environment.actor, environment.project.id, environment.stage.id, draft.draft_id)
    assert reopened.revision_hash == rendered.revision_hash == saved.revision_hash
    assert reopened.authored_edits == saved.authored_edits
    assert reopened.template_definition == draft.template_definition
    soup = BeautifulSoup(rendered.html_fragment, 'html.parser')
    for label in ('Report note', 'Issue note', 'Action note'):
        note = next((p for p in soup.find_all('p') if p.get_text().startswith(label)), None)
        if note is None:
            (tmp_path / 'missing-note.html').write_text(rendered.html_fragment, encoding='utf-8')
        assert note is not None, label
        assert _without_whitespace_css(note) == label + '\n第二行\nThird'
        assert label + '\n第二行\nThird' in rendered.plain_text


def test_legacy_action_notes_bind_to_the_exact_row_and_action_index():
    from project_management.app.api import reports as report_api
    from project_management.tests.report_render_fixtures import daily_template, draft_id, safe_snapshot

    snapshot = safe_snapshot(days=())
    row = snapshot.rows[0]
    row = replace(row, next_actions=(
        {**row.next_actions[0], 'action': 'Synthetic action A'},
        {**row.next_actions[0], 'action': 'Synthetic action B'},
    ))
    snapshot = replace(snapshot, rows=(row, snapshot.rows[1]))
    edits = tuple(report_api.ReportEdit(
        draft_id(840 + index), 'note',
        {'scope': 'action', 'source_key_hash': source_key_hash(row.source_key),
         'summary_id': row.summary_ref.summary_id, 'action_index': index},
        value, author='Synthetic reviewer', edited_at='2026-11-02T03:00:00Z',
    ) for index, value in enumerate(('Note for action A', 'Note for action B')))
    output = report_api.ReportRenderer().render(snapshot, daily_template(), edits,
                                                draft_id=draft_id(842), revision=1)
    soup = BeautifulSoup(output.html_fragment, 'html.parser')
    rows = [tr for tr in soup.find_all('tr') if tr.find('td')]
    first = next(tr for tr in rows if tr.find('td').get_text().startswith('DEMO-101')).get_text()
    second = next(tr for tr in rows if tr.find('td').get_text().startswith('DEMO-102')).get_text()
    assert first.index('Synthetic action A') < first.index('Note for action A')
    assert first.index('Note for action A') < first.index('Synthetic action B') < first.index('Note for action B')
    assert 'Note for action A' not in second and 'Note for action B' not in second
    assert 'Note for action A' in output.plain_text and 'Note for action B' in output.plain_text


def test_pinned_continuity_note_preserves_structural_lines_and_context():
    from hashlib import sha256
    from project_management.app.domain.capture_values import canonical_bytes
    from project_management.tests.test_report_standup import authored_context, render

    source, context = authored_context()
    note = context['notes'][0]
    note['body_fragment'] = plain_text_fragment('Continuity note\n第二行\nThird')
    note['body_hash'] = sha256(canonical_bytes(note['body_fragment'])).hexdigest()
    before = canonical_bytes(context)
    output = render(source, context)
    soup = BeautifulSoup(output.html_fragment, 'html.parser')
    paragraph = next(p for p in soup.find_all('p') if p.get_text().startswith('Continuity note'))
    assert _without_whitespace_css(paragraph) == 'Continuity note\n第二行\nThird'
    assert 'Continuity note\n第二行\nThird' in output.plain_text
    assert canonical_bytes(context) == before


def test_frozen_finalization_and_publication_bypass_rendering(tmp_path, monkeypatch):
    from project_management.app.api import reports as report_api
    from project_management.tests.report_draft_fixtures import draft_root

    environment = DraftArchive(tmp_path / 'archive')
    service = build_service(environment)
    args = environment.actor, environment.project.id, environment.stage.id
    draft = service.create_authored(*args, command_id=draft_command(820),
                                    selection=draft_selection(), template=builtin_template())
    saved = service.save_authored(
        *args, draft.draft_id, command_id=draft_command(821), expected_revision=draft.revision,
        expected_revision_hash=draft.revision_hash,
        edits=(authored_note(822, plain_text_fragment('Frozen note\n第二行')),),
    )
    environment.repository.fail_append_once = True
    with pytest.raises(report_api.ReportError):
        service.finalize_and_commit(*args, draft.draft_id, command_id=draft_command(823),
                                    expected_revision=saved.revision)
    root = draft_root(environment, draft.draft_id)
    frozen = {p.relative_to(root): p.read_bytes() for p in (root / 'finalization-files').rglob('*') if p.is_file()}
    assert frozen and any(p.name == 'report.html' for p in frozen)
    intent = (root / 'finalization.json').read_bytes()

    def forbidden(*args, **kwargs):
        raise AssertionError('Frozen bytes must not be regenerated')

    monkeypatch.setattr(service.renderer, 'render', forbidden)
    monkeypatch.setattr(service.renderer, 'render_pinned', forbidden)
    publication = service.resume_finalization(*args, draft.draft_id, command_id=draft_command(823))
    duplicate = service.finalize_and_commit(*args, draft.draft_id, command_id=draft_command(823),
                                          expected_revision=saved.revision)
    assert duplicate.commit_id == publication.commit_id
    for relative, content in frozen.items():
        assert (root / relative).read_bytes() == content
        assert service.read_artifact(*args, publication.manifest.publication_id, relative.name) == content
    assert (root / 'finalization.json').read_bytes() == intent
