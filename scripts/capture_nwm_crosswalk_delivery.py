#!/usr/bin/env python3
"""One separately admitted delivery GET derived from the retained HTTP302.

The server's exact delivery query stays in private runtime evidence. A private
namespace reuses the frozen finite transport with a narrowly injected URL
validator/request-target adapter. Earlier captures and their costs remain
unchanged; the transport does not follow another redirect.
"""
from datetime import datetime, timezone
import gzip
import hashlib
import importlib.util
import json
import os
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import urljoin, urlparse

import shared_release_resources as resources


KIND = 'targeted_nwm_crosswalk_delivery_capture_v1'
RESOURCE = 'd154f19f762c4ee9b74be55f504325d3'
CANONICAL_URL = f'https://www.hydroshare.org/resource/{RESOURCE}/data/contents/RouteLinks.tar.gz/'
DELIVERY_PATH = f'/django_irods/rest_download/{RESOURCE}/data/contents/RouteLinks.tar.gz'
TRANSPORT_SHA256 = '51b56f61c72c164cd85543bc251c7d364903c3f52543ae882041a09aeaa3a2f5'
OLD = resources.ROOT/'nwm/crosswalk_canonical_r01/receipt.json'
OUTPUT = resources.ROOT/'nwm/delivery_r01'
INJECTION_ID = 'exact_retained_delivery_url_and_opaque_query_request_target_v1'


def checked(ref, maximum=16384):
    path = Path(ref['path'])
    resources.require(path.is_file() and not path.is_symlink() and path.stat().st_size <= maximum,
        'Bound regular delivery prerequisite required')
    raw = path.read_bytes()
    resources.require(len(raw) == ref['bytes'] and hashlib.sha256(raw).hexdigest() == ref['sha256'],
        'Delivery prerequisite identity changed')
    return raw


def delivery_url(location):
    resources.require(isinstance(location, str) and bool(location)
        and all(ord(char) > 32 and ord(char) != 127 for char in location),
        'Explicit server delivery Location required')
    url = urljoin(CANONICAL_URL, location)
    parsed = urlparse(url)
    resources.require(parsed.scheme == 'https' and parsed.netloc == 'www.hydroshare.org'
        and parsed.path == DELIVERY_PATH and bool(parsed.query) and not parsed.fragment
        and not any(char in parsed.path for char in ('%', '\\')),
        'Server delivery route outside the exact published resource')
    return url


def load_transport(ref, exact_url):
    """Keep the global/original URL validator and all prior source bytes intact."""
    raw = checked(ref, 2*1024**2)
    resources.require(hashlib.sha256(raw).hexdigest() == TRANSPORT_SHA256,
        'Reviewed frozen delivery transport required')
    spec = importlib.util.spec_from_file_location('_private_nwm_delivery_transport', ref['path'])
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    resources.require(resources.identity(module.__file__) == ref, 'Frozen transport changed during loading')
    # Frozen fetch uses its validator's .path as the HTTP request target. Keep
    # the original query bytes, rather than allowing a parser to discard them.
    def exact_request_target(url):
        resources.require(url == exact_url and delivery_url(url) == exact_url,
            'Only the exact bound delivery URL is permitted')
        parsed = urlparse(url)
        return SimpleNamespace(hostname=parsed.hostname, path=parsed.path+'?'+parsed.query)
    module.valid_url = exact_request_target
    return module


def prerequisite():
    old_ref = resources.identity(OLD)
    old = json.loads(checked(old_ref))
    resources.require(old.get('kind') == 'targeted_nwm_crosswalk_canonical_capture_v1'
        and old.get('accounting_settled') is True and old.get('full_native_response_retained') is True
        and old['response']['status'] == 302 and old['costs']['body'] == 0
        and old['costs']['uncertain_body'] == old['costs']['uncertain_header'] == 0,
        'Retained settled canonical HTTP302 required')
    prior_authority = json.loads(checked(old['authority']))
    resources.require(prior_authority.get('kind') == 'targeted_nwm_crosswalk_canonical_capture_v1'
        and prior_authority.get('url') == CANONICAL_URL
        and prior_authority.get('attempts') == 1 and prior_authority.get('redirects') is False,
        'Canonical prerequisite authority differs')
    matches = [value for key, value in old['response']['headers'].items() if key.lower() == 'location']
    resources.require(len(matches) == 1, 'Exactly one retained delivery Location required')
    url = delivery_url(matches[0])
    checked(prior_authority['wire'], 2*1024**2)
    transport = load_transport(prior_authority['transport_source'], url)
    return old_ref, old['authority'], url, prior_authority['transport_source'], transport


