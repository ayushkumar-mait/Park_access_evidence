# Actual execution report

Status: complete
Study area: Bengaluru Urban district

| Stage | Status | Details |
|---|---|---|
| validation | complete | 5.078 seconds |
| park_classification | complete | 1.17 seconds |
| baseline | complete | 61.712 seconds |
| population | complete | 15.698 seconds |
| walking_network | complete | 319.52 seconds |
| heat | complete | 23.373 seconds |
| accessibility | complete | 55.668 seconds |
| land_cover | complete | 35.382 seconds |
| land_feasibility | complete | 120.858 seconds |
| suitability_optimization | complete | 79.242 seconds |

## Measured metrics

```json
{
  "study_area_km2": 2194.194451122286,
  "green_space_count": 4922,
  "access_classification": {
    "unknown": 4186,
    "private": 673,
    "public": 41,
    "restricted": 22
  },
  "boundary_type": "district, not municipal; no silent boundary substitution",
  "park_classification": {
    "classes": {
      "unknown": 4186,
      "private": 673,
      "public": 41,
      "restricted": 22
    },
    "strict_park_eligible": 33,
    "provisional_park_eligible": 281,
    "probable_still_unverified": 248,
    "strict_definition": "Explicit public access source evidence; does not assert field verification",
    "provisional_definition": "Adds permissive access and parks with both mapped gate and walkable boundary crossing; access remains unverified"
  },
  "baseline_euclidean_served_area_km2": 1069.0992319662446,
  "population": {
    "total_population": 8675732.02163324,
    "nodata_boundary_cells": 32431,
    "method": "native cells; projected boundary-area fractions; uniform within edge cell",
    "cache_reused": true
  },
  "network_validation": {
    "removed_directed_wall_edges_without_mapped_gate": 400,
    "removed_directed_water_edges_without_mapped_bridge_tunnel_ford": 1410,
    "removed_directed_edges_total": 1810,
    "graph_nodes": 800013,
    "directed_edges": 1777285,
    "weak_components": 2568,
    "mapping_uncertainty": "Conservative source-geometry check, not field validation; imperfect shorelines/walls can cause false disconnections. Mapped gates are not proof that they are open.",
    "grade_separation": "Crossing lines are never joined; mapped bridge/tunnel ways retain source topology."
  },
  "network": {
    "nodes": 800013,
    "edges": 1777285,
    "weak_components": 2568,
    "entrance_counts": {
      "strict": 1,
      "provisional": 518
    },
    "active_scenario": "provisional"
  },
  "source_completeness": {
    "nodes": 800654,
    "directed_edges": 1779095,
    "weak_components": 2492,
    "largest_component_nodes": 762956,
    "network_buffer_m": 1500,
    "parks": 4832,
    "mapped_access_points": 19373,
    "obstacles_by_kind": {
      "building": 828410,
      "road": 242942,
      "water": 2550,
      "barrier": 2120,
      "railway": 1370
    },
    "restriction_polygons": 6540,
    "removed_restricted_nodes": 1872,
    "source_issues": {
      "invalid_area": 1
    },
    "processing_seconds": 1212.853,
    "completeness": "OSM mapped coverage only; no claim of complete buildings/rights/protected boundaries",
    "limitations": [
      "Area relations enclosing bbox without member vertices inside may be absent.",
      "OSM access tags and gates are mapping evidence, not field/ownership verification.",
      "Conditional access/opening hours are retained in tags but not time-dependent routing.",
      "Authoritative statutory protected-area and parcel verification remains unverified."
    ]
  },
  "heat": {
    "scenes": [
      {
        "scene_id": "LC08_L2SP_144051_20250329_02_T1",
        "platform": "LANDSAT_8",
        "collection": "02",
        "processing_level": "L2SP",
        "datetime": "2025-03-29T05:10:31.714411Z",
        "cloud_cover_percent": 0.28,
        "source_url": "https://planetarycomputer.microsoft.com/api/stac/v1/collections/landsat-c2-l2/items/LC08_L2SP_144051_20250329_02_T1",
        "assets": {
          "st_b10": {
            "source_url": "https://landsateuwest.blob.core.windows.net/landsat-c2/level-2/standard/oli-tirs/2025/144/051/LC08_L2SP_144051_20250329_20250401_02_T1/LC08_L2SP_144051_20250329_20250401_02_T1_ST_B10.TIF",
            "sha256": "11212fd04d8c0de35e8dea3e777dcf3f9abd1a55e76eb1d0926a1c3e61af12f1"
          },
          "qa_pixel": {
            "source_url": "https://landsateuwest.blob.core.windows.net/landsat-c2/level-2/standard/oli-tirs/2025/144/051/LC08_L2SP_144051_20250329_20250401_02_T1/LC08_L2SP_144051_20250329_20250401_02_T1_QA_PIXEL.TIF",
            "sha256": "8a58c47fa8f8ea02808bbfca2ab51d6e14897dea97b09ec3f05517b3f32f53d7"
          },
          "qa_radsat": {
            "source_url": "https://landsateuwest.blob.core.windows.net/landsat-c2/level-2/standard/oli-tirs/2025/144/051/LC08_L2SP_144051_20250329_20250401_02_T1/LC08_L2SP_144051_20250329_20250401_02_T1_QA_RADSAT.TIF",
            "sha256": "9d390e514e122e555a783449ce9b7f4077382ed243f7720ed188bf9c0c676856"
          },
          "st_qa": {
            "source_url": "https://landsateuwest.blob.core.windows.net/landsat-c2/level-2/standard/oli-tirs/2025/144/051/LC08_L2SP_144051_20250329_20250401_02_T1/LC08_L2SP_144051_20250329_20250401_02_T1_ST_QA.TIF",
            "sha256": "ca63f6fecedb585da4acdc418a41bbe504d4997eaf648b86bb3803aef54c6b58"
          }
        },
        "st_b10": "landsat/LC08_L2SP_144051_20250329_02_T1_st_b10.tif",
        "qa_pixel": "landsat/LC08_L2SP_144051_20250329_02_T1_qa_pixel.tif",
        "qa_radsat": "landsat/LC08_L2SP_144051_20250329_02_T1_qa_radsat.tif",
        "st_qa": "landsat/LC08_L2SP_144051_20250329_02_T1_st_qa.tif"
      },
      {
        "scene_id": "LC08_L2SP_144051_20250414_02_T1",
        "platform": "LANDSAT_8",
        "collection": "02",
        "processing_level": "L2SP",
        "datetime": "2025-04-14T05:10:26.023386Z",
        "cloud_cover_percent": 0.92,
        "source_url": "https://planetarycomputer.microsoft.com/api/stac/v1/collections/landsat-c2-l2/items/LC08_L2SP_144051_20250414_02_T1",
        "assets": {
          "st_b10": {
            "source_url": "https://landsateuwest.blob.core.windows.net/landsat-c2/level-2/standard/oli-tirs/2025/144/051/LC08_L2SP_144051_20250414_20250424_02_T1/LC08_L2SP_144051_20250414_20250424_02_T1_ST_B10.TIF",
            "sha256": "5b19437a02e74d7bbcc8c2d106c8986feae26314a87cbe2d5fa8b9531f9e6fa8"
          },
          "qa_pixel": {
            "source_url": "https://landsateuwest.blob.core.windows.net/landsat-c2/level-2/standard/oli-tirs/2025/144/051/LC08_L2SP_144051_20250414_20250424_02_T1/LC08_L2SP_144051_20250414_20250424_02_T1_QA_PIXEL.TIF",
            "sha256": "bd59d71d861e668c6646402ce6ff963f0a799dcb65d7431642909998df507562"
          },
          "qa_radsat": {
            "source_url": "https://landsateuwest.blob.core.windows.net/landsat-c2/level-2/standard/oli-tirs/2025/144/051/LC08_L2SP_144051_20250414_20250424_02_T1/LC08_L2SP_144051_20250414_20250424_02_T1_QA_RADSAT.TIF",
            "sha256": "b25fb8c55f7b318cb5de2c17f221b7b2e50bd28962e1cbd4e3a6d9c7ea513159"
          },
          "st_qa": {
            "source_url": "https://landsateuwest.blob.core.windows.net/landsat-c2/level-2/standard/oli-tirs/2025/144/051/LC08_L2SP_144051_20250414_20250424_02_T1/LC08_L2SP_144051_20250414_20250424_02_T1_ST_QA.TIF",
            "sha256": "facdf60deef86914e4027f0b47adf8cfd4ccdcd29cdd0b22b9652b7967224c58"
          }
        },
        "st_b10": "landsat/LC08_L2SP_144051_20250414_02_T1_st_b10.tif",
        "qa_pixel": "landsat/LC08_L2SP_144051_20250414_02_T1_qa_pixel.tif",
        "qa_radsat": "landsat/LC08_L2SP_144051_20250414_02_T1_qa_radsat.tif",
        "st_qa": "landsat/LC08_L2SP_144051_20250414_02_T1_st_qa.tif"
      },
      {
        "scene_id": "LC09_L2SP_144051_20250508_02_T1",
        "platform": "LANDSAT_9",
        "collection": "02",
        "processing_level": "L2SP",
        "datetime": "2025-05-08T05:10:31.868853Z",
        "cloud_cover_percent": 5.73,
        "source_url": "https://planetarycomputer.microsoft.com/api/stac/v1/collections/landsat-c2-l2/items/LC09_L2SP_144051_20250508_02_T1",
        "assets": {
          "st_b10": {
            "source_url": "https://landsateuwest.blob.core.windows.net/landsat-c2/level-2/standard/oli-tirs/2025/144/051/LC09_L2SP_144051_20250508_20250513_02_T1/LC09_L2SP_144051_20250508_20250513_02_T1_ST_B10.TIF",
            "sha256": "58373141ceb900182e6d7533cf14da4d6041a68de3bc5a98d435fbd9022f3ca1"
          },
          "qa_pixel": {
            "source_url": "https://landsateuwest.blob.core.windows.net/landsat-c2/level-2/standard/oli-tirs/2025/144/051/LC09_L2SP_144051_20250508_20250513_02_T1/LC09_L2SP_144051_20250508_20250513_02_T1_QA_PIXEL.TIF",
            "sha256": "c75b5fdbec1f2b3abf0e841c017b832578b35bd85d05ff80a68472e87392d6f7"
          },
          "qa_radsat": {
            "source_url": "https://landsateuwest.blob.core.windows.net/landsat-c2/level-2/standard/oli-tirs/2025/144/051/LC09_L2SP_144051_20250508_20250513_02_T1/LC09_L2SP_144051_20250508_20250513_02_T1_QA_RADSAT.TIF",
            "sha256": "c8778b01930d56661068e64114e0d9c24ccfcee118f4bace74e623a4d6704678"
          },
          "st_qa": {
            "source_url": "https://landsateuwest.blob.core.windows.net/landsat-c2/level-2/standard/oli-tirs/2025/144/051/LC09_L2SP_144051_20250508_20250513_02_T1/LC09_L2SP_144051_20250508_20250513_02_T1_ST_QA.TIF",
            "sha256": "d73ebed1cd6d0d643400d85b017917c9d1b2ec9eeb2c0893c03103fa8c795ecb"
          }
        },
        "st_b10": "landsat/LC09_L2SP_144051_20250508_02_T1_st_b10.tif",
        "qa_pixel": "landsat/LC09_L2SP_144051_20250508_02_T1_qa_pixel.tif",
        "qa_radsat": "landsat/LC09_L2SP_144051_20250508_02_T1_qa_radsat.tif",
        "st_qa": "landsat/LC09_L2SP_144051_20250508_02_T1_st_qa.tif"
      }
    ],
    "valid_fraction": 0.947402465295381,
    "min_c": 28.5739688873291,
    "mean_c": 41.11608123779297,
    "max_c": 53.86048126220703,
    "native_thermal_resolution_m": 100,
    "delivered_pixel_size_m": 30,
    "quantity": "land surface temperature, not air temperature",
    "valid_population_fraction": 0.9441890646066837,
    "cache_reused": true
  },
  "access_scenarios": {
    "strict": [
      {
        "threshold_m": 500,
        "total_population": 8675732.02163326,
        "served_population": 2295.115623474121,
        "underserved_population": 8673436.906009786,
        "served_percent": 0.02645443194592877
      },
      {
        "threshold_m": 800,
        "total_population": 8675732.02163326,
        "served_population": 7692.247734069824,
        "underserved_population": 8668039.77389919,
        "served_percent": 0.0886639618984187
      },
      {
        "threshold_m": 1000,
        "total_population": 8675732.02163326,
        "served_population": 13215.830383300781,
        "underserved_population": 8662516.19124996,
        "served_percent": 0.15233101195779927
      }
    ],
    "provisional": [
      {
        "threshold_m": 500,
        "total_population": 8675732.02163326,
        "served_population": 445073.5528822802,
        "underserved_population": 8230658.46875098,
        "served_percent": 5.130097976429802
      },
      {
        "threshold_m": 800,
        "total_population": 8675732.02163326,
        "served_population": 915672.8333355933,
        "underserved_population": 7760059.188297667,
        "served_percent": 10.554415823959628
      },
      {
        "threshold_m": 1000,
        "total_population": 8675732.02163326,
        "served_population": 1252786.1069001965,
        "underserved_population": 7422945.914733063,
        "served_percent": 14.440119908917517
      }
    ]
  },
  "network_population_coverage": [
    {
      "threshold_m": 500,
      "total_population": 8675732.02163326,
      "served_population": 445073.5528822802,
      "underserved_population": 8230658.46875098,
      "served_percent": 5.130097976429802
    },
    {
      "threshold_m": 800,
      "total_population": 8675732.02163326,
      "served_population": 915672.8333355933,
      "underserved_population": 7760059.188297667,
      "served_percent": 10.554415823959628
    },
    {
      "threshold_m": 1000,
      "total_population": 8675732.02163326,
      "served_population": 1252786.1069001965,
      "underserved_population": 7422945.914733063,
      "served_percent": 14.440119908917517
    }
  ],
  "matched_method_comparison": [
    {
      "scenario": "strict",
      "threshold_m": 800,
      "destination_count": 1,
      "destination_ids": "park_way_28120266_182b01919179aba92a57",
      "euclidean_served_population": 29736.713947296143,
      "network_served_population": 7692.247734069824,
      "total_population": 8675732.02163326,
      "method": "Same routed park IDs; polygon Euclidean buffer versus entrance/network access"
    },
    {
      "scenario": "provisional",
      "threshold_m": 800,
      "destination_count": 278,
      "destination_ids": "park_relation_15989436_2c662e82121890b44d07;park_relation_16051428_16f532338da64da98cbc;park_relation_16057542_d091be55c763a70d2a01;park_relation_17205860_987b8f4fe7aa7e34778a;park_relation_17205860_c825609f863f14408e64;park_relation_19063726_54257d164d6f25fa61f6;park_relation_19073062_d66261f5d2e5f37a8a4d;park_relation_19073063_5bed009ad73aa7b6ae11;park_relation_19073064_28a136e543d553b4ce54;park_relation_19074657_3d15fd4f56e645132eb5;park_relation_19074658_e5b48f5c12bf0512d10f;park_relation_19422829_4f2a7778f6c9be1c531d;park_relation_19425228_038ddad8eba1dd7b8ae6;park_relation_19470040_13d7c789726dd32fef97;park_relation_19509696_98253f40edc7929a8906;park_relation_19509698_533069313cb3a0cf6ac2;park_relation_19509699_c433c7a9e647f4c31285;park_relation_19509701_002836556212bc9611ed;park_relation_19522877_78fc2ceccb206fdd825b;park_relation_19537807_e6eb6af8b0ba33416793;park_relation_19556135_08a3e7489890c6c70b2d;park_relation_19673055_b07cdff323d6faaa18a2;park_relation_19796501_65a76a531a9dc8205d3d;park_relation_19908854_c210cfe1e9a94196e619;park_relation_19963642_bda89962976c60da3717;park_relation_21020271_40374d34927f428f2b03;park_relation_21845634_ba404f26a74c2073d519;park_relation_6030714_1bf33a9882f341d16e18;park_relation_9362928_00fe6d7cbb56bdec10f5;park_relation_9371341_270999013d399a04831c;park_relation_9532913_7afaacc73c1182d377f2;park_way_1006770048_fb1870bb4d3bfadb5ff7;park_way_1039668741_e64456a3ba0aeeb67d75;park_way_1047676498_16b13ed75c04af8f1b15;park_way_1050019886_2228fc980d9b01906892;park_way_105317893_7ff7ef503d42759ffea2;park_way_105318901_c41a9d74c381024b4e2f;park_way_1054241400_ee1c850c44aaa7932fb0;park_way_1054488996_30e8bcf0df4b50c10ec5;park_way_1054489000_187754770c6c5fced66a;park_way_1064890952_0579838a1455c552083e;park_way_1064890955_89ea8bce2e7f0fd754d7;park_way_1068852047_7f2466d8e37993cd1213;park_way_1082449597_17af0d360dd8c05b5046;park_way_1083283658_201033e2ce7fe2ec5776;park_way_1084363608_d55e4bbad52780a79cd2;park_way_1084363614_6b01d32cfd13364e6398;park_way_1106402201_7e45154008d01d1feda2;park_way_1119219544_c3f540e7bc75b4549e1a;park_way_1119921718_a6e92a67bf565368ebd9;park_way_1124089055_7746be0b50c69b8707c1;park_way_1124828992_bffaa86b634a355693c3;park_way_1125144619_856fba919d9da9684547;park_way_1125144620_8c825c395c3a25388d85;park_way_1135950153_d31f6fcf00d47d70e1ac;park_way_113795800_7cfa8d3b75f0ac0724d3;park_way_1144281247_5d2038ebeb91026f8699;park_way_1150343721_347462ff1c3b29607e20;park_way_1156196453_afe87354c5e2b07b1746;park_way_1156196459_0f17c208eaba67a684da;park_way_115834973_a5e711bccba00204c35b;park_way_1172707221_249a4c5691c79df8ba40;park_way_1184849335_7f40e0230cc8f9b53424;park_way_1186494030_c4e5d708aaf84610958a;park_way_118926923_535f49cea74257798b54;park_way_118926926_e1ae44447d098e692b5e;park_way_1191446958_bc8fc97f93c5fb6f17ce;park_way_1199489898_e7b2bc1b241e141d971f;park_way_1199532065_08214662872ff06459d1;park_way_1206390306_a652aa4e93ea358d3628;park_way_1207060129_96463b99440edfa6bff4;park_way_1207332830_fb6ab2750a3b9dba5b49;park_way_1208265156_8147ca2e34d341a8b130;park_way_1208265158_8a9a0e1d396a08093e1f;park_way_1210572433_8cbd5452a5c1da7c85c1;park_way_1215829550_d5e81c0b02fda6cbd2ba;park_way_1215829556_d173c86caa728b29e326;park_way_1217527846_7026bdc22045e7a7602f;park_way_1217537982_2fd76317bcb15a491817;park_way_1218777643_cde4958fea5513535e2c;park_way_1220006227_ee62812301864d4affa7;park_way_122401862_3b6573741a3da924290f;park_way_122686452_c735738241295abba6f5;park_way_1231715896_04c65750a3b7b94dded9;park_way_1238661176_c783170f08f63ce88f34;park_way_1240984543_55157e6572c8fee35e72;park_way_1240984544_336e667988cf13b2706d;park_way_1241006118_12a025d2c69487a5a001;park_way_1241555392_e4f34a620d930ca68098;park_way_1243235929_33c67703dfb66124b6e3;park_way_1243254563_86bfcd07e06a03ef960b;park_way_1248997193_6367f2b45d1606aacfce;park_way_1249829826_d18daec56d9c98a11cce;park_way_1253845473_d2bb9ab525021dc6378a;park_way_1253845515_8b6b86291c1b13effb91;park_way_1254749649_1f98ab5d2e7d0f81fda4;park_way_125862474_436f95e3651e7a1021a5;park_way_1270788423_77f6aef66d1b18dabe04;park_way_1272828066_7ce352e7f4c53b9e2b68;park_way_1278772124_9a8972c3a2fa80ecfb6e;park_way_1284852011_126b69b2ee6338d36b43;park_way_128510778_f2cce057a1435338f2b3;park_way_1290631846_4a6207d48c74168b0250;park_way_1296416079_88c76940d757851527c1;park_way_1306901570_d7e9287136d84000998a;park_way_1306908284_6499747e2d6347d589d7;park_way_1312729960_59626298060668d2bf00;park_way_1316469302_5c4063f28d6c2a134e5d;park_way_1318025057_2ca72e9cbe34f8cdb301;park_way_132417430_e6d6534302c3ea000abe;park_way_1326437138_43f91ce9cfa3710c873c;park_way_1328835858_cf37c0780f85729d24f7;park_way_133182891_2b79cd3dd1f5542357ef;park_way_133340778_b610dc5af6abaff85075;park_way_1337017030_0e5e33ac4de53c3719a1;park_way_133857715_ae4ec415007bf4aa701c;park_way_133959051_2d216b333e1b3456b364;park_way_1341450596_99f9c22549baa3d76cab;park_way_1341451305_9c70fa4208184960f071;park_way_1346107775_742264a778b1777b585e;park_way_135269282_755afbc8014c9b2b5f73;park_way_1354135993_4992158f75a67bf06bc2;park_way_1354136001_4be18958bca3ae871276;park_way_1354140723_2a828d34c0856f9f6673;park_way_1354141151_2a549ca0b42f129d7311;park_way_1354141153_751a703aa680ea0e1a20;park_way_1363975879_1515da10cd4127249565;park_way_1366656634_699113b2aefb6eae3e56;park_way_1380176397_50f12fbb06e31395e040;park_way_1380596863_2970fd26173ea23ae280;park_way_138905256_4bd6a5e71468667e9a16;park_way_1389236061_a8ffaa6297547cb0331c;park_way_139217425_865ac7011be4e2f3799c;park_way_139218455_f7e71a6dc094264119e7;park_way_1412647455_98bcfa59941373be5ab8;park_way_1425759164_1d37dbdeefd17c316c76;park_way_1444039391_5788ed74683256d00ce3;park_way_145891266_1eabc7d833f88d7335e7;park_way_1460190403_f0f7b9293dce495df632;park_way_1470061072_66a23300c29edb1e9fa0;park_way_148485590_a0fff8d78394e7b19ba5;park_way_149418901_0ee624841845a79f8ad2;park_way_152941156_1b0e85594acfe6299a8f;park_way_1531159675_423d8e357d1a95f2a0d8;park_way_1537523724_f7d87ed33926ddbca0d4;park_way_1558735601_2cbdc3cddd720a1c73b5;park_way_1558744052_30c304e4938476d7c5ea;park_way_156681495_e014a1e280a8bc78e15d;park_way_1570622378_e2d414f03a8d8ebb1c5e;park_way_1578109605_fa372f3a4980ced0cc06;park_way_15802464_8d57da691eef3a2b0211;park_way_161520128_85607116b51121d69de6;park_way_169800539_a6368fde85a56c342b36;park_way_172883350_ad86be9180427a20164d;park_way_187152098_0bb0a089a9b5613d4785;park_way_192051693_893dbd2fcc9189f25295;park_way_192184216_2afaef4b68f3bdf90935;park_way_197115676_98dc1d97eacce22e9cda;park_way_199316737_0c55bb2805c3ef3c8df7;park_way_201068721_5dfa8d6078f809b8b28c;park_way_201073414_47cbf813780b26573129;park_way_217536635_9e768edf3d67b361222f;park_way_217565212_1ae73041376876d6e89f;park_way_217565867_b5c5a2961744fd84e6fa;park_way_221353983_846c94305b0abe5b7162;park_way_224733814_d2bb671c0acedf51ca3f;park_way_22895320_1f0791e387e31b8acbd5;park_way_249189366_a473d6eacd42a659d684;park_way_249189384_913e1e049cdb4bdc55b8;park_way_255664963_00344eb9714734f34dbd;park_way_259174707_c196893005e9087e4a2b;park_way_273780381_ded3d7c2dbc63d0fb316;park_way_273786646_bde804834c9ece514d9a;park_way_27791264_26c862539e077d9df5fc;park_way_28120266_182b01919179aba92a57;park_way_299877333_812fb04feb53d787c01c;park_way_309936964_59120ee075ac7e0dc0b3;park_way_313327208_a3896e647a714d59c82d;park_way_32258996_d04418a77d261142c021;park_way_323642593_60715c0e05a2f033f831;park_way_323642594_51e701d7b835cf1908f2;park_way_32424606_fb673a4753873d34f10a;park_way_32424881_3ff45803e8649aaa17eb;park_way_32425217_42838719e1484164bf18;park_way_324651009_e2953b48962668e1ce62;park_way_326032584_387666e0ec6b2d4bed44;park_way_328758429_6de3e77019ad0f3bc633;park_way_330471450_44af1eb41a1cf9bc87e4;park_way_335167581_6079afd5005caa7b30d4;park_way_33725070_5c64040c5494511f0b6e;park_way_343842758_a52a9d2eb39fe098a616;park_way_343842760_82911d137608a97e58b3;park_way_343842765_5a7534acf271ff743429;park_way_344076945_8b4d2414e4586a3c96e4;park_way_346025222_f47db2d4f27435ab579e;park_way_347990397_9cefc43b54eb215448ad;park_way_35312034_e7cc0fd5bb33ec3b3868;park_way_353437620_721389e9b777e5815b36;park_way_359408162_ca7fb2f82f6f6b3da493;park_way_362914141_10941c9c7f2d4c67efad;park_way_362931600_347234cb8a52dfe36055;park_way_363067571_6e911707768d6338e144;park_way_363121717_becccf2bb1b36e0a7afa;park_way_363131631_429f67c4a321de1e04db;park_way_36327876_263c92c1087839794837;park_way_368722865_aec0b6761f03375d7c17;park_way_36958500_20d8fdc43c35e29ccf3b;park_way_371381437_27f0cf5d81f0c896603b;park_way_38096679_afb36b7e167b1e21327e;park_way_38318887_79790c1fd2228f8ba5f4;park_way_385200731_0eecbef7de7488f449fa;park_way_38858233_70cbec29388b0df811af;park_way_38871256_082cfb66e623d75135e3;park_way_39022417_2ab3580bd67f07c46f14;park_way_397497237_ae427a20a585d9366025;park_way_402011848_3f17f319c3fa89c5727e;park_way_40584702_a937b64e323fd6a87ca9;park_way_40629056_4b1ebd71ce0cfdc36dc2;park_way_411067253_e79448caab95eb655493;park_way_41206188_0e1445733885535f9c85;park_way_41206258_b0ad2280846a4dda94f8;park_way_412939998_844b2fea7703b68087e5;park_way_423206239_0bd8ac0a8b447f6e9e11;park_way_42445763_16ad758babbdba469f1a;park_way_42475178_480a0229aae613f15a66;park_way_439843203_e08ae28f59e8398b5ec5;park_way_450309817_bd94e435f678f56b691d;park_way_45443161_e34ccdfe228e579b1964;park_way_454700271_581afeafc4774f159327;park_way_460600474_3ac944ce5570acbcf437;park_way_466642967_2eee0943001833257c35;park_way_469349055_6a791ac33ac5e5ccbba8;park_way_498986776_d8ef118f09ffbdabb710;park_way_52057921_9afd04d4a9ee06dce326;park_way_52063158_3dd683ffadcf5c083477;park_way_52097397_4ca76db3cf85869264b8;park_way_52156312_109e74a1a8b56ea7a090;park_way_52245593_c1b05ee579920416a636;park_way_56734547_601a1191d5bdb90a5b3d;park_way_579936565_951b7c202564aeb02c58;park_way_582562270_b0e130c42af2cefc16f7;park_way_585450316_260d5e977a7792e04f09;park_way_59358734_4917d2bfe296ad3a70b5;park_way_59358786_bce4608edfec8e1d6dc2;park_way_59358836_a79727f645a6e05b4765;park_way_610094122_e6b487b42ef774c0d5f1;park_way_610111576_7c7cdf78ac81e467c09b;park_way_641761936_d71ea38fd972cbc62df1;park_way_662278780_95141ac1f4554a0414b8;park_way_662280188_47cb55f88fde57bb0dbe;park_way_679185382_875f3edd2faff510422d;park_way_687216883_e3dfd73d194bbeaebcbc;park_way_695545728_96c104c669899e077827;park_way_696141704_f224afb2f2627cc67a70;park_way_699694043_189954dbd4ae18d864c9;park_way_700172523_bcdc9e10a1c92423a725;park_way_72385373_83cc3a1a53361621ccf2;park_way_734444604_98c2fd89c9f4e2fb87a7;park_way_741214123_b1bd462ad61dca6b91a2;park_way_757666950_07e41b9c7d43d1e29f8d;park_way_761064078_1df917b13442d8b1869a;park_way_761473411_31b2a94938af92518865;park_way_771371487_aa24ff3d93692a13b211;park_way_772906283_ffbe795306ef1a624092;park_way_777476399_9e43845673fa8f3941b9;park_way_777618530_659a593d6df5dfee60e3;park_way_777618532_d2cc1ae7e755a3e13606;park_way_81145144_85c8f0879ea3f1cffc38;park_way_81172826_ec8e5aa4c7d6a7a01022;park_way_81175566_d5cc55aadea9849dfe93;park_way_820161093_15c0808b7bb93017d444;park_way_82509365_3ef16b73e12e38584d58;park_way_837561053_0f3288b69982795ede40;park_way_845255699_e87926be5fa159787ea4;park_way_867500408_00a4805b1ed229ca510d;park_way_886187376_acb28896a4a19e41a376;park_way_90843344_5163eb58cb4f89fcd1ee;park_way_984930666_7fc15dd451962b1ea2ff",
      "euclidean_served_population": 3010042.490481466,
      "network_served_population": 915672.8333355933,
      "total_population": 8675732.02163326,
      "method": "Same routed park IDs; polygon Euclidean buffer versus entrance/network access"
    }
  ],
  "euclidean_population_baseline_all_green_spaces": 6995276.816485193,
  "route_validation": {
    "samples": 10,
    "distance_checks_passed": 10,
    "manual_field_validation": "not_performed",
    "uncertain_water_crossing_edges": 0
  },
  "land_cover": {
    "open_region_count": 60293,
    "pre_exclusion_open_area_km2": 215.23705673987595,
    "classes": [
      30,
      60
    ]
  },
  "mapped_protected_areas_count": 20,
  "candidate_generation": {
    "input_regions": 60293,
    "area_prefilter_regions": 6554,
    "count_cap_applied": false,
    "computationally_discarded_candidates": 0,
    "chunk_size": 256,
    "feasible_fragments": 4571,
    "parent_site_groups": 3551,
    "network_benefit_candidates": 4571,
    "heuristic_truncation": false
  },
  "candidate_routing_engine": {
    "engine": "Scipy directed bounded Dijkstra",
    "euclidean_lower_bound_verified": true,
    "metric_node_ball_is_only_a_safe_search_bound": "Final coverage always uses network path lengths plus both connectors"
  },
  "candidate_heat_screen": {
    "rankable": 4030,
    "unranked_missing_heat": 437,
    "temperature_imputation": false
  },
  "optimization": {
    "selected_count": 10,
    "additional_population": 82216.62022018433,
    "baseline_served_population": 915672.8333355933,
    "selection_method": "greedy maximum marginal population; suitability breaks ties; at most one fragment per parent site group",
    "access_scenario": "provisional",
    "population_total": 8675732.02163326,
    "modelled_after_served_population": 997889.4535557777,
    "benefit_semantics": "Modelled incremental coverage, not observed benefit of constructed parks"
  }
}
```

## Limitations

- Candidate legal availability requires independent verification.
- Baseline includes green spaces of unknown accessibility. Binary residential presence is only a historical proxy.
- Strict destinations use explicit OSM public-access evidence and mapped explicit-access entrances; this is not field verification. Provisional adds probable access and estimated entrances. Empty strict sources mean no verified mapped destination, not proof that no public park exists.
- 437 physically feasible benefiting candidates have inadequate observed beneficiary heat and remain unranked; no temperatures were imputed.

## Additional available-data evaluation

All generated GeoPackage layers passed geometry and boundary checks. Historical Euclidean population metrics include unknown-access green spaces and must not be read as public walking coverage.

```json
{
  "threshold_m": 800,
  "total_valid_raster_population": 8675732.02163326,
  "euclidean_served_population_all_green_spaces": 6995276.816485193,
  "euclidean_underserved_population_all_green_spaces": 1680455.2051480673,
  "euclidean_served_percent_all_green_spaces": 80.63039290566157,
  "destination_access": "Unknown access included; historical comparison only, not public walking coverage"
}
```
