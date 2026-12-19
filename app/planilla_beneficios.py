"""
MÓDULO DE BENEFICIOS SOCIALES Y LIQUIDACIONES POR CESE (PERÚ)
=============================================================
- Planilla de Gratificaciones (Julio y Diciembre — Ley N° 27735 + Bonificación Extraordinaria 9% Ley N° 30334)
- Planilla de CTS (Mayo y Noviembre — D.S. N° 001-97-TR)
- Liquidaciones de Beneficios Sociales por Cese (Renuncia, Vencimiento, Mutuo Disenso,
  Despido Arbitrario con Indemnización Legal Art. 38°/76° D.S. 003-97-TR, Falta Grave,
  Periodo de Prueba y Fallecimiento)
- Cruce automático con Equipos Móviles (equipos sin devolver + saldo total de cuotas pendientes),
  Kardex de Vacaciones, Régimen Laboral (General / MYPE Pequeña / MYPE Micro),
  Excel Contable/Banco y Documentos PDF Oficiales (Boletas 2/hoja A4, Liquidación, Certificado
  de Trabajo y Carta de Liberación CTS).
"""

from datetime import date, datetime, timedelta
from io import BytesIO
import calendar
import logging
import threading
import traceback

from flask import jsonify, request, send_file, session
from sqlalchemy import text

log = logging.getLogger(__name__)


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


def _diferencia_comercial_360(f_ini, f_fin):
    """
    Calcula tiempo de servicio comercial laboral peruano (años, meses, días) en base 30d/mes, 360d/año
    incluyendo ambos extremos [f_ini, f_fin].
    """
    if not f_ini or not f_fin or f_fin < f_ini:
        return (0, 0, 0)
    # Sumar 1 día para incluir el día de cese (ej. 01/01 al 31/01 = 1 mes 0 días)
    fin_inc = f_fin + timedelta(days=1)
    y = fin_inc.year - f_ini.year
    m = fin_inc.month - f_ini.month
    d = fin_inc.day - f_ini.day
    if d < 0:
        m -= 1
        d += 30
    if m < 0:
        y -= 1
        m += 12
    # Normalizar 30 días -> +1 mes
    if d >= 30:
        m += d // 30
        d = d % 30
    if m >= 12:
        y += m // 12
        m = m % 12
    return (max(0, y), max(0, m), max(0, d))


def _meses_calendario_completos(f_ini_emp, f_sem_ini, f_sem_fin):
    """
    Para Gratificación (Ley 27735): cuenta SOLO meses calendario completos dentro de [f_sem_ini, f_sem_fin]
    en los que el trabajador estuvo vigente desde el día 1 hasta el último día del mes.
    """
    if not f_ini_emp or f_ini_emp > f_sem_fin:
        return 0
    cur_y, cur_m = f_sem_ini.year, f_sem_ini.month
    meses = 0
    while (cur_y, cur_m) <= (f_sem_fin.year, f_sem_fin.month):
        d1 = date(cur_y, cur_m, 1)
        last_d = date(cur_y, cur_m, calendar.monthrange(cur_y, cur_m)[1])
        if f_ini_emp <= d1 and f_sem_fin >= last_d:
            meses += 1
        cur_m += 1
        if cur_m > 12:
            cur_m = 1
            cur_y += 1
    return meses


def _factor_beneficio_regimen(regimen_laboral):
    """GENERAL -> 1.0 (100%), MYPE_PEQUENA -> 0.5 (50%), MYPE_MICRO -> 0.0 (no aplica Grati/CTS)."""
    r = str(regimen_laboral or "GENERAL").strip().upper()
    if r == "MYPE_MICRO":
        return 0.0
    if r == "MYPE_PEQUENA":
        return 0.5
    return 1.0


def _factor_vacaciones_regimen(regimen_laboral):
    """GENERAL -> 1.0 (30d/año), MYPE_PEQUENA / MYPE_MICRO -> 0.5 (15d/año)."""
    r = str(regimen_laboral or "GENERAL").strip().upper()
    if r in ("MYPE_PEQUENA", "MYPE_MICRO"):
        return 0.5
    return 1.0


