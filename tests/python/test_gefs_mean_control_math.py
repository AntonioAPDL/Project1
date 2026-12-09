"""Pure mathematical/refusal tests and bounded retained-GRIB integration tests."""
import csv
from datetime import datetime, timedelta
from fractions import Fraction
import importlib.util
import json
import math
from pathlib import Path
import unittest

ENTRY = Path(__file__).resolve().parents[2]/'scripts/gefs_mean_control_math.py'
SPEC = importlib.util.spec_from_file_location('mean_control_math_tests', ENTRY)
m = importlib.util.module_from_spec(SPEC); SPEC.loader.exec_module(m)


def metadata(variable='SOILW', role='provider_perturbed_mean', member=None, lead=54):
    valid = datetime(2021, 1, 22)+timedelta(hours=lead)
    out = {**m.GEOMETRY, 'edition': 2, 'centre': 'kwbc', 'subCentre': 2,
        'generatingProcessIdentifier': 107, 'typeOfGeneratingProcess': 4,
        'productionStatusOfProcessedData': 0, 'numberOfForecastsInEnsemble': 30,
        'numberOfPoints': 720*361, 'gridType': 'regular_ll', 'stepUnits': 1,
        'dataDate': 20210122, 'dataTime': 0, 'validityDate': int(valid.strftime('%Y%m%d')),
        'validityTime': int(valid.strftime('%H%M')), 'bitmapPresent': 0,
        'typeOfProcessedData': 'cf' if role == 'control' else 'pf',
        'shortName': 'soilw' if variable == 'SOILW' else 'tp', 'endStep': lead,
        'startStep': lead if variable == 'SOILW' else lead-6,
        'stepType': 'instant' if variable == 'SOILW' else 'accum',
        'units': 'Proportion' if variable == 'SOILW' else 'kg m**-2',
        'typeOfLevel': 'depthBelowLandLayer' if variable == 'SOILW' else 'surface',
        'typeOfFirstFixedSurface': 106 if variable == 'SOILW' else 1,
        'typeOfSecondFixedSurface': 106 if variable == 'SOILW' else 255,
        'md5Section3': '00000000000000000000000000000000',
        'packingType': 'grid_complex_spatial_differencing', 'dataRepresentationTemplateNumber': 3,
        'binaryScaleFactor': 0, 'decimalScaleFactor': 3, 'bitsPerValue': 11,
        'referenceValue': 0., 'referenceValueError': 0., 'packingError': None,
        'unitsOfFirstFixedSurface': 'm', 'unitsOfSecondFixedSurface': 'm',
        'scaleFactorOfFirstFixedSurface': 0, 'scaledValueOfFirstFixedSurface': 0,
        'scaleFactorOfSecondFixedSurface': 1, 'scaledValueOfSecondFixedSurface': 1,
        'numberOfTimeRange': 1, 'numberOfMissingInStatisticalProcess': 0,
        'typeOfStatisticalProcessing': 1, 'indicatorOfUnitForTimeRange': 1, 'lengthOfTimeRange': 6}
    if role == 'provider_perturbed_mean':
        out.update(productDefinitionTemplateNumber=2 if variable == 'SOILW' else 12, derivedForecast=0)
    else:
        out.update(productDefinitionTemplateNumber=1 if variable == 'SOILW' else 11,
                   perturbationNumber=0 if role == 'control' else member,
                   typeOfEnsembleForecast=1 if role == 'control' else 2)
    return out


def record(role='provider_perturbed_mean', variable='SOILW', value=.2, member=None, lead=54, changes=None):
    data = metadata(variable, role, member, lead); data.update(changes or {})
    out = m.validate_native_metadata(data, role=role, variable=variable, issue_date='2021-01-22',
        lead_hours=lead, value=value, point_present=True, member=member)
    out['message_sha256'] = str(member) if member is not None else role
    return out


def comparison(mean_value=1., member_value=1., control_value=1., lead=54):
    mean = record(variable='APCP', value=mean_value, lead=lead)
    control = record(role='control', variable='APCP', value=control_value, lead=lead)
    members = [record(role='perturbed_member', variable='APCP', value=member_value, member=i, lead=lead)
               for i in range(1, 31)]
    return m.compare_native_mean(mean, control, members, producer_precision='float32')


