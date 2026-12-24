# -*- coding: utf-8 -*-
"""
SISTEMA DE ROLES, PERMISOS Y CONTROL DE ACCESO (RBAC) — TECHDITO
=================================================================
Reemplaza por completo las listas negras hardcodeadas en HTML y los filtros
dispersos por nombre de usuario.

Qué ofrece:
  1. Modelo RBAC en MySQL (tablas seg_rol, seg_rol_permiso, seg_usuario_acceso,
     seg_usuario_permiso) creadas automáticamente al iniciar si no existen.
  2. Migración automática (seed inicial) que crea los roles base y conserva los
     accesos legítimos de los usuarios existentes el día 1.
  3. Política fail-closed (cerrado por defecto): ningún usuario nuevo ni ningún
     operario puede abrir módulos o APIs sin tener permiso explícito.
  4. Guardián global (@app.before_request) que valida:
       - Sesión válida, cuenta activa y acceso web habilitado (permite_web=1).
       - Permiso exacto requerido por cada ruta HTTP del sistema.
       - Alcance por área en rutas de Asistencias.
       - Registro automático en auditoria_acceso ante intentos denegados.
  5. API REST completa (/api/seguridad/*) para el módulo visual "Roles y Permisos".
"""

import logging
import re
import traceback
from datetime import datetime, timedelta
from functools import wraps
from flask import g, jsonify, redirect, request, session, url_for

log = logging.getLogger(__name__)

try:
    from zoneinfo import ZoneInfo
    LIMA = ZoneInfo("America/Lima")
except Exception:
    LIMA = None


def _ahora_lima():
    if LIMA is not None:
        try:
            return datetime.now(LIMA).replace(tzinfo=None)
        except Exception:
            pass
    return datetime.utcnow() - timedelta(hours=5)


# =============================================================================
# 1. CATÁLOGO OFICIAL DE ÁREAS Y MÓDULOS / PERMISOS
# =============================================================================

AREAS_CATALOGO = [
    {"clave": "catastro",         "nombre": "Gestión Catastral",                         "areas_bd": ["CATASTRO"]},
    {"clave": "lecturas",         "nombre": "Lecturas (Toma de Estado)",                 "areas_bd": ["TOMA DE ESTADO"]},
    {"clave": "inspecciones",     "nombre": "Inspecciones Comerciales",                  "areas_bd": ["INSPECCIONES"]},
    {"clave": "recaudacion",      "nombre": "Recaudación y Custodia de Valores",         "areas_bd": ["RECAUDACION"]},
    {"clave": "distribucion",     "nombre": "Distribución de Recibos y Comunicaciones",  "areas_bd": ["DISTRIBUCION"]},
    {"clave": "medidores",        "nombre": "Gestión de Medidores",                      "areas_bd": ["MEDICION"]},
    {"clave": "persuasivas",      "nombre": "Acciones Persuasivas",                      "areas_bd": ["PERSUASIVAS"]},
    {"clave": "norte",            "nombre": "Zona Norte",                                "areas_bd": ["NORTE"]},
    {"clave": "administrativo_1", "nombre": "Administrativo",                            "areas_bd": ["ADMINISTRATIVO"]},
]

AREAS_POR_CLAVE = {a["clave"]: a for a in AREAS_CATALOGO}

# Cada módulo define su sección HTML, categoría, ícono y permisos granulares.
# El primer permiso marcado con es_acceso_modulo=True controla la visibilidad
# del módulo en el menú lateral y en las tarjetas rápidas.
MODULOS_CATALOGO = [
    # --- PERSONAL Y ASISTENCIA ---
    {
        "clave": "asistencias",
        "seccion": "asistencias",
        "nombre": "Asistencias (Planilla)",
        "descripcion": "Calendario heatmap, navegación por fecha y registro diario de asistencias por área (periodo 26 al 25, incluye Tardanza T).",
        "icono": "fa-calendar-check",
        "categoria": "Personal y Asistencia",
        "permisos": [
            {"codigo": "asistencias.ver",           "etiqueta": "Ver asistencias",       "descripcion": "Consultar calendario y personal de sus áreas autorizadas.", "es_acceso_modulo": True},
            {"codigo": "asistencias.editar",        "etiqueta": "Registrar / eliminar",  "descripcion": "Guardar cambios y eliminar registros de asistencia en sus áreas."},
            {"codigo": "asistencias.periodo_admin", "etiqueta": "Administrar periodos",  "descripcion": "Reabrir o cerrar periodos 26–25 y registrar en periodos cerrados."},
        ],
    },
    {
        "clave": "asistencia_control",
        "seccion": "asistencia_control",
        "nombre": "Control de Asistencia",
        "descripcion": "Marcaciones app/quiosco con control de refrigerio, permisos, banco de horas, ratificación de sobretiempo y gestión de PINs.",
        "icono": "fa-fingerprint",
        "categoria": "Personal y Asistencia",
        "permisos": [
            {"codigo": "asistencia_control.ver",       "etiqueta": "Ver marcaciones",    "descripcion": "Revisar marcaciones del día, permisos, deudas y puestos quiosco.", "es_acceso_modulo": True},
            {"codigo": "asistencia_control.gestionar", "etiqueta": "Gestionar y aprobar","descripcion": "Confirmar en planilla, aprobar permisos, ratificar horas extras, anular marcaciones y administrar quioscos/PINs."},
        ],
    },
    {
        "clave": "administrativo",
        "seccion": "administrativo",
        "nombre": "Reportes de Asistencia",
        "descripcion": "Planilla completa e individual, consolidados con totales de pasajes/viáticos, dashboard gerencial PDF, boletas y Excel.",
        "icono": "fa-file-invoice-dollar",
        "categoria": "Personal y Asistencia",
        "permisos": [
            {"codigo": "reportes_asistencia.ver", "etiqueta": "Consultar y exportar", "descripcion": "Ver reportes, consolidados, generar boletas y exportar Excel/PDF.", "es_acceso_modulo": True},
        ],
    },
    {
        "clave": "empleados",
        "seccion": "empleados",
        "nombre": "Gestión de Empleados",
        "descripcion": "Legajo de personal, horarios, pensión AFP/ONP, vacaciones, descansos médicos, licencias, récord y equipos móviles.",
        "icono": "fa-users-cog",
        "categoria": "Personal y Asistencia",
        "permisos": [
            {"codigo": "empleados.ver",       "etiqueta": "Ver personal",         "descripcion": "Listar y ver ficha completa de empleados, récord y ubicación.", "es_acceso_modulo": True},
            {"codigo": "empleados.gestionar", "etiqueta": "Crear, editar y cesar","descripcion": "Registrar empleados, actualizar datos, cesar personal y eliminar documentos."},
        ],
    },
    {
        "clave": "planilla",
        "seccion": "planilla",
        "nombre": "Planilla y Vacaciones",
        "descripcion": "Planilla mensual de remuneraciones (ciclo 26–25), liquidación de vacaciones con promedios 6 meses, AFP/ONP, Renta 5ta, EsSalud 9%, cuotas de equipos y exportación contable/banco.",
        "icono": "fa-money-check-dollar",
        "categoria": "Personal y Asistencia",
        "permisos": [
            {"codigo": "planilla.ver",       "etiqueta": "Ver planilla y boletas",   "descripcion": "Consultar planillas, vacaciones, boletas y exportar Excel contable/bancario.", "es_acceso_modulo": True},
            {"codigo": "planilla.gestionar", "etiqueta": "Generar y editar planilla","descripcion": "Generar/sincronizar planillas, editar bonos, horas extras, historial 6m y parámetros SBS."},
            {"codigo": "planilla.cerrar",    "etiqueta": "Cerrar y reabrir periodos","descripcion": "Cerrar periodos de planilla (aplica cuotas de equipos) o reabrir/eliminar borradores."},
        ],
    },

    # --- OPERACIONES Y CAMPO ---
    {
        "clave": "mapa",
        "seccion": "mapa",
        "nombre": "Mapa",
        "descripcion": "Mapa interactivo en vivo, procesamiento de coordenadas, consulta fotográfica y descarga de planos/ZIP.",
        "icono": "fa-map-location-dot",
        "categoria": "Operaciones y Campo",
        "permisos": [
            {"codigo": "mapa.ver", "etiqueta": "Usar módulo Mapa", "descripcion": "Cargar coordenadas, ver ubicaciones, fotos y descargar planos/ZIP.", "es_acceso_modulo": True},
        ],
    },
    {
        "clave": "rutas",
        "seccion": "rutas",
        "nombre": "Rutas y Cargas",
        "descripcion": "Generador automático y desde Excel de rutas sobre mapa, consulta de suministros y GIS.",
        "icono": "fa-route",
        "categoria": "Operaciones y Campo",
        "permisos": [
            {"codigo": "rutas.ver",    "etiqueta": "Generar y consultar",   "descripcion": "Generar rutas, recalcular cargas, exportar y consultar suministros/GIS.", "es_acceso_modulo": True},
            {"codigo": "rutas.editar", "etiqueta": "Fijar coordenadas",     "descripcion": "Guardar ubicaciones manuales de suministros en el mapa."},
        ],
    },
    {
        "clave": "monitoreo",
        "seccion": "monitoreo",
        "nombre": "Monitoreo GPS",
        "descripcion": "Seguimiento en vivo de operarios en campo, historial de recorridos y modo robo.",
        "icono": "fa-satellite-dish",
        "categoria": "Operaciones y Campo",
        "permisos": [
            {"codigo": "monitoreo.ver",       "etiqueta": "Ver mapa y recorridos",   "descripcion": "Consultar ubicación en vivo y recorridos por fecha.", "es_acceso_modulo": True},
            {"codigo": "monitoreo.gestionar", "etiqueta": "Modo robo y dispositivos","descripcion": "Activar alerta de robo/pérdida y desvincular equipos."},
        ],
    },
    # (Módulo 'Fotoconsulta' oculto globalmente; /buscar e /imagen siguen habilitados para Mapa, Revalidación, Gerencia y Rutas)

    # --- LECTURAS Y GERENCIA ---
    # (Módulos 'Validación Lecturas' y 'Dashboard' ocultos globalmente; código conservado en routes.py / inicio.html)
    {
        "clave": "revalidacion",
        "seccion": "revalidacion",
        "nombre": "Revalidación",
        "descripcion": "Matriz de lecturas, visor fotográfico con zoom/lightbox, seguimiento de avances y reportes.",
        "icono": "fa-check-double",
        "categoria": "Lecturas y Gerencia",
        "permisos": [
            {"codigo": "revalidacion.ver",       "etiqueta": "Ver matriz y avances",  "descripcion": "Consultar lecturas, revisiones, fotos, avances y reportes.", "es_acceso_modulo": True},
            {"codigo": "revalidacion.gestionar", "etiqueta": "Subir CSV y gestionar", "descripcion": "Cargar matriz CSV, cambiar estados de revisión y confirmar operarios."},
        ],
    },
    {
        "clave": "produccion",
        "seccion": "produccion",
        "nombre": "Gerencia / Producción",
        "descripcion": "Panel gerencial de campo y digitación con línea de tiempo real, tiempos muertos, sobretiempo y cargas diarias.",
        "icono": "fa-user-tie",
        "categoria": "Lecturas y Gerencia",
        "permisos": [
            {"codigo": "produccion.ver",       "etiqueta": "Ver producción y cargas", "descripcion": "Acceder al panel de Producción / Digitación / Cargas diarias.", "es_acceso_modulo": True},
            {"codigo": "produccion.gestionar", "etiqueta": "Cargar CSV y asignar",    "descripcion": "Subir archivos de producción/digitación y guardar cargas diarias."},
        ],
    },

    # --- ALMACÉN Y DOCUMENTOS ---
    {
        "clave": "almacen",
        "seccion": "almacen",
        "nombre": "Almacén e Inventario",
        "descripcion": "Control de stock, entradas, salidas, proveedores, conteo físico y kardex.",
        "icono": "fa-truck-loading",
        "categoria": "Almacén y Documentos",
        "permisos": [
            {"codigo": "almacen.ver",       "etiqueta": "Ver inventario y kardex", "descripcion": "Consultar stock, histórico, bitácora y exportar Excel.", "es_acceso_modulo": True},
            {"codigo": "almacen.gestionar", "etiqueta": "Operar almacén",          "descripcion": "Crear/editar productos, proveedores, entradas, salidas y conteos."},
            {"codigo": "almacen.eliminar",  "etiqueta": "Eliminar registros",      "descripcion": "Eliminar movimientos, productos o proveedores del almacén."},
        ],
    },
    {
        "clave": "equipos_moviles",
        "seccion": "equipos_moviles",
        "nombre": "Equipos Móviles",
        "descripcion": "Control de celulares empresariales, cargadores portátiles, líneas, actas PDF, incidencias en campo y descuentos.",
        "icono": "fa-mobile-screen-button",
        "categoria": "Almacén y Documentos",
        "permisos": [
            {"codigo": "equipos_moviles.ver",        "etiqueta": "Ver inventario y actas",     "descripcion": "Consultar celulares, power banks, líneas, trazabilidad, incidencias y descargar actas PDF.", "es_acceso_modulo": True},
            {"codigo": "equipos_moviles.gestionar",  "etiqueta": "Asignar y gestionar soporte","descripcion": "Registrar equipos, entregas, cambios, devoluciones, vacaciones, incidencias, adjuntos e importar Excel."},
            {"codigo": "equipos_moviles.descuentos", "etiqueta": "Aprobar descuentos RRHH",    "descripcion": "Evaluar y aprobar descuentos en planilla y medidas disciplinarias por pérdida, robo o daño."},
        ],
    },
    # (Módulos 'Control de Materiales' y 'Generar Carga' ocultos globalmente; código conservado en routes.py / inicio.html)
    {
        "clave": "cartas_1",
        "seccion": "cartas_1",
        "nombre": "Gestión de Cartas",
        "descripcion": "Registro de cartas emitidas/recibidas, análisis de PDF y trazabilidad de hilos.",
        "icono": "fa-file-alt",
        "categoria": "Almacén y Documentos",
        "permisos": [
            {"codigo": "cartas.ver",       "etiqueta": "Ver y descargar cartas", "descripcion": "Listar cartas, ver trazabilidad, bitácora y descargar PDF.", "es_acceso_modulo": True},
            {"codigo": "cartas.gestionar", "etiqueta": "Registrar y editar",     "descripcion": "Analizar PDF, registrar nuevas cartas y actualizar estados."},
            {"codigo": "cartas.eliminar",  "etiqueta": "Eliminar cartas",        "descripcion": "Eliminar documentos del registro de cartas."},
        ],
    },
    {
        "clave": "fichas",
        "seccion": "fichas",
        "nombre": "Documentos / Fichas",
        "descripcion": "Generación de fichas desde Excel, levantamientos y descarga ZIP.",
        "icono": "fa-folder-open",
        "categoria": "Almacén y Documentos",
        "permisos": [
            {"codigo": "documentos.ver", "etiqueta": "Generar documentos", "descripcion": "Subir Excel, generar fichas, levantamientos y descargar ZIP.", "es_acceso_modulo": True},
        ],
    },
    {
        "clave": "renombrado",
        "seccion": "renombrado",
        "nombre": "Renombrado",
        "descripcion": "Renombrado automático de fichas y archivos escaneados.",
        "icono": "fa-pen-nib",
        "categoria": "Almacén y Documentos",
        "permisos": [
            {"codigo": "renombrado.ver", "etiqueta": "Renombrar archivos", "descripcion": "Ejecutar procesos de renombrado de fichas.", "es_acceso_modulo": True},
        ],
    },
    {
        "clave": "dbf",
        "seccion": "dbf",
        "nombre": "Convertir DBF",
        "descripcion": "Conversión y previsualización FoxPro DBF para Inspecciones Comerciales, Reaperturas/Persuasivas y Cierres Simples.",
        "icono": "fa-file-code",
        "categoria": "Almacén y Documentos",
        "permisos": [
            {"codigo": "dbf.ver", "etiqueta": "Convertir DBF", "descripcion": "Previsualizar y descargar archivos DBF de inspecciones, reaperturas y cierres simples.", "es_acceso_modulo": True},
        ],
    },
    {
        "clave": "cartas",
        "seccion": "cartas",
        "nombre": "Recibos",
        "descripcion": "Generación de cartas PDF de recibos, asignaciones y archivos transformados.",
        "icono": "fa-envelope-open-text",
        "categoria": "Almacén y Documentos",
        "permisos": [
            {"codigo": "recibos.ver", "etiqueta": "Generar recibos", "descripcion": "Generar cartas PDF de recibos y procesar asignaciones.", "es_acceso_modulo": True},
        ],
    },

    # --- ADMINISTRACIÓN ---
    {
        "clave": "seguridad",
        "seccion": "seguridad",
        "nombre": "Roles y Permisos",
        "descripcion": "Administración centralizada de roles, permisos por módulo, áreas y cuentas de usuario.",
        "icono": "fa-user-shield",
        "categoria": "Administración",
        "permisos": [
            {"codigo": "seguridad.gestionar", "etiqueta": "Administrar seguridad", "descripcion": "Crear/editar roles, asignar accesos a módulos, áreas y gestionar cuentas de usuario.", "es_acceso_modulo": True},
        ],
    },
]

