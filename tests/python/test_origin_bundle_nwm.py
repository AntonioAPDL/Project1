"""Small independent controls for date bins, transforms and archive handling."""
from __future__ import annotations

import csv
import importlib.util
import math
import pickle
from datetime import date
from pathlib import Path

import pytest

MODULE = Path(__file__).resolve().parents[2] / "scripts/origin_bundle_nwm.py"
spec = importlib.util.spec_from_file_location("origin_bundle_nwm", MODULE)
nwm = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(nwm)


def archive(tmp_path, *, hour=12, step=1, missing=None):
    values = {}
    for member in range(1, 8):
        for lead in range(step, 241, step):
            if (member, lead) == missing:
                continue
            key = f"nwm.20220101/medium_range_mem{member}/nwm.t{hour:02d}z.medium_range.channel_rt_{member}.f{lead:03d}.conus.nc"
            values[key] = float(member + lead / 10)
    path = tmp_path / "points.pkl"
    path.write_bytes(pickle.dumps(values, protocol=4))
    return path, values


def run(tmp_path, source, *, policy="reference_date_only", references=None, output="result"):
    return nwm.extract_archive(source, [date(2022, 1, 1)], tmp_path / output,
                               expected_sha256=nwm.sha256(source), time_policy=policy,
                               references=references)


def first_value(path):
    with path.open(newline="") as handle:
        return float(next(csv.DictReader(handle))["member_01"])


