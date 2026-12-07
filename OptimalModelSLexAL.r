# Opt-in preparation only; published results are unchanged.
.qph_mode <- Sys.getenv("QUANTILE_SCALE_FACTOR_MODE", "legacy")
if (!.qph_mode %in% c("legacy", "structured_ig")) stop("Unknown quantile scale-factor method")
if (.qph_mode == "structured_ig") source(file.path("R", "model_audit", "quantile_driver_hooks.R"))
#!/usr/bin/env Rscript
libs_only <- identical(Sys.getenv("ENVIRONMETRICS_LIBS_ONLY", "0"), "1")
if (!libs_only) {
  .libPaths(unique(c(path.expand("~/R/libs"), .libPaths())))
}
print(.libPaths())

load_required_pkg <- function(pkg) {
  if (!require(pkg, character.only = TRUE, quietly = TRUE)) {
    stop(sprintf("Required package '%s' is not installed.", pkg), call. = FALSE)
  }
}

load_optional_pkg <- function(pkg) {
  if (!require(pkg, character.only = TRUE, quietly = TRUE)) {
    message(sprintf("Optional package '%s' is not installed; continuing without it.", pkg))
    return(FALSE)
  }
  TRUE
}

invisible(lapply(c(
  "dplyr", "parallel", "dlm", "exdqlm", "mvtnorm", "jmuOutlier", "sn",
  "Matrix", "future", "future.apply", "numDeriv", "foreach", "doParallel",
  "zoo", "patchwork", "expint", "nimble", "nloptr", "expm", "Rcpp",
  "RcppArmadillo", "RcppEigen", "ks", "MASS", "FNN"
), load_required_pkg))

invisible(lapply(c("dataRetrieval", "tseries", "tidyverse", "rvest"), load_optional_pkg))
# library(prism)

if (!exists("combineMods", mode = "function")) {
  combineMods <- function(mod1, mod2) {
    if (inherits(mod1, "exdqlm") && inherits(mod2, "exdqlm")) {
      return(mod1 + mod2)
    }
    if (inherits(mod1, "dlm") && inherits(mod2, "dlm")) {
      return(get("%+%", envir = asNamespace("dlm"))(mod1, mod2))
    }
    stop("combineMods requires matching 'exdqlm' or 'dlm' objects.", call. = FALSE)
  }
}

shared_helpers_path <- file.path(getwd(), "R", "unified", "families", "shared_input_helpers.R")
if (file.exists(shared_helpers_path)) {
  source(shared_helpers_path)
}

# Optional direct covariate states share the semantic block contract.
source(file.path(getwd(), "R", "unified", "covariate_state_spec.R"))
source(file.path(getwd(), "R", "unified", "univar_quantile_direct.R"))

univar_scale_contract_path <- file.path(getwd(), "R", "unified", "univar_legacy_scale_contract.R")
if (file.exists(univar_scale_contract_path)) {
  source(univar_scale_contract_path)
}
if (!exists("univar_legacy_resolve_scale_contract", mode = "function")) {
  stop("Legacy univariate scale-contract bridge is unavailable.", call. = FALSE)
}
UNIV_LEGACY_SCALE_CONTRACT <- univar_legacy_resolve_scale_contract()
message(sprintf(
  "UNIV legacy scale contract: fit_input=%s; fit_internal=%s; transform_policy=%s",
  UNIV_LEGACY_SCALE_CONTRACT$legacy_fit_input_scale,
  UNIV_LEGACY_SCALE_CONTRACT$analysis_scale_fit_internal,
  UNIV_LEGACY_SCALE_CONTRACT$transform_policy
))
 
n.samp <- 2000
cut <- 1
m <- 2
USE_PREV <- TRUE


# Retrieve p0 from command line arguments
args <- commandArgs(trailingOnly = TRUE)
p0 <- as.numeric(args[1])
harmonics = c(1, 2, 1/6.8333333)   


args <- commandArgs(trailingOnly = TRUE)
p0 <- as.numeric(args[1])
harmonics = c(1, 2, 1/6.8068493)   
# harmonics = c(363.5854/90, 363.5854/180, 1/6.8068493)     

env_flag <- function(key, default = FALSE) {
  raw <- Sys.getenv(key, "")
  if (!nzchar(raw)) return(default)
  isTRUE(as.logical(raw))
}

read_env_num <- function(key, default) {
  raw <- Sys.getenv(key, "")
  if (!nzchar(raw)) return(default)
  val <- suppressWarnings(as.numeric(raw))
  if (!is.finite(val)) return(default)
  val
}

read_env_int <- function(key, default, min_val = 1L) {
  val <- suppressWarnings(as.integer(read_env_num(key, default)))
  if (!is.finite(val) || val < as.integer(min_val)) return(as.integer(default))
  as.integer(val)
}

read_env_choice <- function(key, choices, default) {
  raw <- trimws(tolower(Sys.getenv(key, "")))
  if (!nzchar(raw)) return(default)
  if (raw %in% choices) return(raw)
  default
}

write_summary_log <- function(path, lines) {
  path <- as.character(path)
  if (!nzchar(path)) return(invisible(FALSE))
  dir.create(dirname(path), recursive = TRUE, showWarnings = FALSE)
  writeLines(as.character(lines), con = path, useBytes = TRUE)
  invisible(TRUE)
}

read_csv_compat <- function(path) {
  if (requireNamespace("readr", quietly = TRUE)) {
    return(readr::read_csv(path, show_col_types = FALSE))
  }
  utils::read.csv(path, stringsAsFactors = FALSE, check.names = FALSE)
}

require_readable_path <- function(path, label) {
  if (!file.exists(path)) {
    stop(sprintf("%s does not exist at path: %s", label, path), call. = FALSE)
  }
  if (file.access(path, mode = 4L) != 0) {
    stop(sprintf("%s is not readable: %s", label, path), call. = FALSE)
  }
  normalizePath(path, mustWork = FALSE)
}

resolve_shared_input_path <- function(env_key, shared_rel, default_path, label, shared_root = "") {
  env_val <- Sys.getenv(env_key, "")
  if (nzchar(env_val)) {
    return(require_readable_path(env_val, label))
  }
  if (nzchar(shared_root)) {
    candidate <- file.path(shared_root, shared_rel)
    if (file.exists(candidate)) {
      return(require_readable_path(candidate, label))
    }
  }
  require_readable_path(default_path, label)
}

resolve_covariate_path <- function(env_key, covariates_dir, pattern, default_path, label) {
  env_val <- Sys.getenv(env_key, "")
  if (nzchar(env_val)) {
    return(require_readable_path(env_val, label))
  }
  if (nzchar(covariates_dir) && dir.exists(covariates_dir)) {
    hits <- list.files(covariates_dir, pattern = pattern, ignore.case = TRUE, full.names = TRUE)
    if (length(hits) > 0L) {
      return(require_readable_path(hits[[1]], label))
    }
  }
  require_readable_path(default_path, label)
}

UNIV_SHARED_INPUT_ROOT <- Sys.getenv("UNIV_SHARED_INPUT_ROOT", "")
if (nzchar(UNIV_SHARED_INPUT_ROOT)) {
  UNIV_SHARED_INPUT_ROOT <- normalizePath(UNIV_SHARED_INPUT_ROOT, mustWork = FALSE)
}
UNIV_COVARIATES_DIR <- Sys.getenv("UNIV_COVARIATES_DIR", "")
if (!nzchar(UNIV_COVARIATES_DIR) && nzchar(UNIV_SHARED_INPUT_ROOT)) {
  UNIV_COVARIATES_DIR <- file.path(UNIV_SHARED_INPUT_ROOT, "covariates")
}
if (nzchar(UNIV_COVARIATES_DIR)) {
  UNIV_COVARIATES_DIR <- normalizePath(UNIV_COVARIATES_DIR, mustWork = FALSE)
}
USE_PREV <- env_flag("UNIV_USE_PREV", USE_PREV)
n.samp <- read_env_int("UNIV_N_SAMP", n.samp, min_val = 1L)
UNIV_LIKELIHOOD_MODE <- read_env_choice(
  key = "UNIV_LIKELIHOOD_MODE",
  choices = c("exal", "al"),
  default = "exal"
)
UNIV_AL_MODE <- identical(UNIV_LIKELIHOOD_MODE, "al")

Sys.setenv("PKG_CXXFLAGS"="-I/data/muscat_data/jaguir26/libs/eigen -I/data/muscat_data/jaguir26/libs/boost/include -DEIGEN_DONT_VECTORIZE")
Sys.setenv("PKG_LIBS"="-L/data/muscat_data/jaguir26/libs/lib64 -L/data/muscat_data/jaguir26/libs/boost/lib -llapack -lblas -lboost_random -lboost_system -fopenmp")
Sys.setenv(LD_LIBRARY_PATH="/data/muscat_data/jaguir26/libs/lib64:/data/muscat_data/jaguir26/libs/boost/lib:/lib64")

Rcpp::sourceCpp('kalman.cpp')
# Rcpp::sourceCpp('/data/muscat_data/jaguir26/project1_ucsc_phd/kalman_sub.cpp')
Rcpp::sourceCpp("sampling_exal.cpp")
Rcpp::sourceCpp("sampling_truncnorm.cpp")

# The two native samplers own streams independent of R's RNG.
univ_base_seed <- suppressWarnings(as.numeric(Sys.getenv("UNIV_BASE_SEED", Sys.getenv("DISC_BASE_SEED", "777"))))
if (!is.finite(univ_base_seed)) univ_base_seed <- 777
set_sampling_exal_seed(univ_base_seed)
set_sampling_truncnorm_seed(univ_base_seed)
cat(sprintf("[univar_native_seed] requested_base_seed=%s\n", format(univ_base_seed, digits = 17)))

print(c(n.samp, 444))
flush.console()
cat(sprintf("[univar_legacy] likelihood_mode=%s\n", UNIV_LIKELIHOOD_MODE))
flush.console()


