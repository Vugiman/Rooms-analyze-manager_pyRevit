#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Main pyRevit Script for Room & Apartment Manager Tool
Execute from pyRevit to launch the WPF interface

Compatibility:
    - Revit 2024/2025
    - pyRevit with WPF support
    - IronPython 2.7+
"""

from Autodesk.Revit.DB import Document
from pyrevit import revit, forms
import os
import sys

# Add module path
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)


def main():
    """Main entry point for pyRevit."""
    try:
        # Get active document
        doc = revit.doc
        
        if doc is None:
            forms.alert(
                "No active document found.\nPlease open a Revit project first.",
                title="No Document"
            )
            return
        
        # Import interface module
        from interface import launch_interface
        
        # Launch interface
        window = launch_interface(doc)
        
    except ImportError as import_err:
        forms.alert(
            "Import Error: {0}\n\n"
            "Make sure all modules are in the same directory:\n"
            "  - db_handler.py\n"
            "  - harvester.py\n"
            "  - interface.py\n"
            "  - MainWindow.xaml".format(str(import_err)),
            title="Module Not Found"
        )
    except Exception as e:
        forms.alert(
            "Error: {0}\n\nScript Directory: {1}".format(str(e), SCRIPT_DIR),
            title="Room & Apartment Manager - Error"
        )


if __name__ == '__main__':
    main()
