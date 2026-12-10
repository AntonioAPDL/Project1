"""The offline CLI can load without an external legacy runtime tree."""
import importlib.util
from pathlib import Path
import socket
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import collect_gefs_mean_future as future


def test_local_reference_supports_offline_plan_without_legacy_runtime(tmp_path, monkeypatch, capsys):
    def refuse(*args, **kwargs):
        raise AssertionError("Portable plan attempted network access")
    monkeypatch.setattr(socket, "create_connection", refuse)
    monkeypatch.setattr(socket, "getaddrinfo", refuse)
    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(future.preflight, "BASE", tmp_path / "no_external_runtime")
    spec = importlib.util.spec_from_file_location("portable_gefs_continuation",
        ROOT / "scripts/continue_gefs_mean_future.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.REFERENCE == ROOT / "scripts/reference/legacy_continuation.py"
    assert module.identity(module.REFERENCE)["sha256"] == "fd22ebaa988fae36d806f73ad72c3f7dcf4a1774883a9ba1847bd633e5804d40"
    monkeypatch.setattr(sys, "argv", [str(ROOT / "scripts/continue_gefs_mean_future.py"), "plan"])
    assert module.main() == 0
    assert '"network_requests": 0' in capsys.readouterr().out
    assert not (tmp_path / "no_external_runtime").exists()
