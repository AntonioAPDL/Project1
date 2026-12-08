"""Offline setup guards. All credential-path fixtures are synthetic temporary files."""
import getpass
import importlib.util
import logging
import os
from pathlib import Path
import stat
import sys
from types import SimpleNamespace
import warnings

import pytest


ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("earthdata_setup", ROOT / "scripts/setup_earthdata_access.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


@pytest.fixture
def prepared(tmp_path, monkeypatch):
    root = tmp_path / "fixture_runtime" / "earthdata"
    root.mkdir(parents=True)
    home = tmp_path / "synthetic_home"
    home.mkdir()
    monkeypatch.setattr(mod.sys, "prefix", str(root / "venv"))
    monkeypatch.setattr(mod.metadata, "version", lambda name: mod.EARTHACCESS_VERSION)
    return root, home


def test_nonterminal_is_refused_before_library_inspection(prepared, monkeypatch):
    root, home = prepared
    monkeypatch.setattr(mod.metadata, "version", lambda name: pytest.fail("must not inspect client"))
    with pytest.raises(ValueError, match="private interactive terminal"):
        mod.login_preflight(root, home=home, environ={}, tty=False)
    assert not list(home.iterdir())


def test_existing_netrc_is_preserved_without_parsing_or_rewriting(prepared):
    root, home = prepared
    path = home / ".netrc"
    raw = b"synthetic noncredential fixture, deliberately not netrc syntax\n"
    path.write_bytes(raw)
    path.chmod(0o600)
    with pytest.raises(ValueError, match="left unchanged"):
        mod.login_preflight(root, home=home, environ={}, tty=True)
    assert path.read_bytes() == raw and stat.S_IMODE(path.stat().st_mode) == 0o600


@pytest.mark.parametrize("name", ["NETRC", "EARTHDATA_USERNAME", "EARTHDATA_PASSWORD", "EARTHDATA_TOKEN"])
def test_environment_conflicts_are_not_echoed(prepared, name):
    root, home = prepared
    with pytest.raises(ValueError, match="environment override") as error:
        mod.login_preflight(root, home=home, environ={name: "PRIVATE_SENTINEL"}, tty=True)
    assert "PRIVATE_SENTINEL" not in str(error.value)
    assert not list(home.iterdir())


@pytest.mark.parametrize("name", [".netrc", ".urs_cookies", ".dodsrc"])
def test_symlink_paths_are_refused(prepared, name):
    root, home = prepared
    (home / name).symlink_to(home / "nonexistent_fixture")
    with pytest.raises(ValueError):
        mod.login_preflight(root, home=home, environ={}, tty=True)
    assert (home / name).is_symlink()


def test_login_uses_only_official_interactive_persistence_and_does_not_print_auth(prepared, monkeypatch, capsys):
    root, home = prepared
    path = home / ".netrc"
    monkeypatch.setattr(mod, "login_preflight", lambda declared_root: path)
    calls = []
    def fake_login(**kwargs):
        calls.append(kwargs)
        path.write_text("synthetic-placeholder")
        path.chmod(0o600)
        return SimpleNamespace(authenticated=True, token="PRIVATE_SENTINEL")
    monkeypatch.setitem(sys.modules, "earthaccess", SimpleNamespace(login=fake_login))
    before_logging = logging.root.manager.disable
    assert mod.interactive_login(root) == 0
    assert calls == [{"strategy": "interactive", "persist": True}]
    assert "PRIVATE_SENTINEL" not in capsys.readouterr().out
    assert logging.root.manager.disable == before_logging
    assert stat.S_IMODE(path.stat().st_mode) == 0o600


@pytest.mark.parametrize("failure", ["exception", "password_echo_warning"])
def test_auth_failure_or_password_echo_fallback_does_not_print_details(prepared, monkeypatch, capsys, failure):
    root, home = prepared
    monkeypatch.setattr(mod, "login_preflight", lambda declared_root: home / ".netrc")
    def fake_login(**kwargs):
        if failure == "password_echo_warning":
            warnings.warn("PRIVATE_SENTINEL", getpass.GetPassWarning)
        raise RuntimeError("PRIVATE_SENTINEL")
    monkeypatch.setitem(sys.modules, "earthaccess", SimpleNamespace(login=fake_login))
    before_logging = logging.root.manager.disable
    before_umask = os.umask(0o077)
    os.umask(before_umask)
    assert mod.interactive_login(root) == 1
    current_umask = os.umask(before_umask)
    assert current_umask == before_umask
    assert logging.root.manager.disable == before_logging
    captured = capsys.readouterr()
    assert "PRIVATE_SENTINEL" not in captured.out + captured.err
    assert not list(home.iterdir())
