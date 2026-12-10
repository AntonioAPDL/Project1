source(testthat::test_path("..", "..", "scripts/prepare_versioned_weather_summary.R"))
vws_fixture_owner <- new.env(parent = globalenv())
for (x in parse(testthat::test_path("test_prepare_mean_weather_summary.R"))) {
  if (is.call(x) && identical(x[[1L]], quote(testthat::test_that))) next
  eval(x, vws_fixture_owner)
}
sys.source(testthat::test_path("..", "..", "scripts/prepare_mean_weather_summary.R"), envir = vws_fixture_owner)
vws_put <- function(value,path) vws_fixture_owner$mws_fixture_put(value,path)
vws_fixture <- function(version = 2L) {
  x <- vws_fixture_owner$mws_fixture(); e <- vws_fixture_owner
  root <- e$mws_read(x$manifest)
  root$limits <- list(source_body_bytes = 8*1024^3, index_body_bytes = 2*1024^3,
    maximum_total_attempts = 68634L, maximum_attempts_per_request = 2L, workers = 1L)
  root_id <- vws_put(root,file.path(x$root,"root_manifest.json"))
  flags <- e$mws_fixture_cache()$flags
  ledger1 <- file.path(x$root,"ledger1");writeLines("closed ledger one",ledger1);ledger1<-e$mws_identity(ledger1)
  receipt1 <- vws_put(c(list(kind="gefs_future_mean_campaign_receipt",status="failed",manifest=root_id,ledger=ledger1),flags),file.path(x$root,"receipt1.json"))
  source <- file.path(x$root,"continue_gefs_mean_future.py");writeLines("# qualified first continuation",source);source<-e$mws_identity(source)
  first <- root;first$kind<-"gefs_future_mean_continuation_campaign";first$ancestor_manifest<-root_id
  first$ancestor_receipt<-receipt1;first$inherited_ledger<-ledger1;first$sources<-list(list(original=source,frozen=source))
  first_id<-vws_put(first,file.path(x$root,"first_manifest.json"))
  ledger2<-file.path(x$root,"ledger2");writeLines(c(readLines(ledger1$path),"closed ledger two"),ledger2);ledger2<-e$mws_identity(ledger2)
  receipt2<-vws_put(c(list(kind="gefs_future_mean_continuation_receipt_v1",status="failed",manifest=first_id,ledger=ledger2),flags),file.path(x$root,"receipt2.json"))
  next_source<-file.path(x$root,"versioned_producer.py");writeLines("# qualified next canonical producer",next_source);next_source<-e$mws_identity(next_source)
  next_manifest<-root;next_manifest$kind<-"gefs_future_mean_continuation_campaign";next_manifest$schema_version<-2L
  next_manifest$root_manifest<-root_id;next_manifest$parent_manifest<-first_id;next_manifest$parent_receipt<-receipt2
  next_manifest$parent_ledger<-ledger2;next_manifest$ancestry<-list(list(manifest=root_id,receipt=receipt1,ledger=ledger1),list(manifest=first_id,receipt=receipt2,ledger=ledger2))
  next_manifest$sources<-list(list(original=next_source,frozen=next_source))
  next_id<-vws_put(next_manifest,file.path(x$root,"versioned_manifest.json"))
  q<-list(kind="gefs_weather_producer_qualification",schema_version=1L,status="qualified",root_review_approved=TRUE,
    root_manifest=root_id,numerical_engine_sha256="60285e03a66ed118dfa3eeb92bb39bf04b8f562631ee345e85c0f52814db3feb",
    producer_sources=list(root$sources[[1]]$frozen,source,next_source),supported_schemas=list(
      list(manifest_kind=root$kind,manifest_schema_version=1L,completion_kind="gefs_future_mean_origin_candidate",completion_schema_version=1L,producer_sha256=root$sources[[1]]$frozen$sha256),
      list(manifest_kind=first$kind,manifest_schema_version=1L,completion_kind="gefs_future_mean_origin_candidate",completion_schema_version=1L,producer_sha256=source$sha256),
      list(manifest_kind=first$kind,manifest_schema_version=2L,completion_kind="gefs_future_mean_origin_candidate",completion_schema_version=2L,producer_sha256=next_source$sha256)))
  q_id<-vws_put(q,file.path(x$root,"qualification.json"))
  completion<-e$mws_read(x$completion)
  if (version==0L) { completion$manifest<-root_id; x$manifest<-root_id$path }
  if (version==1L) { completion$manifest<-first_id; completion$producer_source<-source;completion$recovery_ancestor<-receipt1;x$manifest<-first_id$path }
  if (version==2L) {
    completion$schema_version<-2L;completion$manifest<-next_id;completion$root_manifest<-root_id
    completion$parent_receipt<-receipt2;completion$producer_source<-next_source;completion$producer_qualification<-q_id;x$manifest<-next_id$path
  }
  x$completion<-vws_put(completion,file.path(x$root,"versioned_completion.json"))$path
  x$qualification<-q_id$path;x$root_manifest<-root_id;x
}
vws_run <- function(x) prepare_versioned_weather_summary(x$completion,x$manifest,x$qualification,x$output,x$repo)
vws_rewrite <- function(x,key,edit) {
  v<-vws_fixture_owner$mws_read(x[[key]]);v<-edit(v);ref<-vws_put(v,x[[key]])
  if(key %in% c("manifest","qualification")) {
    c<-vws_fixture_owner$mws_read(x$completion)
    c[[if(key=="manifest") "manifest" else "producer_qualification"]]<-ref;vws_put(c,x$completion)
  }
  x
}

