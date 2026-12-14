#!/usr/bin/env python3
"""Offline post-GEFS reconciliation and a prospective historical storage plan.

This command cannot download, adopt a scientific source, qualify a live worker,
select model settings or authorize fitting. Existing source-aware consumers are
reused unchanged; outputs are a newer diagnostic view and an actionable review.
"""
from __future__ import annotations
import argparse
from collections import Counter
import copy
from datetime import date, datetime, timedelta, timezone
import json
import os
from pathlib import Path
import resource
import shutil
import stat
import sys

from shared_gefs_weather import Evidence, canonical, need
from prepared_history_batches import validate_preparation

MIB = 1024**2
GIB = 1024**3
GEFS = ("gefs_recent_ppt", "gefs_recent_soil", "gefs_future_ppt", "gefs_future_soil")
SCIENTIFIC = ("attribution_status", "numerical_edition_status", "publication_status")
FLAGS = dict(source_adopted=False, fitting_authorized=False, model_fits_started=0,
             live_contract_created=False, scientific_data_requests=0, article_changed=False)
INPUTS = {"source_view", "catalog", "native_completion", "integration",
          "preparation", "primary_notes", "protocol"}


def residual_storage(p):
    """Conservative retained categories, not HTTP cost credit or a live grant."""
    validate_preparation(p)
    n = p["nldas"]
    g = p["gauge"]
    gauge_count = len(g["requests"])
    components = dict(
        gauge_native_gzip=sum(t["max_body_bytes"] + 65536 for t in g["requests"]),
        # Authentication bodies/headers are private and never retained.
        nldas_science_native_gzip=n["science_requests"] * (65536 + 4096),
        safe_headers=n["fresh_reservation_caps"]["header_bytes"] +
                     g["prospective_no_retry_header_ceiling"],
        nldas_intent_and_journal=n["request_count"] * 8192,
        gauge_ledgers=gauge_count * 65536,
        nldas_month_manifests=len(n["residual_month_indices"]) * 65536,
        per_batch_closeout=(166 + 168) * 65536,
        derived_shared_tables=32 * MIB,
        control_and_scientific_metadata=32 * MIB,
        block_and_small_file_allowance=128 * MIB,
    )
    need(all(type(v) is int and v >= 0 for v in components.values()), "Invalid retention arithmetic")
    total = sum(components.values())
    need(total <= 2 * GIB, "Prospective retained envelope exceeds 2 GiB")
    return dict(kind="prospective_history_storage_envelope_v1",
                components=components, calculated_retention_upper_bytes=total,
                retained_envelope_bytes=2 * GIB, scratch_bytes=320 * MIB,
                control_subcap_bytes=32 * MIB, worktree_cap_bytes=128 * MIB,
                requests=n["request_count"] + g["request_count"],
                candidate_batches=334, live_admission_created=False,
                physical_storage_reserved=False, authentication_material_retained=False,
                gzip_expansion_policy="Per gauge response body cap plus 64 KiB; per science NLDAS body cap plus 4 KiB; actual publications remain bounded",
                unknown_future_retries_or_pagination_included=False)


def capacity(envelope, observation, *, control_used=0, worktree_used=0):
    """Subtract actual existing allocations once; aggregate shared-device floors."""
    need(set(observation) == {"home", "data"}, "Both filesystem observations required")
    for r in observation.values():
        need(set(r) == {"device", "free_bytes"} and type(r["device"]) is int and
             type(r["free_bytes"]) is int and r["free_bytes"] >= 0, "Invalid filesystem snapshot")
    need(type(control_used) is int and 0 <= control_used <= envelope["control_subcap_bytes"] and
         type(worktree_used) is int and 0 <= worktree_used <= envelope["worktree_cap_bytes"],
         "Existing preparation allocation exceeds its bound")
    # Control records are inside the 2 GiB retained envelope.
    remaining = envelope["retained_envelope_bytes"] - control_used + envelope["scratch_bytes"] + (
        envelope["worktree_cap_bytes"] - worktree_used)
    same = observation["home"]["device"] == observation["data"]["device"]
    need(not same or observation["home"]["free_bytes"] == observation["data"]["free_bytes"],
         "One filesystem cannot supply conflicting free-space snapshots")
    floor = max(30 * GIB, 70 * GIB) if same else 30 * GIB
    required = floor + remaining
    free = observation["home"]["free_bytes"]
    fits = free >= required
    return dict(status="CAPACITY_FITS_AT_OBSERVATION" if fits else "HOLD_CAPACITY",
                target_filesystem="home", shared_home_data_device=same,
                target_floor_bytes=floor, future_obligation_bytes=remaining,
                existing_control_allocated_bytes=control_used,
                existing_worktree_allocated_bytes=worktree_used,
                required_free_bytes=required, observed_free_bytes=free,
                observed_headroom_bytes=free-required,
                data_free_bytes=observation["data"]["free_bytes"],
                data_below_prior_campaign_floor=observation["data"]["free_bytes"] < 70 * GIB,
                data_payload_growth_proposed_bytes=0,
                physical_storage_reserved=False, fresh_request_time_admission_required=True,
                old_reservations_or_files_modified=False, live_admission_created=False)


