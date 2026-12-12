#!/usr/bin/env python3
"""Pure offline monthly composition with mandatory injected I/O dependencies.

There are no credentials, connection defaults, acquisition CLI, runtime scans,
resume path or scientific adoption. The existing calendar and NO_RETRY policy
remain authoritative. Publication and storage admission belong to the caller.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
from urllib.parse import urlencode

import audit_nldas_coalesced_attempt as audit
import inventory_shared_history_acquisition as inventory
import nldas_coalesced_attempt as core
import prepare_first_origin_acquisition_envelope as envelope

ROLES=('earthdata_auth','precipitation','soil')
FLAGS=dict(full_prefix_native_history_qualified=False,production_executor_ready=False,
    acquisition_authorized=False,source_adopted=False,fitting_authorized=False,model_fits_started=0)
RETENTION_KEYS={'native_bytes','header_bytes','metadata_bytes','derived_bytes','files'}
require,integer=core.require,core.integer
_CALENDAR=tuple(tuple(row) for row in inventory.monthly_chunks())


def canonical(value):
    return (json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()


def calendar():
    return [list(row) for row in _CALENDAR]


def expected_request(index):
    require(type(index) is int and 0<=index<999,'Exact global prefix attempt index required')
    row=_CALENDAR[index//3]; month=row[0];role=ROLES[index%3]
    auth=role=='earthdata_auth'
    if auth:url=core.frozen.AUTH_URL
    else:
        identifier='NLDAS_FORA0125_H_2_0_Rainf' if role=='precipitation' else 'NLDAS_NOAH0125_H_2_0_SoilM_0_10cm'
        first,last=(row[4],row[5]) if role=='precipitation' else (row[7],row[8])
        url=core.frozen.SERVICE+'?'+urlencode(dict(data=identifier,location='[37.0625,-122.0625]',
            time=first.removesuffix('Z')+'/'+last.removesuffix('Z')))
    return core.expected_request(dict(attempt_id='prefix.'+month.replace('-','')+'.'+role,
        task_id=role,method='POST' if auth else 'GET',url=url,
        body_reservation=16384 if auth else 65536,header_reservation=16384,private_response=auth))


def reference(value,root):
    require(type(value) is dict and set(value)=={'path','bytes','sha256'}
        and type(value['path']) is str and type(value['bytes']) is int and value['bytes']>=0
        and type(value['sha256']) is str and re.fullmatch('[0-9a-f]{64}',value['sha256']),
        'Exact typed artifact identity required')
    path=Path(value['path'])
    require(path.is_absolute() and '..' not in path.parts and path.is_relative_to(root)
        and path!=root,'Artifact identity must remain in the caller-owned fixture root')
    return dict(value)


class Campaign:
    """One append-only offline state; no failure can start another attempt.

    ``publish(event, category)`` must exclusively write canonical(event), sync
    file and directory, then return {identity: exact_reference, durable: True}.
    ``guard(phase, context)`` must explicitly return True before any intent.
    ``runner(expected, calendar_row)`` returns the native helper CaptureResult.
    The callbacks have no defaults and cannot be replaced after construction.
    """
    def __init__(self,*,artifact_root,publish,guard,selected_months,fixed_control_bytes):
        require(callable(publish) and callable(guard),'Explicit publication and storage callbacks required')
        self.root=Path(artifact_root)
        require(self.root.is_absolute() and '..' not in self.root.parts,'Absolute caller-owned fixture root required')
        require(type(selected_months) is tuple and selected_months
            and all(type(i) is int and 0<=i<333 for i in selected_months)
            and tuple(sorted(set(selected_months)))==selected_months,'Explicit ordered unique month indices required')
        self._publish=publish;self._guard=guard;self.selected=selected_months
        self._positions=tuple(i*3+j for i in selected_months for j in range(3));self.cursor=0
        self.policy=envelope.nldas_scenario(science_retries=0);self.months=calendar()
        self.costs=dict(attempts=0,body=0,header=0,uncertain_body=0,uncertain_header=0)
        self.retention=dict(native_bytes=0,header_bytes=0,metadata_bytes=0,derived_bytes=0,
            fixed_control_bytes=integer(fixed_control_bytes),files=0)
        require(self.retention['fixed_control_bytes']<=self.policy['storage']['fixed_control_bytes_cap']-32768,
            'Preserve fixed closeout reservation')
        self.retention_complete=True;self.status='OPEN';self.failure=None
        self.completed_months=0;self.rows={};self.month_refs={};self._paths=set()

    def snapshot(self):
        return dict(status=self.status,next_index=self._positions[self.cursor] if self.cursor<len(self._positions) else None,
            attempts=self.costs['attempts'],completed_months=self.completed_months,costs=dict(self.costs),
            retention=dict(self.retention),retention_complete=self.retention_complete,
            failure_category=self.failure,selected_month_indices=list(self.selected),
            full_prefix_attempts_cap=999,**FLAGS)

    def _hold(self,category):
        self.status='HOLD';self.failure=category

    def _publication(self,event,category,limit):
        raw=canonical(event);require(len(raw)<=limit,'Bounded publication exceeded')
        result=self._publish(json.loads(raw),category) # Caller cannot mutate campaign-owned objects.
        require(type(result) is dict and set(result)=={'identity','durable'} and result['durable'] is True,
            'Explicit durable-publication receipt required')
        ref=reference(result['identity'],self.root)
        require(ref['bytes']==len(raw) and ref['sha256']==hashlib.sha256(raw).hexdigest()
            and ref['path'] not in self._paths,'Publication identity, content or ownership differs')
        self._paths.add(ref['path'])
        return ref

    def _capacities(self):
        s=self.policy['storage'];r=self.retention
        require(self.costs['attempts']<=999 and self.costs['body']<=49102848
            and self.costs['header']<=16367616,'Global no-retry acquisition ceiling exceeded')
        require(r['native_bytes']<=s['raw_nonprivate_response_body_bytes_cap']
            and r['header_bytes']<=s['retained_header_bytes_cap']
            and r['metadata_bytes']<=s['ledger_metadata_bytes_cap']
            and r['derived_bytes']<=s['derived_output_bytes_cap']
            and r['fixed_control_bytes']<=s['fixed_control_bytes_cap']-32768
            and r['files']<=s['maximum_retained_files'],'Declared retention category exceeded')
        require(sum(r[k] for k in r if k!='files')<=s['retained_packet_bytes_cap']-32768,
            'Global retained-content and closeout ceiling exceeded')

    def _close_month(self,month_index,completed):
        if month_index in self.month_refs:return
        event=dict(kind='nldas_monthly_campaign_month_v1',month_index=month_index,
            calendar=list(self.months[month_index]),attempts=list(self.rows.get(month_index,[])),
            completed=completed,failure_category=self.failure,costs_cumulative=dict(self.costs),**FLAGS)
        try:
            require(self._guard('BEFORE_MONTH_PUBLICATION',dict(month_index=month_index,
                maximum_derived_bytes=131072,state=self.snapshot())) is True,'Fresh month publication admission required')
            ref=self._publication(event,'derived',131072)
            require(ref['path']==str(self.root/('month='+self.months[month_index][0])/'manifest.json'),
                'Deterministic month manifest path required')
            self.retention['derived_bytes']+=ref['bytes'];self.retention['files']+=1
            self.month_refs[month_index]=ref;self._capacities()
        except BaseException:
            self.retention_complete=False;self._hold('PUBLICATION_REFUSED')

    def _capture(self,index,expected,result,intent):
        """Charge independently replayed wire costs before interpreting source claims."""
        raw=result.journal_raw
        replay=audit.reconcile(raw,expected,request_started=None)
        for k in ('body','header','uncertain_body','uncertain_header'):
            reservation=expected['body_reservation' if k in ('body','uncertain_body') else 'header_reservation']
            self.costs[k]+=replay['costs'][k]-reservation
        encoded=canonical(result.report())
        require(len(encoded)<=131072,'Bounded in-memory capture report required')
        report=json.loads(encoded) # Detach every mutable nested helper object.
        require(type(report) is dict and report['kind']=='nldas_monthly_public_native_capture_v1'
            and report['accounting']==replay,
            'Capture accounting differs from independent journal replay')
        outcome=report['core_outcome'];retained=report['retention'];private=expected['private_response']
        require(report['status'] in ('PASS_PRIVATE_ACCOUNTING','PASS_PUBLIC_CAPTURE','HOLD')
            and type(outcome) is dict and set(outcome)==set(core.AttemptOutcome(False,None,False,False).report())
            and outcome['kind']=='nldas_offline_single_attempt_exercise_v1',
            'Exact safe capture/core report schema required')
        for key in ('completed','cleanup_failed','transport_attempt_marked'):
            require(type(outcome[key]) is bool,'Typed core outcome flags required')
        for key in ('native_response_retained','partial_response_retained','source_adopted',
                'acquisition_authorized','full_history_executor_implemented'):
            require(outcome[key] is False,'Core cannot retain or adopt source data')
        require(outcome['error_category'] in (None,'TRANSPORT_OR_JOURNAL_FAILURE','CLEANUP_FAILURE',
            'TRANSPORT_OR_JOURNAL_AND_CLEANUP_FAILURE') and integer(outcome['model_fits_started'])==0,
            'Only fixed nonprivate outcome categories required')
        require(outcome['status'] is None or type(outcome['status']) is int and 100<=outcome['status']<=599,
            'Typed finite core HTTP status required')
        if replay['status']=='SETTLED' and raw is not None:
            status_rows=[json.loads(line) for line in raw.splitlines()]
            witnessed=[r['status'] for r in status_rows if r['event']=='response_headers']
            require(outcome['status'] is None or witnessed==[outcome['status']],
                'Core outcome differs from the independently replayed status witness')
        require(outcome['returned_entity_bytes'] is None or type(outcome['returned_entity_bytes']) is int
            and 0<=outcome['returned_entity_bytes']<=expected['body_reservation'],
            'Typed bounded returned-entity count required')
        require(not outcome['completed'] or outcome['error_category'] is None
            and outcome['cleanup_failed'] is False and outcome['status'] is not None
            and outcome['returned_entity_bytes'] is not None,'Completed core outcome is inconsistent')
        require(type(retained) is dict and set(retained)==RETENTION_KEYS
            and all(type(v) is int and v>=0 for v in retained.values())
            and retained['derived_bytes']==0,'Actual typed component retention required')
        require(retained['native_bytes']<=65536 and retained['header_bytes']<=16384
            and retained['metadata_bytes']+(intent['bytes'])<=8192 and retained['files']+1<=4,
            'Per-attempt metadata/file ceiling exceeded')
        for k in ('native_bytes','header_bytes','metadata_bytes'):
            self.retention[k]+=retained[k]
        self.retention['files']+=retained['files'];self._capacities()
        journal=None if report['journal'] is None else reference(report['journal'],self.root)
        require(raw is None and journal is None or type(raw) is bytes and journal is not None
            and journal['bytes']==len(raw) and journal['sha256']==hashlib.sha256(raw).hexdigest(),
            'Journal identity differs from replayed bytes')
        require(retained['metadata_bytes']==(0 if journal is None else journal['bytes']),
            'Journal retention differs from actual replayed metadata')
        for key in ('acquisition_authorized','fitting_authorized','scientific_source_adopted',
                'historical_publication_proven','live_acquisition_authorized'):
            require(report[key] is False,'Capture cannot adopt a scientific or execution claim')
        require(integer(report['model_fits_started'])==0,'Capture cannot fit models')
        native=report['native'];headers=report['safe_headers'];daily=report['derived']
        require(report['error_category'] in (None,'NATIVE_CAPTURE_OR_DERIVATION_REFUSED','PARTIAL_CHUNKED_NATIVE_WITHHELD')
            and report.get('partial_native_withheld_reason') in (None,'PARTIAL_CHUNKED_PRIVACY_SCREENING_UNQUALIFIED'),
            'Fixed nonprivate capture-failure categories required')
        if private:
            require(native is None and headers is None and daily is None
                and retained['native_bytes']==retained['header_bytes']==0,'Private response evidence cannot be retained')
        else:
            if native is not None:
                require(type(native) is dict and set(native)=={'representation','complete','http_status','raw_bytes','raw_sha256','gzip'}
                    and type(native['complete']) is bool and native['representation'] in ('decoded_http_entity','http_body_wire_prefix')
                    and 0<integer(native['raw_bytes'])<=65536 and type(native['raw_sha256']) is str
                    and re.fullmatch('[0-9a-f]{64}',native['raw_sha256'])
                    and (native['http_status'] is None or type(native['http_status']) is int and 100<=native['http_status']<=599)
                    and (native['complete']==(native['representation']=='decoded_http_entity')),
                    'Exact bounded native descriptor required')
                if native['complete']:
                    require(native['raw_bytes']==outcome['returned_entity_bytes'], 'Complete native entity size differs')
                reference(native['gzip'],self.root)
            if headers is not None:reference(headers,self.root)
        require(retained['native_bytes']==(0 if native is None else native['gzip']['bytes'])
            and retained['header_bytes']==(0 if headers is None else headers['bytes'])
            and retained['files']==sum(r is not None for r in (journal,native,headers)),
            'Retained artifact charges require exact descriptor correspondence')
        paths=[r['path'] for r in (journal,None if native is None else native['gzip'],headers) if r is not None]
        require(len(paths)==len(set(paths)) and not(set(paths)&self._paths),
            'Attempt artifacts must be distinct from all earlier publications')
        row=dict(index=index,intent=intent,journal=journal,request_started=None,outcome=outcome,
            capture_status=report['status'],capture_error_category=report['error_category'],
            partial_native_withheld_reason=report.get('partial_native_withheld_reason'),
            native=native,safe_headers=headers,daily=daily,retention=retained)
        self.rows.setdefault(index//3,[]).append(row)
        self._paths.update(paths)
        complete=(outcome['completed'] is True and outcome['cleanup_failed'] is False
            and type(outcome['status']) is int and outcome['status']==200
            and replay['status']=='SETTLED' and replay['request_clean'] is True)
        if private:
            complete=complete and report['status']=='PASS_PRIVATE_ACCOUNTING' and report['private_authentication_validated'] is True
        else:
            complete=complete and report['status']=='PASS_PUBLIC_CAPTURE' and native is not None
            complete=complete and native['complete'] is True and native['representation']=='decoded_http_entity'
            complete=complete and native['http_status']==200 and headers is not None and daily is not None
            if complete:
                require(daily['variable']==expected['task_id'] and daily['strict_all_nonblank_two_column_precheck'] is True
                    and daily['source_adopted'] is False and daily['historical_publication_proven'] is False
                    and len(daily['daily'])==self.months[index//3][3]
                    and daily['service_rows']==self.months[index//3][6 if expected['task_id']=='precipitation' else 9],
                    'Complete exact monthly physical derivation required')
        return complete

    def step(self,runner):
        require(self.status=='OPEN' and callable(runner),'Only an open fixture campaign may advance')
        index=self._positions[self.cursor];expected=expected_request(index);month=index//3
        reserve=dict(attempts=1,body=expected['body_reservation'],header=expected['header_reservation'],
            uncertain_body=expected['body_reservation'],uncertain_header=expected['header_reservation'])
        before=dict(self.costs)
        try:
            require(self._guard('BEFORE_ATTEMPT_INTENT',dict(index=index,expected=dict(expected),
                reservation=dict(reserve),maximum_metadata_bytes=8192,maximum_native_bytes=0 if expected['private_response'] else 65536,
                maximum_header_bytes=0 if expected['private_response'] else 16384,state=self.snapshot())) is True,
                'Fresh attempt admission required')
        except BaseException:
            self._hold('STORAGE_GUARD_REFUSED')
            if self.rows.get(month):self._close_month(month,False)
            return self.snapshot()
        # Once intent publication may have begun, never restore its exposure.
        self.cursor+=1
        for k,v in reserve.items():self.costs[k]+=v
        try:
            self._capacities()
            intent=self._publication(dict(kind='nldas_monthly_campaign_intent_v1',index=index,
                expected=expected,costs_before=before,reservation=reserve),'metadata',1024)
            self.retention['metadata_bytes']+=intent['bytes'];self.retention['files']+=1
        except BaseException:
            self.retention_complete=False;self._hold('PUBLICATION_REFUSED');return self.snapshot()
        try:
            result=runner(dict(expected),list(self.months[month]))
        except BaseException:
            self.retention_complete=False;self._hold('RUNNER_REFUSED');self._close_month(month,False)
            return self.snapshot()
        try:
            charged_before_capture=dict(self.costs)
            rows_before_capture=len(self.rows.get(month,[]))
            if not self._capture(index,expected,result,intent):self._hold('ATTEMPT_NOT_COMPLETE')
        except BaseException:
            # Unbound/malformed results cannot credit their self-reported
            # cheap settlement. Retain full exposure until a hash-bound row
            # actually records the independently replayed journal.
            if len(self.rows.get(month,[]))==rows_before_capture:self.costs=charged_before_capture
            self.retention_complete=False;self._hold('RESULT_CONTRACT_REFUSED')
        if self.status=='HOLD':self._close_month(month,False)
        elif index%3==2:
            self._close_month(month,True)
            if month in self.month_refs and self.status=='OPEN':self.completed_months+=1
        if self.status=='OPEN' and self.cursor==len(self._positions):self.status='OFFLINE_SELECTED_SCOPE_COMPLETE'
        return self.snapshot()

    def receipt(self):
        result=dict(kind='nldas_monthly_campaign_fixture_receipt_v1',policy='NO_RETRY',
            artifact_root=str(self.root),state=self.snapshot(),
            month_manifest_columns=['month_index','bytes','sha256'],
            month_manifests=[[i,r['bytes'],r['sha256']] for i,r in sorted(self.month_refs.items())],**FLAGS)
        require(len(canonical(result))<=32768,'Fixed closeout receipt exceeded')
        return result