TODOS_PERMISOS = {p["codigo"] for m in MODULOS_CATALOGO for p in m["permisos"]}

# Sección HTML -> tupla de permisos que habilitan mostrarla (basta tener UNO del módulo)
SECCION_A_PERMISO = {}
for _m in MODULOS_CATALOGO:
    SECCION_A_PERMISO[_m["seccion"]] = tuple(p["codigo"] for p in _m["permisos"])
# Subsecciones de asistencias y boletas
for _a in AREAS_CATALOGO:
    SECCION_A_PERMISO[_a["clave"]] = ("asistencias.ver", "asistencias.editar", "asistencias.periodo_admin")
SECCION_A_PERMISO["boletas"] = ("reportes_asistencia.ver",)


# =============================================================================
# 2. POLÍTICA DE RUTAS HTTP (BACKEND GUARDIÁN)
# =============================================================================

# Rutas que NO pasan por cookie de sesión web:
# - Login/logout/estáticos
# - Rutas móviles/quiosco con su propio token Bearer (/api/movil/...)
# - Endpoints heredados de servicios externos (indexador local y app Retrofit legacy)
PREFIJOS_PUBLICOS = (
    "/static/",
    "/api/movil/",
)

RUTAS_PUBLICAS_EXACTAS = {
    "/",
    "/login",
    "/logout",
    "/favicon.ico",
    "/add-or-update-imagenes",       # usado por scripts indexador-*.py
    "/api/actualizar_revalidacion",  # usado por app móvil Android (Retrofit)
}

# Prefijos de endpoints heredados de app móvil con parámetro en URL
PREFIJOS_MOVIL_LEGACY = (
    "/api/descargar_matriz/",        # usado por app móvil Android (Retrofit)
)

# Rutas autenticadas genéricas (cualquier usuario web activo puede llamarlas)
RUTAS_SOLO_SESION = {
    "/inicio",
    "/registrar-modulo",
    "/api/detalle_alerta",
    "/api/inicio/resumen",
    "/api/seguridad/mi-perfil",
    "/api/seguridad/recientes",
}

# Rutas de módulos ocultos globalmente (código conservado, acceso bloqueado para todos)
RUTAS_MODULOS_OCULTOS = {
    "/upload",                       # Validación Lecturas
    "/descargar-analisis",           # Validación Lecturas
    "/api/guardar_carga_dia",        # Control de Materiales
    "/api/guardar_trabajo_diario",   # Control de Materiales
    "/previsualizar-carga",          # Generar Carga
    "/descargar-carga",              # Generar Carga
    "/api/dashboard-data",           # Dashboard
}

