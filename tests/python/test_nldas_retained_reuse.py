"""Synthetic integration seams for the retained-boundary reuse proposal."""
from datetime import date, timedelta
import gzip
import hashlib
import json
from pathlib import Path
import socket
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
import prepare_nldas_retained_reuse as q
from test_nldas_monthly_native import monthly_csv


def identity(path):
    raw = path.read_bytes()
    return dict(path=str(path), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def save(path, value):
    path.write_bytes(q.canonical(value))
    return identity(path)


def synthetic_fixture(root):
    """All exact refs and source documents, without an old executor/resource scan."""
    root.mkdir(exist_ok=True)
    documents = []
    def document(name, value):
        path = root / name
        documents.append(path)
        return save(path, value)
    context_path = root / 'context.bin'
    context_path.write_bytes(b'Explicit synthetic context, no authority for real data.\n')
    context = identity(context_path)
    flags = {key: False for key in q.FALSE_FLAGS}
    common = dict(**flags, model_fits_started=0, native_parity_assessment=q.PARITY,
                  boundary_native_reference_count=0)
    base = {}
    for label, month_index in [('jan', 0), ('sep', 332)]:
        month = q.independent.canonical_months()[month_index]
        tasks = [q.old_task(month_index * 3 + i) for i in range(3)]
        plan = dict(kind='nldas_giovanni_old_prefix_boundary_v1:' + ('january1993' if label == 'jan' else 'september2020'),
            profile='january1993' if label == 'jan' else 'september2020',
            target_start=month['target_start'], target_end=month['target_end'], target_days=month['target_days'],
            point=[37.0625, -122.0625], tasks=tasks, source_bindings=[context], spatial_proof=context,
            effective_prefix_policy=context, prior_interface_context=[context], native_references=[],
            native_parity_assessment=q.PARITY, closing_midnight_is_native_support_not_extra_target=True,
            expected_hourly_rows=dict(precipitation=month['rain_hourly_values'], soil=month['soil_hourly_values']),
            expected_selected_soil_endpoints=month['soil_selected_endpoints'], source_adopted=False,
            spatial_definition_changed=False, historical_publication_proven=False,
            full_history_acquisition_authorized=False, fitting_authorized=False, article_changed=False)
        plan_ref = document(label + '.plan.v1.json', plan)
        auth = dict(kind=plan['kind'], plan=plan_ref, source_bindings=[context], fitting_authorized=False,
                    source_adoption_authorized=False)
        auth_ref = document(label + '.authority.v1.json', auth)
        base[label] = (month, plan, plan_ref, auth_ref)
    receipts = []
    records_by_label = {}
    costs = []
    for label, revision, roles in [('jan', 1, ('earthdata_auth', 'precipitation')),
                                    ('jan', 2, ('earthdata_auth', 'soil')),
                                    ('sep', 2, ('earthdata_auth', 'precipitation', 'soil'))]:
        month, old_plan, old_plan_ref, old_auth_ref = base[label]
        profile = old_plan['profile']
        plan = dict(old_plan)
        plan['kind'] = f'nldas_giovanni_old_prefix_boundary_v{revision}:' + profile
        plan['tasks'] = [t for t in old_plan['tasks'] if t['name'] in roles]
        if revision == 2:
            plan.update(superseded_plan=old_plan_ref, superseded_authority=old_auth_ref,
                reused_native_records=records_by_label['jan1'] if label == 'jan' else [],
                prior_attempts_preserved=2 if label == 'jan' else 0)
            if label == 'jan':
                plan.update(prior_attempt_receipt=receipts[0], cumulative_january_attempt_ceiling=4)
            plan_ref = document(f'{label}.plan.v2.json', plan)
            auth_ref = document(f'{label}.authority.v2.json', dict(kind=plan['kind'], plan=plan_ref,
                source_bindings=[context], fitting_authorized=False, source_adoption_authorized=False))
        else:
            plan_ref, auth_ref = old_plan_ref, old_auth_ref
        records, comparisons, events = [], [], []
        total = {key: 0 for key in q.COST_KEYS}
        for task in plan['tasks']:
            role = task['name']
            raw = b'PRIVATE_AUTH_BODY_MUST_NEVER_BE_RETAINED'
            if role != 'earthdata_auth':
                closing = (date.fromisoformat(month['target_end']) + timedelta(days=1)).isoformat()
                raw = monthly_csv(role, start_day=month['target_start'], closing=closing)
            headers = {'Content-Type': 'application/json' if role == 'earthdata_auth' else 'text/csv',
                       'Content-Length': str(len(raw))}
            stamp = dict(recorded_at_utc='2026-12-12T00:00:00Z', name=role)
            events.append(dict(**stamp, event='request', method=task['method'], url=task['url'],
                body_reservation=task['max_body_bytes'], header_reservation=16384,
                private_response=task['private_response']))
            events.append(dict(**stamp, event='wire_charge', part='header', observed_bytes=100, uncertain_bytes=0))
            events.append(dict(**stamp, event='response_headers', status=200, headers=headers))
            events.append(dict(**stamp, event='wire_charge', part='body', observed_bytes=len(raw), uncertain_bytes=0))
            settlement = dict(body_wire_bytes=len(raw), header_bytes=100,
                              uncertain_body_bytes=0, uncertain_header_bytes=0)
            events.append(dict(**stamp, event='request_settled', clean=True, **settlement))
            for key in total:
                total[key] += settlement[key]
            if role != 'earthdata_auth':
                path = root / f'{label}{revision}.{role}.gz'
                path.write_bytes(gzip.compress(raw, mtime=0))
                record = dict(name=role, status=200, headers=headers, native_gzip=identity(path),
                    uncompressed_bytes=len(raw), uncompressed_sha256=hashlib.sha256(raw).hexdigest())
                records.append(record)
                if revision == 2:
                    derived = q.independent.strict_daily(raw, role, month['target_start'], month['target_end'])
                    comparisons.append(dict(variable=role, status=q.CAPTURED, **derived,
                        exact_hourly_calendar_qualified=True, all_daily_partitions_checked=True,
                        boundary_native_reference_count=0))
        ledger_path = root / f'{label}{revision}.ledger.jsonl'
        ledger_path.write_bytes(b''.join(q.canonical(row) + b'\n' for row in events))
        receipt = dict(**common, kind=plan['kind'], profile=profile, status='HOLD' if revision == 1 else q.CAPTURED,
            plan=plan_ref, authority=auth_ref, resource_authorization=context, source_bindings=[context],
            ledger=identity(ledger_path), attempts=len(roles), costs=total, records=records, comparisons=comparisons,
            started_utc=f'2026-12-12T00:0{len(receipts)*2}:00Z',
            finished_utc=f'2026-12-12T00:0{len(receipts)*2+1}:00Z')
        receipts.append(document(f'{label}{revision}.receipt.json', receipt))
        records_by_label[label + str(revision)] = records
        costs.append(total)
    view = dict(kind='scoped_source_evidence_view_v1', source_adopted=False, profiles={})
    for name, ids in q.PROFILE_FACTS.items():
        view['profiles'][name] = dict(provider_dataset_id=ids[0], native_field_id=ids[1],
            numerical_edition_status='UNKNOWN', publication_status='UNKNOWN',
            complete_consumed_support=False, accepted_for_model_inputs=False)
    source_view = document('source_view.json', view)
    return dict(receipts=tuple(receipts), source_view=source_view, documents=documents, root=root,
                historical_costs={key: sum(cost[key] for cost in costs) for key in q.COST_KEYS})


def refresh(fixture):
    """Rebind identity refs in the acyclic synthetic documents after leaf edits."""
    def rebind(value):
        if isinstance(value, dict):
            if set(value) == {'path', 'bytes', 'sha256'}:
                return identity(Path(value['path']))
            return {key: rebind(item) for key, item in value.items()}
        if isinstance(value, list):
            return [rebind(item) for item in value]
        return value
    # Reference graph depth is receipt→authority→plan→prior receipt→prior plan.
    for _ in range(8):
        for path in fixture['documents']:
            save(path, rebind(json.loads(path.read_bytes())))
    fixture['receipts'] = tuple(identity(Path(ref['path'])) for ref in fixture['receipts'])
    fixture['source_view'] = identity(Path(fixture['source_view']['path']))
    return fixture


def build(fixture):
    return q.build(receipts=fixture['receipts'], source_view=fixture['source_view'])


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(socket, 'socket', lambda *a, **k: pytest.fail('No network'))
    monkeypatch.setattr(socket, 'create_connection', lambda *a, **k: pytest.fail('No network'))


def test_synthetic_replay_conditional_residual_and_cost_partition(tmp_path):
    fixture = synthetic_fixture(tmp_path)
    result = build(fixture)
    assert result['status'] == 'TECHNICAL_SUPPORT_VERIFIED_SCIENCE_HELD'
    assert result['historical_spending'] == dict(attempts=7, **fixture['historical_costs'])
    residual = result['conditional_residual']
    assert residual['month_indices'] == list(range(1, 332))
    assert residual['target_dates'] == 10074 and residual['request_count'] == 993
    assert residual['fresh_reservation_caps'] == dict(attempts=993, body_wire_bytes=48807936, header_bytes=16269312)
    assert residual['historical_actual_plus_fresh_reservation_caps']['attempts'] == 1000
    assert len({row['attempt_id'] for row in residual['requests']}) == 993
    assert residual['requests_sha256'] == hashlib.sha256(q.canonical(residual['requests'])).hexdigest()
    reuse = result['conditional_reuse']
    assert reuse['hourly_values'] == 2678 and reuse['variable_days'] == 112 and reuse['target_dates'] == 56
    assert reuse['original_january_hold_preserved'] and result['closed_receipts'][0]['status'] == 'HOLD'
    assert not any(result[key] for key in ('acquisition_authorized', 'reuse_authorized', 'source_adopted',
        'full_prefix_native_history_qualified', 'production_executor_ready', 'fitting_authorized'))
    assert len(q.canonical(result)) < q.MAX_REPORT_BYTES and result['references_final_reread']
    assert 'PRIVATE_AUTH_BODY' not in json.dumps(result)


@pytest.mark.parametrize('index,key,value', [(0, 'attempts', True), (1, 'model_fits_started', False),
    (2, 'boundary_native_reference_count', False), (1, 'source_adopted', True), (0, 'status', q.CAPTURED)])
def test_receipt_scalar_mutations_refuse(tmp_path, index, key, value):
    f = synthetic_fixture(tmp_path)
    path = Path(f['receipts'][index]['path']); value_dict = json.loads(path.read_bytes());value_dict[key] = value
    save(path, value_dict); refresh(f)
    with pytest.raises(ValueError, match='^RETAINED_REUSE_EVIDENCE_REFUSED$'):
        build(f)


@pytest.mark.parametrize('kind,key,value', [('request', 'body_reservation', True),
    ('request', 'private_response', 1), ('request_settled', 'clean', 1),
    ('request_settled', 'uncertain_header_bytes', False), ('response_headers', 'status', 200.0)])
def test_strict_old_ledger_seams(tmp_path, kind, key, value):
    f = synthetic_fixture(tmp_path); path = tmp_path / 'jan1.ledger.jsonl'
    rows = [json.loads(line) for line in path.read_bytes().splitlines()]
    next(row for row in rows if row['event'] == kind)[key] = value
    path.write_bytes(b''.join(q.canonical(row) + b'\n' for row in rows));refresh(f)
    with pytest.raises(ValueError, match='RETAINED_REUSE_EVIDENCE_REFUSED'):
        build(f)


def test_final_reread_detects_late_context_change(tmp_path, monkeypatch):
    f = synthetic_fixture(tmp_path); old = q.Evidence.close
    def tamper(self):
        (tmp_path / 'context.bin').write_bytes(b'Changed only after all initial reads')
        return old(self)
    monkeypatch.setattr(q.Evidence, 'close', tamper)
    with pytest.raises(ValueError, match='RETAINED_REUSE_EVIDENCE_REFUSED'):
        build(f)


def test_consistently_zero_auth_body_charge_cannot_erase_spending(tmp_path):
    f = synthetic_fixture(tmp_path); path = tmp_path / 'jan1.ledger.jsonl'
    rows = [json.loads(line) for line in path.read_bytes().splitlines()]
    body = next(row for row in rows if row['event'] == 'request_settled')['body_wire_bytes']
    for row in rows:
        if row['name'] == 'earthdata_auth':
            if row['event'] == 'wire_charge' and row['part'] == 'body':
                row['observed_bytes'] = 0
            elif row['event'] == 'request_settled':
                row['body_wire_bytes'] = 0
    path.write_bytes(b''.join(q.canonical(row) + b'\n' for row in rows))
    receipt = tmp_path / 'jan1.receipt.json'; value = json.loads(receipt.read_bytes())
    value['costs']['body_wire_bytes'] -= body; save(receipt, value); refresh(f)
    with pytest.raises(ValueError, match='RETAINED_REUSE_EVIDENCE_REFUSED'):
        build(f)


def test_floating_exponent_overflow_even_in_unused_receipt_field_is_refused(tmp_path):
    f = synthetic_fixture(tmp_path); path = tmp_path / 'source_view.json'
    path.write_bytes(path.read_bytes()[:-1] + b',"unreviewed_extra":1e999}')
    f['source_view'] = identity(path)
    with pytest.raises(ValueError, match='RETAINED_REUSE_EVIDENCE_REFUSED'):
        build(f)


def test_main_failure_reports_fixed_category_without_exception_text(monkeypatch, capsys):
    monkeypatch.setattr(q, 'build', lambda: (_ for _ in ()).throw(RuntimeError('PRIVATE_FAILURE_CANARY')))
    assert q.main() == 2
    output = capsys.readouterr().out
    assert 'PRIVATE_FAILURE_CANARY' not in output
    assert json.loads(output)['error_category'] == 'RETAINED_REUSE_EVIDENCE_REFUSED'
