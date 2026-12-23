# -*- coding: utf-8 -*-
"""
/***************************************************************************
 Batch Mosaicker
                                 A QGIS plugin
 Batch Importer
                             -------------------
        begin                : 2017-03-18
        copyright            : (C) 2017 by Wondimagegn Tesfaye Beshah
        email                : wondim81@gmail.com
 ***************************************************************************/
/***************************************************************************
 *                                                                         *
 *   This program is free software; you can redistribute it and/or modify  *
 *   it under the terms of the GNU General Public License as published by  *
 *   the Free Software Foundation; either version 3 of the License, or     *
 *   (at your option) any later version.                                   *
 *                                                                         *
 ***************************************************************************/
"""
import glob
import os, random

from qgis.PyQt.QtCore import QObject, QVariant, pyqtSignal

from qgis.PyQt.QtWidgets import QApplication, QLabel, QProgressDialog
import shutil
import re
from collections import OrderedDict, defaultdict, Counter
from glob import glob
from subprocess import call, check_output, Popen, PIPE
from dateutil.parser import parse
from shutil import copy2
from itertools import groupby
from osgeo import gdal, gdal_array, ogr, osr
import numpy as np
import os
from ..uas.pixel_calculator import align_rasters, aligned_path
from ..uas.uas_utils import order_hyperspectral_folder, mosaic_files as mosaic_files_hyper
from ..uas.mosaic_logger import get_logger
from ..uas.raw_converter import convert_raw_data
from ..uas.hyperspectral_detector import has_rf_marker, strip_raster_ext, get_hyperspectral_files_in_folder

logger = get_logger()

SOURCE_NODATA = '0'
DESTINATION_NODATA = '0'
STOP_RUN = False

SHP_DRIVER = ogr.GetDriverByName("ESRI Shapefile")


def _safe_remove(path):
    if path and os.path.isfile(path):
        os.remove(path)


def _build_ordered_vrt(vrt_path, tif_paths, nodata, params=None):
    logger.debug(f"[_build_ordered_vrt] Building VRT: {vrt_path} from {len(tif_paths)} files")
    if os.path.isfile(vrt_path):
        os.remove(vrt_path)

    x_res = None
    y_res = None
    if params is not None and not params.cell_size_from_input and params.cell_size:
        x_res = float(params.cell_size)
        y_res = float(params.cell_size)

    vrt_options = gdal.BuildVRTOptions(
        srcNodata=nodata,
        VRTNodata=nodata,
        resolution='user' if x_res and y_res else 'average',
        xRes=x_res,
        yRes=y_res,
        separate=False
    )
    logger.debug(f"[_build_ordered_vrt] Calling gdal.BuildVRT with nodata={nodata}")
    vrt_ds = gdal.BuildVRT(vrt_path, tif_paths, options=vrt_options)
    if vrt_ds is None:
        logger.error(f"[_build_ordered_vrt] gdal.BuildVRT returned None for {vrt_path}")
        return None
    vrt_ds.FlushCache()
    vrt_ds = None
    logger.info(f"[_build_ordered_vrt] Successfully created VRT: {vrt_path}")
    return vrt_path


def _materialize_vrt_to_tif(vrt_path, output_tif, nodata, params=None):
    logger.debug(f"[_materialize_vrt_to_tif] Converting VRT to TIF: {output_tif}")
    if os.path.isfile(output_tif):
        os.remove(output_tif)

    resampling_map = {
        '0': gdal.GRA_NearestNeighbour,
        '1': gdal.GRA_Bilinear,
        '2': gdal.GRA_Cubic,
        '3': gdal.GRA_CubicSpline
    }

    resampling = gdal.GRA_NearestNeighbour
    if params is not None:
        resampling = resampling_map.get(str(params.resampling_method), gdal.GRA_NearestNeighbour)

    creation_options = ['TILED=YES', 'COMPRESS=DEFLATE', 'BIGTIFF=IF_SAFER']
    warp_options = gdal.WarpOptions(
        format='GTiff',
        srcNodata=nodata,
        dstNodata=nodata,
        resampleAlg=resampling,
        multithread=True,
        creationOptions=creation_options
    )

    logger.debug(f"[_materialize_vrt_to_tif] Calling gdal.Warp from {vrt_path}")
    ds = gdal.Warp(output_tif, vrt_path, options=warp_options)
    if ds is None:
        logger.error(f"[_materialize_vrt_to_tif] gdal.Warp returned None for {output_tif}")
        return None
    ds.FlushCache()
    ds = None
    logger.info(f"[_materialize_vrt_to_tif] Successfully created TIF: {output_tif}")
    return output_tif


VALID_GPX_FILES = []
INVALID_GPX_FILES = []
ID_NUMBER = 0
TAKE_OFF_COUNT = 30
TAKE_OFF_COUNT_TOP = 10
FEATURE_TYPES = OrderedDict([
    ('tracks', 'Track'), ('waypoints', 'Waypoint'), ('routes', 'Routes')
])

GPX_FIELDS = OrderedDict([
    ('ele', 'elevation'), ('name', 'name'), ('cmt', 'comment'),
    ('desc', 'description'), ('url', 'url'), ('urlname', 'url_name'),
    ('sym', 'symbol'), ('src', 'source'), ('type', 'type'),
    ('time', 'capture_time'), ('feature_type', 'feature_type'),
    ('file_name', 'file_name')
])


class ParamStore(QObject):
    """
    Stores parameters and required fields of Batch GPX Importer. It servers
    both the Import Initializer class Process Combine and GPXToFeature.
    """
    progress = pyqtSignal(str)

    def __init__(self, widget=None):
        """
        Initializes the parameter properties.
        """
        if widget is not None:
            self.iface = widget.iface
            QObject.__init__(self, widget.iface.mainWindow())
        else:
            QObject.__init__(self, None)
        self.widget = widget

        self.data_folder = None
        self.output_folder = None
        self.mission = None
        self.date = None
        self.flight = None
        self.cleanup_internal_files = None
        self.not_cleanup_internal_files = None
        self.flight_folders = None
        self.sunglint_percent = 5.0
        self.overlapping_areas_fit_none = False
        self.blend_dist = 1
        self.cell_size = 0.111078
        self.cell_size_from_input = True
        self.overwrite = True
        self.overwrite_order = False
        self.remove_raw = False
        self.resampling_method = 0
        self.overlapping_area_val = 0

        self.mission_map = False
        self.date_map = False
        self.flight_map = False

        self.fit = None  # TODO use the radio for fit None and fit reg to determine this val
        self.counter = 0

        # self.progress_dlg = None
        self.excluded_fields = []
        nearest_str = QApplication.translate('ParamStore', 'Nearest Neighbor')
        bilinear_str = QApplication.translate('ParamStore', 'Bilinear Interpolation')
        bicubic_str = QApplication.translate('ParamStore', 'Bicubic Spline Interpolation')
        bspline_str = QApplication.translate('ParamStore', 'B-Spline Interpolation')

        self.resampling_methods = OrderedDict([
            ('0', nearest_str),
            ('1', bilinear_str),
            ('2', bicubic_str),
            ('3', bspline_str)
        ])

        first_str = QApplication.translate('ParamStore', 'First')
        last_str = QApplication.translate('ParamStore', 'Last')
        minimum_str = QApplication.translate('ParamStore', 'Minimum')
        maximum_str = QApplication.translate('ParamStore', 'Maximum')
        mean_str = QApplication.translate('ParamStore', 'Mean')
        blend_str = QApplication.translate('ParamStore', 'Blend Boundary')
        feathering_str = QApplication.translate('ParamStore', 'Feathering')

        self.overlapping_areas = OrderedDict([
            ('0', first_str),
            ('1', last_str),
            ('2', minimum_str),
            ('3', maximum_str),
            ('4', mean_str),
            ('5', blend_str),
            ('6', feathering_str)
        ])

    def set_required(self):
        """
        Sets a required fields of the parameters.
        """
        self.required = {
            QApplication.translate(
                'ParamStore', 'Data folder'
            ): self.data_folder
            # QApplication.translate(
            #     'ParamStore', 'Flight folder names'
            # ): self.flight_folders
        }


