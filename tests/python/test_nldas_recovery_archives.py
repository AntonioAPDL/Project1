"""Offline evidence, accounting and provenance tests; no network or fits."""
import copy
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import zlib

import pytest

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.util.spec_from_file_location("nldas_recovery", ROOT/"scripts/qualify_nldas_recovery_archives.py")
mod = importlib.util.module_from_spec(loader)
loader.loader.exec_module(mod)
SPEC = ROOT/"config/nldas_recovery_archives_20261207.json"


def specfile(tmp_path, change=None):
    value = json.loads(SPEC.read_bytes())
    if change:
        change(value)
    path = tmp_path/"spec.json"
    path.write_text(json.dumps(value))
    return path


def native_fixture(raw=b"GRIBfixture7777", **changes):
    info = {"name": "sample.grb", "size": len(raw), "crc": mod.posix_cksum(raw), "type": "CRC32"}
    info.update(changes)
    xml = ("<Granule><DataFileContainer><DistributedFileName>{name}</DistributedFileName>"
           "<FileSize>{size}</FileSize><ChecksumType>{type}</ChecksumType>"
           "<Checksum>{crc}</Checksum></DataFileContainer><InsertTime>2017-01-01T00:00:00Z</InsertTime>"
           "</Granule>").format(**info).encode()
    return raw, xml, {"file_name": "sample.grb", "expected_bytes": len(raw)}


def test_fixed_scope_has_two_fora_samples_and_no_history_adoption():
    spec = mod.read_spec(SPEC)
    assert len(spec["tasks"]) == 14
    assert len([x for x in spec["tasks"] if x["kind"] == "grib"]) == 2
    assert all("FORA" in x["file_name"] for x in spec["tasks"] if x["kind"] == "grib")
    assert sum(t["max_body_bytes"] for t in spec["tasks"]) < spec["total_body_bytes_cap"]
    assert spec["source_recipe_adopted"] is False


@pytest.mark.parametrize("change", [
    lambda s: s.update(total_body_bytes_cap=5000001),
    lambda s: s.update(total_body_bytes_cap=True),
    lambda s: s.update(workers=2),
    lambda s: s.update(workers=True),
    lambda s: s.update(retries=1),
    lambda s: s.update(full_history_recovered=True),
    lambda s: s.update(source_recipe_adopted=True),
    lambda s: s["tasks"][0].update(url="http://api.github.com/unsafe"),
    lambda s: s["tasks"][0].update(url="https://example.org/data"),
    lambda s: s["tasks"][0].update(url="https://private:secret@api.github.com/data"),
    lambda s: s["tasks"][0].update(id="../escape"),
    lambda s: s["tasks"][0].update(max_body_bytes=True),
    lambda s: s["tasks"][0].update(method="POST"),
    lambda s: s["tasks"].append(copy.deepcopy(s["tasks"][0])),
])
def test_unsafe_scope_rejected(tmp_path, change):
    with pytest.raises(ValueError):
        mod.read_spec(specfile(tmp_path, change))


def test_native_identity_is_crc_size_name_and_git_blob():
    raw, xml, task = native_fixture()
    task["expected_git_blob_sha1"] = hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
    result = mod.verify_grib_bytes(raw, xml, task)
    assert result["native_checksum_matches_xml"] is True
    assert result["nasa_xml"]["insert_time"] == ["2017-01-01T00:00:00Z"]
    assert result["git_blob_sha1"] == task["expected_git_blob_sha1"]


def test_nasa_posix_cksum_is_distinct_from_zlib():
    assert mod.posix_cksum(b"123456789") == 930766865
    assert zlib.crc32(b"123456789") == 3421780262
    assert mod.posix_cksum(b"") == 4294967295


def test_original_s4pa_xml_schema():
    xml = b'<S4PAGranuleMetaDataFile><DataGranule><GranuleID>sample.grb</GranuleID><SizeBytesDataGranule>1712466</SizeBytesDataGranule><CheckSum><CheckSumType>CRC32</CheckSumType><CheckSumValue>1746266294</CheckSumValue></CheckSum><InsertDateTime>2012-07-31 19:32:07</InsertDateTime></DataGranule></S4PAGranuleMetaDataFile>'
    result = mod.nasa_xml(xml)
    assert result["file_name"] == "sample.grb"
    assert result["file_size"] == 1712466
    assert result["crc32"] == 1746266294
    assert result["insert_time"] == ["2012-07-31 19:32:07"]


@pytest.mark.parametrize("change", [
    {"crc": 17}, {"size": 12}, {"name": "wrong.grb"}, {"type": "MD5"}
])
def test_wrong_nasa_checksum_identity_rejected(change):
    raw, xml, task = native_fixture(**change)
    with pytest.raises(ValueError):
        mod.verify_grib_bytes(raw, xml, task)


def test_wrong_git_blob_and_truncated_native_rejected():
    raw, xml, task = native_fixture()
    with pytest.raises(ValueError):
        mod.verify_grib_bytes(raw, xml, {**task, "expected_git_blob_sha1": "0"*40})
    with pytest.raises(ValueError):
        mod.verify_grib_bytes(raw[:-1], xml, task)


