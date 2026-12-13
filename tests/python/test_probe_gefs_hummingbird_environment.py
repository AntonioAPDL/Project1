"""Software qualification logic only; no remote job, installation or HTTP."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import pytest

SOURCE = Path(__file__).resolve().parents[2]/'scripts/probe_gefs_hummingbird_environment.py'
spec = importlib.util.spec_from_file_location('hb_environment_probe_tests', SOURCE)
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)


def importer(name):
    return SimpleNamespace(__version__='fixture-version', __file__=str(SOURCE),
                           codes_get_api_version=lambda: 'fixture-api')


def test_probe_requires_slurm_allocation(tmp_path, monkeypatch):
    monkeypatch.delenv('SLURM_JOB_ID', raising=False)
    with pytest.raises(ValueError, match='Slurm'):
        m.inspect_environment(tmp_path/'report.json', importer)
    assert not (tmp_path/'report.json').exists()


def test_exact_production_dependencies_and_no_quota_inference(tmp_path, monkeypatch):
    monkeypatch.setenv('SLURM_JOB_ID', '1234')
    output = tmp_path/'report.json'
    result = m.inspect_environment(output, importer)
    assert result['status'] == 'PASS_OFFLINE_SOFTWARE'
    assert result['interpreter_invocation'] == sys.executable
    assert set(result['dependencies']) == {'requests','eccodes'}
    assert result['dependencies']['eccodes']['native_api_version'] == 'fixture-api'
    assert result['storage']['user_quota_checked'] is False
    assert result['actual_HTTP_requests'] == result['installations'] == 0
    assert result['source_adopted'] is result['fitting_authorized'] is False
    assert json.loads(output.read_text()) == result


def test_missing_http_dependency_held_without_exception_text(tmp_path, monkeypatch):
    monkeypatch.setenv('SLURM_JOB_ID', '1234')
    def missing(name):
        if name == 'requests': raise ImportError('fixture-sensitive-text-must-not-appear')
        return importer(name)
    output = tmp_path/'report.json'
    result = m.inspect_environment(output, missing)
    assert result['status'] == 'HOLD'
    assert result['dependency_error_categories'] == {'requests':'ImportError'}
    assert 'fixture-sensitive-text' not in output.read_text()


def test_repeated_or_symlink_output_refused(tmp_path, monkeypatch):
    monkeypatch.setenv('SLURM_JOB_ID', '1234')
    output = tmp_path/'report.json'
    m.inspect_environment(output, importer)
    with pytest.raises(ValueError): m.inspect_environment(output, importer)
    link = tmp_path/'link.json'; link.symlink_to(output)
    with pytest.raises(ValueError): m.inspect_environment(link, importer)


@pytest.mark.parametrize('event', ['socket.connect','socket.connect_ex','socket.getaddrinfo',
                                  'socket.gethostbyname','socket.gethostbyname_ex','subprocess.Popen',
                                  'os.system','os.exec','os.posix_spawn'])
def test_network_dns_and_child_processes_refused(event):
    with pytest.raises(RuntimeError): m.offline_guard(event, ())


def test_source_identity_is_bounded(tmp_path):
    path = tmp_path/'source'; path.write_bytes(b'12345')
    assert m.file_identity(path, 5)['bytes'] == 5
    with pytest.raises(ValueError): m.file_identity(path, 4)


def test_real_local_fixture_subprocess_records_installed_dependencies_without_network(tmp_path):
    output = tmp_path/'actual-local-fixture.json'
    env = dict(os.environ, SLURM_JOB_ID='1234', OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1',
               MKL_NUM_THREADS='1', PYTHONDONTWRITEBYTECODE='1')
    result = subprocess.run([sys.executable,'-B',str(SOURCE),'--output',str(output)],
                            env=env, capture_output=True, text=True, timeout=20)
    assert result.returncode in (0,2), result.stderr
    value = json.loads(output.read_text())
    assert value['actual_HTTP_requests'] == value['installations'] == 0
    assert value['status'] in ('PASS_OFFLINE_SOFTWARE','HOLD')
    assert value['source']['path'] == str(SOURCE)