testthat::test_that("all supported actual producers create same normalized physical values", {
  for(version in 0:2) {
    x<-vws_fixture(version);before<-digest::digest(file=x$completion,algo="sha256");r<-vws_run(x)
    data<-readRDS(file.path(x$output,"weather_summary.rds"))
    testthat::expect_identical(r$status,"prepared_unqualified")
    producer <- utils::read.csv(vws_fixture_owner$mws_read(x$completion)$daily_means$path)
    testthat::expect_identical(data$days$precip_mm,producer$ppt_mm)
    testthat::expect_identical(data$days$soil_m3_m3,producer$soil_m3_m3)
    testthat::expect_identical(data$precision$rule_sha256,r$producer_source$sha256)
    testthat::expect_identical(digest::digest(file=x$completion,algo="sha256"),before)
    testthat::expect_identical(r$numerical_validator_engine$sha256,"60285e03a66ed118dfa3eeb92bb39bf04b8f562631ee345e85c0f52814db3feb")
    testthat::expect_false(r$source_adopted);testthat::expect_false(r$fitting_authorized)
  }
})

testthat::test_that("new numerical engine is exactly equal to original for physical and reader fields", {
  x<-vws_fixture(0);root<-vws_fixture_owner$mws_read(x$manifest)
  legacy<-x;legacy$output<-file.path(x$root,"legacy_output")
  original<-vws_fixture_owner$prepare_mean_weather_summary(legacy$completion,legacy$manifest,legacy$output,legacy$repo)
  new<-vws_run(x)
  a<-readRDS(original$weather_summary$path);b<-readRDS(new$weather_summary$path)
  testthat::expect_identical(a,b)
  testthat::expect_identical(readBin(original$weather_summary$path,"raw",n=file.info(original$weather_summary$path)$size),
    readBin(new$weather_summary$path,"raw",n=file.info(new$weather_summary$path)$size))
})

testthat::test_that("unknown schemas, unqualified source and altered recipe refuse", {
  edits<-list(
    function(m){m$schema_version<-99L;m},
    function(m){m$catalogue<-NULL;m},
    function(m){m$limits$maximum_attempts_per_request<-3L;m},
    function(m){m$ancestry[[2]]<-m$ancestry[[1]];m})
  for(edit in edits) {
    x<-vws_fixture();x<-vws_rewrite(x,"manifest",edit)
    testthat::expect_error(vws_run(x));testthat::expect_false(dir.exists(x$output))
  }
  x<-vws_fixture();x<-vws_rewrite(x,"qualification",function(q){q$producer_sources<-q$producer_sources[1];q})
  testthat::expect_error(vws_run(x),"not qualified")
})

testthat::test_that("changed ancestry and ledger prefixes cannot be replaced with current claims", {
  x<-vws_fixture();m<-vws_fixture_owner$mws_read(x$manifest)
  cat("modified",file=m$ancestry[[1]]$ledger$path,append=TRUE)
  testthat::expect_error(vws_run(x),"identity changed")
  x<-vws_fixture();x<-vws_rewrite(x,"completion",function(c){c$parent_receipt<-c$root_manifest;c})
  testthat::expect_error(vws_run(x),"qualification differs")
})

