from copy import deepcopy
from datetime import date,timedelta
from pathlib import Path
import sys
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
import shared_gefs_weather as w


def field_refs(issue,target):
    return [dict(field_id=w.digest([issue,target,k]),bytes=100,sha256=w.digest(['payload',issue,target,k])) for k in range(16)]


def point(target,issue,role,origin=None):
    x=w.row(issue,target,1.,.2,.01,.001,field_refs(issue,target))
    x['lineage']=[dict(role=role,origin=origin,asset={'path':'/fixture'},row=0)];return x


def example():
    origins=['2020-09-28','2020-09-30']
    h=[point(d,(date.fromisoformat(d)-timedelta(days=2)).isoformat(),'history') for d in w.days('2020-09-26','2020-10-01')]
    f=[point((date.fromisoformat(o)+timedelta(days=k)).isoformat(),
             (date.fromisoformat(o)-timedelta(days=1)).isoformat(),'forecast',o) for o in origins for k in range(1,29)]
    rows,views,overlap=w.assemble(h,f,origins)
    return dict(kind='shared_gefs_weather_catalog_v1',records=rows,views=views,**w.FLAGS),overlap,h,f,origins


def test_two_origins_share_exact_overlap_and_keep_other_issues_distinct():
    c,overlap,_,_,_=example()
    assert overlap==1 and len(c['records'])==60
    first=w.origin_view(c,'2020-09-28');last=w.origin_view(c,'2020-09-30')
    assert len(first['history'])==3 and len(last['history'])==5
    assert len(first['future'])==len(last['future'])==28
    assert first['future'][0]==last['history'][3]
    assert first['future'][2]['record_id']!=last['future'][0]['record_id']


@pytest.mark.parametrize('change',['missing_history','duplicate_history','missing_forecast','duplicate_forecast',
    'overlap_value','overlap_native'])
def test_calendar_and_overlap_tampering_refused(change):
    _,_,h,f,origins=example()
    if change=='missing_history':h.pop(1)
    elif change=='duplicate_history':h.append(deepcopy(h[0]))
    elif change=='missing_forecast':f.pop()
    elif change=='duplicate_forecast':f.append(deepcopy(f[0]))
    elif change=='overlap_value':f[0]['core']['ppt_mm']+=1
    elif change=='overlap_native':f[0]['source_fields'][0]['sha256']='0'*64
    with pytest.raises(ValueError):w.assemble(h,f,origins)


@pytest.mark.parametrize('change',['promote','future_shift','history_shift','wrong_issue','index_bool','duplicate_index','unknown_origin'])
def test_origin_view_cannot_shift_or_promote(change):
    c,_,_,_,_=example();o='2020-09-28';v=c['views'][o]
    if change=='promote':c['source_adopted']=True
    elif change=='future_shift':v['forecast_rows']=v['forecast_rows'][1:]
    elif change=='history_shift':v['history_rows']=v['history_rows']+[v['forecast_rows'][0]]
    elif change=='wrong_issue':c['records'][v['forecast_rows'][0]]['core']['weather_issue_date']='2020-09-26'
    elif change=='index_bool':v['forecast_rows'][0]=True
    elif change=='duplicate_index':v['forecast_rows'][1]=v['forecast_rows'][0]
    elif change=='unknown_origin':o='2020-10-01'
    with pytest.raises(ValueError):w.origin_view(c,o)


@pytest.mark.parametrize('value',[-1.,float('nan'),float('inf'),True])
def test_invalid_numeric_weather_refused(value):
    with pytest.raises(ValueError):w.row('2020-09-24','2020-09-26',value,.2,.01,.001,field_refs('a','b'))


def test_read_only_view_does_not_mutate_catalog():
    c,_,_,_,_=example();v=w.origin_view(c,'2020-09-28');v['future'][0]['ppt_mm']=999
    assert w.origin_view(c,'2020-09-28')['future'][0]['ppt_mm']==1.


def test_changed_bound_reference_refused(tmp_path):
    p=tmp_path/'data.json';p.write_text('{}');e=w.Evidence();_,ref=e.raw(p)
    p.write_text('{"changed":true}')
    with pytest.raises(ValueError):e.checked(ref)


@pytest.mark.parametrize('raw',[b'{"a":1,"a":2}',b'{"a":NaN}',b'{"a":1e999}'])
def test_strict_json_rejects_ambiguous_or_nonfinite_metadata(raw):
    with pytest.raises(ValueError):w.strict(raw)


def test_selected_transform_tampering_is_refused():
    c,_,_,_,_=example();i=c['views']['2020-09-28']['forecast_rows'][0]
    c['records'][i]['core']['log1p_ppt_mm']=999
    with pytest.raises(ValueError):w.origin_view(c,'2020-09-28')
