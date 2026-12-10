"""Detect read-only configuration for IO routing only; never custody authorization."""
from urllib.parse import parse_qs, urlsplit

from django.db import connections


def is_readonly_catalog():
    connection = connections['default']
    name = connection.settings_dict['NAME']
    if (connection.vendor != 'sqlite' or not isinstance(name, str)
            or connection.settings_dict.get('OPTIONS', {}).get('uri') is not True):
        return False
    parsed = urlsplit(name)
    return parsed.scheme == 'file' and parse_qs(parsed.query).get('mode') == ['ro']