objective_deltas <- function(delta, SIMS, use_covariates){

lam1 <- read_env_num("UNIV_LAM1", 1 - 1e-16) # Sudden correction at start of forecast period
lam2 <- read_env_num("UNIV_LAM2", 1 - 1e-16) # Correction during forecast period from historical period

df_t          <- delta[1] 
df_s1         <- delta[2] 
df_s2         <- delta[3] 
df_s67        <- delta[4] 
df_trans      <- read_env_num("UNIV_DF_TRANS", 0.99999999)
df_covs       <- read_env_num("UNIV_DF_COVS", 0.99999)
lambda        <- delta[5]

df.discrep <- "MAKE IT BREAK"

# Function to check if a matrix is positive definite
is.positive.definite <- function(x) {
  eigenvalues <- eigen(x)$values
  return(all(eigenvalues > 0))
}

# Function to compute inverse or square root of inverse using Cholesky Decomposition
compute_cholesky <- function(q, compute_sqrt_inverse = FALSE) {
  if (!is.positive.definite(q)) {
    stop("The matrix is not positive definite.")
  }
  
  # Compute Cholesky decomposition
  chol_decomp <- chol(as.matrix(q))
  
  # Convert to Matrix class to use with chol2inv
  U <- Matrix(chol_decomp, sparse = TRUE)
  
  # Compute inverse using Cholesky decomposition
  inv_q <- chol2inv(U)
  
  if (!compute_sqrt_inverse) {
    return(list(inverse = inv_q))
  } else {
    # Compute square root of the inverse
    # The square root of the inverse in this context is the inverse of the upper triangular matrix U
    sqrt_inv_q <- solve(U)
    
    # Check if the square root of the inverse times itself results in the inverse
    sqrt_inv_q_product <- sqrt_inv_q %*% t(sqrt_inv_q)
    is_correct <- all.equal(sqrt_inv_q_product, inv_q, tolerance = 1e-12)
    
    return(list(inverse = inv_q, sqrt_inverse = sqrt_inv_q, check = is_correct))
  }
}
#
log.g<-function(gam){	log(2)+stats::pnorm(-abs(gam),log=T)+0.5*gam^2 }
L.fn<-function(p0){ stats::uniroot(function(gam) exp(log.g(gam))-(1-p0), c(-1000,0))$root }
U.fn<-function(p0){ stats::uniroot(function(gam) exp(log.g(gam))-p0, c(0,1000))$root }
p.fn<-function(p0,gam){ (p0-as.numeric(gam<0))/exp(log.g(gam))+as.numeric(gam<0)}
A.fn<-function(p0,gam){ temp.p = p.fn(p0,gam); return((1-2*temp.p)/(temp.p*(1-temp.p))) }
B.fn<-function(p0,gam){ temp.p = p.fn(p0,gam); return((2)/(temp.p*(1-temp.p))) }
C.fn<-function(p0,gam){ temp.p = p.fn(p0,gam); return((as.numeric(gam>0)-temp.p)^(-1)) }
#
CheckLossFn = function(p0,diff){diff*p0 - diff*as.numeric(diff<0)}
#
dlm_df = function(y, model, df, dim.df, s.priors = list(l0=1,S0=10), just.lik=FALSE){
  ### Gets the Time Series Length / Replicate number
  y = check_ts(y)
  TT = nrow(y)
  ### Gets the State Parameter dimension and Prior Distribution Parameters
  m0 = model$m0
  C0 = model$C0
  l0 = s.priors$l0
  S0 = s.priors$S0
  n = length(m0)
  ### Constructs F and G
  FF = model$FF
  GG = model$GG
  ### Variable Saving
  ### Posterior Distribution
  m = matrix(0,TT,n)
  C = array(0,c(TT,n,n))
  ### Predictive State Distribution
  a = matrix(0,TT,n)
  R = array(0,dim = c(TT,n,n))
  P = array(0,dim = c(TT,n,n))
  W = array(0,dim = c(TT,n,n))
  ### One-Step Ahead Forecast
  f = matrix(0,TT,1)
  Q = array(0,c(TT,1,1))
  inv.Q = array(0,c(TT,1,1))
  ### Regression Variables
  e = matrix(0,TT,1)
  A = array(0,c(TT,n,1))
  ### Sample Variance
  S = vector("numeric",TT)
  l = vector("numeric",TT)

  # Prior Dim Check
  m0 = matrix(m0,n,1)
  C0 = matrix(C0,n,n)
  ### Discount Factor Blocking
  df.mat = make_df_mat(df,dim.df,n)

  ### First Update
  ### One-step state forecast
  a[1,]  = GG[,,1] %*% m0
  P[1,,] = GG[,,1] %*% C0 %*% t(GG[,,1])
  W[1,,] = df.mat * P[1,,]
  R[1,,] = P[1,,] + W[1,,]
  ### One-step ahead forecast
  f[1,] = t(FF[,1]) %*% a[1,]
  Q[1,,] = as.matrix(1 + t(FF[,1]) %*% R[1,,] %*% FF[,1],1,1)
  inv.Q[1,,] = chol2inv(chol(Q[1,,]))
  ### Auxilary Variables
  e[1,]  = as.matrix(y[1,] - f[1,],1,1)
  A[1,,] = R[1,,] %*% FF[,1] %*% inv.Q[1,,]
  ### Variance update
  l[1] = l0 + 1
  S[1] = l0 * S0 / l[1] + (t(e[1,]) %*% inv.Q[1,,] %*% e[1,] / l[1])
  ### Posterior Distribution
  m[1,]  = a[1,] + as.matrix(A[1,,],n,1) %*% e[1,]
  C[1,,] = R[1,,] - as.matrix(A[1,,],n,1) %*% Q[1,,] %*% t(A[1,,])
  C[1,,] = (C[1,,] + t(C[1,,]))/2

  for(i in 2:TT){
    ### One-step state forecast
    a[i,]  = GG[,,i] %*% m[i-1,]
    P[i,,] = GG[,,i] %*% C[i-1,,] %*% t(GG[,,i])
    W[i,,] = df.mat * P[i,,]
    R[i,,] = P[i,,] + W[i,,]
    ### One-step ahead forecast
    f[i,] = t(FF[,i]) %*% a[i,]
    Q[i,,] = matrix(1 + t(FF[,i])%*% R[i,,]%*% FF[,i],1,1)
    inv.Q[i,,] = chol2inv(chol(Q[i,,]))
    ### Auxilary Variables
    e[i,]  = as.matrix(y[i,] - f[i,],1,1)
    A[i,,] = as.matrix(R[i,,] %*% FF[,i] %*% inv.Q[i,,],n,1)
    ### Variance update
    l[i] = l[i-1] + 1
    S[i] = l[i-1] * S[i-1] / l[i] + (t(e[i,]) %*% inv.Q[i,,] %*% e[i,] / l[i])
    ### Posterior Distribution
    m[i,]  = a[i,] + as.matrix(A[i,,],n,1) %*% e[i,]
    C[i,,] = R[i,,] - as.matrix(A[i,,],n,1) %*% Q[i,,] %*% t(as.matrix(A[i,,],n,1))
    C[i,,] = (C[i,,] + t(C[i,,]))/2
  }

  ### Adjust By Variance
  R[1,,] = S0 * R[1,,]
  Q[1,,]   = S0 * Q[1,,]
  C[1,,]   = S[1] * C[1,,]
  for(i in 2:TT){
    R[i,,] = S[i-1] * R[i,,]
    Q[i,,]   = S[i-1] * Q[i,,]
    C[i,,]   = S[i] * C[i,,]
  }

  # Calculate Log-Likelihood
  det.Q = log(abs(Q[1,,])) ; llik = lgamma((l0+1)/2)-lgamma(l0/2)-log(pi*l0)/2-det.Q/2-(l0+1)*log(1+t(e[1,])%*%inv.Q[1,,]%*%e[1,]/l0)/2
  for(t in 2:TT){
    det.Q = log(abs(Q[t,,]))
    llik = llik + lgamma((l[t-1]+1)/2)-lgamma(l[t-1]/2)-log(pi*l[t-1])/2-det.Q/2-(l[t-1]+1)*log(1+t(e[t,])%*%inv.Q[t,,]%*%e[t,]/l[t-1])/2
  }
  if(just.lik){
    return(list(llik = llik))
  }

  ## SMOOTHING
  ### Initializes recursive relations
  sa = matrix(0,TT,n)
  sR = array(0, dim = c(TT,n,n))
  ### Runs the recursive equations
  sa[TT,]  = m[TT,]
  sR[TT,,] = C[TT,,]
  for(k in 1:(TT-1)){
  ### Computes the Auxilary recursion Variable B
    B = C[TT-k,,] %*% t(GG[,,i]) %*% solve(R[TT-k+1,,])
    sa[TT-k,] = m[TT-k,] + B %*% (sa[TT-k+1,] - a[TT-k+1,])
    sR[TT-k,,] = C[TT-k,,] + B %*% (sR[TT-k+1,,] - R[TT-k+1,,]) %*% t(B)
  }
  ### Adjusts the variance update
  for(k in 1:TT){
    sR[TT-k,,] = S[TT] * sR[TT-k,,] / S[TT-k]
  }
  return(list(fm = m, fC = C, m = sa, C = sR,model = model, s = S, n = l))
}
#
make_df_mat = function(df,dim.df,n){
  if(sum(dim.df)!=n){ stop("sum of component dimensions given in dim.df does not match m0") }
  if(length(df)!=length(dim.df)){ stop("length of component discount factors does not match length of component dimensions") }
  dfs = rep(df,dim.df)
  n.dfs = length(dim.df)
  ind.dfs = c(0,sapply(1:length(dim.df),function(x){sum(dim.df[1:x])}),n)
  df.mat = matrix(0,n,n)
  for(j in 1:n.dfs){
    df.mat[(ind.dfs[j]+1):ind.dfs[(j+1)],(ind.dfs[j]+1):ind.dfs[(j+1)]] = (1-dfs[ind.dfs[(j+1)]])/dfs[ind.dfs[(j+1)]]
  }
  return(df.mat)
}
#
check_mod = function(model){
  if(dlm::is.dlm(model)){
    model = dlmMod(model)
  }
  if(!is.vector(model$m0)){
    if(ncol(model$m0) != 1){
      stop("m0 must be a vector or a matrix with 1 column")
      }
    }
  p = length(model$m0)
  model$C0 = as.matrix(model$C0)
  if(p != dim(model$C0)[1] & p != dim(model$C0)[2]){
    stop("C0 must be a square matrix matching the dimension of m0")
    }
  if(!all.equal(model$C0, t(model$C0)) | !all(eigen(model$C0)$values >= 0)){
    stop("C0 must be a covariance matrix")
  }
  if(!is.vector(model$FF)){
    if(nrow(model$FF) != p){
      stop("FF must be a vector of length matching the dimension of m0, or a matrix with number of rows matching the dimension of m0")
    }
  }else{
    if(length(model$FF) != p){
      stop("FF must be a vector of length matching the dimension of m0, or a matrix with number of rows matching the dimension of m0")
    }
  }
  if(is.null(dim(model$GG)[3])){
    model$GG = as.matrix(model$GG)
  }else{
    if(is.na(dim(model$GG)[3])){
      model$GG = as.matrix(model$GG)
    }else{
      model$GG = as.array(model$GG)
    }
  }
  if(p != dim(model$GG)[1] & p != dim(model$GG)[2]){
    stop("GG must be a square matrix matching the dimension of m0, or an array with first two dimensions matching the dimension of m0")
  }
  model$m0 = as.matrix(model$m0)
  model$FF = as.matrix(model$FF)
  return(model)
}
#
check_logics = function(gam.init,sig.init,fix.gamma,fix.sigma,dqlm.ind){
  retval <- NULL
  retval$gam.init = gam.init
  retval$fix.gamma = fix.gamma
  retval$dqlm.ind = dqlm.ind
  if(dqlm.ind){
    if(gam.init!=0 | !fix.gamma){
      retval$gam.init <- gam.init <- 0
      retval$fix.gamma <- fix.gamma <- TRUE
    }
  }else{
    if(gam.init==0 && fix.gamma==TRUE){
      retval$dqlm.ind = TRUE
    }
  }
  if(fix.gamma & is.na(gam.init)){ stop("when fix.gamma = TRUE, gam.init must be specified") }
  if(fix.sigma & is.na(sig.init)){ stop("when fix.sigma = TRUE, sig.init must be specified") }
  return(retval)
}
#
check_ts = function(dat){
  dat = as.matrix(dat)
  if(all(dim(dat)>1)){
    stop("data must be univariate time-series")
  }
  if(dim(dat)[1]<dim(dat)[2]){
    dat = t(dat)
  }
  return(invisible(dat))
}
#
is.exdqlm = function(m){ return(inherits(m,"exdqlm")) }

parameters_path <- resolve_shared_input_path(
  env_key = "UNIV_PARAMETERS_TXT",
  shared_rel = file.path("parameters", "parameters.txt"),
  default_path = "/data/muscat_data/jaguir26/projects/Project/Input/exAL/parameters/parameters.txt",
  label = "UNIV parameters file",
  shared_root = UNIV_SHARED_INPUT_ROOT
)

# Check if the file exists
if (!file.exists(parameters_path)) {
  stop("The parameters file does not exist at the specified path: ", parameters_path)
}

lines <- readLines(parameters_path)

# Check if the lines variable is empty or not as expected
if (length(lines) == 0) {
  stop("No content found in the parameters file: ", parameters_path)
}

# Process each line and assign variables
for (line in lines) {
  # Remove leading and trailing whitespaces
  line <- trimws(line)
  
  # Skip empty lines and comments
  if (nchar(line) == 0 || grepl("^#", line)) next
  
  # Evaluate and assign
  eval(parse(text = line))
}
#
dlm_df = function(y, model, df, dim.df, s.priors = list(l0=1,S0=10), just.lik=FALSE){
  
  ### Gets the Time Series Length / Replicate number
  TT = length(y)
  ### Gets the State Parameter dimension and Prior Distribution Parameters
  m0 = model$m0
  C0 = model$C0
  l0 = s.priors$l0
  S0 = s.priors$S0
  n = length(m0)
  ### Constructs F and G
  FF = model$FF
  GG = model$GG
  ### Variable Saving
  ### Posterior Distribution
  m = matrix(0,TT,n)
  C = array(0,c(TT,n,n))
  ### Predictive State Distribution
  a = matrix(0,TT,n)
  R = array(0,dim = c(TT,n,n))
  P = array(0,dim = c(TT,n,n))
  W = array(0,dim = c(TT,n,n))
  ### One-Step Ahead Forecast
  f = matrix(0,TT,1)
  Q = array(0,c(TT,1,1))
  inv.Q = array(0,c(TT,1,1))
  ### Regression Variables
  e = matrix(0,TT,1)
  A = array(0,c(TT,n,1))
  ### Sample Variance
  S = vector("numeric",TT)
  l = vector("numeric",TT)
  
  # Prior Dim Check
  m0 = matrix(m0,n,1)
  C0 = matrix(C0,n,n)
  ### Discount Factor Blocking
  df.mat = make_df_mat(df,dim.df,n)
  
  ### First Update
  ### One-step state forecast
  a[1,]  = GG[,,1] %*% m0
  P[1,,] = GG[,,1] %*% C0 %*% t(GG[,,1])
  W[1,,] = df.mat * P[1,,]
  R[1,,] = P[1,,] + W[1,,]
  ### One-step ahead forecast
  f[1,] = t(FF[,,1]) %*% a[1,]
  Q[1,,] = as.matrix(1 + t(FF[,,1]) %*% R[1,,] %*% FF[,,1],1,1)
  inv.Q[1,,] = chol2inv(chol(Q[1,,]))
  ### Auxilary Variables
  e[1,]  = as.matrix(y[1] - f[1,],1,1)
  A[1,,] = R[1,,] %*% FF[,,1] %*% inv.Q[1,,]
  ### Variance update
  l[1] = l0 + 1
  S[1] = l0 * S0 / l[1] + (t(e[1,]) %*% inv.Q[1,,] %*% e[1,] / l[1])
  ### Posterior Distribution
  m[1,]  = a[1,] + as.matrix(A[1,,],n,1) %*% e[1,]
  C[1,,] = R[1,,] - as.matrix(A[1,,],n,1) %*% Q[1,,] %*% t(A[1,,])
  C[1,,] = (C[1,,] + t(C[1,,]))/2
  
  for(i in 2:TT){
    ### One-step state forecast
    a[i,]  = GG[,,i] %*% m[i-1,]
    P[i,,] = GG[,,i] %*% C[i-1,,] %*% t(GG[,,i])
    W[i,,] = df.mat * P[i,,]
    R[i,,] = P[i,,] + W[i,,]
    ### One-step ahead forecast
    f[i,] = t(FF[,,i]) %*% a[i,]
    Q[i,,] = matrix(1 + t(FF[,,i])%*% R[i,,]%*% FF[,,i],1,1)
    inv.Q[i,,] = chol2inv(chol(Q[i,,]))
    ### Auxilary Variables
    e[i,]  = as.matrix(y[i] - f[i,],1,1)
    A[i,,] = as.matrix(R[i,,] %*% FF[,,i] %*% inv.Q[i,,],n,1)
    ### Variance update
    l[i] = l[i-1] + 1
    S[i] = l[i-1] * S[i-1] / l[i] + (t(e[i,]) %*% inv.Q[i,,] %*% e[i,] / l[i])
    ### Posterior Distribution
    m[i,]  = a[i,] + as.matrix(A[i,,],n,1) %*% e[i,]
    C[i,,] = R[i,,] - as.matrix(A[i,,],n,1) %*% Q[i,,] %*% t(as.matrix(A[i,,],n,1))
    C[i,,] = (C[i,,] + t(C[i,,]))/2
  }
  
  ### Adjust By Variance
  R[1,,] = S0 * R[1,,]
  Q[1,,]   = S0 * Q[1,,]
  C[1,,]   = S[1] * C[1,,]
  for(i in 2:TT){
    R[i,,] = S[i-1] * R[i,,]
    Q[i,,]   = S[i-1] * Q[i,,]
    C[i,,]   = S[i] * C[i,,]
  }
  
  # Calculate Log-Likelihood
  det.Q = log(abs(Q[1,,])) ; llik = lgamma((l0+1)/2)-lgamma(l0/2)-log(pi*l0)/2-det.Q/2-(l0+1)*log(1+t(e[1,])%*%inv.Q[1,,]%*%e[1,]/l0)/2
  for(t in 2:TT){
    det.Q = log(abs(Q[t,,]))
    llik = llik + lgamma((l[t-1]+1)/2)-lgamma(l[t-1]/2)-log(pi*l[t-1])/2-det.Q/2-(l[t-1]+1)*log(1+t(e[t,])%*%inv.Q[t,,]%*%e[t,]/l[t-1])/2
  }
  if(just.lik){
    return(list(llik = llik))
  }
  
  ## SMOOTHING
  ### Initializes recursive relations
  sa = matrix(0,TT,n)
  sR = array(0, dim = c(TT,n,n))
  ### Runs the recursive equations
  sa[TT,]  = m[TT,]
  sR[TT,,] = C[TT,,]
  for(k in 1:(TT-1)){
    ### Computes the Auxilary recursion Variable B
    B = C[TT-k,,] %*% t(GG[,,i]) %*% solve(R[TT-k+1,,])
    sa[TT-k,] = m[TT-k,] + B %*% (sa[TT-k+1,] - a[TT-k+1,])
    sR[TT-k,,] = C[TT-k,,] + B %*% (sR[TT-k+1,,] - R[TT-k+1,,]) %*% t(B)
  }
  ### Adjusts the variance update
  for(k in 1:TT){
    sR[TT-k,,] = S[TT] * sR[TT-k,,] / S[TT-k]
  }
  return(list(fm = m, fC = C, m = sa, C = sR,model = model, s = S, n = l))
}
#
make_df_mat = function(df,dim.df,n){
  if(sum(dim.df)!=n){ stop("sum of component dimensions given in dim.df does not match m0") }
  if(length(df)!=length(dim.df)){ stop("length of component discount factors does not match length of component dimensions") }
  dfs = rep(df,dim.df)
  n.dfs = length(dim.df)
  ind.dfs = c(0,sapply(1:length(dim.df),function(x){sum(dim.df[1:x])}),n)
  df.mat = matrix(0,n,n)
  for(j in 1:n.dfs){
    df.mat[(ind.dfs[j]+1):ind.dfs[(j+1)],(ind.dfs[j]+1):ind.dfs[(j+1)]] = (1-dfs[ind.dfs[(j+1)]])/dfs[ind.dfs[(j+1)]]
  }
  return(df.mat)
}
#
make_df_mat_k = function(df,dim.df,n,k){
  if(sum(dim.df)!=n){ stop("sum of component dimensions given in dim.df does not match m0") }
  if(length(df)!=length(dim.df)){ stop("length of component discount factors does not match length of component dimensions") }
  dfs = rep(df,dim.df)
  n.dfs = length(dim.df)
  ind.dfs = c(0,sapply(1:length(dim.df),function(x){sum(dim.df[1:x])}),n)
  df.mat = matrix(0,n,n)
  for(j in 1:n.dfs){
    df.mat[(ind.dfs[j]+1):ind.dfs[(j+1)],(ind.dfs[j]+1):ind.dfs[(j+1)]] = (1-dfs[ind.dfs[(j+1)]]^k)/dfs[ind.dfs[(j+1)]]^k
  }
  return(df.mat)
}
#
H_t_k_r <- function(GG, t, k, r){
  n <- dim(GG)[1]
  I <- diag(n)
  for (s in (t+k-r):(t+k)) {
    I <- GG[,,s] %*% I   
  }
  return(I)
}
#
# Function to estimate log density using KDE for univariate data
estimate_log_density_kde_univariate <- function(data, points) {
  kde_result <- kde(data)
  density_estimates <- predict(kde_result, x = points)
  log_density <- log(density_estimates + .Machine$double.eps*100)  # Add small value to avoid log(0)
  return(log_density)
}
#
# Function to estimate the expectation term for univariate data
estimate_expectation_term_univariate <- function(sample_from_p, sample_size) {
  # Generate a sample from the standard normal distribution
  sample_from_normal <- rnorm(sample_size)
  
  # Estimate log density of p at points sampled from the standard normal distribution
  log_density_estimates <- estimate_log_density_kde_univariate(sample_from_p, sample_from_normal)
  
  # Compute the Monte Carlo estimate of the expectation
  expectation_estimate <- mean(log_density_estimates)
  
  return(expectation_estimate)
}
#
# Function to estimate the KL divergence D_KL(N(0, 1) || p) for univariate data
estimate_kl_divergence_univariate_normal_to_p <- function(sample_from_p, sample_size) {
  # Estimate the expectation term
  expectation_term <- estimate_expectation_term_univariate(sample_from_p, sample_size)
  
  # Compute the KL divergence
  kl_divergence <- -0.5 * log(2 * pi) - 0.5 - expectation_term
  
  return(kl_divergence)
}
#
# Function to estimate KL divergence using k-NN with entropy package for multivariate data
estimate_kl_divergence_knn_entropy <- function(sample_from_p, sample_size, k = 200) {
  # Generate a sample from the multivariate standard normal distribution
  sample_from_normal <- matrix(rnorm(sample_size * ncol(sample_from_p)), ncol = ncol(sample_from_p))
  
  # Estimate KL divergence using entropy package's KL.div function
  kl_divergence <- KL.divergence(sample_from_p, sample_from_normal, k = k)
  
  # Return only the final estimate
  return(tail(kl_divergence, n = 1))
}
#
# Unified function to estimate KL divergence based on the input sample
estimate_kl_divergence <- function(sample, sample_size = 10000) {
  # Check if the sample is univariate or multivariate
  if (is.vector(sample) || ncol(sample) == 1) {
    # Univariate case
    if (is.vector(sample)) {
      sample_from_p <- sample
    } else {
      sample_from_p <- sample[, 1]
    }
    
    # Estimate the KL divergence using the KDE-based method
    estimated_kl_divergence <- estimate_kl_divergence_univariate_normal_to_p(sample_from_p, sample_size)
    
  } else {
    # Multivariate case
    sample_from_p <- sample
    
    # Estimate the KL divergence using the k-NN based method with entropy package
    estimated_kl_divergence <- estimate_kl_divergence_knn_entropy(sample_from_p, sample_size, k = 100)
  }
  
  # Return the estimate
  return(estimated_kl_divergence)
}
#
# Function to estimate differential entropy using KDE for univariate data
estimate_differential_entropy_kde_univariate <- function(data) {
  kde_result <- kde(data)
  estimates <- kde_result$estimate
  estimates[estimates <= 0] <- .Machine$double.eps*100 # Prevent log(0) issues
  log_estimates <- log(estimates)
  log_estimates[!is.finite(log_estimates)] <- 0 # Handle non-finite values
  entropy_estimate <- -sum(estimates * log_estimates) * diff(kde_result$eval.points)[1]
  return(entropy_estimate)
}
#
# Function to estimate differential entropy using KDE for multivariate data
estimate_differential_entropy_kde_multivariate <- function(data) {
  kde_result <- kde(data)
  estimates <- kde_result$estimate
  estimates[estimates <= 0] <- .Machine$double.eps*100 # Prevent log(0) issues
  log_estimates <- log(estimates)
  log_estimates[!is.finite(log_estimates)] <- 0 # Handle non-finite values
  entropy_estimate <- -sum(estimates * log_estimates) * prod(diff(kde_result$eval.points[[1]]))
  return(entropy_estimate)
}
#
# Function to estimate the KL divergence D_KL(p || N(0, I)) for univariate data
estimate_kl_divergence_univariate <- function(data) {
  # Estimate the differential entropy H(p)
  H_p <- estimate_differential_entropy_kde_univariate(data)
  
  # Compute the expected value of the squared norm of the vectors
  E_p_x2 <- mean(data^2)
  
  # Dimensionality is 1 for univariate data
  k <- 1
  
  # Compute the KL divergence
  kl_divergence <- -H_p + (k / 2) * log(2 * pi) + (1 / 2) * E_p_x2
  
  return(kl_divergence)
}
#
# Function to estimate the KL divergence D_KL(p || N(0, I)) for multivariate data
estimate_kl_divergence_multivariate <- function(data) {
  # Estimate the differential entropy H(p)
  H_p <- estimate_differential_entropy_kde_multivariate(data)
  
  # Dimensionality of the vectors
  k <- ncol(data)
  
  # Compute the expected value of the squared norm of the vectors
  E_p_xTx <- mean(rowSums(data^2))
  
  # Compute the KL divergence
  kl_divergence <- -H_p + (k / 2) * log(2 * pi) + (1 / 2) * E_p_xTx
  
  return(kl_divergence)
}
#
# Wrapper function for any sample
compute_kl_divergence <- function(sample) {
  # Ensure the input sample is a matrix
  sample <- as.matrix(sample)
  
  # Determine if the sample is univariate or multivariate
  if (ncol(sample) == 1) {
    kl_divergence <- estimate_kl_divergence_univariate(sample)
  } else {
    kl_divergence <- estimate_kl_divergence_multivariate(sample)
  }
  
  return(kl_divergence)
}
#

#####################################################
#####################################################
#####################################################
#####################################################

# Strict issued-data preparation is opt-in; all existing input behavior is retained below.
if (nzchar(Sys.getenv("CALIBRATION_INPUT_SPEC", ""))) {
  .calibration_input_env <- new.env(parent = baseenv())
  sys.source(file.path(Sys.getenv("CALIBRATION_CODE_ROOT", getwd()), "R", "calibration", "quantile_inputs.R"), envir = .calibration_input_env)
  .calibration_quantile_inputs <- .calibration_input_env$calibration_quantile_load_opt_in(
    Sys.getenv("CALIBRATION_INPUT_SPEC"),
    paste0(if (isTRUE(UNIV_AL_MODE)) "AL" else "exAL", "-U-T1"), scale_contract = UNIV_LEGACY_SCALE_CONTRACT)
  list2env(.calibration_quantile_inputs$legacy_frame, envir = environment())
} else {
# Read and process ELI_lon data
ELI_lon <- read.csv(resolve_covariate_path(
  env_key = "UNIV_COV1_ELI_CSV",
  covariates_dir = UNIV_COVARIATES_DIR,
  pattern = "ELI",
  default_path = "/data/muscat_data/jaguir26/projects/Project/Input/exAL/covariates/cov_1_ELI.csv",
  label = "UNIV covariate ELI"
))
merged_sst_data <- read.csv(resolve_covariate_path(
  env_key = "UNIV_COV2_ONI_CSV",
  covariates_dir = UNIV_COVARIATES_DIR,
  pattern = "ONI",
  default_path = "/data/muscat_data/jaguir26/projects/Project/Input/exAL/covariates/cov_2_ONI.csv",
  label = "UNIV covariate ONI"
))
ELI_lon$time <- as.Date(ELI_lon$time)
adjustment_years <- 170
ELI_lon$time <- ELI_lon$time - lubridate::years(adjustment_years)

CFSToCMS_CONVERSION_FACTOR = 0.0283168466
load_univ_usgs_daily <- function() {
  local_candidates <- c(
    trimws(Sys.getenv("UNIV_USGS_DAILY_CSV", "")),
    if (nzchar(UNIV_SHARED_INPUT_ROOT)) file.path(UNIV_SHARED_INPUT_ROOT, "usgs", "usgs_daily.csv") else ""
  )
  local_candidates <- unique(local_candidates[nzchar(local_candidates)])

  for (candidate in local_candidates) {
    if (!file.exists(candidate)) {
      next
    }
    if (exists("family_shared_read_usgs_daily", inherits = TRUE)) {
      return(family_shared_read_usgs_daily(candidate, min_date = as.Date("1979-01-01")))
    }
    usgs_df <- read.csv(candidate, stringsAsFactors = FALSE, check.names = FALSE)
    date_col <- if ("Date" %in% names(usgs_df)) "Date" else if ("date" %in% names(usgs_df)) "date" else NA_character_
    timestamp_col <- if ("timestamp" %in% names(usgs_df)) "timestamp" else date_col
    if (is.na(date_col) || is.na(timestamp_col)) {
      next
    }
    usgs_df$Date <- as.Date(usgs_df[[date_col]])
    usgs_df$timestamp <- as.Date(usgs_df[[timestamp_col]])
    discharge_cms <- suppressWarnings(as.numeric(usgs_df$discharge_cms))
    if (!any(is.finite(discharge_cms))) {
      discharge_cms <- suppressWarnings(as.numeric(usgs_df$X_00060_00003)) * CFSToCMS_CONVERSION_FACTOR
    }
    out <- data.frame(
      Date = as.Date(usgs_df$Date),
      timestamp = as.Date(usgs_df$timestamp),
      time = as.Date(usgs_df$timestamp),
      discharge_cms = discharge_cms,
      X_00060_00003 = discharge_cms / CFSToCMS_CONVERSION_FACTOR,
      data0 = log(discharge_cms + 1),
      stringsAsFactors = FALSE
    )
    out <- out[is.finite(out$discharge_cms) & !is.na(out$timestamp), , drop = FALSE]
    out <- out[out$timestamp > as.Date("1979-01-01"), , drop = FALSE]
    rownames(out) <- NULL
    if (nrow(out) > 0L) {
      return(out)
    }
  }

  read_nwis <- get0("readNWISdv", mode = "function", inherits = TRUE)
  if (!is.null(read_nwis)) {
    data_usgs_r <- read_nwis(siteNumbers = site_code[1], parameterCd = "00060", statCd = "00003")
    out <- data_usgs_r %>%
      mutate(
        timestamp = as.Date(Date),
        discharge_cms = X_00060_00003 * CFSToCMS_CONVERSION_FACTOR,
        data0 = log(discharge_cms + 1)
      ) %>%
      filter(timestamp > as.Date("1979-01-01"))
    out$time <- out$timestamp
    return(out)
  }

  stop(
    paste(
      "UNIV USGS daily history is not available locally and readNWISdv() is unavailable.",
      "Provide UNIV_USGS_DAILY_CSV or UNIV_SHARED_INPUT_ROOT with usgs/usgs_daily.csv."
    ),
    call. = FALSE
  )
}

San_Lorenzo_Daily_USGS_R <- load_univ_usgs_daily()

resolve_run_dates <- function(prefix, forecast_dates) {
  read_env_date <- function(key) {
    raw <- trimws(Sys.getenv(key, ""))
    if (!nzchar(raw)) return(as.Date(NA))
    suppressWarnings(as.Date(raw))
  }

  cutoff_date <- read_env_date(sprintf("%s_CUTOFF_DATE", prefix))
  forecast_start_date <- read_env_date(sprintf("%s_FORECAST_START_DATE", prefix))

  if (!is.na(cutoff_date) && is.na(forecast_start_date)) {
    forecast_start_date <- cutoff_date + 1
  }
  if (is.na(cutoff_date) && !is.na(forecast_start_date)) {
    cutoff_date <- forecast_start_date - 1
  }

  if (is.na(forecast_start_date)) {
    valid_dates <- forecast_dates[!is.na(forecast_dates)]
    if (length(valid_dates) > 0L) {
      forecast_start_date <- min(valid_dates)
    }
  }
  if (is.na(cutoff_date) && !is.na(forecast_start_date)) {
    cutoff_date <- forecast_start_date - 1
  }
  if (is.na(forecast_start_date) || is.na(cutoff_date)) {
    stop(
      sprintf(
        "%s could not resolve cutoff/forecast start dates from env or forecast data.",
        prefix
      ),
      call. = FALSE
    )
  }
  list(cutoff_date = cutoff_date, forecast_start_date = forecast_start_date)
}

select_future_window <- function(df, time_col, value_col, start_date, horizon, label) {
  if (!nrow(df)) {
    stop(sprintf("%s has no rows.", label), call. = FALSE)
  }
  df[[time_col]] <- as.Date(df[[time_col]])
  df <- df[order(df[[time_col]]), , drop = FALSE]

  n_needed <- as.integer(horizon)
  if (!is.finite(n_needed) || n_needed < 1L) {
    stop(sprintf("%s invalid horizon: %s", label, as.character(horizon)), call. = FALSE)
  }

  idx <- which(df[[time_col]] >= start_date)
  if (!length(idx)) {
    warning(
      sprintf(
        "%s has no rows at/after %s; using persistence from last available value.",
        label,
        as.character(start_date)
      ),
      call. = FALSE
    )
    start_idx <- nrow(df)
  } else {
    start_idx <- idx[[1L]]
  }
  end_idx <- start_idx + n_needed - 1L
  end_obs <- min(end_idx, nrow(df))

  out <- df[start_idx:end_obs, c(time_col, value_col), drop = FALSE]
  colnames(out) <- c("time", value_col)

  if (nrow(out) < n_needed) {
    n_pad <- n_needed - nrow(out)
    last_time <- as.Date(out$time[[nrow(out)]])
    last_val <- out[[value_col]][[nrow(out)]]
    pad <- data.frame(
      time = seq(last_time + 1, by = "day", length.out = n_pad),
      stringsAsFactors = FALSE
    )
    pad[[value_col]] <- rep(last_val, n_pad)
    out <- rbind(out, pad[, c("time", value_col), drop = FALSE])
    warning(
      sprintf(
        "%s horizon short by %d rows; extended with persistence.",
        label,
        n_pad
      ),
      call. = FALSE
    )
  }
  out
}

###########################################################################################
####################################### Forecasts ######################################### 
###########################################################################################
nws_forecast <- read.csv(resolve_shared_input_path(
  env_key = "UNIV_NWS_FORECAST_CSV",
  shared_rel = file.path("forecasts", "nws_forecast.csv"),
  default_path = "/data/muscat_data/jaguir26/project1_ucsc_phd/nws_forecast.csv",
  label = "UNIV NWS forecast CSV",
  shared_root = UNIV_SHARED_INPUT_ROOT
))
nws_forecast <- univar_legacy_transform_flow_frame_cols(
  nws_forecast,
  context_label = "nws_forecast",
  scale_contract = UNIV_LEGACY_SCALE_CONTRACT
)
num_ens_nws <- dim(nws_forecast)[2]-1

glofas_forecast <- read.csv(resolve_shared_input_path(
  env_key = "UNIV_GLOFAS_FORECAST_CSV",
  shared_rel = file.path("forecasts", "glofas_forecast.csv"),
  default_path = "/data/muscat_data/jaguir26/project1_ucsc_phd/weighted_time_series.csv",
  label = "UNIV GloFAS forecast CSV",
  shared_root = UNIV_SHARED_INPUT_ROOT
))
glofas_forecast$target_date <- as.Date(glofas_forecast$target_date)
run_dates <- resolve_run_dates(prefix = "UNIV", forecast_dates = glofas_forecast$target_date)
glofas_forecast <- glofas_forecast[glofas_forecast$target_date >= run_dates$forecast_start_date, , drop = FALSE]
if (!nrow(glofas_forecast)) {
  stop("UNIV GloFAS forecast has no rows at/after forecast start date.", call. = FALSE)
}
glofas_forecast <- univar_legacy_transform_flow_frame_cols(
  glofas_forecast,
  context_label = "glofas_forecast",
  scale_contract = UNIV_LEGACY_SCALE_CONTRACT
)

num_ens_glofas <- dim(glofas_forecast)[2]-1

ensembles <- list(glofas_forecast[,-c(1)], nws_forecast[,-c(1)])
J <- length(ensembles)
num_mem <- rep(NA_real_, J)
ranges <- rep(NA_real_, J)
for(j in 1:J){
  num_mem[j] <- dim(ensembles[[j]])[2]
  ranges[j] <- dim(ensembles[[j]])[1]
}
forecast_horizon <- as.integer(ranges[[1L]])
if (!is.finite(forecast_horizon) || forecast_horizon < 1L) {
  stop("UNIV invalid forecast horizon inferred from ensembles.", call. = FALSE)
}

row_means_list <- vector("list", J + 1)
row_means_list[[1]] <- rep(NA_real_, forecast_horizon)
for (j in 1:J) {
  row_means_list[[j + 1]] <- rep(NA_real_, forecast_horizon)
  row_means_list[[j + 1]][1:ranges[j]] <- rowMeans(ensembles[[j]])
}
mean_forecast <- do.call(rbind, row_means_list)

###########################################################################################
####################################### Covs, Retros, More ################################ 
###########################################################################################

#########
## PPT ##
#########
file_path <- resolve_covariate_path(
  env_key = "UNIV_PPT_CSV",
  covariates_dir = UNIV_COVARIATES_DIR,
  pattern = "PPT|PRECIP",
  default_path = "/data/muscat_data/jaguir26/project1_ucsc_phd/prism_precipitation_santa_cruz_1987_2023.csv",
  label = "UNIV precipitation covariate"
)
ppt_data <- read_csv_compat(file_path)
ppt_data$Date <- as.Date(ppt_data$Date)
colnames(ppt_data) <- c('time','ppt')
X_ppt <- ppt_data[ppt_data$time <= run_dates$cutoff_date, ]
X_ppt_f <- select_future_window(
  df = ppt_data,
  time_col = "time",
  value_col = "ppt",
  start_date = run_dates$forecast_start_date,
  horizon = forecast_horizon,
  label = "UNIV precipitation covariate"
)

##########
## SOIL ##
##########
csv_file_path <- resolve_covariate_path(
  env_key = "UNIV_SOIL_CSV",
  covariates_dir = UNIV_COVARIATES_DIR,
  pattern = "SOIL",
  default_path = "/data/muscat_data/jaguir26/project1_ucsc_phd/soil_moisture_data/soil_moisture_big_trees_daily_avg_1987_2023.csv",
  label = "UNIV soil covariate"
)
soil_moisture_data <- read.csv(csv_file_path)
soil_moisture_data$Date <- as.Date(soil_moisture_data$Date)
colnames(soil_moisture_data) <- c('time','soil')
X_soil <- soil_moisture_data[soil_moisture_data$time <= run_dates$cutoff_date, ]
X_soil_f <- select_future_window(
  df = soil_moisture_data,
  time_col = "time",
  value_col = "soil",
  start_date = run_dates$forecast_start_date,
  horizon = forecast_horizon,
  label = "UNIV soil covariate"
)

#########
## PCA ##
#########
components_file_path <- resolve_covariate_path(
  env_key = "UNIV_PCA_CSV",
  covariates_dir = UNIV_COVARIATES_DIR,
  pattern = "PCA",
  default_path = "/data/muscat_data/jaguir26/project1_ucsc_phd/pca.csv",
  label = "UNIV PCA covariate"
)
principal_components_df <- read_csv_compat(components_file_path)
principal_components_df$time <- as.Date(principal_components_df$time)
colnames(principal_components_df) <- c('time','Static_PCA')
X_pca <- principal_components_df[principal_components_df$time <= run_dates$cutoff_date, ]
X_pca_f <- select_future_window(
  df = principal_components_df,
  time_col = "time",
  value_col = "Static_PCA",
  start_date = run_dates$forecast_start_date,
  horizon = forecast_horizon,
  label = "UNIV PCA covariate"
)

###########
## Merge ##
###########
X <- merge(X_ppt, X_soil, by = "time")
X <- merge(X, X_pca, by = "time")

X_f <- merge(X_ppt_f, X_soil_f, by = "time")
X_f <- merge(X_f, X_pca_f, by = "time")

#############
## Retrosp ##
#############
data_path <- resolve_shared_input_path(
  env_key = "UNIV_RETROS_CSV",
  shared_rel = file.path("retros", "retros.csv"),
  default_path = "/data/muscat_data/jaguir26/project1_ucsc_phd/retros_2022-12-25.csv",
  label = "UNIV retros CSV",
  shared_root = UNIV_SHARED_INPUT_ROOT
)
streamflow_data <- read_csv_compat(data_path)
time_series_matrix <- as.matrix(streamflow_data[, c('USGS', 'GloFAS', 'NWS3.0')])
timestamps <- as.Date(streamflow_data$Date)
Y_usgs <- data.frame(time = timestamps, time_series_matrix)
all_data <- merge(X, Y_usgs, by = "time")
Y <- t(as.matrix(all_data[, c('USGS')]))
Y[] <- univar_legacy_transform_flow_values_to_internal_scale(
  Y,
  context_label = "retros_response_usgs",
  scale_contract = UNIV_LEGACY_SCALE_CONTRACT
)
TT <- dim(Y)[2]
J <- dim(Y)[1] - 1
timestamps <- all_data[, 'time']


#############################
## Add Constant at the end ##
#############################
feature_path <- Sys.getenv("UNIFIED_COVARIATE_FEATURES_CSV", "")
if (!exists("family_shared_build_featurecov_design_matrices", inherits = TRUE)) {
  stop("family_shared_build_featurecov_design_matrices is unavailable; could not load shared input helpers", call. = FALSE)
}
design <- family_shared_build_featurecov_design_matrices(
  history_df = all_data[, c("ppt", "soil", "Static_PCA"), drop = FALSE],
  forecast_df = X_f[, c("ppt", "soil", "Static_PCA"), drop = FALSE],
  history_dates = all_data[, "time"],
  forecast_dates = X_f[, "time"],
  feature_path = feature_path,
  fill_value = 0
)
X <- design$X
X_f <- design$X_f
cat(sprintf("[univar_legacy] covariate_mode=%s covariate_cols=%d\n", design$mode, ncol(X)))
flush.console()

}

if(use_covariates){
  ending <- "_exAL_synth_DISC_uni"
}else{
  ending <- "_exAL_synth_simp"
}

# Model setup without covariates
s_yy <- sd(Y, na.rm = TRUE)  
m_yy <- mean(Y, na.rm = TRUE) + s_yy*qnorm(p0)
kk <- 0.5 * s_yy
trend.comp <- polytrendMod(1, m0 = m_yy, C0 = kk)
harm <- harmonics
seas.comp <- seasMod(p = 363.5854, h = harm, C0 = 0.5 * kk * diag(2 * length(harm)))
model <- if (inherits(trend.comp, "exdqlm") && inherits(seas.comp, "exdqlm")) {
  trend.comp + seas.comp
} else if (inherits(trend.comp, "dlm") && inherits(seas.comp, "dlm")) {
  get("%+%", envir = asNamespace("dlm"))(trend.comp, seas.comp)
} else {
  stop("trend and seasonal components are not combinable exdqlm/dlm objects.", call. = FALSE)
}
p <- length(model$m0)

idx <- 1:TT
y <- Y[,idx]
TT_sub <- length(idx)
if (identical(Sys.getenv("QUANTILE_SCALE_FACTOR_MODE", "legacy"), "structured_ig")) qph_guard(TT_sub, "U")

if (is.null(nrow(y))) {
  JJJ <- 1
  y <- array(y, c(JJJ, length(y)))
} else {
  JJJ <- nrow(Y)
  y <- array(y, c(JJJ, ncol(y)))
}
#
gam.init <- array(rep(0, JJJ), c(JJJ, 1))
sig.init <- array(rep(1, JJJ), c(JJJ, 1))
PriorSigma <- array(NA_real_, c(JJJ, 2))
PriorGamma <- array(NA_real_, c(JJJ, 3))
verbose <- TRUE

m0 <- c(model$m0, rep(0, p*J))
C0 <- bdiag(model$C0, 0.5 * kk * diag(p*J))
##########################################  
##########################################
df <- c(df_t, df_s1, df_s2, df_s67)
df.discrep <- rep(df,J)
dim.df <- c(1, 2, 2, 2)
k <- 10
##########################################2
##########################################
model_simp <- model
df_simp <- df
dim.df_simp <- dim.df
model_simp$GG <- array(model_simp$GG, c(p, p, TT))
model_simp$FF <- array(model_simp$FF, c(p, 1, TT))
##########################################2
##########################################
df.mat <- make_df_mat(df, dim.df, p)
df.mat.k <- make_df_mat_k(df, dim.df, p, k)

df1 <- c(df_t*lam1, df_s1, df_s2, df_s67)
df.mat_f1 <- make_df_mat(df1, dim.df, p)
df.mat.k_f1 <- make_df_mat_k(df1, dim.df, p, k)
df2 <- c(df_t*lam2, df_s1, df_s2, df_s67)
df.mat_f2 <- make_df_mat(df2, dim.df, p)
df.mat.k_f2 <- make_df_mat_k(df2, dim.df, p, k)


if (J <= 0) {
  ex.df.mat <- df.mat
  ex.df.mat.k <- df.mat.k
} else {
  extra_df.mat <- make_df_mat(df.discrep, c(rep(dim.df,J)), p*J)
  extra_df.mat.k<- make_df_mat_k(df.discrep, c(rep(dim.df,J)), p*J, k)
  
  ex.df.mat <- bdiag(df.mat, extra_df.mat)
  ex.df.mat.k <- bdiag(df.mat.k, extra_df.mat.k)

  ex.df.mat_f_T <- bdiag(df.mat_f1, extra_df.mat)
  ex.df.mat_f_T <- as.matrix(ex.df.mat_f_T)

  ex.df.mat.k_f_T <- bdiag(df.mat.k_f1, extra_df.mat.k)
  ex.df.mat.k_f_T <- as.matrix(ex.df.mat.k_f_T)

  ex.df.mat_f <- bdiag(df.mat_f2, extra_df.mat)
  ex.df.mat_f <- as.matrix(ex.df.mat_f)

  ex.df.mat.k_f <- bdiag(df.mat.k_f2, extra_df.mat.k)
  ex.df.mat.k_f <- as.matrix(ex.df.mat.k_f)

  # Get the dimensions of the input matrices
  n <- nrow(ex.df.mat_f)
  m <- ncol(ex.df.mat_f)
  DF.MAT <- array(0, dim = c(n, m, 2))
  DF.MAT[,,1] <- ex.df.mat_f_T
  DF.MAT[,,2] <- ex.df.mat_f

  DF.MAT_k <- array(0, dim = c(n, m, 2))
  DF.MAT_k[,,1] <- ex.df.mat.k_f_T
  DF.MAT_k[,,2] <- ex.df.mat.k_f

}

create_block_diag <- function(A, n) {
  if (!is.matrix(A)) stop("A must be a matrix.")
  if (!is.numeric(n) || n <= 0 || n != floor(n)) stop("n must be a positive integer.")
  block_diag_matrix <- bdiag(replicate(n, A, simplify = FALSE))
  return(as.matrix(block_diag_matrix))
}

# Discrepancies
A <- model$GG; n <- J+1;
result_GG <- create_block_diag(A, n);
GG <- array(result_GG, dim = c(dim(result_GG)[1], dim(result_GG)[1], TT))
model$GG <- GG

A <- model$FF; n <- J+1;
result_FF <- create_block_diag(A, n);
result_FF[1:p,] <- matrix(model$FF, p, J + 1)
FF <- array(result_FF, c(p*(1 + J), 1 + J, TT))
model$FF <- FF

FF <- model$FF
GG <- model$GG
model$m0 <- m0 
model$C0 <- C0 
ppx <- 0

if (use_covariates) {
  px <- dim(X)[2]
  ppx <- px + 1

  FFx <- array(0, c(dim(FF)[1] + ppx, dim(FF)[2], TT))
  FFx[1:dim(FF)[1],1:dim(FF)[2],] <- FF
  GGx <- array(0, c(dim(GG)[1] + ppx, dim(GG)[2]+ ppx, TT))
  GGx[1:dim(GG)[1],1:dim(GG)[2],] <- GG

  Fx <- rbind(rep(1, J + 1), matrix(0, nrow = px, ncol = J + 1))
  FFx[(dim(FF)[1]+1):dim(FFx)[1],,] <- Fx 

  Gx <- as.matrix(bdiag(lambda, diag(px)))
  Gx <- array(rep(Gx, TT), dim = c(ppx, ppx, TT))
  Gx[1, 2:ppx, ] <- as.matrix(t(X))
  GGx[(dim(GG)[1]+1):dim(GGx)[1],(dim(GG)[2]+1):dim(GGx)[1],] <- Gx

  model$FF <- FFx
  model$GG <- GGx

  extra_df.mat <- make_df_mat(c(df_trans,df_covs), c(1,px), ppx)
  extra_df.mat.k <- make_df_mat_k(c(df_trans,df_covs), c(1,px), ppx, k)

  ex.df.mat <- bdiag(ex.df.mat, extra_df.mat)
  ex.df.mat.k <- bdiag(ex.df.mat.k, extra_df.mat.k)

  model$m0 <- c(model$m0, rep(0, ppx))
  model$C0 <- bdiag(model$C0, 0.1 * kk * diag(ppx))
  
  FF <- model$FF
  GG <- model$GG
}

# Keep the historical native representation unchanged when disabled. When
# enabled, one common beta block is inserted and all matrices are permuted to
# theta,beta,zeta,psi,source discrepancies before entering any VB calculation.
univ_direct_settings <- covariate_direct_settings()
univ_covariate_state <- NULL
if (isTRUE(univ_direct_settings$enabled)) {
  if (!use_covariates) stop("Direct-plus-transfer U requires UNIV_USE_COVARIATES=true", call. = FALSE)
  direct_input_frame <- list(X = X, X_f = X_f)
  if (exists("X_direct_hist", inherits = FALSE)) direct_input_frame$X_direct_hist <- X_direct_hist
  if (exists("X_direct_future", inherits = FALSE)) direct_input_frame$X_direct_future <- X_direct_future
  direct_design <- covariate_direct_inputs(direct_input_frame,
    univ_direct_settings, TT, nrow(X_f), history_candidates = "X", future_candidates = "X_f")
  direct_extension <- univar_quantile_direct_extend(model, X, X_f,
    direct_design$history, direct_design$future, univ_direct_settings,
    base_dim = p, source_names = if (J) paste0("source", seq_len(J)) else character(),
    discount_matrix = ex.df.mat, discount_matrix_k = ex.df.mat.k,
    lambda = lambda, k = k,
    forecast_rule = Sys.getenv("DIRECT_REGRESSION_U_FORECAST_RULE", ""))
  model <- direct_extension$model
  FF <- model$FF; GG <- model$GG
  ex.df.mat <- direct_extension$discount_matrix
  ex.df.mat.k <- direct_extension$discount_matrix_k
  univ_covariate_state <- direct_extension$metadata
}

L = L.fn(p0)
U = U.fn(p0)

#####################################################
#####################################################
#####################################################
#####################################################

###########################################################################################
########### For every j
for (j in 1:(J+1)) {
  if (!is.na(gam.init[j,])) {
    if (gam.init[j,] < L | gam.init[j,] > U) {
      stop(sprintf("gam.init must be between %s and %s for %s quantile", 
                    round(L, 3), round(U, 3), p0))
    }
  } 
}
###########################################################################################
########### For every j
for (j in 1:(J+1)) {
  if (is.na(PriorSigma[j,1]) || is.na(PriorSigma[j,2])) {
    m_sigma = 1
    v_sigma = 1e+10
    PriorSigma[j,1] = (m_sigma^2)/(v_sigma) + 2 
    PriorSigma[j,2] = (m_sigma^3)/(v_sigma) + m_sigma 
  }
}
###########################################################################################
########### For every j
for (j in 1:(J+1)) {
  if (is.na(PriorGamma[j,1]) || is.na(PriorGamma[j,2]) || is.na(PriorGamma[j,3])) {
    PriorGamma[j,1]  = 0
    PriorGamma[j,2]  = 1e+10
    PriorGamma[j,3] = 1
  }
}
###########################################################################################
########### For every j
if (nzchar(Sys.getenv("CALIBRATION_INPUT_SPEC", ""))) {
  .calibration_prior_owner <- new.env(parent = baseenv())
  sys.source(file.path(Sys.getenv("CALIBRATION_CODE_ROOT", getwd()), "R/calibration/prior_controls.R"), .calibration_prior_owner)
  .calibration_prior_result <- .calibration_prior_owner$calibration_quantile_prior_apply(
    PriorSigma, PriorGamma, paste0(if (isTRUE(UNIV_AL_MODE)) "AL" else "exAL", "-U-T1"))
  PriorSigma <- .calibration_prior_result$PriorSigma
  PriorGamma <- .calibration_prior_result$PriorGamma
  .calibration_prior_controls <- .calibration_prior_result$record
  rm(.calibration_prior_owner, .calibration_prior_result)
}
gam0 = gam.init 
sig0 = sig.init 
if (isTRUE(UNIV_AL_MODE)) {
  gam0[,] <- 0
}
###########################################################################################
########### For every j 
E1 <- array(NA_real_, c(J+1,1))
E1[,] <- 1
E2 <- array(NA_real_, c(J+1,1))
E2[,] <- 1
new.gamsig.out = list(E.gam = gam0,
                      V.gam = E1, 
                      E.sigma = sig0, 
                      V.sig = E2,
                      E.inv.sigma = 1/sig0, 
                      E.c2.invb.absgam2.sigma = sig0 * (C.fn(p0, gam0)^2) * (abs(gam0)^2)/B.fn(p0, gam0), 
                      E.c.invb.absgam = C.fn(p0, gam0) * abs(gam0)/B.fn(p0, gam0),  
                      E.c.a.invb.absgam = C.fn(p0, gam0) * A.fn(p0, gam0) * abs(gam0)/B.fn(p0, gam0), 
                      E.a2.invb.inv.sigma = (A.fn(p0,gam0)^2)/(B.fn(p0, gam0) * sig0), 
                      E.invb.inv.sigma = 1/(sig0 * B.fn(p0, gam0)), 
                      E.a.invb.inv.sigma = A.fn(p0, gam0)/(B.fn(p0, gam0) * sig0),
                      E.log.sig.b = log( sig0*B.fn(p0, gam0) ),
                      E.log.sig = log(sig0),
                      E.prior.sig.gam = array(0, c(J+1,1)),
                      entrop = array(0, c(J+1,1))  )
###########################################################################################
########### For every j
E1 <- array(NA_real_, c(J+1,TT_sub))
if (isTRUE(UNIV_AL_MODE)) {
  E1[,] <- 0
} else {
  E1[,] <- truncnorm::etruncnorm(a = 0, b = Inf,  mean = 1, sd = 1)
}
E2 <- array(NA_real_, c(J+1,TT_sub))
if (isTRUE(UNIV_AL_MODE)) {
  E2[,] <- 0
} else {
  E2[,] <- E1[,]^2
}
new.sts.out = list(E.sts = E1, 
                    E.sts2 = E2,
                    tot.entrop = array(0, c(J+1,1)) )
###########################################################################################
########### For every j
E1 <- array(NA_real_, c(J+1,TT_sub))
E1[,] <- 1/sig0
E2 <- array(NA_real_, c(J+1,TT_sub))
E2[,] <- sig0
new.uts.out = list(E.uts = E1, 
                    E.inv.uts = E2,
                    E.log.uts = array(0, c(J+1,1)),
                    tot.entrop = array(0, c(J+1,1)) )
###########################################################################################
########### For every j
init.dlm = dlm_df(colMeans(y), model_simp, df_simp, dim.df_simp, 
                  s.priors = list(l0 = 1, S0 = mean(sig0)), 
                  just.lik = FALSE)
FF_t <- aperm(model_simp$FF, c(2, 1, 3))
multiply_matrices <- function(slice_index) {
  t(FF_t[1,,slice_index]) %*% init.dlm$m[slice_index,]
}
result_list <- lapply(1:TT_sub, multiply_matrices)
result_array <- array(unlist(result_list), dim = c(TT_sub,1))
exps0 = c(result_array) + stats::qnorm(p0, 0, sqrt(init.dlm$s[TT_sub]))
exps0 = t(replicate(J+1, exps0))
new.theta.out = list(exps = exps0, 
                      exps2 = (exps0)^2)
###########################################################################################
iter = 0
conv.count = 0
new.max = Inf
###########################################################################################
########### For every j
seq.gamma = new.gamsig.out$E.gam
seq.sigma = new.gamsig.out$E.sigma
###########################################################################################
update_sts<-function(y, exps,inv.uts,c2.invb.absgam2.sigma,c.invb.absgam,c.a.invb.absgam){
  if (identical(Sys.getenv("QUANTILE_SCALE_FACTOR_MODE", "legacy"), "structured_ig") && !isTRUE(UNIV_AL_MODE)) return(qph_tn_update(y, exps, inv.uts, c2.invb.absgam2.sigma, c.invb.absgam, c.a.invb.absgam))

  nn_local <- length(y)
  if (isTRUE(UNIV_AL_MODE)) {
    z <- rep(0, nn_local)
    return(list(sts.sig2=rep(1, nn_local),sts.mu=z,
                E.sts=z,E.sts2=z,
                tot.entrop = 0))
  }
  s.sig2<-1/(1+c2.invb.absgam2.sigma*inv.uts); s.sig = sqrt(s.sig2)
  s.mu<-s.sig2*(c.invb.absgam*(y-exps)*inv.uts-c.a.invb.absgam)
  #
  E.sts = truncnorm::etruncnorm(a=rep(0,nn_local),b=rep(Inf,nn_local),mean=s.mu,sd=s.sig)
  V.sts = truncnorm::vtruncnorm(a=rep(0,nn_local),b=rep(Inf,nn_local),mean=s.mu,sd=s.sig)
  E.sts2 = s.mu^2 + s.sig2 + s.mu*s.sig*exp(stats::dnorm(-s.mu/s.sig,log = TRUE)-stats::pnorm(s.mu/s.sig,log.p = TRUE))
  return(list(sts.sig2=s.sig2,sts.mu=s.mu,
              E.sts=E.sts,E.sts2=E.sts2,
              # Entropy of N(s.mu, s.sig2) truncated below zero, in nats.
              # z = s.mu/s.sig; the final term is the truncation correction.
              tot.entrop = sum(0.5*log(2*pi*exp(1)*s.sig2) +
                stats::pnorm(s.mu/s.sig, log.p = TRUE) -
                0.5*(s.mu/s.sig)*exp(stats::dnorm(s.mu/s.sig, log = TRUE) -
                  stats::pnorm(s.mu/s.sig, log.p = TRUE)))))
}

Kprime_over_K_half <- function(x) {
  # d log K_nu(x) / d nu at nu=1/2. The scaled API avoids underflow
  # in E1(2*x) and overflow in exp(2*x) before their product is formed.
  expint::expint_E1(2 * x, scale = TRUE)
}

Kprime <- function(x){
  sqrt(pi/(2*x)) * exp(-x) * Kprime_over_K_half(x)
}

gig_entrop <- function(a,b){
  s.ab <- sqrt(a) * sqrt(b)
  # Exact half-order entropy with the cancelling +x/-x terms removed.
  0.5 * (1 + log(2*pi) + log(b) - log(a) - log(s.ab) +
    Kprime_over_K_half(s.ab))
}
###########################################################################################
update_uts<-function(y, exps,exps2,sts,sts2,inv.sigma,a2.invb.inv.sigma,invb.inv.sigma,c.invb.absgam,c2.invb.absgam2.sigma){
  u.lambda = 0.5
  u.psi = as.numeric(a2.invb.inv.sigma + 2*inv.sigma)
  u.chi = as.numeric(invb.inv.sigma*(y^2-2*y*exps+exps2) - 2*c.invb.absgam*sts*(y-exps) + c2.invb.absgam2.sigma*sts2)
  u.psi[!is.finite(u.psi) | u.psi <= 0] <- 1e-6
  u.chi[!is.finite(u.chi) | u.chi <= 0] <- 1e-6

  s.ab <- pmax(sqrt(u.psi) * sqrt(u.chi), 1e-6)
  # Exact GIG(lambda=1/2, chi, psi) moments. These avoid an optional
  # Bessel-ratio dependency and cancellation in the inverse moment.
  E.uts = sqrt(u.chi/u.psi) + 1/u.psi
  E.inv.uts = sqrt(u.psi/u.chi)
  E.uts[!is.finite(E.uts)] <- 1e-10
  E.inv.uts[!is.finite(E.inv.uts)] <- 1e-10
  E.uts <- pmax(E.uts, 1e-10)
  E.inv.uts <- pmax(E.inv.uts, 1e-10)

  return(list(uts.lambda=u.lambda,
              uts.psi=u.psi,uts.chi=u.chi,
              E.uts=E.uts,E.inv.uts=E.inv.uts,
              E.log.uts=sum(Kprime_over_K_half(s.ab) + 0.5*(log(u.chi)-log(u.psi))),
              tot.entrop=sum(gig_entrop(u.psi,u.chi))))
}
###########################################################################################
########################
PriorGammaDens <- function(gamma, prior) {
  crch::dtt(gamma, 
            location = prior[1], 
            scale = prior[2],   
            df = prior[3], 
            left = L, right = U, 
            log = FALSE)
}
LL <- min(L+0.01,0)
UU <- max(U-0.01,0)
update_gamma_sigma<-function(y, nn, prior_g, prior_s, gamma,var.gam,sigma,var.sig,exps,exps2,sts,sts2,uts,inv.uts, s_init, g_init){
  if (identical(Sys.getenv("QUANTILE_SCALE_FACTOR_MODE", "legacy"), "structured_ig")) return(qph_update_from_driver(environment(), "U", p0, c(LL, UU), c(L, U)))

  #############################################################################################################################################
  gamma_from_theta <- function(theta_g) {
    LL + (UU - LL) * exp(-exp(theta_g))
  }
  theta_from_gamma <- function(gam) {
    uu <- (gam - LL) / (UU - LL)
    uu <- pmin(pmax(uu, 1e-12), 1 - 1e-12)
    log(-log(uu))
  }

  dq_transf <- function(theta_s,theta_g){
      sig <- exp(theta_s)
      gam <- gamma_from_theta(theta_g)
          a = A.fn(p0,gam); b = B.fn(p0,gam); c = C.fn(p0,gam); p.fn(p0,gam)

      yy <- log(PriorGammaDens(gam, prior_g)) - (prior_s[1] + 1) * log(sig) - prior_s[2]/sig
      yy <- yy - (1.5*nn)*log(sig) - (0.5*nn)*log(b)-sum(uts)/sig -
              0.5*sum( inv.uts*(y^2-2*y*exps+exps2)/sig
                      + (exps-y)*2*(inv.uts*c*abs(gam)*sts + a/sig)
                      + sig*inv.uts*(c^2)*(abs(gam)^2)*sts2
                      + 2*c*abs(gam)*sts*a
                      + (uts*a^2)/sig )/b
      yy <- yy + theta_s + theta_g - exp(theta_g)                   
      return(yy)
  }

  s_seed <- suppressWarnings(as.numeric(s_init)[1])
  if (!is.finite(s_seed) || s_seed <= 0) {
    s_seed <- 1
  }
  g_seed <- suppressWarnings(as.numeric(g_init)[1])
  if (!is.finite(g_seed)) {
    g_seed <- 0
  }

  theta_s_init <- log(s_seed)
  if (isTRUE(UNIV_AL_MODE)) {
    g_seed <- 0
    theta_g_init <- theta_from_gamma(g_seed)
  } else {
    g_seed <- pmin(pmax(g_seed, L + 1e-8), U - 1e-8)
    theta_g_init <- log(log((-L+U)/(-L+g_seed)))
  }
  initial_values <- c(theta_s_init, theta_g_init)

  if (isTRUE(UNIV_AL_MODE)) {
    theta_g_fixed <- theta_from_gamma(0)
    sigma_obj <- function(theta_s_val) {
      yy <- dq_transf(theta_s_val, theta_g_fixed)
      if (!is.finite(yy)) return(Inf)
      -yy
    }
    sigma_opt <- tryCatch(
      stats::optimize(sigma_obj, interval = log(c(1e-5, 1e3))),
      error = function(e) e
    )
    theta_s_star <- if (inherits(sigma_opt, "error") || !is.finite(sigma_opt$minimum)) {
      theta_s_init
    } else {
      sigma_opt$minimum
    }
    sig <- exp(theta_s_star)
    gam <- 0
    a <- A.fn(p0, gam); b <- B.fn(p0, gam); c <- C.fn(p0, gam)
    var_sig_seed <- suppressWarnings(as.numeric(var.sig)[1])
    var_gam_seed <- suppressWarnings(as.numeric(var.gam)[1])
    if (!is.finite(var_sig_seed) || var_sig_seed <= 0) var_sig_seed <- 1e-4
    if (!is.finite(var_gam_seed) || var_gam_seed <= 0) var_gam_seed <- 1e-8
    hess_ld <- diag(c(var_sig_seed, var_gam_seed), nrow = 2L)
    prior_gamma_log <- suppressWarnings(crch::dtt(
      gam, location = prior_g[1], scale = prior_g[2], df = prior_g[3], left = L, right = U, log = TRUE
    ))
    if (!is.finite(prior_gamma_log)) prior_gamma_log <- -Inf
    prior_sigma_log <- suppressWarnings(nimble::dinvgamma(sig, shape = prior_s[1], scale = prior_s[2], log = TRUE))
    if (!is.finite(prior_sigma_log)) prior_sigma_log <- -Inf
    return(list(E.sigma=sig,E.inv.sigma=1/sig,E.gam=gam,
                E.c2.invb.absgam2.sigma = c^2*sig*abs(gam)^2/b, E.c.invb.absgam = c*abs(gam)/b,
                E.c.a.invb.absgam = c*abs(gam)*a/b, E.a2.invb.inv.sigma = a^2/(sig*b),
                E.invb.inv.sigma = 1/(sig*b), E.a.invb.inv.sigma = a/(sig*b),
                Hess.LD = hess_ld,
                E.log.sig.b=log(sig*b),
                E.log.sig = log(sig),
                E.prior.sig.gam= prior_gamma_log + prior_sigma_log,
                E.theta = c(theta_s_star, theta_g_fixed),
                entrop = 0))
  }

  # Optimization step
  optim_results <- optim(par = initial_values, 
                      fn = function(x) -dq_transf(x[1], x[2]), # Maximizing by minimizing the negative
                      method = "L-BFGS-B", # This method allows box constraints
                      lower = c(-Inf, -Inf), # Transform bounds for gam to theta_g space if needed
                      upper = c(Inf, Inf),
                      hessian = TRUE)
  # Evaluate the Hessian at the optimal value
  hessian_at_optimal <- -optim_results$hessian # SINCE WE MIN -f, not MAX f
  # Take the inverse of the Hessian
  inverse_hessian <- solve(hessian_at_optimal)

  LD_mu <- optim_results$par
  LD_S <- -inverse_hessian 

  Expected_f <- function(f, theta_s, theta_g){
      x <- hessian(func = f, x = LD_mu)%*%LD_S
      e <- f(LD_mu) + 0.5*sum(diag(x))
    return(e)
  }

  f.exp.theta_g <- function(theta){
    sig = exp(theta[1]); gam = LL+(-LL+UU)*exp(-exp(theta[2]));
    a = A.fn(p0,gam); b = B.fn(p0,gam); c = C.fn(p0,gam);
    yy <- exp(theta[2])
    return(yy)
  }

  f.log.sig.b <- function(theta){
    sig = exp(theta[1]); gam = LL+(-LL+UU)*exp(-exp(theta[2]));
    a = A.fn(p0,gam); b = B.fn(p0,gam); c = C.fn(p0,gam);
    yy <- log(sig*b)
    return(yy)
  }

  f.log.sig <- function(theta){
    sig = exp(theta[1]); gam = LL+(-LL+UU)*exp(-exp(theta[2]));
    a = A.fn(p0,gam); b = B.fn(p0,gam); c = C.fn(p0,gam);
    yy <- log(sig)
    return(yy)
  }

  f.prior.sig.gam <- function(theta){
    sig = exp(theta[1]); gam = LL+(-LL+UU)*exp(-exp(theta[2]));
    a = A.fn(p0,gam); b = B.fn(p0,gam); c = C.fn(p0,gam);
    yy <- crch::dtt(gam, location = prior_g[1], scale = prior_g[2], df = prior_g[3], left = L, right = U, log = TRUE)
    yy <- yy + nimble::dinvgamma(sig, shape = prior_s[1], scale =  prior_s[2], log = TRUE)
    return(yy)
  }


  f.c2.s.abs.g2.inv.b <- function(theta){
    sig = exp(theta[1]); gam = LL+(-LL+UU)*exp(-exp(theta[2]));
    a = A.fn(p0,gam); b = B.fn(p0,gam); c = C.fn(p0,gam);
    yy <- c^2*sig*abs(gam)^2/b
    return(yy)
  }

  f.inv.sig <- function(theta){
    sig = exp(theta[1])
    yy <- 1/sig
    return(yy)
  }

  f.c.abs.g.inv.b <- function(theta){
    gam = LL+(-LL+UU)*exp(-exp(theta[2]))
    b = B.fn(p0,gam); c = C.fn(p0,gam);
    yy <- c*abs(gam)/b
    return(yy)
  }

  f.c.abs.g.a.inv.b <- function(theta){
    sig = exp(theta[1]); gam = LL+(-LL+UU)*exp(-exp(theta[2]));
    a = A.fn(p0,gam); b = B.fn(p0,gam); c = C.fn(p0,gam);
    yy <- c*abs(gam)*a/b
    return(yy)
  }

  f.inv.s.inv.b <- function(theta){
    sig = exp(theta[1]); gam = LL+(-LL+UU)*exp(-exp(theta[2]));
    a = A.fn(p0,gam); b = B.fn(p0,gam); c = C.fn(p0,gam);
    yy <- 1/sig/b
    return(yy)
  }

  f.a.inv.s.inv.b <- function(theta){
    sig = exp(theta[1]); gam = LL+(-LL+UU)*exp(-exp(theta[2]));
    a = A.fn(p0,gam); b = B.fn(p0,gam); c = C.fn(p0,gam);
    yy <- a/sig/b
    return(yy)
  }

  f.a2.inv.s.inv.b <- function(theta){
    sig = exp(theta[1]); gam = LL+(-LL+UU)*exp(-exp(theta[2]));
    a = A.fn(p0,gam); b = B.fn(p0,gam); c = C.fn(p0,gam);
    yy <- a^2/sig/b
    return(yy)
  }

  f.sig <- function(theta){
    sig = exp(theta[1]); 
    yy <- sig
    return(yy)
  }

  f.gam <- function(theta){
    gam = LL+(-LL+UU)*exp(-exp(theta[2]));
    yy <- gam
    return(yy)
  }

  #############################################################################################################################################


  E.sig = Expected_f(f.sig, LD_mu[1], LD_mu[2]);
  E.gam = Expected_f(f.gam, LD_mu[1], LD_mu[2]);


  E.inv.sigma = Expected_f(f.inv.sig, LD_mu[1], LD_mu[2])
  E.c2.invb.absgam2.sigma = Expected_f(f.c2.s.abs.g2.inv.b, LD_mu[1], LD_mu[2])
  E.c.invb.absgam = Expected_f(f.c.abs.g.inv.b, LD_mu[1], LD_mu[2])
  E.c.a.invb.absgam = Expected_f(f.c.abs.g.a.inv.b, LD_mu[1], LD_mu[2])
  E.a2.invb.inv.sigma = Expected_f(f.a2.inv.s.inv.b, LD_mu[1], LD_mu[2])
  E.invb.inv.sigma = Expected_f(f.inv.s.inv.b, LD_mu[1], LD_mu[2])
  E.a.invb.inv.sigma = Expected_f(f.a.inv.s.inv.b, LD_mu[1], LD_mu[2])
  E.log.sig.b = Expected_f(f.log.sig.b, LD_mu[1], LD_mu[2])
  E.log.sig = Expected_f(f.log.sig, LD_mu[1], LD_mu[2])
  E.prior.sig.gam = Expected_f(f.prior.sig.gam, LD_mu[1], LD_mu[2])
  E.exp.theta_g =  Expected_f(f.exp.theta_g, LD_mu[1], LD_mu[2])

  # Entropy under a bijection is H(theta) + E[log|Jacobian|].
  entrop <- log(2*pi*exp(1)) + 0.5*determinant(as.matrix(LD_S), logarithm = TRUE)$modulus[1]+(log(-LL+UU)+sum(LD_mu)-E.exp.theta_g)

  return(list(E.sigma=E.sig,E.inv.sigma=E.inv.sigma,E.gam=E.gam,
              E.c2.invb.absgam2.sigma = E.c2.invb.absgam2.sigma, E.c.invb.absgam = E.c.invb.absgam,
              E.c.a.invb.absgam = E.c.a.invb.absgam, E.a2.invb.inv.sigma = E.a2.invb.inv.sigma,
              E.invb.inv.sigma = E.invb.inv.sigma, E.a.invb.inv.sigma = E.a.invb.inv.sigma,
              Hess.LD = LD_S,
              E.log.sig.b=E.log.sig.b, 
              E.log.sig = E.log.sig, 
              E.prior.sig.gam= E.prior.sig.gam,
              E.theta = LD_mu,
              entrop = entrop))
}
# ########################
# compute_prodGG_smth_filt <- function(GG, idx) {
#   p <- dim(GG)[1]
#   nn <- length(idx)
  
#   # Initialize the resulting prodGG_smth and prodGG_filt arrays
#   prodGG_smth <- array(NA, dim = c(p, p, nn))
#   prodGG_filt <- array(NA, dim = c(p, p, nn))
  
#   # Compute prodGG_smth
#   prodGG_smth[, , 1] <- GG[, , idx[1]]
#   for (t in 2:nn) {
#     start_idx <- idx[t-1] + 1
#     end_idx <- idx[t]
#     prod_slice <- GG[, , start_idx]
#     for (k in (start_idx + 1):end_idx) {
#       prod_slice <- prod_slice %*% GG[, , k]
#     }
#     prodGG_smth[, , t] <- prod_slice
#   }
# ########################
#   # Compute prodGG_filt
#   prodGG_filt[, , nn] <- GG[, , idx[nn]]
#   for (t in (nn-1):1) {
#     start_idx <- idx[t]
#     end_idx <- idx[t+1] - 1
#     prod_slice <- GG[, , start_idx]
#     for (k in (start_idx + 1):end_idx) {
#       prod_slice <- prod_slice %*% GG[, , k]
#     }
#     prodGG_filt[, , t] <- prod_slice
#   }
  
#   return(list(prodGG_smth = prodGG_smth, prodGG_filt = prodGG_filt))
# }
# ########################
# result <- compute_prodGG_smth_filt(model$GG, idx)
# prodGG_smth <- result$prodGG_smth
# prodGG_filt <- result$prodGG_filt
########################
# Checking the dimensions
# cat("Dimensions of prodGG_smth:", dim(prodGG_smth), "\n")
# cat("Dimensions of prodGG_filt:", dim(prodGG_filt), "\n")
########################
dM <- 1 #Fix to one?
Ones <- matrix(1, dim(model$GG)[1], dim(model$GG)[1])
########################
C0 <- as.matrix(model$C0)
m0 <- model$m0
ex.df.mat <- as.matrix(ex.df.mat)
ex.df.mat.k <- as.matrix(ex.df.mat.k)
########################
crit_ELBO <- 0
ELBO <- 0
seq.elbo = ELBO
iter = 0
FLAG = TRUE
# tol1 <- 1e-5
# tol2 <- 1e-4
# max_init_iter <- 2
# ########################
# tictoc::tic("run time")
# ########################
# while (FLAG & iter<max_init_iter) {
# cur.uts.out = new.uts.out
# cur.sts.out = new.sts.out
# cur.gamsig.out = new.gamsig.out
# cur.theta.out = new.theta.out
# ########################
# FFF <- (new.gamsig.out$E.c.invb.absgam[,] * new.sts.out$E.sts + new.gamsig.out$E.a.invb.inv.sigma[,]/new.uts.out$E.inv.uts) / new.gamsig.out$E.invb.inv.sigma[,] 
# QQQ <- 1/(new.gamsig.out$E.invb.inv.sigma[,] * new.uts.out$E.inv.uts)
# if(J>0){
# QQQ <- array(apply(QQQ, 2, function(col) diag(col)), dim = c(J+1, J+1, TT_sub))
# }else{
#   QQQ <- array(QQQ, dim = c(J+1, J+1, TT_sub))
# }
# ########################
# # if (crit_ELBO < tol1) {
# if (TRUE) {
# update.theta <- update_theta_cpp_sub(GG, prodGG_filt, prodGG_smth, m0, C0, FFF, QQQ, FF, y, ex.df.mat, ex.df.mat.k, Ones, p, J, ppx, TT_sub, k, dM)
# FF_t <- aperm(FF, c(2, 1, 3))
# multiply_matrices <- function(slice_index) {
#   FF_t[,,slice_index] %*% update.theta$sm[,slice_index]
# }
# result_list <- lapply(1:ncol(update.theta$sm), multiply_matrices)
# result_array <- array(unlist(result_list), dim = c(J+1, 1, ncol(update.theta$sm)))
# result_array <- aperm(result_array, c(1, 3, 2))[,,1]
# exps <- result_array
# compute_product_1 <- function(t) {
#   FF_t_slice <- FF_t[,,t]
#   sC_slice <- update.theta$sC[,,t]
#   FF_slice <- FF[,,t]
#   result_slice <- t(FF_slice)%*%sC_slice%*%(FF_slice )
#   return(result_slice)
# }
# result_list_1 <- lapply(1:TT_sub, compute_product_1)
# vars_1 <- simplify2array(result_list_1)
# if(J>0){
# vars <- (apply(vars_1, 3, function(x) diag(x)))
# exps2 = exps^2 + vars
# }else{
# exps2 = exps^2 + vars_1
# vars_1 <- array( vars_1, c(1,TT_sub) )  
# exps2 <- array( exps2, c(1,TT_sub) )  
# exps <- array( exps, c(1,TT_sub) )    
# }
#   new.theta.out  <- update.theta 
#   new.theta.out$exps  <- exps
#   new.theta.out$exps2  <- exps2
#   new.theta.out$vars  <- vars
#   theta_update <- TRUE
# }else{
#   theta_update <- FALSE
# }
#   for (j in 1:(J+1)) {  
#     sts.dummy <- update_sts(y[j,],
#                             new.theta.out$exps[j,], 
#                             cur.uts.out$E.inv.uts[j,], 
#                             cur.gamsig.out$E.c2.invb.absgam2.sigma[j,], 
#                             cur.gamsig.out$E.c.invb.absgam[j,], 
#                             cur.gamsig.out$E.c.a.invb.absgam[j,])
#     new.sts.out$E.sts[j,] <- sts.dummy$E.sts
#     new.sts.out$E.sts2[j,] <- sts.dummy$E.sts2
#     new.sts.out$tot.entrop[j,] <-  sts.dummy$tot.entrop
# ########################
#     uts.dummy <- update_uts(y[j,],
#                             new.theta.out$exps[j,], 
#                             new.theta.out$exps2[j,], 
#                             new.sts.out$E.sts[j,], 
#                             new.sts.out$E.sts2[j,], 
#                             cur.gamsig.out$E.inv.sigma[j,], 
#                             cur.gamsig.out$E.a2.invb.inv.sigma[j,], 
#                             cur.gamsig.out$E.invb.inv.sigma[j,], 
#                             cur.gamsig.out$E.c.invb.absgam[j,], 
#                             cur.gamsig.out$E.c2.invb.absgam2.sigma[j,]) 
#     new.uts.out$E.uts[j,] <- uts.dummy$E.uts
#     new.uts.out$E.inv.uts[j,] <- uts.dummy$E.inv.uts
#     new.uts.out$E.log.uts[j,] <- uts.dummy$E.log.uts
#     new.uts.out$tot.entrop[j,] <- uts.dummy$tot.entrop
# ########################
#     gamsig.dummy <- update_gamma_sigma(y[j,], TT_sub,
#                                         PriorGamma[j,],
#                                         PriorSigma[j,],
#                                         cur.gamsig.out$E.gam[j,], 
#                                         cur.gamsig.out$V.gam[j,], 
#                                         cur.gamsig.out$E.sigma[j,], 
#                                         cur.gamsig.out$V.sigma[j,], 
#                                         new.theta.out$exps[j,], 
#                                         new.theta.out$exps2[j,], 
#                                         new.sts.out$E.sts[j,], 
#                                         new.sts.out$E.sts2[j,], 
#                                         new.uts.out$E.uts[j,], 
#                                         new.uts.out$E.inv.uts[j,],
#                                         cur.gamsig.out$E.sigma[j,], 
#                                         cur.gamsig.out$E.gam[j,])    
#     new.gamsig.out$E.gam[j,] <- gamsig.dummy$E.gam
#     new.gamsig.out$E.sigma[j,] <- gamsig.dummy$E.sigma
#     new.gamsig.out$E.inv.sigma[j,] <- gamsig.dummy$E.inv.sigma
#     new.gamsig.out$E.c2.invb.absgam2.sigma[j,] <- gamsig.dummy$E.c2.invb.absgam2.sigma
#     new.gamsig.out$E.c.invb.absgam[j,] <- gamsig.dummy$E.c.invb.absgam
#     new.gamsig.out$E.c.a.invb.absgam[j,] <- gamsig.dummy$E.c.a.invb.absgam
#     new.gamsig.out$E.a2.invb.inv.sigma[j,] <- gamsig.dummy$E.a2.invb.inv.sigma
#     new.gamsig.out$E.invb.inv.sigma[j,] <- gamsig.dummy$E.invb.inv.sigma
#     new.gamsig.out$E.a.invb.inv.sigma[j,] <- gamsig.dummy$E.a.invb.inv.sigma
#     new.gamsig.out$E.log.sig.b[j,] <- gamsig.dummy$E.log.sig.b
#     new.gamsig.out$E.log.sig[j,] <- gamsig.dummy$E.log.sig
#     new.gamsig.out$E.prior.sig.gam[j,] <- gamsig.dummy$E.prior.sig.gam
#     new.gamsig.out$entrop[j,] <- gamsig.dummy$entrop
#   }

#   seq.gamma = cbind(seq.gamma, new.gamsig.out$E.gam)
#   seq.sigma = cbind(seq.sigma, new.gamsig.out$E.sigma)
#   ##########
#   # ELBO
#   ##########
#   elbo <- 0
#   elbo <- elbo -TT_sub/2*sum(new.gamsig.out$E.log.sig.b[,])
#   elbo <- elbo -0.5*sum(new.uts.out$E.log.uts[,])
#   elbo <- elbo -TT_sub*(J+1)/2*log(pi)
#   elbo <- elbo -0.5*sum((new.gamsig.out$E.invb.inv.sigma[,]*new.uts.out$E.inv.uts[,])*(y[,]^2-2*y[,]*cur.theta.out$exps[,]+new.theta.out$exps2[,]))
#   elbo <- elbo +sum((y[,]-new.theta.out$exps[,])*(new.gamsig.out$E.c.invb.absgam[,]*new.sts.out$E.sts*new.uts.out$E.inv.uts[,]+new.gamsig.out$E.a.invb.inv.sigma[,]))-0.5*sum(new.sts.out$E.sts2[,]*new.uts.out$E.inv.uts[,]*new.gamsig.out$E.c2.invb.absgam2.sigma[,])
#   elbo <- elbo -sum(new.gamsig.out$E.c.a.invb.absgam[,]*new.sts.out$E.sts[,])-0.5*sum(new.gamsig.out$E.a2.invb.inv.sigma[,]*new.uts.out$E.uts[,])
#   elbo <- elbo -TT_sub*sum(new.gamsig.out$E.log.sig[,])-sum(new.gamsig.out$E.inv.sigma[,]*new.uts.out$E.uts[,])-0.5*sum(new.sts.out$E.sts2[,])+sum(new.gamsig.out$E.prior.sig.gam[,])
#   elbo <- elbo +sum(new.uts.out$tot.entrop[,])+sum(new.sts.out$E.tot.entrop[,])+sum(new.gamsig.out$E.sig.gam.entrop[,])
#   elbo <- elbo + new.theta.out$elbo.part
#   ########################
#   elbo <- elbo/TT_sub/(J+1)
#   elbo <- elbo*TT_sub/TT
#   crit_ELBO <- abs(ELBO-elbo)
#   ELBO <- elbo
#   seq.elbo =  cbind(seq.elbo, ELBO) 
#   ########################
#   if(theta_update){
#     if (crit_ELBO < tol2) {
#       FLAG = FALSE
#     }
#   }
#   print(c(ELBO, crit_ELBO))
#   flush.console()
#   iter <- iter+1
# }
# ########################
# run.time = tictoc::toc(quiet = TRUE)
# ########################
# interpolate_spline <- function(idxx, nn, yy) {
#   if (length(idxx) != length(yy)) {
#     stop("Lengths of idx and y do not match.")
#   }
#   spline_result <- spline(x = idxx, y = yy, xout = 1:nn)
#   spline_values <- spline_result$y
#   return(spline_values)
# }

# last_idx <- (idx[length(idx)] + 1):TT

# # Ensure last_idx is within valid range
# if (idx[length(idx)] >= TT) {
#   last_idx <- integer(0)  # Empty if idx[length(idx)] is not less than TT
# } else {
#   last_idx <- (idx[length(idx)] + 1):TT
# }

# print(paste("last_idx range:", if (length(last_idx) > 0) paste(last_idx[1], "-", last_idx[length(last_idx)]) else "Empty"))

# process_time_series <- function(data, idxx, nn) {
#   result <- t(apply(data, 1, function(row) {
#     row_subset <- row[1:length(idxx)]
#     interpolate_spline(idxx, nn, row_subset)
#   }))
  
#   if (length(last_idx) > 0) {
#     if (J > 0) {
#       result[, last_idx] <- rowMeans(result[, 1:idxx[length(idxx)]])
#     } else {
#       result[, last_idx] <- mean(result[, 1:idxx[length(idxx)]])
#     }
#   }

#   return(result)
# }
# gam0 <- seq.gamma[, dim(seq.gamma)[2]]
# seq.gamma <- array(gam0,c(JJJ,1)) 
# sig0 <- seq.sigma[, dim(seq.sigma)[2]]
# seq.sigma <- array(sig0,c(JJJ,1)) 

# E1.e <- process_time_series(new.theta.out$exps, idx, TT)
# E2.e <- process_time_series(new.theta.out$exps2, idx, TT)
# E1.s <- process_time_series(new.sts.out$E.sts, idx, TT)
# E2.s <- process_time_series(new.sts.out$E.sts2, idx, TT)
# E1.u <- process_time_series(new.uts.out$E.uts, idx, TT)
# E2.u <- process_time_series(new.uts.out$E.inv.uts, idx, TT)

# ########################
# E1 = array(gam0, c(J+1,1))
# E2 = new.gamsig.out$V.gam
# E3 = array(sig0, c(J+1,1)) 
# E4 = new.gamsig.out$V.sig
# E5 = new.gamsig.out$E.inv.sigma
# E6 = new.gamsig.out$E.c2.invb.absgam2.sigma
# E7 = new.gamsig.out$E.c.invb.absgam 
# E8 = new.gamsig.out$E.c.a.invb.absgam 
# E9 = new.gamsig.out$E.a2.invb.inv.sigma
# E10 = new.gamsig.out$E.invb.inv.sigma 
# E11 = new.gamsig.out$E.a.invb.inv.sigma
# E12 = new.gamsig.out$E.log.sig.b
# E13 = new.gamsig.out$E.log.sig 
# ########################
# replace_negatives_with_row_mean <- function(matrix_data) {
#   # Apply the function to each row
#   corrected_matrix <- apply(matrix_data, 1, function(row) {
#     # Identify negative or zero values
#     negative_indices <- which(row <= 0.01)
#     # Replace negatives with the row mean excluding negative or zero values
#     if (length(negative_indices) > 0) {
#       positive_values <- row[row > 0]
#       row_mean <- mean(positive_values)*0.01
#       row[negative_indices] <- row_mean
#     }
#     return(row)
#   })
#   return(t(corrected_matrix))
# }
# ########################
# E2.e <- replace_negatives_with_row_mean(E2.e)
# E1.s <- replace_negatives_with_row_mean(E1.s)
# E2.s <- replace_negatives_with_row_mean(E2.s)
# E1.u <- replace_negatives_with_row_mean(E1.u)
# E2.u <- replace_negatives_with_row_mean(E2.u)
# ########################
# sm0 = new.theta.out$sm[,1]
# new.theta.out <- list(exps = E1.e, 
#                       exps2 = E2.e)
# new.sts.out <- list(E.sts = E1.s, 
#                     E.sts2 = E2.s,
#                     tot.entrop = array(0, c(J+1,1)))
# new.uts.out <- list(E.uts = E1.u, 
#                     E.inv.uts = E2.u,
#                     E.log.uts = array(0, c(J+1,1)),
#                     tot.entrop = array(0, c(J+1,1)))
# new.gamsig.out <- list(E.gam = E1,
#                        V.gam = E2, 
#                        E.sigma = E3, 
#                        V.sig = E4,
#                        E.inv.sigma = E5, 
#                        E.c2.invb.absgam2.sigma = E6, 
#                        E.c.invb.absgam = E7,  
#                        E.c.a.invb.absgam = E8, 
#                        E.a2.invb.inv.sigma = E9, 
#                        E.invb.inv.sigma = E10, 
#                        E.a.invb.inv.sigma = E11,
#                        E.log.sig.b = E12,
#                        E.log.sig = E13,
#                        E.prior.sig.gam = array(0, c(J+1,1)),
#                        entrop = array(0, c(J+1,1)))
# print("VB initialization finished")

################################################################################################

# file_path <- "/data/muscat_data/jaguir26/project1_ucsc_phd/variables_50_SL.RData"
# load(file_path)
# new.uts.out <- new.uts.out_50_SL
# new.sts.out <- new.sts.out_50_SL
# # new.gamsig.out <- new.gamsig.out_50_SL
# new.theta.out <-new.theta.out_50_SL


y <- Y
# model$m0 <- sm0

crit_ELBO <- 0
ELBO <- 0
seq.elbo = ELBO
iter = 0
FLAG = TRUE

tol1 <- 1e-3
tol2 <- 1e-3
conv.check <- 0
max_iter <- 200
tol1 <- read_env_num("UNIV_GAMSIG_ELBO_TOL", tol1)
tol2 <- read_env_num("UNIV_GAMSIG_CONVERGENCE_TOL", read_env_num("UNIV_GAMSIG_ELBO_REL_TOL", tol2))
max_iter <- read_env_int("UNIV_GAMSIG_MAX_ITER", max_iter, min_val = 1L)
min_total_iters <- read_env_int("UNIV_GAMSIG_MIN_TOTAL_ITERS", 1L, min_val = 1L)

if(USE_PREV){
  prev_override <- Sys.getenv("UNIV_PREV_RDATA", "")
  if (!nzchar(prev_override)) {
    result_suffix_prev <- sprintf("%.0f", p0 * 100)
    prev_override <- sprintf("/data/muscat_data/jaguir26/project1_ucsc_phd/variables_%s_exAL_synth_DISC_uni.RData", result_suffix_prev)
  }
  file_path <- require_readable_path(prev_override, "UNIV previous-state RData")
  load(file_path)
  result_suffix_prev <- sprintf("%.0f", p0 * 100)
  ending_prev <- "_exAL_synth_DISC_uni"
  new.uts.out <- get(paste0("new.uts.out_", result_suffix_prev, ending_prev))
  new.sts.out <- get(paste0("new.sts.out_", result_suffix_prev, ending_prev))
  new.gamsig.out <- get(paste0("new.gamsig.out_", result_suffix_prev, ending_prev))
  new.theta.out <- get(paste0("new.theta.out_", result_suffix_prev, ending_prev))
  if (isTRUE(univ_direct_settings$enabled)) {
    previous_spec <- new.theta.out$covariate_state
    if (is.null(previous_spec) ||
        !identical(previous_spec$specification_id, univ_covariate_state$specification_id) ||
        !identical(previous_spec$state_spec, univ_covariate_state$state_spec) ||
        !identical(previous_spec$direct_settings, univ_covariate_state$direct_settings) ||
        !identical(previous_spec$FF_history, univ_covariate_state$FF_history) ||
        !identical(previous_spec$GG_future, univ_covariate_state$GG_future) ||
        !identical(previous_spec$FF_future, univ_covariate_state$FF_future) ||
        !identical(previous_spec$forecast_rule, univ_covariate_state$forecast_rule) ||
        !identical(previous_spec$discount_matrix, univ_covariate_state$discount_matrix)) {
      stop("Previous U fit has a different direct/transfer specification; set UNIV_USE_PREV=false or provide a matching new-specification fit", call. = FALSE)
    }
  } else if (!is.null(new.theta.out$covariate_state)) {
    stop("A direct-regression fit cannot initialize the legacy transfer-only specification", call. = FALSE)
  }
  m0 <- new.theta.out$sm0[,1]
  # C0 <- new.theta.out$sC0[,,1]
}


########################
  tictoc::tic("run time")
  
  ########################
  if (identical(Sys.getenv("QUANTILE_SCALE_FACTOR_MODE", "legacy"), "structured_ig")) {
    new.gamsig.out <- qph_initialize_bundle(new.gamsig.out, environment(), "U")
    seq.gamma <- new.gamsig.out$E.gam
    seq.sigma <- new.gamsig.out$E.sigma
  }
  while (FLAG & iter < max_iter) {
 

    cur.uts.out = new.uts.out
    cur.sts.out = new.sts.out
    cur.gamsig.out = new.gamsig.out
    cur.theta.out = new.theta.out
    FFF <- (new.gamsig.out$E.c.invb.absgam[,] * new.sts.out$E.sts + new.gamsig.out$E.a.invb.inv.sigma[,]/new.uts.out$E.inv.uts) / new.gamsig.out$E.invb.inv.sigma[,] 
    QQQ <- 1/(new.gamsig.out$E.invb.inv.sigma[,] * new.uts.out$E.inv.uts)
    if(J>0){
    QQQ <- array(apply(QQQ, 2, function(col) diag(col)), dim = c(J+1, J+1, TT))
    }else{
     QQQ <- array(QQQ, dim = c(J+1, J+1, TT))
    }


    if ((crit_ELBO+conv.check) < tol1 || iter < max_iter ) {

    update.theta <- update_theta_cpp(GG, m0, C0, FFF, QQQ, FF, y, ex.df.mat, ex.df.mat.k, Ones, p, J, ppx, TT, k, dM)
    FF_t <- aperm(FF, c(2, 1, 3))
    multiply_matrices <- function(slice_index) {
      FF_t[,,slice_index] %*% update.theta$sm[,slice_index]
    }
    result_list <- lapply(1:ncol(update.theta$sm), multiply_matrices)
    result_array <- array(unlist(result_list), dim = c(J+1, 1, ncol(update.theta$sm)))
    result_array <- aperm(result_array, c(1, 3, 2))[,,1]
    exps <- result_array
    compute_product_1 <- function(t) {
      FF_t_slice <- FF_t[,,t]
      sC_slice <- update.theta$sC[,,t]
      FF_slice <- FF[,,t]
      result_slice <- t(FF_slice)%*%sC_slice%*%(FF_slice )
      return(result_slice)
    }
    result_list_1 <- lapply(1:dim(FF)[3], compute_product_1)
    vars_1 <- simplify2array(result_list_1)
   if(J>0){
    vars <- (apply(vars_1, 3, function(x) diag(x)))
    exps2 = exps^2 + vars
    }else{
    exps2 = exps^2 + vars_1
    vars_1 <- array( vars_1, c(1,TT) )  
    exps2 <- array( exps2, c(1,TT) )  
    exps <- array( exps, c(1,TT) )    
    }
      new.theta.out  <- update.theta 
      new.theta.out$exps  <- exps
      new.theta.out$exps2  <- exps2
      new.theta.out$vars  <- vars
    

      theta_update <- TRUE
    }else{
      theta_update <- FALSE
    }
    for (j in 1:(J+1)) {   
      sts.dummy <- update_sts(y[j,],
                              new.theta.out$exps[j,], 
                              cur.uts.out$E.inv.uts[j,], 
                              cur.gamsig.out$E.c2.invb.absgam2.sigma[j,], 
                              cur.gamsig.out$E.c.invb.absgam[j,], 
                              cur.gamsig.out$E.c.a.invb.absgam[j,])
      new.sts.out$E.sts[j,] <- sts.dummy$E.sts
      if (identical(Sys.getenv("QUANTILE_SCALE_FACTOR_MODE", "legacy"), "structured_ig")) new.sts.out <- qph_record_latent(new.sts.out, sts.dummy, j)
      new.sts.out$E.sts2[j,] <- sts.dummy$E.sts2
      new.sts.out$tot.entrop[j,] <-  sts.dummy$tot.entrop
      ########################
      uts.dummy <- update_uts(y[j,],
                              new.theta.out$exps[j,], 
                              new.theta.out$exps2[j,], 
                              new.sts.out$E.sts[j,], 
                              new.sts.out$E.sts2[j,], 
                              cur.gamsig.out$E.inv.sigma[j,], 
                              cur.gamsig.out$E.a2.invb.inv.sigma[j,], 
                              cur.gamsig.out$E.invb.inv.sigma[j,], 
                              cur.gamsig.out$E.c.invb.absgam[j,], 
                              cur.gamsig.out$E.c2.invb.absgam2.sigma[j,]) 
      new.uts.out$E.uts[j,] <- uts.dummy$E.uts
      if (identical(Sys.getenv("QUANTILE_SCALE_FACTOR_MODE", "legacy"), "structured_ig")) new.uts.out <- qph_record_latent(new.uts.out, uts.dummy, j)
      new.uts.out$E.inv.uts[j,] <- uts.dummy$E.inv.uts
      new.uts.out$E.log.uts[j,] <- uts.dummy$E.log.uts
      new.uts.out$tot.entrop[j,] <- uts.dummy$tot.entrop
      ########################
     gamsig.dummy <- update_gamma_sigma(y[j,], TT,
                                         PriorGamma[j,],
                                         PriorSigma[j,],
                                         cur.gamsig.out$E.gam[j,], 
                                         cur.gamsig.out$V.gam[j,], 
                                         cur.gamsig.out$E.sigma[j,], 
                                         cur.gamsig.out$V.sigma[j,], 
                                         new.theta.out$exps[j,], 
                                         new.theta.out$exps2[j,], 
                                         new.sts.out$E.sts[j,], 
                                         new.sts.out$E.sts2[j,], 
                                         new.uts.out$E.uts[j,], 
                                         new.uts.out$E.inv.uts[j,],
                                         cur.gamsig.out$E.sigma[j,], 
                                         cur.gamsig.out$E.gam[j,])    
      new.gamsig.out$E.gam[j,] <- gamsig.dummy$E.gam
      new.gamsig.out$E.sigma[j,] <- gamsig.dummy$E.sigma
      new.gamsig.out$E.inv.sigma[j,] <- gamsig.dummy$E.inv.sigma
      new.gamsig.out$E.c2.invb.absgam2.sigma[j,] <- gamsig.dummy$E.c2.invb.absgam2.sigma
      new.gamsig.out$E.c.invb.absgam[j,] <- gamsig.dummy$E.c.invb.absgam
      new.gamsig.out$E.c.a.invb.absgam[j,] <- gamsig.dummy$E.c.a.invb.absgam
      new.gamsig.out$E.a2.invb.inv.sigma[j,] <- gamsig.dummy$E.a2.invb.inv.sigma
      new.gamsig.out$E.invb.inv.sigma[j,] <- gamsig.dummy$E.invb.inv.sigma
      new.gamsig.out$E.a.invb.inv.sigma[j,] <- gamsig.dummy$E.a.invb.inv.sigma
      new.gamsig.out$E.log.sig.b[j,] <- gamsig.dummy$E.log.sig.b
      new.gamsig.out$E.log.sig[j,] <- gamsig.dummy$E.log.sig
      new.gamsig.out$E.prior.sig.gam[j,] <- gamsig.dummy$E.prior.sig.gam
      new.gamsig.out$entrop[j,] <- gamsig.dummy$entrop
      if (identical(Sys.getenv("QUANTILE_SCALE_FACTOR_MODE", "legacy"), "structured_ig")) new.gamsig.out <- qph_store_result(new.gamsig.out, gamsig.dummy, j, iter)
    }
    ##########
    old.gam = seq.gamma[,dim(seq.gamma)[2]]
    new.gam = new.gamsig.out$E.gam
    seq.gamma = cbind(seq.gamma, new.gam)

    old.sig = seq.sigma[,dim(seq.sigma)[2]]
    new.sig = new.gamsig.out$E.sigma
    seq.sigma = cbind(seq.sigma, new.sig)

    conv.check <- sum(old.gam-new.gam)^2 + sum(old.sig-new.sig)^2
    ##########
    # ELBO
    ##########
    if (identical(Sys.getenv("QUANTILE_SCALE_FACTOR_MODE", "legacy"), "structured_ig")) qph_assert_bundle(new.gamsig.out, require_updated = FALSE)
    elbo <- 0
    elbo <- elbo -TT/2*sum(new.gamsig.out$E.log.sig.b[,])
    elbo <- elbo -0.5*sum(new.uts.out$E.log.uts[,])
    elbo <- elbo -TT*(J+1)/2*log(pi)
    elbo <- elbo -0.5*sum((new.gamsig.out$E.invb.inv.sigma[,]*new.uts.out$E.inv.uts[,])*(y[,]^2-2*y[,]*new.theta.out$exps[,]+new.theta.out$exps2[,]))
    elbo <- elbo +sum((y[,]-new.theta.out$exps[,])*(new.gamsig.out$E.c.invb.absgam[,]*new.sts.out$E.sts*new.uts.out$E.inv.uts[,]+new.gamsig.out$E.a.invb.inv.sigma[,]))-0.5*sum(new.sts.out$E.sts2[,]*new.uts.out$E.inv.uts[,]*new.gamsig.out$E.c2.invb.absgam2.sigma[,])
    elbo <- elbo -sum(new.gamsig.out$E.c.a.invb.absgam[,]*new.sts.out$E.sts[,])-0.5*sum(new.gamsig.out$E.a2.invb.inv.sigma[,]*new.uts.out$E.uts[,])
    elbo <- elbo -TT*sum(new.gamsig.out$E.log.sig[,])-sum(new.gamsig.out$E.inv.sigma[,]*new.uts.out$E.uts[,])-0.5*sum(new.sts.out$E.sts2[,])+sum(new.gamsig.out$E.prior.sig.gam[,])
    elbo <- elbo +sum(new.uts.out$tot.entrop[,])+sum(new.sts.out$tot.entrop[,])+sum(new.gamsig.out$entrop[,])
    elbo <- elbo + new.theta.out$elbo.part
######################
    elbo <- elbo/TT/(J+1)
    crit_ELBO <- abs(ELBO-elbo)
    ELBO <- elbo
    seq.elbo =  cbind(seq.elbo, ELBO) 

    print(c(iter, elbo, crit_ELBO))
    flush.console()
    iter = iter + 1
    
    if(theta_update){
      if (iter >= min_total_iters && (crit_ELBO + conv.check) < tol2) {
        FLAG = FALSE
      }
    }


  }
########################
run.time = tictoc::toc(quiet = TRUE)
if (!is.null(univ_covariate_state)) {
  new.theta.out$covariate_state <- univ_covariate_state
  new.theta.out$specification_id <- univ_covariate_state$specification_id
}
########################
if (verbose) {
  cat(sprintf("VB converged: %s iterations, %s seconds", 
              iter, round(run.time$toc - run.time$tic, 3)), "\n")
}

n.samp <- read_env_int("UNIV_N_SAMP", n.samp, min_val = 1L)

if(SIMS){
tictoc::tic("run time")
########################
if (identical(Sys.getenv("QUANTILE_SCALE_FACTOR_MODE", "legacy"), "structured_ig")) {
  list2env(qph_sample_scope(environment(), n.samp, "U"), envir = environment())
  result <- generate_samples(n.samp, TT, nrow(FF) - J, J, FF, new.theta.out$sC, new.theta.out$sm, samp.sigma, p0, samp.gamma, samp.sts)
} else {
samp.gamma = array(NA_real_, c(J+1, n.samp))
samp.sigma = array(NA_real_, c(J+1, n.samp))
samp.uts = array(NA_real_, c(J+1, TT, n.samp))
samp.sts = array(NA_real_, c(J+1, TT, n.samp))
for (j in 1:(J+1) ) { 
    ########################      
      sts.dummy <- update_sts(y[j,],
                              cur.theta.out$exps[j,], 
                              cur.uts.out$E.inv.uts[j,], 
                              cur.gamsig.out$E.c2.invb.absgam2.sigma[j,], 
                              cur.gamsig.out$E.c.invb.absgam[j,], 
                              cur.gamsig.out$E.c.a.invb.absgam[j,])
      new.sts.out$E.sts[j,] <- sts.dummy$E.sts
      if (identical(Sys.getenv("QUANTILE_SCALE_FACTOR_MODE", "legacy"), "structured_ig")) new.sts.out <- qph_record_latent(new.sts.out, sts.dummy, j)
      new.sts.out$E.sts2[j,] <- sts.dummy$E.sts2
      ########################
      uts.dummy <- update_uts(y[j,],
                              cur.theta.out$exps[j,], 
                              cur.theta.out$exps2[j,], 
                              new.sts.out$E.sts[j,], 
                              new.sts.out$E.sts2[j,], 
                              cur.gamsig.out$E.inv.sigma[j,], 
                              cur.gamsig.out$E.a2.invb.inv.sigma[j,], 
                              cur.gamsig.out$E.invb.inv.sigma[j,], 
                              cur.gamsig.out$E.c.invb.absgam[j,], 
                              cur.gamsig.out$E.c2.invb.absgam2.sigma[j,]) 
      new.uts.out$E.uts[j,] <- uts.dummy$E.uts
      if (identical(Sys.getenv("QUANTILE_SCALE_FACTOR_MODE", "legacy"), "structured_ig")) new.uts.out <- qph_record_latent(new.uts.out, uts.dummy, j)
      new.uts.out$E.inv.uts[j,] <- uts.dummy$E.inv.uts
      ########################
     gamsig.dummy <- update_gamma_sigma(y[j,], TT, 
                                         PriorGamma[j,],
                                         PriorSigma[j,],
                                         cur.gamsig.out$E.gam[j,], 
                                         cur.gamsig.out$V.gam[j,], 
                                         cur.gamsig.out$E.sigma[j,], 
                                         cur.gamsig.out$V.sigma[j,], 
                                         cur.theta.out$exps[j,], 
                                         cur.theta.out$exps2[j,], 
                                         new.sts.out$E.sts[j,], 
                                         new.sts.out$E.sts2[j,], 
                                         new.uts.out$E.uts[j,], 
                                         new.uts.out$E.inv.uts[j,],
                                         cur.gamsig.out$E.sigma[j,], 
                                         cur.gamsig.out$E.gam[j,])    
      new.gamsig.out$E.gam[j,] <- gamsig.dummy$E.gam
      new.gamsig.out$E.sigma[j,] <- gamsig.dummy$E.sigma
      new.gamsig.out$E.inv.sigma[j,] <- gamsig.dummy$E.inv.sigma
      new.gamsig.out$E.c2.invb.absgam2.sigma[j,] <- gamsig.dummy$E.c2.invb.absgam2.sigma
      new.gamsig.out$E.c.invb.absgam[j,] <- gamsig.dummy$E.c.invb.absgam
      new.gamsig.out$E.c.a.invb.absgam[j,] <- gamsig.dummy$E.c.a.invb.absgam
      new.gamsig.out$E.a2.invb.inv.sigma[j,] <- gamsig.dummy$E.a2.invb.inv.sigma
      new.gamsig.out$E.invb.inv.sigma[j,] <- gamsig.dummy$E.invb.inv.sigma
      new.gamsig.out$E.a.invb.inv.sigma[j,] <- gamsig.dummy$E.a.invb.inv.sigma
  theta_s <- gamsig.dummy$E.theta[1]
  theta_g <- gamsig.dummy$E.theta[2]
  samp.LD <- rmvnorm(n = n.samp, mean = c(theta_s, theta_g), sigma = gamsig.dummy$Hess.LD)
  if (isTRUE(UNIV_AL_MODE)) {
    samp.gamma[j,] = rep(0, n.samp)
  } else {
    samp.gamma[j,] = LL+(-LL+UU)*exp(-exp(samp.LD[,2]))
  }
  samp.sigma[j,] = exp(samp.LD[,1]) 
  # Generalized Inverse Gausian Sampling
  samp.uts[j,,] = t(sample_gig_devroye_vector(n.samp, uts.dummy$uts.lambda, uts.dummy$uts.psi, uts.dummy$uts.chi))
  # Truncated normal
  if (isTRUE(UNIV_AL_MODE)) {
    samp.sts[j,,] = 0
  } else {
    samp.sts[j,,] = t(sample_truncnorm(n.samp, TT, sts.dummy$sts.mu, sts.dummy$sts.sig2) )
  }
}   
########################
FFF <- (new.gamsig.out$E.c.invb.absgam[,] * new.sts.out$E.sts + new.gamsig.out$E.a.invb.inv.sigma[,]/new.uts.out$E.inv.uts) / new.gamsig.out$E.invb.inv.sigma[,] 
QQQ <- 1/(new.gamsig.out$E.invb.inv.sigma[,] * new.uts.out$E.inv.uts)
if(J>0){
QQQ <- array(apply(QQQ, 2, function(col) diag(col)), dim = c(J+1, J+1, TT))
}else{
  QQQ <- array(QQQ, dim = c(J+1, J+1, TT))
}
update.theta <- update_theta_cpp(GG, m0, C0, FFF, QQQ, FF, y, ex.df.mat, ex.df.mat.k, Ones, p, J, ppx, TT, k, dM)    
FF_t <- aperm(FF, c(2, 1, 3))
multiply_matrices <- function(slice_index) {
  FF_t[,,slice_index] %*% update.theta$sm[,slice_index]
}
result_list <- lapply(1:ncol(update.theta$sm), multiply_matrices)
result_array <- array(unlist(result_list), dim = c(J+1, 1, ncol(update.theta$sm)))
result_array <- aperm(result_array, c(1, 3, 2))[,,1]
exps <- result_array
compute_product_1 <- function(t) {
  FF_t_slice <- FF_t[,,t]
  sC_slice <- update.theta$sC[,,t]
  FF_slice <- FF[,,t]
  result_slice <- t(FF_slice)%*%sC_slice%*%(FF_slice )
  return(result_slice)
}
result_list_1 <- lapply(1:dim(FF)[3], compute_product_1)
vars_1 <- simplify2array(result_list_1)
if(J>0){
vars <- (apply(vars_1, 3, function(x) diag(x)))
exps2 = exps^2 + vars
}else{
exps2 = exps^2 + vars_1
vars_1 <- array( vars_1, c(1,TT) )  
exps2 <- array( exps2, c(1,TT) )  
exps <- array( exps, c(1,TT) )    
}
new.theta.out  <- update.theta 
new.theta.out$exps  <- exps
new.theta.out$exps2  <- exps2
new.theta.out$vars  <- vars
result <- generate_samples(n.samp, TT, nrow(FF) - J, J, FF, new.theta.out$sC, new.theta.out$sm, samp.sigma, p0, samp.gamma, samp.sts)

} # Legacy terminal-refresh branch.
run.time = tictoc::toc(quiet = TRUE)
########################
if (verbose) {
  cat(sprintf("Sampling finished:  %s seconds", round(run.time$toc - run.time$tic, 3)), "\n")
}
save_variables <- function(var_names, filename, dir_path) {
  default_out <- file.path(dir_path, filename)
  out <- Sys.getenv("UNIFIED_UNIV_RDATA_OUT", "")
  out_dir <- Sys.getenv("UNIV_OUT_DIR", "")
  file_path <- if (nzchar(out)) {
    out
  } else if (nzchar(out_dir)) {
    file.path(out_dir, filename)
  } else {
    default_out
  }
  dir.create(dirname(file_path), recursive = TRUE, showWarnings = FALSE)
  save_cmd <- paste("save(", paste(var_names, collapse = ", "), ", file = file_path)")
  eval(parse(text = save_cmd))
  cat("Variables saved to:", file_path, "\n")
}
result_suffix <- sprintf("%.0f", p0 * 100)



# Define the variable names
samp.gamma_name <- paste0("samp.gamma_", result_suffix, ending)
samp.sigma_name <- paste0("samp.sigma_", result_suffix, ending)
samp.uts_name <- paste0("samp.uts_", result_suffix, ending)
samp.sts_name <- paste0("samp.sts_", result_suffix, ending)
samp.theta_name <- paste0("samp.theta_", result_suffix, ending)
samp.post.pred_name <- paste0("samp.post.pred_", result_suffix, ending)
new.uts.out_name <- paste0("new.uts.out_", result_suffix, ending)
new.sts.out_name <- paste0("new.sts.out_", result_suffix, ending)
new.gamsig.out_name <- paste0("new.gamsig.out_", result_suffix, ending)
new.theta.out_name <- paste0("new.theta.out_", result_suffix, ending)
seq.gamma_name <- paste0("seq.gamma_", result_suffix, ending)
seq.sigma_name <- paste0("seq.sigma_", result_suffix, ending)
seq.elbo_name <- paste0("seq.elbo_", result_suffix, ending)
delta_name <- paste0("delta_", result_suffix, ending)
# Create the delta variable with the result suffix
assign(delta_name, delta)
assign(samp.gamma_name, samp.gamma)
assign(samp.sigma_name, samp.sigma)
assign(samp.uts_name, samp.uts)
assign(samp.sts_name, samp.sts)
assign(samp.theta_name, result$samp_theta)
assign(samp.post.pred_name, result$samp_post_pred)
assign(new.uts.out_name, new.uts.out)
assign(new.sts.out_name, new.sts.out)
assign(new.gamsig.out_name, new.gamsig.out)
if (!is.null(univ_covariate_state)) {
  new.theta.out$covariate_state <- univ_covariate_state
  new.theta.out$specification_id <- univ_covariate_state$specification_id
  # Endpoint summaries retain the joint theta/beta/zeta/psi uncertainty.
  new.theta.out$forecast_state_moments <- univar_quantile_direct_forecast_moments(
    univ_covariate_state, new.theta.out$sm[, TT], new.theta.out$sC[, , TT])
}
assign(new.theta.out_name, new.theta.out)
assign(seq.gamma_name, seq.gamma)
assign(seq.sigma_name, seq.sigma)
assign(seq.elbo_name, seq.elbo)
# List of variables to save
vars_to_save <- c(samp.gamma_name, samp.sigma_name, samp.uts_name, samp.sts_name, samp.theta_name, samp.post.pred_name, new.uts.out_name, new.sts.out_name, new.gamsig.out_name, new.theta.out_name, seq.gamma_name, seq.sigma_name, seq.elbo_name, delta_name)
# Save the variables
univ_output_version <- if (isTRUE(univ_direct_settings$enabled)) "_direct_v1" else ""
save_variables(vars_to_save, paste0("variables_", result_suffix, ending, univ_output_version, ".RData"), "/data/muscat_data/jaguir26/project1_ucsc_phd")

summary_log <- Sys.getenv("UNIV_THEORY_SUMMARY_LOG", "")
final_sigma <- suppressWarnings(as.numeric(new.gamsig.out$E.sigma[1, 1]))
final_gamma <- suppressWarnings(as.numeric(new.gamsig.out$E.gam[1, 1]))
final_elbo <- suppressWarnings(as.numeric(utils::tail(seq.elbo, 1L)))
write_summary_log(
  summary_log,
  c(
    "implementation_mode=legacy_bridge",
    sprintf("specification_id=%s", univ_direct_settings$specification_id),
    sprintf("direct_regression_enabled=%s", tolower(as.character(univ_direct_settings$enabled))),
    sprintf("likelihood_mode=%s", UNIV_LIKELIHOOD_MODE),
    sprintf("quantile=%.2f", as.numeric(p0)),
    sprintf("q_num=%d", as.integer(round(p0 * 100))),
    sprintf("output_path=%s", Sys.getenv("UNIFIED_UNIV_RDATA_OUT", "")),
    sprintf("sigma=%.8f", final_sigma),
    sprintf("gamma=%.8f", final_gamma),
    sprintf("T=%d", as.integer(TT)),
    sprintf("p0=%.6f", as.numeric(p0)),
    sprintf("n_samp=%d", as.integer(n.samp)),
    sprintf("elbo_final=%.10f", final_elbo)
  )
)
}
errors <- matrix(new.theta.out$standard_forecast_errors[1,], ncol = 1)
s <- 0.5 * compute_kl_divergence(errors)
s <- s + 0.5 *  estimate_kl_divergence(new.theta.out$standard_forecast_errors[1,])
######################
######################
######################
print(c(s, elbo, delta))
flush.console()

if (is.nan(s)) {
  print("Assigning Inf to NaN")
  flush.console()
  s <- Inf
}

return(s)
######################
######################
######################
} 

