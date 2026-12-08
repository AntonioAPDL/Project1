"""Bounded offline diagnostics; generated GRIBs never establish CFS editions."""
import copy
from datetime import datetime, timedelta, timezone
import importlib.util
import json
import math
from pathlib import Path
import socket
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'scripts'))
import inspect_gdex_cfs_probe_outputs as m


def message():
    sections = b''.join((5).to_bytes(4,'big')+bytes([number]) for number in (1,3,4,5,6,7))
    size = 16+len(sections)+4
    return b'GRIB\x00\x00\x00\x02'+size.to_bytes(8,'big')+sections+b'7777'


def job(dataset='d093001', variable='soil'):
    day = '1993-01-01' if dataset=='d093001' else '2020-09-30'
    return {'id':dataset+'_'+variable, 'dataset':dataset, 'variable':variable,
        'diagnostic_subset_submission_ready':True, 'source_adopted':False,
        'control':{'param':'SOILW' if variable=='soil' else 'PRATE',
            'level':'DBLL:0.1,0' if variable=='soil' else 'SFC:0',
            'product':'6-hour Forecast' if variable=='soil' else '6-hour Average (initial+0 to initial+6)',
            'gridproj':'gaussLatLon','nlat':'37.3','slat':'36.8','wlon':'-122.4','elon':'-121.8'},
        'scientific_target':{'initialization_utc':day+'T00:00:00Z',
            'start_utc':day+('T06:00:00Z' if variable=='soil' else 'T00:00:00Z'),
            'end_utc':day+'T06:00:00Z'},
        'spatial_scope':{'reference_point':list(m.native.SITE),
            'advertised_geometry_nearest':{'latitude':37.,'longitude':-122.1875}}}


def observed(item):
    soil = item['variable']=='soil'; target=item['scientific_target']
    return {'headers':{'edition':2,'centre':7,'discipline':2 if soil else 0,'parameterCategory':0 if soil else 1,
        'parameterNumber':192 if soil else 7,'typeOfFirstFixedSurface':106 if soil else 1,
        'typeOfSecondFixedSurface':106,'scaleFactorOfFirstFixedSurface':0,'scaledValueOfFirstFixedSurface':0,
        'scaleFactorOfSecondFixedSurface':1,'scaledValueOfSecondFixedSurface':1,
        'units':'~' if soil else 'kg m**-2 s**-1'},
        'point':{'latitude':37.,'normalized_longitude':-122.1875,'masked':False,'value':.2},
        'time':{'reference_utc':target['initialization_utc'],'start_utc':target['start_utc'],
            'end_utc':target['end_utc'],'time_role':'forecast',
            'operator':'instantaneous' if soil else 'mean_rate'}}


def geometry(dataset='d093001'):
    return {'numberOfPoints':4,'gridType':'regular_gg','N':288 if dataset=='d093001' else 440,
        'coordinate_extent':{'south':36.9,'north':37.2,'west':-122.2,'east':-122.}}


@pytest.fixture
def offline(monkeypatch):
    monkeypatch.setattr(socket,'socket',lambda *a,**k:pytest.fail('Inspector attempted network'))


@pytest.mark.parametrize('raw',[b'',b'HTML'+message(),message()+b'junk',message()[:-1],
    b'GRIB\x00\x00\x00\x01'+message()[8:], message()[:8]+(2**63).to_bytes(8,'big')+message()[16:]])
def test_no_scanning_padding_wrapper_or_incomplete_message_is_accepted(raw):
    with pytest.raises(ValueError):m.split_messages(raw)


def test_exact_lengths_four_message_bound_and_file_allowance():
    raw=message()
    assert m.split_messages(raw*4)==[raw]*4
    with pytest.raises(ValueError,match='four messages'):m.split_messages(raw*5)
    with pytest.raises(ValueError,match='4MiB'):m.split_messages(b'x'*(4*1024**2+1))


@pytest.mark.parametrize('variable',['soil','precipitation'])
def test_numeric_probe_preserves_unknown_phase_lineage_and_edition(monkeypatch,offline,variable):
    item=job(variable=variable); obs=observed(item)
    monkeypatch.setattr(m,'_header_geometry',lambda raw:geometry())
    result=m.inspect(item,message(),lambda raw,point:copy.deepcopy(obs))
    assert result['selected_target_qualified'] and result['selected_message_index']==0
    assert all(result['observations'][0]['checks'].values())
    assert result['unresolved_evidence']['total_water_phase']=='UNKNOWN'
    assert result['unresolved_evidence']['parent_subset_lineage']=='UNKNOWN'
    assert result['unresolved_evidence']['source_physical_crosswalk_approved'] is False
    assert not result['source_adopted'] and result['complete_UTC_days_qualified']==0


