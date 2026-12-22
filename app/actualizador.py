# -*- coding: utf-8 -*-
"""
ACTUALIZADOR OTA (la app móvil se actualiza sola)
=================================================
Soporta dos canales simultáneos en app/instaladores/version.json:
  1) Canal GENERAL (para todos los usuarios de la app).
  2) Canal DIRIGIDO / PILOTO (envío único a 1 o varios usuarios seleccionados).

Cómo resuelve GET /api/movil/version:
  - Si la app envía identificación del usuario (query params ?user_id=, ?user=,
    ?id_empleado=, ?dni= o headers X-User-Id, X-User-Name, X-Empleado-Id, X-Dni)
    y coincide con la lista de usuarios seleccionados en el canal DIRIGIDO,
    recibe la versión dirigida (si existe y tiene APK válido).
  - En cualquier otro caso recibe la versión del canal GENERAL (o versionCode: 0
    si solo existe una versión dirigida para usuarios específicos).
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
        return jsonify({"versionCode": 0}), 200

    def _leer_config():
        """Lee version.json normalizando formato legado (plano) y formato nuevo (general + dirigida + catalogo_apks)."""
        vacio = {"general": None, "dirigida": None, "catalogo_apks": {}}
        if not os.path.isfile(ruta_version):
            return vacio
        try:
            with open(ruta_version, "r", encoding="utf-8-sig") as f:
                raw = json.load(f)
            if not isinstance(raw, dict):
                return vacio
        except Exception:
            log.exception("Actualizador: version.json no se pudo leer")
            return vacio

        # Compatibilidad con version.json plano antiguo
        if "general" not in raw and "dirigida" not in raw:
            if raw.get("versionCode") or raw.get("archivo"):
                cat = {}
                arch = secure_filename(str(raw.get("archivo") or "").strip())
                if arch:
                    cat[arch] = {
                        "versionCode": int(raw.get("versionCode") or 0),
                        "versionName": str(raw.get("versionName") or ""),
                        "notas": str(raw.get("notas") or ""),
                        "obligatoria": bool(raw.get("obligatoria", False)),
                    }
                return {"general": raw, "dirigida": None, "catalogo_apks": cat}
            return vacio

        gen = raw.get("general") if isinstance(raw.get("general"), dict) else None
        dirg = raw.get("dirigida") if isinstance(raw.get("dirigida"), dict) else None
        cat = raw.get("catalogo_apks") if isinstance(raw.get("catalogo_apks"), dict) else {}
        for c in (gen, dirg):
            if isinstance(c, dict):
                arch = secure_filename(str(c.get("archivo") or "").strip())
                if arch and arch not in cat:
                    cat[arch] = {
                        "versionCode": int(c.get("versionCode") or 0),
                        "versionName": str(c.get("versionName") or ""),
                        "notas": str(c.get("notas") or ""),
                        "obligatoria": bool(c.get("obligatoria", False)),
                    }
        return {"general": gen, "dirigida": dirg, "catalogo_apks": cat}

    def _guardar_config(cfg):
        os.makedirs(carpeta, exist_ok=True)
        gen = cfg.get("general") or {}
        cat = cfg.get("catalogo_apks") if isinstance(cfg.get("catalogo_apks"), dict) else {}
        salida = {
            "versionCode": gen.get("versionCode", 0),
            "versionName": gen.get("versionName", ""),
            "archivo": gen.get("archivo", ""),
            "notas": gen.get("notas", ""),
            "obligatoria": bool(gen.get("obligatoria", False)),
            "general": cfg.get("general"),
            "dirigida": cfg.get("dirigida"),
            "catalogo_apks": cat,
        }
        tmp_json = ruta_version + ".tmp"
        with open(tmp_json, "w", encoding="utf-8") as f:
            json.dump(salida, f, ensure_ascii=False, indent=2)
        os.replace(tmp_json, ruta_version)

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

    def _canal_info(canal):
        if not isinstance(canal, dict):
            return None
        try:
            vc = int(canal.get("versionCode") or 0)
        except (TypeError, ValueError):
            vc = 0
        archivo = secure_filename(str(canal.get("archivo") or "").strip())
        ruta_apk = os.path.join(carpeta, archivo) if archivo else ""
        existe = bool(archivo and os.path.isfile(ruta_apk))
        tamano = os.path.getsize(ruta_apk) if existe else int(canal.get("tamano_bytes") or 0)
        base = request.host_url.rstrip("/")
        url_apk = (base + "/api/movil/apk/" + archivo) if existe else ""
        activa = bool(vc > 0 and existe)
        destinatarios = canal.get("destinatarios") if isinstance(canal.get("destinatarios"), list) else []
        return {
            "activa": activa,
            "versionCode": vc,
            "versionName": str(canal.get("versionName") or ""),
            "archivo": archivo,
            "archivo_existe": existe,
            "url": url_apk,
            "notas": str(canal.get("notas") or ""),
            "obligatoria": bool(canal.get("obligatoria", False)),
            "tamano_bytes": tamano,
            "sha256": str(canal.get("sha256") or ""),
            "actualizado_en": str(canal.get("actualizado_en") or ""),
            "actualizado_por": str(canal.get("actualizado_por") or ""),
            "envio_id": str(canal.get("envio_id") or ""),
            "forzar_reinstalacion": bool(canal.get("forzar_reinstalacion", False)),
            "destinatarios": destinatarios,
        }

    def _respuesta_publica_de(info):
        if not info or not info.get("activa"):
            return {"versionCode": 0}
        resp = {
            "versionCode": info["versionCode"],
            "versionName": info["versionName"],
            "url": info["url"],
            "notas": info["notas"],
            "obligatoria": bool(info["obligatoria"]),
        }
        if info.get("forzar_reinstalacion") and info.get("envio_id"):
            resp["forzarReinstalacion"] = True
            resp["envioId"] = info["envio_id"]
        return resp

    def _coincide_destinatario(destinatarios, uid_str, uname_low, emp_str, dni_str):
        if not destinatarios:
            return False
        if not any([uid_str, uname_low, emp_str, dni_str]):
            return False
        for d in destinatarios:
            if not isinstance(d, dict):
                continue
            if uid_str and str(d.get("id_usuario") or "").strip() == uid_str:
                return True
            if uname_low and str(d.get("user") or "").strip().lower() == uname_low:
                return True
            if emp_str and str(d.get("id_empleado") or "").strip() == emp_str:
                return True
            if dni_str and str(d.get("dni") or "").strip() == dni_str:
                return True
        return False

    def _listar_usuarios_app():
        """Catálogo de usuarios de la app (con datos de colaborador y teléfono para envío dirigido)."""
        try:
            from .models import Empleado, Usuario
            usuarios = Usuario.query.order_by(Usuario.user.asc()).all()
            emp_ids = [u.id_empleado for u in usuarios if u.id_empleado]
            emps = (
                {e.id_empleado: e for e in Empleado.query.filter(Empleado.id_empleado.in_(set(emp_ids))).all()}
                if emp_ids else {}
            )
            lista = []
            for u in usuarios:
                emp = emps.get(u.id_empleado) if u.id_empleado else None
                if emp and (emp.estado or "").strip().upper() == "CESADO":
                    continue
                nombre = emp.nombre_completo if emp else (u.user or f"Usuario {u.id_usuario}")
                lista.append({
                    "id_usuario": u.id_usuario,
                    "user": (u.user or "").strip(),
                    "rol": (u.rol or "").strip(),
                    "tipousu": (u.tipousu or "").strip(),
                    "id_empleado": u.id_empleado,
                    "nombre": nombre,
                    "dni": (emp.dni or "").strip() if emp else "",
                    "area": (emp.area or "").strip() if emp else "",
                    "telefono": (emp.telefono or "").strip() if emp else "",
                })
            lista.sort(key=lambda x: ((x["nombre"] or "").upper(), (x["user"] or "").upper()))
            return lista
        except Exception:
            log.exception("Actualizador: no se pudo listar usuarios de la app")
            return []

    def _listar_apks(archivos_activos=None, catalogo_apks=None):
        activos = set(archivos_activos or [])
        cat = catalogo_apks if isinstance(catalogo_apks, dict) else {}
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
            meta = cat.get(nombre) if isinstance(cat.get(nombre), dict) else {}
            apks.append({
                "nombre": nombre,
                "tamano_bytes": st.st_size,
                "fecha_mod": datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M"),
                "url": base + "/api/movil/apk/" + nombre,
                "es_actual": (nombre in activos),
                "versionCode": int(meta.get("versionCode") or 0),
                "versionName": str(meta.get("versionName") or ""),
                "notas": str(meta.get("notas") or ""),
                "obligatoria": bool(meta.get("obligatoria", False)),
            })
        actuales = [a for a in apks if a["es_actual"]]
        otros = sorted([a for a in apks if not a["es_actual"]], key=lambda x: x["fecha_mod"], reverse=True)
        return actuales + otros

    def _payload_estado(incluir_usuarios=False):
        cfg = _leer_config()
        gen = _canal_info(cfg.get("general"))
        dirg = _canal_info(cfg.get("dirigida"))

        archivos_en_uso = []
        if gen and gen["activa"]:
            archivos_en_uso.append(gen["archivo"])
        if dirg and dirg["activa"]:
            archivos_en_uso.append(dirg["archivo"])

        max_vc = max(
            (gen["versionCode"] if (gen and gen["activa"]) else 0),
            (dirg["versionCode"] if (dirg and dirg["activa"]) else 0),
        )

        # Mantener campos top-level por compatibilidad
        base_top = gen if (gen and gen["activa"]) else (dirg if (dirg and dirg["activa"]) else {})
        resp = {
            "success": True,
            "activa": bool((gen and gen["activa"]) or (dirg and dirg["activa"])),
            "versionCode": max_vc,
            "versionName": base_top.get("versionName", ""),
            "archivo": base_top.get("archivo", ""),
            "url": base_top.get("url", ""),
            "notas": base_top.get("notas", ""),
            "obligatoria": bool(base_top.get("obligatoria", False)),
            "tamano_bytes": int(base_top.get("tamano_bytes", 0)),
            "actualizado_en": base_top.get("actualizado_en", ""),
            "actualizado_por": base_top.get("actualizado_por", ""),
            "general": gen,
            "dirigida": dirg,
            "apks": _listar_apks(archivos_en_uso, cfg.get("catalogo_apks")),
            "json_publico_general": _respuesta_publica_de(gen),
            "json_publico_dirigida": _respuesta_publica_de(dirg),
        }
        if incluir_usuarios:
            resp["usuarios"] = _listar_usuarios_app()
        return resp

    def _resolver_archivo_subido():
        apk_file = request.files.get("archivo_apk")
        archivo_existente = secure_filename((request.form.get("archivo_existente") or "").strip())

        if apk_file and apk_file.filename:
            nombre_limpio = secure_filename(apk_file.filename)
            if not nombre_limpio or not nombre_limpio.lower().endswith(".apk"):
                return None, 0, "", ("Solo se permiten archivos .apk firmados.", 400)

            cab = apk_file.stream.read(4)
            apk_file.stream.seek(0)
            if cab != b"PK\x03\x04":
                return None, 0, "", ("El archivo seleccionado no es un paquete APK válido.", 400)

            destino_tmp = os.path.join(carpeta, f".tmp_{nombre_limpio}")
            destino = os.path.join(carpeta, nombre_limpio)
            hasher = hashlib.sha256()
            tamano_bytes = 0
            try:
                os.makedirs(carpeta, exist_ok=True)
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
                return None, 0, "", (f"No se pudo guardar el APK en el servidor: {e}", 500)

            return nombre_limpio, tamano_bytes, hasher.hexdigest(), None

        if archivo_existente:
            ruta_ex = os.path.join(carpeta, archivo_existente)
            if not archivo_existente.lower().endswith(".apk") or not os.path.isfile(ruta_ex):
                return None, 0, "", ("El APK seleccionado ya no existe en el servidor.", 404)
            tamano_bytes = os.path.getsize(ruta_ex)
            hasher = hashlib.sha256()
            with open(ruta_ex, "rb") as f_in:
                for chunk in iter(lambda: f_in.read(1024 * 1024), b""):
                    hasher.update(chunk)
            return archivo_existente, tamano_bytes, hasher.hexdigest(), None

        return None, 0, "", ("Sube un archivo .apk o selecciona uno ya cargado en el servidor.", 400)

    # -------------------------------------------------------------------------
    # ENDPOINTS PÚBLICOS PARA LA APP ANDROID
    # -------------------------------------------------------------------------
    @app.route("/api/movil/version", methods=["GET"])
    def movil_version():
        cfg = _leer_config()
        gen = _canal_info(cfg.get("general"))
        dirg = _canal_info(cfg.get("dirigida"))

        # Identidad opcional enviada por la app Android
        uid_str = (
            request.args.get("user_id")
            or request.args.get("id_usuario")
            or request.headers.get("X-User-Id")
            or ""
        ).strip()
        uname_low = (
            request.args.get("user")
            or request.args.get("username")
            or request.headers.get("X-User-Name")
            or ""
        ).strip().lower()
        emp_str = (
            request.args.get("id_empleado")
            or request.args.get("empleado_id")
            or request.headers.get("X-Empleado-Id")
            or ""
        ).strip()
        dni_str = (
            request.args.get("dni")
            or request.headers.get("X-Dni")
            or ""
        ).strip()

        # 1. Si hay versión dirigida activa y el usuario pertenece a la lista, priorizarla
        if dirg and dirg["activa"] and _coincide_destinatario(
            dirg.get("destinatarios"), uid_str, uname_low, emp_str, dni_str
        ):
            return jsonify(_respuesta_publica_de(dirg)), 200

        # 2. Caso contrario, responder con el canal general (o versionCode: 0)
        if gen and gen["activa"]:
            return jsonify(_respuesta_publica_de(gen)), 200

        return _sin_version()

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
        incluir_u = str(request.args.get("con_usuarios") or "1").lower() not in ("0", "false", "no")
        return jsonify(_payload_estado(incluir_usuarios=incluir_u)), 200

    @app.route("/api/movil/ota/publicar", methods=["POST"])
    def movil_ota_publicar():
        ok, err = _autorizado_ota()
        if not ok:
            return err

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
        alcance = (request.form.get("alcance") or "TODOS").strip().upper()
        if alcance not in ("TODOS", "USUARIOS"):
            alcance = "TODOS"

        destinatarios = []
        if alcance == "USUARIOS":
            raw_dest = (request.form.get("destinatarios") or "[]").strip()
            try:
                parsed = json.loads(raw_dest)
                if not isinstance(parsed, list):
                    parsed = []
            except Exception:
                parsed = []

            # Normalizar cada destinatario con datos reales de BD si existen
            catalogo_u = {u["id_usuario"]: u for u in _listar_usuarios_app()}
            vistos = set()
            for item in parsed:
                uid = None
                if isinstance(item, int) or (isinstance(item, str) and item.isdigit()):
                    uid = int(item)
                elif isinstance(item, dict) and item.get("id_usuario"):
                    try:
                        uid = int(item["id_usuario"])
                    except (TypeError, ValueError):
                        uid = None
                if uid and uid in catalogo_u and uid not in vistos:
                    vistos.add(uid)
                    destinatarios.append(catalogo_u[uid])
                elif isinstance(item, dict) and (item.get("user") or item.get("dni")):
                    clave_f = (str(item.get("user") or "").lower(), str(item.get("dni") or ""))
                    if clave_f not in vistos:
                        vistos.add(clave_f)
                        destinatarios.append({
                            "id_usuario": item.get("id_usuario"),
                            "user": str(item.get("user") or "").strip(),
                            "id_empleado": item.get("id_empleado"),
                            "nombre": str(item.get("nombre") or item.get("user") or "").strip(),
                            "dni": str(item.get("dni") or "").strip(),
                            "area": str(item.get("area") or "").strip(),
                            "telefono": str(item.get("telefono") or "").strip(),
                        })

            if not destinatarios:
                return jsonify({
                    "success": False,
                    "error": "Selecciona al menos 1 usuario cuando el alcance es 'Solo usuarios específicos'.",
                }), 400

        archivo_final, tamano_bytes, sha256_hex, err_file = _resolver_archivo_subido()
        if err_file:
            return jsonify({"success": False, "error": err_file[0]}), err_file[1]

        registro = {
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

        cfg = _leer_config()
        cat = cfg.get("catalogo_apks") if isinstance(cfg.get("catalogo_apks"), dict) else {}
        cat[archivo_final] = {
            "versionCode": version_code,
            "versionName": version_name,
            "notas": notas,
            "obligatoria": obligatoria,
        }
        cfg["catalogo_apks"] = cat
        if alcance == "USUARIOS":
            registro["destinatarios"] = destinatarios
            registro["forzar_reinstalacion"] = True
            registro["envio_id"] = datetime.now().strftime("%Y%m%d%H%M%S%f")
            cfg["dirigida"] = registro
        else:
            cfg["general"] = registro
            # Si había una versión dirigida con versionCode <= la nueva general, limpiarla automáticamente
            dirg_prev = cfg.get("dirigida")
            if isinstance(dirg_prev, dict):
                try:
                    if int(dirg_prev.get("versionCode") or 0) <= version_code:
                        cfg["dirigida"] = None
                except (TypeError, ValueError):
                    pass

        try:
            _guardar_config(cfg)
        except Exception as e:
            return jsonify({"success": False, "error": f"No se pudo escribir version.json: {e}"}), 500

        if callable(registrar_evento):
            try:
                detalle_alc = (
                    f"DIRIGIDA ({len(destinatarios)} usuarios)"
                    if alcance == "USUARIOS"
                    else "GENERAL (Todos)"
                )
                registrar_evento(
                    user_id=session.get("user_id"),
                    usuario=session.get("user_name"),
                    evento="publicar_app_ota",
                    modulo=f"{detalle_alc} | v{version_name} (code {version_code}) | {archivo_final}",
                )
            except Exception:
                pass

        return jsonify(_payload_estado(incluir_usuarios=True)), 200

    @app.route("/api/movil/ota/promover", methods=["POST"])
    def movil_ota_promover():
        """Promueve la versión dirigida (piloto) al canal GENERAL para todos los usuarios."""
        ok, err = _autorizado_ota()
        if not ok:
            return err
        cfg = _leer_config()
        dirg = cfg.get("dirigida")
        if not isinstance(dirg, dict) or not dirg.get("archivo"):
            return jsonify({"success": False, "error": "No hay ninguna versión dirigida activa para promover."}), 400

        promovida = dict(dirg)
        promovida.pop("destinatarios", None)
        promovida.pop("forzar_reinstalacion", None)
        promovida.pop("envio_id", None)
        promovida["actualizado_en"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        promovida["actualizado_por"] = session.get("user_name") or ""
        cfg["general"] = promovida
        cfg["dirigida"] = None
        try:
            _guardar_config(cfg)
        except Exception as e:
            return jsonify({"success": False, "error": f"No se pudo actualizar version.json: {e}"}), 500

        if callable(registrar_evento):
            try:
                registrar_evento(
                    user_id=session.get("user_id"),
                    usuario=session.get("user_name"),
                    evento="promover_app_ota",
                    modulo=f"Promovida a TODOS: v{promovida.get('versionName')} (code {promovida.get('versionCode')})",
                )
            except Exception:
                pass

        return jsonify(_payload_estado(incluir_usuarios=True)), 200

    @app.route("/api/movil/ota/dirigida", methods=["DELETE"])
    def movil_ota_limpiar_dirigida():
        """Desactiva el envío dirigido sin afectar la versión general."""
        ok, err = _autorizado_ota()
        if not ok:
            return err
        cfg = _leer_config()
        cfg["dirigida"] = None
        try:
            _guardar_config(cfg)
        except Exception as e:
            return jsonify({"success": False, "error": f"No se pudo actualizar version.json: {e}"}), 500
        return jsonify(_payload_estado(incluir_usuarios=True)), 200

    @app.route("/api/movil/ota/apk/<path:nombre>", methods=["DELETE"])
    def movil_ota_eliminar_apk(nombre):
        ok, err = _autorizado_ota()
        if not ok:
            return err
        seguro = secure_filename(nombre)
        if not seguro or not seguro.lower().endswith(".apk"):
            return jsonify({"success": False, "error": "Nombre de APK inválido."}), 400
        cfg = _leer_config()
        en_uso = {
            secure_filename(str((cfg.get("general") or {}).get("archivo") or "").strip()),
            secure_filename(str((cfg.get("dirigida") or {}).get("archivo") or "").strip()),
        }
        if seguro in en_uso:
            return jsonify({"success": False, "error": "No puedes eliminar un APK que está publicado actualmente (General o Dirigido)."}), 400
        ruta = os.path.join(carpeta, seguro)
        if not os.path.isfile(ruta):
            return jsonify({"success": False, "error": "Archivo no encontrado."}), 404
        try:
            os.remove(ruta)
        except Exception as e:
            return jsonify({"success": False, "error": f"No se pudo eliminar: {e}"}), 500
        return jsonify(_payload_estado(incluir_usuarios=True)), 200
