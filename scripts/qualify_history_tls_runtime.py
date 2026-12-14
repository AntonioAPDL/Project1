#!/usr/bin/env python3
"""Fictional loopback HTTPS qualification, never a provider collection driver."""
from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import base64
import gzip
import hashlib
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import socket
import signal
import ssl
import subprocess
import sys
import tempfile
import threading
import time
from urllib.parse import parse_qs, urlparse

import history_batch_runtime as runtime
import qualify_nldas_monthly_campaign_offline as monthly
import prepare_verification_gauge as gauge

USERNAME, PASSWORD, TOKEN = 'FICTIONAL_TLS_READER', 'FICTIONAL_TLS_PASSWORD', 'FICTIONAL_TLS_TOKEN'
MAX_TEMP = 16*runtime.MIB


def save(path, value):
    raw = value if type(value) is bytes else runtime.canonical(value)
    runtime.owned._new(path, raw)
    return runtime.owned.identity(path, maximum=4*runtime.MIB)


def gauge_context(root):
    calendar = save(root/'coverage.csv', b'date,retained_native_window\n1993-01-01,False\n')
    modern = save(root/'old.modern.json', dict(features=[]))
    legacy = save(root/'old.legacy.json', dict(value=dict(timeSeries=[dict(
        sourceInfo=dict(siteCode=[dict(value='11160500')]), variable=dict(
            variableCode=[dict(value='00060')], unit=dict(unitCode='ft^3/s')),
        values=[dict(value=[dict(dateTime='2000-01-01T00:00:00Z', value='1', qualifiers=[])])])])) )
    return save(root/'analysis.context.json', dict(parent=dict(coverage_calendar=calendar,
        selected_series=dict(time_series_id='81fdf73e98614040959b5c3b2dcc7423',
            metadata=dict(statistic_id='00011'), unit_factor_to_cms=gauge.pilot.modern.gauge.CFS_TO_CMS),
        existing_diagnostic_counts={}, overlap_modern=modern, overlap_legacy=dict(response=legacy,
            start_day='2000-01-01', end_exclusive='2000-01-02'))))


def gauge_payload(task):
    start = datetime.fromisoformat(task['start_day']).replace(tzinfo=timezone.utc)
    end = datetime.fromisoformat(task['end_exclusive']).replace(tzinfo=timezone.utc)
    n = int((end-start).total_seconds()/3600)
    features = [dict(type='Feature', id=str(h), geometry=None, properties=dict(
        time_series_id='81fdf73e98614040959b5c3b2dcc7423', monitoring_location_id='USGS-11160500',
        parameter_code='00060', statistic_id='00011', time=(start+timedelta(hours=h)).isoformat(),
        value=str(h+1), unit_of_measure='ft^3/s', approval_status='Approved', qualifier=None,
        last_modified='2026-12-14T00:00:00Z', method_category=None)) for h in range(n+1)]
    return dict(type='FeatureCollection', features=features, numberReturned=len(features), links=[])


