"""Decision reporting must preserve source and chronological boundaries."""
import copy
import importlib.util
from pathlib import Path
import sys

import pytest

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
sys.path.insert(0, str(SCRIPTS))
SPEC = importlib.util.spec_from_file_location("decision_review", SCRIPTS / "check_precalibration_preparation.py")
review = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(review)


def held_view():
    ids = list(review.SOURCE_QUESTIONS)
    return dict(recipes={"nldas_prefix_gefs_recent": dict(required_profile_ids=ids)},
        profiles={key: dict(profile_id=key, complete_consumed_support=True,
            accepted_for_model_inputs=False, accepted_source_decisions=[],
            provider_dataset_id="fixture", native_field_id="fixture", role="fixture",
            physical_status="NUMERICALLY_CHECKED", attribution_status="CHECKED",
            numerical_edition_status="UNKNOWN", publication_status="UNKNOWN", evidence=[])
            for key in ids})


def role_fixture():
    return {**{str(review.date(2021, 1, 23) + review.timedelta(days=15*i)): "calibration" for i in range(21)},
        **{str(review.date(2021, 12, 4) + review.timedelta(days=15*i)): "separation" for i in range(3)},
        **{str(review.date(2022, 1, 18) + review.timedelta(days=15*i)): "assessment" for i in range(23)},
        **{d: "illustration" for d in ("2021-11-12", "2021-12-21", "2022-05-11", "2022-12-25")}}


def test_complete_collection_is_not_source_acceptance_and_review_does_not_mutate():
    view = held_view(); original = copy.deepcopy(view)
    rows = review.source_review(view)
    assert len(rows) == 11
    assert all(r["numerical_support_complete"] and not r["accepted_for_model_inputs"] for r in rows)
    assert view == original


@pytest.mark.parametrize("field,value", [("accepted_for_model_inputs", True),
    ("accepted_source_decisions", ["unreviewed"]), ("complete_consumed_support", False)])
def test_changed_source_scope_requires_a_new_review(field, value):
    view = held_view(); view["profiles"]["gefs_future_soil"][field] = value
    with pytest.raises(ValueError, match="REVIEW_"):
        review.source_review(view)


def test_duplicate_profile_cannot_hide_a_missing_variable():
    view = held_view(); view["recipes"]["nldas_prefix_gefs_recent"]["required_profile_ids"][-1] = "gauge_utc_history"
    with pytest.raises(ValueError, match="EXACT_PRIMARY_PROFILES"):
        review.source_review(view)


def test_target_separation_is_not_a_publication_or_independence_claim():
    result = review.design_review(role_fixture())
    assert result["calibration_last_target"] == "2021-12-17"
    assert result["first_assessment_origin"] == "2022-01-18"
    assert result["outcome_release_by_selection_freeze_established"] is False
    assert result["overlapping_28_day_windows_are_independent"] is False


def test_role_change_cannot_be_presented_as_the_registered_design():
    roles = role_fixture(); roles["2021-12-21"] = "calibration"
    with pytest.raises(ValueError, match="ORIGIN_ROLES_CHANGED"):
        review.design_review(roles)


def test_overlapping_selection_targets_refused_even_with_correct_role_counts():
    roles = role_fixture()
    for key in [d for d, role in roles.items() if role == "assessment"]:
        del roles[key]
    roles.update({str(review.date(2021, 12, 10) + review.timedelta(days=15*i)): "assessment" for i in range(23)})
    with pytest.raises(ValueError, match="TARGETS_OVERLAP"):
        review.design_review(roles)
