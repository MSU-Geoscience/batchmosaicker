# Hyperspectral Detection Integration Guide

## Integration Complete

The hyperspectral detection system has been integrated into the Batch Mosaicker QGIS plugin.

## What Changed

### 1. Automatic Hyperspectral Detection
When you leave the "Flight folder names" field **empty**, the plugin now automatically:
- Detects hyperspectral files using the priority system
- Groups files by FL number
- Orders files to minimize sun glint
- Creates mosaics

### 2. Priority System (Automatic)
1. **Priority 1**: If `*_rf` files exist → use ONLY those
2. **Priority 2**: If `Full_Flight` files exist → use ONLY those
3. **Priority 3**: Use all FL-numbered files

### 3. Files Modified

#### `uas/uas_utils.py`
- **Line ~1246**: Modified `save_ungrouped_orders()` to call `order_hyperspectral_folder()` when `sub_dirs=None`
- **Line ~1278**: Updated `mosaic_from_order_text()` to find all `.txt` files (not just 1-5)

#### `mosaicker/process_mosaic.py`
- **Line ~2138**: Updated `mosaic_from_order_text()` to support all FL numbers (not limited to 1-5 bands)

#### `uas/hyperspectral_detector.py`
- **Line ~294**: Updated `get_files_for_processing()` with 3-level priority system

## How to Use

### For Hyperspectral Data (NEW!)

1. **Open Batch Mosaicker** in QGIS
2. **Select Data Folder**: Click "..." and select your HSI folder (e.g., `/media/geodev/Data34/HSI`)
3. **Leave "Flight folder names" EMPTY** ← This is the key!
4. **Check** "Mosaic by flight"
5. **Click "Run"**

The plugin will now:
- Automatically detect hyperspectral files
- Apply priority-based file selection
- Group by FL number
- Order files by reflectance
- Create mosaics

### For Regular RGB/Multispectral Data (OLD WAY)

1. **Open Batch Mosaicker**
2. **Select Data Folder**
3. **Enter "Flight folder names"**: e.g., `clip` or `clip,processed`
4. **Check** "Mosaic by flight"
5. **Click "Run"**

Works as before - no changes to existing workflow.

## Console Output

When processing hyperspectral data, you'll see:

```
Trying hyperspectral detection for: /path/to/flight/folder
Using _rf files (priority 1): 3 files
Hyperspectral files detected: 3 files
-----WRITTING ORDERS! /path/to/flight/folder/1.txt -----
-----WRITTING ORDERS! /path/to/flight/folder/2.txt -----
-----WRITTING ORDERS! /path/to/flight/folder/3.txt -----
Started mosaicking /path/to/flight/folder
```

## Testing

### Test 1: _rf Files (Priority 1)
```
Folder: /media/geodev/Data34/HSI/2018-12/Deliverables/Flight_Plan_12
Expected: Only Flight12_FL1_rf, Flight12_FL2_rf, Flight12_FL3_rf selected
Result: 3 files, priority 1 active
```

### Test 2: Full_Flight + FL Files (Priority 2)
```
Folder: /media/geodev/Data34/HSI/2018-03/.../100149_Flight3_2018_03_13_17_19_54
Expected: Only Full_Flight3 selected, FL1/FL2/FL3 ignored
Result: 1 file, priority 2 active
```

### Test 3: FL Files Only (Priority 3)
```
Folder: /media/geodev/Data34/HSI/2018-03/.../100152_Flight6_2018_03_14_17_44_15
Expected: All Flight6_FL1, FL2, FL3, FL4 selected
Result: 4 files, priority 3 active
```

### Test 4: Box Mission (Priority 3)
```
Folder: /media/geodev/Data34/HSI/2018-05/Deliverables/100164_box5_003_2018_05_07_18_58_40
Expected: All Box5_FL1-6 and Box5_3_FL1-5 selected
Result: 11 files grouped by FL number
```

## Troubleshooting

### Problem: "Ordering 0 files" in log

**Cause**: Flight folder names field is not empty

**Solution**: Clear the "Flight folder names" field completely (should be blank)

### Problem: No files detected

**Possible causes**:
1. Files are smaller than 0.5 GB (default threshold)
2. File naming doesn't match any of the 11 patterns
3. Wrong folder selected

**Solution**:
- Check file sizes: `du -sh /path/to/folder/*`
- Check file naming patterns
- Try selecting a subfolder with the actual hyperspectral files

### Problem: Wrong files selected

**Cause**: Priority system selecting higher priority files

**Solution**: 
- Check console output to see which priority is active
- Move unwanted files to different folder if needed
- See `PRIORITY_SYSTEM.md` for details

## File Naming Patterns Supported (11 Total)

1. `*_rf` - Reflectance files (Priority 1)
2. `Full_Flight*` - Complete mosaics (Priority 2)
3. `FL{N}` - Simple FL numbering
4. `Flight{N}_FL{N}` - Flight with FL
5. `Flight{N}_F{N}` - F instead of FL
6. `Box{N}_FL{N}` - Box missions
7. `Box{N}_{Seq}_FL{N}` - Box with sequence
8. `{ID}_FL{N}` - ID-based naming
9. `F{N}_FL{N}` - Abbreviated naming
10. `{Direction}_FL` - North_FL, East_FL, etc.
11. `flightPath*` - FlightPath files

## Expected Results

For the HSI dataset at `/media/geodev/Data34/HSI`:

- **361 files** should be detected across all subfolders
- **44 flights** ready for processing
- **252 files** will be processed (after priority filtering)
- **11 different patterns** recognized

## Workflow Summary

```
User Action → Plugin Detects Empty Flight Folder Field
           ↓
    Calls save_ungrouped_orders(path, sub_dirs=None)
           ↓
    Calls order_hyperspectral_folder(path)
           ↓
    Applies Priority System (1: _rf, 2: Full_Flight, 3: FL)
           ↓
    Groups Files by FL Number
           ↓
    Writes .txt Order Files (1.txt, 2.txt, FL3.txt, etc.)
           ↓
    mosaic_from_order_text() Reads All .txt Files
           ↓
    Creates Mosaics for Each FL Number
```

## Documentation

- **Overview**: `README.md`
- **Priority Details**: `PRIORITY_SYSTEM.md`
- **Quick Start**: `QUICK_REFERENCE.md`
- **Original Analysis**: `HSI_DETECTION_SUMMARY.md`
- **Updated Analysis**: `HSI_UPDATED_SUMMARY.md`
- **This Guide**: `INTEGRATION_GUIDE.md`

## Support

If you encounter issues:
1. Check console output for error messages
2. Verify file naming matches supported patterns
3. Ensure files are > 0.5 GB
4. Review `PRIORITY_SYSTEM.md` for priority logic
5. Test with `docs/test_priority_system.py`

---

**Integration Status**: ✅ Complete  
**Tested**: ✅ Yes (4 test cases)  
**Ready for Production**: ✅ Yes
