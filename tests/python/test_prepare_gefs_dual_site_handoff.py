"""Closed waiting-phase preservation and zero-issuance evidence; no execution."""
from copy import deepcopy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
from types import SimpleNamespace

import pytest

SOURCE = Path(__file__).resolve().parents[2]/'scripts/prepare_gefs_dual_site_handoff.py'
SPEC = importlib.util.spec_from_file_location('dual_site_zero_handoff_tests', SOURCE)
m = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(m)


def write(path, value):
    path.write_bytes(m.canonical(value))
    return m.identity(path)


@pytest.fixture
def predecessor(tmp_path, monkeypatch):
    root = tmp_path/'closed-predecessor'
    store = tmp_path/'empty-native-store'
    sources = root/'sources'
    package = root/'hummingbird.fixture.package'
    fixtures = package/'fixtures'
    packaged_sources = package/'sources'
    external = tmp_path/'external-evidence'
    for path in (root, store, sources, package, fixtures, packaged_sources, external):
        path.mkdir()
    source_refs = []
    for name in sorted(m.SOURCES):
        raw = ('# Reviewed synthetic source fixture: '+name+'\n').encode()
        (sources/name).write_bytes(raw)
        (packaged_sources/name).write_bytes(raw)
        source_refs.append(m.identity(sources/name))
    controller = next(r for r in source_refs if Path(r['path']).name == 'run_gefs_dual_site.py')
    monkeypatch.setattr(m, 'REVIEWED_CONTROLLER_SHA256', controller['sha256'])
    fixture_ref = write(external/'fixture.json', dict(fixture_only=True, actual_HTTP_requests=0))
    (fixtures/'fixture.json').write_bytes(Path(fixture_ref['path']).read_bytes())
    for i in range(32):
        (fixtures/(hashlib.sha256(str(i).encode()).hexdigest()+'.grib2')).write_bytes(b'GRIB-retained-fixture-7777')
    members = []
    for parent, role in ((packaged_sources, 'source'), (fixtures, 'fixture')):
        for path in sorted(parent.iterdir()):
            ref = m.identity(path)
            members.append(dict(path=str(path.relative_to(package)), bytes=ref['bytes'],
                                sha256=ref['sha256'], role=role))
    package_ref = write(package/'package.json', dict(entrypoint='sources/qualify_gefs_dual_site.py',
        members=members, archive_requests_made=False, slurm_jobs_submitted=False))
    q_ref = write(external/'qualification.json', dict(status='PASS_OFFLINE_FIXTURE', actual_HTTP_requests=0,
        source_identity_pre_post_equal=True, network_and_subprocess_audit_block=True, fixture=fixture_ref))
    metadata_ref = write(external/'metadata.authority.json', dict(fixture_only=True))
    binary = external/'python'
    binary.write_bytes(b'Bound synthetic interpreter fixture, never executed.\n')
    binary_ref = m.identity(binary)
    flags = {key:m.FLAGS[key] for key in ('source_adopted', 'input_release_promoted', 'fitting_authorized',
                                        'model_fits_started', 'old_allowances_reset', 'article_changed')}
    a = dict(kind='gefs_dual_site_campaign_v1', root=str(root), store=str(store), sources=source_refs,
        remote_configuration=None, remote_disposition='UNAVAILABLE_AUTHENTICATION_OR_CONFIGURATION',
        qualification=q_ref, metadata_authority=metadata_ref, remote_fixture_package=package_ref,
        data_device=111, home_device=222, **flags)
    a_ref = write(root/'campaign.authority.json', a)
    worker = dict(pid=99999991, start_ticks=1,
        argv=[str(binary), '-B', controller['path'], '--authority', a_ref['path'], '--worker'])
    watcher = dict(pid=99999992, start_ticks=1,
        argv=[str(binary), '-B', controller['path'], '--authority', a_ref['path'], '--watch'])
    write(root/'campaign.launch.json', dict(worker=worker))
    write(root/'campaign.watch.launch.json', dict(watcher=watcher))
    write(root/'campaign.watch.ready.json', dict(watcher=watcher))
    final_ref = write(root/'campaign.final.json', dict(status='HOLD', phase='WAITING_METADATA',
        category='WAIT_DEADLINE_OR_STOP', error_type='ValueError', accepted_fields=0, accepted=[],
        remote_disposition=a['remote_disposition'], **flags))
    write(root/'campaign.watch.final.json', dict(status='HOLD', worker_physically_closed=True,
        signals=[], children=[], remote_cleanup=[], final=final_ref, **flags))
    write(root/'campaign.heartbeat.json', dict(phase='WAITING_METADATA', accepted_fields=0,
        metadata_requests_started_by_campaign=0, **flags))
    write(root/'campaign.preflight.json', dict(status='PASS_ACTUAL_OFFLINE_CAMPAIGN_PREFLIGHT',
        authority=a_ref, sources=source_refs, fixture_package=package_ref, actual_HTTP_requests=0,
        metadata_unchanged=True, network_and_child_audit_block=True, interpreter=binary_ref, **flags))
    (root/'campaign.stdout.log').write_bytes(b'')
    (root/'campaign.stderr.log').write_bytes(b'')
    original_stat = Path.stat
    class DeviceStat:
        def __init__(self, actual, device):
            self.actual, self.st_dev = actual, device
        def __getattr__(self, name):
            return getattr(self.actual, name)
    def stat(path, *args, **kwargs):
        value = original_stat(path, *args, **kwargs)
        if path == root:
            return DeviceStat(value, 111)
        if path == store:
            return DeviceStat(value, 222)
        return value
    monkeypatch.setattr(Path, 'stat', stat)
    return SimpleNamespace(root=root, store=store, external=external, output=tmp_path/'handoff.json')


