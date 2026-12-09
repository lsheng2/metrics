"""Metadata is explicit captured data, never an identity parsed from a URI."""

from dataclasses import FrozenInstanceError
import pytest

from project_management.app.domain.attachment_grants import observed_metadata
from project_management.app.domain.input_grants import InputGrantError


@pytest.mark.parametrize('changes', [
    {'id': None}, {'id': 10000}, {'id': '010000'}, {'id': '0'}, {'id': '１２'},
    {'id': 'https://tracker.example.test/10000'}, {'id': '1' * 65},
    {'size': True}, {'size': -1}, {'size': '3'}, {'filename': ''},
    {'mimeType': None}, {'content': ''},
])
def test_malformed_metadata_cannot_supply_attachment_authority(changes):
    value = dict(id='10000', filename='../data.bin', size=3,
                 mimeType='application/octet-stream', content='https://tracker.example.test/10000')
    with pytest.raises(InputGrantError) as denied:
        observed_metadata({**value, **changes})
    assert denied.value.code == 'INPUT_GRANT_TARGET_INVALID'


def test_filename_is_data_and_owner_metadata_is_frozen():
    value = observed_metadata(dict(id='10000', filename='../data.bin', size=0,
                                   mimeType='text/html', content='https://tracker.example.test/10000'))
    assert value.filename == '../data.bin' and value.size_bytes == 0
    assert not hasattr(value, '__dict__')
    with pytest.raises(FrozenInstanceError):
        value.filename = 'changed'
