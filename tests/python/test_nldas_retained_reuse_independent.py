"""Independent cross-file challenges for the conditional retained-reuse proposal.

Only fabricated small evidence is opened. Existing native/calendar parser tests
are not repeated; mutations target the new integration's ancestry and budget
claims, bounded artifact handling, and separation of science from compatibility.
"""
import copy
import gzip
import hashlib
import json
import os
from pathlib import Path
import socket
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
import prepare_nldas_retained_reuse as q
from test_nldas_retained_reuse import synthetic_fixture, refresh, build, save, identity


@pytest.fixture(autouse=True)
def no_external_work(monkeypatch):
    def denied(*args, **kwargs):
        raise AssertionError('Independent retained-reuse fixtures are offline')
    monkeypatch.setattr(socket, 'socket', denied)
    monkeypatch.setattr(socket, 'create_connection', denied)
    monkeypatch.setattr(socket, 'getaddrinfo', denied)
    # The new integration may reuse pure old functions, never the old broad
    # verifier/resource inventory or a live transport/credential path.
    import qualified_input_resources as resources
    monkeypatch.setattr(resources, 'measure', denied)
    monkeypatch.setattr(resources, 'guard', denied)
    import audit_nldas_boundary_profiles_v2 as old
    monkeypatch.setattr(old, 'verify', denied)


def mutate(f, name, change):
    path = f['root'] / name
    value = json.loads(path.read_bytes())
    change(value)
    save(path, value)
    refresh(f)


def ledger(f, name, change):
    path = f['root'] / (name + '.ledger.jsonl')
    rows = [json.loads(line) for line in path.read_bytes().splitlines()]
    change(rows)
    path.write_bytes(b''.join(q.canonical(row) + b'\n' for row in rows))
    refresh(f)


def refused(f):
    with pytest.raises(ValueError, match='^RETAINED_REUSE_EVIDENCE_REFUSED$'):
        build(f)


def test_exact_residual_is_disjoint_exhaustive_and_keeps_extra_historical_auth(tmp_path):
    f = synthetic_fixture(tmp_path)
    report = build(f)
    residual = report['conditional_residual']
    rows = residual['requests']
    expected_indices = set(range(999)) - set(range(3)) - set(range(996, 999))
    assert {row['canonical_index'] for row in rows} == expected_indices
    assert len(rows) == len(expected_indices) == 993
    assert [row['canonical_index'] for row in rows] == sorted(expected_indices)
    assert {row['month_index'] for row in rows} == set(range(1, 332))
    assert sum(row['private_response'] is True for row in rows) == 331
    assert sum(row['task_id'] == 'precipitation' for row in rows) == 331
    assert sum(row['task_id'] == 'soil' for row in rows) == 331
    assert all(row['body_reservation'] == (16384 if row['private_response'] else 65536)
               and row['header_reservation'] == 16384 for row in rows)
    historical = report['historical_spending']
    assert historical['attempts'] == 7
    assert historical['uncertain_body_bytes'] == historical['uncertain_header_bytes'] == 0
    combined = residual['historical_actual_plus_fresh_reservation_caps']
    assert combined['attempts'] == 1000
    assert combined['body_wire_bytes'] == historical['body_wire_bytes'] + 331 * (16384 + 2 * 65536)
    assert combined['header_bytes'] == historical['header_bytes'] + 993 * 16384
    assert report['historical_spending_scope'] == 'THREE_BOUNDARY_EXECUTIONS_ONLY_NOT_PROJECT_LIFETIME'
    assert report['closed_receipts'][0]['status'] == 'HOLD'
    assert report['conditional_reuse']['original_january_hold_preserved'] is True
    assert all(field['reuse_authorized'] is False for field in report['conditional_reuse']['fields'])
    assert all(profile['numerical_edition_status'] == profile['publication_status'] == 'UNKNOWN'
               for profile in report['source_evidence']['profiles'].values())


@pytest.mark.parametrize('mutation', ['receipt_reordered', 'receipt_duplicated', 'prior_receipt',
    'prior_plan', 'prior_authority', 'reused_record', 'january_old_comparison',
    'extra_january_record', 'september_prior_auth_promoted', 'september_prior_auth_sources'])
