"""Isolated source/evidence fixtures only; never invoke R or a model."""
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import tarfile

import pytest

SPEC = importlib.util.spec_from_file_location(
    "freeze_all_model_optimization", Path(__file__).resolve().parents[2] / "scripts/freeze_all_model_optimization.py")
freeze = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(freeze)


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value))


def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args], stderr=subprocess.PIPE)


@pytest.fixture
def fixture(tmp_path):
    repo, runtime = tmp_path / "repo", tmp_path / "runtime"
    repo.mkdir(); runtime.mkdir()
    for relative, text in {
        "R/a.R": "a <- 1\n", "root_science.r": "x <- 2\n",
        "other/dependency.py": "x = 3\n", "scripts/unified_run.R": "y <- 4\n",
        "tests/testthat/test_fixture.R": "stopifnot(TRUE)\n",
        "docs/model_audit/all_model_optimization_report.md": "Fixture report\n",
        "docs/model_audit/quantile_theory.tex": "Fixture theory\n",
        "theory_spec_checklist.md": "Fixture checklist\n",
        "data/excluded.csv": "x\n1\n", "data/excluded.rds": "not archived\n",
    }.items():
        path = repo / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    historical = repo / "reports/historical/links/launch_no_cleanup.sh"
    historical.parent.mkdir(parents=True)
    historical.symlink_to(repo / "scripts/unified_run.R")
    package_file = tmp_path / "package" / "DESCRIPTION"
    package_file.parent.mkdir(); package_file.write_text("Version: fixture\n")
    identity = tmp_path / "dependency_identity.json"
    executable = tmp_path / "fixture_Rscript"; executable.write_text("fixture executable identity\n")
    write_json(identity, {"dependency.fixture": {"version": "fixture", "path": str(package_file.parent),
               "sha256": {str(package_file): freeze.sha256(package_file)}},
               str(executable): {"sha256": freeze.sha256(executable)}})
    config = {"cutoffs": ["20210123", "20211112", "20211221", "20220511", "20221225"],
              "probabilities": [0.05, 0.2, 0.35, 0.5, 0.65, 0.8, 0.95],
              "families": list(freeze.QUANTILE), "dependency_identity_receipt": str(identity)}
    write_json(repo / "config/quantile_replacement_preparation.json", config)
    protected = tmp_path / "protected.txt"; protected.write_text("authority stays\n")
    write_json(runtime / "protected_files.json", {str(protected): freeze.sha256(protected)})
    evidence = runtime / "qualification" / "evidence.json"
    write_json(evidence, {"rows": [{"id": "fixture", "status": "pass"}]})
    for name in freeze.STAGES:
        release = {"qualified": True, "full_data_execution_permitted": False,
                   "evidence": {str(evidence): freeze.sha256(evidence)}}
        if name == "baseline_release.json":
            release["baseline"] = {"root": str(repo), "files": {"R/a.R": freeze.sha256(repo / "R/a.R")}}
        if name == "Q1b_release.json":
            release["decision"] = "rejected_reverted"
        write_json(runtime / name, release)
    write_json(runtime / "attempts/0001_failed/receipt.json", {
        "status": "time_limit_incomplete", "finished_utc": "fixture", "owned_processes": [],
        "owned_processes_remaining": [], "returncode": 1})
    git(repo, "init", "-q")
    git(repo, "config", "user.name", "Fixture")
    git(repo, "config", "user.email", "fixture@example.invalid")
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "fixture")
    return {"repo": repo, "runtime": runtime, "output": tmp_path / "snapshot",
            "protected": protected, "package": package_file, "config": config}


def make_bundle(fixture):
    return freeze.freeze(fixture["repo"], fixture["runtime"], fixture["output"])


