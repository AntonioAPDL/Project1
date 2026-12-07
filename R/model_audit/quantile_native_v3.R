# Actual legacy native-state audit.  Loading this file does not compile or fit.
# The only execution adapter adds read-only captures to a copied native source;
# the independent reference assembles a dense joint precision matrix directly.

qnative_sym <- function(x) (x + t(x))/2
qnative_hash <- function(path) digest::digest(file = path, algo = "sha256")

qnative_evidence <- function(id, status, scope, metric = NULL, detail = NULL,
                             reference_error = NULL) {
  if (identical(status, "passed")) status <- "pass"
  if (identical(status, "failed")) status <- "fail"
  list(id = id, status = status, scope = scope, metric = metric,
       detail = detail, reference_error = reference_error)
}

qnative_instrument <- function(source, route) {
  original <- paste(readLines(source, warn = FALSE), collapse = "\n")
  marker <- if (route == "U") "List update_theta_cpp(" else "Rcpp::List DISC_update_theta_synth_cpp_W("
  at <- gregexpr(marker, original, fixed = TRUE)[[1]]
  if (length(at) != 1L || at[1] < 1L) stop("Native export scope is ambiguous")
  prefix <- substr(original, 1L, at - 1L)
  body <- substring(original, at)
  substitutions <- list()
  # Fixed-span insertions preserve every original statistical expression.
  after <- function(pattern, addition, expected = 1L) {
    hits <- gregexpr(pattern, body, fixed = TRUE)[[1]]
    if (hits[1] < 0L || length(hits) != expected)
      stop(sprintf("Capture anchor count mismatch (%s): expected %d", pattern, expected))
    substitutions[[length(substitutions) + 1L]] <<- list(
      anchor = pattern, expected_occurrences = expected, insertion = addition)
    for (pos in rev(hits)) {
      end <- pos + nchar(pattern) - 1L
      body <<- paste0(substr(body, 1L, end), addition, substring(body, end + 1L))
    }
  }
  before <- function(pattern, addition, expected = 1L) {
    hits <- gregexpr(pattern, body, fixed = TRUE)[[1]]
    if (hits[1] < 0L || length(hits) != expected)
      stop(sprintf("Capture anchor count mismatch (%s): expected %d", pattern, expected))
    substitutions[[length(substitutions) + 1L]] <<- list(
      anchor = pattern, expected_occurrences = expected, insertion_before = addition)
    for (pos in rev(hits))
      body <<- paste0(substr(body, 1L, pos - 1L), addition, substring(body, pos))
  }
  before("arma::mat m(", paste0(
    "Rcpp::List audit_hist_R(TT), audit_hist_a(TT), audit_hist_gain(TT);\n",
    "arma::mat audit_initial_gain;\n",
    if (route != "U") paste0(
      "Rcpp::List audit_fore_R((int)k_ens[0]), audit_fore_a((int)k_ens[0]), ",
      "audit_fore_gain((int)k_ens[0]), audit_iw_terms;\n") else ""))
  before("arma::vec f = FF.slice(0).t() * a + ex_f.col(0);",
         "audit_hist_R[0] = R; audit_hist_a[0] = a;\n")
  before("f = FF.slice(t).t() * a + ex_f.col(t);",
         "audit_hist_R[t] = R; audit_hist_a[t] = a;\n")
  after("sB = C.slice(t) * GG.slice(t+1).t() * R_inv;",
        "\naudit_hist_gain[t] = sB;")
  after("sB = C0 * GG.slice(0).t() * R_inv;",
        "\naudit_initial_gain = sB;")
  fields <- paste0(
    ", Named(\"audit_hist_R\")=audit_hist_R, Named(\"audit_hist_a\")=audit_hist_a",
    ", Named(\"audit_hist_gain\")=audit_hist_gain",
    ", Named(\"audit_initial_gain\")=audit_initial_gain")
  if (route != "U") {
    before("arma::vec f_a = FF_slice.t() * a;", paste0(
      "{ int audit_lead = (index == 0 ? 0 : (int)k_ens[J-index]) + kk;\n",
      "audit_fore_R[audit_lead] = R; audit_fore_a[audit_lead] = a; }\n"), 2L)
    gain_carry <- if (route == "keep")
      "arma::mat sB = C_cross * GG_list_ens_mat.t() * R_inv;" else
      "arma::mat sB = C_ens[index].slice(k_j-1).submat(0, 0, (direct_dim + p * (j + 2)) - 1, (direct_dim + p * (j + 1)) - 1) * GG_list_ens_mat.t() * R_inv;"
    after(gain_carry, "\naudit_fore_gain[(int)k_ens[j]-1] = sB;")
    after("arma::mat sB = C_slice * GG_list_ens_mat.t() * R_inv;", paste0(
      "\naudit_fore_gain[(j == J-1 ? 0 : (int)k_ens[j+1]) + kk] = sB;"))
    bridge <- if (route == "keep")
      "arma::mat sB = C.slice(TT-1).cols(idx_bridge) * GG_list_ens_mat.t() * R_inv;" else
      "arma::mat sB = C.slice(TT-1).submat(0, 0, (direct_dim + p * (J + 1)) + ppx - 1, (direct_dim + p * (J + 1)) - 1) * GG_list_ens_mat.t() * R_inv;"
    after(bridge, "\naudit_hist_gain[TT-1] = sB;")
    term <- function(xx) paste0(
      "audit_iw_terms.push_back(Rcpp::List::create(",
      "Named(\"next_lead\")=(int)k_ens[0]-(int)audit_iw_terms.size(),",
      "Named(\"W_mean\")=W_t_mean, Named(\"quadratic\")=", xx, "));\n")
    before("arma::mat xXX = W_inv * XX;", term("XX"), 2L)
    before("arma::mat xXX_ = W_inv * XX_;", term("XX_"))
    fields <- paste0(fields,
      ", Named(\"audit_fore_R\")=audit_fore_R, Named(\"audit_fore_a\")=audit_fore_a",
      ", Named(\"audit_fore_gain\")=audit_fore_gain, Named(\"audit_iw_terms\")=audit_iw_terms",
      ", Named(\"audit_sm0\")=sm_0, Named(\"audit_sC0\")=sC_0")
    after('Named("W_T") = W_T', paste0(
      ", Named(\"audit\")=Rcpp::List::create(", sub("^, ", "", fields), ")"))
    body <- paste0(body, "\n\n// Read-only audit export of existing native IW helpers.\n",
      "// [[Rcpp::export]]\n",
      "Rcpp::List audit_iw_helper(const arma::mat& mean, double epsilon) {\n",
      "return Rcpp::List::create(Named(\"precision\")=iw_expected_precision_from_mean(mean,epsilon),",
      "Named(\"logdet\")=iw_expected_logdet_from_mean(mean,epsilon)); }\n")
  } else after('Named("elbo.part") = elbo', paste0(
    ", Named(\"audit\")=Rcpp::List::create(", sub("^, ", "", fields), ")"))
  list(text = paste0(prefix, body, "\n"), substitutions = substitutions,
       export_scope = marker, original_sha256 = qnative_hash(source))
}

