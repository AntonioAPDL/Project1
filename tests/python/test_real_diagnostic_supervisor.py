import importlib.util
from pathlib import Path
import sys

import pytest

SCRIPTS=Path(__file__).resolve().parents[2]/"scripts"
sys.path.insert(0,str(SCRIPTS))
SPEC=importlib.util.spec_from_file_location("diagnostic_supervisor",SCRIPTS/"supervise_real_diagnostic.py")
s=importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(s)


def report_fixture():
    return dict(source_adopted=False,calibration_agreed=False,production_fitting_qualified=False,
        forecast_skill_evaluated=False,verification_outcomes_read=False,reviews={
            "N-M-T1":dict(forecast_finite=True,inverse_transform_finite=True,covariance_check_passed=True,
                observed_stopping_criteria_satisfied=True,factor_quadrature_accepted=None,warning_count=0),
            "exAL-M-T1.q50":dict(forecast_finite=True,inverse_transform_finite=True,covariance_check_passed=True,
                observed_stopping_criteria_satisfied=True,factor_quadrature_accepted=True,warning_count=0)})


def test_numerical_review_never_needs_forecast_verification_or_scores():
    r=report_fixture();out=s.decision(r,list(r["reviews"]))
    assert out["expand_diagnostic_coverage"] is True
    assert out["hold_reasons"] == []


@pytest.mark.parametrize("field,value",[("observed_stopping_criteria_satisfied",False),
    ("factor_quadrature_accepted",False),("inverse_transform_finite",False),("warning_count",1)])
def test_one_capped_or_unreviewed_numerical_result_holds_the_next_stage(field,value):
    r=report_fixture();r["reviews"]["exAL-M-T1.q50"][field]=value
    assert s.decision(r,list(r["reviews"]))["expand_diagnostic_coverage"] is False


def test_diagnostic_review_cannot_adopt_sources_or_use_future_outcomes():
    r=report_fixture();r["verification_outcomes_read"]=True
    with pytest.raises(ValueError,match="REVIEW_SCOPE_CHANGED"):
        s.decision(r,list(r["reviews"]))
