"""
MÓDULO AISLADO: AUTO-LECTURA IA PARA REVALIDACIÓN DE LECTURAS — TECHDITO
========================================================================
- 100% aditivo: NO modifica endpoints existentes de Revalidación, carga CSV,
  app móvil ni el flujo de trabajo de operarios en campo.
- Usa la misma lógica de búsqueda de fotos de `/buscar` (tabla `imagenes`),
  en consulta SQL en bloque + respaldo directo a la carpeta de red si aún no
  corrió el indexador.
- Procesa lotes de 4 a 8 fotos por petición usando Gemini Vision API
  (compatible con el plan gratuito de Google AI Studio sin tarjeta).
- Contrasta lectura de la foto vs. `matriz_validacion.lectura` (CSV) para
  separar automáticamente COINCIDENCIAS de DISCREPANCIAS.
- Protección estricta de campo: solo envía a revisión manual (`POR MODIFICAR`)
  registros que sigan en `PENDIENTE` (nunca pisa órdenes `DESCARGADO`,
  `VALIDADO`, `MODIFICADO` o `RECHAZADO` trabajadas por operarios de campo).
"""

from __future__ import annotations

import base64
import datetime as dt
import io
import json
import os
import re
import time
from io import BytesIO
from pathlib import Path
from typing import Any

import requests
from flask import jsonify, request, send_file, session
from sqlalchemy import text

try:
    from PIL import Image, ImageOps
    HAS_PIL = True
except Exception:
    HAS_PIL = False

try:
    import openpyxl
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter
    HAS_OPENPYXL = True
except Exception:
    HAS_OPENPYXL = False


BASE_LECTURAS_UNC = r"\\192.168.1.201\images\lecturas"
BASE_IMAGE_PUBLIC_URL = "http://200.233.44.171/app_oraclesedalib/public/storage/images/lecturas"
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp"}
ESTADOS_PROTEGIDOS_CAMPO = frozenset({"DESCARGADO", "VALIDADO", "POR MODIFICAR", "MODIFICADO", "RECHAZADO"})

# Caché breve en memoria de listado de carpetas UNC (evita escanear red 5,000 veces)
_DIR_CACHE: dict[str, tuple[float, dict[str, list[str]]]] = {}
_DIR_CACHE_TTL = 180.0


PROMPT_LOTE_IA = """Eres un auditor experto de lecturas de medidores de agua potable (SEDALIB, Perú).
Vas a recibir VARIAS fotografías agrupadas por ID_MATRIZ (cada registro puede tener 1 o 2 fotos).

REGLAS CRÍTICAS POR CADA ID_MATRIZ:
1. Analiza TODAS las fotos de ese ID_MATRIZ y prioriza la foto donde SÍ se vea el medidor (ignora fotos de fachada/puerta si otra foto del mismo ID_MATRIZ muestra el medidor).
2. Clasifica `tipo_foto`:
   - "medidor_mecanico": odómetro con rodillos numéricos.
   - "medidor_digital": medidor ultrasónico/electrónico con pantalla LCD (ej. series KA26...).
   - "fachada": solo se ve casa, puerta o calle (ninguna foto muestra el medidor).
   - "caja_cerrada_o_tapada": caja cerrada, inundada o cubierta de barro/tierra sin dígitos visibles.
   - "ilegible": hay medidor pero está borroso, muy oscuro, con reflejo, cortado o la pantalla LCD muestra test de segmentos ("8888" / "88888888").
   - "otro": otro caso.
3. Las fotos pueden estar ROTADAS o DE CABEZA (180°). Oriéntalas mentalmente al derecho antes de leer y marca `rotada: true` si estaba invertida/girada.

4. MEDIDOR MECÁNICO (MUY IMPORTANTE — COLORES DE FONDO):
   - En la mayoría de medidores, los metros cúbicos ENTEROS son los 4 o 5 rodillos de la IZQUIERDA con **FONDO BLANCO y NÚMEROS NEGROS** (y en otros modelos, **FONDO NEGRO con NÚMEROS BLANCOS**).
   - Los dígitos de la DERECHA que tienen **FONDO ROJO** o **NÚMEROS ROJOS** (o están enmarcados en rojo después de la coma) son DECIMALES (litros) y **NO PERTENECEN A LA LECTURA ENTERA**.
   - **PROHIBIDO** incluir dígitos con fondo rojo o letras rojas dentro de `lectura_entera_m3` o `digitos_negros`.
   - `digitos_negros`: SOLO los dígitos enteros (fondo blanco/letras negras, o fondo negro/letras blancas), ej. "01102" o "00479".
   - `digitos_rojos`: SOLO los dígitos con fondo rojo o letras rojas (decimales), ej. "4" o "56".
   - `lectura_entera_m3`: número entero SIN ceros a la izquierda obtenido ÚNICAMENTE de `digitos_negros` (ej. 1102, 479).
   - `lectura_completa`: enteros + punto + decimales rojos (ej. "1102.4", "479.56").
   - Si el último dígito entero está a medio girar entre dos números, toma el menor y anótalo en `observacion`.

5. MEDIDOR DIGITAL / ULTRASÓNICO LCD (ej. KA26... — MUY IMPORTANTE EL PUNTO DECIMAL):
   - Lee el volumen acumulado en **m³** (NO el caudal en **m³/h**, que suele mostrar 0.000 m³/h).
   - **CUIDADO CON EL PUNTO DECIMAL:** Estos medidores SIEMPRE muestran **3 decimales** después del punto (aunque la foto esté de cabeza y el punto se vea pequeño).
   - Ejemplos CORRECTOS:
     * `5.369 m³` -> `lectura_entera_m3: 5`, `lectura_completa: "5.369"` (NUNCA devuelvas 5369).
     * `150.070 m³` -> `lectura_entera_m3: 150`, `lectura_completa: "150.070"` (NUNCA devuelvas 150070).
     * `3.854 m³` -> `lectura_entera_m3: 3`, `lectura_completa: "3.854"`.
   - Si la pantalla muestra todos los dígitos como `8888` o `88888888` (test de pantalla), NO es una lectura: marca `tipo_foto: "ilegible"` y deja `lectura_entera_m3: null`.

6. `nro_medidor`: serie impresa en el cuerpo/tapa del medidor (ej. "DA23126825", "KA26091732", "E17M267687") si es legible; si no, null.
7. Si es `fachada`, `caja_cerrada_o_tapada` o `ilegible`, deja `lectura_entera_m3` y `lectura_completa` en null. NO inventes dígitos.
8. En `archivo_elegido` devuelve el nombre exacto del archivo de la foto de donde leíste el medidor (o el primero si no hay medidor).

Devuelve ÚNICAMENTE un arreglo JSON válido con UN objeto por cada `id_matriz` recibido, con exactamente estas claves:
id_matriz (entero), archivo_elegido (string), tipo_foto, nro_medidor, lectura_entera_m3 (entero o null), lectura_completa (string o null), digitos_negros (string o null), digitos_rojos (string o null), rotada (boolean), confianza ("alta"|"media"|"baja"), observacion (string o null)."""


