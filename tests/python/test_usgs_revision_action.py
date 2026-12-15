"""A dated revision action is evidence, but not a recovered public release."""
from pathlib import Path
import sys

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
import review_usgs_revision_action as review


NOTE='Revisions:  Discharge on Dec. 13, 2021 was revised on Jul. 7, 2022, based on changes to the stage-discharge rating.'


def test_explicit_provider_note_has_two_distinct_dates():
    r=review.explicit_dates(NOTE)
    assert r['affected_date']=='2021-12-13' and r['documented_revision_action_date']=='2022-07-07'
    assert not r['exact_revision_publication_time_established'] and not r['action_time_zone_specified']


@pytest.mark.parametrize('note',[NOTE.replace('Jul. 7, 2022','Feb. 29, 2021'),
    NOTE.replace('Jul. 7, 2022','Jul. 7, 2020'),
    'Data were revised; no date is supplied.', 'Revisions covered December 2021 through July 2022.'])
def test_missing_invalid_or_reversed_dates_are_not_invented(note):
    assert review.explicit_dates(note) is None
