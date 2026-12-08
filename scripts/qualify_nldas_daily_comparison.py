#!/usr/bin/env python3
"""Four fixed UTC days of native NLDAS point data; no source adoption or fits."""
import argparse
import csv
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import sys
from urllib.parse import urlencode

import qualify_nldas_metadata_access as access

TARGETS = ["2020-10-03", "2020-10-22", "2021-01-01", "2021-01-02"]
EXPECTED = {
    "schema_version": 1, "kind": "nldas_complete_daily_native_point_comparison",
    "target_days": TARGETS, "earthaccess_version": "0.17.0",
    "total_body_bytes_cap": 6000000, "max_body_bytes": 65536,
    "timeout_seconds": 30, "workers": 1, "retries": 0,
    "latitude_indices": [95, 96, 97], "longitude_indices": [22, 23, 24],
    "selected_cell": [37.0625, -122.0625], "source_recipe_adopted": False,
    "historical_publication_proven": False,
}


def read_spec(path, raw=None):
    value = json.loads(Path(path).read_bytes() if raw is None else raw)
    if value != EXPECTED or any(type(value[k]) is not int for k in
            ("schema_version", "total_body_bytes_cap", "max_body_bytes",
             "timeout_seconds", "workers", "retries")) or any(
            type(value[k]) is not bool for k in
            ("source_recipe_adopted", "historical_publication_proven")):
        raise ValueError("Fixed daily source specification differs")
    return value


def tasks(spec):
    result = []
    for day in spec["target_days"]:
        start = datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=timezone.utc)
        for product, collection, field, hours in (
            ("FORA", "C2033151148-GES_DISC", "Rainf", range(1, 25)),
            ("NOAH", "C2069246977-GES_DISC", "SoilM_0_10cm", (6, 12, 18, 24)),
        ):
            for hour in hours:
                endpoint = start + timedelta(hours=hour)
                basename = f"NLDAS_{product}0125_H.A{endpoint:%Y%m%d}.{endpoint:%H}00.020.nc"
                constraint = ("/time[0];/time_bnds[0][0:1:1];/lat[95:1:97];"
                              f"/lon[22:1:24];/{field}[0:1:0][95:1:97][22:1:24]")
                url = (access.ROOT + "/collections/" + collection + "/granules/"
                       f"NLDAS_{product}0125_H.2.0%3A{basename}.dap.nc4?"
                       + urlencode({"dap4.ce": constraint}))
                result.append({"target_day": day, "product": product, "field": field,
                    "endpoint_utc": endpoint.isoformat(), "hour": hour,
                    "basename": basename, "url": url, "constraint": constraint})
    if len({r["url"] for r in result}) != len(result):
        raise ValueError("Duplicate source tasks")
    return result


def decode(body, task):
    """Independently validate every retained native time, coordinate and unit."""
    import netCDF4
    import numpy as np
    if not (body.startswith(b"\x89HDF\r\n\x1a\n") or body[:4] in
            (b"CDF\x01", b"CDF\x02", b"CDF\x05")):
        raise ValueError("Not a native NetCDF response")
    with netCDF4.Dataset("bounded_daily_subset", memory=body) as data:
        field = task["field"]
        if set(data.variables) != {"time", "time_bnds", "lat", "lon", field}:
            raise ValueError("Unexpected subset variables")
        if {k: len(v) for k, v in data.dimensions.items()} != {
                "time": 1, "bnds": 2, "lat": 3, "lon": 3}:
            raise ValueError("Unexpected subset dimensions")
        for key, expected in (("lat", [36.9375, 37.0625, 37.1875]),
                              ("lon", [-122.1875, -122.0625, -121.9375])):
            actual = data[key][:]
            if np.any(np.ma.getmaskarray(actual)) or not np.array_equal(actual, expected):
                raise ValueError("Native coordinate differs")
        endpoint = datetime.fromisoformat(task["endpoint_utc"])
        expected_hour = (endpoint - datetime(1979, 1, 1, tzinfo=timezone.utc)).total_seconds()/3600
        time = data["time"]
        bounds = data["time_bnds"][:]
        if (time.units != "hours since 1979-01-01 00:00:00" or
                getattr(time, "calendar", "standard") not in ("standard", "gregorian") or
                time.bounds != "time_bnds" or time.shape != (1,) or
                np.any(np.ma.getmaskarray(time[:])) or float(time[0]) != expected_hour or
                np.any(np.ma.getmaskarray(bounds)) or
                not np.array_equal(bounds, [[expected_hour-1, expected_hour]])):
            raise ValueError("Native time or hourly bounds differ")
        decoded = netCDF4.num2date(float(time[0]), time.units)
        if (decoded.year, decoded.month, decoded.day, decoded.hour) != (
                endpoint.year, endpoint.month, endpoint.day, endpoint.hour):
            raise ValueError("Independent time decode differs")
        variable = data[field]
        soil = field == "SoilM_0_10cm"
        values = variable[:]
        mask = np.ma.getmaskarray(values)
        if (variable.dimensions != ("time", "lat", "lon") or values.shape != (1, 3, 3)
                or variable.units != "kg m-2" or
                variable.cell_methods != ("time: point" if soil else "time: sum") or
                float(variable.getncattr("_FillValue")) != -9999 or
                float(variable.getncattr("missing_value")) != -9999 or
                float(getattr(variable, "scale_factor", 1)) != 1 or
                float(getattr(variable, "add_offset", 0)) != 0):
            raise ValueError("Physical field metadata differs")
        if soil and variable.long_name != "Soil moisture content (0-10cm)":
            raise ValueError("Soil depth or quantity differs")
        if not soil and variable.long_name != "Total precipitation":
            raise ValueError("Precipitation quantity differs")
        if mask[0, 1, 1]:
            raise ValueError("Selected center is masked")
        native = float(values[0, 1, 1])
        physical = native/100 if soil else native
        if not np.isfinite(physical) or physical < 0 or (soil and physical > 1):
            raise ValueError("Selected center outside physical bounds")
        return {"native_value": native, "physical_value": physical,
                "physical_units": "m3 m-3" if soil else "mm",
                "native_units": variable.units, "cell_methods": variable.cell_methods,
                "time_hours_since_1979": expected_hour,
                "time_bounds_hours": [expected_hour-1, expected_hour],
                "latitude": 37.0625, "longitude": -122.0625,
                "native_grid_indices": [96, 23],
                "neighbor_mask": mask.tolist(),
                "native_layer_depth_m": [0, 0.1] if soil else None,
                "conversion": "divide_by_100" if soil else "amount_identity_no_3600"}