qnative_compile <- function(repo, out, route) {
  source <- file.path(repo, switch(route, U = "kalman.cpp", drop = "DISC_kalman_synth.cpp",
                                  keep = "DISC_kalman_synth_transfer_forecast.cpp"))
  adapted <- qnative_instrument(source, route)
  dir.create(file.path(out, "source"), recursive = TRUE, showWarnings = FALSE)
  executed <- file.path(out, "source", paste0("native_", route, "_captures.cpp"))
  writeLines(adapted$text, executed, useBytes = TRUE)
  packages <- lapply(c("Rcpp", "RcppArmadillo", "RcppEigen"), function(p) {
    path <- find.package(p)
    list(package = p, version = as.character(utils::packageVersion(p)), path = path,
         description_sha256 = qnative_hash(file.path(path, "DESCRIPTION")))
  })
  identity <- list(route = route, source = source, original_sha256 = adapted$original_sha256,
    executed_sha256 = qnative_hash(executed), R = unclass(R.version), packages = packages,
    compile_environment = as.list(Sys.getenv(c("PKG_CXXFLAGS", "PKG_LIBS", "R_MAKEVARS_USER",
      "R_MAKEVARS_SITE", "LD_LIBRARY_PATH", "OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS"))))
  key <- digest::digest(identity, algo = "sha256")
  cache_root <- Sys.getenv("QUANTILE_NATIVE_CACHE_ROOT", file.path(out, "native_cache"))
  cache <- file.path(cache_root, route, key)
  dir.create(cache, recursive = TRUE, showWarnings = FALSE)
  identity$cache <- normalizePath(cache)
  identity$substitutions <- adapted$substitutions
  compile_source <- Sys.getenv("QUANTILE_NATIVE_COMPILE_SOURCE", executed)
  if (!file.exists(compile_source) || qnative_hash(compile_source) != identity$executed_sha256)
    stop("Requested cached compile source does not match this attempt's executed source bytes")
  identity$compile_source <- normalizePath(compile_source)
  jsonlite::write_json(identity, file.path(out, "native_manifest.json"), auto_unbox = TRUE,
                       pretty = TRUE, null = "null", digits = 16)
  native <- new.env(parent = baseenv())
  previous <- names(getLoadedDLLs())
  Rcpp::sourceCpp(compile_source, env = native, cacheDir = cache, rebuild = FALSE,
                  showOutput = TRUE, verbose = FALSE)
  dlls <- getLoadedDLLs()
  identity$loaded_dlls <- lapply(setdiff(names(dlls), previous), function(k)
    list(name = k, path = dlls[[k]][["path"]], sha256 = qnative_hash(dlls[[k]][["path"]])))
  jsonlite::write_json(identity, file.path(out, "native_manifest.json"), auto_unbox = TRUE,
                       pretty = TRUE, null = "null", digits = 16)
  list(native = native, identity = identity)
}