def mutate(path, update):
    value = m.read(path)
    update(value)
    write(path, value)


def test_seal_preserves_all_files_and_reverification_returns_exact_usage(predecessor):
    p = predecessor
    before = m.inventory(p.root)
    ref = m.seal_handoff(p.root, p.output)
    receipt = m.read(ref['path'])
    assert receipt['status'] == 'PASS_CLOSED_ZERO_ISSUANCE_HANDOFF'
    assert receipt['prior_native_requests'] == receipt['prior_remote_jobs'] == 0
    assert receipt['native_acquisition_authorized'] is False
    assert m.inventory(p.root) == before
    usage = m.verify_handoff(ref)
    assert usage['control'] == before['usage']
    assert usage['store']['logical_bytes'] == usage['store']['files'] == 0
    assert usage['aggregate']['allocated_bytes'] == usage['control']['allocated_bytes']+usage['store']['allocated_bytes']


@pytest.mark.parametrize('name', ['batches', 'native.manifest.json', 'partition.json',
                                  'command-1.launch.json', 'remote.configuration.json'])
def test_post_wait_checkpoint_or_unknown_command_cannot_be_relabelled_zero(predecessor, name):
    p = predecessor
    (p.root/name).write_bytes(b'{}')
    with pytest.raises(ValueError, match='Post-wait or unknown'):
        m.seal_handoff(p.root, p.output)
    assert not p.output.exists()


@pytest.mark.parametrize('change', [
    dict(status='PASS'), dict(phase='PREPARING_EXACT_NATIVE_DOMAIN'),
    dict(category='CAMPAIGN_DEADLINE_OR_STOP'), dict(accepted_fields=1),
    dict(accepted_fields=False), dict(accepted=[dict(field='spent')]),
])
def test_final_wait_label_must_match_actual_preissuance_exit(predecessor, change):
    p = predecessor
    mutate(p.root/'campaign.final.json', lambda value:value.update(change))
    with pytest.raises(ValueError, match='original pre-issuance wait'):
        m.seal_handoff(p.root, p.output)


@pytest.mark.parametrize('change', [dict(children=[dict(pid=1)]), dict(remote_cleanup=[dict(job=1)]),
    dict(signals=['TERM']), dict(worker_physically_closed=False)])
