# Hyperspectral Detection Documentation

This folder contains comprehensive documentation for the hyperspectral image detection system added to the Batch Mosaicker plugin.

## 📚 Documentation Files

### [HSI_DETECTION_SUMMARY.md](HSI_DETECTION_SUMMARY.md)
Complete analysis of hyperspectral data structure in `/media/geodev/Data34/HSI`:
- Overall statistics and file patterns
- Flight folder pattern detection
- Detailed examples of each pattern type
- Processing workflow and code updates

### [HSI_UPDATED_SUMMARY.md](HSI_UPDATED_SUMMARY.md)
Updated summary after discovering additional undetected files:
- Before/after comparison showing 139 additional files found
- 5 new file patterns added (Box missions, F-patterns, etc.)
- Total detection increased from 3.2 TB to 8.2 TB
- Impact analysis and major discoveries

### [QUICK_REFERENCE.md](QUICK_REFERENCE.md)
Quick start guide with:
- Summary statistics at a glance
- File patterns and examples
- Simple 3-step usage instructions
- Real examples from your data
- Troubleshooting tips

## 🎯 File Selection Priority System

The detection system uses a **priority-based approach** to select files for processing:

### Priority Order

1. **Priority 1: _rf files (Reflectance Files)**
   - If ANY `*_rf` files exist in a folder, use ONLY those
   - All other files are ignored
   - Example: `Flight12_FL1_rf`, `Flight12_FL2_rf`

2. **Priority 2: Full_Flight files**
   - If NO `_rf` files exist, but Full_Flight files exist, use ONLY those
   - FL-numbered files are ignored
   - Example: `Full_Flight3`, `Full_Flight4`

3. **Priority 3: FL-numbered files**
   - If NEITHER `_rf` nor `Full_Flight` files exist, use FL files
   - Includes all FL patterns: `FL1`, `Box5_FL1`, `Flight6_FL1`, etc.

### Why This Priority?

- **_rf files** contain calibrated reflectance data (highest quality)
- **Full_Flight** files are complete mosaics (already processed)
- **FL files** are raw flight line data (fallback option)

### Examples

#### Example 1: Folder with _rf files
```
Flight_Plan_12/
├── Flight12_FL1_rf      ✅ USED
├── Flight12_FL2_rf      ✅ USED
├── Flight12_FL3_rf      ✅ USED
├── Flight12_FL1         ❌ IGNORED (raw FL files ignored when _rf exist)
├── Flight12_FL2         ❌ IGNORED
└── Flight12_FL3         ❌ IGNORED
```
**Result:** Only 3 _rf files are processed

#### Example 2: Folder with Full_Flight and FL files
```
100149_Flight3_2018_03_13_17_19_54/
├── Full_Flight3         ✅ USED
├── FL1                  ❌ IGNORED (FL files ignored when Full_Flight exists)
├── FL2                  ❌ IGNORED
└── FL3                  ❌ IGNORED
```
**Result:** Only Full_Flight3 is processed

#### Example 3: Folder with only FL files
```
100152_Flight6_2018_03_14_17_44_15/
├── Flight6_FL1          ✅ USED
├── Flight6_FL2          ✅ USED
├── Flight6_FL3          ✅ USED
└── Flight6_FL4          ✅ USED
```
**Result:** All 4 FL files are processed

## 🔍 Detected File Patterns (11 Total)

### Original Patterns (6)
1. `*_rf` - Reflectance files
2. `FL{N}` - Simple FL numbering
3. `Flight{N}_FL{N}` - Named FL pattern
4. `{Direction}_FL` - North_FL, East_FL, etc.
5. `Full_Flight*` - Complete flight mosaics
6. `flightPath*` - FlightPath files

### New Patterns Added (5)
7. `Box{N}_FL{N}` - Box missions without sequence
8. `Box{N}_{Seq}_FL{N}` - Box missions with sequence (3.7 TB!)
9. `Flight{N}_F{N}` - F-pattern (not FL)
10. `{ID}_FL{N}` - Short ID pattern
11. `F{N}_FL{N}` - Abbreviated flight pattern

## 📊 Detection Statistics

| Metric | Value |
|--------|-------|
| **Total Files Detected** | 361 files |
| **Total Data Size** | 8.2 TB (8,151 GB) |
| **Flight Folders** | 55 folders |
| **Flights Ready** | 44 flights |
| **Files Ready** | 252 files |
| **Detection Coverage** | ~91% |
| **Pattern Types** | 11 patterns |

## 🚀 Quick Start

### Get Summary
```python
from uas.uas_utils import get_hyperspectral_summary

summary = get_hyperspectral_summary('/media/geodev/Data34/HSI')
print(f"Total files: {summary['total_files']}")
print(f"Total size: {summary['total_size_gb']} GB")
```

### Detect and Order Files
```python
from uas.uas_utils import order_hyperspectral_folder

folder = '/media/geodev/Data34/HSI/2018-03/.../Flight1_...'
ordered = order_hyperspectral_folder(folder)

# ordered is a dict: {'1': [files for FL1], '2': [files for FL2], ...}
```

### Process a Flight
```python
from uas.uas_utils import mosaic_files

for fl_number, files in ordered.items():
    output_name = f"Flight1_FL{fl_number}"
    mosaic_files(files, output_path, output_name, fl_number)
```

## 📁 Code Files

### New File Created
- **`uas/hyperspectral_detector.py`** - Core detection logic
  - File pattern matching
  - Folder pattern detection
  - Metadata extraction
  - File grouping with priority system

### Modified File
- **`uas/uas_utils.py`** - Enhanced with 5 new functions
  - `detect_and_order_hyperspectral_flights()` - Auto-detect all flights
  - `order_hyperspectral_folder()` - Order files in a folder
  - `get_hyperspectral_summary()` - Get statistics
  - `save_hyperspectral_orders()` - Save ordering
  - `order_list_of_files_hyperspectral()` - Advanced ordering

## 🎯 Key Features

- ✅ **Automatic detection** of 11 different file patterns
- ✅ **Priority-based file selection** (_rf > Full_Flight > FL)
- ✅ **Size-based filtering** (>0.5 GB by default, configurable)
- ✅ **Metadata extraction** (date, time, sensor ID, flight ID)
- ✅ **Flight folder detection** (4 pattern types)
- ✅ **File grouping** by flight line (FL number)
- ✅ **Reflectance-based ordering** to minimize sun glint
- ✅ **SAGA mosaicking** integration ready

## 💡 Best Practices

1. **Always check priority:** Use `get_files_for_processing()` to see which files will be used
2. **Verify file types:** Check console output for priority messages
3. **Start with _rf files:** They provide the best quality data
4. **Process by collection:** Work through one collection period at a time
5. **Monitor disk space:** 8.2 TB is a lot of data!

## 📞 Support

For questions or issues:
- Review the detailed summaries in this folder
- Check the QUICK_REFERENCE.md for common use cases
- Examine example code in the main documentation files

---

**Last Updated:** 2026-04-30  
**Detection Coverage:** 91% of large files (361/~395)  
**Total Data Identified:** 8.2 TB across 44 flights
