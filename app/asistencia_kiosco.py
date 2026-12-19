# -*- coding: utf-8 -*-
"""
QUIOSCO DE ASISTENCIA: un solo celular para varios empleados.
=============================================================

Para qué es
-----------
El operario de campo marca con SU celular: ahí la huella del equipo más la
llave del Keystore prueban que marcó él (ver asistencia_movil.py). Pero en la
oficina administrativa hay UN SOLO celular, en la caseta de vigilancia, para
todos. Ahí la huella del teléfono no sirve para identificar a nadie, y hay que
decirlo claro:

  - Android no informa CUÁL huella coincidió: el lector contesta sí o no.
  - Un celular acepta unas 5 huellas registradas, no 20.
  - Y cualquiera de las huellas registradas abriría la MISMA llave, así que la
    firma diría "fue alguien de los registrados en este equipo", no "fue Juan".

Entonces en el quiosco la identificación es otra:

  1. El empleado elige su nombre de la lista del puesto.
  2. Escribe SU PIN, que solo él conoce (RRHH entrega uno temporal y el propio
     empleado está obligado a cambiarlo la primera vez; desde ahí RRHH ya no
     lo sabe).
  3. La app le toma la foto, con la fecha, la hora y el lugar quemados encima.

Hasta dónde llega y hasta dónde no
----------------------------------
El PIN es una barrera contra el compañero de al lado, NO un secreto fuerte: son
seis dígitos, y quien se robe la base de datos los puede romper por fuerza
bruta aunque estén con PBKDF2. La prueba de verdad en el quiosco es LA FOTO: si
alguien marca por otro, la foto muestra la cara equivocada, con hora y lugar, y
eso ya es falsificación demostrable.

Por eso toda marcación de quiosco queda con metodo = "KIOSCO" y con la bandera
"kiosco": nunca se disfraza de marcación propia hecha con huella. El supervisor
las ve distintas en la pantalla web.

La hora oficial es siempre la del SERVIDOR. El quiosco está en la puerta, con
señal: no existe el caso del operario que marca en el cerro sin cobertura, así
que no hay nada que aceptar del reloj del celular.
"""

import hashlib
import hmac
import logging
import secrets
import traceback
from datetime import timedelta

from flask import jsonify, request

log = logging.getLogger(__name__)

# Lo que se puede cambiar después en la tabla asistencia_config.
CFG_KIOSCO = {
    "PIN_LARGO": 6,
    "PIN_INTENTOS_MAX": 5,
    "PIN_BLOQUEO_MIN": 10,
    "PIN_VUELTAS": 140000,          # PBKDF2-SHA256
    "KIOSCO_EXIGE_SELFIE": 1,       # en el quiosco la foto es la única prueba
    "KIOSCO_AREAS": "administrativo_1",
}

# Como se llama cada marcacion cuando se le habla al trabajador. Sin esto
# el mensaje salia "Quedo registrada tu sal permiso", que no es castellano.
NOMBRE_MARCA = {
    "ENTRADA": "entrada",
    "SAL_REFRIG": "salida a refrigerio",
    "RET_REFRIG": "retorno de refrigerio",
    "SAL_PERMISO": "salida con permiso",
    "RET_PERMISO": "retorno de permiso",
    "SALIDA": "salida",
}

# PIN que no se aceptan: son los primeros que prueba cualquiera.
PINES_FACILES = (
    "000000", "111111", "222222", "333333", "444444", "555555", "666666",
    "777777", "888888", "999999", "123456", "654321", "121212", "123123",
    "112233", "102030", "010203", "123321", "696969", "159753", "147258",
    "000001", "100000", "123654", "987654", "456789", "789456",
)


