"""Exact gauge successor permission; original evidence and costs stay intact."""
from datetime import datetime, timezone
from pathlib import Path

import provisional_history_policy as base


def residual(schedule, records):
    done = set()
    for item in schedule['items']:
        if item['id'] in records and records[item['id']]['status'] == 'CANDIDATE_BATCH_REPLAYED':
            if item['component'] == 'gauge':
                base.need(not done.intersection(item['selection']))
                done.update(item['selection'])
    return sorted(set(range(335)) - done)


def permit(spec, preparation, p):
    base.need(p['kind'] == 'gauge_history_continuation_permission_v1' and
              spec['mode'] == 'provider' and spec['tls_fixture'] is None and
              spec['component'] == 'gauge' and spec['credential_path'] is None)
    first, last = map(datetime.fromisoformat, (p['created_utc'], p['expires_utc']))
    old = base.read(p['predecessor_permission'])
    report = base.read(p['predecessor_review'])
    schedule = base.read(p['predecessor_schedule'])
    base.need(all(x['status'] == 'PASS' for x in report['batch_results']))
    records = {x['id']: dict(status=x['candidate_status']) for x in report['batch_results']}
    expected = residual(schedule, records)
    base.need(first.tzinfo is not None and last.tzinfo is not None and
              first <= datetime.now(timezone.utc) < last and
              p['expires_utc'] == old['expires_utc'])
    base.need(report['status'] == 'PASS' and report['collection_complete'] is False and
              report['progress']['completed_units'] == {'nldas': 331, 'gauge': 167} and
              len(records) == report['replayed_batches'] == 251)
    base.need(p['selection'] == expected == list(range(167, 335)) and
              len(spec['selection']) == 1 and spec['selection'][0] in expected)
    base.need(p['preparation'] == spec['preparation'] == old['preparation'] and
              p['source_view'] == spec['source_view'] == old['source_view'] and
              p['analysis_context'] == spec['analysis_context'])
    root, old_root = Path(p['candidate_root']), Path(old['candidate_root'])
    out = Path(spec['artifact_root'])
    base.need(root.resolve() == root and root.parent == old_root.parent == Path('/home/jaguir26') and
              out.parent == root and out.name == 'gauge.%04d' % spec['selection'][0])
    base.need(p['maximum_new_attempts'] == 168 and p['combined_attempt_ceiling'] == 1329 and
              p['combined_body_ceiling'] == old['maximum_body_reservations'] + 4 * base.MIB and
              p['combined_header_ceiling'] == old['maximum_header_reservations'] + 16384 and
              type(p['minimum_request_interval_seconds']) is int and 90 <= p['minimum_request_interval_seconds'] <= 3600 and
              p['retained_envelope_bytes'] == old['retained_envelope_bytes'] == 2 * base.GIB and
              p['control_cap_bytes'] == old['control_cap_bytes'] == 32 * base.MIB)
    base.need(p['collection_only'] is True and p['historical_availability_established'] is False and
              all(p[k] is False for k in base.FALSE) and p['model_fits_started'] == 0 and
              p['automatic_retries'] == 0 and p['automatic_pagination'] is False)
    base.need(base.owned.identity(p['basis']['path']) == p['basis'])
    return p