def reconcile(view, refs, catalog, integration, completion, now):
    need(view["kind"] == "scoped_source_evidence_view_v1" and view["origin_count"] == 51 and
         len(view["profiles"]) == 15 and view["shared_closing_groups"] == 22 and
         view["source_origin_rows"] == 102 and view["hydrological_criterion_instances"] == 408,
         "Existing source register scope changed")
    need(Counter(view["origin_roles"].values()) == Counter(
        calibration=21, separation=3, assessment=23, illustration=4), "Origin roles changed")
    need(len(catalog["origins"]) == 51 and set(catalog["origins"]) == set(view["origin_roles"]) and
         catalog["history_dates"] == integration["days_in_recent_history"] == 821 and
         catalog["forecast_origin_target_pairs"] == integration["forecast_origin_target_pairs"] == 1428 and
         catalog["unique_daily_records"] == integration["shared_daily_records"] == 2199 and
         catalog["unique_native_fields"] == integration["unique_native_fields_referenced"] == 35184,
         "Complete catalog and independent counts disagree")
    need(integration["status"] == "PASS_PREPARATION_QUALIFICATION" and
         completion["status"] == "PASS_INDEPENDENT_FINAL_NATIVE_UNION" and
         completion["whole_required_field_count"] == 35184 and
         integration["catalog"] == refs["catalog"], "Bound independent evidence changed")
    need(catalog["source_adopted"] is False and catalog["fitting_authorized"] is False and
         catalog["historical_publication_proven"] is False and
         all(p["accepted_for_model_inputs"] is False and p["complete_consumed_support"] is False
             and p["accepted_source_decisions"] == [] for p in view["profiles"].values()),
         "Held preparation cannot adopt or replace reviewed scientific decisions")
    need(view["accepted_for_model_inputs"] is False and view["accepted_source_decisions"] == [] and
         view["diagnostic_only"] is True and view["source_adopted"] is False and
         view["fitting_authorized"] is False and view["model_fits_started"] == 0,
         "Held source view required")
    out = copy.deepcopy(view)
    for name in GEFS:
        p = out["profiles"][name]
        recent = "recent" in name
        p["physical_status"] = "NUMERICAL_821_DAY_SCOPE_VERIFIED" if recent else "NUMERICAL_51_ORIGIN_SCOPE_VERIFIED"
        p["evidence"] += [refs["native_completion"], refs["integration"]]
        # The large catalog is reached through integration's typed catalog reference;
        # existing R metadata consumers keep their 2 MiB per-reference bound.
        p["completed_numerical_scope"] = dict(
            shared_catalog=refs["catalog"], integration=refs["integration"],
            daily_history_dates=821 if recent else None,
            origin_count=51, forecast_cases=1428 if not recent else None,
            unique_shared_records=2199, unique_native_fields=35184,
            full_required_numerical_scope_prepared=True,
            source_adoption_or_membership_inferred=False)
        if recent:
            p["scope"]["complete_daily_targets_prepared"] = True
            p["scope"]["required_unique_daily_targets"] = 821
        for key in SCIENTIFIC:
            need(p[key] == view["profiles"][name][key], "Numerical update changed a source decision")
    out.update(evidence_revision="r03_completed_gefs", supersedes=refs["source_view"],
               created_utc=now, no_existing_artifact_rewritten=True)
    out["preparation_progress"] = dict(
        native_scope_complete=True, historical_source_decisions_complete=False,
        complete_scientific_origin_bundles=0, current_recent_history_dates=821,
        prior_recent_scope_label_superseded=True, scientific_data_requests=0)
    need(out["origin_roles"] == view["origin_roles"] and out["recipes"] == view["recipes"],
         "Study roles or source recipe changed")
    return out


