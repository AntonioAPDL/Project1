"""Real durable budget, fake wire sessions, fake clocks and no network."""
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import socket
import sys
from urllib.request import Request

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
import gefs_mean_deferred_transport as m
from test_gefs_mean_control_transport import environment,Response,INDEX,get_index,get_native,original,core

NOW = datetime(2026,12,10,0,30,tzinfo=timezone.utc)


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(socket,'socket',lambda *a,**k:pytest.fail('Offline deferral test attempted network'))


def captured_evidence(header=None):
    return dict(status=503,body_read=False,accounting_settled=True,
                retry_after_capture='new_response_observed',retry_after=header,response_date=None)


def opened(env,clock,sleeps,**kwargs):
    return m.transport(original,core,[env['task']],env['objects'],
                       now=lambda:clock[0],sleep=sleeps.append,**kwargs)


def queue_index(env):
    env['queue'].append(Response(env['task']['url']+'.idx',INDEX))


def events(env):
    return [json.loads(line) for line in env['budget'].ledger.read_text().splitlines()]


def test_first_503_defers_without_inline_retry_and_cooldown_survives_restore(environment):
    env=environment;clock=[NOW];sleeps=[];checks=[];queue_index(env)
    failed=Response(env['task']['url'],b'xml',native=True,status=503)
    env['queue'].append(failed)
    with opened(env,clock,sleeps,cancel_before_get=lambda:checks.append('check')) as payload:
        get_index(env,payload)
        with pytest.raises(m.Deferred503) as caught:get_native(env,payload)
        error=caught.value
        assert error.url==env['task']['url'] and (error.start,error.end)==(0,9)
        assert error.key==env['budget'].key(error.url,0,9)
        assert error.exhausted is False and error.not_before_utc=='2026-12-10T00:45:00Z'
        assert error.as_dict()['evidence']['body_read'] is False
        with pytest.raises(m.Deferred503):get_native(env,payload)
    assert len(env['calls'])==2 and len(checks)==2 and sleeps==[]
    assert failed.raw.reads==0 and failed.closed
    assert env['budget'].bytes==len(INDEX) and not env['budget'].pending and not env['budget'].reservations
    recorded=[row for row in events(env) if row['event']==m.EVENT]
    assert len(recorded)==1 and recorded[0]['lifetime_exact_attempts']==1
    assert not any(row['event']=='http503_retry_decision' for row in events(env))
    env['budget']=original.Budget(env['root'],env['limits'],original.Storage(env['root'],env['limits']),'native')
    with opened(env,clock,sleeps) as payload:
        clock[0]=NOW+timedelta(seconds=899)
        with pytest.raises(m.Deferred503):get_native(env,payload)
        assert env['budget'].new_requests==0 and len(env['calls'])==2
        clock[0]=NOW+timedelta(seconds=900)
        env['queue'].append(Response(env['task']['url'],b'S'*10,native=True))
        assert get_native(env,payload)[0]==b'S'*10
        assert get_native(env,payload)[0]==b'S'*10
    assert len(env['calls'])==3 and env['budget'].attempts[env['budget'].key(env['task']['url'],0,9)]==2


def test_second_503_is_exhausted_key_hold_never_a_third_get(environment):
    env=environment;clock=[NOW];sleeps=[];queue_index(env)
    env['queue'].append(Response(env['task']['url'],b'xml',native=True,status=503))
    with opened(env,clock,sleeps) as payload:
        get_index(env,payload)
        with pytest.raises(m.Deferred503):get_native(env,payload)
        clock[0]+=timedelta(minutes=15)
        env['queue'].append(Response(env['task']['url'],b'xml',native=True,status=503))
        with pytest.raises(m.Deferred503) as caught:get_native(env,payload)
        assert caught.value.exhausted is True and caught.value.not_before_utc is None
        assert caught.value.service_not_before_utc=='2026-12-10T01:00:00Z'
        with pytest.raises(m.Deferred503) as again:get_native(env,payload)
        assert again.value.exhausted is True
    assert len(env['calls'])==3 and sleeps==[]
    assert not env['budget'].pending and not env['budget'].reservations
    assert [row['lifetime_exact_attempts'] for row in events(env) if row['event']==m.EVENT]==[1,2]


