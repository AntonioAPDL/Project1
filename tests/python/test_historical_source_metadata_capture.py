"""Bounded capture failure modes: never infer eligibility from a response."""
import importlib.util
import json
import io
from pathlib import Path
from urllib.error import HTTPError
from http.client import HTTPException, IncompleteRead

import pytest


ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location(
    "source_metadata", ROOT / "scripts/capture_historical_source_metadata.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def config(tmp_path, count=1, body_cap=40, total_cap=100):
    path = tmp_path / "spec.json"
    path.write_text(json.dumps({"schema_version": 1, "kind": "historical_source_metadata_only",
        "max_body_bytes": body_cap, "total_body_bytes_cap": total_cap, "timeout_seconds": 1,
        "sources": [{"name": f"source_{i}", "url": f"https://example.org/{i}"} for i in range(count)]}))
    return path


class Response:
    status = 200
    url = "https://example.org/metadata"

    def __init__(self, body=b"metadata", content_type="text/plain"):
        self.body = body
        self.headers = {"Content-Type": content_type, "Last-Modified": "Mon, 07 Dec 2026 00:00:00 GMT"}

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def read(self, size):
        return self.body[:size]


def test_capture_cannot_qualify_or_authorize_and_refuses_overwrite(tmp_path):
    path = config(tmp_path)
    root = tmp_path / "capture"
    result = mod.capture(path, root, lambda *a, **k: Response())
    assert result["captured"] == 1
    assert result["response_bytes_read"] == 8
    assert result["http_headers_are_current_retrieval_metadata_not_historical_publication_proof"]
    assert not any(result[key] for key in ("historical_publication_reconstruction_complete",
        "source_recipe_selected", "raw_model_inputs_downloaded", "fitting_authorized"))
    assert result["model_fits_started"] == 0
    saved = (root / "receipt.json").read_bytes()
    with pytest.raises(FileExistsError):
        mod.capture(path, root, lambda *a, **k: pytest.fail("must not request"))
    assert (root / "receipt.json").read_bytes() == saved


def test_partial_responses_consume_budget_and_never_become_complete(tmp_path):
    calls = []
    def open_response(*args, **kwargs):
        calls.append(1)
        return Response(b"x" * 100)
    root = tmp_path / "capture"
    result = mod.capture(config(tmp_path, count=3, body_cap=40, total_cap=65), root, open_response)
    assert result["response_bytes_read"] == 65 and len(calls) == 2
    assert [row["outcome"] for row in result["sources"]] == ["unresolved", "unresolved", "not_requested"]
    assert not list(root.glob("*.response"))


@pytest.mark.parametrize("kind,body", [("application/octet-stream", b"GRIB"),
                                     ("application/pdf", b"<html>login</html>")])
def test_grids_and_mislabelled_documents_are_not_captured(tmp_path, kind, body):
    result = mod.capture(config(tmp_path), tmp_path / "capture", lambda *a, **k: Response(body, kind))
    assert result["captured"] == 0 and result["sources"][0]["outcome"] == "unresolved"


def test_failed_request_does_not_discard_other_evidence(tmp_path):
    calls = []
    def open_response(*args, **kwargs):
        calls.append(1)
        if len(calls) == 1:
            raise TimeoutError("fixture timeout")
        return Response()
    result = mod.capture(config(tmp_path, count=2), tmp_path / "capture", open_response)
    assert result["requested"] == 2 and result["captured"] == 1
    assert result["sources"][0]["error_type"] == "TimeoutError"


def test_incomplete_declared_body_is_unresolved_and_frozen_sources_survive_edits(tmp_path):
    path = config(tmp_path)
    response = Response()
    response.headers["Content-Length"] = "30"
    result = mod.capture(path, tmp_path / "capture", lambda *a, **k: response)
    assert result["captured"] == 0 and result["response_bytes_read"] == 8
    frozen = result["frozen_specification"]
    path.write_text("new configuration")
    assert mod.identity(frozen["path"]) == frozen
    assert mod.identity(result["frozen_script"]["path"]) == result["frozen_script"]


@pytest.mark.parametrize("status", [302, 410])
def test_bounded_error_document_is_retained_without_qualifying_source(tmp_path, status):
    body = b"service moved or retired"
    def open_response(request, **kwargs):
        raise HTTPError(request.full_url, status, "fixture status",
                        {"Content-Type": "text/html", "Location": "https://example.org/login"}, io.BytesIO(body))
    result = mod.capture(config(tmp_path), tmp_path / "capture", open_response)
    row = result["sources"][0]
    assert result["captured"] == 0 and result["requested"] == 1
    assert result["response_bytes_read"] == len(body)
    assert row["status"] == status and row["outcome"] == "unresolved"
    assert row["response_headers"]["Location"] == "https://example.org/login"
    assert Path(row["identity"]["path"]).read_bytes() == body


@pytest.mark.parametrize("failure", ["known", "unknown", "timeout"])
def test_partial_read_failure_cannot_reuse_consumed_or_unknown_budget(tmp_path, failure):
    known = failure == "known"
    calls = []
    class Broken(Response):
        def read(self, limit):
            if known:
                raise IncompleteRead(b"x" * 25, 15)
            if failure == "timeout":
                raise TimeoutError("unknown partial transport timeout")
            raise HTTPException("unknown partial transport failure")
    def open_response(*args, **kwargs):
        calls.append(1)
        return Broken() if len(calls) == 1 else Response(b"x" * 100)
    result = mod.capture(config(tmp_path, count=3, body_cap=40, total_cap=40),
                         tmp_path / "capture", open_response)
    assert result["body_budget_charged_bytes"] == 40
    assert len(calls) == (2 if known else 1)
    assert result["response_bytes_read"] == (40 if known else 0)
    assert result["sources"][-1]["outcome"] == "not_requested"


def test_frozen_spec_is_the_one_executed_if_file_changes_after_parsing(tmp_path, monkeypatch):
    path = config(tmp_path)
    original = path.read_bytes()
    original_reader = mod.read_spec
    def change_after_parse(p, raw=None):
        result = original_reader(p, raw)
        path.write_text("changed during capture")
        return result
    monkeypatch.setattr(mod, "read_spec", change_after_parse)
    result = mod.capture(path, tmp_path / "capture", lambda *a, **k: Response())
    assert result["captured"] == 1
    assert Path(result["frozen_specification"]["path"]).read_bytes() == original
    assert result["specification"]["sha256"] == result["frozen_specification"]["sha256"]


@pytest.mark.parametrize("mutate", ["duplicate", "credentials", "requests", "budget"])
def test_malformed_request_spec_is_rejected_before_mkdir(tmp_path, mutate):
    path = config(tmp_path)
    doc = json.loads(path.read_text())
    if mutate == "duplicate": doc["sources"] *= 2
    elif mutate == "credentials": doc["sources"][0]["url"] = "https://user:secret@example.org/"
    elif mutate == "requests": doc["sources"] = []
    else: doc["total_body_bytes_cap"] = True
    path.write_text(json.dumps(doc))
    with pytest.raises(ValueError):
        mod.capture(path, tmp_path / "capture", lambda *a, **k: pytest.fail("must not request"))
    assert not (tmp_path / "capture").exists()
