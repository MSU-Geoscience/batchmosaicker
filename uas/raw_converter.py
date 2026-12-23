"""
Converts raw ENVI hyperspectral files to DEFLATE compressed GeoTIFF before
ordering and mosaicking, optionally removing the raw data and its .hdr file.
"""
import os
from glob import glob

from osgeo import gdal

from .hyperspectral_detector import (
    get_hyperspectral_files_in_folder, is_hyperspectral_file,
    select_by_priority, raster_stem, RASTER_EXTENSIONS
)
from .mosaic_logger import get_logger

logger = get_logger()

# Marks a GeoTIFF as made by this converter, so it can be told apart from the
# user's own TIFFs.
SOURCE_TAG = 'BATCHMOSAICKER_SOURCE'
CREATION_OPTIONS = [
    'COMPRESS=DEFLATE', 'TILED=YES', 'INTERLEAVE=BAND',
    'BIGTIFF=IF_SAFER', 'NUM_THREADS=ALL_CPUS'
]


class ConversionError(Exception):
    pass


def _is_converted(tif_path):
    ds = gdal.Open(tif_path)
    return ds is not None and ds.GetMetadataItem(SOURCE_TAG) is not None


def _is_envi(path):
    ds = gdal.Open(path)
    return ds is not None and ds.GetDriver().ShortName == 'ENVI'


def _convert(raw_path, tif_path, min_size_gb):
    """Write tif_path from raw_path. The final name only appears on success."""
    if os.path.exists(tif_path):
        raise ConversionError(f'{tif_path} already exists and was not made from {raw_path}')
    part_path = tif_path + '.part'
    source = gdal.Open(raw_path)
    result = gdal.Translate(part_path, source, format='GTiff', creationOptions=CREATION_OPTIONS)
    if result is None:
        raise ConversionError(f'Could not convert {raw_path}: {gdal.GetLastErrorMsg()}')
    # Keep the ENVI header values (wavelengths etc.), which are lost otherwise.
    result.SetMetadata(source.GetMetadata('ENVI'), 'ENVI')
    result.SetMetadataItem(SOURCE_TAG, os.path.basename(raw_path))
    result = None
    source = None
    os.replace(part_path, tif_path)
    if os.path.isfile(part_path + '.aux.xml'):
        os.replace(part_path + '.aux.xml', tif_path + '.aux.xml')
    if not is_hyperspectral_file(tif_path, min_size_gb):
        raise ConversionError(f'{tif_path} would not be picked up for mosaicking (check its size and name)')


def _verify(raw_path, tif_path):
    """Compare every band of the TIFF with the raw data."""
    raw = gdal.Open(raw_path)
    tif = gdal.Open(tif_path)
    if raw is None or tif is None:
        return False
    if (raw.RasterXSize, raw.RasterYSize, raw.RasterCount) != \
            (tif.RasterXSize, tif.RasterYSize, tif.RasterCount):
        return False
    for i in range(1, raw.RasterCount + 1):
        raw_band, tif_band = raw.GetRasterBand(i), tif.GetRasterBand(i)
        if raw_band.DataType != tif_band.DataType or raw_band.Checksum() != tif_band.Checksum():
            return False
    return True


def _remove_raw(raw_path, tif_path):
    """Delete the raw file with its .hdr, only if the TIFF matches it."""
    if not _verify(raw_path, tif_path):
        raise ConversionError(f'{tif_path} does not match {raw_path}; raw data kept')
    ds = gdal.Open(raw_path)
    files = ds.GetFileList()
    ds = None
    for path in files:
        if os.path.abspath(path) != os.path.abspath(tif_path):
            os.remove(path)


def _update_order_files(roots, raw_path, tif_path):
    """Point order files from earlier runs at the TIFF instead of the raw file."""
    for root in roots:
        for text_path in glob(os.path.join(root, '**', '*.txt'), recursive=True):
            with open(text_path, 'r', errors='ignore') as f:
                items = f.read().split(',')
            paths = [os.path.normcase(os.path.normpath(i.strip())) for i in items]
            target = os.path.normcase(os.path.normpath(raw_path))
            if target not in paths:
                continue
            items[paths.index(target)] = tif_path
            with open(text_path, 'w') as f:
                f.write(','.join(items))


def convert_folder(folder, remove_raw=False, order_roots=(), progress=None,
                   should_stop=None, min_size_gb=0.01):
    """
    Convert the raw files of one flight folder that would be mosaicked.
    Folders that already hold the user's own TIFFs are left alone.
    :raises ConversionError: if any file fails, so that no flight line is
        silently left out of the mosaic.
    """
    files = get_hyperspectral_files_in_folder(folder, min_size_gb)
    tifs = [f for f in files if f.lower().endswith(RASTER_EXTENSIONS)]
    raws = [f for f in files if f not in tifs and _is_envi(f)]
    if not raws:
        return
    if not all(_is_converted(t) for t in tifs):
        logger.info(f'[convert_folder] Existing TIFFs found, raw files not converted: {folder}')
        return

    converted = {raster_stem(t): t for t in tifs}
    pending = [r for r in raws if raster_stem(r) not in converted]
    selected = [r for r in select_by_priority(tifs + pending) if r in pending]
    # Already converted files go first, to free disk space before converting.
    # Each raw file is finished (converted, removed) before the next starts.
    for raw_path in [r for r in raws if r not in pending] + selected:
        if should_stop is not None and should_stop():
            return
        tif_path = converted.get(raster_stem(raw_path))
        if tif_path is None:
            tif_path = raster_stem(raw_path) + '.tif'
            if progress is not None:
                progress(f'Converting to GeoTIFF: {raw_path}')
            _convert(raw_path, tif_path, min_size_gb)
            converted[raster_stem(raw_path)] = tif_path
        _update_order_files(order_roots, raw_path, tif_path)
        if remove_raw:
            if progress is not None:
                progress(f'Checking and removing raw data: {raw_path}')
            _remove_raw(raw_path, tif_path)


def convert_raw_data(data_folder, output_folder=None, remove_raw=False,
                     progress=None, should_stop=None, min_size_gb=0.01):
    """Convert the raw files in data_folder and all of its sub-folders."""
    roots = [r for r in (data_folder, output_folder) if r and os.path.isdir(r)]
    for folder, _, _ in os.walk(data_folder):
        convert_folder(folder, remove_raw, roots, progress, should_stop, min_size_gb)
