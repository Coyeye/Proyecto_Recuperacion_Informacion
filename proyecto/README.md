# MetadatosIm — Python + Tkinter + MySQL + NLTK/sklearn

Versión Python del gestor de archivos multimedia con:
- Interfaz **Tkinter** (escritorio, sin navegador)
- Persistencia en **MySQL local**
- Extracción de texto de Word/Excel/PPT con **python-docx / openpyxl / python-pptx**
- GPS EXIF con **Pillow**
- **Recomendaciones automáticas** con NLTK + scikit-learn (TF-IDF coseno)

---

## Requisitos

- Python 3.10+
- MySQL Server 8.0+ corriendo en localhost
- pip

---

## Instalación

### 1. Crear la base de datos

```bash
mysql -u root -p < database/schema.sql
```

O desde MySQL:
```sql
SOURCE E:/ruta/a/database/schema.sql;
```

### 2. Instalar dependencias Python

```bash
pip install -r requirements.txt
```

Esto instala automáticamente:
| Paquete | Para qué |
|---|---|
| `mysql-connector-python` | Conexión a MySQL |
| `Pillow` | Vista previa de imágenes y extracción GPS EXIF |
| `python-docx` | Leer texto de archivos Word (.docx) |
| `openpyxl` | Leer texto de archivos Excel (.xlsx) |
| `python-pptx` | Leer texto de presentaciones PowerPoint (.pptx) |
| `nltk` | Tokenización y stopwords en español |
| `scikit-learn` | TF-IDF vectorizer y similitud coseno |
| `numpy` | Operaciones matriciales para recomendaciones |

### 3. Configurar contraseña MySQL

Edita `main.py` y cambia:
```python
db = DatabaseManager(
    host     = "localhost",
    database = "metadatos_db",
    user     = "root",
    password = "TU_CONTRASEÑA"   # ← aquí
)
```

O déjalo en blanco si usas XAMPP (sin contraseña).

### 4. Ejecutar

```bash
python main.py
```

---

## Estructura del proyecto

```
MetadatosIm_Python/
├── main.py                        ← Punto de entrada
├── requirements.txt
├── database/
│   ├── __init__.py
│   ├── db_manager.py              ← Conexión MySQL, CRUD, búsqueda
│   └── schema.sql                 ← Script de creación de BD
├── services/
│   ├── __init__.py
│   ├── ingestion.py               ← Ingesta, extracción texto/GPS
│   └── recommender.py             ← Motor TF-IDF + NLTK
└── ui/
    ├── __init__.py
    ├── main_window.py             ← Ventana principal Tkinter
    ├── search_bar.py              ← Barra de búsqueda superior
    ├── detail_panel.py            ← Panel detalle + preview
    ├── recommendations_panel.py   ← Panel recomendaciones
    └── dialogs.py                 ← Config BD, estadísticas, historial
```

---

## Funcionalidades

### Gestión de archivos
- Agrega archivos individuales o múltiples a la vez
- Almacena copia BLOB en MySQL (archivos ≤ 50 MB)
- Soporta: JPG, PNG, DOCX, XLSX, PPTX, PDF, MP4, MP3, TXT y más
- Extrae texto de Word/Excel/PPT para búsqueda por contenido
- Extrae coordenadas GPS de fotos EXIF

### Búsqueda
- Por nombre, descripción y contenido de documentos
- Relevancia acumulada (sube con cada búsqueda)
- Filtro por tipo de archivo
- Ordenación por cualquier columna

### Recomendaciones automáticas (panel derecho)
| Pestaña | Algoritmo |
|---|---|
| **Similares** | TF-IDF + similitud coseno entre textos/descripciones |
| **Mismo tipo** | Archivos del mismo tipo por relevancia |
| **Populares** | Archivos con mayor contador de relevancia |

Las recomendaciones se actualizan automáticamente al:
- Seleccionar un archivo en la lista
- Realizar una búsqueda

### Visualización
- Vista previa de imágenes integrada en el panel derecho
- Iconos por tipo de archivo (Word, Excel, video, audio, etc.)
- Doble clic abre el archivo con la app predeterminada del sistema
- GPS → abre Google Maps en el navegador

---

## Solución de problemas

| Error | Solución |
|---|---|
| `ModuleNotFoundError: mysql.connector` | `pip install mysql-connector-python` |
| `ModuleNotFoundError: PIL` | `pip install Pillow` |
| `Unknown database 'metadatos_db'` | Ejecuta `schema.sql` primero |
| `Access denied for user 'root'` | Verifica contraseña en `main.py` o en Herramientas → Config BD |
| Recomendaciones muestran "(sin sugerencias)" | Normal si hay menos de 2 archivos. Agrega más archivos. |
| `LookupError: Resource stopwords not found` | Se descarga automáticamente al primer uso. Requiere internet. |
