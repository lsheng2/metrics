"""R1 pure lifecycle-boundary qualifiers; never start an installed runtime."""

from contextlib import contextmanager
import json
from types import SimpleNamespace as NS

import pytest


def api():
    # Decided internal seam, imported inside nodes until implemented.
    from ai_host.receiver_binding import guarded_runtime, authorize_receiver_transition, ReceiverBindingError
    return guarded_runtime, authorize_receiver_transition, ReceiverBindingError


def host(root, *, provider='openai-compatible', model='scripted', url='http://127.0.0.1:19001/v1',
         secret='not-read-or-hashed'):
    return NS(config=NS(state_dir=root, model=NS(
        provider=provider, name=model, base_url=url, api_key=secret,
    )))


APPS = (NS(app_id='metrics', task_profiles=(NS(
    id='metrics.project_summary', version='3', definition_digest='a' * 64,
),)),)


class RuntimeBoundary:
    """External runtime spy includes queued recovery, public operations and stop."""

    def __init__(self, *, outstanding=False, stopped=True):
        self.calls = []
        self.recovered = []
        self.outstanding = outstanding
        self.stopped = stopped
        self.paused = False

    def pause(self, *, timeout):
        assert timeout > 0
        self.paused = True

    def inventory(self, *, timeout):
        assert self.paused and timeout > 0
        return NS(task_run_ids=('queued',) if self.outstanding == 'outstanding' else (),
                  chat_run_ids=('chat',) if self.outstanding == 'chat' else (),
                  admissions_in_flight=int(self.outstanding == 'admissions'),
                  pending_cleanup=int(self.outstanding == 'cleanup'),
                  exposed_run_ids=('unknown',) if self.outstanding == 'exposure' else ())

    @contextmanager
    def __call__(self, settings, selected_host, apps, *, start_timeout):
        root = selected_host.config.state_dir
        # Fence must be durable before initialize/recovery, not an in-memory check.
        binding = json.loads((root / 'receiver-binding.json').read_text())
        assert binding['state'] == 'active_dirty'
        self.calls.append(selected_host.config.model.base_url)
        root.mkdir(parents=True, exist_ok=True)
        (root / 'runtime.sqlite3').write_bytes(b'retained synthetic store, not SQLite')
        # This models automatic initialize/recovery: it is too late to fence after yield.
        if (root / 'queued-witness').exists():
            self.recovered.append(selected_host.config.model.base_url)
        handle = NS(blocking=NS(operations=NS(
            pause_admission=self.pause, outstanding_work=self.inventory,
        )), stop_result=None)
        try:
            yield handle
        finally:
            handle.stop_result = NS(
                completed=self.stopped, persistent_state_flushed=self.stopped,
                unclosed_resources=() if self.stopped else ('store',),
            )


@pytest.mark.parametrize('change', ['provider', 'model', 'same-label-url', 'profile'])
@pytest.mark.xfail(reason='R1 pre-initialize receiver binding absent', strict=False)
def test_dirty_same_config_recovers_but_changed_config_never_calls_runtime(tmp_path, change):
    guard, _, error = api()
    runtime = RuntimeBoundary()
    original = host(tmp_path / 'state')
    with guard(None, original, APPS, start_timeout=1, runtime_factory=runtime):
        (original.config.state_dir / 'queued-witness').write_text('not-dispatched')
    # A completed normal stop is NOT a drain authorization.
    with guard(None, original, APPS, start_timeout=1, runtime_factory=runtime):
        pass
    assert runtime.recovered == [original.config.model.base_url]
    changed = host(original.config.state_dir, **{
        'provider': {'provider': 'other-provider'},
        'model': {'model': 'other-model'},
        'same-label-url': {'url': 'http://127.0.0.1:19002/v1'},
        'profile': {},
    }[change])
    apps = APPS if change != 'profile' else (NS(
        app_id='metrics', task_profiles=(NS(
            id='metrics.project_summary', version='4', definition_digest='b' * 64,
        ),),
    ),)
    with pytest.raises(error) as denied:
        with guard(None, changed, apps, start_timeout=1, runtime_factory=runtime):
            pytest.fail('Changed receiver reached recovery')
    assert denied.value.code == 'RECEIVER_TRANSITION_REQUIRED'
    assert len(runtime.calls) == 2 and len(runtime.recovered) == 1


