#!/usr/bin/env python3
"""Resume the frozen GEFS pilot using one persistent public HTTP connection.

This transport-only amendment leaves the collector, inputs, exact byte ranges,
native validation and cumulative budget unchanged. The default command prints
the policy without network access. Execution requires an existing preparation
directory and records a frozen adapter and the prior receipt before requesting
any native bytes. HTTP redirects, automatic retries and decoding are disabled.
"""
from __future__ import annotations

import argparse
import fcntl
import importlib.metadata
import json
from pathlib import Path
import re
from urllib.request import Request

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

import prepare_gefs_prior_cycle_release as preparation

POLICY = {'kind': 'gefs_persistent_public_http_transport', 'schema_version': 1,
          'workers': 1, 'connection_pool_size': 1, 'redirects': False,
          'automatic_retries': 0, 'response_decoding': False,
          'accept_encoding': 'identity', 'environment_credentials_and_proxies': False,
          'statistical_settings_changed': False, 'native_payload_selection_changed': False,
          'original_collector_sources_changed': False, 'cumulative_allowance_reset': False,
          'model_fitting_authorized': False, 'source_recipe_adopted': False}


class PooledResponse:
    """The narrow urllib response interface consumed by ``daily.fetch_exact``."""
    def __init__(self, response):
        self.response = response
        self.status, self.headers = response.status_code, response.headers

    def __enter__(self):
        return self

    def read(self, count):
        if type(count) is not int or count <= 0:
            raise ValueError('A positive bounded raw read is required')
        return self.response.raw.read(count, decode_content=False)

    def __exit__(self, *args):
        self.response.close()
        return False


class PooledOpener:
    def __init__(self, session=None):
        self.session = requests.Session() if session is None else session
        self.session.trust_env = False
        self.session.mount('https://', HTTPAdapter(
            pool_connections=1, pool_maxsize=1, pool_block=True,
            max_retries=Retry(total=0, connect=0, read=0, redirect=0, status=0,
                              raise_on_redirect=False, raise_on_status=False)))
        self.requests_opened = 0

    def __call__(self, request, timeout=30):
        if (not isinstance(request, Request) or request.get_method() != 'GET'
                or not re.fullmatch(r'https://noaa-gefs-pds\.s3\.amazonaws\.com/gefs\.[0-9]{8}/00/atmos/pgrb2ap5/ge[cp][0-9]{2}\.t00z\.pgrb2a\.0p50\.f[0-9]{3}(?:\.idx)?', request.full_url)):
            raise ValueError('Pooled transport is restricted to declared public GEFS native/index URLs')
        headers = dict(request.header_items())
        if next((value for key, value in headers.items() if key.lower() == 'accept-encoding'), None) != 'identity':
            raise ValueError('Exact native responses require identity transfer encoding')
        if any(key.lower() in ('authorization', 'cookie', 'proxy-authorization') for key in headers):
            raise ValueError('Credentials are not used for the public GEFS archive')
        self.session.cookies.clear()
        self.requests_opened += 1
        return PooledResponse(self.session.get(request.full_url, headers=headers, timeout=timeout,
                                               allow_redirects=False, stream=True))

    def close(self):
        self.session.close()


