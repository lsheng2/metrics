from pathlib import Path

import pytest


HOST_ROOT = (Path(__file__).resolve().parents[2] / 'ai_host').resolve()


@pytest.hookimpl(trylast=True)
def pytest_collection_modifyitems(items):
    host_items = [item.path.resolve().is_relative_to(HOST_ROOT) for item in items]
    if any(host_items) and not all(host_items):
        raise pytest.UsageError(
            'ai_host requires its own pytest process and file-backed database. '
            'Run ai_host tests separately from other modules; see '
            '.github/ai-governance/validation-lane-policy.md.'
        )
