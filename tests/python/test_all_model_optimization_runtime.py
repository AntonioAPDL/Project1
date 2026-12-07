"""Bounded orchestration and Gaussian environment controls; never fits a model."""
import copy,hashlib,importlib.util,json,os
from pathlib import Path
import sys,tempfile,unittest
from unittest.mock import patch
from types import SimpleNamespace
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'scripts'))
import all_model_optimization_runtime as runtime

class RuntimeContracts(unittest.TestCase):
 def test_no_production_or_arbitrary_entrypoint(self):
  for argv in (['Rscript','scripts/run_ndlm_main.R'],['python3','scripts/gaussian_refit_campaign.py','--execute'],
               ['python3','-c','print(1)'],['python3','scripts/prepare_quantile_replacement.py','prepare'],
               ['Rscript','scripts/run_all_model_gaussian_benchmark.R','--full-data']):
   with self.subTest(argv=argv),self.assertRaises(ValueError):runtime.validate_command(argv)
 def test_declared_bounded_commands(self):
  for argv in (['Rscript','--vanilla','scripts/run_all_model_gaussian_benchmark.R'],
               ['python3','-m','pytest','tests/python/test_all_model_optimization_runtime.py','-q']):
   self.assertEqual(runtime.validate_command(argv),argv)
 def test_entrypoint_ownership_and_interpreter_payloads(self):
  for argv in (['Rscript','-e','stop("must not execute")','scripts/run_all_model_gaussian_benchmark.R'],
               ['python3','-c','print(1)','scripts/check_quantile_audit_runner.py'],
               ['Rscript','/tmp/run_all_model_gaussian_benchmark.R'],
               ['python3','-m','pytest','-q'],
               ['python3','-m','pytest','tests/python/test_all_model_optimization_runtime.py','-p','external_plugin'],
               ['Rscript','scripts/run_all_model_gaussian_benchmark.R','--full-data=true']):
   with self.subTest(argv=argv),self.assertRaises(ValueError):runtime.validate_command(argv)
 def test_required_ids_are_computed_independently_of_artifacts(self):
  for phase,count in [('w1',23),('w2',47),('all',68)]:
   command=['Rscript','scripts/run_quantile_optimization_components.R','--phase',phase]
   self.assertEqual(len(runtime.required_cases(command)),count)
  gaussian=['Rscript','--vanilla','scripts/run_all_model_gaussian_benchmark.R','/source','/out','/fixture','drop','capture','r','4']
  self.assertEqual(len(runtime.required_cases(gaussian)),8)
  self.assertEqual(len(runtime.required_cases(gaussian+['3'])),14)
  quantile=['Rscript','scripts/run_all_model_quantile_benchmark.R']
  self.assertEqual(len(runtime.required_cases(quantile)),7)
  with self.assertRaises(ValueError):runtime.required_cases(quantile,['adapter.qualification'])
  with self.assertRaises(ValueError):runtime.required_cases(['Rscript','scripts/run_all_model_optimization_regressions.R'])
  with self.assertRaises(ValueError):runtime.required_cases(['Rscript','scripts/run_all_model_optimization_regressions.R'],[])
 def artifact(self,document,command,required_ids=None,required_metrics=None,auxiliary_ids=()):
  with tempfile.TemporaryDirectory() as td:
   path=Path(td)/'evidence.json';path.write_text(json.dumps(document))
   return runtime.validate_artifact(path,command,required_ids,required_metrics,auxiliary_ids)
 def test_measurements_cannot_replace_required_passes(self):
  command=['Rscript','scripts/run_gaussian_g1_components.R']
  document={'schema_version':1,'kind':'components','rows':[
   {'id':'science','status':'pass','scope':'synthetic'},
   {'id':'timing','status':'measured','scope':'synthetic','metrics':{'seconds':1.0}}]}
  self.assertEqual(self.artifact(document,command,['science'],auxiliary_ids=['timing'])['auxiliary_cases'],1)
  with self.assertRaises(ValueError):self.artifact(document,command,['science','timing'])
  with self.assertRaises(ValueError):self.artifact(document,command,['science'])
  document['rows'][1]['status']='inconclusive'
  with self.assertRaises(ValueError):self.artifact(document,command,['science'],auxiliary_ids=['timing'])
 def quantile_document(self):
  command=['Rscript','scripts/run_all_model_quantile_benchmark.R']
  return command,{'rows':[{'id':key,'status':'pass','scope':'synthetic'} for key in runtime.required_cases(command)],'warnings':[]}
 def test_legacy_quantile_projection_requires_exact_seven_cases(self):
  command,document=self.quantile_document()
  self.assertEqual(self.artifact(document,command)['required_cases'],7)
  bad=[]
  d=copy.deepcopy(document);d['rows']=[];bad.append(d)
  d=copy.deepcopy(document);d['rows'].pop();bad.append(d)
  d=copy.deepcopy(document);d['rows'][0]['id']=d['rows'][1]['id'];bad.append(d)
  d=copy.deepcopy(document);d['rows'][0]['id']='unexpected';bad.append(d)
  d=copy.deepcopy(document);d['warnings']=['unclassified'];bad.append(d)
  for status in ('error','pending','process_completed','PASS','measured',None):
   d=copy.deepcopy(document);d['rows'][0]['status']=status;bad.append(d)
  d=copy.deepcopy(document);d['rows'][0]['metric']={'unseen':float('nan')};bad.append(d)
  d=copy.deepcopy(document);d['unknown']=True;bad.append(d)
  for i,d in enumerate(bad):
   with self.subTest(case=i),self.assertRaises(ValueError):self.artifact(d,command)
 def test_component_self_reported_ids_cannot_hide_missing_cases(self):
  command=['Rscript','scripts/run_quantile_optimization_components.R','--phase','w1']
  document={'schema_version':1,'rows':[{'id':key,'status':'pass','scope':'component'} for key in runtime.required_cases(command)],
            'complete':True,'w1_complete':True,'required_case_ids':['manifest']}
  self.assertEqual(self.artifact(document,command)['required_cases'],23)
  document['rows'].pop()
  with self.assertRaises(ValueError):self.artifact(document,command)
 def test_canonical_gaussian_rejects_unknown_fields_and_incomplete_cases(self):
  command=['Rscript','scripts/run_all_model_gaussian_benchmark.R','/source','/out','/fixture','U','capture','r','4']
  document={'schema_version':1,'kind':'gaussian','rows':[{'id':key,'status':'pass','scope':'synthetic'} for key in runtime.required_cases(command)],'metadata':{}}
  self.assertEqual(self.artifact(document,command)['required_cases'],8)
  document['rows'][0]['metrics']={'fixture_sha256':None}
  with self.assertRaises(ValueError):self.artifact(document,command,required_metrics={'gaussian.guard':['fixture_sha256']})
  document['rows'][0]['unknown']=1
  with self.assertRaises(ValueError):self.artifact(document,command)
 def test_declared_stable_schema_only_normalizes_its_known_uppercase_statuses(self):
  command=['Rscript','scripts/run_quantile_stable_moments_audit.R']
  document={'complete':True,'rows':[{'id':'stable','status':'PASS','scope':'mathematics','metric':0,'reference_error':0}]}
  self.assertEqual(self.artifact(document,command,['stable'])['required_cases'],1)
  document['rows'][0]['status']='SUCCESS'
  with self.assertRaises(ValueError):self.artifact(document,command,['stable'])
 def test_regression_contract_requires_independent_ids_and_no_warnings(self):
  command=['Rscript','scripts/run_all_model_optimization_regressions.R']
  document={'schema_version':1,'kind':'regressions','rows':[{'id':'file/test','status':'pass','scope':'infrastructure','metrics':{'warning':0,'failed':0}}]}
  self.assertEqual(self.artifact(document,command,['file/test'])['required_cases'],1)
  document['rows'][0]['metrics']['warning']=1
  with self.assertRaises(ValueError):self.artifact(document,command,['file/test'])
 def test_duplicate_json_keys_and_nonfinite_metadata_rejected(self):
  command,document=self.quantile_document()
  with tempfile.TemporaryDirectory() as td:
   path=Path(td)/'evidence.json';path.write_text('{"rows":[],"rows":[]}')
   with self.assertRaises(ValueError):runtime.validate_artifact(path,command)
  command=['Rscript','scripts/run_all_model_gaussian_benchmark.R','/source','/out','/fixture','U','capture','r','4']
  document={'schema_version':1,'kind':'gaussian','rows':[],'metadata':{'elapsed':float('inf')}}
  with self.assertRaises(ValueError):self.artifact(document,command)
 def test_scientific_launch_requires_evidence_before_supervisor(self):
  with patch.object(runtime,'supervisor') as supervisor:
   with self.assertRaises(ValueError):runtime.run_case('/unused','refuse',['Rscript','scripts/run_all_model_quantile_benchmark.R'])
   supervisor.assert_not_called()
 def test_run_case_records_closed_validation_failure_in_receipt(self):
  command,document=self.quantile_document();document['rows'].pop()
  receipt={'attempt':1,'status':'process_completed','sources_unchanged':True,'protected_unchanged':True,'evidence_counts':{'pass':6}}
  written=[];fake=SimpleNamespace(run=lambda *a,**k:dict(receipt),write=lambda path,value:written.append((path,value)))
  with tempfile.TemporaryDirectory() as td:
   evidence=Path(td)/'evidence.json';evidence.write_text(json.dumps(document))
   receipt['artifact_sha256']=hashlib.sha256(evidence.read_bytes()).hexdigest()
   with patch.object(runtime,'supervisor',return_value=fake):
    with self.assertRaises(RuntimeError):runtime.run_case(td,'missing_case',command,evidence=evidence)
  self.assertEqual(written[0][1]['qualification']['status'],'fail')
  self.assertEqual(written[0][1]['status'],'process_completed')
 def test_run_case_binds_success_to_supervised_artifact_bytes(self):
  command,document=self.quantile_document()
  receipt={'attempt':1,'status':'process_completed','sources_unchanged':True,'protected_unchanged':True}
  written=[];fake=SimpleNamespace(run=lambda *a,**k:dict(receipt),write=lambda path,value:written.append((path,value)))
  with tempfile.TemporaryDirectory() as td:
   evidence=Path(td)/'evidence.json';evidence.write_text(json.dumps(document))
   receipt['artifact_sha256']=hashlib.sha256(evidence.read_bytes()).hexdigest()
   with patch.object(runtime,'supervisor',return_value=fake):
    result=runtime.run_case(td,'complete',command,evidence=evidence)
    self.assertEqual(result['qualification']['required_cases'],7)
    self.assertEqual(result['qualification']['artifact_sha256'],receipt['artifact_sha256'])
    receipt['artifact_sha256']='0'*64
    with self.assertRaises(RuntimeError):runtime.run_case(td,'changed',command,evidence=evidence)
  self.assertEqual(written[-1][1]['qualification']['status'],'fail')
 def test_gaussian_source_dependencies_are_captured(self):
  spec=importlib.util.spec_from_file_location('audit_for_source',ROOT/'scripts/run_quantile_model_audit.py')
  s=importlib.util.module_from_spec(spec);spec.loader.exec_module(s)
  files=s.sources(['Rscript','scripts/run_all_model_gaussian_benchmark.R'])
  for path in ['R/unified/families/ndlm_main/08_vb_cavi_exact.R',
               'R/unified/families/ndlm_main/ndlm_kalman_backend.cpp',
               'R/unified/families/ndlm_univar/03_filter_forecast_fit.R',
               'R/unified/families/ndlm_univar/ndlm_univar_kalman_backend.cpp']:
   self.assertIn(path,files)
 def test_undeclared_ndlm_environment_removed_declared_setting_recorded(self):
  spec=importlib.util.spec_from_file_location('audit_for_environment',ROOT/'scripts/run_quantile_model_audit.py')
  s=importlib.util.module_from_spec(spec);spec.loader.exec_module(s)
  with tempfile.TemporaryDirectory() as td:
   out=Path(td);(out/'source_manifest.initial.json').write_text(json.dumps({'protected':s.protected()}))
   child=out/'dummy_child.py'
   child.write_text('import json,os,sys\nfrom pathlib import Path\nPath(sys.argv[1]).write_text(json.dumps({"rows":[{"id":"environment","status":"pass"}],"undeclared":os.getenv("NDLM_UNDECLARED_PROBE"),"declared":os.getenv("NDLM_DECLARED_PROBE")}))\n')
   evidence=out/'environment.json'
   with patch.dict(os.environ,{'NDLM_UNDECLARED_PROBE':'must_never_survive'}):
    receipt=s.run(out,'NDLM_environment',[sys.executable,str(child),str(evidence)],10,'A',evidence,
      env_extra={'NDLM_DECLARED_PROBE':'explicit_fixture_setting'})
   value=json.loads(evidence.read_text())
   self.assertEqual(receipt['status'],'process_completed');self.assertIsNone(value['undeclared'])
   self.assertEqual(value['declared'],'explicit_fixture_setting')
   self.assertNotIn('NDLM_UNDECLARED_PROBE',receipt['dependencies']['environment'])
   self.assertEqual(receipt['dependencies']['environment']['NDLM_DECLARED_PROBE'],'explicit_fixture_setting')

if __name__=='__main__':unittest.main()