@pytest.mark.parametrize('fault',['centre','liquid_only','convective','depth','units','gridtype','gaussian_N',
    'global_extent','nearest_cell','masked','negative','greater_than_one','NaN','time_role','operator','one_hour','shifted_cycle'])
def test_mismatches_fail_checks_without_auto_approving_headers(monkeypatch,offline,fault):
    item=job(); obs=observed(item); geo=geometry()
    if fault=='centre':obs['headers']['centre']=98
    if fault=='liquid_only':obs['headers']['parameterCategory']=3
    if fault=='convective':obs['headers']['parameterNumber']=8
    if fault=='depth':obs['headers']['scaledValueOfSecondFixedSurface']=4
    if fault=='units':obs['headers']['units']='kg m-2'
    if fault=='gridtype':geo['gridType']='regular_ll'
    if fault=='gaussian_N':geo['N']=32
    if fault=='global_extent':geo['coordinate_extent']['west']=-180
    if fault=='nearest_cell':obs['point']['normalized_longitude']=-122.
    if fault=='masked':obs['point']['masked']=True;obs['point']['value']=None
    if fault=='negative':obs['point']['value']=-.1
    if fault=='greater_than_one':obs['point']['value']=1.1
    if fault=='NaN':obs['point']['value']=float('nan')
    if fault=='time_role':obs['time']['time_role']='analysis'
    if fault=='operator':obs['time']['operator']='mean_rate'
    if fault=='one_hour':obs['time']['start_utc']='1993-01-01T05:00:00Z'
    if fault=='shifted_cycle':obs['time']['reference_utc']='1993-01-01T06:00:00Z'
    monkeypatch.setattr(m,'_header_geometry',lambda raw:geo)
    result=m.inspect(item,message(),lambda raw,point:obs)
    assert not result['selected_target_qualified']
    assert not all(result['observations'][0]['checks'].values())


def test_duplicate_target_is_ambiguous_and_all_messages_remain_retained(monkeypatch,offline):
    item=job();monkeypatch.setattr(m,'_header_geometry',lambda raw:geometry())
    result=m.inspect(item,message()*2,lambda raw,point:observed(item))
    assert result['exact_target_match_count']==2 and result['selected_message_index'] is None
    assert len(result['observations'])==2 and not result['selected_target_qualified']


def test_initialization_or_validity_filter_can_return_one_extra_cycle_without_redefining_target(monkeypatch,offline):
    item=job();observations=[observed(item),observed(item)]
    observations[1]['time'].update(reference_utc='1993-01-01T06:00:00Z',
        start_utc='1993-01-01T12:00:00Z',end_utc='1993-01-01T12:00:00Z')
    monkeypatch.setattr(m,'_header_geometry',lambda raw:geometry())
    result=m.inspect(item,message()*2,lambda raw,point:observations.pop(0))
    assert result['selected_target_qualified'] and result['selected_message_index']==0
    assert len(result['observations'])==2 and result['exact_target_match_count']==1


def test_element_preflight_refusal_occurs_before_value_observer(monkeypatch,offline):
    def preflight(raw):raise ValueError('Ignored/global or oversized subset exceeds 512 points')
    monkeypatch.setattr(m,'_header_geometry',preflight)
    result=m.inspect(job(),message(),lambda *a,**k:pytest.fail('Oversized field decoded values'))
    assert not result['selected_target_qualified']
    assert '512' in result['observations'][0]['inspection_error']['reason']


def test_collection_role_byte_and_eight_message_limits(monkeypatch,offline):
    inputs=[(job(ds,var),message()) for ds in ('d093001','d094001') for var in ('soil','precipitation')]
    with pytest.raises(ValueError,match='Duplicate'):m.inspect_collection([inputs[0]]*4)
    with pytest.raises(ValueError,match='8MiB'):
        m.inspect_collection([(item,b'x'*(2*1024**2+1)) for item,_ in inputs])
    with pytest.raises(ValueError,match='eight GRIB2'):
        m.inspect_collection([(item,message()*3) for item,_ in inputs])
    monkeypatch.setattr(m,'inspect',lambda item,raw,observer:{'selected_target_qualified':True})
    result=m.inspect_collection(inputs)
    assert result['all_numeric_targets_qualified'] and result['total_messages']==4
    assert not result['source_adopted'] and result['complete_UTC_days_qualified']==0


