#!/usr/bin/env python3
"""Prepare the separately selected NWM reach; never adopt inputs or fit models.

The inventory is offline. The optional pilot only extends one already retained,
generation-bound v2.1 parent, using the previously tested native transport.
Old outputs, daily means and source-acceptance flags are never rewritten.
"""
from __future__ import annotations

import argparse
from collections import Counter
import csv
from datetime import date, datetime, timedelta, timezone
import gzip
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import resource
import shutil
import sys
import time

REPO = Path(__file__).resolve().parents[1]
BASE = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
ROOT = Path('/home/jaguir26/project1_ucsc_phd_nwm_gauge_candidate_20261214_r02')
OLD = BASE / 'source_evidence_resolution_20261210_r01/nwm'
REG = BASE / 'calibration_preparation_20261207_r01/inputs/history_registration.json'
DECISION = REPO / 'docs/model_audit/nwm_reach_candidate_decision_20261214.json'
CALENDAR = REPO / 'docs/model_audit/nwm_operational_reply_20261214.json'
HISTORY_MANIFEST = BASE / 'origin_input_bundles_20261206_r01/nwm_final/manifest.json'
TRANSPORT = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/source_evidence_resolution_20261210/scripts/resolve_nwm_native_attribution.py')
TRANSPORT_SHA = 'bd1d04c78bd5347be2abd486b3929c16471e33326bc76253b58aee19265c1ad5'
PUBLIC = 'https://storage.googleapis.com/national-water-model/'
REACH = 17682474
MIB = 1024**2
FLAGS = dict(source_adopted=False, accepted_for_model_inputs=False,
             fitting_authorized=False, model_fits_started=0,
             article_changed=False, reference_results_modified=False)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def identity(path):
    p = Path(path)
    require(p.is_file() and not p.is_symlink(), 'Regular file required')
    h = hashlib.sha256()
    with p.open('rb') as stream:
        for raw in iter(lambda: stream.read(MIB), b''):
            h.update(raw)
    return dict(path=str(p.resolve()), bytes=p.stat().st_size, sha256=h.hexdigest())


def checked(ref):
    require(identity(ref['path']) == ref, 'Bound input differs')
    return Path(ref['path'])


def document(path):
    return json.loads(Path(path).read_bytes())


def save(path, value):
    raw = (json.dumps(value, indent=2, sort_keys=True, allow_nan=False)+'\n').encode()
    with Path(path).open('xb') as stream:
        stream.write(raw)
    return identity(path)


def key(issue, cycle, member, lead, version):
    require(version in ('v1.2', 'v2.0', 'v2.1', 'v2.2'), 'Unknown version')
    folder = 'medium_range' if version == 'v1.2' else f'medium_range_mem{member}'
    suffix = 'channel_rt' if version == 'v1.2' else f'channel_rt_{member}'
    return (f'nwm.{issue:%Y%m%d}/{folder}/nwm.t{cycle:02d}z.medium_range.'
            f'{suffix}.f{lead:03d}.conus.nc')


def forward_tasks(origins):
    for origin, version in sorted(origins.items()):
        issue = date.fromisoformat(origin)
        cadence = 3 if version == 'v2.0' else 1
        require(version in ('v2.0', 'v2.1', 'v2.2'), 'Unsupported study version')
        for day in range(1, 9):
            for member in range(1, 8):
                for hour in range(0, 24, cadence):
                    lead = day*24+hour-12
                    yield dict(origin=origin, expected_version=version, target=(issue+timedelta(days=day)).isoformat(),
                               target_hour_utc=hour, member=member,
                               key=key(issue, 12, member, lead, version))


