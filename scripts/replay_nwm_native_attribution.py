#!/usr/bin/env python3
"""Independent offline NWM cached-block reader and accounting interpretation.

Does not import the acquisition module, create sockets, fill absent bytes or
reuse the producer's coordinate selection, physical decode or comparison.
"""
from __future__ import annotations
import argparse
from datetime import datetime, timedelta, timezone
from email.parser import BytesHeaderParser
import hashlib
import io
import json
import math
from pathlib import Path
import re


def insist(ok, message):
    if not ok: raise ValueError(message)


def ref(path):
    p = Path(path)
    insist(p.is_file() and not p.is_symlink() and p.stat().st_size <= 2*1024**2,
           'Bounded regular offline evidence required')
    raw = p.read_bytes()
    return dict(path=str(p.resolve()), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def content(reference):
    insist(ref(reference['path']) == reference, 'Offline native/source identity differs')
    return Path(reference['path']).read_bytes()


def document(path):
    ref(path)
    return json.loads(Path(path).read_bytes())


def native_headers(raw):
    insist(0 < len(raw) <= 16384 and raw.endswith(b'\r\n\r\n'), 'Complete finite native headers required')
    parts = raw[:-4].split(b'\r\n\r\n')
    insist(len(parts) in (1, 2), 'Unexpected interim headers')
    for i, block in enumerate(parts):
        line, fields = block.split(b'\r\n', 1)
        match = re.fullmatch(rb'HTTP/1\.[01] ([1-5][0-9]{2})(?: [^\r\n]*)?', line)
        insist(match is not None and b'\x00' not in fields, 'Invalid native HTTP headers')
        code = int(match[1])
        insist((i == len(parts)-1 and code >= 200) or (i == 0 and code == 100), 'Unexpected response status sequence')
        msg = BytesHeaderParser().parsebytes(fields+b'\r\n\r\n')
        insist(not msg.defects, 'Malformed header fields')
        h = {}
        for key in ('Content-Length', 'Content-Range', 'ETag', 'x-goog-generation',
                    'Content-Encoding', 'Transfer-Encoding', 'Location', 'Retry-After', 'Last-Modified'):
            values = msg.get_all(key, [])
            insist(len(values) <= 1, 'Ambiguous native header')
            h[key] = values[0] if values else None
    return code, h


def ledger_check(receipt):
    raw = content(receipt['ledger'])
    insist(raw.endswith(b'\n') and len(raw) <= 512*1024, 'Unclosed or oversized native ledger')
    costs = dict(attempts=0, body=0, header=0, uncertain_body=0, uncertain_header=0)
    active = None; tokens = set(); results = []
    for line in raw.splitlines():
        row = json.loads(line)
        if row['event'] == 'request':
            insist(active is None and row['request_id'] == costs['attempts']+1, 'Request order/settlement differs')
            token = (row['method'], row['url'], row['range'])
            insist(token not in tokens, 'Repeated request token')
            tokens.add(token); active = row; costs['attempts'] += 1
        elif row['event'] == 'settled':
            insist(active is not None and row['request_id'] == active['request_id'], 'Orphan native settlement')
            header_raw = content(row['header_ref'])
            body_raw = content(row['body_ref']) if row['body_ref'] else b''
            insist(row['header'] == len(header_raw)+row['uncertain_header'] and
                   row['body'] == len(body_raw)+row['uncertain_body'], 'Retained bytes and charged uncertainty differ')
            insist(0 <= row['uncertain_body'] <= row['body'] <= active['body_reservation'] and
                   0 <= row['uncertain_header'] <= row['header'] <= 16384, 'Invalid native exposure')
            insist(row['complete'] or row['body'] == active['body_reservation'], 'Incomplete body lost its reserved exposure')
            insist(row['headers_complete'] or row['header'] == 16384, 'Incomplete headers lost reserved exposure')
            for k in ('body','header','uncertain_body','uncertain_header'): costs[k] += row[k]
            results.append(dict(request=active, settlement=row)); active = None
        else: raise ValueError('Unexpected ledger event')
    insist(active is None and costs == receipt['costs'], 'Native ledger not settled or different costs')
    lim = receipt['limits']
    insist(costs['attempts'] <= lim['attempts'] and costs['body'] <= lim['body_bytes'] and
           costs['header'] <= lim['header_bytes'], 'Packet wire ceiling exceeded')
    return costs, results


class RetainedReader(io.RawIOBase):
    def __init__(self, record):
        self.length = record['object_bytes']; self.pos = 0; self.blocks = {}
        selected = record['selected']
        for row in record['native_ranges']:
            t = row['task']; raw = content(row['body']); hraw = content(row['header'])
            code, h = native_headers(hraw)
            insist(row['complete'] is True and code == 206 and
                   t['url'] == selected['url']+'?generation='+record['generation'] and
                   t['generation'] == h['x-goog-generation'] == record['generation'] and
                   t['etag'] == h['ETag'] == record['etag'] and
                   h['Content-Range'] == f"bytes {t['start']}-{t['end']}/{self.length}" and
                   h['Content-Length'] == str(len(raw)) and len(raw) == t['end']-t['start']+1 and
                   t['range'] == f"bytes={t['start']}-{t['end']}" and
                   t['start'] % 65536 == 0 and 0 < len(raw) <= 65536 and
                   not h['Location'] and not h['Retry-After'] and
                   h['Content-Encoding'] in (None, '', 'identity') and h['Transfer-Encoding'] is None,
                   'Cached native range identity/framing differs')
            insist(t['start'] not in self.blocks, 'Duplicate retained native block')
            self.blocks[t['start']] = raw
    def readable(self): return True
    def seekable(self): return True
    def tell(self): return self.pos
    def seek(self, distance, whence=0):
        pos = distance if whence == 0 else self.pos+distance if whence == 1 else self.length+distance
        insist(whence in (0,1,2) and 0 <= pos <= self.length, 'Invalid retained-file seek')
        self.pos = pos; return pos
    def read(self, count=-1):
        count = self.length-self.pos if count is None or count < 0 else min(count, self.length-self.pos)
        insist(0 <= count <= 64*1024**2, 'Offline HDF5 read beyond finite bound')
        out = bytearray()
        while len(out) < count:
            start = self.pos//65536*65536
            insist(start in self.blocks, 'Unfetched native bytes are unavailable, never zeros')
            part = self.blocks[start][self.pos-start:self.pos-start+count-len(out)]
            insist(part, 'Missing/truncated retained block')
            out.extend(part); self.pos += len(part)
        return bytes(out)
    def readinto(self, target):
        data = self.read(len(target)); target[:len(data)] = data; return len(data)


def attr_text(value):
    import numpy as np
    a = np.asarray(value); insist(a.size == 1, 'Scalar native metadata required')
    val = a.item()
    return val.decode() if isinstance(val, bytes) else str(val)


def verify_times(h, selected):
    import numpy as np
    init = datetime.fromisoformat(selected['issue']).replace(hour=selected['cycle_utc'],tzinfo=timezone.utc)
    expected = [('reference_time','model_initialization_time',init),
                ('time','model_output_valid_time',init+timedelta(hours=selected['lead_hours']))]
    for name, attribute, instant in expected:
        seen = []
        if attribute in h.attrs:
            value = datetime.fromisoformat(attr_text(h.attrs[attribute]).replace('_','T').replace(' UTC','+00:00').replace('Z','+00:00'))
            seen.append(value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc))
        if name in h:
            d = h[name]; insist(d.size == 1 and d.dtype.kind in 'ifu', 'Finite time coordinate required')
            parts = re.fullmatch(r'(seconds|minutes|hours) since (\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2})(?: ?(?:UTC|\+00:00))?',attr_text(d.attrs['units']))
            insist(parts is not None and ('calendar' not in d.attrs or attr_text(d.attrs['calendar']) in ('standard','gregorian','proleptic_gregorian')), 'Unknown native calendar/time units')
            val = float(np.asarray(d[()]).item()); insist(math.isfinite(val), 'Nonfinite native time')
            epoch = datetime.fromisoformat(parts[2]).replace(tzinfo=timezone.utc)
            seen.append(epoch+timedelta(seconds=val*dict(seconds=1,minutes=60,hours=3600)[parts[1]]))
        insist(seen and all(t == instant for t in seen), 'Independent UTC issue/valid time differs')


