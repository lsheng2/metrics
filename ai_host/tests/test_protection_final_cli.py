"""Default command transport and redaction, without injecting a protection service."""
from io import StringIO
import json

from django.core.management import call_command, CommandError
from django.test import override_settings
import pytest


def test_offline_restore_dispatches_to_protected_owner_not_a_disabled_placeholder(tmp_path):
    with override_settings(METRICS_PROJECT_PROTECTION_ENABLED=True,
                           METRICS_PROJECT_PROTECTION_CONTROL_ROOT=str(tmp_path / 'missing-owner')):
        with pytest.raises(CommandError) as denied:
            call_command('project_protection', 'restore', '--project', '70000000-0000-4000-8000-000000000001',
                         '--backup-command', '70000000-0000-4000-8000-000000000002',
                         '--command-id', '70000000-0000-4000-8000-000000000003',
                         '--approval-hash', 'a' * 64, '--max-bytes', '67108864',
                         '--max-files', '10000', '--timeout-seconds', '240')
    value = json.loads(str(denied.value))
    assert value['error']['code'] == 'PROTECTION_OWNER_UNAVAILABLE'
    assert type(denied.value.returncode) is int and denied.value.returncode != 0
    assert not (tmp_path / 'missing-owner').exists()


@pytest.mark.parametrize('operation,args', [
    ('status', ['--command-id', '70000000-0000-4000-8000-000000000002']),
    ('retention-preview', ['--backup-command', '70000000-0000-4000-8000-000000000002']),
])
def test_offline_error_envelope_is_redacted_and_source_independent(tmp_path, operation, args):
    output = StringIO()
    with override_settings(METRICS_PROJECT_PROTECTION_ENABLED=True,
                           METRICS_PROJECT_PROTECTION_CONTROL_ROOT=str(tmp_path / 'missing-owner')):
        with pytest.raises(CommandError) as denied:
            call_command('project_protection', operation, '--project',
                         '70000000-0000-4000-8000-000000000001', *args, stdout=output)
    value = json.loads(str(denied.value))
    assert set(value) == {'schema_version', 'result', 'error'} and value['result'] is None
    assert value['error'] == {'code': 'PROTECTION_OWNER_UNAVAILABLE'}
    assert output.getvalue() == '' and str(tmp_path) not in str(denied.value)
