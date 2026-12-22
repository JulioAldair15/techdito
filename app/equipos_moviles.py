# -*- coding: utf-8 -*-
"""
MÓDULO DE GESTIÓN DE EQUIPOS MÓVILES Y ACTIVOS TI — TECHDITO
============================================================
Control integral de:
  - Inventario de Celulares, Cargadores Portátiles (Power Banks) y Otros TI
  - Líneas Empresariales / Chips (ICCID) y correos corporativos (sin claves en texto plano)
  - Asignaciones con trazabilidad histórica (Entregas, Cambios, Devoluciones, Custodia Vacaciones)
  - Incidencias en campo con Flujo Oficial de 7 Pasos (Anexo I - POL-TI-001):
      * Daño en campo / Reparación (pantalla, cámara, táctil, batería, soporte técnico, costo S/)
      * Pérdida / Robo (denuncia policial, bloqueo de línea e IMEI)
      * Intervención No Autorizada
  - Descuentos en Planilla integrados directamente con la tabla `descuentos` de Gestión de Empleados
  - Generación oficial de los 10 formatos PDF de Consorcio ECMAN - RADIAN
  - Repositorio seguro de actas firmadas, denuncias y fotos de evidencia (fuera de /static/)
  - Importador inteligente de LSTADO_CELULARES_COMPLETO.xlsx (ignora TEMPORA, Hoja1 y CHIPS)
"""

import io
import json
import logging
import os
import re
import uuid
import zipfile
import xml.etree.ElementTree as ET
from collections import defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation

from flask import jsonify, request, send_file, session
from sqlalchemy import text

from . import equipos_moviles_pdf as pdf_gen
try:
    from .monitoreo import (
        CFG_MONITOREO as _MON_CFG,
        estado_conexion as _mon_estado_conexion,
        resumen_recorrido as _mon_resumen_recorrido,
    )
except Exception:
    _MON_CFG = {"EN_LINEA_MIN": 6, "SIN_SENAL_MIN": 20, "BATERIA_BAJA": 15}
    _mon_estado_conexion = None
    _mon_resumen_recorrido = None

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


def _hoy_lima():
    return _ahora_lima().date()


def _parse_date(val):
    if not val:
        return None
    if isinstance(val, date) and not isinstance(val, datetime):
        return val
    if isinstance(val, datetime):
        return val.date()
    s = str(val).strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y"):
        try:
            return datetime.strptime(s[:10], fmt).date()
        except Exception:
            pass
    return None


def _parse_decimal(val):
    if val is None or str(val).strip() == "":
        return None
    try:
        s = str(val).replace("S/", "").replace(",", "").strip()
        return Decimal(s).quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError):
        return None


def _norm_texto(val):
    if val is None:
        return ""
    return re.sub(r"\s+", " ", str(val).strip())


def _norm_modelo(val):
    s = _norm_texto(val).upper()
    if not s or s == "NO APLICA":
        return "", ""
    s = s.replace("XIOAMI", "XIAOMI").replace("DESING", "DESIGN")
    s = re.sub(r"\b2000[1-9]\s*MAH\b", "20000 MAH", s)
    marcas = ("XIAOMI", "REDMI", "MOTOROLA", "MOTO", "SAMSUNG", "GALAXY", "OPPO", "VIVO", "ZTE", "HONOR", "HUAWEI", "APPLE", "IPHONE", "REALME", "LG")
    marca = ""
    modelo = s
    for m in marcas:
        if s.startswith(m + " ") or s == m:
            if m == "REDMI":
                marca = "XIAOMI"
                modelo = s
            elif m == "MOTO":
                marca = "MOTOROLA"
                modelo = s
            elif m == "GALAXY":
                marca = "SAMSUNG"
                modelo = s
            else:
                marca = m
                modelo = s[len(m):].strip() or s
            break
    if not marca:
        partes = s.split(" ", 1)
        marca = partes[0]
        modelo = partes[1] if len(partes) > 1 else s
    return marca[:60], modelo[:100]


# Códigos de modelo / EAN de caja detectados en el Excel (no son series únicas reales)
SERIES_GENERICAS_CONOCIDAS = {
    "PAYS0019PE", "PB800015PE", "PB3G0024PE", "PB290007PE",
    "6902176118746", "6932169338066", "NO APLICA",
}

EXTS_PERMITIDAS = {".pdf", ".jpg", ".jpeg", ".png", ".webp"}
MAX_DOC_BYTES = 12 * 1024 * 1024  # 12 MB


def _validar_magic_bytes(data_bytes, ext):
    if not data_bytes or len(data_bytes) < 4:
        return False
    if ext == ".pdf":
        return data_bytes[:4] == b"%PDF"
    if ext in (".jpg", ".jpeg"):
        return data_bytes[:3] == b"\xff\xd8\xff"
    if ext == ".png":
        return data_bytes[:8] == b"\x89PNG\r\n\x1a\n"
    if ext == ".webp":
        return data_bytes[:4] == b"RIFF" and data_bytes[8:12] == b"WEBP"
    return False


def _usuario_actual(Usuario):
    uid = session.get("user_id")
    if not uid:
        return None
    try:
        return Usuario.query.get(uid)
    except Exception:
        return None


def _nombre_usuario(u, Empleado_cls=None):
    if not u:
        return "SISTEMA"
    try:
        emp = getattr(u, "empleado", None)
        if emp is None and Empleado_cls is not None and getattr(u, "id_empleado", None):
            emp = Empleado_cls.query.get(u.id_empleado)
        if emp is not None:
            n = getattr(emp, "nombre_completo", None) or f"{emp.apellidos or ''} {emp.nombres or ''}".strip()
            if n:
                return n
    except Exception:
        pass
    return str(getattr(u, "user", "SISTEMA") or "SISTEMA")


def _nombre_empleado(emp):
    if not emp:
        return ""
    return getattr(emp, "nombre_completo", None) or f"{emp.apellidos or ''} {emp.nombres or ''}".strip()


def _accesorios_a_texto(acc_json):
    if not acc_json:
        return "Ninguno"
    try:
        d = json.loads(acc_json) if isinstance(acc_json, str) else acc_json
    except Exception:
        return str(acc_json)
    if not isinstance(d, dict):
        return str(acc_json)
    etiquetas = [
        ("adaptador", "Adaptador de energía"),
        ("cargador", "Cargador"),
        ("cable_usbc", "Cable USB-C"),
        ("case", "Case / Funda"),
        ("chip", "Chip SIM"),
        ("audifonos", "Audífonos"),
        ("mica", "Mica protectora"),
    ]
    out = [lbl for k, lbl in etiquetas if d.get(k)]
    if d.get("otros"):
        out.append(str(d["otros"]).strip())
    return ", ".join(out) if out else "Ninguno"


# =============================================================================
# REGISTRO PRINCIPAL DEL MÓDULO
# =============================================================================

