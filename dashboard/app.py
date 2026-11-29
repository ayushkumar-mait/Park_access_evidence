from pathlib import Path
import json
import sys
import geopandas as gpd
import numpy as np
import pandas as pd
import folium
import streamlit as st
from streamlit_folium import st_folium
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from src.suitability.scoring import score,CRITERIA
from src.suitability.optimization import select_sites

st.set_page_config(page_title='Bengaluru Park Planning',layout='wide')
st.title('Bengaluru Park Planning')
st.caption('Pedestrian access, population need, physical land screening and surface heat')
config=__import__('yaml').safe_load((ROOT/'config/config.yaml').read_text())
output=ROOT/config['paths']['output']
available_runs=[output]+[d for d in (ROOT/'output').glob('*') if d.is_dir() and (d/'reports/run_report.json').exists() and d!=output]
if len(available_runs)>1:
    selected_run=st.sidebar.selectbox('Study run',available_runs,format_func=lambda p:str(p.relative_to(ROOT)),key='study_run')
    output=selected_run
report_file=output/'reports/run_report.json'
if not report_file.exists():
    st.info('Run python scripts/run_analysis.py --mode available to prepare local results.');st.stop()
report=json.loads(report_file.read_text())
config=report.get('effective_config',config)
st.warning('Preliminary planning evidence. Legal availability is unverified unless supported by an explicit verified parcel record. Surface temperature is not air temperature.')
st.caption(f"Study area: {report['study_area']['name']} | Run: {report['started_utc']}")
blocked={k:v.get('reason') for k,v in report['stages'].items() if v['status']!='complete'}
if blocked:
    with st.expander('Missing data and incomplete analyses',expanded=True):
        for name,reason in blocked.items():st.write(f'**{name.replace("_"," ")}**: {reason}')

@st.cache_data
def vector(path,stamp):return gpd.read_file(path)
@st.cache_data
def table(path,stamp):return pd.read_csv(path)

def load(name):
    p=output/'vector'/f'{name}.gpkg'
    return vector(str(p),p.stat().st_mtime_ns) if p.exists() else None

access_scenarios=['strict','provisional'] if (output/'tables/access_scenario_comparison.csv').exists() else [report.get('effective_config',{}).get('accessibility',{}).get('scenario','provisional')]
access_scenario=st.sidebar.selectbox('Park access evidence',access_scenarios,index=len(access_scenarios)-1,key='park_access_scenario')
st.sidebar.caption('Strict uses explicit public-access and mapped entrance evidence. Provisional adds probable access and estimated entrances. Neither proves field access or legal ownership.')
threshold=st.sidebar.selectbox('Walk to a park',options=report.get('effective_config',{}).get('accessibility',{}).get('thresholds_m',[500,800,1000]),index=0,format_func=lambda x:f'{x} metres')
layer_registry=dict(report['layers'])
supplemental=output/'reports/supplemental_layers.json'
if supplemental.exists():
    extra=json.loads(supplemental.read_text())
    layer_registry.update({name:item for name,item in extra.items() if item.get('run_started_utc')==report['started_utc']})
options=[n for n in layer_registry if n not in {'baseline_grid','residential'}]
options.append('active_park_destinations')
if (output/'raster/land_surface_temperature.tif').exists():options.append('surface_heat_raster')
active=st.sidebar.multiselect('Map layers',options,default=[n for n in ['study_boundary','active_park_destinations','walking_accessibility','selected_sites'] if n in options],format_func=lambda x:x.replace('_',' ').title())
st.sidebar.caption('Processing happens offline; these controls use cached GIS outputs.')
coverage_path=output/'tables'/f'population_coverage_{access_scenario}.csv'
if not coverage_path.exists():coverage_path=output/'tables/population_coverage.csv'
if coverage_path.exists():
    cov=table(str(coverage_path),coverage_path.stat().st_mtime_ns)
    row=cov[cov.threshold_m==threshold].iloc[0];a,b,c=st.columns(3)
    a.metric('Estimated population',f'{row.total_population:,.0f}');b.metric('Within walking distance',f'{row.served_percent:.1f}%');c.metric('Underserved residents',f'{row.underserved_population:,.0f}')
else:st.info('Population coverage is unavailable until a population raster and a walkable network with public park entrances are supplied.')

