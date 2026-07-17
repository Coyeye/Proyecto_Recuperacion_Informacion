"""
ui/detail_panel.py
Panel derecho: información del archivo seleccionado, vista previa
de imagen y botones de acción.
"""

import tkinter as tk
from tkinter import messagebox
import os, tempfile, subprocess, sys
from typing import Callable, Optional
from database.db_manager import ArchivoItem, DatabaseManager

FONDO    = "#F8F8FC"
AZUL     = "#0078D7"
VERDE    = "#007850"
ROJO     = "#C83232"
GRIS_TXT = "#333333"


def _abrir_archivo(ruta: str):
    """Abre un archivo con la aplicación predeterminada del sistema."""
    try:
        if sys.platform == "win32":
            os.startfile(ruta)
        elif sys.platform == "darwin":
            subprocess.Popen(["open", ruta])
        else:
            subprocess.Popen(["xdg-open", ruta])
    except Exception as e:
        messagebox.showerror("Error al abrir",
                             f"No se pudo abrir el archivo:\n{e}")


class DetailPanel(tk.Frame):
    def __init__(self, parent, db: DatabaseManager,
                 on_ver_mapa: Callable[[float, float, str], None],
                 on_eliminado: Callable[[], None],
                 **kwargs):
        super().__init__(parent, bg=FONDO, **kwargs)
        self._db          = db
        self._on_ver_mapa = on_ver_mapa
        self._on_eliminado = on_eliminado
        self._item: Optional[ArchivoItem] = None
        self._img_ref = None   # evitar garbage collection

        self._construir_ui()
        self.limpiar()

    def _construir_ui(self):
        pad = dict(anchor="w", padx=10, pady=2)

        # Preview imagen
        self._lbl_preview = tk.Label(
            self, bg="white", relief="solid",
            width=28, height=12, cursor="hand2"
        )
        self._lbl_preview.pack(padx=10, pady=(10,4), fill="x")
        self._lbl_preview.bind("<Button-1>", lambda e: self._abrir())

        # Etiquetas informativas
        self._lbl_nombre    = tk.Label(self, bg=FONDO, fg=AZUL,
            font=("Segoe UI",10,"bold"), wraplength=240, justify="left")
        self._lbl_nombre.pack(**pad)

        for attr in ["_lbl_tipo","_lbl_fecha","_lbl_tamano",
                     "_lbl_relevancia","_lbl_gps","_lbl_desc"]:
            lbl = tk.Label(self, bg=FONDO, fg=GRIS_TXT,
                           font=("Segoe UI",9), wraplength=240, justify="left")
            lbl.pack(**pad)
            setattr(self, attr, lbl)

        self._lbl_gps.config(fg=VERDE)

        # Separador
        tk.Frame(self, bg="#CCCCCC", height=1).pack(
            fill="x", padx=10, pady=6)

        # Botones
        frame_btns = tk.Frame(self, bg=FONDO)
        frame_btns.pack(padx=10, pady=4, fill="x")

        self._btn_mapa = tk.Button(
            frame_btns, text="📍 Ver mapa",
            bg=VERDE, fg="white", relief="flat",
            font=("Segoe UI",8), cursor="hand2",
            command=self._ver_mapa, state="disabled"
        )
        self._btn_mapa.pack(side="left", padx=(0,4), ipadx=4, ipady=3)

        self._btn_abrir = tk.Button(
            frame_btns, text="📂 Abrir",
            bg=AZUL, fg="white", relief="flat",
            font=("Segoe UI",8), cursor="hand2",
            command=self._abrir, state="disabled"
        )
        self._btn_abrir.pack(side="left", padx=2, ipadx=4, ipady=3)

        self._btn_eliminar = tk.Button(
            frame_btns, text="🗑 Eliminar",
            bg=ROJO, fg="white", relief="flat",
            font=("Segoe UI",8), cursor="hand2",
            command=self._eliminar, state="disabled"
        )
        self._btn_eliminar.pack(side="left", padx=2, ipadx=4, ipady=3)

    # ── API pública ────────────────────────────────────────────────────────
    def mostrar(self, item: ArchivoItem):
        self._item = item
        self._lbl_nombre.config(text=f"📄 {item.nombre}")
        self._lbl_tipo.config(
            text=f"Tipo: {item.tipo.upper()}  .{item.extension}")
        self._lbl_fecha.config(
            text=f"Fecha: {item.fecha_creacion.strftime('%d/%m/%Y %H:%M')}"
            if hasattr(item.fecha_creacion, 'strftime') else "")
        self._lbl_tamano.config(
            text=f"Tamaño: {self._fmt_tam(item.tamano_bytes)}")
        self._lbl_relevancia.config(
            text=f"Relevancia: ★ {item.relevancia}")
        self._lbl_gps.config(
            text=(f"GPS: {item.latitud:.5f}, {item.longitud:.5f}"
                  if item.tiene_gps else "GPS: no disponible"))
        self._lbl_desc.config(
            text=f"Desc: {item.descripcion or '(sin descripción)'}")

        self._cargar_preview(item)
        self._btn_mapa.config(
            state="normal" if item.tiene_gps else "disabled")
        self._btn_abrir.config(state="normal")
        self._btn_eliminar.config(state="normal")

    def limpiar(self):
        self._item = None
        self._img_ref = None
        self._lbl_preview.config(image="", text="Sin vista previa",
                                  compound="center")
        for lbl in [self._lbl_nombre, self._lbl_tipo, self._lbl_fecha,
                    self._lbl_tamano, self._lbl_relevancia,
                    self._lbl_gps, self._lbl_desc]:
            lbl.config(text="")
        self._lbl_nombre.config(text="Selecciona un archivo")
        for btn in [self._btn_mapa, self._btn_abrir, self._btn_eliminar]:
            btn.config(state="disabled")

    # ── Acciones ───────────────────────────────────────────────────────────
    def _ver_mapa(self):
        if self._item and self._item.tiene_gps:
            self._on_ver_mapa(
                self._item.latitud, self._item.longitud, self._item.nombre)

    def _abrir(self):
        if not self._item:
            return
        ruta = self._item.ruta_local
        if not os.path.exists(ruta):
            blob = self._db.obtener_blob(self._item.id)
            if blob is None:
                messagebox.showwarning(
                    "No encontrado",
                    "Archivo no disponible en disco ni en la base de datos.")
                return
            ext  = self._item.extension
            tmp  = tempfile.NamedTemporaryFile(
                delete=False, suffix=f".{ext}")
            tmp.write(blob); tmp.close()
            ruta = tmp.name
        _abrir_archivo(ruta)

    def _eliminar(self):
        if not self._item:
            return
        ok = messagebox.askyesno(
            "Confirmar eliminación",
            f"¿Eliminar «{self._item.nombre}» de la base de datos?")
        if ok:
            self._db.eliminar(self._item.id)
            self.limpiar()
            self._on_eliminado()

    # ── Preview ────────────────────────────────────────────────────────────
    def _cargar_preview(self, item: ArchivoItem):
        self._img_ref = None
        self._lbl_preview.config(image="", text="")
        if item.tipo != "imagen":
            iconos = {"word":"📝","excel":"📊","ppt":"📋",
                      "video":"🎬","audio":"🎵","pdf":"📄","texto":"📃"}
            self._lbl_preview.config(
                text=iconos.get(item.tipo, "📁"),
                font=("Segoe UI Emoji", 48))
            return
        try:
            from PIL import Image, ImageTk
            ruta = item.ruta_local
            if not os.path.exists(ruta):
                blob = self._db.obtener_blob(item.id)
                if blob:
                    import io
                    img = Image.open(io.BytesIO(blob))
                else:
                    return
            else:
                img = Image.open(ruta)
            img.thumbnail((240, 180))
            photo = ImageTk.PhotoImage(img)
            self._img_ref = photo
            self._lbl_preview.config(image=photo, text="")
        except Exception:
            self._lbl_preview.config(text="[sin vista previa]",
                                      font=("Segoe UI", 9))

    @staticmethod
    def _fmt_tam(b: int) -> str:
        if b >= 1_048_576: return f"{b/1_048_576:.2f} MB"
        if b >= 1024:      return f"{b/1024:.1f} KB"
        return f"{b} bytes"
