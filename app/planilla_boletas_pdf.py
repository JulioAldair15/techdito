"""
Generador de Boletas de Pago Mensuales (Formato SUNAT PLAME R08 — D.S. N° 001-98-TR / D.L. N° 1310)
y Boletas de Liquidación de Vacaciones (D.L. N° 713) en formato PDF A4.

Características:
- Geometría exacta para 2 boletas por cada hoja A4 (210mm × 297mm) con línea de corte al centro (148.5mm).
- Soporta:
  * Descarga individual (1 boleta en A4 o 2 copias Original + Cargo en 1 sola hoja A4).
  * Descarga masiva de todo el periodo ordenada alfabéticamente por apellido (2 trabajadores por hoja A4).
  * Descarga masiva en modo Original + Cargo (1 hoja A4 por trabajador: arriba Original, abajo Cargo).
  * Descarga masiva en archivo ZIP con 1 PDF individual por colaborador.
  * Boleta de Liquidación de Vacaciones (para colaboradores con días de vacaciones o venta vacacional).
"""

from io import BytesIO
import os
import re
import zipfile
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas


PAGE_W, PAGE_H = A4  # 210mm x 297mm
MARGIN_X = 8.0 * mm
BOX_W = PAGE_W - 2 * MARGIN_X  # 194mm
SLOT_H = 139.0 * mm
TOP_SLOT_Y_TOP = PAGE_H - 6.0 * mm      # 291mm -> baja hasta 152mm
CUT_LINE_Y = PAGE_H / 2.0               # 148.5mm (centro exacto)
BOT_SLOT_Y_TOP = CUT_LINE_Y - 3.5 * mm  # 145mm -> baja hasta 6mm

# Paleta corporativa sobria (legible tanto en color como en impresión B/N)
C_NAVY = colors.HexColor("#0F2942")
C_TEAL = colors.HexColor("#0E7490")
C_SLATE = colors.HexColor("#334155")
C_MUTED = colors.HexColor("#64748B")
C_BORDER = colors.HexColor("#94A3B8")
C_BORDER_LT = colors.HexColor("#CBD5E1")
C_BG_HDR = colors.HexColor("#F1F5F9")
C_BG_NET = colors.HexColor("#E0F2FE")
C_BG_WARN = colors.HexColor("#FEF3C7")
C_GREEN = colors.HexColor("#047857")
C_RED = colors.HexColor("#B91C1C")
C_TEXT = colors.HexColor("#0F172A")

AFP_LABELS_PDF = {
    "ONP": "ONP (D.L. 19990)",
    "AFP_INTEGRA": "AFP INTEGRA",
    "AFP_PRIMA": "AFP PRIMA",
    "AFP_PROFUTURO": "AFP PROFUTURO",
    "AFP_HABITAT": "AFP HABITAT",
    "SIN_REGIMEN": "SIN RÉGIMEN",
}


def _f(val):
    try:
        return round(float(val or 0.0), 2)
    except Exception:
        return 0.0


def _money(val):
    return f"{_f(val):,.2f}"


def _trunc(txt, max_len):
    s = str(txt or "").strip()
    if len(s) <= max_len:
        return s
    return s[: max(1, max_len - 1)].rstrip() + "…"


def _fmt_fecha(d):
    if not d:
        return "-"
    try:
        return d.strftime("%d/%m/%Y")
    except Exception:
        return str(d)


def _numero_a_letras_entero(n):
    n = int(n)
    if n == 0:
        return "CERO"
    unidades = (
        "", "UN", "DOS", "TRES", "CUATRO", "CINCO", "SEIS", "SIETE", "OCHO", "NUEVE",
        "DIEZ", "ONCE", "DOCE", "TRECE", "CATORCE", "QUINCE", "DIECISÉIS", "DIECISIETE",
        "DIECIOCHO", "DIECINUEVE", "VEINTE", "VEINTIÚN", "VEINTIDÓS", "VEINTITRÉS",
        "VEINTICUATRO", "VEINTICINCO", "VEINTISÉIS", "VEINTISIETE", "VEINTIOCHO", "VEINTINUEVE"
    )
    decenas = ("", "", "VEINTE", "TREINTA", "CUARENTA", "CINCUENTA", "SESENTA", "SETENTA", "OCHENTA", "NOVENTA")
    centenas = (
        "", "CIENTO", "DOSCIENTOS", "TRESCIENTOS", "CUATROCIENTOS", "QUINIENTOS",
        "SEISCIENTOS", "SETECIENTOS", "OCHOCIENTOS", "NOVECIENTOS"
    )

    def _c999(num):
        if num == 0:
            return ""
        if num == 100:
            return "CIEN"
        c = num // 100
        r = num % 100
        partes = []
        if c:
            partes.append(centenas[c])
        if r < 30:
            if r:
                partes.append(unidades[r])
        else:
            d = r // 10
            u = r % 10
            partes.append(decenas[d] + (f" Y {unidades[u]}" if u else ""))
        return " ".join(partes)

    partes = []
    millones = n // 1_000_000
    resto = n % 1_000_000
    miles = resto // 1000
    cientos = resto % 1000
    if millones:
        partes.append("UN MILLÓN" if millones == 1 else f"{_c999(millones)} MILLONES")
    if miles:
        partes.append("MIL" if miles == 1 else f"{_c999(miles)} MIL")
    if cientos:
        partes.append(_c999(cientos))
    return " ".join(partes)


def monto_en_letras(monto):
    v = max(0.0, _f(monto))
    ent = int(v)
    dec = int(round((v - ent) * 100))
    if dec >= 100:
        ent += 1
        dec = 0
    return f"SON: {_numero_a_letras_entero(ent)} CON {dec:02d}/100 SOLES"


def _dibujar_imagen_proporcional(c, ruta, x, y_bot, max_w, max_h, centrar_x=True, fondo_blanco=False):
    """Dibuja una imagen manteniendo proporción dentro de (max_w, max_h). Retorna ancho ocupado o 0."""
    if not ruta or not os.path.isfile(ruta):
        return 0.0
    try:
        ir = ImageReader(ruta)
        iw, ih = ir.getSize()
        if not iw or not ih:
            return 0.0
        pad = 1.1 * mm if fondo_blanco else 0.0
        disp_w = max(1.0, max_w - 2 * pad)
        disp_h = max(1.0, max_h - 2 * pad)
        escala = min(disp_w / float(iw), disp_h / float(ih))
        draw_w = iw * escala
        draw_h = ih * escala
        if fondo_blanco:
            box_w = draw_w + 2 * pad
            box_h = max_h
            c.saveState()
            c.setFillColor(colors.white)
            c.roundRect(x, y_bot, box_w, box_h, 1.5 * mm, stroke=0, fill=1)
            c.restoreState()
            dx = x + pad
            dy = y_bot + (box_h - draw_h) / 2.0
            c.drawImage(ir, dx, dy, width=draw_w, height=draw_h, mask="auto", preserveAspectRatio=True)
            return box_w
        else:
            dx = (x + (max_w - draw_w) / 2.0) if centrar_x else x
            dy = y_bot + (max_h - draw_h) / 2.0
            c.drawImage(ir, dx, dy, width=draw_w, height=draw_h, mask="auto", preserveAspectRatio=True)
            return draw_w
    except Exception:
        return 0.0


def _dibujar_linea_corte(c):
    c.saveState()
    c.setStrokeColor(C_MUTED)
    c.setLineWidth(0.5)
    c.setDash(3, 3)
    c.line(MARGIN_X, CUT_LINE_Y, PAGE_W - MARGIN_X, CUT_LINE_Y)
    c.setDash()
    c.setFont("Helvetica", 6.2)
    c.setFillColor(C_MUTED)
    c.drawCentredString(PAGE_W / 2.0, CUT_LINE_Y + 1.1 * mm, "- - -  CORTAR POR LA LÍNEA PUNTEADA  - - -")
    c.restoreState()


