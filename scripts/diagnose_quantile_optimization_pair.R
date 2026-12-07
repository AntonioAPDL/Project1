#!/usr/bin/env Rscript
# Read saved bounded pair witnesses only; no model/update/draw is executed.
args <- commandArgs(TRUE)
stopifnot(length(args)==2L,dir.exists(args[1]),!file.exists(args[2]))
dir.create(args[2],recursive=TRUE)
sha <- function(p)digest::digest(file=p,algo='sha256')
paths <- file.path(args[1],sprintf('factor_p%02d_exal.rds',c(5,20,35,50,65,80,95)))
stopifnot(all(file.exists(paths)))
before <- vapply(paths,sha,''); details <- list()
for(path in paths) {
 x<-readRDS(path);a<-x$baseline$factor_metadata$payload;b<-x$candidate$factor_metadata$payload
 bits<-function(z)serialize(z,NULL,version=2L)
 ga<-a$math$grid;gb<-b$math$grid
 original<-names(gb)[seq_len(31L)];derived<-setdiff(names(gb),original)
 append_derived<-function(z){z$log_weight<-gb$log_weight;z$normalized_weight<-gb$normalized_weight;z$weight<-gb$weight;z}
 grow_columns<-lapply(gb[original],function(x){n<-length(x);z<-x[-n];z[n]<-x[n];z})
 variants<-list(one_rbind=do.call(rbind,list(gb)),two_rbind=rbind(gb[1L,,drop=FALSE],gb[-1L,,drop=FALSE]),
  original31_rbind=append_derived(rbind(gb[1L,original,drop=FALSE],gb[-1L,original,drop=FALSE])),
  original31_last_extension=append_derived(structure(grow_columns,row.names=.row_names_info(gb,0L),class='data.frame')))
 details[[basename(path)]]<-list(payload_equal=identical(a,b),payload_strict_equal=identical(a,b,num.eq=FALSE,attrib.as.set=FALSE),
  payload_serialized_equal=identical(bits(a),bits(b)),
  changed_payload_fields=as.list(names(a)[!vapply(names(a),function(n)identical(bits(a[[n]]),bits(b[[n]])),FALSE)]),
  changed_math_fields=as.list(names(a$math)[!vapply(names(a$math),function(n)identical(bits(a$math[[n]]),bits(b$math[[n]])),FALSE)]),
  changed_grid_columns=as.list(names(ga)[!vapply(names(ga),function(n)identical(ga[[n]],gb[[n]],num.eq=FALSE,attrib.as.set=FALSE),FALSE)]),
  serialized_column_differences=as.list(names(ga)[!vapply(names(ga),function(n)identical(bits(ga[[n]]),bits(gb[[n]])),FALSE)]),
  serialized_attribute_differences=as.list(names(attributes(ga))[!vapply(names(attributes(ga)),function(n)identical(bits(attr(ga,n)),bits(attr(gb,n))),FALSE)]),
  serialized_lengths=c(length(bits(ga)),length(bits(gb))),
  serialized_first_difference=which(bits(ga)!=bits(gb))[1],
  grid_serialized_equal=identical(bits(ga),bits(gb)),
  rebind_serialization_matches=lapply(variants,function(z)identical(bits(ga),bits(z))),
  variant_mismatching_columns=lapply(variants,function(z)as.list(names(ga)[!vapply(names(ga),function(n)identical(bits(ga[[n]]),bits(z[[n]])),FALSE)])),
  variant_inspect=lapply(variants,function(z)c(capture.output(.Internal(inspect(z)))[1],capture.output(.Internal(inspect(z$gamma)))[1])),
  baseline_grid_inspect=capture.output(.Internal(inspect(ga)))[1],candidate_grid_inspect=capture.output(.Internal(inspect(gb)))[1],
  baseline_column_inspect=capture.output(.Internal(inspect(ga$gamma)))[1],
  candidate_column_inspect=capture.output(.Internal(inspect(gb$gamma)))[1],
  baseline_column_raw_head=as.integer(head(bits(ga$gamma),32L)),candidate_column_raw_head=as.integer(head(bits(gb$gamma),32L)),
  grid_attributes_a=as.list(names(attributes(ga))),grid_attributes_b=as.list(names(attributes(gb))),
  row_names_a=list(raw_head=head(.row_names_info(ga,0L)),raw_type=typeof(.row_names_info(ga,0L)),raw_length=length(.row_names_info(ga,0L)),count=.row_names_info(ga,1L)),
  row_names_b=list(raw_head=head(.row_names_info(gb,0L)),raw_type=typeof(.row_names_info(gb,0L)),raw_length=length(.row_names_info(gb,0L)),count=.row_names_info(gb,1L)))
}
jsonlite::write_json(details,file.path(args[2],'differences.json'),auto_unbox=TRUE,pretty=TRUE,null='null',na='null')
stopifnot(identical(before,vapply(paths,sha,'')))
jsonlite::write_json(list(schema_version=1L,kind='saved_pair_representation_diagnosis',rows=list(
 list(id='diagnostic_completed',status='pass',scope='Saved failed candidate inspection only',metrics=list(files=length(paths),inputs_unchanged=TRUE))),
 metadata=list(candidate_qualified=FALSE,input_sha256=as.list(setNames(before,paths)))),file.path(args[2],'evidence.json'),auto_unbox=TRUE,pretty=TRUE)
