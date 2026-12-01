import pytest
from django.conf import settings
from django.utils import translation


@pytest.fixture(autouse=True)
def isolated_test_language():
    with translation.override(settings.LANGUAGE_CODE):
        yield
