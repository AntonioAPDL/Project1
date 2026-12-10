import importlib.util
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

SOURCE=Path(__file__).resolve().parents[2]/'scripts/run_terminal_reconciliation.py'
spec=importlib.util.spec_from_file_location('terminal_packets',SOURCE)
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

class PacketAdmissionTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.patcher=patch.object(m,'ROOT',self.root);self.patcher.start();self.addCleanup(self.patcher.stop)
        evidence=self.root/'bound.json';evidence.write_text(json.dumps(dict(output=str(self.root/'output'))))
        handoff=self.root/'handoff.json';handoff.write_text(json.dumps(dict(kind='overnight_supervisor_zero_acquisition_handoff_v1',stopped_process=dict(alive=False),new_attempt_allowance=False)))
        r=m.identity(evidence)
        self.a=dict(kind='terminal_reconciliation_packets_authorization_v1',root_review_approved=True,
                    source=m.identity(SOURCE),runtime=str(self.root),python_executable=sys.executable,
                    expires_utc=m.FINAL,bridge_source=r,bridge_certificate=r,supervisor_handoff=m.identity(handoff),invoke_source=r,
                    tasks={k:dict(source=r,plan=r,authorization=r,retained_cap=cap,seconds=seconds,receipt=str(self.root/'output/receipt.json'))for k,(cap,seconds)in m.TASKS.items()},**m.FLAGS)
        self.path=self.root/'packets.authorization.json'
    def write(self):self.path.write_text(json.dumps(self.a));return self.path
    def test_exact_source_and_scope_valid(self):self.assertEqual(m.validate(self.write()),self.a)
    def test_false_owner_approval(self):
        self.a['root_review_approved']=False
        with self.assertRaises(ValueError):m.validate(self.write())
    def test_model_fitting_forbidden(self):
        self.a['model_fits_started']=1
        with self.assertRaises(ValueError):m.validate(self.write())
    def test_source_adoption_forbidden(self):
        self.a['source_adopted']=True
        with self.assertRaises(ValueError):m.validate(self.write())
    def test_task_set_cannot_expand(self):
        self.a['tasks']['fit']={}
        with self.assertRaises(ValueError):m.validate(self.write())
    def test_bound_evidence_change_refuses(self):
        Path(self.a['bridge_certificate']['path']).write_text('{"changed":true}')
        with self.assertRaises(ValueError):m.validate(self.write())
    def test_source_identity_change_refuses(self):
        self.a['source']['sha256']='0'*64
        with self.assertRaises(ValueError):m.validate(self.write())
    def test_limits_cannot_expand(self):
        self.a['tasks']['nwm']['seconds']=146
        with self.assertRaises(ValueError):m.validate(self.write())
    def test_deadline_cannot_extend(self):
        self.a['expires_utc']='2026-12-12T20:00:00+00:00'
        with self.assertRaises(ValueError):m.validate(self.write())
    def test_live_predecessor_refused(self):
        p=Path(self.a['supervisor_handoff']['path']);v=json.loads(p.read_text());v['stopped_process']['alive']=True;p.write_text(json.dumps(v));self.a['supervisor_handoff']=m.identity(p)
        with self.assertRaises(ValueError):m.validate(self.write())
    def test_single_use_refuses_before_guard(self):
        (self.root/'nwm.started.json').write_text('{}')
        with patch.object(m,'guard')as guard:
            with self.assertRaises(ValueError):m.run(self.a,'nwm')
            guard.assert_not_called()
    def test_guard_refusal_precedes_marker_and_child(self):
        with patch.object(m,'guard',side_effect=ValueError('capacity')):
            with self.assertRaises(ValueError):m.run(self.a,'nwm')
        self.assertFalse((self.root/'nwm.started.json').exists())
    def test_one_child_and_receipt_retained(self):
        receipt=Path(self.a['tasks']['nwm']['receipt']);receipt.parent.mkdir();receipt.write_text(json.dumps(dict(status='HEAD_PACKET_COMPLETE_SOURCE_QUALIFICATION_HELD',plan=self.a['tasks']['nwm']['plan'],authorization=self.a['tasks']['nwm']['authorization'],source_adopted=False,model_fits_started=0)))
        helper=SimpleNamespace(invoke=lambda *args,**kwargs:dict(returncode=0,peak_rss_sampled_kib=123))
        with patch.object(m,'guard'),patch.object(m,'load',return_value=helper):result=m.run(self.a,'nwm')
        self.assertEqual(result['status'],'COMPLETED_SCOPED_PREPARATION');self.assertEqual(result['packet_status'],'HEAD_PACKET_COMPLETE_SOURCE_QUALIFICATION_HELD')
        self.assertEqual(result['model_fits_started'],0)
        self.assertTrue((self.root/'nwm.outcome.json').exists())
    def test_missing_receipt_is_hold(self):
        helper=SimpleNamespace(invoke=lambda *args,**kwargs:dict(returncode=0))
        with patch.object(m,'guard'),patch.object(m,'load',return_value=helper):result=m.run(self.a,'nwm')
        self.assertEqual(result['status'],'HOLD_PACKET_RESULT')
    def test_unrelated_receipt_path_refused(self):
        self.a['tasks']['nwm']['receipt']=str(self.root/'arbitrary/receipt.json')
        with self.assertRaises(ValueError):m.validate(self.write())
    def test_holding_packet_stays_hold(self):
        t=self.a['tasks']['nwm'];receipt=Path(t['receipt']);receipt.parent.mkdir()
        receipt.write_text(json.dumps(dict(status='HOLD',plan=t['plan'],authorization=t['authorization'],source_adopted=False,model_fits_started=0)))
        helper=SimpleNamespace(invoke=lambda *args,**kwargs:dict(returncode=0))
        with patch.object(m,'guard'),patch.object(m,'load',return_value=helper):result=m.run(self.a,'nwm')
        self.assertEqual(result['status'],'HOLD_PACKET_RESULT');self.assertTrue(result['execution_closed']);self.assertFalse(result['scientific_source_accepted'])
    def test_unrelated_closed_receipt_refused(self):
        t=self.a['tasks']['nwm'];receipt=Path(t['receipt']);receipt.parent.mkdir()
        receipt.write_text(json.dumps(dict(status='HEAD_PACKET_COMPLETE_SOURCE_QUALIFICATION_HELD',plan={},authorization=t['authorization'],source_adopted=False,model_fits_started=0)))
        helper=SimpleNamespace(invoke=lambda *args,**kwargs:dict(returncode=0))
        with patch.object(m,'guard'),patch.object(m,'load',return_value=helper):
            with self.assertRaises(ValueError):m.run(self.a,'nwm')
    def test_unknown_task_cannot_launch(self):
        with self.assertRaises(ValueError):m.run(self.a,'fit')

if __name__=='__main__':unittest.main()
