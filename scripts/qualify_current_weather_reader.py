#!/usr/bin/env python3
"""One offline, held-source weather-reader readback; no release or model fit."""
from __future__ import annotations

import argparse
import ast
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import selectors
import signal
import subprocess
import time

KIND = 'current_weather_reader_diagnostic_v1'
AUTH_KIND = 'current_weather_reader_diagnostic_authorization_v1'
CAP = 256 * 1024
TIMEOUT = 180
LOG_CAP = 4096
DEFAULT_CONSUMER = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/gefs_service_recovery_20261209_r01/consumer_r01/authorization.json')
FALSE_FLAGS = ('source_adopted', 'source_editions_qualified', 'historical_availability_qualified',
               'fitting_authorized', 'all_nine_model_consumers_qualified', 'common_input_release_accepted')


class Hold(ValueError):
    pass


def need(condition, message):
    if not condition:
        raise Hold(message)


def identity(path):
    p = Path(path)
    need(p.is_absolute() and not p.is_symlink() and p.is_file(), 'Bound absolute regular file required')
    return dict(path=str(p), bytes=p.stat().st_size, sha256=hashlib.sha256(p.read_bytes()).hexdigest())


def checked(ref):
    need(isinstance(ref, dict) and set(ref) == {'path', 'bytes', 'sha256'} and identity(ref['path']) == ref,
         'Bound file identity changed')
    return Path(ref['path'])


def read(path):
    p = Path(path)
    need(p.stat().st_size <= 8 * 1024 * 1024, 'JSON exceeds bounded local read')
    def pairs(rows):
        result = {}
        for key, value in rows:
            need(key not in result, 'Duplicate JSON key')
            result[key] = value
        return result
    return json.loads(p.read_bytes(), object_pairs_hook=pairs,
                      parse_constant=lambda _: (_ for _ in ()).throw(Hold('Nonfinite JSON')))


def stamp(value=None):
    x = datetime.now(timezone.utc) if value is None else datetime.fromisoformat(value.replace('Z', '+00:00'))
    need(x.utcoffset() is not None and x.utcoffset().total_seconds() == 0, 'Explicit UTC timestamp required')
    return x


def put(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()
    need(len(raw) <= 64 * 1024, 'Compact report exceeds64KiB')
    with Path(path).open('xb') as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    return identity(path)


def code_closure(repository):
    repo = Path(repository).resolve()
    tree = ast.parse((repo / 'scripts/assess_mean_weather_release.py').read_text())
    values = [ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign)
              and any(isinstance(t, ast.Name) and t.id == 'CODE_FILES' for t in n.targets)]
    need(len(values) == 1 and isinstance(values[0], tuple) and len(values[0]) == 27
         and len(set(values[0])) == 27, 'Exact current27-file closure required')
    need(all(isinstance(n, str) and not Path(n).is_absolute() and '..' not in Path(n).parts for n in values[0]),
         'Unsafe code path')
    return {name: identity(repo / name) for name in values[0]}


def make_plan(repository, output, consumer_path=DEFAULT_CONSUMER):
    repo = Path(repository).resolve()
    consumer = read(consumer_path)
    found = [x for x in consumer['inherited_conversions'] if read(checked(x['completion']))['origin'] == '2021-01-23']
    need(len(found) == 1, 'Exactly one retained Jan23 comparison required')
    prior = found[0]
    validation = read(checked(prior['validation_receipt']))
    refs = {k: prior[k] for k in ('completion', 'manifest', 'validation_receipt', 'weather_summary')}
    refs['fixed_point'] = validation['fixed_point']
    refs['producer_qualification'] = consumer['producer_qualification']
    refs['r_environment'] = consumer['r_environment']
    for ref in refs.values():
        checked(ref)
    out = Path(output)
    need(out.is_absolute() and not out.exists(), 'New absolute diagnostic output required')
    return dict(kind=KIND, schema_version=1, origin='2021-01-23', repository=str(repo), output=str(out),
                executor=identity(Path(__file__).resolve()), code=code_closure(repo), retained=refs,
                rscript=identity(Path(consumer['rscript_path']).resolve()),
                limits=dict(retained_bytes=CAP, seconds=TIMEOUT, log_bytes=LOG_CAP, workers=1, r_children=1),
                scope='Current weather reader only; held-source diagnostic; no history/products or model mapping',
                network_requests=0, model_fits_started=0, **{k: False for k in FALSE_FLAGS})


