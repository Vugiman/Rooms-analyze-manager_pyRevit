# -*- coding: utf-8 -*-
"""
Data Harvester Module for Room & Apartment Manager
Collects room data from Revit documents and maps to ADSK parameters
Supports both active document and linked files
"""

from Autodesk.Revit.DB import (
    Document, ElementFilter, LogicalOrFilter,
    FilteredElementCollector, BuiltInCategory,
    LinkElementId, RevitLinkInstance
)
import uuid
from db_handler import DatabaseHandler


class RoomHarvester:
    """
    Harvests room data from Revit documents.
    Maps native room parameters to ADSK standard parameters.
    Validates data and inserts into SQLite database.
    """
    
    # ADSK Parameter names (Russian)
    ADSK_PARAM_NAMES = {
        'apartment_number': 'ADSK_Номер квартиры',
        'apartment_type': 'ADSK_Тип квартиры',
        'apartment_area': 'ADSK_Площадь квартиры',
        'living_area': 'ADSK_Площадь квартиры жилая',
        'room_count': 'ADSK_Количество комнат'
    }
    
    def __init__(self, doc, db_handler):
        """
        Initialize harvester.
        
        Args:
            doc: Revit document to harvest from
            db_handler: Database handler instance
        """
        self.doc = doc
        self.db = db_handler
        self.file_name = doc.Title
        self.file_path = doc.PathName
        self.harvest_errors = []
        self.harvest_warnings = []
    
    def get_parameter_value(self, element, param_name):
        """
        Safely retrieve parameter value from element.
        
        Args:
            element: Revit element
            param_name: Parameter name (supports both English and Russian)
        
        Returns:
            Parameter value as string, or None if not found
        """
        try:
            # Try to get parameter by name
            param = element.LookupParameter(param_name)
            
            if param is None:
                return None
            
            # Handle different parameter types
            if param.StorageType.ToString() == 'Double':
                value = param.AsDouble()
                return str(value) if value is not None else None
            elif param.StorageType.ToString() == 'Integer':
                value = param.AsInteger()
                return str(value) if value is not None else None
            elif param.StorageType.ToString() == 'String':
                return param.AsString()
            else:
                # Generic approach for other types
                return param.AsString()
        
        except Exception as e:
            self.harvest_errors.append(
                "Error getting parameter '{0}': {1}".format(param_name, str(e))
            )
            return None
    
    def extract_room_data(self, room):
        """
        Extract all relevant data from a Revit room element.
        
        Args:
            room: Revit room element
        
        Returns:
            Dictionary with room data
        """
        try:
            # Generate unique GUID for room
            # In production, use room's own UniqueId
            room_guid = room.UniqueId
            
            # Get native Revit parameters
            room_name = room.Name if hasattr(room, 'Name') else ""
            room_number = room.Number if hasattr(room, 'Number') else ""
            
            # Convert area from square feet to square meters
            # Revit returns Area in square feet (imperial units)
            # Conversion factor: 1 sq.ft = 0.09290304 sq.m
            area_revit = room.Area if hasattr(room, 'Area') else 0.0
            area_native = round(area_revit * 0.09290304, 2) if area_revit > 0 else 0.0
            
            # Get ADSK parameters
            apartment_number = self.get_parameter_value(
                room, self.ADSK_PARAM_NAMES['apartment_number']
            )
            apartment_type = self.get_parameter_value(
                room, self.ADSK_PARAM_NAMES['apartment_type']
            )
            apartment_area = self.get_parameter_value(
                room, self.ADSK_PARAM_NAMES['apartment_area']
            )
            living_area = self.get_parameter_value(
                room, self.ADSK_PARAM_NAMES['living_area']
            )
            room_count = self.get_parameter_value(
                room, self.ADSK_PARAM_NAMES['room_count']
            )
            
            room_data = {
                'Room_GUID': room_guid,
                'File_Source': self.file_name,
                'Room_Name': room_name,
                'Room_Number': room_number,
                'ADSK_Номер_квартиры': apartment_number,
                'ADSK_Тип_квартиры': apartment_type,
                'ADSK_Площадь_квартиры': apartment_area,
                'Area_Native': area_native,
                'ADSK_Площадь_жилая': living_area,
                'ADSK_Количество_комнат': room_count
            }
            
            return room_data
        
        except Exception as e:
            self.harvest_errors.append(
                "Error extracting room data: {0}".format(str(e))
            )
            return None
    
    def validate_room_data(self, room_data):
        """
        Validate extracted room data.
        
        Args:
            room_data: Extracted room data dictionary
        
        Returns:
            Tuple (is_valid: bool, errors: List[str])
        """
        errors = []
        
        # Mandatory field check
        if not room_data.get('Room_GUID'):
            errors.append("Room_GUID is missing")
        
        if not room_data.get('Room_Name'):
            errors.append("Room_Name is empty")
        
        # Critical ADSK parameter check
        if not room_data.get('ADSK_Номер_квартиры'):
            errors.append("CRITICAL: ADSK_Номер_квартиры (Apartment Number) is missing")
        
        # Data type validation
        try:
            if room_data.get('Area_Native'):
                float(room_data['Area_Native'])
        except ValueError:
            errors.append("Area_Native has invalid format (must be numeric)")
        
        try:
            if room_data.get('ADSK_Площадь_квартиры'):
                float(room_data['ADSK_Площадь_квартиры'])
        except ValueError:
            errors.append("ADSK_Площадь_квартиры has invalid format (must be numeric)")
        
        is_valid = len(errors) == 0
        return is_valid, errors
    
    def harvest_rooms_from_document(self):
        """
        Extract all logical rooms from current document.
        
        Returns:
            Tuple (rooms_processed: int, errors: List[str])
        """
        try:
            # Collect all rooms using FilteredElementCollector
            collector = FilteredElementCollector(self.doc)
            rooms = collector.OfCategory(BuiltInCategory.OST_Rooms).WhereElementIsNotElementType().ToElements()
            
            # Process collected rooms
            rooms_processed = 0
            
            for room in rooms:
                try:
                    # Extract room data
                    room_data = self.extract_room_data(room)
                    
                    if room_data is None:
                        continue
                    
                    # Validate room data
                    is_valid, validation_errors = self.validate_room_data(room_data)
                    
                    if not is_valid:
                        self.harvest_warnings.append(
                            "Room {0}: {1}".format(room.Number, '; '.join(validation_errors))
                        )
                        
                        # Log validation errors to database
                        for error in validation_errors:
                            self.db.log_validation_error(
                                room_data['Room_GUID'],
                                self.file_name,
                                'VALIDATION_ERROR',
                                error
                            )
                    
                    # Upsert room to database
                    success, message = self.db.upsert_room(room_data)
                    
                    if not success:
                        self.harvest_errors.append(
                            "Failed to insert room {0}: {1}".format(room.Number, message)
                        )
                    else:
                        rooms_processed += 1
                
                except Exception as room_error:
                    self.harvest_errors.append(
                        "Error processing room: {0}".format(str(room_error))
                    )
            
            return rooms_processed, self.harvest_errors
        
        except Exception as e:
            error_msg = "Critical error in harvest_rooms_from_document: {0}".format(str(e))
            self.harvest_errors.append(error_msg)
            return 0, self.harvest_errors
    
    def harvest_from_linked_files(self):
        """
        Extract room data from all linked RVT files.
        
        Returns:
            Tuple (total_rooms_processed: int, errors: List[str])
        """
        try:
            import Autodesk.Revit.DB as DB
            
            total_rooms = 0
            
            # Get all link instances
            collector = DB.FilteredElementCollector(self.doc)
            link_instances = collector.OfClass(DB.RevitLinkInstance).ToElements()
            
            for link_instance in link_instances:
                try:
                    # Get linked document
                    linked_doc = link_instance.GetLinkDocument()
                    
                    if linked_doc is None:
                        self.harvest_warnings.append(
                            "Could not access linked document: {0}".format(link_instance.Name)
                        )
                        continue
                    
                    # Create harvester for linked document
                    linked_harvester = RoomHarvester(linked_doc, self.db)
                    rooms_from_link, link_errors = linked_harvester.harvest_rooms_from_document()
                    
                    total_rooms += rooms_from_link
                    self.harvest_errors.extend(link_errors)
                    self.harvest_warnings.extend(linked_harvester.harvest_warnings)
                
                except Exception as link_error:
                    self.harvest_errors.append(
                        "Error processing linked file {0}: {1}".format(link_instance.Name, str(link_error))
                    )
            
            return total_rooms, self.harvest_errors
        
        except Exception as e:
            error_msg = "Error in harvest_from_linked_files: {0}".format(str(e))
            self.harvest_errors.append(error_msg)
            return 0, self.harvest_errors
    
    def harvest_all(self):
        """
        Main method: harvest from active document + all linked files.
        
        Returns:
            Dictionary with harvest results and statistics
        """
        try:
            active_rooms, active_errors = self.harvest_rooms_from_document()
            linked_rooms, linked_errors = self.harvest_from_linked_files()
            
            total_rooms = active_rooms + linked_rooms
            
            # Get apartment summary after harvest
            apartment_summary = self.db.get_apartments_summary()
            
            return {
                'success': True,
                'total_rooms_processed': total_rooms,
                'active_document_rooms': active_rooms,
                'linked_files_rooms': linked_rooms,
                'apartments_count': len(apartment_summary),
                'apartments_with_errors': sum(
                    1 for apt in apartment_summary if apt.get('has_errors')
                ),
                'errors': self.harvest_errors,
                'warnings': self.harvest_warnings,
                'apartment_summary': apartment_summary
            }
        
        except Exception as e:
            return {
                'success': False,
                'total_rooms_processed': 0,
                'error': str(e),
                'errors': self.harvest_errors
            }
    
    def get_harvest_report(self):
        """
        Generate human-readable harvest report.
        
        Returns:
            Formatted report string
        """
        report = []
        report.append("=" * 60)
        report.append("ROOM HARVEST REPORT")
        report.append("=" * 60)
        report.append("File: {0}".format(self.file_name))
        report.append("Path: {0}".format(self.file_path))
        report.append("")
        
        if self.harvest_errors:
            report.append("ERRORS:")
            for i, error in enumerate(self.harvest_errors, 1):
                report.append("  {0}. {1}".format(i, error))
            report.append("")
        
        if self.harvest_warnings:
            report.append("WARNINGS:")
            for i, warning in enumerate(self.harvest_warnings, 1):
                report.append("  {0}. {1}".format(i, warning))
            report.append("")
        
        report.append("=" * 60)
        
        return "\n".join(report)


