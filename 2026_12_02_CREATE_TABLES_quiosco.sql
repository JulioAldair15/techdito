-- ====================================================================
-- QUIOSCO: PUESTO DE MARCACION COMPARTIDO (base radian_asistencias)
-- ====================================================================
-- Estas dos tablas las crea sola la aplicacion la primera vez que se usa
-- el quiosco. Este archivo esta aqui por dos razones:
--   1) para que puedas ver exactamente que se va a crear, y
--   2) para registrar el primer puesto a mano si prefieres no hacerlo
--      desde la pantalla web.
--
-- No borra ni cambia nada de lo que ya existe.
-- ====================================================================

-- --------------------------------------------------------------------
-- EL PIN DE CADA TRABAJADOR
-- --------------------------------------------------------------------
-- El PIN NO se guarda tal cual. Se guarda el resultado de pasarlo 140000
-- veces por PBKDF2-SHA256 con una sal distinta para cada trabajador. Ni
-- leyendo esta tabla se puede saber el PIN de nadie.
--
-- debe_cambiar = 1 significa que todavia es el PIN temporal que entrego
-- Recursos Humanos. La primera vez que el trabajador marca, el sistema lo
-- obliga a cambiarlo. Desde ese momento solo el lo sabe: es lo que hace
-- que nadie pueda marcar por el.
CREATE TABLE IF NOT EXISTS asistencia_pin (
    id_empleado      INT          NOT NULL,
    hash_pin         VARCHAR(200) NOT NULL,
    sal              VARCHAR(64)  NOT NULL,
    vueltas          INT          NOT NULL DEFAULT 140000,
    debe_cambiar     TINYINT(1)   NOT NULL DEFAULT 1,
    creado_por       INT          NULL,
    creado_el        DATETIME     NULL,
    cambiado_el      DATETIME     NULL,
    intentos         INT          NOT NULL DEFAULT 0,
    bloqueado_hasta  DATETIME     NULL,
    ultimo_uso       DATETIME     NULL,
    PRIMARY KEY (id_empleado)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- --------------------------------------------------------------------
-- LOS PUESTOS DE MARCACION
-- --------------------------------------------------------------------
-- Un puesto es una cuenta de usuario que vive en el celular de la caseta.
-- id_usuario es el de esa cuenta en la tabla de usuarios.
-- areas: claves de area separadas por coma (si queda vacio, se usa la que
--        esta configurada por defecto para el quiosco).
-- device_id: el ultimo celular que uso el puesto. Queda atado a ese equipo:
--        si alguien entra con la cuenta del puesto desde otro celular, no
--        pasa. Para cambiar de equipo hay que soltarlo desde la pantalla web.
CREATE TABLE IF NOT EXISTS asistencia_kiosco (
    id_usuario   INT          NOT NULL,
    nombre       VARCHAR(100) NOT NULL,
    areas        VARCHAR(255) NULL,
    device_id    VARCHAR(120) NULL,
    activo       TINYINT(1)   NOT NULL DEFAULT 1,
    creado_por   INT          NULL,
    creado_el    DATETIME     NULL,
    ultimo_uso   DATETIME     NULL,
    PRIMARY KEY (id_usuario)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ====================================================================
-- REGISTRAR EL PRIMER PUESTO (opcional: se puede hacer desde la web)
-- ====================================================================
-- 1) Averigua el id de la cuenta que va a vivir en el celular de la caseta.
--    Esa cuenta tiene que existir ya en la tabla de usuarios.
--
--    SELECT id_usuario, user FROM usuario WHERE user = 'vigilancia';
--
-- 2) Registra el puesto con ese id (cambia el 3 por el que te salio):
--
-- INSERT INTO asistencia_kiosco (id_usuario, nombre, areas, activo, creado_el)
-- VALUES (3, 'Caseta de vigilancia', 'administrativo_1', 1, NOW());
--
-- 3) Los PIN NO se insertan a mano: se entregan desde la pantalla web
--    (Asistencia -> Quiosco y PIN -> Dar PIN). El sistema genera el PIN
--    temporal, lo muestra una sola vez y guarda solo su hash.
-- ====================================================================
