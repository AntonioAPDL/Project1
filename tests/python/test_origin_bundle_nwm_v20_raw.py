"""Check native Zarr decoding and physical daily means without network calls."""
import unittest

import numpy as np
from numcodecs import Blosc

from scripts.origin_bundle_nwm_v20_raw import decode_point_chunk, physical_daily_means


class RawMeanTest(unittest.TestCase):
    def test_decode_uses_correct_feature_and_partial_final_time_chunk(self):
        values = np.arange(20, dtype='<i4').reshape(4, 5)
        compressor = Blosc(cname='lz4')
        packed = compressor.encode(values)
        meta = {'chunks': [4, 5], 'dtype': '<i4', 'compressor': compressor.get_config(),
                'order': 'C', 'filters': None, 'zarr_format': 2}
        actual = decode_point_chunk(packed, meta, 2, 3)
        np.testing.assert_array_equal(actual, [2, 7, 12])

    def test_raw_daily_mean_not_mean_on_transformed_scale(self):
        packed = np.array([0] * 12 + [900] * 12, dtype=np.int32)
        daily, native = physical_daily_means(np.arange(24), packed,
            {'scale_factor': 0.01, 'add_offset': 0, 'missing_value': -999900})
        self.assertEqual(daily.iloc[0].streamflow_cms, 4.5)
        self.assertNotAlmostEqual(float(np.expm1(np.log1p(native.streamflow_cms).mean())), 4.5)
        self.assertEqual(daily.iloc[0].native_hours, 24)

    def test_hours_missing_negative_or_partial_day_are_rejected(self):
        attr = {'scale_factor': 0.01, 'missing_value': -999900}
        with self.assertRaisesRegex(ValueError, 'consecutive'):
            physical_daily_means(np.r_[np.arange(23), 24], np.ones(24), attr)
        with self.assertRaisesRegex(ValueError, '24 complete'):
            physical_daily_means(np.arange(23), np.ones(23), attr)
        with self.assertRaisesRegex(ValueError, 'missing native'):
            physical_daily_means(np.arange(24), np.full(24, -999900), attr)
        with self.assertRaisesRegex(ValueError, 'invalid physical'):
            physical_daily_means(np.arange(24), np.full(24, -1), attr)


if __name__ == '__main__':
    unittest.main()
