# -*- coding: utf-8 -*-
"""
ACTUALIZADOR OTA (la app móvil se actualiza sola)
=================================================
La app, al abrir, consulta /api/movil/version. Si el servidor tiene una
versión con versionCode MAYOR al instalado, la app la descarga de
/api/movil/apk/<archivo> y abre la instalación.

Para publicar una actualización (ver también el LEEME):
  1) En Android Studio genera la APK FIRMADA con tu clave.jks, subiendo
     antes el versionCode (2, 3, 4, ...) en app/build.gradle.kts.
  2) Copia la APK a la carpeta  app/instaladores/  del servidor,
     por ejemplo  techdito-1.1.apk
  3) Edita  app/instaladores/version.json  con los datos de esa versión.
No subas las APK a GitHub (son pesadas): van solo en el servidor.
"""
import json
import logging
import os

from flask import jsonify, request, send_from_directory
from werkzeug.utils import secure_filename

log = logging.getLogger(__name__)


def registrar_actualizador(app):
    carpeta = os.path.join(app.root_path, "instaladores")
    try:
        os.makedirs(carpeta, exist_ok=True)
    except Exception:
        log.exception("Actualizador: no se pudo preparar la carpeta de instaladores")

    def _sin_version():
        # La app ignora cualquier respuesta con versionCode 0.
        return jsonify({"versionCode": 0}), 200

    @app.route("/api/movil/version", methods=["GET"])
    def movil_version():
        ruta = os.path.join(carpeta, "version.json")
        if not os.path.isfile(ruta):
            return _sin_version()
        try:
            with open(ruta, "r", encoding="utf-8-sig") as f:
                datos = json.load(f)
        except Exception:
            log.exception("Actualizador: version.json no se pudo leer")
            return _sin_version()

        try:
            version_code = int(datos.get("versionCode") or 0)
        except (TypeError, ValueError):
            version_code = 0
        archivo = str(datos.get("archivo") or "").strip()
        archivo_seguro = secure_filename(archivo)
        if version_code <= 0 or not archivo_seguro:
            return _sin_version()
        if not os.path.isfile(os.path.join(carpeta, archivo_seguro)):
            log.warning("Actualizador: version.json apunta a '%s' pero el archivo no existe", archivo_seguro)
            return _sin_version()

        base = request.host_url.rstrip("/")
        return jsonify({
            "versionCode": version_code,
            "versionName": datos.get("versionName"),
            "url": base + "/api/movil/apk/" + archivo_seguro,
            "notas": datos.get("notas"),
            "obligatoria": bool(datos.get("obligatoria", False)),
        }), 200

    @app.route("/api/movil/apk/<path:nombre>", methods=["GET"])
    def movil_apk(nombre):
        seguro = secure_filename(nombre)
        if not seguro or not seguro.lower().endswith(".apk"):
            return jsonify({"success": False, "error": "Archivo no válido."}), 400
        if not os.path.isfile(os.path.join(carpeta, seguro)):
            return jsonify({"success": False, "error": "No se encontró el instalador."}), 404
        log.info("Actualizador: entregando %s", seguro)
        return send_from_directory(
            carpeta, seguro,
            mimetype="application/vnd.android.package-archive",
            as_attachment=True,
            download_name=seguro,
        )
