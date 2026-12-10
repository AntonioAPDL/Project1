#!/usr/bin/env python3
"""Finite modern-USGS overlap qualification; no coverage expansion or adoption.

The two diagnostic days were selected from retained legacy observations before
requesting modern values. The existing UTC quadrature remains unchanged. A
different current numerical edition is recorded rather than overwritten.
"""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import fcntl
import http.client
import json
import math
import os
from pathlib import Path
import ssl
import time
from urllib.parse import urlencode, urlparse

import expand_usgs_utc_coverage as previous
import qualify_usgs_utc_daily as gauge
import audit_usgs_qualifier_policy as quality

BASE = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
STAGE = BASE/'common_input_release_20261209_r01/source_qualification_20261210_r01/usgs_r01'
ROOT = 'https://api.waterdata.usgs.gov/ogcapi/v1/collections/'
KIND = 'usgs_modern_two_day_overlap_qualification_v1'
CONTINUATION_KIND = 'usgs_modern_unattempted_overlap_continuation_v1'
LIMITS = dict(attempts=4, body_wire_bytes=304*1024, header_bytes=64*1024,
              response_header_bytes=16*1024, retained_bytes=512*1024,
              workers=1, execution_seconds=180, timeout_seconds=30)
DAYS = (('early_unresolved_qualifier', '1993-01-01', '1993_start'),
        ('ordinary_approved', '2021-01-20', '202101_pre_origin'))
FLAGS = dict(source_adopted=False, source_policy_adopted=False,
             quality_policy_adopted=False, historical_source_release=False,
             full_1993_history_qualified=False,
             original_publication_vintage_reconstructed=False,
             existing_gauge_inputs_modified=False, reference_results_modified=False,
             article_modified=False, fitting_authorized=False, model_fits_started=0,
             additional_coverage_days=0, legacy_91_meaning_resolved=False)
UNIT_FACTORS = {name: gauge.CFS_TO_CMS for name in
                ('ft3/s', 'ft^3/s', 'cfs', 'cubic feet per second')}
UNIT_FACTORS.update({name: 1.0 for name in
                    ('m3/s', 'm^3/s', 'cubic meters per second')})


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def now():
    return datetime.now(timezone.utc).isoformat()


def identity(path):
    return previous.identity(path)


def read(path):
    return json.loads(Path(path).read_bytes())


def sources():
    return [identity(p) for p in (__file__, gauge.__file__, quality.__file__, previous.__file__)]


def save(path, value):
    return previous.save(path, value)


def save_raw(path, raw):
    with Path(path).open('xb') as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())
    return identity(path)


def metadata_task():
    return dict(name='series_metadata', method='GET', max_body_bytes=16*1024,
                url=ROOT+'time-series-metadata/items?'+urlencode(dict(
                    f='json', monitoring_location_id='USGS-'+gauge.SITE,
                    parameter_code=gauge.PARAMETER, limit=100)))


def observation_task(name, day, series_id):
    require(isinstance(series_id, str) and series_id and len(series_id) <= 128,
            'One explicitly selected metadata series ID is required')
    start = gauge.midnight(day)
    end = start+timedelta(days=1)
    return dict(name=name, day=day, method='GET', max_body_bytes=144*1024,
                url=ROOT+'continuous/items?'+urlencode(dict(
                    f='json', time_series_id=series_id,
                    datetime=start.isoformat().replace('+00:00', 'Z')+'/'+
                    end.isoformat().replace('+00:00', 'Z'), limit=10000)))


def collection(payload):
    require(isinstance(payload, dict) and payload.get('type') == 'FeatureCollection'
            and isinstance(payload.get('features'), list), 'Expected a GeoJSON FeatureCollection')
    rows = payload['features']
    require(all(isinstance(row, dict) and row.get('type') == 'Feature'
                and isinstance(row.get('properties'), dict) for row in rows),
            'Malformed GeoJSON feature')
    links = payload.get('links', [])
    require(isinstance(links, list) and all(isinstance(row, dict) for row in links),
            'Malformed page links')
    require(not any(row.get('rel') == 'next' for row in links),
            'Pagination requires another separately frozen request; no automatic follow')
    returned = payload.get('numberReturned')
    require(returned is None or type(returned) is int and returned == len(rows),
            'numberReturned differs from retained page')
    matched = payload.get('numberMatched')
    require(matched is None or type(matched) is int and matched == len(rows),
            'Incomplete or unqualified numberMatched requires a pagination decision')
    return rows


