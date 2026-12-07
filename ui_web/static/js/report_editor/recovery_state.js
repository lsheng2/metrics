export function canRestoreRecovery(checkpoint, binding) {
    return checkpoint?.restorable === true && checkpoint.expired === false
        && checkpoint.base_revision === Number(binding.revision)
        && checkpoint.base_revision_hash === binding.revisionHash
        && checkpoint.snapshot_hash === binding.snapshotHash
        && checkpoint.template_hash === binding.templateHash;
}

export function recoveryTargetKey(value) {
    return JSON.stringify(Object.entries(value || {}).sort(([a], [b]) => a.localeCompare(b)));
}

export function createCheckpointWriter({ capture, put, saved = () => {}, failed = () => {} }) {
    let sequence = 0, generation = 0, acknowledged = 0, timer = null, maximum = null, active = null;
    let paused = false, destroyed = false, unknown = null;
    function clearTimers() { clearTimeout(timer); clearTimeout(maximum); timer = maximum = null; }
    function changed() {
        if (destroyed) return;
        generation += 1;
        if (paused) return;
        clearTimeout(timer);
        timer = setTimeout(flush, 1500);
        if (!maximum) maximum = setTimeout(flush, 10000);
    }
    function flush() {
        clearTimers();
        if (paused || destroyed || acknowledged === generation) return active || Promise.resolve({ kind: 'idle' });
        return write();
    }
    function write() {
        if (active) return active;
        const target = generation;
        active = Promise.resolve().then(async () => {
            let dispatched = false;
            try {
                const value = await capture();
                if (destroyed) return { kind: 'stopped' };
                if (value === null) { acknowledged = target; return { kind: 'empty' }; }
                dispatched = true;
                const receipt = await put({ ...value, sequence: ++sequence });
                acknowledged = target;
                if (!destroyed) saved(receipt);
                return { kind: 'stored' };
            } catch (error) {
                const kind = dispatched && error.recoveryOutcome !== 'rejected' ? 'unknown' : 'rejected';
                // A settled fetch timeout does not prove that its server-side write ended.
                if (kind === 'unknown') unknown = error;
                if (!destroyed) failed(error);
                return { kind, error };
            } finally {
                active = null;
                if (!paused && !destroyed && target !== generation) timer = setTimeout(flush, 1500);
            }
        });
        return active;
    }
    function requireKnown() {
        if (destroyed) throw new Error('RECOVERY_STOPPED');
        if (unknown) throw unknown;
    }
    async function stop() { paused = true; clearTimers(); if (active) await active; }
    return {
        changed, flush, stop,
        async prepareSave() {
            await stop();
            requireKnown();
            const outcome = acknowledged === generation ? { kind: 'idle' } : await write();
            requireKnown();
            return outcome;
        },
        resume() { if (!destroyed) paused = false; },
        async destroy() { destroyed = true; await stop(); },
    };
}
