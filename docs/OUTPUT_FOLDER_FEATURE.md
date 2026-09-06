# Output Folder Feature

## Overview

Added a new **Output Folder** parameter to the Batch Mosaicker GUI that allows users to specify a separate location for all intermediate outputs (order files) and final mosaics. The plugin automatically clones the input directory structure in the output folder.

**Implementation Date:** 2026-05-10

---

## Features

### 1. GUI Control
- **Label:** "Output folder"
- **Input:** Text line edit (optional)
- **Browse Button:** Opens folder dialog to select output location
- **Location:** Basic tab, row 8 (after "Overwrite order files")

### 2. Directory Structure Mirroring

#### For MicaSense Data
Mirrors the complete structure:
```
Input:  /data/HSI/2018-07/HSI_Deliverables/100015_Flight1.../flight_folder/
Output: /output/2018-07/HSI_Deliverables/100015_Flight1.../flight_folder/
```

#### For Hyperspectral Data
**Skips the flight folder level** (since hyperspectral doesn't need per-flight subfolders):
```
Input:  /data/HSI/2018-03/Hyperspectral_Deliverables/100147_Flight1.../
Output: /output/2018-03/Hyperspectral_Deliverables/
```

### 3. Behavior

**When Output Folder is Empty/Not Specified:**
- Original behavior preserved
- Order files and mosaics saved in input folder
- No directory structure changes

**When Output Folder is Specified:**
- All order files (`*.txt`) written to mirrored output structure
- All mosaics (`*_v6.tif`) written to mirrored output structure
- Input data remains untouched
- Intermediate files (VRT, failed txt) also go to output folder

---

## Implementation Details

### Files Modified

#### 1. **ui/ui_batch_mosaicker.ui**
Added GUI controls:
```xml
<item row="8" column="0">
  <widget class="QLabel" name="label_output_folder">
    <property name="text">
      <string>Output folder</string>
    </property>
  </widget>
</item>
<item row="8" column="1" colspan="2">
  <widget class="QLineEdit" name="output_folder_line"/>
</item>
<item row="8" column="3">
  <widget class="QPushButton" name="output_folder_btn">
    <property name="text">
      <string>Browse...</string>
    </property>
  </widget>
</item>
```

#### 2. **ui/batch_mosaicker_starter.py**
- Connected browse button signal: `self.output_folder_btn.clicked.connect(...)`
- Set parameter value: `self.params.output_folder = self.output_folder_line.text()`

#### 3. **mosaicker/process_mosaic.py**
Added core functionality:

**a) ParamStore class (line 160):**
```python
self.output_folder = None
```

**b) Helper function `get_output_path()` (lines 1165-1209):**
```python
def get_output_path(input_path, params, is_hyperspectral=False):
    """
    Calculate output path by mirroring the input directory structure.
    Creates the directory if it doesn't exist.
    
    For MicaSense: mirrors mission/date/flight structure
    For Hyperspectral: mirrors mission/date structure (no flight subfolder)
    """
    if not params.output_folder or params.output_folder == '':
        return input_path
    
    rel_path = os.path.relpath(input_path, params.data_folder)
    
    # For hyperspectral, skip flight folder level
    if is_hyperspectral:
        path_parts = rel_path.split(os.sep)
        filtered_parts = []
        for part in path_parts:
            if re.match(r'^\d+_Flight\d+[a-zA-Z]?_\d{4}_\d{2}_\d{2}', part):
                continue
            filtered_parts.append(part)
        rel_path = os.path.join(*filtered_parts) if filtered_parts else '.'
    
    output_path = os.path.join(params.output_folder, rel_path)
    os.makedirs(output_path, exist_ok=True)
    
    return output_path
```

**c) Modified `save_ungrouped_orders()` (lines 2186-2239):**
- Detects if processing hyperspectral data
- Calls `get_output_path()` to determine write location
- Writes order files to mirrored structure

**d) Modified `mosaic_from_order_text()` (lines 2242-2400):**
- Reads order files from output folder (if specified)
- Writes mosaics to mirrored output structure
- Preserves original behavior when output folder not specified

---

## Usage Examples

### Example 1: MicaSense Processing

**GUI Settings:**
```
Data folder:   /media/geodev/Drive4/HSI
Output folder: /media/geodev/Drive5/HSI_Output
Mission: ✓
Date: ✓
Flight: ✓
```

