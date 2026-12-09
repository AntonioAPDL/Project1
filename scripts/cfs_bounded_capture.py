#!/usr/bin/env python3
"""Manifest-bound CFS capture with stable identities and cumulative allowances.

No request is made by construction or registration. The caller freezes its
sources/manifests and explicitly calls ``fetch``. Completed Stage 1 evidence is
read-only; imported costs remain separate from the new package's allowances.
"""
from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import threading
import time
from urllib.error import HTTPError
from urllib.parse import urlparse
from urllib.request import HTTPRedirectHandler, Request, build_opener

POLICY = {
    'A': {'bytes': 10_000_000, 'logical_requests': 40, 'attempts': 80, 'workers': 1,
          'retained_bytes': 256 * 1024**2},
    'B': {'bytes': 64_000_000, 'logical_requests': 160, 'attempts': 160, 'workers': 2,
          'retained_bytes': 512 * 1024**2},
}
POLICIES = POLICY
PACKAGE_C_POLICY = {'bytes': 8 * 1024**2, 'logical_requests': 24, 'attempts': 32,
                    'workers': 1, 'retained_bytes': 64 * 1024**2}
# A separate, identity-bound amendment permits exactly two further documentary
# identities. Existing byte, attempt, worker and retention ceilings stay fixed.
SOURCE_EVIDENCE_POLICY = dict(POLICY, C=PACKAGE_C_POLICY,
    A=dict(POLICY['A'], logical_requests=42))
ORIGINAL_PARENT_POLICY = dict(SOURCE_EVIDENCE_POLICY,
    A=dict(POLICY['A'], logical_requests=43))
ORIGINAL_PARENT_URL = 'https://www.ncei.noaa.gov/data/climate-forecast-system/access/reanalysis/'
HOSTS = {'www.ncei.noaa.gov', 'gdex.ucar.edu', 'tds.gdex.ucar.edu',
         'www.nco.ncep.noaa.gov', 'www.cpc.ncep.noaa.gov', 'nomads.ncep.noaa.gov',
         # Actual authenticated GDEX job-file list, December8 2026. This is
         # the returned subset-output host, not a substitute THREDDS route.
         'request.gdex.ucar.edu'}
MAXIMUM_RESPONSE_BYTES = 4 * 1024**2
MINIMUM_FREE_BYTES = 20 * 1024**3
REPRESENTATION_HEADERS = {'accept', 'accept-encoding', 'content-type', 'range',
                          'if-match', 'if-unmodified-since'}


def now():
    return datetime.now(timezone.utc).isoformat()


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _aware_time(value):
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(str(value).replace('Z', '+00:00'))
    except ValueError:
        try:
            parsed = parsedate_to_datetime(str(value))
        except (ValueError, TypeError):
            return None
    return parsed if parsed.tzinfo is not None else None


