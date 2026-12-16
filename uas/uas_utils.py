import re
from collections import OrderedDict, defaultdict, Counter
from glob import glob
from subprocess import call, check_output, Popen, PIPE
from dateutil.parser import parse

from itertools import groupby
import numpy as np

from osgeo import gdal, gdal_array, ogr
import os
from .pixel_calculator import align_rasters, aligned_path
from .hyperspectral_detector import (
    detect_flight_folder_pattern,
    find_hyperspectral_files,
    find_flight_folders,
    get_hyperspectral_files_in_folder,
    get_files_for_processing,
    is_hyperspectral_file,
    analyze_hyperspectral_structure,
    has_rf_marker,
    strip_raster_ext
)
from .mosaic_logger import get_logger

logger = get_logger()

SHP_DRIVER = ogr.GetDriverByName("ESRI Shapefile")
SOURCE_NODATA = '-10000'
STOP_RUN = False

# from download_extract import project_gcp, remove_black_frame
# print 'Hello'
# # #path = '/mnt/13aa104a-192c-43e5-95af-68aba6ac57a9/reflectance/gcp/'
# path = '/media/geodev/Seagate Expansion Drive/MBRACE_Imagery/2018-12_Gulfport_Collection/Micasense/2018-12-18/Flight1/000/reflectance/gcp/'
# mask_sun_glit(path)
# input_path = '/media/geodev/Seagate Expansion Drive/Micasense_Updated_Imagery/2018-07-16/F1/000/gcp/'
# output_path = '/media/geodev/Seagate Expansion Drive/Micasense_Updated_Imagery/2018-07-16/F1/000/proj/'


def process_raster(input_path, proj_output_path, clip_output_path, overwrite=True):
    """
    Project and remove black frame of a raster
    :param input_path: The input path where the rasters are found
    :type input_path: String
    :param proj_output_path: Projected output tif path
    :type proj_output_path: String
    :param clip_output_path: Clipped tif path
    :type clip_output_path: String
    :param overwrite: Overwrite existing outputs or not.
    :type overwrite: Boolean
    :return:
    :rtype:
    """
    if not os.path.isdir(proj_output_path):
        os.makedirs(proj_output_path)

    if not os.path.isdir(clip_output_path):
        os.makedirs(clip_output_path)

    tifs = glob(input_path + '/*.tif')

    for input_tif in tifs:

        output_tif = project_raster(input_tif, proj_output_path, overwrite=overwrite)

        if output_tif is None:
            continue
        else:
            remove_black_frame(output_tif, clip_output_path, overwrite=overwrite)


def project_raster(input_tif, proj_output_path, overwrite):
    """
    Georeferenced a gcp projected tif.
    See https://gis.stackexchange.com/questions/322029/gdal-calc-outputs-image-with-no-projection
    :param input_tif: The tif file to be georeferenced
    :type input_tif: String
    :param proj_output_path: Output path
    :type proj_output_path: String
    :param overwrite: Overwrite existing file if exists
    :type overwrite: Boolean
    :return: Output georeferenced tif file path
    :rtype: String
    """
    if not os.path.isdir(proj_output_path):
        os.mkdir(proj_output_path)

    output_tif = os.path.join(proj_output_path, os.path.basename(input_tif))

    if os.path.isfile(output_tif):

        if overwrite:
            os.remove(output_tif)
        else:
            return output_tif

    project = 'gdalwarp -srcnodata {} -dstnodata -9999 -overwrite "{}" "{}"'.format(
        SOURCE_NODATA, input_tif, output_tif
    )
    call(project, shell=True)
    return output_tif

def project_path(path, overwrite=False):
    for dir_path, sub_dirs, files in os.walk(path):
        for a_file in files:
            if a_file.endswith('.tif'):
                file_path = '{}/{}'.format(dir_path, a_file)
                output_dir = os.path.join(dir_path, 'clip')
                project_raster(file_path, output_dir, overwrite)

def create_clip_polygon(tif_boundary):
    """
    Create black boundaries clip polygon.
    :param tif_boundary: The tif boundary shapefile that matches a tif file.
    :type tif_boundary: String
    :return: The clip boundary shapefile
    :rtype: String
    """
    if os.path.isfile(tif_boundary):

        in_file = SHP_DRIVER.Open(tif_boundary, 1)

        in_layer = in_file.GetLayer()

        suffix = '_clip.shp'

        clip_boundary = tif_boundary.replace('.shp', suffix)

        if os.path.exists(clip_boundary):
            SHP_DRIVER.DeleteDataSource(clip_boundary)
        out_file = SHP_DRIVER.CreateDataSource(clip_boundary)
        dest_srs = ogr.osr.SpatialReference()
        dest_srs.ImportFromEPSG(32616)
        out_layer = out_file.CreateLayer(
            os.path.basename(clip_boundary),
            dest_srs,
            geom_type=in_layer.GetLayerDefn().GetGeomType()
        )

        out_layer_def = in_layer.GetLayerDefn()

        in_feature = in_layer.GetNextFeature()

        out_feature = ogr.Feature(out_layer_def)

        geom = in_feature.GetGeometryRef()

        # create a buffer polygon with negative distance to crop out black pixel
        simple = geom.Buffer(-0.08881329)

        out_feature.SetGeometry(simple.Clone())

        out_layer.CreateFeature(out_feature)
        in_feature.Destroy()
        out_feature.Destroy()
        in_file = None
        out_file = None
        return clip_boundary


def clip_raster(input_tif, output_tif):
    """
    Clip raster by remove two pixel from its boundaries.
    :param input_tif: The input tif file path to be clipped
    :type input_tif: String
    :param output_tif: The output tif file path clipped
    :type output_tif: String
    :return:
    :rtype:
    """
    tif_boundary = input_tif.replace('.tif', '.shp')
    if os.path.exists(tif_boundary):
        SHP_DRIVER.DeleteDataSource(tif_boundary)

    merged_boundary = create_raster_polygon(input_tif, tif_boundary)

    # Delete original tif_boundary
    clip_boundary = create_clip_polygon(merged_boundary)
    # clip the tif file with buffer polygon
    gdal_wrap = 'gdalwarp -srcnodata {} -dstnodata -9999 ' \
                '-overwrite -crop_to_cutline  -cutline {} {} {}'.format(
        SOURCE_NODATA, clip_boundary, input_tif, output_tif)

    call(gdal_wrap, shell=True)
    if os.path.isfile(str(merged_boundary)):
        SHP_DRIVER.DeleteDataSource(merged_boundary)

    if os.path.isfile(str(tif_boundary)):
        SHP_DRIVER.DeleteDataSource(tif_boundary)

    if os.path.isfile(str(clip_boundary)):
        SHP_DRIVER.DeleteDataSource(clip_boundary)


def create_raster_polygon(input_tif, tif_boundary):
    """
    Creates a polygon from a raster file.
    :param input_tif: Input tif file path.
    :type input_tif: String
    :param tif_boundary: Output shapefile path.
    :type tif_boundary: String
    :return: Merged output shapefile path.
    :rtype: String
    """
    cmd = 'gdal_polygonize "{}" "{}" -8 -b 1 -f "ESRI Shapefile" None DN'.format(
        input_tif, tif_boundary
    )
    call(cmd, shell=True)
    # Merge the boundary raster because sometimes the layer comes as multiple features
    merged_boundary = tif_boundary.replace('.shp', '_mg.shp')
    merge_cmd = 'ogr2ogr "{}" "{}" -dialect sqlite -sql ' \
                '"SELECT ST_Union(geometry) AS geometry FROM {}"'.format(
        merged_boundary, tif_boundary, os.path.basename(tif_boundary).split('.')[0]
    )
    call(merge_cmd, shell=True)
    return merged_boundary


def remove_black_frame(input_tif, clip_output_path, overwrite):
    """
    Checks and executes removal of black frame.
    :param input_tif: The input tif file path.
    :type input_tif: String
    :param clip_output_path: The output tif path.
    :type clip_output_path: String
    :param overwrite: Overwrite existing outputs
    :type overwrite: String
    :return:
    :rtype:
    """
    output_tif = os.path.join(
        clip_output_path, os.path.basename(input_tif)
    )
    # if ouptut exists, skip processing
    if os.path.isfile(output_tif):
        if overwrite:
            os.remove(output_tif)
        else:
            return output_tif

    clip_raster(input_tif, output_tif)


def calculate_area(shapefile):
    """
    Calculate area of a shapeifle.
    :param shapefile: The shapefile to be calculated.
    :type shapefile: String
    :return: The area
    :rtype: Float
    """
    in_file = SHP_DRIVER.Open(shapefile, 1)

    in_layer = in_file.GetLayer()

    areas = []

    for feature in in_layer:
        geom = feature.GetGeometryRef()
        area = geom.GetArea()
        areas.append(area)

    total_area = sum(areas)
    return total_area