def test_validly_rehashed_ancestry_contradictions_are_not_redeemed(tmp_path, mutation):
    f = synthetic_fixture(tmp_path)
    if mutation == 'receipt_reordered':
        f['receipts'] = (f['receipts'][1], f['receipts'][0], f['receipts'][2])
    elif mutation == 'receipt_duplicated':
        f['receipts'] = (f['receipts'][0], f['receipts'][1], f['receipts'][1])
    elif mutation == 'prior_receipt':
        mutate(f, 'jan.plan.v2.json', lambda p: p.update(prior_attempt_receipt=f['receipts'][2]))
    elif mutation == 'prior_plan':
        mutate(f, 'jan.plan.v2.json', lambda p: p.update(superseded_plan=identity(tmp_path / 'sep.plan.v1.json')))
    elif mutation == 'prior_authority':
        mutate(f, 'jan.plan.v2.json', lambda p: p.update(superseded_authority=identity(tmp_path / 'sep.authority.v1.json')))
    elif mutation == 'reused_record':
        mutate(f, 'jan.plan.v2.json', lambda p: p['reused_native_records'][0].update(uncompressed_sha256='0' * 64))
    elif mutation == 'january_old_comparison':
        mutate(f, 'jan1.receipt.json', lambda p: p.update(comparisons=[dict(variable='precipitation')]))
    elif mutation == 'extra_january_record':
        duplicate = json.loads((tmp_path / 'jan1.receipt.json').read_bytes())['records'][0]
        mutate(f, 'jan2.receipt.json', lambda p: p['records'].append(duplicate))
    elif mutation == 'september_prior_auth_promoted':
        mutate(f, 'sep.authority.v1.json', lambda p: p.update(source_adoption_authorized=True))
    else:
        mutate(f, 'sep.authority.v1.json', lambda p: p.update(source_bindings=[]))
    refused(f)


@pytest.mark.parametrize('mutation', ['query_all_witnesses', 'status', 'headers_native_disagree',
    'uncertain_settlement', 'negative_observation', 'bool_body_settlement', 'torn_final',
    'missing_settlement', 'duplicate_key'])
def test_old_wire_evidence_must_remain_exact_and_settled(tmp_path, mutation):
    f = synthetic_fixture(tmp_path)
    if mutation == 'query_all_witnesses':
        mutate(f, 'sep.plan.v2.json', lambda p: p['tasks'][1].update(url=p['tasks'][1]['url'].replace('37.0625', '37.1875')))
        ledger(f, 'sep2', lambda rows: [r.update(url=r['url'].replace('37.0625', '37.1875'))
            for r in rows if r['event'] == 'request' and r['name'] == 'precipitation'])
    elif mutation in ('status', 'headers_native_disagree'):
        def change(rows):
            row = next(r for r in rows if r['event'] == 'response_headers' and r['name'] == 'soil')
            if mutation == 'status': row['status'] = 503
            else: row['headers']['ETag'] = 'A_NEW_UNBOUND_HEADER'
        ledger(f, 'jan2', change)
    elif mutation == 'uncertain_settlement':
        ledger(f, 'jan2', lambda rows: next(r for r in rows if r['event'] == 'request_settled').update(clean=False))
    elif mutation == 'negative_observation':
        ledger(f, 'jan2', lambda rows: next(r for r in rows if r['event'] == 'wire_charge').update(observed_bytes=-1))
    elif mutation == 'bool_body_settlement':
        ledger(f, 'jan2', lambda rows: next(r for r in rows if r['event'] == 'request_settled').update(body_wire_bytes=True))
    elif mutation == 'missing_settlement':
        ledger(f, 'jan2', lambda rows: rows.pop())
    else:
        path = tmp_path / 'jan2.ledger.jsonl'
        raw = path.read_bytes()
        if mutation == 'torn_final': raw = raw.rstrip(b'\n')
        else: raw = raw.replace(b'"body_reservation":16384', b'"body_reservation":16384,"body_reservation":16384', 1)
        path.write_bytes(raw)
        refresh(f)
    refused(f)


@pytest.mark.parametrize('mutation', ['concat_gzip', 'gzip_trailing', 'gzip_expansion',
    'symlink', 'hardlink', 'noncanonical_path', 'duplicate_native_ref'])
def test_native_identity_bounds_and_distinct_support_are_enforced(tmp_path, mutation):
    f = synthetic_fixture(tmp_path)
    path = tmp_path / 'sep2.soil.gz'
    if mutation == 'concat_gzip':
        path.write_bytes(path.read_bytes() + gzip.compress(b'REPLACEMENT_SECOND_MEMBER', mtime=0))
        refresh(f)
    elif mutation == 'gzip_trailing':
        path.write_bytes(path.read_bytes() + b'UNACCOUNTED_TRAILING_BYTES')
        refresh(f)
    elif mutation == 'gzip_expansion':
        raw = b'A' * 65537
        path.write_bytes(gzip.compress(raw, mtime=0))
        mutate(f, 'sep2.receipt.json', lambda p: p['records'][1].update(
            uncompressed_bytes=len(raw), uncompressed_sha256=hashlib.sha256(raw).hexdigest()))
    elif mutation in ('symlink', 'hardlink'):
        target = tmp_path / 'saved_native.gz'
        path.rename(target)
        if mutation == 'symlink': path.symlink_to(target)
        else: os.link(target, path)
    elif mutation == 'noncanonical_path':
        alternate = str(tmp_path / 'unused' / '..' / path.name)
        (tmp_path / 'unused').mkdir()
        mutate(f, 'sep2.receipt.json', lambda p: p['records'][1]['native_gzip'].update(path=alternate))
    else:
        first = json.loads((tmp_path / 'sep2.receipt.json').read_bytes())['records'][0]['native_gzip']
        mutate(f, 'sep2.receipt.json', lambda p: p['records'][1].update(native_gzip=copy.deepcopy(first)))
    refused(f)


