# -*- coding: utf-8 -*-
"""
VERIFICACION DEL MODULO DE ASISTENCIA
=====================================
Comprueba las reglas de asistencia SIN tocar la base de datos de produccion:
arma una base sqlite temporal, la usa y la borra sola.

    python verificar_asistencia.py

Cada linea "OK" de abajo es una regla escrita: tolerancia de ingreso, permiso de
ingreso tarde, sobretiempo, compensacion con el banco de horas, olvido de salida,
domingo trabajado, turno nocturno, otro celular, ubicacion simulada, etc.
Conviene correrlo cada vez que se cambie una regla, para ver que no se rompio otra.
"""
import base64
import importlib.util
import os
import sys
from datetime import date, datetime, time as hora_t, timedelta

AQUI = os.path.dirname(os.path.abspath(__file__))
RUTA = os.path.join(AQUI, "app", "asistencia_movil.py")
if not os.path.exists(RUTA):
    print("No encuentro app/asistencia_movil.py junto a este script.")
    raise SystemExit(2)
# app/ entra al path y el modulo se registra con su nombre: asi el quiosco
# (asistencia_kiosco.py) lo encuentra aunque aqui no haya paquete.
sys.path.insert(0, os.path.join(AQUI, "app"))
spec = importlib.util.spec_from_file_location("asistencia_movil", RUTA)
am = importlib.util.module_from_spec(spec)
sys.modules["asistencia_movil"] = am
spec.loader.exec_module(am)
import asistencia_kiosco as ak

fallos = []


def chk(nombre, cond, extra=""):
    print(("  OK   " if cond else "  FALLA") + "  " + nombre + (("  -> " + str(extra)) if extra and not cond else ""))
    if not cond:
        fallos.append(nombre)


HOY = date(2026, 12, 2)          # miercoles
PROG = {"laborable": True, "ingreso": "08:00", "salida": "17:00",
        "refrigerio_inicio": "13:00", "refrigerio_fin": "14:00"}


def m(tipo, h, mi=0):
    return {"tipo": tipo, "fecha_hora": datetime.combine(HOY, hora_t(h, mi))}


print("\n=== 1. parse y utilidades ===")
chk("parse_hora '08:00'", am.parse_hora("08:00") == hora_t(8, 0))
chk("parse_hora '8:5' invalido -> None", am.parse_hora("ocho") is None)
chk("parse_hora ya time", am.parse_hora(hora_t(7, 30)) == hora_t(7, 30))
chk("parse_fecha_hora ISO con T", am.parse_fecha_hora("2026-12-02T14:30") == datetime(2026, 12, 2, 14, 30))
chk("texto_minutos 125", am.texto_minutos(125) == "2 h 5 min", am.texto_minutos(125))
chk("texto_minutos 120", am.texto_minutos(120) == "2 h", am.texto_minutos(120))
chk("texto_minutos 0", am.texto_minutos(0) == "0 min")
chk("distancia_m ~0", am.distancia_m(-8.11, -79.02, -8.11, -79.02) < 1)
chk("distancia_m Trujillo-Chepen ~ 100km",
    90000 < am.distancia_m(-8.1116, -79.0288, -7.2256, -79.4294) < 115000,
    am.distancia_m(-8.1116, -79.0288, -7.2256, -79.4294))

print("\n=== 2. siguiente_tipo ===")
chk("dia vacio -> ENTRADA", am.siguiente_tipo([]) == "ENTRADA")
chk("con entrada -> SALIDA (sin refrigerio)", am.siguiente_tipo(["ENTRADA"], False) == "SALIDA")
chk("salio a refrigerio -> RET_REFRIG", am.siguiente_tipo(["ENTRADA", "SAL_REFRIG"]) == "RET_REFRIG")
chk("volvio de refrigerio -> SALIDA", am.siguiente_tipo(["ENTRADA", "SAL_REFRIG", "RET_REFRIG"]) == "SALIDA")
chk("dia cerrado -> None", am.siguiente_tipo(["ENTRADA", "SALIDA"]) is None)
chk("salio por permiso -> RET_PERMISO", am.siguiente_tipo(["ENTRADA", "SAL_PERMISO"]) == "RET_PERMISO")

print("\n=== 3. validar_orden ===")
chk("entrada doble se rechaza", am.validar_orden("ENTRADA", ["ENTRADA"])[0] is False)
chk("salida sin entrada se rechaza", am.validar_orden("SALIDA", [])[0] is False)
chk("salida tras entrada se acepta", am.validar_orden("SALIDA", ["ENTRADA"])[0] is True)
chk("ret_refrig sin sal_refrig se rechaza", am.validar_orden("RET_REFRIG", ["ENTRADA"])[0] is False)
chk("salida con refrigerio abierto se rechaza",
    am.validar_orden("SALIDA", ["ENTRADA", "SAL_REFRIG"])[0] is False)
chk("tipo inventado se rechaza", am.validar_orden("ALMUERZO", ["ENTRADA"])[0] is False)
chk("marcar tras cerrar el dia se rechaza",
    am.validar_orden("SAL_REFRIG", ["ENTRADA", "SALIDA"])[0] is False)

print("\n=== 4. calcular_jornada: dia normal ===")
j = am.calcular_jornada(HOY, PROG, [m("ENTRADA", 7, 58), m("SAL_REFRIG", 13), m("RET_REFRIG", 14), m("SALIDA", 17, 2)])
chk("estado A", j["estado_sugerido"] == "A", j["estado_sugerido"])
chk("sin tardanza", j["minutos_tardanza"] == 0, j["minutos_tardanza"])
chk("sin sobretiempo (2 min < 15)", j["minutos_sobretiempo"] == 0, j["minutos_sobretiempo"])
chk("refrigerio 60", j["minutos_refrigerio"] == 60, j["minutos_refrigerio"])
chk("trabajadas 484", j["minutos_trabajados"] == 484, j["minutos_trabajados"])
chk("no requiere revision", j["requiere_revision"] is False, j["motivo_revision"])

print("\n=== 5. tolerancia y tardanza ===")
j = am.calcular_jornada(HOY, PROG, [m("ENTRADA", 8, 4), m("SALIDA", 17)])
chk("4 min dentro de tolerancia", j["minutos_tardanza"] == 0, j["minutos_tardanza"])
j = am.calcular_jornada(HOY, PROG, [m("ENTRADA", 8, 25), m("SALIDA", 17)])
chk("25 min = tardanza 25", j["minutos_tardanza"] == 25, j["minutos_tardanza"])

print("\n=== 6. permiso de ingreso tarde ===")
permisos = [{"tipo": "INGRESO_TARDE", "estado": "APROBADO",
             "desde": datetime.combine(HOY, hora_t(8, 0)),
             "hasta": datetime.combine(HOY, hora_t(10, 0)),
             "minutos_compensados": 0, "estado_planilla": None}]
j = am.calcular_jornada(HOY, PROG, [m("ENTRADA", 9, 50), m("SALIDA", 17)], permisos)
chk("llego 9:50 con permiso hasta 10:00 -> sin tardanza", j["minutos_tardanza"] == 0, j["minutos_tardanza"])
j = am.calcular_jornada(HOY, PROG, [m("ENTRADA", 10, 30), m("SALIDA", 17)], permisos)
chk("llego 10:30 con permiso hasta 10:00 -> 30 min", j["minutos_tardanza"] == 30, j["minutos_tardanza"])

print("\n=== 7. sobretiempo ===")
j = am.calcular_jornada(HOY, PROG, [m("ENTRADA", 8), m("SAL_REFRIG", 13), m("RET_REFRIG", 14), m("SALIDA", 19, 30)])
chk("sobretiempo 150", j["minutos_sobretiempo"] == 150, j["minutos_sobretiempo"])
chk("marca revision por ratificar", "por ratificar" in (j["motivo_revision"] or ""), j["motivo_revision"])

print("\n=== 8. olvido de salida ===")
j = am.calcular_jornada(HOY, PROG, [m("ENTRADA", 8)])
chk("estado sigue A (no F)", j["estado_sugerido"] == "A", j["estado_sugerido"])
chk("requiere revision", j["requiere_revision"] is True)
chk("motivo menciona la salida", "salida" in (j["motivo_revision"] or ""), j["motivo_revision"])
chk("trabajadas 0 sin salida", j["minutos_trabajados"] == 0)

print("\n=== 9. no marco nada: NO se pone F solo ===")
j = am.calcular_jornada(HOY, PROG, [])
chk("estado None (lo decide RRHH)", j["estado_sugerido"] is None, j["estado_sugerido"])
chk("requiere revision", j["requiere_revision"] is True)

print("\n=== 10. permiso de dia completo sin marcaciones ===")
dia = [{"tipo": "DIA_COMPLETO", "estado": "APROBADO",
        "desde": datetime.combine(HOY, hora_t(0, 0)),
        "hasta": datetime.combine(HOY, hora_t(23, 59)),
        "minutos_compensados": 0, "estado_planilla": "DM"}]
j = am.calcular_jornada(HOY, PROG, [], dia)
chk("toma la letra del permiso (DM)", j["estado_sugerido"] == "DM", j["estado_sugerido"])

print("\n=== 11. domingo y feriado ===")
DOM = date(2026, 12, 6)
prog_dom = dict(PROG, laborable=False)
j = am.calcular_jornada(DOM, prog_dom, [{"tipo": "ENTRADA", "fecha_hora": datetime.combine(DOM, hora_t(8, 0))},
                                        {"tipo": "SALIDA", "fecha_hora": datetime.combine(DOM, hora_t(13, 0))}])
chk("domingo trabajado -> DT", j["estado_sugerido"] == "DT", j["estado_sugerido"])
chk("avisa que trabajo en descanso", "descanso" in (j["motivo_revision"] or ""), j["motivo_revision"])
j = am.calcular_jornada(HOY, PROG, [m("ENTRADA", 8), m("SALIDA", 17)], es_feriado=True)
chk("feriado trabajado -> FT", j["estado_sugerido"] == "FT", j["estado_sugerido"])
j = am.calcular_jornada(HOY, PROG, [], es_feriado=True)
chk("feriado sin marcar no pide revision", j["requiere_revision"] is False, j["motivo_revision"])

print("\n=== 12. media jornada ===")
j = am.calcular_jornada(HOY, PROG, [m("ENTRADA", 8), m("SALIDA", 11, 30)])
chk("3.5 h de 8 h -> MJ", j["estado_sugerido"] == "MJ", j["estado_sugerido"])

print("\n=== 13. refrigerio excedido ===")
j = am.calcular_jornada(HOY, PROG, [m("ENTRADA", 8), m("SAL_REFRIG", 13), m("RET_REFRIG", 15), m("SALIDA", 17)])
chk("refrigerio 120", j["minutos_refrigerio"] == 120)
chk("avisa exceso", "excedido" in (j["motivo_revision"] or ""), j["motivo_revision"])

print("\n=== 14. salida antes de hora ===")
j = am.calcular_jornada(HOY, PROG, [m("ENTRADA", 8), m("SAL_REFRIG", 13), m("RET_REFRIG", 14), m("SALIDA", 15)])
chk("salio 120 min antes", j["minutos_salida_antes"] == 120, j["minutos_salida_antes"])
perm_sal = [{"tipo": "SALIDA_TEMPRANA", "estado": "APROBADO",
             "desde": datetime.combine(HOY, hora_t(15, 0)),
             "hasta": datetime.combine(HOY, hora_t(17, 0)),
             "minutos_compensados": 120, "estado_planilla": "DC"}]
j = am.calcular_jornada(HOY, PROG, [m("ENTRADA", 8), m("SAL_REFRIG", 13), m("RET_REFRIG", 14), m("SALIDA", 15)], perm_sal)
chk("con permiso compensado -> 0", j["minutos_salida_antes"] == 0, j["minutos_salida_antes"])

print("\n=== 15. turno nocturno (cruza medianoche) ===")
prog_noche = {"laborable": True, "ingreso": "22:00", "salida": "06:00",
              "refrigerio_inicio": None, "refrigerio_fin": None}
marcas = [{"tipo": "ENTRADA", "fecha_hora": datetime.combine(HOY, hora_t(21, 58))},
          {"tipo": "SALIDA", "fecha_hora": datetime.combine(HOY + timedelta(days=1), hora_t(6, 5))}]
j = am.calcular_jornada(HOY, prog_noche, marcas)
chk("sin tardanza", j["minutos_tardanza"] == 0, j["minutos_tardanza"])
chk("sin sobretiempo (5 min)", j["minutos_sobretiempo"] == 0, j["minutos_sobretiempo"])
chk("estado A", j["estado_sugerido"] == "A", j["estado_sugerido"])
chk("trabajadas 487", j["minutos_trabajados"] == 487, j["minutos_trabajados"])

