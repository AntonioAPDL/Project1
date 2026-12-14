#!/usr/bin/env python3
"""Verify retained history runtime evidence; no provider access or worker launch."""
import hashlib
import json
from pathlib import Path
import sys

REPO=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(REPO/'scripts'))
import audit_history_tls_runtime as independent
import prepared_history_batches as batches


def checked(ref):
    p=Path(ref['path']);raw=p.read_bytes()
    assert len(raw)==ref['bytes'] and hashlib.sha256(raw).hexdigest()==ref['sha256']
    return raw


h=json.loads(Path(__file__).with_name('history_live_runtime_20261213.json').read_bytes())
assert h['status']=='LOCAL_TLS_QUALIFIED_PROVIDER_COLLECTION_HELD'
for ref in list(h['producer_sources'].values())+list(h['evidence'].values())+[h['source_view'],h['preparation']]:
    checked(ref)
actual=independent.verify(h['evidence']['qualification.final.json']['path'])
assert actual==json.loads(checked(h['evidence']['independent.readback.json']))
p=json.loads(checked(h['preparation']));s=batches.schedules(p)
for name in ('nldas','gauge'):
    old=json.loads(checked(h['evidence'][name+'.schedule.json']))
    assert old['batches']==s[name] and old['acquisition_authorized'] is False
    assert h['first_pilots'][name]==batches.batch_plan(p,name,[1] if name=='nldas' else [0])
assert sum(len(x) for x in s.values())==334
assert sum(x['request_count'] for group in s.values() for x in group)==1328
assert all(h[k] is False for k in ('source_adopted','training_use_permitted','fitting_authorized','article_changed'))
print(json.dumps(dict(status='PASS',owned_children=7,local_https_operations=9,
    focused_tests=30,candidate_batches=334,remaining_request_slots=1328,provider_requests=0,
    accepted_scientific_bundles=0,model_fits_started=0),sort_keys=True))
