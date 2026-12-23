"""
Hyperspectral Image Detection Utility
Detects various hyperspectral file patterns and flight folder structures
"""
import os
import re
from glob import glob
from collections import defaultdict, OrderedDict
from .mosaic_logger import get_logger

logger = get_logger()

RASTER_EXTENSIONS = ('.tif', '.tiff')


def strip_raster_ext(filename):
    """
    Strip a trailing .tif/.tiff extension (case-insensitive) so flight-name
    patterns match regardless of whether the file is a raw ENVI file (no
    extension) or a GeoTIFF.
    :param filename: The file name (not full path)
    :type filename: String
    :return: The file name with any raster extension removed
    :rtype: String
    """
    for ext in RASTER_EXTENSIONS:
        if filename.lower().endswith(ext):
            return filename[:-len(ext)]
    return filename


RAW_EXTENSIONS = ('.img', '.dat', '.bsq', '.bil', '.bip', '.raw', '.bin')


def raster_stem(path):
    """Path without its raster extension (TIFF or raw)."""
    root, ext = os.path.splitext(path)
    if ext.lower() in RASTER_EXTENSIONS + RAW_EXTENSIONS:
        return root
    return path


RF_SUFFIX_PATTERN = re.compile(r'_rf(_.+)?$', re.IGNORECASE)


def has_rf_marker(match_name):
    """
    True if an (extension-stripped) name carries the _rf (reflectance)
    marker, either as a bare suffix (Flight1_FL1_rf) or followed by further
    descriptive segments added by later pipeline stages
    (Flight1_FL1_rf_bands).
    :param match_name: The file name with any raster extension already stripped
    :type match_name: String
    :return: True if the name ends with an _rf marker
    :rtype: Boolean
    """
    return bool(RF_SUFFIX_PATTERN.search(match_name))


def get_file_size_gb(filepath):
    """
    Get file size in GB
    :param filepath: Path to file
    :type filepath: String
    :return: File size in GB
    :rtype: Float
    """
    try:
        size_bytes = os.path.getsize(filepath)
        return size_bytes / (1024**3)
    except:
        return 0


