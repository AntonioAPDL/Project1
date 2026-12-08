"""Synthetic transport/auth tests only: no network or real credential access."""
import importlib.util
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest


ROOT = Path(__file__).resolve().parents[2]
SPEC = ROOT / "config/nldas_authenticated_metadata_20261207.json"
loader = importlib.util.spec_from_file_location("nldas_metadata", ROOT / "scripts/qualify_nldas_metadata_access.py")
mod = importlib.util.module_from_spec(loader)
loader.loader.exec_module(mod)


def dmr(index=0, extra=""):
    name = mod.SOURCES[index]["expected_basename"]
    return (f'<Dataset xmlns="{mod.NAMESPACE}" name="{name}">'
        '<Dimension name="time" size="1"/>'
        '<Float64 name="time"><Dim name="/time"/>'
        '<Attribute name="units" type="String"><Value>hours since 1993-01-01 00:00:00</Value></Attribute>'
        '<Attribute name="calendar" type="String"><Value>standard</Value></Attribute></Float64>'
        '<Float32 name="Rainf_f_tavg"><Dim name="/time"/>'
        '<Attribute name="units" type="String"><Value>kg m-2 s-1</Value></Attribute>'
        '<Attribute name="cell_methods" type="String"><Value>time: mean</Value></Attribute>'
        '<Attribute name="cell_measures" type="String"><Value>area: cell_area</Value></Attribute></Float32>'
        '<Attribute name="NC_GLOBAL" type="Container"><Attribute name="time_coverage_start" type="String">'
        '<Value>1993-01-01T00:00:00Z</Value></Attribute></Attribute>'
        + extra + '</Dataset>').encode()


class Response:
    def __init__(self, body, status=200, headers=None, failure=None):
        self.body, self.status_code, self.failure = body, status, failure
        self.headers = {"Content-Type": "application/xml", "Content-Length": str(len(body)),
                        "Set-Cookie": "PRIVATE_COOKIE", "Authorization": "PRIVATE_AUTH", **(headers or {})}
        self.raw, self.reads, self.closed = self, [], False

    def read(self, amount, decode_content):
        self.reads.append((amount, decode_content))
        if self.failure:
            raise self.failure
        return self.body[:amount]

    def close(self):
        self.closed = True


class Session:
    def __init__(self, responses):
        self.responses, self.requests, self.closed = responses, [], False
        self.adapter = SimpleNamespace(max_retries=SimpleNamespace(total=0), send=self.adapter_send)

    def prepare_request(self, request):
        # Request.prepare() has no session/environment/netrc lookup.
        return request.prepare()

    def get_adapter(self, url):
        assert url in [source["url"] for source in mod.SOURCES]
        return self.adapter

    def adapter_send(self, prepared, **kwargs):
        assert kwargs == {"stream": True, "timeout": 15, "verify": True, "proxies": {}}
        assert prepared.headers["Accept-Encoding"] == "identity"
        self.requests.append(prepared.url)
        return self.responses[len(self.requests) - 1]

    def get(self, *args, **kwargs):
        pytest.fail("Session.get must not run")

    def send(self, *args, **kwargs):
        pytest.fail("Session.send must not run")

    def close(self):
        self.closed = True


@pytest.fixture
def environment(tmp_path, monkeypatch):
    root = tmp_path / "fixture_runtime" / "capture"
    monkeypatch.setattr(mod, "credential_preflight", lambda: None)
    return root


def test_fixed_plan_rejects_arbitrary_urls_before_authentication(tmp_path, monkeypatch):
    path = tmp_path / "bad.json"
    spec = json.loads(SPEC.read_text())
    spec["sources"][0]["url"] += "?token=PRIVATE_SENTINEL"
    path.write_text(json.dumps(spec))
    with pytest.raises(ValueError):
        mod.capture(path, tmp_path / "fixture_runtime/out",
                    session_factory=lambda: pytest.fail("must not authenticate"))
    assert not (tmp_path / "fixture_runtime/out").exists()


