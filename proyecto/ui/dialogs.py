"""
ui/dialogs.py
Diálogos de la aplicación: configuración BD, descripción de archivo,
estadísticas, historial de búsquedas y visor de mapa.
"""

import tkinter as tk
from tkinter import ttk, messagebox
import webbrowser
from typing import Optional
from database.db_manager import DatabaseManager

AZUL  = "#0078D7"
FONDO = "#F8F8FC"


# ── Configuración de Base de Datos ─────────────────────────────────────────
class DialogoConfigBD(tk.Toplevel):
    def __init__(self, parent, db: DatabaseManager):
        super().__init__(parent)
        self.db     = db
        self.result = False
        self.title("Configuración de base de datos")
        self.resizable(False, False)
        self.grab_set()
        self._construir()
        self._centrar(parent)

    def _construir(self):
        frame = tk.Frame(self, bg=FONDO, padx=20, pady=15)
        frame.pack(fill="both", expand=True)

        campos = [
            ("Servidor:",     "host",     self.db.config.get("host","localhost")),
            ("Base de datos:","database", self.db.config.get("database","metadatos_db")),
            ("Usuario:",      "user",     self.db.config.get("user","root")),
            ("Contraseña:",   "password", self.db.config.get("password","")),
        ]
        self._vars = {}
        for i, (lbl, key, default) in enumerate(campos):
            tk.Label(frame, text=lbl, bg=FONDO,
                     font=("Segoe UI",9), anchor="e",
                     width=14).grid(row=i, column=0, pady=5, sticky="e")
            var = tk.StringVar(value=default)
            show = "*" if key == "password" else ""
            entry = tk.Entry(frame, textvariable=var,
                             show=show, width=28,
                             font=("Segoe UI",9))
            entry.grid(row=i, column=1, pady=5, padx=(8,0))
            self._vars[key] = var

        # Botón guardar
        tk.Button(
            frame, text="Guardar y reconectar",
            bg=AZUL, fg="white", relief="flat",
            font=("Segoe UI",9,"bold"), cursor="hand2",
            command=self._guardar
        ).grid(row=len(campos), column=0, columnspan=2,
               pady=(15,0), ipadx=10, ipady=4)

    def _guardar(self):
        h = self._vars["host"].get().strip()
        d = self._vars["database"].get().strip()
        u = self._vars["user"].get().strip()
        p = self._vars["password"].get()
        self.db.guardar_config(h, d, u, p)
        ok, err = self.db.test_conexion()
        if ok:
            messagebox.showinfo("Conexión exitosa",
                                f"Conectado a {d} en {h}", parent=self)
            self.result = True
            self.destroy()
        else:
            messagebox.showerror("Error de conexión", err, parent=self)

    def _centrar(self, parent):
        self.update_idletasks()
        x = parent.winfo_x() + (parent.winfo_width()  - self.winfo_width())  // 2
        y = parent.winfo_y() + (parent.winfo_height() - self.winfo_height()) // 2
        self.geometry(f"+{x}+{y}")


# ── Descripción de archivo ─────────────────────────────────────────────────
class DialogoDescripcion(tk.Toplevel):
    def __init__(self, parent, nombre_archivo: str):
        super().__init__(parent)
        self.descripcion = ""
        self.title("Descripción del archivo")
        self.resizable(False, False)
        self.grab_set()
        self._construir(nombre_archivo)
        self._centrar(parent)

    def _construir(self, nombre: str):
        frame = tk.Frame(self, bg=FONDO, padx=20, pady=15)
        frame.pack(fill="both", expand=True)

        tk.Label(frame, text=f"Archivo: {nombre[:50]}",
                 bg=FONDO, font=("Segoe UI",9,"bold")).pack(anchor="w")
        tk.Label(frame, text="Descripción / etiquetas (opcional):",
                 bg=FONDO, font=("Segoe UI",9)).pack(anchor="w", pady=(8,2))

        self._var = tk.StringVar()
        entry = tk.Entry(frame, textvariable=self._var,
                         width=45, font=("Segoe UI",9))
        entry.pack(fill="x", ipady=4)
        entry.insert(0, "Ej: vacaciones 2024, foto familia, reporte enero")
        entry.config(fg="gray")
        entry.bind("<FocusIn>",  lambda e: (
            entry.delete(0,"end"), entry.config(fg="black"))
            if entry.cget("fg") == "gray" else None)
        entry.focus()

        frame_btns = tk.Frame(frame, bg=FONDO)
        frame_btns.pack(pady=(12,0))

        tk.Button(frame_btns, text="Aceptar",
                  bg=AZUL, fg="white", relief="flat",
                  font=("Segoe UI",9), cursor="hand2",
                  command=self._aceptar).pack(side="left", ipadx=12, ipady=3)
        tk.Button(frame_btns, text="Sin descripción",
                  bg="#888", fg="white", relief="flat",
                  font=("Segoe UI",9), cursor="hand2",
                  command=self.destroy).pack(side="left", padx=8,
                                             ipadx=8, ipady=3)

    def _aceptar(self):
        self.descripcion = self._var.get().strip()
        self.destroy()

    def _centrar(self, parent):
        self.update_idletasks()
        x = parent.winfo_x() + (parent.winfo_width()  - self.winfo_width())  // 2
        y = parent.winfo_y() + (parent.winfo_height() - self.winfo_height()) // 2
        self.geometry(f"+{x}+{y}")


