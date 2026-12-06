#!/usr/bin/env python3
"""Record installed R package identities after an audit, without fitting or testing.

This is a current installation snapshot, not a reconstruction of function origins
inside an earlier R process. No packages are installed or model code executed.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import subprocess

PACKAGES = ("testthat", "jsonlite", "Rcpp", "RcppArmadillo", "dlm", "exdqlm",
            "truncnorm", "expint", "numDeriv", "nimble", "crch", "GIGrvg", "HyperbolicDist")
REPO = Path(__file__).resolve().parents[1]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def utc_time(timestamp=None):
    value = dt.datetime.now(dt.timezone.utc) if timestamp is None else dt.datetime.fromtimestamp(timestamp, dt.timezone.utc)
    return value.isoformat()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="JSON snapshot filename")
    args = parser.parse_args()
    expression = r'''
packages <- c(PACKAGES_JSON)
records <- lapply(packages, function(package) {
  path <- tryCatch(find.package(package, lib.loc = .libPaths(), quiet = TRUE),
                   error = function(e) character(0))
  if (length(path) < 1L) return(list(package = package, present = FALSE, version = NULL, path = NULL))
  path <- normalizePath(path[[1L]], mustWork = TRUE)
  desc <- read.dcf(file.path(path, "DESCRIPTION"))
  list(package = package, present = TRUE, version = unname(desc[1L, "Version"]), path = path)
})
result <- list(R_version = R.version.string, R_platform = R.version$platform,
               R_home = R.home(), library_paths = .libPaths(), packages = records)
cat(jsonlite::toJSON(result, auto_unbox = TRUE, null = "null", pretty = TRUE))
'''.replace("PACKAGES_JSON", ",".join(json.dumps(p) for p in PACKAGES))
    env = os.environ.copy()
    for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
        env[name] = "1"
    command = ["Rscript", "--vanilla", "-e", expression]
    process = subprocess.run(command, cwd=REPO, env=env, capture_output=True, text=True, timeout=60, check=False)
    if process.returncode:
        raise SystemExit(f"R installation metadata query failed ({process.returncode}): {process.stderr}")
    result = json.loads(process.stdout)
    for record in result["packages"]:
        record["files"] = {}
        if not record["present"]:
            continue
        root = Path(record["path"])
        for relative in ("DESCRIPTION", f"R/{record['package']}.rdb", f"R/{record['package']}.rdx"):
            path = root / relative
            exists = path.is_file()
            record["files"][relative] = {"path": str(path), "present": exists,
                "sha256": digest(path) if exists else None,
                "modified_utc": utc_time(path.stat().st_mtime) if exists else None}
    result.update(schema_version=1, captured_utc=utc_time(), capture_label="snapshot_after_tests",
        interpretation="Current installed-package resolution under Rscript --vanilla. Package paths and file hashes identify this installation snapshot; they do not reconstruct historical function origins. Per-case loaded namespaces are recorded separately.",
        recorder={"path": str(Path(__file__).resolve()), "sha256": digest(Path(__file__).resolve())},
        metadata_query={"command": command, "cwd": str(REPO), "stderr": process.stderr,
                        "R_expression_sha256": hashlib.sha256(expression.encode()).hexdigest()})
    output = args.output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n")
    present = sum(p["present"] for p in result["packages"])
    print(f"Installed R package snapshot: {present}/{len(PACKAGES)} present; wrote {output}")


if __name__ == "__main__":
    main()