print("\n=== 16. sin horario cargado ===")
j = am.calcular_jornada(HOY, {"laborable": True}, [m("ENTRADA", 8), m("SALIDA", 17)])
chk("no explota y da A", j["estado_sugerido"] == "A", j["estado_sugerido"])
chk("sin tardanza si no hay hora programada", j["minutos_tardanza"] == 0)

print("\n=== 17. opciones_salida_temprana (el caso pedido) ===")
o = am.opciones_salida_temprana(180, 120)
chk("saldo alcanza -> puede compensar", o["puede_compensar"] and o["minutos_a_rrhh"] == 0)
chk("mensaje ofrece compensar", "compensar" in o["mensaje"], o["mensaje"])
o = am.opciones_salida_temprana(60, 120)
chk("saldo parcial: 60 compensa, 60 a RRHH",
    o["minutos_compensables"] == 60 and o["minutos_a_rrhh"] == 60, o)
chk("mensaje menciona RRHH", "Recursos Humanos" in o["mensaje"], o["mensaje"])
o = am.opciones_salida_temprana(0, 120)
chk("sin saldo -> todo a RRHH", not o["puede_compensar"] and o["minutos_a_rrhh"] == 120)
o = am.opciones_salida_temprana(300, 0)
chk("no hace falta permiso", o["minutos_compensables"] == 0 and "No hace falta" in o["mensaje"])
o = am.opciones_salida_temprana(180, 120, {"COMPENSACION_AUTOMATICA": 1})
chk("con politica automatica -> automatico", o["automatico"] is True)
o = am.opciones_salida_temprana(180, 120, {"COMPENSACION_AUTOMATICA": 0})
chk("sin politica automatica -> no automatico", o["automatico"] is False)

print("\n=== 18. geocerca ===")
cercas = [
    {"id": 1, "nombre": "Oficina", "lat": -8.1116, "lon": -79.0288, "radio_m": 150, "areas": None},
    {"id": 2, "nombre": "Chepen", "lat": -7.2256, "lon": -79.4294, "radio_m": 800, "areas": "NORTE"},
]
g, d, dentro = am.geocerca_mas_cercana(-8.1117, -79.0289, cercas)
chk("dentro de la oficina", g["id"] == 1 and dentro is True, (d, dentro))
g, d, dentro = am.geocerca_mas_cercana(-8.2000, -79.1000, cercas)
chk("lejos -> fuera", dentro is False, (g["nombre"], d))
g, d, dentro = am.geocerca_mas_cercana(-7.2256, -79.4294, cercas, area="CATASTRO")
chk("Chepen filtrada por area", g["id"] == 1, g["nombre"])
g, d, dentro = am.geocerca_mas_cercana(-7.2256, -79.4294, cercas, area="NORTE")
chk("Chepen permitida para NORTE", g["id"] == 2 and dentro is True)
chk("sin coordenadas -> None", am.geocerca_mas_cercana(None, None, cercas)[0] is None)

print("\n=== 19. revisar_rastro ===")
base = datetime.combine(HOY, hora_t(8, 0))
punto = {"fecha_hora": base, "lat": -8.1116, "lon": -79.0288}
cerca = [{"fecha_hora": base - timedelta(minutes=5), "lat": -8.1120, "lon": -79.0290}]
chk("rastro coherente -> sin avisos", am.revisar_rastro(punto, cerca) == [])
lejos = [{"fecha_hora": base - timedelta(minutes=2), "lat": -7.2256, "lon": -79.4294}]
chk("100 km en 2 min -> incoherente",
    am.revisar_rastro(punto, lejos) == ["trayectoria_incoherente"])
chk("sin rastro -> aviso", am.revisar_rastro(punto, []) == ["sin_rastro"])
chk("sin coordenadas -> nada que revisar",
    am.revisar_rastro({"fecha_hora": base, "lat": None, "lon": None}, []) == [])

print("\n=== 20. firma biometrica (llave real) ===")
try:
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    priv = ec.generate_private_key(ec.SECP256R1())
    pub_b64 = base64.b64encode(priv.public_key().public_bytes(
        serialization.Encoding.DER,
        serialization.PublicFormat.SubjectPublicKeyInfo)).decode()
    msg = am.mensaje_canonico(7, "ENTRADA", 1764700000000, -8.1116, -79.0288, "abc123")
    firma = base64.b64encode(priv.sign(msg.encode(), ec.ECDSA(hashes.SHA256()))).decode()
    chk("firma valida se acepta", am.verificar_firma(msg, firma, pub_b64) is True)
    chk("mensaje alterado se rechaza",
        am.verificar_firma(msg.replace("ENTRADA", "SALIDA"), firma, pub_b64) is False)
    otra = ec.generate_private_key(ec.SECP256R1())
    otra_b64 = base64.b64encode(otra.public_key().public_bytes(
        serialization.Encoding.DER,
        serialization.PublicFormat.SubjectPublicKeyInfo)).decode()
    chk("otra llave se rechaza", am.verificar_firma(msg, firma, otra_b64) is False)
    chk("sin firma se rechaza", am.verificar_firma(msg, "", pub_b64) is False)
    chk("mensaje canonico estable",
        msg == "7|ENTRADA|1764700000000|-8.111600|-79.028800|abc123", msg)
except ImportError:
    print("  (sin cryptography: no se probo la firma)")

print("\n=== 21. arranque real en sqlite + endpoints ===")
from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_bcrypt import Bcrypt

import tempfile
carpeta = tempfile.mkdtemp(prefix="verifica_asistencia_")   # fuera del repositorio
app = Flask(__name__, root_path=carpeta)
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///" + os.path.join(carpeta, "prueba.db")
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.secret_key = "clave-de-prueba"
db = SQLAlchemy(app)
bc = Bcrypt(app)


class Empleado(db.Model):
    __tablename__ = "empleado"
    id_empleado = db.Column(db.Integer, primary_key=True)
    nombres = db.Column(db.String(250))
    apellidos = db.Column(db.String(250))
    dni = db.Column(db.String(250))
    cargo = db.Column(db.String(250))
    area = db.Column(db.String(250))
    estado = db.Column(db.String(20), default="ACTIVO")
    fecha_cese = db.Column(db.Date)
    hora_ingreso = db.Column(db.String(10))
    hora_salida = db.Column(db.String(10))
    refrigerio_inicio = db.Column(db.String(10))
    refrigerio_fin = db.Column(db.String(10))


class Usuario(db.Model):
    __tablename__ = "usuario"
    id_usuario = db.Column(db.Integer, primary_key=True)
    user = db.Column(db.String(255))
    contraseña = db.Column(db.String(255))
    tipousu = db.Column(db.String(255))
    rol = db.Column(db.String(255), nullable=False)
    id_empleado = db.Column(db.Integer, db.ForeignKey("empleado.id_empleado"))
    empleado = db.relationship("Empleado")


class EmpleadoCatastro(db.Model):
    """Una de las 9 tablas de planilla, igual que la de verdad, para probar que
    la letra se escribe donde debe y no en otro lado."""
    __tablename__ = "empleado_catastro"
    id_catastro = db.Column(db.Integer, primary_key=True)
    nombres = db.Column(db.String(250))
    dni = db.Column(db.String(250))
    cargo = db.Column(db.String(250))
    area = db.Column(db.String(250))
    mes = db.Column(db.String(250))
    fec_asist = db.Column(db.Date)
    estado = db.Column(db.String(250))
    justificacion = db.Column(db.String(250))
    pasajes = db.Column(db.String(10))
    ruta = db.Column(db.String(255))
    viaticos = db.Column(db.Numeric(10, 2))
    cod_ope = db.Column(db.String(255))
    id_empleado = db.Column(db.Integer, db.ForeignKey("empleado.id_empleado"))


class EmpleadoLectura(db.Model):
    """Otra area, para probar que no se paga el mismo dia en dos planillas."""
    __tablename__ = "empleado_lectura"
    id_lectura = db.Column(db.Integer, primary_key=True)
    nombres = db.Column(db.String(250))
    dni = db.Column(db.String(250))
    cargo = db.Column(db.String(250))
    area = db.Column(db.String(250))
    mes = db.Column(db.String(250))
    fec_asist = db.Column(db.Date)
    estado = db.Column(db.String(250))
    justificacion = db.Column(db.String(250))
    id_empleado = db.Column(db.Integer, db.ForeignKey("empleado.id_empleado"))


AREAS_PRUEBA = {
    "catastro": dict(modelo=EmpleadoCatastro, nombre="Gestion Catastral",
                     areas=["CATASTRO"], area_filtro="CATASTRO", valida_otras=True,
                     otras_tablas=[EmpleadoLectura]),
    "lecturas": dict(modelo=EmpleadoLectura, nombre="Lecturas",
                     areas=["TOMA DE ESTADO"], area_filtro="TOMA DE ESTADO", valida_otras=True,
                     otras_tablas=[EmpleadoCatastro]),
}

# Interruptor del cierre de periodo 26->25, para probar las dos caras
BLOQUEO = {"mensaje": None}


def bloqueo_prueba(fechas):
    return BLOQUEO["mensaje"]


piezas = am.registrar_asistencia(app, db, Usuario, Empleado,
                                 es_feriado=lambda f: f == date(2026, 12, 25),
                                 areas=AREAS_PRUEBA, bloqueo_periodo=bloqueo_prueba)

ruta_db = os.path.join(carpeta, "prueba.db")
if os.path.exists(ruta_db):
    os.remove(ruta_db)

with app.app_context():
    db.create_all()
    chk("asegurar_tablas() crea todo", piezas["asegurar_tablas"]() is True)
    e = Empleado(id_empleado=1, nombres="JULIO", apellidos="RODRIGUEZ", dni="12345678",
                 cargo="TECNICO", area="CATASTRO", estado="ACTIVO",
                 hora_ingreso="08:00", hora_salida="17:00",
                 refrigerio_inicio="13:00", refrigerio_fin="14:00")
    db.session.add(e)
    u = Usuario(id_usuario=1, user="jrodriguez",
                contraseña=bc.generate_password_hash("clave123").decode(),
                tipousu="operario", rol="OPERARIO", id_empleado=1)
    db.session.add(u)
    db.session.add(piezas["Geocerca"](id=1, nombre="Oficina Trujillo", tipo="OFICINA",
                                      lat=-8.1116, lon=-79.0288, radio_m=150, activo=True))
    db.session.commit()
    chk("reglas() lee la configuracion", isinstance(piezas["reglas"](), dict))

cli = app.test_client()

r = cli.post("/api/movil/asistencia/sesion", json={"user": "jrodriguez", "password": "mala"})
chk("clave mala -> 401", r.status_code == 401, r.status_code)

r = cli.post("/api/movil/asistencia/sesion",
             json={"user": "jrodriguez", "password": "clave123", "device_id": "CEL-1"})
chk("sesion ok -> 200", r.status_code == 200, r.get_json())
datos = r.get_json()
chk("entrega token", bool(datos.get("token")))
chk("dice que falta la llave", datos.get("necesita_llave") is True)
chk("manda las geocercas", len(datos.get("geocercas") or []) == 1)
TOK = {"Authorization": "Bearer " + datos["token"]}

r = cli.get("/api/movil/asistencia/estado", headers={"Authorization": "Bearer basura"})
chk("pase invalido -> 401", r.status_code == 401)

r = cli.get("/api/movil/asistencia/estado", headers=TOK)
est = r.get_json()
chk("estado ok", r.status_code == 200, est)
chk("siguiente = ENTRADA", est.get("siguiente") == "ENTRADA", est.get("siguiente"))
chk("saldo 0", est.get("saldo_minutos") == 0)
chk("trae el horario", (est.get("hoy") or {}).get("ingreso") == "08:00", est.get("hoy"))
chk("horario sale de la tabla empleado", (est.get("hoy") or {}).get("origen_horario") == "empleado")

import time as _t
ahora_ms = _t.time() * 1000

r = cli.post("/api/movil/asistencia/marcar", headers=TOK, json={
    "tipo": "ENTRADA", "t": ahora_ms, "lat": -8.1117, "lon": -79.0289,
    "acc": 12, "device_id": "CEL-1"})
res = r.get_json()
chk("marca entrada -> 200", r.status_code == 200, res)
chk("resultado ok", res["resultados"][0]["ok"] is True, res["resultados"][0])
chk("queda dentro de zona", res["resultados"][0]["marcacion"]["dentro_zona"] is True)
chk("siguiente pasa a SAL_REFRIG o SALIDA", res["siguiente"] in ("SAL_REFRIG", "SALIDA"), res["siguiente"])
chk("avisa que no hay firma", "sin_firma" in res["resultados"][0]["marcacion"]["banderas"],
    res["resultados"][0]["marcacion"]["banderas"])

r = cli.post("/api/movil/asistencia/marcar", headers=TOK, json={
    "tipo": "ENTRADA", "t": ahora_ms + 1000, "lat": -8.1117, "lon": -79.0289, "device_id": "CEL-1"})
