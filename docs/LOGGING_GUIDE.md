# Hyperspectral Mosaicking Logging Guide

## Overview
A comprehensive logging system has been added to track and debug hyperspectral mosaicking operations.

## Log File Location
Logs are automatically saved to:
```
/home/geodev/.local/share/QGIS/QGIS3/profiles/default/python/plugins/batch_mosaicker/logs/
```

Each run creates a new log file with timestamp:
```
mosaic_YYYYMMDD_HHMMSS.log
```

## Log Format
Each log entry includes:
- **Timestamp**: When the event occurred
- **Logger name**: `hyperspectral_mosaic`
- **Level**: DEBUG, INFO, WARNING, ERROR
- **Location**: `[filename:line_number]`
- **Message**: Detailed description

Example:
```
2026-05-01 21:05:06,508 - hyperspectral_mosaic - INFO - [mosaic_files.py:799] - Single file - copying directly: /path/to/file_rf
```

## Key Changes Made

### 1. Text File Exclusion
**Problem**: readme.txt and other text files were being detected as hyperspectral files
**Fix**: Added exclusion list in `is_hyperspectral_file()`:
- `.txt`, `.md`, `.log`, `.csv`, `.xml`, `.json`
- `.hdr`, `.aux.xml`, `.yaml`, `.yml`, `.ini`
- `.pdf`, `.doc`, `.docx`, `.xls`, `.xlsx`

### 2. Enhanced File Validation
**Added checks**:
- File existence validation before processing
- File size verification (minimum 0.5 GB)
- Pattern matching with detailed logging

### 3. Mosaicking Process Logging
Tracks:
- Single file copy operations
- GDAL merge for multi-file hyperspectral data
- SAGA mosaicking for RGB/multispectral
- Command execution and result codes
- Success/failure states

## How to Debug Issues

### Step 1: Run Mosaicking
Run the mosaicking process in QGIS as usual.

### Step 2: Find the Latest Log
```bash
ls -lhtr /home/geodev/.local/share/QGIS/QGIS3/profiles/default/python/plugins/batch_mosaicker/logs/
```

### Step 3: View Errors
```bash
# View all ERROR messages
grep "ERROR" /path/to/latest_log.log

# View specific function
grep "\[mosaic_files\]" /path/to/latest_log.log

# View last 100 lines
tail -100 /path/to/latest_log.log
```

### Step 4: Common Issues

#### Issue: "Source file does not exist"
**Meaning**: Order file contains invalid file paths
**Check**: Look for the file path in the error and verify it exists

#### Issue: "X files do not exist"
**Meaning**: Multiple invalid files in the order
**Check**: The log shows the first 5 invalid files - verify they exist

#### Issue: "GDAL merge result code: 1"
**Meaning**: GDAL merge command failed
**Check**: 
- Verify GDAL is installed: `gdal_merge.py --version`
- Check file permissions
- Verify disk space

#### Issue: "Failed to mosaic hyperspectral files"
**Meaning**: Mosaic output wasn't created
**Check**:
- Previous error messages in log
- SAGA/GDAL installation
- File format compatibility

## Viewing Logs in Real-Time

### Terminal 1: Run QGIS mosaicking
Use QGIS plugin normally

### Terminal 2: Monitor logs
```bash
# Find latest log
LATEST_LOG=$(ls -t /home/geodev/.local/share/QGIS/QGIS3/profiles/default/python/plugins/batch_mosaicker/logs/*.log | head -1)

# Follow it in real-time
tail -f "$LATEST_LOG"

# Or filter for errors only
tail -f "$LATEST_LOG" | grep --line-buffered "ERROR\|WARNING"
```

## Log Levels

### DEBUG
Detailed information for diagnosing problems:
- File pattern matching
- Size checks
- Individual file validations

### INFO
Confirmation that things are working as expected:
- Process start/completion
- Successful operations
- File counts and paths

### WARNING
Something unexpected but not critical

### ERROR
A serious problem preventing operation:
- Missing files
- Failed commands
- Invalid inputs

## Cleanup Old Logs

```bash
# Keep only last 10 logs
cd /home/geodev/.local/share/QGIS/QGIS3/profiles/default/python/plugins/batch_mosaicker/logs/
ls -t mosaic_*.log | tail -n +11 | xargs -r rm

# Delete logs older than 7 days
find . -name "mosaic_*.log" -mtime +7 -delete
```

## Support

If issues persist after reviewing logs:
1. Share the relevant log file
2. Include the specific error messages
3. Provide file/folder structure details
