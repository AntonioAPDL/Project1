#!/usr/bin/env python3
"""Offline local cell decision from retained pre-v4 maps; no forecast scores.

Known contributors are model-cell footprints, not an exact gauge delineation.
The decision selects a preparation location; it grants no source or fit approval.
"""
import argparse
import csv
import hashlib
import json
from pathlib import Path

RUNTIME = Path('/data/muscat_data/jaguir26/project1_ucsc_phd_runtime')
STAGE = RUNTIME/'common_input_release_20261209_r01/source_correspondence_20261209_r01'
UPAREA = RUNTIME/'common_input_release_20261209_r01/source_qualification_20261210_r01/glofas_coherent_r01/receipt.json'
LDD = RUNTIME/'terminal_reconciliation_20261210_r01/glofas_coordinate_r01/receipt.json'
SPATIAL = STAGE/'glofas_spatial.r01.json'
OFFSETS = {1: (1, -1), 2: (1, 0), 3: (1, 1), 4: (0, -1),
           6: (0, 1), 7: (-1, -1), 8: (-1, 0), 9: (-1, 1)}


def require(ok, text):
    if not ok:
        raise ValueError(text)


def ref(path):
    path = Path(path).resolve(strict=True)
    require(path.is_file() and path.stat().st_size < 2*1024**2, 'Small regular evidence required')
    data = path.read_bytes()
    return dict(path=str(path), bytes=len(data), sha256=hashlib.sha256(data).hexdigest())


def read(reference):
    require(ref(reference['path']) == reference, 'Retained evidence identity changed')
    return json.loads(Path(reference['path']).read_text())


def contributors(values, target):
    """Reverse known D8 links; reject cycles, preserve unknown coastal support."""
    nr, nc = len(values), len(values[0])
    require(all(len(row) == nc for row in values), 'Ragged routing grid')
    reverse = {}
    for i, row in enumerate(values):
        for j, value in enumerate(row):
            require(value is None or type(value) is int and 1 <= value <= 9, 'Invalid D8 value')
            if value in OFFSETS:
                di, dj = OFFSETS[value]
                reverse.setdefault((i+di, j+dj), []).append((i, j))
    require(values[target[0]][target[1]] is not None, 'Target is missing')
    active, done = set(), set()

    def visit(cell):
        require(cell not in active, 'Routing cycle')
        if cell in done:
            return
        active.add(cell)
        for parent in reverse.get(cell, []):
            visit(parent)
        active.remove(cell)
        done.add(cell)
    visit(target)
    edge = any(i in (0, nr-1) or j in (0, nc-1) for i, j in done)
    unknown = any(0 <= i+di < nr and 0 <= j+dj < nc and values[i+di][j+dj] is None
                  for i, j in done for di, dj in OFFSETS.values())
    return sorted(done), edge, unknown


def unanimous_candidate(rows):
    """Require the same unique geometry/area winner in every boundary case."""
    choices = []
    for case in sorted({row['boundary_case'] for row in rows}):
        subset = [row for row in rows if row['boundary_case'] == case]
        area = min(row['relative_area_error'] for row in subset)
        overlap = max(row['known_support_IoU'] for row in subset)
        both = [row['cell_id'] for row in subset
                if row['relative_area_error'] == area and row['known_support_IoU'] == overlap]
        if len(both) != 1:
            return None
        choices.append(both[0])
    return choices[0] if len(set(choices)) == 1 else None