# ── Estadísticas ───────────────────────────────────────────────────────────
class DialogoEstadisticas(tk.Toplevel):
    def __init__(self, parent, db: DatabaseManager):
        super().__init__(parent)
        self.title("Estadísticas del repositorio")
        self.geometry("420x300")
        self.grab_set()
        self._construir(db)
        self._centrar(parent)

    def _construir(self, db: DatabaseManager):
        frame = tk.Frame(self, bg=FONDO)
        frame.pack(fill="both", expand=True, padx=10, pady=10)
        tk.Label(frame, text="Archivos por tipo",
                 bg=FONDO, font=("Segoe UI",10,"bold")).pack(anchor="w")

        cols = ("Tipo","Total","Total MB")
        tree = ttk.Treeview(frame, columns=cols,
                            show="headings", height=10)
        for col in cols:
            tree.heading(col, text=col)
            tree.column(col, width=120, anchor="center")
        scroll = ttk.Scrollbar(frame, orient="vertical",
                               command=tree.yview)
        tree.configure(yscrollcommand=scroll.set)
        tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")

        try:
            for row in db.estadisticas():
                tree.insert("", "end", values=(
                    row["tipo"], row["total"],
                    f'{row["total_mb"] or 0:.2f}'))
        except Exception as e:
            tree.insert("", "end", values=("Error", str(e), ""))

    def _centrar(self, parent):
        self.update_idletasks()
        x = parent.winfo_x() + (parent.winfo_width()  - self.winfo_width())  // 2
        y = parent.winfo_y() + (parent.winfo_height() - self.winfo_height()) // 2
        self.geometry(f"+{x}+{y}")


# ── Historial de búsquedas ─────────────────────────────────────────────────
class DialogoHistorial(tk.Toplevel):
    def __init__(self, parent, db: DatabaseManager):
        super().__init__(parent)
        self.title("Historial de búsquedas")
        self.geometry("420x320")
        self.grab_set()
        self._construir(db)
        self._centrar(parent)

    def _construir(self, db: DatabaseManager):
        frame = tk.Frame(self, bg=FONDO)
        frame.pack(fill="both", expand=True, padx=10, pady=10)
        tk.Label(frame, text="Búsquedas recientes",
                 bg=FONDO, font=("Segoe UI",10,"bold")).pack(anchor="w")

        cols = ("Término","Fecha")
        tree = ttk.Treeview(frame, columns=cols,
                            show="headings", height=12)
        tree.heading("Término", text="Término buscado")
        tree.heading("Fecha",   text="Fecha")
        tree.column("Término", width=220)
        tree.column("Fecha",   width=160, anchor="center")
        scroll = ttk.Scrollbar(frame, orient="vertical",
                               command=tree.yview)
        tree.configure(yscrollcommand=scroll.set)
        tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")

        try:
            for row in db.historial(50):
                fecha = (row["fecha"].strftime("%d/%m/%Y %H:%M")
                         if hasattr(row["fecha"], "strftime")
                         else str(row["fecha"]))
                tree.insert("", "end",
                            values=(row["termino"], fecha))
        except Exception as e:
            tree.insert("", "end", values=(f"Error: {e}", ""))

    def _centrar(self, parent):
        self.update_idletasks()
        x = parent.winfo_x() + (parent.winfo_width()  - self.winfo_width())  // 2
        y = parent.winfo_y() + (parent.winfo_height() - self.winfo_height()) // 2
        self.geometry(f"+{x}+{y}")


# ── Visor de mapa ──────────────────────────────────────────────────────────
def abrir_mapa(lat: float, lon: float, titulo: str = ""):
    """Abre Google Maps en el navegador predeterminado."""
    url = (f"https://www.google.com/maps/search/"
           f"?api=1&query={lat},{lon}")
    webbrowser.open(url)