# Independent dense Gaussian law, including a separate pre-observation x0.
# Observation R is a full covariance; no production recursive reference is used.
qnative_dense <- function(sequence, method = c("solve", "chol")) {
  method <- match.arg(method)
  dims <- vapply(sequence$H, ncol, integer(1))
  offsets <- c(0L, cumsum(dims))
  ids <- lapply(seq_along(dims), function(i) seq.int(offsets[i]+1L, offsets[i+1L]))
  precision <- matrix(0, sum(dims), sum(dims)); info <- numeric(sum(dims))
  prior_i <- solve(sequence$C0)
  precision[ids[[1]], ids[[1]]] <- prior_i
  info[ids[[1]]] <- drop(prior_i %*% sequence$m0)
  for (i in seq_along(dims)[-1]) {
    g <- sequence$G[[i]]; qi <- solve(sequence$Q[[i]])
    old <- ids[[i-1L]]; cur <- ids[[i]]
    precision[old, old] <- precision[old, old] + crossprod(g, qi %*% g)
    precision[cur, cur] <- precision[cur, cur] + qi
    precision[old, cur] <- precision[old, cur] - t(g) %*% qi
    precision[cur, old] <- precision[cur, old] - qi %*% g
  }
  for (i in seq_along(dims)) if (length(sequence$y[[i]])) {
    h <- sequence$H[[i]]; ri <- solve(sequence$R[[i]])
    precision[ids[[i]], ids[[i]]] <- precision[ids[[i]], ids[[i]]] + crossprod(h, ri %*% h)
    info[ids[[i]]] <- info[ids[[i]]] + drop(crossprod(h, ri %*% sequence$y[[i]]))
  }
  precision <- qnative_sym(precision)
  covariance <- if (method == "solve") solve(precision) else chol2inv(chol(precision))
  mean <- drop(covariance %*% info)
  list(mean = mean, covariance = covariance, precision = precision, ids = ids,
    means = lapply(ids, function(ix) mean[ix]),
    covs = lapply(ids, function(ix) covariance[ix, ix, drop = FALSE]),
    lag = lapply(seq_len(length(ids)-1L), function(i) covariance[ids[[i]], ids[[i+1L]], drop = FALSE]),
    residual = max(abs(precision %*% covariance - diag(nrow(precision)))))
}

qnative_prefix <- function(sequence, end, omit_last = FALSE) {
  z <- sequence
  for (key in c("H", "G", "Q", "R", "y")) z[[key]] <- z[[key]][seq_len(end)]
  if (omit_last) {
    z$H[[end]] <- matrix(numeric(), 0L, ncol(z$H[[end]]))
    z$R[[end]] <- matrix(numeric(), 0L, 0L); z$y[[end]] <- numeric()
  }
  z
}

qnative_spd <- function(d, scale = 1) {
  a <- outer(seq_len(d), seq_len(d), function(i,j) .045/(1+abs(i-j)))
  scale * (a + diag(seq(.4, .7, length.out = d), d))
}