candidates=load('suitability');updated=None
if candidates is not None and 'access_scenario' in candidates and not candidates.access_scenario.eq(access_scenario).all():
    st.info('Candidate priorities were preprocessed for '+str(candidates.access_scenario.iloc[0])+'. Existing-park coverage below uses '+access_scenario+'. Rerun with accessibility.scenario set to '+access_scenario+' for candidate priorities under that evidence scenario.')
    candidates=None
if candidates is not None and not candidates.empty:
    cfg=report.get('effective_config',config)
    choice=st.sidebar.selectbox('Suitability scenario',['configured']+list(cfg['model']['scenarios'])+['custom'],key='weight_scenario')
    weights=cfg['model']['weights'] if choice=='configured' else cfg['model']['scenarios'].get(choice,cfg['model']['weights'])
    if choice=='custom':
        raw={key:st.sidebar.slider(key.title(),0.0,1.0,float(weights[key]),.05) for key in CRITERIA}
        if sum(raw.values())==0:st.error('At least one weight must be positive.');st.stop()
        weights={k:v/sum(raw.values()) for k,v in raw.items()}
    updated=candidates.copy();updated['suitability_score']=score(updated,weights)
    updated['suitability_rank']=updated.suitability_score.rank(method='min',ascending=False).astype(int)
    updated=updated.sort_values('suitability_score',ascending=False)
    st.sidebar.write('Applied weights',weights)

selected_display=None;chosen=None
if updated is not None:
    covfile=output/'tables/candidate_coverage.json';demandfile=output/'tables/demand.parquet'
    if covfile.exists() and demandfile.exists():
        n=st.sidebar.slider('Number of new parks',1,30,10,key='site_count')
        @st.cache_data
        def cached_selection_inputs(coverage_path,coverage_stamp,demand_path,demand_stamp):
            return json.loads(Path(coverage_path).read_text()),pd.read_parquet(demand_path)
        raw_cov,demand=cached_selection_inputs(str(covfile),covfile.stat().st_mtime_ns,str(demandfile),demandfile.stat().st_mtime_ns)
        under=demand[demand.walking_distance_m>cfg['accessibility']['selection_threshold_m']]
        cov={k:set(v) for k,v in raw_cov.items()}
        chosen,_=select_sites(updated,cov,under.set_index('cell_id').population.to_dict(),n)
        selected_display=updated.merge(chosen,on='candidate_id').sort_values('selection_order')

@st.cache_data
def raster_preview(path,stamp):
    import rasterio
    from rasterio.vrt import WarpedVRT
    from rasterio.enums import Resampling
    from matplotlib import colormaps
    with rasterio.open(path) as source:
        with WarpedVRT(source,crs='EPSG:4326',resampling=Resampling.nearest) as view:
            data=view.read(1,out_shape=(600,600),masked=True).astype(float).filled(np.nan)
            bounds=[[view.bounds.bottom,view.bounds.left],[view.bounds.top,view.bounds.right]]
    valid=np.isfinite(data)
    if not valid.any():return None
    low=float(np.nanmin(data));high=float(np.nanmax(data));scale=max(high-low,1e-9)
    rgba=colormaps['magma'](np.clip((np.nan_to_num(data,nan=low)-low)/scale,0,1));rgba[:,:,3]=valid.astype(float)*.75
    return rgba,bounds,low,high