testthat::test_that("negative native checks remain in the versioned numerical engine", {
  edits<-list(
    function(d){d$surface$bottom_m<-1;d},
    function(d){d$metadata$numberOfForecastsInEnsemble<-29L;d},
    function(d){d$cell$index<-76797L;d},
    function(d){d$value<--1;d},
    function(d){d$issue_date<-"2021-01-01";d},
    function(d){d$physical_units<-"wrong";d})
  for(edit in edits) {
    x<-vws_fixture();c<-vws_fixture_owner$mws_read(x$completion);p<-vws_fixture_owner$mws_read(c$native_provenance$path)
    p$records[[1]]$fields[[1]]$decoded<-edit(p$records[[1]]$fields[[1]]$decoded)
    c$native_provenance<-vws_put(p,file.path(x$root,"changed_native.json"));vws_put(c,x$completion)
    testthat::expect_error(vws_run(x));testthat::expect_false(dir.exists(x$output))
  }
})

testthat::test_that("new engine rejects missing, duplicate and numerically altered daily evidence", {
  for(edit in list(
    function(p){p$records[[224]]<-p$records[[223]];p},
    function(p){p$records[[1]]$fields[[1]]$decoded$metadata$iScansNegatively<-1L;p})) {
    x<-vws_fixture();c<-vws_fixture_owner$mws_read(x$completion);p<-vws_fixture_owner$mws_read(c$native_provenance$path)
    c$native_provenance<-vws_put(edit(p),file.path(x$root,"invalid_provenance.json"));vws_put(c,x$completion)
    testthat::expect_error(vws_run(x));testthat::expect_false(dir.exists(x$output))
  }
  x<-vws_fixture();c<-vws_fixture_owner$mws_read(x$completion);d<-utils::read.csv(c$daily_means$path)
  d$ppt_conditional_bound_mm[1]<-0;utils::write.csv(d,file.path(x$root,"wrong_daily.csv"),row.names=FALSE)
  c$daily_means<-vws_fixture_owner$mws_identity(file.path(x$root,"wrong_daily.csv"));vws_put(c,x$completion)
  testthat::expect_error(vws_run(x),"numerical bound")
})

testthat::test_that("an otherwise qualified source cannot claim a different production schema", {
  x<-vws_fixture();c<-vws_fixture_owner$mws_read(x$completion)
  c$producer_source<-vws_fixture_owner$mws_read(x$qualification)$producer_sources[[1]]
  vws_put(c,x$completion)
  testthat::expect_error(vws_run(x),"Unsupported producer schema")
})

testthat::test_that("qualified original code can bind an exact frozen runtime copy", {
  x<-vws_fixture();c<-vws_fixture_owner$mws_read(x$completion);m<-vws_fixture_owner$mws_read(x$manifest)
  original<-c$producer_source;path<-file.path(x$root,"actual_frozen_copy.py");file.copy(original$path,path)
  frozen<-vws_fixture_owner$mws_identity(path);m$sources<-list(list(original=original,frozen=frozen))
  c$producer_source<-frozen;c$manifest<-vws_put(m,x$manifest);vws_put(c,x$completion)
  r<-vws_run(x)
  testthat::expect_equal(r$producer_source,frozen)
  testthat::expect_equal(r$schema_lineage$producer_source,frozen)
})

testthat::test_that("static numerical expressions refuse mutation without rewriting the oracle", {
  original<-vws_numeric_engine
  on.exit(assign("vws_numeric_engine",original,envir=environment(vws_numeric_engine)),add=TRUE)
  changed<-vws_numeric_engine
  text<-paste(deparse(body(changed),width.cutoff=500L),collapse="\n")
  text<-sub("30 \\* mean \\+ control", "29 * mean + control",text)
  body(changed)<-parse(text=text)[[1]]
  assign("vws_numeric_engine",changed,envir=environment(vws_numeric_engine))
  oracle<-vws_oracle(normalizePath(testthat::test_path("..","..")))
  testthat::expect_error(vws_assert_numerical_parity(oracle), "validation expressions changed")
})
