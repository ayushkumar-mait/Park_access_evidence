// OPTIONAL: Paste into https://code.earthengine.google.com after authentication.
// Upload the supplied district boundary to your own EE assets. Replace the asset ID.
var study = ee.FeatureCollection('projects/YOUR_PROJECT/assets/bengaluru_boundary');
var collection = ee.ImageCollection('LANDSAT/LC08/C02/T1_L2')
  .merge(ee.ImageCollection('LANDSAT/LC09/C02/T1_L2'))
  .filterBounds(study).filterDate('2025-03-01','2025-06-01')
  .filter(ee.Filter.eq('PROCESSING_LEVEL','L2SP'))
  .filter(ee.Filter.lt('CLOUD_COVER',30));
print('Scene metadata; copy exact scene dates and cloud cover into manifest',collection);
// Export separate native DN and QA bands per scene, not a falsely labelled air-temperature raster.
var list = collection.toList(collection.size());
collection.size().evaluate(function(count) {
  for (var i=0;i<count;i++) {
    var image=ee.Image(list.get(i));
    var id=image.get('LANDSAT_PRODUCT_ID').getInfo();
    ['ST_B10','QA_PIXEL','QA_RADSAT','ST_QA'].forEach(function(band) {
      Export.image.toDrive({image:image.select(band),description:id+'_'+band,
        region:study.geometry(),scale:30,crs:'EPSG:32643',maxPixels:1e10});
    });
  }
});