def get_intersecting_geom_area(shp1, shp2):
    """
    Gets the intersecting and non-intersecting area of sun glint.
    The intersection is checked against the next image boundary.
    :param shp1: The next image boundary shapefile path
    :type shp1: String
    :param shp2: The current sun glint boundary shapefile path
    :type shp2: String
    :return: Tuple of intersecting and non-intersecting area.
     Area is in unit of the projection.
    :rtype: Tuple
    """
    in_file2 = SHP_DRIVER.Open(shp2, 1)
    try:
        in_layer2 = in_file2.GetLayer()
        in_feature2 = in_layer2.GetNextFeature()
        geom2 = in_feature2.GetGeometryRef()
        area2 = geom2.GetArea()

    except Exception as ex:
        print ('No glint found', ex)
        SHP_DRIVER.DeleteDataSource(shp2)
        return None, None

    shp3 = shp2.replace('.shp', '_inter.shp')
    cmd = 'saga_cmd shapes_polygons "Intersect" -A "{}" -B "{}" ' \
          '-SPLIT false -RESULT "{}"'.format(
        shp1, shp2, shp3
    )
    call(cmd, shell=True)

    in_file3 = SHP_DRIVER.Open(shp3, 1)
    if in_file3 is None:
        return None, None
    in_layer3 = in_file3.GetLayer()

    in_feature3 = in_layer3.GetNextFeature()

    if in_feature3 is None:
        # It means the entire sun glint does
        # not fall over the next image. Thus,
        # set unintersect area to 0, and
        # Intersect area to be 1.
        print ('No intersection found')
        return 0, 1
    geom3 = in_feature3.GetGeometryRef()
    intersect_area = geom3.GetArea()
    # un-itersecting area  of the sun-glint
    unintersect_area = area2 - intersect_area
    os.remove(shp3.replace('.shp', '.mshp'))

    SHP_DRIVER.DeleteDataSource(shp3)
    return unintersect_area, intersect_area

def flatten_raster(input_raster, min_value, new_value, nodata):
    output_tif = input_raster.replace('.tif', '_flat.tif')
    cmd = 'gdal_calc -A {} --outfile={} --quiet --calc="{}*(A>{})" --NoDataValue={}'.format(
        input_raster, output_tif, new_value, min_value, nodata
    )
    call(cmd, shell=True)
    return output_tif

def raster_intersection(next_tif, glint_tif):
    temp_files = []
    # Check if inputs are valid before processing
    if glint_tif is None or next_tif is None:
        logger.error('[align_raster_for_glint] Invalid input files for raster intersection')
        return None, None
    if not isinstance(glint_tif, str) or not isinstance(next_tif, str):
        logger.error('[align_raster_for_glint] Input files must be strings')
        return None, None
    result = align_rasters([glint_tif, next_tif], '_aligned.tif')
    # print (result)
    if not result:
        logger.warning(f'[raster_intersection] No glint found: {result}')
        clean_temp_files(temp_files)
        return None, None
    glint_tif_large = glint_tif.replace('.tif', '_aligned.tif')
    next_tif_large = aligned_path(next_tif)
    temp_files.extend([glint_tif_large, next_tif_large])
    try:
        img1 = gdal_array.LoadFile(glint_tif_large)
        img2 = gdal_array.LoadFile(next_tif_large)
        img1[img1 > 0] = 1
        img2[img2 > 0] = 1

    except Exception as ex:
        print ('No intersection found')
        clean_temp_files(temp_files)
        return None, None
    try:
        img3 = (img1) + (img2)
    except Exception as ex:
        print (ex)
        clean_temp_files(temp_files)
        return None, None

    clean_temp_files(temp_files)
    glint_counter = Counter(img1.flatten())
    # print 'glint_counter ', glint_counter
    glint_count = glint_counter[1.0]
    intersection_counter = Counter(img3.flatten())
    # print 'intersection_counter ', intersection_counter
    intersection_count = intersection_counter[2.0] # the value will be 2 due to intersection 1 + 1
    unintersect_count = glint_count - intersection_count
    return unintersect_count, intersection_count


def raster_intersection2(next_tif, glint_tif, nodata=0):
    temp_files = []
    fl_glint = flatten_raster(glint_tif, 0, 1, nodata)
    fl_next_image = flatten_raster(next_tif, 0, 1, nodata)
    temp_files.extend([fl_glint, fl_next_image])
    ds1 = gdal.Open(fl_glint)
    ds2 = gdal.Open(fl_next_image)
    if ds1 is None:
        print ('The image: ', next_tif, ' is not valid')
        # os.remove(fl_glint)
        # os.remove(fl_next_image)
        return None, None

    if ds2 is None:
        print ('No glint found')
        # os.remove(fl_glint)
        # os.remove(fl_next_image)

        return None, None

    # IN ORDER TO CLIP BY EXTENT EVERY IMAGE
    gt1 = ds1.GetGeoTransform()
    gt2 = ds2.GetGeoTransform()
    if gt1[0] < gt2[0]:  # CONDITIONAL TO SELECT THE CORRECT ORIGIN
        gt3 = gt2[0]
    else:
        gt3 = gt1[0]
    if gt1[3] < gt2[3]:
        gt4 = gt1[3]
    else:
        gt4 = gt2[3]
    xOrigin = gt3
    yOrigin = gt4
    pixelWidth = gt1[1]
    # pixelHeight = gt1[5]
    #
    r1 = [gt1[0], gt1[3], gt1[0] + (gt1[1] * ds1.RasterXSize), gt1[3] + (gt1[5] * ds1.RasterYSize)]
    r2 = [gt2[0], gt2[3], gt2[0] + (gt2[1] * ds2.RasterXSize), gt2[3] + (gt2[5] * ds2.RasterYSize)]
    intersection = [max(r1[0], r2[0]), min(r1[1], r2[1]), min(r1[2], r2[2]), max(r1[3], r2[3])]
    common = [min(r1[0], r2[0]), max(r1[1], r2[1]), max(r1[2], r2[2]), min(r1[3], r2[3])]
    # #
    # xmin = intersection[0]
    # xmax = intersection[2]
    # ymin = intersection[3]
    # ymax = intersection[1]
    xmin = common[0]
    ymax = common[1]
    xmax = common[2]
    ymin = common[3]

    # align_rasters([fl_glint, fl_next_image], '_aligned.tif')
    # glint_tif_large = fl_glint.replace('.tif', '_aligned.tif')
    # next_tif_large = fl_next_image.replace('.tif', '_aligned.tif')
    # temp_files.extend([glint_tif_large, next_tif_large])

    # clip_raster_by_bbox(aligned_sss, wms_shp, '_clipped.tif')
    # clip_raster_by_bbox(aligned_sst, wms_shp, '_clipped.tif', )

    # Specify offset and rows and columns to read
    xoff = int((xmin - xOrigin) / pixelWidth)
    yoff = int((yOrigin - ymax) / pixelWidth)
    xcount = int((xmax - xmin) / pixelWidth) + 1
    ycount = int((ymax - ymin) / pixelWidth) + 1
    # Specify offset and rows and columns to read
    # xoff = int((xOrigin- xmax) / pixelWidth)
    # yoff = int((ymin- yOrigin ) / pixelWidth)
    # xcount = int((xmax - xmin) / pixelWidth) + 1
    # ycount = int((ymax - ymin) / pixelWidth) + 1

    # target_ds = gdal.GetDriverByName('MEM').Create('', xcount, ycount, 1, gdal.GDT_Byte)
    # target_ds.SetGeoTransform((xmin, pixelWidth, 0, ymax, 0, pixelHeight,))
    try:
        img1 = ds1.ReadAsArray(xoff, yoff, xcount, ycount)
        img2 = ds2.ReadAsArray(xoff, yoff, xcount, ycount)
        # glint_tif_large = glint_tif.replace('.tif', '_large.tif')
        # next_tif_large = next_tif.replace('.tif', '_large.tif')
        # cmd = 'gdalwarp -te {} {} {} {} {} {}'.format(
        #     xmin, ymin, xmax, ymax, glint_tif, glint_tif_large
        # )
        # call(cmd, shell=True)
        # cmd2 = 'gdalwarp -te {} {} {} {} {} {}'.format(
        #     xmin, ymin, xmax, ymax, next_tif, next_tif_large
        # )
        # call(cmd2, shell=True)

        # img1 = gdal_array.LoadFile(glint_tif_large)
        # img2 = gdal_array.LoadFile(next_tif_large)

        # if '28' in glint_tif:
        #     array_to_raster(img1, glint_tif, glint_tif_large, nodata)
        #     array_to_raster(img2, next_tif, next_tif_large, nodata)
    except Exception as ex:
        print ('No intersection found')
        # os.remove(fl_glint)
        # os.remove(fl_next_image)
        return None, None
    try:
        img3 = img1 + img2
    except Exception as ex:
        print (ex)
        clean_temp_files(temp_files)
        return None, None

    # glint_array = gdal_array.LoadFile(fl_glint)
    clean_temp_files(temp_files)
    glint_counter = Counter(img1.flatten())
    # print 'glint_counter ', glint_counter
    glint_count = glint_counter[1.0]
    intersection_counter = Counter(img3.flatten())
    # print 'intersection_counter ', intersection_counter
    intersection_count = intersection_counter[2.0] # the value will be 2 due to intersection 1 + 1
    unintersect_count = glint_count - intersection_count
    return unintersect_count, intersection_count

def calc_glint_overlap(current_glint, next_image, nodata):
    fl_glint = flatten_raster(current_glint, 0, 1, nodata)
    fl_next_image = flatten_raster(next_image, 0, 1, nodata)
    output_tif = fl_glint.replace('.tif', '_comb.tif')
    cmd = 'gdal_calc -A {} -B {} --outfile={} --calc="A+B" --NoDataValue={}'.format(
        fl_glint, fl_next_image, output_tif, nodata
    )
    call(cmd, shell=True)

    # Read raster data as numeric array from file
    raster_array = gdal_array.LoadFile(output_tif)

    # The 1st band
    band0 = raster_array[0]
    # Flatten the 2D array to 1D and count occurrences of each values
    # Then simple to get the stat for a pixel value in particular
    return (Counter(band0.flatten()))


