import copy
import importlib.util
from pathlib import Path
import unittest

PATH=Path(__file__).resolve().parents[2]/'scripts/join_source_qualification_evidence.py'
spec=importlib.util.spec_from_file_location('source_evidence_join',PATH)
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)


class EvidenceJoinTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.parent=m.helper.checked(m.helper.PARENT_REFS['candidate'])

    def reports(self):
        reports={key:dict(source_adopted=False,model_fits_started=0) for key in ('usgs','nwm','glofas')}
        reports['usgs'].update(status='passed_interface_overlap_qualification',additional_coverage_days=0,
                              observations=[{},{}])
        return reports

    def test_append_preserves_scopes_and_unknown_publication(self):
        result=m.build_candidate(self.parent,self.reports(),dict(usgs={},nwm={},glofas={}))
        self.assertEqual(result['release_scope'],self.parent['release_scope'])
        self.assertEqual(len(result['records']),9)
        for old,new in zip(self.parent['records'],result['records']):
            self.assertEqual(old['publication_evidence'],new['publication_evidence'])
            self.assertFalse(new['availability_by_cutoff_established'])
            self.assertFalse(new['accepted_source_register_record'])

    def test_new_coverage_claim_rejected(self):
        reports=self.reports();reports['usgs']['additional_coverage_days']=2
        with self.assertRaisesRegex(ValueError,'two-day interface'):
            m.build_candidate(self.parent,reports,{})

    def test_fitting_receipt_cannot_enter_preparation_join(self):
        reports=self.reports();reports['nwm']['model_fits_started']=1
        with self.assertRaisesRegex(ValueError,'cannot adopt'):
            m.build_candidate(self.parent,reports,{})

    def test_inherited_acceptance_is_not_silently_carried(self):
        parent=copy.deepcopy(self.parent);parent['records'][0]['availability_by_cutoff_established']=True
        with self.assertRaisesRegex(ValueError,'Inherited unsupported'):
            m.build_candidate(parent,self.reports(),dict(usgs={},nwm={},glofas={}))


if __name__=='__main__':unittest.main()
