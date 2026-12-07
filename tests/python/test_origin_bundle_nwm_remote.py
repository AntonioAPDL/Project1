"""Offline HTTP range and NetCDF scale controls; never contacts the network."""
from __future__ import annotations

import importlib.util
import io
import json
import pickle
import sys
from datetime import date
from pathlib import Path

import h5py
import numpy as np
import pytest

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import origin_bundle_nwm_remote as remote


class Response:
    def __init__(self, data=b"", *, status=206, headers=None):
        self.status_code, self.headers, self.raw = status, headers or {}, io.BytesIO(data)

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(self.status_code)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return None


class Session:
    def __init__(self, data, *, status=206, bad_range=False, missing=False):
        self.data, self.status, self.bad_range, self.missing = data, status, bad_range, missing
        self.requests = []

    def head(self, url, **kwargs):
        return Response(status=404 if self.missing else 200,
                        headers={"Content-Length": str(len(self.data)), "x-goog-generation": "12345"})

    def get(self, url, *, params, headers, **kwargs):
        self.requests.append((url, params, headers))
        first, last = map(int, headers["Range"].split("=", 1)[1].split("-"))
        return Response(self.data[first:last + 1], status=self.status,
                        headers={"Content-Range": "wrong" if self.bad_range else f"bytes {first}-{last}/{len(self.data)}"})


def test_range_file_seek_cache_generation_and_budget():
    source = bytes(range(256)) * 10
    session, budget = Session(source), remote.NetworkBudget(4096)
    file = remote.HTTPRangeFile(remote.BASE_URL + "test.nc", budget, block_size=64, session=session)
    assert file.read(17) == source[:17]
    assert file.seek(12) == 12
    assert file.read(9) == source[12:21]
    assert budget.used == 64
    assert file.seek(-8, 2) == len(source) - 8
    assert file.read() == source[-8:]
    assert all(request[1] == {"generation": "12345"} for request in session.requests)
    assert len(file.ranges) == 2


@pytest.mark.parametrize("status,bad_range", [(200, False), (206, True)])
def test_range_response_must_match(status, bad_range):
    file = remote.HTTPRangeFile(remote.BASE_URL + "test.nc", remote.NetworkBudget(64),
                                block_size=64, session=Session(b"abc", status=status, bad_range=bad_range))
    with pytest.raises(ValueError):
        file.read(1)


def test_budget_prevents_transfer_before_request():
    session = Session(b"x" * 100)
    file = remote.HTTPRangeFile(remote.BASE_URL + "test.nc", remote.NetworkBudget(1),
                                block_size=64, session=session)
    with pytest.raises(RuntimeError, match="budget exhausted"):
        file.read(1)
    assert not session.requests


def test_absent_remote_object_and_wrong_host():
    with pytest.raises(remote.RemoteUnavailable):
        remote.HTTPRangeFile(remote.BASE_URL + "missing.nc", remote.NetworkBudget(), session=Session(b"", missing=True))
    with pytest.raises(ValueError, match="outside"):
        remote.HTTPRangeFile("https://example.org/data", remote.NetworkBudget())


def test_hdf5_physical_scale_and_feature_identity(monkeypatch):
    memory = io.BytesIO()
    with h5py.File(memory, "w") as handle:
        handle["feature_id"] = np.array([1, remote.FEATURE_ID, 3], dtype="int64")
        stream = handle.create_dataset("streamflow", data=np.array([100, 234, -9999], dtype="int32"))
        stream.attrs["scale_factor"] = np.float32(0.01)
        stream.attrs["add_offset"] = np.float32(1.0)
        stream.attrs["_FillValue"] = -9999
        stream.attrs["units"] = b"m3 s-1"
    session = Session(memory.getvalue())
    monkeypatch.setattr(remote.requests, "Session", lambda: session)
    budget = remote.NetworkBudget()
    value, index, receipt = remote.read_point(remote.BASE_URL + "test.nc", budget)
    assert index == 1
    assert value == pytest.approx(234 * float(np.float32(0.01)) + 1)
    assert receipt["feature_id"] == remote.FEATURE_ID
    assert receipt["feature_index"] == 1
    assert receipt["ranges"]


def test_operational_filename_and_target_lead():
    old = remote.point_key(date(2019, 3, 10), 0, 1, 24)
    assert old == "nwm.20190310/medium_range/nwm.t00z.medium_range.channel_rt.f024.conus.nc"
    modern = remote.point_key(date(2022, 7, 14), 12, 5, 12)
    assert modern == "nwm.20220714/medium_range_mem5/nwm.t12z.medium_range.channel_rt_5.f012.conus.nc"


