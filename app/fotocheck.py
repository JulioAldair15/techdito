# -*- coding: utf-8 -*-
"""
MÓDULO DE FOTOCHECK CORPORATIVO — CONSORCIO ECMAN - RADIAN
==========================================================
Endpoints para:
  - Servir y actualizar la foto carnet (DocumentoEmpleado tipo 4) de cada empleado.
  - Quitar fondo automáticamente a blanco puro (respaldo backend con OpenCV GrabCut
    cuando la segmentación IA en navegador no esté disponible).
  - Consultar datos normalizados para generación individual y por lote (5.4 × 8.5 cm).
"""

import base64
import io
import os
from datetime import datetime

from flask import current_app, jsonify, request, send_file, send_from_directory
from werkzeug.utils import secure_filename

UPLOAD_REL_DIR = os.path.join("uploads", "documentos_empleados")
EXTENSIONES_IMG = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}


def _carpeta_uploads():
    """Devuelve la ruta absoluta a uploads/documentos_empleados en la raíz del proyecto."""
    raiz_proyecto = os.path.abspath(os.path.join(current_app.root_path, os.pardir))
    carpeta = os.path.join(raiz_proyecto, UPLOAD_REL_DIR)
    os.makedirs(carpeta, exist_ok=True)
    return carpeta


def _resolver_ruta_archivo(ruta_db):
    """Resuelve la ruta física de un DocumentoEmpleado tanto relativa a raíz como a app.root_path."""
    if not ruta_db:
        return None
    limpia = ruta_db.replace("\\", "/").lstrip("/")
    raiz_proyecto = os.path.abspath(os.path.join(current_app.root_path, os.pardir))
    candidatos = [
        os.path.abspath(os.path.join(raiz_proyecto, limpia)),
        os.path.abspath(os.path.join(current_app.root_path, limpia)),
        os.path.abspath(ruta_db),
    ]
    for c in candidatos:
        if os.path.isfile(c):
            return c
    return None


def _dividir_nombre_fotocheck(emp):
    """
    Devuelve (linea1, linea2) en mayúsculas para el bloque inferior del fotocheck:
      - Si existen apellidos y nombres por separado: linea1 = apellidos, linea2 = nombres.
      - Si todo viene en nombres (caso común en registros nuevos): divide en 2 líneas
        equilibradas (ej. 2 primeras palabras arriba, resto abajo).
    """
    ap = (emp.apellidos or "").strip()
    nm = (emp.nombres or "").strip()
    if ap and nm:
        return ap.upper(), nm.upper()

    completo = (ap or nm).strip().upper()
    if not completo:
        return "", ""
    partes = [p for p in completo.split() if p]
    if len(partes) <= 1:
        return completo, ""
    if len(partes) == 2:
        return partes[0], partes[1]
    if len(partes) == 3:
        return " ".join(partes[:2]), partes[2]
    # 4 o más palabras: usualmente 2 apellidos + 2 nombres
    corte = 2
    return " ".join(partes[:corte]), " ".join(partes[corte:])


def _decodificar_imagen_entrada():
    """Lee bytes de imagen desde request.files['foto'] o JSON/form 'imagen_base64'."""
    archivo = request.files.get("foto") or request.files.get("archivo")
    if archivo and archivo.filename:
        raw = archivo.read()
        if raw:
            return raw, archivo.filename

    data_json = request.get_json(silent=True) or {}
    b64 = data_json.get("imagen_base64") or request.form.get("imagen_base64") or ""
    if b64:
        if "," in b64:
            b64 = b64.split(",", 1)[1]
        return base64.b64decode(b64), "fotocheck.png"
    return None, None