# Mapa de prefijos/rutas exactas -> tupla de permisos válidos (basta tener UNO)
# Se evalúa primero exacto, luego por prefijo más largo.
POLITICAS_EXACTAS = {
    # Asistencias (planilla)
    "/verificar-asistencias-mes":         ("asistencias.ver",),
    "/añadir-empleados":                  ("asistencias.ver", "asistencias.editar"),
    "/auditar-cambio-pasajes":            ("asistencias.editar",),
    "/auditar-agregar-empleado":          ("asistencias.editar",),
    "/auditar-guardar-asistencia":        ("asistencias.editar",),
    "/auditar-busqueda-fecha":            ("asistencias.ver", "reportes_asistencia.ver"),
    "/asistencia/periodo":                ("asistencias.ver", "asistencias.periodo_admin"),  # POST exige periodo_admin abajo
    "/asistencia/periodos-mes":           ("asistencias.ver", "asistencias.periodo_admin"),

    # Control de asistencia móvil / quiosco (web)
    "/api/asistencia/catalogo":              ("asistencia_control.ver", "asistencia_control.gestionar"),
    "/api/asistencia/dia":                   ("asistencia_control.ver", "asistencia_control.gestionar"),
    "/api/asistencia/pendientes":            ("asistencia_control.ver", "asistencia_control.gestionar"),
    "/api/asistencia/deudas":                ("asistencia_control.ver", "asistencia_control.gestionar"),
    "/api/asistencia/permisos":              ("asistencia_control.ver", "asistencia_control.gestionar"),
    "/api/asistencia/pines":                 ("asistencia_control.ver", "asistencia_control.gestionar"),
    "/api/asistencia/kioscos":               ("asistencia_control.ver", "asistencia_control.gestionar"),
    "/api/asistencia/saldar_deuda":          ("asistencia_control.gestionar",),
    "/api/asistencia/ratificar_sobretiempo": ("asistencia_control.gestionar",),
    "/api/asistencia/marcar_por_tercero":    ("asistencia_control.gestionar",),
    "/api/asistencia/anular_marcacion":      ("asistencia_control.gestionar",),
    "/api/asistencia/resolver_permiso":      ("asistencia_control.gestionar",),
    "/api/asistencia/confirmar_dia":         ("asistencia_control.gestionar",),
    "/api/asistencia/guardar_gastos":        ("asistencia_control.gestionar",),
    "/api/asistencia/pin":                   ("asistencia_control.gestionar",),
    "/api/asistencia/kiosco":                ("asistencia_control.gestionar",),

    # Reportes de asistencia / boletas
    "/api/getAsistencia":                 ("reportes_asistencia.ver",),
    "/api/getAsistenciaCompleta":         ("reportes_asistencia.ver",),
    "/api/getConsolidado":                ("reportes_asistencia.ver",),
    "/api/getAsistenciaConsolidada":      ("reportes_asistencia.ver",),
    "/generar_boletas":                   ("reportes_asistencia.ver",),
    "/api/reportes/asistencia":           ("reportes_asistencia.ver",),
    "/api/reportes/gastos_incidencias":   ("reportes_asistencia.ver",),
    "/api/exportar/excel":                ("reportes_asistencia.ver",),
    "/api/exportar/pdf":                  ("reportes_asistencia.ver",),

    # Empleados / RRHH
    "/api/empleados/listar":              ("empleados.ver", "empleados.gestionar"),
    "/api/empleados/registrar_todo":      ("empleados.gestionar",),
    "/api/empleados/select":              ("empleados.ver", "empleados.gestionar", "almacen.ver", "almacen.gestionar", "equipos_moviles.ver", "equipos_moviles.gestionar", "asistencias.ver", "reportes_asistencia.ver", "seguridad.gestionar"),

    # Consulta interna de fotografías (usada por Revalidación, Mapa, Gerencia y Rutas; Fotoconsulta oculta)
    "/buscar":                            ("revalidacion.ver", "revalidacion.gestionar", "mapa.ver", "produccion.ver", "produccion.gestionar", "rutas.ver"),
    "/buscar-multiples-coincidencias-v1": ("revalidacion.ver", "revalidacion.gestionar", "mapa.ver", "produccion.ver", "produccion.gestionar", "rutas.ver"),
    "/buscar-multiples-coincidencias":    ("revalidacion.ver", "revalidacion.gestionar", "mapa.ver", "produccion.ver", "produccion.gestionar", "rutas.ver"),

    # Documentos / Fichas
    "/procesar-levantamiento":            ("documentos.ver",),
    "/subir-excel":                       ("documentos.ver",),
    "/generar-fichas":                    ("documentos.ver",),
    "/descargar-zip":                     ("documentos.ver",),

    # Mapa
    "/procesar-coordenadas":              ("mapa.ver",),
    "/descargar-coordenadas-zip":         ("mapa.ver",),

    # Renombrado
    "/renombrar":                         ("renombrado.ver",),

    # DBF
    "/previsualizar-dbf":                 ("dbf.ver",),
    "/descargar-dbf":                     ("dbf.ver",),
    "/api/persuasivas/previsualizar":     ("dbf.ver",),
    "/api/persuasivas/descargar":         ("dbf.ver",),
    "/api/cierres/previsualizar":         ("dbf.ver",),
    "/api/cierres/descargar":             ("dbf.ver",),

    # Recibos
    "/generar_cartas_pdf":                ("recibos.ver",),
    "/procesar_asignacion":               ("recibos.ver",),
    "/descargar_transformado":            ("recibos.ver",),

    # Almacén
    "/almacen/api/unidades":              ("almacen.ver", "almacen.gestionar"),  # POST exige gestionar abajo
    "/almacen/api/listar-datos":          ("almacen.ver", "almacen.gestionar"),
    "/almacen/api/historico-kardex":      ("almacen.ver", "almacen.gestionar"),
    "/almacen/api/exportar-excel-kardex":     ("almacen.ver", "almacen.gestionar"),
    "/almacen/api/exportar-excel-inventario": ("almacen.ver", "almacen.gestionar"),
    "/almacen/api/bitacora":              ("almacen.ver", "almacen.gestionar", "seguridad.gestionar"),
    "/almacen/crear-proveedor":           ("almacen.gestionar",),
    "/almacen/editar-proveedor":          ("almacen.gestionar",),
    "/almacen/reactivar-proveedor":       ("almacen.gestionar",),
    "/almacen/crear-categoria":           ("almacen.gestionar",),
    "/almacen/crear-producto":            ("almacen.gestionar",),
    "/almacen/editar-producto":           ("almacen.gestionar",),
    "/almacen/guardar-inventario":        ("almacen.gestionar",),
    "/almacen/guardar-conteo-fisico":     ("almacen.gestionar",),
    "/almacen/guardar-entrada-lote":      ("almacen.gestionar",),
    "/almacen/guardar-salida-lote":       ("almacen.gestionar",),
    "/almacen/editar-movimiento":         ("almacen.gestionar",),
    "/almacen/eliminar-proveedor":        ("almacen.eliminar",),
    "/almacen/eliminar-producto":         ("almacen.eliminar",),
    "/almacen/eliminar-movimiento":       ("almacen.eliminar",),

    # Revalidación
    "/subir_matriz_csv":                  ("revalidacion.gestionar",),
    "/obtener_operarios_matriz":          ("revalidacion.ver", "revalidacion.gestionar"),
    "/obtener_lecturas":                  ("revalidacion.ver", "revalidacion.gestionar"),
    "/api/operarios_por_fecha":           ("revalidacion.ver", "revalidacion.gestionar"),
    "/api/matriz_revision":               ("revalidacion.ver", "revalidacion.gestionar"),
    "/api/cambiar_estado_revision":       ("revalidacion.gestionar",),
    "/api/avance_validacion":             ("revalidacion.ver", "revalidacion.gestionar"),
    "/api/reportes/previsualizar":        ("revalidacion.ver", "revalidacion.gestionar"),
    "/api/reportes/descargar":            ("revalidacion.ver", "revalidacion.gestionar"),
    "/api/matriz/reenlazar-operadores":   ("revalidacion.gestionar", "produccion.gestionar"),
    "/api/matriz/operadores_sin_enlazar": ("revalidacion.ver", "revalidacion.gestionar", "produccion.ver"),
    "/api/matriz/confirmar_operadores":   ("revalidacion.gestionar", "produccion.gestionar"),

    # Gestión de Cartas
    "/api/cartas/analizar-pdf":           ("cartas.gestionar",),
    "/api/cartas/registrar":              ("cartas.gestionar",),
    "/api/cartas/listar":                 ("cartas.ver", "cartas.gestionar"),
    "/api/cartas/todas-basico":           ("cartas.ver", "cartas.gestionar"),

    # Producción / Gerencia
    "/cargar_produccion_csv":             ("produccion.gestionar",),
    "/cargar_digitacion_catastro":        ("produccion.gestionar",),
    "/api/obtener_areas":                 ("produccion.ver", "produccion.gestionar", "asistencias.ver"),
    "/api/matriz_digitacion":             ("produccion.ver", "produccion.gestionar"),
    "/api/detalle_digitacion":            ("produccion.ver", "produccion.gestionar"),
    "/api/analistas_sin_enlazar":         ("produccion.ver", "produccion.gestionar"),
    "/api/filtros_digitacion":            ("produccion.ver", "produccion.gestionar"),
    "/api/generar_matriz":                ("produccion.ver", "produccion.gestionar"),
    "/api/obtener_filtros_produccion":    ("produccion.ver", "produccion.gestionar"),
    "/api/obtener_detalle_rango_operario":("produccion.ver", "produccion.gestionar"),
    "/api/empleados_por_area":            ("produccion.ver", "produccion.gestionar"),
    "/api/empleados_externos":            ("produccion.ver", "produccion.gestionar"),
    "/api/guardar_cargas":                ("produccion.gestionar", "produccion.ver"),

    # Rutas y Cargas
    "/api/generar_rutas":                 ("rutas.ver",),
    "/api/generar_rutas_masivas":         ("rutas.ver",),
    "/api/recalcular_cargas":             ("rutas.ver",),
    "/api/exportar_ruta_excel":           ("rutas.ver",),
    "/api/exportar_rutas_masivas":        ("rutas.ver",),
    "/api/exportar_coordenadas_catastro": ("rutas.ver",),
    "/api/rutas/consulta_suministro":     ("rutas.ver",),
    "/api/rutas/foto":                    ("rutas.ver",),
    "/api/rutas/gis_sedalib":             ("rutas.ver",),
    "/api/rutas/coordenada_manual":       ("rutas.editar",),
    "/api/rutas_desde_excel":             ("rutas.ver",),
    "/api/recalcular_cargas_excel":       ("rutas.ver",),

    # Monitoreo GPS
    "/api/monitoreo/en_vivo":             ("monitoreo.ver", "monitoreo.gestionar"),
    "/api/monitoreo/recorrido":           ("monitoreo.ver", "monitoreo.gestionar"),
    "/api/monitoreo/alerta":              ("monitoreo.gestionar",),
    "/api/monitoreo/desvincular":         ("monitoreo.gestionar",),

    # Equipos Móviles y Activos TI
    "/api/equipos_moviles/resumen":                ("equipos_moviles.ver", "equipos_moviles.gestionar", "equipos_moviles.descuentos"),
    "/api/equipos_moviles/exportar_excel":         ("equipos_moviles.ver", "equipos_moviles.gestionar", "equipos_moviles.descuentos"),
    "/api/equipos_moviles/importar_excel":         ("equipos_moviles.gestionar",),
    "/api/equipos_moviles/asignaciones/entregar":  ("equipos_moviles.gestionar",),
    "/api/equipos_moviles/documentos/subir":       ("equipos_moviles.gestionar",),

    # Planilla de Pagos y Liquidación de Vacaciones
    "/api/planilla/config":                        ("planilla.ver", "planilla.gestionar", "planilla.cerrar"),
    "/api/planilla/periodos":                      ("planilla.ver", "planilla.gestionar", "planilla.cerrar"),
    "/api/planilla/generar":                       ("planilla.gestionar", "planilla.cerrar"),
    "/api/planilla/historial_variable":            ("planilla.ver", "planilla.gestionar", "planilla.cerrar"),
}

# Reglas para rutas con parámetros variables (prefijos)
POLITICAS_PREFIJOS = [
    ("/api/seguridad/",                  ("seguridad.gestionar",)),
    ("/api/planilla/",                   ("planilla.ver", "planilla.gestionar", "planilla.cerrar")),
    ("/api/equipos_moviles/por_empleado/", ("equipos_moviles.ver", "equipos_moviles.gestionar", "equipos_moviles.descuentos", "empleados.ver", "empleados.gestionar")),
    ("/api/equipos_moviles/",            ("equipos_moviles.ver", "equipos_moviles.gestionar", "equipos_moviles.descuentos")),
    ("/api/asistencia/selfie/",          ("asistencia_control.ver", "asistencia_control.gestionar")),
    ("/api/empleados/actualizar/",       ("empleados.gestionar",)),
    ("/api/empleados/",                  ("empleados.ver", "empleados.gestionar")),
    ("/api/fotocheck/",                  ("empleados.ver", "empleados.gestionar")),
    ("/uploads/documentos_empleados/",   ("empleados.ver", "empleados.gestionar")),
    ("/empleado/cesar/",                 ("empleados.gestionar",)),
    ("/api/documentos/",                 ("empleados.gestionar",)),
    ("/almacen/siguiente-codigo/",       ("almacen.ver", "almacen.gestionar")),
    ("/almacen/",                        ("almacen.ver", "almacen.gestionar")),
    ("/api/cartas/eliminar/",            ("cartas.eliminar",)),
    ("/api/cartas/actualizar/",          ("cartas.gestionar",)),
    ("/api/cartas/",                     ("cartas.ver", "cartas.gestionar")),
    ("/api/revalidacion_ia/",            ("revalidacion.ver", "revalidacion.gestionar")),
    ("/imagen/",                         ("revalidacion.ver", "revalidacion.gestionar", "mapa.ver", "produccion.ver", "produccion.gestionar", "rutas.ver")),
    ("/ver-pdf-generado/",               ("mapa.ver", "documentos.ver")),
]

# Mapeo sufijo URL de las 36 rutas dinámicas de asistencias -> clave de área
_SUFIJO_AREA_ASIST = {
    "":                "recaudacion",
    "-lectura":        "lecturas",
    "-distribucion":   "distribucion",
    "-inspecciones":   "inspecciones",
    "-catastro":       "catastro",
    "-persuasivas":    "persuasivas",
    "-medidores":      "medidores",
    "-norte":          "norte",
    "-administrativo": "administrativo_1",
}

_RE_RUTA_ASIST = re.compile(
    r"^/(filtrar-empleados|cargar-asistencia|guardar-asistencia-detalle|eliminar-asistencia)(-[a-z]+)?$"
)


# =============================================================================
# 3. SNAPSHOT DE MIGRACIÓN INICIAL (solo se usa UNA vez al crear seg_usuario_acceso
#    para que ningún usuario actual pierda acceso al activar el nuevo sistema)
# =============================================================================