def protocol_review(view, protocol_ref):
    roles = view["origin_roles"]
    grouped = {role: sorted(day for day, r in roles.items() if r == role)
               for role in ("calibration", "separation", "assessment", "illustration")}
    last = date.fromisoformat(grouped["calibration"][-1]) + timedelta(days=28)
    first = date.fromisoformat(grouped["assessment"][0])
    need(last < first, "Calibration target window overlaps first assessment origin")
    return dict(protocol=protocol_ref, roles=grouped, counts={k: len(v) for k,v in grouped.items()},
                last_calibration_target=last.isoformat(), first_assessment_origin=first.isoformat(),
                outcome_publication_before_freeze_still_required=True,
                grid_step_days=15, horizon_days=28, adjacent_target_overlap_days=13,
                assessment_solver_counts_for_one_configuration=dict(dense_23_origins=1035,
                                                                     embedded_12_origins=540),
                counts_are_scenarios_not_authorized_fits=True,
                fixed_agreements=["common 1993-01-01 history start", "23:59 UTC origin-day deadline",
                    "actual issued forecasts; physical GEFS mean then log1p",
                    "direct regression plus transfer with route-specific transfer semantics",
                    "shared histories and paired common-mask assessment", "compact forecast records"],
                choices_not_selected=["assessment fitting density", "features and transfer persistence",
                    "direct/transfer/seasonal discount profiles", "route-specific prior scales and c/epsilon",
                    "exAL approximation and production qualification", "measured fitting budget"],
                settings_selected=False, assessment_scores_read=False, **FLAGS)


def dependencies(view):
    nldas = ["nldas_fora_rainf_prefix", "nldas_noah_soil0_10_prefix"]
    gauge = ["gauge_utc_history"]
    bundle = view["recipes"]["nldas_prefix_gefs_recent"]["required_profile_ids"]
    need(len(bundle) == 11 and set(nldas + gauge) <= set(bundle), "Default input source union differs")
    return dict(
        nldas_collection=dict(required_profiles=nldas, historical_science_evidence_accepted=False,
            requires_qualified_live_configuration=True, requires_fresh_storage_admission=True,
            complete_consumed_support_not_required_to_start_collection=True,
            does_not_require_nwm_or_glofas_adoption=True),
        gauge_collection=dict(required_profiles=gauge, historical_science_evidence_accepted=False,
            complete_consumed_support_not_required_to_start_collection=True,
            verification_permission_is_not_training_permission=True,
            requires_qualified_live_configuration=True, requires_fresh_storage_admission=True),
        complete_bundle=dict(required_profiles=bundle, accepted_origins=0, registered_origins=51),
        deferred_fitting=dict(approval_required=True, fits_started=0),
        no_background_job_started=True)


def measure(root, maximum):
    total = 0
    for p in root.rglob("*"):
        need(not p.is_symlink(), "Symlinked preparation allocation")
        if p.is_file():
            total += p.stat().st_blocks * 512
            need(total <= maximum, "Preparation allocation exceeded")
    return total


def publish(root, values):
    need(root.is_absolute() and root.resolve() == root and root.is_dir() and
         root.stat().st_uid == os.geteuid() and stat.S_IMODE(root.stat().st_mode) == 0o700,
         "Existing private caller-owned output root required")
    names = list(values)
    need(names and all(Path(n).name == n and not (root/n).exists() for n in names),
         "Fresh exclusive output names required")
    contents = {n: canonical(v) for n, v in values.items()}
    need(all(len(raw) <= 2 * MIB for raw in contents.values()) and
         sum(len(raw) for raw in contents.values()) <= 4 * MIB,
         "Bounded readiness metadata required")
    need(measure(root, 32*MIB) + sum(len(raw) + 4096 for raw in contents.values()) <= 32*MIB,
         "Control subcap exceeded")
    result = {}
    for n, raw in contents.items():
        with (root/n).open("xb") as f:
            f.write(raw); f.flush(); os.fsync(f.fileno())
        result[n] = dict(path=str(root/n), bytes=len(raw),
                        sha256=__import__("hashlib").sha256(raw).hexdigest())
    fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)
    return result