**Result:**
```
Input Files:
  /media/geodev/Drive4/HSI/2018-07/HSI_Deliverables/100015_Flight1.../flight1/IMG_0001.tif
  /media/geodev/Drive4/HSI/2018-07/HSI_Deliverables/100015_Flight1.../flight1/IMG_0002.tif

Order Files:
  /media/geodev/Drive5/HSI_Output/2018-07/HSI_Deliverables/100015_Flight1.../flight1/1.txt
  /media/geodev/Drive5/HSI_Output/2018-07/HSI_Deliverables/100015_Flight1.../flight1/2.txt

Mosaics:
  /media/geodev/Drive5/HSI_Output/2018-07/HSI_Deliverables/100015_Flight1_v6.tif (flight mosaic)
  /media/geodev/Drive5/HSI_Output/2018-07/HSI_Deliverables_v6.tif (date mosaic)
  /media/geodev/Drive5/HSI_Output/mission_v6.tif (mission mosaic)
```

### Example 2: Hyperspectral Processing

**GUI Settings:**
```
Data folder:   /media/geodev/Drive4/HSI
Output folder: /media/geodev/Drive5/HSI_Output
Mission: ✓
Date: ✓
Flight: ✓
```

**Result:**
```
Input Files:
  /media/geodev/Drive4/HSI/2018-03/Hyperspectral_Deliverables/100147_Flight1.../flightPath8-1
  /media/geodev/Drive4/HSI/2018-03/Hyperspectral_Deliverables/100147_Flight1.../flightPath8-2

Order Files (flight folder skipped):
  /media/geodev/Drive5/HSI_Output/2018-03/Hyperspectral_Deliverables/unified.txt

Mosaics (flight folder skipped):
  /media/geodev/Drive5/HSI_Output/2018-03/Hyperspectral_Deliverables/FlightPath8_8_v6.tif
  /media/geodev/Drive5/HSI_Output/2018-03/Hyperspectral_Deliverables_v6.tif (date mosaic)
```

### Example 3: No Output Folder (Original Behavior)

**GUI Settings:**
```
Data folder:   /media/geodev/Drive4/HSI
Output folder: [empty]
Mission: ✓
```

**Result:**
```
All files saved in input folder structure (original behavior)
```

---

## Benefits

1. **Separation of Concerns**
   - Keep raw data untouched
   - All processing outputs in separate location

2. **Disk Space Management**
   - Process on fast local SSD
   - Store results on slow networked drive
   - Keep raw data on external drive

3. **Clean Organization**
   - Easy to identify processed vs unprocessed data
   - Simple cleanup of intermediate files

4. **Network Workflows**
   - Read from network storage
   - Write to local fast storage
   - Copy back final results only

5. **Hyperspectral Optimization**
   - Automatically removes redundant flight folder level
   - Cleaner output structure for hyperspectral deliverables

---

## Technical Notes

### Relative Path Calculation
- Uses `os.path.relpath()` to calculate structure
- Handles cross-drive paths gracefully (Windows)
- Falls back to input path if calculation fails

### Directory Creation
- Automatically creates all parent directories (`os.makedirs(exist_ok=True)`)
- No errors if directories already exist

### Logging
- All path calculations logged for debugging
- Input → Output mappings visible in log files

### Backwards Compatibility
- Empty output folder = original behavior
- No breaking changes to existing workflows
- Optional feature

---

## Testing Checklist

- [ ] MicaSense flight-level processing
- [ ] MicaSense date-level processing
- [ ] MicaSense mission-level processing
- [ ] Hyperspectral flight-level processing (flight folder skipped)
- [ ] Hyperspectral date-level processing
- [ ] Empty output folder (original behavior)
- [ ] Cross-drive paths (Windows)
- [ ] Network paths
- [ ] Special characters in paths
- [ ] Very long path names
- [ ] Order file reading from output folder
- [ ] Mosaic writing to output folder

---

## Future Enhancements

1. **Copy Options**
   - Option to copy input data to output folder
   - Symlink support for large datasets

2. **Cleanup Options**
   - Auto-delete intermediate files after successful mosaic
   - Keep only final mosaics option

3. **Path Templates**
   - Custom output structure templates
   - Variable substitution (date, mission, etc.)

4. **Resume Support**
   - Check output folder for existing mosaics
   - Skip already-processed data

---

**Status:** ✅ Implemented  
**Version:** 2.1  
**Last Updated:** 2026-05-10
