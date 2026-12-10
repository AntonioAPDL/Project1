#!/usr/bin/env python3
"""Bounded, offline audit of retained river cells; no statistical selection."""
import argparse
import csv
from datetime import datetime, timezone
import hashlib
import io
import json
import math
import os
from pathlib import Path
import struct

RUNTIME = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
MAX_INPUT = 128 * 1024
MAX_OUTPUT = 128 * 1024
ANCHORS = {
 'terminal_reconciliation_20261210_r01/glofas_coordinate_r01/receipt.json': '9e679681bc0e34eda9c29532393e3deb0561838eda110ae0d97532e887588801',
 'terminal_reconciliation_20261210_r01/glofas_coordinate.plan.r01.json': '504ea0df92cfc096a7342a0aef7bb2f61bad73c5860c60e36701005d1ad04396',
 'cfs_upstream_20261208_r01/basin_evidence.r03.json': 'aa5941f9298a6a4827ba57a8fc641ed993993b5b0d59ca28acf59d276b0cd20b',
 'cfs_upstream_20261208_r01/boundary_sensitivity.r01.json': 'f70483639c49a388727dfb05cf26aaaefa5efcc2855ba964bd17d359d0dfd233',
 'cfs_fixed_soil_20261208_r01/geography_sources/site.response': '3fd8355e8492a365c93212a286c70560b8ffe1b7ed2501118209615d54d7430f',
 'common_input_release_20261209_r01/source_correspondence_20261209_r01/nwm_final.r02/nwm_pair_geometry.r01.geojson': 'acca974061c9baf29f138430cd538a37a3929a7ae5c5876383d53cff019f62ed',
 'common_input_release_20261209_r01/source_correspondence_20261209_r01/nwm_final.r02/nwm_audit.r01.json': '3ac978e34ad6e19e097fbf2972a0c67fae292a57cf85b5525a5d062328031566',
}
# PCRaster directions, for rows ordered north to south, columns west to east.
D8 = {1:(1,-1), 2:(1,0), 3:(1,1), 4:(0,-1), 6:(0,1), 7:(-1,-1), 8:(-1,0), 9:(-1,1)}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()


def identity(path):
    p = Path(path)
    require(p.is_file() and not p.is_symlink() and p.stat().st_size <= MAX_INPUT, 'Compact regular evidence required')
    data = p.read_bytes()
    return dict(path=str(p.resolve()), bytes=len(data), sha256=hashlib.sha256(data).hexdigest())


def checked(ref):
    require(identity(ref['path']) == ref, 'Retained evidence identity changed')
    return Path(ref['path'])


def read(path):
    identity(path)
    return json.loads(Path(path).read_bytes())


def graph_audit(window, target, excluded=()):
    """Known contributors and unresolved frontier; missing is never ocean by default."""
    n, m = len(window), len(window[0]) if window else 0
    require(0 < n <= 9 and 0 < m <= 9 and all(len(row) == m for row in window), 'Finite rectangular routing window required')
    excluded = set(excluded)
    graph, missing = {}, set()
    for r, row in enumerate(window):
        for c, code in enumerate(row):
            require(code is None or type(code) is int and 0 <= code <= 9, 'Invalid LDD code')
            if code in (None, 0):
                missing.add((r,c))
            else:
                graph[r,c] = None if code == 5 else (r+D8[code][0], c+D8[code][1])
    require(target in graph, 'Target missing or outside region')
    require(excluded <= missing, 'Only missing nodes can have an independently documented exclusion')
    for start in graph:
        node, seen = start, set()
        while node in graph and graph[node] is not None:
            require(node not in seen, 'Directed routing cycle')
            seen.add(node)
            node = graph[node]
    selected = {target}
    while True:
        new = selected | {node for node, nxt in graph.items() if nxt in selected}
        if new == selected:
            break
        selected = new
    frontier = sorted(node for node in missing-excluded if any(max(abs(node[0]-p[0]), abs(node[1]-p[1])) <= 1 for p in selected))
    boundary = any(r in (0,n-1) or c in (0,m-1) for r,c in selected)
    node, path = target, []
    while node in graph:
        path.append(list(node))
        if graph[node] is None:
            downstream = 'PIT_CODE_5'
            break
        node = graph[node]
    else:
        downstream = 'UNRESOLVED_MISSING' if node in missing-excluded else 'DOCUMENTED_EXCLUSION' if node in excluded else 'LEAVES_RETAINED_WINDOW'
    return dict(contributors=[list(p) for p in sorted(selected)], missing_frontier=[list(p) for p in frontier],
                contributing_boundary=boundary, upstream_status='INCOMPLETE_MISSING_OR_BOUNDARY' if boundary or frontier else 'CLOSED_IN_RETAINED_GRAPH',
                downstream_path=path, downstream_end=downstream)


