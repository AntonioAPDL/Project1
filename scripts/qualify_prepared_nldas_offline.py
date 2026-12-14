#!/usr/bin/env python3
"""Actual owned offline child exercising the prepared residual-to-Session link."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import time

import prepared_history_batches as batches
import qualify_nldas_owned_worker_offline as owned_fixture
import qualify_nldas_session_offline as http_fixture
import nldas_owned_worker as owner

PREPARATION=Path(__file__).resolve().parents[1]/'docs/model_audit/remaining_history_preparation_20261213.json'
PREPARATION_SHA='8e0c4e25361cdab13328a88f9d007ec713d0d3318fd9c7302f5f2d4700a3cbcf'
SELECTED=(1,2)


def preparation():
    raw=PREPARATION.read_bytes();assert len(raw)<=1024**2 and hashlib.sha256(raw).hexdigest()==PREPARATION_SHA
    return batches.validate_preparation(json.loads(raw))


def child(path):
    request=json.loads(Path(path).read_bytes());root=Path(path).parent
    assert request['kind']=='nldas_owned_offline_child_request_v1'
    assert request['selected_month_indices']==list(SELECTED)
    payload=request['payload'];assert payload['output_root']==str(root/'session')
    assert payload['credential_path']==str(root/'fake.netrc')
    p=preparation();plan=batches.batch_plan(p,'nldas',SELECTED)
    f=http_fixture.HTTPFixture(root/'session');credential_reads=0
    def credentials():
        nonlocal credential_reads
        pair=owner.load_credentials(payload['credential_path'],environ=os.environ)
        f.credential_calls+=1;f.private_values.extend(pair);credential_reads+=1
        return pair
    def guard(phase,context):
        return f.guard(phase,context) and owned_fixture.temporary_admission(root.parent,context)
    result=batches.run_nldas(p,plan,root,qualification_gate=lambda *a:True,
        resource_guard=guard,owned_gate=lambda *a:True,
        session_options=dict(publisher=f.publish,credential_loader=credentials,connection_factory=f.factory,
            fixed_control_bytes=0,review_deadline=request['review_deadline_real'],
            closeout_deadline=request['closeout_deadline_real']))
    assert result['status']=='TECHNICAL_BATCH_COMPLETE'
    assert result['independent_replay']['attempts']==6 and credential_reads==2
    assert len(f.authorization_checks)==len(f.connections)==6
    assert all(c.closed and c.stream.closed for c in f.connections)
    result.update(kind='prepared_nldas_owned_offline_child_v1',fictional_HTTP_attempts=6,
        fictional_credential_reads=2,real_network_requests=0,real_credentials_read=False,
        all_connections_closed=True,qualification_settings_selected_for_study=False)
    raw=batches.canonical(result);assert len(raw)<=128*1024
    owned_fixture.native.save_new(root/'child.summary.json',raw,128*1024)


def build(parent):
    started=time.monotonic();p=preparation();source=http_fixture.held_source()
    refs=owned_fixture.source_bindings()+[owner.identity(Path(__file__).with_name(name)) for name in
        ('prepared_history_batches.py','shared_gefs_weather.py','qualify_nldas_owned_worker_offline.py')]
    interpreter=owner.identity(Path(sys.executable).resolve(),maximum=32*1024**2)
    with tempfile.TemporaryDirectory(prefix='prepared_owned_',dir=parent) as folder:
        base=Path(folder);root=base/'positive';owned_fixture._fake_file(root)
        contract=owned_fixture.contract(root,'normal',interpreter,refs)
        contract['entry']=owner.identity(Path(__file__).resolve())
        contract['selected_months']=contract['child_payload']['selected_month_indices']=list(SELECTED)
        good=owner.run_owned(contract=contract,qualification_gate=lambda *a:True,
            resource_guard=lambda phase,context:owned_fixture.temporary_admission(base,context))
        assert good['status']=='CHILD_COMPLETED' and good['cleanup_proven'] and good['child']['exit_code']==0
        summary=json.loads((root/'child.summary.json').read_bytes())
        replay=owned_fixture.independent.verify_receipt(summary['session']['campaign_receipt'],root/'session',selected_months=SELECTED)
        assert replay['status']=='PASS' and replay['attempts']==6
        artifacts=owned_fixture._read_artifacts(root)
        held=base/'held';blocked=owned_fixture.contract(held,'normal',interpreter,refs)
        blocked['entry']=contract['entry'];blocked['selected_months']=list(SELECTED)
        blocked['child_payload']['selected_month_indices']=list(SELECTED)
        visits=[]
        def scientific_gate(phase,context):
            visits.append(phase)
            return all(x['numerical_edition_status']=='QUALIFIED' and x['publication_status']=='QUALIFIED'
                for x in source['profiles'].values())
        refused=owner.run_owned(contract=blocked,qualification_gate=scientific_gate,
            resource_guard=lambda *a:(_ for _ in ()).throw(AssertionError('Held source reached resource gate')))
        assert not refused['spawned'] and not held.exists() and visits==['INITIAL']
        result=dict(kind='prepared_nldas_owned_offline_qualification_v1',status='PASS',positive=good,
            child_summary=summary,independent_parent_replay=replay,held_source_canary=refused,
            actual_source=source,artifacts=artifacts,sources=refs+[contract['entry']],
            real_network_requests=0,real_credentials_read=False,source_adopted=False,
            model_fits_started=0,fitting_authorized=False,live_contract_created=False,
            elapsed_seconds=time.monotonic()-started)
        assert len(batches.canonical(result))<=1024**2
        return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--owned-child',type=Path);mode.add_argument('--output',type=Path)
    args=parser.parse_args()
    if args.owned_child:child(args.owned_child)
    else:
        result=build(args.output.parent)
        with args.output.open('xb') as out:out.write(batches.canonical(result))
        print('PASS; owned residual adapter; six fictional HTTP requests; no real acquisition')


if __name__=='__main__':main()
