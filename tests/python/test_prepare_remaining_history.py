"""Calendar, retained-query and permission checks; no network or real data."""
from copy import deepcopy
from pathlib import Path
import socket
import sys

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
import prepare_remaining_history as p


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(socket,'create_connection',lambda *a,**k:pytest.fail('Network forbidden'))


def test_leap_day_and_month_boundaries():
    chunks,counts=p.missing_windows('2000-02-27','2000-03-03',[('2000-02-28','2000-03-01')])
    assert counts==dict(calendar_days=5,retained_query_dates=2,missing_query_dates=3)
    assert [(c['start_day'],c['end_exclusive']) for c in chunks]==[
        ('2000-02-27','2000-02-28'),('2000-03-01','2000-03-03')]
    assert p.dates('2000-02-28','2000-03-01')==['2000-02-28','2000-02-29']


def test_disconnected_ranges_do_not_request_retained_middle():
    chunks,c=p.missing_windows('2021-01-01','2021-01-06',[('2021-01-03','2021-01-04')])
    assert [p.dates(x['start_day'],x['end_exclusive']) for x in chunks]==[
        ['2021-01-01','2021-01-02'],['2021-01-04','2021-01-05']]
    assert c['missing_query_dates']==4


@pytest.mark.parametrize('retained',[[('2020-12-31','2021-01-02')],
    [('2021-01-01','2021-01-03'),('2021-01-02','2021-01-04')],
    [('2021-01-02','2021-01-02')],[('2021-01-04','2021-01-02')]])
def test_invalid_reuse_calendar_refused(retained):
    with pytest.raises(ValueError):p.missing_windows('2021-01-01','2021-01-05',retained)


def test_first_origin_excludes_issue_day_and_uses_closing_midnight():
    chunks,c=p.missing_windows('1993-01-01','2021-01-23',[])
    assert c['calendar_days']==10249 and len(chunks)==337
    assert chunks[-1]['end_exclusive']=='2021-01-23' and chunks[-1]['days']==22
    assert '2021-01-23' not in p.dates(chunks[-1]['start_day'],chunks[-1]['end_exclusive'])


def record():
    t=p.gauge.task(dict(month='202101',start_day='2021-01-24',end_exclusive='2021-02-01'))
    return dict(task=t,status='VERIFICATION_NATIVE_DIAGNOSTIC_CAPTURED',source_adopted=False,
        fitting_authorized=False,training_use_permitted=False,verification_only=True,
        accounting=dict(within_limits=True,unsettled_or_ambiguous=False,
            costs=dict(attempts=1,body=1000,header=100,uncertain_body=0,uncertain_header=0)),
        archive=dict(gzip=dict(path='/fixture.gz',bytes=100,sha256='a'*64),uncompressed_bytes=1000),
        summary=dict(numerically_complete_days=7))


class Evidence:
    def __init__(self,value):self.value=value;self.reads=[]
    def checked(self,ref):return deepcopy(self.value)
    def raw(self,path,ref):self.reads.append(ref)


def test_retained_query_coverage_preserves_missing_and_permission():
    e=Evidence(record());v=p.gauge_record(e,{'path':'/receipt.json'})
    assert v['query_days']==8 and v['numerical_days']==7
    assert not v['training_reuse_authorized'] and not v['native_reparsed_here'] and len(e.reads)==1


def test_old_diagnostic_name_and_spent_limit_remain_literal():
    v=record();v['native_archive']=v.pop('archive')
    v['task']['name']='old_month_name';v['task']['max_body_bytes']=8*1024**2
    e=Evidence(v);actual=p.gauge_record(e,{},diagnostic=True)
    assert actual['task']==v['task']
    assert actual['task']['max_body_bytes']!=p.gauge.task(dict(month='202101',
        start_day='2021-01-24',end_exclusive='2021-02-01'))['max_body_bytes']


@pytest.mark.parametrize('change',['host','series','interval','page','method','adopted','fitting',
    'training','verification','uncertain','attempts_bool','cost_bool','archive'])
def test_changed_retained_source_or_permission_refused(change):
    v=record()
    if change=='host':v['task']['url']=v['task']['url'].replace('api.waterdata.usgs.gov','example.org')
    elif change=='series':v['task']['url']=v['task']['url'].replace('81fdf73e98614040959b5c3b2dcc7423','other')
    elif change=='interval':v['task']['url']=v['task']['url'].replace('2021-01-24','2021-01-23')
    elif change=='page':v['task']['url']=v['task']['url'].replace('limit=10000','limit=20000')
    elif change=='method':v['task']['method']='POST'
    elif change=='adopted':v['source_adopted']=True
    elif change=='fitting':v['fitting_authorized']=True
    elif change=='training':v['training_use_permitted']=True
    elif change=='verification':v['verification_only']=False
    elif change=='uncertain':v['accounting']['costs']['uncertain_body']=1
    elif change=='attempts_bool':v['accounting']['costs']['attempts']=True
    elif change=='cost_bool':v['accounting']['costs']['uncertain_header']=False
    elif change=='archive':v['archive']['uncompressed_bytes']=99
    with pytest.raises(ValueError):p.gauge_record(Evidence(v),{})
