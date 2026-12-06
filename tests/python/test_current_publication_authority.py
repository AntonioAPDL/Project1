from __future__ import annotations

import copy
import csv
import json
import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import current_publication_authority as authority
from write_current_publication_reports import archive_previous_reports

LABELS = dict(zip(authority.FAMILIES, ("N-U-T1", "N-M-T0", "N-M-T1", "AL-U-T1", "AL-M-T0", "AL-M-T1", "exAL-U-T1", "exAL-M-T0", "exAL-M-T1")))


def dump(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2) + "\n")


def write_csv(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
        writer.writeheader()
        writer.writerows(rows)


class CompleteFixture:
    """Small files exercise authority integrity, never numerical model fitting."""
    def __init__(self, root):
        self.root = root
        self.campaign_root = root / "campaign"
        self.control = self.campaign_root / "control"
        self.article = root / "article"
        self.manifest = self.article / "artifacts/gaussian_refit_revision/publication_manifest.csv"
        self.prior = self.control / "previous_publication_manifest.csv"
        self.archive_path = root / "retained/archive_manifest.json"
        old = []
        for cutoff in authority.CUTOFFS:
            for family in authority.FAMILIES:
                rid = f"old_{cutoff}_{family}"
                old.append({"cutoff": cutoff, "family": family, "manuscript_label": LABELS[family], "run_id": rid,
                            "run_root": str(root / "old" / rid), "campaign_lineage": "historical:preserved",
                            "publication_note": "Historical frozen row", "crps_exact": "0.25", "crps_display4": "0.2500",
                            "horizon_days": "28", "n_valid": "28", "score_source": "old.csv",
                            "replaced_source_run_id": "", "replacement_reason": "", "resolved_config_path": ""})
        write_csv(self.prior, old)
        current = copy.deepcopy(old)
        self.cases = []
        states, mc_cases, archives, portable_cases, article_sources = {}, {}, {}, [], []
        for row in current:
            if row["family"] not in authority.GAUSSIAN:
                continue
            old_id = row["run_id"]
            rid = "corrected_" + row["cutoff"] + "_" + row["family"]
            run = self.campaign_root / "runs" / rid
            fit = run / "fit/model.RData"
            fit.parent.mkdir(parents=True)
            fit.write_bytes(("fit-" + rid).encode())
            archived = self.root / "retained" / f"{rid}.RData"
            archived.parent.mkdir(parents=True, exist_ok=True)
            archived.write_bytes(fit.read_bytes())
            cache = run / "post/cache/predictions.rds"
            cache.parent.mkdir(parents=True)
            cache.write_bytes(("prediction-" + rid).encode())
            cfg = self.control / "configs" / f"{rid}.yaml"
            cfg.parent.mkdir(parents=True, exist_ok=True)
            cfg.write_text("model: fixture\n")
            resolved_cfg = run / "resolved_config.yaml"
            resolved_cfg.write_text("model: fixture\nresolved_defaults: true\n")
            end = datetime.strptime(row["cutoff"], "%Y%m%d").date()
            case = {"run_id": rid, "cutoff": row["cutoff"], "family": row["family"], "run_root": str(run),
                    "previous_run_id": old_id, "config_path": str(cfg), "config_sha256": authority.sha256(cfg),
                    "expected_T": 12995, "expected_end": end.isoformat(), "source_input_records": []}
            copied_input = run / "inputs/shared/retros/retros.csv"
            copied_input.parent.mkdir(parents=True)
            copied_input.write_text("Date,USGS\n1987-05-29,1\n")
            case["source_input_records"] = [{"relative": "retros/retros.csv", "sha256": authority.sha256(copied_input)}]
            self.cases.append(case)
            score_path = run / "post/score.csv"
            score_path.write_text("mean_crps\n0.125\n")
            row.update(run_id=rid, run_root=str(run), score_source=str(score_path), crps_exact="0.125", crps_display4="0.1250",
                       resolved_config_path=str(resolved_cfg),
                       replaced_source_run_id=old_id, replacement_reason="corrected_implementation", publication_note="Corrected fit retained")
            meta = {"status": "passed", "run_id": rid, "cutoff": row["cutoff"], "family": row["family"],
                    "config_sha256": authority.sha256(cfg), "source_commit": "frozen-source-commit", "internal_scale": "log1p_cms",
                    "draws": 4096, "horizon_days": 28, "sample_dependence": "marginal_per_lead",
                    "predictive_method": "integrated_student_t" if row["family"] == "ndlm_univar_keep" else "gaussian_variational_scale_mixture",
                    "target_dates": [(end + timedelta(days=i)).isoformat() for i in range(1, 29)],
                    "prediction_path": str(cache), "prediction_sha256": authority.sha256(cache)}
            dump(self.control / "predictions" / f"{rid}.json", meta)
            accepted = {"passed": True, "numerical_complete": True, "input_equivalence_verified": True,
                        "expected_T": 12995, "effective_start": "1987-05-29", "effective_end": end.isoformat(),
                        "convergence": {"converged": "true"}, "checks": {k: True for k in authority.REQUIRED_COMMON_CHECKS},
                        "factor_update_residual": None if row["family"] == "ndlm_univar_keep" else [1e-8, 1e-7],
                        "fit_path": str(fit), "fit_sha256": authority.sha256(fit), "fit_bytes": fit.stat().st_size,
                        "score_summary": [{"mean_crps": 0.125}], "score_summary_sha256": authority.sha256(score_path)}
            acceptance_path = self.control / "acceptance" / f"{rid}.json"
            dump(acceptance_path, accepted)
            states[rid] = {"status": "accepted", "acceptance": {"acceptance_sha256": authority.sha256(acceptance_path)}}
            mc_cases[rid] = {"exact_regeneration_identical": True, "actual_primary_change_at_most_one_percent": True,
                             "actual_cache_sha256": authority.sha256(cache), "fit_sha256": authority.sha256(fit)}
            portable = self.control / "portable_forecasts" / f"{rid}.rds"
            portable.parent.mkdir(parents=True, exist_ok=True)
            portable.write_bytes(("portable-" + rid).encode())
            pm_path = portable.with_suffix(".json")
            dump(pm_path, {"verification_status": "passed", "exact_production_cache_regeneration_identical": True,
                           "full_fit_loaded_for_regeneration": False, "source_fit_sha256": authority.sha256(fit)})
            portable_cases.append({"run_id": rid, "metadata_path": str(pm_path), "metadata_sha256": authority.sha256(pm_path),
                                   "portable_path": str(portable), "portable_sha256": authority.sha256(portable)})
            archives[rid] = {"source": str(fit), "archived_copy": str(archived), "sha256": authority.sha256(fit),
                             "bytes": fit.stat().st_size, "original_retained": True}
            article_sources.append({"run_id": rid, "family": row["family"], "cutoff": row["cutoff"], "config_sha256": authority.sha256(resolved_cfg),
                                    "source_config_sha256": authority.sha256(cfg),
                                    "source_commit": "frozen-source-commit", "prediction_sha256": authority.sha256(cache), "expected_draws": 4096,
                                    "score_path": str(score_path), "score_sha256": authority.sha256(score_path),
                                    "acceptance_sha256": authority.sha256(acceptance_path), "prediction_metadata_sha256": authority.sha256(self.control / "predictions" / f"{rid}.json"),
                                    "portable_sha256": authority.sha256(portable), "portable_metadata_sha256": authority.sha256(pm_path)})
        write_csv(self.manifest, current)
        source_manifest = self.article / "artifacts/gaussian_refit_revision/source_manifest.json"
        dump(source_manifest, {"schema": 1, "sources": article_sources, "preserved_non_gaussian_rows": True, "source_predictions_unchanged": True})
        bundle = self.manifest.parent / "manifest.json"
        dump(bundle, {"files": {"publication_manifest.csv": authority.sha256(self.manifest), "source_manifest.json": authority.sha256(source_manifest)}})
        dump(self.article / "config/publication_authority.json", {"kind": "gaussian_correctness_refit", "bundle": "artifacts/gaussian_refit_revision", "publication_manifest": str(self.manifest.relative_to(self.article)), "manifest_sha256": authority.sha256(bundle)})
        checker = self.article / "scripts/promote_gaussian_refits.py"
        checker.parent.mkdir()
        checker.write_text("print('Fixture offline source inventory verified')\n")
        dump(self.control / "campaign.json", {"publication_manifest_sha256": authority.sha256(self.prior), "cases": self.cases})
        dump(self.control / "source_freeze.json", {"campaign_sha256": authority.sha256(self.control / "campaign.json"), "source": {"commit": "frozen-source-commit"}})
        dump(self.control / "status.json", {"state": "complete", "cases": states})
        dump(self.control / "input_equivalence.json", {"passed": True, "manifest_sha256": authority.sha256(self.prior), "cutoffs": {c: {"comparisons": {f: {} for f in authority.GAUSSIAN}} for c in authority.CUTOFFS}})
        dump(self.control / "mc/all_accepted.actual_cache.json", {"completed": True, "cases": mc_cases})
        dump(self.control / "mc/followup_status.json", {"state": "complete"})
        dump(self.control / "portable_forecasts/status.json", {"state": "complete", "exported_verified": 15, "all_exact_regeneration_without_full_fit": True, "cases": portable_cases})
        dump(self.archive_path, {"campaign_root": str(self.campaign_root), "source_fits_deleted": False, "fits": archives})
        self.config = authority.activation_config(self.article, self.campaign_root, self.archive_path)
        self.pointer = self.root / "workflow/config/he2_current_authority.json"
        dump(self.pointer, self.config)

    def repin(self, name):
        self.config["proofs"][name] = authority.proof_record(self.config["proofs"][name]["path"])


class CurrentAuthorityTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.fx = CompleteFixture(Path(self.tmp.name))

    def test_complete_overlay_has_fifteen_new_rows_and_thirty_identical_quantile_rows(self):
        current = authority.verify_authority(self.fx.config, deep=True)
        self.assertEqual(len(current.rows), 45)
        old = authority._pairs(authority.read_rows(self.fx.prior))
        for row in current.rows:
            if row["family"] in authority.GAUSSIAN:
                self.assertEqual(row["campaign_lineage"], authority.LINEAGE)
                self.assertTrue(Path(row["retained_fit_archive"]).is_file())
                self.assertNotIn("cleanup is complete", row["publication_note"])
            else:
                self.assertEqual(row, old[(row["cutoff"], row["family"])])

    def test_partial_campaign_cannot_activate_even_with_rehashed_status(self):
        path = self.fx.control / "status.json"
        value = authority.read_json(path)
        value["cases"][self.fx.cases[0]["run_id"]]["status"] = "running"
        dump(path, value)
        self.fx.repin("campaign_status")
        with self.assertRaisesRegex(ValueError, "Not every"):
            authority.verify_authority(self.fx.config)

    def test_actual_importer_schema_has_boolean_preservation_and_distinct_configuration_hashes(self):
        source = authority.read_json(self.fx.article / "artifacts/gaussian_refit_revision/source_manifest.json")
        self.assertIs(source["preserved_non_gaussian_rows"], True)
        self.assertNotEqual(source["sources"][0]["config_sha256"], source["sources"][0]["source_config_sha256"])
        self.assertTrue(authority.verify_authority(self.fx.config).checks["passed"])

    def test_readiness_report_describes_current_gaussian_authority(self):
        import build_he2_crps_table_readiness_audit as readiness
        article_manifest = self.fx.root / "article_assets.json"
        # The active path must work without the historical article asset file;
        # that file can still name the superseded frozen Gaussian rows.
        output = self.fx.root / "readiness"
        output.mkdir()
        current = authority.verify_authority(self.fx.config)
        with patch.object(readiness, "load_current_authority", return_value=current), \
             patch.object(readiness, "ARTICLE_MANIFEST", article_manifest), \
             patch.object(readiness, "OUT_DIR", output):
            readiness.main()
        value = authority.read_json(output / "crps_table_readiness.json")
        self.assertTrue(value["all_ready"])
        self.assertEqual(value["benchmark_table_source"], str(self.fx.manifest))
        self.assertTrue(all(r["authoritative_state"] == "verified_current_publication_authority" for r in value["family_gates"]))
        text = (output / "HE2_CRPS_TABLE_READINESS_20260517.md").read_text()
        self.assertIn("Fifteen Gaussian cells", text)
        self.assertNotIn("June 7 promotion root", text)

    def test_prediction_change_is_detected_even_when_size_is_preserved(self):
        path = Path(authority.read_json(self.fx.control / "predictions" / (self.fx.cases[0]["run_id"] + ".json"))["prediction_path"])
        original = path.read_bytes()
        path.write_bytes(b"X" * len(original))
        with self.assertRaisesRegex(ValueError, "predictive cache changed"):
            authority.verify_authority(self.fx.config)

    def test_changed_copied_input_or_configuration_cannot_become_current(self):
        case = self.fx.cases[0]
        path = Path(case["run_root"]) / "inputs/shared/retros/retros.csv"
        original = path.read_bytes()
        path.write_bytes(original.replace(b",1", b",2"))
        with self.assertRaisesRegex(ValueError, "input changed"):
            authority.verify_authority(self.fx.config)
        path.write_bytes(original)
        Path(case["config_path"]).write_text("model: changed\n")
        with self.assertRaisesRegex(ValueError, "configuration changed"):
            authority.verify_authority(self.fx.config)

    def test_source_proof_tampering_and_source_identity_mismatch_are_rejected(self):
        path = self.fx.control / "source_freeze.json"
        value = authority.read_json(path)
        value["source"]["commit"] = "another-source"
        dump(path, value)
        with self.assertRaisesRegex(ValueError, "proof hash changed"):
            authority.verify_authority(self.fx.config)
        self.fx.repin("source_freeze")
        with self.assertRaisesRegex(ValueError, "source commit mismatch"):
            authority.verify_authority(self.fx.config)

    def test_missing_portable_or_failed_monte_carlo_case_blocks_activation(self):
        path = self.fx.control / "mc/all_accepted.actual_cache.json"
        value = authority.read_json(path)
        value["cases"].pop(self.fx.cases[0]["run_id"])
        dump(path, value)
        self.fx.repin("monte_carlo")
        with self.assertRaisesRegex(ValueError, "every Gaussian case"):
            authority.verify_authority(self.fx.config)

    def test_quantile_values_cannot_change_with_a_valid_manifest_hash(self):
        rows = authority.read_rows(self.fx.manifest)
        next(r for r in rows if r["family"] not in authority.GAUSSIAN)["crps_exact"] = "0.5"
        write_csv(self.fx.manifest, rows)
        self.fx.config["manifest_sha256"] = authority.sha256(self.fx.manifest)
        path = self.fx.article / "config/publication_authority.json"
        value = authority.read_json(path)
        bundle_path = self.fx.manifest.parent / "manifest.json"
        bundle = authority.read_json(bundle_path)
        bundle["files"]["publication_manifest.csv"] = self.fx.config["manifest_sha256"]
        dump(bundle_path, bundle)
        value["manifest_sha256"] = authority.sha256(bundle_path)
        dump(path, value)
        self.fx.repin("article_pointer")
        self.fx.repin("article_bundle")
        with self.assertRaisesRegex(ValueError, "preserved quantile field changed"):
            authority.verify_authority(self.fx.config)

    def test_deep_archive_validation_is_explicit_and_detects_same_size_corruption(self):
        archive = authority.read_json(self.fx.archive_path)
        path = Path(next(iter(archive["fits"].values()))["archived_copy"])
        path.write_bytes(b"X" * path.stat().st_size)
        self.assertTrue(authority.verify_authority(self.fx.config).checks["passed"])
        with self.assertRaisesRegex(ValueError, "full fit hash failed"):
            authority.verify_authority(self.fx.config, deep=True)

    def test_default_manifest_accessor_and_relaunch_library_redirect_without_touching_frozen_csv(self):
        legacy = ROOT / "reports/he2_publication_manifest/he2_bayesian_publication_manifest.csv"
        with patch.dict(os.environ, {"HE2_CURRENT_AUTHORITY_CONFIG": str(self.fx.pointer)}):
            rows = authority.load_manifest_rows(legacy)
            import he2_publication_relaunch_lib as lib
            relaunch = lib.load_publication_manifest_rows()
            historical = authority.load_manifest_rows(self.fx.prior)
        self.assertEqual({r["run_id"] for r in rows}, {r["run_id"] for r in relaunch})
        self.assertEqual(sum(r["run_id"].startswith("corrected_") for r in relaunch), 15)
        self.assertTrue(all(r["run_id"].startswith("old_") for r in historical))

    def test_manifest_builder_uses_verified_active_branch_before_legacy_cleanup_rules(self):
        import build_he2_bayesian_publication_manifest as builder
        with patch.dict(os.environ, {"HE2_CURRENT_AUTHORITY_CONFIG": str(self.fx.pointer)}), \
             patch.object(builder, "build_outputs", side_effect=AssertionError("Historical builder must not run")), \
             patch("write_current_publication_reports.write_current_reports") as writer:
            self.assertEqual(builder.main(), 0)
        self.assertEqual(len(writer.call_args.args[0].rows), 45)

    def test_activation_runs_the_article_offline_checker_and_rejects_failure(self):
        checker = self.fx.article / "scripts/promote_gaussian_refits.py"
        checker.write_text("raise SystemExit('Offline bundle mismatch')\n")
        with self.assertRaisesRegex(ValueError, "offline --check failed"):
            authority.activation_config(self.fx.article, self.fx.campaign_root, self.fx.archive_path)

    def test_active_pointer_never_silently_falls_back_on_invalid_proof(self):
        dump(self.fx.pointer, {"schema_version": 1, "active": "true"})
        with self.assertRaisesRegex(ValueError, "Malformed"):
            authority.load_current_authority(pointer_path=self.fx.pointer)
        self.fx.pointer.unlink()
        with self.assertRaisesRegex(ValueError, "does not exist"):
            authority.load_current_authority(pointer_path=self.fx.pointer)

    def test_historical_reports_are_archived_before_current_manifest_replacement(self):
        out = self.fx.root / "reports"
        out.mkdir()
        target = out / "he2_bayesian_publication_manifest.csv"
        original = self.fx.prior.read_bytes()
        target.write_bytes(original)
        (out / "he2_bayesian_publication_manifest.md").write_text("Frozen historical report\n")
        archived = archive_previous_reports(out, authority.verify_authority(self.fx.config).rows)
        self.assertEqual((archived / target.name).read_bytes(), original)
        self.assertEqual(target.read_bytes(), original)
        self.assertTrue((archived / "archive_manifest.json").is_file())
        current = authority.verify_authority(self.fx.config).rows
        write_csv(target, current)
        self.assertIsNone(archive_previous_reports(out, current))
        changed = copy.deepcopy(current)
        changed[0]["crps_exact"] = "0.124"
        same_ids_archive = archive_previous_reports(out, changed)
        self.assertEqual((same_ids_archive / target.name).read_bytes(), target.read_bytes())


if __name__ == "__main__":
    unittest.main()
