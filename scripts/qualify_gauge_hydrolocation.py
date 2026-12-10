#!/usr/bin/env python3
"""One current hydrolocation diagnostic; no basin retry or automatic split POST."""
import argparse
from datetime import datetime, timezone
import gzip
import hashlib
import http.client
import json
import math
from pathlib import Path
import ssl
import time
from urllib.parse import urlencode, urlparse

import qualify_gauge_basin_geometry as basin

atlas, resources, wire = basin.atlas, basin.resources, basin.wire
KIND = 'one_gauge_hydrolocation_diagnostic_v1'
URL = 'https://api.water.usgs.gov/nldi/linked-data/hydrolocation?' + urlencode(
    dict(f='json', coords='POINT(-122.072464 37.0443931)'))
LIMITS = dict(attempts=1, body_wire_bytes=64*1024, header_bytes=16*1024,
              retained_bytes=96*1024, workers=1, execution_seconds=120)
MAX_LEDGER, MAX_GZIP, MAX_RECEIPT = 16*1024, 48*1024, 24*1024
FLAGS = dict(basin.FLAGS, snapped_point_split_post_authorized=False,
             full_history_acquisition_authorized=False, calibration_authorized=False)
OLD_RECEIPT_SHA = '8ee34422941545706dfb43a3c16f35378e956801e1c094219d83dc2fa82ea532'
OLD_LEDGER_SHA = 'c1ef090ee2cae561946df82dbc9b509d809a7cce5c67acbd30634916c9b20b4b'
SITE_SHA = '3fd8355e8492a365c93212a286c70560b8ffe1b7ed2501118209615d54d7430f'
SCHEMA_SHA = 'dee2cb675f931a418c693266cf199d666b995cd643abe5e13f623e879529df32'


def sources():
    return [atlas.identity(__file__)] + basin.sources()


def prior():
    receipt_path = resources.ROOT/'geography/receipt.json'
    ref = atlas.identity(receipt_path)
    atlas.require(ref['sha256'] == OLD_RECEIPT_SHA, 'Original failed basin receipt changed')
    receipt = atlas.read(receipt_path)
    atlas.require(receipt['accounting']['ledger']['sha256'] == OLD_LEDGER_SHA, 'Original ledger changed')
    atlas.checked(receipt['accounting']['ledger'])
    costs = basin.replay_ledger(receipt['accounting']['ledger']['path'])['costs']
    atlas.require(costs == receipt['costs'] == dict(attempts=1, body=190, header=894,
                  uncertain_body=0, uncertain_header=0), 'Original finite exposure changed')
    return dict(receipt=ref, ledger=receipt['accounting']['ledger'], costs=costs,
                earlier_geography_campaigns_retained_separately=True,
                scope='Composite below adds the existing December10 packet; earlier campaigns are not erased or reclassified')


def plan():
    site = atlas.identity(atlas.RUNTIME/'cfs_fixed_soil_20261208_r01/geography_sources/site.response')
    schema = atlas.identity(atlas.RUNTIME/'cfs_upstream_20261208_r01/process_schema/split_process_schema.response')
    atlas.require(site['sha256'] == SITE_SHA and schema['sha256'] == SCHEMA_SHA, 'Retained station/schema changed')
    return dict(kind=KIND, method='GET', url=URL, limits=LIMITS,
        source_bindings=sources(), station=site, retained_split_schema=schema,
        prior=prior(), output=str(resources.ROOT/'geography/hydrolocation_r01'),
        resource_authorization=str(resources.ROOT/'resource.authorization.r03.json'),
        purpose='Obtain current flow-snapped gauge point before any new upstream split request; diagnose known missing simplified wrapper input',
        redirects=False, retries=False, pagination=False, second_request=False, **FLAGS)