def historical_days(registration):
    """Select only fills actually consumed by an origin, not unused component tails."""
    consumers = {}
    for origin, view in registration['origins'].items():
        component = view['policies']['version_matched_synthetic']['nwm_component']
        consumers.setdefault(component, []).append(origin)
    selected, references = {}, []
    columns = ('date', 'issue_date', 'forecast_version', 'source_issue_hours_utc',
               'member_count', 'daily_native_hour_counts', 'lead_hours_min', 'lead_hours_max',
               'approved_earlier_issue_exception', 'issue_exception_approved_cycle_hour_utc')
    for component, origins in sorted(consumers.items()):
        ref = registration['components'][component]
        refs = {k: ref[k] for k in ('path', 'bytes', 'sha256')}
        p = checked(refs)
        references.append(refs)
        for row in csv.DictReader(p.open()):
            if not ('1993-01-01' <= row['date'] <= max(origins)) or 'forecast' not in row['source_id']:
                continue
            record = {k: row[k] for k in columns}
            record['consuming_origins'] = sorted(x for x in origins if row['date'] <= x)
            require(record['consuming_origins'], 'Unused historical fill')
            if row['date'] in selected:
                old = selected[row['date']]
                require(all(old[k] == record[k] for k in columns), 'Conflicting historical fill recipes')
                old['consuming_origins'] = sorted(set(old['consuming_origins']+record['consuming_origins']))
            else:
                selected[row['date']] = record
    return sorted(selected.values(), key=lambda r: r['date']), references


def choose_latest(candidates):
    """Latest same-issue cycle per actual target instant/member; ambiguous ties fail."""
    selected = {}
    for row in candidates:
        group = (row['target'], row['target_hour_utc'], row['member'])
        previous = selected.get(group)
        if previous is None or row['cycle_utc'] > previous['cycle_utc']:
            selected[group] = row
        elif row['cycle_utc'] == previous['cycle_utc']:
            require(row['key'] == previous['key'] and row['raw_cms'] == previous['raw_cms'], 'Ambiguous tied fill')
    return [selected[k] for k in sorted(selected)]


