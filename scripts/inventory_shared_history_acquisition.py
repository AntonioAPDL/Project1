#!/usr/bin/env python3
"""Offline monthly cost/calendar inventory; no acquisition, data fill or fitting."""
import argparse
import calendar
from datetime import date,datetime,timedelta,timezone
import json
from pathlib import Path

import qualified_input_resources as resources

ROOT=resources.ROOT
VIEW=ROOT/'release/source_evidence_view.r01.json'
PREFIX_START=date(1993,1,1)
PREFIX_END=date(2020,9,25)
KI=1024
CHUNK_COLUMNS=['month','target_start','target_end','target_days',
    'rain_first_hour_utc','rain_last_hour_utc','rain_hourly_values',
    'soil_first_hour_utc','soil_last_hour_utc','soil_hourly_values','soil_selected_endpoints']
ORIGIN_COLUMNS=['origin','role','history_start','history_end',
    'forecast_target_start','forecast_target_end','nwm_complete_days','glofas_days']


def require(ok,message):
    if not ok:raise ValueError(message)


def stamp(day,hour):return day.isoformat()+'T%02d:00:00Z'%hour


def monthly_chunk(start,end):
    require(start.day==1 and start<=end and start.year==end.year and start.month==end.month,
        'One month starting on its first target required')
    require(PREFIX_START<=start<=end<=PREFIX_END,'Chunk outside approved prefix scope')
    count=(end-start).days+1;closing=end+timedelta(days=1)
    # Giovanni returns all hourly soil snapshots within its selected range;
    # only06,12,18,next00 contribute to the agreed daily soil statistic.
    return [start.strftime('%Y-%m'),start.isoformat(),end.isoformat(),count,
        stamp(start,1),stamp(closing,0),24*count,
        stamp(start,6),stamp(closing,0),24*count-5,4*count]


def monthly_chunks():
    rows=[];current=PREFIX_START
    while current<=PREFIX_END:
        final=date(current.year,current.month,calendar.monthrange(current.year,current.month)[1])
        end=min(final,PREFIX_END);rows.append(monthly_chunk(current,end))
        current=date(current.year+1,1,1) if current.month==12 else date(current.year,current.month+1,1)
    require(len(rows)==333 and sum(r[3] for r in rows)==10130,'Prefix monthly/day count differs')
    return rows


def bridge_scope(start,end):
    require(start<=end,'Reversed rolling-history scope')
    days=(end-start).days+1
    return dict(target_start=start.isoformat(),target_end=end.isoformat(),day_issue_pairs=days,
        issue_start=(start-timedelta(days=2)).isoformat()+'T00:00:00Z',
        issue_end=(end-timedelta(days=2)).isoformat()+'T00:00:00Z',
        native_valid_endpoints_utc=['dT06','dT12','dT18','d+1T00'],
        lead_hours=[54,60,66,72],mean_control_parents_before_verified_reuse=days*8,
        variable_fields_before_verified_reuse=days*16,
        parents_per_day=8,selected_variable_fields_per_parent=2,
        source_body_cost_bytes=None,source_header_cost_bytes=None,
        complete_native_history_acquired=False)