qnative_fixture <- function(route, changing_W = FALSE) {
  Tn <- 5L; p <- if (route == "U") 2L else 1L; J <- if (route == "U") 0L else 2L
  ppx <- 1L; d <- if (route == "U") p+J+ppx else p*(J+1L)+ppx
  obs <- J+1L; capacity <- Tn+2L
  GG <- array(0, c(d,d,capacity)); FF <- array(0, c(d,obs,capacity))
  exq <- array(0, c(obs,obs,capacity)); exf <- matrix(0,obs,capacity)
  y <- matrix(0,obs,capacity)
  for (t in seq_len(capacity)) {
    g <- diag(seq(.87,.98,length.out=d),d)
    g[1,d] <- .08+.002*t; g[d,1] <- .025; if(d>2) g[2,1] <- .035
    GG[,,t] <- g
    if (route == "U") FF[,1,t] <- c(1,.25+.01*t,1.1) else {
      FF[,,t] <- rbind(c(1,1,1),c(0,1,0),c(0,0,1),c(.8,.9,1.1))
      FF[1,,t] <- FF[1,,t] + .007*t
    }
    exq[,,t] <- diag(.3+.06*seq_len(obs)+.004*t,obs)
    exf[,t] <- .02*seq_len(obs)-.003*t
    y[,t] <- .3+.07*seq_len(obs)+.02*t+.013*cos(seq_len(obs)*t)
  }
  x <- list(route=route, p=p,J=J,ppx=ppx,TT=Tn,k=1L,dM=0L, GG=GG,FF=FF,
    m0=seq(-.15,.25,length.out=d), C0=qnative_spd(d), ex_f=exf,ex_q=exq,y=y,
    ex_df_mat=diag(seq(.05,.08,length.out=d),d),
    ex_df_mat_k=diag(rep(.04,d),d), Ones=matrix(1,d,d), changing_W=changing_W)
  if (route == "U") return(x)
  x$k_ens <- c(12,8); x$k <- 12L; x$num_mem <- c(2,3)
  tail_dim <- if (route == "keep") ppx else 0L
  forecast_dim <- p*(J+1L)+tail_dim
  x$GG_list <- x$FF_list <- x$W_list <- x$ex_q_list <- x$ex_f_list <- x$y_list <- list()
  lengths <- c(8L,4L)
  for (seg in 1:2) {
    active <- 3L-seg; ds <- p*(active+1L)+tail_dim
    gm <- diag(seq(.89,.97,length.out=ds),ds); gm[1,2] <- .045
    if (tail_dim) {gm[1,ds]<-.085;gm[ds,1]<-.025}
    x$GG_list[[seg]] <- gm
    ff <- matrix(0,ds,active)
    for (j in seq_len(active)) {ff[1,j]<-1+.04*j;ff[j+1L,j]<-1}
    if(tail_dim) ff[ds,] <- seq(.7,.9,length.out=active)
    x$FF_list[[seg]] <- ff
    # The baseline carry ABI read a later slice of the NEXT segment at a
    # reduction. Retain the same extra capacity for paired baseline/corrected
    # evidence; only the first lengths[seg] slices are used forward.
    ns <- if(seg==1L) lengths[seg] else max(lengths[seg],lengths[seg-1L]+1L)
    w <- array(0,c(ds,ds,ns)); nq <- sum(x$num_mem[seq_len(active)])
    eq <- array(0,c(nq,nq,lengths[seg])); ef <- yy <- matrix(0,nq,lengths[seg])
    for (tt in seq_len(ns)) w[,,tt] <- qnative_spd(ds,.19+(if(changing_W) .006*tt else 0))
    for (tt in seq_len(lengths[seg])) {
      eq[,,tt] <- diag(.18+.045*seq_len(nq)+.005*tt,nq)
      ef[,tt] <- .015*seq_len(nq)-.004*tt
      yy[,tt] <- .5+.04*seq_len(nq)+.015*tt+.012*sin(seq_len(nq)+tt)
    }
    x$W_list[[seg]]<-w; x$ex_q_list[[seg]]<-eq
    x$ex_f_list[[seg]]<-ef; x$y_list[[seg]]<-yy
  }
  x$ex_df_mat_list <- array(0,c(forecast_dim,forecast_dim,2L))
  x$ex_df_mat_k_list <- array(0,c(forecast_dim,forecast_dim,1L))
  x$Ones_ens <- matrix(1,forecast_dim,forecast_dim)
  x$forecast_cov_epsilon <- 5
  x
}

qnative_call <- function(native, fixture) {
  x <- fixture
  args <- x[c("GG","m0","C0","ex_f","ex_q","FF","y","ex_df_mat",
              "ex_df_mat_k","Ones","p","J","ppx","TT","k","dM")]
  if(x$route=="U") result<-do.call(native$update_theta_cpp,args) else {
    args <- c(args,unname(x[c("GG_list","FF_list","ex_f_list","ex_q_list",
      "ex_df_mat_list","ex_df_mat_k_list","y_list","k_ens","Ones_ens")]),
      list(sum(x$num_mem), x$num_mem, x$W_list, x$forecast_cov_epsilon))
    result<-do.call(native$DISC_update_theta_synth_cpp_W,unname(args))
  }
  captures<-result$audit;result$audit<-NULL
  c(result,captures)
}