def test_ambiguous_xml_is_rejected():
    raw, xml, task = native_fixture()
    xml = xml.replace(b"</Granule>", b"<Checksum>3</Checksum></Granule>")
    with pytest.raises(ValueError):
        mod.verify_grib_bytes(raw, xml, task)


def test_ncar_noleap_header_is_never_relabelled_or_called_original():
    result = mod.cdf_header_metadata(b"CDF\x01\0calendar\0noleap\0PRECTmms\0mm H2O / sec\0")
    assert result["calendar"] == "noleap"
    assert result["calendar_relabelled"] is False
    assert result["leap_days_recovered"] is False
    assert result["native_original_grib"] is False
    assert result["flux_units_present"] is True


@pytest.mark.parametrize("raw", [b"notcdf", b"CDF\x01\0gregorian\0PRECTmms", b"CDF\x01\0noleap"])
def test_ncar_metadata_mismatch_rejected(raw):
    with pytest.raises(ValueError):
        mod.cdf_header_metadata(raw)


def test_subversion_provenance_extracts_revision_and_date():
    xml = b'<D:multistatus xmlns:D="DAV:"><D:creationdate>2019-04-30T18:47:07Z</D:creationdate><D:version-name>30224</D:version-name><D:getcontentlength>310149536</D:getcontentlength></D:multistatus>'
    result = mod.propfind_metadata(xml)
    assert result["version-name"] == "30224"
    assert result["getcontentlength"] == "310149536"
    with pytest.raises(ValueError):
        mod.propfind_metadata(b"<root/>")


class Raw:
    def __init__(self, data):
        self.data = io.BytesIO(data)
    def read(self, count, decode_content=True):
        return self.data.read(count)


class Response:
    def __init__(self, body, status=200, headers=None):
        self.raw = Raw(body)
        self.status_code = status
        self.headers = headers or {}
        self.closed = False
    def close(self):
        self.closed = True


class Session:
    def __init__(self, responses):
        self.responses = iter(responses)
        self.headers = {}
        self.calls = []
        self.closed = False
    def request(self, method, url, **kwargs):
        self.calls.append((method, url, kwargs))
        return next(self.responses)
    def close(self):
        self.closed = True


def only_tasks(spec, count=1):
    spec["tasks"] = spec["tasks"][-count:]


def test_capture_charges_redirect_and_error_bodies_and_report_detects_tamper(tmp_path):
    path = specfile(tmp_path, only_tasks)
    session = Session([Response(b"redirect", 302, {"Location": "https://www.sciencebase.gov/other"}),
                       Response(b"unavailable", 404)])
    output = tmp_path/"project_runtime"/"capture"
    receipt = mod.capture(path, output, session_factory=lambda: session)
    assert receipt["source_body_bytes_read"] == len(b"redirectunavailable")
    assert len(receipt["requests"]) == 2
    assert receipt["complete"] is True
    assert session.closed is True
    summary = mod.report(output)
    assert summary["native_fora_samples_recovered"] == 0
    assert summary["full_history_pair_recovered"] is False
    assert summary["source_recipe_adopted"] is False
    assert summary["sources"][0]["classification"] == "captured_response_unavailable"
    (output/receipt["requests"][0]["raw_path"]).write_bytes(b"changed")
    with pytest.raises(ValueError, match="changed"):
        mod.report(output)


def test_capture_ignores_range_safely_without_reading_full_ncar_file(tmp_path):
    def change(s):
        s["tasks"] = [next(x for x in s["tasks"] if x["id"] == "ncar_1993_header")]
        s["tasks"][0]["max_body_bytes"] = 8
    response = Response(b"CDF\x01"+b"x"*10000, 200, {"Content-Length": "310149536"})
    session = Session([response])
    receipt = mod.capture(specfile(tmp_path, change), tmp_path/"project_runtime"/"capture", session_factory=lambda: session)
    assert receipt["source_body_bytes_read"] == 8
    assert receipt["requests"][0]["body_limit_reached"] is True
    assert session.calls[0][2]["headers"]["Range"] == "bytes=0-7"
    assert response.closed is True


def test_disallowed_redirect_is_charged_then_stopped(tmp_path):
    session = Session([Response(b"sign in", 302, {"Location": "https://urs.earthdata.nasa.gov/login"})])
    receipt = mod.capture(specfile(tmp_path, only_tasks), tmp_path/"project_runtime"/"capture", session_factory=lambda: session)
    assert receipt["source_body_bytes_read"] == 7
    assert len(session.calls) == 1
    assert receipt["records"][0]["outcome"] == "error"


def test_capture_will_not_write_raw_under_repository(tmp_path):
    with pytest.raises(ValueError, match="runtime"):
        mod.capture(SPEC, tmp_path/"capture")


