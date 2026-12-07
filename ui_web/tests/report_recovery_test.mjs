import assert from 'node:assert/strict';
import test from 'node:test';
import { canRestoreRecovery, createCheckpointWriter, recoveryTargetKey } from '../static/js/report_editor/recovery_state.js';
import * as recovery from '../static/js/report_editor/recovery.js';

const binding = { revision: 2, revisionHash: 'hash', snapshotHash: 'snapshot', templateHash: 'template' };
const checkpoint = { restorable: true, expired: false, base_revision: 2, base_revision_hash: 'hash',
    snapshot_hash: 'snapshot', template_hash: 'template' };

test('restore requires the exact server revision and source/template binding', () => {
    assert.equal(canRestoreRecovery(checkpoint, binding), true);
    for (const field of ['revision', 'revisionHash', 'snapshotHash', 'templateHash']) {
        assert.equal(canRestoreRecovery(checkpoint, { ...binding, [field]: 'other' }), false);
    }
    assert.equal(canRestoreRecovery({ ...checkpoint, restorable: false }, binding), false);
    assert.equal(canRestoreRecovery({ ...checkpoint, expired: true }, binding), false);
});

test('target matching ignores JSON key ordering but not target identity', () => {
    assert.equal(recoveryTargetKey({ scope: 'daily_note', note_id: 'one' }),
        recoveryTargetKey({ note_id: 'one', scope: 'daily_note' }));
    assert.notEqual(recoveryTargetKey({ scope: 'daily_note', note_id: 'one' }),
        recoveryTargetKey({ note_id: 'two', scope: 'daily_note' }));
});

test('checkpoint writer serializes requests and retains newer dirty content', async () => {
    const writes = [];
    let value = 'first', release;
    const writer = createCheckpointWriter({
        capture: async () => ({ value }),
        put: async payload => {
            writes.push(payload);
            if (writes.length === 1) await new Promise(resolve => { release = resolve; });
            return { sequence: payload.sequence };
        },
    });
    writer.changed();
    const first = writer.flush();
    await new Promise(resolve => setImmediate(resolve));
    value = 'second';
    writer.changed();
    assert.equal(writes.length, 1);
    release();
    await first;
    await writer.flush();
    await writer.stop();
    assert.deepEqual(writes.map(item => [item.sequence, item.value]), [[1, 'first'], [2, 'second']]);
});

test('storage failure does not acknowledge an unsaved checkpoint', async () => {
    let receipts = 0, failures = 0;
    const writer = createCheckpointWriter({
        capture: async () => ({ value: 'text' }),
        put: async () => { throw new Error('offline'); },
        saved: () => { receipts += 1; },
        failed: () => { failures += 1; },
    });
    writer.changed();
    await writer.flush();
    await writer.stop();
    assert.equal(receipts, 0);
    assert.equal(failures, 1);
});

function deferred() {
    let resolve, reject;
    const promise = new Promise((yes, no) => { resolve = yes; reject = no; });
    return { promise, resolve, reject };
}
const turn = () => new Promise(resolve => setImmediate(resolve));
const pendingRequest = {
    command_id: 'command-A', expected_revision: 2, expected_revision_hash: 'hash-A',
    edits: [{ edit_id: 'edit-A', fragment: { schema_version: 2, blocks: [] } }], continuity_changes: [],
};
const checkpointValue = (text, save_request = null) => ({ content: { text, save_request } });

