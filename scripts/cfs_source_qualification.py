#!/usr/bin/env python3
"""Offline CFS source discovery and historical-evidence qualification.

This module never opens a network connection. Discovery emits candidates for
registration; it does not fetch them or adopt a source. Current catalogue
contents and numerical extraction cannot establish historical editions alone.
"""
from datetime import datetime, timezone
import argparse
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import re
from urllib.parse import parse_qs, urljoin, urlparse
import xml.etree.ElementTree as ET

UNKNOWN = "UNKNOWN"
CUTOFF = "2021-01-23T23:59:00Z"
COLLECTIONS = ("d093000", "d093001", "d094000", "d094001")
NCEI_ROOTS = {
    "early": "https://www.ncei.noaa.gov/thredds/catalog/model-cfs_reanl_ts/catalog.html",
    "modern": "https://www.ncei.noaa.gov/thredds/catalog/model-cfs_v2_anl_ts/catalog.html",
}


def initial_metadata_manifest():
    """The two already advertised NCEI catalogues, with no assumed children."""
    return {"kind": "cfs_native_initial_metadata", "schema_version": 1,
            "source_recipe_adopted": False, "model_fits_started": 0,
            "tasks": [{"id": "cfs_ncei_"+family+"_catalogue", "url": url,
                       "method": "GET", "category": "metadata",
                       "role": "advertised_"+family+"_source_access_and_editions",
                       "family": family, "depth": 0,
                       "max_body_bytes": 1_048_576, "expected_status": 200,
                       "metadata_only": True, "automatic_retries": 0}
                      for family, url in NCEI_ROOTS.items()]}


