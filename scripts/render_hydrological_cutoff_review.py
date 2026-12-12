#!/usr/bin/env python3
"""Render retained hydrological candidates at all 51 cutoffs, without fitting.

All source reads are bounded CSV/JSON. No download, native decoding, historical
bundle acceptance or article modification occurs. Every plotted value is log1p
of physical discharge in m3/s; the ensemble mean is computed before transforming.
"""
from __future__ import annotations

import argparse
from collections import Counter
import csv
from datetime import date,datetime,timedelta,timezone
import hashlib
import io
import json
import math
import os
from pathlib import Path
import tempfile
import textwrap

BASE=Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
LOCAL_GAUGE=Path('data_recovery/site=11160500/recovery_run=site11160500_recovery_20260406T185022Z/family=usgs_daily_flow/full_runs/source_native_tranche1_20260406T194500Z/outputs/usgs_daily_flow_11160500.csv')
UTC_VALUES=Path('physical_input_readiness_20261210_r01/gauge/verification_r01/daily_outcomes.csv')
UTC_POLICY=Path('source_shared_release_20261210_r01/history/verification_policy_r01/daily_policy.csv')
UTC_EARLY=Path('common_input_release_20261209_r01/source_correspondence_20261209_r01/gauge_coverage.r01/coverage_calendar.csv')
PDF_NAME='hydrological_inputs_all_51_cutoffs_log1p.pdf'
MAX_OUTPUT=10*1024**2


def need(ok,message):
    if not ok:raise ValueError(message)


def number(value):
    if value in ('',None):return None
    value=float(value)
    need(math.isfinite(value) and value>=0,'Invalid physical discharge; do not hide or clip it')
    return value


def flag(value):
    need(value in ('True','False'),'Explicit CSV boolean required')
    return value=='True'


def days(start,end):
    return [(start+timedelta(days=k)).isoformat() for k in range((end-start).days+1)]


