import gdalnumeric
import glob
import numpy as np
import gdal
import os
import shutil
from collections import OrderedDict
classes0 = [
    {'from': 1, 'to': 347},
    {'from': 347, 'to': 492},
    {'from': 492, 'to': 620},
    {'from': 620, 'to': 711},
    {'from': 711, 'to': 802},
    {'from': 802, 'to': 911},
    {'from': 911, 'to': 1020},
    {'from': 1020, 'to': 1165},
    {'from': 1165, 'to': 1365},
    {'from': 1365, 'to': 1565},
    {'from': 1565, 'to': 1802},
    {'from': 1802, 'to': 2056},
    {'from': 2056, 'to': 2311},
    {'from': 2311, 'to': 2529},
    {'from': 2529, 'to': 2765},
    {'from': 2765, 'to': 3020},
    {'from': 3020, 'to': 3329},
    {'from': 3329, 'to': 3765},
    {'from': 3765, 'to': 13438},
    {'from':13438, 'to':18183}
]

classes1 = [
    {'from': 1, 'to': 445, 'name': 'dark_shadow_1_to_445'},
    {'from': 445, 'to': 668, 'name': 'medium_shadow_445_to_668'},
    {'from': 668, 'to': 1022, 'name': 'light_shadow_668_to_1022'},
    {'from': 1022, 'to': 1376, 'name': 'no_glint_1022_to_1376'},
    {'from': 1376, 'to': 1651, 'name': 'small_glint_1376_to_1651'},
    {'from': 1651, 'to': 2109, 'name': 'light_glint_1651_to_2109'},
    {'from': 2109, 'to': 13532, 'name': 'medium_glint_2109_to_13532'},
    {'from': 13532, 'to': 13545, 'name': 'high_glint_13532_to_13545'}
]

def get_count(path, classes):
    # Create class folders
    for x in range(1, len(classes) + 1):
        cls_path = os.path.join(path, str(x))

        if not os.path.isdir(cls_path):
            os.mkdir(cls_path)

    files = glob.glob(path+'/*.tif')
    class_count = OrderedDict()
    for f in files:
        for cls in classes:
            # print (cls)
            ds = gdal.Open(f)
            cls_folder = classes.index(cls)+1
            raster = np.array(ds.GetRasterBand(1).ReadAsArray())
            count = ((raster >= cls['from']) & (raster < cls['to'])).sum()
            class_count[cls_folder] = count
        max_count = max(class_count.values())
        for key, val in class_count.items():
            if val == max_count:
                curr_cls_path = os.path.join(path, str(key))
                catag_file = os.path.join(curr_cls_path, os.path.basename(f))
                # print (f, catag_file)
                shutil.copy(f, catag_file)
                # print (key)


def get_data(file_path):

    datafile = gdal.Open(file_path)

    if datafile is not None:
        src_band = datafile.GetRasterBand(1)

        stats = src_band.GetStatistics(True, True)

        if stats[1] <= 0:
            return False
        else:
            return datafile

    else:
        return False


def get_count2(path, classes):

    files = glob.glob(path+'/*.tif')
    class_count = OrderedDict()
    for f in files:
        for cls in classes:

            ds = get_data(f)
            if not ds:
                # os.remove(f)
                break

            cls_folder = cls['name']
            raster = np.array(ds.GetRasterBand(1).ReadAsArray())
            count = ((raster >= cls['from']) & (raster < cls['to'])).sum()
            class_count[cls_folder] = count
        max_count = max(class_count.values())

        for key, val in class_count.items():
            if val == max_count:
                curr_cls_path = os.path.join(path, str(key))
                if not os.path.isdir(curr_cls_path):
                    os.mkdir(curr_cls_path)

                catag_file = os.path.join(curr_cls_path, os.path.basename(f))
                shutil.copy(f, catag_file)

# get_count2('/media/geodev/Data2/cloudshadow/pond', classes1)


def remove_no_data_tiles(path):
    files = glob.glob(path + '/*.tif')
    nodata = os.path.join(path, 'nodata')
    os.mkdir(nodata)
    for f in files:
        if not f.endswith('.tif'):
            continue
        ds = get_data(f)
        if not ds:
            shutil.copyfile(f, os.path.join(nodata, os.path.basename(f)))
            # os.remove(f)
            break

remove_no_data_tiles('/media/geodev/Data2/cloudshadow/all_brooksville/all')

classes_dic = {
    1:{'from': 1, 'to': 347},
    2:{'from': 347, 'to': 492},
    3:{'from': 492, 'to': 620},
    4:{'from': 620, 'to': 711},
    5:{'from': 711, 'to': 802},
    6:{'from': 802, 'to': 911},
    7:{'from': 911, 'to': 1020},
    8:{'from': 1020, 'to': 1165},
    9:{'from': 1165, 'to': 1365},
    10:{'from': 1365, 'to': 1565},
    11:{'from': 1565, 'to': 1802},
    12:{'from': 1802, 'to': 2056},
    13:{'from': 2056, 'to': 2311},
    14:{'from': 2311, 'to': 2529},
    15:{'from': 2529, 'to': 2765},
    16:{'from': 2765, 'to': 3020},
    17:{'from': 3020, 'to': 3329},
    18:{'from': 3329, 'to': 3765},
    19:{'from': 3765, 'to': 13438},
    20:{'from':13438, 'to':18183}
}

