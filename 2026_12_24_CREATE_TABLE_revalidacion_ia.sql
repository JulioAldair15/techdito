-- Tabla aislada para resultados de Auto-Lectura IA en el módulo de Revalidación.
-- NO modifica matriz_validacion ni afecta el flujo de operarios en campo.
CREATE TABLE IF NOT EXISTS revalidacion_ia_resultado (
    id_ia               INT AUTO_INCREMENT PRIMARY KEY,
    id_matriz           INT NOT NULL,
    clicodfac           VARCHAR(50) NULL,
    tipo_foto           VARCHAR(40) NULL,
    nro_medidor_ia      VARCHAR(60) NULL,
    lectura_ia_m3       INT NULL,
    lectura_ia_completa VARCHAR(40) NULL,
    digitos_negros      VARCHAR(30) NULL,
    digitos_rojos       VARCHAR(30) NULL,
    rotada              TINYINT(1) NOT NULL DEFAULT 0,
    confianza           VARCHAR(20) NULL,
    observacion_ia      VARCHAR(300) NULL,
    carpeta_foto        VARCHAR(120) NULL,
    archivo_foto        VARCHAR(255) NULL,
    url_foto            VARCHAR(400) NULL,
    resultado           VARCHAR(30) NOT NULL DEFAULT 'PENDIENTE',
    diferencia_m3       INT NULL,
    modelo_ia           VARCHAR(60) NULL,
    enviado_revision    TINYINT(1) NOT NULL DEFAULT 0,
    fecha_analisis      DATETIME NULL,
    usuario_analisis    VARCHAR(120) NULL,
    error_detalle       VARCHAR(300) NULL,
    UNIQUE KEY uq_rev_ia_matriz (id_matriz),
    INDEX idx_rev_ia_resultado (resultado),
    INDEX idx_rev_ia_clicodfac (clicodfac)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
