"""Revalidate existing observations and guard reuse with content fingerprints."""
import hashlib
import json
from pathlib import Path
import warnings
import geopandas as gpd
import numpy as np
import rasterio
from rasterio.features import geometry_mask
from rasterio.windows import Window
from ..config import resolve
from .validation import checksum,validate_within,nonnegative

def fingerprint(payload):return hashlib.sha256(json.dumps(payload,sort_keys=True,default=str).encode()).hexdigest()

def population_key(cfg):
    return fingerprint({'algorithm':'native-count-boundary-fractions-ceil-fringe-v2','boundary':checksum(resolve(cfg,'boundary')),
                        'population':checksum(resolve(cfg,'population')),'metadata':cfg['population']})

def heat_key(cfg):
    manifest=resolve(cfg,'landsat_manifest');doc=json.loads(manifest.read_text())
    assets={str(manifest.parent/s[k]):checksum(manifest.parent/s[k]) for s in doc['scenes'] for k in ['st_b10','qa_pixel','qa_radsat','st_qa']}
    # Paths aren't part of the key, so an extracted copy remains reproducible.
    return fingerprint({'algorithm':'qa63-radsat-stqa-seasonal-median-v1','boundary':checksum(resolve(cfg,'boundary')),
                        'manifest':checksum(manifest),'assets':sorted(assets.values()),'settings':cfg['heat']})

def validate_population(cfg,boundary):
    source=resolve(cfg,'population')
    with rasterio.open(source) as ds:
        if ds.crs is None or ds.count!=1:raise ValueError('Population raster requires CRS and one band')
        values=ds.read(1,masked=True);valid=values.compressed();nonnegative(valid)
        local=boundary.to_crs(ds.crs)
        inside=geometry_mask(local.geometry,values.shape,ds.transform,invert=True,all_touched=True)
        missing=inside&np.ma.getmaskarray(values)
        bounds=local.total_bounds
        if ds.bounds.left>bounds[0]+abs(ds.res[0]) or ds.bounds.right<bounds[2]-abs(ds.res[0]) or ds.bounds.bottom>bounds[1]+abs(ds.res[1]) or ds.bounds.top<bounds[3]-abs(ds.res[1]):
            raise ValueError('Population raster does not cover study area; reclip/reacquire for selected boundary')
        report={'source_url':cfg['population']['source_url'],'estimate_year':cfg['population']['year'],'units':cfg['population']['units'],
            'crs':str(ds.crs),'bounds':list(ds.bounds),'pixel_size':list(ds.res),'nodata':ds.nodata,
            'nodata_intersecting_cells':int(missing.sum()),'valid_source_cell_sum':float(valid.sum(dtype='float64')),
            'source_min':float(valid.min()) if len(valid) else None,'source_max':float(valid.max()) if len(valid) else None,
            'semantics':'Modelled people per native cell; district edge fractions applied once; not an exact census',
            'duplicate_counting_guard':'Unique native row/column IDs; one contribution per ID','sha256':checksum(source)}
    metadata=cfg['_root']/'data/raw/worldpop_product_metadata.json'
    if metadata.exists():
        product=json.loads(metadata.read_text())
        if product['data_year']!=cfg['population']['year']:raise ValueError('Population metadata year mismatch')
        report['release']=product['release'];report['product_citation']=product.get('citation');report['license']=product.get('licence')
    return report