class MeanControlMathTests(unittest.TestCase):
    def test_full_quantization_bin_and_scaled_reference_error_are_exact(self):
        data = metadata(); data.update(binaryScaleFactor=-2, decimalScaleFactor=2,
            referenceValueError=.125, referenceValue=2.)
        out = m.encoding_bound(data)
        self.assertEqual(Fraction(out['quantization_step_exact']), Fraction(1, 400))
        self.assertEqual(Fraction(out['absolute_bound_exact']), Fraction(3, 800))
        self.assertGreaterEqual(Fraction(out['absolute_bound']), Fraction(out['absolute_bound_exact']))

    def test_reported_packing_error_cannot_reduce_analytic_bound(self):
        data = metadata(); data['packingError'] = .01
        self.assertGreaterEqual(m.encoding_bound(data)['absolute_bound'], .01)
        data['packingError'] = .00001
        self.assertGreaterEqual(m.encoding_bound(data)['absolute_bound'], .001)

    def test_unsupported_or_invalid_packing_refused(self):
        for change in ({'packingType': 'grid_ieee'}, {'dataRepresentationTemplateNumber': 0},
                       {'binaryScaleFactor': True}, {'bitsPerValue': 65},
                       {'referenceValueError': -1}, {'packingError': float('nan')}):
            with self.assertRaises(ValueError):
                m.encoding_bound({**metadata(), **change})

    def test_constant_field_is_not_given_an_unjustified_zero_or_half_bin(self):
        data = metadata(); data['bitsPerValue'] = 0
        self.assertEqual(Fraction(m.encoding_bound(data)['absolute_bound_exact']), Fraction(1, 1000))

    def test_prespecified_alpha_and_zero_mean(self):
        u = Fraction(1, 2**24); g = 29*u/(1-29*u)
        alpha = max((1+u)**3*(1+g)/(1-g)-1, 1-(1-u)**3*(1-g)/(1+g))
        self.assertEqual(m.float32_alpha(), alpha)
        self.assertAlmostEqual(float(alpha), 3.635895911501456e-6, places=17)
        self.assertEqual(m.float32_mean_error([0]*30), 0)
        self.assertEqual(m.float32_mean_error([2]*30), 2*alpha)

    def test_subnormal_and_overflow_scenarios_refused(self):
        for values in ([2.**-140]*30, [2.**-126]+[1.]*29, [1e38]*30, [-1.]*30):
            with self.assertRaises(ValueError):
                m.float32_mean_error(values)

    def test_provider_mean_and_control_have_distinct_templates_and_roles(self):
        for variable, mean_pdt, control_pdt in [('SOILW', 2, 1), ('APCP', 12, 11)]:
            mean = record(variable=variable); control = record(role='control', variable=variable)
            self.assertNotIn('member', mean); self.assertEqual(control['member'], 0)
            self.assertEqual(mean['metadata']['productDefinitionTemplateNumber'], mean_pdt)
            self.assertEqual(control['metadata']['productDefinitionTemplateNumber'], control_pdt)
            self.assertFalse(mean['actual_all30_participation_proven'])

    def test_parameter_template_count_and_derived_type_mismatches_refused(self):
        for changes in ({'shortName': 't'}, {'productDefinitionTemplateNumber': 1},
                        {'numberOfForecastsInEnsemble': 31}, {'derivedForecast': 1}):
            with self.assertRaises(ValueError):
                record(changes=changes)
        with self.assertRaisesRegex(ValueError, 'Control request'):
            record(role='control', member=15)

    def test_geometry_source_initialization_valid_time_and_layer_mismatches_refused(self):
        for changes in ({'Ni': 721}, {'iScansNegatively': 1}, {'centre': 'ecmf'}, {'subCentre': 0},
                        {'dataTime': 1200}, {'validityTime': 0}, {'scaledValueOfSecondFixedSurface': 4},
                        {'units': 'kg m**-2'}, {'startStep': 48}):
            with self.assertRaises(ValueError):
                record(changes=changes)

    def test_missing_point_and_ambiguous_precipitation_interval_refused(self):
        with self.assertRaisesRegex(ValueError, 'point missing'):
            m.validate_native_metadata(metadata(), role='provider_perturbed_mean', variable='SOILW',
                issue_date='2021-01-22', lead_hours=54, value=.2, point_present=False)
        for changes in ({'numberOfTimeRange': 2}, {'numberOfMissingInStatisticalProcess': 1},
                        {'lengthOfTimeRange': 12}, {'typeOfStatisticalProcessing': 0}):
            with self.assertRaises(ValueError):
                record(variable='APCP', changes=changes)

    def test_weighted31_combination_and_same_control_cancellation(self):
        mean = record(variable='APCP', value=2.)
        control = record(role='control', variable='APCP', value=33.)
        combined = m.combine_mean_control(mean, control)
        self.assertEqual(combined['value'], 3.)
        self.assertNotIn('member', combined)
        result = comparison(mean_value=1.001, control_value=1e6)
        exact30 = Fraction(result['signed_difference30_exact'])
        self.assertEqual(result['absolute_difference31'], float(abs(Fraction(30, 31)*exact30)))
        self.assertTrue(result['shared_control_encoding_cancels'])

    def test_strict_failure_is_not_upgraded_by_broader_latent_pass(self):
        out = comparison(mean_value=1.0015)
        self.assertFalse(out['strict_pass']); self.assertTrue(out['common_latent_pass'])
        self.assertEqual(out['status'], 'strict_fail_common_latent_pass')
        self.assertFalse(out['actual_provider_algorithm_proven'])

    def test_missing_duplicate_members_and_different_grid_refused(self):
        mean = record(); control = record(role='control')
        members = [record(role='perturbed_member', member=i) for i in range(1, 31)]
        for bad in (members[:-1], [members[0]]*30):
            with self.assertRaisesRegex(ValueError, 'all30 distinct'):
                m.compare_native_mean(mean, control, bad, producer_precision='float32')
        control['grid_section_md5'] = 'different'
        with self.assertRaisesRegex(ValueError, 'identities differ'):
            m.compare_native_mean(mean, control, members, producer_precision='float32')

    def test_daily_physical_sum_and_endpoint_mean_and_bound_propagation(self):
        for variable, expected in [('SOILW', .35), ('APCP', 1.4)]:
            rows = [record(variable=variable, value=value, lead=lead)
                    for lead, value in zip([54, 60, 66, 72], [.2, .3, .4, .5])]
            result = m.aggregate_daily(rows, variable=variable, start_lead=48)
            self.assertAlmostEqual(result['value'], expected)
            self.assertEqual(Fraction(result['encoding_absolute_bound_exact']),
                             Fraction(1, 1000) if variable == 'SOILW' else Fraction(1, 250))
        with self.assertRaisesRegex(ValueError, 'endpoints'):
            m.aggregate_daily(rows[:-1], variable='APCP', start_lead=48)

    def test_daily_aggregate_pass_cannot_hide_an_endpoint_strict_failure(self):
        rows = [comparison(mean_value=value, lead=lead) for value, lead in
                zip([1.0015, .9985, 1., 1.], [54, 60, 66, 72])]
        result = m.aggregate_comparisons(rows, variable='APCP', start_lead=48)
        self.assertTrue(result['daily_strict_pass'])
        self.assertFalse(result['all_endpoints_strict_pass'])
        self.assertFalse(result['strict_qualified_conditionally'])
        with self.assertRaisesRegex(ValueError, 'Daily endpoints'):
            m.aggregate_comparisons([rows[0]]*4, variable='APCP', start_lead=48)

    def test_exact_reconstructed_endpoints_commute_with_daily_operator(self):
        for variable, weight in [('SOILW', Fraction(1, 4)), ('APCP', Fraction(1))]:
            combined, expected = [], Fraction()
            for lead in (54, 60, 66, 72):
                mean = record(variable=variable, value=.1, lead=lead)
                control = record(role='control', variable=variable, value=.2, lead=lead)
                combined.append(m.combine_mean_control(mean, control))
                expected += weight*(30*Fraction(.1)+Fraction(.2))/31
            result = m.aggregate_daily(combined, variable=variable, start_lead=48)
            self.assertEqual(Fraction(result['value_exact']), expected)
            rounded_endpoints = weight*sum((Fraction(x['value']) for x in combined), Fraction())
            self.assertNotEqual(expected, rounded_endpoints)
            changed = [{**x} for x in combined]; changed[0]['value_exact'] = '1/2'
            with self.assertRaisesRegex(ValueError, 'Exact and exported'):
                m.aggregate_daily(changed, variable=variable, start_lead=48)

    def test_nonlinear_transform_does_not_commute_and_is_not_used(self):
        mean = record(variable='APCP', value=2.)
        control = record(role='control', variable='APCP', value=33.)
        physical = m.combine_mean_control(mean, control)['value']
        self.assertNotAlmostEqual(math.log1p(physical), (30*math.log1p(2)+math.log1p(33))/31)


