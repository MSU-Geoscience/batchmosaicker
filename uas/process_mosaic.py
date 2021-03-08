import os
import time
import shutil
from collections import OrderedDict
from uas_utils import mosaic_by_mission, mosaic_by_date, mosaic_by_flight, save_ungrouped_orders, raster_intersection, \
    order_files2, project_path, test_erranious_files, mosaic_failed_path, project_raster, order_path, prepare_output, \
    mosaic_files, group_mosaic_files, group_by_continuity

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
# PATH = '/mnt/13aa104a-192c-43e5-95af-68aba6ac57a9/Micasense_Updated_Imagery/2018-05_No_Vignette'

# PATH = '/mnt/13aa104a-192c-43e5-95af-68aba6ac57a9/Micasense_Updated_Imagery/2018-05_No_Vignette/2018-05-07/'
# PATH = '/mnt/13aa104a-192c-43e5-95af-68aba6ac57a9/Micasense_Updated_Imagery/2018-05_No_Vignette/2018-05-08/'
PATH = '/mnt/13aa104a-192c-43e5-95af-68aba6ac57a9/Micasense_Updated_Imagery/2018-05/'
# PATH = '/mnt/13aa104a-192c-43e5-95af-68aba6ac57a9/Micasense_Updated_Imagery/2018-05_No_Vignette/2018-05-10/'
# PATH = '/mnt/13aa104a-192c-43e5-95af-68aba6ac57a9/Micasense_Updated_Imagery/2018-05_No_Vignette/2018-05-11/'

# PATH = '/mnt/13aa104a-192c-43e5-95af-68aba6ac57a9/test_data/'
# PATH = '/mnt/13aa104a-192c-43e5-95af-68aba6ac57a9/Micasense_Updated_Imagery/2018-05_No_Vignette/2018-05-09/Box2_2'
# process_raster_path(PATH)
# tif_1 = '/mnt/13aa104a-192c-43e5-95af-68aba6ac57a9/drone/scripts/images/IMG_0195_3_gcp.tif'
# tif_2 = '/mnt/13aa104a-192c-43e5-95af-68aba6ac57a9/drone/scripts/images/IMG_0196_3_gcp.tif'
# path = '/media/geodev/Seagate Expansion Drive/2018-05_Micasense_No_Vignette/'
# project_path(PATH, overwrite=True)

# return groups
# print groups
curr_path = '/mnt/13aa104a-192c-43e5-95af-68aba6ac57a9/test_data/001'
groups = mosaic_by_mission(PATH)

# check_rasters(PATH)
# group_mosaic_files(txt_tiffs.split(','), output_path, name, idx)
# mosaic_failed_path(PATH)
# test_erranious_files(PATH, include='failed_2_2.txt')
img1 = '/mnt/13aa104a-192c-43e5-95af-68aba6ac57a9/test_data/000/clip/IMG_0046_1_gcp.tif'
img2 = '/mnt/13aa104a-192c-43e5-95af-68aba6ac57a9/test_data/001/clip/IMG_0133_1_gcp.tif'
# print order_files2(img1, img2)
# print raster_intersection(img1, img2)
# curr_path = '/mnt/13aa104a-192c-43e5-95af-68aba6ac57a9/test_data/000'
# save_ungrouped_orders(curr_path, 2)
# glint_tif = process_for_glint('>', img2, -99999, 'gl')
# print glint_tif

end = time.time()
print
'The code took ', ((end - start) * 0.0166667), ' minutes to run'

# for path, sub_dirs, files in os.walk(PATH):
#     if not os.path.isdir(path):
#         continue
#     if path.endswith('clip'):
#         duplicate_clip = os.path.join(path, 'clip')
#         if os.path.isdir(duplicate_clip):
#             shutil.rmtree(duplicate_clip)
