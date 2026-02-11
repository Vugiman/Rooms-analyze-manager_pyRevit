# -*- coding: utf-8 -*-
"""
Configuration and Setup Examples for Room & Apartment Manager

This file contains example configurations and setup instructions.
"""

# ============================================================================
# DATABASE CONFIGURATION
# ============================================================================

# Example 1: Default configuration (recommended)
# The database will be created in the standard pyRevit directory
from db_handler import DatabaseHandler

db = DatabaseHandler()  # Uses default path


# Example 2: Custom database location
custom_db_path = r'C:\Users\UserName\Documents\RoomManager\database.db'
db = DatabaseHandler(custom_db_path)


# ============================================================================
# ADSK PARAMETER MAPPING
# ============================================================================

# Standard ADSK parameters supported by this tool:
ADSK_PARAMETERS = {
    'ADSK_Номер_квартиры': 'Apartment Number (MANDATORY)',
    'ADSK_Тип_квартиры': 'Apartment Type',
    'ADSK_Площадь_квартиры': 'Total Apartment Area',
    'ADSK_Площадь_жилая': 'Living Area',
    'ADSK_Количество_комнат': 'Room Count'
}

# Native Revit parameters also supported:
NATIVE_PARAMETERS = {
    'Name': 'Room Name',
    'Number': 'Room Number',
    'Area': 'Room Area'
}


# ============================================================================
# HARVESTER CONFIGURATION
# ============================================================================

# Example: Custom harvest settings
from harvester import RoomHarvester

def harvest_with_config(doc, db):
    """
    Example of configuring and running harvest with custom settings.
    """
    harvester = RoomHarvester(doc, db)
    
    # Configure harvester (if custom settings needed)
    # harvester.some_setting = value
    
    # Run harvest
    result = harvester.harvest_all()
    
    return result


# ============================================================================
# DATA VALIDATION EXAMPLES
# ============================================================================

from harvester import DataValidator

def validate_all_apartments(db):
    """
    Example: Validate all apartments in database.
    """
    apartments = db.get_apartments_summary()
    
    validation_results = {
        'missing_apartment_number': [],
        'area_mismatches': [],
        'duplicates': []
    }
    
    for apt in apartments:
        if 'MISSING_APARTMENT_NUMBER' in apt.get('errors', []):
            validation_results['missing_apartment_number'].append(apt['apartment_number'])
        
        if 'AREA_MISMATCH' in apt.get('errors', []):
            validation_results['area_mismatches'].append({
                'apartment': apt['apartment_number'],
                'calculated': apt['calculated_area'],
                'stored': apt['stored_area'],
                'difference': apt['mismatch_value']
            })
        
        if 'DUPLICATE_IN_MULTIPLE_FILES' in apt.get('errors', []):
            validation_results['duplicates'].append(apt['apartment_number'])
    
    return validation_results


# ============================================================================
# EXPORT CONFIGURATIONS
# ============================================================================

import os
from datetime import datetime

def export_with_timestamp(db):
    """
    Example: Export data with timestamp in filename.
    """
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    export_dir = os.path.expanduser('~\\Documents\\RoomManager_Exports')
    os.makedirs(export_dir, exist_ok=True)
    
    export_path = os.path.join(export_dir, 'rooms_apartments_{0}.csv'.format(timestamp))
    
    success, message = db.export_to_csv(export_path)
    
    return success, export_path


# ============================================================================
# ERROR HANDLING
# ============================================================================

