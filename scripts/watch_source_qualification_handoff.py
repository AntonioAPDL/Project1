#!/usr/bin/env python3
"""Finite local-file observer for this preparation handoff; never acquires data."""
import argparse
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import time


def read(path):
    return json.loads(Path(path).read_text())


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def compact(observation):
    now = datetime.fromisoformat(observation['observed_utc'].replace('Z','+00:00'))
    freshness = {}
    for key, record in observation['observations'].items():
        stamps = [record['value'].get(k) for k in
                  ('updated_utc','updated_at_utc','observed_utc','heartbeat_utc') if record['value'].get(k)]
        if stamps:
            age = (now-max(datetime.fromisoformat(v.replace('Z','+00:00')) for v in stamps)).total_seconds()
            freshness[key] = dict(age_seconds=round(age,1), status='STALE_OR_FUTURE_CLOCK' if age>180 or age < -60 else 'RECENT')
        else:
            freshness[key] = dict(status='TIMESTAMP_UNAVAILABLE')
    return dict(kind='source_qualification_local_handoff_observer_v1',
        observed_utc=observation['observed_utc'],
        future_collected=observation['future_collected'],
        future_pending=observation['future_pending'], future_held=observation['future_held'],
        older_visited=observation['older_visited'], older_total=observation['older_total'],
        phases={k:v['value'].get('phase', v['value'].get('status', 'UNKNOWN'))
                for k,v in observation['observations'].items()},
        observed_file_identities={k:{field:v[field] for field in ('path','bytes','sha256')}
                for k,v in observation['observations'].items()},
        status_freshness=freshness,
        metadata_next_action=observation['metadata_next_action'],
        original_metadata_deadline_utc=observation['original_deadline_utc'],
        terminal_accepted_receipt=observation['terminal_accepted_receipt'],
        older_inventory_closed_and_usable=observation['older_inventory_closed_and_usable'],
        metadata_acquisition_directories=observation['metadata_acquisition_directories'],
        metadata_acquisition_ledgers=observation['metadata_acquisition_ledgers'],
        observer_network_requests=0, controllers_changed=False, source_adopted=False,
        model_fits_started=0, automatically_launches_follow_on=False)


def put_status(path, value):
    path = Path(path)
    raw = (json.dumps(value, indent=2, sort_keys=True)+'\n').encode()
    if len(raw)>8192:
        raise ValueError('Compact observation exceeds 8 KiB; no unbounded output')
    pending = path.with_name('status.pending.json')
    with pending.open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    pending.replace(path)


def execute(auth_path):
    auth_path = Path(auth_path)
    auth = read(auth_path)
    if not (auth['root_review_approved'] is True and auth['network_requests_authorized']==0 and
            auth['maximum_output_bytes']==16384 and auth['poll_seconds']==60):
        raise ValueError('Exact finite offline observation authority required')
    if sha(__file__) != auth['observer_sha256'] or sha(auth['helper']['path']) != auth['helper']['sha256']:
        raise ValueError('Frozen observer/helper changed')
    deadline = datetime.fromisoformat(auth['until_utc'].replace('Z','+00:00'))
    if deadline.tzinfo is None:
        raise ValueError('Aware finite deadline required')
    if deadline > datetime(2026,12,11,20,tzinfo=timezone.utc):
        raise ValueError('Observer cannot extend beyond December 11 noon Pacific')
    output = Path(auth['output'])
    if output.exists():
        raise ValueError('No observer restart or output overwrite')
    spec = importlib.util.spec_from_file_location('_local_source_handoff_helper', auth['helper']['path'])
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    helper.resource_guard(16384)
    output.mkdir()
    while True:
        now = datetime.now(timezone.utc)
        try:
            # This observer's 16 KiB was reserved before launch. Replacing its
            # bounded local status must continue when acquisitions lack room
            # to reserve the terminal producer's full maximum. Hard caps stay.
            resources = helper.resource_guard(16384, report_only=True)
            observation = helper.live_handoff(helper.COMMON.parent, now.isoformat())
            value = compact(observation)
            reserved = helper.remaining_terminal_reservation()
            value.update(ancillary_logical_bytes=resources['ancillary']['logical_bytes'],
                acquisition_terminal_reservation_bytes=reserved,
                ancillary_headroom_after_terminal_reserve=64*1024**2-resources['ancillary']['logical_bytes']-reserved,
                observer_guard='Actual hard caps plus reserved 16 KiB local output; acquisition guards retain separate terminal allowance')
            settled = {'complete','phase_complete','checkpoint','finished_with_holds','deferred_service','fatal'}
            parents_settled = all(observation['observations'][k]['value'].get('status') in settled
                                  for k in ('future','older'))
            terminal_done = (helper.COMMON/'terminal_audit_r01/completion.json').exists()
            metadata_done = (value['metadata_next_action'] == 'REVIEW_ACTUAL_METADATA_RESULT_AND_SCOPE'
                             or now > helper.aware(value['original_metadata_deadline_utc']))
            finish = now >= deadline or parents_settled and terminal_done and metadata_done
            value.update(observer_status='complete_observation' if finish else 'watching',
                         finish_reason=('observer_deadline' if now >= deadline else
                                        'parents_settled_and_metadata_outcome_available' if finish else None),
                         observer_until_utc=auth['until_utc'], authorization_sha256=sha(auth_path))
        except Exception as error:
            value = dict(kind='source_qualification_local_handoff_observer_v1',
                observer_status='HOLD', observed_utc=now.isoformat(),
                reason=str(error)[:512], observer_network_requests=0,
                controllers_changed=False, source_adopted=False, model_fits_started=0,
                automatically_launches_follow_on=False)
            finish = True
        put_status(output/'status.json', value)
        if finish:
            return value
        time.sleep(min(60, max(0.001,(deadline-datetime.now(timezone.utc)).total_seconds())))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--authorization', required=True, type=Path)
    args = parser.parse_args()
    result = execute(args.authorization)
    print(json.dumps(dict(status=result['observer_status'], observer_network_requests=0)))


if __name__ == '__main__':
    main()
