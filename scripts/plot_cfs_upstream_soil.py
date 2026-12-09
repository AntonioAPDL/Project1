#!/usr/bin/env python3
"""Plot the retained contextual basin and fixed Gaussian soil candidates."""
import argparse
from pathlib import Path

import cfs_upstream_spatial as spatial
import gdex_authenticated_metadata as access


def plot(basin_path,proposal_path,probe_path,output):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    from matplotlib.patches import Polygon as Patch
    from shapely.geometry import shape
    basin=access.read_json(basin_path);proposal=access.read_json(proposal_path)
    if spatial.build_candidate_campaign(basin)!=proposal:raise ValueError('bound_geometry_changed')
    probe=access.read_json(probe_path)
    from inspect_cfs_upstream_soil import verify_probe_evidence
    verify_probe_evidence(probe)
    reports={r['dataset']:r for r in probe['spatial_comparison']['reports']}
    geometry=shape(spatial._geometry_payload(basin))
    polygons=[geometry] if geometry.geom_type=='Polygon' else list(geometry.geoms)
    fig,axes=plt.subplots(1,2,figsize=(12,6),layout='constrained')
    for ax,plan in zip(axes,proposal['plans']):
        for polygon in polygons:
            ax.add_patch(Patch(list(polygon.exterior.coords),facecolor='#e7edf0',edgecolor='#354955',lw=1))
            for hole in polygon.interiors:ax.add_patch(Patch(list(hole.coords),facecolor='white',edgecolor='#354955',lw=.6))
        report=reports[plan['dataset']]
        for node in report['ranked_candidates']:
            bounds=node['midpoint_footprint_bounds']
            if node['positive_area_overlap']:
                ax.plot([bounds['west'],bounds['east'],bounds['east'],bounds['west'],bounds['west']],
                        [bounds['south'],bounds['south'],bounds['north'],bounds['north'],bounds['south']],
                        color='#a7b0b5',lw=.7,ls='--',zorder=1)
            support=node['sampled_soil_support'];x,y=node['longitude'],node['latitude']
            ax.scatter(x,y,c='#2166ac' if support=='SUPPORTED' else '#777777',
                marker='o' if support=='SUPPORTED' else 'x',s=34,zorder=3)
            ax.annotate(f"{node['global_row']},{node['global_column']}",(x,y),xytext=(3,4),
                        textcoords='offset points',fontsize=7)
        chosen=report['selected_point']
        if chosen:ax.scatter(chosen['longitude'],chosen['latitude'],s=180,facecolors='none',edgecolors='#b2182b',lw=2,zorder=5)
        centre=plan['basin_centroid']
        ax.scatter(centre['longitude'],centre['latitude'],marker='*',s=110,c='black',zorder=6)
        ax.scatter(spatial.native.SITE[1],spatial.native.SITE[0],marker='^',s=70,c='black',zorder=6)
        ax.scatter(-122.,37.,marker='+',s=110,c='#984ea3',lw=2,zorder=6)
        ax.set_title('CFSR, N288' if plan['dataset']=='d093001' else 'CFSv2, N440')
        ax.set_xlabel('Longitude');ax.set_ylabel('Latitude');ax.grid(alpha=.18)
        ax.set_aspect(1/.798)
        box=plan['soil_query_bbox'];ax.set_xlim(float(box['wlon'])-.025,float(box['elon'])+.025)
        ax.set_ylim(float(box['slat'])-.025,float(box['nlat'])+.025)
        ax.ticklabel_format(useOffset=False,style='plain')
    handles=[Line2D([],[],marker='o',linestyle='',color='#2166ac',label='Soil supported in both probes'),
        Line2D([],[],marker='x',linestyle='',color='#777777',label='Masked in at least one probe'),
        Line2D([],[],marker='o',linestyle='',markerfacecolor='none',markeredgecolor='#b2182b',markersize=11,label='Fixed point selected for diagnostics'),
        Line2D([],[],marker='*',linestyle='',color='black',label='Basin area centroid'),
        Line2D([],[],marker='^',linestyle='',color='black',label='Gauge'),
        Line2D([],[],marker='+',linestyle='',color='#984ea3',label='Existing GEFS node')]
    fig.legend(handles=handles,loc='outside lower center',ncol=3,fontsize=8)
    fig.suptitle('Contextual upstream basin and native soil candidates\nDashed footprints are approximate midpoint partitions; this is not an exact gauge-split basin',fontsize=11)
    output=Path(output)
    if output.exists():raise ValueError('immutable_figure_exists')
    fig.savefig(output,dpi=180);plt.close(fig)
    return access.identity(output)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('basin','proposal','probe','output'):p.add_argument('--'+name,required=True)
    a=p.parse_args();print(plot(a.basin,a.proposal,a.probe,a.output))
