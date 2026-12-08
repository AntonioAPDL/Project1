"""Independent Gaussian-grid geometry fixture; no recovered CFS data are used."""
import importlib.util
import math
from pathlib import Path

import pytest

codes = pytest.importorskip('eccodes')
numpy = pytest.importorskip('numpy')
SCRIPT = Path(__file__).resolve().parents[2] / 'scripts/cfs_native_weather.py'
SPEC = importlib.util.spec_from_file_location('cfs_native_weather_gaussian_fixture', SCRIPT)
cfs = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(cfs)


def test_native_regular_gaussian_grid_selects_known_santa_cruz_cell_and_value():
    """N32 has 64 Legendre latitudes and 128 evenly spaced longitudes."""
    site = (37.0443931, -122.072464)
    ni, nj = 128, 64
    # This oracle uses the mathematical Gaussian nodes and unit-sphere chord
    # distance over the entire grid, independently of ecCodes nearest candidates
    # and the production decoder's haversine calculation.
    nodes, _ = numpy.polynomial.legendre.leggauss(nj)
    latitudes = [math.degrees(math.asin(float(x))) for x in nodes[::-1]]

    def unit_vector(latitude, longitude):
        phi, lam = math.radians(latitude), math.radians(longitude)
        return (math.cos(phi) * math.cos(lam), math.cos(phi) * math.sin(lam), math.sin(phi))

    site_vector = unit_vector(*site)
    candidates = []
    for row, latitude in enumerate(latitudes):
        for column in range(ni):
            longitude = column * 360 / ni
            xyz = unit_vector(latitude, longitude)
            chord_squared = sum((a - b)**2 for a, b in zip(xyz, site_vector))
            candidates.append((chord_squared, row * ni + column, latitude, longitude))
    _, expected_index, expected_latitude, expected_longitude = min(candidates)
    assert expected_index == 18 * 128 + 85 == 2389
    assert expected_latitude == pytest.approx(37.6730896290453, abs=1e-11)
    assert expected_longitude == 239.0625

    handle = codes.codes_grib_new_from_samples('regular_gg_sfc_grib2')
    try:
        assert codes.codes_get(handle, 'N') == 32
        assert codes.codes_get(handle, 'Ni') == ni
        assert codes.codes_get(handle, 'Nj') == nj
        assert codes.codes_get(handle, 'jScansPositively') == 0
        assert codes.codes_get(handle, 'iScansNegatively') == 0
        assert codes.codes_get(handle, 'jPointsAreConsecutive') == 0
        for key, value in {'centre': 7, 'dataDate': 19930101, 'dataTime': 0,
                'typeOfGeneratingProcess': 2, 'forecastTime': 6,
                'discipline': 2, 'parameterCategory': 0, 'parameterNumber': 192,
                'typeOfFirstFixedSurface': 106, 'scaleFactorOfFirstFixedSurface': 0,
                'scaledValueOfFirstFixedSurface': 0, 'typeOfSecondFixedSurface': 106,
                'scaleFactorOfSecondFixedSurface': 1, 'scaledValueOfSecondFixedSurface': 1,
                'bitsPerValue': 24}.items():
            codes.codes_set(handle, key, value)
        # Each cell carries its own index as an exact binary fraction in [0,1].
        codes.codes_set_values(handle, [index / 16384 for index in range(ni * nj)])
        raw = codes.codes_get_message(handle)
    finally:
        codes.codes_release(handle)

    observed = cfs.observe_message(raw)
    assert observed['headers']['gridType'] == 'regular_gg'
    assert observed['headers']['numberOfPoints'] == ni * nj
    assert observed['point']['index'] == expected_index
    assert observed['point']['latitude'] == pytest.approx(expected_latitude, abs=1e-11)
    assert observed['point']['longitude'] == expected_longitude
    assert observed['point']['normalized_longitude'] == -120.9375
    assert observed['point']['value'] == expected_index / 16384
    assert observed['point']['masked'] is False
    assert observed['reference_point'] == list(site)
    assert observed['mapping_status'] == 'unreviewed'
    assert observed['historical_edition_identity_proven'] is False
    assert observed['source_recipe_adopted'] is False