def select_series(payload):
    rows = collection(payload)
    matches = []
    for row in rows:
        prop = row['properties']
        if (prop.get('monitoring_location_id') == 'USGS-'+gauge.SITE
                and prop.get('parameter_code') == gauge.PARAMETER
                and prop.get('computation_identifier') == 'Instantaneous'
                and prop.get('computation_period_identifier') == 'Points'):
            matches.append(row)
    require(len(matches) == 1, 'Expected exactly one discharge Instantaneous/Points series')
    row = matches[0]
    prop = row['properties']
    selected = prop.get('id', row.get('id'))
    require(isinstance(selected, str) and selected, 'Series metadata lacks a string ID')
    require(row.get('id') in (None, selected), 'Feature and property series IDs differ')
    # The modern provider uses 00011 for instantaneous observations. The
    # retained legacy WaterML series used 00000. The explicit metadata
    # Instantaneous/Points predicates above remain mandatory in either case.
    require(prop.get('statistic_id') in (None, '00000', '00011'), 'Instantaneous series has an aggregate statistic')
    require(prop.get('unit_of_measure') in UNIT_FACTORS, 'Unsupported metadata discharge unit')
    begin, end = gauge.utc_stamp(prop.get('begin')), gauge.utc_stamp(prop.get('end'))
    require(begin <= gauge.midnight(DAYS[0][1]) and
            end >= gauge.midnight(DAYS[1][1])+timedelta(days=1),
            'Selected series metadata does not cover both fixed overlap days')
    return dict(time_series_id=selected, metadata=prop,
                unit_factor_to_cms=UNIT_FACTORS[prop['unit_of_measure']],
                metadata_record_is_not_proof_of_uninterrupted_coverage=True)


def parse_observations(payload, day, series):
    rows = collection(payload)
    require(rows, 'No modern samples returned')
    start, end = gauge.midnight(day), gauge.midnight(day)+timedelta(days=1)
    samples, stamps, ids = [], [], []
    for row in rows:
        prop = row['properties']
        require(prop.get('time_series_id') == series['time_series_id'] and
                prop.get('monitoring_location_id') == 'USGS-'+gauge.SITE and
                prop.get('parameter_code') == gauge.PARAMETER,
                'Observation identity differs from selected discharge series')
        require(prop.get('statistic_id') in (None, '00000', '00011'), 'Aggregate observation cannot be a point reading')
        require(prop.get('statistic_id') == series['metadata'].get('statistic_id'),
                'Observation statistic differs from its selected metadata series')
        original = prop.get('time')
        stamp = gauge.utc_stamp(original)
        require('T' in original and datetime.fromisoformat(original.replace('Z', '+00:00')).utcoffset()
                == timedelta(0), 'Modern observation must preserve a full UTC timestamp')
        require(start <= stamp <= end, 'Observation outside fixed inclusive UTC boundaries')
        unit = prop.get('unit_of_measure')
        require(unit in UNIT_FACTORS and UNIT_FACTORS[unit] == series['unit_factor_to_cms'],
                'Observation and metadata discharge units differ')
        value = prop.get('value')
        require(value is None or isinstance(value, str), 'Modern native value must preserve its string precision')
        try:
            number = float(value)
            valid = math.isfinite(number) and number >= 0
        except (TypeError, ValueError):
            number, valid = None, False
        approval, qualifier = prop.get('approval_status'), prop.get('qualifier')
        require(approval in ('Approved', 'Provisional', None), 'Unknown approval status needs explicit interpretation')
        require(qualifier is None or isinstance(qualifier, str), 'Native qualifier must be retained as a string or null')
        code = 'A' if approval == 'Approved' else 'P' if approval == 'Provisional' else 'UNKNOWN_APPROVAL'
        samples.append(dict(timestamp_utc=stamp.isoformat(), original_timestamp=original,
            native_value_text=str(value), native_unit=unit,
            discharge_cms=number*UNIT_FACTORS[unit] if valid else None, sample_valid=valid,
            within_target_utc_window=True, qualifiers=code+(','+qualifier if qualifier else ''),
            utc_offset_seconds=0, modern_approval_status=approval, modern_qualifier=qualifier,
            modern_last_modified=prop.get('last_modified'), modern_feature_id=row.get('id')))
        stamps.append(stamp)
        if row.get('id') is not None:
            require(isinstance(row['id'], str), 'Observation feature ID must be a string')
            ids.append(row['id'])
    require(len(set(stamps)) == len(stamps), 'Duplicate UTC timestamps cannot be silently reconciled')
    require(len(set(ids)) == len(ids), 'Duplicate modern feature IDs cannot be silently reconciled')
    samples.sort(key=lambda row: row['timestamp_utc'])
    return samples, dict(samples=len(samples), original_order_was_monotone=stamps == sorted(stamps),
        invalid_native_samples=sum(not row['sample_valid'] for row in samples),
        approval_status_counts=dict(Counter(str(row['modern_approval_status']) for row in samples)),
        qualifier_counts=dict(Counter(str(row['modern_qualifier']) for row in samples)),
        historical_publication_status='UNKNOWN')


