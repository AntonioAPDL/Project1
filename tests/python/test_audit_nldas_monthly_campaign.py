"""Independent monthly evidence checks use small fictional files only."""
import gzip
import hashlib
import http.client
import io
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
import socket
import sys
import time

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
import audit_nldas_monthly_campaign as m


@pytest.fixture(autouse=True)
def no_network_or_credentials(monkeypatch):
    monkeypatch.setattr(socket, 'socket', lambda *a, **k: pytest.fail('No audit network permitted'))
    import netrc
    monkeypatch.setattr(netrc, 'netrc', lambda *a, **k: pytest.fail('No audit credentials permitted'))


def identity(path):
    raw = path.read_bytes()
    return dict(path=str(path), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def native_csv(role='precipitation', month='1993-01'):
    chunk = next(x for x in m.canonical_months() if x['month'] == month)
    rain = role == 'precipitation'
    first = datetime.fromisoformat(chunk['rain_first_hour_utc' if rain else 'soil_first_hour_utc'].replace('Z', '+00:00'))
    rows = chunk['rain_hourly_values' if rain else 'soil_hourly_values']
    meta = dict(prod_name='NLDAS_FORA0125_H.2.0' if rain else 'NLDAS_NOAH0125_H.2.0',
        doi='10.5067/THUF4J1RLSYG' if rain else '10.5067/T4OW83T8EXDO',
        param_short_name='Rainf' if rain else 'SoilM_0_10cm', unit='kg m-2', undef='-9999',
        begin_time=first.strftime('%Y-%m-%d %H:%M:%S'),
        end_time=chunk['rain_last_hour_utc'].removesuffix('Z').replace('T', ' '),
        lat='37.0625', lon='-122.0625', lat_resolution='0.125', lon_resolution='0.125')
    text = ''.join(k + ',' + v + '\n' for k, v in meta.items()) + '\nTimestamp (UTC),Data\n'
    text += ''.join((first + timedelta(hours=i)).isoformat() + (',0.5\n' if rain else ',20\n') for i in range(rows))
    return text.encode(), chunk


def artifact(tmp_path, raw, *, complete=True, representation='decoded_http_entity', status=200):
    path = tmp_path / 'native.gz'
    path.write_bytes(gzip.compress(raw, mtime=0))
    return dict(representation=representation, complete=complete, http_status=status,
        raw_bytes=len(raw), raw_sha256=m.digest(raw), gzip=identity(path))


def test_canonical_calendar_and_exact_no_retry_attempts():
    months = m.canonical_months()
    assert len(months) == 333 and sum(x['target_days'] for x in months) == 10130
    expected = [m.expected_request(i) for i in range(999)]
    assert len({x['attempt_id'] for x in expected}) == 999
    assert sum(x['body_reservation'] for x in expected) == 49102848
    assert sum(x['header_reservation'] for x in expected) == 16367616
    assert expected[0]['attempt_id'] == 'prefix.199301.earthdata_auth'
    assert expected[-1]['attempt_id'] == 'prefix.202009.soil'
    assert '2020-09-26T00%3A00%3A00' in expected[-1]['url']


@pytest.mark.parametrize('index', [-1, 999, True, 1.0, '1'])
def test_invalid_canonical_attempt_index_refused(index):
    with pytest.raises(ValueError):
        m.expected_request(index)


@pytest.mark.parametrize('month,days', [('1993-01', 31), ('2000-02', 29), ('2020-09', 25)])
@pytest.mark.parametrize('role', ['precipitation', 'soil'])
def test_exact_ordinary_leap_and_final_calendars_with_blank_separator(month, days, role):
    raw, chunk = native_csv(role, month)
    result = m.strict_daily(raw, role, chunk['target_start'], chunk['target_end'])
    assert len(result['daily']) == days and result['empty_csv_rows_skipped'] == 1
    assert result['daily'][0]['physical_value'] == ('12.0' if role == 'precipitation' else '0.2')
    assert not result['source_adopted'] and not result['historical_publication_proven']


@pytest.mark.parametrize('damage', ['one_column', 'broken_quote', 'three_columns', 'missing_hour', 'duplicate_hour',
    'wrong_point', 'wrong_doi', 'wrong_units', 'wrong_product', 'wrong_range', 'negative', 'nonfinite'])
def test_native_parser_rejects_malformed_nonblank_rows_and_scientific_changes(damage):
    raw, chunk = native_csv()
    if damage == 'one_column':
        rows = raw.splitlines(keepends=True)
        raw = b''.join(rows[:-1] + [b'NONBLANK_GARBAGE\n'] + rows[-1:])
    elif damage == 'broken_quote':
        raw += b'"unterminated\n'
    elif damage == 'three_columns':
        raw += b'not,a,valid-row\n'
    elif damage == 'missing_hour':
        raw = b'\n'.join(raw.splitlines()[:-1]) + b'\n'
    elif damage == 'duplicate_hour':
        raw += raw.splitlines()[-1] + b'\n'
    elif damage == 'wrong_point':
        raw = raw.replace(b'lat,37.0625', b'lat,37.1875')
    elif damage == 'wrong_doi':
        raw = raw.replace(b'10.5067/THUF4J1RLSYG', b'10.5067/WRONG')
    elif damage == 'wrong_units':
        raw = raw.replace(b'unit,kg m-2', b'unit,mm')
    elif damage == 'wrong_product':
        raw = raw.replace(b'NLDAS_FORA0125_H.2.0', b'NLDAS_NOAH0125_H.2.0')
    elif damage == 'wrong_range':
        raw = raw.replace(b'end_time,1993-02-01', b'end_time,1993-02-02')
    elif damage == 'negative':
        raw = raw.replace(b',0.5\n', b',-1\n', 1)
    else:
        raw = raw.replace(b',0.5\n', b',NaN\n', 1)
    with pytest.raises((ValueError, ArithmeticError)):
        m.strict_daily(raw, 'precipitation', chunk['target_start'], chunk['target_end'])


def test_exact_bounded_gzip_identity_and_partial_wire_tag(tmp_path):
    raw = b'3\r\nabc\r\n'
    descriptor = artifact(tmp_path, raw, complete=False, representation='http_body_wire_prefix')
    assert m.read_native_descriptor(descriptor, tmp_path) == raw


@pytest.mark.parametrize('damage', ['gzip_hash', 'raw_hash', 'raw_count', 'concatenated', 'trailing', 'truncated',
    'expanded', 'packed_oversize', 'complete_wire', 'status_bool', 'path_escape', 'symlink', 'hardlink'])
def test_native_artifact_damage_and_aliases_refused(tmp_path, damage):
    descriptor = artifact(tmp_path, b'public native')
    path = Path(descriptor['gzip']['path'])
    if damage == 'gzip_hash':
        descriptor['gzip']['sha256'] = '0' * 64
    elif damage == 'raw_hash':
        descriptor['raw_sha256'] = '0' * 64
    elif damage == 'raw_count':
        descriptor['raw_bytes'] += 1
    elif damage in ('concatenated', 'trailing', 'truncated', 'expanded', 'packed_oversize'):
        packed = path.read_bytes()
        if damage == 'concatenated': packed += gzip.compress(b'second', mtime=0)
        elif damage == 'trailing': packed += b'extra'
        elif damage == 'truncated': packed = packed[:-1]
        elif damage == 'expanded': packed = gzip.compress(b'x' * 65537, mtime=0)
        else: packed = b'x' * 65537
        path.write_bytes(packed)
        descriptor['gzip'] = identity(path)
    elif damage == 'complete_wire':
        descriptor['representation'] = 'http_body_wire_prefix'
    elif damage == 'status_bool':
        descriptor['http_status'] = True
    elif damage == 'path_escape':
        descriptor['gzip']['path'] = str(tmp_path.parent / 'outside.gz')
    elif damage == 'symlink':
        link = tmp_path / 'alias.gz'; link.symlink_to(path); descriptor['gzip'] = identity(link)
    else:
        import os
        os.link(path, tmp_path / 'alias.gz')
    with pytest.raises((ValueError, OSError)):
        m.read_native_descriptor(descriptor, tmp_path)


def test_safe_selected_headers_and_duplicate_json_keys(tmp_path):
    path = tmp_path / 'headers.json'
    value = dict(schema_version=1, status=200, headers={'content-type': 'text/csv'}, known_secrets_guard_applied=True)
    path.write_text(json.dumps(value))
    assert m.read_headers(identity(path), tmp_path, 200) == value
    value['headers']['set-cookie'] = 'fixture-secret'
    path.write_text(json.dumps(value))
    with pytest.raises(ValueError): m.read_headers(identity(path), tmp_path, 200)
    path.write_bytes(b'{"schema_version":1,"schema_version":1}')
    with pytest.raises(ValueError): m.read_headers(identity(path), tmp_path, 200)


FLAGS = dict(full_prefix_native_history_qualified=False, production_executor_ready=False,
    acquisition_authorized=False, source_adopted=False, fitting_authorized=False, model_fits_started=0)


def publish(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes((json.dumps(value, sort_keys=True, separators=(',', ':')) + '\n').encode())
    return identity(path)


def journal_bytes(expected, body_bytes, *, clean=True, uncertain=0):
    base = dict(schema_version=1, at_utc='2026-12-12T04:30:00+00:00',
        attempt_id=expected['attempt_id'], task_id=expected['task_id'])
    events = [dict(base, event='request', **{key: expected[key] for key in
        ('method', 'url', 'body_reservation', 'header_reservation', 'private_response')}),
        dict(base, event='response_headers', status=200, headers={}),
        dict(base, event='request_settled', clean=clean, body_wire_bytes=body_bytes,
            header_bytes=120, uncertain_body_bytes=uncertain, uncertain_header_bytes=0)]
    return b''.join((json.dumps(event, sort_keys=True, separators=(',', ':')) + '\n').encode() for event in events)


def monthly_receipt(tmp_path, month_index=0):
    month = m.canonical_months()[month_index]
    cumulative = {key: 0 for key in m.COST_KEYS}
    retained = {key: 0 for key in m.STORAGE_CAPS}
    rows = []
    for offset in range(3):
        index = month_index * 3 + offset
        expected = m.expected_request(index)
        private = expected['private_response']
        directory = tmp_path / ('month=' + month['month']) / expected['task_id']
        directory.mkdir(parents=True)
        reservation = dict(attempts=1, body=expected['body_reservation'], header=16384,
            uncertain_body=expected['body_reservation'], uncertain_header=16384)
        intent = publish(directory / 'intent.json', dict(kind='nldas_monthly_campaign_intent_v1',
            index=index, expected=expected, costs_before=dict(cumulative), reservation=reservation))
        raw, chunk = (b'private-not-persisted', month) if private else native_csv(expected['task_id'], month['month'])
        journal = directory / 'journal.jsonl'
        journal.write_bytes(journal_bytes(expected, len(raw)))
        native = safe_headers = daily = None
        helper_retention = dict(native_bytes=0, header_bytes=0, metadata_bytes=journal.stat().st_size,
            derived_bytes=0, files=1)
        if not private:
            native = artifact(directory, raw)
            safe_headers = publish(directory / 'headers.json', dict(schema_version=1, status=200,
                headers={'content-type': 'text/csv', 'content-length': str(len(raw))}, known_secrets_guard_applied=True))
            independent = m.strict_daily(raw, expected['task_id'], chunk['target_start'], chunk['target_end'])
            daily = dict(variable=expected['task_id'], status='BOUNDARY_CALENDAR_METADATA_CAPTURED_NATIVE_PARITY_NOT_ASSESSED',
                metadata=independent['metadata'], service_rows=independent['service_rows'], daily=independent['daily'],
                exact_hourly_calendar_qualified=True, all_daily_partitions_checked=True,
                boundary_native_reference_count=0, native_parity_assessment=independent['native_parity_assessment'],
                literal_reported_decimal_resolutions=independent['literal_reported_decimal_resolutions'],
                precision_interpretation='Reported decimal precision only', source_adopted=False,
                historical_publication_proven=False, strict_all_nonblank_two_column_precheck=True,
                blank_separator_rows=independent['empty_csv_rows_skipped'])
            helper_retention.update(native_bytes=native['gzip']['bytes'], header_bytes=safe_headers['bytes'], files=3)
        outcome = dict(kind='nldas_offline_single_attempt_exercise_v1', completed=True, error_category=None,
            cleanup_failed=False, transport_attempt_marked=True, status=200, returned_entity_bytes=len(raw),
            native_response_retained=False, partial_response_retained=False, source_adopted=False,
            acquisition_authorized=False, full_history_executor_implemented=False, model_fits_started=0)
        row = dict(index=index, intent=intent, journal=identity(journal), request_started=None, outcome=outcome,
            capture_status='PASS_PRIVATE_ACCOUNTING' if private else 'PASS_PUBLIC_CAPTURE',
            capture_error_category=None, partial_native_withheld_reason=None,
            native=native, safe_headers=safe_headers, daily=daily, retention=helper_retention)
        rows.append(row)
        cumulative = m.add_costs(cumulative, dict(attempts=1, body=len(raw), header=120,
            uncertain_body=0, uncertain_header=0))
        for key, value in helper_retention.items(): retained[key] += value
        retained['metadata_bytes'] += intent['bytes']; retained['files'] += 1
    manifest = dict(kind='nldas_monthly_campaign_month_v1', month_index=month_index,
        calendar=m.inventory.monthly_chunks()[month_index], attempts=rows, completed=True,
        failure_category=None, costs_cumulative=cumulative, **FLAGS)
    ref = publish(tmp_path / ('month=' + month['month']) / 'manifest.json', manifest)
    retained['derived_bytes'] += ref['bytes']; retained['files'] += 1
    state = dict(status='OFFLINE_SELECTED_SCOPE_COMPLETE', next_index=None, attempts=3,
        completed_months=1, costs=cumulative, retention=retained, retention_complete=True,
        failure_category=None, selected_month_indices=[month_index], full_prefix_attempts_cap=999, **FLAGS)
    receipt = dict(kind='nldas_monthly_campaign_fixture_receipt_v1', policy='NO_RETRY', artifact_root=str(tmp_path),
        state=state, month_manifest_columns=['month_index', 'bytes', 'sha256'],
        month_manifests=[[month_index, ref['bytes'], ref['sha256']]], **FLAGS)
    return receipt, manifest


def republish_manifest(tmp_path, receipt, manifest):
    month = m.canonical_months()[manifest['month_index']]['month']
    ref = publish(tmp_path / ('month=' + month) / 'manifest.json', manifest)
    receipt['month_manifests'][0] = [manifest['month_index'], ref['bytes'], ref['sha256']]
    receipt['state']['retention']['derived_bytes'] = ref['bytes']


@pytest.mark.parametrize('month_index', [0, 85, 332])
def test_independent_complete_representative_month_receipt(tmp_path, month_index):
    receipt, _ = monthly_receipt(tmp_path, month_index)
    result = m.verify_receipt(receipt, tmp_path, selected_months=(month_index,))
    assert result['status'] == 'PASS' and result['attempts'] == 3 and result['native_artifacts_checked'] == 2
    assert result['daily_partitions_checked'] == m.canonical_months()[month_index]['target_days'] * 2
    assert not result['full_prefix_native_history_qualified'] and not result['production_executor_ready']


@pytest.mark.parametrize('damage', ['reset_costs', 'intent_ancestry', 'task_index', 'daily_value', 'partial_parsed',
    'private_native', 'source_adopted', 'scope', 'duplicate_month', 'next_index', 'storage_cap', 'closeout',
    'missing_native', 'status500', 'torn_journal_credit', 'typed_bool', 'failure_followed', 'unknown_field'])
def test_campaign_false_claims_and_ancestry_mutations_refused(tmp_path, damage):
    receipt, manifest = monthly_receipt(tmp_path)
    row = manifest['attempts'][1]
    if damage == 'reset_costs': receipt['state']['costs']['body'] = 0
    elif damage == 'intent_ancestry':
        path = Path(row['intent']['path']); value = json.loads(path.read_bytes()); value['costs_before']['body'] = 0
        row['intent'] = publish(path, value)
    elif damage == 'task_index': row['index'] = 2
    elif damage == 'daily_value': row['daily']['daily'][0]['physical_value'] = '999'
    elif damage == 'partial_parsed': row['native'].update(complete=False, representation='http_body_wire_prefix')
    elif damage == 'private_native': manifest['attempts'][0]['native'] = row['native']
    elif damage == 'source_adopted': receipt['source_adopted'] = True
    elif damage == 'scope': receipt['state']['selected_month_indices'] = [1]
    elif damage == 'duplicate_month': receipt['month_manifests'].append(receipt['month_manifests'][0])
    elif damage == 'next_index': receipt['state']['next_index'] = 0
    elif damage == 'storage_cap': receipt['state']['retention']['files'] = 4362
    elif damage == 'closeout': receipt['state']['retention']['fixed_control_bytes'] = 262144
    elif damage == 'missing_native': row['native'] = None
    elif damage == 'status500': row['native']['http_status'] = 500
    elif damage == 'torn_journal_credit':
        path = Path(row['journal']['path']); path.write_bytes(path.read_bytes()[:-1]); row['journal'] = identity(path)
    elif damage == 'typed_bool': row['outcome']['status'] = True
    elif damage == 'failure_followed': manifest['attempts'][0]['capture_status'] = 'HOLD'
    else: row['private_payload'] = 'must-never-be-journal-content'
    if damage not in ('duplicate_month',): republish_manifest(tmp_path, receipt, manifest)
    with pytest.raises((ValueError, OSError)):
        m.verify_receipt(receipt, tmp_path, selected_months=(0,))


def test_failed_preintent_guard_is_held_without_a_fake_attempt(tmp_path):
    state = dict(status='HOLD', next_index=0, attempts=0, completed_months=0,
        costs={key: 0 for key in m.COST_KEYS}, retention={key: 0 for key in m.STORAGE_CAPS},
        retention_complete=True, failure_category='STORAGE_GUARD_REFUSED', selected_month_indices=[0],
        full_prefix_attempts_cap=999, **FLAGS)
    receipt = dict(kind='nldas_monthly_campaign_fixture_receipt_v1', policy='NO_RETRY', artifact_root=str(tmp_path),
        state=state, month_manifest_columns=['month_index', 'bytes', 'sha256'], month_manifests=[], **FLAGS)
    result = m.verify_receipt(receipt, tmp_path, selected_months=(0,))
    assert result['status'] == 'HOLD' and result['attempts'] == 0 and result['costs']['body'] == 0


def retally(receipt, manifest, tmp_path):
    retained = {key: 0 for key in m.STORAGE_CAPS}
    for row in manifest['attempts']:
        for key, value in row['retention'].items(): retained[key] += value
        retained['metadata_bytes'] += row['intent']['bytes']; retained['files'] += 1
    republish_manifest(tmp_path, receipt, manifest)
    retained['derived_bytes'] = receipt['month_manifests'][0][1]; retained['files'] += 1
    receipt['state']['retention'] = retained


@pytest.mark.parametrize('framing', ['content_length', 'eof', 'no_safe_headers', 'chunked'])
def test_legitimate_partial_content_length_or_withheld_chunked_remains_held(tmp_path, framing):
    chunked = framing == 'chunked'
    receipt, manifest = monthly_receipt(tmp_path)
    row = manifest['attempts'][2]
    expected = m.expected_request(2)
    prefix = b'3\r\nabc\r\n' if chunked else b'public partial native'
    path = Path(row['journal']['path'])
    path.write_bytes(journal_bytes(expected, 65536, clean=False, uncertain=65536 - len(prefix)))
    row['journal'] = identity(path)
    row['outcome'].update(completed=False, error_category='TRANSPORT_OR_JOURNAL_FAILURE', status=None, returned_entity_bytes=None)
    row.update(capture_status='HOLD', capture_error_category='PARTIAL_CHUNKED_NATIVE_WITHHELD' if chunked
        else 'NATIVE_CAPTURE_OR_DERIVATION_REFUSED', partial_native_withheld_reason=
        'PARTIAL_CHUNKED_PRIVACY_SCREENING_UNQUALIFIED' if chunked else None, daily=None)
    header_path = Path(row['safe_headers']['path'])
    header_values = {'transfer-encoding': 'chunked'} if chunked else (
        {'content-length': '30000'} if framing == 'content_length' else {})
    if framing == 'no_safe_headers':
        header_path.unlink(); row['safe_headers'] = None
    else:
        row['safe_headers'] = publish(header_path, dict(schema_version=1, status=200,
            headers=header_values, known_secrets_guard_applied=True))
    native_path = Path(row['native']['gzip']['path'])
    if chunked:
        native_path.unlink()
        row['native'] = None
    else:
        native_path.write_bytes(gzip.compress(prefix, mtime=0))
        row['native'].update(complete=False, representation='http_body_wire_prefix',
            raw_bytes=len(prefix), raw_sha256=m.digest(prefix), gzip=identity(native_path))
    row['retention'] = dict(native_bytes=0 if chunked else row['native']['gzip']['bytes'],
        header_bytes=0 if row['safe_headers'] is None else row['safe_headers']['bytes'],
        metadata_bytes=row['journal']['bytes'], derived_bytes=0,
        files=1 + int(not chunked) + int(row['safe_headers'] is not None))
    previous = json.loads(Path(row['intent']['path']).read_bytes())['costs_before']
    total = m.add_costs(previous, dict(attempts=1, body=65536, header=120,
        uncertain_body=65536 - len(prefix), uncertain_header=0))
    manifest.update(completed=False, failure_category='ATTEMPT_NOT_COMPLETE', costs_cumulative=total)
    receipt['state'].update(status='HOLD', completed_months=0, failure_category='ATTEMPT_NOT_COMPLETE', costs=total)
    retally(receipt, manifest, tmp_path)
    result = m.verify_receipt(receipt, tmp_path, selected_months=(0,))
    assert result['status'] == 'HOLD' and result['costs'] == total
    assert result['daily_partitions_checked'] == 31
    assert result['native_artifacts_checked'] == (1 if chunked else 2)
    if chunked:
        # A descriptor spliced into the withheld branch must not revive native
        # evidence, even if its own gzip hash is internally consistent.
        row['native'] = artifact(native_path.parent, prefix, complete=False, representation='http_body_wire_prefix')
        republish_manifest(tmp_path, receipt, manifest)
        with pytest.raises(ValueError): m.verify_receipt(receipt, tmp_path, selected_months=(0,))


def test_missing_failed_month_is_explicit_conservative_exposure_not_zero(tmp_path):
    receipt, _ = monthly_receipt(tmp_path)
    receipt['month_manifests'] = []
    receipt['state'].update(status='HOLD', failure_category='PUBLICATION_REFUSED', retention_complete=False)
    result = m.verify_receipt(receipt, tmp_path, selected_months=(0,))
    assert result['status'] == 'HOLD' and result['unbound_failure_exposure_difference']
    assert result['costs'] == dict(attempts=3, body=147456, header=49152,
        uncertain_body=147456, uncertain_header=49152)
    assert result['reported_costs']['body'] < result['costs']['body']


def test_coupled_real_new_campaign_and_native_interfaces_with_fake_connections(tmp_path):
    # Importing the producers is confined to this integration fixture. The
    # independent replay module itself imports neither new implementation.
    import nldas_monthly_campaign as campaign
    import nldas_monthly_native as native
    import nldas_coalesced_attempt as core

    def publisher(value, category):
        if value['kind'] == 'nldas_monthly_campaign_intent_v1':
            expected = value['expected']
            path = tmp_path / 'month=1993-01' / expected['task_id'] / 'intent.json'
        else:
            path = tmp_path / 'month=1993-01' / 'manifest.json'
        return dict(identity=publish(path, value), durable=True)

    class Sock:
        def __init__(self, raw): self.raw = raw
        def makefile(self, *a, **k): return io.BytesIO(self.raw)

    class Connection:
        def __init__(self, *a, **k): pass
        def connect(self): pass
        def request(self, *a, **k): pass
        def getresponse(self):
            response = self.response_class(Sock(self.raw)); response.begin(); return response
        def close(self): pass

    def runner(expected, calendar):
        body = b'{"access_token":"fixture-token"}' if expected['private_response'] else native_csv(expected['task_id'])[0]
        class FiniteConnection(Connection):
            raw = b'HTTP/1.1 200 OK\r\nContent-Length: ' + str(len(body)).encode() + b'\r\nContent-Type: text/csv\r\n\r\n' + body
        directory = tmp_path / 'month=1993-01' / expected['task_id']
        journal = core.AttemptJournal(directory / 'journal.jsonl', expected, deadline=time.monotonic() + 60)
        return native.run_capture(journal, 'Basic fixture-basic' if expected['private_response'] else 'Bearer fixture-token',
            connection_factory=FiniteConnection, known_secrets=('fixture-user', 'fixture-password', 'fixture-token'), output=directory)

    job = campaign.Campaign(artifact_root=tmp_path, publish=publisher, guard=lambda *a: True,
        selected_months=(0,), fixed_control_bytes=0)
    for _ in range(3): job.step(runner)
    result = m.verify_receipt(job.receipt(), tmp_path, selected_months=(0,))
    assert result['status'] == 'PASS' and result['daily_partitions_checked'] == 62
