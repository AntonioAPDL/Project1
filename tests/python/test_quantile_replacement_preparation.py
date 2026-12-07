"""Small file fixtures validate preparation/protection; no model is executed."""
from __future__ import annotations

import copy
import csv
import datetime as dt
import io
import json
from pathlib import Path
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import current_publication_authority as authority
import prepare_quantile_replacement as prep


def dump(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2) + "\n")


class PreparationFixture:
    def __init__(self, root):
        self.root = root
        self.repo = root / "repo"
        self.repo.mkdir()
        self.config = json.loads((ROOT / "config/quantile_replacement_preparation.json").read_text())
        self.config.update(source_paths=["model.R"], authority_pointer="pointer.json",
                           dependency_identity_receipt=str(root / "dependencies.json"),
                           cran_review_directory=str(root / "cran_pending"))
        (self.repo / "model.R").write_text("# Frozen fixture source; never executed\n")
        self.config_path = self.repo / "preparation.json"
        dump(self.config_path, self.config)
        deps = {}
        for name in ("exdqlm", "expint", "Rcpp", "truncnorm"):
            p = root / "library" / name / "DESCRIPTION"
            p.parent.mkdir(parents=True)
            p.write_text(f"Package: {name}\nVersion: fixture\n")
            deps[f"dependency.{name}"] = {"version": "fixture", "path": str(p.parent),
                                          "sha256": {str(p): prep.sha256(p)}}
        dump(root / "dependencies.json", deps)
        rows, origins, archive = [], {}, {}
        for cutoff in authority.CUTOFFS:
            end = dt.datetime.strptime(cutoff, "%Y%m%d").date()
            start = dt.date(1987, 5, 29)
            n = (end - start).days + 1
            shared = root / "inputs" / cutoff
            retro = shared / "retros/retros.csv"
            retro.parent.mkdir(parents=True)
            with retro.open("w", newline="") as stream:
                writer = csv.writer(stream)
                writer.writerow(["Date", "USGS", "GloFAS", "NWS3.0"])
                for i in range(n):
                    writer.writerow([(start + dt.timedelta(days=i)).isoformat(), 1, 2, 3])
            hashes = {"retros/retros.csv": prep.sha256(retro)}
            for rel in ("forecasts/nws_forecast.csv", "forecasts/glofas_forecast.csv",
                        "covariates/covariate_features.csv", "covariates/cov_01_PPT.csv",
                        "covariates/cov_02_SOIL.csv", "covariates/cov_03_PCA.csv"):
                p = shared / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text("Date,value\n2010-01-01,1\n")
                hashes[rel] = prep.sha256(p)
            inputs = {}
            for family in authority.FAMILIES:
                rid = f"fixture_{cutoff}_{family}"
                run = root / "old_runs" / rid
                run.mkdir(parents=True)
                cfg = run / "resolved_config.yaml"
                cfg.write_text("fit: {}\nmodels: {}\nprivate_unrelated_setting: never_export\n")
                score = run / "score.csv"
                score.write_text("mean_crps\n0.25\n")
                rows.append({"cutoff": cutoff, "family": family, "run_id": rid,
                             "run_root": str(run), "resolved_config_path": str(cfg), "score_source": str(score)})
                inputs[family] = {"run_id": rid, "shared_root": str(shared), "sha256": hashes,
                                  "response_max_abs_difference": 0}
                if family in authority.GAUSSIAN:
                    archive[rid] = {"source": str(run / "fit.RData"), "archived_copy": str(root / "archive" / rid),
                                    "sha256": "existing_proof_only", "bytes": 1}
            origins[cutoff] = {"start": start.isoformat(), "end": end.isoformat(), "historical_rows": n,
                               "forecast_start": (end + dt.timedelta(days=1)).isoformat(),
                               "forecast_end": (end + dt.timedelta(days=28)).isoformat(), "feature_names": ["PPT"],
                               "comparisons": {f: {"response_max_abs_difference": 0, "X_max_abs_difference": 0,
                                                    "X_future_max_abs_difference": 0} for f in authority.GAUSSIAN},
                               "source_inputs": inputs}
        self.gate = root / "gate.json"
        dump(self.gate, {"passed": True, "numerical_tolerance": 1e-12, "cutoffs": origins})
        archive_path = root / "archive.json"
        dump(archive_path, {"source_fits_deleted": False, "fits": archive})
        self.manifest = root / "article/manifest.csv"
        self.manifest.parent.mkdir()
        with self.manifest.open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
            writer.writeheader(); writer.writerows(rows)
        pointer_data = {"article_root": str(self.manifest.parent), "proofs": {
            "input_equivalence": {"path": str(self.gate)}, "fit_archive": {"path": str(archive_path)}}}
        self.pointer = self.repo / "pointer.json"
        dump(self.pointer, pointer_data)
        self.active = authority.CurrentAuthority(rows, pointer_data, self.manifest, root / "campaign", {"passed": True})

    def prepare(self, output=None):
        with patch.object(authority, "load_current_authority", return_value=self.active) as reader:
            result = prep.prepare(self.repo, self.config_path, output or self.root / "prepared")
            reader.assert_called_once_with(self.repo, deep=False, pointer_path=self.pointer)
        return result


class PreparationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.fx = PreparationFixture(Path(self.tmp.name))

    def test_complete_preparation_is_210_separately_pending_slots_and_retains_authority(self):
        original = self.fx.manifest.read_bytes()
        result = self.fx.prepare()
        self.assertEqual(result["slot_count"], 210)
        self.assertFalse(result["execution_permitted"])
        self.assertEqual(self.fx.manifest.read_bytes(), original)
        bundle = self.fx.root / "prepared"
        slots = prep.read_json(bundle / "pending_slots.json")
        self.assertEqual(len({x["slot_id"] for x in slots}), 210)
        self.assertTrue(all(x["explicit_approval_required_for_this_run"] and x["approval_id"] is None
                            and x["run_command"] is None and not x["execution_permitted"] for x in slots))
        self.assertEqual(prep.verify(bundle)["status"], "verified_preparation_only")
        self.assertNotIn("private_unrelated_setting", (bundle / "historical_model_settings.json").read_text())
        inputs = prep.read_json(bundle / "input_metadata.json")
        self.assertEqual(inputs["origins"]["20221225"]["historical_rows"], 12995)
        study = prep.read_json(bundle / "validation_protocol.json")
        self.assertFalse(study["execution_permitted"])
        self.assertIsNone(study["selection_rule"])
        self.assertEqual(study["development_origins"], [])

    def test_configuration_cannot_grant_fit_or_replacement_permission(self):
        for key in ("execution_permitted", "authority_replacement_permitted"):
            with self.subTest(key=key):
                cfg = copy.deepcopy(self.fx.config); cfg[key] = True
                with self.assertRaisesRegex(ValueError, "prohibited"):
                    prep.validate_config(cfg)
        cfg = copy.deepcopy(self.fx.config); cfg["approval_policy"] = "already_approved"
        with self.assertRaisesRegex(ValueError, "[Ee]ach full-data"):
            prep.validate_config(cfg)
        for key, value in (("execution_permitted", True),
                           ("each_full_history_confirmation_requires_explicit_user_approval", False)):
            cfg = copy.deepcopy(self.fx.config)
            cfg["development_validation"][key] = value
            with self.assertRaisesRegex(ValueError, "cannot authorize"):
                prep.validate_config(cfg)

    def test_pending_parameter_fields_accept_proposals_without_authorizing_them(self):
        cfg = copy.deepcopy(self.fx.config)
        cfg["choices"]["state_discounts"]["value"] = {"trend": .99999}
        cfg["choices"]["epsilon_anchor_weight"]["value"] = "history_length"
        self.assertEqual(prep.validate_config(cfg)["mode"], "preparation_only")
        cfg["choices"]["state_discounts"]["value"]["trend"] = 1.1
        with self.assertRaisesRegex(ValueError, "state_discounts"):
            prep.validate_config(cfg)

    def test_duplicate_or_missing_authority_cells_refuse_slot_plan(self):
        rows = self.fx.active.rows
        with self.assertRaisesRegex(ValueError, "45 unique"):
            prep.planned_slots(rows[:-1], self.fx.config["choices"])
        with self.assertRaisesRegex(ValueError, "45 unique"):
            prep.planned_slots(rows[:-1] + [rows[0]], self.fx.config["choices"])

    def test_history_reader_detects_duplicate_or_reordered_days(self):
        p = self.fx.root / "bad.csv"
        p.write_text("Date,USGS,GloFAS,NWS3.0\n2010-01-01,1,2,3\n2010-01-01,1,2,3\n")
        with self.assertRaisesRegex(ValueError, "Non-daily"):
            prep.inspect_history(p, "2010-01-01", "2010-01-02", 2)

    def test_changed_historical_input_refuses_preparation_before_output(self):
        p = self.fx.root / "inputs/20210123/retros/retros.csv"
        with p.open("a") as stream: stream.write("2021-01-24,1,2,3\n")
        with self.assertRaisesRegex(ValueError, "Frozen shared input changed"):
            self.fx.prepare()
        self.assertFalse((self.fx.root / "prepared").exists())

    def test_changed_generated_or_protected_files_fail_integrity(self):
        self.fx.prepare()
        bundle = self.fx.root / "prepared"
        (self.fx.repo / "model.R").write_text("# changed\n")
        with self.assertRaisesRegex(ValueError, "Protected evidence drift"):
            prep.verify(bundle)
        (bundle / "pending_slots.csv").write_text("tampered\n")
        with self.assertRaisesRegex(ValueError, "Prepared evidence changed"):
            prep.verify(bundle)

    def test_protected_roots_and_existing_outputs_are_never_written(self):
        with self.assertRaisesRegex(ValueError, "protected root"):
            self.fx.prepare(self.fx.repo / "new_output")
        with self.assertRaisesRegex(ValueError, "protected root"):
            self.fx.prepare(Path(self.fx.active.rows[0]["run_root"]) / "new_output")
        self.fx.prepare()
        with self.assertRaisesRegex(ValueError, "new directory"):
            self.fx.prepare()

    def test_no_full_run_or_approval_bypass_cli_exists(self):
        for argv in (["execute"], ["prepare", "--output-dir", "unused", "--execute"],
                     ["prepare", "--output-dir", "unused", "--approved"]):
            with self.subTest(argv=argv), patch("sys.stderr", new=io.StringIO()):
                with self.assertRaises(SystemExit): prep.main(argv)

    def test_source_identity_subprocess_is_git_read_only(self):
        with patch.object(prep.subprocess, "run") as proc:
            proc.return_value.returncode = 0; proc.return_value.stdout = "fixture_commit\n"
            result = prep.source_snapshot(self.fx.repo, self.fx.config)
        self.assertEqual(proc.call_args_list[0].args[0], ["git", "-C", str(self.fx.repo), "rev-parse", "HEAD"])
        self.assertEqual(proc.call_args_list[1].args[0], ["git", "-C", str(self.fx.repo), "status", "--porcelain",
                                                       "--untracked-files=normal", "--", "model.R"])
        self.assertEqual(result["commit"], "fixture_commit")


