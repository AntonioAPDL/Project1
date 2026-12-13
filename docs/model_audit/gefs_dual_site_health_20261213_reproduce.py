#!/usr/bin/env python3
"""Read-only diagnosis of the closed r02 adapter; never a production manifest.

Default: reproduce the original KeyError. --diagnostic-schema-map: change only
three dictionary accesses in memory and replay accepted metadata. The returned
manifest is deliberately not saved: its __file__ still names the original
source, so it cannot certify the modified in-memory implementation.
"""
import argparse
import hashlib
import resource
import sys
import traceback
import types
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--diagnostic-schema-map', action='store_true')
args = parser.parse_args()
resource.setrlimit(resource.RLIMIT_CPU, (120, 125))
resource.setrlimit(resource.RLIMIT_AS, (2*1024**3,)*2)
resource.setrlimit(resource.RLIMIT_FSIZE, (1024**2,)*2)
resource.setrlimit(resource.RLIMIT_NOFILE, (64,)*2)
sys.dont_write_bytecode = True


def offline(event, values):
    if event.startswith(('socket.', 'subprocess.', 'os.system', 'os.posix_spawn', 'os.exec')):
        raise RuntimeError('OFFLINE_ADAPTER_REPRODUCTION:'+event)
    if event == 'open' and (
        len(values) > 1 and isinstance(values[1], str) and any(c in values[1] for c in 'wax+')
        or len(values) > 2 and isinstance(values[2], int) and values[2] & (1|2|64|512|1024)
    ):
        raise RuntimeError('READ_ONLY_ADAPTER_REPRODUCTION')


sys.addaudithook(offline)
root = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
source_path = root/'gefs_dual_site_native_20261213_r02/sources/prepare_gefs_dual_site.py'
source = source_path.read_text()
assert hashlib.sha256(source.encode()).hexdigest() == 'aaeb95965ab099cdf0c97e094c08b2927cbd354c30f802b6273d7d7697e416d4'
if args.diagnostic_schema_map:
    assert source.count("value['source_key']") == 2 and source.count("record['source_key']") == 1
    source = source.replace("value['source_key']", "value['task']['source_key']")
    source = source.replace("record['source_key']", "record['task']['source_key']")
    assert hashlib.sha256(source.encode()).hexdigest() == '42f362011a239d3b9ddca23ef043e9140953c70ce5812523f569ab925d8a73de'
print('DIAGNOSTIC_ONLY' if args.diagnostic_schema_map else 'ORIGINAL_FROZEN',
      hashlib.sha256(source.encode()).hexdigest(), flush=True)
module = types.ModuleType('readonly_adapter_diagnosis')
module.__file__ = str(source_path)
sys.modules[module.__name__] = module
exec(compile(source, str(source_path), 'exec'), module.__dict__)
try:
    manifest = module.build_manifest(root/'gefs_expanded_recovery_20261212_r01')
    print(manifest['summary'])
    partition = module.partition_manifest(manifest, True)
    print(dict(diagnostic_only=True, production_accepted=False,
               pilot_trials=len(partition['pilots']),
               production_groups=len(partition['production']), fields=partition['all_fields']))
except Exception:
    traceback.print_exc()
    sys.exit(1)
