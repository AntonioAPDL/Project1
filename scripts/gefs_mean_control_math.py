#!/usr/bin/env python3
"""Typed GEFS mean/control decoding and conditional numerical comparisons.

No network, fitting, source adoption or collector dispatch. A provider mean is
never labelled as an ordinary ensemble member. Native count30 is not proof of
actual participation by every member at every point.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from fractions import Fraction
import hashlib
import math

CELL = {'lat': 37.0, 'lon': 238.0, 'index': 106*720+476}
GEOMETRY = {'Ni': 720, 'Nj': 361, 'latitudeOfFirstGridPointInDegrees': 90,
    'longitudeOfFirstGridPointInDegrees': 0, 'iDirectionIncrementInDegrees': .5,
    'jDirectionIncrementInDegrees': .5, 'iScansNegatively': 0, 'jScansPositively': 0,
    'jPointsAreConsecutive': 0, 'alternativeRowScanning': 0}
ROLES = ('provider_perturbed_mean', 'control', 'perturbed_member')
INTEGER_PACKING = {'grid_simple': 0, 'grid_complex': 2, 'grid_complex_spatial_differencing': 3}
PROVENANCE = {
    'templates': 'https://codes.ecmwf.int/grib/format/grib2/templates/4/',
    'derived_mean': 'https://codes.ecmwf.int/grib/format/grib2/ctables/4/7/',
    'packing': 'https://confluence.ecmwf.int/spaces/UDOC/pages/208501579/Why+are+there+sometimes+small+negative+precipitation+accumulations+-+ecCodes+GRIB+FAQ',
    'current_epdf_scenario_not_historical_proof': 'https://www.nco.ncep.noaa.gov/pmb/codes/nwprod/gefs.v12.3.24/sorc/gefs_ensstat.fd/EPDF.f'}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def rational(value):
    require(not isinstance(value, bool), 'Boolean is not a numerical forecast')
    if isinstance(value, Fraction):
        return value
    require(isinstance(value, (int, float)) and math.isfinite(value), 'Finite numerical value required')
    return Fraction(value)


def upper_float(value):
    value = rational(value); result = float(value)
    require(math.isfinite(result), 'Finite representable numerical bound required')
    return math.nextafter(result, math.inf) if Fraction(result) < value else result


def integer(value, name):
    require(type(value) is int, 'Integer metadata required: '+name)
    return value


def encoding_bound(metadata):
    """Conservative full quantization bin plus physical reference-value error.

    For supported lossless integer representations, reconstructed integers share
    the quantum 2**E * 10**(-D). One full bin avoids assuming nearest rounding.
    This is conditional on producer quantization being within one bin; it does
    not bound prior processing, membership or unknown lossy compression.
    """
    packing = metadata['packingType']; template = integer(metadata['dataRepresentationTemplateNumber'], 'packing template')
    require(INTEGER_PACKING.get(packing) == template, 'Unsupported or inconsistent integer packing')
    e = integer(metadata['binaryScaleFactor'], 'binaryScaleFactor')
    d = integer(metadata['decimalScaleFactor'], 'decimalScaleFactor')
    bits = integer(metadata['bitsPerValue'], 'bitsPerValue')
    require(abs(e) <= 1024 and abs(d) <= 1024 and 0 <= bits <= 64, 'Unsupported packing scale or precision')
    reference = rational(metadata['referenceValue']); reference_error = rational(metadata['referenceValueError'])
    require(reference_error >= 0, 'Negative reference-value error')
    quantum = Fraction(2)**e * Fraction(10)**(-d)
    reference_physical = reference_error*Fraction(10)**(-d)
    bound = quantum+reference_physical
    reported = metadata.get('packingError')
    if reported is not None:
        reported = rational(reported); require(reported >= 0, 'Negative ecCodes packingError')
        bound = max(bound, reported)
    return {'absolute_bound': upper_float(bound), 'absolute_bound_exact': str(bound),
        'quantization_step': upper_float(quantum), 'quantization_step_exact': str(quantum),
        'reference_error_physical': upper_float(reference_physical),
        'reference_value_physical': float(reference*Fraction(10)**(-d)),
        'eccodes_packing_error': None if reported is None else float(reported),
        'method': 'full_integer_quantization_bin_plus_scaled_reference_error',
        'producer_quantization_assumption': 'at_most_one_bin; no_unbounded_preprocessing',
        'constant_field_half_bin_assumed': False}


def float32_alpha():
    """Prespecified two-path normal-range float32 relative discrepancy bound."""
    u = Fraction(1, 2**24); gamma = 29*u/(1-29*u)
    return max((1+u)**3*(1+gamma)/(1-gamma)-1,
               1-(1-u)**3*(1-gamma)/(1+gamma))


def float32_mean_error(values):
    """Conditional prespecified alpha*A30; no subnormal/overflow extension."""
    require(len(values) == 30, 'Exactly30 values required for the float32 scenario')
    values = [rational(v) for v in values]
    require(all(v >= 0 for v in values), 'Nonnegative physical values required for the alpha scenario')
    minimum_normal = Fraction(1, 2**126)
    require(all(v == 0 or v >= minimum_normal for v in values), 'Nonzero subnormal input outside the alpha scenario')
    u = Fraction(1, 2**24); gamma = 29*u/(1-29*u)
    require(all(v == 0 or v*(1-u)**3/(30*(1+gamma)) >= minimum_normal for v in values),
            'Possibly subnormal weighted contribution outside the alpha scenario')
    magnitude = sum(values, Fraction()); average = magnitude/30
    require(average == 0 or average >= minimum_normal, 'Subnormal average outside the alpha scenario')
    max_float32 = (2-Fraction(1, 2**23))*Fraction(2)**127
    require(magnitude*(1+float32_alpha()) < max_float32, 'Possible float32 intermediate overflow')
    return float32_alpha()*average


def _single_message(raw):
    require(isinstance(raw, bytes) and len(raw) >= 20 and raw[:4] == b'GRIB' and raw[7] == 2,
            'One literal GRIB2 message required')
    require(int.from_bytes(raw[8:16], 'big') == len(raw) and raw[-4:] == b'7777', 'Literal GRIB2 length/terminator differs')
    sections, offset = [], 16
    while offset < len(raw)-4:
        require(len(raw)-4-offset >= 5, 'Incomplete GRIB2 section header')
        size = int.from_bytes(raw[offset:offset+4], 'big')
        require(size >= 5 and offset+size <= len(raw)-4, 'Invalid GRIB2 section boundary')
        sections.append(raw[offset+4]); offset += size
    require(offset == len(raw)-4 and sections in ([1, 3, 4, 5, 6, 7], [1, 2, 3, 4, 5, 6, 7]),
            'Single-field GRIB2 section sequence required')


def validate_native_metadata(metadata, *, role, variable, issue_date, lead_hours, value,
                             point_present, member=None):
    require(role in ROLES and variable in ('SOILW', 'APCP'), 'Explicit supported native role and variable required')
    require(metadata['shortName'] == ('soilw' if variable == 'SOILW' else 'tp'), 'Native physical parameter differs')
    require(type(lead_hours) is int and lead_hours > 0 and lead_hours % 6 == 0, 'Positive six-hour endpoint required')
    stamp = datetime.fromisoformat(issue_date).replace(tzinfo=timezone.utc)
    require(stamp.hour == stamp.minute == stamp.second == 0 and len(issue_date) == 10, '00UTC issue date required')
    valid = stamp+timedelta(hours=lead_hours)
    checks = {'edition': 2, 'centre': 'kwbc', 'subCentre': 2, 'generatingProcessIdentifier': 107,
        'typeOfGeneratingProcess': 4, 'productionStatusOfProcessedData': 0,
        'numberOfForecastsInEnsemble': 30, 'numberOfPoints': 720*361, 'gridType': 'regular_ll',
        'stepUnits': 1, 'dataDate': int(stamp.strftime('%Y%m%d')), 'dataTime': 0,
        'validityDate': int(valid.strftime('%Y%m%d')), 'validityTime': int(valid.strftime('%H%M')),
        **GEOMETRY}
    for key, expected in checks.items():
        require(metadata[key] == expected, 'Native source/geometry/time mismatch: '+key)
    require(metadata['bitmapPresent'] in (0, 1) and point_present is True, 'Fixed native point missing in bitmap')
    mean = role == 'provider_perturbed_mean'
    expected_pdt = (2 if variable == 'SOILW' else 12) if mean else (1 if variable == 'SOILW' else 11)
    require(metadata['productDefinitionTemplateNumber'] == expected_pdt, 'Role-specific product template mismatch')
    if mean:
        require(member is None and metadata['derivedForecast'] == 0, 'Unweighted derived mean without a member label required')
    else:
        if role == 'control':
            require(member is None or (type(member) is int and member == 0), 'Control request cannot carry a perturbed member')
        wanted = 0 if role == 'control' else member
        require(type(wanted) is int and (wanted == 0 if role == 'control' else 1 <= wanted <= 30), 'Invalid explicit member')
        require(metadata['perturbationNumber'] == wanted, 'Native member number differs')
        require(metadata['typeOfEnsembleForecast'] in ({1} if wanted == 0 else {2, 3}), 'Native ensemble type differs')
        require(metadata['typeOfProcessedData'] == ('cf' if wanted == 0 else 'pf'), 'Individual forecast production type differs')
    require(metadata['endStep'] == lead_hours, 'Native lead endpoint differs')
    if variable == 'APCP':
        require(metadata['startStep'] == lead_hours-6 and metadata['stepType'] == 'accum'
            and metadata['units'] in ('kg m**-2', 'kg m-2', 'mm'), 'Six-hour physical precipitation accumulation required')
        require(metadata['typeOfLevel'] == 'surface' and metadata['typeOfFirstFixedSurface'] == 1
            and metadata['typeOfSecondFixedSurface'] == 255, 'Surface precipitation required')
        require(metadata['numberOfTimeRange'] == 1 and metadata['numberOfMissingInStatisticalProcess'] == 0
            and metadata['typeOfStatisticalProcessing'] == 1 and metadata['indicatorOfUnitForTimeRange'] == 1
            and metadata['lengthOfTimeRange'] == 6, 'Unambiguous complete six-hour accumulation metadata required')
        surface = {'type': 'surface'}; units = 'mm'
    else:
        require(metadata['startStep'] == lead_hours and metadata['stepType'] == 'instant'
            and metadata['units'] in ('Proportion', 'm**3 m**-3', 'm3/m3'), 'Instantaneous volumetric soil water required')
        require(metadata['typeOfLevel'] == 'depthBelowLandLayer'
            and metadata['typeOfFirstFixedSurface'] == metadata['typeOfSecondFixedSurface'] == 106,
            'Native land-depth soil layer required')
        depths = []
        for position in ('First', 'Second'):
            require(metadata['unitsOf'+position+'FixedSurface'] == 'm', 'Soil depths must be metres')
            scale = integer(metadata['scaleFactorOf'+position+'FixedSurface'], 'soil depth scale')
            require(abs(scale) <= 10, 'Invalid soil depth scale')
            depths.append(rational(metadata['scaledValueOf'+position+'FixedSurface'])*Fraction(10)**(-scale))
        require(depths == [0, Fraction(1, 10)], 'Native soil layer must be exactly0–0.1m')
        surface = {'type': 'depth_layer', 'top_m': 0., 'bottom_m': .1}; units = 'm3/m3'
    value = rational(value)
    require(value >= 0 and (variable != 'SOILW' or value <= 1), 'Invalid physical native point value')
    result = {'role': role, 'variable': variable, 'issue_date': issue_date, 'lead_hours': lead_hours,
        'start_step_hours': metadata['startStep'], 'end_step_hours': metadata['endStep'],
        'value': float(value), 'physical_units': units, 'surface': surface,
        'cell': dict(CELL), 'grid_identity': {key: metadata[key] for key in GEOMETRY},
        'grid_section_md5': metadata['md5Section3'], 'nominal_perturbed_count': 30,
        'metadata': dict(metadata), 'encoding_bound': encoding_bound(metadata),
        'actual_all30_participation_proven': False, 'source_recipe_adopted': False}
    if not mean:
        result['member'] = 0 if role == 'control' else member
    return result


def decode_grib_field(raw, *, role, variable, issue_date, lead_hours, member=None, surface_decoder=None):
    _single_message(raw)
    from eccodes import codes_get, codes_get_long, codes_get_double_element, codes_new_from_message, codes_release
    handle = codes_new_from_message(raw)
    try:
        keys = set(GEOMETRY) | {'edition', 'centre', 'subCentre', 'generatingProcessIdentifier',
            'typeOfGeneratingProcess', 'productionStatusOfProcessedData', 'numberOfForecastsInEnsemble',
            'numberOfPoints', 'gridType', 'stepUnits', 'dataDate', 'dataTime', 'validityDate', 'validityTime',
            'bitmapPresent', 'productDefinitionTemplateNumber', 'typeOfProcessedData', 'shortName',
            'startStep', 'endStep', 'stepType', 'units', 'typeOfLevel', 'typeOfFirstFixedSurface',
            'typeOfSecondFixedSurface', 'md5Section3', 'packingType', 'dataRepresentationTemplateNumber',
            'binaryScaleFactor', 'decimalScaleFactor', 'bitsPerValue', 'referenceValue', 'referenceValueError'}
        keys |= {'derivedForecast'} if role == 'provider_perturbed_mean' else {'perturbationNumber', 'typeOfEnsembleForecast'}
        if variable == 'APCP':
            keys |= {'numberOfTimeRange', 'numberOfMissingInStatisticalProcess', 'typeOfStatisticalProcessing',
                     'indicatorOfUnitForTimeRange', 'lengthOfTimeRange'}
        else:
            keys |= {prefix+position+'FixedSurface' for prefix in ('unitsOf', 'scaleFactorOf', 'scaledValueOf')
                     for position in ('First', 'Second')}
        metadata = {key: codes_get(handle, key) for key in sorted(keys)}
        # ecCodes may expose the first-surface alias as 'sfc' even for code106.
        # The unchanged historical surface helper likewise asks for numeric codes.
        for key in ('typeOfFirstFixedSurface', 'typeOfSecondFixedSurface'):
            metadata[key] = int(codes_get_long(handle, key))
        try:
            metadata['packingError'] = codes_get(handle, 'packingError')
        except Exception as error:
            from eccodes import KeyValueNotFoundError
            if not isinstance(error, KeyValueNotFoundError):
                raise
            metadata['packingError'] = None
        require(metadata['shortName'] == ('soilw' if variable == 'SOILW' else 'tp'), 'Native physical parameter differs')
        point_present = metadata['bitmapPresent'] == 0 or (
            metadata['bitmapPresent'] == 1 and codes_get_double_element(handle, 'bitmap', CELL['index']) == 1)
        value = codes_get_double_element(handle, 'values', CELL['index'])
        result = validate_native_metadata(metadata, role=role, variable=variable, issue_date=issue_date,
            lead_hours=lead_hours, member=member, value=value, point_present=bool(point_present))
    finally:
        codes_release(handle)
    if surface_decoder is not None:
        result['original_surface_evidence'] = surface_decoder(raw, variable)
    result.update(message_sha256=hashlib.sha256(raw).hexdigest(), message_bytes=len(raw))
    return result


def identity(record, *, include_lead=True):
    keys = ['variable', 'issue_date', 'physical_units', 'surface', 'cell', 'grid_identity', 'grid_section_md5']
    if include_lead:
        keys += ['lead_hours', 'start_step_hours', 'end_step_hours']
    return {key: record[key] for key in keys}


def combine_mean_control(mean, control):
    require(mean['role'] == 'provider_perturbed_mean' and 'member' not in mean, 'Typed provider mean required')
    require(control['role'] == 'control' and control['member'] == 0, 'Explicit corresponding control required')
    require(identity(mean) == identity(control), 'Mean and control native identities differ')
    value = (30*rational(mean['value'])+rational(control['value']))/31
    bound = (30*Fraction(mean['encoding_bound']['absolute_bound_exact'])
             +Fraction(control['encoding_bound']['absolute_bound_exact']))/31
    return {**identity(mean), 'role': 'reconstructed_all31_physical_mean',
        'value': float(value), 'value_exact': str(value), 'encoding_absolute_bound': upper_float(bound),
        'encoding_absolute_bound_exact': str(bound), 'nominal_ensemble_count': 31,
        'formula': '(30*provider_perturbed_mean+control)/31',
        'source_message_sha256': {'provider_mean': mean.get('message_sha256'), 'control': control.get('message_sha256')},
        'actual_all30_participation_proven': False, 'member_level_paths_reconstructed': False,
        'source_recipe_adopted': False}


def aggregate_daily(records, *, variable, start_lead):
    require(variable in ('SOILW', 'APCP') and type(start_lead) is int and start_lead >= 0,
            'Explicit variable and day-start lead required')
    require(len(records) == 4, 'Exactly four native endpoints required')
    records = sorted(records, key=lambda x: x['lead_hours'])
    expected = [start_lead+6*i for i in range(1, 5)]
    require([x['lead_hours'] for x in records] == expected, 'Daily endpoints missing, duplicated or shifted')
    common = identity(records[0], include_lead=False)
    for record, lead in zip(records, expected):
        require(identity(record, include_lead=False) == common and record['variable'] == variable
            and record['role'] == records[0]['role'] and record.get('member') == records[0].get('member')
            and record['start_step_hours'] == (lead-6 if variable == 'APCP' else lead)
            and record['end_step_hours'] == lead, 'Daily physical identity, role or interval differs')
    weight = Fraction(1, 4) if variable == 'SOILW' else Fraction(1)
    def exact_value(x):
        if 'value_exact' in x:
            exact = Fraction(x['value_exact'])
            require(float(exact) == x['value'], 'Exact and exported physical values differ')
            return exact
        return rational(x['value'])
    value = weight*sum((exact_value(x) for x in records), Fraction())
    def bound(x):
        return Fraction(x['encoding_absolute_bound_exact'] if 'encoding_absolute_bound_exact' in x
                        else x['encoding_bound']['absolute_bound_exact'])
    error = weight*sum((bound(x) for x in records), Fraction())
    return {'kind': 'gefs_daily_physical_summary', **common, 'role': records[0]['role'],
        'day_start_lead': start_lead, 'native_endpoints': expected, 'value': float(value),
        'value_exact': str(value), 'encoding_absolute_bound': upper_float(error),
        'encoding_absolute_bound_exact': str(error),
        'operator': 'sum_four_disjoint_6h_accumulations' if variable == 'APCP' else 'mean_four_6h_right_endpoints',
        'source_recipe_adopted': False}


def compare_native_mean(mean, control, members, *, producer_precision):
    require(mean['role'] == 'provider_perturbed_mean' and 'member' not in mean, 'Typed provider mean required')
    require(control['role'] == 'control' and control['member'] == 0, 'Explicit common control required')
    require(len(members) == 30 and sorted(x.get('member') for x in members) == list(range(1, 31))
        and all(x['role'] == 'perturbed_member' for x in members), 'Exactly all30 distinct perturbed records required')
    require(all(identity(x) == identity(mean) for x in [control, *members]), 'Native comparison identities differ')
    require(producer_precision in ('float32', 'exact'), 'Explicit declared producer arithmetic scenario required')
    values = [rational(x['value']) for x in members]
    bound_members = [Fraction(x['encoding_bound']['absolute_bound_exact']) for x in members]
    encoded_mean = rational(mean['value']); direct30 = sum(values, Fraction())/30
    control_value = rational(control['value'])
    signed = encoded_mean-direct30
    bmean = Fraction(mean['encoding_bound']['absolute_bound_exact'])
    strict_arithmetic = float32_mean_error(values) if producer_precision == 'float32' else Fraction()
    latent_arithmetic = float32_mean_error([abs(x)+b for x, b in zip(values, bound_members)]) if producer_precision == 'float32' else Fraction()
    strict = bmean+strict_arithmetic
    broad = bmean+sum(bound_members, Fraction())/30+latent_arithmetic
    direct31 = (sum(values, Fraction())+control_value)/31
    reconstructed31 = (30*encoded_mean+control_value)/31
    require(reconstructed31-direct31 == Fraction(30, 31)*signed, 'Shared-control cancellation identity failed')
    strict_pass, broad_pass = abs(signed) <= strict, abs(signed) <= broad
    return {'kind': 'gefs_provider_mean_conditional_comparison', 'identity': identity(mean),
        'provider_mean30': float(encoded_mean), 'decoded_member_mean30': float(direct30),
        'reconstructed_mean31': float(reconstructed31), 'decoded_member_mean31': float(direct31),
        'signed_difference30': float(signed), 'signed_difference30_exact': str(signed),
        'absolute_difference31': float(abs(reconstructed31-direct31)),
        'strict_absolute_bound': upper_float(strict), 'strict_bound_exact': str(strict),
        'common_latent_absolute_bound': upper_float(broad), 'common_latent_bound_exact': str(broad),
        'strict_absolute_bound31': upper_float(Fraction(30, 31)*strict),
        'common_latent_absolute_bound31': upper_float(Fraction(30, 31)*broad),
        'strict_pass': strict_pass, 'common_latent_pass': broad_pass,
        'status': 'strict_conditional_pass' if strict_pass else ('strict_fail_common_latent_pass' if broad_pass else 'both_bounds_fail'),
        'producer_arithmetic_scenario': producer_precision,
        'float32_scenario_operations': 'cast;equal_weight_normalization;multiply;nonnegative_accumulation',
        'float32_alpha': float(float32_alpha()) if producer_precision == 'float32' else None,
        'float32_alpha_exact': str(float32_alpha()) if producer_precision == 'float32' else None,
        'strict_assumption': 'provider_averages_decoded_member_values_then_quantizes',
        'common_latent_assumption': 'same_underlying_physical_member_fields_before_independent_quantization',
        'shared_control_encoding_cancels': True, 'actual_provider_algorithm_proven': False,
        'actual_all30_participation_proven': False, 'source_recipe_adopted': False}


def aggregate_comparisons(rows, *, variable, start_lead):
    require(variable in ('APCP', 'SOILW') and type(start_lead) is int and start_lead >= 0,
            'Explicit variable and day-start lead required')
    require(len(rows) == 4, 'Exactly four six-hour endpoints required')
    rows = sorted(rows, key=lambda x: x['identity']['lead_hours'])
    expected = [start_lead+6*i for i in range(1, 5)]
    require([x['identity']['lead_hours'] for x in rows] == expected, 'Daily endpoints missing, duplicated or shifted')
    base = {k: v for k, v in rows[0]['identity'].items() if k not in ('lead_hours', 'start_step_hours', 'end_step_hours')}
    for row, lead in zip(rows, expected):
        cell = row['identity']
        require({k: v for k, v in cell.items() if k not in ('lead_hours', 'start_step_hours', 'end_step_hours')} == base
            and cell['variable'] == variable and cell['start_step_hours'] == (lead-6 if variable == 'APCP' else lead)
            and cell['end_step_hours'] == lead, 'Daily identities or native intervals differ')
    weight = Fraction(1, 4) if variable == 'SOILW' else Fraction(1)
    signed = weight*sum((Fraction(x['signed_difference30_exact']) for x in rows), Fraction())
    strict = weight*sum((Fraction(x['strict_bound_exact']) for x in rows), Fraction())
    broad = weight*sum((Fraction(x['common_latent_bound_exact']) for x in rows), Fraction())
    strict_pass = abs(signed) <= strict
    endpoints_pass = all(x['strict_pass'] for x in rows)
    return {'kind': 'gefs_daily_provider_mean_conditional_comparison', 'variable': variable,
        'day_start_lead': start_lead, 'native_endpoints': expected,
        'operator': 'sum_four_disjoint_6h_accumulations' if variable == 'APCP' else 'mean_four_6h_right_endpoints',
        'signed_difference30': float(signed), 'strict_absolute_bound': upper_float(strict),
        'common_latent_absolute_bound': upper_float(broad), 'daily_strict_pass': strict_pass,
        'all_endpoints_strict_pass': endpoints_pass, 'common_latent_pass': abs(signed) <= broad,
        'strict_qualified_conditionally': strict_pass and endpoints_pass,
        'absolute_difference31': float(abs(Fraction(30, 31)*signed)),
        'strict_absolute_bound31': upper_float(Fraction(30, 31)*strict),
        'member_level_paths_reconstructed': False, 'source_recipe_adopted': False}