def is_hyperspectral_file(filepath, min_size_gb=0.01):
    """
    Check if file is likely a hyperspectral image based on size and pattern
    :param filepath: Path to file
    :type filepath: String
    :param min_size_gb: Minimum size in GB to consider
    :type min_size_gb: Float
    :return: True if file is hyperspectral
    :rtype: Boolean
    """
    if not os.path.isfile(filepath):
        logger.debug(f"Not a file: {filepath}")
        return False
    
    filename = os.path.basename(filepath)
    
    # Exclude text and metadata files by extension
    excluded_extensions = [
        '.txt', '.md', '.log', '.csv', '.xml', '.json',
        '.hdr', '.aux.xml', '.yaml', '.yml', '.ini',
        '.pdf', '.doc', '.docx', '.xls', '.xlsx', '.vrt', '.part'
    ]

    for ext in excluded_extensions:
        if filename.lower().endswith(ext):
            logger.debug(f"Excluded by extension {ext}: {filename}")
            return False

    match_name = strip_raster_ext(filename)

    # Exclude intermediate/derived rasters produced by the sun-glint ordering
    # pipeline itself (glint masks, aligned/flattened/corrected copies). These
    # are transient by-products, not source captures, but they carry the same
    # _rf marker as their source file (e.g. "Flight1_FL1_rf_bands_gl.tif") and
    # can linger on disk if a previous run was interrupted before cleanup -
    # without this check they'd get re-ordered/re-mosaicked as if they were
    # real flight files.
    intermediate_suffixes = ('_gl', '_non_gl', '_aligned', '_flat', '_comb', '_corr')
    if match_name.endswith(intermediate_suffixes):
        logger.debug(f"Excluded intermediate/derived file: {filename}")
        return False

    # Check size
    size_gb = get_file_size_gb(filepath)
    if size_gb < min_size_gb:
        logger.debug(f"File too small ({size_gb:.3f} GB < {min_size_gb} GB): {filename}")
        return False

    # Log warning for very large files (but don't skip)
    if size_gb > 50.0:
        logger.warning(f"Processing very large file ({size_gb:.3f} GB): {filename} - ensure sufficient RAM (128GB+ recommended)")

    if has_rf_marker(match_name):
        logger.debug(f"Matched _rf marker: {filename} ({size_gb:.3f} GB)")
        return True

    # Check patterns. Every pattern tolerates an optional trailing "_<suffix>"
    # (e.g. "_bands") since later pipeline stages (band extraction/selection)
    # append one, the same way has_rf_marker already tolerates it for _rf.
    patterns = [
        r'^FL\d+(_.+)?$',                   # FL1, FL2, FL3, etc.
        r'^Flight\d+_FL\d+(_.+)?$',         # Flight1_FL1, etc.
        r'^(North|South|East|West)_FL(_.+)?$',  # Direction_FL, Direction_FL_bands, etc.
        r'.*Full_Flight.*',           # Full_Flight files
        r'.*flightPath\d+.*',         # flightPath files
        r'.*fligthPath\d+.*',         # fligthPath files (typo in dataset)
        r'^Box\d+_FL\d+(_.+)?$',            # Box5_FL1, Box1_FL2, etc.
        r'^Box\d+_\d+_FL\d+(_.+)?$',        # Box2_01_FL1, Box5_3_FL2, etc.
        r'^Flight\d+[a-zA-Z]?_F\d+(_.+)?$', # Flight10_F1, Flight8b_F2 (not FL)
        r'^\d+[A-Z]?_FL\d+(_.+)?$',         # 9B_FL1, 12_FL2, etc.
        r'^F\d+_FL\d+(_.+)?$',              # F8_FL1, F10_FL2, etc.
        r'.*_FL\d+(_.+)?$',                 # Generic fallback: anything ending in _FL<number>
        r'^Flight_?\d+[a-zA-Z]?_[A-Za-z]+(_.+)?$',  # Named (non-FL-numbered) segment, e.g. Flight_12_N
    ]
    
    for pattern in patterns:
        if re.match(pattern, match_name, re.IGNORECASE):
            logger.debug(f"Matched pattern '{pattern}': {filename} ({size_gb:.3f} GB)")
            return True

    logger.debug(f"No pattern match: {filename}")
    return False


def detect_flight_folder_pattern(dirpath):
    """
    Detect flight folder pattern and extract metadata
    :param dirpath: Directory path
    :type dirpath: String
    :return: Dictionary with flight metadata or None
    :rtype: Dict or None
    """
    dirname = os.path.basename(dirpath)
    
    # Pattern 1: 100147_Flight1_2018_03_13_15_50_56
    match = re.match(r'(\d+)_(Flight\d+[a-zA-Z]?)_(\d{4})_(\d{2})_(\d{2})_(\d{2})_(\d{2})_(\d{2})', dirname)
    if match:
        return {
            'path': dirpath,
            'sensor_id': match.group(1),
            'flight_name': match.group(2),
            'date': f"{match.group(3)}-{match.group(4)}-{match.group(5)}",
            'time': f"{match.group(6)}:{match.group(7)}:{match.group(8)}",
            'year': match.group(3),
            'month': match.group(4),
            'day': match.group(5),
            'pattern_type': 'sensor_flight_datetime'
        }
    
    # Pattern 2: Flight_Plan_XX
    match = re.match(r'Flight_Plan_(\d+[a-zA-Z]?)', dirname)
    if match:
        return {
            'path': dirpath,
            'flight_plan': match.group(1),
            'flight_name': f"Flight_Plan_{match.group(1)}",
            'pattern_type': 'flight_plan'
        }
    
    # Pattern 3: boxX_XXX_datetime (100173_box2_001_2018_05_09_17_40_45)
    match = re.match(r'(\d+)_box(\d+)_(\d+)_(\d{4})_(\d{2})_(\d{2})_(\d{2})_(\d{2})_(\d{2})', dirname)
    if match:
        return {
            'path': dirpath,
            'sensor_id': match.group(1),
            'box': match.group(2),
            'sequence': match.group(3),
            'date': f"{match.group(4)}-{match.group(5)}-{match.group(6)}",
            'time': f"{match.group(7)}:{match.group(8)}:{match.group(9)}",
            'year': match.group(4),
            'month': match.group(5),
            'day': match.group(6),
            'flight_name': f"Box{match.group(2)}_{match.group(3)}",
            'pattern_type': 'box_datetime'
        }
    
    # Pattern 4: FlightPathX or FlightPath folders
    match = re.match(r'FlightPath(\d+)', dirname, re.IGNORECASE)
    if match:
        return {
            'path': dirpath,
            'flight_path': match.group(1),
            'flight_name': f"FlightPath{match.group(1)}",
            'pattern_type': 'flight_path'
        }
    
    return None


