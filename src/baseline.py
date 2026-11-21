"""Repaired original model; land-use presence is explicitly NOT population."""
import geopandas as gpd
import numpy as np
from shapely import box

def run_baseline(boundary, parks, residential, cell_size=100, radius=800):
    area = boundary.geometry.union_all()
    union = parks.geometry.union_all()
    service = parks.buffer(radius,resolution=16).union_all().intersection(area)
    layers = {
        'euclidean_service':gpd.GeoDataFrame(geometry=[service],crs=boundary.crs),
        'euclidean_desert':gpd.GeoDataFrame(geometry=[area.difference(service)],crs=boundary.crs)}
    xmin,ymin,xmax,ymax = boundary.total_bounds
    chunks=[]
    # Bound memory by constructing 64 grid rows at a time; spatial index clips first.
    xs=np.arange(xmin,xmax,cell_size)
    for ybase in np.arange(ymin,ymax,cell_size*64):
        ys=np.arange(ybase,min(ybase+cell_size*64,ymax),cell_size)
        x,y=np.meshgrid(xs,ys)
        cells=gpd.GeoDataFrame(geometry=box(x.ravel(),y.ravel(),x.ravel()+cell_size,y.ravel()+cell_size),crs=boundary.crs)
        cells=gpd.clip(cells,boundary)
        if cells.empty: continue
        centroids=cells.copy();centroids.geometry=centroids.geometry.centroid
        nearest=gpd.sjoin_nearest(centroids,parks[['geometry']],how='left',distance_col='distance_m')
        cells['distance_m']=nearest.groupby(level=0).distance_m.min().reindex(cells.index)
        joined=gpd.sjoin(cells,residential[['geometry']],how='inner',predicate='intersects')
        cells['residential_presence']=cells.index.isin(joined.index).astype(int)
        chunks.append(cells)
    import pandas as pd
    grid=gpd.GeoDataFrame(pd.concat(chunks,ignore_index=True),crs=boundary.crs)
    maximum=grid.distance_m.max()
    grid['baseline_score']=0.6*(grid.distance_m/maximum if maximum>0 else 0)+0.4*grid.residential_presence
    layers['baseline_grid']=grid
    return layers