def safe_harvest_with_logging(doc, db):
    """
    Example: Harvest with comprehensive error handling.
    """
    import logging
    from datetime import datetime
    
    # Setup logging
    log_dir = os.path.expanduser('~\\Documents\\RoomManager_Logs')
    os.makedirs(log_dir, exist_ok=True)
    
    log_file = os.path.join(
        log_dir,
        'harvest_{0}.log'.format(datetime.now().strftime("%Y%m%d_%H%M%S"))
    )
    
    logging.basicConfig(
        filename=log_file,
        level=logging.DEBUG,
        format='%(asctime)s - %(levelname)s - %(message)s'
    )
    
    try:
        logging.info("Starting harvest...")
        
        harvester = RoomHarvester(doc, db)
        result = harvester.harvest_all()
        
        if result.get('success'):
            logging.info("Harvest successful: {0} rooms".format(result['total_rooms_processed']))
            return True, result
        else:
            logging.error("Harvest failed: {0}".format(result.get('error')))
            return False, result
    
    except Exception as e:
        logging.exception("Critical error during harvest: {0}".format(str(e)))
        return False, {'error': str(e)}


# ============================================================================
# BATCH PROCESSING
# ============================================================================

def batch_process_multiple_files(file_paths, db):
    """
    Example: Process multiple RVT files sequentially.
    """
    from Autodesk.Revit.DB import Document
    
    results = []
    
    for file_path in file_paths:
        try:
            # Open document (in real usage, use proper Revit API)
            # doc = app.OpenDocumentFile(file_path)
            
            # Process (placeholder)
            # harvester = RoomHarvester(doc, db)
            # result = harvester.harvest_all()
            
            # results.append({
            #     'file': file_path,
            #     'success': result.get('success'),
            #     'rooms_processed': result.get('total_rooms_processed')
            # })
            
            pass
        
        except Exception as e:
            results.append({
                'file': file_path,
                'success': False,
                'error': str(e)
            })
    
    return results


# ============================================================================
# APARTMENT STATISTICS
# ============================================================================

def get_apartment_statistics(db):
    """
    Example: Generate detailed apartment statistics.
    """
    apartments = db.get_apartments_summary()
    
    stats = {
        'total_apartments': len(apartments),
        'total_rooms': sum(apt.get('room_count', 0) for apt in apartments),
        'average_rooms_per_apartment': 0,
        'average_area': 0,
        'apartments_with_errors': 0,
        'area_mismatch_count': 0,
        'largest_apartment': {'number': None, 'area': 0},
        'smallest_apartment': {'number': None, 'area': float('inf')}
    }
    
    if stats['total_apartments'] > 0:
        stats['average_rooms_per_apartment'] = (
            stats['total_rooms'] / stats['total_apartments']
        )
    
    areas = []
    
    for apt in apartments:
        if apt.get('has_errors'):
            stats['apartments_with_errors'] += 1
        
        if apt.get('stored_area'):
            areas.append(apt['stored_area'])
            
            if apt['stored_area'] > stats['largest_apartment']['area']:
                stats['largest_apartment'] = {
                    'number': apt['apartment_number'],
                    'area': apt['stored_area']
                }
            
            if apt['stored_area'] < stats['smallest_apartment']['area']:
                stats['smallest_apartment'] = {
                    'number': apt['apartment_number'],
                    'area': apt['stored_area']
                }
        
        if 'AREA_MISMATCH' in apt.get('errors', []):
            stats['area_mismatch_count'] += 1
    
    if areas:
        stats['average_area'] = sum(areas) / len(areas)
    
    return stats


# ============================================================================
# CUSTOM VALIDATION RULES
# ============================================================================

def validate_custom_rules(db):
    """
    Example: Implement custom validation rules.
    """
    apartments = db.get_apartments_summary()
    
    custom_errors = []
    
    for apt in apartments:
        # Rule 1: Apartment number format
        if not apt['apartment_number'].startswith('APT'):
            custom_errors.append({
                'apartment': apt['apartment_number'],
                'rule': 'Invalid apartment number format',
                'rule_id': 'FORMAT_001'
            })
        
        # Rule 2: Minimum area
        if apt['calculated_area'] and apt['calculated_area'] < 20:
            custom_errors.append({
                'apartment': apt['apartment_number'],
                'rule': 'Area too small (< 20 m²)',
                'rule_id': 'AREA_001'
            })
        
        # Rule 3: Maximum rooms
        if apt['room_count'] and apt['room_count'] > 10:
            custom_errors.append({
                'apartment': apt['apartment_number'],
                'rule': 'Too many rooms (> 10)',
                'rule_id': 'ROOMS_001'
            })
    
    return custom_errors


