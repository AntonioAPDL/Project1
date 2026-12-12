"""Tampered offline artifacts must fail before becoming saved evidence."""
import gzip
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
import qualify_nldas_owned_worker_offline as qualification


@pytest.mark.parametrize('compressed', [False, True])
def test_known_private_reflection_is_refused_even_inside_gzip(tmp_path, compressed):
    raw = b'public prefix ' + qualification.PASSWORD.encode() + b' public suffix'
    path = tmp_path / ('native.response.gz' if compressed else 'public.json')
    path.write_bytes(gzip.compress(raw) if compressed else raw)
    with pytest.raises(AssertionError):
        qualification._read_artifacts(tmp_path)


def test_compressed_expansion_cannot_exceed_native_entity_limit(tmp_path):
    (tmp_path / 'native.response.gz').write_bytes(gzip.compress(b'x' * 65537))
    with pytest.raises(AssertionError):
        qualification._read_artifacts(tmp_path)
