#!/usr/bin/env python3
"""Offline Stage 1 provenance registry and a finite metadata request manifest.

No network client, numerical acquisition, adoption or model fitting is included.
An archive date screens a dated copy; it is not proof of first publication or
unchanged numerical identity. Sample qualification never completes history.
"""
import argparse
from datetime import date, datetime, time, timedelta, timezone
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import re
from urllib.parse import urljoin, urlparse

UTC = timezone.utc
CUTOFF = "2021-01-23T23:59:00Z"
UNKNOWN = "UNKNOWN"


def identity(path):
    raw = Path(path).read_bytes()
    return {"path": str(Path(path).resolve()), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def read_json(path):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("Duplicate JSON key")
            result[key] = value
        return result
    return json.loads(Path(path).read_bytes(), object_pairs_hook=pairs,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("Nonfinite JSON")))


def instant(value):
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("Cutoff must have an explicit timezone")
    return parsed.astimezone(UTC)


def date_interval(value, *, timezone_offset_minutes=None):
    """Preserve date precision and conservatively bound unspecified timezones."""
    if not isinstance(value, str):
        raise ValueError("Expected a date or timestamp string")
    date_only = bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}", value))
    parsed = (datetime.combine(date.fromisoformat(value), time()) if date_only else
              datetime.fromisoformat(value.replace("Z", "+00:00")))
    if parsed.tzinfo is not None:
        if timezone_offset_minutes is not None:
            raise ValueError("Do not override an explicit source timezone")
        lower = upper = parsed.astimezone(UTC)
        basis = "explicit_source_timezone"
    else:
        end = parsed + timedelta(days=1) - timedelta(microseconds=1) if date_only else parsed
        if timezone_offset_minutes is None:
            # Without a documented timezone, use all civil UTC offsets -12..+14.
            lower = parsed.replace(tzinfo=UTC) - timedelta(hours=14)
            upper = end.replace(tzinfo=UTC) + timedelta(hours=12)
            basis = "timezone_unspecified_bounded_by_utc_offsets_minus12_to_plus14"
        else:
            if type(timezone_offset_minutes) is not int or not -720 <= timezone_offset_minutes <= 840:
                raise ValueError("Invalid documented source UTC offset")
            zone = timezone(timedelta(minutes=timezone_offset_minutes))
            lower, upper = parsed.replace(tzinfo=zone).astimezone(UTC), end.replace(tzinfo=zone).astimezone(UTC)
            basis = "documented_source_utc_offset"
    return {"source_value": value, "precision": "date" if date_only else "timestamp",
            "lower_utc": lower.isoformat(), "upper_utc": upper.isoformat(), "timezone_basis": basis}


def classify_availability(window, cutoff_utc=CUTOFF, *, evidence_role="archive_date"):
    """Separate a retained-copy screen from proven publication availability."""
    if evidence_role not in ("archive_date", "archive_last_modified", "first_publication"):
        raise ValueError("Unknown evidence role")
    cutoff = instant(cutoff_utc)
    lower, upper = instant(window["lower_utc"]), instant(window["upper_utc"])
    if lower > upper:
        raise ValueError("Availability interval is reversed")
    copy = "PASS" if upper <= cutoff else UNKNOWN
    if evidence_role == "first_publication":
        status = "PASS" if upper <= cutoff else "FAIL" if lower > cutoff else UNKNOWN
    else:
        status = UNKNOWN
    return {"dated_copy_screen": copy, "availability": status, "evidence_role": evidence_role,
            "reason": ("An early archived copy does not prove its public release or numerical identity"
                       if copy == "PASS" and evidence_role != "first_publication" else
                       "A later archive timestamp does not rule out an earlier upstream edition"
                       if evidence_role != "first_publication" else
                       "Availability evaluated against documented first-publication bounds"),
            "cutoff_utc": cutoff.isoformat(), "interval": window}


