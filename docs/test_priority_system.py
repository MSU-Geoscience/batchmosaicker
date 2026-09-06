#!/usr/bin/env python3
"""
Test script to verify the file priority system
Priority: _rf files > Full_Flight files > FL files
"""

import sys
sys.path.insert(0, '/home/geodev/.local/share/QGIS/QGIS3/profiles/default/python/plugins/batch_mosaicker/uas')

from hyperspectral_detector import get_files_for_processing
import os

def test_priority_system():
    """Test the priority system on actual flight folders"""
    
    print("="*80)
    print("TESTING FILE PRIORITY SYSTEM")
    print("="*80)
    print("\nPriority Order:")
    print("  1. _rf files (highest priority)")
    print("  2. Full_Flight files")
    print("  3. FL-numbered files (lowest priority)")
    print()
    
    test_folders = [
        # Folder with _rf files (should ignore FL files)
        '/media/geodev/Data34/HSI/2018-12/Deliverables/Flight_Plan_12',
        
        # Folder with Full_Flight and FL files (should use Full_Flight only)
        '/media/geodev/Data34/HSI/2018-03/Hyperspectral_Deliverables/100149_Flight3_2018_03_13_17_19_54',
        
        # Folder with only FL files (should use all FL files)
        '/media/geodev/Data34/HSI/2018-03/Hyperspectral_Deliverables/100152_Flight6_2018_03_14_17_44_15',
        
        # Box mission folder (should use Box FL files)
        '/media/geodev/Data34/HSI/2018-05/Deliverables/100164_box5_003_2018_05_07_18_58_40',
    ]
    
    for folder in test_folders:
        print("\n" + "="*80)
        print(f"Testing: {os.path.basename(folder)}")
        print("="*80)
        
        if not os.path.isdir(folder):
            print(f"⚠️  Folder not found: {folder}")
            continue
        
        # List all large files in folder
        all_files = []
        try:
            for f in os.listdir(folder):
                fpath = os.path.join(folder, f)
                if os.path.isfile(fpath) and not f.endswith('.hdr'):
                    size_gb = os.path.getsize(fpath) / (1024**3)
                    if size_gb > 0.5:
                        all_files.append((f, size_gb))
        except:
            print(f"⚠️  Could not access folder")
            continue
        
        print(f"\nAll large files in folder ({len(all_files)}):")
        for fname, size in sorted(all_files):
            file_type = ""
            if fname.endswith('_rf'):
                file_type = " [_rf]"
            elif 'Full_Flight' in fname:
                file_type = " [Full_Flight]"
            elif 'FL' in fname or 'Box' in fname:
                file_type = " [FL-numbered]"
            print(f"  - {fname:40s} ({size:6.2f} GB){file_type}")
        
        # Get files using priority system
        print(f"\nApplying priority system...")
        try:
            grouped = get_files_for_processing(folder, min_size_gb=0.5)
            
            if grouped:
                print(f"\n✅ Files selected for processing ({sum(len(files) for files in grouped.values())} files):")
                for fl_num, files in grouped.items():
                    print(f"\n  FL{fl_num}:")
                    for f in files:
                        fname = os.path.basename(f)
                        size_gb = os.path.getsize(f) / (1024**3)
                        print(f"    - {fname:40s} ({size_gb:6.2f} GB)")
            else:
                print("\n⚠️  No files selected")
                
        except Exception as e:
            print(f"\n❌ Error: {e}")
            import traceback
            traceback.print_exc()
    
    print("\n" + "="*80)
    print("PRIORITY SYSTEM TEST COMPLETE")
    print("="*80)

if __name__ == '__main__':
    test_priority_system()