def order_files2(input_tif, next_tif, nodata=-99999, params=None):
    """
    Order two files based on the side where sunglint is seen.
    :param input_tif: The first tif file path
    :type input_tif: String
    :param next_tif: The next tif file path
    :type next_tif: String
    :param nodata: The no data value to be used when changing 0
    :type nodata: Integer
    :return: List of order of the first and next tif file paths.
    :rtype: List
    """
    filename, ext = os.path.splitext(next_tif)
    # Only replace extension if it exists (non-empty), otherwise hyperspectral files
    # without extensions would cause corruption due to replace('', '.tif') behavior
    if ext:
        next_tif = next_tif.replace(ext, '.tif')
        input_tif = input_tif.replace(ext, '.tif')
    # For hyperspectral files without extension, keep the original path

    glint_tif = process_for_glint('>', input_tif, nodata, 'gl', params=params)
    
    # If glint processing failed, return None order
    if glint_tif is None:
        logger.error(f"[process_sun_glint] Failed to process glint for {input_tif}")
        return None, None
    
    unintersect_count, intersection_count = raster_intersection(next_tif, glint_tif)
    # unintersect_count, intersection_count = raster_intersection2(next_tif, glint_tif)
    # print unintersect_count, intersection_count
    if intersection_count is None:
        order = None, None
    # keep increasing order (next_tif last/on top) so the overlap is covered
    # by next_tif when most of input_tif's glint sits inside that overlap
    elif intersection_count > unintersect_count:
        order = [input_tif, next_tif]
    # most of input_tif's glint is outside the overlap (i.e. it's already
    # clean there), so let input_tif win the overlap instead
    else:
        order = [next_tif, input_tif]

    # Clean up temporary glint files
    glint_tif_metadata = glint_tif.replace('.tif', '.tif.aux.xml')
    temp_files = [glint_tif_metadata, glint_tif]
    clean_temp_files(temp_files)

    return order



def order_files(input_tif, next_tif, nodata=-99999):
    """
    Order two files based on the side where sunglint is seen.
    :param input_tif: The first tif file path
    :type input_tif: String
    :param next_tif: The next tif file path
    :type next_tif: String
    :param nodata: The no data value to be used when changing 0
    :type nodata: Integer
    :return: List of order of the first and next tif file paths.
    :rtype: List
    """
    filename, ext = os.path.splitext(next_tif)
    # Only replace extension if it exists (non-empty), otherwise hyperspectral files
    # without extensions would cause corruption due to replace('', '.tif') behavior
    if ext:
        next_tif = next_tif.replace(ext, '.tif')
        input_tif = input_tif.replace(ext, '.tif')
        tif_boundary = next_tif.replace(ext, '.shp')
    else:
        # For hyperspectral files without extension, add extension
        tif_boundary = next_tif + '.shp'
    if os.path.exists(tif_boundary):
        SHP_DRIVER.DeleteDataSource(tif_boundary)

    next_boundary = create_raster_polygon(next_tif, tif_boundary)
    glint_tif = process_for_glint('>', input_tif, nodata, 'gl')
    if glint_tif is None:
        return None, None
    # Handle files without extension
    if ext:
        glint_boundary = glint_tif.replace(ext, '.shp')
    else:
        glint_boundary = glint_tif + '.shp'
    glint_diss_boundary = glint_boundary.replace('.shp', '_diss.shp')

    merged_gl_boundary = create_raster_polygon(glint_tif, glint_boundary)

    cmd = 'saga_cmd shapes_polygons "Polygon Dissolve" -POLYGONS "{}" ' \
          '-BND_KEEP true -DISSOLVED "{}"'.format(
        glint_boundary, glint_diss_boundary
    )

    call(cmd, shell=True)

    unintersect_area, intersect_area = get_intersecting_geom_area(
        next_boundary, glint_diss_boundary
    )

    if intersect_area is None:
        order = None, None
    # keep increasing order (next_tif last/on top) so the overlap is covered
    # by next_tif when most of input_tif's glint sits inside that overlap
    elif intersect_area > unintersect_area:
        order = [input_tif, next_tif]
    # most of input_tif's glint is outside the overlap (i.e. it's already
    # clean there), so let input_tif win the overlap instead
    else:
        order = [next_tif, input_tif]

    glint_proc_temp = glint_diss_boundary.replace('.shp', '.mshp')
    glint_tif_metadata = glint_tif.replace('.tif', '.tif.aux.xml')
    temp_files = [glint_proc_temp, glint_tif_metadata, glint_boundary,
                  glint_diss_boundary, glint_tif,
                  merged_gl_boundary, next_boundary, tif_boundary]
    clean_temp_files(temp_files)

    return order


def clean_temp_files(temp_files):
    """
    Deletes list of temporary files.
    :param temp_files: List of temporary files.
    :type temp_files: List
    :return:
    :rtype:
    """
    for temp_file in temp_files:
        if temp_file is None:
            continue
        if not os.path.splitext(temp_file)[1]:
            logger.warning(f"[clean_temp_files] Refusing to delete extensionless file: {temp_file}")
            continue
        if temp_file.endswith('.shp'):
            if os.path.isfile(temp_file):
                SHP_DRIVER.DeleteDataSource(temp_file)
        else:
            if os.path.isfile(temp_file):
                os.remove(temp_file)


def sun_glint_correction(img, nodata=-9999):
    g_meta_data, glint_tif = process_for_glint('>', img, nodata, 'gl')
    n_meta_data, non_glint_tif = process_for_glint('<', img, nodata, 'non_gl')

    glint_factor = (float(g_meta_data['STATISTICS_MEAN']) - float(n_meta_data['STATISTICS_MEAN']))

    equation = 'A - {}'.format(glint_factor)
    glint_tif_corr = glint_tif.replace('.tif', '_corr.tif')
    cmd = 'gdal_calc -A "{}" --outfile="{}" --calc="{}" --NoDataValue={}'.format(
        glint_tif, glint_tif_corr, equation, nodata
    )

    call(cmd, shell=True)


def _glint_temp_path(img, operation='gl'):
    suffix = '_gl.tif' if operation == 'gl' else '_non_gl.tif'
    root, ext = os.path.splitext(img)
    if ext.lower() in ['.tif', '.tiff']:
        return root + suffix
    if img.endswith('_rf'):
        return img[:-3] + suffix
    return img + suffix


def process_for_glint(operator, img, nodata, operation='gl', params=None):
    """
    Get the glint area or non-glint area of a tif file and output it as tif file.
    :param operator: The operator > or < used to mark the range of data.
    :type operator: String
    :param img: The tif file path to be processed
    :type img:  String
    :param nodata: The output nodata value
    :type nodata: Integer
    :param operation: gl or non-gl that determines the file name. If operator is <, then use non-gl.
    :type operation: String
    :return: The final output file path of glint or non-glint
    :rtype: String
    """
    # print "proce for glint"
    glint_tif = _glint_temp_path(img, operation)

    raster = gdal.Open(img)
    if raster is None:
        return None
    band = raster.GetRasterBand(1)
    if params is not None:
        keep_percent = 100.0 - params.sunglint_percent
    else:
        keep_percent = 95.0

    # print (keep_percent, params.sunglint_percent)
    glint_min_value = np.percentile(band.ReadAsArray(), keep_percent)
    final_gl_tif = glint_tif.replace('_gl', '_fi_gl')
    # print ('Glint_min_value ', glint_min_value)  # , glint_min_value0
    if not os.path.isfile(final_gl_tif):
        cmd = 'gdal_calc -A "{}" --quiet --outfile="{}" --calc="A*(A{}{})" --NoDataValue=0'.format(
            img, glint_tif, operator, glint_min_value, nodata
        )
        call(cmd, shell=True)
        print ('Glint tiff {} {}'.format(glint_tif, os.path.isfile(glint_tif)))
        # project and set 0 to -9999 nodata value

        gdal_wrap = 'gdalwarp -q -srcnodata {} -dstnodata {} {} {}'.format(
            SOURCE_NODATA, nodata, glint_tif, final_gl_tif)

        call(gdal_wrap, shell=True)

    # if buffer:
    #     tif_boundary =  final_gl_tif.replace('.tif', '.shp')
    #     cmd = 'gdal_polygonize.py "{}" "{}" -8 -b 1 -f "ESRI Shapefile" None DN'.format(
    #         final_gl_tif, tif_boundary
    #     )
    #     call(cmd, shell=True)
    #     output = create_clip_polygon(tif_boundary, '_buffered.shp')
    #     print 'output', output
    if os.path.isfile(glint_tif):
        os.remove(glint_tif)  # remove temporary file
    return final_gl_tif


def prepare_files_from_layer():
    """
    Create dictionary of mosaic files with their respective
    bands by reading their file names.
    :return: Dictionary of list of tif files categorized by band number
    :rtype: Dictionary
    """
    from qgis.core import QgsProject

    layers = QgsProject.instance().layerTreeRoot().layerOrder()
    output_tifs = {'1': [], '2': [], '3': [], '4': [], '5': []}

    for lyr in layers:
        # if 'trimmed' in output_tifs['1']
        integ = re.findall(r'\d+', lyr.name().split('_')[-2])[0]
        cmd1 = 'gdal_translate -of GTiff -a_nodata {} "{}" "{}"'.format(
            SOURCE_NODATA, lyr.source(), lyr.source()
        )

        call(cmd1, shell=True)
        output_tifs[integ].append(lyr.source())
    return output_tifs