res = r.get_json()
chk("entrada repetida se trata como repetida, no error",
    res["resultados"][0].get("repetida") is True, res["resultados"][0])

r = cli.post("/api/movil/asistencia/marcar", headers=TOK, json={
    "tipo": "RET_REFRIG", "t": ahora_ms, "lat": -8.1117, "lon": -79.0289, "device_id": "CEL-1"})
chk("retorno sin salida a refrigerio se rechaza (409)", r.status_code == 409, r.get_json())

r = cli.post("/api/movil/asistencia/marcar", headers=TOK, json={
    "tipo": "SALIDA", "t": ahora_ms, "lat": -8.1117, "lon": -79.0289, "device_id": "OTRO-CEL"})
chk("otro celular se rechaza (403)", r.status_code == 403 and
    "celular registrado" in r.get_json()["error"], r.get_json())

r = cli.post("/api/movil/asistencia/marcar", headers=TOK, json={
    "tipo": "SALIDA", "t": ahora_ms, "lat": -8.1117, "lon": -79.0289})
chk("sin device_id se rechaza (400)", r.status_code == 400, r.get_json())

with app.app_context():
    v = db.session.execute(db.text(
        "SELECT device_id FROM vinculo_dispositivo WHERE id_usuario = 1")).first()
    chk("el primer celular quedo vinculado solo", v is not None and v[0] == "CEL-1", v)

r = cli.post("/api/movil/asistencia/marcar", headers=TOK, json={
    "tipo": "SALIDA", "t": ahora_ms, "lat": -8.1117, "lon": -79.0289,
    "device_id": "CEL-1", "mock": True})
chk("ubicacion simulada se rechaza", r.status_code == 409 and
    "simulada" in r.get_json()["resultados"][0]["error"], r.get_json())

r = cli.post("/api/movil/asistencia/marcar", headers=TOK, json={
    "tipo": "SALIDA", "t": ahora_ms - 30 * 86400000, "lat": -8.1117, "lon": -79.0289,
    "device_id": "CEL-1"})
chk("marcacion de hace 30 dias se rechaza", r.status_code == 409 and
    "ya no se puede" in r.get_json()["resultados"][0]["error"], r.get_json())

r = cli.post("/api/movil/asistencia/marcar", headers=TOK, json={
    "tipo": "SALIDA", "t": ahora_ms, "lat": -9.5, "lon": -77.5, "device_id": "CEL-1"})
res = r.get_json()
chk("lejos: marca igual y avisa",
    res["resultados"][0]["ok"] is True and
    "fuera_de_zona" in res["resultados"][0]["marcacion"]["banderas"], res["resultados"][0])

with app.app_context():
    j = piezas["JornadaDia"].query.filter_by(id_empleado=1).first()
    chk("se calculo la jornada", j is not None and j.hora_entrada is not None)
    chk("hay entrada y salida", j.hora_salida is not None)

r = cli.get("/api/movil/asistencia/mis_marcaciones", headers=TOK)
mis = r.get_json()
chk("mis_marcaciones responde", r.status_code == 200, mis)
chk("lista las marcaciones", len(mis.get("marcaciones") or []) >= 2, len(mis.get("marcaciones") or []))
chk("trae totales", "minutos_tardanza" in (mis.get("totales") or {}))

r = cli.post("/api/movil/asistencia/llave", headers=TOK, json={
    "llave_publica": base64.b64encode(b"llave-de-prueba").decode(), "device_id": "CEL-1"})
chk("registra la llave", r.status_code == 200 and r.get_json()["reemplazos"] == 0, r.get_json())
r = cli.post("/api/movil/asistencia/llave", headers=TOK, json={
    "llave_publica": base64.b64encode(b"llave-distinta").decode(), "device_id": "CEL-1"})
chk("llave cambiada cuenta reemplazo", r.get_json()["reemplazos"] == 1, r.get_json())

hoy = am.ahora_lima().date()
r = cli.post("/api/movil/asistencia/permiso", headers=TOK, json={
    "tipo": "SALIDA_TEMPRANA",
    "desde": datetime.combine(hoy, hora_t(15, 0)).strftime("%Y-%m-%d %H:%M"),
    "hasta": datetime.combine(hoy, hora_t(17, 0)).strftime("%Y-%m-%d %H:%M"),
    "motivo": "tramite", "compensar": True})
p = r.get_json()
chk("permiso sin saldo queda SOLICITADO", p["estado"] == "SOLICITADO", p)
chk("los 120 min van a RRHH", p["minutos_a_rrhh"] == 120, p)

with app.app_context():
    db.session.add(piezas["BancoHoras"](id_empleado=1, fecha=hoy, minutos=180,
                                        tipo="SOBRETIEMPO", estado="RATIFICADO"))
    db.session.commit()
    chk("saldo ratificado = 180", piezas["saldo_minutos"](1) == 180, piezas["saldo_minutos"](1))
    db.session.add(piezas["BancoHoras"](id_empleado=1, fecha=hoy - timedelta(days=400),
                                        minutos=120, tipo="SOBRETIEMPO", estado="RATIFICADO",
                                        vence=hoy - timedelta(days=10)))
    db.session.commit()
    chk("lo vencido no suma", piezas["saldo_minutos"](1) == 180, piezas["saldo_minutos"](1))
    db.session.add(piezas["BancoHoras"](id_empleado=1, fecha=hoy, minutos=60,
                                        tipo="SOBRETIEMPO", estado="PENDIENTE"))
    db.session.commit()
    chk("lo pendiente no suma", piezas["saldo_minutos"](1) == 180, piezas["saldo_minutos"](1))

r = cli.get("/api/movil/asistencia/estado", headers=TOK)
chk("el estado ya muestra el saldo", r.get_json()["saldo_minutos"] == 180, r.get_json()["saldo_minutos"])

r = cli.get("/api/asistencia/dia")
chk("web sin sesion -> 401", r.status_code == 401)

with cli.session_transaction() as s:
    s["user_id"] = 1
r = cli.get("/api/asistencia/dia")
chk("operario no puede supervisar -> 403", r.status_code == 403, r.status_code)

with app.app_context():
    db.session.add(Usuario(id_usuario=2, user="supervisor1",
                           contraseña=bc.generate_password_hash("x").decode(),
                           tipousu="admin", rol="SUPERVISOR"))
    db.session.commit()
with cli.session_transaction() as s:
    s["user_id"] = 2
r = cli.get("/api/asistencia/dia")
dia = r.get_json()
chk("supervisor ve el dia", r.status_code == 200, dia)
chk("trae al empleado", len(dia.get("empleados") or []) >= 1, dia)
chk("muestra el sobretiempo pendiente", len(dia.get("sobretiempo_pendiente") or []) >= 1)

r = cli.post("/api/asistencia/marcar_por_tercero", json={
    "id_empleado": 1, "tipo": "SAL_REFRIG",
    "fecha_hora": datetime.combine(hoy, hora_t(13, 0)).strftime("%Y-%m-%d %H:%M")})
chk("sin motivo se rechaza", r.status_code == 400, r.get_json())

with app.app_context():
    e2 = Empleado(id_empleado=2, nombres="ANA", apellidos="PEREZ", area="CATASTRO",
                  estado="ACTIVO", hora_ingreso="08:00", hora_salida="17:00")
    db.session.add(e2)
    db.session.commit()
r = cli.post("/api/asistencia/marcar_por_tercero", json={
    "id_empleado": 2, "tipo": "ENTRADA",
    "fecha_hora": datetime.combine(hoy, hora_t(8, 0)).strftime("%Y-%m-%d %H:%M"),
    "motivo": "se le quedo el celular"})
res = r.get_json()
chk("tercero con motivo se registra", r.status_code == 200, res)
chk("queda marcada como por_tercero",
    "por_tercero" in res["marcacion"]["banderas"], res["marcacion"]["banderas"])
chk("el metodo dice TERCERO", res["marcacion"]["metodo"] == "TERCERO", res["marcacion"]["metodo"])
id_marc = res["marcacion"]["id"]

r = cli.post("/api/asistencia/anular_marcacion", json={"id": id_marc})
chk("anular sin motivo se rechaza", r.status_code == 400)
r = cli.post("/api/asistencia/anular_marcacion", json={"id": id_marc, "motivo": "error de digitacion"})
chk("anular con motivo funciona", r.status_code == 200, r.get_json())
with app.app_context():
    mm = piezas["Marcacion"].query.get(id_marc)
    chk("la fila sigue existiendo (no se borro)", mm is not None)
    chk("queda anulada con autor y motivo",
        mm.anulada is True and mm.anulada_por == 2 and mm.anulada_motivo, mm.anulada_motivo)

with app.app_context():
    pend = piezas["BancoHoras"].query.filter_by(estado="PENDIENTE").first()
r = cli.post("/api/asistencia/ratificar_sobretiempo", json={"id": pend.id, "aprueba": True})
chk("ratificar sobretiempo", r.status_code == 200 and r.get_json()["estado"] == "RATIFICADO", r.get_json())
chk("el saldo sube a 240", r.get_json()["saldo_minutos"] == 240, r.get_json()["saldo_minutos"])

print("\n=== 22. empleado cesado ===")
with app.app_context():
    e = Empleado.query.get(1)
    e.estado = "CESADO"
    db.session.commit()
r = cli.post("/api/movil/asistencia/marcar", headers=TOK, json={
    "tipo": "SAL_REFRIG", "t": ahora_ms, "lat": -8.1117, "lon": -79.0289, "device_id": "CEL-1"})
chk("cesado no puede marcar", r.status_code == 409 and
    "baja" in r.get_json()["resultados"][0]["error"], r.get_json())

print("\n=== 23. catalogo de la pantalla web ===")
r = cli.get("/api/asistencia/catalogo")
cat = r.get_json()
chk("catalogo responde", r.status_code == 200, cat)
chk("trae las 18 letras", len(cat.get("letras") or []) == 18, len(cat.get("letras") or []))
chk("trae las areas", len(cat.get("areas") or []) == 2, cat.get("areas"))
chk("dice que puede escribir planilla", cat.get("puede_planilla") is True)
chk("trae las reglas", "tolerancia_ingreso_min" in (cat.get("reglas") or {}), cat.get("reglas"))

print("\n=== 24. el dia con toda la nomina del area ===")
r = cli.get("/api/asistencia/dia?fecha=%s&area=catastro" % HOY.strftime("%Y-%m-%d"))
dia = r.get_json()
chk("el dia del area responde", r.status_code == 200, dia)
nombres_dia = [x["nombre"] for x in (dia.get("empleados") or [])]
chk("sale ANA, que no marco nada", any("PEREZ" in n for n in nombres_dia), nombres_dia)
ana = [x for x in dia["empleados"] if "PEREZ" in x["nombre"]][0]
chk("a ANA no se le pone falta sola", not (ana["jornada"] or {}).get("estado_final"), ana["jornada"])
chk("el resumen cuenta a los que no marcaron", (dia["resumen"]["sin_marcar"] >= 0) and
    dia["resumen"]["total"] == len(dia["empleados"]), dia["resumen"])
chk("el horario viene como texto, no como objeto",
    ana["horario"]["ingreso"] in (None, "08:00"), ana["horario"])

print("\n=== 25. confirmar la letra y pasarla a planilla ===")
r = cli.post("/api/asistencia/confirmar_dia", json={
    "id_empleado": 2, "fecha": HOY.strftime("%Y-%m-%d"), "letra": "ZZ"})
chk("letra fuera de la leyenda se rechaza", r.status_code == 400, r.get_json())

r = cli.post("/api/asistencia/confirmar_dia", json={
    "id_empleado": 2, "fecha": HOY.strftime("%Y-%m-%d"), "letra": "", "a_planilla": True})
chk("sin letra no se pasa a planilla", r.status_code == 400, r.get_json())

r = cli.post("/api/asistencia/confirmar_dia", json={
    "id_empleado": 2, "fecha": HOY.strftime("%Y-%m-%d"), "letra": "A",
    "justificacion": "marco con el supervisor", "a_planilla": False, "area": "catastro"})
res = r.get_json()
chk("se confirma la letra sin tocar planilla", r.status_code == 200, res)
chk("queda como estado_final", (res.get("jornada") or {}).get("estado_final") == "A", res.get("jornada"))
chk("no escribio en planilla todavia", res.get("planilla") is None, res.get("planilla"))
with app.app_context():
    chk("la tabla de planilla sigue vacia",
        EmpleadoCatastro.query.filter_by(id_empleado=2, fec_asist=HOY).first() is None)

BLOQUEO["mensaje"] = "El periodo esta cerrado."
r = cli.post("/api/asistencia/confirmar_dia", json={
    "id_empleado": 2, "fecha": HOY.strftime("%Y-%m-%d"), "letra": "A",
    "a_planilla": True, "area": "catastro"})
chk("periodo cerrado -> no entra a planilla", r.status_code == 403 and
    r.get_json().get("bloqueado") is True, r.get_json())
