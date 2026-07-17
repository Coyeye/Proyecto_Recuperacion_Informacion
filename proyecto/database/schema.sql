-- ============================================================
--  MetadatosIm - Base de datos MySQL local
--  Ejecutar este script antes de iniciar la aplicacion
-- ============================================================

CREATE DATABASE IF NOT EXISTS metadatos_db
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE metadatos_db;

-- --- Tabla principal de archivos ----------------------------
CREATE TABLE IF NOT EXISTS archivos (
    id              INT AUTO_INCREMENT PRIMARY KEY,
    nombre          VARCHAR(500)    NOT NULL,
    tipo            VARCHAR(50)     NOT NULL,   -- imagen, texto, word, excel, ppt, video, audio
    extension       VARCHAR(20)     NOT NULL,
    ruta_local      VARCHAR(1000)   NOT NULL,
    contenido_blob  LONGBLOB        NULL,       -- datos binarios del archivo
    texto_extraido  LONGTEXT        NULL,       -- texto plano extraido para busqueda
    descripcion     VARCHAR(1000)   NULL,       -- descripcion/etiquetas del usuario
    tamano_bytes    BIGINT          DEFAULT 0,
    fecha_creacion  DATETIME        DEFAULT CURRENT_TIMESTAMP,
    fecha_mod_arch  DATETIME        NULL,       -- fecha de modificacion del archivo original
    -- Metadatos GPS (imagenes)
    latitud         DOUBLE          NULL,
    longitud        DOUBLE          NULL,
    tiene_gps       TINYINT(1)      DEFAULT 0,
    -- Metadatos multimedia
    duracion_seg    INT             NULL,       -- para audio/video
    ancho_px        INT             NULL,       -- para imagenes
    alto_px         INT             NULL,
    -- Busqueda
    relevancia      INT             DEFAULT 0,  -- contador de accesos/busquedas
    FULLTEXT INDEX ft_busqueda (nombre, texto_extraido, descripcion)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- --- Tabla de etiquetas/palabras clave ----------------------
CREATE TABLE IF NOT EXISTS etiquetas (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    nombre      VARCHAR(200) NOT NULL UNIQUE,
    uso_count   INT DEFAULT 0
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- --- Relacion archivos ? etiquetas --------------------------
CREATE TABLE IF NOT EXISTS archivo_etiquetas (
    archivo_id  INT NOT NULL,
    etiqueta_id INT NOT NULL,
    PRIMARY KEY (archivo_id, etiqueta_id),
    FOREIGN KEY (archivo_id)  REFERENCES archivos(id) ON DELETE CASCADE,
    FOREIGN KEY (etiqueta_id) REFERENCES etiquetas(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- --- Historial de busquedas ----------------------------------
CREATE TABLE IF NOT EXISTS historial_busquedas (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    termino     VARCHAR(500) NOT NULL,
    resultados  INT          DEFAULT 0,
    fecha       DATETIME     DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- --- Vista util para busquedas -------------------------------
CREATE OR REPLACE VIEW v_archivos_busqueda AS
SELECT
    a.id,
    a.nombre,
    a.tipo,
    a.extension,
    a.ruta_local,
    a.descripcion,
    a.tamano_bytes,
    a.fecha_creacion,
    a.latitud,
    a.longitud,
    a.tiene_gps,
    a.relevancia,
    GROUP_CONCAT(e.nombre SEPARATOR ', ') AS etiquetas
FROM archivos a
LEFT JOIN archivo_etiquetas ae ON a.id = ae.archivo_id
LEFT JOIN etiquetas e          ON ae.etiqueta_id = e.id
GROUP BY a.id;

-- --- Procedimiento: buscar por termino ----------------------
DELIMITER $$
CREATE PROCEDURE IF NOT EXISTS buscar_archivos(IN termino VARCHAR(500))
BEGIN
    -- Registrar busqueda
    INSERT INTO historial_busquedas (termino, resultados)
    SELECT termino, COUNT(*)
    FROM archivos
    WHERE MATCH(nombre, texto_extraido, descripcion) AGAINST(termino IN BOOLEAN MODE)
       OR nombre        LIKE CONCAT('%', termino, '%')
       OR descripcion   LIKE CONCAT('%', termino, '%');

    -- Incrementar relevancia de los encontrados
    UPDATE archivos
    SET relevancia = relevancia + 1
    WHERE MATCH(nombre, texto_extraido, descripcion) AGAINST(termino IN BOOLEAN MODE)
       OR nombre      LIKE CONCAT('%', termino, '%')
       OR descripcion LIKE CONCAT('%', termino, '%');

    -- Devolver resultados ordenados por relevancia
    SELECT
        a.id, a.nombre, a.tipo, a.extension, a.ruta_local,
        a.descripcion, a.tamano_bytes, a.fecha_creacion,
        a.latitud, a.longitud, a.tiene_gps, a.relevancia,
        MATCH(nombre, texto_extraido, descripcion) AGAINST(termino IN BOOLEAN MODE) AS score_ft
    FROM archivos a
    WHERE MATCH(nombre, texto_extraido, descripcion) AGAINST(termino IN BOOLEAN MODE)
       OR nombre      LIKE CONCAT('%', termino, '%')
       OR descripcion LIKE CONCAT('%', termino, '%')
    ORDER BY score_ft DESC, relevancia DESC, fecha_creacion DESC;
END$$
DELIMITER ;
