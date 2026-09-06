# HSI Folder Analysis Report

## Overview

This document summarizes the file structure and priority system verification for the HSI (Hyperspectral Imaging) dataset located at:

```
/media/geodev/Seagate Expansion Drive4/HSI
```

**Analysis Date:** 2026-05-10  
**Total Flight Folders:** 22 folders

---

## Priority System Verification Results

### ✅ Summary Statistics

| Priority Level | Folders | Description |
|----------------|---------|-------------|
| **Priority 1** (_rf only) | 12 | Using only calibrated reflectance files |
| **Priority 1** (mixed) | 0 | Using _rf + non-_rf fallback |
| **Priority 2** (Full_Flight) | 3 | Using pre-mosaicked Full_Flight files |
| **Priority 3** (FL files) | 7 | Using raw flight line files |

### 🔗 Special Cases

**Unified Grouping:** 1 folder
- `100157_Flight10_2018_03_15_19_14_13` - Contains mixed naming patterns (Flight10_F* and F10_FL*) grouped into single order file

**Directional File Exclusions:**
- `100147_Flight1_2018_03_13_15_50_56` - Excluded 4 directional files (East_FL, North_FL, South_FL, West_FL)

---

## Folder-by-Folder Breakdown

### 2018-03 Hyperspectral Deliverables (10 folders)

| Folder | Priority | Files | Selected | Groups | Notes |
|--------|----------|-------|----------|--------|-------|
| 100147_Flight1 | Priority 3 | 11 | 7 | - | 4 directional files excluded |
| 100148_Flight2 | Priority 2 | 3 | 1 | 1 | Has Full_Flight |
| 100149_Flight3 | Priority 2 | 4 | 1 | 1 | Has Full_Flight |
| 100150_Flight4 | Priority 2 | 5 | 1 | 1 | Has Full_Flight |
| 100151_Flight5 | Priority 3 | 8 | 8 | 1 | **Unified** (FL1-FL8) |
| 100152_Flight6 | Priority 3 | 4 | 4 | 4 | |
| 100153_Flight7 | Priority 3 | 6 | 6 | 4 | |
| 100155_Flight8b | Priority 3 | 5 | 5 | 1 | |
| 100156_Flight9 | Priority 3 | 10 | 10 | 1 | |
| 100157_Flight10 | Priority 3 | 12 | 12 | 1 | **Unified grouping** |

### 2018-07 Hyperspectral Deliverables (6 folders)

| Folder | Priority | Files | Selected | Groups | Notes |
|--------|----------|-------|----------|--------|-------|
| 100015_Flight1 | Priority 1 | 4 | 4 | 4 | _rf files |
| 100016_Flight2 | Priority 1 | 4 | 4 | 4 | _rf files |
| 100019_Flight4 | Priority 1 | 2 | 2 | 2 | _rf files |
| 100020_Flight5 | Priority 1 | 4 | 4 | 4 | _rf files |
| 100021_Flight6 | Priority 1 | 2 | 2 | 2 | _rf files |
| 100022_Flight7 | Priority 1 | 6 | 6 | 6 | _rf files |

### 2018-07 HSI Deliverables (6 duplicate folders - same as above)

---

## File Patterns Detected

### Priority 1: Reflectance Files (_rf)
```
Flight*_FL*_rf
```
**Example:** `Flight12_FL1_rf`, `Flight12_FL2_rf`

### Priority 2: Full Flight Files
```
Full_Flight*
```
**Example:** `Full_Flight3`, `Full_Flight4`

### Priority 3: Flight Line Files

#### Pattern 1: Simple FL-numbered (UNIFIED)
```
FL1, FL2, FL3, FL4, FL5, FL6, FL7, FL8
```
**Grouping:** All files → `unified.txt` (single order file for entire flight)

#### Pattern 2: Prefixed Flight-FL (SEPARATE)
```
Flight6_FL1, Flight6_FL2, Flight6_FL3, Flight6_FL4
```
**Grouping:** Each FL# → separate order file (1.txt, 2.txt, 3.txt, 4.txt)

