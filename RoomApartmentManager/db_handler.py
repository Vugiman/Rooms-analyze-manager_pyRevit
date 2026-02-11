# -*- coding: utf-8 -*-
"""
Database Handler Module for Room & Apartment Manager
Manages SQLite database operations following ADSK standards
"""

import sqlite3
import os
import io
from datetime import datetime

class DatabaseHandler:
    """
    Handles all SQLite database operations for Room and Apartment data.
    Implements UPSERT logic to manage room records across multiple RVT files.
    """
    
    # ADSK Standard Parameters
    ADSK_PARAMS = {
        'apartment_number': u'[ADSK_Номер квартиры]',
        'apartment_type': u'[ADSK_Тип квартиры]',
        'apartment_area': u'[ADSK_Площадь квартиры]',
        'living_area': u'[ADSK_Площадь квартиры жилая]',
        'room_count': u'[ADSK_Количество комнат]'
    }
    
    def __init__(self, db_path=None):
        """
        Initialize database handler.
        
        Args:
            db_path: Path to SQLite database file.
                    If None, creates in default location.
        """
        if db_path is None:
            # Create database directory if it doesn't exist
            db_dir = os.path.join(
                os.path.dirname(__file__),
                'database'
            )
            if not os.path.exists(db_dir):
                os.makedirs(db_dir)
            db_path = os.path.join(db_dir, 'rooms_apartments.db')
        
        self.db_path = db_path
        self._init_database()
    
    def _init_database(self):
        """Initialize database tables if they don't exist."""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Create AllRooms table
            cursor.execute(u'''
                CREATE TABLE IF NOT EXISTS AllRooms (
                    Room_GUID TEXT PRIMARY KEY,
                    File_Source TEXT NOT NULL,
                    Room_Name TEXT,
                    Room_Number TEXT,
                    [ADSK_Номер квартиры] TEXT,
                    [ADSK_Тип квартиры] TEXT,
                    [ADSK_Площадь квартиры] REAL,
                    Area_Native REAL,
                    [ADSK_Площадь квартиры жилая] REAL,
                    [ADSK_Количество комнат] INTEGER,
                    Last_Updated TEXT,
                    Error_Flag TEXT,
                    Error_Description TEXT
                )
            ''')
            
            # Create index on apartment number for faster queries
            cursor.execute(u'''
                CREATE INDEX IF NOT EXISTS idx_apartment_number
                ON AllRooms ([ADSK_Номер квартиры])
            ''')
            
            # Create index on file source
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_file_source
                ON AllRooms (File_Source)
            ''')
            
            # Create ApartmentSummary table for aggregated data
            cursor.execute(u'''
                CREATE TABLE IF NOT EXISTS ApartmentSummary (
                    Apartment_ID TEXT PRIMARY KEY,
                    [ADSK_Номер квартиры] TEXT UNIQUE NOT NULL,
                    File_Sources TEXT,
                    Room_Count INTEGER,
                    Calculated_Total_Area REAL,
                    [ADSK_Площадь квартиры] REAL,
                    Area_Mismatch INTEGER,
                    Last_Updated TEXT,
                    Status TEXT
                )
            ''')
            
            # Create ValidationLog table for tracking errors
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS ValidationLog (
                    Log_ID INTEGER PRIMARY KEY AUTOINCREMENT,
                    Timestamp TEXT,
                    Room_GUID TEXT,
                    File_Source TEXT,
                    Error_Type TEXT,
                    Error_Message TEXT,
                    FOREIGN KEY (Room_GUID) REFERENCES AllRooms(Room_GUID)
                )
            ''')
            
            conn.commit()
            conn.close()
            
        except Exception as e:
            raise Exception("Database initialization failed: {0}".format(str(e)))
    
    def upsert_room(self, room_data):
        """
        Insert or Update room record (UPSERT pattern).
        
        Args:
            room_data: Dictionary containing room information:
                - Room_GUID: Unique identifier from Revit
                - File_Source: Name of RVT file
                - Room_Name: Logical room name
                - Room_Number: Logical room number
                - ADSK_Номер квартиры: Apartment number (MANDATORY)
                - ADSK_Тип квартиры: Apartment type
                - ADSK_Площадь квартиры: Total apartment area
                - Area_Native: Native Revit area
                - And other ADSK parameters
        
        Returns:
            Tuple (success: bool, message: str)
        """
        try:
            # Validate mandatory fields
            if not room_data.get('Room_GUID'):
                return False, "Room_GUID is mandatory"
            
            if not room_data.get('File_Source'):
                return False, "File_Source is mandatory"
            
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Prepare data
            room_data['Last_Updated'] = datetime.now().isoformat()
            error_flag = ""
            error_desc = ""
            
            # Validation: Check for missing apartment number
            if not room_data.get('ADSK_Номер квартиры'):
                error_flag = "MISSING_APARTMENT_NUMBER"
                error_desc = "Required field ADSK_Номер квартиры is empty"
            
            room_data['Error_Flag'] = error_flag
            room_data['Error_Description'] = error_desc
            
            # UPSERT logic with fallback for older SQLite versions
            # Try using ON CONFLICT (SQLite 3.24.0+), fallback to manual check
            try:
                cursor.execute(u'''
                    INSERT INTO AllRooms (
                        Room_GUID, File_Source, Room_Name, Room_Number,
                        [ADSK_Номер квартиры], [ADSK_Тип квартиры],
                        [ADSK_Площадь квартиры], Area_Native,
                        [ADSK_Площадь квартиры жилая], [ADSK_Количество комнат],
                        Last_Updated, Error_Flag, Error_Description
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(Room_GUID) DO UPDATE SET
                        File_Source = excluded.File_Source,
                        Room_Name = excluded.Room_Name,
                        Room_Number = excluded.Room_Number,
                        [ADSK_Номер квартиры] = excluded.[ADSK_Номер квартиры],
                        [ADSK_Тип квартиры] = excluded.[ADSK_Тип квартиры],
                        [ADSK_Площадь квартиры] = excluded.[ADSK_Площадь квартиры],
                        Area_Native = excluded.Area_Native,
                        [ADSK_Площадь квартиры жилая] = excluded.[ADSK_Площадь квартиры жилая],
                        [ADSK_Количество комнат] = excluded.[ADSK_Количество комнат],
                        Last_Updated = excluded.Last_Updated,
                        Error_Flag = excluded.Error_Flag,
                        Error_Description = excluded.Error_Description
                ''', (
                    room_data.get('Room_GUID'),
                    room_data.get('File_Source'),
                    room_data.get('Room_Name'),
                    room_data.get('Room_Number'),
                    room_data.get('ADSK_Номер квартиры'),
                    room_data.get('ADSK_Тип квартиры'),
                    room_data.get('ADSK_Площадь квартиры'),
                    room_data.get('Area_Native'),
                    room_data.get('ADSK_Площадь квартиры жилая'),
                    room_data.get('ADSK_Количество комнат'),
                    room_data.get('Last_Updated'),
                    error_flag,
                    error_desc
                ))
            
            except Exception as on_conflict_error:
                # Fallback: ON CONFLICT not supported (older SQLite versions)
                # Use manual check + delete/insert pattern
                try:
                    # Check if record exists
                    cursor.execute('SELECT 1 FROM AllRooms WHERE Room_GUID = ?', 
                                 (room_data.get('Room_GUID'),))
                    exists = cursor.fetchone() is not None
                    
                    if exists:
                        # Delete old record and insert new one
                        cursor.execute('DELETE FROM AllRooms WHERE Room_GUID = ?',
                                     (room_data.get('Room_GUID'),))
                    
                    # Insert new record
                    cursor.execute(u'''
                        INSERT INTO AllRooms (
                            Room_GUID, File_Source, Room_Name, Room_Number,
                            [ADSK_Номер квартиры], [ADSK_Тип квартиры],
                            [ADSK_Площадь квартиры], Area_Native,
                            [ADSK_Площадь квартиры жилая], [ADSK_Количество комнат],
                            Last_Updated, Error_Flag, Error_Description
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ''', (
                        room_data.get('Room_GUID'),
                        room_data.get('File_Source'),
                        room_data.get('Room_Name'),
                        room_data.get('Room_Number'),
                        room_data.get('ADSK_Номер квартиры'),
                        room_data.get('ADSK_Тип квартиры'),
                        room_data.get('ADSK_Площадь квартиры'),
                        room_data.get('Area_Native'),
                        room_data.get('ADSK_Площадь квартиры жилая'),
                        room_data.get('ADSK_Количество комнат'),
                        room_data.get('Last_Updated'),
                        error_flag,
                        error_desc
                    ))
                
                except Exception as fallback_error:
                    conn.close()
                    return False, "UPSERT failed (both methods): {}".format(str(fallback_error))
            
            conn.commit()
            conn.close()
            
            return True, "Room record upserted successfully"
            
        except Exception as e:
            return False, "General UPSERT error: {}".format(str(e))
    
    def get_all_rooms(self):
        """
        Retrieve all rooms from database.
        
        Returns:
            List of dictionaries containing room data
        """
        try:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            cursor.execute(u'SELECT * FROM AllRooms ORDER BY File_Source, [ADSK_Номер квартиры]')
            rooms = [dict(row) for row in cursor.fetchall()]
            
            conn.close()
            return rooms
            
        except Exception as e:
            raise Exception("Failed to retrieve rooms: {0}".format(str(e)))
    
    def get_rooms_by_apartment(self, apartment_number):
        """
        Get all rooms belonging to specific apartment.
        
        Args:
            apartment_number: ADSK_Номер квартиры value
        
        Returns:
            List of room dictionaries
        """
        try:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            cursor.execute(u'''
                SELECT * FROM AllRooms
                WHERE [ADSK_Номер квартиры] = ?
                ORDER BY File_Source, Room_Number
            ''', (apartment_number,))
            
            rooms = [dict(row) for row in cursor.fetchall()]
            conn.close()
            
            return rooms
            
        except Exception as e:
            raise Exception("Failed to retrieve rooms by apartment: {0}".format(str(e)))
    
    def calculate_apartment_area(self, apartment_number):
        """
        Calculate total apartment area from all rooms.
        
        Args:
            apartment_number: ADSK_Номер квартиры
        
        Returns:
            Dictionary with calculation results and discrepancies
        """
        try:
            rooms = self.get_rooms_by_apartment(apartment_number)
            
            if not rooms:
                return {
                    'apartment_number': apartment_number,
                    'room_count': 0,
                    'calculated_area': 0.0,
                    'stored_area': None,
                    'mismatch': False,
                    'mismatch_value': 0.0
                }
            
            # Calculate sum of native areas
            calculated_area = sum(
                float(room.get('Area_Native') or 0)
                for room in rooms
            )
            
            # Get stored apartment area
            stored_area = rooms[0].get('ADSK_Площадь квартиры')
            
            # Check for mismatch (tolerance 0.1%)
            mismatch = False
            mismatch_value = 0.0
            if stored_area:
                stored_area = float(stored_area)
                tolerance = stored_area * 0.001
                if abs(calculated_area - stored_area) > tolerance:
                    mismatch = True
                    mismatch_value = stored_area - calculated_area
            
            return {
                'apartment_number': apartment_number,
                'room_count': len(rooms),
                'calculated_area': round(calculated_area, 2),
                'stored_area': stored_area,
                'mismatch': mismatch,
                'mismatch_value': round(mismatch_value, 2),
                'file_sources': list(set(
                    room.get('File_Source') for room in rooms
                ))
            }
            
        except Exception as e:
            raise Exception("Area calculation failed: {0}".format(str(e)))
    
    def get_apartments_summary(self):
        """
        Get summary of all apartments with validation status.
        
        Returns:
            List of apartment summaries with error flags
        """
        try:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            # Get distinct apartments
            cursor.execute(u'''
                SELECT DISTINCT [ADSK_Номер квартиры]
                FROM AllRooms
                WHERE [ADSK_Номер квартиры] IS NOT NULL AND [ADSK_Номер квартиры] != ''
                ORDER BY [ADSK_Номер квартиры]
            ''')
            
            apartments = [row[0] for row in cursor.fetchall()]
            conn.close()
            
            summaries = []
            for apt_num in apartments:
                calc_result = self.calculate_apartment_area(apt_num)
                
                # Check for errors
                rooms = self.get_rooms_by_apartment(apt_num)
                errors = []
                
                # Check for duplicate apartments in different files
                file_sources = set(room.get('File_Source') for room in rooms)
                if len(file_sources) > 1:
                    errors.append("DUPLICATE_IN_MULTIPLE_FILES")
                
                # Check for missing apartment number in child rooms
                missing_apt_num = [
                    r for r in rooms
                    if not r.get('ADSK_Номер квартиры')
                ]
                if missing_apt_num:
                    errors.append("MISSING_APARTMENT_NUMBER")
                
                # Check for area mismatch
                if calc_result.get('mismatch'):
                    errors.append("AREA_MISMATCH")
                
                summaries.append({
                    'apartment_number': apt_num,
                    'room_count': calc_result.get('room_count'),
                    'calculated_area': calc_result.get('calculated_area'),
                    'stored_area': calc_result.get('stored_area'),
                    'mismatch_value': calc_result.get('mismatch_value'),
                    'file_sources': '; '.join(calc_result.get('file_sources', [])),
                    'errors': errors,
                    'has_errors': len(errors) > 0
                })
            
            return summaries
            
        except Exception as e:
            raise Exception("Failed to get apartments summary: {0}".format(str(e)))
    
    def log_validation_error(self, room_guid, file_source,
                            error_type, error_message):
        """
        Log validation error to tracking table.
        
        Args:
            room_guid: Room GUID
            file_source: Source file name
            error_type: Type of error
            error_message: Detailed error message
        
        Returns:
            Success status
        """
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute('''
                INSERT INTO ValidationLog
                (Timestamp, Room_GUID, File_Source, Error_Type, Error_Message)
                VALUES (?, ?, ?, ?, ?)
            ''', (
                datetime.now().isoformat(),
                room_guid,
                file_source,
                error_type,
                error_message
            ))
            
            conn.commit()
            conn.close()
            
            return True
            
        except Exception as e:
            return False
    
    def get_validation_log(self, limit=100):
        """
        Retrieve validation error log.
        
        Args:
            limit: Maximum number of records to return
        
        Returns:
            List of validation log entries
        """
        try:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT * FROM ValidationLog
                ORDER BY Timestamp DESC
                LIMIT ?
            ''', (limit,))
            
            logs = [dict(row) for row in cursor.fetchall()]
            conn.close()
            
            return logs
            
        except Exception as e:
            raise Exception("Failed to retrieve validation log: {0}".format(str(e)))
    
    def clear_file_data(self, file_source):
        """
        Clear all room data for specific file.
        Useful when re-scanning a file.
        
        Args:
            file_source: Name of RVT file
        
        Returns:
            Tuple (success: bool, message: str)
        """
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute('DELETE FROM AllRooms WHERE File_Source = ?', (file_source,))
            
            conn.commit()
            conn.close()
            
            return True, "Cleared data for file: {0}".format(file_source)
            
        except Exception as e:
            return False, "Clear failed: {0}".format(str(e))
    
    def export_to_csv(self, output_path):
        """
        Export all rooms to CSV file.
        
        Args:
            output_path: Path to output CSV file
        
        Returns:
            Tuple (success: bool, message: str)
        """
        try:
            import csv
            
            rooms = self.get_all_rooms()
            
            if not rooms:
                return False, "No rooms to export"
            
            with io.open(output_path, 'w', newline='', encoding='utf-8-sig') as csvfile:
                fieldnames = rooms[0].keys()
                writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
                
                writer.writeheader()
                writer.writerows(rooms)
            
            return True, "Exported {0} rooms to {1}".format(len(rooms), output_path)
            
        except Exception as e:
            return False, "Export failed: {0}".format(str(e))
