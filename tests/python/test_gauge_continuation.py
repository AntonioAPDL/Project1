"""Continuation admission, quota pacing and analytic UTC averaging checks."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import json
from pathlib import Path
import sys
import tempfile

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
import gauge_history_continuation as c
import gauge_continuation_policy as policy
import gauge_boundary_candidate as boundary


@pytest.fixture
def permission():
    with tempfile.TemporaryDirectory(prefix='gauge_successor_test_', dir='/home/jaguir26') as directory:
        root = Path(directory)
        old = c.read(c.PREDECESSOR / 'permission.json')
        p = dict(kind='gauge_history_continuation_permission_v1', created_utc=c.now(),
            expires_utc=old['expires_utc'], predecessor_permission=c.identity(c.PREDECESSOR / 'permission.json'),
            predecessor_review=c.identity(c.FINAL), predecessor_schedule=c.identity(c.PREDECESSOR / 'schedule.json'),
            preparation=old['preparation'], source_view=old['source_view'],
            analysis_context=c.identity(c.PREDECESSOR / 'gauge.context.json'), candidate_root=str(root),
            selection=list(range(167, 335)), maximum_new_attempts=168, combined_attempt_ceiling=1329,
            combined_body_ceiling=old['maximum_body_reservations'] + 4 * c.runtime.MIB,
            combined_header_ceiling=old['maximum_header_reservations'] + 16384,
            minimum_request_interval_seconds=90, retained_envelope_bytes=2 * c.runtime.GIB,
            control_cap_bytes=32 * c.runtime.MIB, collection_only=True, automatic_retries=0,
            automatic_pagination=False, basis=c.identity(c.REPO / 'docs/model_audit/gauge_continuation_plan_20261214.md'),
            **c.FLAGS)
        spec = dict(component='gauge', credential_path=None, mode='provider', tls_fixture=None,
            selection=[167], preparation=p['preparation'], source_view=p['source_view'],
            analysis_context=p['analysis_context'], artifact_root=str(root / 'gauge.0167'))
        yield spec, p


def test_exact_residual_includes_failed_and_unattempted_windows(permission):
    spec, p = permission
    assert policy.permit(spec, {}, p) is p
    assert len(p['selection']) == 168 and p['selection'][0] == 167


@pytest.mark.parametrize('change', ['expiry', 'completed', 'scope', 'root', 'credentials',
    'attempts', 'body', 'header', 'pacing', 'retry', 'training', 'publication', 'source'])
def test_expansion_or_science_promotion_is_refused(permission, change):
    spec, p = deepcopy(permission)
    if change == 'expiry': p['expires_utc'] = datetime.now(timezone.utc).isoformat()
    if change == 'completed': spec['selection'] = [0]
    if change == 'scope': spec['component'] = 'nldas'
    if change == 'root': spec['artifact_root'] += '/elsewhere'
    if change == 'credentials': spec['credential_path'] = '/absent'
    if change == 'attempts': p['maximum_new_attempts'] += 1
    if change == 'body': p['combined_body_ceiling'] += 1
    if change == 'header': p['combined_header_ceiling'] += 1
    if change == 'pacing': p['minimum_request_interval_seconds'] = 1
    if change == 'retry': p['automatic_retries'] = 1
    if change == 'training': p['training_use_permitted'] = True
    if change == 'publication': p['historical_availability_established'] = True
    if change == 'source': p['source_view']['sha256'] = '0' * 64
    with pytest.raises(ValueError): policy.permit(spec, {}, p)


@pytest.mark.parametrize('headers,expected', [({}, 90), ({'X-RateLimit-Limit': '1000'}, 90),
    ({'X-RateLimit-Limit': '20'}, 225), ({'X-RateLimit-Remaining': '0'}, 3600)])
def test_observed_quota_can_only_slow_requests(tmp_path, headers, expected):
    path = tmp_path / 'ledger.jsonl'
    path.write_text(json.dumps(dict(event='response_headers', status=200, headers=headers)) + '\n')
    assert c.quota(path)['minimum_interval_seconds'] == expected


def test_rate_limit_response_cannot_qualify_a_resume(tmp_path):
    path = tmp_path / 'ledger.jsonl'
    path.write_text(json.dumps(dict(event='response_headers', status=429, headers={'Retry-After':'500'})))
    with pytest.raises(ValueError): c.quota(path)


def points(offset_minutes=0, linear=True):
    start = datetime(2000, 1, 1, tzinfo=timezone.utc)
    result = {}
    for k in range(-2, 99):
        t = start + timedelta(minutes=15*k + offset_minutes)
        value = Decimal(100) + Decimal((t - start).total_seconds()) / 3600 if linear else Decimal(100)
        result[t] = (value, '{"approval_status":"Approved","qualifier":[]}')
    return result


@pytest.mark.parametrize('offset', [0, 5, 10])
@pytest.mark.parametrize('linear', [False, True])
def test_analytic_daily_integrals_with_actual_or_interpolated_midnights(offset, linear):
    result = boundary.integrate(points(offset, linear), '2000-01-01')
    assert result['candidate_complete'] and Decimal(result['mean_discharge_cms']) == (Decimal(112) if linear else Decimal(100))
    assert len(result['interpolated_boundaries']) == (0 if offset == 0 else 2)
    assert boundary.clipped_segment_reference(points(offset, linear), '2000-01-01') == pytest.approx(float(result['mean_discharge_cms']), abs=1e-12)


@pytest.mark.parametrize('failure', ['left_extrapolation', 'right_extrapolation', 'long_gap', 'invalid', 'negative'])
def test_missing_days_and_extrapolation_are_not_manufactured(failure):
    p = points(5); stamps = sorted(p)
    if failure == 'left_extrapolation': p = {t:v for t,v in p.items() if t.date().isoformat() >= '2000-01-01'}
    if failure == 'right_extrapolation': p = {t:v for t,v in p.items() if t.date().isoformat() <= '2000-01-01'}
    if failure == 'long_gap':
        for t in stamps[20:26]: del p[t]
    if failure == 'invalid': p[stamps[30]] = (None, '{}')
    if failure == 'negative': p[stamps[30]] = (Decimal(-1), '{}')
    result = boundary.integrate(p, '2000-01-01')
    assert not result['candidate_complete'] and result['mean_discharge_cms'] is None
    assert boundary.clipped_segment_reference(p, '2000-01-01') is None


def test_empty_day_remains_missing():
    result = boundary.integrate({}, '2000-01-01')
    assert not result['candidate_complete'] and result['log1p_discharge'] is None
