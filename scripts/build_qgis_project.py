"""Build and reopen a portable QGIS project and render actual-data review maps.

Run with QGIS's Python environment. Core GIS analysis does not require QGIS.
"""
import argparse,json,os,sys
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
# Conda QGIS puts its bindings here rather than ordinary site-packages.
bindings=Path(sys.prefix)/'share/qgis/python'
if bindings.exists():sys.path.insert(0,str(bindings));os.environ.setdefault('QGIS_PREFIX_PATH',sys.prefix)
from qgis.core import (QgsApplication,Qgis,QgsProject,QgsVectorLayer,QgsRasterLayer,QgsCoordinateReferenceSystem,
    QgsCategorizedSymbolRenderer,QgsRendererCategory,QgsFillSymbol,QgsLineSymbol,QgsMarkerSymbol,QgsSingleSymbolRenderer,QgsPalLayerSettings,QgsTextFormat,
    QgsVectorLayerSimpleLabeling,QgsPrintLayout,QgsLayoutItemMap,QgsLayoutItemLabel,QgsLayoutPoint,QgsLayoutSize,
    QgsLayoutItemScaleBar,QgsLayoutExporter,QgsRectangle,QgsColorRampShader,QgsRasterShader,QgsSingleBandPseudoColorRenderer)
from qgis.PyQt.QtGui import QColor,QFont


QGIS_APP=None