def _quitar_fondo_opencv_a_blanco(img_bytes, devolver_rgba=False):
    """
    Respaldo backend para quitar fondo:
      1) Si rembg está instalado en el servidor, lo usa (calidad estudio U2Net/ISNet).
      2) Si no, usa OpenCV GrabCut guiado por detección facial (Haar) + limpieza de
         componentes conexos + suavizado de bordes.
    Devuelve PNG RGBA (transparente) si devolver_rgba=True, o sobre blanco puro (#FFFFFF).
    """
    # 1. Intentar rembg si está disponible en el entorno del servidor
    try:
        from rembg import remove as _rembg_remove
        from PIL import Image as _PILImage
        import io as _io

        pil_in = _PILImage.open(_io.BytesIO(img_bytes)).convert("RGBA")
        pil_out = _rembg_remove(pil_in).convert("RGBA")
        if not devolver_rgba:
            fondo = _PILImage.new("RGBA", pil_out.size, (255, 255, 255, 255))
            fondo.alpha_composite(pil_out)
            pil_out = fondo.convert("RGB")
        buf_io = _io.BytesIO()
        pil_out.save(buf_io, format="PNG")
        return buf_io.getvalue()
    except Exception:
        pass

    import cv2
    import numpy as np

    arr = np.frombuffer(img_bytes, dtype=np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError("No se pudo decodificar la imagen.")

    h0, w0 = img.shape[:2]
    max_dim = 900
    if max(h0, w0) > max_dim:
        escala = max_dim / float(max(h0, w0))
        img = cv2.resize(img, (int(w0 * escala), int(h0 * escala)), interpolation=cv2.INTER_AREA)

    h, w = img.shape[:2]

    cara = None
    try:
        casc_path = os.path.join(cv2.data.haarcascades, "haarcascade_frontalface_default.xml")
        if os.path.isfile(casc_path):
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            clf = cv2.CascadeClassifier(casc_path)
            caras = clf.detectMultiScale(gray, scaleFactor=1.08, minNeighbors=4, minSize=(int(w * 0.14), int(h * 0.14)))
            if len(caras) > 0:
                cara = max(caras, key=lambda r: r[2] * r[3])
    except Exception:
        cara = None

    mask = np.full((h, w), cv2.GC_PR_BGD, dtype=np.uint8)
    b_x = max(6, int(w * 0.05))
    b_y = max(6, int(h * 0.05))
    mask[:b_y, :] = cv2.GC_BGD
    mask[:, :b_x] = cv2.GC_BGD
    mask[:, w - b_x:] = cv2.GC_BGD

    if cara is not None:
        fx, fy, fw, fh = [int(v) for v in cara]
        cx = fx + fw // 2
        x1 = max(b_x, int(cx - fw * 1.40))
        x2 = min(w - b_x, int(cx + fw * 1.40))
        y1 = max(b_y, int(fy - fh * 0.52))
        mask[y1:h, x1:x2] = cv2.GC_PR_FGD
        cv2.ellipse(mask, (cx, fy + int(fh * 0.45)), (int(fw * 0.40), int(fh * 0.50)), 0, 0, 360, cv2.GC_FGD, -1)
        torso_y1 = min(h - 1, fy + fh)
        if h > torso_y1:
            mask[torso_y1:h, max(b_x, int(cx - fw * 0.62)):min(w - b_x, int(cx + fw * 0.62))] = cv2.GC_FGD
    else:
        mask[int(h * 0.06):h - 1, int(w * 0.14):int(w * 0.86)] = cv2.GC_PR_FGD
        cv2.ellipse(mask, (w // 2, int(h * 0.40)), (int(w * 0.20), int(h * 0.23)), 0, 0, 360, cv2.GC_FGD, -1)
        mask[int(h * 0.62):h, int(w * 0.28):int(w * 0.72)] = cv2.GC_FGD

    bgd_model = np.zeros((1, 65), np.float64)
    fgd_model = np.zeros((1, 65), np.float64)
    cv2.grabCut(img, mask, None, bgd_model, fgd_model, 6, cv2.GC_INIT_WITH_MASK)

    fg_bin = np.where((mask == cv2.GC_FGD) | (mask == cv2.GC_PR_FGD), 255, 0).astype(np.uint8)

    # Limpieza fuerte: apertura para borrar motas/bordes sueltos + componente conexo mayor + cierre de huecos
    k_open = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
    fg_bin = cv2.morphologyEx(fg_bin, cv2.MORPH_OPEN, k_open, iterations=1)
    num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(fg_bin, connectivity=8)
    if num_labels > 1:
        areas = stats[1:, cv2.CC_STAT_AREA]
        mayor = 1 + int(np.argmax(areas))
        fg_bin = np.where(labels == mayor, 255, 0).astype(np.uint8)

    k_close = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))
    fg_bin = cv2.morphologyEx(fg_bin, cv2.MORPH_CLOSE, k_close, iterations=2)
    # Ligera erosión de 1px para eliminar halo oscuro del fondo
    k_erode = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    fg_bin = cv2.erode(fg_bin, k_erode, iterations=1)
    alpha_u8 = cv2.GaussianBlur(fg_bin, (7, 7), 0)

    if devolver_rgba:
        bgra = cv2.cvtColor(img, cv2.COLOR_BGR2BGRA)
        bgra[:, :, 3] = alpha_u8
        ok, buf = cv2.imencode(".png", bgra)
    else:
        alpha = (alpha_u8.astype(np.float32) / 255.0)[:, :, None]
        blanco = np.full_like(img, 255, dtype=np.float32)
        comp = (img.astype(np.float32) * alpha + blanco * (1.0 - alpha)).clip(0, 255).astype(np.uint8)
        ok, buf = cv2.imencode(".png", comp)

    if not ok:
        raise RuntimeError("No se pudo codificar la imagen resultante.")
    return buf.tobytes()


def registrar_fotocheck(app, db, Empleado, DocumentoEmpleado):
    """Registra rutas de fotocheck y manejo de foto carnet sobre la instancia Flask."""

    @app.route("/uploads/documentos_empleados/<path:filename>", methods=["GET"])
    def servir_documento_empleado(filename):
        carpeta = _carpeta_uploads()
        seguro = os.path.normpath(filename).replace("\\", "/")
        if seguro.startswith("..") or os.path.isabs(seguro):
            return jsonify({"error": "Ruta inválida"}), 400
        return send_from_directory(carpeta, seguro)

    @app.route("/api/empleados/<int:id_empleado>/foto", methods=["GET"])
    def obtener_foto_empleado(id_empleado):
        doc = (
            DocumentoEmpleado.query
            .filter_by(empleado_id=id_empleado, tipo_documento_id=4)
            .order_by(DocumentoEmpleado.fecha_subida.desc())
            .first()
        )
        if not doc or not doc.ruta_archivo:
            return jsonify({"error": "El empleado no tiene foto de perfil"}), 404

        ruta = _resolver_ruta_archivo(doc.ruta_archivo)
        if not ruta:
            return jsonify({"error": "Archivo de foto no encontrado en disco"}), 404

        resp = send_file(ruta)
        resp.headers["Cache-Control"] = "no-store, max-age=0"
        return resp

    @app.route("/api/empleados/<int:id_empleado>/foto", methods=["POST"])
    def guardar_foto_empleado(id_empleado):
        try:
            emp = Empleado.query.get_or_404(id_empleado)
            img_bytes, nombre_orig = _decodificar_imagen_entrada()
            if not img_bytes:
                return jsonify({"success": False, "error": "No se recibió ninguna imagen."}), 400
            if len(img_bytes) > 12 * 1024 * 1024:
                return jsonify({"success": False, "error": "La imagen supera el límite de 12 MB."}), 400

            ext = os.path.splitext(nombre_orig or "foto.png")[1].lower()
            if ext not in EXTENSIONES_IMG:
                ext = ".png"

            ts = datetime.now().strftime("%Y%m%d%H%M%S")
            nombre_seguro = secure_filename(f"emp_{emp.id_empleado}_fotocheck_{ts}{ext}")
            carpeta = _carpeta_uploads()
            ruta_abs = os.path.join(carpeta, nombre_seguro)
            with open(ruta_abs, "wb") as f:
                f.write(img_bytes)

            ruta_rel = os.path.join(UPLOAD_REL_DIR, nombre_seguro).replace("\\", "/")
            nuevo_doc = DocumentoEmpleado(
                empleado_id=emp.id_empleado,
                tipo_documento_id=4,
                ruta_archivo=ruta_rel,
            )
            db.session.add(nuevo_doc)
            db.session.commit()

            return jsonify({
                "success": True,
                "foto_url": f"/{ruta_rel}",
                "foto_api_url": f"/api/empleados/{emp.id_empleado}/foto?v={ts}",
                "mensaje": "Foto carnet guardada en el perfil del empleado.",
            }), 201
        except Exception as e:
            db.session.rollback()
            return jsonify({"success": False, "error": str(e)}), 500

    @app.route("/api/fotocheck/quitar-fondo", methods=["POST"])
    def quitar_fondo_fotocheck():
        try:
            img_bytes, _ = _decodificar_imagen_entrada()
            if not img_bytes:
                return jsonify({"success": False, "error": "No se envió imagen para procesar."}), 400
            if len(img_bytes) > 12 * 1024 * 1024:
                return jsonify({"success": False, "error": "La imagen supera 12 MB."}), 400

            data_json = request.get_json(silent=True) or {}
            devolver_rgba = bool(data_json.get("rgba") or request.form.get("rgba") == "1")
            salida_png = _quitar_fondo_opencv_a_blanco(img_bytes, devolver_rgba=devolver_rgba)
            b64_out = base64.b64encode(salida_png).decode("ascii")
            return jsonify({
                "success": True,
                "imagen_base64": f"data:image/png;base64,{b64_out}",
                "metodo": "servidor",
            }), 200
        except ImportError as e:
            return jsonify({
                "success": False,
                "error": f"OpenCV no disponible en el servidor ({e}). Usa el modo automático del navegador.",
            }), 501
        except Exception as e:
            return jsonify({"success": False, "error": str(e)}), 500

    def _serializar_emp_fotocheck(emp, docs_map):
        l1, l2 = _dividir_nombre_fotocheck(emp)
        doc = docs_map.get(emp.id_empleado)
        tiene_foto = bool(doc and doc.ruta_archivo and _resolver_ruta_archivo(doc.ruta_archivo))
        ts = doc.fecha_subida.strftime("%Y%m%d%H%M%S") if (doc and getattr(doc, "fecha_subida", None)) else "1"
        return {
            "id": emp.id_empleado,
            "nombres_raw": emp.nombres or "",
            "apellidos_raw": emp.apellidos or "",
            "linea1": l1,
            "linea2": l2,
            "cargo": (emp.cargo or "").strip().upper(),
            "dni": (emp.dni or "").strip(),
            "area": (emp.area or "").strip(),
            "sexo": (emp.sexo or "").strip().upper(),
            "estado": (emp.estado or "").strip(),
            "tiene_foto": tiene_foto,
            "foto_url": f"/api/empleados/{emp.id_empleado}/foto?v={ts}" if tiene_foto else None,
        }

    @app.route("/api/fotocheck/empleado/<int:id_empleado>", methods=["GET"])
    def datos_fotocheck_empleado(id_empleado):
        emp = Empleado.query.get_or_404(id_empleado)
        doc = (
            DocumentoEmpleado.query
            .filter_by(empleado_id=id_empleado, tipo_documento_id=4)
            .order_by(DocumentoEmpleado.fecha_subida.desc())
            .first()
        )
        return jsonify(_serializar_emp_fotocheck(emp, {id_empleado: doc} if doc else {})), 200

    @app.route("/api/fotocheck/lote", methods=["POST"])
    def datos_fotocheck_lote():
        body = request.get_json(silent=True) or {}
        ids = body.get("ids") or []
        try:
            ids_int = [int(i) for i in ids if str(i).isdigit()]
        except Exception:
            ids_int = []
        if not ids_int:
            return jsonify({"empleados": []}), 200

        emps = Empleado.query.filter(Empleado.id_empleado.in_(ids_int)).all()
        emp_map = {e.id_empleado: e for e in emps}
        docs = (
            DocumentoEmpleado.query
            .filter(
                DocumentoEmpleado.empleado_id.in_(ids_int),
                DocumentoEmpleado.tipo_documento_id == 4,
            )
            .order_by(DocumentoEmpleado.fecha_subida.desc())
            .all()
        )
        docs_map = {}
        for d in docs:
            if d.empleado_id not in docs_map:
                docs_map[d.empleado_id] = d

        resultado = [
            _serializar_emp_fotocheck(emp_map[i], docs_map)
            for i in ids_int
            if i in emp_map
        ]
        return jsonify({"empleados": resultado}), 200

    return {
        "upload_dir": _carpeta_uploads,
    }
