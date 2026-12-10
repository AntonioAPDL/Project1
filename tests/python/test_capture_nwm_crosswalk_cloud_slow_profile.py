"""A changed wall-time profile preserves prior attempts and checks URL expiry."""
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'scripts'))
import capture_nwm_crosswalk_cloud_slow_profile as m
import capture_nwm_crosswalk_cloud as cloud
from test_capture_nwm_crosswalk_cloud import packet as cloud_prerequisite


class FrozenDate(datetime):
    @classmethod
    def now(cls, tz=None):
        return datetime(2026, 12, 10, 23, 0, tzinfo=timezone.utc)


@pytest.fixture
def profile(cloud_prerequisite, monkeypatch):
    root, delivery_receipt = cloud_prerequisite
    monkeypatch.setattr(m, 'datetime', FrozenDate)
    d = json.loads(delivery_receipt.read_text())
    d['response']['headers']['Location'] = ('https://'+cloud.HOST+cloud.OBJECT_PATH+
        '?X-Amz-Date=20261210T230000Z&X-Amz-Expires=3600&X-Amz-Signature=fixture_only')
    delivery_receipt.write_text(json.dumps(d))
    pa = root/'cloud90.authority.json'
    pa.write_text(json.dumps(cloud.authority()))
    old = root/'nwm/cloud_r01/receipt.json'
    old.parent.mkdir()
    old.write_text(json.dumps(dict(kind='targeted_nwm_crosswalk_cloud_capture_v1',
        authority=m.resources.identity(pa), status='HOLD', response=dict(status=200),
        accounting_settled=True, full_native_response_retained=False,
        costs=dict(body=614400, header=1079, uncertain_body=222880, uncertain_header=0))))
    monkeypatch.setattr(m, 'OLD', old)
    monkeypatch.setattr(m, 'OUTPUT', root/'nwm/cloud_r02')
    return root, old


@pytest.mark.parametrize('query', [
    'X-Amz-Date=20261210T230000Z&X-Amz-Expires=3600',
    'X-Goog-Date=20261210T230000Z&X-Goog-Expires=3600',
    'Expires=1796947200',
])
def test_signature_timing_without_inspecting_signature(query):
    result = m.signed_expiry('https://example.test/object?'+query+'&signature=fixture_only')
    assert result.tzinfo == timezone.utc
    if not query.startswith('Expires='):
        assert result == datetime(2026, 12, 11, 0, 0, tzinfo=timezone.utc)


@pytest.mark.parametrize('query', [
    'unknown=1', 'X-Amz-Date=20261210T230000Z',
    'X-Amz-Date=20261210T230000Z&X-Amz-Expires=0',
    'X-Amz-Date=20261210T230000Z&X-Amz-Expires=9999999',
    'X-Amz-Date=20261210T230000Z&X-Amz-Expires=3600&X-Amz-Expires=7200',
    'X-Amz-Date=20261210T230000Z&X-Amz-Expires=3600&Expires=1796947200',
])
def test_missing_ambiguous_or_unbounded_signature_timing_refused(query):
    with pytest.raises(ValueError):
        m.signed_expiry('https://example.test/object?'+query)


def test_240_second_authority_preserves_all_old_charges_sources_and_url(profile):
    root, old = profile
    before = old.read_bytes()
    previous = json.loads((root/'cloud90.authority.json').read_text())
    a = m.authority()
    assert a['seconds'] == 240 and a['output'] == str(root/'nwm/cloud_r02')
    assert a['url'] == previous['url'] and a['body_cap'] == previous['body_cap'] == 600*1024
    assert a['header_cap'] == 16384 and a['redirects'] is a['retries'] is False
    assert a['prior_failed_costs'] == dict(body=614400, header=1079, uncertain_body=222880, uncertain_header=0)
    assert a['cloud_adapter_source'] == previous['source']
    assert a['transport_source'] == previous['transport_source']
    assert a['delivery_adapter_source'] == previous['delivery_adapter_source']
    assert a['signed_object_expiry_utc'] == '2026-12-11T00:00:00+00:00'
    assert a['expires_utc'] == a['signed_object_expiry_utc']
    assert old.read_bytes() == before


def test_insufficient_signed_url_lifetime_refuses_before_acquisition(profile, monkeypatch):
    class Late(FrozenDate):
        @classmethod
        def now(cls, tz=None):
            return datetime(2026, 12, 10, 23, 56, tzinfo=timezone.utc)
    monkeypatch.setattr(m, 'datetime', Late)
    with pytest.raises(ValueError, match='insufficient room'):
        m.authority()


def test_prior_uncertainty_cannot_be_reset(profile):
    root, old = profile
    d = json.loads(old.read_text())
    d['costs']['uncertain_body'] = 0
    old.write_text(json.dumps(d))
    with pytest.raises(ValueError, match='finite-stop accounting'):
        m.authority()


def test_changed_new_limits_or_query_refused_before_executor(profile, monkeypatch):
    root, old = profile
    path = root/'profile.authority.json'
    a = m.authority()
    a['seconds'] = 241
    path.write_text(json.dumps(a))
    with pytest.raises(ValueError, match='Exact slower cloud-profile authority'):
        m.execute(path)
    assert not m.OUTPUT.exists()
