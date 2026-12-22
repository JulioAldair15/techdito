# -*- coding: utf-8 -*-
"""
ACTUALIZADOR OTA (la app móvil se actualiza sola)
=================================================
La app, al abrir, consulta /api/movil/version. Si el servidor tiene una
versión con versionCode MAYOR al instalado, la app la descarga de
/api/movil/apk/<archivo> y abre la instalación.

Además expone endpoints protegidos (/api/movil/ota/*) consumidos desde el
modal "App OTA" dentro del módulo Gestión de Equipos Móviles para subir el
APK firmado y actualizar version.json directamente desde la web.
"""
import hashlib
import json
import logging
import os
from datetime import datetime

from flask import jsonify, request, send_from_directory, session
from werkzeug.utils import secure_filename

log = logging.getLogger(__name__)


def registrar_actualizador(app, seguridad=None, registrar_evento=None):
    carpeta = os.path.join(app.root_path, "instaladores")
    try:
        os.makedirs(carpeta, exist_ok=True)
    except Exception:
        log.exception("Actualizador: no se pudo preparar la carpeta de instaladores")

    ruta_version = os.path.join(carpeta, "version.json")

    def _sin_version():
        # La app ignora cualquier respuesta con versionCode 0.
        return jsonify({"versionCode": 0}), 200

    def _leer_version_json():
        if not os.path.isfile(ruta_version):
            return {}
        try:
            with open(ruta_version, "r", encoding="utf-8-sig") as f:
                data = json.load(f)
                return data if isinstance(data, dict) else {}
        except Exception:
            log.exception("Actualizador: version.json no se pudo leer")
            return {}

    def _autorizado_ota():
        if "user_id" not in session:
            return False, (jsonify({"success": False, "error": "Sesión expirada. Inicia sesión nuevamente."}), 401)
        if seguridad:
            try:
                from .models import Usuario
                u = Usuario.query.get(session["user_id"])
                if not u:
                    return False, (jsonify({"success": False, "error": "Usuario no válido."}), 401)
                perfil = seguridad["perfil_de_usuario"](u)
                if not perfil or not perfil.get("activo"):
                    return False, (jsonify({"success": False, "error": "Cuenta inactiva."}), 403)
                if perfil.get("es_superadmin"):
                    return True, None
                perms = set(perfil.get("permisos") or [])
                if "equipos_moviles.gestionar" in perms or "seguridad.roles" in perms:
                    return True, None
                rol_cod = (perfil.get("rol_codigo") or "").upper()
                if rol_cod in ("SUPERADMIN", "ADMIN", "ADMINISTRADOR"):
                    return True, None
                return False, (jsonify({"success": False, "error": "No tienes permisos para publicar actualizaciones OTA."}), 403)
            except Exception:
                pass
        return True, None

    def _listar_apks(archivo_actual=""):
        apks = []
        if not os.path.isdir(carpeta):
            return apks
        base = request.host_url.rstrip("/")
        for nombre in os.listdir(carpeta):
            if not nombre.lower().endswith(".apk"):
                continue
            full = os.path.join(carpeta, nombre)
            if not os.path.isfile(full):
                continue
            st = os.stat(full)
            apks.append({
                "nombre": nombre,
                "tamano_bytes": st.st_size,
                "fecha_mod": datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M"),
                "url": base + "/api/movil/apk/" + nombre,
                "es_actual": (nombre == archivo_actual),
            })
        apks.sort(key=lambda x: (not x["es_actual"], x["fecha_mod"]), reverse=False)
        # Mostrar primero el actual y luego los más recientes
        actuales = [a for a in apks if a["es_actual"]]
        otros = sorted([a for a in apks if not a["es_actual"]], key=lambda x: x["fecha_mod"], reverse=True)
        return actuales + otros

    def _payload_estado():
        datos = _leer_version_json()
        try:
            version_code = int(datos.get("versionCode") or 0)
        except (TypeError, ValueError):
            version_code = 0
        archivo = secure_filename(str(datos.get("archivo") or "").strip())
        ruta_apk = os.path.join(carpeta, archivo) if archivo else ""
        existe = bool(archivo and os.path.isfile(ruta_apk))
        tamano = os.path.getsize(ruta_apk) if existe else int(datos.get("tamano_bytes") or 0)
        base = request.host_url.rstrip("/")
        url_apk = (base + "/api/movil/apk/" + archivo) if existe else ""
        activa = bool(version_code > 0 and existe)

        json_publico = (
            {
                "versionCode": version_code,
                "versionName": datos.get("versionName") or "",
                "url": url_apk,
                "notas": datos.get("notas") or "",
                "obligatoria": bool(datos.get("obligatoria", False)),
            }
            if activa
            else {"versionCode": 0}
        )

        return {
            "success": True,
            "activa": activa,
            "versionCode": version_code,
            "versionName": datos.get("versionName") or "",
            "archivo": archivo,
            "archivo_existe": existe,
            "url": url_apk,
            "notas": datos.get("notas") or "",
            "obligatoria": bool(datos.get("obligatoria", False)),
            "tamano_bytes": tamano,
            "sha256": datos.get("sha256") or "",
            "actualizado_en": datos.get("actualizado_en") or "",
            "actualizado_por": datos.get("actualizado_por") or "",
            "apks": _listar_apks(archivo if existe else ""),
            "json_publico": json_publico,
        }

    # -------------------------------------------------------------------------
    # ENDPOINTS PÚBLICOS PARA LA APP ANDROID
    # -------------------------------------------------------------------------
    @app.route("/api/movil/version", methods=["GET"])
    def movil_version():
        datos = _leer_version_json()
        if not datos:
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

    # -------------------------------------------------------------------------
    # ENDPOINTS PROTEGIDOS PARA EL MODAL WEB EN GESTIÓN DE EQUIPOS MÓVILES
    # -------------------------------------------------------------------------
    @app.route("/api/movil/ota/estado", methods=["GET"])
    def movil_ota_estado():
        ok, err = _autorizado_ota()
        if not ok:
            return err
        return jsonify(_payload_estado()), 200

    @app.route("/api/movil/ota/publicar", methods=["POST"])
    def movil_ota_publicar():
        ok, err = _autorizado_ota()
        if not ok:
            return err

        try:
            os.makedirs(carpeta, exist_ok=True)
        except Exception as e:
            return jsonify({"success": False, "error": f"Sin permiso para escribir en app/instaladores: {e}"}), 500

        raw_vc = (request.form.get("versionCode") or "").strip()
        try:
            version_code = int(raw_vc)
            if version_code < 1:
                raise ValueError()
        except ValueError:
            return jsonify({"success": False, "error": "versionCode debe ser un número entero mayor o igual a 1."}), 400

        version_name = (request.form.get("versionName") or "").strip()
        if not version_name:
            return jsonify({"success": False, "error": "Debes indicar el versionName (ej. 1.2)."}), 400

        notas = (request.form.get("notas") or "").strip()
        obligatoria = str(request.form.get("obligatoria") or "0").strip().lower() in ("1", "true", "si", "on")

        apk_file = request.files.get("archivo_apk")
        archivo_existente = secure_filename((request.form.get("archivo_existente") or "").strip())

        archivo_final = ""
        tamano_bytes = 0
        sha256_hex = ""

        if apk_file and apk_file.filename:
            nombre_limpio = secure_filename(apk_file.filename)
            if not nombre_limpio or not nombre_limpio.lower().endswith(".apk"):
                return jsonify({"success": False, "error": "Solo se permiten archivos .apk firmados."}), 400

            # Validar cabecera ZIP (todo APK válido inicia con PK\x03\x04)
            cab = apk_file.stream.read(4)
            apk_file.stream.seek(0)
            if cab != b"PK\x03\x04":
                return jsonify({"success": False, "error": "El archivo seleccionado no es un paquete APK válido."}), 400

            destino_tmp = os.path.join(carpeta, f".tmp_{nombre_limpio}")
            destino = os.path.join(carpeta, nombre_limpio)
            hasher = hashlib.sha256()
            try:
                with open(destino_tmp, "wb") as out:
                    while True:
                        chunk = apk_file.stream.read(1024 * 1024)
                        if not chunk:
                            break
                        out.write(chunk)
                        hasher.update(chunk)
                        tamano_bytes += len(chunk)
                os.replace(destino_tmp, destino)
            except Exception as e:
                try:
                    if os.path.exists(destino_tmp):
                        os.remove(destino_tmp)
                except Exception:
                    pass
                return jsonify({"success": False, "error": f"No se pudo guardar el APK en el servidor: {e}"}), 500

            archivo_final = nombre_limpio
            sha256_hex = hasher.hexdigest()
        elif archivo_existente:
            ruta_ex = os.path.join(carpeta, archivo_existente)
            if not archivo_existente.lower().endswith(".apk") or not os.path.isfile(ruta_ex):
                return jsonify({"success": False, "error": "El APK seleccionado ya no existe en el servidor."}), 404
            archivo_final = archivo_existente
            tamano_bytes = os.path.getsize(ruta_ex)
            hasher = hashlib.sha256()
            with open(ruta_ex, "rb") as f_in:
                for chunk in iter(lambda: f_in.read(1024 * 1024), b""):
                    hasher.update(chunk)
            sha256_hex = hasher.hexdigest()
        else:
            return jsonify({"success": False, "error": "Sube un archivo .apk o selecciona uno ya cargado en el servidor."}), 400

        nuevo_json = {
            "versionCode": version_code,
            "versionName": version_name,
            "archivo": archivo_final,
            "notas": notas,
            "obligatoria": obligatoria,
            "tamano_bytes": tamano_bytes,
            "sha256": sha256_hex,
            "actualizado_en": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "actualizado_por": session.get("user_name") or "",
        }
        tmp_json = ruta_version + ".tmp"
        try:
            with open(tmp_json, "w", encoding="utf-8") as f:
                json.dump(nuevo_json, f, ensure_ascii=False, indent=2)
            os.replace(tmp_json, ruta_version)
        except Exception as e:
            return jsonify({"success": False, "error": f"No se pudo escribir version.json: {e}"}), 500

        if callable(registrar_evento):
            try:
                registrar_evento(
                    user_id=session.get("user_id"),
                    usuario=session.get("user_name"),
                    evento="publicar_app_ota",
                    modulo=f"v{version_name} (code {version_code}) | {archivo_final} | obligatoria={obligatoria}",
                )
            except Exception:
                pass

        return jsonify(_payload_estado()), 200

    @app.route("/api/movil/ota/apk/<path:nombre>", methods=["DELETE"])
    def movil_ota_eliminar_apk(nombre):
        ok, err = _autorizado_ota()
        if not ok:
            return err
        seguro = secure_filename(nombre)
        if not seguro or not seguro.lower().endswith(".apk"):
            return jsonify({"success": False, "error": "Nombre de APK inválido."}), 400
        actual = secure_filename(str(_leer_version_json().get("archivo") or "").strip())
        if seguro == actual:
            return jsonify({"success": False, "error": "No puedes eliminar el APK que está publicado actualmente. Publica o activa otra versión primero."}), 400
        ruta = os.path.join(carpeta, seguro)
        if not os.path.isfile(ruta):
            return jsonify({"success": False, "error": "Archivo no encontrado."}), 404
        try:
            os.remove(ruta)
        except Exception as e:
            return jsonify({"success": False, "error": f"No se pudo eliminar: {e}"}), 500
        return jsonify(_payload_estado()), 200
