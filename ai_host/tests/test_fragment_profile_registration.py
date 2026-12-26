"""Selected-only registration and delivered schema through the installed native path."""
from ai_host.tests import test_summary_fragment_runtime_join_proposal as frozen


def test_only_current_profiles_register_and_fragment_v2_schema_reaches_native_wire():
    from ai_host.package import METRICS_APP

    assert {(profile.id, profile.version) for profile in METRICS_APP.task_profiles} == {
        ('metrics.project_summary', '4'), ('metrics.report_authoring', '1'),
        ('metrics.project_summary_fragment', '2'), ('metrics.project_summary_merge', '1'),
    }
    # The unchanged journey starts the installed runtime with METRICS_APP and proves
    # exact persisted request input and selected output schema on every model wire.
    frozen.test_installed_dev12_accepts_one_reopenable_projection_and_excludes_host_secrets()