_LEGACY_BLACKLIST = {
    "asistencias.ver": {"administrativo_medicion", "borbegoso", "digitacion_catastro", "administrativo_izquierdo", "administrativo_mario", "administrativo_ana", "administrativo_susan", "administrativo_nancy", "administrativo_angel", "validacion_lecturas", "catastro", "administrativo_luis", "administrativo_xiomara", "prueba", "kcabos", "tfernandez", "osilva", "ddelgado"},
    "reportes_asistencia.ver": {"administrativo_medicion", "borbegoso", "administrativo_elias", "administrativo_luis", "digitacion_catastro", "administrativo_izquierdo", "administrativo_mario", "administrativo_ana", "administrativo_susan", "administrativo_angel", "administrativo_nancy", "validacion_lecturas", "catastro", "administrativo_xiomara", "prueba", "kcabos", "tfernandez", "osilva", "ddelgado"},
    "empleados.ver": {"administrativo_medicion", "borbegoso", "administrativo_elias", "administrativo_luis", "digitacion_catastro", "administrativo_izquierdo", "administrativo_mario", "administrativo_ana", "administrativo_susan", "validacion_lecturas", "administrativo_nancy", "catastro", "sup_catastro", "sup_inspecciones", "sup_recaudacion", "sup_distribucion", "sup_medicion", "sup_persuasivas", "sup_norte", "sup_lecturas", "administrativo_angel", "administrativo_xiomara", "sup_recaudacion_2", "prueba", "kcabos", "tfernandez", "osilva", "ddelgado"},
    "mapa.ver": {"administrativo_medicion", "borbegoso", "digitacion_catastro", "administrativo_angel", "catastro", "validacion_lecturas", "administrativo_nancy", "administrativo_xiomara", "sup_recaudacion_2", "prueba", "kcabos", "tfernandez", "osilva", "ddelgado"},
    "documentos.ver": {"administrativo_medicion", "sup_inspecciones", "sup_recaudacion", "sup_medicion", "sup_lecturas", "sup_norte", "administrativo_yta", "digitacion_catastro", "administrativo_nancy", "administrativo_angel", "administrativo_luis", "catastro", "validacion_lecturas", "administrativo_susan", "administrativo_xiomara", "sup_recaudacion_2", "prueba", "kcabos", "tfernandez", "osilva", "ddelgado"},
    "renombrado.ver": {"sup_catastro", "administrativo_luis", "sup_inspecciones", "sup_recaudacion", "sup_distribucion", "sup_medicion", "sup_persuasivas", "sup_norte", "administrativo_yta", "sup_lecturas", "administrativo_elias", "digitacion_catastro", "administrativo_susan", "administrativo_angel", "sup_recaudacion_2", "prueba", "kcabos", "tfernandez", "osilva", "ddelgado"},
    "dbf.ver": {"administrativo_medicion", "sup_catastro", "administrativo_luis", "sup_recaudacion", "sup_distribucion", "sup_medicion", "sup_norte", "administrativo_yta", "sup_lecturas", "administrativo_elias", "digitacion_catastro", "administrativo_izquierdo", "administrativo_mario", "administrativo_ana", "administrativo_susan", "administrativo_xiomara", "sup_recaudacion_2", "prueba", "kcabos", "tfernandez", "osilva", "ddelgado"},
    "recibos.ver": {"administrativo_medicion", "sup_catastro", "borbegoso", "administrativo_luis", "sup_recaudacion", "sup_medicion", "sup_norte", "administrativo_yta", "sup_lecturas", "administrativo_elias", "digitacion_catastro", "administrativo_mario", "administrativo_ana", "administrativo_nancy", "administrativo_susan", "administrativo_xiomara", "administrativo_izquierdo", "sup_recaudacion_2", "prueba", "kcabos", "tfernandez", "osilva", "ddelgado"},
    "almacen.ver": {"sup_catastro", "sup_inspecciones", "sup_lecturas", "sup_recaudacion", "sup_distribucion", "sup_persuasivas", "sup_norte", "administrativo_yta", "administrativo_izquierdo", "digitacion_catastro", "administrativo_luis", "administrativo_ana", "sup_medicion", "administrativo_nancy", "administrativo_susan", "validacion_lecturas", "admin", "catastro", "administrativo_angel", "osilva", "ddelgado", "borbegoso"},
    "revalidacion.ver": {"sup_catastro", "sup_inspecciones", "sup_recaudacion", "sup_distribucion", "sup_persuasivas", "administrativo_yta", "administrativo_izquierdo", "digitacion_catastro", "administrativo_luis", "administrativo_ana", "sup_medicion", "administrativo_nancy", "validacion_lecturas", "admin", "catastro", "administrativo_angel", "kcabos", "tfernandez", "osilva", "ddelgado", "borbegoso"},
    "produccion.ver": {"sup_catastro", "sup_inspecciones", "sup_lecturas", "sup_recaudacion", "sup_distribucion", "sup_persuasivas", "sup_norte", "administrativo_yta", "administrativo_izquierdo", "digitacion_catastro", "administrativo_luis", "administrativo_ana", "sup_medicion", "administrativo_nancy", "validacion_lecturas", "admin", "catastro", "administrativo_angel", "kcabos", "tfernandez", "osilva", "ddelgado", "borbegoso"},
    "cartas.ver": {"sup_catastro", "sup_inspecciones", "sup_lecturas", "sup_recaudacion", "sup_distribucion", "sup_persuasivas", "sup_norte", "administrativo_izquierdo", "digitacion_catastro", "administrativo_luis", "administrativo_ana", "sup_medicion", "administrativo_nancy", "validacion_lecturas", "admin", "catastro", "administrativo_angel", "kcabos", "tfernandez", "borbegoso"},
    "rutas.ver": {"administrativo_yta", "admin", "catastro", "administrativo_angel", "kcabos", "tfernandez", "osilva", "ddelgado"},
}

_LEGACY_AREAS = {
    "sup_catastro":        ["catastro"],
    "sup_lecturas":        ["lecturas"],
    "sup_inspecciones":    ["inspecciones"],
    "sup_recaudacion":     ["recaudacion"],
    "sup_recaudacion_2":   ["recaudacion"],
    "sup_distribucion":    ["distribucion"],
    "sup_medicion":        ["medidores"],
    "sup_persuasivas":     ["persuasivas"],
    "administrativo_luis": ["persuasivas"],
    "sup_norte":           ["norte"],
    "sup_admin":           ["administrativo_1"],
}

_ROLES_SEMILLA = [
    {
        "codigo": "SUPERADMIN",
        "nombre": "Super Administrador",
        "descripcion": "Control total del sistema, todos los módulos, todas las áreas y gestión de roles y permisos.",
        "color": "#7c3aed",
        "es_superadmin": True,
        "es_sistema": True,
        "permisos": sorted(TODOS_PERMISOS),
    },
    {
        "codigo": "ADMINISTRADOR",
        "nombre": "Administrador General",
        "descripcion": "Acceso operativo completo a los módulos de negocio y gestión de personal.",
        "color": "#2563eb",
        "es_superadmin": False,
        "es_sistema": True,
        "permisos": sorted(TODOS_PERMISOS - {"seguridad.gestionar"}),
    },
    {
        "codigo": "RRHH",
        "nombre": "Recursos Humanos",
        "descripcion": "Asistencias de todas las áreas, control de periodos 26–25, marcaciones, reportes y gestión de empleados.",
        "color": "#0891b2",
        "es_superadmin": False,
        "es_sistema": False,
        "permisos": [
            "asistencias.ver", "asistencias.editar", "asistencias.periodo_admin",
            "asistencia_control.ver", "asistencia_control.gestionar",
            "reportes_asistencia.ver",
            "empleados.ver", "empleados.gestionar",
            "planilla.ver", "planilla.gestionar", "planilla.cerrar",
            "equipos_moviles.ver", "equipos_moviles.descuentos",
            "cartas.ver", "cartas.gestionar",
        ],
    },
    {
        "codigo": "SUPERVISOR_AREA",
        "nombre": "Supervisor de Área",
        "descripcion": "Asistencias de su área, reportes, control de asistencia, mapa, rutas y monitoreo de operarios.",
        "color": "#059669",
        "es_superadmin": False,
        "es_sistema": False,
        "permisos": [
            "asistencias.ver", "asistencias.editar",
            "asistencia_control.ver", "asistencia_control.gestionar",
            "reportes_asistencia.ver",
            "mapa.ver",
            "rutas.ver", "rutas.editar",
            "monitoreo.ver", "monitoreo.gestionar",
        ],
    },
    {
        "codigo": "ALMACEN",
        "nombre": "Almacén e Inventario",
        "descripcion": "Operación completa de almacén, equipos móviles, entradas, salidas, conteos, proveedores y kardex.",
        "color": "#d97706",
        "es_superadmin": False,
        "es_sistema": False,
        "permisos": [
            "almacen.ver", "almacen.gestionar", "almacen.eliminar",
            "equipos_moviles.ver", "equipos_moviles.gestionar",
        ],
    },
    {
        "codigo": "ANALISTA",
        "nombre": "Analista / Administrativo",
        "descripcion": "Rol base configurable con acceso a los módulos asignados según necesidad.",
        "color": "#475569",
        "es_superadmin": False,
        "es_sistema": False,
        "permisos": [],
    },
    {
        "codigo": "OPERARIO",
        "nombre": "Operario de Campo (Solo App)",
        "descripcion": "Cuenta exclusiva para la aplicación móvil. Sin acceso al panel web.",
        "color": "#64748b",
        "es_superadmin": False,
        "es_sistema": True,
        "permisos": [],
    },
]


# =============================================================================
# 4. REGISTRO EN LA APP FLASK
# =============================================================================