def request_once(budget, connection_factory=None):
    """Qualified finite wire reader, with its own exact endpoint adapter."""
    atlas.require(budget['attempts'] == 0 and time.monotonic() < budget['deadline'], 'Single attempt or finite clock exhausted')
    parsed = urlparse(URL)
    atlas.require(parsed.scheme == 'https' and parsed.netloc == 'api.water.usgs.gov' and
                  parsed.path == '/nldi/linked-data/hydrolocation' and
                  parsed.query == urlencode(dict(f='json', coords='POINT(-122.072464 37.0443931)')),
                  'Exact retained gauge hydrolocation query required')
    budget['attempts'] = 1
    budget['event']('request', method='GET', url=URL,
                    body_wire_reservation=LIMITS['body_wire_bytes'], header_reservation=LIMITS['header_bytes'])
    connection = response = reader = None
    clean = header_complete = False
    try:
        def response_class(sock, **kwargs):
            class UnbufferedSocket:
                def makefile(self, mode): return sock.makefile(mode, buffering=0)
            obj = http.client.HTTPResponse(UnbufferedSocket(), **kwargs)
            original = obj.begin
            def begin():
                nonlocal reader, header_complete
                reader = wire.WireReader(obj.fp, budget, LIMITS['body_wire_bytes'], sock)
                obj.fp = reader
                try:
                    result = original(); header_complete = True; return result
                finally: reader.header = False
            obj.begin = begin
            return obj
        connection = (connection_factory or http.client.HTTPSConnection)(parsed.hostname,
            timeout=min(30, max(.001, budget['deadline']-time.monotonic())), context=ssl.create_default_context())
        connection.response_class = response_class
        if callable(getattr(connection, 'connect', None)): connection.connect()
        atlas.require(time.monotonic() < budget['deadline'], 'Execution clock exhausted after connect; no GET sent')
        connection.request('GET', parsed.path+'?'+parsed.query, headers={
            'Accept':'application/geo+json, application/json', 'Accept-Encoding':'identity',
            'Connection':'close', 'User-Agent':'Project1-finite-gauge-hydrolocation/1.0'})
        response = connection.getresponse(); headers = dict(response.headers)
        budget['event']('response_headers', url=URL, status=response.status, headers=headers)
        atlas.require(response.headers.get('Content-Encoding') in (None, '', 'identity'), 'Encoded response refused')
        atlas.require(all(len(response.headers.get_all(k, [])) <= 1 for k in
            ('Content-Length', 'Transfer-Encoding', 'Content-Encoding', 'Location')), 'Ambiguous framing headers')
        transfer, declared = response.headers.get('Transfer-Encoding'), response.headers.get('Content-Length')
        atlas.require(transfer in (None, 'chunked') and not(transfer and declared), 'Ambiguous or unsupported framing')
        atlas.require(declared is None or declared.isdecimal() and 0 <= int(declared) <= LIMITS['body_wire_bytes'], 'Declared response exceeds cap')
        body = bytearray()
        while True:
            atlas.require(time.monotonic() < budget['deadline'], 'Finite execution clock exhausted')
            raw = response.read(16384)
            if not raw: break
            body.extend(raw)
        atlas.require(declared is None or int(declared) == len(body), 'Truncated declared body')
        clean = True
        return bytes(body), headers, response.status
    finally:
        try:
            if not clean:
                rest = max(0, LIMITS['body_wire_bytes']-budget['body'])
                budget['body'] += rest; budget['uncertain_body'] += rest
                if rest: budget['event']('wire_charge', part='body', observed_bytes=0, uncertain_bytes=rest)
            if not header_complete:
                rest = max(0, LIMITS['header_bytes']-budget['header'])
                budget['header'] += rest; budget['uncertain_header'] += rest
                if rest: budget['event']('wire_charge', part='header', observed_bytes=0, uncertain_bytes=rest)
            budget['event']('request_settled', url=URL, cumulative_body_wire_bytes=budget['body'],
                cumulative_header_bytes=budget['header'], uncertain_body_bytes=budget['uncertain_body'],
                uncertain_header_bytes=budget['uncertain_header'])
        finally:
            if response: response.close()
            if connection: connection.close()


