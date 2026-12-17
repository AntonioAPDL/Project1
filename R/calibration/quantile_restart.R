# Exact-restart candidate for bounded synthetic qualification only. Static inputs
# and compiled functions must be reconstructed from the same identity-bound code.
qrc_need <- function(ok,msg) if(!isTRUE(ok))stop(msg,call.=FALSE)
qrc_hash <- function(x)digest::digest(x,algo="sha256",serializeVersion=2L)
qrc_plain <- function(x) {
  if(is.null(x)||is.atomic(x))return(TRUE)
  if(is.function(x)&&isNamespace(environment(x)))return(TRUE)
  is.list(x)&&all(vapply(x,qrc_plain,FALSE))
}
qrc_root <- function(x) {
  if(is.symbol(x))return(as.character(x))
  if(is.call(x)&&as.character(x[[1L]]) %in% c("[","[[","$"))return(qrc_root(x[[2L]]))
  NULL
}
qrc_written <- function(body) {
  keys<-character()
  walk<-function(x) {
    if(!is.call(x)&&!is.expression(x))return(invisible(NULL))
    if(is.call(x)&&is.symbol(x[[1L]])) {
      op<-as.character(x[[1L]])
      if(op %in% c("<-","=","<<-"))keys<<-c(keys,qrc_root(x[[2L]]))
      if(op=="for")keys<<-c(keys,as.character(x[[2L]]))
    }
    for(i in seq_along(x))if(i>1L&&!identical(x[[i]],quote(expr=)))walk(x[[i]])
    invisible(NULL)
  }
  walk(body);sort(unique(keys))
}
qrc_values <- function(frame) {
  keys<-ls(frame,all.names=TRUE)
  keys<-keys[!startsWith(keys,".audit") & !startsWith(keys,".qim")]
  z<-mget(keys,frame,inherits=FALSE)
  z[vapply(z,qrc_plain,FALSE)]
}
qrc_static <- function(frame,mutable) {
  z<-qrc_values(frame);z[setdiff(names(z),mutable)]
}
qrc_clone <- function(frame) {
  clone<-new.env(parent=parent.env(frame))
  for(key in ls(frame,all.names=TRUE)) {
    value<-get(key,frame,inherits=FALSE)
    if(qrc_plain(value))assign(key,unserialize(serialize(value,NULL,version=2L)),clone)
    else if(is.function(value)) {
      if(identical(environment(value),frame))value<-eval(call("function",formals(value),body(value)),clone)
      assign(key,value,clone)
    } else assign(key,value,clone) # Reconstructed native/static owners remain in RAM only.
  }
  clone
}
qrc_rng <- function(owner) {
  native<-lapply(c("exal","truncnorm"),function(name) {
    f<-get0(paste0("get_sampling_",name,"_state"),owner,inherits=TRUE)
    qrc_need(is.function(f),paste("Missing native RNG getter",name));f()
  });names(native)<-c("exal","truncnorm")
  list(kind=RNGkind(),present=exists(".Random.seed",.GlobalEnv,inherits=FALSE),
    seed=get0(".Random.seed",.GlobalEnv,inherits=FALSE),native=native)
}
qrc_set_rng <- function(x,owner) {
  do.call(RNGkind,as.list(x$kind))
  if(x$present)assign(".Random.seed",x$seed,.GlobalEnv)else
    if(exists(".Random.seed",.GlobalEnv,inherits=FALSE))rm(".Random.seed",envir=.GlobalEnv)
  for(name in names(x$native)) {
    f<-get0(paste0("set_sampling_",name,"_state"),owner,inherits=TRUE)
    qrc_need(is.function(f),paste("Missing native RNG setter",name));f(x$native[[name]])
  }
}
qrc_environment <- function() {
  x<-Sys.getenv()
  x[grepl("^(UNIV_|DISC_|DIRECT_REGRESSION_|CALIBRATION_|SHARED_QUANTILE_|QUANTILE_|MODEL_AUDIT_|MODEL_REAL_DIAGNOSTIC_|UNIFIED_|ENVIRONMETRICS_LIBS_ONLY$)",names(x))]
}
qrc_snapshot <- function(frame,body,monitor,identity,owner) {
  qrc_need(isTRUE(identity$synthetic_fixture)&&identical(identity$production_restart_authorized,FALSE),
    "Only synthetic restart qualification is authorized")
  # Conservative may-write analysis includes branches and local-function bodies.
  # Keeping some reproducible intermediates is safer than guessing a minimal set.
  keys<-intersect(union(qrc_written(body),grep("^new\\.",names(qrc_values(frame)),value=TRUE)),names(qrc_values(frame)))
  qrc_need(all(c("iter","new.theta.out","new.gamsig.out","new.uts.out","new.sts.out") %in% keys),
    paste("Incomplete next-sweep mutation contract:",paste(keys,collapse=",")))
  qrc_need(!any(grepl("^samp[._]|^result$|^result_retro$|^result_forecast$",keys)),"Sampled output is not restart state")
  state<-mget(keys,frame,inherits=FALSE)
  previous<-qim_state(frame)
  qrc_need(identical(qim_hash(previous),qim_hash(monitor$previous)),"Checkpoint is not at a completed sweep")
  monitor_keys<-c("policy","rows","last","streak","finished","first_legacy_satisfied")
  list(kind="synthetic_quantile_restart_candidate_v1",identity=identity,body_sha256=qrc_hash(body),
    R_version=R.version.string,platform=R.version$platform,
    mutable_keys=keys,state=state,static_sha256=qrc_hash(qrc_static(frame,keys)),
    monitor=mget(monitor_keys,monitor,inherits=FALSE),state_digest=qim_hash(previous),rng=qrc_rng(owner),numerical_environment=qrc_environment(),
    namespace_versions=setNames(lapply(loadedNamespaces(),function(n)as.character(packageVersion(n))),loadedNamespaces()),
    historical_posterior_draws_saved=FALSE,production_restart_authorized=FALSE)
}
qrc_write <- function(checkpoint,path,max_bytes) {
  qrc_need(max_bytes>0 && identical(checkpoint$production_restart_authorized,FALSE),"Invalid restart storage scope")
  qrc_need(dir.exists(dirname(path)),"Checkpoint directory must exist")
  pending<-paste0(path,".pending-",Sys.getpid())
  qrc_need(!file.exists(pending),"Previous incomplete checkpoint retained")
  on.exit(if(file.exists(pending))unlink(pending),add=TRUE)
  payload<-serialize(checkpoint,NULL,version=2L)
  saveRDS(list(payload_raw=payload,sha256=digest::digest(payload,algo="sha256",serialize=FALSE)),
    pending,compress="gzip",version=2L)
  Sys.chmod(pending,"0600")
  qrc_need(file.info(pending)$size<=max_bytes,"Checkpoint storage cap exceeded; previous checkpoint retained")
  qrc_need(file.rename(pending,path),"Atomic checkpoint rename failed")
  invisible(list(bytes=unname(file.info(path)$size),uncompressed_serialized_bytes=length(serialize(checkpoint,NULL,version=2L))))
}
qrc_read <- function(path,identity) {
  z<-readRDS(path)
  qrc_need(is.raw(z$payload_raw)&&identical(digest::digest(z$payload_raw,algo="sha256",serialize=FALSE),
    z$sha256),"Checkpoint checksum differs")
  x<-unserialize(z$payload_raw)
  qrc_need(identical(x$kind,"synthetic_quantile_restart_candidate_v1")&&
    identical(x$identity,identity)&&identical(x$R_version,R.version.string)&&
    identical(x$platform,R.version$platform)&&identical(x$production_restart_authorized,FALSE),
    "Checkpoint identity or numerical environment differs")
  x
}
qrc_restore <- function(checkpoint,frame,body,monitor,identity,owner) {
  qrc_need(identical(checkpoint$identity,identity)&&identical(checkpoint$body_sha256,qrc_hash(body))&&
    identical(checkpoint$static_sha256,qrc_hash(qrc_static(frame,checkpoint$mutable_keys))),
    "Static inputs, next-sweep code or checkpoint identity differs")
  qrc_need(identical(checkpoint$monitor$policy,monitor$policy),"Restart stopping policy differs")
  list2env(unserialize(serialize(checkpoint$state,NULL,version=2L)),frame)
  list2env(checkpoint$monitor,monitor);monitor$previous<-qim_state(frame)
  qrc_need(identical(qim_hash(monitor$previous),checkpoint$state_digest),"Restored state digest differs")
  for(n in names(checkpoint$namespace_versions))qrc_need(
    identical(as.character(packageVersion(n)),checkpoint$namespace_versions[[n]]),"Restart namespace version differs")
  Sys.unsetenv(setdiff(names(qrc_environment()),names(checkpoint$numerical_environment)))
  do.call(Sys.setenv,as.list(checkpoint$numerical_environment))
  qrc_set_rng(checkpoint$rng,owner)
  invisible(frame)
}
