# Hyperspectral Order File Consolidation

## Overview

Modified the hyperspectral order file generation to create **ONE order file per folder** instead of multiple order files based on FL groups.

---

## Problem

**Before this change:**
- Hyperspectral flight folders generated multiple order files (e.g., `1.txt`, `2.txt`, `3.txt`, `unified.txt`)
- Each FL group created a separate order file
- Mission folders also created multiple order files per band
- This created unnecessary complexity in the mosaicking workflow

**Example of problematic folder:**
```
/media/geodev/Seagate Expansion Drive4/HSI/2018-07/Deliverables/100015_Flight1_2018_07_16_16_21_30/
├── 1.txt          (FL1 files)
├── 2.txt          (FL2 files)
├── 3.txt          (FL3 files)
└── unified.txt    (Flight*_F* files)
```

---

## Solution

**After this change:**
- Each hyperspectral folder (flight, daily, or mission) generates **ONE order file**
- All files from all FL groups are combined into a single `1.txt` file
- Simplifies mosaicking workflow

**Example of consolidated folder:**
```
/media/geodev/Seagate Expansion Drive4/HSI/2018-07/Deliverables/100015_Flight1_2018_07_16_16_21_30/
└── 1.txt          (ALL files from all FL groups combined)
```

---

## Implementation Details

### Modified File: `mosaicker/process_mosaic.py`

#### 1. **Flight Folder Processing** (Lines 2248-2261)

Added logic to detect hyperspectral data and consolidate all FL groups into a single order file:

```python
if is_hyperspectral:
    # For hyperspectral data: create ONE order file with all files combined
    all_files = []
    for idx, tiffs in file_order.items():
        if len(tiffs) > 0:
            all_files.extend(tiffs)
    
    if all_files:
        order_txt_name = '1.txt'  # Single order file
        order_text = os.path.join(write_path, order_txt_name)
        logger.info(f'[save_ungrouped_orders] Writing single hyperspectral order file: {order_text} with {len(all_files)} files')
        with open(order_text, 'w') as file:
            file.write(','.join(all_files))
```

#### 2. **Mission/Daily Folder Detection** (Lines 2216-2239)

Added hyperspectral detection for mission and daily level processing to ensure single order file creation:

```python
# Check if mission folder contains hyperspectral data
if file_order and len(file_order) > 0:
    # Check if any file in the order is hyperspectral (no .tif extension)
    first_file = next(iter(file_order.values()))[0] if file_order else None
    if first_file and not first_file.lower().endswith('.tif'):
        is_hyperspectral = True
        logger.info('[save_ungrouped_orders] Detected hyperspectral data in mission folder')
```

---

## Behavior Changes

### Flight Folders

| Scenario | Before | After |
|----------|--------|-------|
| **Hyperspectral flight folder** | Multiple order files (FL1.txt, FL2.txt, etc.) | **ONE order file** (`1.txt` with all files) |
| **MicaSense flight folder** | Multiple order files (1.txt, 2.txt, etc. per band) | Multiple order files (unchanged) |

### Mission Folders

| Scenario | Before | After |
|----------|--------|-------|
| **Hyperspectral mission folder** | Multiple order files per band | **ONE order file** (if hyperspectral) |
| **MicaSense mission folder** | Multiple order files per band | Multiple order files (unchanged) |

---

## Technical Details

### Hyperspectral Detection

The system detects hyperspectral data by checking:
1. **File extension:** Hyperspectral files typically have no `.tif` extension (ENVI format)
2. **Folder pattern:** Flight folders matching pattern `\d+_Flight\d+[a-zA-Z]?_\d{4}_\d{2}_\d{2}`

### Order File Consolidation Logic

1. **Grouping:** Files are still grouped by FL number using `get_files_for_processing()`
2. **Ordering:** Files within each group are ordered based on reflectance to minimize sun glint
3. **Consolidation:** All groups are combined into a single list
4. **Writing:** Single `1.txt` file contains all comma-separated file paths

---

## Benefits

1. **Simplified Workflow:** One order file per folder instead of managing multiple files
2. **Easier Debugging:** Single file to inspect for file ordering issues
3. **Reduced File Count:** Less clutter in output directories
4. **Consistent Behavior:** Same pattern across flight, daily, and mission levels

---

## Testing Checklist

- [ ] Process hyperspectral flight folder with FL segments
  - Verify only `1.txt` is created
  - Verify `1.txt` contains all FL files
- [ ] Process hyperspectral mission folder
  - Verify only one order file per mission
  - Verify all flight files are included
- [ ] Process MicaSense flight folder
  - Verify multiple order files still created (band-based)
  - Verify behavior unchanged for non-hyperspectral data
- [ ] Process with output folder specified
  - Verify order file created in output folder
  - Verify directory structure mirrored correctly

---

## Related Files

- **Modified:** `mosaicker/process_mosaic.py` (Lines 2216-2261)
- **Related:** `uas/hyperspectral_detector.py` (Priority system)
- **Related:** `uas/uas_utils.py` (order_hyperspectral_folder function)

---

## Backward Compatibility

✅ **Non-hyperspectral data (MicaSense) unchanged**
- Still creates multiple order files per band
- Original behavior preserved

✅ **Hyperspectral data simplified**
- All FL groups combined into single order file
- Mosaicking logic unchanged (reads from order files)

---

**Date Implemented:** 2026-05-10  
**Status:** ✅ Complete