def cfs_metadata_tasks():
    tasks = []
    for collection in ("d093000", "d094000", "d094001"):
        for suffix, role in (("", "collection_coverage_release_and_provenance"),
                             ("detailed_metadata/", "variables_grid_depth_stream_and_temporal_definitions")):
            tasks.append({"id": "cfs_"+collection+("_details" if suffix else "_collection"),
                "url": f"https://gdex.ucar.edu/datasets/{collection}/{suffix}",
                "category": "metadata", "role": role, "max_body_bytes": 524288,
                "method": "GET", "metadata_only": True, "automatic_retries": 0})
    tasks += [
        {"id": "cfs_noaa_ncei", "url": "https://www.ncei.noaa.gov/products/weather-climate-models/climate-forecast-system",
         "category": "metadata", "role": "operational_transition_and_2010_grib_conversion_notice",
         "max_body_bytes": 524288, "method": "GET", "metadata_only": True, "automatic_retries": 0},
        {"id": "cfs_noaa_cpc", "url": "https://www.cpc.ncep.noaa.gov/products/CFSv2/CFSv2_body.html",
         "category": "metadata", "role": "institutional_cfsv2_product_and_release_context",
         "max_body_bytes": 262144, "method": "GET", "metadata_only": True, "automatic_retries": 0}]
    assert len(tasks) <= 20 and sum(x["max_body_bytes"] for x in tasks) <= 5_000_000
    return tasks