def freeze_amendment(output, config):
    """The original preparation lock must be free before amending execution."""
    output = preparation.runtime_root(output)
    with (output / '.preparation.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError('Stop only the pilot gracefully before activating the transport amendment') from None
        try:
            if preparation.read_json(output / 'specification.json') != preparation.make_plan(config):
                raise ValueError('The frozen preparation specification changed')
            preparation.daily.verify_source_freeze(output)
            prior_receipt = output / 'pilot/receipt.json'
            previous = preparation.read_json(prior_receipt)
            if previous.get('status') not in ('incomplete', 'complete'):
                raise ValueError('The pilot must finish its interrupt handler before this resume')
            amendment = output / 'transport_amendments/pooled_http_r01'
            amendment.mkdir(parents=True, exist_ok=True)
            path = amendment / 'manifest.json'
            if path.exists():
                manifest = preparation.read_json(path)
                if manifest['policy'] != POLICY:
                    raise ValueError('The frozen transport amendment has a different policy')
                for name in ('executed_adapter_source', 'retained_adapter_source',
                             'initial_pilot_receipt', 'original_collector_source_freeze'):
                    preparation.checked_identity(manifest[name])
                if manifest['executed_adapter_source']['path'] != str(Path(__file__).resolve()):
                    raise ValueError('The transport amendment refers to another execution source')
            else:
                retained = amendment / Path(__file__).name
                with retained.open('xb') as handle:
                    handle.write(Path(__file__).read_bytes())
                initial = amendment / 'initial_pilot_receipt.json'
                with initial.open('xb') as handle:
                    handle.write(prior_receipt.read_bytes())
                manifest = {'created_at_utc': preparation.metadata.now(), 'policy': POLICY,
                            'executed_adapter_source': preparation.metadata.identity(__file__),
                            'retained_adapter_source': preparation.metadata.identity(retained),
                            'initial_pilot_receipt': preparation.metadata.identity(initial),
                            'original_collector_source_freeze': preparation.metadata.identity(output / 'source_freeze.json'),
                            'packages': {name: importlib.metadata.version(name) for name in ('requests', 'urllib3')},
                            'timing': 'before_first_pooled_transport_request'}
                preparation.immutable_json(path, manifest)
            return amendment, manifest
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)


def execute(config, output):
    amendment, manifest = freeze_amendment(output, config)
    opener = PooledOpener()
    original_opener = preparation.metadata.open_metadata
    receipt = {'kind': 'gefs_pooled_transport_execution', 'started_at_utc': preparation.metadata.now(),
               'manifest': preparation.metadata.identity(amendment / 'manifest.json'),
               'policy': POLICY, 'status': 'running'}
    preparation.legacy.atomic_json(amendment / 'receipt.json', receipt)
    failure = None
    try:
        # The unchanged native fetcher still owns range/status/length checks,
        # budget reservation and charging. Only connection management changes.
        preparation.metadata.open_metadata = opener
        result = preparation.pilot(config, output, resume=True)
        receipt.update(status=result['status'], pilot_receipt=preparation.metadata.identity(Path(output) / 'pilot/receipt.json'))
        return result
    except BaseException as error:
        failure = error
        receipt.update(status='incomplete', error_type=type(error).__name__, error=str(error))
        raise
    finally:
        preparation.metadata.open_metadata = original_opener
        try:
            opener.close()
            for name in ('executed_adapter_source', 'retained_adapter_source',
                         'initial_pilot_receipt', 'original_collector_source_freeze'):
                preparation.checked_identity(manifest[name])
            receipt['amendment_sources_verified'] = True
        except BaseException as error:
            receipt.update(status='incomplete', amendment_sources_verified=False,
                           finalization_error_type=type(error).__name__, finalization_error=str(error))
            if failure is None:
                raise
        finally:
            receipt.update(finished_at_utc=preparation.metadata.now(), requests_opened=opener.requests_opened)
            preparation.legacy.atomic_json(amendment / 'receipt.json', receipt)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--resume', action='store_true')
    parser.add_argument('--configuration', type=Path, default=preparation.DEFAULT_CONFIG)
    parser.add_argument('--output-root', type=Path)
    args = parser.parse_args(argv)
    if not args.execute:
        if args.resume or args.output_root is not None:
            parser.error('Execution options require --execute --resume')
        print(json.dumps(POLICY, indent=2, sort_keys=True))
        return 0
    if not args.resume or args.output_root is None:
        parser.error('The transport amendment requires --execute --resume and an existing --output-root')
    result = execute(preparation.load_configuration(args.configuration), args.output_root)
    print(json.dumps({key: result.get(key) for key in ('status', 'completed_tasks', 'native_rows',
                                                    'complete_28_day_path', 'response_body_bytes_charged', 'error')}, indent=2))
    return 0 if result['status'] == 'complete' else 2


if __name__ == '__main__':
    raise SystemExit(main())
