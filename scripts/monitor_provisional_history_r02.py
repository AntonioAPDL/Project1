#!/usr/bin/env python3
"""Read-only monitor continuation tolerant of a briefly incomplete publication.

The finite collector and original monitor source stay frozen. Only this monitor
process's public JSON reader is wrapped; no provider request is repeated.
"""
import json
from pathlib import Path
import time

import monitor_provisional_history as prior

ORIGINAL_READ=prior.controller.read


def read_stable(path, *, reader=ORIGINAL_READ, pause=time.sleep):
    for i in range(6):
        try:return reader(path)
        except (json.JSONDecodeError,FileNotFoundError):
            if i==5:raise
            pause(.02)


if __name__=='__main__':
    prior.OUT=prior.controller.CONTROL/'provisional_history_20261214_r02'
    prior.controller.read=read_stable
    prior.main()
