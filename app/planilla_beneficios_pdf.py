"""
Generador PDF Corporativo de Beneficios Sociales y Cese (Perú):
1. Boleta de Gratificación (Ley 27735 / Ley 30334) — 2 por hoja A4 (y Original+Cargo / ZIP).
2. Hoja de Liquidación / Depósito CTS (D.S. 001-97-TR) — 2 por hoja A4 (y Original+Cargo / ZIP).
3. Hoja de Liquidación de Beneficios Sociales por Cese (A4 formal completa).
4. Certificado de Trabajo (A4 formal, plazo legal 48 h).
5. Carta de Liberación de CTS al Banco (Art. 45° D.S. 001-97-TR, A4 formal).
6. Paquete Completo de Cese (los 3 documentos legales en 1 solo PDF).

Usa dinámicamente los Datos de Empresa (Razón Social, RUC, Dirección, Ciudad, Logo, Firma
del Empleador, Firmante y Cargo) configurados en Empresa y Parámetros.
"""

from io import BytesIO
import os
import zipfile
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

from .planilla_boletas_pdf import (
    PAGE_W, PAGE_H, MARGIN_X, BOX_W, SLOT_H,
    TOP_SLOT_Y_TOP, BOT_SLOT_Y_TOP,
    C_NAVY, C_TEAL, C_SLATE, C_MUTED, C_BORDER, C_BORDER_LT,
    C_BG_HDR, C_BG_NET, C_GREEN, C_RED, C_TEXT,
    AFP_LABELS_PDF,
    _f, _money, _trunc, _fmt_fecha, monto_en_letras,
    _dibujar_imagen_proporcional, _dibujar_linea_corte, _nombre_seguro,
)

C_INDIGO = colors.HexColor("#3730A3")
C_INDIGO_LT = colors.HexColor("#E0E7FF")
C_AMBER = colors.HexColor("#B45309")
C_AMBER_LT = colors.HexColor("#FEF3C7")

MESES_LARGO = (
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
)

MOTIVOS_CESE_LBL = {
    "RENUNCIA": "Renuncia Voluntaria del Trabajador",
    "VENCIMIENTO_CONTRATO": "Vencimiento / No Renovación de Contrato de Trabajo",
    "MUTUO_DISENSO": "Mutuo Disenso entre Empleador y Trabajador",
    "DESPIDO_ARBITRARIO": "Despido Arbitrario (Con Indemnización Legal)",
    "DESPIDO_FALTA_GRAVE": "Despido por Causa Justa / Falta Grave",
    "PERIODO_PRUEBA": "Cese por No Superación de Periodo de Prueba",
    "FALLECIMIENTO": "Fallecimiento del Trabajador",
}


def _fecha_larga_es(d):
    if not d:
        return "___ de __________ de ____"
    try:
        return f"{d.day:02d} de {MESES_LARGO[d.month - 1]} de {d.year}"
    except Exception:
        return str(d)


def _emp_meta(cfg):
    razon = str(cfg.get("razon_social") or "CONSORCIO ECMAN - RADIAN").upper()
    nom_com = str(cfg.get("nombre_comercial") or "").strip().upper()
    ruc = str(cfg.get("ruc") or "20613269381")
    dir_fisc = str(cfg.get("direccion_fiscal") or "").strip().upper()
    ciudad = str(cfg.get("ciudad") or "Trujillo").strip()
    tel = str(cfg.get("telefono_empresa") or "").strip()
    correo = str(cfg.get("correo_empresa") or "").strip()
    firmante = str(cfg.get("firmante_nombre") or "").strip().upper()
    cargo_f = str(cfg.get("firmante_cargo") or "").strip().upper()
    dni_f = str(cfg.get("firmante_dni") or "").strip()
    return {
        "razon": razon,
        "razon_disp": f"{razon} ({nom_com})" if (nom_com and nom_com != razon) else razon,
        "ruc": ruc,
        "direccion": dir_fisc,
        "ciudad": ciudad,
        "tel": tel,
        "correo": correo,
        "firmante": firmante,
        "cargo_f": cargo_f,
        "dni_f": dni_f,
        "logo_abs": cfg.get("_logo_abs") or "",
        "firma_abs": cfg.get("_firma_abs") or "",
    }


