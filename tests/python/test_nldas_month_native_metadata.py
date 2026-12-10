"""Native identity metadata is read independently of producer summaries."""
from pathlib import Path
import socket
import sys

import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
import audit_nldas_month_native_metadata as m


def native():
    return b'prod_name,NLDAS_FORA0125_H.2.0\ndoi,10.5067/THUF4J1RLSYG\nparam_short_name,Rainf\nunit,kg m-2\nundef,-9999\nbegin_time,2021-01-01 01:00:00\nend_time,2021-02-01 00:00:00\nlat,37.0625\nlon,-122.0625\nlat_resolution,0.125\nlon_resolution,0.125\nTimestamp (UTC),Data\n2021-01-01 01:00,0\n'


def test_literal_native_metadata_is_qualified_without_using_reported_summary():
    assert m.qualify(native(),'precipitation')['param_short_name']=='Rainf'


@pytest.mark.parametrize('old,new',[(b'THUF4J1RLSYG',b'wrong'),(b'kg m-2',b'mm'),
    (b'37.0625',b'37.1875'),(b'01:00:00',b'00:00:00'),(b'undef,-9999',b'undef,-999')])
def test_native_identity_unit_point_time_or_missing_sentinel_change_is_refused(old,new):
    with pytest.raises(ValueError):m.qualify(native().replace(old,new),'precipitation')


def test_duplicate_native_metadata_key_cannot_be_overridden_by_later_value():
    with pytest.raises(ValueError,match='Duplicate'):m.header(b'unit,wrong\n'+native())