def test_communication_partial_read_then_503_uses_last_attempt_without_third(environment):
    env=environment;clock=[NOW];sleeps=[];queue_index(env)
    env['queue'].extend([Response(env['task']['url'],b'S'*10,native=True,fail_after=3),
                        Response(env['task']['url'],b'xml',native=True,status=503)])
    with opened(env,clock,sleeps) as payload:
        get_index(env,payload)
        with pytest.raises(m.Deferred503) as caught:get_native(env,payload)
        assert caught.value.exhausted is True
        with pytest.raises(m.Deferred503):get_native(env,payload)
    budget=env['budget']
    assert len(env['calls'])==3 and sleeps==[2.0]
    assert budget.observed_bytes==len(INDEX)+3 and budget.uncertain_bytes==7
    assert budget.bytes==len(INDEX)+10 and not budget.pending and not budget.reservations


def test_cancellation_before_initial_get_has_no_wire_attempt_or_reservation(environment):
    env=environment;clock=[NOW];sleeps=[]
    with opened(env,clock,sleeps,cancel_before_get=lambda:False) as payload:
        with pytest.raises(m.CancelledBeforeGET):get_index(env,payload)
    assert not env['calls'] and env['budget'].request_attempts==0 and env['budget'].bytes==0
    assert not env['budget'].pending and not env['budget'].reservations


def test_cancellation_is_rechecked_before_internal_communication_retry(environment):
    env=environment;clock=[NOW];checks=[];cancel=[False];queue_index(env)
    env['queue'].append(Response(env['task']['url'],b'S'*10,native=True,fail_after=3))
    def check():
        checks.append('check')
        if cancel[0]:raise m.CancelledBeforeGET('fixture cancellation')
    def communication_backoff(seconds):
        assert seconds==2.0
        cancel[0]=True
    with m.transport(original,core,[env['task']],env['objects'],now=lambda:clock[0],
                     sleep=communication_backoff,cancel_before_get=check) as payload:
        get_index(env,payload)
        with pytest.raises(m.CancelledBeforeGET):get_native(env,payload)
    assert len(checks)==3 and len(env['calls'])==2
    assert env['budget'].request_attempts==2 and env['budget'].uncertain_bytes==7
    assert not env['budget'].pending and not env['budget'].reservations


@pytest.mark.parametrize('header,expected',[('17','2026-12-10T00:30:17Z'),
    ('Thu, 10 Dec 2026 00:31:00 GMT','2026-12-10T00:31:00Z'),
    ('Thursday, 06-Nov-70 08:49:37 GMT','2070-11-06T08:49:37Z')])
def test_retry_after_reuses_qualified_seconds_and_date_parser(header,expected):
    result=m.cooldown_policy(captured_evidence(header),NOW,lifetime_attempts=1)
    assert result['not_before_utc']==expected and not result['exhausted']


@pytest.mark.parametrize('header',['','tomorrow','-1','Wed, 09 Dec 2026 23:00:12 GMT junk','999999999999'])
def test_invalid_or_unrepresentable_retry_after_is_fatal_and_never_early(header):
    with pytest.raises(ValueError):m.cooldown_policy(captured_evidence(header),NOW,lifetime_attempts=1)


def test_long_valid_retry_after_is_deferred_beyond_deadline_without_shortening_it():
    result=m.cooldown_policy(captured_evidence('86401'),NOW,lifetime_attempts=1,
                             deadline_utc=NOW+timedelta(hours=24))
    assert result['not_before_utc']=='2026-12-11T00:30:01Z'
    assert result['within_deadline'] is False and result['exhausted'] is False
    exact=m.cooldown_policy(captured_evidence('86400'),NOW,lifetime_attempts=1,
                             deadline_utc=NOW+timedelta(hours=24))
    assert exact['within_deadline'] is True


