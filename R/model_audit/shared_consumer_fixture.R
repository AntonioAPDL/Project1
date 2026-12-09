# Deterministic physical synthetic fixtures. No external file, archive, random
# draw, response imputation or production parameter selection is involved.
shared_model_fixture <- function(n_history = 48L, missing = FALSE) {
  stopifnot(length(n_history) == 1L, is.numeric(n_history), n_history == as.integer(n_history),
    n_history >= 16L, n_history <= 64L, is.logical(missing), length(missing) == 1L, !is.na(missing))
  n_history <- as.integer(n_history); origin <- as.Date("2021-01-23")
  dates <- seq(origin - n_history + 1L, origin, by = "day"); t <- seq_len(n_history)
  ppt <- 1.8 + 1.1 * sin(t/3) + .4 * cos(t/7)
  soil <- .28 + .06 * cos(t/6) + .01 * sin(t/2)
  signal <- function(x) 1.3 + .12 * sin(x/5) + .003 * x + .04 * cos(x/3)
  gauge <- expm1(signal(t))
  history <- data.frame(date = as.character(dates), ppt_mm = ppt, soil_m3_m3 = soil,
    gauge_cms = gauge, nwm_cms = expm1(signal(t) + .27 + .04 * cos(t/2)),
    glofas_cms = expm1(signal(t) + .49 + .06 * sin(t/4)),
    gauge_observed = TRUE, nwm_observed = TRUE, glofas_observed = TRUE)
  if (missing) {
    absent <- list(gauge = c(2L, 9L, n_history - 1L, n_history), nwm = c(3L, 4L, 9L), glofas = c(5L, 9L))
    for (source in names(absent)) {
      history[[paste0(source, "_cms")]][absent[[source]]] <- NA_real_
      history[[paste0(source, "_observed")]][absent[[source]]] <- FALSE
    }
  }
  weather <- do.call(rbind, lapply(1:28, function(day) data.frame(
    study_origin = as.character(origin), weather_issue_date = as.character(origin - 1), weather_cycle_hour_utc = 0L,
    target_date = as.character(origin + day), forecast_day = day, member = 0:30,
    precip_mm = (1.8 + sin((n_history + day)/3)) * (1 + (0:30 - 15) / 100),
    soil_m3_m3 = .28 + .05 * cos((n_history + day)/6) + (0:30 - 15) / 10000,
    interval_start_utc = paste0(origin + day, "T00:00:00Z"),
    interval_end_utc = paste0(origin + day + 1, "T00:00:00Z"),
    native_precip_intervals = 4L, native_soil_samples = 4L,
    first_native_endpoint_hours = 24L * (day + 1L) + 6L, last_native_endpoint_hours = 24L * (day + 2L),
    soil_daily_statistic = "six_hour_right_endpoint_mean",
    time_contract = "gefs_point_daily_v3_prior_day00_study_origin_utc_common_6h")))
  product <- function(source) {
    H <- if (source == "nwm") 8L else 28L
    members <- if (source == "nwm") 1:7 else 0:50
    bias <- if (source == "nwm") .27 else .49
    values <- outer(signal(n_history + seq_len(H)) + bias,
      (members - mean(members)) / 300, "+")
    values <- expm1(values)
    colnames(values) <- sprintf("member_%02d", members)
    data.frame(target_date = as.character(origin + seq_len(H)), values, check.names = FALSE)
  }
  nwm <- product("nwm"); glofas <- product("glofas")
  view <- shared_inputs_prepare_v2(history, weather, as.character(origin),
    recipe = "ppt_soil", history_start = as.character(dates[1]), synthetic_fixture = TRUE)
  products <- shared_inputs_attach_products_v2(view, nwm, glofas)
  list(view = view, prepared = view, products = products, history = history,
    weather_members = weather, nwm_members = nwm, glofas_members = glofas,
    truth_raw = expm1(signal(n_history + seq_len(28L))))
}
