import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('first_job',ROOT/'scripts/first_gaussian_job.py')
job=importlib.util.module_from_spec(spec);spec.loader.exec_module(job)


class FirstJobTests(unittest.TestCase):
    def test_exact_recorded_one_job_approval_validates_without_launching(self):
        a,p=job.validate(ROOT/'config/first_gaussian_job_approval_20261217.json')
        self.assertEqual(a['maximum_fits'],1)
        self.assertEqual(p['origin'],'2021-01-23')
        self.assertFalse(a['broader_calibration_authorized'])

    def test_reference_rejects_changed_content(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as d:
            p=Path(d)/'value';p.write_text('before');r=job.ref(p)
            self.assertEqual(job.checked(r),p)
            p.write_text('after')
            with self.assertRaisesRegex(ValueError,'CHANGED'):job.checked(r)

    def test_progress_uses_completed_sweep_and_excludes_lead_rows(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as d:
            root=Path(d)
            (root/'native_progress.log').write_text(
                '[time] [gamsig_progress] iter=7 elapsed_sec=12.5 crit_elbo=0.1\n'
                '[time] [gamsig_progress_lead] iter=7 lead=28\n')
            self.assertEqual(job.latest_progress(root)['iter'],'7')

    def test_scratch_is_not_retained_output_and_environment_is_isolated(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as d:
            root=Path(d);(root/'scratch').mkdir();(root/'scratch/compile').write_text('scratch')
            (root/'record').write_text('keep')
            self.assertEqual(job.retained_bytes(root),4)
            with patch.dict(job.os.environ,{'NDLM_OUT_DIR':'wrong','DISC_GAMSIG_PRIOR_SIGMA_MEAN':'99'}):
                env=job.clean_environment({'requested_environment':{'NDLM_LAMBDA':'0.97'}},root)
            self.assertNotIn('NDLM_OUT_DIR',env)
            self.assertNotIn('DISC_GAMSIG_PRIOR_SIGMA_MEAN',env)
            self.assertEqual(env['NDLM_LAMBDA'],'0.97')
            self.assertEqual(env['OPENBLAS_NUM_THREADS'],'1')

    def test_unapproved_work_is_refused_before_runtime_creation(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as d:
            root=Path(d);approval=root/'approval.json'
            approval.write_text('{"kind":"owner_first_gaussian_job_approval_v1","single_job_fitting_authorized":false}')
            with self.assertRaisesRegex(ValueError,'APPROVAL_SCOPE'):
                job.launch(approval,root/'must_not_exist')
            self.assertFalse((root/'must_not_exist').exists())


if __name__=='__main__':unittest.main()
