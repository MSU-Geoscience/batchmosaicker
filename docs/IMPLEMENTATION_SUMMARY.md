# Output Folder Feature - Implementation Summary

## ✅ Changes Completed

### 1. GUI Updates
**File:** `ui/ui_batch_mosaicker.ui`
- ✅ Added "Output folder" label
- ✅ Added output folder line edit control  
- ✅ Added "Browse..." button

### 2. Python Backend
**Files Modified:**

#### `ui/batch_mosaicker_starter.py`
- ✅ Line 100-102: Connected browse button signal
- ✅ Line 529: Set `params.output_folder` from GUI input

#### `mosaicker/process_mosaic.py`
- ✅ Line 160: Added `self.output_folder = None` to ParamStore
- ✅ Lines 1165-1209: Added `get_output_path()` helper function
- ✅ Lines 2186-2239: Modified `save_ungrouped_orders()` to use output folder
- ✅ Lines 2253-2256: Modified `mosaic_from_order_text()` to read from output folder
- ✅ Lines 2366-2371: Modified output path determination for mosaics

---

## ⚠️ Action Required

### Regenerate UI Python File

The `.ui` file was updated but the Python file needs regeneration. Run:

```bash
cd /home/geodev/.local/share/QGIS/QGIS3/profiles/default/python/plugins/batch_mosaicker

# Try one of these commands:
pyuic5 ui/ui_batch_mosaicker.ui -o ui/ui_batch_mosaicker.py
# OR
python3 -m PyQt5.uic.pyuic ui/ui_batch_mosaicker.ui -o ui/ui_batch_mosaicker.py
# OR
qgis_pyuic ui/ui_batch_mosaicker.ui -o ui/ui_batch_mosaicker.py
```

**Alternative:** Manually add to `ui/ui_batch_mosaicker.py`:
```python
# Around line 180-200 (after overwrite_order_chk)
self.label_output_folder = QtWidgets.QLabel(self.input_output_tab)
self.label_output_folder.setObjectName("label_output_folder")
self.gridLayout.addWidget(self.label_output_folder, 8, 0, 1, 1)

self.output_folder_line = QtWidgets.QLineEdit(self.input_output_tab)
self.output_folder_line.setObjectName("output_folder_line")
self.gridLayout.addWidget(self.output_folder_line, 8, 1, 1, 2)

self.output_folder_btn = QtWidgets.QPushButton(self.input_output_tab)
self.output_folder_btn.setObjectName("output_folder_btn")
self.gridLayout.addWidget(self.output_folder_btn, 8, 3, 1, 1)

# In retranslateUi() method:
self.label_output_folder.setText(_translate("BatchMosaickerDialog", "Output folder"))
self.output_folder_btn.setText(_translate("BatchMosaickerDialog", "Browse..."))
```

---

## 🔧 How It Works

### Directory Structure Cloning

**MicaSense (RGB/Multispectral):**
```
Input:  /data/2018-07/HSI_Deliverables/Flight1/flight_folder/
Output: /output/2018-07/HSI_Deliverables/Flight1/flight_folder/
```
→ Complete structure mirrored

**Hyperspectral:**
```
Input:  /data/2018-03/Hyperspectral_Deliverables/100147_Flight1_2018_03_13_15_50_56/
Output: /output/2018-03/Hyperspectral_Deliverables/
```
→ **Flight folder skipped** (hyperspectral doesn't need per-flight subfolders in output)

### File Outputs

**When Output Folder Specified:**
- Order files (`*.txt`) → Output folder structure
- Mosaics (`*_v6.tif`) → Output folder structure
- Failed files (`failed_*.txt`) → Output folder structure
- VRT files (`*.vrt`) → Output folder structure

**When Output Folder Empty:**
- Everything goes to input folder (original behavior)

---

## 🧪 Testing Steps

1. **Reload QGIS plugin** after UI regeneration
2. **Test MicaSense:**
   - Set data folder
   - Set output folder
   - Check "Flight", "Date", "Mission"
   - Run processing
   - Verify structure mirrored correctly

3. **Test Hyperspectral:**
   - Set data folder (e.g., `/media/geodev/Seagate Expansion Drive4/HSI`)
   - Set output folder
   - Check "Flight", "Date", "Mission"
   - Run processing
   - Verify **flight folder level is skipped** in output

4. **Test Empty Output:**
   - Leave output folder empty
   - Verify original behavior (files in input folder)

---

## 📋 Code Flow

### Ordering Phase
```python
save_ungrouped_orders(path, ...)
  → Detects if hyperspectral
  → get_output_path(path, params, is_hyperspectral=True/False)
  → Writes order files to output folder
```

### Mosaicking Phase
```python
mosaic_from_order_text(curr_path, ...)
  → Detects hyperspectral pattern in folder name
  → get_output_path(curr_path, params, is_hyperspectral=True/False)
  → Reads order files from output folder
  → Writes mosaics to output folder
```

### Helper Function Logic
```python
get_output_path(input_path, params, is_hyperspectral):
  if not params.output_folder:
    return input_path  # Use original location
  
  rel_path = relpath(input_path, params.data_folder)
  
  if is_hyperspectral:
    # Remove flight folder level (e.g., 100147_Flight1_*)
    filter out parts matching: ^\d+_Flight\d+[a-zA-Z]?_\d{4}_\d{2}_\d{2}
  
  output_path = join(params.output_folder, rel_path)
  makedirs(output_path, exist_ok=True)
  return output_path
```

---

## 📝 Documentation

- **Feature Documentation:** `docs/OUTPUT_FOLDER_FEATURE.md`
- **Implementation Summary:** This file
- **Priority System:** `docs/PRIORITY_SYSTEM.md` (unchanged)
- **HSI Folder Analysis:** `docs/HSI_FOLDER_ANALYSIS.md` (unchanged)

---

## ✅ Verification

After UI regeneration and plugin reload, verify:
- [ ] Output folder control visible in GUI
- [ ] Browse button works
- [ ] Order files written to output folder
- [ ] Mosaics written to output folder
- [ ] Hyperspectral skips flight folder in output
- [ ] MicaSense mirrors complete structure
- [ ] Empty output folder preserves original behavior
- [ ] Logging shows input → output path mappings

---

**Implementation Date:** 2026-05-10  
**Status:** ✅ Code Complete - UI Regeneration Needed  
**Next Step:** Regenerate `ui/ui_batch_mosaicker.py` from `.ui` file