def resolve_mixed_days(days, manifest_path=HISTORY_MANIFEST):
    """One restricted archive pass, retaining candidates for six named days only."""
    import origin_bundle_nwm as restricted
    mixed = {r['date']:r for r in days if ';' in r['source_issue_hours_utc']}
    manifest = document(manifest_path)
    archive = manifest['source_archive']
    aref = {k:archive[k] for k in ('path','bytes','sha256')}
    checked(aref); require(aref['bytes']<=256*MIB, 'Restricted archive byte bound')
    issue_days = {r['issue_date'] for r in mixed.values()}
    packed_issues = {x.replace('-','') for x in issue_days}
    candidates, count, start = [], 0, time.monotonic()
    def consume(raw_key, value):
        if not any(x in raw_key[:20] for x in packed_issues):
            return
        parsed = restricted.parse_key(raw_key)
        if parsed is None:
            return
        issue, cycle, member, lead = parsed
        instant = datetime.combine(issue, datetime.min.time())+timedelta(hours=cycle+lead)
        target = instant.date().isoformat()
        if target not in mixed or mixed[target]['issue_date']!=issue.isoformat():
            return
        require(math.isfinite(value) and value>=0, 'Invalid retained scalar')
        candidates.append(dict(target=target,target_hour_utc=instant.hour,member=member,cycle_utc=cycle,
            key=key(issue,cycle,member,lead,'v'+mixed[target]['forecast_version']),raw_cms=value))
    for raw_key, value in restricted.iter_scalar_dictionary(Path(aref['path'])):
        count += 1
        if count%10000==0:
            require(time.monotonic()-start<180, 'Restricted archive scan deadline')
            require(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024<=512*MIB, '512MiB archive scan RSS')
        consume(raw_key,value)
    require(count == archive['native_pairs_scanned'], 'Archive pair count differs')
    checked(aref)
    supplement = manifest['supplemental_points']; sp = Path(supplement['path'])
    require(identity(sp)['sha256']==supplement['sha256'] and sp.stat().st_size< MIB, 'Supplement identity differs')
    for row in csv.DictReader(sp.open()):
        consume(row['key'],float(row['value_cms']))
    selected = choose_latest(candidates)
    for day, row in mixed.items():
        group = [r for r in selected if r['target']==day]
        counts = [int(x) for x in row['daily_native_hour_counts'].split(';')]
        expected={(hour,member) for member in range(1,len(counts)+1) for hour in range(0,24,24//counts[member-1])}
        require({(r['target_hour_utc'],r['member']) for r in group}==expected and len(group)==len(expected),
                'Mixed-day selected native support incomplete')
    return selected, dict(manifest=identity(manifest_path),archive=aref,supplement=identity(sp),
        pairs_scanned=count, selected_points=len(selected), mixed_days=sorted(mixed),
        elapsed_seconds=time.monotonic()-start, network_requests=0)


def history_tasks(days, approvals, mixed=None):
    for row in days:
        if ';' in row['source_issue_hours_utc']:
            selected=[r for r in (mixed or []) if r['target']==row['date']]
            require(selected, 'Mixed-cycle historical fill requires exact key resolution')
            for r in selected:
                yield {k:r[k] for k in ('target','target_hour_utc','member','key')}
            continue
        target, issue = date.fromisoformat(row['date']), date.fromisoformat(row['issue_date'])
        version = 'v'+row['forecast_version']
        members = int(float(row['member_count']))
        counts = [int(x) for x in row['daily_native_hour_counts'].split(';')]
        require(len(counts) == members and len(set(counts)) == 1 and counts[0] in (8, 24), 'Incomplete fill support')
        cycles = row['source_issue_hours_utc'].split(';')
        require(len(set(cycles)) == 1, 'Mixed-cycle historical fill requires separate review')
        cycle = int(cycles[0])
        delta = (target-issue).days
        if delta != 1:
            approval = approvals.get(row['date'], {})
            require(approval.get('issue_date') == issue.isoformat() and approval.get('cycle_hour_utc') == cycle,
                    'Unapproved earlier-issued historical fill')
        require(issue < target and members == (1 if version == 'v1.2' else 7), 'Historical issue/member mismatch')
        cadence = 24//counts[0]
        leads = [delta*24+hour-cycle for hour in range(0, 24, cadence)]
        require(min(leads) == float(row['lead_hours_min']) and max(leads) == float(row['lead_hours_max']),
                'Historical support differs from retained recipe')
        for member in range(1, members+1):
            for hour, lead in zip(range(0, 24, cadence), leads):
                yield dict(target=row['date'], target_hour_utc=hour, member=member,
                           key=key(issue, cycle, member, lead, version))


def write_tasks(path, rows, keys):
    n = 0
    with Path(path).open('xb') as raw:
        with gzip.GzipFile(filename='', fileobj=raw, mode='wb', mtime=0) as stream:
            for row in rows:
                stream.write((json.dumps(row, sort_keys=True, separators=(',', ':'))+'\n').encode())
                keys.add(row['key']); n += 1
    return n


def prepare(root=ROOT):
    root = Path(root)
    require(not root.exists(), 'Fresh candidate root required')
    require(shutil.disk_usage(root.parent).free >= 20*1024**3+32*MIB, 'Preserve 20GiB reserve')
    decision, reg, calendar = document(DECISION), document(REG), document(CALENDAR)
    require(decision['selected_feature_id'] == REACH and decision['old_feature_id'] == 17684066
            and decision['owner_choice'] == 'PREPARE_SEPARATE_GAUGE_MATCHED_CANDIDATE', 'Explicit owner choice required')
    require(set(reg['origins']) == set(calendar['expected_calendar_version_by_origin']) and len(reg['origins']) == 51,
            'Exact 51 registered origins required')
    days, refs = historical_days(reg)
    mixed, resolution = resolve_mixed_days(days)
    root.mkdir()
    save(root/'historical_fill_days.json', days)
    save(root/'mixed_cycle_resolution.json', dict(selected=mixed, evidence=resolution))
    future, historical = set(), set()
    nf = write_tasks(root/'forecast_tasks.jsonl.gz', forward_tasks(calendar['expected_calendar_version_by_origin']), future)
    nh = write_tasks(root/'history_fill_tasks.jsonl.gz', history_tasks(days, reg['historical_issue_exception_approvals'],mixed), historical)
    report = dict(kind='nwm_selected_reach_preparation_v1', status='INVENTORY_PREPARED_SOURCE_HELD',
        decision=identity(DECISION), source=identity(__file__), calendar=identity(CALENDAR),
        registration=identity(REG), historical_components=refs,
        selected_feature_id=REACH, gauge_id='11160500', preserved_forecast_feature_id=17684066,
        origins=51, origin_versions=dict(Counter(calendar['expected_calendar_version_by_origin'].values())),
        forecast_native_objects=nf, forecast_member_days=51*8*7,
        historical_fill_days=len(days), historical_fill_native_objects=nh,
        overlap_native_objects=len(future & historical), unique_native_objects=len(future | historical),
        historical_exceptions=[r for r in days if r['approved_earlier_issue_exception']=='True'],
        inventory=[identity(root/p) for p in ('historical_fill_days.json','forecast_tasks.jsonl.gz','history_fill_tasks.jsonl.gz','mixed_cycle_resolution.json')],
        numerical_forecast_matrices_completed=0, native_sample_reuse_planned=2,
        daily_operator='Arithmetic mean of all 00:00 <= UTC sample time < next 00:00; log1p only afterwards',
        inventory_does_not_certify_existence=True, full_bulk_download_authorized_by_this_record=False,
        network_requests=0, **FLAGS)
    save(root/'inventory.json', report)
    return report


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module


def inspect_point(reader, selected, expected_version, index):
    """Verify the index's native ID each time; never inherit an unverified position."""
    import h5py
    import numpy as np
    replay = load(REPO/'scripts/replay_nwm_native_attribution.py', '_candidate_time_checks')
    with h5py.File(reader, 'r', rdcc_nbytes=MIB) as h:
        replay.verify_times(h, selected)
        labels, flow = h['feature_id'], h['streamflow']
        require(labels.ndim == flow.ndim == 1 and labels.shape == flow.shape and labels.dtype.kind in 'iu'
                and flow.dtype.kind in 'ifu' and [s.name for s in flow.dims[0].values()] == [labels.name],
                'Native flow dimension/type differs')
        require(0 <= index < labels.size and int(labels[index]) == REACH, 'Native ID/index mismatch; no scan fallback')
        attrs = {k: replay.attr_text(h.attrs[k]) for k in
                 ('NWM_version_number','model_configuration','model_output_type','ensemble_member_number')}
        require(attrs['NWM_version_number'] == expected_version and attrs['model_configuration']=='medium_range'
                and attrs['model_output_type']=='channel_rt' and attrs['ensemble_member_number']==str(selected['member']),
                'Native version/member/configuration differs')
        units = replay.attr_text(flow.attrs['units'])
        require(units in ('m3 s-1','m3/s','m^3 s^-1'), 'Discharge units differ')
        require('_Unsigned' not in flow.attrs or replay.attr_text(flow.attrs['_Unsigned']).lower()=='false',
                'Unsigned reinterpretation unsupported')
        for ds in (labels, flow):
            require(ds.chunks is None or math.prod(ds.chunks)*ds.dtype.itemsize <= 64*MIB, 'Decompression bound')
        raw = np.asarray(flow[index]).item()
        require(math.isfinite(float(raw)), 'Nonfinite packed value')
        for field in ('_FillValue','missing_value'):
            require(field not in flow.attrs or not np.any(np.asarray(flow.attrs[field]) == raw), 'Missing flow')
        for field, comparison in (('valid_min',lambda a,b:a>=b),('valid_max',lambda a,b:a<=b)):
            require(field not in flow.attrs or comparison(raw, np.asarray(flow.attrs[field]).item()), 'Packed validity')
        if 'valid_range' in flow.attrs:
            bounds = np.asarray(flow.attrs['valid_range']).reshape(-1)
            require(len(bounds)==2 and all(math.isfinite(float(x)) for x in bounds) and bounds[0]<=raw<=bounds[1],
                    'Packed valid_range differs')
        scale = float(np.asarray(flow.attrs.get('scale_factor',1)).item())
        offset = float(np.asarray(flow.attrs.get('add_offset',0)).item())
        value = float(raw)*scale+offset
        require(math.isfinite(scale) and scale>0 and math.isfinite(offset) and math.isfinite(value) and value>=0,
                'Invalid physical packing')
        return dict(selected=selected, native_attributes=attrs, feature_id=REACH, feature_index=index,
                    packed_value=raw, scale_factor=scale, add_offset=offset, discharge_cms=value,
                    log1p_discharge=math.log1p(value), units=units,
                    gauge_correspondence_certified=False, **FLAGS)


def pilot(root=ROOT):
    """Two offline reuses plus a <=4MiB extension of the retained v2.1 parent."""
    root = Path(root); inv = document(root/'inventory.json')
    checked(inv['source']); checked(inv['decision'])
    require(identity(TRANSPORT)['sha256']==TRANSPORT_SHA, 'Frozen transport changed')
    output = root/'pilot'; output.mkdir()  # exclusive: no retry or old clock reuse
    started = time.monotonic()
    limits = dict(attempts=64, body_bytes=4*MIB, header_bytes=64*16384,
                  retained_bytes=8*MIB, ram_bytes=512*MIB, seconds=240, workers=1)
    save(output/'plan.json', dict(kind='nwm_candidate_pilot_plan_v1', inventory=identity(root/'inventory.json'),
        producer=identity(__file__), transport=identity(TRANSPORT), offline_replay=identity(REPO/'scripts/replay_nwm_native_attribution.py'),
        native_receipt=identity(OLD/'native_r01/receipt.json'), boundary_receipt=identity(OLD/'boundary_r01/receipt.json'),
        limits=limits, root_review_approved=True, no_retry=True, full_bulk_download=False, **FLAGS))
    old = load(TRANSPORT, '_candidate_frozen_transport')
    replay = load(REPO/'scripts/replay_nwm_native_attribution.py', '_candidate_retained')
    results, error, parent = [], None, None
    def guard(incoming=0):
        require(time.monotonic()-started < limits['seconds'], 'Pilot request deadline')
        require(shutil.disk_usage(root).free >= 20*1024**3, '20GiB reserve')
        retained = sum(p.stat().st_size for p in output.rglob('*') if p.is_file())
        require(retained+incoming+128*1024 <= limits['retained_bytes'], 'Pilot retention cap')
        old.check_rss()
    def preserve(incoming=0):
        require(sum(p.stat().st_size for p in output.rglob('*') if p.is_file())+incoming+32768 <= 8*MIB,
                'Reserved closeout space exhausted')
    budget = old.Budget(output, 'native', started+240, guard, preserve); budget.limits=limits
    try:
        for record, version in zip(document(OLD/'native_r01/receipt.json')['records'], ('v2.0','v2.2')):
            reader = replay.RetainedReader(record)
            index = next(r['feature_index'] for r in record['candidates'] if r['feature_id']==REACH)
            result = inspect_point(reader, record['selected'], version, index)
            result.update(evidence='retained_native_blocks', generation=record['generation'], new_requests=0)
            results.append(result)
        parent = document(OLD/'boundary_r01/receipt.json')['parent']
        cached = replay.RetainedReader(parent)
        reader = old.RangeFile(parent, budget); reader.cache.update(cached.blocks)
        try:
            result = inspect_point(reader, parent['selected'], 'v2.1', 1809122)
        finally:
            parent = {**parent, 'native_ranges':parent['native_ranges']+reader.records}
        result.update(evidence='retained_prefix_plus_new_pinned_ranges', generation=parent['generation'],
                      new_requests=budget.costs['attempts'])
        results.append(result)
        guard()
    except Exception as exc:
        error = dict(type=type(exc).__name__, message=str(exc)[:400])
    report = dict(kind='nwm_candidate_pilot_receipt_v1', status='PILOT_COMPLETE_SOURCE_HELD' if error is None else 'HOLD',
        plan=identity(output/'plan.json'), limits=limits, results=results, extended_parent=parent,
        costs=budget.costs, ledger=identity(output/'requests.jsonl') if (output/'requests.jsonl').exists() else None,
        elapsed_seconds=time.monotonic()-started, error=error,
        complete_forecast_matrices=0, **FLAGS)
    if report['ledger']:
        old.replay_accounting(report)
    save(output/'receipt.json', report)
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('stage', choices=('prepare','pilot')); p.add_argument('--root', type=Path, default=ROOT)
    a = p.parse_args(); report = prepare(a.root) if a.stage=='prepare' else pilot(a.root)
    print(json.dumps({k:report[k] for k in ('status','source_adopted','model_fits_started')}))
    return 1 if report['status']=='HOLD' else 0


if __name__=='__main__':
    sys.exit(main())
