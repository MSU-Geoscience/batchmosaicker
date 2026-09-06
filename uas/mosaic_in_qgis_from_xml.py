import os
import re
import sys
from subprocess import call
import xml.etree.ElementTree as ET

# export1 = 'export PYTHONPATH="/usr/share/qgis/python"\\'
# export2 = 'export LD_LIBRARY_PATH="/usr/lib/qgis"\\'
# export3 = 'export QGIS_PREFIX="/usr"\\'
#
# call(export1, shell=True)
# call(export2, shell=True)
# call(export3, shell=True)
#
# sys.path.append('/usr/share/qgis/python')
# sys.path.append('/usr/share/qgis/python/plugins/')
#
# from qgis.core import QgsApplication, QgsProcessingFeedback
# # from PyQt4.QtGui import QApplication
#
#
# qgs = QgsApplication([], False)
# qgs.setPrefixPath("/usr", True)
# qgs.initQgis()
# sys.path.append('/usr/share/qgis/python/plugins/')
# # Prepare processing framework
#
# from processing.core.Processing import Processing
#
# Processing.initialize()
#
# import processing
#
# feedback = QgsProcessingFeedback()

#DATA_PATH = '/mnt/13aa104a-192c-43e5-95af-68aba6ac57a9/Micasense_Updated_Imagery/2018-03/'
#DATA_PATH = '/mnt/13aa104a-192c-43e5-95af-68aba6ac57a9/Micasense_Updated_Imagery/2018-03/'
DATA_PATH = '/mnt/13aa104a-192c-43e5-95af-68aba6ac57a9/Micasense_Updated_Imagery/2018-05/'
odered_layers = []
output_tifs = {'1': [], '2': [], '3': [], '4': [], '5': []}

for dir_path, sub_dirs, files in os.walk(DATA_PATH):

    for a_file in files:
        if a_file.endswith('.qgs') and 'map' in a_file.lower():
            output_tifs['1'][:] = []
            output_tifs['2'][:] = []
            output_tifs['3'][:] = []
            output_tifs['4'][:] = []
            output_tifs['5'][:] = []
            project_file_path = os.path.join(dir_path, a_file)
            root = ET.parse(project_file_path).getroot()
            source_1 = None
            # print (root.findall('layer-tree-group/layer-tree-layer'))
            # print (root.findall('layer-tree-group/layer-tree-group/layer-tree-layer'))
            if len(root.findall('layer-tree-group/layer-tree-layer')) < 1:
                root_list = root.findall('layer-tree-group/layer-tree-group/layer-tree-layer')
            else:
                root_list = root.findall('layer-tree-group/layer-tree-layer')
            # get the first source to know the path

            output_path = os.path.dirname(project_file_path)

            # create the output file name from path
            moz_name = 'moz'
            names = []
            i = 0
            for pa in output_path.split('/'):
                if '2019' in pa or '2018' in pa:
                    names.append(pa)
                    i = 1 + i
                if i == 2:
                    break

                moz_name = '_'.join(names)
            moz_tif_path1 = os.path.join(output_path, '{}_1_v2.tif'.format(moz_name))
            moz_saga_path1 = os.path.join(output_path, '{}_1_v2.sdat'.format(moz_name))
            if os.path.isfile(moz_saga_path1): # if one of the files are created, skip it.
                if not os.path.isfile(moz_tif_path1):
                    cmd1 = 'gdal_translate -of GTiff "{}" "{}"'.format(
                        moz_saga_path1, moz_tif_path1
                    )

                    call(cmd1, shell=True)
                continue
            # moz_tif_path = os.path.join(output_path, '{}_{}_v2.tif'.format(name, idx))
            # if os.path.isfile(moz_tif_path):
            #     print (moz_tif_path, ' already exists.')
            #     continue

            for type_tag in root_list:

                source = type_tag.get('source')
                # print ('Processing: ', source)
                name = type_tag.get('name')

                # for new data only
                integ = re.findall(r'\d+', name.split('_')[-2])[0]
                # temp_source = source.replace('.tif', '_0_nodata.tif')
                # cmd1 = 'gdal_translate -of GTiff -a_nodata 0 "{}" "{}"'.format(
                #     source, temp_source
                # )
                #
                # call(cmd1, shell=True)
                # if os.path.isfile(source):
                #     os.remove(source)
                #     os.rename(temp_source, source)
                # else:
                #     print (source)

                # fix changed path
                print (source, project_file_path, a_file)
                sources = source.split('/Micasense_Updated_Imagery/')
                try:
                    source = os.path.join(DATA_PATH, sources[1])
                except IndexError as ex:

                    source = os.path.join(os.path.dirname(project_file_path), sources[0])

                output_tifs[integ].append(source)
                # create name

            for idx, band in output_tifs.items():
                band = band[::-1]

                tifs = ';'.join(band)
                moz_saga_path = os.path.join(output_path, '{}_{}_v2.sdat'.format(moz_name, idx))
                moz_tif_path = os.path.join(output_path, '{}_{}_v2.tif'.format(moz_name, idx))
                if os.path.isfile(moz_tif_path):
                    print (moz_tif_path, ' already exists.')
                    continue
                print  ('Running Mosaiking')
                cmd = 'saga_cmd grid_tools "Mosaicking" -TARGET_DEFINITION 0 -GRIDS "{}" -NAME "Mosaic" ' \
                '-TYPE 8 -RESAMPLING 0 -OVERLAP 2 -BLEND_DIST 1.0 -MATCH 0 ' \
                '-TARGET_USER_SIZE 0.1110777007089047003 -TARGET_USER_FITS 1 -TARGET_OUT_GRID ' \
                '{}'.format(tifs, moz_saga_path)
                try:
                    print(cmd)
                    call(cmd, shell=True)
                except Exception as ex:
                    print (ex, cmd)
                # params = {
                #         'GRIDS': band,
                #         'NAME': 'Mosaic', 'TYPE': 8, 'RESAMPLING': 0, 'OVERLAP': 2,
                #         'BLEND_DIST': 1.0, 'MATCH': 0,
                #         'TARGET_USER_XMIN TARGET_USER_XMAX TARGET_USER_YMIN TARGET_USER_YMAX': None,
                #         'TARGET_USER_SIZE': 0.1110777007089047003, 'TARGET_USER_FITS': 1,
                #         'TARGET_OUT_GRID': moz_saga_path
                #     }
                # processing.run('saga:mosaicrasterlayers', params, feedback=feedback)
                if os.path.isfile(moz_saga_path):
                    cmd1 = 'gdal_translate -of GTiff "{}" "{}"'.format(
                        moz_saga_path, moz_tif_path
                    )

                    call(cmd1, shell=True)
                    print (moz_tif_path, ' successfully created!')

print ('Mosaicing complete!')