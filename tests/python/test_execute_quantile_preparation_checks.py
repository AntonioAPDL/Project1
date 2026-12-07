"""Orchestrator contracts only: no R, package compilation or fitting."""
from __future__ import annotations

import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import execute_quantile_preparation_checks as execute


class BoundedPreparationOrchestratorTests(unittest.TestCase):
    @contextlib.contextmanager
    def mocked_execution(self, directory, runner, *, hash_file=None, protected=None):
        """Exercise controller ordering without starting a child process."""
        root = Path(directory)
        out = root / "fresh_evidence"
        archive = root / "pinned.tar.gz"
        archive.write_bytes(b"archive identity is not exercised by this controller test")
        jobs = [dict(name=name, command=["never_execute"], tier="A", seconds=1, evidence=None)
                for name in ("first", "dependent")]

        def inventory(path):
            (Path(path) / "source_manifest.initial.json").write_text(
                json.dumps({"protected": {"article": "original"}}))

        with contextlib.ExitStack() as stack:
            stack.enter_context(patch.object(execute, "protected_output_roots", return_value=set()))
            stack.enter_context(patch.object(execute, "plan", return_value=jobs))
            stack.enter_context(patch.object(execute.supervisor, "inventory", side_effect=inventory))
            run = stack.enter_context(patch.object(execute.supervisor, "run", side_effect=runner))
            stack.enter_context(patch.object(execute.supervisor, "protected",
                return_value=protected if protected is not None else {"article": "original"}))
            if hash_file is not None:
                stack.enter_context(patch.object(execute.supervisor, "sha", side_effect=hash_file))
            stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
            yield out, archive, run

    def test_declared_native_matrix_is_only_18_small_synthetic_cells(self):
        jobs = execute.plan(Path("/tmp/quantile_contract_only"), Path("/tmp/pinned.tar.gz"))
        cells = [j for j in jobs if "scripts/run_quantile_audit_integration.R" in j["command"]]
        self.assertEqual(len(cells), 18)
        observed = set()
        for job in cells:
            argv = job["command"]
            k = argv.index("scripts/run_quantile_audit_integration.R")
            self.assertEqual(argv[k + 3], "sample")
            self.assertEqual(argv[-2:], ["short", "structured_ig"])
            self.assertEqual(Path(argv[k + 4]).name, "fixture")
            self.assertEqual(job["tier"], "B")
            self.assertLessEqual(job["seconds"], 240)
            observed.add((argv[k + 1], argv[k + 2], float(argv[k + 6])))
        self.assertEqual(observed, {(r, f, p) for r in ("U", "drop", "keep")
                                    for f in ("al", "exal") for p in (.05, .5, .95)})
        self.assertTrue(all("R CMD INSTALL" not in " ".join(j["command"]) for j in jobs))
        self.assertTrue(all("--full-data" not in j["command"] for j in jobs))

    def test_dry_run_neither_creates_output_nor_calls_supervisor(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "not_created"
            printed = io.StringIO()
            with patch.object(execute.supervisor, "inventory", side_effect=AssertionError("unexpected inventory")), \
                 patch.object(execute.supervisor, "run", side_effect=AssertionError("unexpected execution")), \
                 patch.object(execute.supervisor, "write", side_effect=AssertionError("unexpected write")), \
                 contextlib.redirect_stdout(printed):
                execute.main(["--output", str(out), "--cran-tarball", str(Path(tmp) / "not_downloaded.tar.gz")])
            self.assertFalse(out.exists())
            plan = json.loads(printed.getvalue())
            self.assertEqual(plan["history_rows"], 48)
            self.assertFalse(plan["full_data_execution_permitted"])
            self.assertFalse(plan["publication_changes_permitted"])

    def test_execute_refuses_existing_output_before_any_supervised_work(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "existing"; out.mkdir()
            archive = Path(tmp) / "archive.tar.gz"; archive.write_bytes(b"unread fixture")
            with patch.object(execute.supervisor, "inventory", side_effect=AssertionError("unexpected inventory")), \
                 patch.object(execute.supervisor, "run", side_effect=AssertionError("unexpected execution")), \
                 contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit):
                    execute.main(["--output", str(out), "--cran-tarball", str(archive), "--execute"])
            self.assertEqual(list(out.iterdir()), [])

    def test_worktree_and_article_output_paths_are_refused_before_writes(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"; repo.mkdir()
            article = Path(tmp) / "article"; article.mkdir()
            archive = Path(tmp) / "archive.tar.gz"; archive.write_bytes(b"unread fixture")
            with patch.object(execute, "ROOT", repo), patch.object(execute.supervisor, "ARTICLE", article), \
                 patch.object(execute.supervisor, "inventory", side_effect=AssertionError("unexpected inventory")), \
                 patch.object(execute.supervisor, "run", side_effect=AssertionError("unexpected execution")), \
                 contextlib.redirect_stderr(io.StringIO()):
                for parent in (repo, article):
                    out = parent / "must_not_be_created"
                    with self.subTest(parent=parent), self.assertRaises(SystemExit):
                        execute.main(["--output", str(out), "--cran-tarball", str(archive), "--execute"])
                    self.assertFalse(out.exists())

    def test_cli_exposes_no_full_data_or_approval_bypass(self):
        with tempfile.TemporaryDirectory() as tmp:
            for extra in ("--full-data", "--approve-all", "--promote"):
                with self.subTest(extra=extra), contextlib.redirect_stderr(io.StringIO()):
                    with self.assertRaises(SystemExit):
                        execute.main(["--output", str(Path(tmp) / "unused"),
                                      "--cran-tarball", str(Path(tmp) / "unused.tar.gz"), extra])
            self.assertEqual(list(Path(tmp).iterdir()), [])

    def test_failed_child_stops_before_dependent_job_and_records_failure(self):
        def failed(*_args, **_kwargs):
            return {"case": "first", "status": "process_failed", "evidence_counts": {}}

        with tempfile.TemporaryDirectory() as tmp, self.mocked_execution(tmp, failed) as (out, archive, run):
            with self.assertRaises(SystemExit) as caught:
                execute.main(["--output", str(out), "--cran-tarball", str(archive), "--execute"])
            self.assertEqual(caught.exception.code, 1)
            self.assertEqual(run.call_count, 1)
            closeout = json.loads((out / "closeout.json").read_text())
            self.assertEqual(closeout["status"], "dependent_work_stopped")
            self.assertEqual(closeout["case"], "first")
            self.assertEqual(closeout["full_data_fits_started"], 0)

    def test_source_drift_stops_before_dependent_job(self):
        state = {"changed": False}

        def hash_file(path):
            return "changed" if state["changed"] and Path(path).name == "run_quantile_model_audit.py" else "stable"

        def completed(*_args, **_kwargs):
            state["changed"] = True
            return {"case": "first", "status": "process_completed", "evidence_counts": {}}

        with tempfile.TemporaryDirectory() as tmp, self.mocked_execution(
                tmp, completed, hash_file=hash_file) as (out, archive, run):
            with self.assertRaisesRegex(RuntimeError, "controller source changed"):
                execute.main(["--output", str(out), "--cran-tarball", str(archive), "--execute"])
            self.assertEqual(run.call_count, 1)
            closeout = json.loads((out / "closeout.json").read_text())
            self.assertEqual(closeout["status"], "dependent_work_stopped")
            self.assertEqual(closeout["reason"], "controller_source_changed")
            self.assertEqual(closeout["full_data_fits_started"], 0)

    def test_final_preservation_failure_prevents_successful_closeout(self):
        def completed(*_args, **_kwargs):
            return {"status": "process_completed", "evidence_counts": {}}

        with tempfile.TemporaryDirectory() as tmp, self.mocked_execution(
                tmp, completed, protected={"article": "modified"}) as (out, archive, run):
            with self.assertRaises(SystemExit) as caught:
                execute.main(["--output", str(out), "--cran-tarball", str(archive), "--execute"])
            self.assertEqual(caught.exception.code, 1)
            self.assertEqual(run.call_count, 2)
            closeout = json.loads((out / "closeout.json").read_text())
            self.assertEqual(closeout["status"], "preservation_failed")
            self.assertFalse(closeout["protected_unchanged"])
            self.assertEqual(closeout["full_data_fits_started"], 0)


if __name__ == "__main__":
    unittest.main()
