"""Independent accounting parity and refusal checks; private files, no HTTP."""
import ast
from datetime import datetime, timedelta, timezone
import fcntl
import hashlib
import importlib.util
import os
from pathlib import Path
import socket
from types import SimpleNamespace

import pytest

ROOT=Path(__file__).resolve().parents[2]


def load(path,name):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


m=load(ROOT/'scripts/gefs_bounded_resources.py','_bounded_resources_tests')
frozen=load(ROOT/'scripts/gefs_service_retry_resources.py','_bounded_resource_reference')
original=load(ROOT/'scripts/audit_overnight_source_resources.py','_bounded_file_only_reference')


def identity(path):
    path=Path(path);raw=path.read_bytes()
    return dict(path=str(path.resolve()),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    monkeypatch.setattr(socket,'socket',lambda *a,**k:pytest.fail('Offline resource checks only'))


@pytest.fixture
def helper(tmp_path,monkeypatch):
    for name,value in dict(BASE=tmp_path,ROOT=tmp_path/'packet',
        LOCK_PATH=tmp_path/'packet.lock').items():monkeypatch.setattr(frozen,name,value)
    frozen.ROOT.mkdir();(frozen.ROOT/'monitor').mkdir();(frozen.ROOT/'indices').mkdir()
    monkeypatch.setattr(frozen.shutil,'disk_usage',lambda p:SimpleNamespace(free=10**12))
    return frozen


def content(path,data=b'x'):
    path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(data);return path


def test_union_measurements_equal_frozen_for_overlapping_missing_file_and_directory_roots(helper,tmp_path):
    root=tmp_path/'tree';content(root/'nested'/'a',b'a'*4097);content(root/'b',b'bbb')
    (root/'empty').mkdir();sparse=root/'sparse'
    with sparse.open('wb') as stream:stream.seek(1024**2);stream.write(b'!')
    roots=dict(all=[str(root),str(root/'nested'),str(root/'b')],nested=[str(root/'nested')],
        file=[str(root/'b')],empty=[str(root/'empty')],missing=[str(tmp_path/'absent')],
        compound=[str(root/'b'),str(tmp_path/'absent'),str(root/'nested')])
    inventory=m.Inventory(helper,roots)
    for name,paths in roots.items():assert inventory.full(name)==helper.combined_usage(paths)
    assert inventory.full('all')['logical_bytes']==4097+3+1024**2+1
    directory_bytes=sum(path.stat().st_blocks*512 for path in (root,root/'nested',root/'empty'))
    assert inventory.full('all')['allocated_bytes']-inventory.full('all')['file_allocated_bytes']==directory_bytes
    assert inventory.full_for(reversed(roots['compound']))==inventory.full('compound')
    with pytest.raises(ValueError,match='Unregistered'):inventory.full_for([str(tmp_path)])


def test_packet_inventory_equals_all_original_packet_fields(helper):
    content(helper.ROOT/'config.json',b'x'*17);content(helper.ROOT/'indices'/'a',b'a'*4097)
    content(helper.ROOT/'monitor'/'run'/'report',b'z'*31)
    index=m.Inventory(helper,dict(packet_total=[str(helper.ROOT)],
        packet_indices=[str(helper.ROOT/'indices')],packet_monitor=[str(helper.ROOT/'monitor')]))
    assert index.packet_usage()==helper.usage()


def test_file_only_legacy_groups_and_exclusions_equal_original_observer(helper,tmp_path):
    candidate=tmp_path/'candidate';ancillary=tmp_path/'ancillary';stages=tmp_path/'stages'
    summary=tmp_path/'summary';converter=tmp_path/'converter'
    for path in (candidate/'a',ancillary/'b',stages/'included'/'c',stages/'excluded'/'secret',
        summary/'s',converter/'origin=one'/'converter.log'):content(path,b'xxx')
    manifest=dict(retention_roots=[str(candidate)])
    consumer=dict(ancillary_roots=[str(ancillary)],summary_roots=[str(summary)],
        ancillary_stages=[dict(path=str(stages),excluded_children=['excluded'])],
        converter_log_runtimes=[str(converter)])
    profile=dict(additional_retention_roots=[],additional_ancillary_roots=[],additional_summary_roots=[])
    groups=m._legacy_groups(profile,manifest,consumer)
    index=m.Inventory(helper,{'legacy_'+key:value for key,value in groups.items()})
    actual=index.legacy_resources(profile,manifest,consumer)
    assert {key:actual[key] for key in groups}=={key:original.measure_usage(value) for key,value in groups.items()}
    assert actual['ancillary']['files']==3
    profile['additional_ancillary_roots']=[str(stages/'excluded')]
    with pytest.raises(ValueError,match='membership changed'):index.legacy_resources(profile,manifest,consumer)


def test_only_explicit_dynamic_subtrees_may_change_and_physical_totals_remain_fresh(helper,tmp_path):
    root=tmp_path/'accounted';root.mkdir();closed=content(root/'closed'/'receipt',b'old')
    output=root/'new_output';control=root/'control';control.mkdir()
    groups={'all':[str(root)],'output':[str(output)]}
    first=m.Inventory(helper,groups,[output,control])
    for n in range(20):content(output/str(n),b'new'*n)
    content(control/'progress.json',b'progress')
    second=m.Inventory(helper,groups,[output,control])
    assert first.fingerprint==second.fingerprint
    assert second.full('all')==helper.combined_usage([root])
    assert second.full('all')['allocated_bytes']>first.full('all')['allocated_bytes']
    assert second.full('all')['logical_bytes']>first.full('all')['logical_bytes']
    closed.write_bytes(b'BAD')
    assert m.Inventory(helper,groups,[output,control]).fingerprint!=first.fingerprint


@pytest.mark.parametrize('change',['same_size_restore_mtime','new_sibling','delete','rename','chmod','replace_inode'])
def test_closed_tree_membership_identity_and_ctime_changes_cannot_be_cached(helper,tmp_path,change):
    root=tmp_path/'closed';path=content(root/'record',b'old');before=path.stat()
    first=m.Inventory(helper,{'closed':[str(root)]})
    if change=='same_size_restore_mtime':
        path.write_bytes(b'NEW');os.utime(path,ns=(before.st_atime_ns,before.st_mtime_ns))
    elif change=='new_sibling':content(root/'unexpected',b'x')
    elif change=='delete':path.unlink()
    elif change=='rename':path.rename(root/'renamed')
    elif change=='chmod':path.chmod(0o400)
    else:
        replacement=content(tmp_path/'replacement',b'old');path.unlink();replacement.rename(path)
    assert m.Inventory(helper,{'closed':[str(root)]}).fingerprint!=first.fingerprint


@pytest.mark.parametrize('kind',['symlink','broken_symlink','hardlink','fifo'])
def test_alias_or_special_entry_is_refused_including_dynamic_root(helper,tmp_path,kind):
    root=tmp_path/'tree';path=content(root/'good',b'x')
    if kind=='symlink':(root/'bad').symlink_to(path)
    elif kind=='broken_symlink':(root/'bad').symlink_to(root/'absent')
    elif kind=='hardlink':os.link(path,root/'bad')
    else:os.mkfifo(root/'bad')
    with pytest.raises(ValueError):m.Inventory(helper,{'all':[str(root)]},[root])


def test_entry_bound_is_explicit_and_counted_across_union(helper,tmp_path):
    root=tmp_path/'tree';content(root/'a');content(root/'b')
    with pytest.raises(ValueError,match='entry bound'):m.Inventory(helper,{'all':[str(root)]},maximum_entries=2)


def test_directory_changed_during_single_scan_refuses(helper,tmp_path,monkeypatch):
    root=tmp_path/'tree';content(root/'a')
    original_scandir=m.os.scandir
    def changing(path,*args,**kwargs):
        if str(path)==str(root):content(root/'late')
        return original_scandir(path,*args,**kwargs)
    monkeypatch.setattr(m.os,'scandir',changing)
    with pytest.raises(ValueError,match='changed during'):m.Inventory(helper,{'all':[str(root)]})


@pytest.fixture
def owners(helper,tmp_path,monkeypatch):
    family=tmp_path/'family';runtime=tmp_path/'runtime';campaign=tmp_path/'campaign'
    for path in (family/'claims',runtime,campaign):path.mkdir(parents=True)
    source=content(tmp_path/'current_source.py',b'current fixture source')
    monkeypatch.setattr(m,'CAMPAIGN',campaign);monkeypatch.setattr(m,'METADATA_SOURCE',source)
    manifest=dict(runtime=str(runtime),family_claim=dict(path=str(family/'claims/manifest.json')),
        retention_roots=[str(runtime)])
    streams=[]
    try:
        for path in (family/'.owner.lock',runtime/'.worker.lock',campaign/'.campaign.lock'):
            path.touch();stream=path.open('r');fcntl.flock(stream,fcntl.LOCK_EX|fcntl.LOCK_NB);streams.append(stream)
        packet=content(helper.LOCK_PATH,b'');pstream=packet.open('r');streams.append(pstream)
        fcntl.flock(pstream,fcntl.LOCK_EX|fcntl.LOCK_NB);row=os.fstat(pstream.fileno())
        monkeypatch.setattr(helper,'_TRANSACTION',dict(pid=os.getpid(),fd=pstream.fileno(),lock_identity=(row.st_dev,row.st_ino)))
        monkeypatch.setattr(helper,'AUTHORITY',tmp_path/'authority.json')
        content(helper.AUTHORITY,b'{}');monkeypatch.setattr(helper,'validate_authority',lambda *a:None)
        owned=dict(pid=os.getpid(),start_ticks=m.process_ticks(),source=identity(source),
            fds={str(Path(stream.name)):stream.fileno() for stream in streams[:3]})
        yield SimpleNamespace(manifest=manifest,owned=owned,streams=streams,source=source)
    finally:
        for stream in streams:stream.close()


@pytest.fixture
def session_fixture(helper,owners,tmp_path,monkeypatch):
    meta=tmp_path/'metadata';meta.mkdir();output=meta/'run=fixture';control=helper.ROOT/'monitor'/'new_control';control.mkdir()
    candidate=tmp_path/'candidate';candidate.mkdir();content(candidate/'closed',b'closed proof')
    ancillary=tmp_path/'ancillary';ancillary.mkdir();summary=tmp_path/'summary';summary.mkdir()
    engine=content(tmp_path/'new_resources.py',b'fixture implementation')
    monkeypatch.setattr(m,'__file__',str(engine));monkeypatch.setattr(m,'META',meta)
    profile=dict(output_root=str(output),runtime=owners.manifest['runtime'])
    consumer={};events=[]
    groups=dict(legacy_candidate=[str(candidate)],legacy_ancillary=[str(ancillary)],legacy_summaries=[str(summary)],
        aggregate_candidate=[str(candidate),str(meta),str(helper.ROOT)],outer_candidate=[str(candidate),str(meta),str(helper.ROOT)],
        outer_ancillary=[str(ancillary)],outer_summaries=[str(summary)],metadata=[str(meta)],output=[str(output)],
        packet_total=[str(helper.ROOT)],packet_indices=[str(helper.ROOT/'indices')],packet_monitor=[str(helper.ROOT/'monitor')],
        proof_witnesses=[str(owners.source),str(engine)])
    legacy=dict(candidate=[str(candidate)],ancillary=[str(ancillary)],summaries=[str(summary)])
    monkeypatch.setattr(m,'_legacy_groups',lambda *a:legacy)
    outer={name:groups[name] for name in ('outer_candidate','outer_ancillary','outer_summaries','metadata','output')}
    monkeypatch.setattr(m,'_outer_groups',lambda *a:outer)
    def inventory(self):
        self._legacy_profile={};self._groups=groups
        return m.Inventory(helper,groups,[control,output])
    monkeypatch.setattr(m.Resources,'_inventory',inventory)
    def prior(h,manifest,owned,inventory=None,capture=None):
        events.append('original_closure')
        values={name:(h.combined_usage(paths) if inventory is None else inventory.full_for(paths)) for name,paths in legacy.items()}
        if capture is not None:capture['snapshot']={'resources':{name:dict(logical_bytes=v['logical_bytes'],
            allocated_bytes=v['file_allocated_bytes'],files=v['files']) for name,v in values.items()}}
        return dict(status='HISTORICAL_NON_FREE_CONDITIONS_VERIFIED',aggregate_ancillary_limit=200*h.MIB,
            unchanged_candidate_limit=h.CANDIDATE_LIMIT,projected_candidate_upper_bound=200*h.MIB,
            candidate=h.combined_usage(groups['aggregate_candidate']) if inventory is None else inventory.full('aggregate_candidate'),
            remaining_ancillary_bytes=100*h.MIB,campaign_occupancy_measured=False,campaign_credit_bytes=0,
            full_campaign_reservation_preserved=True,unchanged_campaign_limit=h.CAMPAIGN_LIMIT,
            free_bytes=h.shutil.disk_usage(h.BASE).free,immutable_bindings=[identity(owners.source),identity(engine)])
    monkeypatch.setattr(m,'_inherited_measured',prior)
    def construct():return m.Resources(helper,owners.manifest,consumer,profile,owners.owned,
        dynamic_roots=[control,output],review_utc=datetime.now(timezone.utc)+timedelta(minutes=10))
    return SimpleNamespace(helper=helper,owners=owners,construct=construct,profile=profile,consumer=consumer,
        prior=prior,output=output,control=control,candidate=candidate,meta=meta,events=events)


def test_full_session_baseline_and_guard_match_original_decisions_after_allowed_growth(session_fixture):
    f=session_fixture;s=f.construct();assert f.events==['original_closure']
    content(f.output/'ledger.jsonl',b'new metadata');content(f.control/'progress.json',b'new control')
    actual=s.guard(incoming=543)
    prior=f.prior(f.helper,f.owners.manifest,f.owners.owned)
    baseline=f.helper.decide(prior,f.helper.usage(),0,'monitor')
    expected,_=m._outer_decide(f.helper,f.profile,f.owners.manifest,f.consumer,baseline,543)
    assert {key:value for key,value in actual.items() if key!='resource_engine'}==expected
    assert actual['resource_engine']['original_closure_functions_reexecuted'] is True
    assert len(s.qualification_summary()['guard_seconds'])==1
    assert s.qualification_summary()['baseline_original_file_and_directory_measurements_equal'] is True


def test_full_session_refuses_unknown_writer_before_closure_replay(session_fixture):
    f=session_fixture;s=f.construct();content(f.candidate/'unexpected',b'writer')
    with pytest.raises(ValueError,match='Closed resource tree'):s.guard()
    assert f.events==['original_closure']


def test_full_session_fresh_free_reserve_refusal_is_not_cached(session_fixture,monkeypatch):
    f=session_fixture;s=f.construct();monkeypatch.setattr(f.helper.shutil,'disk_usage',lambda p:SimpleNamespace(free=1))
    with pytest.raises(ValueError,match='free-space reserve'):s.guard()


def test_full_session_fresh_cumulative_metadata_cap_counts_old_and_new_outputs(session_fixture):
    f=session_fixture;s=f.construct();content(f.output/'too_large',b'x'*(24*f.helper.MIB+1))
    with pytest.raises(ValueError,match='Metadata output24MiB'):s.guard()


def test_owned_control_publication_reserves_incoming_against_monitor_packet(session_fixture):
    f=session_fixture
    content(f.control/'existing',b'x'*(4*f.helper.MIB-8192))
    s=f.construct()
    s.guard()
    with pytest.raises(ValueError,match='Incoming packet cap exceeded'):
        s.guard(packet_incoming=16384)


def test_staged_timings_cover_reference_and_complete_engine_guard(session_fixture):
    s=session_fixture.construct();report=s.guard();summary=s.qualification_summary()
    assert abs(sum(summary['reference_segment_seconds'].values())-summary['reference_seconds'])<1e-6
    assert abs(sum(report['resource_engine']['segment_seconds'].values())-report['resource_engine']['elapsed_seconds'])<1e-6
    assert summary['guard_segment_seconds']==[report['resource_engine']['segment_seconds']]


@pytest.mark.parametrize('failure',['owner_released','source_changed','packet_missing','review','authority'])
def test_full_session_live_owner_source_packet_clock_and_original_authority_checked_each_guard(session_fixture,monkeypatch,failure):
    f=session_fixture;s=f.construct()
    if failure=='owner_released':fcntl.flock(f.owners.streams[0],fcntl.LOCK_UN)
    elif failure=='source_changed':f.owners.source.write_bytes(b'changed')
    elif failure=='packet_missing':monkeypatch.setattr(f.helper,'_TRANSACTION',None)
    elif failure=='review':s.review=datetime.now(timezone.utc)-timedelta(seconds=1)
    else:
        def refuse(*a):raise ValueError('Original authority expired')
        monkeypatch.setattr(f.helper,'validate_authority',refuse)
    with pytest.raises(ValueError):s.guard()
    assert f.events==['original_closure']


def test_new_source_does_not_change_original_reference_functions_or_caps():
    old=ast.parse((ROOT/'scripts/gefs_role_owned_resources.py').read_text());new=ast.parse((ROOT/'scripts/gefs_bounded_resources.py').read_text())
    olddefs={node.name:node for node in old.body if isinstance(node,(ast.FunctionDef,ast.ClassDef))}
    newdefs={node.name:node for node in new.body if isinstance(node,(ast.FunctionDef,ast.ClassDef))}
    for name,node in olddefs.items():assert ast.dump(node)==ast.dump(newdefs[name]),name
    assert 'continue_gefs_bounded_metadata.py' in m.METADATA_SOURCE.name
    assert frozen.ALLOCATIONS==dict(control=4*1024**2,indices=24*1024**2,monitor=4*1024**2)
    assert frozen.EXPIRES=='2026-12-12T02:00:00+00:00'