def validate_temperature(cfg,boundary,path):
    manifest=resolve(cfg,'landsat_manifest');scenes=json.loads(manifest.read_text())['scenes'];maximum_error=0.;compared=0;valid_count=0
    # Validate observed DN->Celsius + masks against existing output in bounded windows.
    with rasterio.open(path) as composite:
        profiles=[];handles=[]
        try:
            for scene in scenes:
                if scene['processing_level']!='L2SP' or scene['collection']!='02' or scene['platform'] not in {'LANDSAT_8','LANDSAT_9'}:raise ValueError('Unsupported thermal product')
                month=int(scene['datetime'][5:7])
                if month not in cfg['heat']['hot_months'] or scene['cloud_cover_percent']>cfg['heat']['max_scene_cloud_percent']:continue
                bands=[]
                for k in ['st_b10','qa_pixel','qa_radsat','st_qa']:
                    p=manifest.parent/scene[k];expected=scene.get('assets',{}).get(k,{}).get('sha256')
                    if expected and checksum(p)!=expected:raise ValueError('Changed satellite source asset')
                    ds=rasterio.open(p);handles.append(ds);bands.append(ds)
                    if (ds.crs,ds.transform,ds.width,ds.height)!=(composite.crs,composite.transform,composite.width,composite.height):
                        raise ValueError('Cached composite validation requires aligned source grids; regenerate with composite() for changed grids')
                profiles.append(bands)
            if not profiles:raise ValueError('No eligible source scenes')
            for y in range(0,composite.height,128):
                window=Window(0,y,composite.width,min(128,composite.height-y));temps=[]
                for bands in profiles:
                    dn=bands[0].read(1,window=window,masked=True).filled(0)
                    qa=bands[1].read(1,window=window,masked=True).astype('int32').filled(65535)
                    sat=bands[2].read(1,window=window,masked=True).astype('int32').filled(65535)
                    uncertainty=bands[3].read(1,window=window,masked=True).astype('int32').filled(65535)
                    valid=(dn>0)&((qa&63)==0)&(sat==0)&(uncertainty*.01<=cfg['heat']['max_st_uncertainty_k'])
                    temps.append(np.where(valid,dn.astype(float)*.00341802+149.-273.15,np.nan).astype('float32'))
                with warnings.catch_warnings():
                    warnings.simplefilter('ignore',RuntimeWarning);expected=np.nanmedian(np.stack(temps),axis=0)
                observed=composite.read(1,window=window,masked=True).filled(np.nan)
                if not np.array_equal(np.isfinite(expected),np.isfinite(observed)):raise ValueError('Composite quality mask differs from source evidence')
                valid=np.isfinite(expected);valid_count+=int(valid.sum());compared+=int(expected.size)
                if valid.any():maximum_error=max(maximum_error,float(np.max(np.abs(expected[valid]-observed[valid]))))
            if maximum_error>1e-4:raise ValueError('Composite does not match DN conversion / QA masked median')
            inside=geometry_mask(boundary.to_crs(composite.crs).geometry,(composite.height,composite.width),composite.transform,invert=True)
            values=composite.read(1,masked=True);fraction=float((inside&~np.ma.getmaskarray(values)).sum()/inside.sum())
            data=values.compressed()
            return {'status':'validated_existing_composite','source_scenes':[{'id':s['scene_id'],'datetime_utc':s['datetime'],'cloud_percent':s['cloud_cover_percent']} for s in scenes],
                'conversion_celsius':'DN * 0.00341802 + 149 - 273.15','qa_pixel_rejected_bits':[0,1,2,3,4,5],
                'max_st_uncertainty_k':cfg['heat']['max_st_uncertainty_k'],'valid_study_fraction':fraction,'compared_pixels':compared,'max_absolute_validation_difference_c':maximum_error,
                'crs':str(composite.crs),'delivered_grid_m':list(composite.res),'native_thermal_resolution_m':100,
                'min_c':float(data.min()),'mean_c':float(data.mean(dtype='float64')),'max_c':float(data.max()),'sha256':checksum(path),
                'limitations':['Three low-cloud dates are not the complete climate of Bengaluru.','Surface temperature is not pedestrian air temperature.','30m delivered pixels are not independent 30m thermal observations.','No temperatures filled in missing regions.']}
        finally:
            for ds in handles:ds.close()

def bootstrap_prior_cache(cfg,prior_report):
    """One-time verified migration of supplied derived outputs, never a report edit."""
    cache=cfg['_root']/'data/processed/validated_cache';cache.mkdir(parents=True,exist_ok=True)
    previous=json.loads(Path(prior_report).read_text());inputs={r['dataset']:r for r in previous['inputs']}
    for key in ['boundary','population','landsat_manifest']:
        if checksum(resolve(cfg,key))!=inputs[key]['sha256']:raise ValueError('Prior cache input changed: '+key)
    boundary=gpd.read_file(resolve(cfg,'boundary')).to_crs(cfg['study_area']['metric_crs'])
    population_report=validate_population(cfg,boundary)
    demand=gpd.read_file(resolve(cfg,'output')/'vector/population_demand.gpkg')
    validate_within(demand,boundary);nonnegative(demand.population)
    if demand.cell_id.duplicated().any():raise ValueError('Repeated population cells')
    if not np.isclose(demand.population.sum(),previous['metrics']['population']['total_population']):raise ValueError('Cached total mismatch')
    demand.to_parquet(cache/'population.parquet',index=False)
    (cache/'population.json').write_text(json.dumps({'key':population_key(cfg),'stats':previous['metrics']['population'],'validation':population_report},indent=2))
    heat_path=cache/'land_surface_temperature.tif'
    validation=validate_temperature(cfg,boundary,heat_path)
    (cache/'heat.json').write_text(json.dumps({'key':heat_key(cfg),'stats':previous['metrics']['heat'],'validation':validation},indent=2))
    return population_report,validation
