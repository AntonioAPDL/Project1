#!/usr/bin/env python3
"""Strict compatibility for retained GEFS index ensemble-role text.

Older provider-mean indexes use ``ens mean``; the frozen metadata validator
expects ``ENS=ens mean``. Only that exact terminal token is normalized in
temporary selected-row copies. The original selector and worker retain all
date, field, level, lead, accumulation and range checks. Returned rows retain
their original text, and the original index bytes are never modified.
"""
from __future__ import annotations

from collections import Counter
from datetime import date

HTTP_ROOT = 'https://noaa-gefs-pds.s3.amazonaws.com/'
MAX_INDEX_BYTES = 128 * 1024
TOKENS = {
    'provider_mean': frozenset(('ens mean', 'ENS=ens mean')),
    'control': frozenset(('ENS=low-res ctl',)),
}
CANONICAL = {'provider_mean': 'ENS=ens mean', 'control': 'ENS=low-res ctl'}


def need(ok, message):
    if not ok:
        raise ValueError(message)


def role_signature(task, raw):
    """Check a bounded exact-parent index and report its role-text dialects.

    This is a text audit, not numerical or historical-publication validation.
    Plain ``low-res ctl`` has not been observed in the retained evidence and
    is deliberately not admitted.
    """
    role = task.get('role')
    need(role in TOKENS, 'Unsupported exact parent ensemble role')
    issue, lead = task.get('weather_issue_date'), task.get('lead_hours')
    need(isinstance(issue, str) and date.fromisoformat(issue).isoformat() == issue,
        'Canonical exact parent issue date required')
    need(type(lead) is int and lead in range(54, 721, 6)
        and type(task.get('cycle_hour_utc')) is int and task['cycle_hour_utc'] == 0,
        'Exact 00 UTC parent cycle and supported six-hour lead required')
    stem = 'geavg' if role == 'provider_mean' else 'gec00'
    key = f'gefs.{issue.replace("-", "")}/00/atmos/pgrb2ap5/{stem}.t00z.pgrb2a.0p50.f{lead:03d}'
    need(task.get('source_key') == key and task.get('url') == HTTP_ROOT + key
        and task.get('variables') == ['SOILW', 'APCP'],
        'Exact parent role, date, lead, URL and field identities required')
    need(type(raw) is bytes and 0 < len(raw) <= MAX_INDEX_BYTES,
        'Bounded original index bytes required')
    lines = raw.decode('utf-8', errors='strict').splitlines()
    need(bool(lines), 'Nonempty exact parent index required')
    counts = Counter()
    for line in lines:
        fields = line.split(':')
        need(len(fields) == 7 and fields[-1] in TOKENS[role],
            'Unambiguous exact terminal ensemble-role token required')
        need(fields[2] == 'd=' + issue.replace('-', '') + '00',
            'Index initialization differs from exact parent')
        counts[fields[-1]] += 1
    return dict(role=role, rows=len(lines), terminal_token_counts=dict(sorted(counts.items())),
        original_index_bytes_preserved=True, numerical_validation_performed=False,
        historical_publication_proven=False)


class _SelectedRanges:
    """Expose one already-selected result to the unchanged frozen validator."""
    def __init__(self, task, raw, parent, rows):
        self.task, self.raw, self.parent, self.rows = task, raw, parent, rows

    def selected_ranges(self, task, raw, parent):
        need(task is self.task and raw is self.raw and parent is self.parent,
            'Frozen validation must retain the exact original selector inputs')
        return self.rows


def validate_ranges(worker, selector, task, raw, parent):
    """Run unchanged scientific checks, preserving original selected-row text.

    Call this from a new worker proxy's ``validate_ranges`` method. Neither
    frozen worker/selector globals nor transport or budget behavior is changed.
    """
    # Select from the untouched original bytes with the original implementation.
    selected = selector.selected_ranges(task, raw, parent)
    role_signature(task, raw)
    original_lines = set(raw.decode('utf-8', errors='strict').splitlines())
    normalized = []
    for row in selected:
        need(row['raw'] in original_lines, 'Selected row must retain exact original index text')
        before, token = row['raw'].rsplit(':', 1)
        need(token in TOKENS[task['role']], 'Selected row ensemble role differs from exact parent')
        normalized.append(dict(row, raw=before + ':' + CANONICAL[task['role']]))
    validated = worker.validate_ranges(_SelectedRanges(task, raw, parent, normalized), task, raw, parent)
    need(validated == normalized, 'Frozen range validator changed the selected scientific result')
    return selected
