"""
services/ingestion.py
Ingesta de archivos: clasificación, extracción de texto (Office/txt),
metadatos GPS (EXIF), almacenamiento BLOB.
"""

import os
import struct
from pathlib import Path
from typing import Optional
from database.db_manager import DatabaseManager, ArchivoItem

# ── Clasificación por extensión ────────────────────────────────────────────
TIPOS = {
    frozenset(["jpg","jpeg","png","bmp","tiff","tif","gif","webp"]): "imagen",
    frozenset(["doc","docx"]):                                        "word",
    frozenset(["xls","xlsx"]):                                        "excel",
    frozenset(["ppt","pptx"]):                                        "ppt",
    frozenset(["pdf"]):                                               "pdf",
    frozenset(["mp4","avi","mkv","mov","wmv","flv"]):                 "video",
    frozenset(["mp3","wav","ogg","flac","m4a","aac"]):                "audio",
    frozenset(["txt","csv","xml","json","md","log"]):                 "texto",
}

MAX_BLOB_BYTES = 50 * 1024 * 1024   # 50 MB


def determinar_tipo(ext: str) -> str:
    ext = ext.lower().lstrip(".")
    for exts, tipo in TIPOS.items():
        if ext in exts:
            return tipo
    return "otro"


# ── Servicio principal ─────────────────────────────────────────────────────
class FileIngestionService:
    def __init__(self, db: DatabaseManager):
        self.db = db

    def ingestar(self, ruta: str, descripcion: str = "",
                 guardar_blob: bool = True) -> tuple[bool, str, int]:
        try:
            p = Path(ruta)
            if not p.exists():
                return False, "El archivo no existe.", -1

            ext  = p.suffix.lstrip(".").lower()
            tipo = determinar_tipo(ext)

            item = ArchivoItem(
                nombre=p.name, tipo=tipo, extension=ext,
                ruta_local=str(ruta), descripcion=descripcion,
                tamano_bytes=p.stat().st_size,
            )

            # GPS
            if tipo == "imagen":
                self._extraer_gps(ruta, item)

            # Blob
            blob = None
            if guardar_blob and item.tamano_bytes <= MAX_BLOB_BYTES:
                with open(ruta, "rb") as f:
                    blob = f.read()

            # Persistir
            id_ = self.db.insertar_archivo(item, blob)

            # Texto
            texto = self._extraer_texto(ruta, tipo)
            if texto:
                self.db.actualizar_texto(id_, texto[:65000])
                item.texto_extraido = texto

            # Dimensiones
            if tipo == "imagen":
                self._extraer_dimensiones(ruta, id_)

            return True, f"'{p.name}' almacenado.", id_

        except Exception as e:
            return False, f"Error: {e}", -1

    # ── Extracción de texto ────────────────────────────────────────────────
    def _extraer_texto(self, ruta: str, tipo: str) -> str:
        try:
            if tipo == "texto":
                return Path(ruta).read_text(encoding="utf-8", errors="ignore")
            elif tipo == "word":
                return self._texto_word(ruta)
            elif tipo == "excel":
                return self._texto_excel(ruta)
            elif tipo == "ppt":
                return self._texto_ppt(ruta)
        except Exception:
            pass
        return ""

    @staticmethod
    def _texto_word(ruta: str) -> str:
        from docx import Document
        doc = Document(ruta)
        return "\n".join(p.text for p in doc.paragraphs if p.text.strip())

    @staticmethod
    def _texto_excel(ruta: str) -> str:
        import openpyxl
        wb = openpyxl.load_workbook(ruta, read_only=True, data_only=True)
        lines = []
        for ws in wb.worksheets:
            lines.append(f"[Hoja: {ws.title}]")
            for row in ws.iter_rows(values_only=True):
                cells = [str(c) for c in row if c is not None]
                if cells:
                    lines.append("\t".join(cells))
        return "\n".join(lines)

    @staticmethod
    def _texto_ppt(ruta: str) -> str:
        from pptx import Presentation
        prs = Presentation(ruta)
        lines = []
        for i, slide in enumerate(prs.slides, 1):
            lines.append(f"[Diapositiva {i}]")
            for shape in slide.shapes:
                if shape.has_text_frame:
                    for para in shape.text_frame.paragraphs:
                        t = para.text.strip()
                        if t:
                            lines.append(t)
        return "\n".join(lines)

    # ── GPS EXIF ──────────────────────────────────────────────────────────
    def _extraer_gps(self, ruta: str, item: ArchivoItem):
        try:
            from PIL import Image
            from PIL.ExifTags import TAGS, GPSTAGS
            img = Image.open(ruta)
            exif_data = img._getexif()
            if not exif_data:
                return
            gps_info = {}
            for tag_id, val in exif_data.items():
                tag = TAGS.get(tag_id, tag_id)
                if tag == "GPSInfo":
                    for gps_tag_id, gps_val in val.items():
                        gps_info[GPSTAGS.get(gps_tag_id, gps_tag_id)] = gps_val

            if "GPSLatitude" in gps_info and "GPSLongitude" in gps_info:
                lat = self._gps_to_decimal(
                    gps_info["GPSLatitude"],
                    gps_info.get("GPSLatitudeRef", "N"))
                lon = self._gps_to_decimal(
                    gps_info["GPSLongitude"],
                    gps_info.get("GPSLongitudeRef", "E"))
                item.latitud  = lat
                item.longitud = lon
                item.tiene_gps = True
        except Exception:
            pass

    @staticmethod
    def _gps_to_decimal(coords, ref: str) -> float:
        def to_float(v):
            if isinstance(v, tuple):
                return v[0] / v[1] if v[1] != 0 else 0.0
            return float(v)
        d = to_float(coords[0])
        m = to_float(coords[1])
        s = to_float(coords[2])
        val = d + m / 60.0 + s / 3600.0
        if ref in ("S", "W"):
            val = -val
        return val

    # ── Dimensiones de imagen ─────────────────────────────────────────────
    def _extraer_dimensiones(self, ruta: str, id_: int):
        try:
            from PIL import Image
            with Image.open(ruta) as img:
                self.db.actualizar_dimensiones(id_, img.width, img.height)
        except Exception:
            pass