def independent_mean(samples, day):
    """Decimal trapezoids independently check the unchanged float quadrature."""
    start, end = gauge.midnight(day), gauge.midnight(day)+timedelta(days=1)
    stamps = [gauge.utc_stamp(row['timestamp_utc']) for row in samples]
    if (not stamps or stamps[0] != start or stamps[-1] != end or
            any(not row['sample_valid'] for row in samples) or
            any(not 0 < (b-a).total_seconds() <= 3600 for a, b in zip(stamps, stamps[1:]))):
        return None
    values = [Decimal(row['native_value_text'])*Decimal(str(UNIT_FACTORS[row['native_unit']]))
              for row in samples]
    integral = sum((Decimal(str((b-a).total_seconds()))*(x+y)/2
                    for a, b, x, y in zip(stamps, stamps[1:], values, values[1:])), Decimal(0))
    return integral/Decimal(86400)


def compare_day(samples, day, legacy):
    start, end = gauge.midnight(day), gauge.midnight(day)+timedelta(days=1)
    old, old_meta = gauge.parse_samples(read(previous.checked(legacy['response'])),
        legacy['start_day'], legacy['end_exclusive'], retain_outside_target=True)
    old = [row for row in old if start <= gauge.utc_stamp(row['timestamp_utc']) <= end]
    modern = gauge.daily_means(samples, day, end.date().isoformat(), maximum_gap_seconds=3600)[0]
    old_daily = gauge.daily_means(old, day, end.date().isoformat(), maximum_gap_seconds=3600)[0]
    independent = independent_mean(samples, day)
    require((independent is None) == (modern['mean_discharge_cms'] is None),
            'Independent modern integration eligibility differs')
    if independent is not None:
        require(math.isclose(float(independent), modern['mean_discharge_cms'], rel_tol=5e-14, abs_tol=1e-12),
                'Independent Decimal and unchanged quadrature disagree')
    indexed_old = {row['timestamp_utc']: row for row in old}
    indexed_new = {row['timestamp_utc']: row for row in samples}
    common = sorted(indexed_old.keys() & indexed_new.keys())
    differences = []
    quality_changes = []
    for stamp in common:
        a, b = indexed_old[stamp], indexed_new[stamp]
        if a['discharge_cms'] != b['discharge_cms'] or a['sample_valid'] != b['sample_valid']:
            differences.append(dict(timestamp_utc=stamp, legacy=a['discharge_cms'], modern=b['discharge_cms']))
        if a['qualifiers'] != b['qualifiers']:
            quality_changes.append(dict(timestamp_utc=stamp, legacy=a['qualifiers'], modern=b['qualifiers']))
    candidate = [dict(row, sample_valid=row['sample_valid'] and
                     row['modern_approval_status'] == 'Approved' and not row['modern_qualifier']) for row in samples]
    candidate_daily = gauge.daily_means(candidate, day, end.date().isoformat(), maximum_gap_seconds=3600)[0]
    old_quality = quality.evaluate_window(old, day, end.date().isoformat(), old_meta['source_qualifier_definitions'])
    no_missing = indexed_old.keys() == indexed_new.keys()
    return dict(day=day, modern_daily=modern, legacy_daily=old_daily,
        independent_decimal_mean_cms=None if independent is None else str(independent),
        common_timestamps=len(common), legacy_only_timestamps=len(indexed_old.keys()-indexed_new.keys()),
        modern_only_timestamps=len(indexed_new.keys()-indexed_old.keys()),
        changed_native_values=len(differences), value_difference_examples=differences[:10],
        quality_encoding_differences=len(quality_changes), quality_difference_examples=quality_changes[:5],
        current_numeric_agreement=no_missing and not differences,
        numerical_edition_assessment='current_sample_values_agree' if no_missing and not differences
            else 'different_current_response_retained_as_separate_edition',
        modern_approved_no_other_flag_candidate_complete=candidate_daily['qualification_complete'],
        legacy_approved_only_candidate_complete=old_quality['candidate_accepted_days'] == 1,
        legacy_unknown_91_samples=sum('[91]' in row['qualifiers'].split(',') for row in old),
        interpretation='Quality encodings are retained separately; omitted modern flags do not decode legacy [91].',
        **FLAGS)


