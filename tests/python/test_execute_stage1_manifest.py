"""A failed finite capture must not signal success to a calling workflow."""
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
import execute_stage1_manifest as driver


@pytest.mark.parametrize('failure,expected_exit,expected_requests', [(None, 0, 2), ('HTTP429', 2, 1), ('HTTP404', 2, 2)])
def test_finite_execution_status_and_retained_negative_evidence(tmp_path, monkeypatch, failure, expected_exit, expected_requests):
    root = tmp_path / 'fixture_runtime' / 'stage1'
    frozen = root / 'frozen_fixture'
    frozen.mkdir(parents=True)
    manifest = frozen / 'manifest.json'
    tasks = [{'id': str(i), 'url': 'https://gdex.ucar.edu/datasets/d093000/',
              'max_body_bytes': 8, 'category': 'metadata'} for i in range(2)]
    manifest.write_text(json.dumps({'tasks': tasks}))
    (frozen / 'source_freeze.json').write_text('[]')
    body = frozen / 'fixture.response'
    body.write_bytes(b'test')
    called = []
    class Capture:
        def __init__(self, path):
            self.root = path
        def fetch(self, task):
            called.append(task['id'])
            if failure:
                raise RuntimeError(failure)
            return b'test', {'Content-Length': '4'}
        def response_path(self, task):
            return body
    monkeypatch.setattr(driver, 'BoundedCapture', Capture)
    monkeypatch.setattr(sys, 'argv', ['execute_stage1_manifest', '--manifest', str(manifest),
        '--output', str(root), '--phase', 'fixture', '--execute', '--frozen'])
    if expected_exit:
        with pytest.raises(SystemExit) as error:
            driver.main()
        assert error.value.code == expected_exit
    else:
        driver.main()
    receipt = json.loads((root / 'fixture_receipt.json').read_text())
    assert len(called) == expected_requests
    assert receipt['all_requests_complete'] == (failure is None)
    assert all(r['complete'] == (failure is None) for r in receipt['records'])
    assert receipt['model_fits_started'] == 0