def identity(path):
    raw=Path(path).read_bytes()
    return dict(path=str(Path(path).resolve()),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


class Sources:
    def __init__(self):self.refs={};self.read_bytes=0
    def raw(self,path,expected=None):
        path=Path(path).resolve(strict=True);before=path.stat()
        need(path.is_file() and not path.is_symlink() and before.st_size<=8*1024**2,'Bounded regular source required')
        with path.open('rb') as handle:raw=handle.read(8*1024**2+1)
        stamp=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
        need(len(raw)==before.st_size<=8*1024**2 and stamp(path.stat())==stamp(before),'Source changed during bounded read')
        self.read_bytes+=len(raw);need(self.read_bytes<=32*1024**2,'Aggregate source-read bound exceeded')
        ref=dict(path=str(path),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
        if expected is not None:
            need(all(ref[k]==expected[k] for k in ref),'Prepared input identity changed')
        if str(path) in self.refs:need(self.refs[str(path)]==ref,'Conflicting source identity')
        self.refs[str(path)]=ref
        return raw
    def document(self,path,expected=None):
        def pairs(items):
            out={}
            for key,value in items:
                need(key not in out,'Duplicate metadata key');out[key]=value
            return out
        return json.loads(self.raw(path,expected),object_pairs_hook=pairs,
            parse_constant=lambda _:need(False,'Nonfinite JSON metadata'))
    def rows(self,path,expected=None,start=None,end=None,date_key='date'):
        rows=list(csv.DictReader(io.StringIO(self.raw(path,expected).decode('utf-8-sig'))))
        if start is not None:rows=[r for r in rows if start<=r[date_key]<=end]
        dates=[r[date_key] for r in rows]
        need(len(dates)==len(set(dates)) and dates==sorted(dates),'Source dates must be unique and ordered')
        return {r[date_key]:r for r in rows}


def assemble(repository,runtime):
    sources=Sources()
    config=sources.document(repository/'config/calibration_input_preparation_20261207.json')
    catalogue=sources.document(runtime/'calibration_preparation_20261207_r01/inputs/catalogue.json')
    origins=[r['date'] for r in config['origins']]
    need(len(origins)==51 and origins==sorted(set(origins))==[r['origin'] for r in catalogue['origins']], 'Exact registered 51 origins required')
    need(Counter(r['role'] for r in catalogue['origins'])==dict(calibration=21,separation=3,assessment=23,illustration=4),'Origin roles changed')
    registration=sources.document(catalogue['history_registration']['path'],catalogue['history_registration'])
    lower=(date.fromisoformat(origins[0])-timedelta(days=30)).isoformat()
    upper=(date.fromisoformat(origins[-1])+timedelta(days=30)).isoformat()
    component_ids={registration['origins'][o]['policies']['version_matched_synthetic']['nwm_component'] for o in origins}|{registration['origins'][o]['glofas_component'] for o in origins}
    need(len(component_ids)==4,'Four shared hydrological histories required')
    histories={}
    for key in sorted(component_ids):
        ref=registration['components'][key]
        need(ref['storage_scale']=='raw' and ref['units']=='m3/s','Physical historical scale required')
        histories[key]=sources.rows(ref['path'],ref,lower,origins[-1])
    local=sources.rows(runtime/LOCAL_GAUGE,start=lower,end=upper)
    utc=sources.rows(runtime/UTC_VALUES,start=lower,end=upper)
    policy=sources.rows(runtime/UTC_POLICY,start=lower,end=upper)
    early=sources.rows(runtime/UTC_EARLY,start='2021-01-01',end='2021-01-23')
    need(set(utc)==set(policy) and len(utc)==729 and len(early)==23,'Expected retained UTC scopes required')
    pages=[];wide=[];coverage=[]
    for item in catalogue['origins']:
        origin=item['origin'];T=date.fromisoformat(origin);reg=registration['origins'][origin]
        manifest=sources.document(item['manifest']['path'],item['manifest'])
        need(manifest['origin']==origin and manifest['model_fitting_authorized'] is False,'Prepared origin identity/permission differs')
        ids=dict(nwm=reg['policies']['version_matched_synthetic']['nwm_component'],glofas=reg['glofas_component'])
        forecasts={}
        for model,horizon,members,first,name in [('nwm',8,7,1,'inputs/nws_members.csv'),('glofas',28,51,0,'inputs/glofas_members.csv')]:
            ref=manifest['forecast_and_verification_inputs'][name]
            matrix=sources.rows(ref['path'],ref,date_key='target_date')
            need(list(matrix)==days(T+timedelta(days=1),T+timedelta(days=horizon)),'Forecast dates differ from exact horizon')
            keys=['member_%02d'%m for m in range(first,first+members)]
            need(all(set(r)==set(keys+['target_date']) for r in matrix.values()),'Forecast member schema differs')
            forecasts[model]={d:[number(r[k]) for k in keys] for d,r in matrix.items()}
            need(all(all(v is not None for v in row) for row in forecasts[model].values()),'Missing ensemble value')
        rows=[]
        for d in days(T-timedelta(days=30),T+timedelta(days=30)):
            row=dict(origin=origin,role=item['role'],date=d,usgs_pacific_cms=number(local.get(d,{}).get('discharge_cms')),
                usgs_pacific_qualifiers=local.get(d,{}).get('qualifiers',''),usgs_utc_cms=None,usgs_utc_status='not_retained',
                nwm_history_cms=None,nwm_history_kind='',nwm_history_source='',glofas_history_cms=None,glofas_history_source='')
            if d in utc:
                a,b=utc[d],policy[d]
                need(flag(a['numerically_complete'])==flag(b['numerically_complete']),'UTC numerical masks disagree')
                need(a['training_use_permitted']==b['training_use_permitted']=='False','Verification cannot become training permission')
                row['usgs_utc_status']='numerically_incomplete'
                if flag(a['numerically_complete']):
                    row['usgs_utc_status']='quality_excluded'
                    if flag(b['primary_eligible']):
                        row['usgs_utc_status']='primary_eligible';row['usgs_utc_cms']=number(a['discharge_cms'])
            elif d in early:
                a=early[d]
                need(flag(a['baseline_complete']) and flag(a['approved_only_candidate_complete']),'Early UTC reconstruction lacks approved numerical support')
                row['usgs_utc_status']='diagnostic_approved_extension';row['usgs_utc_cms']=number(a['mean_discharge_cms'])
            if d<origin:
                for model in ('nwm','glofas'):
                    h=histories[ids[model]].get(d)
                    need(h is not None,'Missing pre-cutoff product history')
                    row[model+'_history_cms']=number(h['value']);row[model+'_history_source']=h['source_id']
                    if model=='nwm':row['nwm_history_kind']='issued_forecast_fill' if h.get('issue_date') else 'retrospective'
            for model,count,first in [('nwm',7,1),('glofas',51,0)]:
                values=forecasts[model].get(d,[None]*count)
                for member,v in zip(range(first,first+count),values):row[model+'_member_%02d'%member]=v
            rows.append(row)
        need(len(rows)==61 and sum(r['nwm_history_cms'] is not None for r in rows)==30 and sum(r['glofas_history_cms'] is not None for r in rows)==30,'Exact ±30 calendar/history scope required')
        need(all(r['usgs_pacific_cms'] is not None for r in rows),'Published USGS context lacks a requested date')
        counts=Counter(r['usgs_utc_status'] for r in rows)
        summary=dict(origin=origin,role=item['role'],pdf_page=len(pages)+2,window_start=rows[0]['date'],window_end=rows[-1]['date'],
            usgs_pacific_days=61,usgs_utc_primary_days=counts['primary_eligible'],usgs_utc_extension_days=counts['diagnostic_approved_extension'],
            usgs_utc_missing_or_excluded_days=61-counts['primary_eligible']-counts['diagnostic_approved_extension'],
            nwm_history_days=30,glofas_history_days=30,nwm_forecast_days=8,nwm_members=7,glofas_forecast_days=28,glofas_members=51,
            nwm_issued_fill_history_days=sum(r['nwm_history_kind']=='issued_forecast_fill' for r in rows),
            nwm_history_component=ids['nwm'],glofas_history_component=ids['glofas'],source_eligibility='HELD',final_bundle_accepted=False)
        pages.append(dict(origin=origin,role=item['role'],rows=rows,forecasts=forecasts,history_components=ids,coverage=summary))
        coverage.append(summary);wide.extend(rows)
    unique={r['date']:r for r in wide}
    totals=dict(origins=51,pages=52,origin_day_rows=len(wide),unique_dates=len(unique),
        nwm_member_days=sum(len(p['forecasts']['nwm'])*7 for p in pages),glofas_member_days=sum(len(p['forecasts']['glofas'])*51 for p in pages),
        unique_utc_status_counts=dict(Counter(r['usgs_utc_status'] for r in unique.values())),
        history_rows_read_as_shared_components=True,individual_origin_history_files_opened=0)
    need(totals['nwm_member_days']==2856 and totals['glofas_member_days']==72828,'All-origin forecast coverage differs')
    return sources,pages,wide,coverage,totals


def render(output,pages,totals):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import matplotlib.dates as mdates
    from matplotlib.lines import Line2D
    from matplotlib.backends.backend_pdf import PdfPages
    import numpy as np
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':9,'pdf.fonttype':42,'axes.spines.top':False,'axes.spines.right':False})
    def transformed(values):return np.log1p(np.array([np.nan if v is None else v for v in values],dtype=float))
    with PdfPages(output,metadata=dict(Title='Hydrological input comparison: 51 cutoffs, log(1+Q)',Subject='Diagnostic retained observations, history and issued ensembles; source qualification pending')) as pdf:
        fig=plt.figure(figsize=(11.69,8.27));fig.text(.07,.92,'Hydrological inputs across 51 cutoffs',fontsize=23,weight='bold')
        fig.text(.07,.865,'USGS 11160500 • January 2021–December 2022 • log(1 + discharge)',fontsize=13,color='#374151')
        blocks=[('Scope',
            'One page per cutoff, with 30 dates before and 30 after, plus the cutoff date. NWM and GloFAS panels share a vertical scale within each page. All curves and ensemble members show log(1 + Q), where Q is physical discharge in m³/s. The ensemble mean is calculated on the physical scale and then transformed.'),
            ('Observations and daily dates',
            'The gray dashed curve is the published USGS daily mean for Pacific local days and supplies complete 61-date context. The black curve uses reconstructed UTC-day means under the primary quality rule. Open black circles extend UTC reconstruction to January 1–23, 2021 for inspection. Missing UTC integrals and excluded estimated values remain gaps; local and UTC curves are distinct daily quantities.'),
            ('Historical products and issued forecasts',
            'Historical product curves use their retained reported dates and stop at T−1. NWM historical issued-forecast fills are dashed, rather than labelled as retrospective simulations. Issued ensemble members use UTC daily labels: NWM has 7 members through T+8; GloFAS has 51 through T+28. Thin curves are members and thick curves are their physical-scale mean. No forecast is extended to fill the remaining display days.'),
            ('Source qualifications',
            'These are retained numerical candidates, before statistical correction. Complete input-bundle qualification remains pending. In particular, NWM forecasts are attributed to reach 17684066, while the published study-gauge crosswalk identifies 17682474; their correspondence is unresolved. GloFAS uses the fixed 37.05° N, 122.05° W cell, with documented drainage representativeness concerns. Historical daily UTC equivalence, numerical editions and publication at each cutoff remain separate questions.'),
            ('Coverage and use',
            'All 51 cutoffs have both ensemble matrices: 2,856 NWM and 72,828 GloFAS member-days. Both product histories supply the preceding 30 dates. Across 762 unique display dates, the UTC curve has 719 primary-quality dates plus 23 earlier diagnostic dates; ten dates are not retained, eight lack a complete UTC integral and two are excluded by quality. Observations include finalized outcomes on both sides of the cutoff and do not imply historical availability.')]
        y=.79
        for title,body in blocks:
            fig.text(.07,y,title,fontsize=11,weight='bold',color='#133e53');y-=.032
            lines=textwrap.wrap(body,133)
            fig.text(.07,y,'\n'.join(lines),fontsize=9.3,va='top',linespacing=1.35);y-=.022*len(lines)+.020
        fig.text(.07,.045,'Companion CSV files contain exact plotted physical values and per-cutoff coverage; the manifest binds their retained sources.',fontsize=8,color='#475569')
        pdf.savefig(fig);plt.close(fig)
        for page in pages:
            T=date.fromisoformat(page['origin']);rows=page['rows']
            x=[datetime.fromisoformat(r['date'])+timedelta(hours=12) for r in rows]
            cutoff=datetime.fromisoformat(page['origin'])+timedelta(hours=23,minutes=59)
            fig,axes=plt.subplots(2,1,figsize=(11.69,8.27),sharex=True,sharey=True)
            fig.subplots_adjust(left=.075,right=.975,top=.855,bottom=.205,hspace=.47)
            fig.suptitle('Cutoff '+page['origin']+'  ·  '+page['role'].capitalize(),x=.075,ha='left',y=.965,fontsize=18,weight='bold')
            fig.text(.075,.918,'USGS 11160500  |  30 days before / 30 days after  |  raw hydrological products',fontsize=10,color='#475569')
            shown=[r[k] for r in rows for k in ('usgs_pacific_cms','usgs_utc_cms','nwm_history_cms','glofas_history_cms') if r[k] is not None]
            shown.extend(v for model in page['forecasts'].values() for row in model.values() for v in row)
            ymax=max(math.log1p(v) for v in shown)*1.07;need(ymax>0,'Empty display scale')
            for ax,model,color,count,horizon in zip(axes,('nwm','glofas'),('#8b3e8f','#007f82'),(7,51),(8,28)):
                ax.axvspan(cutoff,x[-1]+timedelta(hours=12),color='#edf3f7',zorder=0)
                ax.axvline(cutoff,color='#64748b',linewidth=.9,linestyle='--')
                ax.plot(x,transformed([r['usgs_pacific_cms'] for r in rows]),color='#9298a1',linestyle='--',linewidth=1.1,zorder=3)
                ax.plot(x,transformed([r['usgs_utc_cms'] if r['usgs_utc_status']=='primary_eligible' else None for r in rows]),color='#111827',linewidth=1.55,zorder=6)
                ax.plot(x,transformed([r['usgs_utc_cms'] if r['usgs_utc_status']=='diagnostic_approved_extension' else None for r in rows]),color='#111827',linestyle='none',marker='o',markerfacecolor='white',markersize=3.4,zorder=6)
                if model=='nwm':
                    for kind,style in [('retrospective','-'),('issued_forecast_fill','--')]:
                        ax.plot(x,transformed([r['nwm_history_cms'] if r['nwm_history_kind']==kind else None for r in rows]),color=color,linestyle=style,linewidth=1.6,zorder=4)
                else:ax.plot(x,transformed([r['glofas_history_cms'] for r in rows]),color=color,linewidth=1.6,zorder=4)
                future=page['forecasts'][model];fx=[datetime.fromisoformat(d)+timedelta(hours=12) for d in future]
                matrix=np.array(list(future.values()))
                ax.plot(fx,np.log1p(matrix),color=color,alpha=.20,linewidth=.55,zorder=2)
                ax.plot(fx,np.log1p(np.mean(matrix,axis=1)),color=color,linewidth=2.2,zorder=5)
                ax.set_ylim(0,ymax);ax.set_xlim(x[0]-timedelta(hours=12),x[-1]+timedelta(hours=12))
                ax.set_ylabel('log(1 + Q)\nQ in m³/s',fontsize=9)
                ax.grid(axis='y',color='#dce1e5',linewidth=.6);ax.tick_params(labelbottom=True)
                ax.xaxis.set_major_locator(mdates.WeekdayLocator(byweekday=mdates.MO,interval=1));ax.xaxis.set_major_formatter(mdates.DateFormatter('%d %b'))
                ax.set_title(model.upper()+'  ·  '+str(count)+' members  ·  '+str(horizon)+' forecast days',loc='left',fontsize=11,weight='bold',pad=8)
                note='Forecast reach 17684066; study-gauge correspondence unresolved' if model=='nwm' else 'Fixed cell 37.05° N, 122.05° W; representativeness qualification retained'
                ax.text(1,1.04,note,transform=ax.transAxes,ha='right',fontsize=7.5,color='#5b6472')
                ax.text(cutoff+timedelta(hours=8),ymax*.96,'T 23:59 UTC',fontsize=7.5,color='#64748b',va='top')
            legend=[Line2D([],[],color='#9298a1',ls='--',lw=1.1,label='USGS published local-day mean'),Line2D([],[],color='#111827',lw=1.55,label='USGS UTC mean: primary quality'),
                Line2D([],[],color='#111827',ls='none',marker='o',mfc='white',ms=4,label='Earlier UTC reconstruction'),Line2D([],[],color='#666',lw=1.6,label='Product retrospective history'),
                Line2D([],[],color='#666',ls='--',lw=1.6,label='Historical issued-forecast fill'),Line2D([],[],color='#666',alpha=.4,lw=.6,label='Issued ensemble members'),Line2D([],[],color='#666',lw=2.2,label='Issued ensemble mean')]
            fig.legend(handles=legend,loc='lower center',bbox_to_anchor=(.52,.075),ncol=4,frameon=False,fontsize=8,handlelength=2.6,columnspacing=1.6)
            c=page['coverage'];fig.text(.075,.049,f"UTC observations in this window: {c['usgs_utc_primary_days']} primary + {c['usgs_utc_extension_days']} earlier reconstruction; {c['usgs_utc_missing_or_excluded_days']} missing/excluded. Histories use reported dates and stop at T−1.",fontsize=7.6,color='#475569')
            fig.text(.075,.025,'Diagnostic candidates • source qualification pending • all displayed values transformed with log(1 + Q)',fontsize=7.8,color='#475569')
            fig.text(.975,.025,str(c['pdf_page'])+' / 52',ha='right',fontsize=8,color='#475569')
            pdf.savefig(fig);plt.close(fig)


def write_csv(path,rows):
    with path.open('x',newline='') as handle:
        writer=csv.DictWriter(handle,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repository-root',type=Path,default=Path(__file__).resolve().parents[1])
    p.add_argument('--runtime-root',type=Path,default=BASE);p.add_argument('--output-dir',type=Path,required=True)
    args=p.parse_args();output=args.output_dir.absolute()
    need(not output.exists() and output.parent.is_dir() and not output.is_symlink(),'Fresh output with existing parent required')
    sources,pages,wide,coverage,totals=assemble(args.repository_root,args.runtime_root)
    output.mkdir(mode=0o700)
    write_csv(output/'plotted_physical_values.csv',wide);write_csv(output/'coverage_by_cutoff.csv',coverage)
    with tempfile.TemporaryDirectory(prefix='hydro_pdf_fonts_') as scratch:
        os.environ['MPLCONFIGDIR']=scratch;render(output/PDF_NAME,pages,totals)
    import matplotlib,numpy
    report=dict(kind='hydrological_51_cutoff_log1p_diagnostic_review_v1',recorded_utc=datetime.now(timezone.utc).isoformat(),
        status='DIAGNOSTIC_RENDER_COMPLETE_SOURCE_QUALIFICATION_PENDING',summary=totals,
        display_transform='natural_log(1 + physical_discharge_m3_per_second)',ensemble_mean='physical_arithmetic_mean_then_log1p',
        history_window='T-30 through T-1, inclusive',observation_window='T-30 through T+30, inclusive',
        future_support=dict(nwm=dict(days=8,members=7),glofas=dict(days=28,members=51)),
        original_publication_availability_established=False,accepted_common_input_bundles=0,
        source_adopted=False,model_fits_started=0,network_requests=0,article_changed=False,
        source_content_bytes_read=sources.read_bytes,sources=list(sources.refs.values()),renderer=identity(__file__),
        libraries=dict(matplotlib=matplotlib.__version__,numpy=numpy.__version__),
        outputs=[identity(output/name) for name in (PDF_NAME,'plotted_physical_values.csv','coverage_by_cutoff.csv')])
    raw=(json.dumps(report,indent=2,sort_keys=True,allow_nan=False)+'\n').encode()
    need(len(raw)<=256*1024,'Bounded provenance report required')
    with (output/'manifest.json').open('xb') as handle:handle.write(raw)
    need(sum(p.stat().st_size for p in output.iterdir())<=MAX_OUTPUT,'Diagnostic retained-output cap exceeded')
    print(json.dumps(dict(status=report['status'],output=str(output),summary=totals,retained_bytes=sum(p.stat().st_size for p in output.iterdir())),sort_keys=True))


if __name__=='__main__':main()