def _atomic(path, raw):
    temporary = path.with_name(path.name + '.tmp')
    with temporary.open('wb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    temporary.replace(path)


class CaptureError(RuntimeError):
    pass


def validate_policy(policy=None):
    """Allow fixed policies and the named A42/A43 documentary extensions."""
    value = POLICY if policy is None else policy
    expected = (ORIGINAL_PARENT_POLICY if isinstance(value, dict) and
                isinstance(value.get('A'), dict) and value['A'].get('logical_requests') == 43 else
                SOURCE_EVIDENCE_POLICY if isinstance(value, dict) and
                isinstance(value.get('A'), dict) and value['A'].get('logical_requests') == 42 else
                dict(POLICY, C=PACKAGE_C_POLICY) if isinstance(value, dict) and 'C' in value else POLICY)
    if (not isinstance(value, dict) or set(value) != set(expected)
            or any(not isinstance(value[name], dict) or set(value[name]) != set(expected[name])
                or any(type(value[name][key]) is not int or value[name][key] != limit
                       for key, limit in expected[name].items()) for name in expected)):
        raise ValueError('Only fixed A/B, bounded C and the named A42/A43 documentary extensions are supported')
    return json.loads(json.dumps(value))


def _verify_evidence_identity(item):
    if (not isinstance(item, dict) or set(item) != {'path', 'bytes', 'sha256'}
            or type(item['bytes']) is not int or item['bytes'] < 0
            or not isinstance(item['sha256'], str) or not re.fullmatch('[0-9a-f]{64}', item['sha256'])):
        raise CaptureError('Invalid policy-amendment evidence identity')
    path = Path(item['path'])
    if not path.is_absolute() or path.is_symlink():
        raise CaptureError('Policy-amendment evidence requires an absolute regular path')
    raw = path.read_bytes()
    if len(raw) != item['bytes'] or sha(raw) != item['sha256']:
        raise CaptureError('Policy-amendment evidence identity changed')
    return path.resolve()


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def transport_identity(task):
    """Policy, caps, display IDs and phases are deliberately absent."""
    method = str(task.get('method', 'GET')).upper()
    headers = {str(k).lower(): str(v).strip() for k, v in task.get('headers', {}).items()}
    headers.setdefault('accept-encoding', 'identity')
    selected = {k: v for k, v in headers.items() if k in REPRESENTATION_HEADERS}
    return {'method': method, 'url': task['url'], 'headers': selected,
            'request_body_sha256': sha(b'')}


def transport_key(task):
    return sha(canonical(transport_identity(task)))


def _validate_task(task):
    task = dict(task)
    parsed = urlparse(task.get('url', ''))
    if (parsed.scheme != 'https' or parsed.netloc not in HOSTS or parsed.fragment
            or parsed.username or parsed.password):
        raise ValueError('Request is outside the fixed public CFS host allowlist')
    if str(task.get('method', 'GET')).upper() not in ('GET', 'HEAD') or task.get('body') is not None:
        raise ValueError('Only body-free GET and HEAD requests are supported')
    if type(task.get('max_body_bytes')) is not int or not 0 < task['max_body_bytes'] <= MAXIMUM_RESPONSE_BYTES:
        raise ValueError('Invalid bounded response allowance')
    if type(task.get('timeout_seconds', 30)) is not int or not 0 < task.get('timeout_seconds', 30) <= 60:
        raise ValueError('Invalid finite request timeout')
    headers = {str(k).lower(): str(v).strip() for k, v in task.get('headers', {}).items()}
    if any(k in headers for k in ('authorization', 'cookie', 'proxy-authorization')):
        raise ValueError('Credentials are forbidden in public request descriptors')
    if headers.get('accept-encoding', 'identity') != 'identity':
        raise ValueError('Native responses require identity encoding')
    if task.get('expected_total_bytes') is not None and (
            type(task['expected_total_bytes']) is not int or task['expected_total_bytes'] <= 0):
        raise ValueError('Expected parent size must be a positive integer')
    if 'if-match' in headers and not re.fullmatch(r'"[^"\r\n]+"', headers['if-match']):
        raise ValueError('If-Match requires one explicit strong parent ETag')
    if 'range' in headers:
        match = re.fullmatch(r'bytes=([0-9]+)-([0-9]+)', headers['range'])
        if not match or int(match[2]) < int(match[1]) or task.get('expected_status') != 206:
            raise ValueError('Exact GET ranges require a valid interval and status206')
        if str(task.get('method', 'GET')).upper() != 'GET' or int(match[2])-int(match[1])+1 != task['max_body_bytes']:
            raise ValueError('Exact range length must equal its reserved allowance')
    return task


def _validate_response_headers(task, status, headers):
    """Apply the descriptor's complete byte contract to fresh and cached headers."""
    if status != task.get('expected_status', 200):
        raise CaptureError('Unexpected HTTP status '+str(status))
    if headers.get('Content-Encoding') not in (None, '', 'identity'):
        raise CaptureError('Encoded response is not exact retained bytes')
    declared = headers.get('Content-Length')
    if declared is not None and (not isinstance(declared, str) or not declared.isdecimal()):
        raise CaptureError('Invalid declared response length')
    length = int(declared) if declared is not None else None
    identity = transport_identity(task)
    expected_etag = identity['headers'].get('if-match')
    if expected_etag is not None and headers.get('ETag') != expected_etag:
        raise CaptureError('Response parent ETag differs from the conditional guard')
    if identity['method'] == 'HEAD':
        if task.get('expected_total_bytes') is not None and length != task['expected_total_bytes']:
            raise CaptureError('HEAD parent size differs from the expected total')
        return 0
    if length is not None and (length <= 0 or length > task['max_body_bytes']):
        raise CaptureError('Declared response exceeds its allowance')
    expected_range = identity['headers'].get('range')
    if expected_range:
        match = re.fullmatch(r'bytes ([0-9]+)-([0-9]+)/([0-9]+)', headers.get('Content-Range') or '')
        start, end = map(int, expected_range[6:].split('-'))
        if (status != 206 or not match or int(match[1]) != start or int(match[2]) != end
                or int(match[3]) <= end or length != end-start+1
                or (task.get('expected_total_bytes') is not None
                    and int(match[3]) != task['expected_total_bytes'])):
            raise CaptureError('Exact Content-Range/length/total mismatch')
    return length


class BoundedCapture:
    def __init__(self, root, *, prior_capture=None, opener=None, pace_seconds=1.0, policy=None):
        self.root = Path(root).resolve()
        self.policy = validate_policy(policy)
        if not any(part.endswith('_runtime') for part in self.root.parts[:-1]):
            raise ValueError('Capture requires a separate runtime directory')
        if not 0 <= pace_seconds <= 60:
            raise ValueError('Invalid finite source pacing')
        if 'C' in self.policy and not (self.root/'journal.jsonl').exists():
            raise CaptureError('The C extension requires an amended preserved fork')
        self.root.mkdir(parents=True, exist_ok=True)
        (self.root/'responses').mkdir(exist_ok=True)
        (self.root/'host_locks').mkdir(exist_ok=True)
        self.local = threading.RLock()
        self.opener = opener or build_opener(NoRedirect()).open
        self.pace_seconds = pace_seconds
        with self._state() as state:
            if not state:
                state.update(schema_version=1, kind='cfs_manifest_bounded_capture', policy=self.policy,
                    started_at_utc=now(), revision=0, manifests={}, registered={}, requests={}, hosts={},
                    attempts=0, charged_bytes=0, observed_bytes=0, reserved_bytes=0, active=0,
                    packages={p: {'attempts': 0, 'charged_bytes': 0, 'observed_bytes': 0,
                        'reserved_bytes': 0, 'active': 0, 'logical_keys': []} for p in self.policy},
                    imported=None)
            if state['policy'] != self.policy:
                raise CaptureError('Frozen CFS policy changed')
            if 'C' in self.policy and not state.get('policy_amendments'):
                raise CaptureError('The C extension lacks its preserved-fork amendment')
            if self.policy in (SOURCE_EVIDENCE_POLICY, ORIGINAL_PARENT_POLICY):
                self.validate_preserved_source_lineage(state, self.policy)
            if prior_capture is not None:
                self._import_prior(state, Path(prior_capture).resolve())

    def _last_snapshot(self):
        journal = self.root/'journal.jsonl'
        if not journal.exists():
            if (self.root/'state.json').exists():
                raise CaptureError('State exists without its authoritative journal')
            return {}
        with journal.open('rb') as stream:
            stream.seek(0, 2)
            size = stream.tell()
            if not size:
                raise CaptureError('Empty capture journal')
            stream.seek(-1, 2)
            if stream.read(1) != b'\n':
                raise CaptureError('Torn capture journal; explicit offline review required')
            data, cursor = b'', size
            while cursor > 0:
                count = min(65536, cursor)
                cursor -= count
                stream.seek(cursor)
                data = stream.read(count) + data
                if b'\n' in data[:-1] or cursor == 0:
                    break
        try:
            record = json.loads(data.rstrip(b'\n').split(b'\n')[-1])
            state = record['state']
            if sha(canonical(state)) != record['state_sha256']:
                raise ValueError('checksum')
            return state
        except (ValueError, KeyError, TypeError) as exc:
            raise CaptureError('Invalid authoritative capture journal') from exc

    @contextmanager
    def _state(self):
        with self.local, (self.root/'state.lock').open('a+') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            state = self._last_snapshot()
            if state and state.get('policy') != self.policy:
                raise CaptureError('Frozen CFS policy changed')
            before = canonical(state)
            yield state
            raw = canonical(state)
            if raw != before:
                state['revision'] = state.get('revision', 0) + 1
                raw = canonical(state)
                record = canonical({'at_utc': now(), 'state_sha256': sha(raw), 'state': state})
                with (self.root/'journal.jsonl').open('ab') as stream:
                    stream.write(record)
                    stream.flush()
                    os.fsync(stream.fileno())
            # The journal is authoritative if a crash precedes this cache update.
            cache = self.root/'state.json'
            if not cache.exists() or cache.read_bytes() != raw:
                _atomic(cache, raw)

    def _import_prior(self, state, root):
        path = root/'state.json'
        raw = path.read_bytes()
        binding = {'path': str(path), 'bytes': len(raw), 'sha256': sha(raw)}
        if state['imported'] is not None:
            if state['imported']['source'] != binding:
                raise CaptureError('Previously imported Stage1 capture changed')
            # Enrich the v1 import without adding attempts/costs again. Never
            # overwrite a later failure or a successful recovery of the host.
            for row in json.loads(raw)['requests'].values():
                if row['task'].get('category', 'metadata') != 'metadata' or row.get('http_status') != 429:
                    continue
                source = state['hosts'].get(urlparse(row['task']['url']).hostname, {})
                if source.get('reason') != 'prior_HTTP429':
                    continue
                source.setdefault('headers', row.get('headers', {}))
                if 'failure_time_evidence' not in source:
                    failed = _aware_time(row.get('finished_at_utc'))
                    evidence = 'actual_prior_request_finished_at_utc'
                    if failed is None:
                        failed = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc)
                        evidence = 'prior_closed_state_file_mtime_upper_bound'
                    source['last_failure_utc'] = failed.isoformat()
                    source['failure_time_evidence'] = evidence
            return
        previous = json.loads(raw)
        if previous.get('active') or previous.get('reserved_bytes'):
            raise CaptureError('Prior capture must be closed before import')
        attempts = 0
        for old_id, row in previous['requests'].items():
            task = row['task']
            if task.get('category', 'metadata') != 'metadata':
                continue
            key, host = transport_key(task), urlparse(task['url']).hostname
            item = state['requests'].setdefault(key, {'identity': transport_identity(task),
                'lifetime_attempts': 0, 'prior_attempts': 0, 'attempt_records': [], 'cache': None})
            count = row.get('attempts', 1)
            item['lifetime_attempts'] += count
            item['prior_attempts'] += count
            attempts += count
            item['attempt_records'].append({'imported': True, 'source_request_id': old_id,
                'attempts': count, 'status': row['status'], 'http_status': row.get('http_status'),
                'charged_bytes': row.get('charged_bytes', 0), 'source': binding})
            if row['status'] == 'complete':
                body_path = (root/row['body_path']).resolve()
                if (root/'responses').resolve() not in body_path.parents:
                    raise CaptureError('Imported body path escapes its prior response directory')
                body = body_path.read_bytes()
                if len(body) != row['bytes'] or sha(body) != row['sha256']:
                    raise CaptureError('Imported response identity changed')
                cache = {'path': str(body_path), 'bytes': len(body), 'sha256': sha(body),
                    'headers': row['headers'], 'http_status': row.get('http_status'), 'imported': True}
                if item['cache'] and item['cache']['sha256'] != cache['sha256']:
                    raise CaptureError('Prior representations conflict for one stable transport key')
                item['cache'] = cache
            if row.get('http_status') == 429:
                failed = _aware_time(row.get('finished_at_utc'))
                evidence = 'actual_prior_request_finished_at_utc'
                if failed is None:
                    # A closed state file was saved after its request records.
                    # Its mtime is a conservative source bound, not a claimed
                    # exact failure timestamp.
                    failed = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc)
                    evidence = 'prior_closed_state_file_mtime_upper_bound'
                prior_host = state['hosts'].get(host, {})
                previous_failure = _aware_time(prior_host.get('last_failure_utc'))
                if previous_failure is None or failed >= previous_failure:
                    state['hosts'][host] = {'blocked': True, 'reason': 'prior_HTTP429',
                        'source': binding, 'prior_request_id': old_id, 'last_started': 0,
                        'last_failure_utc': failed.isoformat(), 'failure_time_evidence': evidence,
                        'headers': row.get('headers', {})}
        state['imported'] = {'source': binding, 'metadata_attempts': attempts,
            'metadata_charged_bytes': previous.get('category_charged', {}).get('metadata', 0),
            'note': 'Imported lifetime/service history; excluded from new-package charges'}

    def register_manifest(self, phase, tasks, policy='A'):
        if not re.fullmatch(r'[a-zA-Z0-9_]{1,80}', phase):
            raise ValueError('Invalid immutable phase name')
        package = policy if isinstance(policy, str) else policy.get('package')
        if package not in self.policy:
            raise ValueError('Unknown CFS package policy')
        tasks = [_validate_task(task) for task in tasks]
        keys = [transport_key(task) for task in tasks]
        if not tasks or len(set(keys)) != len(keys):
            raise ValueError('Manifest must contain unique logical transport requests')
        if package in ('A', 'C') and any(task.get('category', 'metadata') != 'metadata'
                or task.get('metadata_only') is False for task in tasks):
            raise ValueError('Package A/C is metadata/access only')
        record = {'package': package, 'tasks': tasks, 'policy': policy}
        with self._state() as state:
            if self.policy in (SOURCE_EVIDENCE_POLICY, ORIGINAL_PARENT_POLICY) and package == 'A':
                amendment = state['policy_amendments'][-1]
                documentary = state['policy_amendments'][-2] if self.policy == ORIGINAL_PARENT_POLICY else amendment
                _, scope = self._source_evidence_scope(documentary['authorization'], documentary['manifest'])
                allowed = {transport_key(task): task for task in scope['tasks']}
                if self.policy == ORIGINAL_PARENT_POLICY:
                    _, original = self._original_parent_scope(amendment['authorization'], amendment['manifest'])
                    allowed.update({transport_key(task): task for task in original['tasks']})
                prior_keys = set(amendment['prior_A_logical_keys'])
                if any((key in allowed and task != allowed[key]) or
                       (key not in allowed and key not in prior_keys) for task, key in zip(tasks, keys)):
                    raise CaptureError('Documentary extension cannot register unrelated requests or altered task limits')
            if phase in state['manifests']:
                if state['manifests'][phase] != record:
                    raise CaptureError('Registered immutable manifest changed')
                return
            logical = set(state['packages'][package]['logical_keys']) | set(keys)
            if len(logical) > self.policy[package]['logical_requests']:
                raise CaptureError('Package planned-logical-request ceiling reached')
            state['packages'][package]['logical_keys'] = sorted(logical)
            state['manifests'][phase] = record
            for task, key in zip(tasks, keys):
                descriptor = sha(canonical(task))
                old = state['registered'].get(descriptor)
                if old and old['package'] != package:
                    raise CaptureError('A registered descriptor cannot change package allocation')
                state['registered'][descriptor] = {'package': package, 'phase': phase, 'key': key, 'task': task}

    def amend_policy(self, new_policy, *, expected_state, expected_journal, parent, reason):
        """Add C to one closed, identity-bound fork without resetting history."""
        policy = validate_policy(new_policy)
        if self.policy != POLICY or policy != dict(POLICY, C=PACKAGE_C_POLICY):
            raise CaptureError('Only the first preserved A/B-to-C extension is supported')
        if not isinstance(reason, str) or not reason.strip() or len(reason) > 2000:
            raise ValueError('A finite explicit policy-amendment reason is required')
        with (self.root/'operation.lock').open('a+') as operation:
            try:
                fcntl.flock(operation, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise CaptureError('Policy amendment requires a closed capture with no active writer') from None
            with self._state() as state:
                for item, path in ((expected_state, self.root/'state.json'),
                                   (expected_journal, self.root/'journal.jsonl'),
                                   (parent, self.root.parent/'capture_fork.json')):
                    if _verify_evidence_identity(item) != path:
                        raise CaptureError('Policy amendment evidence is outside the bound fork')
                fork = json.loads(Path(parent['path']).read_bytes())
                if (fork.get('kind') != 'gdex_metadata_capture_fork'
                        or fork.get('fork_initial_state') != expected_state
                        or fork.get('prior_runtime_unchanged') is not True
                        or fork.get('lifetime_attempts_and_cumulative_costs_preserved') is not True
                        or state.get('policy') != POLICY or state.get('policy_amendments')
                        or state.get('active') or state.get('reserved_bytes')
                        or any(row.get('active') or row.get('reserved_bytes') for row in state['packages'].values())
                        or any(row.get('status') == 'inflight' for request in state['requests'].values()
                               for row in request['attempt_records'])):
                    raise CaptureError('Policy amendment requires the unchanged closed fork baseline')
                for key in ('parent_state', 'parent_journal'):
                    _verify_evidence_identity(fork[key])
                if (state.get('attempts') != fork.get('baseline_attempts')
                        or state.get('charged_bytes') != fork.get('baseline_charged_bytes')
                        or state.get('observed_bytes') != fork.get('baseline_observed_bytes')
                        or state.get('packages') != fork.get('baseline_packages')
                        or state.get('hosts') != fork.get('host_states_preserved')):
                    raise CaptureError('Policy amendment cannot reset preserved counters or service states')
                amendment = {'kind': 'cfs_capture_package_C_policy_amendment', 'at_utc': now(),
                    'reason': reason, 'parent': parent, 'baseline_state': expected_state,
                    'baseline_journal': expected_journal, 'prior_policy': state['policy'],
                    'new_policy': policy, 'network_requests': 0}
                state['policy'] = policy
                state['packages']['C'] = {'attempts': 0, 'charged_bytes': 0, 'observed_bytes': 0,
                    'reserved_bytes': 0, 'active': 0, 'logical_keys': []}
                state['policy_amendments'] = [amendment]
            self.policy = policy
        return amendment

    @staticmethod
    def _source_evidence_scope(authorization, manifest):
        auth = json.loads(_verify_evidence_identity(authorization).read_bytes())
        plan = json.loads(_verify_evidence_identity(manifest).read_bytes())
        tasks = plan.get('tasks', [])
        if (auth.get('kind') != 'cfs_source_evidence_capture_authorization'
                or auth.get('maximum_new_requests') != 2
                or auth.get('maximum_new_body_bytes') != 2 * 1024**2
                or auth.get('old_A_logical_requests') != 40
                or auth.get('new_A_logical_requests') != 42
                or auth.get('source_adopted') is not False
                or type(auth.get('model_fits_started')) is not int or auth['model_fits_started'] != 0
                or plan.get('kind') != 'cfs_targeted_source_evidence_manifest'
                or not isinstance(tasks, list) or len(tasks) != 2
                or len({task.get('id') for task in tasks}) != 2
                or len({task.get('url') for task in tasks}) != 2
                or sorted(auth.get('scope_urls', [])) != sorted(task.get('url') for task in tasks)):
            raise CaptureError('Exact two-document authorization and manifest required')
        for task in tasks:
            _validate_task(task)
            parsed = urlparse(task['url'])
            if (parsed.hostname != 'www.ncei.noaa.gov' or parsed.fragment
                    or task.get('method', 'GET') != 'GET'
                    or task.get('category') != 'metadata' or task.get('metadata_only') is not True
                    or task.get('expected_status') != 200 or task.get('automatic_retries') != 0
                    or type(task.get('timeout_seconds')) is not int or task['timeout_seconds'] != 30
                    or task['max_body_bytes'] > 1024**2 or task.get('headers', {}).get('Range') is not None):
                raise CaptureError('Documentary extension permits only two bounded NCEI metadata GETs')
        return auth, plan

    def amend_source_evidence_policy(self, *, expected_state, expected_journal,
                                     parent, authorization, manifest, reason):
        """Add two documentary identities to an unchanged closed A/B/C fork.

        No counters, responses, service states or other ceilings are changed.
        The exact authorization and two-task manifest remain bound on reopening.
        """
        prior = dict(POLICY, C=PACKAGE_C_POLICY)
        if self.policy != prior:
            raise CaptureError('Documentary amendment requires the original closed A/B/C policy')
        if not isinstance(reason, str) or not reason.strip() or len(reason) > 2000:
            raise ValueError('A specific finite documentary purpose is required')
        self._source_evidence_scope(authorization, manifest)
        with (self.root/'operation.lock').open('a+') as operation:
            try:
                fcntl.flock(operation, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise CaptureError('Documentary amendment requires no active writer') from None
            with self._state() as state:
                for ref, path in ((expected_state, self.root/'state.json'),
                                  (expected_journal, self.root/'journal.jsonl'),
                                  (parent, self.root.parent/'capture_fork.json')):
                    if _verify_evidence_identity(ref) != path:
                        raise CaptureError('Documentary amendment evidence is outside the preserved fork')
                fork = json.loads(Path(parent['path']).read_bytes())
                if (fork.get('kind') != 'cfs_closed_ABC_capture_fork'
                        or fork.get('lifetime_and_service_history_preserved') is not True
                        or state.get('active') or state.get('reserved_bytes')
                        or any(v.get('active') or v.get('reserved_bytes') for v in state['packages'].values())
                        or any(a.get('status') == 'inflight' for row in state['requests'].values()
                               for a in row['attempt_records'])
                        or state.get('attempts') != fork.get('baseline_attempts')
                        or state.get('charged_bytes') != fork.get('baseline_charged_bytes')
                        or state.get('observed_bytes') != fork.get('baseline_observed_bytes')
                        or state.get('packages') != fork.get('baseline_packages')
                        or state.get('hosts') != fork.get('host_states_preserved')
                        or len(state['packages']['A']['logical_keys']) != 40):
                    raise CaptureError('Documentary amendment cannot reset or alter the closed parent history')
                for ref in fork['parent']:
                    _verify_evidence_identity(ref)
                amendment = dict(kind='cfs_source_evidence_policy_amendment', at_utc=now(),
                    reason=reason, parent=parent, baseline_state=expected_state,
                    baseline_journal=expected_journal, prior_policy=prior,
                    new_policy=validate_policy(SOURCE_EVIDENCE_POLICY),
                    authorization=authorization, manifest=manifest, network_requests=0)
                amendment['prior_A_logical_keys'] = list(state['packages']['A']['logical_keys'])
                state['policy'] = validate_policy(SOURCE_EVIDENCE_POLICY)
                state['policy_amendments'].append(amendment)
            self.policy = validate_policy(SOURCE_EVIDENCE_POLICY)
        return amendment

    @staticmethod
    def _original_parent_scope(authorization, manifest):
        """The one literal archive link, not a general new documentary budget."""
        auth = json.loads(_verify_evidence_identity(authorization).read_bytes())
        plan = json.loads(_verify_evidence_identity(manifest).read_bytes())
        tasks = plan.get('tasks', [])
        if (auth.get('kind') != 'cfs_original_parent_capture_authorization'
                or auth.get('scope_urls') != [ORIGINAL_PARENT_URL]
                or type(auth.get('maximum_new_requests')) is not int or auth['maximum_new_requests'] != 1
                or auth.get('maximum_new_body_bytes') != 256 * 1024
                or auth.get('old_A_logical_requests') != 42 or auth.get('new_A_logical_requests') != 43
                or auth.get('source_adopted') is not False
                or type(auth.get('model_fits_started')) is not int or auth['model_fits_started'] != 0
                or plan.get('kind') != 'cfs_original_parent_recovery_manifest'
                or not isinstance(tasks, list) or len(tasks) != 1
                or type(plan.get('maximum_new_requests')) is not int or plan['maximum_new_requests'] != 1
                or plan.get('maximum_new_body_bytes') != 256 * 1024
                or plan.get('automatic_retries') != 0
                or plan.get('redirects_followed') is not False
                or plan.get('automatic_child_requests') is not False
                or plan.get('source_adopted') is not False or plan.get('historical_eligibility') != 'UNKNOWN'
                or type(plan.get('model_fits_started')) is not int or plan['model_fits_started'] != 0):
            raise CaptureError('Exact one-record original-parent authorization and manifest required')
        task = _validate_task(tasks[0])
        if (task.get('url') != ORIGINAL_PARENT_URL or task.get('method') != 'GET'
                or task.get('category') != 'metadata' or task.get('metadata_only') is not True
                or task.get('expected_status') != 200 or task.get('automatic_retries') != 0
                or type(task.get('timeout_seconds')) is not int or task['timeout_seconds'] != 30
                or task['max_body_bytes'] != 256 * 1024
                or any(str(key).lower() == 'range' for key in task.get('headers', {}))):
            raise CaptureError('Original-parent extension permits only the bounded literal archive-index GET')
        evidence = plan.get('route_evidence', {})
        body = _verify_evidence_identity(evidence['source_body']).read_bytes()
        links = json.loads(_verify_evidence_identity(evidence['explicit_link_extraction']).read_bytes())
        receipt = json.loads(_verify_evidence_identity(evidence['capture_receipt']).read_bytes())
        if (b'C00765' not in body or ORIGINAL_PARENT_URL.encode() not in body
                or not any(row.get('href') == ORIGINAL_PARENT_URL for row in links)
                or receipt.get('kind') != 'cfs_targeted_source_evidence_capture'
                or receipt.get('complete') is not True
                or not any(row.get('url') == 'https://www.ncei.noaa.gov/access/metadata/landing-page/bin/iso?id=gov.noaa.ncdc%3AC00765'
                           and row.get('complete') is True and row.get('body') == evidence['source_body']
                           for row in receipt.get('records', []))):
            raise CaptureError('Original archive route must remain bound to the actual captured C00765 link')
        return auth, plan

    @staticmethod
    def validate_preserved_source_lineage(state, policy):
        """Check the two named amendment chains when reopening or forking."""
        amendments = state.get('policy_amendments', [])
        offset = 2 if policy == ORIGINAL_PARENT_POLICY else 1
        if len(amendments) < offset:
            raise CaptureError('Documentary extension lacks its exact preserved-fork amendment')
        documentary = amendments[-offset]
        if (documentary.get('kind') != 'cfs_source_evidence_policy_amendment'
                or documentary.get('prior_policy') != dict(POLICY, C=PACKAGE_C_POLICY)
                or documentary.get('new_policy') != SOURCE_EVIDENCE_POLICY
                or len(set(documentary.get('prior_A_logical_keys', []))) != 40
                or not set(documentary['prior_A_logical_keys']) <= set(state['packages']['A']['logical_keys'])):
            raise CaptureError('Documentary extension lacks its exact preserved-fork amendment')
        _, prior_scope = BoundedCapture._source_evidence_scope(documentary['authorization'], documentary['manifest'])
        if policy == ORIGINAL_PARENT_POLICY:
            last = amendments[-1]
            if (last.get('kind') != 'cfs_original_parent_policy_amendment'
                    or last.get('prior_policy') != SOURCE_EVIDENCE_POLICY
                    or last.get('new_policy') != ORIGINAL_PARENT_POLICY
                    or len(set(last.get('prior_A_logical_keys', []))) != 42
                    or not set(last['prior_A_logical_keys']) <= set(state['packages']['A']['logical_keys'])
                    or set(last['prior_A_logical_keys']) - set(documentary['prior_A_logical_keys'])
                       != {transport_key(task) for task in prior_scope['tasks']}):
                raise CaptureError('Original-parent extension lacks its exact chained amendment')
            BoundedCapture._original_parent_scope(last['authorization'], last['manifest'])

    def amend_original_parent_policy(self, *, expected_state, expected_journal,
                                    parent, authorization, manifest, reason):
        """Preserve the closed A42 lineage and add its single named archive GET."""
        if self.policy != SOURCE_EVIDENCE_POLICY:
            raise CaptureError('Original-parent amendment requires the closed named A42 policy')
        if not isinstance(reason, str) or not reason.strip() or len(reason) > 2000:
            raise ValueError('An explicit original-parent evidence purpose is required')
        _, plan = self._original_parent_scope(authorization, manifest)
        with (self.root/'operation.lock').open('a+') as operation:
            try:
                fcntl.flock(operation, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise CaptureError('Original-parent amendment requires no active writer') from None
            with self._state() as state:
                for ref, path in ((expected_state, self.root/'state.json'),
                                  (expected_journal, self.root/'journal.jsonl'),
                                  (parent, self.root.parent/'capture_fork.json')):
                    if _verify_evidence_identity(ref) != path:
                        raise CaptureError('Original-parent amendment evidence is outside the preserved fork')
                self.validate_preserved_source_lineage(state, SOURCE_EVIDENCE_POLICY)
                fork = json.loads(Path(parent['path']).read_bytes())
                if (fork.get('kind') != 'cfs_closed_ABC_capture_fork'
                        or fork.get('preserved_policy') != SOURCE_EVIDENCE_POLICY
                        or fork.get('lifetime_and_service_history_preserved') is not True
                        or fork.get('parent') != [plan.get('parent_state'), plan.get('parent_journal')]
                        or state.get('active') or state.get('reserved_bytes')
                        or any(v.get('active') or v.get('reserved_bytes') for v in state['packages'].values())
                        or any(a.get('status') == 'inflight' for row in state['requests'].values()
                               for a in row['attempt_records'])
                        or any(state.get(key) != fork.get('baseline_' + key)
                               for key in ('attempts', 'charged_bytes', 'observed_bytes'))
                        or state.get('packages') != fork.get('baseline_packages')
                        or state.get('hosts') != fork.get('host_states_preserved')
                        or len(state['packages']['A']['logical_keys']) != 42):
                    raise CaptureError('Original-parent amendment cannot reset or replace its latest closed parent')
                for ref in fork['parent']:
                    _verify_evidence_identity(ref)
                amendment = dict(kind='cfs_original_parent_policy_amendment', at_utc=now(),
                    reason=reason, parent=parent, baseline_state=expected_state, baseline_journal=expected_journal,
                    prior_policy=SOURCE_EVIDENCE_POLICY, new_policy=validate_policy(ORIGINAL_PARENT_POLICY),
                    authorization=authorization, manifest=manifest, network_requests=0,
                    prior_A_logical_keys=list(state['packages']['A']['logical_keys']))
                state['policy'] = validate_policy(ORIGINAL_PARENT_POLICY)
                state['policy_amendments'].append(amendment)
            self.policy = validate_policy(ORIGINAL_PARENT_POLICY)
        return amendment

    def snapshot(self):
        with self._state() as state:
            return json.loads(json.dumps(state))

    def summary(self):
        state = self.snapshot()
        counts = {}
        for row in state['requests'].values():
            for attempt in row['attempt_records']:
                status = attempt.get('status', 'unknown')
                counts[status] = counts.get(status, 0) + attempt.get('attempts', 1)
        return {key: state[key] for key in ('schema_version', 'kind', 'policy', 'started_at_utc',
            'revision', 'attempts', 'charged_bytes', 'observed_bytes', 'reserved_bytes', 'active',
            'packages', 'imported', 'hosts')} | {'logical_requests': len(state['requests']),
                'registered_phases': sorted(state['manifests']), 'attempt_status_counts': counts,
                'state_path': str(self.root/'state.json'), 'journal_path': str(self.root/'journal.jsonl')}

    def register_recovery(self, host, reason, not_before, max_attempts=1, *, probe_task=None):
        """Register one explicit lightweight service probe, never an automatic retry."""
        if host not in HOSTS or not isinstance(reason, str) or not reason.strip() or type(max_attempts) is not int or max_attempts != 1:
            raise ValueError('An identified host/reason and one recovery attempt are required')
        when = datetime.fromisoformat(str(not_before).replace('Z', '+00:00'))
        if when.tzinfo is None:
            raise ValueError('Recovery time requires an explicit timezone')
        if probe_task is None:
            raise ValueError('Recovery requires a declared registered metadata probe')
        probe_task = _validate_task(probe_task)
        if (urlparse(probe_task['url']).hostname != host
                or probe_task.get('category') != 'metadata' or probe_task.get('metadata_only') is not True
                or (str(probe_task.get('method', 'GET')).upper() != 'HEAD'
                    and probe_task['max_body_bytes'] > 1024**2)):
            raise ValueError('Recovery requires a lightweight metadata-only probe on the blocked host')
        probe_descriptor = sha(canonical(probe_task))
        authorization = {'reason': reason, 'not_before': when.isoformat(), 'max_attempts': 1,
                         'probe_descriptor_sha256': probe_descriptor,
                         'probe_transport_key': transport_key(probe_task)}
        with self._state() as state:
            if probe_descriptor not in state['registered']:
                raise CaptureError('Recovery probe descriptor must already be registered')
            source = state['hosts'].get(host)
            if source and source.get('recovery'):
                if source['recovery']['authorization'] != authorization:
                    raise CaptureError('An existing recovery authorization cannot be reset')
                return
            if not source or not source.get('blocked'):
                raise CaptureError('Recovery is only applicable to a recorded blocked service')
            failed = _aware_time(source.get('last_failure_utc'))
            if failed is None:
                raise CaptureError('A supported failure-time bound is required before recovery')
            permitted = failed + timedelta(minutes=10)
            retry_after = source.get('headers', {}).get('Retry-After')
            if retry_after is not None:
                if str(retry_after).isdecimal():
                    permitted = max(permitted, failed + timedelta(seconds=int(retry_after)))
                else:
                    deadline = _aware_time(retry_after)
                    if deadline is None:
                        raise CaptureError('Ambiguous Retry-After prevents recovery')
                    permitted = max(permitted, deadline)
            if when < permitted:
                raise CaptureError('Recovery precedes the quiet-period/Retry-After deadline')
            source['recovery'] = {'authorization': authorization, 'used': 0, 'registered_at_utc': now()}

    def _cache(self, task, record):
        cache = record['cache']
        path = Path(cache['path'])
        body = path.read_bytes()
        if len(body) != cache['bytes'] or sha(body) != cache['sha256']:
            raise CaptureError('Retained successful response identity changed')
        if len(body) > task['max_body_bytes'] or cache['http_status'] != task.get('expected_status', 200):
            raise CaptureError('Cached response does not satisfy the registered descriptor')
        length = _validate_response_headers(task, cache['http_status'], cache['headers'])
        if (str(task.get('method', 'GET')).upper() == 'HEAD' and body
                or length is not None and len(body) != length
                or length is None and len(body) >= task['max_body_bytes']):
            raise CaptureError('Cached body does not satisfy the exact response length')
        return body, cache['headers'], path

    def response_path(self, task):
        task = _validate_task(task)
        with self._state() as state:
            if sha(canonical(task)) not in state['registered']:
                raise CaptureError('Unregistered request descriptor')
            row = state['requests'].get(transport_key(task), {})
            if not row.get('cache'):
                raise CaptureError('No complete successful response exists')
            return self._cache(task, row)[2]

    def fetch(self, task):
        task = _validate_task(task)
        host = urlparse(task['url']).hostname
        with (self.root/'operation.lock').open('a+') as operation:
            fcntl.flock(operation, fcntl.LOCK_SH)
            with (self.root/'host_locks'/(sha(host.encode())+'.lock')).open('a+') as host_lock:
                fcntl.flock(host_lock, fcntl.LOCK_EX)
                return self._fetch(task, host)

    def _fetch(self, task, host):
        key, descriptor = transport_key(task), sha(canonical(task))
        with self._state() as state:
            registered = state['registered'].get(descriptor)
            if not registered:
                raise CaptureError('Request was not registered in an immutable manifest')
            package = registered['package']
            row = state['requests'].get(key)
            if row and row.get('cache'):
                return self._cache(task, row)[:2]
            if self.policy == ORIGINAL_PARENT_POLICY and row and row['lifetime_attempts'] >= 1:
                amendment = state['policy_amendments'][-1]
                _, scope = self._original_parent_scope(amendment['authorization'], amendment['manifest'])
                if key == transport_key(scope['tasks'][0]):
                    raise CaptureError('Original-parent single-request authorization exhausted')
            if row and any(a.get('status') == 'inflight' for a in row['attempt_records']):
                raise CaptureError('Inflight request requires explicit offline reconciliation')
            if row and row['lifetime_attempts'] >= 2:
                raise CaptureError('Stable transport lifetime-attempt ceiling reached')
            host_state = state['hosts'].get(host, {})
            recovery = host_state.get('recovery', {})
            recovering = host_state.get('blocked', False)
            if recovering and (not recovery or recovery['used'] >= recovery['authorization']['max_attempts']
                    or recovery['authorization'].get('probe_descriptor_sha256') != descriptor
                    or recovery['authorization'].get('probe_transport_key') != key
                    or datetime.now(timezone.utc) < datetime.fromisoformat(recovery['authorization']['not_before'])):
                raise CaptureError('Service is blocked after HTTP429; explicit authorized recovery required')
            last = host_state.get('last_started', 0)
        delay = max(0, min(self.pace_seconds, self.pace_seconds-(time.time()-last)))
        if delay:
            time.sleep(delay)
        if shutil.disk_usage(self.root).free < MINIMUM_FREE_BYTES:
            raise CaptureError('20GiB free-space reserve reached')
        active_packages = {r['package'] for r in self.snapshot()['manifests'].values()}
        retained_limit = sum(self.policy[p]['retained_bytes'] for p in active_packages)
        retained = sum(p.stat().st_size for p in self.root.parent.rglob('*') if p.is_file())
        maximum = task['max_body_bytes']
        if retained + maximum > retained_limit:
            raise CaptureError('Retained-output allowance reached')
        with self._state() as state:
            p = state['packages'][package]
            if state['active'] >= 2 or p['active'] >= self.policy[package]['workers']:
                raise CaptureError('Global/package worker ceiling reached')
            if p['attempts'] >= self.policy[package]['attempts']:
                raise CaptureError('Package total-attempt ceiling reached')
            if p['charged_bytes'] + p['reserved_bytes'] + maximum > self.policy[package]['bytes']:
                raise CaptureError('Package source-body allowance reached')
            row = state['requests'].setdefault(key, {'identity': transport_identity(task),
                'lifetime_attempts': 0, 'prior_attempts': 0, 'attempt_records': [], 'cache': None})
            row['lifetime_attempts'] += 1
            attempt = row['lifetime_attempts']
            a = {'attempt': attempt, 'status': 'inflight', 'package': package, 'phase': registered['phase'],
                'task': task, 'reserved_bytes': maximum, 'host': host, 'started_at_utc': now(),
                'pid': os.getpid(), 'observed_bytes': 0}
            row['attempt_records'].append(a)
            state['attempts'] += 1
            state['active'] += 1
            state['reserved_bytes'] += maximum
            p['attempts'] += 1
            p['active'] += 1
            p['reserved_bytes'] += maximum
            host_state = state['hosts'].setdefault(host, {'blocked': False})
            host_state['last_started'] = time.time()
            if recovering:
                host_state['recovery']['used'] += 1
                a['authorized_service_recovery'] = True
        response_headers, chunks, count, reading = {}, [], 0, False
        outcome, failure, status, uncertain = 'failed', None, None, False
        cancellation = None
        method = str(task.get('method', 'GET')).upper()
        headers = {'User-Agent': 'Project1-CFS-qualification/1.0', 'Accept-Encoding': 'identity', **task.get('headers', {})}
        try:
            try:
                response = self.opener(Request(task['url'], headers=headers, method=method),
                                       timeout=task.get('timeout_seconds', 30))
            except HTTPError as exc:
                response = exc
            with response:
                status = response.status
                response_headers = {name: response.headers.get(name) for name in
                    ('Content-Length', 'Content-Type', 'Content-Range', 'Content-Encoding', 'ETag',
                     'Last-Modified', 'Date', 'Location', 'Retry-After')}
                length = _validate_response_headers(task, status, response_headers)
                if method == 'HEAD':
                    goal = 0  # Content-Length describes the parent, never a HEAD body.
                else:
                    goal = maximum if length is None else length
                while count < goal:
                    reading = True
                    chunk = response.read(min(65536, goal-count))
                    if not chunk:
                        reading = False
                        break
                    if count + len(chunk) > goal:
                        raise CaptureError('Reader exceeded its requested bound')
                    chunks.append(chunk)
                    count += len(chunk)
                    reading = False
                if method != 'HEAD' and ((length is not None and count != length) or (length is None and count == maximum)):
                    raise CaptureError('Truncated or cap-limited response')
                outcome = 'complete'
        except BaseException as exc:
            uncertain = reading
            failure = {'type': type(exc).__name__, 'message': str(exc)}
            if isinstance(exc, (KeyboardInterrupt, SystemExit)):
                cancellation = exc
        body = b''.join(chunks)
        path = self.root/'responses'/f'{key}.attempt{attempt:04d}.response'
        if path.exists():
            raise CaptureError('Attempt evidence already exists; refusing overwrite')
        with path.open('xb') as stream:
            stream.write(body)
            stream.flush()
            os.fsync(stream.fileno())
        charged = maximum if uncertain else count
        with self._state() as state:
            p, row = state['packages'][package], state['requests'][key]
            row['attempt_records'][-1].update(status=outcome, observed_bytes=count, charged_bytes=charged,
                headers=response_headers, http_status=status, error=failure, path=str(path),
                bytes=len(body), sha256=sha(body), finished_at_utc=now())
            for target in (state, p):
                target['active'] -= 1
                target['reserved_bytes'] -= maximum
                target['charged_bytes'] += charged
                target['observed_bytes'] += count
            if status == 429:
                state['hosts'][host].update(blocked=True, reason='HTTP429', headers=response_headers,
                                           last_failure_utc=now())
            if outcome == 'complete':
                row['cache'] = {'path': str(path), 'bytes': len(body), 'sha256': sha(body),
                    'headers': response_headers, 'http_status': status, 'imported': False}
                if recovering:
                    state['hosts'][host].update(blocked=False, recovered_at_utc=now(), recovery_request_key=key)
        if cancellation is not None:
            raise cancellation
        if outcome != 'complete':
            raise CaptureError(str(failure))
        return body, response_headers

    def reconcile(self):
        """Explicit offline settlement; refuse while any fetch holds its lock."""
        with (self.root/'operation.lock').open('a+') as operation:
            try:
                fcntl.flock(operation, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                raise CaptureError('A writer/fetch is still active; reconciliation refused') from exc
            settled = []
            with self._state() as state:
                for key, row in state['requests'].items():
                    for attempt in row['attempt_records']:
                        if attempt.get('status') != 'inflight':
                            continue
                        amount, package = attempt['reserved_bytes'], attempt['package']
                        for target in (state, state['packages'][package]):
                            target['active'] -= 1
                            target['reserved_bytes'] -= amount
                            target['charged_bytes'] += amount
                        attempt.update(status='abandoned_conservatively_charged', charged_bytes=amount,
                            reconciliation_at_utc=now(), reconciliation_proof='exclusive operation lock; no active fetch')
                        settled.append({'request_key': key, 'attempt': attempt['attempt'], 'charged_bytes': amount})
            return {'settled': settled, 'network_requests': 0, 'state': self.summary()}
