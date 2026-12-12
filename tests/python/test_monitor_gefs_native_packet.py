"""Offline whole-packet reconciliation; no production requests or signals."""
import copy
import csv
from datetime import date, timedelta
import importlib.util
import io
import json
import math
from pathlib import Path
import subprocess
import sys

import pytest

SOURCE = Path(__file__).resolve().parents[2]/'scripts/monitor_gefs_native_packet.py'
spec = importlib.util.spec_from_file_location('monitor_native_tests', SOURCE)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


def fixture():
    days = [(date(2020, 9, 26)+timedelta(days=i)).isoformat() for i in range(120)]
    pilot_indices = {0, 1, 97, 98}
    cached_indices = {day*16+j for day in (0, 4, 97, 98) for j in range(8)}
    missing_q, missing_r = divmod(176323460, 1888)
    cache_q, cache_r = divmod(3080842, 32)
    fields = []; daily = []; cache_n = missing_n = 0
    cell = dict(index=76796, lat=37., lon=238.)
    for i, target in enumerate(days):
        sources = []
        for j in range(16):
            n = i*16+j; key = f'{n:064x}'; cached = n in cached_indices
            if cached:
                length = cache_q+(cache_n < cache_r); cache_n += 1
            else:
                length = missing_q+(missing_n < missing_r); missing_n += 1
            sha = f'{n+1920:064x}'
            fields.append(dict(field_id=key, target_date=target,
                range=dict(start=0, end=length-1),
                cache=dict(payload=dict(sha256=sha)) if cached else None))
            sources.append(dict(field_id=key, bytes=length, sha256=sha))
        stamp = date.fromisoformat(target)
        daily.append(dict(target_date=target, weather_issue_date=(stamp-timedelta(days=2)).isoformat(),
            interval_start_utc=target+'T00:00:00Z', interval_end_utc=(stamp+timedelta(days=1)).isoformat()+'T00:00:00Z',
            native_endpoints_hours=[54, 60, 66, 72], cell=cell.copy(),
            source_fields=sources, native_field_count=16, ppt_mm=.1, soil_m3_m3=.3,
            log1p_ppt_mm=math.log1p(.1), log1p_soil_m3_m3=math.log1p(.3),
            physical_values_exact=dict(APCP='1/10', SOILW='3/10'),
            role_daily_values=dict(APCP=dict(control=.1, provider_perturbed_mean=.1),
                                   SOILW=dict(control=.3, provider_perturbed_mean=.3)),
            encoding_absolute_bounds=dict(APCP=.01, SOILW=.001), grid_section_md5='a'*32,
            historical_publication_proven=False, source_edition_qualified=False,
            source_adopted=False, input_release_promoted=False, model_fits_started=0))
    groups = ([x for i, x in enumerate(daily) if i in pilot_indices],
              [x for i, x in enumerate(daily) if i not in pilot_indices])
    acceptances = []
    for stage, selected in zip(('pilot', 'remaining'), groups):
        ids = [ref['field_id'] for day in selected for ref in day['source_fields']]
        subset = [x for x in fields if x['field_id'] in set(ids) and x['cache'] is None]
        acceptances.append(dict(stage=stage, status='PASS_TECHNICAL_NATIVE_PILOT' if stage == 'pilot' else 'PASS_TECHNICAL_NATIVE_PACKET',
            manifest=dict(path='/fixture/manifest.json', bytes=1, sha256='a'*64),
            field_ids=ids, fields=len(ids), days=len(selected), independent_raw_replay=True,
            independent_daily_replay=dict(status='PASS'), costs=dict(requests=len(subset), completed=len(subset),
                unsettled_requests=0, body_reserved_or_consumed_bytes=sum(x['range']['end']+1 for x in subset),
                conservative_header_bytes=100*len(subset)),
            source_adopted=False, input_release_promoted=False, fitting_authorized=False,
            model_fits_started=0, old_allowances_reset=False, article_changed=False))
    manifest = dict(fields=fields, fixed_spatial_operator=cell, costs=dict(exact_missing_GETs=1888,
        exact_missing_body_bytes=176323460, verified_cache_body_bytes=3080842))
    return manifest, *acceptances, *groups


def test_complete_domain_costs_and_sorted_daily_products():
    args = fixture()
    summary, ordered = m.reconcile(*args)
    assert summary['fields'] == 1920 and summary['days'] == 120
    assert summary['native_requests'] == 1888 and summary['source_body_bytes'] == 176323460
    assert summary['reused_fields'] == 32 and summary['reused_bytes'] == 3080842
    assert ordered[0]['target_date'] == '2020-09-26' and ordered[-1]['target_date'] == '2021-01-23'
    assert summary['source_adopted'] is False and summary['model_fits_started'] == 0


@pytest.mark.parametrize('key,value', [('requests', -1), ('requests', True), ('completed', 0),
    ('unsettled_requests', 1), ('body_reserved_or_consumed_bytes', 0), ('conservative_header_bytes', -1),
    ('conservative_header_bytes', 17*1024**2)])
def test_bad_or_changed_native_costs_refused(key, value):
    args = fixture(); args[2]['costs'][key] = value
    with pytest.raises(ValueError):
        m.reconcile(*args)


@pytest.mark.parametrize('key,value', [('source_adopted', True), ('input_release_promoted', True),
    ('fitting_authorized', True), ('article_changed', True), ('model_fits_started', False),
    ('model_fits_started', 1), ('old_allowances_reset', True), ('source_adopted', 0)])
def test_adoption_fitting_or_ambiguous_permission_flags_refused(key, value):
    args = fixture(); args[1][key] = value
    with pytest.raises(ValueError, match='adoption or fitting'):
        m.reconcile(*args)