class DataValidator:
    """
    Validates room data and identifies discrepancies.
    Supports ADSK standard parameter validation.
    """
    
    @staticmethod
    def check_area_mismatch(db_handler, 
                           apartment_number,
                           tolerance=0.001):
        """
        Check for area mismatches in apartment.
        
        Args:
            db_handler: Database handler
            apartment_number: Apartment number to check
            tolerance: Tolerance as decimal (0.001 = 0.1%)
        
        Returns:
            Dictionary with mismatch details
        """
        try:
            result = db_handler.calculate_apartment_area(apartment_number)
            
            if result['stored_area'] is None:
                return {
                    'has_mismatch': False,
                    'reason': 'No stored area value'
                }
            
            calc_area = result['calculated_area']
            stored_area = result['stored_area']
            tolerance_value = stored_area * tolerance
            
            return {
                'has_mismatch': abs(calc_area - stored_area) > tolerance_value,
                'calculated_area': calc_area,
                'stored_area': stored_area,
                'difference': stored_area - calc_area,
                'tolerance': tolerance_value,
                'room_count': result['room_count']
            }
        
        except Exception as e:
            return {'has_mismatch': False, 'error': str(e)}
    
    @staticmethod
    def check_duplicate_apartments(db_handler):
        """
        Find apartments that exist in multiple files (duplicates).
        
        Args:
            db_handler: Database handler
        
        Returns:
            List of apartments appearing in multiple files
        """
        try:
            summary = db_handler.get_apartments_summary()
            
            duplicates = []
            for apt in summary:
                file_sources = apt['file_sources'].split('; ')
                if len(file_sources) > 1:
                    duplicates.append({
                        'apartment_number': apt['apartment_number'],
                        'file_count': len(file_sources),
                        'files': file_sources
                    })
            
            return duplicates
        
        except Exception as e:
            return []
