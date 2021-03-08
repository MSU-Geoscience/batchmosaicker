import os
import re
from subprocess import call
from qgis.utils import iface
from qgis.core import QgsProject
# layers = iface.legendInterface().layers()
layers = QgsProject.instance().layerTreeRoot().layerOrder()
odered_layers = []
output_tifs = {'1':[], '2':[], '3':[], '4':[], '5':[]}

for lyr in layers:
    integ = re.findall(r'\d+', lyr.name().split('_')[-1])[0]
    # print (integ,  lyr.name().split('_')[-1])
    cmd1 = 'gdal_translate -of GTiff -a_nodata 0 "{}" "{}"'.format(
        lyr.source(), lyr.source()
    )

    call(cmd1, shell=True)
    odered_layers.append(lyr.source())
    try:
        output_tifs[integ].append(lyr.source())
    except Exception as ex:
        integ = re.findall(r'\d+', lyr.name().split('_')[-1])[0]
        output_tifs[integ].append(lyr.source())

output_path = os.path.dirname(output_tifs['1'][0])
name = os.path.basename(output_tifs['1'][0])[0:7]

for idx, band in output_tifs.items():
    band = band[::-1]

    tifs = ';'.join(band)
    moz_saga_path = os.path.join(output_path, '{}_{}_v2.sdat'.format(name, idx))
    moz_tif_path = os.path.join(output_path, '{}_{}_v2.tif'.format(name, idx))
    if os.path.isfile(moz_tif_path):
        print (moz_tif_path, ' already exists.')
        continue
    print ('Running Mosaiking')
    cmd = 'saga_cmd grid_tools "Mosaicking" -TARGET_DEFINITION 0 -GRIDS "{}" -NAME "Mosaic" ' \
          '-TYPE 8 -RESAMPLING 0 -OVERLAP 2 -BLEND_DIST 1.0 -MATCH 0 ' \
          '-TARGET_USER_SIZE 0.1110777007089047003 -TARGET_USER_FITS 1 -TARGET_OUT_GRID ' \
          '"{}"'.format(tifs, moz_saga_path)
    try:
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
    #
    # processing.run('saga:mosaicrasterlayers', params, feedback=feedback)
    if os.path.isfile(moz_saga_path):
        cmd1 = 'gdal_translate -of GTiff "{}" "{}"'.format(
            moz_saga_path, moz_tif_path
        )

        call(cmd1, shell=True)
        print (moz_tif_path, ' successfully created!')
