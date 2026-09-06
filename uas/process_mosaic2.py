import os
import time
from collections import OrderedDict
from uas_utils2 import project_path, test_erranious_files, mosaic_failed_path, check_rasters, project_raster, order_path, prepare_output, mosaic_groups, mosaic_files, group_mosaic_files, group_by_continuity

start = time.time()

# from download_extract import project_gcp, remove_black_frame
# print 'Hello'
# # #path = '/mnt/13aa104a-192c-43e5-95af-68aba6ac57a9/reflectance/gcp/'
# path = '/media/geodev/Seagate Expansion Drive/MBRACE_Imagery/2018-12_Gulfport_Collection/Micasense/2018-12-18/Flight1/000/reflectance/gcp/'
# mask_sun_glit(path)
# input_path = '/media/geodev/Seagate Expansion Drive/Micasense_Updated_Imagery/2018-07-16/F1/000/gcp/'
# output_path = '/media/geodev/Seagate Expansion Drive/Micasense_Updated_Imagery/2018-07-16/F1/000/proj/'
# PATH = '/media/geodev/Data2/2019-07_Collection/2018_05_08_No_Vignette_Correction/Box4_1/000/'
# PATH = '/mnt/13aa104a-192c-43e5-95af-68aba6ac57a9/2019_G/000'
# PATH = '/mnt/13aa104a-192c-43e5-95af-68aba6ac57a9/Micasense_Updated_Imagery/2018-05/'
# PATH = '/mnt/13aa104a-192c-43e5-95af-68aba6ac57a9/test_data/000'
PATH = '/media/geodev/Seagate Expansion Drive/2018-05_Micasense_No_Vignette/2018-05-10/Box1_4/000/clip'
# process_raster_path(PATH)
# tif_1 = '/mnt/13aa104a-192c-43e5-95af-68aba6ac57a9/drone/scripts/images/IMG_0195_3_gcp.tif'
# tif_2 = '/mnt/13aa104a-192c-43e5-95af-68aba6ac57a9/drone/scripts/images/IMG_0196_3_gcp.tif'
path = '/media/geodev/Seagate Expansion Drive/2018-05_Micasense_No_Vignette/'
# project_path(path)

    # return groups
    # print groups
groups = mosaic_groups(PATH)
# check_rasters(PATH)
# group_mosaic_files(txt_tiffs.split(','), output_path, name, idx)
# mosaic_failed_path(PATH, exclude='failed_2_2.txt')
# test_erranious_files(PATH, include='failed_2_2.txt')
end = time.time()
print(end - start)


