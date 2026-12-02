import base64
from contextlib import contextmanager
from dataclasses import replace
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from project_management.app.api.capture_archive import CaptureArchiveService
from project_management.app.domain.capture_values import canonical_bytes
from project_management.app.domain.captures import ArchiveStorageConfig
from project_management.out.capture_archive import LocalArchiveRepositoryFactory
from project_management.tests.capture_archive_fixtures import ProjectApiStub
from project_management.tests.summary_fixtures import SummaryScenario


@contextmanager
def legacy_summary_archive():
    fixture = json.loads((Path(__file__).parent / 'fixtures' / 'summary-legacy-history.json').read_text())
    scenario = SummaryScenario()
    scenario.setUp()
    scenario.project = replace(
        scenario.project, id=fixture['project_id'],
        created_at=datetime.fromisoformat(fixture['project_created_at']),
    )
    scenario.stage = replace(
        scenario.stage, id=fixture['stage_id'],
        created_at=datetime.fromisoformat(fixture['stage_created_at']),
    )
    with TemporaryDirectory(prefix='summary-legacy-') as temporary:
        root = Path(temporary) / 'archive-root'
        root.mkdir()
        config = ArchiveStorageConfig(root, 'Archive Test', 'archive@example.test', scenario.limits())
        factory = LocalArchiveRepositoryFactory()
        native = factory.open(config, scenario.project, scenario.stage, scenario.actor.subject)
        (root / 'archive-root.json').write_bytes(canonical_bytes({
            **fixture['root_identity'], 'canonical_root': str(root),
        }))
        native._ensure_root_identity()
        native._ensure_git_repository()
        for relative, record in fixture['files'].items():
            path = root / relative
            assert path.resolve().is_relative_to(root.resolve())
            content = base64.b64decode(record['base64'], validate=True)
            assert hashlib.sha256(content).hexdigest() == record['sha256']
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
        repository = scenario.archive_path(root)
        subprocess.run(
            ['git', '-C', str(repository), 'fast-import', '--quiet'],
            input=base64.b64decode(fixture['git_export'], validate=True),
            check=True, capture_output=True, timeout=30,
            env={key: value for key, value in os.environ.items() if not key.upper().startswith('GIT_')},
        )
        scenario.git(repository, 'read-tree', 'main')
        assert scenario.git_text(repository, 'rev-parse', 'main') == fixture['git_head']
        archive = CaptureArchiveService(
            ProjectApiStub(scenario.project, scenario.stage), factory, config,
        )
        yield scenario, root, archive, fixture
