# Descriptive conditional verification. Explicit calendar definitions only;
# never selects a configuration, threshold, weighting scheme or winner.
cv_need <- function(ok, msg) if (!isTRUE(ok)) stop(msg, call. = FALSE)

calibration_calendar_conditions <- function(origin, target_dates, wet_months, definition_id) {
  day <- as.Date(origin)
  cv_need(length(day)==1L && !is.na(day) && identical(as.character(day), origin) &&
    is.character(target_dates) && length(target_dates)>0L && length(target_dates)<=28L &&
    identical(target_dates, as.character(day+seq_along(target_dates))), "Explicit origin/target calendar required")
  cv_need(is.numeric(wet_months) && length(wet_months)>0L && length(wet_months)<12L &&
    !anyNA(wet_months) && !anyDuplicated(wet_months) && all(wet_months==floor(wet_months)) &&
    all(wet_months %in% 1:12) && is.character(definition_id) && length(definition_id)==1L &&
    nzchar(definition_id), "Declare a finite season definition and identity")
  label <- function(x) ifelse(as.integer(format(as.Date(x), "%m")) %in% wet_months, "wet", "dry")
  data.frame(origin=origin, lead=seq_along(target_dates), target_date=target_dates,
    issue_season=label(origin), target_season=label(target_dates),
    lead_group=ifelse(seq_along(target_dates)<=8L,"1_8","9_28"),
    definition_id=definition_id, stringsAsFactors=FALSE)
}

