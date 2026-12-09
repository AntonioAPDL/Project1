#!/usr/bin/env python3
"""One explicit parent acquisition and strict native GRIB audit; no fallback.

Default is offline. The exact finite GET requires a separately frozen root
authorization after the two-HEAD diagnostic. Original evidence remains intact.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import sys
from urllib.error import HTTPError
from urllib.request import Request

import gefs_exact_parent_diagnostic as h

EXPECTED = 10076160
ETAG = '"47872a100e1b037122154d3dfa3cea32"'
STAMP = '2021-10-04T14:28:31+00:00'
BODY_CAP = 16*1024**2
RETAINED_CAP = 32*1024**2
FIELD_CAP = 2*1024**2


def scan_grib2(raw):
    """Literal consecutive boundaries; refuse padding, truncation and multifield.

    Complete prefix messages remain diagnostic evidence when a later boundary
    fails. No selected ranges are thereby qualified.
    """
    rows, position, problem = [], 0, None
    while position < len(raw):
        if len(rows) >= 512:
            problem = {'offset': position, 'reason': 'message_count_cap'}; break
        if len(raw)-position < 20 or raw[position:position+4] != b'GRIB' or raw[position+7] != 2:
            problem = {'offset': position, 'reason': 'missing_or_non_GRIB2_header'}; break
        size = int.from_bytes(raw[position+8:position+16], 'big')
        if size < 20 or position+size > len(raw):
            problem = {'offset': position, 'reason': 'declared_message_exceeds_parent_or_too_short',
                       'declared_bytes': size, 'available_bytes': len(raw)-position}; break
        end = position+size
        if raw[end-4:end] != b'7777':
            problem = {'offset': position, 'reason': 'missing_message_terminator'}; break
        sections, cursor, invalid = [], position+16, None
        while cursor < end-4:
            if end-4-cursor < 5:
                invalid = 'incomplete_section_header'; break
            section_size = int.from_bytes(raw[cursor:cursor+4], 'big')
            number = raw[cursor+4]
            if section_size < 5 or cursor+section_size > end-4:
                invalid = 'invalid_section_boundary'; break
            sections.append(number); cursor += section_size
        single = sections in ([1, 3, 4, 5, 6, 7], [1, 2, 3, 4, 5, 6, 7]) and invalid is None and cursor == end-4
        rows.append({'ordinal': len(rows)+1, 'start': position, 'end': end-1, 'bytes': size,
            'sections': sections, 'single_field': single, 'section_problem': invalid})
        if not single:
            problem = {'offset': position, 'reason': 'multifield_or_unsupported_section_sequence',
                       'sections': sections, 'section_problem': invalid}; break
        position = end
    complete = problem is None and position == len(raw) and bool(rows)
    return {'complete_single_field_parent': complete, 'consumed_bytes': position,
            'parent_bytes': len(raw), 'messages': rows, 'problem': problem}


def retain_guard(root, extra=0):
    h.free_guard(root)
    size = sum(p.stat().st_size for p in root.rglob('*') if p.is_file())
    h.require(size+extra <= RETAINED_CAP, '32 MiB combined diagnostic retention cap required')


def load_decoder():
    # Import only the original frozen modules and verify every dependency first.
    frozen = h.read(h.CAMPAIGN/'source_freeze.json')
    for row in frozen['sources']:
        h.checked(row['original']); h.checked(row['frozen'])
    original = h.CAMPAIGN/'sources'
    sys.path.insert(0, str(original))
    import prepare_gefs_remaining_origins as collector
    h.require(Path(collector.__file__).resolve() == original/'prepare_gefs_remaining_origins.py',
              'Decoder must come from the original frozen collector')
    h.require(collector.daily.environment_evidence() == frozen['environment'],
              'Native decoder environment must match the original frozen environment')
    return collector


def decode_parent(raw, collector=None, describe=None):
    scan = scan_grib2(raw)
    if collector is None:
        collector = load_decoder()
    if describe is None:
        from eccodes import codes_get, codes_new_from_message, codes_release

        def describe(piece):
            handle = codes_new_from_message(piece)
            try:
                keys = ('shortName', 'typeOfLevel', 'dataDate', 'dataTime', 'perturbationNumber',
                        'startStep', 'endStep', 'units', 'totalLength')
                return {k: codes_get(handle, k) for k in keys}
            finally:
                codes_release(handle)

    candidates = {'SOILW': [], 'APCP': []}; decoded, problems = [], []
    for message in scan['messages']:
        if not message['single_field']:
            continue
        piece = raw[message['start']:message['end']+1]
        try:
            info = describe(piece)
            h.require(int(info['totalLength']) == len(piece), 'ecCodes/literal message lengths differ')
            h.require((int(info['dataDate']), int(info['dataTime']), int(info['perturbationNumber']), int(info['endStep']))
                      == (20211004, 0, 15, 588), 'Native parent contains a different issue/member/lead')
            decoded.append({**message, 'decoded': info})
            variable = {'soilw': 'SOILW', 'tp': 'APCP'}.get(info['shortName'])
            if variable:
                try:
                    surface = collector.prior.decode_surface_evidence(piece, variable)
                except ValueError as error:
                    # Other soil layers are not the requested top 0.1 m layer.
                    decoded[-1]['excluded_target_surface_reason'] = str(error)
                    continue
                candidates[variable].append((message, piece, surface))
        except Exception as error:
            problems.append({'ordinal': message['ordinal'], 'error_type': type(error).__name__, 'reason': str(error)})
    selected = []
    for variable in ('SOILW', 'APCP'):
        if len(candidates[variable]) != 1:
            problems.append({'short_name': variable, 'reason': 'exactly_one_native_target_required',
                             'count': len(candidates[variable])})
            continue
        message, piece, surface = candidates[variable][0]
        try:
            h.require(len(piece) <= FIELD_CAP, 'Original selected-field 2 MiB cap exceeded')
            numeric = collector.legacy.decode_message(piece, variable, 588)
            native = collector.daily.decode_source_evidence(piece, variable, '2021-10-04', 15, 588)
            h.require((numeric['grib_data_date'], numeric['grib_data_time'], numeric['grib_perturbation_number'])
                      == (20211004, 0, 15), 'Original decoder issue/member mismatch')
            h.require((numeric['start_step_hours'], numeric['end_step_hours']) ==
                      ((588, 588) if variable == 'SOILW' else (582, 588)),
                      'Selected native time interval differs from the original contract')
            selected.append({**message, 'short_name': variable,
                'level': '0-0.1 m below ground' if variable == 'SOILW' else 'surface',
                'literal_message_sha256': hashlib.sha256(piece).hexdigest(),
                'numeric': numeric, 'surface': surface, 'native': native})
        except Exception as error:
            problems.append({'short_name': variable, 'error_type': type(error).__name__, 'reason': str(error)})
    qualified = scan['complete_single_field_parent'] and not problems and len(selected) == 2
    return {'kind': 'gefs_one_parent_native_audit', 'status': 'qualified' if qualified else 'quarantined',
            'decoder_environment': collector.daily.environment_evidence(),
            'framing': scan, 'decoded_messages': decoded, 'problems': problems,
            'candidate_fields': selected, 'derived_ranges': selected if qualified else [],
            'parent_sha256': hashlib.sha256(raw).hexdigest(), 'parent_bytes': len(raw),
            'original_public_index_replaced': False, 'derived_index_existed_at_original_cutoff': False,
            'collector_resumption': False, 'source_adoption': False, 'model_fits_started': 0}


def preflight(root, *, require_root_authorization=True):
    plan = h.read(root/'native_exception_plan.json')
    h.require(plan['url'] == h.PARENT and plan['method'] == 'GET' and plan['range'] is None
        and plan['maximum_wire_attempts'] == 1 and plan['expected_body_bytes'] == EXPECTED
        and plan['maximum_response_body_bytes'] == BODY_CAP and plan['expected_etag'] == ETAG
        and plan['expected_last_modified'] == STAMP and plan['minimum_free_bytes'] == h.RESERVE
        and plan['maximum_retained_bytes'] == RETAINED_CAP and plan['selected_field_limit_unchanged'] == FIELD_CAP
        and plan['maximum_source_body_bytes_cumulative'] == 40000000000
        and plan['automatic_retry'] is False and plan['redirects'] is False and plan['timeouts_seconds'] == 30
        and plan['collector_resumption'] is False and plan['source_adoption'] is False
        and plan['model_fitting'] is False, 'Exact one-object diagnostic policy differs')
    receipt = h.read(h.checked(plan['head_receipt']))
    h.require(receipt['status'] == 'complete' and receipt['protected_unchanged'] is True
        and receipt['wire_attempts'] == 2 and receipt['body_bytes_charged'] == 0
        and receipt['combined_request_attempts'] == 57327 and receipt['combined_source_body_bytes'] == 299473744,
        'Expected settled two-HEAD diagnostic')
    h.checked(receipt['authorization']); h.checked(receipt['ledger']); h.checked(receipt['source'])
    auth = h.read(receipt['authorization']['path'])
    for record in auth['protected']:
        h.checked(record)
    current = h.evidence()
    h.require(current == {k: auth[k] for k in current}, 'Original stopped campaign changed')
    h.require(all(r['matches_frozen_inventory'] for r in receipt['pair_comparison']['objects']),
        'The two HEAD identities must match the exact frozen pair')
    h.require(receipt['combined_source_body_bytes']+EXPECTED <= plan['maximum_source_body_bytes_cumulative'],
        'Combined original/diagnostic source-body budget insufficient')
    h.require(receipt['combined_request_attempts']+1 <= current['original_limits']['maximum_total_attempts'],
        'Combined original/diagnostic attempt budget insufficient')
    retain_guard(root, EXPECTED+2*FIELD_CAP+256*1024)
    h.require(shutil.disk_usage(root).free >= h.RESERVE+RETAINED_CAP,
              '30 GiB reserve plus projected 32 MiB diagnostic retention required before wire')
    load_decoder()
    if require_root_authorization:
        root_auth = h.read(root/'native_authorization.json')
        h.require(root_auth['kind'] == 'gefs_one_parent_native_execution_authorization'
            and root_auth['root_review_approved'] is True
            and root_auth['plan'] == h.identity(root/'native_exception_plan.json')
            and root_auth['source'] == h.identity(Path(__file__))
            and root_auth['helper'] == h.identity(Path(h.__file__))
            and root_auth['head_ledger'] == receipt['ledger']
            and root_auth['original_evidence'] == auth['protected'],
            'Root-reviewed frozen GET authorization required')
    return plan, receipt, auth


def acquire_once(root, opener=None):
    plan, heads, old_auth = preflight(root)
    ledger = root/'native_requests.jsonl'
    # One lifetime acquisition, including crashes/errors; do not renew on restart.
    with ledger.open('xb') as stream:
        stream.flush(); os.fsync(stream.fileno())
    bodypath = root/'parent_response.grib'
    response, observed, failure, reserved, complete = None, 0, None, 0, False
    close_warning = None
    headers, body_identity = None, None
    h.append(ledger, {'event': 'request_started', 'url': h.PARENT, 'method': 'GET',
        'reserved_body_bytes': EXPECTED, 'body_ceiling': BODY_CAP, 'timeout_seconds': 30, 'retry': False})
    reserved = EXPECTED
    try:
        request = Request(h.PARENT, method='GET', headers={'Accept-Encoding': 'identity', 'If-Match': ETAG,
            'User-Agent': 'Project1-single-parent-native-diagnostic/1.0'})
        response = (h.public_opener() if opener is None else opener).open(request, timeout=30)
        headers = {k: response.headers.get(k) for k in
            ('Content-Length', 'Content-Encoding', 'ETag', 'Last-Modified', 'Date')}
        h.append(ledger, {'event': 'response_headers', 'url': h.PARENT, 'status': response.status, 'headers': headers})
        h.require(response.status == 200 and response.geturl() == h.PARENT, 'Exact parent GET HTTP200 without redirect required')
        h.require(headers['Content-Encoding'] in (None, 'identity'), 'Parent response encoding differs')
        h.require(int(headers['Content-Length']) == EXPECTED <= BODY_CAP, 'Parent exact declared length differs')
        h.require(headers['ETag'] == ETAG, 'Parent ETag differs')
        stamp = parsedate_to_datetime(headers['Last-Modified'])
        h.require(stamp.tzinfo is not None and stamp.astimezone(timezone.utc).isoformat() == STAMP,
                  'Parent Last-Modified differs')
        with bodypath.open('xb') as stream:
            while observed < EXPECTED:
                request_bytes = min(64*1024, EXPECTED-observed)
                block = response.read(request_bytes)
                h.require(isinstance(block, bytes) and 0 < len(block) <= request_bytes,
                          'Premature or invalid exact parent response body')
                observed += len(block)
                h.append(ledger, {'event': 'body_observed', 'bytes': len(block), 'observed_total': observed})
                stream.write(block); stream.flush(); os.fsync(stream.fileno())
            # HTTP Content-Length frames the body. Never request bytes beyond it.
        body_identity = h.identity(bodypath); complete = True
    except BaseException as error:
        failure = {'error_type': type(error).__name__, 'message': str(error)}
        if isinstance(error, HTTPError):
            response = error
    finally:
        if response is not None:
            try:
                response.close()
            except BaseException as error:
                close_warning = {'error_type': type(error).__name__, 'message': str(error),
                                 'phase': 'response_close_after_body' if complete else 'response_close'}
        # Header-only refusal read no body. A failed body read might internally
        # consume bytes before raising, so conservatively charge its reservation.
        charged = EXPECTED if bodypath.exists() and not complete else observed
        uncertain = max(0, charged-observed)
        h.append(ledger, {'event': 'request_settled', 'body_bytes_observed': observed,
            'body_bytes_charged': charged, 'uncertain_body_bytes': uncertain,
            'reserved_body_bytes_released': reserved})
    protected_unchanged = all(h.identity(r['path']) == r for r in old_auth['protected'])
    result = {'kind': 'gefs_one_parent_acquisition_receipt', 'status': 'complete' if complete else 'failed',
        'finished_utc': h.now(), 'error': failure, 'source': h.identity(Path(__file__)),
        'close_warning': close_warning, 'transport_clean': failure is None and close_warning is None,
        'authorization': h.identity(root/'native_authorization.json'), 'plan': h.identity(root/'native_exception_plan.json'),
        'head_receipt': h.identity(root/'head_receipt.json'), 'ledger': h.identity(ledger),
        'wire_attempts': 1, 'body_bytes_observed': observed, 'body_bytes_charged': charged,
        'uncertain_body_bytes': uncertain, 'response_headers': headers, 'parent_response': body_identity,
        'partial_response': h.identity(bodypath) if bodypath.exists() and not complete else None,
        'combined_request_attempts': heads['combined_request_attempts']+1,
        'combined_source_body_bytes': heads['combined_source_body_bytes']+charged,
        'combined_observed_body_bytes': heads['combined_source_body_bytes']+observed,
        'protected_unchanged': protected_unchanged, 'original_collector_ledger_changed': False,
        'future_resumption_must_inherit_diagnostic_counters': True,
        'collector_resumption': False, 'source_adoption': False, 'model_fits_started': 0}
    h.immutable(root/'native_acquisition_receipt.json', result)
    h.require(protected_unchanged, 'Original evidence changed during parent diagnostic')
    retain_guard(root)
    return result


def audit(root):
    receipt = h.read(root/'native_acquisition_receipt.json')
    h.require(receipt['status'] == 'complete', 'Complete bound parent response required for audit')
    parent = h.checked(receipt['parent_response'])
    result = decode_parent(parent.read_bytes())
    result['acquisition_receipt'] = h.identity(root/'native_acquisition_receipt.json')
    result['parent_response'] = receipt['parent_response']
    result['source'] = h.identity(Path(__file__))
    result['original_public_index'] = next(r for r in h.read(root/'authorization.json')['protected']
                                          if r['path'].endswith('.idx'))
    if result['status'] == 'qualified':
        raw = parent.read_bytes()
        directory = root/'selected_messages'; directory.mkdir(exist_ok=True)
        for field in result['derived_ranges']:
            piece = raw[field['start']:field['end']+1]
            path = directory/(field['short_name']+'.grib')
            if path.exists():
                h.require(path.read_bytes() == piece, 'Existing literal selected slice changed')
            else:
                with path.open('xb') as stream:
                    stream.write(piece); stream.flush(); os.fsync(stream.fileno())
            field['retained_literal_message'] = h.identity(path)
    h.immutable(root/'native_audit.json', result)
    retain_guard(root)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase', choices=('plan', 'preflight', 'acquire', 'audit'), nargs='?', default='plan')
    args = parser.parse_args(argv)
    if args.phase == 'plan':
        value = h.read(h.RUNTIME/'native_exception_plan.json')
    elif args.phase == 'preflight':
        plan, heads, _ = preflight(h.RUNTIME, require_root_authorization=False)
        value = {'status': 'preflight_passed', 'plan': plan, 'head_receipt': h.identity(h.RUNTIME/'head_receipt.json')}
    elif args.phase == 'acquire':
        value = acquire_once(h.RUNTIME)
    else:
        value = audit(h.RUNTIME)
    print(json.dumps(value, indent=2, sort_keys=True))
    return 0 if value.get('status') not in ('failed', 'quarantined') else 2


if __name__ == '__main__':
    raise SystemExit(main())