def prepare_output(output_tifs, band_id):
    """
    Prepare an output path of a mosaic using dictionary of files to be mosaic.
    They should be returns of prepare_files_from_layer()
    :param output_tifs: Dictionary of list of tif files categorized by band number
    :type output_tifs: Dictionary
    :return: A tuple containing the mosaic output path and the file name
    :rtype: Tuple
    """
    name = 'moz'
    # print output_tifs
    # print output_tifs
    output_path = os.path.dirname(output_tifs[band_id][0]).rstrip('/')
    output_path = os.path.dirname(output_path)
    names = []
    i = 0
    for pa in output_path.split('/'):
        if '2019' in pa or '2018' in pa:
            names.append(pa)
            i = 1 + i
        if i == 2:
            break

        name = '_'.join(names)

    return output_path, name


def mosaic_files(tiffs, output_path, output_name, band_number, params=None, is_hyperspectral=None):
    """
    Mosaic list of files.
    :param tiffs: The list of tif files.
    :type tiffs: List
    :param output_path: The output path
    :type output_path: String
    :param output_name: The output file name
    :type output_name: String
    :param band_number: The band number
    :type band_number: Integer
    :param is_hyperspectral: If the caller already knows these are hyperspectral
        files (e.g. mission-level mosaicking of flight-level *_v6.tif outputs,
        which no longer carry the _rf marker), pass it explicitly here instead
        of relying on the filename-based guess below - True always routes to
        the fast GDAL merge path rather than the SAGA path.
    :type is_hyperspectral: Boolean or None
    :return:
    :rtype:
    """
    logger.info(f"[mosaic_files] Called with {len(tiffs) if tiffs else 0} files, output={output_name}, band={band_number}")
    
    if len(tiffs) == 0:
        logger.warning(f"[mosaic_files] No files to mosaic")
        return
    
    name = output_name.replace('-', '_')
    moz_saga_path = os.path.join(output_path, '{}_{}_v6.sdat'.format(name, band_number))
    moz_tif_path = os.path.join(output_path, '{}_{}_v6.tif'.format(name, band_number))
    failed_text = os.path.join(output_path, 'failed_{}_{}.txt'.format(name, band_number))
    
    logger.debug(f"[mosaic_files] Output path: {moz_tif_path}")
    
    # Skip mosaicking if output already exists and overwrite is not enabled
    if os.path.isfile(moz_tif_path) and not (params is not None and params.overwrite):
        logger.info(f"[mosaic_files] Output already exists, skipping: {moz_tif_path}")
        if os.path.isfile(failed_text):
            os.remove(failed_text)
        return moz_tif_path
    
    # For single file, convert or copy depending on format
    if len(tiffs) == 1:
        if not os.path.isfile(tiffs[0]):
            logger.error(f"[mosaic_files] Source file does not exist: {tiffs[0]}")
            with open(failed_text, 'w') as file:
                file.write(tiffs[0])
            return None
        
        # Check if this is a hyperspectral ENVI file (needs conversion)
        is_envi_file = not tiffs[0].endswith('.tif') and not tiffs[0].endswith('.tiff')
        
        if is_envi_file:
            # Convert ENVI to GeoTIFF using GDAL
            logger.info(f"[mosaic_files] Single ENVI file - converting to GeoTIFF: {tiffs[0]}")
            try:
                from osgeo import gdal
                ds = gdal.Open(tiffs[0])
                if ds is None:
                    logger.error(f"[mosaic_files] Failed to open source with GDAL: {tiffs[0]}")
                    with open(failed_text, 'w') as file:
                        file.write(tiffs[0])
                    return None
                
                # Translate to GeoTIFF with compression
                translate_options = gdal.TranslateOptions(
                    format='GTiff',
                    creationOptions=['TILED=YES', 'COMPRESS=DEFLATE', 'BIGTIFF=IF_SAFER']
                )
                result = gdal.Translate(moz_tif_path, ds, options=translate_options)
                ds = None
                
                if result is None:
                    logger.error(f"[mosaic_files] GDAL Translate failed for: {tiffs[0]}")
                    with open(failed_text, 'w') as file:
                        file.write(tiffs[0])
                    return None
                
                result = None
                if os.path.isfile(failed_text):
                    os.remove(failed_text)
                logger.info(f"[mosaic_files] Successfully converted ENVI to GeoTIFF: {moz_tif_path}")
                return moz_tif_path
            except Exception as e:
                logger.error(f"[mosaic_files] Failed to convert ENVI file: {e}")
                with open(failed_text, 'w') as file:
                    file.write(tiffs[0])
                return None
        else:
            # Regular TIF file - just copy it
            logger.info(f"[mosaic_files] Single TIF file - copying directly: {tiffs[0]}")
            try:
                import shutil
                shutil.copyfile(tiffs[0], moz_tif_path)
                if os.path.isfile(failed_text):
                    os.remove(failed_text)
                logger.info(f"[mosaic_files] Successfully copied: {tiffs[0]} -> {moz_tif_path}")
                return moz_tif_path
            except Exception as e:
                logger.error(f"[mosaic_files] Failed to copy single file: {e}")
                with open(failed_text, 'w') as file:
                    file.write(tiffs[0])
                return None
    
    # Check if these are hyperspectral files: either raw ENVI format (no
    # .tif/.tiff extension) or a GeoTIFF still carrying the _rf (reflectance)
    # marker, possibly with further suffixes from later pipeline stages
    # (e.g. "Flight1_FL1_rf_bands.tif")
    if is_hyperspectral is None:
        first_name = os.path.basename(tiffs[0])
        is_hyperspectral = not first_name.lower().endswith(('.tif', '.tiff')) or has_rf_marker(strip_raster_ext(first_name))

    if is_hyperspectral:
        # Use GDAL merge for hyperspectral files (much faster than SAGA for 180-band data)
        logger.info(f"[mosaic_files] Using GDAL merge for {len(tiffs)} hyperspectral files")
        
        # Validate all files exist
        invalid_files = [f for f in tiffs if not os.path.isfile(f)]
        if invalid_files:
            logger.error(f"[mosaic_files] {len(invalid_files)} files do not exist")
            logger.error(f"[mosaic_files] Invalid files: {invalid_files[:5]}...")  # Show first 5
            with open(failed_text, 'w') as file:
                file.write(','.join(tiffs))
            return None
        
        # Create temp list file for gdal_merge.py
        temp_list = os.path.join(output_path, f'temp_merge_list_{name}_{band_number}.txt')
        with open(temp_list, 'w') as f:
            f.write('\n'.join(tiffs))

        # Detect the actual no-data value used by the source rasters instead of
        # assuming one. Orthorectified hyperspectral swaths fill the area outside
        # the sensor footprint with 0, and if -n doesn't match that fill value,
        # gdal_merge treats it as real data and paints it over valid pixels from
        # overlapping/underlying files, leaving holes in the mosaic.
        src_nodata = 0
        try:
            first_ds = gdal.Open(tiffs[0])
            if first_ds is not None:
                band_nodata = first_ds.GetRasterBand(1).GetNoDataValue()
                if band_nodata is not None:
                    src_nodata = band_nodata
                first_ds = None
        except Exception as e:
            logger.warning(f"[mosaic_files] Could not read source NoData value, defaulting to 0: {e}")
        logger.debug(f"[mosaic_files] Using NoData value {src_nodata} for gdal_merge")

        cmd = f'gdal_merge -o "{moz_tif_path}" -n {src_nodata} -a_nodata {src_nodata} --optfile "{temp_list}"'
        logger.info(f"[mosaic_files] Running command: {cmd}")
        result = call(cmd, shell=True)
        logger.info(f"[mosaic_files] GDAL merge result code: {result}")
        
        # Clean up temp file
        if os.path.isfile(temp_list):
            os.remove(temp_list)
        
        if os.path.isfile(moz_tif_path):
            logger.info(f"[mosaic_files] Successfully created mosaic: {moz_tif_path}")
            if os.path.isfile(failed_text):
                os.remove(failed_text)
            return moz_tif_path
        else:
            logger.error(f"[mosaic_files] Failed to mosaic hyperspectral files")
            logger.error(f"[mosaic_files] Files: {tiffs}")
            with open(failed_text, 'w') as file:
                file.write(','.join(tiffs))
            return None
    
    # For regular RGB/multispectral .tif files, use SAGA mosaicking
    # Convert files to SAGA format for mosaicking
    if tiffs[0].endswith('.tif'):
        tiffs = convert_tiffs_to_sdat(tiffs)
    elif not os.path.splitext(tiffs[0])[1]:
        # File has no extension - likely ENVI format hyperspectral file
        # Convert to SAGA format for mosaicking
        tiffs = convert_tiffs_to_sdat(tiffs)
        # print 'tiffs', tiffs
    tif_files = ';'.join(tiffs)
    # print 'tif_files', tif_files
    # except TypeError as ex:
    #     tif_files = ';'.join(tiffs[0])
    
    # TODO add if cell size from input, get cell size from file using gdal
    if not os.path.isfile(moz_saga_path):

        cmd = 'saga_cmd grid_tools "Mosaicking" -TARGET_DEFINITION 0 ' \
              '-GRIDS "{}" -NAME "Mosaic" ' \
              '-TYPE 8 -RESAMPLING {} -OVERLAP {} -BLEND_DIST {} -MATCH 0 ' \
              '-TARGET_USER_SIZE {} ' \
              '-TARGET_USER_FITS {} -TARGET_OUT_GRID ' \
              '"{}"'.format(
            tif_files, params.resampling_method, params.overlaping_area_val,
            params.blend_dist, params.cell_size, params.cell_size, params.fit,
            moz_saga_path

        )
        print (cmd)
        result = call(cmd, shell=True)
    # print ('output name ', output_name)

    if os.path.isfile(moz_saga_path):
        if not os.path.isfile(moz_tif_path):
            cmd1 = 'gdal_translate -of GTiff "{}" "{}" -a_nodata -99999'.format(
                moz_saga_path, moz_tif_path
            )
            call(cmd1, shell=True)
        if os.path.isfile(failed_text):
            os.remove(failed_text)
    if not os.path.isfile(moz_saga_path):

        print ('Failed to mosaic: ', tiffs)

        with open(failed_text, 'w') as file:
            file.write(','.join(tiffs))
        return None

    return moz_saga_path


