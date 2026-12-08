"""Synthetic native arrays and transport; no authentication or network."""
from datetime import datetime, timezone
import importlib.util
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import netCDF4
import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/"scripts"))
loader = importlib.util.spec_from_file_location("nldas_daily", ROOT/"scripts/qualify_nldas_daily_comparison.py")
mod = importlib.util.module_from_spec(loader)
loader.loader.exec_module(mod)
SPEC = ROOT/"config/nldas_daily_comparison_20261207.json"


def native(tmp_path, task, change=None):
    path = tmp_path/"fixture.nc"
    soil = task["field"] == "SoilM_0_10cm"
    endpoint = datetime.fromisoformat(task["endpoint_utc"])
    hour = (endpoint-datetime(1979,1,1,tzinfo=timezone.utc)).total_seconds()/3600
    with netCDF4.Dataset(path, "w") as data:
        for key, size in (("time",1),("bnds",2),("lat",3),("lon",3)):
            data.createDimension(key,size)
        t=data.createVariable("time","f8",("time",))
        t.units="hours since 1979-01-01 00:00:00"
        t.bounds="time_bnds"
        t[:]=[hour]
        bounds=data.createVariable("time_bnds","f8",("time","bnds"))
        bounds[:]=[[hour-1,hour]]
        data.createVariable("lat","f8",("lat",))[:]=[36.9375,37.0625,37.1875]
        data.createVariable("lon","f8",("lon",))[:]=[-122.1875,-122.0625,-121.9375]
        v=data.createVariable(task["field"],"f4",("time","lat","lon"),fill_value=-9999)
        v.units="kg m-2"
        v.missing_value=np.float32(-9999)
        v.cell_methods="time: point" if soil else "time: sum"
        v.long_name="Soil moisture content (0-10cm)" if soil else "Total precipitation"
        v[:]=28 if soil else 4
        if soil:
            v[0,0,:]=-9999
        if change:
            change(data,v)
    raw=path.read_bytes()
    path.unlink()
    return raw


def test_daily_task_intervals_include_next_midnight_and_leap_year():
    jobs=mod.tasks(mod.read_spec(SPEC))
    assert len(jobs)==112 and len({x["url"] for x in jobs})==112
    jan=next(x for x in jobs if x["target_day"]=="2021-01-01" and x["hour"]==24)
    assert jan["endpoint_utc"]=="2021-01-02T00:00:00+00:00"
    assert ".A20210102.0000.020.nc" in jan["basename"]
    assert len([x for x in jobs if x["field"]=="Rainf"])==96
    assert len([x for x in jobs if x["field"]!="Rainf"])==16


def test_native_amount_and_layer_conversions_preserve_mask(tmp_path):
    jobs=mod.tasks(mod.read_spec(SPEC))
    rain=mod.decode(native(tmp_path,jobs[0]),jobs[0])
    task=next(x for x in jobs if x["field"]=="SoilM_0_10cm")
    soil=mod.decode(native(tmp_path,task),task)
    assert rain["physical_value"]==4 and rain["conversion"]=="amount_identity_no_3600"
    assert soil["physical_value"]==.28 and soil["conversion"]=="divide_by_100"
    assert soil["neighbor_mask"]==[[[True,True,True],[False,False,False],[False,False,False]]]
    assert soil["latitude"]==37.0625 and soil["longitude"]==-122.0625


@pytest.mark.parametrize("change",[
    lambda d,v: setattr(v,"units","kg m-2 s-1"),
    lambda d,v: setattr(v,"cell_methods","time: mean"),
    lambda d,v: setattr(v,"long_name","Liquid rainfall"),
    lambda d,v: d["lat"].__setitem__(1,37.0),
    lambda d,v: d["time_bnds"].__setitem__((0,0),float(d["time"][0])-6),
    lambda d,v: d["time"].__setitem__(0,float(d["time"][0])+1),
    lambda d,v: v.__setitem__((0,1,1),-9999),
    lambda d,v: v.__setitem__((0,1,1),float("nan")),
])
def test_native_rejects_wrong_physical_or_time_support(tmp_path,change):
    task=mod.tasks(mod.read_spec(SPEC))[0]
    with pytest.raises(ValueError):
        mod.decode(native(tmp_path,task,change),task)


