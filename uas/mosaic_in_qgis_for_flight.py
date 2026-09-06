import os
import re
from subprocess import call
# from qgis.utils import iface
from qgis.core import QgsProject
# layers = iface.legendInterface().layers()
layers = QgsProject.instance().layerTreeRoot().layerOrder()
odered_layers = []
output_tifs = {'1':[], '2':[], '3':[], '4':[], '5':[]}

for lyr in layers:

    if 'trimmed' in output_tifs['1']:
        integ = re.findall(r'\d+', lyr.name().split('_')[-2])[0]
    else:
        integ = lyr.name().split('_')[1]

    cmd1 = 'gdal_translate -of GTiff -a_nodata 0 "{}" "{}"'.format(
        lyr.source(), lyr.source()
    )

    call(cmd1, shell=True)
    odered_layers.append(lyr.source())
    try:
        output_tifs[integ].append(lyr.source())
    except Exception as ex:
        integ = re.findall(r'\d+', lyr.name().split('_')[-2])[0]
        output_tifs[integ].append(lyr.source())
name = 'moz'
if 'trimmed' in output_tifs['1'][0]:
    output_path = os.path.dirname(output_tifs['1'][0]).replace('trimmed', '')
    for pa in output_path.split('/'):
        if '2019' in pa or '2018' in pa:
            name = pa
            break
else:
    path = os.path.dirname(output_tifs['1'][0].split('reflectance')[0])
    output_path = os.path.dirname(path)
    names = []
    i = 0
    paths = output_path.split('/')
    for pa in paths:

        if '2019' in pa or '2018' in pa:
            names.append(pa)
            break
        i = 1 + i

    name = '{}_{}'.format(paths[i], paths[i+1])

for idx, band in output_tifs.items():
    band = band[::-1]
    tifs = '" "'.join(band)
    moz_path = os.path.join(output_path, '{}_{}.tif'.format(name, idx) )
    # print idx
    cmd = 'gdal_merge.py -a_nodata -0 -ot Float32 -o ' \
          '"{}" -of GTiff ' \
          '"{}" '.format(moz_path, tifs)
    call(cmd, shell=True)
    print (moz_path)