import json
from pathlib import Path
import subprocess
import sys

import pytest

SCRIPTS=Path(__file__).resolve().parents[2]/'scripts'
sys.path.insert(0,str(SCRIPTS))
import replay_cfs_upstream_evidence as m


def save(path,value):
    path.write_text(json.dumps(value));return path


def frozen_case(tmp_path,code):
    root=tmp_path/'frozen';root.mkdir()
    for name in m.SOURCES:
        (root/name).write_bytes((SCRIPTS/name).read_bytes() if name==Path(m.__file__).name else b'')
    (root/'inspect_cfs_upstream_soil.py').write_text(code)
    evidence=save(tmp_path/'evidence.json',{})
    request=save(tmp_path/'request.json',{'kind':'cfs_upstream_offline_replay_request','mode':'probe',
        'evidence':m.identity(evidence),'execution_sources':[m.identity(root/name) for name in m.SOURCES]})
    return root,request


def run(root,request,tmp_path):
    return subprocess.run([sys.executable,'-B',str(root/Path(m.__file__).name),
        '--request',str(request),'--output',str(tmp_path/'result.json')],capture_output=True,text=True)


def test_changed_source_refused_before_import(tmp_path):
    marker=tmp_path/'side_effect'
    root,request=frozen_case(tmp_path,'def verify_probe_evidence(report): pass\n')
    (root/'inspect_cfs_upstream_soil.py').write_text('from pathlib import Path\nPath('+repr(str(marker))+').touch()\n')
    result=run(root,request,tmp_path)
    assert result.returncode!=0 and 'identity_changed' in result.stderr and not marker.exists()


@pytest.mark.parametrize('code,reason',[
    ('import socket\nsocket.getaddrinfo("example.com",443)\n','network_or_process_disabled'),
    ('def verify_probe_evidence(report):\n    open("/tmp/private/gdex_token.txt")\n','credentials_disabled'),
])
def test_network_and_credentials_refused_before_import_or_verification(tmp_path,code,reason):
    root,request=frozen_case(tmp_path,code)
    result=run(root,request,tmp_path)
    assert result.returncode!=0 and reason in result.stderr and not (tmp_path/'result.json').exists()


def test_fresh_offline_verification_emits_readable_receipt(tmp_path):
    root,request=frozen_case(tmp_path,'def verify_probe_evidence(report):\n    assert report=={}\n')
    result=run(root,request,tmp_path)
    assert result.returncode==0,result.stderr
    receipt=json.loads((tmp_path/'result.json').read_text())
    assert receipt['results_reproduced'] and receipt['network_requests']==receipt['credential_reads']==0
