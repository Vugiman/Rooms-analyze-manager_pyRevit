# -*- coding: utf-8 -*-
"""
WPF Interface Module for Room & Apartment Manager
Implements the main window and user interactions
"""

import clr
import io
clr.AddReference('PresentationFramework')
clr.AddReference('PresentationCore')
clr.AddReference('WindowsBase')
clr.AddReference('System.Xml')

from System.Windows import Window, Application, MessageBox, MessageBoxButton, MessageBoxResult, MessageBoxImage
from System.Windows.Controls import DataGrid
from System.Collections.ObjectModel import ObservableCollection
from System import EventHandler
from System.Windows import RoutedEventArgs
from System.IO import Path
from datetime import datetime
import os
from db_handler import DatabaseHandler
from harvester import RoomHarvester


class MainWindowLogic:
    """
    Handles the main window logic and event handlers.
    Bridges WPF UI and backend functionality.
    """
    
    def __init__(self, window, revit_doc):
        """
        Initialize main window logic.
        
        Args:
            window: WPF window instance
            revit_doc: Revit document (from pyRevit)
        """
        self.window = window
        self.revit_doc = revit_doc
        
        # Initialize database
        db_path = self._get_db_path()
        self.db = DatabaseHandler(db_path)
        
        # UI References
        self.harvest_button = window.FindName("HarvestButton")
        self.refresh_button = window.FindName("RefreshButton")
        self.export_button = window.FindName("ExportButton")
        self.clear_button = window.FindName("ClearButton")
        
        self.apartments_grid = window.FindName("ApartmentsGrid")
        self.rooms_grid = window.FindName("RoomsGrid")
        self.validation_log_grid = window.FindName("ValidationLogGrid")
        
        self.status_text = window.FindName("StatusText")
        self.detail_status_text = window.FindName("DetailStatusText")
        self.loading_indicator = window.FindName("LoadingIndicator")
        self.success_indicator = window.FindName("SuccessIndicator")
        
        # Statistics
        self.stats_apartments = window.FindName("StatsApartmentsCount")
        self.stats_rooms = window.FindName("StatsRoomsCount")
        self.stats_errors = window.FindName("StatsErrorCount")
        self.stats_validation = window.FindName("StatsValidationCount")
        self.stats_updated = window.FindName("StatsLastUpdated")
        
        # Connect event handlers
        self._connect_events()
        
        # Load initial data
        self._refresh_all_data()
    
    def _get_db_path(self):
        """Get database path from pyRevit environment."""
        try:
            # Typical pyRevit data folder
            from pyrevit import USER_ROAMING_DIR
            
            db_dir = os.path.join(USER_ROAMING_DIR, 'RoomApartmentManager')
            if not os.path.exists(db_dir):
                os.makedirs(db_dir)
            
            return os.path.join(db_dir, 'rooms_apartments.db')
        except:
            # Fallback to local directory
            db_dir = os.path.join(
                os.path.dirname(__file__),
                'database'
            )
            if not os.path.exists(db_dir):
                os.makedirs(db_dir)
            return os.path.join(db_dir, 'rooms_apartments.db')
    
    def _connect_events(self):
        """Connect UI event handlers."""
        self.harvest_button.Click += self._on_harvest_click
        self.refresh_button.Click += self._on_refresh_click
        self.export_button.Click += self._on_export_click
        self.clear_button.Click += self._on_clear_click
    
    def _on_harvest_click(self, sender, e):
        """Handle harvest button click."""
        try:
            self._set_loading(True)
            self.status_text.Text = "Harvesting rooms..."
            
            # Create harvester
            harvester = RoomHarvester(self.revit_doc, self.db)
            
            # Run harvest
            result = harvester.harvest_all()
            
            # Display results
            self._display_harvest_results(result)
            
            # Refresh grids
            self._refresh_all_data()
            
            self.status_text.Text = "Harvest complete: {0} rooms".format(result.get('total_rooms_processed', 0))
            self.detail_status_text.Text = (
                "Active: {0} | Linked: {1} | Apartments: {2}".format(
                    result.get('active_document_rooms', 0),
                    result.get('linked_files_rooms', 0),
                    result.get('apartments_count', 0)
                )
            )
            
            self._set_loading(False)
            self._set_success(True)
            
        except Exception as e:
            self._set_loading(False)
            MessageBox.Show(
                "Error during harvest: {0}".format(str(e)),
                "Harvest Error",
                MessageBoxButton.OK,
                MessageBoxImage.Error
            )
            self.status_text.Text = "Harvest failed"
    
    def _on_refresh_click(self, sender, e):
        """Handle refresh button click."""
        try:
            self._set_loading(True)
            self.status_text.Text = "Refreshing data..."
            self._refresh_all_data()
            self.status_text.Text = "Data refreshed"
            self._set_loading(False)
            self._set_success(True)
        except Exception as e:
            self._set_loading(False)
            MessageBox.Show(
                "Error refreshing data: {0}".format(str(e)),
                "Refresh Error",
                MessageBoxButton.OK,
                MessageBoxImage.Error
            )
    
    def _on_export_click(self, sender, e):
        """Handle export button click."""
        try:
            # Show save file dialog
            from System.Windows.Forms import SaveFileDialog, DialogResult
            
            dialog = SaveFileDialog()
            dialog.Filter = "CSV Files (*.csv)|*.csv|All Files (*.*)|*.*"
            dialog.DefaultExt = "csv"
            dialog.FileName = "rooms_apartments_{0}.csv".format(datetime.now().strftime('%Y%m%d_%H%M%S'))
            
            if dialog.ShowDialog() == DialogResult.OK:
                success, message = self.db.export_to_csv(dialog.FileName)
                
                if success:
                    MessageBox.Show(
                        message,
                        "Export Successful",
                        MessageBoxButton.OK,
                        MessageBoxImage.Information
                    )
                else:
                    MessageBox.Show(
                        message,
                        "Export Error",
                        MessageBoxButton.OK,
                        MessageBoxImage.Error
                    )
        except Exception as e:
            MessageBox.Show(
                "Error exporting data: {0}".format(str(e)),
                "Export Error",
                MessageBoxButton.OK,
                MessageBoxImage.Error
            )
    
    def _on_clear_click(self, sender, e):
        """Handle clear button click."""
        try:
            result = MessageBox.Show(
                "Are you sure you want to clear all data?\nThis action cannot be undone.",
                "Clear All Data",
                MessageBoxButton.YesNo,
                MessageBoxImage.Warning
            )
            
            if result == MessageBoxResult.Yes:
                self._set_loading(True)
                
                # Get all unique files
                rooms = self.db.get_all_rooms()
                files = set(room.get('File_Source') for room in rooms)
                
                # Clear each file
                for file_name in files:
                    self.db.clear_file_data(file_name)
                
                # Refresh
                self._refresh_all_data()
                
                self.status_text.Text = "All data cleared"
                self._set_loading(False)
                self._set_success(True)
        
        except Exception as e:
            self._set_loading(False)
            MessageBox.Show(
                "Error clearing data: {0}".format(str(e)),
                "Clear Error",
                MessageBoxButton.OK,
                MessageBoxImage.Error
            )
    
    def _refresh_all_data(self):
        """Refresh all data grids."""
        try:
            # Refresh apartments summary
            self._refresh_apartments_grid()
            
            # Refresh all rooms
            self._refresh_rooms_grid()
            
            # Refresh validation log
            self._refresh_validation_log()
            
            # Refresh statistics
            self._refresh_statistics()
        
        except Exception as e:
            raise Exception("Error refreshing data: {0}".format(str(e)))
    
    def _refresh_apartments_grid(self):
        """Refresh apartments summary grid."""
        try:
            summary = self.db.get_apartments_summary()
            
            collection = ObservableCollection[object]()
            for apt in summary:
                collection.Add(apt)
            
            self.apartments_grid.ItemsSource = collection
        
        except Exception as e:
            raise Exception("Error refreshing apartments grid: {0}".format(str(e)))
    
    def _refresh_rooms_grid(self):
        """Refresh all rooms grid."""
        try:
            rooms = self.db.get_all_rooms()
            
            collection = ObservableCollection[object]()
            for room in rooms:
                collection.Add(room)
            
            self.rooms_grid.ItemsSource = collection
        
        except Exception as e:
            raise Exception("Error refreshing rooms grid: {0}".format(str(e)))
    
    def _refresh_validation_log(self):
        """Refresh validation log grid."""
        try:
            logs = self.db.get_validation_log(limit=200)
            
            collection = ObservableCollection[object]()
            for log in logs:
                collection.Add(log)
            
            self.validation_log_grid.ItemsSource = collection
        
        except Exception as e:
            raise Exception("Error refreshing validation log: {0}".format(str(e)))
    
    def _refresh_statistics(self):
        """Refresh statistics display."""
        try:
            summary = self.db.get_apartments_summary()
            rooms = self.db.get_all_rooms()
            logs = self.db.get_validation_log(limit=1000)
            
            # Calculate statistics
            total_apartments = len(summary)
            total_rooms = len(rooms)
            apartments_with_errors = sum(1 for apt in summary if apt.get('has_errors'))
            validation_issues = len([log for log in logs if log.get('Error_Type') == 'VALIDATION_ERROR'])
            
            # Update UI
            self.stats_apartments.Text = str(total_apartments)
            self.stats_rooms.Text = str(total_rooms)
            self.stats_errors.Text = str(apartments_with_errors)
            self.stats_validation.Text = str(validation_issues)
            self.stats_updated.Text = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        
        except Exception as e:
            raise Exception("Error calculating statistics: {0}".format(str(e)))
    
    def _display_harvest_results(self, result):
        """
        Display harvest results in a message box.
        
        Args:
            result: Harvest result dictionary
        """
        try:
            message_lines = []
            
            if result.get('success'):
                message_lines.append("✓ Harvest completed successfully\n")
                message_lines.append("Active Document: {0} rooms".format(result.get('active_document_rooms', 0)))
                message_lines.append("Linked Files: {0} rooms".format(result.get('linked_files_rooms', 0)))
                message_lines.append("Total Processed: {0} rooms".format(result.get('total_rooms_processed', 0)))
                message_lines.append("Apartments Found: {0}".format(result.get('apartments_count', 0)))
                message_lines.append("Apartments with Errors: {0}\n".format(result.get('apartments_with_errors', 0)))
                
                # Add errors if any
                if result.get('errors'):
                    message_lines.append("ERRORS:")
                    for error in result.get('errors', [])[:5]:
                        message_lines.append("  • {0}".format(error))
                    if len(result.get('errors', [])) > 5:
                        message_lines.append("  ... and {0} more".format(len(result.get('errors', [])) - 5))
                
                # Add warnings if any
                if result.get('warnings'):
                    message_lines.append("\nWARNINGS:")
                    for warning in result.get('warnings', [])[:5]:
                        message_lines.append("  • {0}".format(warning))
                    if len(result.get('warnings', [])) > 5:
                        message_lines.append("  ... and {0} more".format(len(result.get('warnings', [])) - 5))
            else:
                message_lines.append("✗ Harvest failed")
                message_lines.append("Error: {0}".format(result.get('error', 'Unknown error')))
            
            message = "\n".join(message_lines)
            
            MessageBox.Show(
                message,
                "Harvest Results",
                MessageBoxButton.OK,
                MessageBoxImage.Information if result.get('success') else MessageBoxImage.Error
            )
        
        except Exception as e:
            MessageBox.Show(
                "Error displaying harvest results: {0}".format(str(e)),
                "Display Error",
                MessageBoxButton.OK,
                MessageBoxImage.Error
            )
    
    def _set_loading(self, is_loading):
        """Set loading indicator visibility."""
        from System.Windows import Visibility
        
        if is_loading:
            self.loading_indicator.Visibility = Visibility.Visible
            self.success_indicator.Visibility = Visibility.Collapsed
        else:
            self.loading_indicator.Visibility = Visibility.Collapsed
    
    def _set_success(self, show_success):
        """Set success indicator visibility."""
        from System.Windows import Visibility
        
        if show_success:
            self.success_indicator.Visibility = Visibility.Visible
        else:
            self.success_indicator.Visibility = Visibility.Collapsed


