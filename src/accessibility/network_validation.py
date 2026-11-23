"""Conservative automatic barrier checks; source checks are not field validation."""
import json
from pathlib import Path
import geopandas as gpd
import networkx as nx
import numpy as np
from shapely.geometry import LineString
from ..data.validation import checksum
from .park_access import text,pedestrian_allowed

VALIDATION_VERSION="pedestrian-precedence-v2"

def sanitize(graph,obstacles,gates,tolerance=2):
    water=obstacles[obstacles.kind.eq('water')].copy()
    walls=obstacles[obstacles.kind.eq('barrier')].copy()
    allowed_gates=gates[gates.apply(pedestrian_allowed,axis=1)].copy() if gates is not None and not gates.empty else None
    ford_ids=set()
    if 'tags_json' in obstacles:
        roads=obstacles[obstacles.kind.eq('road')]
        for row in roads.itertuples():
            tags=json.loads(row.tags_json) if isinstance(getattr(row,'tags_json',None),str) else {}
            if tags.get('ford') in {'yes','stepping_stones'}:ford_ids.add(str(row.osm_id).split('/')[-1])
    rows=[];ids=[]
    edges=graph.edges(keys=True,data=True) if graph.is_multigraph() else ((u,v,0,d) for u,v,d in graph.edges(data=True))
    for u,v,k,d in edges:
        geometry=d.get('geometry') or LineString([(graph.nodes[u]['x'],graph.nodes[u]['y']),(graph.nodes[v]['x'],graph.nodes[v]['y'])])
        rows.append({'geometry':geometry,'bridge':text(d.get('bridge')),'tunnel':text(d.get('tunnel')),'osmid':str(d.get('osmid',''))});ids.append((u,v,k))
    frame=gpd.GeoDataFrame(rows,crs=graph.graph['crs']);remove=set();wall_fail=set();water_fail=set()
    grade=~frame.bridge.isin(['','no','0','false']) | ~frame.tunnel.isin(['','no','0','false'])
    for start in range(0,len(frame),25000):
        chunk=frame.iloc[start:start+25000]
        if len(walls):
            matches=walls.sindex.query(chunk.geometry,predicate='intersects')
            for local,obstacle in zip(*matches):
                i=start+int(local)
                if grade.iloc[i]:continue
                crossing=frame.geometry.iloc[i].intersection(walls.geometry.iloc[int(obstacle)])
                gate_found=allowed_gates is not None and len(allowed_gates.sindex.query(crossing.buffer(tolerance),predicate='intersects'))>0
                if not gate_found:wall_fail.add(i)
        if len(water):
            matches=water.sindex.query(chunk.geometry,predicate='intersects')
            for local,obstacle in zip(*matches):
                i=start+int(local)
                if grade.iloc[i] or frame.osmid.iloc[i] in ford_ids:continue
                original_water=water.geometry.iloc[int(obstacle)]
                interior=original_water.buffer(-1)
                if interior.is_empty:interior=original_water
                if not interior.is_empty and frame.geometry.iloc[i].intersects(interior):water_fail.add(i)
    remove=wall_fail|water_fail
    for i in remove:
        u,v,k=ids[i]
        if graph.is_multigraph():graph.remove_edge(u,v,k)
        else:graph.remove_edge(u,v)
    graph.remove_nodes_from(list(nx.isolates(graph)))
    report={'removed_directed_wall_edges_without_mapped_gate':len(wall_fail),'removed_directed_water_edges_without_mapped_bridge_tunnel_ford':len(water_fail),
        'removed_directed_edges_total':len(remove),'graph_nodes':len(graph),'directed_edges':graph.number_of_edges(),
        'weak_components':nx.number_weakly_connected_components(graph) if graph.is_directed() else nx.number_connected_components(graph),
        'mapping_uncertainty':'Conservative source-geometry check, not field validation; imperfect shorelines/walls can cause false disconnections. Mapped gates are not proof that they are open.',
        'grade_separation':'Crossing lines are never joined; mapped bridge/tunnel ways retain source topology.'}
    return graph,report

def validate_cached_network(cfg,return_graph=False):
    import osmnx as ox
    from ..config import resolve
    path=resolve(cfg,'network');metadata=cfg['_root']/'data/processed/network_validation.json'
    dependencies={key:checksum(resolve(cfg,key)) for key in ['obstacles','entrances'] if resolve(cfg,key).exists()}
    dependencies['algorithm']=VALIDATION_VERSION
    current=checksum(path)
    if metadata.exists():
        old=json.loads(metadata.read_text())
        if old.get('sanitized_graph_sha256')==current and old.get('dependencies')==dependencies:
            if not return_graph:return old['report']
            if path.suffix=='.json':
                from .network_storage import read_graph
                return read_graph(path),old['report']
            return ox.load_graphml(path),old['report']
    if not resolve(cfg,'obstacles').exists():
        report={'status':'no_obstacles_for_automatic_crossing_check','manual_review':'required'}
        if not return_graph:return report
        if path.suffix=='.json':
            from .network_storage import read_graph
            return read_graph(path),report
        return ox.load_graphml(path),report
    if path.suffix=='.json':
        from .network_storage import read_graph
        graph=read_graph(path)
    else:graph=ox.load_graphml(path)
    obs=gpd.read_file(resolve(cfg,'obstacles'),columns=['kind','tags_json','osm_id','geometry']).to_crs(graph.graph['crs'])
    gates=gpd.read_file(resolve(cfg,'entrances')).to_crs(graph.graph['crs']) if resolve(cfg,'entrances').exists() else None
    graph,report=sanitize(graph,obs,gates)
    if path.suffix=='.json':
        from .network_storage import write_graph
        write_graph(graph,path.parent)
    else:ox.save_graphml(graph,path)
    metadata.write_text(json.dumps({'source_graph_sha256':current,'sanitized_graph_sha256':checksum(path),'dependencies':dependencies,'report':report},indent=2))
    return (graph,report) if return_graph else report
