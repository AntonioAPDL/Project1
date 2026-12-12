"""Private tiny fixtures only: never traverse the campaign/runtime filesystem."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock,patch

ROOT=Path(__file__).resolve().parents[2]
PATH=ROOT/'scripts/benchmark_gefs_closed_inventory.py'
sys.dont_write_bytecode=True
spec=importlib.util.spec_from_file_location('closed_inventory_test',PATH)
b=importlib.util.module_from_spec(spec);spec.loader.exec_module(b)
spec=importlib.util.spec_from_file_location('closed_inventory_prototype_test',ROOT/'scripts/gefs_inventory_mask_prototype.py')
p=importlib.util.module_from_spec(spec);spec.loader.exec_module(p)


class GateTests(unittest.TestCase):
    def test_each_live_original_owner_refuses(self):
        for pid,ticks,argv in b.OWNERS:
            with self.subTest(pid=pid),self.assertRaisesRegex(ValueError,'still active'):
                b.closed_gate(owners=((pid,ticks,argv),),required=(),reader=lambda _:dict(start_ticks=ticks,state='S',argv=argv))

    def test_all_five_owner_identities_are_explicit(self):
        self.assertEqual(len(b.OWNERS),5)
        self.assertEqual({row[0] for row in b.OWNERS},{2026029,2026337,2025615,2037242,2053674})

    def test_changed_live_argv_refuses(self):
        with self.assertRaisesRegex(ValueError,'command changed'):
            b.closed_gate(owners=((1,2,['original']),),required=(),reader=lambda _:dict(start_ticks=2,state='S',argv=['different']))

    def test_absent_reused_and_zombie_are_closed(self):
        for state in (None,dict(start_ticks=3,state='S',argv=['other']),dict(start_ticks=2,state='Z',argv=None)):
            self.assertTrue(b.closed_gate(owners=((1,2,['original']),),required=(),reader=lambda _:state)[0]['closed'])

    def test_missing_publication_refuses(self):
        with tempfile.TemporaryDirectory() as root,self.assertRaises(FileNotFoundError):
            b.closed_gate(owners=(),required=(Path(root)/'not-published',))

    def test_open_gate_precedes_context_or_any_scan(self):
        with patch.object(b,'closed_gate',side_effect=ValueError('active')),patch.object(b,'load_pinned') as loader:
            with self.assertRaisesRegex(ValueError,'active'): b.run()
            loader.assert_not_called()


class BoundTests(unittest.TestCase):
    def test_streaming_identity_and_mutation(self):
        with tempfile.TemporaryDirectory() as root:
            path=Path(root)/'evidence';raw=b'x'*(2*b.MIB+19);path.write_bytes(raw)
            ref=b.identity(path)
            self.assertEqual(ref['sha256'],hashlib.sha256(raw).hexdigest());self.assertEqual(ref['bytes'],len(raw))
            path.write_bytes(raw[:-1]+b'y')
            with self.assertRaisesRegex(ValueError,'changed'): b.checked(ref)

    def test_symlink_hardlink_and_bounds_refuse(self):
        with tempfile.TemporaryDirectory() as root:
            path=Path(root)/'a';path.write_bytes(b'abc');link=Path(root)/'link';link.symlink_to(path)
            with self.assertRaises(ValueError): b.identity(link)
            with self.assertRaises(ValueError): b.identity(path,2)
            alias=Path(root)/'alias';os.link(path,alias)
            with self.assertRaises(ValueError): b.identity(path)

    def test_changed_source_pin_refuses_before_exec(self):
        with tempfile.TemporaryDirectory() as root:
            path=Path(root)/'module.py';path.write_text('raise RuntimeError("must not execute")\n')
            ref=b.identity(path);ref['sha256']='0'*64
            with self.assertRaisesRegex(ValueError,'changed'): b.load_pinned(ref,'bad_hash')
            ref=b.identity(path);ref['bytes']+=1
            with self.assertRaisesRegex(ValueError,'size changed'): b.load_pinned(ref,'bad_size')

    def test_exact_three_production_source_pins(self):
        self.assertEqual(b.identity(b.HANDOFF_REF['path']),b.HANDOFF_REF)
        self.assertEqual(b.identity(b.BOUNDED_REF['path']),b.BOUNDED_REF)
        self.assertEqual(b.identity(b.PROTOTYPE_REF['path']),b.PROTOTYPE_REF)

    def test_historical_prefix_uses_full_closed_descendant(self):
        prefix=dict(path='/closed/ledger',bytes=12,sha256='historical-prefix')
        full=dict(path='/closed/ledger',bytes=25,sha256='full-current-closed')
        manifest=dict(closed_evidence=[full],ancestry={'ledger_refs':[{'identity':prefix,'prefix':True}]})
        self.assertEqual(b.full_ancestry_refs(manifest),[full])
        manifest['ancestry']['ledger_refs'][0]['prefix']=False
        with self.assertRaisesRegex(ValueError,'Whole-file ancestry'):b.full_ancestry_refs(manifest)
        manifest['ancestry']['ledger_refs'][0]['prefix']=True
        manifest['closed_evidence']=[]
        with self.assertRaisesRegex(ValueError,'full closed evidence'):b.full_ancestry_refs(manifest)

    def test_whole_file_ancestry_can_be_its_own_full_binding(self):
        ref=dict(path='/old/closed-ledger',bytes=123,sha256='whole')
        self.assertEqual(b.full_ancestry_refs(dict(closed_evidence=[],ancestry={'ledger_refs':[
            {'identity':ref,'prefix':False}]})),[ref])


class InputRecipeTests(unittest.TestCase):
    def test_profile_matches_original_setup_pure_part(self):
        manifest={'runtime':'/historical'};consumer={'consumer':True};helper=object()
        plan=dict(sources={'bounded_resources':b.BOUNDED_REF},resource_manifest={'ref':1},
            consumer_authorization={'consumer':2},old_authority={'old':3},runtime='/control',output_root='/output')
        c=SimpleNamespace(ROOT=Path('/root'),BASE=Path('/base'),OUTPUT=Path('/output'),MIB=b.MIB,
            resources=lambda _:helper,read_resource_manifest=lambda _:manifest,checked=lambda ref:ref,
            read=lambda ref:consumer if 'consumer' in ref else {'additional_preparation_roots':['/z','/root']})
        bounded=object()
        with patch.object(b,'immutable_witnesses',return_value=['exact1','exact2']) as witnesses:
            value=b.production_inputs(SimpleNamespace(c=c,producer=plan),bounded)
        witnesses.assert_called_once_with(helper,bounded,manifest,consumer)
        self.assertEqual(value.profile,dict(runtime='/historical',output_root='/output',additional_retention_roots=[
            '/base/gefs_503_index_recovery_20261210_r01','/base/terminal_reconciliation_20261210_r01','/root','/z'],
            additional_ancillary_roots=['/base/gefs_503_index_recovery_20261210_r01','/base/terminal_reconciliation_20261210_r01','/root','/z'],
            additional_summary_roots=[],maximum_output_bytes=24*b.MIB))
        self.assertEqual(value.dynamic,(Path('/control'),Path('/output')))

    def test_witnesses_exact_immutable_bindings_without_owner_probe(self):
        modules=[SimpleNamespace(OLD_AUTH=f'auth{i+1}',FROZEN=f'source{i+1}') for i in range(5)]
        modules[0].load=lambda path,name:modules[int(path[-1])]
        refs=lambda path:dict(path=str(path),bytes=1,sha256='x')
        helper=SimpleNamespace(_FROZEN=modules[0],OLD_AUTH='auth0',CAMPAIGN_CONFIG='config',identity=refs)
        observed=[]
        def ancestor(module,path,level):
            observed.append((module,path,level));return {'immutable_bindings':[refs('binding_'+level)]}
        helper.validate_ancestor=ancestor
        m=SimpleNamespace(AUTH='original_auth',AUTH_SHA='x',AUDITOR='auditor',HELPER='helper',identity=refs,
            read_json_status=lambda _:({'manifest':'manifest','consumer_authorization':'consumer'},refs('original_auth')),
            verified_json=lambda value:value)
        bounded=SimpleNamespace(METADATA_SOURCE=Path('/exact/entry.py'),__file__='/exact/resource.py',
            adapter_modules=Mock(return_value=(None,None,None,m,None,None)))
        result=b.immutable_witnesses(helper,bounded,'manifest','consumer')
        self.assertEqual([row[2] for row in observed],['recovery','source','qualified','shared','physical'])
        self.assertEqual(result,['binding_recovery','binding_source','binding_qualified','binding_shared','binding_physical',
            'auditor','helper','original_auth','config','/exact/entry.py','/exact/resource.py'])
        bounded.adapter_modules.assert_called_once_with(helper,modules[-1])


class ScanTests(unittest.TestCase):
    def fixture(self,root):
        root=Path(root);(root/'sub').mkdir();(root/'sub/a').write_bytes(b'abc');(root/'b').write_bytes(b'bb')
        helper=p.fixture_helper(root);groups={'whole':[str(root)],'sub':[str(root/'sub')],
            'file':[str(root/'b')],'overlap':[str(root),str(root/'sub')],'missing':[str(root/'missing')]}
        return helper,groups,(root/'dynamic',)

    def test_private_tree_matched_order_and_exact_fingerprint(self):
        with tempfile.TemporaryDirectory() as root:
            helper,groups,dynamic=self.fixture(root);calls=[];checks=[]
            def reference():calls.append('A');return p.reference.Inventory(helper,groups,dynamic)
            def candidate():calls.append('B');return p.CandidateInventory(helper,groups,dynamic)
            result=b.compare_scans(reference,candidate,gate=lambda:checks.append('gate'),validate=lambda:checks.append('validate'))
            self.assertEqual(calls,['A','B','A','B','B','A','A','B'])
            self.assertEqual(len(result['samples']),6);self.assertEqual(len(result['warmups']),2)
            self.assertEqual(checks,['gate','validate']*16)
            self.assertEqual(result['inventory']['entries'],4)
            self.assertFalse(result['advancement']['deployment_authorized'])
            self.assertEqual(result['advancement']['preregistered_minimum_median_seconds'],0.5)
            self.assertLessEqual(result['accounting_masks'],result['root_activation_bound'])

    def test_mutation_between_scans_refuses(self):
        with tempfile.TemporaryDirectory() as root:
            helper,groups,dynamic=self.fixture(root)
            def candidate():
                (Path(root)/'sub/a').write_bytes(b'changed');return p.CandidateInventory(helper,groups,dynamic)
            with self.assertRaisesRegex(ValueError,'fingerprint changed'):
                b.compare_scans(lambda:p.reference.Inventory(helper,groups,dynamic),candidate,gate=lambda:None,validate=lambda:None)

    def test_entire_tree_proof_detects_same_size_dynamic_mutation(self):
        with tempfile.TemporaryDirectory() as root:
            root=Path(root);(root/'dynamic').mkdir();path=root/'dynamic/a';path.write_bytes(b'aaa')
            helper=p.fixture_helper(root);groups={'whole':[str(root)]};dynamic=(root/'dynamic',)
            changed=[False]
            def candidate():
                if not changed[0]:path.write_bytes(b'bbb');changed[0]=True
                return p.CandidateInventory(helper,groups,dynamic)
            with self.assertRaisesRegex(ValueError,'Entire closed inventory tree changed'):
                b.compare_scans(lambda:p.reference.Inventory(helper,groups,dynamic),candidate,gate=lambda:None,
                    validate=lambda:None,closed_tree_factory=lambda:p.reference.Inventory(helper,groups,()))

    def test_source_mutation_between_scans_refuses(self):
        with tempfile.TemporaryDirectory() as root:
            counted=Path(root)/'counted';counted.mkdir()
            helper,groups,dynamic=self.fixture(counted);source=Path(root)/'source.py';source.write_bytes(b'initial')
            ref=b.identity(source)
            def candidate():source.write_bytes(b'changed');return p.CandidateInventory(helper,groups,dynamic)
            with self.assertRaisesRegex(ValueError,'changed'):
                b.compare_scans(lambda:p.reference.Inventory(helper,groups,dynamic),candidate,gate=lambda:None,
                    validate=lambda:b.verify_refs([ref]))

    def test_adaptive_rounds_refused(self):
        for count in (0,1,2,4,True):
            with self.subTest(count=count),self.assertRaisesRegex(ValueError,'Exactly three'):
                b.compare_scans(lambda:None,lambda:None,gate=lambda:None,validate=lambda:None,rounds=count)

    def test_baseline_and_candidate_entry_bounds_identical(self):
        with tempfile.TemporaryDirectory() as root:
            helper,groups,dynamic=self.fixture(root)
            for factory in (p.reference.Inventory,p.CandidateInventory):
                with self.assertRaisesRegex(ValueError,'entry bound'):
                    factory(helper,groups,dynamic,maximum_entries=2)

    def test_paired_criterion_is_preregistered_not_ratio_only(self):
        fake=SimpleNamespace(values={},fingerprint='same',entries=1,immutable_entries=1,
            roots={'one':('/one',)},dynamic=(),accounting_masks=1)
        times=iter([5,5,3,2.4,2.8,3.1,3,2.4])
        def timed(factory):return factory(),dict(wall_seconds=next(times),cpu_seconds=1)
        with patch.object(b,'timed_scan',side_effect=timed):
            result=b.compare_scans(lambda:fake,lambda:fake,gate=lambda:None,validate=lambda:None)
        self.assertTrue(result['advancement']['eligible_for_separate_full_callback_qualification'])
        self.assertAlmostEqual(result['advancement']['median_paired_wall_seconds_saved'],0.6)


class ProcessPolicyTests(unittest.TestCase):
    def test_declared_hard_limits_are_installed(self):
        with patch.object(b.resource,'getrlimit',return_value=(resource.RLIM_INFINITY,resource.RLIM_INFINITY)),\
             patch.object(b.resource,'setrlimit') as limits,patch.object(b.signal,'signal'),patch.object(b.signal,'setitimer') as timer:
            b.enforce_limits()
        self.assertEqual(limits.call_args_list[0].args,(resource.RLIMIT_AS,(512*b.MIB,512*b.MIB)))
        self.assertEqual(limits.call_args_list[1].args,(resource.RLIMIT_FSIZE,(64*b.MIB,64*b.MIB)))
        self.assertEqual(limits.call_args_list[2].args,(resource.RLIMIT_CPU,(300,300)))
        timer.assert_called_once_with(b.signal.ITIMER_REAL,900)

    def test_cli_policy_blocks_mutation_network_locks_subprocess(self):
        code='''import importlib.util,sys,os,socket,fcntl,subprocess
from pathlib import Path
spec=importlib.util.spec_from_file_location('policy',sys.argv[1]);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
sys.dont_write_bytecode=True;sys.addaudithook(m.readonly_audit)
actions=[lambda:open(sys.argv[2]+'/new','w'),lambda:os.mkdir(sys.argv[2]+'/dir'),lambda:os.unlink(sys.argv[2]+'/existing'),lambda:socket.socket(),lambda:subprocess.run(['true']),lambda:fcntl.flock(0,fcntl.LOCK_EX|fcntl.LOCK_NB)]
for action in actions:
 try:action()
 except PermissionError:continue
 raise AssertionError('forbidden operation permitted')
print('POLICY_PASS')
'''
        with tempfile.TemporaryDirectory() as root:
            (Path(root)/'existing').write_bytes(b'preserved')
            result=subprocess.run([sys.executable,'-B','-c',code,str(PATH),root],capture_output=True,text=True,timeout=20)
            self.assertEqual(result.returncode,0,result.stderr);self.assertEqual(result.stdout.strip(),'POLICY_PASS')
            self.assertEqual(sorted(path.name for path in Path(root).iterdir()),['existing'])
            self.assertEqual((Path(root)/'existing').read_bytes(),b'preserved')

    def test_memory_peaks_explicitly_cumulative(self):
        result=b.memory()
        self.assertIn('process_cumulative_ru_maxrss_KiB',result);self.assertIn('VmPeak_KiB',result)


if __name__=='__main__':unittest.main()
