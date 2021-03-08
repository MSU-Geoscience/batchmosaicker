import os
from subprocess import call
import gdal
# import numpy as np
# import json
# import rasterio
# from rasterio.mask import mask
from subprocess import call

from osgeo import ogr, osr
from query_center import guess_paths_from_name
from config import *


#
# tif_files = files.split(',')
#
# temp_path = TEMP_DIR
#
# user_path = str(uuid4())
# proc_dir = os.path.join(temp_path, user_path)
# os.makedirs(proc_dir)
def make_dir(path):

    cmd = '/usr/bin/python3.5 /var/www/html/web_map/simplemap/resources/py/make_dir.py "{}"'.format(
        path
    )

    call(cmd, shell=True)


def shp_from_geojson(geom, output_path):
    ogr_geom = ogr.CreateGeometryFromJson(geom)
    driver = ogr.GetDriverByName('ESRI Shapefile')
    ds = driver.CreateDataSource(output_path)
    srs = osr.SpatialReference()
    srs.ImportFromEPSG(4326)

    layer = ds.CreateLayer('polygon', srs=srs, geom_type=ogr.wkbPolygon)
    field_testfield = ogr.FieldDefn("id", ogr.OFSTInt16)
    layer.CreateField(field_testfield)
    feature = ogr.Feature(layer.GetLayerDefn())
    feature.SetField("id", 1)
    feature.SetGeometry(ogr_geom)
    layer.CreateFeature(feature)
    feature = None
    ds = None


def geojson_from_text(geom, output_path):
    cont = """
    {
        "type": "Polygon",
        "coordinates": %s
    }
    """ % (geom)

    ogr_geom = ogr.CreateGeometryFromJson(cont)
    driver = ogr.GetDriverByName('GeoJSON')
    ds = driver.CreateDataSource(output_path)
    srs = osr.SpatialReference()
    srs.ImportFromEPSG(4326)

    layer = ds.CreateLayer('polygon', srs=srs, geom_type=ogr.wkbPolygon)
    field_testfield = ogr.FieldDefn("id", ogr.OFSTInt16)
    # field_testfield.SetWidth(50)
    layer.CreateField(field_testfield)
    feature = ogr.Feature(layer.GetLayerDefn())
    feature.SetField("id", 1)
    feature.SetGeometry(ogr_geom)
    layer.CreateFeature(feature)
    feature = None
    ds = None


# # print cont
# shp_path = os.path.join(proc_dir, 'clip.shp')
# geojson_path = os.path.join(proc_dir, 'clip.json')
# # print cont2
# geojson_from_text(cont2, geojson_path)
# json_tf = '/mnt/13aa104a-192c-43e5-95af-68aba6ac57a9/data/gulf_of_mexico_clip/test3.geojson'
def clip_single_raster(clip_shp, input_tif, output_tif):
    clip_wrap = 'gdalwarp -q -multi -wo NUM_THREADS=ALL_CPUS -cutline "{}" ' \
                ' -crop_to_cutline "{}" "{}"'. \
        format(clip_shp, input_tif, output_tif)
    call(clip_wrap, shell=True)

def clip_raster(raster_files, user_path, geom):
    geojson_path = os.path.join(TEMP_DIR, user_path, 'clip.json')
    geojson_from_text(geom, geojson_path)

    output_dict = []
    clipped_files = []

    for t_file in raster_files:
        dict = {}

        if not os.path.isfile(t_file):
            sub_folder, variable, year = guess_paths_from_name(t_file)
            t_file_path = os.path.join(DATA_DIR, variable, year, sub_folder, t_file + '.tif')
            tif_name = t_file
        else:
            t_file_path = t_file
            tif_name = os.path.basename(t_file)
        if not '.tif' in tif_name:
            tif_name = '{}.tif'.format(tif_name)

        output_path = os.path.join(TEMP_DIR, user_path, tif_name)
        clipped_files.append(output_path)
        # if not os.path.isfile(t_file_path):
        clip_wrap = 'gdalwarp -q -multi -wo NUM_THREADS=ALL_CPUS -cutline "{}" ' \
                    ' -crop_to_cutline "{}" "{}"'. \
            format(geojson_path, t_file_path, output_path)

        call(clip_wrap, shell=True)

        datafile = gdal.Open(output_path)
        # print datafile
        if datafile is not None:
            src_band = datafile.GetRasterBand(1)

            stats = src_band.GetStatistics(True, True)
            dict['name'] = t_file

            dict['value'] = stats[2]
            output_dict.append(dict)

    return output_dict, clipped_files