def inspect_record(record):
    import h5py
    import numpy as np
    ids = (17682474,17684066)
    reader = RetainedReader(record)
    with h5py.File(reader,'r',rdcc_nbytes=2*1024**2) as h:
        labels, flow = h['feature_id'], h['streamflow']
        insist(labels.ndim == flow.ndim == 1 and labels.shape == flow.shape and
               0 < labels.size <= 4000000 and labels.dtype.kind in 'iu' and flow.dtype.kind in 'ifu',
               'Independent native dimension/type differs')
        insist([scale.name for scale in flow.dims[0].values()] == [labels.name] ==
               record['streamflow_dimension_scales'], 'Independent named native dimension differs')
        verify_times(h,record['selected'])
        positions = {key:[] for key in ids}
        for first in range(0,labels.size,32768):
            section = labels[first:first+32768]
            for key in ids: positions[key].extend(first+int(i) for i in np.nonzero(section == key)[0])
        insist(all(len(v) == 1 for v in positions.values()), 'Independent candidate coordinates absent/duplicate')
        scale = float(np.asarray(flow.attrs.get('scale_factor',1)).item())
        offset = float(np.asarray(flow.attrs.get('add_offset',0)).item())
        insist(math.isfinite(scale) and scale > 0 and math.isfinite(offset), 'Invalid packing')
        units = attr_text(flow.attrs.get('units',''))
        insist(units in ('m3 s-1','m3/s','m^3 s^-1'), 'Unexpected discharge units')
        insist('_Unsigned' not in flow.attrs or attr_text(flow.attrs['_Unsigned']).lower() == 'false', 'Unsupported unsigned packing')
        independent = []
        for key in ids:
            index = positions[key][0]; raw = np.asarray(flow[index]).item()
            for field in ('_FillValue','missing_value'):
                if field in flow.attrs: insist(not np.any(np.asarray(flow.attrs[field]) == raw),'Missing native discharge')
            if 'valid_min' in flow.attrs: insist(raw >= np.asarray(flow.attrs['valid_min']).item(),'Packed value below minimum')
            if 'valid_max' in flow.attrs: insist(raw <= np.asarray(flow.attrs['valid_max']).item(),'Packed value above maximum')
            if 'valid_range' in flow.attrs:
                bounds=np.asarray(flow.attrs['valid_range']).reshape(-1)
                insist(len(bounds)==2 and all(math.isfinite(float(x)) for x in bounds) and bounds[0]<=bounds[1],
                       'Malformed packed valid_range')
                insist(bounds[0]<=raw<=bounds[1],'Packed value outside valid_range')
            cms = float(raw)*scale+offset
            insist(math.isfinite(cms) and cms >= 0,'Invalid native physical flow')
            independent.append(dict(feature_id=key,feature_index=index,packed_value=raw,discharge_cms=cms,
                exact_archive_match=cms == record['selected']['archived_raw_cms'],
                absolute_difference_cms=abs(cms-record['selected']['archived_raw_cms'])))
        matching = [r['feature_id'] for r in independent if r['exact_archive_match']]
        outcome = 'UNIQUE_EXACT_MATCH' if len(matching) == 1 else 'INCONCLUSIVE_TIE' if len(matching)==2 else 'NEITHER_EXACT_MATCH'
        insist(independent == record['candidates'] and matching == record['exact_match_feature_ids'] and
               outcome == record['outcome'] and scale == record['scale_factor'] and offset == record['add_offset'],
               'Independent raw decode/comparison differs')
    return dict(key=record['selected']['key'],generation=record['generation'],outcome=outcome,
                exact_match_feature_ids=matching,native_ranges=len(record['native_ranges']))