def test_daily_aggregation_requires_exact_unique_hour_coverage():
    jobs=mod.tasks(mod.read_spec(SPEC))[:28]
    rows=[{**x,"outcome":"qualified","numeric":{"physical_value":x["hour"] if
        x["field"]=="Rainf" else .3}} for x in jobs]
    complete=mod.daily_rows(rows)
    assert len(complete)==1
    assert complete[0]["precipitation_mm"]==sum(range(1,25))
    assert complete[0]["soil_volumetric_fraction"]==.3
    assert mod.daily_rows(rows[:-1])==[]
    assert mod.daily_rows(rows+[rows[0]])==[]


class Response:
    def __init__(self,body,status=200,failure=None):
        self.body,self.status_code,self.failure=body,status,failure
        self.headers={"Content-Length":str(len(body)),"Content-Type":"application/x-netcdf",
                      "Set-Cookie":"PRIVATE_SENTINEL"}
        self.raw=self
        self.reads=[]
        self.closed=False
    def read(self,n,decode_content=False):
        self.reads.append(n)
        if self.failure:
            raise self.failure
        return self.body[:n]
    def close(self):
        self.closed=True


class Session:
    def __init__(self,responses):
        self.responses,self.sent,self.closed=responses,[],False
        self.adapter=SimpleNamespace(max_retries=SimpleNamespace(total=0),send=self.send_native)
    def prepare_request(self,request):
        return request.prepare()
    def get_adapter(self,url):
        return self.adapter
    def send_native(self,prepared,**kwargs):
        assert kwargs=={"stream":True,"timeout":30,"verify":True,"proxies":{}}
        self.sent.append(prepared.url)
        return self.responses[len(self.sent)-1]
    def send(self,*args,**kwargs):
        pytest.fail("Session.send can consume redirect bodies")
    def close(self):
        self.closed=True


def test_complete_capture_freezes_sources_and_writes_exact_daily_means(tmp_path,monkeypatch):
    monkeypatch.setattr(mod.access,"credential_preflight",lambda:None)
    jobs=mod.tasks(mod.read_spec(SPEC))
    responses=[Response(native(tmp_path,x)) for x in jobs]
    session=Session(responses)
    out=tmp_path/"fixture_runtime"/"capture"
    def factory():
        assert (out/"before_run.json").exists()
        assert (out/Path(mod.__file__).name).read_bytes()==Path(mod.__file__).read_bytes()
        return session
    result=mod.capture(SPEC,out,session_factory=factory)
    assert result["complete"] and len(result["records"])==112 and session.closed
    assert len(result["daily_rows"])==4
    assert all(x["precipitation_mm"]==96 and x["soil_volumetric_fraction"]==.28 for x in result["daily_rows"])
    assert not result["historical_publication_proven"] and not result["source_recipe_adopted"]
    assert result["model_fits_started"]==0
    assert result["source_body_bytes_read"]==sum(len(x.body) for x in responses)
    assert "PRIVATE_SENTINEL" not in (out/"receipt.json").read_text()
    assert all(x.closed for x in responses)
    with pytest.raises(FileExistsError):
        mod.capture(SPEC,out,session_factory=factory)


@pytest.mark.parametrize("status",[302,403,500])
def test_blocking_status_stops_without_body_read(tmp_path,monkeypatch,status):
    monkeypatch.setattr(mod.access,"credential_preflight",lambda:None)
    response=Response(b"PRIVATE_SENTINEL",status)
    session=Session([response])
    result=mod.capture(SPEC,tmp_path/"fixture_runtime"/"out",session_factory=lambda:session)
    assert not result["complete"] and len(session.sent)==1 and not response.reads
    assert result["source_body_bytes_read"]==0 and response.closed and session.closed


