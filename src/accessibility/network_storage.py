"""Chunked GraphML -> Parquet conversion and persistent graph reader.

Keeps the same nodes, directed edges, keys and exact lengths. Avoids materializing
an enormous XML tree; node/edge tables are ordinary reproducible cached inputs.
"""
import json
from pathlib import Path
import xml.etree.ElementTree as ET
import geopandas as gpd
import pandas as pd
import networkx as nx
from shapely import from_wkt
from ..data.validation import checksum

NODE_COLUMNS=['osmid','x','y','barrier','access','foot']
EDGE_COLUMNS=['u','v','key','length','osmid','highway','foot','access','bridge','tunnel','layer','level','oneway:foot','geometry']

def to_parquet(source,destination,crs='EPSG:32643',chunk_size=50000):
    source=Path(source);destination=Path(destination);destination.mkdir(parents=True,exist_ok=True)
    meta=destination/'network.json';source_hash=checksum(source)
    if meta.exists() and json.loads(meta.read_text()).get('source_graphml_sha256')==source_hash:return meta
    # Only overwrite our previously generated table parts.
    for folder in ['nodes','edges']:
        (destination/folder).mkdir(exist_ok=True)
        for p in (destination/folder).glob('part-*.parquet'):p.unlink()
    names={};nodes=[];edges=[];node_count=0;edge_count=0;node_part=0;edge_part=0
    def flush_nodes():
        nonlocal node_part,node_count
        if not nodes:return
        pd.DataFrame(nodes,columns=NODE_COLUMNS).to_parquet(destination/'nodes'/f'part-{node_part:05d}.parquet',index=False)
        node_count+=len(nodes);nodes.clear();node_part+=1
    def flush_edges():
        nonlocal edge_part,edge_count
        if not edges:return
        frame=pd.DataFrame(edges,columns=EDGE_COLUMNS)
        frame['geometry']=from_wkt(frame.geometry.to_numpy())
        gpd.GeoDataFrame(frame,crs=crs).to_parquet(destination/'edges'/f'part-{edge_part:05d}.parquet',index=False)
        edge_count+=len(edges);edges.clear();edge_part+=1
    # Remove completed node/edge elements from parent to bound XML memory.
    stack=[]
    for event,element in ET.iterparse(source,events=('start','end')):
        tag=element.tag.rsplit('}',1)[-1]
        if event=='start':stack.append(element);continue
        if tag=='key':names[element.attrib['id']]=element.attrib.get('attr.name','')
        elif tag in {'node','edge'}:
            attrs={names.get(d.attrib.get('key'),d.attrib.get('key')):d.text for d in element if d.tag.rsplit('}',1)[-1]=='data'}
            if tag=='node':
                nodes.append({'osmid':int(element.attrib['id']),'x':float(attrs['x']),'y':float(attrs['y']),**{k:attrs.get(k) for k in NODE_COLUMNS[3:]}})
                if len(nodes)>=chunk_size:flush_nodes()
            else:
                if not attrs.get('geometry'):raise ValueError('Parquet conversion requires explicit edge geometry; build source with osm_extract.py')
                row={k:attrs.get(k) for k in EDGE_COLUMNS};row.update(u=int(element.attrib['source']),v=int(element.attrib['target']),key=int(element.attrib.get('id',0)),length=float(attrs['length']))
                edges.append(row)
                if len(edges)>=chunk_size:flush_edges()
            element.clear()
            if len(stack)>1:stack[-2].remove(element)
        stack.pop()
    flush_nodes();flush_edges()
    data={'format':'bengaluru_walk_parquet_v1','crs':crs,'nodes':node_count,'directed_edges':edge_count,'source_graphml_sha256':source_hash,
        'nodes_files':[str(p.relative_to(destination)) for p in sorted((destination/'nodes').glob('*.parquet'))],
        'edge_files':[str(p.relative_to(destination)) for p in sorted((destination/'edges').glob('*.parquet'))],
        'edge_lengths':'projected metric segment lengths; preserved exactly from GraphML'}
    data['file_sha256']={rel:checksum(destination/rel) for rel in data['nodes_files']+data['edge_files']}
    meta.write_text(json.dumps(data,indent=2));return meta

