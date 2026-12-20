"""Read existing six-origin baseline through the new saved-output path. Zero fits."""
from pathlib import Path
import sys
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import discount_screen as ds
root=Path(sys.argv[1]);root.mkdir()
ds.prepare(root/'policy')
source=ds.ROOT/'parsimonious_execution_policy_20261219_r01/parent_readback_resolution/comparison/closeout'
with patch.object(ds,'PARENT',source.parent.parent):
 catalogue=ds.initial_catalogue('PAI')
(root/'execution').mkdir()
score=ds.stage(root/'execution',root/'policy/owner_approval.json','PAI','01_core',[('BASE',.99,ds.BASE)],ds.SCREEN,catalogue)
assert len(score)==1
m=ds.read(root/'execution/01_core/manifest.json');assert len(m['cases'])==0
assert abs(score[ds.candidate_id('BASE',.99)]-.971305)<1e-5
print('PASS_SIX_REUSED_SAVED_FORECASTS_NEW_LABELS_CLOSEOUT_SCORING_ZERO_FITS',score)