def test_success_freezes_sources_before_auth_and_uses_only_adapter_send(environment):
    responses = [Response(dmr(i)) for i in range(4)]
    session = Session(responses)
    def authenticate():
        assert (environment / "capture_source.py").read_bytes() == Path(mod.__file__).read_bytes()
        assert (environment / "specification.json").read_bytes() == SPEC.read_bytes()
        return session
    result = mod.capture(SPEC, environment, session_factory=authenticate)
    assert session.requests == [row["url"] for row in mod.SOURCES]
    assert result["captured"] == 4 and result["complete"] and session.closed
    assert result["source_body_bytes_read"] == sum(len(row.body) for row in responses)
    assert result["source_body_bytes_charged"] == result["source_body_bytes_read"]
    assert result["authentication_transport_excluded_from_source_body_budget"]
    assert result["model_fits_started"] == 0 and not result["source_recipe_selected"]
    assert not result["historical_publication_proven"] and not result["numerical_arrays_retrieved"]
    assert len(list(environment.glob("*.dmr.xml"))) == 4
    raw = (environment / "receipt.json").read_text()
    assert "PRIVATE_COOKIE" not in raw and "PRIVATE_AUTH" not in raw
    time = result["sources"][0]["metadata"]["variables"][0]
    assert time["name"] == "time" and time["attributes"]["calendar"] == ["standard"]
    assert time["attributes"]["units"] == ["hours since 1993-01-01 00:00:00"]
    rain = result["sources"][0]["metadata"]["variables"][1]
    assert rain["attributes"]["cell_methods"] == ["time: mean"]
    assert rain["attributes"]["cell_measures"] == ["area: cell_area"]
    assert result["sources"][0]["metadata"]["global_attributes"]["time_coverage_start"] == ["1993-01-01T00:00:00Z"]


@pytest.mark.parametrize("status", [302, 401, 403])
def test_auth_blocking_status_never_reads_body_or_follows_redirect(environment, status):
    response = Response(b"PRIVATE_RESPONSE_BODY", status=status,
        headers={"Location": "https://urs.earthdata.nasa.gov/oauth/authorize?code=PRIVATE_CODE&state=PRIVATE_STATE"})
    session = Session([response])
    result = mod.capture(SPEC, environment, session_factory=lambda: session)
    assert len(session.requests) == 1 and not response.reads and response.closed
    assert result["source_body_bytes_read"] == result["source_body_bytes_charged"] == 0
    assert all(row["outcome"] == "not_requested_after_blocking_response" for row in result["sources"][1:])
    assert "PRIVATE_" not in (environment / "receipt.json").read_text()
    assert not list(environment.glob("*.dmr.xml"))
    if status == 302:
        assert result["sources"][0]["redirect"]["host"] == "urs.earthdata.nasa.gov"
        assert "?" not in result["sources"][0]["redirect"]["path"]


@pytest.mark.parametrize("kind", ["html", "malformed", "wrong_dataset", "secret_xml", "inline_data", "doctype"])
def test_unqualified_bodies_retain_only_identity_and_bytes(environment, kind):
    body = {
        "html": b"<html>PRIVATE_SENTINEL login</html>",
        "malformed": b"<PRIVATE_SENTINEL",
        "wrong_dataset": dmr().replace(mod.SOURCES[0]["expected_basename"].encode(), b"PRIVATE_SENTINEL.nc"),
        "secret_xml": dmr(extra='<Attribute name="access_token" type="String"><Value>PRIVATE_SENTINEL</Value></Attribute>'),
        "inline_data": dmr(extra='<Float32 name="data"><Value>PRIVATE_SENTINEL</Value></Float32>'),
        "doctype": b'<!DOCTYPE Dataset [<!ENTITY secret "PRIVATE_SENTINEL">]>' + dmr(),
    }[kind]
    response = Response(body, headers={"Content-Type": "text/html" if kind == "html" else "application/xml"})
    result = mod.capture(SPEC, environment, session_factory=lambda: Session([response]))
    record = result["sources"][0]
    assert record["outcome"] == "unresolved" and record["body_identity"] == mod.identity(body)
    assert record["source_body_bytes_read"] == len(body)
    assert "PRIVATE_SENTINEL" not in (environment / "receipt.json").read_text()
    assert not list(environment.glob("*.dmr.xml"))


