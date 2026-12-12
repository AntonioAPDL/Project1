"""Offline supplement contracts; fictional summaries and one bounded real replay."""
import copy
import hashlib
import json
from pathlib import Path
import socket
import sys
from urllib.parse import urlencode

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'scripts'))
import prepare_historical_acquisition_readiness as q
from test_first_origin_acquisition_envelope import price  # Reuse original price fixture.


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def forbidden(*args, **kwargs): raise AssertionError('No acquisition in specification preparation')
    monkeypatch.setattr(socket, 'socket', forbidden)
    monkeypatch.setattr(socket, 'create_connection', forbidden)


def ref(path):
    raw = path.read_bytes()
    return dict(path=str(path), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def store(path, value):
    path.write_text(json.dumps(value))
    return path


@pytest.fixture
def inputs(tmp_path, price):
    price_path = store(tmp_path/'price.json', price)
    proposal = q.envelope.build(price_path)
    paths = {'envelope': store(tmp_path/'envelope.json', proposal)}
    series='81fdf73e98614040959b5c3b2dcc7423'
    metadata=dict(id=series,monitoring_location_id='USGS-11160500',parameter_code='00060',
        statistic_id='00011',unit_of_measure='ft^3/s',computation_identifier='Instantaneous',
        computation_period_identifier='Points')
    parent=dict(selected_series=dict(time_series_id=series,metadata=metadata))
    flags = dict(source_adopted=False, historical_source_release=False,
        quality_policy_adopted=False, fitting_authorized=False)
    for name, start, end, points, raw, gz, body, strict in (
            ('january1993','1993-01-01','1993-02-01',2977,1473029,91558,1473416,31),
            ('january2010_original','2010-01-01','2010-02-01',2976,1473603,89555,1473982,30),
            ('december2022','2022-12-01','2023-01-01',2977,1474225,90415,1474598,31)):
        archive = dict(uncompressed_bytes=raw,
            gzip=dict(path=str(tmp_path/(name+'.UNOPENED_NATIVE.gz')), bytes=gz, sha256='a'*64))
        summary = dict(requested_days=31, numerically_complete_days=31, native_points=points,
            approved_no_other_flag_candidate_days=strict, largest_observed_spacing_seconds=900,
            first_native_timestamp_utc=start+'T00:00:00+00:00',last_native_timestamp_utc=end+'T00:00:00+00:00',
            missing_or_incomplete_days=[])
        account = dict(within_limits=True, unsettled_or_ambiguous=False,
            costs=dict(attempts=1, body=body, header=1085, uncertain_body=0, uncertain_header=0))
        task=dict(method='GET',start_day=start,end_exclusive=end,max_body_bytes=8*1024**2,
            url='https://api.waterdata.usgs.gov/ogcapi/v1/collections/continuous/items?'+urlencode(dict(
                f='json',time_series_id=series,datetime=start+'T00:00:00Z/'+end+'T00:00:00Z',limit=10000)))
        value = dict(status='HOLD' if 'original' in name else 'DIAGNOSTIC_MONTH_CAPTURED',
            summary=summary, native_archive=archive, accounting=account, task=task, **flags)
        if name=='january1993':
            plan_path=store(tmp_path/'january1993.plan.json',dict(task=task,parent=parent))
            value.update(plan=ref(plan_path),parent=parent,
                kind='usgs_utc_history_diagnostic_month_pilot_v1',full_month_numerically_complete=True)
        paths[name] = store(tmp_path/(name+'.json'), value)
    original = json.loads(paths['january2010_original'].read_bytes())
    repaired = dict(status='DIAGNOSTIC_MONTH_RECONCILED', original_receipt=ref(paths['january2010_original']),
        original_native_archive=original['native_archive'], summary=original['summary'],
        new_network_requests=0, old_requests_retried=0, original_status_preserved='HOLD', **flags)
    paths['january2010_reconciliation'] = store(tmp_path/'repair.json', repaired)
    counts = dict(unique_dates=729, origin_target_pairs=1428, numerical_days=721,
        numerical_pairs=1414, primary_days=719, primary_pairs=1410,
        strict_sensitivity_days=718, strict_sensitivity_pairs=1408)
    policy = dict(kind='verification_quality_policy_release_v1', status='OUTCOME_QUALITY_POLICY_APPLIED',
        policy_adopted=True, policy_id='approved_utc_discharge_allow_revised_exclude_estimated_v1',
        training_use_permitted=False, comparison_mask_final=False, **counts)
    paths['verification_policy'] = store(tmp_path/'policy.json', policy)
    replay = dict(kind='independent_verification_quality_policy_replay_v1', status='PASS',
        parent_receipt=ref(paths['verification_policy']), training_use_permitted=False,
        comparison_mask_final=False, **counts)
    paths['verification_replay'] = store(tmp_path/'replay.json', replay)
    return paths


def mutate(paths, name, change):
    path = paths[name]; data = json.loads(path.read_bytes()); change(data); store(path, data)


def test_exact_month_boundaries_scopes_and_quality_roles(inputs):
    result = q.build(paths=inputs)
    assert result['disposition'] == 'PREPARATION_COMPLETE_ACQUISITION_HELD'
    first, union = result['gauge']['scopes']
    assert [r['monthly_chunks'] for r in first['scenarios']] == [337]*3
    assert [r['duplicate_month_boundary_points'] for r in first['scenarios']] == [336]*3
    assert [r['duplicate_month_boundary_points'] for r in union['scenarios']] == [360]*3
    assert [r['calendar_days'] for r in first['scenarios']] == [10249]*3
    assert [r['calendar_days'] for r in union['scenarios']] == [10979]*3
    assert [r['theoretical_page_requests_at_10000_points'] for r in union['scenarios']] == [361,361,1804]
    for scope in (first, union):
        for row in scope['scenarios']:
            assert row['monthly_requested_points_including_shared_midnights'] == row['unique_points_if_dense']+row['duplicate_month_boundary_points']
            assert row['estimate_is_upper_bound'] is row['estimate_is_acquisition_authority'] is False
    assert first['scenarios'][0]['estimated_gzip_native_bytes'] == 30270453
    assert union['scenarios'][0]['estimated_gzip_native_bytes'] == 32426510
    assert union['scenarios'][0]['estimated_body_bytes'] == 522248918
    assert union['scenarios'][0]['estimated_uncompressed_native_bytes'] == 522116815
    assert result['gauge']['diagnostic_unique_days'] == 93
    assert result['gauge']['diagnostic_strict_candidate_days'] == 92
    assert result['verification_outcomes']['primary_days'] == 719
    assert result['verification_outcomes']['primary_pairs'] == 1410
    assert result['verification_outcomes']['training_use_permitted'] is False
    assert result['gauge']['repeat_completed_month_pilot_recommended'] is False


def test_nldas_policy_arithmetic_is_inherited_and_not_an_actual_peak(inputs):
    result = q.build(paths=inputs)
    choices = result['nldas_prefix']['alternatives']
    assert [r['policy']['request_attempts_cap'] for r in choices] == [999,2331]
    assert [r['policy_content_scratch_plus_provisional_padding_bytes'] for r in choices] == [130248704,228454400]
    for row in choices:
        assert row['actual_peak_disk_bytes'] is row['filesystem_directory_inode_metadata_bytes'] is None
        assert row['coalesced_aggregate_ledger_executor_implemented'] is False
        assert row['new_full_history_executor_and_offline_failure_tests_still_required'] is True
    assert result['joint_peak_disk']['actual_peak_bytes'] is None
    assert all(result[k] is None for k in q.UNKNOWN_TOTALS)
    assert result['full_history_acquisition_authorized'] is result['fitting_authorized'] is False


@pytest.mark.parametrize('change', ['counts','adopt_training','settlement','repair_ancestry',
    'repair_retry','repair_archive','policy_not_adopted','policy_old_count','policy_training',
    'replay_count','replay_parent','final_comparison_mask','envelope_unknown_zero','envelope_caps',
    'envelope_acceptance','envelope_source','duplicate_component'])
def test_changed_evidence_or_inferred_acceptance_is_refused(inputs, change):
    if change == 'counts': mutate(inputs,'january1993',lambda x:x['summary'].update(native_points=0))
    elif change == 'adopt_training': mutate(inputs,'january1993',lambda x:x.update(source_adopted=True))
    elif change == 'settlement': mutate(inputs,'december2022',lambda x:x['accounting'].update(unsettled_or_ambiguous=True))
    elif change == 'repair_ancestry': mutate(inputs,'january2010_reconciliation',lambda x:x['original_receipt'].update(sha256='b'*64))
    elif change == 'repair_retry': mutate(inputs,'january2010_reconciliation',lambda x:x.update(old_requests_retried=1))
    elif change == 'repair_archive': mutate(inputs,'january2010_reconciliation',lambda x:x['original_native_archive'].update(uncompressed_bytes=1))
    elif change == 'policy_not_adopted': mutate(inputs,'verification_policy',lambda x:x.update(policy_adopted=False))
    elif change == 'policy_old_count': mutate(inputs,'verification_policy',lambda x:x.update(primary_days=718))
    elif change == 'policy_training': mutate(inputs,'verification_policy',lambda x:x.update(training_use_permitted=True))
    elif change == 'replay_count': mutate(inputs,'verification_replay',lambda x:x.update(primary_pairs=1408))
    elif change == 'replay_parent': mutate(inputs,'verification_replay',lambda x:x['parent_receipt'].update(sha256='b'*64))
    elif change == 'final_comparison_mask': mutate(inputs,'verification_replay',lambda x:x.update(comparison_mask_final=True))
    elif change == 'envelope_unknown_zero': mutate(inputs,'envelope',lambda x:x.update(full_bundle_peak_disk_bytes_cap=0))
    elif change == 'envelope_caps': mutate(inputs,'envelope',lambda x:x['components'][1]['alternative_envelopes'][0].update(request_attempts_cap=1))
    elif change == 'envelope_acceptance': mutate(inputs,'envelope',lambda x:x.update(accepted_for_model_inputs=True))
    elif change == 'envelope_source': mutate(inputs,'envelope',lambda x:x['source'].update(sha256='b'*64))
    elif change == 'duplicate_component': mutate(inputs,'envelope',lambda x:x['components'].append(copy.deepcopy(x['components'][0])))
    with pytest.raises(ValueError): q.build(paths=inputs)


def test_no_native_files_or_ledger_arrays_opened_and_all_rereads_counted(inputs, monkeypatch):
    original = Path.read_bytes; reads = []
    def bounded(path):
        assert 'UNOPENED_NATIVE' not in str(path)
        assert path.suffix in ('.py','.json')
        raw = original(path); reads.append((str(path),len(raw))); return raw
    monkeypatch.setattr(Path,'read_bytes',bounded)
    before = {k: original(v) for k,v in inputs.items()}
    result = q.build(paths=inputs)
    assert result['metadata_read_bytes'] == sum(n for _,n in reads)
    assert result['metadata_read_bytes'] >= 2*sum(r['bytes'] for r in result['small_file_identities'])
    assert all(original(inputs[k]) == raw for k,raw in before.items())
    assert result['native_arrays_read'] == result['native_archives_decompressed'] == 0
    assert result['runtime_locks_acquired'] == result['runtime_files_written'] == 0


def test_duplicate_and_nonfinite_json_are_refused(inputs):
    path=inputs['verification_replay']; raw=path.read_text()
    path.write_text(raw[:-1]+',"primary_pairs":1410}')
    with pytest.raises(ValueError,match='Duplicate JSON'): q.build(paths=inputs)
    path.write_text(raw[:-1]+',"bad":NaN}')
    with pytest.raises(ValueError,match='Nonfinite JSON'): q.build(paths=inputs)


def test_cli_has_no_write_or_network_mode(inputs, monkeypatch, capsys):
    monkeypatch.setattr(q,'PATHS',inputs)
    monkeypatch.setattr(sys,'argv',['prepare_historical_acquisition_readiness.py'])
    q.main()
    assert json.loads(capsys.readouterr().out)['runtime_files_written'] == 0


def test_older_pilot_schema_uses_bound_query_without_inventing_endpoint_fields(inputs):
    def remove(value):
        value['summary'].pop('first_native_timestamp_utc')
        value['summary'].pop('last_native_timestamp_utc')
    mutate(inputs,'january1993',remove)
    result=q.build(paths=inputs)
    assert result['gauge']['diagnostic_months'][0]['endpoint_summary_fields_present'] is False
    mutate(inputs,'january1993',lambda x:x.update(full_month_numerically_complete=False))
    with pytest.raises(ValueError):q.build(paths=inputs)


@pytest.mark.parametrize('field', ['requested_days','numerically_complete_days','native_points'])
@pytest.mark.parametrize('bad',[True,False,31.0])
def test_summary_counts_require_integers(inputs,field,bad):
    mutate(inputs,'january1993',lambda x:x['summary'].update({field:bad}))
    with pytest.raises(ValueError): q.build(paths=inputs)


@pytest.mark.parametrize('field',['attempts','uncertain_body','uncertain_header'])
@pytest.mark.parametrize('bad',[True,False,0.0])
def test_account_counts_require_integers(inputs,field,bad):
    mutate(inputs,'december2022',lambda x:x['accounting']['costs'].update({field:bad}))
    with pytest.raises(ValueError): q.build(paths=inputs)


@pytest.mark.parametrize('field',['new_network_requests','old_requests_retried'])
@pytest.mark.parametrize('bad',[False,0.0])
def test_zero_retry_counts_require_integers(inputs,field,bad):
    mutate(inputs,'january2010_reconciliation',lambda x:x.update({field:bad}))
    with pytest.raises(ValueError): q.build(paths=inputs)


@pytest.mark.parametrize('change',['month','site','series','quantity','statistic','endpoint','url_series','url_duplicate'])
def test_other_site_month_series_or_utc_operator_cannot_borrow_names(inputs,change):
    if change in ('site','series','quantity','statistic'):
        early=json.loads(inputs['january1993'].read_bytes())
        plan_path=Path(early['plan']['path']); plan=json.loads(plan_path.read_bytes())
        key,value={'site':('monitoring_location_id','USGS-00000000'),
            'series':('id','different'),'quantity':('parameter_code','00065'),
            'statistic':('statistic_id','00003')}[change]
        plan['parent']['selected_series']['metadata'][key]=value
        store(plan_path,plan); early['parent']=plan['parent'];early['plan']=ref(plan_path)
        store(inputs['january1993'],early)
    elif change=='month': mutate(inputs,'december2022',lambda x:x['task'].update(start_day='2021-12-01'))
    elif change=='endpoint': mutate(inputs,'december2022',lambda x:x['summary'].update(last_native_timestamp_utc='2023-01-01T00:15:00+00:00'))
    elif change=='url_series': mutate(inputs,'december2022',lambda x:x['task'].update(url=x['task']['url'].replace('81fdf73e98614040959b5c3b2dcc7423','different')))
    else: mutate(inputs,'december2022',lambda x:x['task'].update(url=x['task']['url']+'&limit=10000'))
    with pytest.raises(ValueError):q.build(paths=inputs)


def test_actual_retained_small_summaries_without_native_replay():
    if not all(p.is_file() for p in q.PATHS.values()):
        pytest.skip('Actual retained summary integration requires this research workspace')
    result=q.build()
    assert result['verification_outcomes']['primary_pairs'] == 1410
    assert result['gauge']['scopes'][0]['scenarios'][2]['theoretical_page_requests_at_10000_points'] == 1684
    assert result['metadata_read_bytes'] < 1024**2
