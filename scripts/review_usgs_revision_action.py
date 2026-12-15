#!/usr/bin/env python3
"""Interpret an explicit provider revision note, separately from public release."""
from datetime import date, datetime, timedelta
import json
from pathlib import Path
import re

import prepare_input_acceptance as inputs
import close_completed_source_decisions as close


def explicit_dates(note):
    normalized=' '.join(note.split())
    match=re.fullmatch(r'Revisions: Discharge on ([A-Za-z]+\.? \d{1,2}, \d{4}) was revised on ([A-Za-z]+\.? \d{1,2}, \d{4}), based on changes to the stage-discharge rating\.', normalized)
    if not match:return None
    def parse(text):
        for pattern in ('%b. %d, %Y','%b %d, %Y','%B %d, %Y'):
            try:return datetime.strptime(text,pattern).date().isoformat()
            except ValueError:pass
        return None
    affected,action=map(parse,match.groups())
    if affected is None or action is None or action<affected:return None
    return dict(affected_date=affected,documented_revision_action_date=action,
        action_time_zone_specified=False,exact_revision_publication_time_established=False)


def build():
    root=close.ROOT;revision=inputs.c.read(root/'usgs.revision_review.json')
    need=close.need
    need(revision['status']=='PUBLIC_REVISION_EXPLANATIONS_RETRIEVED' and
        revision['site_records']==3 and revision['matching_series_records']==1,'Reviewed station-specific API scope required')
    row=next(r for r in revision['rows'] if r['matches_consumed_series'])
    facts=explicit_dates(row['revision_note'])
    need(facts is not None and facts['affected_date']=='2021-12-13' and
        facts['documented_revision_action_date']=='2022-07-07','Exact newly observed provider note required')
    analysis=inputs.c.read(inputs.ROOT/'acceptance.analysis.json')
    archives=analysis['quality_exclusions']['native_archives']
    archive=next(ref for ref in archives if '/verification_r01/202112/' in ref['path'])
    raw=inputs.observation.audit.unpack(archive,16*1024**2)
    marked=[]
    for f in json.loads(raw)['features']:
        p=f['properties']
        if p['time'].startswith('2021-12-13') and p.get('qualifier')==['REVISED']:
            need(p['time_series_id']==row['time_series_id'] and p['monitoring_location_id']=='USGS-11160500' and
                p['approval_status']=='Approved','Native revision target differs')
            marked.append(p['time'])
    stamps=sorted(datetime.fromisoformat(t.replace('Z','+00:00')) for t in marked)
    need(len(stamps)==38 and stamps[0]==datetime.fromisoformat(row['begin']) and
        stamps[-1]==datetime.fromisoformat(row['end']), 'Provider interval does not match all38 native revision samples')
    bundle=inputs.c.read(inputs.ROOT/'release.json');gauge=inputs.rows(bundle['gauge'])
    observed=next(r for r in gauge if r['date']=='2021-12-13')
    need(observed['gauge_observed']=='FALSE' and observed['unavailable_reason']=='APPROVAL_OR_QUALIFIER',
        'Previously frozen observation policy unexpectedly uses this day')
    action=date.fromisoformat(facts['documented_revision_action_date']);affected=facts['affected_date']
    relevant=[]
    for origin in bundle['origins']:
        if origin<=affected:continue
        t=date.fromisoformat(origin)
        disposition='REVISED_EDITION_NOT_YET_CREATED' if t<action-timedelta(days=1) else \
            'REVISION_ACTION_PRECEDES_ORIGIN_PUBLICATION_STILL_UNKNOWN' if t>action+timedelta(days=1) else \
            'ACTION_DATE_TIMEZONE_AND_PUBLICATION_UNRESOLVED'
        relevant.append(dict(origin=origin,revision_action_disposition=disposition,
            used_by_current_training_mask=False))
    result=dict(kind='usgs_explicit_revision_action_review_v1',reviewed_utc=inputs.c.now(),
        raw_metadata_probe=inputs.ref(root/'probe.closeout.json'),revision_review=inputs.ref(root/'usgs.revision_review.json'),
        native_archive=archive,matching_time_series_id=row['time_series_id'],facts=facts,
        revised_native_samples=38,first_marked_sample=stamps[0].isoformat(),last_marked_sample=stamps[-1].isoformat(),
        source_note_interval_matches_native_quality_span=True,
        original_values_recovered=False,all_other_dates_certified_unchanged=False,
        source_note_text=row['revision_note'],origin_context=relevant,
        early_training_origins_with_known_later_revision=sum(r['revision_action_disposition']=='REVISED_EDITION_NOT_YET_CREATED' for r in relevant),
        numerical_release=inputs.ref(inputs.ROOT/'release.json'),observation_mask_changed=False,
        existing_verification_denominators_changed=False,producer=inputs.ref(Path(__file__).resolve()),**inputs.FLAGS)
    return inputs.c.save(root/'usgs.revision_action_review.json',result)


if __name__=='__main__':print(json.dumps(build(),sort_keys=True))