# --------------------------------------------------------------------------
# EL PIN: forma, hash y comparación
# --------------------------------------------------------------------------
def pin_forma_ok(pin, largo=6):
    """Devuelve (ok, motivo). El motivo se le muestra al empleado tal cual."""
    pin = str(pin or "").strip()
    largo = int(largo or 6)
    if not pin.isdigit() or len(pin) != largo:
        return False, "El PIN son %d números, sin letras ni espacios." % largo
    if pin in PINES_FACILES:
        return False, "Ese PIN es demasiado fácil de adivinar. Elige otro."
    if len(set(pin)) == 1:
        return False, "No uses el mismo número repetido."
    seguidos = all(int(pin[i + 1]) - int(pin[i]) == 1 for i in range(len(pin) - 1))
    al_reves = all(int(pin[i]) - int(pin[i + 1]) == 1 for i in range(len(pin) - 1))
    if seguidos or al_reves:
        return False, "No uses números seguidos (como 123456)."
    if len(set(pin)) == 2 and pin[0::2] == pin[0] * (len(pin) // 2):
        return False, "Ese PIN es demasiado fácil de adivinar. Elige otro."
    return True, ""


def pin_al_azar(largo=6):
    """Un PIN temporal para entregar. Sale ya aprobado por pin_forma_ok."""
    largo = int(largo or 6)
    for _ in range(200):
        pin = "".join(secrets.choice("0123456789") for _ in range(largo))
        if pin_forma_ok(pin, largo)[0]:
            return pin
    return "248613"[:largo]                      # salida de emergencia, nunca debería usarse


def hash_pin(pin, sal, vueltas):
    """PBKDF2-SHA256. Cada empleado con su propia sal: no se rompen todos de una."""
    return hashlib.pbkdf2_hmac(
        "sha256", str(pin).encode("utf-8"), str(sal).encode("utf-8"), int(vueltas)
    ).hex()


def pin_coincide(pin, guardado, sal, vueltas):
    """Comparación en tiempo constante, para no filtrar nada por el tiempo."""
    try:
        return hmac.compare_digest(hash_pin(pin, sal, vueltas), str(guardado))
    except Exception:
        return False


# --------------------------------------------------------------------------
# REGISTRO DEL MÓDULO
# --------------------------------------------------------------------------
def registrar_kiosco(app, db, p):
    """
    Se llama desde registrar_asistencia (asistencia_movil.py), que le pasa en
    `p` los modelos y las funciones ya construidas: así el quiosco no duplica
    ni una regla de jornada, de orden de marcación ni de recálculo del día.
    """
    from itsdangerous import URLSafeTimedSerializer, BadSignature

    try:
        from .asistencia_movil import (TIPOS, ahora_lima, geocerca_mas_cercana,
                                       minutos_entre, ms_a_lima, num,
                                       opciones_salida_temprana, siguiente_tipo,
                                       texto_minutos, tipo_permiso_ok,
                              tipo_por_permiso)
    except ImportError:
        # Cargado suelto (verificar_asistencia.py), sin paquete.
        from asistencia_movil import (TIPOS, ahora_lima, geocerca_mas_cercana,
                                      minutos_entre, ms_a_lima, num,
                                      opciones_salida_temprana, siguiente_tipo,
                                      texto_minutos, tipo_permiso_ok,
                              tipo_por_permiso)

    Usuario = p["Usuario"]
    Empleado = p["Empleado"]
    Marcacion = p["Marcacion"]
    reglas = p["reglas"]
    asegurar_tablas = p["asegurar_tablas"]
    check_password_hash = p["check_password_hash"]
    huella_clave = p["huella_clave"]
    usuario_web = p["usuario_web"]
    puede_supervisar = p["puede_supervisar"]
    puede_area = p.get("puede_area") or (lambda u, cl: True)
    puede_empleado = p.get("puede_empleado") or (lambda u, e: True)
    claves_permitidas = p.get("claves_permitidas")
    tiene_restriccion_area = bool(p.get("tiene_restriccion_area"))
    sin_permiso = p["sin_permiso"]
    revisar_vinculo = p["revisar_vinculo"]
    esta_cesado = p["esta_cesado"]
    marcaciones_de = p["marcaciones_de"]
    validar_orden = p["validar_orden"]
    recalcular_dia = p["recalcular_dia"]
    anotar_sobretiempo = p.get("anotar_sobretiempo")
    sincronizar_planilla_auto = p.get("sincronizar_planilla_auto")
    guardar_selfie = p["guardar_selfie"]

    def _sup(yo, c=None, accion="ver"):
        try:
            return bool(puede_supervisar(yo, c, accion))
        except TypeError:
            return bool(puede_supervisar(yo, c))
    marcacion_a_dict = p["marcacion_a_dict"]
    jornada_a_dict = p["jornada_a_dict"]
    programacion = p["programacion"]
    hhmm = p["hhmm"]
    cercas_activas = p["cercas_activas"]
    nomina = p["nomina"]
    cfg_area = p["cfg_area"]
    Permiso = p["Permiso"]
    permisos_de = p["permisos_de"]
    permisos_para_ver = p["permisos_para_ver"]
    BancoHoras = p["BancoHoras"]
    saldo_minutos = p["saldo_minutos"]
    saldo_detalle = p["saldo_detalle"]

    firmador = URLSafeTimedSerializer(app.secret_key, salt="techdito-asistencia-kiosco")

    # ---------------------------------------------------------------- tablas
    class PinEmpleado(db.Model):
        __tablename__ = "asistencia_pin"
        id_empleado = db.Column(db.Integer, primary_key=True, autoincrement=False)
        hash_pin = db.Column(db.String(200), nullable=False)
        sal = db.Column(db.String(64), nullable=False)
        vueltas = db.Column(db.Integer, nullable=False, default=140000)
        debe_cambiar = db.Column(db.Boolean, nullable=False, default=True)
        creado_por = db.Column(db.Integer, nullable=True)
        creado_el = db.Column(db.DateTime, nullable=True)
        cambiado_el = db.Column(db.DateTime, nullable=True)
        intentos = db.Column(db.Integer, nullable=False, default=0)
        bloqueado_hasta = db.Column(db.DateTime, nullable=True)
        ultimo_uso = db.Column(db.DateTime, nullable=True)

    class Kiosco(db.Model):
        __tablename__ = "asistencia_kiosco"
        id_usuario = db.Column(db.Integer, primary_key=True, autoincrement=False)
        nombre = db.Column(db.String(100), nullable=False)
        areas = db.Column(db.String(255), nullable=True)      # claves de área, separadas por coma
        device_id = db.Column(db.String(120), nullable=True)  # el último celular visto (informativo)
        activo = db.Column(db.Boolean, nullable=False, default=True)
        creado_por = db.Column(db.Integer, nullable=True)
        creado_el = db.Column(db.DateTime, nullable=True)
        ultimo_uso = db.Column(db.DateTime, nullable=True)

    TABLAS_KIOSCO = (PinEmpleado, Kiosco)
    estado_kiosco = {"ok": False}

    def asegurar_kiosco():
        if estado_kiosco["ok"]:
            return True
        try:
            for t in TABLAS_KIOSCO:
                t.__table__.create(bind=db.engine, checkfirst=True)
            estado_kiosco["ok"] = True
        except Exception:
            log.exception("Quiosco: no se pudieron crear/verificar las tablas")
        return estado_kiosco["ok"]

    def listo():
        return asegurar_tablas() and asegurar_kiosco()

    # ------------------------------------------------------------ utilidades
    def c_kiosco():
        """conf del módulo principal + los valores propios del quiosco."""
        datos = dict(CFG_KIOSCO)
        datos.update(reglas() or {})
        return datos

    def _vinculo_vigente(id_usuario):
        """Lee el vínculo activo en vinculo_dispositivo sin crear uno nuevo."""
        try:
            from sqlalchemy import text
            fila = db.session.execute(text(
                "SELECT device_id, vinculado_el FROM vinculo_dispositivo WHERE id_usuario = :u"),
                {"u": id_usuario}).first()
            if fila is None:
                return None, None
            return str(fila[0] or "").strip(), str(fila[1] or "")
        except Exception:
            db.session.rollback()
            return None, None

    def _device_id_req(datos=None):
        val = ""
        if isinstance(datos, dict):
            val = str(datos.get("device_id") or "").strip()
        if not val:
            val = str(request.headers.get("X-Device-Id") or "").strip()
        if not val:
            val = str(request.args.get("device_id") or "").strip()
        return val

    def usuario_kiosco(datos=None):
        """
        Valida pase del puesto + vínculo vigente + device_id de la petición.
        Devuelve (Kiosco, Usuario, device_id, error_response).
        Si el supervisor soltó el celular (se borró vinculo_dispositivo) o
        cambió el equipo, el token anterior queda invalidado al instante.
        """
        cab = request.headers.get("Authorization") or ""
        token = cab[7:].strip() if cab[:7].lower() == "bearer " else ""
        if not token:
            return None, None, "", sin_pase()
        try:
            info = firmador.loads(token, max_age=int(reglas()["TOKEN_DIAS"]) * 86400)
        except BadSignature:
            return None, None, "", sin_pase()
        except Exception:
            return None, None, "", sin_pase()
        try:
            u = Usuario.query.get(int(info.get("u")))
        except Exception:
            db.session.rollback()
            return None, None, "", sin_pase()
        if u is None or info.get("h") != huella_clave(u):
            return None, None, "", sin_pase()
        try:
            k = Kiosco.query.get(u.id_usuario)
        except Exception:
            db.session.rollback()
            return None, None, "", sin_pase()
        if k is None or not k.activo:
            return None, None, "", sin_pase()

        dev_v, vinc_el = _vinculo_vigente(u.id_usuario)
        if not dev_v:
            # El celular fue liberado desde la web -> token revocado
            return None, None, "", sin_pase()
        if info.get("d") and info.get("d") != dev_v:
            return None, None, "", sin_pase()
        if info.get("v") and info.get("v") != vinc_el:
            return None, None, "", sin_pase()

        enviado = _device_id_req(datos)
        if not enviado:
            return None, None, "", (jsonify({
                "success": False,
                "error": "La app no envió el identificador del celular. Actualízala.",
            }), 400)
        if enviado != dev_v:
            return None, None, "", (jsonify({
                "success": False, "estado": "otro",
                "error": "Esta petición no vino del celular registrado para este puesto.",
            }), 403)
        return k, u, enviado, None

    def claves_areas(k):
        """Las áreas del puesto. Si no tiene nada puesto, las del valor por defecto."""
        crudo = str(k.areas or "").strip()
        if not crudo:
            crudo = str(c_kiosco()["KIOSCO_AREAS"] or "")
        return [x.strip().lower() for x in crudo.split(",") if x.strip()]

    def empleados_del_puesto(k, fecha):
        """Los empleados que pueden marcar en ese puesto, sin repetidos."""
        vistos = {}
        for clave in claves_areas(k):
            ca = cfg_area(clave)
            if not ca:
                continue
            for e in nomina(ca, fecha):
                vistos[int(e.id_empleado)] = e
        return [vistos[i] for i in sorted(vistos)]

    def pin_de(id_empleado):
        try:
            return PinEmpleado.query.get(int(id_empleado))
        except Exception:
            db.session.rollback()
            return None

    def minutos_bloqueo(fila, ahora):
        """Cuántos minutos le faltan al bloqueo. 0 = no está bloqueado."""
        if fila is None or not fila.bloqueado_hasta:
            return 0
        if fila.bloqueado_hasta <= ahora:
            return 0
        return max(1, int((fila.bloqueado_hasta - ahora).total_seconds() // 60) + 1)

    def anotar_fallo(fila, c, ahora):
        """Suma un intento fallido y bloquea si se pasó. Devuelve los que le quedan."""
        maximo = int(c["PIN_INTENTOS_MAX"])
        fila.intentos = int(fila.intentos or 0) + 1
        if fila.intentos >= maximo:
            fila.bloqueado_hasta = ahora + timedelta(minutes=int(c["PIN_BLOQUEO_MIN"]))
            fila.intentos = 0
            db.session.commit()
            return 0
        db.session.commit()
        return maximo - fila.intentos

    def estado_pin(fila, ahora):
        if fila is None:
            return "sin_pin"
        if minutos_bloqueo(fila, ahora) > 0:
            return "bloqueado"
        if fila.debe_cambiar:
            return "temporal"
        return "activo"

    def nombre_de(e):
        return ("%s %s" % (getattr(e, "nombres", "") or "",
                           getattr(e, "apellidos", "") or "")).strip()

    def aviso_deuda(det):
        """
        La deuda en una frase, para el que la tiene que leer de pie frente
        al celular. Sin esto el numero es solo un numero.
        """
        if not det or not det.get("debe_minutos"):
            return None
        if det.get("vencida"):
            return ("Debes %s y se te pasó el plazo de reponerlas. "
                    "Habla con Recursos Humanos antes de que te lo descuenten."
                    % det["debe_texto"])
        dias = det.get("dias_para_reponer")
        if dias is None:
            return ("Debes %s. Repónlas quedándote horas de más." % det["debe_texto"])
        if dias <= 0:
            return ("Debes %s y hoy es el último día para reponerlas."
                    % det["debe_texto"])
        return ("Debes %s. Te quedan %d día%s para reponerlas quedándote horas de más."
                % (det["debe_texto"], dias, "" if dias == 1 else "s"))

    def empleado_a_dict(e, fecha, ahora):
        marcas = marcaciones_de(e.id_empleado, fecha)
        prog = programacion(e, fecha)
        fila = pin_de(e.id_empleado)
        # Los permisos de hoy en cualquier estado: el que más necesita
        # leer es justamente el que todavía no le aprueban.
        permisos = permisos_para_ver(e.id_empleado, fecha)
        por_permiso = tipo_por_permiso(permisos_de(e.id_empleado, fecha), ahora)
        det = saldo_detalle(e.id_empleado, fecha)
        return {
            "id_empleado": int(e.id_empleado),
            "nombres": nombre_de(e),
            "cod_ope": getattr(e, "cod_ope", None),
            "area": getattr(e, "area", None),
            "cargo": getattr(e, "cargo", None),
            "pin": estado_pin(fila, ahora),
            "minutos_bloqueo": minutos_bloqueo(fila, ahora),
            "siguiente": siguiente_tipo([m.tipo for m in marcas],
                                        bool(prog.get("refrigerio_inicio")),
                                        por_permiso),
            "hechas": [{"tipo": m.tipo, "hora": m.fecha_hora.strftime("%H:%M"),
                        "metodo": m.metodo} for m in marcas],
            # Lo que Recursos Humanos contestó, para que lo lea de pie
            # frente al celular y no se vaya sin saber.
            "permisos": [{"id": x["id"], "tipo": x["tipo"], "estado": x["estado"],
                          "desde": x["desde_hhmm"], "hasta": x["hasta_hhmm"],
                          "aviso": x["aviso"]} for x in permisos],
            "permiso_aviso": (permisos[0]["aviso"] if permisos else None),
            "ingreso": hhmm(prog.get("ingreso")),
            "salida": hhmm(prog.get("salida")),
            "refrigerio_inicio": hhmm(prog.get("refrigerio_inicio")),
            "refrigerio_fin": hhmm(prog.get("refrigerio_fin")),
            # Su banco de horas: es lo que le deja salir temprano sin
            # pasar por Recursos Humanos. Y si esta en rojo, lo que debe:
            # el que se llevo tiempo tiene que verlo cada vez que marca,
            # no enterarse el 25 cuando le llega el descuento.
            "saldo_minutos": det["saldo_minutos"],
            "debe_minutos": det["debe_minutos"],
            "debe_texto": det["debe_texto"],
            "deuda_vence_el": det["vence_el"],
            "deuda_vencida": det["vencida"],
            "deuda_aviso": aviso_deuda(det),
        }

    def sin_pase():
        return jsonify({"success": False, "sesion": False,
                        "error": "El pase del puesto venció. Vuelve a iniciar sesión en el celular."}), 401

    # ======================================================================
    # LO QUE USA EL CELULAR DE LA CASETA
    # ======================================================================
    @app.route("/api/movil/asistencia/kiosco/sesion", methods=["POST"])
    def kiosco_sesion():
        """
        Pase del puesto. Lo pide el celular de vigilancia al iniciar sesión con
        la cuenta del puesto (no con la cuenta de una persona).
        """
        try:
            datos = request.get_json(silent=True) or {}
            nombre = str(datos.get("user") or "").strip()
            clave = str(datos.get("password") or "")
            if not nombre or not clave:
                return jsonify({"success": False, "error": "Falta el usuario o la contraseña."}), 400
            u = Usuario.query.filter_by(user=nombre).first()
            valido = False
            if u is not None and u.contraseña:
                try:
                    valido = check_password_hash(u.contraseña, clave)
                except Exception:
                    valido = False
            if not valido:
                return jsonify({"success": False, "error": "Usuario o contraseña incorrectos."}), 401
            if not listo():
                return jsonify({"success": False, "error": "El servidor no tiene listas las tablas."}), 503

            k = Kiosco.query.get(u.id_usuario)
            if k is None:
                return jsonify({"success": False, "es_kiosco": False,
                                "error": "Esta cuenta no es un puesto de marcación. "
                                         "Entra con tu usuario normal."}), 409
            # Registrado pero apagado: antes contestaba lo mismo que si no
            # existiera, y desde el celular los dos casos se veían iguales.
            if not k.activo:
                return jsonify({"success": False, "es_kiosco": False,
                                "puesto_apagado": True,
                                "error": "El puesto «%s» está apagado. Enciéndelo desde "
                                         "la pantalla web, en Quiosco y PIN." % k.nombre}), 409

            # El puesto también queda atado a UN celular: si no, cualquiera con
            # la contraseña del puesto marcaría por toda la oficina desde su casa.
            enviado = str(datos.get("device_id") or "").strip()
            if not enviado:
                return jsonify({"success": False,
                                "error": "La app no envió el identificador del celular. Actualízala."}), 400
            estado_v, modelo_v = revisar_vinculo(u.id_usuario, enviado, datos.get("modelo"))
            if estado_v == "otro":
                return jsonify({"success": False, "estado": "otro", "modelo": modelo_v,
                                "error": ("Este puesto está registrado en otro celular%s. "
                                          "Pide a tu supervisor que lo libere."
                                          % ((" (" + modelo_v + ")") if modelo_v else ""))}), 403
            if estado_v == "error":
                return jsonify({"success": False,
                                "error": "No se pudo comprobar el celular. Intenta de nuevo."}), 503

            ahora = ahora_lima()
            k.device_id = enviado[:120]
            k.ultimo_uso = ahora
            db.session.commit()

            dev_v, vinc_el = _vinculo_vigente(u.id_usuario)
            c = c_kiosco()
            token = firmador.dumps({
                "u": u.id_usuario,
                "h": huella_clave(u),
                "d": dev_v or enviado,
                "v": vinc_el or "",
            })
            log.info("[QUIOSCO] pase entregado al puesto %s (%s)", k.nombre, u.user)
            return jsonify({
                "success": True, "token": token, "es_kiosco": True,
                "puesto": {"id_usuario": int(u.id_usuario), "nombre": k.nombre,
                           "areas": claves_areas(k)},
                "reglas": {
                    "pin_largo": int(c["PIN_LARGO"]),
                    "pin_intentos_max": int(c["PIN_INTENTOS_MAX"]),
                    "exige_selfie": bool(int(c["KIOSCO_EXIGE_SELFIE"])),
                },
            }), 200
        except Exception:
            db.session.rollback()
            log.error("Quiosco: error entregando el pase:\n%s", traceback.format_exc())
            return jsonify({"success": False, "error": "No se pudo activar el puesto."}), 500

    @app.route("/api/movil/asistencia/kiosco/empleados", methods=["GET"])
    def kiosco_empleados():
        """La lista del puesto, con lo que a cada uno le toca marcar ahora."""
        k, u, _dev, err = usuario_kiosco()
        if err is not None:
            return err
        if not listo():
            return jsonify({"success": False, "error": "El servidor no tiene listas las tablas."}), 503
        try:
            ahora = ahora_lima()
            fecha = ahora.date()
            lista = [empleado_a_dict(e, fecha, ahora) for e in empleados_del_puesto(k, fecha)]
            lista.sort(key=lambda x: (x["nombres"] or "").upper())
            c = c_kiosco()
            return jsonify({
                "success": True,
                "ahora": ahora.strftime("%Y-%m-%d %H:%M:%S"),
                "puesto": {"nombre": k.nombre, "areas": claves_areas(k)},
                "empleados": lista,
                "reglas": {"pin_largo": int(c["PIN_LARGO"]),
                           "exige_selfie": bool(int(c["KIOSCO_EXIGE_SELFIE"]))},
            }), 200
        except Exception:
            db.session.rollback()
            log.error("Quiosco: error armando la lista:\n%s", traceback.format_exc())
            return jsonify({"success": False, "error": "No se pudo cargar la lista del puesto."}), 500

    @app.route("/api/movil/asistencia/kiosco/marcar", methods=["POST"])
    def kiosco_marcar():
        """
        Marcación hecha en el puesto: nombre de la lista + PIN del empleado +
        foto. Queda con metodo KIOSCO y la bandera "kiosco": a la vista, nunca
        disfrazada de marcación hecha con huella propia.
        """
        datos = request.get_json(silent=True) or {}
        k, u, enviado, err = usuario_kiosco(datos)
        if err is not None:
            return err
        if not listo():
            return jsonify({"success": False, "error": "El servidor no tiene listas las tablas."}), 503
        try:
            c = c_kiosco()
            ahora = ahora_lima()
            fecha = ahora.date()

            # --- el empleado tiene que ser de este puesto ---------------------
            try:
                id_emp = int(datos.get("id_empleado") or 0)
            except (TypeError, ValueError):
                id_emp = 0
            permitidos = {int(e.id_empleado): e for e in empleados_del_puesto(k, fecha)}
            emp = permitidos.get(id_emp)
            if emp is None:
                return jsonify({"success": False,
                                "error": "Ese trabajador no marca en este puesto."}), 403
            if esta_cesado(emp, fecha):
                return jsonify({"success": False,
                                "error": "Esa ficha está dada de baja. Habla con Recursos Humanos."}), 409

            # --- el PIN -------------------------------------------------------
            fila = pin_de(emp.id_empleado)
            if fila is None:
                return jsonify({"success": False, "sin_pin": True,
                                "error": "Todavía no tienes PIN. Pídelo a Recursos Humanos."}), 409
            faltan = minutos_bloqueo(fila, ahora)
            if faltan > 0:
                return jsonify({"success": False, "bloqueado": True, "minutos": faltan,
                                "error": "Tu PIN quedó bloqueado por intentos fallidos. "
                                         "Espera %d minuto(s) o pide a tu supervisor que lo desbloquee."
                                         % faltan}), 429
            pin = str(datos.get("pin") or "").strip()
            if not pin_coincide(pin, fila.hash_pin, fila.sal, fila.vueltas):
                quedan = anotar_fallo(fila, c, ahora)
                log.warning("[QUIOSCO] PIN incorrecto para el empleado %s en el puesto %s",
                            emp.id_empleado, k.nombre)
                if quedan <= 0:
                    return jsonify({"success": False, "bloqueado": True,
                                    "minutos": int(c["PIN_BLOQUEO_MIN"]),
                                    "error": "PIN incorrecto. Quedó bloqueado %d minutos."
                                             % int(c["PIN_BLOQUEO_MIN"])}), 429
                return jsonify({"success": False,
                                "error": "PIN incorrecto. Te quedan %d intento(s)." % quedan}), 401
            if fila.debe_cambiar:
                return jsonify({"success": False, "debe_cambiar": True,
                                "error": "Ese PIN es el temporal que te dio Recursos Humanos. "
                                         "Crea el tuyo ahora: desde ahí, solo tú lo sabrás."}), 409

            # --- la foto ------------------------------------------------------
            selfie_b64 = datos.get("selfie")
            banderas = ["kiosco"]
            if not selfie_b64:
                if int(c["KIOSCO_EXIGE_SELFIE"]):
                    return jsonify({"success": False, "falta_foto": True,
                                    "error": "Falta la foto. En este puesto la foto es obligatoria: "
                                             "es la prueba de que marcaste tú."}), 400
                banderas.append("sin_selfie")

            # --- el tipo y el orden -------------------------------------------
            previas = marcaciones_de(emp.id_empleado, fecha)
            hechas = [m.tipo for m in previas]
            prog = programacion(emp, fecha)
            tipo = str(datos.get("tipo") or "").strip().upper()
            if not tipo:
                tipo = siguiente_tipo(
                    hechas, bool(prog.get("refrigerio_inicio")),
                    tipo_por_permiso(permisos_de(emp.id_empleado, fecha), ahora)) or ""
            if tipo not in TIPOS:
                return jsonify({"success": False,
                                "error": "Ya marcaste todo lo de hoy."}), 409
            ok, mensaje = validar_orden(tipo, hechas)
            if not ok:
                repetida = next((m for m in previas if m.tipo == tipo and
                                 abs(minutos_entre(m.fecha_hora, ahora)) <=
                                 int(c["IDEMPOTENCIA_MIN"])), None)
                if repetida is not None:
                    return jsonify({"success": True, "repetida": True,
                                    "marcacion": marcacion_a_dict(repetida),
                                    "mensaje": "Esa marcación ya estaba registrada."}), 200
                return jsonify({"success": False, "error": mensaje}), 409

            # --- ubicación: el puesto es fijo, pero si el celular se va de la
            #     caseta la geocerca lo delata ----------------------------------
            lat = num(datos.get("lat"), -90, 90)
            lon = num(datos.get("lon"), -180, 180)
            acc = num(datos.get("acc"), 0, 100000)
            if lat is None or lon is None or (lat == 0 and lon == 0):
                lat = lon = None
                banderas.append("sin_gps")
            elif acc is not None and acc > float(c["PRECISION_MAX_M"]):
                banderas.append("precision_mala")
            if bool(datos.get("mock")):
                banderas.append("gps_falso")
            cercas = cercas_activas()
            cerca, distancia, dentro = geocerca_mas_cercana(lat, lon, cercas,
                                                            getattr(emp, "area", None))
            if cercas and lat is not None and not dentro:
                banderas.append("fuera_de_zona")

            # El reloj del celular solo se guarda como referencia: la hora que
            # vale es la del servidor.
            t_ms = num(datos.get("t"))
            fh_disp = None
            if t_ms:
                try:
                    fh_disp = ms_a_lima(t_ms)
                    if abs((ahora - fh_disp).total_seconds()) * 1000 > float(c["DESFASE_RELOJ_MS"]):
                        banderas.append("reloj_desfasado")
                except Exception:
                    fh_disp = None

            ruta_selfie = guardar_selfie(emp.id_empleado, fecha, tipo, selfie_b64) if selfie_b64 else None
            if not ruta_selfie and int(c["KIOSCO_EXIGE_SELFIE"]):
                return jsonify({"success": False, "falta_foto": True,
                                "error": "La foto no es válida o está dañada. Tómala nuevamente: "
                                         "en este puesto la foto es obligatoria."}), 400
            if not ruta_selfie and "sin_selfie" not in banderas:
                banderas.append("sin_selfie")

            nota = str(datos.get("nota"))[:255] if datos.get("nota") else None
            marca = Marcacion(
                id_empleado=emp.id_empleado,
                id_usuario=None,                      # no se autenticó como usuario: fue el puesto
                area=getattr(emp, "area", None), fecha=fecha, tipo=tipo,
                fecha_hora=ahora.replace(microsecond=0), fecha_hora_dispositivo=fh_disp,
                recibido=ahora, diferida=False, metodo="KIOSCO",
                lat=lat, lon=lon, precision_m=acc,
                id_geocerca=(cerca["id"] if cerca else None),
                distancia_m=(int(distancia) if distancia is not None else None),
                dentro_zona=(None if lat is None else bool(dentro)),
                device_id=enviado[:120] or None, firma_ok=None, selfie=ruta_selfie,
                banderas=",".join(banderas)[:500], nota=nota,
                registrado_por=u.id_usuario, anulada=False)
            db.session.add(marca)
            db.session.flush()

            fila.ultimo_uso = ahora
            fila.intentos = 0
            k.ultimo_uso = ahora
            j = recalcular_dia(emp, fecha, c)
            if sincronizar_planilla_auto is not None:
                sincronizar_planilla_auto(emp, fecha, j)
            if tipo == "SALIDA" and j.minutos_sobretiempo and anotar_sobretiempo is not None:
                anotar_sobretiempo(emp, fecha, j.minutos_sobretiempo, marca.id, c)
            db.session.commit()

            marcas = marcaciones_de(emp.id_empleado, fecha)
            log.info("[QUIOSCO] %s marcó %s en el puesto %s", emp.id_empleado, tipo, k.nombre)
            return jsonify({
                "success": True,
                "mensaje": "Listo, %s. Quedó registrada tu %s." % (
                    (nombre_de(emp).split(" ")[0] or "").title(),
                    NOMBRE_MARCA.get(tipo, tipo.replace("_", " ").lower())),
                "marcacion": marcacion_a_dict(marca),
                "jornada": jornada_a_dict(j),
                "siguiente": siguiente_tipo(
                    [m.tipo for m in marcas], bool(prog.get("refrigerio_inicio")),
                    tipo_por_permiso(permisos_de(emp.id_empleado, fecha), ahora)),
                "avisos": [b for b in banderas if b != "kiosco"],
            }), 200
        except (TypeError, ValueError):
            db.session.rollback()
            return jsonify({"success": False, "error": "Datos no válidos."}), 400
        except Exception:
            db.session.rollback()
            log.error("Quiosco: error marcando:\n%s", traceback.format_exc())
            return jsonify({"success": False, "error": "No se pudo registrar la marcación."}), 500

    @app.route("/api/movil/asistencia/kiosco/cambiar_pin", methods=["POST"])
    def kiosco_cambiar_pin():
        """
        El empleado cambia su PIN en el propio puesto. Esto es lo que hace que
        el PIN sea SUYO: después de este paso, Recursos Humanos ya no lo sabe.
        """
        datos = request.get_json(silent=True) or {}
        k, u, _dev, err = usuario_kiosco(datos)
        if err is not None:
            return err
        if not listo():
            return jsonify({"success": False, "error": "El servidor no tiene listas las tablas."}), 503
        try:
            c = c_kiosco()
            ahora = ahora_lima()
            fecha = ahora.date()

            try:
                id_emp = int(datos.get("id_empleado") or 0)
            except (TypeError, ValueError):
                id_emp = 0
            permitidos = {int(e.id_empleado) for e in empleados_del_puesto(k, fecha)}
            if id_emp not in permitidos:
                return jsonify({"success": False,
                                "error": "Ese trabajador no marca en este puesto."}), 403

            fila = pin_de(id_emp)
            if fila is None:
                return jsonify({"success": False, "sin_pin": True,
                                "error": "Todavía no tienes PIN. Pídelo a Recursos Humanos."}), 409
            faltan = minutos_bloqueo(fila, ahora)
            if faltan > 0:
                return jsonify({"success": False, "bloqueado": True, "minutos": faltan,
                                "error": "Tu PIN está bloqueado. Espera %d minuto(s)." % faltan}), 429

            actual = str(datos.get("pin") or "").strip()
            if not pin_coincide(actual, fila.hash_pin, fila.sal, fila.vueltas):
                quedan = anotar_fallo(fila, c, ahora)
                if quedan <= 0:
                    return jsonify({"success": False, "bloqueado": True,
                                    "minutos": int(c["PIN_BLOQUEO_MIN"]),
                                    "error": "PIN incorrecto. Quedó bloqueado %d minutos."
                                             % int(c["PIN_BLOQUEO_MIN"])}), 429
                return jsonify({"success": False,
                                "error": "El PIN actual no es correcto. Te quedan %d intento(s)." % quedan}), 401

            # Modo solo verificación: la app comprueba que el PIN temporal es
            # auténtico ANTES de mostrar la pantalla "Crea tu PIN".
            if bool(datos.get("solo_verificar")):
                fila.intentos = 0
                db.session.commit()
                return jsonify({"success": True, "valido": True,
                                "debe_cambiar": bool(fila.debe_cambiar)}), 200

            nuevo = str(datos.get("pin_nuevo") or "").strip()
            bien, motivo = pin_forma_ok(nuevo, int(c["PIN_LARGO"]))
            if not bien:
                return jsonify({"success": False, "error": motivo}), 400
            if nuevo == actual:
                return jsonify({"success": False,
                                "error": "El PIN nuevo tiene que ser distinto al anterior."}), 400

            sal = secrets.token_hex(16)
            vueltas = int(c["PIN_VUELTAS"])
            fila.sal = sal
            fila.vueltas = vueltas
            fila.hash_pin = hash_pin(nuevo, sal, vueltas)
            fila.debe_cambiar = False
            fila.cambiado_el = ahora
            fila.intentos = 0
            fila.bloqueado_hasta = None
            db.session.commit()
            log.info("[QUIOSCO] el empleado %s cambió su PIN en el puesto %s", id_emp, k.nombre)
            return jsonify({"success": True,
                            "mensaje": "Tu PIN quedó cambiado. Solo tú lo sabes: no se lo des a nadie."}), 200
        except Exception:
            db.session.rollback()
            log.error("Quiosco: error cambiando el PIN:\n%s", traceback.format_exc())
            return jsonify({"success": False, "error": "No se pudo cambiar el PIN."}), 500


    @app.route("/api/movil/asistencia/kiosco/permiso", methods=["POST"])
    def kiosco_permiso():
        """
        El caso que pediste desde el primer día: el trabajador quiere salir
        antes. Si tiene horas acumuladas, el sistema le ofrece compensarlas y
        se resuelve ahí mismo; si no le alcanzan, lo que falte pasa a Recursos
        Humanos. Y si alcanzan solo para una parte, se parte en dos: lo que
        cubre el saldo y lo que va a RRHH.

        Sirve también al revés: llegó tarde y quiere justificar esos minutos.

        Va con PIN, igual que marcar: pedir un permiso es un acto del
        trabajador, no del vigilante que está parado al lado.

        Con "consultar": true no crea nada, solo responde qué le ofrece el
        sistema. Así el trabajador ve el trato ANTES de aceptarlo.
        """
        datos = request.get_json(silent=True) or {}
        k, u, _dev, err = usuario_kiosco(datos)
        if err is not None:
            return err
        if not listo():
            return jsonify({"success": False, "error": "El servidor no tiene listas las tablas."}), 503
        try:
            c = c_kiosco()
            ahora = ahora_lima()
            fecha = ahora.date()

            # --- quién es, y si marca en este puesto -------------------------
            try:
                id_emp = int(datos.get("id_empleado") or 0)
            except (TypeError, ValueError):
                id_emp = 0
            permitidos = {int(e.id_empleado): e for e in empleados_del_puesto(k, fecha)}
            emp = permitidos.get(id_emp)
            if emp is None:
                return jsonify({"success": False,
                                "error": "Ese trabajador no marca en este puesto."}), 403
            if esta_cesado(emp, fecha):
                return jsonify({"success": False,
                                "error": "Esa ficha está dada de baja. Habla con Recursos Humanos."}), 409

            # --- el PIN -------------------------------------------------------
            fila = pin_de(emp.id_empleado)
            if fila is None:
                return jsonify({"success": False, "sin_pin": True,
                                "error": "Todavía no tienes PIN. Pídelo a Recursos Humanos."}), 409
            faltan = minutos_bloqueo(fila, ahora)
            if faltan > 0:
                return jsonify({"success": False, "bloqueado": True, "minutos": faltan,
                                "error": "Tu PIN está bloqueado. Espera %d minuto(s)." % faltan}), 429
            pin = str(datos.get("pin") or "").strip()
            if not pin_coincide(pin, fila.hash_pin, fila.sal, fila.vueltas):
                quedan = anotar_fallo(fila, c, ahora)
                if quedan <= 0:
                    return jsonify({"success": False, "bloqueado": True,
                                    "minutos": int(c["PIN_BLOQUEO_MIN"]),
                                    "error": "PIN incorrecto. Quedó bloqueado %d minutos."
                                             % int(c["PIN_BLOQUEO_MIN"])}), 429
                return jsonify({"success": False,
                                "error": "PIN incorrecto. Te quedan %d intento(s)." % quedan}), 401
            if fila.debe_cambiar:
                return jsonify({"success": False, "debe_cambiar": True,
                                "error": "Primero crea tu PIN propio. Márcalo y te lo pide."}), 409

            # --- de cuántos minutos estamos hablando --------------------------
            prog = programacion(emp, fecha)
            if not prog.get("laborable", True):
                return jsonify({"success": False,
                                "error": "Hoy no es día laborable para ti."}), 409

            def momento(texto):
                """'HH:MM' de hoy, con la misma zona horaria que el reloj del servidor."""
                if not texto:
                    return None
                try:
                    partes = str(texto).split(":")
                    return ahora.replace(hour=int(partes[0]), minute=int(partes[1]),
                                         second=0, microsecond=0)
                except (TypeError, ValueError, IndexError):
                    return None

            # La misma puerta que usa el celular personal: solo pasan los
            # tipos que el motor de planilla sabe honrar, y los nombres
            # viejos se traducen. Un permiso con el nombre equivocado se
            # guardaria igual y no descontaria nada, y el trabajador se
            # quedaria creyendo que esta cubierto.
            tipo, motivo_tipo = tipo_permiso_ok(datos.get("tipo"))
            if tipo is None:
                return jsonify({"success": False, "error": motivo_tipo}), 400
            if tipo == "SALIDA_TEMPRANA":
                fin = momento(hhmm(prog.get("salida")))
                if fin is None:
                    return jsonify({"success": False,
                                    "error": "Tu ficha no tiene hora de salida cargada. "
                                             "Habla con Recursos Humanos."}), 409
                if fin <= ahora:
                    return jsonify({"success": False,
                                    "error": "Tu hora de salida ya pasó: no hace falta permiso."}), 409
                desde, hasta = ahora, fin
            elif tipo == "SALIDA_RETORNO":
                # "Salgo a las 10 y vuelvo a las 11": el caso más común de
                # todos, y no tenía por dónde entrar. El trabajador dice
                # cuánto va a tardar; la hora de inicio es ahora.
                try:
                    cuanto = int(datos.get("minutos") or 0)
                except (TypeError, ValueError):
                    cuanto = 0
                if cuanto < 15 or cuanto > 480:
                    return jsonify({"success": False,
                                    "error": "Dime cuánto vas a tardar, entre 15 minutos "
                                             "y 8 horas."}), 400
                fin = momento(hhmm(prog.get("salida")))
                vuelta = ahora + timedelta(minutes=cuanto)
                if fin is not None and vuelta > fin:
                    return jsonify({"success": False,
                                    "error": "Si vuelves después de tu hora de salida, eso "
                                             "es una salida temprana, no un permiso con "
                                             "retorno."}), 409
                desde, hasta = ahora, vuelta
            elif tipo == "INGRESO_TARDE":
                ini = momento(hhmm(prog.get("ingreso")))
                if ini is None:
                    return jsonify({"success": False,
                                    "error": "Tu ficha no tiene hora de ingreso cargada. "
                                             "Habla con Recursos Humanos."}), 409
                if ini >= ahora:
                    return jsonify({"success": False,
                                    "error": "Todavía no es tu hora de ingreso: "
                                             "no hay nada que justificar."}), 409
                desde, hasta = ini, ahora
            else:
                return jsonify({"success": False,
                                "error": "Desde el puesto solo se piden los permisos de hoy "
                                         "mismo: salir antes, salir y volver, o justificar la "
                                         "llegada tarde. Los de día completo, vacaciones y "
                                         "licencias los registra Recursos Humanos."}), 400

            pedidos = minutos_entre(desde, hasta)
            saldo = saldo_minutos(emp.id_empleado, fecha)
            det = saldo_detalle(emp.id_empleado, fecha)
            opcion = opciones_salida_temprana(
                saldo, pedidos, c,
                debe_minutos=det["debe_minutos"], deuda_vencida=det["vencida"])
            opcion["aviso_deuda"] = aviso_deuda(det)

            # --- solo mirar: el trabajador ve el trato antes de aceptarlo -----
            if bool(datos.get("consultar")):
                fila.ultimo_uso = ahora
                fila.intentos = 0
                db.session.commit()
                return jsonify({
                    "success": True, "consulta": True, "tipo": tipo,
                    "minutos_pedidos": pedidos,
                    "texto_pedidos": texto_minutos(pedidos),
                    "desde": desde.strftime("%H:%M"), "hasta": hasta.strftime("%H:%M"),
                    "opcion": opcion,
                }), 200

            # --- crearlo de verdad ---------------------------------------------
            quiere_compensar = bool(datos.get("compensar"))
            compensar_solicitado = opcion["minutos_compensables"] if quiere_compensar else 0
            estado = "SOLICITADO"
            if compensar_solicitado >= pedidos and opcion["automatico"]:
                estado = "APROBADO"     # le alcanzó el saldo y la política lo permite
            # Solo se graba en minutos_compensados lo realmente descontado en
            # banco_horas (estado == APROBADO). Si queda SOLICITADO debe ser 0
            # para evitar devoluciones falsas o cobros omitidos en RRHH.
            compensar = compensar_solicitado if estado == "APROBADO" else 0

            pz = Permiso(
                id_empleado=emp.id_empleado, tipo=tipo, desde=desde, hasta=hasta,
                con_goce=bool(datos.get("con_goce", True)),
                minutos_compensados=compensar,
                estado_planilla=("DC" if (estado == "APROBADO" and compensar >= pedidos) else None),
                motivo=(str(datos.get("motivo"))[:255] if datos.get("motivo") else None),
                estado=estado, origen="KIOSCO",
                solicitado_por=u.id_usuario, solicitado_el=ahora,
                resuelto_por=(u.id_usuario if estado == "APROBADO" else None),
                resuelto_el=(ahora if estado == "APROBADO" else None),
                respuesta=("Compensado con tu saldo de horas" if estado == "APROBADO" else None))
            db.session.add(pz)
            db.session.flush()

            if estado == "APROBADO":
                if compensar:
                    db.session.add(BancoHoras(
                        id_empleado=emp.id_empleado, fecha=desde.date(), minutos=-compensar,
                        tipo="COMPENSACION", estado="RATIFICADO", id_permiso=pz.id,
                        registrado_por=u.id_usuario, registrado_el=ahora,
                        ratificado_por=u.id_usuario, ratificado_el=ahora,
                        nota="Compensado desde el puesto de marcación"))
                db.session.flush()
                j_p = recalcular_dia(emp, fecha, c)
                if sincronizar_planilla_auto is not None:
                    sincronizar_planilla_auto(emp, fecha, j_p)

            fila.ultimo_uso = ahora
            fila.intentos = 0
            k.ultimo_uso = ahora
            db.session.commit()

            det_post = saldo_detalle(emp.id_empleado, fecha)
            log.info("[QUIOSCO] %s pidió %s (%s min, %s compensados) en el puesto %s",
                     emp.id_empleado, tipo, pedidos, compensar, k.nombre)
            return jsonify({
                "success": True, "id_permiso": pz.id, "estado": pz.estado,
                "minutos_pedidos": pedidos,
                "minutos_compensados": compensar,
                "minutos_a_rrhh": max(0, pedidos - compensar),
                "saldo_minutos": det_post["saldo_minutos"],
                "debe_minutos": det_post["debe_minutos"],
                "debe_texto": det_post["debe_texto"],
                "mensaje": (pz.respuesta or
                            ("Tu solicitud quedó registrada. Recursos Humanos la revisará."
                             + (" Si te la aprueban a cuenta, quedas debiendo %s."
                                % texto_minutos(max(0, pedidos - compensar_solicitado))
                                if opcion.get("puede_deber") else ""))),
            }), 200
        except (TypeError, ValueError):
            db.session.rollback()
            return jsonify({"success": False, "error": "Datos no válidos."}), 400
        except Exception:
            db.session.rollback()
            log.error("Quiosco: error con el permiso:\n%s", traceback.format_exc())
            return jsonify({"success": False, "error": "No se pudo registrar tu solicitud."}), 500

    # ======================================================================
    # LO QUE USA LA PANTALLA WEB (supervisor / RRHH)
    # ======================================================================
    @app.route("/api/asistencia/pines", methods=["GET"])
    def asistencia_pines():
        """Estado del PIN de cada empleado de un área. Nunca devuelve el PIN."""
        yo = usuario_web()
        if yo is None:
            return jsonify({"success": False, "error": "Sesión expirada. Inicia sesión nuevamente."}), 401
        if not _sup(yo, reglas(), "ver"):
            return sin_permiso()
        if not listo():
            return jsonify({"success": False, "error": "El servidor no tiene listas las tablas."}), 503
        try:
            ahora = ahora_lima()
            fecha = ahora.date()
            clave = str(request.args.get("area") or "").strip().lower()
            if clave and not puede_area(yo, clave):
                return sin_permiso()
            if clave:
                claves = [clave]
            else:
                defecto = [x.strip().lower() for x
                           in str(c_kiosco()["KIOSCO_AREAS"] or "").split(",")
                           if x.strip()]
                claves = [x for x in defecto if puede_area(yo, x)]
                if not claves and claves_permitidas is not None:
                    claves = list(claves_permitidas(yo))
            vistos = {}
            for cl in claves:
                ca = cfg_area(cl)
                if not ca:
                    continue
                for e in nomina(ca, fecha):
                    vistos[int(e.id_empleado)] = e
            lista = []
            for i in sorted(vistos):
                e = vistos[i]
                fila = pin_de(i)
                lista.append({
                    "id_empleado": i, "nombres": nombre_de(e),
                    "cod_ope": getattr(e, "cod_ope", None), "area": getattr(e, "area", None),
                    "pin": estado_pin(fila, ahora),
                    "minutos_bloqueo": minutos_bloqueo(fila, ahora),
                    "creado_el": fila.creado_el.strftime("%Y-%m-%d %H:%M") if fila and fila.creado_el else None,
                    "cambiado_el": fila.cambiado_el.strftime("%Y-%m-%d %H:%M") if fila and fila.cambiado_el else None,
                    "ultimo_uso": fila.ultimo_uso.strftime("%Y-%m-%d %H:%M") if fila and fila.ultimo_uso else None,
                })
            lista.sort(key=lambda x: (x["nombres"] or "").upper())
            return jsonify({"success": True, "empleados": lista,
                            "pin_largo": int(c_kiosco()["PIN_LARGO"])}), 200
        except Exception:
            db.session.rollback()
            log.error("Quiosco: error listando los PIN:\n%s", traceback.format_exc())
            return jsonify({"success": False, "error": "No se pudo consultar los PIN."}), 500

    @app.route("/api/asistencia/pin", methods=["POST"])
    def asistencia_pin():
        """
        generar    -> crea un PIN temporal y lo devuelve UNA sola vez, para
                      entregárselo al trabajador. Él está obligado a cambiarlo.
        desbloquear-> borra los intentos fallidos.
        quitar     -> borra el PIN (el trabajador queda sin poder marcar en el puesto).
        """
        yo = usuario_web()
        if yo is None:
            return jsonify({"success": False, "error": "Sesión expirada. Inicia sesión nuevamente."}), 401
        if not _sup(yo, reglas(), "gestionar"):
            return sin_permiso()
        if not listo():
            return jsonify({"success": False, "error": "El servidor no tiene listas las tablas."}), 503
        try:
            datos = request.get_json(silent=True) or {}
            accion = str(datos.get("accion") or "").strip().lower()
            emp = Empleado.query.get(int(datos.get("id_empleado") or 0))
            if emp is None:
                return jsonify({"success": False, "error": "No se encontró al empleado."}), 404
            if not puede_empleado(yo, emp):
                return sin_permiso()
            c = c_kiosco()
            ahora = ahora_lima()
            fila = pin_de(emp.id_empleado)

            if accion == "generar":
                pin = pin_al_azar(int(c["PIN_LARGO"]))
                sal = secrets.token_hex(16)
                vueltas = int(c["PIN_VUELTAS"])
                if fila is None:
                    fila = PinEmpleado(id_empleado=emp.id_empleado, creado_el=ahora)
                    db.session.add(fila)
                fila.hash_pin = hash_pin(pin, sal, vueltas)
                fila.sal = sal
                fila.vueltas = vueltas
                fila.debe_cambiar = True
                fila.creado_por = yo.id_usuario
                fila.creado_el = ahora
                fila.cambiado_el = None
                fila.intentos = 0
                fila.bloqueado_hasta = None
                db.session.commit()
                log.warning("[QUIOSCO] %s generó PIN temporal para el empleado %s",
                            yo.user, emp.id_empleado)
                return jsonify({
                    "success": True, "pin": pin, "temporal": True,
                    "mensaje": "Entrégale este PIN al trabajador. La primera vez que marque, "
                               "el sistema lo va a obligar a cambiarlo: desde ahí, solo él lo sabe.",
                }), 200

            if fila is None:
                return jsonify({"success": False, "error": "Ese trabajador no tiene PIN."}), 404

            if accion == "desbloquear":
                fila.intentos = 0
                fila.bloqueado_hasta = None
                db.session.commit()
                log.info("[QUIOSCO] %s desbloqueó el PIN del empleado %s", yo.user, emp.id_empleado)
                return jsonify({"success": True, "mensaje": "PIN desbloqueado."}), 200

            if accion == "quitar":
                db.session.delete(fila)
                db.session.commit()
                log.warning("[QUIOSCO] %s quitó el PIN del empleado %s", yo.user, emp.id_empleado)
                return jsonify({"success": True,
                                "mensaje": "PIN borrado. Ese trabajador ya no puede marcar en el puesto."}), 200

            return jsonify({"success": False, "error": "Acción no válida."}), 400
        except (TypeError, ValueError):
            return jsonify({"success": False, "error": "Datos no válidos."}), 400
        except Exception:
            db.session.rollback()
            log.error("Quiosco: error con el PIN:\n%s", traceback.format_exc())
            return jsonify({"success": False, "error": "No se pudo hacer el cambio."}), 500

    @app.route("/api/asistencia/kioscos", methods=["GET"])
    def asistencia_kioscos():
        """Los puestos de marcación registrados."""
        yo = usuario_web()
        if yo is None:
            return jsonify({"success": False, "error": "Sesión expirada. Inicia sesión nuevamente."}), 401
        if not _sup(yo, reglas(), "ver"):
            return sin_permiso()
        if not listo():
            return jsonify({"success": False, "error": "El servidor no tiene listas las tablas."}), 503
        try:
            lista = []
            for k in Kiosco.query.all():
                areas_k = claves_areas(k)
                if tiene_restriccion_area and areas_k and not any(puede_area(yo, a) for a in areas_k):
                    continue
                u = Usuario.query.get(k.id_usuario)
                lista.append({
                    "id_usuario": int(k.id_usuario),
                    "user": getattr(u, "user", None),
                    "nombre": k.nombre, "areas": areas_k,
                    "activo": bool(k.activo),
                    "device_id": (k.device_id[-6:] if k.device_id else None),
                    "ultimo_uso": k.ultimo_uso.strftime("%Y-%m-%d %H:%M") if k.ultimo_uso else None,
                })
            lista.sort(key=lambda x: (x["nombre"] or "").upper())
            return jsonify({"success": True, "kioscos": lista,
                            "areas_por_defecto": str(c_kiosco()["KIOSCO_AREAS"] or "")}), 200
        except Exception:
            db.session.rollback()
            log.error("Quiosco: error listando los puestos:\n%s", traceback.format_exc())
            return jsonify({"success": False, "error": "No se pudo consultar los puestos."}), 500

    @app.route("/api/asistencia/kiosco", methods=["POST"])
    def asistencia_kiosco_guardar():
        """
        Registra o cambia un puesto. `soltar_celular` borra el vínculo para que
        el puesto se pueda pasar a otro equipo.
        """
        yo = usuario_web()
        if yo is None:
            return jsonify({"success": False, "error": "Sesión expirada. Inicia sesión nuevamente."}), 401
        if not _sup(yo, reglas(), "gestionar"):
            return sin_permiso()
        if not listo():
            return jsonify({"success": False, "error": "El servidor no tiene listas las tablas."}), 503
        try:
            datos = request.get_json(silent=True) or {}
            nombre_usuario = str(datos.get("user") or "").strip()
            u = Usuario.query.filter_by(user=nombre_usuario).first() if nombre_usuario else None
            if u is None:
                try:
                    u = Usuario.query.get(int(datos.get("id_usuario") or 0))
                except (TypeError, ValueError):
                    u = None
            if u is None:
                return jsonify({"success": False,
                                "error": "No se encontró esa cuenta de usuario."}), 404

            ahora = ahora_lima()
            k = Kiosco.query.get(u.id_usuario)
            if k is not None and tiene_restriccion_area:
                areas_existentes = claves_areas(k)
                if areas_existentes and not all(puede_area(yo, a) for a in areas_existentes):
                    return sin_permiso()
            if datos.get("soltar_celular"):
                if k is None:
                    return jsonify({"success": False, "error": "Ese puesto no está registrado."}), 404
                try:
                    from sqlalchemy import text
                    db.session.execute(text("DELETE FROM vinculo_dispositivo WHERE id_usuario = :u"),
                                       {"u": u.id_usuario})
                    k.device_id = None
                    db.session.commit()
                except Exception:
                    db.session.rollback()
                    raise
                log.warning("[QUIOSCO] %s soltó el celular del puesto %s", yo.user, k.nombre)
                return jsonify({"success": True,
                                "mensaje": "Celular liberado. El próximo equipo que inicie sesión "
                                           "con esa cuenta queda registrado como el puesto."}), 200

            nuevas_areas_val = None
            if datos.get("areas") is not None:
                crudo = datos.get("areas")
                if isinstance(crudo, (list, tuple)):
                    crudo = ",".join(str(x) for x in crudo)
                nuevas_areas_val = [x.strip().lower() for x in str(crudo).split(",")
                                    if x.strip() and cfg_area(x.strip().lower())]
            areas_objetivo = (nuevas_areas_val if nuevas_areas_val
                              else [x.strip().lower() for x
                                    in str(c_kiosco()["KIOSCO_AREAS"] or "").split(",")
                                    if x.strip()])
            if tiene_restriccion_area and areas_objetivo:
                if not all(puede_area(yo, a) for a in areas_objetivo):
                    return sin_permiso()

            if k is None:
                k = Kiosco(id_usuario=u.id_usuario, creado_por=yo.id_usuario, creado_el=ahora)
                db.session.add(k)
            if datos.get("nombre") is not None:
                k.nombre = (str(datos.get("nombre")).strip() or "Puesto de marcación")[:100]
            if not k.nombre:
                k.nombre = "Puesto de marcación"
            if nuevas_areas_val is not None:
                k.areas = (",".join(nuevas_areas_val))[:255]
            if datos.get("activo") is not None:
                k.activo = bool(datos.get("activo"))
            db.session.commit()
            log.warning("[QUIOSCO] %s guardó el puesto %s (cuenta %s, áreas %s)",
                        yo.user, k.nombre, u.user, k.areas)
            return jsonify({"success": True,
                            "kiosco": {"id_usuario": int(k.id_usuario), "user": u.user,
                                       "nombre": k.nombre, "areas": claves_areas(k),
                                       "activo": bool(k.activo)},
                            "mensaje": "Puesto guardado. Inicia sesión en el celular de la caseta "
                                       "con esa cuenta."}), 200
        except (TypeError, ValueError):
            return jsonify({"success": False, "error": "Datos no válidos."}), 400
        except Exception:
            db.session.rollback()
            log.error("Quiosco: error guardando el puesto:\n%s", traceback.format_exc())
            return jsonify({"success": False, "error": "No se pudo guardar el puesto."}), 500

    log.info("Quiosco de asistencia registrado (PIN + foto, metodo KIOSCO)")
    return {"PinEmpleado": PinEmpleado, "Kiosco": Kiosco,
            "asegurar_kiosco": asegurar_kiosco, "pin_de": pin_de}
