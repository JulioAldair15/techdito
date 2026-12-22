# -*- coding: utf-8 -*-
"""
GENERADOR OFICIAL DE ACTAS Y FICHAS TÉCNICAS PDF — CONSORCIO ECMAN - RADIAN
===========================================================================
Genera los 10 formatos oficiales corporativos en A4 (ReportLab Platypus)
prellenados con datos reales del módulo de Gestión de Equipos Móviles:

  1. acta_entrega_celular   - Acta de Entrega de Celular Corporativo + Cuadro Oficial
  2. acta_entrega_cargador  - Acta de Entrega de Cargador Portátil (1 o múltiples series)
  3. acta_devolucion        - Acta de Devolución de Equipos Informáticos
  4. acta_cambio            - Acta de Cambio de Equipos Informáticos
  5. declaracion_jurada     - Declaración Jurada + Anexo I (Flujograma) + Anexo II (POL-TI-001)
  6. declaracion_incidente  - Declaración de Incidente – Equipo Celular
  7. ficha_soporte          - Ficha Técnica – Entrega y Devolución a Soporte Técnico (+ fotos)
  8. ficha_perdida_robo     - Ficha Técnica – Reporte de Pérdida o Robo (Bloqueo IMEI/Línea)
  9. ficha_vacaciones       - Ficha Técnica – Entrega y Devolución Temporal por Vacaciones
 10. ficha_intervencion     - Ficha Técnica – Reporte de Intervención No Autorizada
"""

import io
import os
from datetime import date, datetime
from xml.sax.saxutils import escape as _xml_esc

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    Flowable,
    Image,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

RAZON_SOCIAL = "CONSORCIO ECMAN - RADIAN"
RUC_EMPRESA = "206113117190"
DIRECCION_EMPRESA = "JR NICARAGUA N°208"
CIUDAD_EMPRESA = "Trujillo"

AZUL_CORP = colors.HexColor("#0F4C81")
AZUL_CLARO = colors.HexColor("#E8F1F8")
GRIS_BORDE = colors.HexColor("#475569")
GRIS_SUAVE = colors.HexColor("#F1F5F9")
GRIS_TXT = colors.HexColor("#475569")
NEGRO = colors.HexColor("#0F172A")

MESES_ES = [
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
]


def _esc(val, default=""):
    if val is None:
        return _xml_esc(default)
    s = str(val).strip()
    return _xml_esc(s if s else default)


def _fmt_fecha(val, default="____ / ____ / ______"):
    if not val:
        return default
    if isinstance(val, (datetime, date)):
        return val.strftime("%d/%m/%Y")
    s = str(val).strip()
    if len(s) >= 10 and s[4] == "-" and s[7] == "-":
        return f"{s[8:10]}/{s[5:7]}/{s[0:4]}"
    return s


def _fmt_fecha_larga(val=None):
    d = val
    if isinstance(val, str) and len(val) >= 10 and val[4] == "-":
        try:
            d = datetime.strptime(val[:10], "%Y-%m-%d").date()
        except Exception:
            d = None
    if not isinstance(d, (datetime, date)):
        d = date.today()
    return f"{d.day} de {MESES_ES[d.month - 1]} de {d.year}"


def _fmt_monto(val):
    if val is None or val == "":
        return "PENDIENTE"
    try:
        n = float(val)
        return f"S/ {n:,.2f}"
    except Exception:
        return str(val)


def _chk(marcado, etiqueta):
    """Casilla limpia compatible con fuentes estándar de ReportLab."""
    box = "<b>[X]</b>" if marcado else "[ ]"
    return f"{box} {_esc(etiqueta)}"


def _estilos():
    base = getSampleStyleSheet()
    return {
        "titulo_ficha": ParagraphStyle(
            "TituloFicha", parent=base["Normal"], fontName="Helvetica-Bold",
            fontSize=10.5, leading=13, textColor=NEGRO, spaceAfter=2,
        ),
        "sub_ficha": ParagraphStyle(
            "SubFicha", parent=base["Normal"], fontName="Helvetica",
            fontSize=8.5, leading=11, textColor=GRIS_TXT, spaceAfter=2,
        ),
        "titulo_acta": ParagraphStyle(
            "TituloActa", parent=base["Normal"], fontName="Helvetica-Bold",
            fontSize=12, leading=15, textColor=NEGRO, alignment=TA_CENTER, spaceAfter=10,
        ),
        "titulo_corp": ParagraphStyle(
            "TituloCorp", parent=base["Normal"], fontName="Helvetica-Bold",
            fontSize=11, leading=14, textColor=AZUL_CORP, alignment=TA_CENTER, spaceAfter=3,
        ),
        "sec": ParagraphStyle(
            "Seccion", parent=base["Normal"], fontName="Helvetica-Bold",
            fontSize=9, leading=12, textColor=NEGRO, spaceBefore=8, spaceAfter=4,
        ),
        "sec_azul": ParagraphStyle(
            "SeccionAzul", parent=base["Normal"], fontName="Helvetica-Bold",
            fontSize=9.5, leading=13, textColor=AZUL_CORP, spaceBefore=9, spaceAfter=4,
        ),
        "p": ParagraphStyle(
            "Parrafo", parent=base["Normal"], fontName="Helvetica",
            fontSize=8.8, leading=12.5, textColor=NEGRO, alignment=TA_JUSTIFY, spaceAfter=5,
        ),
        "p_left": ParagraphStyle(
            "ParrafoLeft", parent=base["Normal"], fontName="Helvetica",
            fontSize=8.6, leading=12, textColor=NEGRO, alignment=TA_LEFT, spaceAfter=3,
        ),
        "cell": ParagraphStyle(
            "Celda", parent=base["Normal"], fontName="Helvetica",
            fontSize=8.2, leading=10.5, textColor=NEGRO,
        ),
        "cell_b": ParagraphStyle(
            "CeldaBold", parent=base["Normal"], fontName="Helvetica-Bold",
            fontSize=8.2, leading=10.5, textColor=NEGRO,
        ),
        "cell_c": ParagraphStyle(
            "CeldaCenter", parent=base["Normal"], fontName="Helvetica",
            fontSize=8.2, leading=10.5, textColor=NEGRO, alignment=TA_CENTER,
        ),
        "cell_cb": ParagraphStyle(
            "CeldaCenterBold", parent=base["Normal"], fontName="Helvetica-Bold",
            fontSize=8.2, leading=10.5, textColor=NEGRO, alignment=TA_CENTER,
        ),
        "cell_w": ParagraphStyle(
            "CeldaWhite", parent=base["Normal"], fontName="Helvetica-Bold",
            fontSize=8.2, leading=10.5, textColor=colors.white, alignment=TA_CENTER,
        ),
        "nota": ParagraphStyle(
            "Nota", parent=base["Normal"], fontName="Helvetica-Oblique",
            fontSize=7.6, leading=10, textColor=GRIS_TXT, spaceBefore=3, spaceAfter=4,
        ),
        "pie": ParagraphStyle(
            "Pie", parent=base["Normal"], fontName="Helvetica",
            fontSize=7.5, leading=10, textColor=GRIS_TXT, alignment=TA_RIGHT,
        ),
    }


def _empresa_dinamica(logo_fallback=None):
    """Obtiene los datos vigentes de la empresa configurados en TechDito (multi-empresa)."""
    emp = {
        "razon_social": RAZON_SOCIAL,
        "ruc": RUC_EMPRESA,
        "direccion": DIRECCION_EMPRESA,
        "ciudad": CIUDAD_EMPRESA,
        "logo_path": logo_fallback,
    }
    try:
        from flask import current_app
        fn = current_app.extensions.get("planilla_obtener_empresa")
        if callable(fn):
            cfg = fn() or {}
            if str(cfg.get("razon_social") or "").strip():
                emp["razon_social"] = str(cfg["razon_social"]).strip().upper()
            if str(cfg.get("ruc") or "").strip():
                emp["ruc"] = str(cfg["ruc"]).strip()
            if str(cfg.get("direccion_fiscal") or "").strip():
                emp["direccion"] = str(cfg["direccion_fiscal"]).strip().upper()
            if str(cfg.get("ciudad") or "").strip():
                emp["ciudad"] = str(cfg["ciudad"]).strip()
            if cfg.get("_logo_abs") and os.path.isfile(cfg["_logo_abs"]):
                emp["logo_path"] = cfg["_logo_abs"]
    except Exception:
        pass
    return emp


def _logo_img(logo_path, max_w=24 * mm, max_h=16 * mm):
    emp = _empresa_dinamica(logo_path)
    lp = emp["logo_path"]
    if lp and os.path.isfile(lp):
        try:
            img = Image(lp)
            iw, ih = img.imageWidth, img.imageHeight
            if iw and ih:
                scale = min(max_w / iw, max_h / ih)
                img.drawWidth = iw * scale
                img.drawHeight = ih * scale
                return img
        except Exception:
            pass
    return Paragraph(f"<b>{_esc(emp['razon_social'])}</b>", _estilos()["cell_cb"])


def _cabecera_ficha(titulo, subtitulo, fecha_str, logo_path, st):
    izq = [
        Paragraph(_esc(titulo), st["titulo_ficha"]),
        Paragraph(_esc(subtitulo), st["sub_ficha"]),
        Paragraph(f"<b>Fecha:</b> {_esc(fecha_str)}", st["sub_ficha"]),
    ]
    der = _logo_img(logo_path, max_w=30 * mm, max_h=17 * mm)
    t = Table([[izq, der]], colWidths=[142 * mm, 36 * mm])
    t.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ALIGN", (1, 0), (1, 0), "RIGHT"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    return t