def source_fixture():
    texts = {k: "# fixture\n" for k in prep.CRAN_FILES}
    texts["DESCRIPTION"] = "Version: 1.1.2\nDate/Publication: 2026-09-16 01:00:02 UTC\n"
    texts["NAMESPACE"] = "\n".join(f"export({x})" for x in ("dexal", "pexal", "qexal", "rexal", "get_gamma_bounds"))
    texts["src/exAL.cpp"] = """R::pnorm5(-x, 0.0, 1.0, 1, 1)
double L = mu - 5 * sigma, U = mu + 5 * sigma
log_ ? std::log(density) : density
cdf_value = 1.0 - cdf_value
double qexal(
if (prob <= 0 || prob >= 1)
std::exp(prob)
"""
    texts["R/exal_inference_config.R"] = 'factorization = "structured"'
    texts["R/exdqlmLDVB.R"] = "return(structured)\nnew.gamsig.out <- update_gamma_sigma(\ngs$E.prior.sig.gam + gs$entrop\n.exal_sigmagam_structured_sample("
    texts["R/exal_sigmagam_structured.R"] = "if (psi <= eps)\npmax(besselK(\n(logK(k + h) - logK(k - h)) / (2 * h)\neta_grid <- eta_grid[finite]\neta_grid <- eta_grid[valid_mom]"
    texts["R/quantileSynthesis.R"] = "grid_u > taus[i] & grid_u < taus[i + 1L]"
    return texts


class SourceReviewTests(unittest.TestCase):
    def test_known_risks_are_source_observations_not_numeric_passes(self):
        result = prep.cran_source_findings(source_fixture())
        self.assertEqual(result["scope"], "source_only_no_numeric_execution")
        self.assertTrue(all(result["source_risk_patterns_present"].values()))
        changed = source_fixture()
        changed["src/exAL.cpp"] = changed["src/exAL.cpp"].replace("if (prob <= 0 || prob >= 1)", "if (false)")
        with self.assertRaises((ValueError, IndexError)):
            prep.cran_source_findings(changed)

    def test_pinned_source_review_copies_only_sources_and_never_installs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); archive = root / "fixture.tar.gz"
            with tarfile.open(archive, "w:gz") as stream:
                for name, value in source_fixture().items():
                    raw = value.encode(); member = tarfile.TarInfo("exdqlm/" + name)
                    member.size = len(raw); stream.addfile(member, io.BytesIO(raw))
            config = json.loads((ROOT / "config/quantile_replacement_preparation.json").read_text())
            config["cran"]["sha256"] = prep.sha256(archive)
            config["dependency_identity_receipt"] = str(root / "absent")
            cfg = root / "config.json"; dump(cfg, config)
            result = prep.review_cran(cfg, archive, root / "review", repo=root / "repo")
            self.assertFalse(result["global_installation_performed"])
            self.assertFalse(result["numeric_execution_performed"])
            self.assertEqual(len(result["source_files"]), len(prep.CRAN_FILES))
            self.assertEqual(prep.sha256(root / "review/fixture.tar.gz"), prep.sha256(archive))
            with self.assertRaisesRegex(ValueError, "new directory"):
                prep.review_cran(cfg, archive, root / "review", repo=root / "repo")
            config["cran"]["sha256"] = "bad"; dump(cfg, config)
            with self.assertRaisesRegex(ValueError, "reviewed pin"):
                prep.review_cran(cfg, archive, root / "second", repo=root / "repo")


if __name__ == "__main__":
    unittest.main()