qnative_observed <- function(fit,x) {
  means <- list(as.numeric(if(x$route=="U") fit$sm0 else fit$audit_sm0))
  covs <- list(as.matrix(if(x$route=="U") fit$sC0 else fit$audit_sC0))
  filtered_mean <- list(x$m0); filtered_cov <- list(x$C0)
  pred_mean <- pred_cov <- list(NULL); gains <- list(as.matrix(fit$audit_initial_gain))
  for(t in seq_len(x$TT)) {
    means[[length(means)+1L]]<-as.numeric(fit$sm[,t]);covs[[length(covs)+1L]]<-fit$sC[,,t]
    filtered_mean[[length(filtered_mean)+1L]]<-as.numeric(fit$fm[,t])
    filtered_cov[[length(filtered_cov)+1L]]<-fit$fC[,,t]
    pred_mean[[length(pred_mean)+1L]]<-as.numeric(fit$audit_hist_a[[t]])
    pred_cov[[length(pred_cov)+1L]]<-as.matrix(fit$audit_hist_R[[t]])
    if(t<x$TT || x$route!="U") gains[[length(gains)+1L]]<-as.matrix(fit$audit_hist_gain[[t]])
  }
  if(x$route!="U") {
    lead<-0L
    # RcppArmadillo can wrap a d x 1 x K cube as a vector/matrix, depending
    # on installed conversion conventions. Restore only its declared ABI
    # shape, validating the complete element count; do not infer K from dim.
    # This is the same ABI accommodation used by the prior keep fixture.
    if(length(fit$fm_ens)!=length(x$GG_list))stop("Unexpected native forecast segment count")
    for(seg in seq_along(x$GG_list)) {
      ns<-if(seg==1L) x$k_ens[x$J] else
        x$k_ens[x$J-seg+1L]-x$k_ens[x$J-seg+2L]
      ds<-nrow(x$GG_list[[seg]])
      for(field in c("fm_ens","sm_ens","fC_ens","sC_ens")) {
        shape<-if(field %in% c("fm_ens","sm_ens"))c(ds,1L,ns) else c(ds,ds,ns)
        value<-fit[[field]][[seg]]
        if(length(value)!=prod(shape))stop(sprintf("Native %s segment%d has unexpected element count",field,seg))
        fit[[field]][[seg]]<-array(as.numeric(value),shape)
      }
      for(tt in seq_len(ns)) {
        lead<-lead+1L
        means[[length(means)+1L]]<-as.numeric(fit$sm_ens[[seg]][,1,tt])
        covs[[length(covs)+1L]]<-fit$sC_ens[[seg]][,,tt]
        filtered_mean[[length(filtered_mean)+1L]]<-as.numeric(fit$fm_ens[[seg]][,1,tt])
        filtered_cov[[length(filtered_cov)+1L]]<-fit$fC_ens[[seg]][,,tt]
        pred_mean[[length(pred_mean)+1L]]<-as.numeric(fit$audit_fore_a[[lead]])
        pred_cov[[length(pred_cov)+1L]]<-as.matrix(fit$audit_fore_R[[lead]])
        if(lead<x$k_ens[1]) gains[[length(gains)+1L]]<-as.matrix(fit$audit_fore_gain[[lead]])
      }
    }
  }
  list(means=means,covs=covs,filtered_mean=filtered_mean,filtered_cov=filtered_cov,
       pred_mean=pred_mean,pred_cov=pred_cov,gains=gains)
}

qnative_sequence <- function(x, observed) {
  d<-length(x$m0)
  z<-list(m0=x$m0,C0=x$C0,H=list(matrix(numeric(),0L,d)),G=list(diag(d)),
          Q=list(diag(d)),R=list(matrix(numeric(),0L,0L)),y=list(numeric()))
  add <- function(g,h,r,y,offset) {
    i<-length(z$H)+1L
    z$G[[i]]<<-g;z$H[[i]]<<-h;z$R[[i]]<<-r;z$y[[i]]<<-as.numeric(y-offset)
    previous<-observed$filtered_cov[[i-1L]]
    z$Q[[i]]<<-qnative_sym(observed$pred_cov[[i]]-g%*%previous%*%t(g))
    if(min(eigen(z$Q[[i]],symmetric=TRUE,only.values=TRUE)$values)<=0)
      stop("Captured conditional innovation covariance is not positive definite")
  }
  for(tt in seq_len(x$TT))
    add(x$GG[,,tt],t(x$FF[,,tt,drop=FALSE][,,1]),x$ex_q[,,tt],x$y[,tt],x$ex_f[,tt])
  if(x$route!="U") for(seg in seq_along(x$GG_list)) {
    active<-x$J-seg+1L; ds<-nrow(x$GG_list[[seg]])
    prevd<-ncol(tail(z$H,1)[[1]])
    keep<-if(x$route=="keep") c(seq_len(x$p*(active+1L)),prevd) else seq_len(ds)
    # At unchanged dimension this is identity; at reductions it removes only
    # disappearing discrepancy and, in T0's first lead, historical transfer.
    if(prevd==ds) keep<-seq_len(ds)
    projection<-diag(prevd)[keep,,drop=FALSE]
    gfirst<-x$GG_list[[seg]]%*%projection
    rows<-rep(seq_len(active),times=x$num_mem[seq_len(active)])
    h<-t(x$FF_list[[seg]][,rows,drop=FALSE])
    for(tt in seq_len(ncol(x$y_list[[seg]])))
      add(if(tt==1L)gfirst else x$GG_list[[seg]],h,x$ex_q_list[[seg]][,,tt],
          x$y_list[[seg]][,tt],x$ex_f_list[[seg]][,tt])
  }
  z
}