m=folium.Map(location=[12.97,77.59],zoom_start=11,tiles='OpenStreetMap',control_scale=True)
colors=['#386c63','#246c36','#995033','#465c96','#9b3356']
for i,name in enumerate(active):
    if name=='surface_heat_raster':
        p=output/'raster/land_surface_temperature.tif';preview=raster_preview(str(p),p.stat().st_mtime_ns)
        if preview is not None:
            rgba,bounds,low,high=preview
            folium.raster_layers.ImageOverlay(rgba,bounds=bounds,name='Landsat surface temperature (°C)',mercator_project=True).add_to(m)
            from branca.colormap import LinearColormap
            LinearColormap(['#000004','#51127c','#b73779','#fc8961','#fcfdbf'],vmin=low,vmax=high,caption='Land-surface temperature °C; not air temperature').add_to(m)
        continue
    if name=='active_park_destinations':
        layer=load('existing_green_spaces');destinations=load('park_entrances_'+access_scenario)
        if layer is None or destinations is None:continue
        layer=layer[layer.park_id.isin(destinations.park_id)].copy()
    effective_name=('walking_accessibility_'+access_scenario) if name=='walking_accessibility' and (output/'vector'/f'walking_accessibility_{access_scenario}.gpkg').exists() else name
    if name!='active_park_destinations':layer=updated if name=='suitability' and updated is not None else (selected_display if name=='selected_sites' and selected_display is not None else load(effective_name))
    if name=='selected_sites' and layer is not None and 'access_scenario' in layer and not layer.access_scenario.eq(access_scenario).all():
        st.caption('Selected sites are available only for the preprocessed '+str(layer.access_scenario.iloc[0])+' scenario.');continue
    if layer is None or layer.empty:continue
    layer=layer.to_crs(4326)
    if name=='walking_accessibility':
        layer=layer.copy();layer['within_selected_distance']=layer.walking_distance_m<=threshold
    # Bounded display only; all exported records remain available for downloads.
    if len(layer)>3000:
        st.caption(f'{name}: display sampled to at most 3,000 of {len(layer):,} features; download contains all records.')
        layer=layer.iloc[::max(1,int(np.ceil(len(layer)/3000)))].copy()
    if name=='study_boundary':m.fit_bounds([[layer.total_bounds[1],layer.total_bounds[0]],[layer.total_bounds[3],layer.total_bounds[2]]])
    fields=[x for x in ['name','park_id','access_status','verification','candidate_id','population','walking_distance_m','within_selected_distance','suitability_score','legal_status','surface_temperature_c','access_evidence','probable_access'] if x in layer]
    layer=layer[[*fields,'geometry']].copy()
    data=json.loads(layer.to_json(drop_id=True,na='null'))
    # JSON does not support infinity; disconnected distances are displayed as null.
    for feature in data['features']:
        for key,v in feature['properties'].items():
            if isinstance(v,float) and not np.isfinite(v):feature['properties'][key]=None
    color=colors[i%len(colors)]
    if name.startswith('walking_accessibility'):
        def styling(feature,limit=threshold):
            distance=feature['properties'].get('walking_distance_m')
            shade='#20805f' if distance is not None and distance<=limit else '#c74a42'
            return {'color':shade,'fillColor':shade,'weight':0,'fillOpacity':.7}
    elif name=='active_park_destinations':
        def styling(feature):
            shade='#20805f' if feature['properties'].get('access_status')=='public' else '#b1812b'
            return {'color':shade,'fillColor':shade,'weight':1,'fillOpacity':.4}
    else:styling=lambda f,c=color:{'color':c,'weight':1,'fillOpacity':.25}
    marker=folium.CircleMarker(radius=2,weight=0,fill=True,fill_opacity=.7) if layer.geom_type.isin(['Point','MultiPoint']).all() else None
    folium.GeoJson(data,name=name.replace('_',' '),style_function=styling,marker=marker,
        tooltip=folium.GeoJsonTooltip(fields=fields) if fields else None).add_to(m)
folium.LayerControl().add_to(m)
st_folium(m,width=None,height=650,returned_objects=[])

if updated is not None:
    st.subheader('Candidate suitability')
    st.caption('Weights recompute scores from stored normalized criteria. Selection maximizes marginal population; suitability breaks ties. The preprocessing distance governs candidate coverage.')
    st.dataframe(updated.drop(columns='geometry'),hide_index=True)
    st.download_button('Download scenario table',updated.drop(columns='geometry').to_csv(index=False),'candidate_scenario.csv','text/csv')
    if selected_display is not None:
        st.subheader('Scenario selection — unique incremental beneficiaries')
        st.dataframe(selected_display.drop(columns='geometry'),hide_index=True)
        st.download_button('Download selected scenario sites',selected_display.drop(columns='geometry').to_csv(index=False),'selected_scenario.csv','text/csv')
        st.download_button('Download selected scenario GeoJSON',selected_display.to_crs(4326).to_json(drop_id=True),'selected_scenario.geojson','application/geo+json')

heat=output/'maps/surface_heat.png'
if heat.exists():
    with st.expander('Land-surface heat'):st.image(str(heat))
with st.expander('Downloads'):
    files=sorted((output/'tables').glob('*.csv'))+sorted((output/'vector').glob('*.geojson'))+sorted((output/'vector').glob('*.gpkg'))+sorted((output/'raster').glob('*.tif'))
    if files:
        chosen_file=st.selectbox('File to download',files,format_func=lambda p:p.name,key='download_choice')
        st.download_button('Download '+chosen_file.name,chosen_file.read_bytes(),chosen_file.name,key='download_current_file')
with st.expander('Execution and provenance'):st.json(report)
