#!/usr/bin/env python3
"""Archive the small runtime supervisor/helper sources, never model outputs."""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CAMPAIGN = Path("/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/multimodel_v8_he2_gaussian_correctness_refit_20261205_r01")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source_paths(campaign):
    control = campaign / "control"
    paths = []
    for directory in ("mc", "portable_forecasts", "article_followup", "report_support"):
        source = control / directory
        if not source.is_dir():
            raise ValueError(f"Runtime source directory is missing: {source}")
        paths.extend(p for p in source.iterdir() if p.is_file() and ".before_" not in p.name and
                     (p.suffix in {".py", ".R", ".sh"} or (directory == "article_followup" and p.name == "config.json")))
    # Static repair provenance and fixture receipts accompany the current
    # controller source; changing status and event logs remain runtime evidence.
    for relative in ("article_followup/attempt_provenance.json", "article_followup/self_tests/receipt.json"):
        receipt = control / relative
        if receipt.is_file():
            paths.append(receipt)
    if not paths:
        raise ValueError("No runtime helper sources found")
    for path in paths:
        if path.stat().st_size > 1024 * 1024:
            raise ValueError(f"Runtime source exceeds the one MiB source-only limit: {path}")
    return sorted(paths)


def archive(campaign, destination):
    manifest_path = destination / "source_manifest.json"
    if manifest_path.exists():
        raise ValueError("The source snapshot already exists; use --check or a new destination to retain its history")
    sources = source_paths(campaign)
    destination.mkdir(parents=True, exist_ok=True)
    records = []
    for source in sources:
        relative = source.relative_to(campaign / "control")
        copied = destination / relative
        copied.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, copied)
        if sha(copied) != sha(source):
            raise ValueError(f"Runtime source copy verification failed: {source}")
        records.append({"source": str(source), "archived_path": str(relative), "sha256": sha(copied), "bytes": copied.stat().st_size})
    frozen = json.loads((campaign / "control/source_freeze.json").read_text())
    manifest = {"schema_version": 1, "campaign_root": str(campaign.resolve()),
                "captured_at": datetime.now(timezone.utc).isoformat(),
                "fitting_source_commit": frozen["source"]["commit"], "historical_arrays_included": False,
                "source_directories": ["mc", "portable_forecasts", "article_followup", "report_support"], "files": records}
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    (destination / "README.md").write_text(
        "# Runtime support source snapshot\n\n"
        "These small source files provide the forecast Monte Carlo checks, portable distribution exports, article follow-up and final report generation. "
        "The source manifest records their original paths and exact hashes. No fits, predictive draws, logs or controller state are included.\n\n"
        "The main fit supervisor, Gaussian implementations and bounded audit are retained separately in the workflow Git history at the recorded fitting commit. "
        "The scripts here retain their original absolute campaign paths and should be treated as execution evidence. "
        "Use their explicit arguments and configurations when preparing a new isolated campaign; do not start another controller against an existing completed campaign.\n\n"
        "Recheck this snapshot from the workflow repository with:\n\n"
        "```bash\npython3 scripts/archive_gaussian_refit_support.py --check\n```\n")
    return manifest


def check(campaign, destination):
    manifest = json.loads((destination / "source_manifest.json").read_text())
    if Path(manifest["campaign_root"]).resolve() != campaign.resolve():
        raise ValueError("Source snapshot belongs to another campaign")
    for record in manifest["files"]:
        copied = destination / record["archived_path"]
        if sha(copied) != record["sha256"] or sha(Path(record["source"])) != record["sha256"]:
            raise ValueError(f"A runtime or archived support source changed: {record['source']}")
    current = {str(p) for p in source_paths(campaign)}
    if current != {r["source"] for r in manifest["files"]}:
        raise ValueError("The runtime support source list changed after its snapshot")
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--campaign-root", type=Path, default=DEFAULT_CAMPAIGN)
    parser.add_argument("--destination", type=Path, default=ROOT / "docs/model_audit/full_refit_support")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    result = check(args.campaign_root, args.destination) if args.check else archive(args.campaign_root, args.destination)
    print(json.dumps({"passed": True, "files": len(result["files"]), "manifest": str(args.destination / "source_manifest.json")}))


if __name__ == "__main__":
    main()
