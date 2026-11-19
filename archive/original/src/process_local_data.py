import geopandas as gpd
import osmnx as ox
import pandas as pd
import os
from shapely.ops import unary_union

# Constants
DATA_RAW = "data/raw"
DATA_PROCESSED = "data/processed"
LOCAL_OSM_DIR = os.path.join(DATA_RAW, "southern_zone_osm")

def main():
    os.makedirs(DATA_PROCESSED, exist_ok=True)
    
    # 1. Fetch Boundary for Bengaluru Urban
    print("Fetching boundary for Bengaluru Urban...")
    try:
        # Try fetching the district specifically
        gdf_boundary = ox.geocode_to_gdf("Bengaluru Urban, Karnataka, India")
        
        # Save boundary
        boundary_path = os.path.join(DATA_PROCESSED, "bangalore_boundary.geojson")
        gdf_boundary.to_file(boundary_path, driver="GeoJSON")
        print(f"Saved boundary to {boundary_path}")
    except Exception as e:
        print(f"Error fetching boundary: {e}")
        return

    # 2. Load Local Shapefiles
    print("Loading local shapefiles...")
    landuse_path = os.path.join(LOCAL_OSM_DIR, "gis_osm_landuse_a_free_1.shp")
    pois_path = os.path.join(LOCAL_OSM_DIR, "gis_osm_pois_a_free_1.shp")
    
    if not os.path.exists(landuse_path) or not os.path.exists(pois_path):
        print("Error: Local shapefiles not found.")
        return

    gdf_landuse = gpd.read_file(landuse_path)
    gdf_pois = gpd.read_file(pois_path)
    
    # Ensure CRS matches boundary (usually EPSG:4326 for OSM)
    if gdf_landuse.crs != gdf_boundary.crs:
        gdf_landuse = gdf_landuse.to_crs(gdf_boundary.crs)
    if gdf_pois.crs != gdf_boundary.crs:
        gdf_pois = gdf_pois.to_crs(gdf_boundary.crs)

    # 3. Process Parks
    print("Processing Parks...")
    # Filter Landuse
    parks_lu = gdf_landuse[gdf_landuse['fclass'].isin(['park', 'recreation_ground', 'grass', 'garden', 'playground'])]
    # Filter POIs
    parks_pois = gdf_pois[gdf_pois['fclass'].isin(['park', 'garden', 'playground'])]
    
    # Combine
    gdf_parks = pd.concat([parks_lu, parks_pois], ignore_index=True)
    
    # Clip to boundary
    print("Clipping Parks to boundary...")
    gdf_parks = gpd.clip(gdf_parks, gdf_boundary)
    
    # Save Parks
    parks_out_path = os.path.join(DATA_RAW, "bangalore_parks.geojson")
    gdf_parks.to_file(parks_out_path, driver="GeoJSON")
    print(f"Saved {len(gdf_parks)} parks to {parks_out_path}")

    # 4. Process Residential Land Use
    print("Processing Residential Land Use...")
    # Filter Landuse
    residential = gdf_landuse[gdf_landuse['fclass'] == 'residential']
    
    # Clip to boundary
    print("Clipping Residential areas to boundary...")
    gdf_residential = gpd.clip(residential, gdf_boundary)
    
    # Rename 'fclass' to 'landuse' for compatibility with analysis script
    gdf_residential = gdf_residential.rename(columns={'fclass': 'landuse'})
    
    # Save Land Use
    lu_out_path = os.path.join(DATA_RAW, "bangalore_landuse.geojson")
    gdf_residential.to_file(lu_out_path, driver="GeoJSON")
    print(f"Saved {len(gdf_residential)} residential areas to {lu_out_path}")

if __name__ == "__main__":
    main()