with app.app_context():
    chk("con el periodo cerrado no escribio nada",
        EmpleadoCatastro.query.filter_by(id_empleado=2, fec_asist=HOY).first() is None)
BLOQUEO["mensaje"] = None

r = cli.post("/api/asistencia/confirmar_dia", json={
    "id_empleado": 2, "fecha": HOY.strftime("%Y-%m-%d"), "letra": "A",
    "justificacion": "marco con el supervisor", "a_planilla": True, "area": "catastro"})
res = r.get_json()
chk("ahora si pasa a planilla", r.status_code == 200 and res.get("planilla"), res)
with app.app_context():
    fila = EmpleadoCatastro.query.filter_by(id_empleado=2, fec_asist=HOY).first()
    chk("la fila existe en empleado_catastro", fila is not None)
    chk("con la letra correcta", fila is not None and fila.estado == "A", getattr(fila, "estado", None))
    chk("con el mes en texto", fila is not None and fila.mes == "Diciembre", getattr(fila, "mes", None))
    chk("con la justificacion", fila is not None and fila.justificacion == "marco con el supervisor",
        getattr(fila, "justificacion", None))
    chk("copia nombre y area del empleado", fila is not None and fila.area == "CATASTRO",
        getattr(fila, "area", None))
    # pasajes y viaticos NO los toca este modulo: los llena la pantalla de siempre
    fila.pasajes = "8"
    fila.viaticos = 20
    db.session.commit()

r = cli.post("/api/asistencia/confirmar_dia", json={
    "id_empleado": 2, "fecha": HOY.strftime("%Y-%m-%d"), "letra": "MJ", "a_planilla": True, "area": "catastro"})
chk("cambiar la letra funciona", r.status_code == 200, r.get_json())
with app.app_context():
    fila = EmpleadoCatastro.query.filter_by(id_empleado=2, fec_asist=HOY).first()
    chk("la letra se actualizo", fila.estado == "MJ", fila.estado)
    chk("NO le toco los pasajes", fila.pasajes == "8", fila.pasajes)
    chk("NO le toco los viaticos", float(fila.viaticos) == 20.0, fila.viaticos)

print("\n=== 26. no se paga el mismo dia en dos areas ===")
with app.app_context():
    db.session.add(EmpleadoLectura(id_empleado=2, nombres="ANA", area="TOMA DE ESTADO",
                                   mes="Diciembre", fec_asist=HOY, estado="A"))
    db.session.commit()
r = cli.post("/api/asistencia/confirmar_dia", json={
    "id_empleado": 2, "fecha": HOY.strftime("%Y-%m-%d"), "letra": "A",
    "a_planilla": True, "area": "catastro"})
chk("ya tiene asistencia en otra area -> se rechaza", r.status_code == 409, r.get_json())
with app.app_context():
    EmpleadoLectura.query.filter_by(id_empleado=2, fec_asist=HOY).delete()
    db.session.commit()

print("\n=== 27. permisos: RRHH responde ===")
r = cli.get("/api/asistencia/permisos")
lista = r.get_json()
chk("lista los permisos por resolver", r.status_code == 200, lista)
pendientes = lista.get("permisos") or []
chk("hay al menos uno SOLICITADO", len(pendientes) >= 1, pendientes)
uno = pendientes[0]
chk("trae el nombre del trabajador", bool(uno.get("nombre")), uno)
chk("trae su saldo", "saldo_minutos" in uno, uno)
chk("trae la opcion de compensar", "puede_compensar" in (uno.get("opciones") or {}), uno.get("opciones"))

saldo_antes = uno["saldo_minutos"]
pide = uno["minutos"]
r = cli.post("/api/asistencia/resolver_permiso",
             json={"id": uno["id"], "aprueba": True, "compensar": True,
                   "respuesta": "compensado con tus horas"})
res = r.get_json()
chk("se aprueba compensando", r.status_code == 200, res)
compensado = (res.get("permiso") or {}).get("minutos_compensados", 0)
chk("compenso lo que alcanzaba", compensado == min(saldo_antes, pide), (compensado, saldo_antes, pide))
chk("el saldo bajo justo eso", res.get("saldo_minutos") == saldo_antes - compensado,
    (res.get("saldo_minutos"), saldo_antes, compensado))
chk("queda APROBADO", (res.get("permiso") or {}).get("estado") == "APROBADO", res.get("permiso"))
if compensado >= pide:
    chk("se marca DC para la planilla", (res.get("permiso") or {}).get("estado_planilla") == "DC",
        res.get("permiso"))

print("\n=== 28. si despues se rechaza, se le devuelven los minutos ===")
saldo_medio = res.get("saldo_minutos")
r = cli.post("/api/asistencia/resolver_permiso",
             json={"id": uno["id"], "aprueba": False, "respuesta": "no corresponde"})
res2 = r.get_json()
chk("se puede rechazar despues", r.status_code == 200, res2)
chk("queda RECHAZADO", (res2.get("permiso") or {}).get("estado") == "RECHAZADO", res2.get("permiso"))
chk("le devolvieron los minutos", res2.get("saldo_minutos") == saldo_medio + compensado,
    (res2.get("saldo_minutos"), saldo_medio, compensado))
chk("ya no figura compensado", (res2.get("permiso") or {}).get("minutos_compensados") == 0,
    res2.get("permiso"))
with app.app_context():
    movs = piezas["BancoHoras"].query.filter_by(id_permiso=uno["id"]).all()
    chk("el banco guarda los dos movimientos, no borra nada", len(movs) >= 2, len(movs))

print("\n=== 29. el operario no entra a la pantalla web ===")
with cli.session_transaction() as sdata:
    sdata["user_id"] = 1
for url in ("/api/asistencia/catalogo", "/api/asistencia/permisos"):
    r = cli.get(url)
    chk("operario bloqueado en %s" % url, r.status_code == 403, r.status_code)
r = cli.post("/api/asistencia/confirmar_dia", json={"id_empleado": 2, "fecha": HOY.strftime("%Y-%m-%d"), "letra": "A"})
chk("operario no puede confirmar letras", r.status_code == 403, r.status_code)
r = cli.post("/api/asistencia/resolver_permiso", json={"id": uno["id"], "aprueba": True})
chk("operario no puede resolver permisos", r.status_code == 403, r.status_code)
with cli.session_transaction() as sdata:
    sdata["user_id"] = 2


print("\n=== 30. el PIN del quiosco: forma y hash ===")
chk("6 digitos normales se acepta", ak.pin_forma_ok("248613")[0] is True)
chk("5 digitos se rechaza", ak.pin_forma_ok("24861")[0] is False)
chk("con letras se rechaza", ak.pin_forma_ok("24a613")[0] is False)
chk("todos iguales se rechaza", ak.pin_forma_ok("111111")[0] is False)
chk("123456 se rechaza", ak.pin_forma_ok("123456")[0] is False)
chk("654321 (al reves) se rechaza", ak.pin_forma_ok("654321")[0] is False)
chk("121212 se rechaza", ak.pin_forma_ok("121212")[0] is False)
chk("el motivo del rechazo se explica", bool(ak.pin_forma_ok("111111")[1]))
azar = ak.pin_al_azar(6)
chk("pin_al_azar sale valido", ak.pin_forma_ok(azar)[0] is True, azar)
chk("pin_al_azar tiene 6 digitos", len(azar) == 6 and azar.isdigit(), azar)
h1 = ak.hash_pin("248613", "sal-a", 1000)
h2 = ak.hash_pin("248613", "sal-b", 1000)
chk("misma clave con otra sal da otro hash", h1 != h2)
chk("el PIN correcto coincide", ak.pin_coincide("248613", h1, "sal-a", 1000) is True)
chk("el PIN incorrecto no coincide", ak.pin_coincide("248614", h1, "sal-a", 1000) is False)
chk("el hash no guarda el PIN en claro", "248613" not in h1)

print("\n=== 31. registrar el puesto de la caseta ===")
with app.app_context():
    db.session.add(Usuario(id_usuario=3, user="vigilancia",
                           contraseña=bc.generate_password_hash("casetax").decode(),
                           tipousu="kiosco", rol="VIGILANCIA"))
    db.session.add(Empleado(id_empleado=3, nombres="MARIA", apellidos="QUISPE",
                            dni="77777777", cargo="ASISTENTE", area="CATASTRO",
                            estado="ACTIVO", hora_ingreso="08:00", hora_salida="17:00"))
    db.session.commit()

r = cli.post("/api/movil/asistencia/kiosco/sesion",
             json={"user": "vigilancia", "password": "casetax", "device_id": "CEL-CASETA"})
chk("cuenta que no es puesto -> 409", r.status_code == 409, r.get_json())
chk("lo dice con es_kiosco=False", r.get_json().get("es_kiosco") is False)

with cli.session_transaction() as sdata:
    sdata["user_id"] = 1
r = cli.post("/api/asistencia/kiosco", json={"user": "vigilancia", "nombre": "Caseta"})
chk("el operario no puede crear puestos -> 403", r.status_code == 403, r.status_code)

with cli.session_transaction() as sdata:
    sdata["user_id"] = 2
r = cli.post("/api/asistencia/kiosco", json={"user": "vigilancia",
                                             "nombre": "Caseta de vigilancia",
                                             "areas": "catastro"})
res = r.get_json()
chk("el supervisor registra el puesto", r.status_code == 200, res)
chk("guarda el area del puesto", res["kiosco"]["areas"] == ["catastro"], res["kiosco"])

r = cli.get("/api/asistencia/kioscos")
res = r.get_json()
chk("el puesto aparece en la lista", any(k["user"] == "vigilancia" for k in res["kioscos"]), res)

print("\n=== 32. pase del puesto y lista de la caseta ===")
r = cli.post("/api/movil/asistencia/kiosco/sesion",
             json={"user": "vigilancia", "password": "mala", "device_id": "CEL-CASETA"})
chk("clave mala del puesto -> 401", r.status_code == 401)

r = cli.post("/api/movil/asistencia/kiosco/sesion",
             json={"user": "vigilancia", "password": "casetax"})
chk("puesto sin device_id -> 400", r.status_code == 400, r.get_json())

r = cli.post("/api/movil/asistencia/kiosco/sesion",
             json={"user": "vigilancia", "password": "casetax", "device_id": "CEL-CASETA"})
res = r.get_json()
chk("pase del puesto -> 200", r.status_code == 200, res)
chk("avisa que la foto es obligatoria", res["reglas"]["exige_selfie"] is True, res["reglas"])
chk("dice el largo del PIN", res["reglas"]["pin_largo"] == 6)
TOKK = {"Authorization": "Bearer " + res["token"]}

r = cli.post("/api/movil/asistencia/kiosco/sesion",
             json={"user": "vigilancia", "password": "casetax", "device_id": "OTRO-CEL"})
chk("el puesto en otro celular -> 403", r.status_code == 403, r.get_json())

r = cli.get("/api/movil/asistencia/kiosco/empleados", headers=TOK)
chk("el pase del trabajador no sirve en el quiosco -> 401", r.status_code == 401, r.status_code)

r = cli.get("/api/movil/asistencia/estado", headers=TOKK)
chk("el pase del puesto no sirve para marcar como persona -> 401", r.status_code == 401, r.status_code)

r = cli.get("/api/movil/asistencia/kiosco/empleados", headers=TOKK)
lista = r.get_json()
chk("la lista del puesto carga", r.status_code == 200, lista)
ids = [e["id_empleado"] for e in lista.get("empleados") or []]
chk("salen los empleados del area", 3 in ids, ids)
m3 = next(e for e in lista["empleados"] if e["id_empleado"] == 3)
chk("dice que todavia no tiene PIN", m3["pin"] == "sin_pin", m3["pin"])
chk("dice que le toca ENTRADA", m3["siguiente"] == "ENTRADA", m3["siguiente"])
chk("trae su horario", m3["ingreso"] == "08:00", m3["ingreso"])

print("\n=== 33. PIN temporal, cambio obligatorio y marcacion con foto ===")
FOTO = "data:image/jpeg;base64," + base64.b64encode(b"foto-de-prueba-del-quiosco").decode()

r = cli.post("/api/movil/asistencia/kiosco/marcar", headers=TOKK,
             json={"id_empleado": 3, "pin": "248613", "device_id": "CEL-CASETA",
                   "selfie": FOTO})
chk("sin PIN asignado no se puede marcar -> 409", r.status_code == 409, r.get_json())
chk("lo dice con sin_pin", r.get_json().get("sin_pin") is True)

r = cli.post("/api/asistencia/pin", json={"id_empleado": 3, "accion": "generar"})
res = r.get_json()
chk("RRHH genera el PIN temporal", r.status_code == 200, res)
PIN_TMP = res.get("pin") or ""
chk("devuelve el PIN una sola vez", len(PIN_TMP) == 6 and PIN_TMP.isdigit(), PIN_TMP)
chk("avisa que es temporal", res.get("temporal") is True)