@contextmanager
def tls_server(root, prep, scenario='normal'):
    cert, key = root/'tls.crt', root/'tls.key'
    subprocess.run(['/usr/bin/openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes',
        '-keyout', str(key), '-out', str(cert), '-days', '1', '-subj', '/CN=127.0.0.1',
        '-addext', 'subjectAltName=IP:127.0.0.1'], check=True,
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15)
    key.chmod(0o600)
    state = dict(requests=[], authorizations_valid=True)
    stop = threading.Event()
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass
        def handle_call(self):
            auth = self.headers.get('Authorization')
            state['requests'].append(dict(method=self.command, path=self.path))
            if scenario in ('stall', 'parent_termination'):
                stop.wait(10)
                return
            if self.command == 'POST':
                state['authorizations_valid'] &= auth == 'Basic '+base64.b64encode(
                    (USERNAME+':'+PASSWORD).encode()).decode()
                body = runtime.canonical(dict(access_token=TOKEN))
            elif '/timeseries?' in self.path:
                state['authorizations_valid'] &= auth == 'Bearer '+TOKEN
                wanted = next(runtime.batches.campaign.expected_request(i*3+j)
                    for i in range(1,3) for j in (1,2)
                    if urlparse(runtime.batches.campaign.expected_request(i*3+j)['url']).path+'?'+
                    urlparse(runtime.batches.campaign.expected_request(i*3+j)['url']).query == self.path)
                month = int(wanted['attempt_id'].split('.')[1][4:])-1
                body = monthly.monthly_csv(wanted, runtime.batches.campaign.calendar()[month])
            else:
                state['authorizations_valid'] &= auth is None
                task = next(t for t in prep['gauge']['requests'] if
                    urlparse(t['url']).path+'?'+urlparse(t['url']).query == self.path)
                payload = gauge_payload(task)
                if scenario == 'pagination':
                    payload['links'] = [dict(rel='next', href='https://invalid.example/next')]
                body = runtime.canonical(payload)
            status = 401 if scenario == 'auth_failure' and self.command == 'POST' else 200
            self.send_response(status)
            self.send_header('Content-Type', 'application/json' if self.command=='POST' or
                             '/continuous/' in self.path else 'text/csv')
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Connection', 'close')
            self.end_headers()
            try:
                self.wfile.write(body[:len(body)//2] if scenario=='truncated' else body)
                self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError):
                pass
        do_GET = do_POST = handle_call
    server = HTTPServer(('127.0.0.1', 0), Handler)
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(cert, key)
    server.socket = ctx.wrap_socket(server.socket, server_side=True)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield dict(port=server.server_address[1], ca=runtime.owned.identity(cert)), state
    finally:
        stop.set(); server.shutdown(); server.server_close(); thread.join(2)
        assert not thread.is_alive()


def spec(root, component, prep_ref, view_ref, tls, context=None, scenario='normal'):
    now = time.monotonic()
    credential = None
    if component == 'nldas':
        credential = str(root/'fictional.netrc')
        save(Path(credential), ('machine urs.earthdata.nasa.gov login '+USERNAME+' password '+PASSWORD+'\n').encode())
    return dict(kind='finite_history_batch_runtime_v1', component=component,
        selection=[1] if component=='nldas' else [0], preparation=prep_ref, source_view=view_ref,
        analysis_context=context, credential_path=credential, artifact_root=str(root/'output'),
        mode='loopback_tls', tls_fixture=tls, review_deadline=now+60, closeout_deadline=now+65,
        limits=dict(retained_bytes=16*runtime.MIB, free_floor_bytes=30*runtime.GIB,
            address_space_bytes=512*runtime.MIB, cpu_seconds=30, file_size_bytes=5*runtime.MIB,
            wall_seconds=2 if scenario=='stall' else 55, term_seconds=.2, kill_seconds=1))


def reviewed_fixture(root):
    ref = save(root/'fictional.evidence.json', dict(fixture_only=True, scientific_claims=False))
    return save(root/'fictional.view.json', dict(kind='scoped_source_evidence_view_v1',
        fixture_only=True, profiles={name:dict(physical_status='QUALIFIED',
            attribution_status='QUALIFIED', numerical_edition_status='QUALIFIED',
            publication_status='QUALIFIED', evidence=[ref], **runtime.PROFILE_FACTS[name]) for names in runtime.PROFILES.values()
            for name in names}))


def replay(component, root, prep):
    result = json.loads((root/'child.result.json').read_bytes())['result']
    if component == 'nldas':
        report = runtime.batches.independent.verify_receipt(result['session']['campaign_receipt'],
            root/'batch/session', selected_months=(1,))
        assert report['status']=='PASS' and report['attempts']==3 and report['completed_months']==1
        manifests = list((root/'batch/session').glob('month=*/manifest.json'))
        assert len(manifests)==1
        # The older independent reader rederives every physical daily value.
        return dict(status='PASS', attempts=3, numerical_replay=report)
    report = result['results'][0]
    archive = report['archive']; packed = Path(archive['gzip']['path']).read_bytes()
    assert len(packed)==archive['gzip']['bytes'] and hashlib.sha256(packed).hexdigest()==archive['gzip']['sha256']
    raw = gzip.decompress(packed)
    assert len(raw)==archive['uncompressed_bytes'] and hashlib.sha256(raw).hexdigest()==archive['uncompressed_sha256']
    # Locate from the emitted archive path rather than assuming unit directory.
    ledger = gauge.pilot.reconcile(Path(archive['gzip']['path']).parent/'requests.jsonl',
                                   prep['gauge']['requests'][0], True)
    assert ledger['within_limits'] and not ledger['unsettled_or_ambiguous'] and ledger['costs']['attempts']==1
    import csv
    rows = list(csv.DictReader(Path(report['daily']['path']).open()))
    factor = gauge.pilot.modern.gauge.CFS_TO_CMS
    for i, row in enumerate(rows):
        assert abs(float(row['mean_discharge_cms']) - (24*i+13)*factor)<1e-11
    assert len(rows)==28
    return dict(status='PASS', attempts=1, analytic_linear_days=len(rows), accounting=ledger)


def run_case(base, component, scenario, prep, prep_ref):
    root = base/(component+'_'+scenario); root.mkdir(mode=0o700)
    view = reviewed_fixture(root)
    context = gauge_context(root) if component=='gauge' else None
    with tls_server(root, prep, scenario) as (tls, state):
        c = spec(root, component, prep_ref, view, tls, context, scenario)
        finished = threading.Event()
        def interrupt_parent():
            until=time.monotonic()+20
            while not finished.wait(.01) and time.monotonic()<until:
                if state['requests']:
                    os.kill(os.getpid(), signal.SIGTERM)
                    return
        interrupter = None
        if scenario=='parent_termination':
            interrupter=threading.Thread(target=interrupt_parent, daemon=True)
            interrupter.start()
        started = time.monotonic()
        try:
            result = runtime.supervise(c)
        finally:
            finished.set()
            if interrupter is not None:
                interrupter.join(2)
                assert not interrupter.is_alive()
        elapsed=time.monotonic()-started
    assert result['spawned'] and result['cleanup_proven'] and state['authorizations_valid']
    assert runtime.owned._proc(result['child']['pid']) is None
    reread = replay(component, root/'output', prep) if scenario=='normal' else None
    # Private fixture material may exist only in the explicit netrc and server
    # memory. Screen all retained output and bounded decompressed native bodies.
    for p in (root/'output').rglob('*'):
        if p.is_file():
            raw=p.read_bytes()
            if p.suffix=='.gz':
                raw += gzip.decompress(raw)
            assert not any(x.encode() in raw for x in (USERNAME, PASSWORD, TOKEN))
    assert runtime.usage(base)<=MAX_TEMP
    artifacts=[]
    for p in sorted(root.rglob('*')):
        if p.is_file() and p.name not in ('fictional.netrc','tls.key'):
            raw=p.read_bytes()
            assert not any(x.encode() in raw for x in (USERNAME, PASSWORD, TOKEN))
            artifacts.append(dict(relative_path=str(p.relative_to(base)), bytes=len(raw),
                sha256=hashlib.sha256(raw).hexdigest(), base64=base64.b64encode(raw).decode()))
    return dict(component=component, scenario=scenario, supervisor=result,
        actual_loopback_requests=len(state['requests']), elapsed_seconds=round(elapsed,4),
        independent_replay=reread, output_content_bytes=runtime.usage(root/'output'), artifacts=artifacts)


def build():
    prep_path = Path(__file__).resolve().parents[1]/'docs/model_audit/remaining_history_preparation_20261213.json'
    prep_ref = runtime.owned.identity(prep_path, maximum=4*runtime.MIB)
    prep = runtime.document(prep_ref)
    with tempfile.TemporaryDirectory(prefix='history_tls_qualification_', dir='/home/jaguir26') as temp:
        base = Path(temp)
        outcomes = [run_case(base, component, scenario, prep, prep_ref) for component, scenario in
            [('nldas','normal'), ('gauge','normal'), ('nldas','auth_failure'),
             ('nldas','truncated'), ('gauge','pagination'), ('nldas','stall'),
             ('nldas','parent_termination')]]
        assert outcomes[0]['actual_loopback_requests']==3 and outcomes[1]['actual_loopback_requests']==1
        assert all(x['actual_loopback_requests']==1 for x in outcomes[2:])
        assert outcomes[-2]['supervisor']['failure_category']=='CHILD_WALL_DEADLINE_REACHED'
        assert outcomes[-1]['supervisor']['failure_category']=='SUPERVISOR_TERMINATED'
        for x in outcomes[2:5]:
            child=json.loads(next(base64.b64decode(a['base64']) for a in x['artifacts']
                if a['relative_path'].endswith('/child.result.json')))['result']
            if x['component']=='nldas':
                assert child['status']=='HOLD' and child['session']['campaign_receipt']['state']['attempts']==1
            else:
                assert not child['complete'] and child['results'][0]['status']=='HOLD'
        held_canaries=[]
        real_view=runtime.owned.identity(Path('/home/jaguir26/project1_ucsc_phd_history_readiness_20261213_r01/final_r02/source_evidence_view.r03.json'))
        for component in ('nldas','gauge'):
            root=base/('held_'+component); root.mkdir(mode=0o700)
            c=spec(root,component,prep_ref,real_view,None,
                   gauge_context(root) if component=='gauge' else None)
            c['mode']='provider'
            before=runtime.usage(root)
            held=runtime.supervise(c)
            assert not held['spawned'] and held['failure_category']=='HOLD_SOURCE_QUALIFICATION'
            assert runtime.usage(root)==before and not Path(c['artifact_root']).exists()
            held_canaries.append(held)
        return dict(kind='history_loopback_tls_actual_qualification_v1', status='PASS',
            actual_owned_children=len(outcomes), scenarios=outcomes, temporary_root=str(base),
            temporary_content_bytes=runtime.usage(base), temporary_removed_after_reporting=True,
            provider_requests=0, real_credentials_read=False, source_adopted=False,
            production_service_qualified=False, fitting_authorized=False, model_fits_started=0,
            actual_source_view=real_view,held_source_canaries=held_canaries,
            producer_sources=runtime.sources()+[runtime.owned.identity(Path(__file__).resolve())])


if __name__=='__main__':
    assert len(sys.argv)==1, 'Qualification accepts no provider options'
    print(json.dumps(build(), indent=2, sort_keys=True))
