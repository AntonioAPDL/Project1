#!/usr/bin/env python3
"""Run the fixed, bounded calibration preparation checks, never model fits."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

REPO = Path(__file__).resolve().parents[1]


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def source_state():
    names = subprocess.check_output(
        ['git', 'ls-files', '-z', 'R', 'scripts', 'tests', 'config'], cwd=REPO).decode().split('\0')
    names += ['DISC_Optimal_Synth_Ranges_W.r', 'DISC_Optimal_Synth_Ranges_W_transfer_forecast.r',
              'OptimalModelSLexAL.r']
    # Source/config only, not tracked example data or image outputs.
    return {name: sha256(REPO / name) for name in sorted(set(names))
            if name and Path(name).suffix.lower() in {'.r', '.py', '.json', '.cpp', '.h'}}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', required=True, type=Path)
    args = p.parse_args(argv)
    output = args.output.resolve()
    if output.exists():
        raise ValueError('Use a fresh qualification directory')
    before = source_state()
    output.mkdir(parents=True)
    r_results = output / 'r_results.json'
    r_code = '''
files <- c("tests/R/test_calibration_input_contract.R",
 "tests/R/test_calibration_gaussian_inputs.R", "tests/R/test_calibration_quantile_inputs.R",
 "tests/R/test_calibration_prior_controls.R",
 "tests/testthat/test_calibration_compact_outputs.R",
 "tests/testthat/test_calibration_compact_plots.R",
 "tests/testthat/test_calibration_driver_adapters.R",
 "tests/testthat/test_calibration_finalize_forecast.R",
 "tests/testthat/test_calibration_selection.R")
results <- lapply(files, function(file) {
 x <- testthat::test_file(file, reporter="summary", stop_on_failure=TRUE, stop_on_warning=TRUE)
 tab <- as.data.frame(x)
 stopifnot(nrow(tab)>0, !any(tab$failed), !any(tab$error), !any(tab$warning), !any(tab$skipped))
 list(file=file, blocks=nrow(tab), passed=sum(tab$passed), failed=sum(tab$failed),
      errors=sum(tab$error), warnings=sum(tab$warning), skipped=sum(tab$skipped))
})
jsonlite::write_json(results, commandArgs(trailingOnly=TRUE)[1], auto_unbox=TRUE, pretty=TRUE)
'''
    commands = [
        ('python', [sys.executable, '-m', 'pytest',
                    'tests/python/test_prepare_calibration_inputs.py',
                    'tests/python/test_calibration_preparation_status.py', '-q',
                    '--junitxml', str(output / 'python_results.xml')]),
        ('r', ['Rscript', '-e', r_code, str(r_results)]),
        ('legacy_defaults', ['Rscript', 'tests/R/test_calibration_legacy_defaults.R']),
    ]
    environment = dict(os.environ, OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1',
                       MKL_NUM_THREADS='1', VECLIB_MAXIMUM_THREADS='1')
    attempts = []
    for name, command in commands:
        start = time.monotonic()
        log = output / f'{name}.log'
        resources = output / f'{name}.resources.txt'
        with log.open('wb') as stream:
            run = subprocess.run(['/usr/bin/time', '-v', '-o', str(resources), *command],
                                 cwd=REPO, env=environment, stdout=stream,
                                 stderr=subprocess.STDOUT, timeout=600, check=False)
        attempts.append(dict(name=name, command=command, returncode=run.returncode,
                             elapsed_seconds=time.monotonic()-start,
                             log=dict(path=str(log), sha256=sha256(log)),
                             resources=dict(path=str(resources), sha256=sha256(resources))))
        print(f'{name}: exit={run.returncode}, {attempts[-1]["elapsed_seconds"]:.2f}s', flush=True)
        if run.returncode:
            break
    after = source_state()
    passed = len(attempts) == len(commands) and all(a['returncode'] == 0 for a in attempts) and before == after
    r_summary = json.loads(r_results.read_text()) if r_results.exists() else []
    xml = output / 'python_results.xml'
    py_cases = list(ET.parse(xml).getroot().iter('testcase')) if xml.exists() else []
    py_bad = sum(any(case.find(tag) is not None for tag in ('failure', 'error', 'skipped')) for case in py_cases)
    passed = passed and bool(r_summary) and bool(py_cases) and py_bad == 0
    report = dict(schema_version=1, kind='bounded_calibration_preparation_qualification',
                  status='pass' if passed else 'fail', model_fits_executed=False,
                  source_revision=subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=REPO, text=True).strip(),
                  source_unchanged_during_checks=before == after, sources=before,
                  numerical_threads=1, commands=attempts, r_tests=r_summary,
                  r_expectations=sum(row['passed'] for row in r_summary),
                  python_cases=len(py_cases), python_failed_errors_or_skipped=py_bad,
                  legacy_parsed_source_comparisons=5 if len(attempts) == 3 and attempts[-1]['returncode'] == 0 else 0)
    (output / 'qualification.json').write_text(json.dumps(report, indent=2, sort_keys=True) + '\n')
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())