r = cli.get("/api/asistencia/pines?area=catastro")
res = r.get_json()
uno = next((x for x in res["empleados"] if x["id_empleado"] == 3), None)
chk("la web ve el PIN como temporal", uno and uno["pin"] == "temporal", uno)
chk("la web NUNCA devuelve el PIN", "pin_claro" not in (uno or {}) and
    PIN_TMP not in str(res), "el PIN se filtro en /api/asistencia/pines")

r = cli.post("/api/movil/asistencia/kiosco/marcar", headers=TOKK,
             json={"id_empleado": 3, "pin": PIN_TMP, "device_id": "CEL-CASETA",
                   "selfie": FOTO})
chk("con el PIN temporal todavia no marca -> 409", r.status_code == 409, r.get_json())
chk("pide cambiarlo primero", r.get_json().get("debe_cambiar") is True)

r = cli.post("/api/movil/asistencia/kiosco/cambiar_pin", headers=TOKK,
             json={"id_empleado": 3, "pin": PIN_TMP, "pin_nuevo": "111111"})
chk("PIN nuevo facil se rechaza -> 400", r.status_code == 400, r.get_json())

r = cli.post("/api/movil/asistencia/kiosco/cambiar_pin", headers=TOKK,
             json={"id_empleado": 3, "pin": "000000", "pin_nuevo": "483726"})
chk("PIN actual equivocado se rechaza -> 401", r.status_code == 401, r.get_json())

r = cli.post("/api/movil/asistencia/kiosco/cambiar_pin", headers=TOKK,
             json={"id_empleado": 3, "pin": PIN_TMP, "pin_nuevo": "483726"})
chk("el empleado cambia su PIN", r.status_code == 200, r.get_json())

r = cli.post("/api/movil/asistencia/kiosco/marcar", headers=TOKK,
             json={"id_empleado": 3, "pin": "483726", "device_id": "CEL-CASETA"})
chk("sin foto no se marca en el puesto -> 400", r.status_code == 400, r.get_json())
chk("lo dice con falta_foto", r.get_json().get("falta_foto") is True)

r = cli.post("/api/movil/asistencia/kiosco/marcar", headers=TOKK,
             json={"id_empleado": 3, "pin": "483726", "device_id": "CEL-CASETA",
                   "selfie": FOTO, "lat": -8.1117, "lon": -79.0289, "acc": 15})
res = r.get_json()
chk("marca en el puesto -> 200", r.status_code == 200, res)
chk("queda con metodo KIOSCO", res["marcacion"]["metodo"] == "KIOSCO", res["marcacion"]["metodo"])
chk("queda con la bandera kiosco", "kiosco" in res["marcacion"]["banderas"],
    res["marcacion"]["banderas"])
chk("NO se le reclama la firma de huella",
    "sin_firma" not in res["marcacion"]["banderas"], res["marcacion"]["banderas"])
with app.app_context():
    fila_foto = piezas["Marcacion"].query.filter_by(id_empleado=3, tipo="ENTRADA").first()
    chk("la foto quedo guardada en disco", bool(fila_foto and fila_foto.selfie),
        fila_foto.selfie if fila_foto else None)
    chk("la foto vive en uploads/asistencia",
        bool(fila_foto and "uploads/asistencia" in (fila_foto.selfie or "")),
        fila_foto.selfie if fila_foto else None)
chk("el saludo lleva su nombre", "Maria" in (res.get("mensaje") or "") or
    "MARIA" in (res.get("mensaje") or ""), res.get("mensaje"))
chk("avanza a la siguiente marcacion", res.get("siguiente") in ("SAL_REFRIG", "SALIDA"),
    res.get("siguiente"))

r = cli.post("/api/movil/asistencia/kiosco/marcar", headers=TOKK,
             json={"id_empleado": 3, "pin": "483726", "device_id": "CEL-CASETA",
                   "selfie": FOTO, "tipo": "ENTRADA"})
chk("la misma entrada de nuevo se trata como repetida",
    r.get_json().get("repetida") is True, r.get_json())

print("\n=== 34. PIN incorrecto, bloqueo y limites del puesto ===")
r = cli.post("/api/movil/asistencia/kiosco/marcar", headers=TOKK,
             json={"id_empleado": 3, "pin": "000000", "device_id": "CEL-CASETA",
                   "selfie": FOTO, "tipo": "SALIDA"})
chk("PIN incorrecto -> 401", r.status_code == 401, r.get_json())
chk("avisa cuantos intentos quedan", "intento" in (r.get_json().get("error") or ""),
    r.get_json())

ultimo = None
for _ in range(5):
    ultimo = cli.post("/api/movil/asistencia/kiosco/marcar", headers=TOKK,
                      json={"id_empleado": 3, "pin": "000000", "device_id": "CEL-CASETA",
                            "selfie": FOTO, "tipo": "SALIDA"})
chk("a los 5 intentos queda bloqueado -> 429", ultimo.status_code == 429, ultimo.get_json())
chk("lo dice con bloqueado", ultimo.get_json().get("bloqueado") is True)

r = cli.post("/api/movil/asistencia/kiosco/marcar", headers=TOKK,
             json={"id_empleado": 3, "pin": "483726", "device_id": "CEL-CASETA",
                   "selfie": FOTO, "tipo": "SALIDA"})
chk("bloqueado, el PIN bueno tampoco entra -> 429", r.status_code == 429, r.get_json())

r = cli.post("/api/asistencia/pin", json={"id_empleado": 3, "accion": "desbloquear"})
chk("el supervisor desbloquea", r.status_code == 200, r.get_json())

r = cli.post("/api/movil/asistencia/kiosco/marcar", headers=TOKK,
             json={"id_empleado": 3, "pin": "483726", "device_id": "CEL-CASETA",
                   "selfie": FOTO, "tipo": "SALIDA"})
chk("desbloqueado vuelve a marcar", r.status_code == 200, r.get_json())

r = cli.post("/api/movil/asistencia/kiosco/marcar", headers=TOKK,
             json={"id_empleado": 3, "pin": "483726", "device_id": "OTRO-CEL",
                   "selfie": FOTO, "tipo": "SALIDA"})
chk("otro celular en el puesto -> 403", r.status_code == 403, r.get_json())

with app.app_context():
    db.session.add(Empleado(id_empleado=9, nombres="LUIS", apellidos="FLORES",
                            area="TOMA DE ESTADO", estado="ACTIVO",
                            hora_ingreso="08:00", hora_salida="17:00"))
    db.session.commit()
r = cli.post("/api/movil/asistencia/kiosco/marcar", headers=TOKK,
             json={"id_empleado": 9, "pin": "483726", "device_id": "CEL-CASETA",
                   "selfie": FOTO, "tipo": "ENTRADA"})
chk("un empleado de otra area no marca en ese puesto -> 403", r.status_code == 403, r.get_json())

r = cli.post("/api/asistencia/pin", json={"id_empleado": 3, "accion": "quitar"})
chk("el supervisor quita el PIN", r.status_code == 200, r.get_json())
r = cli.post("/api/movil/asistencia/kiosco/marcar", headers=TOKK,
             json={"id_empleado": 3, "pin": "483726", "device_id": "CEL-CASETA",
                   "selfie": FOTO, "tipo": "SALIDA"})
chk("sin PIN ya no marca -> 409", r.status_code == 409, r.get_json())

with cli.session_transaction() as sdata:
    sdata["user_id"] = 1
r = cli.post("/api/asistencia/pin", json={"id_empleado": 3, "accion": "generar"})
chk("el operario no puede generar PIN -> 403", r.status_code == 403, r.status_code)
r = cli.get("/api/asistencia/pines")
chk("el operario no ve los PIN -> 403", r.status_code == 403, r.status_code)
with cli.session_transaction() as sdata:
    sdata["user_id"] = 2

# =====================================================================
# 35. EL HORARIO GENERAL DE LA OFICINA
# =====================================================================
# Lo que se carga una sola vez y vale para todos: lunes a viernes de
# 08:00 a 17:30 con refrigerio de 13:00 a 14:00, sabado hasta las 13:30
# y domingo libre.
print("\n--- 35. horario general de la oficina ---")
from datetime import time as _time, date as _date

with app.app_context():
    Horario = piezas["Horario"]
    HorarioDetalle = piezas["HorarioDetalle"]
    cab = Horario(id_empleado=None, nombre="Horario de oficina",
                  desde=_date(2020, 1, 1), hasta=None, activo=True)
    db.session.add(cab)
    db.session.flush()
    for d in range(5):
        db.session.add(HorarioDetalle(
            id_horario=cab.id, dia_semana=d, laborable=True,
            hora_ingreso=_time(8, 0), hora_salida=_time(17, 30),
            refrigerio_inicio=_time(13, 0), refrigerio_fin=_time(14, 0)))
    db.session.add(HorarioDetalle(
        id_horario=cab.id, dia_semana=5, laborable=True,
        hora_ingreso=_time(8, 0), hora_salida=_time(13, 30),
        refrigerio_inicio=None, refrigerio_fin=None))
    db.session.add(HorarioDetalle(
        id_horario=cab.id, dia_semana=6, laborable=False))
    db.session.commit()

    emp3 = piezas["Empleado"].query.get(3)
    prog_lun = piezas["programacion"](emp3, _date(2026, 12, 7))    # lunes
    prog_sab = piezas["programacion"](emp3, _date(2026, 12, 12))   # sabado
    prog_dom = piezas["programacion"](emp3, _date(2026, 12, 13))   # domingo

    chk("el horario general se aplica sin cargarlo por empleado",
        prog_lun["origen"] == "horario_general", prog_lun["origen"])
    chk("lunes entra 08:00", piezas["hhmm"](prog_lun["ingreso"]) == "08:00",
        piezas["hhmm"](prog_lun["ingreso"]))
    chk("lunes sale 17:30", piezas["hhmm"](prog_lun["salida"]) == "17:30",
        piezas["hhmm"](prog_lun["salida"]))
    chk("lunes refrigerio 13:00 a 14:00",
        piezas["hhmm"](prog_lun["refrigerio_inicio"]) == "13:00" and
        piezas["hhmm"](prog_lun["refrigerio_fin"]) == "14:00")
    chk("sabado sale 13:30", piezas["hhmm"](prog_sab["salida"]) == "13:30",
        piezas["hhmm"](prog_sab["salida"]))
    chk("sabado sin refrigerio", prog_sab["refrigerio_inicio"] is None)
    chk("domingo no es laborable", prog_dom["laborable"] is False)

    # De lunes a viernes son CUATRO marcaciones; el sabado solo dos.
    chk("el lunes toca marcar salida a refrigerio",
        am.siguiente_tipo(["ENTRADA"], True) == "SAL_REFRIG")
    chk("el sabado despues de entrar toca la salida",
        am.siguiente_tipo(["ENTRADA"], False) == "SALIDA")

    # Un horario propio le gana al general.
    propio = Horario(id_empleado=3, nombre="Prueba", desde=_date(2020, 1, 1),
                     hasta=None, activo=True)
    db.session.add(propio)
    db.session.flush()
    for d in range(7):
        db.session.add(HorarioDetalle(
            id_horario=propio.id, dia_semana=d, laborable=True,
            hora_ingreso=_time(0, 0), hora_salida=_time(23, 59)))
    db.session.commit()
    prog_p = piezas["programacion"](emp3, _date(2026, 12, 7))
    chk("el horario propio le gana al general", prog_p["origen"] == "horario",
        prog_p["origen"])

# =====================================================================
# 36. PERMISO Y COMPENSACION DESDE EL QUIOSCO
# =====================================================================
# El caso pedido desde el primer dia: quiere salir temprano, tiene horas
# acumuladas, el sistema se lo ofrece. Si no le alcanzan, va a RRHH.
# (El empleado 3 quedo con horario 00:00-23:59 para que la prueba de el
#  mismo resultado a cualquier hora del dia en que se corra.)
print("\n--- 36. permiso con compensacion desde el quiosco ---")
# La seccion anterior le quito el PIN: se le repone como lo haria RRHH.
with cli.session_transaction() as sdata:
    sdata['user_id'] = 2
r = cli.post('/api/asistencia/pin', json={'id_empleado': 3, 'accion': 'generar'})
chk('RRHH repone el PIN', r.status_code == 200, r.get_json())
PIN_REP = r.get_json()['pin']
r = cli.post('/api/movil/asistencia/kiosco/cambiar_pin', headers=TOKK,
             json={'id_empleado': 3, 'pin': PIN_REP, 'pin_nuevo': '483726'})
chk('el trabajador vuelve a poner el suyo', r.status_code == 200, r.get_json())

r = cli.post("/api/movil/asistencia/kiosco/permiso", headers=TOKK,
             json={"id_empleado": 3, "pin": "000000", "consultar": True})
chk("permiso con PIN equivocado -> 401", r.status_code == 401, r.get_json())

