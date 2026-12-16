#!/home/geodev/anaconda2/bin/python
from subprocess import call
import numpy as np
from osgeo import gdal, osr
import time

curr_time = time.time()
import os
import subprocess


def aligned_path(tif_file, output_suffix='_aligned.tif'):
    """
    Path of the aligned copy of a raster. Never returns the input path, so the
    source file cannot be overwritten or cleaned up as a temporary file.
    """
    folder, name = os.path.split(tif_file)
    if name.endswith('.tif'):
        name = name[:-4] + output_suffix
    elif '_rf' in name:
        name = name.replace('_rf', output_suffix)
    else:
        name = name + output_suffix
    return os.path.join(folder, name)


def align_rasters(rasters, output_suffix):
    command = ["gdalbuildvrt", "-te"]

    hDataset = gdal.Open(rasters[0], gdal.GA_ReadOnly)
    if hDataset is None:
        return False
    adfGeoTransform = hDataset.GetGeoTransform(can_return_null=True)
    for tif_file in rasters:
        if tif_file is None:
            return False
        if tif_file.endswith('.tif'):
            vrt_file = tif_file.replace('.tif', '.vrt')
        else:
            vrt_file = '{}.vrt'.format(tif_file)

        if adfGeoTransform is not None:
            dfGeoXUL = adfGeoTransform[0]
            dfGeoYUL = adfGeoTransform[3]
            dfGeoXLR = adfGeoTransform[0] + adfGeoTransform[1] * hDataset.RasterXSize + \
                       adfGeoTransform[2] * hDataset.RasterYSize
            dfGeoYLR = adfGeoTransform[3] + adfGeoTransform[4] * hDataset.RasterXSize + \
                       adfGeoTransform[5] * hDataset.RasterYSize
            xres = str(abs(adfGeoTransform[1]))
            yres = str(abs(adfGeoTransform[5]))
            if not os.path.isfile(vrt_file):
                subprocess.call(command + [str(dfGeoXUL), str(dfGeoYLR), str(dfGeoXLR),
                                           str(dfGeoYUL), "-q", "-tr", xres, yres,
                                           vrt_file, tif_file])
            output_file = aligned_path(tif_file, output_suffix)
            cmd = 'gdal_translate -q "{}" "{}"'.format(vrt_file, output_file)
            subprocess.call(cmd, shell=True)
            # print(cmd)
            # try:
            #     os.remove(vrt_file)
            # except Exception as ex:
            #     pass
    return True


def get_extent(datasource):
    ''' Return list of corner coordinates from a geotransform
    '''
    geoTransform = datasource.GetGeoTransform()
    minx = geoTransform[0]
    maxy = geoTransform[3]
    maxx = minx + geoTransform[1] * datasource.RasterXSize
    miny = maxy + geoTransform[5] * datasource.RasterYSize
    data = None
    return [minx, miny, maxx, maxy]  # minX, minY, maxX, maxY


def array_to_geotiff(array, input_raster, output_raster, nodata=0):
    """
    Takes array as an input and save it as GeoTiff using a source GeoTiff
    :param array: The array to be
    converted to GeoTiff
    :type array: Array
    :param input_raster: The path of the input GeoTiff
    :type input_raster: String
    :param output_raster: The path where the output GeoTiff will be saved
    :type output_raster: String
    :param nodata: The no data value of the array
    :type nodata: Integer
    :return:
    :rtype:
    """
    ds = gdal.Open(input_raster)

    rasterXSize = ds.RasterXSize
    rasterYSize = ds.RasterYSize

    x_pixels = rasterXSize  # number of pixels in x
    y_pixels = rasterYSize  # number of pixels in y
    driver = gdal.GetDriverByName('GTiff')

    dataset = driver.Create(
        output_raster,
        x_pixels,
        y_pixels,
        1,
        gdal.GDT_Float32, )
    match_geotrans = ds.GetGeoTransform()

    dataset.SetGeoTransform(match_geotrans)

    dataset.SetProjection(ds.GetProjection())

    band = dataset.GetRasterBand(1)
    band.SetNoDataValue(nodata)
    band.WriteArray(array)

    dataset.FlushCache()  # Write to disk.
    return output_raster


