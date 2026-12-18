"""Resource snapshots must tolerate atomic status renames, never mask IO faults."""
import os
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

REPO=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(REPO/'scripts'))
import first_gaussian_job as job

class RetentionSnapshotTests(unittest.TestCase):
    def test_vanished_entry_is_skipped_without_ignoring_stable_outputs(self):
        with tempfile.TemporaryDirectory(dir=REPO) as d:
            root=Path(d);stable=root/'forecast.rds';stable.write_bytes(b'12345678')
            gone=root/'controller_status.json.tmp'
            original=Path.stat
            def snapshot(path,*a,**kw):
                if path==gone:raise FileNotFoundError(str(path))
                return original(path,*a,**kw)
            # Reproduce the failure window: is_file succeeded immediately
            # before the temporary file disappeared at the next stat.
            with patch.object(Path,'rglob',return_value=iter([stable,gone])),\
                 patch.object(Path,'is_file',return_value=True),\
                 patch.object(Path,'stat',autospec=True,side_effect=snapshot):
                self.assertEqual(job.retained_bytes(root),8)

    def test_scratch_and_directories_are_excluded_permission_errors_propagate(self):
        with tempfile.TemporaryDirectory(dir=REPO) as d:
            root=Path(d);(root/'scratch').mkdir();(root/'scratch/compile').write_bytes(b'x'*100)
            target=root/'forecast.rds';target.write_bytes(b'12345')
            self.assertEqual(job.retained_bytes(root),5)
            original=Path.stat
            def denied(path,*a,**kw):
                if path==target:raise PermissionError(str(path))
                return original(path,*a,**kw)
            with patch.object(Path,'stat',autospec=True,side_effect=denied):
                with self.assertRaises(PermissionError):job.retained_bytes(root)

    def test_live_atomic_status_replacements_do_not_abort_accounting(self):
        with tempfile.TemporaryDirectory(dir=REPO) as d:
            root=Path(d);(root/'forecast.rds').write_bytes(b'x'*100)
            errors=[]
            def writer():
                try:
                    for i in range(1000):
                        temp=root/'controller_status.json.tmp';temp.write_bytes(b'status')
                        os.replace(temp,root/'controller_status.json')
                except Exception as e:errors.append(e)
            thread=threading.Thread(target=writer);thread.start()
            for _ in range(100):self.assertGreaterEqual(job.retained_bytes(root),100)
            thread.join();self.assertEqual(errors,[])
            self.assertEqual(job.retained_bytes(root),106)

if __name__=='__main__':unittest.main()