# =============================================================================
# 1. BOLETA DE GRATIFICACIÓN / CTS — 2 POR HOJA A4
# =============================================================================
def dibujar_boleta_beneficio_slot(
    c, y_top, det, periodo, cfg,
    etiqueta_copia="ORIGINAL TRABAJADOR",
    nro_correlativo=None,
):
    """Dibuja 1 Boleta de Gratificación (Ley 27735) o Liquidación CTS (D.S. 001-97-TR) en 194mm × 139mm."""
    x0 = MARGIN_X
    w = BOX_W
    y_bot = y_top - SLOT_H
    mid_x = x0 + (w / 2.0)
    es_cts = str(periodo.tipo or "").upper() == "CTS"
    color_pri = C_AMBER if es_cts else C_INDIGO
    color_lt = C_AMBER_LT if es_cts else C_INDIGO_LT
    em = _emp_meta(cfg)

    c.saveState()
    c.setStrokeColor(color_pri)
    c.setLineWidth(0.95)
    c.rect(x0, y_bot, w, SLOT_H, stroke=1, fill=0)

    # Cabecera (13.5mm)
    hdr_h = 13.5 * mm
    y_hdr = y_top - hdr_h
    c.setFillColor(color_pri)
    c.rect(x0, y_hdr, w, hdr_h, stroke=0, fill=1)

    logo_w = _dibujar_imagen_proporcional(
        c, em["logo_abs"], x0 + 2.2 * mm, y_hdr + 1.5 * mm, 24.0 * mm, hdr_h - 3.0 * mm,
        centrar_x=False, fondo_blanco=True,
    )
    txt_x = x0 + (logo_w + 4.4 * mm if logo_w > 0 else 3.0 * mm)
    max_rch = 36 if logo_w > 0 else 50
    max_sch = 56 if logo_w > 0 else 70

    ubic = " - ".join([p for p in [em["direccion"], em["ciudad"].upper()] if p])
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 8.8 if logo_w > 0 else 9.2)
    c.drawString(txt_x, y_top - 4.7 * mm, _trunc(em["razon_disp"], max_rch))
    c.setFont("Helvetica", 6.6)
    c.setFillColor(colors.HexColor("#F1F5F9"))
    c.drawString(txt_x, y_top - 8.5 * mm, _trunc(f"RUC: {em['ruc']}" + (f"  |  {ubic}" if ubic else ""), max_sch))
    c.drawString(txt_x, y_top - 11.8 * mm, f"Semestre: {_fmt_fecha(periodo.fecha_inicio)} al {_fmt_fecha(periodo.fecha_fin)}  |  Rég.: {periodo.regimen_laboral or 'GENERAL'}")

    titulo = "HOJA DE LIQUIDACIÓN DE DEPÓSITO CTS" if es_cts else "BOLETA DE PAGO DE GRATIFICACIÓN"
    ley = "D.S. N° 001-97-TR (TUO Ley CTS)" if es_cts else "Ley N° 27735 · Ley N° 30334 (Bonif. Extraord.)"
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 8.0)
    c.drawRightString(x0 + w - 3.0 * mm, y_top - 4.6 * mm, titulo)
    c.setFont("Helvetica-Bold", 7.3)
    c.setFillColor(color_lt)
    c.drawRightString(x0 + w - 3.0 * mm, y_top - 8.4 * mm, str(periodo.nombre or "").upper())
    c.setFont("Helvetica", 6.3)
    c.setFillColor(colors.HexColor("#E2E8F0"))
    nro_s = f"N° {int(nro_correlativo):03d} · " if nro_correlativo else ""
    c.drawRightString(x0 + w - 3.0 * mm, y_top - 11.8 * mm, f"{nro_s}{etiqueta_copia}")

    # Datos del trabajador (2 filas = 14mm)
    row_h = 7.0 * mm
    y_g1 = y_hdr - row_h
    y_g2 = y_g1 - row_h
    c.setFillColor(C_BG_HDR)
    c.rect(x0, y_g2, w, row_h, stroke=0, fill=1)
    c.setStrokeColor(C_BORDER_LT)
    c.setLineWidth(0.45)
    c.line(x0, y_g1, x0 + w, y_g1)
    c.line(x0, y_g2, x0 + w, y_g2)

    def _kv(cx, cy_b, cw, lbl, val, bv=False):
        c.setFont("Helvetica-Bold", 5.5)
        c.setFillColor(C_MUTED)
        c.drawString(cx + 1.8 * mm, cy_b + row_h - 2.3 * mm, lbl)
        c.setFont("Helvetica-Bold" if bv else "Helvetica", 6.9)
        c.setFillColor(C_TEXT)
        c.drawString(cx + 1.8 * mm, cy_b + 1.4 * mm, _trunc(val, max(6, int((cw / mm) * 0.60))))

    cx = x0
    for cw, (lb, vl, bv) in zip([96 * mm, 28 * mm, 28 * mm, w - 152 * mm], [
        ("APELLIDOS Y NOMBRES", det.apellidos_nombres or "-", True),
        ("DNI", det.dni or "-", True),
        ("FECHA INGRESO", _fmt_fecha(det.fecha_ingreso), False),
        ("TIEMPO COMPUTABLE", f"{int(det.meses_computables or 0)} m / {int(det.dias_computables or 0)} d", True),
    ]):
        _kv(cx, y_g1, cw, lb, vl, bv)
        cx += cw
        if cx < x0 + w - 0.5:
            c.line(cx, y_g1, cx, y_hdr)

    cta_dest = det.cuenta_cts or f"{det.banco or '-'} {det.numero_cuenta or ''}".strip()
    cx = x0
    for cw, (lb, vl, bv) in zip([66 * mm, 44 * mm, 32 * mm, w - 142 * mm], [
        ("ÁREA / CARGO", f"{det.area or '-'} — {det.cargo or '-'}", False),
        ("CUENTA / BANCO DEPÓSITO", cta_dest or "—", False),
        ("FALTAS INJUST. (F)", f"{int(det.faltas_injust or 0)} día(s)", False),
        ("REM. COMPUTABLE", f"S/ {_money(det.rem_computable)}", True),
    ]):
        _kv(cx, y_g2, cw, lb, vl, bv)
        cx += cw
        if cx < x0 + w - 0.5:
            c.line(cx, y_g2, cx, y_g1)

    # Cuerpo detalle de cálculo (55.5mm)
    body_h = 55.5 * mm
    y_body_top = y_g2
    y_body_bot = y_body_top - body_h
    th_h = 5.8 * mm
    y_th = y_body_top - th_h

    c.setFillColor(C_SLATE)
    c.rect(x0, y_th, w, th_h, stroke=0, fill=1)
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 6.6)
    c.drawString(x0 + 2.0 * mm, y_th + 1.8 * mm, "1. COMPOSICIÓN DE REMUNERACIÓN COMPUTABLE")
    c.drawRightString(mid_x - 2.0 * mm, y_th + 1.8 * mm, "IMPORTE S/")
    c.drawString(mid_x + 2.0 * mm, y_th + 1.8 * mm, "2. CÁLCULO DEL BENEFICIO Y DESCUENTOS")
    c.drawRightString(x0 + w - 2.0 * mm, y_th + 1.8 * mm, "IMPORTE S/")

    # Izquierda: Remuneración Computable
    izq_rows = [
        ("Sueldo Básico Mensual", _f(det.sueldo_basico)),
        ("Asignación Familiar", _f(det.asig_familiar)),
        ("Promedio Rem. Variables (6m)", _f(det.prom_variables_6m)),
    ]
    if es_cts:
        izq_rows.append(("1/6 Última Gratificación", _f(det.sexto_gratificacion)))
    izq_rows.append(("TOTAL REM. COMPUTABLE", _f(det.rem_computable)))

    cy = y_th - 4.4 * mm
    for idx_i, (lb, vl) in enumerate(izq_rows):
        es_tot = (idx_i == len(izq_rows) - 1)
        c.setFont("Helvetica-Bold" if es_tot else "Helvetica", 6.9 if es_tot else 6.7)
        c.setFillColor(color_pri if es_tot else C_TEXT)
        c.drawString(x0 + 2.2 * mm, cy, lb)
        c.drawRightString(mid_x - 2.2 * mm, cy, _money(vl))
        c.setStrokeColor(C_BORDER_LT)
        c.setLineWidth(0.35)
        c.line(x0 + 1.5 * mm, cy - 1.3 * mm, mid_x - 1.5 * mm, cy - 1.3 * mm)
        cy -= 5.8 * mm

    # Derecha: Cálculo del beneficio
    if es_cts:
        der_rows = [
            (f"CTS por Meses ({int(det.meses_computables or 0)}/12)", _f(det.monto_bruto), C_GREEN),
            (f"Días Computables netos: {int(det.dias_computables or 0)} d (Faltas: {int(det.faltas_injust or 0)})", None, C_MUTED),
        ]
        if _f(det.descuentos) > 0:
            der_rows.append(("(-) Retención Judicial / Otros", -_f(det.descuentos), C_RED))
    else:
        pct_b = _f(det.bonif_extra_pct or 9.0)
        der_rows = [
            (f"0406 Gratificación Legal ({int(det.meses_computables or 0)}/6 m)", _f(det.monto_bruto), C_GREEN),
            (f"0312 Bonif. Extraord. Ley 30334 ({pct_b:.2f}%)", _f(det.bonif_extra_monto), C_GREEN),
        ]
        if _f(det.descuentos) > 0:
            der_rows.append(("(-) Descuentos / Ret. Judicial / 5ta", -_f(det.descuentos), C_RED))

    cy = y_th - 4.4 * mm
    for lb, vl, col in der_rows:
        c.setFont("Helvetica-Bold" if vl is not None else "Helvetica-Oblique", 6.7)
        c.setFillColor(col if vl is None else C_TEXT)
        c.drawString(mid_x + 2.2 * mm, cy, _trunc(lb, 44))
        if vl is not None:
            c.setFillColor(col)
            c.drawRightString(x0 + w - 2.2 * mm, cy, _money(vl))
        c.setStrokeColor(C_BORDER_LT)
        c.setLineWidth(0.35)
        c.line(mid_x + 1.5 * mm, cy - 1.3 * mm, x0 + w - 1.5 * mm, cy - 1.3 * mm)
        cy -= 5.8 * mm

    if det.observaciones:
        c.setFont("Helvetica", 6.0)
        c.setFillColor(C_MUTED)
        c.drawString(mid_x + 2.2 * mm, y_body_bot + 11.2 * mm, _trunc(f"Obs: {det.observaciones}", 64))

    c.setStrokeColor(C_BORDER)
    c.setLineWidth(0.55)
    c.line(mid_x, y_body_bot + 9.2 * mm, mid_x, y_body_top)

    # Caja Base Legal (9.2mm)
    legal_h = 9.2 * mm
    c.setFillColor(colors.HexColor("#F8FAFC"))
    c.rect(x0, y_body_bot, w, legal_h, stroke=0, fill=1)
    c.setStrokeColor(C_BORDER_LT)
    c.line(x0, y_body_bot + legal_h, x0 + w, y_body_bot + legal_h)
    c.line(x0, y_body_bot, x0 + w, y_body_bot)
    c.setFont("Helvetica-Bold", 5.8)
    c.setFillColor(color_pri)
    c.drawString(x0 + 2.0 * mm, y_body_bot + legal_h - 3.1 * mm, f"BASE LEGAL: {ley}")
    c.setFont("Helvetica", 5.8)
    c.setFillColor(C_SLATE)
    if es_cts:
        c.drawString(x0 + 2.0 * mm, y_body_bot + 3.0 * mm, "Constancia emitida conforme al Art. 29° del D.S. N° 001-97-TR (plazo de entrega: 5 días hábiles posteriores al depósito). Importe inafecto a AFP/ONP/Renta 5ta.")
    else:
        c.drawString(x0 + 2.0 * mm, y_body_bot + 3.0 * mm, "Gratificación legal y Bonificación Extraordinaria inafectas a aportaciones y descuentos previsionales (AFP/ONP/EsSalud) conforme a la Ley N° 30334.")

    # Total + Monto en letras (13.4mm)
    tot_h = 8.2 * mm
    let_h = 5.2 * mm
    y_tot = y_body_bot - tot_h
    y_let = y_tot - let_h
    neto = _f(det.neto_pagar)

    c.setFillColor(color_lt)
    c.setStrokeColor(color_pri)
    c.setLineWidth(0.6)
    c.rect(x0, y_tot, w, tot_h, stroke=1, fill=1)
    c.setFont("Helvetica-Bold", 7.4)
    c.setFillColor(color_pri)
    c.drawString(x0 + 3.0 * mm, y_tot + 2.7 * mm, "TOTAL NETO DEPOSITADO CTS (S/)" if es_cts else "TOTAL NETO A PAGAR GRATIFICACIÓN + BONIF. EXTRAORD. (S/)")
    c.setFont("Helvetica-Bold", 10.2)
    c.setFillColor(C_NAVY)
    c.drawRightString(x0 + w - 3.0 * mm, y_tot + 2.3 * mm, f"S/ {_money(neto)}")

    c.setFillColor(colors.white)
    c.rect(x0, y_let, w, let_h, stroke=0, fill=1)
    c.setStrokeColor(C_BORDER_LT)
    c.line(x0, y_let, x0 + w, y_let)
    c.setFont("Helvetica-Bold", 6.5)
    c.setFillColor(C_SLATE)
    c.drawString(x0 + 2.2 * mm, y_let + 1.7 * mm, _trunc(monto_en_letras(neto), 115))

    # Firmas
    sig_y = y_bot + 9.2 * mm
    if em["firma_abs"]:
        _dibujar_imagen_proporcional(
            c, em["firma_abs"], x0 + 22 * mm, sig_y + 0.6 * mm,
            (w * 0.5) - 44 * mm, 14.2 * mm, centrar_x=True, fondo_blanco=False,
        )
    c.setStrokeColor(C_SLATE)
    c.setLineWidth(0.6)
    c.line(x0 + 16 * mm, sig_y, mid_x - 16 * mm, sig_y)
    c.line(mid_x + 16 * mm, sig_y, x0 + w - 16 * mm, sig_y)

    c.setFont("Helvetica-Bold", 6.4)
    c.setFillColor(C_TEXT)
    c.drawCentredString(x0 + w * 0.25, sig_y - 3.2 * mm, _trunc(em["firmante"] or em["cargo_f"] or em["razon"], 44))
    c.setFont("Helvetica", 5.9)
    c.setFillColor(C_MUTED)
    sub_e = f"{_trunc(em['cargo_f'], 24)} · RUC {em['ruc']}" if (em["firmante"] and em["cargo_f"]) else f"EMPLEADOR · RUC {em['ruc']}"
    c.drawCentredString(x0 + w * 0.25, sig_y - 6.2 * mm, sub_e)

    c.setFont("Helvetica-Bold", 6.4)
    c.setFillColor(C_TEXT)
    c.drawCentredString(x0 + w * 0.75, sig_y - 3.2 * mm, _trunc(det.apellidos_nombres or "TRABAJADOR", 44))
    c.setFont("Helvetica", 6.0)
    c.setFillColor(C_MUTED)
    c.drawCentredString(x0 + w * 0.75, sig_y - 6.2 * mm, f"RECIBÍ CONFORME · DNI {det.dni or '________'}   Fecha: ___/___/_____")
    c.restoreState()