class RetainedNativeIntegrationTests(unittest.TestCase):
    def retained(self, variable):
        path = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gefs_prior_cycle_preparation_20261207_r01/pilot/native_points.csv')
        if not path.exists():
            self.skipTest('Optional original runtime bytes unavailable; pure fixtures remain portable')
        try:
            import eccodes
        except ImportError:
            self.skipTest('Optional ecCodes decoder unavailable')
        with path.open() as f:
            row = next(x for x in csv.DictReader(f) if x['short_name'] == variable and x['member'] == '0' and x['lead_hours'] == '54')
        return Path(row['retained_message_path']).read_bytes(), row

    def test_retained_control_values_and_packing_metadata(self):
        for variable in ('SOILW', 'APCP'):
            raw, old = self.retained(variable)
            record = m.decode_grib_field(raw, role='control', variable=variable, issue_date='2021-01-22', lead_hours=54)
            self.assertEqual(record['value'], float(old['value']))
            self.assertEqual(record['message_sha256'], old['message_sha256'])
            self.assertEqual(record['encoding_bound']['method'], 'full_integer_quantization_bin_plus_scaled_reference_error')

    def test_synthetic_derived_template_clones_are_typed_without_member_labels(self):
        self.retained('SOILW')
        from eccodes import codes_get_message, codes_new_from_message, codes_release, codes_set
        for variable in ('SOILW', 'APCP'):
            raw, _ = self.retained(variable); handle = codes_new_from_message(raw)
            try:
                codes_set(handle, 'productDefinitionTemplateNumber', 2 if variable == 'SOILW' else 12)
                codes_set(handle, 'derivedForecast', 0); codes_set(handle, 'numberOfForecastsInEnsemble', 30)
                synthetic = codes_get_message(handle)
            finally:
                codes_release(handle)
            record = m.decode_grib_field(synthetic, role='provider_perturbed_mean', variable=variable,
                issue_date='2021-01-22', lead_hours=54)
            self.assertNotIn('member', record)
            self.assertFalse(record['actual_all30_participation_proven'])


if __name__ == '__main__':
    unittest.main()
