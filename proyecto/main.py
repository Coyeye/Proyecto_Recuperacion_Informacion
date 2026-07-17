"""
main.py — Punto de entrada de MetadatosIm (Python + Tkinter + MySQL)
"""

import sys
import tkinter as tk
from tkinter import messagebox

from database.db_manager import DatabaseManager
from ui.main_window import MainWindow


def main():
    # Leer configuración por defecto
    # Cámbia estos valores o usa Herramientas → Configuración BD en la app
    db = DatabaseManager(
        host     = "localhost",
        database = "metadatos_db",
        user     = "root",
        password = "8p64!&1GWa%!6p#"          # ← pon tu contraseña aquí
    )

    app = MainWindow(db)
    app.protocol("WM_DELETE_WINDOW", app.on_close)
    app.mainloop()


if __name__ == "__main__":
    main()
