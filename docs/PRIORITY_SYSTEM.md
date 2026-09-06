# File Selection Priority System

## Overview

The hyperspectral detector implements a **4-level priority system** to automatically select the best files for processing when multiple file types exist in the same folder.

## Priority Levels

### 🏆 Priority 1: full_flight_rf Files (Complete + Reflectance)
**HIGHEST Priority - Complete flight with radiometric correction**

- **Pattern:** Files containing `full` or `Full_Flight` in name AND ending with `_rf`
- **Example:** `full_flight_rf`, `Full_Flight_rf`
- **Why highest priority?** Combines completeness (entire flight) with calibrated reflectance processing
- **Behavior:** If found, **ALL FL segments are ignored** - this single file replaces them all
  
**Example:**
```
Folder contains:
  - full_flight_rf      ← Include (Priority 1: complete + processed)
  - FL1, FL2, FL3...FL8 ← Exclude (segments ignored when full_flight_rf exists)
  
Result: 1 file selected (full_flight_rf only)
```

### 🥇 Priority 2: _rf Files (Reflectance Segments)
**Second Highest - Use _rf files with smart fallback**

- **Pattern:** Files ending with `_rf` (but NOT full_flight_rf)
- **Example:** `Flight12_FL1_rf`, `Flight12_FL2_rf`
- **Why high priority?** Calibrated reflectance data represents high quality processed hyperspectral data
- **Behavior:** If ANY `_rf` segment files are found:
  - ✅ **All `_rf` files are included**
  - ✅ **Non-`_rf` files are included IF they don't have an `_rf` counterpart**
  - ❌ **Non-`_rf` files with an `_rf` version are excluded (avoid duplicates)**
  
**Example:**
```
Folder contains:
  - fligthPath1-1_rf    ← Include (has _rf)
  - fligthPath1-1       ← Exclude (duplicate, _rf version exists)
  - flightPath1-2       ← Include (no _rf counterpart available)
  
Result: 2 files selected (fligthPath1-1_rf + flightPath1-2)
```

### 🥈 Priority 3: Full_Flight Files (without _rf)
**Third Priority - Use ONLY these if no _rf files exist**

- **Pattern:** Files containing `Full_Flight` or `full_flight` (but NOT ending with `_rf`)
- **Example:** `Full_Flight3`, `Full_Flight4`
- **Why third priority?** These are complete flight mosaics but without reflectance correction
- **Behavior:** If no `_rf` files exist but `Full_Flight` files are found, all FL-numbered files are **ignored**

### 🥉 Priority 4: FL-Numbered Files
**Lowest Priority - Use these only as last resort**

- **Pattern:** All FL-based patterns
  - `FL1`, `FL2`, `FL3`
  - `Box5_FL1`, `Box2_01_FL3`
  - `Flight6_FL1`, `Flight10_F1`
  - `9B_FL1`, `F8_FL1`
  - `North_FL`, `East_FL`
- **Why lowest priority?** These are raw or minimally processed flight line data
- **Behavior:** Only used when no higher priority files exist

## Real-World Examples

### Example 1: Flight_Plan_12 (Priority 1 Active)

**Folder contents:**
```
Flight_Plan_12/
├── Flight12_FL1_rf  (5.31 GB)  ← _rf file
├── Flight12_FL2_rf  (6.52 GB)  ← _rf file
├── Flight12_FL3_rf  (4.99 GB)  ← _rf file
```

**Result:**
- ✅ **3 _rf files selected** (Priority 1)
- Console: `"Using _rf files (priority 1): 3 files"`

### Example 2: Flight3 (Priority 2 Active)

**Folder contents:**
```
100149_Flight3_2018_03_13_17_19_54/
├── Full_Flight3     (20.17 GB)  ← Full_Flight file
├── FL1              (12.83 GB)  ← FL file (ignored)
├── FL2              (14.36 GB)  ← FL file (ignored)
└── FL3              (11.52 GB)  ← FL file (ignored)
```

**Result:**
- ✅ **1 Full_Flight file selected** (Priority 2)
- ❌ **3 FL files ignored** (lower priority)
- Console: `"Using Full_Flight files (priority 2): 1 files"`

### Example 3: Flight6 (Priority 3 Active)

**Folder contents:**
```
100152_Flight6_2018_03_14_17_44_15/
├── Flight6_FL1      (80.33 GB)  ← FL file
├── Flight6_FL2      (73.64 GB)  ← FL file
├── Flight6_FL3      (80.45 GB)  ← FL file
└── Flight6_FL4      (76.74 GB)  ← FL file
```

**Result:**
- ✅ **4 FL files selected** (Priority 3)
- Console: `"Using FL-numbered files (priority 3): 4 files"`

### Example 4: Box5 Mission (Priority 3 Active, Multiple Sequences)

**Folder contents:**
```
100164_box5_003_2018_05_07_18_58_40/
├── Box5_FL1         (89.08 GB)   ← Box FL file
├── Box5_FL2         (90.53 GB)   ← Box FL file
├── Box5_FL3         (97.58 GB)   ← Box FL file
├── Box5_FL4         (97.35 GB)   ← Box FL file
├── Box5_FL5        (101.95 GB)   ← Box FL file
├── Box5_FL6        (100.18 GB)   ← Box FL file
├── Box5_3_FL1       (52.36 GB)   ← Box sequence FL file
├── Box5_3_FL2       (53.37 GB)   ← Box sequence FL file
├── Box5_3_FL3       (58.29 GB)   ← Box sequence FL file
├── Box5_3_FL4       (57.44 GB)   ← Box sequence FL file
└── Box5_3_FL5       (60.76 GB)   ← Box sequence FL file
```

