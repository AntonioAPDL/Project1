#!/usr/bin/env python3
"""Read-only health of the two targeted extensions, with Pacific deadlines."""
import datetime as dt
import json
from pathlib import Path
import subprocess
from zoneinfo import ZoneInfo
import qualify_quantile_extension as e

def health(pointer):
    e.q.need(pointer["kind"]=="current_quantile_cap_extension_v3" and all(pointer[k] is False
        for k in ("source_adopted","calibration_agreed","reference_replacement")),"EXTENSION_POINTER_SCOPE")
    e.q.checked(pointer["campaign"]);root=Path(pointer["runtime"])
    c=e.verify(root);s=e.q.read(root/"state.json");out=e.status(root)
    zone=ZoneInfo("America/Los_Angeles");out["checked_pacific"]=dt.datetime.now(zone).isoformat()
    proc=e.q.read(root/"supervisor_process.json")
    try:out["supervisor_alive"]=proc["frozen_controller"] in (Path('/proc')/str(proc['pid'])/'cmdline').read_bytes().decode().split('\0')
    except FileNotFoundError:out["supervisor_alive"]=False
    rows=[tuple(map(int,x.split())) for x in subprocess.check_output(
        ["ps","-eo","pid,pgid,rss","--no-headers"],text=True).splitlines()]
    for ident,item in out["active"].items():
        members=[x for x in rows if x[1]==item['pid']]
        item.update(process_group_alive=bool(members),rss_bytes=sum(x[2]*1024 for x in members),
            common_prefix_exact_sweeps=e.prefix_check(root,c,ident),cap=c['route_caps'][ident[:-4]])
        p=root/'drivers'/ident/'iteration_metrics.jsonl';trace=e.trace_rows(p) if p.exists() else []
        item['completed_sweeps']=trace[-1]['iteration'] if trace else 0
        item['hard_deadline_pacific']=(dt.datetime.fromisoformat(item['started_utc'])+
            dt.timedelta(seconds=c['job_timeouts'][ident])).astimezone(zone).isoformat()
    out['package_deadline_pacific']=dt.datetime.fromisoformat(s['deadline_utc']).astimezone(zone).isoformat() if 'deadline_utc'in s else None
    out['integrity_checks_passed']=True;out['calibration_selection_started']=False
    return out

if __name__=='__main__':
    print(json.dumps(health(e.q.read(e.REPO/'config/current_quantile_extension_diagnostic.json')),indent=2))
