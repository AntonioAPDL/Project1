#!/usr/bin/env python3
"""Offline, lossless qualifier-representation adapter for the retained 2010 month.

The original native archive, original HOLD and frozen downloader remain intact.
No network entry point is used and no qualifier's scientific meaning is inferred.
"""
from __future__ import annotations

from collections import Counter
import copy
import csv
import gzip
import hashlib
import io
import json
from pathlib import Path

import prepare_usgs_contrasting_months as packet
import physical_input_resources as resources

ROOT = resources.ROOT/'gauge'
OUTPUT = ROOT/'array_qualifier_reconciliation_r01'
NATIVE_SHA256 = '507660a3c006883d7c2a95b1bc3b6d47f0f3cba2e4594140168873946b471c05'
MAXIMUM_RETAINED_BYTES = 128*1024
require, read, identity, checked = packet.require, packet.read, packet.identity, packet.checked


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False,
                      allow_nan=False)


def adapt(payload):
    """Represent array qualifiers as reversible opaque JSON text in a private copy.

    No flag is semantically decoded. An array, including an empty array, remains
    non-null opaque evidence and is conservatively flagged by the unadopted
    no-other-qualifier candidate. Null and existing strings remain unchanged.
    """
    require(isinstance(payload, dict) and isinstance(payload.get('features'), list),
            'Native FeatureCollection required')
    result = copy.deepcopy(payload); changes = []; native_types = Counter()
    for feature in result['features']:
        require(isinstance(feature, dict) and isinstance(feature.get('properties'), dict),
                'Native feature properties required')
        properties = feature['properties']; qualifier = properties.get('qualifier')
        native_types[type(qualifier).__name__] += 1
        if qualifier is None or isinstance(qualifier, str): continue
        require(type(qualifier) is list and all(type(value) is str for value in qualifier),
                'Only native arrays of strings receive this adapter')
        encoded = canonical(qualifier)
        require(json.loads(encoded) == qualifier, 'Qualifier representation must be lossless')
        changes.append(dict(feature_id=feature.get('id'), timestamp=properties.get('time'),
            original_native_type='array', original_native_value=qualifier,
            parser_representation_type='string', parser_representation=encoded))
        properties['qualifier'] = encoded
    return result, dict(encoding='Canonical JSON array text, opaque to the legacy string parser',
        native_qualifier_type_counts=dict(native_types), changed_features=len(changes), changes=changes,
        string_and_null_qualifiers_unchanged=True, original_payload_not_mutated=True,
        empty_arrays_conservatively_remain_flagged=True,
        qualifier_semantics_decoded=False, quality_policy_adopted=False,
        legacy_91_meaning_resolved=False)


def analyze(raw, plan, task):
    require(hashlib.sha256(raw).hexdigest() == NATIVE_SHA256,
            'Only the exact retained January2010 native body is qualified')
    native = json.loads(raw); prepared, representation = adapt(native)
    require(representation['changed_features'] == 18 and
            representation['native_qualifier_type_counts'] == {'NoneType':2958, 'list':18},
            'Exact observed native qualifier types changed')
    days, summary = packet.analyze_month(prepared, plan, task)
    summary['native_qualifier_value_counts'] = dict(Counter(
        canonical(feature['properties'].get('qualifier')) for feature in native['features']))
    summary['normalized_qualifier_counts_are_parser_representations'] = True
    summary['numerical_operator_unchanged'] = True
    return days, summary, representation


def execute():
    require(not OUTPUT.exists(), 'Fresh offline reconciliation required; original HOLD is preserved')
    original_path = ROOT/'201001/receipt.json'; original_ref = identity(original_path)
    original = read(checked(original_ref))
    require(original['status'] == 'HOLD' and
            original['error'] == 'Native qualifier must be retained as a string or null' and
            original['month'] == '201001', 'Exact original qualifier-schema HOLD required')
    archive = original['native_archive']; native_path = checked(archive['gzip'])
    require(native_path.stat().st_size <= 1024**2, 'Bound compressed native month required')
    with gzip.open(native_path, 'rb') as stream:
        raw = stream.read(packet.LIMITS['response_body_wire_bytes']+1)
    require(len(raw) == archive['uncompressed_bytes'] <= packet.LIMITS['response_body_wire_bytes'] and
            hashlib.sha256(raw).hexdigest() == archive['uncompressed_sha256'] == NATIVE_SHA256,
            'Retained native body hash or size differs')
    plan_path = resources.ROOT/'gauge.plan.json'; plan_ref = identity(plan_path); plan = read(checked(plan_ref))
    require(plan['kind'] == packet.KIND and plan['source_bindings'] == packet.sources(),
            'Exact frozen packet source closure required')
    task = next(task for task in plan['tasks'] if task['name'] == '201001')
    require(task == original['task'], 'Exact retained January2010 task required')
    sources = [identity(__file__), identity(resources.__file__), *packet.sources()]
    resources.guard(MAXIMUM_RETAINED_BYTES, packet='gauge')
    OUTPUT.mkdir()
    days, summary, representation = analyze(raw, plan, task)
    buffer = io.StringIO(newline=''); writer = csv.DictWriter(buffer, fieldnames=list(days[0]))
    writer.writeheader(); writer.writerows(days); table = buffer.getvalue().encode()
    require(len(table) <= 32768, 'Compact daily table required')
    resources.guard(len(table)+65536, packet='gauge')
    daily_ref = packet.modern.save_raw(OUTPUT/'utc_days.csv', table)
    report = dict(kind='usgs_opaque_array_qualifier_offline_reconciliation_v1',
        status='DIAGNOSTIC_MONTH_RECONCILED', original_receipt=original_ref,
        original_status_preserved='HOLD', original_native_archive=archive, plan=plan_ref,
        source_bindings=sources, representation=representation, summary=summary,
        daily_table=daily_ref, maximum_retained_bytes=MAXIMUM_RETAINED_BYTES,
        numerical_operator_unchanged=True, new_network_requests=0, old_requests_retried=0,
        original_sources_and_authorities_modified=False, **packet.FLAGS)
    body=(json.dumps(report, indent=2,sort_keys=True,allow_nan=False)+'\n').encode()
    require(len(table)+len(body) <= MAXIMUM_RETAINED_BYTES, 'Offline reconciliation retention ceiling reached')
    resources.save(OUTPUT/'receipt.json', report, packet='gauge')
    require(identity(original_path) == original_ref and identity(native_path) == archive['gzip'],
            'Original qualifier HOLD or native evidence changed')
    return report


if __name__ == '__main__':
    result=execute()
    print(json.dumps(dict(status=result['status'], requested_days=result['summary']['requested_days'],
        numerically_complete_days=result['summary']['numerically_complete_days'],
        approved_no_other_flag_candidate_days=result['summary']['approved_no_other_flag_candidate_days'],
        native_points=result['summary']['native_points'], new_network_requests=0, source_adopted=False)))
