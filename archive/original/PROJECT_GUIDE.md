# Bangalore GIS Analysis Project Guide

This project performs a GIS suitability analysis for finding optimal park locations in Bengaluru (Urban).

## 1. Project Overview
The analysis identifies "Park Deserts" (underserved areas) and calculates a suitability score for new parks based on:
- **Distance to existing parks** (Maximize distance).
- **Population density proxy** (Prioritize residential areas).

## 2. How to Run

### Prerequisites
- Python 3.x
- Libraries: `geopandas`, `osmnx`, `pandas`, `shapely`, `matplotlib`

### Steps
1.  **Process Data**:
    Extracts parks and residential areas from local OSM shapefiles and clips them to the Bengaluru Urban boundary.
    ```bash
    python src/process_local_data.py
    ```

2.  **Run Analysis**:
    Generates the grid, calculates scores, and exports layers.
    ```bash
    python src/analysis_bangalore.py
    ```

## 3. Output Files
Files are generated in `output/bangalore/qgis_layers`:

| File Name | Description |
| :--- | :--- |
| `study_area_boundary.geojson` | Boundary of Bengaluru Urban. |
| `existing_parks.geojson` | Existing parks and green spaces. |
| `service_areas.geojson` | 800m buffer zones around parks. |
| `park_deserts.geojson` | Areas outside the 800m service range. |
| `suitability_grid.geojson` | 100m grid with suitability scores (0-1). |

## 4. QGIS Visualization Guide

To visualize the results effectively in QGIS, load the files and arrange them in the following order (Top to Bottom).

### Layer Order & Symbology

#### 1. `study_area_boundary` (Top Layer)
- **Style**: Outline only (No Brush).
- **Stroke Color**: Black.
- **Stroke Width**: 0.66 mm (Thick).

#### 2. `existing_parks`
- **Style**: Simple Fill.
- **Fill Color**: Dark Green (`#228b22`).
- **Stroke**: Transparent (No Pen).

#### 3. `park_deserts`
- **Style**: Simple Fill.
- **Fill Color**: Orange or Red (`#ff4500`).
- **Opacity**: 50% (Semi-transparent).

#### 4. `service_areas`
- **Style**: Simple Fill.
- **Fill Color**: Light Blue (`#00bfff`).
- **Opacity**: 30% (Semi-transparent).

#### 5. `suitability_grid` (Bottom Layer)
This is the most important layer. Follow these steps to create a heatmap-like visualization:

1.  **Right-click** on the `suitability_grid` layer and select **Properties**.
2.  Go to the **Symbology** tab.
3.  Change the top dropdown from *Single Symbol* to **Graduated**.
4.  **Value**: Select `final_score` from the dropdown.
5.  **Color Ramp**:
    - Choose a ramp like **RdYlGn** (Red to Yellow to Green).
    - **Important**: Ensure **Red** is on the **Left** (Low Values) and **Green** is on the **Right** (High Values).
    - *Check*: Look at the list of classes after clicking "Classify". The top value (lowest number, e.g., 0.0 - 0.2) should have a Red symbol. If it's Green, click the arrow next to "Color Ramp" and select **Invert Color Ramp**.
6.  **Classes**:
    - **Mode**: Select **Equal Interval** or **Quantile**.
    - **Classes**: Set to **5** or **10**.
7.  **Remove Borders** (Crucial Step):
    - Click on **Symbol** (the button showing the color bar).
    - Click on **Simple Fill**.
    - Change **Stroke style** to **No Pen**.
    - *Why?* This removes the borders between the 100m grid cells, making the map look like a smooth continuous surface instead of a grid of boxes.
8.  Click **Classify** to generate the ranges.
9.  Click **Apply** and **OK**.

#### 6. Base Map
- Add **OpenStreetMap** via XYZ Tiles or QuickMapServices plugin for context.
