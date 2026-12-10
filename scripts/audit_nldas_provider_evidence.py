#!/usr/bin/env python3
"""Assess one reviewed provider reply offline; never qualifies or adopts inputs.

The digest binds a human-reviewed transcription, not an automatic email parser.
Only the attachment digest and a short scientific assessment leave private input.
"""
import argparse
from datetime import date, datetime, timezone
import hashlib
import json
from pathlib import Path

REVIEWED_RESPONSE_SHA256 = '212fa25e7d9155a0be3dadd63c74a5104389b8daeb290869cdde427e15296f92'
MAXIMUM_RESPONSE_BYTES = 64 * 1024
MAXIMUM_OUTPUT_BYTES = 16 * 1024
ORIGINAL_EDITION_POLICY = 'require_recovered_original_editions'
REPROCESSING_VALID_DATES = (date(2022, 8, 1), date(2024, 3, 1))
REPROCESSING_RELEASE_DATE = date(2024, 6, 7)
TARGETS = {
    ('NLDAS_FORA0125_H', 'Rainf'): 'total_precipitation',
    ('NLDAS_NOAH0125_H', 'SoilM_0_10cm'): 'total_soil_water_0_10cm',
}
SOURCES = {
    'conversion_and_definitions': {
        'url': 'https://hydro1.gesdisc.eosdis.nasa.gov/data/NLDAS/NLDAS2_README.pdf',
        'sections': ['1.4.2', '3.1.1', '3.2.2', 'Table 8'],
    },
    'reprocessing_notice': {
        'url': 'https://ldas.gsfc.nasa.gov/nldas/news/nldas-2-data-re-processed-2022-08-01-2024-03-01',
    },
    'reprocessing_explanation': {
        'url': 'https://ldas.gsfc.nasa.gov/sites/default/files/ldas/nldas/issues/NLDAS-2_rerun_Aug2022-Mar2024_summary.pdf',
    },
}
for _source in SOURCES.values():
    _source.update(checked_date_utc='2026-12-10',
                   inspection_method='primary_document_browsing', raw_response_retained=False)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def iso_day(value):
    parsed = date.fromisoformat(value)
    require(parsed.isoformat() == value, 'Require canonical YYYY-MM-DD valid dates')
    return parsed


def information_day(value):
    parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
    require(parsed.tzinfo is not None, 'Information cutoff requires a timezone')
    return parsed.astimezone(timezone.utc).date()


def assess_candidate(product, field, valid_start, valid_end, information_cutoff_utc,
                     policy=ORIGINAL_EDITION_POLICY):
    """Separate conversion evidence, known revisions and historical eligibility.

    Valid dates are inclusive. A date-only revision notice conservatively covers
    all of its last calendar day; this is not a claim about the last revised hour.
    The June 7 release time is unspecified: release-day cutoffs stay uncertain.
    """
    require(policy == ORIGINAL_EDITION_POLICY, 'Owner original-edition policy cannot be changed here')
    require((product, field) in TARGETS, 'Outside the two reviewed hourly product/field pairs')
    start, end = iso_day(valid_start), iso_day(valid_end)
    require(start <= end, 'Reversed valid-date interval')
    cutoff = information_day(information_cutoff_utc)
    require(end <= cutoff, 'Historical candidate extends beyond its information cutoff')
    overlap = start <= REPROCESSING_VALID_DATES[1] and REPROCESSING_VALID_DATES[0] <= end
    if not overlap:
        revision = 'OUTSIDE_THIS_DOCUMENTED_RERUN_NOT_PROOF_OF_NO_OTHER_REVISIONS'
    elif cutoff < REPROCESSING_RELEASE_DATE:
        revision = 'DOCUMENTED_POST_CUTOFF_RERUN_CANNOT_STAND_FOR_ORIGINAL_EDITION'
    elif cutoff == REPROCESSING_RELEASE_DATE:
        revision = 'DOCUMENTED_RERUN_RELEASE_DAY_CYCLE_UNKNOWN'
    else:
        revision = 'DOCUMENTED_RERUN_PRECEDES_CUTOFF_OTHER_ELIGIBILITY_STILL_UNKNOWN'
    return {
        'product': product, 'field': field, 'quantity': TARGETS[(product, field)],
        'valid_start_inclusive': valid_start, 'valid_end_inclusive': valid_end,
        'information_cutoff_utc': information_cutoff_utc,
        'format_conversion': 'DOCUMENTARILY_SUPPORTED_FOR_CORRESPONDING_GRIB_EDITION',
        'original_recovery_at_nasa_current_route': 'PROVIDER_REPORTS_UNAVAILABLE',
        'original_edition_recovered_by_this_packet': False,
        'historical_numerical_edition': 'UNKNOWN',
        'historical_publication_by_cutoff': 'UNKNOWN',
        'known_rerun_date_overlap': overlap,
        'known_rerun_interpretation': revision,
        'policy': policy, 'disposition': 'HOLD_FOR_ORIGINAL_EDITION_REQUIREMENT',
    }