#### Pattern 3: Flight-F + F*_FL* (UNIFIED)
```
Flight10_F1, Flight10_F2, ..., Flight10_F7
F10_FL1, F10_FL2, ..., F10_FL5
```
**Grouping:** All files → `unified.txt` (mixed patterns combined)

#### Pattern 4: FlightPath segments
```
flightPath8-1, flightPath8-2
fligthPath1-1 (typo variant)
```

### Excluded Patterns

**Directional files** (pre-mosaicked outputs):
```
East_FL, North_FL, South_FL, West_FL
```

---

## Priority System Implementation

### Decision Flow

```
1. Check for _rf files
   ├─ YES: Use _rf files
   │        + Include non-_rf if no _rf counterpart exists
   │        - Exclude non-_rf with _rf counterpart (avoid duplicates)
   └─ NO: Continue

2. Check for Full_Flight files  
   ├─ YES: Use ONLY Full_Flight files
   │        - Exclude all FL files
   └─ NO: Continue

3. Use FL-numbered files
   └─ Apply unified grouping for mixed naming patterns
      - Group Flight*_F* with F*_FL* → unified.txt
      - Group flightPath segments by path number
      - Exclude directional files (East_FL, etc.)
```

### Code Location

Implementation in:
```
/uas/hyperspectral_detector.py
  - get_files_for_processing()    [Lines 312-458]
  - Priority logic                [Lines 346-389]
  - Pattern matching              [Lines 399-435]
  - Unified grouping              [Lines 406-415]
```

---

## Verification

### How to Run Verification

```bash
cd /home/geodev/.local/share/QGIS/QGIS3/profiles/default/python/plugins/batch_mosaicker
python3 docs/verify_priority_system.py
```

### What It Checks

1. ✅ Correct priority level applied
2. ✅ All hyperspectral files detected
3. ✅ Proper file exclusions (directional files)
4. ✅ Unified grouping for mixed patterns
5. ✅ Smart fallback for mixed _rf/non-_rf folders

---

## Best Practices

### When Processing

1. **Always check console output** for priority level confirmation
2. **Review order files** before mosaicking to verify file selection
3. **Delete old order files** when reprocessing with new settings
4. **Keep _rf files** when available for best quality data

### File Organization

1. **Separate _rf files** if you want to process FL files instead
2. **Don't mix Full_Flight with FL files** unless intentional
3. **Document which priority** was used for each processing run
4. **Archive directional files** separately to avoid confusion

---

## Known Issues & Solutions

### Issue: FlightPath1 had missing segments
**Cause:** Only `fligthPath1-1_rf` existed, but `flightPath1-2` (no _rf) was excluded  
**Solution:** Smart fallback now includes non-_rf files when no _rf counterpart exists  
**Status:** ✅ Fixed

### Issue: Flight10 had multiple order files
**Cause:** `Flight10_F*` and `F10_FL*` were treated as separate flight lines  
**Solution:** Unified grouping maps both patterns to `unified.txt`  
**Status:** ✅ Fixed

### Issue: East_FL, North_FL files were processed
**Cause:** Directional files matched hyperspectral patterns  
**Solution:** Explicit exclusion filter for directional patterns  
**Status:** ✅ Fixed

### Issue: Single ENVI files created unreadable .tif outputs
**Cause:** Raw ENVI data was copied and renamed to .tif instead of converted  
**Solution:** Use `gdal.Translate()` to properly convert ENVI → GeoTIFF  
**Status:** ✅ Fixed

### Issue: Simple FL* files created separate order files
**Cause:** FL1, FL2, FL3, etc. were each treated as separate flight lines  
**Example:** Flight5 folder with 8 FL files created 8 separate order files (1.txt through 8.txt)  
**Solution:** Group all simple FL* pattern files into `unified.txt` for proper ordering  
**Status:** ✅ Fixed

---

## Documentation

- **Priority System:** See `PRIORITY_SYSTEM.md`
- **Verification Script:** See `verify_priority_system.py`
- **Code Implementation:** See `/uas/hyperspectral_detector.py`

---

**Report Generated:** 2026-05-10  
**System Version:** 2.1  
**Status:** ✅ All checks passed
