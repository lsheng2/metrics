import pytest
from django.conf import settings
from django.utils import translation


@pytest.mark.parametrize('language', ['zh-hans', 'fr'])
def test_each_case_starts_with_the_configured_language(language):
    assert translation.get_language() == settings.LANGUAGE_CODE
    # Leave a different locale active so the next case exercises test isolation.
    translation.activate(language)
