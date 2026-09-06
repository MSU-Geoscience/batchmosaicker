import os
from glob import glob
from subprocess import call
from shutil import move
SOURCE_NODATA = '0'
DESTINATION_NODATA = '0'
CLIP_THICKNESS = -0.3
## Requirements
# If run on Windows, some cmd call might need to
# be adjusted if the command line tools are not added in path variable.
# Python 2.7.x
# gdal command line 2.3.3 or later
# ogr command line 2.3.3 or later
# saga_cmd command line 2.3.1 or later


import ogr

SHP_DRIVER = ogr.GetDriverByName("ESRI Shapefile")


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
    output_tif = os.path.join(proj_output_path, os.path.basename(input_tif))

    if os.path.isfile(output_tif):

        if overwrite:
            os.remove(output_tif)
        else:
            return output_tif

    project = 'gdalwarp -srcnodata {} -dstnodata {} -overwrite "{}" "{}"'.format(
        SOURCE_NODATA, DESTINATION_NODATA, input_tif, output_tif
    )
    call(project, shell=True)
    return output_tif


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
        simple = geom.Buffer(CLIP_THICKNESS)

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
    gdal_wrap = 'gdalwarp -srcnodata {} -dstnodata {} -overwrite -crop_to_cutline -cutline {} {} {}'.format(
        SOURCE_NODATA, DESTINATION_NODATA, clip_boundary, input_tif, output_tif
    )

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
    cmd = 'gdal_polygonize.py "{}" "{}" -8 -b 1 -f "ESRI Shapefile" None DN'.format(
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
    # if output exists, skip processing
    if os.path.isfile(output_tif):
        if overwrite:
            os.remove(output_tif)
        else:
            return output_tif

    clip_raster(input_tif, output_tif)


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


def clip_raster_path(input_path, clip_output_path, overwrite=True):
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

    if not os.path.isdir(clip_output_path):
        os.makedirs(clip_output_path)

    tifs = glob(input_path + '/*.tif')

    for input_tif in tifs:
        remove_black_frame(input_tif, clip_output_path, overwrite=overwrite)


def process_raster_path(path):
    """
    Process raster by projecting it and removing black frame it.
    :param path: The path containing folders and sub folders of raster files.
    :type path: String
    :return:
    :rtype:
    """
    for gcp_path, sub_dirs, files in os.walk(path):
        # print (gcp_path)

        original_path = gcp_path
        if gcp_path.endswith('gcp'):
            clip_output_path = gcp_path.replace('gcp', 'clip')
            proj_output_path = gcp_path.replace('gcp', 'proj')

            process_raster(
                gcp_path, proj_output_path, clip_output_path, overwrite=True
            )
        if gcp_path.endswith('gcp'):
            continue

        if len(files) > 0:

            if files[0].endswith('gcp.tif'):

                gcp_path = os.path.join(gcp_path, 'gcp')
                if not os.path.isdir(gcp_path):
                    os.mkdir(gcp_path)

                for f in files:
                    curr_path = os.path.join(original_path, f)
                    gcp_file_path = os.path.join(gcp_path, f)
                    move(curr_path, gcp_file_path)
                clip_output_path = gcp_path.replace('gcp', 'clip')
                proj_output_path = gcp_path.replace('gcp', 'proj')
                process_raster(
                    gcp_path, proj_output_path, clip_output_path, overwrite=True
                )


def process_nodata(path):
    """
    Process raster by projecting it and removing black frame it.
    :param path: The path containing folders and sub folders of raster files.
    :type path: String
    :return:
    :rtype:
    """
    for dir_path, sub_dirs, files in os.walk(path):

        if dir_path.endswith('clip'):
            clip_output_path = dir_path.replace('clip', 'clip2')
            os.makedirs(clip_output_path)
            for tif in glob(dir_path+'/*gcp.tif'):
                print (tif)
                project_raster(
                    tif, clip_output_path, True
                )

def process_clip(path):
    """
    Process raster by projecting it and removing black frame it.
    :param path: The path containing folders and sub folders of raster files.
    :type path: String
    :return:
    :rtype:
    """
    for dir_path, sub_dirs, files in os.walk(path):

        if dir_path.endswith('proj'):
            clip_output_path = dir_path.replace('proj', 'clip')
            if not os.path.isdir(clip_output_path):
                os.makedirs(clip_output_path)

            for tif in glob(dir_path+'/*gcp.tif'):
                # print (tif)
                remove_black_frame(tif, clip_output_path, True)

# process_nodata('/media/geodev/Data2/Micasense_Updated_Imagery/moz/2019-06/2019-06-15/Flight_Plan_12/')
# Usage example
# process_raster_path('/media/geodev/Data2/Micasense_Updated_Imagery/moz/')
# It will create proj and clip path.
# The clip path is the one that contains the final files.

# process_clip('/media/geodev/Data2/test_data2/2018-06')

# remove_black_frame('/media/geodev/Data2/test_data2/2018-06/2018-06-20/Flight1/000/proj/IMG_0100_5_gcp.tif', '/home/geodev/Desktop', True)
def organize_flight_tif(path):
    """
    Process raster by projecting it and removing black frame it.
    :param path: The path containing folders and sub folders of raster files.
    :type path: String
    :return:
    :rtype:
    """
    for dir_path, sub_dirs, files in os.walk(path):

        if os.path.basename(dir_path) == 'clip':
            continue
        gcp_files = glob(dir_path + '/*_v6.tif') #'/*_gcp.tif'
        if len(gcp_files) > 0:
            flight_folder = os.path.join(dir_path, 'clip')
            if not os.path.isdir(flight_folder):
                os.mkdir(flight_folder)
            for tif in files:
                source_file_path = os.path.join(dir_path, tif)
                if tif.endswith('_gcp.tif'): #_gcp.tif
                    destination_tif_path = os.path.join(flight_folder, tif)
                    os.rename(source_file_path, destination_tif_path)
                else:
                    os.remove(source_file_path)


# process_raster_path('/media/geodev/Data3/2018-05')
organize_flight_tif('/media/geodev/Data3/MBRACE_Micasense_Mosaic/2021-07')