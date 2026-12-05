import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { compileFunction } from 'node:vm';

function fixture() {
    const source = readFileSync(new URL('./test_report_completion_browser.py', import.meta.url), 'utf8');
    const match = source.match(/LINK_CARET_READY = """([\s\S]*?)"""/u);
    assert.ok(match, 'The mounted link edit must establish its actual caret precondition');
    const text = { nodeType: 3, textContent: '#ALPHA-x' };
    const link = { textContent: '#ALPHA-x', contains: node => node === text };
    const editor = { querySelector: () => link };
    const region = { querySelector: () => editor };
    const selection = {
        isCollapsed: true, anchorNode: text, focusNode: text, anchorOffset: 7, focusOffset: 7,
    };
    const document = { activeElement: editor, getSelection: () => selection };
    const ready = compileFunction(`return (${match[1]});`, ['document'])(document);
    return { ready, region, link, selection, text, document, editor };
}

test('link typing requires an owned collapsed caret at the intended character', () => {
    const f = fixture();
    assert.equal(f.ready({ region: f.region, text: '#ALPHA-x', offset: 7 }), true);
    f.link.textContent = f.text.textContent = '#ALPHA-1x';
    f.selection.anchorOffset = f.selection.focusOffset = 8;
    assert.equal(f.ready({ region: f.region, text: '#ALPHA-1x', offset: 8 }), true);
});

for (const fault of ['whole-selection', 'wrong-offset', 'outside-link', 'lost-focus', 'replaced-content']) {
    test(`link edit refuses ${fault} instead of typing over another target`, () => {
        const f = fixture();
        if (fault === 'whole-selection') {
            f.selection.isCollapsed = false;
            f.selection.anchorNode = f.selection.focusNode = f.editor;
            f.selection.anchorOffset = 0;
            f.selection.focusOffset = 1;
        } else if (fault === 'wrong-offset') {
            f.selection.anchorOffset = f.selection.focusOffset = 8;
        } else if (fault === 'outside-link') {
            f.selection.anchorNode = f.selection.focusNode = { nodeType: 3, textContent: '#ALPHA-x' };
        } else if (fault === 'lost-focus') {
            f.document.activeElement = {};
        } else {
            f.link.textContent = f.text.textContent = '1';
            f.selection.anchorOffset = f.selection.focusOffset = 1;
        }
        assert.equal(f.ready({ region: f.region, text: '#ALPHA-x', offset: 7 }), false);
    });
}