def _armar_conceptos_mensual(det, cfg):
    incluir_mov = bool(int(cfg.get("incluir_movilidad_en_neto", 0)))
    ingresos = [
        ("0121", "REMUNERACIÓN O JORNAL BÁSICO", _f(det.sueldo_proporcional)),
        ("0916", "DESCANSO MÉDICO EMPLEADOR (DM)", _f(det.dm_monto)),
        ("0201", "ASIGNACIÓN FAMILIAR", _f(det.asig_familiar)),
        ("0105", "TRABAJO EN SOBRETIEMPO (HE 25%)", _f(det.he_25_monto)),
        ("0106", "TRABAJO EN SOBRETIEMPO (HE 35%)", _f(det.he_35_monto)),
        ("0107", "TRABAJO EN DÍA FERIADO (FT · 3x)", _f(det.feriados_monto)),
        ("0107", "TRABAJO EN DÍA DOMINGO (DT · 2x)", _f(det.domingos_monto)),
        ("0118", "REMUNERACIÓN VACACIONAL", _f(det.vacaciones_bruto)),
        ("0119", "COMPENSACIÓN VACACIONAL (VENTA)", _f(det.venta_vac_monto)),
        ("0103", "COMISIONES / DESTAJO", _f(det.comisiones)),
        ("0199", "OTROS INGRESOS AFECTOS", _f(det.otros_ingresos_afectos)),
        ("0306", "BONIFICACIÓN EXTRAORD. / GERENCIA", _f(det.bono_gerencia)),
        ("0916", "SUBSIDIO ESSALUD (INCAP./MATERN.)", _f(det.subsidio_monto)),
        ("0999", "OTROS INGRESOS NO AFECTOS", _f(det.otros_no_afectos)),
    ]
    if incluir_mov:
        ingresos.append(("0909", "MOVILIDAD SUPEDITADA (PASAJES)", _f(det.pasajes)))
        ingresos.append(("0917", "VIÁTICOS / CONDICIÓN DE TRABAJO", _f(det.viaticos)))
    ingresos = [r for r in ingresos if r[2] > 0.004]

    otros_desc_mix = _f(_f(det.eps_monto) + _f(det.retencion_judicial) + _f(det.otros_descuentos))
    descuentos = [
        ("0607", "SISTEMA NACIONAL PENSIONES (ONP 13%)", _f(det.onp_monto)),
        ("0608", "SPP - APORTACIÓN OBLIGATORIA AFP (10%)", _f(det.afp_fondo)),
        ("0606", "SPP - PRIMA DE SEGURO AFP", _f(det.afp_seguro)),
        ("0601", "SPP - COMISIÓN PORCENTUAL AFP", _f(det.afp_comision)),
        ("0605", "RENTA QUINTA CATEGORÍA RETENCIONES", _f(det.renta_5ta)),
        ("0705", "DESC. TARDANZAS / PERMISOS S/G", _f(det.desc_tardanzas)),
        ("0705", "DESC. DOMINICAL INASISTENCIA (F)", _f(det.desc_dominical)),
        ("0706", "DESCUENTO EQUIPOS MÓVILES / INCID.", _f(det.desc_equipos_moviles)),
        ("0701", "ADELANTO DE REMUNERACIONES", _f(det.adelantos)),
        ("0703", "EPS / RETENCIÓN JUDICIAL / OTROS", otros_desc_mix),
    ]
    descuentos = [r for r in descuentos if r[2] > 0.004]
    return ingresos, descuentos, incluir_mov


def _armar_conceptos_vacaciones(det, cfg):
    ingresos = [
        ("0118", f"REMUNERACIÓN VACACIONAL ({int(det.dias_vacaciones or 0)} DÍAS)", _f(det.vacaciones_bruto)),
        ("0119", f"COMPENSACIÓN VACACIONAL / VENTA ({int(det.dias_venta_vac or 0)} DÍAS)", _f(det.venta_vac_monto)),
    ]
    ingresos = [r for r in ingresos if r[2] > 0.004]
    reg = (det.regimen_pension or "ONP").upper()
    etq_pen = "ONP 13% SOBRE VACACIONES" if reg == "ONP" else f"{AFP_LABELS_PDF.get(reg, reg)} SOBRE VACACIONES"
    cod_pen = "0607" if reg == "ONP" else "0608"
    descuentos = []
    if _f(det.vac_desc_pension) > 0.004:
        descuentos.append((cod_pen, etq_pen, _f(det.vac_desc_pension)))
    return ingresos, descuentos