def test_unknown_partial_read_charges_allowance(tmp_path,monkeypatch):
    monkeypatch.setattr(mod.access,"credential_preflight",lambda:None)
    response=Response(b"unavailable",failure=OSError("PRIVATE_SENTINEL"))
    result=mod.capture(SPEC,tmp_path/"fixture_runtime"/"out",session_factory=lambda:Session([response]))
    assert result["source_body_bytes_charged"]==65536 and result["source_body_bytes_read"]==0
    assert len(result["records"])==1 and not result["complete"]
    assert "PRIVATE_SENTINEL" not in json.dumps(result)


def test_changed_spec_rejected_before_directory_or_auth(tmp_path):
    p=tmp_path/"spec.json"
    value=json.loads(SPEC.read_text())
    value["target_days"]=["2022-12-25"]
    p.write_text(json.dumps(value))
    out=tmp_path/"fixture_runtime"/"out"
    with pytest.raises(ValueError):
        mod.capture(p,out,session_factory=lambda:pytest.fail("No authentication"))
    assert not out.exists()


def test_already_read_specification_is_the_one_validated(tmp_path):
    p=tmp_path/"spec.json"
    p.write_text('{"changed":true}')
    assert mod.read_spec(p,SPEC.read_bytes())==mod.EXPECTED
    with pytest.raises(ValueError):
        mod.read_spec(p)


def test_boolean_policy_flags_require_boolean_type(tmp_path):
    value=json.loads(SPEC.read_text())
    value["source_recipe_adopted"]=0
    p=tmp_path/"bad_bool.json"
    p.write_text(json.dumps(value))
    with pytest.raises(ValueError):
        mod.read_spec(p)


def test_interrupted_read_records_conservative_charge_then_propagates(tmp_path,monkeypatch):
    monkeypatch.setattr(mod.access,"credential_preflight",lambda:None)
    response=Response(b"unavailable",failure=KeyboardInterrupt())
    out=tmp_path/"fixture_runtime"/"interrupted"
    with pytest.raises(KeyboardInterrupt):
        mod.capture(SPEC,out,session_factory=lambda:Session([response]))
    result=json.loads((out/"receipt.json").read_text())
    assert not result["complete"] and result["source_body_bytes_charged"]==65536
    assert result["records"][0]["outcome"]=="unresolved" and response.closed


@pytest.mark.parametrize("failure",[KeyboardInterrupt,SystemExit])
def test_response_cleanup_interrupt_preserves_consumed_bytes(tmp_path,monkeypatch,failure):
    monkeypatch.setattr(mod.access,"credential_preflight",lambda:None)
    task=mod.tasks(mod.read_spec(SPEC))[0]
    response=Response(native(tmp_path,task))
    def close():
        raise failure()
    response.close=close
    out=tmp_path/"fixture_runtime"/"cleanup_interrupt"
    with pytest.raises(failure):
        mod.capture(SPEC,out,session_factory=lambda:Session([response]))
    result=json.loads((out/"receipt.json").read_text())
    assert result["source_body_bytes_read"]==len(response.body)
    assert result["source_body_bytes_charged"]==len(response.body)
    assert len(result["records"])==1 and not result["complete"]
    assert result["records"][0]["cleanup_error_type"]==failure.__name__


def test_session_cleanup_interrupt_writes_final_receipt(tmp_path,monkeypatch):
    monkeypatch.setattr(mod.access,"credential_preflight",lambda:None)
    session=Session([Response(b"unread",403)])
    def close():
        raise KeyboardInterrupt()
    session.close=close
    out=tmp_path/"fixture_runtime"/"session_interrupt"
    with pytest.raises(KeyboardInterrupt):
        mod.capture(SPEC,out,session_factory=lambda:session)
    result=json.loads((out/"receipt.json").read_text())
    assert not result["complete"] and result["finished_at_utc"]
    assert result["cleanup_error_type"]=="KeyboardInterrupt"
    assert len(result["records"])==1 and result["source_body_bytes_charged"]==0
