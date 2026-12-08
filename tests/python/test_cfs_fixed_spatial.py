"""Fixed-cell geometry/mask contracts; no network or provider submissions."""
import copy
from datetime import datetime, timedelta
import hashlib
import json
import math
from pathlib import Path
import socket
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'scripts'))
import cfs_fixed_spatial as m


def make_recipe():
    """Explicitly synthetic eligibility fixture; never actual source evidence."""
    cohorts={}
    for dataset in m.DATASETS:
        candidates=[];hashes=['a'*64,'b'*64]
        for index,node in enumerate(m.nodes_in_radius(dataset)):
            bitmap=0 if dataset=='d093001' and index==0 else 1
            candidates.append(dict(node,soil_samples=[{'message_sha256':h,'bitmap':bitmap} for h in hashes],
                soil_supported=bitmap==1))
        cohorts[dataset]={'grid':m.grid_for(dataset),'candidate_domain_complete':True,
            'radius_candidates':candidates,'soil_sample_message_sha256':hashes,
            'selections':{'precipitation':m._descriptor(dataset,'precipitation',candidates[0]),
                'soil':m._descriptor(dataset,'soil',m._candidate_selection(candidates))}}
    return {'kind':'cfs_fixed_soil_spatial_recipe','schema_version':1,
        'reference_point':list(m.native.SITE),'radius_km':25.,'cohorts':cohorts,
        'source_adopted':False,'fitting_authorized':False,'geographic_suitability_approved':False,
        'native_land_mask_qualified':False,'full_history_support_qualified':False,
        'eligibility_basis':'retained_soil_bitmap_samples_only_not_a_static_land_mask',
        'synthetic_fixture':True}


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(socket,'socket',lambda *a,**k:pytest.fail('Fixed recipe attempted network'))


def test_radius_and_selection_are_global_geometry_not_retained_bbox():
    recipe=make_recipe();assert m.validate_recipe(recipe)==recipe
    for dataset in m.DATASETS:
        nodes=m.nodes_in_radius(dataset)
        assert all(node['distance_km']<=25 for node in nodes)
        assert len({(node['global_row'],node['global_column']) for node in nodes})==len(nodes)
        for variable in m.VARIABLES:
            selection=m.selection_for(recipe,dataset,variable)
            assert selection['mode']=='fixed_native_cell'
            assert selection['recipe_sha256']==m.recipe_digest(recipe)
            assert selection['reference_point']==list(m.native.SITE)
            assert selection['land_class']=='UNKNOWN' and selection['source_adopted'] is False
    assert m.selection_for(recipe,'d093001','soil')['global_column'] != m.selection_for(recipe,'d093001','precipitation')['global_column']
    assert m.selection_for(recipe,'d094001','soil')['global_column'] == m.selection_for(recipe,'d094001','precipitation')['global_column']


@pytest.mark.parametrize('dataset',m.DATASETS)
def test_every_grid_node_inside_radius_has_been_enumerated_independent_full_scan(dataset):
    # Independent spherical-cosine calculation over the full advertised grid,
    # rather than repeating the production meridional lower-bound shortcut.
    grid=m.grid_for(dataset);site_lat,site_lon=m.native.SITE;found=set()
    phi=math.radians(site_lat)
    for row,lat in enumerate(m.original.gaussian_latitudes(grid['ny'])):
        psi=math.radians(lat)
        for col in range(grid['nx']):
            lon=col*360/grid['nx']
            cosine=math.sin(phi)*math.sin(psi)+math.cos(phi)*math.cos(psi)*math.cos(math.radians(lon-site_lon))
            distance=6371.0088*math.acos(max(-1.,min(1.,cosine)))
            if distance<=25:found.add((row,col))
    assert found=={(node['global_row'],node['global_column']) for node in m.nodes_in_radius(dataset)}


@pytest.mark.parametrize('fault',['omitted','reordered','changed_mask','wrong_selection','radius','grid','adopted','geography_claim'])
def test_false_fixed_recipe_claims_are_refused(fault):
    recipe=make_recipe();cohort=recipe['cohorts']['d093001']
    if fault=='omitted':cohort['radius_candidates'].pop(0)
    if fault=='reordered':cohort['radius_candidates'].reverse()
    if fault=='changed_mask':cohort['radius_candidates'][0]['soil_supported']=True
    if fault=='wrong_selection':cohort['selections']['soil']=copy.deepcopy(cohort['selections']['precipitation'])
    if fault=='radius':recipe['radius_km']=26
    if fault=='grid':cohort['grid']['N']=440
    if fault=='adopted':recipe['source_adopted']=True
    if fault=='geography_claim':recipe['geographic_suitability_approved']=True
    with pytest.raises(ValueError):m.validate_recipe(recipe)


