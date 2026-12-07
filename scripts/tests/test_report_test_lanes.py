from pathlib import Path
import subprocess
import sys

import pytest


ROOT = Path(__file__).resolve().parents[2]
HOST = 'ai_host/tests/test_publication_boundaries.py'
REPORTING = 'project_management/tests/test_summary_delta.py'


def run_lane(*selectors):
    return subprocess.run(
        [
            sys.executable, '-I', '-B', 'scripts/validation/run_report_authoring_tests.py',
            *selectors, '-q', '--tb=short', '-p', 'no:cacheprovider',
            '-o', 'asyncio_default_fixture_loop_scope=function',
        ],
        cwd=ROOT, capture_output=True, text=True, timeout=90,
    )


@pytest.mark.parametrize('selectors', [(HOST, REPORTING), (REPORTING, HOST)])
def test_mixed_host_and_reporting_lanes_refuse_before_execution(selectors):
    result = run_lane(*selectors)
    assert result.returncode == 4, result.stdout + result.stderr
    assert 'ai_host requires its own pytest process' in result.stderr
    assert 'passed' not in result.stdout


@pytest.mark.parametrize('selector', ['ai_host/tests/test_publication_contention.py', REPORTING])
def test_separate_lanes_still_execute(selector):
    result = run_lane(selector)
    assert result.returncode == 0, result.stdout + result.stderr
    assert 'passed' in result.stdout


def test_deselected_other_lane_does_not_block_host_execution():
    result = run_lane(HOST, REPORTING, '-k', 'publication_boundaries')
    assert result.returncode == 0, result.stdout + result.stderr
    assert 'passed' in result.stdout


def test_repository_runner_supports_isolated_django_check():
    result = subprocess.run(
        [sys.executable, '-I', '-B', 'scripts/validation/run_report_authoring_tests.py',
         '--django-check'],
        cwd=ROOT, capture_output=True, text=True, timeout=90,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert 'System check identified no issues' in result.stdout
