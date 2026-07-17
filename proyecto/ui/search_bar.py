"""
ui/search_bar.py
Barra superior azul: búsqueda, filtro por tipo, botón agregar.
"""

import tkinter as tk
from tkinter import ttk
from typing import Callable

TIPOS = ["Todos","imagen","word","excel","ppt","pdf","video","audio","texto","otro"]

AZUL      = "#0078D7"
AZUL_OSC  = "#005A9E"
BLANCO    = "#FFFFFF"
ROJO_BTN  = "#B43C3C"


class SearchBar(tk.Frame):
    def __init__(self, parent,
                 on_buscar:  Callable[[str], None],
                 on_limpiar: Callable[[], None],
                 on_agregar: Callable[[], None],
                 on_tipo:    Callable[[str], None],
                 **kwargs):
        super().__init__(parent, bg=AZUL, height=50, **kwargs)
        self.pack_propagate(False)

        self._on_buscar  = on_buscar
        self._on_limpiar = on_limpiar

        pad = dict(padx=5, pady=8)

        # Botón agregar
        btn_add = tk.Button(
            self, text="＋ Agregar archivo",
            bg=BLANCO, fg=AZUL_OSC, relief="flat",
            font=("Segoe UI", 9, "bold"), cursor="hand2",
            command=on_agregar
        )
        btn_add.pack(side="left", **pad)

        # Separador
        tk.Label(self, text="|", bg=AZUL, fg=BLANCO).pack(side="left")

        # Filtro tipo
        tk.Label(self, text="Tipo:", bg=AZUL, fg=BLANCO,
                 font=("Segoe UI", 9)).pack(side="left", padx=(8,2))
        self._combo = ttk.Combobox(
            self, values=TIPOS, state="readonly", width=10)
        self._combo.set("Todos")
        self._combo.pack(side="left", pady=10)
        self._combo.bind("<<ComboboxSelected>>",
                         lambda e: on_tipo(self._combo.get()))

        # Campo búsqueda
        self._var_buscar = tk.StringVar()
        entry = tk.Entry(
            self, textvariable=self._var_buscar,
            font=("Segoe UI", 10), relief="flat", width=35
        )
        entry.pack(side="left", padx=(15,5), ipady=4)
        entry.bind("<Return>", lambda e: self._buscar())

        # Placeholder
        PLACEHOLDER = "Buscar por nombre, descripción o contenido..."
        entry.insert(0, PLACEHOLDER)
        entry.config(fg="gray")
        def on_focus_in(e):
            if entry.get() == PLACEHOLDER:
                entry.delete(0, "end")
                entry.config(fg="black")
        def on_focus_out(e):
            if not entry.get():
                entry.insert(0, PLACEHOLDER)
                entry.config(fg="gray")
        entry.bind("<FocusIn>",  on_focus_in)
        entry.bind("<FocusOut>", on_focus_out)
        self._placeholder = PLACEHOLDER

        # Botón buscar
        btn_buscar = tk.Button(
            self, text="🔍 Buscar",
            bg=BLANCO, fg=AZUL_OSC, relief="flat",
            font=("Segoe UI", 9), cursor="hand2",
            command=self._buscar
        )
        btn_buscar.pack(side="left", **pad)

        # Botón limpiar
        btn_limpiar = tk.Button(
            self, text="✕ Limpiar",
            bg=ROJO_BTN, fg=BLANCO, relief="flat",
            font=("Segoe UI", 9), cursor="hand2",
            command=self._limpiar
        )
        btn_limpiar.pack(side="left", padx=2, pady=8)

    def _buscar(self):
        t = self._var_buscar.get().strip()
        if t and t != self._placeholder:
            self._on_buscar(t)

    def _limpiar(self):
        self._var_buscar.set("")
        self._on_limpiar()

    def get_termino(self) -> str:
        t = self._var_buscar.get().strip()
        return "" if t == self._placeholder else t