@pytest.mark.parametrize('mutation', [
    lambda a: a[2]['field_ids'].__setitem__(0, a[1]['field_ids'][0]),
    lambda a: a[2]['field_ids'].__setitem__(0, a[2]['field_ids'][1]),
    lambda a: a[0]['fields'].pop(),
    lambda a: a[4].pop(),
    lambda a: a[4][0].update(target_date='2020-09-26'),
    lambda a: a[4][0]['source_fields'].__setitem__(0, a[4][1]['source_fields'][0]),
    lambda a: a[4][0]['source_fields'][0].update(bytes=1),
    lambda a: a[3][0]['source_fields'][0].update(sha256='changed'),
])
def test_overlapping_missing_or_changed_domains_refused(mutation):
    args = fixture(); mutation(args)
    with pytest.raises(ValueError):
        m.reconcile(*args)


@pytest.mark.parametrize('key,value', [('ppt_mm', -.1), ('soil_m3_m3', 1.1),
    ('ppt_mm', float('nan')), ('ppt_mm', True), ('log1p_ppt_mm', .2),
    ('physical_values_exact', {'APCP': '1/5', 'SOILW': '3/10'}),
    ('native_endpoints_hours', [48, 54, 60, 66]), ('cell', dict(index=1, lat=36.5, lon=238.)),
    ('interval_start_utc', '2020-09-26T01:00:00Z'), ('weather_issue_date', '2020-09-25'),
    ('historical_publication_proven', True), ('source_edition_qualified', True)])
def test_daily_physical_log_time_space_or_publication_changes_refused(key, value):
    args = fixture(); args[3][0][key] = value
    with pytest.raises(ValueError):
        m.reconcile(*args)


def test_manifest_costs_must_match_fresh_stage_totals():
    args = fixture(); args[0]['costs']['exact_missing_body_bytes'] += 1
    with pytest.raises(ValueError, match='offline manifest'):
        m.reconcile(*args)


def test_csv_contains_physical_and_log1p_values_with_units():
    _, days = m.reconcile(*fixture())
    rows = list(csv.DictReader(io.StringIO(m.daily_csv(days).decode())))
    assert len(rows) == 120 and len(m.daily_csv(days)) < 128*1024
    assert float(rows[0]['log1p_ppt_mm']) == math.log1p(float(rows[0]['ppt_mm']))
    assert float(rows[0]['soil_m3_m3']) == .3
    assert rows[0]['native_field_count'] == '16' and len(rows[0]['source_field_ids_sha256']) == 64


def test_existing_acceptance_preserves_original_identity_when_only_audit_time_differs(tmp_path):
    path = tmp_path/'accepted.json'; old = dict(status='PASS', observed_utc='earlier')
    m.write_new(path, old)
    new = dict(status='PASS', observed_utc='later')
    result = m.existing_acceptance(path, new, m)
    assert result == m.identity(path) and m.read(path) == old
    with pytest.raises(ValueError, match='acceptance changed'):
        m.existing_acceptance(path, dict(status='HOLD', observed_utc='later'), m)


def test_outputs_are_exclusive_and_bounded(tmp_path):
    path = tmp_path/'result.json'
    m.write_new(path, {'status': 'PASS'})
    with pytest.raises(FileExistsError):
        m.write_new(path, {'status': 'PASS'})
    with pytest.raises(ValueError):
        m.write_new(tmp_path/'nan.json', {'value': float('nan')})


def test_duplicate_json_and_symlink_rejected(tmp_path):
    path = tmp_path/'body.json'; path.write_text('{"a":1,"a":2}')
    with pytest.raises(ValueError, match='Duplicate'):
        m.read(path)
    link = tmp_path/'alias'; link.symlink_to(path)
    with pytest.raises(ValueError):
        m.identity(link)


@pytest.mark.parametrize('event', ['socket.connect', 'socket.getaddrinfo', 'socket.gethostbyname',
    'socket.gethostbyaddr', 'socket.sendto', 'http.client.connect', 'subprocess.Popen',
    'os.system', 'os.posix_spawn', 'os.fork', 'os.exec', 'os.kill', 'os.killpg', 'signal.pidfd_send_signal'])
def test_run_audit_refuses_network_spawn_and_external_signals(event):
    with pytest.raises(ValueError, match='cannot contact'):
        m.offline_audit(event, ())
    m.offline_audit('open', ())


def test_acceptances_cannot_mix_manifest_identities():
    args = fixture(); args[2]['manifest']['sha256'] = 'b'*64
    with pytest.raises(ValueError, match='manifests differ'):
        m.reconcile(*args)


def test_installed_audit_hook_blocks_local_socket_before_connecting():
    # An isolated interpreter makes the irreversible hook safe for pytest.
    # socket.connect emits its Python audit event before issuing the system
    # call; a loopback endpoint is used only to check that this event is denied.
    program = '''
import importlib.util, socket, sys
spec=importlib.util.spec_from_file_location('observer',sys.argv[1])
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
sys.addaudithook(m.offline_audit)
sock=socket.socket()
try:
    sock.connect(('127.0.0.1',9))
except ValueError as error:
    assert 'cannot contact' in str(error)
    print('BLOCKED_BEFORE_CONNECT')
else:
    raise AssertionError('Connection was not denied')
finally:
    sock.close()
'''
    result = subprocess.run([sys.executable, '-B', '-c', program, str(SOURCE)],
                            capture_output=True, text=True, timeout=10, check=True)
    assert result.stdout.strip() == 'BLOCKED_BEFORE_CONNECT' and result.stderr == ''