def dibujar_boleta_slot(c, y_top, det, periodo, cfg, etiqueta_copia="ORIGINAL TRABAJADOR", nro_correlativo=None, tipo_boleta="mensual"):
    """Dibuja 1 boleta de pago completa en formato PLAME R08 dentro de 194mm × 139mm desde y_top hacia abajo."""
    x0 = MARGIN_X
    w = BOX_W
    y_bot = y_top - SLOT_H
    es_vac = (tipo_boleta == "vacaciones")

    c.saveState()

    # Marco exterior completo
    c.setStrokeColor(C_NAVY)
    c.setLineWidth(0.9)
    c.rect(x0, y_bot, w, SLOT_H, stroke=1, fill=0)

    # ------------------------------------------------------------------
    # 1. CABECERA CORPORATIVA (14mm)
    # ------------------------------------------------------------------
    hdr_h = 13.5 * mm
    y_hdr = y_top - hdr_h
    c.setFillColor(C_NAVY)
    c.rect(x0, y_hdr, w, hdr_h, stroke=0, fill=1)

    razon = str(cfg.get("razon_social") or "CONSORCIO ECMAN - RADIAN").upper()
    nom_com = str(cfg.get("nombre_comercial") or "").strip().upper()
    ruc = str(cfg.get("ruc") or "20613269381")
    dir_fisc = str(cfg.get("direccion_fiscal") or "").strip().upper()
    ciudad = str(cfg.get("ciudad") or "").strip().upper()
    tel_emp = str(cfg.get("telefono_empresa") or "").strip()
    correo_emp = str(cfg.get("correo_empresa") or "").strip()
    firmante = str(cfg.get("firmante_nombre") or "").strip().upper()
    firmante_cargo = str(cfg.get("firmante_cargo") or "").strip().upper()
    logo_abs = cfg.get("_logo_abs") or ""
    firma_abs = cfg.get("_firma_abs") or ""
    titulo = "BOLETA DE LIQUIDACIÓN DE VACACIONES — D.L. 713" if es_vac else "BOLETA DE PAGO DE REMUNERACIONES — R08"
    per_txt = f"{str(periodo.nombre or '').upper()}  ({int(periodo.mes):02d}/{int(periodo.anio)})"
    ciclo_txt = f"Ciclo: {_fmt_fecha(periodo.fecha_inicio)} al {_fmt_fecha(periodo.fecha_fin)}"

    # Logo de la empresa (opcional, adaptable a cualquier empresa)
    logo_w = _dibujar_imagen_proporcional(
        c, logo_abs, x0 + 2.2 * mm, y_hdr + 1.5 * mm, 24.0 * mm, hdr_h - 3.0 * mm,
        centrar_x=False, fondo_blanco=True,
    )
    txt_x = x0 + (logo_w + 4.4 * mm if logo_w > 0 else 3.0 * mm)
    max_razon_ch = 38 if logo_w > 0 else 52
    max_sub_ch = 58 if logo_w > 0 else 72

    razon_display = f"{razon} ({nom_com})" if (nom_com and nom_com != razon) else razon
    ubic_partes = [p for p in [dir_fisc, ciudad] if p]
    ubic_txt = " - ".join(ubic_partes)
    linea2 = f"RUC: {ruc}" + (f"  |  {ubic_txt}" if ubic_txt else "  |  D.S. N° 001-98-TR · D.L. N° 1310")
    contacto_partes = [p for p in [f"Tel: {tel_emp}" if tel_emp else "", correo_emp] if p]
    linea3 = f"{ciclo_txt}  |  " + (" · ".join(contacto_partes) if contacto_partes else f"D.S. N° 001-98-TR · {(det.modalidad_asistencia or 'CAMPO').upper()}")

    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 8.8 if logo_w > 0 else 9.2)
    c.drawString(txt_x, y_top - 4.7 * mm, _trunc(razon_display, max_razon_ch))
    c.setFont("Helvetica", 6.6 if logo_w > 0 else 6.8)
    c.setFillColor(colors.HexColor("#CBD5E1"))
    c.drawString(txt_x, y_top - 8.5 * mm, _trunc(linea2, max_sub_ch))
    c.drawString(txt_x, y_top - 11.8 * mm, _trunc(linea3, max_sub_ch))

    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 8.2)
    c.drawRightString(x0 + w - 3.0 * mm, y_top - 4.6 * mm, titulo)
    c.setFont("Helvetica-Bold", 7.4)
    c.setFillColor(colors.HexColor("#7DD3FC"))
    c.drawRightString(x0 + w - 3.0 * mm, y_top - 8.4 * mm, f"PERIODO: {per_txt}")
    c.setFont("Helvetica", 6.5)
    c.setFillColor(colors.HexColor("#E2E8F0"))
    nro_s = f"N° {int(nro_correlativo):03d}  ·  " if nro_correlativo else ""
    c.drawRightString(x0 + w - 3.0 * mm, y_top - 11.8 * mm, f"{nro_s}{etiqueta_copia}")

    # ------------------------------------------------------------------
    # 2. DATOS DEL TRABAJADOR + JORNADA SUNAFIL (21mm = 3 filas de 7mm)
    # ------------------------------------------------------------------
    row_h = 6.8 * mm
    y_g1 = y_hdr - row_h
    y_g2 = y_g1 - row_h
    y_g3 = y_g2 - row_h

    # Fondo suave en fila 3 (jornada)
    c.setFillColor(C_BG_HDR)
    c.rect(x0, y_g3, w, row_h, stroke=0, fill=1)

    c.setStrokeColor(C_BORDER_LT)
    c.setLineWidth(0.45)
    c.line(x0, y_g1, x0 + w, y_g1)
    c.line(x0, y_g2, x0 + w, y_g2)
    c.line(x0, y_g3, x0 + w, y_g3)

    def _celda_kv(cx, cy_bottom, cw, label, val, bold_val=False):
        c.setFont("Helvetica-Bold", 5.5)
        c.setFillColor(C_MUTED)
        c.drawString(cx + 1.6 * mm, cy_bottom + row_h - 2.3 * mm, label)
        c.setFont("Helvetica-Bold" if bold_val else "Helvetica", 6.9)
        c.setFillColor(C_TEXT)
        max_chars = max(6, int((cw / mm) * 0.62))
        c.drawString(cx + 1.6 * mm, cy_bottom + 1.3 * mm, _trunc(val, max_chars))

    # Fila 1: Trabajador (94mm) | DNI (26mm) | F. Ingreso (28mm) | Situación / Cese (46mm)
    cols1 = [94 * mm, 26 * mm, 28 * mm, w - 148 * mm]
    cx = x0
    sit = f"CESADO ({_fmt_fecha(det.fecha_cese)})" if det.fecha_cese else "ACTIVO / SUBSIDIADO" if int(det.dias_subsidio or 0) > 0 else "ACTIVO"
    vals1 = [
        ("APELLIDOS Y NOMBRES", det.apellidos_nombres or "-", True),
        ("DOC. IDENTIDAD (DNI)", det.dni or "-", True),
        ("FECHA DE INGRESO", _fmt_fecha(det.fecha_ingreso), False),
        ("SITUACIÓN LABORAL", sit, False),
    ]
    for cw, (lb, vl, bv) in zip(cols1, vals1):
        _celda_kv(cx, y_g1, cw, lb, vl, bv)
        cx += cw
        if cx < x0 + w - 0.5:
            c.line(cx, y_g1, cx, y_hdr)

    # Fila 2: Área / Cargo (80mm) | Régimen Pensionario (44mm) | CUSPP (30mm) | Banco / Cuenta (40mm)
    cols2 = [80 * mm, 44 * mm, 30 * mm, w - 154 * mm]
    cx = x0
    reg_lbl = AFP_LABELS_PDF.get((det.regimen_pension or "ONP").upper(), det.regimen_pension or "ONP")
    if (det.regimen_pension or "").upper().startswith("AFP"):
        reg_lbl = f"{reg_lbl} ({(det.tipo_comision or 'MIXTA').upper()})"
    banco_cta = f"{det.banco or '-'} {det.numero_cuenta or ''}".strip()
    vals2 = [
        ("ÁREA / CARGO", f"{det.area or '-'} — {det.cargo or '-'}", False),
        ("RÉGIMEN PENSIONARIO", reg_lbl, True),
        ("CUSPP", det.cuspp or "—", False),
        ("BANCO / N° CUENTA", banco_cta or "—", False),
    ]
    for cw, (lb, vl, bv) in zip(cols2, vals2):
        _celda_kv(cx, y_g2, cw, lb, vl, bv)
        cx += cw
        if cx < x0 + w - 0.5:
            c.line(cx, y_g2, cx, y_g1)

    # Fila 3: Resumen de Jornada (SUNAFIL) o Base Computable Vacaciones
    dias_base = max(1, int(det.dias_base or 30))
    dias_vac = int(det.dias_vacaciones or 0)
    dias_dm = int(det.dias_dm or 0)
    dias_sub = int(det.dias_subsidio or 0)
    dias_fal = int(det.dias_faltas or 0)
    dias_lab = max(0, dias_base - dias_vac - dias_dm - dias_sub - dias_fal)
    hrs_ord = dias_lab * 8
    hrs_he = round(_f(det.horas_he_25) + _f(det.horas_he_35), 2)

    if es_vac:
        cols3 = [30 * mm, 26 * mm, 34 * mm, 34 * mm, 34 * mm, w - 158 * mm]
        vals3 = [
            ("DÍAS VACACIONES", f"{dias_vac} d (Vta: {int(det.dias_venta_vac or 0)} d)", True),
            ("SUELDO BÁSICO", f"S/ {_money(det.sueldo_basico)}", False),
            ("ASIG. FAMILIAR", f"S/ {_money(det.asig_familiar)}", False),
            ("PROM. DOM/FER (6M)", f"S/ {_money(det.prom_dom_fer_6m)}", False),
            ("PROM. H. EXTRAS (6M)", f"S/ {_money(det.prom_he_6m)}", False),
            ("REM. COMPUTABLE", f"S/ {_money(det.rem_computable_vac)}", True),
        ]
    else:
        cols3 = [24 * mm, 28 * mm, 24 * mm, 24 * mm, 26 * mm, 32 * mm, w - 158 * mm]
        vals3 = [
            ("DÍAS LAB.", f"{dias_lab} de {dias_base}", True),
            ("NO LAB. (FAL/LSG)", f"{dias_fal} d (Injust: {int(det.dias_faltas_injust or 0)})", False),
            ("DM / SUBS.", f"{dias_dm} / {dias_sub} d", False),
            ("VACACIONES", f"{dias_vac} d", False),
            ("HRS. ORDINARIAS", f"{hrs_ord:d}:00 h", False),
            ("SOBRETIEMPO (HE)", f"{hrs_he:.2f} h (DT:{int(det.domingos_trab or 0)} FT:{int(det.feriados_trab or 0)})", False),
            ("SUELDO BÁSICO", f"S/ {_money(det.sueldo_basico)}", True),
        ]
    cx = x0
    for cw, (lb, vl, bv) in zip(cols3, vals3):
        _celda_kv(cx, y_g3, cw, lb, vl, bv)
        cx += cw
        if cx < x0 + w - 0.5:
            c.line(cx, y_g3, cx, y_g2)

    # ------------------------------------------------------------------
    # 3. CUERPO 2 COLUMNAS: INGRESOS (IZQ) | DESCUENTOS Y LEY (DER) (66mm)
    # ------------------------------------------------------------------
    body_h = 66.5 * mm
    y_body_top = y_g3
    y_body_bot = y_body_top - body_h
    mid_x = x0 + (w / 2.0)  # 97mm cada lado

    tbl_hdr_h = 5.4 * mm
    y_th = y_body_top - tbl_hdr_h

    # Cabecera tabla izquierda (Ingresos) y derecha (Descuentos)
    c.setFillColor(C_TEAL)
    c.rect(x0, y_th, w / 2.0, tbl_hdr_h, stroke=0, fill=1)
    c.setFillColor(C_SLATE)
    c.rect(mid_x, y_th, w / 2.0, tbl_hdr_h, stroke=0, fill=1)

    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 6.6)
    c.drawString(x0 + 1.8 * mm, y_th + 1.7 * mm, "CÓD.")
    c.drawString(x0 + 12.0 * mm, y_th + 1.7 * mm, "INGRESOS (CONCEPTOS PLAME)")
    c.drawRightString(mid_x - 2.0 * mm, y_th + 1.7 * mm, "IMPORTE S/")

    c.drawString(mid_x + 1.8 * mm, y_th + 1.7 * mm, "CÓD.")
    c.drawString(mid_x + 12.0 * mm, y_th + 1.7 * mm, "DESCUENTOS / RETENCIONES TRABAJADOR")
    c.drawRightString(x0 + w - 2.0 * mm, y_th + 1.7 * mm, "IMPORTE S/")

    if es_vac:
        ingresos, descuentos = _armar_conceptos_vacaciones(det, cfg)
        incluir_mov = False
    else:
        ingresos, descuentos, incluir_mov = _armar_conceptos_mensual(det, cfg)

    # Sub-bloque inferior izquierdo reservado para Aporte del Empleador (EsSalud 9%) y Movilidad informativa
    emp_box_h = 10.0 * mm
    y_emp_top = y_body_bot + emp_box_h

    # Dibujar filas de Ingresos (izq)
    max_ing_rows = 12
    ing_line_h = min(4.15 * mm, (y_th - y_emp_top - 1.5 * mm) / max(1, len(ingresos)))
    cy = y_th - 3.6 * mm
    for cod, desc, imp in ingresos[:max_ing_rows]:
        c.setFont("Helvetica", 6.5)
        c.setFillColor(C_MUTED)
        c.drawString(x0 + 1.8 * mm, cy, cod)
        c.setFillColor(C_TEXT)
        c.drawString(x0 + 12.0 * mm, cy, _trunc(desc, 36))
        c.setFont("Helvetica-Bold", 6.6)
        c.drawRightString(mid_x - 2.0 * mm, cy, _money(imp))
        c.setStrokeColor(colors.HexColor("#E2E8F0"))
        c.setLineWidth(0.3)
        c.line(x0 + 1.2 * mm, cy - 1.1 * mm, mid_x - 1.2 * mm, cy - 1.1 * mm)
        cy -= ing_line_h

    # Bloque Aportes del Empleador (0804 EsSalud 9%) al pie del bloque izquierdo
    c.setFillColor(colors.HexColor("#F8FAFC"))
    c.rect(x0, y_body_bot, w / 2.0, emp_box_h, stroke=0, fill=1)
    c.setStrokeColor(C_BORDER_LT)
    c.setLineWidth(0.45)
    c.line(x0, y_emp_top, mid_x, y_emp_top)

    essalud_m = _f(_f(det.vacaciones_bruto) * (float(cfg.get("essalud_pct", 9.0)) / 100.0)) if es_vac else _f(det.essalud_empleador)
    c.setFont("Helvetica-Bold", 6.1)
    c.setFillColor(C_TEAL)
    c.drawString(x0 + 1.8 * mm, y_emp_top - 3.3 * mm, "APORTES DEL EMPLEADOR (NO DESCONTABLES)")
    c.setFont("Helvetica", 6.5)
    c.setFillColor(C_TEXT)
    c.drawString(x0 + 1.8 * mm, y_emp_top - 6.6 * mm, "0804  ESSALUD (SEGURO REGULAR 9%)")
    c.setFont("Helvetica-Bold", 6.6)
    c.drawRightString(mid_x - 2.0 * mm, y_emp_top - 6.6 * mm, f"S/ {_money(essalud_m)}")

    mov_inf = _f(_f(det.pasajes) + _f(det.viaticos))
    if not es_vac and not incluir_mov and mov_inf > 0.004:
        c.setFont("Helvetica", 5.8)
        c.setFillColor(C_MUTED)
        c.drawString(x0 + 1.8 * mm, y_body_bot + 1.0 * mm, f"Inf. Movilidad aparte: Pasajes S/ {_money(det.pasajes)} · Viáticos S/ {_money(det.viaticos)}")

    # Dibujar filas de Descuentos (der)
    max_desc_rows = 13
    desc_line_h = min(4.15 * mm, (y_th - y_body_bot - 9.0 * mm) / max(1, len(descuentos)))
    cy = y_th - 3.6 * mm
    if not descuentos:
        c.setFont("Helvetica-Oblique", 6.5)
        c.setFillColor(C_MUTED)
        c.drawString(mid_x + 3.0 * mm, cy, "Sin descuentos ni retenciones en este periodo.")
    else:
        for cod, desc, imp in descuentos[:max_desc_rows]:
            c.setFont("Helvetica", 6.5)
            c.setFillColor(C_MUTED)
            c.drawString(mid_x + 1.8 * mm, cy, cod)
            c.setFillColor(C_TEXT)
            c.drawString(mid_x + 12.0 * mm, cy, _trunc(desc, 36))
            c.setFont("Helvetica-Bold", 6.6)
            c.setFillColor(C_RED)
            c.drawRightString(x0 + w - 2.0 * mm, cy, _money(imp))
            c.setStrokeColor(colors.HexColor("#E2E8F0"))
            c.setLineWidth(0.3)
            c.line(mid_x + 1.2 * mm, cy - 1.1 * mm, x0 + w - 1.2 * mm, cy - 1.1 * mm)
            cy -= desc_line_h

    # Nota de observación / detalle equipos al pie derecho si existe
    obs_txt = " | ".join([s for s in [str(det.desc_equipos_detalle or "").strip(), str(det.observaciones or "").strip()] if s])
    if obs_txt:
        c.setFont("Helvetica", 5.7)
        c.setFillColor(C_MUTED)
        c.drawString(mid_x + 1.8 * mm, y_body_bot + 1.4 * mm, _trunc(f"Obs: {obs_txt}", 66))

    # Línea divisoria vertical central
    c.setStrokeColor(C_BORDER)
    c.setLineWidth(0.6)
    c.line(mid_x, y_body_bot, mid_x, y_body_top)
    c.line(x0, y_body_bot, x0 + w, y_body_bot)

    # ------------------------------------------------------------------
    # 4. BARRA DE TOTALES Y NETO A PAGAR EN NÚMEROS Y LETRAS (14mm)
    # ------------------------------------------------------------------
    tot_h = 8.2 * mm
    let_h = 5.2 * mm
    y_tot = y_body_bot - tot_h
    y_let = y_tot - let_h

    if es_vac:
        tot_ing_v = _f(_f(det.vacaciones_bruto) + _f(det.venta_vac_monto))
        tot_desc_v = _f(det.vac_desc_pension)
        cta_vac_v = 0.0
        neto_pagar = _f(max(0.0, tot_ing_v - tot_desc_v))
    else:
        tot_ing_v = _f(det.total_ingresos)
        tot_desc_v = _f(det.total_descuentos)
        cta_vac_v = _f(det.pago_cuenta_vacaciones)
        neto_pagar = _f(det.neto_fin_mes)

    # 3 o 4 bloques horizontales
    if cta_vac_v > 0.004:
        b_ws = [46 * mm, 46 * mm, 44 * mm, w - 136 * mm]
        b_items = [
            ("TOTAL INGRESOS", f"S/ {_money(tot_ing_v)}", C_BG_HDR, C_GREEN),
            ("TOTAL DESCUENTOS", f"S/ {_money(tot_desc_v)}", C_BG_HDR, C_RED),
            ("(-) PAGO CTA. VAC.", f"S/ {_money(cta_vac_v)}", C_BG_WARN, colors.HexColor("#92400E")),
            ("NETO A PAGAR", f"S/ {_money(neto_pagar)}", C_BG_NET, C_NAVY),
        ]
    else:
        b_ws = [60 * mm, 60 * mm, w - 120 * mm]
        b_items = [
            ("TOTAL INGRESOS", f"S/ {_money(tot_ing_v)}", C_BG_HDR, C_GREEN),
            ("TOTAL DESCUENTOS Y APORTES", f"S/ {_money(tot_desc_v)}", C_BG_HDR, C_RED),
            ("NETO A PAGAR", f"S/ {_money(neto_pagar)}", C_BG_NET, C_NAVY),
        ]

    cx = x0
    c.setStrokeColor(C_BORDER)
    c.setLineWidth(0.5)
    for idx_b, (bw, (blb, bvl, bbg, bfg)) in enumerate(zip(b_ws, b_items)):
        c.setFillColor(bbg)
        c.rect(cx, y_tot, bw, tot_h, stroke=1, fill=1)
        c.setFont("Helvetica-Bold", 5.6)
        c.setFillColor(C_MUTED if idx_b < len(b_ws) - 1 else C_TEAL)
        c.drawString(cx + 2.0 * mm, y_tot + tot_h - 2.6 * mm, blb)
        c.setFont("Helvetica-Bold", 9.0 if idx_b == len(b_ws) - 1 else 8.2)
        c.setFillColor(bfg)
        c.drawRightString(cx + bw - 2.2 * mm, y_tot + 1.5 * mm, bvl)
        cx += bw

    # Banda "SON: ... SOLES"
    c.setFillColor(colors.white)
    c.rect(x0, y_let, w, let_h, stroke=0, fill=1)
    c.setStrokeColor(C_BORDER_LT)
    c.line(x0, y_let, x0 + w, y_let)
    c.setFont("Helvetica-Bold", 6.5)
    c.setFillColor(C_SLATE)
    c.drawString(x0 + 2.2 * mm, y_let + 1.7 * mm, _trunc(monto_en_letras(neto_pagar), 115))

    # ------------------------------------------------------------------
    # 5. BLOQUE DE FIRMAS Y RECIBÍ CONFORME (espacio restante ~24.8mm)
    # ------------------------------------------------------------------
    sig_line_y = y_bot + 8.8 * mm

    # Firma digitalizada del empleador (si fue cargada en Parámetros)
    if firma_abs:
        _dibujar_imagen_proporcional(
            c, firma_abs, x0 + 22 * mm, sig_line_y + 0.6 * mm,
            (w * 0.5) - 44 * mm, 13.8 * mm,
            centrar_x=True, fondo_blanco=False,
        )

    c.setStrokeColor(C_SLATE)
    c.setLineWidth(0.6)
    # Firma empleador (izquierda)
    c.line(x0 + 16 * mm, sig_line_y, mid_x - 16 * mm, sig_line_y)
    # Firma trabajador (derecha)
    c.line(mid_x + 16 * mm, sig_line_y, x0 + w - 16 * mm, sig_line_y)

    c.setFont("Helvetica-Bold", 6.4)
    c.setFillColor(C_TEXT)
    linea_f1 = firmante or firmante_cargo or razon
    c.drawCentredString(x0 + w * 0.25, sig_line_y - 3.2 * mm, _trunc(linea_f1, 44))
    c.setFont("Helvetica", 5.9)
    c.setFillColor(C_MUTED)
    if firmante and firmante_cargo:
        sub_emp = f"{_trunc(firmante_cargo, 24)} · RUC {ruc}"
    elif firmante or firmante_cargo:
        sub_emp = f"{_trunc(razon, 28)} · RUC {ruc}"
    else:
        sub_emp = f"EMPLEADOR · RUC {ruc}"
    c.drawCentredString(x0 + w * 0.25, sig_line_y - 6.2 * mm, sub_emp)

    c.setFont("Helvetica-Bold", 6.4)
    c.setFillColor(C_TEXT)
    c.drawCentredString(x0 + w * 0.75, sig_line_y - 3.2 * mm, _trunc(det.apellidos_nombres or "TRABAJADOR", 44))
    c.setFont("Helvetica", 6.0)
    c.setFillColor(C_MUTED)
    c.drawCentredString(x0 + w * 0.75, sig_line_y - 6.2 * mm, f"RECIBÍ CONFORME · DNI {det.dni or '________'}   Fecha: ___/___/_____")

    c.restoreState()


