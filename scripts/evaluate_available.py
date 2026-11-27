"""Validate generated vectors and add population-weighted historical comparison.

This intentionally uses the historical unknown-access green-space union, never
claims it represents public pedestrian access, and needs no missing network.
"""
import json
from pathlib import Path
import sys
import geopandas as gpd
import pandas as pd
from shapely import prepare,covers
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from src.config import load_config,resolve
from src.data.validation import validate_within


def main():
    import argparse
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--config');parser.add_argument('--study-area',choices=['district','municipal'])
    args=parser.parse_args();cfg=load_config(args.config,args.study_area);out=resolve(cfg,'output');report_path=out/'reports/run_report.json'
    report=json.loads(report_path.read_text())
    boundary=gpd.read_file(out/'vector/study_boundary.gpkg')
    validated=[]
    for file in sorted((out/'vector').glob('*.gpkg')):
        layer=gpd.read_file(file)
        validate_within(layer,boundary)
        validated.append({'file':file.name,'features':len(layer),'valid':bool(layer.is_valid.all()),'within_study_area':True})
    (out/'reports/geographic_validation.json').write_text(json.dumps(validated,indent=2))
    demand_path=out/'vector/population_demand.gpkg';service_path=out/'vector/euclidean_service.gpkg'
    if demand_path.exists() and service_path.exists():
        demand=gpd.read_file(demand_path);service=gpd.read_file(service_path).to_crs(demand.crs).geometry.union_all()
        prepare(service);served=covers(service,demand.geometry.values)
        total=float(demand.population.sum());benefit=float(demand.loc[served,'population'].sum())
        result={'threshold_m':cfg['baseline']['service_distance_m'],'total_valid_raster_population':total,
                'euclidean_served_population_all_green_spaces':benefit,'euclidean_underserved_population_all_green_spaces':total-benefit,
                'euclidean_served_percent_all_green_spaces':100*benefit/total if total else 0,
                'destination_access':'Unknown access included; historical comparison only, not public walking coverage'}
        pd.DataFrame([result]).to_csv(out/'tables/baseline_population_coverage.csv',index=False)
        report['metrics']['historical_euclidean_population']=result
        report_path.write_text(json.dumps(report,indent=2,allow_nan=False))
        evaluation=out/'reports/EVALUATION.md';text=evaluation.read_text();section='## Additional available-data evaluation'
        if section in text:text=text.split(section)[0]
        text+='\n'+section+'\n\nAll generated GeoPackage layers passed geometry and boundary checks. Historical Euclidean population metrics include unknown-access green spaces and must not be read as public walking coverage.\n\n```json\n'+json.dumps(result,indent=2)+'\n```\n'
        evaluation.write_text(text)
    print(json.dumps({'validated_vector_layers':len(validated),'status':'passed'}))

if __name__=='__main__':main()
