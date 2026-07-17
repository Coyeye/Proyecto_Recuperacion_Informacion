"""
ui/recommendations_panel.py
Panel de recomendaciones automáticas (parte inferior o lateral).
Muestra: similares por contenido, mismo tipo, más populares.
"""

import tkinter as tk
from tkinter import ttk
from typing import Callable, List
from database.db_manager import ArchivoItem
from services.recommender import Recommender

FONDO      = "#F0F4FF"
AZUL       = "#0078D7"
AZUL_CLARO = "#E8F0FF"
GRIS       = "#555555"


class RecommendationsPanel(tk.Frame):
    def __init__(self, parent, recommender: Recommender,
                 on_seleccionar: Callable[[int], None], **kwargs):
        super().__init__(parent, bg=FONDO, **kwargs)
        self._rec           = recommender
        self._on_seleccionar = on_seleccionar
        self._construir_ui()

    def _construir_ui(self):
        # Título
        tk.Label(
            self, text="💡 Recomendaciones",
            bg=AZUL, fg="white",
            font=("Segoe UI", 9, "bold"),
            anchor="w", padx=8
        ).pack(fill="x")

        # Pestañas
        self._nb = ttk.Notebook(self)
        self._nb.pack(fill="both", expand=True)

        self._tab_similares = self._crear_tab("Similares")
        self._tab_tipo      = self._crear_tab("Mismo tipo")
        self._tab_populares = self._crear_tab("Populares")

    def _crear_tab(self, titulo: str) -> tk.Frame:
        frame = tk.Frame(self._nb, bg=FONDO)
        self._nb.add(frame, text=titulo)

        # Listbox con scrollbar
        scroll = tk.Scrollbar(frame)
        scroll.pack(side="right", fill="y")
        lb = tk.Listbox(
            frame, yscrollcommand=scroll.set,
            bg=FONDO, fg=GRIS,
            font=("Segoe UI", 9),
            relief="flat", selectbackground=AZUL_CLARO,
            selectforeground=AZUL, cursor="hand2",
            activestyle="none"
        )
        lb.pack(fill="both", expand=True)
        scroll.config(command=lb.yview)
        lb.bind("<Double-Button-1>",
                lambda e, l=lb: self._doble_clic(l))

        # Guardar referencia a la listbox y los items
        frame._lb    = lb
        frame._items: List[ArchivoItem] = []
        return frame

    def _doble_clic(self, lb: tk.Listbox):
        sel = lb.curselection()
        if not sel:
            return
        frame = lb.master
        idx = sel[0]
        if idx < len(frame._items):
            self._on_seleccionar(frame._items[idx].id)

    # ── API pública ────────────────────────────────────────────────────────
    def actualizar_por_archivo(self, archivo_id: int, tipo: str):
        """Llamar cuando el usuario selecciona un archivo."""
        similares = self._rec.recomendar_similares(archivo_id, n=8)
        self._poblar(self._tab_similares, similares,
                     mostrar_score=True, label_score="sim")

        mismo_tipo = self._rec.recomendar_mismo_tipo(tipo, archivo_id, n=8)
        self._poblar(self._tab_tipo, mismo_tipo,
                     mostrar_score=False)

        populares = self._rec._recomendar_por_popularidad(8, archivo_id)
        self._poblar(self._tab_populares, populares,
                     mostrar_score=True, label_score="★")

    def actualizar_por_busqueda(self, query: str):
        """Llamar cuando el usuario hace una búsqueda."""
        recomendados = self._rec.recomendar_por_query(query, n=8)
        self._poblar(self._tab_similares, recomendados,
                     mostrar_score=True, label_score="rel")

        populares = self._rec._recomendar_por_popularidad(8)
        self._poblar(self._tab_populares, populares,
                     mostrar_score=True, label_score="★")

    def limpiar(self):
        for tab in [self._tab_similares, self._tab_tipo, self._tab_populares]:
            tab._lb.delete(0, "end")
            tab._items = []

    # ── Helpers ────────────────────────────────────────────────────────────
    def _poblar(self, tab: tk.Frame, items: List[ArchivoItem],
                mostrar_score: bool = False, label_score: str = ""):
        lb = tab._lb
        lb.delete(0, "end")
        tab._items = items
        if not items:
            lb.insert("end", "  (sin sugerencias)")
            return
        for item in items:
            tipo_icon = {
                "imagen":"🖼","word":"📝","excel":"📊","ppt":"📋",
                "video":"🎬","audio":"🎵","pdf":"📄","texto":"📃"
            }.get(item.tipo, "📁")
            score_txt = (f"  [{label_score}:{item.score:.2f}]"
                         if mostrar_score and item.score > 0 else "")
            nombre = item.nombre[:32] + "…" \
                     if len(item.nombre) > 32 else item.nombre
            lb.insert("end", f"  {tipo_icon} {nombre}{score_txt}")
