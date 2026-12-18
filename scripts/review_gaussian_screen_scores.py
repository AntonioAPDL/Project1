#!/usr/bin/env python3
"""Independent arithmetic readback from frozen quantiles and verification CSVs."""
import argparse
import csv
from pathlib import Path
import statistics

from qualify_precalibration import checked, need, read, ref, write


def table(path):
    with Path(path).open() as stream:
        return list(csv.DictReader(stream))


def review(runtime):
    plan = read(runtime/'plan.json'); launch = read(runtime/'launch.json')
    checked(launch['plan']); completed = read(runtime/'execution_receipt.json')
    checked(completed['report'])
    report = read(completed['report']['path'])
    for x in report['files']:
        checked(x)
    for x in plan['code']:
        checked(x)
    checked(plan['closeout_report'])
    close = read(plan['closeout_report']['path'])
    qref = next(x for x in close['files'] if Path(x['path']).name=='predictive_quantiles.csv')
    checked(qref)
    registry = {x['case_id']: x for x in table(plan['cases']['path'])}
    q = {}
    for row in table(qref['path']):
        case = registry[row['case_id']]
        key = (case['candidate'],row['origin'],int(row['lead']))
        q.setdefault(key,[]).append(row)
    observations = read(runtime/'observations.json'); obs = {}
    for origin,reference in observations.items():
        checked(reference)
        for h,row in enumerate(table(reference['path']),1):
            if row['eligible']=='TRUE':
                obs[(origin,h)] = float(row['observed_raw'])
    rows = table(runtime/'results/per_target_scores.csv')
    errors = []; raw = {}; log = {}
    import math
    for row in rows:
        key = (row['candidate'],row['origin'],int(row['target_index']))
        yy = obs[(key[1],key[2])]
        # R's CSV export uses fewer significant digits than the source CSV.
        need(math.isclose(float(row['observed_raw']),yy,rel_tol=1e-13,abs_tol=1e-13),
             'VERIFICATION_MISMATCH')
        quantiles = q[key]
        need(len(quantiles)==7 and len({x['probability'] for x in quantiles})==7,'QUANTILE_GRID')
        for scale in ('raw','log1p'):
            y = yy if scale=='raw' else math.log1p(yy)
            score = 2/7*sum((y-float(x['quantile_'+scale])) *
                (float(x['probability'])-int(y<float(x['quantile_'+scale]))) for x in quantiles)
            errors.append(abs(score-float(row['wis_'+scale])))
            (raw if scale=='raw' else log)[key] = score
    expected = {(c,o,h) for c in plan['protocol']['tie_preference'] for o,h in obs}
    need(set(raw)==expected and len(rows)==len(expected),'INCOMPLETE_PAIRED_SCORES')
    def objective(values,candidate,origins):
        scores=[]
        for origin in origins:
            short=[x for (c,o,h),x in values.items() if c==candidate and o==origin and h<=8]
            long=[x for (c,o,h),x in values.items() if c==candidate and o==origin and h>=9]
            need(short and long,'EMPTY_HORIZON_GROUP')
            scores.append(.5*statistics.mean(short)+.5*statistics.mean(long))
        return statistics.mean(scores)
    summaries=[]
    for row in table(runtime/'results/candidate_summary.csv'):
        score=objective(raw,row['candidate'],plan['origins'])
        errors.append(abs(score-float(row['objective'])))
        summaries.append(dict(candidate=row['candidate'],objective=score,
            objective_log1p=objective(log,row['candidate'],plan['origins'])))
    need(max(errors)<1e-10,'INDEPENDENT_WIS_DISAGREES')
    result=dict(kind='independent_gaussian_score_readback_v1',status='PASS',
        source_report=ref(runtime/'results/report.json'),quantiles=qref,
        script=ref(Path(__file__)),score_rows=len(rows),eligible_target_pairs=len(obs),
        maximum_absolute_score_difference=max(errors),candidate_objectives=summaries,
        new_fits_started=0,forecast_regenerations=0,assessment_scoring_performed=False)
    write(runtime/'independent_review.json',result,exclusive=True)
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime',type=Path,required=True)
    import json
    print(json.dumps(review(parser.parse_args().runtime.resolve()),indent=2))
