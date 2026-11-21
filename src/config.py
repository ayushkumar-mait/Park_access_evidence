from pathlib import Path
import yaml
from pyproj import CRS

def load_config(path=None,study_area=None):
    path = Path(path or Path(__file__).resolve().parents[1] / 'config/config.yaml').resolve()
    cfg = yaml.safe_load(path.read_text())
    cfg['_root'] = path.parent.parent
    if study_area is not None:
        option=cfg.get('study_areas',{}).get(study_area)
        if not option or not option.get('boundary') or option.get('validated') is False:
            raise ValueError('Selected study boundary is unavailable or unvalidated; provide source, version, geometry and validated flag')
        cfg['study_area']={**cfg['study_area'],**option}
        cfg['_selected_study_area']=study_area
        cfg['paths']['output']='output/'+study_area
    crs = CRS(cfg['study_area']['metric_crs'])
    if not crs.is_projected or any(a.unit_name != 'metre' for a in crs.axis_info):
        raise ValueError('Distance calculations require a projected CRS in metres')
    if cfg['model']['top_n'] < 1 or cfg['baseline']['cell_size_m'] <= 0:
        raise ValueError('Invalid site count or grid size')
    if cfg['accessibility']['selection_threshold_m']<=0 or any(t<=0 for t in cfg['accessibility']['thresholds_m']):
        raise ValueError('Walking thresholds must be positive')
    if cfg['land']['min_area_m2']<=0 or cfg['land']['landcover_resolution_m']<=0:
        raise ValueError('Land dimensions must be positive')
    if not 0<=cfg['model'].get('min_beneficiary_heat_fraction',.8)<=1:
        raise ValueError('Heat sample coverage must be between zero and one')
    for group in ['weights', 'scenarios']:
        entries = [cfg['model'][group]] if group == 'weights' else cfg['model'][group].values()
        for weights in entries:
            if set(weights) != {'population','deficit','feasibility','heat','connectivity'}:
                raise ValueError('All five model criteria must be configured')
            if any(v < 0 for v in weights.values()) or abs(sum(weights.values()) - 1) > 1e-9:
                raise ValueError('Weights must be nonnegative and sum to one')
    return cfg

def resolve(cfg, key):
    value = cfg['paths'][key] if key in cfg['paths'] else cfg['study_area'][key]
    return cfg['_root'] / value
