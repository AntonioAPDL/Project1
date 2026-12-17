import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"scripts"))
import qualify_quantile_extension as e

class CapExtension(unittest.TestCase):
    def configuration(self):
        c=dict(kind="approved_quantile_cap_extension_v3",max_iter=600,origin="2021-01-23",
            history_start="2010-01-01",history_rows=4041,route_caps=e.CAPS.copy(),
            jobs=[j for j in e.q.jobs() if j['id'] in e.TARGETS],worker_count=2,job_timeouts=e.TIMEOUTS.copy(),
            campaign_timeout_seconds=14400,expansion_authorized=False,held_quantile_constituents=39,
            process_address_space_bytes=e.q.ADDRESS,aggregate_memory_reservation_bytes=2*e.q.ADDRESS,
            disk_reserve_bytes=e.q.RESERVE,max_retained_bytes=e.q.RETAIN,job_timeout_seconds=10800,
            **{'lambda':.97},discount=.9999,c=1,epsilon=365,n_draws=256,feature_recipe='ppt_soil')
        c.update({k:False for k in ('source_adopted','calibration_agreed','reference_replacement',
            'full_history_fitting','verification_results_used_for_decisions')})
        c.update({k:True for k in ('diagnostic_only_archive_use_approved','structured_exact_candidate_approved',
            'iteration_observability_approved','one_sweep_witness_approved')})
        return c

    def test_scope_is_exactly_two_cap_only_jobs(self):
        c=self.configuration();e.scope(c)
        for key,value in [('origin','2022-12-25'),('history_start','1993-01-01'),('worker_count',6),
            ('expansion_authorized',True),('max_iter',601),('lambda',.98),('discount',.999),
            ('epsilon',100),('n_draws',512),('job_timeout_seconds',7200),
            ('job_timeouts',{e.TARGETS[0]:10800,e.TARGETS[1]:10800}),
            ('route_caps',{'exAL-U-T1':600,'exAL-M-T1':600}),('source_adopted',True)]:
            changed=copy.deepcopy(c);changed[key]=value
            with self.subTest(key=key),self.assertRaises(ValueError):e.scope(changed)

    def test_extra_job_cannot_be_smuggled_into_extension(self):
        c=self.configuration();c['jobs'].append(dict(id='exAL-U-T1.q20',variant='exAL-U-T1',probability=.2))
        with self.assertRaisesRegex(ValueError,'SCOPE_CHANGED'):e.scope(c)

    def test_partial_line_is_ignored_but_completed_prefix_must_be_exact(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);ident=e.TARGETS[0];path=root/'drivers'/ident;path.mkdir(parents=True)
            old=root/'old.jsonl';rows=[dict(iteration=i,state_digest=str(i)) for i in range(1,301)]
            old.write_text(''.join(json.dumps(x)+'\n' for x in rows))
            current=path/'iteration_metrics.jsonl';current.write_text(json.dumps(rows[0])+'\n'+ '{"iteration":')
            c=dict(prior_evidence={ident:[e.q.ref(old)]})
            self.assertEqual(e.prefix_check(root,c,ident),1)
            current.write_text(json.dumps(dict(iteration=1,state_digest='changed'))+'\n')
            with self.assertRaisesRegex(ValueError,'REAL_PREFIX_CHANGED'):e.prefix_check(root,c,ident)

    def test_route_caps_change_no_other_policy_value(self):
        a=e.policy(400);b=e.policy(600)
        self.assertEqual({k:v for k,v in a.items() if not k.endswith('MAX_ITER')},
                         {k:v for k,v in b.items() if not k.endswith('MAX_ITER')})
        self.assertEqual(a['DISC_GAMSIG_FREEZE_ITERS'],'0')

if __name__=='__main__':unittest.main()