def launch_interface(revit_doc):
    """
    Launch the Room & Apartment Manager interface.
    
    Args:
        revit_doc: Revit document from pyRevit context
    
    Returns:
        Application window instance
    """
    try:
        # Load XAML
        xaml_path = os.path.join(
            os.path.dirname(__file__),
            'MainWindow.xaml'
        )
        
        if not os.path.exists(xaml_path):
            raise Exception("XAML file not found: {0}".format(xaml_path))
        
        # Read XAML
        with io.open(xaml_path, 'r', encoding='utf-8') as f:
            xaml_content = f.read()
        
        # Correct imports for IronPython
        from System.IO import StringReader
        from System.Xml import XmlReader
        from System.Windows.Markup import XamlReader
        
        # 1. Create StringReader from text
        str_reader = StringReader(xaml_content)
        
        # 2. Create XmlReader from StringReader
        xml_reader = XmlReader.Create(str_reader)
        
        # 3. Load Window from XmlReader
        window = XamlReader.Load(xml_reader)
        
        # Initialize logic
        logic = MainWindowLogic(window, revit_doc)
        
        # Show window
        window.ShowDialog()
        
        return window
    
    except Exception as e:
        raise Exception("Error launching interface: {0}".format(str(e)))


if __name__ == "__main__":
    # This section allows testing when running directly
    from Autodesk.Revit.UI import UIApplication
    
    try:
        # In pyRevit context, use:
        # from pyrevit import forms
        # window = forms.WPFWindow(...)
        
        # For standalone testing:
        print("This module should be called from pyRevit context")
    except Exception as e:
        print("Error: {0}".format(str(e)))