@pytest.mark.parametrize('key,value', [('publication_status', 'QUALIFIED'),
    ('numerical_edition_status', 'QUALIFIED'), ('accepted_for_model_inputs', True),
    ('complete_consumed_support', True), ('provider_dataset_id', 'OTHER_EDITION')])
def test_technical_reuse_cannot_promote_or_silently_change_source_evidence(tmp_path, key, value):
    f = synthetic_fixture(tmp_path)
    mutate(f, 'source_view.json', lambda p: p['profiles']['nldas_noah_soil0_10_prefix'].update({key: value}))
    refused(f)


def test_duplicate_json_keys_are_refused_even_when_duplicate_values_agree(tmp_path):
    f = synthetic_fixture(tmp_path)
    path = tmp_path / 'jan1.receipt.json'
    raw = path.read_bytes().replace(b'"attempts":2', b'"attempts":2,"attempts":2', 1)
    assert raw != path.read_bytes()
    path.write_bytes(raw)
    # Refresh other files' refs without parsing/replacing the duplicate JSON.
    changed = identity(path)
    f['receipts'] = (changed, *f['receipts'][1:])
    refused(f)


def test_nonfinite_json_source_is_not_coerced_to_unknown(tmp_path):
    f = synthetic_fixture(tmp_path)
    path = tmp_path / 'source_view.json'
    path.write_bytes(path.read_bytes().replace(b'"source_adopted":false', b'"source_adopted":NaN', 1))
    f['source_view'] = identity(path)
    refused(f)


def test_final_reread_covers_native_artifacts_not_just_receipts(tmp_path, monkeypatch):
    f = synthetic_fixture(tmp_path)
    close = q.Evidence.close
    def changed(self):
        with (tmp_path / 'sep2.soil.gz').open('ab') as stream:
            stream.write(b'LATE_NATIVE_CHANGE')
        return close(self)
    monkeypatch.setattr(q.Evidence, 'close', changed)
    refused(f)


def test_output_cap_is_enforced_without_partial_success_report(tmp_path, monkeypatch):
    f = synthetic_fixture(tmp_path)
    monkeypatch.setattr(q, 'MAX_REPORT_BYTES', 1024)
    refused(f)


@pytest.mark.parametrize('change', ['negative_duration', 'continuation_before_original',
                                 'unqualified_timezone', 'fractional_content_length'])
def test_chronology_and_native_wire_length_are_not_inferred(tmp_path, change):
    f = synthetic_fixture(tmp_path)
    if change == 'negative_duration':
        mutate(f, 'jan2.receipt.json', lambda p: p.update(finished_utc='2026-12-11T23:00:00Z'))
    elif change == 'continuation_before_original':
        mutate(f, 'jan2.receipt.json', lambda p: p.update(started_utc='2026-12-11T23:59:59Z'))
    elif change == 'unqualified_timezone':
        mutate(f, 'jan2.receipt.json', lambda p: p.update(started_utc='2026-12-12T00:02:00'))
    else:
        # Both witnesses agree, but a fractional value still cannot represent
        # an HTTP Content-Length or identify the exact retained entity size.
        def changed(rows):
            r = next(r for r in rows if r['event'] == 'response_headers' and r['name'] == 'soil')
            r['headers']['Content-Length'] += '.0'
        ledger(f, 'jan2', changed)
        mutate(f, 'jan2.receipt.json', lambda p: p['records'][0]['headers'].update(
            {'Content-Length': p['records'][0]['headers']['Content-Length'] + '.0'}))
    refused(f)


@pytest.mark.parametrize('part', ['body', 'header'])
def test_consistently_rehashed_zero_auth_cost_cannot_erase_real_spending(tmp_path, part):
    f = synthetic_fixture(tmp_path)
    def changed(rows):
        for row in rows:
            if row['name'] != 'earthdata_auth':
                continue
            if row['event'] == 'wire_charge' and row['part'] == part:
                row['observed_bytes'] = 0
            elif row['event'] == 'request_settled':
                row['body_wire_bytes' if part == 'body' else 'header_bytes'] = 0
    ledger(f, 'jan2', changed)
    rows = [json.loads(line) for line in (tmp_path / 'jan2.ledger.jsonl').read_bytes().splitlines()]
    updated = {key: sum(r[key] for r in rows if r['event'] == 'request_settled') for key in q.COST_KEYS}
    mutate(f, 'jan2.receipt.json', lambda p: p.update(costs=updated))
    refused(f)