def replay_ledger(path):
    raw = Path(path).read_bytes()
    atlas.require(len(raw) <= MAX_LEDGER and (not raw or raw.endswith(b'\n')), 'Incomplete or oversized durable ledger')
    costs = dict(attempts=0, body=0, header=0, uncertain_body=0, uncertain_header=0)
    active = seen_headers = False
    for line in raw.splitlines():
        row = json.loads(line); event = row['event']
        if event == 'request':
            atlas.require(not active and costs['attempts'] == 0 and row['method'] == 'GET' and
                row['url'] == URL and row['body_wire_reservation'] == LIMITS['body_wire_bytes'] and
                row['header_reservation'] == LIMITS['header_bytes'], 'Unqualified or repeated durable request')
            active = True; costs['attempts'] = 1
        elif event == 'wire_charge':
            atlas.require(active and row['part'] in ('body', 'header'), 'Unowned wire charge')
            a, b, part = row['observed_bytes'], row['uncertain_bytes'], row['part']
            atlas.require(type(a) is int and type(b) is int and min(a, b) >= 0, 'Invalid durable wire amounts')
            costs[part] += a+b; costs['uncertain_'+part] += b
            atlas.require(costs[part] <= LIMITS['header_bytes' if part == 'header' else 'body_wire_bytes'], 'Durable wire cap exceeded')
        elif event == 'response_headers':
            atlas.require(active and not seen_headers and row['url'] == URL, 'Unowned response headers')
            seen_headers = True
        elif event == 'request_settled':
            atlas.require(active and row['url'] == URL and
                row['cumulative_body_wire_bytes'] == costs['body'] and row['cumulative_header_bytes'] == costs['header'] and
                row['uncertain_body_bytes'] == costs['uncertain_body'] and row['uncertain_header_bytes'] == costs['uncertain_header'], 'Durable settlement differs')
            active = False
        else: raise ValueError('Unknown durable ledger event')
    atlas.require(not active, 'Durable request remains open; full reservations retained')
    return dict(status='SETTLED', costs=costs, ledger=atlas.identity(path))