def generar_pdf_boleta_individual(det, periodo, cfg, duplicado=False, tipo_boleta="mensual"):
    """
    Genera PDF de 1 colaborador:
    - duplicado=False: 1 boleta nítida en la mitad superior A4 (ORIGINAL TRABAJADOR).
    - duplicado=True:  2 copias en la misma hoja A4 (arriba ORIGINAL TRABAJADOR, abajo CARGO EMPLEADOR).
    """
    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    titulo_doc = f"Boleta {det.apellidos_nombres} - {periodo.nombre}"
    c.setTitle(titulo_doc)
    dibujar_boleta_slot(c, TOP_SLOT_Y_TOP, det, periodo, cfg, etiqueta_copia="ORIGINAL TRABAJADOR", tipo_boleta=tipo_boleta)
    if duplicado:
        _dibujar_linea_corte(c)
        dibujar_boleta_slot(c, BOT_SLOT_Y_TOP, det, periodo, cfg, etiqueta_copia="CARGO EMPLEADOR", tipo_boleta=tipo_boleta)
    c.showPage()
    c.save()
    buf.seek(0)
    return buf


def generar_pdf_boletas_masivo(filas, periodo, cfg, modo="2x1", tipo_boleta="mensual"):
    """
    Genera 1 solo PDF consolidado con todas las boletas ordenadas alfabéticamente:
    - modo="2x1":       2 trabajadores distintos por hoja A4 (arriba #1, corte, abajo #2).
    - modo="duplicado": 1 hoja A4 por trabajador (arriba ORIGINAL TRABAJADOR, corte, abajo CARGO EMPLEADOR).
    """
    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    c.setTitle(f"Boletas de Pago - {periodo.nombre}")

    if not filas:
        c.setFont("Helvetica-Bold", 12)
        c.drawCentredString(PAGE_W / 2.0, PAGE_H / 2.0, f"Sin boletas disponibles para {periodo.nombre}.")
        c.showPage()
        c.save()
        buf.seek(0)
        return buf

    if modo == "duplicado":
        for idx, det in enumerate(filas, 1):
            dibujar_boleta_slot(c, TOP_SLOT_Y_TOP, det, periodo, cfg, etiqueta_copia="ORIGINAL TRABAJADOR", nro_correlativo=idx, tipo_boleta=tipo_boleta)
            _dibujar_linea_corte(c)
            dibujar_boleta_slot(c, BOT_SLOT_Y_TOP, det, periodo, cfg, etiqueta_copia="CARGO EMPLEADOR", nro_correlativo=idx, tipo_boleta=tipo_boleta)
            c.showPage()
    else:
        # 2 trabajadores distintos por cada hoja A4
        for i in range(0, len(filas), 2):
            det1 = filas[i]
            dibujar_boleta_slot(c, TOP_SLOT_Y_TOP, det1, periodo, cfg, etiqueta_copia="ORIGINAL TRABAJADOR", nro_correlativo=i + 1, tipo_boleta=tipo_boleta)
            if i + 1 < len(filas):
                det2 = filas[i + 1]
                _dibujar_linea_corte(c)
                dibujar_boleta_slot(c, BOT_SLOT_Y_TOP, det2, periodo, cfg, etiqueta_copia="ORIGINAL TRABAJADOR", nro_correlativo=i + 2, tipo_boleta=tipo_boleta)
            c.showPage()

    c.save()
    buf.seek(0)
    return buf


