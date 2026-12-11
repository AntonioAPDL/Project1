#!/usr/bin/env python3
"""Two finite old-prefix diagnostics using the unchanged private HTTP transport.

These profiles check native CSV metadata, calendars and daily arithmetic. There
are no retained same-period NetCDF anchors, so numerical parity is not assessed.
"""
import argparse
import base64
import csv
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import time
import types
from urllib.parse import urlencode

import qualify_nldas_giovanni_pilot as frozen
import qualified_input_resources as resources

PROFILES = {
    'january1993': ('1993-01-01', '1993-01-31'),
    'september2020': ('2020-09-01', '2020-09-25'),
}
CAPTURED = 'BOUNDARY_CALENDAR_METADATA_CAPTURED_NATIVE_PARITY_NOT_ASSESSED'
PARITY = 'NOT_ASSESSED_NO_BOUNDARY_NATIVE_REFERENCES'
LIMITS = frozen.LIMITS.copy()
OLD = resources.BASE/'source_shared_release_20261210_r01'
SPATIAL = OLD/'history/nldas_fixed_regional_rule.r01.json'
PRIOR_MONTH = OLD/'history/giovanni_month_r01/receipt.json'
PRIOR_METADATA = OLD/'history/giovanni_month_r01/native_metadata.independent_replay.json'
POLICY = resources.BASE/'physical_input_readiness_20261210_r01/provider/effective_policy_view.json'
require = resources.require