R_READBACK = r'''
args <- commandArgs(trailingOnly=TRUE)
p <- jsonlite::read_json(args[[1L]], simplifyVector=FALSE)
need <- function(ok, text) if (!isTRUE(ok)) stop(text, call.=FALSE)
id <- function(path) list(path=normalizePath(path,mustWork=TRUE),bytes=unname(file.info(path)$size),sha256=digest::digest(file=path,algo="sha256"))
valid_ref <- function(a) is.list(a) && length(a)==3L && !anyDuplicated(names(a)) && setequal(names(a),c("path","bytes","sha256")) &&
  is.character(a$path) && length(a$path)==1L && !is.na(a$path) && startsWith(a$path,"/") &&
  typeof(a$bytes) %in% c("integer","double") && length(a$bytes)==1L && is.finite(a$bytes) && a$bytes>=0 && a$bytes<2^53 && a$bytes==floor(a$bytes) &&
  is.character(a$sha256) && length(a$sha256)==1L && !is.na(a$sha256) && grepl("^[0-9a-f]{64}$",a$sha256)
same_ref <- function(a,b) valid_ref(a) && valid_ref(b) && identical(a$path,b$path) && isTRUE(a$bytes==b$bytes) && identical(a$sha256,b$sha256)
check <- function(ref) need(identical(id(ref$path)$path,ref$path) && id(ref$path)$bytes==ref$bytes && identical(id(ref$path)$sha256,ref$sha256),"Bound R input changed")
for (ref in c(p$code,p$retained,list(p$executor,p$rscript))) check(ref)
expected <- jsonlite::read_json(p$retained$r_environment$path,simplifyVector=FALSE)
actual <- list(R_version=R.version.string,packages=list(digest=as.character(utils::packageVersion("digest")),jsonlite=as.character(utils::packageVersion("jsonlite"))))
need(identical(actual$R_version,expected$R_version) && identical(actual$packages,expected$packages),"Actual R/package environment differs")
# This local bridge has no download path. Also refuse the standard R network APIs.
block <- function(...) stop("Offline weather-reader diagnostic forbids network",call.=FALSE)
for (pair in list(c("base","url"),c("base","socketConnection"),c("utils","download.file"))) {
  ns <- asNamespace(pair[[1L]]); name <- pair[[2L]]
  if (exists(name,envir=ns,inherits=FALSE)) {unlockBinding(name,ns);assign(name,block,envir=ns);lockBinding(name,ns)}
}
owner <- new.env(parent=baseenv())
sys.source(file.path(p$repository,"scripts/prepare_versioned_weather_summary.R"),envir=owner)
out <- file.path(p$output,"converted")
receipt <- owner$prepare_versioned_weather_summary(p$retained$completion$path,p$retained$manifest$path,
  p$retained$producer_qualification$path,out,p$repository)
old_receipt <- jsonlite::read_json(p$retained$validation_receipt$path,simplifyVector=FALSE)
new <- readRDS(receipt$weather_summary$path); old <- readRDS(p$retained$weather_summary$path)
need(identical(new$days,old$days),"Current and retained daily columns differ")
need(identical(new$provenance,old$provenance),"Current and retained native provenance differ")
need(identical(new,old),"Current and retained typed objects differ")
need(nrow(new$days)==28L && nrow(new$provenance$native_fields)==448L,"Readback shape changed")
need(identical(new$days$target_date,as.character(as.Date(p$origin)+1:28)),"Readback target dates differ")
need(length(unique(new$provenance$native_fields$message_sha256))==448L,"Native field identities duplicate")
fixed_new <- jsonlite::read_json(receipt$fixed_point$path,simplifyVector=FALSE)
fixed_old <- jsonlite::read_json(p$retained$fixed_point$path,simplifyVector=FALSE)
need(identical(fixed_new,fixed_old) && identical(receipt$fixed_point$sha256,p$retained$fixed_point$sha256),"Physical fixed point changed")
for (key in c("completion","manifest","producer_source","daily_means","native_provenance","catalogue"))
  need(same_ref(receipt[[key]],old_receipt[[key]]),paste("Producer ancestry changed",key))
want <- p$code[["R/calibration/shared_inputs_v2.R"]]
need(identical(receipt$validator$path,want$path) && receipt$validator$bytes==want$bytes && identical(receipt$validator$sha256,want$sha256),"Current validator was not actually used")
need(identical(receipt$status,"prepared_unqualified") && identical(receipt$source_adopted,FALSE) &&
  identical(receipt$fitting_authorized,FALSE) && identical(receipt$source_editions_qualified,FALSE) &&
  identical(receipt$historical_availability_qualified,FALSE) && receipt$network_requests==0 && receipt$model_fits_started==0 &&
  identical(receipt$history_or_response_columns_read,FALSE),"Diagnostic authority changed")
for (ref in c(p$code,p$retained,list(p$executor,p$rscript))) check(ref)
result <- list(kind="current_weather_reader_readback_v1",status="PASS",origin=p$origin,actual_r_environment=actual,
  daily_rows=28L,physical_mean_values=56L,conditional_numerical_bound_values=56L,daily_columns=17L,native_field_rows=448L,
  exact_typed_object_equal=TRUE,exact_daily_columns_equal=TRUE,exact_native_provenance_equal=TRUE,
  exact_fixed_point_equal=TRUE,producer_ancestry_equal=TRUE,current_validator=receipt$validator,
  source_adopted=FALSE,source_editions_qualified=FALSE,historical_availability_qualified=FALSE,fitting_authorized=FALSE,
  model_mapping_executed=FALSE,all_nine_model_consumers_qualified=FALSE,common_input_release_accepted=FALSE,
  network_requests=0L,model_fits_started=0L,conversion_receipt=id(file.path(out,"validation_receipt.json")))
jsonlite::write_json(result,file.path(p$output,"readback.json"),auto_unbox=TRUE,pretty=TRUE,digits=17,null="null")
'''


