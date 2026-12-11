"""Small offline comparisons against the unchanged inventory, never live data."""
import ast
import importlib.util
import inspect
import os
from pathlib import Path
import random
import socket
import textwrap
from types import SimpleNamespace

import pytest

SOURCE=Path(__file__).resolve().parents[2]/'scripts/gefs_inventory_mask_prototype.py'
spec=importlib.util.spec_from_file_location('_inventory_mask_tests',SOURCE)
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(socket,'socket',lambda *a,**k:pytest.fail('Offline prototype only'))


def put(path,raw=b'x'):
    path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(raw);return path


def compare(helper,groups,dynamic=(),**kwargs):
    old=m.reference.Inventory(helper,groups,dynamic,**kwargs)
    new=m.CandidateInventory(helper,groups,dynamic,**kwargs)
    assert old.values==new.values
    assert old.fingerprint==new.fingerprint
    assert old.entries==new.entries and old.immutable_entries==new.immutable_entries
    assert old.roots==new.roots
    for paths in groups.values():assert old.full_for(paths)==new.full_for(paths)
    return old,new


def oracle(names,rows):
    values={name:dict.fromkeys(m.FIELDS,0) for name in names}
    for mask,own,regular,size,allocated in rows:
        for position,name in enumerate(names):
            bit=1<<position
            if mask&bit:
                value=values[name];value['allocated_bytes']+=allocated
                if regular:
                    value['logical_bytes']+=size;value['file_allocated_bytes']+=allocated;value['files']+=1
                if regular or not own&bit:value['entries']+=1
    return values


@pytest.mark.parametrize('groups',range(1,7))
def test_exhaustive_masks_own_subsets_and_node_kinds_equal_independent_integer_oracle(groups):
    names=tuple('g%d'%index for index in range(groups));rows=[]
    for mask in range(1<<groups):
        own=mask
        while True:
            for regular in (False,True):
                for size,allocated in ((0,0),(4097,8192),(1048577,4096)):
                    rows.append((mask,own,regular,size,allocated))
            if own==0:break
            own=(own-1)&mask
    expected=oracle(names,rows)
    for kind in (m.ReferenceAccounting,m.MaskAccounting):
        value=kind(names)
        for row in rows:value.add(*row)
        assert value.finish()==expected
        assert value.finish()==expected  # Finalization never mutates bucket counts.


def test_empty_groups_and_empty_inventory_match(tmp_path):
    helper=m.fixture_helper(tmp_path)
    compare(helper,{})
    compare(helper,dict(missing=[str(tmp_path/'absent')],empty=[]))
    assert m.MaskAccounting(()).finish()=={}


def test_many_unique_masks_preserve_totals_and_expose_memory_tradeoff():
    names=tuple('g%d'%index for index in range(8))
    rows=[(mask,0,True,4097,8192) for mask in range(1,256)]
    value=m.MaskAccounting(names)
    for row in rows:value.add(*row)
    assert value.finish()==oracle(names,rows)
    assert len(value.buckets)==255>len(names)


def test_exhaustive_four_group_root_activation_tiny_tree(tmp_path):
    groups={'g%d'%index:[] for index in range(4)};root=tmp_path/'all_masks';number=0
    for inherited in range(16):
        for own in range(16):
            if own&inherited or not(own|inherited):continue
            for file_root in (False,True):
                outer=root/('case_%03d'%number);inner=outer/'inner';file=put(inner/'payload',bytes(number%17));number+=1
                for index,name in enumerate(groups):
                    if inherited&(1<<index):groups[name].append(str(outer))
                    if own&(1<<index):groups[name].append(str(file if file_root else inner))
    old,new=compare(m.fixture_helper(tmp_path),groups)
    assert number==160 and old.entries<1000 and new.accounting_masks<=15


