# Explicit, read-only GloFAS replacement over the immutable base preparation.
# Only the GloFAS values change; source acceptance and fitting remain separate.
glofas_spatial_input_preparation <- function(handoff_path, repo_root = getwd()) {
  need <- function(ok, text) if (!isTRUE(ok)) stop(text, call. = FALSE)
  read <- function(path) jsonlite::read_json(path, simplifyVector = FALSE)
  checked <- function(ref) {
    need(is.list(ref) && file.exists(ref$path) && file.info(ref$path)$size == ref$bytes &&
      identical(digest::digest(file = ref$path, algo = "sha256"), ref$sha256), "Spatial overlay identity changed")
    ref$path
  }
  handoff <- read(handoff_path)
  need(identical(handoff$kind, "glofas_spatial_input_preparation_handoff_v1") &&
    identical(handoff$fitting_authorized, FALSE) && identical(handoff$source_adopted, FALSE),
    "Require an explicit preparation-only spatial handoff")
  report <- read(checked(handoff$paired_inputs))
  independent <- read(checked(handoff$independent_readback))
  need(identical(independent$status,"PASS") && identical(independent$report,handoff$paired_inputs),
    "Require the independent readback for these exact paired inputs")
  decision <- read(checked(report$decision))
  need(identical(report$status, "PASS_PAIRED_LOCAL_EXTRACTION") &&
    identical(unlist(report$selected_cell), c(37.05,-122.15)) &&
    identical(decision$status, "SELECT_WESTERN_CELL_FOR_PAIRED_INPUT_PREPARATION") &&
    identical(decision$forecast_scores_used, FALSE) && length(report$forecasts) == 51L &&
    length(report$history) == 2L && identical(report$fitting_authorized, FALSE),
    "Require complete paired extraction under the geographic decision")
  checked(report$code)
  source(file.path(repo_root,"R/calibration/retrospective_input_preparation.R"), local = TRUE)
  base <- retrospective_input_preparation(checked(handoff$base_history_policy), repo_root)
  need(identical(report$base_release, base$policy$input_release), "Spatial overlay base release differs")
  records <- c(report$history,report$forecasts)
  need(all(vapply(records, function(r) isTRUE(r$old_cell_maximum_error <= 1e-10) &&
    identical(r$exact_cells_verified,TRUE), TRUE)), "Paired old-cell parity is incomplete")
  engine <- new.env(parent = baseenv()); engine$tail <- utils::tail
  for (file in c("shared_inputs_v2.R","shared_product_forecasts_v2.R"))
    sys.source(file.path(repo_root,"R/calibration",file), envir=engine)
  cache <- new.env(parent=emptyenv())
  csv <- function(ref) {
    if (!exists(ref$sha256,cache,inherits=FALSE))
      assign(ref$sha256,utils::read.csv(checked(ref),stringsAsFactors=FALSE),cache)
    get(ref$sha256,cache,inherits=FALSE)
  }
  history <- setNames(report$history,vapply(report$history,function(r) r$source$sha256,""))
  forecasts <- setNames(report$forecasts,vapply(report$forecasts,`[[`,"","origin"))
  need(setequal(names(forecasts),base$origins), "Spatial overlay origins differ")
  overlay_hash <- handoff$paired_inputs$sha256
  view <- function(origin, ...) {
    x <- base$view(origin,...); v <- x$view
    meta <- base$release$origins[[origin]]$hydrological_sources
    h <- history[[meta$glofas$history$sha256]]; f <- forecasts[[origin]]
    need(!is.null(h) && identical(f$source,meta$glofas$forecast), "Spatial source mapping differs")
    rows <- csv(h$output); dates <- v$calendar$state_dates
    need(!anyDuplicated(rows$date), "Duplicate spatial history date")
    values <- rows$value[match(dates,rows$date)]
    need(all(is.finite(values)) && all(values>=0), "Missing selected-cell history")
    v$physical$history$glofas_cms <- values
    v$observations$raw_cms[,"glofas"] <- values
    v$observations$log1p_cms[,"glofas"] <- log1p(values)
    scope <- list(paired_inputs_sha256=overlay_hash, selected_cell=report$selected_cell,
      history=h$output, forecast=f$output, geographic_decision=report$decision,
      role="geographically_selected_coarse_basin_proxy", exact_gauge_catchment_equality=FALSE,
      fitting_authorized=FALSE)
    v$glofas_spatial_preparation <- scope
    x$view <- v
    x$products <- engine$shared_inputs_attach_products_v2(v,csv(meta$nwm$forecast),csv(f$output))
    x$glofas_spatial_preparation <- scope
    x$source_release <- list(kind="glofas_spatial_overlay_source_description_v1",
      base_release=report$base_release, paired_inputs=handoff$paired_inputs, selected_glofas=scope,
      fitting_authorized=FALSE, scientific_sources_accepted=FALSE)
    x
  }
  map <- function(input,variant,direct_settings) {
    need(identical(input$glofas_spatial_preparation$paired_inputs_sha256,overlay_hash) &&
      identical(input$view$glofas_spatial_preparation,input$glofas_spatial_preparation),
      "Spatial policy is missing from the prepared view")
    mapped <- base$map(input,variant,direct_settings)
    mapped$binding$glofas_spatial_preparation <- input$glofas_spatial_preparation
    mapped
  }
  list(view=view,map=map,origins=base$origins,base=base,paired_inputs=report,
    fitting_authorized=FALSE)
}