def find_hyperspectral_files(directory, min_size_gb=0.01, recursive=True):
    """
    Find all hyperspectral files in a directory
    :param directory: Root directory to search
    :type directory: String
    :param min_size_gb: Minimum file size in GB
    :type min_size_gb: Float
    :param recursive: Search recursively
    :type recursive: Boolean
    :return: Dictionary of files by pattern type
    :rtype: Dict
    """
    files_by_pattern = {
        'rf_files': [],           # Files ending with _rf
        'full_flight': [],        # Files containing Full_Flight
        'fl_numbered': [],        # FL files (FL1, FL2, etc.)
        'direction_fl': [],       # Direction_FL (North_FL, East_FL, etc.)
        'flight_fl': [],          # FlightX_FLY pattern
        'flight_path': [],        # flightPath files
        'box_fl': [],             # Box{N}_FL{N} pattern
        'box_seq_fl': [],         # Box{N}_{seq}_FL{N} pattern
        'flight_f': [],           # Flight{N}_F{N} pattern (not FL)
        'id_fl': [],              # {ID}_FL{N} pattern
        'f_fl': [],               # F{N}_FL{N} pattern
        'fl_generic': [],         # Generic fallback: anything ending in _FL{N}
    }
    
    if recursive:
        walker = os.walk(directory)
    else:
        dirpath = directory
        _, _, filenames = next(os.walk(directory))
        walker = [(dirpath, [], filenames)]
    
    for dirpath, dirnames, filenames in walker:
        for filename in filenames:
            filepath = os.path.join(dirpath, filename)
            
            if not is_hyperspectral_file(filepath, min_size_gb):
                continue
            
            file_info = {
                'path': filepath,
                'name': filename,
                'size_gb': round(get_file_size_gb(filepath), 2),
                'dir': dirpath
            }
            
            # Categorize by pattern (order matters - check specific patterns first)
            match_name = strip_raster_ext(filename)
            if has_rf_marker(match_name):
                files_by_pattern['rf_files'].append(file_info)
            elif 'Full_Flight' in match_name or 'full_flight' in match_name.lower():
                files_by_pattern['full_flight'].append(file_info)
            elif re.match(r'^Box\d+_\d+_FL\d+(_.+)?$', match_name):
                files_by_pattern['box_seq_fl'].append(file_info)
            elif re.match(r'^Box\d+_FL\d+(_.+)?$', match_name):
                files_by_pattern['box_fl'].append(file_info)
            elif re.match(r'^Flight\d+[a-zA-Z]?_F\d+(_.+)?$', match_name):
                files_by_pattern['flight_f'].append(file_info)
            elif re.match(r'^Flight\d+_FL\d+(_.+)?$', match_name):
                files_by_pattern['flight_fl'].append(file_info)
            elif re.match(r'^F\d+_FL\d+(_.+)?$', match_name):
                files_by_pattern['f_fl'].append(file_info)
            elif re.match(r'^\d+[A-Z]?_FL\d+(_.+)?$', match_name):
                files_by_pattern['id_fl'].append(file_info)
            elif re.match(r'^FL\d+(_.+)?$', match_name):
                files_by_pattern['fl_numbered'].append(file_info)
            elif re.match(r'^(North|South|East|West)_FL(_.+)?$', match_name):
                files_by_pattern['direction_fl'].append(file_info)
            elif re.match(r'.*flightPath\d+.*', match_name, re.IGNORECASE):
                files_by_pattern['flight_path'].append(file_info)
            elif re.match(r'.*_FL\d+(_.+)?$', match_name, re.IGNORECASE):
                files_by_pattern['fl_generic'].append(file_info)
    
    return files_by_pattern


