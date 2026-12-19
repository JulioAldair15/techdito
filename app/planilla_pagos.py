"""
MÓDULO DE PLANILLA DE PAGOS Y LIQUIDACIÓN DE VACACIONES (PERÚ — CONSORCIO ECMAN - RADIAN)
========================================================================================
Centraliza el cálculo mensual de remuneraciones (ciclo 26 -> 25), liquidación de vacaciones
con promedios de remuneraciones variables de los últimos 6 meses (Domingos/Feriados y
Horas Extras), descuentos por cuotas de Equipos Móviles, aportes AFP/ONP, Renta 5ta
Categoría, EsSalud 9% (con mínimo legal 9% RMV), exportación Excel Contable, Archivo de
Pagos Bancarios y Boleta de Pago estilo PLAME.
"""

from datetime import date, datetime, timedelta
from io import BytesIO
import calendar
import json
import logging
import os
import threading
import traceback

from flask import jsonify, request, send_file, session
from sqlalchemy import text

log = logging.getLogger(__name__)

MESES_ES = (
    "Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio",
    "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre",
)

CFG_DEFAULTS = {
    "razon_social": "CONSORCIO ECMAN - RADIAN",
    "nombre_comercial": "",
    "ruc": "20613269381",
    "direccion_fiscal": "JR NICARAGUA N°208",
    "ciudad": "Trujillo",
    "telefono_empresa": "",
    "correo_empresa": "",
    "regimen_laboral": "GENERAL",           # GENERAL (30d vac) | MYPE_PEQUENA (15d vac) | MYPE_MICRO (15d vac)
    "firmante_nombre": "",
    "firmante_cargo": "",
    "firmante_dni": "",
    "logo_empresa_ruta": "",
    "firma_empleador_ruta": "",
    "rmv": 1130.00,
    "uit": 5500.00,
    "essalud_pct": 9.00,
    "onp_pct": 13.00,
    "afp_fondo_pct": 10.00,
    "afp_seguro_pct": 1.37,
    "afp_tope_seguro": 13391.47,
    "afp_integra_flujo": 1.55,
    "afp_prima_flujo": 1.60,
    "afp_profuturo_flujo": 1.69,
    "afp_habitat_flujo": 1.47,
    "edad_exon_seguro": 65,
    "vac_regularidad_min_meses": 1,         # 1 = práctica actual RRHH (cualquier mes); 3 = estricto D.S. 001-97-TR Art. 16
    "feriado_factor": 3.00,                 # 3.0 = Feriado Trabajado (FT) pago triple (RRHH hoja DOMINGOS C4=3)
    "domingo_factor": 2.00,                 # 2.0 = Domingo Trabajado (DT) pago doble (RRHH hoja DOMINGOS C5=2)
    "he_25_factor": 1.25,
    "he_35_factor": 1.35,
    "descontar_cta_vacaciones_en_neto": 0,  # 0 = Neto muestra el total del mes (igual RRHH); 1 = Descuenta adelanto AO
    "incluir_movilidad_en_neto": 0,         # 0 = Pasajes/Viáticos informativos separados (igual RRHH); 1 = Suma al neto
    # Integración con Control de Asistencia (0 = Marcha Blanca / Informativo; 1 = Aplicar automático al generar)
    "ca_aplicar_tardanzas": 0,              # Tardanzas + salidas antes (jornada_dia)
    "ca_aplicar_permisos_deuda": 0,         # Permisos por horas sin goce + deuda vencida (permiso / banco_horas)
    "ca_aplicar_he_banco": 0,               # HE 25%/35% netas ratificadas menos compensaciones (banco_horas)
}

UIT_HISTORICA_PERU = {
    2023: 4950.00,
    2024: 5150.00,
    2025: 5350.00,
    2026: 5500.00,
}

AFP_LABELS = {
    "ONP": "ONP",
    "AFP_INTEGRA": "AFP INTEGRA",
    "AFP_PRIMA": "AFP PRIMA",
    "AFP_PROFUTURO": "AFP PROFUTURO",
    "AFP_HABITAT": "AFP HABITAT",
    "SIN_REGIMEN": "SIN RÉGIMEN",
}


def _ahora_lima():
    try:
        from zoneinfo import ZoneInfo
        return datetime.now(ZoneInfo("America/Lima")).replace(tzinfo=None)
    except Exception:
        return datetime.utcnow() - timedelta(hours=5)


def _r2(val):
    try:
        return round(float(val or 0.0) + 1e-12, 2)
    except (TypeError, ValueError):
        return 0.0


def _to_float(val, default=0.0):
    if val is None:
        return default
    s = str(val).strip().replace(",", "")
    if not s:
        return default
    try:
        return float(s)
    except (TypeError, ValueError):
        return default


def _parse_date(s):
    if not s:
        return None
    if isinstance(s, date) and not isinstance(s, datetime):
        return s
    if isinstance(s, datetime):
        return s.date()
    txt = str(s).strip()[:10]
    for fmt in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(txt, fmt).date()
        except ValueError:
            pass
    return None


def _rango_ciclo_26_25(anio, mes):
    """Devuelve (fecha_inicio, fecha_fin) del ciclo 26 del mes anterior al 25 del mes indicado."""
    if mes == 1:
        ini = date(anio - 1, 12, 26)
    else:
        ini = date(anio, mes - 1, 26)
    fin = date(anio, mes, 25)
    return ini, fin


def _edad_en_fecha(fecha_nac, ref_date):
    if not fecha_nac or not ref_date:
        return None
    return ref_date.year - fecha_nac.year - ((ref_date.month, ref_date.day) < (fecha_nac.month, fecha_nac.day))


def _calcular_renta_5ta_mensual(base_mensual_afecta, anio, mes, uit, fecha_ingreso=None, aplica=True):
    """
    Cálculo referencial SUNAT Renta de 5ta Categoría mensual (consciente del año calendario):
    - Si el trabajador ya laboraba antes del año del periodo: 12 remuneraciones + 2 gratificaciones (14x) menos 7 UIT.
    - Si ingresó durante el mismo año del periodo: proyecta solo los meses reales del año calendario
      más gratificaciones proporcionales (Jul/Dic), evitando retener 5ta a ingresos de medio año <= 7 UIT.
    - Para periodos históricos (ej. 2025) usa la UIT vigente de ese año si existe en UIT_HISTORICA_PERU.
    Tramos sobre renta neta anual:
      - Hasta 5 UIT: 8%
      - > 5 hasta 20 UIT: 14%
      - > 20 hasta 35 UIT: 17%
      - > 35 hasta 45 UIT: 20%
      - > 45 UIT: 30%
    """
    if not aplica or base_mensual_afecta <= 0 or uit <= 0:
        return 0.0

    uit_ef = UIT_HISTORICA_PERU.get(int(anio), uit) if (anio and int(anio) < 2026) else uit

    if fecha_ingreso and anio and fecha_ingreso.year == int(anio):
        mes_ing = fecha_ingreso.month
        dia_ing = min(30, max(1, fecha_ingreso.day))
        meses_anio = max(1.0, (13 - mes_ing) - ((dia_ing - 1) / 30.0))
        # Meses completos para gratificaciones (Ley 27735)
        mes_ini_grati = mes_ing + (1 if dia_ing > 1 else 0)
        meses_jul = max(0, 7 - mes_ini_grati) if mes_ini_grati <= 6 else 0
        meses_dic = max(0, 13 - max(7, mes_ini_grati)) if mes_ini_grati <= 12 else 0
        grati_jul = min(6, meses_jul) / 6.0
        grati_dic = min(6, meses_dic) / 6.0
        factor_anual = meses_anio + grati_jul + grati_dic
        divisor_mensual = max(1.0, float(13 - mes_ing))
    else:
        factor_anual = 14.0
        divisor_mensual = 12.0

    proy_anual = base_mensual_afecta * factor_anual
    deduccion = 7.0 * uit_ef
    renta_neta = proy_anual - deduccion
    if renta_neta <= 0:
        return 0.0
    tramos = (
        (5.0 * uit_ef, 0.08),
        (15.0 * uit_ef, 0.14),
        (15.0 * uit_ef, 0.17),
        (10.0 * uit_ef, 0.20),
        (1e12, 0.30),
    )
    restante = renta_neta
    impuesto_anual = 0.0
    for limite, tasa in tramos:
        if restante <= 0:
            break
        bloque = min(restante, limite)
        impuesto_anual += bloque * tasa
        restante -= bloque
    return _r2(impuesto_anual / divisor_mensual)