def canonical_join(uparea, assessments, ldd_raw, coordinate_vectors):
    """Verify nominal-index join with the inherited, explicit rounding contracts."""
    support = {}
    for axis, expected_count in [('latitude',1500), ('longitude',3600)]:
        proof = assessments[axis]
        require(proof['status'] == 'PASS' and proof['bad_count'] == 0 and proof['encoding'] == 'binary64_endpoint_step_rounding_bound', 'Qualified binary64 axis required')
        values = coordinate_vectors[axis]
        require(len(values) == expected_count, 'Complete coordinate vector required')
        origin, direction, anchor = proof['nominal_origin_centidegrees'], proof['direction'], proof['construction_anchor_index']
        require(direction in (-1,1) and anchor in (0,len(values)-1), 'Unsupported construction anchor')
        nominal = [(origin+direction*10*i)/100 for i in range(len(values))]
        neighbor = 1 if anchor == 0 else len(values)-2
        anchor_bound = 2*math.ulp(values[anchor])+2*math.ulp(nominal[anchor])
        require(abs(values[anchor]-nominal[anchor]) <= anchor_bound, 'Anchor shifted')
        step_bound = 2*math.ulp(values[anchor])+2*math.ulp(values[neighbor])+4*math.ulp(.1)
        bounds = [2*math.ulp(v)+2*math.ulp(q)+anchor_bound+abs(i-anchor)*step_bound+4*math.ulp(abs(i-anchor)*.1) for i,(v,q) in enumerate(zip(values,nominal))]
        require(all(math.isfinite(v) and abs(v-q) <= bound for v,q,bound in zip(values,nominal,bounds)), 'Coordinate construction error exceeds bound')
        require(all((b-a)*direction > 0 for a,b in zip(values,values[1:])), 'Coordinate axis not monotone')
        indices = proof['region_indices']
        require(indices == ldd_raw['row_indices' if axis == 'latitude' else 'column_indices'], 'Regional native indices disagree')
        keys = [origin+direction*10*i for i in indices]
        require(keys == proof['region_canonical_centidegrees'], 'Canonical regional keys disagree')
        require([values[i] for i in indices] == proof['region_actual'], 'Coordinate vector differs from retained assessment')
        previous = uparea['region_'+axis+'s']
        require(uparea['coordinate_support'][axis]['native_type'] == 6 and len(previous) == 9, 'Expected area binary64 regional coordinates')
        require(all(abs(v-k/100) <= 4*math.ulp(v)+2*math.ulp(k/100) for v,k in zip(previous,keys)), 'Area coordinates exceed their ULP contract')
        support[axis] = dict(indices=indices, canonical_centidegrees=keys,
            maximum_between_map_error_degrees=max(abs(v-values[i]) for v,i in zip(previous,indices)),
            bitwise_equal=previous == [values[i] for i in indices])
    return support