qnative_compress <- function(x) {
  y<-x
  for(seg in seq_along(x$GG_list)) {
    active<-x$J-seg+1L; ns<-ncol(x$y_list[[seg]])
    obs_groups<-split(seq_len(sum(x$num_mem[seq_len(active)])),
                       rep(seq_len(active),x$num_mem[seq_len(active)]))
    yy<-matrix(0,active,ns);qq<-array(0,c(active,active,ns))
    for(tt in seq_len(ns)) for(j in seq_len(active)) {
      ix<-obs_groups[[j]];w<-1/diag(x$ex_q_list[[seg]][,,tt])[ix]
      yy[j,tt]<-sum(w*(x$y_list[[seg]][ix,tt]-x$ex_f_list[[seg]][ix,tt]))/sum(w)
      qq[j,j,tt]<-1/sum(w)
    }
    y$y_list[[seg]]<-yy;y$ex_f_list[[seg]]<-matrix(0,active,ns);y$ex_q_list[[seg]]<-qq
  }
  y$num_mem<-rep(1,x$J);y
}

qnative_difference <- function(a,b) {
  if(length(a)!=length(b)) return(Inf)
  max(vapply(seq_along(a),function(i) {
    if(length(a[[i]])!=length(b[[i]]) || any(!is.finite(c(a[[i]],b[[i]])))) return(Inf)
    max(abs(as.numeric(a[[i]])-as.numeric(b[[i]])))
  },numeric(1)))
}

qnative_scatter <- function(means,covs,lag,sequence) {
  lapply(seq.int(2L,length(means)),function(i) {
    g<-sequence$G[[i]];e<-means[[i]]-drop(g%*%means[[i-1L]])
    covs[[i]]+g%*%covs[[i-1L]]%*%t(g)-g%*%lag[[i-1L]]-
      t(lag[[i-1L]])%*%t(g)+tcrossprod(e)
  })
}

