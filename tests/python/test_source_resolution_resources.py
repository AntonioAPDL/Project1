"""New admission decisions cannot erase old obligations or extend authority."""
from datetime import datetime, timezone
from pathlib import Path
import sys
import pytest
sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'scripts'))
import source_resolution_resources as m


def prior():
    return dict(status='ALLOW', aggregate_ancillary_limit=144*m.MIB,
        projected_candidate_upper_bound=3*1024**3, unchanged_candidate_limit=4*1024**3,
        free_required=50*1024**3, free_bytes=80*1024**3)


def usage():
    return dict(logical_bytes=0, packets={k: 0 for k in m.ALLOCATIONS})


def test_supplement_retains_old_candidate_cap_and_reserve():
    p = prior(); r = m.decide(p, usage(), 16*m.MIB, 'nwm')
    assert r['aggregate_ancillary_limit'] == 168*m.MIB
    assert r['projected_candidate_upper_bound'] == p['projected_candidate_upper_bound'] + 24*m.MIB
    assert r['free_required'] == p['free_required'] + 24*m.MIB
    assert r['unchanged_candidate_limit'] == p['unchanged_candidate_limit']
    assert r['old_limits_or_clocks_changed'] is False


@pytest.mark.parametrize('packet,incoming', [('nwm',16*m.MIB+1),('evidence',4*m.MIB+1),
    ('unknown',0),('control',-1),('control',True)])
def test_invalid_or_excessive_packet_refused(packet, incoming):
    with pytest.raises(ValueError): m.decide(prior(), usage(), incoming, packet)


@pytest.mark.parametrize('field,value', [('aggregate_ancillary_limit',128*m.MIB),
    ('free_bytes',0),('projected_candidate_upper_bound',4*1024**3)])
def test_old_admission_or_reserve_cannot_be_relaxed(field, value):
    p = prior(); p[field] = value
    with pytest.raises(ValueError): m.decide(p, usage())


def test_existing_packet_usage_is_counted():
    u = usage(); u['packets']['nwm'] = u['logical_bytes'] = 15*m.MIB
    with pytest.raises(ValueError): m.decide(prior(), u, 2*m.MIB, 'nwm')
    assert m.decide(prior(), u, m.MIB, 'nwm')['free_required'] == prior()['free_required'] + 9*m.MIB


def test_inconsistent_usage_is_refused():
    u = usage(); u['logical_bytes'] = 1
    with pytest.raises(ValueError): m.decide(prior(), u)


def test_authority_scope_clock_and_plan_cannot_be_changed():
    expected = dict(expires_utc=m.EXPIRES, fitting_authorized=False, source={'sha256':'fixed'})
    plan = {'sha256':'plan'}; a = dict(**expected, plan=plan)
    now = datetime(2026,12,11,3,tzinfo=timezone.utc)
    m.validate_authority(a, expected, plan, now)
    for key, value in [('expires_utc','2026-12-12T20:00:00+00:00'), ('fitting_authorized',True),
            ('source',{'sha256':'changed'}), ('plan',{'sha256':'changed'})]:
        changed = dict(a); changed[key] = value
        with pytest.raises(ValueError): m.validate_authority(changed, expected, plan, now)
    with pytest.raises(ValueError): m.validate_authority(a, expected, plan,
        datetime(2026,12,11,20,tzinfo=timezone.utc))


def test_symlink_allocation_is_refused(tmp_path):
    link = tmp_path/'link'; link.symlink_to(tmp_path, target_is_directory=True)
    with pytest.raises(ValueError): m.measure(link)
