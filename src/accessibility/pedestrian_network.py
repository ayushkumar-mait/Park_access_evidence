import math
import geopandas as gpd
import networkx as nx
import numpy as np
from scipy.spatial import cKDTree
from shapely.geometry import Point, LineString

class Network:
    def __init__(self, graph):
        self.graph=graph
        if not graph.graph.get('crs'): raise ValueError('Graph CRS is missing')
        from pyproj import CRS
        crs=CRS(graph.graph['crs'])
        if not crs.is_projected or crs.axis_info[0].unit_name != 'metre': raise ValueError('Graph must use metric coordinates')
        if not graph: raise ValueError('Empty walk graph')
        self.ids=list(graph.nodes)
        self.xy=np.array([[graph.nodes[n]['x'],graph.nodes[n]['y']] for n in self.ids],float)
        self.tree=cKDTree(self.xy)
        for _,_,d in graph.edges(data=True):
            if not math.isfinite(float(d.get('length',-1))) or float(d.get('length',-1))<=0:
                raise ValueError('Every edge must have positive length in metres')
            d['length']=float(d['length'])
        self.components=nx.number_weakly_connected_components(graph) if graph.is_directed() else nx.number_connected_components(graph)
    def snap(self, points, max_distance, allow_origin_building_exit=False):
        if points.crs != self.graph.graph['crs']: points=points.to_crs(self.graph.graph['crs'])
        distances,indices=self.tree.query(np.c_[points.geometry.x,points.geometry.y])
        nodes=[self.ids[int(i)] if d<=max_distance else None for i,d in zip(indices,distances)]
        self.last_snap_egress=np.zeros(len(points),dtype=bool)
        if hasattr(self,'barriers') and not self.barriers.empty and len(points):
            from shapely import linestrings
            valid=np.array([n is not None for n in nodes]) & (distances>0)
            take=np.flatnonzero(valid)
            if len(take):
                start=np.c_[points.geometry.x.to_numpy()[take],points.geometry.y.to_numpy()[take]]
                end=self.xy[indices[take]]
                segments=linestrings(np.stack([start,end],axis=1))
                matches=self.barriers.sindex.query(segments,predicate='intersects')
                local,barrier_index=matches
                exempt=np.zeros(len(local),dtype=bool)
                if allow_origin_building_exit and 'kind' in self.barriers:
                    from shapely import covers
                    origin_geometries=points.geometry.to_numpy()[take[local]]
                    barrier_geometries=self.barriers.geometry.to_numpy()[barrier_index]
                    kinds=self.barriers.kind.to_numpy()[barrier_index]
                    exempt=(kinds=='building') & covers(barrier_geometries,origin_geometries)
                    self.last_snap_egress[take[local[exempt]]]=True
                # A mapped passable gate is positive evidence for a connector
                # through its wall opening; its field status remains unverified.
                if hasattr(self,'passable_gates') and len(self.passable_gates) and 'kind' in self.barriers:
                    for position,(origin_index,obstacle_index) in enumerate(zip(local,barrier_index)):
                        if self.barriers.kind.iloc[int(obstacle_index)]!='barrier':continue
                        crossing=segments[int(origin_index)].intersection(self.barriers.geometry.iloc[int(obstacle_index)])
                        nearby=self.passable_gates.sindex.query(crossing.buffer(2),predicate='intersects')
                        if len(nearby):
                            gate_area=self.passable_gates.geometry.iloc[nearby].buffer(2).union_all()
                            if crossing.difference(gate_area).is_empty:exempt[position]=True
                for i in np.unique(local[~exempt]):nodes[int(take[i])]=None
        return nodes,distances
    def bounded_costs_to(self,node,cutoff):
        """Exact bounded routing on a spatially limited CSR graph.

        A path of length <= cutoff cannot leave the Euclidean ball when every
        edge length is >= its endpoint chord. Verify that bound once; otherwise
        fall back to unrestricted NetworkX's bounded traversal.
        """
        import networkx as nx
        if cutoff<0:return {}
        if not hasattr(self,'_reverse_csr'):
            from array import array
            from scipy.sparse import csr_matrix
            self._node_index={n:i for i,n in enumerate(self.ids)}
            rr=array('i');cc=array('i');ww=array('d');safe=True
            for u,v,d in self.graph.edges(data=True):
                i=self._node_index[u];j=self._node_index[v];weight=float(d['length'])
                # Reversed adjacency: candidate destination -> demand origins.
                rr.append(j);cc.append(i);ww.append(weight)
                if not self.graph.is_directed():rr.append(i);cc.append(j);ww.append(weight)
                if weight<float(np.hypot(*(self.xy[i]-self.xy[j]))):safe=False
            rows=np.frombuffer(rr,dtype=np.int32);cols=np.frombuffer(cc,dtype=np.int32);weights=np.frombuffer(ww,dtype=np.float64)
            order=np.lexsort((cols,rows));rows=rows[order];cols=cols[order];weights=weights[order]
            start=np.r_[0,np.flatnonzero((rows[1:]!=rows[:-1])|(cols[1:]!=cols[:-1]))+1] if len(weights) else np.array([],dtype=int)
            # Parallel edge lengths must be minimized, never summed by COO->CSR.
            minimum=np.minimum.reduceat(weights,start) if len(start) else np.array([],dtype=float)
            self._reverse_csr=csr_matrix((minimum,(rows[start],cols[start])),shape=(len(self.ids),len(self.ids)))
            self._spatial_routing_safe=safe
        if not self._spatial_routing_safe:
            reverse=self.graph.reverse(copy=False) if self.graph.is_directed() else self.graph
            return nx.single_source_dijkstra_path_length(reverse,node,cutoff=cutoff,weight='length')
        from scipy.sparse.csgraph import dijkstra
        index=self._node_index[node]
        local=np.asarray(self.tree.query_ball_point(self.xy[index],cutoff+1e-6),dtype=np.int32)
        source=int(np.flatnonzero(local==index)[0])
        induced=self._reverse_csr[local][:,local]
        distances=dijkstra(induced,directed=True,indices=source,limit=cutoff,return_predecessors=False)
        valid=np.flatnonzero(np.isfinite(distances))
        return {self.ids[int(local[i])]:float(distances[i]) for i in valid}

    def edges(self):
        if hasattr(self,'_edges'):return self._edges
        rows=[]
        for u,v,d in self.graph.edges(data=True):
            reverse=self.graph.has_edge(v,u)
            if reverse and str(u)>str(v):continue  # One geometry per bidirectional physical segment; graph topology is unchanged.
            geom=d.get('geometry') or LineString([self.xy[self.ids_index(u)],self.xy[self.ids_index(v)]])
            rows.append({'u':str(u),'v':str(v),'length_m':d['length'],'bidirectional':reverse,'geometry':geom})
        self._edges=gpd.GeoDataFrame(rows,crs=self.graph.graph['crs'])
        return self._edges
    def ids_index(self,n):
        # Used only by small test graphs; normal OSMnx exports preserve geometry.
        if not hasattr(self,'_index'): self._index={n:i for i,n in enumerate(self.ids)}
        return self._index[n]

def load_network(path, crs, graph=None):
    import osmnx as ox
    from pathlib import Path
    if graph is not None:g=graph
    elif Path(path).suffix=='.json':
        from .network_storage import read_graph
        g=read_graph(path)
    else:g=ox.load_graphml(path)
    # Keep directed topology and all components; no barrier-crossing union/connect.
    from pyproj import CRS
    if CRS(g.graph['crs'])!=CRS(crs):g=ox.project_graph(g,to_crs=crs)
    return Network(g)
