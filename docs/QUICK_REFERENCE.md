# Hyperspectral Detection - Quick Reference

## 📊 Summary at a Glance

**Your Data:**
- 📂 **222 hyperspectral files** detected
- 💾 **3.2 TB** total size
- ✈️ **55 flight folders** found
- ✅ **27 flights ready** for processing
- 🎯 **113 files** ready for mosaicking

---

## 🔍 What File Types Are Detected?

| Pattern | Count | Example | Auto-Detected |
|---------|-------|---------|---------------|
| `*_rf` | 176 | `Flight12_FL1_rf` | ✅ Yes |
| `FL{N}` | 17 | `FL1`, `FL2`, `FL3` | ✅ Yes |
| `Flight{N}_FL{N}` | 7 | `Flight6_FL1` | ✅ Yes |
| `{Direction}_FL` | 4 | `North_FL`, `East_FL` | ✅ Yes |
| `Full_Flight*` | 3 | `Full_Flight3` | ✅ Yes |
| `flightPath*` | 15 | `flightPath6-1` | ✅ Yes |

**Detection Criteria:**
- File size > 0.5 GB (configurable)
- Matches known hyperspectral patterns
- Excludes `.hdr` and `.aux.xml` files

---

## 🛩️ What Flight Folders Are Detected?

| Pattern Type | Count | Example | Metadata Extracted |
|--------------|-------|---------|-------------------|
| Sensor+Flight+DateTime | 16 | `100147_Flight1_2018_03_13_15_50_56` | Sensor ID, Flight, Date, Time |
| Flight Plan | 16 | `Flight_Plan_12` | Plan ID |
| Box+DateTime | 15 | `100173_box2_001_2018_05_09_17_40_45` | Sensor ID, Box, Sequence, Date, Time |
| FlightPath | 8 | `FlightPath6` | Path Number |

---

## 🚀 How to Use (3 Simple Steps)

### Step 1: Detect Everything
```python
from uas.uas_utils import get_hyperspectral_summary

summary = get_hyperspectral_summary('/media/geodev/Data34/HSI')
print(f"Found {summary['total_files']} files in {summary['total_flights']} flights")
```

### Step 2: Process a Specific Flight
```python
from uas.uas_utils import order_hyperspectral_folder

flight_path = '/media/geodev/Data34/HSI/2018-03/Hyperspectral_Deliverables/100147_Flight1_2018_03_13_15_50_56'
ordered_files = order_hyperspectral_folder(flight_path)

# ordered_files is grouped by FL number:
# {'1': [files for FL1], '2': [files for FL2], ...}
```

### Step 3: Mosaic
```python
from uas.uas_utils import mosaic_files

for fl_number, files in ordered_files.items():
    output_name = f"Flight1_FL{fl_number}"
    mosaic_files(files, output_path, output_name, fl_number)
```

---

## 📁 Your Data Structure

```
/media/geodev/Data34/HSI/
├── 2018-03/          (10 flights, ~40 FL files)
├── 2018-05/          (15 box missions)
├── 2018-07/          (7 flights, ~28 FL files)
├── 2018-12/          (10 flight plans, ~30 _rf files)
└── 2019-06/          (9 flight plans, ~27 _rf files)
```

---

## 🎯 Real Examples from Your Data

### Example 1: Multi-Line Flight (8 Flight Lines)
**Folder:** `100151_Flight5_2018_03_14_16_03_26`
```
FL1 → FL2 → FL3 → FL4 → FL5 → FL6 → FL7 → FL8
11GB  14GB  20GB  14GB  19GB  27GB  22GB  7GB
```

### Example 2: Named FL Pattern (Large Files)
**Folder:** `100152_Flight6_2018_03_14_17_44_15`
```
Flight6_FL1 (80GB) → Flight6_FL2 (74GB) → Flight6_FL3 (80GB) → Flight6_FL4 (77GB)
```

