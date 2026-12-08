#!/usr/bin/env python3
"""Prepare a runtime-only client, or let its owner log in from a private TTY.

The default prints a plan. Preparation never authenticates. Only the explicit
login command calls the official client; no credentials are accepted as options.
"""
import argparse
import getpass
import hashlib
from importlib import metadata
import json
import logging
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import venv
import warnings


EARTHACCESS_VERSION = "0.17.0"
DEFAULT_RUNTIME = Path(
    "/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/earthdata_access_20261207_r01")


def file_identity(path):
    raw = Path(path).read_bytes()
    return {"path": str(Path(path).resolve()), "bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest()}


def runtime_path(path):
    root = Path(path).resolve()
    if not any(part.endswith("_runtime") for part in root.parent.parts):
        raise ValueError("Use an isolated project runtime directory.")
    return root


def prepare(path):
    if sys.version_info < (3, 11):
        raise ValueError("Preparation requires Python 3.11 or later; use /usr/bin/python3.11 here.")
    root = runtime_path(path)
    root.mkdir(parents=True, exist_ok=False)
    frozen = root / "setup_earthdata_access.py"
    shutil.copyfile(__file__, frozen)
    venv.EnvBuilder(with_pip=True).create(root / "venv")
    python = root / "venv/bin/python"
    report = root / "pip_install_report.json"
    with (root / "installation.log").open("x") as log:
        subprocess.run([str(python), "-m", "pip", "--isolated", "install",
                        "--index-url", "https://pypi.org/simple", "--disable-pip-version-check",
                        "--report", str(report), "earthaccess==" + EARTHACCESS_VERSION],
                       stdout=log, stderr=subprocess.STDOUT, check=True)
    packages = subprocess.check_output([str(python), "-m", "pip", "--isolated", "freeze"], text=True)
    (root / "requirements-resolved.txt").write_text(packages)
    installed = subprocess.check_output([str(python), "-c",
        "from importlib.metadata import version; print(version('earthaccess'))"], text=True).strip()
    if installed != EARTHACCESS_VERSION:
        raise ValueError("Installed client version does not match the pinned version.")
    receipt = {"kind": "earthdata_runtime_client_preparation", "schema_version": 1,
               "python": str(python), "python_version": sys.version.split()[0],
               "earthaccess_version": installed, "script": file_identity(frozen),
               "installation_report": file_identity(report),
               "resolved_requirements": file_identity(root / "requirements-resolved.txt"),
               "authentication_attempted": False, "credential_files_read_or_written": False,
               "model_inputs_retrieved": False, "model_fits_started": 0}
    (root / "preparation.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print("Isolated Earthdata client prepared; no authentication was attempted.")
    print("Run this yourself in a private terminal, without redirecting output:")
    print(str(python) + " " + str(frozen) + " login --runtime-root " + str(root))


def login_preflight(root, *, home=None, environ=None, tty=None):
    root = runtime_path(root)
    if tty is None:
        tty = all(stream.isatty() for stream in (sys.stdin, sys.stdout, sys.stderr))
    if not tty:
        raise ValueError("Login requires your private interactive terminal; do not pipe or log it.")
    if Path(sys.prefix).resolve() != root / "venv":
        raise ValueError("Use the prepared runtime venv's Python interpreter for login.")
    env = os.environ if environ is None else environ
    if any(key in env for key in ("NETRC", "EARTHDATA_USERNAME", "EARTHDATA_PASSWORD", "EARTHDATA_TOKEN")):
        raise ValueError("An authentication environment override exists; resolve it privately before setup.")
    home = Path.home() if home is None else Path(home)
    netrc = home / ".netrc"
    if netrc.exists() or netrc.is_symlink():
        raise ValueError("An existing .netrc was found and left unchanged; review existing access privately.")
    for name in (".urs_cookies", ".dodsrc"):
        path = home / name
        if path.is_symlink() or (path.exists() and not path.is_file()):
            raise ValueError("An existing Earthdata path conflicts with safe setup; nothing was changed.")
    if metadata.version("earthaccess") != EARTHACCESS_VERSION:
        raise ValueError("Use the pinned earthaccess runtime environment.")
    return netrc


def interactive_login(root):
    netrc = login_preflight(root)
    print("The official client will prompt for your username and a hidden password.")
    print("After successful login it saves local credentials in ~/.netrc (mode 600).")
    old_umask = os.umask(0o077)
    old_logging = logging.root.manager.disable
    try:
        # The official client's error responses can include server details. Keep
        # auth logs and exception contents out of this helper's output.
        logging.disable(logging.CRITICAL)
        with warnings.catch_warnings():
            warnings.simplefilter("error", getpass.GetPassWarning)
            import earthaccess
            auth = earthaccess.login(strategy="interactive", persist=True)
        if not auth.authenticated:
            raise RuntimeError("Authentication did not complete.")
        info = netrc.lstat()
        if not stat.S_ISREG(info.st_mode) or stat.S_IMODE(info.st_mode) != 0o600 or info.st_uid != os.geteuid():
            raise RuntimeError("Credential persistence or file permissions did not qualify.")
    except Exception:
        print("Login/setup did not complete. Review the account and any local files privately; no error details were logged.",
              file=sys.stderr)
        return 1
    finally:
        os.umask(old_umask)
        logging.disable(old_logging)
    print("Earthdata login and local credential permissions verified. You can reply 'done' in chat.")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("plan", "prepare", "login"), nargs="?", default="plan")
    parser.add_argument("--runtime-root", type=Path, default=DEFAULT_RUNTIME)
    args = parser.parse_args()
    try:
        if args.command == "prepare":
            prepare(args.runtime_root)
        elif args.command == "login":
            return interactive_login(args.runtime_root)
        else:
            print("Prepare using /usr/bin/python3.11, then run the printed login command yourself.")
            print("Client: earthaccess==" + EARTHACCESS_VERSION)
            print("Runtime: " + str(runtime_path(args.runtime_root)))
            print("Preparation does not log in, read credentials, retrieve model data or fit models.")
    except (ValueError, FileExistsError, metadata.PackageNotFoundError, subprocess.CalledProcessError) as error:
        # These are pre-authentication setup failures, never credential values.
        print(str(error), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
