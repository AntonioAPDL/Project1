#!/usr/bin/env python3
"""Read-only integrity, process, progress and Pacific-time diagnostic status."""
import datetime as dt
import json
import os
from pathlib import Path
import subprocess
from zoneinfo import ZoneInfo

import qualify_quantile_iteration as q


def health(pointer):
    q.need(pointer["kind"]=="current_quantile_iteration_diagnostic_v2" and
           pointer["source_adopted"] is False and pointer["calibration_agreed"] is False and
           pointer["reference_replacement"] is False,"ITERATION_POINTER_SCOPE")
    q.checked(pointer["campaign"])
    root=Path(pointer["runtime"]);out=q.status(root);campaign=q.read(root/"campaign.json")
    now=dt.datetime.now(dt.timezone.utc);zone=ZoneInfo("America/Los_Angeles")
    out["checked_pacific"]=now.astimezone(zone).isoformat()
    process=q.read(root/"supervisor_process.json")
    try:
        os.kill(process["pid"],0)
        command=Path('/proc')/str(process['pid'])/'cmdline'
        alive=process['frozen_controller'] in command.read_bytes().decode().split('\0')
    except (ProcessLookupError,FileNotFoundError): alive=False
    out["supervisor_alive"]=alive
    ps=subprocess.check_output(["ps","-eo","pid,pgid,rss","--no-headers"],text=True)
    rows=[tuple(map(int,x.split())) for x in ps.splitlines()]
    for ident,item in out["active"].items():
        members=[x for x in rows if x[1]==item["pid"]]
        item["process_group_alive"]=bool(members)
        item["process_group_rss_bytes"]=sum(x[2]*1024 for x in members)
        started=dt.datetime.fromisoformat(item["started_utc"])
        item["hard_worker_deadline_pacific"]=(started+dt.timedelta(
            seconds=campaign["job_timeout_seconds"])).astimezone(zone).isoformat()
        path=root/"drivers"/ident/"iteration_metrics.jsonl"
        lines=path.read_text().splitlines(keepends=True) if path.exists() else []
        records=[json.loads(x) for x in lines if x.endswith("\n")]
        item["completed_sweeps"]=records[-1]["iteration"] if records else 0
        item["last_scaled_screen"]=records[-1]["scaled_map_screen"] if records else None
        item["phase"]="iteration" if records else "initialization_or_compilation"
    out["origin"]=campaign["origin"];out["history_start"]=campaign["history_start"]
    out["posterior_accuracy_assessed"]=False;out["calibration_selection_started"]=False
    out["reference_replacement"]=False
    out["integrity_checks_passed"]=True
    out["note"]="A worker deadline is a safety limit, not a promised completion time."
    return out


if __name__=="__main__":
    print(json.dumps(health(q.read(q.REPO/"config/current_quantile_iteration_diagnostic.json")),indent=2))