@pytest.mark.parametrize('seed',range(10))
def test_random_small_overlapping_directory_file_missing_roots_preserve_fingerprint(tmp_path,seed):
    rng=random.Random(seed);root=tmp_path/'tree';root.mkdir();paths=[root]
    for branch in range(4):
        folder=root/str(branch);folder.mkdir();paths.append(folder)
        for index in range(6):paths.append(put(folder/str(index),bytes(rng.randrange(40))))
    paths.append(tmp_path/'missing');groups={}
    for index in range(8):groups[str(index)]=[str(path) for path in rng.sample(paths,rng.randrange(0,8))]
    compare(m.fixture_helper(tmp_path),groups)


def test_sparse_files_empty_directories_and_directory_root_allocation(tmp_path):
    root=tmp_path/'tree';(root/'empty').mkdir(parents=True);put(root/'nested'/'a',b'a'*4097)
    sparse=root/'sparse'
    with sparse.open('wb') as stream:stream.seek(1024**2);stream.write(b'!')
    groups=dict(all=[str(root)],nested=[str(root/'nested')],file=[str(sparse)],empty=[str(root/'empty')])
    old,new=compare(m.fixture_helper(tmp_path),groups)
    assert old.full('all')['logical_bytes']==4097+1048577
    assert new.full('file')['entries']==1 and new.full('empty')['entries']==0


def test_dynamic_growth_stays_fresh_and_fingerprint_bytes_equal(tmp_path):
    root=tmp_path/'tree';root.mkdir();put(root/'closed'/'proof',b'old')
    output=root/'output';control=root/'control';control.mkdir();helper=m.fixture_helper(tmp_path)
    groups=dict(all=[str(root)],output=[str(output)],control=[str(control)])
    first,_=compare(helper,groups,[output,control])
    for index in range(12):put(output/str(index),bytes(index))
    put(control/'progress',b'new progress')
    later,candidate=compare(helper,groups,[output,control])
    assert first.fingerprint==later.fingerprint
    assert candidate.full('all')['logical_bytes']>first.full('all')['logical_bytes']


@pytest.mark.parametrize('change',['same_size_restore_mtime','add','remove','rename','mode','inode'])
def test_every_closed_tree_change_keeps_same_refusal_fingerprint(tmp_path,change):
    root=tmp_path/'tree';path=put(root/'proof',b'old');helper=m.fixture_helper(tmp_path)
    groups=dict(all=[str(root)]);old,new=compare(helper,groups);before=path.stat()
    if change=='same_size_restore_mtime':path.write_bytes(b'NEW');os.utime(path,ns=(before.st_atime_ns,before.st_mtime_ns))
    elif change=='add':put(root/'new')
    elif change=='remove':path.unlink()
    elif change=='rename':path.rename(root/'renamed')
    elif change=='mode':path.chmod(0o400)
    else:
        replacement=put(tmp_path/'replacement',b'old');path.unlink();replacement.rename(path)
    changed,candidate=compare(helper,groups)
    assert old.fingerprint!=changed.fingerprint and new.fingerprint!=candidate.fingerprint


@pytest.mark.parametrize('kind',['symlink','broken_symlink','hardlink','fifo','entry_bound'])
def test_original_and_candidate_refuse_same_invalid_entries(tmp_path,kind):
    root=tmp_path/'tree';path=put(root/'good');kwargs={}
    if kind=='symlink':(root/'bad').symlink_to(path)
    elif kind=='broken_symlink':(root/'bad').symlink_to(root/'absent')
    elif kind=='hardlink':os.link(path,root/'bad')
    elif kind=='fifo':os.mkfifo(root/'bad')
    else:put(root/'second');kwargs['maximum_entries']=2
    errors=[]
    for cls in (m.reference.Inventory,m.CandidateInventory):
        with pytest.raises(ValueError) as caught:cls(m.fixture_helper(tmp_path),{'all':[str(root)]},[root],**kwargs)
        errors.append((type(caught.value),str(caught.value)))
    assert errors[0]==errors[1]


