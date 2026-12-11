"""Equivalent streamed stamp checks with bounded cache and no provider access."""
import hashlib
import importlib.util
import json
from pathlib import Path
import socket
from types import SimpleNamespace

import pytest

SOURCE=Path(__file__).resolve().parents[2]/'scripts/validate_required_gefs_scope.py'
spec=importlib.util.spec_from_file_location('_streamed_scope_tests',SOURCE)
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(socket,'socket',lambda *a,**k:pytest.fail('No network allowed'))


@pytest.fixture
def certificate(tmp_path,monkeypatch):
    spec=importlib.util.spec_from_file_location('_frozen_scope_wrapper_fixture',m.PRODUCER_REF['path'])
    old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)
    monkeypatch.setattr(m,'_PRODUCER',old);monkeypatch.setattr(m,'_CACHE',{});monkeypatch.setattr(m,'_RETIREMENTS',{})
    native=tmp_path/'native';native.write_bytes(b'qualified payload');native_ref=old.identity(native)
    dependency=tmp_path/'dep';dependency.write_bytes(b'fixed dependency');dep_ref=old.identity(dependency)
    old._READBACK_PATHS={str(native)}
    value=dict(kind='gefs_required_mean_control_scope_certificate_v1',status=old.STATUS,source=m.PRODUCER_REF,
        root_plan=None,retirement=None,legacy=dict(stopped_processes=[],closed_evidence_refs=[dep_ref]),**old.FLAGS)
    path=tmp_path/'certificate.json';path.write_text(json.dumps(value));ref=old.identity(path)
    calls=[]
    def prepare(*args):
        old.checked(native_ref);old.checked(dep_ref);calls.append(args);return value
    monkeypatch.setattr(old,'prepare',prepare)
    monkeypatch.setattr(m,'replay_producer',lambda:old)
    monkeypatch.setattr(old,'validate_certificate',lambda *a,**k:pytest.fail('Old tuple-cache validator was called'))
    return SimpleNamespace(original=old,value=value,ref=ref,path=path,native=native,dependency=dependency,calls=calls)


def test_deep_then_cached_then_forced_checks_reproduce_old_certificate(certificate):
    f=certificate
    assert m.validate_certificate(f.ref)==f.value and len(f.calls)==1
    assert m.validate_certificate(f.ref)==f.value and len(f.calls)==1
    assert m.validate_certificate(f.ref,force_deep=True)==f.value and len(f.calls)==2
    assert len(m._CACHE)==1
    assert all(isinstance(value['digest'],str) and len(value['digest'])==64
        and isinstance(value['paths'],bytes) for value in m._CACHE.values())
    assert f.original._CACHE=={}


@pytest.mark.parametrize('file',['native','dependency'])
def test_changed_native_or_static_dependency_refuses_cached_certificate(certificate,file):
    f=certificate;m.validate_certificate(f.ref)
    getattr(f,file).write_bytes(b'changed')
    with pytest.raises(ValueError,match='Bound evidence'):m.validate_certificate(f.ref)


def test_missing_native_file_stops_cached_check(certificate):
    f=certificate;m.validate_certificate(f.ref);f.native.unlink()
    with pytest.raises(FileNotFoundError):m.validate_certificate(f.ref)


def test_original_stopped_process_is_rechecked_on_every_cached_call(certificate,monkeypatch):
    f=certificate;f.value['legacy']['stopped_processes']=[dict(pid=7,start_ticks=123)]
    f.path.write_text(json.dumps(f.value));f.ref=f.original.identity(f.path);calls=[]
    def stopped(pid,ticks):
        calls.append((pid,ticks))
        if len(calls)==3:raise ValueError('Fixture process became live')
    monkeypatch.setattr(f.original,'stopped',stopped)
    m.validate_certificate(f.ref);m.validate_certificate(f.ref)
    with pytest.raises(ValueError,match='became live'):m.validate_certificate(f.ref)
    assert calls==[(7,123)]*3 and len(f.calls)==1


def test_retirement_is_revalidated_even_when_stamp_digest_matches(certificate,monkeypatch,tmp_path):
    f=certificate;source=tmp_path/'retirer.py';source.write_text('# fixture\n');receipt=tmp_path/'retirement.json';receipt.write_text('{}')
    f.value['retirement_source']=f.original.identity(source);f.value['retirement']=f.original.identity(receipt)
    f.path.write_text(json.dumps(f.value));f.ref=f.original.identity(f.path);checks=[]
    def validate(ref):
        checks.append(ref)
        if len(checks)==3:raise ValueError('Fixture predecessor spent unexpectedly')
    monkeypatch.setattr(f.original,'load',lambda *args:SimpleNamespace(validate_receipt=validate))
    m.validate_certificate(f.ref);m.validate_certificate(f.ref)
    with pytest.raises(ValueError,match='spent unexpectedly'):m.validate_certificate(f.ref)
    assert len(checks)==3 and len(f.calls)==1


