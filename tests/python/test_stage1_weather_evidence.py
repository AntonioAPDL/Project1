"""Offline evidence semantics; fixtures never authorize real source adoption."""
from datetime import date, timedelta
import hashlib
import importlib.util
import json
from pathlib import Path
import socket

import pytest

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.util.spec_from_file_location("stage1_evidence", ROOT/"scripts/stage1_weather_evidence.py")
mod = importlib.util.module_from_spec(loader)
loader.loader.exec_module(mod)


def record(variable, month, archive_date="2021-01-05", start=None, end=None):
    begin = date.fromisoformat(month+"-01")
    following = (begin.replace(day=28)+timedelta(days=4)).replace(day=1)
    last = following-timedelta(days=1)
    return {"variable": variable, "archive_date": archive_date,
        "file_partition_start": start or begin.isoformat()+"T00:00:00",
        "file_partition_end": end or last.isoformat()+"T23:00:00",
        "filename": f"synthetic_{variable}_{month}.nc", "source_url": "https://example.invalid/fixture",
        "listing_sha256": "a"*64}


def overlap_records():
    return [record(v, month, "2021-01-31" if month=="2020-10" and v=="mtpr" else "2021-01-05")
            for month in ("2020-09", "2020-10") for v in ("mtpr", "swvl1", "swvl2")]


def test_finite_metadata_manifest_has_only_fixed_public_metadata_requests():
    tasks = mod.cfs_metadata_tasks()
    assert len(tasks) == 8 and len({t["url"] for t in tasks}) == 8
    assert sum(t["max_body_bytes"] for t in tasks) == 3932160
    assert all(t["category"] == "metadata" and t["metadata_only"] for t in tasks)
    assert all(t["automatic_retries"] == 0 for t in tasks)
    assert {t["url"].split("/")[2] for t in tasks} == {
        "gdex.ucar.edu", "www.ncei.noaa.gov", "www.cpc.ncep.noaa.gov"}


def test_source_date_precision_and_unspecified_timezone_are_not_invented():
    value = mod.date_interval("2021-01-05")
    assert value["precision"] == "date"
    assert value["lower_utc"] == "2021-01-04T10:00:00+00:00"
    assert value["upper_utc"] == "2021-01-06T11:59:59.999999+00:00"
    utc = mod.date_interval("2021-01-05", timezone_offset_minutes=0)
    assert utc["lower_utc"] == "2021-01-05T00:00:00+00:00"


def test_early_archive_date_passes_copy_screen_but_not_publication_or_edition():
    result = mod.classify_availability(mod.date_interval("2021-01-05"))
    assert result["dated_copy_screen"] == "PASS"
    assert result["availability"] == "UNKNOWN"
    assert "numerical identity" in result["reason"]


def test_late_archive_date_is_unknown_upstream_availability_not_proved_failure():
    result = mod.classify_availability(mod.date_interval("2021-01-31"))
    assert result["dated_copy_screen"] == "UNKNOWN"
    assert result["availability"] == "UNKNOWN"
    publication = mod.classify_availability(mod.date_interval("2021-01-31"), evidence_role="first_publication")
    assert publication["availability"] == "FAIL"


@pytest.mark.parametrize("source,expected", [
    ("2021-01-23T23:59:00Z", "PASS"), ("2021-01-24T00:00:00Z", "FAIL"),
    ("2021-01-23", "UNKNOWN"), ("2019-07-05", "PASS")])
def test_publication_bounds_are_evaluated_per_cutoff(source, expected):
    result = mod.classify_availability(mod.date_interval(source), evidence_role="first_publication")
    assert result["availability"] == expected


def test_availability_can_differ_between_origins_without_rewriting_history():
    window = mod.date_interval("2021-01-31")
    assert mod.classify_availability(window)["dated_copy_screen"] == "UNKNOWN"
    assert mod.classify_availability(window, "2021-02-07T23:59:00Z")["dated_copy_screen"] == "PASS"


@pytest.mark.parametrize("callback", [
    lambda: mod.instant("2021-01-23T23:59:00"),
    lambda: mod.date_interval("2000-02-30"),
    lambda: mod.date_interval("2021-01-01", timezone_offset_minutes=True),
    lambda: mod.date_interval("2021-01-01", timezone_offset_minutes=900),
    lambda: mod.date_interval("2021-01-01T00:00:00Z", timezone_offset_minutes=0),
    lambda: mod.classify_availability(mod.date_interval("2020-01-01"), evidence_role="guess"),
])
def test_ambiguous_or_invalid_scope_fails_explicitly(callback):
    with pytest.raises(ValueError): callback()


def test_september30_needs_october_soil_but_october_precipitation_is_independent():
    rows = overlap_records()
    result = mod.era5_day_evidence(rows, "2020-09-30")
    assert result["dated_copy_screen"] == "PASS"
    assert sum(d["filename"].endswith("2020-10.nc") for d in result["dependencies"]) == 2
    assert all(d["dated_copy_screen"] == "PASS" for d in result["dependencies"])
    result = mod.era5_day_evidence(rows, "2020-10-01")
    assert result["dated_copy_screen"] == "UNKNOWN"
    assert any(d["variable"] == "mtpr" and d["dated_copy_screen"] == "UNKNOWN" for d in result["dependencies"])
    assert all(d["dated_copy_screen"] == "PASS" for d in result["dependencies"] if d["variable"].startswith("swvl"))


