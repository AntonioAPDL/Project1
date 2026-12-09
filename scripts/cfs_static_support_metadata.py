#!/usr/bin/env python3
"""Two bounded six-hourly CFS selector requests, with inherited accounting.

The default operation only prepares immutable sources. Execution requires the
frozen entry point; credentials remain inside the established guarded reader.
No subset, numerical download, source adoption or model fitting is performed.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
from pathlib import Path
import shutil
import sys
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, build_opener

NAMES = {"cfs_static_support_metadata.py", "gdex_cfs_selector_qualification.py",
         "gdex_authenticated_metadata.py", "cfs_bounded_capture.py", "manifest.json"}
DATASETS = ("d093000", "d094000")
URLS = tuple("https://gdex.ucar.edu/api/metadata/" + d + "/" for d in DATASETS)
CAP = 4 * 1024 ** 2
PHASE = "static_support_metadata_full_size_r02"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify_freeze(runtime):
    runtime = Path(runtime).resolve()
    folder = runtime / "frozen"
    records = json.loads((runtime / "source_freeze.json").read_text())
    require(len(records) == len(NAMES) and {Path(x["path"]).name for x in records} == NAMES,
            "static_metadata_freeze_scope")
    for row in records:
        p = Path(row["path"]).resolve()
        raw = p.read_bytes()
        require(p.parent == folder and len(raw) == row["bytes"] and
                hashlib.sha256(raw).hexdigest() == row["sha256"], "static_metadata_freeze_changed")
    return folder


if __name__ == "__main__" and "--execute" in sys.argv:
    try:
        _runtime = Path(sys.argv[sys.argv.index("--runtime") + 1])
        if Path(__file__).resolve().parent != verify_freeze(_runtime):
            raise ValueError("static_metadata_unfrozen_entrypoint")
    except Exception:
        print(json.dumps({"complete": False, "failure": "static_metadata_bootstrap_refused"}))
        raise SystemExit(2)

import cfs_bounded_capture as capture
import gdex_authenticated_metadata as access
import gdex_cfs_selector_qualification as selector

POLICY = dict(capture.POLICY, C=capture.PACKAGE_C_POLICY)


def tasks():
    return [dict(id="static_support_selectors_" + d, url=u, method="GET",
                 category="metadata", metadata_only=True, max_body_bytes=CAP,
                 timeout_seconds=30,
                 headers={"Accept": "application/json", "Accept-Encoding": "identity"})
            for d, u in zip(DATASETS, URLS)]


def qualify(payload, dataset):
    require(dataset in DATASETS and isinstance(payload, dict) and
            payload.get("status") == "ok" and type(payload.get("http_response")) is int and
            payload["http_response"] == 200 and payload.get("error_messages") == [] and
            not {"result", "messages", "https_response"}.intersection(payload),
            "static_metadata_success_unqualified")
    data = payload.get("data")
    require(isinstance(data, dict) and data.get("dsid") == dataset and
            data.get("subsetting_available") is True and isinstance(data.get("data"), list),
            "static_metadata_dataset_or_groups_unqualified")
    candidates = []
    for index, row in enumerate(data["data"]):
        if not isinstance(row, dict):
            continue
        levels = row.get("levels", [])
        if row.get("param") in ("LAND", "HGT", "OROG", "LSMASK") and any(
                isinstance(l, dict) and l.get("level") == "SFC" for l in levels):
            candidates.append({"row_pointer": f"/data/data/{index}", "row": row})
    return dict(dataset=dataset, groups=len(data["data"]), candidates=candidates,
                selectors_require_review=True, source_adopted=False, model_fits_started=0)


class StaticJsonResponse(access.SafeResponse):
    """Secret-safe complete JSON parsing within the observed 4 MiB ceiling."""
    def read(self, requested):
        if self.buffer is None:
            try:
                require(not self.header_refusal, "credential_bearing_header_refused")
                declared = self.headers.get("Content-Length")
                goal = int(declared) if declared is not None else CAP
                require(0 < goal <= CAP, "static_metadata_body_allowance_refused")
                chunks, count = [], 0
                while count < goal:
                    chunk = self.response.read(min(65536, goal - count))
                    require(isinstance(chunk, bytes) and len(chunk) <= min(65536, goal-count),
                            "static_metadata_reader_bound_refused")
                    if not chunk:
                        break
                    chunks.append(chunk); count += len(chunk)
                    self.accounting["wire_observed_bytes"] += len(chunk)
                require(not ((declared is not None and count != goal) or
                             (declared is None and count == CAP)),
                        "static_metadata_truncated_or_cap_limited")
                raw = b"".join(chunks)
                parsed = self.guard.json_body(raw)
                fields = parsed if isinstance(parsed, dict) else {}
                codes = [fields[n] for n in ("http_response", "https_response")
                         if type(fields.get(n)) is int]
                self.accounting["application_stop_code"] = next(
                    (c for c in (429, 403, 401) if c in codes), None)
                self.buffer = io.BytesIO(raw)
            except access.SafeMetadataError:
                raise
            except BaseException as error:
                raise access._safe_exception(error) from None
        return self.buffer.read(requested)


class StaticOpener(selector.SelectorOpener):
    """Keep the existing private response boundary and change only the URL scope."""
    def __call__(self, request, timeout=30):
        if (request.full_url not in URLS or request.get_method() != "GET" or
                request.data is not None or timeout != 30 or
                self.accounting["wire_requests"] >= 2 or
                self.accounting["application_stop_code"] is not None):
            raise access.SafeMetadataError("static_metadata_wire_scope_refused")
        headers = dict(request.header_items())
        if (set(k.lower() for k in headers) - {"accept", "accept-encoding", "user-agent"} or
                any(self.guard.contains(str(v)) for v in headers.values())):
            raise access.SafeMetadataError("static_metadata_wire_headers_refused")
        self.accounting["wire_requests"] += 1
        private_request = Request(request.full_url + "?token=" + quote(self._token, safe=""),
                                  headers=headers, method="GET")
        try:
            try:
                response = self.wire(private_request, timeout=30)
            except HTTPError as error:
                response = error
            return StaticJsonResponse(response, self.guard, self.accounting, request.full_url)
        except access.SafeMetadataError:
            raise
        except BaseException as error:
            raise access._safe_exception(error) from None


def prepare(runtime, parent, source_directory=None):
    runtime = Path(runtime).resolve()
    require(not (runtime / "frozen").exists(), "static_metadata_preparation_exists")
    runtime.mkdir(parents=True, exist_ok=True)
    # Offline fork only; this import is intentionally absent from live execution.
    from run_cfs_fixed_day_campaign import fork_preserved
    fork = fork_preserved(parent, runtime)
    manifest = dict(kind="cfs_static_support_metadata", schema=1, tasks=tasks(),
                    parent=fork["parent"], purpose="native_LAND_surface_HGT_support",
                    native_download=False, subset_submission=False, source_adopted=False,
                    model_fits_started=0, automatic_retries=0, maximum_wire_requests=2)
    access.immutable_json(runtime / "manifest.json", manifest)
    folder = runtime / "frozen"
    folder.mkdir()
    scripts = Path(source_directory or Path(__file__).resolve().parent)
    for name in sorted(NAMES - {"manifest.json"}):
        shutil.copyfile(scripts / name, folder / name)
    shutil.copyfile(runtime / "manifest.json", folder / "manifest.json")
    access.immutable_json(runtime / "source_freeze.json",
                          [access.identity(folder / name) for name in sorted(NAMES)])
    verify_freeze(runtime)
    return dict(prepared=True, network_requests=0, credential_reads=0,
                entrypoint=str(folder / Path(__file__).name))


def execute(runtime, token_file=None, *, token=None, wire=None):
    runtime = Path(runtime).resolve()
    folder = verify_freeze(runtime)
    manifest = access.read_json(folder / "manifest.json")
    require(manifest["tasks"] == tasks() and not manifest["native_download"] and
            not manifest["subset_submission"] and manifest["automatic_retries"] == 0,
            "static_metadata_manifest_changed")
    for row in manifest["parent"]:
        access.verify(row)
    if wire is None:
        require(all(Path(m.__file__).resolve().parent == folder for m in
                    (sys.modules[__name__], capture, access, selector)),
                "static_metadata_live_sources_not_frozen")
    require(not (runtime / "receipt.json").exists(), "static_metadata_execution_closed")
    collector = capture.BoundedCapture(runtime / "capture", policy=POLICY)
    before = collector.summary()
    require(not before["hosts"].get("gdex.ucar.edu", {}).get("blocked"),
            "static_metadata_host_closed")
    collector.register_manifest(PHASE, tasks(), "C")
    private = token if token is not None else access.read_private_token(token_file)
    opener = StaticOpener(private, wire=wire)
    collector.opener = opener
    results, failure = [], None
    for dataset, task in zip(DATASETS, tasks()):
        try:
            body, _ = collector.fetch(task)
            row = qualify(opener.guard.json_body(body), dataset)
            row["body"] = access.identity(collector.response_path(task))
            results.append(row)
        except BaseException as error:
            failure = (str(error) if isinstance(error, access.SafeMetadataError)
                       else "static_metadata_capture_or_qualification_stopped")
            break
    if opener.accounting["application_stop_code"] == 429:
        with collector._state() as state:
            state["hosts"].setdefault("gdex.ucar.edu", {}).update(
                blocked=True, reason="application_HTTP429", last_failure_utc=capture.now())
    receipt = dict(kind="cfs_static_support_metadata_execution", at_utc=capture.now(),
                   complete=len(results) == 2 and failure is None, failure=failure,
                   results=results, before=before, after=collector.summary(),
                   wire=opener.accounting, source_adopted=False, model_fits_started=0)
    access.immutable_json(runtime / "receipt.json", receipt)
    return {k: receipt[k] for k in ("complete", "failure", "wire", "source_adopted")}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", type=Path, required=True)
    parser.add_argument("--parent", type=Path)
    parser.add_argument("--token-file", type=Path)
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    result = execute(args.runtime, args.token_file) if args.execute else prepare(args.runtime, args.parent)
    print(json.dumps(result))
    return 0 if result.get("prepared", result.get("complete")) else 2


if __name__ == "__main__":
    raise SystemExit(main())
