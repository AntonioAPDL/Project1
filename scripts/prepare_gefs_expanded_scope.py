#!/usr/bin/env python3
"""Offline GEFS calendar, retained-evidence and lifetime-request partition.

The output is a proposal for a separate bounded metadata stage. No transport,
fit, scientific adoption, allowance renewal or modification of old evidence is
available. Legacy copied ledger prefixes are counted once by their frozen
qualified parser; the new native ledger's start/end schema is parsed explicitly.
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
import os
from pathlib import Path
import re
import sys

BASE = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
DEFAULT_OUTPUT = BASE/'gefs_expanded_preparation_20261212_r01/scope'
URL = 'https://noaa-gefs-pds.s3.amazonaws.com/'
MIB = 1024**2
MAX_JSON = 32*MIB
FLAGS = dict(acquisition_authorized=False, native_acquisition_authorized=False,
             source_adopted=False, input_release_promoted=False,
             historical_publication_proven=False, source_editions_qualified=False,
             fitting_authorized=False, model_fits_started=0, new_HTTP_requests=0,
             old_allowances_reset=False, article_changed=False)

class Hold(ValueError):
    pass

def require(ok, message):
    if not ok:
        raise Hold(message)

def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()

def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()

def identity(path):
    p = Path(path)
    require(p.is_absolute() and p.is_file() and not p.is_symlink(), 'Canonical regular evidence required')
    a = p.stat(); h = hashlib.sha256()
    with p.open('rb') as stream:
        for block in iter(lambda: stream.read(MIB), b''):
            h.update(block)
    z = p.stat()
    require((a.st_dev, a.st_ino, a.st_size, a.st_mtime_ns, a.st_ctime_ns) ==
            (z.st_dev, z.st_ino, z.st_size, z.st_mtime_ns, z.st_ctime_ns), 'Evidence changed during hashing')
    return dict(path=str(p.resolve()), bytes=z.st_size, sha256=h.hexdigest())

def checked(ref):
    require(type(ref) is dict and set(ref) == {'path', 'bytes', 'sha256'} and identity(ref['path']) == ref,
            'Bound evidence changed')
    return Path(ref['path'])

def strict(raw):
    def pairs(rows):
        result = {}
        for key, value in rows:
            require(key not in result, 'Duplicate JSON key')
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda _: (_ for _ in ()).throw(Hold('Nonfinite JSON')))

def read(path):
    p = Path(path)
    require(p.is_file() and not p.is_symlink() and p.stat().st_size <= MAX_JSON, 'Finite regular JSON required')
    return strict(p.read_bytes().rstrip(b'\0'))

def immutable(path, value):
    raw = canonical(value)
    require(len(raw) <= MAX_JSON, 'Finite output bound exceeded')
    with Path(path).open('xb') as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    return identity(path)

def load(ref, name):
    p = checked(ref); sys.path.insert(0, str(p.parent))
    try:
        spec = importlib.util.spec_from_file_location(name, p)
        module = importlib.util.module_from_spec(spec); sys.modules[name] = module
        spec.loader.exec_module(module)
        return module
    finally:
        sys.path.pop(0)

def exact(method, url, start=None, end=None):
    return json.dumps([method, url, start, end], separators=(',', ':'))

def counts_digest(counts):
    result = hashlib.sha256()
    for key in sorted(counts):
        result.update(key.encode()+b'\0'+str(counts[key]).encode()+b'\0')
    return result.hexdigest()

def url_digest(urls):
    return hashlib.sha256((json.dumps(sorted(urls), separators=(',', ':'))+'\n').encode()).hexdigest()

def source_task(issue, role, lead):
    require(role in ('provider_mean', 'control') and type(lead) is int and lead in range(54, 721, 6),
            'Fixed mean/control 00 UTC task required')
    issue = date.fromisoformat(issue).isoformat()
    stem = 'geavg' if role == 'provider_mean' else 'gec00'
    key = f'gefs.{issue.replace("-", "")}/00/atmos/pgrb2ap5/{stem}.t00z.pgrb2a.0p50.f{lead:03d}'
    return dict(role=role, weather_issue_date=issue, cycle_hour_utc=0, lead_hours=lead,
                url=URL+key, source_key=key, variables=['SOILW', 'APCP'],
                future_origins=[], historical_targets=[])

def calendar(origins, future_tasks):
    require(len(origins) == 51 and origins == sorted(set(origins)), 'Exact registered51 origins required')
    tasks = {}
    for origin in origins:
        issue = (date.fromisoformat(origin)-timedelta(days=1)).isoformat()
        for role in ('provider_mean', 'control'):
            for lead in range(54, 721, 6):
                task = source_task(issue, role, lead); task['future_origins'] = [origin]
                require(task['url'] not in tasks, 'Duplicate future parent')
                tasks[task['url']] = task
    require({x['url'] for x in future_tasks} == set(tasks) and len(future_tasks) == 11424,
            'Frozen future task calendar differs')
    for old in future_tasks:
        task = tasks[old['url']]
        require(old['issue'] == task['weather_issue_date'] and old['lead'] == task['lead_hours']
                and old['role'] == task['role'] and old['key'] == task['source_key']
                and old['origin'] == task['future_origins'][0], 'Future task normalization differs')
    start, end = date(2020, 9, 26), date(2022, 12, 25)
    for n in range((end-start).days+1):
        target = start+timedelta(days=n); issue = (target-timedelta(days=2)).isoformat()
        for role in ('provider_mean', 'control'):
            for lead in (54, 60, 66, 72):
                candidate = source_task(issue, role, lead)
                task = tasks.setdefault(candidate['url'], candidate)
                task['historical_targets'].append(target.isoformat())
    future = {u for u, t in tasks.items() if t['future_origins']}
    history = {u for u, t in tasks.items() if t['historical_targets']}
    current = {u for u, t in tasks.items() if t['historical_targets'] and t['historical_targets'][0] <= '2021-01-23'}
    residual = history-future-current
    days = sorted({tasks[u]['historical_targets'][0] for u in residual})
    summaries = {(t['weather_issue_date'], (date.fromisoformat(t['weather_issue_date'])+
                 timedelta(days=(t['lead_hours']-1)//24)).isoformat()) for t in tasks.values()}
    require((len(tasks), len(future), len(history), len(future & history), len(current), len(residual), len(days), len(summaries))
            == (17592, 11424, 6568, 400, 960, 5208, 651, 2199), 'Exact union calendar differs')
    require(not current & future and days[0] == '2021-01-25' and days[-1] == '2022-12-25',
            'Current/future/residual partition differs')
    return tasks, dict(future=future, history=history, current=current, residual=residual), days

def metadata_ledger(raw):
    """Replay closed finite HEAD/index forms without renewing their clock grant."""
    require(not raw or raw.endswith(b'\n'), 'Truncated metadata ledger')
    counts, states, pending, seen = Counter(), {}, {}, set()
    for line in raw.splitlines():
        e = strict(line); kind = e['event']; rid = e['request_id']
        if kind == 'metadata_request':
            require(rid not in seen and e['method'] in ('HEAD', 'GET'), 'Invalid metadata request')
            key = exact(e['method'], e['url']); counts[key] += 1
            pending[rid] = dict(key=key, response=None); seen.add(rid)
        elif kind in ('metadata_body_charge', 'metadata_header_charge'):
            require(rid in pending and min(e['observed_bytes'], e['uncertain_bytes']) >= 0
                    and e['uncertain_bytes'] == 0, 'Unsettled/uncertain metadata charge')
        elif kind == 'metadata_response':
            require(rid in pending and pending[rid]['response'] is None, 'Unbound metadata response')
            pending[rid]['response'] = e['status']
        else:
            require(kind == 'metadata_settled' and rid in pending and pending[rid]['response'] is not None,
                    'Unbound metadata settlement')
            item = pending.pop(rid)
            states[item['key']] = dict(last_event=kind, status=item['response'], settled=True)
    require(not pending, 'Pending metadata requests')
    return counts, states

def native_ledger(raw):
    """The new producer names ranges start/end, unlike the legacy byte_start/end."""
    require(not raw or raw.endswith(b'\n'), 'Truncated native ledger')
    counts, states, pending, seen = Counter(), {}, {}, set()
    for line in raw.splitlines():
        e = strict(line); kind = e['event']; fid = e['field_id']
        if kind == 'request':
            require(fid not in seen and e['method'] == 'GET' and type(e['start']) is int
                    and type(e['end']) is int and 0 <= e['start'] <= e['end'], 'Invalid exact native request')
            key = exact('GET', e['url'], e['start'], e['end']); counts[key] += 1
            pending[fid] = dict(key=key, start=e['start'], end=e['end'], headers=False); seen.add(fid)
        elif kind == 'headers':
            require(fid in pending and not pending[fid]['headers'] and e['status'] == 206, 'Exact native HTTP206 required')
            item = pending[fid]; header = e['headers']
            match = re.fullmatch(r'bytes (\d+)-(\d+)/(\d+)', header.get('Content-Range', ''))
            require(match and tuple(map(int, match.groups()[:2])) == (item['start'], item['end'])
                    and int(match[3]) > item['end'] and int(header['Content-Length']) == item['end']-item['start']+1,
                    'Native range response differs')
            item['headers'] = True
        else:
            require(kind == 'complete' and fid in pending and pending[fid]['headers'], 'Native completion required')
            item = pending.pop(fid)
            require(e['body_bytes'] == item['end']-item['start']+1, 'Native body settlement differs')
            states[item['key']] = dict(last_event=kind, status=206, settled=True)
    require(not pending, 'Pending native requests')
    return counts, states

def make_rows(tasks, residual, counts, states, parents=None, indexes=None, candidates=None):
    parents, indexes, candidates = parents or {}, indexes or {}, candidates or {}
    native_by_url = {}
    for key, count in counts.items():
        decoded = json.loads(key)
        if decoded[0] == 'GET' and decoded[1] in residual and decoded[2] is not None:
            native_by_url.setdefault(decoded[1], []).append(dict(start=decoded[2], end=decoded[3],
                attempts=count, prior_state=states.get(key)))
    result = []
    for url in sorted(residual):
        task = tasks[url]; parent = parents.get(url); index = indexes.get(url)
        queries = ([] if parent else [('HEAD', url)]) + ([] if index else [('GET', url+'.idx')])
        needed = []
        for method, query_url in queries:
            key = exact(method, query_url); count = counts[key]
            require(type(count) is int and count >= 0, 'Invalid prior exact-request count')
            needed.append(dict(method=method, url=query_url, historical_count=count,
                               prior_states=[] if count == 0 else [states.get(key, dict(settled=False, last_event='UNKNOWN_LEGACY_STATE'))],
                               request_is_first_attempt=count == 0,
                               recovery_review_required=count != 0))
        require(index is None or parent is not None, 'An index reuse credit requires a qualified parent generation')
        # Preserve every observed exact range on this parent. This is not a
        # range-price claim: absent index offsets remain unknown.
        result.append(dict(parent_key=task['source_key'], task=task, parentknown=parent,
                           indexknown=index, needed_requests=needed,
                           native_cache_candidate_refs=candidates.get(url, []),
                           native_exact_attempts=native_by_url.get(url, []),
                           native_selected_bytes=None, native_missing_bytes=None,
                           native_byte_cost_status='UNKNOWN_UNTIL_EXACT_INDEX_AND_CACHE_PARTITION'))
    return result

def month_groups(rows, excluded_days=()):
    result = {}
    excluded = set(excluded_days)
    for i, row in enumerate(rows):
        day = row['task']['historical_targets'][0]
        if day not in excluded:
            result.setdefault(day[:7], []).append(i)
    return [dict(month=month, row_indices=indices,
                 days=sorted({rows[i]['task']['historical_targets'][0] for i in indices}),
                 parents=len(indices), requests=sum(len(rows[i]['needed_requests']) for i in indices))
            for month, indices in sorted(result.items())]

def cache_locations(entry, task):
    root = Path(entry['root']); layout = entry['layout']
    if layout == 'url_sha256':
        directory = root/hashlib.sha256(task['url'].encode()).hexdigest()
    elif layout == 'flat':
        directory = root
    else:
        require(layout == 'origin_directories', 'Unknown exact cache locator')
        locator = (date.fromisoformat(task['weather_issue_date'])+timedelta(days=1)).isoformat()
        directory = root/('origin='+locator)
    idxkey = hashlib.sha256(json.dumps([task['url']+'.idx', None, None]).encode()).hexdigest()
    return [directory/'responses'/(idxkey+'.json'), directory/'parent_completion.json', directory/'index_record.json']

def probe_caches(rows, registry):
    """Direct exact locators only; an unqualified hit prevents blind redownload."""
    present, checked_paths = {}, set()
    for row in rows:
        url = row['task']['url']
        for entry in registry:
            for path in cache_locations(entry, row['task']):
                if str(path) in checked_paths:
                    continue
                checked_paths.add(str(path))
                if path.exists() or path.is_symlink():
                    require(path.is_file() and not path.is_symlink(), 'Unexpected cache locator type')
                    present.setdefault(url, []).append(identity(path))
    return present, dict(registry=registry, unique_exact_paths_checked=len(checked_paths),
                         parents_with_unqualified_candidates=len(present),
                         exact_locator_candidate_files=sum(map(len, present.values())),
                         unknown_cache_hit_is_never_download_permission=True)

def prepare(output=DEFAULT_OUTPUT):
    output = Path(output); require(output.is_absolute(), 'Absolute new output required')
    require(not output.exists() or (output.is_dir() and not any(output.iterdir())), 'Immutable empty output directory required')
    output.mkdir(parents=True, exist_ok=True)
    references = {}
    def consume(path=None, ref=None):
        reference = identity(path) if ref is None else ref
        p = checked(reference); references[reference['path']] = reference
        return read(p), reference
    future, future_ref = consume(BASE/'gefs_service_recovery_20261209_r01/future_mean/manifest.json')
    certificate, certificate_ref = consume(BASE/'gefs_service_retry_20261211_r01/monitor/required_scope_r01/certificate.json')
    native, native_ref = consume(BASE/'gefs_native_qualification_20261212_r01/native_manifest.json')
    closed, closed_ref = consume(BASE/'gefs_native_qualification_20261212_r01/packet.closed.json')
    handoff, handoff_ref = consume(ref=native['handoff'])
    projection, projection_ref = consume(ref=native['native_ancestry_projection'])
    health, health_ref = consume(ref=native['health'])
    require(closed['status'] == 'PASS_COMPLETE_TECHNICAL_NATIVE_PACKET' and closed['fields'] == 1920 and closed['days'] == 120
            and closed['manifest'] == native_ref, 'Independently closed current native packet required')
    origins = sorted({t['origin'] for t in future['tasks']})
    tasks, sets, days = calendar(origins, future['tasks'])
    for key in ('future', 'history', 'union', 'metadata'):
        urls = set(tasks) if key == 'union' else sets['current' if key == 'metadata' else key]
        require(url_digest({u+'.idx' for u in urls}) == certificate['required_scope'][key+'_urls_sha256'],
                'Source-bound required-scope digest differs')
    current_urls = {field['url'] for field in native['fields']}
    require(current_urls == sets['current'], 'Retained current packet differs from exact calendar')
    # Frozen ancestry helper deduplicates copied prefixes. Its 15 original
    # closed ledgers and old prefix counters are replayed, never reset.
    worker = load(native['native_ancestry_replay_source'], '_expanded_frozen_ancestry')
    references[native['native_ancestry_replay_source']['path']] = native['native_ancestry_replay_source']
    old_rows = native['native_ancestry_ledger_refs']
    require(len(old_rows) == 15 and all(row['prefix'] is False for row in old_rows), 'Exactly closed old ancestry required')
    for row in old_rows:
        checked(row['identity']); references[row['identity']['path']] = row['identity']
    base = worker.ancestry_counts(old_rows)
    counts = Counter(base); states = {}; metadata_refs = list(handoff['metadata_ledger_refs'])
    require(len(metadata_refs) == 7, 'Seven initial scoped metadata ledgers required')
    for i, ref in enumerate(metadata_refs):
        checked(ref); references[ref['path']] = ref
        delta, seen_states = metadata_ledger(Path(ref['path']).read_bytes())
        counts.update(delta); states.update(seen_states)
        if i == 2:
            require(sum(counts.values()) == handoff['full_ancestry']['attempts']
                    and len(counts) == handoff['full_ancestry']['distinct_keys']
                    and counts_digest(counts) == handoff['full_ancestry']['counts_sha256'], 'Older exact ancestry prefix differs')
    require(dict(attempts=sum(counts.values()), distinct_keys=len(counts), counts_sha256=counts_digest(counts))
            == projection['full_replayed_ancestry'], 'Frozen214217-attempt projection differs')
    prefix_counts = dict(attempts=sum(counts.values()), distinct_keys=len(counts), counts_sha256=counts_digest(counts))
    for batch in health['batches']:
        accepted, _ = consume(ref=batch['acceptance']); receipt, _ = consume(ref=accepted['receipt'])
        require(accepted['status'] == 'PASS' and receipt['status'] == 'PHASE_COMPLETE', 'Closed metadata acceptance required')
        ref = receipt['ledger']; checked(ref); references[ref['path']] = ref
        delta, seen_states = metadata_ledger(Path(ref['path']).read_bytes()); counts.update(delta); states.update(seen_states)
        metadata_refs.append(ref)
    require(len(metadata_refs) == 10, 'Exactly10 scoped closed metadata ledgers required')
    # The separately authorized final-origin supplement is outside the15-ledger
    # old registry. Include its72 genuine attempts once, preserving old HOLD.
    supplement = certificate['numerical']['supplemental_ledger']; checked(supplement)
    require(supplement['path'] not in references, 'Supplemental ledger already represented')
    references[supplement['path']] = supplement
    delta = worker.request_events(Path(supplement['path']).read_bytes()); counts.update(delta)
    native_refs = []
    for acceptance in closed['stage_acceptances']:
        accepted, _ = consume(ref=acceptance); final, _ = consume(ref=accepted['final'])
        require(accepted['status'] == final['status'] and final['status'] in
                ('PASS_TECHNICAL_NATIVE_PILOT', 'PASS_TECHNICAL_NATIVE_PACKET'), 'Closed native stage required')
        ref = final['ledger']; checked(ref); references[ref['path']] = ref
        delta, seen_states = native_ledger(Path(ref['path']).read_bytes()); counts.update(delta); states.update(seen_states)
        native_refs.append(ref)
    # Qualify exact cache locators before deciding no reuse exists. The frozen
    # source's broad catalogue and older1008 index bindings are checked as well.
    catalogue, catalogue_ref = consume(ref=future['catalogue'])
    wanted = sets['residual']; known_parents = {}
    for row in catalogue['catalogue']:
        for key, generation in row['objects'].items():
            url = URL+key
            if url in wanted:
                known_parents[url] = dict(identity=catalogue_ref, parent=generation,
                                          evidence_kind='RETAINED_CATALOGUE_OBJECT_GENERATION')
    provisional = make_rows(tasks, wanted, counts, states, known_parents)
    registry = list(future['cache_roots']) + [dict(layout='url_sha256', name='closed_current_future',
        root=str(BASE/'gefs_service_recovery_20261209_r01/future_mean/cache')),
        dict(layout='url_sha256', name='final_origin_supplement',
        root=str(BASE/'physical_input_readiness_20261210_r01/gefs/cache'))]
    candidates, probe = probe_caches(provisional, registry)
    points = []
    metadata, _ = consume(ref=native['metadata_plan'])
    for ref in metadata['cache_bindings'][2:]:
        p = checked(ref); references[ref['path']] = ref
        source_rows = read(p)['native_rows'] if p.suffix == '.json' else csv.DictReader(p.open())
        hits = 0
        for row in source_rows:
            if row.get('object_url') in wanted:
                candidates.setdefault(row['object_url'], []).append(dict(source=ref, payload_path=row.get('message_path'))); hits += 1
        points.append(dict(source=ref, residual_parent_rows=hits))
    bindings_path = BASE/'cfs_source_decision_20261208_r01/history_bridge_r03/retained_index_bindings.json.gz'
    bindings_ref = identity(bindings_path); references[str(bindings_path)] = bindings_ref
    bindings = strict(gzip.decompress(bindings_path.read_bytes()))
    require(len(bindings) == 1008, 'Older fixed index binding scope differs')
    binding_hits = []
    for row in bindings:
        response = read(checked(row['receipt']))
        request = response.get('request', {})
        url = request.get('url', response.get('url'))
        if url and url.removesuffix('.idx') in wanted:
            binding_hits.append(row)
    require(not candidates and not known_parents and not binding_hits,
            'Retained residual evidence found: qualify explicit generation/cache reuse before authorizing transport')
    rows = make_rows(tasks, wanted, counts, states, known_parents, candidates=candidates)
    requests = [request for row in rows for request in row['needed_requests']]
    require(all(q['historical_count'] == 0 and not q['prior_states'] for q in requests),
            'Prior residual request exists: explicit settlement/recovery review required')
    require(not any(row['native_exact_attempts'] for row in rows),
            'Residual native attempts exist: reconcile exact caches before new native authority')
    pilot_days = [days[0], days[1], '2021-07-01', days[-1]]
    require(len(set(pilot_days)) == 4 and all(d in days for d in pilot_days), 'Fixed value-independent seasonal pilot calendar differs')
    pilot_indices = [i for i, row in enumerate(rows) if row['task']['historical_targets'][0] in pilot_days]
    groups = month_groups(rows); remaining_groups = month_groups(rows, pilot_days)
    require(len(groups) == 24 and len(pilot_indices) == 32 and len(requests) == 10416,
            'Exact residual metadata proposal differs')
    scope = dict(kind='gefs_expanded_exact_scope_v1', status='OFFLINE_SCOPE_AND_ANCESTRY_PASS',
        created_utc=datetime.now(timezone.utc).isoformat(), source=identity(Path(__file__).resolve()),
        counts=dict(future_origins=51, future_parents=11424, history_dates=821, history_parents=6568,
            future_history_overlap_parents=400, union_parents=17592, union_fields=35184,
            unique_issue_target_day_summaries=2199, complete_current_history_parents=960,
            complete_current_history_days=120, uncovered_history_parents=5208,
            uncovered_history_fields=10416, uncovered_history_days=651,
            metadata_requests_proposed=10416, missing_native_requests=None, missing_native_bytes=None),
        exact_scope_digests={k+'_idx_urls_sha256': url_digest({u+'.idx' for u in values}) for k, values in sets.items()},
        union_idx_urls_sha256=url_digest({u+'.idx' for u in tasks}),
        registered_origins=origins, future_manifest=future_ref, required_scope_certificate=certificate_ref,
        current_native_manifest=native_ref, current_native_closeout=closed_ref,
        old_projection=projection_ref, reproduced_old_projection=prefix_counts,
        full_replayed_ancestry=dict(attempts=sum(counts.values()), distinct_keys=len(counts), counts_sha256=counts_digest(counts)),
        original_ancestry_ledgers=old_rows, metadata_ledger_refs=metadata_refs,
        supplemental_future_ledger=supplement, current_native_ledgers=native_refs,
        ancestry_schema_note='New native start/end parsed explicitly; copied old prefixes counted once by frozen parser',
        original_global_unresolved_requests=certificate['legacy']['accounting']['unresolved'],
        residual_queries_with_prior_attempts=0, residual_native_exact_attempts=0,
        residual_retained_catalogue_parents=0, residual_retained_index_binding_hits=0,
        retained_index_bindings=bindings_ref, retained_native_point_scans=points, exact_cache_probe=probe,
        native_costs_are_unknown_not_zero=True, old_HOLD_preserved=True,
        numerical_inheritance_is_not_fresh_raw_decode=True, scientific_common_bundles_accepted=0,
        consumed_references=list(references.values()), **FLAGS)
    scope_ref = immutable(output/'scope.json', scope)
    plan = dict(kind='gefs_expanded_metadata_plan_v1', status='PROPOSED_NOT_AUTHORIZED',
        scope=scope_ref, source=scope['source'], rows=rows, requests=requests,
        request_order_sha256=digest([[q['method'], q['url']] for q in requests]),
        counts=dict(parents=len(rows), fields=2*len(rows), days=len(days), requests=len(requests),
                    retained_qualified_parents=0, retained_qualified_indexes=0,
                    requests_with_prior_attempts=0, monthly_groups=24),
        pilot_days=pilot_days, pilot_row_indices=pilot_indices, pilot_requests=64,
        month_groups=groups, continuation_month_groups=remaining_groups,
        native_selected_bytes=None, native_missing_bytes=None, **FLAGS)
    plan_ref = immutable(output/'metadata_plan.json', plan)
    summary = dict(kind='gefs_expanded_preparation_summary_v1', scope=scope_ref, metadata_plan=plan_ref,
                   scope_counts=scope['counts'], full_replayed_ancestry=scope['full_replayed_ancestry'],
                   pilot_days=pilot_days, pilot_parents=32, pilot_requests=64,
                   continuation_parents=5176, continuation_requests=10352,
                   output_logical_bytes=scope_ref['bytes']+plan_ref['bytes'], **FLAGS)
    summary_ref = immutable(output/'summary.json', summary)
    # The consumer may use compact count projections, but source identity is
    # rechecked at creation; no authority may silently extend this proposal.
    for ref in references.values():
        checked(ref)
    return dict(scope=scope_ref, metadata_plan=plan_ref, summary=summary_ref,
                counts=scope['counts'], full_replayed_ancestry=scope['full_replayed_ancestry'])

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    print(json.dumps(prepare(args.output), sort_keys=True))