def _nombre_seguro(texto):
    s = re.sub(r"[^A-Za-z0-9ÁÉÍÓÚÑáéíóúñ_-]+", "_", str(texto or "").strip())
    return s.strip("_")[:60] or "COLABORADOR"


def generar_zip_boletas_individuales(filas, periodo, cfg, duplicado=False, tipo_boleta="mensual"):
    """Genera un archivo ZIP con 1 PDF individual nombrado DNI_APELLIDOS_NOMBRES.pdf por cada colaborador."""
    zbuf = BytesIO()
    pref = "BoletaVac" if tipo_boleta == "vacaciones" else "Boleta"
    with zipfile.ZipFile(zbuf, "w", zipfile.ZIP_DEFLATED) as zf:
        for idx, det in enumerate(filas, 1):
            pdf_b = generar_pdf_boleta_individual(det, periodo, cfg, duplicado=duplicado, tipo_boleta=tipo_boleta)
            dni = _nombre_seguro(det.dni or f"ID{det.empleado_id}")
            nom = _nombre_seguro(det.apellidos_nombres)
            fname = f"{idx:03d}_{pref}_{periodo.anio}_{int(periodo.mes):02d}_{dni}_{nom}.pdf"
            zf.writestr(fname, pdf_b.getvalue())
    zbuf.seek(0)
    return zbuf


