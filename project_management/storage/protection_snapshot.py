"""One selected Django transaction, followed by the existing archive writer locks."""
from contextlib import ExitStack, contextmanager
from datetime import UTC, datetime

from django.db import connections, OperationalError, transaction
from django.db.models import F

from project_management.app.domain.protection import ProtectionError
from project_management.app.domain.captures import ArchiveError
from project_management.models import Project, ProjectStage
from project_management.storage.locks import exclusive_lock
from project_management.storage.protection_schema import validate_schema


def require_deadline(deadline):
    if deadline.tzinfo is None or datetime.now(UTC) >= deadline:
        raise ProtectionError('PROTECTION_DEADLINE_EXCEEDED')


@contextmanager
def hold_snapshot(project_api, archive, actor, project_id, *, deadline_at):
    connection = connections['default']
    if connection.vendor != 'sqlite':
        raise ProtectionError('PROTECTION_SCHEMA_UNSUPPORTED')
    connection.ensure_connection()
    with connection.cursor() as cursor:
        previous = cursor.execute('PRAGMA busy_timeout').fetchone()[0]
        cursor.execute('PRAGMA busy_timeout=0')
    try:
        require_deadline(deadline_at)
        with transaction.atomic(using=connection.alias):
            validate_schema(connection.connection)
            if Project.objects.using(connection.alias).filter(
                pk=project_id, owner_subject=actor.subject,
            ).update(revision=F('revision')) != 1:
                raise ProtectionError('PROTECTION_NOT_AUTHORIZED')
            stages = tuple(ProjectStage.objects.using(connection.alias).filter(
                project_id=project_id,
            ).order_by('id').values_list('id', flat=True))
            with ExitStack() as locks:
                locks.enter_context(exclusive_lock(archive.config.root / 'budget.lock'))
                for stage in stages:
                    runtime = archive.config.root / 'projects' / str(project_id) / 'stages' / str(stage) / 'runtime'
                    if runtime.exists():
                        locks.enter_context(exclusive_lock(runtime / 'archive.lock'))
                require_deadline(deadline_at)
                yield connection
                require_deadline(deadline_at)
    except OperationalError:
        raise ProtectionError('PROTECTION_BUSY') from None
    except ArchiveError as error:
        raise ProtectionError('PROTECTION_BUSY' if error.code == 'ARCHIVE_BUSY'
                              else 'PROTECTION_SOURCE_UNAVAILABLE') from None
    finally:
        with connection.cursor() as cursor:
            cursor.execute(f'PRAGMA busy_timeout={int(previous)}')
