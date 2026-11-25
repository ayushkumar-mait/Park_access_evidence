import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from rasterio.features import geometry_mask
from rasterio.windows import from_bounds, Window
from shapely.geometry import Point, box
from ..data.validation import nonnegative

def demand_from_raster(path,boundary,units='people_per_cell'):
    """Keep native raster grid, apportion edge cells by projected overlap area.

    No population resampling is needed: cell counts remain counts and unique IDs
    are derived from native row/column. Density explicitly requires different units.
    """
    if units not in {'people_per_cell','people_per_km2'}: raise ValueError('Unknown population units')
    import shapely
    from pyproj import Transformer
    frames=[];source_total=0.;missing_cells=0
    with rasterio.open(path) as ds:
        if ds.crs is None or ds.count!=1:raise ValueError('Expected single-band population raster with CRS')
        if ds.transform.b or ds.transform.d:raise ValueError('Rotated population grids unsupported')
        area=boundary.geometry.union_all();shapely.prepare(area)
        native=boundary.to_crs(ds.crs).geometry.union_all()
        project=Transformer.from_crs(ds.crs,boundary.crs,always_xy=True)
        bounds=from_bounds(*native.bounds,ds.transform)
        col0=int(np.floor(bounds.col_off));row0=int(np.floor(bounds.row_off))
        col1=int(np.ceil(bounds.col_off+bounds.width));row1=int(np.ceil(bounds.row_off+bounds.height))
        win=Window(col0,row0,col1-col0,row1-row0).intersection(Window(0,0,ds.width,ds.height))
        for _,block in ds.block_windows(1):
            if not rasterio.windows.intersect(block,win):continue
            block=block.intersection(win);values=ds.read(1,window=block,masked=True)
            transform=ds.window_transform(block)
            inside=geometry_mask([native],values.shape,transform,invert=True,all_touched=True)
            missing=np.ma.getmaskarray(values);missing_cells+=int((inside&missing).sum())
            rr,cc=np.where(inside&~missing)
            if not len(rr):continue
            v=values.data[rr,cc].astype(float);nonnegative(v)
            x0,y0=transform*(cc,rr);x1,y1=transform*(cc+1,rr+1)
            polygons=shapely.transform(shapely.box(np.minimum(x0,x1),np.minimum(y0,y1),np.maximum(x0,x1),np.maximum(y0,y1)),project.transform,interleaved=False)
            covered=shapely.covers(area,polygons);touch=~covered&shapely.intersects(area,polygons)
            keep=covered|touch
            rr=rr[keep];cc=cc[keep];v=v[keep];polygons=polygons[keep];covered=covered[keep]
            parts=polygons.copy()
            if (~covered).any():parts[~covered]=shapely.intersection(parts[~covered],area)
            cell_area=shapely.area(parts);full_area=shapely.area(polygons);fraction=cell_area/full_area
            counts=v*fraction if units=='people_per_cell' else v*cell_area/1e6
            source_total+=float(counts.sum());positive=(counts>0)&(cell_area>0)
            if not positive.any():continue
            counts=counts[positive];cell_area=cell_area[positive]
            frames.append(gpd.GeoDataFrame({'cell_id':[f'r{int(block.row_off)+r}_c{int(block.col_off)+c}' for r,c in zip(rr[positive],cc[positive])],
                'population':counts,'cell_area_m2':cell_area,'density_km2':counts/cell_area*1e6,
                'boundary_fraction':fraction[positive]},geometry=shapely.point_on_surface(parts[positive]),crs=boundary.crs))
    columns=['cell_id','population','cell_area_m2','density_km2','boundary_fraction','geometry']
    demand=gpd.GeoDataFrame(pd.concat(frames,ignore_index=True),crs=boundary.crs) if frames else gpd.GeoDataFrame(columns=columns,geometry='geometry',crs=boundary.crs)
    if demand.cell_id.duplicated().any():raise AssertionError('Duplicate native population cell')
    if not np.isclose(demand.population.sum(),source_total):raise AssertionError('Population conservation failed')
    return demand,{'total_population':source_total,'nodata_boundary_cells':missing_cells,'method':'native cells; projected boundary-area fractions; vectorized blocks; uniform within edge cell'}

def coverage_statistics(demand,thresholds):
    if demand.cell_id.duplicated().any(): raise ValueError('Duplicate population cells')
    nonnegative(demand.population)
    total=float(demand.population.sum());rows=[]
    for t in thresholds:
        served=float(demand.loc[demand.walking_distance_m<=t,'population'].sum())
        rows.append({'threshold_m':t,'total_population':total,'served_population':served,
                     'underserved_population':total-served,'served_percent':100*served/total if total else 0})
    return pd.DataFrame(rows)

def ward_statistics(demand,wards,threshold):
    if 'ward_id' not in wards: raise ValueError('Wards require a unique ward_id')
    if wards.ward_id.duplicated().any(): raise ValueError('Duplicate ward IDs')
    joined=gpd.sjoin(demand,wards[['ward_id','geometry']].to_crs(demand.crs),how='left',predicate='intersects')
    if joined.cell_id.duplicated().any(): raise ValueError('Overlapping ward boundaries assign demand twice')
    joined['underserved_population']=joined.population.where(joined.walking_distance_m>threshold,0)
    return joined.groupby('ward_id',dropna=False)[['population','underserved_population']].sum().reset_index()