def test_exhausted_second_503_still_exposes_service_not_before_and_checks_deadline():
    result=m.cooldown_policy(captured_evidence('86401'),NOW,lifetime_attempts=2,
                             deadline_utc=NOW+timedelta(hours=24))
    assert result['exhausted'] is True and result['not_before_utc'] is None
    assert result['service_not_before_utc']=='2026-12-11T00:30:01Z'
    assert result['service_wait_seconds']==86401 and result['within_deadline'] is False


def test_second_503_malformed_retry_after_remains_fatal_not_an_ignored_header(environment):
    env=environment;clock=[NOW];sleeps=[];queue_index(env)
    env['queue'].append(Response(env['task']['url'],b'xml',native=True,status=503))
    with opened(env,clock,sleeps) as payload:
        get_index(env,payload)
        with pytest.raises(m.Deferred503):get_native(env,payload)
        clock[0]+=timedelta(minutes=15)
        env['queue'].append(Response(env['task']['url'],b'xml',native=True,status=503,
                                     headers={'Retry-After':'tomorrow'}))
        with pytest.raises(ValueError,match='Invalid Retry-After'):get_native(env,payload)
    assert len(env['calls'])==3 and sleeps==[]
    assert [row for row in events(env) if row['event']=='gefs_mean_deferred503_policy_fatal'][-1]['lifetime_exact_attempts']==2


def test_second_503_later_valid_header_is_preserved_for_other_origin_scheduling(environment):
    env=environment;clock=[NOW];sleeps=[];queue_index(env)
    env['queue'].append(Response(env['task']['url'],b'xml',native=True,status=503))
    with opened(env,clock,sleeps) as payload:
        get_index(env,payload)
        with pytest.raises(m.Deferred503):get_native(env,payload)
        clock[0]+=timedelta(minutes=15)
        env['queue'].append(Response(env['task']['url'],b'xml',native=True,status=503,
                                     headers={'Retry-After':'3600'}))
        with pytest.raises(m.Deferred503) as caught:get_native(env,payload)
        assert caught.value.exhausted and caught.value.not_before_utc is None
        assert caught.value.service_not_before_utc=='2026-12-10T01:45:00Z'
        assert caught.value.service_wait_seconds==3600
    assert len(env['calls'])==3 and sleeps==[]


def test_valid_direct_opener_cannot_bypass_cancellation_or_budget(environment):
    env=environment;clock=[NOW];sleeps=[]
    with opened(env,clock,sleeps) as payload:
        request=Request(env['task']['url']+'.idx',headers={'Accept-Encoding':'identity','If-Match':'"index-etag"'})
        with pytest.raises(ValueError,match='Direct opener bypass'):payload.opener(request)
    assert not env['calls'] and not env['sessions'] and env['budget'].request_attempts==0


def test_small_explicit_retry_after_defers_without_sleep_until_actual_not_before(environment):
    env=environment;clock=[NOW];sleeps=[];queue_index(env)
    env['queue'].append(Response(env['task']['url'],b'xml',native=True,status=503,headers={'Retry-After':'60'}))
    with opened(env,clock,sleeps) as payload:
        get_index(env,payload)
        with pytest.raises(m.Deferred503) as caught:get_native(env,payload)
        assert caught.value.not_before_utc=='2026-12-10T00:31:00Z'
        clock[0]+=timedelta(seconds=59)
        with pytest.raises(m.Deferred503):get_native(env,payload)
        assert len(env['calls'])==2
        clock[0]+=timedelta(seconds=1)
        env['queue'].append(Response(env['task']['url'],b'S'*10,native=True))
        assert get_native(env,payload)[0]==b'S'*10
    assert len(env['calls'])==3 and sleeps==[]