RESPONSE_SCHEMA_LOTE: dict[str, Any] = {
    "type": "ARRAY",
    "items": {
        "type": "OBJECT",
        "properties": {
            "id_matriz": {"type": "INTEGER"},
            "archivo_elegido": {"type": "STRING", "nullable": True},
            "tipo_foto": {
                "type": "STRING",
                "enum": [
                    "medidor_mecanico",
                    "medidor_digital",
                    "fachada",
                    "caja_cerrada_o_tapada",
                    "ilegible",
                    "otro",
                ],
            },
            "nro_medidor": {"type": "STRING", "nullable": True},
            "lectura_entera_m3": {"type": "INTEGER", "nullable": True},
            "lectura_completa": {"type": "STRING", "nullable": True},
            "digitos_negros": {"type": "STRING", "nullable": True},
            "digitos_rojos": {"type": "STRING", "nullable": True},
            "rotada": {"type": "BOOLEAN"},
            "confianza": {"type": "STRING", "enum": ["alta", "media", "baja"]},
            "observacion": {"type": "STRING", "nullable": True},
        },
        "required": [
            "id_matriz",
            "archivo_elegido",
            "tipo_foto",
            "nro_medidor",
            "lectura_entera_m3",
            "lectura_completa",
            "digitos_negros",
            "digitos_rojos",
            "rotada",
            "confianza",
            "observacion",
        ],
    },
}


def _extraer_yyyymm(feclec: str | None, periodo: str | None) -> str:
    """Extrae YYYYMM desde feclec ('DD/MM/YYYY' o 'YYYY-MM-DD') o periodo ('202612')."""
    if feclec:
        txt = str(feclec).strip().split(" ")[0]
        partes = re.split(r"[-/]", txt)
        if len(partes) >= 3:
            if len(partes[0]) == 4 and partes[0].isdigit():
                return f"{partes[0]}{partes[1].zfill(2)}"
            if len(partes[2]) == 4 and partes[2].isdigit():
                return f"{partes[2]}{partes[1].zfill(2)}"
    if periodo:
        digs = re.sub(r"\D", "", str(periodo))
        if len(digs) >= 6:
            return digs[:6]
    return ""


def _parse_entero_lectura(valor: Any) -> int | None:
    """Normaliza una lectura del CSV ('00479', '479', '479.0') a entero m³."""
    if valor is None:
        return None
    txt = str(valor).strip()
    if not txt or txt == "-":
        return None
    txt_norm = txt.replace(",", ".")
    try:
        if "." in txt_norm:
            return int(float(txt_norm))
        return int(txt_norm)
    except ValueError:
        m = re.match(r"^\s*(\d+)", txt_norm)
        return int(m.group(1)) if m else None


def _escanear_carpeta_unc_cache(yyyymm: str, ciclo: str) -> dict[str, list[str]]:
    """Indexa en memoria (TTL 3 min) los archivos de \\\\192.168.1.201\\images\\lecturas\\YYYYMM\\CICLO."""
    ciclo_clean = re.sub(r"\D", "", str(ciclo or "")).lstrip("0") or str(ciclo or "").strip()
    if not yyyymm or not ciclo_clean:
        return {}
    key = f"{yyyymm}/{ciclo_clean}"
    now = time.time()
    cached = _DIR_CACHE.get(key)
    if cached and (now - cached[0]) < _DIR_CACHE_TTL:
        return cached[1]

    carpeta_path = Path(BASE_LECTURAS_UNC) / yyyymm / ciclo_clean
    mapa: dict[str, list[str]] = {}
    try:
        if carpeta_path.is_dir():
            for entry in os.scandir(carpeta_path):
                if not entry.is_file():
                    continue
                ext = os.path.splitext(entry.name)[1].lower()
                if ext not in IMAGE_EXTS:
                    continue
                prefix = entry.name.split("_", 1)[0]
                if prefix.isdigit():
                    mapa.setdefault(prefix.zfill(11), []).append(entry.name)
            for k in mapa:
                mapa[k].sort()
    except OSError:
        mapa = {}

    _DIR_CACHE[key] = (now, mapa)
    return mapa


def _buscar_fotos_lote(db, Imagen, registros) -> dict[int, list[dict[str, str]]]:
    """
    Replica la lógica exacta de `/buscar` en una sola consulta SQL en bloque sobre `imagenes`,
    filtrando por el mes YYYYMM de cada registro, con fallback directo a carpeta UNC si el
    indexador aún no ha corrido para ese mes/ciclo.
    Devuelve: { id_matriz: [ {carpeta, archivo, url_local, url_publica}, ... ] }
    """
    codigos = set()
    for r in registros:
        cod = (r.clicodfac or "").strip()
        if not cod:
            continue
        cod_z = cod.zfill(11)
        codigos.add(cod)
        codigos.add(cod_z)
        codigos.add(cod_z.lstrip("0"))

    fotos_por_suministro: dict[str, list[tuple[str, str]]] = {}
    if codigos:
        # Consulta en bloques de 500 para evitar límite de parámetros IN en MySQL
        lista_codigos = list(codigos)
        for i in range(0, len(lista_codigos), 500):
            chunk = lista_codigos[i : i + 500]
            imgs = (
                db.session.query(
                    Imagen.suministro,
                    Imagen.carpeta,
                    Imagen.filename,
                    Imagen.leyenda,
                    Imagen.origen,
                )
                .filter(Imagen.suministro.in_(chunk))
                .all()
            )
            for sum_val, carpeta, filename, leyenda, origen in imgs:
                if not carpeta or not filename:
                    continue
                carpeta_norm = str(carpeta).replace("\\", "/").strip("/")
                # Acepta tanto "202612/7" (indexador actual) como "202612" (legado), igual que /buscar
                es_lectura = (
                    (origen or "").strip().lower() == "lecturas"
                    or " - " in (leyenda or "")
                    or bool(re.match(r"^\d{6}(/|$)", carpeta_norm))
                )
                if not es_lectura:
                    continue

                if carpeta_norm.isdigit() and len(carpeta_norm) == 6:
                    match = re.search(r"_C(\d+)_", filename)
                    carpeta_rel = f"{carpeta_norm}/{match.group(1)}" if match else carpeta_norm
                else:
                    carpeta_rel = carpeta_norm

                clave_sum = (sum_val or "").strip().zfill(11)
                fotos_por_suministro.setdefault(clave_sum, []).append((carpeta_rel, filename))

    resultado: dict[int, list[dict[str, str]]] = {}
    for r in registros:
        cod_z = (r.clicodfac or "").strip().zfill(11) if r.clicodfac else ""
        yyyymm = _extraer_yyyymm(r.feclec, r.periodo)
        candidatas = fotos_por_suministro.get(cod_z, [])

        filtradas: list[tuple[str, str]] = []
        if candidatas:
            if yyyymm:
                filtradas = [(c, f) for c, f in candidatas if c.startswith(yyyymm)]
            if not filtradas:
                # Si no coincide exactamente el mes, solo usar si no había filtro de mes
                if not yyyymm:
                    filtradas = list(candidatas)

        # Fallback directo a carpeta UNC si todavía no corrió indexador-lecturas.py
        if not filtradas and cod_z and yyyymm and r.ciclo:
            ciclo_clean = re.sub(r"\D", "", str(r.ciclo)).lstrip("0") or str(r.ciclo).strip()
            mapa_unc = _escanear_carpeta_unc_cache(yyyymm, ciclo_clean)
            archivos_unc = mapa_unc.get(cod_z, [])
            if archivos_unc:
                carpeta_rel = f"{yyyymm}/{ciclo_clean}"
                filtradas = [(carpeta_rel, fn) for fn in archivos_unc]

        # Eliminar duplicados manteniendo orden
        vistas = set()
        items: list[dict[str, str]] = []
        for carpeta_rel, filename in sorted(filtradas, key=lambda x: x[1]):
            par = (carpeta_rel, filename)
            if par in vistas:
                continue
            vistas.add(par)
            carpeta_url = carpeta_rel.replace("\\", "/")
            items.append({
                "carpeta": carpeta_url,
                "archivo": filename,
                "url_local": f"/imagen/{carpeta_url}/{filename}",
                "url_publica": f"{BASE_IMAGE_PUBLIC_URL}/{carpeta_url}/{filename}",
            })
        resultado[r.id_matriz] = items

    return resultado