r = cli.post("/api/movil/asistencia/kiosco/permiso", headers=TOKK,
             json={"id_empleado": 3, "pin": "483726", "consultar": True})
o = r.get_json()
chk("consultar salida temprana -> 200", r.status_code == 200, o)
chk("no crea nada al consultar", o.get("consulta") is True)
chk("sin saldo, todo va a RRHH",
    o["opcion"]["puede_compensar"] is False and
    o["opcion"]["minutos_a_rrhh"] == o["minutos_pedidos"], o["opcion"])

# Se le acreditan 3 horas ratificadas en el banco.
with app.app_context():
    db.session.add(piezas["BancoHoras"](
        id_empleado=3, fecha=hoy, minutos=180, tipo="SOBRETIEMPO",
        estado="RATIFICADO", registrado_el=am.ahora_lima()))
    db.session.commit()
    chk("el saldo del empleado 3 es 180", piezas["saldo_minutos"](3) == 180,
        piezas["saldo_minutos"](3))

r = cli.post("/api/movil/asistencia/kiosco/permiso", headers=TOKK,
             json={"id_empleado": 3, "pin": "483726", "consultar": True})
o = r.get_json()
chk("con saldo, el sistema le ofrece compensar",
    o["opcion"]["puede_compensar"] is True, o["opcion"])
chk("el saldo que ve es el suyo", o["opcion"]["saldo_minutos"] == 180,
    o["opcion"]["saldo_minutos"])
chk("el mensaje le dice cuanto tiene acumulado",
    "3 h" in (o["opcion"]["mensaje"] or ""), o["opcion"]["mensaje"])
# Caso mixto (el que mas se les va a dar): el saldo alcanza para una
# parte y el resto pasa a Recursos Humanos.
chk("caso mixto: compensa lo que alcanza y el resto va a RRHH",
    o["opcion"]["minutos_compensables"] == 180 and o["opcion"]["minutos_a_rrhh"] > 0,
    o["opcion"])

# Con la compensacion automatica APAGADA (como viene de fabrica) igual
# pasa por Recursos Humanos, aunque le alcance el saldo.
r = cli.post("/api/movil/asistencia/kiosco/permiso", headers=TOKK,
             json={"id_empleado": 3, "pin": "483726", "compensar": True,
                   "motivo": "tramite"})
p = r.get_json()
chk("se registra el permiso -> 200", r.status_code == 200, p)
chk("con compensacion automatica apagada, va a RRHH",
    p["estado"] == "SOLICITADO", p["estado"])
with app.app_context():
    ult = (piezas['Permiso'].query.filter_by(id_empleado=3)
           .order_by(piezas['Permiso'].id.desc()).first())
    chk('queda con origen KIOSCO', ult is not None and ult.origen == 'KIOSCO',
        ult.origen if ult else None)
    chk('queda con tipo SALIDA_TEMPRANA',
        ult is not None and ult.tipo == 'SALIDA_TEMPRANA', ult.tipo if ult else None)

# Ahora se enciende la compensacion automatica y se le da saldo de sobra:
# ese es el caso estrella, el que pediste desde el primer dia.
with app.app_context():
    db.session.add(piezas["BancoHoras"](
        id_empleado=3, fecha=hoy, minutos=900, tipo="SOBRETIEMPO",
        estado="RATIFICADO", registrado_el=am.ahora_lima()))
    db.session.commit()
    piezas["AsistenciaConfig"].query.filter_by(clave="COMPENSACION_AUTOMATICA").delete()
    db.session.add(piezas["AsistenciaConfig"](clave="COMPENSACION_AUTOMATICA", valor="1"))
    db.session.commit()
    # Sin esto la regla nueva tardaria hasta un minuto en tomar efecto.
    piezas["olvidar_reglas"]()
    chk("la regla nueva se lee al instante",
        int(piezas["reglas"]()["COMPENSACION_AUTOMATICA"]) == 1,
        piezas["reglas"]().get("COMPENSACION_AUTOMATICA"))

r = cli.post("/api/movil/asistencia/kiosco/permiso", headers=TOKK,
             json={"id_empleado": 3, "pin": "483726", "consultar": True})
o = r.get_json()
chk("con la compensacion automatica, el trato es directo",
    o["opcion"]["automatico"] is True, o["opcion"])

r = cli.post("/api/movil/asistencia/kiosco/permiso", headers=TOKK,
             json={"id_empleado": 3, "pin": "483726", "compensar": True})
p = r.get_json()
chk("se aprueba solo, sin pasar por RRHH", p["estado"] == "APROBADO", p)
chk("se descuenta del banco", p["minutos_compensados"] > 0, p)
chk("el saldo baja", p["saldo_minutos"] < 1080, p["saldo_minutos"])
chk("nada queda pendiente para RRHH", p["minutos_a_rrhh"] == 0, p)

# Ingreso tardio: el otro lado del mismo caso.
r = cli.post("/api/movil/asistencia/kiosco/permiso", headers=TOKK,
             json={"id_empleado": 3, "pin": "483726", "tipo": "INGRESO_TARDIO",
                   "consultar": True})
o = r.get_json()
chk("tambien se puede justificar el ingreso tardio", r.status_code == 200, o)
chk("el ingreso tardio cuenta desde su hora de entrada",
    o["minutos_pedidos"] > 0, o)

# Y el permiso tiene que quedar con el nombre que el motor de planilla
# reconoce. Con cualquier otro se guarda igual y no sirve de nada: la
# tardanza le queda puesta y el trabajador cree que esta cubierto.
r = cli.post("/api/movil/asistencia/kiosco/permiso", headers=TOKK,
             json={"id_empleado": 3, "pin": "483726", "tipo": "INGRESO_TARDIO"})
chk("se registra la llegada tarde -> 200", r.status_code == 200, r.get_json())
with app.app_context():
    ult = (piezas["Permiso"].query.filter_by(id_empleado=3)
           .order_by(piezas["Permiso"].id.desc()).first())
    chk("se guarda como INGRESO_TARDE, que es el que descuenta la tardanza",
        ult is not None and ult.tipo == "INGRESO_TARDE", ult.tipo if ult else None)

# Un trabajador de otro puesto no puede pedir permiso aqui.
r = cli.post("/api/movil/asistencia/kiosco/permiso", headers=TOKK,
             json={"id_empleado": 1, "pin": "483726", "consultar": True})
chk("otro trabajador no pide permiso en este puesto -> 403",
    r.status_code == 403, r.status_code)

# Sin pase del puesto, nada.
r = cli.post("/api/movil/asistencia/kiosco/permiso",
             json={"id_empleado": 3, "pin": "483726", "consultar": True})
chk("sin pase del puesto no hay permiso -> 401", r.status_code == 401, r.status_code)


# =====================================================================
# 37. EL PIN NO CADUCA SOLO
# =====================================================================
# "La clave debe ser eterna hasta que Recursos Humanos decida cuando
# cambiarla." Eso es lo que se comprueba aqui: que el mismo PIN siga
# sirviendo dias despues, sin tocar nada.
print("\n--- 37. el PIN no caduca solo ---")

with app.app_context():
    fila = piezas["kiosco"]["PinEmpleado"].query.get(3)
    chk("el empleado 3 tiene su PIN puesto", fila is not None)
    chk("ya no es el temporal de RRHH", fila.debe_cambiar is False, fila.debe_cambiar)
    chk("no hay ninguna fecha de caducidad en la ficha del PIN",
        not any("vence" in c or "caduca" in c or "expira" in c
                for c in fila.__table__.columns.keys()),
        list(fila.__table__.columns.keys()))
    # Se lo envejece a mano: creado y usado hace medio año.
    viejo = am.ahora_lima() - timedelta(days=180)
    fila.creado_el = viejo
    fila.cambiado_el = viejo
    fila.ultimo_uso = viejo
    db.session.commit()

r = cli.post("/api/movil/asistencia/kiosco/permiso", headers=TOKK,
             json={"id_empleado": 3, "pin": "483726", "consultar": True})
chk("un PIN de hace 180 dias sigue sirviendo", r.status_code == 200, r.get_json())

with app.app_context():
    fila = piezas["kiosco"]["PinEmpleado"].query.get(3)
    chk("y sigue sin pedirle que lo cambie", fila.debe_cambiar is False, fila.debe_cambiar)

# Lo unico que lo cambia es Recursos Humanos, a proposito.
with cli.session_transaction() as sdata:
    sdata["user_id"] = 2
r = cli.post("/api/asistencia/pin", json={"id_empleado": 3, "accion": "generar"})
chk("solo RRHH lo repone", r.status_code == 200, r.get_json())
with app.app_context():
    fila = piezas["kiosco"]["PinEmpleado"].query.get(3)
    chk("y recien ahi vuelve a ser temporal", fila.debe_cambiar is True, fila.debe_cambiar)

# El trabajador vuelve a poner el suyo, para dejar la base como estaba.
PIN_T = r.get_json()["pin"]
r = cli.post("/api/movil/asistencia/kiosco/cambiar_pin", headers=TOKK,
             json={"id_empleado": 3, "pin": PIN_T, "pin_nuevo": "483726"})
chk("el trabajador vuelve a poner el suyo", r.status_code == 200, r.get_json())

# =====================================================================
# 38. NO SE GUARDA UN PERMISO QUE EL MOTOR VA A IGNORAR
# =====================================================================
# El campo "tipo" era texto libre y el motor solo honra cuatro valores.
# Un permiso de lactancia se guardaba igual y no descontaba nada: el
# trabajador creia estar cubierto y la hora le contaba como tardanza.
print("\n--- 38. tipos de permiso que el motor sabe honrar ---")

chk("los cuatro que el motor honra",
    am.TIPOS_PERMISO == ("INGRESO_TARDE", "SALIDA_TEMPRANA",
                         "SALIDA_RETORNO", "DIA_COMPLETO"),
    am.TIPOS_PERMISO)

# Son exactamente los que calcular_jornada() consulta: si alguien agrega
# uno a la lista sin ensenarle al motor a aplicarlo, esto se cae.
import inspect as _inspect
_fuente = _inspect.getsource(am.calcular_jornada)
for _t in am.TIPOS_PERMISO:
    chk("el motor sabe que hacer con %s" % _t, ('"%s"' % _t) in _fuente)

chk("un nombre viejo se traduce",
    am.tipo_permiso_ok("ingreso_tardio")[0] == "INGRESO_TARDE",
    am.tipo_permiso_ok("ingreso_tardio"))
chk("un tipo inventado no pasa", am.tipo_permiso_ok("LACTANCIA")[0] is None)
chk("y dice cuales si valen",
    "SALIDA_TEMPRANA" in (am.tipo_permiso_ok("LACTANCIA")[1] or ""),
    am.tipo_permiso_ok("LACTANCIA")[1])

r = cli.post("/api/movil/asistencia/kiosco/permiso", headers=TOKK,
             json={"id_empleado": 3, "pin": "483726", "tipo": "LACTANCIA",
                   "consultar": True})
chk("el quiosco rechaza el tipo inventado -> 400", r.status_code == 400, r.get_json())

with app.app_context():
    cuantos = piezas["Permiso"].query.filter_by(tipo="LACTANCIA").count()
    chk("y no quedo guardado nada", cuantos == 0, cuantos)


# =====================================================================
# 39. EL PERMISO MANDA SOBRE EL REFRIGERIO
# =====================================================================
# Lo que pasaba: el trabajador con salida temprana aprobada se iba a las
# 15:00 y el quiosco le ofrecia "SALIDA A REFRIGERIO". Quedaba marcado
# como que se fue a almorzar y nunca volvio.
print("\n--- 39. el permiso manda sobre el refrigerio ---")

_hoy = date(2026, 12, 7)                      # un lunes
def _p(tipo, h1, h2, estado="APROBADO"):
    return {"tipo": tipo, "estado": estado,
            "desde": datetime.combine(_hoy, hora_t(h1, 0)),
            "hasta": datetime.combine(_hoy, hora_t(h2, 0))}

# Sin permiso, despues de entrar toca el refrigerio: eso no cambia.
chk("sin permiso sigue tocando el refrigerio",
    am.siguiente_tipo(["ENTRADA"], True, None) == "SAL_REFRIG")

# Con salida temprana aprobada y vigente, toca la SALIDA de verdad.
_ahora = datetime.combine(_hoy, hora_t(15, 0))
_por = am.tipo_por_permiso([_p("SALIDA_TEMPRANA", 15, 17)], _ahora)
chk("con salida temprana vigente le toca SALIDA", _por == "SALIDA", _por)
chk("y ya no se le ofrece el refrigerio",
    am.siguiente_tipo(["ENTRADA"], True, _por) == "SALIDA",
    am.siguiente_tipo(["ENTRADA"], True, _por))

