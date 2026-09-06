# Hyperspectral Data Detection Summary
## Updated Batch Mosaicker Script Analysis

**Date:** 2026-04-30  
**Root Path:** `/media/geodev/Data34/HSI`  
**Total Data Size:** 3.2 TB (3,223.25 GB)

---

## 📊 OVERALL STATISTICS

- **Total Hyperspectral Files Detected:** 222 files
- **Total Flight Folders Detected:** 55 folders
- **Flights Ready for Processing:** 27 flights
- **Files Ready for Mosaicking:** 113 files
- **Total Storage Size:** 3,223.25 GB (~3.2 TB)

---

## 🔍 FILE PATTERNS DETECTED

### 1. Reflectance Files (_rf pattern)
- **Count:** 176 files
- **Total Size:** 2,169.88 GB
- **Pattern:** Files ending with `_rf` (no extension)
- **Examples:**
  - `Flight12_FL1_rf` (varies per flight)
  - `full_flight_rf` (42.52 GB)
  - `flightPath6-1_rf` (15.16 GB)

### 2. FL-Numbered Files
- **Count:** 17 files
- **Total Size:** 251.83 GB
- **Pattern:** `FL1`, `FL2`, `FL3`, etc.
- **Examples:**
  - `FL1` (12.83 GB)
  - `FL2` (14.36 GB)
  - `FL3` (11.52 GB)

### 3. Flight_FL Pattern Files
- **Count:** 7 files
- **Total Size:** 397.81 GB
- **Pattern:** `Flight6_FL1`, `Flight6_FL2`, etc.
- **Examples:**
  - `Flight6_FL1` (80.33 GB)
  - `Flight6_FL2` (73.64 GB)
  - `Flight6_FL3` (80.45 GB)

### 4. Direction-Based FL Files
- **Count:** 4 files
- **Total Size:** 145.64 GB
- **Pattern:** `North_FL`, `South_FL`, `East_FL`, `West_FL`
- **Examples:**
  - `North_FL` (64.95 GB)
  - `South_FL` (70.36 GB)
  - `East_FL` (4.20 GB)

### 5. Full Flight Files
- **Count:** 3 files
- **Total Size:** 39.42 GB
- **Pattern:** Contains "Full_Flight"
- **Examples:**
  - `Full_Flight3` (20.17 GB)
  - `Full_Flight2` (6.05 GB)
  - `Full_Flight4` (13.20 GB)

### 6. FlightPath Files
- **Count:** 15 files
- **Total Size:** 218.67 GB
- **Pattern:** Contains "flightPath" + number
- **Examples:**
  - `flightPath6-1` (15.16 GB)
  - `flightPath7-2` (14.66 GB)

---

## 🛩️ FLIGHT FOLDER PATTERNS DETECTED

### Pattern 1: Sensor ID + Flight + DateTime
**Format:** `{SensorID}_Flight{N}_{YYYY}_{MM}_{DD}_{HH}_{MM}_{SS}`  
**Count:** 16 folders  
**Example:** `100147_Flight1_2018_03_13_15_50_56`

**Detected Metadata:**
- Sensor ID: `100147`
- Flight Name: `Flight1`
- Date: `2018-03-13`
- Time: `15:50:56`

**Sample Flights:**
1. `100147_Flight1_2018_03_13_15_50_56` - 4 FL files
2. `100148_Flight2_2018_03_13_16_41_16` - 3 FL files
3. `100149_Flight3_2018_03_13_17_19_54` - 4 FL files
4. `100151_Flight5_2018_03_14_16_03_26` - 9 FL files (FL1-FL8 + Full_Flight)
5. `100152_Flight6_2018_03_14_17_44_15` - 4 FL files (Flight6_FL1-FL4)

### Pattern 2: Flight Plan
**Format:** `Flight_Plan_{ID}`  
**Count:** 16 folders  
**Examples:**
- `Flight_Plan_12` - 5 files (Flight12_FL1_rf, Flight12_FL2_rf, Flight12_FL3_rf)
- `Flight_Plan_11B` - 6 files
- `Flight_Plan_8A` - 2 files