def build(view_path=VIEW):
    ref=resources.identity(view_path);view=json.loads(Path(view_path).read_bytes())
    require(view['kind']=='scoped_source_evidence_view_v1' and view['diagnostic_only'] is True
        and view['accepted_for_model_inputs'] is False and view['source_adopted'] is False,
        'Actual unadopted source-aware view required')
    p=view['profiles'];r=p['nldas_fora_rainf_prefix'];s=p['nldas_noah_soil0_10_prefix']
    require((r['provider_dataset_id'],r['native_field_id'])==('NLDAS_FORA0125_H.2.0','Rainf')
        and (s['provider_dataset_id'],s['native_field_id'])==('NLDAS_NOAH0125_H.2.0','SoilM_0_10cm'),
        'Exact native NLDAS source IDs required')
    for source in (r,s):
        require(source['scope']['daily_target_start']==PREFIX_START.isoformat()
            and source['scope']['daily_target_end']==PREFIX_END.isoformat()
            and source['scope']['closing_support_end_utc']=='2020-09-26T00:00:00Z'
            and source['scope']['carry_in_before1993_covered'] is False
            and source['accepted_for_model_inputs'] is False,'Prefix/carry-in/source policy changed')
    origin_roles=view['origin_roles'];origins=sorted(date.fromisoformat(d) for d in origin_roles)
    require(len(origins)==51 and origins[0]==date(2021,1,23) and origins[-1]==date(2022,12,25),
        'Exact registered51-origin union required')
    rows=monthly_chunks()
    first=bridge_scope(PREFIX_END+timedelta(days=1),origins[0])
    full=bridge_scope(PREFIX_END+timedelta(days=1),origins[-1])
    require(first['day_issue_pairs']==120 and full['day_issue_pairs']==821,'GEFS historical union differs')
    # Calendar-only overlap is a candidate for reuse, not an accounting credit.
    overlap=sorted(d+timedelta(days=1) for d in origins if PREFIX_END<d+timedelta(days=1)<=origins[-1])
    budget=dict(months=333,authentication_requests=333,scientific_requests=666,total_requests=999,
        authentication_body_bytes_per_month=16*KI,
        precipitation_body_bytes_per_month=64*KI,soil_body_bytes_per_month=64*KI,
        response_header_bytes_per_request=16*KI,
        proposed_response_body_upper_bound_bytes=333*(16+64+64)*KI,
        proposed_response_header_upper_bound_bytes=333*3*16*KI,
        attempts_per_declared_request=1,retries_included=False,authentication_reuse_guaranteed=False,
        pricing_assumption='OnefreshauthenticationplusonecompleteRainfandonecompleteSoilMmonthlyrequest; actualservice/expiry/framing failures stop andremainspent',
        auth_tokens_or_credentials_retained=False,native_retention_cost_bytes=None,
        output_retention_cost_bytes=None,temporary_peak_disk_cost_bytes=None,
        full_history_authorization_granted=False,
        excludes=['GEFSnativehistory','gaugehistory','NWM/GloFASnativequalificationorrecovery',
            'pre1993carry-in','CFSalternative','metadata/provenanceadditionalrequests','retries',
            'serverresubmissions','additionalauthenticationafterafailure','scientificsourceadoption'])
    require(budget['proposed_response_body_upper_bound_bytes']==49102848
        and budget['proposed_response_header_upper_bound_bytes']==16367616,'Proposed month envelope arithmetic differs')
    evidence={}
    for profile in (r,s):
        for item in profile['evidence']:
            require(resources.identity(item['path'])==item,'Referenced NLDAS diagnostic changed')
            evidence[item['sha256']]=item
    return dict(kind='shared_history_acquisition_cost_inventory_v1',schema_version=1,
        recorded_utc=datetime.now(timezone.utc).isoformat(),source=resources.identity(__file__),
        source_evidence_view=ref,diagnostic_only=True,source_adopted=False,
        full_history_acquisition_authorized=False,network_requests=0,model_fits_started=0,
        existing_cohort_register=view['existing_cohort_register'],
        native_sources=[dict(profile_id=r['profile_id'],provider_dataset_id=r['provider_dataset_id'],native_field_id=r['native_field_id']),
            dict(profile_id=s['profile_id'],provider_dataset_id=s['provider_dataset_id'],native_field_id=s['native_field_id'])],
        monthly_chunk_columns=CHUNK_COLUMNS,monthly_chunks=rows,
        prefix_summary=dict(months=333,unique_daily_targets=10130,
            rain_hourly_values=sum(x[6] for x in rows),soil_hourly_profile_values=sum(x[9] for x in rows),
            soil_selected_daily_endpoints=sum(x[10] for x in rows),
            soil_unused_profile_values_are_not_daily_observations=True,
            no_missing_values_filled=True,complete_prefix_prepared=False),
        hourly_operator_contract=dict(rain='Sum24 hourlyamounts perUTCday; kg/m2 equalsmm',
            soil='Selectfourinstantaneousstates06,12,18,next00; convertkg/m2toVWCbydivision100, thenmean',
            adjacent_rain_chunks_do_not_repeat_hourly_endpoints=True,
            next_month_first_midnight_may_close_previous_target=True,
            final_target='2020-09-25',final_support='2020-09-26T00:00:00Z',
            support_is_not_an_additional_target=True),
        carry_in=dict(start='1992-12-04',end='1992-12-31',potential_precipitation_target_days=28,
            covered_by_prefix=False,acquired=False,zero_filling_selected=False,
            status='SEPARATE_QUALIFICATION_OR_DECLARED_PROFILE_INITIALIZATION_REQUIRED',
            scope='ExistingantecedentPPTenvelopeonly; anyadditionalprofilelagneedsitsownsupport',
            source_recipe_for_carry_in=None),
        CFS_alternative=dict(cost_bytes=None,source_recipe_adopted=False,
            all_cohorts_source_qualified=False,unknown_cost_is_not_zero=True),
        shared_store_layout=dict(store_once_per_source_edition_cohort=True,
            physical_daily='physical/<provider_dataset_id>/<native_field_id>/cohort=<accepted_cohort_id>/year=YYYY/month=MM/daily.csv',
            native_evidence='native/<provider_dataset_id>/<native_field_id>/cohort=<accepted_cohort_id>/year=YYYY/month=MM/<immutable_response_hash>',
            origin_views='origins/origin=YYYY-MM-DD/manifest.json',
            required_manifest_refs=['sourceID','fieldID','acceptedcohortdecision','chunkhashes',
                'nativeUTCsupport','quality/missingnessmask','informationcutoff','spatialrule'],
            source_or_cohort_changes_never_overwrite_existing_chunks=True,
            hourly_inputs_not_duplicated_for_all51_origins=True,
            full_model_arrays_or_fits_saved=False),
        origin_scope_columns=ORIGIN_COLUMNS,
        origin_manifest_drafts=[[d.isoformat(),origin_roles[d.isoformat()],'1993-01-01',d.isoformat(),
            (d+timedelta(days=1)).isoformat(),(d+timedelta(days=28)).isoformat(),8,28] for d in origins],
        draft_disposition='SCOPE_ONLY_NO_ACCEPTED_PHYSICAL_SOURCE_MANIFESTS_CREATED',
        mapping_counts=dict(registered_origins=51,model_variants=9,
            one_statistical_input_specification_mappings=459,
            actual_mappings_launched=0,statistical_input_specifications_selected=None,
            source_evidence_profiles_not_a_multiplier_of_model_mapping_count=True,
            model_fits_launched=0),
        rolling_GEFS_first_origin=first,rolling_GEFS_full_union=full,
        potential_recent_history_reuse_from_completed_future_candidates=dict(
            matching_calendar_days=len(overlap),target_dates=[x.isoformat() for x in overlap],
            credits_already_applied=0,
            condition='Verifyexactissue/endpoints/point/quantity/parenthashandnativeevidencebeforeclaimingreuse'),
        nldas_month_cost_proposal=budget,
        shared_diagnostic_evidence=list(evidence.values()),
        release_gate='Actualsourcequalificationandfreshfullhistoryresource/acquisitionauthorityrequiredbeforeanycollectorlaunch')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--view',type=Path,default=VIEW);p.add_argument('--output',type=Path,required=True)
    args=p.parse_args();result=build(args.view)
    resources.save(args.output,result,packet='release')
    print(json.dumps(dict(months=333,origins=51,per_specification_mappings=459,network_requests=0),sort_keys=True))


if __name__=='__main__':main()
