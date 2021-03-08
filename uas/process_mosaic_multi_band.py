import os
from glob import glob
from subprocess import call
# from download_extract import project_gcp, remove_black_frame
# print 'Hello'
# # #path = '/mnt/13aa104a-192c-43e5-95af-68aba6ac57a9/reflectance/gcp/'
# path = '/media/geodev/Seagate Expansion Drive/MBRACE_Imagery/2018-12_Gulfport_Collection/Micasense/2018-12-18/Flight1/000/reflectance/gcp/'
# mask_sun_glit(path)
# input_path = '/media/geodev/Seagate Expansion Drive/Micasense_Updated_Imagery/2018-07-16/F1/000/gcp/'
# output_path = '/media/geodev/Seagate Expansion Drive/Micasense_Updated_Imagery/2018-07-16/F1/000/proj/'
import gdal
from gdalconst import GA_ReadOnly

path = '/media/geodev/Seagate Expansion Drive/MBRACE_HSI/2018-07/Flight1/'
def project_gcp(input_path, output_path):

    if not os.path.isdir(output_path):
        os.makedirs(output_path)

    tifs = glob(input_path+'/*_rf')
    print tifs
    for tif in tifs:
        output_tif = os.path.join(output_path, os.path.basename(tif))
        dataset = gdal.Open(tif, GA_ReadOnly)
        print 'prject', dataset.RasterCount

        project = 'gdalwarp -overwrite "{}" "{}"'.format(
            tif, output_tif)
        call(project, shell=True)
    remove_black_frame(output_path)

def remove_black_frame(input_path):
    output_path = input_path.replace('proj', 'trimmed')
    # print output_path
    if not os.path.isdir(output_path):
        os.makedirs(output_path)
    tifs = glob(input_path + '/*.tif')
    for input_tif in tifs:
        output_tif_path = os.path.join(output_path, os.path.basename(input_tif))
        calc = 'gdal_calc.py -A "{}" --outfile="{}" ' \
               '--calc="A*(A>0.00999)" --overwrite --NoDataValue=0'.format(
            input_tif, output_tif_path
        )

        call(calc, shell=True)

for gcp_path, sub_dirs, files in os.walk(path):
# for gcp_path in glob(path + '*gcp*'):
#     print gcp_path
    # if gcp_path.endswith('gcp'):
    # print 'gcp'
    # trimmed = gcp_path.replace('gcp', 'trimmed')
    # if os.path.isdir(trimmed):
    #     continue
    # output_path = '{}/proj'.format(gcp_path)

    # project_gcp(gcp_path, output_path)
    remove_black_frame(gcp_path)