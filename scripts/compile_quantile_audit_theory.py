#!/usr/bin/env python3
"""Two-pass standalone audit-theory build; run under the numerical supervisor."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

source, out = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
out.mkdir(parents=True, exist_ok=False)
commands = []
for number in (1, 2):
    command = ["pdflatex", "-interaction=nonstopmode", "-halt-on-error",
               f"-output-directory={out}", str(source)]
    result = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=45)
    (out/f"pass{number}.log").write_bytes(result.stdout)
    commands.append({"command":command,"returncode":result.returncode})
    if result.returncode:
        break
pdf, log = out/(source.stem+".pdf"), out/(source.stem+".log")
messages = log.read_text(errors="replace") if log.exists() else ""
passed = len(commands)==2 and all(x["returncode"]==0 for x in commands) and pdf.is_file()
passed = passed and "undefined references" not in messages and "undefined citations" not in messages
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
value = {"rows":[{"id":"theory.two_pass_build","status":"pass" if passed else "fail",
    "detail":"Standalone mathematical specification, not the publication manuscript",
    "metrics":{"commands":commands,"source_sha256":sha(source),"pdf_sha256":sha(pdf) if pdf.is_file() else None,
               "overfull_box_count":messages.count("Overfull"),"undefined_references":"undefined references" in messages}}]}
(out/"typesetting_manifest.json").write_text(json.dumps(value,indent=2)+"\n")
if not passed:
    raise SystemExit(1)
