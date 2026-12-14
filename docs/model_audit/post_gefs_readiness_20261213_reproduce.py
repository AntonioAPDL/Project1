#!/usr/bin/env python3
"""Independent, read-only replay of the post-GEFS readiness handoff.

Imports no readiness producer, acquisition adapter or model implementation.
Checks saved evidence and arithmetic; does not claim to recreate past filesystem
free space, repeat native decoding or grant collection/fitting permission.
"""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import resource
import stat
import sys
import xml.etree.ElementTree as ET

MIB=1024**2
GIB=1024**3
resource.setrlimit(resource.RLIMIT_AS,(512*MIB,)*2)
resource.setrlimit(resource.RLIMIT_CPU,(60,90))
resource.setrlimit(resource.RLIMIT_NOFILE,(128,)*2)
sys.dont_write_bytecode=True
def guard(event,args):
    if event.startswith(("socket.","subprocess.","os.system","os.exec","os.posix_spawn")):
        raise RuntimeError("READBACK_OFFLINE_ONLY")
    if event=="open":
        if isinstance(args[0],(str,bytes)) and ".netrc" in os.fsdecode(args[0]):
            raise RuntimeError("READBACK_NO_PRIVATE_INPUT")
        if isinstance(args[1],str) and any(c in args[1] for c in "wax+"):
            raise RuntimeError("READBACK_READ_ONLY")
        if isinstance(args[2],int) and args[2]&(os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND):
            raise RuntimeError("READBACK_READ_ONLY")
