import os
import geopandas as gpd
import osmnx as ox
import pandas as pd

# Constants
DATA_RAW = "data/raw"
DATA_PROCESSED = "data/processed"
DISTRICTS_PATH = os.path.join(DATA_RAW, "India_Districts.geojson")

def main():
    # 1. Load District Boundary
    print("Loading District Boundary...")
    if not os.path.exists(DISTRICTS_PATH):
        print(f"Error: {DISTRICTS_PATH} not found.")
        return

    gdf_districts = gpd.read_file(DISTRICTS_PATH)
    
    # Filter for Karnataka state and Bangalore Urban district
    print("Filtering for Bengaluru (Urban)...")
    
    # 1. Filter for State = KARNATAKA
    karnataka_districts = gdf_districts[gdf_districts['state'].astype(str).str.upper() == 'KARNATAKA']
    
    if karnataka_districts.empty:
        print("Error: Could not find state 'KARNATAKA'.")
        return

    # 2. Filter for District = Bengaluru (Urban)
    # Using contains because of potential encoding issues (e.g. Bengal#ru)
    # Matching "Bengal" and "Urban" should be safe enough for Karnataka
    bangalore_matches = karnataka_districts[
        karnataka_districts['district'].astype(str).str.contains("Bengal", case=False, na=False) & 
        karnataka_districts['district'].astype(str).str.contains("Urban", case=False, na=False)
    ]
    
    if bangalore_matches.empty:
        print("Error: Could not find district 'Bengaluru (Urban)' in Karnataka.")
        print("Available districts:", karnataka_districts['district'].unique())
        return
        
    bangalore_district = bangalore_matches.iloc[0]
    print(f"Found District: {bangalore_district['district']}")

    # Create a GeoDataFrame for Bangalore
    gdf_bangalore = gpd.GeoDataFrame([bangalore_district], crs=gdf_districts.crs)
    
    # Save Bangalore boundary
    bangalore_path = os.path.join(DATA_PROCESSED, "bangalore_boundary.geojson")
    gdf_bangalore.to_file(bangalore_path, driver="GeoJSON")
    print(f"Saved Bangalore boundary to {bangalore_path}")

    # 2. Download Parks (Leisure=park)
    print("Downloading Parks data from OSM...")
    try:
        tags = {'leisure': ['park', 'garden', 'playground'], 'landuse': ['recreation_ground', 'grass']}
        # Using bbox because polygon might be too complex or fail
        minx, miny, maxx, maxy = gdf_bangalore.total_bounds
        gdf_parks = ox.features_from_bbox(bbox=(maxy, miny, maxx, minx), tags=tags)
        
        # Clip to boundary
        gdf_parks = gpd.clip(gdf_parks, gdf_bangalore)
        
        parks_path = os.path.join(DATA_RAW, "bangalore_parks.geojson")
        gdf_parks.to_file(parks_path, driver="GeoJSON")
        print(f"Saved Parks data to {parks_path}")
    except Exception as e:
        print(f"Failed to download parks: {e}")

    # 3. Download Land Use (for suitability and population proxy)
    # We will fetch 'residential' landuse to use as a proxy for population density
    print("Downloading Land Use data from OSM...")
    try:
        # Fetch only residential to reduce size and avoid timeouts
        tags_lu = {'landuse': ['residential']} 
        gdf_lu = ox.features_from_polygon(gdf_bangalore.geometry.iloc[0], tags_lu)
        
        lu_path = os.path.join(DATA_RAW, "bangalore_landuse.geojson")
        gdf_lu.to_file(lu_path, driver="GeoJSON")
        print(f"Saved Land Use data to {lu_path}")
    except Exception as e:
        print(f"Failed to download land use: {e}")

if __name__ == "__main__":
    main()
