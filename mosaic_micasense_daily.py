"""
Standalone script (independent of the QGIS plugin) to roll MicaSense daily
per-band mosaics up into per-band mission-level mosaics.

Expects a root folder containing mission subfolders named "YYYY_MM"
(e.g. D:\\Micasense\\UAS_Micasense_Daily\\2018_03), each holding daily
per-band GeoTIFFs named "..._<band>_v6.tif" (band = the last underscore-
separated all-digit token in the filename, e.g. "2018_03_13_1_v6.tif" -> band 1).

For each mission folder, every daily file is grouped by band number and all
days for that band are merged directly (no sun-glint ordering - later files,
sorted by filename/date, simply win in areas of overlap, per GDAL's normal
mosaic behavior). The mission is identified purely by its folder name, not by
any date prefix embedded in the files, so a mismatched file/folder date
(as seen in some mission folders) doesn't matter here.

Output is written to the ROOT folder (not inside the mission subfolder) as
"<mission>_<band>.tif", e.g. D:\\Micasense\\UAS_Micasense_Daily\\2018_03_1.tif.

Usage:
    python mosaic_micasense_daily.py D:\\Micasense\\UAS_Micasense_Daily
    python mosaic_micasense_daily.py D:\\Micasense\\UAS_Micasense_Daily --force
"""
import argparse
import os
import re
from collections import defaultdict

from osgeo import gdal

gdal.UseExceptions()

DEFAULT_NODATA = -99999.0

# Intermediate/derived files produced by other tools' sun-glint correction
# steps (e.g. "..._2_v6_fi_gl.tif") - not real daily mosaics, skip them.
INTERMEDIATE_MARKERS = ('_fi_gl', '_non_gl', '_gl', '_aligned', '_flat', '_comb', '_corr')


def band_number(filename):
    base = os.path.splitext(filename)[0]
    digits = [tok for tok in base.split('_') if tok.isdigit()]
    return digits[-1] if digits else None


def find_daily_bands(mission_dir):
    groups = defaultdict(list)
    for f in sorted(os.listdir(mission_dir)):
        path = os.path.join(mission_dir, f)
        if not os.path.isfile(path) or not f.lower().endswith('.tif'):
            continue
        base = os.path.splitext(f)[0]
        if any(marker in base for marker in INTERMEDIATE_MARKERS):
            print(f'  [skip] intermediate/derived file, not a daily mosaic: {f}')
            continue
        band = band_number(f)
        if band is None:
            print(f'  [skip] no band number found in filename: {f}')
            continue
        groups[band].append(path)
    return groups


def detect_nodata(files):
    ds = gdal.Open(files[0])
    if ds is None:
        return DEFAULT_NODATA
    nodata = ds.GetRasterBand(1).GetNoDataValue()
    ds = None
    return nodata if nodata is not None else DEFAULT_NODATA


def mosaic_band(files, output_path, force=False):
    if os.path.isfile(output_path) and not force:
        print(f'  [skip] already exists: {output_path}')
        return
    nodata = detect_nodata(files)
    warp_options = gdal.WarpOptions(
        format='GTiff',
        srcNodata=nodata,
        dstNodata=nodata,
        creationOptions=['TILED=YES', 'COMPRESS=DEFLATE', 'BIGTIFF=IF_SAFER'],
        multithread=True,
    )
    print(f'  [mosaic] {len(files)} file(s) -> {output_path}')
    ds = gdal.Warp(output_path, files, options=warp_options)
    if ds is None:
        print(f'  [FAIL] gdal.Warp returned None for {output_path}')
        return
    ds = None


def main(root_dir, force=False):
    for entry in sorted(os.listdir(root_dir)):
        mission_dir = os.path.join(root_dir, entry)
        if not os.path.isdir(mission_dir) or not re.match(r'^\d{4}_\d{2}$', entry):
            continue  # not a mission folder (YYYY_MM)

        print(f'=== {entry} ===')
        groups = find_daily_bands(mission_dir)
        if not groups:
            print('  no daily band files found, skipping\n')
            continue

        for band in sorted(groups.keys(), key=int):
            files = groups[band]
            output_path = os.path.join(root_dir, f'{entry}_{band}.tif')
            mosaic_band(files, output_path, force=force)
        print()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('root', nargs='?', default=r'D:\Micasense\UAS_Micasense_Daily',
                        help='Root folder containing mission subfolders (YYYY_MM)')
    parser.add_argument('--force', action='store_true', help='Overwrite existing mission-level outputs')
    args = parser.parse_args()
    main(args.root, force=args.force)