def authority():
    old_ref, old_authority, url, transport_ref, transport = prerequisite()
    # Reuse the original numerical/resource limits, then declare this distinct
    # route, adapter, source namespace and exclusive output prospectively.
    a = transport.authority(url, 'crosswalk_r01', body_cap=600*1024)
    a.update(kind=KIND, source=resources.identity(__file__), transport_source=transport_ref,
        transport_validator_adapter=INJECTION_ID, prior_redirect=old_ref,
        prior_redirect_authority=old_authority, output=str(OUTPUT),
        changed_precondition='Exact server-provided delivery route from settled canonical HTTP302; earlier attempts remain spent')
    return a


def execute(path):
    a = json.loads(Path(path).read_text())
    resources.require(a == authority(), 'Exact delivery follow-up authority required')
    resources.require(datetime.now(timezone.utc) < datetime.fromisoformat(a['expires_utc']), 'Authority expired')
    resources.require(not OUTPUT.exists(), 'Delivery packet already attempted')
    transport = load_transport(a['transport_source'], a['url'])
    with resources.packet_lock():
        resources.guard(a['retained_cap'], packet='nwm')
        OUTPUT.mkdir()
        ledger = OUTPUT/'requests.jsonl'
        with ledger.open('xb'):
            pass
        def event(kind, **fields):
            raw = (json.dumps(dict(event=kind, at_utc=datetime.now(timezone.utc).isoformat(), **fields),
                sort_keys=True)+'\n').encode()
            resources.require(ledger.stat().st_size+len(raw) <= a['ledger_cap'], 'Finite durable delivery ledger exceeded')
            with ledger.open('ab') as handle:
                handle.write(raw)
                handle.flush()
                os.fsync(handle.fileno())
        result = None
        failure = None
        try:
            result = transport.fetch(a, event)
        except Exception as exc:
            failure = type(exc).__name__
        capture = result['capture'] if result else dict(body=b'', status=None, headers={})
        raw = capture.pop('body')
        packed = gzip.compress(raw, mtime=0)
        if result:
            failure = result['failure']
        resources.require(len(packed) <= a['body_cap']+1024, 'Delivery native gzip bound exceeded')
        native = OUTPUT/'response.gz'
        with native.open('xb') as handle:
            handle.write(packed)
            handle.flush()
            os.fsync(handle.fileno())
        receipt = dict(kind=KIND, status='CAPTURED' if result and not failure and capture['status'] == 200 else 'HOLD',
            authority=resources.identity(path), native=resources.identity(native), body_bytes=len(raw),
            response=capture, ledger=resources.identity(ledger), failure=failure,
            costs={key: result[key] for key in ('body', 'header', 'uncertain_body', 'uncertain_header')} if result else None,
            accounting_settled=result is not None,
            unsettled_cap_exposure=None if result else dict(body=a['body_cap'], header=a['header_cap']),
            full_native_response_retained=result is not None and not failure,
            earlier_redirect_attempts_preserved=True, no_following=True, source_adopted=False, model_fits_started=0)
        encoded = (json.dumps(receipt, indent=2, sort_keys=True, allow_nan=False)+'\n').encode()
        resources.require(sum(item.stat().st_size for item in OUTPUT.iterdir())+len(encoded) <= a['retained_cap'],
            'Delivery packet retention bound exceeded')
        resources.save(OUTPUT/'receipt.json', receipt, packet='nwm')
        return receipt