def generated_grib(item, *, oversized=False):
    codes=pytest.importorskip('eccodes'); np=pytest.importorskip('numpy')
    ds=item['dataset'];n=288 if ds=='d093001' else 440;nx=1152 if ds=='d093001' else 1760
    latitudes=np.degrees(np.arcsin(np.polynomial.legendre.leggauss(2*n)[0]))[::-1]
    lats=latitudes[(latitudes>36.8)&(latitudes<37.3)]
    longitudes=np.arange(nx)*360/nx
    lons=longitudes[(longitudes>237.6)&(longitudes<238.2)]
    target_lat,target_lon=m.native.SITE
    expected=max(((math.sin(math.radians(lat))*math.sin(math.radians(target_lat))
        +math.cos(math.radians(lat))*math.cos(math.radians(target_lat))
        *math.cos(math.radians(lon-target_lon)),lat,(lon+180)%360-180)
        for lat in lats for lon in lons))
    item['spatial_scope']['advertised_geometry_nearest']={'latitude':expected[1],'longitude':expected[2]}
    handle=codes.codes_grib_new_from_samples('regular_gg_sfc_grib2')
    try:
        fields={'centre':7,'subCentre':0,'tablesVersion':2,'localTablesVersion':1,
            'N':n,'Ni':len(lons),'Nj':len(lats),
            'latitudeOfFirstGridPointInDegrees':float(lats[0]),'latitudeOfLastGridPointInDegrees':float(lats[-1]),
            'longitudeOfFirstGridPointInDegrees':float(lons[0]),'longitudeOfLastGridPointInDegrees':float(lons[-1]),
            'iDirectionIncrementInDegrees':360/nx,'jScansPositively':0,
            'dataDate':19930101 if ds=='d093001' else 20200930,'dataTime':0,'typeOfGeneratingProcess':2}
        for key,value in fields.items():codes.codes_set(handle,key,value)
        if item['variable']=='precipitation':
            config={'productDefinitionTemplateNumber':8,'discipline':0,'parameterCategory':1,'parameterNumber':7,
                'typeOfFirstFixedSurface':1,'stepType':'avg','startStep':0,'endStep':6}
        else:
            config={'discipline':2,'parameterCategory':0,'parameterNumber':192,
                'typeOfFirstFixedSurface':106,'scaleFactorOfFirstFixedSurface':0,'scaledValueOfFirstFixedSurface':0,
                'typeOfSecondFixedSurface':106,'scaleFactorOfSecondFixedSurface':1,'scaledValueOfSecondFixedSurface':1,
                'forecastTime':6}
        for key,value in config.items():codes.codes_set(handle,key,value)
        codes.codes_set_values(handle,[.2]*(1024 if oversized else len(lats)*len(lons)))
        return codes.codes_get_message(handle)
    finally:codes.codes_release(handle)


@pytest.mark.parametrize('dataset',['d093001','d094001'])
@pytest.mark.parametrize('variable',['precipitation','soil'])
def test_actual_eccodes_generated_gaussian_probe_roundtrip(dataset,variable,offline):
    item=job(dataset,variable);raw=generated_grib(item)
    result=m.inspect(item,raw)
    assert result['selected_target_qualified'],result
    assert json.loads(json.dumps(result,allow_nan=False))==result
    observation=result['observations'][0]['observation']
    assert observation['point']['value']==pytest.approx(.2,abs=1e-6)
    assert observation['time']['end_utc']==item['scientific_target']['end_utc'].replace('Z','+00:00')
    assert result['unresolved_evidence']['historical_edition']=='UNKNOWN'


def test_actual_header_point_limit_precedes_any_nearest_decoding(offline):
    item=job();raw=generated_grib(item,oversized=True)
    result=m.inspect(item,raw,lambda *a,**k:pytest.fail('Oversized field reached nearest decoding'))
    assert not result['selected_target_qualified']
    assert '512 points' in result['observations'][0]['inspection_error']['reason']


@pytest.mark.parametrize('dataset',['d093001','d094001'])
def test_actual_bitmap_nearest_missing_is_retained_without_land_or_value_substitution(dataset,offline):
    codes=pytest.importorskip('eccodes')
    item=job(dataset,'soil');raw=generated_grib(item)
    initial=m._observe_bounded_message(raw)
    index=initial['point']['index']
    handle=codes.codes_new_from_message(raw)
    try:
        count=codes.codes_get_long(handle,'numberOfPoints')
        values=[.2]*count;values[index]=9999.
        codes.codes_set(handle,'missingValue',9999.)
        codes.codes_set(handle,'bitmapPresent',1)
        codes.codes_set_values(handle,values)
        encoded=codes.codes_get_message(handle)
    finally:codes.codes_release(handle)
    result=m.inspect(item,encoded)
    assert not result['selected_target_qualified']
    point=result['observations'][0]['observation']['point']
    assert point['index']==index and point['masked'] is True and point['value'] is None
    assert result['observations'][0]['checks']['point_not_masked'] is False
    assert json.loads(json.dumps(result,allow_nan=False))==result


