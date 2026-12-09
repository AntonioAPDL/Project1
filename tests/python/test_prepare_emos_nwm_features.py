"""Independent arithmetic, source alignment and fail-closed archive controls."""
import csv
from datetime import date
import importlib.util
import math
from pathlib import Path
import pickle
import sys

import pytest

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
sys.path.insert(0, str(SCRIPTS))
spec = importlib.util.spec_from_file_location("prepare_emos_nwm_features", SCRIPTS / "prepare_emos_nwm_features.py")
builder = importlib.util.module_from_spec(spec)
spec.loader.exec_module(builder)


def archive(tmp_path, *, step=1, missing=None, extra=None, value=None):
    data = {}
    for member in range(1, 8):
        for lead in range(step, (241 if member == 1 else 205), step):
            if (member, lead) == missing:
                continue
            key = f"nwm.20220101/medium_range_mem{member}/nwm.t12z.medium_range.channel_rt_{member}.f{lead:03d}.conus.nc"
            data[key] = float(member + lead / 100) if value is None else value
    if extra:
        key = next(iter(data))
        data[key.replace("channel_rt_1", "alternate_1")] = data[key]
    source = tmp_path / "native.pkl"
    source.write_bytes(pickle.dumps(data, protocol=4))
    return source


def run(tmp_path, source, *, policy="source_utc", scale="raw_cms", partial=False, output="output", **kwargs):
    return builder.prepare(source, tmp_path / output, cutoffs=[date(2022, 1, 1)],
        expected_sha256=builder.nwm.sha256(source), time_policy=policy,
        aggregation_scale=scale, allow_reference_partial_day8=partial,
        training_days=1, disk_reserve=0, **kwargs)


def rows(path):
    return list(csv.DictReader(path.open()))


@pytest.mark.parametrize("step", [1, 3])
def test_actual_source_daily_mean_and_transformed_sample_variance(tmp_path, step):
    source = archive(tmp_path, step=step)
    result = run(tmp_path, source)
    member = next(x for x in rows(tmp_path / "output/nwm_members_daily.csv")
                  if x["origin_date"] == "2022-01-01" and x["lead_day"] == "1")
    expected = [m + sum(range(12, 36, step)) / len(range(12, 36, step)) / 100 for m in range(1, 8)]
    assert float(member["member_01"]) == pytest.approx(expected[0])
    feature = next(x for x in rows(tmp_path / "output/nwm_features.csv")
                   if x["issue_date"] == "2022-01-01" and x["lead_day"] == "1")
    z = [math.log1p(v) for v in expected]
    mean = sum(z) / 7
    assert float(feature["ensemble_mean"]) == pytest.approx(mean)
    assert float(feature["ensemble_variance"]) == pytest.approx(sum((v - mean)**2 for v in z) / 6)
    assert feature["product_family"] == "NWM-2.1"
    assert result["all_eight_leads_eligible_origins"] == 1
    assert result["model_fits_started"] == 0
    assert result["absent_issues"] == ["2021-12-31"]


@pytest.mark.parametrize("step,count", [(1, 13), (3, 5)])
def test_historical_replay_matches_declared_partial_day8_only(tmp_path, step, count):
    source = archive(tmp_path, step=step)
    result = run(tmp_path, source, policy="reference_date_only", scale="reference_log_log1p_cms", partial=True)
    day = next(x for x in rows(tmp_path / "output/nwm_members_daily.csv")
               if x["origin_date"] == "2022-01-01" and x["lead_day"] == "8")
    expected = math.expm1(math.exp(sum(math.log(math.log1p(2 + lead / 100)) for lead in range(192, 205, step)) / count))
    assert float(day["member_02"]) == pytest.approx(expected)
    assert day["complete_calendar_day"] == "False"
    assert day["legacy_partial_day8"] == "True"
    assert day["eligible_declared_support"] == "True"
    assert result["all_eight_leads_eligible_origins"] == 1


def test_partial_flag_does_not_approve_an_unexpected_hole(tmp_path):
    source = archive(tmp_path, missing=(2, 200))
    result = run(tmp_path, source, policy="reference_date_only", scale="reference_log_log1p_cms", partial=True)
    day = [x for x in rows(tmp_path / "output/nwm_features.csv") if x["issue_date"] == "2022-01-01" and x["lead_day"] == "8"][0]
    assert day["eligible_declared_support"] == "False"
    assert day["ensemble_mean"] == ""
    assert result["all_eight_leads_eligible_origins"] == 0


def test_strict_source_missing_native_hour_is_ineligible(tmp_path):
    source = archive(tmp_path, missing=(3, 40))
    result = run(tmp_path, source)
    assert result["eligible_origin_lead_rows"] == 7
    assert result["all_eight_leads_eligible_origins"] == 0


@pytest.mark.parametrize("policy,scale", [("source_utc", "raw_cms"), ("reference_date_only", "raw_cms")])
def test_partial_bins_require_exact_registered_legacy_policy(tmp_path, policy, scale):
    source = archive(tmp_path)
    with pytest.raises(ValueError, match="registered historical"):
        run(tmp_path, source, policy=policy, scale=scale, partial=True)
    assert not (tmp_path / "output").exists()


def test_duplicate_native_identity_refused(tmp_path):
    source = archive(tmp_path, extra=True)
    with pytest.raises(ValueError, match="Duplicate selected native"):
        run(tmp_path, source)
    assert not (tmp_path / "output").exists()


@pytest.mark.parametrize("v", [-1.0, float("nan"), float("inf")])
def test_invalid_selected_flow_refused(tmp_path, v):
    source = archive(tmp_path, value=v)
    with pytest.raises(ValueError, match="finite and nonnegative"):
        run(tmp_path, source)
    assert not (tmp_path / "output").exists()


def test_unsafe_source_is_never_executed(tmp_path):
    marker = tmp_path / "executed"
    class Unsafe:
        def __reduce__(self):
            return eval, (f"__import__('pathlib').Path({str(marker)!r}).touch()",)
    source = tmp_path / "unsafe.pkl"
    source.write_bytes(pickle.dumps({"unsafe": Unsafe()}, protocol=4))
    with pytest.raises(ValueError):
        run(tmp_path, source)
    assert not marker.exists()
    assert not (tmp_path / "output").exists()


def test_output_preserved_and_hash_mismatch_refused(tmp_path):
    source = archive(tmp_path)
    run(tmp_path, source)
    manifest = (tmp_path / "output/manifest.json").read_bytes()
    with pytest.raises(FileExistsError):
        run(tmp_path, source)
    assert (tmp_path / "output/manifest.json").read_bytes() == manifest
    with pytest.raises(ValueError, match="SHA-256 differs"):
        builder.prepare(source, tmp_path / "bad_hash", cutoffs=[date(2022, 1, 1)],
            expected_sha256="0" * 64, time_policy="source_utc", aggregation_scale="raw_cms", disk_reserve=0)
    assert not (tmp_path / "bad_hash").exists()


def test_issue_union_preserves_365_day_lookback_and_deduplicates():
    issues = builder.issue_windows([date(2022, 1, 1), date(2022, 1, 2)])
    assert len(issues) == 367
    assert issues[0] == date(2021, 1, 1)
    assert issues[-1] == date(2022, 1, 2)
    with pytest.raises(ValueError, match="unique cutoffs"):
        builder.issue_windows([date(2022, 1, 1), date(2022, 1, 1)])
