# Read-only extension of the adopted inputs; source-scope adoption and fitting
# remain separate. Original P0 views and all their identities are unchanged.
covariate_study_inputs <- function(pointer_path, carry_receipt, repo_root=getwd()) {
  source(file.path(repo_root,"R/calibration/adopted_study_inputs.R"),local=TRUE)
  owner <- adopted_study_inputs(pointer_path,repo_root)
  need <- function(ok,msg)if(!isTRUE(ok))stop(msg,call.=FALSE)
  checked <- function(r) {
    need(file.exists(r$path) && file.info(r$path)$size==r$bytes &&
      digest::digest(file=r$path,algo="sha256")==r$sha256,"Changed covariate carry-in")
    r$path
  }
  receipt <- jsonlite::read_json(carry_receipt,simplifyVector=FALSE)
  need(receipt$status=="CARRY_IN_CANDIDATE_COMPLETE" && receipt$carry_in_days==3L &&
    receipt$overlap_maximum_absolute_error<=1e-10 && !receipt$fitting_authorized &&
    !receipt$source_adopted,"Carry-in candidate has not passed its numerical/source checks")
  receipt_ref <- list(path=normalizePath(carry_receipt),bytes=unname(file.info(carry_receipt)$size),
    sha256=digest::digest(file=carry_receipt,algo="sha256"))
  plan <- jsonlite::read_json(checked(receipt$plan),simplifyVector=FALSE)
  need(identical(plan$source_release,jsonlite::read_json(pointer_path,simplifyVector=FALSE)$release),
    "Carry-in and adopted source release differ")
  carry <- read.csv(checked(receipt$daily),stringsAsFactors=FALSE)
  need(identical(carry$date,c("1992-12-29","1992-12-30","1992-12-31")) &&
    all(is.finite(carry$ppt_mm)) && all(carry$ppt_mm>=0),"Exactly three physical rainfall days required")
  view <- function(origin,recipe="ppt_soil") {
    antecedent <- recipe %in% c("ppt_soil_antecedent","ppt_soil_antecedent_interaction")
    x <- owner$view(origin,recipe=recipe,antecedent_days=3L,
      initial_lag=if(antecedent)"carry_in"else NULL,carry_in=if(antecedent)carry else NULL)
    if(recipe!="ppt_soil")x$covariate_preparation <- list(recipe=recipe,
      carry_in=if(antecedent)receipt_ref else NULL,carry_in_source_adopted=FALSE,
      fitting_authorized=FALSE)
    x
  }
  map <- function(input,variant,direct_settings) {
    m <- owner$map(input,variant,direct_settings)
    if(!is.null(input$covariate_preparation)) {
      m$binding$covariate_preparation <- input$covariate_preparation
      m$calibration$binding <- m$legacy_frame$shared_input_binding <- m$binding
    }
    m
  }
  list(view=view,map=map,origins=owner$origins,source=owner,carry_in=receipt_ref,
       fitting_authorized=FALSE)
}
