"""Known-boundary checks; no provider requests, credentials or large buffers."""
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'scripts'))
import capture_gdex_cfs_outputs as mod


def item(size):
    return {'bytes': size, 'filename': 'subset.grb2',
            'url': 'https://request.gdex.ucar.edu/dsrqst/FIXTURE1234567/subset.grb2'}


def test_largest_accepted_payload_has_a_valid_exact_response_reservation():
    result = mod.native_task('fixture', 0, item(4*1024**2-1))
    assert result['listed_bytes'] == 4*1024**2-1
    assert result['max_body_bytes'] == mod.capture.MAXIMUM_RESPONSE_BYTES
    assert mod.capture._validate_task(result) == result


@pytest.mark.parametrize('size', [4*1024**2, 4*1024**2+1, 0, -1, True, 375.0])
def test_invalid_payload_cannot_be_sealed_as_a_future_capture(size):
    with pytest.raises(ValueError, match='EOF_reservation'):
        mod.native_task('fixture', 0, item(size))


def test_generated_task_is_validated_against_actual_collector_host_rules():
    value = item(375)
    value['url'] = 'https://unregistered.invalid/subset.grb2'
    with pytest.raises(ValueError, match='allowlist'):
        mod.native_task('fixture', 0, value)