def generar_pdf_beneficio_individual(det, periodo, cfg, duplicado=False):
    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    c.setTitle(f"{periodo.tipo} {det.apellidos_nombres} - {periodo.nombre}")
    dibujar_boleta_beneficio_slot(c, TOP_SLOT_Y_TOP, det, periodo, cfg, etiqueta_copia="ORIGINAL TRABAJADOR")
    if duplicado:
        _dibujar_linea_corte(c)
        dibujar_boleta_beneficio_slot(c, BOT_SLOT_Y_TOP, det, periodo, cfg, etiqueta_copia="CARGO EMPLEADOR")
    c.showPage()
    c.save()
    buf.seek(0)
    return buf


def generar_pdf_beneficio_masivo(filas, periodo, cfg, modo="2x1"):
    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    c.setTitle(f"{periodo.tipo} - {periodo.nombre}")
    if not filas:
        c.setFont("Helvetica-Bold", 12)
        c.drawCentredString(PAGE_W / 2.0, PAGE_H / 2.0, f"Sin registros en {periodo.nombre}.")
        c.showPage()
        c.save()
        buf.seek(0)
        return buf
    if modo == "duplicado":
        for idx, det in enumerate(filas, 1):
            dibujar_boleta_beneficio_slot(c, TOP_SLOT_Y_TOP, det, periodo, cfg, "ORIGINAL TRABAJADOR", idx)
            _dibujar_linea_corte(c)
            dibujar_boleta_beneficio_slot(c, BOT_SLOT_Y_TOP, det, periodo, cfg, "CARGO EMPLEADOR", idx)
            c.showPage()
    else:
        for i in range(0, len(filas), 2):
            dibujar_boleta_beneficio_slot(c, TOP_SLOT_Y_TOP, filas[i], periodo, cfg, "ORIGINAL TRABAJADOR", i + 1)
            if i + 1 < len(filas):
                _dibujar_linea_corte(c)
                dibujar_boleta_beneficio_slot(c, BOT_SLOT_Y_TOP, filas[i + 1], periodo, cfg, "ORIGINAL TRABAJADOR", i + 2)
            c.showPage()
    c.save()
    buf.seek(0)
    return buf