# ============================================================================
# PYREVIT INTEGRATION
# ============================================================================

def integrate_with_pyrevit():
    """
    Example: Integration with pyRevit framework.
    """
    from pyrevit import revit, forms
    from db_handler import DatabaseHandler
    from harvester import RoomHarvester
    
    # Get active document
    doc = revit.active.document
    
    if not doc:
        forms.alert('No active document')
        return
    
    # Create database
    db = DatabaseHandler()
    
    # Run harvest
    harvester = RoomHarvester(doc, db)
    result = harvester.harvest_all()
    
    # Show result
    message = (
        "Rooms processed: {0}\n".format(result.get('total_rooms_processed')) +
        "Apartments: {0}\n".format(result.get('apartments_count')) +
        "Errors: {0}".format(len(result.get('errors', [])))
    )
    
    forms.alert(message, 'Harvest Complete')


# ============================================================================
# DATABASE BACKUP
# ============================================================================

import shutil

def backup_database(db_path, backup_dir=None):
    """
    Example: Backup database file.
    """
    if backup_dir is None:
        backup_dir = os.path.dirname(db_path)
    
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    backup_name = 'rooms_apartments_backup_{0}.db'.format(timestamp)
    backup_path = os.path.join(backup_dir, backup_name)
    
    try:
        shutil.copy2(db_path, backup_path)
        return True, backup_path
    except Exception as e:
        return False, str(e)


# ============================================================================
# USAGE EXAMPLE - COMPLETE WORKFLOW
# ============================================================================

def complete_workflow_example(revit_doc):
    """
    Complete example of using all components together.
    """
    from datetime import datetime
    
    print("=" * 60)
    print("Room & Apartment Manager - Complete Workflow")
    print("=" * 60)
    
    # Step 1: Initialize database
    print("\n[Step 1] Initializing database...")
    db = DatabaseHandler()
    print("✓ Database ready")
    
    # Step 2: Run harvest
    print("\n[Step 2] Harvesting rooms...")
    harvester = RoomHarvester(revit_doc, db)
    result = harvester.harvest_all()
    
    if result.get('success'):
        print("✓ Harvested {0} rooms".format(result['total_rooms_processed']))
    else:
        print("✗ Harvest failed: {0}".format(result.get('error')))
        return
    
    # Step 3: Validate data
    print("\n[Step 3] Validating data...")
    validation_result = validate_all_apartments(db)
    print("✓ Found {0} area mismatches".format(len(validation_result['area_mismatches'])))
    
    # Step 4: Generate statistics
    print("\n[Step 4] Generating statistics...")
    stats = get_apartment_statistics(db)
    print("✓ Total apartments: {0}".format(stats['total_apartments']))
    print("✓ Total rooms: {0}".format(stats['total_rooms']))
    print("✓ Average area: {0:.2f} m²".format(stats['average_area']))
    
    # Step 5: Backup database
    print("\n[Step 5] Backing up database...")
    success, backup_path = backup_database(db.db_path)
    if success:
        print("✓ Backup created: {0}".format(backup_path))
    else:
        print("✗ Backup failed: {0}".format(backup_path))
    
    # Step 6: Export data
    print("\n[Step 6] Exporting data...")
    success, export_path = export_with_timestamp(db)
    if success:
        print("✓ Data exported: {0}".format(export_path))
    else:
        print("✗ Export failed")
    
    print("\n" + "=" * 60)
    print("Workflow completed successfully")
    print("=" * 60)


# ============================================================================
# END OF CONFIGURATION FILE
# ============================================================================