test('Save barrier drains the older write then protects exact intent and defers newer local edits', async t => {
    t.mock.timers.enable({ apis: ['setTimeout'] });
    const older = deferred(), latest = deferred(), writes = [];
    let content = checkpointValue('older');
    const writer = createCheckpointWriter({
        capture: async () => structuredClone(content),
        put: async payload => {
            writes.push(payload);
            if (writes.length === 1) await older.promise;
            if (writes.length === 2) await latest.promise;
            return { sequence: payload.sequence };
        },
    });
    try {
        writer.changed();
        const first = writer.flush();
        await turn();
        content = checkpointValue('submitted B', pendingRequest);
        writer.changed();
        let ready = false;
        const barrier = writer.prepareSave().then(() => { ready = true; });
        await turn();
        assert.equal(ready, false);
        assert.equal(writes.length, 1);
        older.resolve();
        await first;
        await turn();
        assert.equal(ready, false);
        assert.deepEqual(writes[1].content, checkpointValue('submitted B', pendingRequest).content);
        content = checkpointValue('local C', pendingRequest);
        writer.changed();
        latest.resolve();
        await barrier;
        t.mock.timers.tick(10000);
        await turn();
        await writer.flush();
        assert.equal(writes.length, 2, 'No timed or explicit flush may write during Save');
        writer.resume();
        await writer.flush();
        assert.deepEqual(writes.map(item => [item.sequence, item.content.text]),
            [[1, 'older'], [2, 'submitted B'], [3, 'local C']]);
        assert.deepEqual(writes[2].content.save_request, pendingRequest);
    } finally { older.resolve(); latest.resolve(); await writer.stop(); }
});

for (const activeOlder of [false, true]) {
    test(`unknown checkpoint outcome fences Save even after resume (active older=${activeOlder})`, async () => {
        const pending = deferred(), failure = new DOMException('Response lost', 'TimeoutError');
        let calls = 0;
        const writer = createCheckpointWriter({
            capture: async () => checkpointValue('B', pendingRequest),
            put: async () => { calls += 1; if (calls === 1) await pending.promise; return { sequence: calls }; },
        });
        try {
            writer.changed();
            if (activeOlder) { writer.flush(); await turn(); writer.changed(); }
            const barrier = writer.prepareSave();
            const rejected = assert.rejects(barrier, error => error === failure);
            await turn();
            pending.reject(failure);
            await rejected;
            writer.resume();
            writer.changed();
            await writer.flush();
            assert.equal(calls, 2, 'Recovery can still protect newer local content');
            await assert.rejects(writer.prepareSave(), error => error === failure);
        } finally { pending.resolve(); await writer.stop(); }
    });
}

for (const [status, code] of [[400, 'REPORT_INVALID'], [409, 'REPORT_REVISION_CONFLICT'],
    [413, 'REPORT_LIMIT'], [503, 'REPORT_STORAGE_UNAVAILABLE']]) {
    test(`definitive recovery rejection ${code} warns but does not disable Save`, async t => {
        t.mock.method(globalThis, 'fetch', async () => ({
            ok: false, status, json: async () => ({ result: null, error: { code } }),
        }));
        const failures = [];
        const writer = createCheckpointWriter({
            capture: async () => checkpointValue('B', pendingRequest),
            put: value => recovery.requestRecovery('/recovery/', value, ''),
            failed: error => failures.push(error),
        });
        try {
            writer.changed();
            const outcome = await writer.prepareSave();
            assert.equal(outcome.kind, 'rejected');
            assert.equal(failures[0].message, code);
            assert.equal(failures[0].recoveryOutcome, 'rejected');
            assert.equal(failures[0].error_code, undefined, 'Not a rejection of the main Save command');
        } finally { await writer.stop(); }
    });
}

test('older definitive rejection still requires a fresh protective attempt for the captured Save', async t => {
    const older = deferred(), writes = [];
    t.mock.method(globalThis, 'fetch', async () => {
        await older.promise;
        return { ok: false, status: 413, json: async () => ({ result: null, error: { code: 'REPORT_LIMIT' } }) };
    });
    let content = checkpointValue('old');
    const writer = createCheckpointWriter({
        capture: async () => structuredClone(content),
        put: async value => {
            writes.push(value);
            return writes.length === 1 ? recovery.requestRecovery('/recovery/', value, '') : { sequence: value.sequence };
        },
    });
    try {
        writer.changed(); writer.flush(); await turn();
        content = checkpointValue('B', pendingRequest);
        writer.changed();
        const barrier = writer.prepareSave();
        older.resolve();
        assert.equal((await barrier).kind, 'stored');
        assert.deepEqual(writes.map(value => value.content.save_request), [null, pendingRequest]);
    } finally { older.resolve(); await writer.stop(); }
});

