# Print to Logger Conversion Summary

## Overview
Converted print statements to structured logging throughout the hyperspectral mosaicking application.

## Files Modified

### 1. `/uas/uas_utils.py`
**Total conversions**: ~25 print statements

#### Key conversions:
- **Raster processing errors**:
  - `print('Invalid input files')` → `logger.error('[align_raster_for_glint] Invalid input files')`
  - `print('Input files must be strings')` → `logger.error('[align_raster_for_glint] Input files must be strings')`

- **Mosaicking operations**:
  - `print(f"Single file - copying")` → `logger.info(f"[mosaic_files] Single file - copying")`
  - `print(f"Using GDAL merge")` → `logger.info(f"[mosaic_files] Using GDAL merge")`
  - `print(cmd)` → `logger.info(f"[mosaic_files] Running command: {cmd}")`

- **Hyperspectral detection**:
  - `print(f"Trying hyperspectral detection")` → `logger.info(f"[order_path_flight_hyper] Trying hyperspectral detection")`
  - `print(f"Hyperspectral files detected")` → `logger.info(f"[order_path_flight_hyper] Hyperspectral files detected")`
  - `print(f"Processing FL{fl_number}")` → `logger.info(f"[order_path_flight_hyper] Processing FL{fl_number}")`

- **File conversion**:
  - `print('File converted to SDAT')` → `logger.info(f'[convert_tiffs_to_sdat] File converted to SDAT')`
  - `print('FAILED TO CREATE FILE')` → `logger.error(f'[convert_tiffs_to_sdat] FAILED TO CREATE FILE')`

### 2. `/mosaicker/process_mosaic.py`
**Total conversions**: ~30 print statements

#### Key conversions:
- **Processing flow**:
  - `print('date_complete', ...)` → `logger.info(f'[process_mosaic] date_complete={date_complete}')`
  - `print('flight_complete', ...)` → `logger.info(f'[process_mosaic] flight_complete={flight_complete}')`

- **Order file management**:
  - `print("Order text", ...)` → `logger.debug(f'[order_path] Order text: {order_text}')`
  - `print('Removing order text')` → `logger.info(f'[order_path] Removing order text: {order_text}')`
  - `print('Order already exists')` → `logger.info(f'[order_path] Order already exists: {order_text}')`

- **Hyperspectral processing**:
  - `print(f"Detected hyperspectral files")` → `logger.info(f'[mosaic_from_order_text] Detected hyperspectral files')`
  - `print('Hyperspectral files already ordered')` → `logger.info('[mosaic_from_order_text] Hyperspectral files already ordered')`
  - `print('Started ordering for flight hyper')` → `logger.info(f'[mosaic_by_flight] Started ordering for flight hyper')`

- **Mosaicking operations**:
  - `print("All tiffs have issues")` → `logger.warning('[mosaic_from_order_text] All tiffs have issues')`
  - `print('gr_tiffs', len)` → `logger.info(f'[mosaic_from_order_text] gr_tiffs: {len(gr_tiffs)} files')`
  - `print('Final group o')` → `logger.debug(f'[mosaic_from_order_text] Final group: {new_group}')`

- **Mission/date processing**:
  - `print('Started ordering daily data')` → `logger.info('[save_ungrouped_orders] Started ordering daily data')`
  - `print('Started ordering mission data')` → `logger.info('[save_ungrouped_orders] Started ordering mission data')`
  - `print('OUTPUT', 'saving')` → `logger.info(f'[mosaic_by_mission] Saving output for: {folder}')`

### 3. `/uas/hyperspectral_detector.py`
**Enhanced with logger**:
- Added debug logging for file detection
- Added pattern matching logging
- Added file size validation logging

## Logging Levels Used

### ERROR
Used for critical failures:
- Invalid file paths
- Missing required files
- Failed commands
- GDAL/SAGA errors

### WARNING
Used for unexpected but non-critical issues:
- No files found
- Skipped processing
- Empty results

### INFO
Used for major operations:
- Process start/completion
- File processing
- Command execution
- Successful operations

### DEBUG
Used for detailed diagnostics:
- File pattern matching
- Size checks
- Group operations
- Internal state

## Benefits

1. **Line Numbers**: Every log entry includes the exact file and line number
2. **Function Context**: All logs prefixed with `[function_name]` for easy filtering
3. **Timestamps**: Automatic timestamp on every entry
4. **File Output**: Logs saved to timestamped files in `logs/` directory
5. **Easy Filtering**: Can grep for specific functions or error types
6. **Debugging**: Can trace execution flow through log files

## Usage Examples

### View all errors:
```bash
grep "ERROR" /path/to/logs/mosaic_*.log
```

### View specific function:
```bash
grep "\[mosaic_files\]" /path/to/logs/mosaic_*.log
```

### View hyperspectral processing:
```bash
grep "hyperspectral" /path/to/logs/mosaic_*.log
```

### Follow in real-time:
```bash
tail -f /path/to/logs/mosaic_*.log | grep -E "ERROR|WARNING|mosaic_files"
```

## Remaining Print Statements

Some print statements were intentionally left as comments (preceded by `#`) as they are debugging statements not in active use. Active print statements remaining are primarily in:

- Debug/experimental code paths
- Exception handlers (some `print(ex)`)
- Low-level utility functions

These can be converted if they become active in the code execution path.

## Testing

After conversion, test the following to verify logging:
1. Run hyperspectral mosaicking
2. Check log file is created in `logs/` directory
3. Verify all major operations are logged
4. Confirm error messages are informative
5. Check line numbers match actual code

## Log File Location
```
/home/geodev/.local/share/QGIS/QGIS3/profiles/default/python/plugins/batch_mosaicker/logs/mosaic_YYYYMMDD_HHMMSS.log
```