def get_file_number(tif_file, position):
    """
    Gets the tif file number which could be band number or serial number.
    :param tif_file: The tif file path from which the band number is obtained.
    :type tif_file: String
    :param position: The position of the band number when split by underscore.
    :type position: Integer
    :return: The number extracted according to the position
    :rtype: String
    """
    try:
        integ = re.findall(r'\d+', os.path.basename(tif_file).split('_')[-1 * position])[0]
    # print integ
        return integ
    except Exception as ex:
        pass
        # print ('Skipping invalid tif file: ', tif_file)


def last_14chars(x):
    """
    Grab last 4 characters of the file name.
    :param x: part of the list item
    :type x: String
    :return: The part of the list item
    :rtype: String
    """
    return(x[-14:])

def order_path(processing_path, exclude=[], sub_dirs=[], limit=None, params=None):
    """
    Orders files in a path according to their sun glint location.
    :param processing_path: The path containing the tif files.
    :type processing_path: String
    :return: Dictionary of list of tif files categorized by band number
    and ordered to hide sun glint
    :rtype: Dictionary
    """
    default_output_tifs = {'1': [], '2': [], '3': [], '4': [], '5': []}
    proc_dir = None
    file_orders = []
    for sub_dir in sub_dirs:
        proc_dir = os.path.join(processing_path, sub_dir)
        if os.path.isdir(proc_dir):
            break
    # print 'Ordering: ', proc_dir
    output_tifs = {}
    for band_id in default_output_tifs.keys():
        order_text = os.path.join(processing_path, '{}.txt'.format(band_id))
        if not os.path.isfile(order_text):
            output_tifs[band_id] = []
        else:
            print ('Order already exists: ', order_text)
    if proc_dir is None:
        return file_orders
    if os.path.isdir(proc_dir):
        tif_files = sorted(glob(proc_dir + '/*.tif'), key=last_14chars)
        for tif_file in tif_files:
            band_number = str(get_file_number(tif_file, 2))

            if band_number is None:
                continue

            if band_number not in output_tifs.keys():
                continue

            if band_number in exclude:

                if band_number in output_tifs.keys():
                    del output_tifs[band_number]
                continue

            file_number = get_file_number(tif_file, 3)
            if file_number is None:
                continue
            if int(file_number) < 25:
                continue
            if len(output_tifs[band_number]) == limit:
                break

            output_tifs[band_number].append(tif_file)

    # print ("Ordering: ", output_tifs)
    file_order = order_list_of_files(output_tifs, params=params)
    # print file_order
    # file_orders.append(file_order)

    # print file_orders
    return file_order

def order_path_date(processing_path, exclude=[], input_name=None, output_name=None, limit=None, params=None):
    """
    Orders files in a path according to their sun glint location.
    :param processing_path: The path containing the tif files.
    :type processing_path: String
    :return: Dictionary of list of tif files categorized by band number
    and ordered to hide sun glint
    :rtype: Dictionary
    """
    default_output_tifs = {'1': [], '2': [], '3': [], '4': [], '5': []}
    proc_dir = None
    file_orders = []
    # for sub_dir in sub_dirs:
    #     proc_dir = os.path.join(processing_path, sub_dir)
    #     if os.path.isdir(proc_dir):
    #         break
    # print 'Ordering: ', proc_dir
    output_tifs = {}
    for band_id in default_output_tifs.keys():
        order_text = os.path.join(processing_path, '{}.txt'.format(band_id))
        if not os.path.isfile(order_text):
            output_tifs[band_id] = []
        else:
            print ('Order already exists: ', order_text)
    print ("output_tifs", output_tifs)
    for curr_path, curr_sub_dirs, files in os.walk(processing_path):
        print ('Pattern Tiff: ', curr_path + '/{}*.tif'.format(input_name))
        tif_files = sorted(glob(curr_path + '/{}*.tif'.format(input_name)), key=last_14chars)
        print ('Matching Tiff: ', tif_files)

        for tif_file in tif_files:

            band_number = str(get_file_number(tif_file, 2))
            # print 'Band ', band_number
            if band_number is None:
                continue
            # print output_tifs
            if band_number not in output_tifs.keys():
                continue

            if band_number in exclude:

                if band_number in output_tifs.keys():
                    del output_tifs[band_number]
                continue

            if len(output_tifs[band_number]) == limit:
                break

            output_tifs[band_number].append(tif_file)
    print ("Ordering: ", output_tifs)
    file_order = order_list_of_files(output_tifs, params=params)
    # print file_order
    print ("File Order: ", file_order)
    # file_orders.append(file_order)

    # print file_orders
    return file_order


def order_path_mission(processing_path, exclude=[], output_name=None, limit=None, params=None):
    """
    Orders files in a path according to their sun glint location.
    :param processing_path: The path containing the tif files.
    :type processing_path: String
    :return: Dictionary of list of tif files categorized by band number
    and ordered to hide sun glint
    :rtype: Dictionary
    """
    default_output_tifs = {'1': [], '2': [], '3': [], '4': [], '5': []}

    file_orders = []

    output_tifs = {}
    for band_id in default_output_tifs.keys():
        order_text = os.path.join(processing_path, '{}.txt'.format(band_id))
        if not os.path.isfile(order_text):
            output_tifs[band_id] = []
        else:
            print ('Order already exists: ', order_text)

    # for curr_path, curr_sub_dirs, files in os.walk(processing_path):
    tif_files = sorted(glob(processing_path + '*/{}*.tif'.format(output_name.replace('-', '_'))), key=last_14chars)
    
    # If no files found with mission name pattern, look for hyperspectral flight mosaics (*_v6.tif)
    if len(tif_files) == 0:
        # Check if params has output_folder - if so, look there for flight mosaics
        search_path = processing_path
        if params and hasattr(params, 'output_folder') and params.output_folder:
            # Import get_output_path from process_mosaic if available, or construct manually
            try:
                import os
                month_name = os.path.basename(processing_path.rstrip('/').rstrip('\\'))
                # Try to get mirrored output path
                try:
                    rel_path = os.path.relpath(processing_path, params.data_folder)
                    search_path = os.path.join(params.output_folder, rel_path)
                except (ValueError, AttributeError):
                    search_path = processing_path
            except:
                pass
        
        # Recursively find all *_v6.tif files in subdirectories
        tif_files = sorted(glob(os.path.join(search_path, '**', '*_v6.tif'), recursive=True), key=last_14chars)
        print(f'[order_path_mission] Found {len(tif_files)} hyperspectral flight mosaics in {search_path}')
    
    # print('GLOB', processing_path + '*/{}*.tif'.format(output_name)), tif_files
    # print 'Matching Tiff: ', tif_files

    for tif_file in tif_files:
        band_number = str(get_file_number(tif_file, 2))
        # print ('Band ', band_number, tif_file)
        if band_number is None:
            continue
        # print (output_tifs)
        if band_number not in output_tifs.keys():
            continue

        if band_number in exclude:

            if band_number in output_tifs.keys():
                del output_tifs[band_number]
            continue
        if limit is not None:
            if len(output_tifs[band_number]) == limit:
                break

        output_tifs[band_number].append(tif_file)
    # print ("Ordering: ", output_tifs)
    file_order = order_list_of_files(output_tifs, params=params)
    # print ('File_order: ', file_order)
    # file_orders.append(file_order)

    # print file_orders
    return file_order

def order_list_of_files(output_tiffs, params=None):
    global STOP_RUN
    all_files_count = sum([len(tf) for tf in output_tiffs.values()])
    counter = 0
    params.progress_dlg.setRange(0, all_files_count)
    params.progress_dlg.setLabelText('Ordering {} files'.format(all_files_count))

    file_order = OrderedDict()

    for band, tif_files in output_tiffs.items():

        files_count = len(tif_files)
        # No files for the band means it already
        # have orders so don't add again for ordering.
        if files_count == 0:
            continue
        if band not in file_order.keys():
            file_order[band] = []
        for i, tif_file in enumerate(tif_files):
            logger.warning(f'[mosaic_from_order_text] Processing stopped: {STOP_RUN}')
            if STOP_RUN:
                file_order.clear()
                break
            if (i + 1) < files_count:

                # print 'TIF FILES ', tif_file, tif_files[i + 1]
                # if order_version == 1:
                #     order = order_files(tif_file, tif_files[i + 1])
                # else:
                params.progress_dlg.setLabelText(
                    'Ordering {} and {}'.format(
                        os.path.basename(tif_file),
                        os.path.basename(tif_files[i + 1])
                    )
                )

                order = order_files2(tif_file, tif_files[i + 1], params=params)
                # print 'ORDER ', order
                # this means there is no sun glint. So get order from previous
                if None in order:
                    prev_orders = file_order[band][-2:]
                    if len(prev_orders) < 2:
                        order = [tif_file]
                    elif prev_orders[0] < prev_orders[1]:
                        order = [tif_file, tif_files[i + 1]]
                    else:
                        order = [tif_files[i + 1], tif_file]

                for tif in order:

                    if tif not in file_order[band]:
                        # whether it is above or below an index
                        order_index = order.index(tif)
                        if order_index == 0:  # it means the order is decreasing/desc order.
                            if len(file_order[band]) == 0:
                                # file_order[band].insert(len(file_order[band])-1, tif) # insert before the last item.
                                file_order[band].append(tif)
                            else:
                                if len(order) < 2:
                                    file_order[band].append(tif)
                                else:
                                    # print file_order[band], order
                                    if order[1] in file_order[band]:
                                        next_file_idx = file_order[band].index(order[1])

                                        file_order[band].insert(next_file_idx, tif)
                                    else:
                                        file_order[band].append(tif)
                        else:  # if order is 1
                            # it means the order is increasing/asc order.
                            file_order[band].append(tif)

            else:
                if tif_file not in file_order[band]:
                    file_order[band].append(tif_file)
            counter = counter + 1

            params.progress_dlg.setValue(counter)

    return file_order

