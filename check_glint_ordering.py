"""
Standalone diagnostic (not part of the plugin) to check whether sun-glint
ordering actually worked: for each consecutive pair (A, B) in a flight's
order .txt (A before B -> B should win their overlap per GDAL's "last wins"
mosaic rule), identify A's glint pixels the same way process_for_glint()
does (brightest 5% of A's own band-1 values, by default), then sample the
FINAL flight-level mosaic at those same geographic locations and check
whether the pixel is still glint-bright there (bug: not covered) or not
(expected: covered by B).

Usage:
    python check_glint_ordering.py D:/HSIOut/2018_07
"""
import sys
import os
import glob
import numpy as np
from osgeo import gdal

gdal.UseExceptions()

KEEP_PERCENT = 95.0  # matches process_for_glint's default (sunglint_percent=5.0)


def raster_geo_bounds(ds):
    gt = ds.GetGeoTransform()
    x0, y0 = gt[0], gt[3]
    x1 = x0 + gt[1] * ds.RasterXSize
    y1 = y0 + gt[5] * ds.RasterYSize
    xmin, xmax = sorted([x0, x1])
    ymin, ymax = sorted([y0, y1])
    return xmin, ymin, xmax, ymax


def overlap_window(ds, xmin, ymin, xmax, ymax):
    gt = ds.GetGeoTransform()
    px_w, px_h = gt[1], gt[5]
    xoff = max(0, int(np.floor((xmin - gt[0]) / px_w)))
    yoff = max(0, int(np.floor((gt[3] - ymax) / (-px_h))))
    xend = min(ds.RasterXSize, int(np.ceil((xmax - gt[0]) / px_w)))
    yend = min(ds.RasterYSize, int(np.ceil((gt[3] - ymin) / (-px_h))))
    return xoff, yoff, xend - xoff, yend - yoff


def check_pair(a_path, b_path, output_path, keep_percent=KEEP_PERCENT):
    ds_a = gdal.Open(a_path)
    ds_b = gdal.Open(b_path)
    ds_out = gdal.Open(output_path)
    if ds_a is None or ds_b is None or ds_out is None:
        return {'error': 'could not open one of the inputs'}

    band_a = ds_a.GetRasterBand(1)
    a_full = band_a.ReadAsArray().astype(np.float64)
    nodata_a = band_a.GetNoDataValue()
    valid_full = a_full != 0
    if nodata_a is not None:
        valid_full &= a_full != nodata_a
    if not np.any(valid_full):
        return {'error': 'no valid pixels in A'}
    threshold = np.percentile(a_full[valid_full], keep_percent)

    xmin_a, ymin_a, xmax_a, ymax_a = raster_geo_bounds(ds_a)
    xmin_b, ymin_b, xmax_b, ymax_b = raster_geo_bounds(ds_b)
    xmin, xmax = max(xmin_a, xmin_b), min(xmax_a, xmax_b)
    ymin, ymax = max(ymin_a, ymin_b), min(ymax_a, ymax_b)
    if xmin >= xmax or ymin >= ymax:
        return {'overlap': False}

    xoff, yoff, xsize, ysize = overlap_window(ds_a, xmin, ymin, xmax, ymax)
    if xsize <= 0 or ysize <= 0:
        return {'overlap': False}

    gt_a = ds_a.GetGeoTransform()
    a_win = a_full[yoff:yoff + ysize, xoff:xoff + xsize]

    glint_mask = (a_win > threshold) & (a_win != 0)
    if nodata_a is not None:
        glint_mask &= (a_win != nodata_a)

    n_glint = int(glint_mask.sum())
    if n_glint == 0:
        return {'overlap': True, 'n_glint_in_overlap': 0}

    rows, cols = np.where(glint_mask)
    xs = gt_a[0] + (cols + xoff + 0.5) * gt_a[1]
    ys = gt_a[3] + (rows + yoff + 0.5) * gt_a[5]

    gt_out = ds_out.GetGeoTransform()
    out_cols = np.floor((xs - gt_out[0]) / gt_out[1]).astype(int)
    out_rows = np.floor((ys - gt_out[3]) / gt_out[5]).astype(int)

    valid = ((out_cols >= 0) & (out_cols < ds_out.RasterXSize) &
             (out_rows >= 0) & (out_rows < ds_out.RasterYSize))
    out_cols, out_rows = out_cols[valid], out_rows[valid]
    if len(out_cols) == 0:
        return {'overlap': True, 'n_glint_in_overlap': n_glint, 'n_checked': 0}

    oc_min, oc_max = int(out_cols.min()), int(out_cols.max())
    or_min, or_max = int(out_rows.min()), int(out_rows.max())
    out_band = ds_out.GetRasterBand(1)
    out_win = out_band.ReadAsArray(oc_min, or_min, oc_max - oc_min + 1, or_max - or_min + 1).astype(np.float64)
    out_vals = out_win[out_rows - or_min, out_cols - oc_min]

    still_glint = out_vals > threshold
    n_checked = len(out_vals)
    n_still_glint = int(still_glint.sum())
    pct_covered = 100.0 * (1 - n_still_glint / n_checked) if n_checked else None

    return {
        'overlap': True,
        'threshold': threshold,
        'n_glint_in_overlap': n_glint,
        'n_checked': n_checked,
        'n_still_glint_in_output': n_still_glint,
        'pct_glint_covered': pct_covered,
    }


def main(mission_dir):
    order_files = sorted(glob.glob(os.path.join(mission_dir, '*_1.txt')))
    for order_file in order_files:
        base = os.path.basename(order_file)
        if base == '1.txt':
            continue  # mission-level order file, not a flight
        flight_name = base[:-len('_1.txt')]
        output_path = os.path.join(mission_dir, f'{flight_name}_1_v6.tif')
        if not os.path.isfile(output_path):
            print(f'[SKIP] {flight_name}: no _1_v6.tif output yet')
            continue

        with open(order_file) as f:
            files = [p.strip() for p in f.read().split(',') if p.strip()]

        if len(files) < 2:
            print(f'[SKIP] {flight_name}: single-file flight, nothing to order')
            continue

        print(f'\n=== {flight_name} ({len(files)} files) ===')
        for i in range(len(files) - 1):
            a, b = files[i], files[i + 1]
            if not os.path.isfile(a) or not os.path.isfile(b):
                print(f'  [{i}] MISSING SOURCE FILE(S), skipping pair')
                continue
            result = check_pair(a, b, output_path)
            a_name, b_name = os.path.basename(a), os.path.basename(b)
            if result.get('error'):
                print(f'  [{i}] {a_name} -> {b_name}: ERROR: {result["error"]}')
                continue
            if not result.get('overlap'):
                print(f'  [{i}] {a_name} -> {b_name}: no geographic overlap')
                continue
            n_glint = result.get('n_glint_in_overlap', 0)
            if n_glint == 0:
                print(f'  [{i}] {a_name} -> {b_name}: no glint pixels of A in the overlap')
                continue
            pct = result.get('pct_glint_covered')
            verdict = 'OK (glint covered)' if pct is not None and pct >= 70 else 'SUSPECT (glint still visible)'
            print(f'  [{i}] {a_name} -> {b_name}: {n_glint} glint px in overlap, '
                  f'{result["n_checked"]} sampled, {result["n_still_glint_in_output"]} still glinty '
                  f'in output -> {pct:.1f}% covered [{verdict}]')


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else r'D:\HSIOut\2018_07')