def test_invalid_header_disposition_remains_fatal_across_payload_contexts(environment):
    env=environment;clock=[NOW];sleeps=[];queue_index(env)
    env['queue'].append(Response(env['task']['url'],b'xml',native=True,status=503,
                                 headers={'Retry-After':'tomorrow'}))
    with opened(env,clock,sleeps) as payload:
        get_index(env,payload)
        with pytest.raises(ValueError,match='Invalid Retry-After'):get_native(env,payload)
    with opened(env,clock,sleeps) as payload:
        with pytest.raises(ValueError,match='remains fatal'):get_native(env,payload)
    assert len(env['calls'])==2 and sleeps==[]
    assert any(row['event']=='gefs_mean_deferred503_policy_fatal' for row in events(env))


@pytest.mark.parametrize('status',[302,403,404,429,500,502,504])
def test_other_http_statuses_remain_fatal_without_new_retry_owner(environment,status):
    env=environment;clock=[NOW];sleeps=[]
    env['queue'].append(Response(env['task']['url']+'.idx',INDEX,status=status))
    with opened(env,clock,sleeps) as payload:
        with pytest.raises(ValueError,match='HTTP status'):get_index(env,payload)
    assert len(env['calls'])==1 and sleeps==[]
    assert not any(row['event']==m.EVENT for row in events(env))
    assert (env['root']/'service_stop.json').exists()==(status==429)


def test_bad_native_header_or_cache_is_not_deferred(environment):
    env=environment;clock=[NOW];sleeps=[];queue_index(env)
    env['queue'].append(Response(env['task']['url'],b'S'*10,native=True,headers={'ETag':'"wrong"'}))
    with opened(env,clock,sleeps) as payload:
        get_index(env,payload)
        with pytest.raises(ValueError,match='ETag'):get_native(env,payload)
        ref=json.loads(core.response_receipt(env['root'],env['task']['url']+'.idx',None,None).read_text())
        Path(ref['payload']['path']).write_bytes(INDEX+b'corrupt')
        with pytest.raises(ValueError,match='identity changed'):get_native(env,payload)
    assert len(env['calls'])==2 and sleeps==[]
    assert not any(row['event']==m.EVENT for row in events(env))


def test_adapter_independently_forbids_third_get_even_if_caller_budget_limit_widened(environment):
    env=environment;clock=[NOW];sleeps=[];queue_index(env)
    with opened(env,clock,sleeps) as payload:
        get_index(env,payload)
        env['budget'].limits['maximum_attempts_per_request']=3
        env['budget'].attempts[env['budget'].key(env['task']['url'],0,9)]=2
        with pytest.raises(ValueError,match='forbids a third'):get_native(env,payload)
    assert len(env['calls'])==1 and not env['budget'].pending and not env['budget'].reservations


def test_corrupt_deferred_ledger_identity_is_rejected_before_wire(environment):
    env=environment;clock=[NOW];sleeps=[];queue_index(env)
    env['queue'].append(Response(env['task']['url'],b'xml',native=True,status=503))
    with opened(env,clock,sleeps) as payload:
        get_index(env,payload)
        with pytest.raises(m.Deferred503):get_native(env,payload)
        record=[row for row in events(env) if row['event']==m.EVENT][0]
        record['key']='wrong'
        env['budget'].event(record)
        with pytest.raises(ValueError,match='policy record changed'):get_native(env,payload)
    assert len(env['calls'])==2


def test_transport_callbacks_restore_on_caller_failure(environment):
    env=environment;clock=[NOW];sleeps=[]
    before=original.daily.fetch_exact,original.metadata.open_metadata
    with pytest.raises(RuntimeError,match='caller'):
        with opened(env,clock,sleeps):raise RuntimeError('caller')
    assert (original.daily.fetch_exact,original.metadata.open_metadata)==before
    assert not hasattr(original.daily,'_mean_http503_active')
