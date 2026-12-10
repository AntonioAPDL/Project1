#!/usr/bin/env python3
"""One bound cloud-object delivery GET; signed queries remain private runtime data.

Reuse the frozen delivery executor and frozen finite transport privately. The
two earlier redirect requests remain spent; a further redirect stops here.
"""
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
from pathlib import Path
from urllib.parse import urlparse

import shared_release_resources as resources

KIND = 'targeted_nwm_crosswalk_cloud_capture_v1'
RESOURCE = 'd154f19f762c4ee9b74be55f504325d3'
HOST = 'storage.googleapis.com'
OBJECT_PATH = f'/hydroshare-403701-prod-cloud-native-published/{RESOURCE}/data/contents/RouteLinks.tar.gz'
DELIVERY_ADAPTER_SHA256 = 'a0b2d4f8a6c409f7dbc640264f01d985e4cac946223a511345a847b15233355a'
OLD = resources.ROOT/'nwm/delivery_r01/receipt.json'
OUTPUT = resources.ROOT/'nwm/cloud_r01'
INJECTION_ID = 'exact_retained_cloud_object_url_and_opaque_query_request_target_v1'


def checked(ref, maximum=16384):
    p = Path(ref['path'])
    resources.require(p.is_file() and not p.is_symlink() and p.stat().st_size <= maximum,
        'Bound regular cloud prerequisite required')
    raw = p.read_bytes()
    resources.require(len(raw) == ref['bytes'] and hashlib.sha256(raw).hexdigest() == ref['sha256'],
        'Cloud prerequisite identity changed')
    return raw


def cloud_url(value):
    resources.require(isinstance(value, str) and bool(value)
        and all(ord(char) > 32 and ord(char) != 127 for char in value), 'Explicit cloud delivery Location required')
    p = urlparse(value)
    resources.require(p.scheme == 'https' and p.netloc == HOST and p.path == OBJECT_PATH
        and bool(p.query) and not p.fragment and not any(char in p.path for char in ('%', '\\')),
        'Cloud delivery outside exact archive object')
    return value


def delivery_namespace(ref):
    raw = checked(ref, 2*1024**2)
    resources.require(hashlib.sha256(raw).hexdigest() == DELIVERY_ADAPTER_SHA256,
        'Reviewed frozen delivery executor required')
    spec = importlib.util.spec_from_file_location('_private_nwm_cloud_delivery', ref['path'])
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    resources.require(resources.identity(module.__file__) == ref, 'Delivery executor changed during loading')
    module.KIND = KIND
    module.OUTPUT = OUTPUT
    module.delivery_url = cloud_url
    module.authority = authority
    return module


def prerequisite():
    ref = resources.identity(OLD)
    old = json.loads(checked(ref))
    resources.require(old.get('kind') == 'targeted_nwm_crosswalk_delivery_capture_v1'
        and old.get('accounting_settled') is True and old.get('full_native_response_retained') is True
        and old['response']['status'] == 302 and old['costs']['body'] == 0
        and old['costs']['uncertain_body'] == old['costs']['uncertain_header'] == 0,
        'Retained settled delivery HTTP302 required')
    a = json.loads(checked(old['authority']))
    resources.require(a.get('kind') == 'targeted_nwm_crosswalk_delivery_capture_v1'
        and a.get('attempts') == 1 and a.get('redirects') is False,
        'Prior delivery authority differs')
    locations = [value for key, value in old['response']['headers'].items() if key.lower() == 'location']
    resources.require(len(locations) == 1, 'Exactly one retained cloud Location required')
    url = cloud_url(locations[0])
    delivery = delivery_namespace(a['source'])
    transport = delivery.load_transport(a['transport_source'], url)
    return ref, old['authority'], a['source'], a['transport_source'], transport, url


def authority():
    prior_ref, prior_authority, delivery_ref, transport_ref, transport, url = prerequisite()
    a = transport.authority(url, 'crosswalk_r01', body_cap=600*1024)
    a.update(kind=KIND, source=resources.identity(__file__), transport_source=transport_ref,
        delivery_adapter_source=delivery_ref, transport_validator_adapter=INJECTION_ID,
        prior_redirect=prior_ref, prior_redirect_authority=prior_authority, output=str(OUTPUT),
        changed_precondition='Exact cloud-object Location from separately settled delivery HTTP302; earlier attempts remain spent')
    return a


def execute(path):
    a = json.loads(Path(path).read_text())
    resources.require(a == authority(), 'Exact cloud delivery authority required')
    # The bound delivery executor retains the same HTTP limits, accounting,
    # exclusive-output checks, raw preservation and no-follow disposition.
    module = delivery_namespace(a['delivery_adapter_source'])
    return module.execute(path)
