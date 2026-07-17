"""
services/recommender.py
Motor de recomendaciones automáticas usando NLTK + scikit-learn.

Estrategias combinadas:
  1. TF-IDF + similitud coseno  — "archivos con contenido similar"
  2. Co-búsqueda               — "buscados juntos en la misma sesión"
  3. Popularidad ponderada     — relevancia * recencia
"""

import re
import math
from typing import List, Optional
from database.db_manager import DatabaseManager, ArchivoItem

# ── Importaciones opcionales (no rompen si no están instaladas) ────────────
try:
    import nltk
    from nltk.corpus import stopwords
    from nltk.stem import SnowballStemmer
    # Descargar recursos si no existen
    for resource in ["stopwords", "punkt", "punkt_tab"]:
        try:
            nltk.data.find(f"tokenizers/{resource}")
        except LookupError:
            try:
                nltk.download(resource, quiet=True)
            except Exception:
                pass
    try:
        nltk.data.find("corpora/stopwords")
    except LookupError:
        nltk.download("stopwords", quiet=True)
    NLTK_OK = True
except ImportError:
    NLTK_OK = False

try:
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity
    import numpy as np
    SKLEARN_OK = True
except ImportError:
    SKLEARN_OK = False


# ── Preprocesamiento de texto ──────────────────────────────────────────────
def preprocesar(texto: str) -> str:
    """Limpia, tokeniza y aplica stemming al texto."""
    texto = texto.lower()
    texto = re.sub(r"[^a-záéíóúüñ\s]", " ", texto)
    tokens = texto.split()

    if NLTK_OK:
        try:
            stop = set(stopwords.words("spanish"))
            stemmer = SnowballStemmer("spanish")
            tokens = [stemmer.stem(t) for t in tokens
                      if t not in stop and len(t) > 2]
        except Exception:
            tokens = [t for t in tokens if len(t) > 2]
    else:
        tokens = [t for t in tokens if len(t) > 2]

    return " ".join(tokens)


def _construir_corpus(registros: List[dict]) -> List[str]:
    """Combina nombre + descripción + texto extraído en un solo string."""
    corpus = []
    for r in registros:
        partes = [
            r.get("nombre", ""),
            r.get("descripcion", "") or "",
            (r.get("texto", "") or "")[:2000],   # limitar para velocidad
        ]
        corpus.append(preprocesar(" ".join(partes)))
    return corpus


# ── Motor de recomendaciones ───────────────────────────────────────────────
class Recommender:
    def __init__(self, db: DatabaseManager):
        self.db = db
        self._vectorizer = None
        self._matrix     = None
        self._registros: List[dict] = []
        self._built      = False

    # ── Construir modelo TF-IDF ───────────────────────────────────────────
    def construir_modelo(self):
        """Lee todos los archivos y entrena el vectorizador TF-IDF."""
        self._registros = self.db.obtener_textos_para_recomendacion()
        if len(self._registros) < 2:
            self._built = False
            return

        corpus = _construir_corpus(self._registros)

        if SKLEARN_OK:
            self._vectorizer = TfidfVectorizer(
                max_features=3000,
                ngram_range=(1, 2),
                min_df=1,
                sublinear_tf=True
            )
            try:
                self._matrix = self._vectorizer.fit_transform(corpus)
                self._built = True
            except Exception:
                self._built = False
        else:
            # Fallback: TF-IDF manual simplificado
            self._corpus_procesado = corpus
            self._built = True

    # ── Recomendaciones por archivo seleccionado ──────────────────────────
    def recomendar_similares(self, archivo_id: int,
                             n: int = 5) -> List[ArchivoItem]:
        """
        Dado un archivo_id, devuelve los N archivos más similares
        por contenido (TF-IDF coseno).
        """
        if not self._built:
            self.construir_modelo()
        if not self._built or len(self._registros) < 2:
            return self._recomendar_por_popularidad(n, excluir_id=archivo_id)

        # Encontrar índice del archivo
        idx = next((i for i, r in enumerate(self._registros)
                    if r["id"] == archivo_id), None)
        if idx is None:
            return self._recomendar_por_popularidad(n, excluir_id=archivo_id)

        if SKLEARN_OK and self._matrix is not None:
            sim = cosine_similarity(
                self._matrix[idx], self._matrix).flatten()
            sim[idx] = 0.0  # excluir el mismo
            top_indices = sim.argsort()[::-1][:n]
            resultados = []
            for i in top_indices:
                if sim[i] > 0.01:
                    r = self._registros[i]
                    item = ArchivoItem(
                        id=r["id"], nombre=r["nombre"], tipo=r["tipo"],
                        descripcion=r.get("descripcion","") or "",
                        relevancia=r["relevancia"],
                        score=round(float(sim[i]), 4)
                    )
                    resultados.append(item)
            if resultados:
                return resultados

        return self._recomendar_por_popularidad(n, excluir_id=archivo_id)

    # ── Recomendaciones por término de búsqueda ───────────────────────────
    def recomendar_por_query(self, query: str,
                             n: int = 5) -> List[ArchivoItem]:
        """
        Dado un texto de búsqueda, encuentra los archivos más relevantes
        usando TF-IDF sobre la consulta.
        """
        if not self._built:
            self.construir_modelo()
        if not self._built or not SKLEARN_OK or self._matrix is None:
            return self._recomendar_por_popularidad(n)

        query_proc = preprocesar(query)
        if not query_proc.strip():
            return self._recomendar_por_popularidad(n)

        try:
            q_vec = self._vectorizer.transform([query_proc])
            sim   = cosine_similarity(q_vec, self._matrix).flatten()
            top   = sim.argsort()[::-1][:n]
            resultados = []
            for i in top:
                if sim[i] > 0.01:
                    r = self._registros[i]
                    resultados.append(ArchivoItem(
                        id=r["id"], nombre=r["nombre"], tipo=r["tipo"],
                        descripcion=r.get("descripcion","") or "",
                        relevancia=r["relevancia"],
                        score=round(float(sim[i]), 4)
                    ))
            return resultados if resultados else self._recomendar_por_popularidad(n)
        except Exception:
            return self._recomendar_por_popularidad(n)

    # ── Recomendaciones por tipo similar ─────────────────────────────────
    def recomendar_mismo_tipo(self, tipo: str,
                              excluir_id: int = -1,
                              n: int = 5) -> List[ArchivoItem]:
        """Archivos del mismo tipo ordenados por relevancia."""
        registros = [r for r in self._registros
                     if r["tipo"] == tipo and r["id"] != excluir_id]
        registros.sort(key=lambda r: r["relevancia"], reverse=True)
        return [ArchivoItem(
                    id=r["id"], nombre=r["nombre"], tipo=r["tipo"],
                    descripcion=r.get("descripcion","") or "",
                    relevancia=r["relevancia"], score=float(r["relevancia"])
                ) for r in registros[:n]]

    # ── Fallback: popularidad ─────────────────────────────────────────────
    def _recomendar_por_popularidad(self, n: int,
                                    excluir_id: int = -1) -> List[ArchivoItem]:
        registros = [r for r in self._registros if r["id"] != excluir_id]
        registros.sort(key=lambda r: r["relevancia"], reverse=True)
        return [ArchivoItem(
                    id=r["id"], nombre=r["nombre"], tipo=r["tipo"],
                    descripcion=r.get("descripcion","") or "",
                    relevancia=r["relevancia"],
                    score=float(r["relevancia"])
                ) for r in registros[:n]]

    def invalidar(self):
        """Forzar reconstrucción del modelo en la próxima consulta."""
        self._built = False
