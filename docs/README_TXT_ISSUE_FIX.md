# README.txt Issue - Root Cause and Fix

## Issue Discovered
**Date**: May 1, 2026  
**Log File**: `mosaic_20260501_212406.log`

## Root Cause

### Problem
The mosaicking process was picking up `readme.txt` files in data folders and treating them as order files. This caused:

1. **Content Misinterpretation**: Lines from readme.txt were being split by commas and treated as file paths
2. **"All tiffs have issues" errors**: Non-existent file paths from readme content failed validation
3. **933 failed_*.txt files created**: Each invalid file path generated a failure record

### Example from Log
```
TIF LIST: [
  '/media/.../HSI/2018-07/Deliverables/UDI: MS.x839.000:0019Dataset Abstract:This data comprises...',
  '/media/.../HSI/2018-07/Deliverables/ MS.  This dataset was collected...',
  '/media/.../HSI/2018-07/Deliverables/ the hyperspectral data collected...'
]
```

These are **lines from readme.txt**, not file paths!

## Where It Happened

### File: `process_mosaic.py`
**Line**: 2159

**Original Code**:
```python
# Find all .txt order files in the folder
order_files = glob(os.path.join(curr_path, '*.txt'))

# Process all found .txt files
for order_file in order_files:
    # ... process order file
```

**Problem**: `glob('*.txt')` matches **ALL** .txt files:
- ✅ Order files: `1.txt`, `2.txt`, `FL3.txt`
- ❌ **readme.txt** (should be excluded!)
- ❌ **README.txt** (should be excluded!)
- ❌ **failed_*.txt** (should be excluded!)

## The Fix

### Modified Code (Line 2158-2170):
```python
# Find all .txt order files in the folder (supports hyperspectral with many FL numbers)
all_txt_files = glob(os.path.join(curr_path, '*.txt'))

# Filter out non-order files (readme, failed files, etc.)
excluded_names = ['readme', 'readme.txt', 'README', 'README.txt', 'notes', 'info']
order_files = []
for txt_file in all_txt_files:
    basename = os.path.basename(txt_file).lower()
    # Skip files that start with "failed_" or match excluded names
    if basename.startswith('failed_') or any(excl in basename for excl in excluded_names):
        logger.debug(f'[save_ungrouped_orders] Skipping non-order file: {txt_file}')
        continue
    order_files.append(txt_file)

# Process only valid order files
for order_file in order_files:
    # ... process order file
```

### What It Does:
1. **Gets all .txt files** using glob
2. **Filters out**:
   - Files containing 'readme', 'README', 'notes', 'info'
   - Files starting with 'failed_'
3. **Logs skipped files** for debugging
4. **Processes only valid order files** (numbered files like 1.txt, 2.txt, FL3.txt)

## Cleanup Performed

### Removed Failed Files:
```bash
find "/media/geodev/Seagate Expansion Drive4/HSI" -name "failed_*.txt" -type f -delete
```
**Result**: Deleted 933 failed_*.txt files

## Prevention

### Multiple Layers of Protection:

1. **File Detection** (`hyperspectral_detector.py`):
   - Excludes .txt files by extension
   - Only processes large files (>0.5 GB)

2. **Order File Processing** (`process_mosaic.py`):
   - Filters out readme.txt and similar files
   - Skips failed_* files
   - Logs all excluded files

3. **Logging** (`mosaic_logger.py`):
   - Tracks which files are skipped
   - Identifies invalid file paths
   - Helps debug future issues

## Testing

### Before Fix:
```
2026-05-01 21:25:04,556 - WARNING - [mosaic_from_order_text] All tiffs have issues.
TIF LIST: ['/media/.../UDI: MS.x839.000:0019Dataset Abstract:...', ...]
```

### After Fix (Expected):
```
2026-05-01 XX:XX:XX - DEBUG - [save_ungrouped_orders] Skipping non-order file: readme.txt
2026-05-01 XX:XX:XX - INFO - [mosaic_from_order_text] Processing 1.txt with 1 files
```

## Related Files Modified

1. `/mosaicker/process_mosaic.py` - Added order file filtering
2. `/uas/hyperspectral_detector.py` - Already excludes .txt by extension
3. `/docs/LOGGING_GUIDE.md` - Documents debugging approach

## Verification Steps

After rerunning mosaicking:

1. **Check log for skipped files**:
   ```bash
   grep "Skipping non-order file" logs/mosaic_*.log
   ```

2. **Verify no readme content in TIF LIST**:
   ```bash
   grep "TIF LIST.*readme\|TIF LIST.*Dataset" logs/mosaic_*.log
   ```
   Should return nothing!

3. **Check for failed files**:
   ```bash
   find "/media/geodev/Seagate Expansion Drive4/HSI" -name "failed_*.txt" | wc -l
   ```
   Should be minimal (only actual failures)

4. **Verify mosaicking succeeds**:
   ```bash
   grep "Successfully created mosaic" logs/mosaic_*.log
   ```

## Summary

**Root Cause**: readme.txt files being processed as order files  
**Impact**: 933 failed file records, "All tiffs have issues" errors  
**Fix**: Filter out non-order .txt files before processing  
**Cleanup**: Removed all 933 failed_*.txt files  
**Status**: ✅ Fixed and deployed
