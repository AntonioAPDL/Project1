# Summaries of explicit scored calibration records. No fitting or resampling.
gss_read_observations <- function(path) {
  # All-empty reason columns must stay character, rather than becoming logical NA.
  read.csv(path, stringsAsFactors=FALSE,
    colClasses=c("character","numeric","logical","character"))
}

gss_intervals <- function(q, y) {
  cco_require(is.matrix(q) && nrow(q) == 7L && ncol(q) == length(y),
              "Aligned seven-quantile grid required")
  do.call(rbind, lapply(seq_len(3L), function(k) {
    alpha <- 2*cco_probabilities[k]; lower <- q[k, ]; upper <- q[8L-k, ]
    data.frame(target_index=seq_along(y), level=1-alpha, lower=lower, upper=upper,
      width=upper-lower, covered=y>=lower & y<=upper,
      interval_score=upper-lower+2/alpha*(pmax(lower-y,0)+pmax(y-upper,0)))
  }))
}

gss_policy_choice <- function(summary, policy) {
  calibration_relative_choice(summary, policy$reference,
    policy$practical_relative_gain, policy$numerical_tolerance_absolute)
}

gss_leave_one_out <- function(per_origin, summary, policy) {
  do.call(rbind, lapply(sort(unique(per_origin$origin)), function(omitted) {
    rows <- per_origin[per_origin$origin != omitted, , drop=FALSE]
    reduced <- summary
    reduced$objective <- vapply(reduced$candidate, function(id)
      mean(rows$objective[rows$candidate == id]), 0.0)
    choice <- gss_policy_choice(reduced, policy)
    data.frame(omitted_origin=omitted, winner=choice$winner,
      interpretation="Sensitivity only; not an independent validation or confidence interval")
  }))
}

gss_paired <- function(per_origin, reference) {
  baseline <- per_origin[per_origin$candidate == reference, ]
  do.call(rbind, lapply(unique(per_origin$candidate), function(id) {
    x <- per_origin[per_origin$candidate == id, ]
    b <- baseline[match(x$origin, baseline$origin), ]
    cco_require(identical(x$origin,b$origin), "Unpaired origin scores")
    data.frame(candidate=id,origin=x$origin,short_WIS=x$short,long_WIS=x$long,
      objective=x$objective,reference_objective=b$objective,
      absolute_gain=b$objective-x$objective,
      relative_gain=ifelse(b$objective>0,(b$objective-x$objective)/b$objective,NA_real_))
  }))
}