def plan():
    receipt_path = BASE/'usgs_utc_daily_qualification_20261207_r02/receipt.json'
    receipt = read(receipt_path)
    overlap = []
    for name, day, window in DAYS:
        old = next(row for row in receipt['windows'] if row['name'] == window)
        previous.checked(old['response'])
        start, end = next((a, b) for w, a, b in gauge.WINDOWS if w == window)
        overlap.append(dict(name=name, day=day, legacy=dict(receipt=identity(receipt_path),
            response=old['response'], start_day=start, end_exclusive=end)))
    # The two failed/completed month attempts stay consumed under their own
    # unchanged campaign; this modern packet neither extends nor aliases it.
    ancestry = []
    old_stage = BASE/'common_input_release_20261209_r01/source_correspondence_20261209_r01'
    for path in (BASE/'common_input_release_20261209_r01/independent_input_20261209_r01/gauge_probe.r01/requests.jsonl',
                 old_stage/'gauge_probe.r01/requests.jsonl', old_stage/'gauge_probe.r01/receipt.json'):
        ancestry.append(identity(path))
    return dict(kind=KIND, created_utc=now(), site_id=gauge.SITE, parameter_code=gauge.PARAMETER,
        source_bindings=sources(), limits=LIMITS, metadata_task=metadata_task(), overlaps=overlap,
        observation_url_rule='Canonical observation_task(name, day, uniquely selected metadata series ID)',
        pagination='No automatic follow; any next link or incomplete matched count stops this packet',
        old_legacy_attempts_exhausted=True, legacy_ancestry=ancestry,
        modern_approval_candidate='Approved and empty/null other qualifier; diagnostic and unadopted',
        **FLAGS)


class WireReader:
    """Private finite-cap adaptation of the qualified legacy wire reader.

    Counts HTTP status/header and native body framing before HTTPResponse
    decoding. No global legacy limits are changed.
    """
    def __init__(self, stream, budget, body_cap, sock=None):
        self.stream, self.budget, self.body_cap, self.sock = stream, budget, body_cap, sock
        self.header, self.header_n, self.body_n = True, 0, 0

    def _read(self, method, n=-1):
        require(time.monotonic() < self.budget['deadline'], 'Finite wall-time reached')
        cap = LIMITS['response_header_bytes'] if self.header else self.body_cap
        used = self.header_n if self.header else self.body_n
        require(used < cap, 'Per-response wire allowance exhausted')
        n = min(cap-used, n) if n >= 0 else cap-used
        if self.sock is not None and hasattr(self.sock, 'settimeout'):
            self.sock.settimeout(min(LIMITS['timeout_seconds'], max(.001, self.budget['deadline']-time.monotonic())))
        try:
            raw = getattr(self.stream, method)(n)
        except BaseException:
            part = 'header' if self.header else 'body'
            self.budget[part] += cap-used
            self.budget['uncertain_'+part] += cap-used
            self.budget['event']('wire_charge', part=part, observed_bytes=0, uncertain_bytes=cap-used)
            raise
        part = 'header' if self.header else 'body'
        if self.header:
            self.header_n += len(raw)
        else:
            self.body_n += len(raw)
        self.budget[part] += len(raw)
        if raw:
            self.budget['event']('wire_charge', part=part, observed_bytes=len(raw), uncertain_bytes=0)
        return raw

    def readline(self, n=-1):
        return self._read('readline', n)

    def read(self, n=-1):
        cap = LIMITS['response_header_bytes'] if self.header else self.body_cap
        used = self.header_n if self.header else self.body_n
        require(used < cap, 'Per-response wire allowance exhausted')
        target = min(n, cap-used) if n >= 0 else cap-used
        result = bytearray()
        while len(result) < target:
            raw = self._read('read', target-len(result))
            if not raw:
                break
            result.extend(raw)
        return bytes(result)

    def readinto(self, target):
        raw = self.read(len(target))
        target[:len(raw)] = raw
        return len(raw)

    def __getattr__(self, key):
        return getattr(self.stream, key)


