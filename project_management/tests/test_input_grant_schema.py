"""Isolated Django integration checks, run only via the no-dotenv owned runner."""

from io import StringIO

from django.core.management import call_command
import pytest


@pytest.mark.django_db
def test_input_grant_migration_state_and_django_check():
    call_command('check', stdout=StringIO())
    # check=True exits nonzero if the registered model state needs another migration.
    call_command('makemigrations', 'project_management', check=True, dry_run=True,
                 interactive=False, stdout=StringIO())
