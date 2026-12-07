"""Bounded orchestration and Gaussian environment controls; never fits a model."""
import importlib.util,json,os
from pathlib import Path
import sys,tempfile,unittest
from unittest.mock import patch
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