class Boundary:
    def __init__(self, name):
        require(name in PROFILES, 'Only the two admitted boundary profiles exist')
        self.name = name
        self.start, self.end = [date.fromisoformat(x) for x in PROFILES[name]]
        self.days = (self.end-self.start).days+1
        self.root = resources.ROOT/'history'/('nldas_boundary_'+name+'_r01')
        self.kind = 'nldas_giovanni_old_prefix_boundary_v1:'+name

    def tasks(self):
        end = (self.end+timedelta(days=1)).isoformat()+'T00:00:00'
        rows = [dict(frozen.tasks()[0])]
        for name, identifier, hour in (
            ('precipitation', 'NLDAS_FORA0125_H_2_0_Rainf', 1),
            ('soil', 'NLDAS_NOAH0125_H_2_0_SoilM_0_10cm', 6),
        ):
            start = self.start.isoformat()+f'T{hour:02d}:00:00'
            rows.append(dict(name=name, method='GET', url=frozen.SERVICE+'?'+urlencode(dict(
                data=identifier, location='[37.0625,-122.0625]', time=start+'/'+end)),
                max_body_bytes=64*1024, private_response=False))
        return rows

    def sources(self):
        return frozen.sources()+[resources.identity(resources.__file__), resources.identity(__file__),
            resources.identity(Path(__file__).with_name('audit_nldas_boundary_profiles.py'))]

    def plan(self):
        proof = json.loads(SPATIAL.read_text())
        require(proof['same_regional_rule'] is True and proof['status']=='SAMPLED_FIXED_REGIONAL_RULE_CONFORMS'
                and proof['selected_node']['global_row']==96 and proof['selected_node']['global_column']==23,
                'Existing fixed regional-rule proof required')
        return dict(kind=self.kind, profile=self.name, target_start=self.start.isoformat(),
            target_end=self.end.isoformat(), target_days=self.days, point=[37.0625,-122.0625],
            limits=LIMITS, tasks=self.tasks(), source_bindings=self.sources(),
            expected_hourly_rows=dict(precipitation=self.days*24, soil=self.days*24-5),
            expected_selected_soil_endpoints=self.days*4,
            spatial_proof=resources.identity(SPATIAL), effective_prefix_policy=resources.identity(POLICY),
            prior_interface_context=[resources.identity(PRIOR_MONTH), resources.identity(PRIOR_METADATA)],
            native_references=[], native_parity_assessment=PARITY,
            prior_precision_scope='January2021 retained anchors only; not numerical identity at these boundaries',
            closing_midnight_is_native_support_not_extra_target=True,
            privacy_transport='Unchanged frozen request_once, credentials, token parser and public-body guard',
            source_adopted=False, spatial_definition_changed=False, historical_publication_proven=False,
            full_history_acquisition_authorized=False, fitting_authorized=False, article_changed=False)

    def compare(self, raw, name):
        metadata, values = frozen.parse_csv(raw)
        first = datetime.combine(self.start, datetime.min.time(), timezone.utc)+timedelta(hours=1 if name=='precipitation' else 6)
        count = self.days*24-(0 if name=='precipitation' else 5)
        require(list(values)==[(first+timedelta(hours=h)).isoformat() for h in range(count)],
                'Complete exact boundary hourly calendar required')
        actual = {}
        for row in csv.reader(io.StringIO(raw.decode('utf-8-sig'))):
            require(len(row)==2, 'Two-column native metadata/value format required')
            key = row[0].strip()
            try: datetime.fromisoformat(key.replace('Z','+00:00'))
            except ValueError: pass
            else: break
            require(key and key not in actual, 'Unique nonempty native metadata keys required')
            actual[key] = row[1].strip()
        rain = name=='precipitation'
        expected = dict(prod_name='NLDAS_FORA0125_H.2.0' if rain else 'NLDAS_NOAH0125_H.2.0',
            doi='10.5067/THUF4J1RLSYG' if rain else '10.5067/T4OW83T8EXDO',
            param_short_name='Rainf' if rain else 'SoilM_0_10cm', unit='kg m-2', undef='-9999',
            begin_time=first.strftime('%Y-%m-%d %H:%M:%S'),
            end_time=(self.end+timedelta(days=1)).isoformat()+' 00:00:00', **{'Timestamp (UTC)':'Data'})
        require(all(actual.get(k)==v for k,v in expected.items()), 'Exact source/DOI/quantity/units/range required')
        require(all(Decimal(actual[k])==v for k,v in dict(lat=Decimal('37.0625'),lon=Decimal('-122.0625'),
            lat_resolution=Decimal('.125'),lon_resolution=Decimal('.125')).items()), 'Fixed native point/resolution required')
        require(actual==metadata, 'Native metadata did not reproduce parser view')
        require(all(v>=0 and (rain or v<=100) for v in values.values()), 'Missing or physically invalid boundary value')
        daily = []
        for offset in range(self.days):
            start = datetime.combine(self.start+timedelta(days=offset), datetime.min.time(), timezone.utc)
            hours = range(1,25) if rain else (6,12,18,24)
            selected = [values[(start+timedelta(hours=h)).isoformat()] for h in hours]
            total = sum(selected,Decimal(0))/(1 if rain else 400)
            daily.append(dict(date=start.date().isoformat(), physical_value=str(total),
                units='mm' if rain else 'volumetric_fraction', native_endpoints=len(selected)))
        resolutions = sorted({str(Decimal(1).scaleb(v.as_tuple().exponent)) for v in values.values()})
        return dict(variable=name, status=CAPTURED, metadata=actual, service_rows=len(values),
            exact_hourly_calendar_qualified=True, all_daily_partitions_checked=True, daily=daily,
            boundary_native_reference_count=0, native_parity_assessment=PARITY,
            literal_reported_decimal_resolutions=resolutions,
            precision_interpretation='Reported CSV decimals preserved; no boundary native-error bound inferred',
            source_adopted=False, historical_publication_proven=False)

    def transport(self):
        """Only isolated bindings change; frozen transport functions remain byte-identical."""
        env = dict(vars(frozen)); env.update(ROOT=self.root, LIMITS=LIMITS, tasks=self.tasks, resources=resources)
        def clone(function):
            return types.FunctionType(function.__code__, env, function.__name__, function.__defaults__, function.__closure__)
        return clone(frozen.request_once), clone(frozen.save_raw)

    def execute(self, plan_path, authority_path, *, transport=None, credentials=frozen.credential_pair):
        current = self.plan(); plan_ref = resources.identity(plan_path)
        require(json.loads(Path(plan_path).read_text())==current, 'Exact frozen boundary plan required')
        authority = json.loads(Path(authority_path).read_text())
        require(authority.get('kind')==self.kind and authority.get('root_review_approved') is True and
            authority.get('plan')==plan_ref and authority.get('source_bindings')==self.sources() and
            authority.get('limits')==LIMITS and authority.get('output')==str(self.root) and
            authority.get('fitting_authorized') is False and authority.get('source_adoption_authorized') is False,
            'Exact reviewed boundary authority required')
        expiry = datetime.fromisoformat(authority['expires_utc'])
        require(expiry.tzinfo is not None and datetime.now(timezone.utc)<expiry, 'Expired boundary authority')
        require(not self.root.exists(), 'Fresh single-use boundary output required')
        username,password = credentials()
        default_transport, save_raw = self.transport(); transport = transport or default_transport
        with resources.packet_lock():
            resources.guard(LIMITS['retained_bytes'], packet='history')
            require(not self.root.exists(), 'Another boundary owner already started')
            self.root.mkdir(parents=True)
            deadline = time.monotonic()+min(LIMITS['execution_seconds'],(expiry-datetime.now(timezone.utc)).total_seconds())
            report = dict(kind=self.kind, profile=self.name, status='STARTED', plan=plan_ref,
                authority=resources.identity(authority_path), resource_authorization=resources.identity(resources.ROOT/'resource.authorization.json'),
                source_bindings=self.sources(), started_utc=frozen.now(), records=[], comparisons=[],
                source_adopted=False, spatial_definition_changed=False, historical_publication_proven=False,
                fitting_authorized=False, model_fits_started=0, article_changed=False, full_history_acquired=False,
                auth_body_retained=False, credentials_retained=False, token_retained=False,
                native_parity_assessment=PARITY, boundary_native_reference_count=0)
            events=[]; ledger_bytes=0
            def event(kind, **fields):
                nonlocal ledger_bytes
                row=dict(event=kind, recorded_at_utc=frozen.now(), **fields)
                encoded=(json.dumps(row,sort_keys=True)+'\n').encode()
                cap=64*1024 if kind=='request_settled' or (kind=='wire_charge' and fields.get('uncertain_bytes',0)>0) else 52*1024
                require(ledger_bytes+len(encoded)<=cap, 'Durable ledger/settlement reserve exceeded')
                with (self.root/'requests.jsonl').open('ab') as stream:
                    stream.write(encoded);stream.flush();os.fsync(stream.fileno())
                ledger_bytes+=len(encoded);events.append(row)
            budget=dict(deadline=deadline, attempted=set(), event=event); token=None
            try:
                encoded=base64.b64encode((username+':'+password).encode()).decode()
                status,_,raw=transport(self.tasks()[0],budget,'Basic '+encoded)
                require(status==200,'Earthdata authentication did not complete')
                token=frozen.token_from(raw);del raw,encoded
                report['authentication']='COMPLETED_PRIVATE_RESPONSE_DISCARDED'
                for task in self.tasks()[1:]:
                    status,headers,raw=transport(task,budget,'Bearer '+token)
                    raw=frozen.safe_public_body(raw,(token,username,password))
                    ref=save_raw(self.root/(task['name']+'.response.gz'),gzip.compress(raw,compresslevel=9,mtime=0))
                    report['records'].append(dict(name=task['name'],status=status,headers=headers,native_gzip=ref,
                        uncompressed_bytes=len(raw),uncompressed_sha256=hashlib.sha256(raw).hexdigest()))
                    require(status==200,'Giovanni response stopped this boundary profile')
                    result=self.compare(raw,task['name']);report['comparisons'].append(result)
                    require(result['status']==CAPTURED and result['native_parity_assessment']==PARITY,
                        'Boundary calendar check promoted unsupported numerical claim')
                report['status']=CAPTURED
            except BaseException as error:
                report['status']='HOLD';report['error_category']=type(error).__name__
            finally:
                token=username=password=None
                settled=[e for e in events if e['event']=='request_settled']
                report['attempts']=len(budget['attempted'])
                report['costs']={k:sum(e[k] for e in settled) for k in
                    ('body_wire_bytes','header_bytes','uncertain_body_bytes','uncertain_header_bytes')}
                report['finished_utc']=frozen.now()
                report['ledger']=resources.identity(self.root/'requests.jsonl') if events else None
                report['accounting_scope']='UTC reservations, fragment charges and settlements; no private auth body'
                resources.save(self.root/'receipt.json',report,packet='history')
        return report


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('profile',choices=PROFILES)
    parser.add_argument('--plan',type=Path);parser.add_argument('--authority',type=Path);args=parser.parse_args()
    try:
        selected=Boundary(args.profile)
        if args.plan is None:print(json.dumps(selected.plan(),indent=2,sort_keys=True))
        else:
            require(args.authority is not None,'Separate bounded authority required')
            result=selected.execute(args.plan,args.authority)
            print(json.dumps({k:result[k] for k in ('status','attempts','costs','model_fits_started')}))
    except Exception as error:
        print(json.dumps(dict(status='PREFLIGHT_OR_FINALIZATION_REFUSED',error_category=type(error).__name__)))
        raise SystemExit(2) from None
