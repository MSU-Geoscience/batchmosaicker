import os
from qgis.core import QgsProject
import resources.py.processing

layers = QgsProject.instance().layerTreeRoot().layerOrder()

output_tifs = []

for i, lyr in enumerate(layers):
    output_tifs.append(lyr.source())

flight_dir = os.path.dirname(output_tifs[0])
moz_path = os.path.join(flight_dir, '{}.tif'.format(os.path.basename(flight_dir)))
# print (moz_path)
sorted_tif = list(reversed(output_tifs))
#print (list(sorted_tif))
param = {
    'INPUT': sorted_tif, 'PCT': False, 'SEPARATE': False, 'NODATA_INPUT': 0,
    'NODATA_OUTPUT': -9999, 'OPTIONS': '', 'DATA_TYPE': 5, 'OUTPUT': moz_path
}
# print (param)
result = resources.py.processing.run("gdal:merge", param)
print (result['OUTPUT'])

#
# processing.run("qgis:refactorfields",
#                {
#                    'INPUT':'/mnt/13aa104a-192c-43e5-95af-68aba6ac57a9/field_data/analysis/all_bands_all_sites_4.shp',
#                    'FIELDS_MAPPING':[
#                        {'length': 254, 'expression': '"Name"', 'precision': 0, 'name': 'Name', 'type': 10},
#                        {'length': 50, 'expression': '"Date"', 'precision': 0, 'name': 'Date', 'type': 10},
#                        {'length': 254, 'expression': '"Sites"', 'precision': 0, 'name': 'Sites', 'type': 10},
#                        {'length': 20, 'expression': '"2018-03_1"', 'precision': 5, 'name': '2018-03_1', 'type': 6},
#                        {'length': 20, 'expression': '"2018-03_2"', 'precision': 5, 'name': '2018-03_2', 'type': 6},
#                        {'length': 20, 'expression': '"2018-03_3"', 'precision': 5, 'name': '2018-03_3', 'type': 6},
#                        {'length': 20, 'expression': '"2018-03_4"', 'precision': 5, 'name': '2018-03_4', 'type': 6},
#                        {'length': 20, 'expression': '"2018-03_5"', 'precision': 5, 'name': '2018-03_5', 'type': 6},
#                        {'length': 20, 'expression': '"2018-05_1"', 'precision': 5, 'name': '2018-05_1', 'type': 6},
#                        {'length': 20, 'expression': '"2018-05_2"', 'precision': 5, 'name': '2018-05_2', 'type': 6},
#                        {'length': 20, 'expression': '"2018-05_3"', 'precision': 5, 'name': '2018-05_3', 'type': 6},
#                        {'length': 20, 'expression': '"2018-05_4"', 'precision': 5, 'name': '2018-05_4', 'type': 6},
#                        {'length': 20, 'expression': '"2018-05_5"', 'precision': 5, 'name': '2018-05_5', 'type': 6},
#                        {'length': 20, 'expression': '"2018-06_1"', 'precision': 5, 'name': '2018-06_1', 'type': 6},
#                        {'length': 20, 'expression': '"2018-06_2"', 'precision': 5, 'name': '2018-06_2', 'type': 1},
#                        {'length': 20, 'expression': '"2018-06_3"', 'precision': 5, 'name': '2018-06_3', 'type': 6},
#                        {'length': 20, 'expression': '"2018-06_4"', 'precision': 5, 'name': '2018-06_4', 'type': 6},
#                        {'length': 20, 'expression': '"2018-06_5"', 'precision': 5, 'name': '2018-06_5', 'type': 6},
#                        {'length': 20, 'expression': '"2018-07_1"', 'precision': 5, 'name': '2018-07_1', 'type': 6},
#                        {'length': 20, 'expression': '"2018-07_2"', 'precision': 5, 'name': '2018-07_2', 'type': 6},
#                        {'length': 20, 'expression': '"2018-07_3"', 'precision': 5, 'name': '2018-07_3', 'type': 1},
#                        {'length': 20, 'expression': '"2018-07_4"', 'precision': 5, 'name': '2018-07_4', 'type': 6},
#                        {'length': 20, 'expression': '"2018-07_5"', 'precision': 5, 'name': '2018-07_5', 'type': 6},
#                        {'length': 20, 'expression': '"2018-12_1"', 'precision': 5, 'name': '2018-12_1', 'type': 6},
#                        {'length': 20, 'expression': '"2018-12_2"', 'precision': 5, 'name': '2018-12_2', 'type': 6},
#                        {'length': 20, 'expression': '"2018-12_3"', 'precision': 5, 'name': '2018-12_3', 'type': 6},
#                        {'length': 20, 'expression': '"2018-12_4"', 'precision': 5, 'name': '2018-12_4', 'type': 6},
#                        {'length': 20, 'expression': '"2018-12_5"', 'precision': 5, 'name': '2018-12_5', 'type': 6}],
#                    'OUTPUT':'/mnt/13aa104a-192c-43e5-95af-68aba6ac57a9/field_data/analysis/all_bands_all_sites_5.shp'}
#                )