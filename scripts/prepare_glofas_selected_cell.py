#!/usr/bin/env python3
"""Extract only the selected and old GloFAS points from retained local GRIBs.

Pairing against all existing values controls time/member/grid interpretation.
No network, national array, nearest-valid fallback, rescaling or fitting.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
import csv
from datetime import date, timedelta
import hashlib
import json
import math
from pathlib import Path
import zipfile

ROOT = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
RELEASE = ROOT/'common_input_candidate_20261215_r01/release.json'
AUDIT = ROOT/'common_input_release_20261209_r01/independent_input_20261209_r01/hydrological_sources.r04/audit.json'


def need(ok, text):
    if not ok:
        raise ValueError(text)


def ref(path):
    path = Path(path).resolve(strict=True); raw = path.read_bytes()
    return dict(path=str(path), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def checked(r):
    need(ref(r['path']) == r, 'Native source identity changed')
    return Path(r['path'])


def values(g, cache):
    import eccodes as ec
    need(ec.codes_get(g, 'shortName') == 'dis24' and ec.codes_get(g, 'units') == 'm**3 s**-1',
         'Unexpected discharge field or units')
    keys = ['Ni','Nj','latitudeOfFirstGridPointInDegrees','longitudeOfFirstGridPointInDegrees',
            'latitudeOfLastGridPointInDegrees','longitudeOfLastGridPointInDegrees',
            'iScansNegatively','jScansPositively','jPointsAreConsecutive','alternativeRowScanning']
    signature = tuple(ec.codes_get(g, k) for k in keys)
    if signature not in cache:
        lat = ec.codes_get_array(g, 'latitudes'); lon = ec.codes_get_array(g, 'longitudes')
        indices = []
        for target in [(37.05, -122.05), (37.05, -122.15)]:
            matches = [i for i, (a,b) in enumerate(zip(lat,lon))
                       if abs(a-target[0]) < 1e-8 and abs((b+180)%360-180-target[1]) < 1e-8]
            need(len(matches) == 1, 'Both exact fixed cells must exist; no nearest-cell fallback')
            indices.append(matches[0])
        cache[signature] = indices
    result = [float(v) for v in ec.codes_get_elements(g, 'values', cache[signature])]
    need(all(math.isfinite(v) and 0 <= v < 1e20 for v in result), 'Missing/invalid selected discharge')
    return result


def messages(raw):
    offset = 0
    while offset < len(raw):
        need(raw[offset:offset+4] == b'GRIB', 'Historical payload is not contiguous GRIB')
        edition = raw[offset+7]
        need(edition in (1,2), 'Unsupported GRIB edition')
        length = int.from_bytes(raw[offset+4:offset+7] if edition == 1 else raw[offset+8:offset+16], 'big')
        need(length >= 12 and offset+length <= len(raw) and raw[offset+length-4:offset+length] == b'7777',
             'Truncated GRIB message')
        yield raw[offset:offset+length]
        offset += length


def extract_history(task):
    import eccodes as ec
    source, target = task
    rows = list(csv.DictReader(checked(source).open()))
    rows = [r for r in rows if r['date'] >= '1993-01-01']
    grouped = {}
    for row in rows:
        grouped.setdefault(row['source_zip'], {})[row['date']] = row
    output, native, count, largest = [], [], 0, 0.
    cache = {}
    for archive, wanted in sorted(grouped.items()):
        need(Path(archive).stat().st_size < 2*1024**2, 'Historical ZIP exceeds bounded local size')
        native.append(ref(archive))
        found = {}
        with zipfile.ZipFile(archive) as z:
            files = [i for i in z.infolist() if i.filename.endswith(('.grib','.grib2'))]
            need(len(files) == 1 and files[0].file_size <= 2*1024**2, 'Require one bounded historical GRIB')
            raw = z.read(files[0])
        for message in messages(raw):
            g = ec.codes_new_from_message(message)
            try:
                day = str(ec.codes_get(g, 'dataDate')); day = f'{day[:4]}-{day[4:6]}-{day[6:8]}'
                if day not in wanted:
                    continue
                need(day not in found and ec.codes_get(g,'dataTime') == 0 and
                     ec.codes_get(g,'startStep') == 0 and ec.codes_get(g,'endStep') == 24 and
                     ec.codes_get(g,'stepUnits') == 1,
                     'Historical date duplicated or temporal label changed')
                old, new = values(g, cache)
                error = abs(old-float(wanted[day]['value']))
                need(error <= 1e-10, 'Old-cell historical parity failed')
                largest = max(largest, error); found[day] = new; count += 1
            finally:
                ec.codes_release(g)
        need(set(found) == set(wanted), 'Historical archive omits required dates')
        for day in sorted(wanted):
            output.append(dict(date=day, value=found[day], source_id=wanted[day]['source_id'], source_zip=archive))
    output.sort(key=lambda x:x['date'])
    dates = [r['date'] for r in output]
    start, end = date.fromisoformat(dates[0]), date.fromisoformat(dates[-1])
    need(dates == [(start+timedelta(days=i)).isoformat() for i in range((end-start).days+1)],
         'Selected history calendar is incomplete')
    with Path(target).open('w') as stream:
        writer = csv.DictWriter(stream,fieldnames=['date','value','source_id','source_zip'])
        writer.writeheader(); writer.writerows(output)
    return dict(role='history', source=source, output=ref(target), rows=count,
                old_cell_maximum_error=largest, native_sources=native, exact_cells_verified=True)


def extract_forecast(task):
    import eccodes as ec
    native, old_matrix, origin, target = task
    checked(native); expected = list(csv.DictReader(checked(old_matrix).open()))
    header = list(expected[0]); need(len(header) == 52, 'Expected 51-member forecast table')
    origin_date = date.fromisoformat(origin)
    days = [(origin_date+timedelta(days=i)).isoformat() for i in range(1,29)]
    need([r[header[0]] for r in expected] == days, 'Existing matrix target calendar differs')
    out, cache, largest = {}, {}, 0.
    with Path(native['path']).open('rb') as stream:
        while True:
            g = ec.codes_grib_new_from_file(stream)
            if g is None:
                break
            try:
                issue = str(ec.codes_get(g,'dataDate')); issue = f'{issue[:4]}-{issue[4:6]}-{issue[6:8]}'
                need(issue == origin and ec.codes_get(g,'dataTime') == 0 and ec.codes_get(g,'stepUnits') == 1,
                     'Forecast issue/cycle/units changed')
                end, start = ec.codes_get(g,'endStep'), ec.codes_get(g,'startStep')
                need(end-start == 24, 'Forecast is not a 24-hour discharge interval')
                day = (origin_date+timedelta(hours=end)-timedelta(days=1)).isoformat()
                if day not in days:
                    continue
                member = int(ec.codes_get(g,'perturbationNumber'))
                need(0 <= member <= 50 and (day,member) not in out, 'Duplicate/invalid member target')
                old, new = values(g, cache)
                error = abs(old-float(expected[days.index(day)][header[member+1]]))
                need(error <= 1e-10, 'Old-cell forecast parity failed')
                largest = max(largest,error); out[(day,member)] = new
            finally:
                ec.codes_release(g)
    need(len(out) == 28*51, 'Incomplete selected forecast')
    with Path(target).open('w') as stream:
        writer = csv.writer(stream); writer.writerow(header)
        for day in days:
            writer.writerow([day]+[out[(day,m)] for m in range(51)])
    return dict(role='forecast', origin=origin, native_sources=[native], source=old_matrix,
                output=ref(target), member_days=len(out), old_cell_maximum_error=largest,
                exact_cells_verified=True)


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--decision',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True);args=parser.parse_args()
    decision=json.loads(args.decision.read_text())
    need(decision['selected_cell'] == [37.05,-122.15] and decision['forecast_scores_used'] is False,
         'Require the completed static geographic decision')
    need(not args.output.exists(), 'Fresh paired-extraction output required')
    args.output.mkdir(parents=True); (args.output/'forecasts').mkdir()
    release=json.loads(RELEASE.read_text());audit=json.loads(AUDIT.read_text())
    sources={}
    for origin,m in release['origins'].items():
        source=m['hydrological_sources']['glofas']['history']; sources[source['path']]=source
    history_tasks=[(r,str(args.output/Path(r['path']).name)) for r in sources.values()]
    forecast_tasks=[]
    for row in audit['rows']:
        if row['source_id'] == 'glofas_discharge':
            o=row['origin'];forecast_tasks.append((row['native_support']['native_grib'],
                release['origins'][o]['hydrological_sources']['glofas']['forecast'],o,
                str(args.output/'forecasts'/f'{o}.csv')))
    need(len(forecast_tasks)==51 and len(history_tasks)==2, 'Required source coverage differs')
    with ProcessPoolExecutor(max_workers=2) as pool:
        history=list(pool.map(extract_history,history_tasks))
        forecasts=list(pool.map(extract_forecast,forecast_tasks))
    report=dict(kind='glofas_paired_selected_cell_inputs_v1',schema_version=1,
        status='PASS_PAIRED_LOCAL_EXTRACTION',decision=ref(args.decision),base_release=ref(RELEASE),
        native_audit=ref(AUDIT),old_cell=[37.05,-122.05],selected_cell=[37.05,-122.15],
        history=history,forecasts=forecasts,code=ref(__file__),workers=2,
        field='dis24',units='m3/s',history_day_labels='Preserve existing component dataDate labels',
        forecast_day_labels='Actual UTC 24h interval start; targets T+1..T+28',
        old_cell_parity_tolerance_cms=1e-10,network_requests=0,model_fits_started=0,
        article_changed=False,authoritative_release_overwritten=False,fitting_authorized=False)
    (args.output/'report.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
    print(json.dumps(dict(status=report['status'],histories=len(history),forecast_origins=len(forecasts),
        history_rows=sum(r['rows'] for r in history),forecast_member_days=sum(r['member_days'] for r in forecasts))))


if __name__ == '__main__':
    main()
