"""Complete-domain and accounting failures in the independent range quote."""
import copy
from datetime import date, timedelta
from pathlib import Path
import sys
import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
import audit_gefs_expanded_phase as q


@pytest.fixture
def domain():
    rows=[]; records=[]
    for index in range(5208):
        key=f'parent{index}'; target=(date(2021,1,25)+timedelta(days=index//8)).isoformat()
        task=dict(source_key=key,url='https://example.test/'+key,historical_targets=[target])
        rows.append(dict(parent_key=key,task=task,native_cache_candidate_refs=[],native_exact_attempts=[]))
        records.append(dict(task=task,parent=dict(size=100),ranges=[
            dict(short_name='APCP',start=0,end=19),dict(short_name='SOILW',start=20,end=39)],
            selected_native_bytes=40,**q.e.FLAGS))
    return dict(rows=rows),records


def test_complete_quote_is_exact_and_has_no_native_permission(domain):
    result=q.native_quote(*domain)
    assert result['parents']==5208 and result['fields']==10416 and result['days']==651
    assert result['selected_native_body_bytes']==5208*40
    assert result['proposed_new_native_GETs']==10416
    assert result['native_acquisition_authorized'] is False
    assert result['resource_admission_for_native_passed'] is False
    assert result['new_native_authority_required'] is True


@pytest.mark.parametrize('mutation',[
    lambda p,r:r.pop(),
    lambda p,r:r.__setitem__(1,copy.deepcopy(r[0])),
    lambda p,r:r[0].update(selected_native_bytes=41),
    lambda p,r:r[0]['parent'].update(size=True),
    lambda p,r:r[0]['ranges'][1].update(start=19),
    lambda p,r:r[0]['ranges'][0].update(end=2*1024**2),
    lambda p,r:r[0]['ranges'][1].update(short_name='APCP'),
    lambda p,r:p['rows'][0]['native_cache_candidate_refs'].append({'unreviewed':'cache'}),
    lambda p,r:p['rows'][0]['native_exact_attempts'].append({'attempts':1}),
    lambda p,r:r[0].update(source_adopted=True),
    lambda p,r:r[0].update(native_acquisition_authorized=True),
    lambda p,r:r[0].update(model_fits_started=False),
    lambda p,r:r[0]['task'].update(historical_targets=[]),
])
def test_incomplete_changed_overlapping_or_unreviewed_quote_refused(domain,mutation):
    plan,records=domain;mutation(plan,records)
    with pytest.raises(ValueError):q.native_quote(plan,records)


def costs(**changes):
    value=dict(requests=2,settled=2,body_bytes=100,header_bytes=20,
               uncertain_body_bytes=0,uncertain_header_bytes=0,unsettled_requests=0)
    value.update(changes);return dict(costs=value)


def test_phase_costs_accumulate_without_reset():
    result=q.sum_costs([costs(),costs(requests=4,settled=4,body_bytes=200)])
    assert result['requests']==6 and result['body_bytes']==300


@pytest.mark.parametrize('change',[dict(settled=1),dict(uncertain_body_bytes=1),
    dict(uncertain_header_bytes=1),dict(unsettled_requests=1),dict(body_bytes=-1),dict(requests=True)])
def test_uncertain_negative_or_incomplete_accounting_cannot_pass(change):
    with pytest.raises(ValueError):q.sum_costs([costs(**change)])


def test_unknown_cost_shape_refused():
    row=costs();row['costs']['new_reset_allowance']=100
    with pytest.raises(ValueError):q.sum_costs([row])


def profiles():
    initial=dict(cap=100, source={'sha256':'fixed'}, locks=['original'],
                 closed_chunks={'pilot':{'acceptance':'immutable'}})
    final=copy.deepcopy(initial); final['closed_chunks']['2021-01']={'acceptance':'new'}
    return initial,final


def test_profile_extension_preserves_original_chain():
    q.validate_profile_chain(*profiles(), ['2021-01'])


@pytest.mark.parametrize('mutation',[
    lambda v:v.update(cap=101), lambda v:v.update(source={'sha256':'changed'}),
    lambda v:v.update(locks=['different']), lambda v:v.update(extra='schema'),
    lambda v:v['closed_chunks']['pilot'].update(acceptance='replaced'),
    lambda v:v['closed_chunks'].pop('pilot'),
    lambda v:v['closed_chunks'].update(unexpected={'acceptance':'other'}),
])
def test_changed_profile_chain_refused(mutation):
    initial,final=profiles();mutation(final)
    with pytest.raises(ValueError):q.validate_profile_chain(initial,final,['2021-01'])


def test_profile_cannot_reclose_existing_chunk():
    initial,final=profiles()
    with pytest.raises(ValueError):q.validate_profile_chain(initial,final,['pilot','2021-01'])


def test_worker_command_and_limits_are_bound():
    a={'source':{'path':'/frozen/run.py','sha256':'fixed'}}
    worker={'argv':[sys.executable,'-B','/frozen/run.py','--authority','/run/authority.json','--worker'],
            'source':a['source']}
    final={'actual_rlimits':dict(RLIMIT_AS=[2*1024**3]*2,RLIMIT_CPU=[14400,14520],
                               RLIMIT_FSIZE=[32*q.e.MIB]*2,RLIMIT_NOFILE=[128]*2)}
    q.validate_worker_witness(worker,a,'/run/authority.json',final)
    changed=copy.deepcopy(worker);changed['argv'][-1]='--watch'
    with pytest.raises(ValueError):q.validate_worker_witness(changed,a,'/run/authority.json',final)
    final['actual_rlimits']['RLIMIT_CPU']=[14400,-1]
    with pytest.raises(ValueError):q.validate_worker_witness(worker,a,'/run/authority.json',final)
