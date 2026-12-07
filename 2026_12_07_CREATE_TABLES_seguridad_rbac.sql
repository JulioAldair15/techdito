-- =============================================================================
-- SISTEMA DE ROLES Y PERMISOS (RBAC) - TECHDITO
-- El sistema crea estas tablas automáticamente la primera vez que arranca;
-- este script queda como respaldo por si el usuario de MySQL no tiene permiso
-- CREATE TABLE en producción.
-- =============================================================================

CREATE TABLE IF NOT EXISTS seg_rol (
    id_rol          INT          NOT NULL AUTO_INCREMENT,
    codigo          VARCHAR(50)  NOT NULL,
    nombre          VARCHAR(100) NOT NULL,
    descripcion     VARCHAR(255) NULL,
    color           VARCHAR(20)  NOT NULL DEFAULT '#2563eb',
    es_superadmin   TINYINT(1)   NOT NULL DEFAULT 0,
    es_sistema      TINYINT(1)   NOT NULL DEFAULT 0,
    activo          TINYINT(1)   NOT NULL DEFAULT 1,
    creado_el       DATETIME     NULL,
    actualizado_el  DATETIME     NULL,
    PRIMARY KEY (id_rol),
    UNIQUE KEY uq_seg_rol_codigo (codigo)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;


CREATE TABLE IF NOT EXISTS seg_rol_permiso (
    id              INT          NOT NULL AUTO_INCREMENT,
    id_rol          INT          NOT NULL,
    permiso         VARCHAR(80)  NOT NULL,
    PRIMARY KEY (id),
    UNIQUE KEY uq_seg_rol_permiso (id_rol, permiso),
    KEY ix_seg_rp_rol (id_rol)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;


CREATE TABLE IF NOT EXISTS seg_usuario_acceso (
    id_usuario      INT          NOT NULL,
    id_rol          INT          NULL,
    activo          TINYINT(1)   NOT NULL DEFAULT 1,
    permite_web     TINYINT(1)   NOT NULL DEFAULT 1,
    todas_areas     TINYINT(1)   NOT NULL DEFAULT 0,
    areas           VARCHAR(500) NULL,
    solo_cargas     TINYINT(1)   NOT NULL DEFAULT 0,
    actualizado_por VARCHAR(100) NULL,
    actualizado_el  DATETIME     NULL,
    PRIMARY KEY (id_usuario),
    KEY ix_seg_ua_rol (id_rol)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;


CREATE TABLE IF NOT EXISTS seg_usuario_permiso (
    id              INT          NOT NULL AUTO_INCREMENT,
    id_usuario      INT          NOT NULL,
    permiso         VARCHAR(80)  NOT NULL,
    efecto          VARCHAR(10)  NOT NULL DEFAULT 'ALLOW', -- ALLOW | DENY
    PRIMARY KEY (id),
    UNIQUE KEY uq_seg_usr_permiso (id_usuario, permiso),
    KEY ix_seg_up_usuario (id_usuario)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