sys.addaudithook(guard)
READ=0
REFS={}
def raw(path,ref=None):
    global READ
    p=Path(path);s=p.lstat()
    assert p.is_absolute() and p.resolve()==p and stat.S_ISREG(s.st_mode) and s.st_nlink==1
    assert s.st_size<=16*MIB and READ+s.st_size<=96*MIB
    b=p.read_bytes();z=p.stat();READ+=len(b)
    stamp=lambda x:(x.st_dev,x.st_ino,x.st_size,x.st_mtime_ns,x.st_ctime_ns)
    assert stamp(s)==stamp(z) and len(b)==s.st_size
    r=dict(path=str(p),bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
    assert ref is None or ref==r
    assert str(p) not in REFS or REFS[str(p)]==r
    REFS[str(p)]=r
    return b,r
def doc(path,ref=None):
    b,r=raw(path,ref)
    def pairs(xs):
        out={}
        for k,v in xs:
            assert k not in out;out[k]=v
        return out
    return json.loads(b,object_pairs_hook=pairs,
        parse_constant=lambda x:(_ for _ in ()).throw(ValueError("Nonfinite JSON"))),r
def checked(ref):return doc(ref["path"],ref)[0]

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument("--publication",type=Path,required=True)
parser.add_argument("--consumer",type=Path,required=True)
parser.add_argument("--tests",type=Path,required=True)
args=parser.parse_args()
receipt,receipt_ref=doc(args.publication)
assert receipt["kind"]=="post_gefs_readiness_publication_v1"
for r in receipt["producer_sources"]:raw(r["path"],r)
request=checked(receipt["request"])
inputs={k:checked(r) for k,r in receipt["inputs"].items() if k!="protocol"}
raw(receipt["inputs"]["protocol"]["path"],receipt["inputs"]["protocol"])
assert request["inputs"]==receipt["inputs"]
outputs={k:checked(r) for k,r in receipt["outputs"].items()}
assert set(outputs)=={"source_evidence_view.r03.json","readiness.r01.json","protocol_review.r01.json"}
view=outputs["source_evidence_view.r03.json"]
ready=outputs["readiness.r01.json"]
protocol=outputs["protocol_review.r01.json"]
old=inputs["source_view"];cat=inputs["catalog"];integration=inputs["integration"]
assert view["kind"]==old["kind"]=="scoped_source_evidence_view_v1"
assert view["origin_roles"]==old["origin_roles"] and view["recipes"]==old["recipes"]
assert Counter(view["origin_roles"].values())==Counter(calibration=21,separation=3,assessment=23,illustration=4)
assert set(view["profiles"])==set(old["profiles"]) and len(view["profiles"])==15
for key in ("source_origin_rows","hydrological_criterion_instances","shared_closing_groups","origin_count"):
    assert view[key]==old[key]
assert view["supersedes"]==receipt["inputs"]["source_view"]
gefs={"gefs_recent_ppt","gefs_recent_soil","gefs_future_ppt","gefs_future_soil"}
for name,p in view["profiles"].items():
    if name not in gefs:
        assert p==old["profiles"][name];continue
    assert p["attribution_status"]==old["profiles"][name]["attribution_status"]
    assert p["numerical_edition_status"]==old["profiles"][name]["numerical_edition_status"]
    assert p["publication_status"]==old["profiles"][name]["publication_status"]
    assert p["complete_consumed_support"] is False and p["accepted_for_model_inputs"] is False
    assert p["accepted_source_decisions"]==[]
    assert p["evidence"]==old["profiles"][name]["evidence"]+[
        receipt["inputs"]["native_completion"],receipt["inputs"]["integration"]]
    scope=p["completed_numerical_scope"]
    assert scope["shared_catalog"]==integration["catalog"]==receipt["inputs"]["catalog"]
    assert scope["full_required_numerical_scope_prepared"] is True
    assert scope["source_adoption_or_membership_inferred"] is False
    assert scope["origin_count"]==len(cat["origins"])==51
    assert scope["unique_native_fields"]==cat["unique_native_fields"]==35184
    assert scope["unique_shared_records"]==cat["unique_daily_records"]==2199
    if "recent" in name:
        assert scope["daily_history_dates"]==cat["history_dates"]==821
        assert p["scope"]["complete_daily_targets_prepared"] is True
    else:
        assert scope["forecast_cases"]==cat["forecast_origin_target_pairs"]==1428
assert integration["status"]=="PASS_PREPARATION_QUALIFICATION"
assert inputs["native_completion"]["status"]=="PASS_INDEPENDENT_FINAL_NATIVE_UNION"

p=inputs["preparation"];n=p["nldas"];g=p["gauge"]
assert len(n["residual_month_indices"])==331 and n["request_count"]==993 and n["science_requests"]==662
assert len(g["requests"])==g["request_count"]==335
assert ready["remaining_requests"]==dict(nldas=993,gauge=335,total=1328)
assert ready["candidate_batches"]==dict(nldas=166,gauge=168,total=334)
budget=ready["storage_envelope"]
expected={
    "gauge_native_gzip":sum(x["max_body_bytes"]+65536 for x in g["requests"]),
    "nldas_science_native_gzip":662*(65536+4096),
    "safe_headers":n["fresh_reservation_caps"]["header_bytes"]+g["prospective_no_retry_header_ceiling"],
    "nldas_intent_and_journal":993*8192,"gauge_ledgers":335*65536,
    "nldas_month_manifests":331*65536,"per_batch_closeout":334*65536,
    "derived_shared_tables":32*MIB,"control_and_scientific_metadata":32*MIB,
    "block_and_small_file_allowance":128*MIB}
assert budget["components"]==expected
assert budget["calculated_retention_upper_bytes"]==sum(expected.values())<=budget["retained_envelope_bytes"]==2*GIB
cap=ready["capacity"]
assert cap["data_payload_growth_proposed_bytes"]==0 and cap["physical_storage_reserved"] is False
assert 0<=cap["existing_control_allocated_bytes"]<=32*MIB
assert 0<=cap["existing_worktree_allocated_bytes"]<=128*MIB
remaining=2*GIB-cap["existing_control_allocated_bytes"]+320*MIB+128*MIB-cap["existing_worktree_allocated_bytes"]
assert cap["future_obligation_bytes"]==remaining
floor=70*GIB if cap["shared_home_data_device"] else 30*GIB
assert cap["target_floor_bytes"]==floor and cap["required_free_bytes"]==floor+remaining
assert cap["observed_headroom_bytes"]==cap["observed_free_bytes"]-cap["required_free_bytes"]
assert (cap["status"]=="CAPACITY_FITS_AT_OBSERVATION")==(cap["observed_headroom_bytes"]>=0)
deps=ready["dependencies"]
assert deps["nldas_collection"]["required_profiles"]==["nldas_fora_rainf_prefix","nldas_noah_soil0_10_prefix"]
assert deps["nldas_collection"]["complete_consumed_support_not_required_to_start_collection"] is True
assert deps["gauge_collection"]["required_profiles"]==["gauge_utc_history"]
assert len(deps["complete_bundle"]["required_profiles"])==11
assert deps["complete_bundle"]["accepted_origins"]==0
assert protocol["counts"]==dict(calibration=21,separation=3,assessment=23,illustration=4)
assert protocol["settings_selected"] is False and protocol["assessment_scores_read"] is False
assert protocol["adjacent_target_overlap_days"]==13
for d in (receipt,ready,protocol):
    assert d["source_adopted"] is False and d["fitting_authorized"] is False
    assert d["scientific_data_requests"]==d["model_fits_started"]==0
    assert d["live_contract_created"] is False
consumer,consumer_ref=doc(args.consumer)
assert consumer["kind"]=="qualified_origin_input_fixture_execution_v2" and consumer["status"]=="PASS"
assert consumer["actual_source_view"]==receipt["outputs"]["source_evidence_view.r03.json"]
assert len(consumer["mappings"]["rows"])==9
assert all(x["status"]=="PASS_INPUT_MAPPING_V2" for x in consumer["mappings"]["rows"])
assert len(consumer["real_origin_canaries"])==51
assert {x["origin"] for x in consumer["real_origin_canaries"]}==set(view["origin_roles"])
assert all(x["status"]=="HOLD_SOURCE_QUALIFICATION" and x["physical_assets_read"]==0
    and x["native_selector_metadata_read"] is False for x in consumer["real_origin_canaries"])
assert consumer["real_origins_accepted"]==consumer["model_fits_started"]==consumer["network_requests"]==0
for r in consumer["source_identities"]:raw(r["path"],r)
test_raw,test_ref=raw(args.tests)
suite=ET.fromstring(test_raw)
cases=list(suite.iter("testcase"))
assert len(cases)>=32 and not list(suite.iter("failure")) and not list(suite.iter("error"))
print(json.dumps(dict(kind="post_gefs_readiness_independent_readback_v1",
    status="PASS_PREPARATION_READBACK_SCIENTIFIC_SOURCE_EVIDENCE_HELD",
    publication=receipt_ref,consumer=consumer_ref,tests=test_ref,passed_tests=len(cases),
    fixture_input_mappings=9,source_hold_canaries=51,source_adopted=False,
    model_fits_started=0,scientific_data_requests=0,fitting_authorized=False,
    distinct_bound_files_checked=len(REFS),bytes_read=READ,
    calculated_retention_upper_bytes=budget["calculated_retention_upper_bytes"],
    proposed_retained_envelope_bytes=2*GIB,capacity_at_observation=cap["status"],
    live_admission_created=False,remaining_requests=1328,
    original_native_decoding_repeated=False),sort_keys=True))