# El caso que faltaba entero: sale 10:00 y vuelve 11:00.
_ahora = datetime.combine(_hoy, hora_t(10, 0))
_por = am.tipo_por_permiso([_p("SALIDA_RETORNO", 10, 11)], _ahora)
chk("con permiso de ida y vuelta le toca SAL_PERMISO", _por == "SAL_PERMISO", _por)
chk("al salir marca SAL_PERMISO",
    am.siguiente_tipo(["ENTRADA"], True, _por) == "SAL_PERMISO")
chk("al volver marca RET_PERMISO",
    am.siguiente_tipo(["ENTRADA", "SAL_PERMISO"], True, _por) == "RET_PERMISO")
# Y DESPUES de volver sigue teniendo su refrigerio: el permiso no se lo come.
chk("vuelto del permiso, todavia le toca su refrigerio",
    am.siguiente_tipo(["ENTRADA", "SAL_PERMISO", "RET_PERMISO"], True, None) == "SAL_REFRIG",
    am.siguiente_tipo(["ENTRADA", "SAL_PERMISO", "RET_PERMISO"], True, None))
chk("y al final su salida",
    am.siguiente_tipo(["ENTRADA", "SAL_PERMISO", "RET_PERMISO",
                       "SAL_REFRIG", "RET_REFRIG"], True, None) == "SALIDA")

# Fuera de la ventana el permiso no manda.
chk("antes de la hora, con margen, ya cuenta",
    am.tipo_por_permiso([_p("SALIDA_RETORNO", 10, 11)],
                        datetime.combine(_hoy, hora_t(9, 45))) == "SAL_PERMISO")
chk("muy antes todavia no",
    am.tipo_por_permiso([_p("SALIDA_RETORNO", 10, 11)],
                        datetime.combine(_hoy, hora_t(8, 30))) is None)
chk("pasada la ventana tampoco",
    am.tipo_por_permiso([_p("SALIDA_RETORNO", 10, 11)],
                        datetime.combine(_hoy, hora_t(12, 0))) is None)
chk("un permiso que RRHH no aprobo no manda nada",
    am.tipo_por_permiso([_p("SALIDA_RETORNO", 10, 11, "SOLICITADO")],
                        datetime.combine(_hoy, hora_t(10, 0))) is None)

# =====================================================================
# 40. EL TRABAJADOR VE LA RESPUESTA DE RECURSOS HUMANOS
# =====================================================================
# Esto faltaba por completo: pedia el permiso en el puesto y el sistema
# no le volvia a decir nada. Un permiso que nadie te confirma es un rumor.
print("\n--- 40. la respuesta de RRHH se ve en el puesto ---")

chk("aprobado de ida y vuelta: le dice que marcar",
    "RETORNO DE PERMISO" in am.aviso_permiso(_p("SALIDA_RETORNO", 10, 11)),
    am.aviso_permiso(_p("SALIDA_RETORNO", 10, 11)))
chk("esperando a RRHH: se lo dice sin rodeos",
    "esperando a Recursos Humanos" in
    am.aviso_permiso(_p("SALIDA_TEMPRANA", 15, 17, "SOLICITADO")),
    am.aviso_permiso(_p("SALIDA_TEMPRANA", 15, 17, "SOLICITADO")))
chk("y le avisa que no se vaya sin respuesta",
    "no te vayas sin respuesta" in
    am.aviso_permiso(_p("SALIDA_TEMPRANA", 15, 17, "SOLICITADO")))
_rech = _p("SALIDA_TEMPRANA", 15, 17, "RECHAZADO")
_rech["respuesta"] = "hay cierre de planilla"
chk("rechazado: lo dice y da el motivo",
    "NO aprobó" in am.aviso_permiso(_rech) and
    "cierre de planilla" in am.aviso_permiso(_rech),
    am.aviso_permiso(_rech))

# Y de punta a punta: lo pide en el puesto y lo ve en la lista.
r = cli.post("/api/movil/asistencia/kiosco/permiso", headers=TOKK,
             json={"id_empleado": 3, "pin": "483726", "tipo": "SALIDA_RETORNO",
                   "minutos": 60, "motivo": "tramite en el banco"})
pp = r.get_json()
chk("se puede pedir salir y volver -> 200", r.status_code == 200, pp)

r = cli.get("/api/movil/asistencia/kiosco/empleados", headers=TOKK)
_lista = r.get_json()
_yo = next((e for e in _lista["empleados"] if e["id_empleado"] == 3), None)
chk("el trabajador aparece en la lista", _yo is not None)
chk("y ve su permiso ahi mismo", bool(_yo.get("permisos")), _yo.get("permisos"))
chk("con el aviso en palabras", bool(_yo.get("permiso_aviso")), _yo.get("permiso_aviso"))
chk("que nombra el estado en que quedo",
    (pp["estado"] == "APROBADO") == ("aprobó" in (_yo["permiso_aviso"] or "")),
    (pp["estado"], _yo["permiso_aviso"]))

# Pedir una ida y vuelta sin decir cuanto no pasa.
r = cli.post("/api/movil/asistencia/kiosco/permiso", headers=TOKK,
             json={"id_empleado": 3, "pin": "483726", "tipo": "SALIDA_RETORNO"})
chk("sin decir cuanto tarda -> 400", r.status_code == 400, r.get_json())
r = cli.post("/api/movil/asistencia/kiosco/permiso", headers=TOKK,
             json={"id_empleado": 3, "pin": "483726", "tipo": "SALIDA_RETORNO",
                   "minutos": 5})
chk("cinco minutos no es un permiso -> 400", r.status_code == 400, r.get_json())


# =====================================================================
# 41. RECURSOS HUMANOS SE ENTERA DE LO QUE ESTA ESPERANDO
# =====================================================================
# El circuito quedaba abierto: el trabajador pedia su permiso de pie
# frente al celular de la caseta, Recursos Humanos esta en otra oficina
# y nadie le avisaba. El permiso dormia en el panel hasta que alguien se
# acordaba de mirar.
print("\n--- 41. el aviso de lo pendiente ---")

cli.cookie_jar.clear() if hasattr(cli, "cookie_jar") else None
with cli.session_transaction() as s:
    s.clear()
r = cli.get("/api/asistencia/pendientes")
chk("sin sesion -> 401", r.status_code == 401, r.status_code)

with cli.session_transaction() as s:
    s["user_id"] = 1
r = cli.get("/api/asistencia/pendientes")
chk("un operario no cuenta lo de los demas -> 403", r.status_code == 403, r.status_code)

with cli.session_transaction() as s:
    s["user_id"] = 2
r = cli.get("/api/asistencia/pendientes")
pend = r.get_json()
chk("el supervisor si -> 200", r.status_code == 200, pend)

# El numero tiene que ser el de la base, no una estimacion.
with app.app_context():
    _desde = datetime.combine(HOY - timedelta(days=30), hora_t(0, 0))
    _real = (piezas["Permiso"].query
             .filter(piezas["Permiso"].estado == "SOLICITADO",
                     piezas["Permiso"].desde >= _desde).count())
chk("cuenta exactamente los que esperan respuesta",
    pend["permisos"] == _real, (pend["permisos"], _real))
chk("y hay al menos uno esperando", _real >= 1, _real)

v = pend.get("permiso_mas_viejo") or {}
chk("dice quien lleva mas tiempo esperando", bool(v.get("nombre")), v)
chk("y de que permiso se trata, en palabras",
    bool(v.get("nombre_tipo")) and v["nombre_tipo"] != v.get("tipo"),
    (v.get("tipo"), v.get("nombre_tipo")))
chk("trae el aviso ya armado", bool(pend.get("aviso")), pend.get("aviso"))

# Y cuenta lo otro que tambien duerme en el panel.
chk("cuenta el sobretiempo sin ratificar", pend.get("sobretiempo", 0) >= 0, pend)
chk("y lo dice en horas, no en minutos sueltos",
    bool(pend.get("sobretiempo_texto")) or pend.get("sobretiempo_minutos") == 0,
    (pend.get("sobretiempo_minutos"), pend.get("sobretiempo_texto")))
chk("el total suma las tres cosas",
    pend["total"] == pend["permisos"] + pend["sobretiempo"] + pend["dias_por_revisar"],
    pend)

# El filtro por area: MARIA es de CATASTRO. Pedido por otra area, su
# permiso no debe aparecer en la cuenta.
r = cli.get("/api/asistencia/pendientes?area=catastro")
_cat = r.get_json()
chk("por area no cuenta mas que el total",
    _cat["permisos"] <= pend["permisos"], (_cat["permisos"], pend["permisos"]))
with app.app_context():
    _de_catastro = set()
    for _e in Empleado.query.all():
        if str(getattr(_e, "area", "") or "").strip().upper() == "CATASTRO":
            _de_catastro.add(int(_e.id_empleado))
    _esperados = (piezas["Permiso"].query
                  .filter(piezas["Permiso"].estado == "SOLICITADO",
                          piezas["Permiso"].desde >= _desde,
                          piezas["Permiso"].id_empleado.in_(sorted(_de_catastro) or [0]))
                  .count())
chk("filtrada por area, cuenta solo los de esa area",
    _cat["permisos"] == _esperados, (_cat["permisos"], _esperados))

# Lo que de verdad importa: que el contador BAJE. Un numero que se queda
# pegado deja de mirarse a la semana.
with app.app_context():
    for _p0 in (piezas["Permiso"].query
                .filter(piezas["Permiso"].estado == "SOLICITADO").all()):
        _p0.estado = "APROBADO"
    db.session.commit()
r = cli.get("/api/asistencia/pendientes")
_vacio = r.get_json()
chk("resueltos todos, el contador baja a cero", _vacio["permisos"] == 0, _vacio)
chk("y el aviso desaparece", _vacio.get("aviso") is None, _vacio.get("aviso"))


# =====================================================================
# 42. LA DEUDA DE HORAS
# =====================================================================
# Las dos politicas a la vez: queda DEBIENDO y lo repone con horas extras,
# y lo que no repuso se le descuenta. No hay contabilidad nueva: el saldo
# del banco ya era una suma con signo, asi que una fila negativa lo deja
# en rojo sola y una fila positiva lo saca.
print("\n--- 42. la deuda de horas ---")

# --- la cuenta, sin tocar la base ------------------------------------
o = am.opciones_salida_temprana(0, 60, None, debe_minutos=0)
chk("sin saldo, se le puede aprobar a cuenta", o["puede_deber"] is True, o)
chk("y queda debiendo lo que pidio", o["minutos_a_deber"] == 60, o)
o = am.opciones_salida_temprana(0, 60, {"DEUDA_PERMITIDA": 0})
chk("si la empresa no lo permite, no se puede", o["puede_deber"] is False, o)
chk("y lo dice en palabras", "no aprueba permisos a cuenta" in (o["mensaje_deuda"] or ""),
    o["mensaje_deuda"])
o = am.opciones_salida_temprana(0, 60, {"DEUDA_MAXIMA_MIN": 120}, debe_minutos=90)
chk("el tope corta: 90 + 60 pasa de 120", o["puede_deber"] is False, o)
chk("y dice cual es el tope", "tope" in (o["mensaje_deuda"] or ""), o["mensaje_deuda"])
o = am.opciones_salida_temprana(0, 30, {"DEUDA_MAXIMA_MIN": 120}, debe_minutos=90)
chk("justo en el tope si entra", o["puede_deber"] is True, o)
o = am.opciones_salida_temprana(0, 30, None, debe_minutos=60, deuda_vencida=True)
chk("con la deuda vencida no se le presta mas", o["puede_deber"] is False, o)
o = am.opciones_salida_temprana(240, 60, None, debe_minutos=0)
chk("con saldo de sobra no hay deuda que ofrecer", o["puede_deber"] is False, o)
chk("se compensa y ya", o["minutos_compensables"] == 60, o)

# --- un trabajador nuevo, para no arrastrar lo de las otras pruebas --
with app.app_context():
    db.session.add(Empleado(id_empleado=7, nombres="JOSE", apellidos="TORRES",
                            dni="66666666", cargo="ASISTENTE", area="CATASTRO",
                            estado="ACTIVO", hora_ingreso="08:00", hora_salida="17:00"))
    db.session.commit()
    chk("empieza sin deber nada", piezas["saldo_detalle"](7)["debe_minutos"] == 0,
        piezas["saldo_detalle"](7))

with cli.session_transaction() as s:
    s["user_id"] = 2                      # el supervisor

# --- se va una hora sin tener saldo, y RRHH se lo aprueba A CUENTA ---
with app.app_context():
    _p7 = piezas["Permiso"](
        id_empleado=7, tipo="SALIDA_RETORNO",
        desde=datetime.combine(hoy, hora_t(10, 0)),
        hasta=datetime.combine(hoy, hora_t(11, 0)),
        estado="SOLICITADO", origen="KIOSCO", con_goce=True,
        minutos_compensados=0, solicitado_el=am.ahora_lima())
    db.session.add(_p7)
    db.session.commit()
    ID7 = int(_p7.id)

