#!/usr/bin/env python3
"""Review all 51 numerical input candidates on log(1+x) axes; no fits."""
import argparse
import csv
from datetime import date,timedelta
import json
import math
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
import matplotlib.dates as mdates

import prepare_common_input_successor as inputs


def plot(root,output_directory=None):
    root=Path(root);inputs.verify(root)
    output=Path(output_directory) if output_directory is not None else root
    if output_directory is not None:output.mkdir()
    release=inputs.read(root/'release.json')
    gauge={r['date']:r for r in inputs.parent_reader.rows(release['gauge'])}
    weather={r['date']:r for r in inputs.parent_reader.rows(release['weather'])}
    catalog=inputs.load(release['gefs_held_overlay']['base_catalog'])
    cache={};pages=[];target=output/'all_51_input_candidates_log1p.pdf'
    inputs.need(not target.exists(),'Preserve existing review figure')
    def table(reference):
        if reference['sha256'] not in cache:
            cache[reference['sha256']]={r['date']:r for r in inputs.parent_reader.rows(reference)}
        return cache[reference['sha256']]
    with PdfPages(target) as pdf:
        for origin,meta in sorted(release['origins'].items()):
            t=date.fromisoformat(origin);past=[t-timedelta(days=k) for k in range(30,-1,-1)]
            future=[t+timedelta(days=k) for k in range(1,29)]
            observations=[t-timedelta(days=30)+timedelta(days=k) for k in range(59)]
            fig,axes=plt.subplots(3,1,figsize=(11.7,8.3),sharex=True,gridspec_kw={'height_ratios':[2.2,1,1]})
            ax=axes[0]
            obs=[float(gauge[str(d)]['gauge_log1p_cms']) if str(d) in gauge and gauge[str(d)]['gauge_observed']=='TRUE' else np.nan for d in observations]
            ax.plot(observations,obs,color='black',lw=1.1,label='USGS observations (future shown for verification)')
            for source,color,label in [('nwm','#0072B2','NWM 17682474'),('glofas','#D55E00','GloFAS')]:
                spec=meta['hydrological_sources'][source];history=table(spec['history'])
                ax.plot(past,[math.log1p(float(history[str(d)]['value'])) for d in past],color=color,lw=1.2,label=label+' history')
                rows=inputs.parent_reader.rows(spec['forecast'])
                names=sorted((k for k in rows[0] if k.startswith('member_')),key=lambda k:int(k.split('_')[1]))
                matrix=np.array([[float(r[n]) for n in names] for r in rows]);z=np.log1p(matrix)
                dates=[date.fromisoformat(r['target_date']) for r in rows]
                ax.plot(dates,z,color=color,alpha=.12,lw=.45)
                q=np.quantile(z,[.05,.5,.95],axis=1)
                ax.fill_between(dates,q[0],q[2],color=color,alpha=.17)
                ax.plot(dates,q[1],color=color,lw=1.8,label=label+' forecast median and 90% band')
            ax.set_ylabel('Discharge\nlog(1+x), x in m³/s',fontsize=9)
            handles,labels=ax.get_legend_handles_labels()
            fig.legend(handles,labels,loc='upper center',bbox_to_anchor=(.5,.955),fontsize=7,ncol=3)
            records=[catalog['records'][i]['core'] for i in catalog['views'][origin]['forecast_rows']]
            inputs.need([r['target_date'] for r in records]==[str(d) for d in future],'Forecast weather plot calendar')
            for ax,key,source_key,label in [(axes[1],'ppt_mm','ppt_mm','Precipitation\nlog(1+x), x in mm/day'),
                (axes[2],'soil_m3_m3','soil_m3_m3','Soil water\nlog(1+x), x in m³/m³')]:
                ax.plot(past,[math.log1p(float(weather[str(d)][key])) for d in past],color='#009E73',lw=1.1,label='Prepared weather history')
                ax.plot(future,[math.log1p(float(r[source_key])) for r in records],color='#CC79A7',lw=1.5,label='Issued GEFS mean/control covariate')
                ax.set_ylabel(label,fontsize=9);ax.legend(loc='upper right',fontsize=7)
            for ax in axes:
                ax.axvline(t,color='grey',ls='--',lw=.9);ax.grid(alpha=.2);ax.set_xlim(past[0],future[-1])
            axes[-1].xaxis.set_major_locator(mdates.DayLocator(interval=7));axes[-1].xaxis.set_major_formatter(mdates.DateFormatter('%b %d'))
            axes[-1].set_xlabel('UTC target day; dashed line is cutoff T')
            fig.suptitle(f'Cutoff {origin} — {meta["role"]}; numerical input candidate',fontsize=12)
            fig.text(.5,.012,'Source qualification pending. No model fits. Historical curves are product inputs, not fitted Bayesian predictions.',ha='center',fontsize=8)
            fig.tight_layout(rect=[0,.03,1,.90]);pdf.savefig(fig)
            if origin in ('2021-01-23','2022-05-11','2022-12-25'):
                png=output/('input_review_'+origin+'.png');fig.savefig(png,dpi=120)
            plt.close(fig);pages.append(origin)
    result=dict(status='PASS_51_NUMERICAL_INPUT_PLOT_PAGES',pdf=inputs.ref(target),pages=pages,
        axis_scale='log1p',physical_daily_aggregation_precedes_transformation=True,
        bands='Empirical 5th–95th percentiles of issued discharge members; no fitted model uncertainty.',
        transformed_member_quantile_method='linear interpolation on plotted log1p members, for descriptive display only',
        input_release=inputs.ref(root/'release.json'),producer=inputs.ref(Path(__file__).resolve()),
        numpy_version=np.__version__,matplotlib_version=matplotlib.__version__,
        model_fits_started=0,source_adopted=False,article_changed=False)
    inputs.save(output/'plot.receipt.json',result);return result


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,default=inputs.ROOT)
    p.add_argument('--output-directory',type=Path);a=p.parse_args()
    print(json.dumps(plot(a.root,a.output_directory),sort_keys=True))
