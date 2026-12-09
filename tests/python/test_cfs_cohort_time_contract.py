"""Prospective time fixtures; none is presented as an observed 2011 header."""
import importlib.util
from pathlib import Path
import socket

import pytest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("cfs_time_contract", ROOT / "scripts/cfs_cohort_time_contract.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def soil(**changes):
    value = {"collection": "d093001", "parent_name": "soilm1.gdas.201012.grb2",
             "reference_utc": "2010-12-31T18:00:00Z", "valid_utc": "2011-01-01T00:00:00Z",
             "operator": "instantaneous"}
    value.update(changes)
    return value


def prate(**changes):
    value = soil(parent_name="prate.gdas.201012.grb2", operator="mean_rate",
                 start_utc="2010-12-31T18:00:00Z", end_utc="2011-01-01T00:00:00Z")
    value.update(changes)
    return value


@pytest.mark.parametrize("fixture", [soil, prate])
def test_december_parent_can_supply_final_january_midnight_endpoint(fixture):
    result = mod.assess_time_contract(**fixture())
    assert result["structural_time_contract"] == "PASS"
    assert result["declared_parent_month"] == "2010-12"
    assert result["valid_endpoint_at_declared_month_end"]
    assert result["parent_month_membership"] == "UNKNOWN"
    assert result["announced_operational_timing"] == "CFSR_archive"


def test_january_continuation_is_before_operational_handoff_without_inventing_stream_lineage():
    result = mod.assess_time_contract(**soil(collection="d094001", parent_name="soilm1.cdas1.201101.grb2",
        reference_utc="2011-01-01T00:00:00Z", valid_utc="2011-01-01T06:00:00Z"))
    assert result["announced_operational_timing"] == "before_announced_operational_handoff"
    assert result["actual_parallel_or_operational_stream_ancestry"] == "UNKNOWN"


@pytest.mark.parametrize("reference,valid,phase", [
    ("2011-03-30T06:00:00Z", "2011-03-30T12:00:00Z", "before_announced_operational_handoff"),
    ("2011-03-30T12:00:00Z", "2011-03-30T18:00:00Z", "at_or_after_announced_operational_handoff"),
])
def test_march_handoff_classifies_initialization_not_valid_endpoint(reference, valid, phase):
    result = mod.assess_time_contract(**soil(collection="d094001", parent_name="soilm1.cdas1.201103.grb2",
        reference_utc=reference, valid_utc=valid))
    assert result["announced_operational_timing"] == phase


def test_precipitation_interval_crossing_handoff_retains_earlier_initialization():
    result = mod.assess_time_contract(**prate(collection="d094001", parent_name="prate.cdas1.201103.grb2",
        reference_utc="2011-03-30T06:00:00Z", valid_utc="2011-03-30T12:00:00Z",
        start_utc="2011-03-30T06:00:00Z", end_utc="2011-03-30T12:00:00Z"))
    assert result["announced_operational_timing"] == "before_announced_operational_handoff"
    assert result["operator"] == "mean_rate" and result["lead_hours"] == 6


def test_offset_timestamps_are_compared_in_utc():
    result = mod.assess_time_contract(**soil(reference_utc="2010-12-31T10:00:00-08:00",
        valid_utc="2010-12-31T16:00:00-08:00"))
    assert result["valid_endpoint_at_declared_month_end"] and result["valid_utc"] == "2011-01-01T00:00:00+00:00"


@pytest.mark.parametrize("value", ["2011-01-01T00:00:00", "2011-01-01", "20110101T000000Z",
                                   "2011-02-30T00:00:00Z", "2011-01-01T25:00:00Z", "", None])
def test_naive_or_malformed_timestamp_is_rejected(value):
    with pytest.raises(ValueError):
        mod.assess_time_contract(**soil(valid_utc=value))


@pytest.mark.parametrize("changes", [
    {"parent_name": "soilm1.gdas.201013.grb2"},
    {"parent_name": "soilm1.gdas.000001.grb2"},
    {"parent_name": "soilm1.cdas1.201012.grb2"},
    {"collection": "d094001", "parent_name": "soilm1.gdas.201101.grb2"},
    {"parent_name": "HGT.gdas.201012.grb2"},
    {"collection": "d093000"}, {"parent_name": None},
])
def test_wrong_collection_stream_month_or_full_product_is_rejected(changes):
    with pytest.raises(ValueError):
        mod.assess_time_contract(**soil(**changes))


def test_adjacent_parent_month_is_unknown_until_observed_not_rejected_by_inferred_partition():
    result = mod.assess_time_contract(**soil(collection="d094001", parent_name="soilm1.cdas1.201101.grb2"))
    assert not result["reference_in_declared_parent_month"]
    assert result["parent_month_membership"] == "UNKNOWN"


def test_early_midnight_can_be_considered_without_asserting_january_parent_membership():
    result = mod.assess_time_contract(**soil(parent_name="soilm1.gdas.201101.grb2"))
    assert result["structural_time_contract"] == "PASS"
    assert result["parent_month_membership"] == "UNKNOWN"


@pytest.mark.parametrize("collection,reference,valid", [
    ("d093001", "2011-01-01T00:00:00Z", "2011-01-01T06:00:00Z"),
    ("d094001", "2010-12-31T12:00:00Z", "2010-12-31T18:00:00Z"),
])
def test_endpoint_outside_documented_collection_coverage_is_rejected(collection, reference, valid):
    parent = "soilm1.gdas.201101.grb2" if collection == "d093001" else "soilm1.cdas1.201012.grb2"
    with pytest.raises(ValueError, match="collection coverage"):
        mod.assess_time_contract(**soil(collection=collection, parent_name=parent,
            reference_utc=reference, valid_utc=valid))


@pytest.mark.parametrize("reference,valid", [
    ("2010-12-31T18:00:00Z", "2010-12-31T18:00:00Z"),
    ("2010-12-31T18:00:00Z", "2010-12-31T18:03:00Z"),
    ("2010-12-31T18:00:00Z", "2011-01-01T01:00:00Z"),
    ("2010-12-31T18:00:00Z", "2010-12-31T17:00:00Z"),
    ("2010-12-31T17:00:00Z", "2010-12-31T23:00:00Z"),
    ("2010-12-31T18:00:01Z", "2011-01-01T00:00:01Z"),
])
def test_spinup_noncycle_negative_or_unsupported_lead_is_rejected(reference, valid):
    with pytest.raises(ValueError):
        mod.assess_time_contract(**soil(reference_utc=reference, valid_utc=valid))


@pytest.mark.parametrize("changes", [
    {"operator": "instantaneous"}, {"start_utc": None}, {"end_utc": None},
    {"start_utc": "2010-12-31T12:00:00Z"},
    {"start_utc": "2011-01-01T00:00:00Z"},
    {"end_utc": "2010-12-31T23:00:00Z"},
])
def test_precipitation_requires_observed_ordered_interval_ending_at_valid_time(changes):
    with pytest.raises(ValueError):
        mod.assess_time_contract(**prate(**changes))


@pytest.mark.parametrize("changes", [
    {"operator": "mean_rate"}, {"start_utc": "2010-12-31T18:00:00Z"},
    {"end_utc": "2011-01-01T01:00:00Z"},
])
def test_soil_state_cannot_be_reinterpreted_as_interval_average(changes):
    with pytest.raises(ValueError):
        mod.assess_time_contract(**soil(**changes))


def test_structural_success_never_establishes_vintage_availability_or_adoption(monkeypatch):
    monkeypatch.setattr(socket, "socket", lambda *a, **k: pytest.fail("Network forbidden"))
    result = mod.assess_time_contract(**soil())
    assert result["numerical_edition"] == result["historical_publication"] == "UNKNOWN"
    assert not result["source_recipe_adopted"] and result["network_requests"] == 0