def request_once(task, budget, connection_factory=None):
    require(time.monotonic() < budget['deadline'], 'Finite request wall-time reached')
    require(task in budget['tasks'], 'Request outside exact frozen plan')
    parsed = urlparse(task['url'])
    require(parsed.scheme == 'https' and parsed.netloc == 'api.waterdata.usgs.gov' and
            parsed.path in ('/ogcapi/v1/collections/time-series-metadata/items',
                            '/ogcapi/v1/collections/continuous/items') and not parsed.fragment,
            'Only declared modern USGS source paths are allowed')
    require(task['url'] not in budget['attempt_urls'], 'No automatic or aliased retry')
    cap = task['max_body_bytes']
    require(budget['attempts'] < LIMITS['attempts'] and budget['body']+cap <= LIMITS['body_wire_bytes']
            and budget['header']+LIMITS['response_header_bytes'] <= LIMITS['header_bytes'],
            'Finite cumulative allowance exhausted')
    budget['attempts'] += 1
    budget['attempt_urls'].add(task['url'])
    budget['event']('request', method='GET', url=task['url'], body_wire_reservation=cap,
                    header_reservation=LIMITS['response_header_bytes'])
    connection = response = reader = None
    clean = header_complete = False
    started_body, started_header = budget['body'], budget['header']
    try:
        def response_class(sock, **kwargs):
            class UnbufferedSocket:
                def makefile(self, mode):
                    return sock.makefile(mode, buffering=0)
            obj = http.client.HTTPResponse(UnbufferedSocket(), **kwargs)
            original = obj.begin
            def begin():
                nonlocal reader, header_complete
                reader = WireReader(obj.fp, budget, cap, sock)
                obj.fp = reader
                try:
                    result = original()
                    header_complete = True
                    return result
                finally:
                    reader.header = False
            obj.begin = begin
            return obj
        connection = (connection_factory or http.client.HTTPSConnection)(parsed.hostname,
            timeout=min(LIMITS['timeout_seconds'], max(.001, budget['deadline']-time.monotonic())),
            context=ssl.create_default_context())
        connection.response_class = response_class
        connection.request('GET', parsed.path+'?'+parsed.query, headers=dict(
            Accept='application/geo+json, application/json',
            **{'Accept-Encoding': 'identity', 'Connection': 'close',
               'User-Agent': 'Project1-USGS-modern-finite-overlap/1.0'}))
        response = connection.getresponse()
        headers = dict(response.headers)
        budget['event']('response_headers', url=task['url'], status=response.status, headers=headers)
        require(response.status == 200 and not response.headers.get('Location') and
                not response.headers.get('Retry-After'), 'Unsuccessful, redirect or rate-limit response; no retry')
        require(response.headers.get('Content-Encoding') in (None, '', 'identity'), 'Compressed response refused')
        require(all(len(response.headers.get_all(key, [])) <= 1 for key in
                    ('Content-Length', 'Transfer-Encoding', 'Content-Encoding', 'Location', 'Retry-After')),
                'Ambiguous framing header')
        transfer, declared = response.headers.get('Transfer-Encoding'), response.headers.get('Content-Length')
        require(transfer in (None, 'chunked') and not (transfer and declared), 'Ambiguous or unsupported framing')
        require(declared is None or declared.isdecimal() and 0 < int(declared) <= cap,
                'Declared body exceeds finite allowance')
        body = bytearray()
        while True:
            require(time.monotonic() < budget['deadline'], 'Finite body wall-time reached')
            raw = response.read(16384)
            if not raw:
                break
            body.extend(raw)
        require(bool(body) and (declared is None or int(declared) == len(body)), 'Empty or truncated source body')
        clean = True
        return bytes(body), headers
    finally:
        if not clean:
            uncertain = max(0, cap-(budget['body']-started_body))
            budget['body'] += uncertain
            budget['uncertain_body'] += uncertain
            if uncertain:
                budget['event']('wire_charge', part='body', observed_bytes=0, uncertain_bytes=uncertain,
                                reason='nonclean_response_reserved_body_remainder')
        if not header_complete:
            uncertain = max(0, LIMITS['response_header_bytes']-(budget['header']-started_header))
            budget['header'] += uncertain
            budget['uncertain_header'] += uncertain
            if uncertain:
                budget['event']('wire_charge', part='header', observed_bytes=0, uncertain_bytes=uncertain,
                                reason='unestablished_response_headers_reserved_remainder')
        budget['event']('request_settled', url=task['url'], cumulative_body_wire_bytes=budget['body'],
                        cumulative_header_bytes=budget['header'], uncertain_body_bytes=budget['uncertain_body'],
                        uncertain_header_bytes=budget['uncertain_header'])
        if response:
            response.close()
        if connection:
            connection.close()


