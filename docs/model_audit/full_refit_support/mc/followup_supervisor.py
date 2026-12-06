"""Monitor every accepted fit, preserving fixed scoring streams and final full reports."""
import datetime
import fcntl
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import time

REPO = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_worktrees/model_audit_20261205')
CONTROL = Path(__file__).resolve().parents[1]
MC = CONTROL / 'mc'
ENV = dict(os.environ, OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1', MKL_NUM_THREADS='1')

def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def read(path):
    return json.loads(Path(path).read_text())

def write_status(value):
    path = MC / 'followup_status.json'
    temporary = path.with_name(path.name + '.' + str(os.getpid()) + '.tmp')
    temporary.write_text(json.dumps(value, indent=2, allow_nan=False) + '\n')
    temporary.replace(path)

def event(kind, **values):
    record = dict(time=now(), event=kind, **values)
    with (MC / 'followup_events.jsonl').open('a') as handle:
        handle.write(json.dumps(record, allow_nan=False) + '\n')
    print(json.dumps(record, allow_nan=False), flush=True)

def execute(output, command, timeout=1200):
    # Existing complete reports are reused by analyze(); incomplete reports are
    # preserved for diagnosis. This command is only used for missing outputs.
    if output.exists():
        raise RuntimeError('Refusing to overwrite existing Monte Carlo evidence: ' + str(output))
    log = output.with_suffix('.log')
    with log.open('a') as handle:
        process = subprocess.run(command, cwd=REPO, env=ENV, stdout=handle,
                                 stderr=subprocess.STDOUT, timeout=timeout)
    result = read(output) if output.exists() else {}
    passed = process.returncode == 0 and result.get('completed') is True
    event('monte_carlo_command_finished', command=command, returncode=process.returncode,
          passed=passed, output=str(output), log=str(log))
    if not passed:
        raise RuntimeError('Monte Carlo execution requires review; evidence retained: ' + str(log))

def analyze(run_id=None):
    name = run_id or 'all_accepted'
    output = MC / (name + '.json')
    if not output.exists():
        command = ['Rscript', '--vanilla', 'scripts/check_gaussian_refit_monte_carlo.R',
                   str(CONTROL / 'campaign.json'), str(output)]
        if run_id:
            command.append(run_id)
        execute(output, command)
    elif read(output).get('completed') is not True:
        raise RuntimeError('Existing incomplete Monte Carlo evidence is preserved: ' + str(output))
    actual_output = MC / (name + '.actual_cache.json')
    if not actual_output.exists():
        execute(actual_output, ['Rscript', '--vanilla', str(MC / 'check_actual_cache_monte_carlo.R'),
                                str(REPO), str(CONTROL / 'campaign.json'), str(output), str(actual_output)])
    elif read(actual_output).get('completed') is not True:
        raise RuntimeError('Existing incomplete actual-cache evidence is preserved: ' + str(actual_output))
    return read(output), read(actual_output)

def maximum_primary_change(rows):
    values = [float(row['relative_difference']) for row in rows
              if row['method'] != 'seven_quantile_grid']
    if len(values) != 8 or not all(math.isfinite(value) and value >= 0 for value in values):
        raise RuntimeError('Incomplete primary Monte Carlo comparison')
    return max(values)

def individual_flags(run_id, frozen, actual):
    if set(frozen['cases']) != {run_id} or set(actual['cases']) != {run_id}:
        raise RuntimeError('Individual Monte Carlo reports have unexpected case identities')
    f, a = frozen['cases'][run_id], actual['cases'][run_id]
    frozen_key = '8192_vs_16384' if '8192_vs_16384' in f['comparisons'] else '4096_vs_8192'
    actual_key = 'actual4096_vs_16384' if 'actual4096_vs_16384' in a['comparisons'] else 'actual4096_vs_8192'
    frozen_max = maximum_primary_change(f['comparisons'][frozen_key])
    actual_max = maximum_primary_change(a['comparisons'][actual_key])
    flags = dict(frozen_primary_stable=f.get('primary_change_at_most_one_percent') is True,
                 actual_primary_stable=a.get('actual_primary_change_at_most_one_percent') is True,
                 exact_cache_regeneration=a.get('exact_regeneration_identical') is True,
                 frozen_maximum_primary_relative_change=frozen_max,
                 actual_maximum_primary_relative_change=actual_max,
                 actual_production_seed=a['actual_seed'],
                 frozen_report=str(MC / (run_id + '.json')),
                 actual_cache_report=str(MC / (run_id + '.actual_cache.json')))
    flags['passed'] = (f.get('computation_completed') is True and a.get('completed') is True
                       and flags['frozen_primary_stable'] and flags['actual_primary_stable']
                       and flags['exact_cache_regeneration'] and frozen_max <= .01 and actual_max <= .01)
    return flags

def main():
    lock = (MC / 'followup_supervisor.lock').open('a')
    fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    event('controller_started', pid=os.getpid(), source_sha256=sha(__file__),
          monitoring_policy='Check every accepted case promptly, then retain the complete 15-case assessment')
    individual = {}
    try:
        while True:
            state = read(CONTROL / 'status.json')
            accepted = [rid for rid, case in state['cases'].items() if case.get('status') == 'accepted']
            for run_id in accepted:
                if run_id in individual:
                    continue
                write_status(dict(time=now(), state='monitoring', accepted=len(accepted),
                                  individually_checked=len(individual), current_case=run_id,
                                  individual_cases=individual, campaign_state=state.get('state')))
                frozen, actual = analyze(run_id)
                individual[run_id] = individual_flags(run_id, frozen, actual)
                event('individual_stability_checked', run_id=run_id, **individual[run_id])
                if not individual[run_id]['passed']:
                    raise RuntimeError('Individual Monte Carlo stability requires root review: ' + run_id)
            record = dict(time=now(), state='monitoring', accepted=len(accepted),
                          pilot_accepted=sum('_20221225_' in rid for rid in accepted),
                          individually_checked=len(individual), individual_cases=individual,
                          campaign_state=state.get('state'))
            write_status(record)
            if len(accepted) == 15:
                frozen, actual = analyze()
                if (set(frozen['cases']) != set(accepted) or set(actual['cases']) != set(accepted)
                        or frozen.get('successful_cases') != 15):
                    raise RuntimeError('Final Monte Carlo assessment does not cover all accepted cases')
                if not all(frozen['cases'][rid].get('primary_change_at_most_one_percent') is True
                           and actual['cases'][rid].get('actual_primary_change_at_most_one_percent') is True
                           and actual['cases'][rid].get('exact_regeneration_identical') is True for rid in accepted):
                    raise RuntimeError('Final Monte Carlo stability requires root review')
                record.update(time=now(), state='complete', all_frozen_mc_and_actual_cache_checks_completed=True)
                write_status(record)
                event('all_fifteen_monte_carlo_checks_complete')
                break
            if state.get('state') in ('needs_review', 'interrupted_retained'):
                record.update(state='stopped_for_campaign_review')
                write_status(record)
                event('campaign_requires_review', campaign_state=state['state'])
                break
            time.sleep(15)
    except Exception as error:
        write_status(dict(time=now(), state='needs_review', error=str(error),
                          individual_cases=individual, individually_checked=len(individual)))
        event('monte_carlo_requires_review', error=str(error))
        raise

if __name__ == '__main__':
    main()
