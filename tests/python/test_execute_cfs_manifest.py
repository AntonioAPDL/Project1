"""The finite-manifest entry point remains offline unless explicitly launched."""
import json
from pathlib import Path
import subprocess
import sys

SCRIPT = Path(__file__).resolve().parents[2] / 'scripts' / 'execute_cfs_manifest.py'


def run(tmp_path, spec, *extra):
    manifest = tmp_path / 'manifest.json'
    manifest.write_text(json.dumps(spec))
    return subprocess.run([sys.executable, '-B', str(SCRIPT), '--manifest', str(manifest),
        '--runtime', str(tmp_path / 'unused_runtime' / 'execution'),
        '--prior-runtime', str(tmp_path / 'absent_prior'), '--phase', 'fixture', *extra],
        capture_output=True, text=True)


def test_plan_is_offline_and_does_not_create_runtime(tmp_path):
    result = run(tmp_path, {'tasks': [{'id': 'one', 'url': 'https://www.ncei.noaa.gov/test',
                                      'max_body_bytes': 1024}]})
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report['network_requests'] == 0
    assert report['response_caps_sum'] == 1024
    assert not (tmp_path / 'unused_runtime').exists()


def test_duplicate_tasks_are_rejected_before_execution(tmp_path):
    task = {'id': 'one', 'max_body_bytes': 1024}
    result = run(tmp_path, {'tasks': [task, task]})
    assert result.returncode != 0
    assert 'finite unique' in result.stderr
    assert not (tmp_path / 'unused_runtime').exists()


def test_frozen_mode_cannot_bypass_source_manifest(tmp_path):
    result = run(tmp_path, {'tasks': [{'id': 'one', 'max_body_bytes': 1}]}, '--execute', '--frozen')
    assert result.returncode != 0
    assert 'source_freeze.json' in result.stderr
    assert not (tmp_path / 'unused_runtime' / 'execution' / 'capture').exists()