def generar_zip_beneficio_individuales(filas, periodo, cfg, duplicado=False):
    zbuf = BytesIO()
    pref = "CTS" if str(periodo.tipo or "").upper() == "CTS" else "Gratificacion"
    with zipfile.ZipFile(zbuf, "w", zipfile.ZIP_DEFLATED) as zf:
        for idx, det in enumerate(filas, 1):
            pb = generar_pdf_beneficio_individual(det, periodo, cfg, duplicado=duplicado)
            dni = _nombre_seguro(det.dni or f"ID{det.empleado_id}")
            nom = _nombre_seguro(det.apellidos_nombres)
            zf.writestr(f"{idx:03d}_{pref}_{periodo.anio}_S{periodo.semestre}_{dni}_{nom}.pdf", pb.getvalue())
    zbuf.seek(0)
    return zbuf


# =============================================================================
# 2. DOCUMENTOS LEGALES DE CESE (HOJA LIQUIDACIÓN, CERTIFICADO TRABAJO, CARTA CTS)
# =============================================================================
def _dibujar_membrete_a4(c, cfg, titulo_doc, subtitulo_doc):
    em = _emp_meta(cfg)
    mx = 15 * mm
    bw = PAGE_W - 2 * mx
    y_top = PAGE_H - 14 * mm
    hdr_h = 22 * mm
    y_hdr = y_top - hdr_h

    c.setFillColor(C_NAVY)
    c.rect(mx, y_hdr, bw, hdr_h, stroke=0, fill=1)

    lw = _dibujar_imagen_proporcional(
        c, em["logo_abs"], mx + 3 * mm, y_hdr + 2.5 * mm, 34 * mm, hdr_h - 5 * mm,
        centrar_x=False, fondo_blanco=True,
    )
    tx = mx + (lw + 6 * mm if lw > 0 else 4 * mm)
    ubic = " - ".join([p for p in [em["direccion"], em["ciudad"].upper()] if p])
    cont = " · ".join([p for p in [f"Tel: {em['tel']}" if em["tel"] else "", em["correo"]] if p])

    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 11.5)
    c.drawString(tx, y_top - 7.0 * mm, _trunc(em["razon_disp"], 46))
    c.setFont("Helvetica", 8.0)
    c.setFillColor(colors.HexColor("#CBD5E1"))
    c.drawString(tx, y_top - 12.2 * mm, _trunc(f"RUC: {em['ruc']}" + (f"  |  {ubic}" if ubic else ""), 68))
    if cont:
        c.drawString(tx, y_top - 16.8 * mm, _trunc(cont, 68))

    # Banda de título del documento
    y_tit = y_hdr - 12 * mm
    c.setFillColor(C_BG_NET)
    c.setStrokeColor(C_TEAL)
    c.setLineWidth(0.7)
    c.rect(mx, y_tit, bw, 10.5 * mm, stroke=1, fill=1)
    c.setFont("Helvetica-Bold", 11.0)
    c.setFillColor(C_NAVY)
    c.drawCentredString(PAGE_W / 2.0, y_tit + 4.8 * mm, titulo_doc)
    c.setFont("Helvetica", 7.8)
    c.setFillColor(C_TEAL)
    c.drawCentredString(PAGE_W / 2.0, y_tit + 1.5 * mm, subtitulo_doc)
    return mx, bw, y_tit - 5 * mm, em