def test_candidate_overlap_is_five_conditional_days_not_eligible_values():
    result = mod.derive_candidate_overlap(overlap_records())
    assert result["candidate_day_count"] == 5
    assert result["candidate_days_supported_by_retained_date_screen"] == [f"2020-09-{d}" for d in range(26,31)]
    assert result["eligible_numerical_day_count"] == 0
    assert all(not r["eligible_numerical_comparison"] for r in result["days"])


def test_required_year_boundary_carry_in_cannot_be_dropped():
    rows = [record(v, "1993-01", "2019-07-05") for v in ("mtpr", "swvl1", "swvl2")]
    assert mod.era5_day_evidence(rows,"1993-01-01")["dated_copy_screen"] == "UNKNOWN"
    rows.append(record("mtpr", "1992-12", "2019-07-04"))
    assert mod.era5_day_evidence(rows,"1993-01-01")["dated_copy_screen"] == "PASS"


def test_duplicate_partition_is_unresolved_and_leap_day_is_real_calendar():
    rows = overlap_records()
    rows.append(rows[0].copy())
    assert mod.era5_day_evidence(rows,"2020-09-26")["dated_copy_screen"] == "UNKNOWN"
    leap = [record(v,m,"2019-07-05") for m in ("2000-02","2000-03") for v in ("mtpr","swvl1","swvl2")]
    assert mod.era5_day_evidence(leap,"2000-02-29")["dated_copy_screen"] == "PASS"
    with pytest.raises(ValueError): mod.era5_day_evidence(leap,"1900-02-29")


def capture(body, **changes):
    task = mod.cfs_metadata_tasks()[0]
    result = {"id": task["id"], "url": task["url"], "status": 200,
              "body": body, "sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body)}
    result.update(changes)
    return result


def test_cfs_statements_do_not_prove_original_editions_values_or_coverage():
    body = b'<html><script>proved original edition</script><p>CFSR 1979-2010 soil moisture 0 to 0.1 m. GRIB files retained on HPSS. March 2011 transition. February 2010 conversion incorrectly marked precipitation instantaneous.</p><a href="/datasets/d093000/detailed_metadata/">Details</a></html>'
    result = mod.review_cfs_metadata([capture(body)])
    row = result["sources"][0]
    assert row["metadata_review"] == "REVIEWED_STATEMENTS_ONLY"
    assert row["statements"]["2010_conversion_issue"]
    assert row["statements"]["2011_transition"]
    assert "proved original edition" not in str(row["statements"])
    for key in ("numerical_edition","availability","numerical_integrity","full_history_coverage","scientific_adoption"):
        assert row[key] == "UNKNOWN"
    assert result["model_fits_started"] == 0
    assert result["captured_requests"] == 1 and len(result["not_captured"]) == 7


@pytest.mark.parametrize("change", [{"status":404}, {"truncated":True}, {"complete":False}])
def test_unsuccessful_cfs_metadata_is_not_positive_evidence(change):
    row = mod.review_cfs_metadata([capture(b"Soil 0 to 0.1 m",**change)])["sources"][0]
    assert row["metadata_review"] == "UNRESOLVED"
    assert "statements" not in row


@pytest.mark.parametrize("change", [{"sha256":"0"*64},{"bytes":123},{"url":"https://example.invalid"},{"id":"unplanned"}])
def test_cfs_scope_and_identity_cannot_expand(change):
    with pytest.raises(ValueError): mod.review_cfs_metadata([capture(b"metadata",**change)])


def test_cfs_duplicate_capture_and_oversized_body_rejected():
    row = capture(b"metadata")
    with pytest.raises(ValueError): mod.review_cfs_metadata([row,row])
    with pytest.raises(ValueError): mod.review_cfs_metadata([capture(b"x"*524289)])


def test_registry_is_offline_and_never_upgrades_samples_to_full_history(tmp_path, monkeypatch):
    def forbidden(*args,**kwargs): pytest.fail("Evidence registry must remain offline")
    monkeypatch.setattr(socket,"socket",forbidden)
    era = {"kind":"era5_dated_listing_inventory","records":overlap_records(),
           "summary":{"source_recipe_adopted":False,"expected_month_variable_pairs":999,"dated_listing_coverage_complete":True}}
    nldas = {"kind":"bounded_original_nldas_archive_recovery","source_recipe_adopted":False,
             "native_fora_samples_recovered":2,"native_noah_samples_recovered":0,"hydrological_fits_started":0}
    a,b = tmp_path/"era.json",tmp_path/"nldas.json"
    a.write_text(json.dumps(era)); b.write_text(json.dumps(nldas))
    result = mod.build_registry(a,b)
    assert result["older_nldas_policy"] == "recovered_original_numerical_editions_only"
    assert result["candidates"]["NLDAS"]["qualified_fora_samples"] == 2
    assert result["candidates"]["NLDAS"]["full_history_coverage"] == "UNKNOWN"
    assert result["candidates"]["ERA5"]["metadata_month_variable_pairs"] == 999
    assert result["candidates"]["ERA5"]["numerical_edition"] == "UNKNOWN"
    assert not result["new_model_input_release_complete"] and not result["source_recipe_adopted"]
    assert "Eligible numerical comparisons: zero" in mod.render_markdown(result)
    nldas["hydrological_fits_started"] = False
    b.write_text(json.dumps(nldas))
    with pytest.raises(ValueError): mod.build_registry(a,b)
