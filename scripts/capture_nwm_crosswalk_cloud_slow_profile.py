#!/usr/bin/env python3
"""One separately admitted 240-second profile after the retained 90-second stop.

No earlier source or authority is edited. The exact object URL, finite body
limits and no-follow policy are preserved; the old full charge remains spent.
"""
from datetime import datetime, timedelta, timezone
import hashlib
import importlib.util
import json
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import shared_release_resources as resources

KIND = 'targeted_nwm_crosswalk_cloud_slow_capture_v1'
CLOUD_SOURCE_SHA256 = 'd63d0f95262dd224a66260c55a288e4797c67b9b3e3caa279709c3360eaa7174'
OLD = resources.ROOT/'nwm/cloud_r01/receipt.json'
OUTPUT = resources.ROOT/'nwm/cloud_r02'
SECONDS = 240
EXPIRY_MARGIN_SECONDS = 30


def checked(ref, maximum=16384):
    p = Path(ref['path'])
    resources.require(p.is_file() and not p.is_symlink() and p.stat().st_size <= maximum,
        'Bound regular slower-profile prerequisite required')
    raw = p.read_bytes()
    resources.require(len(raw) == ref['bytes'] and hashlib.sha256(raw).hexdigest() == ref['sha256'],
        'Slower-profile prerequisite identity changed')
    return raw


def signed_expiry(url):
    """Read only signature timing fields; never print or transform the query."""
    q = parse_qs(urlparse(url).query, keep_blank_values=True)
    forms = []
    for prefix in ('X-Amz', 'X-Goog'):
        if prefix+'-Date' in q or prefix+'-Expires' in q:
            resources.require(len(q.get(prefix+'-Date', [])) == len(q.get(prefix+'-Expires', [])) == 1,
                'Unambiguous signed-date and duration required')
            text = q[prefix+'-Expires'][0]
            resources.require(text.isdecimal() and 0 < int(text) <= 604800,
                'Finite signed-URL duration required')
            initial = datetime.strptime(q[prefix+'-Date'][0], '%Y%m%dT%H%M%SZ').replace(tzinfo=timezone.utc)
            forms.append(initial+timedelta(seconds=int(text)))
    if 'Expires' in q:
        resources.require(len(q['Expires']) == 1 and q['Expires'][0].isdecimal(),
            'Unambiguous signed epoch expiry required')
        forms.append(datetime.fromtimestamp(int(q['Expires'][0]), timezone.utc))
    resources.require(len(forms) == 1, 'One supported signed-URL expiry required')
    return forms[0]


def namespace(source_ref):
    raw = checked(source_ref, 2*1024**2)
    resources.require(hashlib.sha256(raw).hexdigest() == CLOUD_SOURCE_SHA256,
        'Reviewed frozen 90-second cloud adapter required')
    spec = importlib.util.spec_from_file_location('_private_nwm_cloud_240second_profile', source_ref['path'])
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    resources.require(resources.identity(module.__file__) == source_ref, 'Frozen cloud adapter changed while loading')
    original_authority = module.authority
    module.KIND = KIND
    module.OUTPUT = OUTPUT
    module.authority = authority
    return module, original_authority


def authority():
    old_ref = resources.identity(OLD)
    old = json.loads(checked(old_ref))
    resources.require(old.get('kind') == 'targeted_nwm_crosswalk_cloud_capture_v1'
        and old['status'] == 'HOLD' and old['response']['status'] == 200
        and old['accounting_settled'] is True and old['full_native_response_retained'] is False
        and old['costs'] == dict(body=614400, header=1079, uncertain_body=222880, uncertain_header=0),
        'Exact retained finite-stop accounting required')
    prior = json.loads(checked(old['authority']))
    resources.require(prior['seconds'] == 90 and prior['body_cap'] == 600*1024
        and prior['header_cap'] == 16384, 'Earlier profile limits changed')
    module, original_authority = namespace(prior['source'])
    a = original_authority()
    resources.require(a['url'] == prior['url'] and a['transport_source'] == prior['transport_source']
        and a['delivery_adapter_source'] == prior['delivery_adapter_source'], 'Changed object or previous adapters')
    expiry = signed_expiry(a['url'])
    resources.require((expiry-datetime.now(timezone.utc)).total_seconds() >= SECONDS+EXPIRY_MARGIN_SECONDS,
        'Signed object URL leaves insufficient room for the240-second package')
    a.update(kind=KIND, source=resources.identity(__file__), cloud_adapter_source=prior['source'],
        prior_failed_capture=old_ref, prior_failed_authority=old['authority'],
        prior_failed_costs=old['costs'], seconds=SECONDS, output=str(OUTPUT),
        signed_object_expiry_utc=expiry.isoformat(), signed_expiry_margin_seconds=EXPIRY_MARGIN_SECONDS,
        expires_utc=min(expiry, datetime.fromisoformat(a['expires_utc'])).isoformat(),
        changed_precondition='Measured499332-byte object throughput exceeded90-second profile; one240-second package preserves all earlier charges')
    return a


def execute(path):
    a = json.loads(Path(path).read_text())
    resources.require(a == authority(), 'Exact slower cloud-profile authority required')
    module, _ = namespace(a['cloud_adapter_source'])
    return module.execute(path)