def main():
    global QGIS_APP
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,default=Path(__file__).resolve().parents[1]/'output');args=parser.parse_args();out=args.output.resolve()
    report=json.loads((out/'reports/run_report.json').read_text())
    access_label=report['effective_config']['accessibility'].get('scenario','provisional').title()
    area_name=report['study_area']['name']
    if report['status']!='complete':raise ValueError('A complete research run is required')
    app=QgsApplication.instance()
    if app is None:
        prefix=os.environ.get('QGIS_PREFIX_PATH')
        if prefix:QgsApplication.setPrefixPath(prefix,True)
        app=QgsApplication([],False);app.initQgis()
    QGIS_APP=app
    print('QGIS',Qgis.QGIS_VERSION,'initialized',flush=True)
    destination=out/'qgis';destination.mkdir(exist_ok=True)
    project=QgsProject.instance();project.clear();project.setCrs(QgsCoordinateReferenceSystem(report['effective_config']['study_area']['metric_crs']))
    project.setFileName(str(destination/'Bengaluru_Park_Analysis.qgz'))
    # Relative layer sources keep the QGZ portable with its neighboring output files.
    project.setFilePathStorage(Qgis.FilePathType.Relative)
    project.setTitle(area_name+' — preliminary park suitability; legal availability unverified')
    groups={};layers={};checks=[]
    for category in ['Boundary and destinations','Accessibility and demand','Physical screening','Candidates and selection','Other observations']:
        groups[category]=project.layerTreeRoot().addGroup(category)
    colors={'study_boundary':'#334c53','public_parks':'#21815a','restricted_parks':'#a45b77','unknown_access_parks':'#c1a154',
        'building_exclusions':'#9b9c9f','water_exclusions':'#4595b4','transport_exclusions':'#797a7c','land_exclusions':'#cdabab',
        'candidate_land':'#e2a258','suitability':'#d87b35','selected_sites':'#d13d30','top10_candidate_locations':'#bc342b',
        'ranked_candidate_locations':'#d18b39','pedestrian_network':'#767c7d','sample_routes':'#1969b5','park_entrances':'#237b59'}
    for path in sorted((out/'vector').glob('*.gpkg')):
        name=path.stem;layer=QgsVectorLayer(str(path),name.replace('_',' ').title(),'ogr')
        if not layer.isValid():raise ValueError('QGIS failed to load '+str(path))
        count=layer.featureCount();checks.append({'layer':name,'features':count,'valid_provider':True,'crs':layer.crs().authid()})
        color=colors.get(name,'#b09c79');kind=layer.geometryType()
        if kind==0:symbol=QgsMarkerSymbol.createSimple({'name':'circle','color':color,'size':'2' if name=='top10_candidate_locations' else '.8','outline_color':'white','outline_width':'.2'})
        elif kind==1:symbol=QgsLineSymbol.createSimple({'line_color':color,'line_width':'.45' if name=='sample_routes' else '.15'})
        else:symbol=QgsFillSymbol.createSimple({'color':'0,0,0,0' if name=='study_boundary' else color,'outline_color':color,'outline_width':'.3' if name=='study_boundary' else '.12'})
        layer.setRenderer(QgsSingleSymbolRenderer(symbol))
        if name=='before_after':
            categories=[]
            for value,label,shade in [(0,'Already served','#287e67'),(1,'Newly served (modelled)','#4388c7'),(2,'Underserved','#d47a60')]:
                marker=QgsMarkerSymbol.createSimple({'name':'circle','color':shade,'size':'.6','outline_style':'no'})
                categories.append(QgsRendererCategory(value,marker,label))
            layer.setRenderer(QgsCategorizedSymbolRenderer('access_after',categories))
        if name=='top10_candidate_locations':
            settings=QgsPalLayerSettings();settings.fieldName='selection_order';fmt=QgsTextFormat();fmt.setFont(QFont('Helvetica',10));fmt.setSize(10);settings.setFormat(fmt)
            layer.setLabeling(QgsVectorLayerSimpleLabeling(settings));layer.setLabelsEnabled(True)
        layer.setCustomProperty('research/run_started_utc',report['started_utc'])
        if layer.fields().indexFromName('candidate_id')>=0:layer.setDisplayExpression('"candidate_id"')
        project.addMapLayer(layer,False);layers[name]=layer
        category=('Boundary and destinations' if name in {'study_boundary','public_parks','restricted_parks','unknown_access_parks'} or name.startswith('park_entrances') else
                  'Physical screening' if 'exclusion' in name or name=='potential_open_land' else
                  'Candidates and selection' if name in {'candidate_land','suitability','selected_sites','top10_candidate_locations','ranked_candidate_locations','candidate_entrances'} else
                  'Accessibility and demand' if 'population' in name or 'accessibility' in name or name in {'sample_routes','pedestrian_network','before_after'} else 'Other observations')
        groups[category].addLayer(layer).setItemVisibilityChecked(name in {'study_boundary','public_parks','top10_candidate_locations'})
    heat=QgsRasterLayer(str(out/'raster/land_surface_temperature.tif'),'Observed seasonal surface temperature (C)','gdal')
    if not heat.isValid():raise ValueError('QGIS failed to load observed heat raster')
    ramp=QgsColorRampShader();ramp.setColorRampType(QgsColorRampShader.Interpolated)
    ramp.setColorRampItemList([QgsColorRampShader.ColorRampItem(v,QColor(c),str(v)+' C') for v,c in [(28,'#160b39'),(35,'#8b0aa5'),(42,'#dc5545'),(48,'#f5a84a'),(54,'#f7efab')]])
    shader=QgsRasterShader();shader.setRasterShaderFunction(ramp);heat.setRenderer(QgsSingleBandPseudoColorRenderer(heat.dataProvider(),1,shader));project.addMapLayer(heat,False);groups['Other observations'].addLayer(heat).setItemVisibilityChecked(False)
    checks.append({'layer':'land_surface_temperature','valid_provider':True,'crs':heat.crs().authid(),'width':heat.width(),'height':heat.height()})
    landcover=QgsRasterLayer(str(out/'raster/landcover.tif'),'WorldCover 2021 classes','gdal')
    if not landcover.isValid():raise ValueError('QGIS failed to load WorldCover')
    cover_ramp=QgsColorRampShader();cover_ramp.setColorRampType(QgsColorRampShader.Exact)
    cover_ramp.setColorRampItemList([QgsColorRampShader.ColorRampItem(v,QColor(c),label) for v,c,label in [(10,'#006400','Tree cover'),(20,'#ffbb22','Shrubland'),(30,'#ffff4c','Grassland'),(40,'#f096ff','Cropland'),(50,'#fa0000','Built-up'),(60,'#b4b4b4','Bare/sparse'),(70,'#f0f0f0','Snow/ice'),(80,'#0064c8','Water'),(90,'#0096a0','Wetland'),(95,'#00cf75','Mangroves'),(100,'#fae6a0','Moss/lichen')]])
    cover_shader=QgsRasterShader();cover_shader.setRasterShaderFunction(cover_ramp);landcover.setRenderer(QgsSingleBandPseudoColorRenderer(landcover.dataProvider(),1,cover_shader))
    project.addMapLayer(landcover,False);groups['Other observations'].addLayer(landcover).setItemVisibilityChecked(False)
    checks.append({'layer':'landcover','valid_provider':True,'crs':landcover.crs().authid()})
    selected=layers['selected_sites'];geometry_checks=[]
    for feature in selected.getFeatures():
        geom=feature.geometry();valid=geom.isGeosValid()
        if not valid or geom.isEmpty():raise ValueError('Invalid selected-site QGIS geometry')
        geometry_checks.append({'id':feature['candidate_id'],'qgis_area_m2':geom.area(),'reported_area_m2':feature['area_m2'],'area_matches':abs(geom.area()-feature['area_m2'])<.01})
        if not geometry_checks[-1]['area_matches']:raise ValueError('QGIS and table site areas disagree')
    boundary=layers['study_boundary'];top=layers['top10_candidate_locations'];extent=QgsRectangle(boundary.extent());extent.scale(1.08)
    project.viewSettings().setDefaultViewExtent(__import__('qgis.core',fromlist=['QgsReferencedRectangle']).QgsReferencedRectangle(extent,project.crs()))
    layout=QgsPrintLayout(project);layout.initializeDefaults();layout.setName('District overview — preliminary ten sites')
    page=layout.pageCollection().pages()[0];page.setPageSize('A4')
    title=QgsLayoutItemLabel(layout);title.setText(f'{area_name}: preliminary park locations\n{access_label} access; legal availability unverified');title.setFont(QFont('Helvetica',12));layout.addLayoutItem(title);title.attemptMove(QgsLayoutPoint(12,7));title.attemptResize(QgsLayoutSize(185,20))
    map_item=QgsLayoutItemMap(layout);layout.addLayoutItem(map_item);map_item.attemptMove(QgsLayoutPoint(12,30));map_item.attemptResize(QgsLayoutSize(185,223));map_item.setLayers([top,layers['public_parks'],boundary]);map_item.setKeepLayerSet(True);map_item.zoomToExtent(extent);map_item.setFrameEnabled(True)
    north=QgsLayoutItemLabel(layout);north.setText('N ↑');north.setFont(QFont('Helvetica',16));layout.addLayoutItem(north);north.attemptMove(QgsLayoutPoint(178,33));north.attemptResize(QgsLayoutSize(17,12))
    bar=QgsLayoutItemScaleBar(layout);bar.setStyle('Single Box');bar.setLinkedMap(map_item);bar.setUnits(Qgis.DistanceUnit.Kilometers);bar.setUnitsPerSegment(5);bar.setNumberOfSegments(2);bar.setNumberOfSegmentsLeft(0);bar.setUnitLabel('km');layout.addLayoutItem(bar);bar.attemptMove(QgsLayoutPoint(18,241))
    note=QgsLayoutItemLabel(layout);note.setText('Red points: greedy selection order. Green polygons: public/permissive source class.\nEPSG:32643 | © OSM contributors/Geofabrik 2026-11-12, ODbL; WorldPop 2025 CC BY 4.0\nAll sites require field, ownership and planning review. No construction or cooling benefit is observed.');note.setFont(QFont('Helvetica',8));layout.addLayoutItem(note);note.attemptMove(QgsLayoutPoint(12,260));note.attemptResize(QgsLayoutSize(187,25));project.layoutManager().addLayout(layout)
    settings=QgsLayoutExporter.ImageExportSettings();settings.dpi=160;settings.exportMetadata=False
    result=QgsLayoutExporter(layout).exportToImage(str(destination/'qgis_top10_overview.png'),settings)
    if result!=QgsLayoutExporter.Success:raise ValueError('QGIS overview rendering failed: '+str(result))
    # Actual local context at every selected site, with spatially indexed providers.
    from qgis.core import QgsMapSettings,QgsMapRendererParallelJob
    from qgis.PyQt.QtCore import QSize
    local=[]
    context=[layers[n] for n in ['selected_sites','sample_routes','candidate_land','water_exclusions','building_exclusions','pedestrian_network','study_boundary'] if n in layers]
    for feature in selected.getFeatures():
        ext=QgsRectangle(feature.geometry().boundingBox());ext.grow(650)
        ms=QgsMapSettings();ms.setLayers(context);ms.setDestinationCrs(project.crs());ms.setExtent(ext);ms.setOutputSize(QSize(1000,850));ms.setBackgroundColor(QColor('white'))
        job=QgsMapRendererParallelJob(ms);job.start();job.waitForFinished();path=destination/(feature['candidate_id']+'_context.png')
        if not job.renderedImage().save(str(path)):raise ValueError('QGIS local context image failed')
        local.append({'candidate_id':feature['candidate_id'],'file':path.name,'extent_m':[ext.xMinimum(),ext.yMinimum(),ext.xMaximum(),ext.yMaximum()],'scope':'Rendered mapped context only; not imagery/field proof'})
    if not project.write():raise ValueError('Cannot save QGIS project')
    projectfile=destination/'Bengaluru_Park_Analysis.qgz'
    # Reopen from disk and validate every serialized datasource.
    reopened=QgsProject();ok=reopened.read(str(projectfile));bad=[l.name() for l in reopened.mapLayers().values() if not l.isValid()]
    if not ok or bad:raise ValueError('Saved QGIS project failed reopen: '+str(bad))
    evidence={'qgis_version':Qgis.QGIS_VERSION,'run_started_utc':report['started_utc'],'project_file':'qgis/'+projectfile.name,'reopened':True,'loaded_layers':checks,'selected_site_geometry_checks':geometry_checks,'local_site_contexts':local,
        'rendered_overview':'qgis/qgis_top10_overview.png','verification_scope':'Actual QGIS provider loading, saved-project reopen, selected-site geometry/area checks and headless rendering. No desktop GUI or field/legal validation claimed.'}
    (out/'reports/qgis_validation.json').write_text(json.dumps(evidence,indent=2));print(json.dumps({'qgis':Qgis.QGIS_VERSION,'layers':len(reopened.mapLayers()),'selected_geometries':len(geometry_checks),'context_maps':len(local),'reopened':True}),flush=True)
    return 0

if __name__=='__main__':
    status=main()
    # Release local provider/layer handles before shutting down their application.
    QgsProject.instance().clear()
    if QGIS_APP is not None:QGIS_APP.exitQgis()
    raise SystemExit(status)