def run(out):
    from pyproj import Geod, Transformer
    from shapely.geometry import box, shape, mapping
    from shapely.ops import transform, unary_union
    import pyogrio
    out = Path(out)
    require(not out.exists(), 'Require a fresh output directory')
    up_ref, ldd_ref, geo_ref = ref(UPAREA), ref(LDD), ref(SPATIAL)
    require(up_ref['sha256'] == '1dc632f79c12499084728039c3f20214ab357c63dd92c71f70b0a225b6328913' and
            ldd_ref['sha256'] == '9e679681bc0e34eda9c29532393e3deb0561838eda110ae0d97532e887588801',
            'Require the retained native map receipts')
    up = read(up_ref)['products'][0]['native']
    ldd_receipt = read(ldd_ref)
    ldd = read(ldd_receipt['native_region'])['region_values']
    geo = read(geo_ref)
    require(up['fixed_scalar'] == 98720064 and ldd[4][4] == 2 and
            len(ldd) == len(up['region_values']) == 9, 'Fixed map or region changed')
    variants = [r for r in geo['evidence_bindings'] if Path(r['path']).name in {
        'basin_evidence.r03.json', 'boundary_variant_unqualified_local_replacement.r01.json',
        'boundary_variant_whole_local_removed.r01.json'}]
    require(len(variants) == 3, 'Require all three retained boundary contexts')
    basins = [(Path(r['path']).stem, read(r)) for r in variants]
    project = Transformer.from_crs('EPSG:4326', 'EPSG:5070', always_xy=True).transform
    geod = Geod(ellps='WGS84')
    gauge_area = ldd_receipt['physical']['gauge_area_context_km2']
    gauge = (-122.072464, 37.0443931)
    supports, rows = {}, []
    for i in range(3, 6):
        for j in range(3, 6):
            area = up['region_values'][i][j]
            if area is None or ldd[i][j] is None:
                continue
            cells, edge, missing = contributors(ldd, (i, j))
            lon, lat = round(up['region_longitudes'][j], 2), round(up['region_latitudes'][i], 2)
            polygons = [box(up['region_longitudes'][c]-.05, up['region_latitudes'][r]-.05,
                            up['region_longitudes'][c]+.05, up['region_latitudes'][r]+.05)
                        for r, c in cells]
            footprint = unary_union(polygons)
            projected = transform(project, footprint)
            cell_id = f'{lat:.2f},{lon:.2f}'
            supports[cell_id] = footprint
            _, _, distance = geod.inv(*gauge, lon, lat)
            for case, payload in basins:
                basin = transform(project, shape(payload['geometry']))
                intersection = basin.intersection(projected).area
                rows.append(dict(cell_id=cell_id, latitude=lat, longitude=lon,
                    boundary_case=case, distance_km=distance/1000,
                    native_upstream_area_km2=area/1e6, relative_area_error=abs(area/1e6-gauge_area)/gauge_area,
                    known_contributor_count=len(cells), boundary_contributor_present=edge,
                    missing_adjacent_support=missing, known_support_IoU=intersection/basin.union(projected).area,
                    basin_context_covered=intersection/basin.area,
                    known_support_inside_context=intersection/projected.area))
    choice = unanimous_candidate(rows)
    require(choice == '37.05,-122.15', 'No expected unanimous local geographic choice; review required')
    # This is a new small local contextual query, not a reread of national arrays.
    nwm_plan_ref = ref(STAGE/'nwm_plan.r02.json')
    nwm_plan = read(nwm_plan_ref)
    gdb = Path(nwm_plan['hydrofabric']['path'])
    inventory = nwm_plan['hydrofabric']['components']
    for item in inventory:
        stat = (gdb/item['name']).stat()
        require((stat.st_size, stat.st_mtime_ns, stat.st_ino) ==
                (item['bytes'], item['mtime_ns'], item['inode']), 'Retained vector context changed')
    geometry = shape(basins[0][1]['geometry'])
    rivers = pyogrio.read_dataframe(gdb, layer='nwm_reaches_conus', bbox=geometry.bounds,
                                   columns=['ID'], max_features=501)
    require(0 < len(rivers) <= 500 and str(rivers.crs) == 'EPSG:4269', 'Bounded river query failed')
    rivers = rivers.to_crs('EPSG:4326')
    river_json = rivers.to_json().encode()
    require(len(river_json) <= 1024**2, 'Local vector output exceeds 1 MiB')
    out.mkdir(parents=True)
    (out/'river_context.geojson').write_bytes(river_json)
    with (out/'local_candidates.csv').open('w') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader(); writer.writerows(rows)
    draw(out/'spatial_comparison.pdf', basins, supports, rivers, gauge, rows, choice)
    decision = dict(kind='glofas_static_cell_preparation_decision_v1', schema_version=1,
        status='SELECT_WESTERN_CELL_FOR_PAIRED_INPUT_PREPARATION',
        prior_cell=[37.05, -122.05], selected_cell=[37.05, -122.15], grid_scope='pre-v4 0.1 degree',
        selection_rule='Same unique best known-support IoU and smallest drainage-area error across all three retained boundary contexts, within the fixed immediate 3x3 neighborhood; geographic judgment retains coarse-grid limitations.',
        selected_known_contributors=contributors(ldd, (4, 3))[0],
        evidence=[up_ref, ldd_ref, geo_ref, nwm_plan_ref]+variants+[ldd_receipt['native_region']],
        candidate_rows=rows, local_river_features=len(rivers),
        river_context_scope='Retained NWM v3 geometry as present-day geographic context, not historical GloFAS channel certification.',
        limitations=['Basin contexts are approximate outlet-boundary variants.',
          'Known contributor footprints do not prove complete routed catchment closure; adjacent missing cells remain recorded.',
          'Selected model outlet is displaced approximately 6.9 km from the gauge; exact gauge-catchment equality is not claimed.',
          'No full-data model performance, posterior accuracy or historical publication claim follows.'],
        outputs=[ref(out/name) for name in ['river_context.geojson','local_candidates.csv','spatial_comparison.pdf']],
        code=ref(__file__), forecast_scores_used=False, network_requests=0,
        authoritative_input_release_changed=False, source_adopted=False,
        fitting_authorized=False, model_fits_started=0, article_changed=False)
    (out/'decision.json').write_text(json.dumps(decision, indent=2, sort_keys=True)+'\n')
    print(json.dumps(dict(status=decision['status'], selected_cell=decision['selected_cell'],
                         candidates=len(supports), boundary_contexts=len(basins), river_features=len(rivers))))


