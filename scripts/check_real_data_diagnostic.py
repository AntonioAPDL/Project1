#!/usr/bin/env python3
"""Verify the bounded diagnostic pointer and print live, non-promoted counts."""
import json
from pathlib import Path

import qualify_real_diagnostic as q

if __name__ == "__main__":
    pointer=q.read(q.REPO/"config/current_real_data_diagnostic.json")
    q.need(pointer["kind"]=="current_bounded_real_diagnostic_v1"
           and pointer["source_adopted"] is False and pointer["calibration_agreed"] is False
           and pointer["reference_replacement"] is False,"DIAGNOSTIC_POINTER_SCOPE")
    q.checked(pointer["campaign"])
    q.checked(pointer["supervisor_setup"])
    root=Path(pointer["runtime"])
    health=q.status(root)
    health.update(origin=pointer["origin"],history_start=pointer["history_start"],
        calibration_selection_started=False,reference_replacement=False,
        input_collection_jobs_remaining=0,
        supervisor_result=q.read(root/"supervisor_result.json")
            if (root/"supervisor_result.json").exists() else None)
    print(json.dumps(health,indent=2,allow_nan=False))