# =============================================================================
# BOLETAS / SUSTENTOS DE PASAJES Y VIÁTICOS (ART. 37° INC. a1 TUO LIR · 2 POR HOJA A4)
# =============================================================================
C_EMERALD = colors.HexColor("#0F766E")
C_EMERALD_LT = colors.HexColor("#CCFBF1")
C_EMERALD_BG = colors.HexColor("#F0FDFA")


def dibujar_boleta_movilidad_slot(
    c, y_top, det, periodo, cfg,
    subtipo="unificada",
    etiqueta_copia="ORIGINAL TRABAJADOR",
    nro_correlativo=None,
):
    """
    Dibuja 1 Boleta / Planilla de Sustento de Movilidad y/o Viáticos completa
    en formato corporativo SUNAT (Art. 37° inc. a1 TUO LIR) dentro de 194mm × 139mm.
    subtipo: 'unificada' (Pasajes + Viáticos + Reg.) | 'pasajes' (SUSTENTO 1) | 'viaticos' (SUSTENTO 2)
    """
    x0 = MARGIN_X
    w = BOX_W
    y_bot = y_top - SLOT_H
    mid_x = x0 + (w / 2.0)

    c.saveState()

    # Marco exterior completo
    c.setStrokeColor(C_EMERALD)
    c.setLineWidth(0.95)
    c.rect(x0, y_bot, w, SLOT_H, stroke=1, fill=0)

    # ------------------------------------------------------------------
    # 1. CABECERA CORPORATIVA VERDE-TEAL (13.5mm)
    # ------------------------------------------------------------------
    hdr_h = 13.5 * mm
    y_hdr = y_top - hdr_h
    c.setFillColor(C_EMERALD)
    c.rect(x0, y_hdr, w, hdr_h, stroke=0, fill=1)

    razon = str(cfg.get("razon_social") or "CONSORCIO ECMAN - RADIAN").upper()
    nom_com = str(cfg.get("nombre_comercial") or "").strip().upper()
    ruc = str(cfg.get("ruc") or "20613269381")
    dir_fisc = str(cfg.get("direccion_fiscal") or "").strip().upper()
    ciudad = str(cfg.get("ciudad") or "").strip().upper()
    tel_emp = str(cfg.get("telefono_empresa") or "").strip()
    correo_emp = str(cfg.get("correo_empresa") or "").strip()
    firmante = str(cfg.get("firmante_nombre") or "").strip().upper()
    firmante_cargo = str(cfg.get("firmante_cargo") or "").strip().upper()
    logo_abs = cfg.get("_logo_abs") or ""
    firma_abs = cfg.get("_firma_abs") or ""

    titulos_map = {
        "unificada": "BOLETA DE PAGO DE PASAJES Y VIÁTICOS",
        "pasajes": "PLANILLA DE GASTOS DE MOVILIDAD (PASAJES)",
        "viaticos": "PLANILLA POR GASTOS DE VIÁTICOS",
    }
    titulo = titulos_map.get(subtipo, titulos_map["unificada"])
    per_txt = f"{str(periodo.nombre or '').upper()}  ({int(periodo.mes):02d}/{int(periodo.anio)})"
    rango_txt = f"DEL {_fmt_fecha(periodo.fecha_inicio)} AL {_fmt_fecha(periodo.fecha_fin)}"

    logo_w = _dibujar_imagen_proporcional(
        c, logo_abs, x0 + 2.2 * mm, y_hdr + 1.5 * mm, 24.0 * mm, hdr_h - 3.0 * mm,
        centrar_x=False, fondo_blanco=True,
    )
    txt_x = x0 + (logo_w + 4.4 * mm if logo_w > 0 else 3.0 * mm)
    max_razon_ch = 38 if logo_w > 0 else 52
    max_sub_ch = 58 if logo_w > 0 else 72

    razon_display = f"{razon} ({nom_com})" if (nom_com and nom_com != razon) else razon
    ubic_txt = " - ".join([p for p in [dir_fisc, ciudad] if p])
    linea2 = f"RUC: {ruc}" + (f"  |  {ubic_txt}" if ubic_txt else "  |  CONDICIÓN DE TRABAJO — NO REMUNERATIVO")
    cont_txt = " · ".join([p for p in [f"Tel: {tel_emp}" if tel_emp else "", correo_emp] if p])
    linea3 = f"Ciclo: {rango_txt}" + (f"  |  {cont_txt}" if cont_txt else "  |  PAGO INDEPENDIENTE DE PLANILLA MENSUAL")

    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 8.8 if logo_w > 0 else 9.2)
    c.drawString(txt_x, y_top - 4.7 * mm, _trunc(razon_display, max_razon_ch))
    c.setFont("Helvetica", 6.6 if logo_w > 0 else 6.8)
    c.setFillColor(colors.HexColor("#CCFBF1"))
    c.drawString(txt_x, y_top - 8.5 * mm, _trunc(linea2, max_sub_ch))
    c.drawString(txt_x, y_top - 11.8 * mm, _trunc(linea3, max_sub_ch))

    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 8.0)
    c.drawRightString(x0 + w - 3.0 * mm, y_top - 4.6 * mm, titulo)
    c.setFont("Helvetica-Bold", 7.3)
    c.setFillColor(colors.HexColor("#99F6E4"))
    c.drawRightString(x0 + w - 3.0 * mm, y_top - 8.4 * mm, f"PERIODO: {per_txt}")
    c.setFont("Helvetica", 6.4)
    c.setFillColor(colors.HexColor("#E2E8F0"))
    nro_s = f"N° {int(nro_correlativo):03d}  ·  " if nro_correlativo else ""
    c.drawRightString(x0 + w - 3.0 * mm, y_top - 11.8 * mm, f"{nro_s}{etiqueta_copia}")

    # ------------------------------------------------------------------
    # 2. DATOS DEL TRABAJADOR (2 filas de 7mm = 14mm)
    # ------------------------------------------------------------------
    row_h = 7.0 * mm
    y_g1 = y_hdr - row_h
    y_g2 = y_g1 - row_h

    c.setFillColor(C_EMERALD_BG)
    c.rect(x0, y_g2, w, row_h, stroke=0, fill=1)
    c.setStrokeColor(C_BORDER_LT)
    c.setLineWidth(0.45)
    c.line(x0, y_g1, x0 + w, y_g1)
    c.line(x0, y_g2, x0 + w, y_g2)

    def _kv(cx, cy_b, cw, lbl, val, bold_v=False):
        c.setFont("Helvetica-Bold", 5.5)
        c.setFillColor(C_MUTED)
        c.drawString(cx + 1.8 * mm, cy_b + row_h - 2.3 * mm, lbl)
        c.setFont("Helvetica-Bold" if bold_v else "Helvetica", 7.0)
        c.setFillColor(C_TEXT)
        c.drawString(cx + 1.8 * mm, cy_b + 1.4 * mm, _trunc(val, max(6, int((cw / mm) * 0.60))))

    cols1 = [96 * mm, 30 * mm, w - 126 * mm]
    cx = x0
    for cw, (lb, vl, bv) in zip(cols1, [
        ("NOMBRES Y APELLIDOS DEL TRABAJADOR", det.apellidos_nombres or "-", True),
        ("DOC. IDENTIDAD (DNI)", det.dni or "-", True),
        ("CARGO", det.cargo or "-", False),
    ]):
        _kv(cx, y_g1, cw, lb, vl, bv)
        cx += cw
        if cx < x0 + w - 0.5:
            c.line(cx, y_g1, cx, y_hdr)

    banco_cta = f"{det.banco or '-'} {det.numero_cuenta or ''}".strip()
    cols2 = [56 * mm, 76 * mm, w - 132 * mm]
    cx = x0
    for cw, (lb, vl, bv) in zip(cols2, [
        ("ÁREA OPERATIVA", det.area or "-", True),
        ("PERIODO DE DESPLAZAMIENTO", rango_txt, False),
        ("BANCO / N° CUENTA DE ABONO", banco_cta or "—", False),
    ]):
        _kv(cx, y_g2, cw, lb, vl, bv)
        cx += cw
        if cx < x0 + w - 0.5:
            c.line(cx, y_g2, cx, y_g1)

    # ------------------------------------------------------------------
    # 3. TABLA DE DESPLAZAMIENTO Y GASTOS (55.5mm)
    # ------------------------------------------------------------------
    body_h = 55.5 * mm
    y_body_top = y_g2
    y_body_bot = y_body_top - body_h
    th_h = 6.0 * mm
    y_th = y_body_top - th_h

    c.setFillColor(C_SLATE)
    c.rect(x0, y_th, w, th_h, stroke=0, fill=1)

    # Columnas: MES/AÑO (20mm) | MOTIVO / CONCEPTO (54mm) | DESTINO / RUTA / PERIODO (74mm) | DÍAS (16mm) | IMPORTE S/ (30mm)
    t_ws = [20 * mm, 54 * mm, 74 * mm, 16 * mm, w - 164 * mm]
    t_hdrs = ["MES / AÑO", "MOTIVO / CONCEPTO", "DESTINO / RUTA / PERIODO", "DÍAS", "IMPORTE S/"]
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 6.6)
    cx = x0
    for ci_t, (cw, htxt) in enumerate(zip(t_ws, t_hdrs)):
        if ci_t == 4:
            c.drawRightString(cx + cw - 2.2 * mm, y_th + 1.9 * mm, htxt)
        elif ci_t in (0, 3):
            c.drawCentredString(cx + cw / 2.0, y_th + 1.9 * mm, htxt)
        else:
            c.drawString(cx + 2.0 * mm, y_th + 1.9 * mm, htxt)
        cx += cw

    pas = _f(det.pasajes)
    via = _f(det.viaticos)
    reg = _f(getattr(det, "regularizacion_movilidad", 0.0))
    dp = int(getattr(det, "dias_pasajes", 0) or 0)
    dv = int(getattr(det, "dias_viaticos", 0) or 0)
    rutas = str(getattr(det, "rutas_movilidad", "") or "").strip()
    obs_m = str(getattr(det, "obs_movilidad", "") or "").strip()
    ym_lbl = f"{int(periodo.mes):02d}/{int(periodo.anio)}"

    lineas = []
    if subtipo in ("unificada", "pasajes") and pas > 0.004:
        dest_p = f"{rango_txt}" + (f" · {rutas}" if rutas else " · LABORES DE CAMPO")
        lineas.append((ym_lbl, "PASAJES (MOVILIDAD DE CAMPO)", dest_p, f"{dp} d" if dp > 0 else "—", pas))
    if subtipo in ("unificada", "viaticos") and via > 0.004:
        dest_v = rutas if rutas else f"{rango_txt} · COMISIÓN OPERATIVA"
        lineas.append((ym_lbl, "VIÁTICOS (ALIMENTACIÓN / RUTA)", dest_v, f"{dv} d" if dv > 0 else "—", via))
    if subtipo in ("unificada", "pasajes") and abs(reg) > 0.004:
        dest_r = obs_m if obs_m else "REGULARIZACIÓN / REINTEGRO PERIODO ANTERIOR"
        lineas.append((ym_lbl, "REGULARIZACIÓN DE MOVILIDAD", dest_r, "—", reg))

    total_mov = _f(sum(r[4] for r in lineas))

    # Dibujar 5 filas cuadriculadas (las que tengan datos + vacías de relleno elegante estilo SUNAT)
    n_slots_tbl = max(4, len(lineas))
    fila_h = 7.4 * mm
    cy_row = y_th
    c.setStrokeColor(C_BORDER_LT)
    c.setLineWidth(0.4)
    for idx_r in range(n_slots_tbl):
        y_rbot = cy_row - fila_h
        if idx_r % 2 == 1:
            c.setFillColor(colors.HexColor("#F8FAFC"))
            c.rect(x0, y_rbot, w, fila_h, stroke=0, fill=1)
        c.line(x0, y_rbot, x0 + w, y_rbot)
        if idx_r < len(lineas):
            ym_v, mot_v, dst_v, dias_v, imp_v = lineas[idx_r]
            cx = x0
            c.setFillColor(C_TEXT)
            c.setFont("Helvetica-Bold", 6.8)
            c.drawCentredString(cx + t_ws[0] / 2.0, y_rbot + 2.4 * mm, ym_v)
            cx += t_ws[0]
            c.drawString(cx + 2.0 * mm, y_rbot + 2.4 * mm, _trunc(mot_v, 33))
            cx += t_ws[1]
            c.setFont("Helvetica", 6.6)
            c.drawString(cx + 2.0 * mm, y_rbot + 2.4 * mm, _trunc(dst_v, 48))
            cx += t_ws[2]
            c.setFont("Helvetica", 6.8)
            c.drawCentredString(cx + t_ws[3] / 2.0, y_rbot + 2.4 * mm, dias_v)
            cx += t_ws[3]
            c.setFont("Helvetica-Bold", 7.3)
            c.setFillColor(C_EMERALD if imp_v >= 0 else C_RED)
            c.drawRightString(cx + t_ws[4] - 2.2 * mm, y_rbot + 2.4 * mm, _money(imp_v))
        cy_row = y_rbot

    # Líneas verticales de columnas dentro de la tabla
    cx = x0
    for cw in t_ws[:-1]:
        cx += cw
        c.line(cx, cy_row, cx, y_th)

    # Nota de control tributario SUNAT 4% RMV + Observación adicional dentro del espacio inferior de la tabla
    rmv_v = float(cfg.get("rmv", 1130.0))
    tope_4pct = _f(rmv_v * 0.04)
    y_info = cy_row - 4.2 * mm
    if subtipo in ("unificada", "pasajes") and pas > 0.004 and dp > 0:
        prom_d = _f(pas / dp)
        ok_tope = prom_d <= tope_4pct
        c.setFont("Helvetica-Bold", 6.1)
        c.setFillColor(C_EMERALD if ok_tope else colors.HexColor("#B45309"))
        c.drawString(
            x0 + 2.0 * mm, y_info,
            f"Control Tributario SUNAT (4% RMV = S/ {tope_4pct:.2f}/día): Promedio diario pasajes S/ {prom_d:.2f}/día en {dp} día(s) — {'Dentro del límite deducible' if ok_tope else 'Excede límite diario referencial'}."
        )
        y_info -= 3.8 * mm
    if obs_m and abs(reg) <= 0.004:
        c.setFont("Helvetica", 6.1)
        c.setFillColor(C_SLATE)
        c.drawString(x0 + 2.0 * mm, y_info, _trunc(f"Observación / Detalle: {obs_m}", 115))
        y_info -= 3.6 * mm
    if rutas and subtipo == "viaticos":
        c.setFont("Helvetica", 6.1)
        c.setFillColor(C_SLATE)
        c.drawString(x0 + 2.0 * mm, y_info, _trunc(f"Rutas / Localidades atendidas: {rutas}", 115))

    # Caja Base Legal SUNAT (al pie del bloque de tabla, 10mm)
    legal_h = 9.2 * mm
    c.setFillColor(colors.HexColor("#F8FAFC"))
    c.rect(x0, y_body_bot, w, legal_h, stroke=0, fill=1)
    c.setStrokeColor(C_BORDER_LT)
    c.line(x0, y_body_bot + legal_h, x0 + w, y_body_bot + legal_h)
    c.line(x0, y_body_bot, x0 + w, y_body_bot)
    c.setFont("Helvetica-Bold", 5.8)
    c.setFillColor(C_EMERALD)
    c.drawString(x0 + 2.0 * mm, y_body_bot + legal_h - 3.1 * mm, "BASE LEGAL TRIBUTARIA (SUNAT):")
    c.setFont("Helvetica", 5.8)
    c.setFillColor(C_SLATE)
    c.drawString(
        x0 + 2.0 * mm, y_body_bot + 3.2 * mm,
        "Inciso a1) del artículo 37° del TUO de la Ley del Impuesto a la Renta (D.S. N° 179-2004-EF) e inciso v) del artículo 21° del Reglamento de la LIR."
    )
    c.drawString(
        x0 + 2.0 * mm, y_body_bot + 0.9 * mm,
        "Importe otorgado como condición de trabajo / movilidad para el desempeño de funciones en campo; no constituye remuneración computable ni afecta AFP/ONP/EsSalud."
    )

    # ------------------------------------------------------------------
    # 4. BARRA DE TOTAL A PAGAR + MONTO EN LETRAS (13.4mm)
    # ------------------------------------------------------------------
    tot_h = 8.2 * mm
    let_h = 5.2 * mm
    y_tot = y_body_bot - tot_h
    y_let = y_tot - let_h

    c.setFillColor(C_EMERALD_LT)
    c.setStrokeColor(C_EMERALD)
    c.setLineWidth(0.6)
    c.rect(x0, y_tot, w, tot_h, stroke=1, fill=1)

    c.setFont("Helvetica-Bold", 7.2)
    c.setFillColor(C_EMERALD)
    lbl_tot = {
        "unificada": "TOTAL A PAGAR — PASAJES, VIÁTICOS Y REGULARIZACIÓN (PAGO APARTE)",
        "pasajes": "TOTAL A PAGAR — PLANILLA DE MOVILIDAD / PASAJES (PAGO APARTE)",
        "viaticos": "TOTAL A PAGAR — PLANILLA DE GASTOS DE VIÁTICOS (PAGO APARTE)",
    }.get(subtipo, "TOTAL A PAGAR")
    c.drawString(x0 + 3.0 * mm, y_tot + 2.7 * mm, lbl_tot)

    c.setFont("Helvetica-Bold", 10.2)
    c.setFillColor(C_NAVY)
    c.drawRightString(x0 + w - 3.0 * mm, y_tot + 2.3 * mm, f"S/ {_money(total_mov)}")

    # Monto en letras
    c.setFillColor(colors.white)
    c.rect(x0, y_let, w, let_h, stroke=0, fill=1)
    c.setStrokeColor(C_BORDER_LT)
    c.line(x0, y_let, x0 + w, y_let)
    c.setFont("Helvetica-Bold", 6.5)
    c.setFillColor(C_SLATE)
    c.drawString(x0 + 2.2 * mm, y_let + 1.7 * mm, _trunc(monto_en_letras(total_mov), 115))

    # ------------------------------------------------------------------
    # 5. BLOQUE DE FIRMAS (Empleador digitalizada + Recibí Conforme Trabajador)
    # ------------------------------------------------------------------
    sig_line_y = y_bot + 9.2 * mm
    if firma_abs:
        _dibujar_imagen_proporcional(
            c, firma_abs, x0 + 22 * mm, sig_line_y + 0.6 * mm,
            (w * 0.5) - 44 * mm, 14.5 * mm,
            centrar_x=True, fondo_blanco=False,
        )

    c.setStrokeColor(C_SLATE)
    c.setLineWidth(0.6)
    c.line(x0 + 16 * mm, sig_line_y, mid_x - 16 * mm, sig_line_y)
    c.line(mid_x + 16 * mm, sig_line_y, x0 + w - 16 * mm, sig_line_y)

    c.setFont("Helvetica-Bold", 6.4)
    c.setFillColor(C_TEXT)
    linea_f1 = firmante or firmante_cargo or razon
    c.drawCentredString(x0 + w * 0.25, sig_line_y - 3.2 * mm, _trunc(linea_f1, 44))
    c.setFont("Helvetica", 5.9)
    c.setFillColor(C_MUTED)
    if firmante and firmante_cargo:
        sub_emp = f"{_trunc(firmante_cargo, 24)} · RUC {ruc}"
    elif firmante or firmante_cargo:
        sub_emp = f"{_trunc(razon, 28)} · RUC {ruc}"
    else:
        sub_emp = f"EMPLEADOR · RUC {ruc}"
    c.drawCentredString(x0 + w * 0.25, sig_line_y - 6.2 * mm, sub_emp)

    c.setFont("Helvetica-Bold", 6.4)
    c.setFillColor(C_TEXT)
    c.drawCentredString(x0 + w * 0.75, sig_line_y - 3.2 * mm, _trunc(det.apellidos_nombres or "TRABAJADOR", 44))
    c.setFont("Helvetica", 6.0)
    c.setFillColor(C_MUTED)
    c.drawCentredString(x0 + w * 0.75, sig_line_y - 6.2 * mm, f"FIRMA DEL TRABAJADOR · DNI {det.dni or '________'}   Fecha: ___/___/_____")

    c.restoreState()


