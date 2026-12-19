# -*- coding: utf-8 -*-
"""
MÓDULO DE VACACIONES, DESCANSOS MÉDICOS Y LICENCIAS LABORALES — TECHDITO RRHH
=============================================================================
Integrado dentro de Gestión de Empleados con conexión automática hacia:
  1. Planilla Diaria de Asistencias (autorrellena V, DM, LP, LM, LD, LFG, LG, LSG, SU, DC)
  2. Gestión de Equipos Móviles (pasa celulares/Power Banks a Custodia por Vacaciones,
     desvincula la app de Monitoreo y habilita la Ficha de Vacaciones PDF)
  3. Repositorio seguro de sustentos físicos (CITT, CMP, actas de defunción,
     certificados de nacido vivo, papeletas de vacaciones firmadas) fuera de /static/.
  4. Cálculo automático de saldo de vacaciones (D.L. 713) y control de tope de
     20 días anuales de Descanso Médico antes de Subsidio EsSalud (Ley 26790).
"""

import logging
import os
import re
import unicodedata
import uuid
from collections import defaultdict
from datetime import date, datetime, time as dt_time, timedelta

from flask import jsonify, request, send_file, session
from sqlalchemy import text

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


def _sumar_anios(d, n):
    try:
        return d.replace(year=d.year + n)
    except ValueError:
        return d.replace(month=2, day=28, year=d.year + n)


def _ajustar_domingo_final_vac(ini, fin):
    """
    Regla D.L. 713 (Perú): si un bloque de vacaciones en Asistencias termina en sábado
    completando semanas de lunes a sábado (6->7d, 13->14d, 20->21d, 27->28d) o 29d->30d,
    incluye automáticamente el domingo de cierre (+1 día).
    Los domingos intermedios (ej. jueves a miércoles = 7d) ya se incluyen en el rango.
    """
    dias_cal = (fin - ini).days + 1
    if fin.weekday() == 5 and (
        (ini.weekday() == 0 and dias_cal % 7 == 6) or dias_cal == 29
    ):
        fin = fin + timedelta(days=1)
        dias_cal += 1
    return fin, dias_cal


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


def _norm_txt(val):
    if val is None:
        return ""
    return re.sub(r"\s+", " ", str(val).strip())


def _normalizar_periodo_label(val):
    """Normaliza etiquetas como '2025 - 2026' o '2025/2026' a '2025-2026'."""
    s = _norm_txt(val)
    if not s:
        return ""
    m = re.match(r"^(20\d{2})\s*[-/]\s*(20\d{2})$", s)
    if m:
        return f"{m.group(1)}-{m.group(2)}"
    return s[:30]


EXTS_PERMITIDAS = {
    ".pdf", ".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp",
    ".doc", ".docx", ".xls", ".xlsx",
}
MAX_DOC_BYTES = 15 * 1024 * 1024  # 15 MB por archivo

MIME_POR_EXT = {
    ".pdf": "application/pdf",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
    ".gif": "image/gif",
    ".bmp": "image/bmp",
    ".doc": "application/msword",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".xls": "application/vnd.ms-excel",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
}


def _norm_area(val):
    if not val:
        return ""
    s = unicodedata.normalize("NFKD", str(val).strip())
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", s).upper()

MESES_ES = {
    1: "ENERO", 2: "FEBRERO", 3: "MARZO", 4: "ABRIL",
    5: "MAYO", 6: "JUNIO", 7: "JULIO", 8: "AGOSTO",
    9: "SEPTIEMBRE", 10: "OCTUBRE", 11: "NOVIEMBRE", 12: "DICIEMBRE",
}

# Catálogo oficial de ausencias y licencias laborales (Perú)
TIPOS_AUSENCIA = {
    "VACACIONES": {
        "nombre": "Vacaciones",
        "codigo_asistencia": "V",
        "prefijo": "VAC",
        "con_goce": True,
        "dias_sugeridos": 15,
        "base_legal": "D.L. 713 (30 días/año Rég. General · 15 días MYPE)",
        "sustento": "Papeleta / Solicitud de Vacaciones firmada",
        "requiere_doc": False,
        "custodia_equipo": True,
        "icono": "fa-umbrella-beach",
        "color": "purple",
    },
    "DM": {
        "nombre": "Descanso Médico (DM)",
        "codigo_asistencia": "DM",
        "prefijo": "DM",
        "con_goce": True,
        "dias_sugeridos": 3,
        "base_legal": "Ley 26790 (Primeros 20 días empleador · Día 21+ Subsidio EsSalud)",
        "sustento": "CITT (EsSalud) o Certificado Médico Particular (CMP) + receta/boleta",
        "requiere_doc": True,
        "custodia_equipo": False,
        "icono": "fa-notes-medical",
        "color": "red",
    },
    "PATERNIDAD": {
        "nombre": "Licencia por Paternidad",
        "codigo_asistencia": "LP",
        "prefijo": "LP",
        "con_goce": True,
        "dias_sugeridos": 10,
        "base_legal": "Ley 30807 (10d calendario · 20d parto múltiple/prematuro · 30d congénita)",
        "sustento": "Certificado de Nacido Vivo o Partida de Nacimiento",
        "requiere_doc": True,
        "custodia_equipo": False,
        "icono": "fa-baby",
        "color": "cyan",
    },
    "MATERNIDAD": {
        "nombre": "Licencia por Maternidad",
        "codigo_asistencia": "LM",
        "prefijo": "LM",
        "con_goce": True,
        "dias_sugeridos": 98,
        "base_legal": "Ley 26644 (98 días: 49 pre + 49 post · +30d múltiple/discapacidad · EsSalud)",
        "sustento": "CITT de Maternidad (EsSalud)",
        "requiere_doc": True,
        "custodia_equipo": True,
        "icono": "fa-person-pregnant",
        "color": "pink",
    },
    "FALLECIMIENTO": {
        "nombre": "Licencia por Fallecimiento (Duelo)",
        "codigo_asistencia": "LD",
        "prefijo": "LD",
        "con_goce": True,
        "dias_sugeridos": 5,
        "base_legal": "Ley 31602 (5 días calendario familiar directo + término de distancia)",
        "sustento": "Acta o Certificado de Defunción + acreditación de vínculo",
        "requiere_doc": True,
        "custodia_equipo": False,
        "icono": "fa-ribbon",
        "color": "slate",
    },
    "FAMILIAR_GRAVE": {
        "nombre": "Familiar Grave o Terminal",
        "codigo_asistencia": "LFG",
        "prefijo": "LFG",
        "con_goce": True,
        "dias_sugeridos": 7,
        "base_legal": "Ley 30012 (Hasta 7 días con goce, ampliable a cuenta de vacaciones)",
        "sustento": "Certificado médico oficial del familiar (Anexo Ley 30012)",
        "requiere_doc": True,
        "custodia_equipo": False,
        "icono": "fa-hand-holding-medical",
        "color": "amber",
    },
    "LIC_GOCE": {
        "nombre": "Licencia con Goce de Haber",
        "codigo_asistencia": "LG",
        "prefijo": "LG",
        "con_goce": True,
        "dias_sugeridos": 1,
        "base_legal": "Onomástico, citación judicial/policial, capacitación u otros autorizados",
        "sustento": "Citación, constancia o autorización de jefatura",
        "requiere_doc": False,
        "custodia_equipo": False,
        "icono": "fa-file-circle-check",
        "color": "blue",
    },
    "LIC_SIN_GOCE": {
        "nombre": "Licencia sin Goce de Haber",
        "codigo_asistencia": "LSG",
        "prefijo": "LSG",
        "con_goce": False,
        "dias_sugeridos": 1,
        "base_legal": "Permiso personal sin remuneración (impacta planilla)",
        "sustento": "Solicitud firmada y aprobada por jefatura/RRHH",
        "requiere_doc": False,
        "custodia_equipo": False,
        "icono": "fa-calendar-xmark",
        "color": "amber",
    },
    "SUSPENSION": {
        "nombre": "Suspensión Disciplinaria",
        "codigo_asistencia": "SU",
        "prefijo": "SU",
        "con_goce": False,
        "dias_sugeridos": 1,
        "base_legal": "Medida disciplinaria RIT sin goce de haber",
        "sustento": "Memorándum / Carta de Suspensión firmada",
        "requiere_doc": True,
        "custodia_equipo": False,
        "icono": "fa-gavel",
        "color": "red",
    },
    "COMPENSACION": {
        "nombre": "Descanso Compensatorio",
        "codigo_asistencia": "DC",
        "prefijo": "DC",
        "con_goce": True,
        "dias_sugeridos": 1,
        "base_legal": "Compensación por horas extras o feriados trabajados",
        "sustento": "Autorización de compensación / banco de horas",
        "requiere_doc": False,
        "custodia_equipo": False,
        "icono": "fa-scale-balanced",
        "color": "green",
    },
    "LACTANCIA": {
        "nombre": "Permiso por Lactancia Materna",
        "codigo_asistencia": "LACT",
        "prefijo": "LAC",
        "con_goce": True,
        "dias_sugeridos": 180,
        "base_legal": "Ley 27240 (1 hora diaria hasta que el bebé cumpla 1 año de edad)",
        "sustento": "Partida de nacimiento del menor",
        "requiere_doc": True,
        "custodia_equipo": False,
        "icono": "fa-heart",
        "color": "pink",
    },
}

# Campos obligatorios por tipo (además de empleado, fecha_inicio, fecha_fin y dias_totales)
REQUERIDOS_POR_TIPO = {
    "VACACIONES": [],
    "DM": [
        ("nro_documento_medico", "N° CITT o Certificado Médico (CMP)"),
        ("entidad_emisora", "Centro de Salud / Médico"),
    ],
    "MATERNIDAD": [
        ("nro_documento_medico", "N° CITT de Maternidad (EsSalud)"),
        ("entidad_emisora", "Establecimiento EsSalud / Médico"),
    ],
    "PATERNIDAD": [
        ("nro_documento_medico", "N° Cert. Nacido Vivo o Partida"),
    ],
    "FALLECIMIENTO": [
        ("motivo", "Parentesco con el familiar directo"),
    ],
    "FAMILIAR_GRAVE": [
        ("motivo", "Familiar afectado y diagnóstico"),
        ("nro_documento_medico", "N° Certificado Médico (Anexo Ley 30012)"),
        ("entidad_emisora", "Establecimiento de Salud"),
    ],
    "LIC_GOCE": [
        ("motivo", "Motivo de la licencia con goce"),
    ],
    "LIC_SIN_GOCE": [
        ("motivo", "Motivo personal de la licencia sin goce"),
        ("entidad_emisora", "Jefatura que autoriza"),
    ],
    "SUSPENSION": [
        ("nro_documento_medico", "N° Memorándum / Carta de Suspensión"),
        ("motivo", "Motivo / Falta disciplinaria"),
    ],
    "COMPENSACION": [
        ("motivo", "Feriado o jornada que compensa"),
    ],
    "LACTANCIA": [
        ("motivo", "Horario de la hora de lactancia"),
    ],
}


def _validar_requeridos_tipo(tipo, valores):
    faltantes = []
    for campo, etiqueta in REQUERIDOS_POR_TIPO.get(tipo, []):
        if not _norm_txt(valores.get(campo)):
            faltantes.append(etiqueta)
    return faltantes


# Mapa inverso de código en Planilla/Asistencias -> tipo oficial RRHH (excluye LACT)
CODIGO_A_TIPO = {
    v["codigo_asistencia"].upper(): k
    for k, v in TIPOS_AUSENCIA.items()
    if k != "LACTANCIA" and v.get("codigo_asistencia")
}