def terminal_pass(ref, origin, completion):
    close = read(checked(ref))
    need(close.get('kind') == 'gefs_mean_terminal_audit_completion' and close.get('status') == 'PASS'
         and close.get('numerical_terminal_accepted') is True, 'Actual passed numerical terminal completion required')
    assessment = read(checked(close['assessment']))
    need(assessment.get('status') == 'PASS' and assessment.get('numerical_terminal_accepted') is True
         and assessment.get('actual_replay', {}).get('status') == 'passed', 'Actual native replay acceptance required')
    outputs = assessment.get('compact_outputs', {})
    rows = outputs.get('prepared', [])
    selected = [row for row in rows if row.get('origin') == origin]
    need(len(selected) == 1 and selected[0].get('completion') == completion,
         'Passed terminal evidence does not include the exact retained pilot')
    # A partial-scope terminal pass is sufficient for its explicitly retained pilot.
    need(close.get('network_requests') == 0 and close.get('model_fits_started') == 0
         and close.get('source_adopted') is False and close.get('fitting_authorized') is False,
         'Terminal acceptance must not imply source adoption')
    return dict(completion=ref, assessment=close['assessment'], registered_scope_complete=close['registered_scope_complete'])


def validate_comparison(plan, value):
    need(value.get('kind') == 'current_weather_reader_readback_v1' and value.get('status') == 'PASS'
         and value.get('origin') == plan['origin'], 'Actual current-reader comparison did not pass')
    for key, number in dict(daily_rows=28, physical_mean_values=56, conditional_numerical_bound_values=56,
                            daily_columns=17, native_field_rows=448, network_requests=0, model_fits_started=0).items():
        need(type(value.get(key)) is int and value[key] == number, 'Readback count changed: ' + key)
    for key in ('exact_typed_object_equal', 'exact_daily_columns_equal', 'exact_native_provenance_equal',
                'exact_fixed_point_equal', 'producer_ancestry_equal'):
        need(value.get(key) is True, 'Readback equivalence failed: ' + key)
    for key in (*FALSE_FLAGS, 'model_mapping_executed'):
        need(value.get(key) is False, 'Readback widened authority: ' + key)
    need(value.get('current_validator') == plan['code']['R/calibration/shared_inputs_v2.R'],
         'Readback is not from the bound current validator')
    env = read(checked(plan['retained']['r_environment']))
    need(value.get('actual_r_environment') == {k: env[k] for k in ('R_version', 'packages')}, 'Actual R environment differs')
    checked(value['conversion_receipt'])
    need(value['conversion_receipt']['path'] == str(Path(plan['output']) / 'converted/validation_receipt.json'),
         'Conversion receipt must belong to the fresh diagnostic')


def run_r(plan_path, plan, check):
    log = Path(plan['output']) / 'r.stderr.log'
    env = dict(os.environ, R_ENVIRON_USER='/dev/null', R_PROFILE_USER='/dev/null')
    command = [plan['rscript']['path'], '--vanilla', '-e', R_READBACK, str(plan_path)]
    with log.open('xb') as f:
        child = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                 env=env, start_new_session=True, bufsize=0)
        started = time.monotonic()
        next_check = started
        logged = 0
        selector = selectors.DefaultSelector()
        selector.register(child.stdout, selectors.EVENT_READ)
        try:
            while selector.get_map():
                if time.monotonic() >= next_check:
                    check()
                    next_check = time.monotonic() + 5
                need(time.monotonic() - started <= TIMEOUT, 'One-shot R child exceeded180s')
                for key, _ in selector.select(.25):
                    chunk = os.read(key.fileobj.fileno(), min(1024, LOG_CAP-logged+1))
                    if not chunk:
                        selector.unregister(key.fileobj)
                        continue
                    keep = chunk[:LOG_CAP-logged]
                    f.write(keep)
                    f.flush()
                    logged += len(keep)
                    need(len(keep) == len(chunk), 'R child log exceeds4KiB; excess never retained')
            child.wait(timeout=5)
            need(child.returncode == 0, 'Actual current-reader R child failed; retain bounded evidence')
        finally:
            selector.close()
            if child.poll() is None:
                os.killpg(child.pid, signal.SIGTERM)
                try:
                    child.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    os.killpg(child.pid, signal.SIGKILL)
                    child.wait(timeout=5)
            child.stdout.close()
    need(log.stat().st_size <= LOG_CAP, 'R child log exceeds4KiB')


