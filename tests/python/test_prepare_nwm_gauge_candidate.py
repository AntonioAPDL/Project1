from datetime import date
import importlib.util
from pathlib import Path

import pytest

SPEC = importlib.util.spec_from_file_location('candidate', Path(__file__).resolve().parents[2]/'scripts/prepare_nwm_gauge_candidate.py')
m = importlib.util.module_from_spec(SPEC); SPEC.loader.exec_module(m)


@pytest.mark.parametrize('version,count,last', [('v2.0',448,201),('v2.1',1344,203),('v2.2',1344,203)])
def test_forecast_utc_support(version,count,last):
    rows=list(m.forward_tasks({'2021-01-23':version}))
    assert len(rows)==len({r['key'] for r in rows})==count
    assert rows[0]['target']=='2021-01-24' and rows[0]['target_hour_utc']==0
    assert rows[0]['key'].endswith('f012.conus.nc')
    assert rows[-1]['target']=='2021-01-31'
    assert rows[-1]['key'].endswith(f'f{last:03d}.conus.nc')
    assert {r['member'] for r in rows}==set(range(1,8))
    assert all('nwm.t12z.' in r['key'] for r in rows)


def fill():
    return dict(date='2020-03-15',issue_date='2020-03-13',forecast_version='2.0',
        member_count='7.0',daily_native_hour_counts='8;8;8;8;8;8;8',source_issue_hours_utc='6',
        lead_hours_min='42.0',lead_hours_max='63.0')


def test_preserve_earlier_issue_approval():
    row=fill()
    approval={'2020-03-15':dict(issue_date='2020-03-13',cycle_hour_utc=6)}
    tasks=list(m.history_tasks([row],approval))
    assert len(tasks)==56 and tasks[0]['key'].endswith('f042.conus.nc')
    with pytest.raises(ValueError,match='Unapproved'):
        list(m.history_tasks([row],{}))


@pytest.mark.parametrize('field,value', [('lead_hours_max','64'),('daily_native_hour_counts','8;8;7;8;8;8;8'),
    ('source_issue_hours_utc','0;6'),('member_count','1')])
def test_bad_history_support_refused(field,value):
    row=fill();row[field]=value
    with pytest.raises(ValueError):
        list(m.history_tasks([row],{'2020-03-15':dict(issue_date='2020-03-13',cycle_hour_utc=6)}))


def test_v12_key_and_count():
    row=fill();row.update(date='2019-03-11',issue_date='2019-03-09',forecast_version='1.2',
        member_count='1',daily_native_hour_counts='8',source_issue_hours_utc='0',lead_hours_min='48',lead_hours_max='69')
    tasks=list(m.history_tasks([row],{'2019-03-11':dict(issue_date='2019-03-09',cycle_hour_utc=0)}))
    assert len(tasks)==8 and '/medium_range/' in tasks[0]['key']
    assert 'channel_rt.f048' in tasks[0]['key']


def test_mixed_cycles_choose_actual_latest_per_hour():
    base=dict(target='2020-03-14',member=1,target_hour_utc=0)
    first={**base,'cycle_utc':0,'key':'early','raw_cms':1.}
    latest={**base,'cycle_utc':12,'key':'late','raw_cms':2.}
    later_hour={**base,'target_hour_utc':3,'cycle_utc':6,'key':'six','raw_cms':3.}
    assert m.choose_latest([latest,first,later_hour])==[latest,later_hour]
    with pytest.raises(ValueError,match='Ambiguous'):
        m.choose_latest([latest,{**latest,'key':'other'}])


def fixture(path):
    h5py=pytest.importorskip('h5py');np=pytest.importorskip('numpy')
    with h5py.File(path,'w') as h:
        labels=h.create_dataset('feature_id',data=np.array([7,m.REACH],dtype='i4'));labels.make_scale('feature_id')
        flow=h.create_dataset('streamflow',data=np.array([123,14],dtype='i4'));flow.dims[0].attach_scale(labels)
        flow.attrs.update(units='m3 s-1',scale_factor=np.float32(.01),add_offset=0.,valid_range=[0,1000],_FillValue=-9999)
        h.attrs.update(NWM_version_number='v2.1',model_configuration='medium_range',
            model_output_type='channel_rt',ensemble_member_number='1',
            model_initialization_time='2022-06-02_12:00:00',model_output_valid_time='2022-06-03_00:00:00')
    return dict(issue='2022-06-02',cycle_utc=12,lead_hours=12,member=1)


def test_native_packing(tmp_path):
    p=tmp_path/'native.h5';selected=fixture(p)
    with p.open('rb') as f:
        result=m.inspect_point(f,selected,'v2.1',1)
    assert result['discharge_cms']==14*0.009999999776482582
    assert not result['source_adopted'] and not result['gauge_correspondence_certified']


@pytest.mark.parametrize('problem', ['index','version','time','missing','valid_range','units','dimension'])
def test_native_mismatch_refused(tmp_path,problem):
    h5py=pytest.importorskip('h5py');p=tmp_path/'native.h5';selected=fixture(p)
    index=0 if problem=='index' else 1
    with h5py.File(p,'r+') as h:
        if problem=='version':h.attrs['NWM_version_number']='v2.2'
        elif problem=='time':h.attrs['model_output_valid_time']='2022-06-03_01:00:00'
        elif problem=='missing':h['streamflow'][1]=-9999
        elif problem=='valid_range':h['streamflow'].attrs['valid_range']=[0,12]
        elif problem=='units':h['streamflow'].attrs['units']='ft3/s'
        elif problem=='dimension':h['streamflow'].dims[0].detach_scale(h['feature_id'])
    with p.open('rb') as f, pytest.raises(ValueError):
        m.inspect_point(f,selected,'v2.1',index)
