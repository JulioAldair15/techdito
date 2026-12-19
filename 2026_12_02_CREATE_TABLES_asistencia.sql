-- =============================================================================
-- ASISTENCIA CON MARCACIÓN REAL (app móvil / kiosco -> sistema web)
-- El sistema crea estas tablas solo la primera vez que se usan; este script es
-- por si el usuario de la base de datos no tiene permiso para crear tablas.
--
-- IMPORTANTE: nada de esto reemplaza a las tablas empleado_lectura,
-- empleado_catastro, empleado_administrativo, etc. Esas siguen siendo la
-- planilla y se siguen cerrando del 26 al 25. Lo que hay aquí es la capa de
-- abajo: lo que el trabajador marcó de verdad, con hora, lugar y evidencia.
-- =============================================================================


-- -----------------------------------------------------------------------------
-- 1. MARCACION: bitácora de lo que marcó el trabajador.
--    Esta tabla NO se edita ni se borra nunca. Una corrección es una fila nueva
--    y la fila vieja se marca como anulada (queda a la vista quién y por qué).
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS marcacion (
    id                      BIGINT       NOT NULL AUTO_INCREMENT,
    id_empleado             INT          NOT NULL,
    id_usuario              INT          NULL,          -- cuenta con la que se marcó
    area                    VARCHAR(50)  NULL,          -- área del empleado ese día
    fecha                   DATE         NOT NULL,      -- día de trabajo al que se imputa
    tipo                    VARCHAR(20)  NOT NULL,      -- ENTRADA | SAL_REFRIG | RET_REFRIG | SALIDA | SAL_PERMISO | RET_PERMISO
    fecha_hora              DATETIME     NOT NULL,      -- HORA OFICIAL (la del servidor, ya corregida)
    fecha_hora_dispositivo  DATETIME     NULL,          -- lo que decía el reloj del celular
    recibido                DATETIME     NULL,          -- cuándo llegó al servidor (si fue diferida, es después)
    diferida                TINYINT(1)   NOT NULL DEFAULT 0,  -- se marcó sin señal y subió luego

    metodo                  VARCHAR(20)  NOT NULL,      -- APP_BIOMETRIA | KIOSCO | TERCERO | MANUAL_RRHH
    lat                     DOUBLE       NULL,
    lon                     DOUBLE       NULL,
    precision_m             FLOAT        NULL,
    id_geocerca             INT          NULL,          -- geocerca más cercana
    distancia_m             INT          NULL,          -- distancia al centro de esa geocerca
    dentro_zona             TINYINT(1)   NULL,

    device_id               VARCHAR(120) NULL,
    firma_ok                TINYINT(1)   NULL,          -- la firma biométrica del celular se verificó
    selfie                  VARCHAR(255) NULL,          -- ruta de la foto (evidencia, no biometría)
    banderas                VARCHAR(500) NULL,          -- avisos separados por coma (ver LEEME)
    nota                    VARCHAR(255) NULL,

    registrado_por          INT          NULL,          -- si metodo = TERCERO o MANUAL_RRHH: quién lo hizo
    anulada                 TINYINT(1)   NOT NULL DEFAULT 0,
    anulada_por             INT          NULL,
    anulada_el              DATETIME     NULL,
    anulada_motivo          VARCHAR(255) NULL,

    PRIMARY KEY (id),
    UNIQUE KEY uq_marc_emp_tipo_hora (id_empleado, tipo, fecha_hora),
    KEY ix_marc_emp_fecha (id_empleado, fecha),
    KEY ix_marc_fecha (fecha)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;


-- -----------------------------------------------------------------------------
-- 2. JORNADA_DIA: el día ya calculado a partir de las marcaciones.
--    Esta sí se recalcula. De aquí sale la letra que va a la planilla.
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS jornada_dia (
    id                      BIGINT       NOT NULL AUTO_INCREMENT,
    id_empleado             INT          NOT NULL,
    fecha                   DATE         NOT NULL,
    area                   VARCHAR(50)   NULL,

    laborable               TINYINT(1)   NOT NULL DEFAULT 1,
    hora_prog_ingreso       TIME         NULL,
    hora_prog_salida        TIME         NULL,

    hora_entrada            DATETIME     NULL,
    hora_salida             DATETIME     NULL,
    minutos_trabajados      INT          NOT NULL DEFAULT 0,
    minutos_refrigerio      INT          NOT NULL DEFAULT 0,
    minutos_tardanza        INT          NOT NULL DEFAULT 0,
    minutos_salida_antes    INT          NOT NULL DEFAULT 0,
    minutos_sobretiempo     INT          NOT NULL DEFAULT 0,

    estado_sugerido         VARCHAR(5)   NULL,          -- lo que calculó el sistema (A, MJ, DT, FT, ...)
    estado_final            VARCHAR(5)   NULL,          -- lo que confirmó RRHH y se copia a la planilla
    requiere_revision       TINYINT(1)   NOT NULL DEFAULT 0,
    motivo_revision         VARCHAR(255) NULL,

    calculado_el            DATETIME     NULL,
    confirmado_por          INT          NULL,
    confirmado_el           DATETIME     NULL,

    PRIMARY KEY (id),
    UNIQUE KEY uq_jornada_emp_fecha (id_empleado, fecha),
    KEY ix_jornada_fecha (fecha),
    KEY ix_jornada_revision (requiere_revision)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;


-- -----------------------------------------------------------------------------
-- 3. PERMISO: salir temprano, entrar tarde, salir un rato y volver, licencias.
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS permiso (
    id                      BIGINT       NOT NULL AUTO_INCREMENT,
    id_empleado             INT          NOT NULL,
    tipo                    VARCHAR(24)  NOT NULL,      -- INGRESO_TARDE | SALIDA_TEMPRANA | SALIDA_RETORNO |
                                                        -- DIA_COMPLETO | LACTANCIA | SINDICAL | CITACION |
                                                        -- MEDICO | DEFUNCION | PATERNIDAD | OTRO
    desde                   DATETIME     NOT NULL,
    hasta                   DATETIME     NOT NULL,
    con_goce                TINYINT(1)   NOT NULL DEFAULT 1,
    minutos_compensados     INT          NOT NULL DEFAULT 0,  -- cuánto se cubre con el banco de horas
    estado_planilla         VARCHAR(5)   NULL,          -- letra que le toca si corresponde (LG, LSG, DC, DM...)

    motivo                  VARCHAR(255) NULL,
    documento               VARCHAR(255) NULL,          -- certificado, citación, etc.

    estado                  VARCHAR(12)  NOT NULL DEFAULT 'SOLICITADO',  -- SOLICITADO | APROBADO | RECHAZADO | ANULADO | USADO
    origen                  VARCHAR(10)  NOT NULL DEFAULT 'APP',         -- APP | WEB
    solicitado_por          INT          NULL,
    solicitado_el           DATETIME     NULL,
    resuelto_por            INT          NULL,
    resuelto_el             DATETIME     NULL,
    respuesta               VARCHAR(255) NULL,

    PRIMARY KEY (id),
    KEY ix_permiso_emp_fecha (id_empleado, desde),
    KEY ix_permiso_estado (estado)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;


-- -----------------------------------------------------------------------------
-- 4. BANCO_HORAS: libro de movimientos del saldo de horas.
--    Se suman minutos cuando hay sobretiempo ratificado y se restan cuando el
--    trabajador compensa. El saldo es la suma; nunca se guarda un total editable.
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS banco_horas (
    id                      BIGINT       NOT NULL AUTO_INCREMENT,
    id_empleado             INT          NOT NULL,
    fecha                   DATE         NOT NULL,
    minutos                 INT          NOT NULL,      -- positivo gana, negativo gasta
    tipo                    VARCHAR(16)  NOT NULL,      -- SOBRETIEMPO | COMPENSACION | CADUCIDAD | AJUSTE | PAGADO
    estado                  VARCHAR(12)  NOT NULL DEFAULT 'PENDIENTE',  -- PENDIENTE | RATIFICADO | RECHAZADO
    vence                   DATE         NULL,

    id_marcacion            BIGINT       NULL,
    id_permiso              BIGINT       NULL,
    nota                    VARCHAR(255) NULL,
    registrado_por          INT          NULL,
    registrado_el           DATETIME     NULL,
    ratificado_por          INT          NULL,
    ratificado_el           DATETIME     NULL,

    PRIMARY KEY (id),
    KEY ix_banco_emp (id_empleado, estado),
    KEY ix_banco_fecha (fecha)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;


-- -----------------------------------------------------------------------------
-- 5. HORARIO: reemplaza a las cuatro columnas de texto de la tabla empleado.
--    Tiene vigencia (desde/hasta) y una fila por día de la semana, así soporta
--    turnos rotativos y cambios de horario a mitad de mes.
--    Mientras no se cargue nada aquí, el sistema sigue usando empleado.hora_ingreso.
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS horario (
    id                      INT          NOT NULL AUTO_INCREMENT,
    id_empleado             INT          NULL,          -- NULL = horario plantilla para varios
    nombre                  VARCHAR(80)  NULL,
    desde                   DATE         NOT NULL,
    hasta                   DATE         NULL,          -- NULL = vigente
    activo                  TINYINT(1)   NOT NULL DEFAULT 1,
    PRIMARY KEY (id),
    KEY ix_horario_emp (id_empleado, desde)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS horario_detalle (
    id                      INT          NOT NULL AUTO_INCREMENT,
    id_horario              INT          NOT NULL,
    dia_semana              TINYINT      NOT NULL,      -- 0 = lunes ... 6 = domingo
    laborable               TINYINT(1)   NOT NULL DEFAULT 1,
    hora_ingreso            TIME         NULL,
    hora_salida             TIME         NULL,
    refrigerio_inicio       TIME         NULL,
    refrigerio_fin          TIME         NULL,
    PRIMARY KEY (id),
    UNIQUE KEY uq_hordet (id_horario, dia_semana),
    KEY ix_hordet_horario (id_horario)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;


-- -----------------------------------------------------------------------------
-- 6. GEOCERCA: dónde vale marcar. Además lleva el pasaje y el viático de la
--    localidad, así la marcación puede llenarlos sola en la planilla.
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS geocerca (
    id                      INT          NOT NULL AUTO_INCREMENT,
    nombre                  VARCHAR(80)  NOT NULL,
    tipo                    VARCHAR(16)  NOT NULL DEFAULT 'OFICINA',  -- OFICINA | LOCALIDAD | ZONA
    lat                     DOUBLE       NOT NULL,
    lon                     DOUBLE       NOT NULL,
    radio_m                 INT          NOT NULL DEFAULT 150,
    localidad               VARCHAR(80)  NULL,
    pasajes                 DECIMAL(8,2) NULL,
    viaticos                DECIMAL(8,2) NULL,
    areas                   VARCHAR(255) NULL,          -- áreas que pueden marcar aquí; vacío = todas
    activo                  TINYINT(1)   NOT NULL DEFAULT 1,
    PRIMARY KEY (id),
    KEY ix_geocerca_activo (activo)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;


-- -----------------------------------------------------------------------------
-- 7. ASISTENCIA_CONFIG: las reglas que decide RRHH, guardadas como dato y no
--    escondidas en el código. Se pueden cambiar sin tocar el programa.
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS asistencia_config (
    clave                   VARCHAR(50)  NOT NULL,
    valor                   VARCHAR(255) NOT NULL,
    descripcion             VARCHAR(255) NULL,
    actualizado_por         VARCHAR(100) NULL,
    actualizado_en          DATETIME     NULL,
    PRIMARY KEY (clave)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;


-- -----------------------------------------------------------------------------
-- 8. LLAVE_BIOMETRICA: la llave pública que el celular crea una sola vez,
--    atada a la huella del trabajador. Con ella el servidor comprueba que la
--    marcación la firmó ESE celular después de una autenticación biométrica.
--    Si el trabajador registra otra huella en el teléfono, Android invalida la
--    llave y la app tiene que volver a vincularse (y eso queda registrado).
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS llave_biometrica (
    id_usuario              INT          NOT NULL,
    device_id               VARCHAR(120) NOT NULL,
    llave_publica           TEXT         NOT NULL,      -- X.509 en base64
    algoritmo               VARCHAR(30)  NOT NULL DEFAULT 'SHA256withECDSA',
    registrada_el           DATETIME     NULL,
    ultimo_uso              DATETIME     NULL,
    reemplazos              INT          NOT NULL DEFAULT 0,  -- cuántas veces se volvió a registrar
    PRIMARY KEY (id_usuario)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;


-- =============================================================================
-- VALORES INICIALES DE CONFIGURACIÓN
-- Cámbialos con RRHH. Están puestos con lo más común en Perú, pero son
-- supuestos: revísalos antes de poner esto en producción.
-- =============================================================================
INSERT INTO asistencia_config (clave, valor, descripcion, actualizado_en) VALUES
  ('TOLERANCIA_INGRESO_MIN',   '10',   'Minutos de gracia al ingreso antes de contar tardanza', NOW()),
  ('TOLERANCIA_SALIDA_MIN',    '5',    'Minutos antes de la hora de salida que no cuentan como salida temprana', NOW()),
  ('TOLERANCIA_REFRIGERIO_MIN','10',   'Minutos de gracia sobre el refrigerio programado antes de sumar exceso a tardanza', NOW()),
  ('SOBRETIEMPO_MINIMO_MIN',   '15',   'Sobretiempo menor a esto no se registra', NOW()),
  ('SOBRETIEMPO_REQUIERE_OK',  '1',    '1 = el sobretiempo entra al banco solo cuando el supervisor lo ratifica', NOW()),
  ('REFRIGERIO_MIN',           '60',   'Minutos de refrigerio cuando el horario no los indica', NOW()),
  ('RADIO_GEOCERCA_M',         '150',  'Radio por defecto de una geocerca', NOW()),
  ('PRECISION_MAX_M',          '200',  'Peor precisión de GPS que se acepta sin avisar', NOW()),
  ('RECHAZA_FUERA_DE_ZONA',    '0',    '0 = marca igual y queda avisado; 1 = no deja marcar fuera de la geocerca', NOW()),
  ('RECHAZA_SIN_FIRMA',        '0',    '0 = acepta mientras la app vieja no firme; 1 = exige firma biométrica', NOW()),
  ('RECHAZA_MOCK',             '1',    '1 = no deja marcar con ubicación simulada (recomendado dejarlo en 1)', NOW()),
  ('MAX_DIAS_ATRAS',           '7',    'Marcaciones sin señal más viejas que esto ya no se aceptan', NOW()),
  ('SALDO_VENCE_DIAS',         '90',   'A los cuántos días vence el saldo de horas (0 = no vence)', NOW()),
  ('MEDIA_JORNADA_PORCENTAJE', '60',   'Si trabajó menos de este % de la jornada, se sugiere MJ', NOW()),
  ('COMPENSACION_AUTOMATICA',  '0',    '0 = el supervisor aprueba la compensación; 1 = se aprueba sola si le alcanza el saldo', NOW())
ON DUPLICATE KEY UPDATE descripcion = VALUES(descripcion);


-- =============================================================================
-- GEOCERCAS DE EJEMPLO
-- Los pasajes y viáticos son los que ya están en la leyenda del sistema web.
-- FALTAN LAS COORDENADAS REALES: pon las de verdad antes de activar la geocerca,
-- o deja RECHAZA_FUERA_DE_ZONA en 0 hasta tenerlas.
-- =============================================================================
-- INSERT INTO geocerca (nombre, tipo, lat, lon, radio_m, localidad, pasajes, viaticos) VALUES
--   ('Oficina Trujillo', 'OFICINA',   -8.1116, -79.0288, 150, NULL,           NULL,  NULL),
--   ('Chocope',          'LOCALIDAD', -7.7906, -79.2158, 800, 'CHOCOPE',      16.00, 10.00),
--   ('Paiján',           'LOCALIDAD', -7.7336, -79.2889, 800, 'PAIJAN',       18.00, 10.00),
--   ('Malabrigo',        'LOCALIDAD', -7.7000, -79.4330, 800, 'MALABRIGO',    20.00, 10.00),
--   ('Chepén',           'LOCALIDAD', -7.2256, -79.4294, 800, 'CHEPEN',       30.00, 15.00),
--   ('Pacanguilla',      'LOCALIDAD', -7.2600, -79.5100, 800, 'PACANGUILLA',  36.00, 15.00);
