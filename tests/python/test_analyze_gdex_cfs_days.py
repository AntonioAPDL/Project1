"""Known-answer UTC arithmetic and bounded native records, entirely offline."""
import copy
from datetime import datetime, timedelta, timezone
import hashlib
import importlib.util
import json
from pathlib import Path
import socket
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'scripts'))
import analyze_gdex_cfs_days as m


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(socket, 'socket', lambda *a, **k: pytest.fail('Unexpected network'))
    monkeypatch.setattr(m.access, 'read_private_token', lambda *a, **k: pytest.fail('Unexpected credential read'))


def message(tag=0):
    sections = b''.join((5).to_bytes(4, 'big')+bytes([number]) for number in (1,3,4,5,6,7))
    sections = sections[:5]+(9).to_bytes(4,'big')+b'\x02'+tag.to_bytes(4,'big')+sections[5:]
    size = 16+len(sections)+4
    return b'GRIB\x00\x00\x00\x02'+size.to_bytes(8,'big')+sections+b'7777'


def write(path, value):
    path.write_bytes((json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode())
    return m.access.identity(path)


def job(tmp_path, dataset, variable):
    soil = variable == 'soil'; day = m.TARGETS[dataset]
    start = m.day_start(day); end = start+timedelta(days=1)
    control = {'dataset': 'ds093.1' if dataset == 'd093001' else 'ds094.1',
        'date': start.strftime('%Y%m%d%H%M')+'/to/'+end.strftime('%Y%m%d%H%M'),
        'param': 'SOILW' if soil else 'PRATE', 'level': 'DBLL:0.1,0' if soil else 'SFC:0',
        'product': '6-hour Forecast' if soil else '6-hour Average (initial+0 to initial+6)',
        'gridproj':'gaussLatLon','griddef':'fixture_'+dataset,
        'nlat':'37.3','slat':'36.8','wlon':'-122.4','elon':'-121.8'}
    level = {'level': 'DBLL' if soil else 'SFC', 'level_value': '0.1,0' if soil else '0'}
    row = {'param':control['param'], 'product':control['product'], 'gridproj':'gaussLatLon',
        'griddef':control['griddef'], 'native_format':'WMO_GRIB2', 'levels':[level],
        'param_description':'Volumetric soil moisture content' if soil else 'Precipitation rate'}
    body = write(tmp_path/(dataset+'_'+variable+'_metadata.json'),
                 {'status':'ok','http_response':200,'error_messages':[],'data':{'data':[row]}})
    return {'id':dataset+'_'+variable+'_day', 'dataset':dataset, 'variable':variable,
        'target_date':day, 'diagnostic_subset_submission_ready':True, 'source_adopted':False,
        'control':control, 'selected_metadata':{'body':body,'row':row,'row_json_pointer':'/data/data/0',
            'row_sha256':hashlib.sha256((json.dumps(row,sort_keys=True,separators=(',',':'))+'\n').encode()).hexdigest(),
            'selected_level':level},
        'spatial_scope':{'reference_point':list(m.native.SITE),'interpolation_requested':False,
            'ocean_or_mask_replacement_authorized':False,
            'advertised_geometry_nearest':{'latitude':37.,'longitude':-122.1875}}}


def observation(item, hour, value):
    soil = item['variable']=='soil'; start = datetime.fromisoformat(item['target_date']).replace(tzinfo=timezone.utc)
    end = start+timedelta(hours=hour); reference=end-timedelta(hours=6)
    h = {'edition':2,'centre':7,'discipline':2 if soil else 0,'parameterCategory':0 if soil else 1,
        'parameterNumber':192 if soil else 7,'typeOfFirstFixedSurface':106 if soil else 1,
        'typeOfSecondFixedSurface':106,'scaleFactorOfFirstFixedSurface':0,'scaledValueOfFirstFixedSurface':0,
        'scaleFactorOfSecondFixedSurface':1,'scaledValueOfSecondFixedSurface':1,
        'units':'~' if soil else 'kg m**-2 s**-1','md5GridSection':item['dataset']+'_'+item['variable']}
    return {'headers':h, 'point':{'latitude':37.,'longitude':237.8125,'normalized_longitude':-122.1875,
        'index':0,'masked':False,'value':value}, 'reference_point':list(m.native.SITE),
        'native_time_status':'structurally_verified','time':{'reference_utc':reference.isoformat(),
        'start_utc':(end if soil else reference).isoformat(),'end_utc':end.isoformat(),
        'valid_utc':end.isoformat(),'time_role':'forecast','operator':'instantaneous' if soil else 'mean_rate'}}


def geometry(item):
    return {'numberOfPoints':2,'gridType':'regular_gg','N':288 if item['dataset']=='d093001' else 440,
        'coordinate_extent':{'south':36.9,'north':37.1,'west':-122.2,'east':-122.0}}


def fixture(tmp_path):
    jobs=[]; records=[]; observations={}; geometries={}; tag=0
    for ds in m.TARGETS:
        for variable in ('precipitation','soil'):
            item=job(tmp_path,ds,variable);jobs.append(item); parts=[]
            for hour in (0,6,12,18,24):
                tag+=1; raw=message(tag); parts.append(raw)
                value=(.99 if hour==0 else hour/60) if variable=='soil' else (99. if hour==0 else hour/6*1e-5)
                observations[raw]=observation(item,hour,value); geometries[raw]=geometry(item)
            path=tmp_path/(item['id']+'.grb2');path.write_bytes(b''.join(parts))
            records.append({'job':item['id'],'filename':path.name,'body':m.access.identity(path)})
    return {'jobs':jobs},{'complete':True,'records':records},observations,geometries


def analyze(inputs):
    draft,receipt,observations,geometries=inputs
    return m.analyze_days(draft,receipt,observer=lambda raw,point:copy.deepcopy(observations[raw]),
                          geometry=lambda raw:copy.deepcopy(geometries[raw]))


def test_full_two_days_known_answers_preserve_excluded_midnight_records(tmp_path):
    inputs=fixture(tmp_path);result=analyze(inputs)
    assert result['all_numeric_UTC_days_qualified'] and result['numerical_UTC_day_diagnostic_count']==2
    assert result['native_records_retained']==20
    assert all(report['selected_count']==4 and report['excluded_count']==1 for report in result['reports'])
    reasons={r['exclusion_reason'] for report in result['reports'] for r in report['records'] if r['selection']=='excluded'}
    assert reasons=={'preceding_six_hour_interval_ending_at_day_start','left_boundary_soil_state_not_a_right_endpoint'}
    for row in result['daily']:
        assert row['native_prate_integral_mm']==pytest.approx(2.16)
        assert row['native_soilw_right_endpoint_mean']==pytest.approx(.25)
        assert row['independent_reference']['comparison_passed']
        assert row['soil_phase']=='UNKNOWN' and not row['existing_soil_aggregate_helper_used']
    assert result['unresolved_evidence']['source_physical_crosswalk_approved'] is False
    assert result['unresolved_evidence']['historical_edition']=='UNKNOWN'
    assert result['source_adopted'] is False and result['network_requests']==result['model_fits_started']==0
    assert json.loads(json.dumps(result,allow_nan=False))==result


@pytest.mark.parametrize('raw',[b'',message()+b'junk',b'wrapper'+message(),message()[:-1],message()*7])
def test_strict_native_record_boundaries_no_scan_or_extra_records(raw):
    with pytest.raises(ValueError):m.split_daily_messages(raw)


@pytest.mark.parametrize('fault',['parameter','liquid_parameter','surface','depth','units','centre',
    'masked','nonfinite','negative','time_role','wrong_duration','unexpected_interval','grid','nearest','shifted_grid'])
def test_native_mismatches_prevent_diagnostic_completion_and_retain_all_records(tmp_path,fault):
    inputs=fixture(tmp_path);draft,_,observations,geometries=inputs
    raw=next(key for key,value in observations.items() if value['headers']['discipline']==2
             and value['time']['end_utc'].startswith('1993-01-01T06'))
    obs,geo=observations[raw],geometries[raw]
    if fault=='parameter':obs['headers']['parameterNumber']=193
    if fault=='liquid_parameter':obs['headers']['parameterCategory']=3
    if fault=='surface':obs['headers']['typeOfFirstFixedSurface']=1
    if fault=='depth':obs['headers']['scaledValueOfSecondFixedSurface']=4
    if fault=='units':obs['headers']['units']='kg m-2'
    if fault=='centre':obs['headers']['centre']=98
    if fault=='masked':obs['point'].update(masked=True,value=None)
    if fault=='nonfinite':obs['point']['value']=float('nan')
    if fault=='negative':obs['point']['value']=-1
    if fault=='time_role':obs['time']['time_role']='analysis'
    if fault=='wrong_duration':obs['time']['reference_utc']='1993-01-01T01:00:00+00:00'
    if fault=='unexpected_interval':
        obs['time']=observation(draft['jobs'][1],30,.2)['time']
    if fault=='grid':geo['N']=440
    if fault=='nearest':obs['point']['normalized_longitude']=-122.
    if fault=='shifted_grid':obs['headers']['md5GridSection']='changed-local-subset-grid'
    result=analyze(inputs)
    assert not result['all_numeric_UTC_days_qualified'] and result['native_records_retained']==20
    assert result['numerical_UTC_day_diagnostic_count']==1
    assert result['source_adopted'] is False


def test_equal_total_duration_with_overlap_and_gap_is_refused(tmp_path):
    item=job(tmp_path,'d093001','precipitation');soil=job(tmp_path,'d093001','soil')
    ppt=[observation(item,h,1e-5) for h in (6,12,12,24)]
    soil_rows=[observation(soil,h,.2) for h in (6,12,18,24)]
    assert sum((m.stamp(row['time']['end_utc'])-m.stamp(row['time']['start_utc'])).total_seconds() for row in ppt)==86400
    with pytest.raises(ValueError,match='gap, overlap'):m.compile_day('1993-01-01',ppt,soil_rows)


def test_leap_day_and_year_end_use_calendar_utc_boundaries(tmp_path):
    pptjob=job(tmp_path,'d093001','precipitation');soiljob=job(tmp_path,'d093001','soil')
    for day,nextday in [('2000-02-29','2000-03-01'),('1999-12-31','2000-01-01')]:
        pptjob['target_date']=soiljob['target_date']=day
        ppt=[observation(pptjob,h,1/43200) for h in (6,12,18,24)]
        soil=[observation(soiljob,h,.2) for h in (6,12,18,24)]
        assert ppt[-1]['time']['end_utc'].startswith(nextday+'T00:00')
        result=m.compile_day(day,ppt,soil,allowed_days=(day,))
        assert result['native_prate_integral_mm']==pytest.approx(2)
        assert result['native_soilw_right_endpoint_mean']==pytest.approx(.2)


def test_grid_point_cap_precedes_any_value_observation(tmp_path):
    inputs=fixture(tmp_path);draft,receipt,observations,geometries=inputs
    first=next(iter(observations));geometries[first]['numberOfPoints']=513
    def observe(raw,point):
        assert raw!=first,'Oversized field reached value decoder'
        return observations[raw]
    result=m.analyze_days(draft,receipt,observer=observe,geometry=lambda raw:geometries[raw])
    assert not result['all_numeric_UTC_days_qualified']
    assert '512-point' in result['reports'][0]['records'][0]['analysis_error']['reason']


@pytest.mark.parametrize('fault',['missing_job','wrong_day','bad_control','incomplete','body_changed','metadata_changed'])
def test_missing_scope_or_changed_evidence_fails_closed(tmp_path,fault):
    inputs=fixture(tmp_path);draft,receipt,_,_=inputs
    if fault=='missing_job':draft['jobs'].pop()
    if fault=='wrong_day':draft['jobs'][0]['target_date']='1993-01-02'
    if fault=='bad_control':draft['jobs'][0]['control']['dataset']='ds094.1'
    if fault=='incomplete':receipt['complete']=False
    if fault=='body_changed':
        path=Path(receipt['records'][0]['body']['path']);body=path.read_bytes();path.write_bytes(body[:-1]+b'x')
    if fault=='metadata_changed':draft['jobs'][0]['selected_metadata']['row']['product']='Analysis'
    with pytest.raises((ValueError,m.access.SafeMetadataError)):analyze(inputs)


def bind_fixed_fixture(inputs):
    path=Path(__file__).with_name('test_inspect_gdex_cfs_probe_outputs.py')
    spec=importlib.util.spec_from_file_location('daily_fixed_recipe_fixture',path)
    helper=importlib.util.module_from_spec(spec);spec.loader.exec_module(helper)
    recipe=helper.synthetic_spatial_recipe()
    draft,_,observations,geometries=inputs
    draft.update(spatial_recipe=recipe,spatial_recipe_sha256=m.inspector.fixed_spatial_module().recipe_digest(recipe))
    for item in draft['jobs']:helper.bind_spatial(item,recipe)
    for raw,obs in observations.items():
        dataset='d093001' if obs['time']['end_utc'].startswith(('1992','1993')) else 'd094001'
        variable='soil' if obs['headers']['discipline']==2 else 'precipitation'
        selection=m.inspector.fixed_spatial_module().selection_for(recipe,dataset,variable)
        obs['spatial_selection']=copy.deepcopy(selection)
        obs['point'].update(latitude=selection['latitude'],longitude=selection['longitude']%360,
            normalized_longitude=selection['longitude'],index=1 if dataset=='d093001' and variable=='soil' else 0)
        geometries[raw]['coordinate_extent'].update(north=37.2,east=-121.85)
    return recipe


def test_fixed_daily_recipe_preserves_diagnostic_limits_and_fixed_support(tmp_path):
    inputs=fixture(tmp_path);recipe=bind_fixed_fixture(inputs)
    result=analyze(inputs)
    assert result['all_numeric_UTC_days_qualified'] and result['native_records_retained']==20
    assert result['spatial_recipe_sha256']==m.inspector.fixed_spatial_module().recipe_digest(recipe)
    assert len(result['spatial_selections'])==4
    for report in result['reports']:
        assert all('fixed_native_cell' in row['checks'] for row in report['records'])
    assert all(row['soil_phase']=='UNKNOWN' for row in result['daily'])
    assert result['source_adopted'] is False and result['production_inputs_replaced'] is False


@pytest.mark.parametrize('fault',['draft_hash','job_hash','missing_recipe','observation_binding','fixed_mask'])
def test_fixed_daily_identity_and_masks_cannot_be_relaxed(tmp_path,fault):
    inputs=fixture(tmp_path);bind_fixed_fixture(inputs);draft,_,observations,_=inputs
    if fault=='draft_hash':draft['spatial_recipe_sha256']='0'*64
    if fault=='job_hash':draft['jobs'][1]['spatial_recipe_sha256']='0'*64
    if fault=='missing_recipe':draft.pop('spatial_recipe')
    if fault in ('draft_hash','job_hash','missing_recipe'):
        with pytest.raises(ValueError):analyze(inputs)
        return
    obs=next(value for value in observations.values() if value['headers']['discipline']==2
             and value['time']['end_utc'].startswith('1993-01-01T06'))
    if fault=='observation_binding':obs['spatial_selection']['recipe_sha256']='0'*64
    if fault=='fixed_mask':obs['point'].update(masked=True,value=None)
    result=analyze(inputs)
    assert not result['all_numeric_UTC_days_qualified'] and result['native_records_retained']==20


@pytest.mark.parametrize('use_fixed',[False,True])
def test_real_eccodes_gaussian_full_day_diagnostic_roundtrip(tmp_path,use_fixed):
    codes=pytest.importorskip('eccodes')
    path=Path(__file__).with_name('test_inspect_gdex_cfs_probe_outputs.py')
    spec=importlib.util.spec_from_file_location('native_daily_fixture_helper',path)
    helper=importlib.util.module_from_spec(spec);spec.loader.exec_module(helper)
    inputs=fixture(tmp_path)
    if use_fixed:bind_fixed_fixture(inputs)
    draft,receipt,_,_=inputs
    for item,record in zip(draft['jobs'],receipt['records']):
        base=helper.generated_grib(item);parts=[]
        for hour in (0,6,12,18,24):
            reference=m.day_start(item['target_date'])+timedelta(hours=hour-6)
            handle=codes.codes_new_from_message(base)
            try:
                codes.codes_set(handle,'dataDate',int(reference.strftime('%Y%m%d')))
                codes.codes_set(handle,'dataTime',reference.hour*100)
                if item['variable']=='precipitation':
                    codes.codes_set(handle,'startStep',0);codes.codes_set(handle,'endStep',6)
                else:codes.codes_set(handle,'forecastTime',6)
                value=.2 if item['variable']=='soil' else 1e-5
                codes.codes_set_values(handle,[value]*codes.codes_get_long(handle,'numberOfPoints'))
                parts.append(codes.codes_get_message(handle))
            finally:codes.codes_release(handle)
        output=Path(record['body']['path']);output.write_bytes(b''.join(parts));record['body']=m.access.identity(output)
    result=m.analyze_days(draft,receipt)
    assert result['all_numeric_UTC_days_qualified'],result
    for day in result['daily']:
        assert day['native_prate_integral_mm']==pytest.approx(.864,abs=1e-6)
        assert day['native_soilw_right_endpoint_mean']==pytest.approx(.2,abs=1e-6)
    assert result['unresolved_evidence']['total_water_phase']=='UNKNOWN'