def find_flight_folders(root_directory):
    """
    Find all flight folders and detect their patterns
    :param root_directory: Root directory to search
    :type root_directory: String
    :return: Dictionary of flight folders with metadata
    :rtype: OrderedDict
    """
    flight_folders = OrderedDict()
    
    for dirpath, dirnames, filenames in os.walk(root_directory):
        flight_info = detect_flight_folder_pattern(dirpath)
        
        if flight_info:
            folder_name = os.path.basename(dirpath)
            flight_folders[folder_name] = flight_info
    
    return flight_folders


def get_hyperspectral_files_in_folder(folder_path, min_size_gb=0.01):
    """
    Get hyperspectral files directly in a folder (non-recursive)
    :param folder_path: Folder path
    :type folder_path: String
    :param min_size_gb: Minimum size in GB
    :type min_size_gb: Float
    :return: List of hyperspectral file paths
    :rtype: List
    """
    if not os.path.isdir(folder_path):
        return []
    
    hyperspectral_files = []
    
    for filename in os.listdir(folder_path):
        filepath = os.path.join(folder_path, filename)
        
        if os.path.isfile(filepath) and is_hyperspectral_file(filepath, min_size_gb):
            hyperspectral_files.append(filepath)
    
    return sorted(hyperspectral_files)


def analyze_hyperspectral_structure(root_path, min_size_gb=0.01):
    """
    Comprehensive analysis of hyperspectral data structure
    :param root_path: Root directory
    :type root_path: String
    :param min_size_gb: Minimum file size in GB
    :type min_size_gb: Float
    :return: Dictionary with analysis results
    :rtype: Dict
    """
    files_by_pattern = find_hyperspectral_files(root_path, min_size_gb)
    flight_folders = find_flight_folders(root_path)
    
    # Map files to flight folders
    folder_file_mapping = defaultdict(list)
    
    for pattern_name, files in files_by_pattern.items():
        for file_info in files:
            file_dir = file_info['dir']
            
            # Find matching flight folder
            for folder_name, folder_info in flight_folders.items():
                if file_dir == folder_info['path'] or file_dir.startswith(folder_info['path'] + os.sep):
                    folder_file_mapping[folder_name].append(file_info)
                    break
    
    total_files = sum(len(files) for files in files_by_pattern.values())
    total_size = sum(sum(f['size_gb'] for f in files) for files in files_by_pattern.values())
    
    return {
        'files_by_pattern': files_by_pattern,
        'flight_folders': flight_folders,
        'folder_file_mapping': folder_file_mapping,
        'summary': {
            'total_files': total_files,
            'total_size_gb': round(total_size, 2),
            'total_flight_folders': len(flight_folders),
            'files_by_folder': len(folder_file_mapping)
        }
    }