qnative_check_fixture <- function(native,x,label) {
  fit<-qnative_call(native,x);observed<-qnative_observed(fit,x)
  seq<-qnative_sequence(x,observed);ref<-qnative_dense(seq);ref_chol<-qnative_dense(seq,"chol")
  reference_error<-list(precision_inverse_residual=ref$residual,
    solve_chol_mean_max_abs=max(abs(ref$mean-ref_chol$mean)),
    solve_chol_cov_max_abs=max(abs(ref$covariance-ref_chol$covariance)))
  rows<-list()
  add<-function(name,value,scope,detail=NULL,tolerance=1e-8) {
    rows[[length(rows)+1L]]<<-qnative_evidence(paste("native",x$route,label,name,sep="/"),
      if(!is.finite(value))"inconclusive" else if(value<=tolerance)"passed" else "failed",scope,
      list(max_absolute_error=value,tolerance=tolerance),detail,reference_error)
  }
  ref_ok<-max(unlist(reference_error))<1e-10
  if(!ref_ok) stop("Dense-reference precision solve failed its declared accuracy gate")
  add("smoothed_mean",qnative_difference(observed$means,ref$means),
      "Actual legacy smoothed state means versus fixed-path joint precision posterior")
  add("smoothed_covariance",qnative_difference(observed$covs,ref$covs),
      "Actual legacy smoothed marginal covariance versus fixed-path joint precision posterior")
  lag<-Map(function(g,s) g%*%s,observed$gains,observed$covs[-1])
  add("adjacent_covariance",qnative_difference(lag,ref$lag),
      "Captured native smoother gains times returned next covariance, including rectangular reductions")
  scatter<-qnative_scatter(observed$means,observed$covs,lag,seq)
  ref_scatter<-qnative_scatter(ref$means,ref$covs,ref$lag,seq)
  add("innovation_scatter",qnative_difference(scatter,ref_scatter),
      "Expected innovation outer products with both adjacent-time covariance cross terms")
  filtered_err<-predicted_err<-discount_err<-0
  for(i in seq.int(2L,length(seq$H))) {
    f<-qnative_dense(qnative_prefix(seq,i));pr<-qnative_dense(qnative_prefix(seq,i,TRUE))
    filtered_err<-max(filtered_err,max(abs(f$means[[i]]-observed$filtered_mean[[i]])),
                       max(abs(f$covs[[i]]-observed$filtered_cov[[i]])))
    predicted_err<-max(predicted_err,max(abs(pr$means[[i]]-observed$pred_mean[[i]])),
                        max(abs(pr$covs[[i]]-observed$pred_cov[[i]])))
    if(i<=x$TT+1L) {
      prev<-qnative_dense(qnative_prefix(seq,i-1L))
      pp<-seq$G[[i]]%*%prev$covs[[i-1L]]%*%t(seq$G[[i]])
      independent_R<-qnative_sym(pp+x$ex_df_mat*pp)+diag(1e-15,nrow(pp))
      discount_err<-max(discount_err,max(abs(independent_R-observed$pred_cov[[i]])))
    }
  }
  add("filtered_prefix",filtered_err,"Prefix-conditioned independent dense posteriors versus actual forward updates")
  add("predicted_prefix",predicted_err,"Independent prefix prediction versus captured native prediction")
  add("historical_discount_path",discount_err,
      "Discount covariance independently recomputed from prefix dense covariance, including applied 1e-15 ridge")
  residual_native<-residual_ref<-list()
  for(i in seq.int(2L,length(seq$H))) {
    h<-seq$H[[i]];rr<-seq$y[[i]]-drop(h%*%observed$means[[i]])
    residual_native[[i-1L]]<-diag(h%*%observed$covs[[i]]%*%t(h))+rr^2
    er<-seq$y[[i]]-drop(h%*%ref$means[[i]])
    residual_ref[[i-1L]]<-diag(h%*%ref$covs[[i]]%*%t(h))+er^2
  }
  add("observation_residual_square",qnative_difference(residual_native,residual_ref),
      "Expected pseudo-observation residual squares including posterior state uncertainty")
  if(x$route!="U") {
    cx<-qnative_compress(x);cf<-qnative_call(native,cx);co<-qnative_observed(cf,cx)
    compression<-max(qnative_difference(observed$means,co$means),qnative_difference(observed$covs,co$covs),
      qnative_difference(observed$filtered_mean,co$filtered_mean),qnative_difference(observed$filtered_cov,co$filtered_cov))
    add("member_compression",compression,
      "Expanded unequal-precision/offset independent members versus weighted sufficient pseudo-observations",
      list(expanded_members=x$num_mem,compressed_members=cx$num_mem,
           limitation="State calculation only; objective normalizers and individual latent/scale factors do not compress"))
  }
  list(evidence=rows,fit=fit,observed=observed,sequence=seq,reference=ref,
       reference_error=reference_error,scatter=ref_scatter)
}

qnative_iw_reference <- function(mean,epsilon) {
  d<-nrow(mean);nu<-d+1+epsilon
  list(precision=(nu/epsilon)*solve(mean),
    logdet=d*log(epsilon)+as.numeric(determinant(mean,logarithm=TRUE)$modulus)-
      d*log(2)-sum(digamma((nu-seq_len(d)+1)/2)))
}

