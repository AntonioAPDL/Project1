"""One explicit manual POST recovery; all wire responses are synthetic."""
import copy
from datetime import datetime, timedelta, timezone
import json

import pytest

from test_gdex_cfs_subset_capture import collector, Response, CONTROL, FAKE
import gdex_cfs_subset_capture as mod
import gdex_authenticated_metadata as access
import cfs_bounded_capture as capture


BASE = datetime(2030, 1, 1, tzinfo=timezone.utc)


def write(path, value):
    path.write_bytes(capture.canonical(value))
    return access.identity(path)


@pytest.fixture
def recovery(tmp_path, monkeypatch):
    c = collector(tmp_path)
    clock = {'now': BASE}
    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return clock['now'] if tz is not None else clock['now'].replace(tzinfo=None)
    monkeypatch.setattr(mod, 'datetime', Clock)
    monkeypatch.setattr(capture, 'now', lambda: clock['now'].isoformat())
    known = [str(100000 + i) for i in range(8)]
    for i, request_id in enumerate(known):
        payload = {'status':'ok', 'http_response':200, 'error_messages':[],
                   'data':{'request_id':request_id}}
        mod.submit_once(c, dict(CONTROL, date='previous_'+str(i)), FAKE, package='B',
                        wire=lambda *a, payload=payload, **k: Response(capture.canonical(payload)))
    failed = mod.submit_once(c, CONTROL, FAKE, package='B',
                            wire=lambda *a, **k: (_ for _ in ()).throw(OSError('unknown delivery')))
    failed_id = write(tmp_path/'failed.json', failed)
    original_id = write(tmp_path/'original.json', {'kind':'cfs_upstream_campaign_receipt',
        'phase':'probe', 'stage':'submit', 'complete':False,
        'records':[{'job':'early_soil_probe', 'request_id':None, 'receipt':failed_id}]})
    observations = []
    task = {'id':'account_status', 'url':'https://gdex.ucar.edu/api/status/ALL/',
            'category':'metadata', 'metadata_only':True, 'max_body_bytes':mod.CAP,
            'headers':{'Accept':'application/json', 'Accept-Encoding':'identity'}}
    for index, minutes in enumerate((1, 11)):
        clock['now'] = BASE + timedelta(minutes=minutes)
        payload = {'status':'ok', 'http_response':200, 'error_messages':[],
                   'data':[{'request_index':int(v)} for v in known]}
        raw = capture.canonical(payload)
        path = c.root/'responses'/('account_'+str(index)+'.response')
        path.write_bytes(raw);body = access.identity(path)
        # Two explicitly retained observations share the same transport key.
        # Their full attempt records emulate the separately tested GET collector.
        with c._state() as state:
            key = capture.transport_key(task)
            row = state['requests'].setdefault(key, {'identity':capture.transport_identity(task),
                'lifetime_attempts':0, 'prior_attempts':0, 'attempt_records':[], 'cache':None})
            row['lifetime_attempts'] += 1
            row['attempt_records'].append({'attempt':index+1, 'status':'complete', 'http_status':200,
                **body, 'started_at_utc':clock['now'].isoformat(),
                'finished_at_utc':(clock['now']+timedelta(seconds=1)).isoformat()})
        observations.append(write(tmp_path/('observation_'+str(index)+'.json'), {
            'kind':'cfs_ambiguous_submission_account_observation', 'complete':True,
            'account_record_count':8, 'ambiguous_submission':original_id, 'automatic_retries':0,
            'resubmissions':0, 'source_adopted':False, 'model_fits_started':0, 'body':body}))
    clock['now'] = BASE + timedelta(minutes=12)
    decision = {'kind':'cfs_upstream_manual_submission_recovery_decision', 'phase':'probe',
        'original':original_id, 'failed_submission':failed_id, 'recovered_job':'early_soil_probe',
        'automatic_retry':False, 'max_recovery_attempts':1,
        'authorized_by':'user_delegated_bounded_preparation_authority',
        'request_key':failed['request_key'], 'control_sha256':failed['request_body_sha256'],
        'account_status':observations, 'known_existing_request_indices':known, 'quiet_seconds':600}
    decision_id = write(tmp_path/'decision.json', decision)
    return c, clock, failed, decision, decision_id, tmp_path