def identity(path):
    raw = Path(path).read_bytes()
    return {"path": str(Path(path).resolve()), "bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest()}


def _read_json(path):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("Duplicate JSON evidence key")
            result[key] = value
        return result
    def nonfinite(_):
        raise ValueError("Nonfinite JSON evidence")
    return json.loads(Path(path).read_bytes(), object_pairs_hook=pairs,
                      parse_constant=nonfinite)


class SourceHTML(HTMLParser):
    """Retain advertised links, their labels and visible text; ignore scripts."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links, self.parts, self._anchor, self._hidden = [], [], None, 0

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag in ("script", "style"):
            self._hidden += 1
        if tag == "a" and attrs.get("href"):
            self._anchor = {"href": attrs["href"], "label_parts": []}
        # Only a literal advertised target, never evaluate JavaScript/templates.
        action = attrs.get("onclick", "")+" "+attrs.get("onload", "")
        patterns = (
            r"(?:get_ajax_with_history|get_ds_content)\(\s*['\"](/datasets/d\d{6}/[^'\"]*)['\"]",
            r"getAjaxContent\(\s*['\"]GET['\"]\s*,\s*null\s*,\s*['\"](/datasets/d\d{6}/[^'\"]*)['\"]",
            r"popModalWindowWithGetUrl\(\s*\d+\s*,\s*\d+\s*,\s*['\"](/cgi-bin/transform\?[^'\"]*)['\"]",
        )
        for pattern in patterns:
            for match in re.finditer(pattern, action):
                self.links.append({"href": match[1], "label": "Literal advertised metadata/access action"})

    def handle_endtag(self, tag):
        if tag in ("script", "style") and self._hidden:
            self._hidden -= 1
        if tag == "a" and self._anchor is not None:
            anchor, self._anchor = self._anchor, None
            self.links.append({"href": anchor["href"],
                               "label": " ".join(anchor["label_parts"]).strip()})

    def handle_data(self, data):
        if not self._hidden:
            self.parts.append(data)
            if self._anchor is not None:
                self._anchor["label_parts"].append(data)


def _safe_url(base, href):
    """Resolve an advertised URL without guessing filenames or representations."""
    url = urljoin(base, href)
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        return None
    if parsed.username is not None or parsed.password is not None:
        return None
    return url


def _body(capture, maximum=1_048_576):
    if capture.get("status") != 200 or capture.get("complete") is not True or capture.get("truncated"):
        return None
    raw = capture.get("body")
    if raw is None:
        raw = Path(capture["body_path"]).read_bytes()
    if not isinstance(raw, bytes) or len(raw) > maximum:
        raise ValueError("Metadata body has invalid type or exceeds its registered cap")
    if (capture.get("bytes") != len(raw)
            or capture.get("sha256") != hashlib.sha256(raw).hexdigest()):
        raise ValueError("Retained metadata identity differs")
    return raw


def _local(tag):
    return tag.rsplit("}", 1)[-1]


def _direct(node, name):
    return [child for child in node if _local(child.tag) == name]


def _link_kind(url, label=""):
    path = urlparse(url).path.lower()
    if path.endswith((".idx", ".inv", ".index")):
        return "advertised_message_index"
    if re.search(r"/dodsC/|/ncss/|/wcs/", path, re.I):
        return "advertised_subset_service"
    if re.search(r"/thredds/(?:cdmremote|cdmrfeature)/", path):
        return "advertised_transformed_service"
    if re.search(r"/thredds/(?:wms|iso|uddc|notebook)/", path):
        return "advertised_metadata_or_visualization_service"
    if path.endswith((".grb", ".grib", ".grb2", ".grib2", ".nc", ".tar", ".tgz")):
        return "advertised_native_parent"
    if "catalog" in path or "dataset=" in urlparse(url).query:
        return "catalogue"
    if re.search(r"/datasets/d\d{6}/(?:dataaccess|filelist)(?:/|$)", path):
        return "catalogue"
    if (path == "/cgi-bin/transform" or
            re.search(r"release|revision|readme|provenance|metadata|notice|documentation", path+" "+label, re.I)):
        return "edition_or_metadata"
    return "other_advertised_link"


def _parse_thredds(raw, url):
    """Resolve service URLs only from actual THREDDS service/access declarations."""
    if b"<!DOCTYPE" in raw.upper() or b"<!ENTITY" in raw.upper():
        raise ValueError("DTD/entity declarations are not accepted")
    tree = ET.fromstring(raw)
    nodes = list(tree.iter())
    if len(nodes) > 30_000 or _local(tree.tag) != "catalog":
        raise ValueError("Not a bounded THREDDS catalogue")
    links, services, datasets, by_name = [], [], [], {}

    def service(node, inherited_base=""):
        name, kind = node.get("name"), node.get("serviceType", "")
        base = node.get("base", "")
        if name:
            if name in by_name:
                raise ValueError("Ambiguous duplicate THREDDS service name")
            resolved = _safe_url(inherited_base or url, base) if base else inherited_base or None
            row = {"name": name, "type": kind, "base": base,
                   "resolved_base": resolved, "children": []}
            by_name[name] = row
            services.append(row)
            for child in _direct(node, "service"):
                child_name = service(child, resolved)
                if child_name:
                    row["children"].append(child_name)
        return name

    for node in _direct(tree, "service"):
        service(node)
    for node in nodes:
        if _local(node.tag) == "catalogRef":
            href = node.get("{http://www.w3.org/1999/xlink}href") or node.get("href")
            resolved = _safe_url(url, href) if href else None
            if resolved:
                links.append({"url": resolved,
                              "label": node.get("{http://www.w3.org/1999/xlink}title", node.get("name", "")),
                              "advertised_by": url, "kind": "catalogue"})
        if _local(node.tag) == "documentation":
            href = node.get("{http://www.w3.org/1999/xlink}href") or node.get("href")
            resolved = _safe_url(url, href) if href else None
            if resolved:
                links.append({"url": resolved, "label": node.get("type", "documentation"),
                              "advertised_by": url, "kind": "edition_or_metadata"})

    def leaf_services(name):
        if name not in by_name:
            return []
        row = by_name[name]
        if row["children"]:
            return [leaf for child in row["children"] for leaf in leaf_services(child)]
        return [row]

    def visit(node, inherited_name=None, inherited_fields=None):
        fields = dict(inherited_fields or {})
        service_name = node.get("serviceName", inherited_name)
        for entry in _direct(node, "serviceName"):
            service_name = (entry.text or "").strip() or service_name
        metadata_nodes = [node] + _direct(node, "metadata")
        inherited_next = dict(inherited_fields or {})
        inherited_service = service_name
        for meta in metadata_nodes:
            for entry in _direct(meta, "serviceName"):
                service_name = (entry.text or "").strip() or service_name
                if meta.get("inherited") == "true":
                    inherited_service = service_name
            for key in ("dataFormat", "dataType", "featureType"):
                values = _direct(meta, key)
                if values:
                    fields[key] = (values[-1].text or "").strip()
                    if meta.get("inherited") == "true":
                        inherited_next[key] = fields[key]
        row = {"name": node.get("name", ""), "id": node.get("ID"),
               "url_path": node.get("urlPath"), "service_name": service_name,
               "metadata": fields, "variables": [], "time_coverage": [],
               "dates": [], "access": [], "source_url": url,
               "numerical_edition": UNKNOWN, "availability": UNKNOWN}
        for meta in metadata_nodes:
            for item in _direct(meta, "date"):
                row["dates"].append({"type": item.get("type", "unspecified"),
                                     "value": (item.text or "").strip(),
                                     "role": "catalogue_date_not_proven_publication"})
            for item in _direct(meta, "timeCoverage"):
                row["time_coverage"].append({_local(x.tag): (x.text or "").strip() for x in item})
            for group in _direct(meta, "variables"):
                for item in _direct(group, "variable"):
                    row["variables"].append({"name": item.get("name"),
                                             "description": (item.text or "").strip(),
                                             "units": item.get("units"),
                                             "vocabulary_name": item.get("vocabulary_name")})
        accesses = [(item.get("serviceName", service_name), item.get("urlPath"))
                    for item in _direct(node, "access")]
        if node.get("urlPath"):
            accesses.append((service_name, node.get("urlPath")))
        for named, path in accesses:
            for candidate in leaf_services(named):
                base = candidate["resolved_base"]
                resolved = _safe_url(base.rstrip("/")+"/", path.lstrip("/")) if base and path else None
                if resolved:
                    kind = ("advertised_subset_service" if candidate["type"].lower() in
                            ("opendap", "dods", "netcdfsubset", "ncss", "wcs") else
                            "advertised_native_parent" if candidate["type"].lower() == "httpserver" else
                            "other_advertised_service")
                    access = {"url": resolved, "service_name": candidate["name"],
                              "service_type": candidate["type"], "kind": kind,
                              "advertised_by": url,
                              "construction": "Declared THREDDS service base plus dataset urlPath"}
                    if access not in row["access"]:
                        row["access"].append(access)
        datasets.append(row)
        for child in _direct(node, "dataset"):
            visit(child, inherited_service, inherited_next)

    for node in _direct(tree, "dataset"):
        visit(node)
    return links, services, datasets


def parse_catalog_capture(capture):
    """Parse one retained HTTP response, leaving source gates unresolved."""
    url = capture["url"]
    if _safe_url(url, url) is None:
        raise ValueError("Invalid source URL")
    maximum = capture.get("task", {}).get("max_body_bytes", 1_048_576)
    if type(maximum) is not int or not 0 < maximum <= 10_000_000:
        raise ValueError("Invalid registered metadata cap")
    raw = _body(capture, maximum)
    result = {"source_url": url, "metadata_status": UNKNOWN,
              "links": [], "services": [], "datasets": [], "text": "",
              "numerical_edition": UNKNOWN, "availability": UNKNOWN,
              "native_integrity": UNKNOWN, "complete_history": UNKNOWN,
              "source_recipe_adopted": False, "model_fits_started": 0}
    if raw is None:
        result["reason"] = "Unsuccessful or incomplete access; historical coverage is unresolved"
        return result
    result["source_identity"] = {"sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)}
    stripped = raw.lstrip()
    if b"<!ENTITY" in raw.upper():
        raise ValueError("Entity declarations are not accepted")
    if stripped.startswith(b"<?xml") or re.match(rb"<(?:\w+:)?catalog(?:\s|>)", stripped):
        try:
            links, services, datasets = _parse_thredds(raw, url)
        except ET.ParseError as exc:
            raise ValueError("Malformed catalogue XML") from exc
        result.update(links=links, services=services, datasets=datasets,
                      metadata_status="PARSED_STATEMENTS_ONLY", representation="THREDDS_XML")
        return result
    parser = SourceHTML()
    parser.feed(raw.decode("utf-8", errors="replace"))
    result["text"] = re.sub(r"\s+", " ", " ".join(parser.parts)).strip()
    for link in parser.links:
        resolved = _safe_url(url, link["href"])
        if resolved:
            result["links"].append({"url": resolved, "label": link["label"],
                                    "advertised_by": url,
                                    "kind": _link_kind(resolved, link["label"])})
    result["metadata_status"] = "PARSED_STATEMENTS_ONLY"
    result["representation"] = "HTML"
    # These describe the advertised parent, not independently checked bytes or
    # a qualified numerical field. Service pages often retain a .grb2 suffix
    # even for transformed representations, so do not infer from that suffix.
    name = re.search(r"Dataset:\s*(.*?)\s+Catalog:", result["text"])
    size = re.search(r"\bdataSize\s*:?\s*(\d+)\b", result["text"])
    data_format = re.search(r"\bdataFormat\s*:?\s*(\S+)", result["text"])
    parent_id = re.search(r"\bid\s+(files/\S+)", result["text"])
    if name and size and data_format:
        result["advertised_parent_metadata"] = {
            "name": name[1], "declared_size_bytes": int(size[1]),
            "declared_data_format": data_format[1],
            "declared_id": parent_id[1] if parent_id else None,
            "native_object_identity_verified": False,
            "numerical_edition": UNKNOWN, "availability": UNKNOWN}
    return result


def _metadata_in_family(url, family):
    """Known archive families only; externally advertised links remain unapproved."""
    if family not in ("early", "modern"):
        raise ValueError("Unknown CFS stream family")
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.username or parsed.password:
        return False
    if parsed.hostname == "www.ncei.noaa.gov":
        prefix = ("model-cfs_reanl_" if family == "early" else "model-cfs_v2_anl_")
        return (parsed.path.startswith("/thredds/catalog/"+prefix)
                or parsed.path.startswith("/oa/prod-cfs-"+("reanalysis/" if family == "early" else "operational-analysis/")))
    collections = ("d093000", "d093001") if family == "early" else ("d094000", "d094001")
    if parsed.hostname == "tds.gdex.ucar.edu":
        # Discovery only. The central transport still requires the registered
        # recovery/cooldown and exact request authority for this service.
        return any(parsed.path.startswith("/thredds/catalog/files/"+c+"/") for c in collections)
    if parsed.hostname == "gdex.ucar.edu":
        if any(parsed.path.startswith("/datasets/"+c+"/") for c in collections):
            return True
        if parsed.path == "/cgi-bin/transform":
            query = parse_qs(parsed.query)
            return (len(query.get("dsnum", [])) == 1 and query["dsnum"][0] in collections
                    and query.get("view") in (["prodcov"], ["parameters"], ["levels"]))
    return False


def propose_descendants(parsed, *, family, depth, scheduled=(), max_descendants=10,
                        max_depth=3, max_requests=40, selected_urls=None):
    """Propose finite linked metadata; native/index/service links are never fetched.

    The caller still registers the returned exact manifest. Limits are fail
    closed: no silently truncated candidate list or reset through a new label.
    """
    if type(depth) is not int or not 0 <= depth <= max_depth:
        raise ValueError("Invalid catalogue depth")
    if not _metadata_in_family(parsed["source_url"], family):
        raise ValueError("Parent does not belong to the registered stream family")
    if len(scheduled) > max_requests:
        raise ValueError("Prior request scope already exceeds its ceiling")
    if depth == max_depth or parsed["metadata_status"] != "PARSED_STATEMENTS_ONLY":
        return {"tasks": [], "not_requested": [], "reason": "Depth limit or unresolved parent"}
    selection = None if selected_urls is None else set(selected_urls)
    if selection is not None and (len(selection) != len(selected_urls) or
                                 not selection <= {row["url"] for row in parsed["links"]}):
        raise ValueError("Selection must contain unique actually advertised URLs")
    prior_urls = {task["url"] for task in scheduled}
    family_count = sum(task.get("family") == family and task.get("depth", 0) > 0 for task in scheduled)
    tasks, rejected, seen = [], [], set()
    for link in parsed["links"]:
        url = link["url"]
        if url in seen or url in prior_urls:
            continue
        seen.add(url)
        if selection is not None and url not in selection:
            continue
        if (link["kind"] not in ("catalogue", "edition_or_metadata")
                or not _metadata_in_family(url, family)):
            rejected.append(link)
            continue
        task = {"id": "cfs_linked_"+hashlib.sha256(url.encode()).hexdigest()[:16],
                "url": url, "method": "GET", "category": "metadata",
                "role": "linked_catalogue_or_edition_metadata", "family": family,
                "depth": depth+1, "max_body_bytes": 1_048_576,
                "metadata_only": True, "automatic_retries": 0,
                "parent_url": parsed["source_url"],
                "parent_sha256": parsed["source_identity"]["sha256"]}
        tasks.append(task)
    if family_count+len(tasks) > max_descendants or len(scheduled)+len(tasks) > max_requests:
        raise ValueError("Linked candidates exceed finite scope; register a smaller question-specific selection")
    return {"tasks": tasks, "not_requested": rejected,
            "reason": "Proposed metadata only; registration and execution remain separate"}


def named_ncar_routes():
    """Already named alternatives, not a claim that these routes work."""
    return [{"collection": c, "family": "early" if c.startswith("d093") else "modern",
             "url": "https://gdex.ucar.edu/datasets/"+c+"/",
             "access_qualified": False}
            for c in ("d093001", "d094001", "d093000", "d094000")]


def load_retained_evidence(execution_json):
    """Bind prior capture identities to the published Stage 1 execution record."""
    execution = _read_json(execution_json)
    if execution.get("kind") != "stage1_weather_source_qualification_execution":
        raise ValueError("Unexpected prior execution record")
    indexed = {}
    for expected in execution["evidence"]:
        actual = identity(expected["path"])
        if any(actual[key] != expected[key] for key in ("bytes", "sha256")):
            raise ValueError("Prior execution evidence identity differs")
        indexed[Path(expected["path"]).name] = expected["path"]
    required = ("institutional_metadata_receipt.json", "cfs_fragment_review.json")
    if any(name not in indexed for name in required):
        raise ValueError("Published receipt or final fragment review is absent")
    receipt = _read_json(indexed[required[0]])
    review = _read_json(indexed[required[1]])
    if review.get("schema") != "stage1_offline_cfs_linked_fragments_review_v1":
        raise ValueError("Unexpected final CFS table review")
    sources = [row for row in receipt["records"] if row["id"].startswith("cfs_")]
    sources += review["sources"]
    if len(sources) != 17 or len({row["url"] for row in sources}) != 17:
        raise ValueError("Expected the 17 distinct retained CFS metadata bodies")
    for row in sources:
        if _body(row, max(1_048_576, row["bytes"])) is None:
            raise ValueError("A prior CFS source body is incomplete")
    return {"kind": "bound_prior_cfs_sources", "execution_identity": identity(execution_json),
            "sources": sources, "final_table_review": review,
            "gates": {"numerical_edition": UNKNOWN, "availability": UNKNOWN,
                      "native_integrity": UNKNOWN, "complete_history": UNKNOWN},
            "source_recipe_adopted": False}


def ncar_fallback_manifest(retained):
    """Plan only missing named pages and literal data-access actions from captures."""
    if retained.get("kind") != "bound_prior_cfs_sources":
        raise ValueError("Prior CFS identities must be bound first")
    pages = {row["url"]: row for row in retained["sources"]}
    tasks, reuse = [], []
    for route in named_ncar_routes():
        url, collection, family = route["url"], route["collection"], route["family"]
        row = pages.get(url)
        if row is None:
            tasks.append({"id": "cfs_"+collection+"_collection", "url": url,
                          "category": "metadata", "method": "GET", "family": family,
                          "depth": 0, "max_body_bytes": 1_048_576,
                          "role": "named_selected_hourly_collection", "metadata_only": True,
                          "automatic_retries": 0})
            continue
        parsed = parse_catalog_capture(row)
        reuse.append({"url": url, "sha256": parsed["source_identity"]["sha256"]})
        expected = url+"dataaccess/"
        matches = [link for link in parsed["links"] if link["url"] == expected]
        if not matches:
            continue
        tasks.append({"id": "cfs_"+collection+"_dataaccess", "url": expected,
                      "category": "metadata", "method": "GET", "family": family,
                      "depth": 1, "max_body_bytes": 1_048_576,
                      "role": "literal_captured_data_access_action", "metadata_only": True,
                      "automatic_retries": 0, "parent_url": url,
                      "parent_sha256": parsed["source_identity"]["sha256"]})
    return {"kind": "cfs_named_ncar_fallback", "reused": reuse, "tasks": tasks,
            "source_recipe_adopted": False, "model_fits_started": 0,
            "reason": "Execute only after registered NCEI routes are unresolved; no numerical requests"}


def _instant(value):
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("Evidence bounds and cutoffs require explicit UTC offsets")
    return parsed.astimezone(timezone.utc)


def assess_historical_evidence(record, cutoff=CUTOFF):
    """Evaluate explicitly reviewed facts; never infer editions from catalogue text.

    ``record`` is a reviewer evidence row, not an automatic catalogue inference.
    All affirmative findings require source bindings plus explicit applicability.
    """
    limit = _instant(cutoff)
    evidence = record.get("reviewed_evidence", [])
    usable = []
    for row in evidence:
        sha, url = row.get("source_sha256", ""), row.get("source_url", "")
        if not re.fullmatch(r"[0-9a-f]{64}", sha) or _safe_url(url, url) is None:
            raise ValueError("Reviewed facts need source URL and SHA-256 bindings")
        if row.get("reviewed") is True and row.get("applies_to_parent_or_cohort") is True:
            usable.append(row)
    kinds = {row.get("fact") for row in usable}
    edition = UNKNOWN
    if "known_later_reprocessed_edition" in kinds:
        edition = "FAIL"
    elif (record.get("parent_identified") is True and
          ("identified_original_or_eligible_corrected_edition" in kinds or
           {"eligible_parent_edition", "faithful_transformation_verified"} <= kinds)):
        edition = "PASS"
    availability = UNKNOWN
    bounds = []
    for row in usable:
        if row.get("fact") != "publication_bounds":
            continue
        lower, upper = _instant(row["lower_utc"]), _instant(row["upper_utc"])
        if lower > upper:
            raise ValueError("Reversed historical publication bounds")
        bounds.append((lower, upper))
    if bounds:
        lower, upper = max(x[0] for x in bounds), min(x[1] for x in bounds)
        if lower > upper:
            raise ValueError("Conflicting applicable publication evidence")
        availability = "PASS" if upper <= limit else "FAIL" if lower > limit else UNKNOWN
    eligible = edition == availability == "PASS"
    return {"numerical_edition": edition, "availability": availability,
            "eligible_edition_and_availability": eligible,
            "current_numerical_diagnostic_allowed": record.get("native_processing_passed") is True,
            "complete_history": UNKNOWN, "scientific_adoption": UNKNOWN,
            "source_recipe_adopted": False,
            "cutoff_utc": limit.isoformat(), "reviewed_fact_count": len(usable),
            "limitation": "Edition/availability alone do not qualify physical definitions, daily processing, full history or adoption"}


def sourcefile_candidates(parsed, target_day):
    """Expose actual advertised files/services with explicit date/variable hints.

    Hints narrow subsequent review, never certify a native field or interval.
    A URL is retained exactly as advertised; no assumed index is appended.
    """
    day = datetime.strptime(target_day, "%Y-%m-%d").date()
    tokens = (day.strftime("%Y%m%d"), day.strftime("%Y%m"), day.isoformat(),
              day.strftime("%Y-%m"))
    rows = []
    candidates = [{"name": row["name"], "variables": row["variables"],
                   "time_coverage": row["time_coverage"], "dates": row["dates"],
                   "metadata": row["metadata"], "access": row["access"]}
                  for row in parsed["datasets"] if row["access"]]
    for link in parsed["links"]:
        if link["kind"] in ("advertised_native_parent", "advertised_subset_service", "advertised_message_index"):
            candidates.append({"name": link["label"], "variables": [], "time_coverage": [],
                               "dates": [], "metadata": {}, "access": [link]})
    for row in candidates:
        combined = " ".join([row["name"]]+[x["url"] for x in row["access"]]+
                            [str(x) for x in row["variables"]])
        row["target_day"] = day.isoformat()
        row["date_hint_match"] = any(token in combined for token in tokens)
        row["variable_name_hints"] = {
            "precipitation": bool(re.search(r"precip|prate|apcp", combined, re.I)),
            "soil": bool(re.search(r"soil|soilm|soill|soilw|smc", combined, re.I)),
            "liquid_only_warning": bool(re.search(r"liquid|soill|non.frozen", combined, re.I))}
        row["physical_definition"] = UNKNOWN
        row["numerical_edition"] = UNKNOWN
        row["availability"] = UNKNOWN
        row["native_values_qualified"] = False
        row["advertised_by"] = parsed["source_url"]
        row["source_sha256"] = parsed["source_identity"]["sha256"]
        rows.append(row)
    return rows


def review_receipt(receipt_path):
    """Reproduce a metadata-only report from a retained central-capture receipt."""
    receipt = _read_json(receipt_path)
    rows = receipt.get("records")
    if not isinstance(rows, list):
        raise ValueError("Expected a retained capture records list")
    seen, results = set(), []
    for capture in rows:
        url = capture["url"]
        if url in seen:
            raise ValueError("Duplicate metadata URLs require an explicit attempt selection")
        seen.add(url)
        results.append(parse_catalog_capture(capture))
    return {"kind": "cfs_offline_metadata_review", "receipt_identity": identity(receipt_path),
            "sources": results,
            "all_metadata_parsed": bool(results) and all(x["metadata_status"] == "PARSED_STATEMENTS_ONLY" for x in results),
            "complete_history": UNKNOWN, "source_recipe_adopted": False,
            "model_fits_started": 0}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", nargs="?", default="initial-manifest",
                        choices=("initial-manifest", "ncar-fallback", "review-receipt"))
    parser.add_argument("--execution", help="Published previous execution JSON")
    parser.add_argument("--receipt", help="Retained central-capture metadata receipt")
    args = parser.parse_args(argv)
    if args.action == "initial-manifest":
        output = initial_metadata_manifest()
    elif args.action == "ncar-fallback":
        if not args.execution:
            parser.error("ncar-fallback requires --execution")
        output = ncar_fallback_manifest(load_retained_evidence(args.execution))
    else:
        if not args.receipt:
            parser.error("review-receipt requires --receipt")
        output = review_receipt(args.receipt)
    print(json.dumps(output, indent=2, sort_keys=True))
    return 2 if args.action == "review-receipt" and not output["all_metadata_parsed"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