calibration_conditional_report <- function(records, conditions, role, minimum_origins,
    season_basis=c("issue_season","target_season")) {
  season_basis <- match.arg(season_basis)
  cv_need(is.list(records) && length(records)>0L && is.data.frame(conditions) &&
    all(c("origin","lead","target_date","issue_season","target_season","lead_group","definition_id") %in%
      names(conditions)) && is.character(role) && length(role)==1L &&
    is.numeric(minimum_origins) && length(minimum_origins)==1L &&
    minimum_origins>=1L && minimum_origins==floor(minimum_origins), "Explicit conditional reporting scope required")
  key <- function(x) paste(x$origin,x$lead,sep="/")
  cv_need(!anyDuplicated(key(conditions)) && length(unique(conditions$definition_id))==1L &&
    all(conditions[[season_basis]] %in% c("wet","dry")), "Ambiguous condition definitions")
  variants <- unique(vapply(records,`[[`,"","variant"))
  origins <- sort(unique(vapply(records,`[[`,"","origin")))
  pairs <- vapply(records,function(r)paste(r$variant,r$origin,sep="/"),"")
  cv_need(!anyDuplicated(pairs) && length(pairs)==length(variants)*length(origins) &&
    all(vapply(records,function(r)identical(r$kind,"calibration_masked_verification_v1") &&
      identical(r$role,role) && identical(r$selection_performed,FALSE),FALSE)),
    "Use one verified record per common method/origin and explicit role")
  long <- requested <- intervals <- quantiles <- list()
  expected_grids <- list()
  for (origin in origins) {
    group <- Filter(function(r)identical(r$origin,origin),records); baseline <- group[[1L]]
    cv_need(length(group)==length(variants) && all(vapply(group,function(r)
      identical(r$verification_case_sha256,baseline$verification_case_sha256) &&
      identical(r$cases,baseline$cases) && identical(r$observations,baseline$observations),FALSE)),
      "Conditional comparisons require identical cases, masks and observations")
    for (r in group) {
      tags <- conditions[match(key(r$cases),key(conditions)),,drop=FALSE]
      cv_need(!anyNA(tags$origin) && identical(tags$target_date,r$cases$target_date),
        "Missing or changed condition calendar")
      cases <- cbind(r$cases[,c("origin","lead","target_date","eligible","exclusion_reason")],
        tags[,c(season_basis,"lead_group"),drop=FALSE]);names(cases)[6L]<-"season"
      cases$variant <- r$variant; requested[[length(requested)+1L]]<-cases
      if (is.null(r$scores)) {
        cv_need(!any(cases$eligible), "Eligible cases lack scores")
        next
      }
      scores <- r$scores$per_target
      joined <- cases[match(scores$target_index,cases$lead),,drop=FALSE]
      cv_need(all(joined$eligible) && identical(joined$target_date,scores$target_date) &&
        nrow(joined)==sum(cases$eligible) && !anyDuplicated(scores$target_index), "Score rows differ from eligible conditional cases")
      joined$wis_raw <- scores$wis_raw
      cv_need(all(is.finite(joined$wis_raw)) && all(joined$wis_raw>=0),"Invalid conditional WIS")
      joined$wis_log1p <- scores$wis_log1p
      cv_need(all(is.finite(joined$wis_log1p)) && all(joined$wis_log1p>=0),
        "Invalid conditional log1p WIS")
      long[[length(long)+1L]]<-joined
      # The sidecars have already replayed these diagnostics from the final
      # predictive distribution. Preserve the same cases and origin weighting.
      for (component in c("intervals", "quantile_coverage")) {
        table <- r$scores[[component]]
        index <- match(table$target_index, cases$lead)
        cv_need(length(index)>0L && !anyNA(index) && all(cases$eligible[index]) &&
          identical(table$target_date, cases$target_date[index]),
          "Conditional diagnostic rows differ from eligible cases")
        label <- if (component=="intervals") "level" else "probability"
        values <- sort(unique(table[[label]]))
        cv_need(is.numeric(values) && length(values)>0L && all(is.finite(values)) &&
          all(values>0 & values<1) && !anyDuplicated(paste(table$target_index,table[[label]])) &&
          nrow(table)==sum(cases$eligible)*length(values), "Incomplete conditional diagnostic grid")
        if (is.null(expected_grids[[component]])) expected_grids[[component]] <- values else
          cv_need(identical(values,expected_grids[[component]]),
            "Conditional diagnostics require common probability and interval grids")
        detail <- cbind(cases[index,,drop=FALSE], table[,setdiff(names(table),"target_date"),drop=FALSE])
        if (component=="intervals") {
          cv_need(is.logical(detail$covered) && !anyNA(detail$covered) &&
            all(is.finite(detail$width_raw)) && all(detail$width_raw>=0) &&
            all(is.finite(detail$interval_score_raw)) && all(detail$interval_score_raw>=0),
            "Invalid conditional interval diagnostics")
          intervals[[length(intervals)+1L]] <- detail
        } else {
          cv_need(is.logical(detail$observed_below_or_equal) && !anyNA(detail$observed_below_or_equal),
            "Invalid conditional quantile diagnostics")
          detail$check_loss_raw <- with(detail, {
            error <- r$observations$observed_raw[match(target_date,r$observations$target_date)]-quantile_raw
            error*(probability-as.numeric(error<0))
          })
          cv_need(all(is.finite(detail$check_loss_raw)) && all(detail$check_loss_raw>=0),
            "Invalid conditional check loss")
          quantiles[[length(quantiles)+1L]] <- detail
        }
      }
    }
  }
  all_cases<-do.call(rbind,requested); scored<-if(length(long))do.call(rbind,long)else NULL
  summaries<-list()
  for (variant in variants) for (season in c("wet","dry")) for (lead_group in c("1_8","9_28")) {
    cases<-all_cases[all_cases$variant==variant & all_cases$season==season & all_cases$lead_group==lead_group,,drop=FALSE]
    values<-if(is.null(scored))NULL else scored[scored$variant==variant & scored$season==season &
      scored$lead_group==lead_group,,drop=FALSE]
    n_origins<-length(unique(cases$origin)); n_scored<-if(is.null(values))0L else length(unique(values$origin))
    origin_means<-if(n_scored) tapply(values$wis_raw,values$origin,mean) else numeric()
    summaries[[length(summaries)+1L]]<-data.frame(variant=variant,season=season,lead_group=lead_group,
      requested_origins=n_origins,eligible_origins=n_scored,requested_cases=nrow(cases),
      eligible_cases=sum(cases$eligible),excluded_cases=sum(!cases$eligible),
      distinct_eligible_targets=length(unique(cases$target_date[cases$eligible])),
      mean_origin_WIS=if(length(origin_means))mean(origin_means)else NA_real_,
      mean_origin_WIS_log1p=if(n_scored)mean(tapply(values$wis_log1p,values$origin,mean))else NA_real_,
      status=if(!n_scored)"NO_ELIGIBLE_CASES"else if(n_scored<n_origins)"INCOMPLETE_ORIGIN_GROUPS"else
        if(n_scored<minimum_origins)"SPARSE_DESCRIPTIVE_GROUP"else"DESCRIPTIVE_GROUP",
      stringsAsFactors=FALSE)
  }
  # Empty groups remain in the summary above; detailed diagnostics list the
  # supported groups without manufacturing missing coverage or width values.
  aggregate_detail <- function(parts, label, metrics) {
    if (!length(parts)) return(NULL)
    detail <- do.call(rbind,parts)
    grouped <- split(detail,interaction(detail$variant,detail$season,detail$lead_group,
      detail[[label]],drop=TRUE))
    do.call(rbind,lapply(grouped,function(x) {
      out <- x[1L,c("variant","season","lead_group",label),drop=FALSE]
      out$eligible_origins <- length(unique(x$origin))
      out$eligible_cases <- nrow(x)
      out$distinct_eligible_targets <- length(unique(x$target_date))
      for (metric in metrics) out[[paste0("mean_origin_",metric)]] <-
        mean(tapply(as.numeric(x[[metric]]),x$origin,mean))
      out$status <- if(out$eligible_origins<minimum_origins)"SPARSE_DESCRIPTIVE_GROUP"else"DESCRIPTIVE_GROUP"
      out
    }))
  }
  list(kind="conditional_verification_description_v1",summary=do.call(rbind,summaries),
    intervals=aggregate_detail(intervals,"level",c("covered","width_raw","interval_score_raw")),
    quantiles=aggregate_detail(quantiles,"probability",c("observed_below_or_equal","check_loss_raw")),
    requested_cases=all_cases,eligible_scores=scored,season_basis=season_basis,
    definition_id=unique(conditions$definition_id),minimum_origins=minimum_origins,
    interpretation="Origin means among explicit eligible cases; missing groups remain visible; no selection or uncertainty interval",
    selection_performed=FALSE,independence_assumed=FALSE,statistical_precision_guaranteed=FALSE)
}