def test_manual_recovery_appends_once_and_preserves_failed_cost_and_other_keys(recovery):
    c, clock, failed, decision, decision_id, root = recovery
    before = c.snapshot();key = failed['request_key'];calls = []
    result = mod.submit_once(c, CONTROL, FAKE, package='B', manual_recovery=decision_id,
        wire=lambda request, timeout: (calls.append(request) or Response()))
    after = c.snapshot();row = after['requests'][key]
    assert len(calls) == 1 and result['application_qualified']
    assert row['identity'] == before['requests'][key]['identity']
    assert row['lifetime_attempts'] == 2 and row['attempt_records'][0] == before['requests'][key]['attempt_records'][0]
    assert row['attempt_records'][1]['attempt'] == 2 and row['attempt_records'][1]['path'].endswith('.attempt0002.response')
    assert row['manual_recovery']['used'] == 1 and row['manual_recovery']['decision'] == decision_id
    assert result['manual_recovery'] == row['manual_recovery']
    assert after['attempts'] == before['attempts'] + 1
    assert after['charged_bytes'] == before['charged_bytes'] + len(Response().getvalue())
    assert before['requests'][key]['attempt_records'][0]['charged_bytes'] == mod.CAP
    assert after['packages']['B']['logical_keys'] == before['packages']['B']['logical_keys']
    assert all(value == after['requests'][other] for other,value in before['requests'].items() if other != key)
    assert after['packages']['A'] == before['packages']['A'] and after['packages']['C'] == before['packages']['C']
    assert after['hosts']['tds.gdex.ucar.edu'] == before['hosts']['tds.gdex.ucar.edu']
    with pytest.raises(access.SafeMetadataError, match='already_used_or_successful'):
        mod.submit_once(c, CONTROL, FAKE, package='B', manual_recovery=decision_id,
                        wire=lambda *a, **k: pytest.fail('Third POST'))
    reused = mod.submit_once(c, CONTROL, FAKE, package='B', wire=lambda *a, **k: pytest.fail('Cache POST'))
    assert reused['new_requests'] == 0 and reused['request_key'] == key
    assert all(FAKE.encode() not in path.read_bytes() for path in c.root.rglob('*') if path.is_file())


@pytest.mark.parametrize('fault', ['default', 'changed_control', 'decision_hash', 'wrong_key',
    'wrong_control_hash', 'stale', 'too_early', 'new_job', 'duplicate_observation',
    'fabricated_known', 'changed_failed_receipt', 'transport_identity', 'budget', 'package', 'second_uncertain'])
def test_unqualified_recovery_never_opens_wire_or_resets_state(recovery, fault):
    c, clock, failed, decision, decision_id, root = recovery
    control, package, supplied = CONTROL, 'B', decision_id
    if fault == 'default': supplied = None
    elif fault == 'changed_control': control = dict(CONTROL, date='changed')
    elif fault == 'decision_hash': (root/'decision.json').write_text('{}')
    elif fault == 'wrong_key': decision['request_key'] = 'a'*64
    elif fault == 'wrong_control_hash': decision['control_sha256'] = 'b'*64
    elif fault == 'stale': clock['now'] += timedelta(minutes=10)
    elif fault == 'too_early': clock['now'] = BASE+timedelta(minutes=9)
    elif fault == 'new_job':
        p = decision['account_status'][1]['path'];report = access.read_json(p)
        body = access.read_json(report['body']['path']);body['data'][-1]['request_index']=999999
        report['body'] = write(root/'different_account.response', body)
        decision['account_status'][1] = write(root/'different_observation.json', report)
    elif fault == 'duplicate_observation': decision['account_status'][1] = decision['account_status'][0]
    elif fault == 'fabricated_known': decision['known_existing_request_indices'][-1] = '999999'
    elif fault == 'changed_failed_receipt':
        value = access.read_json(decision['failed_submission']['path']);value['request_body_sha256']='c'*64
        decision['failed_submission']=write(root/'different_failed.json',value)
    elif fault == 'transport_identity':
        with c._state() as state:
            state['requests'][failed['request_key']]['identity']['url'] += 'changed'
    elif fault == 'budget':
        with c._state() as state:
            state['packages']['B']['charged_bytes'] = c.policy['B']['bytes']-mod.CAP+1
    elif fault == 'package': package = 'C'
    elif fault == 'second_uncertain':
        first = mod.submit_once(c,CONTROL,FAKE,package='B',manual_recovery=decision_id,
            wire=lambda *a,**k:(_ for _ in ()).throw(OSError('unknown again')))
        assert first['charged_bytes'] == mod.CAP
    if fault not in ('decision_hash', 'default', 'stale', 'too_early', 'changed_control', 'transport_identity', 'budget', 'package', 'second_uncertain'):
        supplied = write(root/'amended_decision.json', decision)
    before = c.snapshot()
    with pytest.raises(access.SafeMetadataError):
        mod.submit_once(c, control, FAKE, package=package, manual_recovery=supplied,
                        wire=lambda *a, **k: pytest.fail('Unqualified manual POST'))
    assert c.snapshot() == before


@pytest.mark.parametrize('payload', [
    {'status':'ok','http_response':200,'error_messages':[],'data':[]},
    {'status':'ok','http_response':200,'error_messages':[],'data':[{'request_index':1}]*8},
    {'status':'error','http_response':429,'error_messages':[],'data':[{'request_index':i+1} for i in range(8)]},
    {'status':'ok','http_response':200,'error_messages':[],'data':[{'request_index':True}]*8},
])
def test_account_parser_refuses_ambiguous_schema(payload):
    with pytest.raises(access.SafeMetadataError):mod.account_status_indices(payload)
