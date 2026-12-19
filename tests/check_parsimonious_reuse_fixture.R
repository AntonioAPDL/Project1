# Changed multi-registry saved readback only; original forecasts stay untouched.
a<-commandArgs(TRUE);stopifnot(length(a)==2L)
repo<-normalizePath(a[1],mustWork=TRUE);out<-a[2];dir.create(out)
source(file.path(repo,'R/calibration/first_gaussian_job.R'))
prep<-fg_read('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/parsimonious_followup_20261219_r01/proposal.json')
original<-fg_read(fg_checked(prep$source_batch))
registry<-file.path(dirname(original$source_registry$path),'forecast_registry.rds')
index<-readRDS(registry);candidates<-c('N-M-T1-P0-L97','N-M-T1-PAI-L99','N-M-T1-PI-L99')
selected<-which(index$candidate%in%candidates)
small<-file.path(out,'registry42.rds');other<-setdiff(seq_len(nrow(index)),selected)
saveRDS(index[c(selected,head(other,42L-length(selected))),],small)
jobs<-lapply(selected,function(i) {
 row<-as.list(index[i,setdiff(names(index),'numerical_review_ref')]);d<-dirname(dirname(row$record_dir))
 list(case_id=paste(row$candidate,row$origin,sep='-'),candidate=row$candidate,origin=row$origin,
  action='reuse_completed',saved=row,forecast=fg_ref(file.path(row$record_dir,'forecast.rds')),
  review=fg_ref(file.path(d,'results/review.json')),receipt=fg_ref(file.path(d,'execution_receipt.json')),
  preflight=fg_ref(file.path(d,'preflight.json')),
  registry=fg_ref(if(row$candidate=='N-M-T1-PI-L99')registry else small))
})
fg_json(list(jobs=jobs,origins=as.list(unique(index$origin[selected])),total_count=18L,
 reused_count=18L,new_count=0L),file.path(out,'proposal.json'))
fg_json(list(cases=list()),file.path(out,'manifest.json'))
fg_json(list(phase='COMPLETE_QUALIFIED_UNSCORED'),file.path(out,'execution_receipt.json'))
plan<-list(batch_manifest=fg_ref(file.path(out,'manifest.json')),proposal=fg_ref(file.path(out,'proposal.json')),
 output=file.path(out,'closed'),code=list(fg_ref(file.path(repo,'scripts/close_parsimonious_followup.R'))))
fg_json(plan,file.path(out,'plan.json'))
status<-system2('Rscript',c('--vanilla',shQuote(file.path(repo,'scripts/close_parsimonious_followup.R')),
 shQuote(repo),shQuote(file.path(out,'plan.json'))),stdout=file.path(out,'closeout.log'),stderr=file.path(out,'closeout.log'))
if(status!=0L)stop(paste(readLines(file.path(out,'closeout.log')),collapse='\n'))
r<-fg_read(file.path(out,'closed/report.json'))
stopifnot(r$qualified_cases==18L,r$new_fits_started==0L,!r$verification_outcomes_read)
# The original two-candidate closer must preserve the same historical identity.
proposal<-fg_read(file.path(out,'proposal.json'));proposal$source_registry_rds<-fg_ref(registry)
fg_json(proposal,file.path(out,'proposal_old.json'))
oldplan<-plan;oldplan$proposal<-fg_ref(file.path(out,'proposal_old.json'));oldplan$output<-file.path(out,'old_closed')
oldplan$code<-list(fg_ref(file.path(repo,'scripts/close_calibration_completion.R')))
fg_json(oldplan,file.path(out,'old_plan.json'))
status<-system2('Rscript',c('--vanilla',shQuote(file.path(repo,'scripts/close_calibration_completion.R')),
 shQuote(repo),shQuote(file.path(out,'old_plan.json'))),stdout=file.path(out,'old.log'),stderr=file.path(out,'old.log'))
if(status!=0L)stop(paste(readLines(file.path(out,'old.log')),collapse='\n'))
stopifnot(identical(readRDS(file.path(out,'closed/forecast_registry.rds'))$run_id,
 readRDS(file.path(out,'old_closed/forecast_registry.rds'))$run_id))
# Incorrect run IDs still fail; compatibility does not relax record identity.
bad<-proposal;bad$jobs[[1]]$saved$run_id<-'wrong_identity'
fg_json(bad,file.path(out,'bad_proposal.json'));badplan<-plan
badplan$proposal<-fg_ref(file.path(out,'bad_proposal.json'));badplan$output<-file.path(out,'bad_closed')
fg_json(badplan,file.path(out,'bad_plan.json'))
status<-suppressWarnings(system2('Rscript',c('--vanilla',shQuote(file.path(repo,'scripts/close_parsimonious_followup.R')),
 shQuote(repo),shQuote(file.path(out,'bad_plan.json'))),stdout=file.path(out,'bad.log'),stderr=file.path(out,'bad.log')))
stopifnot(status!=0L,any(grepl('Unexpected compact run_id',readLines(file.path(out,'bad.log')))))
cat('PASS_18_SAVED_REUSE_READBACKS_BOTH_CLOSERS_BAD_ID_REJECTED_ZERO_FITS\n')