def registrar_planilla_pagos(app, db, Usuario, Empleado, Remuneracion, DatosBancarios,
                             EmpleadoPlanillaPerfil, Descuento=None, areas=None,
                             validador_permiso=None):
    """Registra modelos, endpoints REST y exportaciones del módulo de Planilla de Pagos y Vacaciones."""

    class PlanillaConfig(db.Model):
        __tablename__ = "planilla_config"
        clave = db.Column(db.String(60), primary_key=True)
        valor = db.Column(db.String(255), nullable=False)
        actualizado_en = db.Column(db.DateTime, default=_ahora_lima, onupdate=_ahora_lima)

    class PlanillaPeriodo(db.Model):
        __tablename__ = "planilla_periodo"
        id = db.Column(db.Integer, primary_key=True)
        anio = db.Column(db.Integer, nullable=False, index=True)
        mes = db.Column(db.Integer, nullable=False, index=True)
        nombre = db.Column(db.String(80), nullable=False)
        fecha_inicio = db.Column(db.Date, nullable=False)
        fecha_fin = db.Column(db.Date, nullable=False)
        estado = db.Column(db.String(20), nullable=False, default="BORRADOR")  # BORRADOR | CERRADA
        vac_regularidad_min = db.Column(db.Integer, nullable=False, default=1)
        creado_por = db.Column(db.String(120), nullable=True)
        creado_en = db.Column(db.DateTime, default=_ahora_lima)
        cerrado_por = db.Column(db.String(120), nullable=True)
        cerrado_en = db.Column(db.DateTime, nullable=True)
        observacion = db.Column(db.String(300), nullable=True)

        __table_args__ = (
            db.UniqueConstraint("anio", "mes", name="uq_planilla_periodo_anio_mes"),
        )

    class PlanillaDetalle(db.Model):
        __tablename__ = "planilla_detalle"
        id = db.Column(db.Integer, primary_key=True)
        periodo_id = db.Column(db.Integer, db.ForeignKey("planilla_periodo.id", ondelete="CASCADE"), nullable=False, index=True)
        empleado_id = db.Column(db.Integer, nullable=False, index=True)

        # Snapshot del colaborador en el periodo
        dni = db.Column(db.String(25), nullable=True)
        apellidos_nombres = db.Column(db.String(260), nullable=False)
        area = db.Column(db.String(120), nullable=True)
        cargo = db.Column(db.String(180), nullable=True)
        modalidad_asistencia = db.Column(db.String(15), nullable=False, default="CAMPO")  # OFICINA | CAMPO
        fecha_ingreso = db.Column(db.Date, nullable=True)
        fecha_cese = db.Column(db.Date, nullable=True)
        regimen_pension = db.Column(db.String(30), nullable=False, default="ONP")
        tipo_comision = db.Column(db.String(15), nullable=False, default="MIXTA")
        cuspp = db.Column(db.String(25), nullable=True)
        exonerado_seguro_afp = db.Column(db.Boolean, nullable=False, default=False)
        banco = db.Column(db.String(80), nullable=True)
        numero_cuenta = db.Column(db.String(60), nullable=True)
        cci = db.Column(db.String(60), nullable=True)

        # Asistencia del ciclo 26 -> 25
        dias_base = db.Column(db.Integer, nullable=False, default=30)
        dias_asistidos = db.Column(db.Integer, nullable=False, default=0)
        dias_vacaciones = db.Column(db.Integer, nullable=False, default=0)
        dias_venta_vac = db.Column(db.Integer, nullable=False, default=0)
        dias_dm = db.Column(db.Integer, nullable=False, default=0)
        dias_subsidio = db.Column(db.Integer, nullable=False, default=0)
        dias_lic_goce = db.Column(db.Integer, nullable=False, default=0)
        dias_faltas = db.Column(db.Integer, nullable=False, default=0)
        dias_faltas_injust = db.Column(db.Integer, nullable=False, default=0)  # Solo código F (para Dominical BJ)
        dias_tardanza = db.Column(db.Integer, nullable=False, default=0)
        minutos_tardanza = db.Column(db.Integer, nullable=False, default=0)
        domingos_trab = db.Column(db.Integer, nullable=False, default=0)
        feriados_trab = db.Column(db.Integer, nullable=False, default=0)
        horas_he_25 = db.Column(db.Numeric(8, 2), nullable=False, default=0)
        horas_he_35 = db.Column(db.Numeric(8, 2), nullable=False, default=0)

        # Remuneración fija e ingresos afectos
        sueldo_basico = db.Column(db.Numeric(10, 2), nullable=False, default=0)
        sueldo_proporcional = db.Column(db.Numeric(10, 2), nullable=False, default=0)
        dm_monto = db.Column(db.Numeric(10, 2), nullable=False, default=0)  # Descanso Médico Empleador (Básico/30 * dias_dm)
        asig_familiar = db.Column(db.Numeric(10, 2), nullable=False, default=0)
        he_25_monto = db.Column(db.Numeric(10, 2), nullable=False, default=0)
        he_35_monto = db.Column(db.Numeric(10, 2), nullable=False, default=0)
        feriados_monto = db.Column(db.Numeric(10, 2), nullable=False, default=0)  # Feriados Trabajados (3x)
        domingos_monto = db.Column(db.Numeric(10, 2), nullable=False, default=0)  # Domingos Trabajados (2x)
        domingos_feriados_monto = db.Column(db.Numeric(10, 2), nullable=False, default=0)
        dom_fer_manual = db.Column(db.Boolean, nullable=False, default=False)

        # Liquidación de Vacaciones (Promedios 6 meses previos)
        prom_dom_fer_6m = db.Column(db.Numeric(10, 2), nullable=False, default=0)
        prom_he_6m = db.Column(db.Numeric(10, 2), nullable=False, default=0)
        rem_computable_vac = db.Column(db.Numeric(10, 2), nullable=False, default=0)
        vacaciones_bruto = db.Column(db.Numeric(10, 2), nullable=False, default=0)
        venta_vac_monto = db.Column(db.Numeric(10, 2), nullable=False, default=0)
        vac_desc_pension = db.Column(db.Numeric(10, 2), nullable=False, default=0)
        vac_neto_adelanto = db.Column(db.Numeric(10, 2), nullable=False, default=0)
        vac_pagada_adelantado = db.Column(db.Boolean, nullable=False, default=False)

        comisiones = db.Column(db.Numeric(10, 2), nullable=False, default=0)
        otros_ingresos_afectos = db.Column(db.Numeric(10, 2), nullable=False, default=0)

        # Ingresos NO afectos a AFP/ONP/EsSalud
        bono_gerencia = db.Column(db.Numeric(10, 2), nullable=False, default=0)
        pasajes = db.Column(db.Numeric(10, 2), nullable=False, default=0)
        viaticos = db.Column(db.Numeric(10, 2), nullable=False, default=0)
        regularizacion_movilidad = db.Column(db.Numeric(10, 2), nullable=False, default=0)
        dias_pasajes = db.Column(db.Integer, nullable=False, default=0)
        dias_viaticos = db.Column(db.Integer, nullable=False, default=0)
        rutas_movilidad = db.Column(db.String(300), nullable=True)
        obs_movilidad = db.Column(db.String(300), nullable=True)
        subsidio_monto = db.Column(db.Numeric(10, 2), nullable=False, default=0)
        otros_no_afectos = db.Column(db.Numeric(10, 2), nullable=False, default=0)

        # Bases y totales de ingresos
        base_afecta = db.Column(db.Numeric(10, 2), nullable=False, default=0)
        total_ingresos = db.Column(db.Numeric(10, 2), nullable=False, default=0)

        # Descuentos de Ley (AFP / ONP / Renta 5ta)
        onp_monto = db.Column(db.Numeric(10, 2), nullable=False, default=0)
        afp_fondo = db.Column(db.Numeric(10, 2), nullable=False, default=0)
        afp_seguro = db.Column(db.Numeric(10, 2), nullable=False, default=0)
        afp_comision = db.Column(db.Numeric(10, 2), nullable=False, default=0)
        renta_5ta = db.Column(db.Numeric(10, 2), nullable=False, default=0)
        renta_5ta_manual = db.Column(db.Boolean, nullable=False, default=False)
        total_descuentos_ley = db.Column(db.Numeric(10, 2), nullable=False, default=0)

        # Descuentos Internos (Equipos Móviles, Tardanzas, Dominical por Faltas, Adelantos, EPS, Judicial)
        desc_tardanzas = db.Column(db.Numeric(10, 2), nullable=False, default=0)
        desc_dominical = db.Column(db.Numeric(10, 2), nullable=False, default=0)  # ((Básico/30)/30) * dias_faltas_injust (col BJ RRHH)
        desc_equipos_moviles = db.Column(db.Numeric(10, 2), nullable=False, default=0)
        desc_equipos_detalle = db.Column(db.String(300), nullable=True)
        adelantos = db.Column(db.Numeric(10, 2), nullable=False, default=0)
        eps_monto = db.Column(db.Numeric(10, 2), nullable=False, default=0)
        retencion_judicial = db.Column(db.Numeric(10, 2), nullable=False, default=0)
        otros_descuentos = db.Column(db.Numeric(10, 2), nullable=False, default=0)
        total_descuentos_internos = db.Column(db.Numeric(10, 2), nullable=False, default=0)

        # Netos y Aportes Empleador
        total_descuentos = db.Column(db.Numeric(10, 2), nullable=False, default=0)
        neto_total = db.Column(db.Numeric(10, 2), nullable=False, default=0)
        pago_cuenta_vacaciones = db.Column(db.Numeric(10, 2), nullable=False, default=0)
        neto_fin_mes = db.Column(db.Numeric(10, 2), nullable=False, default=0)
        essalud_empleador = db.Column(db.Numeric(10, 2), nullable=False, default=0)

        # Auditoría e Impacto de Control de Asistencia (Marcha Blanca / Comparativo Oficial vs Real)
        ca_min_tardanza = db.Column(db.Integer, nullable=False, default=0)
        ca_min_salida_antes = db.Column(db.Integer, nullable=False, default=0)
        ca_min_permiso_sg = db.Column(db.Integer, nullable=False, default=0)
        ca_min_deuda_vencida = db.Column(db.Integer, nullable=False, default=0)
        ca_min_compensados = db.Column(db.Integer, nullable=False, default=0)
        ca_he_25_sug = db.Column(db.Numeric(8, 2), nullable=False, default=0)
        ca_he_35_sug = db.Column(db.Numeric(8, 2), nullable=False, default=0)
        ca_desc_tard_sug = db.Column(db.Numeric(10, 2), nullable=False, default=0)
        ca_desc_perm_deuda_sug = db.Column(db.Numeric(10, 2), nullable=False, default=0)
        ca_neto_simulado = db.Column(db.Numeric(10, 2), nullable=False, default=0)
        ca_diferencia_neto = db.Column(db.Numeric(10, 2), nullable=False, default=0)

        observaciones = db.Column(db.String(400), nullable=True)
        actualizado_en = db.Column(db.DateTime, default=_ahora_lima, onupdate=_ahora_lima)

        __table_args__ = (
            db.UniqueConstraint("periodo_id", "empleado_id", name="uq_planilla_det_per_emp"),
        )

    class PlanillaDescuentoCuota(db.Model):
        """Control de cuotas de descuentos de Equipos Móviles aplicadas por periodo de planilla."""
        __tablename__ = "planilla_descuento_cuota"
        id = db.Column(db.Integer, primary_key=True)
        periodo_id = db.Column(db.Integer, db.ForeignKey("planilla_periodo.id", ondelete="CASCADE"), nullable=False, index=True)
        empleado_id = db.Column(db.Integer, nullable=False, index=True)
        incidencia_id = db.Column(db.Integer, nullable=False, index=True)
        codigo_incidencia = db.Column(db.String(40), nullable=True)
        cuota_num = db.Column(db.Integer, nullable=False, default=1)
        cuotas_total = db.Column(db.Integer, nullable=False, default=1)
        monto_cuota = db.Column(db.Numeric(10, 2), nullable=False, default=0)
        estado = db.Column(db.String(20), nullable=False, default="EN_BORRADOR")  # EN_BORRADOR | APLICADA
        creado_en = db.Column(db.DateTime, default=_ahora_lima)

        __table_args__ = (
            db.UniqueConstraint("periodo_id", "incidencia_id", name="uq_planilla_cuota_per_inc"),
        )

    class PlanillaHistorialVariable(db.Model):
        """
        Permite registrar importes históricos de Domingos/Feriados y Horas Extras de meses
        previos a la adopción del módulo (ej. Feb-Jul), para que el promedio de 6 meses de
        Vacaciones funcione exacto desde el primer mes.
        """
        __tablename__ = "planilla_historial_variable"
        id = db.Column(db.Integer, primary_key=True)
        empleado_id = db.Column(db.Integer, nullable=False, index=True)
        anio = db.Column(db.Integer, nullable=False)
        mes = db.Column(db.Integer, nullable=False)
        domingos_feriados = db.Column(db.Numeric(10, 2), nullable=False, default=0)
        horas_extras = db.Column(db.Numeric(10, 2), nullable=False, default=0)
        actualizado_en = db.Column(db.DateTime, default=_ahora_lima, onupdate=_ahora_lima)

        __table_args__ = (
            db.UniqueConstraint("empleado_id", "anio", "mes", name="uq_planilla_hist_var_emp_ym"),
        )

    tablas_ok = {"listo": False}
    tablas_lock = threading.Lock()

    def _migrar_columnas_detalle():
        """Agrega automáticamente columnas nuevas en `planilla_detalle` si la tabla ya existía en BD."""
        nuevas = (
            ("dias_faltas_injust", "INT NOT NULL DEFAULT 0 AFTER dias_faltas"),
            ("dm_monto", "DECIMAL(10,2) NOT NULL DEFAULT 0.00 AFTER sueldo_proporcional"),
            ("feriados_monto", "DECIMAL(10,2) NOT NULL DEFAULT 0.00 AFTER he_35_monto"),
            ("domingos_monto", "DECIMAL(10,2) NOT NULL DEFAULT 0.00 AFTER feriados_monto"),
            ("desc_dominical", "DECIMAL(10,2) NOT NULL DEFAULT 0.00 AFTER desc_tardanzas"),
            ("ca_min_tardanza", "INT NOT NULL DEFAULT 0"),
            ("ca_min_salida_antes", "INT NOT NULL DEFAULT 0"),
            ("ca_min_permiso_sg", "INT NOT NULL DEFAULT 0"),
            ("ca_min_deuda_vencida", "INT NOT NULL DEFAULT 0"),
            ("ca_min_compensados", "INT NOT NULL DEFAULT 0"),
            ("ca_he_25_sug", "DECIMAL(8,2) NOT NULL DEFAULT 0.00"),
            ("ca_he_35_sug", "DECIMAL(8,2) NOT NULL DEFAULT 0.00"),
            ("ca_desc_tard_sug", "DECIMAL(10,2) NOT NULL DEFAULT 0.00"),
            ("ca_desc_perm_deuda_sug", "DECIMAL(10,2) NOT NULL DEFAULT 0.00"),
            ("ca_neto_simulado", "DECIMAL(10,2) NOT NULL DEFAULT 0.00"),
            ("ca_diferencia_neto", "DECIMAL(10,2) NOT NULL DEFAULT 0.00"),
            ("modalidad_asistencia", "VARCHAR(15) NOT NULL DEFAULT 'CAMPO' AFTER cargo"),
            ("regularizacion_movilidad", "DECIMAL(10,2) NOT NULL DEFAULT 0.00 AFTER viaticos"),
            ("dias_pasajes", "INT NOT NULL DEFAULT 0 AFTER regularizacion_movilidad"),
            ("dias_viaticos", "INT NOT NULL DEFAULT 0 AFTER dias_pasajes"),
            ("rutas_movilidad", "VARCHAR(300) NULL AFTER dias_viaticos"),
            ("obs_movilidad", "VARCHAR(300) NULL AFTER rutas_movilidad"),
        )
        try:
            cols_actuales = {
                str(r[0]).lower()
                for r in db.session.execute(text("SHOW COLUMNS FROM planilla_detalle")).fetchall()
            }
            hubo_cambio = False
            for col_name, ddl in nuevas:
                if col_name not in cols_actuales:
                    db.session.execute(text(f"ALTER TABLE planilla_detalle ADD COLUMN {col_name} {ddl}"))
                    if col_name == "modalidad_asistencia":
                        db.session.execute(text(
                            "UPDATE planilla_detalle SET modalidad_asistencia = 'OFICINA' "
                            "WHERE UPPER(COALESCE(area, '')) LIKE '%ADMIN%'"
                        ))
                    hubo_cambio = True
            # También asegurar columna modalidad_asistencia en empleado_planilla_perfil
            try:
                cols_perf = {
                    str(r[0]).lower()
                    for r in db.session.execute(text("SHOW COLUMNS FROM empleado_planilla_perfil")).fetchall()
                }
                if "modalidad_asistencia" not in cols_perf:
                    db.session.execute(text("ALTER TABLE empleado_planilla_perfil ADD COLUMN modalidad_asistencia VARCHAR(15) NOT NULL DEFAULT 'AUTO'"))
                    hubo_cambio = True
            except Exception:
                pass
            if hubo_cambio:
                db.session.commit()
        except Exception:
            db.session.rollback()
            log.warning("Planilla: aviso en migración automática de columnas:\n%s", traceback.format_exc())

    def _asegurar_tablas():
        if tablas_ok["listo"]:
            return True
        with tablas_lock:
            if tablas_ok["listo"]:
                return True
            try:
                # Comprobación ultrarrápida (1 sola consulta) si ya fueron creadas anteriormente
                try:
                    existing = {
                        r[0].lower()
                        for r in db.session.execute(text("SHOW TABLES LIKE 'planilla_%'")).fetchall()
                    }
                    has_perfil = bool(db.session.execute(text("SHOW TABLES LIKE 'empleado_planilla_perfil'")).fetchall())
                    requeridas = {
                        "planilla_config", "planilla_periodo", "planilla_detalle",
                        "planilla_descuento_cuota", "planilla_historial_variable",
                    }
                    if has_perfil and requeridas.issubset(existing):
                        _migrar_columnas_detalle()
                        EmpleadoPlanillaPerfil._tabla_creada_ok = True
                        tablas_ok["listo"] = True
                        return True
                except Exception:
                    db.session.rollback()

                for tbl in (
                    EmpleadoPlanillaPerfil.__table__,
                    PlanillaConfig.__table__,
                    PlanillaPeriodo.__table__,
                    PlanillaDetalle.__table__,
                    PlanillaDescuentoCuota.__table__,
                    PlanillaHistorialVariable.__table__,
                ):
                    tbl.create(db.engine, checkfirst=True)
                _migrar_columnas_detalle()
                EmpleadoPlanillaPerfil._tabla_creada_ok = True
                tablas_ok["listo"] = True
                return True
            except Exception:
                log.error("Planilla: error creando tablas:\n%s", traceback.format_exc())
                return False

    def _usuario_actual():
        uid = session.get("user_id") or session.get("id_usuario")
        if uid:
            u = Usuario.query.get(uid)
            if u:
                return u
        uname = session.get("usuario") or session.get("user")
        if uname:
            return Usuario.query.filter_by(user=uname).first()
        return None

    def _exigir(accion="ver"):
        u = _usuario_actual()
        if not u:
            return None, (jsonify({"error": "Sesión expirada. Inicia sesión nuevamente."}), 401)
        if validador_permiso is not None:
            if not validador_permiso(u, accion):
                return None, (jsonify({"error": "No tienes permisos suficientes para esta acción en Planilla."}), 403)
        if not _asegurar_tablas():
            return None, (jsonify({"error": "No se pudieron inicializar las tablas de Planilla."}), 503)
        return u, None

    def _leer_config():
        cfg = dict(CFG_DEFAULTS)
        try:
            for row in PlanillaConfig.query.all():
                k = row.clave
                if k in cfg:
                    if isinstance(cfg[k], str):
                        cfg[k] = row.valor
                    elif isinstance(cfg[k], int):
                        cfg[k] = int(float(row.valor))
                    else:
                        cfg[k] = float(row.valor)
        except Exception:
            db.session.rollback()
        return cfg

    def _tasa_pension(cfg, regimen, tipo_comision, exonerado_seguro=False):
        """Retorna (pct_onp, pct_fondo, pct_seguro, pct_comision_flujo)."""
        reg = (regimen or "ONP").strip().upper()
        com = (tipo_comision or "MIXTA").strip().upper()
        if reg == "SIN_REGIMEN":
            return (0.0, 0.0, 0.0, 0.0)
        if reg == "ONP" or not reg.startswith("AFP"):
            return (float(cfg["onp_pct"]) / 100.0, 0.0, 0.0, 0.0)
        fondo = float(cfg["afp_fondo_pct"]) / 100.0
        seguro = 0.0 if exonerado_seguro else (float(cfg["afp_seguro_pct"]) / 100.0)
        com_map = {
            "AFP_INTEGRA": float(cfg["afp_integra_flujo"]),
            "AFP_PRIMA": float(cfg["afp_prima_flujo"]),
            "AFP_PROFUTURO": float(cfg["afp_profuturo_flujo"]),
            "AFP_HABITAT": float(cfg["afp_habitat_flujo"]),
        }
        com_pct = (com_map.get(reg, 1.55) / 100.0) if com == "FLUJO" else 0.0
        return (0.0, fondo, seguro, com_pct)

    def _recalcular_fila(det, cfg, periodo_anio, periodo_mes, aplica_renta_5ta=None):
        """Recalcula todos los totales, DM, Feriados 3x/Domingos 2x, Dominical por Faltas, AFP/ONP, Vacaciones, Renta 5ta, Neto y EsSalud."""
        rmv = float(cfg["rmv"])
        uit = float(cfg["uit"])
        essalud_pct = float(cfg["essalud_pct"]) / 100.0
        tope_seguro = float(cfg["afp_tope_seguro"])
        fer_factor = float(cfg.get("feriado_factor", 3.0))
        dom_factor = float(cfg.get("domingo_factor", 2.0))
        incluir_mov = bool(int(cfg.get("incluir_movilidad_en_neto", 0)))

        sueldo_bas = _to_float(det.sueldo_basico)
        asig_fam = _to_float(det.asig_familiar)
        dias_base = max(1, int(det.dias_base or 30))
        dias_vac = max(0, int(det.dias_vacaciones or 0))
        dias_vta = max(0, int(det.dias_venta_vac or 0))
        dias_dm = max(0, int(det.dias_dm or 0))
        dias_sub = max(0, int(det.dias_subsidio or 0))
        dias_fal = max(0, int(det.dias_faltas or 0))
        dias_fal_inj = min(dias_fal, max(0, int(det.dias_faltas_injust or 0)))

        # Separar Sueldo Proporcional (días laborados) y Descanso Médico Empleador (DM = Básico/30 * dias_dm)
        dias_pag_normal = max(0, dias_base - dias_vac - dias_dm - dias_sub - dias_fal)
        sueldo_prop = _r2((sueldo_bas / 30.0) * dias_pag_normal)
        dm_m = _r2((sueldo_bas / 30.0) * dias_dm) if dias_dm > 0 else 0.0

        # Horas Extras (25% / 35%) sobre (Básico + Asig. Familiar) / 240h
        valor_hora = (sueldo_bas + asig_fam) / 240.0 if (sueldo_bas + asig_fam) > 0 else 0.0
        h25 = _to_float(det.horas_he_25)
        h35 = _to_float(det.horas_he_35)
        he25_m = _r2(h25 * valor_hora * float(cfg["he_25_factor"]))
        he35_m = _r2(h35 * valor_hora * float(cfg["he_35_factor"]))

        # Feriados Trabajados (FT = Triple 3x) y Domingos Trabajados (DT = Doble 2x) sobre (Básico + AsigFam) / 30
        valor_dia_df = (sueldo_bas + asig_fam) / 30.0
        fer_m = _r2(int(det.feriados_trab or 0) * valor_dia_df * fer_factor)
        dom_m = _r2(int(det.domingos_trab or 0) * valor_dia_df * dom_factor)
        if not det.dom_fer_manual:
            df_m = _r2(fer_m + dom_m)
        else:
            df_m = _r2(det.domingos_feriados_monto)

        # Descuento Dominical proporcional SOLO por Faltas Injustificadas ('F'), NO por LSG/SU (col BJ RRHH)
        desc_dom = _r2(((sueldo_bas / 30.0) / 30.0) * dias_fal_inj) if (sueldo_bas > 0 and dias_fal_inj > 0) else 0.0

        # Liquidación de Vacaciones (Remuneración Computable = Básico + Asig. Fam + Prom Dom/Fer 6m + Prom HE 6m)
        prom_df = _to_float(det.prom_dom_fer_6m)
        prom_he = _to_float(det.prom_he_6m)
        rem_comp_vac = _r2(sueldo_bas + asig_fam + prom_df + prom_he)
        vac_bruto = _r2((rem_comp_vac / 30.0) * dias_vac) if dias_vac > 0 else 0.0
        vta_vac_m = _r2((rem_comp_vac / 30.0) * dias_vta) if dias_vta > 0 else 0.0

        # Tasas de Pensión
        p_onp, p_fondo, p_seg, p_com = _tasa_pension(cfg, det.regimen_pension, det.tipo_comision, bool(det.exonerado_seguro_afp))

        # Descuento pensión solo de vacaciones (para el pago a cuenta AO de Planilla de Vacaciones)
        vac_desc_pen = _r2(vac_bruto * (p_onp + p_fondo + p_seg + p_com)) if vac_bruto > 0 else 0.0
        vac_neto = _r2(vac_bruto - vac_desc_pen) if vac_bruto > 0 else 0.0

        # Otros ingresos
        comisiones = _to_float(det.comisiones)
        otros_af = _to_float(det.otros_ingresos_afectos)
        bono = _to_float(det.bono_gerencia)
        pasajes = _to_float(det.pasajes)
        viaticos = _to_float(det.viaticos)
        subsidio_m = _to_float(det.subsidio_monto)
        otros_no_af = _to_float(det.otros_no_afectos)
        desc_tard = _to_float(det.desc_tardanzas)

        # Base afecta a AFP/ONP/EsSalud (incluye DM, descuenta tardanzas y dominical por faltas F, igual col BC RRHH)
        base_af = _r2(max(0.0, sueldo_prop + dm_m + asig_fam + he25_m + he35_m + df_m + vac_bruto + comisiones + otros_af - desc_tard - desc_dom))
        mov_neto = (pasajes + viaticos) if incluir_mov else 0.0
        tot_ing = _r2(sueldo_prop + dm_m + asig_fam + he25_m + he35_m + df_m + vac_bruto + vta_vac_m + comisiones + otros_af + bono + subsidio_m + otros_no_af + mov_neto)

        # Descuentos de Ley sobre base afecta
        onp_m = _r2(base_af * p_onp)
        afp_f = _r2(base_af * p_fondo)
        afp_s = _r2(min(base_af, tope_seguro) * p_seg)
        afp_c = _r2(base_af * p_com)

        if not det.renta_5ta_manual:
            if aplica_renta_5ta is None:
                pplan = EmpleadoPlanillaPerfil.query.filter_by(empleado_id=det.empleado_id).first()
                aplica_r5 = True if (pplan is None or pplan.aplica_renta_5ta) else False
            else:
                aplica_r5 = bool(aplica_renta_5ta)
            r5 = _calcular_renta_5ta_mensual(
                base_af, periodo_anio, periodo_mes, uit,
                fecha_ingreso=det.fecha_ingreso, aplica=aplica_r5,
            )
        else:
            r5 = _r2(det.renta_5ta)

        tot_desc_ley = _r2(onp_m + afp_f + afp_s + afp_c + r5)

        # Descuentos Internos (incluye dominical por faltas F)
        desc_eq = _to_float(det.desc_equipos_moviles)
        adel = _to_float(det.adelantos)
        eps_m = _to_float(det.eps_monto)
        ret_jud = _to_float(det.retencion_judicial)
        otros_desc = _to_float(det.otros_descuentos)
        tot_desc_int = _r2(desc_tard + desc_dom + desc_eq + adel + eps_m + ret_jud + otros_desc)

        tot_desc = _r2(tot_desc_ley + tot_desc_int)
        neto_tot = _r2(max(0.0, tot_ing - tot_desc))
        pago_cta_vac = vac_neto if (det.vac_pagada_adelantado and vac_neto > 0) else 0.0
        neto_fm = _r2(max(0.0, neto_tot - pago_cta_vac))

        # EsSalud Empleador 9% con mínimo legal 9% RMV (S/ 101.70) cuando tiene remuneración afecta > 0
        essalud = _r2(max(base_af, rmv) * essalud_pct) if base_af > 0 else 0.0

        # Simulación paralela: Impacto real de Control de Asistencia (SOLO personal OFICINA)
        es_oficina = str(det.modalidad_asistencia or "CAMPO").strip().upper() == "OFICINA"
        valor_hora_bas = (sueldo_bas / 240.0) if sueldo_bas > 0 else 0.0
        ca_min_t = max(0, int(det.ca_min_tardanza or 0)) if es_oficina else 0
        ca_min_sa = max(0, int(det.ca_min_salida_antes or 0)) if es_oficina else 0
        ca_min_psg = max(0, int(det.ca_min_permiso_sg or 0)) if es_oficina else 0
        ca_min_dv = max(0, int(det.ca_min_deuda_vencida or 0)) if es_oficina else 0
        ca_h25 = max(0.0, _to_float(det.ca_he_25_sug)) if es_oficina else 0.0
        ca_h35 = max(0.0, _to_float(det.ca_he_35_sug)) if es_oficina else 0.0

        ca_desc_tard = _r2(valor_hora_bas * ((ca_min_t + ca_min_sa) / 60.0)) if (ca_min_t + ca_min_sa) > 0 else 0.0
        ca_desc_pd = _r2(valor_hora_bas * ((ca_min_psg + ca_min_dv) / 60.0)) if (ca_min_psg + ca_min_dv) > 0 else 0.0

        tiene_ca_desc = es_oficina and (ca_desc_tard + ca_desc_pd) > 0
        tiene_ca_he = es_oficina and (ca_h25 + ca_h35) > 0
        if tiene_ca_desc or tiene_ca_he:
            h25_sim = ca_h25 if tiene_ca_he else h25
            h35_sim = ca_h35 if tiene_ca_he else h35
            he25_sim = _r2(h25_sim * valor_hora * float(cfg["he_25_factor"]))
            he35_sim = _r2(h35_sim * valor_hora * float(cfg["he_35_factor"]))
            desc_tard_sim = _r2(ca_desc_tard + ca_desc_pd) if tiene_ca_desc else desc_tard
            base_af_sim = _r2(max(0.0, sueldo_prop + dm_m + asig_fam + he25_sim + he35_sim + df_m + vac_bruto + comisiones + otros_af - desc_tard_sim - desc_dom))
            tot_ing_sim = _r2(sueldo_prop + dm_m + asig_fam + he25_sim + he35_sim + df_m + vac_bruto + vta_vac_m + comisiones + otros_af + bono + subsidio_m + otros_no_af + mov_neto)
            onp_s = _r2(base_af_sim * p_onp)
            afpf_s = _r2(base_af_sim * p_fondo)
            afps_s = _r2(min(base_af_sim, tope_seguro) * p_seg)
            afpc_s = _r2(base_af_sim * p_com)
            if det.renta_5ta_manual:
                r5_s = r5
            else:
                r5_s = _calcular_renta_5ta_mensual(
                    base_af_sim, periodo_anio, periodo_mes, uit,
                    fecha_ingreso=det.fecha_ingreso, aplica=aplica_r5,
                )
            tot_desc_sim = _r2(onp_s + afpf_s + afps_s + afpc_s + r5_s + desc_tard_sim + desc_dom + desc_eq + adel + eps_m + ret_jud + otros_desc)
            neto_tot_sim = _r2(max(0.0, tot_ing_sim - tot_desc_sim))
            neto_sim = _r2(max(0.0, neto_tot_sim - pago_cta_vac))
        else:
            neto_sim = neto_fm
        dif_ca = _r2(neto_sim - neto_fm)

        # Persistir campos calculados
        det.dias_faltas_injust = dias_fal_inj
        det.sueldo_proporcional = sueldo_prop
        det.dm_monto = dm_m
        det.he_25_monto = he25_m
        det.he_35_monto = he35_m
        det.feriados_monto = fer_m
        det.domingos_monto = dom_m
        det.domingos_feriados_monto = df_m
        det.rem_computable_vac = rem_comp_vac
        det.vacaciones_bruto = vac_bruto
        det.venta_vac_monto = vta_vac_m
        det.vac_desc_pension = vac_desc_pen
        det.vac_neto_adelanto = vac_neto
        det.base_afecta = base_af
        det.total_ingresos = tot_ing
        det.onp_monto = onp_m
        det.afp_fondo = afp_f
        det.afp_seguro = afp_s
        det.afp_comision = afp_c
        det.renta_5ta = r5
        det.total_descuentos_ley = tot_desc_ley
        det.desc_dominical = desc_dom
        det.total_descuentos_internos = tot_desc_int
        det.total_descuentos = tot_desc
        det.neto_total = neto_tot
        det.pago_cuenta_vacaciones = pago_cta_vac
        det.neto_fin_mes = neto_fm
        det.essalud_empleador = essalud
        det.ca_desc_tard_sug = ca_desc_tard
        det.ca_desc_perm_deuda_sug = ca_desc_pd
        det.ca_neto_simulado = neto_sim
        det.ca_diferencia_neto = dif_ca
        det.actualizado_en = _ahora_lima()
        return det

    def _promedios_6_meses(anio, mes, min_meses_regularidad=1):
        """
        Calcula los promedios de Domingos/Feriados y Horas Extras de los 6 meses previos
        a (anio, mes), combinando planillas cerradas/guardadas en `planilla_detalle` y
        datos históricos iniciales en `planilla_historial_variable`.
        """
        ym_previos = []
        y, m = anio, mes
        for _ in range(6):
            m -= 1
            if m == 0:
                m = 12
                y -= 1
            ym_previos.append((y, m))

        # Mapa: emp_id -> {(y, m): {"df": float, "he": float}}
        datos = {}

        # 1. Historial inicial manual
        for hv in PlanillaHistorialVariable.query.all():
            if (hv.anio, hv.mes) in ym_previos:
                e = datos.setdefault(hv.empleado_id, {})
                e[(hv.anio, hv.mes)] = {
                    "df": _to_float(hv.domingos_feriados),
                    "he": _to_float(hv.horas_extras),
                }

        # 2. Planillas del sistema (tienen prioridad sobre el historial manual si coinciden en el mismo mes)
        periodos_prev = PlanillaPeriodo.query.all()
        per_map = {p.id: (p.anio, p.mes) for p in periodos_prev if (p.anio, p.mes) in ym_previos}
        if per_map:
            dets = PlanillaDetalle.query.filter(PlanillaDetalle.periodo_id.in_(list(per_map.keys()))).all()
            for d in dets:
                ym = per_map[d.periodo_id]
                e = datos.setdefault(d.empleado_id, {})
                e[ym] = {
                    "df": _to_float(d.domingos_feriados_monto),
                    "he": _to_float(d.he_25_monto) + _to_float(d.he_35_monto),
                }

        min_req = max(1, int(min_meses_regularidad or 1))
        resultado = {}
        for emp_id, mapa_m in datos.items():
            vals_df = [v["df"] for v in mapa_m.values() if v["df"] > 0]
            vals_he = [v["he"] for v in mapa_m.values() if v["he"] > 0]
            prom_df = _r2(sum(vals_df) / 6.0) if len(vals_df) >= min_req else 0.0
            prom_he = _r2(sum(vals_he) / 6.0) if len(vals_he) >= min_req else 0.0
            resultado[emp_id] = {
                "prom_df": prom_df,
                "prom_he": prom_he,
                "meses_df": len(vals_df),
                "meses_he": len(vals_he),
                "detalle_meses": {f"{yy}-{mm:02d}": mapa_m.get((yy, mm), {"df": 0.0, "he": 0.0}) for yy, mm in reversed(ym_previos)},
            }
        return resultado, [f"{MESES_ES[mm - 1][:3]} {yy}" for yy, mm in reversed(ym_previos)], list(reversed(ym_previos))

    def _recolectar_asistencias_periodo(f_ini, f_fin):
        """
        Lee todas las tablas de asistencia por área (`empleado_*`) y `jornada_dia`
        para consolidar días asistidos, vacaciones, DM, licencias, faltas, domingos,
        feriados, pasajes, viáticos y horas extras ratificadas en [f_ini, f_fin].
        """
        res = {}

        def _slot(eid):
            return res.setdefault(int(eid), {
                "asistidos": 0, "vacaciones": 0, "dm": 0, "lic_goce": 0,
                "faltas": 0, "faltas_injust": 0, "tardanzas": 0, "domingos": 0, "feriados": 0,
                "pasajes": 0.0, "viaticos": 0.0,
                "dias_pasajes": 0, "dias_viaticos": 0,
                "fechas_pasajes": set(), "fechas_viaticos": set(), "rutas": [],
                "min_tardanza": 0, "min_salida_antes": 0, "min_permiso_sg": 0,
                "min_deuda_vencida": 0, "min_compensados": 0,
                "min_he25_bruto": 0, "min_he35_bruto": 0,
                "he_25_sug": 0.0, "he_35_sug": 0.0,
                "tiene_ca": False,
                "fechas_vistas": set(),
                "fechas_vac_asist": set(),
                "fechas_vac_rrhh": set(),
            })

        # 1. Tablas empleado_* (fuente oficial de planilla + pasajes/viáticos)
        modelos_vistos = set()
        for ca in (areas or {}).values():
            M = ca.get("modelo")
            if M is None or M in modelos_vistos:
                continue
            modelos_vistos.add(M)
            try:
                filas = M.query.filter(M.fec_asist >= f_ini, M.fec_asist <= f_fin).all()
            except Exception:
                db.session.rollback()
                continue
            for f in filas:
                if not f.id_empleado or not f.fec_asist:
                    continue
                s = _slot(f.id_empleado)
                est = str(f.estado or "").strip().upper()
                # Evitar contar doble si el mismo empleado aparece en dos tablas el mismo día
                if f.fec_asist not in s["fechas_vistas"]:
                    s["fechas_vistas"].add(f.fec_asist)
                    if est in ("A", "AP", "MJ"):
                        s["asistidos"] += 1
                    elif est == "T":
                        s["asistidos"] += 1
                        s["tardanzas"] += 1
                    elif est == "DT":
                        s["asistidos"] += 1
                        s["domingos"] += 1
                    elif est == "FT":
                        s["asistidos"] += 1
                        s["feriados"] += 1
                    elif est == "V":
                        s["vacaciones"] += 1
                        s["fechas_vac_asist"].add(f.fec_asist)
                    elif est == "DM":
                        s["dm"] += 1
                    elif est in ("LG", "LP", "LM", "LD", "LFG", "DC", "FG"):
                        s["lic_goce"] += 1
                    elif est == "F":
                        s["faltas"] += 1
                        s["faltas_injust"] += 1
                    elif est in ("LSG", "SU", "R", "CE", "TC"):
                        s["faltas"] += 1
                p_val = _to_float(getattr(f, "pasajes", 0))
                v_val = _to_float(getattr(f, "viaticos", 0))
                s["pasajes"] = _r2(s["pasajes"] + p_val)
                s["viaticos"] = _r2(s["viaticos"] + v_val)
                if p_val > 0 and f.fec_asist not in s["fechas_pasajes"]:
                    s["fechas_pasajes"].add(f.fec_asist)
                    s["dias_pasajes"] += 1
                if v_val > 0 and f.fec_asist not in s["fechas_viaticos"]:
                    s["fechas_viaticos"].add(f.fec_asist)
                    s["dias_viaticos"] += 1
                if p_val > 0 or v_val > 0:
                    loc = str(getattr(f, "localidad", "") or "").strip().upper()
                    if loc and loc not in s["rutas"] and len(s["rutas"]) < 8:
                        s["rutas"].append(loc)

        # 2. Control de Asistencia (jornada_dia: tardanzas + salidas antes; permiso: sin goce; banco_horas: HE 25%/35% netas y deuda vencida)
        try:
            rows_j = db.session.execute(text("""
                SELECT id_empleado,
                       COALESCE(SUM(minutos_tardanza), 0) AS tard_m,
                       COALESCE(SUM(minutos_salida_antes), 0) AS sal_m
                FROM jornada_dia
                WHERE fecha >= :ini AND fecha <= :fin
                GROUP BY id_empleado
            """), {"ini": f_ini, "fin": f_fin}).fetchall()
            for r in rows_j:
                if r[0]:
                    s = _slot(r[0])
                    s["tiene_ca"] = True
                    s["min_tardanza"] = int(r[1] or 0)
                    s["min_salida_antes"] = int(r[2] or 0)
        except Exception:
            db.session.rollback()

        # 2b. Permisos por horas SIN GOCE no compensados (excluye DIA_COMPLETO porque ya figura como LSG en asistencias)
        try:
            rows_p = db.session.execute(text("""
                SELECT id_empleado,
                       COALESCE(SUM(GREATEST(0, TIMESTAMPDIFF(MINUTE, desde, hasta) - COALESCE(minutos_compensados, 0))), 0) AS perm_sg
                FROM permiso
                WHERE estado IN ('APROBADO', 'USADO')
                  AND con_goce = 0
                  AND tipo != 'DIA_COMPLETO'
                  AND DATE(desde) >= :ini AND DATE(desde) <= :fin
                GROUP BY id_empleado
            """), {"ini": f_ini, "fin": f_fin}).fetchall()
            for r in rows_p:
                if r[0] and int(r[1] or 0) > 0:
                    s = _slot(r[0])
                    s["tiene_ca"] = True
                    s["min_permiso_sg"] = int(r[1] or 0)
        except Exception:
            db.session.rollback()

        # 2c. Horas Extras ratificadas por día (primeras 2h = 25%, exceso = 35%) y compensaciones del ciclo
        try:
            rows_he = db.session.execute(text("""
                SELECT id_empleado, fecha, COALESCE(SUM(minutos), 0) AS m_dia
                FROM banco_horas
                WHERE tipo = 'SOBRETIEMPO'
                  AND estado = 'RATIFICADO'
                  AND fecha >= :ini AND fecha <= :fin
                GROUP BY id_empleado, fecha
            """), {"ini": f_ini, "fin": f_fin}).fetchall()
            for r in rows_he:
                if r[0] and int(r[2] or 0) > 0:
                    m_dia = int(r[2] or 0)
                    s = _slot(r[0])
                    s["tiene_ca"] = True
                    s["min_he25_bruto"] += min(120, m_dia)
                    s["min_he35_bruto"] += max(0, m_dia - 120)

            rows_comp = db.session.execute(text("""
                SELECT id_empleado, COALESCE(SUM(ABS(minutos)), 0) AS comp_m
                FROM banco_horas
                WHERE tipo = 'COMPENSACION'
                  AND estado = 'RATIFICADO'
                  AND fecha >= :ini AND fecha <= :fin
                GROUP BY id_empleado
            """), {"ini": f_ini, "fin": f_fin}).fetchall()
            for r in rows_comp:
                if r[0] and int(r[1] or 0) > 0:
                    s = _slot(r[0])
                    s["min_compensados"] = int(r[1] or 0)

            for s in res.values():
                comp = int(s["min_compensados"] or 0)
                m35 = int(s["min_he35_bruto"] or 0)
                m25 = int(s["min_he25_bruto"] or 0)
                if comp > 0:
                    usar35 = min(m35, comp)
                    m35 -= usar35
                    comp -= usar35
                    usar25 = min(m25, comp)
                    m25 -= usar25
                s["he_25_sug"] = _r2(m25 / 60.0)
                s["he_35_sug"] = _r2(m35 / 60.0)
        except Exception:
            db.session.rollback()

        # 2d. Deuda de horas vencida al cierre del ciclo (misma regla cronológica de asistencia_movil.py)
        try:
            plazo_deuda = 30
            try:
                rp = db.session.execute(text("SELECT valor FROM asistencia_config WHERE clave = 'DEUDA_PLAZO_DIAS'")).fetchone()
                if rp and rp[0] is not None:
                    plazo_deuda = max(1, int(float(rp[0])))
            except Exception:
                db.session.rollback()

            rows_bh_all = db.session.execute(text("""
                SELECT id_empleado, fecha, minutos, tipo, vence
                FROM banco_horas
                WHERE estado = 'RATIFICADO'
                  AND fecha <= :fin
                ORDER BY id_empleado ASC, fecha ASC, id ASC
            """), {"fin": f_fin}).fetchall()

            por_emp_bh = {}
            for r in rows_bh_all:
                if r[0]:
                    por_emp_bh.setdefault(int(r[0]), []).append(r)

            for eid, movs in por_emp_bh.items():
                acum = 0
                primera_deuda = None
                for _, f_mov, m_val, t_mov, f_vence in movs:
                    m = int(m_val or 0)
                    fv = _parse_date(f_vence)
                    if m > 0 and fv and fv < f_fin:
                        continue
                    acum += m
                    if acum >= 0:
                        primera_deuda = None
                    elif t_mov == "DEUDA" and primera_deuda is None:
                        primera_deuda = _parse_date(f_mov)
                if acum < 0 and primera_deuda and (primera_deuda + timedelta(days=plazo_deuda)) <= f_fin:
                    s = _slot(eid)
                    s["min_deuda_vencida"] = abs(acum)
        except Exception:
            db.session.rollback()

        # 3. Vacaciones formales registradas en rrhh_ausencia + puente de domingo SOLO en marcas sueltas de Asistencias
        # (Si RRHH registró explícitamente 26->26 y 28->28 por separado se respetan 2 días; si registró 26->28 o vino solo de Asistencias cuenta 3 días)
        try:
            rows_v = db.session.execute(text("""
                SELECT empleado_id, fecha_inicio, fecha_fin
                FROM rrhh_ausencia
                WHERE tipo = 'VACACIONES'
                  AND COALESCE(estado, '') != 'ANULADA'
                  AND fecha_inicio <= :fin AND fecha_fin >= :ini
            """), {"ini": f_ini, "fin": f_fin}).fetchall()
            for r in rows_v:
                eid, vi, vf = int(r[0]), _parse_date(r[1]), _parse_date(r[2])
                if not vi or not vf:
                    continue
                ov_ini = max(vi, f_ini)
                ov_fin = min(vf, f_fin)
                s = _slot(eid)
                cur_d = ov_ini
                while cur_d <= ov_fin:
                    s["fechas_vac_rrhh"].add(cur_d)
                    cur_d += timedelta(days=1)
        except Exception:
            db.session.rollback()

        for s in res.values():
            f_rrhh = s["fechas_vac_rrhh"]
            f_asist = s["fechas_vac_asist"]
            if f_rrhh or f_asist:
                # Puente de domingo SOLO para marcas 'V' de Asistencias que NO fueron formalizadas por RRHH
                libres = sorted(f_asist - f_rrhh)
                puentes = set()
                for idx_v in range(len(libres) - 1):
                    d_act = libres[idx_v]
                    d_sig = libres[idx_v + 1]
                    if (d_sig - d_act).days == 2:
                        d_mid = d_act + timedelta(days=1)
                        if d_mid.weekday() == 6 and f_ini <= d_mid <= f_fin:
                            puentes.add(d_mid)
                total_fvac = f_rrhh | set(libres) | puentes
                s["vacaciones"] = min(30, len(total_fvac))

        return res

    def _recolectar_descuentos_equipos(periodo_id):
        """
        Lee incidencias de `em_incidencia` con descuento pendiente o en planilla,
        calcula la cuota correspondiente al periodo y retorna mapa por empleado_id.
        """
        mapa = {}
        try:
            # Cuotas ya aplicadas en OTROS periodos cerrados o existentes
            cuotas_prev = db.session.execute(text("""
                SELECT incidencia_id, COUNT(*) AS n_pag, COALESCE(SUM(monto_cuota), 0) AS s_pag
                FROM planilla_descuento_cuota
                WHERE periodo_id != :pid
                GROUP BY incidencia_id
            """), {"pid": periodo_id}).fetchall()
            prev_map = {int(r[0]): (int(r[1] or 0), float(r[2] or 0.0)) for r in cuotas_prev}

            incs = db.session.execute(text("""
                SELECT id, codigo, empleado_id, tipo, monto_descuento, cuotas_descuento, estado_descuento
                FROM em_incidencia
                WHERE aplica_descuento = 1
                  AND empleado_id IS NOT NULL
                  AND COALESCE(monto_descuento, 0) > 0
                  AND estado_descuento IN ('PENDIENTE', 'EN_PLANILLA')
            """)).fetchall()

            for r in incs:
                inc_id = int(r[0])
                codigo = str(r[1] or f"INC-{inc_id}")
                eid = int(r[2])
                tipo = str(r[3] or "INCIDENCIA")
                total_m = _r2(r[4])
                total_c = max(1, int(r[5] or 1))
                n_prev, s_prev = prev_map.get(inc_id, (0, 0.0))
                if n_prev >= total_c or s_prev >= total_m - 0.01:
                    continue
                cuota_n = n_prev + 1
                if cuota_n == total_c:
                    monto_c = _r2(max(0.0, total_m - s_prev))
                else:
                    monto_c = _r2(total_m / total_c)
                if monto_c <= 0:
                    continue
                item = mapa.setdefault(eid, {"total": 0.0, "cuotas": [], "etiquetas": []})
                item["total"] = _r2(item["total"] + monto_c)
                item["cuotas"].append({
                    "incidencia_id": inc_id,
                    "codigo": codigo,
                    "cuota_num": cuota_n,
                    "cuotas_total": total_c,
                    "monto_cuota": monto_c,
                })
                item["etiquetas"].append(f"{codigo} ({tipo} · Cta {cuota_n}/{total_c}: S/{monto_c:.2f})")
        except Exception:
            db.session.rollback()
        return mapa

    def _det_to_dict(d):
        return {
            "id": d.id,
            "periodo_id": d.periodo_id,
            "empleado_id": d.empleado_id,
            "dni": d.dni or "",
            "apellidos_nombres": d.apellidos_nombres or "",
            "area": d.area or "",
            "cargo": d.cargo or "",
            "modalidad_asistencia": (d.modalidad_asistencia or "CAMPO").upper(),
            "fecha_ingreso": d.fecha_ingreso.isoformat() if d.fecha_ingreso else "",
            "fecha_cese": d.fecha_cese.isoformat() if d.fecha_cese else "",
            "regimen_pension": d.regimen_pension or "ONP",
            "regimen_pension_label": AFP_LABELS.get(d.regimen_pension or "ONP", d.regimen_pension or "ONP"),
            "tipo_comision": d.tipo_comision or "MIXTA",
            "cuspp": d.cuspp or "",
            "exonerado_seguro_afp": bool(d.exonerado_seguro_afp),
            "banco": d.banco or "",
            "numero_cuenta": d.numero_cuenta or "",
            "cci": d.cci or "",
            "dias_base": int(d.dias_base or 30),
            "dias_asistidos": int(d.dias_asistidos or 0),
            "dias_vacaciones": int(d.dias_vacaciones or 0),
            "dias_venta_vac": int(d.dias_venta_vac or 0),
            "dias_dm": int(d.dias_dm or 0),
            "dias_subsidio": int(d.dias_subsidio or 0),
            "dias_lic_goce": int(d.dias_lic_goce or 0),
            "dias_faltas": int(d.dias_faltas or 0),
            "dias_faltas_injust": int(d.dias_faltas_injust or 0),
            "dias_tardanza": int(d.dias_tardanza or 0),
            "minutos_tardanza": int(d.minutos_tardanza or 0),
            "domingos_trab": int(d.domingos_trab or 0),
            "feriados_trab": int(d.feriados_trab or 0),
            "horas_he_25": _r2(d.horas_he_25),
            "horas_he_35": _r2(d.horas_he_35),
            "sueldo_basico": _r2(d.sueldo_basico),
            "sueldo_proporcional": _r2(d.sueldo_proporcional),
            "dm_monto": _r2(d.dm_monto),
            "asig_familiar": _r2(d.asig_familiar),
            "he_25_monto": _r2(d.he_25_monto),
            "he_35_monto": _r2(d.he_35_monto),
            "feriados_monto": _r2(d.feriados_monto),
            "domingos_monto": _r2(d.domingos_monto),
            "domingos_feriados_monto": _r2(d.domingos_feriados_monto),
            "dom_fer_manual": bool(d.dom_fer_manual),
            "prom_dom_fer_6m": _r2(d.prom_dom_fer_6m),
            "prom_he_6m": _r2(d.prom_he_6m),
            "rem_computable_vac": _r2(d.rem_computable_vac),
            "vacaciones_bruto": _r2(d.vacaciones_bruto),
            "venta_vac_monto": _r2(d.venta_vac_monto),
            "vac_desc_pension": _r2(d.vac_desc_pension),
            "vac_neto_adelanto": _r2(d.vac_neto_adelanto),
            "vac_pagada_adelantado": bool(d.vac_pagada_adelantado),
            "comisiones": _r2(d.comisiones),
            "otros_ingresos_afectos": _r2(d.otros_ingresos_afectos),
            "bono_gerencia": _r2(d.bono_gerencia),
            "pasajes": _r2(d.pasajes),
            "viaticos": _r2(d.viaticos),
            "regularizacion_movilidad": _r2(d.regularizacion_movilidad),
            "total_movilidad": _r2(_to_float(d.pasajes) + _to_float(d.viaticos) + _to_float(d.regularizacion_movilidad)),
            "dias_pasajes": int(d.dias_pasajes or 0),
            "dias_viaticos": int(d.dias_viaticos or 0),
            "rutas_movilidad": d.rutas_movilidad or "",
            "obs_movilidad": d.obs_movilidad or "",
            "subsidio_monto": _r2(d.subsidio_monto),
            "otros_no_afectos": _r2(d.otros_no_afectos),
            "base_afecta": _r2(d.base_afecta),
            "total_ingresos": _r2(d.total_ingresos),
            "onp_monto": _r2(d.onp_monto),
            "afp_fondo": _r2(d.afp_fondo),
            "afp_seguro": _r2(d.afp_seguro),
            "afp_comision": _r2(d.afp_comision),
            "renta_5ta": _r2(d.renta_5ta),
            "renta_5ta_manual": bool(d.renta_5ta_manual),
            "total_descuentos_ley": _r2(d.total_descuentos_ley),
            "desc_tardanzas": _r2(d.desc_tardanzas),
            "desc_dominical": _r2(d.desc_dominical),
            "desc_equipos_moviles": _r2(d.desc_equipos_moviles),
            "desc_equipos_detalle": d.desc_equipos_detalle or "",
            "adelantos": _r2(d.adelantos),
            "eps_monto": _r2(d.eps_monto),
            "retencion_judicial": _r2(d.retencion_judicial),
            "otros_descuentos": _r2(d.otros_descuentos),
            "total_descuentos_internos": _r2(d.total_descuentos_internos),
            "total_descuentos": _r2(d.total_descuentos),
            "neto_total": _r2(d.neto_total),
            "pago_cuenta_vacaciones": _r2(d.pago_cuenta_vacaciones),
            "neto_fin_mes": _r2(d.neto_fin_mes),
            "essalud_empleador": _r2(d.essalud_empleador),
            "ca_min_tardanza": int(d.ca_min_tardanza or 0),
            "ca_min_salida_antes": int(d.ca_min_salida_antes or 0),
            "ca_min_permiso_sg": int(d.ca_min_permiso_sg or 0),
            "ca_min_deuda_vencida": int(d.ca_min_deuda_vencida or 0),
            "ca_min_compensados": int(d.ca_min_compensados or 0),
            "ca_he_25_sug": _r2(d.ca_he_25_sug),
            "ca_he_35_sug": _r2(d.ca_he_35_sug),
            "ca_desc_tard_sug": _r2(d.ca_desc_tard_sug),
            "ca_desc_perm_deuda_sug": _r2(d.ca_desc_perm_deuda_sug),
            "ca_neto_simulado": _r2(d.ca_neto_simulado),
            "ca_diferencia_neto": _r2(d.ca_diferencia_neto),
            "observaciones": d.observaciones or "",
        }

    # =========================================================================
    # 1. CONFIGURACIÓN GLOBAL (SBS / SUNAT / REGLA VACACIONES)
    # =========================================================================
    @app.route("/api/planilla/config", methods=["GET", "POST"])
    def api_planilla_config():
        accion = "gestionar" if request.method == "POST" else "ver"
        _, err = _exigir(accion)
        if err:
            return err
        if request.method == "GET":
            return jsonify({"ok": True, "config": _leer_config()})
        data = request.get_json(silent=True) or {}
        for k, default_val in CFG_DEFAULTS.items():
            if k not in data or k in ("logo_empresa_ruta", "firma_empleador_ruta"):
                continue
            val = data[k]
            if isinstance(default_val, str):
                s_val = str(val or "").strip()
            elif isinstance(default_val, int):
                s_val = str(int(float(val)))
            else:
                s_val = f"{float(val):.4f}".rstrip("0").rstrip(".") or "0"
            row = PlanillaConfig.query.get(k)
            if row:
                row.valor = s_val
            else:
                db.session.add(PlanillaConfig(clave=k, valor=s_val))
        db.session.commit()
        return jsonify({"ok": True, "config": _leer_config(), "mensaje": "Parámetros de planilla guardados."})

    def _branding_dir():
        carpeta = os.path.join(app.static_folder, "uploads", "planilla_branding")
        os.makedirs(carpeta, exist_ok=True)
        return carpeta

    def _cfg_con_rutas_branding(cfg):
        out = dict(cfg or {})
        for k_rel, k_abs in (("logo_empresa_ruta", "_logo_abs"), ("firma_empleador_ruta", "_firma_abs")):
            rel = str(out.get(k_rel) or "").strip().lstrip("/\\")
            if rel:
                cand = os.path.normpath(os.path.join(app.static_folder, rel))
                base = os.path.normpath(app.static_folder)
                if cand.startswith(base) and os.path.isfile(cand):
                    out[k_abs] = cand
        return out

    @app.route("/api/planilla/config/archivo", methods=["POST"])
    def api_planilla_subir_branding():
        """Sube y normaliza en PNG el logo de la empresa o la firma digitalizada del empleador para las boletas PDF."""
        _, err = _exigir("gestionar")
        if err:
            return err
        tipo = str(request.form.get("tipo") or "").strip().lower()
        if tipo not in ("logo", "firma"):
            return jsonify({"error": "Tipo de archivo no válido (logo o firma)."}), 400
        f = request.files.get("archivo")
        if not f or not f.filename:
            return jsonify({"error": "Selecciona una imagen (PNG, JPG o WEBP)."}), 400

        ext = os.path.splitext(f.filename)[1].lower()
        if ext not in (".png", ".jpg", ".jpeg", ".webp"):
            return jsonify({"error": "Formato no permitido. Usa PNG, JPG o WEBP."}), 400

        raw = f.read()
        if not raw or len(raw) > 4 * 1024 * 1024:
            return jsonify({"error": "La imagen está vacía o supera el límite de 4 MB."}), 400

        clave = "logo_empresa_ruta" if tipo == "logo" else "firma_empleador_ruta"
        carpeta = _branding_dir()
        ts = _ahora_lima().strftime("%Y%m%d%H%M%S")
        fname = f"{tipo}_{ts}.png"
        abs_dest = os.path.join(carpeta, fname)

        # Normalizar a PNG con Pillow (preserva transparencia y evita errores en ReportLab con WebP/CMYK)
        try:
            from PIL import Image
            img = Image.open(BytesIO(raw))
            if img.mode not in ("RGBA", "RGB"):
                img = img.convert("RGBA")
            # Redimensionar si es enorme para mantener PDFs livianos y nítidos
            max_side = 900
            if max(img.size) > max_side:
                img.thumbnail((max_side, max_side))
            img.save(abs_dest, format="PNG", optimize=True)
        except ImportError:
            if ext == ".webp":
                return jsonify({"error": "Usa PNG o JPG (Pillow no disponible para convertir WEBP)."}), 400
            fname = f"{tipo}_{ts}{ext}"
            abs_dest = os.path.join(carpeta, fname)
            with open(abs_dest, "wb") as fp:
                fp.write(raw)
        except Exception as exc:
            return jsonify({"error": f"No se pudo leer la imagen subida: {exc}"}), 400

        # Eliminar archivo anterior si existía
        row = PlanillaConfig.query.get(clave)
        prev_rel = (row.valor or "").strip() if row else ""
        if prev_rel:
            try:
                prev_abs = os.path.normpath(os.path.join(app.static_folder, prev_rel.lstrip("/\\")))
                if prev_abs.startswith(os.path.normpath(carpeta)) and os.path.isfile(prev_abs):
                    os.remove(prev_abs)
            except Exception:
                pass

        rel_nueva = f"uploads/planilla_branding/{fname}"
        if row:
            row.valor = rel_nueva
        else:
            db.session.add(PlanillaConfig(clave=clave, valor=rel_nueva))
        db.session.commit()

        lbl = "Logo de la empresa" if tipo == "logo" else "Firma del empleador"
        return jsonify({
            "ok": True,
            "url": f"/static/{rel_nueva}",
            "config": _leer_config(),
            "mensaje": f"{lbl} guardado correctamente. Ya aparecerá en todas las boletas PDF.",
        })

    @app.route("/api/planilla/config/archivo/<tipo>", methods=["DELETE"])
    def api_planilla_eliminar_branding(tipo):
        """Elimina el logo de la empresa o la firma del empleador."""
        _, err = _exigir("gestionar")
        if err:
            return err
        tipo = str(tipo or "").strip().lower()
        if tipo not in ("logo", "firma"):
            return jsonify({"error": "Tipo no válido (logo o firma)."}), 400
        clave = "logo_empresa_ruta" if tipo == "logo" else "firma_empleador_ruta"
        carpeta = _branding_dir()
        row = PlanillaConfig.query.get(clave)
        if row and row.valor:
            try:
                prev_abs = os.path.normpath(os.path.join(app.static_folder, row.valor.lstrip("/\\")))
                if prev_abs.startswith(os.path.normpath(carpeta)) and os.path.isfile(prev_abs):
                    os.remove(prev_abs)
            except Exception:
                pass
            row.valor = ""
            db.session.commit()
        lbl = "Logo de la empresa" if tipo == "logo" else "Firma del empleador"
        return jsonify({"ok": True, "config": _leer_config(), "mensaje": f"{lbl} eliminado."})

    # =========================================================================
    # 2. PERIODOS DE PLANILLA (LISTAR, GENERAR / SINCRONIZAR, CERRAR, REABRIR)
    # =========================================================================
    def _listar_periodos_resumen():
        periodos = PlanillaPeriodo.query.order_by(PlanillaPeriodo.anio.desc(), PlanillaPeriodo.mes.desc()).all()
        if not periodos:
            return []
        stats_map = {}
        try:
            rows = db.session.execute(text("""
                SELECT periodo_id,
                       COUNT(*),
                       COALESCE(SUM(total_ingresos), 0),
                       COALESCE(SUM(total_descuentos), 0),
                       COALESCE(SUM(neto_fin_mes), 0),
                       COALESCE(SUM(pago_cuenta_vacaciones), 0),
                       COALESCE(SUM(essalud_empleador), 0),
                       COALESCE(SUM(pasajes + viaticos), 0),
                       COALESCE(SUM(CASE WHEN dias_vacaciones > 0 THEN 1 ELSE 0 END), 0)
                FROM planilla_detalle
                GROUP BY periodo_id
            """)).fetchall()
            for r in rows:
                stats_map[int(r[0])] = r[1:]
        except Exception:
            db.session.rollback()
        salida = []
        for p in periodos:
            st = stats_map.get(p.id, (0, 0, 0, 0, 0, 0, 0, 0))
            salida.append({
                "id": p.id,
                "anio": p.anio,
                "mes": p.mes,
                "nombre": p.nombre,
                "fecha_inicio": p.fecha_inicio.isoformat(),
                "fecha_fin": p.fecha_fin.isoformat(),
                "estado": p.estado,
                "vac_regularidad_min": int(p.vac_regularidad_min or 1),
                "creado_por": p.creado_por or "",
                "cerrado_por": p.cerrado_por or "",
                "cerrado_en": p.cerrado_en.strftime("%d/%m/%Y %H:%M") if p.cerrado_en else "",
                "trabajadores": int(st[0] or 0),
                "total_ingresos": _r2(st[1]),
                "total_descuentos": _r2(st[2]),
                "neto_fin_mes": _r2(st[3]),
                "neto_vacaciones": _r2(st[4]),
                "essalud": _r2(st[5]),
                "movilidad": _r2(st[6]),
                "con_vacaciones": int(st[7] or 0),
            })
        return salida

    def _armar_detalle_periodo(per, cfg):
        filas = PlanillaDetalle.query.filter_by(periodo_id=per.id).order_by(
            PlanillaDetalle.apellidos_nombres.asc()
        ).all()
        items = [_det_to_dict(d) for d in filas]

        tot = {
            "trabajadores": len(items),
            "sueldo_basico": _r2(sum(x["sueldo_basico"] for x in items)),
            "sueldo_proporcional": _r2(sum(x["sueldo_proporcional"] for x in items)),
            "dm_monto": _r2(sum(x["dm_monto"] for x in items)),
            "asig_familiar": _r2(sum(x["asig_familiar"] for x in items)),
            "horas_extras": _r2(sum(x["he_25_monto"] + x["he_35_monto"] for x in items)),
            "feriados_monto": _r2(sum(x["feriados_monto"] for x in items)),
            "domingos_monto": _r2(sum(x["domingos_monto"] for x in items)),
            "domingos_feriados": _r2(sum(x["domingos_feriados_monto"] for x in items)),
            "desc_dominical": _r2(sum(x["desc_dominical"] for x in items)),
            "vacaciones_bruto": _r2(sum(x["vacaciones_bruto"] for x in items)),
            "vac_neto_adelanto": _r2(sum(x["vac_neto_adelanto"] for x in items)),
            "bonos": _r2(sum(x["bono_gerencia"] for x in items)),
            "pasajes": _r2(sum(x["pasajes"] for x in items)),
            "viaticos": _r2(sum(x["viaticos"] for x in items)),
            "regularizacion_movilidad": _r2(sum(x["regularizacion_movilidad"] for x in items)),
            "total_movilidad": _r2(sum(x["total_movilidad"] for x in items)),
            "con_movilidad": sum(1 for x in items if abs(x["total_movilidad"]) > 0.005 or x["pasajes"] > 0 or x["viaticos"] > 0 or abs(x["regularizacion_movilidad"]) > 0.005),
            "base_afecta": _r2(sum(x["base_afecta"] for x in items)),
            "total_ingresos": _r2(sum(x["total_ingresos"] for x in items)),
            "onp": _r2(sum(x["onp_monto"] for x in items)),
            "afp_total": _r2(sum(x["afp_fondo"] + x["afp_seguro"] + x["afp_comision"] for x in items)),
            "renta_5ta": _r2(sum(x["renta_5ta"] for x in items)),
            "desc_equipos": _r2(sum(x["desc_equipos_moviles"] for x in items)),
            "total_descuentos": _r2(sum(x["total_descuentos"] for x in items)),
            "neto_total": _r2(sum(x["neto_total"] for x in items)),
            "pago_cuenta_vac": _r2(sum(x["pago_cuenta_vacaciones"] for x in items)),
            "neto_fin_mes": _r2(sum(x["neto_fin_mes"] for x in items)),
            "essalud": _r2(sum(x["essalud_empleador"] for x in items)),
            "costo_total_empresa": _r2(sum(x["total_ingresos"] + x["essalud_empleador"] for x in items)),
            "con_vacaciones": sum(1 for x in items if x["dias_vacaciones"] > 0 or x["dias_venta_vac"] > 0),
            "con_bono": sum(1 for x in items if x["bono_gerencia"] > 0),
            "total_oficina": sum(1 for x in items if x["modalidad_asistencia"] == "OFICINA"),
            "total_campo": sum(1 for x in items if x["modalidad_asistencia"] != "OFICINA"),
            "ca_desc_tard_sug": _r2(sum(x["ca_desc_tard_sug"] for x in items if x["modalidad_asistencia"] == "OFICINA")),
            "ca_desc_perm_deuda_sug": _r2(sum(x["ca_desc_perm_deuda_sug"] for x in items if x["modalidad_asistencia"] == "OFICINA")),
            "ca_neto_simulado": _r2(sum(x["ca_neto_simulado"] for x in items)),
            "ca_diferencia_neto": _r2(sum(x["ca_diferencia_neto"] for x in items if x["modalidad_asistencia"] == "OFICINA")),
            "ca_con_impacto": sum(
                1 for x in items
                if x["modalidad_asistencia"] == "OFICINA" and (
                    (x["ca_min_tardanza"] + x["ca_min_salida_antes"] + x["ca_min_permiso_sg"] + x["ca_min_deuda_vencida"] + x["ca_min_compensados"]) > 0
                    or x["ca_he_25_sug"] > 0 or x["ca_he_35_sug"] > 0 or abs(x["ca_diferencia_neto"]) > 0.005
                )
            ),
        }

        areas_u = sorted({x["area"] for x in items if x["area"]})
        bancos_u = sorted({x["banco"] for x in items if x["banco"]})

        vac_detalle = []
        etiquetas_6m = []
        ym_6m = []
        if tot["con_vacaciones"] > 0:
            proms_6m, etiquetas_6m, ym_6m = _promedios_6_meses(per.anio, per.mes, min_meses_regularidad=per.vac_regularidad_min)
            for x in items:
                if x["dias_vacaciones"] > 0 or x["dias_venta_vac"] > 0:
                    pr = proms_6m.get(x["empleado_id"]) or {}
                    vac_detalle.append({
                        **x,
                        "meses_df_con_monto": pr.get("meses_df", 0),
                        "meses_he_con_monto": pr.get("meses_he", 0),
                        "detalle_6m": pr.get("detalle_meses", {}),
                    })

        return {
            "ok": True,
            "periodo": {
                "id": per.id,
                "anio": per.anio,
                "mes": per.mes,
                "nombre": per.nombre,
                "fecha_inicio": per.fecha_inicio.isoformat(),
                "fecha_fin": per.fecha_fin.isoformat(),
                "estado": per.estado,
                "vac_regularidad_min": int(per.vac_regularidad_min or 1),
                "creado_por": per.creado_por or "",
                "cerrado_por": per.cerrado_por or "",
                "cerrado_en": per.cerrado_en.strftime("%d/%m/%Y %H:%M") if per.cerrado_en else "",
            },
            "config": cfg,
            "totales": tot,
            "areas": areas_u,
            "bancos": bancos_u,
            "etiquetas_6m": etiquetas_6m,
            "ym_6m": [f"{y}-{m:02d}" for y, m in ym_6m],
            "items": items,
            "vacaciones": vac_detalle,
        }

    @app.route("/api/planilla/bootstrap", methods=["GET"])
    def api_planilla_bootstrap():
        """Carga inicial en 1 sola petición: configuración + lista de periodos + detalle del periodo activo."""
        _, err = _exigir("ver")
        if err:
            return err
        cfg = _leer_config()
        periodos = _listar_periodos_resumen()
        pid_req = request.args.get("periodo_id", type=int)
        per_obj = None
        if pid_req:
            per_obj = PlanillaPeriodo.query.get(pid_req)
        elif periodos:
            per_obj = PlanillaPeriodo.query.get(periodos[0]["id"])
        detalle = _armar_detalle_periodo(per_obj, cfg) if per_obj else None
        return jsonify({
            "ok": True,
            "config": cfg,
            "periodos": periodos,
            "periodo_id": per_obj.id if per_obj else None,
            "detalle": detalle,
        })

    @app.route("/api/planilla/periodos", methods=["GET"])
    def api_planilla_periodos():
        _, err = _exigir("ver")
        if err:
            return err
        return jsonify({"ok": True, "periodos": _listar_periodos_resumen()})

    @app.route("/api/planilla/generar", methods=["POST"])
    def api_planilla_generar():
        """
        Crea o recalcula (si sigue en BORRADOR) la planilla mensual del periodo (anio, mes):
        - Jala automáticamente empleados activos/cesados en el ciclo
        - Lee asistencias 26->25 (incluyendo pasajes/viáticos de campo y Control de Asistencia)
        - Calcula promedios 6 meses previos para Vacaciones (Dom/Fer + HE)
        - Jala cuotas pendientes de descuentos de Equipos Móviles
        - Conserva bonos manuales / ajustes ya digitados por RRHH si el periodo ya existía en BORRADOR
        """
        u, err = _exigir("gestionar")
        if err:
            return err
        data = request.get_json(silent=True) or {}
        hoy = _ahora_lima().date()
        anio = int(data.get("anio") or hoy.year)
        mes = int(data.get("mes") or hoy.month)
        if not (2020 <= anio <= 2040 and 1 <= mes <= 12):
            return jsonify({"error": "Año o mes no válido."}), 400

        cfg = _leer_config()
        f_ini_def, f_fin_def = _rango_ciclo_26_25(anio, mes)
        f_ini = _parse_date(data.get("fecha_inicio")) or f_ini_def
        f_fin = _parse_date(data.get("fecha_fin")) or f_fin_def
        vac_min = int(data.get("vac_regularidad_min") or cfg["vac_regularidad_min_meses"])

        per = PlanillaPeriodo.query.filter_by(anio=anio, mes=mes).first()
        if per and per.estado == "CERRADA":
            return jsonify({"error": f"La planilla de {per.nombre} está CERRADA. Reábrela primero si necesitas recalcularla."}), 409

        # Recolectar insumos de lectura ANTES de iniciar la transacción de escritura
        asist_map = _recolectar_asistencias_periodo(f_ini, f_fin)
        proms_6m, _, _ = _promedios_6_meses(anio, mes, min_meses_regularidad=vac_min)

        if not per:
            per = PlanillaPeriodo(
                anio=anio,
                mes=mes,
                nombre=f"{MESES_ES[mes - 1]} {anio}",
                fecha_inicio=f_ini,
                fecha_fin=f_fin,
                estado="BORRADOR",
                vac_regularidad_min=vac_min,
                creado_por=getattr(u, "user", "RRHH"),
            )
            db.session.add(per)
            db.session.commit()
        else:
            per.fecha_inicio = f_ini
            per.fecha_fin = f_fin
            per.vac_regularidad_min = vac_min
            db.session.commit()

        eq_desc_map = _recolectar_descuentos_equipos(per.id)

        # Limpiar cuotas borrador anteriores de este periodo para regenerarlas limpio
        PlanillaDescuentoCuota.query.filter_by(periodo_id=per.id).delete()

        # Empleados vigentes durante el ciclo (activos o cesados dentro/después del inicio del ciclo)
        empleados = Empleado.query.order_by(Empleado.apellidos.asc(), Empleado.nombres.asc()).all()
        ids = [e.id_empleado for e in empleados]
        rems = {r.empleado_id: r for r in Remuneracion.query.filter(Remuneracion.empleado_id.in_(ids)).all()} if ids else {}
        perfiles = {p.empleado_id: p for p in EmpleadoPlanillaPerfil.query.filter(EmpleadoPlanillaPerfil.empleado_id.in_(ids)).all()} if ids else {}
        bancos = {b.empleado_id: b for b in DatosBancarios.query.filter(DatosBancarios.empleado_id.in_(ids)).all()} if ids else {}
        existentes = {d.empleado_id: d for d in PlanillaDetalle.query.filter_by(periodo_id=per.id).all()}

        rmv = float(cfg["rmv"])
        edad_exon = int(cfg["edad_exon_seguro"])
        procesados = 0

        for emp in empleados:
            est = str(emp.estado or "ACTIVO").strip().upper()
            # Excluir empleados cesados antes del inicio del ciclo que no tienen ninguna asistencia en el ciclo
            if emp.fecha_cese and emp.fecha_cese < f_ini and emp.id_empleado not in asist_map:
                continue
            if est in ("CESADO", "INACTIVO", "RENUNCIO") and not emp.fecha_cese and emp.id_empleado not in asist_map:
                continue
            if emp.fecha_ingreso and emp.fecha_ingreso > f_fin:
                continue

            rem = rems.get(emp.id_empleado)
            pplan = perfiles.get(emp.id_empleado)
            ban = bancos.get(emp.id_empleado)
            asist = asist_map.get(emp.id_empleado) or {}
            prom = proms_6m.get(emp.id_empleado) or {}
            eq_d = eq_desc_map.get(emp.id_empleado)

            nombre_full = f"{emp.apellidos or ''} {emp.nombres or ''}".strip() if emp.apellidos else (emp.nombres or f"Empleado {emp.id_empleado}")

            # Días base del periodo (30 si estuvo todo el ciclo; prorrateo por ingreso o cese en medio del ciclo)
            dias_base = 30
            if emp.fecha_ingreso and emp.fecha_ingreso > f_ini:
                dias_base = max(1, min(30, (f_fin - emp.fecha_ingreso).days + 1))
            if emp.fecha_cese and f_ini <= emp.fecha_cese < f_fin:
                ini_ef = max(f_ini, emp.fecha_ingreso) if emp.fecha_ingreso else f_ini
                dias_base = max(1, min(30, (emp.fecha_cese - ini_ef).days + 1))

            edad = _edad_en_fecha(emp.fecha_nacimiento, f_fin)
            exon_seg = bool(pplan.exonerado_seguro_afp) if pplan else False
            if edad is not None and edad >= edad_exon:
                exon_seg = True

            sueldo_bas = _to_float(rem.sueldo_basico if rem else 0.0)
            asig_fam_db = _to_float(rem.asignacion_familiar if rem else 0.0)
            tiene_af = (pplan.tiene_asignacion_familiar if pplan else False) or (asig_fam_db > 0)
            asig_fam = asig_fam_db if asig_fam_db > 0 else (_r2(rmv * 0.10) if tiene_af else 0.0)
            bono_fijo = _to_float(rem.bonificacion if rem else 0.0)

            det = existentes.get(emp.id_empleado)
            es_nuevo = det is None
            if es_nuevo:
                det = PlanillaDetalle(periodo_id=per.id, empleado_id=emp.id_empleado)
                db.session.add(det)

            det.dni = emp.dni or ""
            det.apellidos_nombres = nombre_full
            det.area = emp.area or ""
            det.cargo = emp.cargo or ""
            # Resolver modalidad: OFICINA (Control de Asistencia) vs CAMPO (solo Asistencias de supervisor)
            mod_pref = str(getattr(pplan, "modalidad_asistencia", "AUTO") or "AUTO").strip().upper() if pplan else "AUTO"
            if mod_pref in ("OFICINA", "CAMPO"):
                modalidad = mod_pref
            else:
                area_up = str(emp.area or "").strip().upper()
                modalidad = "OFICINA" if ("ADMIN" in area_up or bool(asist.get("tiene_ca"))) else "CAMPO"
            det.modalidad_asistencia = modalidad
            det.fecha_ingreso = emp.fecha_ingreso
            det.fecha_cese = emp.fecha_cese
            det.regimen_pension = (pplan.regimen_pension if pplan else "ONP") or "ONP"
            det.tipo_comision = (pplan.tipo_comision if pplan else "MIXTA") or "MIXTA"
            det.cuspp = (pplan.cuspp if pplan else "") or ""
            det.exonerado_seguro_afp = exon_seg
            det.banco = (ban.banco if ban else "") or ""
            det.numero_cuenta = (ban.numero_cuenta if ban else "") or ""
            det.cci = (ban.cci if ban else "") or ""

            det.dias_base = dias_base
            det.dias_asistidos = int(asist.get("asistidos") or 0)
            det.dias_vacaciones = int(asist.get("vacaciones") or 0)
            det.dias_dm = int(asist.get("dm") or 0)
            det.dias_lic_goce = int(asist.get("lic_goce") or 0)
            det.dias_faltas = int(asist.get("faltas") or 0)
            det.dias_faltas_injust = int(asist.get("faltas_injust") or 0)
            det.dias_tardanza = int(asist.get("tardanzas") or 0)
            det.minutos_tardanza = int(asist.get("min_tardanza") or 0) if modalidad == "OFICINA" else 0
            det.domingos_trab = int(asist.get("domingos") or 0)
            det.feriados_trab = int(asist.get("feriados") or 0)
            det.vac_pagada_adelantado = bool(int(cfg.get("descontar_cta_vacaciones_en_neto", 0)))

            # Snapshot de Control de Asistencia (SOLO aplica a personal OFICINA; personal CAMPO se rige 100% por Asistencias de supervisor)
            if modalidad == "OFICINA":
                det.ca_min_tardanza = int(asist.get("min_tardanza") or 0)
                det.ca_min_salida_antes = int(asist.get("min_salida_antes") or 0)
                det.ca_min_permiso_sg = int(asist.get("min_permiso_sg") or 0)
                det.ca_min_deuda_vencida = int(asist.get("min_deuda_vencida") or 0)
                det.ca_min_compensados = int(asist.get("min_compensados") or 0)
                det.ca_he_25_sug = _r2(asist.get("he_25_sug") or 0.0)
                det.ca_he_35_sug = _r2(asist.get("he_35_sug") or 0.0)
            else:
                det.ca_min_tardanza = 0
                det.ca_min_salida_antes = 0
                det.ca_min_permiso_sg = 0
                det.ca_min_deuda_vencida = 0
                det.ca_min_compensados = 0
                det.ca_he_25_sug = 0.0
                det.ca_he_35_sug = 0.0

            det.sueldo_basico = sueldo_bas
            det.asig_familiar = asig_fam
            if es_nuevo:
                det.bono_gerencia = bono_fijo
                det.eps_monto = _to_float(pplan.eps_mensual if pplan else 0.0)
                if pplan and _to_float(pplan.retencion_judicial_fija) > 0:
                    det.retencion_judicial = _to_float(pplan.retencion_judicial_fija)

            # Aplicar automáticamente reglas de Control de Asistencia SOLO a personal OFICINA y si sus interruptores están activados
            if modalidad == "OFICINA":
                vh_bas = (sueldo_bas / 240.0) if sueldo_bas > 0 else 0.0
                ca_t_on = bool(int(cfg.get("ca_aplicar_tardanzas", 0)))
                ca_pd_on = bool(int(cfg.get("ca_aplicar_permisos_deuda", 0)))
                ca_he_on = bool(int(cfg.get("ca_aplicar_he_banco", 0)))
                if ca_t_on or ca_pd_on:
                    min_desc_auto = (det.ca_min_tardanza + det.ca_min_salida_antes) if ca_t_on else 0
                    min_desc_auto += (det.ca_min_permiso_sg + det.ca_min_deuda_vencida) if ca_pd_on else 0
                    det.desc_tardanzas = _r2(vh_bas * (min_desc_auto / 60.0)) if min_desc_auto > 0 else 0.0
                if ca_he_on:
                    det.horas_he_25 = det.ca_he_25_sug
                    det.horas_he_35 = det.ca_he_35_sug

            det.pasajes = _r2(asist.get("pasajes") or 0.0)
            det.viaticos = _r2(asist.get("viaticos") or 0.0)
            det.dias_pasajes = int(asist.get("dias_pasajes") or 0)
            det.dias_viaticos = int(asist.get("dias_viaticos") or 0)
            rutas_auto = ", ".join(asist.get("rutas") or [])[:295]
            if rutas_auto and (es_nuevo or not (det.rutas_movilidad or "").strip()):
                det.rutas_movilidad = rutas_auto
            det.prom_dom_fer_6m = _r2(prom.get("prom_df") or 0.0)
            det.prom_he_6m = _r2(prom.get("prom_he") or 0.0)

            # Descuentos de Equipos Móviles (cuotas automáticas)
            if eq_d:
                det.desc_equipos_moviles = eq_d["total"]
                det.desc_equipos_detalle = " | ".join(eq_d["etiquetas"])[:295]
                for c_item in eq_d["cuotas"]:
                    db.session.add(PlanillaDescuentoCuota(
                        periodo_id=per.id,
                        empleado_id=emp.id_empleado,
                        incidencia_id=c_item["incidencia_id"],
                        codigo_incidencia=c_item["codigo"],
                        cuota_num=c_item["cuota_num"],
                        cuotas_total=c_item["cuotas_total"],
                        monto_cuota=c_item["monto_cuota"],
                        estado="EN_BORRADOR",
                    ))
            else:
                det.desc_equipos_moviles = 0.0
                det.desc_equipos_detalle = ""

            _recalcular_fila(det, cfg, anio, mes, aplica_renta_5ta=(pplan.aplica_renta_5ta if pplan is not None else True))
            procesados += 1

        db.session.commit()
        return jsonify({
            "ok": True,
            "periodo_id": per.id,
            "nombre": per.nombre,
            "procesados": procesados,
            "mensaje": f"Planilla de {per.nombre} generada y sincronizada ({procesados} colaboradores).",
        })

    @app.route("/api/planilla/periodos/<int:periodo_id>", methods=["GET"])
    def api_planilla_detalle(periodo_id):
        _, err = _exigir("ver")
        if err:
            return err
        per = PlanillaPeriodo.query.get_or_404(periodo_id)
        cfg = _leer_config()
        return jsonify(_armar_detalle_periodo(per, cfg))

    @app.route("/api/planilla/detalle/<int:det_id>", methods=["PUT"])
    def api_planilla_actualizar_fila(det_id):
        """Permite editar bonos, horas extras, días, domingos/feriados, venta vacacional, adelantos, etc. en vivo."""
        _, err = _exigir("gestionar")
        if err:
            return err
        det = PlanillaDetalle.query.get_or_404(det_id)
        per = PlanillaPeriodo.query.get(det.periodo_id)
        if per and per.estado == "CERRADA":
            return jsonify({"error": "No se puede editar una planilla CERRADA. Reábrela primero."}), 409

        data = request.get_json(silent=True) or {}
        cfg = _leer_config()

        campos_int = (
            "dias_base", "dias_vacaciones", "dias_venta_vac", "dias_dm",
            "dias_subsidio", "dias_lic_goce", "dias_faltas", "dias_faltas_injust",
            "domingos_trab", "feriados_trab",
        )
        for c in campos_int:
            if c in data:
                setattr(det, c, max(0, int(float(data[c] or 0))))

        campos_num = (
            "sueldo_basico", "asig_familiar", "horas_he_25", "horas_he_35",
            "prom_dom_fer_6m", "prom_he_6m", "comisiones", "otros_ingresos_afectos",
            "bono_gerencia", "pasajes", "viaticos", "subsidio_monto", "otros_no_afectos",
            "desc_tardanzas", "desc_equipos_moviles", "adelantos", "eps_monto",
            "retencion_judicial", "otros_descuentos",
        )
        for c in campos_num:
            if c in data:
                setattr(det, c, _r2(max(0.0, _to_float(data[c]))))

        if "domingos_feriados_monto" in data:
            det.domingos_feriados_monto = _r2(max(0.0, _to_float(data["domingos_feriados_monto"])))
            det.dom_fer_manual = bool(data.get("dom_fer_manual", True))
        elif "domingos_trab" in data or "feriados_trab" in data:
            det.dom_fer_manual = False

        if "renta_5ta" in data:
            if data.get("renta_5ta_manual") is False:
                det.renta_5ta_manual = False
            else:
                det.renta_5ta = _r2(max(0.0, _to_float(data["renta_5ta"])))
                det.renta_5ta_manual = True

        if "vac_pagada_adelantado" in data:
            det.vac_pagada_adelantado = bool(data["vac_pagada_adelantado"])
        if "regimen_pension" in data and data["regimen_pension"]:
            det.regimen_pension = str(data["regimen_pension"]).strip().upper()
        if "tipo_comision" in data and data["tipo_comision"]:
            det.tipo_comision = str(data["tipo_comision"]).strip().upper()
        if "exonerado_seguro_afp" in data:
            det.exonerado_seguro_afp = bool(data["exonerado_seguro_afp"])
        if "modalidad_asistencia" in data and str(data["modalidad_asistencia"]).strip().upper() in ("OFICINA", "CAMPO"):
            nueva_mod = str(data["modalidad_asistencia"]).strip().upper()
            det.modalidad_asistencia = nueva_mod
            # Persistir la modalidad elegida en el perfil del empleado para futuros periodos
            pplan_m = EmpleadoPlanillaPerfil.query.filter_by(empleado_id=det.empleado_id).first()
            if pplan_m:
                pplan_m.modalidad_asistencia = nueva_mod
            else:
                db.session.add(EmpleadoPlanillaPerfil(
                    empleado_id=det.empleado_id,
                    regimen_pension=det.regimen_pension or "ONP",
                    tipo_comision=det.tipo_comision or "MIXTA",
                    modalidad_asistencia=nueva_mod,
                ))
        if "regularizacion_movilidad" in data:
            det.regularizacion_movilidad = _r2(_to_float(data["regularizacion_movilidad"]))
        if "obs_movilidad" in data:
            det.obs_movilidad = str(data["obs_movilidad"] or "").strip()[:295]
        if "rutas_movilidad" in data:
            det.rutas_movilidad = str(data["rutas_movilidad"] or "").strip()[:295]
        if "observaciones" in data:
            det.observaciones = str(data["observaciones"] or "").strip()[:395]

        hoy_l = _ahora_lima()
        _recalcular_fila(det, cfg, per.anio if per else hoy_l.year, per.mes if per else hoy_l.month)
        db.session.commit()
        return jsonify({"ok": True, "item": _det_to_dict(det)})

    @app.route("/api/planilla/periodos/<int:periodo_id>/aplicar_control_asistencia", methods=["POST"])
    def api_planilla_aplicar_ca(periodo_id):
        """Aplica (o revierte) los montos/horas sugeridos por Control de Asistencia sobre 1 colaborador o toda la planilla."""
        _, err = _exigir("gestionar")
        if err:
            return err
        per = PlanillaPeriodo.query.get_or_404(periodo_id)
        if per.estado == "CERRADA":
            return jsonify({"error": "No se puede modificar una planilla CERRADA. Reábrela primero."}), 409

        data = request.get_json(silent=True) or {}
        det_id = data.get("det_id")
        modo = str(data.get("modo") or "todo").strip().lower()
        if modo not in ("todo", "descuentos", "he", "limpiar"):
            return jsonify({"error": "Modo no válido (todo, descuentos, he, limpiar)."}), 400

        cfg = _leer_config()
        q = PlanillaDetalle.query.filter_by(periodo_id=per.id)
        if det_id:
            q = q.filter_by(id=int(det_id))
        filas = q.all()
        if det_id and not filas:
            return jsonify({"error": "Fila de planilla no encontrada."}), 404

        perfiles = {p.empleado_id: p for p in EmpleadoPlanillaPerfil.query.all()}
        aplicados = 0
        for det in filas:
            # En aplicación masiva, jamás tocar a personal de CAMPO (se liquidan solo con Asistencias del supervisor)
            if not det_id and str(det.modalidad_asistencia or "CAMPO").strip().upper() != "OFICINA":
                continue
            tiene_desc_ca = (_r2(det.ca_desc_tard_sug) + _r2(det.ca_desc_perm_deuda_sug)) > 0
            tiene_he_ca = (_to_float(det.ca_he_25_sug) + _to_float(det.ca_he_35_sug)) > 0
            cambio = False

            if modo == "limpiar":
                if _to_float(det.desc_tardanzas) > 0 or _to_float(det.horas_he_25) > 0 or _to_float(det.horas_he_35) > 0:
                    det.desc_tardanzas = 0.0
                    det.horas_he_25 = 0.0
                    det.horas_he_35 = 0.0
                    cambio = True
            else:
                if modo in ("todo", "descuentos") and (tiene_desc_ca or det_id):
                    nuevo_desc = _r2(_to_float(det.ca_desc_tard_sug) + _to_float(det.ca_desc_perm_deuda_sug))
                    if _r2(det.desc_tardanzas) != nuevo_desc:
                        det.desc_tardanzas = nuevo_desc
                        cambio = True
                if modo in ("todo", "he") and (tiene_he_ca or det_id):
                    nh25 = _r2(det.ca_he_25_sug)
                    nh35 = _r2(det.ca_he_35_sug)
                    if _r2(det.horas_he_25) != nh25 or _r2(det.horas_he_35) != nh35:
                        det.horas_he_25 = nh25
                        det.horas_he_35 = nh35
                        cambio = True

            if cambio or det_id:
                pplan = perfiles.get(det.empleado_id)
                _recalcular_fila(det, cfg, per.anio, per.mes, aplica_renta_5ta=(pplan.aplica_renta_5ta if pplan is not None else True))
                aplicados += 1

        db.session.commit()
        etq_modo = {
            "todo": "Descuentos y Horas Extras de Control de Asistencia aplicados",
            "descuentos": "Descuentos de Tardanzas / Permisos / Deuda aplicados",
            "he": "Horas Extras netas (25% / 35%) de Control de Asistencia aplicadas",
            "limpiar": "Descuentos por tardanzas/permisos y HE revertidos a 0",
        }[modo]
        return jsonify({
            "ok": True,
            "aplicados": aplicados,
            "mensaje": f"{etq_modo} en {aplicados} colaborador(es).",
        })

    @app.route("/api/planilla/periodos/<int:periodo_id>/bonos_masivos", methods=["POST"])
    def api_planilla_bonos_masivos(periodo_id):
        """Guarda y recalcula en lote Bonos de Gerencia, Adelantos, Otros Descuentos y Observaciones en una sola planilla."""
        _, err = _exigir("gestionar")
        if err:
            return err
        per = PlanillaPeriodo.query.get_or_404(periodo_id)
        if per.estado == "CERRADA":
            return jsonify({"error": "No se puede modificar una planilla CERRADA. Reábrela primero."}), 409

        data = request.get_json(silent=True) or {}
        items_in = data.get("items") or []
        if not isinstance(items_in, list) or not items_in:
            return jsonify({"error": "No se recibieron cambios para guardar."}), 400

        cfg = _leer_config()
        filas_map = {d.id: d for d in PlanillaDetalle.query.filter_by(periodo_id=per.id).all()}
        perfiles = {p.empleado_id: p for p in EmpleadoPlanillaPerfil.query.all()}

        actualizados = 0
        for row in items_in:
            did = row.get("det_id") or row.get("id")
            if not did:
                continue
            det = filas_map.get(int(did))
            if not det:
                continue
            cambio = False
            if "bono_gerencia" in row:
                nb = _r2(max(0.0, _to_float(row["bono_gerencia"])))
                if _r2(det.bono_gerencia) != nb:
                    det.bono_gerencia = nb
                    cambio = True
            if "adelantos" in row:
                na = _r2(max(0.0, _to_float(row["adelantos"])))
                if _r2(det.adelantos) != na:
                    det.adelantos = na
                    cambio = True
            if "otros_descuentos" in row:
                no = _r2(max(0.0, _to_float(row["otros_descuentos"])))
                if _r2(det.otros_descuentos) != no:
                    det.otros_descuentos = no
                    cambio = True
            if "observaciones" in row:
                obs = str(row["observaciones"] or "").strip()[:395]
                if (det.observaciones or "") != obs:
                    det.observaciones = obs
                    cambio = True

            if cambio:
                pplan = perfiles.get(det.empleado_id)
                _recalcular_fila(det, cfg, per.anio, per.mes, aplica_renta_5ta=(pplan.aplica_renta_5ta if pplan is not None else True))
                actualizados += 1

        db.session.commit()
        return jsonify({
            "ok": True,
            "actualizados": actualizados,
            "mensaje": f"Se actualizaron y recalcularon {actualizados} colaborador(es) en la planilla." if actualizados else "No hubo cambios pendientes por guardar.",
        })

    @app.route("/api/planilla/periodos/<int:periodo_id>/movilidad_masiva", methods=["POST"])
    def api_planilla_movilidad_masiva(periodo_id):
        """Guarda en lote Pasajes, Viáticos, Regularizaciones, Rutas y Observaciones de Movilidad (pago aparte)."""
        _, err = _exigir("gestionar")
        if err:
            return err
        per = PlanillaPeriodo.query.get_or_404(periodo_id)
        if per.estado == "CERRADA":
            return jsonify({"error": "No se puede modificar una planilla CERRADA. Reábrela primero."}), 409

        data = request.get_json(silent=True) or {}
        items_in = data.get("items") or []
        if not isinstance(items_in, list) or not items_in:
            return jsonify({"error": "No se recibieron cambios de pasajes o viáticos."}), 400

        cfg = _leer_config()
        filas_map = {d.id: d for d in PlanillaDetalle.query.filter_by(periodo_id=per.id).all()}
        perfiles = {p.empleado_id: p for p in EmpleadoPlanillaPerfil.query.all()}
        actualizados = 0
        for row in items_in:
            did = row.get("det_id") or row.get("id")
            if not did:
                continue
            det = filas_map.get(int(did))
            if not det:
                continue
            cambio = False
            if "pasajes" in row:
                np = _r2(max(0.0, _to_float(row["pasajes"])))
                if _r2(det.pasajes) != np:
                    det.pasajes = np
                    cambio = True
            if "viaticos" in row:
                nv = _r2(max(0.0, _to_float(row["viaticos"])))
                if _r2(det.viaticos) != nv:
                    det.viaticos = nv
                    cambio = True
            if "regularizacion_movilidad" in row:
                nr = _r2(_to_float(row["regularizacion_movilidad"]))
                if _r2(det.regularizacion_movilidad) != nr:
                    det.regularizacion_movilidad = nr
                    cambio = True
            if "rutas_movilidad" in row:
                rt = str(row["rutas_movilidad"] or "").strip()[:295]
                if (det.rutas_movilidad or "") != rt:
                    det.rutas_movilidad = rt
                    cambio = True
            if "obs_movilidad" in row:
                ob = str(row["obs_movilidad"] or "").strip()[:295]
                if (det.obs_movilidad or "") != ob:
                    det.obs_movilidad = ob
                    cambio = True
            if cambio:
                pplan = perfiles.get(det.empleado_id)
                _recalcular_fila(det, cfg, per.anio, per.mes, aplica_renta_5ta=(pplan.aplica_renta_5ta if pplan is not None else True))
                actualizados += 1

        db.session.commit()
        return jsonify({
            "ok": True,
            "actualizados": actualizados,
            "mensaje": f"Planilla de Pasajes y Viáticos actualizada en {actualizados} colaborador(es)." if actualizados else "No hubo cambios pendientes.",
        })

    @app.route("/api/planilla/periodos/<int:periodo_id>/estado", methods=["POST"])
    def api_planilla_cambiar_estado(periodo_id):
        """Cierra o reabre una planilla mensual; al cerrar aplica definitivamente las cuotas de Equipos Móviles."""
        u, err = _exigir("cerrar")
        if err:
            return err
        per = PlanillaPeriodo.query.get_or_404(periodo_id)
        data = request.get_json(silent=True) or {}
        nuevo = str(data.get("estado") or "").strip().upper()
        if nuevo not in ("CERRADA", "BORRADOR"):
            return jsonify({"error": "Estado no válido (CERRADA o BORRADOR)."}), 400

        per.estado = nuevo
        if nuevo == "CERRADA":
            per.cerrado_por = getattr(u, "user", "RRHH")
            per.cerrado_en = _ahora_lima()
            # Marcar cuotas como APLICADA y actualizar estado_descuento en em_incidencia
            cuotas = PlanillaDescuentoCuota.query.filter_by(periodo_id=per.id).all()
            for c in cuotas:
                c.estado = "APLICADA"
                try:
                    nuevo_est_inc = "DESCONTADO" if c.cuota_num >= c.cuotas_total else "EN_PLANILLA"
                    db.session.execute(text("""
                        UPDATE em_incidencia
                        SET estado_descuento = :est, fecha_descuento = :f
                        WHERE id = :iid
                    """), {"est": nuevo_est_inc, "f": per.fecha_fin, "iid": c.incidencia_id})
                except Exception:
                    pass
        else:
            cuotas = PlanillaDescuentoCuota.query.filter_by(periodo_id=per.id).all()
            for c in cuotas:
                c.estado = "EN_BORRADOR"
                try:
                    est_prev = "PENDIENTE" if c.cuota_num == 1 else "EN_PLANILLA"
                    db.session.execute(text("""
                        UPDATE em_incidencia SET estado_descuento = :est WHERE id = :iid
                    """), {"est": est_prev, "iid": c.incidencia_id})
                except Exception:
                    pass

        db.session.commit()
        return jsonify({
            "ok": True,
            "estado": per.estado,
            "mensaje": f"Planilla {per.nombre} marcada como {per.estado}.",
        })

    @app.route("/api/planilla/periodos/<int:periodo_id>", methods=["DELETE"])
    def api_planilla_eliminar(periodo_id):
        _, err = _exigir("cerrar")
        if err:
            return err
        per = PlanillaPeriodo.query.get_or_404(periodo_id)
        if per.estado == "CERRADA":
            return jsonify({"error": "No se puede eliminar una planilla CERRADA. Reábrela primero."}), 409
        PlanillaDescuentoCuota.query.filter_by(periodo_id=per.id).delete()
        PlanillaDetalle.query.filter_by(periodo_id=per.id).delete()
        db.session.delete(per)
        db.session.commit()
        return jsonify({"ok": True, "mensaje": f"Borrador de planilla {per.nombre} eliminado."})

    # =========================================================================
    # 3. HISTORIAL VARIABLE 6 MESES (PARA PROMEDIOS VACACIONALES INICIALES)
    # =========================================================================
    @app.route("/api/planilla/historial_variable", methods=["GET", "POST"])
    def api_planilla_historial_variable():
        accion = "gestionar" if request.method == "POST" else "ver"
        _, err = _exigir(accion)
        if err:
            return err

        if request.method == "GET":
            emp_id = request.args.get("empleado_id", type=int)
            q = PlanillaHistorialVariable.query
            if emp_id:
                q = q.filter_by(empleado_id=emp_id)
            rows = q.order_by(PlanillaHistorialVariable.anio.desc(), PlanillaHistorialVariable.mes.desc()).all()
            return jsonify({
                "ok": True,
                "registros": [{
                    "id": r.id,
                    "empleado_id": r.empleado_id,
                    "anio": r.anio,
                    "mes": r.mes,
                    "mes_nombre": f"{MESES_ES[r.mes - 1]} {r.anio}",
                    "domingos_feriados": _r2(r.domingos_feriados),
                    "horas_extras": _r2(r.horas_extras),
                } for r in rows]
            })

        data = request.get_json(silent=True) or {}
        emp_id = int(data.get("empleado_id") or 0)
        anio = int(data.get("anio") or 0)
        mes = int(data.get("mes") or 0)
        if not emp_id or not (2020 <= anio <= 2040) or not (1 <= mes <= 12):
            return jsonify({"error": "Empleado, año y mes son obligatorios."}), 400

        reg = PlanillaHistorialVariable.query.filter_by(empleado_id=emp_id, anio=anio, mes=mes).first()
        if not reg:
            reg = PlanillaHistorialVariable(empleado_id=emp_id, anio=anio, mes=mes)
            db.session.add(reg)
        reg.domingos_feriados = _r2(max(0.0, _to_float(data.get("domingos_feriados"))))
        reg.horas_extras = _r2(max(0.0, _to_float(data.get("horas_extras"))))
        db.session.commit()
        return jsonify({"ok": True, "mensaje": "Historial variable guardado correctamente."})

    # =========================================================================
    # 4. EXPORTACIONES EXCEL (PLANILLA CONTABLE + VACACIONES + PAGO BANCARIO)
    # =========================================================================
    @app.route("/api/planilla/periodos/<int:periodo_id>/exportar_excel", methods=["GET"])
    def api_planilla_exportar_excel(periodo_id):
        _, err = _exigir("ver")
        if err:
            return err
        import openpyxl
        from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
        from openpyxl.utils import get_column_letter

        per = PlanillaPeriodo.query.get_or_404(periodo_id)
        cfg = _leer_config()
        tipo = (request.args.get("tipo") or "contable").strip().lower()  # contable | banco | vacaciones
        filas = PlanillaDetalle.query.filter_by(periodo_id=per.id).order_by(
            PlanillaDetalle.apellidos_nombres.asc()
        ).all()

        wb = openpyxl.Workbook()
        # Estilos uniformes TechDito
        f_title = Font(name="Calibri", size=13, bold=True, color="FFFFFF")
        f_sub = Font(name="Calibri", size=10, italic=True, color="E0F2FE")
        f_hdr = Font(name="Calibri", size=9, bold=True, color="FFFFFF")
        f_cell = Font(name="Calibri", size=9, color="0F172A")
        f_bold = Font(name="Calibri", size=9, bold=True, color="0F172A")
        fill_brand = PatternFill("solid", fgColor="0E7490")
        fill_hdr = PatternFill("solid", fgColor="1E3A8A")
        fill_hdr_ing = PatternFill("solid", fgColor="047857")
        fill_hdr_desc = PatternFill("solid", fgColor="B91C1C")
        fill_hdr_net = PatternFill("solid", fgColor="1D4ED8")
        fill_tot = PatternFill("solid", fgColor="E0F2FE")
        fill_zebra = PatternFill("solid", fgColor="F8FAFC")
        thin = Side(border_style="thin", color="CBD5E1")
        borde = Border(left=thin, right=thin, top=thin, bottom=thin)

        def _banner(ws, titulo, subtitulo, ncols):
            ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=ncols)
            ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=ncols)
            ws.cell(1, 1, titulo).font = f_title
            ws.cell(1, 1).fill = fill_brand
            ws.cell(1, 1).alignment = Alignment(horizontal="left", vertical="center", indent=1)
            ws.row_dimensions[1].height = 26
            ws.cell(2, 1, subtitulo).font = f_sub
            ws.cell(2, 1).fill = fill_brand
            ws.cell(2, 1).alignment = Alignment(horizontal="left", vertical="center", indent=1)
            ws.row_dimensions[2].height = 18

        def _autosize(ws, min_w=10, max_w=34):
            for col in ws.columns:
                col_l = get_column_letter(col[0].column)
                mx = min_w
                for cell in col:
                    if cell.row <= 2:
                        continue
                    v = str(cell.value or "")
                    if len(v) + 3 > mx:
                        mx = min(max_w, len(v) + 3)
                ws.column_dimensions[col_l].width = mx

        dir_sub = f" · {cfg['direccion_fiscal']}" if str(cfg.get('direccion_fiscal') or '').strip() else ""
        ciu_sub = f" ({cfg['ciudad']})" if str(cfg.get('ciudad') or '').strip() else ""
        sub = f"{cfg['razon_social']} · RUC {cfg['ruc']}{dir_sub}{ciu_sub} · Periodo: {per.nombre} ({per.fecha_inicio.strftime('%d/%m/%Y')} al {per.fecha_fin.strftime('%d/%m/%Y')}) · Estado: {per.estado}"

        if tipo == "movilidad":
            # =================================================================
            # PLANILLA DE PASAJES Y VIÁTICOS (PAGO APARTE — LIR ART. 37° inc. a1)
            # =================================================================
            rmv_v = float(cfg.get("rmv", 1130.0))
            tope_diario_sunat = _r2(rmv_v * 0.04)  # 4% RMV diario (S/ 45.20 con RMV 1,130)
            mov_rows = [
                d for d in filas
                if _r2(d.pasajes) > 0 or _r2(d.viaticos) > 0 or abs(_r2(d.regularizacion_movilidad)) > 0.004
            ]

            ws = wb.active
            ws.title = "CONSOLIDADO PASAJES Y VIATICOS"
            fill_mov = PatternFill("solid", fgColor="0F766E")
            fill_warn_c = PatternFill("solid", fgColor="FEF3C7")
            cols_m = [
                "N°", "DNI", "APELLIDOS Y NOMBRES", "CARGO", "ÁREA",
                "DÍAS PAS.", "TOTAL PASAJES (S/)", "DÍAS VIÁT.", "VIÁTICOS (S/)",
                "REGULARIZACIÓN (S/)", "TOTAL PAGO (S/)", "PROM. PAS./DÍA",
                f"TOPE SUNAT 4% RMV (S/{tope_diario_sunat:.2f})",
                "BANCO", "N° CUENTA", "CCI", "RUTAS / OBSERVACIÓN"
            ]
            _banner(ws, f"PLANILLA DE PASAJES Y VIÁTICOS — {per.nombre.upper()} (PAGO INDEPENDIENTE)", sub, len(cols_m))
            for i, h in enumerate(cols_m, 1):
                c = ws.cell(4, i, h)
                c.font = f_hdr
                c.fill = fill_mov if i in (7, 9, 10, 11) else fill_hdr
                c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
                c.border = borde
            ws.row_dimensions[4].height = 28

            rm = 5
            s_pas = s_via = s_reg = s_tot = 0.0
            for idx, d in enumerate(mov_rows, 1):
                pas = _r2(d.pasajes)
                via = _r2(d.viaticos)
                reg = _r2(d.regularizacion_movilidad)
                tot_m = _r2(pas + via + reg)
                dp = int(d.dias_pasajes or 0)
                dv = int(d.dias_viaticos or 0)
                prom_d = _r2(pas / dp) if (dp > 0 and pas > 0) else 0.0
                est_tope = "OK (Deducible)" if prom_d <= tope_diario_sunat else f"EXCEDE (+S/{_r2(prom_d - tope_diario_sunat):.2f}/d)"
                if pas <= 0:
                    est_tope = "Solo Viáticos/Reg."
                nota = " | ".join([x for x in [str(d.rutas_movilidad or "").strip(), str(d.obs_movilidad or "").strip()] if x])

                s_pas = _r2(s_pas + pas)
                s_via = _r2(s_via + via)
                s_reg = _r2(s_reg + reg)
                s_tot = _r2(s_tot + tot_m)

                vals = [
                    idx, d.dni or "", d.apellidos_nombres, d.cargo or "", d.area or "",
                    dp, pas, dv, via, reg, tot_m, prom_d, est_tope,
                    d.banco or "", d.numero_cuenta or "", d.cci or "", nota,
                ]
                for ci, val in enumerate(vals, 1):
                    c = ws.cell(rm, ci, val)
                    c.font = f_bold if ci == 11 else f_cell
                    c.border = borde
                    if rm % 2 == 0:
                        c.fill = fill_zebra
                    if ci == 13 and "EXCEDE" in str(val):
                        c.fill = fill_warn_c
                    if ci in (7, 9, 10, 11, 12):
                        c.number_format = "#,##0.00"
                        c.alignment = Alignment(horizontal="right")
                    elif ci in (1, 6, 8, 13):
                        c.alignment = Alignment(horizontal="center")
                rm += 1

            ws.cell(rm, 3, f"TOTALES ({len(mov_rows)} COLABORADORES)").font = f_bold
            for ci in range(1, len(cols_m) + 1):
                c = ws.cell(rm, ci)
                c.fill = fill_tot
                c.border = borde
            for ci, sval in ((7, s_pas), (9, s_via), (10, s_reg), (11, s_tot)):
                c = ws.cell(rm, ci, sval)
                c.font = f_bold
                c.number_format = "#,##0.00"
                c.alignment = Alignment(horizontal="right")
            ws.freeze_panes = "D5"
            _autosize(ws, min_w=10, max_w=34)

            # Hoja 2: Resumen por Área
            wsa = wb.create_sheet("RESUMEN POR AREA")
            h_ar = ["ÁREA", "COLABORADORES", "TOTAL PASAJES (S/)", "TOTAL VIÁTICOS (S/)", "REGULARIZACIÓN (S/)", "TOTAL A PAGAR (S/)"]
            _banner(wsa, f"RESUMEN POR ÁREA — PASAJES Y VIÁTICOS ({per.nombre.upper()})", sub, len(h_ar))
            for i, h in enumerate(h_ar, 1):
                c = wsa.cell(4, i, h)
                c.font = f_hdr
                c.fill = fill_mov if i == 6 else fill_hdr
                c.alignment = Alignment(horizontal="center", vertical="center")
                c.border = borde
            ag_m = {}
            for d in mov_rows:
                ar = d.area or "SIN ÁREA"
                s = ag_m.setdefault(ar, [0, 0.0, 0.0, 0.0, 0.0])
                pas, via, reg = _r2(d.pasajes), _r2(d.viaticos), _r2(d.regularizacion_movilidad)
                s[0] += 1
                s[1] = _r2(s[1] + pas)
                s[2] = _r2(s[2] + via)
                s[3] = _r2(s[3] + reg)
                s[4] = _r2(s[4] + pas + via + reg)
            ra = 5
            for ar_n in sorted(ag_m.keys()):
                s = ag_m[ar_n]
                vals = [ar_n, s[0], s[1], s[2], s[3], s[4]]
                for ci, val in enumerate(vals, 1):
                    c = wsa.cell(ra, ci, val)
                    c.font = f_bold if ci == 6 else f_cell
                    c.border = borde
                    if ci >= 3:
                        c.number_format = "#,##0.00"
                        c.alignment = Alignment(horizontal="right")
                    elif ci == 2:
                        c.alignment = Alignment(horizontal="center")
                ra += 1
            wsa.cell(ra, 1, "TOTAL GENERAL").font = f_bold
            for ci, val in ((2, len(mov_rows)), (3, s_pas), (4, s_via), (5, s_reg), (6, s_tot)):
                c = wsa.cell(ra, ci, val)
                c.font = f_bold
                if ci >= 3:
                    c.number_format = "#,##0.00"
                    c.alignment = Alignment(horizontal="right")
                else:
                    c.alignment = Alignment(horizontal="center")
            for ci in range(1, len(h_ar) + 1):
                wsa.cell(ra, ci).fill = fill_tot
                wsa.cell(ra, ci).border = borde
            _autosize(wsa)

            # Hoja 3: Pago Bancario Movilidad
            wsb = wb.create_sheet("PAGO BANCARIO MOVILIDAD")
            h_bm = ["N°", "DNI", "APELLIDOS Y NOMBRES", "ÁREA", "BANCO", "N° CUENTA", "CCI", "MONTO A ABONAR (S/)", "GLOSA"]
            _banner(wsb, f"ARCHIVO DE PAGO BANCARIO — PASAJES Y VIÁTICOS ({per.nombre.upper()})", sub, len(h_bm))
            for i, h in enumerate(h_bm, 1):
                c = wsb.cell(4, i, h)
                c.font = f_hdr
                c.fill = fill_mov
                c.alignment = Alignment(horizontal="center", vertical="center")
                c.border = borde
            rb = 5
            tot_bm = 0.0
            for idx, d in enumerate([x for x in mov_rows if _r2(_to_float(x.pasajes) + _to_float(x.viaticos) + _to_float(x.regularizacion_movilidad)) > 0], 1):
                mt = _r2(_to_float(d.pasajes) + _to_float(d.viaticos) + _to_float(d.regularizacion_movilidad))
                tot_bm = _r2(tot_bm + mt)
                vals = [idx, d.dni or "", d.apellidos_nombres, d.area or "", d.banco or "SIN BANCO", d.numero_cuenta or "", d.cci or "", mt, f"MOVILIDAD Y VIATICOS {per.nombre.upper()}"]
                for ci, val in enumerate(vals, 1):
                    c = wsb.cell(rb, ci, val)
                    c.font = f_bold if ci == 8 else f_cell
                    c.border = borde
                    if ci == 8:
                        c.number_format = "#,##0.00"
                        c.alignment = Alignment(horizontal="right")
                rb += 1
            wsb.cell(rb, 7, "TOTAL ABONO MOVILIDAD:").font = f_bold
            cb = wsb.cell(rb, 8, tot_bm)
            cb.font = f_bold
            cb.number_format = "#,##0.00"
            for ci in range(1, len(h_bm) + 1):
                wsb.cell(rb, ci).fill = fill_tot
                wsb.cell(rb, ci).border = borde
            wsb.freeze_panes = "A5"
            _autosize(wsb)

            fname = f"Planilla_Pasajes_Viaticos_{per.anio}_{per.mes:02d}.xlsx"
        elif tipo == "banco":
            # Hoja 1: Pago Fin de Mes
            ws = wb.active
            ws.title = "PAGO FIN DE MES"
            cols = ["#", "DNI", "APELLIDOS Y NOMBRES", "ÁREA", "BANCO", "N° CUENTA", "CCI", "NETO FIN DE MES (S/)", "GLOSA"]
            _banner(ws, f"ARCHIVO DE PAGO BANCARIO — FIN DE MES ({per.nombre.upper()})", sub, len(cols))
            for i, c in enumerate(cols, 1):
                cell = ws.cell(4, i, c)
                cell.font = f_hdr
                cell.fill = fill_hdr_net
                cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
                cell.border = borde
            ws.row_dimensions[4].height = 24
            r = 5
            tot_fm = 0.0
            for idx, d in enumerate(filas, 1):
                nf = _r2(d.neto_fin_mes)
                if nf <= 0:
                    continue
                tot_fm = _r2(tot_fm + nf)
                vals = [idx, d.dni, d.apellidos_nombres, d.area, d.banco or "SIN BANCO", d.numero_cuenta or "", d.cci or "", nf, f"HABERES {per.nombre.upper()}"]
                for ci, val in enumerate(vals, 1):
                    cell = ws.cell(r, ci, val)
                    cell.font = f_cell
                    cell.border = borde
                    if r % 2 == 0:
                        cell.fill = fill_zebra
                    if ci == 8:
                        cell.number_format = "#,##0.00"
                        cell.alignment = Alignment(horizontal="right")
                r += 1
            ws.cell(r, 7, "TOTAL A DEPOSITAR:").font = f_bold
            c_tot = ws.cell(r, 8, tot_fm)
            c_tot.font = f_bold
            c_tot.number_format = "#,##0.00"
            for ci in range(1, len(cols) + 1):
                ws.cell(r, ci).fill = fill_tot
                ws.cell(r, ci).border = borde
            ws.freeze_panes = "A5"
            _autosize(ws)

            # Hoja 2: Pago a Cuenta Vacaciones
            ws2 = wb.create_sheet("PAGO CTA VACACIONES")
            cols2 = ["#", "DNI", "APELLIDOS Y NOMBRES", "ÁREA", "DÍAS VAC.", "BANCO", "N° CUENTA", "CCI", "PAGO A CTA VACACIONES (S/)"]
            _banner(ws2, f"PAGO A CUENTA DE VACACIONES ({per.nombre.upper()})", sub, len(cols2))
            for i, c in enumerate(cols2, 1):
                cell = ws2.cell(4, i, c)
                cell.font = f_hdr
                cell.fill = fill_hdr_ing
                cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
                cell.border = borde
            r2 = 5
            tot_v = 0.0
            for idx, d in enumerate([x for x in filas if _r2(x.vac_neto_adelanto) > 0], 1):
                vn = _r2(d.vac_neto_adelanto)
                tot_v = _r2(tot_v + vn)
                vals = [idx, d.dni, d.apellidos_nombres, d.area, int(d.dias_vacaciones or 0), d.banco or "SIN BANCO", d.numero_cuenta or "", d.cci or "", vn]
                for ci, val in enumerate(vals, 1):
                    cell = ws2.cell(r2, ci, val)
                    cell.font = f_cell
                    cell.border = borde
                    if ci == 9:
                        cell.number_format = "#,##0.00"
                r2 += 1
            ws2.cell(r2, 8, "TOTAL VACACIONES:").font = f_bold
            c_tv = ws2.cell(r2, 9, tot_v)
            c_tv.font = f_bold
            c_tv.number_format = "#,##0.00"
            for ci in range(1, len(cols2) + 1):
                ws2.cell(r2, ci).fill = fill_tot
                ws2.cell(r2, ci).border = borde
            ws2.freeze_panes = "A5"
            _autosize(ws2)

            fname = f"Pago_Bancario_{per.anio}_{per.mes:02d}.xlsx"
        else:
            # 1) Hoja PLANILLA GENERAL
            ws = wb.active
            ws.title = "PLANILLA GENERAL"
            incluir_mov = bool(int(cfg.get("incluir_movilidad_en_neto", 0)))
            lbl_pas = "PASAJES" if incluir_mov else "PASAJES (INF.)"
            lbl_via = "VIÁTICOS" if incluir_mov else "VIÁTICOS (INF.)"
            headers = [
                "#", "DNI", "APELLIDOS Y NOMBRES", "ÁREA", "MODALIDAD", "CARGO", "F. INGRESO", "RÉGIMEN", "CUSPP",
                "D.BASE", "D.VAC", "D.DM", "D.FAL", "F.INJ", "DT", "FT", "HE 25%", "HE 35%",
                "BÁSICO", "SUELDO PROP.", "DESC. MÉD. (DM)", "ASIG. FAM.", "M. HE 25%", "M. HE 35%",
                "FERIADOS (3x)", "DOMINGOS (2x)", "VAC. GOZADAS", "VTA VAC.", "BONO GER.",
                "BASE AFECTA", "TOTAL INGRESOS",
                "ONP 13%", "AFP FONDO", "AFP SEGURO", "AFP COM.", "RENTA 5TA",
                "DESC. TARD.", "DESC. DOMINICAL", "DESC. EQUIPOS", "ADELANTOS", "EPS / OTROS", "TOTAL DESC.",
                "NETO TOTAL", "CTA. VACACIONES", "NETO FIN MES", "ESSALUD 9%",
                lbl_pas, lbl_via, "BANCO", "CUENTA", "OBSERVACIONES"
            ]
            fill_hdr_mov = PatternFill("solid", fgColor="0F766E")
            _banner(ws, f"PLANILLA GENERAL DE REMUNERACIONES — {per.nombre.upper()}", sub, len(headers))
            for i, h in enumerate(headers, 1):
                cell = ws.cell(4, i, h)
                cell.font = f_hdr
                if 19 <= i <= 31:
                    cell.fill = fill_hdr_ing
                elif 32 <= i <= 42:
                    cell.fill = fill_hdr_desc
                elif 43 <= i <= 46:
                    cell.fill = fill_hdr_net
                elif i in (47, 48):
                    cell.fill = fill_hdr_mov
                else:
                    cell.fill = fill_hdr
                cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
                cell.border = borde
            ws.row_dimensions[4].height = 28

            r = 5
            sum_cols = set(range(19, 49))
            sumas = {ci: 0.0 for ci in sum_cols}
            for idx, d in enumerate(filas, 1):
                row_vals = [
                    idx, d.dni, d.apellidos_nombres, d.area, (d.modalidad_asistencia or "CAMPO").upper(), d.cargo,
                    d.fecha_ingreso.strftime("%d/%m/%Y") if d.fecha_ingreso else "",
                    AFP_LABELS.get(d.regimen_pension, d.regimen_pension), d.cuspp or "",
                    int(d.dias_base or 30), int(d.dias_vacaciones or 0), int(d.dias_dm or 0),
                    int(d.dias_faltas or 0), int(d.dias_faltas_injust or 0),
                    int(d.domingos_trab or 0), int(d.feriados_trab or 0),
                    _r2(d.horas_he_25), _r2(d.horas_he_35),
                    _r2(d.sueldo_basico), _r2(d.sueldo_proporcional), _r2(d.dm_monto), _r2(d.asig_familiar),
                    _r2(d.he_25_monto), _r2(d.he_35_monto), _r2(d.feriados_monto), _r2(d.domingos_monto),
                    _r2(d.vacaciones_bruto), _r2(d.venta_vac_monto), _r2(d.bono_gerencia),
                    _r2(d.base_afecta), _r2(d.total_ingresos),
                    _r2(d.onp_monto), _r2(d.afp_fondo), _r2(d.afp_seguro), _r2(d.afp_comision), _r2(d.renta_5ta),
                    _r2(d.desc_tardanzas), _r2(d.desc_dominical), _r2(d.desc_equipos_moviles), _r2(d.adelantos),
                    _r2(_to_float(d.eps_monto) + _to_float(d.retencion_judicial) + _to_float(d.otros_descuentos)),
                    _r2(d.total_descuentos),
                    _r2(d.neto_total), _r2(d.pago_cuenta_vacaciones), _r2(d.neto_fin_mes), _r2(d.essalud_empleador),
                    _r2(d.pasajes), _r2(d.viaticos),
                    d.banco or "", d.numero_cuenta or "",
                    (d.desc_equipos_detalle + (" | " if d.desc_equipos_detalle and d.observaciones else "") + (d.observaciones or "")).strip()
                ]
                for ci, val in enumerate(row_vals, 1):
                    cell = ws.cell(r, ci, val)
                    cell.font = f_bold if ci in (31, 42, 45) else f_cell
                    cell.border = borde
                    if r % 2 == 0:
                        cell.fill = fill_zebra
                    if ci in sum_cols:
                        cell.number_format = "#,##0.00"
                        cell.alignment = Alignment(horizontal="right")
                        sumas[ci] = _r2(sumas[ci] + float(val or 0))
                    elif ci in (1, 5, 10, 11, 12, 13, 14, 15, 16):
                        cell.alignment = Alignment(horizontal="center")
                r += 1

            ws.cell(r, 3, f"TOTALES ({len(filas)} COLABORADORES)").font = f_bold
            for ci in range(1, len(headers) + 1):
                c = ws.cell(r, ci)
                c.fill = fill_tot
                c.border = borde
                if ci in sum_cols:
                    c.value = sumas[ci]
                    c.font = f_bold
                    c.number_format = "#,##0.00"
                    c.alignment = Alignment(horizontal="right")
            ws.freeze_panes = "D5"
            _autosize(ws, min_w=10, max_w=32)

            # 2) Hoja PLANILLA DE VACACIONES (Promedios 6 meses)
            wsv = wb.create_sheet("PLANILLA VACACIONES")
            h_vac = [
                "#", "DNI", "APELLIDOS Y NOMBRES", "ÁREA", "F. INGRESO", "RÉGIMEN", "DÍAS VAC.",
                "BÁSICO", "ASIG. FAM.", "PROM. DOM/FER 6M", "PROM. HE 6M", "REM. COMPUTABLE",
                "COMPUTABLE DIARIA", "VAC. GOZADAS BRUTO", "VTA VACACIONES", "DESC. AFP/ONP VAC.",
                "PAGO A CTA NETO (AO)", "ESSALUD 9% VAC.", "BANCO", "CUENTA", "CCI"
            ]
            _banner(wsv, f"PLANILLA DE LIQUIDACIÓN DE VACACIONES — {per.nombre.upper()}", sub, len(h_vac))
            for i, h in enumerate(h_vac, 1):
                c = wsv.cell(4, i, h)
                c.font = f_hdr
                c.fill = fill_hdr_ing if 8 <= i <= 15 else (fill_hdr_desc if i == 16 else (fill_hdr_net if i in (17, 18) else fill_hdr))
                c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
                c.border = borde
            wsv.row_dimensions[4].height = 26
            rv = 5
            vac_rows = [d for d in filas if int(d.dias_vacaciones or 0) > 0 or int(d.dias_venta_vac or 0) > 0]
            sum_v = {ci: 0.0 for ci in range(8, 19)}
            for idx, d in enumerate(vac_rows, 1):
                comp = _r2(d.rem_computable_vac)
                diaria = _r2(comp / 30.0)
                ess_v = _r2(_to_float(d.vacaciones_bruto) * (float(cfg["essalud_pct"]) / 100.0))
                vals = [
                    idx, d.dni, d.apellidos_nombres, d.area,
                    d.fecha_ingreso.strftime("%d/%m/%Y") if d.fecha_ingreso else "",
                    AFP_LABELS.get(d.regimen_pension, d.regimen_pension),
                    int(d.dias_vacaciones or 0),
                    _r2(d.sueldo_basico), _r2(d.asig_familiar), _r2(d.prom_dom_fer_6m), _r2(d.prom_he_6m),
                    comp, diaria, _r2(d.vacaciones_bruto), _r2(d.venta_vac_monto),
                    _r2(d.vac_desc_pension), _r2(d.vac_neto_adelanto), ess_v,
                    d.banco or "", d.numero_cuenta or "", d.cci or "",
                ]
                for ci, val in enumerate(vals, 1):
                    c = wsv.cell(rv, ci, val)
                    c.font = f_bold if ci in (14, 17) else f_cell
                    c.border = borde
                    if ci in sum_v:
                        c.number_format = "#,##0.00"
                        sum_v[ci] = _r2(sum_v[ci] + float(val or 0))
                rv += 1
            wsv.cell(rv, 3, f"TOTALES ({len(vac_rows)} CON VACACIONES)").font = f_bold
            for ci in range(1, len(h_vac) + 1):
                c = wsv.cell(rv, ci)
                c.fill = fill_tot
                c.border = borde
                if ci in sum_v:
                    c.value = sum_v[ci]
                    c.font = f_bold
                    c.number_format = "#,##0.00"
            wsv.freeze_panes = "D5"
            _autosize(wsv)

            # 3) Hoja RESUMEN POR ÁREA
            wsa = wb.create_sheet("RESUMEN POR AREA")
            h_ar = ["ÁREA", "COLABORADORES", "TOTAL INGRESOS", "PASAJES + VIÁTICOS", "VACACIONES BRUTO", "AFP + ONP + 5TA", "DESC. EQUIPOS", "NETO FIN MES", "ESSALUD 9%", "COSTO TOTAL"]
            _banner(wsa, f"RESUMEN EJECUTIVO DE PLANILLA POR ÁREA — {per.nombre.upper()}", sub, len(h_ar))
            for i, h in enumerate(h_ar, 1):
                c = wsa.cell(4, i, h)
                c.font = f_hdr
                c.fill = fill_hdr
                c.alignment = Alignment(horizontal="center", vertical="center")
                c.border = borde
            ag = {}
            for d in filas:
                ar = d.area or "SIN ÁREA"
                s = ag.setdefault(ar, [0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0])
                s[0] += 1
                s[1] += _to_float(d.total_ingresos)
                s[2] += _to_float(d.pasajes) + _to_float(d.viaticos)
                s[3] += _to_float(d.vacaciones_bruto)
                s[4] += _to_float(d.total_descuentos_ley)
                s[5] += _to_float(d.desc_equipos_moviles)
                s[6] += _to_float(d.neto_fin_mes)
                s[7] += _to_float(d.essalud_empleador)
                s[8] += _to_float(d.total_ingresos) + _to_float(d.essalud_empleador)
            ra = 5
            for ar_n in sorted(ag.keys()):
                s = ag[ar_n]
                vals = [ar_n, s[0]] + [_r2(x) for x in s[1:]]
                for ci, val in enumerate(vals, 1):
                    c = wsa.cell(ra, ci, val)
                    c.font = f_cell
                    c.border = borde
                    if ci >= 3:
                        c.number_format = "#,##0.00"
                ra += 1
            _autosize(wsa)

            # 4) Hoja AUDITORIA CONTROL ASISTENCIA (Oficial vs Real Control Asistencia)
            wsca = wb.create_sheet("AUDITORIA CONTROL ASIST")
            h_ca = [
                "#", "DNI", "APELLIDOS Y NOMBRES", "ÁREA",
                "TARDANZAS (MIN)", "SAL. ANTES (MIN)", "DESC. TARD. SUG. (S/)",
                "PERM. S/G (MIN)", "DEUDA VENC. (MIN)", "DESC. PERM/DEUDA SUG. (S/)",
                "COMPENSADO (MIN)", "HE 25% SUG. (H)", "HE 35% SUG. (H)",
                "DESC. TARD. APLICADO (S/)", "HE APLICADAS (H)",
                "NETO OFICIAL (S/)", "NETO CONTROL ASIST. (S/)", "DIFERENCIA NETO (S/)", "ESTADO"
            ]
            ca_oficina = [d for d in filas if str(d.modalidad_asistencia or "CAMPO").strip().upper() == "OFICINA"]
            ca_campo_n = len(filas) - len(ca_oficina)
            sub_ca = f"{sub}  |  Evaluados Oficina: {len(ca_oficina)}  ·  Campo (solo Asistencias supervisor): {ca_campo_n}"
            _banner(wsca, f"AUDITORÍA COMPARATIVA (OFICINA): PLANILLA OFICIAL VS CONTROL DE ASISTENCIA — {per.nombre.upper()}", sub_ca, len(h_ca))
            for i, h in enumerate(h_ca, 1):
                c = wsca.cell(4, i, h)
                c.font = f_hdr
                if i in (7, 10, 14):
                    c.fill = fill_hdr_desc
                elif i in (12, 13, 15):
                    c.fill = fill_hdr_ing
                elif i in (16, 17, 18):
                    c.fill = fill_hdr_net
                else:
                    c.fill = fill_hdr
                c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
                c.border = borde
            wsca.row_dimensions[4].height = 28

            ca_rows = [
                d for d in ca_oficina
                if (int(d.ca_min_tardanza or 0) + int(d.ca_min_salida_antes or 0)
                    + int(d.ca_min_permiso_sg or 0) + int(d.ca_min_deuda_vencida or 0)
                    + int(d.ca_min_compensados or 0)) > 0
                or (_to_float(d.ca_he_25_sug) + _to_float(d.ca_he_35_sug)) > 0
                or abs(_r2(d.ca_diferencia_neto)) >= 0.01
            ]
            rca = 5
            sum_ca_cols = {5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18}
            sum_ca = {ci: 0.0 for ci in sum_ca_cols}
            if not ca_rows:
                wsca.merge_cells(start_row=5, start_column=1, end_row=5, end_column=len(h_ca))
                c_empty = wsca.cell(5, 1, "Sin registros con tardanzas, permisos por horas, deudas vencidas ni horas extras en Control de Asistencia para este periodo.")
                c_empty.font = f_sub
                c_empty.alignment = Alignment(horizontal="center")
            else:
                for idx, d in enumerate(ca_rows, 1):
                    dif = _r2(d.ca_diferencia_neto)
                    est_txt = "APLICADO / SIN DIF." if abs(dif) < 0.01 else ("CON IMPACTO (PENDIENTE)" if dif < 0 else "HE POR APLICAR")
                    vals = [
                        idx, d.dni, d.apellidos_nombres, d.area,
                        int(d.ca_min_tardanza or 0), int(d.ca_min_salida_antes or 0), _r2(d.ca_desc_tard_sug),
                        int(d.ca_min_permiso_sg or 0), int(d.ca_min_deuda_vencida or 0), _r2(d.ca_desc_perm_deuda_sug),
                        int(d.ca_min_compensados or 0), _r2(d.ca_he_25_sug), _r2(d.ca_he_35_sug),
                        _r2(d.desc_tardanzas), _r2(_to_float(d.horas_he_25) + _to_float(d.horas_he_35)),
                        _r2(d.neto_fin_mes), _r2(d.ca_neto_simulado), dif, est_txt,
                    ]
                    for ci, val in enumerate(vals, 1):
                        c = wsca.cell(rca, ci, val)
                        c.font = f_bold if ci in (16, 17, 18) else f_cell
                        c.border = borde
                        if rca % 2 == 0:
                            c.fill = fill_zebra
                        if ci in (7, 10, 12, 13, 14, 15, 16, 17, 18):
                            c.number_format = "#,##0.00"
                            c.alignment = Alignment(horizontal="right")
                        elif ci in (1, 5, 6, 8, 9, 11):
                            c.alignment = Alignment(horizontal="center")
                        if ci in sum_ca_cols:
                            sum_ca[ci] = _r2(sum_ca[ci] + float(val or 0))
                    rca += 1
                wsca.cell(rca, 3, f"TOTALES ({len(ca_rows)} COLABORADORES CON EVENTOS CA)").font = f_bold
                for ci in range(1, len(h_ca) + 1):
                    c = wsca.cell(rca, ci)
                    c.fill = fill_tot
                    c.border = borde
                    if ci in sum_ca_cols:
                        c.value = int(sum_ca[ci]) if ci in (5, 6, 8, 9, 11) else sum_ca[ci]
                        c.font = f_bold
                        if ci not in (5, 6, 8, 9, 11):
                            c.number_format = "#,##0.00"
                            c.alignment = Alignment(horizontal="right")
                        else:
                            c.alignment = Alignment(horizontal="center")
            wsca.freeze_panes = "D5"
            _autosize(wsca, min_w=10, max_w=32)

            fname = f"Planilla_{per.anio}_{per.mes:02d}_{'Vacaciones' if tipo == 'vacaciones' else 'General'}.xlsx"

        buf = BytesIO()
        wb.save(buf)
        buf.seek(0)
        return send_file(
            buf,
            as_attachment=True,
            download_name=fname,
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )

    @app.route("/api/planilla/detalle/<int:det_id>/boleta_pdf", methods=["GET"])
    def api_planilla_boleta_individual_pdf(det_id):
        """Descarga la Boleta de Pago PDF (Formato PLAME R08) o Boleta de Vacaciones de un colaborador."""
        _, err = _exigir("ver")
        if err:
            return err
        from .planilla_boletas_pdf import generar_pdf_boleta_individual, _nombre_seguro

        det = PlanillaDetalle.query.get_or_404(det_id)
        per = PlanillaPeriodo.query.get_or_404(det.periodo_id)
        cfg = _cfg_con_rutas_branding(_leer_config())
        duplicado = str(request.args.get("duplicado") or "0").strip().lower() in ("1", "true", "si")
        tipo_b = "vacaciones" if str(request.args.get("tipo") or "").strip().lower() == "vacaciones" else "mensual"
        inline = str(request.args.get("inline") or "0").strip().lower() in ("1", "true", "si")

        buf = generar_pdf_boleta_individual(det, per, cfg, duplicado=duplicado, tipo_boleta=tipo_b)
        dni_s = _nombre_seguro(det.dni or f"ID{det.empleado_id}")
        nom_s = _nombre_seguro(det.apellidos_nombres)
        pref = "BoletaVacaciones" if tipo_b == "vacaciones" else "BoletaPago"
        suf = "_OrigCargo" if duplicado else ""
        fname = f"{pref}_{per.anio}_{int(per.mes):02d}_{dni_s}_{nom_s}{suf}.pdf"
        return send_file(
            buf,
            as_attachment=(not inline),
            download_name=fname,
            mimetype="application/pdf",
        )

    @app.route("/api/planilla/periodos/<int:periodo_id>/boletas_pdf", methods=["GET"])
    def api_planilla_boletas_masivo_pdf(periodo_id):
        """
        Descarga masiva de boletas del periodo (ordenadas alfabéticamente por apellido):
        - modo=2x1 (default): 1 solo PDF con 2 colaboradores por hoja A4 y línea de corte al centro.
        - modo=duplicado:     1 solo PDF con 1 hoja A4 por trabajador (Original arriba + Cargo abajo).
        - modo=zip:           ZIP con 1 PDF individual por cada trabajador.
        Soporta ?tipo=vacaciones, ?modalidad=OFICINA|CAMPO y ?area=...
        """
        _, err = _exigir("ver")
        if err:
            return err
        from .planilla_boletas_pdf import generar_pdf_boletas_masivo, generar_zip_boletas_individuales

        per = PlanillaPeriodo.query.get_or_404(periodo_id)
        cfg = _cfg_con_rutas_branding(_leer_config())
        modo = str(request.args.get("modo") or "2x1").strip().lower()
        tipo_b = "vacaciones" if str(request.args.get("tipo") or "").strip().lower() == "vacaciones" else "mensual"
        f_mod = str(request.args.get("modalidad") or "").strip().upper()
        f_area = str(request.args.get("area") or "").strip()

        q = PlanillaDetalle.query.filter_by(periodo_id=per.id)
        if f_mod in ("OFICINA", "CAMPO"):
            q = q.filter(PlanillaDetalle.modalidad_asistencia == f_mod)
        if f_area:
            q = q.filter(PlanillaDetalle.area == f_area)
        filas = q.order_by(PlanillaDetalle.apellidos_nombres.asc()).all()

        if tipo_b == "vacaciones":
            filas = [d for d in filas if int(d.dias_vacaciones or 0) > 0 or int(d.dias_venta_vac or 0) > 0]

        pref = "BoletasVacaciones" if tipo_b == "vacaciones" else "BoletasPago"
        suf_f = f"_{f_mod}" if f_mod in ("OFICINA", "CAMPO") else ""

        if modo == "zip":
            dup = str(request.args.get("duplicado") or "0").strip().lower() in ("1", "true", "si")
            zbuf = generar_zip_boletas_individuales(filas, per, cfg, duplicado=dup, tipo_boleta=tipo_b)
            fname = f"{pref}_{per.anio}_{int(per.mes):02d}{suf_f}_Individuales.zip"
            return send_file(zbuf, as_attachment=True, download_name=fname, mimetype="application/zip")

        buf = generar_pdf_boletas_masivo(
            filas, per, cfg,
            modo=("duplicado" if modo == "duplicado" else "2x1"),
            tipo_boleta=tipo_b,
        )
        suf_m = "_OrigCargo_A4" if modo == "duplicado" else "_2porHoja_A4"
        fname = f"{pref}_{per.anio}_{int(per.mes):02d}{suf_f}{suf_m}.pdf"
        return send_file(buf, as_attachment=True, download_name=fname, mimetype="application/pdf")

    @app.route("/api/planilla/detalle/<int:det_id>/boleta_movilidad_pdf", methods=["GET"])
    def api_planilla_boleta_movilidad_individual_pdf(det_id):
        """Descarga la Boleta/Sustento PDF de Pasajes y/o Viáticos (Base Legal Art. 37° inc. a1 LIR) de un colaborador."""
        _, err = _exigir("ver")
        if err:
            return err
        from .planilla_boletas_pdf import generar_pdf_movilidad_individual, _nombre_seguro

        det = PlanillaDetalle.query.get_or_404(det_id)
        per = PlanillaPeriodo.query.get_or_404(det.periodo_id)
        cfg = _cfg_con_rutas_branding(_leer_config())
        subtipo = str(request.args.get("subtipo") or "unificada").strip().lower()
        if subtipo not in ("unificada", "pasajes", "viaticos"):
            subtipo = "unificada"
        duplicado = str(request.args.get("duplicado") or "0").strip().lower() in ("1", "true", "si")

        buf = generar_pdf_movilidad_individual(det, per, cfg, subtipo=subtipo, duplicado=duplicado)
        dni_s = _nombre_seguro(det.dni or f"ID{det.empleado_id}")
        nom_s = _nombre_seguro(det.apellidos_nombres)
        etiq = {"unificada": "BoletaMovilidad", "pasajes": "SustentoPasajes", "viaticos": "SustentoViaticos"}[subtipo]
        suf = "_OrigCargo" if duplicado else ""
        fname = f"{etiq}_{per.anio}_{int(per.mes):02d}_{dni_s}_{nom_s}{suf}.pdf"
        return send_file(buf, as_attachment=True, download_name=fname, mimetype="application/pdf")

    @app.route("/api/planilla/periodos/<int:periodo_id>/boletas_movilidad_pdf", methods=["GET"])
    def api_planilla_boletas_movilidad_masivo_pdf(periodo_id):
        """
        Descarga masiva de Boletas/Sustentos de Pasajes y Viáticos (orden alfabético A->Z):
        - subtipo: unificada (Pasajes+Viáticos+Reg) | pasajes (SUSTENTO 1) | viaticos (SUSTENTO 2)
        - modo: 2x1 (2 boletas por hoja A4) | duplicado (Original+Cargo A4) | zip (1 PDF por trabajador)
        """
        _, err = _exigir("ver")
        if err:
            return err
        from .planilla_boletas_pdf import generar_pdf_movilidad_masivo, generar_zip_movilidad_individuales

        per = PlanillaPeriodo.query.get_or_404(periodo_id)
        cfg = _cfg_con_rutas_branding(_leer_config())
        subtipo = str(request.args.get("subtipo") or "unificada").strip().lower()
        if subtipo not in ("unificada", "pasajes", "viaticos"):
            subtipo = "unificada"
        modo = str(request.args.get("modo") or "2x1").strip().lower()
        f_area = str(request.args.get("area") or "").strip()

        q = PlanillaDetalle.query.filter_by(periodo_id=per.id)
        if f_area:
            q = q.filter(PlanillaDetalle.area == f_area)
        todas = q.order_by(PlanillaDetalle.apellidos_nombres.asc()).all()

        if subtipo == "pasajes":
            filas = [d for d in todas if _r2(d.pasajes) > 0 or abs(_r2(d.regularizacion_movilidad)) > 0.004]
        elif subtipo == "viaticos":
            filas = [d for d in todas if _r2(d.viaticos) > 0]
        else:
            filas = [d for d in todas if _r2(d.pasajes) > 0 or _r2(d.viaticos) > 0 or abs(_r2(d.regularizacion_movilidad)) > 0.004]

        etiq = {"unificada": "BoletasMovilidad", "pasajes": "SustentoPasajes", "viaticos": "SustentoViaticos"}[subtipo]
        if modo == "zip":
            dup = str(request.args.get("duplicado") or "0").strip().lower() in ("1", "true", "si")
            zbuf = generar_zip_movilidad_individuales(filas, per, cfg, subtipo=subtipo, duplicado=dup)
            fname = f"{etiq}_{per.anio}_{int(per.mes):02d}_Individuales.zip"
            return send_file(zbuf, as_attachment=True, download_name=fname, mimetype="application/zip")

        buf = generar_pdf_movilidad_masivo(
            filas, per, cfg,
            subtipo=subtipo,
            modo=("duplicado" if modo == "duplicado" else "2x1"),
        )
        suf_m = "_OrigCargo_A4" if modo == "duplicado" else "_2porHoja_A4"
        fname = f"{etiq}_{per.anio}_{int(per.mes):02d}{suf_m}.pdf"
        return send_file(buf, as_attachment=True, download_name=fname, mimetype="application/pdf")

    def sincronizar_empleado_en_borradores(empleado_id):
        """Sincroniza y recalcula automáticamente a un colaborador en todas las planillas en BORRADOR."""
        try:
            _asegurar_tablas()
            borradores = PlanillaPeriodo.query.filter_by(estado="BORRADOR").all()
            if not borradores:
                return 0
            emp = Empleado.query.get(empleado_id)
            if not emp:
                return 0
            per_map = {p.id: p for p in borradores}
            dets = PlanillaDetalle.query.filter(
                PlanillaDetalle.periodo_id.in_(list(per_map.keys())),
                PlanillaDetalle.empleado_id == empleado_id,
            ).all()
            if not dets:
                return 0

            cfg = _leer_config()
            rmv = float(cfg["rmv"])
            edad_exon = int(cfg["edad_exon_seguro"])
            rem = Remuneracion.query.filter_by(empleado_id=empleado_id).first()
            pplan = EmpleadoPlanillaPerfil.query.filter_by(empleado_id=empleado_id).first()
            ban = DatosBancarios.query.filter_by(empleado_id=empleado_id).first()

            nombre_full = f"{emp.apellidos or ''} {emp.nombres or ''}".strip() if emp.apellidos else (emp.nombres or f"Empleado {emp.id_empleado}")
            sueldo_bas = _to_float(rem.sueldo_basico if rem else 0.0)
            asig_fam_db = _to_float(rem.asignacion_familiar if rem else 0.0)
            tiene_af = (pplan.tiene_asignacion_familiar if pplan else False) or (asig_fam_db > 0)
            asig_fam = asig_fam_db if asig_fam_db > 0 else (_r2(rmv * 0.10) if tiene_af else 0.0)

            for det in dets:
                per = per_map[det.periodo_id]
                edad = _edad_en_fecha(emp.fecha_nacimiento, per.fecha_fin)
                exon_seg = bool(pplan.exonerado_seguro_afp) if pplan else False
                if edad is not None and edad >= edad_exon:
                    exon_seg = True

                det.dni = emp.dni or ""
                det.apellidos_nombres = nombre_full
                det.area = emp.area or ""
                det.cargo = emp.cargo or ""
                mod_pref = str(getattr(pplan, "modalidad_asistencia", "AUTO") or "AUTO").strip().upper() if pplan else "AUTO"
                if mod_pref in ("OFICINA", "CAMPO"):
                    det.modalidad_asistencia = mod_pref
                else:
                    area_up = str(emp.area or "").strip().upper()
                    if "ADMIN" in area_up:
                        det.modalidad_asistencia = "OFICINA"
                det.fecha_ingreso = emp.fecha_ingreso
                det.fecha_cese = emp.fecha_cese
                det.regimen_pension = (pplan.regimen_pension if pplan else "ONP") or "ONP"
                det.tipo_comision = (pplan.tipo_comision if pplan else "MIXTA") or "MIXTA"
                det.cuspp = (pplan.cuspp if pplan else "") or ""
                det.exonerado_seguro_afp = exon_seg
                det.banco = (ban.banco if ban else "") or ""
                det.numero_cuenta = (ban.numero_cuenta if ban else "") or ""
                det.cci = (ban.cci if ban else "") or ""
                det.sueldo_basico = sueldo_bas
                det.asig_familiar = asig_fam
                if pplan:
                    det.eps_monto = _to_float(pplan.eps_mensual)
                    if _to_float(pplan.retencion_judicial_fija) > 0:
                        det.retencion_judicial = _to_float(pplan.retencion_judicial_fija)

                _recalcular_fila(det, cfg, per.anio, per.mes, aplica_renta_5ta=(pplan.aplica_renta_5ta if pplan is not None else True))

            db.session.commit()
            return len(dets)
        except Exception:
            db.session.rollback()
            log.warning("Planilla: error sincronizando empleado %s en borradores:\n%s", empleado_id, traceback.format_exc())
            return 0

    app.extensions["planilla_sync_empleado"] = sincronizar_empleado_en_borradores
    app.extensions["planilla_asegurar_tablas"] = _asegurar_tablas
    app.extensions["planilla_obtener_empresa"] = lambda: _cfg_con_rutas_branding(_leer_config())

    return {
        "PlanillaConfig": PlanillaConfig,
        "PlanillaPeriodo": PlanillaPeriodo,
        "PlanillaDetalle": PlanillaDetalle,
        "PlanillaDescuentoCuota": PlanillaDescuentoCuota,
        "PlanillaHistorialVariable": PlanillaHistorialVariable,
        "sincronizar_empleado_en_borradores": sincronizar_empleado_en_borradores,
    }
