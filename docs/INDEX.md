# Hyperspectral Detection System - Documentation Index

**Last Updated:** 2026-04-30  
**Version:** 2.0 with Priority System  
**Coverage:** 361 files (8.2 TB) - 91% detection rate

---

## 📖 Quick Navigation

### Getting Started
1. **[README.md](README.md)** - START HERE
   - Overview of the detection system
   - File selection priority system (3 levels)
   - Quick start examples
   - Summary statistics

### Understanding the Priority System
2. **[PRIORITY_SYSTEM.md](PRIORITY_SYSTEM.md)** - IMPORTANT
   - Detailed explanation of 3-level priority
   - Real-world examples with actual data
   - Decision tree and rationale
   - Test results and verification

### Data Analysis & Findings
3. **[HSI_DETECTION_SUMMARY.md](HSI_DETECTION_SUMMARY.md)** - Initial Analysis
   - Original detection of 222 files (3.2 TB)
   - 6 file patterns identified
   - Flight folder structure analysis
   - Collection period breakdown

4. **[HSI_UPDATED_SUMMARY.md](HSI_UPDATED_SUMMARY.md)** - Updated Findings
   - Discovery of 139 additional files (+5 TB)
   - 5 new patterns added (Box missions, etc.)
   - Final total: 361 files (8.2 TB)
   - Before/after comparison

### Quick Reference
5. **[QUICK_REFERENCE.md](QUICK_REFERENCE.md)** - Cheat Sheet
   - Statistics at a glance
   - File pattern examples
   - 3-step usage guide
   - Troubleshooting tips

### Testing
6. **[test_priority_system.py](test_priority_system.py)** - Verification Script
   - Tests priority system on real data
   - 4 test cases with different folder types
   - Validates file selection logic

---

## 🎯 File Selection Priority

### **Priority 1:** _rf Files (Reflectance) 🥇
- **Use when:** Present in folder
- **Effect:** ALL other files ignored
- **Example:** `Flight12_FL1_rf`
- **Files:** 176 files (2.2 TB)

### **Priority 2:** Full_Flight Files 🥈
- **Use when:** No _rf files exist
- **Effect:** FL files ignored
- **Example:** `Full_Flight3`
- **Files:** 3 files (39 GB)

### **Priority 3:** FL-Numbered Files 🥉
- **Use when:** No _rf or Full_Flight
- **Effect:** All FL patterns used
- **Examples:** `FL1`, `Box5_FL1`, `Flight6_FL1`
- **Files:** 182 files (5.9 TB)

---

## 📊 Key Statistics

| Metric | Value |
|--------|-------|
| Total Files Detected | 361 files |
| Total Data Size | 8.2 TB (8,151 GB) |
| Flight Folders | 55 folders |
| Flights Ready | 44 flights |
| Files Ready | 252 files |
| Detection Coverage | ~91% |
| File Patterns | 11 patterns |
| Folder Patterns | 4 patterns |

---

## 🗂️ File Patterns Detected (11 Total)

### Reflectance Files
- `*_rf` - 176 files, 2.2 TB

### Flight Line Patterns
- `FL{N}` - 17 files, 252 GB
- `Flight{N}_FL{N}` - 7 files, 398 GB
- `Flight{N}_F{N}` - 7 files, 184 GB (F not FL!)
- `F{N}_FL{N}` - varies

### Box Mission Patterns
- `Box{N}_FL{N}` - 6 files, 577 GB
- `Box{N}_{Seq}_FL{N}` - 97 files, 3.7 TB ⭐ Largest!

### Direction & Special
- `{Direction}_FL` - 4 files, 146 GB (North, East, South, West)
- `Full_Flight*` - 3 files, 39 GB
- `flightPath*` - 15 files, 219 GB
- `{ID}_FL{N}` - 3 files, 162 GB

---

## 🛩️ Folder Pattern Types (4 Total)