def _cabecera_acta_tabla(titulo_acta, etiqueta_fecha, fecha_str, logo_path, st):
    """Encabezado formal con recuadro (Actas de Entrega / Devolución / Cambio)."""
    emp = _empresa_dinamica(logo_path)
    logo = _logo_img(emp["logo_path"], max_w=36 * mm, max_h=18 * mm)
    data = [
        [logo, "", Paragraph(f"<b>{_esc(titulo_acta)}</b>", st["cell_cb"]), ""],
        [Paragraph("<b>Razón Social :</b>", st["cell_cb"]), Paragraph(_esc(emp["razon_social"]), st["cell_c"]), "", ""],
        [Paragraph("<b>RUC :</b>", st["cell_cb"]), Paragraph(_esc(emp["ruc"]), st["cell_c"]), "", ""],
        [
            Paragraph("<b>Dirección:</b>", st["cell_cb"]),
            Paragraph(_esc(emp["direccion"]), st["cell_c"]),
            Paragraph(f"<b>{_esc(etiqueta_fecha)}:</b>", st["cell_cb"]),
            Paragraph(_esc(fecha_str), st["cell_c"]),
        ],
    ]
    t = Table(data, colWidths=[30 * mm, 46 * mm, 52 * mm, 50 * mm])
    t.setStyle(TableStyle([
        ("BOX", (0, 0), (-1, -1), 0.9, NEGRO),
        ("INNERGRID", (0, 0), (-1, -1), 0.5, GRIS_BORDE),
        ("SPAN", (0, 0), (1, 0)),
        ("SPAN", (2, 0), (3, 2)),
        ("ALIGN", (0, 0), (1, 0), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    return t


def _tabla_grid(rows, col_widths, header_bg=None, zebra=False):
    t = Table(rows, colWidths=col_widths, repeatRows=1 if header_bg else 0)
    cmds = [
        ("BOX", (0, 0), (-1, -1), 0.7, GRIS_BORDE),
        ("INNERGRID", (0, 0), (-1, -1), 0.45, GRIS_BORDE),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
    ]
    if header_bg:
        cmds.append(("BACKGROUND", (0, 0), (-1, 0), header_bg))
    if zebra:
        for i in range(1, len(rows)):
            if i % 2 == 0:
                cmds.append(("BACKGROUND", (0, i), (-1, i), GRIS_SUAVE))
    t.setStyle(TableStyle(cmds))
    return t


def _bloque_firmas_3(titulos, nombres, st, con_fecha=False):
    """Bloque de 3 columnas de firmas de responsabilidad."""
    header = [Paragraph(f"<b>{_esc(t)}</b>", st["cell_cb"]) for t in titulos]
    cuerpos = []
    for n in nombres:
        extra_f = "<br/><br/>Fecha: ____ / ____ / ______" if con_fecha else ""
        html = (
            f"<b>Nombres:</b> {_esc(n, '________________________')}"
            f"{extra_f}<br/><br/><br/><br/>"
            "__________________________<br/><b>Firma</b>"
        )
        cuerpos.append(Paragraph(html, st["cell"]))
    t = Table([header, cuerpos], colWidths=[59.3 * mm, 59.3 * mm, 59.4 * mm])
    t.setStyle(TableStyle([
        ("BOX", (0, 0), (-1, -1), 0.7, GRIS_BORDE),
        ("INNERGRID", (0, 0), (-1, -1), 0.5, GRIS_BORDE),
        ("BACKGROUND", (0, 0), (-1, 0), GRIS_SUAVE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
    ]))
    return KeepTogether([t])


def _caja_texto(texto, st, min_h=18 * mm):
    t = Table([[Paragraph(_esc(texto, " "), st["cell"])]], colWidths=[178 * mm], rowHeights=[None])
    t.setStyle(TableStyle([
        ("BOX", (0, 0), (-1, -1), 0.6, GRIS_BORDE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), max(6, int(min_h / 2))),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
    ]))
    return t


def _build_pdf(story_builder):
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=14 * mm,
        bottomMargin=14 * mm,
        title="Documento Oficial - Consorcio ECMAN RADIAN",
    )
    story = story_builder()
    doc.build(story)
    buf.seek(0)
    return buf.getvalue()


# =============================================================================
# 1. ACTA DE ENTREGA DE CELULAR CORPORATIVO (Carta Compromiso + Cuadro Oficial)
# =============================================================================

def generar_acta_entrega_celular(datos, logo_path=None):
    st = _estilos()

    def build():
        s = []
        fecha_larga = _fmt_fecha_larga(datos.get("fecha_entrega"))
        fecha_corta = _fmt_fecha(datos.get("fecha_entrega"))
        colab = datos.get("colaborador") or "________________________"
        dni = datos.get("dni") or "-"
        cargo = datos.get("cargo") or "-"
        area = datos.get("area") or "-"
        marca_modelo = datos.get("marca_modelo") or "-"
        serie = datos.get("numero_serie") or "-"
        imei = datos.get("imei") or "-"
        accesorios = datos.get("accesorios_texto") or "ADAPTADOR DE ENERGÍA, CABLE USB-C Y CASE."
        estado_eq = datos.get("condicion") or "USADO"
        linea = datos.get("linea_numero") or "-"
        operador = datos.get("operador") or "ENTEL"
        carg_marca = datos.get("cargador_marca") or ""
        carg_serie = datos.get("cargador_serie") or ""
        cod_acta = datos.get("codigo_acta") or ""

        # --- Página 1: Carta de Compromiso ---
        s.append(Paragraph("ACTA DE ENTREGA DE CELULAR CORPORATIVO", st["titulo_acta"]))
        if cod_acta:
            s.append(Paragraph(f"Código de Acta: <b>{_esc(cod_acta)}</b>", st["pie"]))
            s.append(Spacer(1, 3 * mm))
        s.append(Paragraph(
            f"El día de hoy <b>{_esc(fecha_larga)}</b>, se procede a la entrega de un celular corporativo "
            "al trabajador que se detalla a continuación, bajo las siguientes condiciones y compromisos.",
            st["p"],
        ))
        s.append(Paragraph("DATOS DEL TRABAJADOR", st["sec"]))
        s.append(Paragraph(
            f"<b>Nombre del Trabajador:</b> {_esc(colab)}<br/>"
            f"<b>DNI:</b> {_esc(dni)}<br/>"
            f"<b>Cargo:</b> {_esc(cargo)}<br/>"
            f"<b>Área:</b> {_esc(area)}",
            st["p_left"],
        ))
        s.append(Paragraph("DETALLES DEL EQUIPO ENTREGADO", st["sec"]))
        s.append(Paragraph(
            f"<b>Modelo del Celular:</b> {_esc(marca_modelo)}<br/>"
            f"<b>Número de Serie:</b> {_esc(serie)}<br/>"
            f"<b>IMEI 1 y/o 2:</b> {_esc(imei)}<br/>"
            f"<b>Accesorios Incluidos:</b> {_esc(accesorios)}<br/>"
            f"<b>Estado del Equipo:</b> {_esc(estado_eq)}<br/>"
            f"<b>Línea móvil:</b> {_esc(linea)}",
            st["p_left"],
        ))
        s.append(Paragraph("COMPROMISO DEL TRABAJADOR", st["sec"]))
        s.append(Paragraph(f"El trabajador <b>{_esc(colab)}</b>, se compromete a lo siguiente:", st["p"]))
        compromisos = [
            "1. Hacer uso del celular corporativo exclusivamente para actividades laborales relacionadas con sus funciones dentro de la empresa CONSORCIO ECMAN-RADIAN.",
            "2. Cuidar el equipo y sus accesorios, evitando daños, pérdidas o usos inadecuados.",
            "3. Mantener el celular en el mismo estado en que fue entregado, salvo el desgaste razonable por uso normal.",
            "4. En caso de daños, extravío o mal uso, asumir las responsabilidades correspondientes según las políticas de la empresa.",
            "5. Devolver el celular y sus accesorios en las mismas condiciones en las que se le entregaron, al momento de la finalización de su relación laboral o cuando sea requerido por la empresa.",
        ]
        for c in compromisos:
            s.append(Paragraph(_esc(c), ParagraphStyle("Comp", parent=st["p"], leftIndent=8 * mm, spaceAfter=3)))

        s.append(Paragraph("DECLARACIÓN", st["sec"]))
        s.append(Paragraph(
            "Con mi firma, certifico que he recibido el equipo en las condiciones descritas "
            "y me comprometo a cumplir con lo señalado en este documento.",
            st["p"],
        ))
        s.append(Spacer(1, 18 * mm))
        s.append(Paragraph(
            f"____________________________________<br/>Firma del colaborador<br/><b>{_esc(colab)}</b><br/>DNI: {_esc(dni)}",
            st["p_left"],
        ))

        # --- Página 2: Cuadro Formal "ACTA DE ENTREGA DE EQUIPOS INFORMÁTICOS" ---
        s.append(PageBreak())
        s.append(_cabecera_acta_tabla("ACTA DE ENTREGA DE EQUIPOS INFORMÁTICOS", "Fecha de Entrega", fecha_corta, logo_path, st))
        s.append(Spacer(1, 6 * mm))

        datos_tbl = [
            [Paragraph("<b>COLABORADOR:</b>", st["cell_b"]), Paragraph(_esc(colab), st["cell"]),
             Paragraph("<b>CELULAR:</b>", st["cell_b"]), Paragraph(_esc(datos.get("telefono_personal") or linea), st["cell"])],
            [Paragraph("<b>DNI:</b>", st["cell_b"]), Paragraph(_esc(dni), st["cell"]),
             Paragraph("<b>CARGO:</b>", st["cell_b"]), Paragraph(_esc(cargo), st["cell"])],
            [Paragraph("<b>ÁREA:</b>", st["cell_b"]), Paragraph(_esc(area), st["cell"]),
             Paragraph("<b>CÓD. ACTA:</b>", st["cell_b"]), Paragraph(_esc(cod_acta or "-"), st["cell"])],
        ]
        s.append(_tabla_grid(datos_tbl, [30 * mm, 64 * mm, 26 * mm, 58 * mm]))
        s.append(Spacer(1, 6 * mm))
        s.append(Paragraph("CELULAR PARA ENTREGAR:", st["sec"]))

        eq_rows = [
            [
                Paragraph("DESCRIPCIÓN", st["cell_cb"]),
                Paragraph("IMEI 1 Y/O IMEI 2", st["cell_cb"]),
                Paragraph("MARCA Y MODELO", st["cell_cb"]),
                Paragraph("N° SERIE", st["cell_cb"]),
                Paragraph("N° CEL EMPRESARIAL", st["cell_cb"]),
                Paragraph("CONDICIÓN", st["cell_cb"]),
            ],
            [
                Paragraph("<b>Celular</b>", st["cell_c"]),
                Paragraph(_esc(imei), st["cell_c"]),
                Paragraph(_esc(marca_modelo), st["cell_c"]),
                Paragraph(_esc(serie), st["cell_c"]),
                Paragraph("", st["cell_c"]),
                Paragraph(_esc(estado_eq), st["cell_c"]),
            ],
            [
                Paragraph("<b>Cargador Móvil</b>", st["cell_c"]),
                Paragraph("", st["cell_c"]),
                Paragraph(_esc(carg_marca or "-"), st["cell_c"]),
                Paragraph(_esc(carg_serie or "-"), st["cell_c"]),
                Paragraph("", st["cell_c"]),
                Paragraph("", st["cell_c"]),
            ],
            [
                Paragraph("<b>Teléfono empresarial</b>", st["cell_c"]),
                Paragraph("", st["cell_c"]),
                Paragraph(f"<b>{_esc(operador)}</b>", st["cell_c"]),
                Paragraph(_esc(datos.get("iccid") or ""), st["cell_c"]),
                Paragraph(_esc(linea), st["cell_c"]),
                Paragraph("", st["cell_c"]),
            ],
        ]
        s.append(_tabla_grid(eq_rows, [26 * mm, 36 * mm, 32 * mm, 32 * mm, 28 * mm, 24 * mm], header_bg=GRIS_SUAVE))
        if datos.get("observaciones"):
            s.append(Spacer(1, 4 * mm))
            s.append(Paragraph(f"<b>Observaciones:</b> {_esc(datos.get('observaciones'))}", st["p_left"]))
        s.append(Spacer(1, 22 * mm))
        s.append(_bloque_firmas_3(
            ["ENTREGA SISTEMAS / ALMACÉN", "CONFORMIDAD DEL COLABORADOR", "V°B° JEFATURA / RRHH"],
            [datos.get("usuario_registro") or "", colab, ""],
            st,
        ))
        return s

    return _build_pdf(build)


# =============================================================================
# 2. ACTA DE ENTREGA DE CARGADOR PORTÁTIL (1 o lote de Power Banks)
# =============================================================================

def generar_acta_entrega_cargador(datos, logo_path=None):
    st = _estilos()

    def build():
        s = []
        fecha_larga = _fmt_fecha_larga(datos.get("fecha_entrega"))
        fecha_corta = _fmt_fecha(datos.get("fecha_entrega"))
        colab = datos.get("colaborador") or "________________________"
        dni = datos.get("dni") or "-"
        cargo = datos.get("cargo") or "-"
        area = datos.get("area") or "-"
        items = datos.get("items") or [datos]
        cantidad = len(items)
        marca = (items[0].get("marca") if items else "") or "XIAOMI"
        modelo = (items[0].get("modelo") if items else "") or "POWER BANK 20000 mAH"
        especif = (items[0].get("especificaciones") if items else "") or "20000 mAH"
        cond = (items[0].get("condicion") if items else "") or "NUEVO EN CAJA"

        # Página 1: Carta de compromiso
        s.append(Paragraph("ACTA DE ENTREGA DE CARGADOR PORTÁTIL", st["titulo_acta"]))
        plural = "CARGADORES PORTÁTILES" if cantidad > 1 else "CARGADOR PORTÁTIL"
        s.append(Paragraph(
            f"El día de hoy <b>{_esc(fecha_larga)}</b>, se procede a la entrega de <b>{cantidad}</b> {plural} "
            "al colaborador que se detalla a continuación, bajo las siguientes condiciones y compromisos.",
            st["p"],
        ))
        s.append(Paragraph("DATOS DEL COLABORADOR", st["sec"]))
        s.append(Paragraph(
            f"<b>Nombre del Trabajador:</b> {_esc(colab)}<br/>"
            f"<b>DNI:</b> {_esc(dni)}<br/>"
            f"<b>Cargo:</b> {_esc(cargo)}<br/>"
            f"<b>Área:</b> {_esc(area)}",
            st["p_left"],
        ))
        s.append(Paragraph("DETALLES DEL EQUIPO ENTREGADO", st["sec"]))
        s.append(Paragraph(
            f"<b>MARCA:</b> {_esc(marca)}<br/>"
            f"<b>MODELO:</b> {_esc(modelo)} ({_esc(especif)})<br/>"
            "<b>N° DE SERIE Y ESTADO DEL EQUIPO:</b>",
            st["p_left"],
        ))
        for it in items:
            ser = it.get("numero_serie") or "-"
            cnd = it.get("condicion") or cond
            s.append(Paragraph(
                f"• <b>{_esc(ser)}</b> – {_esc(cnd)}",
                ParagraphStyle("Bul", parent=st["p_left"], leftIndent=8 * mm, spaceAfter=2),
            ))

        s.append(Paragraph("COMPROMISO DEL COLABORADOR", st["sec"]))
        s.append(Paragraph(f"El colaborador, <b>{_esc(colab)}</b>, se compromete a lo siguiente:", st["p"]))
        for line in [
            "1. Hacer uso de los CARGADORES PORTÁTILES exclusivamente para actividades laborales relacionadas con sus funciones dentro de la empresa CONSORCIO ECMAN-RADIAN.",
            "2. Cuidar los equipos y sus accesorios, evitando daños, pérdidas o usos inadecuados.",
            "3. Mantener los CARGADORES PORTÁTILES en el mismo estado en que fue entregado, salvo el desgaste razonable por uso normal.",
            "4. En caso de daños, extravío o mal uso, asumir las responsabilidades correspondientes según las políticas de la empresa.",
            "5. Devolver los CARGADORES PORTÁTILES y sus accesorios en las mismas condiciones en las que se le entregaron, al momento de la finalización de su relación laboral o cuando sea requerido por la empresa.",
        ]:
            s.append(Paragraph(_esc(line), ParagraphStyle("Comp2", parent=st["p"], leftIndent=8 * mm, spaceAfter=3)))

        s.append(Paragraph("DECLARACIÓN", st["sec"]))
        s.append(Paragraph(
            "Con mi firma, certifico que he recibido los CARGADORES PORTÁTILES en las condiciones descritas "
            "y me comprometo a cumplir con lo señalado en este documento.",
            st["p"],
        ))
        s.append(Spacer(1, 18 * mm))
        s.append(Paragraph(
            f"____________________________________<br/>Firma del colaborador<br/><b>{_esc(colab)}</b><br/>DNI: {_esc(dni)}",
            st["p_left"],
        ))

        # Página 2: Cuadro formal de entrega
        s.append(PageBreak())
        s.append(_cabecera_acta_tabla("ACTA DE ENTREGA DE EQUIPOS INFORMÁTICOS", "Fecha de entrega", fecha_corta, logo_path, st))
        s.append(Spacer(1, 6 * mm))
        datos_tbl = [
            [Paragraph("<b>COLABORADOR:</b>", st["cell_b"]), Paragraph(_esc(colab), st["cell"]),
             Paragraph("<b>CELULAR:</b>", st["cell_b"]), Paragraph(_esc(datos.get("linea_numero") or "-"), st["cell"])],
            [Paragraph("<b>DNI:</b>", st["cell_b"]), Paragraph(_esc(dni), st["cell"]),
             Paragraph("<b>ACTIVIDAD / ÁREA:</b>", st["cell_b"]), Paragraph(_esc(area), st["cell"])],
            [Paragraph("<b>CARGO:</b>", st["cell_b"]), Paragraph(_esc(cargo), st["cell"]),
             Paragraph("<b>CANTIDAD:</b>", st["cell_b"]), Paragraph(f"{cantidad} unidad(es)", st["cell"])],
        ]
        s.append(_tabla_grid(datos_tbl, [30 * mm, 64 * mm, 32 * mm, 52 * mm]))
        s.append(Spacer(1, 6 * mm))
        s.append(Paragraph("CARGADOR PORTÁTIL A ENTREGAR:", st["sec"]))
        series_html = "<br/>".join(_esc(it.get("numero_serie") or "-") for it in items)
        rows = [
            [
                Paragraph("DESCRIPCIÓN", st["cell_cb"]),
                Paragraph("MARCA", st["cell_cb"]),
                Paragraph("MODELO", st["cell_cb"]),
                Paragraph("CARACTERÍSTICAS", st["cell_cb"]),
                Paragraph("N° DE SERIE", st["cell_cb"]),
                Paragraph("CONDICIÓN", st["cell_cb"]),
            ],
            [
                Paragraph("<b>CARGADOR PORTÁTIL</b>", st["cell_c"]),
                Paragraph(_esc(marca), st["cell_c"]),
                Paragraph(_esc(modelo), st["cell_c"]),
                Paragraph(_esc(especif), st["cell_c"]),
                Paragraph(series_html, st["cell_c"]),
                Paragraph(_esc(cond), st["cell_c"]),
            ],
        ]
        s.append(_tabla_grid(rows, [28 * mm, 24 * mm, 28 * mm, 26 * mm, 46 * mm, 26 * mm], header_bg=GRIS_SUAVE))
        s.append(Spacer(1, 24 * mm))
        s.append(_bloque_firmas_3(
            ["ENTREGA SISTEMAS / ALMACÉN", "CONFORMIDAD DEL COLABORADOR", "V°B° SUPERVISOR"],
            [datos.get("usuario_registro") or "", colab, ""],
            st,
        ))
        return s

    return _build_pdf(build)


# =============================================================================
# 3. ACTA DE DEVOLUCIÓN DE EQUIPOS INFORMÁTICOS
# =============================================================================

def generar_acta_devolucion(datos, logo_path=None):
    st = _estilos()

    def build():
        s = []
        fecha_dev = _fmt_fecha(datos.get("fecha_devolucion") or date.today())
        colab = datos.get("colaborador") or ""
        dni = datos.get("dni") or ""
        cargo = datos.get("cargo") or ""
        area = datos.get("area") or ""
        s.append(_cabecera_acta_tabla("ACTA DE DEVOLUCIÓN DE EQUIPOS INFORMÁTICOS", "Fecha de devolución", fecha_dev, logo_path, st))
        s.append(Spacer(1, 6 * mm))

        info = [
            [Paragraph("<b>COLABORADOR:</b>", st["cell_b"]), Paragraph(_esc(colab), st["cell"]),
             Paragraph("<b>CELULAR:</b>", st["cell_b"]), Paragraph(_esc(datos.get("linea_numero") or "-"), st["cell"])],
            [Paragraph("<b>DNI:</b>", st["cell_b"]), Paragraph(_esc(dni), st["cell"]),
             Paragraph("<b>ACTIVIDAD / ÁREA:</b>", st["cell_b"]), Paragraph(_esc(area), st["cell"])],
            [Paragraph("<b>CARGO:</b>", st["cell_b"]), Paragraph(_esc(cargo), st["cell"]),
             Paragraph("<b>MOTIVO:</b>", st["cell_b"]), Paragraph(_esc(datos.get("motivo") or "Devolución de equipo"), st["cell"])],
        ]
        s.append(_tabla_grid(info, [30 * mm, 64 * mm, 32 * mm, 52 * mm]))
        s.append(Spacer(1, 6 * mm))
        s.append(Paragraph("EQUIPO A DEVOLVER:", st["sec"]))
        tipo_lbl = "Cargador portátil" if datos.get("tipo") == "CARGADOR_PORTATIL" else "Equipo móvil"
        rows = [
            [
                Paragraph("DESCRIPCIÓN", st["cell_cb"]),
                Paragraph("IMEI 1 / IMEI 2", st["cell_cb"]),
                Paragraph("MARCA Y MODELO", st["cell_cb"]),
                Paragraph("N° SERIE", st["cell_cb"]),
                Paragraph("N° CEL EMPRESARIAL", st["cell_cb"]),
                Paragraph("CONDICIÓN", st["cell_cb"]),
            ],
            [
                Paragraph(f"<b>{tipo_lbl}:</b>", st["cell_c"]),
                Paragraph(_esc(datos.get("imei") or "-"), st["cell_c"]),
                Paragraph(_esc(datos.get("marca_modelo") or "-"), st["cell_c"]),
                Paragraph(_esc(datos.get("numero_serie") or "-"), st["cell_c"]),
                Paragraph(_esc(datos.get("linea_numero") or "-"), st["cell_c"]),
                Paragraph(_esc(datos.get("condicion_devolucion") or "BUEN ESTADO"), st["cell_c"]),
            ],
            [
                Paragraph("<b>Cargador / Accesorios:</b>", st["cell_c"]),
                Paragraph("", st["cell_c"]),
                Paragraph(_esc(datos.get("cargador_marca") or "-"), st["cell_c"]),
                Paragraph(_esc(datos.get("cargador_serie") or "-"), st["cell_c"]),
                Paragraph("", st["cell_c"]),
                Paragraph(_esc(datos.get("accesorios_texto") or ""), st["cell_c"]),
            ],
            [
                Paragraph("<b>Teléfono empresarial:</b>", st["cell_c"]),
                Paragraph("", st["cell_c"]),
                Paragraph(f"<b>{_esc(datos.get('operador') or 'ENTEL')}</b>", st["cell_c"]),
                Paragraph(_esc(datos.get("iccid") or ""), st["cell_c"]),
                Paragraph(_esc(datos.get("linea_numero") or "-"), st["cell_c"]),
                Paragraph("", st["cell_c"]),
            ],
        ]
        s.append(_tabla_grid(rows, [28 * mm, 34 * mm, 32 * mm, 30 * mm, 28 * mm, 26 * mm], header_bg=GRIS_SUAVE))
        s.append(Spacer(1, 5 * mm))

        inc_dev = datos.get("incidencia_devolucion")
        if isinstance(inc_dev, dict) and inc_dev:
            monto_d = float(inc_dev.get("monto_descuento") or 0)
            tipo_map = {
                "ROBO": "ROBO REPORTADO",
                "PERDIDA": "PÉRDIDA / NO DEVUELTO",
                "DANO_CAMPO": "DEVUELTO CON DAÑO / FALTANTE",
                "REPARACION": "DEVUELTO PARA REPARACIÓN",
            }
            lbl_inc = (
                "EQUIPO CONFORME — FALTANTE DE ACCESORIOS"
                if (inc_dev.get("subtipo") or "").upper() == "FALTANTE_ACCESORIOS"
                else tipo_map.get((inc_dev.get("tipo") or "").upper(), inc_dev.get("tipo") or "INCIDENCIA")
            )
            det_lines = [
                f"<b>ESTADO DE RECEPCIÓN / CESE:</b> {lbl_inc} (Incidencia <b>{_esc(inc_dev.get('codigo') or '')}</b>)",
            ]
            if inc_dev.get("accesorios_afectados"):
                det_lines.append(f"<b>Accesorios no devueltos / faltantes:</b> {_esc(inc_dev.get('accesorios_afectados'))}")
            if inc_dev.get("nro_denuncia"):
                det_lines.append(f"<b>Denuncia policial:</b> {_esc(inc_dev.get('nro_denuncia'))}")
            if inc_dev.get("aplica_descuento") and monto_d > 0:
                det_lines.append(
                    f"<b>DESCUENTO EN LIQUIDACIÓN / PLANILLA:</b> S/ {monto_d:,.2f} "
                    f"(Estado: {_esc(inc_dev.get('estado_descuento') or 'PENDIENTE')})"
                )
                det_lines.append(
                    "El colaborador toma conocimiento y autoriza el descuento correspondiente del monto indicado en su "
                    "Liquidación de Beneficios Sociales o planilla de remuneraciones conforme al RIT y POL-TI-001."
                )
            else:
                det_lines.append(
                    "<b>Evaluación económica:</b> Pendiente de informe técnico / cotización del Área de Sistemas y Administración."
                )
            box_inc = Table([[Paragraph("<br/>".join(det_lines), st["cell"])]], colWidths=[178 * mm])
            box_inc.setStyle(TableStyle([
                ("BOX", (0, 0), (-1, -1), 0.9, colors.HexColor("#dc2626")),
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#fef2f2")),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ]))
            s.append(box_inc)
            s.append(Spacer(1, 4 * mm))
        else:
            box_ok = Table([[Paragraph(
                "<b>CONSTANCIA DE CONFORMIDAD / NO ADEUDO:</b> El equipo descrito fue recepcionado conforme por el Área de "
                "Sistemas / Almacén, quedando liberado el colaborador de responsabilidad sobre este bien.",
                st["cell"],
            )]], colWidths=[178 * mm])
            box_ok.setStyle(TableStyle([
                ("BOX", (0, 0), (-1, -1), 0.8, colors.HexColor("#16a34a")),
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f0fdf4")),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ]))
            s.append(box_ok)
            s.append(Spacer(1, 4 * mm))

        s.append(Paragraph("Observaciones de devolución:", st["sec"]))
        s.append(_caja_texto(datos.get("observaciones") or "", st, min_h=15 * mm))
        s.append(Spacer(1, 16 * mm))
        s.append(_bloque_firmas_3(
            ["DEVUELVE COLABORADOR", "RECIBE SISTEMAS / ALMACÉN", "V°B° RRHH / JEFATURA"],
            [colab, datos.get("usuario_registro") or "", ""],
            st,
        ))
        return s

    return _build_pdf(build)


# =============================================================================
# 4. ACTA DE CAMBIO DE EQUIPOS INFORMÁTICOS
# =============================================================================

def generar_acta_cambio(datos, logo_path=None):
    st = _estilos()

    def build():
        s = []
        fecha_cambio = _fmt_fecha(datos.get("fecha_entrega") or date.today())
        colab = datos.get("colaborador") or ""
        dni = datos.get("dni") or ""
        cargo = datos.get("cargo") or ""
        area = datos.get("area") or ""
        ant = datos.get("anterior") or {}
        nue = datos.get("nuevo") or {}

        s.append(_cabecera_acta_tabla("ACTA DE CAMBIO DE EQUIPOS INFORMÁTICOS", "Fecha del cambio", fecha_cambio, logo_path, st))
        s.append(Spacer(1, 6 * mm))

        info = [
            [Paragraph("<b>COLABORADOR:</b>", st["cell_b"]), Paragraph(_esc(colab), st["cell"]),
             Paragraph("<b>CELULAR:</b>", st["cell_b"]), Paragraph(_esc(datos.get("linea_numero") or "-"), st["cell"])],
            [Paragraph("<b>DNI:</b>", st["cell_b"]), Paragraph(_esc(dni), st["cell"]),
             Paragraph("<b>ÁREA:</b>", st["cell_b"]), Paragraph(_esc(area), st["cell"])],
            [Paragraph("<b>CARGO:</b>", st["cell_b"]), Paragraph(_esc(cargo), st["cell"]),
             Paragraph("<b>MOTIVO CAMBIO:</b>", st["cell_b"]), Paragraph(_esc(datos.get("motivo") or "Cambio de equipo"), st["cell"])],
        ]
        s.append(_tabla_grid(info, [30 * mm, 64 * mm, 30 * mm, 54 * mm]))
        s.append(Spacer(1, 5 * mm))

        def tabla_equipo(titulo, eq, obs_txt):
            s.append(Paragraph(titulo, st["sec"]))
            rows = [
                [
                    Paragraph("DESCRIPCIÓN", st["cell_cb"]),
                    Paragraph("IMEI 1 / IMEI 2", st["cell_cb"]),
                    Paragraph("MARCA Y MODELO", st["cell_cb"]),
                    Paragraph("N° SERIE", st["cell_cb"]),
                    Paragraph("N° CEL EMPRESARIAL", st["cell_cb"]),
                    Paragraph("CONDICIÓN", st["cell_cb"]),
                ],
                [
                    Paragraph("<b>Equipo móvil:</b>", st["cell_c"]),
                    Paragraph(_esc(eq.get("imei") or "-"), st["cell_c"]),
                    Paragraph(_esc(eq.get("marca_modelo") or "-"), st["cell_c"]),
                    Paragraph(_esc(eq.get("numero_serie") or "-"), st["cell_c"]),
                    Paragraph(_esc(eq["linea_numero"] if "linea_numero" in eq else (datos.get("linea_numero") or "-")), st["cell_c"]),
                    Paragraph(f"<b>{_esc(eq.get('condicion') or '-')}</b>", st["cell_c"]),
                ],
                [
                    Paragraph("<b>Cargador Móvil:</b>", st["cell_c"]),
                    Paragraph("-", st["cell_c"]),
                    Paragraph(_esc(eq.get("cargador_marca") or "-"), st["cell_c"]),
                    Paragraph(_esc(eq.get("cargador_serie") or "-"), st["cell_c"]),
                    Paragraph("-", st["cell_c"]),
                    Paragraph("-", st["cell_c"]),
                ],
                [
                    Paragraph("<b>Observación:</b>", st["cell_c"]),
                    Paragraph(_esc(obs_txt or ""), st["cell"]), "", "", "", "",
                ],
            ]
            t = Table(rows, colWidths=[26 * mm, 34 * mm, 32 * mm, 30 * mm, 28 * mm, 28 * mm])
            t.setStyle(TableStyle([
                ("BOX", (0, 0), (-1, -1), 0.7, GRIS_BORDE),
                ("INNERGRID", (0, 0), (-1, -1), 0.45, GRIS_BORDE),
                ("BACKGROUND", (0, 0), (-1, 0), GRIS_SUAVE),
                ("SPAN", (1, 3), (5, 3)),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]))
            s.append(t)

        tabla_equipo("CELULAR A DEVOLVER:", ant, datos.get("obs_devolucion") or "")
        s.append(Spacer(1, 5 * mm))
        tabla_equipo("CELULAR A ENTREGAR:", nue, datos.get("observaciones") or "")
        s.append(Spacer(1, 18 * mm))
        s.append(_bloque_firmas_3(
            ["ENTREGA / RECIBE SISTEMAS", "COLABORADOR(A)", "V°B° SUPERVISOR"],
            [datos.get("usuario_registro") or "", colab, ""],
            st,
        ))
        return s

    return _build_pdf(build)


# =============================================================================
# 5. DECLARACIÓN JURADA + ANEXO I (FLUJOGRAMA) + ANEXO II (POL-TI-001)
# =============================================================================

def generar_declaracion_jurada(datos, logo_path=None):
    st = _estilos()

    def build():
        s = []
        colab = datos.get("colaborador") or "________________________________"
        dni = datos.get("dni") or "____________"
        cargo = datos.get("cargo") or "____________"
        area = datos.get("area") or "____________"
        fecha_larga = _fmt_fecha_larga(datos.get("fecha"))

        s.append(Paragraph(RAZON_SOCIAL, st["titulo_corp"]))
        s.append(Paragraph("DECLARACIÓN JURADA DE CONOCIMIENTO Y COMPROMISO DE USO DE EQUIPO MÓVIL CORPORATIVO", st["titulo_acta"]))
        s.append(Paragraph(
            f"Yo, <b>{_esc(colab)}</b>, identificado(a) con DNI N° <b>{_esc(dni)}</b>, en mi condición de trabajador(a) del "
            f"<b>{RAZON_SOCIAL}</b> (RUC N° {RUC_EMPRESA}), desempeñando el cargo de <b>{_esc(cargo)}</b> en el área de "
            f"<b>{_esc(area)}</b>, declaro bajo juramento lo siguiente:",
            st["p"],
        ))

        s.append(Paragraph("1. RECEPCIÓN DEL EQUIPO MÓVIL:", st["sec"]))
        s.append(Paragraph(
            "Declaro haber recibido para el cumplimiento exclusivo de mis funciones laborales el equipo celular corporativo, "
            "de acuerdo con el detalle consignado en el Acta de Entrega / Cambio de Equipos Informáticos de la empresa.",
            st["p"],
        ))
        s.append(Paragraph("2. CONOCIMIENTO Y OBLIGACIÓN DE CUMPLIMIENTO DEL PROCEDIMIENTO ANTE INCIDENCIAS:", st["sec"]))
        s.append(Paragraph(
            "Declaro expresamente haber sido informado(a), conocer, haber recibido adjunto el Flujograma del Procedimiento de "
            "Reporte de Incidencias de Equipos Tecnológicos Corporativos y comprender a cabalidad el flujo de atención establecido "
            "por la empresa ante casos de daño (pantallas rotas/averías), pérdida o robo. En ese sentido, me comprometo a cumplir estrictamente:",
            st["p"],
        ))
        for b in [
            "• <b>Comunicación Inmediata al Supervisor:</b> Comunicar de manera inmediata lo sucedido a mi supervisor directo el mismo día en que ocurra el hecho.",
            "• <b>Reporte Formal por Correo Electrónico:</b> Reportar el mismo día al Área de Sistemas y TI con copia a Administración (administracion@ecrad.com.pe), Finanzas (s.paternina@ecrad.com.pe) y Recursos Humanos (recursoshumanos@ecrad.com.pe).",
            "• <b>Presentación de la Declaración de Incidente:</b> Completar y firmar obligatoriamente el formato oficial 'DECLARACIÓN DE INCIDENTE – EQUIPO CELULAR', adjuntándolo al correo de reporte.",
            "• <b>Denuncia Policial Formal:</b> En caso de robo o pérdida en la vía pública, gestionar de inmediato la denuncia policial y adjuntar copia al caso.",
            "• <b>Respeto al Diagrama de Procesos:</b> Seguir el flujo establecido y no acudir directamente a Sistemas sin el reporte formal a través del supervisor.",
        ]:
            s.append(Paragraph(b, ParagraphStyle("B1", parent=st["p"], leftIndent=6 * mm, spaceAfter=3)))

        s.append(Paragraph("3. EVALUACIÓN TÉCNICA, INFORME Y ACCIONES ADMINISTRATIVAS / DISCIPLINARIAS:", st["sec"]))
        s.append(Paragraph(
            "Tomo conocimiento y acepto que el Área de Sistemas y TI realizará una investigación y evaluación técnica de la incidencia "
            "(daño, pérdida o robo), emitiendo un Informe Técnico de Investigación remitido a Dirección/Administración para: "
            "<b>a)</b> Evaluar y determinar si corresponde aplicar el <b>descuento por planilla</b> del valor del equipo, reparación o deducible; "
            "<b>b)</b> Remitir a RR.HH. para medidas disciplinarias (llamada de atención escrita, memorándum o sanción según el RIT).",
            st["p"],
        ))
        s.append(Paragraph("4. USO ADECUADO Y POLÍTICAS DE SEGURIDAD DE LA INFORMACIÓN:", st["sec"]))
        for b in [
            "• <b>Prohibición Absoluta de Fuga de Información:</b> No enviar, compartir, fotografiar ni transmitir información confidencial, padrones, lecturas, fotos de campo o mapas de la empresa o de Sedalib S.A. a terceros.",
            "• <b>Uso Exclusivo e Intransferible:</b> Prohibido prestar, ceder, alquilar o permitir el uso del equipo o accesorios a terceros o familiares.",
            "• <b>Restricción de Software y Accesos:</b> No descargar APKs/juegos no autorizados ni modificar parámetros de seguridad, manteniendo reserva estricta de claves.",
        ]:
            s.append(Paragraph(b, ParagraphStyle("B2", parent=st["p"], leftIndent=6 * mm, spaceAfter=3)))

        s.append(Paragraph(
            "<b>Documentación adjunta recibida y declarada:</b><br/>"
            "• Anexo I: Flujograma del Procedimiento de Reporte de Incidencias de Equipos Tecnológicos Corporativos.<br/>"
            "• Anexo II: Política de seguridad de la información y uso adecuado de equipos tecnológicos corporativos (POL-TI-001).",
            st["p_left"],
        ))
        s.append(Spacer(1, 5 * mm))
        s.append(Paragraph(f"{CIUDAD_EMPRESA}, {_esc(fecha_larga)}", st["p_left"]))
        s.append(Spacer(1, 14 * mm))
        s.append(Paragraph(
            f"____________________________________<br/><b>FIRMA DEL COLABORADOR(A)</b><br/>"
            f"<b>Nombres y Apellidos:</b> {_esc(colab)}<br/><b>DNI:</b> {_esc(dni)}<br/><b>Cargo:</b> {_esc(cargo)}",
            st["p_left"],
        ))

        # --- Página 2: Anexo I (Flujograma 7 Pasos) ---
        s.append(PageBreak())
        s.append(Paragraph(RAZON_SOCIAL, st["titulo_corp"]))
        s.append(Paragraph("FLUJOGRAMA DEL PROCEDIMIENTO DE REPORTE DE INCIDENCIAS DE EQUIPOS TECNOLÓGICOS CORPORATIVOS", st["titulo_acta"]))
        s.append(Paragraph("<i>ANEXO I - PROCEDIMIENTO OPERATIVO ANTE ROBO, PÉRDIDA O DAÑO</i>", st["cell_c"]))
        s.append(Spacer(1, 4 * mm))
        pasos = [
            [Paragraph("ETAPA", st["cell_w"]), Paragraph("RESPONSABLE", st["cell_w"]), Paragraph("DESCRIPCIÓN Y ACCIONES", st["cell_w"])],
            [Paragraph("<b>PASO 1</b><br/>Ocurrencia de la Incidencia", st["cell_c"]), Paragraph("<b>Colaborador</b>", st["cell_c"]),
             Paragraph("Ocurre el evento en campo o jornada laboral: Daño (pantalla/cámara/avería), Pérdida o Robo del equipo celular.", st["cell"])],
            [Paragraph("<b>PASO 2</b><br/>Notificación Inmediata", st["cell_c"]), Paragraph("<b>Colaborador -> Supervisor</b>", st["cell_c"]),
             Paragraph("El colaborador comunica de forma inmediata lo sucedido a su supervisor y/o jefatura inmediata el mismo día en que ocurre el hecho.", st["cell"])],
            [Paragraph("<b>PASO 3</b><br/>Denuncia Policial", st["cell_c"]), Paragraph("<b>Colaborador / Supervisor</b>", st["cell_c"]),
             Paragraph("En casos de ROBO o PÉRDIDA en la vía pública, el colaborador acude a la Comisaría para gestionar la Denuncia Policial formal.", st["cell"])],
            [Paragraph("<b>PASO 4</b><br/>Declaración de Incidente", st["cell_c"]), Paragraph("<b>Colaborador</b>", st["cell_c"]),
             Paragraph("El supervisor entrega el formato oficial 'DECLARACIÓN DE INCIDENTE – EQUIPO CELULAR' y el operario completa detalladamente los hechos.", st["cell"])],
            [Paragraph("<b>PASO 5</b><br/>Envío de Correo Formal", st["cell_c"]), Paragraph("<b>Supervisor / Jefatura</b>", st["cell_c"]),
             Paragraph("Remite el correo formal el MISMO DÍA a Sistemas y TI con copia a: administracion@ecrad.com.pe, s.paternina@ecrad.com.pe y recursoshumanos@ecrad.com.pe.", st["cell"])],
            [Paragraph("<b>PASO 6</b><br/>Investigación e Informe TI", st["cell_c"]), Paragraph("<b>Área de Sistemas y TI</b>", st["cell_c"]),
             Paragraph("Analiza el caso, realiza la revisión técnica del daño o circunstancias del robo/pérdida y elabora un INFORME TÉCNICO DE INVESTIGACIÓN con evidencias.", st["cell"])],
            [Paragraph("<b>PASO 7</b><br/>Evaluación y Decisión", st["cell_c"]), Paragraph("<b>Administración / RR.HH.</b>", st["cell_c"]),
             Paragraph("Evalúa: 1) Aplicación de descuento por planilla (si aplica por negligencia/mal uso). 2) Emisión de sanción disciplinaria (llamada de atención, memorándum o suspensión).", st["cell"])],
        ]
        s.append(_tabla_grid(pasos, [36 * mm, 36 * mm, 106 * mm], header_bg=AZUL_CORP, zebra=True))
        s.append(Spacer(1, 5 * mm))
        s.append(Paragraph("REGLAS DE OBLIGATORIO CUMPLIMIENTO (POL-TI-001):", st["sec_azul"]))
        for r_txt in [
            "• <b>OPORTUNIDAD DEL REPORTE:</b> El reporte formal debe realizarse el MISMO DÍA de ocurrido el evento.",
            "• <b>PROHIBICIÓN DE ATENCIÓN DIRECTA SIN FLUJO:</b> Sistemas y TI no atenderá colaboradores sin el correo formal y expediente remitido por su supervisor.",
            "• <b>INFORME TÉCNICO DE TI:</b> Todo caso derivará en un informe formal que evaluará si existió negligencia, imprudencia o mal uso.",
            "• <b>DESCUENTOS Y SANCIONES (RIT Cap. IV y XXII):</b> Administración y RR.HH. determinarán el descuento en planilla (valor del equipo, reparación o deducible) y/o la medida disciplinaria correspondiente.",
        ]:
            s.append(Paragraph(r_txt, ParagraphStyle("R1", parent=st["p"], leftIndent=5 * mm, spaceAfter=3)))
        s.append(Spacer(1, 4 * mm))
        s.append(Paragraph(f"ÁREA DE SISTEMAS Y TECNOLOGÍA DE LA INFORMACIÓN — {_esc(RAZON_SOCIAL)} (POL-TI-001)", st["pie"]))

        # --- Página 3+: Anexo II completo (Política POL-TI-001, numerales 1 al 6) ---
        s.append(PageBreak())
        s.extend(_elementos_politica_pol_ti_001(st, incluir_anexo=True))
        return s

    return _build_pdf(build)


def _elementos_politica_pol_ti_001(st, incluir_anexo=False):
    """Contenido íntegro del documento 8_POLITICAS_DE_SEGURIDAD_DE_LA_INFORMACION_RIT (POL-TI-001)."""
    p_sub = ParagraphStyle("PolSub", parent=st["p"], leftIndent=4 * mm, spaceAfter=4)
    p_bul = ParagraphStyle("PolBul", parent=st["p"], leftIndent=7 * mm, spaceAfter=3)
    s = []

    s.append(Paragraph(_esc(RAZON_SOCIAL), st["titulo_corp"]))
    s.append(Paragraph(
        "POLÍTICA DE SEGURIDAD DE LA INFORMACIÓN Y USO ADECUADO DE EQUIPOS TECNOLÓGICOS CORPORATIVOS",
        st["titulo_acta"],
    ))
    sub_cod = "CÓDIGO: POL-TI-001 | ÁREA DE SISTEMAS Y TECNOLOGÍA DE LA INFORMACIÓN"
    if incluir_anexo:
        sub_cod = "ANEXO II — " + sub_cod
    s.append(Paragraph(f"<b>{sub_cod}</b>", st["cell_c"]))
    s.append(Spacer(1, 4 * mm))

    s.append(Paragraph("1. OBJETIVO", st["sec_azul"]))
    s.append(Paragraph(
        "Establecer las normas, directivas y estándares de seguridad de la información que regulan el uso adecuado, "
        "custodia, administración y confidencialidad de los equipos tecnológicos corporativos (computadoras de escritorio, "
        f"laptops, tablets, teléfonos celulares e impresoras) y sistemas informáticos asignados por el <b>{_esc(RAZON_SOCIAL)}</b> "
        "para el desarrollo de las actividades operativas y administrativas.",
        st["p"],
    ))

    s.append(Paragraph("2. ALCANCE Y BASE LEGAL", st["sec_azul"]))
    s.append(Paragraph(
        "La presente política es de cumplimiento obligatorio e incondicional para todo el personal (operarios, inspectores, "
        f"técnicos, supervisores, coordinadores, personal administrativo y de jefatura) del <b>{_esc(RAZON_SOCIAL)}</b>.",
        st["p"],
    ))
    s.append(Paragraph("<b>Base Legal Interna:</b>", st["p_left"]))
    s.append(Paragraph(
        f"• Reglamento Interno de Trabajo (RIT 2025) del {_esc(RAZON_SOCIAL)} (Capítulo IV: Normas sobre Manejo y Uso de "
        "Bienes Informáticos; Normas sobre Protección y Divulgación de Información Confidencial; Capítulo XXII: Medidas Disciplinarias).",
        p_bul,
    ))
    s.append(Paragraph(
        "• Contrato de Servicio Integral de Apoyo a las Actividades Operativas Comercial con Sedalib S.A.",
        p_bul,
    ))

    s.append(Paragraph("3. POLÍTICA DE CONFIDENCIALIDAD Y PROHIBICIÓN DE FUGA DE DATOS", st["sec_azul"]))
    s.append(Paragraph("De acuerdo con las Normas de Protección de Información Confidencial del RIT:", st["p_left"]))
    for txt in [
        f"<b>3.1 Prohibición Absoluta de Divulgación:</b> Queda estrictamente prohibido utilizar los equipos tecnológicos corporativos "
        "para enviar, compartir, difundir, fotografiar, extraer o transmitir información confidencial, bases de datos, padrones de usuarios, "
        "registros de lectura/cortes, fotos de campo, mapas, sistemas de recaudación o correos institucionales a personas, números telefónicos, "
        f"redes sociales o entidades ajenas al {_esc(RAZON_SOCIAL)}.",
        "<b>3.2 Canales Exclusivos de Comunicación:</b> El envío de archivos y reportes debe realizarse únicamente por los aplicativos oficiales "
        "autorizados por el Área de Sistemas y Tecnología de la Información y las cuentas de correo corporativo institucionales.",
        "<b>3.3 Propiedad Intelectual e Informativa:</b> Toda la información generada, procesada o almacenada en los equipos tecnológicos "
        f"corporativos es de propiedad exclusiva del {_esc(RAZON_SOCIAL)}.",
    ]:
        s.append(Paragraph(txt, p_sub))

    s.append(Paragraph("4. CONDICIONES DE USO Y CUSTODIA DE LOS EQUIPOS TECNOLÓGICOS CORPORATIVOS", st["sec_azul"]))
    s.append(Paragraph("Conforme al Capítulo IV de Normas sobre Bienes Informáticos del RIT:", st["p_left"]))
    for txt in [
        "<b>4.1 Uso Exclusivo Laboral:</b> Los equipos informáticos y tecnológicos (laptops, computadoras, monitores, impresoras, celulares y "
        "periféricos) son herramientas de trabajo otorgadas únicamente para el cumplimiento de las funciones asignadas. Queda prohibido el uso "
        "personal o préstamo a familiares o terceros.",
        "<b>4.2 Prohibición de Software no Autorizado e Instalaciones:</b> Queda totalmente prohibido instalar programas no autorizados por TI, "
        "juegos, ejecutables o archivos de procedencia dudosa (APKs/EXE), conectar USBs o memorias externas no verificadas, o realizar "
        "modificaciones a los sistemas operativos (desactivar antivirus, alterar configuraciones, Root o Jailbreak).",
        "<b>4.3 Protección de Credenciales y Accesos:</b> Las claves de acceso a las computadoras, correos corporativos y aplicaciones de campo "
        "o administración son personales e intransferibles. Revelar o compartir contraseñas con otros trabajadores o terceros constituye falta laboral grave.",
        "<b>4.4 Cuidado y Mantenimiento:</b> El trabajador es responsable de mantener en buen estado de conservación, limpieza y seguridad los "
        "equipos asignados. En dispositivos móviles, mantener la batería cargada para la jornada; en computadoras y laptops, mantenerlas apagadas "
        "y desconectadas adecuadamente al término de la jornada y evitar consumir alimentos o líquidos cerca de los equipos.",
    ]:
        s.append(Paragraph(txt, p_sub))

    s.append(Paragraph("5. PROCEDIMIENTO ANTE ROBO, PÉRDIDA O DAÑO FÍSICO", st["sec_azul"]))
    for txt in [
        "<b>5.1 Reporte Inmediato el Mismo Día:</b> Ante cualquier evento (pantallas rotas, averías de hardware, pérdida o robo), el colaborador "
        "comunicará inmediatamente a su supervisor o jefe directo y se enviará el correo formal a Sistemas con copia a Administración "
        "(administracion@ecrad.com.pe), Finanzas (s.paternina@ecrad.com.pe) y Recursos Humanos (recursoshumanos@ecrad.com.pe).",
        "<b>5.2 Declaración de Incidente y Denuncia Policial:</b> El trabajador completará la 'Declaración de Incidente para Equipos' y "
        "gestionará la denuncia policial en caso de robo o pérdida en la vía pública o instalaciones.",
        "<b>5.3 Informe Técnico de Investigación de TI:</b> El Área de Sistemas y TI evaluará las causas del evento y redactará un Informe "
        "Técnico de Investigación indicando si existió negligencia, imprudencia o mal uso.",
    ]:
        s.append(Paragraph(txt, p_sub))

    s.append(Paragraph("6. APLICACIÓN DE DESCUENTOS Y SANCIONES DISCIPLINARIAS", st["sec_azul"]))
    s.append(Paragraph("Conforme a lo dispuesto en el Capítulo IV y Capítulo XXII del RIT:", st["p_left"]))
    for txt in [
        "<b>6.1 Descuento por Planilla:</b> Si el Informe Técnico de TI concluye que la pérdida, robo o daño (pantalla rota, daño físico o avería "
        "por negligencia) se debió a descuido, impericia o incumplimiento del procedimiento, Administración aplicará el descuento correspondiente "
        "en la nómina del trabajador por el valor del equipo, reparación o deducible.",
        "<b>6.2 Sanciones Laborales:</b> La fuga de información confidencial, el uso no autorizado de computadoras/móviles, o la negativa a "
        "reportar un incidente serán sancionados por Recursos Humanos con Amonestación Escrita, Amonestación Severa, Suspensión sin goce de haber "
        "o Despido por Falta Grave conforme al Reglamento Interno de Trabajo.",
    ]:
        s.append(Paragraph(txt, p_sub))

    s.append(Spacer(1, 8 * mm))
    s.append(Paragraph(
        f"<b>ÁREA DE SISTEMAS Y TECNOLOGÍA DE LA INFORMACIÓN</b><br/>{_esc(RAZON_SOCIAL)}",
        st["cell_c"],
    ))
    return s


def generar_politica_seguridad_ti(datos=None, logo_path=None):
    """PDF independiente de la Política de Seguridad de la Información (POL-TI-001 / RIT)."""
    st = _estilos()

    def build():
        return _elementos_politica_pol_ti_001(st, incluir_anexo=False)

    return _build_pdf(build)


# =============================================================================
# 6. DECLARACIÓN DE INCIDENTE – EQUIPO CELULAR
# =============================================================================

def generar_declaracion_incidente(datos, logo_path=None):
    st = _estilos()

    def build():
        s = []
        s.append(_cabecera_ficha(
            "DECLARACIÓN DE INCIDENTE – EQUIPO CELULAR",
            "Registro de pérdida, robo o daño de equipo celular asignado por la empresa",
            _fmt_fecha(datos.get("fecha_reporte") or date.today()),
            logo_path, st,
        ))
        s.append(Paragraph("1. DATOS DEL COLABORADOR", st["sec"]))
        t1 = [
            [Paragraph("<b>Nombres</b>", st["cell_b"]), Paragraph(_esc(datos.get("colaborador") or "-"), st["cell"]),
             Paragraph("<b>DNI</b>", st["cell_b"]), Paragraph(_esc(datos.get("dni") or "-"), st["cell"])],
            [Paragraph("<b>Cargo</b>", st["cell_b"]), Paragraph(_esc(datos.get("cargo") or "-"), st["cell"]),
             Paragraph("<b>Área</b>", st["cell_b"]), Paragraph(_esc(datos.get("area") or "-"), st["cell"])],
            [Paragraph("<b>Supervisor</b>", st["cell_b"]), Paragraph(_esc(datos.get("supervisor_nombre") or "-"), st["cell"]),
             Paragraph("<b>Teléfono</b>", st["cell_b"]), Paragraph(_esc(datos.get("linea_numero") or "-"), st["cell"])],
            [Paragraph("<b>Fecha de declaración</b>", st["cell_b"]), Paragraph(_fmt_fecha(datos.get("fecha_reporte")), st["cell"]),
             Paragraph("<b>Código Incidente</b>", st["cell_b"]), Paragraph(_esc(datos.get("codigo_incidencia") or "-"), st["cell"])],
        ]
        s.append(_tabla_grid(t1, [34 * mm, 62 * mm, 30 * mm, 52 * mm]))

        s.append(Paragraph("2. DATOS DEL INCIDENTE", st["sec"]))
        tipo = (datos.get("tipo") or "").upper()
        tipo_chk = "  ".join([
            _chk(tipo == "PERDIDA", "Pérdida"),
            _chk(tipo == "ROBO", "Robo"),
            _chk(tipo in ("DANO_CAMPO", "REPARACION", "INTERVENCION_NO_AUTORIZADA"), "Daño"),
        ])
        op_val = (datos.get("equipo_operativo") or "").upper()
        op_chk = f"{_chk(op_val == 'SI', 'Sí')}   {_chk(op_val == 'NO', 'No')}"
        t2 = [
            [Paragraph("<b>Fecha del incidente</b>", st["cell_b"]), Paragraph(_fmt_fecha(datos.get("fecha_incidente")), st["cell"]),
             Paragraph("<b>Hora del incidente</b>", st["cell_b"]), Paragraph(_esc(datos.get("hora_incidente") or "-"), st["cell"])],
            [Paragraph("<b>Tipo de incidencia</b>", st["cell_b"]), Paragraph(tipo_chk, st["cell"]),
             Paragraph("<b>¿Equipo operativo?</b>", st["cell_b"]), Paragraph(op_chk, st["cell"])],
            [Paragraph("<b>Lugar / dirección</b>", st["cell_b"]), Paragraph(_esc(datos.get("lugar_hechos") or "-"), st["cell"]),
             Paragraph("<b>Distrito</b>", st["cell_b"]), Paragraph(_esc(datos.get("distrito") or "-"), st["cell"])],
            [Paragraph("<b>Ruta asignada</b>", st["cell_b"]), Paragraph(_esc(datos.get("ruta_asignada") or "-"), st["cell"]),
             Paragraph("<b>Zona asignada</b>", st["cell_b"]), Paragraph(_esc(datos.get("zona_asignada") or "-"), st["cell"])],
        ]
        s.append(_tabla_grid(t2, [34 * mm, 62 * mm, 34 * mm, 48 * mm]))

        s.append(Paragraph("3. DATOS DEL EQUIPO CELULAR", st["sec"]))
        t3 = [
            [Paragraph("<b>Marca y modelo</b>", st["cell_b"]), Paragraph(_esc(datos.get("marca_modelo") or "-"), st["cell"])],
            [Paragraph("<b>Número de celular</b>", st["cell_b"]), Paragraph(_esc(datos.get("linea_numero") or "-"), st["cell"])],
            [Paragraph("<b>Código / S/N del equipo</b>", st["cell_b"]), Paragraph(_esc(datos.get("numero_serie") or "-"), st["cell"])],
            [Paragraph("<b>IMEI</b>", st["cell_b"]), Paragraph(_esc(datos.get("imei") or "-"), st["cell"])],
            [Paragraph("<b>Accesorios afectados</b>", st["cell_b"]), Paragraph(_esc(datos.get("accesorios_afectados") or "Ninguno"), st["cell"])],
        ]
        s.append(_tabla_grid(t3, [46 * mm, 132 * mm]))

        s.append(Paragraph("4. DESCRIPCIÓN DE LOS HECHOS", st["sec"]))
        s.append(_caja_texto(datos.get("descripcion_hechos") or "", st, min_h=24 * mm))

        s.append(Paragraph("5. ACCIONES REALIZADAS DESPUÉS DEL INCIDENTE", st["sec"]))
        s.append(_caja_texto(datos.get("acciones_colaborador") or "", st, min_h=16 * mm))

        s.append(Paragraph("6. DOCUMENTACIÓN ADJUNTA", st["sec"]))
        docs_tipos = set(datos.get("tipos_documentos_adjuntos") or [])
        s.append(Paragraph(
            "   ".join([
                _chk("DENUNCIA_POLICIAL" in docs_tipos or datos.get("denuncia_policial") == "SI", "Denuncia policial"),
                _chk("FOTO_EVIDENCIA" in docs_tipos, "Fotografías del equipo / daño"),
                _chk("INFORME_TECNICO_TI" in docs_tipos, "Informe Técnico TI"),
                _chk(bool(docs_tipos - {"DENUNCIA_POLICIAL", "FOTO_EVIDENCIA", "INFORME_TECNICO_TI"}), "Otros adjuntos"),
            ]),
            st["p_left"],
        ))
        s.append(Paragraph("7. DECLARACIÓN DEL COLABORADOR", st["sec"]))
        s.append(Paragraph(
            "Declaro que la información consignada en el presente documento corresponde a los hechos ocurridos "
            "y ha sido proporcionada de manera veraz, para los fines de registro y gestión de la incidencia del equipo celular asignado.",
            st["p"],
        ))
        s.append(Spacer(1, 4 * mm))
        firmas = [
            [Paragraph("<b>Firma del colaborador</b>", st["cell_cb"]), Paragraph("<b>Firma del supervisor</b>", st["cell_cb"])],
            [
                Paragraph(f"<br/><br/><br/>Nombres y apellidos: <b>{_esc(datos.get('colaborador') or '')}</b>", st["cell"]),
                Paragraph(f"<br/><br/><br/>Nombres y apellidos: <b>{_esc(datos.get('supervisor_nombre') or '')}</b>", st["cell"]),
            ],
        ]
        s.append(KeepTogether([_tabla_grid(firmas, [89 * mm, 89 * mm], header_bg=GRIS_SUAVE)]))
        s.append(Paragraph(
            "IMPORTANTE: Este formato deberá ser completado por el colaborador y entregado al supervisor para su revisión y envío formal a Sistemas.",
            st["nota"],
        ))
        return s

    return _build_pdf(build)


# =============================================================================
# 7. FICHA TÉCNICA – ENTREGA Y DEVOLUCIÓN DE EQUIPOS A SOPORTE TÉCNICO
# =============================================================================

def generar_ficha_soporte(datos, logo_path=None):
    st = _estilos()

    def build():
        s = []
        s.append(_cabecera_ficha(
            "FICHA TÉCNICA DE CONTROL – ENTREGA Y DEVOLUCIÓN DE EQUIPOS A SOPORTE TÉCNICO",
            f"Área de Sistemas – {RAZON_SOCIAL}",
            _fmt_fecha(datos.get("fecha_reporte") or date.today()),
            logo_path, st,
        ))
        s.append(Paragraph("1. IDENTIFICACIÓN DEL EQUIPO", st["sec"]))
        t1 = [
            [Paragraph("<b>Tipo</b>", st["cell_b"]), Paragraph(_esc(datos.get("tipo_equipo") or "CELULAR"), st["cell"]),
             Paragraph("<b>Marca/Modelo</b>", st["cell_b"]), Paragraph(_esc(datos.get("marca_modelo") or "-"), st["cell"])],
            [Paragraph("<b>IMEI/Serie</b>", st["cell_b"]), Paragraph(_esc(datos.get("imei_serie") or "-"), st["cell"]),
             Paragraph("<b>N° Celular</b>", st["cell_b"]), Paragraph(_esc(datos.get("linea_numero") or "-"), st["cell"])],
            [Paragraph("<b>Área</b>", st["cell_b"]), Paragraph(_esc(datos.get("area") or "-"), st["cell"]),
             Paragraph("<b>Responsable</b>", st["cell_b"]), Paragraph(_esc(datos.get("colaborador") or "-"), st["cell"])],
        ]
        s.append(_tabla_grid(t1, [26 * mm, 63 * mm, 28 * mm, 61 * mm]))

        s.append(Paragraph("2. ESTADO AL MOMENTO DE RECEPCIÓN", st["sec"]))
        rp = (datos.get("recepcion_pantalla") or "").upper()
        rt = (datos.get("recepcion_tactil") or "").upper()
        re_ = (datos.get("recepcion_enciende") or "").upper()
        rb = (datos.get("recepcion_bateria") or "").upper()
        t2 = [
            [Paragraph("<b>Pantalla</b>", st["cell_b"]), Paragraph(f"{_chk(rp == 'OK', 'OK')}  {_chk(rp == 'DANADA', 'Dañada')}", st["cell"]),
             Paragraph("<b>¿Enciende?</b>", st["cell_b"]), Paragraph(f"{_chk(re_ == 'SI', 'Sí')}  {_chk(re_ == 'NO', 'No')}", st["cell"])],
            [Paragraph("<b>Táctil</b>", st["cell_b"]), Paragraph(f"{_chk(rt == 'OK', 'OK')}  {_chk(rt == 'FALLA', 'Falla')}", st["cell"]),
             Paragraph("<b>Batería</b>", st["cell_b"]), Paragraph(f"{_chk(rb == 'OK', 'OK')}  {_chk(rb == 'FALLA', 'Falla')}", st["cell"])],
        ]
        s.append(_tabla_grid(t2, [26 * mm, 63 * mm, 28 * mm, 61 * mm]))
        s.append(Spacer(1, 2 * mm))
        s.append(Paragraph(f"<b>Otros daños/Observaciones:</b> {_esc(datos.get('descripcion_hechos') or '-')}", st["p_left"]))
        s.append(Paragraph(f"<b>Accesorios entregados:</b> {_esc(datos.get('accesorios_afectados') or 'Ninguno')}   |   <b>Fecha recepción:</b> {_fmt_fecha(datos.get('fecha_reporte'))}", st["p_left"]))

        s.append(Paragraph("3. GESTIÓN DE SOPORTE TÉCNICO", st["sec"]))
        t3 = [
            [Paragraph("<b>Fecha envío</b>", st["cell_b"]), Paragraph(_fmt_fecha(datos.get("soporte_fecha_envio")), st["cell"]),
             Paragraph("<b>Proveedor/Técnico</b>", st["cell_b"]), Paragraph(_esc(datos.get("soporte_proveedor") or "PENDIENTE"), st["cell"])],
            [Paragraph("<b>Diagnóstico</b>", st["cell_b"]), Paragraph(_esc(datos.get("soporte_diagnostico") or "PENDIENTE"), st["cell"]),
             Paragraph("<b>Reparación</b>", st["cell_b"]), Paragraph(_esc(datos.get("soporte_reparacion") or "PENDIENTE"), st["cell"])],
            [Paragraph("<b>Repuestos</b>", st["cell_b"]), Paragraph(_esc(datos.get("soporte_repuestos") or "-"), st["cell"]),
             Paragraph("<b>Costo S/</b>", st["cell_b"]), Paragraph(_fmt_monto(datos.get("soporte_costo")), st["cell"])],
        ]
        s.append(_tabla_grid(t3, [26 * mm, 63 * mm, 32 * mm, 57 * mm]))
        ef = (datos.get("soporte_estado_final") or "").upper()
        s.append(Spacer(1, 2 * mm))
        s.append(Paragraph(
            f"<b>Fecha retorno:</b> {_fmt_fecha(datos.get('soporte_fecha_retorno'))}    "
            f"<b>Estado final:</b> {_chk(ef == 'CONFORME', 'Conforme')}  {_chk(ef == 'OBSERVADO', 'Observado')}",
            st["p_left"],
        ))

        s.append(Paragraph("4. VERIFICACIÓN Y CONFORMIDAD DE ENTREGA", st["sec"]))
        ce = (datos.get("conformidad_enciende") or "").upper()
        cp = (datos.get("conformidad_pantalla") or "").upper()
        ct = (datos.get("conformidad_tactil") or "").upper()
        cl = (datos.get("conformidad_llamada") or "").upper()
        t4 = [
            [Paragraph("<b>¿Enciende?</b>", st["cell_b"]), Paragraph(f"{_chk(ce == 'SI', 'Sí')}  {_chk(ce == 'NO', 'No')}", st["cell"]),
             Paragraph("<b>¿Táctil OK?</b>", st["cell_b"]), Paragraph(f"{_chk(ct == 'SI', 'Sí')}  {_chk(ct == 'NO', 'No')}", st["cell"])],
            [Paragraph("<b>¿Pantalla OK?</b>", st["cell_b"]), Paragraph(f"{_chk(cp == 'SI', 'Sí')}  {_chk(cp == 'NO', 'No')}", st["cell"]),
             Paragraph("<b>Prueba llamada</b>", st["cell_b"]), Paragraph(f"{_chk(cl == 'SI', 'Sí')}  {_chk(cl == 'NO', 'No')}", st["cell"])],
        ]
        s.append(_tabla_grid(t4, [28 * mm, 61 * mm, 30 * mm, 59 * mm]))
        s.append(Spacer(1, 2 * mm))
        s.append(Paragraph(f"<b>Fecha entrega:</b> {_fmt_fecha(datos.get('soporte_fecha_entrega'))}", st["p_left"]))
        s.append(Paragraph("Observaciones finales / Informe Técnico TI:", st["sec"]))
        obs_fin = datos.get("informe_tecnico_ti") or ""
        if datos.get("aplica_descuento") and datos.get("monto_descuento"):
            obs_fin = (obs_fin + f"\n[DESCUENTO EVALUADO: {_fmt_monto(datos.get('monto_descuento'))} — Estado: {datos.get('estado_descuento') or 'PENDIENTE'}]").strip()
        s.append(_caja_texto(obs_fin, st, min_h=16 * mm))

        # Registro fotográfico adjunto (si existen imágenes válidas)
        fotos = [p for p in (datos.get("fotos_paths") or []) if p and os.path.isfile(p)][:4]
        if fotos:
            s.append(Paragraph("REGISTRO FOTOGRÁFICO DE EVIDENCIA", st["sec"]))
            img_cells = []
            for fp in fotos:
                try:
                    im = Image(fp)
                    sc = min(78 * mm / im.imageWidth, 44 * mm / im.imageHeight)
                    im.drawWidth = im.imageWidth * sc
                    im.drawHeight = im.imageHeight * sc
                    img_cells.append(im)
                except Exception:
                    pass
            if img_cells:
                grid_f = []
                for i in range(0, len(img_cells), 2):
                    pair = img_cells[i:i + 2]
                    if len(pair) == 1:
                        pair.append("")
                    grid_f.append(pair)
                ft = Table(grid_f, colWidths=[89 * mm, 89 * mm])
                ft.setStyle(TableStyle([
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("TOPPADDING", (0, 0), (-1, -1), 3),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ]))
                s.append(ft)

        s.append(Paragraph("5. FIRMAS DE RESPONSABILIDAD", st["sec"]))
        s.append(_bloque_firmas_3(
            ["ENTREGA A REPARACIÓN", "RECIBE SISTEMAS", "RECIBE CONFORME"],
            [datos.get("colaborador") or "", datos.get("usuario_registro") or "", datos.get("colaborador") or ""],
            st,
        ))
        return s

    return _build_pdf(build)


# =============================================================================
# 8. FICHA TÉCNICA – REPORTE DE PÉRDIDA O ROBO
# =============================================================================

def generar_ficha_perdida_robo(datos, logo_path=None):
    st = _estilos()

    def build():
        s = []
        s.append(_cabecera_ficha(
            "FICHA TÉCNICA DE CONTROL – REPORTE DE PÉRDIDA O ROBO",
            f"Área de Sistemas – {RAZON_SOCIAL}",
            _fmt_fecha(datos.get("fecha_reporte") or date.today()),
            logo_path, st,
        ))
        s.append(Paragraph("1. DATOS DEL USUARIO Y DEL EQUIPO", st["sec"]))
        t1 = [
            [Paragraph("<b>INFORMACIÓN DEL USUARIO</b>", st["cell_cb"]), Paragraph("<b>INFORMACIÓN DEL EQUIPO</b>", st["cell_cb"])],
            [Paragraph(f"<b>Responsable:</b> {_esc(datos.get('colaborador') or '-')}", st["cell"]),
             Paragraph(f"<b>Tipo de Equipo:</b> {_esc(datos.get('tipo_equipo') or 'CELULAR')}", st["cell"])],
            [Paragraph(f"<b>Área / Cargo:</b> {_esc(datos.get('area') or '-')} / {_esc(datos.get('cargo') or '-')}", st["cell"]),
             Paragraph(f"<b>Marca / Modelo:</b> {_esc(datos.get('marca_modelo') or '-')}", st["cell"])],
            [Paragraph(f"<b>DNI / N° Celular:</b> {_esc(datos.get('dni') or '-')} / {_esc(datos.get('linea_numero') or '-')}", st["cell"]),
             Paragraph(f"<b>IMEI / Serie:</b> {_esc(datos.get('imei_serie') or '-')}", st["cell"])],
        ]
        s.append(_tabla_grid(t1, [89 * mm, 89 * mm], header_bg=GRIS_SUAVE))

        s.append(Paragraph("2. DETALLES DEL INCIDENTE", st["sec"]))
        tipo = (datos.get("tipo") or "").upper()
        s.append(Paragraph(
            f"<b>Tipo de Incidente:</b>  {_chk(tipo == 'PERDIDA', 'Pérdida')}   {_chk(tipo == 'ROBO', 'Robo / Hurto')}<br/>"
            f"<b>Fecha del incidente:</b> {_fmt_fecha(datos.get('fecha_incidente'))}    "
            f"<b>Hora aproximada:</b> {_esc(datos.get('hora_incidente') or '____:____')}<br/>"
            f"<b>Lugar de los hechos:</b> {_esc(datos.get('lugar_hechos') or '-')}",
            st["p_left"],
        ))
        s.append(Paragraph("<b>Breve descripción de los hechos:</b>", st["p_left"]))
        s.append(_caja_texto(datos.get("descripcion_hechos") or "", st, min_h=18 * mm))

        s.append(Paragraph("3. DOCUMENTACIÓN DE RESPALDO (Obligatorio en caso de robo)", st["sec"]))
        den = (datos.get("denuncia_policial") or "").upper()
        s.append(Paragraph(
            f"<b>¿Se presentó denuncia policial?</b>  {_chk(den == 'SI', 'Sí')}   {_chk(den == 'NO', 'No')}   {_chk(den == 'EN_TRAMITE', 'En trámite')}<br/>"
            f"<b>N° de Denuncia / Comisaría:</b> {_esc(datos.get('nro_denuncia_comisaria') or '-')}",
            st["p_left"],
        ))
        s.append(Paragraph("(Nota: Se debe adjuntar una copia física o digital de la denuncia policial a este documento).", st["nota"]))

        s.append(Paragraph("4. ACCIONES DE SEGURIDAD Y TI (Llenado exclusivo por el Área de Sistemas)", st["sec"]))
        bl = (datos.get("bloqueo_linea") or "N/A").upper()
        bi = (datos.get("bloqueo_imei") or "N/A").upper()
        t4 = [
            [Paragraph("<b>ACCIÓN DE MITIGACIÓN</b>", st["cell_cb"]), Paragraph("<b>ESTADO</b>", st["cell_cb"]),
             Paragraph("<b>FECHA / HORA DE EJECUCIÓN</b>", st["cell_cb"]), Paragraph("<b>RESPONSABLE TI</b>", st["cell_cb"])],
            [Paragraph("Bloqueo de línea telefónica", st["cell"]),
             Paragraph(f"{_chk(bl == 'SI', 'Sí')} {_chk(bl == 'NO', 'No')} {_chk(bl not in ('SI', 'NO'), 'N/A')}", st["cell_c"]),
             Paragraph(_esc(datos.get("bloqueo_linea_fecha") or "-"), st["cell_c"]),
             Paragraph(_esc(datos.get("bloqueo_linea_resp") or "-"), st["cell"])],
            [Paragraph("Bloqueo de equipo por IMEI", st["cell"]),
             Paragraph(f"{_chk(bi == 'SI', 'Sí')} {_chk(bi == 'NO', 'No')} {_chk(bi not in ('SI', 'NO'), 'N/A')}", st["cell_c"]),
             Paragraph(_esc(datos.get("bloqueo_imei_fecha") or "-"), st["cell_c"]),
             Paragraph(_esc(datos.get("bloqueo_imei_resp") or "-"), st["cell"])],
        ]
        s.append(_tabla_grid(t4, [48 * mm, 44 * mm, 42 * mm, 44 * mm], header_bg=GRIS_SUAVE))
        if datos.get("gps_ultima_ubicacion"):
            g = datos["gps_ultima_ubicacion"]
            s.append(Spacer(1, 3 * mm))
            s.append(Paragraph("4.1 ÚLTIMA TELEMETRÍA GPS REGISTRADA (MONITOREO TECHDITO)", st["sec"]))
            tg = [
                [Paragraph("<b>Última coordenada</b>", st["cell_b"]), Paragraph(_esc(f"{g.get('lat')}, {g.get('lon')}"), st["cell"]),
                 Paragraph("<b>Fecha / Hora GPS</b>", st["cell_b"]), Paragraph(_esc(g.get("fecha_ubicacion") or "-"), st["cell"])],
                [Paragraph("<b>Batería / Red</b>", st["cell_b"]), Paragraph(_esc(f"{g.get('bateria', '—')}% · {g.get('red') or '-'}"), st["cell"]),
                 Paragraph("<b>Modo Robo App</b>", st["cell_b"]), Paragraph("<b>ACTIVO (cada 20s)</b>" if g.get("alerta") else "Inactivo", st["cell"])],
            ]
            s.append(_tabla_grid(tg, [34 * mm, 55 * mm, 32 * mm, 57 * mm]))
        s.append(Spacer(1, 2 * mm))
        obs_t = datos.get("informe_tecnico_ti") or ""
        if datos.get("aplica_descuento") and datos.get("monto_descuento"):
            obs_t = (obs_t + f"\nDescuento planilla: {_fmt_monto(datos.get('monto_descuento'))} ({datos.get('estado_descuento') or 'PENDIENTE'})").strip()
        s.append(Paragraph(f"<b>Observaciones técnicas:</b> {_esc(obs_t or '-')}", st["p_left"]))

        s.append(Paragraph("5. FIRMAS DE RESPONSABILIDAD Y DECLARACIÓN", st["sec"]))
        s.append(Paragraph(
            f"Al firmar este documento, el usuario declara bajo juramento que la información proporcionada es verdadera "
            f"y asume la responsabilidad según las políticas de asignación de equipos del {RAZON_SOCIAL}.",
            st["p"],
        ))
        s.append(_bloque_firmas_3(
            ["COLABORADOR", "RECIBE SISTEMAS", "RRHH / JEFATURA"],
            [datos.get("colaborador") or "", datos.get("usuario_registro") or "", ""],
            st,
        ))
        return s

    return _build_pdf(build)


# =============================================================================
# 9. FICHA TÉCNICA – ENTREGA Y DEVOLUCIÓN TEMPORAL POR VACACIONES
# =============================================================================

def generar_ficha_vacaciones(datos, logo_path=None):
    st = _estilos()

    def build():
        s = []
        s.append(_cabecera_ficha(
            "FICHA TÉCNICA DE CONTROL – ENTREGA Y DEVOLUCIÓN TEMPORAL DE EQUIPO POR VACACIONES",
            f"Área de Sistemas – {RAZON_SOCIAL}",
            _fmt_fecha(datos.get("fecha_entrega") or date.today()),
            logo_path, st,
        ))
        s.append(Paragraph("1. DATOS DEL COLABORADOR", st["sec"]))
        t1 = [
            [Paragraph("<b>Nombres:</b>", st["cell_b"]), Paragraph(_esc(datos.get("colaborador") or "-"), st["cell"]), "", ""],
            [Paragraph("<b>Área / Cargo:</b>", st["cell_b"]), Paragraph(f"{_esc(datos.get('area') or '-')} / {_esc(datos.get('cargo') or '-')}", st["cell"]), "", ""],
            [Paragraph("<b>DNI:</b>", st["cell_b"]), Paragraph(_esc(datos.get("dni") or "-"), st["cell"]),
             Paragraph("<b>N° Celular:</b>", st["cell_b"]), Paragraph(_esc(datos.get("linea_numero") or "-"), st["cell"])],
        ]
        tb1 = _tabla_grid(t1, [30 * mm, 59 * mm, 28 * mm, 61 * mm])
        tb1.setStyle(TableStyle([("SPAN", (1, 0), (3, 0)), ("SPAN", (1, 1), (3, 1))]))
        s.append(tb1)

        s.append(Paragraph("2. DATOS DEL EQUIPO", st["sec"]))
        tp = (datos.get("tipo") or "CELULAR").upper()
        tipo_chk = f"{_chk(tp == 'CELULAR', 'Celular')}   {_chk(tp == 'TABLET', 'Tablet')}   {_chk(tp not in ('CELULAR', 'TABLET'), 'Otro: ' + tp)}"
        t2 = [
            [Paragraph("<b>Tipo:</b>", st["cell_b"]), Paragraph(tipo_chk, st["cell"])],
            [Paragraph("<b>Marca / Modelo:</b>", st["cell_b"]), Paragraph(_esc(datos.get("marca_modelo") or "-"), st["cell"])],
            [Paragraph("<b>IMEI / Serie:</b>", st["cell_b"]), Paragraph(_esc(datos.get("imei_serie") or "-"), st["cell"])],
            [Paragraph("<b>Accesorios:</b>", st["cell_b"]), Paragraph(_esc(datos.get("accesorios_texto") or "Cargador, Cable, Chip, Funda"), st["cell"])],
        ]
        s.append(_tabla_grid(t2, [34 * mm, 144 * mm]))

        s.append(Paragraph("3. PERIODO DE VACACIONES", st["sec"]))
        t3 = [
            [Paragraph("<b>Inicio:</b>", st["cell_b"]), Paragraph(_fmt_fecha(datos.get("fecha_vac_inicio")), st["cell"]),
             Paragraph("<b>Fin:</b>", st["cell_b"]), Paragraph(_fmt_fecha(datos.get("fecha_vac_fin")), st["cell"])],
            [Paragraph("<b>Entrega a Sistemas:</b>", st["cell_b"]), Paragraph(_fmt_fecha(datos.get("fecha_entrega")), st["cell"]),
             Paragraph("<b>Retorno / Devolución:</b>", st["cell_b"]), Paragraph(_fmt_fecha(datos.get("fecha_devolucion")), st["cell"])],
        ]
        s.append(_tabla_grid(t3, [36 * mm, 53 * mm, 38 * mm, 51 * mm]))

        s.append(Paragraph("4. VERIFICACIÓN DEL ESTADO (AL MOMENTO DE ENTREGA)", st["sec"]))
        cnd = (datos.get("condicion") or "BUEN ESTADO").upper()
        cond_chk = "  ".join([
            _chk("BUEN" in cnd or "NUEVO" in cnd or "USADO" in cnd, "Buen estado"),
            _chk("DAÑ" in cnd or "DAN" in cnd, "Daños visibles"),
            _chk("PANTALLA" in cnd, "Pantalla dañada"),
        ])
        s.append(_tabla_grid([
            [Paragraph(f"<b>Condición:</b> {cond_chk}", st["cell"])],
            [Paragraph(f"<b>Operativo:</b> {_chk('INOPERATIVO' not in cnd, 'Funciona correctamente')}   {_chk('FALLA' in cnd, 'Presenta fallas')}   {_chk('INOPERATIVO' in cnd, 'No enciende')}", st["cell"])],
            [Paragraph(f"<b>Observaciones técnicas:</b><br/>{_esc(datos.get('observaciones') or 'Sin observaciones.')}", st["cell"])],
        ], [178 * mm]))

        s.append(Paragraph("5. FIRMAS DE RESPONSABILIDAD", st["sec"]))
        s.append(_bloque_firmas_3(
            ["ENTREGA EN CUSTODIA", "RECIBE SISTEMAS", "DEVOLUCIÓN DEL EQUIPO"],
            [datos.get("colaborador") or "", datos.get("usuario_registro") or "", datos.get("colaborador") or ""],
            st, con_fecha=True,
        ))
        return s

    return _build_pdf(build)


# =============================================================================
# 10. FICHA TÉCNICA – REPORTE DE INTERVENCIÓN (NO AUTORIZADA)
# =============================================================================

def generar_ficha_intervencion(datos, logo_path=None):
    st = _estilos()

    def build():
        s = []
        s.append(_cabecera_ficha(
            "FICHA TÉCNICA DE CONTROL – REPORTE DE INTERVENCIÓN",
            f"Área de Sistemas – {RAZON_SOCIAL}",
            _fmt_fecha(datos.get("fecha_reporte") or date.today()),
            logo_path, st,
        ))
        s.append(Paragraph("1. DATOS DEL USUARIO Y DEL EQUIPO", st["sec"]))
        t1 = [
            [Paragraph("<b>Responsable:</b>", st["cell_b"]), Paragraph(_esc(datos.get("colaborador") or "-"), st["cell"]),
             Paragraph("<b>Tipo de equipo:</b>", st["cell_b"]), Paragraph(_esc(datos.get("tipo_equipo") or "CELULAR"), st["cell"])],
            [Paragraph("<b>Área / Cargo:</b>", st["cell_b"]), Paragraph(f"{_esc(datos.get('area') or '-')} / {_esc(datos.get('cargo') or '-')}", st["cell"]),
             Paragraph("<b>Marca / Modelo:</b>", st["cell_b"]), Paragraph(_esc(datos.get("marca_modelo") or "-"), st["cell"])],
            [Paragraph("<b>N° Celular:</b>", st["cell_b"]), Paragraph(_esc(datos.get("linea_numero") or "-"), st["cell"]),
             Paragraph("<b>IMEI / Serie:</b>", st["cell_b"]), Paragraph(_esc(datos.get("imei_serie") or "-"), st["cell"])],
        ]
        s.append(_tabla_grid(t1, [28 * mm, 61 * mm, 28 * mm, 61 * mm]))

        s.append(Paragraph("2. DETALLES DE LA INTERVENCIÓN NO AUTORIZADA", st["sec"]))
        s.append(Paragraph(
            f"<b>Tipo de intervención:</b> {_esc(datos.get('intervencion_tipo') or '-')}<br/>"
            f"<b>Fecha detectada:</b> {_fmt_fecha(datos.get('fecha_incidente'))}<br/>"
            f"<b>Lugar donde realizó la intervención:</b> {_esc(datos.get('intervencion_lugar') or datos.get('lugar_hechos') or '-')}",
            st["p_left"],
        ))
        s.append(Paragraph("<b>Descripción del incidente:</b>", st["p_left"]))
        s.append(_caja_texto(datos.get("descripcion_hechos") or "", st, min_h=16 * mm))

        s.append(Paragraph("3. OBSERVACIONES TÉCNICAS DETECTADAS", st["sec"]))
        s.append(_caja_texto(datos.get("informe_tecnico_ti") or "", st, min_h=16 * mm))

        s.append(Paragraph("4. IMPACTO Y RIESGOS ASOCIADOS", st["sec"]))
        imp = set(datos.get("intervencion_impactos") or ["garantia", "repuestos", "exposicion", "politicas"])
        for k, txt in [
            ("garantia", "Pérdida de garantía oficial del dispositivo."),
            ("repuestos", "Posibles fallas futuras por instalación de repuestos no certificados."),
            ("exposicion", "Riesgo de manipulación por terceros y exposición de información."),
            ("politicas", "Incumplimiento de políticas internas de TI (POL-TI-001)."),
        ]:
            s.append(Paragraph(_chk(k in imp, txt), st["p_left"]))

        s.append(Paragraph("5. ACCIONES Y RECOMENDACIONES", st["sec"]))
        acc = set(datos.get("intervencion_acciones") or ["diagnostico", "reemplazo", "historial", "normas"])
        for k, txt in [
            ("diagnostico", "Realizar diagnóstico técnico completo."),
            ("reemplazo", "Evaluar reemplazo o reparación autorizada."),
            ("historial", "Registrar incidencia en historial del colaborador."),
            ("normas", "Reforzar normas de manipulación de equipos corporativos."),
        ]:
            s.append(Paragraph(_chk(k in acc, txt), st["p_left"]))

        s.append(Paragraph("6. FIRMAS DE RESPONSABILIDAD", st["sec"]))
        s.append(_bloque_firmas_3(
            ["COLABORADOR", "RECIBE SISTEMAS", "JEFATURA Y/O RRHH"],
            [datos.get("colaborador") or "", datos.get("usuario_registro") or "", ""],
            st,
        ))
        return s

    return _build_pdf(build)