def make_pixels_equal(input_tif, output_tif, width_height, bbox, epsg='4326'):
    # xmin ymin xmax ymax -tr 0.3125 0.25
    # fixed_bbox =
    # print type(width_height)
    # w_h = ' '.join(list(width_height))
    cmd = 'gdalwarp -t_srs EPSG:{} -ts [-{} {}] -overwrite  -r near -te {} -te_srs ' \
          'EPSG:{} -of GTiff {} {}'.format(epsg, width_height[1], width_height[0], bbox, epsg, input_tif, output_tif)
    # print cmd
    call(cmd, shell=True)


def raster_to_array(root_dir, clipped_files):
    arrays = []
    input_file = None
    i = 0
    output_suffix = '_aligned.tif'
    final_tif_paths = []
    out_final_tif_paths = []

    for tif_path in clipped_files:
        tif_file = os.path.basename(tif_path)

        final_tif_paths.append(tif_path)
        out_final_tif_paths.append(os.path.join(root_dir, tif_file))
    # print out_final_tif_paths
    align_rasters(out_final_tif_paths, output_suffix)

    for out_file in out_final_tif_paths:
        actual_out_file = out_file.replace('.tif', output_suffix)
        # if not os.path.isfile(actual_out_file):
        #     continue
        if i == 0:
            input_file = actual_out_file

        ds = gdal.Open(actual_out_file, gdal.GA_ReadOnly)
        band = ds.GetRasterBand(1)

        x_array = np.array(band.ReadAsArray())

        arrays.append(x_array)

    arrays = np.array(arrays)

    return arrays, input_file


def correlate_array(array, discharge_files):
    band1 = array[0]
    discharge_l = discharge_files.values()

    dis_arr = np.asarray(discharge_l)
    transposed_arr = array.transpose(1, 2, 0).reshape(-1, len(dis_arr))

    a = np.empty_like(band1)
    a[:] = band1
    rows = a.shape[0]
    cols = a.shape[1]
    i = 0
    for x in range(0, rows):
        for y in range(0, cols):

            if i < len(transposed_arr):
                output = np.corrcoef(transposed_arr[i], dis_arr)
                a[x, y] = output[0, 1]
            else:
                break
            i = i + 1
    return a


def trend_array(array):
    band1 = array[0]

    transposed_arr = array.transpose(1, 2, 0).reshape(-1, array.shape[0])

    a = np.empty_like(band1)
    a[:] = band1
    rows = a.shape[0]
    cols = a.shape[1]
    i = 0
    for x in range(0, rows):
        for y in range(0, cols):
            if i < len(transposed_arr):

                transposed_arr_i = transposed_arr[i]
                idx = np.isfinite(transposed_arr_i)
                transposed_arr_i = transposed_arr_i[idx]

                x_ax = np.sort(transposed_arr_i)

                y_ax = transposed_arr_i

                if len(x_ax) > 1:

                    result = np.polyfit(x_ax, y_ax, 1)
                    slope = result[-2]

                else:
                    slope = None

                a[x, y] = slope
            else:
                break
            i = i + 1
    return a


def write_geotiff(raster, gt, wkt, outputpath, dtype=gdal.GDT_UInt16, options=[], color_table=0, nbands=1,
                  nodata=False):
    width = np.shape(raster)[1]
    height = np.shape(raster)[0]

    # Prepare destination file
    driver = gdal.GetDriverByName("GTiff")
    if options != 0:
        dest = driver.Create(outputpath, width, height, nbands, dtype, options)
    else:
        dest = driver.Create(outputpath, width, height, nbands, dtype)

    # Write output raster
    if color_table != 0:
        dest.GetRasterBand(1).SetColorTable(color_table)

    dest.GetRasterBand(1).WriteArray(raster)

    if nodata is not False:
        dest.GetRasterBand(1).SetNoDataValue(nodata)

    # Set transform and projection
    dest.SetGeoTransform(gt)
    srs = osr.SpatialReference()
    srs.ImportFromWkt(wkt)
    dest.SetProjection(srs.ExportToWkt())
    # Close output raster dataset
    dest = None
