# Optional forecast figures from compact records; no model or historical fit is
# loaded. Source compact_outputs.R first. Exporting a record creates no figure.

cco_plot_style <- function() {
  list(median = "#174A75", band90 = "#DCE8F2", band60 = "#9EBFD8",
       observed = "#1A1A1A", width_inches = 9, height_inches = 5.4,
       png_width = 1400L, png_height = 840L, png_res = 150L)
}

cco_plot_data <- function(output_dir, observations = NULL) {
  # Plotting keeps source/input identity checks but does not open the separately
  # referenced verification files, even when scores were saved in the record.
  out <- cco_read(output_dir, verify_refs = TRUE, verify_verification_refs = FALSE)
  record <- out$record
  q <- record$final_quantiles_raw
  data <- data.frame(target_date = record$target_dates,
    lower90 = unname(q[1L, ]), lower60 = unname(q[2L, ]),
    median = unname(q[4L, ]), upper60 = unname(q[6L, ]), upper90 = unname(q[7L, ]))
  if (!is.null(observations)) {
    cco_require(is.data.frame(observations) &&
      identical(names(observations), c("target_date", "observed_raw")) &&
      identical(as.character(observations$target_date), record$target_dates) &&
      is.numeric(observations$observed_raw) &&
      all(is.finite(observations$observed_raw)) && all(observations$observed_raw >= 0),
      "Explicit observations must have exactly aligned target_date and observed_raw columns")
    data$observed_raw <- as.double(observations$observed_raw)
  }
  list(data = data, variant = record$metadata$variant, origin = record$metadata$origin,
    decision_time = record$metadata$decision_time, role = record$metadata$role,
    run_id = record$metadata$run_id, style = cco_plot_style(),
    observation_source = if (is.null(observations)) "none_requested" else "explicit_argument",
    quantile_source = "final_issued_forecast_raw_type7", source_input_references_verified = TRUE,
    external_verification_read = FALSE)
}

cco_plot_label <- function(variant) {
  families <- c(N = "Gaussian", AL = "Asymmetric Laplace", exAL = "Extended asymmetric Laplace")
  structures <- c("U-T1" = "univariate transfer", "M-T0" = "multivariate, historical transfer",
                  "M-T1" = "multivariate transfer")
  for (family in names(families)) for (structure in names(structures))
    if (identical(variant, paste(family, structure, sep = "-")))
      return(paste0(families[[family]], ": ", structures[[structure]]))
  variant
}

cco_plot_forecast <- function(output_dir, figure_path, observations = NULL) {
  plot_data <- cco_plot_data(output_dir, observations)
  cco_require(is.character(figure_path) && length(figure_path) == 1L &&
                !file.exists(figure_path), "Require a fresh figure path")
  extension <- tolower(tools::file_ext(figure_path))
  cco_require(extension %in% c("pdf", "png"), "Figure extension must be pdf or png")
  parent <- dirname(figure_path)
  cco_require(dir.exists(parent), "Create the figure parent directory explicitly before plotting")
  parent <- normalizePath(parent, mustWork = TRUE)
  record_root <- normalizePath(output_dir, mustWork = TRUE)
  cco_require(!identical(parent, record_root) &&
    !startsWith(paste0(parent, "/"), paste0(record_root, "/")),
    "Figures must remain outside the immutable compact record directory")
  destination <- file.path(parent, basename(figure_path))
  temporary <- tempfile(pattern = ".compact_figure_", tmpdir = parent)
  on.exit(if (file.exists(temporary)) unlink(temporary), add = TRUE)
  style <- plot_data$style
  if (extension == "pdf") grDevices::pdf(temporary, width = style$width_inches,
    height = style$height_inches, onefile = FALSE, useDingbats = FALSE)
  else grDevices::png(temporary, width = style$png_width, height = style$png_height,
                      res = style$png_res)
  device <- grDevices::dev.cur()
  on.exit(if (device %in% grDevices::dev.list()) grDevices::dev.off(device), add = TRUE)
  d <- plot_data$data
  x <- as.numeric(as.Date(d$target_date))
  observed <- if (is.null(observations)) numeric() else d$observed_raw
  ymax <- max(c(d$upper90, observed))
  if (ymax == 0) ymax <- 1
  padded <- ymax * 1.06
  if (is.finite(padded)) ymax <- padded
  graphics::par(mar = c(5.2, 4.5, 4.1, 1.1))
  graphics::plot(x, d$median, type = "n", xaxt = "n", ylim = c(0, ymax),
    xlim = if (length(x) == 1L) x + c(-.5, .5) else range(x),
    xlab = "Target date (UTC day starts)", ylab = expression(Discharge~(m^3/s)),
    main = cco_plot_label(plot_data$variant))
  graphics::polygon(c(x, rev(x)), c(d$lower90, rev(d$upper90)),
                    col = style$band90, border = NA)
  graphics::polygon(c(x, rev(x)), c(d$lower60, rev(d$upper60)),
                    col = style$band60, border = NA)
  graphics::lines(x, d$median, col = style$median, lwd = 2)
  if (length(x) == 1L) {
    graphics::segments(x, d$lower90, x, d$upper90, col = style$band90, lwd = 9)
    graphics::segments(x, d$lower60, x, d$upper60, col = style$band60, lwd = 5)
    graphics::points(x, d$median, col = style$median, pch = 16L)
  }
  if (length(observed)) graphics::lines(x, observed, type = "o", pch = 16L,
                                       col = style$observed, lwd = 1)
  ticks <- sort(unique(c(x[1L], tail(x, 1L), pretty(range(x), n = min(5L, length(x))))))
  ticks <- ticks[ticks >= min(x) & ticks <= max(x)]
  graphics::axis(1L, at = ticks, labels = format(as.Date(ticks, origin = "1970-01-01"), "%b %d\n%Y"), cex.axis = .85)
  graphics::mtext(paste("Origin:", plot_data$origin, " | Decision:", plot_data$decision_time),
                  side = 3L, line = .45, cex = .73)
  labels <- c("Predictive median", "90% predictive interval", "60% predictive interval")
  colors <- c(style$median, NA, NA); fills <- c(NA, style$band90, style$band60)
  lty <- c(1L, NA, NA); pch <- c(NA, NA, NA)
  if (length(observed)) {
    labels <- c("Observed", labels); colors <- c(style$observed, colors)
    fills <- c(NA, fills); lty <- c(1L, lty); pch <- c(16L, pch)
  }
  graphics::legend("topleft", legend = labels, col = colors, fill = fills, border = NA,
                    lty = lty, pch = pch, lwd = 2, bty = "n", cex = .8)
  grDevices::dev.off(device)
  cco_require(file.exists(temporary) && file.info(temporary)$size > 0 &&
    !file.exists(destination) && file.rename(temporary, destination), "Figure publication failed")
  invisible(list(path = normalizePath(destination), sha256 = cco_sha256(destination),
    bytes = unname(file.info(destination)$size), format = extension, plot_data = plot_data))
}
