import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { compileFunction } from 'node:vm';

import { Schema } from '../editor_build/node_modules/prosemirror-model/dist/index.js';
import { EditorState, TextSelection } from '../editor_build/node_modules/prosemirror-state/dist/index.js';
import { createCompletionController } from '../static/js/report_editor/completion.js';

// Execute the unchanged lexical helpers without importing the DOM-only editor bootstrap.
const source = readFileSync(new URL('../editor_build/report_milkdown.js', import.meta.url), 'utf8');
const start = source.indexOf('\nfunction findTokenAtSelection(');
const end = source.indexOf('\nfunction normalizeCssColor(', start);
assert.ok(start >= 0 && end > start, 'The tokenizer test boundary must remain explicit');
const findToken = compileFunction(
    `${source.slice(start, end)}\nreturn findTokenAtSelection;`,
    [],
    { filename: 'report_milkdown.js#completion-tokenizer' },
)();

const schema = new Schema({
    nodes: {
        doc: { content: 'block+' },
        paragraph: { group: 'block', content: 'inline*' },
        heading: { group: 'block', content: 'inline*' },
        code_block: { group: 'block', content: 'text*' },
        text: { group: 'inline' },
        hard_break: { group: 'inline', inline: true },
    },
    marks: { inlineCode: {}, link: {} },
});

function stateFor(value, { block = 'paragraph', mark, range = false, caret } = {}) {
    const content = Array.isArray(value)
        ? value
        : [schema.text(value, mark ? [schema.marks[mark].create()] : [])];
    const doc = schema.node('doc', null, [schema.node(block, null, content)]);
    const position = caret ?? doc.firstChild.nodeSize - 1;
    return EditorState.create({
        doc,
        selection: TextSelection.create(doc, range ? 1 : position, position),
    });
}

const rejected = [
    ['bare Jira ID', 'ALPHA-1'],
    ['bare numeric ID', '101'],
    ['URL fragment', 'https://tracker.example.test/#ALPHA-1'],
    ['email-like token', 'user#ALPHA-1@example.test'],
    ['heading marker', '# Heading'],
    ['double hash', '##ALPHA-1'],
    ['heading node', '#ALPHA-1', { block: 'heading' }],
    ['code block', '#ALPHA-1', { block: 'code_block' }],
    ['inline code', '#ALPHA-1', { mark: 'inlineCode' }],
    ['existing link', '#ALPHA-1', { mark: 'link' }],
    ['selected text', '#ALPHA-1', { range: true }],
    ['caret outside token', 'note #ALPHA-1', { caret: 2 }],
    ['hard break', [schema.text('#ALPHA-'), schema.node('hard_break'), schema.text('1')]],
];

for (const [name, value, options] of rejected) {
    test(`completion refuses ${name} before scheduling any lookup`, t => {
        const { controller, state, calls } = controllerFixture(t);
        const token = findToken(stateFor(value, options));
        assert.equal(token, null);
        controller.handleCapture(state, token);
        t.mock.timers.tick(1000);
        assert.deepEqual(calls, []);
    });
}

test('plain Jira and Unicode-whitespace numeric tokens reach one debounced lookup', t => {
    const { controller, state, calls } = controllerFixture(t);
    for (const [index, value] of ['Fix #ALPHA-1', '检查\u00a0#101'].entries()) {
        const token = findToken(stateFor(value));
        assert.ok(token);
        const capture = {
            expected_text: token.text,
            bookmark: token.bookmark,
            editor_epoch: 'epoch-1',
            region_id: 'region-1',
            local_version: 1,
            content_version: index + 1,
        };
        controller.handleCapture(state, capture);
        t.mock.timers.tick(249);
        assert.equal(calls.length, index);
        t.mock.timers.tick(1);
        assert.equal(calls.length, index + 1);
        assert.equal(calls[index].method, 'POST');
        assert.equal(calls[index].body.token, index ? '#101' : '#ALPHA-1');
        controller.close(false);
    }
});

test('initialization, keyboard alone and selection revisit do not request completion', t => {
    const { controller, root, state, calls } = controllerFixture(t);
    const event = new Event('keydown');
    Object.defineProperty(event, 'key', { value: ' ' });
    Object.defineProperty(event, 'ctrlKey', { value: true });
    root.dispatchEvent(event);
    controller.handleCapture(state, {
        expected_text: '#ALPHA-1', bookmark: { from: 1, to: 9 },
        editor_epoch: 'epoch-1', region_id: 'region-1', local_version: 1, content_version: 1,
    }, { reason: 'selection' });
    t.mock.timers.tick(1000);
    assert.deepEqual(calls, []);
});

function controllerFixture(t) {
    const original = new Map(['window', 'document', 'fetch'].map(
        name => [name, Object.getOwnPropertyDescriptor(globalThis, name)],
    ));
    const root = new EventTarget();
    root.dataset = { completionUrl: '/synthetic/completion', snapshotHash: 'snapshot-1' };
    root.querySelectorAll = () => [];
    root.querySelector = selector => ({
        value: selector === '[name="expected_revision"]' ? '1' : 'synthetic-value',
    });
    const calls = [];
    globalThis.window = Object.assign(new EventTarget(), { innerHeight: 800, innerWidth: 1200 });
    globalThis.document = {
        querySelector: () => root,
        body: { appendChild() {} },
        createElement: () => ({
            dataset: {}, style: {}, setAttribute() {}, appendChild() {}, remove() {},
            getBoundingClientRect: () => ({ height: 40, width: 100 }),
        }),
    };
    globalThis.fetch = async (_url, options) => {
        calls.push({ method: options.method, body: JSON.parse(options.body) });
        return { json: async () => ({}) };
    };
    t.mock.timers.enable({ apis: ['setTimeout'] });
    const controller = createCompletionController(root);
    t.after(() => {
        controller.destroy();
        for (const [name, descriptor] of original) {
            if (descriptor) Object.defineProperty(globalThis, name, descriptor);
            else delete globalThis[name];
        }
    });
    const state = {
        region: {
            dataset: { regionId: 'region-1', targetJson: '{"scope":"report"}' },
            closest: () => root,
        },
        handle: { local_version: 1, getTokenRect: () => ({ left: 20, top: 20, bottom: 40 }) },
    };
    return { controller, root, state, calls };
}
