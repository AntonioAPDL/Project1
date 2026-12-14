"""Independent artifact tampering tests against an explicitly retained report."""
import base64
import hashlib
import json
import os
from pathlib import Path
import sys

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
import audit_history_tls_runtime as audit


@pytest.fixture
def qualification():
    value=os.environ.get('HISTORY_TLS_QUALIFICATION')
    if not value:
        pytest.skip('Set HISTORY_TLS_QUALIFICATION to the retained loopback report')
    path=Path(value)
    return json.loads(path.read_bytes())


def write(tmp_path,j):
    p=tmp_path/'qualification.json'; p.write_text(json.dumps(j)); return p


def test_real_retained_report_replays_nine_attempts_and_all_seven_owned_children(tmp_path,qualification):
    result=audit.verify(write(tmp_path,qualification))
    assert result['status']=='PASS' and result['accounting']['attempts']==9
    assert result['actual_owned_children']==7 and result['temporary_root_removed']
    assert result['accounting']['uncertain_body']>0 and result['accounting']['uncertain_header']>0


def test_mutated_artifact_identity_is_refused_and_temporary_restoration_removed(tmp_path,qualification):
    qualification['scenarios'][0]['artifacts'][0]['sha256']='0'*64
    with pytest.raises(ValueError):audit.verify(write(tmp_path,qualification))
    assert not Path(qualification['temporary_root']).exists()


def test_hash_consistent_private_reflection_is_refused(tmp_path,qualification):
    a=qualification['scenarios'][0]['artifacts'][0]
    raw=base64.b64decode(a['base64'])+b'FICTIONAL_TLS_PASSWORD'
    a.update(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),base64=base64.b64encode(raw).decode())
    with pytest.raises(ValueError):audit.verify(write(tmp_path,qualification))
    assert not Path(qualification['temporary_root']).exists()


def test_scope_or_success_claim_cannot_replace_actual_process_witnesses(tmp_path,qualification):
    qualification['scenarios'][-1]['supervisor']['cleanup_proven']=False
    with pytest.raises(ValueError):audit.verify(write(tmp_path,qualification))
    assert not Path(qualification['temporary_root']).exists()
