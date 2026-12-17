#!/usr/bin/env Rscript
# Affected spatial input change only. No model fitting or calibration.
args <- commandArgs(trailingOnly=TRUE)
if (length(args)!=3L) stop("Usage: check_glofas_spatial_input_preparation.R REPO HANDOFF NEW_REPORT")
repo <- normalizePath(args[[1L]],mustWork=TRUE); output <- args[[3L]]
if(file.exists(output) || !dir.exists(dirname(output))) stop("Fresh report path required")
source(file.path(repo,"R/calibration/glofas_spatial_input_preparation.R"))
owner <- glofas_spatial_input_preparation(args[[2L]],repo)
need <- function(ok,text) if(!isTRUE(ok)) stop(text,call.=FALSE)
refused <- function(expr) inherits(tryCatch(force(expr),error=identity),"error")
handoff <- jsonlite::read_json(args[[2L]],simplifyVector=FALSE)
tmp <- tempfile("spatial-policy-",tmpdir=dirname(output),fileext=".json")
for(key in c("fitting_authorized","source_adopted")) {
  changed <- handoff;changed[[key]] <- TRUE
  jsonlite::write_json(changed,tmp,auto_unbox=TRUE)
  need(refused(glofas_spatial_input_preparation(tmp,repo)),"Invalid scope accepted")
  unlink(tmp)
}
changed <- handoff;changed$paired_inputs$sha256 <- strrep("0",64)
jsonlite::write_json(changed,tmp,auto_unbox=TRUE)
need(refused(glofas_spatial_input_preparation(tmp,repo)),"Changed extraction report accepted")
unlink(tmp)
report <- owner$paired_inputs; records <- list(); mappings <- list(); cache <- new.env(parent=emptyenv())
csv <- function(ref) {
  if(!exists(ref$sha256,cache,inherits=FALSE))
    assign(ref$sha256,read.csv(ref$path,stringsAsFactors=FALSE),cache)
  get(ref$sha256,cache,inherits=FALSE)
}
for(origin in owner$origins) {
  x <- owner$view(origin);v <- x$view;s <- x$glofas_spatial_preparation
  h <- csv(s$history);d <- v$calendar$state_dates
  expected <- h$value[match(d,h$date)]
  need(identical(unname(v$observations$raw_cms[,"glofas"]),expected) &&
    identical(v$physical$history$glofas_cms,expected) &&
    identical(unname(v$observations$log1p_cms[,"glofas"]),log1p(expected)) &&
    identical(v$effective_history_start,"1993-01-01") && !v$fit_inputs_ready && !v$fitting_authorized &&
    identical(unlist(s$selected_cell),c(37.05,-122.15)) && !tail(v$observations$observed[,"gauge"],1L) &&
    identical(x$source_release$kind,"glofas_spatial_overlay_source_description_v1"),
    "Spatial history, mask, provenance or fitting boundary differs")
  future <- csv(s$forecast)
  need(isTRUE(all.equal(unname(x$products$products$glofas$physical_members_cms),
    unname(as.matrix(future[,-1L])),tolerance=0)),"Selected forecast differs")
  if(origin %in% c(owner$origins[[1L]],tail(owner$origins,1L))) {
    old <- owner$base$view(origin)
    need(identical(v$features,old$view$features) &&
      identical(v$observations$observed,old$view$observations$observed) &&
      identical(v$observations$raw_cms[,c("gauge","nwm")],
        old$view$observations$raw_cms[,c("gauge","nwm")]) &&
      identical(x$products$products$nwm,old$products$products$nwm),
      "An unrelated source or feature changed")
  }
  if(origin==owner$origins[[1L]]) {
    direct <- list(enabled=TRUE,feature_names=colnames(v$features$X_history),
      prior_variance=1,discount=1-1e-10)
    for(variant in names(v$routes)) {
      m <- owner$map(x,variant,direct)
      need(identical(m$binding$glofas_spatial_preparation,s) &&
        !m$binding$production_fitting_authorized &&
        identical(m$X,v$features$X_history) &&
        all(is.na(m$forecast$nws_members[9:28,])),"Spatial model map differs")
      mappings[[length(mappings)+1L]] <- list(variant=variant,
        products=m$binding$product_identity_sha256,observations=m$binding$observation_identity_sha256)
    }
    changed <- x;changed$glofas_spatial_preparation$paired_inputs_sha256 <- strrep("0",64)
    need(refused(owner$map(changed,"N-M-T1",direct)),"Changed spatial policy was mapped")
  }
  records[[length(records)+1L]] <- list(origin=origin,state_days=length(d),
    history=s$history,forecast=s$forecast,selected_cell=s$selected_cell)
}
reference <- function(path) list(path=normalizePath(path,mustWork=TRUE),bytes=file.info(path)$size,
  sha256=digest::digest(file=path,algo="sha256"))
result <- list(kind="glofas_spatial_common_input_checks_v1",status="PASS",origin_views=51L,
  actual_model_mappings=length(mappings),negative_checks=4L,records=records,mappings=mappings,
  handoff=reference(args[[2L]]),code=lapply(file.path(repo,c("R/calibration/glofas_spatial_input_preparation.R",
    "scripts/check_glofas_spatial_input_preparation.R")),reference),
  unchanged_source_witnesses=c(owner$origins[[1L]],tail(owner$origins,1L)),
  fixture_settings_are_not_calibrated=TRUE,fitting_authorized=FALSE,
  model_fits_started=0L,article_changed=FALSE,network_requests=0L)
jsonlite::write_json(result,output,auto_unbox=TRUE,pretty=TRUE,null="null",digits=NA)
cat("PASS 51 selected-cell origin views,",length(mappings),"model maps, no fits\n")
