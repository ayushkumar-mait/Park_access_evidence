from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
import numpy as np

def decorate(ax,boundary,title,attribution):
    boundary.boundary.plot(ax=ax,color='#223549',linewidth=.7)
    xmin,ymin,xmax,ymax=boundary.total_bounds; width=xmax-xmin;height=ymax-ymin
    length=10**np.floor(np.log10(width/5)); x=xmin+.07*width;y=ymin+.06*height
    ax.plot([x,x+length],[y,y],color='black',linewidth=3)
    ax.text(x,y+.015*height,f'{length/1000:g} km',fontsize=8)
    ax.annotate('N',xy=(.93,.93),xytext=(.93,.82),xycoords='axes fraction',arrowprops={'facecolor':'black','width':2},ha='center')
    ax.set_title(title,fontsize=13,pad=16);ax.set_xlabel('Easting (m)');ax.set_ylabel('Northing (m)');ax.set_aspect('equal')
    ax.figure.text(.06,.015,f'{boundary.crs} | {attribution}',fontsize=7)

def vector_map(boundary,layer,path,title,column=None,categorical=False,color='#2a9678',attribution='© OpenStreetMap contributors, ODbL; supplied snapshot date unknown'):
    fig,ax=plt.subplots(figsize=(9,10))
    if layer is not None and not layer.empty:
        if column:
            display=layer.copy()
            if not categorical and display[column].dtype.kind in 'fiu':display[column]=display[column].replace([np.inf,-np.inf],np.nan)
            if display[column].notna().any():
                if len(display)>50000 and display.geom_type.isin(['Polygon','MultiPolygon']).all():
                    import rasterio
                    from rasterio.features import rasterize
                    xmin,ymin,xmax,ymax=boundary.total_bounds
                    resolution=max((xmax-xmin)/1000,(ymax-ymin)/1000)
                    width=int(np.ceil((xmax-xmin)/resolution));height=int(np.ceil((ymax-ymin)/resolution))
                    transform=rasterio.transform.from_origin(xmin,ymax,resolution,resolution)
                    values=rasterize(((g,float(v)) for g,v in zip(display.geometry,display[column]) if np.isfinite(v)),out_shape=(height,width),transform=transform,fill=np.nan,dtype='float32')
                    image=ax.imshow(values,extent=(xmin,xmin+width*resolution,ymax-height*resolution,ymax),cmap='YlOrRd')
                    fig.colorbar(image,ax=ax,shrink=.65,label=column.replace('_',' '))
                else:display.plot(ax=ax,column=column,legend=True,categorical=categorical,cmap='YlOrRd',markersize=4,linewidth=.3)
            else:ax.text(.5,.5,'No reachable / valid values',transform=ax.transAxes,ha='center')
        else:
            if len(layer)>50000:
                import rasterio
                from rasterio.features import rasterize
                from matplotlib.colors import ListedColormap
                xmin,ymin,xmax,ymax=boundary.total_bounds
                resolution=max((xmax-xmin)/1200,(ymax-ymin)/1200)
                width=int(np.ceil((xmax-xmin)/resolution));height=int(np.ceil((ymax-ymin)/resolution))
                transform=rasterio.transform.from_origin(xmin,ymax,resolution,resolution)
                data=rasterize(((g,1) for g in layer.geometry),out_shape=(height,width),transform=transform,fill=0,dtype='uint8',all_touched=True)
                ax.imshow(np.ma.masked_equal(data,0),extent=(xmin,xmin+width*resolution,ymax-height*resolution,ymax),cmap=ListedColormap([color]),vmin=1,vmax=1)
            else:layer.plot(ax=ax,color=color,markersize=4,linewidth=.4)
            ax.legend(handles=[Patch(facecolor=color,label=title)],loc='lower right',fontsize=7)
    else:ax.text(.5,.5,'No features / data unavailable',transform=ax.transAxes,ha='center')
    decorate(ax,boundary,title,attribution)
    Path(path).parent.mkdir(parents=True,exist_ok=True);fig.savefig(path,dpi=150,bbox_inches='tight');plt.close(fig)

def raster_map(boundary,raster,path,title,attribution):
    import rasterio
    from rasterio.plot import show
    with rasterio.open(raster) as ds:
        from rasterio.vrt import WarpedVRT
        from rasterio.enums import Resampling
        with WarpedVRT(ds,crs=boundary.crs,resampling=Resampling.nearest) as view:
            data=view.read(1,masked=True);transform=view.transform
        fig,ax=plt.subplots(figsize=(9,10))
        if 'land-cover' in title.lower():
            from matplotlib.colors import ListedColormap,BoundaryNorm
            labels=['Tree cover','Shrubland','Grassland','Cropland','Built-up','Bare / sparse','Snow / ice','Water','Wetland','Mangroves','Moss / lichen']
            colors=['#006400','#ffbb22','#ffff4c','#f096ff','#fa0000','#b4b4b4','#f0f0f0','#0064c8','#0096a0','#00cf75','#fae6a0']
            norm=BoundaryNorm([5,15,25,35,45,55,65,75,85,92.5,97.5,105],len(colors))
            show(data,transform=transform,ax=ax,cmap=ListedColormap(colors),norm=norm)
            ax.legend(handles=[Patch(facecolor=c,label=l) for c,l in zip(colors,labels)],loc='lower right',fontsize=6)
        else:
            show(data,transform=transform,ax=ax,cmap='magma')
            fig.colorbar(ax.images[0],ax=ax,shrink=.6,label=title)
        decorate(ax,boundary,title,attribution)
        fig.savefig(path,dpi=150,bbox_inches='tight');plt.close(fig)


def coverage_comparison_map(boundary,demand,path,threshold,scenario):
    """Discrete before/after categories from actual unique native demand cells."""
    colors={0:'#287e67',1:'#4388c7',2:'#d47a60'}
    labels={0:'Already served',1:'Newly served (modelled)',2:'Underserved'}
    fig,axes=plt.subplots(1,2,figsize=(14,8))
    before=np.where(demand.walking_distance_m<=threshold,0,2)
    for ax,values,title in zip(axes,[before,demand.access_after.to_numpy()],['Before','After proposed parks (modelled)']):
        for category in [2,0,1]:
            mask=values==category
            if mask.any():demand.loc[mask].plot(ax=ax,color=colors[category],markersize=.6,linewidth=0)
        ax.legend(handles=[Patch(facecolor=colors[k],label=labels[k]) for k in [0,1,2]],loc='lower left',fontsize=7)
        decorate(ax,boundary,title,'')
    fig.suptitle(f'{scenario.title()} access at {threshold} m — legal availability unverified',fontsize=14)
    # decorate's per-panel footer is blanked; one explicit source line serves both panels.
    for text in list(fig.texts):
        if 'EPSG:' in text.get_text():text.remove()
    fig.text(.05,.015,'EPSG:32643 | WorldPop 2025 CC BY 4.0; © OSM contributors / Geofabrik 2026-11-12 ODbL | Source evidence, not field validation',fontsize=8)
    fig.subplots_adjust(top=.88,bottom=.10,wspace=.20)
    Path(path).parent.mkdir(parents=True,exist_ok=True);fig.savefig(path,dpi=150,bbox_inches='tight');plt.close(fig)