def registrar_planilla_beneficios(
    app, db, Usuario, Empleado, Remuneracion, DatosBancarios,
    EmpleadoPlanillaPerfil, areas=None, validador_permiso=None,
):
    """Registra modelos y rutas de Gratificaciones, CTS y Liquidaciones de Cese."""

    class PlanillaBeneficioPeriodo(db.Model):
        __tablename__ = "planilla_beneficio_periodo"
        id = db.Column(db.Integer, primary_key=True)
        tipo = db.Column(db.String(20), nullable=False, index=True)  # GRATIFICACION | CTS
        anio = db.Column(db.Integer, nullable=False, index=True)
        semestre = db.Column(db.Integer, nullable=False)  # 1 (Jul / May) | 2 (Dic / Nov)
        nombre = db.Column(db.String(100), nullable=False)
        fecha_inicio = db.Column(db.Date, nullable=False)
        fecha_fin = db.Column(db.Date, nullable=False)
        regimen_laboral = db.Column(db.String(25), nullable=False, default="GENERAL")
        estado = db.Column(db.String(20), nullable=False, default="BORRADOR")
        creado_por = db.Column(db.String(120), nullable=True)
        creado_en = db.Column(db.DateTime, default=_ahora_lima)

        __table_args__ = (
            db.UniqueConstraint("tipo", "anio", "semestre", name="uq_pl_ben_tipo_anio_sem"),
        )

    class PlanillaBeneficioDetalle(db.Model):
        __tablename__ = "planilla_beneficio_detalle"
        id = db.Column(db.Integer, primary_key=True)
        periodo_id = db.Column(db.Integer, db.ForeignKey("planilla_beneficio_periodo.id", ondelete="CASCADE"), nullable=False, index=True)
        empleado_id = db.Column(db.Integer, nullable=False, index=True)

        dni = db.Column(db.String(25), nullable=True)
        apellidos_nombres = db.Column(db.String(260), nullable=False)
        area = db.Column(db.String(120), nullable=True)
        cargo = db.Column(db.String(180), nullable=True)
        fecha_ingreso = db.Column(db.Date, nullable=True)
        regimen_pension = db.Column(db.String(30), nullable=False, default="ONP")

        sueldo_basico = db.Column(db.Numeric(10, 2), nullable=False, default=0)
        asig_familiar = db.Column(db.Numeric(10, 2), nullable=False, default=0)
        prom_variables_6m = db.Column(db.Numeric(10, 2), nullable=False, default=0)
        sexto_gratificacion = db.Column(db.Numeric(10, 2), nullable=False, default=0)
        rem_computable = db.Column(db.Numeric(10, 2), nullable=False, default=0)

        meses_computables = db.Column(db.Integer, nullable=False, default=0)
        dias_computables = db.Column(db.Integer, nullable=False, default=0)
        faltas_injust = db.Column(db.Integer, nullable=False, default=0)

        monto_bruto = db.Column(db.Numeric(10, 2), nullable=False, default=0)
        bonif_extra_pct = db.Column(db.Numeric(5, 2), nullable=False, default=9.00)
        bonif_extra_monto = db.Column(db.Numeric(10, 2), nullable=False, default=0)
        descuentos = db.Column(db.Numeric(10, 2), nullable=False, default=0)
        neto_pagar = db.Column(db.Numeric(10, 2), nullable=False, default=0)

        banco = db.Column(db.String(80), nullable=True)
        numero_cuenta = db.Column(db.String(60), nullable=True)
        cci = db.Column(db.String(60), nullable=True)
        cuenta_cts = db.Column(db.String(80), nullable=True)
        observaciones = db.Column(db.String(300), nullable=True)
        actualizado_en = db.Column(db.DateTime, default=_ahora_lima, onupdate=_ahora_lima)

        __table_args__ = (
            db.UniqueConstraint("periodo_id", "empleado_id", name="uq_pl_ben_det_per_emp"),
        )

    class PlanillaLiquidacionCese(db.Model):
        __tablename__ = "planilla_liquidacion_cese"
        id = db.Column(db.Integer, primary_key=True)
        codigo = db.Column(db.String(40), unique=True, nullable=False)
        empleado_id = db.Column(db.Integer, nullable=False, index=True)

        dni = db.Column(db.String(25), nullable=True)
        apellidos_nombres = db.Column(db.String(260), nullable=False)
        area = db.Column(db.String(120), nullable=True)
        cargo = db.Column(db.String(180), nullable=True)
        tipo_contrato = db.Column(db.String(40), nullable=False, default="PLAZO_FIJO")  # INDETERMINADO | PLAZO_FIJO
        fecha_ingreso = db.Column(db.Date, nullable=True)
        fecha_cese = db.Column(db.Date, nullable=False)
        fecha_fin_contrato = db.Column(db.Date, nullable=True)
        motivo_cese = db.Column(db.String(40), nullable=False, default="RENUNCIA")
        regimen_laboral = db.Column(db.String(25), nullable=False, default="GENERAL")

        regimen_pension = db.Column(db.String(30), nullable=False, default="ONP")
        tipo_comision = db.Column(db.String(15), nullable=False, default="MIXTA")
        cuspp = db.Column(db.String(25), nullable=True)
        exonerado_seguro_afp = db.Column(db.Boolean, nullable=False, default=False)

        sueldo_basico = db.Column(db.Numeric(10, 2), nullable=False, default=0)
        asig_familiar = db.Column(db.Numeric(10, 2), nullable=False, default=0)
        prom_variables_6m = db.Column(db.Numeric(10, 2), nullable=False, default=0)
        rem_computable = db.Column(db.Numeric(10, 2), nullable=False, default=0)

        tiempo_servicio_anios = db.Column(db.Integer, nullable=False, default=0)
        tiempo_servicio_meses = db.Column(db.Integer, nullable=False, default=0)
        tiempo_servicio_dias = db.Column(db.Integer, nullable=False, default=0)

        # Vacaciones vencidas y truncas
        vac_vencidas_dias = db.Column(db.Integer, nullable=False, default=0)
        vac_vencidas_monto = db.Column(db.Numeric(10, 2), nullable=False, default=0)
        vac_truncas_meses = db.Column(db.Integer, nullable=False, default=0)
        vac_truncas_dias = db.Column(db.Integer, nullable=False, default=0)
        vac_truncas_monto = db.Column(db.Numeric(10, 2), nullable=False, default=0)
        vac_afp_onp_desc = db.Column(db.Numeric(10, 2), nullable=False, default=0)

        # Gratificación trunca
        grati_trunca_meses = db.Column(db.Integer, nullable=False, default=0)
        grati_trunca_monto = db.Column(db.Numeric(10, 2), nullable=False, default=0)
        grati_bonif_extra_monto = db.Column(db.Numeric(10, 2), nullable=False, default=0)

        # CTS trunca
        cts_trunca_meses = db.Column(db.Integer, nullable=False, default=0)
        cts_trunca_dias = db.Column(db.Integer, nullable=False, default=0)
        cts_trunca_sexto_grati = db.Column(db.Numeric(10, 2), nullable=False, default=0)
        cts_trunca_monto = db.Column(db.Numeric(10, 2), nullable=False, default=0)

        # Otros ingresos al cese
        rem_pendiente_dias = db.Column(db.Integer, nullable=False, default=0)
        rem_pendiente_monto = db.Column(db.Numeric(10, 2), nullable=False, default=0)
        movilidad_pendiente = db.Column(db.Numeric(10, 2), nullable=False, default=0)
        indemnizacion_despido = db.Column(db.Numeric(10, 2), nullable=False, default=0)
        otros_ingresos = db.Column(db.Numeric(10, 2), nullable=False, default=0)

        # Descuentos y cruce de equipos móviles
        desc_equipos_moviles = db.Column(db.Numeric(10, 2), nullable=False, default=0)
        desc_equipos_detalle = db.Column(db.String(350), nullable=True)
        equipos_pendientes_devolver = db.Column(db.String(400), nullable=True)
        desc_adelantos = db.Column(db.Numeric(10, 2), nullable=False, default=0)
        desc_retencion_judicial = db.Column(db.Numeric(10, 2), nullable=False, default=0)
        otros_descuentos = db.Column(db.Numeric(10, 2), nullable=False, default=0)

        total_ingresos = db.Column(db.Numeric(10, 2), nullable=False, default=0)
        total_descuentos = db.Column(db.Numeric(10, 2), nullable=False, default=0)
        neto_liquidacion = db.Column(db.Numeric(10, 2), nullable=False, default=0)
        essalud_empleador = db.Column(db.Numeric(10, 2), nullable=False, default=0)

        banco_cts = db.Column(db.String(100), nullable=True)
        estado = db.Column(db.String(20), nullable=False, default="BORRADOR")  # BORRADOR | PAGADA | ANULADA
        fecha_pago = db.Column(db.Date, nullable=True)
        observaciones = db.Column(db.String(400), nullable=True)
        creado_por = db.Column(db.String(120), nullable=True)
        creado_en = db.Column(db.DateTime, default=_ahora_lima)

    tablas_ok = {"listo": False}
    tablas_lock = threading.Lock()

    def _asegurar_tablas():
        if tablas_ok["listo"]:
            return True
        with tablas_lock:
            if tablas_ok["listo"]:
                return True
            try:
                for tbl in (
                    PlanillaBeneficioPeriodo.__table__,
                    PlanillaBeneficioDetalle.__table__,
                    PlanillaLiquidacionCese.__table__,
                ):
                    tbl.create(db.engine, checkfirst=True)
                tablas_ok["listo"] = True
                return True
            except Exception:
                log.error("Beneficios: error creando tablas:\n%s", traceback.format_exc())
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
        _asegurar_tablas()
        u = _usuario_actual()
        if not u:
            return None, (jsonify({"error": "Sesión expirada. Inicia sesión nuevamente."}), 401)
        if validador_permiso is not None:
            cod = "planilla.ver" if accion == "ver" else ("planilla.cerrar" if accion == "cerrar" else "planilla.gestionar")
            if not validador_permiso(u, cod):
                return None, (jsonify({"error": "No tienes permisos para esta acción en Planilla y Beneficios."}), 403)
        return u, None

    def _cfg_empresa():
        fn = app.extensions.get("planilla_obtener_empresa")
        if callable(fn):
            return fn()
        return {
            "razon_social": "CONSORCIO ECMAN - RADIAN",
            "ruc": "20613269381",
            "rmv": 1130.0,
            "essalud_pct": 9.0,
            "onp_pct": 13.0,
            "afp_fondo_pct": 10.0,
            "afp_seguro_pct": 1.37,
            "afp_tope_seguro": 13391.47,
            "afp_integra_flujo": 1.55,
            "afp_prima_flujo": 1.60,
            "afp_profuturo_flujo": 1.69,
            "afp_habitat_flujo": 1.47,
            "regimen_laboral": "GENERAL",
        }

    def _tasa_pension_total(cfg, regimen, tipo_comision, exonerado_seguro=False):
        reg = str(regimen or "ONP").strip().upper()
        com = str(tipo_comision or "MIXTA").strip().upper()
        if reg == "SIN_REGIMEN":
            return 0.0
        if reg == "ONP" or not reg.startswith("AFP"):
            return float(cfg.get("onp_pct", 13.0)) / 100.0
        fondo = float(cfg.get("afp_fondo_pct", 10.0)) / 100.0
        seg = 0.0 if exonerado_seguro else (float(cfg.get("afp_seguro_pct", 1.37)) / 100.0)
        com_map = {
            "AFP_INTEGRA": float(cfg.get("afp_integra_flujo", 1.55)),
            "AFP_PRIMA": float(cfg.get("afp_prima_flujo", 1.60)),
            "AFP_PROFUTURO": float(cfg.get("afp_profuturo_flujo", 1.69)),
            "AFP_HABITAT": float(cfg.get("afp_habitat_flujo", 1.47)),
        }
        c_pct = (com_map.get(reg, 1.55) / 100.0) if com == "FLUJO" else 0.0
        return fondo + seg + c_pct

    def _contar_faltas_rango(f_ini, f_fin):
        """Cuenta faltas injustificadas ('F') por empleado en [f_ini, f_fin]."""
        res = {}
        vistos = set()
        modelos_vistos = set()
        for ca in (areas or {}).values():
            M = ca.get("modelo")
            if M is None or M in modelos_vistos:
                continue
            modelos_vistos.add(M)
            try:
                filas = M.query.filter(M.fec_asist >= f_ini, M.fec_asist <= f_fin, M.estado == "F").all()
                for f in filas:
                    if not f.id_empleado or not f.fec_asist:
                        continue
                    key = (int(f.id_empleado), f.fec_asist)
                    if key not in vistos:
                        vistos.add(key)
                        res[int(f.id_empleado)] = res.get(int(f.id_empleado), 0) + 1
            except Exception:
                db.session.rollback()
        return res

    def _prom_variables_semestre(f_ini, f_fin):
        """Promedio de remuneraciones variables (HE + Dom/Fer + Comisiones) en planillas mensuales del semestre."""
        res = {}
        try:
            rows = db.session.execute(text("""
                SELECT d.empleado_id,
                       COUNT(*) AS n_meses,
                       COALESCE(SUM(d.he_25_monto + d.he_35_monto + d.domingos_feriados_monto + d.comisiones), 0) AS suma_var
                FROM planilla_detalle d
                JOIN planilla_periodo p ON p.id = d.periodo_id
                WHERE p.fecha_fin >= :ini AND p.fecha_inicio <= :fin
                  AND (d.he_25_monto + d.he_35_monto + d.domingos_feriados_monto + d.comisiones) > 0
                GROUP BY d.empleado_id
            """), {"ini": f_ini, "fin": f_fin}).fetchall()
            for r in rows:
                eid, nm, sv = int(r[0]), int(r[1] or 0), float(r[2] or 0.0)
                if nm >= 3:  # Regularidad legal D.S. 001-97-TR Art. 16 (>= 3 de 6 meses)
                    res[eid] = _r2(sv / 6.0)
        except Exception:
            db.session.rollback()
        return res

    def _ultima_grati_por_empleado(anio, semestre_cts):
        """Obtiene última gratificación bruta (Jul para CTS Nov; Dic anterior para CTS May)."""
        res = {}
        try:
            target_anio = (anio - 1) if semestre_cts == 1 else anio
            target_sem = 2 if semestre_cts == 1 else 1
            rows = db.session.execute(text("""
                SELECT d.empleado_id, d.monto_bruto
                FROM planilla_beneficio_detalle d
                JOIN planilla_beneficio_periodo p ON p.id = d.periodo_id
                WHERE p.tipo = 'GRATIFICACION' AND p.anio = :a AND p.semestre = :s
            """), {"a": target_anio, "s": target_sem}).fetchall()
            for r in rows:
                res[int(r[0])] = _r2(r[1])
        except Exception:
            db.session.rollback()
        return res

    def _recalcular_beneficio_fila(det, periodo):
        factor = _factor_beneficio_regimen(periodo.regimen_laboral)
        es_cts = str(periodo.tipo or "").upper() == "CTS"
        sb = _to_float(det.sueldo_basico)
        af = _to_float(det.asig_familiar)
        pv = _to_float(det.prom_variables_6m)
        sg = _to_float(det.sexto_gratificacion) if es_cts else 0.0
        rem_c = _r2(sb + af + pv + sg)
        det.rem_computable = rem_c

        meses = max(0, min(6, int(det.meses_computables or 0)))
        dias = max(0, min(29, int(det.dias_computables or 0)))
        faltas = max(0, int(det.faltas_injust or 0))
        desc = max(0.0, _to_float(det.descuentos))

        if es_cts:
            dias_tot = max(0, meses * 30 + dias - faltas)
            m_ef = dias_tot // 30
            d_ef = dias_tot % 30
            bruto = _r2(((rem_c * factor) / 12.0) * m_ef + ((rem_c * factor) / 360.0) * d_ef) if (rem_c > 0 and factor > 0 and dias_tot >= 30) else 0.0
            det.monto_bruto = bruto
            det.bonif_extra_pct = 0.0
            det.bonif_extra_monto = 0.0
            det.neto_pagar = _r2(max(0.0, bruto - desc))
        else:
            # Gratificación: solo meses calendario completos - 1/30 por falta injustificada
            bruto_m = ((rem_c * factor) / 6.0) * meses
            desc_fal = ((rem_c * factor) / 180.0) * faltas
            bruto = _r2(max(0.0, bruto_m - desc_fal)) if (rem_c > 0 and factor > 0 and meses > 0) else 0.0
            pct_b = _to_float(det.bonif_extra_pct, 9.0)
            bonif = _r2(bruto * (pct_b / 100.0)) if bruto > 0 else 0.0
            det.monto_bruto = bruto
            det.bonif_extra_monto = bonif
            det.neto_pagar = _r2(max(0.0, bruto + bonif - desc))
        det.actualizado_en = _ahora_lima()
        return det

    def _ben_det_to_dict(d):
        return {
            "id": d.id,
            "periodo_id": d.periodo_id,
            "empleado_id": d.empleado_id,
            "dni": d.dni or "",
            "apellidos_nombres": d.apellidos_nombres or "",
            "area": d.area or "",
            "cargo": d.cargo or "",
            "fecha_ingreso": d.fecha_ingreso.isoformat() if d.fecha_ingreso else "",
            "regimen_pension": d.regimen_pension or "ONP",
            "sueldo_basico": _r2(d.sueldo_basico),
            "asig_familiar": _r2(d.asig_familiar),
            "prom_variables_6m": _r2(d.prom_variables_6m),
            "sexto_gratificacion": _r2(d.sexto_gratificacion),
            "rem_computable": _r2(d.rem_computable),
            "meses_computables": int(d.meses_computables or 0),
            "dias_computables": int(d.dias_computables or 0),
            "faltas_injust": int(d.faltas_injust or 0),
            "monto_bruto": _r2(d.monto_bruto),
            "bonif_extra_pct": _r2(d.bonif_extra_pct),
            "bonif_extra_monto": _r2(d.bonif_extra_monto),
            "descuentos": _r2(d.descuentos),
            "neto_pagar": _r2(d.neto_pagar),
            "banco": d.banco or "",
            "numero_cuenta": d.numero_cuenta or "",
            "cci": d.cci or "",
            "cuenta_cts": d.cuenta_cts or "",
            "observaciones": d.observaciones or "",
        }

    # =========================================================================
    # 1. PLANILLAS SEMESTRALES: GRATIFICACIONES (JUL/DIC) Y CTS (MAY/NOV)
    # =========================================================================
    @app.route("/api/planilla/beneficios/periodos", methods=["GET"])
    def api_ben_listar_periodos():
        _, err = _exigir("ver")
        if err:
            return err
        periodos = PlanillaBeneficioPeriodo.query.order_by(
            PlanillaBeneficioPeriodo.anio.desc(), PlanillaBeneficioPeriodo.semestre.desc(), PlanillaBeneficioPeriodo.tipo.asc()
        ).all()
        stats = {}
        try:
            rows = db.session.execute(text("""
                SELECT periodo_id, COUNT(*), COALESCE(SUM(monto_bruto),0), COALESCE(SUM(bonif_extra_monto),0), COALESCE(SUM(neto_pagar),0)
                FROM planilla_beneficio_detalle GROUP BY periodo_id
            """)).fetchall()
            for r in rows:
                stats[int(r[0])] = r[1:]
        except Exception:
            db.session.rollback()
        out = []
        for p in periodos:
            st = stats.get(p.id, (0, 0, 0, 0))
            out.append({
                "id": p.id, "tipo": p.tipo, "anio": p.anio, "semestre": p.semestre,
                "nombre": p.nombre, "fecha_inicio": p.fecha_inicio.isoformat(),
                "fecha_fin": p.fecha_fin.isoformat(), "regimen_laboral": p.regimen_laboral,
                "estado": p.estado, "trabajadores": int(st[0] or 0),
                "monto_bruto": _r2(st[1]), "bonif_extra": _r2(st[2]), "neto_pagar": _r2(st[3]),
            })
        return jsonify({"ok": True, "periodos": out})

    @app.route("/api/planilla/beneficios/generar", methods=["POST"])
    def api_ben_generar():
        u, err = _exigir("gestionar")
        if err:
            return err
        data = request.get_json(silent=True) or {}
        tipo = str(data.get("tipo") or "GRATIFICACION").strip().upper()
        if tipo not in ("GRATIFICACION", "CTS"):
            return jsonify({"error": "Tipo inválido (GRATIFICACION o CTS)."}), 400
        anio = int(data.get("anio") or _ahora_lima().year)
        sem = int(data.get("semestre") or (1 if _ahora_lima().month <= 7 else 2))
        if sem not in (1, 2):
            return jsonify({"error": "Semestre inválido (1 o 2)."}), 400

        cfg = _cfg_empresa()
        reg_lab = str(data.get("regimen_laboral") or cfg.get("regimen_laboral") or "GENERAL").strip().upper()

        if tipo == "GRATIFICACION":
            if sem == 1:
                f_ini, f_fin = date(anio, 1, 1), date(anio, 6, 30)
                nombre = f"Gratificación Julio {anio}"
            else:
                f_ini, f_fin = date(anio, 7, 1), date(anio, 12, 31)
                nombre = f"Gratificación Diciembre {anio}"
        else:
            if sem == 1:
                f_ini, f_fin = date(anio - 1, 11, 1), date(anio, 4, 30)
                nombre = f"CTS Mayo {anio}"
            else:
                f_ini, f_fin = date(anio, 5, 1), date(anio, 10, 31)
                nombre = f"CTS Noviembre {anio}"

        per = PlanillaBeneficioPeriodo.query.filter_by(tipo=tipo, anio=anio, semestre=sem).first()
        if per:
            if per.estado == "CERRADA":
                return jsonify({"error": f"{per.nombre} ya está CERRADA. Reábrela antes de resincronizar."}), 409
            per.regimen_laboral = reg_lab
        else:
            per = PlanillaBeneficioPeriodo(
                tipo=tipo, anio=anio, semestre=sem, nombre=nombre,
                fecha_inicio=f_ini, fecha_fin=f_fin, regimen_laboral=reg_lab,
                estado="BORRADOR", creado_por=getattr(u, "user", "RRHH"),
            )
            db.session.add(per)
            db.session.flush()

        empleados = Empleado.query.order_by(Empleado.apellidos.asc(), Empleado.nombres.asc()).all()
        ids = [e.id_empleado for e in empleados]
        rems = {r.empleado_id: r for r in Remuneracion.query.filter(Remuneracion.empleado_id.in_(ids)).all()} if ids else {}
        perfs = {p.empleado_id: p for p in EmpleadoPlanillaPerfil.query.filter(EmpleadoPlanillaPerfil.empleado_id.in_(ids)).all()} if ids else {}
        bancos = {b.empleado_id: b for b in DatosBancarios.query.filter(DatosBancarios.empleado_id.in_(ids)).all()} if ids else {}
        faltas_map = _contar_faltas_rango(f_ini, f_fin)
        prom_map = _prom_variables_semestre(f_ini, f_fin)
        grati_prev = _ultima_grati_por_empleado(anio, sem) if tipo == "CTS" else {}
        existentes = {d.empleado_id: d for d in PlanillaBeneficioDetalle.query.filter_by(periodo_id=per.id).all()}

        rmv = float(cfg.get("rmv", 1130.0))
        factor = _factor_beneficio_regimen(reg_lab)
        procesados = 0

        for emp in empleados:
            est_e = str(emp.estado or "ACTIVO").strip().upper()
            if est_e in ("CESADO", "INACTIVO", "BAJA") and (not emp.fecha_cese or emp.fecha_cese < f_fin):
                continue
            if emp.fecha_ingreso and emp.fecha_ingreso > f_fin:
                continue

            rem = rems.get(emp.id_empleado)
            pp = perfs.get(emp.id_empleado)
            ban = bancos.get(emp.id_empleado)
            sb = _to_float(rem.sueldo_basico if rem else 0.0)
            af_db = _to_float(rem.asignacion_familiar if rem else 0.0)
            tiene_af = (pp.tiene_asignacion_familiar if pp else False) or (af_db > 0)
            af = af_db if af_db > 0 else (_r2(rmv * 0.10) if tiene_af else 0.0)
            pv = _r2(prom_map.get(emp.id_empleado, 0.0))
            faltas = int(faltas_map.get(emp.id_empleado, 0))

            if tipo == "GRATIFICACION":
                meses_c = _meses_calendario_completos(emp.fecha_ingreso or f_ini, f_ini, f_fin)
                dias_c = 0
                sexto_g = 0.0
            else:
                ini_ef = max(f_ini, emp.fecha_ingreso) if emp.fecha_ingreso else f_ini
                _, m_c, d_c = _diferencia_comercial_360(ini_ef, f_fin)
                meses_c = min(6, m_c)
                dias_c = 0 if meses_c >= 6 else d_c
                # 1/6 de última gratificación (si no hay en tabla aún, estima 1/6 de (sb+af+pv)*factor si laboró antes del inicio del semestre)
                if emp.id_empleado in grati_prev:
                    sexto_g = _r2(grati_prev[emp.id_empleado] / 6.0)
                elif emp.fecha_ingreso and emp.fecha_ingreso <= f_ini and factor > 0:
                    sexto_g = _r2(((sb + af + pv) * factor) / 6.0)
                else:
                    sexto_g = 0.0

            nombre_full = f"{emp.apellidos or ''} {emp.nombres or ''}".strip() if emp.apellidos else (emp.nombres or f"Empleado {emp.id_empleado}")
            det = existentes.get(emp.id_empleado)
            es_nuevo = det is None
            if es_nuevo:
                det = PlanillaBeneficioDetalle(periodo_id=per.id, empleado_id=emp.id_empleado)
                db.session.add(det)

            det.dni = emp.dni or ""
            det.apellidos_nombres = nombre_full
            det.area = emp.area or ""
            det.cargo = emp.cargo or ""
            det.fecha_ingreso = emp.fecha_ingreso
            det.regimen_pension = (pp.regimen_pension if pp else "ONP") or "ONP"
            det.sueldo_basico = sb
            det.asig_familiar = af
            det.prom_variables_6m = pv
            det.sexto_gratificacion = sexto_g
            det.meses_computables = meses_c
            det.dias_computables = dias_c
            det.faltas_injust = faltas
            tiene_eps = _to_float(pp.eps_mensual if pp else 0.0) > 0
            det.bonif_extra_pct = 6.75 if (tipo == "GRATIFICACION" and tiene_eps) else (9.00 if tipo == "GRATIFICACION" else 0.0)
            det.banco = (ban.banco if ban else "") or ""
            det.numero_cuenta = (ban.numero_cuenta if ban else "") or ""
            det.cci = (ban.cci if ban else "") or ""
            _recalcular_beneficio_fila(det, per)
            procesados += 1

        db.session.commit()
        return jsonify({
            "ok": True, "periodo_id": per.id, "nombre": per.nombre, "procesados": procesados,
            "mensaje": f"{per.nombre} generada ({procesados} colaboradores · Régimen {reg_lab}).",
        })

    @app.route("/api/planilla/beneficios/periodos/<int:periodo_id>", methods=["GET"])
    def api_ben_detalle(periodo_id):
        _, err = _exigir("ver")
        if err:
            return err
        per = PlanillaBeneficioPeriodo.query.get_or_404(periodo_id)
        filas = PlanillaBeneficioDetalle.query.filter_by(periodo_id=per.id).order_by(
            PlanillaBeneficioDetalle.apellidos_nombres.asc()
        ).all()
        items = [_ben_det_to_dict(d) for d in filas]
        tot = {
            "trabajadores": len(items),
            "con_monto": sum(1 for x in items if x["neto_pagar"] > 0),
            "monto_bruto": _r2(sum(x["monto_bruto"] for x in items)),
            "bonif_extra": _r2(sum(x["bonif_extra_monto"] for x in items)),
            "descuentos": _r2(sum(x["descuentos"] for x in items)),
            "neto_pagar": _r2(sum(x["neto_pagar"] for x in items)),
        }
        return jsonify({
            "ok": True,
            "periodo": {
                "id": per.id, "tipo": per.tipo, "anio": per.anio, "semestre": per.semestre,
                "nombre": per.nombre, "fecha_inicio": per.fecha_inicio.isoformat(),
                "fecha_fin": per.fecha_fin.isoformat(), "regimen_laboral": per.regimen_laboral,
                "estado": per.estado,
            },
            "totales": tot,
            "areas": sorted({x["area"] for x in items if x["area"]}),
            "items": items,
        })

    @app.route("/api/planilla/beneficios/detalle/<int:det_id>", methods=["PUT"])
    def api_ben_editar_fila(det_id):
        _, err = _exigir("gestionar")
        if err:
            return err
        det = PlanillaBeneficioDetalle.query.get_or_404(det_id)
        per = PlanillaBeneficioPeriodo.query.get_or_404(det.periodo_id)
        if per.estado == "CERRADA":
            return jsonify({"error": "No se puede editar una planilla CERRADA."}), 409
        data = request.get_json(silent=True) or {}
        for c in ("sueldo_basico", "asig_familiar", "prom_variables_6m", "sexto_gratificacion", "bonif_extra_pct", "descuentos"):
            if c in data:
                setattr(det, c, _r2(max(0.0, _to_float(data[c]))))
        for c in ("meses_computables", "dias_computables", "faltas_injust"):
            if c in data:
                setattr(det, c, max(0, int(float(data[c] or 0))))
        if "cuenta_cts" in data:
            det.cuenta_cts = str(data["cuenta_cts"] or "").strip()[:78]
        if "observaciones" in data:
            det.observaciones = str(data["observaciones"] or "").strip()[:295]
        _recalcular_beneficio_fila(det, per)
        db.session.commit()
        return jsonify({"ok": True, "item": _ben_det_to_dict(det)})

    @app.route("/api/planilla/beneficios/periodos/<int:periodo_id>/estado", methods=["POST"])
    def api_ben_estado(periodo_id):
        _, err = _exigir("cerrar")
        if err:
            return err
        per = PlanillaBeneficioPeriodo.query.get_or_404(periodo_id)
        nuevo = str((request.get_json(silent=True) or {}).get("estado") or "").strip().upper()
        if nuevo not in ("CERRADA", "BORRADOR"):
            return jsonify({"error": "Estado no válido."}), 400
        per.estado = nuevo
        db.session.commit()
        return jsonify({"ok": True, "estado": per.estado, "mensaje": f"{per.nombre} marcada como {per.estado}."})

    @app.route("/api/planilla/beneficios/periodos/<int:periodo_id>", methods=["DELETE"])
    def api_ben_eliminar(periodo_id):
        _, err = _exigir("cerrar")
        if err:
            return err
        per = PlanillaBeneficioPeriodo.query.get_or_404(periodo_id)
        if per.estado == "CERRADA":
            return jsonify({"error": "Reabre la planilla antes de eliminarla."}), 409
        PlanillaBeneficioDetalle.query.filter_by(periodo_id=per.id).delete()
        db.session.delete(per)
        db.session.commit()
        return jsonify({"ok": True, "mensaje": f"Borrador {per.nombre} eliminado."})

    @app.route("/api/planilla/beneficios/periodos/<int:periodo_id>/excel", methods=["GET"])
    def api_ben_excel(periodo_id):
        _, err = _exigir("ver")
        if err:
            return err
        import openpyxl
        from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
        from openpyxl.utils import get_column_letter

        per = PlanillaBeneficioPeriodo.query.get_or_404(periodo_id)
        cfg = _cfg_empresa()
        es_cts = per.tipo == "CTS"
        filas = PlanillaBeneficioDetalle.query.filter_by(periodo_id=per.id).order_by(
            PlanillaBeneficioDetalle.apellidos_nombres.asc()
        ).all()

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "PLANILLA CTS" if es_cts else "PLANILLA GRATIFICACION"
        fill_b = PatternFill("solid", fgColor="B45309" if es_cts else "3730A3")
        fill_h = PatternFill("solid", fgColor="1E293B")
        fill_t = PatternFill("solid", fgColor="FEF3C7" if es_cts else "E0E7FF")
        thin = Side(border_style="thin", color="CBD5E1")
        borde = Border(left=thin, right=thin, top=thin, bottom=thin)

        hdrs = [
            "N°", "DNI", "APELLIDOS Y NOMBRES", "ÁREA", "CARGO", "F. INGRESO",
            "BÁSICO", "ASIG. FAM.", "PROM. VAR. 6M",
            "1/6 GRATIF." if es_cts else "MESES COMP.",
            "REM. COMPUTABLE",
            "MESES / DÍAS" if es_cts else "FALTAS (F)",
            "CTS BRUTO (S/)" if es_cts else "GRATIFICACIÓN (S/)",
            "DESCUENTOS (S/)" if es_cts else "BONIF. EXTRAORD. 9%",
            "NETO DEPÓSITO CTS" if es_cts else "NETO A PAGAR",
            "BANCO", "CUENTA / CTS", "CCI", "OBSERVACIONES",
        ]
        ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=len(hdrs))
        ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=len(hdrs))
        c1 = ws.cell(1, 1, f"{per.nombre.upper()} — {cfg.get('razon_social','')}")
        c1.font = Font(name="Calibri", size=13, bold=True, color="FFFFFF")
        c1.fill = fill_b
        c2 = ws.cell(2, 1, f"RUC {cfg.get('ruc','')} · Semestre {per.fecha_inicio.strftime('%d/%m/%Y')} al {per.fecha_fin.strftime('%d/%m/%Y')} · Régimen: {per.regimen_laboral}")
        c2.font = Font(name="Calibri", size=10, italic=True, color="FFFFFF")
        c2.fill = fill_b

        for i, h in enumerate(hdrs, 1):
            c = ws.cell(4, i, h)
            c.font = Font(name="Calibri", size=9, bold=True, color="FFFFFF")
            c.fill = fill_b if i in (13, 14, 15) else fill_h
            c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            c.border = borde
        ws.row_dimensions[4].height = 26

        r = 5
        s_br = s_bo = s_ne = 0.0
        for idx, d in enumerate(filas, 1):
            s_br = _r2(s_br + _to_float(d.monto_bruto))
            s_bo = _r2(s_bo + (_to_float(d.descuentos) if es_cts else _to_float(d.bonif_extra_monto)))
            s_ne = _r2(s_ne + _to_float(d.neto_pagar))
            vals = [
                idx, d.dni or "", d.apellidos_nombres, d.area or "", d.cargo or "",
                d.fecha_ingreso.strftime("%d/%m/%Y") if d.fecha_ingreso else "",
                _r2(d.sueldo_basico), _r2(d.asig_familiar), _r2(d.prom_variables_6m),
                _r2(d.sexto_gratificacion) if es_cts else int(d.meses_computables or 0),
                _r2(d.rem_computable),
                f"{int(d.meses_computables or 0)}m {int(d.dias_computables or 0)}d" if es_cts else int(d.faltas_injust or 0),
                _r2(d.monto_bruto),
                _r2(d.descuentos) if es_cts else _r2(d.bonif_extra_monto),
                _r2(d.neto_pagar),
                d.banco or "", d.cuenta_cts or d.numero_cuenta or "", d.cci or "", d.observaciones or "",
            ]
            for ci, val in enumerate(vals, 1):
                c = ws.cell(r, ci, val)
                c.font = Font(name="Calibri", size=9, bold=(ci == 15))
                c.border = borde
                if ci in (7, 8, 9, 11, 13, 14, 15) or (es_cts and ci == 10):
                    c.number_format = "#,##0.00"
                    c.alignment = Alignment(horizontal="right")
                elif ci in (1, 12) or (not es_cts and ci == 10):
                    c.alignment = Alignment(horizontal="center")
            r += 1

        ws.cell(r, 3, f"TOTALES ({len(filas)} COLABORADORES)").font = Font(name="Calibri", size=9, bold=True)
        for ci, val in ((13, s_br), (14, s_bo), (15, s_ne)):
            c = ws.cell(r, ci, val)
            c.font = Font(name="Calibri", size=9, bold=True)
            c.number_format = "#,##0.00"
        for ci in range(1, len(hdrs) + 1):
            ws.cell(r, ci).fill = fill_t
            ws.cell(r, ci).border = borde
        ws.freeze_panes = "D5"
        for col in ws.columns:
            cl = get_column_letter(col[0].column)
            ws.column_dimensions[cl].width = min(32, max(10, max(len(str(x.value or "")) for x in col if x.row > 2) + 3))

        buf = BytesIO()
        wb.save(buf)
        buf.seek(0)
        fname = f"Planilla_{per.tipo}_{per.anio}_S{per.semestre}.xlsx"
        return send_file(buf, as_attachment=True, download_name=fname, mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

    @app.route("/api/planilla/beneficios/detalle/<int:det_id>/boleta_pdf", methods=["GET"])
    def api_ben_boleta_ind_pdf(det_id):
        _, err = _exigir("ver")
        if err:
            return err
        from .planilla_beneficios_pdf import generar_pdf_beneficio_individual, _nombre_seguro
        det = PlanillaBeneficioDetalle.query.get_or_404(det_id)
        per = PlanillaBeneficioPeriodo.query.get_or_404(det.periodo_id)
        cfg = _cfg_empresa()
        dup = str(request.args.get("duplicado") or "0").strip().lower() in ("1", "true", "si")
        buf = generar_pdf_beneficio_individual(det, per, cfg, duplicado=dup)
        pref = "LiquidacionCTS" if per.tipo == "CTS" else "BoletaGratificacion"
        fname = f"{pref}_{per.anio}_S{per.semestre}_{_nombre_seguro(det.dni)}_{_nombre_seguro(det.apellidos_nombres)}.pdf"
        return send_file(buf, as_attachment=True, download_name=fname, mimetype="application/pdf")

    @app.route("/api/planilla/beneficios/periodos/<int:periodo_id>/boletas_pdf", methods=["GET"])
    def api_ben_boletas_masivo_pdf(periodo_id):
        _, err = _exigir("ver")
        if err:
            return err
        from .planilla_beneficios_pdf import generar_pdf_beneficio_masivo, generar_zip_beneficio_individuales
        per = PlanillaBeneficioPeriodo.query.get_or_404(periodo_id)
        cfg = _cfg_empresa()
        modo = str(request.args.get("modo") or "2x1").strip().lower()
        filas = [
            d for d in PlanillaBeneficioDetalle.query.filter_by(periodo_id=per.id)
            .order_by(PlanillaBeneficioDetalle.apellidos_nombres.asc()).all()
            if _r2(d.neto_pagar) > 0
        ]
        pref = "BoletasCTS" if per.tipo == "CTS" else "BoletasGratificacion"
        if modo == "zip":
            zbuf = generar_zip_beneficio_individuales(filas, per, cfg)
            return send_file(zbuf, as_attachment=True, download_name=f"{pref}_{per.anio}_S{per.semestre}_Individuales.zip", mimetype="application/zip")
        buf = generar_pdf_beneficio_masivo(filas, per, cfg, modo=("duplicado" if modo == "duplicado" else "2x1"))
        suf = "_OrigCargo_A4" if modo == "duplicado" else "_2porHoja_A4"
        return send_file(buf, as_attachment=True, download_name=f"{pref}_{per.anio}_S{per.semestre}{suf}.pdf", mimetype="application/pdf")

    # =========================================================================
    # 2. LIQUIDACIONES DE BENEFICIOS SOCIALES POR CESE
    # =========================================================================
    def _consultar_equipos_cese(empleado_id):
        """Consulta celulares/cargadores aún asignados sin devolver y saldo total pendiente de cuotas."""
        equipos_act = []
        saldo_desc = 0.0
        det_desc = []
        inc_ids = []
        try:
            asigs = db.session.execute(text("""
                SELECT a.codigo_acta, e.tipo_equipo, e.marca, e.modelo, COALESCE(e.imei1, e.numero_serie, '')
                FROM em_asignacion a
                JOIN em_equipo e ON e.id = a.equipo_id
                WHERE a.empleado_id = :eid AND a.estado = 'ACTIVA'
            """), {"eid": empleado_id}).fetchall()
            for r in asigs:
                equipos_act.append(f"{r[1]} {r[2]} {r[3]} ({r[4] or r[0]})".strip())
        except Exception:
            db.session.rollback()
        try:
            incs = db.session.execute(text("""
                SELECT i.id, i.codigo, i.tipo, i.monto_descuento,
                       COALESCE((SELECT SUM(c.monto_cuota) FROM planilla_descuento_cuota c
                                 WHERE c.incidencia_id = i.id AND c.estado = 'APLICADA'), 0) AS pagado
                FROM em_incidencia i
                WHERE i.empleado_id = :eid AND i.aplica_descuento = 1
                  AND COALESCE(i.monto_descuento, 0) > 0
                  AND i.estado_descuento IN ('PENDIENTE', 'EN_PLANILLA')
            """), {"eid": empleado_id}).fetchall()
            for r in incs:
                rest = _r2(max(0.0, float(r[3] or 0) - float(r[4] or 0)))
                if rest > 0.005:
                    saldo_desc = _r2(saldo_desc + rest)
                    det_desc.append(f"{r[1]} ({r[2]}: S/{rest:.2f})")
                    inc_ids.append(int(r[0]))
        except Exception:
            db.session.rollback()
        return equipos_act, saldo_desc, " | ".join(det_desc)[:340], inc_ids

    def _calcular_vac_vencidas_a_cese(emp, f_cese, ts_anios, reg_lab):
        """
        Calcula automáticamente las vacaciones vencidas pendientes del colaborador a la fecha de cese,
        cruzando años completos cumplidos, `rrhh_ausencia` (VACACIONES), marcas 'V' en asistencias
        y `rrhh_vacacion_ajuste` hasta `f_cese`.
        """
        dias_anio = 15 if str(reg_lab or "GENERAL").upper() in ("MYPE_PEQUENA", "MYPE_MICRO") else 30
        ganados_cumplidos = max(0, int(ts_anios or 0)) * dias_anio
        if ganados_cumplidos <= 0:
            return 0, 0, False

        gozados_rrhh = 0
        rangos_rrhh = []
        try:
            aus_rows = db.session.execute(text("""
                SELECT fecha_inicio, fecha_fin, dias_totales
                FROM rrhh_ausencia
                WHERE empleado_id = :eid
                  AND tipo = 'VACACIONES'
                  AND estado != 'ANULADA'
                  AND fecha_inicio <= :fc
            """), {"eid": emp.id_empleado, "fc": f_cese}).fetchall()
            for r in aus_rows:
                fi_a, ff_a, dt_a = r[0], r[1], int(r[2] or 0)
                if fi_a and ff_a:
                    rangos_rrhh.append((fi_a, ff_a))
                    if ff_a > f_cese:
                        dt_a = max(0, (f_cese - fi_a).days + 1)
                gozados_rrhh += max(0, dt_a)
        except Exception:
            db.session.rollback()

        # Contar marcas 'V' históricas en asistencias hasta f_cese fuera de los rangos RRHH
        fechas_v = set()
        modelos_vistos = set()
        for ca in (areas or {}).values():
            M = ca.get("modelo")
            if M is None or M in modelos_vistos:
                continue
            modelos_vistos.add(M)
            try:
                rows_v = db.session.query(M.fec_asist).filter(
                    M.id_empleado == emp.id_empleado,
                    M.estado == "V",
                    M.fec_asist <= f_cese,
                ).all()
                for (fv,) in rows_v:
                    if not fv:
                        continue
                    en_rrhh = any(fi <= fv <= ff for fi, ff in rangos_rrhh)
                    if not en_rrhh:
                        fechas_v.add(fv)
            except Exception:
                db.session.rollback()

        ajustes = 0.0
        try:
            aj_row = db.session.execute(text("""
                SELECT COALESCE(SUM(dias_consumidos), 0)
                FROM rrhh_vacacion_ajuste
                WHERE empleado_id = :eid
                  AND (fecha_referencia IS NULL OR fecha_referencia <= :fc)
            """), {"eid": emp.id_empleado, "fc": f_cese}).fetchone()
            ajustes = float(aj_row[0] or 0.0) if aj_row else 0.0
        except Exception:
            db.session.rollback()

        total_gozados = max(0, int(round(gozados_rrhh + len(fechas_v) + ajustes)))
        pendientes = max(0, ganados_cumplidos - total_gozados)
        # Alerta triple vacacional (Art. 23° D.L. 713) si acumula > 1 periodo completo sin gozar con >= 2 años
        alerta_triple = (int(ts_anios or 0) >= 2 and pendientes > dias_anio)
        return pendientes, total_gozados, alerta_triple

    def _simular_liquidacion_empleado(emp, f_cese, motivo_cese, tipo_contrato, f_fin_contrato, cfg, vac_vencidas_manual=None):
        rmv = float(cfg.get("rmv", 1130.0))
        reg_lab = str(cfg.get("regimen_laboral") or "GENERAL").strip().upper()
        factor_ben = _factor_beneficio_regimen(reg_lab)
        factor_vac = _factor_vacaciones_regimen(reg_lab)

        # Autodetectar tipo de contrato desde ficha del empleado si no se envió explícito
        if not tipo_contrato:
            tc_raw = str(getattr(emp, "tipo_contrato", "") or "").strip().upper()
            tipo_contrato = "INDETERMINADO" if ("INDET" in tc_raw or "INDEF" in tc_raw) else "PLAZO_FIJO"

        rem = Remuneracion.query.filter_by(empleado_id=emp.id_empleado).first()
        pp = EmpleadoPlanillaPerfil.query.filter_by(empleado_id=emp.id_empleado).first()
        ban = DatosBancarios.query.filter_by(empleado_id=emp.id_empleado).first()

        sb = _to_float(rem.sueldo_basico if rem else 0.0)
        af_db = _to_float(rem.asignacion_familiar if rem else 0.0)
        tiene_af = (pp.tiene_asignacion_familiar if pp else False) or (af_db > 0)
        af = af_db if af_db > 0 else (_r2(rmv * 0.10) if tiene_af else 0.0)
        prom_var = _r2(_prom_variables_semestre(f_cese - timedelta(days=180), f_cese).get(emp.id_empleado, 0.0))
        rem_comp = _r2(sb + af + prom_var)

        f_ing = emp.fecha_ingreso or f_cese
        ts_a, ts_m, ts_d = _diferencia_comercial_360(f_ing, f_cese)
        dias_tot_serv = ts_a * 360 + ts_m * 30 + ts_d
        cumple_1_mes = dias_tot_serv >= 30
        supera_prueba = dias_tot_serv > 90  # > 3 meses

        # 1. Vacaciones Vencidas (autocalculadas del Kardex Real a fecha_cese si no hay override manual) y Truncas
        vac_venc_auto, vac_gozados_kdx, alerta_triple_vac = _calcular_vac_vencidas_a_cese(emp, f_cese, ts_a, reg_lab)
        vac_venc_d = max(0, int(vac_vencidas_manual)) if vac_vencidas_manual is not None else vac_venc_auto
        vac_venc_m = _r2((rem_comp / 30.0) * vac_venc_d) if vac_venc_d > 0 else 0.0
        # Truncas: meses y días desde el último aniversario laboral hasta fecha_cese
        vac_t_m, vac_t_d = (ts_m, ts_d) if cumple_1_mes else (0, 0)
        vac_t_monto = _r2(((rem_comp * factor_vac) / 12.0) * vac_t_m + ((rem_comp * factor_vac) / 360.0) * vac_t_d) if (cumple_1_mes and rem_comp > 0) else 0.0

        # 2. Gratificación Trunca (Ley 27735 — solo meses calendario completos del semestre del cese)
        sem_g_ini = date(f_cese.year, 1, 1) if f_cese.month <= 6 else date(f_cese.year, 7, 1)
        grati_m = _meses_calendario_completos(f_ing, sem_g_ini, f_cese)
        grati_monto = _r2(((rem_comp * factor_ben) / 6.0) * grati_m) if (grati_m > 0 and factor_ben > 0 and rem_comp > 0) else 0.0
        tiene_eps = _to_float(pp.eps_mensual if pp else 0.0) > 0
        pct_bonif = 0.0675 if tiene_eps else 0.09
        grati_bonif = _r2(grati_monto * pct_bonif) if grati_monto > 0 else 0.0

        # 3. CTS Trunca (D.S. 001-97-TR — desde inicio del semestre CTS vigente: 01/11 o 01/05)
        if f_cese.month >= 11:
            cts_ini = date(f_cese.year, 11, 1)
        elif f_cese.month <= 4:
            cts_ini = date(f_cese.year - 1, 11, 1)
        else:
            cts_ini = date(f_cese.year, 5, 1)
        cts_desde = max(cts_ini, f_ing)
        if cumple_1_mes and factor_ben > 0 and f_cese >= cts_desde:
            _, cts_m, cts_d = _diferencia_comercial_360(cts_desde, f_cese)
            sexto_g = _r2(((rem_comp * factor_ben) / 6.0)) if (f_ing < cts_ini or grati_m > 0) else 0.0
            rem_cts = _r2(rem_comp + sexto_g)
            cts_monto = _r2(((rem_cts * factor_ben) / 12.0) * cts_m + ((rem_cts * factor_ben) / 360.0) * cts_d)
        else:
            cts_m, cts_d, sexto_g, cts_monto = 0, 0, 0.0, 0.0

        # 4. Indemnización por Despido Arbitrario (solo si motivo == DESPIDO_ARBITRARIO y supera 3 meses de prueba)
        indemniz = 0.0
        if str(motivo_cese).upper() == "DESPIDO_ARBITRARIO" and supera_prueba and rem_comp > 0:
            if reg_lab == "MYPE_MICRO":
                indemniz = _r2(min((rem_comp / 30.0) * 90.0, (rem_comp / 30.0) * 10.0 * (ts_a + ts_m / 12.0 + ts_d / 360.0)))
            elif reg_lab == "MYPE_PEQUENA":
                indemniz = _r2(min((rem_comp / 30.0) * 120.0, (rem_comp / 30.0) * 20.0 * (ts_a + ts_m / 12.0 + ts_d / 360.0)))
            else:
                if str(tipo_contrato).upper() == "PLAZO_FIJO" and f_fin_contrato and f_fin_contrato > f_cese:
                    r_a, r_m, r_d = _diferencia_comercial_360(f_cese + timedelta(days=1), f_fin_contrato)
                    meses_rest = r_a * 12 + r_m + (r_d / 30.0)
                    indemniz = _r2(min(rem_comp * 12.0, rem_comp * 1.5 * meses_rest))
                else:
                    indemniz = _r2(min(rem_comp * 12.0, rem_comp * 1.5 * (ts_a + ts_m / 12.0 + ts_d / 360.0)))

        # 5. Aporte AFP / ONP sobre conceptos afectos (Vacaciones Vencidas + Truncas)
        reg_p = (pp.regimen_pension if pp else "ONP") or "ONP"
        tipo_c = (pp.tipo_comision if pp else "MIXTA") or "MIXTA"
        exon_s = bool(pp.exonerado_seguro_afp) if pp else False
        tasa_p = _tasa_pension_total(cfg, reg_p, tipo_c, exon_s)
        base_afecta_liq = _r2(vac_venc_m + vac_t_monto)
        desc_pen = _r2(base_afecta_liq * tasa_p) if base_afecta_liq > 0 else 0.0
        essalud = _r2(base_afecta_liq * (float(cfg.get("essalud_pct", 9.0)) / 100.0)) if base_afecta_liq > 0 else 0.0

        # 6. Cruce real con Equipos Móviles
        eq_pend, desc_eq, det_eq, inc_ids = _consultar_equipos_cese(emp.id_empleado)

        tot_ing = _r2(vac_venc_m + vac_t_monto + grati_monto + grati_bonif + cts_monto + indemniz)
        tot_desc = _r2(desc_pen + desc_eq)
        neto = _r2(max(0.0, tot_ing - tot_desc))

        nombre_full = f"{emp.apellidos or ''} {emp.nombres or ''}".strip() if emp.apellidos else (emp.nombres or f"Empleado {emp.id_empleado}")
        return {
            "empleado_id": emp.id_empleado,
            "dni": emp.dni or "",
            "apellidos_nombres": nombre_full,
            "area": emp.area or "",
            "cargo": emp.cargo or "",
            "tipo_contrato": str(tipo_contrato or "PLAZO_FIJO").upper(),
            "fecha_ingreso": f_ing.isoformat(),
            "fecha_cese": f_cese.isoformat(),
            "fecha_fin_contrato": f_fin_contrato.isoformat() if f_fin_contrato else "",
            "motivo_cese": str(motivo_cese or "RENUNCIA").upper(),
            "regimen_laboral": reg_lab,
            "regimen_pension": reg_p,
            "tipo_comision": tipo_c,
            "cuspp": (pp.cuspp if pp else "") or "",
            "exonerado_seguro_afp": exon_s,
            "sueldo_basico": sb,
            "asig_familiar": af,
            "prom_variables_6m": prom_var,
            "rem_computable": rem_comp,
            "tiempo_servicio_anios": ts_a,
            "tiempo_servicio_meses": ts_m,
            "tiempo_servicio_dias": ts_d,
            "cumple_1_mes": cumple_1_mes,
            "supera_prueba": supera_prueba,
            "vac_vencidas_dias": vac_venc_d,
            "vac_vencidas_auto": vac_venc_auto,
            "vac_gozados_kardex": vac_gozados_kdx,
            "alerta_triple_vac": alerta_triple_vac,
            "vac_vencidas_monto": vac_venc_m,
            "vac_truncas_meses": vac_t_m,
            "vac_truncas_dias": vac_t_d,
            "vac_truncas_monto": vac_t_monto,
            "vac_afp_onp_desc": desc_pen,
            "grati_trunca_meses": grati_m,
            "grati_trunca_monto": grati_monto,
            "grati_bonif_extra_monto": grati_bonif,
            "cts_trunca_meses": cts_m,
            "cts_trunca_dias": cts_d,
            "cts_trunca_sexto_grati": sexto_g,
            "cts_trunca_monto": cts_monto,
            "rem_pendiente_dias": 0,
            "rem_pendiente_monto": 0.0,
            "movilidad_pendiente": 0.0,
            "indemnizacion_despido": indemniz,
            "otros_ingresos": 0.0,
            "desc_equipos_moviles": desc_eq,
            "desc_equipos_detalle": det_eq,
            "equipos_pendientes_devolver": " | ".join(eq_pend)[:390],
            "equipos_pendientes_lista": eq_pend,
            "incidencias_ids": inc_ids,
            "desc_adelantos": 0.0,
            "desc_retencion_judicial": 0.0,
            "otros_descuentos": 0.0,
            "total_ingresos": tot_ing,
            "total_descuentos": tot_desc,
            "neto_liquidacion": neto,
            "essalud_empleador": essalud,
            "banco_cts": (ban.banco if ban else "") or "",
        }

    def _liq_to_dict(x):
        return {
            "id": x.id, "codigo": x.codigo, "empleado_id": x.empleado_id,
            "dni": x.dni or "", "apellidos_nombres": x.apellidos_nombres or "",
            "area": x.area or "", "cargo": x.cargo or "",
            "tipo_contrato": x.tipo_contrato or "PLAZO_FIJO",
            "fecha_ingreso": x.fecha_ingreso.isoformat() if x.fecha_ingreso else "",
            "fecha_cese": x.fecha_cese.isoformat() if x.fecha_cese else "",
            "fecha_fin_contrato": x.fecha_fin_contrato.isoformat() if x.fecha_fin_contrato else "",
            "motivo_cese": x.motivo_cese or "RENUNCIA",
            "regimen_laboral": x.regimen_laboral or "GENERAL",
            "regimen_pension": x.regimen_pension or "ONP",
            "sueldo_basico": _r2(x.sueldo_basico), "asig_familiar": _r2(x.asig_familiar),
            "rem_computable": _r2(x.rem_computable),
            "tiempo_servicio_anios": int(x.tiempo_servicio_anios or 0),
            "tiempo_servicio_meses": int(x.tiempo_servicio_meses or 0),
            "tiempo_servicio_dias": int(x.tiempo_servicio_dias or 0),
            "vac_vencidas_dias": int(x.vac_vencidas_dias or 0), "vac_vencidas_monto": _r2(x.vac_vencidas_monto),
            "vac_truncas_meses": int(x.vac_truncas_meses or 0), "vac_truncas_dias": int(x.vac_truncas_dias or 0),
            "vac_truncas_monto": _r2(x.vac_truncas_monto), "vac_afp_onp_desc": _r2(x.vac_afp_onp_desc),
            "grati_trunca_meses": int(x.grati_trunca_meses or 0), "grati_trunca_monto": _r2(x.grati_trunca_monto),
            "grati_bonif_extra_monto": _r2(x.grati_bonif_extra_monto),
            "cts_trunca_meses": int(x.cts_trunca_meses or 0), "cts_trunca_dias": int(x.cts_trunca_dias or 0),
            "cts_trunca_monto": _r2(x.cts_trunca_monto),
            "rem_pendiente_dias": int(x.rem_pendiente_dias or 0), "rem_pendiente_monto": _r2(x.rem_pendiente_monto),
            "movilidad_pendiente": _r2(x.movilidad_pendiente), "indemnizacion_despido": _r2(x.indemnizacion_despido),
            "otros_ingresos": _r2(x.otros_ingresos),
            "desc_equipos_moviles": _r2(x.desc_equipos_moviles), "desc_equipos_detalle": x.desc_equipos_detalle or "",
            "equipos_pendientes_devolver": x.equipos_pendientes_devolver or "",
            "desc_adelantos": _r2(x.desc_adelantos), "desc_retencion_judicial": _r2(x.desc_retencion_judicial),
            "otros_descuentos": _r2(x.otros_descuentos),
            "total_ingresos": _r2(x.total_ingresos), "total_descuentos": _r2(x.total_descuentos),
            "neto_liquidacion": _r2(x.neto_liquidacion), "essalud_empleador": _r2(x.essalud_empleador),
            "banco_cts": x.banco_cts or "", "estado": x.estado or "BORRADOR",
            "fecha_pago": x.fecha_pago.isoformat() if x.fecha_pago else "",
            "observaciones": x.observaciones or "",
        }

    @app.route("/api/planilla/liquidaciones", methods=["GET", "POST"])
    def api_liq_coleccion():
        if request.method == "GET":
            _, err = _exigir("ver")
            if err:
                return err
            liqs = PlanillaLiquidacionCese.query.order_by(PlanillaLiquidacionCese.id.desc()).all()
            emps = Empleado.query.order_by(Empleado.apellidos.asc(), Empleado.nombres.asc()).all()
            emp_opts = [{
                "id": e.id_empleado,
                "dni": e.dni or "",
                "nombre": (f"{e.apellidos or ''} {e.nombres or ''}".strip() if e.apellidos else (e.nombres or "")),
                "area": e.area or "",
                "estado": (e.estado or "ACTIVO").upper(),
                "fecha_ingreso": e.fecha_ingreso.isoformat() if e.fecha_ingreso else "",
                "tipo_contrato": "INDETERMINADO" if ("INDET" in str(e.tipo_contrato or "").upper() or "INDEF" in str(e.tipo_contrato or "").upper()) else "PLAZO_FIJO",
            } for e in emps]
            return jsonify({"ok": True, "items": [_liq_to_dict(x) for x in liqs], "empleados": emp_opts})

        u, err = _exigir("gestionar")
        if err:
            return err
        data = request.get_json(silent=True) or {}
        emp_id = data.get("empleado_id")
        if not emp_id:
            return jsonify({"error": "Selecciona un colaborador."}), 400
        emp = Empleado.query.get_or_404(int(emp_id))
        f_cese = _parse_date(data.get("fecha_cese")) or _ahora_lima().date()
        f_fin_c = _parse_date(data.get("fecha_fin_contrato"))
        motivo = str(data.get("motivo_cese") or "RENUNCIA").strip().upper()
        tipo_c = str(data.get("tipo_contrato") or "PLAZO_FIJO").strip().upper()
        cfg = _cfg_empresa()

        # Partir de la simulación base y permitir sobrescrituras editadas por RRHH
        sim = _simular_liquidacion_empleado(emp, f_cese, motivo, tipo_c, f_fin_c, cfg, vac_vencidas_manual=data.get("vac_vencidas_dias"))

        anio_c = f_cese.year
        seq = PlanillaLiquidacionCese.query.filter(PlanillaLiquidacionCese.codigo.like(f"LIQ-{anio_c}-%")).count() + 1
        codigo = f"LIQ-{anio_c}-{seq:04d}"
        while PlanillaLiquidacionCese.query.filter_by(codigo=codigo).first():
            seq += 1
            codigo = f"LIQ-{anio_c}-{seq:04d}"

        def _v(k):
            return _r2(data[k]) if (k in data and data[k] not in (None, "")) else _r2(sim.get(k, 0.0))

        def _vi(k):
            return max(0, int(float(data[k]))) if (k in data and data[k] not in (None, "")) else int(sim.get(k, 0))

        vac_vm = _v("vac_vencidas_monto")
        vac_tm = _v("vac_truncas_monto")
        grati_m = _v("grati_trunca_monto")
        grati_b = _v("grati_bonif_extra_monto")
        cts_m = _v("cts_trunca_monto")
        rem_pm = _v("rem_pendiente_monto")
        mov_p = _v("movilidad_pendiente")
        indem = _v("indemnizacion_despido")
        otr_i = _v("otros_ingresos")

        desc_pen = _v("vac_afp_onp_desc")
        desc_eq = _v("desc_equipos_moviles")
        desc_ad = _v("desc_adelantos")
        desc_jud = _v("desc_retencion_judicial")
        otr_d = _v("otros_descuentos")

        tot_ing = _r2(vac_vm + vac_tm + grati_m + grati_b + cts_m + rem_pm + mov_p + indem + otr_i)
        tot_desc = _r2(desc_pen + desc_eq + desc_ad + desc_jud + otr_d)
        neto = _r2(max(0.0, tot_ing - tot_desc))
        ess = _r2((vac_vm + vac_tm + rem_pm) * (float(cfg.get("essalud_pct", 9.0)) / 100.0))

        liq = PlanillaLiquidacionCese(
            codigo=codigo,
            empleado_id=emp.id_empleado,
            dni=sim["dni"],
            apellidos_nombres=sim["apellidos_nombres"],
            area=sim["area"],
            cargo=sim["cargo"],
            tipo_contrato=tipo_c,
            fecha_ingreso=_parse_date(sim["fecha_ingreso"]),
            fecha_cese=f_cese,
            fecha_fin_contrato=f_fin_c,
            motivo_cese=motivo,
            regimen_laboral=sim["regimen_laboral"],
            regimen_pension=sim["regimen_pension"],
            tipo_comision=sim["tipo_comision"],
            cuspp=sim["cuspp"],
            exonerado_seguro_afp=sim["exonerado_seguro_afp"],
            sueldo_basico=sim["sueldo_basico"],
            asig_familiar=sim["asig_familiar"],
            prom_variables_6m=sim["prom_variables_6m"],
            rem_computable=sim["rem_computable"],
            tiempo_servicio_anios=sim["tiempo_servicio_anios"],
            tiempo_servicio_meses=sim["tiempo_servicio_meses"],
            tiempo_servicio_dias=sim["tiempo_servicio_dias"],
            vac_vencidas_dias=_vi("vac_vencidas_dias"),
            vac_vencidas_monto=vac_vm,
            vac_truncas_meses=_vi("vac_truncas_meses"),
            vac_truncas_dias=_vi("vac_truncas_dias"),
            vac_truncas_monto=vac_tm,
            vac_afp_onp_desc=desc_pen,
            grati_trunca_meses=_vi("grati_trunca_meses"),
            grati_trunca_monto=grati_m,
            grati_bonif_extra_monto=grati_b,
            cts_trunca_meses=_vi("cts_trunca_meses"),
            cts_trunca_dias=_vi("cts_trunca_dias"),
            cts_trunca_sexto_grati=_v("cts_trunca_sexto_grati"),
            cts_trunca_monto=cts_m,
            rem_pendiente_dias=_vi("rem_pendiente_dias"),
            rem_pendiente_monto=rem_pm,
            movilidad_pendiente=mov_p,
            indemnizacion_despido=indem,
            otros_ingresos=otr_i,
            desc_equipos_moviles=desc_eq,
            desc_equipos_detalle=str(data.get("desc_equipos_detalle") or sim["desc_equipos_detalle"])[:345],
            equipos_pendientes_devolver=sim["equipos_pendientes_devolver"],
            desc_adelantos=desc_ad,
            desc_retencion_judicial=desc_jud,
            otros_descuentos=otr_d,
            total_ingresos=tot_ing,
            total_descuentos=tot_desc,
            neto_liquidacion=neto,
            essalud_empleador=ess,
            banco_cts=str(data.get("banco_cts") or sim["banco_cts"])[:98],
            estado="BORRADOR",
            fecha_pago=_parse_date(data.get("fecha_pago")) or f_cese,
            observaciones=str(data.get("observaciones") or "").strip()[:395],
            creado_por=getattr(u, "user", "RRHH"),
        )
        db.session.add(liq)

        # Opcional (default True): marcar colaborador como CESADO con esta fecha
        if data.get("marcar_cesado", True):
            emp.estado = "CESADO"
            emp.fecha_cese = f_cese

        db.session.commit()
        return jsonify({
            "ok": True,
            "item": _liq_to_dict(liq),
            "mensaje": f"Liquidación {codigo} generada correctamente (Neto S/ {neto:,.2f}).",
        })

    @app.route("/api/planilla/liquidaciones/simular", methods=["POST"])
    def api_liq_simular():
        _, err = _exigir("ver")
        if err:
            return err
        data = request.get_json(silent=True) or {}
        emp_id = data.get("empleado_id")
        if not emp_id:
            return jsonify({"error": "Selecciona un colaborador."}), 400
        emp = Empleado.query.get_or_404(int(emp_id))
        f_cese = _parse_date(data.get("fecha_cese")) or _ahora_lima().date()
        f_fin_c = _parse_date(data.get("fecha_fin_contrato"))
        motivo = str(data.get("motivo_cese") or "RENUNCIA").strip().upper()
        tipo_c = str(data.get("tipo_contrato") or "").strip().upper() or None
        vac_man = data.get("vac_vencidas_dias")
        if vac_man in ("", None):
            vac_man = None
        cfg = _cfg_empresa()
        sim = _simular_liquidacion_empleado(
            emp, f_cese, motivo, tipo_c, f_fin_c, cfg,
            vac_vencidas_manual=vac_man,
        )
        return jsonify({"ok": True, "simulacion": sim})

    @app.route("/api/planilla/liquidaciones/<int:liq_id>/estado", methods=["POST"])
    def api_liq_estado(liq_id):
        _, err = _exigir("cerrar")
        if err:
            return err
        liq = PlanillaLiquidacionCese.query.get_or_404(liq_id)
        nuevo = str((request.get_json(silent=True) or {}).get("estado") or "").strip().upper()
        if nuevo not in ("BORRADOR", "PAGADA", "ANULADA"):
            return jsonify({"error": "Estado inválido."}), 400
        liq.estado = nuevo
        if nuevo == "PAGADA":
            liq.fecha_pago = _ahora_lima().date()
            # Si había descuento de equipos móviles incluido en la liquidación, marcar las incidencias como DESCONTADO
            if _to_float(liq.desc_equipos_moviles) > 0:
                try:
                    db.session.execute(text("""
                        UPDATE em_incidencia
                        SET estado_descuento = 'DESCONTADO', fecha_descuento = :f
                        WHERE empleado_id = :eid AND aplica_descuento = 1
                          AND estado_descuento IN ('PENDIENTE', 'EN_PLANILLA')
                    """), {"f": liq.fecha_pago, "eid": liq.empleado_id})
                except Exception:
                    pass
        db.session.commit()
        return jsonify({"ok": True, "estado": liq.estado, "mensaje": f"Liquidación {liq.codigo} marcada como {liq.estado}."})

    @app.route("/api/planilla/liquidaciones/<int:liq_id>", methods=["DELETE"])
    def api_liq_eliminar(liq_id):
        _, err = _exigir("cerrar")
        if err:
            return err
        liq = PlanillaLiquidacionCese.query.get_or_404(liq_id)
        if liq.estado == "PAGADA":
            return jsonify({"error": "No se puede eliminar una liquidación PAGADA."}), 409
        db.session.delete(liq)
        db.session.commit()
        return jsonify({"ok": True, "mensaje": f"Liquidación {liq.codigo} eliminada."})

    @app.route("/api/planilla/liquidaciones/<int:liq_id>/pdf/<doc_tipo>", methods=["GET"])
    def api_liq_pdf(liq_id, doc_tipo):
        _, err = _exigir("ver")
        if err:
            return err
        from .planilla_beneficios_pdf import generar_pdf_documento_cese, _nombre_seguro
        doc_tipo = str(doc_tipo or "paquete").strip().lower()
        if doc_tipo not in ("liquidacion", "certificado", "carta_cts", "paquete"):
            return jsonify({"error": "Documento inválido."}), 400
        liq = PlanillaLiquidacionCese.query.get_or_404(liq_id)
        cfg = _cfg_empresa()
        buf = generar_pdf_documento_cese(liq, cfg, tipo_doc=doc_tipo)
        etiq = {
            "liquidacion": "LiquidacionBeneficios",
            "certificado": "CertificadoTrabajo",
            "carta_cts": "CartaLiberacionCTS",
            "paquete": "PaqueteCeseCompleto",
        }[doc_tipo]
        fname = f"{etiq}_{liq.codigo}_{_nombre_seguro(liq.dni)}_{_nombre_seguro(liq.apellidos_nombres)}.pdf"
        return send_file(buf, as_attachment=True, download_name=fname, mimetype="application/pdf")

    app.extensions["planilla_beneficios_asegurar"] = _asegurar_tablas
    return {
        "PlanillaBeneficioPeriodo": PlanillaBeneficioPeriodo,
        "PlanillaBeneficioDetalle": PlanillaBeneficioDetalle,
        "PlanillaLiquidacionCese": PlanillaLiquidacionCese,
    }
