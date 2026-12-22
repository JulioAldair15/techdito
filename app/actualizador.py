# -*- coding: utf-8 -*-
"""
ACTUALIZADOR OTA (la app móvil se actualiza sola) + SEGUIMIENTO POR USUARIO
==========================================================================
Soporta dos canales simultáneos en app/instaladores/version.json:
  1) Canal GENERAL (para todos los usuarios de la app).
  2) Canal DIRIGIDO / PILOTO (envío único a 1 o varios usuarios seleccionados,
     con forzarReinstalacion + envioId único en cada envío).

Seguimiento en tiempo real (tabla ota_seguimiento_usuario, auto-creada):
  - Al consultar GET /api/movil/version?user_id=...&user=...&v=...&vname=...:
    registra versión instalada real, última conexión y pega user_id/user a la
    URL de descarga del APK.
  - Al descargar GET /api/movil/apk/<archivo>?user_id=...&user=...:
    registra automáticamente quién descargó el APK y a qué hora.
"""
import hashlib
import io
import json
import logging
import os
from datetime import datetime
from urllib.parse import urlencode

from flask import jsonify, request, send_file, send_from_directory, session
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from sqlalchemy import text
from werkzeug.utils import secure_filename

log = logging.getLogger(__name__)


def registrar_actualizador(app, db=None, seguridad=None, registrar_evento=None):
    carpeta = os.path.join(app.root_path, "instaladores")
    try:
        os.makedirs(carpeta, exist_ok=True)
    except Exception:
        log.exception("Actualizador: no se pudo preparar la carpeta de instaladores")

    ruta_version = os.path.join(carpeta, "version.json")
    estado_tabla = {"creada": False}

    def _asegurar_tabla_seguimiento():
        if db is None or estado_tabla["creada"]:
            return db is not None
        try:
            db.session.execute(text("""
                CREATE TABLE IF NOT EXISTS ota_seguimiento_usuario (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    id_usuario INT NULL,
                    usuario VARCHAR(100) NULL,
                    id_empleado INT NULL,
                    version_instalada_code INT NULL,
                    version_instalada_name VARCHAR(40) NULL,
                    ultimo_envio_id VARCHAR(64) NULL,
                    modelo_equipo VARCHAR(120) NULL,
                    ultima_consulta_en DATETIME NULL,
                    ultima_descarga_en DATETIME NULL,
                    ultima_descarga_apk VARCHAR(160) NULL,
                    ultima_descarga_code INT NULL,
                    ip_ultima VARCHAR(64) NULL,
                    UNIQUE KEY uq_ota_seg_uid (id_usuario),
                    KEY idx_ota_seg_user (usuario)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
            """))
            db.session.commit()
            estado_tabla["creada"] = True
            return True
        except Exception:
            try:
                db.session.rollback()
            except Exception:
                pass
            log.exception("Actualizador: no se pudo crear tabla ota_seguimiento_usuario")
            return False

    def _sin_version():
        return jsonify({"versionCode": 0}), 200

    def _leer_config():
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
                return False, (jsonify({"success": False, "error": "No tienes permisos para gestionar actualizaciones OTA."}), 403)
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

    def _respuesta_publica_de(info, track_params=None):
        if not info or not info.get("activa"):
            return {"versionCode": 0}
        url_final = info["url"]
        if track_params:
            qs = urlencode({k: v for k, v in track_params.items() if v not in (None, "")})
            if qs:
                sep = "&" if "?" in url_final else "?"
                url_final = f"{url_final}{sep}{qs}"
        resp = {
            "versionCode": info["versionCode"],
            "versionName": info["versionName"],
            "url": url_final,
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

    def _resolver_usuario_bd(uid_str, uname_low, emp_str="", dni_str=""):
        """Resuelve (id_usuario, user, id_empleado) en BD para guardar seguimiento exacto."""
        if db is None:
            return (int(uid_str) if uid_str.isdigit() else None, uname_low or None, int(emp_str) if emp_str.isdigit() else None)
        try:
            from .models import Empleado, Usuario
            u = None
            if uid_str and uid_str.isdigit():
                u = Usuario.query.get(int(uid_str))
            if u is None and uname_low:
                u = Usuario.query.filter(db.func.lower(Usuario.user) == uname_low).first()
            if u is None and emp_str and emp_str.isdigit():
                u = Usuario.query.filter_by(id_empleado=int(emp_str)).first()
            if u is None and dni_str:
                emp = Empleado.query.filter_by(dni=dni_str).first()
                if emp:
                    u = Usuario.query.filter_by(id_empleado=emp.id_empleado).first()
            if u:
                return (u.id_usuario, (u.user or "").strip(), u.id_empleado)
        except Exception:
            pass
        return (
            int(uid_str) if uid_str and uid_str.isdigit() else None,
            uname_low or None,
            int(emp_str) if emp_str and emp_str.isdigit() else None,
        )

    def _registrar_evento_seguimiento(
        uid_str="", uname_low="", emp_str="", dni_str="",
        es_consulta=False, v_code=None, v_name=None, envio_id=None, modelo=None,
        es_descarga=False, apk_nombre=None, apk_code=None,
    ):
        if not any([uid_str, uname_low, emp_str, dni_str]):
            return
        if not _asegurar_tabla_seguimiento():
            return
        uid, uname, emp_id = _resolver_usuario_bd(uid_str, uname_low, emp_str, dni_str)
        if not uid and not uname:
            return
        ahora = datetime.now()
        ip_cli = (request.headers.get("X-Forwarded-For") or request.remote_addr or "").split(",")[0].strip()[:60]

        try:
            if uid:
                fila = db.session.execute(
                    text("SELECT id FROM ota_seguimiento_usuario WHERE id_usuario = :uid LIMIT 1"),
                    {"uid": uid},
                ).fetchone()
            else:
                fila = db.session.execute(
                    text("SELECT id FROM ota_seguimiento_usuario WHERE LOWER(usuario) = :u LIMIT 1"),
                    {"u": uname.lower()},
                ).fetchone()

            if fila is None:
                db.session.execute(
                    text("""
                        INSERT INTO ota_seguimiento_usuario (
                            id_usuario, usuario, id_empleado,
                            version_instalada_code, version_instalada_name, ultimo_envio_id, modelo_equipo,
                            ultima_consulta_en, ultima_descarga_en, ultima_descarga_apk, ultima_descarga_code, ip_ultima
                        ) VALUES (
                            :uid, :uname, :emp_id,
                            :vc, :vn, :env_id, :modelo,
                            :f_cons, :f_desc, :apk_nom, :apk_vc, :ip
                        )
                    """),
                    {
                        "uid": uid,
                        "uname": uname,
                        "emp_id": emp_id,
                        "vc": v_code if (v_code and v_code > 0) else None,
                        "vn": (v_name or None) if v_name else None,
                        "env_id": (envio_id or None) if envio_id else None,
                        "modelo": (modelo or None)[:118] if modelo else None,
                        "f_cons": ahora if es_consulta else None,
                        "f_desc": ahora if es_descarga else None,
                        "apk_nom": apk_nombre if es_descarga else None,
                        "apk_vc": apk_code if (es_descarga and apk_code and apk_code > 0) else None,
                        "ip": ip_cli,
                    },
                )
            else:
                sets = ["ip_ultima = :ip"]
                params = {"rid": fila[0], "ip": ip_cli}
                if uid:
                    sets.append("id_usuario = COALESCE(id_usuario, :uid)")
                    params["uid"] = uid
                if uname:
                    sets.append("usuario = :uname")
                    params["uname"] = uname
                if emp_id:
                    sets.append("id_empleado = :emp_id")
                    params["emp_id"] = emp_id
                if es_consulta:
                    sets.append("ultima_consulta_en = :f_cons")
                    params["f_cons"] = ahora
                if v_code and v_code > 0:
                    sets.append("version_instalada_code = :vc")
                    params["vc"] = v_code
                if v_name:
                    sets.append("version_instalada_name = :vn")
                    params["vn"] = v_name[:38]
                if envio_id:
                    sets.append("ultimo_envio_id = :env_id")
                    params["env_id"] = envio_id[:62]
                if modelo:
                    sets.append("modelo_equipo = :modelo")
                    params["modelo"] = modelo[:118]
                if es_descarga:
                    sets.append("ultima_descarga_en = :f_desc")
                    params["f_desc"] = ahora
                    if apk_nombre:
                        sets.append("ultima_descarga_apk = :apk_nom")
                        params["apk_nom"] = apk_nombre[:158]
                    if apk_code and apk_code > 0:
                        sets.append("ultima_descarga_code = :apk_vc")
                        params["apk_vc"] = apk_code

                db.session.execute(
                    text(f"UPDATE ota_seguimiento_usuario SET {', '.join(sets)} WHERE id = :rid"),
                    params,
                )
            db.session.commit()
        except Exception:
            try:
                db.session.rollback()
            except Exception:
                pass
            log.exception("Actualizador: error registrando seguimiento OTA")

    def _listar_usuarios_app():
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

    def _construir_seguimiento():
        cfg = _leer_config()
        gen = _canal_info(cfg.get("general"))
        dirg = _canal_info(cfg.get("dirigida"))
        usuarios = _listar_usuarios_app()

        seg_por_uid = {}
        seg_por_user = {}
        if _asegurar_tabla_seguimiento():
            try:
                rows = db.session.execute(text("""
                    SELECT id_usuario, usuario, id_empleado,
                           version_instalada_code, version_instalada_name, ultimo_envio_id, modelo_equipo,
                           ultima_consulta_en, ultima_descarga_en, ultima_descarga_apk, ultima_descarga_code, ip_ultima
                    FROM ota_seguimiento_usuario
                """)).fetchall()
                for r in rows:
                    item = {
                        "id_usuario": r[0],
                        "usuario": (r[1] or "").strip(),
                        "id_empleado": r[2],
                        "version_instalada_code": r[3],
                        "version_instalada_name": r[4] or "",
                        "ultimo_envio_id": r[5] or "",
                        "modelo_equipo": r[6] or "",
                        "ultima_consulta_en": r[7],
                        "ultima_descarga_en": r[8],
                        "ultima_descarga_apk": r[9] or "",
                        "ultima_descarga_code": r[10],
                        "ip_ultima": r[11] or "",
                    }
                    if r[0]:
                        seg_por_uid[int(r[0])] = item
                    if item["usuario"]:
                        seg_por_user[item["usuario"].lower()] = item
            except Exception:
                log.exception("Actualizador: error leyendo ota_seguimiento_usuario")

        def _parse_dt(s):
            if not s:
                return None
            if isinstance(s, datetime):
                return s
            for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
                try:
                    return datetime.strptime(str(s), fmt)
                except ValueError:
                    pass
            return None

        def _fmt_dt(dt):
            if not dt:
                return ""
            if isinstance(dt, datetime):
                return dt.strftime("%d/%m/%Y %H:%M")
            return str(dt)

        dirg_ids = {int(d["id_usuario"]) for d in (dirg.get("destinatarios") or []) if isinstance(d, dict) and d.get("id_usuario")} if (dirg and dirg["activa"]) else set()
        dirg_users = {str(d.get("user") or "").strip().lower() for d in (dirg.get("destinatarios") or []) if isinstance(d, dict) and d.get("user")} if (dirg and dirg["activa"]) else set()

        filas = []
        kpis = {"total": 0, "actualizados": 0, "descargados": 0, "pendientes": 0, "sin_conexion": 0}
        areas_set = set()

        for u in usuarios:
            es_dirg = (u["id_usuario"] in dirg_ids) or (u["user"].lower() in dirg_users)
            objetivo = dirg if (es_dirg and dirg and dirg["activa"]) else (gen if (gen and gen["activa"]) else None)
            obj_vc = objetivo["versionCode"] if objetivo else 0
            obj_vn = objetivo["versionName"] if objetivo else ""
            obj_apk = objetivo["archivo"] if objetivo else ""
            obj_url = objetivo["url"] if objetivo else ""
            obj_dt = _parse_dt(objetivo["actualizado_en"]) if objetivo else None
            obj_envio = objetivo["envio_id"] if (objetivo and objetivo.get("forzar_reinstalacion")) else ""

            seg = seg_por_uid.get(u["id_usuario"]) or seg_por_user.get(u["user"].lower()) or {}
            v_inst = seg.get("version_instalada_code")
            v_inst_name = seg.get("version_instalada_name") or ""
            f_cons = seg.get("ultima_consulta_en")
            f_desc = seg.get("ultima_descarga_en")
            desc_apk = seg.get("ultima_descarga_apk") or ""
            desc_vc = seg.get("ultima_descarga_code") or 0
            env_inst = seg.get("ultimo_envio_id") or ""

            # Determinar estado de seguimiento
            descargo_objetivo = False
            if f_desc and objetivo:
                if obj_envio and obj_dt:
                    descargo_objetivo = (f_desc >= obj_dt) and (desc_apk == obj_apk or desc_vc >= obj_vc)
                else:
                    descargo_objetivo = (desc_vc >= obj_vc and obj_vc > 0) or (
                        desc_apk == obj_apk and (obj_dt is None or f_desc >= obj_dt)
                    )

            if not objetivo:
                estado = "ACTUALIZADO" if v_inst else "SIN_CONEXION"
            elif obj_envio:
                # Reenvío dirigido: se confirma si reportó ese envioId o si reabrió después de descargar
                if env_inst == obj_envio or (v_inst and v_inst >= obj_vc and descargo_objetivo and f_cons and f_desc and f_cons >= f_desc):
                    estado = "ACTUALIZADO"
                elif descargo_objetivo:
                    estado = "DESCARGADO"
                elif f_cons or f_desc or v_inst:
                    estado = "PENDIENTE"
                else:
                    estado = "SIN_CONEXION"
            else:
                if v_inst and int(v_inst) >= obj_vc:
                    estado = "ACTUALIZADO"
                elif descargo_objetivo:
                    estado = "DESCARGADO"
                elif f_cons or f_desc or v_inst:
                    estado = "PENDIENTE"
                else:
                    estado = "SIN_CONEXION"

            kpis["total"] += 1
            if estado == "ACTUALIZADO":
                kpis["actualizados"] += 1
            elif estado == "DESCARGADO":
                kpis["descargados"] += 1
            elif estado == "PENDIENTE":
                kpis["pendientes"] += 1
            else:
                kpis["sin_conexion"] += 1

            if u["area"]:
                areas_set.add(u["area"])

            filas.append({
                "id_usuario": u["id_usuario"],
                "user": u["user"],
                "nombre": u["nombre"],
                "dni": u["dni"],
                "area": u["area"] or u["rol"] or "",
                "telefono": u["telefono"],
                "canal": "DIRIGIDA" if es_dirg else "GENERAL",
                "objetivo_code": obj_vc,
                "objetivo_name": obj_vn,
                "objetivo_url": obj_url,
                "version_instalada_code": v_inst,
                "version_instalada_name": v_inst_name,
                "estado": estado,
                "ultima_descarga_en": _fmt_dt(f_desc),
                "ultima_descarga_apk": desc_apk,
                "ultima_consulta_en": _fmt_dt(f_cons),
                "modelo_equipo": seg.get("modelo_equipo") or "",
            })

        # Orden: primero Descargados y Pendientes, luego Actualizados, al final Sin conexión
        orden_est = {"DESCARGADO": 0, "PENDIENTE": 1, "ACTUALIZADO": 2, "SIN_CONEXION": 3}
        filas.sort(key=lambda x: (orden_est.get(x["estado"], 9), (x["nombre"] or "").upper()))

        return {
            "success": True,
            "kpis": kpis,
            "areas": sorted(areas_set),
            "objetivo_general": {"versionCode": gen["versionCode"], "versionName": gen["versionName"], "archivo": gen["archivo"]} if (gen and gen["activa"]) else None,
            "objetivo_dirigida": {"versionCode": dirg["versionCode"], "versionName": dirg["versionName"], "archivo": dirg["archivo"], "cantidad": len(dirg.get("destinatarios") or [])} if (dirg and dirg["activa"]) else None,
            "usuarios": filas,
        }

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

        raw_v = (
            request.args.get("v")
            or request.args.get("version_code")
            or request.args.get("versionCode")
            or request.headers.get("X-App-Version-Code")
            or ""
        ).strip()
        v_code = int(raw_v) if raw_v.isdigit() else None
        v_name = (
            request.args.get("vname")
            or request.args.get("version_name")
            or request.args.get("versionName")
            or request.headers.get("X-App-Version-Name")
            or ""
        ).strip()
        envio_cli = (
            request.args.get("envio_id")
            or request.args.get("envioId")
            or ""
        ).strip()
        modelo_cli = (
            request.args.get("modelo")
            or request.args.get("device")
            or ""
        ).strip()

        # Registrar consulta y versión instalada actual del celular
        _registrar_evento_seguimiento(
            uid_str=uid_str,
            uname_low=uname_low,
            emp_str=emp_str,
            dni_str=dni_str,
            es_consulta=True,
            v_code=v_code,
            v_name=v_name,
            envio_id=envio_cli,
            modelo=modelo_cli,
        )

        # Seleccionar canal objetivo
        elegido = None
        if dirg and dirg["activa"] and _coincide_destinatario(
            dirg.get("destinatarios"), uid_str, uname_low, emp_str, dni_str
        ):
            elegido = dirg
        elif gen and gen["activa"]:
            elegido = gen

        if not elegido:
            return _sin_version()

        # Inyectar user_id/user/vc en la URL del APK para rastrear descargas automáticamente
        track = None
        if any([uid_str, uname_low, emp_str]):
            track = {"user_id": uid_str, "user": uname_low, "vc": elegido["versionCode"]}
        return jsonify(_respuesta_publica_de(elegido, track_params=track)), 200

    @app.route("/api/movil/apk/<path:nombre>", methods=["GET"])
    def movil_apk(nombre):
        seguro = secure_filename(nombre)
        if not seguro or not seguro.lower().endswith(".apk"):
            return jsonify({"success": False, "error": "Archivo no válido."}), 400
        if not os.path.isfile(os.path.join(carpeta, seguro)):
            return jsonify({"success": False, "error": "No se encontró el instalador."}), 404

        uid_str = (request.args.get("user_id") or request.args.get("id_usuario") or "").strip()
        uname_low = (request.args.get("user") or request.args.get("username") or "").strip().lower()
        emp_str = (request.args.get("id_empleado") or "").strip()
        raw_vc = (request.args.get("vc") or "").strip()
        apk_vc = int(raw_vc) if raw_vc.isdigit() else 0
        if not apk_vc:
            cfg = _leer_config()
            meta = (cfg.get("catalogo_apks") or {}).get(seguro) or {}
            apk_vc = int(meta.get("versionCode") or 0)

        if any([uid_str, uname_low, emp_str]):
            _registrar_evento_seguimiento(
                uid_str=uid_str,
                uname_low=uname_low,
                emp_str=emp_str,
                es_descarga=True,
                apk_nombre=seguro,
                apk_code=apk_vc,
            )

        log.info("Actualizador: entregando %s (user=%s)", seguro, uname_low or uid_str or "anon")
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

    @app.route("/api/movil/ota/seguimiento", methods=["GET"])
    def movil_ota_seguimiento():
        ok, err = _autorizado_ota()
        if not ok:
            return err
        return jsonify(_construir_seguimiento()), 200

    @app.route("/api/movil/ota/seguimiento/excel", methods=["GET"])
    def movil_ota_seguimiento_excel():
        ok, err = _autorizado_ota()
        if not ok:
            return err
        datos = _construir_seguimiento()
        wb = Workbook()
        ws = wb.active
        ws.title = "Seguimiento_OTA"

        fill_hdr = PatternFill("solid", fgColor="1E3A5F")
        font_hdr = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
        borde = Border(
            left=Side(style="thin", color="CBD5E1"),
            right=Side(style="thin", color="CBD5E1"),
            top=Side(style="thin", color="CBD5E1"),
            bottom=Side(style="thin", color="CBD5E1"),
        )
        colores_est = {
            "ACTUALIZADO": (PatternFill("solid", fgColor="DCFCE7"), Font(name="Calibri", size=10, bold=True, color="166534"), "Actualizado"),
            "DESCARGADO": (PatternFill("solid", fgColor="E0F2FE"), Font(name="Calibri", size=10, bold=True, color="075985"), "Descargó (falta abrir)"),
            "PENDIENTE": (PatternFill("solid", fgColor="FEF3C7"), Font(name="Calibri", size=10, bold=True, color="92400E"), "Pendiente"),
            "SIN_CONEXION": (PatternFill("solid", fgColor="F1F5F9"), Font(name="Calibri", size=10, color="64748B"), "Sin abrir app"),
        }

        headers = [
            "Colaborador", "Usuario", "DNI", "Área", "Teléfono",
            "Canal", "Versión Objetivo", "Versión Instalada", "Estado",
            "Última Descarga", "APK Descargado", "Última Conexión App", "Modelo Equipo",
        ]
        ws.append(headers)
        ws.row_dimensions[1].height = 24
        for idx in range(1, len(headers) + 1):
            c = ws.cell(row=1, column=idx)
            c.fill = fill_hdr
            c.font = font_hdr
            c.alignment = Alignment(horizontal="center", vertical="center")
            c.border = borde

        for r_idx, u in enumerate(datos["usuarios"], start=2):
            v_obj = f"v{u['objetivo_name']} (code {u['objetivo_code']})" if u["objetivo_code"] else "-"
            v_inst = (
                f"v{u['version_instalada_name'] or '?'} (code {u['version_instalada_code']})"
                if u["version_instalada_code"] else "Sin reporte"
            )
            fill_e, font_e, lbl_e = colores_est.get(u["estado"], (None, Font(name="Calibri", size=10), u["estado"]))
            ws.append([
                u["nombre"], u["user"], u["dni"], u["area"], u["telefono"],
                u["canal"], v_obj, v_inst, lbl_e,
                u["ultima_descarga_en"] or "-", u["ultima_descarga_apk"] or "-",
                u["ultima_consulta_en"] or "-", u["modelo_equipo"] or "-",
            ])
            for c_idx in range(1, len(headers) + 1):
                c = ws.cell(row=r_idx, column=c_idx)
                c.border = borde
                c.alignment = Alignment(
                    horizontal="center" if c_idx in (3, 5, 6, 7, 8, 9, 10, 12) else "left",
                    vertical="center",
                )
                if c_idx == 9 and fill_e:
                    c.fill = fill_e
                    c.font = font_e
                else:
                    c.font = Font(name="Calibri", size=10, color="111827")

        anchos = [34, 16, 12, 18, 14, 11, 18, 18, 22, 18, 22, 18, 20]
        for i, w in enumerate(anchos, start=1):
            ws.column_dimensions[get_column_letter(i)].width = w
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = f"A1:M{max(len(datos['usuarios']) + 1, 2)}"

        buf = io.BytesIO()
        wb.save(buf)
        buf.seek(0)
        return send_file(
            buf,
            as_attachment=True,
            download_name=f"Seguimiento_App_OTA_{datetime.now().strftime('%Y%m%d_%H%M')}.xlsx",
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )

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