for (const response of [
    () => { throw new TypeError('Network unavailable'); },
    () => ({ ok: false, status: 504, json: async () => { throw new SyntaxError('Not JSON'); } }),
    () => ({ ok: true, status: 200, json: async () => ({ error: null }) }),
]) {
    test('network or malformed recovery response is unknown, never a definitive rejection', async t => {
        t.mock.method(globalThis, 'fetch', response);
        await assert.rejects(recovery.requestRecovery('/recovery/', {}, ''), error =>
            error.recoveryOutcome !== 'rejected' && error.error_code === undefined);
    });
}

test('destroy while draining an old checkpoint prevents latest write and Save readiness', async () => {
    const old = deferred(), writes = [];
    const writer = createCheckpointWriter({
        capture: async () => checkpointValue('B', pendingRequest),
        put: async value => { writes.push(value); await old.promise; return { sequence: value.sequence }; },
    });
    writer.changed();
    writer.flush();
    await turn();
    writer.changed();
    const barrier = writer.prepareSave();
    const rejected = assert.rejects(barrier, /RECOVERY_STOPPED/);
    const stopped = writer.destroy();
    old.resolve();
    await Promise.all([rejected, stopped]);
    writer.resume(); writer.changed(); await writer.flush();
    assert.equal(writes.length, 1);
});

test('destroy during capture cannot launch a late checkpoint', async () => {
    const captured = deferred();
    let writes = 0;
    const writer = createCheckpointWriter({
        capture: () => captured.promise,
        put: async () => { writes += 1; },
    });
    writer.changed();
    const barrier = writer.prepareSave();
    const rejected = assert.rejects(barrier, /RECOVERY_STOPPED/);
    const stopped = writer.destroy();
    captured.resolve(checkpointValue('B', pendingRequest));
    await Promise.all([rejected, stopped]);
    assert.equal(writes, 0);
});

test('optional recovery without a host or URL preserves the Save lifecycle without requests', async t => {
    t.mock.method(globalThis, 'fetch', () => assert.fail('Optional recovery must not send requests'));
    for (const root of [
        { querySelector: () => null, dataset: { recoveryUrl: '/recovery/' } },
        { querySelector: () => ({}), dataset: {} },
    ]) {
        const controller = recovery.createRecoveryController(root, {});
        controller.changed();
        await controller.prepareSave();
        await controller.saved();
        controller.resume();
        controller.destroy();
    }
});

test('checkpoint receipt must bind the attempted sequence and revision before Save can rely on it', async t => {
    const payload = {
        client_id: 'client-A', sequence: 4, base_revision: 2, base_revision_hash: 'hash-A',
        snapshot_hash: 'snapshot-A', template_hash: 'template-A', content: checkpointValue('B', pendingRequest).content,
    };
    const receipt = {
        ...payload, schema_version: 1, owner_subject: 'synthetic-owner', project_id: 'project-A',
        stage_id: 'stage-A', draft_id: 'draft-A', saved_at: '2026-12-08T02:00:00+08:00',
        request_hash: 'a'.repeat(64), expired: false, restorable: true,
    };
    delete receipt.content;
    let result = receipt;
    t.mock.method(globalThis, 'fetch', async () => ({ ok: true, status: 200, json: async () => ({ result, error: null }) }));
    assert.deepEqual(await recovery.requestRecovery('/recovery/', payload, ''), receipt);
    for (const bad of [null, {}, ...Object.keys(payload).filter(key => key !== 'content').map(key => ({
        ...receipt, [key]: 'other',
    }))]) {
        result = bad;
        await assert.rejects(recovery.requestRecovery('/recovery/', payload, ''),
            error => error.recoveryOutcome !== 'rejected');
    }
});