def assess(raw, status, headers, station):
    from pyproj import Geod
    atlas.require(status == 200 and not headers.get('Location') and not headers.get('Retry-After'), 'Unsuccessful or redirected metadata retained; no retry')
    data = json.loads(raw)
    atlas.require(data.get('type') == 'FeatureCollection' and len(data.get('features', [])) == 2, 'Exactly indexed and provided features required')
    atlas.require(not any(x.get('rel') == 'next' for x in data.get('links', [])), 'Pagination refused')
    atlas.require(data.get('crs') in (None, {'type':'name','properties':{'name':'urn:ogc:def:crs:OGC:1.3:CRS84'}}), 'Unsupported coordinate datum')
    features = data['features']
    atlas.require(all(f.get('type') == 'Feature' and isinstance(f.get('properties'), dict) for f in features), 'Invalid GeoJSON features')
    selected = {f['properties'].get('source'):f for f in features}
    atlas.require(set(selected) == {'provided', 'indexed'}, 'Distinct indexed/provided roles required')
    for f in features:
        coordinates = f.get('geometry', {}).get('coordinates')
        atlas.require(f.get('geometry', {}).get('type') == 'Point' and isinstance(coordinates, list) and len(coordinates) == 2 and
            all(type(v) in (int,float) and math.isfinite(v) for v in coordinates) and
            -180 <= coordinates[0] <= 180 and -90 <= coordinates[1] <= 90, 'Finite WGS84 two-dimensional point required')
    anchor = station['features'][0]
    atlas.require(anchor['id'] == 'USGS-11160500' and anchor['geometry']['coordinates'] == [-122.072464,37.0443931], 'Station anchor changed')
    expected, indexed, provided = anchor['properties'], selected['indexed'], selected['provided']
    atlas.require(provided['geometry']['coordinates'] == anchor['geometry']['coordinates'], 'Provided coordinate differs from request')
    p = indexed['properties']; snapped = indexed['geometry']['coordinates']
    atlas.require(p.get('type') == 'hydrolocation' and type(p.get('comid')) is int and p.get('comid') == expected['comid'] == 17682474 and
                  p.get('reachcode') == expected['reachcode'] == '18060015000026', 'Indexed river differs from retained gauge linkage')
    measure = p.get('measure')
    atlas.require(type(measure) in (int,float) and math.isfinite(measure) and 0 <= measure <= 100, 'Valid linear reference measure required')
    _, _, distance = Geod(ellps='WGS84').inv(*provided['geometry']['coordinates'], *snapped)
    return dict(status='CURRENT_GAUGE_HYDROLOCATION_CAPTURED_BASIN_AND_SOURCE_QUALIFICATION_HELD',
        provided_lon_lat=provided['geometry']['coordinates'], indexed_lon_lat=snapped,
        comid=p['comid'], reachcode=p['reachcode'], indexed_measure=measure,
        retained_station_measure=expected['measure'], measure_difference=measure-expected['measure'],
        geodesic_displacement_m=distance, coordinate_crs='EPSG:4326/GeoJSON CRS84',
        no_distance_or_measure_threshold_used_for_physical_qualification=True,
        station_coordinate_datum_accuracy_not_independently_certified=True,
        current_network_link_consistency=True, hydrolocation_is_not_a_drainage_basin=True,
        prospective_only_split_post=dict(method='POST', url='https://api.water.usgs.gov/nldi/pygeoapi/processes/nldi-splitcatchment/execution?f=json',
            inputs=[dict(id='lat',type='text/plain',value=str(snapped[1])),
                    dict(id='lon',type='text/plain',value=str(snapped[0])),
                    dict(id='upstream',type='text/plain',value='true'),
                    dict(id='simplified',type='text/plain',value='false')],
            execute_authorized=False, requires_separate_source_bound_authority=True,
            interpretation='Must return full drainageBasin, not only a local split; validate outlet/components/union independently'), **FLAGS)