def _leer_imagen_bytes(carpeta_url: str, archivo: str) -> bytes | None:
    """Lee la foto desde la red local UNC (en Windows) o desde el servidor HTTP de almacenamiento."""
    if os.name == "nt":
        sub_win = carpeta_url.replace("/", os.sep)
        ruta_unc = os.path.join(BASE_LECTURAS_UNC, sub_win, archivo)
        try:
            if os.path.isfile(ruta_unc):
                with open(ruta_unc, "rb") as fh:
                    return fh.read()
        except OSError:
            pass

    url = f"{BASE_IMAGE_PUBLIC_URL}/{carpeta_url}/{archivo}"
    for intento in range(2):
        try:
            resp = requests.get(url, timeout=20)
            if resp.status_code == 200 and resp.content:
                return resp.content
        except requests.RequestException:
            if intento == 0:
                time.sleep(0.8)
    return None


def _optimizar_imagen_b64(raw: bytes, max_side: int = 1280) -> tuple[str, str]:
    """Reduce peso para envío rápido por API preservando nitidez de dígitos del medidor."""
    if HAS_PIL:
        try:
            with Image.open(io.BytesIO(raw)) as im:
                im = ImageOps.exif_transpose(im)
                w, h = im.size
                if max(w, h) > max_side or len(raw) > 350_000:
                    if max(w, h) > max_side:
                        im.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
                    if im.mode != "RGB":
                        im = im.convert("RGB")
                    buf = io.BytesIO()
                    im.save(buf, format="JPEG", quality=86, optimize=True)
                    return base64.b64encode(buf.getvalue()).decode("ascii"), "image/jpeg"
        except Exception:
            pass
    return base64.b64encode(raw).decode("ascii"), "image/jpeg"


def _extraer_json_texto(raw_text: str) -> Any:
    """Extrae arreglo/objeto JSON incluso si Gemma lo envuelve en ```json ... ```."""
    txt = (raw_text or "").strip()
    if txt.startswith("```"):
        txt = re.sub(r"^```[a-zA-Z]*\s*", "", txt)
        txt = re.sub(r"\s*```$", "", txt)
    try:
        return json.loads(txt)
    except json.JSONDecodeError:
        m = re.search(r"(\[.*\]|\{.*\})", txt, re.DOTALL)
        if m:
            return json.loads(m.group(1))
        raise


def _llamar_gemini_lote(
    api_key: str,
    model: str,
    items_lote: list[dict[str, Any]],
    timeout: int = 90,
) -> tuple[list[dict[str, Any]] | None, dict[str, Any]]:
    """
    Envía un lote de 1..8 registros (con sus fotos) en UNA sola petición a Gemini API.
    Retorna (resultados_parsed, info_meta_o_error).
    """
    parts: list[dict[str, Any]] = [{"text": PROMPT_LOTE_IA}]
    for item in items_lote:
        id_m = item["id_matriz"]
        fotos = item["fotos_payload"]  # [(archivo, b64, mime), ...]
        parts.append({
            "text": (
                f"\n--- REGISTRO id_matriz={id_m} | suministro={item['suministro']} | "
                f"total_fotos={len(fotos)} ---"
            )
        })
        for idx, (archivo, b64, mime) in enumerate(fotos, 1):
            parts.append({"text": f"Foto {idx}/{len(fotos)} de id_matriz={id_m} (archivo: {archivo}):"})
            parts.append({"inline_data": {"mime_type": mime, "data": b64}})

    gen_config: dict[str, Any] = {"temperature": 0.0}
    es_gemma = "gemma" in model.lower()
    if not es_gemma:
        gen_config["responseMimeType"] = "application/json"
        gen_config["responseSchema"] = RESPONSE_SCHEMA_LOTE
        if "2.5" in model:
            gen_config["thinkingConfig"] = {"thinkingBudget": 0}

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    headers = {
        "Content-Type": "application/json",
        "x-goog-api-key": api_key,
    }
    payload = {
        "contents": [{"parts": parts}],
        "generationConfig": gen_config,
    }

    try:
        resp = requests.post(url, headers=headers, json=payload, timeout=timeout)
    except requests.RequestException as exc:
        return None, {
            "retryable": True,
            "retry_after_sec": 8,
            "error": f"Error temporal de conexión con Gemini API: {exc}",
            "status": 0,
        }

    if resp.status_code == 429:
        retry_after = 15
        hdr = resp.headers.get("Retry-After")
        if hdr and hdr.isdigit():
            retry_after = max(5, min(90, int(hdr)))
        else:
            m_sec = re.search(r"retry in (\d+(?:\.\d+)?)s", resp.text, re.IGNORECASE)
            if m_sec:
                retry_after = max(5, min(90, int(float(m_sec.group(1))) + 2))
        return None, {
            "rate_limited": True,
            "retryable": True,
            "retry_after_sec": retry_after,
            "status": 429,
            "error": f"Límite gratuito alcanzado (HTTP 429). Esperando {retry_after}s...",
            "detail": resp.text[:350],
        }

    if resp.status_code in (500, 502, 503, 504):
        return None, {
            "retryable": True,
            "retry_after_sec": 10,
            "status": resp.status_code,
            "error": f"Servidor Gemini con alta demanda (HTTP {resp.status_code}). Reintentando...",
            "detail": resp.text[:300],
        }

    if resp.status_code in (400, 401, 403, 404):
        return None, {
            "fatal": True,
            "status": resp.status_code,
            "error": f"Error de API Key o modelo (HTTP {resp.status_code}): {resp.text[:300]}",
        }

    if resp.status_code != 200:
        return None, {
            "retryable": True,
            "retry_after_sec": 10,
            "status": resp.status_code,
            "error": f"Error temporal de Gemini (HTTP {resp.status_code}): {resp.text[:250]}",
        }

    try:
        data = resp.json()
        candidates = data.get("candidates") or []
        if not candidates:
            return None, {"error": f"Gemini no devolvió candidatos: {str(data)[:250]}", "status": 200}
        c_parts = (candidates[0].get("content") or {}).get("parts") or []
        raw_text = "".join(p.get("text", "") for p in c_parts if "text" in p).strip()
        parsed = _extraer_json_texto(raw_text)
        if isinstance(parsed, dict):
            parsed = [parsed]
        if not isinstance(parsed, list):
            return None, {"error": "La respuesta IA no fue un listado JSON válido.", "status": 200}
        usage = data.get("usageMetadata") or {}
        return parsed, {
            "prompt_tokens": int(usage.get("promptTokenCount") or 0),
            "output_tokens": int(usage.get("candidatesTokenCount") or 0),
        }
    except Exception as exc:
        return None, {"error": f"No se pudo interpretar la respuesta de IA: {exc}", "status": 200}


