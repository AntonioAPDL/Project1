#!/usr/bin/env python3
"""Read-only continuation/pilot/consumer evidence review; never launches work."""
from datetime import datetime, timedelta
import hashlib
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
from zoneinfo import ZoneInfo

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / 'scripts'))
import gauge_history_continuation as c


def main():
    frozen = c.read(c.ROOT / 'source.freeze.json')
    for ref in frozen['sources'] + frozen['old_closeouts']:
        assert c.identity(ref['path']) == ref
    assert c.identity(frozen['permission']['path']) == frozen['permission']
    p = c.read(c.ROOT / 'permission.json')
    pilot = c.audit.verify(c.ROOT / 'gauge.0167', 'gauge', [167], c.runtime.document(p['preparation']))
    saved = c.read(c.ROOT / 'gauge.0167.closeout.json')
    assert all(pilot[k] == saved[k] for k in ('status', 'costs', 'daily', 'native_references', 'boundaries', 'issues'))
    assert pilot['status'] == 'CANDIDATE_BATCH_REPLAYED'
    probe = c.read(c.ROOT / 'union.export.probe.json')
    assert probe['status'] == 'PASS'
    for ref in c.runtime.document(probe['catalog'])['outputs'].values():
        assert c.identity(ref['path']) == ref
    assert c.identity(probe['boundary_candidate']['output']['path']) == probe['boundary_candidate']['output']
    suites = []
    for path in sorted((c.ROOT / 'consumer_checks').glob('suite*.xml')):
        root = ET.parse(path).getroot()
        failures = root.findall('.//failure') + root.findall('.//error')
        assert root.findall('.//testcase') and not failures and not root.findall('.//skipped')
        suites.append(dict(evidence=c.identity(path), junit_expectation_records=len(root.findall('.//testcase')), failures=0))
    assert len(suites) == 3
    for ref in c.read(c.ROOT / 'consumer.current.sources.json')['sources']:
        assert c.identity(ref['path']) == ref
    for ref in json.loads((REPO / 'docs/model_audit/gefs_native_closeout_health_20261213.json').read_bytes())['review_context']['preserved_user_files']:
        assert c.identity(ref['path']) == ref
    progress = c.state()
    processes = {name: c.alive(c.read(c.ROOT / name)['wrapper']) for name in ['background.launch.json', 'monitor.launch.json']}
    observed = datetime.now(ZoneInfo('America/Los_Angeles'))
    result = dict(status='PASS_SAVED_EVIDENCE_AND_LIVE_READBACK', observed_pacific=observed.isoformat(),
        progress=progress, processes_alive=processes, pilot_costs=pilot['costs'],
        r_suites=suites, full_data_model_fits_started=0, article_changed=False,
        protocol_source_checkout=str(Path(frozen['sources'][0]['path']).parents[1]),
        union_probe=c.identity(c.ROOT / 'union.export.probe.json'),
        source_freeze=c.identity(c.ROOT / 'source.freeze.json'), permission=frozen['permission'],
        scoped_nwm_correspondence=c.identity(REPO / 'docs/model_audit/nwm_operational_reply_20261214.json'),
        source_adopted=False, fitting_authorized=False, provider_requests_here=0)
    if processes['background.launch.json'] and not progress['held']:
        closes=[c.read(path) for path in c.ROOT.glob('gauge.*.closeout.json')]
        interval=max([90]+[r.get('quota',{}).get('minimum_interval_seconds',90) for r in closes])
        central=observed+timedelta(seconds=interval*progress['remaining_windows']+300)
        result['conditional_eta_pacific']=[(central-timedelta(minutes=10)).isoformat(), (central+timedelta(minutes=15)).isoformat()]
        result['eta_assumes_no_new_provider_or_resource_hold']=True
    for name in ('completion.json', 'independent.final.json'):
        if (c.ROOT / name).exists():
            result[name]=c.identity(c.ROOT / name)
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