def execute(plan_path, authorization_path, transport=request_once):
    p, a = atlas.read(plan_path), atlas.read(authorization_path)
    atlas.require(p == plan(), 'Exact source-bound hydrolocation plan changed')
    atlas.require(a.get('kind') == KIND and a.get('root_review_approved') is True and
        a.get('plan') == atlas.identity(plan_path) and a.get('source_bindings') == sources() and
        a.get('limits') == LIMITS and a.get('output') == p['output'] and
        a.get('resource_authorization') == atlas.identity(p['resource_authorization']) and
        all(a.get(k) == v for k,v in FLAGS.items()), 'Exact diagnostic-only root approval required')
    expiry = datetime.fromisoformat(a['expires_utc'])
    atlas.require(expiry.tzinfo and datetime.now(timezone.utc) < expiry, 'Hydrolocation authority expired')
    root = Path(p['output'])
    atlas.require(root == resources.ROOT/'geography/hydrolocation_r01' and not root.exists(), 'Exclusive one-attempt hydrolocation output required')
    with resources.packet_lock():
        resources.guard(LIMITS['retained_bytes'], packet='geography', authority=p['resource_authorization'])
        root.mkdir()
        basin.save_bytes(root/'authorization_used.json', atlas.encoded(dict(plan=atlas.identity(plan_path),authorization=atlas.identity(authorization_path))))
        basin.save_bytes(root/'requests.jsonl', b'')
        def event(event, **fields):
            encoded = atlas.encoded(dict(event=event, at_utc=datetime.now(timezone.utc).isoformat(), **fields))
            atlas.require((root/'requests.jsonl').stat().st_size+len(encoded) <= MAX_LEDGER, 'Bounded diagnostic ledger exhausted; full request exposure remains held')
            with (root/'requests.jsonl').open('ab') as handle:
                handle.write(encoded); handle.flush(); basin.os.fsync(handle.fileno())
        budget = dict(attempts=0, body=0, header=0, uncertain_body=0, uncertain_header=0,
            event=event, deadline=time.monotonic()+min(120,max(0,(expiry-datetime.now(timezone.utc)).total_seconds())))
        result = dict(kind=KIND, plan=atlas.identity(plan_path),authorization=atlas.identity(authorization_path),
            limits=LIMITS, prior=p['prior'], status='HOLD', started_utc=datetime.now(timezone.utc).isoformat(),
            full_native_response_retained=False, **FLAGS)
        try:
            raw, headers, status = transport(budget)
            result.update(response_status=status, native_body_bytes=len(raw), native_body_sha256=hashlib.sha256(raw).hexdigest())
            packed = gzip.compress(raw, mtime=0)
            if len(packed) > MAX_GZIP:
                result['diagnostic_prefix'] = basin.save_bytes(root/'response.prefix.bin', raw[:4096])
                raise ValueError('Complete gzip exceeds48KiB; hash and bounded prefix retained, no scientific interpretation')
            result.update(native_response=basin.save_bytes(root/'response.json.gz',packed), full_native_response_retained=True)
            result['assessment'] = assess(raw,status,headers,atlas.read(atlas.checked(p['station'])))
            result['status'] = 'CURRENT_HYDROLOCATION_CAPTURED_ALL_SOURCE_GATES_HELD'
        except Exception as error:
            result['error'] = dict(type=type(error).__name__,message=str(error)[:500])
        result.update(finished_utc=datetime.now(timezone.utc).isoformat(), costs={k:budget[k] for k in
            ('attempts','body','header','uncertain_body','uncertain_header')})
        try:
            result['accounting'] = replay_ledger(root/'requests.jsonl')
            atlas.require(result['accounting']['costs'] == result['costs'], 'Durable charges differ from memory')
            atlas.require(not result['full_native_response_retained'] or result['costs']['attempts'] == 1, 'Native response has no durable request')
            new_costs = result['costs']
        except Exception as error:
            result.update(status='HOLD', accounting_error=str(error)[:400])
            new_costs = dict(attempts=1, body=LIMITS['body_wire_bytes'],header=LIMITS['header_bytes'],
                uncertain_body=LIMITS['body_wire_bytes'],uncertain_header=LIMITS['header_bytes'])
            result['unsettled_cap_exposure'] = new_costs
        result['composite_december10_exposure'] = {k:p['prior']['costs'][k]+new_costs[k] for k in new_costs}
        encoded = atlas.encoded(result)
        atlas.require(len(encoded) <= MAX_RECEIPT, 'Finite final receipt exceeded; packet remains conservatively held')
        atlas.require(resources.measure(root)['logical_bytes']+len(encoded) <= LIMITS['retained_bytes'], 'Diagnostic retained cap exceeded')
        resources.guard(len(encoded),packet='geography',authority=p['resource_authorization'])
        basin.save_bytes(root/'receipt.json', encoded)
        resources.guard(packet='geography',authority=p['resource_authorization'])
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='mode', required=True)
    p = sub.add_parser('plan'); p.add_argument('--output',type=Path,required=True)
    e = sub.add_parser('execute'); e.add_argument('--plan',type=Path,required=True);e.add_argument('--authorization',type=Path,required=True)
    args = parser.parse_args()
    if args.mode == 'plan':
        resources.save(args.output,plan());print(json.dumps(atlas.identity(args.output),sort_keys=True))
    else:
        r=execute(args.plan,args.authorization)
        print(json.dumps(dict(status=r['status'],costs=r['costs'],composite=r['composite_december10_exposure'],error=r.get('error')),sort_keys=True))


if __name__ == '__main__': main()