def test_independent_closeout_requires_no_children_jobs_or_forced_stop(predecessor, change):
    p = predecessor
    mutate(p.root/'campaign.watch.final.json', lambda value:value.update(change))
    with pytest.raises(ValueError, match='zero-child physical closure'):
        m.seal_handoff(p.root, p.output)


def test_nonempty_native_store_never_gets_new_first_attempt_authority(predecessor):
    p = predecessor
    (p.store/'requests.jsonl').write_bytes(b'')
    with pytest.raises(ValueError, match='not empty'):
        m.seal_handoff(p.root, p.output)


def test_unknown_controller_cannot_self_attest_waiting(predecessor, monkeypatch):
    monkeypatch.setattr(m, 'REVIEWED_CONTROLLER_SHA256', '0'*64)
    with pytest.raises(ValueError, match='Unreviewed waiting-worker'):
        m.seal_handoff(predecessor.root, predecessor.output)


def test_real_live_process_cannot_be_called_closed():
    values = Path('/proc/self/stat').read_text().rsplit(')', 1)[1].split()
    with pytest.raises(ValueError, match='remains alive'):
        m.closed_process(dict(pid=os.getpid(), start_ticks=int(values[19]), argv=['fixture']))


def test_reused_pid_is_distinguished_by_start_ticks():
    values = Path('/proc/self/stat').read_text().rsplit(')', 1)[1].split()
    assert m.closed_process(dict(pid=os.getpid(), start_ticks=int(values[19])-1, argv=['fixture']))


def test_handoff_cannot_write_into_either_preserved_namespace(predecessor):
    p = predecessor
    for output in (p.root/'handoff.json', p.store/'handoff.json'):
        with pytest.raises(ValueError, match='preserve both predecessor namespaces'):
            m.seal_handoff(p.root, output)
    assert not (p.root/'handoff.json').exists() and not (p.store/'handoff.json').exists()


def test_seal_is_immutable_single_use(predecessor):
    p = predecessor
    first = m.seal_handoff(p.root, p.output)
    with pytest.raises(ValueError, match='New immutable'):
        m.seal_handoff(p.root, p.output)
    assert m.identity(p.output) == first


@pytest.mark.parametrize('change', ['log', 'extra_file', 'fixture_payload', 'store_file'])
def test_reverification_detects_any_later_closed_namespace_change(predecessor, change):
    p = predecessor
    ref = m.seal_handoff(p.root, p.output)
    if change == 'log':
        (p.root/'campaign.stdout.log').write_bytes(b'changed')
    elif change == 'extra_file':
        (p.root/'unexpected').write_bytes(b'new')
    elif change == 'fixture_payload':
        next((p.root/'hummingbird.fixture.package/fixtures').glob('*.grib2')).write_bytes(b'changed')
    else:
        (p.store/'new').write_bytes(b'changed')
    with pytest.raises(ValueError):
        m.verify_handoff(ref)


def test_external_preflight_qualification_is_bound(predecessor):
    p = predecessor
    ref = m.seal_handoff(p.root, p.output)
    (p.external/'qualification.json').write_bytes(b'{"status":"changed"}')
    with pytest.raises(ValueError, match='evidence changed'):
        m.verify_handoff(ref)


def test_retained_package_cannot_hide_unmanifested_native_or_command_files(predecessor):
    p = predecessor
    (p.root/'hummingbird.fixture.package/extra').write_bytes(b'new')
    with pytest.raises(ValueError, match='Unmanifested retained package'):
        m.seal_handoff(p.root, p.output)


def test_symlink_or_hardlink_cannot_enter_closed_inventory(predecessor):
    p = predecessor
    path = p.root/'campaign.stdout.log'
    path.unlink()
    path.symlink_to(p.external/'fixture.json')
    with pytest.raises(ValueError):
        m.seal_handoff(p.root, p.output)