### Example 3: Reflectance Files (_rf)
**Folder:** `Flight_Plan_12`
```
Flight12_FL1_rf → Flight12_FL2_rf → Flight12_FL3_rf
```

### Example 4: Directional Coverage
**Folder:** `100147_Flight1_2018_03_13_15_50_56`
```
North_FL (65GB) + South_FL (70GB) + East_FL (4GB) + West_FL (6GB)
```

---

## ⚡ Advanced Features

### Automatic Sun Glint Minimization
Files are ordered based on reflectance analysis to minimize sun glint artifacts during mosaicking.

### Size-Based Detection
```python
# Detect files > 1 GB only
from uas.uas_utils import detect_and_order_hyperspectral_flights
detected = detect_and_order_hyperspectral_flights('/path', min_size_gb=1.0)
```

### Get Files for Specific Flight
```python
from hyperspectral_detector import get_files_for_processing

files = get_files_for_processing(flight_folder_path)
# Returns: {'1': [FL1_files], '2': [FL2_files], 'full': [Full_Flight], ...}
```

---

## 📋 By Collection Period

| Period | Flights | Files | Pattern Type | Status |
|--------|---------|-------|--------------|--------|
| 2018-03 | 10 | ~40 | Sensor_Flight_DateTime | ✅ Ready |
| 2018-05 | 15 | varies | Box_DateTime | ✅ Ready |
| 2018-07 | 7 | ~28 | Sensor_Flight_DateTime | ✅ Ready |
| 2018-12 | 10 | ~30 | Flight_Plan + _rf | ✅ Ready |
| 2019-06 | 9 | ~27 | Flight_Plan + _rf | ✅ Ready |

---

## 💡 Tips & Best Practices

1. **Start with detection:** Always run `get_hyperspectral_summary()` first
2. **Check file grouping:** Use `get_files_for_processing()` to see how files are grouped
3. **Process by flight:** Process one flight folder at a time
4. **Use existing tools:** The new detection integrates with existing `mosaic_files()` function
5. **Reflectance ordering:** Files are automatically ordered to minimize sun glint

---

## 🔧 Troubleshooting

**Q: Files not detected?**
- Check file size (must be > 0.5 GB by default)
- Verify file pattern matches known patterns
- Ensure files are not `.hdr` or `.aux.xml`

**Q: Flight folder not detected?**
- Check folder name matches one of 4 pattern types
- Verify folder contains hyperspectral files
- Try manual detection with `detect_flight_folder_pattern()`

**Q: How to detect smaller files?**
```python
# Use min_size_gb parameter
summary = get_hyperspectral_summary('/path', min_size_gb=0.1)
```

---

## 📞 Quick Commands Reference

```python
# Get everything
from uas.uas_utils import get_hyperspectral_summary
summary = get_hyperspectral_summary('/media/geodev/Data34/HSI')

# Detect all flights
from uas.uas_utils import detect_and_order_hyperspectral_flights
flights = detect_and_order_hyperspectral_flights('/media/geodev/Data34/HSI')

# Order one flight
from uas.uas_utils import order_hyperspectral_folder
ordered = order_hyperspectral_folder('/path/to/flight/folder')

# Get files ready for processing
from hyperspectral_detector import get_files_for_processing
files = get_files_for_processing('/path/to/flight/folder')
```

---

## ✅ What Works Now

- ✅ Detects 222 files across 55 flights
- ✅ Handles 6 different file naming patterns
- ✅ Recognizes 4 different folder structures
- ✅ Extracts metadata (date, time, IDs)
- ✅ Groups files by flight line (FL number)
- ✅ Orders files to minimize sun glint
- ✅ Ready for mosaicking with SAGA tools
- ✅ Processes 3.2 TB of data efficiently

---

## 🎉 Bottom Line

**27 flights (113 files) are ready for immediate processing!**

Your hyperspectral data structure is now fully understood and ready for automated batch mosaicking with reflectance-based ordering.