def synthetic_spatial_recipe():
    """Adapter fixture only; synthetic bitmap claims never qualify real inputs."""
    fixed=m.fixed_spatial_module();cohorts={}
    for dataset in fixed.DATASETS:
        nodes=fixed.nodes_in_radius(dataset);candidates=[]
        for index,node in enumerate(nodes):
            supported=not(dataset=='d093001' and index==0)
            samples=[{'message_sha256':digest,'bitmap':int(supported)} for digest in ('1'*64,'2'*64)]
            candidates.append({**node,'soil_samples':samples,'soil_supported':supported})
        chosen=next(candidate for candidate in candidates if candidate['soil_supported'])
        cohorts[dataset]={'grid':fixed.grid_for(dataset),'candidate_domain_complete':True,
            'radius_candidates':candidates,'soil_sample_message_sha256':['1'*64,'2'*64],
            'selections':{'precipitation':fixed._descriptor(dataset,'precipitation',nodes[0]),
                          'soil':fixed._descriptor(dataset,'soil',chosen)}}
    return fixed.validate_recipe({'kind':'cfs_fixed_soil_spatial_recipe','schema_version':1,
        'reference_point':list(m.native.SITE),'radius_km':25.,'cohorts':cohorts,
        'source_adopted':False,'fitting_authorized':False,'geographic_suitability_approved':False,
        'native_land_mask_qualified':False,'full_history_support_qualified':False,
        'eligibility_basis':'retained_soil_bitmap_samples_only_not_a_static_land_mask'})


def bind_spatial(item,recipe):
    fixed=m.fixed_spatial_module()
    item['spatial_recipe_sha256']=fixed.recipe_digest(recipe)
    item['spatial_selection']=fixed.selection_for(recipe,item['dataset'],item['variable'])
    return item


def test_fixed_supported_cell_can_pass_without_changing_original_masked_gate(offline):
    codes=pytest.importorskip('eccodes');recipe=synthetic_spatial_recipe()
    item=job('d093001','soil');raw=generated_grib(item)
    initial=m._observe_bounded_message(raw);index=initial['point']['index']
    handle=codes.codes_new_from_message(raw)
    try:
        values=[.2]*codes.codes_get_long(handle,'numberOfPoints');values[index]=9999.
        codes.codes_set(handle,'missingValue',9999.);codes.codes_set(handle,'bitmapPresent',1)
        codes.codes_set_values(handle,values);raw=codes.codes_get_message(handle)
    finally:codes.codes_release(handle)
    legacy=m.inspect(copy.deepcopy(item),raw)
    assert not legacy['selected_target_qualified']
    assert legacy['observations'][0]['observation']['point']['masked'] is True
    result=m.inspect(bind_spatial(item,recipe),raw,spatial_recipe=recipe)
    assert result['selected_target_qualified'],result
    point=result['observations'][0]['observation']['point']
    assert point['index']!=index and point['masked'] is False
    assert point['value']==pytest.approx(.2,abs=1e-6)
    assert result['spatial_recipe_sha256']==m.fixed_spatial_module().recipe_digest(recipe)
    assert 'fixed_cell_matches_recipe' in result['observations'][0]['checks']
    assert result['unresolved_evidence']['total_water_phase']=='UNKNOWN'
    assert legacy['selected_target_qualified'] is False


@pytest.mark.parametrize('fault',['job_hash','job_cell','missing_recipe','observation_hash','fixed_cell_masked'])
def test_fixed_cell_recipe_and_observation_bindings_cannot_be_bypassed(monkeypatch,offline,fault):
    recipe=synthetic_spatial_recipe();item=bind_spatial(job(),recipe)
    obs=observed(item);selection=item['spatial_selection']
    obs['point'].update(latitude=selection['latitude'],normalized_longitude=selection['longitude'])
    obs['spatial_selection']=copy.deepcopy(selection)
    if fault=='job_hash':item['spatial_recipe_sha256']='0'*64
    if fault=='job_cell':item['spatial_selection']['longitude']+=.01
    if fault=='missing_recipe':
        with pytest.raises(ValueError,match='silently ignored'):m.inspect(item,message())
        return
    if fault in ('job_hash','job_cell'):
        with pytest.raises(ValueError,match='identity changed'):m.inspect(item,message(),spatial_recipe=recipe)
        return
    if fault=='observation_hash':obs['spatial_selection']['recipe_sha256']='0'*64
    if fault=='fixed_cell_masked':obs['point'].update(masked=True,value=None)
    monkeypatch.setattr(m,'_header_geometry',lambda raw:geometry())
    result=m.inspect(item,message(),lambda raw,point:obs,spatial_recipe=recipe)
    assert not result['selected_target_qualified']
    assert result['source_adopted'] is False
