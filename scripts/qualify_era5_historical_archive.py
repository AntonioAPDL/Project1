#!/usr/bin/env python3
"""Inventory dated ERA5 archive listings; never adopt weather inputs or fit models.

An archive date is evidence about a listed file, not proof that its current
contents equal the edition available at that date. GRIB edition, units, valid
times, replacements and the proposed change of source remain separate checks.
"""
import argparse
import calendar
import csv
from datetime import date, datetime, timezone
import hashlib
from html.parser import HTMLParser
from http.client import HTTPException
import io
import json
from pathlib import Path
import re
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlparse
from urllib.request import Request

from capture_historical_source_metadata import open_metadata


ROOT = "https://gdex.ucar.edu/datasets/d633000/filelist/"
REPLACEMENTS = "https://gdex.ucar.edu/news/data-corruption-of-206-ncar-rda-era5-grids/"
VARIABLES = {"swvl1": ("an.sfc", "128", "039"), "swvl2": ("an.sfc", "128", "040"),
             "mtpr": ("fc.sfc.meanflux", "235", "055")}
FILTERS = {"29": "swvl", "37": "mtpr"}
CARRY_FILTER = "mtpr.ll025sc.1992121606"
GUARDS = ("source_recipe_adopted", "proposed_history_end_approved",
          "historical_edition_identity_proven", "model_fitting_authorized")
FILE_RE = re.compile(r"e5\.[A-Za-z0-9_.-]+\.nc")
STRICT_FILE_RE = re.compile(
    r"e5\.oper\.(an\.sfc|fc\.sfc\.meanflux)\.(128|235)_(039|040|055)_"
    r"(swvl1|swvl2|mtpr)\.(ll025sc)\.(\d{10})_(\d{10})\.nc")


def now():
    return datetime.now(timezone.utc).isoformat()


def digest(body):
    return {"bytes": len(body), "sha256": hashlib.sha256(body).hexdigest()}


def write_json(path, value):
    path = Path(path)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")
    temporary.replace(path)


def read_spec(path, raw=None):
    spec = json.loads(Path(path).read_bytes() if raw is None else raw)
    if type(spec.get("schema_version")) is not int or spec["schema_version"] != 1 or (
            spec.get("kind") != "era5_historical_archive_metadata_only"):
        raise ValueError("Expected ERA5 metadata-only specification version 1")
    for key, maximum in (("max_body_bytes", 4 * 1024**2),
                         ("total_body_bytes_cap", 190000000), ("timeout_seconds", 30)):
        if type(spec.get(key)) is not int or not 0 < spec[key] <= maximum:
            raise ValueError("Invalid bounded " + key)
    if type(spec.get("workers")) is not int or spec["workers"] != 1 or (
            type(spec.get("retries")) is not int or spec["retries"] != 0):
        raise ValueError("Metadata capture is serial without retries")
    if any(type(spec.get(k)) is not bool or spec[k] for k in GUARDS):
        raise ValueError("Archive inventory cannot adopt or authorize a source")
    if spec.get("precipitation_representation") != "mean_total_precipitation_rate_metadata_candidate":
        raise ValueError("Only the explicitly unqualified native precipitation-rate candidate is permitted")
    start = date.fromisoformat(spec["history_start"])
    end = date.fromisoformat(spec["proposed_history_end"])
    cutoff = datetime.fromisoformat(spec["earliest_information_cutoff_utc"])
    if start != date(1993, 1, 1) or not start <= end <= date(2020, 10, 31) or (
            cutoff != datetime(2021, 1, 23, 23, 59, tzinfo=timezone.utc)):
        raise ValueError("Historical scope differs from the bounded study candidate")
    years = spec.get("years")
    if not isinstance(years, list) or not years or any(type(y) is not int for y in years) or (
            years != sorted(set(years)) or any(y < 1993 or y > 2020 for y in years)):
        raise ValueError("Years must be a unique increasing subset of 1993 through 2020")
    return spec


