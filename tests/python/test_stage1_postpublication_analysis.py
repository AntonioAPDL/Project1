import hashlib
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
from analyze_stage1_weather import protected_identity


def setup(tmp_path, name='README.md'):
    root = tmp_path / 'runtime'
    root.mkdir()
    old = b'initial planning notes\n'
    p = tmp_path / 'repo/docs/model_audit' / name
    p.parent.mkdir(parents=True)
    p.write_bytes(b'published notes\n')
    backup = root / 'premerge_planning_copy'
    backup.mkdir()
    (backup / name).write_bytes(old)
    (root / 'publication.json').write_text(json.dumps({'planning_notes_backed_up': str(backup)}))
    item = {'path': str(p), 'bytes': len(old), 'sha256': hashlib.sha256(old).hexdigest()}
    return root, p, backup, item


@pytest.mark.parametrize('name', ['README.md', 'stage1_weather_source_qualification_plan_20261207.md'])
def test_published_planning_original_is_preserved(tmp_path, name):
    root, _, _, item = setup(tmp_path, name)
    assert protected_identity(item, root) == 'original_planning_note_preserved_in_publication_backup'


def test_unmodified_reference_stays_directly_checked(tmp_path):
    root, p, backup, item = setup(tmp_path)
    p.write_bytes((backup / p.name).read_bytes())
    assert protected_identity(item, root) == 'unchanged'


@pytest.mark.parametrize('failure', ['missing_publication', 'altered_backup', 'wrong_registered_backup', 'unapproved_reference'])
def test_publication_does_not_allow_reference_substitution(tmp_path, failure):
    root, p, backup, item = setup(tmp_path, 'inputs.json' if failure == 'unapproved_reference' else 'README.md')
    if failure == 'missing_publication':
        (root / 'publication.json').unlink()
    elif failure == 'altered_backup':
        (backup / p.name).write_bytes(b'changed')
    elif failure == 'wrong_registered_backup':
        (root / 'publication.json').write_text(json.dumps({'planning_notes_backed_up': str(root / 'different')}))
    with pytest.raises(ValueError, match='Protected pre-existing file changed'):
        protected_identity(item, root)
