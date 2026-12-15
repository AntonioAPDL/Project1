"""Exception scope and revision-interval interpretation before source loading."""
from copy import deepcopy
import json
import io
from pathlib import Path
import sys

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
import close_completed_source_decisions as close


def records():
    root=close.RECOVERY
    return tuple(json.loads((root/name).read_text()) for name in
        ['candidate_overlay.r02.json','independent_readback.r02.json','overlay_consumer_checks.r02.json'])


def test_exact_one_day_recipe_choice_preserves_scientific_source_requirement():
    result=close.validate_exception(*records())
    assert result['decision']=='ACCEPTED_FOR_CANDIDATE_RECIPE'
    assert result['selected_issue']=='2021-02-03' and result['forecast_cases_changed']==0
    assert not result['source_adopted'] and not result['fitting_authorized']
    assert not result['scores_or_observations_used_to_select']


@pytest.mark.parametrize('change',['target','issue','role','leads','forecast','origins','scope','adopt','publication','fit','proof'])
def test_scientific_or_input_scope_expansion_is_refused(change):
    overlay,independent,consumer=deepcopy(records())
    if change=='target':overlay['changed_history_targets'].append('2021-03-06')
    if change=='issue':overlay['replacement_record']['core']['weather_issue_date']='2021-02-02'
    if change=='role':overlay['replacement_record']['lineage'][0]['role']='forecast'
    if change=='leads':overlay['replacement_record']['core']['day_start_lead_hours']=48
    if change=='forecast':overlay['forecast_cases_unchanged']=1427
    if change=='origins':consumer['origins']=50
    if change=='scope':overlay['source_field_count']+=1
    if change=='adopt':overlay['source_adopted']=True
    if change=='publication':overlay['historical_publication_proven']=True
    if change=='fit':overlay['fitting_authorized']=True
    if change=='proof':independent['recovered_original_message_hashes']=15
    with pytest.raises(ValueError):close.validate_exception(overlay,independent,consumer)


def revision_doc(series='81fdf73e98614040959b5c3b2dcc7423'):
    return dict(type='FeatureCollection',links=[],features=[dict(type='Feature',properties=dict(
        monitoring_location_id='USGS-11160500',time_series_id=series,begin='2021-12-13T00:00:00Z',
        end='2021-12-14T00:00:00Z',revision_note='Fictional unit-test explanation only'))])


def test_revision_interval_is_not_its_publication_time():
    result=close.inspect_revisions(revision_doc())
    assert result['matching_series_records']==1 and not result['rows'][0]['publication_time_established']
    assert not result['revision_intervals_are_publication_dates']
    assert not result['historical_training_vintage_established']


def test_other_series_at_same_gauge_does_not_prove_discharge_revision():
    result=close.inspect_revisions(revision_doc('different-series'))
    assert result['site_records']==1 and result['matching_series_records']==0


def test_empty_revision_page_does_not_certify_no_revisions():
    d=revision_doc();d['features']=[];result=close.inspect_revisions(d)
    assert result['site_records']==0 and not result['absence_certifies_no_revisions']
    assert not result['pre_2017_explanation_completeness_established']


@pytest.mark.parametrize('change',['other_gauge','pagination','missing_note','wrong_format'])
def test_incomplete_or_unrelated_revision_responses_are_refused(change):
    d=revision_doc()
    if change=='other_gauge':d['features'][0]['properties']['monitoring_location_id']='USGS-11161000'
    if change=='pagination':d['links']=[dict(rel='next',href='https://api.waterdata.usgs.gov/next')]
    if change=='missing_note':del d['features'][0]['properties']['revision_note']
    if change=='wrong_format':d['type']='metadata'
    with pytest.raises((ValueError,KeyError)):close.inspect_revisions(d)


@pytest.mark.parametrize('mode,requests', [('success',2),('redirect',1),('quota',1),('oversize',1),('wrong_metadata',1)])
def test_finite_metadata_capture_has_no_redirect_retry_or_oversized_success(tmp_path,monkeypatch,mode,requests):
    calls=[]
    metadata=json.dumps(dict(id='time-series-revisions')).encode()
    if mode=='oversize':metadata=b'x'*(close.MIB+1)
    if mode=='wrong_metadata':metadata=b'{"id":"other-collection"}'
    class Response:
        def __init__(self,status,raw):self.status=status;self.raw=io.BytesIO(raw)
        def getheaders(self):return [('content-type','application/json')]
        def read(self,n):return self.raw.read(n)
    class Connection:
        sock=None
        def __init__(self,host,timeout):assert host=='api.waterdata.usgs.gov' and 0<timeout<=30
        def request(self,method,path,headers):
            assert method=='GET' and 'Authorization' not in headers
            calls.append(path)
        def getresponse(self):
            return Response(302 if mode=='redirect' else 429 if mode=='quota' else 200,
                metadata if len(calls)==1 else json.dumps(dict(type='FeatureCollection',features=[],links=[])).encode())
        def close(self):pass
    monkeypatch.setattr(close.http.client,'HTTPSConnection',Connection)
    monkeypatch.setattr(close,'ROOT',tmp_path/'capture')
    monkeypatch.setattr(close.shutil,'disk_usage',lambda _:type('Free',(),dict(free=10**12))())
    reference=close.capture();result=json.loads(Path(reference['path']).read_text())
    assert len(calls)==result['requests']==requests and result['no_automatic_retry']
    assert result['observed_body_bytes']<=2*close.MIB and not result['fitting_authorized']
    if mode=='oversize':
        first=json.loads(Path(result['receipt_refs'][0]['path']).read_text())
        assert first['observed_body_bytes']==close.MIB and not first['complete']
    with pytest.raises(ValueError):close.capture()