def execute(plan_path, authorization_path, output, resource_guard, transport=request_once):
    p, a, output = read(plan_path), read(authorization_path), Path(output)
    require(a.get('kind') == KIND and a.get('root_review_approved') is True and
            a.get('plan') == identity(plan_path) and a.get('source_bindings') == sources() and
            a.get('output') == str(output.resolve()) and a.get('limits') == LIMITS,
            'Exact source-bound root authorization required')
    require(output.absolute() == output.resolve() and output.parent == STAGE and not output.exists(),
            'Exact fresh modern-overlap output required')
    require(datetime.now(timezone.utc) < gauge.utc_stamp(a.get('expires_utc')), 'Authorization expired')
    fresh = plan()
    require({k: v for k, v in p.items() if k != 'created_utc'} ==
            {k: v for k, v in fresh.items() if k != 'created_utc'}, 'Bound plan or source evidence changed')
    # Shared packet serialization is distinct from this campaign's permanent
    # single-use marker. Existing long-running collectors are not modified.
    packet_lock = (STAGE.parent/'packet.lock').open('a+b')
    fcntl.flock(packet_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    lock = (STAGE/'modern_overlap_campaign.lock').open('a+b')
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BaseException:
        packet_lock.close()
        lock.close()
        raise
    try:
        resource_guard(incoming=LIMITS['retained_bytes'])
        save(STAGE/'modern_overlap_authorization_used.json', dict(plan=identity(plan_path),
            authorization=identity(authorization_path), started_utc=now()))
        output.mkdir()
        def event(event, **fields):
            with (output/'requests.jsonl').open('ab') as handle:
                handle.write((json.dumps(dict(at_utc=now(), event=event, **fields), sort_keys=True)+'\n').encode())
                handle.flush()
                os.fsync(handle.fileno())
        def retained_guard(incoming):
            total = sum(path.stat().st_size for path in STAGE.rglob('*') if path.is_file())
            require(total+incoming <= LIMITS['retained_bytes'], 'Modern packet retention allowance reached')
            resource_guard(incoming=incoming)
        seconds = min(LIMITS['execution_seconds'],
                      (gauge.utc_stamp(a['expires_utc'])-datetime.now(timezone.utc)).total_seconds())
        budget = dict(attempts=0, body=0, header=0, uncertain_body=0, uncertain_header=0,
            attempt_urls=set(), deadline=time.monotonic()+max(0, seconds), event=event,
            tasks=[p['metadata_task']])
        report = dict(kind=KIND, plan=identity(plan_path), authorization=identity(authorization_path),
            source_bindings=sources(), limits=LIMITS, status='HOLD', observations=[], **FLAGS)
        try:
            task = p['metadata_task']
            raw, headers = transport(task, budget)
            retained_guard(len(raw)+16384)
            path = output/'series_metadata.response.json'
            report['metadata_response'] = save_raw(path, raw)
            report['selected_series'] = select_series(json.loads(raw))
            for overlap in p['overlaps']:
                task = observation_task(overlap['name'], overlap['day'], report['selected_series']['time_series_id'])
                budget['tasks'].append(task)
                raw, headers = transport(task, budget)
                retained_guard(len(raw)+32768)
                path = output/(overlap['name']+'.response.json')
                response_ref = save_raw(path, raw)
                row = dict(name=overlap['name'], day=overlap['day'], task=task, response=response_ref)
                # Persist the raw response identity even if parsing later fails.
                report['observations'].append(row)
                samples, meta = parse_observations(json.loads(raw), overlap['day'], report['selected_series'])
                row.update(parsing=meta, comparison=compare_day(samples, overlap['day'], overlap['legacy']))
                require(row['comparison']['modern_daily']['qualification_complete'],
                        'Modern overlap day lacks valid complete UTC quadrature support')
            report['status'] = 'passed_interface_overlap_qualification'
        except Exception as error:
            report.update(status='HOLD', error_type=type(error).__name__, error=str(error))
        report.update(finished_utc=now(), request_attempts=budget['attempts'],
            response_body_wire_bytes=budget['body'], response_header_bytes=budget['header'],
            uncertain_body_bytes=budget['uncertain_body'], uncertain_header_bytes=budget['uncertain_header'])
        try:
            retained_guard(32768)
        except Exception as error:
            report.update(status='HOLD', resource_failure=str(error))
        save(output/'receipt.json', report)
        return report
    finally:
        fcntl.flock(lock, fcntl.LOCK_UN)
        lock.close()
        fcntl.flock(packet_lock, fcntl.LOCK_UN)
        packet_lock.close()


def cumulative_spend(rows):
    """Recover settled exposure without resetting the first metadata attempt."""
    costs = dict(attempts=0, body=0, header=0, uncertain_body=0, uncertain_header=0)
    urls, open_url = [], None
    for row in rows:
        event = row.get('event')
        if event == 'request':
            require(open_url is None and row['method'] == 'GET' and row['url'] not in urls,
                    'Open, duplicate or unexpected ancestral request')
            open_url = row['url']; urls.append(open_url); costs['attempts'] += 1
        elif event == 'wire_charge':
            require(open_url is not None and row['part'] in ('header', 'body'), 'Unowned wire charge')
            observed, uncertain = row['observed_bytes'], row['uncertain_bytes']
            require(type(observed) is int and type(uncertain) is int and min(observed, uncertain) >= 0,
                    'Invalid ancestral wire charge')
            costs[row['part']] += observed+uncertain
            costs['uncertain_'+row['part']] += uncertain
        elif event == 'request_settled':
            require(row['url'] == open_url and row['cumulative_body_wire_bytes'] == costs['body'] and
                    row['cumulative_header_bytes'] == costs['header'] and
                    row['uncertain_body_bytes'] == costs['uncertain_body'] and
                    row['uncertain_header_bytes'] == costs['uncertain_header'], 'Ancestral settlement differs')
            open_url = None
        else:
            require(event == 'response_headers' and row['url'] == open_url, 'Unknown or unowned ancestor event')
    require(open_url is None, 'Unsettled ancestral request')
    return costs, urls


def continuation_plan():
    old_plan_path = STAGE/'plan.r01.json'
    receipt_path, ledger_path = STAGE/'capture.r01/receipt.json', STAGE/'capture.r01/requests.jsonl'
    authorization_path, marker_path = STAGE/'authorization.r01.json', STAGE/'modern_overlap_authorization_used.json'
    p, receipt, auth, marker = [read(path) for path in (old_plan_path, receipt_path, authorization_path, marker_path)]
    require(p['kind'] == receipt['kind'] == auth['kind'] == KIND and
            auth['root_review_approved'] is True and
            p['source_bindings'] == receipt['source_bindings'] == auth['source_bindings'],
            'Original reviewed campaign identity or frozen sources differ')
    for ref in p['source_bindings']:
        previous.checked(ref)
    for item in p['overlaps']:
        previous.checked(item['legacy']['receipt']); previous.checked(item['legacy']['response'])
    for ref in p['legacy_ancestry']:
        previous.checked(ref)
    require(receipt['plan'] == auth['plan'] == marker['plan'] == identity(old_plan_path) and
            receipt['authorization'] == marker['authorization'] == identity(authorization_path),
            'Original plan/authorization ancestry differs')
    require(receipt['status'] == 'HOLD' and receipt['error'] == 'Instantaneous series has an aggregate statistic'
            and receipt['observations'] == [] and p['limits'] == receipt['limits'] == auth['limits'] == LIMITS,
            'Only the retained initial metadata-parser hold permits this continuation')
    raw = ledger_path.read_bytes()
    require(raw.endswith(b'\n'), 'Incomplete ancestral ledger')
    costs, urls = cumulative_spend([json.loads(line) for line in raw.splitlines()])
    require(costs == dict(attempts=receipt['request_attempts'], body=receipt['response_body_wire_bytes'],
            header=receipt['response_header_bytes'], uncertain_body=receipt['uncertain_body_bytes'],
            uncertain_header=receipt['uncertain_header_bytes']) and urls == [metadata_task()['url']],
            'Ancestral receipt and durable exposure differ')
    series = select_series(read(previous.checked(receipt['metadata_response'])))
    tasks = [dict(observation_task(row['name'], row['day'], series['time_series_id']), max_body_bytes=128*1024)
             for row in p['overlaps']]
    require(all(task['url'] not in urls for task in tasks) and costs['attempts']+len(tasks) <= LIMITS['attempts']
            and costs['body']+sum(task['max_body_bytes'] for task in tasks) <= LIMITS['body_wire_bytes'] and
            costs['header']+len(tasks)*LIMITS['response_header_bytes'] <= LIMITS['header_bytes'],
            'No original allowance remains for these unattempted URLs')
    return dict(kind=CONTINUATION_KIND, created_utc=now(), source_bindings=sources(), limits=LIMITS,
        parent_plan=identity(old_plan_path), parent_receipt=identity(receipt_path),
        parent_ledger=identity(ledger_path), parent_authorization=identity(authorization_path),
        parent_marker=identity(marker_path), metadata_response=receipt['metadata_response'],
        selected_series=series, prior_costs=costs, prior_attempt_urls=urls, overlaps=p['overlaps'],
        tasks=tasks, maximum_new_attempts=2, metadata_request_must_not_repeat=True,
        per_day_response_allowance_narrowed_to_128KiB_for_shared_retention=True, **FLAGS)


def continue_unattempted(plan_path, authorization_path, output, resource_guard, transport=request_once):
    p, a, output = read(plan_path), read(authorization_path), Path(output)
    require(a.get('kind') == CONTINUATION_KIND and a.get('root_review_approved') is True and
            a.get('plan') == identity(plan_path) and a.get('source_bindings') == sources() and
            a.get('output') == str(output.resolve()) and a.get('limits') == LIMITS and
            a.get('maximum_new_attempts') == 2, 'Exact source-bound continuation authorization required')
    require(output.absolute() == output.resolve() and output.parent == STAGE and not output.exists(),
            'Fresh exact continuation output required')
    require(datetime.now(timezone.utc) < gauge.utc_stamp(a.get('expires_utc')), 'Continuation authorization expired')
    fresh = continuation_plan()
    require({k: v for k, v in p.items() if k != 'created_utc'} ==
            {k: v for k, v in fresh.items() if k != 'created_utc'}, 'Continuation evidence changed')
    packet_lock = (STAGE.parent/'packet.lock').open('a+b')
    fcntl.flock(packet_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    lock = (STAGE/'modern_overlap_campaign.lock').open('a+b')
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        # The package already contains source and prior capture evidence. Charge
        # only the remaining own retention reserve, plus root's terminal reserve.
        retained = sum(path.stat().st_size for path in STAGE.rglob('*') if path.is_file())
        require(retained < LIMITS['retained_bytes'], 'Original retention allowance exhausted')
        resource_guard(incoming=LIMITS['retained_bytes']-retained)
        save(STAGE/'modern_overlap_continuation_used.json', dict(plan=identity(plan_path),
            authorization=identity(authorization_path), parent_marker=p['parent_marker'],
            cumulative_limits=LIMITS, maximum_new_attempts=2, started_utc=now()))
        output.mkdir()
        def event(event, **fields):
            with (output/'requests.jsonl').open('ab') as handle:
                handle.write((json.dumps(dict(at_utc=now(), event=event, **fields), sort_keys=True)+'\n').encode())
                handle.flush(); os.fsync(handle.fileno())
        def retained_guard(incoming):
            total = sum(path.stat().st_size for path in STAGE.rglob('*') if path.is_file())
            require(total+incoming <= LIMITS['retained_bytes'], 'Original modern packet retention reached')
            resource_guard(incoming=incoming)
        seconds = min(LIMITS['execution_seconds'],
                      (gauge.utc_stamp(a['expires_utc'])-datetime.now(timezone.utc)).total_seconds())
        budget = dict(p['prior_costs'], attempt_urls=set(p['prior_attempt_urls']),
            deadline=time.monotonic()+max(0, seconds), event=event, tasks=p['tasks'])
        report = dict(kind=CONTINUATION_KIND, plan=identity(plan_path), authorization=identity(authorization_path),
            source_bindings=sources(), limits=LIMITS, parent_receipt=p['parent_receipt'], parent_ledger=p['parent_ledger'],
            metadata_response=p['metadata_response'], selected_series=p['selected_series'],
            status='HOLD', observations=[], **FLAGS)
        try:
            for overlap, task in zip(p['overlaps'], p['tasks']):
                retained_guard(task['max_body_bytes']+32768)
                raw, headers = transport(task, budget)
                response_ref = save_raw(output/(overlap['name']+'.response.json'), raw)
                row = dict(name=overlap['name'], day=overlap['day'], task=task, response=response_ref)
                report['observations'].append(row)
                samples, meta = parse_observations(json.loads(raw), overlap['day'], p['selected_series'])
                row.update(parsing=meta, comparison=compare_day(samples, overlap['day'], overlap['legacy']))
                require(row['comparison']['modern_daily']['qualification_complete'],
                        'Modern overlap day lacks valid complete UTC quadrature support')
            report['status'] = 'passed_interface_overlap_qualification'
        except Exception as error:
            report.update(status='HOLD', error_type=type(error).__name__, error=str(error))
        report.update(finished_utc=now(), new_request_attempts=budget['attempts']-p['prior_costs']['attempts'],
            request_attempts=budget['attempts'], response_body_wire_bytes=budget['body'],
            response_header_bytes=budget['header'], uncertain_body_bytes=budget['uncertain_body'],
            uncertain_header_bytes=budget['uncertain_header'], metadata_request_repeated=False)
        try:
            retained_guard(32768)
        except Exception as error:
            report.update(status='HOLD', resource_failure=str(error))
        save(output/'receipt.json', report)
        return report
    finally:
        lock.close()
        packet_lock.close()
