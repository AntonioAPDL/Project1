"""Offline regressions for frozen execution binding and cancellation settlement."""
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from types import SimpleNamespace

import pytest

SCRIPTS = Path(__file__).resolve().parents[2] / 'scripts'
sys.path.insert(0, str(SCRIPTS))
import cfs_bounded_capture as capture


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def descriptor():
    return {'id': 'metadata', 'url': 'https://gdex.ucar.edu/datasets/d093000/',
            'category': 'metadata', 'metadata_only': True,
            'max_body_bytes': 8, 'expected_status': 200}


@pytest.fixture
def frozen_execution(tmp_path):
    """Use a collector sentinel so no test can accidentally perform a request."""
    runtime = tmp_path / 'integrity_runtime' / 'run'
    frozen = runtime / 'source_freezes' / 'integrity'
    frozen.mkdir(parents=True)
    runner = frozen / 'execute_cfs_manifest.py'
    shutil.copyfile(SCRIPTS / runner.name, runner)
    helper = frozen / 'cfs_bounded_capture.py'
    helper.write_text('class BoundedCapture:\n'
                      '    def __init__(self, *args, **kwargs):\n'
                      '        raise AssertionError("COLLECTOR_REACHED")\n')
    manifest = frozen / 'manifest.json'
    manifest.write_text(json.dumps({'tasks': [descriptor()]}, sort_keys=True) + '\n')
    records = [{'source_path': str(path), 'frozen_path': str(path),
                'bytes': len(path.read_bytes()), 'sha256': digest(path.read_bytes())}
               for path in (runner, helper, manifest)]
    (frozen / 'source_freeze.json').write_text(json.dumps(records))

    def run(manifest_path=manifest, *, pythonpath=None):
        env = dict(os.environ)
        if pythonpath is not None:
            env['PYTHONPATH'] = str(pythonpath)
        return subprocess.run([sys.executable, '-B', str(runner), '--manifest', str(manifest_path),
            '--runtime', str(runtime), '--prior-runtime', str(tmp_path / 'unused_prior'),
            '--phase', 'integrity', '--policy', 'A', '--execute', '--frozen'],
            capture_output=True, text=True, check=False, env=env, timeout=15)

    return SimpleNamespace(runtime=runtime, frozen=frozen, manifest=manifest,
                           helper=helper, run=run)


def test_correct_frozen_path_bytes_and_helper_reach_collector_sentinel(frozen_execution):
    result = frozen_execution.run()
    assert result.returncode != 0
    assert 'COLLECTOR_REACHED' in result.stderr
    assert not (frozen_execution.runtime / 'capture').exists()


@pytest.mark.parametrize('changed_tasks', [False, True])
def test_external_same_basename_manifest_cannot_execute_even_with_identical_bytes(
        tmp_path, frozen_execution, changed_tasks):
    external = tmp_path / frozen_execution.manifest.name
    raw = frozen_execution.manifest.read_bytes()
    if changed_tasks:
        data = json.loads(raw)
        data['tasks'][0]['url'] += '?foreign-request=1'
        raw = json.dumps(data).encode()
    external.write_bytes(raw)
    result = frozen_execution.run(external)
    assert result.returncode != 0
    assert 'captured manifest path' in result.stderr
    assert 'COLLECTOR_REACHED' not in result.stderr
    assert not (frozen_execution.runtime / 'capture').exists()


def test_changed_bytes_at_frozen_manifest_path_fail_before_collection(frozen_execution):
    data = json.loads(frozen_execution.manifest.read_bytes())
    data['tasks'][0]['max_body_bytes'] = 9
    frozen_execution.manifest.write_text(json.dumps(data))
    result = frozen_execution.run()
    assert result.returncode != 0 and 'identity changed' in result.stderr
    assert 'COLLECTOR_REACHED' not in result.stderr


def test_foreign_imported_helper_is_rejected_even_when_saved_copy_hashes_match(
        tmp_path, frozen_execution):
    foreign = tmp_path / 'foreign'
    foreign.mkdir()
    helper = foreign / frozen_execution.helper.name
    # Identical helper bytes make this a path-binding test, independent of hashes.
    shutil.copyfile(frozen_execution.helper, helper)
    startup = tmp_path / 'startup'
    startup.mkdir()
    (startup / 'sitecustomize.py').write_text(
        'import importlib.util, sys\n'
        f'spec = importlib.util.spec_from_file_location("cfs_bounded_capture", {str(helper)!r})\n'
        'module = importlib.util.module_from_spec(spec)\n'
        'sys.modules[spec.name] = module\n'
        'spec.loader.exec_module(module)\n')
    result = frozen_execution.run(pythonpath=startup)
    assert result.returncode != 0
    assert 'captured transport dependency' in result.stderr
    assert 'COLLECTOR_REACHED' not in result.stderr
    assert not (frozen_execution.runtime / 'capture').exists()


@pytest.mark.parametrize('interruption', [KeyboardInterrupt('stop now'), SystemExit(7)])
def test_cancellation_preserves_type_and_partial_evidence_after_accounting_settlement(
        tmp_path, monkeypatch, interruption):
    monkeypatch.setattr(capture.shutil, 'disk_usage', lambda _: SimpleNamespace(free=10**12))
    calls = []

    class InterruptedResponse(io.BytesIO):
        status = 200
        headers = {'Content-Length': '4'}

        def __init__(self):
            super().__init__(b'abcd')
            self.read_count = 0

        def read(self, count):
            self.read_count += 1
            if self.read_count == 1:
                return b'ab'
            raise interruption

    response = InterruptedResponse()

    def opener(*args, **kwargs):
        calls.append(1)
        return response

    collector = capture.BoundedCapture(tmp_path / 'cancel_runtime' / 'capture',
                                       opener=opener, pace_seconds=0)
    task = descriptor()
    collector.register_manifest('cancel', [task], policy='A')
    with pytest.raises(type(interruption)) as caught:
        collector.fetch(task)
    assert caught.value is interruption
    if isinstance(interruption, SystemExit):
        assert caught.value.code == 7
    state = collector.snapshot()
    assert state['active'] == state['reserved_bytes'] == 0
    assert state['packages']['A']['active'] == state['packages']['A']['reserved_bytes'] == 0
    assert state['charged_bytes'] == state['packages']['A']['charged_bytes'] == 8
    assert state['observed_bytes'] == state['packages']['A']['observed_bytes'] == 2
    request = state['requests'][capture.transport_key(task)]
    attempt = request['attempt_records'][0]
    assert attempt['status'] == 'failed' and attempt['error']['type'] == type(interruption).__name__
    assert attempt['bytes'] == 2 and attempt['sha256'] == digest(b'ab')
    assert Path(attempt['path']).read_bytes() == b'ab'
    assert request['cache'] is None and calls == [1] and response.read_count == 2
