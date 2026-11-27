"""Render neighborhood route checks from genuine saved paths and mapped context."""
import argparse
import json
import sys
from pathlib import Path

import geopandas as gpd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.config import load_config, resolve


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config')
    parser.add_argument('--study-area', choices=['district', 'municipal'])
    args = parser.parse_args()
    cfg = load_config(args.config, args.study_area)
    out = resolve(cfg, 'output')
    report = json.loads((out / 'reports/run_report.json').read_text())
    if report['status'] != 'complete':
        raise ValueError('Complete analysis first')
    routes = gpd.read_file(out / 'vector/sample_routes.gpkg')
    records = []
    for number, row in enumerate(routes.itertuples(), 1):
        xmin, ymin, xmax, ymax = row.geometry.buffer(150).bounds
        bbox = (xmin, ymin, xmax, ymax)
        fig, ax = plt.subplots(figsize=(8, 8))
        for name, color in [('building_exclusions', '#aaaaaa'), ('water_exclusions', '#77b5cd'), ('public_parks', '#a4cdb0')]:
            local = gpd.read_file(out / 'vector' / (name + '.gpkg'), bbox=bbox)
            if len(local):
                local.plot(ax=ax, color=color, edgecolor='none')
        network = gpd.read_file(out / 'vector/pedestrian_network.gpkg', bbox=bbox)
        if len(network):
            network.plot(ax=ax, color='#c6c9cc', linewidth=.5)
        gpd.GeoSeries([row.geometry], crs=routes.crs).plot(ax=ax, color='#1969b5', linewidth=2)
        ax.set_xlim(xmin, xmax)
        ax.set_ylim(ymin, ymax)
        ax.set_aspect('equal')
        ax.set_xlabel('Easting (m)')
        ax.set_ylabel('Northing (m)')
        ax.set_title(f'Route {number}: {row.cell_id} ({row.scenario})\nConnector-inclusive distance: {row.reported_distance_m:.1f} m; field review pending', fontsize=11)
        length = 100
        x = xmin + .06 * (xmax - xmin)
        y = ymin + .06 * (ymax - ymin)
        ax.plot([x, x + length], [y, y], color='black', linewidth=3)
        ax.text(x, y + .02 * (ymax - ymin), '100 m', fontsize=8)
        ax.annotate('N', xy=(.94, .94), xytext=(.94, .83), xycoords='axes fraction', ha='center', arrowprops={'facecolor': 'black', 'width': 2})
        ax.legend(handles=[Line2D([0], [0], color='#1969b5', label='Saved source-topology route'), Line2D([0], [0], color='#c6c9cc', label='Mapped walking network'), Patch(color='#aaaaaa', label='Mapped buildings'), Patch(color='#77b5cd', label='Mapped water'), Patch(color='#a4cdb0', label='Public/permissive park class')], fontsize=7, loc='upper left')
        fig.text(.08, .025, f'{routes.crs} | © OSM contributors, ODbL | See bundled source metadata\nMapped context and numerical route check; actual gates, connectors and passage require field evidence.', fontsize=7)
        fig.subplots_adjust(bottom=.13, top=.90)
        path = out / 'maps' / f'sample_route_{number:02d}_detail.png'
        fig.savefig(path, dpi=150, bbox_inches='tight')
        plt.close(fig)
        records.append({'cell_id': row.cell_id, 'file': 'maps/' + path.name, 'distance_matches': bool(row.distance_matches), 'field_review': 'pending'})
    (out / 'reports/route_detail_maps.json').write_text(json.dumps({'run_started_utc': report['started_utc'], 'routes': records}, indent=2))
    print(json.dumps({'route_detail_maps': len(records)}))


if __name__ == '__main__':
    main()
