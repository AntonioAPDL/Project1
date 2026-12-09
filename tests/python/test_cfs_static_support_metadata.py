"""Exercise the new selector boundary; shared transport has its own regressions."""
import importlib.util
import io
import json
from pathlib import Path
import sys
from urllib.request import Request

import pytest

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
sys.path.insert(0, str(SCRIPTS))
spec = importlib.util.spec_from_file_location("cfs_static_support_metadata", SCRIPTS / "cfs_static_support_metadata.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


def envelope(dataset="d093000"):
    return {"status": "ok", "http_response": 200, "error_messages": [],
            "data": {"dsid": dataset, "subsetting_available": True, "data": [
                {"param": "LAND", "levels": [{"level": "SFC"}]},
                {"param": "HGT", "levels": [{"level": "ISBL"}]},
                {"param": "HGT", "levels": [{"level": "SFC"}]}]}}


def test_metadata_only_scope_and_candidate_paths():
    assert len(m.tasks()) == 2
    assert sum(x["max_body_bytes"] for x in m.tasks()) == 8 * 1024**2
    actual = m.qualify(envelope(), "d093000")
    assert [r["row_pointer"] for r in actual["candidates"]] == ["/data/data/0", "/data/data/2"]
    assert not actual["source_adopted"]


@pytest.mark.parametrize("change", [
    lambda x: x.update(status="error"),
    lambda x: x.update(http_response=True),
    lambda x: x.update(error_messages=["failed"]),
    lambda x: x.update(result={}),
    lambda x: x["data"].update(dsid="d094000"),
    lambda x: x["data"].update(subsetting_available=False),
    lambda x: x["data"].update(data={}),
])
def test_incomplete_or_wrong_metadata_never_qualifies(change):
    body = envelope(); change(body)
    with pytest.raises(ValueError):
        m.qualify(body, "d093000")


class Response(io.BytesIO):
    status = 200
    def __init__(self, raw):
        super().__init__(raw)
        self.headers = {"Content-Length": str(len(raw)), "Content-Type": "application/json"}
    def geturl(self):
        return m.URLS[0]


def test_private_wire_has_fixed_urls_and_never_retains_token():
    token = "fixture-private-token-no-real-credential"
    calls = []
    def wire(request, timeout):
        calls.append(request.full_url)
        return Response(json.dumps(envelope()).encode())
    opener = m.StaticOpener(token, wire)
    response = opener(Request(m.URLS[0]))
    raw = response.read(1024**2)
    assert m.qualify(json.loads(raw), "d093000")["groups"] == 3
    assert token in calls[0] and token not in str(response.headers) and token.encode() not in raw
    with pytest.raises(m.access.SafeMetadataError, match="scope"):
        opener(Request("https://gdex.ucar.edu/api/metadata/d093001/"))
    assert len(calls) == 1


def test_response_with_secret_is_withheld():
    token = "fixture-private-token-no-real-credential"
    opener = m.StaticOpener(token, lambda *a, **k: Response(json.dumps({"token": token}).encode()))
    response = opener(Request(m.URLS[0]))
    with pytest.raises(m.access.SafeMetadataError):
        response.read(1024**2)


def test_third_wire_request_refused():
    calls = []
    def wire(request, timeout):
        calls.append(request.full_url)
        return Response(json.dumps(envelope()).encode())
    opener = m.StaticOpener("fixture-private-token", wire)
    for _ in range(2):
        opener(Request(m.URLS[0])).read(1024**2)
    with pytest.raises(m.access.SafeMetadataError, match="scope"):
        opener(Request(m.URLS[0]))
    assert len(calls) == 2


def test_full_sized_metadata_and_declared_overrun():
    raw = json.dumps(dict(envelope(), padding="x" * (2 * 1024**2))).encode()
    opener = m.StaticOpener("fixture-private-token", lambda *a, **k: Response(raw))
    received = opener(Request(m.URLS[0])).read(m.CAP)
    assert received == raw
    assert opener.accounting["wire_observed_bytes"] == len(raw)
    too_large = Response(b"{}")
    too_large.headers["Content-Length"] = str(m.CAP + 1)
    opener = m.StaticOpener("fixture-private-token", lambda *a, **k: too_large)
    with pytest.raises(m.access.SafeMetadataError):
        opener(Request(m.URLS[0])).read(m.CAP)
    assert opener.accounting["wire_observed_bytes"] == 0
