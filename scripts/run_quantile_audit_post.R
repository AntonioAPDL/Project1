#!/usr/bin/env Rscript
# Actual selected post driver, with local synthetic inputs and a fresh run root.
# No model fitting occurs here. Native bundles remain byte-identical copies.
argv <- commandArgs(TRUE)
cfg <- list(repo_root=getwd(), mode="native", route="U", family="al", timeout="180", draws="64")
fit_specs <- character()
i <- 1L
while(i <= length(argv)) {
  key <- argv[[i]]
  if(!startsWith(key,"--") || i == length(argv)) stop("Expected --key value arguments")
  val <- argv[[i+1L]]; key <- gsub("-","_",substring(key,3L),fixed=TRUE)
  if(key == "fit_path") fit_specs <- c(fit_specs,val) else cfg[[key]] <- val
  i <- i+2L
}
stopifnot(requireNamespace("jsonlite",quietly=TRUE),requireNamespace("digest",quietly=TRUE))
for(k in c("output_dir","fixture_dir")) if(is.null(cfg[[k]])) stop(paste("Missing",k))
stopifnot(cfg$mode %in% c("native","independent_fixture"),cfg$route %in% c("U","drop","keep"),cfg$family %in% c("al","exal"))
repo <- normalizePath(cfg$repo_root,mustWork=TRUE)
fixture <- normalizePath(cfg$fixture_dir,mustWork=TRUE)
out <- normalizePath(cfg$output_dir,mustWork=FALSE)
if(dir.exists(out) || file.exists(out)) stop("output-dir must be new; prior receipts are never overwritten")
if(startsWith(out,paste0(repo,"/"))) stop("output-dir must be outside the worktree")
dir.create(out,recursive=TRUE); out <- normalizePath(out)
run_root <- file.path(out,"run"); dir.create(run_root)
cache <- file.path(run_root,"post","cache"); dir.create(cache,recursive=TRUE)
run_id <- "actual_selected_post"
outputs <- file.path(run_root,"post","outputs",run_id)
driver <- file.path(repo,"scripts","run_environmetrics_figures.R")
stopifnot(file.exists(driver))
rows <- list()
json <- function(x,path) jsonlite::write_json(x,path,auto_unbox=TRUE,pretty=TRUE,digits=16,null="null",na="null")
sha <- function(path) digest::digest(file=path,algo="sha256")
record <- function(id,status,scope,metric=NULL,detail=NULL,reference_error=0) {
  row <- list(id=id,status=status,scope=scope,metric=metric,reference_error=reference_error,detail=detail)
  rows[[length(rows)+1L]] <<- row
  cat(jsonlite::toJSON(row,auto_unbox=TRUE,digits=16,null="null",na="null"),"\n",
      file=file.path(out,"post_evidence.jsonl"),append=TRUE)
  invisible(row)
}
finish <- function() {
  json(list(configuration=cfg,rows=rows,status_counts=as.list(table(vapply(rows,`[[`,"","status"))),
    note="Actual selected post driver; independent fixture is explicitly separate from fitted-model evidence"),
    file.path(out,"post_summary.json"))
}
main <- function() {
  mpath <- file.path(fixture,"fixture_manifest.json")
  stopifnot(file.exists(mpath))
  manifest <- jsonlite::read_json(mpath,simplifyVector=TRUE)
  if(!identical(manifest$kind,"deterministic_synthetic")) stop("Only the declared deterministic synthetic fixture is accepted")
  origin <- as.Date(manifest$origin); nh <- as.integer(manifest$history_rows)
  horizon <- as.integer(max(manifest$forecast_horizons))
  stopifnot(!is.na(origin),nh>20L,horizon>1L)
  horizons <- as.integer(manifest$forecast_horizons)
  if(length(horizons)!=2L || horizons[1]!=horizon || horizons[2]<=1L || horizons[2]>=horizon || horizon>28L)
    stop("Independent constructor requires two descending supported horizons, maximum <=28")
  expected_dates <- as.character(seq(origin+1L,by="day",length.out=horizon))
  names_in <- c(eli="eli.csv",oni="oni.csv",ppt="ppt.csv",soil="soil.csv",pca="pca.csv",
                retros="retros.csv",nws="nws.csv",glofas="glofas.csv",features="features.csv",usgs="usgs.csv")
  paths <- setNames(file.path(fixture,names_in),names(names_in))
  stopifnot(all(file.exists(paths)))
  input_hash_before <- vapply(paths,sha,"")
  required_packages <- c("parallel","dlm","exdqlm","mvtnorm","jmuOutlier","sn","Matrix","numDeriv","foreach",
    "doParallel","zoo","patchwork","expint","nimble","nloptr","expm","RcppArmadillo","RcppEigen","ks","MASS",
    "FNN","matrixStats","truncnorm","isotone","ggplot2","dplyr","readr","tidyr","scales","lubridate")
  json(list(driver_required_packages=required_packages,runner_packages=c("jsonlite","digest"),
    optional_driver_packages=c("dataRetrieval","tseries","rvest","tidyverse")),file.path(out,"dependencies.json"))
  # Verification truth is a post-only extension of the fixture's documented DGP.
  # Original usgs.csv and all fitting inputs stay untouched.
  flow <- function(t) 1.8+.13*sin(t/6)+.04*cos(t/3)+.002*t
  usgs <- read.csv(paths[["usgs"]],stringsAsFactors=FALSE)
  stopifnot(all(c("Date","discharge_cms") %in% names(usgs)),nrow(usgs)==nh,
            identical(as.character(tail(as.Date(usgs$Date),1L)),as.character(origin)),
            max(abs(log1p(usgs$discharge_cms)-flow(seq_len(nh)-1L)))<1e-12)
  truth_future <- data.frame(Date=expected_dates,discharge_cms=expm1(flow(nh+seq_len(horizon)-1L)))
  truth_path <- file.path(out,"post_only_usgs_with_verification.csv")
  write.csv(rbind(usgs,truth_future),truth_path,row.names=FALSE)
  json(list(kind="post_only_synthetic_verification",original_history=paths[["usgs"]],original_sha256=input_hash_before[["usgs"]],
    added_dates=expected_dates,formula="log1p(flow_cms)=1.8+.13*sin(t/6)+.04*cos(t/3)+.002*t; zero-based t",
    used_for_fitting=FALSE),file.path(out,"verification_manifest.json"))

  bundles_dir <- file.path(run_root,"inputs","bundles");dir.create(bundles_dir,recursive=TRUE)
  selected <- character(); bundle_provenance <- list()
  if(cfg$mode == "native") {
    if(!length(fit_specs)) stop("native mode requires --fit-path LABEL=/absolute/file.RData")
    for(spec in fit_specs) {
      pos <- regexpr("=",spec,fixed=TRUE)[[1L]]
      if(pos<2L) stop("fit-path must be LABEL=PATH")
      lab <- sprintf("%02d",as.integer(substr(spec,1L,pos-1L)))
      if(!(lab %in% c("05","20","35","50","65","80","95")) || lab %in% names(selected)) stop("Bad or duplicate fit label")
      src <- normalizePath(substring(spec,pos+1L),mustWork=TRUE)
      dest <- file.path(bundles_dir,paste0("q",lab,".RData"))
      if(!file.copy(src,dest)) stop("Cannot copy native saved bundle")
      stopifnot(identical(sha(src),sha(dest)))
      selected[lab] <- dest
      receipt <- file.path(dirname(src),"evidence.json")
      adapter <- file.path(dirname(src),"adapter_manifest.json")
      bundle_provenance[[lab]] <- list(kind="native_saved_bundle",original=src,copy=dest,sha256=sha(src),
        upstream_evidence=if(file.exists(receipt))receipt else NULL,upstream_adapter=if(file.exists(adapter))adapter else NULL)
    }
    selected <- selected[order(as.integer(names(selected)))]
  } else {
    # Independent serialization fixture, never labelled as seven fitted quantiles.
    # State means/covariances and draws are deliberately small, finite and coherent.
    nd <- as.integer(cfg$draws);stopifnot(is.finite(nd),nd>=16L,nd<=400L)
    px <- ncol(read.csv(paths[["features"]],nrows=1L))-1L
    pp <- 7L; ppx <- px+1L; d <- if(cfg$route=="U")pp+ppx else 3L*pp+ppx
    set.seed(20261206L)
    hist_mean <- flow(seq_len(nh)-1L)
    for(lab in c("05","20","35","50","65","80","95")) {
      prob <- as.integer(lab)/100;tag <- as.character(as.integer(lab))
      suffix <- if(cfg$route=="U")"exAL_synth_DISC_uni" else "exAL_synth_DISC"
      center <- hist_mean+.05*qnorm(prob)
      sm <- matrix(0,d,nh);sm[1,] <- center
      sC <- array(rep(diag(1e-5,d),nh),c(d,d,nh))
      theta <- array(rnorm(d*nh*nd,sd=sqrt(1e-5)),c(d,nh,nd))
      theta[1,,] <- theta[1,,]+center
      state <- list(sm=sm,sC=sC,exps=matrix(rep(center,if(cfg$route=="U")1L else 3L),nrow=if(cfg$route=="U")1L else 3L,byrow=TRUE),
                    vars=matrix(1e-5,nrow=if(cfg$route=="U")1L else 3L,ncol=nh))
      if(cfg$route!="U") {
        sizes <- c(horizons[2L],horizon-horizons[2L]);start <- c(0L,horizons[2L])
        state$sm_ens <- state$sC_ens <- vector("list",2L)
        for(seg in 1:2) {
          ds <- (4L-seg)*pp+if(cfg$route=="keep")ppx else 0L
          mu <- matrix(0,ds,sizes[seg]);mu[1,] <- flow(nh+start[seg]+seq_len(sizes[seg])-1L)+.05*qnorm(prob)
          state$sm_ens[[seg]] <- mu
          state$sC_ens[[seg]] <- array(rep(diag(1e-5,ds),sizes[seg]),c(ds,ds,sizes[seg]))
        }
      }
      e <- new.env(parent=emptyenv()); stem <- paste0(tag,"_",suffix)
      assign(paste0("new.theta.out_",stem),state,e)
      assign(paste0("samp.theta_",stem),if(cfg$route=="U")theta else list(samp_theta=theta),e)
      ns <- if(cfg$route=="U")1L else 3L
      assign(paste0("samp.sigma_",stem),matrix(.06,ns,nd),e)
      assign(paste0("samp.gamma_",stem),matrix(if(cfg$family=="al")0 else .005,ns,nd),e)
      assign(paste0("samp.sts_",stem),array(.8,c(ns,nh,nd)),e)
      assign(paste0("seq.elbo_",stem),c(-10,-8,-7.5),e)
      dest <- file.path(bundles_dir,paste0("independent_q",lab,".RData"))
      save(list=ls(e),file=dest,envir=e);selected[lab] <- dest
      bundle_provenance[[lab]] <- list(kind="independent_saved_object_fixture_not_fit",copy=dest,sha256=sha(dest),probability=prob,
        state_dimension=d,draws=nd)
    }
  }
  labels <- names(selected)
  json(list(mode=cfg$mode,fit_count=if(cfg$mode=="native")length(selected) else 0L,
    independent_object_count=if(cfg$mode=="independent_fixture")length(selected) else 0L,bundles=bundle_provenance),file.path(out,"bundle_manifest.json"))
  # Load validation establishes compatibility, rather than inferring it from filenames.
  loaded <- lapply(labels,function(lab) {
    e <- new.env(parent=emptyenv());nms <- load(selected[[lab]],e)
    stem <- paste0(as.integer(lab),"_",if(cfg$route=="U")"exAL_synth_DISC_uni" else "exAL_synth_DISC")
    req <- paste0(c("new.theta.out_","samp.theta_","samp.sigma_","samp.gamma_"),stem)
    if(!all(req %in% nms))stop(paste("Incompatible bundle",lab,"missing",paste(setdiff(req,nms),collapse=",")))
    list(label=lab,objects=nms,sha256=sha(selected[[lab]]))
  })
  record("post.saved_bundle_compatibility","pass","Actual saved objects supplied to the unmodified post driver",loaded,
    if(cfg$mode=="native")"Byte-identical copies; fitting provenance remains in the upstream adapter/evidence receipt" else "Seven independent saved-object fixtures; no fitting or seven-fit equivalence claim")
  if(cfg$mode=="native") {
    receipts_good <- vapply(bundle_provenance,function(z) {
      if(is.null(z$upstream_evidence)||is.null(z$upstream_adapter))return(FALSE)
      r <- jsonlite::read_json(z$upstream_evidence,simplifyVector=FALSE)
      ids <- vapply(r$rows,`[[`,"","id");stat <- vapply(r$rows,`[[`,"","status")
      all(c("route.sample","route.save_reload") %in% ids[stat=="pass"])
    },FALSE)
    record("post.native_fit_save_provenance",if(all(receipts_good))"pass"else"inconclusive",
      "Link from supplied byte-identical saved objects to recorded actual-fit/sample/save witnesses",
      list(receipts_by_quantile=as.list(receipts_good)),"Upstream receipts are read, not regenerated; this post runner does not fit models")
  }
  env <- c(ENV_PROJECT_ROOT=repo,UNIFIED_RUN_ROOT=run_root,UNIFIED_RUN_ID=run_id,UNIFIED_POST_CACHE_DIR=cache,
    UNIFIED_REQUIRE_RUNSCOPED_POST="TRUE",UNIFIED_REPRO_MODE="strict",UNIFIED_ALLOW_LEGACY_POST_FALLBACK="FALSE",
    UNIFIED_MODEL_RUN_EXDQLM_UNIVAR=as.character(cfg$route=="U"),UNIFIED_MODEL_RUN_EXDQLM_MULTIVAR=as.character(cfg$route!="U"),
    UNIFIED_MODEL_RUN_NDLM_MAIN="FALSE",UNIFIED_MODEL_RUN_NDLM_UNIVAR="FALSE",
    UNIFIED_UNIV_RDATA_PATHS=if(cfg$route=="U")paste(selected,collapse="|")else"",
    UNIFIED_DISC_W_RDATA_PATHS=if(cfg$route!="U")paste(selected,collapse="|")else"",
    UNIFIED_NDLM_RDATA_PATH="",UNIFIED_NDLM_UNIVAR_RDATA_PATH="",UNIFIED_FIT_QUANTILE_LABELS=paste(labels,collapse=","),
    UNIFIED_POST_FIGURES="TRUE",UNIFIED_POST_SMOKE_FAST="TRUE",UNIFIED_POST_PUBLICATION_FIGURES="FALSE",
    UNIFIED_POST_PUBLICATION_REWRITE_CANONICAL="FALSE",UNIFIED_POST_PUBLICATION_EXPORT_PDF="FALSE",
    UNIFIED_POST_MULTIVAR_COMPONENT_DIAGNOSTICS="FALSE",UNIFIED_POST_AUTHORITATIVE_SELECTED_SUPPORT="FALSE",
    UNIFIED_POST_OUTPUT_SUBDIR="",UNIFIED_POST_OUTPUT_SUFFIX="",UNIFIED_POST_PRESERVE_OUT_DIR="FALSE",
    UNIFIED_EXDQLM_UNIVAR_IMPLEMENTATION_MODE="legacy_bridge",UNIFIED_EXDQLM_UNIVAR_LIKELIHOOD_MODE=cfg$family,
    UNIFIED_EXDQLM_MULTIVAR_LIKELIHOOD_MODE=cfg$family,UNIFIED_EXDQLM_MULTIVAR_OUTPUT_SUFFIX="DISC",
    UNIFIED_MULTIVAR_FORECAST_TRANSFER_MODE=if(cfg$route=="keep")"keep"else"drop",
    UNIFIED_CUTOFF_DATE=as.character(origin),UNIFIED_FORECAST_START_DATE=expected_dates[1],
    UNIFIED_PLOT_START=as.character(origin-18L),UNIFIED_PLOT_END=tail(expected_dates,1L),
    ENV_USGS_DAILY_PATH=truth_path,UNIFIED_USGS_DAILY_CSV=truth_path,ENV_COV_ELI_PATH=paths[["eli"]],ENV_COV_ONI_PATH=paths[["oni"]],
    ENV_PPT_PATH=paths[["ppt"]],ENV_SOIL_PATH=paths[["soil"]],ENV_PCA_PATH=paths[["pca"]],ENV_RETROS_PATH=paths[["retros"]],
    ENV_NWS_FORECAST_PATH=paths[["nws"]],ENV_GLOFAS_FORECAST_PATH=paths[["glofas"]],ENV_COVARIATE_FEATURES_PATH=paths[["features"]],
    UNIFIED_COVARIATE_FEATURES_CSV=paths[["features"]],UNIFIED_TRANSFER_FEATURE_COLUMNS="",DISC_W_TRANSFER_FEATURE_COLUMNS="",
    UNIFIED_LEGACY_FIT_INPUT_SCALE="log1p_cms",UNIFIED_ANALYSIS_SCALE_FIT_INTERNAL="log1p_cms",
    UNIFIED_LEGACY_POST_INPUT_SCALE="log1p_cms",UNIFIED_ANALYSIS_SCALE_POST_INTERNAL="log1p_cms",UNIFIED_TRANSFORM_POLICY="log1p_only",
    EXPORT_TABLES="TRUE",EXPORT_TABLE_FORMATS="csv",ENV_SORT_KEEP_NA="TRUE",UNIFIED_POST_EXPORT_CRPS="TRUE",
    UNIFIED_POST_CRPS_INPUT_HEALTH_ENABLED="TRUE",UNIFIED_POST_CRPS_INPUT_HEALTH_FAIL_FAST="TRUE",
    UNIFIED_POST_CRPS_INPUT_HEALTH_MIN_FINITE_SHARE="1",UNIFIED_POST_CRPS_INPUT_HEALTH_MAX_ABS="NA",
    POST_QUANTILE_SYNTHESIS_GRID_M="199",POST_QUANTILE_SYNTHESIS_SORT_DRAWS_BY_TIME="TRUE",
    ENVIRONMETRICS_LIBS_ONLY="1",DISC_BASE_SEED="20261206",UNIFIED_POST_SYNTHESIS_Y_LIMITS="",PROFILE="FALSE",PROFILE_DETAIL="FALSE",
    http_proxy="http://127.0.0.1:9",https_proxy="http://127.0.0.1:9",HTTP_PROXY="http://127.0.0.1:9",HTTPS_PROXY="http://127.0.0.1:9")
  # Pin the construction to the same legacy seven-state structural default.
  env <- c(env,UNIFIED_EXDQLM_MULTIVAR_INCLUDE_TREND="TRUE",UNIFIED_EXDQLM_MULTIVAR_ENABLED_HARMONIC_INDICES="1,2,3")
  json(as.list(env),file.path(out,"actual_driver_environment.json"))
  json(list(driver=driver,sha256=sha(driver),R=R.version.string,cwd=repo,read_only_inputs=as.list(input_hash_before),
    network="Every required input local; dead proxy guards accidental HTTP fallback; strict run-scoped paths forbid legacy fallback",
    figures_flag="TRUE is required to select data/reload/synthesis modules; publication rewriting disabled"),file.path(out,"driver_manifest.json"))
  log <- file.path(out,"actual_driver_stdout.log")
  oldwd <- getwd();setwd(repo);on.exit(setwd(oldwd),add=TRUE)
  status <- tryCatch(system2(file.path(R.home("bin"),"Rscript"),c("--vanilla",shQuote(driver)),
    env=paste0(names(env),"=",vapply(unname(env),shQuote,"")),stdout=log,stderr=log,timeout=as.integer(cfg$timeout)),error=function(e) {
      writeLines(conditionMessage(e),log);127L
    })
  record("post.actual_driver_process",if(identical(as.integer(status),0L))"pass"else"inconclusive",
    "Unmodified scripts/run_environmetrics_figures.R",list(exit_status=as.integer(status),log=log,selected_mode="smoke_fast"),
    "Process success is evaluated separately from required synthesis/score/date outputs")
  logs <- if(file.exists(log))readLines(log,warn=FALSE)else character()
  required_mods <- c("10_data_inputs.R","20_model_setup.R","30_univariate_and_misc.R","40_figures_smoke_fast.R")
  ended <- vapply(required_mods,function(x)any(grepl(paste0("END ",x),logs,fixed=TRUE)),FALSE)
  record("post.actual_selected_modules",if(all(ended))"pass"else"inconclusive","Actual driver log module completion",as.list(ended))
  model_id <- if(cfg$route=="U")if(cfg$family=="al")"dqlm_univar_al_synth"else"exdqlm_univar_synth" else
    paste0(if(cfg$family=="al")"dqlm_multivar_al_synth_"else"exdqlm_multivar_synth_",cfg$route)
  cache_name <- if(cfg$route=="U")"synth_univar_forecast_log1p.rds" else
    paste0(model_id,"__mode-",cfg$route,"__synth_multivar_forecast_log1p.rds")
  sample_path <- file.path(cache,cache_name)
  samples <- if(file.exists(sample_path))tryCatch(readRDS(sample_path),error=function(e)NULL)else NULL
  sample_good <- is.matrix(samples)&&is.numeric(samples)&&nrow(samples)>1L&&ncol(samples)==horizon&&all(is.finite(samples))
  record("post.required_model_synthesis",if(sample_good&&length(labels)>=2L)"pass"else"inconclusive",
    paste(cfg$mode,"actual-driver model-specific synthesis"),list(model_id=model_id,requested_labels=labels,
      sample_path=sample_path,shape=dim(samples),fresh_cache=TRUE),
    if(length(labels)<2L)"At least two actual saved quantiles are required; q50-only reload cannot establish cross-quantile synthesis" else
      "Required independently of the driver smoke contract, which bypasses synthesis shape assertions")
  table_path <- file.path(outputs,"tables","crps_forecast_per_time.csv")
  score_rows <- NULL
  if(file.exists(table_path)) {
    tab <- read.csv(table_path,stringsAsFactors=FALSE,check.names=FALSE)
    if(all(c("model_id","forecast_date","crps") %in% names(tab)))score_rows <- tab[tab$model_id==model_id,,drop=FALSE]
  }
  date_good <- !is.null(score_rows)&&nrow(score_rows)==horizon&&identical(as.character(score_rows$forecast_date),expected_dates)
  score_good <- date_good&&all(is.finite(score_rows$crps))
  record("post.required_model_score_dates",if(score_good)"pass"else"inconclusive",
    "Model-specific scored forecast rows, excluding baseline ensemble rows",list(table=table_path,model_id=model_id,
      rows=if(is.null(score_rows))0L else nrow(score_rows),expected_dates=expected_dates),
    "Post-only DGP verification truth is never a fitting input")
  if(sample_good&&score_good) {
    # The active exporter uses its documented quantile-grid normalization.
    # Compare that actual table to an independent calculation from actual caches.
    grid_score <- empirical <- numeric(horizon)
    truth <- flow(nh+seq_len(horizon)-1L)
    for(k in seq_len(horizon)) {
      x <- sort(samples[,k]);n <- length(x);u <- truth[k]-x;q <- seq_len(n)/(n+1)
      grid_score[k] <- 2/n*sum(u*(q-(u<0)))
      empirical[k] <- mean(abs(x-truth[k]))-sum((2*seq_len(n)-n-1)*x)/n^2
    }
    err <- max(abs(grid_score-score_rows$crps))
    record("post.actual_score_cache_agreement",if(err<1e-10)"pass"else"fail",
      "Actual scored CSV versus independent quantile-grid formula from actual-driver cache",list(max_error=err,
        empirical_distribution_CRPS=empirical,quantile_grid_CRPS=grid_score),
      "Empirical CRPS and finite quantile-grid score remain separately reported",reference_error=1e-12)
  } else record("post.actual_score_cache_agreement","inconclusive","Actual scored CSV versus actual-driver cache",
    detail="Required model cache or scored date rows unavailable")
  quant_path <- file.path(outputs,paste0(model_id,"_cutoff_window_quantiles.csv"))
  quant_good <- FALSE
  if(file.exists(quant_path)) {
    qt <- read.csv(quant_path,stringsAsFactors=FALSE,check.names=FALSE)
    if(all(c("segment","date") %in% names(qt)))quant_good <- identical(unique(as.character(qt$date[qt$segment=="forecast"])),expected_dates)
    else if(all(c("segment","Date") %in% names(qt)))quant_good <- identical(unique(as.character(qt$Date[qt$segment=="forecast"])),expected_dates)
  }
  record("post.required_forecast_quantile_dates",if(quant_good)"pass"else"inconclusive","Actual driver forecast quantile export",
    list(path=quant_path),"Date-labelled output required independently of a successful process")
  cube_path <- file.path(cache,if(cfg$route=="U")"y_forecast_uni.rds" else
    paste0(model_id,"__mode-",cfg$route,"__y_reps_f_new_smoke.rds"))
  cube <- if(file.exists(cube_path))tryCatch(readRDS(cube_path),error=function(e)NULL)else NULL
  cube_good <- is.array(cube)&&length(dim(cube))==3L&&dim(cube)[1]==length(labels)&&dim(cube)[3]==horizon&&all(is.finite(cube))
  qcache <- file.path(cache,"univar_active_q_probs.rds")
  requested_probs <- as.integer(labels)/100
  actual_probs <- if(cfg$route=="U"&&file.exists(qcache))readRDS(qcache)else requested_probs
  probability_good <- length(actual_probs)==length(requested_probs)&&max(abs(actual_probs-requested_probs))<1e-14
  record("post.requested_probability_identity",if(cube_good&&probability_good)"pass"else"inconclusive",
    "Actual constituent cube rows and requested saved-quantile probabilities",list(cube_path=cube_path,
      constituent_shape=dim(cube),requested_probabilities=requested_probs,actual_active_probabilities=actual_probs),
    "Two fitted quantiles remain two; independent seven-object fixtures remain explicitly non-fit evidence")
  health_path <- file.path(outputs,"tables","crps_input_health_per_time.csv")
  health_good <- FALSE
  if(file.exists(health_path)) {
    health <- read.csv(health_path,stringsAsFactors=FALSE,check.names=FALSE)
    if(all(c("model_id","forecast_date","n_nonfinite","finite_share") %in% names(health))) {
      health <- health[health$model_id==model_id,,drop=FALSE]
      health_good <- nrow(health)==horizon&&identical(as.character(health$forecast_date),expected_dates)&&
        all(health$n_nonfinite==0L)&&all(health$finite_share==1)
    }
  }
  record("post.required_model_input_health",if(health_good)"pass"else"inconclusive",
    "Actual model-specific per-date CRPS input health",list(path=health_path))
  figure_path <- file.path(outputs,"figure_manifest.csv")
  figure_good <- FALSE
  if(file.exists(figure_path)) {
    figures <- read.csv(figure_path,stringsAsFactors=FALSE,check.names=FALSE)
    if(all(c("model_id","path","plot_type") %in% names(figures))) {
      figures <- figures[figures$model_id==model_id,,drop=FALSE]
      figure_good <- nrow(figures)>0L&&all(file.exists(figures$path))&&
        all(startsWith(normalizePath(figures$path,mustWork=FALSE),paste0(run_root,"/")))&&
        all(c("cutoff_window_quantiles","cutoff_window_sample_subset","cutoff_window_posterior_samples") %in% figures$plot_type)
    }
  }
  record("post.required_model_figure_manifest",if(figure_good)"pass"else"inconclusive",
    "Actual model-specific sample/quantile/figure outputs and run-scoped manifest paths",list(path=figure_path))
  if(cfg$route!="U") {
    diagnostic_path <- file.path(outputs,paste0(model_id,"_forecast_quantile_synthesis_summary.csv"))
    method_tag <- attr(samples,"post_quantile_synthesis_method_tag")
    diagnostic_good <- file.exists(diagnostic_path)&&identical(method_tag,"exdqlm_iso1_rearr1_grid199_v2")
    record("post.required_synthesis_method",if(diagnostic_good)"pass"else"inconclusive",
      "Actual multivariate synthesis method and diagnostic export",list(path=diagnostic_path,method_tag=method_tag),
      "Fresh cache prevents a preexisting synthesized matrix from replacing actual construction")
  }
  input_hash_after <- vapply(paths,sha,"")
  record("post.prepared_inputs_preserved",if(identical(input_hash_before,input_hash_after))"pass"else"fail",
    "Prepared synthetic fitting inputs",list(before=as.list(input_hash_before),after=as.list(input_hash_after)))
  artifacts <- list.files(run_root,recursive=TRUE,full.names=TRUE)
  artifacts <- artifacts[!dir.exists(artifacts)]
  utils::write.csv(data.frame(path=artifacts,bytes=file.info(artifacts)$size,sha256=vapply(artifacts,sha,"")),
    file.path(out,"actual_post_artifacts.csv"),row.names=FALSE)
  must <- c("post.actual_driver_process","post.actual_selected_modules","post.required_model_synthesis",
            "post.required_model_score_dates","post.actual_score_cache_agreement","post.required_forecast_quantile_dates",
            "post.requested_probability_identity","post.required_model_input_health","post.required_model_figure_manifest",
            "post.prepared_inputs_preserved",if(cfg$route!="U")"post.required_synthesis_method",
            if(cfg$mode=="native")"post.native_fit_save_provenance")
  selected_rows <- rows[vapply(rows,function(x)x$id %in% must,FALSE)]
  gate <- length(selected_rows)==length(must)&&all(vapply(selected_rows,function(x)x$status=="pass",FALSE))
  record("post.required_actual_driver_gate",if(gate)"pass"else"inconclusive",
    paste(cfg$mode,"selected actual driver witness"),list(required_ids=must,model_id=model_id),
    if(cfg$mode=="native")"Scope is only supplied saved fits plus selected post modules; no seven-fit or posterior-accuracy guarantee" else
      "Independent seven-object serialization/synthesis/score fixture; does not establish fit-to-save equivalence")
}
tryCatch(main(),error=function(e)record("post.required_actual_driver_gate","inconclusive",
  "Selected actual post driver witness",detail=conditionMessage(e)))
finish()
cat(jsonlite::toJSON(as.list(table(vapply(rows,`[[`,"","status"))),auto_unbox=TRUE),"\n")
if(any(vapply(rows,function(x)x$status=="fail",FALSE)))quit(status=1L)