def registrar_seguridad(app, db, Usuario, Empleado, AuditoriaAcceso=None, registrar_evento=None):
    from flask_bcrypt import generate_password_hash
    from sqlalchemy import inspect as sa_inspect

    # ------------------------------------------------------------------ modelos
    class SegRol(db.Model):
        __tablename__ = "seg_rol"
        id_rol = db.Column(db.Integer, primary_key=True, autoincrement=True)
        codigo = db.Column(db.String(50), unique=True, nullable=False)
        nombre = db.Column(db.String(100), nullable=False)
        descripcion = db.Column(db.String(255), nullable=True)
        color = db.Column(db.String(20), nullable=False, default="#2563eb")
        es_superadmin = db.Column(db.Boolean, nullable=False, default=False)
        es_sistema = db.Column(db.Boolean, nullable=False, default=False)
        activo = db.Column(db.Boolean, nullable=False, default=True)
        creado_el = db.Column(db.DateTime, nullable=True)
        actualizado_el = db.Column(db.DateTime, nullable=True)

    class SegRolPermiso(db.Model):
        __tablename__ = "seg_rol_permiso"
        __table_args__ = (
            db.UniqueConstraint("id_rol", "permiso", name="uq_seg_rol_permiso"),
            db.Index("ix_seg_rp_rol", "id_rol"),
        )
        id = db.Column(db.Integer, primary_key=True, autoincrement=True)
        id_rol = db.Column(db.Integer, nullable=False)
        permiso = db.Column(db.String(80), nullable=False)

    class SegUsuarioAcceso(db.Model):
        __tablename__ = "seg_usuario_acceso"
        __table_args__ = (db.Index("ix_seg_ua_rol", "id_rol"),)
        id_usuario = db.Column(db.Integer, primary_key=True)
        id_rol = db.Column(db.Integer, nullable=True)
        activo = db.Column(db.Boolean, nullable=False, default=True)
        permite_web = db.Column(db.Boolean, nullable=False, default=True)
        todas_areas = db.Column(db.Boolean, nullable=False, default=False)
        areas = db.Column(db.String(500), nullable=True)
        solo_cargas = db.Column(db.Boolean, nullable=False, default=False)
        actualizado_por = db.Column(db.String(100), nullable=True)
        actualizado_el = db.Column(db.DateTime, nullable=True)

    class SegUsuarioPermiso(db.Model):
        __tablename__ = "seg_usuario_permiso"
        __table_args__ = (
            db.UniqueConstraint("id_usuario", "permiso", name="uq_seg_usr_permiso"),
            db.Index("ix_seg_up_usuario", "id_usuario"),
        )
        id = db.Column(db.Integer, primary_key=True, autoincrement=True)
        id_usuario = db.Column(db.Integer, nullable=False)
        permiso = db.Column(db.String(80), nullable=False)
        efecto = db.Column(db.String(10), nullable=False, default="ALLOW")

    estado_init = {"listo": False}

    # -------------------------------------------------------- inicialización BD
    def asegurar_tablas():
        if estado_init["listo"]:
            return True
        try:
            insp = sa_inspect(db.engine)
            existentes = set(insp.get_table_names())
            tablas = [SegRol.__table__, SegRolPermiso.__table__,
                      SegUsuarioAcceso.__table__, SegUsuarioPermiso.__table__]
            faltan = [t for t in tablas if t.name not in existentes]
            if faltan:
                db.metadata.create_all(db.engine, tables=faltan)
            sembrar_inicial()
            estado_init["listo"] = True
            return True
        except Exception:
            db.session.rollback()
            log.error("[SEGURIDAD] Error preparando tablas RBAC:\n%s", traceback.format_exc())
            return False

    def _permisos_heredados_legacy(u):
        """Calcula los permisos equivalentes que tenía un usuario antes del RBAC."""
        uname = str(getattr(u, "user", "") or "").strip()
        uname_l = uname.lower()
        rol_u = str(getattr(u, "rol", "") or "").upper()
        tipo_u = str(getattr(u, "tipousu", "") or "").strip().lower()

        if tipo_u == "operario":
            return "OPERARIO", False, False, [], set()

        if uname_l in ("supervisor1", "admin") or "SUPERADMIN" in rol_u:
            return "SUPERADMIN", True, True, [], set(TODOS_PERMISOS)

        # Permisos según listas negras anteriores en inicio.html
        perms = {"fotoconsulta.ver"}
        for p_cod, bloqueados in _LEGACY_BLACKLIST.items():
            if uname not in bloqueados and uname_l not in {b.lower() for b in bloqueados}:
                perms.add(p_cod)

        # Ampliar a acciones de escritura si tenía acceso al módulo
        if "asistencias.ver" in perms:
            perms.add("asistencias.editar")
        if "empleados.ver" in perms:
            perms.add("empleados.gestionar")
        if "almacen.ver" in perms:
            perms.update({"almacen.gestionar", "almacen.eliminar"})
        if "revalidacion.ver" in perms:
            perms.add("revalidacion.gestionar")
        if "produccion.ver" in perms:
            perms.add("produccion.gestionar")
        if "cartas.ver" in perms:
            perms.update({"cartas.gestionar", "cartas.eliminar"})
        if "rutas.ver" in perms:
            perms.add("rutas.editar")

        # Módulos nuevos (monitoreo y asistencia_control)
        es_sup_pref = uname_l.startswith("sup_")
        if es_sup_pref or any(k in rol_u for k in ("ADMIN", "SUPERV", "JEFE", "GEREN", "COORD")):
            perms.update({"monitoreo.ver", "monitoreo.gestionar"})
        if uname_l in ("supervisor1", "administrativo_yta") or es_sup_pref or any(
            k in rol_u for k in ("ADMIN", "SUPERV", "JEFE", "GEREN", "COORD", "RRHH")
        ):
            perms.update({"asistencia_control.ver", "asistencia_control.gestionar"})

        if uname_l == "administrativo_yta":
            perms.add("asistencias.periodo_admin")
            return "RRHH", True, True, [], perms

        # Áreas
        areas = list(_LEGACY_AREAS.get(uname, []))
        todas_areas = False

        # Rol sugerido
        if es_sup_pref:
            rol_cod = "SUPERVISOR_AREA"
        elif "almacen.ver" in perms and "empleados.ver" not in perms and "asistencias.ver" not in perms:
            rol_cod = "ALMACEN"
        elif "RRHH" in rol_u:
            rol_cod = "RRHH"
            todas_areas = True
        elif "ADMIN" in rol_u:
            rol_cod = "ADMINISTRADOR"
        else:
            rol_cod = "ANALISTA"

        return rol_cod, True, todas_areas, areas, perms

    def sembrar_inicial():
        ahora = _ahora_lima()
        # 1. Roles base (idempotente)
        roles_por_codigo = {r.codigo: r for r in SegRol.query.all()}
        cambios = False
        for item in _ROLES_SEMILLA:
            r = roles_por_codigo.get(item["codigo"])
            if r is None:
                r = SegRol(
                    codigo=item["codigo"],
                    nombre=item["nombre"],
                    descripcion=item["descripcion"],
                    color=item["color"],
                    es_superadmin=item["es_superadmin"],
                    es_sistema=item["es_sistema"],
                    activo=True,
                    creado_el=ahora,
                    actualizado_el=ahora,
                )
                db.session.add(r)
                db.session.flush()
                roles_por_codigo[r.codigo] = r
                for p in item["permisos"]:
                    db.session.add(SegRolPermiso(id_rol=r.id_rol, permiso=p))
                cambios = True

        # 1b. Limpiar permisos obsoletos (de módulos ocultos como fotoconsulta.ver) en tablas existentes
        obsoletos_rp = SegRolPermiso.query.filter(~SegRolPermiso.permiso.in_(TODOS_PERMISOS)).delete(synchronize_session=False)
        obsoletos_up = SegUsuarioPermiso.query.filter(~SegUsuarioPermiso.permiso.in_(TODOS_PERMISOS)).delete(synchronize_session=False)
        if obsoletos_rp or obsoletos_up:
            cambios = True

        # 2. Migrar usuarios existentes que todavía no tienen fila en seg_usuario_acceso
        existentes_ua = {x.id_usuario for x in SegUsuarioAcceso.query.all()}
        # Solo migramos automáticamente en el primer arranque (cuando aún no hay usuarios migrados)
        # o para cuentas raíz (supervisor1/admin) para evitar bloquear el sistema.
        es_primer_arranque = len(existentes_ua) == 0

        if es_primer_arranque:
            perms_por_rol = {}
            for r in roles_por_codigo.values():
                perms_por_rol[r.id_rol] = {
                    rp.permiso for rp in SegRolPermiso.query.filter_by(id_rol=r.id_rol).all()
                }

            for u in Usuario.query.all():
                if u.id_usuario in existentes_ua:
                    continue
                rol_cod, permite_web, todas_areas, areas, perms_objetivo = _permisos_heredados_legacy(u)
                rol_obj = roles_por_codigo.get(rol_cod) or roles_por_codigo.get("ANALISTA")
                es_sup_solo_cargas = str(u.user or "").strip().lower() in (
                    "sup_catastro", "sup_distribucion", "sup_inspecciones",
                    "sup_lecturas", "sup_medicion", "sup_norte",
                )
                ua = SegUsuarioAcceso(
                    id_usuario=u.id_usuario,
                    id_rol=rol_obj.id_rol if rol_obj else None,
                    activo=True,
                    permite_web=permite_web,
                    todas_areas=todas_areas,
                    areas=",".join(areas) if areas else None,
                    solo_cargas=es_sup_solo_cargas,
                    actualizado_por="migracion_inicial",
                    actualizado_el=ahora,
                )
                db.session.add(ua)

                # Guardar solo las diferencias respecto al rol base (para mantener la UI limpia)
                if rol_obj and not rol_obj.es_superadmin:
                    base = perms_por_rol.get(rol_obj.id_rol, set())
                    extras = perms_objetivo - base
                    quitados = base - perms_objetivo
                    for p in sorted(extras):
                        if p in TODOS_PERMISOS:
                            db.session.add(SegUsuarioPermiso(id_usuario=u.id_usuario, permiso=p, efecto="ALLOW"))
                    for p in sorted(quitados):
                        if p in TODOS_PERMISOS:
                            db.session.add(SegUsuarioPermiso(id_usuario=u.id_usuario, permiso=p, efecto="DENY"))
                cambios = True

        if cambios:
            db.session.commit()
            log.info("[SEGURIDAD] Tablas RBAC inicializadas y usuarios migrados.")

    # -------------------------------------------------------- auditoría interna
    def auditar(evento, modulo_txt, user_id=None, user_name=None):
        try:
            uid = user_id if user_id is not None else session.get("user_id") or 0
            uname = user_name or session.get("user_name") or "anonimo"
            if registrar_evento is not None:
                registrar_evento(uid, uname, evento, modulo=modulo_txt[:100])
            elif AuditoriaAcceso is not None:
                db.session.add(AuditoriaAcceso(
                    id_usuario_a=uid, usuario=str(uname)[:50],
                    evento=str(evento)[:50], modulo=str(modulo_txt)[:100],
                    timestamp=_ahora_lima(),
                ))
                db.session.commit()
        except Exception:
            db.session.rollback()

    # --------------------------------------------------- cálculo de perfil RBAC
    def _construir_perfil(u):
        if u is None:
            return None
        asegurar_tablas()

        ua = SegUsuarioAcceso.query.get(u.id_usuario)
        rol_obj = None
        if ua is not None:
            if ua.id_rol:
                rol_obj = SegRol.query.get(ua.id_rol)
            activo = bool(ua.activo)
            permite_web = bool(ua.permite_web)
            todas_areas = bool(ua.todas_areas)
            solo_cargas = bool(ua.solo_cargas)
            areas_set = {
                x.strip() for x in str(ua.areas or "").split(",")
                if x.strip() in AREAS_POR_CLAVE
            }
        else:
            # Usuario creado directo en BD fuera del módulo -> política FAIL-CLOSED
            # Solo hereda si su columna usuario.rol coincide con un seg_rol.codigo exacto.
            cod = str(getattr(u, "rol", "") or "").strip().upper()
            rol_obj = SegRol.query.filter_by(codigo=cod, activo=True).first() if cod else None
            es_operario = str(getattr(u, "tipousu", "") or "").strip().lower() == "operario"
            activo = True
            permite_web = not es_operario
            todas_areas = bool(rol_obj and rol_obj.es_superadmin)
            solo_cargas = False
            areas_set = set()

        es_superadmin = bool(activo and rol_obj and rol_obj.activo and rol_obj.es_superadmin)

        if not activo:
            permisos = set()
            areas_set = set()
            todas_areas = False
        elif es_superadmin:
            permisos = set(TODOS_PERMISOS)
            todas_areas = True
            areas_set = set(AREAS_POR_CLAVE.keys())
        else:
            permisos = set()
            if rol_obj and rol_obj.activo:
                permisos = {
                    rp.permiso for rp in SegRolPermiso.query.filter_by(id_rol=rol_obj.id_rol).all()
                    if rp.permiso in TODOS_PERMISOS
                }
            # Aplicar excepciones por usuario (ALLOW / DENY)
            for up in SegUsuarioPermiso.query.filter_by(id_usuario=u.id_usuario).all():
                if up.permiso not in TODOS_PERMISOS:
                    continue
                if up.efecto == "ALLOW":
                    permisos.add(up.permiso)
                elif up.efecto == "DENY":
                    permisos.discard(up.permiso)

        if todas_areas and activo:
            areas_set = set(AREAS_POR_CLAVE.keys())

        areas_bd = []
        for a in AREAS_CATALOGO:
            if a["clave"] in areas_set:
                for bd_nom in a["areas_bd"]:
                    if bd_nom not in areas_bd:
                        areas_bd.append(bd_nom)

        # Secciones HTML permitidas (basta tener cualquiera de los permisos del módulo)
        secciones = set()
        for sec, req_p in SECCION_A_PERMISO.items():
            req_tuple = (req_p,) if isinstance(req_p, str) else req_p
            if any(rp in permisos for rp in req_tuple):
                if sec in AREAS_POR_CLAVE and sec not in areas_set:
                    continue
                secciones.add(sec)

        emp = getattr(u, "empleado", None)
        nombre = ""
        if emp is not None:
            nombre = getattr(emp, "nombre_completo", None) or ("%s %s" % (emp.apellidos or "", emp.nombres or "")).strip()
        if not nombre:
            nombre = u.user or ("Usuario %s" % u.id_usuario)

        return {
            "id_usuario": u.id_usuario,
            "user": u.user,
            "nombre": nombre,
            "id_empleado": u.id_empleado,
            "tipousu": u.tipousu or "",
            "rol_id": rol_obj.id_rol if rol_obj else None,
            "rol_codigo": rol_obj.codigo if rol_obj else (u.rol or "SIN_ROL"),
            "rol_nombre": rol_obj.nombre if rol_obj else (u.rol or "Sin rol asignado"),
            "rol_color": rol_obj.color if rol_obj else "#64748b",
            "es_superadmin": es_superadmin,
            "activo": activo,
            "permite_web": permite_web,
            "solo_cargas": solo_cargas,
            "todas_areas": todas_areas,
            "areas": areas_set,
            "areas_bd": areas_bd,
            "permisos": permisos,
            "secciones": secciones,
        }

    def perfil_actual(forzar=False):
        if not forzar and "seg_perfil" in g:
            return g.seg_perfil
        uid = session.get("user_id")
        if not uid:
            g.seg_perfil = None
            return None
        try:
            u = Usuario.query.get(int(uid))
        except Exception:
            db.session.rollback()
            u = None
        p = _construir_perfil(u) if u else None
        g.seg_perfil = p
        return p

    def perfil_de_usuario(u):
        if u is None:
            return None
        actual = perfil_actual()
        if actual and actual["id_usuario"] == u.id_usuario:
            return actual
        return _construir_perfil(u)

    def tiene_permiso(permisos_req, usuario=None):
        p = perfil_de_usuario(usuario) if usuario is not None else perfil_actual()
        if not p or not p["activo"] or not p["permite_web"]:
            return False
        if p["es_superadmin"]:
            return True
        if isinstance(permisos_req, str):
            return permisos_req in p["permisos"]
        return any(code in p["permisos"] for code in permisos_req)

    def tiene_area(clave_area, usuario=None):
        p = perfil_de_usuario(usuario) if usuario is not None else perfil_actual()
        if not p or not p["activo"] or not p["permite_web"]:
            return False
        if p["es_superadmin"] or p["todas_areas"]:
            return True
        return str(clave_area or "").strip().lower() in p["areas"]

    def areas_bd_de(usuario_o_nombre):
        """Compatibilidad con generar_alertas_asistencia y otros helpers."""
        u = usuario_o_nombre
        if isinstance(usuario_o_nombre, str):
            u = Usuario.query.filter_by(user=usuario_o_nombre).first()
        p = perfil_de_usuario(u) if u is not None else None
        if not p or not p["activo"]:
            return []
        return list(p["areas_bd"])

    def acceso_web_valido(u):
        p = perfil_de_usuario(u)
        if not p:
            return False, "Usuario no válido."
        if not p["activo"]:
            return False, "Tu cuenta está desactivada. Contacta al administrador."
        if not p["permite_web"]:
            return False, "Acceso denegado: tu cuenta solo está habilitada para la App Móvil."
        return True, None

    # ------------------------------------------------------------- decoradores
    def requiere_permiso(*permisos_req):
        def decorador(f):
            @wraps(f)
            def wrapper(*args, **kwargs):
                p = perfil_actual()
                if not p or not p["activo"] or not p["permite_web"]:
                    return jsonify({
                        "success": False,
                        "message": "Sesión expirada. Inicia sesión nuevamente.",
                        "error": "Sesión expirada. Inicia sesión nuevamente.",
                    }), 401
                if not tiene_permiso(permisos_req):
                    auditar("acceso_denegado", f"{request.method} {request.path}")
                    return jsonify({
                        "success": False,
                        "message": "No tienes permiso para realizar esta acción.",
                        "error": "No tienes permiso para realizar esta acción.",
                    }), 403
                return f(*args, **kwargs)
            return wrapper
        return decorador

    # ---------------------------------------------- guardián global de requests
    def _es_peticion_api(path):
        if path.startswith(("/api/", "/almacen/", "/asistencia/", "/filtrar-",
                            "/cargar-", "/guardar-", "/eliminar-", "/verificar-",
                            "/auditar-", "/previsualizar-", "/descargar-",
                            "/procesar", "/subir", "/generar", "/renombrar",
                            "/obtener_", "/buscar", "/upload", "/empleado/")):
            return True
        if request.method != "GET":
            return True
        accept = (request.headers.get("Accept") or "").lower()
        return "application/json" in accept or request.headers.get("X-Requested-With") == "XMLHttpRequest"

    def _permisos_para_ruta(path, method):
        # 1. Rutas dinámicas de asistencia por área
        m = _RE_RUTA_ASIST.match(path)
        if m:
            accion, sufijo = m.group(1), (m.group(2) or "")
            area_clave = _SUFIJO_AREA_ASIST.get(sufijo)
            if accion in ("guardar-asistencia-detalle", "eliminar-asistencia"):
                return ("asistencias.editar",), area_clave
            return ("asistencias.ver", "asistencias.editar"), area_clave

        # 2. Casos especiales por método HTTP
        if path == "/asistencia/periodo" and method == "POST":
            return ("asistencias.periodo_admin",), None
        if path == "/almacen/api/unidades" and method == "POST":
            return ("almacen.gestionar",), None
        if path.startswith("/api/equipos_moviles/"):
            if path.endswith("/aplicar_descuento"):
                return ("equipos_moviles.descuentos",), None
            if method in ("POST", "PUT", "DELETE"):
                return ("equipos_moviles.gestionar",), None

        # 3. Coincidencia exacta
        if path in POLITICAS_EXACTAS:
            return POLITICAS_EXACTAS[path], None

        # 4. Coincidencia por prefijo
        for pref, perms in POLITICAS_PREFIJOS:
            if path.startswith(pref):
                return perms, None

        return None, None

    @app.before_request
    def _guardian_seguridad():
        path = request.path or "/"

        # 1. Whitelist explícita (estáticos, login, app móvil con Bearer, legacy)
        if path in RUTAS_PUBLICAS_EXACTAS:
            return None
        if any(path.startswith(pref) for pref in PREFIJOS_PUBLICOS):
            return None
        if any(path.startswith(pref) for pref in PREFIJOS_MOVIL_LEGACY):
            return None

        # 2. Autenticación web obligatoria para TODA otra ruta
        p = perfil_actual()
        if not p or not p["activo"] or not p["permite_web"]:
            if session.get("user_id"):
                session.clear()
            if _es_peticion_api(path):
                return jsonify({
                    "success": False,
                    "message": "Sesión expirada o sin acceso web. Inicia sesión nuevamente.",
                    "error": "Sesión expirada o sin acceso web. Inicia sesión nuevamente.",
                }), 401
            return redirect(url_for("login"))

        # 3. Rutas que solo requieren sesión válida
        if path in RUTAS_SOLO_SESION:
            return None

        # 3b. Rutas de módulos ocultos globalmente (deshabilitados para todos)
        if path in RUTAS_MODULOS_OCULTOS:
            auditar("acceso_denegado", f"Modulo oculto | {request.method} {path}")
            return jsonify({
                "success": False,
                "message": "Este módulo se encuentra deshabilitado.",
                "error": "Este módulo se encuentra deshabilitado.",
            }), 403

        # 4. Verificación de permisos y área por ruta
        perms_req, area_req = _permisos_para_ruta(path, request.method)

        if perms_req is not None:
            if not tiene_permiso(perms_req):
                auditar("acceso_denegado", f"{request.method} {path}")
                return jsonify({
                    "success": False,
                    "message": "Acceso denegado: no tienes permiso para este módulo o acción.",
                    "error": "Acceso denegado: no tienes permiso para este módulo o acción.",
                }), 403

            if area_req and not tiene_area(area_req):
                auditar("acceso_denegado", f"Area {area_req} | {request.method} {path}")
                return jsonify({
                    "success": False,
                    "message": "Acceso denegado: no tienes permiso sobre esta área.",
                    "error": "Acceso denegado: no tienes permiso sobre esta área.",
                }), 403

            # También validar parámetro ?area= en /verificar-asistencias-mes
            if path == "/verificar-asistencias-mes":
                area_arg = (request.args.get("area") or "").strip().lower()
                if area_arg and area_arg in AREAS_POR_CLAVE and not tiene_area(area_arg):
                    auditar("acceso_denegado", f"Area {area_arg} | {path}")
                    return jsonify({
                        "success": False,
                        "error": "No tienes permiso sobre esta área.",
                    }), 403

        return None

    def _texto_hace(ts):
        if not ts:
            return "Reciente"
        try:
            ahora = _ahora_lima()
            t = ts.replace(tzinfo=None) if getattr(ts, "tzinfo", None) else ts
            diff_s = int((ahora - t).total_seconds())
            if diff_s < 60:
                return "Hace un momento"
            if diff_s < 3600:
                return f"Hace {diff_s // 60} min"
            if t.date() == ahora.date():
                return f"Hoy · {t.strftime('%H:%M')}"
            if t.date() == (ahora.date() - timedelta(days=1)):
                return f"Ayer · {t.strftime('%H:%M')}"
            return t.strftime("%d/%m · %H:%M")
        except Exception:
            return "Reciente"

    _MOD_POR_SECCION = {m["seccion"]: m for m in MODULOS_CATALOGO}

    def modulos_recientes_de(perfil, limite=6):
        if not perfil or not perfil["activo"] or not perfil["permite_web"] or AuditoriaAcceso is None:
            return []
        try:
            filas = (
                AuditoriaAcceso.query
                .filter(
                    AuditoriaAcceso.id_usuario_a == perfil["id_usuario"],
                    AuditoriaAcceso.evento == "acceso_modulo",
                )
                .order_by(AuditoriaAcceso.id.desc())
                .limit(120)
                .all()
            )
        except Exception:
            db.session.rollback()
            return []

        vistos = set()
        salida = []
        for f in filas:
            raw = str(f.modulo or "").strip().split(" (")[0].strip().lower()
            if not raw or raw == "pantalla_inicio":
                continue
            if raw.startswith("asistencias_") or raw in AREAS_POR_CLAVE:
                raw = "asistencias"
            if raw in vistos:
                continue
            mod = _MOD_POR_SECCION.get(raw)
            if mod is None or raw not in perfil["secciones"]:
                continue
            vistos.add(raw)
            salida.append({
                "seccion": mod["seccion"],
                "nombre": mod["nombre"],
                "categoria": mod["categoria"],
                "icono": mod["icono"],
                "hace": _texto_hace(f.timestamp),
            })
            if len(salida) >= limite:
                break
        return salida

    def _catalogo_ui_de(perfil):
        if not perfil or not perfil["activo"] or not perfil["permite_web"]:
            return {}
        return {
            m["seccion"]: {
                "seccion": m["seccion"],
                "nombre": m["nombre"],
                "categoria": m["categoria"],
                "icono": m["icono"],
            }
            for m in MODULOS_CATALOGO
            if m["seccion"] in perfil["secciones"]
        }

    # ----------------------------------------------- variables para Jinja2 HTML
    @app.context_processor
    def _contexto_seguridad():
        try:
            p = perfil_actual()
            if not p or not p["activo"] or not p["permite_web"]:
                return {
                    "puede": lambda *args: False,
                    "tiene_area": lambda a: False,
                    "permisos_usuario": set(),
                    "secciones_permitidas": [],
                    "areas_permitidas": [],
                    "rol_usuario_nombre": "",
                    "rol_usuario_codigo": "",
                    "es_solo_cargas": False,
                    "puede_monitoreo": False,
                    "puede_asistencia": False,
                    "puede_seguridad": False,
                    "modulos_recientes": [],
                    "catalogo_modulos_ui": {},
                }
            # Solo consultar recientes al renderizar /inicio (evita consulta extra en cada API JSON)
            recientes = modulos_recientes_de(p) if request.path == "/inicio" else []
            return {
                "puede": lambda *args: tiene_permiso(args[0] if len(args) == 1 else args),
                "tiene_area": lambda a: tiene_area(a),
                "permisos_usuario": p["permisos"],
                "secciones_permitidas": sorted(p["secciones"]),
                "areas_permitidas": sorted(p["areas"]),
                "rol_usuario_nombre": p["rol_nombre"],
                "rol_usuario_codigo": p["rol_codigo"],
                "es_solo_cargas": p["solo_cargas"],
                "puede_monitoreo": tiene_permiso(("monitoreo.ver", "monitoreo.gestionar")),
                "puede_asistencia": tiene_permiso(("asistencia_control.ver", "asistencia_control.gestionar")),
                "puede_seguridad": tiene_permiso("seguridad.gestionar"),
                "modulos_recientes": recientes,
                "catalogo_modulos_ui": _catalogo_ui_de(p) if request.path == "/inicio" else {},
            }
        except Exception:
            log.error("[SEGURIDAD] Error en context_processor:\n%s", traceback.format_exc())
            return {
                "puede": lambda *args: False,
                "tiene_area": lambda a: False,
                "permisos_usuario": set(),
                "secciones_permitidas": [],
                "areas_permitidas": [],
                "rol_usuario_nombre": "",
                "rol_usuario_codigo": "",
                "es_solo_cargas": False,
                "puede_monitoreo": False,
                "puede_asistencia": False,
                "puede_seguridad": False,
                "modulos_recientes": [],
                "catalogo_modulos_ui": {},
            }

    # =========================================================================
    # 5. API REST DEL MÓDULO "ROLES Y PERMISOS"
    # =========================================================================

    @app.route("/api/seguridad/mi-perfil", methods=["GET"])
    def seg_mi_perfil():
        p = perfil_actual()
        if not p:
            return jsonify({"success": False, "error": "Sesión expirada."}), 401
        return jsonify({
            "success": True,
            "usuario": {
                "id_usuario": p["id_usuario"],
                "user": p["user"],
                "nombre": p["nombre"],
                "rol_codigo": p["rol_codigo"],
                "rol_nombre": p["rol_nombre"],
                "es_superadmin": p["es_superadmin"],
                "solo_cargas": p["solo_cargas"],
                "todas_areas": p["todas_areas"],
                "areas": sorted(p["areas"]),
                "permisos": sorted(p["permisos"]),
                "secciones": sorted(p["secciones"]),
            },
        }), 200

    @app.route("/api/seguridad/recientes", methods=["GET"])
    def seg_recientes():
        p = perfil_actual()
        if not p:
            return jsonify({"success": False, "error": "Sesión expirada."}), 401
        return jsonify({
            "success": True,
            "recientes": modulos_recientes_de(p, limite=6),
        }), 200

    @app.route("/api/seguridad/catalogo", methods=["GET"])
    @requiere_permiso("seguridad.gestionar")
    def seg_catalogo():
        asegurar_tablas()
        return jsonify({
            "success": True,
            "modulos": MODULOS_CATALOGO,
            "areas": AREAS_CATALOGO,
            "total_permisos": len(TODOS_PERMISOS),
        }), 200

    # ------------------------------------------------------------------ ROLES
    @app.route("/api/seguridad/roles", methods=["GET"])
    @requiere_permiso("seguridad.gestionar")
    def seg_listar_roles():
        asegurar_tablas()
        try:
            roles = SegRol.query.order_by(SegRol.es_superadmin.desc(), SegRol.nombre.asc()).all()
            rps = SegRolPermiso.query.all()
            perms_por_rol = {}
            for rp in rps:
                perms_por_rol.setdefault(rp.id_rol, []).append(rp.permiso)

            conteo_usr = {}
            for ua in SegUsuarioAcceso.query.all():
                if ua.id_rol:
                    conteo_usr[ua.id_rol] = conteo_usr.get(ua.id_rol, 0) + 1

            salida = []
            for r in roles:
                p_list = (
                    sorted(TODOS_PERMISOS)
                    if r.es_superadmin
                    else sorted({p for p in perms_por_rol.get(r.id_rol, []) if p in TODOS_PERMISOS})
                )
                salida.append({
                    "id_rol": r.id_rol,
                    "codigo": r.codigo,
                    "nombre": r.nombre,
                    "descripcion": r.descripcion or "",
                    "color": r.color or "#2563eb",
                    "es_superadmin": bool(r.es_superadmin),
                    "es_sistema": bool(r.es_sistema),
                    "activo": bool(r.activo),
                    "permisos": p_list,
                    "total_permisos": len(p_list),
                    "total_usuarios": conteo_usr.get(r.id_rol, 0),
                })
            return jsonify({"success": True, "roles": salida}), 200
        except Exception:
            db.session.rollback()
            log.error("[SEGURIDAD] Error listando roles:\n%s", traceback.format_exc())
            return jsonify({"success": False, "error": "No se pudieron cargar los roles."}), 500

    @app.route("/api/seguridad/roles", methods=["POST"])
    @requiere_permiso("seguridad.gestionar")
    def seg_crear_rol():
        asegurar_tablas()
        try:
            datos = request.get_json(silent=True) or {}
            nombre = str(datos.get("nombre") or "").strip()[:100]
            codigo = re.sub(r"[^A-Z0-9_]", "_", str(datos.get("codigo") or nombre).strip().upper())
            codigo = re.sub(r"_+", "_", codigo).strip("_")[:50]
            descripcion = str(datos.get("descripcion") or "").strip()[:255]
            color = str(datos.get("color") or "#2563eb").strip()[:20]
            if not re.fullmatch(r"#[0-9a-fA-F]{6}", color):
                color = "#2563eb"
            permisos = [p for p in (datos.get("permisos") or []) if p in TODOS_PERMISOS]

            if not nombre or not codigo:
                return jsonify({"success": False, "error": "El nombre del rol es obligatorio."}), 400
            if SegRol.query.filter_by(codigo=codigo).first():
                return jsonify({"success": False, "error": f"Ya existe un rol con código '{codigo}'."}), 409

            ahora = _ahora_lima()
            rol = SegRol(
                codigo=codigo, nombre=nombre, descripcion=descripcion, color=color,
                es_superadmin=False, es_sistema=False, activo=True,
                creado_el=ahora, actualizado_el=ahora,
            )
            db.session.add(rol)
            db.session.flush()
            for p in sorted(set(permisos)):
                db.session.add(SegRolPermiso(id_rol=rol.id_rol, permiso=p))
            db.session.commit()
            auditar("seguridad_cambio", f"Creó rol {codigo} ({len(set(permisos))} permisos)")
            return jsonify({"success": True, "id_rol": rol.id_rol, "mensaje": f"Rol '{nombre}' creado correctamente."}), 201
        except Exception:
            db.session.rollback()
            log.error("[SEGURIDAD] Error creando rol:\n%s", traceback.format_exc())
            return jsonify({"success": False, "error": "No se pudo crear el rol."}), 500

    @app.route("/api/seguridad/roles/<int:id_rol>", methods=["PUT"])
    @requiere_permiso("seguridad.gestionar")
    def seg_editar_rol(id_rol):
        asegurar_tablas()
        try:
            rol = SegRol.query.get(id_rol)
            if rol is None:
                return jsonify({"success": False, "error": "Rol no encontrado."}), 404

            datos = request.get_json(silent=True) or {}
            nombre = str(datos.get("nombre") or rol.nombre).strip()[:100]
            descripcion = str(datos.get("descripcion") if datos.get("descripcion") is not None else (rol.descripcion or "")).strip()[:255]
            color = str(datos.get("color") or rol.color or "#2563eb").strip()[:20]
            if not re.fullmatch(r"#[0-9a-fA-F]{6}", color):
                color = rol.color or "#2563eb"

            if not nombre:
                return jsonify({"success": False, "error": "El nombre del rol es obligatorio."}), 400

            rol.nombre = nombre
            rol.descripcion = descripcion
            rol.color = color
            rol.actualizado_el = _ahora_lima()

            if "activo" in datos and not rol.es_superadmin:
                rol.activo = bool(datos.get("activo"))

            if "permisos" in datos and not rol.es_superadmin:
                nuevos = sorted({p for p in (datos.get("permisos") or []) if p in TODOS_PERMISOS})
                SegRolPermiso.query.filter_by(id_rol=rol.id_rol).delete()
                for p in nuevos:
                    db.session.add(SegRolPermiso(id_rol=rol.id_rol, permiso=p))

            db.session.commit()
            auditar("seguridad_cambio", f"Actualizó rol {rol.codigo}")
            return jsonify({"success": True, "mensaje": f"Rol '{rol.nombre}' actualizado."}), 200
        except Exception:
            db.session.rollback()
            log.error("[SEGURIDAD] Error editando rol:\n%s", traceback.format_exc())
            return jsonify({"success": False, "error": "No se pudo actualizar el rol."}), 500

    @app.route("/api/seguridad/roles/<int:id_rol>", methods=["DELETE"])
    @requiere_permiso("seguridad.gestionar")
    def seg_eliminar_rol(id_rol):
        asegurar_tablas()
        try:
            rol = SegRol.query.get(id_rol)
            if rol is None:
                return jsonify({"success": False, "error": "Rol no encontrado."}), 404
            if rol.es_superadmin or rol.es_sistema:
                return jsonify({"success": False, "error": "Este rol es del sistema y no se puede eliminar."}), 400
            usados = SegUsuarioAcceso.query.filter_by(id_rol=id_rol).count()
            if usados > 0:
                return jsonify({
                    "success": False,
                    "error": f"No se puede eliminar: {usados} usuario(s) todavía tienen asignado este rol. Reasígnalos primero.",
                }), 409
            codigo = rol.codigo
            SegRolPermiso.query.filter_by(id_rol=id_rol).delete()
            db.session.delete(rol)
            db.session.commit()
            auditar("seguridad_cambio", f"Eliminó rol {codigo}")
            return jsonify({"success": True, "mensaje": f"Rol '{codigo}' eliminado."}), 200
        except Exception:
            db.session.rollback()
            log.error("[SEGURIDAD] Error eliminando rol:\n%s", traceback.format_exc())
            return jsonify({"success": False, "error": "No se pudo eliminar el rol."}), 500

    # --------------------------------------------------------------- USUARIOS
    @app.route("/api/seguridad/usuarios", methods=["GET"])
    @requiere_permiso("seguridad.gestionar")
    def seg_listar_usuarios():
        asegurar_tablas()
        try:
            roles_map = {r.id_rol: r for r in SegRol.query.all()}
            rps_map = {}
            for rp in SegRolPermiso.query.all():
                rps_map.setdefault(rp.id_rol, set()).add(rp.permiso)
            ua_map = {ua.id_usuario: ua for ua in SegUsuarioAcceso.query.all()}
            up_map = {}
            for up in SegUsuarioPermiso.query.all():
                up_map.setdefault(up.id_usuario, {})[up.permiso] = up.efecto

            emps = {e.id_empleado: e for e in Empleado.query.all()}
            usuarios = Usuario.query.order_by(Usuario.user.asc()).all()

            lista = []
            for u in usuarios:
                ua = ua_map.get(u.id_usuario)
                emp = emps.get(u.id_empleado) if u.id_empleado else None
                rol = roles_map.get(ua.id_rol) if (ua and ua.id_rol) else None
                activo = bool(ua.activo) if ua else True
                permite_web = bool(ua.permite_web) if ua else (str(u.tipousu or "").lower() != "operario")
                todas_areas = bool(ua.todas_areas) if ua else False
                solo_cargas = bool(ua.solo_cargas) if ua else False
                areas = [x.strip() for x in str(ua.areas or "").split(",") if x.strip() in AREAS_POR_CLAVE] if ua else []
                overrides = {k: v for k, v in up_map.get(u.id_usuario, {}).items() if k in TODOS_PERMISOS}

                es_sa = bool(activo and rol and rol.activo and rol.es_superadmin)
                if not activo:
                    efectivos = set()
                elif es_sa:
                    efectivos = set(TODOS_PERMISOS)
                    todas_areas = True
                else:
                    efectivos = {p for p in rps_map.get(rol.id_rol, set()) if p in TODOS_PERMISOS} if (rol and rol.activo) else set()
                    for perm_c, ef in overrides.items():
                        if perm_c not in TODOS_PERMISOS:
                            continue
                        if ef == "ALLOW":
                            efectivos.add(perm_c)
                        elif ef == "DENY":
                            efectivos.discard(perm_c)

                modulos_activos = [
                    m["clave"] for m in MODULOS_CATALOGO
                    if any(p["codigo"] in efectivos for p in m["permisos"])
                ]

                nombre_emp = ""
                if emp:
                    nombre_emp = getattr(emp, "nombre_completo", None) or ("%s %s" % (emp.apellidos or "", emp.nombres or "")).strip()

                lista.append({
                    "id_usuario": u.id_usuario,
                    "user": u.user or "",
                    "tipousu": u.tipousu or "",
                    "rol_legacy": u.rol or "",
                    "id_empleado": u.id_empleado,
                    "empleado_nombre": nombre_emp,
                    "empleado_dni": getattr(emp, "dni", "") or "" if emp else "",
                    "empleado_area": getattr(emp, "area", "") or "" if emp else "",
                    "empleado_cargo": getattr(emp, "cargo", "") or "" if emp else "",
                    "id_rol": rol.id_rol if rol else None,
                    "rol_codigo": rol.codigo if rol else "SIN_ROL",
                    "rol_nombre": rol.nombre if rol else "Sin rol",
                    "rol_color": rol.color if rol else "#94a3b8",
                    "es_superadmin": es_sa,
                    "activo": activo,
                    "permite_web": permite_web,
                    "todas_areas": todas_areas,
                    "areas": areas,
                    "solo_cargas": solo_cargas,
                    "overrides": overrides,
                    "permisos_efectivos": sorted(efectivos),
                    "modulos_activos": modulos_activos,
                    "total_modulos": len(modulos_activos),
                    "actualizado_por": ua.actualizado_por if ua else None,
                    "actualizado_el": ua.actualizado_el.strftime("%Y-%m-%d %H:%M") if (ua and ua.actualizado_el) else None,
                })

            empleados_select = [
                {
                    "id_empleado": e.id_empleado,
                    "nombre": getattr(e, "nombre_completo", None) or ("%s %s" % (e.apellidos or "", e.nombres or "")).strip(),
                    "dni": e.dni or "",
                    "area": e.area or "",
                    "estado": e.estado or "",
                }
                for e in sorted(emps.values(), key=lambda x: (getattr(x, "nombre_completo", None) or ("%s %s" % (x.apellidos or "", x.nombres or "")).strip()).upper())
            ]

            return jsonify({
                "success": True,
                "usuarios": lista,
                "empleados": empleados_select,
            }), 200
        except Exception:
            db.session.rollback()
            log.error("[SEGURIDAD] Error listando usuarios:\n%s", traceback.format_exc())
            return jsonify({"success": False, "error": "No se pudieron cargar los usuarios."}), 500

    @app.route("/api/seguridad/usuarios", methods=["POST"])
    @requiere_permiso("seguridad.gestionar")
    def seg_crear_usuario():
        asegurar_tablas()
        try:
            datos = request.get_json(silent=True) or {}
            username = str(datos.get("user") or "").strip()
            password = str(datos.get("password") or "")
            id_rol = datos.get("id_rol")
            id_empleado = datos.get("id_empleado") or None
            permite_web = bool(datos.get("permite_web", True))
            activo = bool(datos.get("activo", True))
            todas_areas = bool(datos.get("todas_areas", False))
            solo_cargas = bool(datos.get("solo_cargas", False))
            areas = [a for a in (datos.get("areas") or []) if a in AREAS_POR_CLAVE]
            overrides = datos.get("overrides") if isinstance(datos.get("overrides"), dict) else {}

            if not username or len(username) < 3:
                return jsonify({"success": False, "error": "El nombre de usuario debe tener al menos 3 caracteres."}), 400
            if not re.fullmatch(r"[A-Za-z0-9._-]+", username):
                return jsonify({"success": False, "error": "El usuario solo puede contener letras, números, punto, guion y guion bajo."}), 400
            if len(password) < 4:
                return jsonify({"success": False, "error": "La contraseña debe tener al menos 4 caracteres."}), 400
            if Usuario.query.filter_by(user=username).first():
                return jsonify({"success": False, "error": f"El usuario '{username}' ya existe."}), 409

            rol = SegRol.query.get(int(id_rol)) if id_rol else None
            if rol is None:
                return jsonify({"success": False, "error": "Debes elegir un rol válido."}), 400

            if id_empleado:
                id_empleado = int(id_empleado)
                if not Empleado.query.get(id_empleado):
                    return jsonify({"success": False, "error": "El empleado seleccionado no existe."}), 400

            tipousu = "operario" if (not permite_web or rol.codigo == "OPERARIO") else str(datos.get("tipousu") or "usuario").strip()[:50]
            if rol.codigo == "OPERARIO":
                permite_web = False

            hash_pw = generate_password_hash(password).decode("utf-8")
            u = Usuario(
                user=username,
                contraseña=hash_pw,
                tipousu=tipousu,
                rol=rol.codigo,
                id_empleado=id_empleado,
            )
            db.session.add(u)
            db.session.flush()

            yo = perfil_actual()
            ua = SegUsuarioAcceso(
                id_usuario=u.id_usuario,
                id_rol=rol.id_rol,
                activo=activo,
                permite_web=permite_web,
                todas_areas=todas_areas or rol.es_superadmin,
                areas=",".join(sorted(set(areas))) if areas else None,
                solo_cargas=solo_cargas,
                actualizado_por=yo["user"] if yo else None,
                actualizado_el=_ahora_lima(),
            )
            db.session.add(ua)

            if not rol.es_superadmin:
                for perm_c, ef in overrides.items():
                    if perm_c in TODOS_PERMISOS and ef in ("ALLOW", "DENY"):
                        db.session.add(SegUsuarioPermiso(id_usuario=u.id_usuario, permiso=perm_c, efecto=ef))

            db.session.commit()
            auditar("seguridad_cambio", f"Creó usuario {username} con rol {rol.codigo}")
            return jsonify({"success": True, "id_usuario": u.id_usuario, "mensaje": f"Usuario '{username}' creado correctamente."}), 201
        except (ValueError, TypeError):
            db.session.rollback()
            return jsonify({"success": False, "error": "Datos no válidos."}), 400
        except Exception:
            db.session.rollback()
            log.error("[SEGURIDAD] Error creando usuario:\n%s", traceback.format_exc())
            return jsonify({"success": False, "error": "No se pudo crear el usuario."}), 500

    @app.route("/api/seguridad/usuarios/<int:id_usuario>", methods=["PUT"])
    @requiere_permiso("seguridad.gestionar")
    def seg_actualizar_usuario(id_usuario):
        asegurar_tablas()
        try:
            u = Usuario.query.get(id_usuario)
            if u is None:
                return jsonify({"success": False, "error": "Usuario no encontrado."}), 404

            datos = request.get_json(silent=True) or {}
            yo = perfil_actual()

            id_rol = datos.get("id_rol")
            rol = SegRol.query.get(int(id_rol)) if id_rol else None
            if rol is None:
                return jsonify({"success": False, "error": "Debes elegir un rol válido."}), 400

            activo = bool(datos.get("activo", True))
            permite_web = bool(datos.get("permite_web", True))
            todas_areas = bool(datos.get("todas_areas", False))
            solo_cargas = bool(datos.get("solo_cargas", False))
            areas = [a for a in (datos.get("areas") or []) if a in AREAS_POR_CLAVE]
            overrides = datos.get("overrides") if isinstance(datos.get("overrides"), dict) else {}

            # Protección anti-autobloqueo: impedir que el usuario actual pierda
            # acceso a Roles y Permisos o deje al sistema sin Super Admins activos.
            if yo and yo["id_usuario"] == u.id_usuario:
                if not activo or not permite_web:
                    return jsonify({"success": False, "error": "No puedes desactivar ni quitarte el acceso web a tu propia cuenta."}), 400
                queda_con_seg = rol.es_superadmin or (
                    SegRolPermiso.query.filter_by(id_rol=rol.id_rol, permiso="seguridad.gestionar").first() is not None
                    and overrides.get("seguridad.gestionar") != "DENY"
                ) or overrides.get("seguridad.gestionar") == "ALLOW"
                if not queda_con_seg:
                    return jsonify({"success": False, "error": "No puedes quitarte a ti mismo el permiso de administrar Roles y Permisos."}), 400

            # Verificar que no se desactive el último Super Administrador activo
            ua_prev = SegUsuarioAcceso.query.get(u.id_usuario)
            era_sa = False
            if ua_prev and ua_prev.id_rol and ua_prev.activo:
                r_prev = SegRol.query.get(ua_prev.id_rol)
                era_sa = bool(r_prev and r_prev.es_superadmin)
            sera_sa = bool(activo and permite_web and rol.es_superadmin)
            if era_sa and not sera_sa:
                sa_roles = [r.id_rol for r in SegRol.query.filter_by(es_superadmin=True, activo=True).all()]
                otros_sa = SegUsuarioAcceso.query.filter(
                    SegUsuarioAcceso.id_rol.in_(sa_roles),
                    SegUsuarioAcceso.activo.is_(True),
                    SegUsuarioAcceso.permite_web.is_(True),
                    SegUsuarioAcceso.id_usuario != u.id_usuario,
                ).count() if sa_roles else 0
                if otros_sa == 0:
                    return jsonify({"success": False, "error": "Debe existir al menos un Super Administrador activo en el sistema."}), 400

            # Actualizar tabla usuario (sincroniza rol legacy, empleado, tipousu y contraseña opcional)
            u.rol = rol.codigo
            if "id_empleado" in datos:
                emp_id = datos.get("id_empleado")
                if emp_id:
                    emp_id = int(emp_id)
                    if not Empleado.query.get(emp_id):
                        return jsonify({"success": False, "error": "Empleado no encontrado."}), 400
                    u.id_empleado = emp_id
                else:
                    u.id_empleado = None

            if not permite_web:
                u.tipousu = "operario"
            elif str(u.tipousu or "").lower() == "operario":
                u.tipousu = "usuario"

            nueva_clave = str(datos.get("password") or "")
            if nueva_clave:
                if len(nueva_clave) < 4:
                    return jsonify({"success": False, "error": "La nueva contraseña debe tener al menos 4 caracteres."}), 400
                u.contraseña = generate_password_hash(nueva_clave).decode("utf-8")

            ua = ua_prev
            if ua is None:
                ua = SegUsuarioAcceso(id_usuario=u.id_usuario)
                db.session.add(ua)
            ua.id_rol = rol.id_rol
            ua.activo = activo
            ua.permite_web = permite_web
            ua.todas_areas = todas_areas or rol.es_superadmin
            ua.areas = ",".join(sorted(set(areas))) if areas else None
            ua.solo_cargas = solo_cargas
            ua.actualizado_por = yo["user"] if yo else None
            ua.actualizado_el = _ahora_lima()

            SegUsuarioPermiso.query.filter_by(id_usuario=u.id_usuario).delete()
            if not rol.es_superadmin:
                for perm_c, ef in overrides.items():
                    if perm_c in TODOS_PERMISOS and ef in ("ALLOW", "DENY"):
                        db.session.add(SegUsuarioPermiso(id_usuario=u.id_usuario, permiso=perm_c, efecto=ef))

            db.session.commit()
            auditar("seguridad_cambio", f"Actualizó accesos de {u.user} (rol {rol.codigo}, web={int(permite_web)}, activo={int(activo)})")
            return jsonify({"success": True, "mensaje": f"Permisos de '{u.user}' guardados correctamente."}), 200
        except (ValueError, TypeError):
            db.session.rollback()
            return jsonify({"success": False, "error": "Datos no válidos."}), 400
        except Exception:
            db.session.rollback()
            log.error("[SEGURIDAD] Error actualizando usuario:\n%s", traceback.format_exc())
            return jsonify({"success": False, "error": "No se pudieron guardar los cambios."}), 500

    @app.route("/api/seguridad/auditoria", methods=["GET"])
    @requiere_permiso("seguridad.gestionar")
    def seg_auditoria():
        if AuditoriaAcceso is None:
            return jsonify({"success": True, "eventos": []}), 200
        try:
            tipo = (request.args.get("tipo") or "todos").strip().lower()
            q = AuditoriaAcceso.query
            if tipo == "denegados":
                q = q.filter(AuditoriaAcceso.evento == "acceso_denegado")
            elif tipo == "cambios":
                q = q.filter(AuditoriaAcceso.evento == "seguridad_cambio")
            else:
                q = q.filter(AuditoriaAcceso.evento.in_(("acceso_denegado", "seguridad_cambio", "login", "periodo_asistencia")))
            filas = q.order_by(AuditoriaAcceso.id.desc()).limit(120).all()
            return jsonify({
                "success": True,
                "eventos": [
                    {
                        "id": f.id,
                        "usuario": f.usuario,
                        "evento": f.evento,
                        "detalle": f.modulo or "",
                        "fecha": f.timestamp.strftime("%Y-%m-%d %H:%M:%S") if f.timestamp else "",
                    }
                    for f in filas
                ],
            }), 200
        except Exception:
            db.session.rollback()
            log.error("[SEGURIDAD] Error leyendo auditoría:\n%s", traceback.format_exc())
            return jsonify({"success": False, "error": "No se pudo leer la auditoría."}), 500

    log.info("[SEGURIDAD] Motor RBAC registrado correctamente.")
    return {
        "SegRol": SegRol,
        "SegRolPermiso": SegRolPermiso,
        "SegUsuarioAcceso": SegUsuarioAcceso,
        "SegUsuarioPermiso": SegUsuarioPermiso,
        "asegurar_tablas": asegurar_tablas,
        "perfil_actual": perfil_actual,
        "perfil_de_usuario": perfil_de_usuario,
        "tiene_permiso": tiene_permiso,
        "tiene_area": tiene_area,
        "areas_bd_de": areas_bd_de,
        "acceso_web_valido": acceso_web_valido,
        "requiere_permiso": requiere_permiso,
    }
