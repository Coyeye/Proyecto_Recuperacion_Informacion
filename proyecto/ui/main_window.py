"""
ui/main_window.py
Ventana principal de MetadatosIm en Tkinter.
Integra: SearchBar, ListView, DetailPanel, RecommendationsPanel.
"""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from typing import List, Optional
import threading

from database.db_manager import DatabaseManager, ArchivoItem
from services.ingestion   import FileIngestionService
from services.recommender import Recommender
from ui.search_bar           import SearchBar
from ui.detail_panel         import DetailPanel
from ui.recommendations_panel import RecommendationsPanel
from ui.dialogs import (DialogoConfigBD, DialogoDescripcion,
                        DialogoEstadisticas, DialogoHistorial, abrir_mapa)

AZUL      = "#0078D7"
FONDO     = "#F4F4F8"
FONDO_LST = "#FFFFFF"

# Colores por tipo de archivo en la lista
COLORES_TIPO = {
    "imagen": "#EFF6FF",
    "word":   "#E8F0FF",
    "excel":  "#EFFFEF",
    "ppt":    "#FFF5E8",
    "video":  "#FFF0F5",
    "audio":  "#F5F0FF",
    "pdf":    "#FFF8E8",
    "texto":  "#FAFAFA",
}

TIPO_ICON = {
    "imagen":"🖼","word":"📝","excel":"📊","ppt":"📋",
    "video":"🎬","audio":"🎵","pdf":"📄","texto":"📃","otro":"📁"
}


