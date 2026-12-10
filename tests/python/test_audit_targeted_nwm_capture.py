from pathlib import Path
import sys
import pytest

sys.path.insert(0,str(Path(__file__).parents[2]/'scripts'))
import audit_targeted_nwm_capture as m


def rows():
    return [dict(event='request',at_utc='2026-12-10T22:00:00+00:00',url='https://example.test/',method='GET',body_wire_reservation=100,header_reservation=50),
        dict(event='wire_charge',at_utc='2026-12-10T22:00:01+00:00',part='body',observed_bytes=13,uncertain_bytes=0),
        dict(event='wire_charge',at_utc='2026-12-10T22:00:02+00:00',part='header',observed_bytes=20,uncertain_bytes=0),
        dict(event='settled',at_utc='2026-12-10T22:00:03+00:00',body=13,header=20,uncertain_body=0,uncertain_header=0)]


def authority():
    return dict(url='https://example.test/',body_cap=100,header_cap=50,expires_utc='2026-12-11T20:00:00+00:00')


def test_native_wire_framing_charges_are_replayed():
    costs,_=m.replay_rows(rows(),authority())
    assert costs==dict(body=13,header=20,uncertain_body=0,uncertain_header=0)


@pytest.mark.parametrize('change',['open','settlement','scope','cap','time','duplicate','unknown'])
def test_independent_refusals(change):
    r=rows();a=authority()
    if change=='open':r.pop()
    elif change=='settlement':r[-1]['body']=12
    elif change=='scope':r[0]['method']='POST'
    elif change=='cap':a['header_cap']=19;r[0]['header_reservation']=19
    elif change=='time':r[1]['at_utc']='2026-12-10T21:00:00+00:00'
    elif change=='duplicate':r=r+r
    else:r[1]['event']='other'
    with pytest.raises(ValueError):m.replay_rows(r,a)
