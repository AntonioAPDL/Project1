#!/usr/bin/env python3
"""Explicit blank-separator repair and nonrepeating January continuation.

V1 source, plans, HOLD, native body and spent charges remain immutable. The
continuation reuses Rainf and requests only fresh private auth plus unattempted
soil. Blank CSV separators are ignored for parsing; native bytes remain intact.
"""
import argparse
import json
from pathlib import Path
import types

import qualify_nldas_boundary_profiles as prior
import qualified_input_resources as resources

require=resources.require


def nonblank(raw):
    return b''.join(line for line in raw.splitlines(keepends=True) if line.strip())


class Boundary(prior.Boundary):
    def __init__(self,name):
        super().__init__(name)
        self.previous_root=self.root;self.root=self.root.with_name(self.root.name[:-2]+'02')
        self.kind='nldas_giovanni_old_prefix_boundary_v2:'+name
        self.previous_plan=resources.ROOT/'history/plans'/(name+'.plan.r01.json')
        self.previous_authority=resources.ROOT/'history/plans'/(name+'.authority.r01.json')
        self.limits=prior.LIMITS.copy()
        if name=='january1993':
            require((self.previous_root/'receipt.json').is_file(),'Retained January HOLD required')
            self.old_bytes=resources.measure(self.previous_root)['logical_bytes']
            self.previous_preparation_bytes=sum(resources.identity(p)['bytes'] for p in (self.previous_plan,self.previous_authority))
            self.limits.update(attempts=2,scientific_gets=1,body_wire_bytes=80*1024,header_bytes=32*1024,
                retained_bytes=512*1024-self.old_bytes-self.previous_preparation_bytes-32*1024)
            require(self.limits['retained_bytes']>128*1024,'January cumulative retention reserve unavailable')
        else:
            require(not self.previous_root.exists(),'September v1 must remain wholly unattempted')

    def tasks(self):
        rows=super().tasks()
        return [rows[0],rows[2]] if self.name=='january1993' else rows

    def sources(self):
        return super().sources()+[resources.identity(__file__),resources.identity(
            Path(__file__).with_name('audit_nldas_boundary_profiles_v2.py'))]

    def plan(self):
        plan=super().plan();plan['limits']=self.limits
        plan.update(superseded_plan=resources.identity(self.previous_plan),
            superseded_authority=resources.identity(self.previous_authority),
            revision_reason='Actual native CSV contains a blank separator row; ignore blank rows only, preserve nonblank strict parsing',
            original_source_and_native_bytes_unchanged=True,unsupported_numerical_parity_inferred=False,
            cumulative_january_attempt_ceiling=4 if self.name=='january1993' else None,
            blank_separator_handling='Whitespace-only physical lines skipped for parsing; raw native response retained unchanged')
        if self.name=='january1993':
            old=json.loads((self.previous_root/'receipt.json').read_text())
            require(old['status']=='HOLD' and old['attempts']==2 and len(old['records'])==1 and
                old['records'][0]['name']=='precipitation' and old['records'][0]['status']==200 and old['comparisons']==[],
                'Exact retained pre-soil January failure required')
            record=old['records'][0]
            require(resources.identity(record['native_gzip']['path'])==record['native_gzip'],'Retained Rainf native body changed')
            plan.update(prior_attempt_receipt=resources.identity(self.previous_root/'receipt.json'),
                reused_native_records=[record],previous_packet_bytes=self.old_bytes,
                previous_preparation_bytes=self.previous_preparation_bytes,
                new_plan_and_authority_reserved_bytes=32*1024,
                cumulative_retained_bytes_ceiling=512*1024,prior_attempts_preserved=2)
        else:plan.update(reused_native_records=[],prior_attempts_preserved=0)
        return plan

    def compare(self,raw,name):
        result=super().compare(nonblank(raw),name)
        result['empty_csv_rows_skipped']=sum(not line.strip() for line in raw.splitlines())
        return result

    def transport(self):
        env=dict(vars(prior.frozen));env.update(ROOT=self.root,LIMITS=self.limits,tasks=self.tasks,resources=resources)
        def clone(function):return types.FunctionType(function.__code__,env,function.__name__,function.__defaults__,function.__closure__)
        return clone(prior.frozen.request_once),clone(prior.frozen.save_raw)

    def execute(self,*args,**kwargs):
        # Clone the frozen v1 worker with the reduced explicit continuation caps.
        env=dict(vars(prior));env.update(LIMITS=self.limits)
        method=prior.Boundary.execute
        worker=types.FunctionType(method.__code__,env,method.__name__,method.__defaults__,method.__closure__)
        worker.__kwdefaults__=method.__kwdefaults__
        return worker(self,*args,**kwargs)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('profile',choices=prior.PROFILES)
    parser.add_argument('--plan',type=Path);parser.add_argument('--authority',type=Path);args=parser.parse_args()
    try:
        selected=Boundary(args.profile)
        if args.plan is None:print(json.dumps(selected.plan(),indent=2,sort_keys=True))
        else:
            require(args.authority is not None,'Separate continuation authority required')
            result=selected.execute(args.plan,args.authority)
            print(json.dumps({k:result[k] for k in ('status','attempts','costs','model_fits_started')}))
    except Exception as error:
        print(json.dumps(dict(status='PREFLIGHT_OR_FINALIZATION_REFUSED',error_category=type(error).__name__)))
        raise SystemExit(2) from None