def build(config, config_ref, root):
    need(config["kind"] == "post_gefs_readiness_request_v1" and
         set(config["inputs"]) == INPUTS, "Explicit readiness evidence inputs required")
    e = Evidence()
    docs = {key: e.checked(ref) for key, ref in config["inputs"].items() if key != "protocol"}
    e.raw(config["inputs"]["protocol"]["path"], config["inputs"]["protocol"])
    refs = config["inputs"]
    p = validate_preparation(docs["preparation"])
    need(docs["primary_notes"]["kind"] == "post_gefs_primary_document_review_v1" and
         docs["primary_notes"]["scientific_data_requests"] == 0 and
         docs["primary_notes"]["source_adopted"] is False, "Scoped primary notes required")
    now = datetime.now(timezone.utc).isoformat()
    view = reconcile(docs["source_view"], refs, docs["catalog"], docs["integration"],
                     docs["native_completion"], now)
    view["source"] = Evidence().raw(Path(__file__).resolve())[1]
    envelope = residual_storage(p)
    home = Path(config["home_parent"]); data = Path(config["data_parent"])
    checkout = Path(config["checkout"])
    need(home == home.resolve() and data == data.resolve() and checkout == checkout.resolve() and
         root.is_relative_to(home) and checkout.is_relative_to(home) and
         not root.is_relative_to(checkout) and not checkout.is_relative_to(root),
         "Separated canonical home control/worktree roots required")
    observation = {}
    seen_devices = {}
    for key, parent in (("home", home), ("data", data)):
        device = os.stat(parent).st_dev
        if device not in seen_devices:
            seen_devices[device] = shutil.disk_usage(parent).free
        observation[key] = dict(device=device, free_bytes=seen_devices[device])
    cap = capacity(envelope, observation, control_used=measure(root, 32*MIB),
                   worktree_used=measure(checkout, 128*MIB))
    readiness = dict(kind="post_gefs_readiness_review_v1",
        status="PREPARATION_COMPLETE_SCIENTIFIC_SOURCE_EVIDENCE_HELD", observed_utc=now,
        request=config_ref, input_references=refs, source=Evidence().raw(Path(__file__).resolve())[1],
        storage_envelope=envelope, capacity=cap, dependencies=dependencies(view),
        remaining_requests=dict(nldas=993, gauge=335, total=1328),
        candidate_batches=dict(nldas=166, gauge=168, total=334),
        complete_scientific_bundles=0, scientific_source_statuses_preserved=True,
        primary_review=refs["primary_notes"], **FLAGS)
    review = protocol_review(view, refs["protocol"])
    outputs = publish(root, {"source_evidence_view.r03.json": view,
                             "readiness.r01.json": readiness,
                             "protocol_review.r01.json": review})
    # Exclusive receipt binds the outputs and producer/dependency/config identities.
    producer_refs = [Evidence().raw(Path(__file__).resolve())[1],
                     Evidence().raw(Path(__file__).with_name("shared_gefs_weather.py"))[1],
                     Evidence().raw(Path(__file__).with_name("prepared_history_batches.py"))[1]]
    receipt = dict(kind="post_gefs_readiness_publication_v1", inputs=refs, request=config_ref,
                   outputs=outputs, producer_sources=producer_refs, **FLAGS)
    publish(root, {"publication.r01.json": receipt})
    return readiness


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--request", required=True, type=Path)
    parser.add_argument("--output-root", required=True, type=Path)
    args = parser.parse_args()
    resource.setrlimit(resource.RLIMIT_AS, (768*MIB,)*2)
    resource.setrlimit(resource.RLIMIT_CPU, (120,150))
    resource.setrlimit(resource.RLIMIT_FSIZE, (4*MIB,)*2)
    sys.dont_write_bytecode = True
    def guard(event, arguments):
        if event.startswith(("socket.", "subprocess.", "os.system", "os.exec", "os.posix_spawn")):
            raise RuntimeError("READINESS_OFFLINE_ONLY")
        if event == "open" and isinstance(arguments[0], (str, bytes)) and ".netrc" in os.fsdecode(arguments[0]):
            raise RuntimeError("READINESS_NO_PRIVATE_CREDENTIALS")
    sys.addaudithook(guard)
    e = Evidence(); config, ref = e.document(args.request)
    report = build(config, ref, args.output_root)
    print(json.dumps(dict(status=report["status"], capacity=report["capacity"]["status"],
                          requests=report["remaining_requests"], **FLAGS), sort_keys=True))


if __name__ == "__main__":
    main()
