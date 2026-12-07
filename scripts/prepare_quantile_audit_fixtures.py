#!/usr/bin/env python3
"""Deterministic synthetic schemas for the unchanged legacy fitting routes."""
import csv, datetime as dt, hashlib, json, math
from pathlib import Path
import sys

def main():
    out=Path(sys.argv[1]); out.mkdir(parents=True,exist_ok=False)
    horizon=int(sys.argv[2]) if len(sys.argv)>2 else 12
    shorter=int(sys.argv[3]) if len(sys.argv)>3 else 8
    if not 1 < shorter < horizon <= 28:
        raise ValueError('Require 1 < shorter horizon < maximum horizon <= 28')
    n=int(sys.argv[4]) if len(sys.argv)>4 else 48
    if not 12 <= n <= 512:
        raise ValueError('Require 12 <= synthetic history rows <= 512')
    origin=dt.date(2010,1,1)+dt.timedelta(days=n-1)
    def cov(t): return [2+.25*math.sin(t/5), .4+.05*math.cos(t/7), .2*math.sin(t/9)+t*.002]
    def flow(t): return 1.8+.13*math.sin(t/6)+.04*math.cos(t/3)+.002*t
    def write(name,fields,rows):
        with (out/name).open('w',newline='') as f:
            w=csv.writer(f); w.writerow(fields); w.writerows(rows)
    dates=[dt.date(2010,1,1)+dt.timedelta(days=t) for t in range(n+horizon)]
    write('retros.csv',['Date','USGS','GloFAS','NWS3.0'],
          [[dates[t],flow(t),flow(t)+.08+.02*math.sin(t),flow(t)-.04+.03*math.cos(t)] for t in range(n)])
    write('usgs.csv',['Date','discharge_cms'],[[dates[t],math.expm1(flow(t))] for t in range(n)])
    write('glofas.csv',['target_date','member1','member2','member3'],
          [[dates[n+t],flow(n+t)+.07+.01*t,flow(n+t)-.03+.005*t,flow(n+t)+.02] for t in range(horizon)])
    write('nws.csv',['target_date','member1','member2'],
          [[dates[n+t],flow(n+t)+.04,flow(n+t)-.06] for t in range(shorter)])
    for j,name in enumerate(['ppt.csv','soil.csv','pca.csv']):
        write(name,['time' if name=='pca.csv' else 'Date','value'],[[d,cov(t)[j]] for t,d in enumerate(dates)])
    write('eli.csv',['time','value'],[[dt.date(d.year+170,d.month,d.day),cov(t)[2]] for t,d in enumerate(dates)])
    write('oni.csv',['time','value'],[[d,cov(t)[2]] for t,d in enumerate(dates)])
    fields=['date','PPT','SOIL','PCA','PPT_lag1','PPT_lag2','PPT_lag3','SOIL_lag1','SOIL_lag2','SOIL_lag3','PPT_sq','SOIL_sq','PPT_x_SOIL']
    write('features.csv',fields,[[d,*cov(t),*[cov(t-k)[0] for k in (1,2,3)],*[cov(t-k)[1] for k in (1,2,3)],cov(t)[0]**2,cov(t)[1]**2,cov(t)[0]*cov(t)[1]] for t,d in enumerate(dates)])
    (out/'parameters.txt').write_text(f"site_code=11160500\nstart_forecast='{origin+dt.timedelta(days=1)}'\npercentiles=c(.15,.85)\nKK={horizon}\nk_syy=100\nharmonics=c(1,2,1/6.8333333)\nv_vs=100\nsig.init=1\ngam.init=0\ntol=.0015\nn.IS=64\nn.samp=64\nk_step_ahead={horizon}\ndqlm.ind=FALSE\nfix.sigma=FALSE\nfix.gamma=FALSE\n")
    hashes={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in out.iterdir() if p.is_file()}
    (out/'fixture_manifest.json').write_text(json.dumps({'kind':'deterministic_synthetic','seed':20261206,'history_rows':n,'origin':str(origin),'forecast_horizons':[horizon,shorter],'members':[3,2],'scale':'log1p_cms','feature_lags':'analytic synthetic covariate values, including artificial warmup','files':hashes},indent=2)+'\n')
    print(json.dumps({'fixture':str(out),'history_rows':n,'horizons':[horizon,shorter]}))

if __name__=='__main__': main()
