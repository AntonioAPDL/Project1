#!/usr/bin/env python3
"""Accept independently verified current basin context; keep product gates distinct."""
import argparse
from datetime import datetime,timezone
import gzip
import json
from pathlib import Path

import qualify_retained_indexed_basin as retained
import replay_indexed_gauge_basin as verify
import shared_release_resources as resources


def assess(qualification_path,replay_path):
    from pyproj import CRS,Transformer
    from shapely.geometry import shape,box
    from shapely.ops import transform,unary_union
    q=json.loads(Path(qualification_path).read_bytes())
    actual=retained.independent_replay(qualification_path)
    replay=json.loads(Path(replay_path).read_bytes())
    verify.require(replay==actual and replay['status']=='PASS', 'Actual independent replay required')
    r=json.loads(verify.read_ref(q['original_receipt']));p=json.loads(verify.read_ref(r['plan']))
    a=q['assessment']
    verify.require(a['indexed_point_covered'] is True and a['upstream_outside_local_km2']>0
        and str(a['local_catchmentID'])=='17682474'
        and {'catchment','drainageBasin'}<=set(a['returned_roles']), 'Current gauge-associated upstream evidence incomplete')
    raw=gzip.decompress(verify.read_ref(r['native_response']))
    basin=shape(next(f['geometry'] for f in json.loads(raw)['features'] if f['id']=='drainageBasin'))
    project=Transformer.from_crs('EPSG:4326',CRS.from_proj4(
        '+proj=laea +lat_0=37.04449687040729 +lon_0=-122.07206598651383 +datum=WGS84 +units=m'),always_xy=True)
    metric=transform(project.transform,basin)
    atlas=json.loads(verify.read_ref(p['retained_atlas']))
    candidates={(c['row'],c['column']):c for c in atlas['candidates']}
    comparisons=[]
    for key,name in [((4,4),'FROZEN_GAUGE_FOOTPRINT_CELL'),((4,3),'WEST_AREA_SIMILARITY_CANDIDATE')]:
        c=candidates[key];polygons=[]
        for contributor in c['routing']['contributors']:
            v=candidates[tuple(contributor)];lon,lat=v['longitude'],v['latitude']
            polygons.append(transform(project.transform,box(lon-.05,lat-.05,lon+.05,lat+.05)))
        known=unary_union(polygons)
        comparisons.append(dict(role=name,row=key[0],column=key[1],latitude=c['latitude'],longitude=c['longitude'],
            native_upstream_area_km2=c['upstream_area_km2'],
            relative_native_area_difference=c['upstream_area_km2']/a['geometry']['drainageBasin']['geodesic_area_km2']-1,
            retained_known_contributing_cells=c['routing']['contributors'],
            known_grid_footprints_intersect_basin_km2=known.intersection(metric).area/1e6,
            basin_outside_known_grid_footprints_km2=metric.difference(known).area/1e6,
            known_grid_footprints_outside_basin_km2=known.difference(metric).area/1e6,
            missing_frontier=c['routing']['missing_frontier'],
            contributing_boundary=c['routing']['contributing_boundary'],
            selected=False,production_contributing_basin_recovered=False))
    return dict(kind='current_gauge_upstream_context_acceptance_v1',
        recorded_utc=datetime.now(timezone.utc).isoformat(),
        status='CURRENT_GAUGE_ASSOCIATED_UPSTREAM_CONTEXT_ACCEPTED_PRODUCT_CORRESPONDENCE_HELD',
        qualification=verify.identity(qualification_path),independent_replay=verify.identity(replay_path),
        source=verify.identity(__file__),retained_atlas=p['retained_atlas'],
        accepted_current_gauge_associated_upstream_context=True,
        acceptance_basis=['Complete same-origin synchronous200 full-basin native result',
            'Returned localCOMID matches registered and independently indexed gauge',
            'Valid full upstream polygon includes indexed point and extends beyond local catchment',
            'Independent native, ring-area, geometry,81cell and durable accounting replay passes'],
        root_review_decision='Accept current gauge-associated upstream basin for physical context; do not promote exact trim or historical production mapping',
        current_basin_area_km2=a['geometry']['drainageBasin']['geodesic_area_km2'],
        point_boundary_distance_m=a['indexed_point_distance_to_boundary_m'],
        no_arbitrary_distance_or_area_threshold=True,
        exact_point_trim_identity_proven=False,
        exact_trim_reason='Optional native split absent; numerical edition/algorithm precision comparison not certified',
        source_algorithm_resolution_not_independently_certified=True,
        full_minus_old_context_km2=a['full_minus_unsplit_context_km2'],
        old_context_minus_full_km2=a['unsplit_context_minus_full_km2'],
        known_retained_routing_footprint_diagnostics=comparisons,
        footprint_union_is_diagnostic_not_a_recovered_production_basin=True,
        selected_glofas_cell=None,production_weights_authorized=False,
        historical_production_mapping_certified=False,historical_edition_certified=False,
        historical_publication_certified=False,source_adopted=False,
        network_requests=0,model_fits_started=0,article_changed=False,reference_results_modified=False)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--qualification',type=Path,required=True)
    p.add_argument('--replay',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    args=p.parse_args();result=assess(args.qualification,args.replay)
    resources.save(args.output,result,packet='geography')
    print(json.dumps(dict(status=result['status'],network_requests=0),sort_keys=True))


if __name__=='__main__':main()
