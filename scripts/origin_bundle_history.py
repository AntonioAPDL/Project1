#!/usr/bin/env python3
"""Prepare shared historical assets without fitting or changing reference inputs.

The user-selected ``version_matched_synthetic`` recipe retains the origin's NWM
retrospective and fills later dates with actual previous-day issued forecasts,
labelling operational versions even where they differ from the origin version.
``long_history_base`` and the earlier audit's ``documented_matching`` are retained
only as nonprimary comparisons. No recipe silently recreates the selected-run
overlays found in the original five bundles.

Daily components are stored once. Origin records are bounded slices; callers
must use :func:`read_origin_history`, which never returns post-origin rows.
This module records the policy selected by the user; it never authorizes fitting.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import tempfile
import zipfile
from pathlib import Path
from typing import Any, Iterable

import numpy as np
import pandas as pd
import yaml

DEFAULT_CANONICAL_ROOT = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/multimodel_v8_he2_publication_shared_inputs_20260510')
RECOVERY_ROOT = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/data_recovery/site=11160500/recovery_run=site11160500_recovery_20260406T185022Z')
DEFAULT_NWM_V20 = RECOVERY_ROOT / 'family=nwm_retrospective/full_runs/source_native_tranche1_20260406T194500Z/nwm_v20_campaign_source_native_tranche1_20260406T194500Z/point_series/v20_full_daily.csv'
SOIL_DEFINITION_SCRIPT = Path('/data/muscat_data/jaguir26/antonio-aguirre.github.io/scripts/build_era5_soil_moisture_point_series.py')
ORIGINAL_DATES = ('2021-01-23', '2021-11-12', '2021-12-21', '2022-05-11', '2022-12-25')
PRIMARY_POLICY = 'version_matched_synthetic'
POLICIES = (PRIMARY_POLICY, 'long_history_base', 'documented_matching')
START = '1987-05-29'
VALIDATION_START = '2010-01-01'
# Explicit user approval in this campaign: the previous-day issue is absent.
# This is the only permitted earlier-issue substitution, not a general fallback.
APPROVED_ISSUE_EXCEPTIONS = {'2019-03-11': '2019-03-09'}


def fingerprint(path: str | Path) -> dict[str, Any]:
    path = Path(path).resolve(strict=True)
    digest = hashlib.sha256()
    with path.open('rb') as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b''):
            digest.update(block)
    return {'path': str(path), 'bytes': path.stat().st_size, 'sha256': digest.hexdigest()}


def _json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True, allow_nan=False) + '\n')


def normalize_daily(frame: pd.DataFrame, value: str, source_id: str,
                    date_column: str = 'date') -> pd.DataFrame:
    """Reject duplicate, non-daily, negative or nonfinite observations."""
    out = frame.copy()
    parsed = pd.to_datetime(out[date_column], errors='raise')
    if parsed.isna().any() or not parsed.eq(parsed.dt.normalize()).all():
        raise ValueError(f'{source_id}: expected nonmissing calendar dates')
    out['date'] = parsed.dt.strftime('%Y-%m-%d')
    if out['date'].duplicated().any():
        raise ValueError(f'{source_id}: duplicate dates')
    out['value'] = pd.to_numeric(out[value], errors='raise').astype(float)
    if not np.isfinite(out['value']).all() or (out['value'] < 0).any():
        raise ValueError(f'{source_id}: negative or nonfinite values')
    out['source_id'] = source_id
    return out.sort_values('date').reset_index(drop=True)


def _load_daily(path: Path, value: str, source_id: str,
                date_column: str = 'date') -> pd.DataFrame:
    return normalize_daily(pd.read_csv(path), value, source_id, date_column)


def load_issue_exception_approvals(path: str | Path | None = None) -> dict[str, dict[str, Any]]:
    """Read explicit approvals; neither pending records nor implicit fallbacks count."""
    approved = {target: {'issue_date': issue, 'cycle_hour_utc': None,
        'approval_status': 'approved',
        'approval_reference': 'Explicit user approval in this campaign for the 2019-03-11 target only'}
        for target, issue in APPROVED_ISSUE_EXCEPTIONS.items()}
    if path is None:
        return approved
    payload = json.loads(Path(path).read_text())
    records = payload.get('exceptions', payload)
    if not isinstance(records, dict):
        raise ValueError('historical issue approvals must be an ISO-target mapping')
    for target, record in records.items():
        if not isinstance(record, dict):
            raise ValueError('historical issue approval must record issue, cycle and approval evidence')
        if record.get('approval_status') != 'approved' or not str(record.get('approval_reference', '')).strip():
            raise ValueError(f'exception has no explicit approval evidence: {target}')
        target_date = pd.Timestamp(target)
        issue_date = pd.Timestamp(record['issue_date'])
        if target_date.strftime('%Y-%m-%d') != target or issue_date.strftime('%Y-%m-%d') != record['issue_date']:
            raise ValueError('historical exception dates must be ISO calendar dates')
        if issue_date >= target_date:
            raise ValueError('historical exception cannot use a same-day or later issue')
        cycle = record.get('cycle_hour_utc')
        if isinstance(cycle, bool) or cycle not in (0, 6, 12, 18):
            raise ValueError(f'exception must declare a supported UTC cycle: {target}')
        approved[target] = {**record, 'cycle_hour_utc': int(cycle)}
    return approved


def _recorded_source_cycles(record: pd.Series) -> set[int]:
    value = record.get('source_issue_hours_utc', record.get('cycle_hour_utc'))
    if value is None or (isinstance(value, float) and np.isnan(value)):
        raise ValueError('approved issue exception lacks source cycle provenance')
    fields = re.findall(r'\d+(?:\.0+)?', str(value))
    if not fields:
        raise ValueError('approved issue exception has invalid source cycle provenance')
    return {int(float(field)) for field in fields}


def _validate_synthetic_issues(frame: pd.DataFrame,
                               approvals: dict[str, dict[str, Any]] | None = None) -> pd.DataFrame:
    out = frame.copy()
    issued = pd.to_datetime(out['issue_date'], errors='raise')
    target = pd.to_datetime(out['date'], errors='raise')
    previous_day = (issued + pd.Timedelta(days=1)).eq(target)
    exception = pd.Series(False, index=out.index)
    approvals = approvals if approvals is not None else load_issue_exception_approvals()
    references = pd.Series('', index=out.index, dtype=object)
    approved_cycles = pd.Series(np.nan, index=out.index, dtype=float)
    for date, approval in approvals.items():
        selected = out['date'].eq(date) & out['issue_date'].eq(approval['issue_date'])
        cycle = approval.get('cycle_hour_utc')
        if cycle is not None:
            for _, row in out.loc[selected].iterrows():
                if _recorded_source_cycles(row) != {cycle}:
                    raise ValueError(f'issue exception source cycle differs from approval: {date}')
        exception |= selected
        references.loc[selected] = approval['approval_reference']
        if cycle is not None:
            approved_cycles.loc[selected] = cycle
    if not (previous_day | exception).all():
        raise ValueError('synthetic NWM history must use previous-day issues except the explicitly approved date')
    out['issue_lead_days'] = (target - issued).dt.days
    out['approved_earlier_issue_exception'] = exception
    out['issue_exception_approval_reference'] = references
    out['issue_exception_approved_cycle_hour_utc'] = approved_cycles
    return out


def compose_nwm_history(v20: pd.DataFrame, v21: pd.DataFrame, v30: pd.DataFrame,
                        synthetic: pd.DataFrame | None, *, policy: str,
                        forecast_version: str, end_date: str,
                        issue_exception_approvals: dict[str, dict[str, Any]] | None = None) -> pd.DataFrame:
    """Apply documented date intervals; missing synthetic days remain missing."""
    if policy == PRIMARY_POLICY:
        if forecast_version not in ('2.0', '2.1'):
            raise ValueError(f'unsupported NWM forecast version: {forecast_version}')
        primary = v20 if forecast_version == '2.0' else v21
        parts = [primary]
        if synthetic is not None:
            # Use the available operational version on that historical issue,
            # not a reissued or later-version forecast for the same target day.
            s = synthetic[synthetic['date'] > primary['date'].max()].copy()
            s = _validate_synthetic_issues(s, issue_exception_approvals)
            s['matches_origin_forecast_version'] = s['forecast_version'].astype(str).eq(forecast_version)
            parts.append(s)
        out = pd.concat(parts, ignore_index=True)
    elif policy == 'long_history_base':
        last_primary = v21['date'].max()
        out = pd.concat([v21, v30[v30['date'] > last_primary]], ignore_index=True)
    elif policy == 'documented_matching':
        if forecast_version == '2.0':
            primary, gap, first_synthetic = v20, v21, '2019-11-06'
        elif forecast_version == '2.1':
            primary, gap, first_synthetic = v21, v30, '2021-04-21'
        else:
            raise ValueError(f'unsupported NWM forecast version: {forecast_version}')
        last_primary = primary['date'].max()
        parts = [primary, gap[(gap['date'] > last_primary) & (gap['date'] < first_synthetic)]]
        if synthetic is not None:
            s = synthetic[(synthetic['forecast_version'].astype(str) == forecast_version)
                          & (synthetic['date'] >= first_synthetic)].copy()
            # A day-d value must be based on the previous issue, not a later issue.
            s = _validate_synthetic_issues(s, issue_exception_approvals)
            parts.append(s)
        out = pd.concat(parts, ignore_index=True)
    else:
        raise ValueError(f'unknown history policy: {policy}')
    out = out.loc[out['date'] <= end_date].sort_values('date').reset_index(drop=True)
    if out['date'].duplicated().any():
        raise ValueError('historical recipe produced overlapping sources')
    return out


def coverage(frame: pd.DataFrame, start: str, end: str) -> dict[str, Any]:
    expected = pd.date_range(start, end, freq='D').strftime('%Y-%m-%d')
    actual = frame.loc[frame['date'].between(start, end), 'date']
    missing = expected.difference(actual)
    return {'start_date': start, 'end_date': end, 'expected_rows': len(expected),
            'present_rows': len(actual), 'missing_count': len(missing),
            'missing_dates': list(missing), 'complete': len(missing) == 0}


def _extend_glofas(seed: pd.DataFrame, meta: dict[str, Any], required_end: str
                   ) -> tuple[pd.DataFrame, list[dict[str, Any]]]:
    """Decode only required local ZIP months using the original pinned cell."""
    if seed['date'].max() >= required_end:
        return seed, []
    import xarray as xr

    first_month = pd.Timestamp(seed['date'].max()).to_period('M')
    last_month = pd.Timestamp(required_end).to_period('M')
    tables, sources = [], []
    for month in pd.period_range(first_month, last_month, freq='M'):
        directory = Path(meta['campaign_root']) / f'year={month.year}' / f'month={month.month:02d}'
        shards = sorted(directory.glob('*.zip'))
        if len(shards) != 1:
            raise ValueError(f'expected one historical ZIP shard, found {len(shards)}: {directory}')
        shard = shards[0]
        sources.append(fingerprint(shard))
        with zipfile.ZipFile(shard) as archive, tempfile.TemporaryDirectory() as temporary:
            names = [n for n in archive.namelist() if n.lower().endswith(('.grib', '.grib2'))]
            if len(names) != 1:
                raise ValueError(f'expected one GRIB member: {shard}')
            # Read the chosen member to a fixed local filename; no ZIP path extraction.
            extracted = Path(temporary) / 'data.grib'
            extracted.write_bytes(archive.read(names[0]))
            with xr.open_dataset(extracted, engine='cfgrib', backend_kwargs={'indexpath': ''}) as ds:
                variable = str(meta.get('variable', 'dis24'))
                da = ds[variable]
                li, lj = int(meta['cell_lat_index']), int(meta['cell_lon_index'])
                if not np.isclose(float(da.latitude[li]), float(meta['cell_lat']), atol=1e-10, rtol=0):
                    raise ValueError(f'GloFAS latitude changed: {shard}')
                if not np.isclose(float(da.longitude[lj]), float(meta['cell_lon_raw']), atol=1e-10, rtol=0):
                    raise ValueError(f'GloFAS longitude changed: {shard}')
                dates = pd.to_datetime(np.atleast_1d(da['time'].values))
                values = np.atleast_1d(da.isel(latitude=li, longitude=lj).values)
                frame = pd.DataFrame({'date': dates, 'discharge_cms': values, 'source_zip': str(shard)})
                tables.append(normalize_daily(frame, 'discharge_cms', str(seed['source_id'].iloc[0])))
    extension = pd.concat(tables, ignore_index=True)
    common = seed.merge(extension, on='date', suffixes=('_old', '_new'))
    if not np.allclose(common['value_old'], common['value_new'], atol=1e-12, rtol=0):
        raise ValueError('extended GloFAS values disagree with existing point extraction')
    out = pd.concat([seed, extension[extension['date'] > seed['date'].max()]], ignore_index=True)
    return out.loc[out['date'] <= required_end].reset_index(drop=True), sources


def _component(root: Path, name: str, frame: pd.DataFrame,
               units: str, sources: Iterable[dict[str, Any]]) -> dict[str, Any]:
    path = root / 'components' / f'{name}.csv'
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(path, index=False)
    return {**fingerprint(path), 'rows': len(frame), 'start_date': str(frame['date'].min()),
            'end_date': str(frame['date'].max()), 'units': units,
            'storage_scale': 'raw', 'sources': list(sources)}


def _audit_reference(root: Path, origin: str, sources: dict[str, pd.DataFrame],
                     out_root: Path) -> dict[str, Any]:
    bundle = root / 'stable_inputs/site=11160500' / f'cutoff_date={origin}' / 'run_id=20260510_publication_shared_r01'
    metadata = yaml.safe_load((bundle / 'meta.yaml').read_text())
    original = pd.read_csv(bundle / 'retros.csv').set_index('Date')
    report: dict[str, Any] = {'origin': origin, 'reference_retros': fingerprint(bundle / 'retros.csv'),
        'reference_metadata': fingerprint(bundle / 'meta.yaml'),
        'reference_lineage': fingerprint(bundle / 'retros_source_lineage.csv'),
        'selected_window_splice': metadata.get('histfix', {}).get('selected_window_splice'),
        'baseline_is_exact_reference': False, 'columns': {}}
    for column, source in sources.items():
        values = source.set_index('date')['value'].reindex(original.index)
        comparison = np.log1p(values)
        delta = (original[column] - comparison).abs()
        changed = delta > 1e-12
        dates = list(original.index[changed])
        report['columns'][column] = {'different_rows_at_1e_12': int(changed.sum()),
            'missing_base_rows': int(values.isna().sum()),
            'max_abs_log1p_difference': float(delta.max()),
            'first_difference': min(dates) if dates else None, 'last_difference': max(dates) if dates else None}
    report['baseline_is_exact_reference'] = all(
        x['different_rows_at_1e_12'] == 0 and x['missing_base_rows'] == 0 for x in report['columns'].values())
    # Preserve byte-identical snapshots for reproducibility; no new policy is inferred from them.
    preserved = out_root / 'original_reference_snapshots' / origin
    preserved.mkdir(parents=True)
    for filename in ('retros.csv', 'retros_source_lineage.csv', 'meta.yaml'):
        target = preserved / filename
        target.write_bytes((bundle / filename).read_bytes())
    report['preserved_retros'] = fingerprint(preserved / 'retros.csv')
    if report['preserved_retros']['sha256'] != report['reference_retros']['sha256']:
        raise RuntimeError('reference snapshot byte preservation failed')
    return report


def build_history_assets(output_root: str | Path, origins: Iterable[str], *,
                         canonical_root: str | Path = DEFAULT_CANONICAL_ROOT,
                         nwm_v20_csv: str | Path = DEFAULT_NWM_V20,
                         nwm_synthetic_csv: str | Path | None = None,
                         issue_exception_ledger: str | Path | None = None,
                         data_start: str = START,
                         audit_originals: bool = True) -> dict[str, Any]:
    """Write a new immutable campaign with the user-selected matching policy."""
    root, canonical = Path(output_root).resolve(), Path(canonical_root).resolve()
    if root.exists():
        raise FileExistsError(f'refusing existing historical asset directory: {root}')
    origins = sorted(set(pd.Timestamp(d).strftime('%Y-%m-%d') for d in origins))
    if not origins or origins[0] < '2021-01-01' or origins[-1] > '2022-12-25':
        raise ValueError('this qualified history recipe covers origins in 2021 through 2022-12-25')
    source_dir = canonical / 'source_series'
    first_meta = yaml.safe_load((canonical / 'stable_inputs/site=11160500/cutoff_date=2021-01-23/run_id=20260510_publication_shared_r01/meta.yaml').read_text())
    gauge_path = Path(first_meta['histfix']['usgs_daily_source_path'])
    source_paths = {'gauge': gauge_path, 'nwm_v20': Path(nwm_v20_csv),
        'nwm_v21': source_dir / 'nws_retro_v21_daily.csv', 'nwm_v30': source_dir / 'nws_retro_v30_daily.csv',
        'ppt': canonical / 'supporting_inputs/covariates/cov_03_PPT.csv',
        'soil': canonical / 'supporting_inputs/covariates/cov_04_SOIL.csv'}
    if nwm_synthetic_csv is not None:
        source_paths['nwm_synthetic'] = Path(nwm_synthetic_csv)
    approvals = load_issue_exception_approvals(issue_exception_ledger)
    if issue_exception_ledger is not None:
        source_paths['issue_exception_ledger'] = Path(issue_exception_ledger)
    frozen = {key: fingerprint(path) for key, path in source_paths.items()}
    soil_definition = None
    if canonical == DEFAULT_CANONICAL_ROOT and SOIL_DEFINITION_SCRIPT.exists():
        frozen['soil_definition_script'] = fingerprint(SOIL_DEFINITION_SCRIPT)
        soil_definition = {'dataset': 'ERA5-Land', 'variable': 'swvl1',
            'layer': 'ERA5-Land soil-water layer 1; a different depth definition from GEFS 0-0.1 m',
            'spatial_selection': 'nearest point to site coordinates',
            'temporal_aggregation': 'mean of hourly soil-water fractions within the source calendar date',
            'definition_evidence': frozen['soil_definition_script'],
            'historical_source_identity': 'established canonical copied daily series; generation script documents intended product definition, not a re-creation of every historical source byte'}
    v20_aggregation = 'unqualified: original recovered v2.0 daily values use inverse mean(log(log1p(cms)))'
    for suffix in ('.metadata.json', '.meta.json'):
        v20_meta_path = Path(nwm_v20_csv).with_suffix(suffix)
        if v20_meta_path.exists():
            frozen['nwm_v20_metadata'] = fingerprint(v20_meta_path)
            v20_aggregation = str(json.loads(v20_meta_path.read_text()).get('aggregation_scale', 'unknown'))
            break
    end = origins[-1]
    verification_end = (pd.Timestamp(end) + pd.Timedelta(days=28)).strftime('%Y-%m-%d')
    gauge = _load_daily(gauge_path, 'discharge_cms', 'usgs_daily_flow')
    v20 = _load_daily(Path(nwm_v20_csv), 'streamflow_cms', 'nws_retro_v20')
    v21 = _load_daily(source_paths['nwm_v21'], 'discharge_cms', 'nws_retro_v21')
    v30 = _load_daily(source_paths['nwm_v30'], 'discharge_cms', 'nws_retro_v30')
    synthetic = None
    if nwm_synthetic_csv is not None:
        synthetic = pd.read_csv(nwm_synthetic_csv, dtype={'forecast_version': str})
        if {'date', 'discharge_cms', 'issue_date', 'forecast_version'} - set(synthetic):
            raise ValueError('synthetic history lacks required provenance columns')
        # Missing extraction rows remain gaps, not implicit substitutions.
        if 'status' in synthetic:
            synthetic = synthetic.loc[synthetic['status'].eq('complete')].copy()
        source_ids = synthetic.set_index('date')['source_id'].to_dict() if 'source_id' in synthetic else {}
        synthetic = normalize_daily(synthetic, 'discharge_cms', 'nws_synthetic_one_day')
        if source_ids:
            synthetic['source_id'] = synthetic['date'].map(source_ids)
        for suffix in ('.meta.json', '.metadata.json'):
            meta_path = Path(nwm_synthetic_csv).with_suffix(suffix)
            if meta_path.exists():
                frozen['nwm_synthetic_metadata'] = fingerprint(meta_path)
                declared_ledger = json.loads(meta_path.read_text()).get('issue_exception_ledger')
                if declared_ledger is not None:
                    if issue_exception_ledger is None:
                        raise ValueError('NWM synthetic source declares an approval ledger; explicitly supply that ledger')
                    if declared_ledger.get('sha256') != frozen['issue_exception_ledger']['sha256']:
                        raise ValueError('NWM synthetic source and historical builder approval-ledger hashes differ')
                break
    ppt = _load_daily(source_paths['ppt'], 'PRCP_mm', 'prism_ppt', 'Date')
    soil = _load_daily(source_paths['soil'], 'Daily_Avg_Soil_Moisture', 'era5_land_soil', 'Date')
    glofas: dict[str, pd.DataFrame] = {}
    glofas_sources: dict[str, list[dict[str, Any]]] = {}
    # Validate and extend before creating outputs, so source failures leave no partial directory.
    for key, stem in [('v21', 'hist_v21_htessel_cons'), ('v31', 'hist_v31_lisflood_cons')]:
        eligible = [d for d in origins if (d < '2021-05-26') == (key == 'v21')]
        if not eligible:
            continue
        path = source_dir / f'{stem}_point.csv'
        meta_path = source_dir / f'{stem}_point.meta.json'
        meta = json.loads(meta_path.read_text())
        frozen[f'glofas_{key}'] = fingerprint(path)
        frozen[f'glofas_{key}_metadata'] = fingerprint(meta_path)
        frame = _load_daily(path, 'discharge_cms', f'glofas_{stem}')
        frame, extended_sources = _extend_glofas(frame, meta, max(eligible))
        glofas[key] = frame
        glofas_sources[key] = [frozen[f'glofas_{key}'], frozen[f'glofas_{key}_metadata'], *extended_sources]

    root.mkdir(parents=True)
    manifest: dict[str, Any] = {'schema_version': 1, 'selected_history_policy': PRIMARY_POLICY,
        'model_fitting_authorized': False, 'original_inputs_modified': False,
        'data_start': data_start, 'validation_start': VALIDATION_START,
        'components': {}, 'origins': {}, 'source_fingerprints': frozen,
        'policies': {
            PRIMARY_POLICY: 'User-selected: NWM origin-version retrospective, followed by actual prior-day operational forecasts; actual issue versions retained. Earlier issues require explicitly supplied approval records and matching cycles; the 2019-03-11/2019-03-09 approval is retained for compatibility.',
            'long_history_base': 'NWM v2.1 through 2020-12-31, v3.0 thereafter; no selected-fit overlay.',
            'documented_matching': 'Audit 9.3: NWM same-version retrospective, declared next-version gap, same-version previous-day forecast mean; v2.0 has no pre-1993 history.'},
        'historical_daily_aggregation': {
            'usgs': 'published daily mean in physical discharge units',
            'glofas': 'source dis24 point series',
            'nwm_v20': v20_aggregation,
            'nwm_v21': 'arithmetic mean of native physical hourly flows',
            'nwm_v30': 'arithmetic mean of native physical hourly flows',
            'synthetic_nwm': 'see preserved extraction metadata; raw storage alone does not define daily averaging'},
        'primary_v20_daily_mean_qualified': v20_aggregation == 'raw_cms',
        'approved_historical_issue_exceptions': {target: record['issue_date'] for target, record in approvals.items()},
        'historical_issue_exception_approvals': approvals,
        'historical_issue_exception_ledger': frozen.get('issue_exception_ledger'),
        'qualification_limits': [
            'A prepared historical asset is not authorization for fitting.',
            'Historical source availability today is not a certificate of historical publication vintage.',
            'GloFAS historical family mapping is not numerical equivalence of forecast and retrospective models.',
            'Original selected-run overlays differ from base recipes and are preserved separately.',
            'Soil historical depth semantics must be reconciled with the chosen GEFS soil layer.',
            'No positivity repair, covariate standardization, variable selection, or internal log transformation is applied.']}
    comp = manifest['components']
    def bounded(frame: pd.DataFrame, stop: str = end) -> pd.DataFrame:
        return frame.loc[frame['date'].between(data_start, stop)].reset_index(drop=True)
    comp['gauge'] = _component(root, 'gauge', bounded(gauge), 'm3/s', [frozen['gauge']])
    # Verification is physically separate and omitted by read_origin_history.
    comp['gauge_verification'] = _component(root, 'gauge_verification',
        gauge.loc[gauge['date'].between(origins[0], verification_end)].reset_index(drop=True),
        'm3/s', [frozen['gauge']])
    comp['ppt'] = _component(root, 'ppt', bounded(ppt), 'mm/day', [frozen['ppt']])
    comp['soil'] = _component(root, 'soil', bounded(soil), 'm3/m3', [frozen['soil']])
    if soil_definition is not None:
        comp['soil']['product_definition'] = soil_definition
    for key, frame in glofas.items():
        comp[f'glofas_{key}'] = _component(root, f'glofas_{key}', bounded(frame), 'm3/s', glofas_sources[key])
    nwm_tables = {}
    for policy, version in [(PRIMARY_POLICY, '2.0'), (PRIMARY_POLICY, '2.1'),
                            ('long_history_base', '2.1'), ('documented_matching', '2.0'), ('documented_matching', '2.1')]:
        key = f'nwm_{policy}_v{version.replace(".", "")}'
        frame = compose_nwm_history(v20, v21, v30, synthetic, policy=policy, forecast_version=version,
            end_date=end, issue_exception_approvals=approvals)
        nwm_tables[key] = bounded(frame)
        ids = ['nwm_v21', 'nwm_v30'] if policy == 'long_history_base' else ['nwm_v20', 'nwm_v21', 'nwm_v30']
        if 'nwm_v20' in ids and 'nwm_v20_metadata' in frozen:
            ids.append('nwm_v20_metadata')
        if policy != 'long_history_base' and 'nwm_synthetic' in frozen:
            ids.append('nwm_synthetic')
            if 'issue_exception_ledger' in frozen:
                ids.append('issue_exception_ledger')
            if 'nwm_synthetic_metadata' in frozen:
                ids.append('nwm_synthetic_metadata')
        comp[key] = _component(root, key, bounded(frame), 'm3/s', [frozen[k] for k in ids])
    for origin in origins:
        gl = 'v21' if origin < '2021-05-26' else 'v31'
        nw = '20' if origin < '2021-04-20' else '21'
        entry: dict[str, Any] = {'origin': origin, 'historical_end_date': origin,
            'glofas_component': f'glofas_{gl}', 'gauge_component': 'gauge',
            'covariate_components': ['ppt', 'soil'], 'policies': {},
            'verification': {'component': 'gauge_verification',
                'start_date': (pd.Timestamp(origin) + pd.Timedelta(days=1)).strftime('%Y-%m-%d'),
                'end_date': (pd.Timestamp(origin) + pd.Timedelta(days=28)).strftime('%Y-%m-%d')}}
        for policy in POLICIES:
            nwm_key = 'nwm_long_history_base_v21' if policy == 'long_history_base' else f'nwm_{policy}_v{nw}'
            checks = {}
            for start in sorted(set([data_start, VALIDATION_START])):
                checks[start] = {name: coverage(frame, start, origin) for name, frame in
                    [('gauge', gauge), ('glofas', glofas[gl]), ('nwm', nwm_tables[nwm_key]), ('ppt', ppt), ('soil', soil)]}
            entry['policies'][policy] = {'nwm_component': nwm_key, 'coverage': checks,
                'complete_since_2010': all(v['complete'] for v in checks[VALIDATION_START].values()),
                'complete_since_requested_start': all(v['complete'] for v in checks[data_start].values())}
        manifest['origins'][origin] = entry
    if audit_originals:
        audits = []
        base = nwm_tables['nwm_long_history_base_v21']
        for origin in ORIGINAL_DATES:
            gl = 'v21' if origin < '2021-05-26' else 'v31'
            if gl in glofas and origin <= end:
                audits.append(_audit_reference(canonical, origin,
                    {'USGS': gauge, 'GloFAS': glofas[gl], 'NWS3.0': base}, root))
        manifest['original_reference_audit'] = audits
    for key, original in frozen.items():
        if fingerprint(original['path']) != original:
            raise RuntimeError(f'source changed during historical preparation: {key}')
    _json(root / 'manifest.json', manifest)
    return manifest


def read_origin_history(manifest_path: str | Path, origin: str, *, policy: str,
                        data_start: str = VALIDATION_START) -> pd.DataFrame:
    """Materialize a checked historical slice, never post-origin observations.

    Explicit ``policy`` is mandatory. Zero raw flows remain zero; log1p storage
    columns are provided separately from raw flows, with no implicit inner log.
    """
    manifest = json.loads(Path(manifest_path).read_text())
    record = manifest['origins'][origin]
    chosen = record['policies'][policy]
    frame = pd.DataFrame({'date': pd.date_range(data_start, origin).strftime('%Y-%m-%d')})
    keys = {'usgs_cms': 'gauge', 'glofas_cms': record['glofas_component'],
            'nws_cms': chosen['nwm_component'], 'ppt_mm': 'ppt', 'soil_m3_m3': 'soil'}
    for column, key in keys.items():
        component = manifest['components'][key]
        if fingerprint(component['path'])['sha256'] != component['sha256']:
            raise RuntimeError(f'component hash mismatch: {key}')
        source = pd.read_csv(component['path'])
        source = source.loc[source['date'].between(data_start, origin)]
        selected = source[['date', 'value', 'source_id']].rename(columns={'value': column, 'source_id': f'{column}_source_id'})
        if column == 'nws_cms':
            for field in ('issue_date', 'forecast_version', 'matches_origin_forecast_version',
                          'issue_lead_days', 'approved_earlier_issue_exception',
                          'issue_exception_approval_reference', 'issue_exception_approved_cycle_hour_utc'):
                if field in source:
                    selected[f'nwm_{field}'] = source[field]
        if column == 'glofas_cms' and 'source_zip' in source:
            selected['glofas_source_zip'] = source['source_zip']
        frame = frame.merge(selected, on='date', how='left', validate='one_to_one')
    if frame[list(keys)].isna().any().any():
        missing = frame.loc[frame[list(keys)].isna().any(axis=1), 'date'].tolist()
        raise ValueError(f'incomplete {policy} history at {origin}: {missing[:10]}')
    for column in ('usgs_cms', 'glofas_cms', 'nws_cms'):
        frame[f'{column}_log1p'] = np.log1p(frame[column])
    frame['nwm_origin_forecast_version'] = '2.0' if origin < '2021-04-20' else '2.1'
    return frame


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--origins', nargs='+', required=True)
    parser.add_argument('--canonical-root', type=Path, default=DEFAULT_CANONICAL_ROOT)
    parser.add_argument('--nwm-v20-csv', type=Path, default=DEFAULT_NWM_V20)
    parser.add_argument('--nwm-synthetic-csv', type=Path)
    parser.add_argument('--issue-exception-ledger', type=Path)
    parser.add_argument('--data-start', default=START)
    args = parser.parse_args()
    manifest = build_history_assets(args.output, args.origins, canonical_root=args.canonical_root,
        nwm_v20_csv=args.nwm_v20_csv, nwm_synthetic_csv=args.nwm_synthetic_csv,
        issue_exception_ledger=args.issue_exception_ledger, data_start=args.data_start)
    print(json.dumps({'manifest': str(args.output / 'manifest.json'), 'origins': len(manifest['origins']),
        'selected_history_policy': manifest['selected_history_policy'], 'fitting_authorized': False}))


if __name__ == '__main__':
    main()
