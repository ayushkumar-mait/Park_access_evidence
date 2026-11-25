import geopandas as gpd
import rasterio
from rasterio.mask import mask
from rasterio.warp import calculate_default_transform,reproject,Resampling
from rasterio.features import shapes
import numpy as np
from shapely.geometry import shape

def open_land(path,boundary,classes,resolution=20):
    with rasterio.open(path) as ds:
        if ds.crs is None: raise ValueError('Land cover CRS missing')
        b=boundary.to_crs(ds.crs)
        data,transform=mask(ds,b.geometry,crop=True,filled=False)
        values=data[0]
        # Preserve class IDs; never use bilinear resampling for categorical data.
        eligible=np.isin(values.filled(0),classes)&~np.ma.getmaskarray(values)
        source=np.where(eligible,1,0).astype('uint8')
        bounds=rasterio.transform.array_bounds(*source.shape,transform)
        dst_t,w,h=calculate_default_transform(ds.crs,boundary.crs,source.shape[1],source.shape[0],*bounds,resolution=resolution)
        dst=np.zeros((h,w),dtype='uint8')
        reproject(source,dst,src_transform=transform,src_crs=ds.crs,dst_transform=dst_t,dst_crs=boundary.crs,resampling=Resampling.nearest)
    polygons=[shape(g) for g,v in shapes(dst,mask=dst.astype(bool),transform=dst_t,connectivity=4) if v==1]
    return gpd.GeoDataFrame(geometry=polygons,crs=boundary.crs)