@pytest.mark.parametrize('failure', [
    'none', 'outstanding', 'chat', 'admissions', 'cleanup', 'exposure', 'unconfirmed-stop', 'body-error',
])
@pytest.mark.xfail(reason='R1 durable drain-plus-stop proof absent', strict=False)
def test_only_empty_public_inventory_and_confirmed_stop_authorize_change(tmp_path, failure):
    guard, authorize, error = api()
    incomplete = {'outstanding', 'chat', 'admissions', 'cleanup', 'exposure'}
    runtime = RuntimeBoundary(outstanding=failure,
                              stopped=failure != 'unconfirmed-stop')
    original = host(tmp_path / 'state')
    try:
        with guard(None, original, APPS, start_timeout=1, runtime_factory=runtime) as handle:
            if failure in incomplete:
                with pytest.raises(error) as denied:
                    authorize(handle, timeout=1)
                assert denied.value.code == 'RECEIVER_DRAIN_INCOMPLETE'
            else:
                authorize(handle, timeout=1)
            if failure == 'body-error':
                raise ValueError('synthetic abnormal owner exit')
    except ValueError:
        assert failure == 'body-error'
    except error as denied:
        assert failure == 'unconfirmed-stop'
        assert denied.code == 'RECEIVER_STOP_UNCONFIRMED'
    changed = host(original.config.state_dir, url='http://127.0.0.1:19002/v1')
    binding = json.loads((original.config.state_dir / 'receiver-binding.json').read_text())
    assert binding['state'] == ('safe_transition' if failure == 'none' else 'active_dirty')
    if failure == 'none':
        with guard(None, changed, APPS, start_timeout=1, runtime_factory=runtime):
            pass
        assert len(runtime.calls) == 2
    else:
        with pytest.raises(error) as denied:
            with guard(None, changed, APPS, start_timeout=1, runtime_factory=runtime):
                pytest.fail('Invalid proof authorized config change')
        assert denied.value.code == 'RECEIVER_TRANSITION_REQUIRED'
        assert len(runtime.calls) == 1


@pytest.mark.xfail(reason='R1 unbound-store and exclusive lifecycle boundary absent', strict=False)
def test_nonempty_unbound_store_denies_and_binding_lock_spans_runtime_lifetime(tmp_path):
    guard, _, error = api()
    root = tmp_path / 'old'
    root.mkdir()
    retained = root / 'runtime.sqlite3'
    retained.write_bytes(b'unknown historical state')
    runtime = RuntimeBoundary()
    with pytest.raises(error) as denied:
        with guard(None, host(root), APPS, start_timeout=1, runtime_factory=runtime):
            pytest.fail('Missing binding treated as a fresh store')
    assert denied.value.code == 'RECEIVER_BINDING_UNBOUND'
    assert retained.read_bytes() == b'unknown historical state' and not runtime.calls
    fresh = host(tmp_path / 'new')
    with guard(None, fresh, APPS, start_timeout=1, runtime_factory=runtime):
        with pytest.raises(error) as busy:
            with guard(None, fresh, APPS, start_timeout=1, runtime_factory=runtime):
                pytest.fail('Two lifecycle owners entered')
        assert busy.value.code == 'RECEIVER_BINDING_BUSY'
    assert len(runtime.calls) == 1


@pytest.mark.parametrize('url', [
    'https://user:credential@example.test/v1', 'https://example.test/v1?api_key=credential',
    'https://example.test/v1#credential',
])
@pytest.mark.xfail(reason='R1 nonsecret receiver identity validation absent', strict=False)
def test_secret_bearing_receiver_url_is_rejected_before_factory(tmp_path, url):
    guard, _, error = api()
    runtime = RuntimeBoundary()
    with pytest.raises(error) as denied:
        with guard(None, host(tmp_path / 'state', url=url), APPS, start_timeout=1,
                   runtime_factory=runtime):
            pytest.fail('Credential-bearing URL admitted')
    assert denied.value.code == 'RECEIVER_CONFIG_INVALID'
    assert 'credential' not in str(denied.value)
    assert not runtime.calls


@pytest.mark.xfail(reason='R1 credentials excluded from durable receiver identity', strict=False)
def test_same_endpoint_key_rotation_is_installation_trust_not_tenant_proof(tmp_path):
    guard, _, _ = api()

    class UnreadableSecret:
        def __str__(self):
            raise AssertionError('Do not serialize credentials')

        def get_secret_value(self):
            raise AssertionError('Do not hash credentials')

    runtime = RuntimeBoundary()
    for _ in range(2):
        with guard(None, host(tmp_path / 'state', secret=UnreadableSecret()), APPS,
                   start_timeout=1, runtime_factory=runtime):
            pass
    assert len(runtime.calls) == 2