def test_in_scan_mutation_refuses_with_same_original_error(tmp_path,monkeypatch):
    root=tmp_path/'tree';put(root/'first');scandir=os.scandir;errors=[]
    for cls in (m.reference.Inventory,m.CandidateInventory):
        def changing(path):
            if str(path)==str(root):put(root/'late',b'new')
            return scandir(path)
        with monkeypatch.context() as patch:
            patch.setattr(os,'scandir',changing)
            with pytest.raises(ValueError) as caught:cls(m.fixture_helper(tmp_path),{'all':[str(root)]})
        errors.append((type(caught.value),str(caught.value)));(root/'late').unlink()
    assert errors[0]==errors[1]


def test_packet_and_file_only_legacy_interfaces_equal(tmp_path):
    root=tmp_path/'packet';put(root/'control');put(root/'indices'/'index',b'x'*4097);put(root/'monitor'/'receipt',b'new')
    helper=m.fixture_helper(tmp_path);helper.ROOT=root;helper.shutil=SimpleNamespace(disk_usage=lambda p:SimpleNamespace(free=10**12))
    manifest=dict(retention_roots=[str(root)]);consumer=dict(ancillary_roots=[str(root/'monitor')],summary_roots=[])
    profile=dict(additional_retention_roots=[],additional_ancillary_roots=[],additional_summary_roots=[])
    groups=dict(packet_total=[str(root)],packet_indices=[str(root/'indices')],packet_monitor=[str(root/'monitor')])
    groups.update({'legacy_'+key:value for key,value in m.reference._legacy_groups(profile,manifest,consumer).items()})
    old,new=compare(helper,groups)
    assert old.packet_usage()==new.packet_usage()
    assert old.legacy_resources(profile,manifest,consumer)==new.legacy_resources(profile,manifest,consumer)
    helper.ALLOCATIONS['monitor']=0
    for value in (old,new):
        with pytest.raises(ValueError,match='packet cap'):value.packet_usage()
    for value in (old,new):
        with pytest.raises(ValueError,match='Unregistered'):value.full_for([str(tmp_path)])


def test_ast_outside_accounting_block_is_exact_unchanged_traversal_and_fingerprint():
    def normalized(function):
        tree=ast.parse(textwrap.dedent(inspect.getsource(function)));body=tree.body[0].body
        start=next(index for index,node in enumerate(body) if isinstance(node,ast.Assign)
            and any(isinstance(target,ast.Name) and target.id=='mask' for target in node.targets))
        end=next(index for index,node in enumerate(body) if isinstance(node,ast.Assign)
            and any(isinstance(target,ast.Name) and target.id=='dynamic' for target in node.targets))
        tree.body[0].body=body[:start+1]+[ast.Pass()]+body[end:]
        return ast.dump(tree)
    assert normalized(m.reference.Inventory._walk)==normalized(m.CandidateInventory._walk)
    assert m.FIELDS==m.reference._FIELDS


def test_changed_reference_is_refused_before_import(tmp_path,monkeypatch):
    path=put(tmp_path/'wrong_reference.py',b'raise AssertionError("must not import")')
    monkeypatch.setattr(m,'REFERENCE_PATH',path)
    with pytest.raises(ValueError,match='unchanged inventory reference'):m.load_reference()


def test_reference_size_is_refused_before_opening_or_reading(tmp_path,monkeypatch):
    path=put(tmp_path/'oversized_reference.py',bytes(m.REFERENCE_BYTES+1))
    monkeypatch.setattr(m,'REFERENCE_PATH',path)
    original=Path.open
    def guarded_open(self,*args,**kwargs):
        if self==path:pytest.fail('Wrong-size reference must be refused before open')
        return original(self,*args,**kwargs)
    monkeypatch.setattr(Path,'open',guarded_open)
    with pytest.raises(ValueError,match='unchanged inventory reference'):m.load_reference()


def test_small_interleaved_experiment_reports_equal_results_and_removed_private_files():
    report=m.benchmark(records=64,groups=6,loops=1,rounds=3,tree_files=8)
    assert report['network_requests']==report['real_data_files_read']==0
    assert report['private_tree_removed'] is True and report['production_admission'] is False
    for value in [*report['synthetic'].values(),*report['private_trees'].values()]:
        for kind in ('reference','candidate'):
            assert len(value[kind]['samples'])==3 and value[kind]['python_peak_bytes']>0
