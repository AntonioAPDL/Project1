"""Isolated exact-task transport for the finite GEFS mean/control candidate.

The original member collector has a deliberately narrower URL policy. This
adapter leaves its files, reader and transport unchanged, and restores the two
process-local callbacks on exit. Its reader retains the original durable
Budget/Storage accounting and single transient retry implementation.
"""
from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timedelta
import hashlib
import json
from pathlib import Path
from urllib.request import Request


HTTP = 'https://noaa-gefs-pds.s3.amazonaws.com/'


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


class _Policy:
    def __init__(self, tasks, inventories, module):
        self.module = module
        self.tasks = {}
        self.objects = {}
        self.ranges = {}
        # An execution context has its own immutable-in-practice copy, so caller
        # dictionary mutation cannot expand its URL or metadata policy.
        inventories = json.loads(json.dumps(inventories, allow_nan=False))
        for original in tasks:
            item = json.loads(json.dumps(original, allow_nan=False))
            require(item['role'] in ('provider_mean', 'control')
                    and type(item['lead']) is int and item['lead'] in range(54, 721, 6),
                    'Unsupported candidate role or lead')
            issue = (datetime.fromisoformat(item['origin'])-timedelta(days=1)).date().isoformat()
            stem = 'geavg' if item['role'] == 'provider_mean' else 'gec00'
            key = f'gefs.{issue.replace("-", "")}/00/atmos/pgrb2ap5/{stem}.t00z.pgrb2a.0p50.f{item["lead"]:03d}'
            require(item['issue'] == issue and item['key'] == key and item['url'] == HTTP+key,
                    'Candidate task URL/initialization differs from its declared identity')
            require(item['url'] not in self.tasks, 'Duplicate candidate parent URL')
            self.tasks[item['url']] = item
            for suffix in ('', '.idx'):
                record = inventories[item['origin']]['objects'][key+suffix]
                require(type(record['size']) is int and record['size'] > 0
                        and bool(record['etag']) and bool(record['last_modified']),
                        'Candidate object metadata is incomplete')
                self.objects[item['url']+suffix] = record
        require(bool(self.tasks), 'An explicit nonempty candidate task list is required')

    def request_scope(self, url, start=None, end=None):
        require(url in self.objects, 'URL is outside the exact candidate task list')
        if url.endswith('.idx'):
            require(start is None and end is None, 'Candidate indexes require an un-ranged GET')
        else:
            require(type(start) is int and type(end) is int and 0 <= start <= end
                    and end-start+1 <= self.module.daily.MESSAGE_LIMIT,
                    'Candidate parent requires an exact bounded selected-field range')
            require((start, end) in self.ranges.get(url, set()),
                    'Native range was not selected from the verified retained index')
        return self.objects[url]

    def headers_scope(self, request):
        require(isinstance(request, Request) and request.get_method() == 'GET',
                'Candidate transport permits exact public GETs only')
        headers = {key.lower(): value for key, value in request.header_items()}
        require(not any(key in headers for key in ('authorization', 'cookie', 'proxy-authorization')),
                'Credentials are forbidden in public candidate requests')
        require(headers.get('accept-encoding') == 'identity', 'Identity transfer encoding is required')
        url = request.full_url
        if url.endswith('.idx'):
            self.request_scope(url)
            require('range' not in headers, 'Candidate indexes cannot carry a Range header')
        else:
            allowed = {f'bytes={start}-{end}' for start, end in self.ranges.get(url, set())}
            require(headers.get('range') in allowed and bool(allowed),
                    'Candidate native request lacks its exact selected Range header')
            require(url in self.tasks, 'Unknown native parent URL')
        require(headers.get('if-match') == self.objects[url]['etag'], 'Original object If-Match is required')

    def selected_ranges(self, url, raw):
        item = self.tasks[url]
        entries = self.module.legacy.parse_idx(raw.decode('utf-8', errors='strict'))
        require(all(':d='+item['issue'].replace('-', '')+'00:' in row['raw'] for row in entries),
                'Retained candidate index contains another initialization')
        ranges = self.module.legacy.select_ranges(entries, item['lead'])
        require(len(ranges) == 2 and {row['short_name'] for row in ranges} == {'SOILW', 'APCP'},
                'Exactly the two supported candidate fields are required')
        parent = self.objects[url]
        for row in ranges:
            require(type(row['start']) is int and type(row['end']) is int
                    and 0 <= row['start'] <= row['end'] < parent['size']
                    and row['end']-row['start']+1 <= self.module.daily.MESSAGE_LIMIT,
                    'Candidate native range exceeds its parent or selected-field limit')
        ordered = sorted(ranges, key=lambda row: row['start'])
        require(ordered[0]['end'] < ordered[1]['start'], 'Candidate selected fields overlap')
        self.ranges[url] = {(row['start'], row['end']) for row in ranges}