def test_json_duplicate_keys_and_nonfinite_numbers_refused(tmp_path):
    for i, raw in enumerate((b'{"a":1,"a":2}', b'{"a":NaN}', b'{"a":1e999}')):
        path = tmp_path/str(i)
        path.write_bytes(raw)
        with pytest.raises(ValueError):
            m.read(path)


def bytecode_cache(source, *, code=None, raw_payload=None):
    import importlib.util
    import marshal
    import sys
    directory=source.parent/'__pycache__';directory.mkdir(exist_ok=True)
    path=directory/(source.stem+'.'+sys.implementation.cache_tag+'.pyc')
    header=(importlib.util.MAGIC_NUMBER+b'\x00'*4
            +(int(source.stat().st_mtime)&0xffffffff).to_bytes(4,'little')
            +(source.stat().st_size&0xffffffff).to_bytes(4,'little'))
    if raw_payload is None:
        code=compile(source.read_bytes(),str(source),'exec',dont_inherit=True,optimize=0) if code is None else code
        raw_payload=marshal.dumps(code)
    path.write_bytes(header+raw_payload)
    return path


def cache_source(tmp_path, text='def outer(x):\n    def inner():\n        return x + 1\n    return inner\n'):
    source=tmp_path/'gefs_parallel_native.py';source.write_text(text)
    return source,[m.identity(source)]


def test_optional_normal_cache_is_preserved_and_bound_into_handoff(predecessor):
    p=predecessor;source=p.root/'sources'/'gefs_parallel_native.py'
    cache=bytecode_cache(source);before=m.inventory(p.root)
    ref=m.seal_handoff(p.root,p.output);value=m.read(ref['path'])
    retained=value['evidence']['retained_source_bytecode_cache']
    assert retained['code_executed'] is False and len(retained['files'])==1
    assert retained['files'][0]['cache']==m.identity(cache)
    assert retained['files'][0]['structural_compilation_equal'] is True
    assert m.inventory(p.root)==before
    assert m.verify_handoff(ref)['control']==before['usage']


def test_no_cache_flow_records_empty_optional_cache_evidence(predecessor):
    p=predecessor
    ref=m.seal_handoff(p.root,p.output)
    assert m.read(ref['path'])['evidence']['retained_source_bytecode_cache']==dict(
        directory=None,files=[],code_executed=False)


@pytest.mark.parametrize('change',['magic','flags','timestamp','size','trailing','not_code','malformed',
                                  'filename','nested_filename','firstlineno','line_table','constant'])
def test_bytecode_must_equal_exact_unoptimized_source_and_metadata(tmp_path,change):
    import marshal
    import types
    source,refs=cache_source(tmp_path)
    code=compile(source.read_bytes(),str(source),'exec',dont_inherit=True,optimize=0)
    if change=='filename':code=code.replace(co_filename='/different/frozen/source.py')
    elif change=='nested_filename':
        constants=list(code.co_consts);index=next(i for i,x in enumerate(constants) if isinstance(x,types.CodeType))
        constants[index]=constants[index].replace(co_filename='/different/nested.py')
        code=code.replace(co_consts=tuple(constants))
    elif change=='firstlineno':code=code.replace(co_firstlineno=code.co_firstlineno+1)
    elif change=='line_table':
        if hasattr(code,'co_linetable'):code=code.replace(co_linetable=b'\x00\x00')
        else:code=code.replace(co_lnotab=b'\x00\x00')
    elif change=='constant':
        constants=list(code.co_consts);constants.append('uncompiled extra constant');code=code.replace(co_consts=tuple(constants))
    path=bytecode_cache(source,code=code);raw=bytearray(path.read_bytes())
    if change=='magic':raw[0]^=1
    elif change=='flags':raw[4:8]=(1).to_bytes(4,'little')
    elif change=='timestamp':raw[8:12]=(int(source.stat().st_mtime)+1).to_bytes(4,'little')
    elif change=='size':raw[12:16]=(source.stat().st_size+1).to_bytes(4,'little')
    elif change=='trailing':raw.extend(b'unaccounted-trailing-bytes')
    elif change=='not_code':raw=raw[:16]+marshal.dumps(['not executable code'])
    elif change=='malformed':raw=raw[:16]+b'?'
    path.write_bytes(raw)
    with pytest.raises(ValueError):m.validate_source_cache(source.parent,refs)