def test_missing_tasks_respects_exact_issue_member_and_native_cadence(tmp_path):
    issue = date(2020, 1, 1)
    archive = tmp_path / "source.pkl"
    # One of the 56 required member/time cells is already present.
    archive.write_bytes(pickle.dumps({remote.point_key(issue, 12, 2, 12): 2.0}, protocol=4))
    history = tmp_path / "history.csv"
    history.write_text("date,issue_date,status\n2020-01-02,2020-01-01,missing_or_incomplete_native_bins\n")
    tasks = remote.missing_tasks(archive, remote.sha256(archive), history)
    assert len(tasks) == 55
    assert all(task["issue_date"] == "2020-01-01" for task in tasks)
    assert all(task["target_date"] == "2020-01-02" for task in tasks)
    assert not any(task["member"] == 2 and task["target_hour"] == 0 for task in tasks)


def test_recovery_resume_reuses_values_and_checks_later_cycles(monkeypatch, tmp_path):
    archive = tmp_path / "archive.pkl"
    archive.write_bytes(pickle.dumps({"x": 1.0}, protocol=4))
    history = tmp_path / "history.csv"
    history.write_text("date,issue_date,status\n2020-01-02,2020-01-01,gap\n")
    issue = date(2020, 1, 1)
    task = {"issue_date": "2020-01-01", "target_date": "2020-01-02", "target_hour": 0,
            "member": 2, "forecast_version": "2.0", "preferred_cycle": 12,
            "status": "unresolved", "attempts": [
                {"url": remote.BASE_URL + remote.point_key(issue, cycle, 2, 24 - cycle),
                 "status": "unavailable", "reason": "HTTP 404"} for cycle in (12, 0)]}
    previous = tmp_path / "previous.json"
    previous.write_text(json.dumps({"source_archive": {"sha256": remote.sha256(archive)},
                                    "history_csv": {"sha256": remote.sha256(history)},
                                    "network_bytes_reserved": 1234, "results": [task]}))
    calls = []

    def read_point(url, budget, feature_index):
        calls.append(url)
        budget.consume(64)
        return 2.5, 1, {"url": url}

    monkeypatch.setattr(remote, "read_point", read_point)
    manifest = remote.recover(archive, remote.sha256(archive), history, tmp_path / "recovery",
                              previous_manifest=previous, workers=1)
    assert calls == [remote.BASE_URL + remote.point_key(issue, 6, 2, 18)]
    assert manifest["recovered_count"] == 1
    assert manifest["cumulative_network_bytes_reserved"] == 1298
    assert manifest["results"][0]["source_cycle"] == 6
    assert manifest["previous_recovery"]["sha256"] == remote.sha256(previous)


def test_approved_exception_downloads_exact_source_cycle_and_leads(monkeypatch, tmp_path):
    archive = tmp_path / "archive.pkl"
    archive.write_bytes(pickle.dumps({"x": 1.0}, protocol=4))
    history = tmp_path / "history.csv"
    history.write_text("date,issue_date,status\n2020-03-15,2020-03-14,gap\n")
    calls = []

    def point(url, budget, feature_index):
        calls.append(url)
        return 2.5, 1, {"url": url}

    monkeypatch.setattr(remote, "read_point", point)
    ledger = {"2020-03-15": {"issue_date": "2020-03-13", "cycle_hour_utc": 6,
                              "approval_status": "approved", "approval_reference": "synthetic test authorization"}}
    result = remote.recover(archive, remote.sha256(archive), history, tmp_path / "result",
                            approved_exceptions=ledger, workers=1)
    assert len(calls) == 56
    assert all("nwm.20200313/" in url and ".t06z." in url for url in calls)
    assert sorted({int(url.split(".f", 1)[1][:3]) for url in calls}) == list(range(42, 64, 3))
    assert result["mode"] == "approved_explicit_issue_exceptions"


def test_pending_exception_refused_before_any_network(monkeypatch, tmp_path):
    archive = tmp_path / "archive.pkl"
    archive.write_bytes(pickle.dumps({"x": 1.0}, protocol=4))
    history = tmp_path / "history.csv"
    history.write_text("date,issue_date,status\n2020-03-15,2020-03-14,gap\n")
    monkeypatch.setattr(remote, "read_point", lambda *args: pytest.fail("No remote call permitted"))
    with pytest.raises(ValueError, match="explicit approval"):
        remote.recover(archive, remote.sha256(archive), history, tmp_path / "result",
                       approved_exceptions={"2020-03-15": {"issue_date": "2020-03-13", "cycle_hour_utc": 6,
                                                           "approval_status": "pending"}})
    assert not (tmp_path / "result").exists()
