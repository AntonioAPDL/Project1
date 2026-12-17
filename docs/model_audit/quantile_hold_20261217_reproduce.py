#!/usr/bin/env python3
"""Read-only residual analysis; optional standalone diagnostic figure, no fits."""
import argparse
import json
import math
from pathlib import Path
import statistics
import sys

REPO=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(REPO/'scripts'))
import qualify_quantile_iteration as q


def state_ratio(row,tol):
    blocks=[x for x in row['metrics'].values() if isinstance(x,dict) and 'mean_sd_rms' in x]
    return max(max(x['mean_sd_rms']/tol['mean_sd_rms'],x['mean_sd_max']/tol['mean_sd_max'],
        x['covariance_relative_max']/tol['covariance_relative_max']) for x in blocks)


def analyze(audit):
    manifest=q.read(audit/'manifest.json')
    for item in manifest['files']+manifest['immutable_references']:q.checked(item)
    review=q.read(audit/'review.json');tol=q.read(audit/'iteration_policy.json')['tolerances']
    q.need(review['status']=='HELD_FOR_NUMERICAL_REVIEW' and review['active']==0,
           'REQUIRE_CLOSED_HELD_CAMPAIGN')
    answer={}
    for name,budget in [('exAL-U-T1.q05',400),('exAL-M-T1.q05',600)]:
        rows=[json.loads(x) for x in (audit/'traces'/(name+'.jsonl')).read_text().splitlines()]
        fits=[]
        for window in (25,50,100):
            tail=rows[-window:];xx=[r['iteration'] for r in tail]
            yy=[math.log(state_ratio(r,tol)) for r in tail];xm=statistics.mean(xx);ym=statistics.mean(yy)
            slope=sum((x-xm)*(y-ym) for x,y in zip(xx,yy))/sum((x-xm)**2 for x in xx)
            crossing=rows[-1]['iteration']+math.log(state_ratio(rows[-1],tol))/-slope if slope<0 else None
            fits.append(dict(window=window,log_residual_slope=slope,projected_first_crossing=crossing))
        elapsed=review['trace_reviews'][name]['timing']['elapsed_seconds']
        crossing=max(x['projected_first_crossing'] for x in fits)
        answer[name]=dict(actual_iterations=len(rows),final_state_threshold_ratio=state_ratio(rows[-1],tol),
            tail_fits=fits,projected_stop_including_five_sweeps=math.ceil(crossing)+5,
            proposed_maximum_iterations=budget,
            measured_300_sweep_seconds=elapsed,linear_time_to_proposed_cap_seconds=elapsed/len(rows)*budget,
            projection_is_convergence_guarantee=False)
    return dict(kind='quantile_numerical_hold_analysis_v1',snapshot=q.ref(audit/'review.json'),
        active=0,returned_including_reused_gaussian=6,numerically_accepted=4,
        capped_unresolved=2,unstarted=39,analysis=answer,
        proposed_runs_launched=False,calibration_agreed=False,verification_read=False)


def save(out,audit,result):
    q.need(not out.exists(),'PRESERVE_EXISTING_ANALYSIS');out.mkdir(parents=True)
    q.write(out/'analysis.json',result,exclusive=True)
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    tol=q.read(audit/'iteration_policy.json')['tolerances']
    fig,ax=plt.subplots(figsize=(8,4.5))
    for name in ['AL-M-T1.q05','exAL-U-T1.q05','exAL-M-T1.q05']:
        rows=[json.loads(x) for x in (audit/'traces'/(name+'.jsonl')).read_text().splitlines()][1:]
        line,=ax.semilogy([r['iteration'] for r in rows],[state_ratio(r,tol) for r in rows],label=name)
        if name in result['analysis']:
            item=result['analysis'][name];s=item['tail_fits'][1]['log_residual_slope']
            xx=list(range(300,item['proposed_maximum_iterations']+1))
            yy=[item['final_state_threshold_ratio']*math.exp(s*(x-300)) for x in xx]
            ax.semilogy(xx,yy,'--',color=line.get_color(),alpha=.7)
    ax.axhline(1,color='black',linewidth=.9)
    ax.set(xlabel='Completed iterations',ylabel='Largest state residual / declared tolerance',
        title='State residuals: observed traces and local tail extrapolations',ylim=(.01,1e7))
    ax.legend(frameon=False);ax.grid(alpha=.2);fig.tight_layout()
    fig.savefig(out/'state_residuals.pdf');plt.close(fig)
    q.write(out/'manifest.json',dict(source=q.ref(Path(__file__)),files=[q.ref(out/'analysis.json'),
        q.ref(out/'state_residuals.pdf')],input_capture=q.ref(audit/'manifest.json'),
        note='Dashed lines are heuristic log-linear extrapolations; no new fit or posterior accuracy claim'),exclusive=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--audit',type=Path,required=True)
    p.add_argument('--output',type=Path);a=p.parse_args();result=analyze(a.audit)
    if a.output:save(a.output,a.audit,result)
    print(json.dumps(result,indent=2))