def _dibujar_pagina_liquidacion(c, liq, cfg):
    mx, bw, y, em = _dibujar_membrete_a4(
        c, cfg,
        "HOJA DE LIQUIDACIÓN DE BENEFICIOS SOCIALES",
        f"Código: {liq.codigo}  ·  Plazo Legal de Pago: 48 horas (D.S. N° 001-97-TR / D.L. N° 713 / Ley N° 27735)",
    )

    # 1. Datos Generales del Colaborador y Relación Laboral
    c.setFont("Helvetica-Bold", 8.5)
    c.setFillColor(C_NAVY)
    c.drawString(mx, y, "I. DATOS DEL TRABAJADOR Y DE LA RELACIÓN LABORAL")
    y -= 3.5 * mm

    motivo_txt = MOTIVOS_CESE_LBL.get((liq.motivo_cese or "").upper(), liq.motivo_cese or "-")
    reg_p = AFP_LABELS_PDF.get((liq.regimen_pension or "ONP").upper(), liq.regimen_pension or "ONP")
    ts_txt = f"{int(liq.tiempo_servicio_anios or 0)} año(s), {int(liq.tiempo_servicio_meses or 0)} mes(es) y {int(liq.tiempo_servicio_dias or 0)} día(s)"
    filas_info = [
        ("Apellidos y Nombres", liq.apellidos_nombres or "-", "DNI", liq.dni or "-"),
        ("Área / Cargo", f"{liq.area or '-'} — {liq.cargo or '-'}", "Régimen Laboral", liq.regimen_laboral or "GENERAL"),
        ("Fecha de Ingreso", _fmt_fecha(liq.fecha_ingreso), "Fecha de Cese", _fmt_fecha(liq.fecha_cese)),
        ("Tiempo de Servicio", ts_txt, "Régimen Pensionario", f"{reg_p} ({liq.tipo_comision or 'MIXTA'})"),
        ("Motivo de Cese", motivo_txt, "Tipo de Contrato", liq.tipo_contrato or "PLAZO FIJO"),
        ("Sueldo Básico", f"S/ {_money(liq.sueldo_basico)}", "Asig. Fam. + Prom. Var.", f"S/ {_money(_f(liq.asig_familiar) + _f(liq.prom_variables_6m))}"),
    ]
    rh = 6.2 * mm
    c.setStrokeColor(C_BORDER_LT)
    c.setLineWidth(0.45)
    for k1, v1, k2, v2 in filas_info:
        y -= rh
        c.setFillColor(C_BG_HDR)
        c.rect(mx, y, 36 * mm, rh, stroke=1, fill=1)
        c.rect(mx + 104 * mm, y, 36 * mm, rh, stroke=1, fill=1)
        c.setFillColor(colors.white)
        c.rect(mx + 36 * mm, y, 68 * mm, rh, stroke=1, fill=1)
        c.rect(mx + 140 * mm, y, bw - 140 * mm, rh, stroke=1, fill=1)

        c.setFont("Helvetica-Bold", 7.2)
        c.setFillColor(C_SLATE)
        c.drawString(mx + 1.8 * mm, y + 2.0 * mm, k1)
        c.drawString(mx + 105.8 * mm, y + 2.0 * mm, k2)
        c.setFont("Helvetica", 7.4)
        c.setFillColor(C_TEXT)
        c.drawString(mx + 37.8 * mm, y + 2.0 * mm, _trunc(v1, 44))
        c.drawString(mx + 141.8 * mm, y + 2.0 * mm, _trunc(v2, 26))

    y -= 7 * mm
    # 2. Detalle de Conceptos Liquidados (Ingresos)
    c.setFont("Helvetica-Bold", 8.5)
    c.setFillColor(C_NAVY)
    c.drawString(mx, y, "II. LIQUIDACIÓN DE BENEFICIOS SOCIALES E INGRESOS AL CESE")
    y -= 3.2 * mm

    def _tabla_bloque(y_cur, hdr_bg, col_titles, rows_data, color_imp):
        hh = 6.0 * mm
        y_cur -= hh
        c.setFillColor(hdr_bg)
        c.rect(mx, y_cur, bw, hh, stroke=0, fill=1)
        c.setFillColor(colors.white)
        c.setFont("Helvetica-Bold", 7.3)
        c.drawString(mx + 2 * mm, y_cur + 2.0 * mm, col_titles[0])
        c.drawString(mx + 82 * mm, y_cur + 2.0 * mm, col_titles[1])
        c.drawRightString(mx + bw - 2.5 * mm, y_cur + 2.0 * mm, col_titles[2])

        r_h = 6.0 * mm
        c.setStrokeColor(C_BORDER_LT)
        c.setLineWidth(0.4)
        for idx_r, (conc, base_txt, imp) in enumerate(rows_data):
            y_cur -= r_h
            if idx_r % 2 == 1:
                c.setFillColor(colors.HexColor("#F8FAFC"))
                c.rect(mx, y_cur, bw, r_h, stroke=0, fill=1)
            c.rect(mx, y_cur, bw, r_h, stroke=1, fill=0)
            c.setFont("Helvetica-Bold", 7.3)
            c.setFillColor(C_TEXT)
            c.drawString(mx + 2 * mm, y_cur + 2.0 * mm, _trunc(conc, 52))
            c.setFont("Helvetica", 7.0)
            c.setFillColor(C_MUTED)
            c.drawString(mx + 82 * mm, y_cur + 2.0 * mm, _trunc(base_txt, 46))
            c.setFont("Helvetica-Bold", 7.6)
            c.setFillColor(color_imp)
            c.drawRightString(mx + bw - 2.5 * mm, y_cur + 2.0 * mm, f"S/ {_money(imp)}")
        return y_cur

    ing_rows = []
    if _f(liq.vac_vencidas_monto) > 0:
        ing_rows.append(("Vacaciones Vencidas No Gozadas (D.L. 713)", f"{int(liq.vac_vencidas_dias or 0)} día(s) pendientes", _f(liq.vac_vencidas_monto)))
    if _f(liq.vac_truncas_monto) > 0:
        ing_rows.append(("Vacaciones Truncas (D.L. 713)", f"{int(liq.vac_truncas_meses or 0)} mes(es) y {int(liq.vac_truncas_dias or 0)} día(s) · Rem. S/ {_money(liq.rem_computable)}", _f(liq.vac_truncas_monto)))
    if _f(liq.grati_trunca_monto) > 0:
        ing_rows.append(("Gratificación Trunca (Ley N° 27735)", f"{int(liq.grati_trunca_meses or 0)} mes(es) calendario completos del semestre", _f(liq.grati_trunca_monto)))
    if _f(liq.grati_bonif_extra_monto) > 0:
        ing_rows.append(("Bonificación Extraordinaria 9% (Ley N° 30334)", "Inafecta a AFP/ONP/EsSalud sobre Grati Trunca", _f(liq.grati_bonif_extra_monto)))
    if _f(liq.cts_trunca_monto) > 0:
        ing_rows.append(("CTS Trunca (D.S. N° 001-97-TR)", f"{int(liq.cts_trunca_meses or 0)} m / {int(liq.cts_trunca_dias or 0)} d (incl. 1/6 Grati S/ {_money(liq.cts_trunca_sexto_grati)})", _f(liq.cts_trunca_monto)))
    if _f(liq.rem_pendiente_monto) > 0:
        ing_rows.append(("Remuneración Días Pendientes de Pago", f"{int(liq.rem_pendiente_dias or 0)} día(s) del último ciclo", _f(liq.rem_pendiente_monto)))
    if _f(liq.movilidad_pendiente) > 0:
        ing_rows.append(("Pasajes y Viáticos Pendientes (No Remunerativo)", "Condición de trabajo", _f(liq.movilidad_pendiente)))
    if _f(liq.indemnizacion_despido) > 0:
        ing_rows.append(("Indemnización por Despido Arbitrario (D.S. 003-97-TR)", "Art. 38° / Art. 76° TUO D.L. 728", _f(liq.indemnizacion_despido)))
    if _f(liq.otros_ingresos) > 0:
        ing_rows.append(("Otros Ingresos / Bonificaciones al Cese", "Concepto adicional autorizado", _f(liq.otros_ingresos)))
    if not ing_rows:
        ing_rows.append(("Sin beneficios devengados", "—", 0.0))

    y = _tabla_bloque(y, C_TEAL, ("CONCEPTO DE BENEFICIO / INGRESO", "BASE / DETALLE DEL CÁLCULO", "IMPORTE S/"), ing_rows, C_GREEN)

    y -= 6 * mm
    c.setFont("Helvetica-Bold", 8.5)
    c.setFillColor(C_NAVY)
    c.drawString(mx, y, "III. DESCUENTOS DE LEY Y DEDUCCIONES AL CESE")
    y -= 3.2 * mm

    desc_rows = []
    if _f(liq.vac_afp_onp_desc) > 0:
        desc_rows.append((f"Aporte Previsional ({reg_p}) sobre Vacaciones / Rem. Afecta", "Retención obligatoria de ley", _f(liq.vac_afp_onp_desc)))
    if _f(liq.desc_equipos_moviles) > 0:
        desc_rows.append(("Descuento Saldo Pendiente Equipos Móviles", liq.desc_equipos_detalle or "Cuotas pendientes de incidencias", _f(liq.desc_equipos_moviles)))
    if _f(liq.desc_adelantos) > 0:
        desc_rows.append(("Adelantos / Préstamos Pendientes", "Compensación autorizada al cese", _f(liq.desc_adelantos)))
    if _f(liq.desc_retencion_judicial) > 0:
        desc_rows.append(("Retención Judicial por Alimentos", "Mandato judicial vigente", _f(liq.desc_retencion_judicial)))
    if _f(liq.otros_descuentos) > 0:
        desc_rows.append(("Otros Descuentos Autorizados", "Deducción final", _f(liq.otros_descuentos)))
    if not desc_rows:
        desc_rows.append(("Sin descuentos aplicados", "—", 0.0))

    y = _tabla_bloque(y, C_SLATE, ("CONCEPTO DE DESCUENTO / RETENCIÓN", "DETALLE / SUSTENTO", "IMPORTE S/"), desc_rows, C_RED)

    # Resumen Totales + Neto en letras
    y -= 11 * mm
    bw3 = bw / 3.0
    for idx_t, (lb, vl, bg, fg) in enumerate([
        ("TOTAL INGRESOS / BENEFICIOS", f"S/ {_money(liq.total_ingresos)}", C_BG_HDR, C_GREEN),
        ("TOTAL DESCUENTOS", f"S/ {_money(liq.total_descuentos)}", C_BG_HDR, C_RED),
        ("NETO TOTAL A PAGAR LIQUIDACIÓN", f"S/ {_money(liq.neto_liquidacion)}", C_BG_NET, C_NAVY),
    ]):
        bx = mx + idx_t * bw3
        c.setFillColor(bg)
        c.setStrokeColor(C_TEAL if idx_t == 2 else C_BORDER)
        c.setLineWidth(0.9 if idx_t == 2 else 0.5)
        c.rect(bx, y, bw3, 9.5 * mm, stroke=1, fill=1)
        c.setFont("Helvetica-Bold", 6.3)
        c.setFillColor(C_MUTED if idx_t < 2 else C_TEAL)
        c.drawString(bx + 2.5 * mm, y + 6.4 * mm, lb)
        c.setFont("Helvetica-Bold", 10.5 if idx_t == 2 else 9.2)
        c.setFillColor(fg)
        c.drawRightString(bx + bw3 - 2.5 * mm, y + 1.8 * mm, vl)

    y -= 6.5 * mm
    c.setFont("Helvetica-Bold", 7.6)
    c.setFillColor(C_SLATE)
    c.drawString(mx, y, _trunc(monto_en_letras(liq.neto_liquidacion), 108))

    if _f(liq.essalud_empleador) > 0:
        y -= 4.8 * mm
        c.setFont("Helvetica", 7.2)
        c.setFillColor(C_MUTED)
        c.drawString(mx, y, f"Aporte Empleador EsSalud 9% (no descontable al trabajador): S/ {_money(liq.essalud_empleador)}")

    if liq.observaciones:
        y -= 4.8 * mm
        c.setFont("Helvetica", 7.2)
        c.setFillColor(C_SLATE)
        c.drawString(mx, y, _trunc(f"Observaciones: {liq.observaciones}", 115))

    # Declaración de conformidad y firmas al pie
    y_dec = max(56 * mm, y - 14 * mm)
    c.setFont("Helvetica", 7.6)
    c.setFillColor(C_TEXT)
    c.drawString(mx, y_dec, f"En {em['ciudad']}, a los {_fecha_larga_es(liq.fecha_pago or liq.fecha_cese)}, declaro recibir a mi entera satisfacción el importe líquido")
    c.drawString(mx, y_dec - 4.2 * mm, f"de S/ {_money(liq.neto_liquidacion)} por concepto de Liquidación de Beneficios Sociales, no teniendo reclamo alguno que formular.")

    sig_y = 26 * mm
    mid_x = PAGE_W / 2.0
    if em["firma_abs"]:
        _dibujar_imagen_proporcional(
            c, em["firma_abs"], mx + 12 * mm, sig_y + 1.0 * mm, 64 * mm, 18 * mm,
            centrar_x=True, fondo_blanco=False,
        )
    c.setStrokeColor(C_SLATE)
    c.setLineWidth(0.7)
    c.line(mx + 10 * mm, sig_y, mid_x - 10 * mm, sig_y)
    c.line(mid_x + 10 * mm, sig_y, mx + bw - 26 * mm, sig_y)
    # Recuadro huella digital derecha
    c.setStrokeColor(C_BORDER)
    c.rect(mx + bw - 21 * mm, sig_y - 4 * mm, 19 * mm, 23 * mm, stroke=1, fill=0)
    c.setFont("Helvetica", 6.0)
    c.setFillColor(C_MUTED)
    c.drawCentredString(mx + bw - 11.5 * mm, sig_y - 7.5 * mm, "HUELLA DIGITAL")

    c.setFont("Helvetica-Bold", 7.5)
    c.setFillColor(C_TEXT)
    c.drawCentredString(mx + (bw * 0.25), sig_y - 4.0 * mm, _trunc(em["firmante"] or em["cargo_f"] or em["razon"], 42))
    c.setFont("Helvetica", 6.8)
    c.setFillColor(C_MUTED)
    c.drawCentredString(mx + (bw * 0.25), sig_y - 7.8 * mm, f"{em['cargo_f'] or 'EMPLEADOR'} · RUC {em['ruc']}")

    cx_tr = (mid_x + 10 * mm + mx + bw - 26 * mm) / 2.0
    c.setFont("Helvetica-Bold", 7.5)
    c.setFillColor(C_TEXT)
    c.drawCentredString(cx_tr, sig_y - 4.0 * mm, _trunc(liq.apellidos_nombres or "TRABAJADOR", 36))
    c.setFont("Helvetica", 6.8)
    c.setFillColor(C_MUTED)
    c.drawCentredString(cx_tr, sig_y - 7.8 * mm, f"RECIBÍ CONFORME · DNI {liq.dni or '________'}")


