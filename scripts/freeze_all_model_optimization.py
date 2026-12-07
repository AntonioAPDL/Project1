#!/usr/bin/env python3
"""Freeze source and retained optimization evidence; never execute a model.

Usage: freeze_all_model_optimization.py [freeze] --runtime EXISTING --output NEW
       freeze_all_model_optimization.py verify --bundle EXISTING

The source archive is deterministic. Runtime data/fits are never copied into it.
This is an integrity snapshot, not a portable data bundle or a run launcher.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import sys
import tarfile

ROOT = Path(__file__).resolve().parents[1]
SOURCE_SUFFIXES = {".r", ".cpp", ".cc", ".c", ".h", ".hpp", ".py", ".sh"}
TEXT_SUFFIXES = SOURCE_SUFFIXES | {".json", ".yaml", ".yml", ".toml", ".md", ".tex", ".bib", ".txt"}
METADATA_SUFFIXES = {".json", ".jsonl", ".txt", ".log", ".csv", ".tsv", ".yaml", ".yml", ".rprof", ".out", ".rds", ".rdata"}
TERMINAL_STATUSES = {"process_completed", "process_failed", "empty_evidence_incomplete", "missing_artifact_incomplete",
                     "supervisor_error", "descendant_cleanup_failed", "source_changed_incomplete", "preservation_failed",
                     "time_limit_incomplete", "memory_limit_incomplete"}
STAGES = ("baseline_release.json", "G1_release.json", "Q1a_release.json", "Q1b_release.json", "final_qualification.json")
GAUSSIAN = ("ndlm_univar_keep", "ndlm_main_drop", "ndlm_main_keep")
QUANTILE = ("dqlm_univar_al", "dqlm_multivar_al_drop", "dqlm_multivar_al_keep", "exdqlm_univar", "exdqlm_multivar_drop", "exdqlm_multivar_keep")
HASH = re.compile(r"[0-9a-f]{64}\Z")
IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*\Z")


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def load_json(path):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"Duplicate JSON key: {key}")
            result[key] = value
        return result
    return json.loads(Path(path).read_text(), object_pairs_hook=unique,
                      parse_constant=lambda x: (_ for _ in ()).throw(ValueError(f"Nonfinite JSON: {x}")))


def write_json(path, value):
    Path(path).write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n")


def safe_relative(value):
    if not isinstance(value, str) or not value:
        raise ValueError(f"Unsafe relative source/archive name: {value!r}")
    path = PurePosixPath(value)
    if "\\" in value or any(ord(x) < 32 for x in value) or path.is_absolute() or any(p in ("", ".", "..") for p in value.split("/")):
        raise ValueError(f"Unsafe relative source/archive name: {value!r}")
    return value


def safe_id(value):
    if not isinstance(value, str) or not IDENTIFIER.fullmatch(value) or value in (".", ".."):
        raise ValueError(f"Unsafe or empty identifier: {value!r}")
    return value


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args], stderr=subprocess.PIPE).decode()


def selected_source(relative):
    path = PurePosixPath(safe_relative(relative))
    suffix = path.suffix.lower()
    # Generated report navigation links are not executable dependencies. Active
    # R/scripts/tests paths still undergo the strict symlink refusal below.
    if path.parts[0] == "reports" and "links" in path.parts[1:-1]:
        return False
    # Include executable dependencies wherever tracked, including unified/repro.
    return (suffix in SOURCE_SUFFIXES or
            (path.parts[0] == "config" and suffix in {".json", ".yaml", ".yml", ".toml"}) or
            (path.parts[0] == "tests" and suffix in TEXT_SUFFIXES) or
            (path.parts[:2] == ("docs", "model_audit") and suffix in TEXT_SUFFIXES) or
            (len(path.parts) == 1 and "theory" in path.name.lower() and suffix in {".md", ".tex", ".bib"}))


def file_record(path):
    path = Path(path)
    if not path.is_file():
        raise ValueError(f"Missing regular file: {path}")
    return {"sha256": sha256(path), "bytes": path.stat().st_size,
            "resolved_path": str(path.resolve(strict=True))}


def source_inventory(root):
    root = Path(root).resolve(strict=True)
    tracked = git(root, "ls-files", "-z").split("\0")
    result = []
    for relative in sorted(x for x in tracked if x and selected_source(x)):
        path = root / relative
        if path.is_symlink() or any(parent.is_symlink() for parent in path.parents if parent != root and root in parent.parents):
            raise ValueError(f"Selected source may not be a symlink: {relative}")
        info = file_record(path)
        if not Path(info["resolved_path"]).is_relative_to(root):
            raise ValueError(f"Selected source escaped checkout: {relative}")
        with path.open("rb") as stream:
            if b"\0" in stream.read(8192):
                raise ValueError(f"Binary content in selected text source: {relative}")
        result.append({"path": relative, "sha256": info["sha256"], "bytes": info["bytes"],
                       "mode": 0o755 if path.stat().st_mode & stat.S_IXUSR else 0o644})
    if not result:
        raise ValueError("Source inventory is empty")
    untracked = [x for x in git(root, "ls-files", "--others", "--exclude-standard", "-z").split("\0") if x and selected_source(x)]
    if untracked:
        raise ValueError(f"Commit or remove untracked source before freezing: {untracked}")
    dirty = set(x for args in (("diff", "--name-only", "-z"), ("diff", "--cached", "--name-only", "-z"))
                for x in git(root, *args).split("\0") if x and selected_source(x))
    if dirty:
        raise ValueError(f"Selected source tree must be committed and clean: {sorted(dirty)}")
    return result


def _no_symlink_components(path):
    path = Path(os.path.abspath(path))
    if any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError("Output path may not contain symlinks")
    return path


def output_guard(output, runtime, repo, protected):
    output = _no_symlink_components(output)
    runtime, repo = Path(runtime).resolve(strict=True), Path(repo).resolve(strict=True)
    if output.exists() or not output.parent.is_dir() or output.parent.resolve() != runtime.parent:
        raise ValueError("Output must be a new external sibling directory of the existing runtime")
    for path in [repo, runtime, *(Path(x).resolve() for x in protected)]:
        if output == path or output.is_relative_to(path) or path.is_relative_to(output):
            raise ValueError(f"Output overlaps protected source/runtime/artifact: {path}")
    safe_id(output.name)
    return output


def verify_records(records):
    if not isinstance(records, dict):
        raise ValueError("File records must be an object")
    for path, expected in records.items():
        if file_record(path) != expected:
            raise ValueError(f"File identity changed: {path}")


def checked_hash_mapping(mapping):
    if not isinstance(mapping, dict) or not mapping:
        raise ValueError("Expected a nonempty path/hash mapping")
    records = {}
    for path, expected in mapping.items():
        if not Path(path).is_absolute() or not isinstance(expected, str) or not HASH.fullmatch(expected):
            raise ValueError("Expected absolute paths with SHA256 identities")
        record = file_record(path)
        if record["sha256"] != expected:
            raise ValueError(f"Previously protected/released bytes changed: {path}")
        records[path] = record
    return records


def runtime_inventory(runtime):
    """Retain metadata plus released binary references; never archive a fit."""
    runtime = Path(runtime).resolve(strict=True)
    records, excluded_attempts = {}, []
    for receipt in sorted((runtime / "attempts").glob("*/receipt.json")):
        value = load_json(receipt)
        identities = [value.get(key, []) for key in ("owned_processes", "owned_processes_remaining")]
        if any(not isinstance(x, list) for x in identities):
            raise ValueError(f"Malformed owned-process collection: {receipt}")
        for process in identities[0] + identities[1]:
            if (not isinstance(process, dict) or not isinstance(process.get("pid"), int) or
                    not re.fullmatch(r"\d+", str(process.get("start_ticks", "")))):
                raise ValueError(f"Malformed owned-process identity: {receipt}")
            proc = Path("/proc") / str(process["pid"]) / "stat"
            try:
                fields = proc.read_text().rsplit(") ", 1)[1].split()
            except FileNotFoundError:
                continue
            if fields[0] not in {"Z", "X"} and str(process.get("start_ticks")) == fields[19]:
                raise ValueError(f"A retained attempt still has a live owned process: {receipt}")
        if value.get("status") not in TERMINAL_STATUSES or not value.get("finished_utc"):
            command = value.get("command", [])
            if not any(Path(str(x)).name == "freeze_all_model_optimization.py" for x in command):
                raise ValueError(f"Other unfinished attempt prevents final freeze: {receipt}")
            excluded_attempts.append(receipt.parent)
    for path in sorted(runtime.rglob("*")):
        relative = path.relative_to(runtime).parts
        # Supervisor-owned test scratch is ephemeral and can contain complete
        # fake repositories/bundles. Never treat it as campaign evidence.
        if len(relative) >= 3 and relative[0] == "attempts" and relative[2] == "tmp":
            continue
        if not path.is_file() or path.suffix.lower() not in METADATA_SUFFIXES:
            continue
        if path.is_symlink():
            raise ValueError(f"Runtime metadata may not be symlinked: {path}")
        if path == runtime / "control/live.json" or any(path.is_relative_to(x) for x in excluded_attempts):
            continue
        records[str(path)] = file_record(path)
        if path.name == "contracts.json":
            document = load_json(path)
            for case in document.get("contracts", {}).values():
                records.update(checked_hash_mapping(case["baseline_files"]))
    stages = {}
    for name in STAGES:
        path = runtime / name
        value = load_json(path)
        if value.get("qualified") is not True or value.get("full_data_execution_permitted") is not False:
            raise ValueError(f"Stage is not explicitly qualified/preparatory: {path}")
        stages[name] = {"file": str(path), **file_record(path),
                        "decision": value.get("decision", "not_declared")}
        if value.get("evidence"):
            records.update(checked_hash_mapping(value["evidence"]))
        if name == "baseline_release.json":
            baseline = value["baseline"]
            records.update(checked_hash_mapping({str(Path(baseline["root"]) / p): h for p, h in baseline["files"].items()}))
    return records, stages, [str(x) for x in excluded_attempts]


def package_snapshot(repo):
    config = load_json(Path(repo) / "config/quantile_replacement_preparation.json")
    path = Path(config["dependency_identity_receipt"])
    original = load_json(path)
    packages, executables, records = {}, {}, {str(path): file_record(path)}
    for name, value in sorted(original.items()):
        if Path(name).is_absolute() and isinstance(value, dict) and isinstance(value.get("sha256"), str):
            checked = checked_hash_mapping({name: value["sha256"]})
            records.update(checked)
            executables[name] = checked[name]
            continue
        if not name.startswith("dependency.") or not isinstance(value, dict):
            continue
        hashes = value.get("sha256", {})
        records.update(checked_hash_mapping(hashes))
        packages[name.removeprefix("dependency.")] = {"version": value.get("version"),
            "library_path": value.get("path"), "recorded_files": hashes}
    if not packages:
        raise ValueError("Original package identity receipt has no package identities")
    return {"scope": "Original retained installed-package identities, rechecked read-only; no installation or R invocation",
            "receipt": str(path), "packages": packages, "executables": executables}, records


def pending_handoff(config):
    cutoffs, probabilities = config.get("cutoffs"), config.get("probabilities")
    if (not isinstance(cutoffs, list) or len(cutoffs) != 5 or len(set(cutoffs)) != 5 or
            any(not isinstance(x, str) or not re.fullmatch(r"\d{8}", x) for x in cutoffs) or
            probabilities != [0.05, 0.2, 0.35, 0.5, 0.65, 0.8, 0.95] or
            set(config.get("families", [])) != set(QUANTILE)):
        raise ValueError("Pending handoff requires the declared five origins and seven-quantile/six-family design")
    status = "PENDING_DECISIONS_AND_EXPLICIT_APPROVAL"
    model_origins, slots = [], []
    for cutoff in cutoffs:
        for family in (*GAUSSIAN, *QUANTILE):
            safe_id(family)
            model_origins.append({"id": f"{cutoff}_{family}", "cutoff": cutoff, "model": family, "status": status})
            for probability in ([None] if family in GAUSSIAN else probabilities):
                suffix = "" if probability is None else f"_p{round(100 * probability):02d}"
                slots.append({"id": f"{cutoff}_{family}{suffix}", "cutoff": cutoff, "model": family,
                              "probability": probability, "status": status,
                              "execution_permitted": False, "user_approval": None, "parameters": None})
    return {"schema_version": 1, "kind": "all_nine_pending_decision_handoff",
            "execution_permitted": False, "authority_replacement_permitted": False,
            "selection_method": None, "parameter_and_input_decisions": None,
            "approval_policy": "Explicit user approval for each full-data replacement run after decisions; this bundle cannot execute runs",
            "counts": {"model_origin_rows": 45, "gaussian_fit_slots": 15, "quantile_constituent_slots": 210, "total_fit_slots": 225},
            "gaussian_quantiles": "Each Gaussian fit supplies all seven quantiles from one predictive distribution",
            "model_origins": model_origins, "slots": slots}


def write_archive(path, repo, sources):
    with tarfile.open(path, "w", format=tarfile.PAX_FORMAT) as archive:
        for item in sources:
            body = (Path(repo) / item["path"]).read_bytes()
            if hashlib.sha256(body).hexdigest() != item["sha256"]:
                raise ValueError("Source changed while building archive")
            entry = tarfile.TarInfo(item["path"])
            entry.size, entry.mode, entry.mtime = len(body), item["mode"], 0
            entry.uid = entry.gid = 0
            entry.uname = entry.gname = ""
            archive.addfile(entry, io.BytesIO(body))


def check_archive(path, sources):
    expected = {safe_relative(x["path"]): x for x in sources}
    if len(expected) != len(sources):
        raise ValueError("Duplicate source manifest member")
    seen = set()
    with tarfile.open(path, "r:") as archive:
        for entry in archive:
            name = safe_relative(entry.name)
            if name in seen or name not in expected or not entry.isfile():
                raise ValueError(f"Unknown, duplicate, or nonregular archive member: {name}")
            seen.add(name)
            value = expected[name]
            if (entry.size != value["bytes"] or entry.mode != value["mode"] or
                    entry.mtime != 0 or entry.uid != 0 or entry.gid != 0 or entry.uname or entry.gname):
                raise ValueError(f"Archive metadata drift: {name}")
            body = archive.extractfile(entry).read()
            if hashlib.sha256(body).hexdigest() != value["sha256"]:
                raise ValueError(f"Archive content drift: {name}")
    if seen != set(expected):
        raise ValueError("Missing source archive members")


def freeze(repo, runtime, output):
    repo, runtime = Path(repo).resolve(strict=True), Path(runtime).resolve(strict=True)
    protected = checked_hash_mapping(load_json(runtime / "protected_files.json"))
    output = output_guard(output, runtime, repo, protected)
    sources = source_inventory(repo)
    runtime_files, stages, excluded = runtime_inventory(runtime)
    package, dependencies = package_snapshot(repo)
    config = load_json(repo / "config/quantile_replacement_preparation.json")
    handoff = pending_handoff(config)
    output.mkdir()
    write_archive(output / "source.tar", repo, sources)
    write_json(output / "pending_handoff.json", handoff)
    write_json(output / "package_identity.json", package)
    (output / "README.md").write_text(
        "# All-model optimization integrity snapshot\n\n"
        "This archive contains tracked source, configuration, tests and theory only. "
        "Generated historical reports/**/links/** navigation links are excluded; active source symlinks are refused. "
        "Data, fitted objects and binary libraries remain at the recorded local paths. "
        "Package identities are recorded from existing local evidence and checked without installing anything.\n\n"
        "The handoff lists 15 Gaussian and 210 quantile constituent fits as pending. "
        "It selects no parameters and supplies no fit commands. Every eventual full-data replacement "
        "requires explicit user approval after the selection and input decisions.\n\n"
        "Verification checks source bytes/membership, archive members, retained evidence, package files "
        "and protected artifacts. Mutable supervisor live state and this freeze/verify attempt are excluded. "
        "The exact runtime namespace attempts/*/tmp/** is also excluded as ephemeral supervisor test scratch; "
        "attempt receipts/command logs and retained scientific outputs outside scratch remain recorded. "
        "Historical failed/inconclusive receipts are preserved; their inclusion is not a success claim.\n")
    manifest = {"schema_version": 1, "kind": "all_model_optimization_source_freeze",
                "repo_root": str(repo), "runtime_root": str(runtime),
                "git": {"commit": git(repo, "rev-parse", "HEAD").strip(),
                        "status_porcelain": git(repo, "status", "--porcelain=v1", "--untracked-files=all"),
                        "selected_source_dirty": False},
                "source_selection": "All tracked executable source extensions; config JSON/YAML/TOML; tests text; model-audit Markdown/theory; root theory Markdown",
                "source_exclusions": [{"pattern": "reports/**/links/**",
                    "reason": "Generated historical report navigation links; not active consumed source. All other selected executable source remains included and active symlinks are refused."}],
                "sources": sources, "runtime_files": runtime_files, "stage_releases": stages,
                "protected_files": protected, "dependency_files": dependencies,
                "excluded_supervisor_attempts": excluded,
                "runtime_exclusions": [{"pattern": "attempts/*/tmp/**",
                    "reason": "Ephemeral supervisor test scratch, including fake fixture repositories and bundles; not retained campaign evidence."},
                    {"pattern": "control/live.json", "reason": "Mutable supervisor live state; immutable terminal receipts remain recorded."}],
                "execution_permitted": False, "authority_replacement_permitted": False,
                "bundle_files": {name: {"sha256": sha256(output / name), "bytes": (output / name).stat().st_size}
                                 for name in ("source.tar", "pending_handoff.json", "package_identity.json", "README.md")}}
    write_json(output / "manifest.json", manifest)
    (output / "manifest.sha256").write_text(sha256(output / "manifest.json") + "  manifest.json\n")
    verify_bundle(output)
    return {"status": "pass", "source_files": len(sources), "protected_files": len(protected),
            "runtime_files": len(runtime_files), "pending_fit_slots": 225, "bundle": str(output),
            "full_data_execution_permitted": False}


def verify_bundle(bundle):
    bundle = Path(bundle).resolve(strict=True)
    if (bundle / "manifest.sha256").read_text() != sha256(bundle / "manifest.json") + "  manifest.json\n":
        raise ValueError("Manifest checksum changed")
    manifest = load_json(bundle / "manifest.json")
    if manifest.get("schema_version") != 1 or manifest.get("kind") != "all_model_optimization_source_freeze" or manifest.get("execution_permitted") is not False or manifest.get("authority_replacement_permitted") is not False:
        raise ValueError("Unknown or executable freeze manifest")
    expected_bundle = {"manifest.json", "manifest.sha256", *manifest["bundle_files"]}
    if {x.name for x in bundle.iterdir()} != expected_bundle or any(not x.is_file() or x.is_symlink() for x in bundle.iterdir()):
        raise ValueError("Unknown, missing or nonregular bundle files")
    for name, expected in manifest["bundle_files"].items():
        safe_relative(name)
        if sha256(bundle / name) != expected["sha256"] or (bundle / name).stat().st_size != expected["bytes"]:
            raise ValueError(f"Bundle file changed: {name}")
    repo = Path(manifest["repo_root"])
    if source_inventory(repo) != manifest["sources"]:
        raise ValueError("Current tracked source membership/bytes changed")
    if git(repo, "rev-parse", "HEAD").strip() != manifest["git"]["commit"]:
        raise ValueError("Source Git commit changed")
    check_archive(bundle / "source.tar", manifest["sources"])
    for key in ("runtime_files", "protected_files", "dependency_files"):
        verify_records(manifest[key])
    if pending_handoff(load_json(repo / "config/quantile_replacement_preparation.json")) != load_json(bundle / "pending_handoff.json"):
        raise ValueError("Pending-decision handoff changed")
    return {"status": "pass", "source_files": len(manifest["sources"]),
            "protected_files": len(manifest["protected_files"]), "pending_fit_slots": 225,
            "full_data_execution_permitted": False}


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0].startswith("--"):
        argv.insert(0, "freeze")
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    prepare = sub.add_parser("freeze")
    prepare.add_argument("--runtime", type=Path, required=True)
    prepare.add_argument("--output", type=Path, required=True)
    check = sub.add_parser("verify")
    check.add_argument("--bundle", type=Path, required=True)
    args = parser.parse_args(argv)
    result = freeze(ROOT, args.runtime, args.output) if args.command == "freeze" else verify_bundle(args.bundle)
    print(json.dumps(result, sort_keys=True, allow_nan=False))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, KeyError, OSError, subprocess.CalledProcessError, tarfile.TarError) as error:
        print(f"Freeze/verification refused: {error}", file=sys.stderr)
        raise SystemExit(1)
