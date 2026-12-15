import copy
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import sqlite3
import sys

import pytest

SCRIPTS=Path(__file__).resolve().parents[2]/'scripts'
sys.path.insert(0,str(SCRIPTS))
import nwm_recovery_engine as engine
import audit_nwm_recovery as audit
import nwm_candidate_checkpoint as checkpoint
import complete_nwm_candidate as completion

fixture_spec=importlib.util.spec_from_file_location('native_fixture',Path(__file__).with_name('test_nwm_recovery_engine.py'))
fixture=importlib.util.module_from_spec(fixture_spec);fixture_spec.loader.exec_module(fixture)
KEY='nwm.20220601/medium_range_mem1/nwm.t12z.medium_range.channel_rt_1.f012.conus.nc'
PARENT=dict(generation='1654107466327767',etag='"'+'a'*32+'"',length=20000,last_modified='Wed, 01 Jun 2022 18:17:46 GMT')


def reference(path):
    b=path.read_bytes();return dict(path=str(path),bytes=len(b),sha256=hashlib.sha256(b).hexdigest())


def exception(tmp_path):
    p=tmp_path/'evidence.json';p.write_text('{"observed_native_version":"v2.2"}')
    return dict(kind='nwm_pinned_native_edition_candidate_v1',key=KEY,calendar_version='v2.1',
        native_version='v2.2',parent=PARENT,evidence=reference(p),scientific_acceptance=False)


def native_task(tmp_path):
    raw=fixture.native(NWM_version_number='v2.2',model_initialization_time='2022-06-01_12:00:00',
        model_output_valid_time='2022-06-02_00:00:00')
    reader=io.BytesIO(raw);reader.parent=PARENT
    task=dict(key=KEY,index=1,native_version_exception=exception(tmp_path))
    return reader,task


def test_exact_pinned_candidate_preserves_calendar_and_native_versions(tmp_path):
    reader,task=native_task(tmp_path);point=engine.decode(reader,task)
    assert point['expected_version']=='v2.1'
    assert point['native_attributes']['NWM_version_number']=='v2.2'
    assert point['native_version_exception']['scientific_acceptance'] is False
    row=dict(key=KEY,status='PASS_NATIVE_POINT',point=point,parent=PARENT,reused_evidence={'identity':'fixture'},
        source_adopted=False,accepted_for_model_inputs=False,fitting_authorized=False)
    audit.verify_point(row)
    for field in ('source_adopted','accepted_for_model_inputs','fitting_authorized'):
        changed=copy.deepcopy(row);changed[field]=True
        with pytest.raises(ValueError,match='NOT_ADOPTED'):audit.verify_point(changed)


@pytest.mark.parametrize('field,value',[
    ('calendar_version','v2.2'),('native_version','v2.1'),('scientific_acceptance',True),
    ('key',KEY.replace('mem1','mem2')),('parent',dict(PARENT,generation='999')),
    ('kind','generic_override')])
def test_exception_refuses_expanded_or_changed_scope(tmp_path,field,value):
    reader,task=native_task(tmp_path);task['native_version_exception'][field]=value
    with pytest.raises(ValueError,match='EXCEPTION'):engine.decode(reader,task)


def test_evidence_change_and_unrecorded_version_are_refused(tmp_path):
    reader,task=native_task(tmp_path);Path(task['native_version_exception']['evidence']['path']).write_text('changed')
    with pytest.raises(ValueError,match='EVIDENCE'):engine.decode(reader,task)
    reader,task=native_task(tmp_path);task.pop('native_version_exception')
    with pytest.raises(ValueError,match='VERSION_CONFIGURATION'):engine.decode(reader,task)


def test_native_mismatch_outside_reviewed_issue_is_not_accepted(tmp_path):
    reader,task=native_task(tmp_path)
    task['key']=KEY.replace('20220601','20220602');task['native_version_exception']['key']=task['key']
    with pytest.raises(ValueError,match='EXCEPTION_SCOPE'):engine.decode(reader,task)