def test_freeze_and_verify_preserve_pending_all_nine_and_failed_history(fixture):
    before = (fixture["repo"] / "config/quantile_replacement_preparation.json").read_bytes()
    result = make_bundle(fixture)
    assert result["status"] == "pass" and result["pending_fit_slots"] == 225
    handoff = freeze.load_json(fixture["output"] / "pending_handoff.json")
    assert len(handoff["slots"]) == 225 and len(handoff["model_origins"]) == 45
    assert sum(x["probability"] is None for x in handoff["slots"]) == 15
    assert all(x["execution_permitted"] is False and x["parameters"] is None and x["user_approval"] is None for x in handoff["slots"])
    assert "command" not in json.dumps(handoff)
    manifest = freeze.load_json(fixture["output"] / "manifest.json")
    assert manifest["stage_releases"]["Q1b_release.json"]["decision"] == "rejected_reverted"
    assert len(freeze.load_json(fixture["output"] / "package_identity.json")["executables"]) == 1
    assert str(fixture["runtime"] / "attempts/0001_failed/receipt.json") in manifest["runtime_files"]
    with tarfile.open(fixture["output"] / "source.tar") as archive:
        names = archive.getnames()
    assert "other/dependency.py" in names
    assert "docs/model_audit/quantile_theory.tex" in names
    assert not any(x.startswith("data/") for x in names)
    assert not any(x.startswith("reports/historical/links/") for x in names)
    assert manifest["source_exclusions"][0]["pattern"] == "reports/**/links/**"
    assert before == (fixture["repo"] / "config/quantile_replacement_preparation.json").read_bytes()
    assert freeze.verify_bundle(fixture["output"])["status"] == "pass"


def test_archive_is_deterministic(fixture):
    sources = freeze.source_inventory(fixture["repo"])
    a, b = fixture["runtime"] / "a.tar", fixture["runtime"] / "b.tar"
    freeze.write_archive(a, fixture["repo"], sources)
    freeze.write_archive(b, fixture["repo"], sources)
    assert a.read_bytes() == b.read_bytes()


def test_supervisor_scratch_changes_and_cleanup_do_not_change_retained_evidence(fixture):
    scratch = fixture["runtime"] / "attempts/0001_failed/tmp/pytest-fixture"
    scratch.mkdir(parents=True)
    disposable = scratch / "contracts.json"
    disposable.write_text("ephemeral fake metadata, deliberately not campaign JSON\n")
    linked = scratch / "linked.json"; linked.symlink_to(fixture["protected"])
    make_bundle(fixture)
    manifest = freeze.load_json(fixture["output"] / "manifest.json")
    assert all(not Path(x).is_relative_to(scratch) for x in manifest["runtime_files"])
    assert manifest["runtime_exclusions"][0]["pattern"] == "attempts/*/tmp/**"
    assert str(fixture["runtime"] / "attempts/0001_failed/receipt.json") in manifest["runtime_files"]
    disposable.write_text("changed scratch\n")
    assert freeze.verify_bundle(fixture["output"])["status"] == "pass"
    disposable.unlink(); linked.unlink(); scratch.rmdir()
    assert freeze.verify_bundle(fixture["output"])["status"] == "pass"


@pytest.mark.parametrize("change", ["modify", "delete", "new_tracked", "new_untracked"])
def test_source_changes_refuse_verification(fixture, change):
    make_bundle(fixture)
    source = fixture["repo"] / "R/a.R"
    if change == "modify": source.write_text("a <- 2\n")
    elif change == "delete": source.unlink()
    else:
        added = fixture["repo"] / "R/new.R"; added.write_text("new <- 1\n")
        if change == "new_tracked": git(fixture["repo"], "add", "R/new.R")
    with pytest.raises(ValueError): freeze.verify_bundle(fixture["output"])


@pytest.mark.parametrize("key", ["protected", "package", "evidence"])
def test_retained_identity_drift_fails(fixture, key):
    make_bundle(fixture)
    path = fixture["runtime"] / "qualification/evidence.json" if key == "evidence" else fixture[key]
    path.write_text("changed\n")
    with pytest.raises(ValueError, match="identity changed"): freeze.verify_bundle(fixture["output"])


def test_manifest_checksum_and_unknown_bundle_members_rejected(fixture):
    make_bundle(fixture)
    (fixture["output"] / "unexpected.txt").write_text("unknown")
    with pytest.raises(ValueError, match="Unknown, missing"): freeze.verify_bundle(fixture["output"])
    (fixture["output"] / "unexpected.txt").unlink()
    (fixture["output"] / "manifest.json").write_text("{}")
    with pytest.raises(ValueError, match="Manifest checksum"): freeze.verify_bundle(fixture["output"])


