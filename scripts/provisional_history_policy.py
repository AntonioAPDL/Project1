"""Explicit candidate collection permission; no historical-science promotion."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

import nldas_owned_worker as owned

MIB, GIB = 1024**2, 1024**3
FALSE = ('source_adopted','training_use_permitted','fitting_authorized','article_changed')


def need(ok):
    if not ok:
        raise ValueError('PROVISIONAL_HISTORY_PERMISSION_REFUSED')


def read(ref, maximum=4*MIB):
    need(owned.identity(ref['path'], maximum=maximum)==ref)
    raw=Path(ref['path']).read_bytes()
    need(len(raw)==ref['bytes'] and hashlib.sha256(raw).hexdigest()==ref['sha256'])
    return json.loads(raw)


def permit(spec, preparation):
    """Check the explicit owner-authorized scope, leaving source statuses intact."""
    ref=spec['collection_policy']; p=read(ref)
    if p.get('kind') == 'gauge_history_continuation_permission_v1':
        import gauge_continuation_policy
        return gauge_continuation_policy.permit(spec, preparation, p)
    keys={'kind','created_utc','expires_utc','basis','preparation','source_view','candidate_root',
          'control_root','components','maximum_request_slots','maximum_body_reservations',
          'maximum_header_reservations','retained_envelope_bytes','control_cap_bytes',
          'candidate_cap_bytes','collection_only','historical_availability_established',
          'source_adopted','training_use_permitted','fitting_authorized','article_changed','model_fits_started',
          'automatic_retries','automatic_pagination'}
    need(set(p)==keys and p['kind']=='provisional_history_collection_permission_v1')
    need(spec['mode']=='provider' and spec['tls_fixture'] is None and
         p['preparation']==spec['preparation'] and p['source_view']==spec['source_view'])
    need(p['collection_only'] is True and p['historical_availability_established'] is False
         and all(p[k] is False for k in FALSE) and type(p['automatic_retries']) is int
         and p['automatic_retries']==0 and p['automatic_pagination'] is False and
         type(p['model_fits_started']) is int and p['model_fits_started']==0)
    first=datetime.fromisoformat(p['created_utc']); last=datetime.fromisoformat(p['expires_utc'])
    need(first.tzinfo is not None and last.tzinfo is not None and
         first<=datetime.now(timezone.utc)<last and 0<(last-first).total_seconds()<=48*3600)
    need(p['components']==['nldas','gauge'] and spec['component'] in p['components'])
    root=Path(p['candidate_root']); control=Path(p['control_root']); out=Path(spec['artifact_root'])
    need(root.is_absolute() and control.is_absolute() and root.resolve()==root and
         control.resolve()==control and root.parent==control.parent==Path('/home/jaguir26')
         and out.is_relative_to(root) and out!=root and out.parent==root)
    need(p['retained_envelope_bytes']==2*GIB and p['control_cap_bytes']==32*MIB and
         p['candidate_cap_bytes']==2*GIB-32*MIB)
    expected=preparation['nldas']['fresh_reservation_caps']
    nbody=expected.get('body_bytes', expected.get('body_wire_bytes'))
    need(type(nbody) is int)
    need(type(p['maximum_request_slots']) is int and p['maximum_request_slots']==1328 and
         p['maximum_body_reservations']==nbody+preparation['gauge']['prospective_no_retry_body_ceiling'] and
         p['maximum_header_reservations']==expected['header_bytes']+
            preparation['gauge']['prospective_no_retry_header_ceiling'])
    # The basis is a public, versioned account of the owner's actual decision,
    # not a claim that the unknown source cohorts have become qualified.
    need(owned.identity(p['basis']['path'])==p['basis'])
    return p