r = cli.post("/api/asistencia/resolver_permiso",
             json={"id": ID7, "aprueba": True, "como": "deber"})
res = r.get_json()
chk("se aprueba a cuenta -> 200", r.status_code == 200, res)
chk("y el permiso queda APROBADO", res["permiso"]["estado"] == "APROBADO", res["permiso"])
chk("el permiso dice cuanto quedo debiendo",
    res["permiso"]["minutos_deuda"] == 60, res["permiso"])
chk("queda debiendo 1 h", res["saldo"]["debe_minutos"] == 60, res["saldo"])
chk("el saldo quedo en rojo", res["saldo"]["saldo_minutos"] == -60, res["saldo"])
chk("y se lo dice con sus palabras",
    "debiendo" in (res["permiso"]["respuesta"] or ""), res["permiso"]["respuesta"])
with app.app_context():
    _fila = piezas["BancoHoras"].query.filter_by(id_permiso=ID7, tipo="DEUDA").first()
    chk("la deuda entro al banco como fila negativa",
        _fila is not None and _fila.minutos == -60, getattr(_fila, "minutos", None))
    chk("y entro RATIFICADA: el tiempo ya se lo llevo",
        _fila.estado == "RATIFICADO", _fila.estado)
    chk("una deuda no vence nunca", _fila.vence is None, _fila.vence)

# --- volver a guardarlo no le cobra dos veces ------------------------
r = cli.post("/api/asistencia/resolver_permiso",
             json={"id": ID7, "aprueba": True, "como": "deber"})
chk("re-aprobarlo no le cobra el doble",
    r.get_json()["saldo"]["debe_minutos"] == 60, r.get_json()["saldo"])

# --- el tope -------------------------------------------------------
with app.app_context():
    piezas["AsistenciaConfig"].query.filter_by(clave="DEUDA_MAXIMA_MIN").delete()
    db.session.add(piezas["AsistenciaConfig"](clave="DEUDA_MAXIMA_MIN", valor="90"))
    db.session.commit()
    piezas["olvidar_reglas"]()
    _p8 = piezas["Permiso"](
        id_empleado=7, tipo="SALIDA_TEMPRANA",
        desde=datetime.combine(hoy, hora_t(15, 0)),
        hasta=datetime.combine(hoy, hora_t(17, 0)),
        estado="SOLICITADO", origen="KIOSCO", con_goce=True,
        minutos_compensados=0, solicitado_el=am.ahora_lima())
    db.session.add(_p8)
    db.session.commit()
    ID8 = int(_p8.id)
r = cli.post("/api/asistencia/resolver_permiso",
             json={"id": ID8, "aprueba": True, "como": "deber"})
chk("pasado el tope no se le aprueba a cuenta -> 400", r.status_code == 400, r.get_json())
chk("y se explica por que", "tope" in (r.get_json().get("error") or ""), r.get_json())
with app.app_context():
    chk("y no se le anoto nada", piezas["saldo_detalle"](7)["debe_minutos"] == 60,
        piezas["saldo_detalle"](7))
    piezas["AsistenciaConfig"].query.filter_by(clave="DEUDA_MAXIMA_MIN").delete()
    db.session.commit()
    piezas["olvidar_reglas"]()

# --- SIN GOCE: la otra politica, en el mismo permiso -----------------
r = cli.post("/api/asistencia/resolver_permiso",
             json={"id": ID8, "aprueba": True, "como": "sin_goce"})
res = r.get_json()
chk("aprobar sin goce -> 200", r.status_code == 200, res)
chk("el permiso queda marcado sin goce", res["permiso"]["con_goce"] is False, res["permiso"])
chk("sin goce no le suma deuda", res["saldo"]["debe_minutos"] == 60, res["saldo"])
chk("y se lo dice", "descuentan" in (res["permiso"]["respuesta"] or ""),
    res["permiso"]["respuesta"])

# --- ESTO ES LO QUE PIDIO: lo repone trabajando ----------------------
# Hace 1 h extra otro dia. El sobretiempo entra al MISMO banco, asi que
# la deuda se salda sola. No hace falta que nadie cruce nada a mano.
with app.app_context():
    db.session.add(piezas["BancoHoras"](
        id_empleado=7, fecha=hoy, minutos=60, tipo="SOBRETIEMPO",
        estado="PENDIENTE", registrado_el=am.ahora_lima(),
        nota="Se quedo despues de su hora"))
    db.session.commit()
    chk("el sobretiempo sin ratificar todavia no le salda nada",
        piezas["saldo_detalle"](7)["debe_minutos"] == 60,
        piezas["saldo_detalle"](7))
    _st = (piezas["BancoHoras"].query
           .filter_by(id_empleado=7, tipo="SOBRETIEMPO").first())
    _st.estado = "RATIFICADO"
    db.session.commit()
    det = piezas["saldo_detalle"](7)
    chk("ratificado, la hora extra paga la deuda", det["debe_minutos"] == 0, det)
    chk("y queda a cero, ni debiendo ni a favor", det["saldo_minutos"] == 0, det)

# --- y si hace mas de lo que debia, le queda a favor -----------------
with app.app_context():
    db.session.add(piezas["BancoHoras"](
        id_empleado=7, fecha=hoy - timedelta(days=1), minutos=45, tipo="SOBRETIEMPO",
        estado="RATIFICADO", registrado_el=am.ahora_lima()))
    db.session.commit()
    det = piezas["saldo_detalle"](7)
    chk("lo que sobra le queda a favor", det["tiene_minutos"] == 45, det)
    chk("y ya no debe nada", det["debe_minutos"] == 0, det)

# --- lo ganado caduca a los 90 dias; lo DEBIDO no caduca nunca -------
# Si la deuda venciera, bastaria con esperar.
with app.app_context():
    piezas["BancoHoras"].query.filter_by(id_empleado=7).delete()
    db.session.add(piezas["BancoHoras"](
        id_empleado=7, fecha=hoy - timedelta(days=400), minutos=-120,
        tipo="DEUDA", estado="RATIFICADO", vence=None,
        registrado_el=am.ahora_lima()))
    db.session.commit()
    det = piezas["saldo_detalle"](7)
    chk("una deuda de hace mas de un ano sigue debiendose",
        det["debe_minutos"] == 120, det)
    chk("y sale marcada como vencida de plazo", det["vencida"] is True, det)

# --- la pantalla del cierre -----------------------------------------
r = cli.get("/api/asistencia/deudas")
d = r.get_json()
chk("la lista de deudores responde", r.status_code == 200, d)
_j = next((x for x in d["deudores"] if x["id_empleado"] == 7), None)
chk("JOSE sale como deudor", _j is not None, d["deudores"])
chk("con lo que debe", _j and _j["debe_minutos"] == 120, _j)
chk("y marcado fuera de plazo", _j and _j["vencida"] is True, _j)
chk("el total suma", d["minutos"] >= 120, d)
r = cli.get("/api/asistencia/deudas?area=lecturas")
chk("filtrado por otra area no sale",
    all(x["id_empleado"] != 7 for x in r.get_json()["deudores"]), r.get_json())

with cli.session_transaction() as s:
    s["user_id"] = 1
r = cli.get("/api/asistencia/deudas")
chk("un operario no ve quien debe -> 403", r.status_code == 403, r.status_code)
with cli.session_transaction() as s:
    s["user_id"] = 2

# --- lo pendiente tambien avisa de las deudas vencidas ---------------
r = cli.get("/api/asistencia/pendientes")
pp2 = r.get_json()
chk("el aviso a RRHH cuenta las deudas vencidas",
    pp2.get("deudas_vencidas", 0) >= 1, pp2)
chk("y dice cuanto tiempo es", pp2.get("deuda_vencida_minutos", 0) >= 120, pp2)

# --- cerrarla: descontar --------------------------------------------
with app.app_context():
    _pd = piezas["Permiso"](
        id_empleado=7, tipo="SALIDA_TEMPRANA",
        desde=datetime.combine(hoy, hora_t(16, 0)),
        hasta=datetime.combine(hoy, hora_t(17, 0)),
        estado="APROBADO", origen="KIOSCO", con_goce=True,
        minutos_compensados=0, solicitado_el=am.ahora_lima())
    db.session.add(_pd)
    db.session.commit()
    IDD = int(_pd.id)
    db.session.add(piezas["BancoHoras"](
        id_empleado=7, fecha=hoy, minutos=-30, tipo="DEUDA", estado="RATIFICADO",
        id_permiso=IDD, vence=None, registrado_el=am.ahora_lima()))
    db.session.commit()

r = cli.post("/api/asistencia/saldar_deuda",
             json={"id_empleado": 7, "como": "descontar", "nota": "cierre de diciembre"})
res = r.get_json()
chk("se puede cerrar la deuda descontandola -> 200", r.status_code == 200, res)
chk("se descuenta todo lo que debia", res["minutos"] == 150, res)
chk("y queda a cero", res["saldo"]["debe_minutos"] == 0, res["saldo"])
with app.app_context():
    chk("el permiso que la origino queda SIN GOCE",
        db.session.get(piezas["Permiso"], IDD).con_goce is False)
    _aj = (piezas["BancoHoras"].query
           .filter_by(id_empleado=7, tipo="AJUSTE")
           .order_by(piezas["BancoHoras"].id.desc()).first())
    chk("queda escrito quien lo decidio y por que",
        _aj is not None and "supervisor1" in (_aj.nota or "") and
        "diciembre" in (_aj.nota or ""), getattr(_aj, "nota", None))

r = cli.post("/api/asistencia/saldar_deuda", json={"id_empleado": 7, "como": "descontar"})
chk("sin deuda no hay nada que cerrar -> 400", r.status_code == 400, r.get_json())
r = cli.post("/api/asistencia/saldar_deuda", json={"id_empleado": 7, "como": "lo que sea"})
chk("hay que decir que hacer con ella -> 400", r.status_code == 400, r.get_json())

# --- cerrarla: condonar ---------------------------------------------
with app.app_context():
    _pc = piezas["Permiso"](
        id_empleado=7, tipo="SALIDA_TEMPRANA",
        desde=datetime.combine(hoy, hora_t(16, 0)),
        hasta=datetime.combine(hoy, hora_t(17, 0)),
        estado="APROBADO", origen="KIOSCO", con_goce=True,
        minutos_compensados=0, solicitado_el=am.ahora_lima())
    db.session.add(_pc)
    db.session.commit()
    IDC = int(_pc.id)
    db.session.add(piezas["BancoHoras"](
        id_empleado=7, fecha=hoy, minutos=-40, tipo="DEUDA", estado="RATIFICADO",
        id_permiso=IDC, vence=None, registrado_el=am.ahora_lima()))
    db.session.commit()
r = cli.post("/api/asistencia/saldar_deuda",
             json={"id_empleado": 7, "como": "perdonar", "nota": "primera vez"})
res = r.get_json()
chk("condonarla tambien se puede", r.status_code == 200, res)
chk("y queda a cero", res["saldo"]["debe_minutos"] == 0, res["saldo"])
with app.app_context():
    chk("pero el permiso NO queda sin goce: se le condono",
        db.session.get(piezas["Permiso"], IDC).con_goce is True)

# --- rechazar un permiso borra su deuda ------------------------------
with app.app_context():
    _pr = piezas["Permiso"](
        id_empleado=7, tipo="SALIDA_TEMPRANA",
        desde=datetime.combine(hoy, hora_t(15, 30)),
        hasta=datetime.combine(hoy, hora_t(17, 0)),
        estado="SOLICITADO", origen="KIOSCO", con_goce=True,
        minutos_compensados=0, solicitado_el=am.ahora_lima())
    db.session.add(_pr)
    db.session.commit()
    IDR = int(_pr.id)
r = cli.post("/api/asistencia/resolver_permiso",
             json={"id": IDR, "aprueba": True, "como": "deber"})
chk("primero se le aprueba a cuenta", r.get_json()["saldo"]["debe_minutos"] == 90,
    r.get_json()["saldo"])
r = cli.post("/api/asistencia/resolver_permiso",
             json={"id": IDR, "aprueba": False, "respuesta": "no se puede ese dia"})
chk("al rechazarlo, la deuda desaparece: no se fue",
    r.get_json()["saldo"]["debe_minutos"] == 0, r.get_json()["saldo"])

# --- lo de siempre sigue igual ---------------------------------------
r = cli.post("/api/asistencia/resolver_permiso",
             json={"id": IDR, "aprueba": True, "como": "no existe"})
chk("una forma inventada de aprobar -> 400", r.status_code == 400, r.get_json())


try:
    db.engine.dispose()
except Exception:
    pass
import shutil
shutil.rmtree(carpeta, ignore_errors=True)

print("\n" + "=" * 60)
if fallos:
    print("FALLARON %d prueba(s):" % len(fallos))
    for f in fallos:
        print("   - " + f)
    sys.exit(1)
print("TODAS LAS PRUEBAS PASARON")