def _evaluar_comparacion(lectura_csv_raw: Any, lectura_ia_m3: int | None, tipo_foto: str) -> tuple[str, int | None]:
    """Compara lectura de foto IA vs lectura original del CSV."""
    if tipo_foto in ("fachada", "caja_cerrada_o_tapada", "ilegible") or lectura_ia_m3 is None:
        return "SIN_LECTURA_FOTO", None
    csv_int = _parse_entero_lectura(lectura_csv_raw)
    if csv_int is None:
        return "DISCREPANCIA", None
    diff = lectura_ia_m3 - csv_int
    if diff == 0:
        return "COINCIDE", 0
    return "DISCREPANCIA", diff


def registrar_revalidacion_ia(app, db, MatrizValidacion, Imagen):
    """Registra la tabla aislada y los endpoints `/api/revalidacion_ia/*` en la app Flask."""

    class RevalidacionIAResultado(db.Model):
        __tablename__ = "revalidacion_ia_resultado"
        __table_args__ = {"extend_existing": True}

        id_ia = db.Column(db.Integer, primary_key=True, autoincrement=True)
        id_matriz = db.Column(db.Integer, unique=True, nullable=False, index=True)
        clicodfac = db.Column(db.String(50), nullable=True, index=True)
        tipo_foto = db.Column(db.String(40), nullable=True)
        nro_medidor_ia = db.Column(db.String(60), nullable=True)
        lectura_ia_m3 = db.Column(db.Integer, nullable=True)
        lectura_ia_completa = db.Column(db.String(40), nullable=True)
        digitos_negros = db.Column(db.String(30), nullable=True)
        digitos_rojos = db.Column(db.String(30), nullable=True)
        rotada = db.Column(db.Boolean, default=False)
        confianza = db.Column(db.String(20), nullable=True)
        observacion_ia = db.Column(db.String(300), nullable=True)
        carpeta_foto = db.Column(db.String(120), nullable=True)
        archivo_foto = db.Column(db.String(255), nullable=True)
        url_foto = db.Column(db.String(400), nullable=True)
        resultado = db.Column(db.String(30), default="PENDIENTE", index=True)
        diferencia_m3 = db.Column(db.Integer, nullable=True)
        modelo_ia = db.Column(db.String(60), nullable=True)
        enviado_revision = db.Column(db.Boolean, default=False)
        fecha_analisis = db.Column(db.DateTime, nullable=True)
        usuario_analisis = db.Column(db.String(120), nullable=True)
        error_detalle = db.Column(db.String(300), nullable=True)

    _tabla_verificada = {"ok": False}

    def _asegurar_tabla():
        if _tabla_verificada["ok"]:
            return
        try:
            RevalidacionIAResultado.__table__.create(bind=db.engine, checkfirst=True)
            _tabla_verificada["ok"] = True
        except Exception as exc:
            app.logger.warning(f"[REVALIDACION_IA] No se pudo verificar/crear tabla: {exc}")

    def _query_matriz_filtrada(args_dict):
        fecha_html = (args_dict.get("fecha") or "").strip()
        periodo = (args_dict.get("periodo") or "").strip()
        ciclo = (args_dict.get("ciclo") or "").strip()
        operario = (args_dict.get("operario") or "").strip()
        estado_campo = (args_dict.get("estado_campo") or "").strip().upper()

        q = MatrizValidacion.query
        if fecha_html:
            try:
                fecha_db = dt.datetime.strptime(fecha_html, "%Y-%m-%d").strftime("%d/%m/%Y")
                q = q.filter(MatrizValidacion.feclec == fecha_db)
            except ValueError:
                q = q.filter(MatrizValidacion.feclec == fecha_html)
        if periodo and periodo != "TODOS":
            q = q.filter(MatrizValidacion.periodo == periodo)
        if ciclo and ciclo != "TODOS":
            q = q.filter(MatrizValidacion.ciclo == ciclo)
        if operario and operario != "TODOS":
            q = q.filter(MatrizValidacion.operador == operario)
        if estado_campo and estado_campo != "TODOS":
            q = q.filter(MatrizValidacion.estado == estado_campo)
        return q.order_by(MatrizValidacion.id_matriz.asc())

    def _serializar_fila(r, ia, fotos_lista):
        estado_campo = (r.estado or "PENDIENTE").upper()
        protegido_campo = estado_campo in ESTADOS_PROTEGIDOS_CAMPO
        foto_principal = fotos_lista[0] if fotos_lista else None
        if ia and ia.archivo_foto and fotos_lista:
            match_f = next((f for f in fotos_lista if f["archivo"] == ia.archivo_foto), None)
            if match_f:
                foto_principal = match_f

        return {
            "id_matriz": r.id_matriz,
            "suministro": r.clicodfac or "",
            "ciclo": r.ciclo or "",
            "carga": r.carga or "",
            "periodo": r.periodo or "",
            "feclec": r.feclec or "",
            "operador": r.operador or "",
            "medcodygo": r.medcodygo or "",
            "lectura_csv": r.lectura or "",
            "estado_campo": estado_campo,
            "protegido_campo": protegido_campo,
            "nueva_lect_campo": r.nueva_lect or "",
            "fotos": fotos_lista,
            "total_fotos": len(fotos_lista),
            "url_foto": (foto_principal["url_local"] if foto_principal else (ia.url_foto if ia else "")),
            "url_foto_publica": (foto_principal["url_publica"] if foto_principal else ""),
            "archivo_foto": (ia.archivo_foto if ia and ia.archivo_foto else (foto_principal["archivo"] if foto_principal else "")),
            "analizado": ia is not None and ia.resultado != "ERROR",
            "resultado": ia.resultado if ia else ("PENDIENTE_IA" if fotos_lista else "SIN_FOTO"),
            "tipo_foto": ia.tipo_foto if ia else "",
            "nro_medidor_ia": ia.nro_medidor_ia if ia else "",
            "lectura_ia_m3": ia.lectura_ia_m3 if ia else None,
            "lectura_ia_completa": ia.lectura_ia_completa if ia else "",
            "digitos_negros": ia.digitos_negros if ia else "",
            "digitos_rojos": ia.digitos_rojos if ia else "",
            "rotada": bool(ia.rotada) if ia else False,
            "confianza": ia.confianza if ia else "",
            "observacion_ia": ia.observacion_ia if ia else "",
            "diferencia_m3": ia.diferencia_m3 if ia else None,
            "modelo_ia": ia.modelo_ia if ia else "",
            "enviado_revision": bool(ia.enviado_revision) if ia else False,
            "error_detalle": ia.error_detalle if ia else "",
        }

    # ------------------------------------------------------------------
    # 1. FILTROS DISPONIBLES EN MATRIZ_VALIDACION
    # ------------------------------------------------------------------
    @app.route("/api/revalidacion_ia/filtros", methods=["GET"])
    def rev_ia_filtros():
        _asegurar_tabla()
        try:
            periodos = [
                p[0]
                for p in db.session.query(MatrizValidacion.periodo)
                .filter(MatrizValidacion.periodo.isnot(None), MatrizValidacion.periodo != "")
                .distinct()
                .all()
            ]
            ciclos = [
                c[0]
                for c in db.session.query(MatrizValidacion.ciclo)
                .filter(MatrizValidacion.ciclo.isnot(None), MatrizValidacion.ciclo != "")
                .distinct()
                .all()
            ]
            operarios = [
                o[0]
                for o in db.session.query(MatrizValidacion.operador)
                .filter(MatrizValidacion.operador.isnot(None), MatrizValidacion.operador != "")
                .distinct()
                .all()
            ]
            fechas_raw = [
                f[0]
                for f in db.session.query(MatrizValidacion.feclec)
                .filter(MatrizValidacion.feclec.isnot(None), MatrizValidacion.feclec != "")
                .distinct()
                .all()
            ]

            # Ordenar fechas más recientes primero
            def _fecha_key(txt):
                for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y"):
                    try:
                        return dt.datetime.strptime(txt.strip().split(" ")[0], fmt)
                    except ValueError:
                        continue
                return dt.datetime(1900, 1, 1)

            fechas_ord = sorted(set(fechas_raw), key=_fecha_key, reverse=True)[:45]
            return jsonify({
                "success": True,
                "periodos": sorted(set(periodos), reverse=True),
                "ciclos": sorted(set(ciclos), key=lambda x: (int(re.sub(r"\D", "", x) or 0), x)),
                "operarios": sorted(set(operarios)),
                "fechas": fechas_ord,
                "tiene_api_key_servidor": bool(os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")),
            })
        except Exception as exc:
            app.logger.exception(f"[REVALIDACION_IA] Error cargando filtros: {exc}")
            return jsonify({"success": False, "error": str(exc)}), 500

    # ------------------------------------------------------------------
    # 1B. LISTAR MODELOS DISPONIBLES PARA LA API KEY ACTUAL
    # ------------------------------------------------------------------
    @app.route("/api/revalidacion_ia/modelos", methods=["POST"])
    def rev_ia_modelos():
        data = request.get_json(silent=True) or {}
        api_key = (data.get("api_key") or "").strip() or os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or ""
        if not api_key:
            return jsonify({"success": False, "error": "Ingresa tu API Key primero."}), 400
        try:
            resp = requests.get(
                "https://generativelanguage.googleapis.com/v1beta/models",
                headers={"x-goog-api-key": api_key},
                timeout=15,
            )
            if resp.status_code != 200:
                return jsonify({"success": False, "error": f"HTTP {resp.status_code}: {resp.text[:250]}"}), 400
            modelos = []
            for m in (resp.json().get("models") or []):
                methods = m.get("supportedGenerationMethods") or []
                if "generateContent" not in methods:
                    continue
                name = (m.get("name") or "").replace("models/", "")
                if any(k in name.lower() for k in ("gemini-", "gemma-3")):
                    if any(skip in name.lower() for skip in ("embedding", "aqa", "imagen", "veo", "tts", "audio", "robotics")):
                        continue
                    modelos.append({
                        "id": name,
                        "label": m.get("displayName") or name,
                    })
            return jsonify({"success": True, "modelos": modelos})
        except requests.RequestException as exc:
            return jsonify({"success": False, "error": f"Error consultando modelos: {exc}"}), 502

    # ------------------------------------------------------------------
    # 2. CARGAR LOTE DE MATRIZ + FOTOS (Misma lógica de /buscar en batch)
    # ------------------------------------------------------------------
    @app.route("/api/revalidacion_ia/lote", methods=["GET"])
    def rev_ia_cargar_lote():
        _asegurar_tabla()
        try:
            limite = min(3000, max(50, request.args.get("limite", 1500, type=int)))
            filtro_ia = (request.args.get("filtro_ia") or "TODOS").strip().upper()

            q = _query_matriz_filtrada(request.args)
            total_en_bd = q.count()
            registros = q.limit(limite).all()

            ids = [r.id_matriz for r in registros]
            ia_map: dict[int, Any] = {}
            if ids:
                for i in range(0, len(ids), 500):
                    chunk = ids[i : i + 500]
                    for row in RevalidacionIAResultado.query.filter(RevalidacionIAResultado.id_matriz.in_(chunk)).all():
                        ia_map[row.id_matriz] = row

            fotos_map = _buscar_fotos_lote(db, Imagen, registros)

            todas_filas = []
            kpis = {
                "total": len(registros),
                "total_en_bd": total_en_bd,
                "con_foto": 0,
                "sin_foto": 0,
                "pendientes_ia": 0,
                "coinciden": 0,
                "discrepancias": 0,
                "sin_lectura_foto": 0,
                "errores": 0,
                "enviados_revision": 0,
            }

            for r in registros:
                ia = ia_map.get(r.id_matriz)
                fotos = fotos_map.get(r.id_matriz, [])
                fila = _serializar_fila(r, ia, fotos)
                if fila["total_fotos"] > 0:
                    kpis["con_foto"] += 1
                else:
                    kpis["sin_foto"] += 1

                res = fila["resultado"]
                if res == "PENDIENTE_IA":
                    kpis["pendientes_ia"] += 1
                elif res == "COINCIDE":
                    kpis["coinciden"] += 1
                elif res == "DISCREPANCIA":
                    kpis["discrepancias"] += 1
                elif res == "SIN_LECTURA_FOTO":
                    kpis["sin_lectura_foto"] += 1
                elif res == "ERROR":
                    kpis["errores"] += 1

                if fila["enviado_revision"]:
                    kpis["enviados_revision"] += 1

                if filtro_ia == "TODOS" or res == filtro_ia:
                    todas_filas.append(fila)

            return jsonify({
                "success": True,
                "kpis": kpis,
                "filas": todas_filas,
                "truncado": total_en_bd > limite,
            })
        except Exception as exc:
            app.logger.exception(f"[REVALIDACION_IA] Error cargando lote: {exc}")
            return jsonify({"success": False, "error": str(exc)}), 500

    # ------------------------------------------------------------------
    # 3. PROCESAR UN MINI-LOTE (4-8 REGISTROS) CON GEMINI VISION API
    # ------------------------------------------------------------------
    @app.route("/api/revalidacion_ia/procesar_lote", methods=["POST"])
    def rev_ia_procesar_lote():
        _asegurar_tabla()
        data = request.get_json(silent=True) or {}
        ids = data.get("ids") or []
        api_key = (data.get("api_key") or "").strip() or os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or ""
        model = (data.get("model") or "gemini-3.5-flash-lite").strip()
        auto_enviar_pendientes = bool(data.get("auto_enviar_pendientes", False))

        if not api_key:
            return jsonify({
                "success": False,
                "fatal": True,
                "error": "Ingresa tu API Key gratuita de Google AI Studio (aistudio.google.com/apikey).",
            }), 400

        if not ids or not isinstance(ids, list):
            return jsonify({"success": False, "error": "No se enviaron registros a procesar."}), 400

        # Máximo 8 registros por llamada para mantener alta precisión visual
        ids_clean = [int(x) for x in ids[:8] if str(x).isdigit()]
        registros = MatrizValidacion.query.filter(MatrizValidacion.id_matriz.in_(ids_clean)).all()
        reg_by_id = {r.id_matriz: r for r in registros}
        registros_ord = [reg_by_id[i] for i in ids_clean if i in reg_by_id]

        fotos_map = _buscar_fotos_lote(db, Imagen, registros_ord)
        ahora = dt.datetime.now()
        usuario_actual = session.get("user_name") or session.get("user") or "Gabinete"

        # Separar registros con foto disponible vs sin foto vs error temporal de descarga
        items_para_ia: list[dict[str, Any]] = []
        sin_foto_regs = []
        error_descarga_regs = []

        for r in registros_ord:
            fotos = fotos_map.get(r.id_matriz, [])
            if not fotos:
                sin_foto_regs.append(r)
                continue

            fotos_payload = []
            # Enviamos hasta 2 fotos del suministro (ej. por si _0 es fachada y _1 es el medidor)
            for f in fotos[:2]:
                raw = _leer_imagen_bytes(f["carpeta"], f["archivo"])
                if raw:
                    b64, mime = _optimizar_imagen_b64(raw)
                    fotos_payload.append((f["archivo"], b64, mime))

            if not fotos_payload:
                error_descarga_regs.append((r, fotos))
            else:
                items_para_ia.append({
                    "id_matriz": r.id_matriz,
                    "suministro": r.clicodfac or "",
                    "registro": r,
                    "fotos": fotos,
                    "fotos_payload": fotos_payload,
                })

        # Guardar los SIN_FOTO y los errores temporales de descarga en la tabla IA
        actualizados_out = []
        for r in sin_foto_regs:
            ia = RevalidacionIAResultado.query.filter_by(id_matriz=r.id_matriz).first()
            if not ia:
                ia = RevalidacionIAResultado(id_matriz=r.id_matriz)
                db.session.add(ia)
            ia.clicodfac = r.clicodfac
            ia.resultado = "SIN_FOTO"
            ia.tipo_foto = ""
            ia.observacion_ia = "No se encontró fotografía para este suministro/mes."
            ia.modelo_ia = model
            ia.fecha_analisis = ahora
            ia.usuario_analisis = usuario_actual
            ia.error_detalle = None
            actualizados_out.append((r, ia, []))

        for r, fotos in error_descarga_regs:
            ia = RevalidacionIAResultado.query.filter_by(id_matriz=r.id_matriz).first()
            if not ia:
                ia = RevalidacionIAResultado(id_matriz=r.id_matriz)
                db.session.add(ia)
            ia.clicodfac = r.clicodfac
            ia.resultado = "ERROR"
            ia.observacion_ia = "No se pudo descargar la foto desde el servidor (reintentar)."
            ia.error_detalle = "Timeout o error HTTP descargando imagen"
            ia.modelo_ia = model
            ia.fecha_analisis = ahora
            ia.usuario_analisis = usuario_actual
            actualizados_out.append((r, ia, fotos))

        meta_api: dict[str, Any] = {}
        enviados_auto = 0
        protegidos_auto = 0

        if items_para_ia:
            parsed_list, meta_api = _llamar_gemini_lote(api_key=api_key, model=model, items_lote=items_para_ia)
            if parsed_list is None:
                db.session.commit()  # Al menos guardamos los SIN_FOTO / ERROR descarga
                is_retryable = bool(meta_api.get("retryable") or meta_api.get("rate_limited"))
                http_code = 429 if meta_api.get("rate_limited") else (503 if is_retryable else 502)
                return jsonify({
                    "success": False,
                    "rate_limited": bool(meta_api.get("rate_limited")),
                    "retryable": is_retryable,
                    "retry_after_sec": meta_api.get("retry_after_sec", 10),
                    "fatal": bool(meta_api.get("fatal")),
                    "error": meta_api.get("error", "Error consultando Gemini API."),
                }), http_code

            # Indexar respuesta por id_matriz
            by_id_parsed: dict[int, dict[str, Any]] = {}
            for obj in parsed_list:
                if not isinstance(obj, dict):
                    continue
                try:
                    k = int(obj.get("id_matriz"))
                    by_id_parsed[k] = obj
                except (TypeError, ValueError):
                    continue

            # Si el modelo devolvió el mismo largo pero sin id_matriz correcto, emparejar posicionalmente
            if len(by_id_parsed) < len(items_para_ia) and len(parsed_list) == len(items_para_ia):
                for item, obj in zip(items_para_ia, parsed_list):
                    if item["id_matriz"] not in by_id_parsed and isinstance(obj, dict):
                        by_id_parsed[item["id_matriz"]] = obj

            for item in items_para_ia:
                r = item["registro"]
                fotos = item["fotos"]
                res_obj = by_id_parsed.get(r.id_matriz)

                ia = RevalidacionIAResultado.query.filter_by(id_matriz=r.id_matriz).first()
                if not ia:
                    ia = RevalidacionIAResultado(id_matriz=r.id_matriz)
                    db.session.add(ia)

                ia.clicodfac = r.clicodfac
                ia.modelo_ia = model
                ia.fecha_analisis = ahora
                ia.usuario_analisis = usuario_actual

                if not res_obj:
                    ia.resultado = "ERROR"
                    ia.error_detalle = "El modelo no devolvió resultado para este registro."
                    actualizados_out.append((r, ia, fotos))
                    continue

                tipo_foto = str(res_obj.get("tipo_foto") or "").strip()
                lect_entera = res_obj.get("lectura_entera_m3")
                if lect_entera is not None and not isinstance(lect_entera, int):
                    lect_entera = _parse_entero_lectura(lect_entera)
                negros = str(res_obj.get("digitos_negros") or "").strip() or None
                rojos = str(res_obj.get("digitos_rojos") or "").strip() or None
                nro_med = str(res_obj.get("nro_medidor") or "").strip() or None
                lect_comp = str(res_obj.get("lectura_completa") or "").strip() or None
                obs = str(res_obj.get("observacion") or "").strip() or None

                # Salvaguarda 1: si lectura_completa tiene punto o coma decimal ("5.369", "150.070", "1102.4"),
                # la lectura entera SIEMPRE es la parte anterior al separador decimal.
                if lect_comp and ("." in lect_comp or "," in lect_comp):
                    parte_ent = re.split(r"[.,]", lect_comp, maxsplit=1)[0]
                    parte_ent_dig = re.sub(r"\D", "", parte_ent)
                    if parte_ent_dig:
                        lect_entera = int(parte_ent_dig)

                # Salvaguarda 2: en mecánicos, si digitos_negros es limpio y distinto por haber pegado rojos,
                # priorizar digitos_negros como entero.
                if tipo_foto == "medidor_mecanico" and negros:
                    negros_dig = re.sub(r"\D", "", negros)
                    if negros_dig and (lect_entera is None or (rojos and str(lect_entera).endswith(re.sub(r"\D", "", rojos)) and len(str(lect_entera)) > len(negros_dig.lstrip("0") or "0"))):
                        lect_entera = int(negros_dig)

                if lect_entera is None and negros and negros.isdigit():
                    lect_entera = int(negros)

                # Salvaguarda 3: descartar pantallas LCD en test de segmentos (8888 / 88888888)
                if tipo_foto == "medidor_digital" and lect_entera is not None:
                    s_ent = str(lect_entera)
                    if len(s_ent) >= 4 and set(s_ent) == {"8"}:
                        tipo_foto = "ilegible"
                        lect_entera = None
                        lect_comp = None
                        obs = "Pantalla LCD en modo test de segmentos (8888)."

                conf = str(res_obj.get("confianza") or "media").strip().lower()
                if conf not in ("alta", "media", "baja"):
                    conf = "media"

                archivo_elegido = str(res_obj.get("archivo_elegido") or "").strip()
                foto_match = next((f for f in fotos if f["archivo"] == archivo_elegido), None) or fotos[0]

                estado_comp, diff_m3 = _evaluar_comparacion(r.lectura, lect_entera, tipo_foto)

                ia.tipo_foto = tipo_foto
                ia.nro_medidor_ia = nro_med
                ia.lectura_ia_m3 = lect_entera
                ia.lectura_ia_completa = lect_comp
                ia.digitos_negros = negros
                ia.digitos_rojos = rojos
                ia.rotada = bool(res_obj.get("rotada", False))
                ia.confianza = conf
                ia.observacion_ia = (obs or "")[:290] or None
                ia.carpeta_foto = foto_match["carpeta"]
                ia.archivo_foto = foto_match["archivo"]
                ia.url_foto = foto_match["url_local"]
                ia.resultado = estado_comp
                ia.diferencia_m3 = diff_m3
                ia.error_detalle = None

                # Envío automático opcional SOLO si el usuario lo activó Y el registro sigue PENDIENTE
                if auto_enviar_pendientes and estado_comp == "DISCREPANCIA" and lect_entera is not None:
                    estado_campo = (r.estado or "PENDIENTE").upper()
                    if estado_campo == "PENDIENTE":
                        r.nueva_lect = str(lect_entera)
                        if nro_med and not r.nuevo_med:
                            r.nuevo_med = nro_med
                        nota_obs = f"DISCREPANCIA IA (CSV:{r.lectura or '-'} vs FOTO:{lect_entera})"
                        r.nueva_obs = nota_obs[:98]
                        r.estado = "POR MODIFICAR"
                        ia.enviado_revision = True
                        enviados_auto += 1
                    else:
                        protegidos_auto += 1

                actualizados_out.append((r, ia, fotos))

        db.session.commit()

        filas_resp = [_serializar_fila(r, ia, fotos) for r, ia, fotos in actualizados_out]
        return jsonify({
            "success": True,
            "filas": filas_resp,
            "enviados_auto": enviados_auto,
            "protegidos_auto": protegidos_auto,
            "usage": meta_api,
        })

    # ------------------------------------------------------------------
    # 4. EDITAR MANUALMENTE LA LECTURA DIGITADA EN LA TABLA IA
    # ------------------------------------------------------------------
    @app.route("/api/revalidacion_ia/actualizar_manual", methods=["POST"])
    def rev_ia_actualizar_manual():
        _asegurar_tabla()
        data = request.get_json(silent=True) or {}
        id_matriz = data.get("id_matriz")
        if not id_matriz:
            return jsonify({"success": False, "error": "Falta id_matriz."}), 400

        r = MatrizValidacion.query.get(int(id_matriz))
        if not r:
            return jsonify({"success": False, "error": "Registro no encontrado."}), 404

        ia = RevalidacionIAResultado.query.filter_by(id_matriz=r.id_matriz).first()
        if not ia:
            ia = RevalidacionIAResultado(id_matriz=r.id_matriz, clicodfac=r.clicodfac)
            db.session.add(ia)

        lect_raw = data.get("lectura_ia_m3")
        lect_int = _parse_entero_lectura(lect_raw) if str(lect_raw or "").strip() != "" else None
        nro_med = str(data.get("nro_medidor_ia") or "").strip() or None
        obs = str(data.get("observacion_ia") or "").strip() or None

        ia.lectura_ia_m3 = lect_int
        if lect_int is not None:
            ia.lectura_ia_completa = str(lect_int)
        if nro_med is not None:
            ia.nro_medidor_ia = nro_med
        if obs is not None:
            ia.observacion_ia = obs[:290]
        ia.confianza = "alta"
        ia.resultado, ia.diferencia_m3 = _evaluar_comparacion(r.lectura, lect_int, ia.tipo_foto or "medidor_mecanico")
        ia.fecha_analisis = dt.datetime.now()
        ia.usuario_analisis = session.get("user_name") or session.get("user") or "Gabinete"
        db.session.commit()

        fotos_map = _buscar_fotos_lote(db, Imagen, [r])
        return jsonify({
            "success": True,
            "fila": _serializar_fila(r, ia, fotos_map.get(r.id_matriz, [])),
        })

    # ------------------------------------------------------------------
    # 5. ENVIAR DISCREPANCIAS A REVISIÓN MANUAL (PROTEGIENDO CAMPO)
    # ------------------------------------------------------------------
    @app.route("/api/revalidacion_ia/enviar_revision", methods=["POST"])
    def rev_ia_enviar_revision():
        """
        Pasa los registros seleccionados a `POR MODIFICAR` en `matriz_validacion`
        para que entren a la bandeja de revisión manual de gabinete.
        REGLA DE SEGURIDAD: SOLO toca registros en estado `PENDIENTE`.
        Nunca sobreescribe registros que ya estén en el celular (`DESCARGADO`)
        o ya trabajados en campo (`VALIDADO`, `POR MODIFICAR`, `MODIFICADO`, `RECHAZADO`).
        """
        _asegurar_tabla()
        data = request.get_json(silent=True) or {}
        ids = [int(x) for x in (data.get("ids") or []) if str(x).isdigit()]
        if not ids:
            return jsonify({"success": False, "error": "No se seleccionaron registros."}), 400

        registros = MatrizValidacion.query.filter(MatrizValidacion.id_matriz.in_(ids)).all()
        ia_rows = RevalidacionIAResultado.query.filter(RevalidacionIAResultado.id_matriz.in_(ids)).all()
        ia_map = {x.id_matriz: x for x in ia_rows}

        enviados = 0
        protegidos = 0
        omitidos_sin_lectura = 0

        for r in registros:
            ia = ia_map.get(r.id_matriz)
            estado_campo = (r.estado or "PENDIENTE").upper()
            if estado_campo != "PENDIENTE":
                protegidos += 1
                continue
            if not ia:
                omitidos_sin_lectura += 1
                continue

            if ia.lectura_ia_m3 is not None:
                r.nueva_lect = str(ia.lectura_ia_m3)
                nota = f"DISCREPANCIA IA (CSV:{r.lectura or '-'} vs FOTO:{ia.lectura_ia_m3})"
            else:
                nota = f"REVISAR FOTO IA ({ia.tipo_foto or ia.resultado})"

            if ia.nro_medidor_ia and not r.nuevo_med:
                r.nuevo_med = ia.nro_medidor_ia
            r.nueva_obs = nota[:98]
            r.estado = "POR MODIFICAR"
            ia.enviado_revision = True
            enviados += 1

        db.session.commit()

        partes = [f"Se enviaron {enviados} registro(s) a Revisión Manual (POR MODIFICAR)."]
        if protegidos:
            partes.append(f"{protegidos} omitido(s) por protección de campo (ya descargados o validados).")
        if omitidos_sin_lectura:
            partes.append(f"{omitidos_sin_lectura} sin análisis IA previo.")

        return jsonify({
            "success": True,
            "enviados": enviados,
            "protegidos": protegidos,
            "mensaje": " ".join(partes),
        })

    # ------------------------------------------------------------------
    # 6. EXPORTAR REPORTE EXCEL DE AUDITORÍA / DISCREPANCIAS IA
    # ------------------------------------------------------------------
    @app.route("/api/revalidacion_ia/exportar_excel", methods=["GET"])
    def rev_ia_exportar_excel():
        _asegurar_tabla()
        if not HAS_OPENPYXL:
            return jsonify({"success": False, "error": "openpyxl no está instalado en el servidor."}), 500

        filtro_ia = (request.args.get("filtro_ia") or "TODOS").strip().upper()
        registros = _query_matriz_filtrada(request.args).all()
        ids = [r.id_matriz for r in registros]
        ia_map = {}
        for i in range(0, len(ids), 500):
            chunk = ids[i : i + 500]
            for row in RevalidacionIAResultado.query.filter(RevalidacionIAResultado.id_matriz.in_(chunk)).all():
                ia_map[row.id_matriz] = row

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Discrepancias_IA"

        headers = [
            ("Suministro", 15),
            ("Ciclo", 8),
            ("Carga", 10),
            ("Periodo", 10),
            ("Fecha Lectura", 13),
            ("Operario", 26),
            ("Estado Campo", 15),
            ("Medidor CSV", 15),
            ("Lectura CSV", 13),
            ("Tipo Foto IA", 18),
            ("Medidor IA", 15),
            ("Lectura IA (m³)", 15),
            ("Lectura Completa IA", 18),
            ("Diferencia (m³)", 15),
            ("Resultado IA", 18),
            ("Confianza", 11),
            ("Enviado a Revisión", 18),
            ("Observación IA", 36),
            ("Archivo Foto", 30),
        ]
        ws.append([h for h, _ in headers])

        h_fill = PatternFill("solid", fgColor="0F172A")
        h_font = Font(color="FFFFFF", bold=True)
        ok_fill = PatternFill("solid", fgColor="DCFCE7")
        disc_fill = PatternFill("solid", fgColor="FEE2E2")
        warn_fill = PatternFill("solid", fgColor="FEF3C7")
        border = Border(
            left=Side(style="thin", color="CBD5E1"),
            right=Side(style="thin", color="CBD5E1"),
            top=Side(style="thin", color="CBD5E1"),
            bottom=Side(style="thin", color="CBD5E1"),
        )

        for idx, (_, width) in enumerate(headers, 1):
            c = ws.cell(row=1, column=idx)
            c.fill = h_fill
            c.font = h_font
            c.alignment = Alignment(horizontal="center", vertical="center")
            c.border = border
            ws.column_dimensions[get_column_letter(idx)].width = width

        row_num = 2
        for r in registros:
            ia = ia_map.get(r.id_matriz)
            res = ia.resultado if ia else "PENDIENTE_IA"
            if filtro_ia != "TODOS" and res != filtro_ia:
                continue

            ws.append([
                r.clicodfac or "",
                r.ciclo or "",
                r.carga or "",
                r.periodo or "",
                r.feclec or "",
                r.operador or "",
                r.estado or "PENDIENTE",
                r.medcodygo or "",
                r.lectura or "",
                ia.tipo_foto if ia else "",
                ia.nro_medidor_ia if ia else "",
                ia.lectura_ia_m3 if ia else None,
                ia.lectura_ia_completa if ia else "",
                ia.diferencia_m3 if ia else None,
                res,
                ia.confianza if ia else "",
                "SÍ" if (ia and ia.enviado_revision) else "NO",
                ia.observacion_ia if ia else "",
                ia.archivo_foto if ia else "",
            ])
            for c_i in range(1, len(headers) + 1):
                ws.cell(row=row_num, column=c_i).border = border
            res_cell = ws.cell(row=row_num, column=15)
            if res == "COINCIDE":
                res_cell.fill = ok_fill
            elif res == "DISCREPANCIA":
                res_cell.fill = disc_fill
            elif res in ("SIN_LECTURA_FOTO", "SIN_FOTO", "ERROR"):
                res_cell.fill = warn_fill
            row_num += 1

        ws.freeze_panes = "A2"
        ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{max(1, row_num - 1)}"

        out = BytesIO()
        wb.save(out)
        out.seek(0)
        stamp = dt.datetime.now().strftime("%Y%m%d_%H%M")
        return send_file(
            out,
            download_name=f"AutoLectura_IA_Revalidacion_{stamp}.xlsx",
            as_attachment=True,
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )

    return RevalidacionIAResultado