class VisibleHTML(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts, self.links, self.hidden = [], [], 0
    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.hidden += 1
        if tag == "a":
            self.links += [value for key, value in attrs if key == "href" and value]
    def handle_endtag(self, tag):
        if tag in ("script", "style") and self.hidden:
            self.hidden -= 1
    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def review_cfs_metadata(captures):
    """Extract sourced statements from root-captured metadata, without fetching."""
    planned = {x["id"]: x for x in cfs_metadata_tasks()}
    rows, seen = [], set()
    patterns = {"coverage_dates": r"\b(?:1979|1993|2010|2011)\b",
                "soil_definition": r"soil|0\s*(?:-|to|–)\s*0\.1",
                "precipitation_definition": r"precipitation|prate|rainfall",
                "temporal_definition": r"instantaneous|statistic|six.hour|6.hour|hourly|averag",
                "edition_and_retention": r"GRIB|netCDF|HPSS|reprocess|replac|revision|correct",
                "2011_transition": r"(?:January|March|April).{0,30}2011|2011.{0,30}(?:January|March|April)",
                "2010_conversion_issue": r"(?:February|Feb|conversion|instantaneous).{0,90}2010|2010.{0,90}(?:conversion|instantaneous|February|Feb)"}
    for capture in captures:
        key = capture["id"]
        if key not in planned or key in seen or capture["url"] != planned[key]["url"]:
            raise ValueError("Unexpected or duplicate CFS metadata source")
        seen.add(key)
        raw = capture.get("body")
        if raw is None:
            raw = Path(capture["body_path"]).read_bytes()
        if not isinstance(raw, bytes):
            raise ValueError("Metadata body must be retained bytes")
        sha = hashlib.sha256(raw).hexdigest()
        if len(raw) > planned[key]["max_body_bytes"]:
            raise ValueError("CFS metadata response exceeded its fixed cap")
        if capture.get("sha256", sha) != sha or capture.get("bytes", len(raw)) != len(raw):
            raise ValueError("CFS retained metadata identity differs")
        row = {"id": key, "url": capture["url"], "bytes": len(raw), "sha256": sha,
               "source_role": planned[key]["role"], "numerical_edition": UNKNOWN,
               "availability": UNKNOWN, "physical_compatibility": UNKNOWN,
               "numerical_integrity": UNKNOWN, "full_history_coverage": UNKNOWN,
               "scientific_adoption": UNKNOWN, "source_recipe_adopted": False}
        rows.append(row)
        if (capture.get("status") != 200 or capture.get("truncated") is True
                or capture.get("complete") is False or len(raw) == planned[key]["max_body_bytes"]):
            row.update(metadata_review="UNRESOLVED", reason="Unsuccessful or bounded-incomplete response")
            continue
        parser = VisibleHTML()
        parser.feed(raw.decode("utf-8", errors="replace"))
        text = re.sub(r"\s+", " ", " ".join(parser.parts)).strip()
        snippets = {}
        for question, pattern in patterns.items():
            snippets[question] = [text[max(0, m.start()-100):m.end()+160]
                                  for m in list(re.finditer(pattern, text, flags=re.I))[:6]]
        links = set()
        for link in parser.links:
            url = urljoin(capture["url"], link)
            p = urlparse(url)
            if (p.scheme == "https" and p.hostname in {"gdex.ucar.edu", "www.ncei.noaa.gov", "www.cpc.ncep.noaa.gov"}
                    and re.search(r"readme|metadata|document|release|cfs|archive|update", url, re.I)):
                links.add(url)
        row.update(metadata_review="REVIEWED_STATEMENTS_ONLY", statements=snippets,
                   institutional_followup_links=sorted(links)[:20],
                   limitation="Statements do not prove any individual original edition, actual field values, or applicability of a repair")
    return {"kind": "stage1_cfs_metadata_evidence_review", "schema_version": 1,
            "planned_requests": len(planned), "captured_requests": len(seen),
            "not_captured": sorted(planned.keys()-seen), "sources": rows,
            "source_recipe_adopted": False, "model_fits_started": 0}


def _partition_time(value):
    parsed = datetime.fromisoformat(value)
    return parsed.replace(tzinfo=UTC) if parsed.tzinfo is None else parsed.astimezone(UTC)


def era5_day_evidence(records, target_day, cutoff_utc=CUTOFF):
    """Candidate date screen using file partitions; native interval proof pending."""
    start = datetime.combine(date.fromisoformat(target_day), time(), UTC)
    required = [("mtpr", start+timedelta(hours=h)) for h in (-6, 6, 18)]
    required += [(v, start+timedelta(hours=h)) for v in ("swvl1", "swvl2") for h in (6, 12, 18, 24)]
    dependencies, screens = [], []
    for variable, timestamp in required:
        matched = [r for r in records if r["variable"] == variable and
                   _partition_time(r["file_partition_start"]) <= timestamp <= _partition_time(r["file_partition_end"])]
        if len(matched) != 1:
            dependencies.append({"variable": variable, "candidate_native_time_utc": timestamp.isoformat(),
                                 "dated_copy_screen": UNKNOWN, "reason": "Missing or ambiguous partition metadata"})
            screens.append(UNKNOWN)
            continue
        source = matched[0]
        screen = classify_availability(date_interval(source["archive_date"]), cutoff_utc)
        dependencies.append({"variable": variable, "candidate_native_time_utc": timestamp.isoformat(),
            "filename": source["filename"], "source_url": source["source_url"],
            "listing_sha256": source["listing_sha256"], "archive_date_interval": screen["interval"],
            "dated_copy_screen": screen["dated_copy_screen"], "availability": UNKNOWN,
            "numerical_edition": UNKNOWN})
        screens.append(screen["dated_copy_screen"])
    return {"target_day": target_day, "dated_copy_screen": "PASS" if all(x == "PASS" for x in screens) else UNKNOWN,
            "availability": UNKNOWN, "numerical_edition": UNKNOWN, "numerical_integrity": UNKNOWN,
            "dependencies": dependencies, "eligible_numerical_comparison": False,
            "limitation": "Initialization/endpoint candidates inferred from partition metadata; native time arrays and averaging intervals require qualification"}


def derive_candidate_overlap(records, cutoff_utc=CUTOFF, *, first_day="2020-09-26", last_day="2020-10-31"):
    first, last = date.fromisoformat(first_day), date.fromisoformat(last_day)
    if first > last or (last-first).days > 366:
        raise ValueError("Expected a finite overlap review of at most 367 days")
    days = [era5_day_evidence(records, (first+timedelta(days=i)).isoformat(), cutoff_utc)
            for i in range((last-first).days+1)]
    supported = [r["target_day"] for r in days if r["dated_copy_screen"] == "PASS"]
    return {"candidate_days_supported_by_retained_date_screen": supported,
            "candidate_day_count": len(supported), "eligible_numerical_day_count": 0,
            "scope": "A bound supported by these retained copies, not a universal bound on recoverable originals",
            "days": days}


def build_registry(era_inventory_path, nldas_report_path, *, cutoff_utc=CUTOFF,
                   known_notice_path=None, cfs_responses=None):
    instant(cutoff_utc)
    era, nldas = read_json(era_inventory_path), read_json(nldas_report_path)
    if (era.get("kind") != "era5_dated_listing_inventory" or
            nldas.get("kind") != "bounded_original_nldas_archive_recovery"):
        raise ValueError("Unexpected retained evidence kind")
    for source in (era, era.get("summary", {}), nldas):
        if source.get("source_recipe_adopted", False) is not False:
            raise ValueError("Stage 1 cannot conceal source adoption")
        for key in ("model_fits_started", "hydrological_fits_started"):
            if key in source and (type(source[key]) is not int or source[key] != 0):
                raise ValueError("Stage 1 cannot conceal model fitting")
    samples = nldas["native_fora_samples_recovered"]
    noah = nldas["native_noah_samples_recovered"]
    if type(samples) is not int or type(noah) is not int or min(samples, noah) < 0:
        raise ValueError("Invalid retained original sample counts")
    unknown_gates = {k: UNKNOWN for k in ("numerical_edition", "availability", "physical_compatibility",
                     "numerical_integrity", "full_history_coverage", "scientific_adoption")}
    result = {"kind": "stage1_weather_source_evidence_registry", "schema_version": 1,
        "cutoff_utc": instant(cutoff_utc).isoformat(), "older_nldas_policy": "recovered_original_numerical_editions_only",
        "evidence": {"era_inventory": identity(era_inventory_path), "nldas_report": identity(nldas_report_path)},
        "candidates": {"NLDAS": {**unknown_gates, "qualified_fora_samples": samples,
                        "qualified_noah_samples": noah, "sample_evidence_does_not_complete_history": True},
                       "ERA5": {**unknown_gates, "metadata_month_variable_pairs": era["summary"]["expected_month_variable_pairs"],
                        "metadata_coverage_claim": era["summary"]["dated_listing_coverage_complete"],
                        "soil_depth_assumption_unadopted": "0.7 SWVL1 + 0.3 SWVL2 assumes a constant profile within layer 2"},
                       "CFSR_CFSv2": {**unknown_gates, "targeted_metadata_review_only": True,
                        "unresolved": ["individual editions and availability", "1993 per-variable coverage", "January and March/April 2011 transitions", "2010 statistical metadata conversion repair applicability"]}},
        "sample_date_screens": [era5_day_evidence(era["records"], d, cutoff_utc) for d in
                                ("1993-01-01", "2000-02-29", "2020-09-26", "2020-09-30")],
        "overlap": derive_candidate_overlap(era["records"], cutoff_utc),
        "source_recipe_adopted": False, "new_model_input_release_complete": False, "model_fits_started": 0,
        "next_owner_decision": "Approve a source-specific qualification/acquisition proposal; neither samples nor metadata adopt a production recipe"}
    if known_notice_path:
        notice = read_json(known_notice_path)
        if notice.get("kind") != "era5_known_replacement_notice_review":
            raise ValueError("Unexpected replacement-notice review")
        result["evidence"]["known_notice"] = identity(known_notice_path)
        result["known_notice"] = {k: notice[k] for k in ("specific_2021_notice_review_complete", "reviewed_grids",
                                  "selected_variable_events_within_proposed_history", "all_replacement_history_proven_complete")}
        result["known_notice"]["limitation"] = "One reviewed notice does not prove absence of all replacements or original numerical identity"
    if cfs_responses is not None:
        result["cfs_review"] = review_cfs_metadata(cfs_responses)
    return result


def render_markdown(registry):
    lines = ["# Stage 1 weather-source evidence", "", "| Candidate | Edition | Availability | Complete numerical history | Adopted |",
             "|---|---|---|---|---|"]
    for key, row in registry["candidates"].items():
        lines.append(f"| {key} | {row['numerical_edition']} | {row['availability']} | {row['full_history_coverage']} | No |")
    overlap = registry["overlap"]
    lines += ["", f"Candidate overlap supported by the retained date screen: {overlap['candidate_day_count']} days.",
              "", "This is a conditional metadata result. Eligible numerical comparisons: zero until edition, availability and extraction checks pass.",
              "", "Original NLDAS sample recovery, archive coverage, numerical integrity and owner adoption remain separate.", ""]
    return "\n".join(lines)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=("plan", "registry"), default="plan", nargs="?")
    p.add_argument("--era-inventory")
    p.add_argument("--nldas-report")
    p.add_argument("--known-notice")
    p.add_argument("--cutoff", default=CUTOFF)
    args = p.parse_args()
    if args.action == "plan":
        result = {"kind": "stage1_cfs_metadata_request_plan", "tasks": cfs_metadata_tasks(),
                  "total_response_caps": sum(x["max_body_bytes"] for x in cfs_metadata_tasks()), "network_requested": False}
    else:
        if not args.era_inventory or not args.nldas_report:
            p.error("registry requires retained ERA and NLDAS evidence")
        result = build_registry(args.era_inventory, args.nldas_report, cutoff_utc=args.cutoff, known_notice_path=args.known_notice)
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