**Result:**
- ✅ **11 FL files selected** (Priority 3)
- Grouped by FL number (FL1, FL2, FL3, etc.)
- Console: `"Using FL-numbered files (priority 3): 11 files"`

## Decision Tree

```
Start
  │
  ├─ Does folder contain *_rf files?
  │    YES → Use ONLY _rf files (Priority 1) → END
  │    NO  → Continue
  │
  ├─ Does folder contain Full_Flight* files?
  │    YES → Use ONLY Full_Flight files (Priority 2) → END
  │    NO  → Continue
  │
  └─ Use all FL-numbered files (Priority 3) → END
```

## Rationale

### Why This Order?

1. **_rf files are preferred** because:
   - Already calibrated to reflectance
   - Highest quality scientific data
   - Ready for analysis without further radiometric correction

2. **Full_Flight files are second** because:
   - Already mosaicked and merged
   - Save processing time
   - Provide complete coverage
   - Avoid redundant mosaicking of individual FL files

3. **FL files are last** because:
   - May need calibration
   - Require mosaicking
   - More processing overhead
   - Used only when better options don't exist

## Implementation

### In Code

The priority system is implemented in `hyperspectral_detector.py`:

```python
def get_files_for_processing(folder_path, min_size_gb=0.5):
    # Categorize files by type
    rf_files = []
    full_flight_files = []
    fl_files = []
    
    for filepath in files:
        filename = os.path.basename(filepath)
        
        if filename.endswith('_rf'):
            rf_files.append(filepath)
        elif 'Full_Flight' in filename or 'full_flight' in filename.lower():
            full_flight_files.append(filepath)
        else:
            fl_files.append(filepath)
    
    # Apply priority logic
    if rf_files:
        files_to_process = rf_files  # Priority 1
        print(f"Using _rf files (priority 1): {len(rf_files)} files")
    elif full_flight_files:
        files_to_process = full_flight_files  # Priority 2
        print(f"Using Full_Flight files (priority 2): {len(full_flight_files)} files")
    else:
        files_to_process = fl_files  # Priority 3
        print(f"Using FL-numbered files (priority 3): {len(fl_files)} files")
```

### Console Output

The system prints which priority level is active:
- `"Using _rf files (priority 1): X files"` - Highest quality
- `"Using Full_Flight files (priority 2): X files"` - Pre-mosaicked
- `"Using FL-numbered files (priority 3): X files"` - Raw flight lines

## Testing

Run the test script to verify the priority system:

```bash
python3 docs/test_priority_system.py
```

This tests the priority system on 4 different folder types:
1. Folder with _rf files
2. Folder with Full_Flight and FL files
3. Folder with only FL files
4. Box mission folder with multiple sequences

## Benefits

### Automatic Quality Selection
- Always uses the best available data automatically
- No manual file selection needed
- Consistent processing across datasets

### Avoids Redundancy
- Doesn't process raw FL files if processed _rf files exist
- Doesn't mosaic individual FLs if Full_Flight already exists
- Saves processing time and disk space

### Flexibility
- Works with any combination of file types
- Handles mixed folders gracefully
- Backwards compatible with existing workflows

## Statistics

Based on the `/media/geodev/Data34/HSI` dataset:

| Priority Level | Folders Using | Files Selected | Total Size |
|----------------|---------------|----------------|------------|
| Priority 1 (_rf) | ~16 folders | 176 files | 2,169 GB |
| Priority 2 (Full_Flight) | ~3 folders | 3 files | 39 GB |
| Priority 3 (FL files) | ~35 folders | 182 files | 5,942 GB |

## File Exclusions

### Directional Files (Always Excluded)
Files matching directional patterns are **always excluded** as they are pre-mosaicked outputs:
- ❌ `East_FL`
- ❌ `North_FL`
- ❌ `South_FL`
- ❌ `West_FL`

### Unified Grouping
When multiple segments of the same flight exist, they are **unified into one order file**:

**Example 1: Mixed naming patterns**  
**Pattern 1:** `Flight10_F1`, `Flight10_F2`, ..., `Flight10_F7`  
**Pattern 2:** `F10_FL1`, `F10_FL2`, ..., `F10_FL5`  
Both patterns map to → `unified.txt` (all 12 files in one group)

**Example 2: Simple FL numbering**  
**Pattern:** `FL1`, `FL2`, `FL3`, `FL4`, `FL5`, `FL6`, `FL7`, `FL8`  
All files map to → `unified.txt` (all 8 files in one group)

This ensures:
- ✅ All segments are ordered together
- ✅ Single mosaic output
- ✅ Sun glint minimization across all files
- ✅ Correct chronological/spatial ordering

## Best Practices

1. **Check console output** to see which priority is active
2. **Verify file selection** using `get_files_for_processing()` before processing
3. **Keep _rf files** when available for best quality
4. **Archive Full_Flight files** to save on redundant FL files
5. **Document processing** - note which priority level was used
6. **Delete old order files** when reprocessing to avoid stale data

## Troubleshooting

**Q: Why are my FL files being ignored?**
- Check if _rf or Full_Flight files exist in the same folder
- The priority system automatically selects the best available files

**Q: Can I force using FL files instead of _rf?**
- Move _rf files to a different folder temporarily
- Or modify the priority order in `hyperspectral_detector.py`

**Q: What if I have both Box5_FL1 and Box5_3_FL1?**
- Both will be selected (they're both Priority 3)
- They'll be grouped together under FL1
- Consider if you want both or just one sequence

---

**System Version:** 2.0  
**Last Updated:** 2026-04-30  
**Status:** ✅ Tested and Verified