def select_by_priority(files):
    """
    Pick the files to mosaic: full flight _rf, then _rf (plus files without an
    _rf version), then Full_Flight, then the rest.
    :param files: File paths found in one folder
    :type files: List
    :return: The selected file paths
    :rtype: List
    """
    full_flight_rf_files = []  # Priority 1: Full flight with _rf processing
    rf_files = []              # Priority 2: Other _rf files
    full_flight_files = []     # Priority 3: Full flight without _rf
    fl_files = []              # Priority 4: FL-numbered segments

    for filepath in files:
        filename = os.path.basename(filepath)
        match_name = strip_raster_ext(filename)

        # Check if file has "full" (any case) AND has the _rf marker
        if ('full' in match_name.lower() or 'Full_Flight' in match_name) and has_rf_marker(match_name):
            full_flight_rf_files.append(filepath)
        elif has_rf_marker(match_name):
            rf_files.append(filepath)
        elif 'Full_Flight' in match_name or 'full_flight' in match_name.lower():
            full_flight_files.append(filepath)
        else:
            fl_files.append(filepath)
    
    # Apply priority logic with smart fallback for missing _rf files
    if full_flight_rf_files:
        # Priority 1: Use full_flight_rf files (most complete and processed)
        files_to_process = full_flight_rf_files
        logger.info(f"[get_files_for_processing] Using full_flight_rf priority: {len(full_flight_rf_files)} files")
        print(f"Using full_flight_rf files (priority 1): {len(full_flight_rf_files)} files")
    elif rf_files:
        # Priority 2: Use _rf files, but also include non-_rf versions if _rf counterpart missing
        files_to_process = rf_files.copy()
        
        # Check if any non-_rf files are missing their _rf counterpart
        rf_basenames = {os.path.basename(raster_stem(f)).replace('_rf', '') for f in rf_files}
        added_count = 0
        for filepath in fl_files:
            filename = os.path.basename(filepath)
            # If this file doesn't have an _rf version, include it
            if os.path.basename(raster_stem(filepath)) not in rf_basenames:
                files_to_process.append(filepath)
                added_count += 1
                logger.debug(f"[get_files_for_processing] Adding non-_rf file (no _rf counterpart): {filename}")
            else:
                logger.debug(f"[get_files_for_processing] Skipping non-_rf file (has _rf version): {filename}")
        
        logger.info(f"[get_files_for_processing] Using _rf priority: {len(rf_files)} _rf + {added_count} non-_rf = {len(files_to_process)} total files")
        print(f"Using _rf files (priority 2): {len(rf_files)} _rf + {added_count} non-_rf = {len(files_to_process)} total files")
    elif full_flight_files:
        # Priority 3: Use only Full_Flight files
        files_to_process = full_flight_files
        print(f"Using Full_Flight files (priority 3): {len(full_flight_files)} files")
    else:
        # Priority 4: Use FL-numbered and other files
        files_to_process = fl_files
        print(f"Using FL-numbered files (priority 4): {len(fl_files)} files")

    return files_to_process