def _dibujar_pagina_certificado_trabajo(c, liq, cfg):
    mx, bw, y, em = _dibujar_membrete_a4(
        c, cfg,
        "CERTIFICADO DE TRABAJO",
        "Emitido conforme a la Tercera Disposición Complementaria del D.S. N° 001-96-TR",
    )
    y -= 10 * mm
    c.setFont("Helvetica-Bold", 10.5)
    c.setFillColor(C_NAVY)
    c.drawString(mx, y, "A QUIEN CORRESPONDA:")

    y -= 12 * mm
    c.setFont("Helvetica", 10.2)
    c.setFillColor(C_TEXT)
    lineas_p1 = [
        f"Por medio del presente documento, la empresa {em['razon']}, identificada con RUC N° {em['ruc']},",
        f"con domicilio fiscal en {em['direccion'] or em['ciudad']}, deja constancia que el/la Sr./Sra.:",
    ]
    for ln in lineas_p1:
        c.drawString(mx, y, ln)
        y -= 6.0 * mm

    y -= 4 * mm
    c.setFillColor(C_BG_HDR)
    c.setStrokeColor(C_TEAL)
    c.setLineWidth(0.7)
    c.rect(mx, y - 13 * mm, bw, 15 * mm, stroke=1, fill=1)
    c.setFont("Helvetica-Bold", 12.0)
    c.setFillColor(C_NAVY)
    c.drawCentredString(PAGE_W / 2.0, y - 4.5 * mm, str(liq.apellidos_nombres or "").upper())
    c.setFont("Helvetica-Bold", 9.5)
    c.setFillColor(C_TEAL)
    c.drawCentredString(PAGE_W / 2.0, y - 10.0 * mm, f"DNI N° {liq.dni or '—'}")

    y -= 23 * mm
    c.setFont("Helvetica", 10.2)
    c.setFillColor(C_TEXT)
    parrafos = [
        f"Ha laborado en nuestra institución desempeñando el cargo de {str(liq.cargo or 'COLABORADOR').upper()}",
        f"en el área de {str(liq.area or 'OPERACIONES').upper()}, durante el periodo comprendido desde el",
        f"{_fecha_larga_es(liq.fecha_ingreso)} hasta el {_fecha_larga_es(liq.fecha_cese)}.",
        "",
        "Durante el tiempo de prestación de servicios, demostró responsabilidad, puntualidad,",
        "honradez y adecuado desempeño en las funciones encomendadas por la empresa.",
        "",
        "Se expide el presente certificado a solicitud del interesado para los fines que estime",
        "convenientes.",
    ]
    for ln in parrafos:
        if ln:
            c.drawString(mx, y, ln)
        y -= 6.4 * mm

    y -= 10 * mm
    c.setFont("Helvetica-Bold", 9.8)
    c.drawRightString(mx + bw, y, f"{em['ciudad']}, {_fecha_larga_es(liq.fecha_cese)}")

    # Firma empleador centrada
    sig_y = 62 * mm
    if em["firma_abs"]:
        _dibujar_imagen_proporcional(
            c, em["firma_abs"], PAGE_W / 2.0 - 38 * mm, sig_y + 1.5 * mm, 76 * mm, 24 * mm,
            centrar_x=True, fondo_blanco=False,
        )
    c.setStrokeColor(C_SLATE)
    c.setLineWidth(0.8)
    c.line(PAGE_W / 2.0 - 42 * mm, sig_y, PAGE_W / 2.0 + 42 * mm, sig_y)
    c.setFont("Helvetica-Bold", 9.2)
    c.setFillColor(C_NAVY)
    c.drawCentredString(PAGE_W / 2.0, sig_y - 5.0 * mm, em["firmante"] or em["cargo_f"] or em["razon"])
    c.setFont("Helvetica", 8.5)
    c.setFillColor(C_SLATE)
    if em["firmante"] and em["cargo_f"]:
        c.drawCentredString(PAGE_W / 2.0, sig_y - 9.5 * mm, em["cargo_f"])
    c.drawCentredString(PAGE_W / 2.0, sig_y - 14.0 * mm, f"{em['razon']} · RUC {em['ruc']}")