def group_by(iterable, groups):
    """
    Groups a list into chunks as specified in the number of groups.
    :param iterable: The list to be grouped
    :type iterable: List
    :param groups: The group size in numbers
    :type groups: Integer
    :return: The grouped list in dictionary
    :rtype: DefaultDict
    """
    result = defaultdict(list)
    group = 0
    for item in iterable:
        result[group].append(item)
        if len(result[group]) == groups:
            group = group + 1
    return result

def stack_small_groups(group, band_id, params=None):
    new_group = defaultdict()
    gr = 0
    big_group = [ts for ts in group.values() if len(ts) > 1]
    small_group = [ts[0] for ts in group.values() if len(ts) < 2]
    if len(small_group) > 0:
        small_tif_files = defaultdict()
        small_tif_files[band_id] = sorted(small_group, key=last_14chars)

        small_ordered = order_list_of_files(small_tif_files, params=params)
        new_group[gr] = small_ordered[band_id]

    for i, tiffs in enumerate(big_group):
        new_group[gr] = tiffs
        gr = gr + 1

    return new_group


def group_by_continuity(iterable, type='', params=None):
    """
    Groups a list into chunks as specified in the number of groups.
    :param iterable: The dictionary to be grouped
    :type iterable: OrderedDict
    :return: The grouped list in dictionary
    :rtype: OrderedDict
    """
    new_group = defaultdict()

    gr = 0
    for key, list_item in iterable.items():
        # print 'LLLIST ITEM ', list_item
        group = defaultdict()
        try:
            if type == 'date':
                band_idx = 2
            else:
                band_idx = 3
            file_numbers = map(lambda item: int(get_file_number(item, band_idx)), list_item)
            print ('band_idx', file_numbers)
        except Exception as ex:
            print (ex, key, list_item)
            continue
        order = None
        e = enumerate(file_numbers)
        def en(tup):
            x, y = tup
            return (x, y)
        for j, (k, g) in enumerate(groupby(en(e), lambda i, x: x)):

            if j + 1 < len(file_numbers):

                if k > file_numbers[j + 1]:  # order changed to decreasing
                    if order == 1:
                        if gr not in group.keys():
                            group[gr] = []
                        group[gr].append(list_item[j])
                        gr = gr + 1
                        order = -1
                        continue
                    order = -1

                if k < file_numbers[j + 1]: # order changed to increasing
                    if order == -1:
                        if gr not in group.keys():
                            group[gr] = []
                        group[gr].append(list_item[j])
                        gr = gr + 1
                        order = 1
                        continue
                    order = 1

            if gr not in group.keys():
                group[gr] = []

            group[gr].append(list_item[j])
        print ('GROUP 0' ,group)
        group2 = stack_small_groups(group, key, params=params)
        new_group[key] = group2

    print ('Final group o', group2)
    return new_group


def group_mosaic_files(tiffs, output_path, name, band_id, group_mosaic=False, params=None):
    """
    Group files and mosaic them instead mosaicing large set of data at once.
    :param tiffs: The list of tif files to be mosaiced.
    :type tiffs: List
    :param output_path: The output folder of the file
    :type output_path: String
    :param name: The output file name
    :type name: String
    :param band_id: The ID of the band 1 - 5
    :type band_id: String
    :param groups: The number of groups to split the mosaiced files.
    :type groups: Integer
    :return: The final output mosaiced path that combines everything
    :rtype: String
    """
    moz_group = []
    moz_groups = OrderedDict()

    print ('TIF LIST1111 ', tiffs)
    if not group_mosaic:
        try:
            for gr_id, tiff_ls in tiffs.items():
                moz_path = mosaic_files(
                    tiff_ls, output_path, name+'_'+str(gr_id), band_id, params=params
                )
                # print 'moz_path', moz_path
                if moz_path is not None:
                    moz_group.append(moz_path.replace('.sdat', '.tif'))

        except Exception as ex:
            # for tiff_ls in tiffs:
            moz_path = mosaic_files(
                tiffs, output_path, name, band_id, params=params
            )
            # print 'moz_path', moz_path
            if moz_path is not None:
                moz_group.append(moz_path.replace('.sdat', '.tif'))

        moz_groups[band_id] = moz_group
    else:
        moz_groups[band_id] = tiffs
    # TODO consider avoiding further mosaic for aggregate types.
    if len(moz_groups) > 0 and group_mosaic:
        # print moz_groups
        order = order_list_of_files(moz_groups)
        # print 'ORDER  ', order
        for  ban_id, ord_tiffs in order.items():
            # print ord_tiffs
            moz_path = mosaic_files(
                ord_tiffs, output_path, name+'_final', ban_id
            )
            # print moz_path
        # return moz_path

def save_ungrouped_orders(path, sub_dirs=None, input_name=None, output_name=None, params=None):

    file_order = []

    if sub_dirs is not None:
        file_order = order_path(path, sub_dirs=sub_dirs, params=params)
    elif output_name is not None:
        if len(output_name) == 10: # daily
            file_order = order_path_date(path, input_name=input_name, output_name=output_name, params=params)
        else: # mission
            file_order = order_path_mission(path, output_name=output_name, params=params)
    else:
        # Try hyperspectral detection when sub_dirs is None
        logger.info(f"[order_path_flight_hyper] Trying hyperspectral detection for: {path}")
        file_order = order_hyperspectral_folder(path, params=params)
        if file_order and len(file_order) > 0:
            logger.info(f"[order_path_flight_hyper] Hyperspectral files detected: {sum(len(v) for v in file_order.values())} files")
        else:
            logger.warning(f"[order_path_flight_hyper] No hyperspectral files detected in: {path}")
            
    # If no existing orders found use the file orders generated
    # for file_order in file_orders:
    for idx, tiffs in file_order.items():
        if len(tiffs) == 0:
            continue
        # output_path, name = prepare_output(file_order, idx)

        order_text = os.path.join(path, '{}.txt'.format(idx))
        logger.info(f"[order_path_flight_hyper] Writing orders to: {order_text}")
        with open(order_text, 'w') as file:
            file.write(','.join(tiffs))
    
    return True

def mosaic_from_order_text(curr_path, output_prefix='gr_', type='', params=None):
    import os
    import glob
    order_texts = OrderedDict()
    
    # Find all .txt order files in the folder
    order_files = glob.glob(os.path.join(curr_path, '*.txt'))
    
    if len(order_files) > 0:
        # Use all found .txt files
        for order_file in order_files:
            basename = os.path.basename(order_file)
            # Extract FL number or band ID from filename (e.g., "1.txt" -> "1", "FL3.txt" -> "FL3")
            fl_id = basename.replace('.txt', '')
            if os.path.isfile(order_file):
                with open(order_file, 'r') as file:
                    txt_tiffs = file.read().replace('\n', '')
                    if txt_tiffs.strip():  # Only add if not empty
                        order_texts[fl_id] = txt_tiffs.split(',')
    else:
        # Fallback to old behavior for backwards compatibility
        for i in range(1, 6):  # for each band id
            order_text = os.path.join(curr_path, '{}.txt'.format(i))
            if os.path.isfile(order_text):
                with open(order_text, 'r') as file:
                    txt_tiffs = file.read().replace('\n', '')
                    order_texts[str(i)] = txt_tiffs.split(',')

    print ('order_texts', order_texts)
    if type == 'flight':
        groups = group_by_continuity(order_texts, type=type, params=params)  # group files by their order
        group_mosaic = True
    else:
        groups = order_texts
        group_mosaic = False
    print ("Groups ", groups)
    output_path = curr_path

    # for i in range(1, 6):  # for each band id
    for  gr_id, gr_tiffs in groups.items():
        # print gr_tiffs
        group_mosaic_files(
            gr_tiffs, output_path, output_prefix, gr_id, group_mosaic=group_mosaic, params=params
        )


