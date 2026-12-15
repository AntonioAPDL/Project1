"""Analytic daily integrals, quality brackets and common scoring policy."""
from copy import deepcopy
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
import gauge_observation_release as observation
import prepare_input_acceptance as release


def signature(approval='Approved', qualifier=None):
    return json.dumps(dict(approval_status=approval, qualifier=qualifier))


def path(offset=5):
    start = datetime(2000, 1, 1, tzinfo=timezone.utc)
    return {start + timedelta(minutes=15*k+offset):
        (Decimal(100)+Decimal(15*k+offset)/60,signature()) for k in range(-2,100)}


@pytest.mark.parametrize('offset', [0,5,10])
def test_linear_daily_mean_is_analytic_and_transformed_after_averaging(offset):
    r=observation.evaluate_day(path(offset),'2000-01-01')
    assert r['gauge_observed'] and Decimal(r['gauge_cms'])==112
    assert r['midnight_interpolation_applied'] == (offset!=0)
    assert r['gauge_log1p_cms']==pytest.approx(__import__('math').log1p(112))


@pytest.mark.parametrize('approval,qualifier', [('Approved',None),('Approved',''),('Approved',[]),
    ('Provisional',None),('Approved',['Ice']),('Approved',['Approved']),('Approved',{}),(None,None)])
def test_only_declared_native_approval_and_unflagged_encodings_pass(approval,qualifier):
    assert observation.quality_good(signature(approval,qualifier)) == (
        approval=='Approved' and qualifier in (None,'',[]))


@pytest.mark.parametrize('point', ['left_bracket','right_bracket','internal'])
def test_flagged_used_sample_excludes_whole_day_including_midnight_brackets(point):
    p=path();stamps=sorted(p)
    right_bracket=min(t for t in stamps if t>=datetime(2000,1,2,tzinfo=timezone.utc))
    stamp={'left_bracket':stamps[1], 'right_bracket':right_bracket, 'internal':stamps[30]}[point]
    p[stamp]=(p[stamp][0],signature('Approved',['Ice']))
    r=observation.evaluate_day(p,'2000-01-01')
    assert r['numerically_complete'] and not r['gauge_observed']
    assert r['gauge_cms'] is None and r['unavailable_reason']=='APPROVAL_OR_QUALIFIER'


def test_flag_outside_consumed_segments_cannot_exclude_good_day():
    p=path();stamp=min(p);p[stamp]=(p[stamp][0],signature('Provisional'))
    assert observation.evaluate_day(p,'2000-01-01')['gauge_observed']


@pytest.mark.parametrize('failure',['left_extrapolation','right_extrapolation','gap','invalid'])
def test_unavailable_day_retains_date_and_has_no_numerical_imputation(failure):
    p=path();stamps=sorted(p)
    if failure=='left_extrapolation':p={t:v for t,v in p.items() if t.date()==date(2000,1,1)}
    if failure=='right_extrapolation':p={t:v for t,v in p.items() if t.date()<=date(2000,1,1)}
    if failure=='gap':
        for t in stamps[20:26]:del p[t]
    if failure=='invalid':p[stamps[30]]=(None,signature())
    r=observation.evaluate_day(p,'2000-01-01')
    assert r['date']=='2000-01-01' and not r['gauge_observed'] and not r['numerically_complete']
    assert r['gauge_cms'] is None and r['unavailable_reason']=='NUMERICAL_SUPPORT'


@pytest.mark.parametrize('key,value', [('maximum_internal_gap_seconds',7200),
    ('maximum_midnight_bracket_seconds',7200),('extrapolation_permitted',True),
    ('nonempty_qualifier_arrays_accepted',True),('full_data_fitting_authorized',True),
    ('historical_numerical_vintage_certified',True),('last_gauge_training_target','T'),
    ('native_cfs_to_cms','1'),('time_series_id','another-series')])
def test_policy_cannot_expand_gaps_or_adopt_historical_editions(key,value):
    p=json.loads((release.REPO/'config/input_observation_policy_20261214.json').read_text())
    observation.validate_policy(p)
    p[key]=value
    with pytest.raises(ValueError):observation.validate_policy(p)


def scoring_fixture():
    origin='2000-01-01';start=date(1993,1,1);end=date(2000,1,29)
    gauge=[]
    for k in range((end-start).days+1):
        day=str(start+timedelta(days=k));observed=day!='2000-01-15'
        gauge.append(dict(date=day,gauge_observed=str(observed).upper(),
            gauge_cms='2' if observed else '',gauge_log1p_cms='1.0986122886681098' if observed else '',
            unavailable_reason='' if observed else 'NUMERICAL_SUPPORT'))
    index={r['date']:r for r in gauge}
    origins={origin:dict(role='calibration',state_end=origin,history_start=str(start),
        state_days=(date.fromisoformat(origin)-start).days+1,gauge_training_last_target='1999-12-31',
        gauge_training_observed_days=(date.fromisoformat(origin)-start).days,
        gauge_training_missing_days=0,full_model_bundle_accepted=False)}
    cases=[]
    for lead in range(1,29):
        target=str(date.fromisoformat(origin)+timedelta(days=lead));r=index[target]
        cases.append(dict(origin=origin,lead=str(lead),target_date=target,role='calibration',
            observed=r['gauge_observed'],gauge_cms=r['gauge_cms'],gauge_log1p_cms=r['gauge_log1p_cms'],
            reason=r['unavailable_reason'],within_eight_day_comparison=str(lead<=8).upper()))
    return gauge,cases,origins


def test_common_scoring_masks_preserve_missing_target_and_state_T():
    g,c,o=scoring_fixture();release.validate_cases(g,c,o)
    assert len(c)==28 and sum(r['observed']=='TRUE' for r in c)==27


@pytest.mark.parametrize('failure',['target','mask','value','duplicate','missing','horizon','role','training_T','adopt'])
def test_scoring_and_training_calendar_changes_are_refused(failure):
    g,c,o=deepcopy(scoring_fixture())
    if failure=='target':c[0]['target_date']='2000-01-01'
    if failure=='mask':c[13]['observed']='TRUE'
    if failure=='value':c[0]['gauge_cms']='22'
    if failure=='duplicate':c.append(dict(c[0]))
    if failure=='missing':c.pop()
    if failure=='horizon':c[8]['within_eight_day_comparison']='TRUE'
    if failure=='role':c[0]['role']='test'
    if failure=='training_T':o['2000-01-01']['gauge_training_last_target']='2000-01-01'
    if failure=='adopt':o['2000-01-01']['full_model_bundle_accepted']=True
    with pytest.raises(ValueError):release.validate_cases(g,c,o)


def test_reference_integrity_refuses_changed_content(tmp_path):
    p=tmp_path/'native.csv';p.write_text('original')
    reference=release.ref(p);assert release.checked(reference)==b'original'
    p.write_text('modified')
    with pytest.raises(ValueError):release.checked(reference)
