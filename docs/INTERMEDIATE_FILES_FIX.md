# Intermediate Files Output Folder Fix

## Issue Summary
When checking for existing order files, three functions were reading from the **INPUT folder** instead of the **OUTPUT folder**, causing the system to always regenerate order files even when they already existed in the output location.

---

## ✅ Fixed Functions

### 1. **`order_path()`** - Line 1443-1447
**File:** `mosaicker/process_mosaic.py`

**Before:**
```python
output_tifs = {}
for band_id in default_output_tifs.keys():
    order_text = os.path.join(processing_path, '{}.txt'.format(band_id))
```

**After:**
```python
# Check for existing order files in output folder (if specified)
read_path = get_output_path(processing_path, params, is_hyperspectral=False)

output_tifs = {}
for band_id in default_output_tifs.keys():
    order_text = os.path.join(read_path, '{}.txt'.format(band_id))
```

**Also fixed hyperspectral section (Line 1567):**
```python
# Before:
order_text = os.path.join(processing_path, '{}.txt'.format(band_number))

# After:
order_text = os.path.join(read_path, '{}.txt'.format(band_number))
```

---

### 2. **`order_path_date()`** - Line 1613-1618
**File:** `mosaicker/process_mosaic.py`

**Before:**
```python
output_tifs = {}
for band_id in default_output_tifs.keys():
    order_text = os.path.join(processing_path, '{}.txt'.format(band_id))
```

**After:**
```python
# Check for existing order files in output folder (if specified)
read_path = get_output_path(processing_path, params, is_hyperspectral=False)

output_tifs = {}
for band_id in default_output_tifs.keys():
    order_text = os.path.join(read_path, '{}.txt'.format(band_id))
```

---

### 3. **`order_path_mission()`** - Line 1698-1703
**File:** `mosaicker/process_mosaic.py`

**Before:**
```python
output_tifs = {}
for band_id in default_output_tifs.keys():
    order_text = os.path.join(processing_path, '{}.txt'.format(output_name,band_id))
```

**After:**
```python
# Check for existing order files in output folder (if specified)
read_path = get_output_path(processing_path, params, is_hyperspectral=False)

output_tifs = {}
for band_id in default_output_tifs.keys():
    order_text = os.path.join(read_path, '{}.txt'.format(output_name,band_id))
```

---

## 📋 Complete List of Intermediate Files (All Now Correctly Routed)

### ✅ Files Saved to Output Folder

1. **Order files (`.txt`)**
   - Written by: `save_ungrouped_orders()`
   - Read by: `order_path()`, `order_path_date()`, `order_path_mission()` ✅ **FIXED**
   - Read by: `mosaic_from_order_text()` ✅ Already correct

2. **Mosaic output files (`*_v6.tif`)**
   - Written by: `mosaic_files()`
   - Location: `os.path.join(output_path, '{}_{}_v6.tif')` ✅ Correct

3. **VRT intermediate files (`*_v6.vrt`)**
   - Written by: `mosaic_files()`
   - Location: `os.path.join(output_path, '{}_{}_v6.vrt')` ✅ Correct
   - Cleaned up after use

4. **Failed files (`failed_*_*.txt`)**
   - Written by: `mosaic_files()`
   - Location: `os.path.join(output_path, 'failed_{}_{}.txt')` ✅ Correct

5. **Temp merge list files (`temp_merge_list_*_*.txt`)**
   - Written by: `mosaic_files()` in `uas_utils.py`
   - Location: `os.path.join(output_path, 'temp_merge_list_{}_{}.txt')` ✅ Correct
   - Cleaned up after use

6. **SAGA intermediate files (`.sdat`, `.mgrd`, etc.)**
   - Written by: `convert_tiffs_to_sdat()` and SAGA commands
   - Location: Uses `output_path` ✅ Correct
   - Cleaned up after use

---

## 🎯 Impact of Fix

### Before Fix:
- ❌ Order files written to output folder
- ❌ System reads from input folder looking for order files
- ❌ Never finds existing order files in output folder
- ❌ Regenerates order files every time (wasted computation)
- ❌ Overwrites manually edited order files in output folder

### After Fix:
- ✅ Order files written to output folder
- ✅ System reads from output folder looking for order files
- ✅ Finds existing order files correctly
- ✅ Skips regeneration if order files exist (unless `overwrite_order=True`)
- ✅ Respects manually edited order files in output folder

---

## 🧪 Testing Checklist

- [ ] Run processing with output folder specified
- [ ] Verify order files created in output folder
- [ ] Run processing again (without overwrite_order)
- [ ] Verify order files are NOT regenerated (reads from output folder)
- [ ] Manually edit an order file in output folder
- [ ] Run processing again
- [ ] Verify manual edits are preserved
- [ ] Enable `overwrite_order`
- [ ] Verify order files are regenerated

---

## 📝 Related Files

- **Modified:** `mosaicker/process_mosaic.py` (Lines 1443, 1567, 1613, 1698)
- **Already Correct:** `mosaicker/process_mosaic.py:save_ungrouped_orders()` (Line 2222)
- **Already Correct:** `mosaicker/process_mosaic.py:mosaic_from_order_text()` (Line 2256)
- **Already Correct:** `mosaicker/process_mosaic.py:mosaic_files()` (Lines 1272-1274)
- **Already Correct:** `uas/uas_utils.py:mosaic_files()` (Line 880)

---

**Date Fixed:** 2026-05-10  
**Status:** ✅ Complete  
**All intermediate files now correctly route to output folder**