def _dibujar_pagina_carta_cts(c, liq, cfg):
    mx, bw, y, em = _dibujar_membrete_a4(
        c, cfg,
        "CARTA DE LIBERACIÓN DE COMPENSACIÓN POR TIEMPO DE SERVICIOS (CTS)",
        "Art. 45° del TUO de la Ley de CTS — D.S. N° 001-97-TR",
    )
    y -= 6 * mm
    c.setFont("Helvetica", 9.8)
    c.setFillColor(C_TEXT)
    c.drawRightString(mx + bw, y, f"{em['ciudad']}, {_fecha_larga_es(liq.fecha_cese)}")

    y -= 12 * mm
    banco_cts = str(liq.banco_cts or "ENTIDAD FINANCIERA DEPOSITARIA DE CTS").upper()
    c.setFont("Helvetica-Bold", 10.0)
    c.drawString(mx, y, "Señores:")
    y -= 5.8 * mm
    c.setFillColor(C_NAVY)
    c.drawString(mx, y, banco_cts)
    y -= 5.5 * mm
    c.setFont("Helvetica", 9.5)
    c.setFillColor(C_TEXT)
    c.drawString(mx, y, "Presente.-")

    y -= 10 * mm
    c.setFont("Helvetica-Bold", 9.8)
    c.drawString(mx, y, "ASUNTO: COMUNICACIÓN DE CESE PARA LIBERACIÓN DEL 100% DE DEPÓSITOS CTS")

    y -= 12 * mm
    c.setFont("Helvetica", 10.0)
    c.setFillColor(C_TEXT)
    cuerpo = [
        "De nuestra consideración:",
        "",
        f"Por medio de la presente, comunicamos a ustedes que el/la Sr./Sra. {str(liq.apellidos_nombres or '').upper()},",
        f"identificado(a) con DNI N° {liq.dni or '—'}, ha dejado de prestar servicios en nuestra representada",
        f"{em['razon']} (RUC N° {em['ruc']}) a partir del {_fecha_larga_es(liq.fecha_cese)},",
        f"habiendo laborado desde el {_fecha_larga_es(liq.fecha_ingreso)} en el cargo de {str(liq.cargo or 'COLABORADOR').upper()}.",
        "",
        "En tal sentido, y de conformidad con lo dispuesto en el artículo 45° del Texto Único Ordenado",
        "de la Ley de Compensación por Tiempo de Servicios (D.S. N° 001-97-TR), solicitamos a su entidad",
        "se sirva disponer la LIBERACIÓN Y ENTREGA TOTAL de los fondos depositados en la cuenta CTS",
        "que mantiene nuestro ex-colaborador en vuestra institución financiera, incluidos los intereses",
        "generados a la fecha.",
        "",
        "Agradeciendo de antemano la atención que le brinden a la presente, quedamos de ustedes.",
        "",
        "Atentamente,",
    ]
    for ln in cuerpo:
        if ln:
            c.drawString(mx, y, ln)
        y -= 6.0 * mm

    sig_y = 52 * mm
    if em["firma_abs"]:
        _dibujar_imagen_proporcional(
            c, em["firma_abs"], PAGE_W / 2.0 - 38 * mm, sig_y + 1.5 * mm, 76 * mm, 24 * mm,
            centrar_x=True, fondo_blanco=False,
        )
    c.setStrokeColor(C_SLATE)
    c.setLineWidth(0.8)
    c.line(PAGE_W / 2.0 - 42 * mm, sig_y, PAGE_W / 2.0 + 42 * mm, sig_y)
    c.setFont("Helvetica-Bold", 9.2)
    c.setFillColor(C_NAVY)
    c.drawCentredString(PAGE_W / 2.0, sig_y - 5.0 * mm, em["firmante"] or em["cargo_f"] or em["razon"])
    c.setFont("Helvetica", 8.5)
    c.setFillColor(C_SLATE)
    if em["firmante"] and em["cargo_f"]:
        c.drawCentredString(PAGE_W / 2.0, sig_y - 9.5 * mm, em["cargo_f"])
    c.drawCentredString(PAGE_W / 2.0, sig_y - 14.0 * mm, f"{em['razon']} · RUC {em['ruc']}")


def generar_pdf_documento_cese(liq, cfg, tipo_doc="paquete"):
    """
    tipo_doc:
      - 'liquidacion': Hoja de Liquidación de Beneficios Sociales (1 pág A4)
      - 'certificado': Certificado de Trabajo (1 pág A4)
      - 'carta_cts':   Carta de Liberación de CTS al Banco (1 pág A4)
      - 'paquete':     Los 3 documentos legales juntos en 1 solo PDF (3 págs A4)
    """
    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    c.setTitle(f"Cese {liq.codigo} - {liq.apellidos_nombres}")

    if tipo_doc in ("liquidacion", "paquete"):
        _dibujar_pagina_liquidacion(c, liq, cfg)
        c.showPage()
    if tipo_doc in ("certificado", "paquete"):
        _dibujar_pagina_certificado_trabajo(c, liq, cfg)
        c.showPage()
    if tipo_doc in ("carta_cts", "paquete"):
        _dibujar_pagina_carta_cts(c, liq, cfg)
        c.showPage()

    c.save()
    buf.seek(0)
    return buf