@pytest.mark.parametrize("variant", ["unknown", "duplicate", "missing", "unsafe", "symlink"])
def test_archive_closed_membership_and_paths(fixture, variant):
    sources = freeze.source_inventory(fixture["repo"])
    archive = fixture["runtime"] / "bad.tar"
    chosen = sources[0]
    with tarfile.open(archive, "w") as output:
        entries = sources[:-1] if variant == "missing" else sources
        for item in entries:
            body = (fixture["repo"] / item["path"]).read_bytes()
            entry = tarfile.TarInfo(item["path"]); entry.size = len(body); entry.mode = item["mode"]
            output.addfile(entry, io.BytesIO(body))
        if variant != "missing":
            name = {"unknown": "unknown.R", "duplicate": chosen["path"], "unsafe": "../escape.R", "symlink": "linked.R"}[variant]
            entry = tarfile.TarInfo(name)
            if variant == "symlink": entry.type = tarfile.SYMTYPE; entry.linkname = chosen["path"]
            output.addfile(entry, io.BytesIO(b""))
    with pytest.raises(ValueError): freeze.check_archive(archive, sources)


@pytest.mark.parametrize("variant", ["existing", "repo", "runtime", "nested", "symlink"])
def test_output_requires_absent_external_sibling(fixture, variant):
    output = fixture["output"]
    if variant == "existing": output.mkdir()
    elif variant == "repo": output = fixture["repo"] / "snapshot"
    elif variant == "runtime": output = fixture["runtime"] / "snapshot"
    elif variant == "nested":
        parent = output.parent / "nested"; parent.mkdir(); output = parent / "snapshot"
    else:
        link = output.parent / "linked"; link.symlink_to(fixture["runtime"], target_is_directory=True); output = link / "snapshot"
    with pytest.raises(ValueError): freeze.output_guard(output, fixture["runtime"], fixture["repo"], [fixture["protected"]])


def test_unqualified_stage_or_changed_protected_bytes_prevent_freeze(fixture):
    release = fixture["runtime"] / "G1_release.json"
    value = freeze.load_json(release); value["qualified"] = False; write_json(release, value)
    with pytest.raises(ValueError, match="not explicitly qualified"): make_bundle(fixture)
    assert not fixture["output"].exists()
    value["qualified"] = True; write_json(release, value)
    fixture["protected"].write_text("changed")
    with pytest.raises(ValueError, match="protected/released"): make_bundle(fixture)


def test_unfinished_attempt_is_not_misreported_as_terminal(fixture):
    write_json(fixture["runtime"] / "attempts/0002_active/receipt.json", {
        "status": "running", "command": ["Rscript", "scripts/anything.R"], "owned_processes": []})
    with pytest.raises(ValueError, match="unfinished"): make_bundle(fixture)


@pytest.mark.parametrize("relative", ["R/a.R", "scripts/unified_run.R"])
def test_selected_source_symlink_and_git_commit_drift_rejected(fixture, relative):
    make_bundle(fixture)
    git(fixture["repo"], "commit", "--allow-empty", "-qm", "metadata change")
    with pytest.raises(ValueError, match="Git commit"): freeze.verify_bundle(fixture["output"])
    source = fixture["repo"] / relative; source.unlink(); source.symlink_to(fixture["protected"])
    with pytest.raises(ValueError, match="symlink"): freeze.source_inventory(fixture["repo"])


@pytest.mark.parametrize("value", ["", "..", "../escape", "/absolute", "with space", "a/b"])
def test_unsafe_ids_refused(value):
    with pytest.raises(ValueError): freeze.safe_id(value)


def test_duplicate_json_and_production_cli_are_unavailable(tmp_path):
    path = tmp_path / "duplicate.json"; path.write_text('{"x":1,"x":2}')
    with pytest.raises(ValueError, match="Duplicate"): freeze.load_json(path)
    with pytest.raises(SystemExit): freeze.main(["freeze", "--runtime", str(tmp_path), "--output", str(tmp_path / "new"), "--full-data"])
