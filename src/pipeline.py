import argparse
from datetime import datetime,timezone
import json
import logging
import time
from pathlib import Path
import geopandas as gpd
import numpy as np
import pandas as pd
from .config import load_config,resolve
from .data.preprocessing import prepare,export_vector
from .baseline import run_baseline
from .visualization.maps import vector_map,raster_map

LOG=logging.getLogger(__name__)

class Pipeline:
    def __init__(self,cfg,maps=True):
        self.cfg=cfg;self.out=resolve(cfg,'output');self.maps=maps
        for d in ['maps','vector','raster','tables','reports']:(self.out/d).mkdir(parents=True,exist_ok=True)
        # No stale report/registry/map may be advertised while a new run executes.
        # Only the generated output namespace is cleared, never source observations.
        for folder,patterns in [('vector',['*.gpkg','*.geojson']),('tables',['*.csv','*.parquet','*.json']),
                                ('raster',['*.tif']),('maps',['*.png']),('reports',['*.json','*.md','*.txt']),
                                ('qgis',['*.qgz','*.qgs','*.png','*.pdf'])]:
            directory=self.out/folder
            if directory.exists():
                for pattern in patterns:
                    for file in directory.glob(pattern):file.unlink()
        self.report={'started_utc':datetime.now(timezone.utc).isoformat(),'study_area':cfg['study_area'],
                     'stages':{},'limitations':['Candidate legal availability requires independent verification.'], 'metrics':{}}
        self.layers={};self.started=time.perf_counter()
    def stage(self,name,fn):
        start=time.perf_counter();
        from .profiling import memory_evidence
        LOG.info('Starting stage: %s',name)
        try:
            result=fn();LOG.info('Completed stage: %s (%.2f s)',name,time.perf_counter()-start);self.report['stages'][name]={'status':'complete','seconds':round(time.perf_counter()-start,3),
                **memory_evidence()}
            return result
        except Exception as e:
            LOG.exception('Stage %s blocked',name)
            self.report['stages'][name]={'status':'blocked','reason':str(e),'seconds':round(time.perf_counter()-start,3)}
            return None
    def write(self,name,frame,title=None,column=None):
        export_vector(frame,self.out/'vector'/f'{name}.gpkg',self.boundary)
        if name!='baseline_grid' and len(frame)<=self.cfg.get('exports',{}).get('max_geojson_features',10000):export_vector(frame,self.out/'vector'/f'{name}.geojson',self.boundary)
        self.layers[name]={'file':f'vector/{name}.gpkg','count':len(frame)}
        if self.maps:
            attribution='© OpenStreetMap contributors / Geofabrik 2026-11-12, ODbL; legacy green-space vintage unknown'
            if name in {'population_demand','population_density','walking_accessibility','underserved_population','before_after','population_surface_heat'}:attribution='WorldPop 2025 Global2 R2025A, CC BY 4.0; district boundary © OSM contributors'
            if name=='population_surface_heat':attribution='USGS Landsat 8/9 C2 L2SP 2025; WorldPop 2025 CC BY 4.0; district © OSM'
            if name=='potential_open_land':attribution='© ESA WorldCover 2021 / Contains modified Copernicus Sentinel data (2021); boundary © OSM'
            vector_map(self.boundary,frame,self.out/'maps'/f'{name}.png',title or name.replace('_',' ').title(),column,attribution=attribution)
    def run(self,mode='available'):
        data=self.stage('validation',lambda:prepare(self.cfg))
        if data is None:self.finish();return self.report
        self.boundary,self.parks,self.residential,provenance=data
        self.report['inputs']=provenance
        self.report['metrics'].update({'study_area_km2':float(self.boundary.area.sum()/1e6),
            'green_space_count':len(self.parks),'access_classification':self.parks.access_status.value_counts().to_dict(),
            'boundary_type':'district, not municipal; no silent boundary substitution'})
        self.write('study_boundary',self.boundary,'Bengaluru Urban district study area')
        self.write('existing_green_spaces',self.parks,'Existing mapped green spaces — access classes recorded')
        self.write('residential',self.residential,'Mapped residential land — not population')
        self.stage('park_classification',self.park_classification)
        self.stage('baseline',self.baseline)
        if mode!='baseline':
            population=self.stage('population',self.population)
            network=self.stage('walking_network',self.network)
            heat=self.stage('heat',self.heat)
            if population is not None and network is not None:self.stage('accessibility',self.accessibility)
            else:self.report['stages']['accessibility']={'status':'blocked','reason':'Requires population and pedestrian graph'}
            self.open_land=self.stage('land_cover',self.landcover)
            land=self.stage('land_feasibility',self.land) if self.open_land is not None else None
            if self.open_land is None:self.report['stages']['land_feasibility']={'status':'blocked','reason':'Land-cover screening unavailable'}
            if land is not None and self.report['stages']['accessibility']['status']=='complete':self.stage('suitability_optimization',self.optimize)
            else:self.report['stages']['suitability_optimization']={'status':'blocked','reason':'Requires candidate land and population walking accessibility'}
        self.finish();return self.report
    def required(self,key):
        p=resolve(self.cfg,key)
        if not p.exists():raise FileNotFoundError(f'Missing {p.relative_to(self.cfg["_root"])}; see docs/DATA_ACQUISITION.md')
        return p
    def park_classification(self):
        public=self.parks[self.parks.access_status.eq('public')]
        restricted=self.parks[self.parks.access_status.isin(['restricted','private'])]
        unknown=self.parks[self.parks.access_status.eq('unknown')]
        self.write('public_parks',public,'Parks with explicit public/permissive access evidence')
        self.write('restricted_parks',restricted,'Mapped private / restricted green spaces')
        self.write('unknown_access_parks',unknown,'Green spaces with unknown access — no public assumption')
        columns=[c for c in self.parks if c!='geometry']
        self.parks[columns].to_csv(self.out/'tables/park_classification.csv',index=False)
        stats={'classes':self.parks.access_status.value_counts().to_dict(),
            'strict_park_eligible':int(self.parks.strict_eligible.sum()),'provisional_park_eligible':int(self.parks.provisional_eligible.sum()),
            'probable_still_unverified':int(self.parks.probable_access.sum()),
            'strict_definition':'Explicit public access source evidence; does not assert field verification',
            'provisional_definition':'Adds permissive access and parks with both mapped gate and walkable boundary crossing; access remains unverified'}
        self.report['metrics']['park_classification']=stats
        (self.out/'reports/park_classification.json').write_text(json.dumps(stats,indent=2))
        return stats
    def baseline(self):
        settings=self.cfg['baseline']
        baseline_parks=self.parks
        historical=settings.get('parks')
        if historical:
            from .data.validation import clean_vector
            baseline_parks=clean_vector(gpd.read_file(self.cfg['_root']/historical),self.boundary,polygons=True)
        layers=run_baseline(self.boundary,baseline_parks,self.residential,settings['cell_size_m'],settings['service_distance_m'])
        for name,layer in layers.items():self.write(name,layer,'Baseline: '+name.replace('_',' '),'baseline_score' if name=='baseline_grid' else None)
        self.service=layers['euclidean_service'].geometry.union_all()
        self.report['metrics']['baseline_euclidean_served_area_km2']=self.service.area/1e6
        self.report['limitations'].append('Baseline includes green spaces of unknown accessibility. Binary residential presence is only a historical proxy.')
    def population(self):
        from .population.population_analysis import demand_from_raster
        if self.cfg['population']['year'] is None or not self.cfg['population']['source_url']:
            raise ValueError('Set population.year and population.source_url to the raster product metadata')
        from .data.revalidation import population_key,validate_population
        key=population_key(self.cfg);cache=self.cfg['_root']/'data/processed/validated_cache'
        metadata=cache/'population.json'
        if metadata.exists() and (cache/'population.parquet').exists() and json.loads(metadata.read_text())['key']==key:
            self.demand=gpd.read_parquet(cache/'population.parquet');stats=json.loads(metadata.read_text())['stats'];stats['cache_reused']=True
        else:
            self.demand,stats=demand_from_raster(self.required('population'),self.boundary,self.cfg['population']['units'])
            cache.mkdir(parents=True,exist_ok=True);self.demand.to_parquet(cache/'population.parquet',index=False)
            metadata.write_text(json.dumps({'key':key,'stats':stats}))
        validation=validate_population(self.cfg,self.boundary)
        (self.out/'reports/population_validation.json').write_text(json.dumps(validation,indent=2))
        self.demand['residential_association']=False
        if not self.demand.empty:
            hits=gpd.sjoin(self.demand,self.residential[['geometry']],how='inner',predicate='intersects')
            self.demand.loc[self.demand.index.isin(hits.index),'residential_association']=True
        self.report['metrics']['population']=stats
        self.write('population_demand',self.demand,'Estimated population per native raster cell','population')
        if self.maps:vector_map(self.boundary,self.demand,self.out/'maps/population_density.png','Estimated population density (people/km²)','density_km2',attribution='WorldPop 2025 Global2 R2025A, CC BY 4.0; boundary © OpenStreetMap contributors')
        return self.demand
    def network(self):
        from .accessibility.pedestrian_network import load_network
        from .accessibility.park_entrances import entrances
        self.required('network')
        from .accessibility.network_validation import validate_cached_network
        validated_graph,automatic=validate_cached_network(self.cfg,return_graph=True)
        from .data.validation import checksum
        for item in self.report.get('inputs',[]):
            if item['dataset']=='network':
                item['before_automatic_validation_sha256']=item['sha256'];item['sha256']=checksum(resolve(self.cfg,'network'))
        self.report['metrics']['network_validation']=automatic
        (self.out/'reports/network_connectivity.json').write_text(json.dumps(automatic,indent=2))
        self.net=load_network(self.required('network'),self.cfg['study_area']['metric_crs'],graph=validated_graph)
        if resolve(self.cfg,'obstacles').exists():
            barriers=gpd.read_file(resolve(self.cfg,'obstacles'),columns=['kind','geometry']).to_crs(self.boundary.crs)
            self.net.barriers=barriers[barriers.kind.isin(['building','water','restricted','barrier'])].copy()
        self.report['metrics']['network']={'nodes':len(self.net.graph),'edges':self.net.graph.number_of_edges(),'weak_components':self.net.components}
        # Full cached graph may extend beyond boundary; only exported geometries are clipped.
        edges=gpd.clip(self.net.edges(),self.boundary)
        self.write('pedestrian_network',edges,'OSM pedestrian network')
        mapped=gpd.read_file(resolve(self.cfg,'entrances')).to_crs(self.boundary.crs) if resolve(self.cfg,'entrances').exists() else None
        if mapped is not None and not mapped.empty:
            from .accessibility.park_access import pedestrian_allowed
            allowed=mapped.apply(pedestrian_allowed,axis=1)
            self.net.passable_gates=mapped.loc[allowed].copy()
        a=self.cfg['accessibility']
        manual=self.cfg['paths'].get('manual_entrances')
        if manual and (self.cfg['_root']/manual).exists():
            extra=gpd.read_file(self.cfg['_root']/manual).to_crs(self.boundary.crs)
            mapped=gpd.GeoDataFrame(pd.concat([mapped,extra],ignore_index=True),crs=self.boundary.crs) if mapped is not None else extra
        self.entrance_scenarios={}
        for scenario in ['strict','provisional']:
            locations=entrances(self.parks,self.net,mapped,a['entrance_boundary_tolerance_m'],a['max_snap_m'],a['allow_estimated_entrances'],scenario)
            if not locations.empty:
                locations=locations[locations.geometry.covered_by(self.boundary.geometry.union_all())].copy()
                # Do not create entrances on an artificial administrative clipping edge.
                artificial=locations.verification.str.startswith('estimated') & (locations.geometry.distance(self.boundary.geometry.union_all().boundary)<1)
                locations=locations.loc[~artificial].copy()
            self.entrance_scenarios[scenario]=locations
            self.write('park_entrances_'+scenario,locations,scenario.title()+' park entrance connections')
        active=a.get('scenario','provisional');self.entrances=self.entrance_scenarios[active]
        self.write('park_entrances',self.entrances,'Active park entrance connections — '+active)
        classification=pd.concat([f.assign(scenario=name) for name,f in self.entrance_scenarios.items()],ignore_index=True)
        classification.drop(columns='geometry').to_csv(self.out/'tables/entrance_verification.csv',index=False)
        self.report['metrics']['network']['entrance_counts']={k:len(v) for k,v in self.entrance_scenarios.items()}
        self.report['metrics']['network']['active_scenario']=active
        self.report['limitations'].append('Strict destinations use explicit OSM public-access evidence and mapped explicit-access entrances; this is not field verification. Provisional adds probable access and estimated entrances. Empty strict sources mean no verified mapped destination, not proof that no public park exists.')
        completeness=self.cfg['_root']/'data/processed/osm_completeness.json'
        if completeness.exists():
            data=json.loads(completeness.read_text());self.report['metrics']['source_completeness']=data
            (self.out/'reports/data_completeness.json').write_text(json.dumps(data,indent=2))
        return self.net
    def heat(self):
        from .heat.heat_analysis import composite,sample_heat
        p=self.out/'raster/land_surface_temperature.tif'
        from .data.revalidation import heat_key,validate_temperature
        import shutil
        cache=self.cfg['_root']/'data/processed/validated_cache';metadata=cache/'heat.json';key=heat_key(self.cfg)
        cached=cache/'land_surface_temperature.tif'
        if metadata.exists() and cached.exists() and json.loads(metadata.read_text())['key']==key:
            validation=validate_temperature(self.cfg,self.boundary,cached)
            shutil.copy2(cached,p);stats=json.loads(metadata.read_text())['stats'];stats['cache_reused']=True
        else:
            stats=composite(self.required('landsat_manifest'),self.boundary,p,self.cfg['heat'])
            cache.mkdir(parents=True,exist_ok=True);shutil.copy2(p,cached)
            # Composite supports non-aligned scenes. Exact validation is used for aligned source grids.
            try:validation=validate_temperature(self.cfg,self.boundary,p)
            except ValueError as e:
                if 'aligned source grids' not in str(e):raise
                validation={'status':'generated_with_qa_then_alignment','limitation':str(e)}
            metadata.write_text(json.dumps({'key':key,'stats':stats,'validation':validation}))
        (self.out/'reports/temperature_validation.json').write_text(json.dumps(validation,indent=2))
        self.report['metrics']['heat']=stats
        if hasattr(self,'demand'):
            self.demand['surface_temperature_c']=sample_heat(p,self.demand)
            valid=np.isfinite(self.demand.surface_temperature_c)
            self.demand['surface_heat_score']=np.nan
            values=self.demand.loc[valid,'surface_temperature_c']
            if len(values):
                span=values.max()-values.min()
                self.demand.loc[valid,'surface_heat_score']=(values-values.min())/span if span>0 else 0
            stats['valid_population_fraction']=float(self.demand.loc[valid,'population'].sum()/self.demand.population.sum()) if self.demand.population.sum()>0 else 0
            self.write('population_surface_heat',self.demand,'Demand-cell land-surface heat score','surface_heat_score')
        if self.maps:raster_map(self.boundary,p,self.out/'maps/surface_heat.png','Hot-season land-surface temperature (°C)','USGS Landsat 8/9 Collection 2; scene dates in run report')
        return stats
    def accessibility(self):
        from .accessibility.walking_accessibility import analyze
        from .population.population_analysis import coverage_statistics,ward_statistics
        a=self.cfg['accessibility'];scenarios={};comparison=[]
        base_demand=self.demand.copy()
        for name,locations in self.entrance_scenarios.items():
            frame=analyze(base_demand,self.net,locations,a['max_snap_m'],a['thresholds_m'])
            frame['access_scenario']=name;scenarios[name]=frame
            summary=coverage_statistics(frame,a['thresholds_m']);summary['scenario']=name
            summary.to_csv(self.out/'tables'/f'population_coverage_{name}.csv',index=False);comparison.append(summary)
            self.write('walking_accessibility_'+name,frame,name.title()+' shortest walking distance to source-backed park (m)','walking_distance_m')
        self.demand=scenarios[a.get('scenario','provisional')]
        pd.concat(comparison,ignore_index=True).to_csv(self.out/'tables/access_scenario_comparison.csv',index=False)
        self.report['metrics']['access_scenarios']={name:coverage_statistics(frame,a['thresholds_m']).to_dict('records') for name,frame in scenarios.items()}
        self.write('walking_accessibility',self.demand,'Shortest walk to an accessible park (m)','walking_distance_m')
        stats=coverage_statistics(self.demand,a['thresholds_m']);stats.to_csv(self.out/'tables/population_coverage.csv',index=False)
        self.report['metrics']['network_population_coverage']=stats.to_dict('records')
        # Compare identical population cells; no sum of overlapping service buffers.
        self.demand['euclidean_served_baseline']=self.demand.geometry.intersects(self.service)
        # Matched-method comparison uses exactly the same actual routed park IDs
        # for each evidence scenario. Historical all-green-space coverage is separate.
        from .accessibility.walking_accessibility import matched_euclidean
        matched=[]
        for scenario,locations in self.entrance_scenarios.items():
            flags,ids=matched_euclidean(base_demand,self.parks,locations,a['selection_threshold_m'])
            selected_frame=scenarios[scenario]
            amount=float(selected_frame.loc[flags,'population'].sum())
            network_amount=float(selected_frame.loc[selected_frame.walking_distance_m<=a['selection_threshold_m'],'population'].sum())
            matched.append({'scenario':scenario,'threshold_m':a['selection_threshold_m'],'destination_count':len(ids),
                'destination_ids':';'.join(sorted(ids)),'euclidean_served_population':amount,
                'network_served_population':network_amount,'total_population':float(selected_frame.population.sum()),
                'method':'Same routed park IDs; polygon Euclidean buffer versus entrance/network access'})
            if scenario==a.get('scenario','provisional'):self.demand['euclidean_served_public']=flags.to_numpy()
        pd.DataFrame(matched).to_csv(self.out/'tables/matched_method_comparison.csv',index=False)
        self.report['metrics']['matched_method_comparison']=matched
        self.report['metrics']['euclidean_population_baseline_all_green_spaces']=float(self.demand.loc[self.demand.euclidean_served_baseline,'population'].sum())
        unserved=self.demand[self.demand.walking_distance_m>a['selection_threshold_m']]
        self.write('underserved_population',unserved,'Population beyond configured park walking threshold','population')
        if resolve(self.cfg,'wards').exists():
            wards=gpd.read_file(resolve(self.cfg,'wards'))
            ward_statistics(self.demand,wards,a['selection_threshold_m']).to_csv(self.out/'tables/ward_coverage.csv',index=False)
            if 'surface_temperature_c' in self.demand:
                joined=gpd.sjoin(self.demand,wards[['ward_id','geometry']].to_crs(self.demand.crs),how='left',predicate='intersects')
                if joined.cell_id.duplicated().any():raise ValueError('Overlapping wards')
                joined.groupby('ward_id').surface_temperature_c.agg(['mean','min','max','count']).to_csv(self.out/'tables/ward_surface_heat.csv')
        self.demand.to_parquet(self.out/'tables/demand.parquet',index=False)
        self.sample_routes()
        return stats
    def sample_routes(self):
        import networkx as nx
        from shapely.geometry import LineString
        from shapely.ops import linemerge
        lookup={str(n):n for n in self.net.graph};records=[];checks=[]
        reachable=self.demand[self.demand.network_status.eq('reachable') & self.demand.walking_distance_m.between(200,1000)].sort_values('cell_id')
        if len(reachable):reachable=reachable.iloc[np.linspace(0,len(reachable)-1,min(10,len(reachable)),dtype=int)]
        water=None
        if resolve(self.cfg,'obstacles').exists():
            obstacles=gpd.read_file(resolve(self.cfg,'obstacles'),where="kind = 'water'",columns=['kind','geometry']).to_crs(self.boundary.crs)
            water=obstacles[obstacles.kind.eq('water')]
        for row in reachable.itertuples():
            targets=self.entrances[self.entrances.park_id.eq(row.nearest_park)]
            costs,paths=nx.single_source_dijkstra(self.net.graph,lookup[row.network_node],cutoff=1000,weight='length')
            options=[(costs[lookup[target.node]]+target.connection_m,target) for target in targets.itertuples() if lookup.get(target.node) in costs]
            if not options:continue
            _,target=min(options,key=lambda x:x[0]);path=paths[lookup[target.node]]
            if len(path)<2:continue
            lines=[];length=0.;way_ids=[];unverified_water=0
            for u,v in zip(path[:-1],path[1:]):
                attrs=min(self.net.graph[u][v].values(),key=lambda x:x['length'])
                line=attrs.get('geometry') or LineString([(self.net.graph.nodes[u]['x'],self.net.graph.nodes[u]['y']),(self.net.graph.nodes[v]['x'],self.net.graph.nodes[v]['y'])])
                lines.append(line);length+=attrs['length'];way_ids.append(str(attrs.get('osmid','unknown')))
                if water is not None and len(water) and len(water.sindex.query(line,predicate='crosses')) and str(attrs.get('bridge','no')) not in {'yes','viaduct','boardwalk'} and str(attrs.get('tunnel','no'))!='yes':unverified_water+=1
            predicted=length+row.connection_m+target.connection_m
            check={'cell_id':row.cell_id,'park_id':row.nearest_park,'scenario':self.cfg['accessibility'].get('scenario','provisional'),
                'edge_count':len(lines),'network_length_m':length,'reported_distance_m':row.walking_distance_m,'connector_inclusive_path_m':predicted,
                'distance_matches':bool(np.isclose(predicted,row.walking_distance_m,atol=.01)),
                'mapped_source_topology':True,'unverified_water_crossing_edges':unverified_water,
                'manual_review':'pending; source topology checked, gates/barriers need field review','source_way_ids':';'.join(dict.fromkeys(way_ids))}
            if not check['distance_matches']:raise ValueError('Sample route length does not reproduce reported walking distance')
            checks.append(check);records.append({**check,'geometry':linemerge(lines)})
        if records:self.write('sample_routes',gpd.GeoDataFrame(records,crs=self.boundary.crs),'Sample neighbourhood walking routes — field review pending')
        pd.DataFrame(checks).to_csv(self.out/'tables/sample_route_validation.csv',index=False)
        self.report['metrics']['route_validation']={'samples':len(checks),'distance_checks_passed':sum(c['distance_matches'] for c in checks),
            'manual_field_validation':'not_performed','uncertain_water_crossing_edges':sum(c['unverified_water_crossing_edges'] for c in checks)}
    def landcover(self):
        from .land.land_cover import open_land
        from .data.download import clip_raster
        cfg=self.cfg['land'];source=self.required('landcover')
        land=open_land(source,self.boundary,cfg['allowed_worldcover_classes'],cfg['landcover_resolution_m'])
        land=gpd.clip(land,self.boundary)
        self.write('potential_open_land',land,'WorldCover grass / bare ground — ownership unknown')
        clipped=self.out/'raster/landcover.tif';clip_raster(str(source),self.boundary,clipped)
        if self.maps:raster_map(self.boundary,clipped,self.out/'maps/landcover.png','WorldCover land-cover classes','© ESA WorldCover 2021 / Contains modified Copernicus Sentinel data (2021)')
        self.report['metrics']['land_cover']={'open_region_count':len(land),'pre_exclusion_open_area_km2':float(land.area.sum()/1e6),'classes':cfg['allowed_worldcover_classes']}
        return land
    def land(self):
        from .land.land_cover import open_land
        from .land.exclusions import exclusion_layer
        from .land.candidate_generation import generate
        cfg=self.cfg['land']
        obstacles=gpd.read_file(self.required('obstacles'),columns=['kind','osm_id','source_url','buffer_m','buffer_basis','geometry'])
        restrictions=None
        if resolve(self.cfg,'restrictions').exists():restrictions=gpd.read_file(resolve(self.cfg,'restrictions'))
        if restrictions is not None and 'tags_json' in restrictions:
            def protected_tag(value):
                tags=json.loads(value) if isinstance(value,str) else {}
                return tags.get('boundary') in {'protected_area','national_park'} or tags.get('leisure')=='nature_reserve'
            protected=restrictions[restrictions.tags_json.map(protected_tag)].to_crs(self.boundary.crs)
            self.write('mapped_protected_areas',protected,'OSM mapped protected areas — statutory verification incomplete')
            self.report['metrics']['mapped_protected_areas_count']=len(protected)
        if restrictions is None and cfg['require_restrictions']:raise ValueError('Protected/restricted land layer required; absence is not evidence of no restrictions')
        elif restrictions is None:self.report['limitations'].append('Restricted-land screening explicitly disabled; candidate physical screening is incomplete.')
        exclusions=exclusion_layer(self.parks,obstacles,self.boundary,cfg['road_buffer_m'],cfg['railway_buffer_m'],restrictions)
        self.write('land_exclusions',exclusions,'Mapped physical and land-use exclusions')
        land=self.open_land
        parcels=gpd.read_file(resolve(self.cfg,'parcels')) if resolve(self.cfg,'parcels').exists() else None
        self.candidates=generate(land,exclusions,self.boundary,cfg['min_area_m2'],cfg['min_compactness'],cfg.get('max_candidates',2000),parcels,walk_edges=self.net.edges() if hasattr(self,'net') else None,max_road_distance=cfg['max_candidate_connection_m'],chunk_size=cfg.get('processing_chunk_size',256))
        self.report['metrics']['candidate_generation']=self.candidates.attrs.get('generation_statistics',{})
        for name,kinds in [('building_exclusions',['building']),('transport_exclusions',['road','railway']),('water_exclusions',['water']),('protected_restricted_exclusions',['restricted'])]:
            self.write(name,exclusions[exclusions.kind.isin(kinds)].copy(),name.replace('_',' ').title()+' — mapped evidence only')
        self.write('candidate_land',self.candidates,'Preliminary physical land candidates — legal status unverified')
        self.candidates.drop(columns='geometry').to_csv(self.out/'tables/land_verification.csv',index=False)
        return self.candidates
    def optimize(self):
        from .accessibility.walking_accessibility import candidate_coverage
        from .suitability.criteria import build_criteria
        from .suitability.scoring import score
        from .suitability.sensitivity import sensitivity
        from .suitability.optimization import select_sites
        if self.candidates.empty:raise ValueError('No physically eligible candidate land; no sites fabricated')
        a=self.cfg['accessibility'];t=a['selection_threshold_m'];under=self.demand[self.demand.walking_distance_m>t].copy()
        coverage,connections=candidate_coverage(self.candidates,under,self.net,t,self.cfg['land']['max_candidate_connection_m'])
        self.report['metrics']['candidate_routing_engine']={'engine':'Scipy directed bounded Dijkstra' if getattr(self.net,'_spatial_routing_safe',False) else 'NetworkX bounded fallback','euclidean_lower_bound_verified':bool(getattr(self.net,'_spatial_routing_safe',False)),'metric_node_ball_is_only_a_safe_search_bound':'Final coverage always uses network path lengths plus both connectors'}
        entry_points=self.net.candidate_connection_points.copy();entry_points['verification']='estimated_from_mapped_network_unverified'
        self.write('candidate_entrances',entry_points,'Estimated candidate access points — not field verified')
        entry_geo=entry_points.to_crs(4326).set_index('candidate_id')
        eligible=[i for i,r in enumerate(self.candidates.itertuples()) if coverage[r.candidate_id]]
        if not eligible:raise ValueError('No candidate has reachable underserved demand')
        working=self.candidates.iloc[eligible].copy()
        connections=[connections[i] for i in eligible]
        m=self.cfg['model']
        candidates=build_criteria(working,under,coverage,self.net,connections,t,'retain_missing',m.get('connectivity_reference_degree',4),m.get('connectivity_decay_m',100),m.get('min_beneficiary_heat_fraction',.8))
        candidates['network_node']=[x[0] for x in connections];candidates['connection_m']=[x[1] for x in connections]
        # Disconnected sites and sites offering no additional population benefit cannot rank.
        candidates=candidates[candidates.potential_underserved_population>0].copy()
        if candidates.empty:raise ValueError('No candidates serve additional currently underserved residents')
        rejected=candidates[~np.isfinite(candidates.heat)].copy()
        rejected.drop(columns='geometry').to_csv(self.out/'tables/candidates_heat_unresolved.csv',index=False)
        if len(rejected) and m.get('missing_heat')=='block':raise ValueError('Some candidates lack observed heat; configure exclude_candidate to retain them explicitly unranked')
        if len(rejected):self.report['limitations'].append(f'{len(rejected)} physically feasible benefiting candidates have inadequate observed beneficiary heat and remain unranked; no temperatures were imputed.')
        candidates=candidates[np.isfinite(candidates.heat)].copy()
        if candidates.empty:raise ValueError('All candidates lack sufficient observed heat; see candidates_heat_unresolved.csv')
        self.report['metrics']['candidate_heat_screen']={'rankable':len(candidates),'unranked_missing_heat':len(rejected),'temperature_imputation':False}
        candidates['access_scenario']=a.get('scenario','provisional')
        candidates['suitability_score']=score(candidates,self.cfg['model']['weights'])
        candidates['suitability_rank']=candidates.suitability_score.rank(method='min',ascending=False).astype(int)
        geographic=candidates.to_crs(4326).geometry.representative_point()
        candidates['longitude']=geographic.x;candidates['latitude']=geographic.y
        candidates['estimated_entry_longitude']=candidates.candidate_id.map(entry_geo.geometry.x)
        candidates['estimated_entry_latitude']=candidates.candidate_id.map(entry_geo.geometry.y)
        candidates['entry_verification']='estimated_from_mapped_network_unverified'
        candidates=candidates.sort_values(['suitability_score','candidate_id'],ascending=[False,True])
        self.write('suitability',candidates,'Candidate suitability — experimental weights','suitability_score')
        candidates.drop(columns='geometry').to_csv(self.out/'tables/ranked_candidates.csv',index=False)
        tables,spread,corr=sensitivity(candidates,self.cfg['model']['scenarios'])
        tables.to_csv(self.out/'tables/scenario_rankings.csv',index=False);spread.to_csv(self.out/'tables/rank_stability.csv',index=False);corr.to_csv(self.out/'tables/scenario_rank_correlations.csv')
        population=under.set_index('cell_id').population.to_dict()
        selected,covered=select_sites(candidates,coverage,population,self.cfg['model']['top_n'])
        sites=candidates.merge(selected,on='candidate_id').sort_values('selection_order')
        self.write('selected_sites',sites,'Greedy selection: preliminary new park sites','selection_order')
        sites.drop(columns='geometry').to_csv(self.out/'tables/selected_sites.csv',index=False)
        (self.out/'tables/candidate_coverage.json').write_text(json.dumps({k:sorted(v) for k,v in coverage.items()}))
        after=self.demand.copy();after['newly_served']=after.cell_id.isin(covered)
        after['access_after']=np.where(after.walking_distance_m<=t,0,np.where(after.newly_served,1,2))
        self.write('before_after',after,'Modelled access after preliminary park selection','access_after')
        if self.maps:
            from .visualization.maps import coverage_comparison_map
            coverage_comparison_map(self.boundary,after,self.out/'maps/before_after.png',t,a.get('scenario','provisional'))
        self.report['metrics']['optimization']={'selected_count':len(sites),'additional_population':sum(population[x] for x in covered),
            'baseline_served_population':float(self.demand.loc[self.demand.walking_distance_m<=t,'population'].sum()),
            'selection_method':'greedy maximum marginal population; suitability breaks ties; at most one fragment per parent site group','access_scenario':a.get('scenario','provisional'),
            'population_total':float(self.demand.population.sum()),
            'modelled_after_served_population':float(self.demand.loc[self.demand.walking_distance_m<=t,'population'].sum())+sum(population[x] for x in covered),
            'benefit_semantics':'Modelled incremental coverage, not observed benefit of constructed parks'}
    def finish(self):
        self.report['effective_config']={k:v for k,v in self.cfg.items() if k!='_root'}
        self.report['elapsed_seconds']=round(time.perf_counter()-self.started,3)
        self.report['layers']=self.layers
        self.report['status']='complete' if all(s['status']=='complete' for s in self.report['stages'].values()) else 'partial'
        (self.out/'reports/run_report.json').write_text(json.dumps(self.report,indent=2,default=str,allow_nan=False))
        (self.out/'reports/layers.json').write_text(json.dumps(self.layers,indent=2))
        lines=['# Actual execution report','',f"Status: {self.report['status']}",f"Study area: {self.cfg['study_area']['name']}",'', '| Stage | Status | Details |','|---|---|---|']
        for name,s in self.report['stages'].items():lines.append(f"| {name} | {s['status']} | {s.get('reason',str(s.get('seconds',''))+' seconds')} |")
        lines+=['','## Measured metrics','', '```json',json.dumps(self.report['metrics'],indent=2,default=str),'```','','## Limitations','']
        lines+=['- '+x for x in self.report['limitations']]
        (self.out/'reports/EVALUATION.md').write_text('\n'.join(lines))

def main():
    parser=argparse.ArgumentParser(description='Bengaluru GIS analysis; no synthetic research fallback')
    parser.add_argument('--config');parser.add_argument('--study-area',choices=['district','municipal']);parser.add_argument('--mode',choices=['baseline','available','full'],default='available');parser.add_argument('--no-maps',action='store_true')
    args=parser.parse_args();logging.basicConfig(level=logging.INFO,format='%(levelname)s %(message)s')
    report=Pipeline(load_config(args.config,args.study_area),maps=not args.no_maps).run(args.mode)
    print(json.dumps({'status':report['status'],'stages':report['stages']},indent=2))
    # Available mode intentionally succeeds with documented missing layers; full is strict.
    return 2 if args.mode=='full' and report['status']!='complete' else (1 if report['stages']['validation']['status']!='complete' else 0)

if __name__=='__main__':raise SystemExit(main())
