#!/usr/bin/env python3
"""Durable post-fit article staging; never merge or push an article branch."""
import argparse
import datetime
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
CONTROL = HERE.parent
CAMPAIGN = CONTROL.parent
STATUS = HERE / "status.json"
EVENTS = HERE / "events.jsonl"
ACTIVE_CHILD = None


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def read(path):
    return json.loads(Path(path).read_text())


def dump(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + ".tmp")
    with temp.open("w") as stream:
        json.dump(data, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temp, path)


def sha(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def require(ok, text):
    if not ok:
        raise RuntimeError(text)


def event(event_name, **details):
    value = dict(time=now(), event=event_name, **details)
    with EVENTS.open("a") as stream:
        stream.write(json.dumps(value, sort_keys=True) + "\n")
        stream.flush()
        os.fsync(stream.fileno())
    print(json.dumps(value, sort_keys=True), flush=True)


def workflow(stage, state, **details):
    # This file is separate from the fit supervisor's exclusively owned status.
    path = CONTROL / "workflow_status.json"
    with (HERE / "workflow_status.lock").open("a") as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        value = read(path)
        record = value["stages"][str(stage)]
        record.update(state=state, followup_status=str(STATUS), **details)
        value["updated_utc"] = now()
        dump(path, value)


def state(name, **details):
    previous = read(STATUS) if STATUS.exists() else {}
    previous.update(state=name, updated_utc=now(), **details)
    dump(STATUS, previous)


def child_env():
    value = {k: v for k, v in os.environ.items() if not k.startswith(("NDLM_", "DISC_", "UNIFIED_", "UNIV_", "MODEL_AUDIT_"))}
    value.update(OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1",
                 PYTHONDONTWRITEBYTECODE="1", GIT_TERMINAL_PROMPT="0")
    return value


def command(name, argv, cwd, timeout=1800):
    global ACTIVE_CHILD
    log = HERE / "logs" / (name + ".log")
    log.parent.mkdir(exist_ok=True)
    require(not log.exists(), "Existing command evidence is preserved; manual review is required: " + str(log))
    event("command_start", name=name, argv=[str(x) for x in argv], cwd=str(cwd), log=str(log))
    started = time.monotonic()
    with log.open("w") as stream:
        ACTIVE_CHILD = subprocess.Popen([str(x) for x in argv], cwd=cwd, env=child_env(), stdout=stream,
                                        stderr=subprocess.STDOUT, start_new_session=True)
        try:
            code = ACTIVE_CHILD.wait(timeout=timeout)
        except BaseException:
            try:
                os.killpg(ACTIVE_CHILD.pid, signal.SIGTERM)
                ACTIVE_CHILD.wait(timeout=10)
            except (ProcessLookupError, subprocess.TimeoutExpired):
                try:
                    os.killpg(ACTIVE_CHILD.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            raise
        finally:
            ACTIVE_CHILD = None
    event("command_complete", name=name, returncode=code, elapsed_seconds=time.monotonic()-started, log=str(log))
    require(code == 0, "Command failed; retained log requires review: " + str(log))


def process_present(pidfile, marker):
    if not pidfile.exists():
        return True  # Explicit terminal statuses remain the main evidence.
    value = pidfile.read_text().strip()
    try:
        pid = int(value)
        cmdline = Path("/proc") / str(pid) / "cmdline"
        return cmdline.is_file() and marker in cmdline.read_bytes().replace(b"\0", b" ").decode(errors="replace")
    except (ValueError, OSError):
        return False


def wait_for_complete(config):
    deadline = time.monotonic() + config.get("maximum_wait_hours", 48) * 3600
    missing_supervisor = 0
    last = None
    while True:
        fits = read(CONTROL / "status.json")
        accepted = [r for r,v in fits["cases"].items() if v.get("status") == "accepted"]
        mcfile = CONTROL / "mc/followup_status.json"
        mc = read(mcfile) if mcfile.exists() else {}
        portable_file = CONTROL / "portable_forecasts/status.json"
        portable = read(portable_file) if portable_file.exists() else {}
        snapshot = (fits.get("state"), len(accepted), mc.get("state"), portable.get("state"), portable.get("exported_verified", 0))
        state("waiting_for_fits_monte_carlo_and_portable_exports", accepted=len(accepted), campaign_state=snapshot[0], monte_carlo_state=snapshot[2], portable_export_state=snapshot[3], portable_verified=snapshot[4])
        if snapshot != last:
            event("prerequisite_update", campaign_state=snapshot[0], accepted=len(accepted), monte_carlo_state=snapshot[2], portable_export_state=snapshot[3], portable_verified=snapshot[4])
            last = snapshot
        require(fits.get("state") not in ("needs_review", "interrupted_retained"), "Fitting campaign requires review")
        require(mc.get("state") not in ("needs_review", "stopped_for_campaign_review"), "Monte Carlo follow-up requires review")
        require(portable.get("state") not in ("needs_review", "stopped_for_campaign_review"), "Portable forecast exporter requires review")
        if fits.get("state") == "complete" and len(accepted) == 15 and mc.get("state") == "complete" and portable.get("state") == "complete":
            require(mc.get("all_frozen_mc_and_actual_cache_checks_completed") is True, "Monte Carlo completion gate is incomplete")
            require(portable.get("accepted") == portable.get("exported_verified") == 15 and
                    portable.get("all_exact_regeneration_without_full_fit") is True,
                    "Portable forecast completion gate is incomplete")
            return fits
        if len(accepted) < 15 and not process_present(CONTROL / "supervisor.pid", "gaussian_refit_campaign.py"):
            missing_supervisor += 1
        else:
            missing_supervisor = 0
        require(missing_supervisor < 3, "Fit supervisor is absent while the campaign remains incomplete")
        require(time.monotonic() < deadline, "Bounded prerequisite monitoring reached its deadline")
        time.sleep(config.get("poll_seconds", 20))


def verify_mc_and_sources(article, fits):
    promotion = promotion_module(article)
    paths, acceptance_summary = promotion.monte_carlo_sources(CAMPAIGN, fits["cases"])
    expected = set(fits["cases"])
    frozen = read(CONTROL / "mc/all_accepted.json")
    actual = read(CONTROL / "mc/all_accepted.actual_cache.json")
    require(frozen.get("completed") is True and frozen.get("successful_cases") == 15 and set(frozen["cases"]) == expected,
            "Full frozen-model Monte Carlo report does not cover fifteen cases")
    require(actual.get("completed") is True and set(actual["cases"]) == expected, "Actual-cache Monte Carlo report does not cover fifteen cases")
    failures = []
    for rid in sorted(expected):
        f, a = frozen["cases"][rid], actual["cases"][rid]
        acceptance = read(CONTROL / "acceptance" / (rid + ".json"))
        metadata = read(CONTROL / "predictions" / (rid + ".json"))
        if not (f.get("computation_completed") is True and f.get("primary_change_at_most_one_percent") is True and
                a.get("completed") is True and a.get("exact_regeneration_identical") is True and
                a.get("actual_primary_change_at_most_one_percent") is True):
            failures.append(rid)
        require(a["actual_cache_sha256"] == metadata["prediction_sha256"] == sha(metadata["prediction_path"]), "Accepted prediction or Monte Carlo cache hash changed: " + rid)
        require(a["fit_sha256"] == acceptance["fit_sha256"] == sha(acceptance["fit_path"]), "Accepted full fit or Monte Carlo fit hash changed: " + rid)
        require(acceptance.get("numerical_complete") is True and acceptance.get("input_equivalence_verified") is True, "Unaccepted fit: " + rid)
    dump(HERE / "monte_carlo_acceptance.json", dict(**acceptance_summary, failed_stability_cases=failures,
         frozen_report=str(CONTROL / "mc/all_accepted.json"), actual_cache_report=str(CONTROL / "mc/all_accepted.actual_cache.json")))
    require(not failures, "Monte Carlo stability requires root review for: " + ", ".join(failures))


def archive_fits(config, fits):
    archive = Path(config["archive_root"])
    archive.mkdir(parents=True, exist_ok=True)
    index = archive / "archive_manifest.json"
    prior_path = config.get("previous_archive_acceptance")
    if prior_path:
        # A retry must preserve completed archival evidence from the failed
        # attempt. Revalidate its existing copies instead of rewriting its index.
        prior = read(prior_path)
        require(prior.get("passed") is True and prior.get("copies") == 15 and prior.get("originals_retained") is True and
                Path(prior["manifest"]).resolve() == index.resolve() and sha(index) == prior["manifest_sha256"],
                "The previous completed archive proof changed")
        records = read(index)["fits"]
        require(set(records) == set(fits["cases"]), "Prior archive does not cover the accepted campaign")
        for rid, record in records.items():
            accepted = read(CONTROL / "acceptance" / (rid + ".json"))
            source, copied = Path(record["source"]), Path(record["archived_copy"])
            require(source.resolve() == Path(accepted["fit_path"]).resolve() and
                    copied.resolve() == (archive / "fits" / (rid + ".RData")).resolve() and
                    record["sha256"] == accepted["fit_sha256"] == sha(copied) and
                    source.is_file() and source.stat().st_size == copied.stat().st_size == record["bytes"],
                    "Previously archived fit identity changed: " + rid)
        require(sum(r["bytes"] for r in records.values()) <= config.get("maximum_archive_gib", 20) * 2**30 and
                shutil.disk_usage(archive).free >= config.get("disk_reserve_gib", 20) * 2**30,
                "Reused archive exceeds its storage budget or reserve")
        dump(HERE / "archive_acceptance.json", dict(**prior, reused_verified_archive=True,
             original_manifest_preserved=True, reverified_at=now(), previous_archive_proof=str(prior_path)))
        event("completed_archive_reverified", copies=15, manifest=str(index), manifest_sha256=sha(index))
        return
    records = read(index).get("fits", {}) if index.exists() else {}
    sources = {rid: read(CONTROL / "acceptance" / (rid + ".json")) for rid in sorted(fits["cases"])}
    total = sum(Path(a["fit_path"]).stat().st_size for a in sources.values())
    require(total <= config.get("maximum_archive_gib", 20) * 2**30, "Full-fit archive exceeds the declared 20 GiB archive budget")
    required = sum(Path(a["fit_path"]).stat().st_size for rid,a in sources.items() if not (archive / "fits" / (rid + ".RData")).exists())
    reserve = config.get("disk_reserve_gib", 20) * 2**30
    require(shutil.disk_usage(archive).free >= required + reserve, "Insufficient archive disk space with the 20 GiB reserve")
    (archive / "fits").mkdir(exist_ok=True)
    for rid, acceptance in sources.items():
        source = Path(acceptance["fit_path"])
        target = archive / "fits" / (rid + ".RData")
        expected = acceptance["fit_sha256"]
        require(sha(source) == expected, "Source fit changed before archival: " + rid)
        if target.exists():
            require(sha(target) == expected, "Existing archive differs and was preserved: " + str(target))
        else:
            temp = target.with_suffix(".RData.part")
            require(not temp.exists(), "Partial archive is preserved for review: " + str(temp))
            with source.open("rb") as src, temp.open("xb") as dst:
                shutil.copyfileobj(src, dst, length=8*1024*1024)
                dst.flush(); os.fsync(dst.fileno())
            require(sha(temp) == expected, "Archive copy hash differs: " + rid)
            os.replace(temp, target)
        records[rid] = dict(source=str(source), archived_copy=str(target), sha256=expected,
                            bytes=source.stat().st_size, original_retained=source.is_file())
        dump(index, dict(schema=1, campaign_root=str(CAMPAIGN), verified_at=now(), source_fits_deleted=False, fits=records))
        event("fit_archived", run_id=rid, source=str(source), archive=str(target), bytes=records[rid]["bytes"])
    require(len(records) == 15, "Archive does not contain all fifteen verified full fits")
    dump(HERE / "archive_acceptance.json", dict(passed=True, manifest=str(index), manifest_sha256=sha(index),
          copies=15, originals_retained=True, archived_bytes=sum(v["bytes"] for v in records.values()),
          maximum_archive_gib=config.get("maximum_archive_gib",20), disk_reserve_gib=config.get("disk_reserve_gib",20)))


def promotion_module(article):
    spec = importlib.util.spec_from_file_location("article_gaussian_promotion", article / "scripts/promote_gaussian_refits.py")
    promotion = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(promotion)
    return promotion


def verify_portable_exports(article, fits):
    # Reuse the pinned article's read-only source/lineage validator. The export
    # supervisor owns generation and independent R regeneration, not this task.
    promotion = promotion_module(article)
    records = promotion.portable_distributions(CAMPAIGN, fits["cases"])
    require(len(records) == 15, "Portable forecast validation is incomplete")
    dump(HERE / "portable_forecast_acceptance.json", dict(passed=True, verified_cases=15,
          full_fit_loaded_for_regeneration=False, historical_arrays_included=False,
          status_path=str(CONTROL / "portable_forecasts/status.json"),
          status_sha256=sha(CONTROL / "portable_forecasts/status.json"), cases=records))
    event("portable_forecasts_verified", verified_cases=15)


def root_review_prompt(config, passed, reason=None):
    article = Path(config["article_worktree"])
    prompt = "# Root review task: Gaussian article replacement\n\n"
    prompt += "The runtime-only follow-up has stopped for root review. No main branch or remote was changed.\n\n"
    prompt += "Article worktree: `" + str(article) + "`.\n\n"
    if passed:
        prompt += "All fifteen corrected fits, full frozen-model Monte Carlo checks, exact current-cache regeneration, fifteen portable forecast distributions verified without full fits, hash-verified full-fit archive copies, independent scoring, non-Gaussian preservation checks, article tests and compilation passed.\n\n"
        prompt += "Review `artifacts/gaussian_refit_revision/claims.json`, `publication_manifest.csv`, comparisons and diagnostic summaries in the worktree. Inspect the rendered score/interval tables and `" + str(HERE / "build/main/main.pdf") + "`. Source and result hashes are in the import manifest and build report.\n\n"
        prompt += "Review the diff, commit the verified article branch, fetch origin again, merge any genuine new Overleaf changes, rerun checks and the external pre-push ancestry guard, then merge/push the article and update workflow stage 8 to complete. User authorization already covers this; do not ask for another approval.\n"
    else:
        prompt += "Resolve the preserved failure before any article promotion: " + str(reason) + ".\n\n"
        prompt += "Read status.json, events.jsonl and command logs in this directory. Preserve existing accepted fits, source freeze, Monte Carlo evidence and original article history. Use a new reviewed follow-up attempt rather than overwriting failed command evidence.\n"
    (HERE / "ROOT_REVIEW_TASK.md").write_text(prompt)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, default=HERE / "config.json")
    args = parser.parse_args()
    config = read(args.config)
    lock = (HERE / "controller.lock").open("a")
    fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    dump(HERE / "process.json", dict(pid=os.getpid(), started_utc=now(), controller_sha256=sha(__file__), config_sha256=sha(args.config)))
    article = Path(config["article_worktree"])
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=article, text=True).strip()
    require(head == config["article_commit"], "Article preparation commit differs from the pinned follow-up")
    require(not subprocess.check_output(["git", "status", "--porcelain"], cwd=article, text=True).strip(), "Article worktree is not clean before the follow-up")
    workflow(7, "waiting_for_accepted_fits_monte_carlo_and_portable_exports")
    workflow(8, "prepared_waiting_for_archive_and_article_review")
    event("controller_started", pid=os.getpid(), article_commit=head)
    try:
        fits = wait_for_complete(config)
        require(subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=article, text=True).strip() == config["article_commit"], "Article preparation commit changed while waiting")
        require(not subprocess.check_output(["git", "status", "--porcelain"], cwd=article, text=True).strip(), "Article source changed while waiting")
        state("verifying_monte_carlo_and_frozen_sources")
        verify_mc_and_sources(article, fits)
        verify_portable_exports(article, fits)
        workflow(8, "archiving_verified_full_fits")
        state("archiving_full_fits")
        archive_fits(config, fits)
        workflow(7, "in_progress_independent_article_regeneration")
        state("importing_article")
        command("01-import", [sys.executable, "scripts/promote_gaussian_refits.py", "--campaign-root", CAMPAIGN], article)
        commands = [
            ("02-import-check", [sys.executable, "scripts/promote_gaussian_refits.py", "--check"]),
            ("03-tests", [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-q"]),
            ("04-package-check", [sys.executable, "scripts/publication_package.py", "--check"]),
            ("05-historical-no-refit-preservation", [sys.executable, "scripts/no_refit_revision.py", "--check"]),
            ("06-historical-comment2-preservation", [sys.executable, "scripts/comment2_revision.py", "--check"]),
            ("07-predictive-figure-check", [sys.executable, "scripts/predictive_synthesis_figures.py", "--check"]),
            ("07b-portable-forecast-check", ["Rscript", "--vanilla", "scripts/verify_gaussian_portable_forecasts.R", article / "artifacts/gaussian_refit_revision", HERE / "portable_article_regeneration.json"]),
            ("08-diff-check", ["git", "diff", "--check"]),
            ("09-compile", [sys.executable, "scripts/publication_package.py", "--build-dir", HERE / "build"]),
        ]
        for name, argv in commands:
            state("verifying_article", current_command=name)
            command(name, argv, article)
        build = read(HERE / "build/package_build_summary.json")
        require(build.get("passed") is True, "Article compilation report failed")
        workflow(7, "complete", independent_scores_and_preservation_passed=True, tests_log=str(HERE / "logs/03-tests.log"), build_report=str(HERE / "build/package_build_summary.json"))
        workflow(8, "archive_complete_awaiting_root_review", archive_manifest=str(Path(config["archive_root"]) / "archive_manifest.json"), root_review_task=str(HERE / "ROOT_REVIEW_TASK.md"), main_or_remote_changed=False)
        root_review_prompt(config, True)
        state("needs_root_review", article_verified=True, archive_verified=True, main_or_remote_changed=False,
              review_prompt=str(HERE / "ROOT_REVIEW_TASK.md"), build_report=str(HERE / "build/package_build_summary.json"))
        event("article_ready_for_root_review", review_prompt=str(HERE / "ROOT_REVIEW_TASK.md"))
    except BaseException as exc:
        root_review_prompt(config, False, str(exc))
        state("needs_review", error=str(exc), main_or_remote_changed=False, review_prompt=str(HERE / "ROOT_REVIEW_TASK.md"))
        workflow(7, "needs_review", error=str(exc))
        workflow(8, "not_promoted_pending_review", main_or_remote_changed=False)
        event("followup_requires_review", error=str(exc), exception_type=type(exc).__name__)
        raise


if __name__ == "__main__":
    main()