def replay(receipt_path):
    receipt = document(receipt_path)
    insist(receipt['kind'] in ('nwm_native_metadata_receipt_v1','nwm_native_pair_receipt_v1'), 'Unknown NWM receipt')
    for key in ('source_adopted','accepted_for_model_inputs','whole_archive_attribution_certified',
                'numerical_edition_qualified','historical_publication_certified','fitting_authorized',
                'article_changed','reference_results_modified'):
        insist(receipt[key] is False,'Unsupported scientific promotion')
    insist(receipt['model_fits_started'] == 0,'No model fitting permitted')
    p = json.loads(content(receipt['plan'])); a = json.loads(content(receipt['authority']))
    insist(a['kind']=='nwm_native_attribution_authorization_v1' and a['root_review_approved'] is True and
           a['plan'] == receipt['plan'] and a['sources'] == p['sources'] == receipt['sources'] and
           a['limits'] == p['limits'] == receipt['limits'] and a['phase']==p['phase'] and
           a['environment']==p['environment']==receipt['environment'] and
           p['selection']==receipt['selection'], 'Plan/authority binding differs')
    content(a['resource_authority']);content(a['resource_source'])
    for source in receipt['sources']: content(source)
    selection = json.loads(content(receipt['selection']))
    insist(selection['archive']['sha256'] == '34bf8c085190afcde6afd71a70f2644eb904f923a42d48f624cf86b94159b947', 'Wrong scalar source identity')
    costs, ledger = ledger_check(receipt)
    rows = []
    if receipt['kind'] == 'nwm_native_metadata_receipt_v1':
        insist([parent['selected'] for parent in receipt['parents']] == selection['records'][:len(receipt['parents'])],
               'Metadata selected records differ')
        for parent in receipt['parents']:
            code,h = native_headers(content(parent['header']))
            insist(code == 200 and h['x-goog-generation'] == parent['generation'] and h['ETag'] == parent['etag']
                   and h['Content-Length'] == str(parent['object_bytes']) and h['Last-Modified'] == parent['last_modified'],
                   'Independent metadata identity differs')
            insist(not h['Location'] and not h['Retry-After'] and h['Transfer-Encoding'] is None and
                   h['Content-Encoding'] in (None,'','identity'),'Metadata framing/service hold')
        if receipt['status']=='METADATA_CAPTURED_SOURCE_HELD':
            insist(len(receipt['parents'])==costs['attempts']==2 and receipt['error'] is None,
                   'Complete metadata phase needs two settled parents')
        status = 'METADATA_REPLAY_PASS_SOURCE_HELD' if receipt['status']=='METADATA_CAPTURED_SOURCE_HELD' else 'HOLD_ACCOUNTING_REPLAYED'
    else:
        insist(p['phase']=='native' and len(p['parents'])==2,'Native plan parents differ')
        content(p['metadata'])
        for record in receipt['records']:
            matches=[parent for parent in p['parents'] if parent['selected']==record['selected']]
            insist(len(matches)==1 and all(record[k]==matches[0][k] for k in ('generation','etag','object_bytes')),
                   'Native generation differs from admitted metadata')
            for ranged in record['native_ranges']:
                matching=[row for row in ledger if row['request']['request_id']==ranged['request_id']]
                insist(len(matching)==1 and all(ranged['task'][k]==matching[0]['request'][k]
                       for k in ('method','url','range')) and ranged['header']==matching[0]['settlement']['header_ref'] and
                       ranged['body']==matching[0]['settlement']['body_ref'], 'Native result and charged ledger differ')
            rows.append(inspect_record(record))
        if receipt['status'] == 'NATIVE_PAIRS_CAPTURED_SOURCE_HELD':
            insist(len(rows) == 2 and receipt['error'] is None and
                   [r['selected'] for r in receipt['records']] == selection['records'][:2], 'Two consumed native records required')
            ids = [row['request_id'] for r in receipt['records'] for row in r['native_ranges']]
            insist(sorted(ids) == list(range(1,costs['attempts']+1)), 'Native receipt does not cover every charged request')
            status = 'NATIVE_PAIR_REPLAY_PASS_SOURCE_HELD'
        else: status = 'HOLD_ACCOUNTING_AND_COMPLETE_RECORDS_REPLAYED'
    return dict(kind='independent_nwm_native_attribution_replay_v1',status=status,
        receipt=ref(receipt_path),costs=costs,records=rows,new_network_requests=0,
        producer_comparison_called=False,whole_archive_attribution_certified=False,
        historical_publication_certified=False,source_adopted=False,model_fits_started=0)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('receipt',type=Path);parser.add_argument('--output',type=Path)
    args=parser.parse_args();result=replay(args.receipt)
    if args.output:
        import source_resolution_resources as resources
        resources.save(args.output,result,packet='nwm')
    print(json.dumps(result,indent=2,sort_keys=True))


if __name__=='__main__': main()