def bind_reviewed_response(path):
    path = Path(path)
    require(path.stat().st_size <= MAXIMUM_RESPONSE_BYTES, 'Provider reply exceeds bounded size')
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    require(digest == REVIEWED_RESPONSE_SHA256,
            'Response differs from the human-reviewed attachment; review a new transcription first')
    # Do not expose the private path, headers, addresses, signature or reply text.
    return {'sha256': digest, 'bytes': len(raw), 'private_response_copied': False,
            'interpretation': 'HUMAN_REVIEWED_TRANSCRIPTION_BOUND_BY_SHA256'}


def audit(provider_response_path):
    return {
        'kind': 'nldas_provider_response_scope_assessment_v1', 'schema_version': 1,
        'private_response_binding': bind_reviewed_response(provider_response_path),
        'provider_claim_scope': 'SCIENCE_VALUES_OF_CONVERSION_FROM_CORRESPONDING_GRIB_FILES',
        'provider_supplied_reprocessing_provenance': False,
        'provider_supplied_original_checksums': False,
        'provider_supplied_historical_release_evidence': False,
        'documented_rerun': {
            'valid_start_inclusive': REPROCESSING_VALID_DATES[0].isoformat(),
            'valid_end_inclusive': REPROCESSING_VALID_DATES[1].isoformat(),
            'end_hour_unspecified': True, 'release_date': REPROCESSING_RELEASE_DATE.isoformat(),
            'release_hour_unspecified': True, 'formats': ['GRIB_002', 'NETCDF_2_0'],
            'all_variables_changed_asserted': False,
        },
        'historical_prefix_candidates': [
            assess_candidate(product, field, '1993-01-01', '2020-09-25', '2021-01-23T23:59:00Z')
            for product, field in TARGETS
        ],
        'primary_document_observations': SOURCES,
        'next_decision': 'OWNER_MAY_RETAIN_ORIGINAL_ONLY_POLICY_OR_EXPLICITLY_CONSIDER_EQUIVALENT_PREFIX',
        'network_requests': 0, 'model_fits_started': 0,
        'source_adopted': False, 'policy_modified': False,
        'controller_mutated': False, 'article_changed': False,
        'reference_results_modified': False,
    }


def write_report(report, output):
    raw = (json.dumps(report, indent=2, sort_keys=True) + '\n').encode()
    require(len(raw) <= MAXIMUM_OUTPUT_BYTES, 'Assessment exceeds output limit')
    # Exclusive creation prevents replacing an earlier scientific decision.
    with Path(output).open('xb') as handle:
        handle.write(raw)
    return len(raw)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--provider-response', required=True, type=Path)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    report = audit(args.provider_response)
    if args.output:
        size = write_report(report, args.output)
        print(json.dumps({'output': str(args.output), 'bytes': size,
                          'source_adopted': False, 'network_requests': 0}))
    else:
        print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
