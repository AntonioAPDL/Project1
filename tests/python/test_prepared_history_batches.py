from datetime import timedelta
import json
from pathlib import Path
import socket
import sys
import time
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
sys.path.insert(0,str(Path(__file__).resolve().parent))
import prepared_history_batches as p
import prepare_verification_gauge as gauge
from test_nldas_monthly_session import Fixture
from test_prepare_verification_gauge import FakeConnection


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(socket,'socket',lambda *a,**k:pytest.fail('Real sockets forbidden'))


@pytest.fixture
def prep():
    return json.loads((Path(__file__).resolve().parents[2]/'docs/model_audit/remaining_history_preparation_20261213.json').read_text())


def options(f):
    return dict(publisher=f.publish,credential_loader=f.credentials,connection_factory=f.factory,
        fixed_control_bytes=0,review_deadline=600.,closeout_deadline=630.)


def test_exact_full_schedule_reuses_boundaries_without_phantom_requests(prep):
    schedules=p.schedules(prep);n=schedules['nldas'];g=schedules['gauge']
    assert len(n)==166 and len(g)==168
    assert sum(x['request_count'] for x in n)==993 and sum(x['request_count'] for x in g)==335
    assert [i for x in n for i in x['selection']]==list(range(1,332))
    assert [i for x in g for i in x['selection']]==list(range(335))
    assert not any(i in (0,332) for x in n for i in x['selection'])
    assert g[-1]['request_count']==1 and not g[0]['automatic_pagination']


@pytest.mark.parametrize('component,selection',[('nldas',[0]),('nldas',[332]),('nldas',[1,1]),
    ('nldas',[True]),('nldas',[1,2,3]),('gauge',[335]),('gauge',[-1]),('other',[0])])
def test_unassigned_or_cached_units_refused(prep,component,selection):
    with pytest.raises(ValueError):p.batch_plan(prep,component,selection)


def test_actual_session_on_residual_months_replays_and_second_call_is_refused(prep,tmp_path):
    f=Fixture(tmp_path/'session',(1,2));plan=p.batch_plan(prep,'nldas',[1,2])
    kwargs=dict(qualification_gate=lambda *a:True,resource_guard=lambda *a:True,
        owned_gate=lambda *a:True,session_options=options(f),clock=lambda:f.now)
    result=p.run_nldas(prep,plan,tmp_path,**kwargs)
    assert result['status']=='TECHNICAL_BATCH_COMPLETE' and result['independent_replay']['attempts']==6
    assert f.credentials_calls==2 and len(f.calls)==6
    assert result['preserved_prior_spending']==prep['nldas']['historical_spending']
    assert result['retained_boundary_fields_reused_by_reference']==4
    with pytest.raises(FileExistsError):p.run_nldas(prep,plan,tmp_path,**kwargs)
    assert len(f.calls)==6


@pytest.mark.parametrize('which',['source','owned','resource','expired'])
def test_refusal_before_credentials_claim_or_http(prep,tmp_path,which):
    f=Fixture(tmp_path/'session',(1,));plan=p.batch_plan(prep,'nldas',[1])
    with pytest.raises(ValueError):p.run_nldas(prep,plan,tmp_path,
        qualification_gate=lambda *a:which!='source',owned_gate=lambda *a:which!='owned',
        resource_guard=lambda *a:which!='resource',session_options=options(f),
        clock=lambda:601. if which=='expired' else f.now)
    assert not list(tmp_path.iterdir()) and not f.credentials_calls and not f.calls


def test_http_failure_preserves_spent_request_and_stops_later_units(prep,tmp_path):
    f=Fixture(tmp_path/'session',(1,2));f.status=503;plan=p.batch_plan(prep,'nldas',[1,2])
    result=p.run_nldas(prep,plan,tmp_path,qualification_gate=lambda *a:True,
        owned_gate=lambda *a:True,resource_guard=lambda *a:True,session_options=options(f),clock=lambda:f.now)
    assert result['status']=='HOLD' and len(f.calls)==1
    assert result['session']['campaign_receipt']['state']['attempts']==1