def validate_url(url):
    parsed = urlparse(url)
    if (parsed.scheme != "https" or parsed.netloc != "gdex.ucar.edu" or
            parsed.fragment or parsed.params or parsed.username or parsed.password):
        raise ValueError("Only fixed public GDEX HTTPS metadata endpoints are permitted")
    if url == REPLACEMENTS:
        return "replacements", None
    if (parsed.path == "/datasets/d633000/filelist/199237/" and
            parsed.query == urlencode({"filter_wfile": CARRY_FILTER})):
        return "surface_mean_flux", 1992
    match = re.fullmatch(r"/datasets/d633000/filelist/(199[3-9]|20[01][0-9]|2020)(29|37)/", parsed.path)
    if not match:
        raise ValueError("URL is not a bounded annual ERA5 listing")
    if parsed.query not in ("", "fl=glade", urlencode({"filter_wfile": FILTERS[match[2]]})):
        raise ValueError("Only the exact parameter filter for this listing is permitted")
    return ("surface_analysis" if match[2] == "29" else "surface_mean_flux"), int(match[1])


def tasks(spec):
    return [{"name": f"era5_{year}_{group}", "url": f"{ROOT}{year}{group}/?" +
             urlencode({"filter_wfile": FILTERS[str(group)]})}
            for year in spec["years"] for group in (29, 37)] + [
                {"name": "era5_1992_37_carry_in", "url": f"{ROOT}199237/?" +
                 urlencode({"filter_wfile": CARRY_FILTER})},
                {"name": "era5_replacement_notice", "url": REPLACEMENTS}]


