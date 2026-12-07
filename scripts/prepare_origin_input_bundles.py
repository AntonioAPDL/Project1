#!/usr/bin/env python3
"""Assemble and verify forecast-origin DATA bundles; no model execution API.

Inputs are explicitly qualified historical assets and native forecast products.
All output is confined to a new external origin_input_bundles_* campaign.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import shutil
import tempfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from origin_bundle_history import PRIMARY_POLICY, read_origin_history
from origin_bundle_gefs import CONTRACT as GEFS_TIME_CONTRACT

REPO = Path(__file__).resolve().parents[1]
RUNTIME = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
GLOFAS = RUNTIME / ('data_recovery/site=11160500/recovery_run=site11160500_recovery_20260406T185022Z/'
                   'family=glofas_operational_forecasts/full_runs/glofas_operational_parallel_20260407T023100Z/'
                   'outputs/forecast_cache/glofas')


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b''):
            digest.update(chunk)
    return digest.hexdigest()


def read_json(path):
    return json.loads(Path(path).read_text())


def atomic_json(path, value):
    path = Path(path)
    temp = path.with_suffix(path.suffix + '.tmp')
    temp.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + '\n')
    os.replace(temp, path)


def check_output(path):
    path = Path(path).resolve()
    try:
        relative = path.relative_to(RUNTIME)
    except ValueError as exc:
        raise ValueError('Output must be in the external study runtime') from exc
    if not relative.parts or not relative.parts[0].startswith('origin_input_bundles_'):
        raise ValueError('Output must belong to an origin_input_bundles_* campaign')
    return path


def load_configuration(path):
    cfg = read_json(path)
    permissions = cfg.get('permissions', {})
    if permissions.get('model_fitting') is not False or permissions.get('reference_replacement') is not False:
        raise ValueError('Unknown or executable configuration')
    rows = cfg['origins']
    origins = [date.fromisoformat(item['date']) for item in rows]
    if len(origins) != 28 or len(set(origins)) != len(origins) or origins != sorted(origins):
        raise ValueError('Expected the frozen 28-origin study')
    regular = [d for d, item in zip(origins, rows) if item['regular_grid']]
    if len(regular) != 24 or any((b-a).days != 30 for a,b in zip(regular,regular[1:])):
        raise ValueError('Regular origins must be the declared 30-day grid')
    if cfg['history']['primary_policy'] != 'origin_version_matched_retrospective_then_available_NWM_one_step_forecast_gap_fill':
        raise ValueError('Historical recipe has not been explicitly selected')
    return cfg


def expected_dates(origin, horizon):
    start = date.fromisoformat(origin)
    return [(start+timedelta(days=k)).isoformat() for k in range(1,horizon+1)]


def expected_operational_versions(origin):
    """Documented chronology labels; not a native-file version certificate."""
    target=date.fromisoformat(origin)
    nwm='2.0' if target<date(2021,4,20) else '2.1'
    if target<date(2021,5,26):glofas='2.2'
    elif target<date(2021,10,27):glofas='3.1'
    elif target<date(2022,10,19):glofas='3.2'
    elif target<date(2022,12,14):glofas='3.3'
    else:glofas='3.4'
    return {'nwm':nwm,'glofas':glofas}


def validate_member_matrix(frame, origin, horizon, members):
    columns = [column for column in frame if column.startswith('member_')]
    first_member = {51: 0, 7: 1}.get(members)
    if first_member is None:
        raise ValueError('Unsupported discharge ensemble contract')
    expected_columns = [f'member_{member:02d}' for member in range(first_member,first_member+members)]
    if set(columns) != set(expected_columns) or len(frame) != horizon:
        raise ValueError('Forecast matrix dimensions differ from the contract')
    if frame['target_date'].tolist() != expected_dates(origin,horizon):
        raise ValueError('Forecast target dates are missing, duplicated, or shifted')
    values = frame[columns].to_numpy(dtype=float)
    if not np.isfinite(values).all() or (values < 0).any():
        raise ValueError('Forecast contains negative/nonfinite flow values')
    return {'rows':horizon,'members':members,'finite_nonnegative':True}


def validate_covariate_members(frame, origin):
    dates = expected_dates(origin,28)
    keys = frame[['target_date','member']]
    if keys.duplicated().any() or len(frame) != 28*31 or set(frame['origin']) != {origin}:
        raise ValueError('Invalid or duplicate daily covariate member records')
    if sorted(frame['target_date'].unique()) != dates:
        raise ValueError('Covariate forecast dates differ from target dates')
    for target, group in frame.groupby('target_date'):
        if sorted(group['member'].tolist()) != list(range(31)):
            raise ValueError(f'Missing covariate ensemble member: {target}')
    values = frame[['precip_mm','soil_m3_m3']].to_numpy(dtype=float)
    if not np.isfinite(values).all() or (values < 0).any() or (values[:,1] > 1).any():
        raise ValueError('Nonphysical daily covariate value')
    for row in frame.itertuples():
        target = date.fromisoformat(row.target_date)
        if (row.time_contract != GEFS_TIME_CONTRACT
                or row.forecast_day != (target-date.fromisoformat(origin)).days
                or row.native_precip_intervals != 4 or row.native_soil_samples != 4
                or row.soil_daily_statistic != 'six_hour_right_endpoint_mean'):
            raise ValueError('Covariate sampling or forecast-day contract differs')
        if row.interval_start_utc != target.isoformat()+'T00:00:00Z' or row.interval_end_utc != (target+timedelta(days=1)).isoformat()+'T00:00:00Z':
            raise ValueError('Forecast covariate interval labels are inconsistent')
    return {'rows':len(frame),'members':31,'days':28,'physical_units_verified':True}


def independently_check_native_daily(native, daily, origin):
    """Independent six-hour quadrature of saved native points, not driver reuse."""
    validate_covariate_members(daily,origin)
    duplicates = native[['member','short_name','lead_hours']].duplicated()
    if duplicates.any():
        raise ValueError('Duplicate native forecast point')
    if set(native['origin']) != {origin} or set(native['cycle_hour_utc']) != {0}:
        raise ValueError('Native forecast issue date or cycle differs')
    if not native['member'].isin(range(31)).all() or not native['lead_hours'].isin(range(0,697,6)).all():
        raise ValueError('Native member or six-hour lead identity is invalid')
    values=native['value'].to_numpy(dtype=float)
    if not np.isfinite(values).all() or (values<0).any():
        raise ValueError('Native forecast contains negative/nonfinite physical values')
    if ((native['selected_cell_lat']!=37.0).any()
            or (native['selected_cell_lon_0_360']!=238.0).any()):
        raise ValueError('Native forecast cell differs from the qualified point')
    points = {(int(row.member),row.short_name,int(row.lead_hours)):row
              for row in native.itertuples()}
    expected_points={(member,variable,lead) for member in range(31)
                     for variable in ['APCP','SOILW']
                     for lead in range(0 if variable=='SOILW' else 6,697,6)}
    if set(points)!=expected_points or len(points)!=len(native):
        raise ValueError('Native forecast member/variable/six-hour lead coverage differs')
    for row in native.itertuples():
        if row.short_name=='SOILW':
            if (row.units not in {'Proportion','m**3 m**-3','m3/m3'} or row.value>1
                    or row.step_type!='instant' or row.start_step_hours!=row.lead_hours
                    or row.end_step_hours!=row.lead_hours):
                raise ValueError('Native soil units, values or instantaneous statistic differ')
        elif (row.units not in {'kg m**-2','kg m-2','mm'} or row.step_type!='accum'
              or row.start_step_hours!=row.lead_hours-6 or row.end_step_hours!=row.lead_hours):
            raise ValueError('Native precipitation units or accumulation intervals differ')
    maximum = 0.0
    for row in daily.itertuples():
        day = (date.fromisoformat(row.target_date)-date.fromisoformat(origin)).days
        ends = [24*day+k for k in (6,12,18,24)]
        rain,soil = [],[]
        for end in ends:
            ap = points[(int(row.member),'APCP',end)]
            sm = points[(int(row.member),'SOILW',end)]
            if int(ap.start_step_hours)!=end-6 or int(ap.end_step_hours)!=end:
                raise ValueError('Native precipitation intervals are not disjoint six-hour accumulations')
            rain.append(float(ap.value)); soil.append(float(sm.value))
        err = max(abs(math.fsum(rain)-row.precip_mm),abs(math.fsum(soil)/4-row.soil_m3_m3))
        maximum = max(maximum,err)
    if maximum > 1e-10:
        raise ValueError(f'Saved daily covariates disagree with independent native calculation: {maximum}')
    return {'checked_member_days':len(daily),'maximum_absolute_difference':maximum,
            'soil_sampling_hours':6,'precipitation_interval_hours':6}


def checked_stage_files(root, origin, names):
    folder = Path(root)/f'origin={origin}'
    manifest_path = folder/'manifest.json'
    if not manifest_path.exists():
        raise FileNotFoundError(manifest_path)
    manifest = read_json(manifest_path)
    if (manifest.get('status') != 'complete' or manifest.get('origin') != origin
            or manifest.get('time_contract') != GEFS_TIME_CONTRACT
            or manifest.get('members') != 31 or manifest.get('horizon_days') != 28
            or manifest.get('native_rows') != 31*233 or manifest.get('daily_rows') != 31*28):
        raise ValueError('Unqualified covariate source manifest')
    for name in names:
        if sha256(folder/name) != manifest['files'][name]:
            raise ValueError(f'Source hash mismatch: {folder/name}')
    return folder,manifest


def file_identity(path):
    path=Path(path).resolve()
    return {'path':str(path),'sha256':sha256(path)}


def require_file_identity(record,label):
    path=Path(record['path'])
    if not path.is_absolute() or sha256(path)!=record['sha256']:
        raise ValueError(f'External source identity changed: {label}')
    return path


def qualify_history_stage(manifest,origin):
    if (manifest.get('selected_history_policy')!=PRIMARY_POLICY
            or manifest.get('model_fitting_authorized') is not False
            or manifest.get('original_inputs_modified') is not False):
        raise ValueError('Historical source policy or data-only authorization differs')
    if expected_operational_versions(origin)['nwm']=='2.0' and manifest.get('primary_v20_daily_mean_qualified') is not True:
        raise ValueError('NWM v2.0 historical arithmetic daily mean is not qualified')


def qualify_nwm_stage(manifest,origin):
    contract=manifest.get('contract',{})
    required={'time_policy':'source_utc','aggregation_scale':'raw_cms','storage_scale':'raw_cms',
              'common_horizon_days':8,'units':'m^3/s',
              'partial_last_day_allowed_only_for_reference_replay':False}
    if (manifest.get('all_matrices_qualified') is not True
            or manifest.get('model_fitting_executed') is not False
            or any(contract.get(key)!=value for key,value in required.items())):
        raise ValueError('NWM source stage does not use the qualified physical UTC-day contract')
    item=manifest['origins'][origin]
    if (item.get('origin')!=origin or item.get('days')!=8 or item.get('members')!=list(range(1,8))
            or item.get('source_issue_hours_utc')!=[12] or item.get('effective_issue_hours_utc')!=[12]
            or item.get('all_daily_bins_complete') is not True or item.get('finite_nonnegative') is not True
            or item.get('complete_eight_day_seven_member_matrix') is not True):
        raise ValueError('NWM origin lacks complete eight-day, seven-member, 12 UTC source bins')


def check_supplied_sources(manifest,config_path,history_manifest,nwm_root,gefs_root):
    """An existing bundle can resume only against the identical supplied stages."""
    origin=manifest['origin']
    supplied={'configuration':(config_path,manifest['configuration']),
        'history':(history_manifest,manifest['history']['assets']),
        'NWM':(Path(nwm_root)/'manifest.json',manifest['sources']['nwm']),
        'GEFS':(Path(gefs_root)/f'origin={origin}/manifest.json',manifest['sources']['gefs']),
        'GloFAS':(GLOFAS/f'issue_date={origin}/glofas_members.csv',manifest['sources']['glofas'])}
    for label,(path,record) in supplied.items():
        if file_identity(path)!=record:
            raise ValueError(f'Supplied {label} source differs from the existing bundle')


def verify_external_sources(manifest):
    """Recheck runtime-bound source manifests and every component used here."""
    origin=manifest['origin']
    require_file_identity(manifest['configuration'],'configuration')
    history_path=require_file_identity(manifest['history']['assets'],'history manifest')
    history=read_json(history_path)
    qualify_history_stage(history,origin)
    entry=history['origins'][origin]
    policy=manifest['history']['policy']
    selected={'gauge',entry['glofas_component'],entry['policies'][policy]['nwm_component'],
              'ppt','soil','gauge_verification'}
    for key in selected:
        require_file_identity(history['components'][key],f'historical component {key}')
    glofas=require_file_identity(manifest['sources']['glofas'],'GloFAS input')
    if sha256(glofas)!=manifest['files']['inputs/glofas_members.csv']['sha256']:
        raise ValueError('Bundled GloFAS matrix differs from its recorded external input')
    nwm_manifest=require_file_identity(manifest['sources']['nwm'],'NWM manifest')
    nwm=read_json(nwm_manifest)
    qualify_nwm_stage(nwm,origin)
    for name,digest in nwm['origins'][origin]['output_sha256'].items():
        if Path(name).name!=name:
            raise ValueError('Unsafe NWM stage member')
        if sha256(nwm_manifest.parent/f'origin={origin}'/name)!=digest:
            raise ValueError(f'NWM source stage content changed: {name}')
    if nwm['origins'][origin]['output_sha256']['nws_members.csv']!=manifest['files']['inputs/nws_members.csv']['sha256']:
        raise ValueError('Bundled NWM matrix differs from its recorded external input')
    gefs_manifest=require_file_identity(manifest['sources']['gefs'],'GEFS manifest')
    checked_stage_files(gefs_manifest.parent.parent,origin,['daily_members.csv','native_points.csv'])
    require_file_identity(manifest['operational_version_labels']['project_chronology_reference'],'chronology reference')
    return {'historical_components':len(selected),'runtime_source_identities_verified':True}


def create_bundle(config_path, config, item, history_manifest, nwm_root, gefs_root, output):
    origin = item['date']
    destination = output/f'origin={origin}'
    if destination.exists():
        manifest = read_json(destination/'bundle_manifest.json')
        check_supplied_sources(manifest,config_path,history_manifest,nwm_root,gefs_root)
        result = verify_bundle(destination)
        return {'origin':origin,'status':'data_qualified','path':str(destination),'reused':True,**result}
    gf_folder,gf_manifest = checked_stage_files(gefs_root,origin,['daily_members.csv','native_points.csv'])
    nwm_manifest = read_json(Path(nwm_root)/'manifest.json')
    nw = nwm_manifest['origins'][origin]
    qualify_nwm_stage(nwm_manifest,origin)
    nwm_file=Path(nwm_root)/f'origin={origin}/nws_members.csv'
    if sha256(nwm_file) != nw['output_sha256']['nws_members.csv']:
        raise ValueError('NWM source matrix changed')
    history_meta = read_json(history_manifest)
    qualify_history_stage(history_meta,origin)
    history = read_origin_history(history_manifest,origin,policy=PRIMARY_POLICY,data_start='2010-01-01')
    if history['date'].iloc[-1] != origin or history['date'].iloc[0] != '2010-01-01':
        raise ValueError('Historical endpoint contract violated')
    hist_entry=history_meta['origins'][origin]
    glofas_file=GLOFAS/f'issue_date={origin}/glofas_members.csv'
    glofas=pd.read_csv(glofas_file); nwm=pd.read_csv(nwm_file)
    cov_members=pd.read_csv(gf_folder/'daily_members.csv')
    native=pd.read_csv(gf_folder/'native_points.csv')
    checks={'glofas':validate_member_matrix(glofas,origin,28,51),
            'nwm':validate_member_matrix(nwm,origin,8,7),
            'covariates':validate_covariate_members(cov_members,origin),
            'native_daily_agreement':independently_check_native_daily(native,cov_members,origin)}
    verification_component=history_meta['components']['gauge_verification']
    verification_path=Path(verification_component['path'])
    if sha256(verification_path)!=verification_component['sha256']:
        raise ValueError('Verification observations changed')
    obs=pd.read_csv(verification_path)
    obs=obs.loc[obs['date'].isin(expected_dates(origin,28)),['date','value']].rename(columns={'value':'discharge_cms'})
    if (obs['date'].tolist()!=expected_dates(origin,28)
            or not np.isfinite(obs['discharge_cms']).all() or (obs['discharge_cms']<0).any()):
        raise ValueError('Incomplete verification observations')
    # No partial origin directory is published if any check or write fails.
    temp=Path(tempfile.mkdtemp(prefix=f'.origin={origin}.',dir=output))
    try:
        for name in ['inputs','verification','provenance']:(temp/name).mkdir()
        raw=history[['date','usgs_cms','glofas_cms','nws_cms']].rename(columns={'date':'Date','usgs_cms':'USGS','glofas_cms':'GloFAS','nws_cms':'NWS'})
        raw.to_csv(temp/'inputs/retros_raw_cms.csv',index=False)
        log=raw.copy()
        log[['USGS','GloFAS','NWS']]=np.log1p(log[['USGS','GloFAS','NWS']])
        log.to_csv(temp/'inputs/retros_log1p_cms.csv',index=False)
        history[['date','ppt_mm','soil_m3_m3']].to_csv(temp/'inputs/covariates_history.csv',index=False)
        shutil.copyfile(glofas_file,temp/'inputs/glofas_members.csv')
        shutil.copyfile(nwm_file,temp/'inputs/nws_members.csv')
        shutil.copyfile(gf_folder/'daily_members.csv',temp/'inputs/covariates_forecast_members.csv')
        means=cov_members.groupby('target_date',sort=True)[['precip_mm','soil_m3_m3']].mean().reset_index().rename(columns={'target_date':'date','precip_mm':'ppt_mm'})
        means.to_csv(temp/'inputs/covariates_forecast_mean.csv',index=False)
        obs.to_csv(temp/'verification/usgs_daily.csv',index=False)
        history[['date']+[c for c in history if c.endswith('_source_id')]].to_csv(temp/'provenance/history_source_lineage.csv',index=False)
        # Preserve complete component provenance, including issue/version exceptions.
        nwm_component=history_meta['components'][hist_entry['policies'][PRIMARY_POLICY]['nwm_component']]
        lineage=pd.read_csv(nwm_component['path'])
        lineage.loc[lineage['date'].between('2010-01-01',origin)].to_csv(temp/'provenance/nwm_history_details.csv',index=False)
        files={str(path.relative_to(temp)):{'sha256':sha256(path),'bytes':path.stat().st_size}
               for path in sorted(temp.rglob('*')) if path.is_file()}
        manifest={'schema_version':1,'kind':'origin_study_data_bundle','origin':origin,'status':'data_qualified',
            'created_utc':datetime.now(timezone.utc).isoformat(),'study_role':item,
            'configuration':{'path':str(Path(config_path).resolve()),'sha256':sha256(config_path)},
            'site':config['site'],'model_fitting_authorized':False,'reference_replacement_authorized':False,
            'history':{'start':'2010-01-01','end':origin,'rows':len(history),'policy':PRIMARY_POLICY,
                       'full_history_support':hist_entry['policies'][PRIMARY_POLICY]['complete_since_requested_start'],
                       'assets':{'path':str(Path(history_manifest).resolve()),'sha256':sha256(history_manifest)}},
            'sources':{'glofas':file_identity(glofas_file),
                       'nwm':file_identity(Path(nwm_root)/'manifest.json'),
                       'gefs':file_identity(gf_folder/'manifest.json')},
            'operational_version_labels':{'expected_by_documented_chronology':expected_operational_versions(origin),
                'native_file_version_certified':False,
                'qualification_limit':'Labels follow documented operational chronology; cached discharge matrices do not independently certify retrieval versions or historical release availability.',
                'project_chronology_reference':{'path':str(REPO/'repro/tools/cutoff_version_pairing.py'),
                                                'sha256':sha256(REPO/'repro/tools/cutoff_version_pairing.py')}},
            'storage_scales':{'retros_raw_cms':'raw_cms','retros_log1p_cms':'log1p_cms','glofas_members':'raw_cms','nws_members':'raw_cms','ppt':'mm/day','soil':'m3/m3'},
            'source_calendar_conventions':{'forecast_targets':'UTC calendar day labelled by interval start','historical_observations':'source-reported daily dates; not relabelled as hourly UTC observations'},
            'base_forecast_covariate_summary':'arithmetic_mean_over_31_GEFS_members; members retained for later specification decisions',
            'soil_products':{'history':'ERA5-Land top layer, source depth retained in asset metadata','forecast':'GEFS SOILW0-0.1m; common units do not imply identical depth'},
            'parameter_selection_status':'pending_separate_protocol','model_specific_transform_status':'pending; no inner logarithm or zero floor applied',
            'checks':checks,'files':files}
        atomic_json(temp/'bundle_manifest.json',manifest)
        verify_bundle(temp)
        os.replace(temp,destination)
    except BaseException:
        shutil.rmtree(temp)
        raise
    return {'origin':origin,'status':'data_qualified','path':str(destination),'reused':False}


def verify_bundle(root):
    root=Path(root)
    manifest=read_json(root/'bundle_manifest.json')
    if (manifest.get('kind')!='origin_study_data_bundle' or manifest.get('status')!='data_qualified'
            or manifest.get('model_fitting_authorized') is not False
            or manifest.get('reference_replacement_authorized') is not False):
        raise ValueError('Unknown or executable bundle')
    expected=set(manifest['files'])|{'bundle_manifest.json'}
    actual={str(p.relative_to(root)) for p in root.rglob('*') if p.is_file()}
    if expected!=actual or any(p.is_symlink() for p in root.rglob('*')):
        raise ValueError('Unknown, missing or symlinked bundle member')
    for name,record in manifest['files'].items():
        if Path(name).is_absolute() or '..' in Path(name).parts:
            raise ValueError('Unsafe bundle member')
        path=root/name
        if sha256(path)!=record['sha256'] or path.stat().st_size!=record['bytes']:
            raise ValueError(f'Bundle file changed: {name}')
    external_checks=verify_external_sources(manifest)
    origin=manifest['origin']
    raw=pd.read_csv(root/'inputs/retros_raw_cms.csv')
    log=pd.read_csv(root/'inputs/retros_log1p_cms.csv')
    wanted=pd.date_range(manifest['history']['start'],origin).strftime('%Y-%m-%d').tolist()
    if raw['Date'].tolist()!=wanted or log['Date'].tolist()!=wanted:
        raise ValueError('Historical date gap or post-origin row')
    values=raw[['USGS','GloFAS','NWS']].to_numpy(dtype=float)
    if not np.isfinite(values).all() or (values<0).any():
        raise ValueError('Invalid historical flow')
    if not np.allclose(np.log1p(values),log[['USGS','GloFAS','NWS']].to_numpy(),atol=1e-12,rtol=1e-12):
        raise ValueError('Declared log1p view disagrees with raw history')
    validate_member_matrix(pd.read_csv(root/'inputs/glofas_members.csv'),origin,28,51)
    validate_member_matrix(pd.read_csv(root/'inputs/nws_members.csv'),origin,8,7)
    cov_members=pd.read_csv(root/'inputs/covariates_forecast_members.csv')
    validate_covariate_members(cov_members,origin)
    means=pd.read_csv(root/'inputs/covariates_forecast_mean.csv')
    if means['date'].tolist()!=expected_dates(origin,28):
        raise ValueError('Forecast covariate mean dates differ')
    expected_means=np.asarray([[math.fsum(group[column])/31 for column in ['precip_mm','soil_m3_m3']]
                              for _,group in cov_members.groupby('target_date',sort=True)])
    if not np.allclose(means[['ppt_mm','soil_m3_m3']].to_numpy(dtype=float),expected_means,atol=1e-12,rtol=1e-12):
        raise ValueError('Saved forecast covariate means disagree with all 31 members')
    gefs_source=manifest['sources']['gefs']
    source_manifest=Path(gefs_source['path'])
    if sha256(source_manifest)!=gefs_source['sha256']:
        raise ValueError('GEFS source manifest changed')
    native_folder,_=checked_stage_files(source_manifest.parent.parent,origin,['daily_members.csv','native_points.csv'])
    native_check=independently_check_native_daily(pd.read_csv(native_folder/'native_points.csv'),cov_members,origin)
    history_cov=pd.read_csv(root/'inputs/covariates_history.csv')
    if history_cov['date'].tolist()!=wanted:
        raise ValueError('Historical covariate endpoint mismatch')
    history_values=history_cov[['ppt_mm','soil_m3_m3']].to_numpy(dtype=float)
    if not np.isfinite(history_values).all() or (history_values<0).any() or (history_values[:,1]>1).any():
        raise ValueError('Invalid historical physical covariate value')
    verify=pd.read_csv(root/'verification/usgs_daily.csv')
    if (verify['date'].tolist()!=expected_dates(origin,28)
            or not np.isfinite(verify['discharge_cms']).all() or (verify['discharge_cms']<0).any()):
        raise ValueError('Verification observations misplaced')
    return {'verified_files':len(manifest['files']),'history_rows':len(raw),
            'independently_checked_native_member_days':native_check['checked_member_days'],
            'external_source_identities_verified':external_checks['runtime_source_identities_verified'],
            'model_fitting_authorized':False,'reference_replacement_authorized':False}


def prepare_assembly_output(output,config_path,config):
    """Allow a fresh stage or an exact resume, never another stage's directory."""
    marker=output/'assembly_stage.json'
    identity={'kind':'origin_study_data_assembly','configuration_sha256':sha256(config_path),
              'algorithm_sha256':sha256(__file__)}
    if output.exists() and any(output.iterdir()):
        if not marker.is_file() or read_json(marker)!=identity:
            raise ValueError('Refusing nonempty foreign or changed assembly output')
        allowed={'assembly_stage.json','configuration.json','summary.json'}|{f"origin={item['date']}" for item in config['origins']}
        if any(child.name not in allowed or child.is_symlink() for child in output.iterdir()):
            raise ValueError('Unknown or symlinked assembly output member')
        if not (output/'configuration.json').is_file() or (output/'configuration.json').read_bytes()!=config_path.read_bytes():
            raise ValueError('Assembly configuration changed')
    else:
        output.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(config_path,output/'configuration.json')
        atomic_json(marker,identity)


