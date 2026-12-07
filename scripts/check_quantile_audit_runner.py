#!/usr/bin/env python3
"""Exercise audit supervisor contracts with tiny Python children, never models.

Invoke through the central runner with one fresh external output directory.
The nested runtime uses its own lock and receipts; protected source/article
references are hashed but never changed. Exit status reflects this selfcheck's
contracts, while each nested receipt retains the child's actual result.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time


ROOT = Path(__file__).resolve().parents[1]

CHILD_SOURCE = '''import json, os, subprocess, sys, time
from pathlib import Path
mode = sys.argv[1]
target = Path(sys.argv[2])
if mode == "success":
    target.write_text(json.dumps({"rows":[{"id":"DUMMY","status":"pass"}]}))
elif mode == "failure":
    sys.exit(7)
elif mode == "timeout":
    leaf = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    def identity(pid):
        text = Path(f"/proc/{pid}/stat").read_text()
        return {"pid":pid,"start_ticks":text[text.rfind(")")+2:].split()[19],"pgid":os.getpgid(pid)}
    target.write_text(json.dumps({"parent":identity(os.getpid()),"descendant":identity(leaf.pid)}))
    time.sleep(60)
elif mode in ("setsid_timeout", "setsid_memory", "setsid_orphan"):
    amount = 80 * 1024 * 1024 if mode == "setsid_memory" else 0
    program = "import sys,time; buf=bytearray(int(sys.argv[1])); buf[::4096]=bytes([1])*len(buf[::4096]); time.sleep(60)"
    leaf = subprocess.Popen([sys.executable, "-c", program, str(amount)], start_new_session=True)
    def identity(pid):
        text = Path(f"/proc/{pid}/stat").read_text()
        return {"pid":pid,"start_ticks":text[text.rfind(")")+2:].split()[19],"pgid":os.getpgid(pid)}
    target.write_text(json.dumps({"parent":identity(os.getpid()),"descendant":identity(leaf.pid)}))
    if mode != "setsid_orphan": time.sleep(60)
elif mode == "empty_file":
    target.write_text("")
elif mode == "empty_rows":
    target.write_text(json.dumps({"rows":[]}))
elif mode not in ("missing", "noop"):
    raise ValueError(mode)
'''


def load_runner():
    spec = importlib.util.spec_from_file_location(
        "quantile_audit_runner_under_check", ROOT / "scripts/run_quantile_model_audit.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def process_running(pid):
    """A reparented zombie is terminated, even before init has reaped it."""
    try:
        text = Path(f"/proc/{pid}/stat").read_text()
        return text[text.rfind(")") + 2:].split()[0] != "Z"
    except FileNotFoundError:
        return False


def check(output):
    runner = load_runner()
    output = output.resolve()
    if output == ROOT or ROOT in output.parents:
        raise ValueError("Selfcheck output must be external to the source worktree")
    if output.exists() and any(output.iterdir()):
        raise ValueError("Selfcheck requires a fresh empty output directory")
    output.mkdir(parents=True, exist_ok=True)
    nested = output / "nested_runtime"
    nested.mkdir()
    protected_before = runner.protected()
    source_before = runner.sources([sys.executable, str(ROOT / "scripts/check_quantile_audit_runner.py")])
    runner.write(nested / "source_manifest.initial.json", {
        "created_utc": runner.now(), "worktree": str(ROOT),
        "inventory_scope": "synthetic supervisor control checks only; no model inventory",
        "sources": source_before, "protected": protected_before,
    })
    child = nested / "dummy_child.py"
    child.write_text(CHILD_SOURCE)
    fixture = nested / "explicit_fixture"
    fixture.mkdir()
    runner.write(fixture / "fixture_manifest.json", {"kind": "synthetic_runner_selfcheck"})
    fixture_value = fixture / "value.txt"
    fixture_value.write_text("initial-control-value\n")
    rows = []
    receipts = []

    def record(case, passed, detail, metrics):
        rows.append({"id": case, "status": "pass" if passed else "fail",
                     "scope": "supervisor control contract; no model inference",
                     "detail": detail, "metrics": metrics})

    def guarded(case, work):
        try:
            work()
        except Exception as error:
            rows.append({"id": case, "status": "error", "scope": "selfcheck harness",
                         "detail": repr(error), "metrics": {}})

    def launch(case, mode, target, expected=True, seconds=2, memory_bytes=None):
        limits = {} if memory_bytes is None else {"memory_bytes":memory_bytes}
        receipt = runner.run(nested, case,
            [sys.executable, str(child), mode, str(target), str(fixture)],
            seconds=seconds, tier="A", expected=target if expected else None, **limits)
        receipts.append(receipt)
        return receipt

    def basic(case, mode, wanted, wanted_code=None):
        path = nested / f"{case}.json"
        receipt = launch(case, mode, path)
        ok = receipt["status"] == wanted
        if wanted_code is not None:
            ok = ok and receipt.get("returncode") == wanted_code
        if mode == "success":
            ok = ok and receipt.get("artifact_valid") is True and receipt.get("evidence_counts", {}).get("pass") == 1
        record(case, ok, "Actual runner result for a bounded dummy child", {
            "status": receipt["status"], "returncode": receipt.get("returncode"),
            "artifact_valid": receipt.get("artifact_valid"),
            "evidence_counts": receipt.get("evidence_counts"),
            "receipt": str(nested / "attempts" / f"{receipt['attempt']:04d}_{case}" / "receipt.json"),
        })

    guarded("RUNNER_SUCCESS", lambda: basic("RUNNER_SUCCESS", "success", "process_completed", 0))
    guarded("RUNNER_CHILD_FAILURE", lambda: basic("RUNNER_CHILD_FAILURE", "failure", "process_failed", 7))
    guarded("RUNNER_MISSING_EVIDENCE", lambda: basic("RUNNER_MISSING_EVIDENCE", "missing", "missing_artifact_incomplete", 0))
    guarded("RUNNER_EMPTY_FILE", lambda: basic("RUNNER_EMPTY_FILE", "empty_file", "missing_artifact_incomplete", 0))
    guarded("RUNNER_EMPTY_ROWS", lambda: basic("RUNNER_EMPTY_ROWS", "empty_rows", "empty_evidence_incomplete", 0))

    def timeout_case():
        path = nested / "timeout_processes.json"
        receipt = launch("RUNNER_TIMEOUT", "timeout", path, expected=False, seconds=.8)
        processes = json.loads(path.read_text()) if path.is_file() else {}
        live = {key: process_running(identity["pid"]) for key, identity in processes.items()}
        ok = receipt["status"] == "time_limit_incomplete" and set(processes) == {"parent", "descendant"} and not any(live.values())
        record("RUNNER_TIMEOUT", ok, "Time limit terminates the dummy process group, including its descendant", {
            "status": receipt["status"], "stop_reason": receipt.get("stop_reason"),
            "charged_seconds": receipt.get("charged_seconds"), "processes": processes,
            "running_after_return": live,
        })
        # A failed control must not leak a dummy descendant. Only terminate the
        # exact recorded nested group while the runner's PID identity matches.
        group = (receipt.get("process") or {}).get("pgid")
        matching_live = [identity for key, identity in processes.items()
                         if live[key] and runner.proc_identity(identity["pid"]) == identity]
        if group and any(identity["pgid"] == group for identity in matching_live):
            os.killpg(group, signal.SIGKILL)

    guarded("RUNNER_TIMEOUT", timeout_case)

    def escaped_case(case, mode, wanted, memory_bytes=None):
        # A pre-existing sibling is an unrelated job and must remain untouched.
        sentinel=subprocess.Popen([sys.executable,"-c","import time; time.sleep(60)"],start_new_session=True)
        sentinel_identity=runner.proc_identity(sentinel.pid)
        try:
            path=nested/f"{case}.json"
            receipt=launch(case,mode,path,expected=False,seconds=1.2,memory_bytes=memory_bytes)
            processes=json.loads(path.read_text()) if path.is_file() else {}
            live={key:process_running(identity["pid"]) for key,identity in processes.items()}
            tracked=receipt.get("owned_processes",[])
            ids={(r["pid"],r["start_ticks"]) for r in tracked}
            descendant=processes.get("descendant",{})
            tracked_descendant=(descendant.get("pid"),descendant.get("start_ticks")) in ids
            groups={r["pgid"] for r in tracked}
            sentinel_untouched=sentinel.poll() is None and (sentinel_identity["pid"],sentinel_identity["start_ticks"]) not in ids
            peak=receipt.get("peak_owned_rss_mib",0)
            ok=(receipt["status"]==wanted and set(processes)=={"parent","descendant"} and
                not any(live.values()) and tracked_descendant and len(groups)>=2 and sentinel_untouched and
                receipt.get("rss_scope")=="tracked_descendants_across_process_groups" and
                not receipt.get("owned_processes_remaining"))
            if memory_bytes is not None: ok=ok and peak>memory_bytes/2**20
            record(case,ok,"Escaped-session descendants remain included in ownership, combined RSS and bounded cleanup",{
                "status":receipt["status"],"wanted_status":wanted,"processes":processes,
                "running_after_return":live,"tracked_descendant":tracked_descendant,"tracked_pgids":sorted(groups),
                "peak_owned_rss_mib":peak,"memory_limit_bytes":receipt.get("memory_limit_bytes"),
                "rss_scope":receipt.get("rss_scope"),"unrelated_sentinel_untouched":sentinel_untouched,
                "termination_actions":receipt.get("termination_actions"),"owned_processes_remaining":receipt.get("owned_processes_remaining")})
        finally:
            if sentinel.poll() is None and runner.proc_identity(sentinel.pid)==sentinel_identity:
                sentinel.terminate()
            sentinel.wait(timeout=2)

    guarded("RUNNER_SETSID_TIMEOUT",lambda:escaped_case("RUNNER_SETSID_TIMEOUT","setsid_timeout","time_limit_incomplete"))
    guarded("RUNNER_SETSID_MEMORY",lambda:escaped_case("RUNNER_SETSID_MEMORY","setsid_memory","memory_limit_incomplete",64*2**20))
    guarded("RUNNER_SETSID_ORPHAN",lambda:escaped_case("RUNNER_SETSID_ORPHAN","setsid_orphan","time_limit_incomplete"))

    def stale_case():
        path = nested / "RUNNER_SUCCESS.json"
        if not path.is_file():
            raise RuntimeError("Success artifact required for stale-expected check")
        before_hash = runner.sha(path)
        before_attempts = sorted((nested / "attempts").glob("*/receipt.json"))
        caught = None
        try:
            launch("RUNNER_STALE_EXPECTED", "success", path)
        except RuntimeError as error:
            caught = str(error)
        after_attempts = sorted((nested / "attempts").glob("*/receipt.json"))
        ok = caught is not None and "Expected evidence already exists" in caught and before_attempts == after_attempts and runner.sha(path) == before_hash
        record("RUNNER_STALE_EXPECTED", ok, "Existing evidence is refused before a child or attempt is launched", {
            "refusal": caught, "attempt_count_before": len(before_attempts),
            "attempt_count_after": len(after_attempts), "artifact_sha256": before_hash,
            "artifact_unchanged": runner.sha(path) == before_hash,
        })

    guarded("RUNNER_STALE_EXPECTED", stale_case)

    def fingerprint_case():
        target = nested / "unused_noop_target"
        first = launch("RUNNER_FINGERPRINT_FIRST", "noop", target, expected=False)
        fixture_value.write_text("changed-control-value\n")
        second = launch("RUNNER_FINGERPRINT_SECOND", "noop", target, expected=False)
        path = str(fixture_value.resolve())
        first_files = first["dependencies"]["explicit_files"]
        second_files = second["dependencies"]["explicit_files"]
        recomputed = [hashlib.sha256(json.dumps(r["dependencies"], sort_keys=True).encode()).hexdigest() for r in (first, second)]
        changes = [key for key in first["dependencies"] if first["dependencies"][key] != second["dependencies"][key]]
        ok = (first["status"] == second["status"] == "process_completed" and
              all(r["fingerprint"] == fp for r, fp in zip((first, second), recomputed)) and
              first["fingerprint"] != second["fingerprint"] and
              path in first_files and path in second_files and first_files[path] != second_files[path] and
              changes == ["explicit_files"])
        record("RUNNER_FIXTURE_FINGERPRINT", ok, "Identical command/environment fingerprints change when the explicit fixture contents change", {
            "first_fingerprint": first["fingerprint"], "second_fingerprint": second["fingerprint"],
            "changed_dependency_sections": changes, "fixture_path": path,
            "first_fixture_sha256": first_files.get(path), "second_fixture_sha256": second_files.get(path),
            "recomputed_fingerprints_match": [r["fingerprint"] == fp for r, fp in zip((first, second), recomputed)],
        })

    guarded("RUNNER_FIXTURE_FINGERPRINT", fingerprint_case)
    protected_after = runner.protected()
    source_after = runner.sources([sys.executable, str(ROOT / "scripts/check_quantile_audit_runner.py")])
    record("RUNNER_PRESERVATION", bool(protected_before) and protected_before == protected_after and source_before == source_after and
           all(r.get("sources_unchanged") and r.get("protected_unchanged") for r in receipts),
           "All nested children preserve protected references and source fingerprints", {
               "protected_before": protected_before, "protected_after": protected_after,
               "sources_unchanged": source_before == source_after,
               "nested_receipt_count": len(receipts),
               "nested_receipt_preservation": [{"case": r["case"], "sources_unchanged": r.get("sources_unchanged"),
                                                  "protected_unchanged": r.get("protected_unchanged")} for r in receipts],
           })
    result = {"schema_version": 1, "kind": "quantile_audit_runner_control_selfcheck", "rows": rows,
              "runner": {"path": str(ROOT / "scripts/run_quantile_model_audit.py"),
                         "sha256": runner.sha(ROOT / "scripts/run_quantile_model_audit.py")},
              "nested_runtime": str(nested), "nested_charged_seconds": sum(r.get("charged_seconds", 0) for r in receipts),
              "interpretation": "Dummy subprocess control evidence only. No R, models, native compilation, fitted objects or production mutations."}
    runner.write(output / "runner_contracts.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    started = time.monotonic()
    result = check(args.output)
    counts = collections.Counter(r["status"] for r in result["rows"])
    print(json.dumps({"status_counts": dict(counts), "elapsed_seconds": time.monotonic() - started,
                      "evidence": str(args.output.resolve() / "runner_contracts.json")}, sort_keys=True))
    if any(r["status"] != "pass" for r in result["rows"]):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
