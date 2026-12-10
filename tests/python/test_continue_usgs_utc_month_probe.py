"""Continuation preserves original exposure and cannot repeat a failed request."""
import copy
from datetime import datetime,timedelta,timezone
import http.client
import io
import json
from pathlib import Path
import socket
import sys

import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
import continue_usgs_utc_month_probe as m


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(socket,'socket',lambda *a,**k:pytest.fail('Test attempted network'))


def test_actual_503_ancestry_leaves_only_unattempted_month_and_original_caps():
    p=m.plan()
    assert p['task']['start_day']=='2021-01-01' and p['task']['end_exclusive']=='2021-02-01'
    assert p['prior_costs']==dict(attempts=1,body=1048576,header=416,uncertain_body=1048576,uncertain_header=0)
    assert p['maximum_new_attempts']==1 and p['cumulative_limits']==m.base.LIMITS
    assert p['task']['url'] not in p['prior_attempt_urls']
    assert p['failed_first_url_remains_held'] and not p['source_adopted'] and not p['fitting_authorized']


def ancestor_events():
    return [json.loads(line) for line in (m.PREVIOUS/'gauge_probe.r01/requests.jsonl').read_bytes().splitlines()]


def test_ancestor_charge_reconstruction_is_exact_and_includes_uncertainty():
    c,urls=m.spend(ancestor_events())
    assert c==m.plan()['prior_costs'] and urls==m.plan()['prior_attempt_urls']


@pytest.mark.parametrize('mutation',['unsettled','duplicate','negative','wrong_settlement','unowned','unknown'])
def test_ambiguous_ancestor_exposure_is_refused(mutation):
    rows=ancestor_events()
    if mutation=='unsettled':rows.pop()
    elif mutation=='duplicate':rows=rows+rows
    elif mutation=='negative':next(x for x in rows if x['event']=='wire_charge')['observed_bytes']=-1
    elif mutation=='wrong_settlement':rows[-1]['cumulative_body_wire_bytes']-=1
    elif mutation=='unowned':rows=[dict(event='wire_charge',part='body',observed_bytes=1,uncertain_bytes=0)]+rows
    else:rows.insert(1,dict(event='ignored_cost'))
    with pytest.raises(ValueError):m.spend(rows)


def setup_run(tmp_path,monkeypatch):
    p=m.plan();previous=tmp_path/'old';stage=tmp_path/'new';previous.mkdir();stage.mkdir()
    monkeypatch.setattr(m,'PREVIOUS',previous);monkeypatch.setattr(m,'STAGE',stage)
    monkeypatch.setattr(m,'plan',lambda:copy.deepcopy(p))
    path=stage/'plan.json';m.base.save(path,p)
    output=stage/'probe'
    a=dict(kind=m.KIND,root_review_approved=True,plan=m.base.identity(path),source_bindings=m.sources(),
        output=str(output),maximum_new_attempts=1,cumulative_limits=m.base.LIMITS,
        expires_utc=(datetime.now(timezone.utc)+timedelta(minutes=2)).isoformat())
    return p,path,a,output


@pytest.mark.parametrize('change',['unapproved','extra_attempt','expired','widened_cap','changed_source'])
def test_authority_mutations_refused_before_request(tmp_path,monkeypatch,change):
    _,path,a,output=setup_run(tmp_path,monkeypatch)
    if change=='unapproved':a['root_review_approved']=False
    elif change=='extra_attempt':a['maximum_new_attempts']=2
    elif change=='expired':a['expires_utc']='2000-01-01T00:00:00+00:00'
    elif change=='changed_source':a['source_bindings']=[]
    else:a['cumulative_limits']=dict(m.base.LIMITS,attempts=3)
    auth=path.parent/'auth.json';m.base.save(auth,a)
    with pytest.raises(ValueError):m.execute(path,auth,output,lambda **k:None,
        lambda *a:pytest.fail('Unauthorized request'))
    assert not output.exists()


class FakeSocket:
    def __init__(self,wire):self.wire=wire
    def makefile(self,*a,**k):return io.BytesIO(self.wire)


class FailedResponse:
    def __init__(self,*a,**k):pass
    def request(self,*a,**k):pass
    def getresponse(self):
        r=self.response_class(FakeSocket(b'HTTP/1.1 503 Busy\r\nContent-Length: 12\r\n\r\nnot_read____'))
        r.begin();return r
    def close(self):pass


