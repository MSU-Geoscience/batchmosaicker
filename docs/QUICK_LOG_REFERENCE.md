# Quick Logging Reference

## View Latest Log
```bash
# Find the most recent log
ls -lhtr /home/geodev/.local/share/QGIS/QGIS3/profiles/default/python/plugins/batch_mosaicker/logs/

# View it
tail -100 /home/geodev/.local/share/QGIS/QGIS3/profiles/default/python/plugins/batch_mosaicker/logs/mosaic_*.log
```

## Common Debugging Commands

### 1. View All Errors
```bash
grep "ERROR" logs/mosaic_*.log
```

### 2. Track Hyperspectral Processing
```bash
grep "hyperspectral" logs/mosaic_*.log
```

### 3. Monitor File Mosaicking
```bash
grep "\[mosaic_files\]" logs/mosaic_*.log
```

### 4. Check File Detection
```bash
grep "Detected\|Processing FL" logs/mosaic_*.log
```

### 5. View Processing Flow
```bash
grep -E "flight_complete|date_complete|mission" logs/mosaic_*.log
```

### 6. Real-time Monitoring
```bash
# Follow the latest log file
tail -f logs/mosaic_*.log

# Follow and filter for errors
tail -f logs/mosaic_*.log | grep --line-buffered "ERROR\|WARNING"
```

## Log Format Example
```
2026-05-01 21:20:24,254 - hyperspectral_mosaic - INFO - [mosaic_files.py:799] - [mosaic_files] Single file - copying directly: /path/to/file_rf
```

**Parts**:
- **Timestamp**: `2026-05-01 21:20:24,254`
- **Logger**: `hyperspectral_mosaic`
- **Level**: `INFO`
- **Location**: `[mosaic_files.py:799]` (file and line number)
- **Function**: `[mosaic_files]` (function context)
- **Message**: `Single file - copying directly: /path/to/file_rf`

## Debugging Workflow

1. **Run mosaicking in QGIS**
2. **Open log file**:
   ```bash
   cd /home/geodev/.local/share/QGIS/QGIS3/profiles/default/python/plugins/batch_mosaicker
   LATEST=$(ls -t logs/*.log | head -1)
   less $LATEST
   ```

3. **Search for issues**:
   - `/ERROR` - jump to errors in less
   - `/WARNING` - find warnings
   - `/failed` - find failures
   - `n` - next match
   - `N` - previous match

4. **Extract specific info**:
   ```bash
   # Get all error messages
   grep ERROR $LATEST > errors.txt
   
   # Get processing summary
   grep -E "Processing|Successfully|Failed" $LATEST > summary.txt
   ```

## Common Issues & Log Patterns

### Issue: Files not detected
**Look for**:
```bash
grep "No hyperspectral files" logs/mosaic_*.log
grep "Excluded by extension" logs/mosaic_*.log
grep "File too small" logs/mosaic_*.log
```

### Issue: Mosaicking fails
**Look for**:
```bash
grep "Failed to mosaic" logs/mosaic_*.log
grep "GDAL merge result code" logs/mosaic_*.log
grep "does not exist" logs/mosaic_*.log
```

### Issue: Order files not created
**Look for**:
```bash
grep "Writing orders" logs/mosaic_*.log
grep "Ordering:" logs/mosaic_*.log
```

### Issue: Mission mosaicking finds 0 files
**Look for**:
```bash
grep "Ordering 0 files" logs/mosaic_*.log
grep "order_path_mission" logs/mosaic_*.log
```

## Clean Up Old Logs
```bash
# Keep only last 10 logs
cd /home/geodev/.local/share/QGIS/QGIS3/profiles/default/python/plugins/batch_mosaicker/logs
ls -t mosaic_*.log | tail -n +11 | xargs -r rm

# Delete logs older than 7 days
find . -name "mosaic_*.log" -mtime +7 -delete
```

## Export Log for Support
```bash
# Create a clean summary
LATEST=$(ls -t logs/*.log | head -1)
{
  echo "=== ERRORS ==="
  grep ERROR $LATEST
  echo ""
  echo "=== WARNINGS ==="
  grep WARNING $LATEST
  echo ""
  echo "=== PROCESSING SUMMARY ==="
  grep -E "Started|Finished|Successfully|Failed" $LATEST
} > debug_report.txt
```