@pytest.mark.parametrize("failure", [TimeoutError("PRIVATE_TRANSPORT"), OSError("PRIVATE_TRANSPORT")])
def test_unknown_partial_read_charges_full_allowance_and_stops(environment, failure):
    response = Response(b"unreturned", failure=failure)
    session = Session([response])
    result = mod.capture(SPEC, environment, session_factory=lambda: session)
    assert result["source_body_bytes_read"] == 0
    assert result["source_body_bytes_charged"] == 524288
    assert len(session.requests) == 1 and response.closed
    assert result["sources"][0]["read_accounting"] == "conservative_full_allowance"
    assert "PRIVATE_TRANSPORT" not in (environment / "receipt.json").read_text()


def test_complete_limit_is_not_misreported_as_complete_metadata(environment):
    response = Response(b"x" * 524288)
    result = mod.capture(SPEC, environment, session_factory=lambda: Session([response]))
    assert result["source_body_bytes_charged"] == 524288 and result["captured"] == 0
    assert not list(environment.glob("*.dmr.xml"))


def test_official_auth_is_nonpersistent_silent_and_has_no_body_consuming_hooks(monkeypatch, capsys):
    calls = []
    session = SimpleNamespace(trust_env=True, hooks={"response": [object()]},
                              cookies=SimpleNamespace(clear=lambda: calls.append("clear_cookies")))
    class Auth:
        authenticated = True
        def login(self, **kwargs):
            print("PRIVATE_AUTH_RESPONSE")
            calls.append(kwargs)
        def get_session(self): return session
    monkeypatch.setitem(sys.modules, "earthaccess", SimpleNamespace(Auth=Auth))
    assert mod.open_authenticated_session() is session
    assert calls == [{"strategy": "netrc", "persist": False}, "clear_cookies"]
    assert not session.trust_env and session.hooks == {}
    captured = capsys.readouterr()
    assert "PRIVATE_AUTH_RESPONSE" not in captured.out + captured.err


def test_authentication_failure_records_only_exception_type(environment):
    def fail(): raise RuntimeError("PRIVATE_AUTH_RESPONSE")
    result = mod.capture(SPEC, environment, session_factory=fail)
    assert result["authentication"] == {"outcome": "failed", "error_type": "RuntimeError"}
    assert not result["complete"] and result["sources"] == []
    assert "PRIVATE_AUTH_RESPONSE" not in (environment / "receipt.json").read_text()


def test_credential_preflight_only_stats_synthetic_file(tmp_path, monkeypatch):
    path = tmp_path / ".netrc"
    path.write_text("synthetic invalid syntax: this must never be parsed")
    path.chmod(0o600)
    monkeypatch.setattr(mod.metadata, "version", lambda name: mod.VERSION)
    monkeypatch.setattr(Path, "read_bytes", lambda self: pytest.fail("credential content must not be read"))
    mod.credential_preflight(tmp_path, environ={})
    path.chmod(0o644)
    with pytest.raises(ValueError): mod.credential_preflight(tmp_path, environ={})
    with pytest.raises(ValueError): mod.credential_preflight(tmp_path, environ={"NETRC": "PRIVATE_PATH"})


def test_existing_output_refuses_authentication(environment):
    environment.mkdir(parents=True)
    with pytest.raises(FileExistsError):
        mod.capture(SPEC, environment, session_factory=lambda: pytest.fail("must not authenticate"))


@pytest.mark.parametrize("read_failure", [False, True])
def test_cleanup_failure_cannot_discard_body_accounting_or_receipt(environment, read_failure):
    class BrokenCloseResponse(Response):
        def close(self): raise OSError("PRIVATE_CLEANUP_RESPONSE")
    class BrokenCloseSession(Session):
        def close(self): raise OSError("PRIVATE_CLEANUP_SESSION")
    response = BrokenCloseResponse(dmr(), failure=TimeoutError("PRIVATE_PARTIAL") if read_failure else None)
    result = mod.capture(SPEC, environment, session_factory=lambda: BrokenCloseSession([response]))
    saved = json.loads((environment / "receipt.json").read_text())
    assert saved == result and result["complete"]
    assert result["source_body_bytes_charged"] == (524288 if read_failure else len(dmr()))
    assert result["source_body_bytes_read"] == (0 if read_failure else len(dmr()))
    assert result["sources"][0]["cleanup_error_type"] == "OSError"
    assert result["session_cleanup_error_type"] == "OSError"
    assert "PRIVATE_" not in json.dumps(saved)