def daily_rows(records):
    result = []
    for day in TARGETS:
        rows = [r for r in records if r["target_day"] == day and r.get("outcome") == "qualified"]
        rain = [r for r in rows if r["field"] == "Rainf"]
        soil = [r for r in rows if r["field"] == "SoilM_0_10cm"]
        if sorted(r["hour"] for r in rain) != list(range(1, 25)) or sorted(
                r["hour"] for r in soil) != [6, 12, 18, 24]:
            continue
        result.append({"target_day": day,
            "precipitation_mm": sum(r["numeric"]["physical_value"] for r in rain),
            "soil_volumetric_fraction": sum(r["numeric"]["physical_value"] for r in soil)/4,
            "rain_hours": 24, "soil_snapshots": 4,
            "latitude": 37.0625, "longitude": -122.0625,
            "daily_extraction_qualified": True, "historical_publication_proven": False})
    return result


def capture(specification, output_root, *, session_factory=access.open_authenticated_session):
    raw_spec = Path(specification).read_bytes()
    spec = read_spec(specification, raw_spec)
    jobs = tasks(spec)
    output = Path(output_root).resolve()
    if not any(part.endswith("_runtime") for part in output.parent.parts):
        raise ValueError("Use a fresh project runtime directory")
    output.mkdir(parents=True, exist_ok=False)
    source_files = [Path(__file__), Path(access.__file__)]
    freeze = {"source_files": [], "specification": access.identity(raw_spec), "tasks": jobs}
    (output/"specification.json").write_bytes(raw_spec)
    for path in source_files:
        raw = path.read_bytes()
        (output/path.name).write_bytes(raw)
        freeze["source_files"].append({"path": str(path.resolve()), **access.identity(raw)})
    access.write_json(output/"before_run.json", freeze)
    receipt = {"kind": spec["kind"], "schema_version": 1,
        "started_at_utc": access.clock(), "freeze": access.identity((output/"before_run.json").read_bytes()),
        "workers": 1, "retries": 0, "source_body_bytes_read": 0, "source_body_bytes_charged": 0,
        "source_body_cap_bytes": spec["total_body_bytes_cap"], "records": [], "expected_records": len(jobs),
        "authentication_transport_excluded": True, "historical_publication_proven": False,
        "source_recipe_adopted": False, "model_fits_started": 0, "complete": False}
    access.write_json(output/"receipt.json", receipt)
    session = None
    interruption = None
    try:
        receipt["environment"] = {"python": sys.version.split()[0],
            **{name: access.metadata.version(name) for name in
               ("earthaccess", "netCDF4", "numpy")}}
        access.credential_preflight()
        session = session_factory()
        receipt["authentication"] = "completed"
        import requests
        for task in jobs:
            record = {**task, "source_body_bytes_read": 0, "source_body_bytes_charged": 0}
            response = None
            try:
                allowance = min(spec["max_body_bytes"],
                    spec["total_body_bytes_cap"]-receipt["source_body_bytes_charged"])
                if allowance <= 0:
                    raise ValueError("Source body budget exhausted")
                request = session.prepare_request(requests.Request("GET", task["url"],
                    headers={"Accept": "*/*", "Accept-Encoding": "identity"}))
                if request.url != task["url"]:
                    raise ValueError("Prepared source URL differs")
                adapter = session.get_adapter(task["url"])
                if adapter.max_retries.total != 0:
                    raise ValueError("Automatic transport retries unsupported")
                response = adapter.send(request, stream=True, timeout=spec["timeout_seconds"],
                                        verify=True, proxies={})
                record["status"] = response.status_code
                record["response_headers"] = {key: access.safe_text(response.headers.get(key))
                    for key in ("Content-Type", "Content-Length", "Date", "ETag", "Last-Modified")}
                if response.status_code != 200:
                    raise ValueError("Blocking source status")
                if response.headers.get("Content-Encoding", "identity") not in ("", "identity"):
                    raise ValueError("Nonidentity encoding")
                declared = response.headers.get("Content-Length")
                if declared is not None and (not declared.isdigit() or int(declared) >= allowance):
                    raise ValueError("Declared body is unqualified")
                try:
                    body = response.raw.read(allowance, decode_content=False)
                except BaseException as error:
                    partial = getattr(error, "partial", None)
                    record["source_body_bytes_read"] = len(partial) if isinstance(partial, bytes) else 0
                    record["source_body_bytes_charged"] = allowance
                    record["read_accounting"] = "conservative_full_allowance"
                    raise
                record["source_body_bytes_read"] = record["source_body_bytes_charged"] = len(body)
                record["body_identity"] = access.identity(body)
                if len(body) >= allowance or (declared is not None and len(body) != int(declared)):
                    raise ValueError("Truncated or oversized response")
                numeric = decode(body, task)
                path = output/task["basename"]
                path.write_bytes(body)
                record.update(outcome="qualified", numeric=numeric, subset_file=str(path))
            except BaseException as error:
                record.update(outcome="unresolved", error_type=type(error).__name__)
                if isinstance(error, (KeyboardInterrupt, SystemExit)):
                    interruption = error
            finally:
                if response is not None:
                    try:
                        response.close()
                    except BaseException as error:
                        record.update(outcome="unresolved", cleanup_error_type=type(error).__name__)
                        if isinstance(error, (KeyboardInterrupt, SystemExit)):
                            interruption = error
                receipt["source_body_bytes_read"] += record["source_body_bytes_read"]
                receipt["source_body_bytes_charged"] += record["source_body_bytes_charged"]
                receipt["records"].append(record)
                access.write_json(output/"receipt.json", receipt)
            if record["outcome"] != "qualified":
                break
            if len(receipt["records"]) % 28 == 0:
                print(json.dumps({"qualified_records": len(receipt["records"]),
                                  "body_bytes": receipt["source_body_bytes_read"]}), flush=True)
        receipt["daily_rows"] = daily_rows(receipt["records"])
        if receipt["daily_rows"]:
            with (output/"daily_nldas.csv").open("x", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=list(receipt["daily_rows"][0]))
                writer.writeheader()
                writer.writerows(receipt["daily_rows"])
            receipt["daily_csv"] = {"path": str(output/"daily_nldas.csv"),
                                   **access.identity((output/"daily_nldas.csv").read_bytes())}
        receipt["source_identities_unchanged"] = all(
            access.identity(Path(row["path"]).read_bytes()) == {k: row[k] for k in ("bytes", "sha256")}
            for row in freeze["source_files"])
        receipt["complete"] = (len(receipt["records"]) == 112 and
            len(receipt["daily_rows"]) == 4 and receipt["source_identities_unchanged"] and
            all(r["outcome"] == "qualified" for r in receipt["records"]))
    except BaseException as error:
        receipt["error_type"] = type(error).__name__
        if isinstance(error, (KeyboardInterrupt, SystemExit)):
            interruption = error
    finally:
        if session is not None:
            try:
                session.close()
            except BaseException as error:
                receipt.update(complete=False, cleanup_error_type=type(error).__name__)
                if isinstance(error, (KeyboardInterrupt, SystemExit)):
                    interruption = error
        receipt["finished_at_utc"] = access.clock()
        access.write_json(output/"receipt.json", receipt)
    if interruption is not None:
        raise interruption
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--specification", type=Path, required=True)
    parser.add_argument("--output-root", type=Path)
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    spec = read_spec(args.specification)
    if not args.execute:
        print(json.dumps({"specification": spec, "requests": len(tasks(spec)), "default_action": "plan"}, indent=2))
        return
    if args.output_root is None:
        parser.error("--output-root is required with --execute")
    result = capture(args.specification, args.output_root)
    print(json.dumps({k: result[k] for k in ("complete", "source_body_bytes_read",
                                           "source_body_bytes_charged", "finished_at_utc")}))
    sys.exit(0 if result["complete"] else 2)


if __name__ == "__main__":
    main()