def test_no_supported_cell_never_expands_or_uses_temporal_switching():
    recipe=make_recipe();candidates=recipe['cohorts']['d093001']['radius_candidates']
    for candidate in candidates:
        candidate['soil_supported']=False
        for sample in candidate['soil_samples']:sample['bitmap']=0
    with pytest.raises(ValueError,match='expansion is not authorized'):m.validate_recipe(recipe)


def test_equal_distances_use_explicit_global_row_column_ties():
    candidates=[{'distance_km':2.,'global_row':4,'global_column':2,'soil_supported':True},
                {'distance_km':2.,'global_row':3,'global_column':9,'soil_supported':True}]
    assert m._candidate_selection(candidates)['global_row']==3


def test_recipe_digest_binds_all_evidence_and_uses_declared_canonical_bytes():
    recipe=make_recipe();digest=m.recipe_digest(recipe)
    assert digest==hashlib.sha256((json.dumps(recipe,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()).hexdigest()
    recipe['new_evidence']='bound prospective change'
    assert m.recipe_digest(recipe)!=digest
    assert {Path(module.__file__).name for module in m.execution_modules()}=={
        'cfs_fixed_spatial.py','cfs_native_weather.py','inspect_gdex_cfs_probe_outputs.py','prepare_gdex_cfs_subset_probes.py'}


def snapshot(selection, *, masked=False, value=.2, reversed_indices=False):
    nodes=m.nodes_in_radius(selection['dataset'])
    if reversed_indices:nodes=list(reversed(nodes))
    ids=[(n['global_row'],n['global_column']) for n in nodes]
    selected=ids.index((selection['global_row'],selection['global_column']))
    bitmap=[1]*len(ids);bitmap[selected]=0 if masked else 1
    return {'headers':{'edition':2},'global_ids':ids,'latitudes':[n['latitude'] for n in nodes],
        'longitudes':[n['longitude'] for n in nodes],'bitmap':bitmap,'values':[value]*len(ids),
        'message_sha256':hashlib.sha256(b'fixture').hexdigest(),'message_bytes':7}


@pytest.mark.parametrize('value',[0.,.2])
def test_fixed_cell_located_by_coordinate_global_id_not_stored_subset_index(monkeypatch,value):
    selection=m.selection_for(make_recipe(),'d093001','soil')
    source=snapshot(selection,value=value,reversed_indices=True)
    monkeypatch.setattr(m,'_snapshot',lambda *a,**k:source)
    monkeypatch.setattr(m.native,'native_time',lambda headers:{'fixture':True})
    result=m.observe_fixed_message(b'fixture',selection)
    assert result['point']['value']==value and result['point']['index']==0
    assert result['point']['distance_km']>0 and result['point']['selection_rule']==m.RULE
    assert result['reference_point']==list(m.native.SITE) and result['spatial_selection']==selection


def test_masked_fixed_cell_does_not_move_to_other_valid_cell(monkeypatch):
    selection=m.selection_for(make_recipe(),'d093001','soil');source=snapshot(selection,masked=True)
    monkeypatch.setattr(m,'_snapshot',lambda *a,**k:source)
    monkeypatch.setattr(m.native,'native_time',lambda headers:{'fixture':True})
    result=m.observe_fixed_message(b'fixture',selection)
    assert result['point']['masked'] is True and result['point']['value'] is None
    assert (result['point']['global_row'],result['point']['global_column'])==(selection['global_row'],selection['global_column'])


def test_nonfinite_fixed_value_does_not_select_another_finite_point(monkeypatch):
    selection=m.selection_for(make_recipe(),'d093001','soil');source=snapshot(selection)
    index=source['global_ids'].index((selection['global_row'],selection['global_column']))
    source['values'][index]=float('nan')
    monkeypatch.setattr(m,'_snapshot',lambda *a,**k:source)
    with pytest.raises(ValueError,match='no substitution'):m.observe_fixed_message(b'fixture',selection)


def test_missing_fixed_node_and_changed_descriptor_fail_closed(monkeypatch):
    selection=m.selection_for(make_recipe(),'d093001','soil');source=snapshot(selection)
    source['global_ids']=[(-1,-1)]*len(source['global_ids'])
    monkeypatch.setattr(m,'_snapshot',lambda *a,**k:source)
    with pytest.raises(ValueError,match='absent/ambiguous'):m.observe_fixed_message(b'fixture',selection)
    changed=copy.deepcopy(selection);changed['longitude']+=.1
    with pytest.raises(ValueError,match='descriptor changed'):m.observe_fixed_message(b'fixture',changed)


def native_fixture(dataset, *, soil=False, missing_nearest=False):
    codes=pytest.importorskip('eccodes')
    grid=m.grid_for(dataset);nodes=m.nodes_in_radius(dataset)
    rows=sorted({n['global_row'] for n in nodes});cols=sorted({n['global_column'] for n in nodes})
    ordered=[m._node(dataset,row,col) for row in rows for col in cols]
    handle=codes.codes_grib_new_from_samples('regular_gg_sfc_grib2')
    try:
        fields={'centre':7,'subCentre':0,'tablesVersion':2,'localTablesVersion':1,
            'N':grid['N'],'Ni':len(cols),'Nj':len(rows),
            'latitudeOfFirstGridPointInDegrees':ordered[0]['latitude'],
            'latitudeOfLastGridPointInDegrees':ordered[-1]['latitude'],
            'longitudeOfFirstGridPointInDegrees':ordered[0]['longitude']%360,
            'longitudeOfLastGridPointInDegrees':ordered[-1]['longitude']%360,
            'iDirectionIncrementInDegrees':360/grid['nx'],'jScansPositively':0,
            'dataDate':19930101 if dataset=='d093001' else 20200930,'dataTime':0,'typeOfGeneratingProcess':2}
        for key,value in fields.items():codes.codes_set(handle,key,value)
        if soil:
            config={'discipline':2,'parameterCategory':0,'parameterNumber':192,
                'typeOfFirstFixedSurface':106,'scaleFactorOfFirstFixedSurface':0,'scaledValueOfFirstFixedSurface':0,
                'typeOfSecondFixedSurface':106,'scaleFactorOfSecondFixedSurface':1,'scaledValueOfSecondFixedSurface':1,
                'forecastTime':6}
        else:
            config={'productDefinitionTemplateNumber':8,'discipline':0,'parameterCategory':1,'parameterNumber':7,
                'typeOfFirstFixedSurface':1,'stepType':'avg','startStep':0,'endStep':6}
        for key,value in config.items():codes.codes_set(handle,key,value)
        values=[.2]*len(ordered)
        if missing_nearest:
            nearest=nodes[0]
            index=next(i for i,n in enumerate(ordered) if (n['global_row'],n['global_column'])==(nearest['global_row'],nearest['global_column']))
            values[index]=9999.
            codes.codes_set(handle,'missingValue',9999.);codes.codes_set(handle,'bitmapPresent',1)
        codes.codes_set_values(handle,values)
        return codes.codes_get_message(handle)
    finally:codes.codes_release(handle)


@pytest.mark.parametrize('dataset',m.DATASETS)
@pytest.mark.parametrize('variable',m.VARIABLES)
def test_generated_native_fixed_cell_roundtrip(dataset,variable):
    selection=m.selection_for(make_recipe(),dataset,variable)
    raw=native_fixture(dataset,soil=variable=='soil',missing_nearest=dataset=='d093001' and variable=='soil')
    result=m.observe_fixed_message(raw,selection)
    assert result['point']['masked'] is False and result['point']['value']==pytest.approx(.2,abs=1e-6)
    assert result['spatial_selection']==selection
    assert json.loads(json.dumps(result,allow_nan=False))==result


def test_generated_native_grid_mismatch_and_offgrid_coordinate_fail():
    selection=m.selection_for(make_recipe(),'d094001','soil')
    with pytest.raises(ValueError,match='grid/cohort'):m.observe_fixed_message(native_fixture('d093001',soil=True),selection)
    node=m.nodes_in_radius('d093001')[0]
    assert m._global_id('d093001',node['latitude'],node['longitude']+360)==(node['global_row'],node['global_column'])
    with pytest.raises(ValueError,match='full Gaussian grid'):m._global_id('d093001',node['latitude']+.1,node['longitude'])


def retained_fixture(tmp_path):
    codes=pytest.importorskip('eccodes');jobs=[];records=[]
    for dataset in m.DATASETS:
        for variable in m.VARIABLES:
            soil=variable=='soil';day=m.original.DATASETS[dataset]['day']
            job={'id':dataset+'_'+variable,'dataset':dataset,'variable':variable,
                'diagnostic_subset_submission_ready':True,'source_adopted':False,
                'control':{'param':'SOILW' if soil else 'PRATE','level':'DBLL:0.1,0' if soil else 'SFC:0',
                    'product':'6-hour Forecast' if soil else '6-hour Average (initial+0 to initial+6)',
                    'gridproj':'gaussLatLon'},'spatial_scope':{'reference_point':list(m.native.SITE)},
                'scientific_target':{'initialization_utc':day+'T00:00:00Z',
                    'start_utc':day+('T06:00:00Z' if soil else 'T00:00:00Z'),'end_utc':day+'T06:00:00Z'}}
            jobs.append(job)
            raw=native_fixture(dataset,soil=variable=='soil',missing_nearest=dataset=='d093001' and variable=='soil')
            handle=codes.codes_new_from_message(raw)
            try:
                date=datetime.strptime(str(codes.codes_get_long(handle,'dataDate')),'%Y%m%d')-timedelta(days=1)
                codes.codes_set(handle,'dataDate',int(date.strftime('%Y%m%d')))
                codes.codes_set(handle,'dataTime',1800)
                if not soil:
                    # Reset the interval endpoints after moving reference time;
                    # EcCodes preserves the independently encoded end otherwise.
                    codes.codes_set(handle,'startStep',0)
                    codes.codes_set(handle,'endStep',6)
                preceding=codes.codes_get_message(handle)
            finally:codes.codes_release(handle)
            chunks=[preceding,raw] if dataset=='d093001' else [preceding+raw]
            for i,chunk in enumerate(chunks):
                path=tmp_path/(job['id']+'_'+str(i)+'.grb2');path.write_bytes(chunk)
                records.append({'job':job['id'],'body':m._identity(path)})
    draft=tmp_path/'draft.json';draft.write_text(json.dumps({'kind':'gdex_cfs_four_diagnostic_subset_drafts',
        'jobs':jobs,'source_adopted':False,'model_fits_started':0}))
    capture=tmp_path/'capture.json';capture.write_text(json.dumps({'kind':'gdex_four_job_native_capture',
        'complete':True,'source_adopted':False,'model_fits_started':0,'records':records}))
    return draft,capture


def test_build_binds_actual_synthetic_messages_and_complete_candidate_masks(tmp_path):
    draft,capture=retained_fixture(tmp_path)
    recipe=m.build_recipe(draft,capture)
    assert len(recipe['retained_source_files'])==6
    assert recipe['original_draft']==m._identity(draft)
    assert all(row['candidate_domain_complete'] for row in recipe['cohorts'].values())
    assert m.selection_for(recipe,'d093001','soil')['global_column']==762
    assert not recipe['native_land_mask_qualified'] and not recipe['geographic_suitability_approved']
    assert m.verify_recipe_evidence(recipe)==recipe


def test_build_refuses_unassessed_nearer_cell_from_one_retained_subset(tmp_path,monkeypatch):
    draft,capture=retained_fixture(tmp_path);decode=m._snapshot
    def incomplete(raw,dataset,**kwargs):
        source=decode(raw,dataset,**kwargs)
        if dataset=='d093001' and source['headers']['discipline']==2:
            source['global_ids'][0]=(-1,-1)
        return source
    monkeypatch.setattr(m,'_snapshot',incomplete)
    with pytest.raises(ValueError,match='candidate domain incomplete'):m.build_recipe(draft,capture)


def test_build_refuses_changed_raw_identity_before_interpreting_masks(tmp_path):
    draft,capture=retained_fixture(tmp_path)
    record=json.loads(capture.read_text())['records'][0]
    Path(record['body']['path']).write_bytes(b'changed')
    with pytest.raises(ValueError,match='identity changed'):m.build_recipe(draft,capture)


def test_build_refuses_wrong_soil_depth_even_when_bitmaps_are_usable(tmp_path,monkeypatch):
    draft,capture=retained_fixture(tmp_path);decode=m._snapshot
    def wrong_layer(raw,dataset,**kwargs):
        source=decode(raw,dataset,**kwargs)
        if source['headers']['discipline']==2:source['headers']['scaledValueOfSecondFixedSurface']=4
        return source
    monkeypatch.setattr(m,'_snapshot',wrong_layer)
    with pytest.raises(ValueError,match='0–0.1m'):m.build_recipe(draft,capture)


def test_internal_consistent_bitmap_tamper_cannot_pass_raw_evidence_reconstruction(tmp_path):
    draft,capture=retained_fixture(tmp_path);recipe=m.build_recipe(draft,capture)
    cohort=recipe['cohorts']['d093001'];candidate=cohort['radius_candidates'][0]
    for sample in candidate['soil_samples']:sample['bitmap']=1
    candidate['soil_supported']=True
    cohort['selections']['soil']=m._descriptor('d093001','soil',candidate)
    assert m.validate_recipe(recipe)==recipe  # Semantic consistency is insufficient.
    with pytest.raises(ValueError,match='deterministic retained-raw'):m.verify_recipe_evidence(recipe)