### 1. Sensor + Flight + DateTime
- **Pattern:** `{SensorID}_Flight{N}_{YYYY}_{MM}_{DD}_{HH}_{MM}_{SS}`
- **Example:** `100147_Flight1_2018_03_13_15_50_56`
- **Count:** 16 folders
- **Metadata:** Sensor ID, Flight name, Date, Time

### 2. Flight Plan
- **Pattern:** `Flight_Plan_{ID}`
- **Example:** `Flight_Plan_12`
- **Count:** 16 folders
- **Metadata:** Plan ID

### 3. Box + DateTime
- **Pattern:** `{SensorID}_box{N}_{Seq}_{YYYY}_{MM}_{DD}_{HH}_{MM}_{SS}`
- **Example:** `100173_box2_001_2018_05_09_17_40_45`
- **Count:** 15 folders
- **Metadata:** Sensor ID, Box number, Sequence, Date, Time

### 4. FlightPath
- **Pattern:** `FlightPath{N}`
- **Example:** `FlightPath6`
- **Count:** 8 folders
- **Metadata:** Path number

---

## 💻 Code Usage

### Get Summary
```python
from uas.uas_utils import get_hyperspectral_summary
summary = get_hyperspectral_summary('/media/geodev/Data34/HSI')
```

### Detect Flights
```python
from uas.uas_utils import detect_and_order_hyperspectral_flights
flights = detect_and_order_hyperspectral_flights('/media/geodev/Data34/HSI')
```

### Order Files (Priority Applied Automatically)
```python
from uas.uas_utils import order_hyperspectral_folder
ordered = order_hyperspectral_folder('/path/to/flight/folder')
```

### Process Files
```python
from uas.uas_utils import mosaic_files
for fl_num, files in ordered.items():
    mosaic_files(files, output_path, f"Flight_FL{fl_num}", fl_num)
```

---

## 📚 Reading Order

### For New Users
1. README.md - Understand the system
2. PRIORITY_SYSTEM.md - Learn the priority logic
3. QUICK_REFERENCE.md - Get started quickly

### For Data Analysis
1. HSI_DETECTION_SUMMARY.md - Original findings
2. HSI_UPDATED_SUMMARY.md - Complete picture
3. QUICK_REFERENCE.md - Statistics summary

### For Testing
1. test_priority_system.py - Run verification
2. PRIORITY_SYSTEM.md - Understand expected results

---

## 🔧 Implementation Files

### Core Detection
- `../uas/hyperspectral_detector.py` - Pattern matching and file detection
- `../uas/uas_utils.py` - Processing and ordering functions

### Documentation
- All `.md` files in this folder
- Test script for verification

---

## ✅ Checklist for Using This System

- [ ] Read README.md for overview
- [ ] Understand priority system (PRIORITY_SYSTEM.md)
- [ ] Run test_priority_system.py to verify setup
- [ ] Check which priority level applies to your data
- [ ] Use get_hyperspectral_summary() to survey data
- [ ] Process using order_hyperspectral_folder()
- [ ] Monitor console output for priority messages

---

## 🎉 Success Criteria

Your system is working correctly when:
- ✅ Console shows priority level being used
- ✅ Only highest priority files are selected
- ✅ File counts match expectations
- ✅ Grouping by FL number works correctly
- ✅ Test script passes all 4 test cases

---

## 📞 Support & Troubleshooting

**Q: Which file should I read first?**
- Start with README.md for overview

**Q: How do I know which priority is being used?**
- Check console output: "Using X files (priority N)"

**Q: Why are my files being ignored?**
- Higher priority files exist - see PRIORITY_SYSTEM.md

**Q: How do I test the system?**
- Run: `python3 test_priority_system.py`

**Q: Can I change the priority order?**
- Yes, modify get_files_for_processing() in hyperspectral_detector.py

---

**Documentation Version:** 2.0  
**Priority System:** ✅ Implemented and Tested  
**Total Documentation:** 6 files + 1 test script  
**Ready for Production:** ✅ Yes