@pytest.mark.parametrize('name',['unknown.cpython-39.pyc','gefs_parallel_native.cpython-38.pyc',
                                  'gefs_parallel_native.cpython-39.opt-1.pyc','extra.txt'])
def test_only_named_current_interpreter_timestamp_cache_names_allowed(tmp_path,name):
    source,refs=cache_source(tmp_path);path=bytecode_cache(source)
    if path.name==name:name='definitely-unknown.pyc'
    path.rename(path.parent/name)
    with pytest.raises(ValueError,match='Unknown or nonregular'):
        m.validate_source_cache(source.parent,refs)


@pytest.mark.parametrize('change',['cache_symlink','cache_hardlink','directory_symlink','subdirectory'])
def test_cache_links_and_nested_directories_are_refused(tmp_path,change):
    source,refs=cache_source(tmp_path);path=bytecode_cache(source)
    if change=='cache_symlink':
        outside=tmp_path/'outside.pyc';path.rename(outside);path.symlink_to(outside)
    elif change=='cache_hardlink':os.link(path,tmp_path/'outside.pyc')
    elif change=='directory_symlink':
        directory=path.parent;directory.rename(tmp_path/'outside-directory');directory.symlink_to(tmp_path/'outside-directory')
    else:(path.parent/'nested').mkdir()
    with pytest.raises(ValueError):m.validate_source_cache(source.parent,refs)


def test_cache_bound_is_checked_before_marshal_parsing(tmp_path,monkeypatch):
    source,refs=cache_source(tmp_path);path=bytecode_cache(source)
    path.write_bytes(b'x'*(m.MIB+1))
    monkeypatch.setattr(m.marshal,'load',lambda _:pytest.fail('Oversized cache must never be unmarshalled'))
    with pytest.raises(ValueError):m.validate_source_cache(source.parent,refs)


def test_pinned_source_change_cannot_be_hidden_by_matching_cache_header(tmp_path):
    source,refs=cache_source(tmp_path)
    source.write_text('raise RuntimeError("never execute")\n')
    bytecode_cache(source)
    with pytest.raises(ValueError,match='evidence changed'):
        m.validate_source_cache(source.parent,refs)


def test_cache_byte_edit_during_structural_verification_is_refused(tmp_path,monkeypatch):
    source,refs=cache_source(tmp_path);path=bytecode_cache(source)
    original=m.marshal.load
    def edited(stream):
        result=original(stream);path.write_bytes(path.read_bytes()+b'changed')
        return result
    monkeypatch.setattr(m.marshal,'load',edited)
    with pytest.raises(ValueError,match='changed after structural'):
        m.validate_source_cache(source.parent,refs)


def test_cache_modified_after_handoff_is_refused(predecessor):
    p=predecessor;cache=bytecode_cache(p.root/'sources'/'gefs_parallel_native.py')
    ref=m.seal_handoff(p.root,p.output)
    cache.write_bytes(cache.read_bytes()+b'changed')
    with pytest.raises(ValueError):m.verify_handoff(ref)


def test_signed_zero_constant_does_not_pass_structural_numeric_equality(tmp_path):
    source,refs=cache_source(tmp_path,'constant = -0.0\n')
    code=compile(source.read_bytes(),str(source),'exec',dont_inherit=True,optimize=0)
    changed=code.replace(co_consts=tuple(0.0 if type(value) is float else value for value in code.co_consts))
    bytecode_cache(source,code=changed)
    with pytest.raises(ValueError):m.validate_source_cache(source.parent,refs)


def test_cache_validation_never_executes_pinned_source(tmp_path):
    source,refs=cache_source(tmp_path,'raise RuntimeError("this source must never execute")\n')
    bytecode_cache(source)
    result=m.validate_source_cache(source.parent,refs)
    assert len(result['files'])==1 and result['code_executed'] is False
