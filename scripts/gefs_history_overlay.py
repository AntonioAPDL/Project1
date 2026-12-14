#!/usr/bin/env python3
"""Read-only preview of a held historical-weather overlay; never adopts inputs."""
from datetime import date,timedelta
import shared_gefs_weather as shared


def prepare_preview(path):
    evidence=shared.Evidence();overlay,ref=evidence.document(path)
    shared.need(overlay['kind']=='held_shared_gefs_history_overlay_v1'
        and overlay['changed_history_targets']==['2021-02-06']
        and overlay['source_field_count']==35184
        and overlay['scientific_source_decision_required'] is True,
        'Only the reviewed one-day held overlay can be previewed')
    for key in ('accepted_for_model_inputs','source_adopted','input_release_promoted','historical_publication_proven','fitting_authorized','article_changed'):
        shared.need(overlay[key] is False,'Preview cannot promote a scientific source')
    shared.need(overlay['model_fits_started']==0,'Preview cannot contain model fits')
    readback=evidence.checked(overlay['independent_readback'])
    shared.need(readback['status']=='PASS_INDEPENDENT_RECOVERY_AND_NATIVE_PILOT'
        and readback['native_candidate_fields_redecoded']==32
        and readback['recovered_original_message_hashes']==16,
        'Independent native and mirror verification required')
    base=evidence.checked(overlay['base_catalog']);idx=overlay['replacement_record_index']
    shared.need(type(idx) is int and 0<=idx<len(base['records']),'Invalid replacement row')
    old=base['records'][idx];new=overlay['replacement_record']
    shared.need(old['core']['target_date']==new['core']['target_date']=='2021-02-06'
        and len(new['lineage'])==1 and all(x['role']=='history' for x in old['lineage']+new['lineage']),
        'Overlay cannot replace a forecast row or another historical day')
    lineage=new['lineage'][0];daily=evidence.checked(lineage['asset'])
    shared.need(len(daily)==1 and lineage['row']==0,'Exact one-day native candidate required')
    d=daily[0];target=date.fromisoformat(d['target_date'])
    shared.need(d['target_date']=='2021-02-06' and d['weather_issue_date']==(target-timedelta(days=3)).isoformat()
        and d['native_endpoints_hours']==[78,84,90,96] and d['native_field_count']==16
        and d['source_adopted'] is False and d['input_release_promoted'] is False,
        'Candidate issue, support or adoption status differs')
    expected=shared.row(d['weather_issue_date'],d['target_date'],d['ppt_mm'],d['soil_m3_m3'],
        d['encoding_absolute_bounds']['APCP'],d['encoding_absolute_bounds']['SOILW'],d['source_fields'])
    expected['lineage']=new['lineage'];shared.need(new==expected,'Replacement differs from independently qualified native day')
    records=list(base['records']);records[idx]=new
    catalog=dict(base,records=records,technical_preview_only=True,held_overlay_reference=ref)
    return catalog,dict(base_catalog=overlay['base_catalog'],overlay=ref,technical_preview_only=True,
        source_adopted=False,input_release_promoted=False,model_fits_started=0)


def preview_origin(catalog,origin):
    shared.need(catalog.get('technical_preview_only') is True,'Explicit held preview required')
    return dict(shared.origin_view(catalog,origin),technical_preview_only=True)