def geometry_summary(payload):
    from pyproj import CRS, Transformer
    from shapely.geometry import shape
    from shapely.ops import transform
    require(payload['crs'] == 'EPSG:4326' and payload['gauge_id'] == 'USGS-11160500', 'Wrong basin CRS or station')
    geom = shape(payload['geometry'])
    require(geom.is_valid and not geom.is_empty and geom.geom_type in ('Polygon','MultiPolygon') and not geom.has_z, 'Invalid basin geometry; repair is not authorized')
    require(-123 < geom.bounds[0] < geom.bounds[2] < -121 and 36 < geom.bounds[1] < geom.bounds[3] < 38, 'Geometry outside fixed local scope')
    project = Transformer.from_crs('EPSG:4326', CRS.from_proj4('+proj=laea +lat_0=37.0443931 +lon_0=-122.072464 +datum=WGS84 +units=m'), always_xy=True)
    metric = transform(project.transform, geom)
    return geom, metric, project, dict(definition=payload['definition'], geometry_type=geom.geom_type,
        connected_components=len(geom.geoms) if hasattr(geom,'geoms') else 1, valid=True,
        area_km2=metric.area/1e6, bounds=list(geom.bounds), gauge_specific_boundary_certified=False,
        role='CONTEXT_ONLY' if payload['definition'] == 'unsplit_context_whole_local_catchment_included' else 'SENSITIVITY_NOT_A_QUALIFIED_OUTLET_BASIN')