def mosaic_by_flight(params):
    """
    Mosaic all files in a path. It mosaic all images in a flight
    and aggregate them into a single images for each day.
    :param path: The path for a specific day in a mission
    :type path: String
    :return:
    :rtype:
    """

    for curr_path, curr_sub_dirs, files in os.walk(params.data_folder):

        sub_dirs = params.flight_folders.split(',')
        sub_dirs = [d.strip() for d in sub_dirs]
        intersect_dirs = list(set(curr_sub_dirs).intersection(sub_dirs))

        if len(intersect_dirs) > 0:
            print ('Started ordering {}'.format(curr_path))
            params.progress.emit('Started ordering {}'.format(curr_path))
            save_ungrouped_orders(curr_path, sub_dirs=intersect_dirs, params=params)
            params.progress.emit('Finished ordering {}'.format(curr_path))

    for curr_path, curr_sub_dirs, files in os.walk(params.data_folder):
        sub_dirs = params.flight_folders.split(',')
        sub_dirs = [d.strip() for d in sub_dirs]
        intersect_dirs = list(set(curr_sub_dirs).intersection(sub_dirs))
        if len(intersect_dirs) > 0:
            curr_path = curr_path.rstrip('/')
            curr_path = curr_path.rstrip('\\')
            paths = curr_path.split('/')
            name = str('_'.join(paths[-2:]))
            # TODO Make sure find a way to add index on aggregates - final moz
            params.progress.emit('Started mosaicking {}'.format(curr_path))
            mosaic_from_order_text(curr_path, output_prefix=name, type='flight', params=params)
            params.progress.emit('Finished mosaicking {}'.format(curr_path))
    return True

def is_date(string, length, fuzzy=False):
    """
    Checks if a string is date or not.
    :param string: String to check for date.
    :type string: String
    :param fuzzy: Ignore unknown tokens in string if True.
    :type fuzzy: Boolean
    :return: True if string is date or False if not.
    :rtype: Boolean
    """
    try:
        if len(string) != length:
            return False
        parse(string, fuzzy=fuzzy)
        # print parse(string, fuzzy=fuzzy),string
        return True

    except ValueError:
        return False



def mosaic_by_date(params):
    """
    Mosaic all files in a path. It mosaic all images in a flight
    and aggregate them into a single images for each day.
    :param path: The path for a specific day in a mission
    :type path: String
    :return:
    :rtype:
    """
    for curr_path, curr_sub_dirs, files in os.walk(params.data_folder):

        curr_path = curr_path.rstrip('/')
        curr_path = curr_path.rstrip('\\')
        if is_date(os.path.basename(curr_path), 10):
            date_str = os.path.basename(curr_path)
            # print date_str
            save_ungrouped_orders(curr_path, input_name=None, output_name=date_str)
    for curr_path, sub_dirs, files in os.walk(params.data_folder):
        curr_path = curr_path.rstrip('/')
        curr_path = curr_path.rstrip('\\')
        folder = os.path.basename(curr_path)
        if is_date(folder, 10):
            # TODO find a way to avoid sub-group. Directly order and mozaic into date from flight mozaic
            mosaic_from_order_text(curr_path, output_prefix=folder, type='date', params=params)

    return True

def  mosaic_by_mission(path, name='yyyy-mm'):
    """
    Mosaic all files in a path. It mosaic all images in a flight
    and aggregate them into a single images for each day.
    :param path: The path for a specific day in a mission
    :type path: String
    :return:
    :rtype:
    """
    for curr_path, curr_sub_dirs, files in os.walk(path):

        curr_path = curr_path.rstrip('/')
        curr_path = curr_path.rstrip('\\')
        folder = os.path.basename(curr_path)

        print ([d for d in curr_sub_dirs if is_date(d, 10)])
        # if len([d for d in curr_sub_dirs if is_date(d, 10)]) > 0:

            # for sub_dir in curr_sub_dirs:
        if is_date(folder, 7):
                # print 'OUTPUT ', sub_dir
            save_ungrouped_orders(path, output_name=folder)
    for curr_path, sub_dirs, files in os.walk(path):
        curr_path = curr_path.rstrip('/')
        curr_path = curr_path.rstrip('\\')
        folder = os.path.basename(curr_path)
        if is_date(folder, 7):
            mosaic_from_order_text(curr_path, output_prefix=folder, type='mission')


def process_raster_path(path):
    """
    Process raster by projecting it and removing black frame it.
    :param path: The path containing folders and sub folders of raster files.
    :type path: String
    :return:
    :rtype:
    """
    for gcp_path, sub_dirs, files in os.walk(path):
        if gcp_path.endswith('gcp'):
            clip_output_path = gcp_path.replace('gcp', 'clip')
            proj_output_path = gcp_path.replace('gcp', 'proj')

            process_raster(
                gcp_path, proj_output_path, clip_output_path, overwrite=False
            )

def convert_tiffs_to_sdat(tiffs):
    # for gcp_path, sub_dirs, files in os.walk(path):
    tiffs2 = []
    for tif_path in tiffs:

        # print check_output(['python', 'check_integrity.py', tif_path])
        # Handle both .tif files and files without extensions (ENVI format)
        if tif_path.endswith('.tif'):
            saga_path = tif_path.replace('.tif', '.sdat')
        else:
            # File has no extension - append .sdat
            saga_path = tif_path + '.sdat'

        if os.path.isfile(saga_path):
            tiffs2.append(saga_path)
            print ('SDat found ', saga_path)
            # result = 1
        else:
            cmd = 'saga_cmd io_gdal 1 -GRIDS "{}" -FILE "{}" -FORMAT 43'.format(
                tif_path, saga_path
            )

            result = call(cmd, shell=True)
        # if result < 1:
            final_saga_path = saga_path.replace('_.sdat', '.sdat')
            cmd2 = 'gdal_translate -of SAGA "{}" "{}" -a_nodata -9999'.format(
                saga_path, final_saga_path
            )
            call(cmd2, shell=True)

            if result > 0:
                logger.error(f'[convert_tiffs_to_sdat] FAILED TO CREATE FILE: {saga_path}')
            else:
                logger.info(f'[convert_tiffs_to_sdat] File converted to SDAT: {saga_path}')
                tiffs2.append(final_saga_path)
        # print result, tif_path
        # os.remove(saga_path)
    return tiffs2

# save_ungrouped_orders('/mnt/13aa104a-192c-43e5-95af-68aba6ac57a9/test_data/000')
def test_erranious_files(path, include=[], exclude=[]):
    error_files = glob(path + '/failed*.txt')
    output_path = path
    for error_file in error_files:
        file_name = os.path.basename(error_file)
        if len(include) > 0:
            if file_name not in include:
                continue
        if file_name in exclude:
            continue

        file_names = file_name.split('_')
        band_id = file_names[2].split('.')[0]
        gr_id = file_names[1]
        with open(error_file, 'r') as file:
            txt_tiffs = file.read().replace('\n', '')

            tiffs = txt_tiffs.split(',')
            # check_rasters(tiffs)


def mosaic_failed_path(path, include=[], exclude=[]):
    # for i in range(1, 6):  # for each band id
    error_files = glob(path+'/failed*.txt')
    output_path = path
    for error_file in error_files:
        file_name = os.path.basename(error_file)
        if len(include) > 0:
            if file_name not in include:
                continue
        if file_name in exclude:
            continue

        file_names = file_name.split('_')

        band_id = file_names[2].split('.')[0]
        gr_id = file_names[1]

        with open(error_file, 'r') as file:
            txt_tiffs = file.read().replace('\n', '')

            # group_mosaic_files(txt_tiffs.split(','), output_path, name, idx)
            tiffs = txt_tiffs.split(',')
            group = defaultdict()
            group[band_id] = tiffs

            if gr_id == '':

                group_mosaic_files(
                    group, output_path, 'gr_', band_id, group_mosaic=True
                )
            else:
                group_mosaic_files(
                    group, output_path, 'gr_', band_id
                )


def detect_and_order_hyperspectral_flights(root_path, min_size_gb=0.01, params=None):
    """
    Enhanced function to automatically detect hyperspectral flight folders and order files
    :param root_path: Root directory containing hyperspectral data
    :type root_path: String
    :param min_size_gb: Minimum file size in GB to consider as hyperspectral
    :type min_size_gb: Float
    :param params: Processing parameters
    :type params: Object
    :return: Dictionary of detected flights with ordered files
    :rtype: OrderedDict
    """
    logger.info(f"[detect_hyperspectral_structure] Detecting hyperspectral structure in: {root_path}")
    
    flight_folders = find_flight_folders(root_path)
    detected_flights = OrderedDict()
    
    for folder_name, folder_info in flight_folders.items():
        folder_path = folder_info['path']
        
        # Get hyperspectral files in this folder
        hsi_files = get_hyperspectral_files_in_folder(folder_path, min_size_gb)
        
        if len(hsi_files) > 0:
            detected_flights[folder_name] = {
                'info': folder_info,
                'files': hsi_files,
                'count': len(hsi_files),
                'pattern': folder_info.get('pattern_type', 'unknown')
            }
            
            logger.info(f"[detect_hyperspectral_structure] Flight: {folder_name}")
            logger.info(f"[detect_hyperspectral_structure]   Type: {folder_info.get('pattern_type', 'unknown')}")
            logger.info(f"[detect_hyperspectral_structure]   Files: {len(hsi_files)}")
            logger.info(f"[detect_hyperspectral_structure]   Path: {folder_path}")
    
    return detected_flights