def read_graph(path,verify=True):
    path=Path(path);meta=json.loads(path.read_text())
    if meta['format']!='bengaluru_walk_parquet_v1':raise ValueError('Unsupported network storage schema')
    graph=nx.MultiDiGraph(crs=meta['crs'],simplified=False,source='Reference-preserving OSM Parquet network')
    for relative in meta['nodes_files']:
        file=path.parent/relative
        if verify and checksum(file)!=meta['file_sha256'][relative]:raise ValueError('Changed network node part: '+relative)
        frame=pd.read_parquet(file)
        for r in frame.itertuples(index=False):
            attrs={'x':float(r.x),'y':float(r.y)}
            for k in ['barrier','access','foot']:
                v=getattr(r,k)
                if pd.notna(v):attrs[k]=v
            graph.add_node(int(r.osmid),**attrs)
    for relative in meta['edge_files']:
        file=path.parent/relative
        if verify and checksum(file)!=meta['file_sha256'][relative]:raise ValueError('Changed network edge part: '+relative)
        frame=gpd.read_parquet(file)
        for row in frame.to_dict('records'):
            u=int(row.pop('u'));v=int(row.pop('v'));key=int(row.pop('key'))
            attrs={k:v for k,v in row.items() if k=='geometry' or (v is not None and not pd.isna(v))}
            graph.add_edge(u,v,key=key,**attrs)
    if len(graph)!=meta['nodes'] or graph.number_of_edges()!=meta['directed_edges']:raise ValueError('Network row counts do not reconstruct original topology')
    return graph

def write_graph(graph,destination):
    """Save sanitized graph to same compact schema, in bounded row chunks."""
    destination=Path(destination);destination.mkdir(parents=True,exist_ok=True)
    for folder in ['nodes','edges']:
        (destination/folder).mkdir(exist_ok=True)
        for p in (destination/folder).glob('part-*.parquet'):p.unlink()
    nodes=[];edges=[];np=0;ep=0
    for node,attrs in graph.nodes(data=True):
        nodes.append({'osmid':node,**{k:attrs.get(k) for k in NODE_COLUMNS[1:]}})
        if len(nodes)==50000:
            pd.DataFrame(nodes,columns=NODE_COLUMNS).to_parquet(destination/'nodes'/f'part-{np:05d}.parquet',index=False);nodes=[];np+=1
    if nodes:pd.DataFrame(nodes,columns=NODE_COLUMNS).to_parquet(destination/'nodes'/f'part-{np:05d}.parquet',index=False)
    for u,v,key,attrs in graph.edges(keys=True,data=True):
        if attrs.get('geometry') is None:
            from shapely.geometry import LineString
            attrs={**attrs,'geometry':LineString([(graph.nodes[u]['x'],graph.nodes[u]['y']),(graph.nodes[v]['x'],graph.nodes[v]['y'])])}
        edges.append({'u':u,'v':v,'key':key,**{k:attrs.get(k) for k in EDGE_COLUMNS[3:]}})
        if len(edges)==50000:
            gpd.GeoDataFrame(edges,columns=EDGE_COLUMNS,crs=graph.graph['crs']).to_parquet(destination/'edges'/f'part-{ep:05d}.parquet',index=False);edges=[];ep+=1
    if edges:gpd.GeoDataFrame(edges,columns=EDGE_COLUMNS,crs=graph.graph['crs']).to_parquet(destination/'edges'/f'part-{ep:05d}.parquet',index=False)
    meta={'format':'bengaluru_walk_parquet_v1','crs':str(graph.graph['crs']),'nodes':len(graph),'directed_edges':graph.number_of_edges(),
        'nodes_files':[str(p.relative_to(destination)) for p in sorted((destination/'nodes').glob('*.parquet'))],
        'edge_files':[str(p.relative_to(destination)) for p in sorted((destination/'edges').glob('*.parquet'))]}
    meta['file_sha256']={rel:checksum(destination/rel) for rel in meta['nodes_files']+meta['edge_files']}
    path=destination/'network.json';path.write_text(json.dumps(meta,indent=2));return path