def audit(runtime=RUNTIME):
    from pyproj import Geod, Transformer
    from shapely.geometry import Point, box, shape
    from shapely.ops import transform
    import pyproj
    import shapely
    runtime = Path(runtime).resolve()
    evidence, objects = {}, {}
    for rel, digest in ANCHORS.items():
        ref = identity(runtime/rel)
        require(ref['sha256'] == digest, 'Fixed retained anchor changed: '+rel)
        evidence[rel] = ref
        objects[rel] = read(ref['path'])
    plan = objects['terminal_reconciliation_20261210_r01/glofas_coordinate.plan.r01.json']
    receipt = objects['terminal_reconciliation_20261210_r01/glofas_coordinate_r01/receipt.json']
    require(receipt['status'] == 'NOMINAL_GRID_AND_NATIVE_REGION_VERIFIED_PHYSICAL_CORRESPONDENCE_REQUIRES_REVIEW', 'Parent numerical scope differs')
    for ref in receipt['retained_evidence']:
        checked(ref)
        evidence[Path(ref['path']).name] = ref
    def item(name):
        return read(checked(evidence[name]))
    uparea = plan['parent']['uparea']
    checked(uparea['region_raw']); checked(uparea['coordinate_raw_cuts'])
    evidence['area_raw'] = uparea['region_raw']; evidence['area_coordinate_cuts'] = uparea['coordinate_raw_cuts']
    native_areas = struct.unpack('>81f', checked(uparea['region_raw']).read_bytes())
    areas = uparea['region_values']
    require(len(areas) == 9 and all(len(row) == 9 for row in areas), 'Area region must be 9 by 9')
    require(all((v is None and raw < 0) or v == raw for row, rawrow in zip(areas,[native_areas[i:i+9] for i in range(0,81,9)]) for v,raw in zip(row,rawrow)), 'Original area bytes differ')
    layout = item('ldd.layout.json')
    vectors = {}
    for axis in ('latitude','longitude'):
        require(layout['coordinates'][axis]['dtype'] == '<f8', 'Expected retained little-endian double coordinates')
        raw = checked(evidence[axis+'.decoded_vector.bin']).read_bytes()
        vectors[axis] = struct.unpack('<'+'d'*(len(raw)//8),raw)
    raw_ldd, ldd = item('ldd.raw_region.json'), item('ldd.decoded_region.json')
    require(raw_ldd['original_integer_values'] == ldd['original_integer_values'], 'Original routing values disagree')
    require(ldd['region_values'] == [[None if v == 0 else v for v in row] for row in raw_ldd['original_integer_values']], 'Native missing-mask mapping differs')
    require([[v is None for v in row] for row in areas] == [[v is None for v in row] for row in ldd['region_values']], 'Area and routing masks differ')
    join = canonical_join(uparea,item('coordinate.assessments.json'),raw_ldd,vectors)
    site = objects['cfs_fixed_soil_20261208_r01/geography_sources/site.response']['features']
    require(len(site) == 1 and site[0]['id'] == 'USGS-11160500' and site[0]['properties']['comid'] == 17682474, 'Gauge/mainstem identity changed')
    gauge = Point(site[0]['geometry']['coordinates'])
    require(list(gauge.coords)[0] == (-122.072464,37.0443931), 'Gauge coordinate changed')
    sensitivity = objects['cfs_upstream_20261208_r01/boundary_sensitivity.r01.json']
    variants = {}
    for key, value in sensitivity['variants'].items():
        ref = value['payload']; payload = read(checked(ref)); evidence['basin_'+key] = ref
        variants[key] = geometry_summary(payload)
    context, metric, project, context_report = variants['whole_local_included']
    nwm = objects['common_input_release_20261209_r01/source_correspondence_20261209_r01/nwm_final.r02/nwm_pair_geometry.r01.geojson']
    require(nwm['crs']['properties']['name'] == 'urn:ogc:def:crs:EPSG::4269', 'NWM geometry CRS changed')
    reach_transform = Transformer.from_crs('EPSG:4269','EPSG:4326',always_xy=True)
    reaches = {f['properties']['ID']:transform(reach_transform.transform,shape(f['geometry'])) for f in nwm['features'] if f['properties']['source_layer'] == 'nwm_reaches_conus'}
    require(set(reaches) == {17682474,17684066} and all(g.is_valid and not g.is_empty for g in reaches.values()), 'NWM contextual pair invalid')
    geod = Geod(ellps='WGS84'); candidates, decreases = [], []
    for r in range(9):
        for c in range(9):
            lat, lon = join['latitude']['canonical_centidegrees'][r]/100, join['longitude']['canonical_centidegrees'][c]/100
            footprint = box(lon-.05,lat-.05,lon+.05,lat+.05)
            projected = transform(project.transform,footprint)
            overlap = metric.intersection(projected).area/1e6
            valid = areas[r][c] is not None
            routing = graph_audit(ldd['region_values'],(r,c)) if valid else None
            if valid and ldd['region_values'][r][c] != 5:
                dr,dc = D8[ldd['region_values'][r][c]]; nr,nc = r+dr,c+dc
                if 0 <= nr < 9 and 0 <= nc < 9 and areas[nr][nc] is not None and areas[nr][nc] < areas[r][c]:
                    decreases.append([r,c,nr,nc])
            stage = 'INITIAL_3X3' if abs(r-4) <= 1 and abs(c-4) <= 1 else 'EXPANDED_9X9_CONTEXT'
            anchor_hit = footprint.intersects(reaches[17682474])
            reason = 'NATIVE_MISSING' if not valid else 'GAUGE_REACH_ANCHOR_IN_FOOTPRINT' if anchor_hit else 'CONTEXT_BASIN_INTERSECTION_ONLY' if overlap > 0 else 'OUTSIDE_RETAINED_GAUGE_BASIN_AND_REACH_CONTEXT'
            candidates.append(dict(row=r,column=c,native_row=raw_ldd['row_indices'][r],native_column=raw_ldd['column_indices'][c],
                latitude=lat,longitude=lon,stage=stage,screen_reason=reason,physical_selection=False,
                gauge_distance_km=geod.inv(gauge.x,gauge.y,lon,lat)[2]/1000,contains_nominal_gauge=footprint.covers(gauge),
                intersects_gauge_reach_anchor=anchor_hit,context_basin_overlap_km2=overlap,
                nominal_footprint_geodesic_km2=abs(geod.geometry_area_perimeter(footprint)[0])/1e6,
                upstream_area_km2=areas[r][c]/1e6 if valid else None,
                upstream_to_rounded_station_area_ratio=areas[r][c]/1e6/(106*2.589988110336) if valid else None,
                ldd=ldd['region_values'][r][c],routing=routing))
    initial = [v for v in candidates if v['stage'] == 'INITIAL_3X3']
    reports = {name:value[3] for name,value in variants.items()}
    nwm_report = objects['common_input_release_20261209_r01/source_correspondence_20261209_r01/nwm_final.r02/nwm_audit.r01.json']
    report = dict(kind='retained_river_correspondence_audit_v1',recorded_utc=datetime.now(timezone.utc).isoformat(),
        status='OFFLINE_ATLAS_VERIFIED_PHYSICAL_CORRESPONDENCE_HELD',evidence=evidence,coordinate_join=join,
        native_area_decreases_along_known_edges=decreases,gauge=site[0],basin_variants=reports,
        candidate_rule=dict(fixed_before_score_comparisons=True,already_observed_static_areas=True,initial_candidates=9,
            retained_atlas_cells=81,expansion_reason='Independent contextual basin extends north to37.260315402 beyond3x3northbound37.2; whole9x9retained atlas inspected, no additional download',
            selected_cell=None,ranked_by_scores=False,area_only_selection_forbidden=True),
        summary=dict(valid_native_cells=sum(v['ldd'] is not None for v in candidates),initial_valid_native_cells=sum(v['ldd'] is not None for v in initial),
            nominal_gauge_footprints=[[v['row'],v['column']] for v in candidates if v['contains_nominal_gauge']],
            gauge_reach_anchor_footprints=[[v['row'],v['column']] for v in candidates if v['intersects_gauge_reach_anchor']],
            initial_context_overlap_cells=[[v['row'],v['column']] for v in initial if v['context_basin_overlap_km2'] > 0],
            extended_context_overlap_cells=[[v['row'],v['column']] for v in candidates if v['stage'] != 'INITIAL_3X3' and v['context_basin_overlap_km2'] > 0]),
        candidates=candidates,nwm_context=dict(reaches=nwm_report['geometry']['reaches'],production_versions_certified=False,
            scope='Retainedv3geometryonly; gauge anchor671m segment doesnot recover whole named mainstem or historicalproduction graph'),
        next_smallest_evidence=['Qualified gauge-position-specific upstream basin and independently traced named mainstem; current contextual polygon is unsplit.',
            'Pre-v4 model river identity or channel/subcatchment overlay tying the frozen or alternative cell to the gauge mainstem, with documented zero-mask meaning.',
            'NWMv2.0/v2.1 RouteLink or gaugecrosswalk records for17682474and17684066, plus native scalar-archive feature identity.'],
        source_adopted=False,historical_edition_certified=False,historical_publication_certified=False,
        network_requests=0,model_fits_started=0,article_changed=False,reference_results_modified=False,
        environment=dict(pyproj=pyproj.__version__,shapely=shapely.__version__))
    require(not decreases, 'Native upstream area decreases along known routed edge')
    return report, context, reaches


def map_svg(report, basin, reaches):
    """Small geographic diagram; metres/areas are calculated outside this display."""
    from shapely.geometry import Polygon
    origin, scale, coslat = (-122.5,37.5), 750., math.cos(math.radians(37.05))
    def xy(lon,lat): return ((lon-origin[0])*scale*coslat+30,(origin[1]-lat)*scale+30)
    def line(points,color,width=1,fill='none'):
        return '<polyline points="'+' '.join('%.3f,%.3f'%xy(x,y) for x,y in points)+'" stroke="'+color+'" stroke-width="'+str(width)+'" fill="'+fill+'"/>'
    parts=['<svg xmlns="http://www.w3.org/2000/svg" width="650" height="760" viewBox="0 0 650 760"><rect width="650" height="760" fill="white"/>']
    for poly in [basin] if isinstance(basin,Polygon) else basin.geoms:
        parts.append(line(poly.exterior.coords,'#555',1,'#eee'))
    for v in report['candidates']:
        x,y = xy(v['longitude'],v['latitude']); color='#999' if v['ldd'] is None else '#246'
        parts.append(line([(v['longitude']-.05,v['latitude']-.05),(v['longitude']-.05,v['latitude']+.05),
             (v['longitude']+.05,v['latitude']+.05),(v['longitude']+.05,v['latitude']-.05),(v['longitude']-.05,v['latitude']-.05)],'#ddd',.4))
        parts.append('<circle cx="%.3f" cy="%.3f" r="2" fill="%s"/>'%(x,y,color))
        if v['ldd'] is not None:
            parts.append('<text x="%.3f" y="%.3f" font-size="8">%.1f / %d</text>'%(x+3,y-4,v['upstream_area_km2'],v['ldd']))
            if v['ldd'] != 5:
                dr,dc=D8[v['ldd']];parts.append(line([(v['longitude'],v['latitude']),(v['longitude']+dc*.035,v['latitude']-dr*.035)],'#abc'))
    for rid,geom in reaches.items():
        for segment in geom.geoms if hasattr(geom,'geoms') else [geom]:
            parts.append(line(segment.coords,'#027' if rid==17682474 else '#b60',2))
    lon,lat=report['gauge']['geometry']['coordinates'];x,y=xy(lon,lat)
    parts.append('<circle cx="%.3f" cy="%.3f" r="4" fill="#c22"/>'%(x,y))
    for i,text in enumerate(['Retained 9 x 9 GloFAS atlas; geographic display (WGS84)',
          'Labels: upstream km2 / LDD. Gray: unresolved native missing.',
          'Gray polygon: unsplit basin context. Red: USGS11160500.',
          'Blue/orange: v3 NWM gauge/bootstrap reach context only.',
          'No cell selected. Physical correspondence remains held.']):
        parts.append('<text x="20" y="%d" font-family="sans-serif" font-size="11">%s</text>'%(700+i*13,text))
    parts.append('</svg>')
    return ''.join(parts).encode()


def write_outputs(root, report, svg):
    root=Path(root)
    fields=['row','column','native_row','native_column','latitude','longitude','stage','screen_reason','upstream_area_km2','ldd','context_basin_overlap_km2','contains_nominal_gauge','intersects_gauge_reach_anchor']
    stream=io.StringIO();writer=csv.DictWriter(stream,fieldnames=fields,extrasaction='ignore');writer.writeheader();writer.writerows(report['candidates'])
    blobs={'audit.json':encoded(report),'candidates.csv':stream.getvalue().encode(),'atlas.svg':svg}
    require(sum(map(len,blobs.values())) <= MAX_OUTPUT-4096,'Combined atlas output exceeds fixed128KiB allocation')
    root.mkdir(parents=False,exist_ok=False)
    for name,data in blobs.items():
        with (root/name).open('xb') as handle:
            handle.write(data);handle.flush();os.fsync(handle.fileno())
    manifest=dict(kind='retained_river_correspondence_output_v1',files=[identity(root/name) for name in blobs],
                  total_payload_bytes=sum(map(len,blobs.values())),source=identity(__file__))
    with (root/'manifest.json').open('xb') as handle:
        handle.write(encoded(manifest));handle.flush();os.fsync(handle.fileno())
    require(sum(p.stat().st_size for p in root.iterdir()) <= MAX_OUTPUT,'Final atlas retention exceeds allocation')
    return manifest


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime-root',type=Path,default=RUNTIME)
    parser.add_argument('--output-root',type=Path,required=True)
    args=parser.parse_args()
    import physical_input_resources as resources
    require(args.output_root == resources.ROOT/'atlas','Exact prospective atlas allocation required')
    with resources.packet_lock():
        resources.guard(MAX_OUTPUT,packet='atlas')
        report,basin,reaches=audit(args.runtime_root)
        manifest=write_outputs(args.output_root,report,map_svg(report,basin,reaches))
        resources.guard(packet='atlas')
    print(json.dumps(dict(status=report['status'],summary=report['summary'],output=str(args.output_root),bytes=manifest['total_payload_bytes']),sort_keys=True))


if __name__=='__main__': main()