def payload(task):
    start,end=[gauge.pilot.modern.gauge.midnight(task[k]) for k in ('start_day','end_exclusive')]
    features=[]
    for k in range(int((end-start).total_seconds()/3600)+1):
        features.append(dict(type='Feature',id=str(k),geometry=None,properties=dict(
            time_series_id='81fdf73e98614040959b5c3b2dcc7423',monitoring_location_id='USGS-11160500',
            parameter_code='00060',statistic_id='00011',time=(start+timedelta(hours=k)).isoformat(),
            value='10',unit_of_measure='ft^3/s',approval_status='Approved',qualifier=None,
            last_modified='2026-12-13T00:00:00Z',method_category=None)))
    return dict(type='FeatureCollection',features=features,numberReturned=len(features),links=[])


def gauge_options(*,paginated=False,failure=False):
    def transport(task,budget):
        v=payload(task)
        if paginated:v['links']=[dict(rel='next',href='https://example.org/forbidden')]
        raw=json.dumps(v).encode()
        FakeConnection.wire=(b'HTTP/1.1 503 Busy\r\nContent-Length: 0\r\n\r\n' if failure else
            b'HTTP/1.1 200 OK\r\nContent-Length: '+str(len(raw)).encode()+b'\r\n\r\n'+raw)
        return gauge.request_once(task,budget,FakeConnection)
    return dict(qualification_gate=lambda *a:True,owned_gate=lambda *a:True,
        resource_guard=lambda *a:True,analysis_context=gauge.make_plan(),transport=transport,
        deadline=time.monotonic()+60,closeout_deadline=time.monotonic()+90)


def test_gauge_actual_wire_reader_and_utc_operator_on_exact_windows(prep,tmp_path):
    plan=p.batch_plan(prep,'gauge',[0,1]);result=p.run_gauge(prep,plan,tmp_path,**gauge_options())
    assert result['complete'] and len(result['results'])==2
    assert sum(x['accounting']['costs']['attempts'] for x in result['results'])==2
    assert all(x['summary']['numerically_complete_days']>0 for x in result['results'])
    assert not result['training_use_permitted']
    with pytest.raises(FileExistsError):p.run_gauge(prep,plan,tmp_path,**gauge_options())


@pytest.mark.parametrize('cause',['pagination','http'])
def test_gauge_holds_without_next_window_or_retry(prep,tmp_path,cause):
    plan=p.batch_plan(prep,'gauge',[0,1]);result=p.run_gauge(prep,plan,tmp_path,
        **gauge_options(paginated=cause=='pagination',failure=cause=='http'))
    assert not result['complete'] and len(result['results'])==1
    assert result['results'][0]['accounting']['costs']['attempts']==1
    assert not (tmp_path/'window=0001').exists()
    if cause=='pagination':assert 'archive' in result['results'][0]


def test_changed_prepared_request_is_refused(prep):
    prep['gauge']['requests'][0]['url']+='&changed=true'
    with pytest.raises(ValueError):p.batch_plan(prep,'gauge',[0])


def test_source_loss_after_capture_preserves_closeout_and_prevents_second_request(prep,tmp_path):
    opts=gauge_options();normal=opts['transport'];eligible=[True]
    def transport(task,budget):
        value=normal(task,budget);eligible[0]=False;return value
    opts['transport']=transport;opts['qualification_gate']=lambda *a:eligible[0]
    result=p.run_gauge(prep,p.batch_plan(prep,'gauge',[0,1]),tmp_path,**opts)
    assert not result['complete'] and len(result['results'])==2
    assert result['results'][0]['status']=='GAUGE_HISTORY_CANDIDATE_CAPTURED'
    assert result['results'][0]['accounting']['costs']['attempts']==1
    assert result['results'][1]['request_not_started']
    assert (tmp_path/'window=0000/receipt.json').exists() and not (tmp_path/'window=0001').exists()


def test_request_expiry_still_allows_cost_closeout(prep,tmp_path):
    opts=gauge_options();normal=opts['transport'];current=[0.]
    def transport(task,budget):
        value=normal(task,budget);current[0]=61.;return value
    opts.update(transport=transport,deadline=60.,closeout_deadline=90.,clock=lambda:current[0])
    # The unchanged HTTP transport uses a real monotonic deadline, so its
    # injected wrapper translates that one call without renewing the batch.
    def actual(task,budget):
        budget['deadline']=time.monotonic()+30
        return transport(task,budget)
    opts['transport']=actual
    result=p.run_gauge(prep,p.batch_plan(prep,'gauge',[0,1]),tmp_path,**opts)
    assert not result['complete'] and result['results'][0]['accounting']['costs']['attempts']==1
    assert result['results'][1]['request_not_started']
