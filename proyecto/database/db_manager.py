"""
database/db_manager.py
Capa de datos: conexión MySQL, CRUD de archivos, búsqueda y estadísticas.
"""

import mysql.connector
from mysql.connector import Error
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional, List
import json


# ── Modelo de datos ────────────────────────────────────────────────────────
@dataclass
class ArchivoItem:
    id:            int           = 0
    nombre:        str           = ""
    tipo:          str           = ""      # imagen, word, excel, ppt, video, audio, texto
    extension:     str           = ""
    ruta_local:    str           = ""
    descripcion:   str           = ""
    tamano_bytes:  int           = 0
    fecha_creacion: datetime     = field(default_factory=datetime.now)
    latitud:       Optional[float] = None
    longitud:      Optional[float] = None
    tiene_gps:     bool          = False
    relevancia:    int           = 0
    texto_extraido: str          = ""
    etiquetas:     str           = ""
    score:         float         = 0.0    # score de búsqueda / recomendación


# ── Gestor de base de datos ────────────────────────────────────────────────
class DatabaseManager:
    def __init__(self, host="localhost", database="metadatos_db",
                 user="root", password=""):
        self.config = dict(
            host=host, database=database,
            user=user, password=password,
            charset="utf8mb4",
            connection_timeout=10,
            autocommit=True
        )
        self._conn = None

    # ── Conexión ──────────────────────────────────────────────────────────
    def test_conexion(self) -> tuple[bool, str]:
        try:
            c = mysql.connector.connect(**self.config)
            c.close()
            return True, ""
        except Error as e:
            return False, str(e)

    def _get_conn(self):
        try:
            if self._conn is None or not self._conn.is_connected():
                self._conn = mysql.connector.connect(**self.config)
        except Error as e:
            raise ConnectionError(f"No se pudo conectar a MySQL: {e}")
        return self._conn

    def close(self):
        if self._conn and self._conn.is_connected():
            self._conn.close()

    # ── Insertar archivo ──────────────────────────────────────────────────
    def insertar_archivo(self, item: ArchivoItem,
                         blob: Optional[bytes] = None) -> int:
        sql = """
            INSERT INTO archivos
                (nombre, tipo, extension, ruta_local, contenido_blob,
                 texto_extraido, descripcion, tamano_bytes,
                 latitud, longitud, tiene_gps)
            VALUES
                (%s, %s, %s, %s, %s,
                 %s, %s, %s,
                 %s, %s, %s)
        """
        cur = self._get_conn().cursor()
        cur.execute(sql, (
            item.nombre, item.tipo, item.extension, item.ruta_local, blob,
            item.texto_extraido or None, item.descripcion or None,
            item.tamano_bytes,
            item.latitud, item.longitud, int(item.tiene_gps)
        ))
        return cur.lastrowid

    def actualizar_texto(self, id_: int, texto: str):
        sql = "UPDATE archivos SET texto_extraido = %s WHERE id = %s"
        self._get_conn().cursor().execute(sql, (texto, id_))

    def actualizar_dimensiones(self, id_: int, ancho: int, alto: int):
        sql = "UPDATE archivos SET ancho_px=%s, alto_px=%s WHERE id=%s"
        self._get_conn().cursor().execute(sql, (ancho, alto, id_))

    # ── Buscar ────────────────────────────────────────────────────────────
    def buscar(self, termino: str) -> List[ArchivoItem]:
        self._registrar_busqueda(termino)
        like = f"%{termino}%"

        # Incrementar relevancia
        upd = """UPDATE archivos SET relevancia = relevancia + 1
                 WHERE nombre LIKE %s OR descripcion LIKE %s
                    OR texto_extraido LIKE %s"""
        self._get_conn().cursor().execute(upd, (like, like, like))

        sql = """
            SELECT id, nombre, tipo, extension, ruta_local, descripcion,
                   tamano_bytes, fecha_creacion, latitud, longitud,
                   tiene_gps, relevancia,
                   COALESCE(texto_extraido, '') as texto_extraido
            FROM archivos
            WHERE nombre LIKE %s OR descripcion LIKE %s
               OR texto_extraido LIKE %s
            ORDER BY relevancia DESC, fecha_creacion DESC
        """
        cur = self._get_conn().cursor()
        cur.execute(sql, (like, like, like))
        return [self._map_row(r) for r in cur.fetchall()]

    # ── Listar todos ──────────────────────────────────────────────────────
    def listar_todos(self, filtro_tipo: str = None) -> List[ArchivoItem]:
        where = "WHERE tipo = %s" if filtro_tipo else ""
        sql = f"""
            SELECT id, nombre, tipo, extension, ruta_local, descripcion,
                   tamano_bytes, fecha_creacion, latitud, longitud,
                   tiene_gps, relevancia,
                   COALESCE(texto_extraido, '') as texto_extraido
            FROM archivos {where}
            ORDER BY fecha_creacion DESC
        """
        cur = self._get_conn().cursor()
        cur.execute(sql, (filtro_tipo,) if filtro_tipo else ())
        return [self._map_row(r) for r in cur.fetchall()]

    # ── Obtener blob ──────────────────────────────────────────────────────
    def obtener_blob(self, id_: int) -> Optional[bytes]:
        sql = "SELECT contenido_blob FROM archivos WHERE id=%s"
        cur = self._get_conn().cursor()
        cur.execute(sql, (id_,))
        row = cur.fetchone()
        return row[0] if row else None

    # ── Obtener texto extraído (para recomendaciones) ─────────────────────
    def obtener_textos_para_recomendacion(self) -> List[dict]:
        sql = """SELECT id, nombre, tipo, descripcion,
                        COALESCE(texto_extraido,'') as texto,
                        relevancia
                 FROM archivos ORDER BY id"""
        cur = self._get_conn().cursor()
        cur.execute(sql)
        cols = ["id","nombre","tipo","descripcion","texto","relevancia"]
        return [dict(zip(cols, r)) for r in cur.fetchall()]

    # ── Eliminar ──────────────────────────────────────────────────────────
    def eliminar(self, id_: int):
        self._get_conn().cursor().execute(
            "DELETE FROM archivos WHERE id=%s", (id_,))

    # ── Guardar configuración ─────────────────────────────────────────────
    def guardar_config(self, host, database, user, password):
        self.config.update(host=host, database=database,
                           user=user, password=password)
        self._conn = None   # forzar reconexión

    # ── Estadísticas ──────────────────────────────────────────────────────
    def estadisticas(self) -> List[dict]:
        sql = """SELECT tipo, COUNT(*) as total,
                        ROUND(SUM(tamano_bytes)/1024/1024, 2) as total_mb
                 FROM archivos GROUP BY tipo ORDER BY total DESC"""
        cur = self._get_conn().cursor()
        cur.execute(sql)
        return [{"tipo": r[0], "total": r[1], "total_mb": r[2]}
                for r in cur.fetchall()]

    # ── Historial ─────────────────────────────────────────────────────────
    def historial(self, limite: int = 30) -> List[dict]:
        sql = """SELECT termino, fecha FROM historial_busquedas
                 ORDER BY fecha DESC LIMIT %s"""
        cur = self._get_conn().cursor()
        cur.execute(sql, (limite,))
        return [{"termino": r[0], "fecha": r[1]} for r in cur.fetchall()]

    def _registrar_busqueda(self, termino: str):
        try:
            self._get_conn().cursor().execute(
                "INSERT INTO historial_busquedas (termino) VALUES (%s)",
                (termino,))
        except Exception:
            pass

    # ── Mapeo de fila ──────────────────────────────────────────────────────
    @staticmethod
    def _map_row(r) -> ArchivoItem:
        return ArchivoItem(
            id=r[0], nombre=r[1], tipo=r[2], extension=r[3],
            ruta_local=r[4], descripcion=r[5] or "",
            tamano_bytes=r[6], fecha_creacion=r[7],
            latitud=r[8], longitud=r[9],
            tiene_gps=bool(r[10]), relevancia=r[11],
            texto_extraido=r[12] or ""
        )
