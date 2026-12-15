"""Read-only union of a closed NWM campaign and its small reviewed correction.

The parent checkpoint is never copied or changed. Only originally held keys
may be replaced. A correction is evidence of numerical preparation, not a
scientific source decision.
"""
import json
from pathlib import Path
import sqlite3

from audit_nwm_recovery import sha, insist


def checked(reference):
    p=Path(reference['path'])
    insist(p.is_absolute() and p.resolve()==p and p.is_file() and not p.is_symlink()
        and p.stat().st_size==reference['bytes'] and sha(p)==reference['sha256'],
        'CHECKPOINT_REFERENCE_CHANGED')
    return p


def connect(root):
    root=Path(root)
    descriptor=root/'candidate.delta.json'
    if not descriptor.exists():
        c=sqlite3.connect((root/'state.sqlite').as_uri()+'?mode=ro',uri=True)
        c.row_factory=sqlite3.Row
        return c
    spec=json.loads(descriptor.read_bytes())
    insist(spec['kind']=='nwm_closed_campaign_correction_v1'
        and spec['source_adopted'] is False and spec['fitting_authorized'] is False,
        'CORRECTION_PERMISSION_SCOPE')
    parent=checked(spec['parent_checkpoint']);delta=checked(spec['delta_checkpoint'])
    c=sqlite3.connect(':memory:',uri=True);c.row_factory=sqlite3.Row
    c.execute('ATTACH DATABASE ? AS original',(parent.as_uri()+'?mode=ro',))
    c.execute('ATTACH DATABASE ? AS correction',(delta.as_uri()+'?mode=ro',))
    expected=set(spec['replacement_keys'])
    held={r[0] for r in c.execute("SELECT key FROM original.tasks WHERE state='HOLD'")}
    actual={r[0] for r in c.execute('SELECT key FROM correction.tasks')}
    insist(len(expected)==len(spec['replacement_keys']) and expected==held==actual,
        'CORRECTION_MUST_MATCH_EXACT_ORIGINAL_HOLD_DOMAIN')
    insist(c.execute("SELECT COUNT(*) FROM original.batches WHERE state!='CLOSED'").fetchone()[0]==0
        and c.execute("SELECT COUNT(*) FROM correction.batches WHERE state!='CLOSED'").fetchone()[0]==0,
        'CLOSED_CHECKPOINTS_REQUIRED')
    insist(c.execute('SELECT COUNT(*) FROM original.batches o JOIN correction.batches d USING(id)').fetchone()[0]==0,
        'CORRECTION_BATCH_ID_COLLISION')
    columns=[r[1] for r in c.execute('PRAGMA original.table_info(tasks)')]
    insist(columns==[r[1] for r in c.execute('PRAGMA correction.table_info(tasks)')],
        'MATCHING_CHECKPOINT_SCHEMAS_REQUIRED')
    # Every correction key already exists in the parent. A simple left join
    # avoids SQLite materializing a multi-GiB UNION ALL view for later joins.
    quoted=lambda name:'"'+name.replace('"','""')+'"'
    fields=', '.join('o.'+quoted(k)+' AS '+quoted(k) if k=='key' else
        'CASE WHEN d.key IS NULL THEN o.'+quoted(k)+' ELSE d.'+quoted(k)+' END AS '+quoted(k) for k in columns)
    c.execute('CREATE TEMP VIEW tasks AS SELECT '+fields+' FROM original.tasks o LEFT JOIN correction.tasks d USING(key)')
    c.executescript('''
    CREATE TEMP VIEW uses AS SELECT * FROM original.uses;
    CREATE TEMP VIEW batches AS SELECT * FROM original.batches UNION ALL SELECT * FROM correction.batches;
    ''')
    c.execute('PRAGMA query_only=ON')
    return c
