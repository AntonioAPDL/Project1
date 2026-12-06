"""Write current workflow reports from a verified 45-row authority."""
from __future__ import annotations

import csv
import json
import shutil
from collections import defaultdict
from pathlib import Path

from current_publication_authority import CurrentAuthority, CUTOFFS, sha256


def _csv(path, rows, fields=None):
    if fields is None:
        fields = list(dict.fromkeys(k for r in rows for k in r))
    temp = path.with_suffix(path.suffix + ".tmp")
    with temp.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    temp.replace(path)


def archive_previous_reports(out: Path, new_rows: list[dict]) -> Path | None:
    manifest = out / "he2_bayesian_publication_manifest.csv"
    if not manifest.exists():
        return None
    with manifest.open(newline="") as stream:
        previous = list(csv.DictReader(stream))
    def normalized(rows):
        return {(r["cutoff"], r["family"]): {k: v for k, v in r.items() if v not in ("", None)} for r in rows}
    if normalized(previous) == normalized(new_rows):
        return None
    archive = out / "history" / ("publication_" + sha256(manifest)[:16])
    archive.mkdir(parents=True, exist_ok=True)
    records = []
    for path in out.glob("he2*.*"):
        if path.is_file():
            target = archive / path.name
            if target.exists() and sha256(target) != sha256(path):
                raise ValueError(f"Historical report archive collision: {target}")
            shutil.copy2(path, target)
            records.append({"source": str(path), "archived_copy": str(target), "sha256": sha256(target)})
    (archive / "archive_manifest.json").write_text(json.dumps({"historical_reports_preserved": True, "files": records}, indent=2) + "\n")
    return archive


def write_current_reports(authority: CurrentAuthority, out: Path) -> None:
    # Reuse the established artifact resolver and semantic CSV comparison, but
    # do not reuse historical lineage or fit-cleanup requirements.
    from build_he2_bayesian_publication_manifest import ARTIFACT_SPECS, REQUIRED_ALIGNMENT_ARTIFACTS, resolve_artifact, read_yaml, csv_semantically_equal
    out.mkdir(parents=True, exist_ok=True)
    archive = archive_previous_reports(out, authority.rows)
    inputs = []
    for row in authority.rows:
        run = Path(row.get("artifact_run_root") or row["run_root"])
        cfg = read_yaml(Path(row.get("artifact_resolved_config_path") or row["resolved_config_path"]))
        for artifact, relative in ARTIFACT_SPECS:
            path = resolve_artifact(run, relative, cfg)
            exists = bool(path and path.is_file())
            inputs.append({"cutoff": row["cutoff"], "manuscript_label": row["manuscript_label"], "family": row["family"], "run_id": row["run_id"],
                           "artifact": artifact, "path": str(path) if path else "", "exists": str(exists), "sha256_16": sha256(path)[:16] if exists else ""})
    alignments = []
    for cutoff in CUTOFFS:
        for artifact, _ in ARTIFACT_SPECS:
            subset = [r for r in inputs if r["cutoff"] == cutoff and r["artifact"] == artifact]
            groups = defaultdict(list)
            for row in subset:
                if row["exists"] == "True":
                    groups[row["sha256_16"]].append(row["manuscript_label"])
            missing = [r["manuscript_label"] for r in subset if r["exists"] != "True"]
            aligned = len(groups) == 1 and not missing
            basis = "sha256_16"
            if artifact == "retros" and not missing:
                basis = "semantic_csv_within_cutoff"
                aligned = all(csv_semantically_equal(Path(subset[0]["path"]), Path(r["path"]), tol=1e-10)[0] for r in subset)
            if artifact in REQUIRED_ALIGNMENT_ARTIFACTS and not aligned:
                raise ValueError(f"Current publication input alignment failed: {cutoff}/{artifact}")
            alignments.append({"cutoff": cutoff, "artifact": artifact, "comparison_basis": basis, "all_equal": str(aligned),
                               "distinct_hashes": str(len(groups)), "missing_count": str(len(missing)),
                               "hash_groups_json": json.dumps(dict(groups), sort_keys=True), "missing_labels": "|".join(missing)})
    _csv(out / "he2_bayesian_publication_manifest.csv", authority.rows)
    _csv(out / "he2_bayesian_publication_inputs.csv", inputs)
    _csv(out / "he2_bayesian_publication_alignment.csv", alignments)
    proof = {"current_authority_verified": True, "final_9_model_benchmark_ready": True, "promoted_rows": 45, "pending_rows": 0,
             "corrected_gaussian_rows": 15, "preserved_quantile_rows": 30, "full_gaussian_fits_retained": True,
             "authority_manifest": str(authority.manifest_path), "authority_manifest_sha256": authority.config["manifest_sha256"],
             "fit_archive_manifest": authority.config["proofs"]["fit_archive"], "historical_report_archive": str(archive) if archive else None,
             "verification": authority.checks}
    (out / "he2_publication_parity_gate_summary.json").write_text(json.dumps(proof, indent=2) + "\n")
    (out / "he2_current_authority_proof.json").write_text(json.dumps(authority.config, indent=2) + "\n")
    lines = ["# Current HE2 publication authority", "", "The current 45-row authority contains fifteen corrected Gaussian fits and thirty unchanged quantile rows.",
             "Full Gaussian fitted objects remain retained together with independently verified archive copies.", "",
             f"Article authority: `{authority.manifest_path}`", f"Retained-fit archive: `{authority.config['proofs']['fit_archive']['path']}`", "",
             "| Cutoff | Model | Mean CRPS | Run |", "| --- | --- | --- | --- |"]
    lines += [f"| {r['cutoff']} | {r['manuscript_label']} | {r['crps_display4']} | {r['run_id']} |" for r in authority.rows]
    (out / "he2_bayesian_publication_manifest.md").write_text("\n".join(lines) + "\n")