class MainWindow(tk.Tk):
    def __init__(self, db: DatabaseManager):
        super().__init__()
        self.db         = db
        self.ingestion  = FileIngestionService(db)
        self.recommender = Recommender(db)
        self._items: List[ArchivoItem] = []
        self._seleccionado: Optional[ArchivoItem] = None

        self.title("MetadatosIm — Gestor de Archivos Multimedia")
        self.geometry("1200x700")
        self.minsize(900, 550)
        self.configure(bg=FONDO)

        self._construir_menu()
        self._construir_ui()
        self._set_status("Iniciando...")

        # Conectar y cargar
        self.after(100, self._inicializar_conexion)

    # ══════════════════════════════════════════════════════════════════════
    #  CONSTRUCCIÓN UI
    # ══════════════════════════════════════════════════════════════════════

    def _construir_menu(self):
        menubar = tk.Menu(self)
        menu_h  = tk.Menu(menubar, tearoff=0)
        menu_h.add_command(label="⚙  Configuración BD...",
                           command=self._menu_config_bd)
        menu_h.add_command(label="🕑 Historial de búsquedas",
                           command=self._menu_historial)
        menu_h.add_command(label="📊 Estadísticas",
                           command=self._menu_estadisticas)
        menubar.add_cascade(label="Herramientas", menu=menu_h)
        self.config(menu=menubar)

    def _construir_ui(self):
        # ── Barra superior ────────────────────────────────────────────────
        self.search_bar = SearchBar(
            self,
            on_buscar  = self._buscar,
            on_limpiar = self._limpiar_busqueda,
            on_agregar = self._agregar_archivo,
            on_tipo    = self._filtrar_tipo,
        )
        self.search_bar.pack(fill="x")

        # ── Área principal (PanedWindow horizontal) ───────────────────────
        paned = tk.PanedWindow(self, orient="horizontal",
                               bg=FONDO, sashwidth=4,
                               sashrelief="flat")
        paned.pack(fill="both", expand=True)

        # ── Panel izquierdo: lista de archivos ────────────────────────────
        frame_lista = tk.Frame(paned, bg=FONDO)
        paned.add(frame_lista, minsize=380, width=650)

        self._construir_lista(frame_lista)

        # ── Panel central: detalle ────────────────────────────────────────
        frame_detalle = tk.Frame(paned, bg="#F8F8FC")
        paned.add(frame_detalle, minsize=220, width=270)

        self.detail = DetailPanel(
            frame_detalle, self.db,
            on_ver_mapa  = lambda la, lo, t: abrir_mapa(la, lo, t),
            on_eliminado = self._recargar
        )
        self.detail.pack(fill="both", expand=True)

        # ── Panel derecho: recomendaciones ───────────────────────────────
        frame_rec = tk.Frame(paned, bg="#F0F4FF")
        paned.add(frame_rec, minsize=200, width=260)

        self.rec_panel = RecommendationsPanel(
            frame_rec, self.recommender,
            on_seleccionar=self._seleccionar_por_id
        )
        self.rec_panel.pack(fill="both", expand=True)

        # ── Barra de estado ───────────────────────────────────────────────
        self._status_var = tk.StringVar(value="")
        status_bar = tk.Label(
            self, textvariable=self._status_var,
            bg="#E0E0E8", fg="#333", font=("Segoe UI",8),
            anchor="w", padx=8
        )
        status_bar.pack(fill="x", side="bottom")

        # Barra de progreso
        self._progress = ttk.Progressbar(
            self, mode="determinate", length=200)

    def _construir_lista(self, parent):
        # Treeview con columnas
        cols = ("icono","nombre","tipo","tamano","fecha","relevancia","gps")
        self._tree = ttk.Treeview(
            parent, columns=cols, show="headings",
            selectmode="browse"
        )
        # Encabezados
        hdrs = {"icono":"", "nombre":"Nombre", "tipo":"Tipo",
                "tamano":"Tamaño", "fecha":"Fecha",
                "relevancia":"★ Relev.", "gps":"GPS"}
        widths = {"icono":30,"nombre":280,"tipo":70,"tamano":80,
                  "fecha":130,"relevancia":65,"gps":35}
        for col in cols:
            self._tree.heading(col, text=hdrs[col],
                               command=lambda c=col: self._ordenar(c))
            self._tree.column(col, width=widths[col],
                              anchor="w" if col == "nombre" else "center")

        # Scrollbars
        sb_v = ttk.Scrollbar(parent, orient="vertical",
                             command=self._tree.yview)
        sb_h = ttk.Scrollbar(parent, orient="horizontal",
                             command=self._tree.xview)
        self._tree.configure(yscrollcommand=sb_v.set,
                             xscrollcommand=sb_h.set)
        sb_v.pack(side="right",  fill="y")
        sb_h.pack(side="bottom", fill="x")
        self._tree.pack(fill="both", expand=True)

        # Tags de color
        for tipo, color in COLORES_TIPO.items():
            self._tree.tag_configure(tipo, background=color)

        self._tree.bind("<<TreeviewSelect>>", self._on_seleccionar)
        self._tree.bind("<Double-Button-1>",  self._on_doble_clic)

        # Orden
        self._sort_col = "fecha"
        self._sort_asc = False

    # ══════════════════════════════════════════════════════════════════════
    #  INICIALIZACIÓN / CONEXIÓN
    # ══════════════════════════════════════════════════════════════════════

    def _inicializar_conexion(self):
        ok, err = self.db.test_conexion()
        if ok:
            self._set_status(
                f"✔ Conectado a MySQL → {self.db.config['database']}")
            self._recargar()
            threading.Thread(
                target=self.recommender.construir_modelo,
                daemon=True).start()
        else:
            self._set_status(f"✘ Sin conexión: {err}")
            messagebox.showwarning(
                "Sin conexión",
                f"No se pudo conectar a MySQL:\n\n{err}\n\n"
                "Ve a Herramientas → Configuración BD para ajustar\n"
                "los datos de conexión.")

    # ══════════════════════════════════════════════════════════════════════
    #  LISTA DE ARCHIVOS
    # ══════════════════════════════════════════════════════════════════════

    def _recargar(self, filtro_tipo: str = None):
        if not self.db:
            return
        try:
            self._items = self.db.listar_todos(filtro_tipo)
            self._poblar_lista(self._items)
            self._set_status(
                f"{len(self._items)} archivo(s) en la base de datos.")
        except Exception as e:
            self._set_status(f"Error al cargar: {e}")

    def _poblar_lista(self, items: List[ArchivoItem]):
        self._tree.delete(*self._tree.get_children())
        for a in items:
            tam = (f"{a.tamano_bytes/1_048_576:.1f}MB"
                   if a.tamano_bytes >= 1_048_576
                   else f"{a.tamano_bytes/1024:.0f}KB")
            fecha = (a.fecha_creacion.strftime("%d/%m/%Y %H:%M")
                     if hasattr(a.fecha_creacion, "strftime") else "")
            icono = TIPO_ICON.get(a.tipo, "📁")
            self._tree.insert(
                "", "end",
                iid=str(a.id),
                values=(icono, a.nombre, a.tipo, tam,
                        fecha, a.relevancia, "📍" if a.tiene_gps else ""),
                tags=(a.tipo,)
            )

    def _on_seleccionar(self, event=None):
        sel = self._tree.selection()
        if not sel:
            return
        id_ = int(sel[0])
        item = next((a for a in self._items if a.id == id_), None)
        if item:
            self._seleccionado = item
            self.detail.mostrar(item)
            # Recomendaciones en hilo aparte para no bloquear UI
            threading.Thread(
                target=self._actualizar_recomendaciones,
                args=(item,), daemon=True).start()

    def _on_doble_clic(self, event=None):
        """Doble clic abre el archivo."""
        if self._seleccionado:
            self.detail._abrir()

    def _seleccionar_por_id(self, id_: int):
        """Selecciona un archivo desde el panel de recomendaciones."""
        item = next((a for a in self._items if a.id == id_), None)
        if item:
            self._tree.selection_set(str(id_))
            self._tree.see(str(id_))
            self._seleccionado = item
            self.detail.mostrar(item)
        else:
            # Recargar y buscar
            self._recargar()
            self.after(200, lambda: self._seleccionar_por_id(id_))

    def _actualizar_recomendaciones(self, item: ArchivoItem):
        try:
            self.rec_panel.actualizar_por_archivo(item.id, item.tipo)
        except Exception:
            pass

    def _ordenar(self, col: str):
        if col == self._sort_col:
            self._sort_asc = not self._sort_asc
        else:
            self._sort_col = col
            self._sort_asc = True
        key_map = {
            "nombre":    lambda a: a.nombre.lower(),
            "tipo":      lambda a: a.tipo,
            "tamano":    lambda a: a.tamano_bytes,
            "fecha":     lambda a: a.fecha_creacion,
            "relevancia":lambda a: a.relevancia,
            "gps":       lambda a: int(a.tiene_gps),
        }
        key = key_map.get(col, lambda a: a.nombre)
        self._items.sort(key=key, reverse=not self._sort_asc)
        self._poblar_lista(self._items)

    # ══════════════════════════════════════════════════════════════════════
    #  BÚSQUEDA
    # ══════════════════════════════════════════════════════════════════════

    def _buscar(self, termino: str):
        if not termino:
            return
        try:
            self._items = self.db.buscar(termino)
            self._poblar_lista(self._items)
            self._set_status(
                f"{len(self._items)} resultado(s) para «{termino}».")
            # Recomendaciones por búsqueda
            threading.Thread(
                target=self.rec_panel.actualizar_por_busqueda,
                args=(termino,), daemon=True).start()
        except Exception as e:
            self._set_status(f"Error en búsqueda: {e}")

    def _limpiar_busqueda(self):
        self._recargar()

    def _filtrar_tipo(self, tipo: str):
        filtro = None if tipo == "Todos" else tipo
        self._recargar(filtro)

    # ══════════════════════════════════════════════════════════════════════
    #  AGREGAR ARCHIVO(S)
    # ══════════════════════════════════════════════════════════════════════

    def _agregar_archivo(self):
        rutas = filedialog.askopenfilenames(
            title="Seleccionar archivo(s) para almacenar",
            filetypes=[
                ("Todos los archivos soportados",
                 "*.jpg *.jpeg *.png *.bmp *.tiff *.gif "
                 "*.docx *.doc *.xlsx *.xls *.pptx *.ppt *.pdf "
                 "*.mp4 *.avi *.mkv *.mov *.wmv "
                 "*.mp3 *.wav *.ogg *.flac *.m4a "
                 "*.txt *.csv *.xml *.json *.md"),
                ("Imágenes",      "*.jpg *.jpeg *.png *.bmp *.tiff *.gif"),
                ("Office",        "*.docx *.xlsx *.pptx *.doc *.xls *.ppt"),
                ("Video",         "*.mp4 *.avi *.mkv *.mov *.wmv"),
                ("Audio",         "*.mp3 *.wav *.ogg *.flac *.m4a"),
                ("Texto",         "*.txt *.csv *.xml *.json *.md"),
                ("Todos",         "*.*"),
            ]
        )
        if not rutas:
            return

        desc = ""
        if len(rutas) == 1:
            from pathlib import Path
            dlg = DialogoDescripcion(self, Path(rutas[0]).name)
            self.wait_window(dlg)
            desc = dlg.descripcion

        ok_count = err_count = 0
        total = len(rutas)

        for i, ruta in enumerate(rutas, 1):
            self._set_status(
                f"Procesando {i}/{total}: {ruta.split('/')[-1]}")
            self.update_idletasks()
            exito, msg, _ = self.ingestion.ingestar(ruta, desc)
            if exito:
                ok_count += 1
            else:
                err_count += 1

        self._set_status(
            f"Cargados: {ok_count} archivos. Errores: {err_count}.")
        self._recargar()
        # Reconstruir modelo de recomendaciones
        threading.Thread(
            target=self.recommender.construir_modelo, daemon=True).start()

    # ══════════════════════════════════════════════════════════════════════
    #  MENÚ
    # ══════════════════════════════════════════════════════════════════════

    def _menu_config_bd(self):
        dlg = DialogoConfigBD(self, self.db)
        self.wait_window(dlg)
        if dlg.result:
            self._inicializar_conexion()

    def _menu_historial(self):
        DialogoHistorial(self, self.db)

    def _menu_estadisticas(self):
        DialogoEstadisticas(self, self.db)

    # ══════════════════════════════════════════════════════════════════════
    #  HELPERS
    # ══════════════════════════════════════════════════════════════════════

    def _set_status(self, msg: str):
        self._status_var.set(f"  {msg}")

    def on_close(self):
        self.db.close()
        self.destroy()