def _validar_magic_bytes(raw, ext):
    if not raw or len(raw) < 4:
        return False
    if ext == ".pdf":
        return raw[:4] == b"%PDF" or b"%PDF" in raw[:16]
    if ext in (".jpg", ".jpeg"):
        return raw[:3] == b"\xff\xd8\xff"
    if ext == ".png":
        return raw[:8] == b"\x89PNG\r\n\x1a\n"
    if ext == ".webp":
        return len(raw) >= 12 and raw[:4] == b"RIFF" and raw[8:12] == b"WEBP"
    if ext == ".gif":
        return raw[:6] in (b"GIF87a", b"GIF89a")
    if ext == ".bmp":
        return raw[:2] == b"BM"
    if ext in (".docx", ".xlsx"):
        return raw[:4] in (b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08")
    if ext in (".doc", ".xls"):
        return raw[:8] == b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
    return False


def _nombre_empleado(emp):
    if not emp:
        return ""
    return f"{emp.apellidos or ''} {emp.nombres or ''}".strip()


def _nombre_usuario(u):
    if not u:
        return "SISTEMA"
    try:
        if getattr(u, "empleado", None):
            n = _nombre_empleado(u.empleado)
            if n:
                return n
    except Exception:
        pass
    return str(getattr(u, "user", "SISTEMA") or "SISTEMA")


# =============================================================================
# REGISTRO DEL MÓDULO
# =============================================================================

def registrar_empleados_ausencias(app, db, Usuario, Empleado, areas=None, validador_permiso=None):
    """Registra modelos y rutas de Vacaciones, Descansos Médicos y Licencias."""

    docs_dir = os.path.join(app.root_path, "data", "rrhh_ausencias_docs")
    os.makedirs(docs_dir, exist_ok=True)

    class RrhhAusencia(db.Model):
        __tablename__ = "rrhh_ausencia"
        id = db.Column(db.Integer, primary_key=True)
        codigo = db.Column(db.String(35), unique=True, nullable=True, index=True)
        empleado_id = db.Column(db.Integer, db.ForeignKey("empleado.id_empleado"), nullable=False, index=True)
        tipo = db.Column(db.String(35), nullable=False, index=True)
        codigo_asistencia = db.Column(db.String(10), nullable=False, default="V")
        fecha_inicio = db.Column(db.Date, nullable=False, index=True)
        fecha_fin = db.Column(db.Date, nullable=False, index=True)
        dias_totales = db.Column(db.Integer, nullable=False, default=1)
        con_goce = db.Column(db.Boolean, nullable=False, default=True)
        es_subsidio_essalud = db.Column(db.Boolean, nullable=False, default=False)
        nro_documento_medico = db.Column(db.String(120), nullable=True)
        entidad_emisora = db.Column(db.String(160), nullable=True)
        periodo_vacacional = db.Column(db.String(30), nullable=True)
        motivo = db.Column(db.String(255), nullable=True)
        observaciones = db.Column(db.Text, nullable=True)
        estado = db.Column(db.String(25), nullable=False, default="PROGRAMADA", index=True)
        sincronizado_planilla = db.Column(db.Boolean, nullable=False, default=False)
        dias_planilla_escritos = db.Column(db.Integer, nullable=False, default=0)
        custodia_equipo_estado = db.Column(db.String(25), nullable=False, default="NO_APLICA")
        creado_por = db.Column(db.String(120), nullable=True)
        creado_en = db.Column(db.DateTime, default=_ahora_lima)
        actualizado_en = db.Column(db.DateTime, default=_ahora_lima, onupdate=_ahora_lima)

    class RrhhAusenciaDoc(db.Model):
        __tablename__ = "rrhh_ausencia_doc"
        id = db.Column(db.Integer, primary_key=True)
        ausencia_id = db.Column(db.Integer, db.ForeignKey("rrhh_ausencia.id"), nullable=False, index=True)
        empleado_id = db.Column(db.Integer, db.ForeignKey("empleado.id_empleado"), nullable=False, index=True)
        tipo_documento = db.Column(db.String(60), nullable=False, default="SUSTENTO_FISICO")
        nombre_original = db.Column(db.String(255), nullable=False)
        ruta_relativa = db.Column(db.String(255), nullable=False)
        mime_type = db.Column(db.String(80), nullable=True)
        tamano_bytes = db.Column(db.Integer, nullable=True)
        descripcion = db.Column(db.String(255), nullable=True)
        subido_por = db.Column(db.String(120), nullable=True)
        creado_en = db.Column(db.DateTime, default=_ahora_lima)

    class RrhhAusenciaConfig(db.Model):
        __tablename__ = "rrhh_ausencia_config"
        clave = db.Column(db.String(60), primary_key=True)
        valor = db.Column(db.String(255), nullable=True)
        actualizado_por = db.Column(db.String(120), nullable=True)
        actualizado_en = db.Column(db.DateTime, default=_ahora_lima, onupdate=_ahora_lima)

    class RrhhPendienteDescartado(db.Model):
        __tablename__ = "rrhh_pendiente_descartado"
        id = db.Column(db.Integer, primary_key=True)
        empleado_id = db.Column(db.Integer, db.ForeignKey("empleado.id_empleado"), nullable=False, index=True)
        tipo = db.Column(db.String(35), nullable=False)
        fecha_inicio = db.Column(db.Date, nullable=False, index=True)
        fecha_fin = db.Column(db.Date, nullable=False, index=True)
        motivo = db.Column(db.String(255), nullable=True)
        descartado_por = db.Column(db.String(120), nullable=True)
        creado_en = db.Column(db.DateTime, default=_ahora_lima)

    class RrhhVacacionAjuste(db.Model):
        __tablename__ = "rrhh_vacacion_ajuste"
        id = db.Column(db.Integer, primary_key=True)
        empleado_id = db.Column(db.Integer, db.ForeignKey("empleado.id_empleado"), nullable=False, index=True)
        tipo_ajuste = db.Column(db.String(30), nullable=False, default="GOZADO_PREVIO")
        dias_consumidos = db.Column(db.Float, nullable=False, default=0.0)
        periodo_label = db.Column(db.String(30), nullable=True)
        fecha_referencia = db.Column(db.Date, nullable=True)
        motivo = db.Column(db.String(255), nullable=True)
        creado_por = db.Column(db.String(120), nullable=True)
        creado_en = db.Column(db.DateTime, default=_ahora_lima)

    try:
        with app.app_context():
            RrhhAusencia.__table__.create(bind=db.engine, checkfirst=True)
            RrhhAusenciaDoc.__table__.create(bind=db.engine, checkfirst=True)
            RrhhAusenciaConfig.__table__.create(bind=db.engine, checkfirst=True)
            RrhhPendienteDescartado.__table__.create(bind=db.engine, checkfirst=True)
            RrhhVacacionAjuste.__table__.create(bind=db.engine, checkfirst=True)
            # Auto-migración segura de columna periodo_vacacional si la tabla ya existía
            insp = db.inspect(db.engine)
            cols_aus = {c["name"] for c in insp.get_columns("rrhh_ausencia")}
            if "periodo_vacacional" not in cols_aus:
                with db.engine.begin() as conn:
                    conn.execute(text("ALTER TABLE rrhh_ausencia ADD COLUMN periodo_vacacional VARCHAR(30) NULL"))
    except Exception as e_ddl:
        log.warning("[RRHH_AUSENCIAS] No se pudieron verificar/crear tablas al inicio: %s", e_ddl)

    # -------------------------------------------------------------------------
    # HELPERS INTERNOS
    # -------------------------------------------------------------------------
    def _exigir(accion="ver"):
        uid = session.get("user_id")
        if not uid:
            return None, (jsonify({"error": "Sesión requerida"}), 401)
        u = Usuario.query.get(uid)
        if not u:
            return None, (jsonify({"error": "Sesión inválida"}), 401)
        if validador_permiso and not validador_permiso(u, accion=accion):
            return None, (jsonify({"error": "No tiene permisos para esta operación"}), 403)
        return u, None

    def _siguiente_codigo(tipo):
        info = TIPOS_AUSENCIA.get(tipo) or {}
        pref = info.get("prefijo") or "AUS"
        anio = _hoy_lima().year
        patron = f"{pref}-{anio}-"
        ult = (
            db.session.query(RrhhAusencia.codigo)
            .filter(RrhhAusencia.codigo.like(f"{patron}%"))
            .order_by(RrhhAusencia.id.desc())
            .first()
        )
        n = 1
        if ult and ult[0]:
            m = re.search(r"(\d+)$", str(ult[0]))
            if m:
                n = int(m.group(1)) + 1
        return f"{patron}{n:04d}"

    def _estado_automatico(aus, hoy=None):
        if aus.estado == "ANULADA":
            return "ANULADA"
        h = hoy or _hoy_lima()
        if aus.fecha_fin < h:
            return "COMPLETADA"
        if aus.fecha_inicio <= h <= aus.fecha_fin:
            return "EN_CURSO"
        return "PROGRAMADA"

    def _get_fecha_corte_alertas():
        """
        Fecha desde la cual las marcas V/DM/LP/etc. puestas por supervisores en Asistencias
        generan alerta 'Pendiente por Formalizar'.
        Si aún no está configurada, se fija automáticamente al día de hoy (arranque limpio
        en producción sin avalancha de marcas históricas antiguas).
        """
        try:
            row = RrhhAusenciaConfig.query.get("fecha_corte_alertas")
            if row and row.valor:
                d = _parse_date(row.valor)
                if d:
                    return d
            hoy = _hoy_lima()
            if not row:
                db.session.add(RrhhAusenciaConfig(
                    clave="fecha_corte_alertas",
                    valor=hoy.isoformat(),
                    actualizado_por="SISTEMA",
                ))
                db.session.commit()
            return hoy
        except Exception:
            try:
                db.session.rollback()
            except Exception:
                pass
            return _hoy_lima()

    def _fechas_v_asistencias(emp_ids=None):
        """
        Escanea las 9 tablas de Asistencias (empleado_*) y devuelve
        {id_empleado: {fecha: area_nombre}} para todas las marcas con estado = 'V'.
        No requiere ninguna importación manual: usa el histórico real de Asistencias.
        """
        mapa = defaultdict(dict)
        if not areas:
            return mapa
        ids_set = sorted({int(x) for x in emp_ids if x}) if emp_ids is not None else None
        if ids_set is not None and not ids_set:
            return mapa
        for clave_area, cfg in areas.items():
            M = cfg.get("modelo")
            if not M:
                continue
            try:
                q = db.session.query(M.id_empleado, M.fec_asist, M.estado).filter(
                    M.id_empleado.isnot(None),
                    M.fec_asist.isnot(None),
                    M.estado.isnot(None),
                )
                if ids_set is not None:
                    q = q.filter(M.id_empleado.in_(ids_set))
                area_nom = cfg.get("nombre") or clave_area
                for eid, fec, est in q.all():
                    if str(est).strip().upper() == "V":
                        mapa[int(eid)][fec] = area_nom
            except Exception as e_v:
                log.warning("[RRHH_AUSENCIAS] Error leyendo marcas V en %s: %s", clave_area, e_v)
        return mapa

    def _construir_kardex_vacaciones(emp, ausencias_emp, fechas_v_emp=None, ajustes_emp=None, docs_by_aus=None):
        """
        Motor unificado de Control de Vacaciones (Perú D.L. 713 — imputación FIFO).
        Cruza automáticamente:
          - fecha_ingreso y régimen laboral (30d General / 15d MYPE)
          - Vacaciones formalizadas en rrhh_ausencia
          - Marcas históricas 'V' en Asistencias (sin duplicar fechas ya cubiertas por RRHH)
          - Ajustes manuales opcionales (compra/venta o correcciones puntuales)
        """
        hoy = _hoy_lima()
        reg_txt = (getattr(emp, "regimen_laboral", "") or "").upper()
        dias_anio = 15 if any(k in reg_txt for k in ("MYPE", "MICRO", "PEQUE")) else 30

        # 1) Vacaciones registradas en RRHH (sin anuladas)
        vacs_rrhh = [a for a in (ausencias_emp or []) if a.tipo == "VACACIONES" and a.estado != "ANULADA"]
        cubiertas = set()
        gozados_rrhh = 0
        programados_rrhh = 0
        en_vac_hoy = False
        bloques_historial = []

        for a in vacs_rrhh:
            cur = a.fecha_inicio
            while cur <= a.fecha_fin:
                cubiertas.add(cur)
                cur += timedelta(days=1)
            dias_a = int(a.dias_totales or ((a.fecha_fin - a.fecha_inicio).days + 1))
            est_a = _estado_automatico(a, hoy)
            if est_a == "EN_CURSO":
                en_vac_hoy = True
            if a.fecha_inicio <= hoy:
                gozados_rrhh += dias_a
            else:
                programados_rrhh += dias_a
            per_expl = _normalizar_periodo_label(getattr(a, "periodo_vacacional", None))
            if not per_expl and a.motivo:
                m_per = re.match(r"^\s*(20\d{2})\s*[-/]\s*(20\d{2})\s*$", str(a.motivo))
                if m_per:
                    per_expl = f"{m_per.group(1)}-{m_per.group(2)}"
            bloques_historial.append({
                "origen": "RRHH",
                "ausencia_id": a.id,
                "codigo": a.codigo or f"VAC-{a.id:04d}",
                "fecha_inicio": a.fecha_inicio.isoformat(),
                "fecha_fin": a.fecha_fin.isoformat(),
                "dias": dias_a,
                "dias_marcados": dias_a,
                "estado": est_a,
                "es_programado": a.fecha_inicio > hoy,
                "periodo_vacacional": per_expl,
                "periodo_aplicado": "",
                "periodo_modo": "MANUAL" if per_expl else "FIFO",
                "motivo": a.motivo or "",
                "nro_documento": a.nro_documento_medico or "",
                "documentos": (docs_by_aus or {}).get(a.id, []),
                "area": (emp.area or "") if emp else "",
            })

        # 2) Marcas históricas 'V' de Asistencias NO cubiertas por RRHH (agrupadas puenteando domingos)
        v_map = fechas_v_emp or {}
        fechas_libres = sorted(f for f in v_map.keys() if f not in cubiertas)
        bloques_v = []
        for fec in fechas_libres:
            area_nom = v_map[fec]
            if not bloques_v:
                bloques_v.append({"ini": fec, "fin": fec, "marcados": 1, "area": area_nom})
                continue
            ult = bloques_v[-1]
            gap = (fec - ult["fin"]).days
            es_puente_dom = (gap == 2 and (ult["fin"] + timedelta(days=1)).weekday() == 6)
            if gap <= 1 or es_puente_dom:
                if fec > ult["fin"]:
                    ult["fin"] = fec
                ult["marcados"] += 1
            else:
                bloques_v.append({"ini": fec, "fin": fec, "marcados": 1, "area": area_nom})

        gozados_asist = 0
        programados_asist = 0
        for b in bloques_v:
            b_fin, dias_cal = _ajustar_domingo_final_vac(b["ini"], b["fin"])
            if b["ini"] <= hoy <= b_fin:
                en_vac_hoy = True
                est_b = "EN_CURSO"
            elif b_fin < hoy:
                est_b = "COMPLETADA"
            else:
                est_b = "PROGRAMADA"
            if b["ini"] <= hoy:
                gozados_asist += dias_cal
            else:
                programados_asist += dias_cal
            bloques_historial.append({
                "origen": "ASISTENCIA_V",
                "ausencia_id": None,
                "codigo": "ASIST-V",
                "fecha_inicio": b["ini"].isoformat(),
                "fecha_fin": b_fin.isoformat(),
                "dias": dias_cal,
                "dias_marcados": b["marcados"],
                "estado": est_b,
                "es_programado": b["ini"] > hoy,
                "periodo_vacacional": "",
                "periodo_aplicado": "",
                "periodo_modo": "FIFO",
                "motivo": f"Marcado 'V' en Asistencias ({b['area']})",
                "nro_documento": "",
                "documentos": [],
                "area": b["area"],
            })

        # 3) Ajustes manuales opcionales
        ajustes_lista = []
        ajustes_consumidos = 0.0
        for aj in (ajustes_emp or []):
            ajustes_consumidos += float(aj.dias_consumidos or 0.0)
            ajustes_lista.append({
                "id": aj.id,
                "tipo_ajuste": aj.tipo_ajuste,
                "dias_consumidos": float(aj.dias_consumidos or 0.0),
                "periodo_label": _normalizar_periodo_label(aj.periodo_label),
                "fecha_referencia": aj.fecha_referencia.isoformat() if aj.fecha_referencia else "",
                "motivo": aj.motivo or "",
                "creado_por": aj.creado_por or "",
                "creado_en": aj.creado_en.strftime("%d/%m/%Y %H:%M") if aj.creado_en else "",
            })

        def _limpio(v):
            r = round(float(v or 0.0), 1)
            return int(r) if r.is_integer() else r

        total_gozados = _limpio(gozados_rrhh + gozados_asist + ajustes_consumidos)
        total_programados = _limpio(programados_rrhh + programados_asist)

        # 4) Periodos laborales D.L. 713 e imputación Dirigida (periodo elegido) + FIFO
        periodos = []
        ganados_cumplidos = 0
        ganados_truncos = 0.0
        anios_serv = 0.0
        fecha_ing = emp.fecha_ingreso if emp else None
        if fecha_ing:
            ref_fin = emp.fecha_cese if (emp.fecha_cese and emp.fecha_cese < hoy) else hoy
            dias_trab = max(0, (ref_fin - fecha_ing).days)
            anios_serv = round(dias_trab / 365.25, 2)

            p_ini = fecha_ing
            idx_p = 1
            while p_ini <= ref_fin and idx_p <= 30:
                sig_aniv = _sumar_anios(fecha_ing, idx_p)
                p_fin = sig_aniv - timedelta(days=1)
                es_cumplido = p_fin < ref_fin
                if es_cumplido:
                    gan_p = int(dias_anio)
                    ganados_cumplidos += gan_p
                    limite_goce = _sumar_anios(sig_aniv, 1) - timedelta(days=1)
                else:
                    dias_en_p = max(0, (ref_fin - p_ini).days)
                    gan_p = round((dias_en_p / 365.0) * dias_anio, 1)
                    ganados_truncos += gan_p
                    limite_goce = None
                periodos.append({
                    "nro": idx_p,
                    "label": f"{p_ini.year}-{p_fin.year}",
                    "inicio": p_ini.isoformat(),
                    "fin": p_fin.isoformat(),
                    "es_cumplido": es_cumplido,
                    "ganados": gan_p,
                    "gozados": 0.0,
                    "programados": 0.0,
                    "pendientes": gan_p,
                    "fecha_limite_goce": limite_goce.isoformat() if limite_goce else "",
                    "estado": "EN_CURSO" if not es_cumplido else "PENDIENTE",
                })
                p_ini = sig_aniv
                idx_p += 1

        cumplidos_list = [p for p in periodos if p["es_cumplido"]]
        per_by_label = {p["label"]: p for p in cumplidos_list}

        def _cap_periodo(p):
            return round(max(0.0, float(p["ganados"]) - float(p["gozados"]) - float(p["programados"])), 1)

        def _asignar_fifo(dias_amt, es_prog):
            rest = round(float(dias_amt), 1)
            usados_labels = []
            for p in cumplidos_list:
                if rest <= 0:
                    break
                cap = _cap_periodo(p)
                if cap <= 0:
                    continue
                toma = min(cap, rest)
                if es_prog:
                    p["programados"] = round(float(p["programados"]) + toma, 1)
                else:
                    p["gozados"] = round(float(p["gozados"]) + toma, 1)
                rest = round(rest - toma, 1)
                if p["label"] not in usados_labels:
                    usados_labels.append(p["label"])
            return usados_labels

        # Pasada 1: Imputación directa para vacaciones y ajustes con periodo elegido explícitamente
        bloques_sin_periodo = []
        for b in sorted(bloques_historial, key=lambda x: x["fecha_inicio"]):
            per_lbl = b.get("periodo_vacacional") or ""
            if per_lbl and per_lbl in per_by_label:
                p_obj = per_by_label[per_lbl]
                if b["es_programado"]:
                    p_obj["programados"] = round(float(p_obj["programados"]) + float(b["dias"]), 1)
                else:
                    p_obj["gozados"] = round(float(p_obj["gozados"]) + float(b["dias"]), 1)
                b["periodo_aplicado"] = per_lbl
                b["periodo_modo"] = "MANUAL"
            else:
                bloques_sin_periodo.append(b)

        ajustes_sin_periodo = 0.0
        for aj in ajustes_lista:
            per_lbl = aj.get("periodo_label") or ""
            if per_lbl and per_lbl in per_by_label:
                p_obj = per_by_label[per_lbl]
                p_obj["gozados"] = round(max(0.0, float(p_obj["gozados"]) + float(aj["dias_consumidos"])), 1)
            else:
                ajustes_sin_periodo = round(ajustes_sin_periodo + float(aj["dias_consumidos"]), 1)

        # Pasada 2: Imputación FIFO (del más antiguo al más reciente) para bloques sin periodo específico
        if ajustes_sin_periodo > 0:
            _asignar_fifo(ajustes_sin_periodo, es_prog=False)
        elif ajustes_sin_periodo < 0:
            # Bonificación sin periodo: libera días empezando por el periodo cumplido más reciente con gozados
            cred = abs(ajustes_sin_periodo)
            for p in reversed(cumplidos_list):
                if cred <= 0:
                    break
                lib = min(float(p["gozados"]), cred)
                p["gozados"] = round(float(p["gozados"]) - lib, 1)
                cred = round(cred - lib, 1)

        for b in bloques_sin_periodo:
            lbls = _asignar_fifo(b["dias"], es_prog=b["es_programado"])
            b["periodo_aplicado"] = ", ".join(lbls) if lbls else (cumplidos_list[-1]["label"] if cumplidos_list else "Sin periodo cumplido")
            b["periodo_modo"] = "FIFO"

        bloques_historial.sort(key=lambda x: x["fecha_inicio"], reverse=True)

        # Recalcular pendientes y estado de cada periodo
        pendientes_cumplidos = 0.0
        tiene_vencidas = False
        tiene_por_vencer = False

        for p in periodos:
            if not p["es_cumplido"]:
                p["gozados"] = 0
                p["programados"] = 0
                p["pendientes"] = _limpio(p["ganados"])
                p["estado"] = "EN_CURSO"
                continue

            pend = round(max(0.0, float(p["ganados"]) - float(p["gozados"]) - float(p["programados"])), 1)
            p["gozados"] = _limpio(p["gozados"])
            p["programados"] = _limpio(p["programados"])
            p["pendientes"] = _limpio(pend)

            if pend <= 0:
                p["estado"] = "COMPLETO"
            else:
                pendientes_cumplidos = round(pendientes_cumplidos + pend, 1)
                lim = _parse_date(p["fecha_limite_goce"])
                if lim and hoy > lim:
                    p["estado"] = "VENCIDO"
                    tiene_vencidas = True
                elif lim and hoy >= lim - timedelta(days=60):
                    p["estado"] = "POR_VENCER"
                    tiene_por_vencer = True
                else:
                    p["estado"] = "PENDIENTE"

        # Saldo disponible REAL = solo periodos cumplidos (entero exacto sin truncas)
        disponibles_reales = _limpio(ganados_cumplidos - float(total_gozados) - float(total_programados))
        periodos_cumplidos_cnt = sum(1 for p in periodos if p["es_cumplido"])

        if not fecha_ing:
            estado_vac = "SIN_FECHA_INGRESO"
        elif en_vac_hoy:
            estado_vac = "EN_VACACIONES"
        elif tiene_vencidas:
            estado_vac = "VENCIDAS"
        elif tiene_por_vencer:
            estado_vac = "POR_VENCER"
        elif periodos_cumplidos_cnt > 0 and total_gozados <= 0:
            estado_vac = "SIN_TOMAR"
        elif pendientes_cumplidos > 0:
            estado_vac = "PENDIENTE"
        else:
            estado_vac = "AL_DIA"

        return {
            "regimen_dias_anio": dias_anio,
            "anios_servicio": anios_serv,
            "fecha_ingreso": fecha_ing.isoformat() if fecha_ing else "",
            "ganados": int(ganados_cumplidos),
            "ganados_cumplidos": int(ganados_cumplidos),
            "ganados_truncos": _limpio(ganados_truncos),
            "gozados": total_gozados,
            "gozados_rrhh": gozados_rrhh,
            "gozados_asistencia": gozados_asist,
            "ajustes_consumidos": _limpio(ajustes_consumidos),
            "programados": total_programados,
            "pendientes_cumplidos": _limpio(pendientes_cumplidos),
            "disponibles": disponibles_reales,
            "estado_vac": estado_vac,
            "en_vacaciones_hoy": en_vac_hoy,
            "tiene_vencidas": tiene_vencidas,
            "tiene_por_vencer": tiene_por_vencer,
            "periodos_cumplidos": periodos_cumplidos_cnt,
            "periodos": periodos,
            "historial": bloques_historial,
            "ajustes": ajustes_lista,
        }

    def _saldo_vacaciones_emp(emp, ausencias_emp, fechas_v_emp=None, ajustes_emp=None):
        if emp and fechas_v_emp is None:
            fechas_v_emp = _fechas_v_asistencias([emp.id_empleado]).get(emp.id_empleado, {})
        if emp and ajustes_emp is None:
            ajustes_emp = RrhhVacacionAjuste.query.filter_by(empleado_id=emp.id_empleado).order_by(RrhhVacacionAjuste.id.desc()).all()
        return _construir_kardex_vacaciones(emp, ausencias_emp, fechas_v_emp=fechas_v_emp, ajustes_emp=ajustes_emp)

    def _dias_dm_en_anio(empleado_id, anio, excluir_id=None):
        ini_a = date(anio, 1, 1)
        fin_a = date(anio, 12, 31)
        q = RrhhAusencia.query.filter(
            RrhhAusencia.empleado_id == empleado_id,
            RrhhAusencia.tipo == "DM",
            RrhhAusencia.estado != "ANULADA",
            RrhhAusencia.fecha_fin >= ini_a,
            RrhhAusencia.fecha_inicio <= fin_a,
        )
        if excluir_id:
            q = q.filter(RrhhAusencia.id != excluir_id)
        total = 0
        for r in q.all():
            if r.fecha_inicio.year == anio and r.fecha_fin.year == anio and r.dias_totales:
                total += int(r.dias_totales)
            else:
                d1 = max(r.fecha_inicio, ini_a)
                d2 = min(r.fecha_fin, fin_a)
                if d2 >= d1:
                    total += (d2 - d1).days + 1
        return total

    def _cfg_planilla_empleado(emp):
        """Resuelve (clave_area, cfg) de ASISTENCIA_AREAS de forma tolerante a tildes y variantes."""
        if not emp or not areas:
            return None, None
        ar = _norm_area(emp.area)
        if ar:
            # 1) Coincidencia exacta contra area_filtro (prioritaria)
            for clave, cfg in areas.items():
                if ar == _norm_area(cfg.get("area_filtro")):
                    return clave, cfg
            # 2) Coincidencia exacta contra lista areas
            for clave, cfg in areas.items():
                if ar in [_norm_area(x) for x in (cfg.get("areas") or [])]:
                    return clave, cfg
            # 3) Sinónimos y variantes habituales en RRHH / Planilla
            reglas = [
                ("administrativo_1", ("ADMIN", "OFICINA", "GERENC", "RRHH", "RECURSOS", "SISTEM", "TI", "CONTA", "LOGIST", "ALMACEN", "FACTUR", "DIGIT")),
                ("lecturas", ("TOMA DE ESTADO", "LECTURA")),
                ("distribucion", ("DISTRIBUC", "REPARTO")),
                ("recaudacion", ("RECAUDAC", "COBRANZ")),
                ("inspecciones", ("INSPECC",)),
                ("catastro", ("CATASTR",)),
                ("medidores", ("MEDIC", "MEDIDOR")),
                ("persuasivas", ("PERSUASIV", "CORTE", "REAPERTUR", "CIERRE")),
                ("norte", ("NORTE",)),
            ]
            for clave, palabras in reglas:
                if clave in areas and any(p in ar for p in palabras):
                    return clave, areas[clave]

        # 4) Respaldo: buscar en qué tabla ya tiene marcaciones/planilla recientes este empleado
        mejor_clave, mejor_cfg, mejor_fecha = None, None, None
        for clave, cfg in areas.items():
            M = cfg.get("modelo")
            if not M:
                continue
            try:
                ult = (
                    db.session.query(M.fec_asist)
                    .filter(M.id_empleado == emp.id_empleado)
                    .order_by(M.fec_asist.desc())
                    .first()
                )
                if ult and ult[0] and (mejor_fecha is None or ult[0] > mejor_fecha):
                    mejor_fecha = ult[0]
                    mejor_clave, mejor_cfg = clave, cfg
            except Exception:
                pass
        if mejor_cfg:
            return mejor_clave, mejor_cfg

        # 5) Último respaldo: administrativo_1 para no perder el registro
        if "administrativo_1" in areas:
            return "administrativo_1", areas["administrativo_1"]
        return None, None

    def _sincronizar_control_asistencia(aus, emp, cod_est, just_txt, incluir_domingos=False, actor_id=None):
        """
        Sincroniza también con Control de Asistencia (tablas 'permiso' y 'jornada_dia')
        para que aparezca inmediatamente como permiso aprobado y con su letra de planilla.
        """
        if not emp or aus.tipo == "LACTANCIA" or aus.estado == "ANULADA":
            return 0
        ahora = _ahora_lima()
        jornadas_ok = 0
        try:
            with db.session.begin_nested():
                # 1) Permiso de día completo aprobado (visible en pestaña Permisos y en cada día)
                db.session.execute(
                    text("DELETE FROM permiso WHERE id_empleado = :eid AND motivo LIKE :pat"),
                    {"eid": int(emp.id_empleado), "pat": f"[{aus.codigo}]%"},
                )
                desde_dt = datetime.combine(aus.fecha_inicio, dt_time(0, 0, 0))
                hasta_dt = datetime.combine(aus.fecha_fin, dt_time(23, 59, 59))
                db.session.execute(text("""
                    INSERT INTO permiso (
                        id_empleado, tipo, desde, hasta, con_goce, minutos_compensados,
                        estado_planilla, motivo, estado, origen,
                        solicitado_por, solicitado_el, resuelto_por, resuelto_el, respuesta
                    ) VALUES (
                        :eid, 'DIA_COMPLETO', :desde, :hasta, :con_goce, 0,
                        :est_pl, :motivo, 'APROBADO', 'WEB',
                        :actor, :ahora, :actor, :ahora, :resp
                    )
                """), {
                    "eid": int(emp.id_empleado),
                    "desde": desde_dt,
                    "hasta": hasta_dt,
                    "con_goce": bool(aus.con_goce),
                    "est_pl": str(cod_est)[:5],
                    "motivo": just_txt[:250],
                    "actor": int(actor_id) if actor_id else None,
                    "ahora": ahora,
                    "resp": f"Sincronizado desde Gestión de Empleados ({aus.codigo})",
                })

                # 2) Jornada diaria con estado_sugerido y estado_final confirmados
                dia = aus.fecha_inicio
                while dia <= aus.fecha_fin:
                    if not incluir_domingos and dia.weekday() == 6:
                        dia += timedelta(days=1)
                        continue
                    ex = db.session.execute(
                        text("SELECT id FROM jornada_dia WHERE id_empleado = :eid AND fecha = :fec LIMIT 1"),
                        {"eid": int(emp.id_empleado), "fec": dia},
                    ).first()
                    if ex:
                        db.session.execute(text("""
                            UPDATE jornada_dia
                            SET estado_sugerido = :cod,
                                estado_final = :cod,
                                requiere_revision = 0,
                                motivo_revision = :mot,
                                confirmado_por = :actor,
                                confirmado_el = :ahora,
                                calculado_el = :ahora
                            WHERE id = :jid
                        """), {
                            "cod": str(cod_est)[:5],
                            "mot": just_txt[:250],
                            "actor": int(actor_id) if actor_id else None,
                            "ahora": ahora,
                            "jid": int(ex[0]),
                        })
                    else:
                        db.session.execute(text("""
                            INSERT INTO jornada_dia (
                                id_empleado, fecha, area, laborable,
                                minutos_trabajados, minutos_refrigerio, minutos_tardanza,
                                minutos_salida_antes, minutos_sobretiempo,
                                estado_sugerido, estado_final, requiere_revision,
                                motivo_revision, calculado_el, confirmado_por, confirmado_el
                            ) VALUES (
                                :eid, :fec, :area, 1,
                                0, 0, 0, 0, 0,
                                :cod, :cod, 0,
                                :mot, :ahora, :actor, :ahora
                            )
                        """), {
                            "eid": int(emp.id_empleado),
                            "fec": dia,
                            "area": (emp.area or "")[:50],
                            "cod": str(cod_est)[:5],
                            "mot": just_txt[:250],
                            "ahora": ahora,
                            "actor": int(actor_id) if actor_id else None,
                        })
                    jornadas_ok += 1
                    dia += timedelta(days=1)
        except Exception as e_ctrl:
            log.warning("[RRHH_AUSENCIAS] Control de Asistencia no sincronizado (opcional): %s", e_ctrl)
        return jornadas_ok

    def _limpiar_control_asistencia(aus, emp):
        """Elimina de Control de Asistencia el permiso y jornadas autogeneradas por este código."""
        if not emp or not aus.codigo:
            return
        pat = f"[{aus.codigo}]%"
        try:
            with db.session.begin_nested():
                db.session.execute(
                    text("DELETE FROM permiso WHERE id_empleado = :eid AND motivo LIKE :pat"),
                    {"eid": int(emp.id_empleado), "pat": pat},
                )
                # Borra jornadas creadas solo por la ausencia (sin marcaciones reales)
                db.session.execute(text("""
                    DELETE FROM jornada_dia
                    WHERE id_empleado = :eid
                      AND motivo_revision LIKE :pat
                      AND hora_entrada IS NULL
                      AND hora_salida IS NULL
                """), {"eid": int(emp.id_empleado), "pat": pat})
                # Si alguna sí tenía marcaciones reales, solo limpia la marca final de la ausencia
                db.session.execute(text("""
                    UPDATE jornada_dia
                    SET estado_final = NULL, motivo_revision = NULL
                    WHERE id_empleado = :eid AND motivo_revision LIKE :pat
                """), {"eid": int(emp.id_empleado), "pat": pat})
        except Exception as e_cl:
            log.warning("[RRHH_AUSENCIAS] No se pudo limpiar Control de Asistencia: %s", e_cl)

    def _sincronizar_planilla(aus, emp, incluir_domingos=False, actor_id=None):
        """
        Autorrellena el código (V, DM, LP, LD, LM, LFG, LG, LSG, SU, DC) en:
          1) La tabla de Planilla / Asistencias del área (empleado_*), respetando
             filas existentes en cualquier área para evitar choques entre áreas.
          2) Control de Asistencia (tablas permiso y jornada_dia).
        Devuelve (dias_escritos, nombre_area_planilla).
        """
        if not emp or aus.tipo == "LACTANCIA" or aus.estado == "ANULADA":
            return 0, ""
        clave_area, cfg = _cfg_planilla_empleado(emp)
        modelo = cfg.get("modelo") if cfg else None
        if not modelo:
            return 0, ""
        info = TIPOS_AUSENCIA.get(aus.tipo) or {}
        cod_est = aus.codigo_asistencia or info.get("codigo_asistencia") or "LG"
        just_txt = f"[{aus.codigo}] {info.get('nombre', aus.tipo)}"
        if aus.nro_documento_medico:
            just_txt += f" ({aus.nro_documento_medico})"
        just_txt = just_txt[:240]

        modelos_todos = [c["modelo"] for c in areas.values() if c.get("modelo")]
        nom_planilla = getattr(emp, "nombre_completo", None) or _nombre_empleado(emp) or (emp.nombres or "").strip()
        area_planilla = (emp.area or cfg.get("area_filtro") or "").strip()

        escritos = 0
        dia = aus.fecha_inicio
        while dia <= aus.fecha_fin:
            if not incluir_domingos and dia.weekday() == 6:
                dia += timedelta(days=1)
                continue

            # Si ya existe registro de ese empleado ese día en su tabla o en otra tabla de área,
            # actualizamos esa fila para no generar conflicto duplicado entre áreas.
            fila = modelo.query.filter_by(id_empleado=emp.id_empleado, fec_asist=dia).first()
            if not fila:
                for otro_m in modelos_todos:
                    if otro_m is modelo:
                        continue
                    otra = otro_m.query.filter_by(id_empleado=emp.id_empleado, fec_asist=dia).first()
                    if otra:
                        fila = otra
                        break

            if fila:
                fila.estado = cod_est
                if hasattr(fila, "justificacion"):
                    fila.justificacion = just_txt
            else:
                kwargs = dict(
                    id_empleado=emp.id_empleado,
                    nombres=nom_planilla,
                    dni=emp.dni or "",
                    cargo=emp.cargo or "",
                    area=area_planilla,
                    mes=MESES_ES.get(dia.month, ""),
                    fec_asist=dia,
                    estado=cod_est,
                    justificacion=just_txt,
                )
                if hasattr(modelo, "cod_ope"):
                    kwargs["cod_ope"] = emp.cod_ope or None
                db.session.add(modelo(**kwargs))
            escritos += 1
            dia += timedelta(days=1)

        aus.sincronizado_planilla = escritos > 0
        aus.dias_planilla_escritos = escritos

        # Sincronizar también en Control de Asistencia (permiso + jornada_dia)
        _sincronizar_control_asistencia(
            aus, emp, cod_est, just_txt,
            incluir_domingos=incluir_domingos, actor_id=actor_id,
        )
        return escritos, (cfg.get("nombre") or clave_area or "")

    def _limpiar_planilla(aus, emp):
        """Al anular o editar una ausencia, elimina las filas de planilla y control generadas por este código."""
        if not emp or not aus.codigo:
            return 0
        patron = f"[{aus.codigo}]%"
        limpiados = 0
        if areas:
            for cfg in areas.values():
                M = cfg.get("modelo")
                if not M or not hasattr(M, "justificacion"):
                    continue
                filas = M.query.filter(
                    M.id_empleado == emp.id_empleado,
                    M.justificacion.like(patron),
                ).all()
                for f in filas:
                    db.session.delete(f)
                    limpiados += 1
        _limpiar_control_asistencia(aus, emp)
        aus.sincronizado_planilla = False
        aus.dias_planilla_escritos = 0
        return limpiados

    # --- PUENTE DIRECTO CON EQUIPOS MÓVILES (Custodia por Vacaciones) ---
    def _equipos_de_empleados(emp_ids=None):
        """Consulta equipos activos / en custodia por vacaciones desde em_asignacion + em_equipo."""
        mapa = defaultdict(list)
        try:
            if emp_ids is not None:
                ids = sorted({int(x) for x in emp_ids if x})
                if not ids:
                    return mapa
                ph = ",".join(str(x) for x in ids)
                where_emp = f"a.empleado_id IN ({ph})"
            else:
                where_emp = "a.empleado_id IS NOT NULL"

            rows = db.session.execute(text(f"""
                SELECT a.id, a.empleado_id, a.estado, a.codigo_acta,
                       a.fecha_vac_inicio, a.fecha_vac_fin,
                       e.id AS eq_id, e.codigo_interno, e.tipo, e.marca, e.modelo,
                       e.imei1, e.numero_serie, e.estado AS eq_estado
                FROM em_asignacion a
                INNER JOIN em_equipo e ON e.id = a.equipo_id
                WHERE {where_emp}
                  AND a.estado IN ('ACTIVA', 'EN_VACACIONES')
                ORDER BY a.id DESC
            """)).fetchall()
            for r in rows:
                mapa[int(r[1])].append({
                    "asignacion_id": int(r[0]),
                    "estado_asignacion": r[2],
                    "codigo_acta": r[3] or f"ACT-{r[0]:04d}",
                    "fecha_vac_inicio": r[4].isoformat() if r[4] else "",
                    "fecha_vac_fin": r[5].isoformat() if r[5] else "",
                    "equipo_id": int(r[6]),
                    "codigo_interno": r[7] or "",
                    "tipo": r[8] or "CELULAR",
                    "marca_modelo": f"{r[9] or ''} {r[10] or ''}".strip(),
                    "imei_serie": r[11] or r[12] or "",
                    "equipo_estado": r[13] or "",
                    "pdf_vacaciones_url": f"/api/equipos_moviles/pdf/asignacion/{int(r[0])}/vacaciones",
                })
        except Exception as e_eq:
            log.warning("[RRHH_AUSENCIAS] Puente Equipos Móviles no disponible: %s", e_eq)
            try:
                db.session.rollback()
            except Exception:
                pass
        return mapa

    def _aplicar_custodia_equipos(empleado_id, accion, fecha_ini=None, fecha_fin=None, actor="", desvincular_app=True):
        """
        Pasa los equipos activos del empleado a EN_CUSTODIA_VACACIONES (y desvincula app en Monitoreo)
        o los reentrega a ASIGNADO al terminar las vacaciones.
        """
        afectados = 0
        try:
            with db.session.begin_nested():
                ahora = _ahora_lima()
                if accion == "custodiar":
                    rows = db.session.execute(text("""
                        SELECT a.id, a.equipo_id, e.tipo
                        FROM em_asignacion a
                        INNER JOIN em_equipo e ON e.id = a.equipo_id
                        WHERE a.empleado_id = :eid AND a.estado = 'ACTIVA'
                    """), {"eid": int(empleado_id)}).fetchall()
                    nota = f"\n[Custodia Vacaciones RRHH {_hoy_lima().strftime('%d/%m/%Y')} - {actor}]: Equipo recibido en custodia."
                    tiene_cel = False
                    for r in rows:
                        aid, eqid, etipo = int(r[0]), int(r[1]), r[2]
                        db.session.execute(text("""
                            UPDATE em_asignacion
                            SET estado = 'EN_VACACIONES',
                                fecha_vac_inicio = :fi,
                                fecha_vac_fin = :ff,
                                observaciones = CONCAT(COALESCE(observaciones, ''), :nota)
                            WHERE id = :aid
                        """), {"fi": fecha_ini or _hoy_lima(), "ff": fecha_fin, "nota": nota, "aid": aid})
                        db.session.execute(text("""
                            UPDATE em_equipo
                            SET estado = 'EN_CUSTODIA_VACACIONES', actualizado_en = :ah
                            WHERE id = :eqid
                        """), {"ah": ahora, "eqid": eqid})
                        if etipo in ("CELULAR", "TABLET"):
                            tiene_cel = True
                        afectados += 1
                    if desvincular_app and tiene_cel:
                        usrs = Usuario.query.filter_by(id_empleado=int(empleado_id)).all()
                        if usrs:
                            uids = ",".join(str(int(x.id_usuario)) for x in usrs)
                            db.session.execute(text(f"DELETE FROM vinculo_dispositivo WHERE id_usuario IN ({uids})"))
                elif accion == "reentregar":
                    rows = db.session.execute(text("""
                        SELECT a.id, a.equipo_id
                        FROM em_asignacion a
                        WHERE a.empleado_id = :eid AND a.estado = 'EN_VACACIONES'
                    """), {"eid": int(empleado_id)}).fetchall()
                    nota = f"\n[Retorno Vacaciones RRHH {_hoy_lima().strftime('%d/%m/%Y')} - {actor}]: Equipo reentregado."
                    for r in rows:
                        aid, eqid = int(r[0]), int(r[1])
                        db.session.execute(text("""
                            UPDATE em_asignacion
                            SET estado = 'ACTIVA',
                                observaciones = CONCAT(COALESCE(observaciones, ''), :nota)
                            WHERE id = :aid
                        """), {"nota": nota, "aid": aid})
                        db.session.execute(text("""
                            UPDATE em_equipo
                            SET estado = 'ASIGNADO', actualizado_en = :ah
                            WHERE id = :eqid
                        """), {"ah": ahora, "eqid": eqid})
                        afectados += 1
        except Exception as e_cust:
            log.warning("[RRHH_AUSENCIAS] Error cambiando custodia de equipos: %s", e_cust)
        return afectados

    def _detectar_pendientes_asistencia(emp_map, anio=None, emp_id=None, tipo_filtro=None, eqs_by_emp=None):
        """
        Escanea las 9 tablas de Asistencias (empleado_*) buscando marcas de
        V, DM, LP, LM, LD, LFG, LG, LSG, SU, DC registradas por supervisores
        que aún NO tienen expediente formalizado en rrhh_ausencia.
        Agrupa días consecutivos (puenteando domingos no laborables) en un solo bloque.
        """
        if not areas:
            return []

        hoy = _hoy_lima()
        fecha_corte = _get_fecha_corte_alertas()
        anio_eff = int(anio) if anio else hoy.year
        ini_rango = max(date(anio_eff, 1, 1), fecha_corte)
        fin_rango = date(anio_eff, 12, 31)
        if ini_rango > fin_rango:
            return []
        codigos_objetivo = list(CODIGO_A_TIPO.keys())
        if tipo_filtro and tipo_filtro in TIPOS_AUSENCIA:
            cod_f = (TIPOS_AUSENCIA[tipo_filtro].get("codigo_asistencia") or "").upper()
            codigos_objetivo = [cod_f] if cod_f in CODIGO_A_TIPO else []
        if not codigos_objetivo:
            return []

        # 1) Días ya cubiertos por cualquier ausencia vigente en RRHH o marcados 'Ya gestionado'
        q_cub = RrhhAusencia.query.filter(
            RrhhAusencia.estado != "ANULADA",
            RrhhAusencia.tipo != "LACTANCIA",
            RrhhAusencia.fecha_fin >= ini_rango,
            RrhhAusencia.fecha_inicio <= fin_rango,
        )
        if emp_id:
            q_cub = q_cub.filter(RrhhAusencia.empleado_id == int(emp_id))

        cubiertos = set()
        for a in q_cub.all():
            d1 = max(a.fecha_inicio, ini_rango)
            d2 = min(a.fecha_fin, fin_rango)
            cur = d1
            while cur <= d2:
                cubiertos.add((int(a.empleado_id), cur))
                cur += timedelta(days=1)

        # Días descartados como 'Ya gestionado manualmente'
        q_desc = RrhhPendienteDescartado.query.filter(
            RrhhPendienteDescartado.fecha_fin >= ini_rango,
            RrhhPendienteDescartado.fecha_inicio <= fin_rango,
        )
        if emp_id:
            q_desc = q_desc.filter(RrhhPendienteDescartado.empleado_id == int(emp_id))
        descartados = set()
        for dc in q_desc.all():
            d1 = max(dc.fecha_inicio, ini_rango)
            d2 = min(dc.fecha_fin, fin_rango)
            cur = d1
            while cur <= d2:
                descartados.add((int(dc.empleado_id), dc.tipo, cur))
                cur += timedelta(days=1)

        # 2) Leer marcas de ausencia en todas las tablas de Asistencias
        por_emp_fecha = {}
        for clave_area, cfg in areas.items():
            M = cfg.get("modelo")
            if not M:
                continue
            try:
                q_m = db.session.query(
                    M.id_empleado, M.fec_asist, M.estado, M.justificacion
                ).filter(
                    M.fec_asist >= ini_rango,
                    M.fec_asist <= fin_rango,
                    M.id_empleado.isnot(None),
                )
                if emp_id:
                    q_m = q_m.filter(M.id_empleado == int(emp_id))
                for r_eid, r_fec, r_est, r_just in q_m.all():
                    if not r_eid or not r_fec or not r_est:
                        continue
                    cod = str(r_est).strip().upper()
                    if cod not in codigos_objetivo:
                        continue
                    eid_int = int(r_eid)
                    tipo_c = CODIGO_A_TIPO.get(cod)
                    if (eid_int, r_fec) in cubiertos or (eid_int, tipo_c, r_fec) in descartados:
                        continue
                    # Si por alguna razón ya tiene etiqueta de ausencia RRHH, omitir
                    if r_just and str(r_just).strip().startswith("["):
                        continue
                    por_emp_fecha[(eid_int, r_fec)] = (cod, cfg.get("nombre") or clave_area)
            except Exception as e_scan:
                log.warning("[RRHH_AUSENCIAS] Error escaneando pendientes en %s: %s", clave_area, e_scan)

        if not por_emp_fecha:
            return []

        # 3) Agrupar por (empleado, tipo) y unir días consecutivos (puenteando domingo)
        grupos = defaultdict(list)
        for (eid_int, fec), (cod, area_nom) in por_emp_fecha.items():
            tipo_k = CODIGO_A_TIPO.get(cod)
            if not tipo_k:
                continue
            grupos[(eid_int, tipo_k, cod)].append((fec, area_nom))

        pendientes = []
        emp_ids_cust = set()
        for (eid_int, tipo_k, cod), items in grupos.items():
            items.sort(key=lambda x: x[0])
            bloques = []
            for fec, area_nom in items:
                if not bloques:
                    bloques.append({"ini": fec, "fin": fec, "dias_marcados": 1, "area": area_nom})
                    continue
                ult = bloques[-1]
                gap = (fec - ult["fin"]).days
                es_puente_dom = (gap == 2 and (ult["fin"] + timedelta(days=1)).weekday() == 6)
                if gap <= 1 or es_puente_dom:
                    if fec > ult["fin"]:
                        ult["fin"] = fec
                    ult["dias_marcados"] += 1
                else:
                    bloques.append({"ini": fec, "fin": fec, "dias_marcados": 1, "area": area_nom})

            emp = emp_map.get(eid_int)
            info = TIPOS_AUSENCIA.get(tipo_k) or {}
            if info.get("custodia_equipo"):
                emp_ids_cust.add(eid_int)

            for b in bloques:
                if tipo_k == "VACACIONES":
                    b_fin, dias_cal = _ajustar_domingo_final_vac(b["ini"], b["fin"])
                else:
                    b_fin = b["fin"]
                    dias_cal = (b_fin - b["ini"]).days + 1
                pendientes.append({
                    "empleado_id": eid_int,
                    "colaborador": _nombre_empleado(emp) if emp else f"ID {eid_int}",
                    "dni": (emp.dni if emp else "") or "",
                    "area": (emp.area if emp else "") or b["area"],
                    "area_asistencia": b["area"],
                    "tipo": tipo_k,
                    "tipo_nombre": info.get("nombre", tipo_k),
                    "tipo_icono": info.get("icono", "fa-calendar"),
                    "tipo_color": info.get("color", "blue"),
                    "codigo_asistencia": cod,
                    "fecha_inicio": b["ini"].isoformat(),
                    "fecha_fin": b_fin.isoformat(),
                    "dias_totales": dias_cal,
                    "dias_marcados": b["dias_marcados"],
                    "custodia_equipo": bool(info.get("custodia_equipo")),
                    "equipos_activos": [],
                })

        # Anexar equipos activos para alertar si un pendiente de Vacaciones/Maternidad tiene celular
        if emp_ids_cust:
            eqs_local = eqs_by_emp if eqs_by_emp is not None else {}
            faltantes_eq = [x for x in emp_ids_cust if x not in eqs_local]
            if faltantes_eq:
                extra_eq = _equipos_de_empleados(faltantes_eq)
                for k_e, v_e in extra_eq.items():
                    eqs_local[k_e] = v_e
            for p in pendientes:
                if p["custodia_equipo"]:
                    eqs = [x["marca_modelo"] for x in eqs_local.get(p["empleado_id"], []) if x["estado_asignacion"] == "ACTIVA"]
                    p["equipos_activos"] = eqs

        pendientes.sort(key=lambda x: (x["fecha_inicio"], x["colaborador"]), reverse=True)
        return pendientes

    def _ausencia_dict(a, emp_map, docs_by_aus, eqs_by_emp, dm_anio_map=None):
        emp = emp_map.get(a.empleado_id)
        info = TIPOS_AUSENCIA.get(a.tipo) or {}
        docs = docs_by_aus.get(a.id, [])
        eqs = eqs_by_emp.get(a.empleado_id, [])
        est_vivo = _estado_automatico(a)
        tiene_activos = any(x["estado_asignacion"] == "ACTIVA" for x in eqs)
        tiene_en_vac = any(x["estado_asignacion"] == "EN_VACACIONES" for x in eqs)
        if info.get("custodia_equipo") and est_vivo != "ANULADA":
            if tiene_en_vac:
                cust_est = "EN_CUSTODIA"
            elif tiene_activos and est_vivo in ("PROGRAMADA", "EN_CURSO"):
                cust_est = "PENDIENTE"
            elif a.custodia_equipo_estado == "REENTREGADO":
                cust_est = "REENTREGADO"
            else:
                cust_est = "NO_APLICA" if not eqs else a.custodia_equipo_estado
        else:
            cust_est = "NO_APLICA"

        anio_ref = a.fecha_inicio.year if a.fecha_inicio else _hoy_lima().year
        dm_acum = dm_anio_map.get((a.empleado_id, anio_ref), 0) if dm_anio_map else 0
        return {
            "id": a.id,
            "codigo": a.codigo or f"AUS-{a.id:04d}",
            "empleado_id": a.empleado_id,
            "colaborador": _nombre_empleado(emp) if emp else f"ID {a.empleado_id}",
            "dni": (emp.dni if emp else "") or "",
            "area": (emp.area if emp else "") or "",
            "cargo": (emp.cargo if emp else "") or "",
            "tipo": a.tipo,
            "tipo_nombre": info.get("nombre", a.tipo),
            "tipo_icono": info.get("icono", "fa-calendar"),
            "tipo_color": info.get("color", "blue"),
            "codigo_asistencia": a.codigo_asistencia,
            "fecha_inicio": a.fecha_inicio.isoformat() if a.fecha_inicio else "",
            "fecha_fin": a.fecha_fin.isoformat() if a.fecha_fin else "",
            "dias_totales": a.dias_totales,
            "con_goce": bool(a.con_goce),
            "es_subsidio_essalud": bool(a.es_subsidio_essalud),
            "dm_dias_acumulados_anio": dm_acum if a.tipo == "DM" else None,
            "nro_documento_medico": a.nro_documento_medico or "",
            "entidad_emisora": a.entidad_emisora or "",
            "periodo_vacacional": _normalizar_periodo_label(getattr(a, "periodo_vacacional", None)),
            "motivo": a.motivo or "",
            "observaciones": a.observaciones or "",
            "estado": est_vivo,
            "sincronizado_planilla": bool(a.sincronizado_planilla),
            "dias_planilla_escritos": a.dias_planilla_escritos or 0,
            "requiere_doc": bool(info.get("requiere_doc")),
            "falta_sustento": bool(info.get("requiere_doc") and not docs and est_vivo != "ANULADA"),
            "custodia_equipo_estado": cust_est,
            "equipos_empleado": eqs,
            "documentos": docs,
            "docs_count": len(docs),
            "creado_por": a.creado_por or "",
            "creado_en": a.creado_en.strftime("%d/%m/%Y %H:%M") if a.creado_en else "",
        }

    # =========================================================================
    # RUTAS REST (/api/empleados/ausencias*)
    # =========================================================================
    @app.route("/api/empleados/ausencias/catalogo", methods=["GET"])
    def rrhh_ausencias_catalogo():
        _, err = _exigir("ver")
        if err:
            return err
        return jsonify({"tipos": TIPOS_AUSENCIA})

    @app.route("/api/empleados/ausencias", methods=["GET"])
    def rrhh_ausencias_listar():
        _, err = _exigir("ver")
        if err:
            return err
        tipo = (request.args.get("tipo") or "").strip().upper()
        estado_f = (request.args.get("estado") or "").strip().upper()
        anio = request.args.get("anio", type=int)
        emp_id = request.args.get("empleado_id", type=int)

        hoy = _hoy_lima()
        emps = Empleado.query.all()
        emp_map = {e.id_empleado: e for e in emps}

        q = RrhhAusencia.query.order_by(RrhhAusencia.fecha_inicio.desc(), RrhhAusencia.id.desc())
        if tipo:
            q = q.filter(RrhhAusencia.tipo == tipo)
        if emp_id:
            q = q.filter(RrhhAusencia.empleado_id == emp_id)
        if anio:
            q = q.filter(
                RrhhAusencia.fecha_fin >= date(anio, 1, 1),
                RrhhAusencia.fecha_inicio <= date(anio, 12, 31),
            )
        todas = q.all()

        # Acumulador DM anual para todos los empleados
        dm_anio_map = defaultdict(int)
        for r in RrhhAusencia.query.filter(RrhhAusencia.tipo == "DM", RrhhAusencia.estado != "ANULADA").all():
            y1 = r.fecha_inicio.year
            y2 = r.fecha_fin.year
            if y1 == y2 and r.dias_totales:
                dm_anio_map[(r.empleado_id, y1)] += int(r.dias_totales)
            else:
                for y in range(y1, y2 + 1):
                    d1 = max(r.fecha_inicio, date(y, 1, 1))
                    d2 = min(r.fecha_fin, date(y, 12, 31))
                    if d2 >= d1:
                        dm_anio_map[(r.empleado_id, y)] += (d2 - d1).days + 1

        aus_ids = [a.id for a in todas]
        docs_by_aus = defaultdict(list)
        if aus_ids:
            for d in RrhhAusenciaDoc.query.filter(RrhhAusenciaDoc.ausencia_id.in_(aus_ids)).order_by(RrhhAusenciaDoc.id.desc()).all():
                docs_by_aus[d.ausencia_id].append({
                    "id": d.id,
                    "tipo_documento": d.tipo_documento,
                    "nombre_original": d.nombre_original,
                    "mime_type": d.mime_type or "",
                    "descripcion": d.descripcion or "",
                    "subido_por": d.subido_por or "",
                    "creado_en": d.creado_en.strftime("%d/%m/%Y %H:%M") if d.creado_en else "",
                    "url": f"/api/empleados/ausencias/documentos/{d.id}/archivo",
                })

        emp_ids = list({a.empleado_id for a in todas})
        eqs_by_emp = _equipos_de_empleados(emp_ids)

        lista = []
        en_vac_hoy = 0
        en_dm_hoy = 0
        en_lic_hoy = 0
        sin_sustento = 0
        subsidio_essalud = 0
        alertas_custodia = []
        alertas_retorno = []
        alertas_essalud = []
        vistos_essalud = set()

        for a in todas:
            ad = _ausencia_dict(a, emp_map, docs_by_aus, eqs_by_emp, dm_anio_map)
            if estado_f and ad["estado"] != estado_f:
                continue
            lista.append(ad)

            if ad["estado"] == "EN_CURSO":
                if ad["tipo"] == "VACACIONES":
                    en_vac_hoy += 1
                elif ad["tipo"] == "DM":
                    en_dm_hoy += 1
                else:
                    en_lic_hoy += 1
            if ad["falta_sustento"]:
                sin_sustento += 1
            if ad["es_subsidio_essalud"] and ad["estado"] != "ANULADA":
                subsidio_essalud += 1
            if ad["tipo"] == "DM" and ad["estado"] != "ANULADA":
                an = a.fecha_inicio.year
                dm_tot = dm_anio_map.get((a.empleado_id, an), 0)
                if dm_tot > 20 and (a.empleado_id, an) not in vistos_essalud:
                    vistos_essalud.add((a.empleado_id, an))
                    alertas_essalud.append({
                        "empleado_id": a.empleado_id,
                        "colaborador": ad["colaborador"],
                        "dni": ad["dni"],
                        "area": ad["area"],
                        "anio": an,
                        "dias_dm_anio": dm_tot,
                        "dias_subsidio": dm_tot - 20,
                    })
            if ad["custodia_equipo_estado"] == "PENDIENTE" and ad["estado"] in ("PROGRAMADA", "EN_CURSO"):
                # Alertar si ya empezó o empieza en <= 5 días
                if a.fecha_inicio <= hoy + timedelta(days=5):
                    alertas_custodia.append({
                        "ausencia_id": a.id,
                        "codigo": ad["codigo"],
                        "empleado_id": a.empleado_id,
                        "colaborador": ad["colaborador"],
                        "area": ad["area"],
                        "fecha_inicio": ad["fecha_inicio"],
                        "fecha_fin": ad["fecha_fin"],
                        "equipos": [e["marca_modelo"] for e in ad["equipos_empleado"] if e["estado_asignacion"] == "ACTIVA"],
                    })
            if ad["custodia_equipo_estado"] == "EN_CUSTODIA" and a.fecha_fin <= hoy + timedelta(days=3):
                alertas_retorno.append({
                    "ausencia_id": a.id,
                    "codigo": ad["codigo"],
                    "empleado_id": a.empleado_id,
                    "colaborador": ad["colaborador"],
                    "fecha_fin": ad["fecha_fin"],
                    "equipos": [e["marca_modelo"] for e in ad["equipos_empleado"] if e["estado_asignacion"] == "EN_VACACIONES"],
                })

        pendientes_asist = _detectar_pendientes_asistencia(
            emp_map, anio=anio, emp_id=emp_id, tipo_filtro=tipo or None, eqs_by_emp=eqs_by_emp
        )

        return jsonify({
            "ausencias": lista,
            "fecha_corte_alertas": _get_fecha_corte_alertas().isoformat(),
            "kpis": {
                "total": len(lista),
                "en_vacaciones_hoy": en_vac_hoy,
                "en_dm_hoy": en_dm_hoy,
                "en_licencia_hoy": en_lic_hoy,
                "subsidio_essalud": len(alertas_essalud) or subsidio_essalud,
                "sin_sustento_pdf": sin_sustento,
                "pendientes_custodia": len(alertas_custodia),
                "pendientes_asistencia": len(pendientes_asist),
            },
            "alertas": {
                "custodia_pendiente": alertas_custodia[:10],
                "retornos_proximos": alertas_retorno[:10],
                "subsidio_essalud": alertas_essalud[:10],
                "pendientes_asistencia": pendientes_asist,
            },
            "tipos": TIPOS_AUSENCIA,
        })

    @app.route("/api/empleados/ausencias/por_empleado/<int:emp_id>", methods=["GET"])
    def rrhh_ausencias_por_empleado(emp_id):
        _, err = _exigir("ver")
        if err:
            return err
        emp = Empleado.query.get(emp_id)
        if not emp:
            return jsonify({"error": "Empleado no encontrado"}), 404

        ausencias = RrhhAusencia.query.filter_by(empleado_id=emp_id).order_by(
            RrhhAusencia.fecha_inicio.desc(), RrhhAusencia.id.desc()
        ).all()
        aus_ids = [a.id for a in ausencias]
        docs_by_aus = defaultdict(list)
        if aus_ids:
            for d in RrhhAusenciaDoc.query.filter(RrhhAusenciaDoc.ausencia_id.in_(aus_ids)).order_by(RrhhAusenciaDoc.id.desc()).all():
                docs_by_aus[d.ausencia_id].append({
                    "id": d.id,
                    "tipo_documento": d.tipo_documento,
                    "nombre_original": d.nombre_original,
                    "mime_type": d.mime_type or "",
                    "descripcion": d.descripcion or "",
                    "url": f"/api/empleados/ausencias/documentos/{d.id}/archivo",
                })

        anio_act = _hoy_lima().year
        dm_anio = _dias_dm_en_anio(emp_id, anio_act)
        dm_map = {(emp_id, anio_act): dm_anio}
        eqs_map = _equipos_de_empleados([emp_id])
        saldo_vac = _saldo_vacaciones_emp(emp, ausencias)
        pend_emp = _detectar_pendientes_asistencia(
            {emp_id: emp}, anio=anio_act, emp_id=emp_id, eqs_by_emp=eqs_map
        )

        return jsonify({
            "empleado": {
                "id_empleado": emp.id_empleado,
                "colaborador": _nombre_empleado(emp),
                "dni": emp.dni or "",
                "area": emp.area or "",
                "cargo": emp.cargo or "",
                "regimen_laboral": emp.regimen_laboral or "",
                "fecha_ingreso": emp.fecha_ingreso.isoformat() if emp.fecha_ingreso else "",
            },
            "vacaciones": saldo_vac,
            "dm_anio": {
                "anio": anio_act,
                "dias_acumulados": dm_anio,
                "dias_empleador": min(20, dm_anio),
                "dias_subsidio_essalud": max(0, dm_anio - 20),
                "supera_tope_20": dm_anio > 20,
            },
            "equipos_activos": eqs_map.get(emp_id, []),
            "pendientes_asistencia": pend_emp,
            "ausencias": [_ausencia_dict(a, {emp_id: emp}, docs_by_aus, eqs_map, dm_map) for a in ausencias],
        })

    def _extraer_archivos_request():
        """Acepta uno o múltiples archivos en campos 'archivos' y/o 'archivo'."""
        lista = []
        vistos = set()
        for campo in ("archivos", "archivo"):
            for f in request.files.getlist(campo):
                if f and f.filename and id(f) not in vistos:
                    vistos.add(id(f))
                    lista.append(f)
        return lista

    def _guardar_archivos_adjuntos(aus, emp_id, archivos, tipo_documento, descripcion, actor):
        """Valida y guarda múltiples sustentos físicos. Devuelve (docs_guardados, error_msg)."""
        guardados = []
        rutas_creadas = []
        for archivo in archivos:
            ext = os.path.splitext(archivo.filename)[1].lower()
            if ext not in EXTS_PERMITIDAS:
                for p in rutas_creadas:
                    try:
                        os.remove(p)
                    except Exception:
                        pass
                return [], f"Formato no permitido ({archivo.filename}). Permitidos: PDF, PNG, JPG, WEBP, GIF, BMP, DOC/DOCX, XLS/XLSX."
            raw = archivo.read()
            if len(raw) > MAX_DOC_BYTES:
                for p in rutas_creadas:
                    try:
                        os.remove(p)
                    except Exception:
                        pass
                return [], f"El archivo '{archivo.filename}' supera el límite de 15 MB."
            if not _validar_magic_bytes(raw, ext):
                for p in rutas_creadas:
                    try:
                        os.remove(p)
                    except Exception:
                        pass
                return [], f"El archivo '{archivo.filename}' no corresponde a su formato real."
            nombre_seg = f"{_hoy_lima().strftime('%Y%m%d')}_{uuid.uuid4().hex[:12]}{ext}"
            ruta_abs = os.path.join(docs_dir, nombre_seg)
            with open(ruta_abs, "wb") as fp:
                fp.write(raw)
            rutas_creadas.append(ruta_abs)
            doc = RrhhAusenciaDoc(
                ausencia_id=aus.id,
                empleado_id=emp_id,
                tipo_documento=(tipo_documento or "SUSTENTO_FISICO").strip().upper()[:60],
                nombre_original=archivo.filename[:250],
                ruta_relativa=nombre_seg,
                mime_type=MIME_POR_EXT.get(ext) or archivo.mimetype or "application/octet-stream",
                tamano_bytes=len(raw),
                descripcion=_norm_txt(descripcion)[:250] or None,
                subido_por=actor,
            )
            db.session.add(doc)
            guardados.append(doc)
        return guardados, None

    @app.route("/api/empleados/ausencias", methods=["POST"])
    def rrhh_ausencias_crear():
        u, err = _exigir("gestionar")
        if err:
            return err

        # Soporta multipart/form-data (con múltiples archivos adjuntos) o JSON
        is_multi = (request.content_type or "").startswith("multipart/form-data")
        data = request.form if is_multi else (request.get_json(silent=True) or {})
        def _bool(k, default=False):
            v = data.get(k)
            if v is None:
                return default
            if isinstance(v, bool):
                return v
            return str(v).strip().lower() in ("1", "true", "si", "yes", "on")

        emp_id = data.get("empleado_id")
        if not emp_id:
            return jsonify({"error": "Seleccione un colaborador"}), 400
        emp = Empleado.query.get(int(emp_id))
        if not emp:
            return jsonify({"error": "Empleado no encontrado"}), 404

        tipo = (data.get("tipo") or "VACACIONES").strip().upper()
        if tipo not in TIPOS_AUSENCIA:
            return jsonify({"error": "Tipo de ausencia/licencia no válido"}), 400
        info = TIPOS_AUSENCIA[tipo]

        f_ini = _parse_date(data.get("fecha_inicio"))
        f_fin = _parse_date(data.get("fecha_fin")) or f_ini
        if not f_ini or not f_fin:
            return jsonify({"error": "Indique la fecha de inicio y fecha de fin"}), 400
        if f_fin < f_ini:
            return jsonify({"error": "La fecha de fin no puede ser anterior a la fecha de inicio"}), 400

        # Duración manual ingresada por el usuario (obligatoria)
        dias_raw = data.get("dias_totales")
        if dias_raw is None or str(dias_raw).strip() == "":
            return jsonify({"error": "Complete el campo obligatorio: Duración (días)"}), 400
        try:
            dias = int(str(dias_raw).strip())
        except (ValueError, TypeError):
            return jsonify({"error": "La duración en días debe ser un número entero válido"}), 400
        if dias < 1 or dias > 366:
            return jsonify({"error": "La duración en días debe estar entre 1 y 366"}), 400

        # Validar campos obligatorios específicos según el tipo seleccionado
        faltantes = _validar_requeridos_tipo(tipo, data)
        if faltantes:
            return jsonify({
                "error": "Complete los campos obligatorios: " + ", ".join(faltantes)
            }), 400

        # Evitar solapamiento con otra ausencia vigente (excepto LACTANCIA que convive con jornada normal)
        if tipo != "LACTANCIA":
            solapa = RrhhAusencia.query.filter(
                RrhhAusencia.empleado_id == emp.id_empleado,
                RrhhAusencia.estado != "ANULADA",
                RrhhAusencia.tipo != "LACTANCIA",
                RrhhAusencia.fecha_inicio <= f_fin,
                RrhhAusencia.fecha_fin >= f_ini,
            ).first()
            if solapa:
                return jsonify({
                    "error": f"Ya existe un registro activo ({solapa.codigo} · {TIPOS_AUSENCIA.get(solapa.tipo, {}).get('nombre', solapa.tipo)}) del {solapa.fecha_inicio.strftime('%d/%m/%Y')} al {solapa.fecha_fin.strftime('%d/%m/%Y')} que se cruza con estas fechas."
                }), 409

        es_subsidio = (tipo == "MATERNIDAD")
        if tipo == "DM":
            prev_dm = _dias_dm_en_anio(emp.id_empleado, f_ini.year)
            if prev_dm + dias > 20:
                es_subsidio = True

        cod = _siguiente_codigo(tipo)
        actor = _nombre_usuario(u)
        actor_id = getattr(u, "id_usuario", None)
        aus = RrhhAusencia(
            codigo=cod,
            empleado_id=emp.id_empleado,
            tipo=tipo,
            codigo_asistencia=info["codigo_asistencia"],
            fecha_inicio=f_ini,
            fecha_fin=f_fin,
            dias_totales=dias,
            con_goce=_bool("con_goce", info["con_goce"]),
            es_subsidio_essalud=es_subsidio,
            nro_documento_medico=_norm_txt(data.get("nro_documento_medico"))[:120] or None,
            entidad_emisora=_norm_txt(data.get("entidad_emisora"))[:160] or None,
            periodo_vacacional=(_normalizar_periodo_label(data.get("periodo_vacacional")) or None) if tipo == "VACACIONES" else None,
            motivo=_norm_txt(data.get("motivo"))[:255] or None,
            observaciones=_norm_txt(data.get("observaciones")) or None,
            estado="PROGRAMADA",
            creado_por=actor,
        )
        aus.estado = _estado_automatico(aus)
        db.session.add(aus)
        db.session.flush()

        # 1. Sincronizar con Planilla Diaria de Asistencias + Control de Asistencia
        dias_planilla = 0
        area_planilla = ""
        if _bool("aplicar_planilla", True) and tipo != "LACTANCIA":
            dias_planilla, area_planilla = _sincronizar_planilla(
                aus, emp,
                incluir_domingos=_bool("incluir_domingos", False),
                actor_id=actor_id,
            )

        # 2. Integración con Equipos Móviles (Custodia por Vacaciones / Maternidad)
        equipos_custodiados = 0
        if info.get("custodia_equipo") and _bool("custodiar_equipo", False):
            equipos_custodiados = _aplicar_custodia_equipos(
                emp.id_empleado, "custodiar", f_ini, f_fin, actor=actor,
                desvincular_app=_bool("desvincular_app", True),
            )
            if equipos_custodiados > 0:
                aus.custodia_equipo_estado = "EN_CUSTODIA"

        # 3. Adjuntar múltiples sustentos físicos si vinieron en el mismo envío
        docs_subidos = 0
        if is_multi:
            archivos = _extraer_archivos_request()
            if archivos:
                guardados, err_arch = _guardar_archivos_adjuntos(
                    aus, emp.id_empleado, archivos,
                    tipo_documento=(data.get("tipo_documento") or info.get("sustento", "SUSTENTO_FISICO")[:55]),
                    descripcion=(data.get("doc_descripcion") or info["nombre"]),
                    actor=actor,
                )
                if err_arch:
                    db.session.rollback()
                    return jsonify({"error": err_arch}), 400
                docs_subidos = len(guardados)

        db.session.commit()
        return jsonify({
            "ok": True,
            "id": aus.id,
            "codigo": aus.codigo,
            "dias_totales": aus.dias_totales,
            "dias_planilla_escritos": dias_planilla,
            "area_planilla": area_planilla,
            "equipos_custodiados": equipos_custodiados,
            "es_subsidio_essalud": bool(aus.es_subsidio_essalud),
            "docs_subidos": docs_subidos,
            "doc_subido": docs_subidos > 0,
        }), 201

    @app.route("/api/empleados/ausencias/<int:aus_id>", methods=["PUT"])
    def rrhh_ausencias_editar(aus_id):
        u, err = _exigir("gestionar")
        if err:
            return err
        aus = RrhhAusencia.query.get(aus_id)
        if not aus:
            return jsonify({"error": "Registro no encontrado"}), 404
        data = request.get_json(silent=True) or {}

        emp = Empleado.query.get(aus.empleado_id)
        fechas_cambiaron = False
        if "fecha_inicio" in data:
            fi = _parse_date(data["fecha_inicio"])
            if fi and fi != aus.fecha_inicio:
                aus.fecha_inicio = fi
                fechas_cambiaron = True
        if "fecha_fin" in data:
            ff = _parse_date(data["fecha_fin"])
            if ff and ff != aus.fecha_fin:
                aus.fecha_fin = ff
                fechas_cambiaron = True
        if aus.fecha_fin < aus.fecha_inicio:
            return jsonify({"error": "La fecha de fin no puede ser menor a la de inicio"}), 400

        if "dias_totales" in data and data["dias_totales"] is not None and str(data["dias_totales"]).strip() != "":
            try:
                dias_m = int(str(data["dias_totales"]).strip())
            except (ValueError, TypeError):
                return jsonify({"error": "La duración en días debe ser un número entero válido"}), 400
            if dias_m < 1 or dias_m > 366:
                return jsonify({"error": "La duración en días debe estar entre 1 y 366"}), 400
            aus.dias_totales = dias_m
        elif fechas_cambiaron:
            aus.dias_totales = (aus.fecha_fin - aus.fecha_inicio).days + 1

        if "nro_documento_medico" in data:
            aus.nro_documento_medico = _norm_txt(data["nro_documento_medico"])[:120] or None
        if "entidad_emisora" in data:
            aus.entidad_emisora = _norm_txt(data["entidad_emisora"])[:160] or None
        if "periodo_vacacional" in data and aus.tipo == "VACACIONES":
            aus.periodo_vacacional = _normalizar_periodo_label(data["periodo_vacacional"]) or None
        if "motivo" in data:
            aus.motivo = _norm_txt(data["motivo"])[:255] or None
        if "observaciones" in data:
            aus.observaciones = _norm_txt(data["observaciones"]) or None
        if "con_goce" in data:
            aus.con_goce = bool(data["con_goce"])

        # Si se editan campos (no solo resincronizar), validar requeridos del tipo
        solo_sync = (set(data.keys()) <= {"resincronizar_planilla", "incluir_domingos"})
        if not solo_sync:
            faltantes = _validar_requeridos_tipo(aus.tipo, {
                "nro_documento_medico": aus.nro_documento_medico,
                "entidad_emisora": aus.entidad_emisora,
                "motivo": aus.motivo,
            })
            if faltantes:
                return jsonify({
                    "error": "Complete los campos obligatorios: " + ", ".join(faltantes)
                }), 400

        if aus.tipo == "DM":
            prev_dm = _dias_dm_en_anio(aus.empleado_id, aus.fecha_inicio.year, excluir_id=aus.id)
            aus.es_subsidio_essalud = (prev_dm + aus.dias_totales > 20)

        if aus.estado != "ANULADA":
            aus.estado = _estado_automatico(aus)

        dias_pl = aus.dias_planilla_escritos or 0
        area_pl = ""
        if bool(data.get("resincronizar_planilla")) or (fechas_cambiaron and aus.sincronizado_planilla):
            _limpiar_planilla(aus, emp)
            dias_pl, area_pl = _sincronizar_planilla(
                aus, emp,
                incluir_domingos=bool(data.get("incluir_domingos", False)),
                actor_id=getattr(u, "id_usuario", None),
            )

        aus.actualizado_en = _ahora_lima()
        db.session.commit()
        return jsonify({"ok": True, "dias_planilla_escritos": dias_pl, "area_planilla": area_pl})

    @app.route("/api/empleados/ausencias/<int:aus_id>/anular", methods=["POST"])
    def rrhh_ausencias_anular(aus_id):
        _, err = _exigir("gestionar")
        if err:
            return err
        aus = RrhhAusencia.query.get(aus_id)
        if not aus:
            return jsonify({"error": "Registro no encontrado"}), 404
        emp = Empleado.query.get(aus.empleado_id)
        limpiados = _limpiar_planilla(aus, emp)
        aus.estado = "ANULADA"
        aus.actualizado_en = _ahora_lima()
        db.session.commit()
        return jsonify({"ok": True, "dias_planilla_limpiados": limpiados})

    @app.route("/api/empleados/ausencias/<int:aus_id>/custodia_equipo", methods=["POST"])
    def rrhh_ausencias_custodia_equipo(aus_id):
        u, err = _exigir("gestionar")
        if err:
            return err
        aus = RrhhAusencia.query.get(aus_id)
        if not aus:
            return jsonify({"error": "Registro no encontrado"}), 404
        data = request.get_json(silent=True) or {}
        accion = (data.get("accion") or "custodiar").strip().lower()
        if accion not in ("custodiar", "reentregar"):
            return jsonify({"error": "Acción no válida"}), 400
        n = _aplicar_custodia_equipos(
            aus.empleado_id, accion, aus.fecha_inicio, aus.fecha_fin,
            actor=_nombre_usuario(u), desvincular_app=bool(data.get("desvincular_app", True)),
        )
        if n > 0:
            aus.custodia_equipo_estado = "EN_CUSTODIA" if accion == "custodiar" else "REENTREGADO"
            aus.actualizado_en = _ahora_lima()
        db.session.commit()
        return jsonify({"ok": True, "equipos_afectados": n, "custodia_equipo_estado": aus.custodia_equipo_estado})

    @app.route("/api/empleados/ausencias/<int:aus_id>/documentos", methods=["POST"])
    def rrhh_ausencias_subir_doc(aus_id):
        u, err = _exigir("gestionar")
        if err:
            return err
        aus = RrhhAusencia.query.get(aus_id)
        if not aus:
            return jsonify({"error": "Registro no encontrado"}), 404
        archivos = _extraer_archivos_request()
        if not archivos:
            return jsonify({"error": "Seleccione uno o más archivos (PDF, PNG, JPG, Word, Excel)"}), 400

        guardados, err_arch = _guardar_archivos_adjuntos(
            aus, aus.empleado_id, archivos,
            tipo_documento=(request.form.get("tipo_documento") or "SUSTENTO_FISICO"),
            descripcion=(request.form.get("descripcion") or ""),
            actor=_nombre_usuario(u),
        )
        if err_arch:
            db.session.rollback()
            return jsonify({"error": err_arch}), 400

        db.session.commit()
        return jsonify({
            "ok": True,
            "total_subidos": len(guardados),
            "documentos": [{
                "id": d.id,
                "nombre_original": d.nombre_original,
                "url": f"/api/empleados/ausencias/documentos/{d.id}/archivo",
            } for d in guardados],
        }), 201

    @app.route("/api/empleados/ausencias/documentos/<int:doc_id>/archivo", methods=["GET"])
    def rrhh_ausencias_ver_doc(doc_id):
        _, err = _exigir("ver")
        if err:
            return err
        doc = RrhhAusenciaDoc.query.get(doc_id)
        if not doc:
            return jsonify({"error": "Documento no encontrado"}), 404
        ruta_abs = os.path.abspath(os.path.join(docs_dir, os.path.basename(doc.ruta_relativa)))
        if not ruta_abs.startswith(os.path.abspath(docs_dir)) or not os.path.isfile(ruta_abs):
            return jsonify({"error": "Archivo no disponible en servidor"}), 404
        return send_file(ruta_abs, mimetype=doc.mime_type or "application/octet-stream", download_name=doc.nombre_original)

    @app.route("/api/empleados/ausencias/documentos/<int:doc_id>", methods=["DELETE"])
    def rrhh_ausencias_eliminar_doc(doc_id):
        _, err = _exigir("gestionar")
        if err:
            return err
        doc = RrhhAusenciaDoc.query.get(doc_id)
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
    # SECCIÓN DEDICADA: CONTROL DE VACACIONES (KARDEX D.L. 713 + HISTÓRICO V)
    # =========================================================================
    @app.route("/api/empleados/ausencias/vacaciones", methods=["GET"])
    def rrhh_vacaciones_dashboard():
        _, err = _exigir("ver")
        if err:
            return err
        incluir_cesados = (request.args.get("incluir_cesados") or "0").strip() in ("1", "true", "si")
        q_emp = Empleado.query
        if not incluir_cesados:
            q_emp = q_emp.filter(
                db.or_(Empleado.estado.is_(None), Empleado.estado != "CESADO")
            )
        emps = q_emp.order_by(Empleado.expr_nombre_completo().asc()).all()
        emp_ids = [e.id_empleado for e in emps]

        # Batch: todas las vacaciones RRHH, todas las marcas 'V' en Asistencias, ajustes y equipos
        aus_by_emp = defaultdict(list)
        if emp_ids:
            for a in RrhhAusencia.query.filter(
                RrhhAusencia.empleado_id.in_(emp_ids),
                RrhhAusencia.tipo == "VACACIONES",
                RrhhAusencia.estado != "ANULADA",
            ).order_by(RrhhAusencia.fecha_inicio.desc()).all():
                aus_by_emp[a.empleado_id].append(a)

        aj_by_emp = defaultdict(list)
        if emp_ids:
            for aj in RrhhVacacionAjuste.query.filter(
                RrhhVacacionAjuste.empleado_id.in_(emp_ids)
            ).order_by(RrhhVacacionAjuste.id.desc()).all():
                aj_by_emp[aj.empleado_id].append(aj)

        v_asist_map = _fechas_v_asistencias(emp_ids)
        eqs_map = _equipos_de_empleados(emp_ids)

        filas = []
        k_en_vac = 0
        k_vencidas = 0
        k_por_vencer = 0
        k_sin_tomar = 0
        k_con_pend = 0
        k_dias_pend_tot = 0.0
        areas_set = set()

        for e in emps:
            kdx = _construir_kardex_vacaciones(
                e,
                aus_by_emp.get(e.id_empleado, []),
                fechas_v_emp=v_asist_map.get(e.id_empleado, {}),
                ajustes_emp=aj_by_emp.get(e.id_empleado, []),
            )
            eqs_e = eqs_map.get(e.id_empleado, [])
            eq_act = [x["marca_modelo"] for x in eqs_e if x["estado_asignacion"] == "ACTIVA"]
            eq_cust = [x["marca_modelo"] for x in eqs_e if x["estado_asignacion"] == "EN_VACACIONES"]
            if e.area:
                areas_set.add(e.area.strip())

            est_v = kdx["estado_vac"]
            if kdx["en_vacaciones_hoy"]:
                k_en_vac += 1
            if kdx["tiene_vencidas"]:
                k_vencidas += 1
            elif kdx["tiene_por_vencer"]:
                k_por_vencer += 1
            if est_v == "SIN_TOMAR":
                k_sin_tomar += 1
            if kdx["pendientes_cumplidos"] > 0:
                k_con_pend += 1
                k_dias_pend_tot = round(k_dias_pend_tot + kdx["pendientes_cumplidos"], 1)

            ult_vac = kdx["historial"][0] if kdx["historial"] else None
            filas.append({
                "id_empleado": e.id_empleado,
                "colaborador": _nombre_empleado(e) or (e.nombres or f"ID {e.id_empleado}"),
                "dni": e.dni or "",
                "area": (e.area or "").strip(),
                "cargo": (e.cargo or "").strip(),
                "estado_empleado": (e.estado or "ACTIVO").upper(),
                "regimen_laboral": e.regimen_laboral or "GENERAL",
                "regimen_dias_anio": kdx["regimen_dias_anio"],
                "fecha_ingreso": kdx["fecha_ingreso"],
                "anios_servicio": kdx["anios_servicio"],
                "ganados": kdx["ganados"],
                "ganados_cumplidos": kdx["ganados_cumplidos"],
                "ganados_truncos": kdx["ganados_truncos"],
                "gozados": kdx["gozados"],
                "gozados_rrhh": kdx["gozados_rrhh"],
                "gozados_asistencia": kdx["gozados_asistencia"],
                "ajustes_consumidos": kdx["ajustes_consumidos"],
                "programados": kdx["programados"],
                "pendientes_cumplidos": kdx["pendientes_cumplidos"],
                "disponibles": kdx["disponibles"],
                "estado_vac": est_v,
                "en_vacaciones_hoy": kdx["en_vacaciones_hoy"],
                "tiene_vencidas": kdx["tiene_vencidas"],
                "tiene_por_vencer": kdx["tiene_por_vencer"],
                "periodos_cumplidos": kdx["periodos_cumplidos"],
                "periodos": kdx["periodos"],
                "bloques_count": len(kdx["historial"]),
                "ultima_vacacion": {
                    "fecha_inicio": ult_vac["fecha_inicio"],
                    "fecha_fin": ult_vac["fecha_fin"],
                    "dias": ult_vac["dias"],
                    "origen": ult_vac["origen"],
                } if ult_vac else None,
                "equipos_activos": eq_act,
                "equipos_en_custodia": eq_cust,
            })

        # Priorizar arriba: En vacaciones hoy -> Vencidas -> Por vencer -> Sin tomar -> Pendientes -> Al día
        prioridad = {
            "EN_VACACIONES": 0, "VENCIDAS": 1, "POR_VENCER": 2,
            "SIN_TOMAR": 3, "PENDIENTE": 4, "AL_DIA": 5, "SIN_FECHA_INGRESO": 6,
        }
        filas.sort(key=lambda x: (prioridad.get(x["estado_vac"], 9), -x["pendientes_cumplidos"], x["colaborador"]))

        return jsonify({
            "empleados": filas,
            "areas": sorted(areas_set),
            "kpis": {
                "total_empleados": len(filas),
                "en_vacaciones_hoy": k_en_vac,
                "vencidas": k_vencidas,
                "por_vencer": k_por_vencer,
                "en_riesgo": k_vencidas + k_por_vencer,
                "sin_tomar": k_sin_tomar,
                "con_saldo_pendiente": k_con_pend,
                "dias_pendientes_totales": k_dias_pend_tot,
            },
        })

    @app.route("/api/empleados/ausencias/vacaciones/<int:emp_id>/historico", methods=["GET"])
    def rrhh_vacaciones_historico_emp(emp_id):
        _, err = _exigir("ver")
        if err:
            return err
        emp = Empleado.query.get(emp_id)
        if not emp:
            return jsonify({"error": "Empleado no encontrado"}), 404

        aus_emp = RrhhAusencia.query.filter_by(empleado_id=emp_id, tipo="VACACIONES").filter(
            RrhhAusencia.estado != "ANULADA"
        ).order_by(RrhhAusencia.fecha_inicio.desc()).all()
        aus_ids = [a.id for a in aus_emp]
        docs_by_aus = defaultdict(list)
        if aus_ids:
            for d in RrhhAusenciaDoc.query.filter(RrhhAusenciaDoc.ausencia_id.in_(aus_ids)).order_by(RrhhAusenciaDoc.id.desc()).all():
                docs_by_aus[d.ausencia_id].append({
                    "id": d.id,
                    "nombre_original": d.nombre_original,
                    "mime_type": d.mime_type or "",
                    "url": f"/api/empleados/ausencias/documentos/{d.id}/archivo",
                })
        aj_emp = RrhhVacacionAjuste.query.filter_by(empleado_id=emp_id).order_by(RrhhVacacionAjuste.id.desc()).all()
        v_map = _fechas_v_asistencias([emp_id]).get(emp_id, {})
        eqs = _equipos_de_empleados([emp_id]).get(emp_id, [])
        kdx = _construir_kardex_vacaciones(emp, aus_emp, fechas_v_emp=v_map, ajustes_emp=aj_emp, docs_by_aus=docs_by_aus)

        return jsonify({
            "empleado": {
                "id_empleado": emp.id_empleado,
                "colaborador": _nombre_empleado(emp) or (emp.nombres or ""),
                "dni": emp.dni or "",
                "area": emp.area or "",
                "cargo": emp.cargo or "",
                "regimen_laboral": emp.regimen_laboral or "GENERAL",
                "fecha_ingreso": emp.fecha_ingreso.isoformat() if emp.fecha_ingreso else "",
            },
            "kardex": kdx,
            "equipos": eqs,
        })

    @app.route("/api/empleados/ausencias/vacaciones/<int:emp_id>/ajuste", methods=["POST"])
    def rrhh_vacaciones_crear_ajuste(emp_id):
        u, err = _exigir("gestionar")
        if err:
            return err
        emp = Empleado.query.get(emp_id)
        if not emp:
            return jsonify({"error": "Empleado no encontrado"}), 404
        data = request.get_json(silent=True) or {}
        tipo_aj = (data.get("tipo_ajuste") or "GOZADO_PREVIO").strip().upper()
        if tipo_aj not in ("GOZADO_PREVIO", "COMPRA_VENTA", "BONIFICACION"):
            return jsonify({"error": "Tipo de ajuste no válido"}), 400
        try:
            dias_mag = float(data.get("dias") or 0)
        except (ValueError, TypeError):
            return jsonify({"error": "Ingrese una cantidad de días válida"}), 400
        if dias_mag <= 0 or dias_mag > 180:
            return jsonify({"error": "Los días deben ser mayores a 0 y menores o iguales a 180"}), 400
        motivo = _norm_txt(data.get("motivo"))[:250]
        if not motivo:
            return jsonify({"error": "Indique el motivo del ajuste"}), 400

        # BONIFICACION suma días a favor (consumidos negativos); GOZADO_PREVIO/COMPRA_VENTA descuenta saldo (+)
        dias_cons = -dias_mag if tipo_aj == "BONIFICACION" else dias_mag
        aj = RrhhVacacionAjuste(
            empleado_id=emp_id,
            tipo_ajuste=tipo_aj,
            dias_consumidos=round(dias_cons, 1),
            periodo_label=_normalizar_periodo_label(data.get("periodo_label")) or None,
            fecha_referencia=_parse_date(data.get("fecha_referencia")) or _hoy_lima(),
            motivo=motivo,
            creado_por=_nombre_usuario(u),
        )
        db.session.add(aj)
        db.session.commit()
        return jsonify({"ok": True, "id": aj.id}), 201

    @app.route("/api/empleados/ausencias/vacaciones/ajuste/<int:ajuste_id>", methods=["DELETE"])
    def rrhh_vacaciones_eliminar_ajuste(ajuste_id):
        _, err = _exigir("gestionar")
        if err:
            return err
        aj = RrhhVacacionAjuste.query.get(ajuste_id)
        if not aj:
            return jsonify({"error": "Ajuste no encontrado"}), 404
        db.session.delete(aj)
        db.session.commit()
        return jsonify({"ok": True})

    # =========================================================================
    # CONFIGURACIÓN DE FECHA DE CORTE Y CIERRE DE PENDIENTES HISTÓRICOS
    # =========================================================================
    @app.route("/api/empleados/ausencias/config", methods=["GET", "POST"])
    def rrhh_ausencias_config():
        if request.method == "GET":
            _, err = _exigir("ver")
            if err:
                return err
            return jsonify({
                "fecha_corte_alertas": _get_fecha_corte_alertas().isoformat(),
            })
        u, err = _exigir("gestionar")
        if err:
            return err
        data = request.get_json(silent=True) or {}
        d_corte = _parse_date(data.get("fecha_corte_alertas"))
        if not d_corte:
            return jsonify({"error": "Indique una fecha de corte válida"}), 400
        row = RrhhAusenciaConfig.query.get("fecha_corte_alertas")
        if not row:
            row = RrhhAusenciaConfig(clave="fecha_corte_alertas")
            db.session.add(row)
        row.valor = d_corte.isoformat()
        row.actualizado_por = _nombre_usuario(u)
        row.actualizado_en = _ahora_lima()
        db.session.commit()
        return jsonify({"ok": True, "fecha_corte_alertas": d_corte.isoformat()})

    @app.route("/api/empleados/ausencias/pendientes/descartar", methods=["POST"])
    def rrhh_ausencias_descartar_pendiente():
        u, err = _exigir("gestionar")
        if err:
            return err
        data = request.get_json(silent=True) or {}
        emp_id = data.get("empleado_id")
        tipo = (data.get("tipo") or "").strip().upper()
        f_ini = _parse_date(data.get("fecha_inicio"))
        f_fin = _parse_date(data.get("fecha_fin")) or f_ini
        if not emp_id or not tipo or not f_ini or not f_fin:
            return jsonify({"error": "Faltan datos del aviso pendiente"}), 400
        dc = RrhhPendienteDescartado(
            empleado_id=int(emp_id),
            tipo=tipo,
            fecha_inicio=f_ini,
            fecha_fin=f_fin,
            motivo=_norm_txt(data.get("motivo"))[:240] or "Gestionado manualmente fuera del sistema",
            descartado_por=_nombre_usuario(u),
        )
        db.session.add(dc)
        db.session.commit()
        return jsonify({"ok": True, "id": dc.id}), 201

    return {
        "RrhhAusencia": RrhhAusencia,
        "RrhhAusenciaDoc": RrhhAusenciaDoc,
        "RrhhAusenciaConfig": RrhhAusenciaConfig,
        "RrhhPendienteDescartado": RrhhPendienteDescartado,
        "RrhhVacacionAjuste": RrhhVacacionAjuste,
    }