def draw(path, basins, supports, rivers, gauge, rows, choice):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(1, 2, figsize=(12, 7))
    for ax, cell in zip(axes, ['37.05,-122.05', choice]):
        rivers.plot(ax=ax, color='#6791ad', linewidth=.5)
        for _, payload in basins:
            geom = __import__('shapely.geometry', fromlist=['shape']).shape(payload['geometry'])
            for part in [geom] if geom.geom_type == 'Polygon' else geom.geoms:
                ax.plot(*part.exterior.xy, color='black', linewidth=.8, alpha=.6)
        support = supports[cell]
        for part in [support] if support.geom_type == 'Polygon' else support.geoms:
            ax.fill(*part.exterior.xy, color='#e5a64d', alpha=.25)
            ax.plot(*part.exterior.xy, color='#ad6a00', linewidth=1.8)
        lat, lon = map(float, cell.split(','))
        ax.scatter([gauge[0]], [gauge[1]], marker='*', color='crimson', s=130, zorder=5, label='USGS gauge')
        ax.scatter([lon], [lat], marker='s', color='#ad6a00', s=35, zorder=5, label='Model outlet')
        row = next(r for r in rows if r['cell_id'] == cell and r['boundary_case'] == 'basin_evidence.r03')
        ax.set_title(('Current cell' if cell != choice else 'Selected preparation cell')+
                     f'\n{lat:.2f} N, {abs(lon):.2f} W; {row["native_upstream_area_km2"]:.1f} km²')
        north = max(__import__('shapely.geometry', fromlist=['shape']).shape(p['geometry']).bounds[3]
                    for _, p in basins)
        ax.set_xlim(-122.23, -121.98); ax.set_ylim(36.99, north+.01)
        ax.set_aspect(1/.798); ax.set_xlabel('Longitude'); ax.set_ylabel('Latitude')
        ax.text(.02, .02, f'Known support covers {row["basin_context_covered"]:.1%} of basin context\n'
                f'Area error {row["relative_area_error"]:.1%}; outlet distance {row["distance_km"]:.2f} km',
                transform=ax.transAxes, fontsize=9, bbox=dict(facecolor='white', alpha=.9))
    axes[0].legend(loc='upper right', fontsize=9)
    fig.suptitle('GloFAS pre-v4 spatial comparison — no forecast outcomes used', fontsize=14)
    fig.text(.04, .045, 'Orange: known routed model-cell footprints. Black: three approximate gauge-basin boundaries.\n'
             'Blue: retained NWM v3 river geometry, used only as geographic context. Exact catchment equality is not established.', fontsize=10)
    fig.tight_layout(rect=[0,.09,1,.94]); fig.savefig(path); plt.close(fig)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('--output', type=Path, required=True)
    run(parser.parse_args().output)