@contextmanager
def transport(module, core, tasks, inventories):
    """Yield the existing RecoveryPayload with exact mean/control URL support.

    Native allowlists come only from an already-retained, independently checked
    index. Requiring the cache receipt before consulting the original payload
    prevents that check from quietly downloading another index.
    """
    policy = _Policy(tasks, inventories, module)
    original_payload = module.payload
    old_fetch, old_opener = module.daily.fetch_exact, module.metadata.open_metadata

    class CandidatePooled(module.pooled.PooledOpener):
        def __call__(self, request, timeout=30):
            policy.headers_scope(request)
            require(timeout == module.daily.REQUEST_TIMEOUT == 30, 'Candidate timeout must remain 30 seconds')
            headers = dict(request.header_items())
            self.session.cookies.clear()
            self.requests_opened += 1
            response = self.session.get(request.full_url, headers=headers, timeout=timeout,
                                        allow_redirects=False, stream=True)
            # requests redirects are disabled by the inherited session as well
            # as this call. Refuse an unexpected final URL before body access.
            try:
                require(response.url == request.full_url, 'Candidate response URL changed')
            except BaseException:
                response.close()
                raise
            return module.pooled.PooledResponse(response)

    class CandidateFresh(core.FreshOpener):
        def __call__(self, request, timeout=30):
            policy.headers_scope(request)
            require(not self._active, 'Only one candidate response may be active')
            owner = self.factory()
            try:
                self.requests_opened += 1
                response = owner(request, timeout=timeout)
            except BaseException:
                self.open_failures += 1
                owner.close()
                raise
            wrapped = core._FreshResponse(response, self, owner)
            self._active.add(wrapped)
            return wrapped

    fresh = CandidateFresh(factory=CandidatePooled)

    def fetch_exact(url, budget, *, start=None, end=None, opener=None):
        expected = policy.request_scope(url, start, end)
        require(opener is None or opener is fresh, 'Candidate reader cannot bypass its qualified opener')
        allowance = module.daily.INDEX_LIMIT if start is None else end-start+1
        budget.reserve(allowance)
        request_id = hashlib.sha256(f'{url}:{start}:{end}'.encode()).hexdigest()[:24]
        budget.local.request_id = request_id
        budget.event({'event': 'request', 'request_id': request_id, 'url': url,
                      'byte_start': start, 'byte_end': end, 'reserved_bytes': allowance})
        headers = {'User-Agent': 'Project1-bounded-GEFS-mean-control/1.0',
                   'Accept-Encoding': 'identity', 'If-Match': expected['etag']}
        if start is not None:
            headers['Range'] = f'bytes={start}-{end}'
        response = None
        read_started = read_complete = False
        try:
            response = fresh(Request(url, headers=headers), timeout=module.daily.REQUEST_TIMEOUT)
            with response:
                selected = {key: response.headers.get(key) for key in
                    ('Content-Length', 'Content-Range', 'Content-Encoding', 'ETag',
                     'Last-Modified', 'Date', 'Content-Type')}
                budget.event({'event': 'response_headers', 'request_id': request_id,
                              'status': response.status, 'headers': selected})
                require(response.status == (200 if start is None else 206),
                        'Unexpected candidate HTTP status; response body left unread')
                require(selected['Content-Encoding'] in (None, '', 'identity'),
                        'Encoded candidate response is not an exact native response')
                text = selected['Content-Length']
                require(isinstance(text, str) and text.isascii() and text.isdigit(),
                        'Exact bounded Content-Length required')
                length = int(text)
                require(0 < length <= allowance and length == (expected['size'] if start is None else allowance),
                        'Declared candidate response length exceeds or differs from the allowed body')
                # The unchanged comparison checks ETag, UTC modification time
                # and the exact Content-Range, including the full parent size.
                canonical_headers = {'etag': selected['ETag'], 'last_modified': selected['Last-Modified'],
                                     'content_range': selected['Content-Range']}
                module.old.compare_archive_headers(canonical_headers, expected, start=start, end=end)
                chunks, count = [], 0
                while count < length:
                    read_started = True
                    chunk = response.read(min(65536, length-count))
                    require(bool(chunk), 'Truncated bounded candidate response')
                    budget.record(len(chunk))
                    count += len(chunk)
                    chunks.append(chunk)
                read_complete = True
                raw = b''.join(chunks)
                require(len(raw) == length, 'Candidate reader returned an invalid byte count')
                budget.event({'event': 'request_complete', 'request_id': request_id,
                              'response_body_bytes': len(raw), 'sha256': module.legacy.sha256_bytes(raw)})
                return raw, canonical_headers
        except BaseException as error:
            if read_started and not read_complete:
                budget.charge_uncertain_remaining()
            budget.event({'event': 'request_error', 'request_id': request_id,
                          'error_type': type(error).__name__, 'error': str(error)})
            raise
        finally:
            budget.release()

    def guarded_payload(url, budget, directory, expected, *, start=None, end=None):
        # Cache reads obey the same URL/range policy as actual wire requests.
        require(url in policy.objects and expected == policy.objects[url],
                'Candidate payload URL/metadata lies outside the frozen task list')
        if not url.endswith('.idx'):
            require(type(start) is int and type(end) is int,
                    'Candidate parent cannot be fetched without a selected range')
            index_url = url+'.idx'
            receipt = core.response_receipt(directory, index_url, None, None)
            require(receipt.is_file() and not receipt.is_symlink(),
                    'Native candidate request requires an already-retained index receipt')
            raw, _ = original_payload(index_url, budget, directory, policy.objects[index_url])
            policy.selected_ranges(url, raw)
        policy.request_scope(url, start, end)
        return original_payload(url, budget, directory, expected, start=start, end=end)

    try:
        module.daily.fetch_exact = fetch_exact
        module.metadata.open_metadata = fresh
        yield core.RecoveryPayload(original=guarded_payload, opener=fresh, retry_enabled=True)
    finally:
        module.daily.fetch_exact = old_fetch
        module.metadata.open_metadata = old_opener
        fresh.close()