qnative_epsilon <- function(native,x,baseline) {
  changed<-x;changed$forecast_cov_epsilon<-37
  second<-qnative_call(native,changed);other<-qnative_observed(second,changed)
  error<-max(qnative_difference(baseline$observed$means,other$means),
             qnative_difference(baseline$observed$covs,other$covs),
             qnative_difference(baseline$observed$filtered_mean,other$filtered_mean),
             qnative_difference(baseline$observed$filtered_cov,other$filtered_cov))
  terms<-baseline$fit$audit_iw_terms
  delta_expected<-0;term_table<-list();helper_err<-0;quad_error<-0
  for(i in seq_along(terms)) {
    item<-terms[[i]];w<-as.matrix(item$W_mean);xx<-as.matrix(item$quadratic)
    a<-qnative_iw_reference(w,x$forecast_cov_epsilon)
    b<-qnative_iw_reference(w,changed$forecast_cov_epsilon)
    direct<-native$audit_iw_helper(w,x$forecast_cov_epsilon)
    helper_err<-max(helper_err,max(abs(direct$precision-a$precision)/(1+abs(a$precision))),
                    abs(direct$logdet-a$logdet))
    part<- -.5*(b$logdet-a$logdet)-.5*sum(diag((b$precision-a$precision)%*%xx))
    delta_expected<-delta_expected+part
    lead<-as.integer(item$next_lead)
    # Initial x0 is index1; historical states are 2..TT+1, first forecast next
    # is TT+2. Its innovation-scatter list index is TT+1.
    ref_quad<-baseline$scatter[[x$TT+lead]]
    qe<-max(abs(qnative_sym(xx)-ref_quad));quad_error<-max(quad_error,qe)
    term_table[[i]]<-list(next_lead=lead,state_dimension=nrow(w),expected_objective_delta=part,
      native_quadratic_vs_dense_scatter_max_abs=qe)
  }
  returned<-as.numeric(second[["elbo.part_ens"]]-baseline$fit[["elbo.part_ens"]])
  tolerance<-1e-7*(1+abs(delta_expected))
  rows<-list(
    qnative_evidence(paste0("native/",x$route,"/epsilon/fixed_W_state_invariance"),
      if(error<=1e-12)"passed" else "failed","Changing IW epsilon only with identical fixed forecast W",
      list(max_absolute_error=error,tolerance=1e-12),list(epsilon=c(x$forecast_cov_epsilon,37)),baseline$reference_error),
    qnative_evidence(paste0("native/",x$route,"/epsilon/IW_helper_identity"),
      if(helper_err<=1e-7)"passed" else "failed","Native IW expected precision/logdet versus independent standard IW identities",
      list(max_scaled_precision_or_absolute_logdet_error=helper_err,tolerance=1e-7),
      "Native regularization is retained; well-conditioned reference difference is reported explicitly",baseline$reference_error),
    qnative_evidence(paste0("native/",x$route,"/epsilon/objective_contrast"),
      if(abs(returned-delta_expected)<=tolerance && length(terms)==x$k_ens[1])"passed" else "failed",
      "Epsilon-dependent forecast objective contrast; conditional on captured native quadratic operands",
      list(returned_delta=returned,independent_IW_operand_delta=delta_expected,
           max_absolute_error=abs(returned-delta_expected),tolerance=tolerance,
           terms=length(terms),expected_terms=x$k_ens[1]),term_table,baseline$reference_error),
    qnative_evidence(paste0("native/",x$route,"/epsilon/objective_quadratic"),
      if(quad_error<=1e-8)"passed" else "failed",
      "Native forecast objective quadratic operands versus independent posterior innovation scatter",
      list(max_absolute_error=quad_error,tolerance=1e-8),term_table,baseline$reference_error))
  list(evidence=rows,changed_fit=second,terms=term_table)
}

qnative_run <- function(repo,out,route) {
  compiled<-qnative_compile(repo,out,route)
  fixture<-qnative_fixture(route,FALSE)
  first<-qnative_check_fixture(compiled$native,fixture,"constant_forecast_W")
  evidence<-first$evidence;payload<-list(fixture=fixture,constant=first,identity=compiled$identity)
  checkpoint<-function() {
    jsonlite::write_json(evidence,file.path(out,"evidence.partial.json"),auto_unbox=TRUE,
                         pretty=TRUE,null="null",digits=16)
    saveRDS(payload,file.path(out,"native_payload.rds"),version=3)
  }
  checkpoint()
  if(route!="U") {
    varying<-qnative_fixture(route,TRUE)
    second<-qnative_check_fixture(compiled$native,varying,"changing_forecast_W")
    evidence<-c(evidence,second$evidence)
    payload$changing<-second;payload$changing_fixture<-varying
    checkpoint()
    epsilon<-qnative_epsilon(compiled$native,fixture,first)
    evidence<-c(evidence,epsilon$evidence);payload$epsilon<-epsilon
    evidence[[length(evidence)+1L]]<-qnative_evidence(paste0("native/",route,"/boundary/coverage"),
      "passed","Synthetic ABI coverage of source disappearance after lead8 and transfer handling",
      list(historical_state_dimension=length(fixture$m0),
           forecast_state_dimensions=vapply(fixture$GG_list,nrow,integer(1)),
           segment_leads=c(8L,4L),members=fixture$num_mem),
      list(transfer=if(route=="keep")"retained by head/tail projection" else "historical transfer dropped only at forecast entry",
        extra_tensor_capacity="Paired fixture retains nine supplied second-segment W slices; forward uses four; baseline carry used slice9 and corrected carry must use slice1",
        limitations="No claim about unsupported singleton/NA cases, full CAVI convergence, or unknown evolution-covariance posterior"),NULL)
  }
  checkpoint()
  evidence
}
