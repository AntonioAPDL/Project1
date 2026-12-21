a<-commandArgs(TRUE);repo<-a[1];out<-a[2]
source(file.path(repo,'R/calibration/compact_outputs.R'))
rj<-function(p)jsonlite::read_json(p,simplifyVector=FALSE)
check<-function(x)cco_check_refs(list(x),'baseline source')[[1]]$path
score<-a[3];plan<-rj(file.path(score,'plan.json'));report<-rj(file.path(score,'results/report.json'))
stopifnot(report$cases_scored==63L,!report$future_assessment_outcomes_used)
receipt<-list(report=cco_file_ref(file.path(score,'results/report.json')))
release<-rj(check(plan$source_release))
base<-rj(check(release$bindings$base_numerical_release));selected<-rj(check(release$bindings$glofas_selected_arrays))
observations<-rj(file.path(score,'observations.json'))
persistence<-read.csv(file.path(out,'persistence_values.csv'),stringsAsFactors=FALSE)
# Check historical gauge provenance; the producer streams only the required prefix.
check(plan$gauge)
old_baseline<-rj('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/raw_baseline_comparison_20261219_r01/comparison_manifest.json');check(old_baseline$gauge)
per_origin<-list();details<-list();source_refs<-list()
for(origin in unlist(plan$origins)) {
 obs<-read.csv(check(observations[[origin]]),stringsAsFactors=FALSE,colClasses=c(exclusion_reason='character'))
 stopifnot(identical(obs$target_date,as.character(as.Date(origin)+1:28)))
 gf<-Filter(function(x)identical(x$origin,origin),selected$forecasts);stopifnot(length(gf)==1L)
 refs<-list(raw_NWM=base$origins[[origin]]$hydrological_sources$nwm$forecast,raw_GloFAS=gf[[1]]$output)
 for(method in c(names(refs),'persistence')) {
  if(method=='persistence') {
   p<-persistence[persistence$origin==origin,];stopifnot(nrow(p)==1L,p$last_observed_date<origin)
   h<-28L;q<-matrix(p$persistence_raw,7L,28L)
  } else {
   d<-read.csv(check(refs[[method]]),stringsAsFactors=FALSE)
   h<-if(method=='raw_NWM')8L else 28L
   stopifnot(identical(d$target_date,obs$target_date[1:h]))
   members<-as.matrix(d[setdiff(names(d),'target_date')]);stopifnot(all(is.finite(members)),all(members>=0),ncol(members)==if(method=='raw_NWM')7L else 51L)
   q<-apply(members,1,quantile,probs=cco_probabilities,type=7,names=FALSE)
  }
  ids<-which(obs$eligible[1:h]);y<-obs$observed_raw[ids]
  v<-cco_wis(q[,ids,drop=FALSE],y)
  if(method=='persistence')stopifnot(isTRUE(all.equal(v,abs(y-p$persistence_raw),tolerance=1e-12)))
  short<-mean(v[ids<=8]);long<-if(h==28L)mean(v[ids>8])else NA_real_
  objective<-if(h==28L).5*(short+long)else NA_real_
  per_origin[[length(per_origin)+1L]]<-data.frame(method=method,origin=origin,short_WIS=short,long_WIS=long,objective=objective)
  details[[length(details)+1L]]<-data.frame(method=method,origin=origin,lead=ids,target_date=obs$target_date[ids],wis_raw=v)
 }
 source_refs[[length(source_refs)+1L]]<-list(origin=origin,observations=observations[[origin]],products=refs)
}
model<-read.csv(file.path(score,'results/paired_origin_scores.csv'),stringsAsFactors=FALSE)
model<-data.frame(method=model$candidate,origin=model$origin,short_WIS=model$short_WIS,long_WIS=model$long_WIS,objective=model$objective)
all<-rbind(model,do.call(rbind,per_origin));summary<-do.call(rbind,lapply(unique(all$method),function(m) {
 x<-all[all$method==m,];stopifnot(nrow(x)==21L)
 data.frame(method=m,origins=nrow(x),days_1_8_WIS=mean(x$short_WIS),days_9_28_WIS=mean(x$long_WIS),balanced_28_day_WIS=mean(x$objective))
}))
winner<-summary[summary$method==report$primary_winner,]
skill<-do.call(rbind,lapply(c('raw_NWM','raw_GloFAS','persistence'),function(m) {
 b<-summary[summary$method==m,]
 x<-all[all$method==report$primary_winner,];y<-all[all$method==m,];y<-y[match(x$origin,y$origin),]
 data.frame(baseline=m,winner_gain_pct_days_1_8=100*(1-winner$days_1_8_WIS/b$days_1_8_WIS),
  winner_origins_improved_days_1_8=sum(x$short_WIS<y$short_WIS),
  winner_gain_pct_balanced_28=100*(1-winner$balanced_28_day_WIS/b$balanced_28_day_WIS),
  winner_origins_improved_28=if(m=='raw_NWM')NA_integer_ else sum(x$objective<y$objective))
}))
write.csv(summary,file.path(out,'summary.csv'),row.names=FALSE)
write.csv(skill,file.path(out,'winner_skill.csv'),row.names=FALSE)
write.csv(all,file.path(out,'per_origin.csv'),row.names=FALSE)
write.csv(do.call(rbind,details),file.path(out,'baseline_per_target.csv'),row.names=FALSE)
jsonlite::write_json(list(kind='raw_baseline_saved_calibration_comparison_v1',origins=plan$origins,
 source_scoring_plan=report$protocol,source_report=receipt$report,source_release=plan$source_release,
 verification_release=plan$verification_release,historical_persistence_gauge=old_baseline$gauge,persistence_source=cco_file_ref(file.path(out,'persistence_values.csv')),
 gauge=plan$gauge,sources=source_refs,metric='seven_final_quantile_WIS_raw_discharge',
 quantile_type=7,probabilities=as.list(cco_probabilities),short_window='days_1_8_equal_origin',
 long_window='days_9_28_equal_origin',balanced_objective='half_short_half_long_then_equal_origins',
 persistence='Point mass at most recent eligible gauge observation strictly before issue date',
 raw_ensemble_interpretation='as-issued empirical seven-quantile forecasts, no member-count adjustment',
 calibration_only=TRUE,assessment_outcomes_used=FALSE,model_fits_started=0L,forecasts_changed=FALSE,
 selection_rule_changed=FALSE,EMOS_included=FALSE,seasonal_climatology_included=FALSE),
 file.path(out,'comparison_manifest.json'),auto_unbox=TRUE,pretty=TRUE,digits=NA)
print(summary);print(skill)