def get_files_for_processing(folder_path, min_size_gb=0.01):
    """
    Get hyperspectral files ready for processing (ordering & mosaicking)
    Returns files grouped by flight line (FL number)
    
    Priority System:
    0. If .tif/.tiff files exist, use ONLY those - other formats (e.g. raw
       ENVI files with no extension) in the same folder are ignored
    1. If _rf files exist, use ONLY _rf files
    2. Else if Full_Flight files exist, use ONLY Full_Flight files
    3. Else use FL-numbered files

    Note:
    - Directional files (East_FL, North_FL, South_FL, West_FL) are treated as
      tiles of a single flight and grouped together ('unified') so they get
      mosaicked into one output rather than left as separate images.

    :param folder_path: Flight folder path
    :type folder_path: String
    :param min_size_gb: Minimum size in GB
    :type min_size_gb: Float
    :return: Dictionary of files grouped by FL number
    :rtype: OrderedDict
    """
    files = get_hyperspectral_files_in_folder(folder_path, min_size_gb)

    # Prefer .tif files when present; only fall back to other formats (e.g.
    # raw ENVI files with no extension) when the folder has no .tif files.
    tif_files = [f for f in files if f.lower().endswith(RASTER_EXTENSIONS)]
    if tif_files:
        logger.info(
            f"[get_files_for_processing] {len(tif_files)} .tif file(s) found; "
            f"ignoring {len(files) - len(tif_files)} non-tif file(s)"
        )
        files = tif_files

    files_to_process = select_by_priority(files)
    
    grouped_files = OrderedDict()
    for filepath in files_to_process:
        filename = os.path.basename(filepath)
        match_name = strip_raster_ext(filename)

        # Extract FL number from various patterns
        fl_number = None

        # Pattern: Box2_01_FL3 -> FL3 (tolerates a trailing "_bands"-style suffix)
        match = re.match(r'^Box\d+_\d+_FL(\d+)(_.+)?$', match_name)
        if match:
            fl_number = match.group(1)
        # Pattern: Box5_FL1 -> FL1
        elif re.match(r'^Box\d+_FL(\d+)(_.+)?$', match_name):
            fl_number = re.match(r'^Box\d+_FL(\d+)(_.+)?$', match_name).group(1)
        # Pattern: Flight10_F1 -> unified (group all Flight10_F* together)
        elif re.match(r'^Flight\d+[a-zA-Z]?_F(\d+)(_.+)?$', match_name):
            # Extract flight number, use 'unified' to group all segments together
            fl_number = 'unified'
            logger.debug(f"[get_files_for_processing] Flight*_F* pattern → unified: {filename}")
        # Pattern: F10_FL1 -> unified (should group with Flight10_F1)
        elif re.match(r'^F(\d+)_FL(\d+)(_.+)?$', match_name):
            # Use 'unified' to group with Flight*_F* files in same folder
            fl_number = 'unified'
            logger.debug(f"[get_files_for_processing] F*_FL* pattern → unified: {filename}")
        # Pattern: Flight12_FL3_rf or Flight6_FL1 -> FL3
        elif re.match(r'.*_FL(\d+).*', match_name):
            fl_number = re.match(r'.*_FL(\d+).*', match_name).group(1)
        # Pattern: 9B_FL1 -> FL1
        elif re.match(r'^\d+[A-Z]?_FL(\d+)(_.+)?$', match_name):
            fl_number = re.match(r'^\d+[A-Z]?_FL(\d+)(_.+)?$', match_name).group(1)
        # Pattern: FL1, FL2, FL3 -> unified (all FL files in folder belong to same flight)
        elif re.match(r'^FL(\d+)(_.+)?$', match_name):
            # Simple FL* files are segments of the same flight, group them together
            fl_number = 'unified'
            logger.debug(f"[get_files_for_processing] FL* pattern → unified: {filename}")
        # Pattern: Full_Flight or direction files
        elif 'Full_Flight' in match_name:
            fl_number = 'full'
        elif re.match(r'^(North|South|East|West)_FL(_.+)?$', match_name, re.IGNORECASE):
            # Direction tiles (North_FL, East_FL_bands, etc.) are segments of
            # the same flight, so group them together for a single mosaic.
            fl_number = 'unified'
            logger.debug(f"[get_files_for_processing] Direction_FL pattern → unified: {filename}")
        # Pattern: flightPath1-2_rf or fligthPath1-1_rf (note typo)
        # For hyperspectral: all segments belong together, use PATH number not segment number
        elif re.match(r'^flig[ht]+Path(\d+)-(\d+)', match_name, re.IGNORECASE):
            match = re.match(r'^flig[ht]+Path(\d+)-(\d+)', match_name, re.IGNORECASE)
            fl_number = match.group(1)  # Use PATH number (first digit) so all segments group together
        # Pattern: flightPath1_rf -> path number
        elif re.match(r'^flig[ht]+Path(\d+)', match_name, re.IGNORECASE):
            match = re.match(r'^flig[ht]+Path(\d+)', match_name, re.IGNORECASE)
            fl_number = match.group(1)
        # Pattern: Flight_12_N -> unified (named, non-FL-numbered segment of the same flight)
        elif re.match(r'^Flight_?\d+[a-zA-Z]?_[A-Za-z]+(_.+)?$', match_name, re.IGNORECASE):
            fl_number = 'unified'
            logger.debug(f"[get_files_for_processing] Named Flight segment pattern → unified: {filename}")

        # Fallback: if no pattern matched but we have _rf file, use index
        if fl_number is None and has_rf_marker(match_name):
            # Use a counter-based approach for unrecognized _rf files
            fl_number = str(len(grouped_files) + 1)
        
        if fl_number:
            if fl_number not in grouped_files:
                grouped_files[fl_number] = []
            grouped_files[fl_number].append(filepath)
    
    # Log summary of grouping
    if grouped_files:
        logger.info(f"[get_files_for_processing] Grouped {len(files_to_process)} files into {len(grouped_files)} group(s)")
        for fl_num, file_list in grouped_files.items():
            logger.debug(f"[get_files_for_processing] Group '{fl_num}': {len(file_list)} files")
    
    return grouped_files
