import copy
import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[2]/"scripts"
sys.path.insert(0, str(SCRIPTS))
spec = importlib.util.spec_from_file_location("iteration", SCRIPTS/"qualify_quantile_iteration.py")
q = importlib.util.module_from_spec(spec); spec.loader.exec_module(q)


class IterationCampaign(unittest.TestCase):
    def report(self):
        item = {k: True for k in ("forecast_finite", "inverse_transform_finite", "covariance_check_passed",
            "observed_stopping_criteria_satisfied", "factor_quadrature_accepted", "copied_sweep_check_passed")}
        item["warning_count"] = 0
        r = {k: False for k in ("source_adopted", "calibration_agreed", "production_fitting_qualified",
             "forecast_skill_evaluated", "verification_outcomes_read")}
        r["reviews"] = {k: copy.deepcopy(item) for k in q.PILOTS}
        return r

    def test_finite_capped_result_cannot_expand(self):
        r = self.report(); r["reviews"][q.PILOTS[0]]["observed_stopping_criteria_satisfied"] = False
        self.assertFalse(q.gate(r, q.PILOTS)["expand"])

    def test_copied_sweep_or_quadrature_failure_cannot_expand(self):
        for field in ("copied_sweep_check_passed", "factor_quadrature_accepted", "inverse_transform_finite"):
            r = self.report(); r["reviews"][q.PILOTS[-1]][field] = False
            self.assertFalse(q.gate(r, q.PILOTS)["expand"])

    def test_no_scientific_promotion_or_verification_driven_gate(self):
        for key in ("calibration_agreed", "verification_outcomes_read", "production_fitting_qualified"):
            r = self.report(); r[key] = True
            with self.assertRaisesRegex(ValueError, "SCOPE_CHANGED"): q.gate(r, q.PILOTS)

    def test_missing_evidence_and_warnings_hold(self):
        r = self.report(); del r["reviews"][q.PILOTS[0]]
        with self.assertRaisesRegex(ValueError, "MISSING"): q.gate(r, q.PILOTS)
        r = self.report(); r["reviews"][q.PILOTS[0]]["warning_count"] = 1
        self.assertFalse(q.gate(r, q.PILOTS)["expand"])

    def test_receipts_cannot_be_mutated_after_binding(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/"receipt.json"; q.write(p, self.report(), exclusive=True); r = q.ref(p)
            p.write_text('{}')
            with self.assertRaisesRegex(ValueError, "CHANGED_REFERENCED"): q.checked(r)

    def test_resource_and_schedule_bounds_are_explicit(self):
        variants = [j for j in q.jobs() if j["probability"] is not None]
        self.assertEqual(len(variants), 42)
        self.assertEqual(len({j["id"] for j in variants}), 42)
        self.assertTrue(set(q.PILOTS) <= {j["id"] for j in variants})
        self.assertEqual(q.ADDRESS, 8*1024**3)
        self.assertEqual(q.RESERVE, 30*1024**3)

    def test_reuse_loads_bound_receipts_without_changing_or_refitting(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); fit = root/'forecast.rds'; fit.write_bytes(b'unchanged Gaussian result')
            p = root/'receipt.json'
            receipt = dict(variant='N-M-T1', probability=None, converged=True,
                source_adopted=False,calibration_agreed=False,production_fitting_qualified=False,
                numerical_status='recorded_criteria_satisfied',forecast=q.ref(fit))
            q.write(p, receipt, exclusive=True); before=q.ref(fit)
            got=q.gaussian_reuse(dict(reused_gaussian={'N-M-T1':q.ref(p)}))
            self.assertTrue(got['N-M-T1']['reused_without_refit']); self.assertEqual(before,q.ref(fit))
            receipt['converged']=False;q.write(p,receipt)
            with self.assertRaisesRegex(ValueError,'NOT_QUALIFIED'):
                q.gaussian_reuse(dict(reused_gaussian={'N-M-T1':q.ref(p)}))


if __name__ == "__main__": unittest.main()
