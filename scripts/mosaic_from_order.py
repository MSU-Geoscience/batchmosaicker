#!/usr/bin/env python3
"""
Standalone script to mosaic hyperspectral files from an order file.

Usage with QGIS Python:
    /usr/bin/python3 mosaic_from_order.py /path/to/order_file.txt

Or if running from QGIS Python console, use:
    exec(open('/path/to/mosaic_from_order.py').read())
    result = mosaic_from_order_file('/path/to/order_file.txt')

The order file should contain comma-separated paths to the input files.
Output is written to the same directory as the order file, named:
    <flight_name>_<group>_v6.tif

If the output TIFF already exists, mosaicking is skipped (never overwrites).
"""
import argparse
import os
import sys

# Add plugin to path so we can import from it
PLUGIN_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PLUGIN_DIR not in sys.path:
    sys.path.insert(0, PLUGIN_DIR)

from uas.uas_utils import mosaic_files
from uas.mosaic_logger import get_logger

logger = get_logger()


class MinimalParams:
    """Minimal params object for standalone mosaicking."""
    def __init__(self):
        self.overwrite = False  # Never overwrite in standalone mode

    def progress_emit(self, msg):
        print(msg)


def mosaic_from_order_file(order_file_path):
    """
    Read an order file and mosaic the listed files.
    Skips if output TIFF already exists (never overwrites).
    Missing source files are filtered out with a warning.

    :param order_file_path: Path to the .txt order file
    :return: Path to the output mosaic TIFF, or None on failure
    """
    if not os.path.isfile(order_file_path):
        logger.error(f"Order file not found: {order_file_path}")
        return None

    # Read comma-separated file paths from order file
    with open(order_file_path, 'r') as f:
        content = f.read().strip()

    if not content:
        logger.error(f"Order file is empty: {order_file_path}")
        return None

    raw_tiffs = [p.strip() for p in content.split(',') if p.strip()]
    logger.info(f"Read {len(raw_tiffs)} file paths from order file")

    # Filter to existing files only; warn about missing ones
    tiffs = []
    missing = []
    for p in raw_tiffs:
        if os.path.isfile(p):
            tiffs.append(p)
        else:
            missing.append(p)

    if missing:
        logger.warning(f"{len(missing)} source files are missing (will be skipped):")
        for p in missing[:5]:
            logger.warning(f"  MISSING: {p}")

    if not tiffs:
        logger.error("No valid source files remain after filtering, aborting.")
        return None

    logger.info(f"Proceeding with {len(tiffs)} valid files")

    # Determine output path and name from order filename
    # e.g. 100147_Flight1_2018_03_13_15_50_56_1.txt
    #      -> output_name = 100147_Flight1_2018_03_13_15_50_56
    #      -> band_number = 1
    output_path = os.path.dirname(os.path.abspath(order_file_path))
    basename = os.path.splitext(os.path.basename(order_file_path))[0]

    parts = basename.rsplit('_', 1)
    if len(parts) == 2 and parts[1].isdigit():
        output_name = parts[0]
        band_number = parts[1]
    else:
        output_name = basename
        band_number = '1'

    # Check if output already exists - skip, never overwrite
    expected_output = os.path.join(
        output_path, '{}_{}_v6.tif'.format(output_name.replace('-', '_'), band_number)
    )
    if os.path.isfile(expected_output):
        logger.info(f"Output already exists, skipping mosaic: {expected_output}")
        return expected_output

    logger.info(f"Output path: {output_path}")
    logger.info(f"Output name: {output_name}")
    logger.info(f"Band/group:  {band_number}")

    params = MinimalParams()

    result = mosaic_files(
        tiffs, output_path, output_name, band_number, params=params
    )

    if result:
        logger.info(f"Mosaic complete: {result}")
    else:
        logger.error("Mosaicking failed")

    return result


def main():
    parser = argparse.ArgumentParser(
        description='Mosaic hyperspectral files from an order file (never overwrites)'
    )
    parser.add_argument(
        'order_file',
        help='Path to the order .txt file (comma-separated file list)'
    )
    args = parser.parse_args()

    result = mosaic_from_order_file(args.order_file)
    sys.exit(0 if result else 1)


if __name__ == '__main__':
    main()
