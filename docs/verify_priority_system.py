#!/usr/bin/env python3
"""
Verify Priority System Implementation
Checks all folders in HSI directory to ensure proper file selection
"""
import os
import sys
import re
from collections import defaultdict

# Add parent directory to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from uas.hyperspectral_detector import get_files_for_processing, get_hyperspectral_files_in_folder


def analyze_folder(folder_path):
    """
    Analyze a folder and return file categorization
    """
    try:
        all_files = get_hyperspectral_files_in_folder(folder_path, min_size_gb=0.5)
        
        # Categorize files
        rf_files = []
        full_flight_files = []
        fl_files = []
        directional_files = []
        
        directional_pattern = re.compile(r'^(North|South|East|West)_FL$', re.IGNORECASE)
        
        for filepath in all_files:
            filename = os.path.basename(filepath)
            
            if directional_pattern.match(filename):
                directional_files.append(filename)
            elif filename.endswith('_rf'):
                rf_files.append(filename)
            elif 'Full_Flight' in filename or 'full_flight' in filename.lower():
                full_flight_files.append(filename)
            else:
                fl_files.append(filename)
        
        # Get selected files
        selected_groups = get_files_for_processing(folder_path, min_size_gb=0.5)
        selected_files = []
        for group_files in selected_groups.values():
            selected_files.extend([os.path.basename(f) for f in group_files])
        
        return {
            'total': len(all_files),
            'rf_files': rf_files,
            'full_flight': full_flight_files,
            'fl_files': fl_files,
            'directional': directional_files,
            'selected': selected_files,
            'groups': len(selected_groups)
        }
    except Exception as e:
        return {'error': str(e)}


def verify_hsi_folders(root_path):
    """
    Verify all folders in HSI directory
    """
    print("=" * 80)
    print("PRIORITY SYSTEM VERIFICATION")
    print("=" * 80)
    print(f"\nScanning: {root_path}\n")
    
    # Find all flight folders (look for folders with pattern like 100147_Flight1_...)
    flight_folders = []
    flight_pattern = re.compile(r'^\d+_Flight\d+[a-zA-Z]?_\d{4}_\d{2}_\d{2}')
    
    for root, dirs, files in os.walk(root_path):
        for dir_name in dirs:
            if flight_pattern.match(dir_name):
                flight_folders.append(os.path.join(root, dir_name))
    
    print(f"Found {len(flight_folders)} flight folders\n")
    
    # Statistics
    stats = {
        'priority_1': [],  # Using _rf files
        'priority_2': [],  # Using Full_Flight
        'priority_3': [],  # Using FL files
        'mixed_rf': [],    # _rf + non-_rf
        'unified': [],     # Unified grouping
        'errors': []
    }
    
    # Analyze each folder
    for folder in sorted(flight_folders):
        folder_name = os.path.basename(folder)
        analysis = analyze_folder(folder)
        
        if 'error' in analysis:
            stats['errors'].append((folder_name, analysis['error']))
            continue
        
        # Determine priority level
        priority = None
        notes = []
        
        if analysis['rf_files']:
            if any(f for f in analysis['selected'] if not f.endswith('_rf')):
                priority = "Priority 1 (Mixed)"
                stats['mixed_rf'].append(folder_name)
                notes.append(f"Mixed: {len([f for f in analysis['selected'] if f.endswith('_rf')])} _rf + {len([f for f in analysis['selected'] if not f.endswith('_rf')])} non-_rf")
            else:
                priority = "Priority 1 (_rf)"
                stats['priority_1'].append(folder_name)
        elif analysis['full_flight']:
            priority = "Priority 2 (Full_Flight)"
            stats['priority_2'].append(folder_name)
        elif analysis['fl_files']:
            priority = "Priority 3 (FL)"
            stats['priority_3'].append(folder_name)
        
        # Check for unified grouping
        if analysis['groups'] == 1 and len(analysis['selected']) > 1:
            flight_f_count = len([f for f in analysis['selected'] if re.match(r'^Flight\d+_F\d+$', f)])
            f_fl_count = len([f for f in analysis['selected'] if re.match(r'^F\d+_FL\d+$', f)])
            if flight_f_count > 0 and f_fl_count > 0:
                stats['unified'].append(folder_name)
                notes.append("UNIFIED grouping")
        
        # Check for excluded directional files
        if analysis['directional']:
            notes.append(f"Excluded {len(analysis['directional'])} directional files")
        
        # Print summary
        print(f"📁 {folder_name}")
        print(f"   Priority: {priority}")
        print(f"   Files: {analysis['total']} total, {len(analysis['selected'])} selected, {analysis['groups']} group(s)")
        
        if analysis['directional']:
            print(f"   ❌ Excluded: {', '.join(analysis['directional'])}")
        
        if notes:
            for note in notes:
                print(f"   ℹ️  {note}")
        
        print()
    
    # Print summary statistics
    print("=" * 80)
    print("SUMMARY STATISTICS")
    print("=" * 80)
    print(f"\n📊 Priority Distribution:")
    print(f"   Priority 1 (_rf only):        {len(stats['priority_1'])} folders")
    print(f"   Priority 1 (mixed _rf + raw): {len(stats['mixed_rf'])} folders")
    print(f"   Priority 2 (Full_Flight):     {len(stats['priority_2'])} folders")
    print(f"   Priority 3 (FL files):        {len(stats['priority_3'])} folders")
    
    if stats['unified']:
        print(f"\n🔗 Unified Grouping: {len(stats['unified'])} folders")
        for folder in stats['unified']:
            print(f"   - {folder}")
    
    if stats['errors']:
        print(f"\n⚠️  Errors: {len(stats['errors'])} folders")
        for folder, error in stats['errors']:
            print(f"   - {folder}: {error}")
    
    print("\n" + "=" * 80)
    print("✅ Verification complete!")
    print("=" * 80)


if __name__ == "__main__":
    hsi_root = "/media/geodev/Seagate Expansion Drive4/HSI"
    
    if not os.path.exists(hsi_root):
        print(f"❌ Error: Path does not exist: {hsi_root}")
        sys.exit(1)
    
    verify_hsi_folders(hsi_root)
