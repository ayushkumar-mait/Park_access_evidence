import json
from pathlib import Path
import numpy as np
import rasterio
from rasterio.mask import mask
from rasterio.warp import reproject,Resampling

def temperature_celsius(dn,qa_pixel,qa_radsat,st_qa,max_uncertainty=2):
    dn=np.asarray(dn);qa=np.asarray(qa_pixel,dtype='uint16')
    # Landsat 8/9 C2 QA: fill, dilated cloud, cirrus, cloud, cloud shadow, snow.
    bad=(qa & 0b111111)!=0
    bad |= (np.asarray(qa_radsat)!=0) | (dn==0) | (np.asarray(st_qa)*0.01>max_uncertainty)
    return np.where(bad,np.nan,dn.astype(float)*0.00341802+149.0-273.15)

def composite(manifest_path,boundary,output,settings):
    manifest_path=Path(manifest_path); scenes=json.loads(manifest_path.read_text())['scenes']
    arrays=[];metadata=[];reference=None
    for scene in scenes:
        from datetime import datetime
        date=datetime.fromisoformat(scene['datetime'].replace('Z','+00:00'))
        if date.month not in settings['hot_months']: continue
        if settings.get('year') and date.year!=settings['year']: continue
        if scene['cloud_cover_percent']>settings['max_scene_cloud_percent']: continue
        if scene.get('platform') not in {'LANDSAT_8','LANDSAT_9'} or scene.get('processing_level')!='L2SP':
            raise ValueError('Only Landsat 8/9 C2 Level-2 surface-temperature scenes accepted')
        if scene.get('collection')!='02': raise ValueError('Expected Landsat Collection 2')
        paths={key:manifest_path.parent/scene[key] for key in ['st_b10','qa_pixel','qa_radsat','st_qa']}
        from ..data.validation import checksum
        for key,path in paths.items():
            expected=scene.get('assets',{}).get(key,{}).get('sha256')
            if expected and checksum(path)!=expected:raise ValueError(f'Scene asset checksum mismatch: {key}')
        with rasterio.open(paths['st_b10']) as ds:
            data,tr=mask(ds,boundary.to_crs(ds.crs).geometry,crop=True,filled=False)
            profile=ds.profile.copy(); profile.update(height=data.shape[1],width=data.shape[2],transform=tr)
            stack=[data[0].filled(0)]
            for key in ['qa_pixel','qa_radsat','st_qa']:
                with rasterio.open(paths[key]) as q:
                    if (q.crs,q.transform,q.width,q.height)!=(ds.crs,ds.transform,ds.width,ds.height):
                        raise ValueError('Scene quality bands must align exactly with ST_B10')
                    a,_=mask(q,boundary.to_crs(q.crs).geometry,crop=True,filled=False)
                    stack.append(a[0].astype('int32').filled(65535))
            temp=temperature_celsius(*stack,settings['max_st_uncertainty_k']).astype('float32')
        if reference is None: reference=profile
        elif (profile['crs'],profile['transform'],profile['height'],profile['width']) != (reference['crs'],reference['transform'],reference['height'],reference['width']):
            aligned=np.full((reference['height'],reference['width']),np.nan,dtype='float32')
            reproject(temp,aligned,src_transform=profile['transform'],src_crs=profile['crs'],src_nodata=np.nan,
                      dst_transform=reference['transform'],dst_crs=reference['crs'],dst_nodata=np.nan,resampling=Resampling.bilinear)
            temp=aligned
        arrays.append(temp); metadata.append(scene)
    if not arrays: raise ValueError('No valid hot-season Landsat scenes')
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter('ignore',RuntimeWarning); result=np.nanmedian(np.stack(arrays),axis=0)
    inside=rasterio.features.geometry_mask(boundary.to_crs(reference['crs']).geometry,result.shape,reference['transform'],invert=True)
    result[~inside]=np.nan
    fraction=float(np.isfinite(result[inside]).mean())
    if fraction<settings['min_valid_fraction']: raise ValueError('Insufficient valid hot-season temperature coverage')
    Path(output).parent.mkdir(parents=True,exist_ok=True)
    reference.update(dtype='float32',count=1,nodata=-9999,compress='deflate')
    with rasterio.open(output,'w',**reference) as dst: dst.write(np.where(np.isfinite(result),result,-9999).astype('float32'),1)
    return {'scenes':metadata,'valid_fraction':fraction,'min_c':float(np.nanmin(result)),
            'mean_c':float(np.nanmean(result)),'max_c':float(np.nanmax(result)),
            'native_thermal_resolution_m':100,'delivered_pixel_size_m':30,'quantity':'land surface temperature, not air temperature'}

def sample_heat(path,points):
    with rasterio.open(path) as ds:
        p=points.to_crs(ds.crs)
        values=np.array([np.nan if np.ma.is_masked(v[0]) else float(v[0]) for v in ds.sample(zip(p.geometry.x,p.geometry.y),masked=True)],dtype=float)
        if ds.nodata is not None: values[values==ds.nodata]=np.nan
        return values
