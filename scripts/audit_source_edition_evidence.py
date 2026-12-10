#!/usr/bin/env python3
"""Offline, scope-preserving edition/publication ledger; never adopts data."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

RUNTIME = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
STAGE = RUNTIME/'common_input_release_20261209_r01/source_correspondence_20261209_r01'
HYDRO = dict(path=str(RUNTIME/'common_input_release_20261209_r01/independent_input_20261209_r01/hydrological_sources.r04/audit.json'), bytes=859926,
    sha256='8ecb97d5e1592f25965ebf41bc4e38fd877da8bda2a8ef3687c2701fd9460bc8')
CFS = dict(path=str(RUNTIME/'common_input_release_20261209_r01/qualification_implementation_r01/cfs_finite_closing.r01/finite_closing_packet.r01.json'), bytes=60450,
    sha256='19dd6319d309886a8b9f3b30047aca5137f3b0389dbeb208bb1eab803081ac50')
MAXIMUM_OUTPUT_BYTES = 384*1024

# Human-checked bibliographic observations, not preserved HTTP response bodies.
# Only the seven study release dates are transcribed; no later release is inferred.
SOURCES = {
    'nwm20': dict(title='NWS Service Change Notice 19-42',
        url='https://www.weather.gov/media/notification/pdf2/scn19-42natl_water_model.pdf',
        source_date='2019-05-17', quote='Effective on or about June 19, 2019',
        observation='Notice specifies the 12 UTC run and operational NWM v2.0. It is an implementation notice, not a certificate for retained scalar archive values.'),
    'nwm21': dict(title='NWS Service Change Notice 20-119 Updated',
        url='https://www.weather.gov/media/notification/pdf2/scn20-119nwm_v2.1_aad.pdf',
        source_date='2021-03-19', quote='Updated to reflect the new implementation date of April 20, 2021.',
        observation='Amended notice specifies the 12 UTC run and NWM v2.1. Use this amended date in preference to older provisional January dates.'),
    'glofas_versions': dict(title='ECMWF/CEMS GloFAS versioning system',
        url='https://confluence.ecmwf.int/spaces/CEMS/pages/265028624/GloFAS%2Bversioning%2Bsystem',
        source_date=None, quote='This minor upgrade to v2.2 does not include any modelling changes',
        observation='Table gives production releases 2.2:2020-12-09 12UTC;3.1:2021-05-26;3.2:2021-10-27;3.3:2022-10-19;3.4:2022-12-14. Internal MARS number 003 applies to v2.1/v2.2;004 applies to all study v3 releases. Neither that number nor process 101 uniquely identifies the minor release.'),
    'glofas31': dict(title='ECMWF/CEMS GloFAS v3.1',
        url='https://confluence.ecmwf.int/spaces/CEMS/pages/265028625/GloFAS%2Bv3.1',
        source_date=None, quote='New modelling system based on the full configuration of the LISFLOOD model.',
        observation='Full LISFLOOD replaces coupled HTESSEL/simplified LISFLOOD. Pre-release v3.1 forecasts also exist retrospectively from January 2020; a forecast valid date alone cannot distinguish an operational issue from these later-created data.'),
    'glofas32': dict(title='ECMWF/CEMS GloFAS v3.2',
        url='https://confluence.ecmwf.int/spaces/CEMS/pages/293723918/GloFAS%2Bv3.2',
        source_date=None, quote='implemented as a minor change to provide access to the Global Flood Monitoring (GFM) beta version',
        observation='The documented change concerns the web service. A system-release label should not automatically be described as a new hydrological numerical model.'),
    'glofas_labels': dict(title='GloFAS team: 2021-06-30 Mislabelling of Glofas versions',
        url='https://forum.ecmwf.int/t/2021-06-30-mislabelling-of-glofas-versions/1665',
        source_date='2021-06-30', quote='Between 26th of May 2021 and 29th of June 2021',
        observation='During that access-label incident version_2_1 pointed to operational data and version_3_1 to pre-release data. From June30 operational, legacy version_2_1 and pre-release version_3_1 are distinguished. Evaluate request selector and actual acquisition date separately from forecast issue date.'),
    'cfs_early': dict(title='NCAR GDEX d093001 selected-hourly CFSR',
        url='https://gdex.ucar.edu/datasets/d093001/', source_date=None,
        quote='NCEP Climate Forecast System Reanalysis (CFSR) Selected Hourly Time-Series Products, January 1979 to December 2010',
        observation='Current catalogue coverage corroborates the early collection; it does not bind current files to their historical numerical editions.'),
    'cfs_modern': dict(title='NCAR GDEX d094001 selected-hourly CFSv2',
        url='https://gdex.ucar.edu/datasets/d094001/', source_date=None,
        quote='data for a particular month are not available until a few days into the subsequent month.',
        observation='Catalogue describes extension from January2011 and March30 operational upgrade. Monthly publication cadence is not a guaranteed upper delay for each consumed numerical cohort.'),
}
for _source in SOURCES.values():
    _source.update(checked_date_utc='2026-12-10', inspection_method='primary_document_browsing',
        raw_response_retained=False, candidate_bound_numerical_certificate=False)


def require(condition, message):
    if not condition:
        raise ValueError(message)


class ReleaseCycleUnknown(ValueError):
    """A date-only release notice cannot establish the release-day UTC cycle."""


def identity(path):
    path = Path(path).resolve()
    h = hashlib.sha256()
    with path.open('rb') as handle:
        for block in iter(lambda: handle.read(1024*1024), b''):
            h.update(block)
    return dict(path=str(path), bytes=path.stat().st_size, sha256=h.hexdigest())


def checked(ref):
    got = identity(ref['path'])
    require(got['sha256'] == ref['sha256'], 'Evidence SHA-256 changed: '+got['path'])
    if 'bytes' in ref:
        require(got['bytes'] == ref['bytes'], 'Evidence size changed: '+got['path'])
    return got


def document(ref):
    checked(ref)
    return json.loads(Path(ref['path']).read_text())


def utc(value):
    value = value.replace('Z', '+00:00')
    stamp = datetime.fromisoformat(value)
    require(stamp.tzinfo is not None, 'Timezone is required')
    return stamp.astimezone(timezone.utc)


def documentary_version(source, issue):
    stamp = utc(issue)
    if source == 'nwm_discharge':
        require(utc('2021-01-23T00:00:00Z') <= stamp <= utc('2022-12-25T23:59:00Z'),
            'NWM chronology outside finite study scope')
        return '2.0' if stamp < utc('2021-04-20T12:00:00Z') else '2.1'
    require(source == 'glofas_discharge', 'Unknown hydrological source')
    require(utc('2021-01-23T00:00:00Z') <= stamp <= utc('2022-12-25T23:59:00Z'),
        'GloFAS chronology outside finite study scope')
    # Date-only ECMWF release notices leave a boundary-day cycle uncertain.
    for boundary in ('2021-05-26', '2021-10-27', '2022-10-19', '2022-12-14'):
        if stamp.date().isoformat() == boundary:
            raise ReleaseCycleUnknown('GloFAS release-day cycle requires explicit cycle evidence')
    for start, version in reversed([('2020-12-09T12:00:00Z', '2.2'),
        ('2021-05-26T00:00:00Z', '3.1'), ('2021-10-27T00:00:00Z', '3.2'),
        ('2022-10-19T00:00:00Z', '3.3'), ('2022-12-14T00:00:00Z', '3.4')]):
        if stamp >= utc(start):
            return version
    raise ValueError('No corroborated version')


def chronology(row):
    native = row['native_support']
    source = row['source_id']
    issue = native.get('actual_issue_utc') or native['UTC_sample_support']['actual_issue_utc']
    version = native['version']
    try:
        expected = documentary_version(source, issue)
    except ReleaseCycleUnknown:
        adjacent = {'2021-05-26': ('2.2', '3.1'), '2021-10-27': ('3.1', '3.2'),
            '2022-10-19': ('3.2', '3.3'), '2022-12-14': ('3.3', '3.4')}
        require(version['declared'] in adjacent[utc(issue).date().isoformat()],
            'Declared release-day version is not an adjacent release')
        expected = version['declared']
    require(expected == version['declared'] == version['expected_from_registered_chronology'],
        'Declared version disagrees with official implementation chronology')
    require(version['exact_native_numerical_edition_certified'] is False and
        version['historical_publication_certified'] is False,
        'This evidence-only ledger cannot inherit an unsupported numerical/publication promotion')
    return expected


def chronology_status(row):
    native = row['native_support']
    issue = native.get('actual_issue_utc') or native['UTC_sample_support']['actual_issue_utc']
    try:
        documentary_version(row['source_id'], issue)
    except ReleaseCycleUnknown:
        return 'DATE_ALIGNED_RELEASE_CYCLE_UNKNOWN'
    return 'DOCUMENTARILY_CORROBORATED'


def label_incident(origin, request, downloads):
    require(request['system_version'] == 'operational', 'Unexpected GloFAS system selector')
    require(downloads, 'Missing actual download records')
    stamps = []
    for item in downloads:
        require(item['issue_date'] == origin and item['status'] == 'downloaded',
            'Download record origin/status does not match')
        # The retained manifest explicitly names this field timestamp_utc.
        stamp = item['timestamp_utc']
        stamps.append(utc(stamp if stamp.endswith('Z') or '+' in stamp[10:] else stamp+'Z'))
    issue_overlap = '2021-05-26' <= origin <= '2021-06-29'
    exposure = any(utc('2021-05-26T00:00:00Z') <= d < utc('2021-06-30T00:00:00Z') for d in stamps)
    return dict(issue_date_within_incident_calendar=issue_overlap,
        actual_acquisition_utc=sorted({d.isoformat() for d in stamps}),
        actual_acquisition_within_incident_calendar=exposure,
        exposure_status='REQUIRES_REQUEST_MAPPING' if exposure else 'OUTSIDE_DOCUMENTED_ACCESS_INCIDENT',
        incident_alone_proves_current_data_wrong=False)


def validate_hydro(data):
    require(data['kind'] == 'retained_hydrological_51_origin_criterion_audit_v1', 'Wrong hydrological evidence kind')
    require(data['origins'] == 51 and data['source_origin_rows'] == 102 and len(data['rows']) == 102,
        'Hydrological evidence must cover exactly 51 origins and 102 source-origin rows')
    require(data['network_requests'] == data['model_fits_started'] == 0 and
        not any(data[k] for k in ('source_adopted', 'article_changed', 'accepted_common_input_release',
            'input_release_promoted', 'controller_mutated', 'reference_results_modified')),
        'Unexpected scope or prior promotion')
    keys = {(r['origin'], r['source_id']) for r in data['rows']}
    origins = {r['origin'] for r in data['rows']}
    require(len(keys) == 102 and len(origins) == 51 and keys ==
        {(o, s) for o in origins for s in ('nwm_discharge', 'glofas_discharge')},
        'Duplicate or missing source-origin row')
    roles = {}
    for row in data['rows']:
        require(row['role'] in ('assessment', 'calibration', 'illustration', 'separation'), 'Unknown origin role')
        require(row['origin'] not in roles or roles[row['origin']] == row['role'], 'Role mismatch across sources')
        roles[row['origin']] = row['role']
        require(row['information_cutoff_utc'] == row['origin']+'T23:59:00Z', 'Cutoff differs from agreed deadline')
        require(not row['availability_by_cutoff_established'], 'Publication inferred from numerical support')
        native = row['native_support']
        require(native['forecast_publication_status'] == native['historical_publication_status'] == 'UNKNOWN',
            'Unexpected unsupported publication status')
        require(native['history']['exact_numerical_edition_certified'] is False and
            native['history']['asof_publication_qualified'] is False, 'Historical edition promoted')
        chronology(row)
    return roles


def validate_cfs(data):
    require(data['kind'] == 'cfs_finite_closing_evidence_packet_v1' and data['network_requests'] == 0,
        'Unexpected CFS packet')
    require(data['six_cell_edition_and_publication_status'] == 'UNKNOWN_IN_ALL_SIX_CELLS' and
        len(data['inherited_six_cells']) == 6, 'Six-cell evidence changed')
    keys = {(r['cohort_id'], r['variable']) for r in data['inherited_six_cells']}
    require(keys == {(c, v) for c in ('C1', 'C2', 'C3') for v in ('prate', 'soilm1')},
        'CFS cells duplicated or missing')
    for row in data['inherited_six_cells']:
        require(row['numerical_edition'] == row['release_bound'] == 'UNKNOWN',
            'Structural samples cannot certify numerical edition/publication')
    require(data['carry_in_extension']['days'] == 28 and data['carry_in_extension']['variable'] == 'PRATE_ONLY' and
        data['carry_in_extension']['numerical_edition'] == data['carry_in_extension']['publication'] == 'UNKNOWN',
        'Carry-in silently omitted or promoted')
    return keys


def plan():
    return dict(kind='source_edition_evidence_plan_v1', schema_version=1,
        phases=['Verify immutable retained proofs and 51 origin roles',
            'Corroborate only implementation chronology from current primary documentation',
            'Compare actual GloFAS request selectors and acquisition dates against the access-label incident',
            'Preserve numerical edition/publication gates by candidate and CFS cohort',
            'Write exclusive compact criterion ledger; no adoption, fitting or provider contact'],
        hydrological_report=HYDRO, cfs_packet=CFS, output_limit_bytes=MAXIMUM_OUTPUT_BYTES,
        sources=SOURCES, provider_requests_repeated=False)


def audit(hydro_ref=HYDRO, cfs_ref=CFS):
    hydro, cfs = document(hydro_ref), document(cfs_ref)
    roles = validate_hydro(hydro)
    validate_cfs(cfs)
    # Stream-hash existing evidence, including native source files; no decoding,
    # unpickling, reparsing, network requests or duplicate native retention.
    binding_list = hydro['evidence_bindings']
    require(len({r['path'] for r in binding_list}) == len(binding_list), 'Duplicate bound evidence path')
    for ref in binding_list:
        checked(ref)
    cfs_refs = list(cfs['inputs'].values()) + cfs['native_exports']
    for ref in cfs_refs:
        checked(ref)
    proofs, rows, incident_origins, process_ids, selectors = {}, [], [], set(), set()
    for row in hydro['rows']:
        native, source = row['native_support'], row['source_id']
        proof_ref = native['independent_native_proof']
        key = proof_ref['path']
        if key not in proofs:
            proofs[key] = document(proof_ref)
        proof = proofs[key]
        require(proof['passed'] is True and proof['network_access_used'] is False and
            proof['model_fitting_executed'] is False, 'Native proof not qualified')
        matches = [r for r in proof['origins'] if r['origin'] == row['origin']]
        require(len(matches) == 1, 'Native proof has missing/duplicate origin')
        record = dict(origin=row['origin'], role=row['role'], source=source,
            information_cutoff_utc=row['information_cutoff_utc'], declared_version=chronology(row),
            implementation_chronology=chronology_status(row),
            forecast_numerical_edition='UNKNOWN', historical_numerical_edition='UNKNOWN',
            forecast_original_publication_by_cutoff='UNKNOWN', historical_original_publication_by_cutoff='UNKNOWN',
            historical_component=native['history']['component_id'],
            independent_native_proof=proof_ref, source_eligible=False,
            required_evidence='Candidate-bound edition/processing and revision correspondence plus release upper bound covering consumed files; original cutoff publication must not be inferred from issue/valid time.')
        if source == 'glofas_discharge':
            request = document(native['actual_request'])
            require(request['hydrological_model'] == native['requested_hydrological_model'], 'Hydrological selector mismatch')
            record['label_incident'] = label_incident(row['origin'], request, matches[0]['download_manifest_rows'])
            record['request_system_version'] = request['system_version']
            record['requested_hydrological_model'] = request['hydrological_model']
            record['request_identity'] = native['actual_request']
            require(matches[0]['generating_process_identifiers'] == native['generating_process_identifiers'],
                'Native process metadata mismatch')
            process_ids.update(native['generating_process_identifiers'])
            selectors.add(request['system_version'])
            if record['label_incident']['issue_date_within_incident_calendar']:
                incident_origins.append(row['origin'])
        rows.append(record)
    require(len(proofs) == 4, 'Expected two disjoint native proof cohorts per source')
    cells = []
    for row in cfs['inherited_six_cells']:
        cells.append({k: row[k] for k in ('cohort_id', 'variable', 'collection', 'required_period',
            'operational_phase', 'numerical_edition', 'release_bound', 'phase_total_vs_liquid',
            'minimum_closing_evidence')})
    return dict(kind='source_edition_evidence_audit_v1', schema_version=1,
        recorded_at_utc=datetime.now(timezone.utc).isoformat(),
        producer=identity(__file__), hydrological_report=hydro_ref, cfs_packet=cfs_ref,
        evidence_validation=dict(hydrological_bindings_stream_hashed=len(binding_list),
            cfs_input_and_native_identities_checked=len(cfs_refs), native_proofs=len(proofs),
            source_origin_rows=len(rows), origins=len(roles)),
        criterion_counts=dict(implementation_chronology_corroborated=sum(r['implementation_chronology'] == 'DOCUMENTARILY_CORROBORATED' for r in rows),
            implementation_release_cycle_unknown=sum(r['implementation_chronology'] == 'DATE_ALIGNED_RELEASE_CYCLE_UNKNOWN' for r in rows),
            forecast_numerical_editions_unknown=102, historical_numerical_editions_unknown=102,
            forecast_original_publication_unknown=102, historical_original_publication_unknown=102,
            CFS_numerical_editions_unknown=6, CFS_release_bounds_unknown=6,
            additional_PRATE_carry_in_edition_and_publication_unknown=True,
            accepted_source_origins=0),
        source_by_origin=rows, origin_roles=roles, documentary_sources=SOURCES,
        glofas_access_incident=dict(issue_overlap_origins=sorted(incident_origins),
            actual_acquisitions_within_incident=sum(r.get('label_incident', {}).get('actual_acquisition_within_incident_calendar', False) for r in rows),
            verified_request_selectors=sorted(selectors), generating_process_identifiers=sorted(process_ids),
            incident_alone_establishes_error=False),
        CFS=dict(cells=cells, carry_in=cfs['carry_in_extension'],
            native_exports_already_observed=len(cfs['native_exports']),
            initialization_boundary='2011-03-30T12:00:00Z', universal_valid_time_boundary=False,
            original_monthly_parent_membership='UNKNOWN',
            total_vs_liquid_export_lineage_early='UNKNOWN', total_vs_liquid_export_lineage_modern='UNKNOWN'),
        next_actions=[
            'Assess any genuinely new provider statement against its named numerical cohort, covered variable/time scope, revisions and release bound; no repeated generic request.',
            'For GloFAS link each actual operational/hydrological-model selector and retained native hash to a provider edition/processing cohort; keep shared process101 and MARS numbers non-identifying.',
            'For NWM recover retained retrieval/version metadata or an authoritative archive-cohort statement for the scalar forecasts and both historical components; match each earlier-issued fill version separately.',
            'For CFS close only covered C1/C2/C3 PRATE/SOILM1 cells, parent/export ancestry and water phase; explicitly include Dec4–31,1992 PRATE if the selected feature needs 28-day carry-in.',
            'Accept information availability only with candidate-bound release evidence no later than each origin23:59UTC; determine the eligible historical endpoint separately from numeric history end.'],
        native_download_requests=0, local_audit_network_requests=0,
        primary_document_inspection_separate=True, provider_messages_sent=0,
        native_values_decoded=False, native_archive_unpickled=False,
        source_adopted=False, model_fits_started=0, article_changed=False,
        reference_results_modified=False, input_release_promoted=False,
        status='HOLD_NUMERICAL_EDITION_AND_ORIGINAL_PUBLICATION')


def write_report(report, output):
    output = Path(output).resolve()
    require(output.parent == STAGE.resolve(), 'Output must be a direct child of the registered runtime stage')
    require(output.name.startswith('edition_') and output.suffix == '.json', 'Unexpected output filename')
    body = (json.dumps(report, indent=2, sort_keys=True)+'\n').encode()
    require(len(body) <= MAXIMUM_OUTPUT_BYTES, 'Compact report exceeded output limit')
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open('xb') as handle:
        handle.write(body)
    return identity(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('plan', 'audit'))
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    if args.action == 'plan':
        print(json.dumps(plan(), indent=2, sort_keys=True))
    else:
        require(args.output is not None, 'Audit needs an exclusive output path')
        print(json.dumps(write_report(audit(), args.output), sort_keys=True))


if __name__ == '__main__':
    main()
