from pathlib import Path
import copy
import sys

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
import analyze_cfs_fixed_campaign as m


def test_analysis_freeze_includes_exact_campaign_sources():
    assert set(m.NAMES)==set(m.campaign.SOURCES)|{'analyze_cfs_fixed_campaign.py','inputs.json'}


@pytest.mark.parametrize('fault',[None,'submission_campaign','capture_campaign','submission_recipe','capture_recipe','incomplete_capture'])
def test_unrelated_complete_receipts_cannot_be_analyzed_as_this_campaign(monkeypatch,fault):
    identity={'path':'/fixture/campaign.json','bytes':10,'sha256':'a'*64}
    inputs={'campaign':identity};manifest={'daily_gate':{'spatial_recipe_sha256':'expected'}}
    accepted={'complete':True,'campaign':identity,'spatial_recipe_sha256':'expected'}
    captured=copy.deepcopy(accepted);calls=[]
    monkeypatch.setattr(m.campaign,'accepted_jobs',lambda *args:calls.append(1))
    if fault=='submission_campaign':accepted['campaign']={**identity,'sha256':'b'*64}
    if fault=='capture_campaign':captured['campaign']={**identity,'sha256':'b'*64}
    if fault=='submission_recipe':accepted['spatial_recipe_sha256']='other'
    if fault=='capture_recipe':captured['spatial_recipe_sha256']='other'
    if fault=='incomplete_capture':captured['complete']=False
    if fault:
        with pytest.raises(ValueError,match='campaign_receipt_binding'):m.validate_campaign_receipts(inputs,manifest,accepted,captured)
        assert calls==[]
    else:
        m.validate_campaign_receipts(inputs,manifest,accepted,captured);assert calls==[1]