def assemble(args):
    config=load_configuration(args.config)
    output=check_output(args.output_root)
    prepare_assembly_output(output,args.config,config)
    frozen=output/'configuration.json'
    if frozen.exists() and frozen.read_bytes()!=args.config.read_bytes():
        raise ValueError('Assembly configuration changed; use a new output directory')
    if not frozen.exists():
        shutil.copyfile(args.config,frozen)
    rows=[]
    for item in config['origins']:
        origin=item['date']
        gefs_root=args.gefs_reused_root if item['original_case'] else args.gefs_new_root
        try:
            result=create_bundle(args.config,config,item,args.history_manifest,args.nwm_root,gefs_root,output)
        except (FileNotFoundError,KeyError,ValueError,RuntimeError) as exc:
            result={'origin':origin,'status':'not_qualified','reason':f'{type(exc).__name__}: {exc}'}
        rows.append(result)
    summary={'scope':'data_only','origins':rows,'qualified':sum(r['status']=='data_qualified' for r in rows),
             'expected':28,'complete':all(r['status']=='data_qualified' for r in rows),
             'model_fitting_authorized':False,'configuration_sha256':sha256(frozen)}
    atomic_json(output/'summary.json',summary)
    return summary


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='command',required=True)
    a=sub.add_parser('assemble')
    a.add_argument('--config',required=True,type=Path)
    a.add_argument('--history-manifest',required=True,type=Path)
    a.add_argument('--nwm-root',required=True,type=Path)
    a.add_argument('--gefs-new-root',required=True,type=Path)
    a.add_argument('--gefs-reused-root',required=True,type=Path)
    a.add_argument('--output-root',required=True,type=Path)
    v=sub.add_parser('verify')
    v.add_argument('--bundle-root',required=True,type=Path)
    args=parser.parse_args()
    if args.command=='assemble':
        result=assemble(args)
        print(json.dumps({'qualified':result['qualified'],'expected':28,'complete':result['complete'],'model_fitting_authorized':False}))
        if not result['complete']:
            raise SystemExit(2)
    else:
        print(json.dumps(verify_bundle(args.bundle_root),sort_keys=True))


if __name__=='__main__':
    main()