class Rows(HTMLParser):
    """Read native HTML table rows, including responsive detail-cell markup."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.depth = 0
        self.parts = []
        self.rows = []
        self.all_text = []

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            if not self.depth:
                self.parts = []
            self.depth += 1
        if self.depth:
            self.parts.append(" ")

    def handle_endtag(self, tag):
        if tag == "tr" and self.depth:
            self.depth -= 1
            if not self.depth:
                self.rows.append(" ".join("".join(self.parts).split()))
        elif self.depth:
            self.parts.append(" ")

    def handle_data(self, data):
        self.all_text.append(data)
        if self.depth:
            self.parts.append(data)


def parse_listing(body, source_url, spec):
    group, year = validate_url(source_url)
    if group == "replacements":
        raise ValueError("A replacement notice is not an annual listing")
    parsed = Rows()
    parsed.feed(body.decode("utf-8", errors="strict"))
    text = " ".join(" ".join(parsed.all_text).split())
    heading = ("ERA5 atmospheric surface analysis" if group == "surface_analysis"
               else "ERA5 atmospheric surface forecast (mean rates or fluxes)")
    if f"{year} {heading}" not in text or "Date Archived" not in text or (
            "ERA5-Land" in text or "ERA5t:" in text):
        raise ValueError("Expected annual ERA5 heading and archive-date column")
    records = {}
    for index, row in enumerate(parsed.rows):
        relevant = {name for name in FILE_RE.findall(row) if re.search(r"_(swvl[12]|mtpr)\.", name)}
        if not relevant:
            continue
        if len(relevant) != 1:
            raise ValueError("Ambiguous row contains multiple relevant files")
        filename = relevant.pop()
        # Current responsive pages put the date in the immediately following
        # detail row; older pages use a single row. Never search beyond that
        # adjacent detail, which could attach another file's archival date.
        if "Date Archived" not in row and index + 1 < len(parsed.rows):
            detail = parsed.rows[index + 1]
            if "Date Archived" in detail and not FILE_RE.search(detail):
                row += " " + detail
        match = STRICT_FILE_RE.fullmatch(filename)
        if not match:
            raise ValueError("Relevant file has an unexpected model, parameter, grid or time pattern")
        family, table, number, variable, grid, begin, finish = match.groups()
        if (family, table, number) != VARIABLES[variable] or (
                (group == "surface_analysis") != (variable != "mtpr")):
            raise ValueError("Parameter identity or listing family differs")
        first = datetime.strptime(begin, "%Y%m%d%H")
        last = datetime.strptime(finish, "%Y%m%d%H")
        if first.year != year or first >= last:
            raise ValueError("File time ordering or annual identity differs")
        if year == 1992 and (variable != "mtpr" or first != datetime(1992, 12, 16, 6)):
            raise ValueError("Only the specific precipitation boundary carry-in is permitted in 1992")
        dates = set(re.findall(r"\b\d{4}-\d{2}-\d{2}\b", row))
        if len(dates) != 1:
            raise ValueError("Relevant row lacks one unambiguous archive date")
        archived = date.fromisoformat(dates.pop())
        if archived < first.date():
            raise ValueError("Archive date predates the represented model period")
        expected_start_hour = 6 if variable == "mtpr" else 0
        if first.hour != expected_start_hour or first.day not in ((1, 16) if variable == "mtpr" else (1,)):
            raise ValueError("Unexpected file partition")
        if variable != "mtpr" and (last.month != first.month or last.day != calendar.monthrange(year, first.month)[1] or last.hour != 23):
            raise ValueError("Soil analysis file does not represent a full monthly hourly partition")
        if variable == "mtpr":
            expected_end = (datetime(year, first.month, 16, 6) if first.day == 1 else
                datetime(year + (first.month == 12), first.month % 12 + 1, 1, 6))
            if last != expected_end:
                raise ValueError("Precipitation file has an unexpected half-month partition")
        in_scope = spec["history_start"] <= first.date().isoformat() <= spec["proposed_history_end"]
        record = {"filename": filename, "variable": variable, "listing_family": family,
                  "grid_token": grid, "file_partition_start": first.isoformat(),
                  "file_partition_end": last.isoformat(), "month": first.strftime("%Y-%m"),
                  "archive_date": archived.isoformat(),
                  "archived_before_earliest_cutoff": archived < datetime.fromisoformat(spec["earliest_information_cutoff_utc"]).date(),
                  "overlaps_proposed_history": in_scope,
                  "boundary_carry_in": year == 1992,
                  "source_url": source_url, "listing_sha256": digest(body)["sha256"],
                  "native_units_verified": False, "grib_experiment_verified": False,
                  "precipitation_rate_interval_conversion_verified": False,
                  "model_valid_times_verified": False,
                  "original_edition_identity_proven": False,
                  "replacement_notice_overlap_reviewed": False,
                  "replacement_notice_url": REPLACEMENTS,
                  "source_recipe_adopted": False}
        # Responsive HTML may repeat the same filename in one row. Two rows
        # with different metadata for it must never silently overwrite evidence.
        if filename in records and records[filename] != record:
            raise ValueError("Conflicting duplicate file metadata")
        records[filename] = record
    if not records:
        raise ValueError("No relevant ERA5 files could be parsed")
    expected_variables = {"swvl1", "swvl2"} if group == "surface_analysis" else {"mtpr"}
    if {r["variable"] for r in records.values()} != expected_variables:
        raise ValueError("One or more required variables absent from listing")
    return sorted(records.values(), key=lambda r: r["filename"])


def summarize(records, spec):
    expected = []
    end = date.fromisoformat(spec["proposed_history_end"])
    for year in range(1993, end.year + 1):
        for month in range(1, 13):
            if date(year, month, 1) <= end:
                for variable in VARIABLES:
                    expected.append((f"{year}-{month:02}", variable))
    observed = {}
    for row in records:
        if row["overlaps_proposed_history"]:
            observed.setdefault((row["month"], row["variable"]), []).append(row)
    issues = []
    for month, variable in expected:
        rows = observed.get((month, variable), [])
        expected_count = 2 if variable == "mtpr" else 1
        if len(rows) != expected_count or not all(r["archived_before_earliest_cutoff"] for r in rows):
            issues.append({"month": month, "variable": variable, "expected_partitions": expected_count,
                           "observed_partitions": len(rows),
                           "all_observed_pre_cutoff": bool(rows) and all(r["archived_before_earliest_cutoff"] for r in rows)})
    carry = [row for row in records if row.get("boundary_carry_in")]
    carry_listed = len(carry) == 1 and carry[0]["archived_before_earliest_cutoff"]
    return {"listed_files": len(records), "expected_month_variable_pairs": len(expected),
            "unresolved_month_variable_pairs": issues,
            "boundary_carry_in_listed_before_cutoff": carry_listed,
            "boundary_daily_valid_times_verified": False,
            "dated_listing_coverage_complete": not issues and carry_listed,
            "historical_edition_identity_proven": False,
            "publication_time_reconstruction_complete": False,
            "replacement_overlap_review_complete": False,
            "physical_compatibility_qualified": False,
            "proposed_history_end_approved": False, "source_recipe_adopted": False,
            "model_fits_started": 0,
            "limitation": "Dated listing coverage is not original-edition, publication-time or scientific source qualification."}


def review_replacement_notice(body, spec):
    """Assess only the complete, specifically named April 2021 notice."""
    parsed = Rows()
    parsed.feed(body.decode("utf-8", errors="strict"))
    text = " ".join(" ".join(parsed.all_text).split())
    if "Data Corruption of 206 NCAR RDA ERA5 Grids" not in text:
        raise ValueError("Expected the specific 206-grid replacement notice")
    entries = []
    for row in parsed.rows:
        match = re.search(r"\bds633\.0\s+(\d+)\s+(\d{4})\s+(\d{2})\s+(\d{2})\s+(\d{2}:\d{2})\s+(.*)", row)
        if not match:
            continue
        index, year, month, day, hour, description = match.groups()
        when = datetime.fromisoformat(f"{year}-{month}-{day}T{hour}")
        variable = next((key for key, words in (
            ("swvl1", "volumetric soil water layer 1"),
            ("swvl2", "volumetric soil water layer 2"),
            ("mtpr", "mean total precipitation rate")) if words in description.lower()), None)
        entries.append({"notice_row": int(index), "time": when.isoformat(), "variable": variable,
                        "description": description,
                        "overlaps_proposed_history": spec["history_start"] <= when.date().isoformat() <= spec["proposed_history_end"]})
    if sorted(row["notice_row"] for row in entries) != list(range(1, 207)):
        raise ValueError("Replacement table is not the complete set of 206 indexed grids")
    selected = [row for row in entries if row["variable"] is not None]
    return {"schema_version": 1, "kind": "era5_known_replacement_notice_review", "created_utc": now(),
            "notice_url": REPLACEMENTS, "notice_identity": digest(body), "reviewed_grids": 206,
            "selected_variable_events": selected,
            "selected_variable_events_within_proposed_history": [row for row in selected if row["overlaps_proposed_history"]],
            "specific_2021_notice_review_complete": True,
            "all_replacement_history_proven_complete": False,
            "historical_edition_identity_proven": False, "source_recipe_adopted": False,
            "model_fits_started": 0,
            "limitation": "This checks one known notice; it does not establish absence of other replacements or recover original file checksums."}


def bound_capture(capture_root, spec):
    """Validate the exact frozen specification before interpreting any source."""
    root = Path(capture_root).resolve()
    receipt_raw = (root / "receipt.json").read_bytes()
    receipt = json.loads(receipt_raw)
    path = root / "specification.json"
    if path.is_symlink() or path.resolve().parent != root:
        raise ValueError("Frozen specification escaped its evidence directory")
    frozen_raw = path.read_bytes()
    if digest(frozen_raw) != receipt.get("specification"):
        raise ValueError("Frozen specification identity mismatch")
    frozen = read_spec(path, frozen_raw)
    provided = read_spec(path, json.dumps(spec).encode("utf-8"))
    if provided != frozen:
        raise ValueError("Provided specification differs from the frozen capture specification")
    return root, receipt, {"capture_receipt": digest(receipt_raw),
                           "frozen_specification": digest(frozen_raw)}


def analysis_source_snapshot():
    """Snapshot parser and imported HTTP helper before offline interpretation."""
    source = Path(__file__)
    helper = source.with_name("capture_historical_source_metadata.py")
    return {"analysis_source.py": source.read_bytes(), helper.name: helper.read_bytes()}


def write_analysis_sources(output, snapshot):
    identities = {}
    for name, raw in snapshot.items():
        (output / name).write_bytes(raw)
        identities[name] = digest(raw)
    return identities


def notice_review(capture_root, spec, output_root):
    root, receipt, provenance = bound_capture(capture_root, spec)
    snapshot = analysis_source_snapshot()
    sources = [r for r in receipt["sources"] if r.get("requested_url") == REPLACEMENTS]
    if len(sources) != 1 or sources[0].get("outcome") != "captured" or sources[0].get("status") != 200:
        raise ValueError("One complete successful replacement-notice capture is required")
    path = root / "era5_replacement_notice.response"
    if path.is_symlink() or path.resolve().parent != root:
        raise ValueError("Replacement notice escaped the evidence directory")
    body = path.read_bytes()
    if digest(body) != {k: sources[0]["identity"][k] for k in ("bytes", "sha256")}:
        raise ValueError("Replacement notice identity mismatch")
    result = review_replacement_notice(body, spec)
    output = Path(output_root)
    output.mkdir(parents=True, exist_ok=False)
    result.update(provenance, analysis_source_files=write_analysis_sources(output, snapshot))
    write_json(output / "review.json", result)
    return result


def replay(capture_root, spec, output_root):
    root, receipt, provenance = bound_capture(capture_root, spec)
    snapshot = analysis_source_snapshot()
    records, unresolved, seen = [], [], set()
    for source in receipt["sources"]:
        url = source.get("requested_url", "")
        group, year = validate_url(url)
        if url in seen:
            raise ValueError("Duplicate listing URL in capture")
        seen.add(url)
        if group == "replacements":
            continue
        if year not in spec["years"] and year != 1992:
            raise ValueError("Captured year is outside the declared specification")
        if source.get("outcome") != "captured":
            unresolved.append({"url": url, "reason": source.get("outcome", "unrecorded")})
            continue
        name = source.get("name", "")
        if not (re.fullmatch(r"era5_\d{4}_(29|37)", name) or name == "era5_1992_37_carry_in"):
            raise ValueError("Untrusted capture filename")
        path = root / (name + ".response")
        if path.is_symlink() or path.resolve().parent != root:
            raise ValueError("Capture response escaped its evidence directory")
        body = path.read_bytes()
        identity = source["identity"]
        if digest(body) != {k: identity[k] for k in ("bytes", "sha256")}:
            raise ValueError("Captured listing identity mismatch")
        try:
            records.extend(parse_listing(body, url, spec))
        except (ValueError, UnicodeError) as error:
            unresolved.append({"url": url, "reason": str(error)})
    output = Path(output_root)
    output.mkdir(parents=True, exist_ok=False)
    report = {"schema_version": 2, "kind": "era5_dated_listing_inventory", "created_utc": now(),
              **provenance, "analysis_source_files": write_analysis_sources(output, snapshot),
              "specification": spec, "records": records, "unresolved_sources": unresolved,
              "summary": summarize(records, spec)}
    write_json(output / "inventory.json", report)
    if records:
        with (output / "files.csv").open("w", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(records[0]))
            writer.writeheader()
            writer.writerows(records)
    return report


def capture(spec_path, output_root, opener=open_metadata):
    raw = Path(spec_path).read_bytes()
    spec = read_spec(spec_path, raw)
    output = Path(output_root)
    output.mkdir(parents=True, exist_ok=False)
    (output / "specification.json").write_bytes(raw)
    (output / "capture_source.py").write_bytes(Path(__file__).read_bytes())
    helper = Path(__file__).with_name("capture_historical_source_metadata.py")
    (output / helper.name).write_bytes(helper.read_bytes())
    receipt = {"schema_version": 1, "kind": "era5_archive_metadata_capture", "started_utc": now(),
               "specification": digest(raw), "sources": [], "response_bytes_read": 0,
               "body_budget_charged_bytes": 0, "total_body_bytes_cap": spec["total_body_bytes_cap"],
               "complete": False, "model_fits_started": 0,
               **{key: False for key in GUARDS}}
    write_json(output / "receipt.json", receipt)
    interrupted = False
    try:
        for task in tasks(spec):
            validate_url(task["url"])
            limit = min(spec["max_body_bytes"], spec["total_body_bytes_cap"] - receipt["body_budget_charged_bytes"])
            row = {"name": task["name"], "requested_url": task["url"], "requested_utc": now(),
                   "read_bytes": 0, "budget_charged_bytes": 0, "outcome": "not_requested"}
            receipt["sources"].append(row)
            if limit:
                row["outcome"] = "unresolved"
                try:
                    request = Request(task["url"], headers={"User-Agent": "Project1-ERA5-archive-audit/1.0",
                                      "Accept": "text/html", "Accept-Encoding": "identity"})
                    try:
                        response = opener(request, timeout=spec["timeout_seconds"])
                    except HTTPError as error:
                        response = error
                    with response:
                        row.update(status=response.status, final_url=response.url,
                            response_headers={k: response.headers.get(k) for k in
                            ("Content-Type", "Content-Length", "Last-Modified", "ETag", "Location")})
                        if "text/html" not in response.headers.get("Content-Type", "").lower():
                            raise ValueError("Expected HTML metadata, not model data")
                        parts = []
                        while row["read_bytes"] < limit:
                            try:
                                piece = response.read(min(65536, limit - row["read_bytes"]))
                            except BaseException:
                                row["budget_charged_bytes"] = limit
                                raise
                            if not piece:
                                break
                            row["read_bytes"] += len(piece)
                            row["budget_charged_bytes"] = row["read_bytes"]
                            parts.append(piece)
                        body = b"".join(parts)
                        if row["read_bytes"] >= limit:
                            raise ValueError("Response reached bounded body limit")
                        declared = response.headers.get("Content-Length")
                        if declared is not None and int(declared) != len(body):
                            raise ValueError("Incomplete declared response")
                        path = output / (task["name"] + ".response")
                        path.write_bytes(body)
                        row["identity"] = {"path": str(path.resolve()), **digest(body)}
                        if response.status == 200 and response.url == task["url"]:
                            row["outcome"] = "captured"
                        else:
                            row["reason"] = "Non-200 response or unexpected destination"
                except (OSError, HTTPException, URLError, ValueError) as error:
                    row.update(error_type=type(error).__name__, reason=str(error))
                finally:
                    receipt["response_bytes_read"] += row["read_bytes"]
                    receipt["body_budget_charged_bytes"] += row["budget_charged_bytes"]
            else:
                row["reason"] = "total_body_budget_exhausted"
            write_json(output / "receipt.json", receipt)
            print(json.dumps({k: row[k] for k in ("name", "outcome", "read_bytes")}), flush=True)
    except BaseException:
        interrupted = True
        raise
    finally:
        receipt.update(finished_utc=now(), interrupted=interrupted,
                       complete=not interrupted and len(receipt["sources"]) == len(tasks(spec)) and
                       all(r["outcome"] == "captured" for r in receipt["sources"]))
        write_json(output / "receipt.json", receipt)
    return receipt


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("plan", "capture", "replay", "review-notice"))
    parser.add_argument("--specification", required=True, type=Path)
    parser.add_argument("--output-root", type=Path)
    parser.add_argument("--capture-root", type=Path)
    args = parser.parse_args(argv)
    spec = read_spec(args.specification)
    if args.mode == "plan":
        print(json.dumps({"requests": tasks(spec), "specification": spec}, indent=2))
        return 0
    if args.output_root is None:
        parser.error("--output-root is required for capture and replay")
    if args.mode == "capture":
        if not any(part.endswith("_runtime") for part in args.output_root.resolve().parts):
            parser.error("Network evidence must use a fresh project runtime directory")
        return 0 if capture(args.specification, args.output_root)["complete"] else 2
    if args.capture_root is None:
        parser.error("--capture-root is required for replay")
    if args.mode == "review-notice":
        result = notice_review(args.capture_root, spec, args.output_root)
        print(json.dumps(result, indent=2))
        return 0
    report = replay(args.capture_root, spec, args.output_root)
    print(json.dumps(report["summary"], indent=2))
    return 0 if report["summary"]["dated_listing_coverage_complete"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