### Pattern 3: Box + DateTime
**Format:** `{SensorID}_box{N}_{Seq}_{YYYY}_{MM}_{DD}_{HH}_{MM}_{SS}`  
**Count:** 15 folders  
**Example:** `100173_box2_001_2018_05_09_17_40_45`

**Detected Metadata:**
- Sensor ID: `100173`
- Box Number: `2`
- Sequence: `001`
- Date: `2018-05-09`
- Time: `17:40:45`

### Pattern 4: FlightPath
**Format:** `FlightPath{N}`  
**Count:** 8 folders  
**Examples:** `FlightPath1`, `FlightPath6`, `FlightPath7`

---

## 📁 DETAILED FLIGHT EXAMPLES

### Example 1: Standard Flight with Multiple FL Lines
**Folder:** `100151_Flight5_2018_03_14_16_03_26`  
**Type:** Sensor + Flight + DateTime  
**Date:** 2018-03-14  
**Flight Lines:** 8 (FL1 through FL8)

| Flight Line | File Name | Size (GB) |
|-------------|-----------|-----------|
| FL1 | FL1 | 11.15 |
| FL2 | FL2 | 13.91 |
| FL3 | FL3 | 19.84 |
| FL4 | FL4 | 14.20 |
| FL5 | FL5 | 18.79 |
| FL6 | FL6 | 27.20 |
| FL7 | FL7 | 21.89 |
| FL8 | FL8 | 6.73 |

### Example 2: Flight with Named FL Pattern
**Folder:** `100152_Flight6_2018_03_14_17_44_15`  
**Type:** Sensor + Flight + DateTime  
**Date:** 2018-03-14  
**Flight Lines:** 4

| Flight Line | File Name | Size (GB) |
|-------------|-----------|-----------|
| FL1 | Flight6_FL1 | 80.33 |
| FL2 | Flight6_FL2 | 73.64 |
| FL3 | Flight6_FL3 | 80.45 |
| FL4 | Flight6_FL4 | 76.74 |

### Example 3: Flight Plan with _rf Pattern
**Folder:** `Flight_Plan_12`  
**Type:** Flight Plan  
**Flight Lines:** 3

| Flight Line | File Name | Size (GB) |
|-------------|-----------|-----------|
| FL1 | Flight12_FL1_rf | ~varies |
| FL2 | Flight12_FL2_rf | ~varies |
| FL3 | Flight12_FL3_rf | ~varies |

### Example 4: Flight with Full_Flight File
**Folder:** `100147_Flight1_2018_03_13_15_50_56`  
**Type:** Sensor + Flight + DateTime  
**Contains:** Direction-based FL files + Full Flight

| Type | File Name | Size (GB) |
|------|-----------|-----------|
| Direction | North_FL | 64.95 |
| Direction | South_FL | 70.36 |
| Direction | East_FL | 4.20 |
| Direction | West_FL | 6.13 |

---

## ✅ UPDATED BATCH MOSAICKER CAPABILITIES

### New Detection Features
1. **Multiple File Pattern Support:**
   - ✓ Files ending with `_rf`
   - ✓ FL-numbered files (`FL1`, `FL2`, etc.)
   - ✓ Named FL pattern (`Flight6_FL1`)
   - ✓ Direction-based (`North_FL`, `East_FL`, etc.)
   - ✓ Full_Flight files
   - ✓ FlightPath files

2. **Advanced Flight Folder Detection:**
   - ✓ Sensor ID + Flight + DateTime pattern
   - ✓ Flight_Plan_{ID} pattern
   - ✓ Box + DateTime pattern
   - ✓ FlightPath pattern

3. **Automatic Metadata Extraction:**
   - ✓ Flight date and time
   - ✓ Sensor ID
   - ✓ Flight name/number
   - ✓ Box number and sequence

4. **Size-Based Filtering:**
   - ✓ Detects files >0.5 GB by default
   - ✓ Configurable minimum size threshold
   - ✓ Skips header files (.hdr, .aux.xml)

---

## 🚀 PROCESSING WORKFLOW

### Step 1: Detection
```python
from uas.uas_utils import detect_and_order_hyperspectral_flights

detected = detect_and_order_hyperspectral_flights('/media/geodev/Data34/HSI')
```

