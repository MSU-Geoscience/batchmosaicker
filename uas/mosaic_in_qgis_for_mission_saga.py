import os
import re
from subprocess import call

odered_layers = []
output_tifs = {'1': [], '2': [], '3': [], '4': [], '5': []}
DATA_PATH = '/mnt/13aa104a-192c-43e5-95af-68aba6ac57a9/Micasense_Updated_Imagery/2018-05_No_Vignette/2018-05-11/'
for dir_path, sub_dirs, files in os.walk(DATA_PATH):
    if 'clip' not in sub_dirs:
        continue
    # print (files)
    for a_file in files:
        if a_file.endswith('v6.tif'):
            source_path = os.path.join(dir_path, a_file)
        else:
            continue

        integ = re.findall(r'\d+', a_file.split('_')[-2])[0]

        try:
            output_tifs[integ].append(source_path)
        except Exception as ex:
            integ = re.findall(r'\d+', a_file.split('_')[-2])[0]
            output_tifs[integ].append(source_path)
print (output_tifs)
output_path = os.path.dirname(output_tifs['1'][0])
name = os.path.basename(output_tifs['1'][0])[0:7]

for idx, band in output_tifs.items():
    band = band[::-1]

    tifs = ';'.join(band)
    moz_saga_path = os.path.join(DATA_PATH, '{}_{}_v6.sdat'.format(name, idx))
    moz_tif_path = os.path.join(DATA_PATH, '{}_{}_v6.tif'.format(name, idx))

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

    if os.path.isfile(moz_saga_path):
        cmd1 = 'gdal_translate -of GTiff "{}" "{}"'.format(
            moz_saga_path, moz_tif_path
        )

        call(cmd1, shell=True)
        print (moz_tif_path, ' successfully created!')

print ('Mosaicing complete!')