def generar_pdf_movilidad_individual(det, periodo, cfg, subtipo="unificada", duplicado=False):
    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    c.setTitle(f"Boleta Movilidad {det.apellidos_nombres} - {periodo.nombre}")
    dibujar_boleta_movilidad_slot(c, TOP_SLOT_Y_TOP, det, periodo, cfg, subtipo=subtipo, etiqueta_copia="ORIGINAL TRABAJADOR")
    if duplicado:
        _dibujar_linea_corte(c)
        dibujar_boleta_movilidad_slot(c, BOT_SLOT_Y_TOP, det, periodo, cfg, subtipo=subtipo, etiqueta_copia="CARGO EMPLEADOR")
    c.showPage()
    c.save()
    buf.seek(0)
    return buf


def generar_pdf_movilidad_masivo(filas, periodo, cfg, subtipo="unificada", modo="2x1"):
    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    c.setTitle(f"Boletas Pasajes y Viaticos - {periodo.nombre}")
    if not filas:
        c.setFont("Helvetica-Bold", 12)
        c.drawCentredString(PAGE_W / 2.0, PAGE_H / 2.0, f"Sin registros de pasajes o viáticos para {periodo.nombre}.")
        c.showPage()
        c.save()
        buf.seek(0)
        return buf

    if modo == "duplicado":
        for idx, det in enumerate(filas, 1):
            dibujar_boleta_movilidad_slot(c, TOP_SLOT_Y_TOP, det, periodo, cfg, subtipo=subtipo, etiqueta_copia="ORIGINAL TRABAJADOR", nro_correlativo=idx)
            _dibujar_linea_corte(c)
            dibujar_boleta_movilidad_slot(c, BOT_SLOT_Y_TOP, det, periodo, cfg, subtipo=subtipo, etiqueta_copia="CARGO EMPLEADOR", nro_correlativo=idx)
            c.showPage()
    else:
        for i in range(0, len(filas), 2):
            det1 = filas[i]
            dibujar_boleta_movilidad_slot(c, TOP_SLOT_Y_TOP, det1, periodo, cfg, subtipo=subtipo, etiqueta_copia="ORIGINAL TRABAJADOR", nro_correlativo=i + 1)
            if i + 1 < len(filas):
                det2 = filas[i + 1]
                _dibujar_linea_corte(c)
                dibujar_boleta_movilidad_slot(c, BOT_SLOT_Y_TOP, det2, periodo, cfg, subtipo=subtipo, etiqueta_copia="ORIGINAL TRABAJADOR", nro_correlativo=i + 2)
            c.showPage()

    c.save()
    buf.seek(0)
    return buf


def generar_zip_movilidad_individuales(filas, periodo, cfg, subtipo="unificada", duplicado=False):
    zbuf = BytesIO()
    etiq = {"unificada": "Movilidad", "pasajes": "Pasajes", "viaticos": "Viaticos"}.get(subtipo, "Movilidad")
    with zipfile.ZipFile(zbuf, "w", zipfile.ZIP_DEFLATED) as zf:
        for idx, det in enumerate(filas, 1):
            pdf_b = generar_pdf_movilidad_individual(det, periodo, cfg, subtipo=subtipo, duplicado=duplicado)
            dni = _nombre_seguro(det.dni or f"ID{det.empleado_id}")
            nom = _nombre_seguro(det.apellidos_nombres)
            fname = f"{idx:03d}_Boleta{etiq}_{periodo.anio}_{int(periodo.mes):02d}_{dni}_{nom}.pdf"
            zf.writestr(fname, pdf_b.getvalue())
    zbuf.seek(0)
    return zbuf
