import heapq
import itertools
import math
import numpy as np

def distances_to_sources(graph, sources):
    """Reverse-graph Dijkstra with entrance connection costs, without storing all paths.

    sources: iterable (node, entrance_connector_m, park_id). Returns distances, labels.
    Directed origin->entrance reachability is preserved by reversing the graph.
    """
    reverse=graph.reverse(copy=False) if graph.is_directed() else graph
    distances={};labels={};queue=[];counter=itertools.count()
    for node,cost,label in sources:
        if node not in graph: continue
        if cost<distances.get(node,math.inf):
            distances[node]=float(cost);labels[node]=label
            heapq.heappush(queue,(float(cost),next(counter),node,label))
    while queue:
        d,_,u,label=heapq.heappop(queue)
        if d!=distances[u]: continue
        for v,edges in reverse[u].items():
            weight=min(float(e['length']) for e in edges.values()) if graph.is_multigraph() else float(edges['length'])
            nd=d+weight
            if nd<distances.get(v,math.inf):
                distances[v]=nd;labels[v]=label
                heapq.heappush(queue,(nd,next(counter),v,label))
    return distances,labels

def analyze(demand, network, entrances, max_snap, thresholds):
    out=demand.copy()
    # GraphML node types vary. Never assume they are always integers.
    lookup={str(n):n for n in network.graph}
    sources=[(lookup[r.node],r.connection_m,r.park_id) for r in entrances.itertuples() if r.node in lookup]
    distances,labels=distances_to_sources(network.graph,sources)
    nodes,connections=network.snap(out,max_snap,allow_origin_building_exit=True)
    out['assumed_origin_building_egress']=network.last_snap_egress
    out['network_node']=[str(n) if n is not None else None for n in nodes]
    out['connection_m']=connections
    out['walking_distance_m']=[distances.get(n,np.inf)+d if n is not None else np.inf for n,d in zip(nodes,connections)]
    out['nearest_park']=[labels.get(n) for n in nodes]
    out['network_status']=['off_network' if n is None else ('reachable' if n in distances else 'no_reachable_park') for n in nodes]
    for t in thresholds: out[f'served_{t}m']=out.walking_distance_m<=t
    return out

def candidate_coverage(candidates,demand,network,threshold,max_snap):
    import geopandas as gpd
    graph=network.graph; lookup={str(n):n for n in graph}
    # Estimated site entrance is the candidate boundary point nearest a network vertex.
    # This avoids assuming people must reach a potentially remote parcel centroid.
    from shapely.ops import nearest_points
    from shapely.geometry import Point
    points=candidates.copy()
    entrance_points=[]
    node_points=gpd.GeoDataFrame(geometry=gpd.points_from_xy(network.xy[:,0],network.xy[:,1]),crs=candidates.crs)
    for geom in candidates.geometry:
        index=int(node_points.sindex.nearest(geom,return_all=False)[1][0])
        node_point=node_points.geometry.iloc[index]
        entrance_points.append(node_point if geom.covers(node_point) else nearest_points(geom.boundary,node_point)[0])
    points.geometry=entrance_points
    network.candidate_connection_points=points[['candidate_id','geometry']].copy()
    nodes,connections=network.snap(points,max_snap)
    # Bucket origins at graph nodes; each population cell keeps a unique id.
    bucket={}
    for r in demand.itertuples():
        n=lookup.get(r.network_node)
        if n is not None: bucket.setdefault(n,[]).append((r.cell_id,r.connection_m))
    from functools import lru_cache
    @lru_cache(maxsize=128)
    def routed(node):return network.bounded_costs_to(node,threshold)
    cover={};details=[]
    for row,node,conn in zip(candidates.itertuples(),nodes,connections):
        benefit=set()
        if node is not None:
            costs=routed(node)
            for origin,cost in costs.items():
                for cell,off in bucket.get(origin,[]):
                    if cost+off+conn<=threshold: benefit.add(cell)
        cover[row.candidate_id]=benefit
        details.append((str(node) if node is not None else None,float(conn)))
    return cover,details

def distances_to_sources_limited(graph,node,cutoff):
    import networkx as nx
    if cutoff<0: return {},{}
    rev=graph.reverse(copy=False) if graph.is_directed() else graph
    return nx.single_source_dijkstra_path_length(rev,node,cutoff=cutoff,weight='length'),{}


def matched_euclidean(demand,parks,entrances,threshold):
    """A transparent polygon-distance comparator with identical routed park IDs."""
    ids=set(entrances.park_id.astype(str))
    if not ids.issubset(set(parks.park_id.astype(str))):raise ValueError('Entrance park ID absent from park inventory')
    if not ids:return __import__('pandas').Series(False,index=demand.index),ids
    destinations=parks[parks.park_id.astype(str).isin(ids)]
    service=destinations.geometry.union_all().buffer(threshold)
    return demand.geometry.intersects(service),ids