initial_delta   <- c(0.9999995, 0.9997, 0.9997, 0.9997, 0.8995)
# initial_delta <- c(0.999999, 0.9952, 0.995, 0.9997, 0.977) 
# initial_delta <- c(df_t  , df_s1 , df_s2 , df_s67, lambda)

initial_delta <- c(
  read_env_num("UNIV_DF_T", initial_delta[[1L]]),
  read_env_num("UNIV_DF_S1", initial_delta[[2L]]),
  read_env_num("UNIV_DF_S2", initial_delta[[3L]]),
  read_env_num("UNIV_DF_S67", initial_delta[[4L]]),
  read_env_num("UNIV_LAMBDA", initial_delta[[5L]])
)
cat(sprintf(
  "[univ_legacy_env_delta] df_t=%.8f df_s1=%.8f df_s2=%.8f df_s67=%.8f lambda=%.8f\n",
  initial_delta[[1L]], initial_delta[[2L]], initial_delta[[3L]],
  initial_delta[[4L]], initial_delta[[5L]]
))
flush.console()


upper_bounds <- c(rep(0.985, (length(initial_delta)-1)), 1.0e-6)   
upper_bounds <- rep(0.9999999, length(initial_delta))  

# Define the optimization options
opts <- list("algorithm" = "NLOPT_LN_BOBYQA",  # Using a derivative-free algorithm
             "xtol_rel" = 1.0e-6,
             "maxeval" = 1000)

# Define the objective function for minimization
objective_deltas_min <- function(delta) {
  objective_deltas(delta, FALSE, TRUE)  # Minimize the negative of the original function
}

# # Perform the optimization
# result <- nloptr(x0 = initial_delta,
#                  eval_f = objective_deltas_min,  # Objective function
#                  lb = lower_bounds,
#                  ub = upper_bounds,
#                  opts = opts)
# d = as.numeric(c(result$solution))

# print(result)


d <- initial_delta
############################################
objective_deltas(
  d,
  SIMS = env_flag("UNIV_SIMS_ENABLED", TRUE),
  use_covariates = env_flag("UNIV_USE_COVARIATES", TRUE)
);