### Step 2: Get Summary
```python
from uas.uas_utils import get_hyperspectral_summary

summary = get_hyperspectral_summary('/media/geodev/Data34/HSI')
print(f"Total files: {summary['total_files']}")
print(f"Total size: {summary['total_size_gb']} GB")
```

### Step 3: Order Files (Minimize Sun Glint)
```python
from uas.uas_utils import order_hyperspectral_folder

folder = '/media/geodev/Data34/HSI/2018-03/Hyperspectral_Deliverables/100147_Flight1_2018_03_13_15_50_56'
ordered = order_hyperspectral_folder(folder)
```

### Step 4: Mosaic
```python
from uas.uas_utils import mosaic_files

for fl_num, files in ordered.items():
    mosaic_files(files, output_path, output_name, fl_num)
```

---

## 📋 FILES BY LOCATION

### 2018-03 Collection
- **Location:** `/media/geodev/Data34/HSI/2018-03/Hyperspectral_Deliverables/`
- **Flights:** 10 flights (Flight1 - Flight10)
- **Pattern:** Sensor_Flight_DateTime
- **Total Files:** ~40+ FL files

### 2018-05 Collection
- **Location:** `/media/geodev/Data34/HSI/2018-05/Deliverables/`
- **Flights:** 15 box missions
- **Pattern:** Box_DateTime
- **Total Files:** Varies

### 2018-07 Collection
- **Location:** `/media/geodev/Data34/HSI/2018-07/Deliverables/`
- **Flights:** 7 flights
- **Pattern:** Sensor_Flight_DateTime
- **Total Files:** ~28+ FL files

### 2018-12 Collection
- **Location:** `/media/geodev/Data34/HSI/2018-12/Deliverables/`
- **Flights:** 10 flight plans
- **Pattern:** Flight_Plan_{ID}
- **Total Files:** ~30+ _rf files

### 2019-06 Collection
- **Location:** `/media/geodev/Data34/HSI/2019-06/HSI_Deliverables/`
- **Flights:** 9 flight plans
- **Pattern:** Flight_Plan_{ID}
- **Total Files:** ~27+ _rf files

---

## 🎯 KEY FINDINGS

### ✅ Successfully Detected:
1. **222 hyperspectral files** totaling **3.2 TB**
2. **55 flight folders** across 5 collection periods
3. **4 different folder naming patterns**
4. **6 different file naming patterns**
5. **27 flights ready** for immediate processing

### 🔧 Undetected Structures:
- **10 folders** with non-standard naming (FlightPath folders without direct files)
- These are parent directories containing sub-folders with actual data

### 💡 Recommendations:
1. Use `detect_and_order_hyperspectral_flights()` for automatic discovery
2. Files are automatically grouped by flight line (FL number)
3. Ordering minimizes sun glint using reflectance analysis
4. Ready for direct mosaicking with existing SAGA tools

---

## 📝 UPDATED CODE FILES

### New Files Created:
1. **`hyperspectral_detector.py`** - Core detection logic
   - File pattern matching
   - Folder pattern detection
   - Metadata extraction
   - File grouping utilities

### Modified Files:
2. **`uas_utils.py`** - Enhanced with new functions:
   - `detect_and_order_hyperspectral_flights()` - Main detection function
   - `order_hyperspectral_folder()` - Order files in a folder
   - `get_hyperspectral_summary()` - Get summary statistics
   - `save_hyperspectral_orders()` - Save ordering to text files
   - `order_list_of_files_hyperspectral()` - Advanced ordering logic

---

## 🎉 CONCLUSION

The updated batch mosaicker script can now:
- ✅ **Automatically detect** 222 hyperspectral files in 55 flights
- ✅ **Recognize** multiple file naming patterns (_rf, FL#, Flight#_FL#, etc.)
- ✅ **Extract metadata** from folder names (date, time, sensor ID, flight ID)
- ✅ **Group files** by flight line for organized processing
- ✅ **Order files** based on reflectance to minimize sun glint
- ✅ **Process 3.2 TB** of hyperspectral data efficiently

**Processing Status:** 27 flights (113 files) ready for immediate mosaicking!
