"""Benchmark actual feasible-land processing at two analytic window scales.

A ward-sized window is explicitly not a ward boundary. Full-study stage timings
come from the actual full pipeline report, avoiding a redundant expensive run.
"""
import json
from pathlib import Path
import sys,time
import geopandas as gpd
from shapely.geometry import box
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from src.config import load_config,resolve
from src.land.candidate_generation import generate
from src.profiling import memory_evidence


def main():
    import argparse
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--config');parser.add_argument('--study-area',choices=['district','municipal'])
    args=parser.parse_args();cfg=load_config(args.config,args.study_area);output=resolve(cfg,'output');report=json.loads((output/'reports/run_report.json').read_text())
    boundary=gpd.read_file(output/'vector/study_boundary.gpkg');land=gpd.read_file(output/'vector/potential_open_land.gpkg')
    exclusions=gpd.read_file(output/'vector/land_exclusions.gpkg');roads_path=output/'vector/pedestrian_network.gpkg'
    parks=gpd.read_file(output/'vector/public_parks.gpkg')
    centre=parks.geometry.iloc[0].representative_point() if len(parks) else boundary.geometry.iloc[0].representative_point()
    results=[]
    for name,radius in [('neighbourhood_analytic_window',1000),('ward_sized_analytic_window_not_actual_ward',3000)]:
        region=gpd.GeoDataFrame(geometry=[box(centre.x-radius,centre.y-radius,centre.x+radius,centre.y+radius)],crs=boundary.crs)
        region=gpd.clip(region,boundary)
        if region.empty:continue
        local_land=gpd.clip(land,region);local_exclusions=gpd.clip(exclusions,region)
        start=time.perf_counter();settings=cfg['land']
        w,s,e,n=region.total_bounds
        edges=gpd.read_file(roads_path,bbox=(w-100,s-100,e+100,n+100),columns=['geometry'])
        candidates=generate(local_land,local_exclusions,region,settings['min_area_m2'],settings['min_compactness'],walk_edges=edges,max_road_distance=settings['max_candidate_connection_m'],chunk_size=settings.get('processing_chunk_size',256))
        results.append({'scale':name,'area_km2':float(region.area.sum()/1e6),'source_open_regions':len(local_land),'feasible_candidates':len(candidates),'seconds':round(time.perf_counter()-start,3),**memory_evidence()})
    results.append({'scale':'full_actual_study','area_km2':report['metrics']['study_area_km2'],'stage_measurements':report['stages'],'candidate_generation':report['metrics'].get('candidate_generation')})
    (output/'reports/scalability.json').write_text(json.dumps({'results':results,'ward_boundary_status':'Actual ward benchmark unavailable: current ward geometry not authenticated; analytic window is not labelled as an administrative ward'},indent=2))
    print(json.dumps(results,indent=2))

if __name__=='__main__':main()
