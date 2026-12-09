"""Evidence can qualify a cohort without converting catalogue dates into proof."""
import hashlib
import importlib.util
import json
from pathlib import Path
import socket

import pytest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("cfs_edition", ROOT / "scripts/cfs_historical_edition_assessment.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
CUTOFF = "2021-01-23T23:59:00Z"


def candidate(**changes):
    result = {"id": "early_soil", "collection": "d093001", "variable": "soilm1",
              "valid_time_utc": "1993-01-01T06:00:00Z",
              "reported_parent_modification_utc": "2010-07-04T11:16:43Z",
              "numerical_edition_id": "provider_201007_cohort"}
    result.update(changes)
    return result


def release(**changes):
    result = {"kind": "provider_cohort_release_statement", "source_id": "provider_notice",
              "collection": "d093001", "variables": ["soilm1"],
              "valid_start_utc": "1993-01-01T00:00:00Z", "valid_end_utc": "1993-12-31T23:59:59Z",
              "numerical_edition_id": "provider_201007_cohort",
              "statement_anchor": "edition 201007 released unchanged",
              "statement_explicitly_binds_candidate_edition": True,
              "available_no_later_than_utc": "2010-07-31T23:59:59Z"}
    result.update(changes)
    return result


SOURCES = {"provider_notice": {"text": "edition 201007 released unchanged"}}


@pytest.mark.parametrize("modification", ["2010-07-04T11:16:43Z", "2026-01-01T00:00:00Z", None])
def test_old_or_recent_catalogue_mtime_never_establishes_historical_edition(modification):
    result = mod.assess_historical_availability(candidate(reported_parent_modification_utc=modification), CUTOFF, SOURCES)
    assert result["publication_bound"] == result["numerical_edition"] == mod.UNKNOWN
    assert result["parent_modification_precedes_cutoff"] == (modification is not None and modification.startswith("2010"))


def test_explicit_provider_cohort_statement_suffices_without_daily_historical_checksums():
    result = mod.assess_historical_availability(candidate(historical_release_evidence=[release()]), CUTOFF, SOURCES)
    assert result["publication_bound"] == result["numerical_edition"] == mod.PASS


def test_known_postcutoff_edition_fails_availability_even_for_1993_values():
    evidence = release(available_no_later_than_utc="2022-01-01T00:00:00Z")
    result = mod.assess_historical_availability(candidate(historical_release_evidence=[evidence]), CUTOFF, SOURCES)
    assert result["numerical_edition"] == mod.PASS and result["publication_bound"] == mod.FAIL


@pytest.mark.parametrize("changes", [
    {"kind": "parent_modification"}, {"kind": "collection_DOI_issuance"},
    {"numerical_edition_id": "different_edition"}, {"collection": "d094001"},
    {"variables": ["prate"]}, {"statement_explicitly_binds_candidate_edition": False},
    {"valid_start_utc": "1994-01-01T00:00:00Z", "valid_end_utc": "1994-12-31T23:59:59Z"},
])
def test_scope_or_edition_mismatch_cannot_close_availability(changes):
    result = mod.assess_historical_availability(candidate(historical_release_evidence=[release(**changes)]), CUTOFF, SOURCES)
    assert result["publication_bound"] == result["numerical_edition"] == mod.UNKNOWN


@pytest.mark.parametrize("changes", [
    {"statement_anchor": "statement absent from retained body"},
    {"statement_anchor": ""}, {"source_id": "missing_notice"},
    {"available_no_later_than_utc": "1992-12-31T23:59:59Z"},
    {"valid_start_utc": "1994-01-01T00:00:00Z"},
    {"available_no_later_than_utc": "2010-07-31T23:59:59"},
])
def test_invalid_release_statement_or_time_raises(changes):
    with pytest.raises(ValueError):
        mod.assess_historical_availability(candidate(historical_release_evidence=[release(**changes)]), CUTOFF, SOURCES)


@pytest.mark.parametrize("collection,valid,cohort", [
    ("d093001", "2010-12-31T23:00:00Z", "CFSR_selected_hourly_pre2011"),
    ("d094001", "2011-01-01T00:00:00Z", "CFSv2_continuation_before_operational_handoff"),
    ("d094001", "2011-03-30T11:59:59Z", "CFSv2_continuation_before_operational_handoff"),
    ("d094001", "2011-03-30T12:00:00Z", "CFSv2_operational_continuation"),
])
def test_january_archive_boundary_does_not_move_to_march_operational_handoff(collection, valid, cohort):
    result = mod.cohort_assignment(collection, valid)
    assert result == {"status": mod.PASS, "cohort": cohort}


@pytest.mark.parametrize("collection,valid", [
    ("d093001", "2011-01-01T06:00:00Z"), ("d094001", "2010-12-31T23:00:00Z"),
    ("unknown", "1993-01-01T00:00:00Z")])
def test_wrong_collection_date_is_failed_not_relabelled(collection, valid):
    assert mod.cohort_assignment(collection, valid)["status"] == mod.FAIL


def soil_headers():
    return {"centre": 7, "discipline": 2, "parameterCategory": 0, "parameterNumber": 192,
            "topLevel": 0.0, "bottomLevel": 0.1, "stepType": "instant", "units": "Proportion",
            "generatingProcessIdentifier": 82}


def prate_headers():
    return {"centre": 7, "discipline": 0, "parameterCategory": 1, "parameterNumber": 7,
            "typeOfFirstFixedSurface": 1, "units": "kg m**-2 s**-1",
            "stepType": "avg", "startStep": 0, "endStep": 6}


@pytest.mark.parametrize("changes", [{"parameterCategory": 3}, {"bottomLevel": 0.4},
                                      {"units": "kg m-2"}, {"stepType": "avg"}, {"centre": 8}])
def test_wrong_liquid_field_layer_units_operator_or_centre_fails(changes):
    headers = soil_headers(); headers.update(changes)
    assert mod.assess_native_field(candidate(native_headers=headers))["status"] == mod.FAIL


def test_native_process82_is_retained_without_being_promoted_to_unique_software_version():
    result = mod.assess_native_field(candidate(native_headers=soil_headers()))
    assert result["status"] == mod.PASS and result["process_identifier"] == 82
    assert not result["process_identifier_is_unique_software_version"]


@pytest.mark.parametrize("changes", [{"stepType": "instant"}, {"startStep": 6},
                                      {"endStep": -1}, {"endStep": True}, {"endStep": float("inf")},
                                      {"parameterNumber": 8}, {"units": "kg m-2"}])
def test_instant_or_broken_precipitation_interval_cannot_pass_2010_correction_semantics(changes):
    headers = prate_headers(); headers.update(changes)
    assert mod.assess_native_field(candidate(variable="prate", native_headers=headers))["status"] == mod.FAIL


def test_corrected_average_sample_does_not_claim_whole_cohort_was_corrected():
    result = mod.assess_native_field(candidate(variable="prate", native_headers=prate_headers()))
    assert result["status"] == mod.PASS and result["correction_semantics_verified_at_sample_only"]


def fixture_manifest(tmp_path):
    text = tmp_path / "notice.html"; text.write_text("<p>PRATE is averaged</p><script>fake approval</script>")
    source = dict(mod.identity(text), id="notice", format="html")
    return {"kind": "cfs_historical_edition_evidence_manifest", "schema_version": 1,
            "earliest_cutoff_utc": CUTOFF, "sources": [source],
            "documentary_claims": [{"id": "time", "claim": "Producer specifies average",
                "scope": "product", "selections": [{"source_id": "notice", "anchor": "PRATE is averaged"}]}],
            "candidate_records": [candidate()]}


def test_assessment_is_offline_and_does_not_adopt_source(monkeypatch, tmp_path):
    monkeypatch.setattr(socket, "socket", lambda *a, **k: pytest.fail("Network operation forbidden"))
    result = mod.assess(fixture_manifest(tmp_path), tmp_path)
    assert result["gates"]["documentary_anchor_integrity"] == mod.PASS
    assert result["gates"]["historical_candidate_editions"] == mod.UNKNOWN
    assert not result["source_recipe_adopted"] and not result["full_history_preparation_launched"]
    assert result["network_requests"] == result["model_fits_started"] == 0


def test_changed_body_rejected_before_assessment(tmp_path):
    manifest = fixture_manifest(tmp_path)
    Path(manifest["sources"][0]["path"]).write_text("changed")
    with pytest.raises(ValueError, match="identity differs"):
        mod.assess(manifest, tmp_path)


def test_script_text_is_not_documentary_evidence(tmp_path):
    manifest = fixture_manifest(tmp_path)
    manifest["documentary_claims"][0]["selections"][0]["anchor"] = "fake approval"
    result = mod.assess(manifest, tmp_path)
    assert result["gates"]["documentary_anchor_integrity"] == mod.FAIL
    assert result["edition_scope_status"] == mod.FAIL


def test_claim_unknown_source_or_empty_anchor_is_rejected(tmp_path):
    for selection in ({"source_id": "missing", "anchor": "x"}, {"source_id": "notice", "anchor": ""}):
        manifest = fixture_manifest(tmp_path)
        manifest["documentary_claims"][0]["selections"] = [selection]
        with pytest.raises(ValueError):
            mod.assess(manifest, tmp_path)


def test_unbound_native_header_does_not_pass_by_manual_copy(tmp_path):
    manifest = fixture_manifest(tmp_path)
    manifest["candidate_records"][0]["native_headers"] = soil_headers()
    with pytest.raises(ValueError, match="Unbound native"):
        mod.assess(manifest, tmp_path)


@pytest.mark.parametrize("body", ['{"x":1,"x":2}', '{"x":NaN}', '{"x":Infinity}'])
def test_duplicate_or_nonfinite_json_rejected(tmp_path, body):
    path = tmp_path / "bad.json"; path.write_text(body)
    with pytest.raises(ValueError):
        mod.read_json(path)


def test_empty_candidate_scope_remains_unknown(tmp_path):
    manifest = fixture_manifest(tmp_path); manifest["candidate_records"] = []
    result = mod.assess(manifest, tmp_path)
    assert result["edition_scope_status"] == mod.UNKNOWN


def test_timezone_conversion_does_not_move_issue_deadline():
    assert mod.time_utc("2021-01-23T15:59:00-08:00") == mod.time_utc(CUTOFF)


def bound_manifest(tmp_path):
    """A retained-observation fixture; this does not pretend to decode GRIB."""
    manifest = fixture_manifest(tmp_path)
    payload = tmp_path / "subset.grb2"
    payload.write_bytes(b"prefix" + b"fixture message" + b"suffix")
    observation = {"headers": soil_headers(), "time": {"valid_utc": "1993-01-01T06:00:00Z"}}
    native_record = {"observation": observation, "file": mod.identity(payload),
                     "byte_offset": 6, "message_bytes": 15,
                     "message_sha256": hashlib.sha256(b"fixture message").hexdigest()}
    record_path = tmp_path / "observations.json"
    record_path.write_text(json.dumps({"records": [native_record]}))
    manifest["sources"].append(dict(mod.identity(record_path), id="native", format="json"))
    manifest["candidate_records"][0].update(
        native_headers=soil_headers(), native_payload=mod.identity(payload),
        native_observation_binding={"source_id": "native", "json_pointer": "/records/0/observation"})
    return manifest


def test_bound_native_message_range_passes_without_hashing_entire_container_as_one_message(tmp_path):
    result = mod.assess(bound_manifest(tmp_path), tmp_path)
    assert result["gates"]["native_field_semantics"] == mod.PASS
    assert result["candidate_records"][0]["edition_qualification"] == mod.UNKNOWN


@pytest.mark.parametrize("tamper", ["headers", "valid_time", "payload_identity", "source_pointer"])
def test_native_metadata_or_payload_substitution_is_rejected(tmp_path, tamper):
    manifest = bound_manifest(tmp_path)
    record = manifest["candidate_records"][0]
    if tamper == "headers":
        record["native_headers"]["bottomLevel"] = 0.4
    elif tamper == "valid_time":
        record["valid_time_utc"] = "1993-01-01T12:00:00Z"
    elif tamper == "payload_identity":
        another = tmp_path / "other.grb2"; another.write_bytes(b"prefixfixture messagesuffix")
        record["native_payload"] = mod.identity(another)
    else:
        record["native_observation_binding"]["json_pointer"] = "records/0/observation"
    with pytest.raises(ValueError):
        mod.assess(manifest, tmp_path)


@pytest.mark.parametrize("change", [{"byte_offset": -1}, {"message_bytes": 1000},
                                    {"message_sha256": "0" * 64}])
def test_bound_native_bad_range_or_digest_is_rejected(tmp_path, change):
    manifest = bound_manifest(tmp_path)
    source = manifest["sources"][-1]; path = Path(source["path"])
    value = json.loads(path.read_text()); value["records"][0].update(change)
    path.write_text(json.dumps(value)); source.update(mod.identity(path))
    with pytest.raises(ValueError):
        mod.assess(manifest, tmp_path)


@pytest.mark.parametrize("change", [
    {"charged_bytes": 1}, {"observed_bytes": 1},
    {"limits": {"requests": 12, "source_body_bytes": 100, "workers": 2, "automatic_retries": 0}},
    {"limits": {"requests": 12, "source_body_bytes": 100, "workers": 1, "automatic_retries": 1}},
    {"attempts": [{"status": "inflight"}]},
])
def test_incomplete_or_inconsistent_document_capture_ledger_is_rejected(tmp_path, change):
    manifest = fixture_manifest(tmp_path)
    ledger = {"limits": {"requests": 12, "source_body_bytes": 100, "workers": 1, "automatic_retries": 0},
              "attempts": [], "charged_bytes": 0, "observed_bytes": 0}
    ledger.update(change)
    path = tmp_path / "ledger.json"; path.write_text(json.dumps(ledger))
    manifest["capture_ledger"] = mod.identity(path)
    with pytest.raises(ValueError):
        mod.assess(manifest, tmp_path)