@pytest.mark.parametrize('field,value',[('status','INVENTORY_COMPLETE'),('source_adopted',True),
    ('model_fits_started',False),('global_legacy_inventory_complete',True)])
def test_old_partial_certificate_cannot_gain_authority(certificate,field,value):
    f=certificate;f.value[field]=value;f.path.write_text(json.dumps(f.value));ref=f.original.identity(f.path)
    with pytest.raises(ValueError):m.validate_certificate(ref)


def test_frozen_producer_hash_is_required_before_using_its_cached_module(certificate,monkeypatch):
    monkeypatch.setattr(m,'PRODUCER_REF',dict(m.PRODUCER_REF,sha256='0'*64))
    with pytest.raises(ValueError,match='producer changed'):m.validate_certificate(certificate.ref)


@pytest.mark.parametrize('field',['st_dev','st_ino','st_size','st_mtime_ns'])
def test_streamed_digest_distinguishes_every_original_stamp_component(field):
    values=dict(st_dev=1,st_ino=2,st_size=3,st_mtime_ns=4)
    old=m.stat_fingerprint({'/a','/b'},lambda p:SimpleNamespace(**values))
    values[field]+=1
    assert m.stat_fingerprint({'/a','/b'},lambda p:SimpleNamespace(**values))!=old


def test_streamed_digest_is_order_independent_and_path_sensitive():
    stat=lambda path:SimpleNamespace(st_dev=1,st_ino=2,st_size=3,st_mtime_ns=4)
    assert m.stat_fingerprint(['/b','/a'],stat)==m.stat_fingerprint(['/a','/b'],stat)
    assert m.stat_fingerprint(['/a'],stat)!=m.stat_fingerprint(['/b'],stat)


def test_large_dependency_scope_retains_only_digest_not_snapshot():
    calls=[]
    def stat(path):
        calls.append(None);return SimpleNamespace(st_dev=1,st_ino=2,st_size=3,st_mtime_ns=4)
    paths={f'/qualified/native/{i:064x}.grib' for i in range(80944)}
    digest=m.stat_fingerprint(paths,stat)
    assert len(calls)==80944 and isinstance(digest,str) and len(digest)==64



def test_compressed_path_stream_round_trip_preserves_canonical_paths_and_surrogates():
    paths={'/a','/long/'+('x'*1000),'/native/\udcff'}
    blob=m.compress_paths(paths)
    assert list(m.decompressed_paths(blob))==sorted(paths)


def test_compressed_path_stream_never_retains_the_original_set(certificate):
    f=certificate;m.validate_certificate(f.ref)
    cache=next(iter(m._CACHE.values()))
    assert set(cache)=={'paths','digest'} and isinstance(cache['paths'],bytes)
    assert set(m.decompressed_paths(cache['paths']))>=f.original._READBACK_PATHS


def test_corrupt_or_extended_compressed_path_stream_refuses():
    blob=m.compress_paths({'/a','/b'})
    with pytest.raises((ValueError,m.zlib.error)):list(m.decompressed_paths(blob[:-2]))
    with pytest.raises(ValueError):list(m.decompressed_paths(blob+b'extra'))


def test_disposable_deep_producer_is_removed_from_module_registry(certificate,monkeypatch):
    import sys
    f=certificate
    replay=SimpleNamespace(__name__='_streamed_required_scope_disposable')
    sys.modules[replay.__name__]=replay
    m.discard_replay(replay)
    assert replay.__name__ not in sys.modules



def test_large_compressed_scope_is_streamed_across_decompression_boundaries():
    paths={f'/qualified/native/{i:064x}.grib' for i in range(80944)}
    blob=m.compress_paths(paths)
    assert sum(1 for _ in m.decompressed_paths(blob))==80944
    assert m.stat_fingerprint(paths,lambda p:SimpleNamespace(st_dev=1,st_ino=2,st_size=3,st_mtime_ns=4))==m.stat_fingerprint(
        m.decompressed_paths(blob),lambda p:SimpleNamespace(st_dev=1,st_ino=2,st_size=3,st_mtime_ns=4),presorted=True)
