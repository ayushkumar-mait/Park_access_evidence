import geopandas as gpd
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import os
from shapely.ops import unary_union
from shapely.geometry import box

# Constants
DATA_RAW = "data/raw"
DATA_PROCESSED = "data/processed"
OUTPUT_DIR = "output/bangalore"
CRS_PROJ = "EPSG:32643" # UTM Zone 43N (Same for Bangalore)

def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    
    print("Loading datasets for Bangalore...")
    # Load Boundary
    gdf_boundary = gpd.read_file(os.path.join(DATA_PROCESSED, "bangalore_boundary.geojson"))
    gdf_boundary = gdf_boundary.to_crs(CRS_PROJ)
    
    # Load Parks
    gdf_parks = gpd.read_file(os.path.join(DATA_RAW, "bangalore_parks.geojson"))
    gdf_parks = gdf_parks.to_crs(CRS_PROJ)
    gdf_parks = gpd.clip(gdf_parks, gdf_boundary)
    
    # Load Land Use (Moved to later check)
    # gdf_lu = gpd.read_file(os.path.join(DATA_RAW, "bangalore_landuse.geojson"))
    # gdf_lu = gdf_lu.to_crs(CRS_PROJ)
    # gdf_lu = gpd.clip(gdf_lu, gdf_boundary)

    print("Datasets loaded and projected.")

    # --- 1. Park Desert Identification ---
    print("Identifying Park Deserts...")
    # Buffer parks by 800m
    park_buffer = gdf_parks.buffer(800)
    park_service_area = unary_union(park_buffer)
    
    gdf_service = gpd.GeoDataFrame(geometry=[park_service_area], crs=CRS_PROJ)
    
    # Underserved Areas
    underserved = gdf_boundary.difference(park_service_area)
    gdf_underserved = gpd.GeoDataFrame(geometry=underserved, crs=CRS_PROJ)
    
    # --- 2. Suitability Analysis ---
    print("Performing Suitability Analysis...")
    
    # Grid Generation (100m)
    cell_size = 100
    xmin, ymin, xmax, ymax = gdf_boundary.total_bounds
    rows = int(np.ceil((ymax - ymin) / cell_size))
    cols = int(np.ceil((xmax - xmin) / cell_size))
    
    grid_cells = []
    for i in range(cols):
        for j in range(rows):
            x1 = xmin + i * cell_size
            y1 = ymin + j * cell_size
            x2 = x1 + cell_size
            y2 = y1 + cell_size
            grid_cells.append(box(x1, y1, x2, y2))
            
    gdf_grid = gpd.GeoDataFrame(geometry=grid_cells, crs=CRS_PROJ)
    gdf_grid = gpd.sjoin(gdf_grid, gdf_boundary, how="inner", predicate="intersects")
    gdf_grid = gdf_grid.reset_index(drop=True)
    print(f"Generated {len(gdf_grid)} grid cells.")

    # Criteria 1: Distance to Parks (Maximize distance)
    parks_union = unary_union(gdf_parks.geometry)
    gdf_grid['dist_to_park'] = gdf_grid.geometry.centroid.distance(parks_union)
    max_dist = gdf_grid['dist_to_park'].max()
    gdf_grid['score_dist'] = gdf_grid['dist_to_park'] / max_dist

    # Criteria 2: Population Density Proxy (Residential Land Use)
    # If a grid cell intersects with 'residential' land use, it gets a higher score.
    print("Calculating Population Proxy (Residential Land Use)...")
    
    lu_file = os.path.join(DATA_RAW, "bangalore_landuse.geojson")
    if os.path.exists(lu_file):
        try:
            gdf_lu = gpd.read_file(lu_file)
            gdf_lu = gdf_lu.to_crs(CRS_PROJ)
            gdf_lu = gpd.clip(gdf_lu, gdf_boundary)
            
            # Filter for residential land use
            if 'landuse' in gdf_lu.columns:
                residential = gdf_lu[gdf_lu['landuse'] == 'residential']
            else:
                residential = gdf_lu
            
            if not residential.empty:
                res_union = unary_union(residential.geometry)
                gdf_grid['is_residential'] = gdf_grid.geometry.intersects(res_union).astype(int)
                # Final Score: 60% Distance, 40% Residential
                gdf_grid['final_score'] = (0.6 * gdf_grid['score_dist']) + (0.4 * gdf_grid['is_residential'])
                print("Used Residential Land Use for scoring.")
            else:
                print("No residential land use found. Using only Distance score.")
                gdf_grid['final_score'] = gdf_grid['score_dist']
        except Exception as e:
            print(f"Error processing land use: {e}. Using only Distance score.")
            gdf_grid['final_score'] = gdf_grid['score_dist']
    else:
        print("Land Use file not found. Using only Distance score.")
        gdf_grid['final_score'] = gdf_grid['score_dist']
    
    # --- QGIS Exports ---
    print("Exporting layers for QGIS...")
    qgis_dir = os.path.join(OUTPUT_DIR, "qgis_layers")
    os.makedirs(qgis_dir, exist_ok=True)
    
    def save_qgis_layer(gdf, filename):
        gdf_wgs84 = gdf.to_crs("EPSG:4326")
        output_path = os.path.join(qgis_dir, filename)
        gdf_wgs84.to_file(output_path, driver="GeoJSON")
        print(f"Saved {filename}")

    save_qgis_layer(gdf_underserved, "park_deserts.geojson")
    save_qgis_layer(gdf_service, "service_areas.geojson")
    save_qgis_layer(gdf_grid, "suitability_grid.geojson")
    save_qgis_layer(gdf_parks, "existing_parks.geojson")
    save_qgis_layer(gdf_boundary, "study_area_boundary.geojson")
    
    print(f"Bangalore analysis complete. Output in {qgis_dir}")

if __name__ == "__main__":
    main()
