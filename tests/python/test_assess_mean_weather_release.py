"""Synthetic identity/lineage fixtures, without network or numerical models."""
import copy
from datetime import date, timedelta
import hashlib
import importlib.util
import json
from pathlib import Path
import socket
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
spec = importlib.util.spec_from_file_location('assess_mean_weather_release', ROOT / 'scripts/assess_mean_weather_release.py')
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def put(path, value, raw=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    data = value if raw else (json.dumps(value, sort_keys=True) + '\n').encode()
    path.write_bytes(data)
    return dict(path=str(path), bytes=len(data), sha256=hashlib.sha256(data).hexdigest())


def normalized(ref, root, name):
    return dict(root=name, path=str(Path(ref['path']).relative_to(root)),
                bytes=ref['bytes'], sha256=ref['sha256'])


class FakeGate:
    ORIGINS = ('2021-01-23', '2021-02-07')
    def evaluate(self, contract, roots, target):
        assert target == 'versioned_input_preparation'
        return dict(ready_for_requested_stage=False, target_stage_completed=False,
                    qualifications={'source_edition_availability': {'status': 'pending'}})


@pytest.fixture
def package(tmp_path, monkeypatch):
    monkeypatch.setattr(mod.mean_gate, 'engine', lambda root: FakeGate())
    monkeypatch.setattr(socket, 'socket', lambda *a, **kw: (_ for _ in ()).throw(AssertionError('network forbidden')))
    repo, runtime = tmp_path / 'repository', tmp_path / 'runtime'
    repo.mkdir(); runtime.mkdir()
    flags = dict(source_adopted=False, fitting_authorized=False, model_fits_started=0)
    files = {}
    for name in mod.CODE_FILES:
        files[name] = put(repo / name, ('code:' + name).encode(), raw=True)
    codes = {name: normalized(ref, repo, 'repository') for name, ref in files.items()}
    family = [runtime / name for name in ('qualification', 'root', 'parent', 'current')]
    for path in family:
        path.mkdir()
    frozen = []
    for name in ('scripts/continue_gefs_mean_future.py', 'scripts/prepare_versioned_weather_summary.R',
                 'R/calibration/shared_inputs_v2.R', 'scripts/monitor_gefs_service_recovery.py'):
        copied = put(family[-1] / 'sources' / Path(name).name,
                     (repo / name).read_bytes(), raw=True)
        frozen.append(dict(original=files[name], frozen=copied))
    producer, converter, validator, monitor = [row['frozen'] for row in frozen]
    root_ref = put(family[1] / 'manifest.json', dict(kind='gefs_future_mean_candidate_campaign', limits=mod.ROOT_LIMITS))
    root_receipt = put(family[1] / 'receipt.json', dict(status='failed'))
    def request_rows(number, initial=0):
        return [dict(event='request', request_id='r' + str(number), url='https://example.test/' + str(number), reserved_bytes=1),
                dict(event='body_charge', request_id='r' + str(number), read_bytes=1, cumulative_bytes=initial + 1),
                dict(event='request_complete', request_id='r' + str(number), response_body_bytes=1)]
    parent_events = request_rows(1)
    parent_bytes = ''.join(json.dumps(row) + '\n' for row in parent_events).encode()
    parent_ledger = put(family[2] / 'requests.jsonl', parent_bytes, raw=True)
    active_bytes = parent_bytes + ''.join(json.dumps(row) + '\n' for row in request_rows(2, 1)).encode()
    active_ledger = put(family[3] / 'requests.jsonl', active_bytes, raw=True)
    parent_manifest = put(family[2] / 'manifest.json', dict(kind='old'))
    parent_receipt = put(family[2] / 'receipt.json', dict(status='failed'))
    protected = put(runtime / 'old_configuration.json', dict(kind='gefs_remaining_origins_preparation',
        resource_limits=dict(retained_bytes=40*mod.GIB, minimum_free_bytes=30*mod.GIB)))
    recovery = put(runtime / 'recovery_binding.json',dict(original_collector=dict(configuration=protected)))
    q = put(runtime / 'producer_qualification.json', dict(kind='gefs_weather_producer_qualification',
        schema_version=1, status='qualified', root_review_approved=True, numerical_engine_sha256=mod.ORACLE_SHA,
        root_manifest=root_ref, producer_sources=[producer], supported_schemas=[dict(
            manifest_kind='gefs_future_mean_continuation_campaign', manifest_schema_version=2,
            completion_kind='gefs_future_mean_origin_candidate', completion_schema_version=2,
            producer_sha256=producer['sha256'])], **flags))
    manifest = put(family[3] / 'manifest.json', dict(kind='gefs_future_mean_continuation_campaign',
        schema_version=2, limits=mod.LIMITS, producer_qualification=q, sources=frozen,
        root_manifest=root_ref, parent_receipt=parent_receipt, parent_manifest=parent_manifest,
        qualified_source_chain=dict(recovery_binding=recovery),
        parent_ledger=parent_ledger, ancestry=[dict(manifest=root_ref, receipt=root_receipt, ledger=parent_ledger)],
        retention_roots=list(map(str, family)), **flags))
    oracle = put(runtime / 'oracle.R', b'oracle', raw=True)
    # The numerical engine identity is a reviewed fixed artifact. Fixtures use
    # its metadata only; no fixture bytes are mislabelled as the real engine.
    oracle['sha256'] = mod.ORACLE_SHA
    original_raw = mod.Reader.raw
    def fixture_raw(self, ref, **kw):
        if ref == oracle:
            return b'oracle'
        return original_raw(self, ref, **kw)
    monkeypatch.setattr(mod.Reader, 'raw', fixture_raw)
    env = put(runtime / 'r_environment.json', dict(kind='fixture'))
    consumer = put(runtime / 'consumer_authorization.json', dict(kind='gefs_versioned_weather_consumer_authorization',
        schema_version=1, root_review_approved=True, producer_qualification=q, sources=frozen,
        converter=converter, numerical_oracle=oracle, r_validator=validator, monitor=monitor,
        r_environment=env, candidate_roots=list(map(str, family)), inherited_conversions=[], **flags))
    auth = put(runtime / 'authorization.json', dict(root_review_approved=True, phase='collect', window_id='collect_r01',
        manifest=manifest, limits=mod.LIMITS, producer_qualification=q, source=producer,
        ledger_before=dict(active_ledger, bytes=len(parent_bytes), sha256=parent_ledger['sha256']), **flags))
    started = put(runtime / 'started.json', dict(started_utc='2026-12-09T12:00:00Z', authorization=auth))
    snapshot = put(runtime / 'progress_snapshot.json', dict(kind='gefs_future_mean_service_progress_v2',
        phase='collect', window_id='collect_r01', updated_utc='2026-12-09T12:00:01Z', total_origins=51,
        complete_origin_dates=['2021-01-23'], completed_origins=1, held_origins={},
        counters=dict(bytes=2, observed_bytes=2, uncertain_bytes=0, index_bytes=0, request_attempts=2), **flags))
    origin = '2021-01-23'
    rows = ['date,ppt_mm,soil_m3_m3,ppt_conditional_bound_mm,soil_conditional_bound_m3_m3,source_adopted']
    for i in range(1, 29):
        rows.append(f'{date.fromisoformat(origin)+timedelta(days=i)},1,0.2,0.1,0.001,False')
    daily = put(runtime / 'daily.csv', ('\n'.join(rows) + '\n').encode(), raw=True)
    payload = put(runtime / 'native.fixture', b'not a GRIB fixture', raw=True)
    receipt = put(runtime / 'native_receipt.json', dict(status='fixture'))
    records = []
    for role in ('provider_mean', 'control'):
        for lead in range(54, 721, 6):
            records.append(dict(task=dict(origin=origin, issue='2021-01-22', role=role, lead=lead), fields=[dict(
                variable=v, decoded=dict(message_sha256=payload['sha256'], message_bytes=payload['bytes']),
                evidence=dict(payload=payload, receipt=receipt)) for v in ('APCP', 'SOILW')]))
    provenance = put(runtime / 'native_provenance.json', dict(origin=origin, records=records))
    comp = put(runtime / 'completion.json', dict(kind='gefs_future_mean_origin_candidate', schema_version=2,
        status='complete', origin=origin, manifest=manifest, producer_source=producer, producer_qualification=q,
        daily_rows=28, mean_control_parents=224, native_fields=448, daily_means=daily,
        native_provenance=provenance, first_publication_proven=False, member_level_paths_reconstructed=False, **flags))
    summary = put(runtime / 'summary.fixture', b'not an RDS fixture', raw=True)
    tiny = put(runtime / 'lineage.json', dict(kind='fixture'))
    val = put(runtime / 'validation_receipt.json', dict(kind='shared_mean_weather_summary_preparation',
        status='prepared_unqualified', completion=comp, manifest=manifest, producer_source=producer,
        weather_summary=summary, daily_rows=28, native_field_references=448, network_requests=0,
        history_or_response_columns_read=False, conditional_bounds_are_forecast_uncertainty=False,
        source_editions_qualified=False, historical_availability_qualified=False, converter=converter,
        validator=validator, fixed_point=tiny, lineage=tiny, daily_means=daily, native_provenance=provenance, **flags))
    replay = put(runtime / 'replay.json', dict(status='passed', origin=origin, checked_native_fields=448,
        network_requests=0, completion=comp, manifest=manifest, producer_source=producer,
        ledger_prefix=active_ledger, **flags))
    conversion = put(runtime / 'conversion.json', dict(status='prepared_unqualified', network_requests=0,
        completion=comp, replay=replay, validation_receipt=val, weather_summary=summary, **flags))
    scope = dict(origins=[origin], source_ids=sorted(mod.MANDATORY_SOURCES | {'cfs_precipitation', 'cfs_soil'}))
    register = put(runtime / 'source_register.json', dict(kind='weather_source_origin_candidate_register',
        schema_version=1, status='candidate', release_scope=scope,
        required_source_origins=[[s, origin] for s in scope['source_ids']], records=[dict(source_id=s,
        origin=origin, status='pending', availability_by_cutoff_established=False,
        publication_evidence=[], blockers=['historical edition unresolved']) for s in scope['source_ids']]))
    contract = put(runtime / 'contract.json', dict(kind='fixture'))
    evidence = dict(stage_contract=contract, producer_qualification=q, collector_manifest=manifest,
        consumer_authorization=consumer, controller_snapshot=snapshot, source_origin_register=register,
        protected_forecast_configuration=protected)
    evidence = {key: normalized(ref, runtime, 'runtime') for key, ref in evidence.items()}
    # Nested identities intentionally retain the actual runtime absolute path.
    # Top-level qualification must be the same identity form used in producers.
    evidence.update(producer_qualification=q, collector_manifest=manifest, consumer_authorization=consumer)
    request = dict(kind='mean_weather_release_assessment_request', schema_version=1, mode='mean_control_candidate',
        evidence=evidence, code=codes, release_scope=scope,
        controller=dict(window_authorization=auth, window_started=started, window_receipt=None, ledger_prefix=active_ledger),
        candidates=[dict(origin=origin, completion=comp, manifest=manifest, validation_receipt=val,
                         weather_summary=summary, replay=replay, conversion=conversion)],
        filesystem_snapshot=dict(measured_at_utc='2026-12-09T12:00:02Z', path=str(runtime),
            device=runtime.stat().st_dev, free_bytes=90*mod.GIB,
            roots=[dict(path=str(p), device=p.stat().st_dev, logical_bytes=100) for p in family],
            storage_limits=copy.deepcopy(mod.STORAGE), ancillary_bytes=0, compact_summary_bytes=0),
        future_storage_caps=dict(history_retained_bytes=None, history_scratch_bytes=None, shared_store_bytes=None))
    return request, dict(repository=repo, runtime=runtime)


def run(package):
    return mod.assess(*package)


def rebind(package, evidence_key, change):
    request, roots = package
    ref = request['evidence'][evidence_key]
    path = mod.Reader(roots).path(ref)
    value = json.loads(path.read_bytes())
    change(value)
    new = put(path, value)
    request['evidence'][evidence_key] = new
    return new


def test_complete_candidate_is_still_hold(package):
    report = run(package)
    assert report['assessment_completed'] and report['status'] == 'HOLD'
    assert report['accepted_common_input_release'] is False
    assert report['source_requests_made'] == report['model_fits_started'] == 0
    assert report['member_paths_available'] is report['ensemble_spread_available'] is False
    assert report['numerical_future_candidates'][0]['native_fields'] == 448
    assert report['cumulative_ledger']['counters']['request_attempts'] == 2


@pytest.mark.parametrize('key,value', [('mode','legacy'), ('schema_version',2), ('kind','weather_input_release_handoff_request')])
def test_wrong_mode_and_schema(package, key, value):
    package[0][key] = value
    with pytest.raises(ValueError, match='mode_required'): run(package)


def test_unknown_top_level_field(package):
    package[0]['member_paths_available'] = True
    with pytest.raises(ValueError, match='mode_required'): run(package)


def test_missing_current_mapper_binding(package):
    del package[0]['code']['R/calibration/shared_model_inputs.R']
    with pytest.raises(ValueError, match='closure_incomplete'): run(package)


def test_changed_current_source_bytes(package):
    path = package[1]['repository'] / 'R/calibration/shared_model_inputs.R'
    path.write_bytes(path.read_bytes() + b'x')
    with pytest.raises(ValueError, match='size_changed'): run(package)


def test_later_active_ledger_append_is_permitted(package):
    ref = package[0]['controller']['ledger_prefix']
    with open(ref['path'], 'ab') as handle: handle.write(b'{"later":"not part of captured prefix"}\n')
    assert run(package)['cumulative_ledger']['counters']['bytes'] == 2


def test_prefix_rewrite_refused(package):
    ref = package[0]['controller']['ledger_prefix']
    path = Path(ref['path']); data = path.read_bytes(); path.write_bytes(data.replace(b'example', b'EXAMPLE', 1))
    with pytest.raises(ValueError, match='hash_changed'): run(package)


def test_prefix_truncation_refused(package):
    ref = package[0]['controller']['ledger_prefix']
    path = Path(ref['path']); path.write_bytes(path.read_bytes()[:-1])
    with pytest.raises(ValueError, match='size_changed'): run(package)


@pytest.mark.parametrize('name,value', [('retained_bytes',40*mod.GIB), ('maximum_attempts_per_request',3), ('source_body_bytes',16*mod.GIB)])
def test_current_family_caps_cannot_reset(package, name, value):
    rebind(package, 'collector_manifest', lambda row: row['limits'].__setitem__(name,value))
    with pytest.raises(ValueError, match='v2_mean_collector'): run(package)


@pytest.mark.parametrize('key', ['candidate_retained_bytes','protected_forecast_obligation_bytes','minimum_free_bytes','ancillary_bytes'])
def test_storage_reserve_and_cap_reset_refused(package, key):
    package[0]['filesystem_snapshot']['storage_limits'][key] += 1
    with pytest.raises(ValueError, match='limits_changed_or_reset'): run(package)


def test_retained_one_byte_excess(package):
    rows = package[0]['filesystem_snapshot']['roots']
    for row in rows: row['logical_bytes'] = 0
    rows[0]['logical_bytes'] = mod.STORAGE['candidate_retained_bytes'] + 1
    with pytest.raises(ValueError, match='retention_cap_exceeded'): run(package)


def test_one_byte_future_overcommit(package):
    request = package[0]
    baseline = sum(mod.STORAGE[key] for key in ('candidate_retained_bytes','protected_forecast_obligation_bytes','minimum_free_bytes','scratch_bytes'))
    request['future_storage_caps'] = dict(history_retained_bytes=1, history_scratch_bytes=1,
        shared_store_bytes=request['filesystem_snapshot']['free_bytes'] - baseline - 1)
    with pytest.raises(ValueError, match='one_byte_overcommit'): run(package)


def test_exact_future_storage_boundary(package):
    request = package[0]
    baseline = sum(mod.STORAGE[key] for key in ('candidate_retained_bytes','protected_forecast_obligation_bytes','minimum_free_bytes','scratch_bytes'))
    request['future_storage_caps'] = dict(history_retained_bytes=1, history_scratch_bytes=1,
        shared_store_bytes=request['filesystem_snapshot']['free_bytes'] - baseline - 2)
    assert run(package)['joint_storage']['all_future_caps_declared'] is True


def test_missing_source_row_refused(package):
    rebind(package, 'source_origin_register', lambda row: row['records'].pop())
    with pytest.raises(ValueError, match='source_coverage_incomplete'): run(package)


def test_pending_source_not_qualified_by_label(package):
    rebind(package, 'source_origin_register', lambda row: row['records'][0].__setitem__('status','qualified_evidence_only'))
    with pytest.raises(ValueError, match='evidence_not_complete'): run(package)


def test_registered_finite_scope_not_all51(package):
    report = run(package)
    assert report['selected_release_scope']['origins'] == ['2021-01-23']
    assert report['source_register']['status'] == 'HOLD'


def test_duplicate_candidate_refused(package):
    package[0]['candidates'] *= 2
    with pytest.raises(ValueError, match='duplicate_candidate'): run(package)


def test_native_payload_one_byte_change(package):
    path = package[1]['runtime'] / 'native.fixture'
    path.write_bytes(path.read_bytes() + b'x')
    with pytest.raises(ValueError, match='size_changed'): run(package)


def test_frozen_native_source_one_byte_change(package):
    path = package[1]['runtime'] / 'current/sources/continue_gefs_mean_future.py'
    path.write_bytes(path.read_bytes() + b'x')
    with pytest.raises(ValueError, match='size_changed'): run(package)


def test_wrong_producer_profile_for_schema(package):
    rebind(package,'producer_qualification',lambda row: row['supported_schemas'][0].__setitem__('completion_schema_version',1))
    # Rebinding only the asserted qualification cannot silently qualify the
    # actual manifest's different qualification lineage.
    with pytest.raises(ValueError, match='qualification_mismatch'): run(package)


def test_index_progress_is_not_complete_origin_count(package):
    rebind(package,'controller_snapshot',lambda row: row.__setitem__('completed_origins',224))
    with pytest.raises(ValueError, match='origin_counts_invalid'): run(package)


def test_naive_snapshot_time_refused(package):
    package[0]['filesystem_snapshot']['measured_at_utc']='2026-12-09T12:00:00'
    with pytest.raises(ValueError, match='UTC_timestamp'): run(package)


def test_duplicate_and_nonfinite_json_refused():
    for raw in (b'{"a":1,"a":2}', b'{"a":NaN}'):
        with pytest.raises(ValueError): mod.parse(raw)


def test_runtime_reference_escape(package):
    request, roots = package
    outside = put(roots['runtime'].parent/'outside.json',dict(kind='no'))
    request['evidence']['controller_snapshot'] = outside
    with pytest.raises(ValueError, match='escapes_evidence_root'): run(package)


def test_candidate_contract_not_legacy_qualified_receipt(package):
    rebind(package,'source_origin_register',lambda row: row.__setitem__('kind','weather_to_refit_source_origin_edition_register'))
    with pytest.raises(ValueError, match='candidate_source_register'): run(package)


def test_settled_request_identifier_reuse_is_not_a_budget_reset(package):
    request, roots = package
    ref = request['controller']['ledger_prefix']
    rows = [json.loads(line) for line in Path(ref['path']).read_bytes().splitlines()]
    for row in rows[3:]: row['request_id'] = 'r1'
    raw = ''.join(json.dumps(row)+'\n' for row in rows).encode()
    new = put(Path(ref['path']),raw,raw=True)
    result = mod.ledger(new,mod.Reader(roots),mod.LIMITS)
    assert result['counters']['request_attempts'] == 2
    assert result['lifetime_exact_request_keys'] == 2


def test_duplicate_active_request_identifier_refused(package):
    ref = package[0]['controller']['ledger_prefix']
    rows = [json.loads(line) for line in Path(ref['path']).read_bytes().splitlines()]
    rows.insert(1,dict(rows[0]))
    new = put(Path(ref['path']),''.join(json.dumps(row)+'\n' for row in rows).encode(),raw=True)
    with pytest.raises(ValueError,match='duplicate_active_request_id'):
        mod.ledger(new,mod.Reader(package[1]),mod.LIMITS)


def test_legacy_supplementary_response_does_not_charge_twice(package):
    ref = package[0]['controller']['ledger_prefix']
    raw = Path(ref['path']).read_bytes()+b'{"event":"response","request_id":"r2"}\n'
    new = put(Path(ref['path']),raw,raw=True)
    result=mod.ledger(new,mod.Reader(package[1]),mod.LIMITS)
    assert result['counters']['bytes'] == result['counters']['request_attempts'] == 2


def test_unknown_charged_event_refused(package):
    ref = package[0]['controller']['ledger_prefix']
    raw = Path(ref['path']).read_bytes()+b'{"event":"new_body_charge","charged_bytes":99}\n'
    new = put(Path(ref['path']),raw,raw=True)
    with pytest.raises(ValueError,match='unknown_ledger_event'):
        mod.ledger(new,mod.Reader(package[1]),mod.LIMITS)


def test_new_preparation_stage_shares_existing_retention_cap(package):
    request, roots = package
    extra = roots['runtime']/'new_preparation'
    extra.mkdir()
    request['filesystem_snapshot']['additional_preparation_roots'] = [dict(
        path=str(extra),device=extra.stat().st_dev,logical_bytes=mod.STORAGE['candidate_retained_bytes'])]
    with pytest.raises(ValueError,match='retention_cap_exceeded'): run(package)


def test_overlapping_new_preparation_root_refused(package):
    request=package[0]
    request['filesystem_snapshot']['additional_preparation_roots']=[dict(
        request['filesystem_snapshot']['roots'][0])]
    with pytest.raises(ValueError,match='additional_preparation_roots_overlap'): run(package)


def test_complete_field_count_not_a_parent_progress_count(package):
    request, roots=package
    ref=request['candidates'][0]['completion']
    obj=json.loads(Path(ref['path']).read_bytes());obj['native_fields']=447
    new=put(Path(ref['path']),obj)
    request['candidates'][0]['completion']=new
    with pytest.raises(ValueError,match='completion_not_complete'): run(package)


def test_profile_sha_does_not_qualify_another_schema(package):
    request, roots=package
    reader=mod.Reader(roots)
    item=request['candidates'][0]
    completion=reader.document(item['completion']);manifest=reader.document(item['manifest'])
    qualification=reader.document(request['evidence']['producer_qualification'])
    qualification['supported_schemas'][0]['completion_schema_version']=1
    with pytest.raises(ValueError,match='schema_profile_not_qualified'):
        mod.qualified_profile(completion,manifest,qualification,reader)


def test_another_configuration_cannot_replace_bound_obligation(package):
    request,roots=package
    other=put(roots['runtime']/'unrelated_configuration.json',dict(kind='gefs_remaining_origins_preparation',
        resource_limits=dict(retained_bytes=40*mod.GIB,minimum_free_bytes=30*mod.GIB)))
    request['evidence']['protected_forecast_configuration']=other
    with pytest.raises(ValueError,match='actual_ancestor_configuration'): run(package)


def test_scientific_capability_claim_cannot_be_promoted(package):
    rebind(package,'controller_snapshot',lambda row:row.__setitem__('member_level_paths_reconstructed',True))
    with pytest.raises(ValueError,match='unqualified_scientific_capability'): run(package)


def test_same_exact_request_third_attempt_refused(package):
    request,roots=package
    ref=request['controller']['ledger_prefix']
    rows=[]
    for i in range(3):
        rows.extend([dict(event='request',request_id='reused',url='https://example.test/same',reserved_bytes=1),
            dict(event='body_charge',request_id='reused',read_bytes=1,cumulative_bytes=i+1),
            dict(event='request_complete',request_id='reused')])
    new=put(Path(ref['path']),''.join(json.dumps(row)+'\n' for row in rows).encode(),raw=True)
    with pytest.raises(ValueError,match='exact_request_cap_reset'):
        mod.ledger(new,mod.Reader(roots),mod.LIMITS)


def test_actual_historical_root_profile_retains_separate_global_envelope():
    assert mod.ROOT_LIMITS['retained_bytes'] == 4093640704
    assert mod.LIMITS['retained_bytes'] == 4294967296
    mod.historical_root_profile(dict(kind='gefs_future_mean_candidate_campaign',limits=mod.ROOT_LIMITS))


@pytest.mark.parametrize('retained',[1,4093640703,4093640705,4294967296])
def test_other_smaller_or_larger_root_allocations_are_not_implicitly_qualified(retained):
    with pytest.raises(ValueError,match='bound_historical_root_allocation_changed'):
        mod.historical_root_profile(dict(kind='gefs_future_mean_candidate_campaign',
                                        limits=dict(mod.ROOT_LIMITS,retained_bytes=retained)))
