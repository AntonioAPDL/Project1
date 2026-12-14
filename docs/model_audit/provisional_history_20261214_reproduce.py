#!/usr/bin/env python3
"""Read-only pilot and live progress check; no collection or credential loading."""
import hashlib
import json
from pathlib import Path
import sys

REPO=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(REPO/'scripts'))
import provisional_history_controller as controller
from monitor_provisional_history_r02 import read_stable

controller.read=read_stable

h=json.loads(Path(__file__).with_name('provisional_history_20261214.json').read_bytes())
for ref in h['evidence'].values():
    raw=Path(ref['path']).read_bytes()
    assert len(raw)==ref['bytes'] and hashlib.sha256(raw).hexdigest()==ref['sha256']
for ref in controller.read(controller.ROOT/'source.freeze.json')['sources']:
    assert controller.runtime.owned.identity(ref['path'])==ref
prep=controller.read(controller.PREPARATION)
for name,selection in [('nldas',[1]),('gauge',[0])]:
    actual=controller.independent.verify(controller.ROOT/(name+'.0000'),name,selection,prep)
    old=controller.read(controller.ROOT/(name+'.0000.closeout.json'))
    assert all(actual[k]==old[k] for k in ('status','costs','daily','native_references','boundaries','issues'))
    assert actual['status']=='CANDIDATE_BATCH_REPLAYED'
assert all(h[k] is False for k in ('source_adopted','training_use_permitted','fitting_authorized','article_changed'))
progress=controller.state()
print(json.dumps(dict(status='PASS_REAL_PILOT_REPLAY',current_progress=progress,
    monitor_latest=h['monitor_latest'],final_independent_review=h['final_independent_review_path'],
    provider_requests_here=0,model_fits_started=0),sort_keys=True))