def registrar_equipos_moviles(app, db, Usuario, Empleado, Descuento=None, validador_permiso=None):
    """Define modelos SQLAlchemy, crea tablas si no existen y registra todas las rutas."""

    docs_dir = os.path.join(app.root_path, "data", "equipos_moviles_docs")
    os.makedirs(docs_dir, exist_ok=True)
    logo_path = os.path.join(app.root_path, "static", "logo.png")

    # -------------------------------------------------------------------------
    # MODELOS SQLALCHEMY
    # -------------------------------------------------------------------------
    class EmEquipo(db.Model):
        __tablename__ = "em_equipo"
        id = db.Column(db.Integer, primary_key=True)
        codigo_interno = db.Column(db.String(30), unique=True, nullable=True, index=True)
        tipo = db.Column(db.String(30), nullable=False, default="CELULAR", index=True)
        marca = db.Column(db.String(80), nullable=False, default="")
        modelo = db.Column(db.String(120), nullable=False, default="")
        especificaciones = db.Column(db.String(160), nullable=True)
        imei1 = db.Column(db.String(25), nullable=True, index=True)
        imei2 = db.Column(db.String(25), nullable=True, index=True)
        numero_serie = db.Column(db.String(80), nullable=True, index=True)
        condicion = db.Column(db.String(40), nullable=False, default="USADO")
        estado = db.Column(db.String(35), nullable=False, default="DISPONIBLE", index=True)
        valor_referencial = db.Column(db.Numeric(10, 2), nullable=True)
        fecha_compra = db.Column(db.Date, nullable=True)
        proveedor_compra = db.Column(db.String(120), nullable=True)
        cargador_marca = db.Column(db.String(60), nullable=True)
        cargador_serie = db.Column(db.String(80), nullable=True)
        observaciones = db.Column(db.Text, nullable=True)
        creado_por = db.Column(db.String(120), nullable=True)
        creado_en = db.Column(db.DateTime, default=_ahora_lima)
        actualizado_en = db.Column(db.DateTime, default=_ahora_lima, onupdate=_ahora_lima)

    class EmLinea(db.Model):
        __tablename__ = "em_linea"
        id = db.Column(db.Integer, primary_key=True)
        numero = db.Column(db.String(20), unique=True, nullable=False, index=True)
        iccid = db.Column(db.String(30), nullable=True, index=True)
        operador = db.Column(db.String(40), nullable=False, default="ENTEL")
        plan = db.Column(db.String(80), nullable=True)
        estado = db.Column(db.String(30), nullable=False, default="DISPONIBLE", index=True)
        correo_corporativo = db.Column(db.String(150), nullable=True)
        observaciones = db.Column(db.Text, nullable=True)
        creado_en = db.Column(db.DateTime, default=_ahora_lima)
        actualizado_en = db.Column(db.DateTime, default=_ahora_lima, onupdate=_ahora_lima)

    class EmAsignacion(db.Model):
        __tablename__ = "em_asignacion"
        id = db.Column(db.Integer, primary_key=True)
        codigo_acta = db.Column(db.String(35), nullable=True, index=True)
        lote_acta = db.Column(db.String(35), nullable=True, index=True)
        tipo_movimiento = db.Column(db.String(30), nullable=False, default="ENTREGA")
        equipo_id = db.Column(db.Integer, db.ForeignKey("em_equipo.id"), nullable=False, index=True)
        equipo_anterior_id = db.Column(db.Integer, db.ForeignKey("em_equipo.id"), nullable=True)
        linea_id = db.Column(db.Integer, db.ForeignKey("em_linea.id"), nullable=True, index=True)
        empleado_id = db.Column(db.Integer, db.ForeignKey("empleado.id_empleado"), nullable=True, index=True)
        es_externo = db.Column(db.Boolean, nullable=False, default=False)
        titular_externo = db.Column(db.String(180), nullable=True)
        titular_dni = db.Column(db.String(20), nullable=True, index=True)
        titular_cargo = db.Column(db.String(140), nullable=True)
        titular_area = db.Column(db.String(140), nullable=True)
        fecha_entrega = db.Column(db.Date, nullable=False, default=_hoy_lima)
        fecha_devolucion = db.Column(db.Date, nullable=True)
        fecha_vac_inicio = db.Column(db.Date, nullable=True)
        fecha_vac_fin = db.Column(db.Date, nullable=True)
        estado = db.Column(db.String(30), nullable=False, default="ACTIVA", index=True)
        condicion_entrega = db.Column(db.String(100), nullable=True)
        condicion_devolucion = db.Column(db.String(120), nullable=True)
        accesorios_json = db.Column(db.Text, nullable=True)
        cargador_marca = db.Column(db.String(60), nullable=True)
        cargador_serie = db.Column(db.String(80), nullable=True)
        declaracion_jurada_firmada = db.Column(db.Boolean, nullable=False, default=False)
        declaracion_jurada_fecha = db.Column(db.Date, nullable=True)
        motivo = db.Column(db.String(200), nullable=True)
        observaciones = db.Column(db.Text, nullable=True)
        usuario_registro = db.Column(db.String(120), nullable=True)
        orden_trazabilidad = db.Column(db.Integer, nullable=True, index=True)
        creado_en = db.Column(db.DateTime, default=_ahora_lima)

    class EmIncidencia(db.Model):
        __tablename__ = "em_incidencia"
        id = db.Column(db.Integer, primary_key=True)
        codigo_incidencia = db.Column(db.String(35), unique=True, nullable=True, index=True)
        tipo = db.Column(db.String(40), nullable=False, default="DANO_CAMPO", index=True)
        subtipo_dano = db.Column(db.String(60), nullable=True)
        equipo_id = db.Column(db.Integer, db.ForeignKey("em_equipo.id"), nullable=False, index=True)
        linea_id = db.Column(db.Integer, db.ForeignKey("em_linea.id"), nullable=True)
        asignacion_id = db.Column(db.Integer, db.ForeignKey("em_asignacion.id"), nullable=True)
        empleado_id = db.Column(db.Integer, db.ForeignKey("empleado.id_empleado"), nullable=True, index=True)
        titular_nombre = db.Column(db.String(180), nullable=True)
        titular_dni = db.Column(db.String(20), nullable=True)
        titular_area = db.Column(db.String(140), nullable=True)
        titular_cargo = db.Column(db.String(140), nullable=True)
        supervisor_nombre = db.Column(db.String(180), nullable=True)

        # Declaración del incidente (Pasos 1-5)
        fecha_incidente = db.Column(db.Date, nullable=False, default=_hoy_lima)
        hora_incidente = db.Column(db.String(20), nullable=True)
        fecha_reporte = db.Column(db.Date, nullable=False, default=_hoy_lima)
        lugar_hechos = db.Column(db.String(255), nullable=True)
        distrito = db.Column(db.String(100), nullable=True)
        ruta_asignada = db.Column(db.String(120), nullable=True)
        zona_asignada = db.Column(db.String(120), nullable=True)
        equipo_operativo = db.Column(db.String(10), nullable=True, default="NO")
        accesorios_afectados = db.Column(db.String(255), nullable=True)
        descripcion_hechos = db.Column(db.Text, nullable=True)
        acciones_colaborador = db.Column(db.Text, nullable=True)

        # Flujo oficial de 7 pasos (Anexo I)
        paso_actual = db.Column(db.Integer, nullable=False, default=1)
        estado = db.Column(db.String(35), nullable=False, default="REPORTADO", index=True)
        correo_formal_enviado = db.Column(db.Boolean, nullable=False, default=False)
        correo_formal_fecha = db.Column(db.Date, nullable=True)

        # Denuncia policial y Acciones TI (Pérdida/Robo)
        denuncia_policial = db.Column(db.String(20), nullable=False, default="NO_APLICA")
        nro_denuncia_comisaria = db.Column(db.String(180), nullable=True)
        bloqueo_linea = db.Column(db.String(10), nullable=False, default="N/A")
        bloqueo_linea_fecha = db.Column(db.String(40), nullable=True)
        bloqueo_linea_resp = db.Column(db.String(120), nullable=True)
        bloqueo_imei = db.Column(db.String(10), nullable=False, default="N/A")
        bloqueo_imei_fecha = db.Column(db.String(40), nullable=True)
        bloqueo_imei_resp = db.Column(db.String(120), nullable=True)

        # Soporte técnico / Reparación
        recepcion_pantalla = db.Column(db.String(15), nullable=True)
        recepcion_tactil = db.Column(db.String(15), nullable=True)
        recepcion_enciende = db.Column(db.String(10), nullable=True)
        recepcion_bateria = db.Column(db.String(15), nullable=True)
        soporte_fecha_envio = db.Column(db.Date, nullable=True)
        soporte_proveedor = db.Column(db.String(140), nullable=True)
        soporte_diagnostico = db.Column(db.Text, nullable=True)
        soporte_reparacion = db.Column(db.Text, nullable=True)
        soporte_repuestos = db.Column(db.String(255), nullable=True)
        soporte_costo = db.Column(db.Numeric(10, 2), nullable=True)
        soporte_fecha_retorno = db.Column(db.Date, nullable=True)
        soporte_estado_final = db.Column(db.String(25), nullable=True, default="PENDIENTE")
        conformidad_enciende = db.Column(db.String(10), nullable=True)
        conformidad_pantalla = db.Column(db.String(10), nullable=True)
        conformidad_tactil = db.Column(db.String(10), nullable=True)
        conformidad_llamada = db.Column(db.String(10), nullable=True)
        soporte_fecha_entrega = db.Column(db.Date, nullable=True)

        # Intervención No Autorizada
        intervencion_tipo = db.Column(db.String(140), nullable=True)
        intervencion_lugar = db.Column(db.String(180), nullable=True)
        intervencion_impactos_json = db.Column(db.Text, nullable=True)
        intervencion_acciones_json = db.Column(db.Text, nullable=True)

        # Informe TI + Evaluación RRHH / Descuentos
        informe_tecnico_ti = db.Column(db.Text, nullable=True)
        hubo_negligencia = db.Column(db.String(20), nullable=False, default="PENDIENTE")
        aplica_descuento = db.Column(db.Boolean, nullable=False, default=False)
        monto_descuento = db.Column(db.Numeric(10, 2), nullable=True)
        cuotas_descuento = db.Column(db.Integer, nullable=False, default=1)
        estado_descuento = db.Column(db.String(25), nullable=False, default="NO_APLICA", index=True)
        fecha_descuento = db.Column(db.Date, nullable=True)
        descuento_empleado_id = db.Column(db.Integer, nullable=True)
        medida_disciplinaria = db.Column(db.String(60), nullable=False, default="NINGUNA")
        observacion_rrhh = db.Column(db.Text, nullable=True)

        creado_por = db.Column(db.String(120), nullable=True)
        creado_en = db.Column(db.DateTime, default=_ahora_lima)
        actualizado_en = db.Column(db.DateTime, default=_ahora_lima, onupdate=_ahora_lima)

    class EmDocumento(db.Model):
        __tablename__ = "em_documento"
        id = db.Column(db.Integer, primary_key=True)
        equipo_id = db.Column(db.Integer, db.ForeignKey("em_equipo.id"), nullable=True, index=True)
        asignacion_id = db.Column(db.Integer, db.ForeignKey("em_asignacion.id"), nullable=True, index=True)
        incidencia_id = db.Column(db.Integer, db.ForeignKey("em_incidencia.id"), nullable=True, index=True)
        empleado_id = db.Column(db.Integer, db.ForeignKey("empleado.id_empleado"), nullable=True, index=True)
        tipo_documento = db.Column(db.String(60), nullable=False, default="OTRO")
        nombre_original = db.Column(db.String(255), nullable=False)
        ruta_relativa = db.Column(db.String(255), nullable=False)
        mime_type = db.Column(db.String(80), nullable=True)
        tamano_bytes = db.Column(db.Integer, nullable=True)
        descripcion = db.Column(db.String(255), nullable=True)
        subido_por = db.Column(db.String(120), nullable=True)
        creado_en = db.Column(db.DateTime, default=_ahora_lima)

    class EmCorreo(db.Model):
        __tablename__ = "em_correo"
        id = db.Column(db.Integer, primary_key=True)
        correo = db.Column(db.String(150), unique=True, nullable=False, index=True)
        estado = db.Column(db.String(30), nullable=False, default="DISPONIBLE", index=True)
        equipo_id = db.Column(db.Integer, db.ForeignKey("em_equipo.id"), nullable=True, index=True)
        empleado_id = db.Column(db.Integer, db.ForeignKey("empleado.id_empleado"), nullable=True, index=True)
        titular_nombre = db.Column(db.String(180), nullable=True)
        observaciones = db.Column(db.Text, nullable=True)
        creado_en = db.Column(db.DateTime, default=_ahora_lima)
        actualizado_en = db.Column(db.DateTime, default=_ahora_lima, onupdate=_ahora_lima)

    class EmRecursoHistorial(db.Model):
        __tablename__ = "em_recurso_historial"
        id = db.Column(db.Integer, primary_key=True)
        tipo_recurso = db.Column(db.String(20), nullable=False, index=True)  # LINEA | CORREO
        recurso_id = db.Column(db.Integer, nullable=False, index=True)
        accion = db.Column(db.String(30), nullable=False, default="TRASLADO")
        equipo_origen_id = db.Column(db.Integer, db.ForeignKey("em_equipo.id"), nullable=True)
        equipo_destino_id = db.Column(db.Integer, db.ForeignKey("em_equipo.id"), nullable=True)
        empleado_origen_id = db.Column(db.Integer, db.ForeignKey("empleado.id_empleado"), nullable=True)
        empleado_destino_id = db.Column(db.Integer, db.ForeignKey("empleado.id_empleado"), nullable=True)
        titular_origen = db.Column(db.String(180), nullable=True)
        titular_destino = db.Column(db.String(180), nullable=True)
        fecha_movimiento = db.Column(db.Date, nullable=False, default=_hoy_lima)
        motivo = db.Column(db.String(255), nullable=True)
        usuario_registro = db.Column(db.String(120), nullable=True)
        creado_en = db.Column(db.DateTime, default=_ahora_lima)

    # Crear tablas de forma segura e idempotente al arrancar
    try:
        with app.app_context():
            EmEquipo.__table__.create(bind=db.engine, checkfirst=True)
            EmLinea.__table__.create(bind=db.engine, checkfirst=True)
            EmAsignacion.__table__.create(bind=db.engine, checkfirst=True)
            EmIncidencia.__table__.create(bind=db.engine, checkfirst=True)
            EmDocumento.__table__.create(bind=db.engine, checkfirst=True)
            EmCorreo.__table__.create(bind=db.engine, checkfirst=True)
            EmRecursoHistorial.__table__.create(bind=db.engine, checkfirst=True)
            # Auto-migración segura para orden_trazabilidad en em_asignacion
            try:
                cols_asig = [c[0] for c in db.session.execute(text(
                    "SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS "
                    "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'em_asignacion'"
                )).fetchall()]
                if cols_asig and "orden_trazabilidad" not in cols_asig:
                    db.session.execute(text("ALTER TABLE em_asignacion ADD COLUMN orden_trazabilidad INT NULL"))
                    db.session.commit()
            except Exception:
                try:
                    db.session.rollback()
                except Exception:
                    pass
            # Reparación idempotente: equipos cuya última asignación es CERRADA_INCIDENTE no deben figurar DISPONIBLE
            try:
                eqs_disp = EmEquipo.query.filter_by(estado="DISPONIBLE").all()
                reparados = 0
                for eq_d in eqs_disp:
                    ult_a = EmAsignacion.query.filter_by(equipo_id=eq_d.id).order_by(EmAsignacion.id.desc()).first()
                    if ult_a and ult_a.estado == "CERRADA_INCIDENTE":
                        inc_rel = EmIncidencia.query.filter_by(equipo_id=eq_d.id).order_by(EmIncidencia.id.desc()).first()
                        if inc_rel and inc_rel.tipo == "PERDIDA":
                            eq_d.estado = "PERDIDO"
                        elif inc_rel and inc_rel.tipo in ("DANO_CAMPO", "REPARACION"):
                            eq_d.estado = "EN_SOPORTE"
                        else:
                            eq_d.estado = "ROBADO"
                        reparados += 1
                if reparados:
                    db.session.commit()
                    log.info("[EQUIPOS_MOVILES] %d equipo(s) cerrados por incidente corregidos desde DISPONIBLE.", reparados)
                # También sincronizar equipos que tengan asignación ACTIVA/EN_VACACIONES pero figuren DISPONIBLE
                asigs_viv = EmAsignacion.query.filter(EmAsignacion.estado.in_(["ACTIVA", "EN_VACACIONES"])).all()
                fix_ocup = 0
                for av in asigs_viv:
                    eq_v = EmEquipo.query.get(av.equipo_id)
                    if eq_v and eq_v.estado == "DISPONIBLE":
                        eq_v.estado = "ASIGNADO" if av.estado == "ACTIVA" else "EN_CUSTODIA_VACACIONES"
                        fix_ocup += 1
                if fix_ocup:
                    db.session.commit()
                    log.info("[EQUIPOS_MOVILES] %d equipo(s) ocupados sincronizados desde DISPONIBLE.", fix_ocup)
            except Exception:
                try:
                    db.session.rollback()
                except Exception:
                    pass
            # Auto-migración idempotente de correos corporativos existentes en em_linea -> em_correo
            try:
                lins_cor = EmLinea.query.filter(EmLinea.correo_corporativo.isnot(None)).all()
                if lins_cor:
                    existentes_cor = {c.correo.strip().lower() for c in EmCorreo.query.all() if c.correo}
                    asigs_viv_l = EmAsignacion.query.filter(
                        EmAsignacion.estado.in_(["ACTIVA", "EN_VACACIONES"]),
                        EmAsignacion.linea_id.isnot(None),
                    ).all()
                    asig_by_lin = {a.linea_id: a for a in asigs_viv_l}
                    migrados = 0
                    for l in lins_cor:
                        c_txt = (l.correo_corporativo or "").strip().lower()
                        if not c_txt or "@" not in c_txt or c_txt in existentes_cor:
                            continue
                        a_l = asig_by_lin.get(l.id)
                        emp_l = Empleado.query.get(a_l.empleado_id) if (a_l and a_l.empleado_id) else None
                        tit_l = _nombre_empleado(emp_l) if emp_l else (a_l.titular_externo if a_l else None)
                        cor_obj = EmCorreo(
                            correo=c_txt,
                            estado="EN_USO" if a_l else "DISPONIBLE",
                            equipo_id=a_l.equipo_id if a_l else None,
                            empleado_id=a_l.empleado_id if a_l else None,
                            titular_nombre=tit_l,
                            observaciones=f"Migrado inicialmente desde línea {l.numero}",
                        )
                        db.session.add(cor_obj)
                        existentes_cor.add(c_txt)
                        migrados += 1
                    if migrados:
                        db.session.commit()
                        log.info("[EQUIPOS_MOVILES] %d correo(s) corporativo(s) migrados a em_correo.", migrados)
            except Exception:
                try:
                    db.session.rollback()
                except Exception:
                    pass
    except Exception as e_ddl:
        log.warning("[EQUIPOS_MOVILES] No se pudieron verificar/crear tablas al inicio: %s", e_ddl)

    # -------------------------------------------------------------------------
    # HELPERS DE AUTORIZACIÓN Y SERIALIZACIÓN
    # -------------------------------------------------------------------------
    def _exigir(accion="ver"):
        u = _usuario_actual(Usuario)
        if not u:
            return None, (jsonify({"error": "Sesión requerida"}), 401)
        if validador_permiso and not validador_permiso(u, accion=accion):
            return None, (jsonify({"error": "No tiene permisos para esta operación"}), 403)
        return u, None

    def _siguiente_codigo(modelo_cls, prefijo, campo):
        anio = _hoy_lima().year
        patron = f"{prefijo}-{anio}-"
        ult = (
            db.session.query(getattr(modelo_cls, campo))
            .filter(getattr(modelo_cls, campo).like(f"{patron}%"))
            .order_by(modelo_cls.id.desc())
            .first()
        )
        n = 1
        if ult and ult[0]:
            m = re.search(r"(\d+)$", str(ult[0]))
            if m:
                n = int(m.group(1)) + 1
        return f"{patron}{n:04d}"

    def _siguiente_codigo_equipo(tipo):
        pref = "PB" if tipo == "CARGADOR_PORTATIL" else ("TAB" if tipo == "TABLET" else ("TI" if tipo == "OTRO" else "CEL"))
        ult = (
            db.session.query(EmEquipo.codigo_interno)
            .filter(EmEquipo.codigo_interno.like(f"{pref}-%"))
            .order_by(EmEquipo.id.desc())
            .first()
        )
        n = 1
        if ult and ult[0]:
            m = re.search(r"(\d+)$", str(ult[0]))
            if m:
                n = int(m.group(1)) + 1
        return f"{pref}-{n:04d}"

    # -------------------------------------------------------------------------
    # PUENTE CON MÓDULO MONITOREO GPS (Integraciones 1 a 6)
    # -------------------------------------------------------------------------
    def _hay_discrepancia_marca(marca_inv, modelo_app):
        """Compara la marca del celular asignado en inventario vs el modelo real reportado por la app Android."""
        m_inv = (marca_inv or "").strip().upper()
        m_app = (modelo_app or "").strip().upper()
        if not m_inv or not m_app:
            return False

        def _norm_b(txt):
            if any(k in txt for k in ("XIAOMI", "REDMI", "POCO", "MI ")):
                return "XIAOMI"
            if any(k in txt for k in ("MOTOROLA", "MOTO")):
                return "MOTOROLA"
            if any(k in txt for k in ("SAMSUNG", "GALAXY", "SM-")):
                return "SAMSUNG"
            if "OPPO" in txt or "CPH" in txt:
                return "OPPO"
            if "VIVO" in txt:
                return "VIVO"
            if "ZTE" in txt:
                return "ZTE"
            if "HONOR" in txt:
                return "HONOR"
            if "HUAWEI" in txt:
                return "HUAWEI"
            if "REALME" in txt or "RMX" in txt:
                return "REALME"
            if "APPLE" in txt or "IPHONE" in txt:
                return "APPLE"
            if "NOKIA" in txt:
                return "NOKIA"
            if "INFINIX" in txt:
                return "INFINIX"
            if "TECNO" in txt:
                return "TECNO"
            return ""

        b_inv = _norm_b(m_inv)
        b_app = _norm_b(m_app)
        if b_inv and b_app:
            return b_inv != b_app
        return False

    def _estado_mon_simple(ultimo_contacto, ahora):
        if _mon_estado_conexion is not None:
            return _mon_estado_conexion(ultimo_contacto, ahora, _MON_CFG)
        if not ultimo_contacto:
            return "sin_senal"
        mins = (ahora - ultimo_contacto).total_seconds() / 60.0
        if mins <= 6:
            return "en_linea"
        if mins <= 20:
            return "reciente"
        return "sin_senal"

    def _telemetria_por_empleado(emp_ids=None):
        """
        Obtiene telemetría en vivo + vínculo de dispositivo de Monitoreo indexada por id_empleado.
        Tolerante a fallos si las tablas de monitoreo aún no existen.
        """
        tel_map = {}
        try:
            ahora = _ahora_lima()
            if emp_ids is not None:
                ids = sorted({int(x) for x in emp_ids if x})
                if not ids:
                    return {}
                placeholders = ",".join(str(i) for i in ids)
                where_emp = f"u.id_empleado IN ({placeholders})"
            else:
                where_emp = "u.id_empleado IS NOT NULL"

            rows = db.session.execute(text(f"""
                SELECT u.id_empleado, u.id_usuario, u.user,
                       ed.ultimo_contacto, ed.fecha_ubicacion, ed.lat, ed.lon,
                       ed.precision_m, ed.velocidad, ed.bateria, ed.cargando,
                       ed.gps_activo, ed.red, ed.version_app, ed.modelo AS ed_modelo,
                       ed.alerta, ed.alerta_desde, ed.alerta_por,
                       vd.modelo AS vd_modelo, vd.ultimo_acceso AS vd_ultimo
                FROM usuario u
                LEFT JOIN estado_dispositivo ed ON ed.id_usuario = u.id_usuario
                LEFT JOIN vinculo_dispositivo vd ON vd.id_usuario = u.id_usuario
                WHERE {where_emp}
                  AND (ed.id_usuario IS NOT NULL OR vd.id_usuario IS NOT NULL)
            """)).fetchall()

            for r in rows:
                eid = r[0]
                if not eid:
                    continue
                ult = r[3]
                prev = tel_map.get(eid)
                if prev is not None:
                    prev_ult = prev.get("_ult_dt")
                    if prev_ult and (not ult or ult <= prev_ult):
                        continue

                fecha_ub = r[4]
                mins_sin = int((ahora - ult).total_seconds() // 60) if ult else None
                activo_24h = bool(ult and (ahora - ult).total_seconds() <= 86400)
                modelo_app = (r[14] or r[18] or "").strip()
                tel_map[eid] = {
                    "_ult_dt": ult,
                    "id_usuario": int(r[1]),
                    "usuario": r[2] or "",
                    "estado": _estado_mon_simple(ult, ahora),
                    "ultimo_contacto": ult.strftime("%d/%m/%Y %H:%M") if ult else "",
                    "fecha_ubicacion": fecha_ub.strftime("%d/%m/%Y %H:%M") if fecha_ub else "",
                    "minutos_sin_senal": mins_sin,
                    "activo_24h": activo_24h,
                    "lat": float(r[5]) if r[5] is not None else None,
                    "lon": float(r[6]) if r[6] is not None else None,
                    "precision_m": int(round(r[7])) if r[7] is not None else None,
                    "bateria": int(r[9]) if r[9] is not None else None,
                    "cargando": bool(r[10]) if r[10] is not None else None,
                    "gps_activo": bool(r[11]) if r[11] is not None else None,
                    "red": r[12] or "",
                    "version_app": r[13] or "",
                    "modelo_app": modelo_app,
                    "vinculo_modelo": (r[18] or "").strip(),
                    "alerta": bool(r[15]),
                    "alerta_desde": r[16].strftime("%d/%m/%Y %H:%M") if r[16] else "",
                    "alerta_por": r[17] or "",
                }
            for v in tel_map.values():
                v.pop("_ult_dt", None)
        except Exception as e_mon:
            log.warning("[EQUIPOS_MOVILES] No se pudo consultar telemetría de Monitoreo: %s", e_mon)
            try:
                db.session.rollback()
            except Exception:
                pass
        return tel_map

    def _set_modo_robo_empleado(empleado_id, activar=True, actor=""):
        """Activa o desactiva el Modo Robo (estado_dispositivo.alerta) para las cuentas del colaborador."""
        res = {"ok": False, "usuarios_afectados": 0, "gps": None}
        if not empleado_id:
            return res
        try:
            usuarios = Usuario.query.filter_by(id_empleado=int(empleado_id)).all()
            if not usuarios:
                return res
            ahora = _ahora_lima()
            actor_txt = (actor or "SISTEMA")[:80]
            afectados = 0
            for usr in usuarios:
                uid = int(usr.id_usuario)
                existe = db.session.execute(
                    text("SELECT 1 FROM estado_dispositivo WHERE id_usuario = :uid"),
                    {"uid": uid},
                ).fetchone()
                if existe:
                    db.session.execute(
                        text("""
                            UPDATE estado_dispositivo
                            SET alerta = :a, alerta_desde = :d, alerta_por = :p
                            WHERE id_usuario = :uid
                        """),
                        {
                            "a": 1 if activar else 0,
                            "d": ahora if activar else None,
                            "p": actor_txt if activar else None,
                            "uid": uid,
                        },
                    )
                    afectados += 1
                elif activar:
                    db.session.execute(
                        text("""
                            INSERT INTO estado_dispositivo (id_usuario, alerta, alerta_desde, alerta_por)
                            VALUES (:uid, 1, :d, :p)
                        """),
                        {"uid": uid, "d": ahora, "p": actor_txt},
                    )
                    afectados += 1
            tel = _telemetria_por_empleado([int(empleado_id)]).get(int(empleado_id))
            res = {"ok": afectados > 0, "usuarios_afectados": afectados, "gps": tel}
        except Exception as e_mr:
            log.warning("[EQUIPOS_MOVILES] Error cambiando Modo Robo para empleado %s: %s", empleado_id, e_mr)
            try:
                db.session.rollback()
            except Exception:
                pass
        return res

    def _desvincular_app_empleado(empleado_id):
        """Elimina el vínculo de dispositivo Android (vinculo_dispositivo) para permitir iniciar sesión en un celular nuevo."""
        if not empleado_id:
            return 0
        try:
            usuarios = Usuario.query.filter_by(id_empleado=int(empleado_id)).all()
            if not usuarios:
                return 0
            uids = [int(u.id_usuario) for u in usuarios]
            placeholders = ",".join(str(x) for x in uids)
            res = db.session.execute(
                text(f"DELETE FROM vinculo_dispositivo WHERE id_usuario IN ({placeholders})")
            )
            return int(res.rowcount or 0)
        except Exception as e_dv:
            log.warning("[EQUIPOS_MOVILES] Error desvinculando app para empleado %s: %s", empleado_id, e_dv)
            try:
                db.session.rollback()
            except Exception:
                pass
            return 0

    def _candidatos_powerbank(emp_map, asigs_act, eq_map):
        """
        Detecta colaboradores sin Power Bank asignado que hayan presentado batería <= 15%
        en >= 2 días de los últimos 14 días (ubicacion_operario) o actualmente sin cargar (estado_dispositivo).
        """
        candidatos = []
        try:
            emp_con_pb = set()
            emp_cel_txt = {}
            for a in asigs_act:
                if a.estado != "ACTIVA" or not a.empleado_id:
                    continue
                eq = eq_map.get(a.equipo_id)
                if not eq:
                    continue
                if eq.tipo == "CARGADOR_PORTATIL":
                    emp_con_pb.add(a.empleado_id)
                elif eq.tipo == "CELULAR":
                    emp_cel_txt[a.empleado_id] = f"{eq.marca} {eq.modelo}".strip()

            desde = _ahora_lima() - timedelta(days=14)
            umbral = int(_MON_CFG.get("BATERIA_BAJA", 15))

            hist_rows = db.session.execute(text("""
                SELECT u.id_empleado,
                       COUNT(DISTINCT DATE(ub.fecha_hora)) AS dias_baja,
                       MIN(ub.bateria) AS bat_min,
                       MAX(ub.fecha_hora) AS ultima_baja
                FROM ubicacion_operario ub
                INNER JOIN usuario u ON u.id_usuario = ub.id_usuario
                WHERE u.id_empleado IS NOT NULL
                  AND ub.fecha_hora >= :desde
                  AND ub.bateria IS NOT NULL
                  AND ub.bateria <= :umbral
                GROUP BY u.id_empleado
            """), {"desde": desde, "umbral": umbral}).fetchall()

            vivo_rows = db.session.execute(text("""
                SELECT u.id_empleado, ed.bateria, ed.cargando, ed.ultimo_contacto
                FROM estado_dispositivo ed
                INNER JOIN usuario u ON u.id_usuario = ed.id_usuario
                WHERE u.id_empleado IS NOT NULL
                  AND ed.bateria IS NOT NULL
                  AND ed.bateria <= :umbral
                  AND COALESCE(ed.cargando, 0) = 0
            """), {"umbral": umbral}).fetchall()

            por_emp = {}
            for r in hist_rows:
                eid = int(r[0])
                por_emp[eid] = {
                    "dias_baja": int(r[1] or 0),
                    "bat_min": int(r[2]) if r[2] is not None else None,
                    "ultima_baja": r[3].strftime("%d/%m/%Y %H:%M") if r[3] else "",
                    "bateria_actual": None,
                    "en_vivo_bajo": False,
                }
            for r in vivo_rows:
                eid = int(r[0])
                item = por_emp.setdefault(eid, {
                    "dias_baja": 0,
                    "bat_min": int(r[1]) if r[1] is not None else None,
                    "ultima_baja": r[3].strftime("%d/%m/%Y %H:%M") if r[3] else "",
                    "bateria_actual": None,
                    "en_vivo_bajo": False,
                })
                item["bateria_actual"] = int(r[1]) if r[1] is not None else None
                item["en_vivo_bajo"] = True
                if item["bat_min"] is None or (item["bateria_actual"] is not None and item["bateria_actual"] < item["bat_min"]):
                    item["bat_min"] = item["bateria_actual"]

            for eid, info in por_emp.items():
                if eid in emp_con_pb:
                    continue
                if info["dias_baja"] < 2 and not info["en_vivo_bajo"]:
                    continue
                emp = emp_map.get(eid)
                if not emp or (emp.estado or "ACTIVO").upper() != "ACTIVO":
                    continue
                candidatos.append({
                    "empleado_id": eid,
                    "colaborador": _nombre_empleado(emp),
                    "dni": emp.dni or "",
                    "area": emp.area or "",
                    "equipo_actual": emp_cel_txt.get(eid, ""),
                    "dias_bateria_baja": info["dias_baja"],
                    "bateria_min": info["bat_min"],
                    "bateria_actual": info["bateria_actual"],
                    "en_vivo_bajo": info["en_vivo_bajo"],
                    "ultima_alerta": info["ultima_baja"],
                })

            candidatos.sort(key=lambda x: (
                0 if x["en_vivo_bajo"] else 1,
                -(x["dias_bateria_baja"] or 0),
                x["bateria_min"] if x["bateria_min"] is not None else 99,
            ))
            candidatos = candidatos[:12]
        except Exception as e_pb:
            log.warning("[EQUIPOS_MOVILES] Error calculando candidatos Power Bank: %s", e_pb)
            try:
                db.session.rollback()
            except Exception:
                pass
        return candidatos

    def _correos_por_equipo():
        mapa = defaultdict(list)
        try:
            for c in EmCorreo.query.filter(EmCorreo.equipo_id.isnot(None)).order_by(EmCorreo.id.asc()).all():
                mapa[c.equipo_id].append({
                    "id": c.id,
                    "correo": c.correo,
                    "estado": c.estado,
                })
        except Exception:
            pass
        return mapa

    def _registrar_mov_recurso(tipo_rec, recurso_id, accion, eq_orig_id=None, eq_dest_id=None,
                               emp_orig_id=None, emp_dest_id=None, tit_orig=None, tit_dest=None,
                               fecha_mov=None, motivo="", usuario_txt=""):
        try:
            mov = EmRecursoHistorial(
                tipo_recurso=tipo_rec,
                recurso_id=int(recurso_id),
                accion=accion,
                equipo_origen_id=eq_orig_id,
                equipo_destino_id=eq_dest_id,
                empleado_origen_id=emp_orig_id,
                empleado_destino_id=emp_dest_id,
                titular_origen=_norm_texto(tit_orig)[:180] or None,
                titular_destino=_norm_texto(tit_dest)[:180] or None,
                fecha_movimiento=fecha_mov or _hoy_lima(),
                motivo=_norm_texto(motivo)[:255] or None,
                usuario_registro=_norm_texto(usuario_txt)[:120] or None,
            )
            db.session.add(mov)
        except Exception as e_rh:
            log.warning("[EQUIPOS_MOVILES] No se pudo registrar historial de recurso: %s", e_rh)

    def _equipo_dict(eq, asig_map=None, emp_map=None, lin_map=None, inc_counts=None, tel_map=None, correos_map=None):
        asig = asig_map.get(eq.id) if asig_map else None
        titular = ""
        titular_dni = ""
        titular_area = ""
        titular_estado = ""
        empleado_id = None
        linea_id = None
        linea_num = ""
        correo_corp = ""
        if asig:
            empleado_id = asig.empleado_id
            emp = emp_map.get(asig.empleado_id) if (emp_map and asig.empleado_id) else None
            if emp:
                titular = _nombre_empleado(emp)
                titular_dni = emp.dni or asig.titular_dni or ""
                titular_area = emp.area or asig.titular_area or ""
                titular_estado = (emp.estado or "ACTIVO").upper()
            else:
                titular = asig.titular_externo or ""
                titular_dni = asig.titular_dni or ""
                titular_area = asig.titular_area or ""
                titular_estado = "EXTERNO" if asig.es_externo else ""
            if asig.linea_id and lin_map and asig.linea_id in lin_map:
                lin = lin_map[asig.linea_id]
                linea_id = lin.id
                linea_num = lin.numero
                correo_corp = lin.correo_corporativo or ""

        correos_eq = correos_map.get(eq.id, []) if correos_map else []
        if correos_eq and not correo_corp:
            correo_corp = correos_eq[0]["correo"]

        serie_up = (eq.numero_serie or "").strip().upper()
        alerta_serie = serie_up in SERIES_GENERICAS_CONOCIDAS
        alerta_cesado = bool(asig and asig.estado == "ACTIVA" and titular_estado and titular_estado != "ACTIVO" and titular_estado != "EXTERNO")

        mon = None
        alerta_discrepancia = False
        alerta_gps_inactivo = False
        if tel_map and eq.tipo == "CELULAR" and empleado_id and empleado_id in tel_map:
            mon = tel_map[empleado_id]
            alerta_discrepancia = _hay_discrepancia_marca(eq.marca, mon.get("modelo_app") or mon.get("vinculo_modelo"))
            if mon.get("activo_24h") and (alerta_cesado or eq.estado in ("ROBADO", "PERDIDO", "DISPONIBLE", "DE_BAJA")):
                alerta_gps_inactivo = True

        return {
            "id": eq.id,
            "codigo_interno": eq.codigo_interno or f"EQ-{eq.id:04d}",
            "tipo": eq.tipo,
            "marca": eq.marca,
            "modelo": eq.modelo,
            "marca_modelo": f"{eq.marca} {eq.modelo}".strip(),
            "especificaciones": eq.especificaciones or "",
            "imei1": eq.imei1 or "",
            "imei2": eq.imei2 or "",
            "numero_serie": eq.numero_serie or "",
            "condicion": eq.condicion,
            "estado": eq.estado,
            "valor_referencial": float(eq.valor_referencial) if eq.valor_referencial is not None else None,
            "fecha_compra": eq.fecha_compra.isoformat() if eq.fecha_compra else "",
            "proveedor_compra": eq.proveedor_compra or "",
            "cargador_marca": eq.cargador_marca or "",
            "cargador_serie": eq.cargador_serie or "",
            "observaciones": eq.observaciones or "",
            "asignacion_activa_id": asig.id if asig else None,
            "asignacion_estado": asig.estado if asig else None,
            "fecha_entrega_actual": asig.fecha_entrega.isoformat() if asig and asig.fecha_entrega else "",
            "empleado_id": empleado_id,
            "titular": titular,
            "titular_dni": titular_dni,
            "titular_area": titular_area,
            "titular_estado": titular_estado,
            "linea_id": linea_id,
            "linea_numero": linea_num,
            "correo_corporativo": correo_corp,
            "correos_activos": correos_eq,
            "incidencias_count": inc_counts.get(eq.id, 0) if inc_counts else 0,
            "alerta_serie_generica": alerta_serie,
            "alerta_cesado_sin_devolver": alerta_cesado,
            "monitoreo": mon,
            "alerta_discrepancia_modelo": alerta_discrepancia,
            "alerta_gps_inactivo": alerta_gps_inactivo,
        }

    def _asig_dict(a, eq_map, emp_map, lin_map, doc_counts=None, docs_by_asig=None, correos_map=None):
        eq = eq_map.get(a.equipo_id)
        eq_ant = eq_map.get(a.equipo_anterior_id) if a.equipo_anterior_id else None
        emp = emp_map.get(a.empleado_id) if a.empleado_id else None
        lin = lin_map.get(a.linea_id) if a.linea_id else None
        titular = _nombre_empleado(emp) if emp else (a.titular_externo or "")
        dni = (emp.dni if emp else a.titular_dni) or ""
        cargo = (emp.cargo if emp else a.titular_cargo) or ""
        area = (emp.area if emp else a.titular_area) or ""
        est_emp = (emp.estado or "ACTIVO").upper() if emp else ("EXTERNO" if a.es_externo else "")
        docs_list = docs_by_asig.get(a.id, []) if docs_by_asig is not None else []
        d_cnt = len(docs_list) if docs_by_asig is not None else (doc_counts.get(a.id, 0) if doc_counts else 0)
        correos_eq = correos_map.get(a.equipo_id, []) if correos_map else []
        return {
            "id": a.id,
            "codigo_acta": a.codigo_acta or f"ACT-{a.id:04d}",
            "lote_acta": a.lote_acta or "",
            "tipo_movimiento": a.tipo_movimiento,
            "estado": a.estado,
            "orden_trazabilidad": a.orden_trazabilidad,
            "equipo_id": a.equipo_id,
            "equipo_codigo": eq.codigo_interno if eq else "",
            "equipo_tipo": eq.tipo if eq else "CELULAR",
            "equipo_estado": eq.estado if eq else "",
            "equipo_marca_modelo": f"{eq.marca} {eq.modelo}".strip() if eq else "",
            "equipo_imei": " / ".join(x for x in (eq.imei1, eq.imei2) if x) if eq else "",
            "equipo_serie": (eq.numero_serie or "") if eq else "",
            "equipo_valor_referencial": float(eq.valor_referencial or 0) if eq else 0.0,
            "equipo_anterior_id": a.equipo_anterior_id,
            "equipo_anterior_desc": f"{eq_ant.marca} {eq_ant.modelo} ({eq_ant.imei1 or eq_ant.numero_serie or ''})".strip() if eq_ant else "",
            "linea_id": a.linea_id,
            "linea_numero": lin.numero if lin else "",
            "operador": lin.operador if lin else "",
            "correo_corporativo": (correos_eq[0]["correo"] if correos_eq else (lin.correo_corporativo if lin else "")),
            "correos_activos": correos_eq,
            "empleado_id": a.empleado_id,
            "es_externo": bool(a.es_externo),
            "colaborador": titular,
            "dni": dni,
            "cargo": cargo,
            "area": area,
            "empleado_estado": est_emp,
            "alerta_cesado": bool(a.estado == "ACTIVA" and est_emp not in ("", "ACTIVO", "EXTERNO")),
            "fecha_entrega": a.fecha_entrega.isoformat() if a.fecha_entrega else "",
            "fecha_devolucion": a.fecha_devolucion.isoformat() if a.fecha_devolucion else "",
            "fecha_vac_inicio": a.fecha_vac_inicio.isoformat() if a.fecha_vac_inicio else "",
            "fecha_vac_fin": a.fecha_vac_fin.isoformat() if a.fecha_vac_fin else "",
            "condicion_entrega": a.condicion_entrega or "",
            "condicion_devolucion": a.condicion_devolucion or "",
            "accesorios_texto": _accesorios_a_texto(a.accesorios_json),
            "accesorios": json.loads(a.accesorios_json) if a.accesorios_json else {},
            "cargador_marca": a.cargador_marca or "",
            "cargador_serie": a.cargador_serie or "",
            "declaracion_jurada_firmada": bool(a.declaracion_jurada_firmada),
            "declaracion_jurada_fecha": a.declaracion_jurada_fecha.isoformat() if a.declaracion_jurada_fecha else "",
            "motivo": a.motivo or "",
            "observaciones": a.observaciones or "",
            "usuario_registro": a.usuario_registro or "",
            "docs_count": d_cnt,
            "documentos": docs_list,
        }

    def _inc_dict(inc, eq_map, emp_map, lin_map, docs_by_inc=None):
        eq = eq_map.get(inc.equipo_id)
        emp = emp_map.get(inc.empleado_id) if inc.empleado_id else None
        lin = lin_map.get(inc.linea_id) if inc.linea_id else None
        colab = _nombre_empleado(emp) if emp else (inc.titular_nombre or "")
        docs = docs_by_inc.get(inc.id, []) if docs_by_inc else []
        return {
            "id": inc.id,
            "codigo_incidencia": inc.codigo_incidencia or f"INC-{inc.id:04d}",
            "tipo": inc.tipo,
            "subtipo_dano": inc.subtipo_dano or "",
            "estado": inc.estado,
            "paso_actual": inc.paso_actual,
            "equipo_id": inc.equipo_id,
            "equipo_tipo": eq.tipo if eq else "CELULAR",
            "equipo_codigo": eq.codigo_interno if eq else "",
            "equipo_marca_modelo": f"{eq.marca} {eq.modelo}".strip() if eq else "",
            "equipo_imei": " / ".join(x for x in (eq.imei1, eq.imei2) if x) if eq else "",
            "equipo_serie": (eq.numero_serie or "") if eq else "",
            "linea_id": inc.linea_id,
            "linea_numero": lin.numero if lin else "",
            "asignacion_id": inc.asignacion_id,
            "empleado_id": inc.empleado_id,
            "colaborador": colab,
            "dni": (emp.dni if emp else inc.titular_dni) or "",
            "area": (emp.area if emp else inc.titular_area) or "",
            "cargo": (emp.cargo if emp else inc.titular_cargo) or "",
            "supervisor_nombre": inc.supervisor_nombre or "",
            "fecha_incidente": inc.fecha_incidente.isoformat() if inc.fecha_incidente else "",
            "hora_incidente": inc.hora_incidente or "",
            "fecha_reporte": inc.fecha_reporte.isoformat() if inc.fecha_reporte else "",
            "lugar_hechos": inc.lugar_hechos or "",
            "distrito": inc.distrito or "",
            "ruta_asignada": inc.ruta_asignada or "",
            "zona_asignada": inc.zona_asignada or "",
            "equipo_operativo": inc.equipo_operativo or "NO",
            "accesorios_afectados": inc.accesorios_afectados or "",
            "descripcion_hechos": inc.descripcion_hechos or "",
            "acciones_colaborador": inc.acciones_colaborador or "",
            "correo_formal_enviado": bool(inc.correo_formal_enviado),
            "correo_formal_fecha": inc.correo_formal_fecha.isoformat() if inc.correo_formal_fecha else "",
            "denuncia_policial": inc.denuncia_policial or "NO_APLICA",
            "nro_denuncia_comisaria": inc.nro_denuncia_comisaria or "",
            "bloqueo_linea": inc.bloqueo_linea or "N/A",
            "bloqueo_linea_fecha": inc.bloqueo_linea_fecha or "",
            "bloqueo_linea_resp": inc.bloqueo_linea_resp or "",
            "bloqueo_imei": inc.bloqueo_imei or "N/A",
            "bloqueo_imei_fecha": inc.bloqueo_imei_fecha or "",
            "bloqueo_imei_resp": inc.bloqueo_imei_resp or "",
            "recepcion_pantalla": inc.recepcion_pantalla or "",
            "recepcion_tactil": inc.recepcion_tactil or "",
            "recepcion_enciende": inc.recepcion_enciende or "",
            "recepcion_bateria": inc.recepcion_bateria or "",
            "soporte_fecha_envio": inc.soporte_fecha_envio.isoformat() if inc.soporte_fecha_envio else "",
            "soporte_proveedor": inc.soporte_proveedor or "",
            "soporte_diagnostico": inc.soporte_diagnostico or "",
            "soporte_reparacion": inc.soporte_reparacion or "",
            "soporte_repuestos": inc.soporte_repuestos or "",
            "soporte_costo": float(inc.soporte_costo) if inc.soporte_costo is not None else None,
            "soporte_fecha_retorno": inc.soporte_fecha_retorno.isoformat() if inc.soporte_fecha_retorno else "",
            "soporte_estado_final": inc.soporte_estado_final or "PENDIENTE",
            "conformidad_enciende": inc.conformidad_enciende or "",
            "conformidad_pantalla": inc.conformidad_pantalla or "",
            "conformidad_tactil": inc.conformidad_tactil or "",
            "conformidad_llamada": inc.conformidad_llamada or "",
            "soporte_fecha_entrega": inc.soporte_fecha_entrega.isoformat() if inc.soporte_fecha_entrega else "",
            "intervencion_tipo": inc.intervencion_tipo or "",
            "intervencion_lugar": inc.intervencion_lugar or "",
            "intervencion_impactos": json.loads(inc.intervencion_impactos_json) if inc.intervencion_impactos_json else [],
            "intervencion_acciones": json.loads(inc.intervencion_acciones_json) if inc.intervencion_acciones_json else [],
            "informe_tecnico_ti": inc.informe_tecnico_ti or "",
            "hubo_negligencia": inc.hubo_negligencia or "PENDIENTE",
            "aplica_descuento": bool(inc.aplica_descuento),
            "monto_descuento": float(inc.monto_descuento) if inc.monto_descuento is not None else None,
            "cuotas_descuento": inc.cuotas_descuento or 1,
            "estado_descuento": inc.estado_descuento or "NO_APLICA",
            "fecha_descuento": inc.fecha_descuento.isoformat() if inc.fecha_descuento else "",
            "descuento_empleado_id": inc.descuento_empleado_id,
            "medida_disciplinaria": inc.medida_disciplinaria or "NINGUNA",
            "observacion_rrhh": inc.observacion_rrhh or "",
            "creado_por": inc.creado_por or "",
            "creado_en": inc.creado_en.strftime("%Y-%m-%d %H:%M") if inc.creado_en else "",
            "documentos": docs,
        }

    def _cargar_mapas():
        eqs = EmEquipo.query.all()
        lins = EmLinea.query.all()
        emps = Empleado.query.all()
        return (
            {e.id: e for e in eqs},
            {l.id: l for l in lins},
            {em.id_empleado: em for em in emps},
        )

    # =========================================================================
    # 1. RESUMEN / DASHBOARD
    # =========================================================================
    @app.route("/api/equipos_moviles/resumen", methods=["GET"])
    def em_resumen():
        _, err = _exigir("ver")
        if err:
            return err

        eq_map, lin_map, emp_map = _cargar_mapas()
        asigs_act = EmAsignacion.query.filter(EmAsignacion.estado.in_(["ACTIVA", "EN_VACACIONES"])).all()
        incs = EmIncidencia.query.all()

        celulares = [e for e in eq_map.values() if e.tipo == "CELULAR"]
        powerbanks = [e for e in eq_map.values() if e.tipo == "CARGADOR_PORTATIL"]
        otros = [e for e in eq_map.values() if e.tipo not in ("CELULAR", "CARGADOR_PORTATIL")]

        por_estado = defaultdict(int)
        series_genericas = 0
        for e in eq_map.values():
            por_estado[e.estado] += 1
            if (e.numero_serie or "").strip().upper() in SERIES_GENERICAS_CONOCIDAS:
                series_genericas += 1

        cesados_sin_devolver = []
        for a in asigs_act:
            if a.estado != "ACTIVA" or not a.empleado_id:
                continue
            emp = emp_map.get(a.empleado_id)
            if emp and (emp.estado or "ACTIVO").upper() != "ACTIVO":
                eq = eq_map.get(a.equipo_id)
                lin = lin_map.get(a.linea_id) if a.linea_id else None
                cesados_sin_devolver.append({
                    "asignacion_id": a.id,
                    "empleado_id": emp.id_empleado,
                    "colaborador": _nombre_empleado(emp),
                    "dni": emp.dni or "",
                    "area": emp.area or "",
                    "estado_empleado": emp.estado or "CESADO",
                    "fecha_cese": emp.fecha_cese.isoformat() if emp.fecha_cese else "",
                    "equipo_id": eq.id if eq else None,
                    "equipo": f"{eq.marca} {eq.modelo}".strip() if eq else "",
                    "tipo": eq.tipo if eq else "",
                    "imei_serie": (eq.imei1 or eq.numero_serie or "") if eq else "",
                    "linea": lin.numero if lin else "",
                })

        incs_abiertas = [i for i in incs if i.estado != "CERRADO"]
        costo_reparaciones = sum(float(i.soporte_costo or 0) for i in incs)
        desc_pendientes = [i for i in incs if i.aplica_descuento and i.estado_descuento == "PENDIENTE"]
        desc_aplicados = [i for i in incs if i.estado_descuento in ("EN_PLANILLA", "DESCONTADO")]
        monto_desc_pend = sum(float(i.monto_descuento or 0) for i in desc_pendientes)
        monto_desc_aplic = sum(float(i.monto_descuento or 0) for i in desc_aplicados)

        sin_dj = sum(1 for a in asigs_act if a.estado == "ACTIVA" and not a.declaracion_jurada_firmada)

        por_tipo_inc = defaultdict(int)
        for i in incs:
            por_tipo_inc[i.tipo] += 1

        por_marca = defaultdict(int)
        for e in celulares:
            por_marca[(e.marca or "OTRO").upper()] += 1

        # Integración 3 y 6: Auditoría POL-TI-001 (Monitoreo) y Candidatos a Power Bank
        tel_map = _telemetria_por_empleado()
        discrepancias_monitoreo = []
        vistos_disc = set()
        for a in asigs_act:
            if not a.empleado_id:
                continue
            eq = eq_map.get(a.equipo_id)
            if not eq or eq.tipo != "CELULAR":
                continue
            tel = tel_map.get(a.empleado_id)
            if not tel:
                continue
            emp = emp_map.get(a.empleado_id)
            emp_est = (emp.estado or "ACTIVO").upper() if emp else "ACTIVO"
            mod_app = tel.get("modelo_app") or tel.get("vinculo_modelo") or ""
            if _hay_discrepancia_marca(eq.marca, mod_app):
                key = ("MODELO", a.empleado_id, eq.id)
                if key not in vistos_disc:
                    vistos_disc.add(key)
                    discrepancias_monitoreo.append({
                        "tipo_alerta": "MODELO_DISTINTO",
                        "empleado_id": a.empleado_id,
                        "colaborador": _nombre_empleado(emp) if emp else (a.titular_externo or ""),
                        "dni": (emp.dni if emp else a.titular_dni) or "",
                        "area": (emp.area if emp else a.titular_area) or "",
                        "equipo_id": eq.id,
                        "equipo_codigo": eq.codigo_interno or "",
                        "equipo_asignado": f"{eq.marca} {eq.modelo}".strip(),
                        "modelo_app": mod_app,
                        "estado_gps": tel.get("estado") or "sin_senal",
                        "ultimo_contacto": tel.get("ultimo_contacto") or "",
                        "lat": tel.get("lat"),
                        "lon": tel.get("lon"),
                        "alerta_robo": bool(tel.get("alerta")),
                    })
            if tel.get("activo_24h") and (emp_est != "ACTIVO" or eq.estado in ("ROBADO", "PERDIDO", "DE_BAJA")):
                key = ("GPS_INACTIVO", a.empleado_id, eq.id)
                if key not in vistos_disc:
                    vistos_disc.add(key)
                    discrepancias_monitoreo.append({
                        "tipo_alerta": "GPS_EN_INACTIVO",
                        "empleado_id": a.empleado_id,
                        "colaborador": _nombre_empleado(emp) if emp else "",
                        "dni": (emp.dni if emp else a.titular_dni) or "",
                        "area": (emp.area if emp else a.titular_area) or "",
                        "equipo_id": eq.id,
                        "equipo_codigo": eq.codigo_interno or "",
                        "equipo_asignado": f"{eq.marca} {eq.modelo}".strip(),
                        "modelo_app": mod_app,
                        "estado_equipo": eq.estado,
                        "estado_empleado": emp_est,
                        "estado_gps": tel.get("estado") or "sin_senal",
                        "ultimo_contacto": tel.get("ultimo_contacto") or "",
                        "lat": tel.get("lat"),
                        "lon": tel.get("lon"),
                        "alerta_robo": bool(tel.get("alerta")),
                    })

        # También verificar incidencias ROBO/PERDIDA abiertas cuyo colaborador siga transmitiendo GPS en últimas 24h
        for i in incs_abiertas:
            if i.tipo not in ("ROBO", "PERDIDA") or not i.empleado_id:
                continue
            tel = tel_map.get(i.empleado_id)
            if not tel or not tel.get("activo_24h"):
                continue
            eq = eq_map.get(i.equipo_id)
            key = ("GPS_ROBO", i.empleado_id, i.equipo_id)
            if key not in vistos_disc:
                vistos_disc.add(key)
                emp = emp_map.get(i.empleado_id)
                discrepancias_monitoreo.append({
                    "tipo_alerta": "GPS_EN_ROBO",
                    "empleado_id": i.empleado_id,
                    "colaborador": _nombre_empleado(emp) if emp else (i.titular_nombre or ""),
                    "dni": (emp.dni if emp else i.titular_dni) or "",
                    "area": (emp.area if emp else i.titular_area) or "",
                    "equipo_id": i.equipo_id,
                    "equipo_codigo": eq.codigo_interno if eq else "",
                    "equipo_asignado": f"{eq.marca} {eq.modelo}".strip() if eq else "",
                    "modelo_app": tel.get("modelo_app") or "",
                    "estado_equipo": eq.estado if eq else i.tipo,
                    "estado_gps": tel.get("estado") or "sin_senal",
                    "ultimo_contacto": tel.get("ultimo_contacto") or "",
                    "lat": tel.get("lat"),
                    "lon": tel.get("lon"),
                    "alerta_robo": bool(tel.get("alerta")),
                    "incidencia_codigo": i.codigo_incidencia or "",
                })

        equipos_en_modo_robo = sum(1 for t in tel_map.values() if t.get("alerta"))
        candidatos_pb = _candidatos_powerbank(emp_map, asigs_act, eq_map)

        return jsonify({
            "kpis": {
                "total_equipos": len(eq_map),
                "celulares_total": len(celulares),
                "celulares_asignados": sum(1 for e in celulares if e.estado == "ASIGNADO"),
                "celulares_disponibles": sum(1 for e in celulares if e.estado == "DISPONIBLE"),
                "celulares_soporte": sum(1 for e in celulares if e.estado == "EN_SOPORTE"),
                "celulares_vacaciones": sum(1 for e in eq_map.values() if e.estado == "EN_CUSTODIA_VACACIONES"),
                "celulares_robados_perdidos": sum(1 for e in eq_map.values() if e.estado in ("ROBADO", "PERDIDO")),
                "powerbanks_total": len(powerbanks),
                "powerbanks_asignados": sum(1 for e in powerbanks if e.estado == "ASIGNADO"),
                "powerbanks_disponibles": sum(1 for e in powerbanks if e.estado == "DISPONIBLE"),
                "otros_total": len(otros),
                "lineas_total": len(lin_map),
                "lineas_asignadas": sum(1 for l in lin_map.values() if l.estado == "ASIGNADA"),
                "lineas_bloqueadas": sum(1 for l in lin_map.values() if l.estado == "BLOQUEADA"),
                "incidencias_total": len(incs),
                "incidencias_abiertas": len(incs_abiertas),
                "costo_reparaciones": round(costo_reparaciones, 2),
                "descuentos_pendientes_count": len(desc_pendientes),
                "descuentos_pendientes_monto": round(monto_desc_pend, 2),
                "descuentos_aplicados_count": len(desc_aplicados),
                "descuentos_aplicados_monto": round(monto_desc_aplic, 2),
                "alertas_cesados_count": len(cesados_sin_devolver),
                "alertas_series_genericas": series_genericas,
                "asignaciones_sin_dj": sin_dj,
                "alertas_discrepancias_count": len(discrepancias_monitoreo),
                "candidatos_powerbank_count": len(candidatos_pb),
                "equipos_en_modo_robo": equipos_en_modo_robo,
            },
            "por_estado": dict(por_estado),
            "por_tipo_incidencia": dict(por_tipo_inc),
            "por_marca_celular": sorted(por_marca.items(), key=lambda x: -x[1])[:8],
            "cesados_sin_devolver": cesados_sin_devolver,
            "discrepancias_monitoreo": discrepancias_monitoreo,
            "candidatos_powerbank": candidatos_pb,
        })

    # =========================================================================
    # 2. INVENTARIO DE EQUIPOS (Celulares, Power Banks, Otros TI)
    # =========================================================================
    @app.route("/api/equipos_moviles/equipos", methods=["GET"])
    def em_listar_equipos():
        _, err = _exigir("ver")
        if err:
            return err
        tipo = (request.args.get("tipo") or "").strip().upper()
        estado = (request.args.get("estado") or "").strip().upper()
        q = (request.args.get("q") or "").strip().lower()
        solo_alerta = request.args.get("solo_alerta") == "1"

        eq_map, lin_map, emp_map = _cargar_mapas()
        asigs_act = EmAsignacion.query.filter(EmAsignacion.estado.in_(["ACTIVA", "EN_VACACIONES"])).order_by(EmAsignacion.id.desc()).all()
        asig_por_eq = {}
        for a in asigs_act:
            if a.equipo_id not in asig_por_eq:
                asig_por_eq[a.equipo_id] = a

        # Último titular histórico (útil para mostrar quién tenía un equipo ROBADO/PERDIDO/EN_SOPORTE/DE_BAJA)
        ult_asig_por_eq = {}
        for a in EmAsignacion.query.order_by(EmAsignacion.id.desc()).all():
            if a.equipo_id not in ult_asig_por_eq:
                ult_asig_por_eq[a.equipo_id] = a

        inc_counts = defaultdict(int)
        for row in db.session.query(EmIncidencia.equipo_id, db.func.count(EmIncidencia.id)).group_by(EmIncidencia.equipo_id).all():
            inc_counts[row[0]] = row[1]

        emp_ids_act = [a.empleado_id for a in asig_por_eq.values() if a.empleado_id]
        tel_map = _telemetria_por_empleado(emp_ids_act)
        correos_map = _correos_por_equipo()

        res = []
        for eq in sorted(eq_map.values(), key=lambda x: x.id, reverse=True):
            if tipo and eq.tipo != tipo:
                continue
            if estado and eq.estado != estado:
                continue
            # Nunca ofrecer como DISPONIBLE un equipo que tenga una asignación ACTIVA o EN_VACACIONES
            if estado == "DISPONIBLE" and eq.id in asig_por_eq:
                continue
            d = _equipo_dict(eq, asig_por_eq, emp_map, lin_map, inc_counts, tel_map, correos_map)
            if not d["titular"] and eq.id in ult_asig_por_eq:
                ua = ult_asig_por_eq[eq.id]
                u_emp = emp_map.get(ua.empleado_id) if ua.empleado_id else None
                d["ultimo_titular"] = _nombre_empleado(u_emp) if u_emp else (ua.titular_externo or "")
                d["ultimo_titular_fecha"] = (ua.fecha_devolucion or ua.fecha_entrega).isoformat() if (ua.fecha_devolucion or ua.fecha_entrega) else ""
            else:
                d["ultimo_titular"] = ""
                d["ultimo_titular_fecha"] = ""
            if solo_alerta and not (
                d["alerta_serie_generica"]
                or d["alerta_cesado_sin_devolver"]
                or d["alerta_discrepancia_modelo"]
                or d["alerta_gps_inactivo"]
            ):
                continue
            if q:
                mon_mod = (d.get("monitoreo") or {}).get("modelo_app") or ""
                blob = " ".join([
                    d["codigo_interno"], d["marca_modelo"], d["imei1"], d["imei2"],
                    d["numero_serie"], d["titular"], d["titular_dni"], d["linea_numero"],
                    d["titular_area"], d["correo_corporativo"], mon_mod,
                ]).lower()
                if q not in blob:
                    continue
            res.append(d)
        return jsonify({"equipos": res, "total": len(res)})

    @app.route("/api/equipos_moviles/equipos", methods=["POST"])
    def em_crear_equipo():
        u, err = _exigir("gestionar")
        if err:
            return err
        data = request.get_json(silent=True) or {}
        tipo = (data.get("tipo") or "CELULAR").strip().upper()
        marca = _norm_texto(data.get("marca")).upper()
        modelo = _norm_texto(data.get("modelo")).upper()
        if not marca or not modelo:
            return jsonify({"error": "Marca y modelo son obligatorios"}), 400

        imei1 = re.sub(r"\s+", "", str(data.get("imei1") or "")) or None
        imei2 = re.sub(r"\s+", "", str(data.get("imei2") or "")) or None
        serie = _norm_texto(data.get("numero_serie")) or None

        if imei1:
            dup = EmEquipo.query.filter((EmEquipo.imei1 == imei1) | (EmEquipo.imei2 == imei1)).first()
            if dup:
                return jsonify({"error": f"El IMEI {imei1} ya está registrado en el equipo {dup.codigo_interno} ({dup.marca} {dup.modelo})"}), 409

        eq = EmEquipo(
            codigo_interno=_norm_texto(data.get("codigo_interno")) or _siguiente_codigo_equipo(tipo),
            tipo=tipo,
            marca=marca,
            modelo=modelo,
            especificaciones=_norm_texto(data.get("especificaciones")) or None,
            imei1=imei1,
            imei2=imei2,
            numero_serie=serie,
            condicion=(data.get("condicion") or "NUEVO").strip().upper(),
            estado=(data.get("estado") or "DISPONIBLE").strip().upper(),
            valor_referencial=_parse_decimal(data.get("valor_referencial")),
            fecha_compra=_parse_date(data.get("fecha_compra")),
            proveedor_compra=_norm_texto(data.get("proveedor_compra")) or None,
            cargador_marca=_norm_texto(data.get("cargador_marca")).upper() or None,
            cargador_serie=_norm_texto(data.get("cargador_serie")) or None,
            observaciones=_norm_texto(data.get("observaciones")) or None,
            creado_por=_nombre_usuario(u),
        )
        db.session.add(eq)
        db.session.commit()
        return jsonify({"ok": True, "equipo": _equipo_dict(eq)}), 201

    @app.route("/api/equipos_moviles/equipos/<int:equipo_id>", methods=["PUT"])
    def em_editar_equipo(equipo_id):
        _, err = _exigir("gestionar")
        if err:
            return err
        eq = EmEquipo.query.get(equipo_id)
        if not eq:
            return jsonify({"error": "Equipo no encontrado"}), 404
        data = request.get_json(silent=True) or {}
        if "tipo" in data:
            eq.tipo = (data["tipo"] or eq.tipo).strip().upper()
        if "marca" in data:
            eq.marca = _norm_texto(data["marca"]).upper()
        if "modelo" in data:
            eq.modelo = _norm_texto(data["modelo"]).upper()
        if "especificaciones" in data:
            eq.especificaciones = _norm_texto(data["especificaciones"]) or None
        if "imei1" in data:
            nv = re.sub(r"\s+", "", str(data["imei1"] or "")) or None
            if nv and nv != eq.imei1:
                dup = EmEquipo.query.filter(EmEquipo.id != eq.id, (EmEquipo.imei1 == nv) | (EmEquipo.imei2 == nv)).first()
                if dup:
                    return jsonify({"error": f"El IMEI {nv} ya pertenece a {dup.codigo_interno}"}), 409
            eq.imei1 = nv
        if "imei2" in data:
            eq.imei2 = re.sub(r"\s+", "", str(data["imei2"] or "")) or None
        if "numero_serie" in data:
            eq.numero_serie = _norm_texto(data["numero_serie"]) or None
        if "condicion" in data and data["condicion"]:
            eq.condicion = str(data["condicion"]).strip().upper()
        if "estado" in data and data["estado"]:
            eq.estado = str(data["estado"]).strip().upper()
        if "valor_referencial" in data:
            eq.valor_referencial = _parse_decimal(data["valor_referencial"])
        if "fecha_compra" in data:
            eq.fecha_compra = _parse_date(data["fecha_compra"])
        if "proveedor_compra" in data:
            eq.proveedor_compra = _norm_texto(data["proveedor_compra"]) or None
        if "cargador_marca" in data:
            eq.cargador_marca = _norm_texto(data["cargador_marca"]).upper() or None
        if "cargador_serie" in data:
            eq.cargador_serie = _norm_texto(data["cargador_serie"]) or None
        if "observaciones" in data:
            eq.observaciones = _norm_texto(data["observaciones"]) or None
        eq.actualizado_en = _ahora_lima()
        db.session.commit()
        return jsonify({"ok": True, "equipo": _equipo_dict(eq)})

    @app.route("/api/equipos_moviles/equipos/<int:equipo_id>", methods=["DELETE"])
    def em_eliminar_equipo(equipo_id):
        _, err = _exigir("gestionar")
        if err:
            return err
        eq = EmEquipo.query.get(equipo_id)
        if not eq:
            return jsonify({"error": "Equipo no encontrado"}), 404
        tiene_asig = EmAsignacion.query.filter(
            (EmAsignacion.equipo_id == equipo_id) | (EmAsignacion.equipo_anterior_id == equipo_id)
        ).first()
        tiene_inc = EmIncidencia.query.filter_by(equipo_id=equipo_id).first()
        if tiene_asig or tiene_inc:
            eq.estado = "DE_BAJA"
            eq.actualizado_en = _ahora_lima()
            db.session.commit()
            return jsonify({"ok": True, "accion": "baja", "mensaje": "El equipo tiene historial; se marcó como DE_BAJA para preservar la trazabilidad."})
        db.session.delete(eq)
        db.session.commit()
        return jsonify({"ok": True, "accion": "eliminado", "mensaje": "Equipo eliminado."})

    @app.route("/api/equipos_moviles/equipos/<int:equipo_id>/historial", methods=["GET"])
    def em_historial_equipo(equipo_id):
        _, err = _exigir("ver")
        if err:
            return err
        eq = EmEquipo.query.get(equipo_id)
        if not eq:
            return jsonify({"error": "Equipo no encontrado"}), 404
        eq_map, lin_map, emp_map = _cargar_mapas()
        asigs = EmAsignacion.query.filter(
            (EmAsignacion.equipo_id == equipo_id) | (EmAsignacion.equipo_anterior_id == equipo_id)
        ).order_by(EmAsignacion.fecha_entrega.desc(), EmAsignacion.id.desc()).all()
        incs = EmIncidencia.query.filter_by(equipo_id=equipo_id).order_by(EmIncidencia.fecha_incidente.desc(), EmIncidencia.id.desc()).all()
        docs = EmDocumento.query.filter_by(equipo_id=equipo_id).order_by(EmDocumento.id.desc()).all()
        asig_act = next((a for a in asigs if a.equipo_id == equipo_id and a.estado in ("ACTIVA", "EN_VACACIONES")), None)
        correos_map = _correos_por_equipo()
        movs_rec = EmRecursoHistorial.query.filter(
            (EmRecursoHistorial.equipo_origen_id == equipo_id) | (EmRecursoHistorial.equipo_destino_id == equipo_id)
        ).order_by(EmRecursoHistorial.fecha_movimiento.desc(), EmRecursoHistorial.id.desc()).limit(30).all()
        cor_ids = {m.recurso_id for m in movs_rec if m.tipo_recurso == "CORREO"}
        cor_map = {c.id: c.correo for c in EmCorreo.query.filter(EmCorreo.id.in_(cor_ids)).all()} if cor_ids else {}
        return jsonify({
            "equipo": _equipo_dict(eq, {eq.id: asig_act} if asig_act else {}, emp_map, lin_map, {eq.id: len(incs)}, correos_map=correos_map),
            "asignaciones": [_asig_dict(a, eq_map, emp_map, lin_map, correos_map=correos_map) for a in asigs],
            "incidencias": [_inc_dict(i, eq_map, emp_map, lin_map) for i in incs],
            "movimientos_recursos": [{
                "id": m.id,
                "tipo_recurso": m.tipo_recurso,
                "recurso_label": (lin_map[m.recurso_id].numero if m.tipo_recurso == "LINEA" and m.recurso_id in lin_map else cor_map.get(m.recurso_id, f"#{m.recurso_id}")),
                "accion": m.accion,
                "fecha": m.fecha_movimiento.isoformat() if m.fecha_movimiento else "",
                "direccion": "INGRESÓ" if m.equipo_destino_id == equipo_id else "SALIÓ",
                "motivo": m.motivo or "",
                "usuario": m.usuario_registro or "",
            } for m in movs_rec],
            "documentos": [{
                "id": d.id, "tipo_documento": d.tipo_documento, "nombre_original": d.nombre_original,
                "descripcion": d.descripcion or "", "subido_por": d.subido_por or "",
                "creado_en": d.creado_en.strftime("%d/%m/%Y %H:%M") if d.creado_en else "",
                "url": f"/api/equipos_moviles/documentos/{d.id}/archivo",
            } for d in docs],
        })

    # =========================================================================
    # 3. LÍNEAS EMPRESARIALES / CHIPS Y CORREOS CORPORATIVOS
    # =========================================================================
    @app.route("/api/equipos_moviles/lineas", methods=["GET"])
    def em_listar_lineas():
        _, err = _exigir("ver")
        if err:
            return err
        estado = (request.args.get("estado") or "").strip().upper()
        q = (request.args.get("q") or "").strip().lower()
        eq_map, lin_map, emp_map = _cargar_mapas()
        asigs_act = EmAsignacion.query.filter(EmAsignacion.estado.in_(["ACTIVA", "EN_VACACIONES"]), EmAsignacion.linea_id.isnot(None)).all()
        asig_por_lin = {a.linea_id: a for a in asigs_act}
        mov_counts = defaultdict(int)
        for row in db.session.query(EmRecursoHistorial.recurso_id, db.func.count(EmRecursoHistorial.id)).filter(EmRecursoHistorial.tipo_recurso == "LINEA").group_by(EmRecursoHistorial.recurso_id).all():
            mov_counts[row[0]] = row[1]

        out = []
        for l in sorted(lin_map.values(), key=lambda x: x.id, reverse=True):
            if estado and l.estado != estado:
                continue
            a = asig_por_lin.get(l.id)
            titular = ""
            eq_txt = ""
            eq_id = None
            eq_cod = ""
            eq_imei = ""
            eq_est = ""
            if a:
                emp = emp_map.get(a.empleado_id) if a.empleado_id else None
                titular = _nombre_empleado(emp) if emp else (a.titular_externo or "")
                eq = eq_map.get(a.equipo_id)
                if eq:
                    eq_id = eq.id
                    eq_cod = eq.codigo_interno or ""
                    eq_txt = f"{eq.marca} {eq.modelo}".strip()
                    eq_imei = eq.imei1 or eq.numero_serie or ""
                    eq_est = eq.estado or ""
            item = {
                "id": l.id,
                "numero": l.numero,
                "iccid": l.iccid or "",
                "operador": l.operador,
                "plan": l.plan or "",
                "estado": l.estado,
                "correo_corporativo": l.correo_corporativo or "",
                "observaciones": l.observaciones or "",
                "titular": titular,
                "equipo_id": eq_id,
                "equipo_codigo": eq_cod,
                "equipo": eq_txt,
                "equipo_imei": eq_imei,
                "equipo_estado": eq_est,
                "asignacion_id": a.id if a else None,
                "movimientos_count": mov_counts.get(l.id, 0),
            }
            if q and q not in f"{item['numero']} {item['iccid']} {item['correo_corporativo']} {item['titular']} {item['equipo']} {item['operador']}".lower():
                continue
            out.append(item)
        return jsonify({"lineas": out, "total": len(out)})

    @app.route("/api/equipos_moviles/lineas", methods=["POST"])
    def em_crear_linea():
        _, err = _exigir("gestionar")
        if err:
            return err
        data = request.get_json(silent=True) or {}
        numero = re.sub(r"\D", "", str(data.get("numero") or ""))
        if len(numero) < 7:
            return jsonify({"error": "Ingrese un número de celular válido (9 dígitos)"}), 400
        if EmLinea.query.filter_by(numero=numero).first():
            return jsonify({"error": f"La línea {numero} ya existe"}), 409
        lin = EmLinea(
            numero=numero,
            iccid=re.sub(r"\s+", "", str(data.get("iccid") or "")) or None,
            operador=(data.get("operador") or "ENTEL").strip().upper(),
            plan=_norm_texto(data.get("plan")) or None,
            estado=(data.get("estado") or "DISPONIBLE").strip().upper(),
            correo_corporativo=_norm_texto(data.get("correo_corporativo")).lower() or None,
            observaciones=_norm_texto(data.get("observaciones")) or None,
        )
        db.session.add(lin)
        db.session.commit()
        return jsonify({"ok": True, "id": lin.id, "numero": lin.numero}), 201

    @app.route("/api/equipos_moviles/lineas/<int:linea_id>", methods=["PUT"])
    def em_editar_linea(linea_id):
        _, err = _exigir("gestionar")
        if err:
            return err
        lin = EmLinea.query.get(linea_id)
        if not lin:
            return jsonify({"error": "Línea no encontrada"}), 404
        data = request.get_json(silent=True) or {}
        if "numero" in data:
            num = re.sub(r"\D", "", str(data["numero"] or ""))
            if len(num) >= 7 and num != lin.numero:
                if EmLinea.query.filter(EmLinea.id != lin.id, EmLinea.numero == num).first():
                    return jsonify({"error": f"La línea {num} ya existe"}), 409
                lin.numero = num
        if "iccid" in data:
            lin.iccid = re.sub(r"\s+", "", str(data["iccid"] or "")) or None
        if "operador" in data and data["operador"]:
            lin.operador = str(data["operador"]).strip().upper()
        if "plan" in data:
            lin.plan = _norm_texto(data["plan"]) or None
        if "estado" in data and data["estado"]:
            lin.estado = str(data["estado"]).strip().upper()
        if "correo_corporativo" in data:
            lin.correo_corporativo = _norm_texto(data["correo_corporativo"]).lower() or None
        if "observaciones" in data:
            lin.observaciones = _norm_texto(data["observaciones"]) or None
        lin.actualizado_en = _ahora_lima()
        db.session.commit()
        return jsonify({"ok": True})

    @app.route("/api/equipos_moviles/lineas/<int:linea_id>/mover", methods=["POST"])
    def em_mover_linea(linea_id):
        """
        Mueve una línea / chip SIM de un celular a otro (ej. celular en reparación -> celular temporal/nuevo)
        o la libera a Disponible / Bloqueada, dejando registro en em_recurso_historial.
        """
        u, err = _exigir("gestionar")
        if err:
            return err
        lin = EmLinea.query.get(linea_id)
        if not lin:
            return jsonify({"error": "Línea no encontrada"}), 404
        data = request.get_json(silent=True) or {}
        accion = (data.get("accion") or "MOVER_A_EQUIPO").strip().upper()
        fecha_mov = _parse_date(data.get("fecha_movimiento")) or _hoy_lima()
        motivo = _norm_texto(data.get("motivo")) or "Traslado de línea / chip SIM"
        actor = _nombre_usuario(u)

        asig_orig = EmAsignacion.query.filter(
            EmAsignacion.linea_id == lin.id,
            EmAsignacion.estado.in_(["ACTIVA", "EN_VACACIONES"]),
        ).order_by(EmAsignacion.id.desc()).first()
        eq_orig_id = asig_orig.equipo_id if asig_orig else None
        emp_orig_id = asig_orig.empleado_id if asig_orig else None
        emp_o = Empleado.query.get(emp_orig_id) if emp_orig_id else None
        tit_orig = _nombre_empleado(emp_o) if emp_o else (asig_orig.titular_externo if asig_orig else "")

        if accion == "MOVER_A_EQUIPO":
            eq_dest_id = data.get("equipo_destino_id")
            if not eq_dest_id:
                return jsonify({"error": "Seleccione el celular destino donde se colocará la línea"}), 400
            eq_dest_id = int(eq_dest_id)
            if eq_orig_id and eq_dest_id == eq_orig_id:
                return jsonify({"error": "La línea ya se encuentra en ese celular"}), 400
            asig_dest = EmAsignacion.query.filter(
                EmAsignacion.equipo_id == eq_dest_id,
                EmAsignacion.estado.in_(["ACTIVA", "EN_VACACIONES"]),
            ).order_by(EmAsignacion.id.desc()).first()
            if not asig_dest:
                return jsonify({"error": "El celular destino no tiene una asignación activa. Entregue primero el celular a un colaborador o seleccione un celular en uso."}), 409

            # Quitar la línea del equipo origen (sin cerrar su asignación)
            if asig_orig:
                asig_orig.linea_id = None

            # Si el celular destino ya tenía otra línea distinta, liberarla y registrar su salida
            if asig_dest.linea_id and asig_dest.linea_id != lin.id:
                lin_prev = EmLinea.query.get(asig_dest.linea_id)
                if lin_prev:
                    lin_prev.estado = "DISPONIBLE"
                    lin_prev.actualizado_en = _ahora_lima()
                    emp_d_tmp = Empleado.query.get(asig_dest.empleado_id) if asig_dest.empleado_id else None
                    tit_d_tmp = _nombre_empleado(emp_d_tmp) if emp_d_tmp else (asig_dest.titular_externo or "")
                    _registrar_mov_recurso(
                        "LINEA", lin_prev.id, "LIBERADO",
                        eq_orig_id=eq_dest_id, emp_orig_id=asig_dest.empleado_id, tit_orig=tit_d_tmp,
                        fecha_mov=fecha_mov, motivo=f"Reemplazada por línea {lin.numero}", usuario_txt=actor,
                    )

            asig_dest.linea_id = lin.id
            lin.estado = "ASIGNADA"
            lin.actualizado_en = _ahora_lima()
            emp_d = Empleado.query.get(asig_dest.empleado_id) if asig_dest.empleado_id else None
            tit_dest = _nombre_empleado(emp_d) if emp_d else (asig_dest.titular_externo or "")
            _registrar_mov_recurso(
                "LINEA", lin.id, "TRASLADO" if eq_orig_id else "ASIGNADO",
                eq_orig_id=eq_orig_id, eq_dest_id=eq_dest_id,
                emp_orig_id=emp_orig_id, emp_dest_id=asig_dest.empleado_id,
                tit_orig=tit_orig, tit_dest=tit_dest,
                fecha_mov=fecha_mov, motivo=motivo, usuario_txt=actor,
            )
            db.session.commit()
            return jsonify({"ok": True, "estado": lin.estado, "equipo_destino_id": eq_dest_id})

        if accion in ("LIBERAR", "BLOQUEAR"):
            if asig_orig:
                asig_orig.linea_id = None
            lin.estado = "BLOQUEADA" if accion == "BLOQUEAR" else "DISPONIBLE"
            lin.actualizado_en = _ahora_lima()
            _registrar_mov_recurso(
                "LINEA", lin.id, "BLOQUEADO" if accion == "BLOQUEAR" else "LIBERADO",
                eq_orig_id=eq_orig_id, emp_orig_id=emp_orig_id, tit_orig=tit_orig,
                fecha_mov=fecha_mov, motivo=motivo, usuario_txt=actor,
            )
            db.session.commit()
            return jsonify({"ok": True, "estado": lin.estado})

        return jsonify({"error": "Acción no válida"}), 400

    @app.route("/api/equipos_moviles/lineas/<int:linea_id>/historial", methods=["GET"])
    def em_historial_linea(linea_id):
        _, err = _exigir("ver")
        if err:
            return err
        lin = EmLinea.query.get(linea_id)
        if not lin:
            return jsonify({"error": "Línea no encontrada"}), 404
        eq_map, _, emp_map = _cargar_mapas()
        movs = EmRecursoHistorial.query.filter_by(tipo_recurso="LINEA", recurso_id=linea_id).order_by(
            EmRecursoHistorial.fecha_movimiento.desc(), EmRecursoHistorial.id.desc()
        ).all()
        asigs = EmAsignacion.query.filter_by(linea_id=linea_id).order_by(EmAsignacion.fecha_entrega.desc(), EmAsignacion.id.desc()).all()

        def _eq_txt(eid):
            e = eq_map.get(eid) if eid else None
            return f"{e.codigo_interno} · {e.marca} {e.modelo} ({e.imei1 or e.numero_serie or ''})".strip() if e else ""

        return jsonify({
            "recurso": {"id": lin.id, "titulo": f"Línea {lin.numero}", "subtitulo": f"{lin.operador} {lin.iccid or ''}".strip(), "estado": lin.estado},
            "movimientos": [{
                "id": m.id, "accion": m.accion,
                "fecha": m.fecha_movimiento.isoformat() if m.fecha_movimiento else "",
                "equipo_origen": _eq_txt(m.equipo_origen_id),
                "equipo_destino": _eq_txt(m.equipo_destino_id),
                "titular_origen": m.titular_origen or "",
                "titular_destino": m.titular_destino or "",
                "motivo": m.motivo or "",
                "usuario": m.usuario_registro or "",
            } for m in movs],
            "asignaciones": [{
                "id": a.id, "codigo_acta": a.codigo_acta or f"ACT-{a.id:04d}",
                "estado": a.estado,
                "fecha_entrega": a.fecha_entrega.isoformat() if a.fecha_entrega else "",
                "fecha_devolucion": a.fecha_devolucion.isoformat() if a.fecha_devolucion else "",
                "equipo": _eq_txt(a.equipo_id),
                "titular": _nombre_empleado(emp_map.get(a.empleado_id)) if a.empleado_id and a.empleado_id in emp_map else (a.titular_externo or ""),
            } for a in asigs],
        })

    # --- CORREOS CORPORATIVOS (independientes de línea y celular) ---
    @app.route("/api/equipos_moviles/correos", methods=["GET"])
    def em_listar_correos():
        _, err = _exigir("ver")
        if err:
            return err
        estado = (request.args.get("estado") or "").strip().upper()
        eq_map, _, emp_map = _cargar_mapas()
        asigs_act = EmAsignacion.query.filter(EmAsignacion.estado.in_(["ACTIVA", "EN_VACACIONES"])).order_by(EmAsignacion.id.desc()).all()
        asig_por_eq = {}
        for a in asigs_act:
            if a.equipo_id not in asig_por_eq:
                asig_por_eq[a.equipo_id] = a
        mov_counts = defaultdict(int)
        for row in db.session.query(EmRecursoHistorial.recurso_id, db.func.count(EmRecursoHistorial.id)).filter(EmRecursoHistorial.tipo_recurso == "CORREO").group_by(EmRecursoHistorial.recurso_id).all():
            mov_counts[row[0]] = row[1]

        out = []
        for c in EmCorreo.query.order_by(EmCorreo.correo.asc()).all():
            if estado and c.estado != estado:
                continue
            eq = eq_map.get(c.equipo_id) if c.equipo_id else None
            titular = ""
            if c.equipo_id and c.equipo_id in asig_por_eq:
                a_eq = asig_por_eq[c.equipo_id]
                emp = emp_map.get(a_eq.empleado_id) if a_eq.empleado_id else None
                titular = _nombre_empleado(emp) if emp else (a_eq.titular_externo or "")
            elif c.empleado_id and c.empleado_id in emp_map:
                titular = _nombre_empleado(emp_map[c.empleado_id])
            else:
                titular = c.titular_nombre or ""
            out.append({
                "id": c.id,
                "correo": c.correo,
                "estado": c.estado,
                "equipo_id": c.equipo_id,
                "equipo_codigo": eq.codigo_interno if eq else "",
                "equipo": f"{eq.marca} {eq.modelo}".strip() if eq else "",
                "equipo_imei": (eq.imei1 or eq.numero_serie or "") if eq else "",
                "equipo_estado": eq.estado if eq else "",
                "empleado_id": c.empleado_id,
                "titular": titular,
                "observaciones": c.observaciones or "",
                "movimientos_count": mov_counts.get(c.id, 0),
                "actualizado_en": c.actualizado_en.strftime("%d/%m/%Y %H:%M") if c.actualizado_en else "",
            })
        return jsonify({"correos": out, "total": len(out)})

    @app.route("/api/equipos_moviles/correos", methods=["POST"])
    def em_crear_correo():
        u, err = _exigir("gestionar")
        if err:
            return err
        data = request.get_json(silent=True) or {}
        correo_txt = _norm_texto(data.get("correo")).lower()
        if not correo_txt or "@" not in correo_txt:
            return jsonify({"error": "Ingrese un correo corporativo válido"}), 400
        if EmCorreo.query.filter_by(correo=correo_txt).first():
            return jsonify({"error": f"El correo {correo_txt} ya está registrado"}), 409

        eq_id = int(data["equipo_id"]) if data.get("equipo_id") else None
        emp_id = None
        tit_nom = None
        if eq_id:
            a_eq = EmAsignacion.query.filter(
                EmAsignacion.equipo_id == eq_id, EmAsignacion.estado.in_(["ACTIVA", "EN_VACACIONES"])
            ).order_by(EmAsignacion.id.desc()).first()
            if a_eq:
                emp_id = a_eq.empleado_id
                emp = Empleado.query.get(emp_id) if emp_id else None
                tit_nom = _nombre_empleado(emp) if emp else (a_eq.titular_externo or None)

        est = (data.get("estado") or ("EN_USO" if eq_id else "DISPONIBLE")).strip().upper()
        c = EmCorreo(
            correo=correo_txt,
            estado=est,
            equipo_id=eq_id,
            empleado_id=emp_id,
            titular_nombre=tit_nom,
            observaciones=_norm_texto(data.get("observaciones")) or None,
        )
        db.session.add(c)
        db.session.flush()
        if eq_id:
            _registrar_mov_recurso(
                "CORREO", c.id, "ASIGNADO",
                eq_dest_id=eq_id, emp_dest_id=emp_id, tit_dest=tit_nom,
                fecha_mov=_hoy_lima(), motivo="Registro inicial en equipo", usuario_txt=_nombre_usuario(u),
            )
        db.session.commit()
        return jsonify({"ok": True, "id": c.id, "correo": c.correo}), 201

    @app.route("/api/equipos_moviles/correos/<int:correo_id>", methods=["PUT"])
    def em_editar_correo(correo_id):
        _, err = _exigir("gestionar")
        if err:
            return err
        c = EmCorreo.query.get(correo_id)
        if not c:
            return jsonify({"error": "Correo no encontrado"}), 404
        data = request.get_json(silent=True) or {}
        if "correo" in data:
            nc = _norm_texto(data["correo"]).lower()
            if nc and "@" in nc and nc != c.correo:
                if EmCorreo.query.filter(EmCorreo.id != c.id, EmCorreo.correo == nc).first():
                    return jsonify({"error": f"El correo {nc} ya existe"}), 409
                c.correo = nc
        if "estado" in data and data["estado"]:
            c.estado = str(data["estado"]).strip().upper()
            if c.estado in ("DISPONIBLE", "BLOQUEADO", "DE_BAJA"):
                c.equipo_id = None
                c.empleado_id = None
                c.titular_nombre = None
        if "observaciones" in data:
            c.observaciones = _norm_texto(data["observaciones"]) or None
        c.actualizado_en = _ahora_lima()
        db.session.commit()
        return jsonify({"ok": True})

    @app.route("/api/equipos_moviles/correos/<int:correo_id>/mover", methods=["POST"])
    def em_mover_correo(correo_id):
        """
        Registra que un correo corporativo salió del celular anterior e ingresó en un nuevo celular,
        o que se cerró sesión / bloqueó, guardando historial completo en em_recurso_historial.
        """
        u, err = _exigir("gestionar")
        if err:
            return err
        c = EmCorreo.query.get(correo_id)
        if not c:
            return jsonify({"error": "Correo no encontrado"}), 404
        data = request.get_json(silent=True) or {}
        accion = (data.get("accion") or "MOVER_A_EQUIPO").strip().upper()
        fecha_mov = _parse_date(data.get("fecha_movimiento")) or _hoy_lima()
        motivo = _norm_texto(data.get("motivo")) or "Cambio de celular / sesión de correo"
        actor = _nombre_usuario(u)

        eq_orig_id = c.equipo_id
        emp_orig_id = c.empleado_id
        emp_o = Empleado.query.get(emp_orig_id) if emp_orig_id else None
        tit_orig = _nombre_empleado(emp_o) if emp_o else (c.titular_nombre or "")

        if accion == "MOVER_A_EQUIPO":
            eq_dest_id = data.get("equipo_destino_id")
            if not eq_dest_id:
                return jsonify({"error": "Seleccione el celular donde ingresará el correo"}), 400
            eq_dest_id = int(eq_dest_id)
            if eq_orig_id and eq_dest_id == eq_orig_id:
                return jsonify({"error": "Este correo ya figura abierto en ese mismo celular"}), 400
            eq_dest = EmEquipo.query.get(eq_dest_id)
            if not eq_dest:
                return jsonify({"error": "Celular destino no encontrado"}), 404

            a_dest = EmAsignacion.query.filter(
                EmAsignacion.equipo_id == eq_dest_id,
                EmAsignacion.estado.in_(["ACTIVA", "EN_VACACIONES"]),
            ).order_by(EmAsignacion.id.desc()).first()
            emp_dest_id = a_dest.empleado_id if a_dest else None
            emp_d = Empleado.query.get(emp_dest_id) if emp_dest_id else None
            tit_dest = _nombre_empleado(emp_d) if emp_d else (a_dest.titular_externo if a_dest else "")

            c.equipo_id = eq_dest_id
            c.empleado_id = emp_dest_id
            c.titular_nombre = tit_dest or None
            c.estado = "EN_USO"
            c.actualizado_en = _ahora_lima()
            _registrar_mov_recurso(
                "CORREO", c.id, "TRASLADO" if eq_orig_id else "ASIGNADO",
                eq_orig_id=eq_orig_id, eq_dest_id=eq_dest_id,
                emp_orig_id=emp_orig_id, emp_dest_id=emp_dest_id,
                tit_orig=tit_orig, tit_dest=tit_dest,
                fecha_mov=fecha_mov, motivo=motivo, usuario_txt=actor,
            )
            db.session.commit()
            return jsonify({"ok": True, "estado": c.estado, "equipo_destino_id": eq_dest_id})

        if accion in ("CERRAR_SESION", "BLOQUEAR"):
            c.equipo_id = None
            c.empleado_id = None
            c.titular_nombre = None
            c.estado = "BLOQUEADO" if accion == "BLOQUEAR" else "DISPONIBLE"
            c.actualizado_en = _ahora_lima()
            _registrar_mov_recurso(
                "CORREO", c.id, "BLOQUEADO" if accion == "BLOQUEAR" else "CERRAR_SESION",
                eq_orig_id=eq_orig_id, emp_orig_id=emp_orig_id, tit_orig=tit_orig,
                fecha_mov=fecha_mov, motivo=motivo, usuario_txt=actor,
            )
            db.session.commit()
            return jsonify({"ok": True, "estado": c.estado})

        return jsonify({"error": "Acción no válida"}), 400

    @app.route("/api/equipos_moviles/correos/<int:correo_id>/historial", methods=["GET"])
    def em_historial_correo(correo_id):
        _, err = _exigir("ver")
        if err:
            return err
        c = EmCorreo.query.get(correo_id)
        if not c:
            return jsonify({"error": "Correo no encontrado"}), 404
        eq_map, _, _ = _cargar_mapas()
        movs = EmRecursoHistorial.query.filter_by(tipo_recurso="CORREO", recurso_id=correo_id).order_by(
            EmRecursoHistorial.fecha_movimiento.desc(), EmRecursoHistorial.id.desc()
        ).all()

        def _eq_txt(eid):
            e = eq_map.get(eid) if eid else None
            return f"{e.codigo_interno} · {e.marca} {e.modelo} ({e.imei1 or e.numero_serie or ''})".strip() if e else ""

        return jsonify({
            "recurso": {
                "id": c.id, "titulo": c.correo,
                "subtitulo": f"Equipo actual: {_eq_txt(c.equipo_id) or 'Sin sesión activa'}",
                "estado": c.estado,
            },
            "movimientos": [{
                "id": m.id, "accion": m.accion,
                "fecha": m.fecha_movimiento.isoformat() if m.fecha_movimiento else "",
                "equipo_origen": _eq_txt(m.equipo_origen_id),
                "equipo_destino": _eq_txt(m.equipo_destino_id),
                "titular_origen": m.titular_origen or "",
                "titular_destino": m.titular_destino or "",
                "motivo": m.motivo or "",
                "usuario": m.usuario_registro or "",
            } for m in movs],
            "asignaciones": [],
        })

    # =========================================================================
    # 4. ASIGNACIONES Y ACTAS (Entregas, Cambios, Devoluciones, Vacaciones)
    # =========================================================================
    @app.route("/api/equipos_moviles/asignaciones", methods=["GET"])
    def em_listar_asignaciones():
        _, err = _exigir("ver")
        if err:
            return err
        estado = (request.args.get("estado") or "").strip().upper()
        tipo_mov = (request.args.get("tipo_movimiento") or "").strip().upper()
        tipo_eq = (request.args.get("tipo_equipo") or "").strip().upper()
        emp_id = request.args.get("empleado_id", type=int)
        q = (request.args.get("q") or "").strip().lower()

        eq_map, lin_map, emp_map = _cargar_mapas()
        correos_map = _correos_por_equipo()
        doc_counts = defaultdict(int)
        for row in db.session.query(EmDocumento.asignacion_id, db.func.count(EmDocumento.id)).filter(EmDocumento.asignacion_id.isnot(None)).group_by(EmDocumento.asignacion_id).all():
            doc_counts[row[0]] = row[1]

        # Conteo de historial por persona (para mostrar cuántos equipos previos tuvo cada colaborador)
        todas_asigs = EmAsignacion.query.all()
        conteo_emp = defaultdict(int)
        conteo_dni = defaultdict(int)
        conteo_ext = defaultdict(int)
        for ta in todas_asigs:
            if ta.empleado_id:
                conteo_emp[ta.empleado_id] += 1
            elif ta.titular_dni:
                conteo_dni[ta.titular_dni] += 1
            elif ta.titular_externo:
                conteo_ext[ta.titular_externo.upper()] += 1

        query = EmAsignacion.query.order_by(EmAsignacion.id.desc())
        if estado:
            query = query.filter(EmAsignacion.estado == estado)
        if tipo_mov:
            query = query.filter(EmAsignacion.tipo_movimiento == tipo_mov)
        if emp_id:
            query = query.filter(EmAsignacion.empleado_id == emp_id)

        out = []
        for a in query.all():
            d = _asig_dict(a, eq_map, emp_map, lin_map, doc_counts, correos_map=correos_map)
            if a.empleado_id:
                tot_p = conteo_emp[a.empleado_id]
            elif a.titular_dni:
                tot_p = conteo_dni[a.titular_dni]
            elif a.titular_externo:
                tot_p = conteo_ext[a.titular_externo.upper()]
            else:
                tot_p = 1
            d["historial_titular_total"] = tot_p
            if tipo_eq and d["equipo_tipo"] != tipo_eq:
                continue
            if q:
                blob = f"{d['codigo_acta']} {d['colaborador']} {d['dni']} {d['area']} {d['equipo_marca_modelo']} {d['equipo_imei']} {d['equipo_serie']} {d['linea_numero']} {d['motivo']}".lower()
                if q not in blob:
                    continue
            out.append(d)
        return jsonify({"asignaciones": out, "total": len(out)})

    @app.route("/api/equipos_moviles/historial_titular", methods=["GET"])
    def em_historial_titular():
        _, err = _exigir("ver")
        if err:
            return err
        emp_id = request.args.get("empleado_id", type=int)
        dni = _norm_texto(request.args.get("dni"))
        nombre = _norm_texto(request.args.get("nombre"))
        if not emp_id and not dni and not nombre:
            return jsonify({"error": "Indique empleado_id, dni o nombre"}), 400

        eq_map, lin_map, emp_map = _cargar_mapas()
        q_asig = EmAsignacion.query
        q_inc = EmIncidencia.query
        if emp_id:
            q_asig = q_asig.filter(EmAsignacion.empleado_id == emp_id)
            q_inc = q_inc.filter(EmIncidencia.empleado_id == emp_id)
        elif dni:
            q_asig = q_asig.filter(EmAsignacion.titular_dni == dni)
            q_inc = q_inc.filter(EmIncidencia.titular_dni == dni)
        else:
            q_asig = q_asig.filter(EmAsignacion.titular_externo == nombre)
            q_inc = q_inc.filter(EmIncidencia.titular_nombre == nombre)

        asigs = q_asig.order_by(EmAsignacion.id.asc()).all()
        asigs.sort(key=lambda a: (
            0 if a.orden_trazabilidad is not None else 1,
            a.orden_trazabilidad if a.orden_trazabilidad is not None else 999999,
            0 if (eq_map.get(a.equipo_id) and eq_map[a.equipo_id].tipo == "CELULAR") else 1,
            a.id,
        ))
        asig_ids = [a.id for a in asigs]
        docs_by_asig = defaultdict(list)
        if asig_ids:
            for d in EmDocumento.query.filter(EmDocumento.asignacion_id.in_(asig_ids)).order_by(EmDocumento.id.desc()).all():
                docs_by_asig[d.asignacion_id].append({
                    "id": d.id,
                    "tipo_documento": d.tipo_documento,
                    "nombre_original": d.nombre_original,
                    "mime_type": d.mime_type or "",
                    "descripcion": d.descripcion or "",
                    "subido_por": d.subido_por or "",
                    "creado_en": d.creado_en.strftime("%d/%m/%Y %H:%M") if d.creado_en else "",
                    "url": f"/api/equipos_moviles/documentos/{d.id}/archivo",
                })

        incs = q_inc.order_by(EmIncidencia.id.desc()).all()
        incs_dicts = [_inc_dict(i, eq_map, emp_map, lin_map) for i in incs]
        inc_por_asig = {}
        inc_por_eq = {}
        for idict in incs_dicts:
            if idict.get("asignacion_id") and idict["asignacion_id"] not in inc_por_asig:
                inc_por_asig[idict["asignacion_id"]] = idict
            if idict.get("equipo_id") and idict["equipo_id"] not in inc_por_eq:
                inc_por_eq[idict["equipo_id"]] = idict

        asigs_out = []
        for a in asigs:
            ad = _asig_dict(a, eq_map, emp_map, lin_map, docs_by_asig=docs_by_asig)
            inc_rel = inc_por_asig.get(a.id) or (inc_por_eq.get(a.equipo_id) if a.estado == "CERRADA_INCIDENTE" else None)
            ad["incidencia_asociada"] = inc_rel
            asigs_out.append(ad)

        emp = emp_map.get(emp_id) if emp_id else None
        tit_nom = _nombre_empleado(emp) if emp else (nombre or (asigs[-1].titular_externo if asigs else ""))
        tit_dni = (emp.dni if emp else dni) or (asigs[-1].titular_dni if asigs else "")
        tit_area = (emp.area if emp else (asigs[-1].titular_area if asigs else "")) or ""

        return jsonify({
            "titular": {"empleado_id": emp_id, "nombre": tit_nom, "dni": tit_dni, "area": tit_area},
            "asignaciones": asigs_out,
            "incidencias": incs_dicts,
        })

    def _asignacion_ocupante(equipo_id, excluir_asig_id=None):
        """Retorna (asig, nombre_titular) si el equipo ya está asignado/en custodia por otro colaborador."""
        q_oc = EmAsignacion.query.filter(
            EmAsignacion.equipo_id == equipo_id,
            EmAsignacion.estado.in_(["ACTIVA", "EN_VACACIONES"]),
        )
        if excluir_asig_id:
            q_oc = q_oc.filter(EmAsignacion.id != excluir_asig_id)
        oc = q_oc.order_by(EmAsignacion.id.desc()).first()
        if not oc:
            return None, ""
        emp_oc = Empleado.query.get(oc.empleado_id) if oc.empleado_id else None
        tit_oc = _nombre_empleado(emp_oc) if emp_oc else (oc.titular_externo or "otro colaborador")
        return oc, tit_oc

    @app.route("/api/equipos_moviles/historial_titular/guardar_trazabilidad", methods=["POST"])
    def em_guardar_trazabilidad_titular():
        """
        Guarda el orden personalizado (drag & drop), fechas de entrega/devolución,
        estados y motivos del historial de equipos de un colaborador, y recalcula
        la cadena de reemplazos (`equipo_anterior_id`) separando celulares de Power Banks.
        """
        _, err = _exigir("gestionar")
        if err:
            return err
        data = request.get_json(silent=True) or {}
        items = data.get("items") or []
        if not isinstance(items, list) or not items:
            return jsonify({"error": "No se recibieron registros de historial para actualizar"}), 400
        recalcular_cadena = bool(data.get("recalcular_cadena", True))
        estados_validos = {"ACTIVA", "CAMBIADA", "DEVUELTA", "EN_VACACIONES", "CERRADA_INCIDENTE"}

        ids = [int(it["asignacion_id"]) for it in items if it.get("asignacion_id")]
        asigs_bd = EmAsignacion.query.filter(EmAsignacion.id.in_(ids)).all()
        asig_map = {a.id: a for a in asigs_bd}
        eq_ids = list({a.equipo_id for a in asigs_bd})
        eq_map = {e.id: e for e in EmEquipo.query.filter(EmEquipo.id.in_(eq_ids)).all()} if eq_ids else {}

        ordenadas = []
        equipos_tocados = set()
        destino_incidente_eq = {}
        destinos_inc_validos = {"ROBADO", "PERDIDO", "EN_SOPORTE", "DE_BAJA"}
        for idx, it in enumerate(items, start=1):
            aid = it.get("asignacion_id")
            if not aid or int(aid) not in asig_map:
                continue
            a = asig_map[int(aid)]
            orden_val = int(it.get("orden") or idx)
            a.orden_trazabilidad = orden_val

            if "fecha_entrega" in it:
                fe = _parse_date(it.get("fecha_entrega"))
                if fe:
                    a.fecha_entrega = fe
            if "fecha_devolucion" in it:
                fd_raw = (it.get("fecha_devolucion") or "").strip()
                a.fecha_devolucion = _parse_date(fd_raw) if fd_raw else None
            if "motivo" in it:
                a.motivo = _norm_texto(it.get("motivo"))[:200] or None
            if "observaciones" in it:
                a.observaciones = _norm_texto(it.get("observaciones")) or None

            est_ant = a.estado
            est_nuevo = (it.get("estado") or "").strip().upper()
            if est_nuevo in estados_validos:
                if est_nuevo in ("ACTIVA", "EN_VACACIONES") and est_nuevo != est_ant:
                    oc, tit_oc = _asignacion_ocupante(a.equipo_id, excluir_asig_id=a.id)
                    if oc:
                        db.session.rollback()
                        eq_conf = eq_map.get(a.equipo_id)
                        eq_lbl = f"{eq_conf.codigo_interno} ({eq_conf.marca} {eq_conf.modelo})" if eq_conf else f"ID {a.equipo_id}"
                        return jsonify({
                            "error": f"No se puede marcar como activa: el equipo {eq_lbl} ya está en uso actualmente por {tit_oc}. Primero registre su devolución o cambio."
                        }), 409
                a.estado = est_nuevo
                if est_nuevo == "ACTIVA":
                    a.fecha_devolucion = None
                if est_nuevo != est_ant:
                    equipos_tocados.add(a.equipo_id)

            if a.estado == "CERRADA_INCIDENTE":
                dest_eq = (it.get("equipo_estado_destino") or "").strip().upper()
                if dest_eq in destinos_inc_validos:
                    destino_incidente_eq[a.equipo_id] = dest_eq
                    equipos_tocados.add(a.equipo_id)
                elif a.equipo_id not in destino_incidente_eq:
                    eq_cur = eq_map.get(a.equipo_id)
                    if eq_cur and eq_cur.estado in destinos_inc_validos:
                        destino_incidente_eq[a.equipo_id] = eq_cur.estado
                    else:
                        destino_incidente_eq[a.equipo_id] = "ROBADO"
                    equipos_tocados.add(a.equipo_id)

            ordenadas.append(a)

        # Recalcular cadena de reemplazos (equipo_anterior_id + tipo_movimiento) por tipo de activo
        if recalcular_cadena and ordenadas:
            por_tipo = defaultdict(list)
            for a in ordenadas:
                eq = eq_map.get(a.equipo_id)
                tipo_eq = eq.tipo if eq else "CELULAR"
                por_tipo[tipo_eq].append(a)

            for _, lista_t in por_tipo.items():
                prev_a = None
                for i_t, a in enumerate(lista_t):
                    if i_t == 0:
                        a.equipo_anterior_id = None
                        if a.tipo_movimiento == "CAMBIO":
                            a.tipo_movimiento = "ENTREGA"
                    else:
                        if prev_a and prev_a.equipo_id != a.equipo_id:
                            a.equipo_anterior_id = prev_a.equipo_id
                            a.tipo_movimiento = "CAMBIO"
                        else:
                            a.equipo_anterior_id = None
                    prev_a = a

        # Sincronizar estado físico del equipo según asignación activa, vacaciones o cierre por incidente
        db.session.flush()
        for eq_id in equipos_tocados:
            eq = eq_map.get(eq_id)
            if not eq:
                continue
            tiene_act = EmAsignacion.query.filter(
                EmAsignacion.equipo_id == eq_id, EmAsignacion.estado == "ACTIVA"
            ).first()
            tiene_vac = EmAsignacion.query.filter(
                EmAsignacion.equipo_id == eq_id, EmAsignacion.estado == "EN_VACACIONES"
            ).first()
            if tiene_act:
                eq.estado = "ASIGNADO"
                eq.actualizado_en = _ahora_lima()
            elif tiene_vac:
                eq.estado = "EN_CUSTODIA_VACACIONES"
                eq.actualizado_en = _ahora_lima()
            elif eq_id in destino_incidente_eq:
                eq.estado = destino_incidente_eq[eq_id]
                if eq.estado == "EN_SOPORTE":
                    eq.condicion = "DANADO"
                eq.actualizado_en = _ahora_lima()
            elif eq.estado in ("ASIGNADO", "EN_CUSTODIA_VACACIONES"):
                eq.estado = "DISPONIBLE"
                eq.actualizado_en = _ahora_lima()

        db.session.commit()
        return jsonify({"ok": True, "actualizados": len(ordenadas)})

    @app.route("/api/equipos_moviles/asignaciones/<int:asig_id>", methods=["DELETE"])
    def em_eliminar_asignacion(asig_id):
        """Elimina una tarjeta/registro de asignación del historial, manteniendo integridad de FK, equipo y línea."""
        _, err = _exigir("gestionar")
        if err:
            return err
        a = EmAsignacion.query.get(asig_id)
        if not a:
            return jsonify({"error": "Registro de asignación no encontrado"}), 404

        eq_id = a.equipo_id
        lin_id = a.linea_id

        # Desenlazar FKs en documentos e incidencias antes de borrar la asignación
        EmDocumento.query.filter_by(asignacion_id=asig_id).update({"asignacion_id": None})
        EmIncidencia.query.filter_by(asignacion_id=asig_id).update({"asignacion_id": None})

        db.session.delete(a)
        db.session.flush()

        # Sincronizar estado del equipo si ya no queda ninguna asignación activa sobre él
        if eq_id:
            eq = EmEquipo.query.get(eq_id)
            if eq and eq.estado in ("ASIGNADO", "EN_CUSTODIA_VACACIONES"):
                tiene_act = EmAsignacion.query.filter(
                    EmAsignacion.equipo_id == eq_id, EmAsignacion.estado == "ACTIVA"
                ).first()
                tiene_vac = EmAsignacion.query.filter(
                    EmAsignacion.equipo_id == eq_id, EmAsignacion.estado == "EN_VACACIONES"
                ).first()
                if tiene_act:
                    eq.estado = "ASIGNADO"
                elif tiene_vac:
                    eq.estado = "EN_CUSTODIA_VACACIONES"
                else:
                    eq.estado = "DISPONIBLE"
                eq.actualizado_en = _ahora_lima()

        # Sincronizar estado de la línea si quedó libre
        if lin_id:
            lin = EmLinea.query.get(lin_id)
            if lin and lin.estado == "ASIGNADA":
                otra_lin = EmAsignacion.query.filter(
                    EmAsignacion.linea_id == lin_id,
                    EmAsignacion.estado.in_(["ACTIVA", "EN_VACACIONES"]),
                ).first()
                if not otra_lin:
                    lin.estado = "DISPONIBLE"
                    lin.actualizado_en = _ahora_lima()

        db.session.commit()
        return jsonify({"ok": True, "id": asig_id})

    @app.route("/api/equipos_moviles/asignaciones/entregar", methods=["POST"])
    def em_entregar_equipo():
        u, err = _exigir("gestionar")
        if err:
            return err
        data = request.get_json(silent=True) or {}
        equipo_ids = data.get("equipo_ids")
        if not equipo_ids:
            eid = data.get("equipo_id")
            if eid:
                equipo_ids = [int(eid)]
        if not equipo_ids:
            return jsonify({"error": "Seleccione al menos un equipo para entregar"}), 400
        equipo_ids = [int(x) for x in equipo_ids]

        empleado_id = data.get("empleado_id")
        es_externo = bool(data.get("es_externo"))
        emp = None
        if empleado_id and not es_externo:
            emp = Empleado.query.get(int(empleado_id))
            if not emp:
                return jsonify({"error": "Empleado no encontrado"}), 404
        elif not _norm_texto(data.get("titular_externo")):
            return jsonify({"error": "Seleccione un colaborador o indique el titular externo (ej. SEDALIB)"}), 400

        linea_id = data.get("linea_id")
        lin = None
        if linea_id:
            lin = EmLinea.query.get(int(linea_id))
            if not lin:
                return jsonify({"error": "Línea seleccionada no existe"}), 404
            if lin.estado == "ASIGNADA":
                return jsonify({"error": f"La línea {lin.numero} ya está asignada actualmente"}), 409
            if lin.estado == "BLOQUEADA":
                return jsonify({"error": f"La línea {lin.numero} está BLOQUEADA"}), 409

        fecha_ent = _parse_date(data.get("fecha_entrega")) or _hoy_lima()
        acc = data.get("accesorios") or {}
        lote = _siguiente_codigo(EmAsignacion, "LOT", "lote_acta") if len(equipo_ids) > 1 else None
        creadas = []

        for idx, eid in enumerate(equipo_ids):
            eq = EmEquipo.query.get(eid)
            if not eq:
                return jsonify({"error": f"Equipo ID {eid} no encontrado"}), 404
            oc, tit_oc = _asignacion_ocupante(eq.id)
            if oc:
                return jsonify({
                    "error": f"El equipo {eq.codigo_interno} ({eq.marca} {eq.modelo}) ya está en uso actualmente por {tit_oc} (estado: {oc.estado}). No se puede asignar a otro empleado hasta registrar su devolución o cambio."
                }), 409
            if eq.estado != "DISPONIBLE":
                return jsonify({"error": f"El equipo {eq.codigo_interno} ({eq.marca} {eq.modelo}) no está disponible (estado actual: {eq.estado})"}), 409

            cod_acta = _siguiente_codigo(EmAsignacion, "ACT", "codigo_acta")
            asig = EmAsignacion(
                codigo_acta=cod_acta,
                lote_acta=lote,
                tipo_movimiento="ENTREGA",
                equipo_id=eq.id,
                linea_id=lin.id if (lin and idx == 0) else None,
                empleado_id=emp.id_empleado if emp else None,
                es_externo=es_externo,
                titular_externo=_norm_texto(data.get("titular_externo")) if es_externo else None,
                titular_dni=(emp.dni if emp else _norm_texto(data.get("titular_dni"))) or None,
                titular_cargo=(emp.cargo if emp else _norm_texto(data.get("titular_cargo"))) or None,
                titular_area=(emp.area if emp else _norm_texto(data.get("titular_area"))) or None,
                fecha_entrega=fecha_ent,
                estado="ACTIVA",
                condicion_entrega=_norm_texto(data.get("condicion_entrega") or eq.condicion or "USADO").upper(),
                accesorios_json=json.dumps(acc, ensure_ascii=False),
                cargador_marca=_norm_texto(data.get("cargador_marca") or eq.cargador_marca).upper() or None,
                cargador_serie=_norm_texto(data.get("cargador_serie") or eq.cargador_serie) or None,
                declaracion_jurada_firmada=bool(data.get("declaracion_jurada_firmada")),
                declaracion_jurada_fecha=fecha_ent if data.get("declaracion_jurada_firmada") else None,
                motivo=_norm_texto(data.get("motivo") or "Entrega de equipo corporativo"),
                observaciones=_norm_texto(data.get("observaciones")) or None,
                usuario_registro=_nombre_usuario(u),
            )
            eq.estado = "ASIGNADO"
            if data.get("condicion_entrega"):
                eq.condicion = _norm_texto(data["condicion_entrega"]).upper()
            eq.actualizado_en = _ahora_lima()
            if lin and idx == 0:
                lin.estado = "ASIGNADA"
                lin.actualizado_en = _ahora_lima()
                _registrar_mov_recurso(
                    "LINEA", lin.id, "ASIGNADO",
                    eq_dest_id=eq.id, emp_dest_id=(emp.id_empleado if emp else None),
                    tit_dest=(_nombre_empleado(emp) if emp else _norm_texto(data.get("titular_externo"))),
                    fecha_mov=fecha_ent, motivo=f"Entrega inicial ({cod_acta})", usuario_txt=_nombre_usuario(u),
                )
            db.session.add(asig)
            db.session.flush()
            creadas.append(asig.id)

        db.session.commit()
        return jsonify({"ok": True, "asignacion_ids": creadas, "lote_acta": lote}), 201

    @app.route("/api/equipos_moviles/asignaciones/<int:asig_id>/marcar_dj", methods=["POST"])
    def em_marcar_dj(asig_id):
        _, err = _exigir("gestionar")
        if err:
            return err
        a = EmAsignacion.query.get(asig_id)
        if not a:
            return jsonify({"error": "Asignación no encontrada"}), 404
        data = request.get_json(silent=True) or {}
        firmada = bool(data.get("firmada", True))
        a.declaracion_jurada_firmada = firmada
        a.declaracion_jurada_fecha = _parse_date(data.get("fecha")) or (_hoy_lima() if firmada else None)
        db.session.commit()
        return jsonify({"ok": True})

    def _procesar_devolucion_item(u, a, item, fecha_dev, motivo_global="", es_cese=False):
        """
        Procesa devolución/retiro por cese de un equipo (Celular, Cargador Portátil, etc.):
          - CONFORME    : equipo a DISPONIBLE/DE_BAJA, libera línea, cierra correos, desvincula app.
          - DANADO      : equipo a EN_SOPORTE/DE_BAJA, crea Incidencia (DANO_CAMPO) y descuento opcional.
          - PERDIDO     : asignación CERRADA_INCIDENTE, equipo PERDIDO, línea BLOQUEADA, crea Incidencia + descuento.
          - ROBADO      : asignación CERRADA_INCIDENTE, equipo ROBADO, línea BLOQUEADA, Modo Robo GPS opcional, Incidencia + descuento.
          - NO_DEVUELTO : asignación CERRADA_INCIDENTE, equipo PERDIDO, línea BLOQUEADA, Incidencia (NO_DEVUELTO_AL_CESE) + descuento.
        """
        resultado = (item.get("resultado") or "").strip().upper()
        estado_dest_raw = (item.get("estado_equipo_destino") or "DISPONIBLE").strip().upper()
        if not resultado:
            if estado_dest_raw == "EN_SOPORTE":
                resultado = "DANADO"
            elif estado_dest_raw == "ROBADO":
                resultado = "ROBADO"
            elif estado_dest_raw == "PERDIDO":
                resultado = "PERDIDO"
            else:
                resultado = "CONFORME"

        eq = EmEquipo.query.get(a.equipo_id)
        emp_d_o = Empleado.query.get(a.empleado_id) if a.empleado_id else None
        tit_d_o = _nombre_empleado(emp_d_o) if emp_d_o else (a.titular_externo or "")
        dni_d_o = (emp_d_o.dni if emp_d_o else a.titular_dni) or ""
        cargo_d_o = (emp_d_o.cargo if emp_d_o else a.titular_cargo) or ""
        area_d_o = (emp_d_o.area if emp_d_o else a.titular_area) or ""
        actor = _nombre_usuario(u, Empleado)

        motivo_item = _norm_texto(item.get("motivo") or motivo_global or "Devolución de equipo corporativo")
        obs_item = _norm_texto(item.get("observaciones") or "")
        cond_default = {
            "CONFORME": "BUEN ESTADO",
            "FALTANTE_ACCESORIO": "EQUIPO OK — SIN ACCESORIOS COMPLETOS",
            "DANADO": "DEVUELTO CON DAÑO / FALTANTE",
            "PERDIDO": "ALEGA PÉRDIDA AL CESE / DEVOLUCIÓN",
            "ROBADO": "ALEGA ROBO AL CESE / DEVOLUCIÓN",
            "NO_DEVUELTO": "NO DEVUELTO AL CESE (RETENCIÓN)",
        }.get(resultado, "BUEN ESTADO")
        acc_falt_txt = _norm_texto(item.get("accesorios_afectados") or "")
        if resultado == "FALTANTE_ACCESORIO" and acc_falt_txt and not _norm_texto(item.get("condicion_devolucion") or ""):
            cond_default = f"EQUIPO OK — FALTA: {acc_falt_txt}"
        cond_dev = _norm_texto(item.get("condicion_devolucion") or cond_default).upper()

        a.fecha_devolucion = fecha_dev
        a.condicion_devolucion = cond_dev
        a.motivo = motivo_item
        a.estado = "CERRADA_INCIDENTE" if resultado in ("PERDIDO", "ROBADO", "NO_DEVUELTO") else "DEVUELTA"

        monto_desc = _parse_decimal(item.get("monto_descuento")) or 0.0
        aplica_desc = bool(item.get("aplica_descuento", monto_desc > 0)) and monto_desc > 0
        cuotas_desc = max(1, int(item.get("cuotas_descuento") or 1))
        if es_cese:
            cuotas_desc = 1

        nota_extra = f"[{motivo_item} · {resultado} · {actor}]"
        if obs_item:
            nota_extra += f": {obs_item}"
        if aplica_desc:
            nota_extra += f" | Descuento {'en liquidación' if es_cese else 'en planilla'}: S/ {monto_desc:.2f}"
        a.observaciones = ((a.observaciones or "") + "\n" + nota_extra).strip()

        # 1. Estado del equipo en inventario
        if eq:
            if resultado in ("CONFORME", "FALTANTE_ACCESORIO"):
                eq.estado = estado_dest_raw if estado_dest_raw in ("DISPONIBLE", "EN_SOPORTE", "DE_BAJA") else "DISPONIBLE"
                eq.condicion = "USADO" if eq.condicion == "NUEVO_EN_CAJA" else eq.condicion
            elif resultado == "DANADO":
                eq.estado = estado_dest_raw if estado_dest_raw in ("EN_SOPORTE", "DE_BAJA", "DISPONIBLE") else "EN_SOPORTE"
                eq.condicion = "DANADO"
            elif resultado == "ROBADO":
                eq.estado = "ROBADO"
            else:  # PERDIDO / NO_DEVUELTO
                eq.estado = "PERDIDO"
            eq.actualizado_en = _ahora_lima()

        # 2. Línea empresarial (liberar si devolvió el equipo; bloquear si perdido/robado/no devuelto)
        liberar_linea = bool(item.get("liberar_linea", True))
        if a.linea_id:
            lin = EmLinea.query.get(a.linea_id)
            if lin:
                if resultado in ("PERDIDO", "ROBADO", "NO_DEVUELTO"):
                    if bool(item.get("bloquear_linea", True)):
                        lin.estado = "BLOQUEADA"
                        lin.actualizado_en = _ahora_lima()
                        _registrar_mov_recurso(
                            "LINEA", lin.id, "BLOQUEADO",
                            eq_orig_id=a.equipo_id, emp_orig_id=a.empleado_id, tit_orig=tit_d_o,
                            fecha_mov=fecha_dev, motivo=f"{motivo_item} — {resultado} ({a.codigo_acta})", usuario_txt=actor,
                        )
                elif liberar_linea and lin.estado == "ASIGNADA":
                    lin.estado = "DISPONIBLE"
                    lin.actualizado_en = _ahora_lima()
                    _registrar_mov_recurso(
                        "LINEA", lin.id, "LIBERADO",
                        eq_orig_id=a.equipo_id, emp_orig_id=a.empleado_id, tit_orig=tit_d_o,
                        fecha_mov=fecha_dev, motivo=f"{motivo_item} ({a.codigo_acta})", usuario_txt=actor,
                    )

        # 3. Cerrar sesiones de correos corporativos vinculados al equipo
        if bool(item.get("cerrar_correos", True)):
            for cor_d in EmCorreo.query.filter_by(equipo_id=a.equipo_id).all():
                cor_d.equipo_id = None
                cor_d.empleado_id = None
                cor_d.titular_nombre = None
                cor_d.estado = "DISPONIBLE"
                cor_d.actualizado_en = _ahora_lima()
                _registrar_mov_recurso(
                    "CORREO", cor_d.id, "CERRAR_SESION",
                    eq_orig_id=a.equipo_id, emp_orig_id=a.empleado_id, tit_orig=tit_d_o,
                    fecha_mov=fecha_dev, motivo=f"{motivo_item} ({a.codigo_acta})", usuario_txt=actor,
                )

        # 4. Crear incidencia + descuento automático si hubo faltante de accesorios, daño, pérdida, robo o no devolución
        inc_creada = None
        crear_inc = resultado in ("FALTANTE_ACCESORIO", "DANADO", "PERDIDO", "ROBADO", "NO_DEVUELTO") and bool(item.get("crear_incidencia", True))
        if crear_inc:
            cod_inc = _siguiente_codigo(EmIncidencia, "INC", "codigo_incidencia")
            tipo_inc = {
                "FALTANTE_ACCESORIO": "DANO_CAMPO",
                "DANADO": "DANO_CAMPO",
                "PERDIDO": "PERDIDA",
                "ROBADO": "ROBO",
                "NO_DEVUELTO": "PERDIDA",
            }[resultado]
            subtipo_def = {
                "FALTANTE_ACCESORIO": "FALTANTE_ACCESORIOS",
                "DANADO": "DANO_EN_DEVOLUCION_CESE" if es_cese else "DANO_EN_DEVOLUCION",
                "PERDIDO": "PERDIDA_AL_CESE" if es_cese else "EXTRAVIO",
                "ROBADO": "ROBO_AL_CESE" if es_cese else "ROBO_VIA_PUBLICA",
                "NO_DEVUELTO": "NO_DEVUELTO_AL_CESE",
            }[resultado]
            subtipo_inc = _norm_texto(item.get("subtipo_dano") or subtipo_def).upper()
            denuncia_val = (item.get("denuncia_policial") or (
                "NO_PRESENTADA" if resultado in ("PERDIDO", "ROBADO", "NO_DEVUELTO") else "NO_APLICA"
            )).strip().upper()
            nro_den = _norm_texto(item.get("nro_denuncia_comisaria") or "") or None
            tipo_eq_lbl = "Cargador portátil" if (eq and eq.tipo == "CARGADOR_PORTATIL") else "Equipo móvil"
            detalle_falt = f" Accesorios no devueltos: {acc_falt_txt}." if acc_falt_txt else ""
            desc_hechos = (obs_item + detalle_falt).strip() if obs_item else (
                f"{tipo_eq_lbl} devuelto con faltante de accesorios ({acc_falt_txt or cond_dev}) en {motivo_item}."
                if resultado == "FALTANTE_ACCESORIO"
                else f"{tipo_eq_lbl} reportado como {cond_dev} durante proceso de {motivo_item}.{detalle_falt}"
            )
            obs_rrhh = f"[{motivo_item}] {cond_dev}.{detalle_falt}" + (
                f" Descuento {'en liquidación de beneficios sociales' if es_cese else 'en planilla'}: S/ {monto_desc:.2f} ({cuotas_desc} cuota(s))."
                if aplica_desc else " Pendiente de evaluación económica / cotización."
            )
            estado_caso_inc = (
                "EN_SOPORTE" if (resultado == "DANADO" and eq and eq.estado == "EN_SOPORTE")
                else ("PENDIENTE_DESCUENTO" if aplica_desc else "EVALUACION_ADMIN")
            )

            inc_creada = EmIncidencia(
                codigo_incidencia=cod_inc,
                equipo_id=a.equipo_id,
                asignacion_id=a.id,
                empleado_id=a.empleado_id,
                linea_id=a.linea_id,
                titular_nombre=tit_d_o,
                titular_dni=dni_d_o,
                titular_cargo=cargo_d_o,
                titular_area=area_d_o,
                tipo=tipo_inc,
                subtipo_dano=subtipo_inc,
                estado_caso=estado_caso_inc,
                fecha_incidente=fecha_dev,
                fecha_reporte=_hoy_lima(),
                equipo_operativo="SI" if resultado in ("CONFORME", "FALTANTE_ACCESORIO") else "NO",
                accesorios_afectados=acc_falt_txt or None,
                descripcion_hechos=desc_hechos,
                denuncia_policial=denuncia_val,
                nro_denuncia_comisaria=nro_den,
                bloqueo_linea="SI" if (a.linea_id and resultado in ("PERDIDO", "ROBADO", "NO_DEVUELTO")) else "N/A",
                bloqueo_imei="SI" if (eq and eq.tipo == "CELULAR" and resultado in ("PERDIDO", "ROBADO", "NO_DEVUELTO")) else "N/A",
                recepcion_pantalla="DANADA" if (resultado == "DANADO" and "PANTALLA" in cond_dev) else ("OK" if resultado == "DANADO" else None),
                soporte_costo=monto_desc if (resultado == "DANADO" and monto_desc > 0) else None,
                hubo_negligencia="SI" if aplica_desc else "PENDIENTE",
                aplica_descuento=aplica_desc,
                monto_descuento=monto_desc if aplica_desc else None,
                cuotas_descuento=cuotas_desc,
                estado_descuento="PENDIENTE" if aplica_desc else "NO_APLICA",
                medida_disciplinaria="NINGUNA",
                observacion_rrhh=obs_rrhh,
                creado_por=actor,
            )
            db.session.add(inc_creada)
            db.session.flush()

        # 5. Monitoreo GPS: Modo Robo si fue robado/perdido/no devuelto; si devolvió, desvincular app
        vinculos_del = 0
        modo_robo_ok = False
        if a.empleado_id and eq and eq.tipo in ("CELULAR", "TABLET"):
            if resultado in ("PERDIDO", "ROBADO", "NO_DEVUELTO") and bool(item.get("activar_modo_robo", False)):
                mr = _set_modo_robo_empleado(a.empleado_id, True, actor)
                modo_robo_ok = bool(mr.get("ok"))
            elif bool(item.get("desvincular_app", True)):
                vinculos_del = _desvincular_app_empleado(a.empleado_id)

        return {
            "asignacion_id": a.id,
            "equipo": f"{eq.marca} {eq.modelo}".strip() if eq else "",
            "tipo_equipo": eq.tipo if eq else "",
            "resultado": resultado,
            "incidencia_id": inc_creada.id if inc_creada else None,
            "codigo_incidencia": inc_creada.codigo_incidencia if inc_creada else None,
            "monto_descuento": float(monto_desc) if aplica_desc else 0.0,
            "app_desvinculada": vinculos_del > 0,
            "modo_robo_activado": modo_robo_ok,
        }

    @app.route("/api/equipos_moviles/asignaciones/<int:asig_id>/devolver", methods=["POST"])
    def em_devolver_equipo(asig_id):
        u, err = _exigir("gestionar")
        if err:
            return err
        a = EmAsignacion.query.get(asig_id)
        if not a:
            return jsonify({"error": "Asignación no encontrada"}), 404
        if a.estado not in ("ACTIVA", "EN_VACACIONES"):
            return jsonify({"error": "Esta asignación ya se encuentra cerrada"}), 400

        data = request.get_json(silent=True) or {}
        fecha_dev = _parse_date(data.get("fecha_devolucion")) or _hoy_lima()
        es_cese = bool(data.get("es_cese", False))
        motivo_glob = _norm_texto(data.get("motivo") or "Devolución de equipo corporativo")

        res = _procesar_devolucion_item(u, a, data, fecha_dev, motivo_global=motivo_glob, es_cese=es_cese)
        db.session.commit()
        return jsonify({
            "ok": True,
            **res,
        })

    @app.route("/api/equipos_moviles/asignaciones/devolver_lote", methods=["POST"])
    def em_devolver_lote():
        """Retiro/devolución integral (ej. Cese: Renuncia, No Renovación, Despido) de varios equipos del colaborador en 1 paso."""
        u, err = _exigir("gestionar")
        if err:
            return err
        data = request.get_json(silent=True) or {}
        items = data.get("items") or []
        if not isinstance(items, list) or not items:
            return jsonify({"error": "Debes seleccionar al menos un equipo para procesar la devolución / cese."}), 400

        fecha_dev = _parse_date(data.get("fecha_devolucion")) or _hoy_lima()
        motivo_glob = _norm_texto(data.get("motivo") or "Retiro de equipos por cese")
        es_cese = bool(data.get("es_cese", True))

        resultados = []
        total_descuento = 0.0
        incidencias_creadas = []
        for it in items:
            asig_id = it.get("asignacion_id")
            if not asig_id:
                continue
            a = EmAsignacion.query.get(int(asig_id))
            if not a or a.estado not in ("ACTIVA", "EN_VACACIONES"):
                continue
            r = _procesar_devolucion_item(u, a, it, fecha_dev, motivo_global=motivo_glob, es_cese=es_cese)
            resultados.append(r)
            total_descuento += float(r.get("monto_descuento") or 0)
            if r.get("codigo_incidencia"):
                incidencias_creadas.append(r["codigo_incidencia"])

        if not resultados:
            return jsonify({"error": "No se encontraron asignaciones activas válidas para procesar."}), 400

        db.session.commit()
        return jsonify({
            "ok": True,
            "procesados": len(resultados),
            "total_descuento": round(total_descuento, 2),
            "incidencias": incidencias_creadas,
            "resultados": resultados,
        })

    @app.route("/api/equipos_moviles/asignaciones/<int:asig_id>/cambiar", methods=["POST"])
    def em_cambiar_equipo(asig_id):
        """Devuelve el equipo actual y entrega uno de reemplazo en un solo paso (genera Acta de Cambio)."""
        u, err = _exigir("gestionar")
        if err:
            return err
        a_ant = EmAsignacion.query.get(asig_id)
        if not a_ant or a_ant.estado not in ("ACTIVA", "EN_VACACIONES"):
            return jsonify({"error": "La asignación origen no está activa"}), 400

        data = request.get_json(silent=True) or {}
        nuevo_eq_id = data.get("nuevo_equipo_id")
        if not nuevo_eq_id:
            return jsonify({"error": "Debe seleccionar el equipo de reemplazo"}), 400
        eq_nuevo = EmEquipo.query.get(int(nuevo_eq_id))
        if not eq_nuevo:
            return jsonify({"error": "El equipo de reemplazo no existe"}), 404
        if eq_nuevo.id == a_ant.equipo_id:
            return jsonify({"error": "El equipo de reemplazo no puede ser el mismo equipo actual"}), 400
        oc_n, tit_oc_n = _asignacion_ocupante(eq_nuevo.id, excluir_asig_id=a_ant.id)
        if oc_n:
            return jsonify({
                "error": f"El equipo {eq_nuevo.codigo_interno} ({eq_nuevo.marca} {eq_nuevo.modelo}) ya está siendo usado actualmente por {tit_oc_n}. Elija un equipo disponible."
            }), 409
        if eq_nuevo.estado != "DISPONIBLE":
            return jsonify({"error": f"El equipo {eq_nuevo.codigo_interno} no está disponible (estado actual: {eq_nuevo.estado})"}), 409

        fecha_cambio = _parse_date(data.get("fecha_cambio")) or _hoy_lima()
        cond_dev = _norm_texto(data.get("condicion_devolucion") or "USADO").upper()
        estado_ant_dest = (data.get("estado_anterior_destino") or "DISPONIBLE").strip().upper()
        mantener_linea = bool(data.get("mantener_linea", True))

        # 1. Cerrar asignación anterior
        a_ant.estado = "CAMBIADA"
        a_ant.fecha_devolucion = fecha_cambio
        a_ant.condicion_devolucion = cond_dev
        eq_ant = EmEquipo.query.get(a_ant.equipo_id)
        if eq_ant:
            eq_ant.estado = estado_ant_dest
            if "ROTA" in cond_dev or "DAÑ" in cond_dev or "DAN" in cond_dev:
                eq_ant.condicion = "DANADO"
            eq_ant.actualizado_en = _ahora_lima()

        # Línea para nueva asignación
        nueva_linea_id = a_ant.linea_id if mantener_linea else (int(data["nueva_linea_id"]) if data.get("nueva_linea_id") else None)
        emp_c = Empleado.query.get(a_ant.empleado_id) if a_ant.empleado_id else None
        tit_c = _nombre_empleado(emp_c) if emp_c else (a_ant.titular_externo or "")
        if not mantener_linea and a_ant.linea_id:
            lin_ant = EmLinea.query.get(a_ant.linea_id)
            if lin_ant and lin_ant.estado == "ASIGNADA":
                lin_ant.estado = "DISPONIBLE"
                _registrar_mov_recurso(
                    "LINEA", lin_ant.id, "LIBERADO",
                    eq_orig_id=a_ant.equipo_id, emp_orig_id=a_ant.empleado_id, tit_orig=tit_c,
                    fecha_mov=fecha_cambio, motivo="Cambio de equipo sin conservar línea", usuario_txt=_nombre_usuario(u),
                )
        if nueva_linea_id:
            lin_n = EmLinea.query.get(nueva_linea_id)
            if lin_n:
                lin_n.estado = "ASIGNADA"
                _registrar_mov_recurso(
                    "LINEA", lin_n.id, "TRASLADO" if (mantener_linea and a_ant.linea_id == nueva_linea_id) else "ASIGNADO",
                    eq_orig_id=(a_ant.equipo_id if mantener_linea and a_ant.linea_id == nueva_linea_id else None),
                    eq_dest_id=eq_nuevo.id,
                    emp_orig_id=a_ant.empleado_id, emp_dest_id=a_ant.empleado_id,
                    tit_orig=tit_c, tit_dest=tit_c,
                    fecha_mov=fecha_cambio, motivo=_norm_texto(data.get("motivo") or "Cambio de equipo"),
                    usuario_txt=_nombre_usuario(u),
                )

        # Trasladar correos corporativos del celular anterior al celular de reemplazo si se indica
        if bool(data.get("trasladar_correos", True)) and eq_nuevo.tipo in ("CELULAR", "TABLET"):
            for cor_m in EmCorreo.query.filter_by(equipo_id=a_ant.equipo_id).all():
                cor_m.equipo_id = eq_nuevo.id
                cor_m.empleado_id = a_ant.empleado_id
                cor_m.titular_nombre = tit_c or None
                cor_m.estado = "EN_USO"
                cor_m.actualizado_en = _ahora_lima()
                _registrar_mov_recurso(
                    "CORREO", cor_m.id, "TRASLADO",
                    eq_orig_id=a_ant.equipo_id, eq_dest_id=eq_nuevo.id,
                    emp_orig_id=a_ant.empleado_id, emp_dest_id=a_ant.empleado_id,
                    tit_orig=tit_c, tit_dest=tit_c,
                    fecha_mov=fecha_cambio, motivo=_norm_texto(data.get("motivo") or "Cambio de equipo"),
                    usuario_txt=_nombre_usuario(u),
                )

        # 2. Crear nueva asignación tipo CAMBIO
        a_nueva = EmAsignacion(
            codigo_acta=_siguiente_codigo(EmAsignacion, "CMB", "codigo_acta"),
            tipo_movimiento="CAMBIO",
            equipo_id=eq_nuevo.id,
            equipo_anterior_id=a_ant.equipo_id,
            linea_id=nueva_linea_id,
            empleado_id=a_ant.empleado_id,
            es_externo=a_ant.es_externo,
            titular_externo=a_ant.titular_externo,
            titular_dni=a_ant.titular_dni,
            titular_cargo=a_ant.titular_cargo,
            titular_area=a_ant.titular_area,
            fecha_entrega=fecha_cambio,
            estado="ACTIVA",
            condicion_entrega=_norm_texto(data.get("condicion_entrega") or eq_nuevo.condicion or "USADO").upper(),
            condicion_devolucion=cond_dev,
            accesorios_json=a_ant.accesorios_json,
            cargador_marca=_norm_texto(data.get("cargador_marca") or eq_nuevo.cargador_marca or a_ant.cargador_marca).upper() or None,
            cargador_serie=_norm_texto(data.get("cargador_serie") or eq_nuevo.cargador_serie or a_ant.cargador_serie) or None,
            declaracion_jurada_firmada=a_ant.declaracion_jurada_firmada,
            declaracion_jurada_fecha=a_ant.declaracion_jurada_fecha,
            motivo=_norm_texto(data.get("motivo") or "Cambio de equipo"),
            observaciones=_norm_texto(data.get("observaciones")) or None,
            usuario_registro=_nombre_usuario(u),
        )
        eq_nuevo.estado = "ASIGNADO"
        eq_nuevo.actualizado_en = _ahora_lima()
        db.session.add(a_nueva)

        desvincular_app = bool(data.get("desvincular_app", True))
        vinculos_del = 0
        if desvincular_app and a_ant.empleado_id and eq_nuevo.tipo in ("CELULAR", "TABLET"):
            vinculos_del = _desvincular_app_empleado(a_ant.empleado_id)

        db.session.commit()
        return jsonify({
            "ok": True,
            "nueva_asignacion_id": a_nueva.id,
            "codigo_acta": a_nueva.codigo_acta,
            "app_desvinculada": vinculos_del > 0,
            "vinculos_eliminados": vinculos_del,
        })

    @app.route("/api/equipos_moviles/asignaciones/<int:asig_id>/vacaciones", methods=["POST"])
    def em_custodia_vacaciones(asig_id):
        u, err = _exigir("gestionar")
        if err:
            return err
        a = EmAsignacion.query.get(asig_id)
        if not a or a.estado != "ACTIVA":
            return jsonify({"error": "La asignación debe estar ACTIVA para pasar a custodia por vacaciones"}), 400
        data = request.get_json(silent=True) or {}
        a.estado = "EN_VACACIONES"
        a.fecha_vac_inicio = _parse_date(data.get("fecha_vac_inicio")) or _hoy_lima()
        a.fecha_vac_fin = _parse_date(data.get("fecha_vac_fin"))
        if data.get("observaciones"):
            a.observaciones = ((a.observaciones or "") + f"\n[Custodia Vacaciones {_nombre_usuario(u)}]: {_norm_texto(data['observaciones'])}").strip()
        eq = EmEquipo.query.get(a.equipo_id)
        if eq:
            eq.estado = "EN_CUSTODIA_VACACIONES"
            eq.actualizado_en = _ahora_lima()
        desvincular_app = bool(data.get("desvincular_app", True))
        vinculos_del = 0
        if desvincular_app and a.empleado_id and eq and eq.tipo in ("CELULAR", "TABLET"):
            vinculos_del = _desvincular_app_empleado(a.empleado_id)
        db.session.commit()
        return jsonify({"ok": True, "app_desvinculada": vinculos_del > 0, "vinculos_eliminados": vinculos_del})

    @app.route("/api/equipos_moviles/asignaciones/<int:asig_id>/retornar_vacaciones", methods=["POST"])
    def em_retornar_vacaciones(asig_id):
        u, err = _exigir("gestionar")
        if err:
            return err
        a = EmAsignacion.query.get(asig_id)
        if not a or a.estado != "EN_VACACIONES":
            return jsonify({"error": "La asignación no está en custodia por vacaciones"}), 400
        a.estado = "ACTIVA"
        a.observaciones = ((a.observaciones or "") + f"\n[Retorno Vacaciones {_hoy_lima().strftime('%d/%m/%Y')} - {_nombre_usuario(u)}]: Equipo reentregado al colaborador.").strip()
        eq = EmEquipo.query.get(a.equipo_id)
        if eq:
            eq.estado = "ASIGNADO"
            eq.actualizado_en = _ahora_lima()
        db.session.commit()
        return jsonify({"ok": True})

    # =========================================================================
    # 5. INCIDENCIAS, SOPORTE TÉCNICO Y DESCUENTOS RRHH (Flujo 7 Pasos)
    # =========================================================================
    @app.route("/api/equipos_moviles/incidencias", methods=["GET"])
    def em_listar_incidencias():
        _, err = _exigir("ver")
        if err:
            return err
        tipo = (request.args.get("tipo") or "").strip().upper()
        estado = (request.args.get("estado") or "").strip().upper()
        est_desc = (request.args.get("estado_descuento") or "").strip().upper()
        solo_desc = request.args.get("solo_descuentos") == "1"
        emp_id = request.args.get("empleado_id", type=int)
        q = (request.args.get("q") or "").strip().lower()

        eq_map, lin_map, emp_map = _cargar_mapas()
        docs_by_inc = defaultdict(list)
        for d in EmDocumento.query.filter(EmDocumento.incidencia_id.isnot(None)).order_by(EmDocumento.id.desc()).all():
            docs_by_inc[d.incidencia_id].append({
                "id": d.id, "tipo_documento": d.tipo_documento, "nombre_original": d.nombre_original,
                "descripcion": d.descripcion or "", "mime_type": d.mime_type or "",
                "creado_en": d.creado_en.strftime("%d/%m/%Y %H:%M") if d.creado_en else "",
                "url": f"/api/equipos_moviles/documentos/{d.id}/archivo",
            })

        query = EmIncidencia.query.order_by(EmIncidencia.id.desc())
        if tipo:
            query = query.filter(EmIncidencia.tipo == tipo)
        if estado:
            query = query.filter(EmIncidencia.estado == estado)
        if est_desc:
            query = query.filter(EmIncidencia.estado_descuento == est_desc)
        if emp_id:
            query = query.filter(EmIncidencia.empleado_id == emp_id)

        out = []
        for inc in query.all():
            if solo_desc and not (inc.aplica_descuento or inc.estado_descuento != "NO_APLICA" or inc.hubo_negligencia == "SI"):
                continue
            d = _inc_dict(inc, eq_map, emp_map, lin_map, docs_by_inc)
            if q:
                blob = f"{d['codigo_incidencia']} {d['colaborador']} {d['dni']} {d['area']} {d['equipo_marca_modelo']} {d['equipo_imei']} {d['subtipo_dano']} {d['descripcion_hechos']} {d['soporte_proveedor']}".lower()
                if q not in blob:
                    continue
            out.append(d)
        return jsonify({"incidencias": out, "total": len(out)})

    @app.route("/api/equipos_moviles/incidencias", methods=["POST"])
    def em_crear_incidencia():
        u, err = _exigir("gestionar")
        if err:
            return err
        data = request.get_json(silent=True) or {}
        equipo_id = data.get("equipo_id")
        if not equipo_id:
            return jsonify({"error": "Debe seleccionar el equipo afectado"}), 400
        eq = EmEquipo.query.get(int(equipo_id))
        if not eq:
            return jsonify({"error": "Equipo no encontrado"}), 404

        tipo = (data.get("tipo") or "DANO_CAMPO").strip().upper()
        asig_ref_id = data.get("asignacion_id")
        asig_act = None
        if asig_ref_id:
            asig_act = EmAsignacion.query.get(int(asig_ref_id))
        if not asig_act:
            asig_act = EmAsignacion.query.filter(
                EmAsignacion.equipo_id == eq.id,
                EmAsignacion.estado.in_(["ACTIVA", "EN_VACACIONES"]),
            ).order_by(EmAsignacion.id.desc()).first()

        empleado_id = data.get("empleado_id") or (asig_act.empleado_id if asig_act else None)
        emp = Empleado.query.get(int(empleado_id)) if empleado_id else None
        linea_id = data.get("linea_id") or (asig_act.linea_id if asig_act else None)

        aplica_desc = bool(data.get("aplica_descuento"))
        monto_desc = _parse_decimal(data.get("monto_descuento"))
        estado_desc = "PENDIENTE" if (aplica_desc or (monto_desc and monto_desc > 0)) else "NO_APLICA"

        paso = int(data.get("paso_actual") or (3 if tipo in ("ROBO", "PERDIDA") and data.get("denuncia_policial") == "SI" else 2))
        estado_inc = (data.get("estado") or ("EN_SOPORTE" if tipo == "REPARACION" else "REPORTADO")).strip().upper()

        inc = EmIncidencia(
            codigo_incidencia=_siguiente_codigo(EmIncidencia, "INC", "codigo_incidencia"),
            tipo=tipo,
            subtipo_dano=_norm_texto(data.get("subtipo_dano")).upper() or None,
            equipo_id=eq.id,
            linea_id=int(linea_id) if linea_id else None,
            asignacion_id=asig_act.id if asig_act else None,
            empleado_id=emp.id_empleado if emp else None,
            titular_nombre=_nombre_empleado(emp) if emp else _norm_texto(data.get("titular_nombre") or (asig_act.titular_externo if asig_act else "")),
            titular_dni=(emp.dni if emp else _norm_texto(data.get("titular_dni") or (asig_act.titular_dni if asig_act else ""))) or None,
            titular_area=(emp.area if emp else _norm_texto(data.get("titular_area") or (asig_act.titular_area if asig_act else ""))) or None,
            titular_cargo=(emp.cargo if emp else _norm_texto(data.get("titular_cargo") or (asig_act.titular_cargo if asig_act else ""))) or None,
            supervisor_nombre=_norm_texto(data.get("supervisor_nombre")) or None,
            fecha_incidente=_parse_date(data.get("fecha_incidente")) or _hoy_lima(),
            hora_incidente=_norm_texto(data.get("hora_incidente")) or None,
            fecha_reporte=_parse_date(data.get("fecha_reporte")) or _hoy_lima(),
            lugar_hechos=_norm_texto(data.get("lugar_hechos")) or None,
            distrito=_norm_texto(data.get("distrito")) or None,
            ruta_asignada=_norm_texto(data.get("ruta_asignada")) or None,
            zona_asignada=_norm_texto(data.get("zona_asignada")) or None,
            equipo_operativo=(data.get("equipo_operativo") or "NO").strip().upper(),
            accesorios_afectados=_norm_texto(data.get("accesorios_afectados")) or None,
            descripcion_hechos=_norm_texto(data.get("descripcion_hechos")) or None,
            acciones_colaborador=_norm_texto(data.get("acciones_colaborador")) or None,
            paso_actual=paso,
            estado=estado_inc,
            correo_formal_enviado=bool(data.get("correo_formal_enviado")),
            correo_formal_fecha=_parse_date(data.get("correo_formal_fecha")),
            denuncia_policial=(data.get("denuncia_policial") or ("EN_TRAMITE" if tipo in ("ROBO", "PERDIDA") else "NO_APLICA")).strip().upper(),
            nro_denuncia_comisaria=_norm_texto(data.get("nro_denuncia_comisaria")) or None,
            bloqueo_linea=(data.get("bloqueo_linea") or "N/A").strip().upper(),
            bloqueo_linea_fecha=_norm_texto(data.get("bloqueo_linea_fecha")) or None,
            bloqueo_linea_resp=_norm_texto(data.get("bloqueo_linea_resp")) or None,
            bloqueo_imei=(data.get("bloqueo_imei") or "N/A").strip().upper(),
            bloqueo_imei_fecha=_norm_texto(data.get("bloqueo_imei_fecha")) or None,
            bloqueo_imei_resp=_norm_texto(data.get("bloqueo_imei_resp")) or None,
            recepcion_pantalla=(data.get("recepcion_pantalla") or "").strip().upper() or None,
            recepcion_tactil=(data.get("recepcion_tactil") or "").strip().upper() or None,
            recepcion_enciende=(data.get("recepcion_enciende") or "").strip().upper() or None,
            recepcion_bateria=(data.get("recepcion_bateria") or "").strip().upper() or None,
            soporte_fecha_envio=_parse_date(data.get("soporte_fecha_envio")),
            soporte_proveedor=_norm_texto(data.get("soporte_proveedor")) or None,
            soporte_diagnostico=_norm_texto(data.get("soporte_diagnostico")) or None,
            soporte_reparacion=_norm_texto(data.get("soporte_reparacion")) or None,
            soporte_repuestos=_norm_texto(data.get("soporte_repuestos")) or None,
            soporte_costo=_parse_decimal(data.get("soporte_costo")),
            intervencion_tipo=_norm_texto(data.get("intervencion_tipo")) or None,
            intervencion_lugar=_norm_texto(data.get("intervencion_lugar")) or None,
            intervencion_impactos_json=json.dumps(data.get("intervencion_impactos") or [], ensure_ascii=False),
            intervencion_acciones_json=json.dumps(data.get("intervencion_acciones") or [], ensure_ascii=False),
            informe_tecnico_ti=_norm_texto(data.get("informe_tecnico_ti")) or None,
            hubo_negligencia=(data.get("hubo_negligencia") or "PENDIENTE").strip().upper(),
            aplica_descuento=aplica_desc,
            monto_descuento=monto_desc,
            cuotas_descuento=max(1, int(data.get("cuotas_descuento") or 1)),
            estado_descuento=estado_desc,
            medida_disciplinaria=(data.get("medida_disciplinaria") or "NINGUNA").strip().upper(),
            observacion_rrhh=_norm_texto(data.get("observacion_rrhh")) or None,
            creado_por=_nombre_usuario(u),
        )
        db.session.add(inc)

        # Actualizar estado de equipo / asignación / línea según tipo de incidente
        modo_robo_res = {"ok": False, "usuarios_afectados": 0, "gps": None}
        if tipo in ("ROBO", "PERDIDA"):
            eq.estado = "ROBADO" if tipo == "ROBO" else "PERDIDO"
            eq.actualizado_en = _ahora_lima()
            if asig_act:
                asig_act.estado = "CERRADA_INCIDENTE"
                asig_act.fecha_devolucion = _hoy_lima()
                asig_act.condicion_devolucion = f"CERRADO POR {tipo}"
            if inc.bloqueo_linea == "SI" and linea_id:
                lin = EmLinea.query.get(int(linea_id))
                if lin:
                    lin.estado = "BLOQUEADA"
                    lin.actualizado_en = _ahora_lima()
            # Integración 1: Activar Modo Robo en Monitoreo (GPS cada 20s) y capturar última ubicación
            if bool(data.get("activar_modo_robo", True)) and inc.empleado_id:
                modo_robo_res = _set_modo_robo_empleado(inc.empleado_id, True, _nombre_usuario(u))
                gps = modo_robo_res.get("gps")
                if gps and gps.get("lat") is not None and gps.get("lon") is not None:
                    bloque_gps = (
                        f"[TELEMETRÍA GPS AUTOMÁTICA - MONITOREO TECHDITO]\n"
                        f"Última ubicación registrada: {gps['lat']:.6f}, {gps['lon']:.6f} "
                        f"(Fecha GPS: {gps.get('fecha_ubicacion') or gps.get('ultimo_contacto') or '-'}, "
                        f"Batería: {gps.get('bateria') if gps.get('bateria') is not None else '-'}%, "
                        f"Modelo App: {gps.get('modelo_app') or '-'})\n"
                        f"Mapa: https://www.google.com/maps?q={gps['lat']:.6f},{gps['lon']:.6f}\n"
                        f"Modo Robo activado automáticamente (rastreo cada 20s)."
                    )
                    inc.informe_tecnico_ti = ((inc.informe_tecnico_ti or "") + "\n\n" + bloque_gps).strip()
        elif data.get("enviar_a_soporte") or tipo == "REPARACION":
            eq.estado = "EN_SOPORTE"
            eq.condicion = "DANADO"
            eq.actualizado_en = _ahora_lima()

        db.session.commit()
        return jsonify({
            "ok": True,
            "id": inc.id,
            "codigo_incidencia": inc.codigo_incidencia,
            "modo_robo_activado": bool(modo_robo_res.get("ok")),
            "gps_capturado": modo_robo_res.get("gps"),
        }), 201

    @app.route("/api/equipos_moviles/incidencias/<int:inc_id>", methods=["PUT"])
    def em_actualizar_incidencia(inc_id):
        _, err = _exigir("gestionar")
        if err:
            return err
        inc = EmIncidencia.query.get(inc_id)
        if not inc:
            return jsonify({"error": "Incidencia no encontrada"}), 404
        data = request.get_json(silent=True) or {}

        campos_str = [
            "subtipo_dano", "supervisor_nombre", "hora_incidente", "lugar_hechos", "distrito",
            "ruta_asignada", "zona_asignada", "equipo_operativo", "accesorios_afectados",
            "descripcion_hechos", "acciones_colaborador", "denuncia_policial", "nro_denuncia_comisaria",
            "bloqueo_linea", "bloqueo_linea_fecha", "bloqueo_linea_resp", "bloqueo_imei",
            "bloqueo_imei_fecha", "bloqueo_imei_resp", "recepcion_pantalla", "recepcion_tactil",
            "recepcion_enciende", "recepcion_bateria", "soporte_proveedor", "soporte_diagnostico",
            "soporte_reparacion", "soporte_repuestos", "soporte_estado_final", "conformidad_enciende",
            "conformidad_pantalla", "conformidad_tactil", "conformidad_llamada", "intervencion_tipo",
            "intervencion_lugar", "informe_tecnico_ti", "hubo_negligencia", "medida_disciplinaria",
            "observacion_rrhh", "estado",
        ]
        for c in campos_str:
            if c in data:
                val = _norm_texto(data[c])
                if c in ("subtipo_dano", "equipo_operativo", "denuncia_policial", "bloqueo_linea", "bloqueo_imei",
                         "recepcion_pantalla", "recepcion_tactil", "recepcion_enciende", "recepcion_bateria",
                         "soporte_estado_final", "conformidad_enciende", "conformidad_pantalla", "conformidad_tactil",
                         "conformidad_llamada", "hubo_negligencia", "medida_disciplinaria", "estado"):
                    val = val.upper()
                setattr(inc, c, val or None)

        campos_fecha = [
            "fecha_incidente", "fecha_reporte", "correo_formal_fecha",
            "soporte_fecha_envio", "soporte_fecha_retorno", "soporte_fecha_entrega",
        ]
        for cf in campos_fecha:
            if cf in data:
                setattr(inc, cf, _parse_date(data[cf]))

        if "paso_actual" in data and data["paso_actual"]:
            inc.paso_actual = max(1, min(7, int(data["paso_actual"])))
        if "correo_formal_enviado" in data:
            inc.correo_formal_enviado = bool(data["correo_formal_enviado"])
            if inc.correo_formal_enviado and not inc.correo_formal_fecha:
                inc.correo_formal_fecha = _hoy_lima()
        if "soporte_costo" in data:
            inc.soporte_costo = _parse_decimal(data["soporte_costo"])
        if "aplica_descuento" in data:
            inc.aplica_descuento = bool(data["aplica_descuento"])
            if inc.aplica_descuento and inc.estado_descuento == "NO_APLICA":
                inc.estado_descuento = "PENDIENTE"
            elif not inc.aplica_descuento and inc.estado_descuento == "PENDIENTE":
                inc.estado_descuento = "NO_APLICA"
        if "monto_descuento" in data:
            inc.monto_descuento = _parse_decimal(data["monto_descuento"])
        if "cuotas_descuento" in data and data["cuotas_descuento"]:
            inc.cuotas_descuento = max(1, int(data["cuotas_descuento"]))
        if "intervencion_impactos" in data:
            inc.intervencion_impactos_json = json.dumps(data["intervencion_impactos"] or [], ensure_ascii=False)
        if "intervencion_acciones" in data:
            inc.intervencion_acciones_json = json.dumps(data["intervencion_acciones"] or [], ensure_ascii=False)

        # Sincronizar bloqueo de línea / retorno de soporte con inventario
        if inc.bloqueo_linea == "SI" and inc.linea_id:
            lin = EmLinea.query.get(inc.linea_id)
            if lin:
                lin.estado = "BLOQUEADA"
                lin.actualizado_en = _ahora_lima()
        if data.get("actualizar_estado_equipo"):
            eq = EmEquipo.query.get(inc.equipo_id)
            if eq:
                eq.estado = str(data["actualizar_estado_equipo"]).strip().upper()
                if inc.soporte_estado_final == "CONFORME":
                    eq.condicion = "REPARADO"
                eq.actualizado_en = _ahora_lima()

        # Integración 1: Activar o desactivar Modo Robo desde la gestión de la incidencia
        mr_accion = (data.get("modo_robo_accion") or "").strip().lower()
        modo_robo_estado = None
        if mr_accion in ("activar", "desactivar") and inc.empleado_id:
            u_act = _usuario_actual(Usuario)
            _set_modo_robo_empleado(inc.empleado_id, mr_accion == "activar", _nombre_usuario(u_act))
            modo_robo_estado = (mr_accion == "activar")

        inc.actualizado_en = _ahora_lima()
        db.session.commit()
        return jsonify({"ok": True, "modo_robo_activo": modo_robo_estado})

    @app.route("/api/equipos_moviles/incidencias/<int:inc_id>/evidencia_gps", methods=["GET"])
    def em_evidencia_gps_incidencia(inc_id):
        """
        Integración 5: Contrasta una incidencia con el recorrido GPS real de Monitoreo
        en la fecha del incidente (ubicación más cercana a hora_incidente, paradas, batería y km).
        """
        _, err = _exigir("ver")
        if err:
            return err
        inc = EmIncidencia.query.get(inc_id)
        if not inc:
            return jsonify({"error": "Incidencia no encontrada"}), 404
        if not inc.empleado_id:
            return jsonify({"ok": True, "tiene_datos": False, "mensaje": "La incidencia no está vinculada a un colaborador de planilla."})

        fecha_str = (request.args.get("fecha") or "").strip()
        fecha_obj = _parse_date(fecha_str) or inc.fecha_incidente or _hoy_lima()
        inicio = datetime.combine(fecha_obj, datetime.min.time())
        fin = inicio + timedelta(days=1)

        try:
            usuarios = Usuario.query.filter_by(id_empleado=int(inc.empleado_id)).all()
            if not usuarios:
                return jsonify({"ok": True, "tiene_datos": False, "fecha": fecha_obj.isoformat(), "mensaje": "El colaborador no tiene cuenta móvil registrada en Monitoreo."})
            uids = [int(u.id_usuario) for u in usuarios]
            placeholders = ",".join(str(x) for x in uids)
            rows = db.session.execute(text(f"""
                SELECT fecha_hora, lat, lon, precision_m, velocidad, bateria
                FROM ubicacion_operario
                WHERE id_usuario IN ({placeholders})
                  AND fecha_hora >= :ini AND fecha_hora < :fin
                ORDER BY fecha_hora ASC
            """), {"ini": inicio, "fin": fin}).fetchall()

            estado_actual = _telemetria_por_empleado([int(inc.empleado_id)]).get(int(inc.empleado_id))
            puntos = []
            for r in rows:
                fh = r[0]
                puntos.append({
                    "fecha_hora": fh,
                    "hora": fh.strftime("%H:%M:%S") if fh else "",
                    "lat": float(r[1]),
                    "lon": float(r[2]),
                    "precision": int(round(r[3])) if r[3] is not None else None,
                    "velocidad": round(float(r[4]), 1) if r[4] is not None else None,
                    "bateria": int(r[5]) if r[5] is not None else None,
                })

            if not puntos:
                texto_sin = (
                    f"[CONTRASTE GPS MONITOREO — {fecha_obj.strftime('%d/%m/%Y')}]\n"
                    f"No se registraron puntos GPS de la app TECHDITO para el colaborador en esta fecha."
                )
                if estado_actual and estado_actual.get("ultimo_contacto"):
                    texto_sin += (
                        f" Último contacto conocido: {estado_actual['ultimo_contacto']}"
                        f" (Batería: {estado_actual.get('bateria') if estado_actual.get('bateria') is not None else '-'}%, "
                        f"Modelo App: {estado_actual.get('modelo_app') or '-'})."
                    )
                return jsonify({
                    "ok": True,
                    "tiene_datos": False,
                    "fecha": fecha_obj.isoformat(),
                    "hora_incidente": inc.hora_incidente or "",
                    "puntos": [],
                    "resumen": {"puntos": 0, "distancia_km": 0, "paradas": [], "bateria_min": None, "bateria_max": None},
                    "punto_cercano": None,
                    "estado_actual": estado_actual,
                    "texto_informe": texto_sin,
                })

            resumen = (
                _mon_resumen_recorrido(puntos, _MON_CFG)
                if _mon_resumen_recorrido is not None
                else {"puntos": len(puntos), "distancia_km": 0, "paradas": [], "inicio": puntos[0]["hora"][:5], "fin": puntos[-1]["hora"][:5]}
            )
            bats = [p["bateria"] for p in puntos if p["bateria"] is not None]
            resumen["bateria_min"] = min(bats) if bats else None
            resumen["bateria_max"] = max(bats) if bats else None

            # Buscar el punto GPS más cercano a la hora declarada del incidente
            target_dt = None
            h_txt = (inc.hora_incidente or "").strip().upper()
            m_h = re.search(r"(\d{1,2})\s*:\s*(\d{2})\s*(AM|PM)?", h_txt)
            if m_h:
                hh = int(m_h.group(1))
                mm = int(m_h.group(2))
                ampm = m_h.group(3)
                if ampm == "PM" and hh < 12:
                    hh += 12
                elif ampm == "AM" and hh == 12:
                    hh = 0
                if 0 <= hh <= 23 and 0 <= mm <= 59:
                    target_dt = datetime.combine(fecha_obj, datetime.min.time()).replace(hour=hh, minute=mm)

            punto_cercano = None
            if target_dt:
                mejor = min(puntos, key=lambda p: abs((p["fecha_hora"] - target_dt).total_seconds()))
                diff_min = int(round(abs((mejor["fecha_hora"] - target_dt).total_seconds()) / 60.0))
                punto_cercano = {
                    "hora": mejor["hora"],
                    "lat": mejor["lat"],
                    "lon": mejor["lon"],
                    "bateria": mejor["bateria"],
                    "precision": mejor["precision"],
                    "diferencia_min": diff_min,
                    "maps_url": f"https://www.google.com/maps?q={mejor['lat']:.6f},{mejor['lon']:.6f}",
                }
            else:
                ult_p = puntos[-1]
                punto_cercano = {
                    "hora": ult_p["hora"],
                    "lat": ult_p["lat"],
                    "lon": ult_p["lon"],
                    "bateria": ult_p["bateria"],
                    "precision": ult_p["precision"],
                    "diferencia_min": None,
                    "maps_url": f"https://www.google.com/maps?q={ult_p['lat']:.6f},{ult_p['lon']:.6f}",
                }

            lineas_inf = [
                f"[CONTRASTE GPS MONITOREO — {fecha_obj.strftime('%d/%m/%Y')}]",
                f"Actividad GPS registrada: {resumen.get('inicio') or '-'} a {resumen.get('fin') or '-'} "
                f"({resumen.get('puntos', len(puntos))} puntos, {resumen.get('distancia_km', 0)} km recorridos, "
                f"{len(resumen.get('paradas') or [])} parada(s)).",
            ]
            if resumen["bateria_min"] is not None:
                lineas_inf.append(f"Batería en ruta: mín. {resumen['bateria_min']}% / máx. {resumen['bateria_max']}%.")
            if punto_cercano:
                etq_p = (
                    f"Punto GPS más cercano a la hora declarada ({inc.hora_incidente}) [dif. {punto_cercano['diferencia_min']} min]"
                    if punto_cercano["diferencia_min"] is not None
                    else "Último punto GPS registrado ese día"
                )
                lineas_inf.append(
                    f"{etq_p}: {punto_cercano['hora']} -> {punto_cercano['lat']:.6f}, {punto_cercano['lon']:.6f} "
                    f"(Bat: {punto_cercano['bateria'] if punto_cercano['bateria'] is not None else '-'}%) "
                    f"| Mapa: {punto_cercano['maps_url']}"
                )
            if estado_actual and estado_actual.get("modelo_app"):
                lineas_inf.append(f"Modelo reportado por app TECHDITO: {estado_actual['modelo_app']}.")

            # Serializar puntos compactos para el mini mapa Leaflet
            pts_out = [{
                "h": p["hora"], "lat": p["lat"], "lon": p["lon"],
                "bat": p["bateria"], "prec": p["precision"], "vel": p["velocidad"],
            } for p in puntos]

            return jsonify({
                "ok": True,
                "tiene_datos": True,
                "fecha": fecha_obj.isoformat(),
                "hora_incidente": inc.hora_incidente or "",
                "usuario": usuarios[0].user,
                "puntos": pts_out,
                "resumen": resumen,
                "punto_cercano": punto_cercano,
                "estado_actual": estado_actual,
                "texto_informe": "\n".join(lineas_inf),
            })
        except Exception as e_ev:
            log.warning("[EQUIPOS_MOVILES] Error consultando evidencia GPS: %s", e_ev)
            try:
                db.session.rollback()
            except Exception:
                pass
            return jsonify({"ok": False, "error": "No se pudo consultar el recorrido GPS de Monitoreo."}), 500

    @app.route("/api/equipos_moviles/incidencias/<int:inc_id>/aplicar_descuento", methods=["POST"])
    def em_aplicar_descuento(inc_id):
        """
        Resolución RRHH / Administración (Paso 7 del Anexo I):
        Aprueba, exonera o marca como descontado y SINCRONIZA automáticamente
        con la tabla `descuentos` de Gestión de Empleados.
        """
        u, err = _exigir("descuentos")
        if err:
            return err
        inc = EmIncidencia.query.get(inc_id)
        if not inc:
            return jsonify({"error": "Incidencia no encontrada"}), 404

        data = request.get_json(silent=True) or {}
        accion = (data.get("accion") or "EN_PLANILLA").strip().upper()
        if accion not in ("EN_PLANILLA", "DESCONTADO", "EXONERADO", "PENDIENTE"):
            return jsonify({"error": "Acción de descuento no válida"}), 400

        if "monto_descuento" in data:
            inc.monto_descuento = _parse_decimal(data["monto_descuento"])
        if "cuotas_descuento" in data and data["cuotas_descuento"]:
            inc.cuotas_descuento = max(1, int(data["cuotas_descuento"]))
        if "medida_disciplinaria" in data:
            inc.medida_disciplinaria = (data["medida_disciplinaria"] or "NINGUNA").strip().upper()
        if "observacion_rrhh" in data:
            inc.observacion_rrhh = _norm_texto(data["observacion_rrhh"]) or None

        if accion in ("EN_PLANILLA", "DESCONTADO"):
            if not inc.monto_descuento or inc.monto_descuento <= 0:
                return jsonify({"error": "Debe indicar un monto de descuento mayor a S/ 0.00"}), 400
            inc.aplica_descuento = True
            inc.estado_descuento = accion
            inc.fecha_descuento = _parse_date(data.get("fecha_descuento")) or _hoy_lima()
            inc.paso_actual = 7

            # Integración directa con tabla `descuentos` de Gestión de Empleados
            if Descuento is not None and inc.empleado_id:
                eq = EmEquipo.query.get(inc.equipo_id)
                eq_txt = f"{eq.marca} {eq.modelo}" if eq else "Equipo móvil"
                desc_txt = f"[{inc.codigo_incidencia}] {inc.tipo} - {eq_txt}"
                if inc.subtipo_dano:
                    desc_txt += f" ({inc.subtipo_dano})"
                if inc.cuotas_descuento > 1:
                    desc_txt += f" [{inc.cuotas_descuento} cuotas]"
                desc_txt = desc_txt[:250]

                desc_obj = Descuento.query.get(inc.descuento_empleado_id) if inc.descuento_empleado_id else None
                if desc_obj:
                    desc_obj.monto = inc.monto_descuento
                    desc_obj.descripcion = desc_txt
                else:
                    desc_obj = Descuento(
                        empleado_id=inc.empleado_id,
                        tipo_descuento="EQUIPO_MOVIL",
                        monto=inc.monto_descuento,
                        descripcion=desc_txt,
                        fecha_registro=_ahora_lima(),
                    )
                    db.session.add(desc_obj)
                    db.session.flush()
                    inc.descuento_empleado_id = desc_obj.id
        elif accion == "EXONERADO":
            inc.aplica_descuento = False
            inc.estado_descuento = "EXONERADO"
            inc.paso_actual = 7
            if Descuento is not None and inc.descuento_empleado_id:
                desc_obj = Descuento.query.get(inc.descuento_empleado_id)
                if desc_obj:
                    db.session.delete(desc_obj)
                inc.descuento_empleado_id = None
        else:
            inc.estado_descuento = "PENDIENTE"

        if data.get("cerrar_incidencia"):
            inc.estado = "CERRADO"
        inc.actualizado_en = _ahora_lima()
        db.session.commit()
        return jsonify({
            "ok": True,
            "estado_descuento": inc.estado_descuento,
            "descuento_empleado_id": inc.descuento_empleado_id,
            "registrado_en_empleados": bool(inc.descuento_empleado_id),
        })

    # =========================================================================
    # 6. DOCUMENTOS ADJUNTOS SEGUROS (Actas firmadas, Denuncias, Fotos)
    # =========================================================================
    @app.route("/api/equipos_moviles/documentos", methods=["GET"])
    def em_listar_documentos():
        _, err = _exigir("ver")
        if err:
            return err
        q = EmDocumento.query.order_by(EmDocumento.id.desc())
        for param, col in [("equipo_id", EmDocumento.equipo_id), ("asignacion_id", EmDocumento.asignacion_id),
                           ("incidencia_id", EmDocumento.incidencia_id), ("empleado_id", EmDocumento.empleado_id)]:
            val = request.args.get(param, type=int)
            if val:
                q = q.filter(col == val)
        docs = q.limit(150).all()
        return jsonify({
            "documentos": [{
                "id": d.id,
                "equipo_id": d.equipo_id,
                "asignacion_id": d.asignacion_id,
                "incidencia_id": d.incidencia_id,
                "empleado_id": d.empleado_id,
                "tipo_documento": d.tipo_documento,
                "nombre_original": d.nombre_original,
                "mime_type": d.mime_type or "",
                "tamano_bytes": d.tamano_bytes or 0,
                "descripcion": d.descripcion or "",
                "subido_por": d.subido_por or "",
                "creado_en": d.creado_en.strftime("%d/%m/%Y %H:%M") if d.creado_en else "",
                "url": f"/api/equipos_moviles/documentos/{d.id}/archivo",
            } for d in docs]
        })

    @app.route("/api/equipos_moviles/documentos/subir", methods=["POST"])
    def em_subir_documento():
        u, err = _exigir("gestionar")
        if err:
            return err
        archivo = request.files.get("archivo")
        if not archivo or not archivo.filename:
            return jsonify({"error": "Seleccione un archivo (PDF o imagen)"}), 400
        ext = os.path.splitext(archivo.filename)[1].lower()
        if ext not in EXTS_PERMITIDAS:
            return jsonify({"error": "Solo se permiten archivos PDF, JPG, PNG o WEBP"}), 400
        raw = archivo.read()
        if len(raw) > MAX_DOC_BYTES:
            return jsonify({"error": "El archivo supera el límite máximo de 12 MB"}), 400
        if not _validar_magic_bytes(raw, ext):
            return jsonify({"error": "El contenido del archivo no corresponde a su extensión (archivo inválido)"}), 400

        nombre_seguro = f"{_hoy_lima().strftime('%Y%m%d')}_{uuid.uuid4().hex[:12]}{ext}"
        ruta_abs = os.path.join(docs_dir, nombre_seguro)
        with open(ruta_abs, "wb") as f:
            f.write(raw)

        equipo_id = request.form.get("equipo_id", type=int)
        asignacion_id = request.form.get("asignacion_id", type=int)
        incidencia_id = request.form.get("incidencia_id", type=int)
        empleado_id = request.form.get("empleado_id", type=int)

        # Autocompletar referencias cruzadas para trazabilidad total
        if asignacion_id and not equipo_id:
            a = EmAsignacion.query.get(asignacion_id)
            if a:
                equipo_id = a.equipo_id
                empleado_id = empleado_id or a.empleado_id
        if incidencia_id and not equipo_id:
            i = EmIncidencia.query.get(incidencia_id)
            if i:
                equipo_id = i.equipo_id
                empleado_id = empleado_id or i.empleado_id
                asignacion_id = asignacion_id or i.asignacion_id

        doc = EmDocumento(
            equipo_id=equipo_id,
            asignacion_id=asignacion_id,
            incidencia_id=incidencia_id,
            empleado_id=empleado_id,
            tipo_documento=(request.form.get("tipo_documento") or "OTRO").strip().upper(),
            nombre_original=archivo.filename[:250],
            ruta_relativa=nombre_seguro,
            mime_type=archivo.mimetype or ("application/pdf" if ext == ".pdf" else "image/jpeg"),
            tamano_bytes=len(raw),
            descripcion=_norm_texto(request.form.get("descripcion")) or None,
            subido_por=_nombre_usuario(u),
        )
        db.session.add(doc)
        if doc.tipo_documento == "DECLARACION_JURADA_FIRMADA" and asignacion_id:
            a = EmAsignacion.query.get(asignacion_id)
            if a:
                a.declaracion_jurada_firmada = True
                a.declaracion_jurada_fecha = _hoy_lima()
        db.session.commit()
        return jsonify({
            "ok": True,
            "id": doc.id,
            "url": f"/api/equipos_moviles/documentos/{doc.id}/archivo",
            "nombre_original": doc.nombre_original,
        }), 201

    @app.route("/api/equipos_moviles/documentos/<int:doc_id>/archivo", methods=["GET"])
    def em_ver_documento(doc_id):
        _, err = _exigir("ver")
        if err:
            return err
        doc = EmDocumento.query.get(doc_id)
        if not doc:
            return jsonify({"error": "Documento no encontrado"}), 404
        ruta_abs = os.path.abspath(os.path.join(docs_dir, os.path.basename(doc.ruta_relativa)))
        if not ruta_abs.startswith(os.path.abspath(docs_dir)) or not os.path.isfile(ruta_abs):
            return jsonify({"error": "Archivo no disponible en servidor"}), 404
        return send_file(ruta_abs, mimetype=doc.mime_type or "application/octet-stream", download_name=doc.nombre_original)

    @app.route("/api/equipos_moviles/documentos/<int:doc_id>", methods=["DELETE"])
    def em_eliminar_documento(doc_id):
        _, err = _exigir("gestionar")
        if err:
            return err
        doc = EmDocumento.query.get(doc_id)
        if not doc:
            return jsonify({"error": "Documento no encontrado"}), 404
        ruta_abs = os.path.abspath(os.path.join(docs_dir, os.path.basename(doc.ruta_relativa)))
        if ruta_abs.startswith(os.path.abspath(docs_dir)) and os.path.isfile(ruta_abs):
            try:
                os.remove(ruta_abs)
            except Exception:
                pass
        db.session.delete(doc)
        db.session.commit()
        return jsonify({"ok": True})

    # =========================================================================
    # 7. GENERACIÓN DE PDFS OFICIALES (10 FORMATOS CONSORCIO ECMAN - RADIAN)
    # =========================================================================
    def _resolver_firmante_sistemas(valor_guardado, emp_map, u_actual=None):
        """Resuelve siempre Apellidos y Nombres reales del encargado de Sistemas para los PDFs."""
        txt = (valor_guardado or "").strip()
        if txt:
            try:
                u_reg = Usuario.query.filter(db.func.lower(Usuario.user) == txt.lower()).first()
                if u_reg and u_reg.id_empleado:
                    emp_u = emp_map.get(u_reg.id_empleado) or Empleado.query.get(u_reg.id_empleado)
                    if emp_u:
                        nom = _nombre_empleado(emp_u)
                        if nom:
                            return nom
            except Exception:
                pass
            if txt.upper() != "SISTEMA":
                return txt
        if u_actual is not None:
            nom_act = _nombre_usuario(u_actual, Empleado)
            if nom_act and nom_act.upper() != "SISTEMA":
                return nom_act
        return ""

    @app.route("/api/equipos_moviles/pdf/asignacion/<int:asig_id>/<tipo_pdf>", methods=["GET"])
    def em_pdf_asignacion(asig_id, tipo_pdf):
        u_actual, err = _exigir("ver")
        if err:
            return err
        a = EmAsignacion.query.get(asig_id)
        if not a:
            return jsonify({"error": "Asignación no encontrada"}), 404
        eq_map, lin_map, emp_map = _cargar_mapas()
        eq = eq_map.get(a.equipo_id)
        emp = emp_map.get(a.empleado_id) if a.empleado_id else None
        lin = lin_map.get(a.linea_id) if a.linea_id else None
        colab = _nombre_empleado(emp) if emp else (a.titular_externo or "")
        dni = (emp.dni if emp else a.titular_dni) or ""
        cargo = (emp.cargo if emp else a.titular_cargo) or ""
        area = (emp.area if emp else a.titular_area) or ""

        base = {
            "codigo_acta": a.codigo_acta or f"ACT-{a.id:04d}",
            "colaborador": colab,
            "dni": dni,
            "cargo": cargo,
            "area": area,
            "telefono_personal": (emp.telefono if emp else "") or "",
            "tipo": eq.tipo if eq else "CELULAR",
            "marca": eq.marca if eq else "",
            "modelo": eq.modelo if eq else "",
            "marca_modelo": f"{eq.marca} {eq.modelo}".strip() if eq else "",
            "especificaciones": (eq.especificaciones or "") if eq else "",
            "numero_serie": (eq.numero_serie or "") if eq else "",
            "imei": " / ".join(x for x in (eq.imei1, eq.imei2) if x) if eq else "",
            "imei_serie": " / ".join(x for x in (eq.imei1, eq.numero_serie) if x) if eq else "",
            "condicion": a.condicion_entrega or (eq.condicion if eq else "USADO"),
            "condicion_devolucion": a.condicion_devolucion or "BUEN ESTADO",
            "linea_numero": lin.numero if lin else "",
            "operador": lin.operador if lin else "ENTEL",
            "iccid": lin.iccid if lin else "",
            "accesorios_texto": _accesorios_a_texto(a.accesorios_json),
            "cargador_marca": a.cargador_marca or (eq.cargador_marca if eq else "") or "",
            "cargador_serie": a.cargador_serie or (eq.cargador_serie if eq else "") or "",
            "fecha_entrega": a.fecha_entrega,
            "fecha_devolucion": a.fecha_devolucion,
            "fecha_vac_inicio": a.fecha_vac_inicio,
            "fecha_vac_fin": a.fecha_vac_fin,
            "motivo": a.motivo or "",
            "observaciones": a.observaciones or "",
            "usuario_registro": _resolver_firmante_sistemas(a.usuario_registro, emp_map, u_actual),
        }

        if tipo_pdf == "entrega_celular":
            pdf_bytes = pdf_gen.generar_acta_entrega_celular(base, logo_path)
            fname = f"Acta_Entrega_Celular_{base['codigo_acta']}.pdf"
        elif tipo_pdf == "entrega_cargador":
            # Si pertenece a un lote, agrupa todos los Power Banks del mismo lote
            items = []
            if a.lote_acta:
                for x in EmAsignacion.query.filter_by(lote_acta=a.lote_acta).order_by(EmAsignacion.id.asc()).all():
                    xe = eq_map.get(x.equipo_id)
                    if xe:
                        items.append({
                            "marca": xe.marca, "modelo": xe.modelo,
                            "especificaciones": xe.especificaciones or "20000 mAH",
                            "numero_serie": xe.numero_serie or "-",
                            "condicion": x.condicion_entrega or xe.condicion or "NUEVO EN CAJA",
                        })
            if not items:
                items = [{
                    "marca": base["marca"] or "XIAOMI", "modelo": base["modelo"] or "POWER BANK",
                    "especificaciones": base["especificaciones"] or "20000 mAH",
                    "numero_serie": base["numero_serie"] or "-", "condicion": base["condicion"] or "NUEVO EN CAJA",
                }]
            base["items"] = items
            pdf_bytes = pdf_gen.generar_acta_entrega_cargador(base, logo_path)
            fname = f"Acta_Entrega_Cargador_{base['codigo_acta']}.pdf"
        elif tipo_pdf == "devolucion":
            inc_dev = EmIncidencia.query.filter_by(asignacion_id=a.id).order_by(EmIncidencia.id.desc()).first()
            base["estado_asignacion"] = a.estado or ""
            if inc_dev:
                base["incidencia_devolucion"] = {
                    "codigo": inc_dev.codigo_incidencia or f"INC-{inc_dev.id:04d}",
                    "tipo": inc_dev.tipo or "",
                    "subtipo": inc_dev.subtipo_dano or "",
                    "accesorios_afectados": inc_dev.accesorios_afectados or "",
                    "denuncia_policial": inc_dev.denuncia_policial or "",
                    "nro_denuncia": inc_dev.nro_denuncia_comisaria or "",
                    "aplica_descuento": bool(inc_dev.aplica_descuento),
                    "monto_descuento": float(inc_dev.monto_descuento or 0),
                    "estado_descuento": inc_dev.estado_descuento or "",
                    "descripcion": inc_dev.descripcion_hechos or "",
                }
            pdf_bytes = pdf_gen.generar_acta_devolucion(base, logo_path)
            fname = f"Acta_Devolucion_{base['codigo_acta']}.pdf"
        elif tipo_pdf == "cambio":
            eq_ant = eq_map.get(a.equipo_anterior_id) if a.equipo_anterior_id else None
            asig_ant = None
            if a.equipo_anterior_id:
                q_ant = EmAsignacion.query.filter(
                    EmAsignacion.equipo_id == a.equipo_anterior_id,
                    EmAsignacion.id != a.id,
                )
                if a.empleado_id:
                    q_ant = q_ant.filter(EmAsignacion.empleado_id == a.empleado_id)
                elif a.titular_dni:
                    q_ant = q_ant.filter(EmAsignacion.titular_dni == a.titular_dni)
                asig_ant = (
                    q_ant.filter(EmAsignacion.id < a.id)
                    .order_by(EmAsignacion.id.desc())
                    .first()
                    or q_ant.order_by(EmAsignacion.id.desc()).first()
                )
            lin_ant = lin_map.get(asig_ant.linea_id) if (asig_ant and asig_ant.linea_id) else None
            lin_ant_num = (lin_ant.numero if lin_ant else "") or "-"
            base["anterior"] = {
                "marca_modelo": f"{eq_ant.marca} {eq_ant.modelo}".strip() if eq_ant else "-",
                "imei": " / ".join(x for x in (eq_ant.imei1, eq_ant.imei2) if x) if eq_ant else "-",
                "numero_serie": (eq_ant.numero_serie or "-") if eq_ant else "-",
                "linea_numero": lin_ant_num,
                "condicion": (
                    a.condicion_devolucion
                    or (asig_ant.condicion_devolucion if asig_ant else None)
                    or "USADO"
                ),
                "cargador_marca": (
                    (asig_ant.cargador_marca if asig_ant else None)
                    or (eq_ant.cargador_marca if eq_ant else None)
                    or "-"
                ),
                "cargador_serie": (
                    (asig_ant.cargador_serie if asig_ant else None)
                    or (eq_ant.cargador_serie if eq_ant else None)
                    or "-"
                ),
            }
            base["nuevo"] = {
                "marca_modelo": base["marca_modelo"],
                "imei": base["imei"],
                "numero_serie": base["numero_serie"],
                "linea_numero": base["linea_numero"] or "-",
                "condicion": base["condicion"],
                "cargador_marca": base["cargador_marca"] or "-",
                "cargador_serie": base["cargador_serie"] or "-",
            }
            pdf_bytes = pdf_gen.generar_acta_cambio(base, logo_path)
            fname = f"Acta_Cambio_{base['codigo_acta']}.pdf"
        elif tipo_pdf == "vacaciones":
            pdf_bytes = pdf_gen.generar_ficha_vacaciones(base, logo_path)
            fname = f"Ficha_Vacaciones_{base['codigo_acta']}.pdf"
        elif tipo_pdf == "declaracion_jurada":
            base["fecha"] = a.declaracion_jurada_fecha or a.fecha_entrega or _hoy_lima()
            pdf_bytes = pdf_gen.generar_declaracion_jurada(base, logo_path)
            fname = f"Declaracion_Jurada_POL_TI_001_{dni or a.id}.pdf"
        elif tipo_pdf == "politica_ti":
            pdf_bytes = pdf_gen.generar_politica_seguridad_ti(base, logo_path)
            fname = "Politica_Seguridad_Informacion_POL_TI_001.pdf"
        else:
            return jsonify({"error": "Tipo de PDF no reconocido"}), 400

        return send_file(io.BytesIO(pdf_bytes), mimetype="application/pdf", download_name=fname)

    @app.route("/api/equipos_moviles/pdf/incidencia/<int:inc_id>/<tipo_pdf>", methods=["GET"])
    def em_pdf_incidencia(inc_id, tipo_pdf):
        u_actual, err = _exigir("ver")
        if err:
            return err
        inc = EmIncidencia.query.get(inc_id)
        if not inc:
            return jsonify({"error": "Incidencia no encontrada"}), 404
        eq_map, lin_map, emp_map = _cargar_mapas()
        eq = eq_map.get(inc.equipo_id)
        emp = emp_map.get(inc.empleado_id) if inc.empleado_id else None
        lin = lin_map.get(inc.linea_id) if inc.linea_id else None
        docs = EmDocumento.query.filter_by(incidencia_id=inc.id).all()
        fotos_paths = []
        for d in docs:
            if (d.mime_type or "").startswith("image/"):
                p = os.path.abspath(os.path.join(docs_dir, os.path.basename(d.ruta_relativa)))
                if os.path.isfile(p):
                    fotos_paths.append(p)

        datos = {
            "codigo_incidencia": inc.codigo_incidencia or f"INC-{inc.id:04d}",
            "tipo": inc.tipo,
            "colaborador": _nombre_empleado(emp) if emp else (inc.titular_nombre or ""),
            "dni": (emp.dni if emp else inc.titular_dni) or "",
            "cargo": (emp.cargo if emp else inc.titular_cargo) or "",
            "area": (emp.area if emp else inc.titular_area) or "",
            "supervisor_nombre": inc.supervisor_nombre or "",
            "tipo_equipo": eq.tipo if eq else "CELULAR",
            "marca_modelo": f"{eq.marca} {eq.modelo}".strip() if eq else "",
            "numero_serie": (eq.numero_serie or "") if eq else "",
            "imei": " / ".join(x for x in (eq.imei1, eq.imei2) if x) if eq else "",
            "imei_serie": " / ".join(x for x in (eq.imei1, eq.numero_serie) if x) if eq else "",
            "linea_numero": lin.numero if lin else "",
            "fecha_incidente": inc.fecha_incidente,
            "hora_incidente": inc.hora_incidente,
            "fecha_reporte": inc.fecha_reporte,
            "lugar_hechos": inc.lugar_hechos,
            "distrito": inc.distrito,
            "ruta_asignada": inc.ruta_asignada,
            "zona_asignada": inc.zona_asignada,
            "equipo_operativo": inc.equipo_operativo,
            "accesorios_afectados": inc.accesorios_afectados,
            "descripcion_hechos": inc.descripcion_hechos,
            "acciones_colaborador": inc.acciones_colaborador,
            "denuncia_policial": inc.denuncia_policial,
            "nro_denuncia_comisaria": inc.nro_denuncia_comisaria,
            "bloqueo_linea": inc.bloqueo_linea,
            "bloqueo_linea_fecha": inc.bloqueo_linea_fecha,
            "bloqueo_linea_resp": inc.bloqueo_linea_resp,
            "bloqueo_imei": inc.bloqueo_imei,
            "bloqueo_imei_fecha": inc.bloqueo_imei_fecha,
            "bloqueo_imei_resp": inc.bloqueo_imei_resp,
            "recepcion_pantalla": inc.recepcion_pantalla,
            "recepcion_tactil": inc.recepcion_tactil,
            "recepcion_enciende": inc.recepcion_enciende,
            "recepcion_bateria": inc.recepcion_bateria,
            "soporte_fecha_envio": inc.soporte_fecha_envio,
            "soporte_proveedor": inc.soporte_proveedor,
            "soporte_diagnostico": inc.soporte_diagnostico,
            "soporte_reparacion": inc.soporte_reparacion,
            "soporte_repuestos": inc.soporte_repuestos,
            "soporte_costo": inc.soporte_costo,
            "soporte_fecha_retorno": inc.soporte_fecha_retorno,
            "soporte_estado_final": inc.soporte_estado_final,
            "conformidad_enciende": inc.conformidad_enciende,
            "conformidad_pantalla": inc.conformidad_pantalla,
            "conformidad_tactil": inc.conformidad_tactil,
            "conformidad_llamada": inc.conformidad_llamada,
            "soporte_fecha_entrega": inc.soporte_fecha_entrega,
            "intervencion_tipo": inc.intervencion_tipo,
            "intervencion_lugar": inc.intervencion_lugar,
            "intervencion_impactos": json.loads(inc.intervencion_impactos_json) if inc.intervencion_impactos_json else [],
            "intervencion_acciones": json.loads(inc.intervencion_acciones_json) if inc.intervencion_acciones_json else [],
            "informe_tecnico_ti": inc.informe_tecnico_ti,
            "aplica_descuento": inc.aplica_descuento,
            "monto_descuento": inc.monto_descuento,
            "estado_descuento": inc.estado_descuento,
            "usuario_registro": _resolver_firmante_sistemas(inc.creado_por, emp_map, u_actual),
            "tipos_documentos_adjuntos": [d.tipo_documento for d in docs],
            "fotos_paths": fotos_paths,
        }

        if tipo_pdf == "declaracion_incidente":
            pdf_bytes = pdf_gen.generar_declaracion_incidente(datos, logo_path)
            fname = f"Declaracion_Incidente_{datos['codigo_incidencia']}.pdf"
        elif tipo_pdf == "ficha_soporte":
            pdf_bytes = pdf_gen.generar_ficha_soporte(datos, logo_path)
            fname = f"Ficha_Soporte_Tecnico_{datos['codigo_incidencia']}.pdf"
        elif tipo_pdf == "ficha_perdida_robo":
            if inc.empleado_id:
                tel_pdf = _telemetria_por_empleado([int(inc.empleado_id)]).get(int(inc.empleado_id))
                if tel_pdf:
                    datos["gps_ultima_ubicacion"] = tel_pdf
            pdf_bytes = pdf_gen.generar_ficha_perdida_robo(datos, logo_path)
            fname = f"Ficha_Perdida_Robo_{datos['codigo_incidencia']}.pdf"
        elif tipo_pdf == "ficha_intervencion":
            pdf_bytes = pdf_gen.generar_ficha_intervencion(datos, logo_path)
            fname = f"Ficha_Intervencion_{datos['codigo_incidencia']}.pdf"
        else:
            return jsonify({"error": "Tipo de PDF no reconocido"}), 400

        return send_file(io.BytesIO(pdf_bytes), mimetype="application/pdf", download_name=fname)

    # =========================================================================
    # 8. PUENTE CON GESTIÓN DE EMPLEADOS (Perfil del Empleado)
    # =========================================================================
    @app.route("/api/equipos_moviles/por_empleado/<int:empleado_id>", methods=["GET"])
    def em_por_empleado(empleado_id):
        u = _usuario_actual(Usuario)
        if not u:
            return jsonify({"error": "Sesión requerida"}), 401
        eq_map, lin_map, emp_map = _cargar_mapas()
        asigs = EmAsignacion.query.filter_by(empleado_id=empleado_id).order_by(EmAsignacion.id.desc()).all()
        incs = EmIncidencia.query.filter_by(empleado_id=empleado_id).order_by(EmIncidencia.id.desc()).all()

        activas = [_asig_dict(a, eq_map, emp_map, lin_map) for a in asigs if a.estado in ("ACTIVA", "EN_VACACIONES")]
        historial = [_asig_dict(a, eq_map, emp_map, lin_map) for a in asigs if a.estado not in ("ACTIVA", "EN_VACACIONES")]
        incs_list = [_inc_dict(i, eq_map, emp_map, lin_map) for i in incs]
        total_desc = sum(float(i.monto_descuento or 0) for i in incs if i.estado_descuento in ("EN_PLANILLA", "DESCONTADO"))
        total_pend = sum(float(i.monto_descuento or 0) for i in incs if i.aplica_descuento and i.estado_descuento == "PENDIENTE")

        return jsonify({
            "activas": activas,
            "historial": historial[:30],
            "incidencias": incs_list[:20],
            "resumen": {
                "equipos_activos": len(activas),
                "equipos_anteriores": len(historial),
                "total_incidencias": len(incs_list),
                "descuentos_aplicados": round(total_desc, 2),
                "descuentos_pendientes": round(total_pend, 2),
            },
        })

    # =========================================================================
    # 9. IMPORTADOR INTELIGENTE DE EXCEL (LSTADO_CELULARES_COMPLETO.xlsx)
    #    Ignora TEMPORA, Hoja1 y CHIPS; normaliza marcas/mAH; cruza por DNI.
    # =========================================================================
    def _leer_hojas_xlsx(raw_bytes):
        ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
        rel_ns = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
        ignore = {"tempora", "hoja1", "hoja 1", "chips"}
        with zipfile.ZipFile(io.BytesIO(raw_bytes), "r") as z:
            shared = []
            if "xl/sharedStrings.xml" in z.namelist():
                root = ET.fromstring(z.read("xl/sharedStrings.xml"))
                for si in root.findall("m:si", ns):
                    shared.append("".join(t.text or "" for t in si.findall(".//m:t", ns)))
            xf_fill = {}
            if "xl/styles.xml" in z.namelist():
                sroot = ET.fromstring(z.read("xl/styles.xml"))
                fills = []
                fills_el = sroot.find("m:fills", ns)
                if fills_el is not None:
                    for f in fills_el.findall("m:fill", ns):
                        pf = f.find("m:patternFill", ns)
                        code = None
                        if pf is not None and pf.attrib.get("patternType") not in (None, "none"):
                            fg = pf.find("m:fgColor", ns)
                            if fg is not None and "rgb" in fg.attrib:
                                code = fg.attrib["rgb"]
                        fills.append(code)
                xfs_el = sroot.find("m:cellXfs", ns)
                if xfs_el is not None:
                    for i, xf in enumerate(xfs_el.findall("m:xf", ns)):
                        fid = int(xf.attrib.get("fillId", "0"))
                        xf_fill[i] = fills[fid] if fid < len(fills) else None

            wb = ET.fromstring(z.read("xl/workbook.xml"))
            rels = {r.attrib["Id"]: r.attrib["Target"] for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))}
            hojas = {}
            for sh in wb.findall(".//m:sheets/m:sheet", ns):
                name = sh.attrib["name"]
                if name.strip().lower() in ignore:
                    continue
                target = rels[sh.attrib[f"{{{rel_ns}}}id"]]
                if not target.startswith("xl/"):
                    target = "xl/" + target.lstrip("/")
                sxml = ET.fromstring(z.read(target))
                rows = defaultdict(dict)
                styles = defaultdict(dict)
                for c in sxml.findall(".//m:sheetData/m:row/m:c", ns):
                    m = re.match(r"^([A-Z]+)(\d+)$", c.attrib.get("r", ""))
                    if not m:
                        continue
                    col, rnum = m.group(1), int(m.group(2))
                    t = c.attrib.get("t")
                    v = c.find("m:v", ns)
                    val = None
                    if t == "s" and v is not None and v.text is not None:
                        val = shared[int(v.text)]
                    elif t == "inlineStr":
                        is_el = c.find("m:is", ns)
                        if is_el is not None:
                            val = "".join(tn.text or "" for tn in is_el.findall(".//m:t", ns))
                    elif v is not None and v.text is not None:
                        val = v.text
                    if val is not None and str(val).strip():
                        rows[rnum][col] = str(val).strip()
                    s_idx = c.attrib.get("s")
                    if s_idx is not None and xf_fill.get(int(s_idx)):
                        styles[rnum][col] = xf_fill[int(s_idx)]
                hojas[name.strip().upper()] = {"rows": dict(rows), "styles": dict(styles)}
            return hojas

    @app.route("/api/equipos_moviles/importar_excel", methods=["POST"])
    def em_importar_excel():
        u, err = _exigir("gestionar")
        if err:
            return err
        archivo = request.files.get("archivo")
        if not archivo or not archivo.filename.lower().endswith(".xlsx"):
            return jsonify({"error": "Suba un archivo Excel .xlsx válido"}), 400
        modo = (request.form.get("modo") or "previsualizar").strip().lower()
        incluir_rojos = request.form.get("incluir_rojos") == "1"
        importar_incidencias = request.form.get("importar_incidencias", "1") != "0"

        try:
            hojas = _leer_hojas_xlsx(archivo.read())
        except Exception as e_xl:
            return jsonify({"error": f"No se pudo leer el Excel: {e_xl}"}), 400

        emps_por_dni = {}
        for em in Empleado.query.all():
            cd = re.sub(r"\D", "", str(em.dni or "")).zfill(8) if em.dni else ""
            if cd and cd != "00000000":
                emps_por_dni[cd] = em

        # Cadenas por persona: cada fila puede tener 1..6 bloques en orden cronológico (izq -> der).
        # Los bloques intermedios son historial (CAMBIADA / DEVUELTA) y el último es el equipo vigente (ACTIVA si no está rojo).
        cadenas = []          # lista de dicts {"persona": {...}, "bloques": [...], "incidencia_excel": {...}|None}
        alertas = []

        def _es_rojo(st_row):
            for c in ("A", "B", "C", "D", "E"):
                if st_row.get(c) in ("FFFF0000", "FFEE0000", "FFC00000"):
                    return True
            return False

        def _limpiar_imei(val):
            v = re.sub(r"\s+", "", str(val or ""))
            return v if re.fullmatch(r"\d{14,16}", v) else ""

        def _limpiar_ph(val):
            v = re.sub(r"\D", "", str(val or ""))
            return v if re.fullmatch(r"9\d{8}", v) else ""

        def _limpiar_serie(val):
            v = _norm_texto(val)
            return "" if (not v or v.upper() == "NO APLICA") else v

        # 1. OPERARIOS (todos los bloques cronológicos de izquierda a derecha: 1ra Entrega -> Cambio 4 + incidencias AN-AR)
        if "OPERARIOS" in hojas:
            op_bloques_crono = [
                ("1ra Entrega (1er Lote)", "H", "I", "J", "K", "L"),
                ("2da Entrega (2do Lote)", "M", "N", "O", "P", "Q"),
                ("Cambio 1",               "S", "T", "U", "V", "W"),
                ("Cambio 2",               "AB", "AC", "AD", "AE", "AF"),
                ("Cambio 3",               "AH", "AI", "AJ", "AK", "AL"),
                ("Cambio 4",               "AT", "AU", "AV", "AW", "AX"),
            ]
            for r, row in sorted(hojas["OPERARIOS"]["rows"].items()):
                if r <= 3 or not row.get("C"):
                    continue
                rojo = _es_rojo(hojas["OPERARIOS"]["styles"].get(r, {}))
                if rojo and not incluir_rojos:
                    continue
                dni = re.sub(r"\D", "", row.get("B", ""))
                if len(dni) == 7:
                    dni = "0" + dni
                correo = (row.get("Y") or "").split("/")[0].strip().lower()
                correo = correo if "@" in correo else ""

                bloques_p = []
                for lbl, cm, ci1, ci2, cs, cp in op_bloques_crono:
                    m_txt = _norm_texto(row.get(cm, ""))
                    im1 = _limpiar_imei(row.get(ci1, ""))
                    im2 = _limpiar_imei(row.get(ci2, ""))
                    if im2 == im1:
                        im2 = ""
                    ser = _limpiar_serie(row.get(cs, ""))
                    ph = _limpiar_ph(row.get(cp, ""))
                    if not ((m_txt and m_txt.upper() != "NO APLICA") or im1):
                        continue
                    marca, modelo = _norm_modelo(m_txt)
                    bloques_p.append({
                        "etiqueta": lbl, "tipo": "CELULAR",
                        "marca": marca or "SIN MARCA", "modelo": modelo or "CELULAR",
                        "especificaciones": "", "imei1": im1, "imei2": im2,
                        "numero_serie": ser, "linea": ph, "iccid": "", "correo": correo,
                        "cargador_marca": _norm_texto(row.get("AY", "")), "cargador_serie": _norm_texto(row.get("BB", "")),
                    })
                if not bloques_p:
                    continue

                inc_xl = None
                rep = _norm_texto(row.get("AN", ""))
                rob = _norm_texto(row.get("AO", ""))
                acc = _norm_texto(row.get("AP", ""))
                des = _norm_texto(row.get("AQ", ""))
                mot = _norm_texto(row.get("AR", ""))
                if any([rep, rob, acc, des, mot]):
                    tipo_i = "PERDIDA" if (rob or "PERDID" in mot.upper() or "ROBO" in mot.upper()) else "REPARACION"
                    sub_i = "PANTALLA_ROTA" if "PANTALLA" in rep.upper() else ("CAMARA_DANADA" if "LENTE" in rep.upper() or "CAMARA" in rep.upper() else ("EXTRAVIO" if tipo_i == "PERDIDA" else "OTRO"))
                    desc_partes = []
                    if rep: desc_partes.append(f"Reparado: {rep}")
                    if rob: desc_partes.append(f"Robado/Perdido: {rob}")
                    if acc: desc_partes.append(f"Accesorios: {acc}")
                    if mot: desc_partes.append(f"Motivo: {mot}")
                    inc_xl = {
                        "tipo": tipo_i, "subtipo_dano": sub_i,
                        "descripcion": " | ".join(desc_partes) or "Incidencia histórica Excel",
                        "descontado": des.upper() == "SI",
                        "reparacion_txt": rep,
                    }

                cadenas.append({
                    "hoja": "OPERARIOS", "fila": r,
                    "titular": _norm_texto(row.get("C")), "dni": dni,
                    "cargo": _norm_texto(row.get("E")), "area": _norm_texto(row.get("F")),
                    "es_externo": False, "rojo": rojo,
                    "bloques": bloques_p, "incidencia_excel": inc_xl,
                })

        # 2. SUPERVISORES (todos los bloques cronológicos: 1ra Entrega J-M -> Cambio 1 R-U -> Cambio 2 AB-AF)
        if "SUPERVISORES" in hojas:
            ult_sup = {"titular": "", "dni": "", "cargo": "", "area": "", "rojo": False}
            for r, row in sorted(hojas["SUPERVISORES"]["rows"].items()):
                if r <= 1 or not (row.get("C") or row.get("K") or row.get("S") or row.get("AC")):
                    continue
                rojo = _es_rojo(hojas["SUPERVISORES"]["styles"].get(r, {}))
                if row.get("C"):
                    dni = re.sub(r"\D", "", row.get("B", ""))
                    if len(dni) == 7:
                        dni = "0" + dni
                    ult_sup = {
                        "titular": f"{row.get('C', '')} {row.get('D', '')}".strip(),
                        "dni": dni, "cargo": _norm_texto(row.get("F")), "area": _norm_texto(row.get("E")), "rojo": rojo,
                    }
                if ult_sup["rojo"] and not incluir_rojos:
                    continue
                correo = (row.get("O") or row.get("G") or "").split("/")[0].strip().lower()
                correo = correo if "@" in correo else ""
                bloques_s = []
                # Bloque 1: J, K, L, M, I
                if row.get("J") or row.get("K"):
                    m, mod = _norm_modelo(row.get("J", ""))
                    bloques_s.append({
                        "etiqueta": "1ra Entrega (Supervisor)", "tipo": "CELULAR",
                        "marca": m or "XIAOMI", "modelo": mod or "CELULAR", "especificaciones": "",
                        "imei1": _limpiar_imei(row.get("K", "")), "imei2": _limpiar_imei(row.get("L", "")),
                        "numero_serie": _limpiar_serie(row.get("M", "")), "linea": _limpiar_ph(row.get("I", "")),
                        "iccid": "", "correo": correo, "cargador_marca": _norm_texto(row.get("Y", "")), "cargador_serie": _norm_texto(row.get("Z", "")),
                    })
                # Bloque 2: R, S, T, U, V
                if row.get("R") or row.get("S"):
                    v_val = row.get("V", "")
                    ph_b2 = _limpiar_ph(v_val)
                    mod_b2_raw = row.get("R", "") if ph_b2 else f"{row.get('R', '')} {v_val}"
                    m, mod = _norm_modelo(mod_b2_raw)
                    bloques_s.append({
                        "etiqueta": "Cambio 1 (Supervisor)", "tipo": "CELULAR",
                        "marca": m or "MOTOROLA", "modelo": mod or "CELULAR", "especificaciones": "",
                        "imei1": _limpiar_imei(row.get("S", "")), "imei2": _limpiar_imei(row.get("T", "")),
                        "numero_serie": _limpiar_serie(row.get("U", "")), "linea": ph_b2 or _limpiar_ph(row.get("I", "")),
                        "iccid": "", "correo": correo, "cargador_marca": _norm_texto(row.get("Y", "")), "cargador_serie": _norm_texto(row.get("Z", "")),
                    })
                # Bloque 3: AB, AC, AD, AE, AF
                if row.get("AB") or row.get("AC"):
                    m, mod = _norm_modelo(row.get("AB", ""))
                    bloques_s.append({
                        "etiqueta": "Cambio 2 (Supervisor)", "tipo": "CELULAR",
                        "marca": m or "XIAOMI", "modelo": mod or "CELULAR", "especificaciones": "",
                        "imei1": _limpiar_imei(row.get("AC", "")), "imei2": _limpiar_imei(row.get("AD", "")),
                        "numero_serie": _limpiar_serie(row.get("AE", "")), "linea": _limpiar_ph(row.get("AF", "")),
                        "iccid": "", "correo": correo, "cargador_marca": "", "cargador_serie": "",
                    })
                if bloques_s:
                    cadenas.append({
                        "hoja": "SUPERVISORES", "fila": r,
                        "titular": ult_sup["titular"], "dni": ult_sup["dni"],
                        "cargo": ult_sup["cargo"], "area": ult_sup["area"],
                        "es_externo": False, "rojo": ult_sup["rojo"],
                        "bloques": bloques_s, "incidencia_excel": None,
                    })

        # 3. ADMINISTRATIVO
        if "ADMINISTRATIVO" in hojas:
            for r, row in sorted(hojas["ADMINISTRATIVO"]["rows"].items()):
                if r <= 1 or not row.get("B") or not (row.get("I") or row.get("J")):
                    continue
                rojo = _es_rojo(hojas["ADMINISTRATIVO"]["styles"].get(r, {}))
                if rojo and not incluir_rojos:
                    continue
                dni = re.sub(r"\D", "", row.get("D", ""))
                marca, modelo = _norm_modelo(row.get("I", ""))
                ph = _limpiar_ph(row.get("Q") or row.get("G") or "")
                iccid = re.sub(r"\D", "", row.get("R") or row.get("H") or "")
                correo = (row.get("E") or "").split("/")[0].strip().lower()
                cadenas.append({
                    "hoja": "ADMINISTRATIVO", "fila": r,
                    "titular": _norm_texto(row.get("B")), "dni": dni,
                    "cargo": _norm_texto(row.get("C")), "area": "ADMINISTRATIVO",
                    "es_externo": False, "rojo": rojo, "incidencia_excel": None,
                    "bloques": [{
                        "etiqueta": "Entrega Administrativo", "tipo": "CELULAR",
                        "marca": marca or "SAMSUNG", "modelo": modelo or "GALAXY A15", "especificaciones": "",
                        "imei1": _limpiar_imei(row.get("J", "")), "imei2": _limpiar_imei(row.get("K", "")),
                        "numero_serie": _limpiar_serie(row.get("L", "")), "linea": ph, "iccid": iccid,
                        "correo": correo if "@" in correo else "",
                        "cargador_marca": _norm_texto(row.get("N", "")), "cargador_serie": _norm_texto(row.get("O", "")),
                    }],
                })

        # 4. CONDUCTORES
        if "CONDUCTORES" in hojas:
            for r, row in sorted(hojas["CONDUCTORES"]["rows"].items()):
                if r <= 1 or not row.get("C"):
                    continue
                rojo = _es_rojo(hojas["CONDUCTORES"]["styles"].get(r, {}))
                if rojo and not incluir_rojos:
                    continue
                dni = re.sub(r"\D", "", row.get("B", ""))
                marca, modelo = _norm_modelo(row.get("F", ""))
                im1 = _limpiar_imei(row.get("G", ""))
                im2 = _limpiar_imei(row.get("H", ""))
                if im2 == im1:
                    im2 = ""
                cadenas.append({
                    "hoja": "CONDUCTORES", "fila": r,
                    "titular": _norm_texto(row.get("C")), "dni": dni,
                    "cargo": "CONDUCTOR", "area": _norm_texto(row.get("E")),
                    "es_externo": False, "rojo": rojo, "incidencia_excel": None,
                    "bloques": [{
                        "etiqueta": "Entrega Conductor", "tipo": "CELULAR",
                        "marca": marca or "VIVO", "modelo": modelo or "Y28S", "especificaciones": "",
                        "imei1": im1, "imei2": im2, "numero_serie": _limpiar_serie(row.get("I", "")),
                        "linea": _limpiar_ph(row.get("L", "")), "iccid": re.sub(r"\D", "", row.get("M", "")),
                        "correo": (row.get("J") or "").strip().lower(),
                        "cargador_marca": "", "cargador_serie": "",
                    }],
                })

        # 5. SEDALIB (externos)
        if "SEDALIB" in hojas:
            for r, row in sorted(hojas["SEDALIB"]["rows"].items()):
                if 4 <= r <= 14 and (row.get("F") or row.get("E")):
                    marca, modelo = _norm_modelo(f"{row.get('C', '')} {row.get('D', '')}")
                    cadenas.append({
                        "hoja": "SEDALIB", "fila": r,
                        "titular": f"SEDALIB - Equipo #{row.get('B', r)}", "dni": "",
                        "cargo": "PERSONAL SEDALIB", "area": "SEDALIB",
                        "es_externo": True, "rojo": False, "incidencia_excel": None,
                        "bloques": [{
                            "etiqueta": "Entrega SEDALIB", "tipo": "CELULAR",
                            "marca": marca or "MOTOROLA", "modelo": modelo or "G54", "especificaciones": "",
                            "imei1": _limpiar_imei(row.get("F", "")), "imei2": _limpiar_imei(row.get("G", "")),
                            "numero_serie": _limpiar_serie(row.get("E", "")), "linea": _limpiar_ph(row.get("H", "")),
                            "iccid": "", "correo": "", "cargador_marca": "", "cargador_serie": "",
                        }],
                    })
                elif r >= 18 and row.get("D"):
                    marca, modelo = _norm_modelo(row.get("F", ""))
                    cadenas.append({
                        "hoja": "SEDALIB", "fila": r,
                        "titular": _norm_texto(row.get("D")), "dni": "",
                        "cargo": "SUPERVISOR SEDALIB", "area": "SEDALIB",
                        "es_externo": True, "rojo": False, "incidencia_excel": None,
                        "bloques": [{
                            "etiqueta": "Entrega Supervisor SEDALIB", "tipo": "CELULAR",
                            "marca": marca or "OPPO", "modelo": modelo or "RENO 12F", "especificaciones": "",
                            "imei1": _limpiar_imei(row.get("G", "")), "imei2": _limpiar_imei(row.get("H", "")),
                            "numero_serie": _limpiar_serie(row.get("I", "")), "linea": _limpiar_ph(row.get("J", "")),
                            "iccid": "", "correo": (row.get("K") or "").strip().lower(), "cargador_marca": "", "cargador_serie": "",
                        }],
                    })

        # 6. CARG. PORTÁTILES (incluye 2do cargador en col K si es serie real)
        pb_key = next((k for k in hojas.keys() if "CARG" in k or "PORT" in k), None)
        if pb_key:
            sup_nombre, sup_dni, sup_cargo, sup_area = "ROSADO ROSAS LUCIO BERNARDO", "02842669", "SUPERVISOR TOMA DE ESTADO", "TOMA DE ESTADO"
            for r, row in sorted(hojas[pb_key]["rows"].items()):
                if r <= 1:
                    continue
                ser = _limpiar_serie(row.get("I"))
                if not ser:
                    continue
                rojo = _es_rojo(hojas[pb_key]["styles"].get(r, {}))
                if rojo and not incluir_rojos:
                    continue
                if r >= 60:
                    if row.get("B"):
                        sup_nombre = _norm_texto(row["B"])
                        sd = re.sub(r"\D", "", row.get("C", ""))
                        sup_dni = ("0" + sd) if len(sd) == 7 else sd
                    tit, dni_pb, cargo_pb, area_pb = sup_nombre, sup_dni, sup_cargo, sup_area
                else:
                    tit = _norm_texto(row.get("B"))
                    d_raw = re.sub(r"\D", "", row.get("C", ""))
                    dni_pb = ("0" + d_raw) if len(d_raw) == 7 else d_raw
                    cargo_pb = _norm_texto(row.get("D") or "OPERARIO")
                    area_pb = _norm_texto(row.get("E") or "TOMA DE ESTADO")
                bl_pb = [{
                    "etiqueta": "1er Cargador Portátil", "tipo": "CARGADOR_PORTATIL",
                    "marca": _norm_texto(row.get("F") or "XIAOMI").upper(),
                    "modelo": _norm_texto(row.get("G") or "33W POWER BANK").upper(),
                    "especificaciones": "20000 mAH", "imei1": "", "imei2": "",
                    "numero_serie": ser, "linea": "", "iccid": "", "correo": "",
                    "cargador_marca": "", "cargador_serie": "",
                }]
                inc_pb = None
                col_k = _norm_texto(row.get("K", ""))
                if col_k:
                    if "/" in col_k or re.search(r"\d{5,}", col_k):
                        bl_pb.append({
                            "etiqueta": "2do Cargador Portátil", "tipo": "CARGADOR_PORTATIL",
                            "marca": "XIAOMI", "modelo": "33W POWER BANK", "especificaciones": "20000 mAH",
                            "imei1": "", "imei2": "", "numero_serie": col_k, "linea": "", "iccid": "",
                            "correo": "", "cargador_marca": "", "cargador_serie": "",
                        })
                    else:
                        inc_pb = {"tipo": "DANO_CAMPO", "subtipo_dano": "CARGADOR_ACCESORIO", "descripcion": f"Cargador portátil: {col_k}", "descontado": False, "reparacion_txt": ""}
                cadenas.append({
                    "hoja": "CARG. PORTÁTILES", "fila": r,
                    "titular": tit, "dni": dni_pb, "cargo": cargo_pb, "area": area_pb,
                    "es_externo": False, "rojo": rojo, "bloques": bl_pb, "incidencia_excel": inc_pb,
                })

        # Estadísticas de previsualización (equipos físicos únicos + asignaciones actuales + historial)
        def _clave_eq(bl):
            if bl["imei1"]:
                return f"IMEI:{bl['imei1']}"
            if bl["tipo"] == "CARGADOR_PORTATIL" and bl["numero_serie"]:
                return f"PB:{bl['numero_serie']}"
            return f"NOIMEI:{bl['tipo']}:{bl['marca']}:{bl['modelo']}:{bl['numero_serie']}"

        equipos_unicos = {}
        ultimo_dueno_activo_por_eq = {}  # clave_eq -> (idx_cadena, idx_bloque)
        total_asigs_actuales = 0
        total_asigs_historicas = 0
        total_incidencias_xl = 0
        enlazados_set = set()
        por_hoja = defaultdict(int)

        for ci, cad in enumerate(cadenas):
            por_hoja[cad["hoja"]] += len(cad["bloques"])
            if not cad["es_externo"] and cad["dni"] and cad["dni"] in emps_por_dni:
                enlazados_set.add(cad["dni"])
            if cad["incidencia_excel"]:
                total_incidencias_xl += 1
            n_bl = len(cad["bloques"])
            for bi, bl in enumerate(cad["bloques"]):
                ck = _clave_eq(bl)
                equipos_unicos[ck] = bl
                es_ultimo = (bi == n_bl - 1) and (not cad["rojo"])
                if es_ultimo:
                    if ck in ultimo_dueno_activo_por_eq:
                        alertas.append(f"Equipo rotado ({ck}): pasa a historial del titular anterior y queda vigente en {cad['titular']}.")
                    ultimo_dueno_activo_por_eq[ck] = (ci, bi)

        for ci, cad in enumerate(cadenas):
            n_bl = len(cad["bloques"])
            for bi, bl in enumerate(cad["bloques"]):
                ck = _clave_eq(bl)
                if ultimo_dueno_activo_por_eq.get(ck) == (ci, bi):
                    total_asigs_actuales += 1
                else:
                    total_asigs_historicas += 1

        if modo != "confirmar":
            return jsonify({
                "modo": "previsualizar",
                "hojas_leidas": list(hojas.keys()),
                "total_equipos_detectados": len(equipos_unicos),
                "celulares": sum(1 for b in equipos_unicos.values() if b["tipo"] == "CELULAR"),
                "cargadores_portatiles": sum(1 for b in equipos_unicos.values() if b["tipo"] == "CARGADOR_PORTATIL"),
                "asignaciones_vigentes": total_asigs_actuales,
                "asignaciones_historicas": total_asigs_historicas,
                "incidencias_detectadas": total_incidencias_xl,
                "enlazados_con_empleados": len(enlazados_set),
                "duplicados_resueltos": len(alertas),
                "por_hoja": dict(por_hoja),
                "alertas_muestra": alertas[:20],
            })

        # MODO CONFIRMAR: Upsert de TODOS los equipos (históricos y actuales) + cadena completa de asignaciones + incidencias AN-AR
        creados_eq = 0
        creados_lin = 0
        creadas_asig_act = 0
        creadas_asig_hist = 0
        actualizadas_asig = 0
        creadas_inc = 0

        # Cache de equipos y líneas existentes para rapidez y cero duplicados
        eq_por_imei = {e.imei1: e for e in EmEquipo.query.filter(EmEquipo.imei1.isnot(None)).all()}
        eq_por_pb = {e.numero_serie: e for e in EmEquipo.query.filter_by(tipo="CARGADOR_PORTATIL").all() if e.numero_serie}
        lin_por_num = {l.numero: l for l in EmLinea.query.all()}

        def _obtener_o_crear_eq(bl, sera_activo, hoja_lbl):
            nonlocal creados_eq
            eq = None
            if bl["imei1"] and bl["imei1"] in eq_por_imei:
                eq = eq_por_imei[bl["imei1"]]
            elif bl["tipo"] == "CARGADOR_PORTATIL" and bl["numero_serie"] and bl["numero_serie"] in eq_por_pb:
                eq = eq_por_pb[bl["numero_serie"]]
            if eq:
                if sera_activo and eq.estado == "DISPONIBLE":
                    eq.estado = "ASIGNADO"
                return eq
            eq = EmEquipo(
                codigo_interno=_siguiente_codigo_equipo(bl["tipo"]),
                tipo=bl["tipo"], marca=bl["marca"], modelo=bl["modelo"],
                especificaciones=bl.get("especificaciones") or None,
                imei1=bl["imei1"] or None, imei2=bl["imei2"] or None,
                numero_serie=bl["numero_serie"] or None,
                condicion="USADO", estado="ASIGNADO" if sera_activo else "DISPONIBLE",
                cargador_marca=bl["cargador_marca"] or None, cargador_serie=bl["cargador_serie"] or None,
                observaciones=f"Importado desde Excel ({hoja_lbl})",
                creado_por=_nombre_usuario(u),
            )
            db.session.add(eq)
            db.session.flush()
            if eq.imei1:
                eq_por_imei[eq.imei1] = eq
            if eq.tipo == "CARGADOR_PORTATIL" and eq.numero_serie:
                eq_por_pb[eq.numero_serie] = eq
            creados_eq += 1
            return eq

        def _obtener_o_crear_lin(bl, sera_activo):
            nonlocal creados_lin
            num = bl.get("linea") or ""
            if not num:
                return None
            lin = lin_por_num.get(num)
            if not lin:
                lin = EmLinea(
                    numero=num, iccid=bl.get("iccid") or None, operador="ENTEL",
                    estado="ASIGNADA" if sera_activo else "DISPONIBLE",
                    correo_corporativo=bl.get("correo") or None,
                )
                db.session.add(lin)
                db.session.flush()
                lin_por_num[num] = lin
                creados_lin += 1
            elif sera_activo and lin.estado == "DISPONIBLE":
                lin.estado = "ASIGNADA"
            return lin.id

        hoy = _hoy_lima()

        for ci, cad in enumerate(cadenas):
            emp = emps_por_dni.get(cad["dni"]) if (not cad["es_externo"] and cad["dni"]) else None
            emp_id = emp.id_empleado if emp else None
            tit_ext = None if emp else cad["titular"]
            tit_dni = (emp.dni if emp else cad["dni"]) or None
            tit_cargo = (emp.cargo if emp else cad["cargo"]) or None
            tit_area = (emp.area if emp else cad["area"]) or None

            # Cargar asignaciones previas de esta persona para evitar duplicados al reimportar
            if emp_id:
                asigs_persona = EmAsignacion.query.filter_by(empleado_id=emp_id).all()
            elif tit_dni:
                asigs_persona = EmAsignacion.query.filter_by(titular_dni=tit_dni).all()
            else:
                asigs_persona = EmAsignacion.query.filter_by(titular_externo=tit_ext).all()

            prev_eq_id = None
            ultimo_eq_obj = None
            ultimo_lin_id = None
            ultima_asig_id = None
            n_bl = len(cad["bloques"])

            for bi, bl in enumerate(cad["bloques"]):
                ck = _clave_eq(bl)
                es_vigente = (ultimo_dueno_activo_por_eq.get(ck) == (ci, bi))
                eq = _obtener_o_crear_eq(bl, es_vigente, cad["hoja"])
                lin_id = _obtener_o_crear_lin(bl, es_vigente)
                ultimo_eq_obj = eq
                ultimo_lin_id = lin_id

                etiqueta_bloque = f"{bl['etiqueta']} ({bi + 1}/{n_bl})"
                motivo_txt = f"Excel {cad['hoja']} — {etiqueta_bloque}"
                tipo_mov = "CAMBIO" if bi > 0 else "ENTREGA"
                estado_asig = "ACTIVA" if es_vigente else ("DEVUELTA" if (cad["rojo"] and bi == n_bl - 1) else "CAMBIADA")

                # Buscar si ya existe esta asignación (ej. de una importación previa)
                existente = None
                for ap in asigs_persona:
                    if ap.equipo_id == eq.id and (ap.motivo == motivo_txt or (es_vigente and ap.estado == "ACTIVA")):
                        existente = ap
                        break

                if existente:
                    # Enriquecer la asignación existente con la cadena histórica (`equipo_anterior_id`)
                    if prev_eq_id and not existente.equipo_anterior_id and prev_eq_id != eq.id:
                        existente.equipo_anterior_id = prev_eq_id
                        existente.tipo_movimiento = "CAMBIO"
                    if not (existente.motivo or "").startswith("Excel "):
                        existente.motivo = motivo_txt
                    elif "—" not in (existente.motivo or ""):
                        existente.motivo = motivo_txt
                    if lin_id and not existente.linea_id:
                        existente.linea_id = lin_id
                    actualizadas_asig += 1
                    ultima_asig_id = existente.id
                else:
                    # Fecha escalonada simbólica para ordenar el historial antes del equipo actual
                    dias_atras = (n_bl - 1 - bi) * 30
                    f_ent = hoy - timedelta(days=dias_atras)
                    f_dev = None if es_vigente else (hoy - timedelta(days=max(0, dias_atras - 29)))
                    pref_cod = "IMP" if es_vigente else "HIS"
                    asig = EmAsignacion(
                        codigo_acta=_siguiente_codigo(EmAsignacion, pref_cod, "codigo_acta"),
                        tipo_movimiento=tipo_mov,
                        equipo_id=eq.id,
                        equipo_anterior_id=prev_eq_id if (prev_eq_id and prev_eq_id != eq.id) else None,
                        linea_id=lin_id,
                        empleado_id=emp_id,
                        es_externo=bool(cad["es_externo"] or not emp),
                        titular_externo=tit_ext,
                        titular_dni=tit_dni,
                        titular_cargo=tit_cargo,
                        titular_area=tit_area,
                        fecha_entrega=f_ent,
                        fecha_devolucion=f_dev,
                        estado=estado_asig,
                        condicion_entrega="USADO",
                        condicion_devolucion=None if es_vigente else ("CESADO / BAJA" if cad["rojo"] else "REEMPLAZADO POR CAMBIO"),
                        cargador_marca=bl["cargador_marca"] or None,
                        cargador_serie=bl["cargador_serie"] or None,
                        motivo=motivo_txt,
                        observaciones=f"Trazabilidad importada desde Excel ({cad['hoja']}, fila {cad['fila']}, {etiqueta_bloque}).",
                        usuario_registro=_nombre_usuario(u),
                    )
                    db.session.add(asig)
                    db.session.flush()
                    asigs_persona.append(asig)
                    ultima_asig_id = asig.id
                    if es_vigente:
                        creadas_asig_act += 1
                    else:
                        creadas_asig_hist += 1

                prev_eq_id = eq.id

            # Importar incidencia histórica (cols AN-AR de OPERARIOS o nota en CARG. PORTÁTILES)
            if importar_incidencias and cad["incidencia_excel"] and ultimo_eq_obj:
                ix = cad["incidencia_excel"]
                dup_inc = EmIncidencia.query.filter_by(
                    equipo_id=ultimo_eq_obj.id,
                    titular_dni=tit_dni,
                    descripcion_hechos=ix["descripcion"],
                ).first()
                if not dup_inc:
                    inc_obj = EmIncidencia(
                        codigo_incidencia=_siguiente_codigo(EmIncidencia, "INC", "codigo_incidencia"),
                        tipo=ix["tipo"],
                        subtipo_dano=ix["subtipo_dano"],
                        equipo_id=ultimo_eq_obj.id,
                        linea_id=ultimo_lin_id,
                        asignacion_id=ultima_asig_id,
                        empleado_id=emp_id,
                        titular_nombre=cad["titular"],
                        titular_dni=tit_dni,
                        titular_area=tit_area,
                        titular_cargo=tit_cargo,
                        fecha_incidente=hoy,
                        fecha_reporte=hoy,
                        descripcion_hechos=ix["descripcion"],
                        soporte_reparacion=ix["reparacion_txt"] or None,
                        paso_actual=7,
                        estado="CERRADO",
                        aplica_descuento=bool(ix["descontado"]),
                        estado_descuento="DESCONTADO" if ix["descontado"] else "NO_APLICA",
                        informe_tecnico_ti=f"Registro histórico importado desde Excel ({cad['hoja']}, fila {cad['fila']}).",
                        creado_por=_nombre_usuario(u),
                    )
                    db.session.add(inc_obj)
                    creadas_inc += 1

        db.session.commit()
        return jsonify({
            "ok": True,
            "equipos_creados": creados_eq,
            "lineas_creadas": creados_lin,
            "asignaciones_vigentes_creadas": creadas_asig_act,
            "asignaciones_historicas_creadas": creadas_asig_hist,
            "asignaciones_actualizadas": actualizadas_asig,
            "incidencias_creadas": creadas_inc,
        })

    # =========================================================================
    # 10. EXPORTACIÓN A EXCEL (4 Hojas Limpias)
    # =========================================================================
    @app.route("/api/equipos_moviles/exportar_excel", methods=["GET"])
    def em_exportar_excel():
        _, err = _exigir("ver")
        if err:
            return err
        import openpyxl
        from openpyxl.styles import Alignment, Font, PatternFill

        eq_map, lin_map, emp_map = _cargar_mapas()
        asigs = EmAsignacion.query.order_by(EmAsignacion.id.desc()).all()
        incs = EmIncidencia.query.order_by(EmIncidencia.id.desc()).all()
        asig_por_eq = {}
        for a in asigs:
            if a.estado in ("ACTIVA", "EN_VACACIONES") and a.equipo_id not in asig_por_eq:
                asig_por_eq[a.equipo_id] = a

        wb = openpyxl.Workbook()
        hdr_fill = PatternFill("solid", fgColor="0F4C81")
        hdr_font = Font(color="FFFFFF", bold=True, size=10)

        def _armar_hoja(ws, headers, rows):
            ws.append(headers)
            for cell in ws[1]:
                cell.fill = hdr_fill
                cell.font = hdr_font
                cell.alignment = Alignment(horizontal="center", vertical="center")
            for r in rows:
                ws.append(r)
            for col in ws.columns:
                max_len = max((len(str(c.value or "")) for c in col), default=10)
                ws.column_dimensions[col[0].column_letter].width = min(max_len + 4, 42)
            ws.freeze_panes = "A2"

        ws1 = wb.active
        ws1.title = "Inventario Equipos"
        _armar_hoja(
            ws1,
            ["Código", "Tipo", "Marca", "Modelo", "IMEI 1", "IMEI 2", "N° Serie", "Condición", "Estado", "Titular Actual", "DNI", "Área", "Línea", "Correo"],
            [
                [
                    d["codigo_interno"], d["tipo"], d["marca"], d["modelo"], d["imei1"], d["imei2"],
                    d["numero_serie"], d["condicion"], d["estado"], d["titular"], d["titular_dni"],
                    d["titular_area"], d["linea_numero"], d["correo_corporativo"],
                ]
                for d in (_equipo_dict(e, asig_por_eq, emp_map, lin_map) for e in eq_map.values())
            ],
        )

        ws2 = wb.create_sheet("Asignaciones Activas")
        _armar_hoja(
            ws2,
            ["Cód. Acta", "Movimiento", "Estado", "Colaborador", "DNI", "Área", "Equipo", "IMEI", "Serie", "Línea", "Fecha Entrega", "Decl. Jurada"],
            [
                [
                    d["codigo_acta"], d["tipo_movimiento"], d["estado"], d["colaborador"], d["dni"], d["area"],
                    d["equipo_marca_modelo"], d["equipo_imei"], d["equipo_serie"], d["linea_numero"],
                    d["fecha_entrega"], "SÍ" if d["declaracion_jurada_firmada"] else "PENDIENTE",
                ]
                for d in (_asig_dict(a, eq_map, emp_map, lin_map) for a in asigs if a.estado in ("ACTIVA", "EN_VACACIONES"))
            ],
        )

        ws3 = wb.create_sheet("Incidencias y Soporte")
        _armar_hoja(
            ws3,
            ["Código", "Fecha", "Tipo", "Daño/Subtipo", "Colaborador", "DNI", "Equipo", "IMEI", "Paso Anexo I", "Estado", "Proveedor", "Costo Rep. (S/)", "Denuncia", "Bloqueo IMEI"],
            [
                [
                    d["codigo_incidencia"], d["fecha_incidente"], d["tipo"], d["subtipo_dano"], d["colaborador"],
                    d["dni"], d["equipo_marca_modelo"], d["equipo_imei"], f"Paso {d['paso_actual']}/7",
                    d["estado"], d["soporte_proveedor"], d["soporte_costo"] or 0, d["denuncia_policial"], d["bloqueo_imei"],
                ]
                for d in (_inc_dict(i, eq_map, emp_map, lin_map) for i in incs)
            ],
        )

        ws4 = wb.create_sheet("Descuentos RRHH")
        _armar_hoja(
            ws4,
            ["Incidencia", "Fecha", "Colaborador", "DNI", "Área", "Motivo", "Equipo", "Negligencia", "Monto Descuento (S/)", "Cuotas", "Estado Descuento", "Medida Disciplinaria"],
            [
                [
                    d["codigo_incidencia"], d["fecha_incidente"], d["colaborador"], d["dni"], d["area"],
                    f"{d['tipo']} - {d['subtipo_dano']}", d["equipo_marca_modelo"], d["hubo_negligencia"],
                    d["monto_descuento"] or 0, d["cuotas_descuento"], d["estado_descuento"], d["medida_disciplinaria"],
                ]
                for d in (_inc_dict(i, eq_map, emp_map, lin_map) for i in incs if i.aplica_descuento or i.estado_descuento != "NO_APLICA")
            ],
        )

        buf = io.BytesIO()
        wb.save(buf)
        buf.seek(0)
        fname = f"Reporte_Equipos_Moviles_{_hoy_lima().strftime('%Y%m%d')}.xlsx"
        return send_file(
            buf,
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            as_attachment=True,
            download_name=fname,
        )

    return {
        "EmEquipo": EmEquipo,
        "EmLinea": EmLinea,
        "EmAsignacion": EmAsignacion,
        "EmIncidencia": EmIncidencia,
        "EmDocumento": EmDocumento,
    }