class ProcessMosaic(QObject):
    """
    Scans through the gpx files and initialize the GpxToFeature tool to import
    to create the features and finally combine the features as a single layer.
    """
    # progress = pyqtSignal(str)

    def __init__(self, parent):
        """
        Initializes the ProcessMosaic
        :param parent: The parent of QObject
        :type parent: QWidget
        """
        QObject.__init__(self, parent)
        self._parent = parent
        # self.widget = widget
        # self.init_progress_dialog()
        # self.progress.emit('Preparing...')
        self.layer_fields = None
        self.param = None
        self.stopped = False
        global ID_NUMBER
        ID_NUMBER = 0

        # global STOP_RUN
        # STOP_RUN = False
        self.number_of_gpx_files = 0

    def on_update_progress(self, text):
        """
        A slot raised used to update the progress by emitting progress message.
        :param text: The progress message.
        :type text: String
        """
        QApplication.processEvents()
        self._parent.progress_text_edit.append(text)

    def init_progress_dialog(self):
        """
        Initializes the progress dialog.
        """
        # self.progress_dlg = QProgressDialog(self._parent)
        # self.progress_dlg.resize(340, self.progress_dlg.height())
        # title = QApplication.translate('ProcessMosaic', 'Mosaicking...')
        # self.progress_dlg.setWindowTitle(title)
        label = QLabel()
        label.setWordWrap(True)
        label.setMinimumHeight(17)
        # self.progress_dlg.setMinimumWidth(500)
        # self.progress_dlg.setMaximumWidth(500)
        # self.progress_dlg.setLabel(label)
        # self.progress_dlg.setValue(0)
        #
        # self.progress_dlg.open()
        # self.progress.emit('Preparing...')

    def on_stop_mosaicking(self):
        """
        A slot raised to stops the importing process. This happens when the
        progress dialog cancel button is clicked.
        """
        global STOP_RUN
        self.stopped = True
        STOP_RUN = True
        if self.param is not None:
            self.param.progress.emit('The mosaicking is stopped by the user!')
            try:
                self.param.progress.disconnect(self.on_update_progress)
            except Exception as ex:
                print (ex)
        self._parent.reject()
        # print('Stop triggered ', STOP_RUN)

    def run(self, param):
        global STOP_RUN
        # param.progress = self.progress
        # param.progress_dlg = self.progress_dlg
        self.param = param
        self.param.progress.connect(self.on_update_progress)
        flight_complete = True
        date_complete = True
        mission_complete = True

        # self.progress_dlg.canceled.connect(self.on_stop_mosaicking)

        # self.progress.connect(self.on_update_progress)


        # Hyperspectral mode: convert raw data first, then work on the TIFFs.
        if not param.flight_folders.strip():
            try:
                convert_raw_data(
                    param.data_folder, param.output_folder,
                    remove_raw=param.remove_raw,
                    progress=param.progress.emit,
                    should_stop=lambda: STOP_RUN
                )
            except Exception as ex:
                logger.error(f'[process_mosaic] Raw data conversion failed: {ex}')
                param.progress.emit(f'Conversion to GeoTIFF failed, mosaicking not started: {ex}')
                return
            if STOP_RUN:
                STOP_RUN = False
                return

        if param.flight:
            # print (1, "Mosaicking by Flight started!")
            param.progress.emit("Mosaicking by flight started!")
            flight_complete = mosaic_by_flight(param)
            param.progress.emit("Mosaicking by flight finished!")

            # print(11, "Mosaicking by flight ended!")
        logger.info(f'[process_mosaic] flight_complete={flight_complete}, date={param.date}, STOP_RUN={STOP_RUN}')
        if param.date and flight_complete and not STOP_RUN:
            # print(2, "Mosaicking by date started!")
            param.progress.emit("Mosaicking by date started!")
            date_complete = mosaic_by_date(param)
            param.progress.emit("Mosaicking by date finished!")
            # print(22, "Mosaicking by date ended!")
        logger.info(f'[process_mosaic] date_complete={date_complete}, mission={param.mission}, STOP_RUN={STOP_RUN}')
        if param.mission and date_complete and not STOP_RUN:
            # print(3, "Mosaicking by mission started!")
            param.progress.emit("Mosaicking by mission started!")
            mosaic_by_mission(param)
            # print(33, "Mosaicking by mission ended!")
            param.progress.emit("Mosaicking by mission finished!")
        # self.blockSignals(True)
        # # self.progress_dlg.close()
        # self.blockSignals(False)
        if not STOP_RUN:
            param.progress.emit('Successfully completed mosaicking!')

        STOP_RUN = False

    def post_mosaic(self, date_paths):
        for path in date_paths:
            final_files = glob.glob(path + '/*final*')
            for final_f in final_files:
                p = os.path.dirname(final_f)
                final_p = os.path.dirname(p.rstrip('/').rstrip('\\'))
                # print("Copying to ", final_p)
                copy2(final_f, final_p)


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
        simple = geom.Buffer(-0.20881329)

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
    raster = gdal.Open(input_tif)
    # print ('METADATA ', raster.GetMetadata())

    # Delete original tif_boundary
    clip_boundary = create_clip_polygon(merged_boundary)
    # clip the tif file with buffer polygon
    gdal_wrap = 'gdalwarp -srcnodata {} -dstnodata -9999 ' \
                '-overwrite -crop_to_cutline  -cutline {} {} {}'.format(
        SOURCE_NODATA, clip_boundary, input_tif, output_tif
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
    in_file1 = SHP_DRIVER.Open(shp1, 0)
    in_file2 = SHP_DRIVER.Open(shp2, 0)
    if in_file1 is None or in_file2 is None:
        return None, None

    try:
        layer1 = in_file1.GetLayer()
        layer2 = in_file2.GetLayer()
        feat1 = layer1.GetNextFeature()
        feat2 = layer2.GetNextFeature()
        if feat1 is None or feat2 is None:
            return None, None

        geom1 = feat1.GetGeometryRef()
        geom2 = feat2.GetGeometryRef()
        if geom1 is None or geom2 is None:
            return None, None

        area2 = geom2.GetArea()
        inter = geom1.Intersection(geom2)
        if inter is None or inter.IsEmpty():
            return 0, 1

        intersect_area = inter.GetArea()
        unintersect_area = max(area2 - intersect_area, 0)
        return unintersect_area, intersect_area
    except Exception:
        return None, None
    finally:
        in_file1 = None
        in_file2 = None



def flatten_raster(input_raster, min_value, new_value, nodata):
    output_tif = input_raster.replace('.tif', '_flat.tif')
    cmd = 'gdal_calc -A {} --outfile={} --quiet --calc="{}*(A>{})" --NoDataValue={}'.format(
        input_raster, output_tif, new_value, min_value, nodata
    )
    call(cmd, shell=True)
    return output_tif


def raster_intersection(next_tif, glint_tif):
    temp_files = []
    # print('Align raster ', glint_tif)
    result = align_rasters([glint_tif, next_tif], '_aligned.tif')
    # print ('Align raster results', result)
    if not result:
        # print('No glint found', result)
        clean_temp_files(temp_files)
        return None, None
    glint_tif_large = glint_tif.replace('.tif', '_aligned.tif')
    next_tif_large = aligned_path(next_tif)
    temp_files.extend([glint_tif_large, next_tif_large])
    try:
        img1 = gdal_array.LoadFile(glint_tif_large)
        img2 = gdal_array.LoadFile(next_tif_large)
        img1[img1 > 0] = 1 # make all values nonenodata to be 1
        img2[img2 > 0] = 1  # make all values nonenodata to be 1

    except Exception as ex:
        # print('No intersection found')
        clean_temp_files(temp_files)
        return None, None

    try:
        img3 = (img1) + (img2) # add the two rasters glint and next_tif to find intersection 1 means no intersection and 2.0 means intersection
    except Exception as ex:
        # print(ex)
        clean_temp_files(temp_files)
        return None, None

    clean_temp_files(temp_files)
    glint_counter = Counter(img1.flatten())
    # print 'glint_counter ', glint_counter
    glint_count = glint_counter[1.0]
    print (glint_count)
    intersection_counter = Counter(img3.flatten())
    print ('intersection_counter ', intersection_counter)
    intersection_count = intersection_counter[2.0]  # the value will be 2 due to intersection 1 + 1
    # print (intersection_count)
    unintersect_count = glint_count - intersection_count
    return unintersect_count, intersection_count


def raster_intersection2(cur_tif, next_tif, curr_glint_tif, next_glint_tif):
    temp_files = []
    # print('Align raster ', glint_tif)
    result = align_rasters([cur_tif, next_tif, curr_glint_tif, next_glint_tif], '_aligned.tif')
    # print ('Align raster results', result)
    if not result:
        # print('No glint found', result)
        clean_temp_files(temp_files)
        print ('No result')
        return None, None
    curr_glint_tif_large = curr_glint_tif.replace('.tif', '_aligned.tif')
    next_tif_large = aligned_path(next_tif)
    curr_tif_large = aligned_path(cur_tif)
    next_glint_tif_large = next_glint_tif.replace('.tif', '_aligned.tif')
    temp_files.extend([curr_tif_large, curr_glint_tif_large, next_tif_large, next_glint_tif_large])
    try:

        curr_gl = gdal_array.LoadFile(curr_glint_tif_large)
        curr = gdal_array.LoadFile(curr_tif_large)
        next_gl = gdal_array.LoadFile(next_glint_tif_large)
        next = gdal_array.LoadFile(next_tif_large)
        curr_gl[curr_gl > 0] = 1 # make all values nonenodata to be 1
        curr[curr > 0] = 1  # make all values nonenodata to be 1
        next_gl[next_gl > 0] = 1  # make all values nonenodata to be 1
        next[next > 0] = 1  # make all values nonenodata to be 1
    except Exception as ex:
        # print('No intersection found')
        clean_temp_files(temp_files)
        return None, None

    try:
        # add the two rasters curr_glint and next_tif to find intersection 1 means no intersection and 2.0 means intersection
        curr_gl_int = (curr_gl) + (next)
        # add the two rasters next_glint and curr_tif to find intersection 1 means no intersection and 2.0 means intersection
        next_gl_int = (next_gl) + (curr)
    except Exception as ex:
        # print(ex)
        clean_temp_files(temp_files)
        return None, None

    clean_temp_files(temp_files)
    curr_glint_counter = Counter(curr_gl_int.flatten())
    next_glint_counter = Counter(next_gl_int.flatten())
    # print 'glint_counter ', glint_counter
    # glint_count = glint_counter[1.0]
    # print (curr_glint_counter)
    # print (next_glint_counter)
    if 2.0 in curr_glint_counter.keys():
        curr_glint_count = curr_glint_counter[2.0]
    else:
        curr_glint_count = 0
    if 2.0 in next_glint_counter.keys():
        next_glint_count = next_glint_counter[2.0]
    else:
        next_glint_count = 0
    # print (curr_glint_count, next_glint_count)
    return curr_glint_count, next_glint_count
    # intersection_counter = Counter(img3.flatten())
    # print ('intersection_counter ', intersection_counter)
    # intersection_count = intersection_counter[2.0]  # the value will be 2 due to intersection 1 + 1
    # print (intersection_count)
    # unintersect_count = glint_count - intersection_count
    # return unintersect_count, intersection_count

#
# def raster_intersection2(next_tif, glint_tif, nodata=0):
#     temp_files = []
#     fl_glint = flatten_raster(glint_tif, 0, 1, nodata)
#     fl_next_image = flatten_raster(next_tif, 0, 1, nodata)
#     temp_files.extend([fl_glint, fl_next_image])
#     ds1 = gdal.Open(fl_glint)
#     ds2 = gdal.Open(fl_next_image)
#     if ds1 is None:
#         # print('The image: ', next_tif, ' is not valid')
#         # os.remove(fl_glint)
#         # os.remove(fl_next_image)
#         return None, None
#
#     if ds2 is None:
#         # print('No glint found')
#         # os.remove(fl_glint)
#         # os.remove(fl_next_image)
#
#         return None, None
#
#     # IN ORDER TO CLIP BY EXTENT EVERY IMAGE
#     gt1 = ds1.GetGeoTransform()
#     gt2 = ds2.GetGeoTransform()
#     if gt1[0] < gt2[0]:  # CONDITIONAL TO SELECT THE CORRECT ORIGIN
#         gt3 = gt2[0]
#     else:
#         gt3 = gt1[0]
#     if gt1[3] < gt2[3]:
#         gt4 = gt1[3]
#     else:
#         gt4 = gt2[3]
#     xOrigin = gt3
#     yOrigin = gt4
#     pixelWidth = gt1[1]
#     # pixelHeight = gt1[5]
#     #
#     r1 = [gt1[0], gt1[3], gt1[0] + (gt1[1] * ds1.RasterXSize), gt1[3] + (gt1[5] * ds1.RasterYSize)]
#     r2 = [gt2[0], gt2[3], gt2[0] + (gt2[1] * ds2.RasterXSize), gt2[3] + (gt2[5] * ds2.RasterYSize)]
#     intersection = [max(r1[0], r2[0]), min(r1[1], r2[1]), min(r1[2], r2[2]), max(r1[3], r2[3])]
#     common = [min(r1[0], r2[0]), max(r1[1], r2[1]), max(r1[2], r2[2]), min(r1[3], r2[3])]
#     # #
#     # xmin = intersection[0]
#     # xmax = intersection[2]
#     # ymin = intersection[3]
#     # ymax = intersection[1]
#     xmin = common[0]
#     ymax = common[1]
#     xmax = common[2]
#     ymin = common[3]
#
#     # align_rasters([fl_glint, fl_next_image], '_aligned.tif')
#     # glint_tif_large = fl_glint.replace('.tif', '_aligned.tif')
#     # next_tif_large = fl_next_image.replace('.tif', '_aligned.tif')
#     # temp_files.extend([glint_tif_large, next_tif_large])
#
#     # clip_raster_by_bbox(aligned_sss, wms_shp, '_clipped.tif')
#     # clip_raster_by_bbox(aligned_sst, wms_shp, '_clipped.tif', )
#
#     # Specify offset and rows and columns to read
#     xoff = int((xmin - xOrigin) / pixelWidth)
#     yoff = int((yOrigin - ymax) / pixelWidth)
#     xcount = int((xmax - xmin) / pixelWidth) + 1
#     ycount = int((ymax - ymin) / pixelWidth) + 1
#     # Specify offset and rows and columns to read
#     # xoff = int((xOrigin- xmax) / pixelWidth)
#     # yoff = int((ymin- yOrigin ) / pixelWidth)
#     # xcount = int((xmax - xmin) / pixelWidth) + 1
#     # ycount = int((ymax - ymin) / pixelWidth) + 1
#
#     # target_ds = gdal.GetDriverByName('MEM').Create('', xcount, ycount, 1, gdal.GDT_Byte)
#     # target_ds.SetGeoTransform((xmin, pixelWidth, 0, ymax, 0, pixelHeight,))
#     try:
#         img1 = ds1.ReadAsArray(xoff, yoff, xcount, ycount)
#         img2 = ds2.ReadAsArray(xoff, yoff, xcount, ycount)
#         # glint_tif_large = glint_tif.replace('.tif', '_large.tif')
#         # next_tif_large = next_tif.replace('.tif', '_large.tif')
#         # cmd = 'gdalwarp -te {} {} {} {} {} {}'.format(
#         #     xmin, ymin, xmax, ymax, glint_tif, glint_tif_large
#         # )
#         # call(cmd, shell=True)
#         # cmd2 = 'gdalwarp -te {} {} {} {} {} {}'.format(
#         #     xmin, ymin, xmax, ymax, next_tif, next_tif_large
#         # )
#         # call(cmd2, shell=True)
#
#         # img1 = gdal_array.LoadFile(glint_tif_large)
#         # img2 = gdal_array.LoadFile(next_tif_large)
#
#         # if '28' in glint_tif:
#         #     array_to_raster(img1, glint_tif, glint_tif_large, nodata)
#         #     array_to_raster(img2, next_tif, next_tif_large, nodata)
#     except Exception as ex:
#         # print('No intersection found')
#         # os.remove(fl_glint)
#         # os.remove(fl_next_image)
#         return None, None
#     try:
#         img3 = img1 + img2
#     except Exception as ex:
#         # print(ex)
#         clean_temp_files(temp_files)
#         return None, None
#
#     # glint_array = gdal_array.LoadFile(fl_glint)
#     clean_temp_files(temp_files)
#     glint_counter = Counter(img1.flatten())
#     # print 'glint_counter ', glint_counter
#     glint_count = glint_counter[1.0]
#     intersection_counter = Counter(img3.flatten())
#     # print 'intersection_counter ', intersection_counter
#     intersection_count = intersection_counter[2.0]  # the value will be 2 due to intersection 1 + 1
#     unintersect_count = glint_count - intersection_count
#     return unintersect_count, intersection_count
#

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


def order_files2(input_tif, next_tif, params=None):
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
    # print('Input tif ', input_tif, next_tif)
    filename, ext = os.path.splitext(next_tif)
    if ext.endswith('sdat'):
        next_tif = next_tif.replace(ext, '.tif')
        input_tif = input_tif.replace(ext, '.tif')
    raster = gdal.Open(input_tif)
    if raster is None:
        return None
    band = raster.GetRasterBand(1)
    if band.GetNoDataValue() is None:
        nodata = 0
    else:
        nodata = band.GetNoDataValue()

    curr_glint_tif = process_for_glint(
        '>', input_tif, nodata, 'gl', params=params
    )
    next_glint_tif = process_for_glint(
        '>', next_tif, nodata, 'gl', params=params
    )

    # unintersect_count, intersection_count = raster_intersection(
    #     next_tif, glint_tif
    # )
    curr_glint_count, next_glint_count = raster_intersection2(
        input_tif, next_tif, curr_glint_tif, next_glint_tif
    )
    print ('Current next glint', curr_glint_count, next_glint_count)
    # unintersect_count, intersection_count = raster_intersection2(next_tif, glint_tif)
    # print('Unintersect_count Intersection  ', unintersect_count, intersection_count)
    if next_glint_count is None:
        order = None, None
    # input_tif is glintier -> put next_tif last so it wins the overlap
    elif curr_glint_count > next_glint_count:
        order = [input_tif, next_tif]
    # next_tif is glintier (or equal) -> put input_tif last so it wins instead
    else:
        order = [next_tif, input_tif]
    temp_files = [curr_glint_tif, next_glint_tif]
    if curr_glint_tif is not None:
        curr_glint_tif_metadata = curr_glint_tif.replace('.tif', '.tif.aux.xml')
        temp_files.append(curr_glint_tif_metadata)
    if next_glint_tif is not None:
        next_glint_tif_metadata = next_glint_tif.replace('.tif', '.tif.aux.xml')
        temp_files.append(next_glint_tif_metadata)
    clean_temp_files(temp_files)

    return order


# def order_files(input_tif, next_tif, nodata=-99999):
#     """
#     Order two files based on the side where sunglint is seen.
#     :param input_tif: The first tif file path
#     :type input_tif: String
#     :param next_tif: The next tif file path
#     :type next_tif: String
#     :param nodata: The no data value to be used when changing 0
#     :type nodata: Integer
#     :return: List of order of the first and next tif file paths.
#     :rtype: List
#     """
#     filename, ext = os.path.splitext(next_tif)
#     next_tif = next_tif.replace(ext, '.tif')
#     input_tif = input_tif.replace(ext, '.tif')
#     tif_boundary = next_tif.replace(ext, '.shp')
#     if os.path.exists(tif_boundary):
#         SHP_DRIVER.DeleteDataSource(tif_boundary)
#
#     next_boundary = create_raster_polygon(next_tif, tif_boundary)
#     glint_tif = process_for_glint('>', input_tif, nodata, 'gl')
#     if glint_tif is None:
#         return None, None
#     glint_boundary = glint_tif.replace(ext, '.shp')
#     glint_diss_boundary = glint_boundary.replace('.shp', '_diss.shp')
#
#     merged_gl_boundary = create_raster_polygon(glint_tif, glint_boundary)
#
#     cmd = 'saga_cmd shapes_polygons "Polygon Dissolve" -POLYGONS "{}" ' \
#           '-BND_KEEP true -DISSOLVED "{}"'.format(
#         glint_boundary, glint_diss_boundary
#     )
#
#     call(cmd, shell=True)
#
#     unintersect_area, intersect_area = get_intersecting_geom_area(
#         next_boundary, glint_diss_boundary
#     )
#
#     if intersect_area is None:
#         order = None, None
#     # keep increasing order (next_tif last/on top) so the overlap is covered
#     # by next_tif when most of input_tif's glint sits inside that overlap
#     elif intersect_area > unintersect_area:
#         order = [input_tif, next_tif]
#     # most of input_tif's glint is outside the overlap (i.e. it's already
#     # clean there), so let input_tif win the overlap instead
#     else:
#         order = [next_tif, input_tif]
#
#     glint_proc_temp = glint_diss_boundary.replace('.shp', '.mshp')
#     glint_tif_metadata = glint_tif.replace('.tif', '.tif.aux.xml')
#     temp_files = [glint_proc_temp, glint_tif_metadata, glint_boundary,
#                   glint_diss_boundary, glint_tif,
#                   merged_gl_boundary, next_boundary, tif_boundary]
#     clean_temp_files(temp_files)
#
#     return order

def delete_saga_files(sdat_path):
    """
    Deletes known SAGA sidecar files if they exist.
    Safe to call on GeoTIFF paths as a no-op.
    """
    if not sdat_path:
        return

    base, ext = os.path.splitext(sdat_path)
    if ext.lower() == '.sdat':
        for suffix in ['.sdat', '.sgrd', '.prj', '.mgrd', '.sg-info']:
            _safe_remove(base + suffix)

        for extra in glob(base + '.*'):
            if extra.endswith(('.aux.xml', '.xml')):
                _safe_remove(extra)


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
    # print ('Raster ! ', raster)
    if raster is None:
        return None
    band = raster.GetRasterBand(1)

    # if band.GetNoDataValue() is None:
    #     nodata = 0
    # else:
    #     nodata = band.GetNoDataValue()
    #

    if params is not None:
        keep_percent = 100.0 - params.sunglint_percent
    else:
        keep_percent = 95.0


    glint_min_value = np.percentile(band.ReadAsArray(), keep_percent)
    final_gl_tif = glint_tif.replace('_gl', '_fi_gl')
    # print ('Glint_min_value ', glint_min_value)  # , glint_min_value0
    if params.overwrite:
        if os.path.isfile(final_gl_tif):
            os.remove(final_gl_tif)
    # if not os.path.isfile(final_gl_tif):
    cmd = 'gdal_calc -A "{}" --quiet --outfile="{}" --calc="A*(A{}{})" --NoDataValue=0'.format(
        img, glint_tif, operator, glint_min_value, nodata
    )
    call(cmd, shell=True)
    # print (cmd)
    # print('Glint tiff {} {}'.format(glint_tif, os.path.isfile(glint_tif)))
    # project and set 0 to -9999 nodata value

    gdal_wrap = 'gdalwarp -q -srcnodata {} -dstnodata {} "{}" "{}"'.format(
        SOURCE_NODATA, nodata, glint_tif, final_gl_tif)

    call(gdal_wrap, shell=True)
    # print (gdal_wrap)
    # if buffer:
    #     tif_boundary =  final_gl_tif.replace('.tif', '.shp')
    #     cmd = 'gdal_polygonize "{}" "{}" -8 -b 1 -f "ESRI Shapefile" None DN'.format(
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
        cmd1 = 'gdal_translate -a_srs EPSG:32616  -of GTiff -a_nodata {} "{}" "{}"'.format(
            SOURCE_NODATA, lyr.source(), lyr.source()
        )

        call(cmd1, shell=True)
        output_tifs[integ].append(lyr.source())
    return output_tifs


def get_output_path(input_path, params, is_hyperspectral=False):
    """
    Calculate output path by mirroring the input directory structure.
    Creates the directory if it doesn't exist.
    
    For MicaSense: mirrors mission/date/flight structure
    For Hyperspectral: mirrors mission/date structure (no flight subfolder)
    
    :param input_path: Current processing folder path
    :param params: ParamStore object with data_folder and output_folder
    :param is_hyperspectral: Whether this is hyperspectral data
    :return: Output path where files should be saved
    """
    if not params.output_folder or params.output_folder == '':
        # No output folder specified, use input folder
        return input_path
    
    # Calculate relative path from data folder to current path
    try:
        rel_path = os.path.relpath(input_path, params.data_folder)
    except ValueError:
        # Paths are on different drives (Windows) - use input_path
        logger.warning(f'[get_output_path] Cannot calculate relative path between {params.data_folder} and {input_path}')
        return input_path
    
    # For hyperspectral, don't include the flight folder level in output
    if is_hyperspectral and rel_path != '.':
        # Check if path has flight folder pattern (e.g., 100147_Flight1_*)
        path_parts = rel_path.split(os.sep)
        filtered_parts = []
        for part in path_parts:
            # Skip flight folder level for hyperspectral. Flight folders all
            # share the same shape regardless of the word "Flight" appearing
            # in them at all - <sensor_id>_<description>_<full YYYY_MM_DD_HH_MM_SS
            # timestamp>, e.g. "100147_Flight1_2018_03_13_15_50_56",
            # "100036_Flight_Plan12__2018_12_17_16_05_23",
            # "100162_box5_001_2018_05_07_16_42_57", "100180_P30_2018_05_11_15_00_49".
            # Matching on that shared timestamp suffix (instead of requiring
            # the literal word "Flight") catches every naming convention seen
            # across missions, not just ones with "Flight<digit>" in them.
            if re.match(r'^\d+_.+_\d{4}_\d{2}_\d{2}_\d{2}_\d{2}_\d{2}$', part):
                continue
            filtered_parts.append(part)
        rel_path = os.path.join(*filtered_parts) if filtered_parts else '.'
    
    # Create output path
    output_path = os.path.join(params.output_folder, rel_path) if rel_path != '.' else params.output_folder
    
    # Create directory if it doesn't exist
    os.makedirs(output_path, exist_ok=True)
    
    logger.info(f'[get_output_path] Input: {input_path} -> Output: {output_path}')
    return output_path


def create_root_mission_mosaic(curr_path, params):
    month_name = os.path.basename(curr_path.rstrip('/').rstrip('\\'))
    month_output_dir = get_output_path(curr_path, params, is_hyperspectral=False)
    if params.output_folder and params.output_folder != '':
        root_output_dir = params.output_folder
    else:
        root_output_dir = os.path.dirname(month_output_dir.rstrip('/').rstrip('\\'))
    os.makedirs(root_output_dir, exist_ok=True)
    root_output_tif = os.path.join(root_output_dir, '{}.tif'.format(month_name))

    if os.path.isfile(root_output_tif) and not params.overwrite:
        logger.info(f'[create_root_mission_mosaic] Root mission mosaic already exists, skipping: {root_output_tif}')
        return root_output_tif

    # Find every per-flight *_v6.tif directly in month_output_dir (hyperspectral
    # output is flat - see get_output_path()) excluding the mission-level
    # "<month>_<id>_v6.tif" that mosaic_from_order_text(type='mission') already
    # wrote there - including that alongside the per-flight files it was built
    # from would double-count every flight's data in this mosaic.
    mission_prefix = month_name.replace('-', '_')
    candidate_tifs = sorted(glob(os.path.join(month_output_dir, '*_v6.tif')))
    candidate_tifs = [p for p in candidate_tifs if not os.path.basename(p).startswith(mission_prefix)]
    if len(candidate_tifs) == 0:
        candidate_tifs = sorted(glob(os.path.join(month_output_dir, '*.tif')))
        candidate_tifs = [p for p in candidate_tifs if not os.path.basename(p).startswith(mission_prefix)]
    candidate_tifs = [p for p in candidate_tifs if os.path.abspath(p) != os.path.abspath(root_output_tif)]

    if len(candidate_tifs) == 0:
        logger.warning(f'[create_root_mission_mosaic] No TIFF mosaics found in {month_output_dir} for {month_name}')
        return None

    if os.path.isfile(root_output_tif) and params.overwrite:
        os.remove(root_output_tif)

    if len(candidate_tifs) == 1:
        shutil.copyfile(candidate_tifs[0], root_output_tif)
        logger.info(f'[create_root_mission_mosaic] Copied single mission TIFF to root output: {root_output_tif}')
        return root_output_tif

    # Detect the actual no-data value used by the candidate mosaics instead of
    # assuming one - flight-level *_v6.tif outputs use 0 (see mosaic_files()),
    # not -99999, and a mismatch here would leave real background pixels
    # unrecognized as no-data.
    candidate_nodata = 0
    try:
        first_ds = gdal.Open(candidate_tifs[0])
        if first_ds is not None:
            band_nodata = first_ds.GetRasterBand(1).GetNoDataValue()
            if band_nodata is not None:
                candidate_nodata = band_nodata
            first_ds = None
    except Exception as e:
        logger.warning(f"[create_root_mission_mosaic] Could not read candidate NoData value, defaulting to 0: {e}")

    warp_options = gdal.WarpOptions(
        format='GTiff',
        srcNodata=candidate_nodata,
        dstNodata=candidate_nodata,
        creationOptions=['TILED=YES', 'COMPRESS=DEFLATE', 'BIGTIFF=IF_SAFER'],
        multithread=True,
    )
    result = gdal.Warp(root_output_tif, candidate_tifs, options=warp_options)
    if result is None:
        logger.error(f'[create_root_mission_mosaic] Failed to create root mission mosaic: {root_output_tif}')
        return None
    result = None
    logger.info(f'[create_root_mission_mosaic] Created root mission mosaic: {root_output_tif}')
    return root_output_tif


def cleanup_intermediate_files(flight_path):
    """
    Remove VRT and aligned intermediate files from flight folder after mosaicking.
    :param flight_path: Path to the flight folder
    """
    if not os.path.isdir(flight_path):
        return
    
    removed_count = 0
    
    # Remove VRT files
    vrt_files = glob(os.path.join(flight_path, '*.vrt'))
    for vrt_file in vrt_files:
        try:
            os.remove(vrt_file)
            removed_count += 1
            logger.debug(f'[cleanup_intermediate_files] Removed VRT: {vrt_file}')
        except Exception as e:
            logger.warning(f'[cleanup_intermediate_files] Failed to remove {vrt_file}: {e}')
    
    # Remove aligned files (pattern: *_aligned.tif or *_aligned)
    aligned_patterns = ['*_aligned.tif', '*_aligned']
    for pattern in aligned_patterns:
        aligned_files = glob(os.path.join(flight_path, pattern))
        for aligned_file in aligned_files:
            try:
                os.remove(aligned_file)
                removed_count += 1
                logger.debug(f'[cleanup_intermediate_files] Removed aligned file: {aligned_file}')
            except Exception as e:
                logger.warning(f'[cleanup_intermediate_files] Failed to remove {aligned_file}: {e}')
    
    if removed_count > 0:
        logger.info(f'[cleanup_intermediate_files] Cleaned up {removed_count} intermediate files from {flight_path}')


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
    Mosaic list of files using GDAL only (no SAGA dependency).
    The input order is preserved so overlap priority is controlled by the
    previously computed ordering logic.
    :param is_hyperspectral: If the caller already knows whether these files
        are hyperspectral (e.g. mission-level mosaicking of flight-level
        *_v6.tif outputs, which no longer carry the _rf marker), pass it
        explicitly here instead of relying on the filename-based guess below.
    :type is_hyperspectral: Boolean or None
    """
    logger.info(f"[mosaic_files] Called with {len(tiffs) if tiffs else 0} files, output_name={output_name}, band={band_number}")
    
    global STOP_RUN
    if len(tiffs) == 0:
        logger.warning(f"[mosaic_files] Empty tiffs list, returning None")
        return

    if STOP_RUN:
        logger.warning(f"[mosaic_files] STOP_RUN is True, returning None")
        return

    # Keep only existing rasters
    logger.debug(f"[mosaic_files] Checking {len(tiffs)} files for existence")
    tiffs = [tf for tf in tiffs if tf and os.path.isfile(tf)]
    if not tiffs:
        logger.warning('[mosaic_files] All tiffs have issues - none exist on disk')
        return

    logger.info(f"[mosaic_files] {len(tiffs)} valid files found")
    
    # Check if these are hyperspectral files: either raw ENVI format (no
    # .tif/.tiff extension) or a GeoTIFF still carrying the _rf (reflectance)
    # marker, possibly with further suffixes from later pipeline stages
    # (e.g. "Flight1_FL1_rf_bands.tif")
    if is_hyperspectral is None:
        first_name = os.path.basename(tiffs[0])
        is_hyperspectral = not first_name.lower().endswith(('.tif', '.tiff')) or has_rf_marker(strip_raster_ext(first_name))
    if is_hyperspectral:
        logger.info(f"[mosaic_files] Detected hyperspectral files, delegating to mosaic_files_hyper")
        return mosaic_files_hyper(tiffs, output_path, output_name, band_number, params=params, is_hyperspectral=True)
    name = output_name.replace('-', '_')
    moz_tif_path = os.path.join(output_path, '{}_{}_v6.tif'.format(name, band_number))
    moz_vrt_path = os.path.join(output_path, '{}_{}_v6.vrt'.format(name, band_number))
    failed_text = os.path.join(output_path, 'failed_{}_{}.txt'.format(name, band_number))
    
    logger.debug(f"[mosaic_files] Output will be: {moz_tif_path}")

    # Skip mosaicking if output already exists and overwrite is not enabled
    if os.path.isfile(moz_tif_path) and not (params is not None and params.overwrite):
        logger.info(f"[mosaic_files] Output already exists, skipping: {moz_tif_path}")
        if os.path.isfile(failed_text):
            os.remove(failed_text)
        return moz_tif_path

    if params is not None and params.overwrite:
        for path in [moz_tif_path, moz_vrt_path]:
            if os.path.isfile(path):
                logger.info(f"[mosaic_files] Removing existing file (overwrite mode): {path}")
                os.remove(path)

    logger.debug(f"[mosaic_files] Opening first file to get metadata: {tiffs[0]}")
    first_ds = gdal.Open(tiffs[0])
    if first_ds is None:
        logger.error(f"[mosaic_files] Failed to open first file with GDAL: {tiffs[0]}")
        with open(failed_text, 'w') as file:
            file.write(','.join(tiffs))
        return None

    band = first_ds.GetRasterBand(1)
    nodata = band.GetNoDataValue()
    if nodata is None:
        nodata = 0
    logger.debug(f"[mosaic_files] NoData value: {nodata}")
    first_ds = None

    logger.info(f"[mosaic_files] Building VRT from {len(tiffs)} files")
    vrt_path = _build_ordered_vrt(moz_vrt_path, tiffs, nodata, params=params)
    if vrt_path is None:
        logger.error(f"[mosaic_files] _build_ordered_vrt failed, returned None")
        with open(failed_text, 'w') as file:
            file.write(','.join(tiffs))
        return None

    logger.info(f"[mosaic_files] Materializing VRT to TIF: {moz_tif_path}")
    result_tif = _materialize_vrt_to_tif(vrt_path, moz_tif_path, nodata, params=params)
    _safe_remove(moz_vrt_path)

    if result_tif is None or not os.path.isfile(result_tif):
        logger.error(f"[mosaic_files] _materialize_vrt_to_tif failed or output doesn't exist: {result_tif}")
        with open(failed_text, 'w') as file:
            file.write(','.join(tiffs))
        return None

    if os.path.isfile(failed_text):
        os.remove(failed_text)

    logger.info(f"[mosaic_files] Successfully created mosaic: {moz_tif_path}")
    return moz_tif_path


def saga_to_geotiff(band_number, moz_saga_path, moz_tif_path, name, output_path):
    """
    Backward-compatible helper retained for callers. When the mosaic output
    is already a GeoTIFF, this function just validates it and manages the
    failed-text marker.
    """
    failed_text = os.path.join(output_path, 'failed_{}_{}.txt'.format(name, band_number))
    candidate = moz_tif_path if os.path.isfile(moz_tif_path) else moz_saga_path
    if candidate and os.path.isfile(candidate):
        if os.path.isfile(failed_text):
            os.remove(failed_text)
    return failed_text


def get_file_number(tif_file, position):
    #todo ADD FLIGHT, DATE, MISSION AS PARAM
    # todo USE  BAND NUMBER OR FILE NUMBER AS PARAM INSTEAD OF POSITION
    """
    Gets the tif file number which could be band number or serial number.
    :param tif_file: The tif file path from which the band number is obtained.
    :type tif_file: String
    :param position: The position of the band number or file number when split by underscore. 2 = band number and 3=file number
    :type position: Integer
    :return: The number extracted according to the position
    :rtype: Strings
    """
    try:
        integ = None
        file_name = os.path.basename(tif_file).split('.')[0]
        integers = [int(s) for s in file_name.split('_') if s.isdigit()]
        print (os.path.basename(tif_file).split('_'), integers)
        if position == 1: # FILE NUMBER
            integ = integers[0]
        if position == 2:  # BAND NUMBER
            integ = integers[-1]
        if position == 3: # FILE NUMBER
            integ = integers[-2]
        # integ = re.findall(r'\d+', os.path.basename(tif_file).split('_')[-1 * position])[0]
        # print ('file number', integ)
        return integ
    except Exception as ex:
        pass
        # print ('Skipping invalid tif file: ', tif_file)


def last_14chars(x):
    """
    Grab last 14 characters of the file name.
    :param x: part of the list item
    :type x: String
    :return: The part of the list item
    :rtype: String
    """
    return (x[-14:])
#
# def tryint(s):
#     try:
#         return int(s)
#     except:
#         return s
#
# def alphanum_key(s):
#     """ Turn a string into a list of string and number chunks.
#         "z23a" -> ["z", 23, "a"]
#     """
#     return [ tryint(c) for c in re.split('([0-9]+)', s) ]
#
# def sort_numerically(l):
#     """ Sort the given list in the way that humans expect.
#     """
#     l.sort(key=alphanum_key)

def get_last_file_number(list):
    list.sort()
    last_file = list[-1]
    numb = get_file_number(last_file,3)
    return numb

def get_first_file_number(list):
    list.sort()
    last_file = list[0]
    numb = get_file_number(last_file, 3)
    return numb

def get_fligt_subfolders(proc_dir):
    flight_path = os.path.dirname(os.path.dirname(proc_dir))
    sub_dirs = glob(flight_path+'/*/')
    logger.debug(f'[get_flight_subfolders] sub_dirs={sub_dirs}, flight_path={flight_path}')
    folders=  []
    for sub in sub_dirs:
        sub_d = os.path.basename(sub.rstrip('/'))
        if 'DJI' not in sub_d:
            continue
        folders.append(sub_d)
    folders.sort()

    # print (folders)
    return folders
# get_fligt_subfolders('/media/geodev/Data2/tem__march/2019-07/2019-07-31/0005SET/000/clip')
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
    proc_dir = processing_path
    file_order = {}
    # print ('----Sub-dirs!!', sub_dirs)
    for sub_dir in sub_dirs:
        proc_dir = os.path.join(processing_path, sub_dir)
        # print ("---Proc dir", proc_dir)
        if os.path.isdir(proc_dir):
            break

    # Check for existing order files in output folder (if specified)
    read_path = get_output_path(processing_path, params, is_hyperspectral=False)
    
    output_tifs = {}
    for band_id in default_output_tifs.keys():
        order_text = os.path.join(read_path, '{}.txt'.format(band_id))
        logger.debug(f'[order_path] Order text: {order_text}')
        if not os.path.isfile(order_text):
            output_tifs[band_id] = []
        else:
            logger.info(f'[order_path] Order already exists: {order_text}')
            # if os.path.isfile(order_text):
            # file_order = OrderedDict()
            if params.overwrite_order:
                os.remove(order_text)
                logger.info(f'[order_path] Removing order text: {order_text}')
                output_tifs[band_id] = []
            else:
                with open(order_text, 'r') as order_file:
                    txt_tiffs = order_file.read().replace('\n', '')
                    txt_tiffs = txt_tiffs.split(',')
                    if len(txt_tiffs) > 0:
                        if not os.path.isfile(txt_tiffs[0]): # if order file path is invalid if folder moved
                            flight_folders = params.flight_folders.split(',')
                            if len(flight_folders) < 1:
                                continue
                            txt_tiffs_fixed = []
                            if flight_folders[0] in  txt_tiffs[0]: #TODO this link correction is only for the first flight folder

                                for txt in txt_tiffs:
                                    new_path = os.path.join(processing_path, flight_folders[0], os.path.basename(txt))
                                    txt_tiffs_fixed.append(new_path)

                            else:
                                for txt in txt_tiffs:
                                    new_path = os.path.join(processing_path, os.path.basename(txt))
                                    txt_tiffs_fixed.append(new_path)
                            output_tifs[band_id] = txt_tiffs_fixed

                        else:
                            output_tifs[band_id] = txt_tiffs

    # print('Debug1', len(output_tifs['1']), proc_dir, )
    if len(output_tifs['1'])> 0:
        return output_tifs
        # break # If order exists, don't consider other bands

    if proc_dir is None:
        return file_order
    # if os.path.isdir(proc_dir):
    hyperspectral_band = False
    tif_files = sorted(glob(proc_dir + '/*.tif'), key=last_14chars)
    # print ('Debug2', tif_files)
    # print (proc_dir + '/*.tif')
    # print ("Tif files--- ", tif_files)
    if len(tif_files) == 0:
        tif_files = sorted(glob(proc_dir + '/*_rf'), key=last_14chars) #hyperspectral
        print (proc_dir + '/*_rf', tif_files)
        if len(tif_files) > 0:
            hyperspectral_band = True
        else:
            return None

    # first_file_number = get_first_file_number(tif_files)

    last_file_number = get_last_file_number(tif_files)
    # print (first_file_number, last_file_number )
    sub_folders = get_fligt_subfolders(proc_dir)

    if len(sub_folders) == 0:
        params.progress.emit(
            'The parents directory of {} does not start with 00. Looking one level up'.format(proc_dir)
        )
        sub_folders = get_fligt_subfolders(os.path.dirname(proc_dir))
    if len(sub_folders) == 0:
        params.progress.emit(
            'The flight folder is not well structured. Make sure the flight folder(s) - '
            '{} are in folders starting with 00'.format(', '.join(params.flight_folders))
        )
        return None

    first_sub_folder = sub_folders[0]
    last_sub_folder = sub_folders[-1]
    # print('debug 5',  last_file_number, first_sub_folder, last_sub_folder, )
    # print (first_sub_folder, last_sub_folder)
    # print ('TTTT', tif_files)
    # print ('Debug3', last_file_number, sub_folders, hyperspectral_band)
    for i, tif_file in enumerate(tif_files):
        band_number = str(get_file_number(tif_file, 2))

        if not hyperspectral_band : # todo THIS SHOULD ONLY APPLY DAILY
            # ignore the last 10 files are they are landing files
            logger.debug('[get_output_tiffs] get file num')
            band_number = str(get_file_number(tif_file, 2))
            # print (1,band_number, 'band_num', tif_file)
            if band_number is None:
                continue

            if band_number not in output_tifs.keys():
                continue
            # print(2, band_number, output_tifs.keys())
            if band_number in exclude:

                if band_number in output_tifs.keys():
                    del output_tifs[band_number]
                continue

            file_number = get_file_number(tif_file, 3)
            # print('debug 5', file_number, last_file_number, first_sub_folder, last_sub_folder)
            if file_number is None:
                continue
            if last_file_number is None:
                continue
            # only cut the last few (10) files as the drone is returning back to land. This is only for the last sub_folder
            if last_sub_folder in proc_dir and int(file_number) >  int(last_file_number) - TAKE_OFF_COUNT_TOP:
                continue
            # print ( first_sub_folder in proc_dir, first_file_number, int(first_file_number) < TAKE_OFF_COUNT)
            # only cut the first several files (30) as the drone is taking off. This is only for the first sub-folder
            if first_sub_folder in proc_dir and int(file_number) < TAKE_OFF_COUNT:
                continue
            if len(output_tifs[band_number]) == limit:
                break

        else:
            band_number = '1'
            order_text = os.path.join(read_path, '{}.txt'.format(band_number))

            if os.path.isfile(order_text):
                if params.overwrite_order:
                    os.remove(order_text)
                else:
                    file_order = OrderedDict()
                    with open(order_text, 'r') as order_file:
                        txt_tiffs = order_file.read().replace('\n', '')
                        file_order[band_number] = txt_tiffs.split(',')

                        return file_order

        output_tifs[band_number].append(tif_file)
    # if 'IMG' not in output_tifs['1'][0]:
    #     print ("Ordering: ", output_tifs)
    # else:
    #     print ('passing')
    #
    #     return None
    # print ('orderrrr', output_tifs)
    file_order = order_list_of_files(output_tifs, params=params)
    # print file_order
    # file_orders.append(file_order)

    # print file_orders
    return file_order


def order_path_date(processing_path, exclude=[],  limit=None, params=None):
    """
    Orders files in a path according to their sun glint location.
    :param processing_path: The path containing the tif files.
    :type processing_path: String
    :return: Dictionary of list of  tif files categorized by band number
    and ordered to hide sun glint
    :rtype: Dictionary
    """
    default_output_tifs = {'1': [], '2': [], '3': [], '4': [], '5': []}
    # proc_dir = None
    # file_orders = []
    # for sub_dir in sub_dirs:
    #     proc_dir = os.path.join(processing_path, sub_dir)
    #     if os.path.isdir(proc_dir):
    #         break
    # print 'Ordering: ', proc_dir
    # Check for existing order files in output folder (if specified)
    read_path = get_output_path(processing_path, params, is_hyperspectral=False)
    
    output_tifs = {}
    for band_id in default_output_tifs.keys():
        order_text = os.path.join(read_path, '{}.txt'.format(band_id))
        if not os.path.isfile(order_text):
            output_tifs[band_id] = []
        else:
            if params.overwrite_order: #
                os.remove(order_text)
                logger.info(f'[order_path_date] Removing order text: {order_text}')
                output_tifs[band_id] = []
            # print('Order already exists: ', order_text)
            # if os.path.isfile(order_text):
            # file_order = OrderedDict()
            else:
                with open(order_text, 'r') as order_file:
                    txt_tiffs = order_file.read().replace('\n', '')
                    txt_tiffs = txt_tiffs.split(',')
                    if len(txt_tiffs) > 0:
                        if not os.path.isfile(txt_tiffs[0]):  # if order file path is invalid if folder moved
                            flight_folders = params.flight_folders.split(',')
                            if len(flight_folders) < 1:
                                continue
                            txt_tiffs_fixed = []
                            if flight_folders[0] in txt_tiffs[0]:  # TODO this link correction is only for the first flight folder

                                for txt in txt_tiffs:
                                    new_path = os.path.join(processing_path, flight_folders[0], os.path.basename(txt))
                                    txt_tiffs_fixed.append(new_path)

                            else:
                                for txt in txt_tiffs:
                                    new_path = os.path.join(processing_path, os.path.basename(txt))
                                    txt_tiffs_fixed.append(new_path)
                            output_tifs[band_id] = txt_tiffs_fixed
                        else:
                            output_tifs[band_id] = txt_tiffs

    if len(output_tifs['1']) > 0:
        return output_tifs

    tif_files = sorted(
        glob(processing_path + '/*final*.tif'), key=last_14chars
    )
    # print (processing_path + '/*final*.tif')
    print ('Matching Tiff: ', tif_files)
    # problem is here
    for tif_file in tif_files:
        band_number = str(get_file_number(tif_file, 1))
        print ('Band ', band_number)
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
    logger.debug(f'[order_path_mission] Ordering: {output_tifs}')
    file_order = order_list_of_files(output_tifs, params=params)

    return file_order


def order_path_mission(processing_path, exclude=[], output_name=None, limit=None, params=None):
    """
    Orders files in a path according to their sun glint location.
    :param processing_path: The path containing the tif files.
    :type processing_paTif files---th: String
    :return: Dictionary of list of tif files categorized by band number
    and ordered to hide sun glint
    :rtype: Dictionary
    """
    default_output_tifs = {'1': [], '2': [], '3': [], '4': [], '5': []}

    # Check for existing order files in output folder (if specified)
    read_path = get_output_path(processing_path, params, is_hyperspectral=False)
    
    output_tifs = {}
    for band_id in default_output_tifs.keys():
        order_text = os.path.join(read_path, '{}.txt'.format(output_name,band_id))
        if not os.path.isfile(order_text):
            output_tifs[band_id] = []
        else:

            if params.overwrite_order:  #
                os.remove(order_text)
                logger.info(f'[order_path_mission] Removing order text: {order_text}')
                output_tifs[band_id] = []
            else:
                with open(order_text, 'r') as order_file:
                    txt_tiffs = order_file.read().replace('\n', '')
                    txt_tiffs = txt_tiffs.split(',')
                    if len(txt_tiffs) > 0:
                        if not os.path.isfile(txt_tiffs[0]):  # if order file path is invalid if folder moved
                            flight_folders = params.flight_folders.split(',')
                            if len(flight_folders) < 1:
                                continue
                            txt_tiffs_fixed = []
                            if flight_folders[0] in txt_tiffs[
                                0]:  # TODO this link correction is only for the first flight folder

                                for txt in txt_tiffs:
                                    new_path = os.path.join(processing_path, flight_folders[0], os.path.basename(txt))
                                    txt_tiffs_fixed.append(new_path)

                            else:
                                for txt in txt_tiffs:
                                    new_path = os.path.join(processing_path, os.path.basename(txt))
                                    txt_tiffs_fixed.append(new_path)
                            output_tifs[band_id] = txt_tiffs_fixed
                        else:
                            output_tifs[band_id] = txt_tiffs

    # print (output_tifs)

    if len(output_tifs['1']) > 0:
        # print ("From ordered text ", output_tifs)
        return output_tifs
    # for curr_path, curr_sub_dirs, files in os.walk(processing_path):
    tif_files = sorted(glob('{0}/{1}*.tif'.format(
        processing_path, output_name.replace('-','*').replace('_','*'))), key=last_14chars)
    
    # If no files found with mission name pattern, build the list from flight
    # folders directly: flights that were sun-glint ordered and mosaicked
    # (evidenced by their order text) contribute their flight-level mosaic;
    # flights with only one source file never get an order text, so contribute
    # that original file directly. Multi-file flights are listed first, then
    # single-file flights, so the mission mosaic order matches flight-level
    # processing order.
    is_hyperspectral_mission = False
    if len(tif_files) == 0:
        search_path = get_output_path(processing_path, params, is_hyperspectral=False)
        multi_flight_mosaics = []
        single_flight_files = []
        for entry in sorted(os.listdir(processing_path)):
            flight_path = os.path.join(processing_path, entry)
            if not os.path.isdir(flight_path):
                continue
            flight_order_txt = os.path.join(search_path, f'{entry}_1.txt')
            flight_v6 = os.path.join(search_path, f'{entry}_1_v6.tif')
            if os.path.isfile(flight_order_txt):
                if os.path.isfile(flight_v6):
                    multi_flight_mosaics.append(flight_v6)
                else:
                    logger.warning(f'[order_path_mission] Flight order exists but mosaic not yet built, skipping: {entry}')
                continue
            hsi_files = get_hyperspectral_files_in_folder(flight_path)
            # A converted flight holds both the TIFF and the raw file.
            hsi_files = [f for f in hsi_files if f.lower().endswith(('.tif', '.tiff'))] or hsi_files
            if len(hsi_files) == 1:
                single_flight_files.append(hsi_files[0])
            elif len(hsi_files) > 1:
                logger.warning(f'[order_path_mission] Flight has multiple files but no order text yet, skipping: {entry}')

        tif_files = multi_flight_mosaics + single_flight_files
        logger.info(
            f'[order_path_mission] Built mission list: {len(multi_flight_mosaics)} flight mosaic(s) '
            f'+ {len(single_flight_files)} single-file flight(s) = {len(tif_files)} total'
        )
        is_hyperspectral_mission = True
    
    # print('GLOB', processing_path + '*/{}*.tif'.format(output_name)), tif_files
    # print ('Matching Tiff for  ', tif_files)

    # For hyperspectral mission mosaics, tif_files is already the exact,
    # correctly-ordered list (flight mosaics then single-file flights) built
    # above - the per-file band-number bucketing below is only meaningful for
    # MicaSense-style band-numbered filenames and would misclassify (or drop)
    # single-file flight paths that don't end in "_1_v6.tif".
    if is_hyperspectral_mission:
        output_tifs['1'] = tif_files
        logger.info(f'[order_path_mission] Skipping sunglint ordering for hyperspectral flight mosaics (already ordered)')
        return output_tifs

    for tif_file in tif_files:
        band_number = str(get_file_number(tif_file, 2))
        print (band_number)
        # print('Band ', band_number, tif_file)
        if band_number is None:
            continue
        # print(output_tifs)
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
    
    # print("Ordering: ", output_tifs)
    file_order = order_list_of_files(output_tifs, params=params)

    return file_order


def order_list_of_files(output_tiffs, params=None):
    global STOP_RUN
    all_files_count = sum([len(tf) for tf in output_tiffs.values()])
    counter = 0
    # params.progress_dlg.setRange(0, all_files_count)
    params.progress.emit('Ordering {} files'.format(all_files_count))

    file_order = OrderedDict()
    # print('Tiff files ls ', output_tiffs)
    for band, tif_files in output_tiffs.items():
        if STOP_RUN:
            file_order = None
            break
        files_count = len(tif_files)
        # No files for the band means it already
        # have orders so don't add again for ordering.
        if files_count == 0:
            continue
        if file_order is None:
            break
        if band not in file_order.keys():
            file_order[band] = []
        # print('Tiff files order_list_of_files ', tif_files)

        for i, tif_file in enumerate(tif_files):
            # if isinstance(tif_file, list):
            #
            # TODO check looping here does not affect other data.
            # count = len(tif_file)
            # print('Tiff file0 ', tif_file)
            # for j, tif in enumerate(tif_file):

            # print('Stopped', STOP_RUN)

            if STOP_RUN:
                file_order.clear()
                file_order = None
                break
            if (i + 1) < files_count:

                # print 'TIF FILES ', tif_file, tif_files[i + 1]
                # if order_version == 1:
                #     order = order_files(tif_file, tif_files[i + 1])
                # else:
                # print(tif_file)
                params.progress.emit(
                    'Ordering {} and {}'.format(
                        os.path.basename(tif_file),
                        os.path.basename(tif_files[i + 1])
                    )
                )

                order = order_files2(tif_file, tif_files[i + 1], params=params)
                if order is None:
                    continue
                # print ('ORDER ', order)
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
                                # if len(order) < 2:
                                #     file_order[band].append(tif)
                                # else:
                                # print file_order[band], order
                                # if order[0] in file_order[band]:
                                if len(order) > 1:
                                    if order[1] in file_order[band]:
                                        next_file_idx = file_order[band].index(order[1])

                                        file_order[band].insert(next_file_idx, tif)
                                # else:
                                #     file_order[band].append(tif)
                        else:  # if order is 1
                            # it means the order is increasing/asc order.
                            file_order[band].append(tif)

                else:
                    if tif_file not in file_order[band]:
                        file_order[band].append(tif_file)
                # counter = counter + 1

                # params.progress_dlg.setValue(counter)
            elif (i+1) == files_count:
                params.progress.emit(
                    'No ordering needed for one file: {}'.format(
                        os.path.basename(tif_file)
                    )
                )
                file_order[band].append(tif_file)
                # counter = counter + 1
                # params.progress_dlg.setValue(counter)
    return file_order


def order_sub_grouped_list_of_files(output_tiffs, params=None):
    global STOP_RUN
    all_files_count = sum([len(tf) for tf in output_tiffs.values()])
    counter = 0
    # params.progress_dlg.setRange(0, all_files_count)
    params.progress.emit('Ordering grouped files: {}'.format(all_files_count))

    file_order = OrderedDict()
    print ('Tiff files ls3 ', output_tiffs)
    for band, tif_files in output_tiffs.items():

        files_count = len(tif_files)
        # No files for the band means it already
        # have orders so don't add again for ordering.
        if files_count == 0:
            continue
        if file_order is None:
            break
        if band not in file_order.keys():
            file_order[band] = []
        # print('Tiff files order_sub_grouped_list_of_files ', tif_files)

        for i, tif_file in enumerate(tif_files):
            # if isinstance(tif_file, list):
            # TODO check looping here does not affect other data.
            # count = len(tif_file)
            # print('Tiff file0 ', tif_file)
            # for j, tif in enumerate(tif_file):

            # print('Stopped', STOP_RUN)

            if STOP_RUN:
                file_order.clear()
                file_order = None
                break
            if (i + 1) < files_count:

                # print 'TIF FILES ', tif_file, tif_files[i + 1]
                # if order_version == 1:
                #     order = order_files(tif_file, tif_files[i + 1])
                # else:
                # print (tif_file)
                params.progress.emit(
                    'Ordering {} and {}'.format(
                        os.path.basename(tif_file),
                        os.path.basename(tif_files[i + 1])
                    )
                )
                # Ordering sub-group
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

                # params.progress_dlg.setValue(counter)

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

        if small_ordered is None:
            return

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
        print ('LLLIST ITEM ', list_item)
        group = defaultdict()
        try:
            if type == 'date':
                band_idx = 2
            else:
                band_idx = 3
            file_numbers = []
            for item in list_item:
                number = int(get_file_number(item, band_idx))
                file_numbers.append(number)

        except Exception as ex:
            # print(ex, key, list_item)
            continue
        order = None

        for j, k in enumerate(file_numbers):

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

                if k < file_numbers[j + 1]:  # order changed to increasing
                    if order == -1:
                        if gr not in group.keys():
                            group[gr] = []
                        group[gr].append(list_item[j])
                        gr = gr + 1
                        order = 1
                        continue
                    order = 1

            if gr not in group.keys():
                # gr = "%02d" % (int(gr),)
                group[gr] = []
            # gr = "%02d" % (int(gr),)
            group[gr].append(list_item[j])
        # print ('GROUP 0' ,group)
        group2 = stack_small_groups(group, key, params=params)
        new_group[key] = group2

    logger.debug(f'[mosaic_from_order_text] Final group: {new_group}')
    return new_group


def group_mosaic_files(tiffs, output_path, name, band_id, group_mosaic=False, params=None, is_hyperspectral=None):
    """
    Group files and mosaic them instead mosaiking large set of data at once.
    :param tiffs: The list of tif files to be mosaiked.
    :type tiffs: List
    :param output_path: The output folder of the file
    :type output_path: String
    :param name: The output file name
    :type name: String
    :param band_id: The ID of the band 1 - 5
    :type band_id: String
    :param groups: The number of groups to split the mosaiced files.
    :type groups: Integer
    :param is_hyperspectral: Forwarded to mosaic_files() so it doesn't have to
        re-guess from the filename (needed for mission-level mosaicking of
        flight-level *_v6.tif outputs, which no longer carry the _rf marker).
    :type is_hyperspectral: Boolean or None
    :return: The final output mosaiced path that combines everything
    :rtype: String
    """
    logger.info(f'[group_mosaic_files] Called: name={name}, band={band_id}, group_mosaic={group_mosaic}, tiffs_type={type(tiffs).__name__}')
    
    moz_group = []
    moz_sdat = []
    if tiffs is None:
        logger.warning(f'[group_mosaic_files] tiffs is None, returning')
        return
    moz_groups = OrderedDict()
    # print ("groups ! ", tiffs)
    if isinstance(tiffs, list):
        groups_count = len(tiffs)
    else:
        groups_count = len([tf for tf in tiffs.values()])

    logger.info(f'[group_mosaic_files] Processing {groups_count} groups to: {output_path}')
    # params.progress_dlg.setRange(0, groups_count)
    params.progress.emit('Mosaicking files to: {}'.format(output_path))
    name = name.replace('-', '_')
    logger.debug(f'[group_mosaic_files] TIF LIST: {tiffs}')
    logger.debug(f'[group_mosaic_files] Group mosaic: {group_mosaic}')
    if group_mosaic: #flight
        logger.info(f'[group_mosaic_files] group_mosaic=True path')
        i = 0
        for gr_id, tiff_ls in tiffs.items():

            moz_path = mosaic_files(
                tiff_ls, output_path, name + '_' + str(gr_id),
                band_id, params=params, is_hyperspectral=is_hyperspectral
            )
            # print 'moz_path', moz_path
            if moz_path is not None:
                moz_sdat.append(moz_path)
                moz_group.append(moz_path.replace('.sdat', '.tif'))
            # params.progress_dlg.setValue(i)
            i = i + 1
        moz_group = sorted(moz_group) # important to order correctly
        moz_groups[band_id] = moz_group
        if len(moz_group) == 1:
            moz_path = moz_group[0]
            new_moz_path = moz_path.replace('_0_', '_final_')
            if moz_path != new_moz_path:
                shutil.copyfile(moz_path, new_moz_path)

            for sdat in moz_sdat:

                delete_saga_files(sdat)
            return [new_moz_path]

        order = order_sub_grouped_list_of_files(moz_groups, params=params)
        print ('Here is Order ', order)
        if order is None:
            return

        groups_count = len([tf for tf in order.values()])

        # params.progress_dlg.setRange(0, groups_count)
        # print 'ORDER  ', order
        j = 0

        for gr_id, ord_tiffs in order.items():
            # print('ord_tiffs ', ord_tiffs)
            moz_path = mosaic_files(
                ord_tiffs, output_path, name + '_final', gr_id, params=params,
                is_hyperspectral=is_hyperspectral
            )

            j = j + 0
            if moz_path is not None:
                moz_group.append(moz_path.replace('.sdat', '.tif'))
                moz_sdat.append(moz_path)
                params.progress.emit('Mosaick output: {}'.format(moz_path))


    else:
        # print ('Mission moz ',  output_path, name, band_id)
        # for tiff_ls in tiffs:
        logger.info(f'[group_mosaic_files] group_mosaic=False path - calling mosaic_files with {len(tiffs) if isinstance(tiffs, list) else "dict"} tiffs')
        moz_path = mosaic_files(
            tiffs, output_path, name, band_id, params=params,
            is_hyperspectral=is_hyperspectral
        )
        logger.info(f'[group_mosaic_files] mosaic_files returned: {moz_path}')

        # params.progress_dlg.setValue(groups_count)
        # print 'moz_path', moz_path
        if moz_path is not None:
            logger.info(f'[group_mosaic_files] Appending result to moz_sdat: {moz_path}')
            moz_sdat.append(moz_path)
            moz_group.append(moz_path.replace('.sdat', '.tif'))

            params.progress.emit('Mosaick output: {}'.format(moz_path))
    return moz_group


def save_ungrouped_orders(path, sub_dirs=None, output_name=None, params=None):
    file_order = OrderedDict()

    combine_order_text = True
    is_hyperspectral = False
    
    # Determine if this is hyperspectral before checking for existing orders
    temp_is_hyperspectral = (sub_dirs is None and output_name is None)

    # Check if output mosaics already exist when overwrite (files) is disabled
    write_path = get_output_path(path, params, is_hyperspectral=temp_is_hyperspectral)

    # For hyperspectral flights, write_path is the shared mission-level output
    # folder (the flight-folder segment is stripped by get_output_path), so
    # "does output already exist" has to be scoped to THIS flight's own files -
    # otherwise the first flight to finish falsely satisfies the check for
    # every other flight sharing that folder, and they get silently skipped.
    flight_name = os.path.basename(path) if temp_is_hyperspectral else None

    if not params.overwrite and os.path.isdir(write_path):
        # For hyperspectral flights, look for this flight's own *_v6.tif file
        if temp_is_hyperspectral:
            existing_mosaics = glob(os.path.join(write_path, f'{flight_name}_*_v6.tif'))
            if len(existing_mosaics) > 0:
                logger.info(f'[save_ungrouped_orders] Output mosaic already exists and overwrite=False, skipping ordering: {write_path}')
                return True

    # Check if order files already exist when overwrite_order is disabled
    if not params.overwrite_order and os.path.isdir(write_path):
        # Look for specific order files based on the mode
        existing_orders = []
        # For mission mode (output_name is 7-char like "2019-07"), look for band files like "1.txt"
        # For flight/hyperspectral mode, look for THIS flight's own order file(s)
        if output_name is not None and len(output_name) == 7:
            # Mission mode - look for simple band number files
            for band_id in ['1', '2', '3', '4', '5']:
                order_file = os.path.join(write_path, f'{band_id}.txt')
                if os.path.isfile(order_file):
                    existing_orders.append(order_file)
        elif temp_is_hyperspectral:
            # Hyperspectral flight mode - write_path is shared across every
            # flight in the mission, so only THIS flight's own order files count
            for f in os.listdir(write_path):
                if f.startswith(f'{flight_name}_') and f.endswith('.txt') and not f.startswith('failed_'):
                    existing_orders.append(os.path.join(write_path, f))
        else:
            # Date mode / other - write_path is already unique to this path
            for f in os.listdir(write_path):
                if f.endswith('.txt') and not f.startswith('failed_'):
                    existing_orders.append(os.path.join(write_path, f))

        if len(existing_orders) > 0:
            logger.info(f'[save_ungrouped_orders] Order files already exist and overwrite_order=False, skipping ordering: {write_path}')
            return True
    
    if sub_dirs is not None: #fligt
        # print('Started ordering flight data')
        file_order = order_path(path, sub_dirs=sub_dirs, params=params)
        # print (file_order)
    logger.debug(f'[save_ungrouped_orders] output_name={output_name}, path={path}, sub_dirs={sub_dirs}')
    if sub_dirs is None and output_name is None: # hyperspectral and no sub-folder
        params.progress.emit('Started ordering hyperspectral data')
        params.progress.emit(f"Trying hyperspectral detection for: {path}")
        file_order = order_hyperspectral_folder(path, params=params)
        is_hyperspectral = True
        if file_order and len(file_order) > 0:
            params.progress.emit(f"Hyperspectral files detected: {sum(len(v) for v in file_order.values())} files")
        else:
            params.progress.emit(f"No hyperspectral files detected in: {path}")
        # print (file_order)
    if output_name is not None:
        # print (output_name, len(output_name))
        if len(output_name) == 10:  # daily YYYY-MM_YYYY-MM-DD
            logger.info('[save_ungrouped_orders] Started ordering daily data')
            file_order = order_path_date(path, params=params)

        else:  # mission
            logger.info('[save_ungrouped_orders] Started ordering mission data')
            file_order = order_path_mission(path, output_name=output_name, params=params)
            combine_order_text = False # different order text for each mission
    # If no existing orders found use the file orders generated
    # for file_order in file_orders:
    if file_order is None:
        return False
    
    # Get output path (use mirrored structure if output_folder specified)
    write_path = get_output_path(path, params, is_hyperspectral=is_hyperspectral)
    
    # Create order files per group (FL groups for hyperspectral, bands for MicaSense)
    for idx, tiffs in file_order.items():
        if len(tiffs) == 0:
            continue
        
        # For hyperspectral data, include flight folder name in order filename
        # to prevent overwriting when multiple flights share the same parent folder
        if is_hyperspectral:
            flight_name = os.path.basename(path)
            order_txt_name = '{}_{}.txt'.format(flight_name, idx)
        else:
            order_txt_name = '{}.txt'.format(idx)
        
        order_text = os.path.join(write_path, order_txt_name)
        logger.info(f'[save_ungrouped_orders] Writing order file: {order_text} with {len(tiffs)} files')
        with open(order_text, 'w') as file:
            file.write(','.join(tiffs))

    return True


def mosaic_from_order_text(curr_path, output_prefix='gr_', type='', params=None):
    order_texts = OrderedDict()
    # moz_tif_paths = glob('{}/{}_*_v6.tif'.format(curr_path, output_prefix))
    # print ('To mosaic', moz_tif_paths, '{}/{}*_v6.tif'.format(curr_path, output_prefix.replace('-', '_')))
    # if len(moz_tif_paths) > 0:
    #     # print ('moz_tif_paths', moz_tif_paths)
    #     return

    # print   ( params.flight_folders.split(','))
    # return
    
    # Determine where to read order files from (output folder if specified, otherwise input folder)
    # Check if this is hyperspectral based on folder pattern (flight folder) or type (mission).
    # Matches the same general flight-folder shape as get_output_path() - <sensor_id>_
    # <description>_<full YYYY_MM_DD_HH_MM_SS timestamp> - regardless of whether the
    # word "Flight" appears in the description (box5_001, P30, Flight_Plan12, etc.)
    is_hyperspectral = re.match(r'^\d+_.+_\d{4}_\d{2}_\d{2}_\d{2}_\d{2}_\d{2}$', os.path.basename(curr_path))
    
    # For mission-level mosaicking, check if output folder exists with flight mosaics
    if type == 'mission' and not is_hyperspectral and params and params.output_folder:
        # Try to detect hyperspectral by checking if output folder has *_v6.tif files
        # Use recursive search to handle both flat (2018-03) and nested (2019-07) structures
        potential_output = get_output_path(curr_path, params, is_hyperspectral=False)
        logger.info(f'[mosaic_from_order_text] Checking for hyperspectral data at: {potential_output}')
        if os.path.isdir(potential_output):
            v6_files = glob(os.path.join(potential_output, '**', '*_v6.tif'), recursive=True)
            logger.info(f'[mosaic_from_order_text] Found {len(v6_files)} *_v6.tif files')
            if len(v6_files) > 0:
                logger.info(f'[mosaic_from_order_text] Detected hyperspectral mission data in {potential_output} ({len(v6_files)} files)')
                is_hyperspectral = True
        else:
            logger.warning(f'[mosaic_from_order_text] Output directory does not exist: {potential_output}')
    
    read_path = get_output_path(curr_path, params, is_hyperspectral=bool(is_hyperspectral))
    
    # Find all .txt order files in the folder (supports hyperspectral with many FL numbers)
    all_txt_files = glob(os.path.join(read_path, '*.txt'))
    logger.info(f'[mosaic_from_order_text] Found {len(all_txt_files)} .txt files in {read_path}')
    
    # Filter out non-order files (readme, failed files, etc.)
    excluded_names = ['readme', 'readme.txt', 'README', 'README.txt', 'notes', 'info']
    order_files = []
    flight_name = os.path.basename(curr_path)
    for txt_file in all_txt_files:
        basename = os.path.basename(txt_file).lower()
        # Skip files that start with "failed_", "temp_", or match excluded names
        if basename.startswith('failed_') or basename.startswith('temp_') or any(excl in basename for excl in excluded_names):
            logger.debug(f'[save_ungrouped_orders] Skipping non-order file: {txt_file}')
            continue
        # For hyperspectral FLIGHT data, only include order files matching this flight folder name
        # For mission-level, include ONLY simple numbered order files (1.txt, 2.txt), exclude flight-specific files
        if is_hyperspectral and type != 'mission':
            if basename.startswith(flight_name.lower() + '_'):
                order_files.append(txt_file)
            else:
                logger.debug(f'[save_ungrouped_orders] Skipping order file for different flight: {txt_file}')
        elif is_hyperspectral and type == 'mission':
            # For mission-level, only include simple numbered files (1.txt, 2.txt, etc.)
            # Exclude flight-specific files like "100152_Flight6_2018_03_14_17_44_15_1.txt"
            if basename.replace('.txt', '').isdigit():
                order_files.append(txt_file)
                logger.info(f'[mosaic_from_order_text] Including mission-level order file: {basename}')
            else:
                logger.debug(f'[mosaic_from_order_text] Skipping flight-level order file for mission: {basename}')
        else:
            order_files.append(txt_file)
    
    logger.info(f'[mosaic_from_order_text] After filtering: {len(order_files)} valid order files')
    
    if len(order_files) > 0:
        logger.info(f'[mosaic_from_order_text] Using NEW order file processing path')
        # Process all found .txt files
        for order_file in order_files:
            basename = os.path.basename(order_file)
            # Extract FL number or band ID from filename
            # For hyperspectral flight: "100147_Flight1_2018_03_13_15_50_56_1.txt" -> "1"
            # For hyperspectral mission: "1.txt" -> "1"
            # For regular: "1.txt" -> "1", "FL3.txt" -> "FL3"
            if is_hyperspectral and type != 'mission':
                # Remove flight folder name prefix and .txt suffix (for flight-level only)
                fl_id = basename.replace(flight_name + '_', '').replace('.txt', '')
            else:
                fl_id = basename.replace('.txt', '')
            logger.debug(f'[save_ungrouped_orders] Order file exists={os.path.isfile(order_file)}: {order_file}')
            if os.path.isfile(order_file):
                with open(order_file, 'r') as file:
                    txt_tiffs = file.read().replace('\n', '')
                    txt_tiffs = txt_tiffs.split(',')
                    # group_mosaic_files(txt_tiffs.split(','), output_path, name, idx)
                    if len(txt_tiffs) > 0:
                        # For hyperspectral mission mosaicking, order files contain absolute paths
                        # to flight mosaics in output folder - don't try to "fix" them
                        logger.info(f'[mosaic_from_order_text] Processing order file - is_hyperspectral={is_hyperspectral}, type={type}, fl_id={fl_id}, num_files={len(txt_tiffs)}')
                        if is_hyperspectral and type == 'mission':
                            # Use paths as-is from order file (they point to output folder mosaics)
                            order_texts[fl_id] = txt_tiffs
                            logger.info(f'[mosaic_from_order_text] Using paths from order file for hyperspectral mission: {txt_tiffs[0] if txt_tiffs else "none"}')
                        elif not os.path.isfile(txt_tiffs[0]):  # if order file path is invalid if folder moved
                            flight_folders = params.flight_folders.split(',')
                            # print (flight_folders)
                            if len(flight_folders) < 1:
                                continue
                            txt_tiffs_fixed = []
                            if len(flight_folders[0].strip()) > 0 and flight_folders[0] in txt_tiffs[
                                0]:  # TODO this link correction is only for the first flight folder

                                for txt in txt_tiffs:
                                    new_path = os.path.join(
                                        curr_path, flight_folders[0], os.path.basename(txt))
                                    print (new_path)
                                    txt_tiffs_fixed.append(new_path)

                            else:
                                for txt in txt_tiffs:
                                    new_path = os.path.join(curr_path, os.path.basename(txt))
                                    txt_tiffs_fixed.append(new_path)
                            order_texts[fl_id] = txt_tiffs_fixed
                        else:
                            order_texts[fl_id] = txt_tiffs
    elif is_hyperspectral and type != 'mission':
        # Do NOT fall back to generic 1.txt-5.txt files here: for hyperspectral
        # flight-level lookups, read_path is the shared mission-level output
        # folder, and any "1.txt" sitting there belongs to the mission-level
        # aggregation step (or another flight), not this flight. Reading it
        # would silently attribute another flight's (or the mission's) mosaic
        # to this flight's output name. If this flight has no order file of
        # its own, it genuinely has nothing to mosaic yet.
        logger.info(f'[mosaic_from_order_text] No order file found for flight {flight_name}, nothing to mosaic')
    else:
        # Fallback to old 1-5 band behavior for backwards compatibility
        logger.info(f'[mosaic_from_order_text] Using FALLBACK (1-5 band) processing path')
        for i in range(1, 6):  # for each band id
            # Read order files from output folder (read_path) not input folder (curr_path)
            order_text = os.path.join(read_path, '{}.txt'.format(i))
            logger.debug(f'[save_ungrouped_orders] Order text exists={os.path.isfile(order_text)}: {order_text}')
            if os.path.isfile(order_text):
                with open(order_text, 'r') as file:
                    txt_tiffs = file.read().replace('\n', '')
                    txt_tiffs = txt_tiffs.split(',')
                    if len(txt_tiffs) > 0:
                        # For hyperspectral mission, use paths as-is from order file
                        if is_hyperspectral and type == 'mission':
                            order_texts[str(i)] = txt_tiffs
                            logger.info(f'[mosaic_from_order_text] Using paths from order file for hyperspectral mission band {i}: {txt_tiffs[0] if txt_tiffs else "none"}')
                        elif not os.path.isfile(txt_tiffs[0]):
                            flight_folders = params.flight_folders.split(',')
                            if len(flight_folders) < 1:
                                continue
                            txt_tiffs_fixed = []
                            if flight_folders[0] in txt_tiffs[0]:
                                for txt in txt_tiffs:
                                    new_path = os.path.join(
                                        curr_path, flight_folders[0], os.path.basename(txt))
                                    txt_tiffs_fixed.append(new_path)
                            else:
                                for txt in txt_tiffs:
                                    new_path = os.path.join(curr_path, os.path.basename(txt))
                                    txt_tiffs_fixed.append(new_path)
                            order_texts[str(i)] = txt_tiffs_fixed
                        else:
                            order_texts[str(i)] = txt_tiffs

    # print('order_texts', order_texts)
    # TODO continue from here. Group files are not ordered!
    
    # Check if these are hyperspectral files (no .tif extension or _rf files)
    # Hyperspectral files are already ordered by order_hyperspectral_folder, so skip grouping
    # Only do this check if not already detected as hyperspectral earlier (mission-level detection)
    if not is_hyperspectral and len(order_texts) > 0:
        first_key = list(order_texts.keys())[0]
        if len(order_texts[first_key]) > 0:
            first_file = order_texts[first_key][0]
            # Hyperspectral files don't have .tif extension, or carry an _rf
            # (reflectance) marker - possibly with further suffixes added by
            # later pipeline stages, e.g. "Flight1_FL1_rf_bands.tif"
            first_file_name = os.path.basename(first_file)
            if not first_file_name.lower().endswith(('.tif', '.tiff')) or has_rf_marker(strip_raster_ext(first_file_name)):
                is_hyperspectral = True
                logger.info(f'[mosaic_from_order_text] Detected hyperspectral files - skipping grouping: {first_file}')
    
    if type == 'flight' and not is_hyperspectral:
        # group files by their order (for RGB/multispectral .tif files)
        groups = group_by_continuity(order_texts, type=type, params=params)
        group_mosaic = True
    else:
        # For hyperspectral or non-flight, use order as-is
        if is_hyperspectral:
            logger.info('[mosaic_from_order_text] Hyperspectral files already ordered, skipping group_by_continuity')
        else:
            logger.warning(f'[mosaic_from_order_text] Not ordered: {order_texts}')
        groups = order_texts
        group_mosaic = False

    # print(type, "Groups ", groups)
    # Determine output path for mosaics
    # If output_folder specified, use mirrored structure; otherwise use parent of curr_path
    if params.output_folder and params.output_folder != '':
        # Use mirrored output structure
        # For hyperspectral, read_path is already the parent folder (flight stripped)
        # For regular data, read_path includes flight folder, so go up one level
        if is_hyperspectral:
            output_path = read_path.rstrip('/').rstrip('\\')
        else:
            output_path = os.path.dirname(read_path.rstrip('/').rstrip('\\'))
    else:
        # Original behavior - go to parent folder
        output_path = os.path.dirname(curr_path.rstrip('/').rstrip('\\'))
    # make sure to save data to date path.
    if not is_date(os.path.basename(output_path), 10):
        paths = os.path.split(output_path)
        date_path = None
        for p in paths:
            if is_date(os.path.basename(p), 10):
                date_path = p
                break
        if date_path is not None:
            output_path = output_path.split(date_path)[0]
            output_path = os.path.join(output_path, date_path)

    # print (output_path, output_path1)
    moz_groups = {}
    # for i in range(1, 6):  # for each band id
    # print ('TO MOZ', groups, output_prefix)

    for gr_id, gr_tiffs in groups.items():
        # output_prefix = "%02d" % (int(output_prefix),)
        logger.debug(f'[mosaic_from_order_text] gr_tiffs count: {len(gr_tiffs) if gr_tiffs else 0}')
        if gr_tiffs is None:
            continue
        logger.info(f'[mosaic_from_order_text] gr_tiffs: {len(gr_tiffs)} files')
        if type == 'flight':
            moz_group = group_mosaic_files(
                gr_tiffs, output_path, output_prefix, gr_id,
                group_mosaic=group_mosaic, params=params,
                is_hyperspectral=is_hyperspectral
            )
            moz_groups[gr_id] = moz_group

        else:

            if len(gr_tiffs) == 1:
                moz_group = os.path.join(
                    output_path, '{}_{}_v6.tif'.format(output_prefix.replace('-', '_'), gr_id)
                )
                print('GROUP TIFF ', gr_tiffs[0], moz_group, gr_id)
                shutil.copyfile(gr_tiffs[0], moz_group)

                moz_groups[gr_id] = moz_group
            else:
                print ('group tiff 2 ', gr_tiffs, output_path)
                moz_group = group_mosaic_files(
                    gr_tiffs, output_path, output_prefix, gr_id,
                    group_mosaic=group_mosaic, params=params,
                    is_hyperspectral=is_hyperspectral
                )
                moz_groups[gr_id] = moz_group

    return moz_groups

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
        # Skip FlightPath sub-folders inside flight folders - they should not be mirrored
        curr_basename = os.path.basename(curr_path)
        parent_dir = os.path.dirname(curr_path)
        parent_basename = os.path.basename(parent_dir)
        if re.match(r'^FlightPath\d+$', curr_basename) and re.match(r'^\d+_.+_\d{4}_\d{2}_\d{2}_\d{2}_\d{2}_\d{2}$', parent_basename):
            logger.debug(f'[mosaic_by_flight] Skipping FlightPath sub-folder: {curr_path}')
            continue
        
        # print ("Curr dirs", curr_path)
        sub_dirs = params.flight_folders.split(',')
        #TODO pick folders that are the lowest in the tree as sub-folder

        if len(params.flight_folders.strip()) > 0:
            sub_dirs = [d.strip() for d in sub_dirs]
            intersect_dirs = list(set(curr_sub_dirs).intersection(sub_dirs))
            print (2252, 'intersect ', intersect_dirs)
            if len(intersect_dirs) > 0:
                logger.info(f'[mosaic_by_flight] Started ordering for flight: {curr_path}')
                params.progress.emit('Started ordering {}'.format(curr_path))
                result = save_ungrouped_orders(
                    curr_path, sub_dirs=intersect_dirs, params=params
                )
                if result:
                    params.progress.emit('Finished ordering {}'.format(curr_path))

        else: # hyperspectral
            # Skip parent folders that contain flight folders (process flight folders directly)
            # But DO NOT skip flight folders that only contain FlightPath sub-folders
            non_flightpath_subdirs = [d for d in curr_sub_dirs if not re.match(r'^FlightPath\d+$', d)]
            if len(non_flightpath_subdirs) > 0:
                logger.debug(f'[mosaic_by_flight] Skipping parent folder with non-FlightPath sub-folders: {curr_path}')
                continue
            logger.info(f'[mosaic_by_flight] Started ordering for flight hyper: {curr_path}')
            params.progress.emit('Started ordering {}'.format(curr_path))
            result = save_ungrouped_orders(
                curr_path, sub_dirs=None, params=params
            )
            if result:
                params.progress.emit('Finished ordering {}'.format(curr_path))

    for curr_path, curr_sub_dirs, files in os.walk(params.data_folder):
        # Skip FlightPath sub-folders inside flight folders - they should not be mirrored
        curr_basename = os.path.basename(curr_path)
        parent_dir = os.path.dirname(curr_path)
        parent_basename = os.path.basename(parent_dir)
        if re.match(r'^FlightPath\d+$', curr_basename) and re.match(r'^\d+_.+_\d{4}_\d{2}_\d{2}_\d{2}_\d{2}_\d{2}$', parent_basename):
            logger.debug(f'[mosaic_by_flight] Skipping FlightPath sub-folder during mosaicking: {curr_path}')
            continue
        
        if STOP_RUN:
            return False

        if len(params.flight_folders.strip()) > 0:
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
                moz_groups = mosaic_from_order_text(
                    curr_path, output_prefix=name, type='flight', params=params
                )

                if moz_groups is None:
                    continue
                if params.flight_map:

                    for band, moz_group in moz_groups.items():
                        for tif in moz_group:
                            params.iface.addRasterLayer(tif, os.path.basename(tif))

                params.progress.emit('Finished mosaicking {}'.format(curr_path))
                
                # Clean up intermediate VRT and aligned files
                cleanup_intermediate_files(curr_path)
        else:
            # Skip parent folders that contain flight folders (process flight folders directly)
            # But DO NOT skip flight folders that only contain FlightPath sub-folders
            non_flightpath_subdirs = [d for d in curr_sub_dirs if not re.match(r'^FlightPath\d+$', d)]
            if len(non_flightpath_subdirs) > 0:
                logger.debug(f'[mosaic_by_flight] Skipping parent folder with non-FlightPath sub-folders during mosaicking: {curr_path}')
                continue
            curr_path = curr_path.rstrip('/')
            curr_path = curr_path.rstrip('\\')
            paths = curr_path.split('/')
            # For hyperspectral, use just the flight folder name as prefix
            # (e.g., "100147_Flight1_2018_03_13_15_50_56" not "Hyperspectral_Deliverables_100147_Flight1_...")
            name = os.path.basename(curr_path)
            # TODO Make sure find a way to add index on aggregates - final moz
            params.progress.emit('Started mosaicking {}'.format(curr_path))
            moz_groups = mosaic_from_order_text(
                curr_path, output_prefix=name, type='flight', params=params
            )
            if moz_groups is None:
                continue
            if params.flight_map:

                for band, moz_group in moz_groups.items():
                    for tif in moz_group:
                        params.iface.addRasterLayer(tif, os.path.basename(tif))

            params.progress.emit('Finished mosaicking {}'.format(curr_path))
            
            # Clean up intermediate VRT and aligned files
            cleanup_intermediate_files(curr_path)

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
        # Folder names in this dataset use underscores instead of hyphens
        # as date separators (e.g. "2018_06", "2018_06_18"); normalize
        # before parsing so mission/date folders are still recognized.
        parse(string.replace('_', '-'), fuzzy=fuzzy)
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
    # date_paths = []
    for curr_path, curr_sub_dirs, files in os.walk(params.data_folder):

        curr_path = curr_path.rstrip('/')
        curr_path = curr_path.rstrip('\\')
        if is_date(os.path.basename(curr_path), 10):
            date_str = os.path.basename(curr_path)

            # paths = curr_path.split('/')
            # name = str('_'.join(paths[-2:]))
            # print ('name curr_path ', name, curr_path)
            save_ungrouped_orders(
                curr_path,
                output_name=date_str, params=params
            )

    for curr_path, sub_dirs, files in os.walk(params.data_folder):
        curr_path = curr_path.rstrip('/')
        curr_path = curr_path.rstrip('\\')
        folder = os.path.basename(curr_path)
        if is_date(folder, 10):

            moz_groups = mosaic_from_order_text(
                curr_path, output_prefix=folder,
                type='date', params=params
            )
            print("moz_groups", moz_groups)
            # date_paths.append(curr_path)
            if params.date_map:
                for band, moz_group in moz_groups.items():
                    for tif in moz_group:
                        params.iface.addRasterLayer(
                            tif, os.path.basename(tif)
                        )

    return True


def mosaic_by_mission(params):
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
        folder = os.path.basename(curr_path)

        logger.debug(f'[mosaic_by_mission] flight={is_date(folder, 7)}, folder={folder}, path={curr_path}')
        if is_date(folder, 7):
            logger.info(f'[mosaic_by_mission] Saving output for: {folder}')
            save_ungrouped_orders(
                curr_path, output_name=folder, params=params
            )
    for curr_path, sub_dirs, files in os.walk(params.data_folder):
        curr_path = curr_path.rstrip('/')
        curr_path = curr_path.rstrip('\\')
        folder = os.path.basename(curr_path)
        if is_date(folder, 7):
            # parent = os.path.dirname(curr_path.rstrip('/'))

            # When there's only a single mission-level order group (no
            # date-level folder splitting the mission into multiple groups),
            # mosaic_from_order_text(type='mission') would just remerge the
            # exact same flight outputs that create_root_mission_mosaic is
            # about to merge again - doubling both compute time and disk
            # space for an intermediate file nobody asked for. Skip it and
            # let create_root_mission_mosaic write the single mission output
            # directly at the output root (sibling to the mission folder).
            write_path = get_output_path(curr_path, params, is_hyperspectral=True)
            order_file_count = 0
            if os.path.isdir(write_path):
                order_file_count = len([
                    f for f in os.listdir(write_path)
                    if f.endswith('.txt') and not f.startswith('failed_')
                ])

            if order_file_count <= 1:
                logger.info(f'[mosaic_by_mission] Single order group for {folder}, skipping redundant intermediate mission merge')
                root_output_tif = create_root_mission_mosaic(curr_path, params)
                if params.mission_map and root_output_tif is not None:
                    params.iface.addRasterLayer(root_output_tif, os.path.basename(root_output_tif))
            else:
                moz_groups = mosaic_from_order_text(
                    curr_path, output_prefix=folder, type='mission', params=params
                )
                root_output_tif = create_root_mission_mosaic(curr_path, params)
                if params.mission_map:
                    for band, moz_group in moz_groups.items():
                        for tif in moz_group:
                            params.iface.addRasterLayer(tif, os.path.basename(tif))
                    if root_output_tif is not None:
                        params.iface.addRasterLayer(root_output_tif, os.path.basename(root_output_tif))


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


def convert_tiffs_to_sdat(tiffs, params=None):
    """
    Kept for backward compatibility. In the GDAL-only workflow we mosaic the
    input rasters directly, so this function now simply validates and returns
    the original raster list.
    """
    global STOP_RUN
    tiffs2 = []
    for tif_path in tiffs:
        if STOP_RUN:
            break
        if tif_path and os.path.isfile(tif_path):
            tiffs2.append(tif_path)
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

def mosaic_flight_sub_groups(params):
    moz_groups = OrderedDict()
    name = 'test_sub_moz'
    output_path = '/media/geodev/Data2/test_overwrite/2018-07/2018-07-20/'
    for i in range(1,2):
        print (i)

        moz_group = glob('/media/geodev/Data2/test_overwrite/2018-07/2018-07-20/F1_000_[0-9]_{}_v6.tif'.format(i))

        moz_group.sort() # important to order correctly
        moz_groups[i] = moz_group
        if len(moz_group) == 1:
            moz_path = moz_group[0]
            new_moz_path = moz_path.replace('_0_', '_final_')
            if moz_path != new_moz_path:
                shutil.copyfile(moz_path, new_moz_path)
            # for sdat in moz_sdat:
            #     delete_saga_files(sdat)
            return [new_moz_path]

        order = order_sub_grouped_list_of_files(moz_groups, params=params)
        print('Here is Order ', order)

        if order is None:
            return

        groups_count = len([tf for tf in order.values()])

        # params.progress_dlg.setRange(0, groups_count)
        # print 'ORDER  ', order
        j = 0

        for gr_id, ord_tiffs in order.items():
            # print('ord_tiffs ', ord_tiffs)
            ord_tiffs.reverse()
            moz_path = mosaic_files(
                ord_tiffs, output_path, name + '_final', gr_id, params=params
            )
            # print (moz_path)

            # params.progress_dlg.setValue(j)
            j = j + 0
            if moz_path is not None:
                moz_group.append(moz_path.replace('.sdat', '.tif'))
                # moz_sdat.append(moz_path)

#
# par = ParamStore()
# # order_files2('/media/geodev/Data2/test_overwrite/2018-07/2018-07-20/F1_000_2_1_v6.tif',
# #              '/media/geodev/Data2/test_overwrite/2018-07/2018-07-20/F1_000_3_1_v6.tif', par)
#
# mosaic_flight_sub_groups(par)