def order_hyperspectral_folder(folder_path, min_size_gb=0.01, params=None):
    """
    Order hyperspectral files in a folder for mosaicking.
    All files in a single flight folder (including FlightPath sub-folders)
    are combined into ONE group and ordered together by sun glint.
    
    :param folder_path: Path to flight folder
    :type folder_path: String
    :param min_size_gb: Minimum file size in GB
    :type min_size_gb: Float
    :param params: Processing parameters
    :type params: Object
    :return: OrderedDict with a single group containing all ordered files
    :rtype: OrderedDict
    """
    # Get files directly in the flight folder
    files_grouped = get_files_for_processing(folder_path, min_size_gb)
    
    # Also collect files from FlightPath sub-folders
    flightpath_files_grouped = OrderedDict()
    for item in os.listdir(folder_path):
        item_path = os.path.join(folder_path, item)
        if os.path.isdir(item_path) and re.match(r'^FlightPath\d+$', item):
            fp_grouped = get_files_for_processing(item_path, min_size_gb)
            for fl_number, files in fp_grouped.items():
                if fl_number not in flightpath_files_grouped:
                    flightpath_files_grouped[fl_number] = []
                flightpath_files_grouped[fl_number].extend(files)
            logger.info(f"[order_path_flight_hyper] Collected {sum(len(v) for v in fp_grouped.values())} files from {item}")
    
    # Merge direct files and FlightPath files
    all_grouped = OrderedDict()
    for fl_number, files in files_grouped.items():
        if fl_number not in all_grouped:
            all_grouped[fl_number] = []
        all_grouped[fl_number].extend(files)
    for fl_number, files in flightpath_files_grouped.items():
        if fl_number not in all_grouped:
            all_grouped[fl_number] = []
        all_grouped[fl_number].extend(files)
    
    if not all_grouped:
        logger.warning(f"[order_path_flight_hyper] No hyperspectral files found in {folder_path}")
        return OrderedDict()
    
    # Combine ALL files from all FL groups into a single list
    all_files = []
    for fl_number, files in all_grouped.items():
        logger.info(f"[order_path_flight_hyper] Adding FL{fl_number}: {len(files)} files to combined group")
        all_files.extend(files)
    
    logger.info(f"[order_path_flight_hyper] Combined {len(all_files)} files from {len(all_grouped)} FL group(s) into single order group")
    
    ordered_files = OrderedDict()
    
    if len(all_files) > 1 and params is not None:
        # Order all files together to minimize sun glint
        ordered = order_list_of_files_hyperspectral(all_files, '1', params)
        ordered_files['1'] = ordered
    else:
        ordered_files['1'] = all_files
    
    return ordered_files


def _hyper_vrt_path(tif_file):
    """VRT path that align_rasters creates next to a raster."""
    if tif_file.endswith('.tif'):
        return tif_file.replace('.tif', '.vrt')
    return '{}.vrt'.format(tif_file)


def _read_band1(path):
    ds = gdal.Open(path)
    if ds is None:
        return None
    arr = ds.GetRasterBand(1).ReadAsArray()
    ds = None
    return arr


def raster_intersection_hyperspectral(cur_tif, next_tif, curr_glint_tif, next_glint_tif):
    """
    Count the glint pixels of both flight lines inside their shared overlap
    (same comparison as raster_intersection2 in process_mosaic.py, band 1 only).
    :return: (curr_glint_count, next_glint_count), or (None, None) on failure
    """
    inputs = [cur_tif, next_tif, curr_glint_tif, next_glint_tif]
    if any(p is None for p in inputs):
        return None, None
    vrts = [_hyper_vrt_path(p) for p in inputs]
    aligned = [aligned_path(p) for p in inputs]
    # align_rasters reuses an existing .vrt, so remove any left from an earlier
    # pair; all four rasters are then aligned to cur_tif for this pair
    clean_temp_files(vrts + aligned)
    try:
        if not align_rasters(inputs, '_aligned.tif'):
            return None, None
        cur, nxt, cur_gl, nxt_gl = [_read_band1(p) for p in aligned]
        if any(a is None for a in (cur, nxt, cur_gl, nxt_gl)):
            return None, None
        cur_in = np.isfinite(cur) & (cur > 0)          # footprint of the current line
        nxt_in = np.isfinite(nxt) & (nxt > 0)          # footprint of the next line
        cur_g = np.isfinite(cur_gl) & (cur_gl > 0)     # glint of the current line
        nxt_g = np.isfinite(nxt_gl) & (nxt_gl > 0)     # glint of the next line
        curr_glint_count = int((cur_g & nxt_in).sum())  # current glint inside the overlap
        next_glint_count = int((nxt_g & cur_in).sum())  # next glint inside the overlap
        return curr_glint_count, next_glint_count
    except Exception as ex:
        logger.error(f'[raster_intersection_hyperspectral] {ex}')
        return None, None
    finally:
        clean_temp_files(aligned + vrts)


def order_files_hyperspectral(input_tif, next_tif, nodata=-99999, params=None):
    """
    Order two overlapping flight lines by the glint each has inside their shared
    overlap. The line with less glint there is placed last (on top).
    :return: [bottom, top], or (None, None) when the comparison failed
    """
    curr_glint_tif = process_for_glint('>', input_tif, nodata, 'gl', params=params)
    next_glint_tif = process_for_glint('>', next_tif, nodata, 'gl', params=params)
    try:
        curr_glint_count, next_glint_count = raster_intersection_hyperspectral(
            input_tif, next_tif, curr_glint_tif, next_glint_tif
        )
    finally:
        temp_files = []
        for glint_tif in (curr_glint_tif, next_glint_tif):
            if glint_tif is not None:
                temp_files.extend([glint_tif, glint_tif.replace('.tif', '.tif.aux.xml')])
        clean_temp_files(temp_files)

    logger.info(f'[order_files_hyperspectral] glint in overlap: '
                f'{os.path.basename(input_tif)}={curr_glint_count}, '
                f'{os.path.basename(next_tif)}={next_glint_count}')
    if curr_glint_count is None or next_glint_count is None:
        return None, None
    if curr_glint_count > next_glint_count:
        return [input_tif, next_tif]      # current is glintier -> next on top
    return [next_tif, input_tif]          # next is glintier (or equal) -> current on top


def order_list_of_files_hyperspectral(files, fl_number, params=None):
    """
    Order hyperspectral flight lines to minimize sun glint in the overlaps.
    Lines are compared along the flight path (FL1 vs FL2, then FL2 vs FL3, ...).
    For each pair, the line with less glint inside their shared overlap is
    placed directly above the other.
    :param files: List of file paths in flight-path order
    :type files: List
    :param fl_number: Flight line number
    :type fl_number: String
    :param params: Processing parameters
    :type params: Object
    :return: Ordered list of files (first = bottom, last = top)
    :rtype: List
    """
    if len(files) <= 1:
        return files

    ordered = [files[0]]
    for k in range(1, len(files)):
        prev_file = files[k - 1]
        next_file = files[k]
        if params is None:
            ordered.append(next_file)
            continue
        order = order_files_hyperspectral(prev_file, next_file, params=params)
        i = ordered.index(prev_file)
        if order and None not in order and order[0] == next_file:
            ordered.insert(i, next_file)        # prev has less glint -> next directly below prev
        else:
            ordered.insert(i + 1, next_file)    # next has less glint (or no result) -> directly above prev

    return ordered


def save_hyperspectral_orders(root_path, min_size_gb=0.01, params=None):
    """
    Detect all hyperspectral flights and save ordering information
    :param root_path: Root directory
    :type root_path: String
    :param min_size_gb: Minimum file size in GB
    :type min_size_gb: Float
    :param params: Processing parameters
    :type params: Object
    :return: Number of flights processed
    :rtype: Integer
    """
    detected_flights = detect_and_order_hyperspectral_flights(root_path, min_size_gb, params)
    
    flights_processed = 0
    
    for folder_name, flight_data in detected_flights.items():
        folder_path = flight_data['info']['path']
        
        logger.info(f"[order_path_flight_hyper] Ordering flight: {folder_name}")
        
        ordered_files = order_hyperspectral_folder(folder_path, min_size_gb, params)
        
        # Save orders to text files
        for fl_number, files in ordered_files.items():
            if len(files) > 0:
                order_text = os.path.join(folder_path, f'FL{fl_number}_order.txt')
                
                logger.info(f"[order_path_flight_hyper]   Saving order: FL{fl_number} ({len(files)} files)")
                
                with open(order_text, 'w') as f:
                    f.write(','.join(files))
        
        flights_processed += 1
    
    logger.info(f"[order_path_flight_hyper] Processed {flights_processed} flights")
    return flights_processed


def get_hyperspectral_summary(root_path, min_size_gb=0.01):
    """
    Get a summary of all hyperspectral data in a directory
    :param root_path: Root directory
    :type root_path: String
    :param min_size_gb: Minimum file size in GB
    :type min_size_gb: Float
    :return: Summary dictionary
    :rtype: Dict
    """
    analysis = analyze_hyperspectral_structure(root_path, min_size_gb)
    
    summary = {
        'total_files': analysis['summary']['total_files'],
        'total_size_gb': analysis['summary']['total_size_gb'],
        'total_flights': analysis['summary']['total_flight_folders'],
        'files_by_pattern': {},
        'flights': []
    }
    
    # Summarize by pattern
    for pattern_name, files in analysis['files_by_pattern'].items():
        if files:
            summary['files_by_pattern'][pattern_name] = {
                'count': len(files),
                'size_gb': round(sum(f['size_gb'] for f in files), 2)
            }
    
    # List flights
    for folder_name, folder_info in analysis['flight_folders'].items():
        flight_files = analysis['folder_file_mapping'].get(folder_name, [])
        summary['flights'].append({
            'name': folder_name,
            'type': folder_info.get('pattern_type', 'unknown'),
            'file_count': len(flight_files),
            'path': folder_info['path']
        })
    
    return summary