def test_failed_continuation_consumes_remaining_allowance_and_cannot_restart(tmp_path,monkeypatch):
    p,path,a,output=setup_run(tmp_path,monkeypatch)
    auth=path.parent/'auth.json';m.base.save(auth,a)
    transport=lambda task,budget:m.base.request_once(task,budget,FailedResponse)
    receipt=m.execute(path,auth,output,lambda **k:None,transport)
    assert receipt['new_request_attempts']==1 and receipt['request_attempts']==2
    assert receipt['response_body_wire_bytes']==receipt['uncertain_body_bytes']==2*1024**2
    assert receipt['status']==receipt['continuation_task_status']=='HOLD'
    assert receipt['windows'][0]['url']==p['prior_attempt_urls'][0]
    assert not list(output.glob('*.response.json')) and receipt['original_first_month_still_held']
    # A fresh output alias cannot evade the permanent original-campaign marker.
    alias=path.parent/'alias';a['output']=str(alias);second=path.parent/'second_auth.json';m.base.save(second,a)
    with pytest.raises(FileExistsError):m.execute(path,second,alias,lambda **k:None,
        lambda *a:pytest.fail('Restart attempted HTTP'))
    assert not alias.exists()


def test_shared_resource_refusal_precedes_single_use_and_network(tmp_path,monkeypatch):
    _,path,a,output=setup_run(tmp_path,monkeypatch)
    auth=path.parent/'auth.json';m.base.save(auth,a)
    def refuse(**k):raise ValueError('Shared reserve reached')
    with pytest.raises(ValueError,match='Shared reserve'):m.execute(path,auth,output,refuse,
        lambda *a:pytest.fail('Resource refusal attempted HTTP'))
    assert not output.exists() and not (m.PREVIOUS/'usgs_month_continuation_used.json').exists()


def test_captured_month_replays_original_quadrature_without_qualifying_parent_or_source(tmp_path,monkeypatch):
    p,path,a,output=setup_run(tmp_path,monkeypatch)
    auth=path.parent/'auth.json';m.base.save(auth,a)
    start=m.base.gauge.midnight('2021-01-01')
    raw=json.dumps(dict(value=dict(timeSeries=[dict(
        sourceInfo=dict(siteCode=[dict(value='11160500')]),
        variable=dict(variableCode=[dict(value='00060')],unit=dict(unitCode='ft3/s')),
        values=[dict(qualifier=[dict(qualifierCode='A',qualifierDescription=m.base.quality.APPROVED_DESCRIPTION)],
            value=[dict(dateTime=(start+timedelta(hours=h)).isoformat(),value='35',qualifiers=['A'])
                   for h in range(31*24+1)])])]))).encode()
    class Success(FailedResponse):
        def getresponse(self):
            wire=b'HTTP/1.1 200 OK\r\nContent-Length: '+str(len(raw)).encode()+b'\r\n\r\n'+raw
            r=self.response_class(FakeSocket(wire));r.begin();return r
    receipt=m.execute(path,auth,output,lambda **k:None,
        lambda task,budget:m.base.request_once(task,budget,Success))
    assert receipt['status']=='HOLD' and receipt['continuation_task_status']=='native_window_captured'
    assert receipt['request_attempts']==2 and receipt['response_body_wire_bytes']==1024**2+len(raw)
    assert receipt['uncertain_body_bytes']==1024**2
    assert not receipt['source_adopted'] and not receipt['full_1993_history_qualified']
    window=receipt['windows'][1]
    assert window['baseline_complete_days']==window['approved_only_candidate_complete_days']==31
    days,_=m.base.evaluate_windows([window])
    assert len(days)==31 and all(row['baseline_complete'] for row in days.values())
    assert all(abs(row['mean_discharge_cms']-35*m.base.gauge.CFS_TO_CMS)<1e-12 for row in days.values())
    prior=[json.loads(line) for line in Path(p['parent_ledger']['path']).read_bytes().splitlines()]
    new=[json.loads(line) for line in (output/'requests.jsonl').read_bytes().splitlines()]
    costs,urls=m.spend(prior+new)
    assert costs['body']==receipt['response_body_wire_bytes'] and len(urls)==2