def test_unknown_partial_read_reserves_remaining_request_allowance(tmp_path):
    class FailingRaw:
        def read(self, count, decode_content=True):
            raise OSError("partial transport consumed an unknown prefix")
    response = Response(b"")
    response.raw = FailingRaw()
    session = Session([response])
    def change(s):
        s["tasks"] = s["tasks"][-2:]
        s["total_body_bytes_cap"] = 100
        for task in s["tasks"]:
            task["max_body_bytes"] = 100
    output = tmp_path/"project_runtime"/"capture"
    receipt = mod.capture(specfile(tmp_path, change), output, session_factory=lambda: session)
    assert receipt["source_body_bytes_read"] == 0
    assert receipt["source_body_bytes_charged"] == 100
    assert receipt["requests"][0]["unobserved_possible_bytes_reserved"] == 100
    assert len(session.calls) == 1
    assert len(receipt["records"]) == 2
    assert "budget exhausted" in receipt["records"][1]["error"]
    summary = mod.report(output)
    assert summary["source_body_bytes_charged"] == 100
    assert summary["source_body_bytes_read"] == 0


def test_frozen_spec_change_rejected_before_reporting(tmp_path):
    session = Session([Response(b"unavailable", 404)])
    output = tmp_path/"project_runtime"/"capture"
    mod.capture(specfile(tmp_path, only_tasks), output, session_factory=lambda: session)
    spec = json.loads((output/"specification.json").read_bytes())
    spec["total_body_bytes_cap"] = 4900000
    (output/"specification.json").write_text(json.dumps(spec))
    with pytest.raises(ValueError, match="Frozen"):
        mod.report(output)


def decoder_fixture(monkeypatch, change=None):
    row = {"edition": 1, "dataDate": 20100603, "dataTime": 700,
           "validityDate": 20100603, "validityTime": 800, "gridType": "regular_ll",
           "Ni": 464, "Nj": 224, "indicatorOfParameter": 61, "shortName": "unknown",
           "units": "unknown", "stepRange": "0-1", "startStep": 0, "endStep": 1,
           "stepType": "accum", "stepUnits": 1}
    nearest = {"lat": 37.063, "lon": 237.937, "distance": 0.07109, "value": 1.5,
               "index": 44567}
    task = {"data_date": 20100603, "data_time": 800, "nasa_precipitation_psa": {
        "APCPsfc_sfc_ParameterLongName": "Precipitation hourly total [kg/m^2]",
        "APCPsfc_sfc_forecastTimeUnit": "1", "APCPsfc_sfc_periodTime1": "0",
        "APCPsfc_sfc_periodTime2": "1"}}
    if change:
        change(row, nearest, task)
    api = SimpleNamespace(codes_new_from_message=lambda raw: row,
        codes_get=lambda handle, key: handle[key], codes_release=lambda handle: None,
        codes_grib_find_nearest=lambda handle, lat, lon: [nearest])
    monkeypatch.setitem(sys.modules, "eccodes", api)
    return b"GRIB\x00\x00\x0c\x017777", task


def test_native_decoder_uses_validity_endpoint_and_paired_xml_units(monkeypatch):
    raw, task = decoder_fixture(monkeypatch)
    rows = mod.decode_grib(raw, task)
    assert rows[0]["dataTime"] == 700 and rows[0]["validityTime"] == 800
    assert rows[0]["physical_units"] == "kg m-2 = mm hourly amount"
    assert rows[0]["ecCodes_local_parameter_names_may_be_unknown"] is True


@pytest.mark.parametrize("change", [
    lambda r,n,t: r.update(validityTime=900),
    lambda r,n,t: r.update(stepUnits=0),
    lambda r,n,t: r.update(endStep=6),
    lambda r,n,t: r.update(stepType="instant"),
    lambda r,n,t: r.update(Ni=360),
    lambda r,n,t: n.update(lat=37),
    lambda r,n,t: n.update(lon=238),
    lambda r,n,t: n.update(value=float("nan")),
    lambda r,n,t: t["nasa_precipitation_psa"].update(APCPsfc_sfc_ParameterLongName="Precipitation rate"),
])
def test_native_decoder_rejects_wrong_quantity_interval_and_cell(monkeypatch, change):
    raw, task = decoder_fixture(monkeypatch, change)
    with pytest.raises(ValueError):
        mod.decode_grib(raw, task)


def test_checksum_verified_sample_requires_pre_cutoff_repository_evidence(tmp_path):
    raw, xml, native = native_fixture()
    def change(s):
        s["tasks"] = [x for x in s["tasks"] if x["id"] in ("boise_2010_xml", "boise_2010_grib")]
        task = s["tasks"][1]
        task.update(native)
        task.pop("expected_git_blob_sha1")
    session = Session([Response(xml), Response(raw)])
    output = tmp_path/"project_runtime"/"capture"
    mod.capture(specfile(tmp_path, change), output, session_factory=lambda: session)
    summary = mod.report(output, decoder=lambda raw, task: [])
    assert summary["native_fora_samples_recovered"] == 0
    assert summary["historical_repository_commit_proven"] is False
    assert summary["sources"][1]["classification"] == "native_fora_sample_checksum_verified_commit_unqualified"
    assert summary["full_history_pair_recovered"] is False