def checkpoint_fixture(tmp_path):
    base=tmp_path/'parent';base.mkdir();delta=tmp_path/'correction';delta.mkdir()
    schema='CREATE TABLE tasks(key TEXT PRIMARY KEY, state TEXT); CREATE TABLE batches(id TEXT PRIMARY KEY, state TEXT);'
    for p in (base/'state.sqlite',delta/'state.delta.sqlite'):
        c=sqlite3.connect(p);c.executescript(schema);c.close()
    c=sqlite3.connect(base/'state.sqlite');c.executemany('INSERT INTO tasks VALUES(?,?)',[('kept','COMPLETE'),('held','HOLD')]);c.execute("INSERT INTO batches VALUES('old','CLOSED')")
    c.executescript('CREATE TABLE uses(key TEXT,role TEXT,origin TEXT); CREATE INDEX uses_role ON uses(role);')
    c.executemany('INSERT INTO uses VALUES(?,?,?)',[('kept','forecast','2021-01-23'),('held','forecast','2021-01-23')]);c.commit();c.close()
    c=sqlite3.connect(delta/'state.delta.sqlite');c.execute("INSERT INTO tasks VALUES('held','COMPLETE')");c.execute("INSERT INTO batches VALUES('new','CLOSED')");c.commit();c.close()
    spec=dict(kind='nwm_closed_campaign_correction_v1',parent_checkpoint=reference(base/'state.sqlite'),
        delta_checkpoint=reference(delta/'state.delta.sqlite'),replacement_keys=['held'],source_adopted=False,fitting_authorized=False)
    (delta/'candidate.delta.json').write_text(json.dumps(spec));return base,delta,spec


def test_union_reuses_successes_and_remains_read_only(tmp_path):
    base,delta,spec=checkpoint_fixture(tmp_path)
    c=checkpoint.connect(delta)
    assert dict(c.execute('SELECT key,state FROM tasks'))=={'held':'COMPLETE','kept':'COMPLETE'}
    with pytest.raises(sqlite3.OperationalError):c.execute("UPDATE original.tasks SET state='HOLD'")
    c.close();assert reference(base/'state.sqlite')==spec['parent_checkpoint']


def test_checkpoint_overlay_does_not_materialize_the_parent(tmp_path):
    base,delta,spec=checkpoint_fixture(tmp_path);c=checkpoint.connect(delta)
    plan=' '.join(str(tuple(r)) for r in c.execute('EXPLAIN QUERY PLAN SELECT state FROM tasks WHERE key=?',('held',)))
    assert 'MATERIALIZE' not in plan.upper() and 'key=?' in plan
    joined=list(c.execute("EXPLAIN QUERY PLAN SELECT u.origin,t.state FROM uses u JOIN tasks t USING(key) WHERE u.role='forecast'"))
    assert sum('SEARCH' in str(tuple(r)).upper() and 'key=?' in str(tuple(r)) for r in joined)>=2
    c.close()


def test_union_cannot_replace_original_success(tmp_path):
    base,delta,spec=checkpoint_fixture(tmp_path)
    c=sqlite3.connect(delta/'state.delta.sqlite');c.execute("INSERT INTO tasks VALUES('kept','COMPLETE')");c.commit();c.close()
    spec['replacement_keys'].append('kept');spec['delta_checkpoint']=reference(delta/'state.delta.sqlite')
    (delta/'candidate.delta.json').write_text(json.dumps(spec))
    with pytest.raises(ValueError,match='EXACT_ORIGINAL_HOLD_DOMAIN'):checkpoint.connect(delta)


def test_union_refuses_mutated_parent(tmp_path):
    base,delta,spec=checkpoint_fixture(tmp_path)
    c=sqlite3.connect(base/'state.sqlite');c.execute("UPDATE tasks SET state='HOLD' WHERE key='kept'");c.commit();c.close()
    with pytest.raises(ValueError,match='REFERENCE_CHANGED'):checkpoint.connect(delta)


def test_retry_classification_does_not_retry_scientific_errors():
    assert completion.transient({'error':'RuntimeError: handshake operation timed out'})
    assert completion.transient({'error':'RuntimeError: TRANSIENT_HTTP_503'})
    assert not completion.transient({'error':'ValueError: NATIVE_VERSION_CONFIGURATION_MISMATCH'})
    assert not completion.transient({'error':'ValueError: RETRY_PARENT_CHANGED'})


def test_closed_replay_refuses_a_live_process(tmp_path):
    import os
    (tmp_path/'inflight.json').write_text(json.dumps(dict(pid=os.getpid(),batch_id='fix001')))
    with pytest.raises(ValueError,match='PROCESS_STILL_EXISTS'):completion.adopt_closed_replay(tmp_path)
