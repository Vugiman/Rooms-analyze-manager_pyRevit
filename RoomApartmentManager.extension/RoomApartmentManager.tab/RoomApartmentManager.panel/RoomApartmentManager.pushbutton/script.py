# -*- coding: utf-8 -*-
"""
Room & Apartment Manager - pyRevit Tool Button Script
Place this in pyRevit commands directory with proper context

Context:
    - contextType: zero-doc or active-doc
    - requiresUI: True
    - engine: IronPython
"""

from pyrevit import revit, forms
from Autodesk.Revit.DB import Document
import os
import sys

# Get directory of this script
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

def main():
    """Execute Room & Apartment Manager."""
    try:
        # Get active document
        doc = revit.doc
        
        if doc is None or doc.IsFamilyDocument:
            forms.alert(
                "Please open a Revit project (not a family file).",
                title="Invalid Document"
            )
            return
        
        # Add script directory to path if needed
        if SCRIPT_DIR not in sys.path:
            sys.path.insert(0, SCRIPT_DIR)
        
        # Import and launch
        from db_handler import DatabaseHandler
        from harvester import RoomHarvester
        from interface import MainWindowLogic
        
        # Create WPF window using pyRevit forms
        from System.Windows import Window
        
        # Read XAML
        xaml_file = os.path.join(SCRIPT_DIR, 'MainWindow.xaml')
        
        if not os.path.exists(xaml_file):
            forms.alert(
                "XAML file not found: {0}".format(xaml_file),
                title="Missing File"
            )
            return
        
        # Use pyRevit's WPF window wrapper
        try:
            window = forms.WPFWindow(xaml_file)
            window.setup_components()
            
            # Initialize logic
            logic = MainWindowLogic(window, doc)
            
            # Show window
            window.show()
            
        except Exception:
            # Fallback: Use direct interface launch
            from interface import launch_interface
            launch_interface(doc)
    
    except Exception as e:
        import traceback
        error_msg = "Error launching Room & Apartment Manager:\n\n{0}\n\n".format(str(e))
        error_msg += "Traceback:\n{0}".format(traceback.format_exc())
        
        forms.alert(
            error_msg,
            title="Room & Apartment Manager - Error"
        )


if __name__ == '__main__':
    main()