def execute(plan_path, authorization_path, guard, *, runner=run_r):
    plan_ref = identity(plan_path)
    plan = read(plan_path)
    auth = read(authorization_path)
    need(plan.get('kind') == KIND and plan.get('schema_version') == 1 and plan.get('origin') == '2021-01-23', 'Wrong diagnostic scope')
    need(auth.get('kind') == AUTH_KIND and auth.get('root_review_approved') is True
         and auth.get('plan') == plan_ref and auth.get('executor') == identity(Path(__file__).resolve())
         and plan.get('executor') == auth['executor'], 'Root-bound diagnostic authority required')
    need(auth.get('maximum_retained_bytes') == CAP and auth.get('maximum_r_children') == 1
         and auth.get('network_requests') == 0 and auth.get('model_fits_started') == 0,
         'Finite no-fit offline authority required')
    need(plan['limits'] == dict(retained_bytes=CAP, seconds=TIMEOUT, log_bytes=LOG_CAP, workers=1, r_children=1), 'Diagnostic limits changed')
    need(all(plan.get(k) is False for k in FALSE_FLAGS), 'Plan widened scientific authority')
    out = Path(plan['output'])
    need(out.is_absolute() and not out.exists() and out.parent.is_dir(), 'One-shot new output required')
    marker = out.parent / (out.name + '.used.json')
    need(not marker.exists(), 'Diagnostic may execute only once')
    terminal = terminal_pass(auth['terminal_completion'], plan['origin'], plan['retained']['completion'])
    def verify():
        need(stamp() < stamp(auth['expires_utc']), 'Finite diagnostic deadline reached')
        checked(plan_ref)
        checked(plan['executor'])
        checked(plan['rscript'])
        need(code_closure(plan['repository']) == plan['code'], 'Current code closure changed')
        for ref in plan['retained'].values():
            checked(ref)
    def size():
        files = sum(p.stat().st_size for p in out.rglob('*') if p.is_file()) if out.exists() else 0
        return files + (marker.stat().st_size if marker.exists() else 0)
    def check_capacity():
        used = size()
        need(used <= CAP, 'Current-reader256KiB cap reached')
        guard(incoming=CAP-used)
    def check():
        need(stamp() < stamp(auth['expires_utc']), 'Finite diagnostic deadline reached')
        check_capacity()
    verify()
    check()
    put(marker, dict(plan=plan_ref, authorization=identity(authorization_path), started_utc=stamp().isoformat(), r_children_allowed=1))
    out.mkdir()
    result = dict(kind=KIND, status='HOLD', plan=plan_ref, authorization=identity(authorization_path),
                  terminal=terminal, scope=plan['scope'], network_requests=0, model_fits_started=0,
                  model_mapping_executed=False, **{k: False for k in FALSE_FLAGS})
    try:
        verify()
        check()
        need(stamp() < stamp(auth['expires_utc']), 'Finite diagnostic deadline reached before R launch')
        runner(plan_path, plan, check)
        verify()
        comparison_ref = identity(out / 'readback.json')
        comparison = read(checked(comparison_ref))
        validate_comparison(plan, comparison)
        check()
        result.update(status='PASS_DIAGNOSTIC_ONLY', comparison=comparison_ref,
                      conversion_receipt=comparison['conversion_receipt'], actual_r_children=1)
    except (Hold, OSError, KeyError, TypeError, ValueError, subprocess.SubprocessError) as error:
        result['reason'] = dict(type=type(error).__name__, message=str(error)[:512])
    need(size() + 16384 <= CAP, 'Closure margin unavailable; retain incomplete diagnostic evidence')
    guard(incoming=16384)
    if stamp() >= stamp(auth['expires_utc']):
        result.update(status='HOLD', reason=dict(type='Hold', message='Finite diagnostic deadline reached; local closure only'))
    result['finished_utc'] = stamp().isoformat()
    receipt = put(out / 'receipt.json', result)
    check_capacity()
    return dict(status=result['status'], receipt=receipt)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan', type=Path, required=True)
    parser.add_argument('--authorization', type=Path, required=True)
    args = parser.parse_args()
    a = read(args.authorization)
    helper_path = checked(a['guard_helper'])
    spec = importlib.util.spec_from_file_location('_current_weather_root_guard', helper_path)
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    print(json.dumps(execute(args.plan, args.authorization, guard=helper.resource_guard)))


if __name__ == '__main__':
    main()
