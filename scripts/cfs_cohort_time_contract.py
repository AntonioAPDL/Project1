#!/usr/bin/env python3
"""Prospective selected-hourly CFS parent/reference/valid-time contract.

The January archive boundary describes the parent collection. The announced
March 30, 2011, 12 UTC operational handoff describes initialization/production,
not every field valid after noon. A monthly parent's final short forecast may
end at midnight in the next month. This pure helper never infers a numerical
edition, publication date, frozen-water definition or actual transition header.
"""
from datetime import datetime, timezone
import re

UTC = timezone.utc
HANDOFF = datetime(2011, 3, 30, 12, tzinfo=UTC)
PARENT = re.compile(r"^(prate|soilm1)\.(gdas|cdas1)\.(\d{4})(\d{2})\.grb2$")
TIMESTAMP = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:Z|[+-]\d{2}:\d{2})$")


def utc(value):
    if not isinstance(value, str) or not TIMESTAMP.fullmatch(value):
        raise ValueError("An ISO timestamp with an explicit timezone is required")
    try:
        result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise ValueError("Malformed timestamp") from None
    return result.astimezone(UTC)


def assess_time_contract(*, collection, parent_name, reference_utc, valid_utc,
                         operator, start_utc=None, end_utc=None):
    """Check supplied native times; PASS is structural, never source adoption.

    Apply only to the selected-hourly PRATE/SOILM1 short forecasts, after native
    GRIB decoding. Static fields and other full six-hourly products need their
    own contracts. The period must come from the actual message rather than a
    filename-based reconstruction.
    """
    match = PARENT.fullmatch(parent_name) if isinstance(parent_name, str) else None
    if not match:
        raise ValueError("Expected a declared PRATE/SOILM1 monthly parent")
    variable, stream, year, month = match.groups()
    year, month = int(year), int(month)
    try:
        parent_start = datetime(year, month, 1, tzinfo=UTC)
        parent_end = datetime(year + (month == 12), 1 if month == 12 else month + 1, 1, tzinfo=UTC)
    except ValueError:
        raise ValueError("Malformed monthly parent date") from None
    if collection == "d093001":
        if stream != "gdas":
            raise ValueError("Parent does not belong to the early selected-hourly collection")
    elif collection == "d094001":
        if stream != "cdas1":
            raise ValueError("Parent does not belong to the continuation collection")
    else:
        raise ValueError("Unsupported selected-hourly collection")
    reference, valid = utc(reference_utc), utc(valid_utc)
    # A filename month is provenance to verify against retained file/message
    # receipts. Do not infer a universal reference- or valid-month partition.
    boundary = datetime(2011, 1, 1, tzinfo=UTC)
    if ((collection == "d093001" and not datetime(1979, 1, 1, tzinfo=UTC) <= valid <= boundary) or
            (collection == "d094001" and valid < boundary)):
        raise ValueError("Valid endpoint is outside documented selected-hourly collection coverage")
    lead_seconds = (valid - reference).total_seconds()
    if lead_seconds not in {3600, 7200, 10800, 14400, 18000, 21600}:
        raise ValueError("Selected hourly short forecast requires an observed one- to six-hour lead")
    if reference.hour not in {0, 6, 12, 18} or reference.minute or reference.second or reference.microsecond:
        raise ValueError("Native initialization must be an observed six-hour cycle")
    if variable == "prate":
        if operator != "mean_rate" or start_utc is None or end_utc is None:
            raise ValueError("PRATE requires an observed averaging interval")
        start, end = utc(start_utc), utc(end_utc)
        if not reference <= start < end == valid:
            raise ValueError("Precipitation interval disagrees with reference/valid time")
    else:
        if operator != "instantaneous":
            raise ValueError("SOILM1 requires an instantaneous state")
        if ((start_utc is not None and utc(start_utc) != valid) or
                (end_utc is not None and utc(end_utc) != valid)):
            raise ValueError("Instantaneous state cannot carry a nonzero averaging interval")
        start = end = valid
    phase = ("CFSR_archive" if collection == "d093001" else
             "before_announced_operational_handoff" if reference < HANDOFF else
             "at_or_after_announced_operational_handoff")
    return {"kind": "cfs_selected_hourly_time_contract", "schema_version": 1,
            "structural_time_contract": "PASS", "collection": collection,
            "parent_name": parent_name, "variable": variable,
            "declared_parent_month": parent_start.strftime("%Y-%m"),
            "reference_utc": reference.isoformat(), "valid_utc": valid.isoformat(),
            "interval_start_utc": start.isoformat(), "interval_end_utc": end.isoformat(),
            "operator": operator, "lead_hours": lead_seconds / 3600,
            "reference_in_declared_parent_month": parent_start <= reference < parent_end,
            "valid_endpoint_at_declared_month_end": valid == parent_end,
            "parent_month_membership": "UNKNOWN",
            "parent_month_membership_requires_bound_file_observation": True,
            "announced_operational_timing": phase,
            "actual_parallel_or_operational_stream_ancestry": "UNKNOWN",
            "numerical_edition": "UNKNOWN", "historical_publication": "UNKNOWN",
            "source_recipe_adopted": False, "network_requests": 0}