@pytest.mark.parametrize("step", [1, 3])
def test_reference_and_source_hour_are_distinct_and_complete(tmp_path, step):
    source, _ = archive(tmp_path, step=step)
    legacy = run(tmp_path, source, output="legacy")
    canonical = run(tmp_path, source, policy="source_utc", output="canonical")
    actual_legacy = first_value(tmp_path / "legacy/origin=2022-01-01/nws_members.csv")
    actual_canonical = first_value(tmp_path / "canonical/origin=2022-01-01/nws_members.csv")
    # Reference date-only bins: leads 24..47; actual 12UTC bins: 12..35.
    expected_legacy = math.expm1(sum(math.log1p(1 + lead / 10)
                                    for lead in range(24, 48, step)) / (24 // step))
    expected_canonical = math.expm1(sum(math.log1p(1 + lead / 10)
                                       for lead in range(12, 36, step)) / (24 // step))
    assert actual_legacy == pytest.approx(expected_legacy, abs=1e-12)
    assert actual_canonical == pytest.approx(expected_canonical, abs=1e-12)
    assert legacy["origins"]["2022-01-01"]["source_issue_hours_utc"] == [12]
    assert legacy["origins"]["2022-01-01"]["effective_issue_hours_utc"] == [0]
    assert canonical["origins"]["2022-01-01"]["effective_issue_hours_utc"] == [12]
    assert legacy["origins"]["2022-01-01"]["daily_bin_counts"] == [24 // step]


def test_hash_mismatch_refuses_before_output(tmp_path):
    source, _ = archive(tmp_path)
    with pytest.raises(ValueError, match="SHA-256 differs"):
        nwm.extract_archive(source, [date(2022, 1, 1)], tmp_path / "result",
                            expected_sha256="0" * 64)
    assert not (tmp_path / "result").exists()


def test_missing_subdaily_point_refuses_complete_matrix(tmp_path):
    source, _ = archive(tmp_path, missing=(2, 40))
    with pytest.raises(ValueError, match="Incomplete/unsupported daily bin"):
        run(tmp_path, source, policy="source_utc")
    assert not (tmp_path / "result").exists()


def test_existing_output_not_overwritten(tmp_path):
    source, _ = archive(tmp_path)
    (tmp_path / "result").mkdir()
    keep = tmp_path / "result/keep.txt"
    keep.write_text("preserve")
    with pytest.raises(FileExistsError):
        run(tmp_path, source)
    assert keep.read_text() == "preserve"


def test_unsafe_pickle_never_executes(tmp_path):
    marker = tmp_path / "should_not_exist"

    class Unsafe:
        def __reduce__(self):
            return eval, (f"__import__('pathlib').Path({str(marker)!r}).touch()",)

    source = tmp_path / "unsafe.pkl"
    source.write_bytes(pickle.dumps({"x": Unsafe()}, protocol=4))
    with pytest.raises(ValueError):
        list(nwm.iter_scalar_dictionary(source))
    assert not marker.exists()


def test_native_dictionary_parser_accepts_small_single_pair(tmp_path):
    path = tmp_path / "native.pkl"
    path.write_bytes(pickle.dumps({"x": 1.5}, protocol=4))
    assert list(nwm.iter_scalar_dictionary(path)) == [("x", 1.5)]


def test_trailing_archive_data_refused(tmp_path):
    path = tmp_path / "native.pkl"
    path.write_bytes(pickle.dumps({"x": 1.5}, protocol=4) + b"untrusted")
    with pytest.raises(ValueError, match="Trailing data"):
        list(nwm.iter_scalar_dictionary(path))


def test_reference_replay_is_numerical_and_hash_bound(tmp_path):
    source, _ = archive(tmp_path)
    run(tmp_path, source, output="reference")
    reference = tmp_path / "reference/origin=2022-01-01/nws_members.csv"
    result = run(tmp_path, source, references={"2022-01-01": reference}, output="replay")
    comparison = result["origins"]["2022-01-01"]["reference_comparison"]
    assert comparison["passed"] is True
    assert comparison["cells"] == 56
    assert comparison["max_abs_difference_cms"] == 0
    assert comparison["sha256"] == nwm.sha256(reference)


def test_origin_csv_and_duplicates(tmp_path):
    origin_file = tmp_path / "origins.csv"
    origin_file.write_text("origin,role\n2022-01-01,validation\n2021-01-01,development\n")
    assert nwm.read_origins(origin_file) == [date(2021, 1, 1), date(2022, 1, 1)]
    origin_file.write_text("origin\n2022-01-01\n2022-01-01\n")
    with pytest.raises(ValueError, match="unique"):
        nwm.read_origins(origin_file)


@pytest.mark.parametrize("value", [float("nan"), float("inf"), -1.0])
def test_bad_selected_values_refused(tmp_path, value):
    source, values = archive(tmp_path)
    values[next(iter(values))] = value
    source.write_bytes(pickle.dumps(values, protocol=4))
    with pytest.raises(ValueError, match="Invalid selected"):
        run(tmp_path, source)


def test_byte_bound_checked(tmp_path):
    source, _ = archive(tmp_path)
    with pytest.raises(ValueError, match="byte bound"):
        nwm.extract_archive(source, [date(2022, 1, 1)], tmp_path / "result",
                            expected_sha256=nwm.sha256(source), max_archive_bytes=1)


def test_legacy_partial_last_day_is_explicit_not_silently_repaired(tmp_path):
    source, values = archive(tmp_path)
    values = {key: value for key, value in values.items()
              if int(key.rsplit(".f", 1)[1][:3]) <= 204}
    source.write_bytes(pickle.dumps(values, protocol=4))
    result = run(tmp_path, source)
    assert result["origins"]["2022-01-01"]["all_daily_bins_complete"] is False
    assert result["origins"]["2022-01-01"]["daily_bin_counts"] == [13, 24]
    canonical = run(tmp_path, source, policy="source_utc", output="canonical")
    assert canonical["origins"]["2022-01-01"]["all_daily_bins_complete"] is True


def test_exact_previous_issue_history_and_explicit_missing_dates(tmp_path):
    source, _ = archive(tmp_path)
    result = nwm.extract_archive(source, [date(2022, 1, 1)], tmp_path / "result",
                                 expected_sha256=nwm.sha256(source), time_policy="source_utc",
                                 history_start=date(2022, 1, 2), history_end=date(2022, 1, 3))
    with (tmp_path / "result/shared_synthetic_daily.csv").open(newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert rows[0]["issue_date"] == "2022-01-01"
    assert rows[0]["forecast_version"] == "2.1"
    assert rows[0]["status"] == "complete"
    expected = math.expm1(sum(math.log1p(member + lead / 10)
                             for member in range(1, 8) for lead in range(12, 36)) / (7 * 24))
    assert float(rows[0]["discharge_cms"]) == pytest.approx(expected, abs=1e-12)
    assert rows[1]["issue_date"] == "2022-01-02"
    assert rows[1]["status"] == "missing_or_incomplete_native_bins"
    assert rows[1]["discharge_cms"] == ""
    assert result["synthetic_history"]["incomplete_dates"] == ["2022-01-03"]


def test_history_rejects_date_only_timing(tmp_path):
    source, _ = archive(tmp_path)
    with pytest.raises(ValueError, match="requires source_utc"):
        nwm.extract_archive(source, [date(2022, 1, 1)], tmp_path / "result",
                            expected_sha256=nwm.sha256(source), history_start=date(2022, 1, 2),
                            history_end=date(2022, 1, 2))


def test_operational_version_transitions():
    assert nwm.forecast_version(date(2019, 6, 18)) == "1.2"
    assert nwm.forecast_version(date(2019, 6, 19)) == "2.0"
    assert nwm.forecast_version(date(2021, 4, 19)) == "2.0"
    assert nwm.forecast_version(date(2021, 4, 20)) == "2.1"


def test_historical_double_log_transform_only_for_reference_replay(tmp_path):
    source, _ = archive(tmp_path)
    result = nwm.extract_archive(source, [date(2022, 1, 1)], tmp_path / "legacy",
                                 expected_sha256=nwm.sha256(source),
                                 aggregation_scale="reference_log_log1p_cms")
    actual = first_value(tmp_path / "legacy/origin=2022-01-01/nws_members.csv")
    expected = math.expm1(math.exp(sum(math.log(math.log1p(1 + lead / 10))
                                      for lead in range(24, 48)) / 24))
    assert actual == pytest.approx(expected, abs=1e-12)
    assert result["contract"]["historical_double_log_replay_only"] is True
    with pytest.raises(ValueError, match="only for reference_date_only replay"):
        nwm.extract_archive(source, [date(2022, 1, 1)], tmp_path / "forbidden",
                            expected_sha256=nwm.sha256(source), time_policy="source_utc",
                            aggregation_scale="reference_log_log1p_cms")


def test_raw_arithmetic_primary_and_log_mean_alternative(tmp_path):
    source, _ = archive(tmp_path)
    result = nwm.extract_archive(source, [date(2022, 1, 1)], tmp_path / "raw",
                                 expected_sha256=nwm.sha256(source), time_policy="source_utc",
                                 aggregation_scale="raw_cms", history_start=date(2022, 1, 2),
                                 history_end=date(2022, 1, 2))
    primary = first_value(tmp_path / "raw/origin=2022-01-01/nws_members.csv")
    arithmetic = first_value(tmp_path / "raw/origin=2022-01-01/nws_members_arithmetic.csv")
    log_mean = first_value(tmp_path / "raw/origin=2022-01-01/nws_members_log1p.csv")
    assert primary == arithmetic == pytest.approx(sum(1 + lead / 10 for lead in range(12, 36)) / 24)
    assert log_mean < primary
    with (tmp_path / "raw/shared_synthetic_daily.csv").open(newline="") as handle:
        row = next(csv.DictReader(handle))
    assert float(row["discharge_cms"]) == pytest.approx(sum(member + lead / 10 for member in range(1, 8)
                                                           for lead in range(12, 36)) / (7 * 24))
    assert row["discharge_cms"] == row["discharge_arithmetic_mean_cms"]
    assert result["synthetic_history"]["aggregation_scale"] == "raw_cms"


def test_two_day_history_exception_requires_explicit_allowlist(tmp_path):
    values = {}
    for lead in range(3, 241, 3):
        key = f"nwm.20190309/medium_range/nwm.t00z.medium_range.channel_rt.f{lead:03d}.conus.nc"
        values[key] = float(lead)
    # Retain an ordinary complete seven-member origin for the forecast matrix.
    source, forecast = archive(tmp_path)
    forecast.update(values)
    source.write_bytes(pickle.dumps(forecast, protocol=4))
    common = {"expected_sha256": nwm.sha256(source), "time_policy": "source_utc",
              "aggregation_scale": "raw_cms", "history_start": date(2019, 3, 11), "history_end": date(2019, 3, 11)}
    no_exception = nwm.extract_archive(source, [date(2022, 1, 1)], tmp_path / "without", **common)
    approved = nwm.extract_archive(source, [date(2022, 1, 1)], tmp_path / "with",
                                   allow_20190311_two_day_exception=True, **common)
    with (tmp_path / "with/shared_synthetic_daily.csv").open(newline="") as handle:
        row = next(csv.DictReader(handle))
    assert no_exception["synthetic_history"]["complete_rows"] == 0
    assert approved["synthetic_history"]["complete_rows"] == 1
    assert row["issue_date"] == "2019-03-09"
    assert row["issue_lead_days"] == "2"
    assert row["source_id"] == "nwm_forecast_daily_two_day_exception_v1.2"
    assert float(row["discharge_cms"]) == pytest.approx(sum(range(48, 72, 3)) / 8)


def test_remote_supplement_is_hashed_and_aligned_by_actual_valid_hour(tmp_path):
    source, values = archive(tmp_path, missing=(2, 12))
    supplement = tmp_path / "supplement.csv"
    key = "nwm.20220101/medium_range_mem2/nwm.t00z.medium_range.channel_rt_2.f024.conus.nc"
    supplement.write_text(f"key,value_cms,source_url\n{key},3.2,https://storage.googleapis.com/national-water-model/{key}\n")
    result = nwm.extract_archive(source, [date(2022, 1, 1)], tmp_path / "result",
                                 expected_sha256=nwm.sha256(source), time_policy="source_utc",
                                 aggregation_scale="raw_cms", history_start=date(2022, 1, 2),
                                 history_end=date(2022, 1, 2), supplement_points=supplement,
                                 supplement_sha256=nwm.sha256(supplement))
    assert result["origins"]["2022-01-01"]["all_daily_bins_complete"] is True
    assert result["synthetic_history"]["complete_rows"] == 1
    assert result["supplemental_points"]["rows"] == 1


@pytest.mark.parametrize("entries,message", [
    ({"2020-03-18": {"issue_date": "2020-03-13", "cycle_hour_utc": 6}}, "Unknown"),
    ({"2020-03-15": {"issue_date": "2020-03-15", "cycle_hour_utc": 6}}, "must precede"),
    ({"2020-03-15": {"issue_date": "2020-03-16", "cycle_hour_utc": 6}}, "must precede"),
    ({"2020-03-15": {"issue_date": "2020-03-13", "cycle_hour_utc": 12}}, "audited issue/cycle"),
    ({"2020-03-15": {"issue_date": "2020-03-13", "cycle_hour_utc": 6, "approval_status": "pending"}}, "explicit approval"),
])
def test_exception_ledger_refuses_unknown_future_changed_or_pending(entries, message):
    with pytest.raises(ValueError, match=message):
        nwm.validate_history_exceptions(entries, date(2019, 1, 1), date(2022, 12, 25))


def test_exception_ledger_has_explicit_calendar_leads():
    entries = {target: {"issue_date": "2020-03-13", "cycle_hour_utc": 6,
                        "approval_status": "approved", "approval_reference": "synthetic test authorization"}
               for target in ("2020-03-15", "2020-03-16", "2020-03-17")}
    checked = nwm.validate_history_exceptions(entries, date(2019, 1, 1), date(2022, 12, 25))
    assert [item["issue_lead_days"] for item in checked.values()] == [2, 3, 4]
    assert nwm.validate_history_exceptions({"schema_version": 1, "exceptions": entries},
                                           date(2019, 1, 1), date(2022, 12, 25)) == checked
