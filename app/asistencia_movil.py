"""
ASISTENCIA CON MARCACIÓN REAL (app móvil / kiosco -> sistema web)
================================================================
Hoy la asistencia se registra a mano: el supervisor (o RRHH) pone una letra por
día en empleado_lectura, empleado_catastro, empleado_administrativo, etc.
Eso NO cambia: esas tablas siguen siendo la planilla y siguen cerrándose del 26
al 25. Lo que se agrega aquí es la capa de abajo, la que faltaba:

    el trabajador marca -> queda la hora, el lugar y la evidencia
                        -> el sistema calcula el día
                        -> RRHH confirma la letra

Cómo se garantiza que marque el trabajador y no un compañero (ningún factor
alcanza solo; lo que sirve es que estén los cuatro a la vez):
  1. El celular está atado a la cuenta      (tabla vinculo_dispositivo, ya existía)
  2. La marcación viene firmada por una llave que el celular solo puede usar
     después de una huella válida            (tabla llave_biometrica)
  3. Queda una selfie con la hora y el lugar (evidencia para el supervisor)
  4. El punto de la marcación tiene que calzar con el rastro de ubicacion_operario
     que la app ya manda cada minuto         (si no calza, el sistema avisa)

Tablas (se crean solas la primera vez; también está el script SQL):
  marcacion, jornada_dia, permiso, banco_horas,
  horario, horario_detalle, geocerca, asistencia_config, llave_biometrica

Rutas para la APP (sin cookie de sesión: usan un pase firmado):
  POST /api/movil/asistencia/sesion           {user, password, device_id, modelo} -> {token, reglas}
  POST /api/movil/asistencia/llave            Bearer  {llave_publica, device_id}
  GET  /api/movil/asistencia/estado           Bearer  -> qué toca marcar, horario, saldo, permisos
  POST /api/movil/asistencia/marcar           Bearer  {tipo, t, lat, lon, acc, firma, selfie...}
  POST /api/movil/asistencia/permiso          Bearer  {tipo, desde, hasta, motivo, compensar}
  GET  /api/movil/asistencia/mis_marcaciones  Bearer  ?desde=&hasta=   (derecho del trabajador)

Rutas para la WEB (sesión iniciada + permiso de supervisión):
  GET  /api/asistencia/dia?fecha=AAAA-MM-DD
  POST /api/asistencia/ratificar_sobretiempo  {id, aprueba}
  POST /api/asistencia/marcar_por_tercero     {id_empleado, tipo, fecha_hora, motivo}
  POST /api/asistencia/anular_marcacion       {id, motivo}
"""
import base64
import hashlib
import logging
import math
import os
import time
import traceback
from datetime import date, datetime, time as hora_t, timedelta
from zoneinfo import ZoneInfo

from flask import jsonify, request, send_file, session

log = logging.getLogger(__name__)
LIMA = ZoneInfo("America/Lima")

# Tipos de marcación, en el orden normal de un día de trabajo.
TIPOS = ("ENTRADA", "SAL_REFRIG", "RET_REFRIG", "SALIDA", "SAL_PERMISO", "RET_PERMISO")

# Los UNICOS tipos de permiso que el motor de planilla sabe honrar. Si se
# guarda uno distinto, el permiso queda en la tabla y no descuenta nada:
# el trabajador cree que esta cubierto y la hora le cuenta igual. Por eso
# se rechaza en la puerta en vez de aceptarlo y perderlo.
#   INGRESO_TARDE   : llego tarde, se le autoriza hasta "hasta"
#   SALIDA_TEMPRANA : se va antes, autorizado desde "desde"
#   SALIDA_RETORNO  : sale a un tramite y vuelve el mismo dia
#   DIA_COMPLETO    : no viene, con la letra de planilla que corresponda
TIPOS_PERMISO = ("INGRESO_TARDE", "SALIDA_TEMPRANA", "SALIDA_RETORNO", "DIA_COMPLETO")

# Nombres que alguna version de la app mando mal. Se aceptan y se
# traducen, para no romper un celular que todavia no se actualizo.
SINONIMOS_PERMISO = {"INGRESO_TARDIO": "INGRESO_TARDE",
                     "SALIDA_TEMPRANO": "SALIDA_TEMPRANA"}
TIPOS_JORNADA = ("ENTRADA", "SAL_REFRIG", "RET_REFRIG", "SALIDA")
METODOS = ("APP_BIOMETRIA", "KIOSCO", "TERCERO", "MANUAL_RRHH")

ESTADOS_CESE = ("CESADO", "CESE", "INACTIVO", "RENUNCIO")

# Las letras de la planilla, tal como están en la leyenda del sistema web.
# El módulo SUGIERE una; la que vale es la que confirma el supervisor o RRHH.
LETRAS = (
    ("A", "DÍA ASISTIDO"), ("T", "TARDANZA"), ("MJ", "MEDIA JORNADA"), ("DT", "DOMINGO TRABAJADO"),
    ("FT", "FERIADO TRABAJADO"), ("LG", "LICENCIA CON GOCE DE HABER"),
    ("DM", "DESCANSO MÉDICO"), ("V", "VACACIONES"), ("LSG", "LICENCIA SIN GOCE DE HABER"),
    ("F", "FALTA"), ("R", "RENUNCIÓ"), ("SU", "SUSP. PERFECTA LABORES"), ("CE", "CESE"),
    ("FG", "FERIADO GANADO"), ("LD", "LICENCIA POR DEFUNCION"), ("DC", "DIA COMPENSADO"),
    ("AP", "ASISTENCIA PROYECTADA"), ("LP", "LICENCIA PATERNIDAD"),
    ("LM", "LICENCIA MATERNIDAD"), ("LFG", "LIC. FAMILIAR GRAVE"),
    ("TC", "TERMINO DE CONTRATO"),
)
LETRAS_VALIDAS = tuple(x[0] for x in LETRAS)

# Los movimientos del banco de horas. Lista cerrada a proposito: el saldo
# es una suma con signo y un tipo inventado entraria igual, sumando o
# restando sin que nadie entienda por que.
#   SOBRETIEMPO  (+) lo que trabajo de mas
#   COMPENSACION (-) saldo que SI tenia y uso para salir antes
#   DEUDA        (-) tiempo que se llevo SIN tenerlo: queda debiendo
#   AJUSTE       (+/-) lo que Recursos Humanos corrige a mano
TIPOS_BANCO = ("SOBRETIEMPO", "COMPENSACION", "DEUDA", "AJUSTE")

MESES = ("Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto",
         "Septiembre", "Octubre", "Noviembre", "Diciembre")

# Valores por defecto. Los que RRHH decide se leen de la tabla asistencia_config
# y pisan a estos, así se cambian sin tocar el programa.
CFG_ASISTENCIA = {
    "TOKEN_DIAS": 120,
    "TOLERANCIA_INGRESO_MIN": 10,
    "TOLERANCIA_SALIDA_MIN": 5,
    "TOLERANCIA_REFRIGERIO_MIN": 10,   # minutos de gracia sobre el refrigerio programado antes de contar exceso/tardanza
    "SOBRETIEMPO_MINIMO_MIN": 15,
    "SOBRETIEMPO_REQUIERE_OK": 1,      # el sobretiempo entra al banco solo si el supervisor lo ratifica
    "REFRIGERIO_MIN": 60,
    "RADIO_GEOCERCA_M": 150,
    "PRECISION_MAX_M": 200,
    "RECHAZA_FUERA_DE_ZONA": 0,
    "RECHAZA_SIN_FIRMA": 0,            # en 0 mientras la app vieja todavía no firma
    "RECHAZA_MOCK": 1,                 # ubicación falsa: esto sí se rechaza siempre
    "MAX_DIAS_ATRAS": 7,
    "IDEMPOTENCIA_MIN": 3,
    "DESFASE_RELOJ_MS": 120000,
    "VELOCIDAD_IMPOSIBLE_KMH": 140,
    "CORROBORA_VENTANA_MIN": 20,
    "SALDO_VENCE_DIAS": 90,
    "MEDIA_JORNADA_PORCENTAJE": 60,
    "COMPENSACION_AUTOMATICA": 0,      # 1 = si le alcanza el saldo, se aprueba solo
    # La deuda de horas: se va sin tener saldo y queda debiendo.
    "DEUDA_PERMITIDA": 1,              # 0 = nadie se va a cuenta de horas que no tiene
    "DEUDA_MAXIMA_MIN": 480,           # tope de lo que puede deber (8 h = una jornada)
    "DEUDA_PLAZO_DIAS": 30,            # cuanto tiene para reponerla antes de que se descuente
    "JORNADA_MIN_DEFECTO": 480,        # 8 h, cuando no hay horario cargado
    # Quién ve y corrige asistencia en la web (el rol CONTIENE alguna de estas):
    "ROLES": ("ADMIN", "SUPERV", "JEFE", "GEREN", "COORD", "RRHH"),
    "USUARIOS_EXTRA": ("supervisor1", "administrativo_yta"),
    "USUARIOS_PREFIJOS": ("sup_",),
}

# Avisos que se guardan en marcacion.banderas (texto separado por comas).
# Ninguno impide marcar por sí solo: sirven para que el supervisor revise.
BANDERAS = {
    "fuera_de_zona":           "Marcó fuera de las zonas autorizadas",
    "precision_mala":          "El GPS tenía poca precisión",
    "sin_gps":                 "Marcó sin coordenadas",
    "reloj_desfasado":         "El reloj del celular estaba desfasado",
    "diferida":                "Se marcó sin señal y subió después",
    "sin_firma":               "La app no firmó la marcación con la huella",
    "firma_invalida":          "La firma de la marcación no se pudo verificar",
    "llave_reemplazada":       "La huella del celular cambió desde la última vez",
    "gps_falso":               "El celular tenía activada una ubicación simulada",
    "trayectoria_incoherente": "El rastro del celular no calza con el lugar de la marcación",
    "sin_rastro":              "No hay rastro de ubicación alrededor de la marcación",
    "sin_selfie":              "No se envió la foto de evidencia",
    "por_tercero":             "La registró otra persona, no el trabajador",
    "kiosco":                  "Marcó en el puesto compartido, con su PIN y su foto",
}


# =============================================================================
#  FUNCIONES PURAS (no tocan la base de datos; se pueden probar solas)
# =============================================================================
def ahora_lima():
    return datetime.now(LIMA).replace(tzinfo=None)


def ms_a_lima(ms):
    return datetime.fromtimestamp(ms / 1000.0, LIMA).replace(tzinfo=None, microsecond=0)


def distancia_m(lat1, lon1, lat2, lon2):
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(min(1.0, math.sqrt(a)))


def num(v, minimo=None, maximo=None):
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    if math.isnan(x) or math.isinf(x):
        return None
    if minimo is not None and x < minimo:
        return None
    if maximo is not None and x > maximo:
        return None
    return x


def parse_hora(texto):
    """'08:00', '8:00', '08:00:00' o un time -> time. Devuelve None si no se entiende."""
    if texto is None or texto == "":
        return None
    if isinstance(texto, hora_t):
        return texto
    if isinstance(texto, datetime):
        return texto.time()
    s = str(texto).strip()
    for formato in ("%H:%M:%S", "%H:%M", "%H.%M"):
        try:
            return datetime.strptime(s, formato).time()
        except ValueError:
            continue
    return None


def parse_fecha(texto):
    if not texto:
        return None
    try:
        return datetime.strptime(str(texto)[:10], "%Y-%m-%d").date()
    except ValueError:
        return None


def parse_fecha_hora(texto):
    if not texto:
        return None
    s = str(texto).strip().replace("T", " ")[:19]
    for formato in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
        try:
            return datetime.strptime(s, formato)
        except ValueError:
            continue
    return None


def minutos_entre(desde, hasta):
    if desde is None or hasta is None:
        return 0
    return int(round((hasta - desde).total_seconds() / 60.0))


def unir(fecha, hora, dia_siguiente=False):
    """date + time -> datetime (sumando un día si el turno cruza la medianoche)."""
    if fecha is None or hora is None:
        return None
    base = datetime.combine(fecha, hora)
    return base + timedelta(days=1) if dia_siguiente else base


def texto_minutos(minutos):
    """125 -> '2 h 5 min', -90 -> '-1 h 30 min'. Para los mensajes que ve el trabajador."""
    minutos = int(minutos or 0)
    if minutos == 0:
        return "0 min"
    signo = "-" if minutos < 0 else ""
    h, m = divmod(abs(minutos), 60)
    if h and m:
        return "%s%d h %d min" % (signo, h, m)
    if h:
        return "%s%d h" % (signo, h)
    return "%s%d min" % (signo, m)


def tipo_por_permiso(permisos, ahora, margen_min=20):
    """
    Qué marcación le toca AHORA por tener un permiso aprobado vigente.

    Devuelve "SAL_PERMISO" (sale y vuelve hoy), "SALIDA" (se va antes y no
    vuelve) o None.

    El margen existe porque el trabajador llega al puesto unos minutos
    antes de su hora y no tiene por qué saber que el sistema le exige el
    minuto exacto.
    """
    if not permisos or ahora is None:
        return None
    margen = timedelta(minutes=int(margen_min or 0))
    for p in permisos:
        if p.get("estado") not in ("APROBADO", "USADO"):
            continue
        desde, hasta = p.get("desde"), p.get("hasta")
        if not desde or not hasta:
            continue
        if not (desde - margen <= ahora <= hasta):
            continue
        if p.get("tipo") == "SALIDA_RETORNO":
            return "SAL_PERMISO"
        if p.get("tipo") == "SALIDA_TEMPRANA":
            return "SALIDA"
    return None


def siguiente_tipo(hechas, con_refrigerio=True, por_permiso=None):
    """
    hechas: lista de tipos ya marcados hoy (sin anuladas).
    por_permiso: lo que devuelve tipo_por_permiso(), o None.
    Devuelve el tipo que le toca marcar ahora, o None si ya cerró el día.
    """
    hechas = set(hechas or ())
    if "ENTRADA" not in hechas:
        return "ENTRADA"
    if "SALIDA" in hechas:
        return None
    # Volver de un permiso es lo primero: si salio, tiene que volver antes
    # de cualquier otra cosa.
    if "SAL_PERMISO" in hechas and "RET_PERMISO" not in hechas:
        return "RET_PERMISO"
    # Tiene permiso aprobado para salir AHORA: eso manda sobre el
    # refrigerio. Sin esto, el que se va temprano con permiso quedaba
    # marcado como que salio a almorzar y nunca volvio.
    if por_permiso == "SAL_PERMISO" and "SAL_PERMISO" not in hechas:
        return "SAL_PERMISO"
    if por_permiso == "SALIDA":
        return "SALIDA"
    if con_refrigerio:
        # Esto faltaba: la salida a refrigerio nunca se ofrecia, asi que
        # despues de la entrada el sistema saltaba directo a la SALIDA y el
        # refrigerio quedaba sin marcar. Quien no sale a refrigerio puede
        # marcar su SALIDA igual: validar_orden lo permite.
        if "SAL_REFRIG" not in hechas:
            return "SAL_REFRIG"
        if "RET_REFRIG" not in hechas:
            return "RET_REFRIG"
    return "SALIDA"


def validar_orden(tipo, hechas):
    """
    ¿Tiene sentido esta marcación con lo que ya marcó hoy?
    Devuelve (True, None) o (False, mensaje para el trabajador).
    """
    hechas = set(hechas or ())
    if tipo not in TIPOS:
        return False, "Tipo de marcación no válido."
    if tipo == "ENTRADA":
        if "ENTRADA" in hechas:
            return False, "Ya marcaste tu entrada hoy."
        return True, None
    if "ENTRADA" not in hechas:
        return False, "Primero tienes que marcar tu entrada."
    if "SALIDA" in hechas:
        return False, "Ya cerraste tu jornada de hoy. Avisa a tu supervisor si falta algo."
    if tipo == "SAL_REFRIG" and "SAL_REFRIG" in hechas:
        return False, "Ya marcaste tu salida a refrigerio."
    if tipo == "RET_REFRIG":
        if "SAL_REFRIG" not in hechas:
            return False, "No marcaste tu salida a refrigerio."
        if "RET_REFRIG" in hechas:
            return False, "Ya marcaste tu retorno de refrigerio."
    if tipo == "RET_PERMISO" and "SAL_PERMISO" not in hechas:
        return False, "No marcaste tu salida por permiso."
    if tipo == "SALIDA":
        if "SAL_REFRIG" in hechas and "RET_REFRIG" not in hechas:
            return False, "Marca primero tu retorno de refrigerio."
        if "SAL_PERMISO" in hechas and "RET_PERMISO" not in hechas:
            return False, "Marca primero tu retorno del permiso."
    return True, None


def tipo_permiso_ok(texto):
    """
    Normaliza el tipo de permiso. Devuelve (tipo, None) o (None, motivo).

    Existe para que nadie pueda guardar un permiso que el motor va a
    ignorar en silencio.
    """
    t = str(texto or "SALIDA_TEMPRANA").strip().upper()
    t = SINONIMOS_PERMISO.get(t, t)
    if t not in TIPOS_PERMISO:
        return None, ("Ese tipo de permiso no existe. Los que el sistema sabe "
                      "aplicar son: %s." % ", ".join(TIPOS_PERMISO))
    return t, None


NOMBRE_PERMISO = {
    "INGRESO_TARDE": "llegada tarde",
    "SALIDA_TEMPRANA": "salida temprana",
    "SALIDA_RETORNO": "salida con retorno",
    "DIA_COMPLETO": "día completo",
}


def aviso_permiso(p):
    """
    Lo que el trabajador tiene que leer sobre su permiso, en una frase.

    Esto faltaba por completo: pedia el permiso en el puesto y el sistema
    no le volvia a decir nada. Se iba sin saber si Recursos Humanos se lo
    aprobo, y eso convierte un permiso en un rumor.
    """
    if not p:
        return None
    nombre = NOMBRE_PERMISO.get(p.get("tipo"), "permiso")
    desde, hasta = p.get("desde"), p.get("hasta")
    h1 = desde.strftime("%H:%M") if desde else "?"
    h2 = hasta.strftime("%H:%M") if hasta else "?"
    estado = p.get("estado")
    if estado in ("APROBADO", "USADO"):
        if p.get("tipo") == "SALIDA_RETORNO":
            return ("Recursos Humanos aprobó tu salida de %s a %s. Marca "
                    "SALIDA CON PERMISO al irte y RETORNO DE PERMISO al volver."
                    % (h1, h2))
        if p.get("tipo") == "SALIDA_TEMPRANA":
            return "Recursos Humanos aprobó tu salida temprana desde las %s." % h1
        if p.get("tipo") == "INGRESO_TARDE":
            return "Recursos Humanos justificó tu llegada tarde hasta las %s." % h2
        return "Tienes un permiso aprobado de %s (%s a %s)." % (nombre, h1, h2)
    if estado == "SOLICITADO":
        return ("Tu solicitud de %s (%s a %s) está esperando a Recursos Humanos. "
                "Todavía no está aprobada: no te vayas sin respuesta."
                % (nombre, h1, h2))
    if estado == "RECHAZADO":
        return ("Recursos Humanos NO aprobó tu %s de %s a %s.%s"
                % (nombre, h1, h2,
                   (" Motivo: %s" % p["respuesta"]) if p.get("respuesta") else ""))
    return "Tienes un permiso de %s (%s a %s) en estado %s." % (nombre, h1, h2, estado)


def permiso_cubre(permisos, tipo, momento):
    """Primer permiso aprobado del tipo pedido que abarque ese momento."""
    for p in permisos or ():
        if p.get("estado") not in ("APROBADO", "USADO"):
            continue
        if tipo and p.get("tipo") != tipo:
            continue
        desde, hasta = p.get("desde"), p.get("hasta")
        if desde and hasta and desde <= momento <= hasta:
            return p
    return None


def permiso_del_dia(permisos, tipos, fecha):
    """
    Permiso aprobado de ese día, aunque la hora de la marcación caiga fuera de
    su ventana. Hace falta justamente para el caso contrario: el que tenía
    permiso hasta las 10:00 y llegó 10:30 igual tiene permiso hasta las 10:00,
    y solo se le cuentan los 30 minutos de más.
    Si hay varios, se queda con el que más alcanza.
    """
    if isinstance(tipos, str):
        tipos = (tipos,)
    inicio = datetime.combine(fecha, hora_t(0, 0))
    fin = datetime.combine(fecha, hora_t(23, 59, 59))
    mejor = None
    for p in permisos or ():
        if p.get("estado") not in ("APROBADO", "USADO"):
            continue
        if tipos and p.get("tipo") not in tipos:
            continue
        desde, hasta = p.get("desde"), p.get("hasta")
        if not desde or not hasta or hasta < inicio or desde > fin:
            continue
        if mejor is None or hasta > mejor["hasta"]:
            mejor = p
    return mejor


def calcular_jornada(fecha, prog, marcaciones, permisos=None, es_feriado=False, cfg=None):
    """
    Calcula el día a partir de lo que se marcó.

    fecha        : date
    prog         : {laborable, ingreso, salida, refrigerio_inicio, refrigerio_fin}
    marcaciones  : [{tipo, fecha_hora}] sin anuladas, ordenadas por hora
    permisos     : [{tipo, desde, hasta, estado, minutos_compensados, estado_planilla}]
    es_feriado   : si ese día es feriado

    Devuelve el diccionario que se guarda en jornada_dia.
    """
    c = dict(CFG_ASISTENCIA)
    if cfg:
        c.update(cfg)
    permisos = permisos or []
    marcaciones = sorted(marcaciones or [], key=lambda m: m["fecha_hora"])

    def primera(tipo):
        for m in marcaciones:
            if m["tipo"] == tipo:
                return m["fecha_hora"]
        return None

    def ultima(tipo):
        encontrada = None
        for m in marcaciones:
            if m["tipo"] == tipo:
                encontrada = m["fecha_hora"]
        return encontrada

    laborable = bool(prog.get("laborable", True)) and not es_feriado
    h_ing = parse_hora(prog.get("ingreso"))
    h_sal = parse_hora(prog.get("salida"))
    nocturno = bool(h_ing and h_sal and h_sal <= h_ing)

    prog_ing = unir(fecha, h_ing)
    prog_sal = unir(fecha, h_sal, dia_siguiente=nocturno)
    jornada_prog = minutos_entre(prog_ing, prog_sal) if (prog_ing and prog_sal) else int(c["JORNADA_MIN_DEFECTO"])
    refrig_prog = minutos_entre(unir(fecha, parse_hora(prog.get("refrigerio_inicio"))),
                               unir(fecha, parse_hora(prog.get("refrigerio_fin")))) or int(c["REFRIGERIO_MIN"])
    if prog_ing and prog_sal and refrig_prog:
        jornada_prog = max(0, jornada_prog - refrig_prog)

    entrada = primera("ENTRADA")
    salida = ultima("SALIDA")
    sal_ref = primera("SAL_REFRIG")
    ret_ref = primera("RET_REFRIG")
    sal_per = primera("SAL_PERMISO")
    ret_per = primera("RET_PERMISO")

    minutos_refrigerio = minutos_entre(sal_ref, ret_ref) if (sal_ref and ret_ref) else 0
    minutos_permiso = minutos_entre(sal_per, ret_per) if (sal_per and ret_per) else 0

    # --- Exceso de refrigerio (configurable vía TOLERANCIA_REFRIGERIO_MIN) ---
    exceso_refrigerio = 0
    if sal_ref and ret_ref:
        limite_ref = refrig_prog or int(c["REFRIGERIO_MIN"])
        tol_ref = int(c.get("TOLERANCIA_REFRIGERIO_MIN", 10))
        if limite_ref and minutos_refrigerio > limite_ref + tol_ref:
            exceso_refrigerio = minutos_refrigerio - limite_ref

    # --- Tardanza -----------------------------------------------------------
    minutos_tardanza = 0
    if entrada and prog_ing:
        bruta = minutos_entre(prog_ing, entrada)
        if bruta > int(c["TOLERANCIA_INGRESO_MIN"]):
            minutos_tardanza = bruta
            # El permiso autoriza llegar hasta su hora de fin: solo cuenta lo que pasó de ahí.
            p = permiso_del_dia(permisos, ("INGRESO_TARDE", "DIA_COMPLETO"), fecha)
            if p is not None:
                minutos_tardanza = max(0, min(bruta, minutos_entre(p["hasta"], entrada)))
    if exceso_refrigerio > 0:
        minutos_tardanza += exceso_refrigerio

    # --- Salida antes de hora ----------------------------------------------
    minutos_salida_antes = 0
    if salida and prog_sal:
        bruta = minutos_entre(salida, prog_sal)
        if bruta > int(c["TOLERANCIA_SALIDA_MIN"]):
            minutos_salida_antes = bruta
            # El permiso autoriza ausentarse desde su hora de inicio: si se fue
            # antes de esa hora, solo cuentan los minutos que se adelantó.
            p = permiso_del_dia(permisos, ("SALIDA_TEMPRANA", "SALIDA_RETORNO", "DIA_COMPLETO"), fecha)
            if p is not None:
                minutos_salida_antes = max(0, min(bruta, minutos_entre(salida, p["desde"])))

    # --- Sobretiempo --------------------------------------------------------
    minutos_sobretiempo = 0
    if salida and prog_sal:
        extra = minutos_entre(prog_sal, salida)
        if extra >= int(c["SOBRETIEMPO_MINIMO_MIN"]):
            minutos_sobretiempo = extra

    # --- Minutos efectivos --------------------------------------------------
    minutos_trabajados = 0
    if entrada and salida:
        minutos_trabajados = max(0, minutos_entre(entrada, salida) - minutos_refrigerio - minutos_permiso)

    # --- Letra sugerida -----------------------------------------------------
    hay_marcas = bool(marcaciones)
    estado = None
    if not hay_marcas:
        p = permiso_cubre(permisos, "DIA_COMPLETO", unir(fecha, hora_t(12, 0)))
        if p is not None and p.get("estado_planilla"):
            estado = p["estado_planilla"]
        # Sin marcaciones y sin permiso NO se pone F automáticamente:
        # la falta la decide RRHH, el sistema solo la deja pendiente.
    elif es_feriado:
        estado = "FT"
    elif not prog.get("laborable", True):
        estado = "DT"
    elif entrada and salida:
        tope = jornada_prog * int(c["MEDIA_JORNADA_PORCENTAJE"]) / 100.0
        if jornada_prog and minutos_trabajados < tope:
            estado = "MJ"
        elif minutos_tardanza > 0:
            estado = "T"
        else:
            estado = "A"
    else:
        estado = "T" if minutos_tardanza > 0 else "A"

    # --- ¿Hay que revisarlo a mano? ----------------------------------------
    motivos = []
    if laborable and not hay_marcas:
        motivos.append("no marcó nada")
    if hay_marcas and not entrada:
        motivos.append("sin marcación de entrada")
    if entrada and not salida:
        motivos.append("no marcó la salida")
    if sal_ref and not ret_ref:
        motivos.append("no marcó el retorno de refrigerio")
    if sal_per and not ret_per:
        motivos.append("no marcó el retorno del permiso")
    if exceso_refrigerio > 0:
        motivos.append("refrigerio excedido en %s" % texto_minutos(exceso_refrigerio))
    if minutos_sobretiempo:
        motivos.append("sobretiempo de %s por ratificar" % texto_minutos(minutos_sobretiempo))
    if minutos_salida_antes:
        motivos.append("salió %s antes sin permiso" % texto_minutos(minutos_salida_antes))
    if not prog.get("laborable", True) and hay_marcas:
        motivos.append("trabajó en día de descanso")

    return {
        "fecha": fecha,
        "laborable": laborable,
        "hora_prog_ingreso": h_ing,
        "hora_prog_salida": h_sal,
        "hora_entrada": entrada,
        "hora_salida": salida,
        "minutos_trabajados": minutos_trabajados,
        "minutos_refrigerio": minutos_refrigerio,
        "exceso_refrigerio": exceso_refrigerio,
        "minutos_tardanza": minutos_tardanza,
        "minutos_salida_antes": minutos_salida_antes,
        "minutos_sobretiempo": minutos_sobretiempo,
        "jornada_programada": jornada_prog,
        "estado_sugerido": estado,
        "requiere_revision": bool(motivos),
        "motivo_revision": "; ".join(motivos)[:255] or None,
    }


def opciones_salida_temprana(saldo_minutos, minutos_pedidos, cfg=None,
                             debe_minutos=0, deuda_vencida=False):
    """
    El caso que pediste: el trabajador quiere salir antes.
      - le alcanza el saldo        -> se le ofrece compensar
      - le alcanza solo una parte  -> compensa esa parte y el resto va a RRHH
      - no tiene saldo            -> todo va a RRHH

    Y lo que faltaba: si no tiene saldo, Recursos Humanos puede aprobarlo
    A CUENTA. Entonces se va igual pero queda DEBIENDO ese tiempo, y lo
    repone despues con horas extras. Aqui solo se calcula cuanto quedaria
    debiendo y si el tope se lo permite; quien decide es RRHH.

    debe_minutos  : lo que ya debe hoy (positivo), de saldo_detalle()
    deuda_vencida : si ya se le paso el plazo de reponer

    Devuelve {puede_compensar, minutos_compensables, minutos_a_rrhh,
              puede_deber, minutos_a_deber, debe_minutos, mensaje}
    """
    c = dict(CFG_ASISTENCIA)
    if cfg:
        c.update(cfg)
    saldo = max(0, int(saldo_minutos or 0))
    pedidos = max(0, int(minutos_pedidos or 0))
    debe = max(0, int(debe_minutos or 0))
    compensables = min(saldo, pedidos)
    a_rrhh = pedidos - compensables

    # Lo que quedaria debiendo si RRHH se lo aprueba a cuenta.
    tope = int(c["DEUDA_MAXIMA_MIN"])
    permitida = bool(int(c["DEUDA_PERMITIDA"])) and not deuda_vencida
    cabe = (not tope) or (debe + a_rrhh <= tope)
    puede_deber = bool(a_rrhh and permitida and cabe)

    if pedidos == 0:
        mensaje = "No hace falta permiso: tu hora de salida ya pasó."
    elif compensables == 0:
        mensaje = ("No tienes horas acumuladas. Tu solicitud de %s pasa a Recursos Humanos "
                   "para que la autoricen." % texto_minutos(pedidos))
    elif a_rrhh == 0:
        mensaje = ("Tienes %s acumuladas. ¿Quieres compensar %s y salir antes?"
                   % (texto_minutos(saldo), texto_minutos(compensables)))
    else:
        mensaje = ("Tienes %s acumuladas: alcanzan para %s. Los %s que faltan pasan a "
                   "Recursos Humanos para que los autoricen."
                   % (texto_minutos(saldo), texto_minutos(compensables), texto_minutos(a_rrhh)))

    # Lo de la deuda se dice aparte y sin rodeos: es tiempo que va a deber.
    if debe:
        aviso = "Ojo: ya debes %s de permisos anteriores." % texto_minutos(debe)
        if deuda_vencida:
            aviso += " Se te pasó el plazo de reponerlas."
        mensaje = aviso + " " + mensaje
    if puede_deber:
        deuda = ("Si Recursos Humanos te lo aprueba a cuenta, quedas debiendo %s "
                 "y los repones con horas extras." % texto_minutos(a_rrhh))
    elif a_rrhh and not permitida:
        deuda = ("Esto no se puede aprobar a cuenta: %s"
                 % ("ya se te pasó el plazo de reponer lo que debes."
                    if deuda_vencida else
                    "la empresa no aprueba permisos a cuenta de horas que no tienes."))
    elif a_rrhh and not cabe:
        deuda = ("Esto no se puede aprobar a cuenta: pasarías del tope de %s debiendo."
                 % texto_minutos(tope))
    else:
        deuda = None

    return {
        "puede_compensar": compensables > 0,
        "minutos_compensables": compensables,
        "minutos_a_rrhh": a_rrhh,
        "saldo_minutos": saldo,
        "debe_minutos": debe,
        "debe_texto": texto_minutos(debe),
        "puede_deber": puede_deber,
        "minutos_a_deber": a_rrhh if puede_deber else 0,
        "deuda_vencida": bool(deuda_vencida),
        "automatico": bool(compensables and not a_rrhh and int(c["COMPENSACION_AUTOMATICA"])),
        "mensaje": mensaje,
        "mensaje_deuda": deuda,
    }


def revisar_rastro(punto, rastro, cfg=None):
    """
    Compara la marcación con el rastro que la app ya manda cada minuto.
    Si el celular estuvo lejos poco antes o poco después, la marcación no calza.

    punto  : {fecha_hora, lat, lon}
    rastro : [{fecha_hora, lat, lon}] alrededor de esa hora
    Devuelve [] o ['trayectoria_incoherente'] / ['sin_rastro'].
    """
    c = dict(CFG_ASISTENCIA)
    if cfg:
        c.update(cfg)
    if punto.get("lat") is None or punto.get("lon") is None:
        return []
    if not rastro:
        return ["sin_rastro"]
    tope = float(c["VELOCIDAD_IMPOSIBLE_KMH"])
    for r in rastro:
        minutos = abs(minutos_entre(r["fecha_hora"], punto["fecha_hora"]))
        if minutos == 0:
            minutos = 1
        metros = distancia_m(punto["lat"], punto["lon"], r["lat"], r["lon"])
        kmh = (metros / 1000.0) / (minutos / 60.0)
        if kmh > tope:
            return ["trayectoria_incoherente"]
    return []


def geocerca_mas_cercana(lat, lon, cercas, area=None):
    """
    cercas: [{id, nombre, lat, lon, radio_m, areas, localidad, pasajes, viaticos}]
    Devuelve (cerca, distancia_m, dentro) con la más cercana que le corresponda.
    """
    if lat is None or lon is None or not cercas:
        return None, None, None
    mejor, mejor_d = None, None
    for g in cercas:
        permitidas = (g.get("areas") or "").strip()
        if permitidas and area:
            lista = [a.strip().upper() for a in permitidas.split(",") if a.strip()]
            if lista and str(area).upper() not in lista:
                continue
        d = distancia_m(lat, lon, g["lat"], g["lon"])
        if mejor_d is None or d < mejor_d:
            mejor, mejor_d = g, d
    if mejor is None:
        return None, None, None
    return mejor, int(round(mejor_d)), mejor_d <= float(mejor.get("radio_m") or 150)


def mensaje_canonico(id_usuario, tipo, t_ms, lat, lon, device_id):
    """
    El texto exacto que el celular firma con su llave biométrica y que el
    servidor vuelve a armar para verificar. Si cambia una coma, no coincide:
    la app Android tiene que armarlo igualito.
    """
    def coord(v):
        return "%.6f" % float(v) if v is not None else ""
    return "|".join([
        str(int(id_usuario)),
        str(tipo),
        str(int(t_ms)),
        coord(lat),
        coord(lon),
        str(device_id or ""),
    ])


def verificar_firma(mensaje, firma_b64, llave_publica_b64):
    """
    Comprueba que la marcación la firmó la llave del celular. Esa llave se crea
    con setUserAuthenticationRequired(true), así que una firma válida demuestra
    que hubo una huella correcta en ESE teléfono.
    Devuelve True, False, o None si no se puede verificar (falta la librería).
    """
    if not firma_b64 or not llave_publica_b64:
        return False
    try:
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.asymmetric import ec, padding, utils  # noqa: F401
        from cryptography.hazmat.primitives.serialization import load_der_public_key
    except ImportError:
        log.warning("Asistencia: falta la librería 'cryptography'; no se puede verificar la firma")
        return None
    try:
        llave = load_der_public_key(base64.b64decode(llave_publica_b64))
        firma = base64.b64decode(firma_b64)
        datos = mensaje.encode("utf-8")
        from cryptography.hazmat.primitives.asymmetric.ec import ECDSA, EllipticCurvePublicKey
        from cryptography.hazmat.primitives.asymmetric.rsa import RSAPublicKey
        if isinstance(llave, EllipticCurvePublicKey):
            llave.verify(firma, datos, ECDSA(hashes.SHA256()))
        elif isinstance(llave, RSAPublicKey):
            from cryptography.hazmat.primitives.asymmetric import padding as pad
            llave.verify(firma, datos, pad.PKCS1v15(), hashes.SHA256())
        else:
            return False
        return True
    except Exception:
        return False


def puede_supervisar(usuario, cfg=None):
    """usuario: objeto Usuario (user, rol, tipousu) o None."""
    c = dict(CFG_ASISTENCIA)
    if cfg:
        c.update(cfg)
    if usuario is None:
        return False
    if str(getattr(usuario, "tipousu", "") or "").strip().lower() == "operario":
        return False
    nombre = str(getattr(usuario, "user", "") or "").strip().lower()
    if nombre in {u.lower() for u in c["USUARIOS_EXTRA"]}:
        return True
    if nombre == "admin" or any(nombre.startswith(p) for p in c["USUARIOS_PREFIJOS"]):
        return True
    rol = str(getattr(usuario, "rol", "") or "").upper()
    return any(r in rol for r in c["ROLES"])


# =============================================================================
#  REGISTRO EN LA APP FLASK
# =============================================================================
def registrar_asistencia(app, db, Usuario, Empleado, es_feriado=None, cfg=None,
                         areas=None, bloqueo_periodo=None,
                         validador_permiso=None, validador_area=None,
                         evidencia_sobretiempo=None):
    """
    es_feriado: función fecha -> bool. En este sistema ya existe es_feriado_peru;
                pásala al registrar para que FT y DT salgan bien.
    """
    from itsdangerous import URLSafeTimedSerializer, BadSignature
    from sqlalchemy import or_, text
    try:
        from flask_bcrypt import check_password_hash
    except ImportError:                                     # pragma: no cover
        from werkzeug.security import check_password_hash

    conf = dict(CFG_ASISTENCIA)
    if cfg:
        conf.update(cfg)
    firmador = URLSafeTimedSerializer(app.secret_key, salt="techdito-asistencia")
    feriado_de = es_feriado or (lambda f: False)

    CARPETA_SELFIES = os.path.abspath(os.path.join(app.root_path, "..", "uploads", "asistencia"))
    CARPETA_SELFIES_LEGACY = os.path.abspath(os.path.join(app.root_path, "static", "uploads", "asistencia"))

    # ------------------------------------------------------------------ tablas
    class Marcacion(db.Model):
        __tablename__ = "marcacion"
        __table_args__ = (
            db.UniqueConstraint("id_empleado", "tipo", "fecha_hora", name="uq_marc_emp_tipo_hora"),
            db.Index("ix_marc_emp_fecha", "id_empleado", "fecha"),
            db.Index("ix_marc_fecha", "fecha"),
        )
        id = db.Column(db.BigInteger().with_variant(db.Integer, "sqlite"), primary_key=True, autoincrement=True)
        id_empleado = db.Column(db.Integer, nullable=False)
        id_usuario = db.Column(db.Integer, nullable=True)
        area = db.Column(db.String(50), nullable=True)
        fecha = db.Column(db.Date, nullable=False)
        tipo = db.Column(db.String(20), nullable=False)
        fecha_hora = db.Column(db.DateTime, nullable=False)
        fecha_hora_dispositivo = db.Column(db.DateTime, nullable=True)
        recibido = db.Column(db.DateTime, nullable=True)
        diferida = db.Column(db.Boolean, nullable=False, default=False)
        metodo = db.Column(db.String(20), nullable=False)
        lat = db.Column(db.Float(53), nullable=True)
        lon = db.Column(db.Float(53), nullable=True)
        precision_m = db.Column(db.Float, nullable=True)
        id_geocerca = db.Column(db.Integer, nullable=True)
        distancia_m = db.Column(db.Integer, nullable=True)
        dentro_zona = db.Column(db.Boolean, nullable=True)
        device_id = db.Column(db.String(120), nullable=True)
        firma_ok = db.Column(db.Boolean, nullable=True)
        selfie = db.Column(db.String(255), nullable=True)
        banderas = db.Column(db.String(500), nullable=True)
        nota = db.Column(db.String(255), nullable=True)
        registrado_por = db.Column(db.Integer, nullable=True)
        anulada = db.Column(db.Boolean, nullable=False, default=False)
        anulada_por = db.Column(db.Integer, nullable=True)
        anulada_el = db.Column(db.DateTime, nullable=True)
        anulada_motivo = db.Column(db.String(255), nullable=True)

    class JornadaDia(db.Model):
        __tablename__ = "jornada_dia"
        __table_args__ = (
            db.UniqueConstraint("id_empleado", "fecha", name="uq_jornada_emp_fecha"),
            db.Index("ix_jornada_fecha", "fecha"),
        )
        id = db.Column(db.BigInteger().with_variant(db.Integer, "sqlite"), primary_key=True, autoincrement=True)
        id_empleado = db.Column(db.Integer, nullable=False)
        fecha = db.Column(db.Date, nullable=False)
        area = db.Column(db.String(50), nullable=True)
        laborable = db.Column(db.Boolean, nullable=False, default=True)
        hora_prog_ingreso = db.Column(db.Time, nullable=True)
        hora_prog_salida = db.Column(db.Time, nullable=True)
        hora_entrada = db.Column(db.DateTime, nullable=True)
        hora_salida = db.Column(db.DateTime, nullable=True)
        minutos_trabajados = db.Column(db.Integer, nullable=False, default=0)
        minutos_refrigerio = db.Column(db.Integer, nullable=False, default=0)
        minutos_tardanza = db.Column(db.Integer, nullable=False, default=0)
        minutos_salida_antes = db.Column(db.Integer, nullable=False, default=0)
        minutos_sobretiempo = db.Column(db.Integer, nullable=False, default=0)
        estado_sugerido = db.Column(db.String(5), nullable=True)
        estado_final = db.Column(db.String(5), nullable=True)
        requiere_revision = db.Column(db.Boolean, nullable=False, default=False)
        motivo_revision = db.Column(db.String(255), nullable=True)
        calculado_el = db.Column(db.DateTime, nullable=True)
        confirmado_por = db.Column(db.Integer, nullable=True)
        confirmado_el = db.Column(db.DateTime, nullable=True)

    class Permiso(db.Model):
        __tablename__ = "permiso"
        __table_args__ = (db.Index("ix_permiso_emp_fecha", "id_empleado", "desde"),)
        id = db.Column(db.BigInteger().with_variant(db.Integer, "sqlite"), primary_key=True, autoincrement=True)
        id_empleado = db.Column(db.Integer, nullable=False)
        tipo = db.Column(db.String(24), nullable=False)
        desde = db.Column(db.DateTime, nullable=False)
        hasta = db.Column(db.DateTime, nullable=False)
        con_goce = db.Column(db.Boolean, nullable=False, default=True)
        minutos_compensados = db.Column(db.Integer, nullable=False, default=0)
        estado_planilla = db.Column(db.String(5), nullable=True)
        motivo = db.Column(db.String(255), nullable=True)
        documento = db.Column(db.String(255), nullable=True)
        estado = db.Column(db.String(12), nullable=False, default="SOLICITADO")
        origen = db.Column(db.String(10), nullable=False, default="APP")
        solicitado_por = db.Column(db.Integer, nullable=True)
        solicitado_el = db.Column(db.DateTime, nullable=True)
        resuelto_por = db.Column(db.Integer, nullable=True)
        resuelto_el = db.Column(db.DateTime, nullable=True)
        respuesta = db.Column(db.String(255), nullable=True)

    class BancoHoras(db.Model):
        __tablename__ = "banco_horas"
        __table_args__ = (db.Index("ix_banco_emp", "id_empleado", "estado"),)
        id = db.Column(db.BigInteger().with_variant(db.Integer, "sqlite"), primary_key=True, autoincrement=True)
        id_empleado = db.Column(db.Integer, nullable=False)
        fecha = db.Column(db.Date, nullable=False)
        minutos = db.Column(db.Integer, nullable=False)
        tipo = db.Column(db.String(16), nullable=False)
        estado = db.Column(db.String(12), nullable=False, default="PENDIENTE")
        vence = db.Column(db.Date, nullable=True)
        id_marcacion = db.Column(db.BigInteger().with_variant(db.Integer, "sqlite"), nullable=True)
        id_permiso = db.Column(db.BigInteger().with_variant(db.Integer, "sqlite"), nullable=True)
        nota = db.Column(db.String(255), nullable=True)
        registrado_por = db.Column(db.Integer, nullable=True)
        registrado_el = db.Column(db.DateTime, nullable=True)
        ratificado_por = db.Column(db.Integer, nullable=True)
        ratificado_el = db.Column(db.DateTime, nullable=True)

    class Horario(db.Model):
        __tablename__ = "horario"
        id = db.Column(db.Integer, primary_key=True, autoincrement=True)
        id_empleado = db.Column(db.Integer, nullable=True)
        nombre = db.Column(db.String(80), nullable=True)
        desde = db.Column(db.Date, nullable=False)
        hasta = db.Column(db.Date, nullable=True)
        activo = db.Column(db.Boolean, nullable=False, default=True)

    class HorarioDetalle(db.Model):
        __tablename__ = "horario_detalle"
        __table_args__ = (db.UniqueConstraint("id_horario", "dia_semana", name="uq_hordet"),)
        id = db.Column(db.Integer, primary_key=True, autoincrement=True)
        id_horario = db.Column(db.Integer, nullable=False)
        dia_semana = db.Column(db.SmallInteger, nullable=False)
        laborable = db.Column(db.Boolean, nullable=False, default=True)
        hora_ingreso = db.Column(db.Time, nullable=True)
        hora_salida = db.Column(db.Time, nullable=True)
        refrigerio_inicio = db.Column(db.Time, nullable=True)
        refrigerio_fin = db.Column(db.Time, nullable=True)

    class Geocerca(db.Model):
        __tablename__ = "geocerca"
        id = db.Column(db.Integer, primary_key=True, autoincrement=True)
        nombre = db.Column(db.String(80), nullable=False)
        tipo = db.Column(db.String(16), nullable=False, default="OFICINA")
        lat = db.Column(db.Float(53), nullable=False)
        lon = db.Column(db.Float(53), nullable=False)
        radio_m = db.Column(db.Integer, nullable=False, default=150)
        localidad = db.Column(db.String(80), nullable=True)
        pasajes = db.Column(db.Numeric(8, 2), nullable=True)
        viaticos = db.Column(db.Numeric(8, 2), nullable=True)
        areas = db.Column(db.String(255), nullable=True)
        activo = db.Column(db.Boolean, nullable=False, default=True)

    class AsistenciaConfig(db.Model):
        __tablename__ = "asistencia_config"
        clave = db.Column(db.String(50), primary_key=True)
        valor = db.Column(db.String(255), nullable=False)
        descripcion = db.Column(db.String(255), nullable=True)
        actualizado_por = db.Column(db.String(100), nullable=True)
        actualizado_en = db.Column(db.DateTime, nullable=True)

    class LlaveBiometrica(db.Model):
        __tablename__ = "llave_biometrica"
        id_usuario = db.Column(db.Integer, primary_key=True, autoincrement=False)
        device_id = db.Column(db.String(120), nullable=False)
        llave_publica = db.Column(db.Text, nullable=False)
        algoritmo = db.Column(db.String(30), nullable=False, default="SHA256withECDSA")
        registrada_el = db.Column(db.DateTime, nullable=True)
        ultimo_uso = db.Column(db.DateTime, nullable=True)
        reemplazos = db.Column(db.Integer, nullable=False, default=0)

    TABLAS = (Marcacion, JornadaDia, Permiso, BancoHoras, Horario, HorarioDetalle,
              Geocerca, AsistenciaConfig, LlaveBiometrica)

    estado_tablas = {"ok": False}
    cache_cfg = {"en": 0.0, "datos": {}}

    def asegurar_tablas():
        if estado_tablas["ok"]:
            return True
        try:
            for t in TABLAS:
                t.__table__.create(bind=db.engine, checkfirst=True)
            estado_tablas["ok"] = True
        except Exception:
            log.exception("Asistencia: no se pudieron crear/verificar las tablas")
        return estado_tablas["ok"]

    def reglas():
        """conf + lo que RRHH haya puesto en asistencia_config (se relee cada 60 s)."""
        if time.time() - cache_cfg["en"] < 60 and cache_cfg["datos"]:
            return cache_cfg["datos"]
        datos = dict(conf)
        try:
            for fila in AsistenciaConfig.query.all():
                v = str(fila.valor).strip()
                try:
                    datos[fila.clave] = int(v)
                except ValueError:
                    try:
                        datos[fila.clave] = float(v)
                    except ValueError:
                        datos[fila.clave] = v
        except Exception:
            db.session.rollback()
        cache_cfg["datos"] = datos
        cache_cfg["en"] = time.time()
        return datos

    def olvidar_reglas():
        """Obliga a releer la configuracion en la proxima consulta.

        Se llama despues de cambiar una regla: sin esto, quien la cambio
        sigue viendo la anterior hasta un minuto y cree que no guardo.
        """
        cache_cfg["en"] = 0.0
        cache_cfg["datos"] = {}

    # ------------------------------------------------------------- utilidades
    def usuario_movil():
        cab = request.headers.get("Authorization") or ""
        token = cab[7:].strip() if cab[:7].lower() == "bearer " else ""
        if not token:
            return None
        try:
            datos = firmador.loads(token, max_age=int(reglas()["TOKEN_DIAS"]) * 86400)
        except BadSignature:
            return None
        try:
            u = Usuario.query.get(int(datos.get("u")))
        except Exception:
            db.session.rollback()
            return None
        if u is None or datos.get("h") != huella_clave(u):
            return None
        return u

    def huella_clave(u):
        """Si el usuario cambia su contraseña, los pases viejos dejan de servir."""
        return hashlib.sha1(str(getattr(u, "contraseña", "") or "").encode("utf-8")).hexdigest()[:12]

    def usuario_web():
        uid = session.get("user_id")
        if not uid:
            return None
        try:
            return Usuario.query.get(uid)
        except Exception:
            db.session.rollback()
            return None

    def empleado_de(u):
        emp = getattr(u, "empleado", None)
        if emp is not None:
            return emp
        if getattr(u, "id_empleado", None):
            try:
                return Empleado.query.get(u.id_empleado)
            except Exception:
                db.session.rollback()
        return None

    def esta_cesado(emp, fecha):
        if emp is None:
            return True
        if str(emp.estado or "").strip().upper() in ESTADOS_CESE:
            return True
        if emp.fecha_cese and fecha > emp.fecha_cese:
            return True
        return False

    def programacion(emp, fecha):
        """
        Horario del empleado para ese día. Primero busca en la tabla horario
        (soporta turnos y vigencias); si no hay nada, usa las columnas de siempre
        de la tabla empleado, que es lo que hoy ya está cargado.
        """
        dia = fecha.weekday()                      # 0 = lunes ... 6 = domingo
        try:
            vigente = (Horario.activo.is_(True),
                       Horario.desde <= fecha,
                       or_(Horario.hasta.is_(None), Horario.hasta >= fecha))
            # 1) el horario propio del empleado, si lo tiene
            cab = (Horario.query
                   .filter(Horario.id_empleado == emp.id_empleado, *vigente)
                   .order_by(Horario.desde.desc()).first())
            # 2) si no, el horario GENERAL (id_empleado NULL): el de la
            #    oficina, que vale para todos los que no tengan uno propio.
            #    Asi el horario se carga UNA vez y no empleado por empleado.
            if cab is None:
                cab = (Horario.query
                       .filter(Horario.id_empleado.is_(None), *vigente)
                       .order_by(Horario.desde.desc()).first())
            if cab is not None:
                det = HorarioDetalle.query.filter_by(id_horario=cab.id, dia_semana=dia).first()
                if det is not None:
                    return {"laborable": bool(det.laborable), "ingreso": det.hora_ingreso,
                            "salida": det.hora_salida, "refrigerio_inicio": det.refrigerio_inicio,
                            "refrigerio_fin": det.refrigerio_fin,
                            "origen": ("horario" if cab.id_empleado else "horario_general")}
        except Exception:
            db.session.rollback()
        return {
            "laborable": dia != 6,                 # por defecto no se trabaja domingo
            "ingreso": parse_hora(emp.hora_ingreso),
            "salida": parse_hora(emp.hora_salida),
            "refrigerio_inicio": parse_hora(emp.refrigerio_inicio),
            "refrigerio_fin": parse_hora(emp.refrigerio_fin),
            "origen": "empleado",
        }

    def marcaciones_de(id_empleado, fecha):
        try:
            filas = (Marcacion.query
                     .filter(Marcacion.id_empleado == id_empleado,
                             Marcacion.fecha == fecha,
                             Marcacion.anulada.is_(False))
                     .order_by(Marcacion.fecha_hora.asc()).all())
        except Exception:
            db.session.rollback()
            return []
        return filas

    def hhmm(v):
        """Una hora como texto 'HH:MM'. Viene como time (tabla horario) o como
        texto (columnas de empleado), y el JSON no sabe mandar un time."""
        h = parse_hora(v)
        return h.strftime("%H:%M") if h else None

    def permisos_a_dict(lista):
        """Las fechas del permiso como texto, para que la app no tenga que adivinarlas."""
        salida = []
        for p in (lista or ()):
            salida.append({
                "tipo": p.get("tipo"), "estado": p.get("estado"),
                "desde": p["desde"].strftime("%Y-%m-%d %H:%M") if p.get("desde") else None,
                "hasta": p["hasta"].strftime("%Y-%m-%d %H:%M") if p.get("hasta") else None,
                "minutos_compensados": p.get("minutos_compensados"),
                "estado_planilla": p.get("estado_planilla"),
            })
        return salida

    def permisos_de(id_empleado, fecha):
        inicio = datetime.combine(fecha, hora_t(0, 0))
        fin = datetime.combine(fecha, hora_t(23, 59, 59))
        try:
            filas = (Permiso.query
                     .filter(Permiso.id_empleado == id_empleado,
                             Permiso.estado.in_(("APROBADO", "USADO")),
                             Permiso.hasta >= inicio, Permiso.desde <= fin).all())
        except Exception:
            db.session.rollback()
            return []
        return [{"tipo": p.tipo, "desde": p.desde, "hasta": p.hasta, "estado": p.estado,
                 "minutos_compensados": p.minutos_compensados,
                 "estado_planilla": p.estado_planilla} for p in filas]

    def permisos_para_ver(id_empleado, fecha):
        """
        Los permisos de hoy en CUALQUIER estado, para que el trabajador vea
        la respuesta. permisos_de() solo trae los aprobados, porque sirve
        para calcular; esto sirve para informar, que no es lo mismo: lo
        que más necesita leer es justamente el que todavía no le aprueban.
        """
        inicio = datetime.combine(fecha, hora_t(0, 0))
        fin = datetime.combine(fecha, hora_t(23, 59, 59))
        try:
            filas = (Permiso.query
                     .filter(Permiso.id_empleado == id_empleado,
                             Permiso.hasta >= inicio, Permiso.desde <= fin)
                     .order_by(Permiso.id.desc()).all())
        except Exception:
            db.session.rollback()
            return []
        salida = []
        for p in filas:
            d = {"id": int(p.id), "tipo": p.tipo, "estado": p.estado,
                 "desde": p.desde, "hasta": p.hasta,
                 "minutos_compensados": int(p.minutos_compensados or 0),
                 "respuesta": p.respuesta, "origen": p.origen}
            d["aviso"] = aviso_permiso(d)
            d["desde_hhmm"] = p.desde.strftime("%H:%M") if p.desde else None
            d["hasta_hhmm"] = p.hasta.strftime("%H:%M") if p.hasta else None
            salida.append(d)
        return salida

    def saldo_minutos(id_empleado, hoy=None):
        """Suma del banco de horas: solo lo ratificado y no vencido."""
        hoy = hoy or ahora_lima().date()
        try:
            filas = (BancoHoras.query
                     .filter(BancoHoras.id_empleado == id_empleado,
                             BancoHoras.estado == "RATIFICADO").all())
        except Exception:
            db.session.rollback()
            return 0
        total = 0
        for f in filas:
            if f.minutos > 0 and f.vence and f.vence < hoy:
                continue                            # ganado y vencido: ya no suma
            total += int(f.minutos or 0)
        return total


    def deuda_activa_de(id_empleado, hoy=None):
        """
        Reconstruye la deuda VIGENTE del empleado recorriendo su banco ratificado
        en orden cronológico. Cada vez que el saldo acumulado vuelve a >= 0, las
        deudas previas quedaron saldadas y el reloj del plazo se reinicia.
        Devuelve (saldo_neto, fecha_primera_deuda_activa, filas_deuda_activas).
        """
        hoy = hoy or ahora_lima().date()
        try:
            filas = (BancoHoras.query
                     .filter(BancoHoras.id_empleado == id_empleado,
                             BancoHoras.estado == "RATIFICADO")
                     .order_by(BancoHoras.fecha.asc(), BancoHoras.id.asc()).all())
        except Exception:
            db.session.rollback()
            return 0, None, []
        acum = 0
        deudas_activas = []
        for f in filas:
            m = int(f.minutos or 0)
            if m > 0 and f.vence and f.vence < hoy:
                continue                            # ganado y vencido: ya no suma
            acum += m
            if acum >= 0:
                deudas_activas = []
            elif f.tipo == "DEUDA":
                deudas_activas.append(f)
        if acum >= 0:
            return acum, None, []
        primera_fecha = deudas_activas[0].fecha if deudas_activas else None
        return acum, primera_fecha, deudas_activas

    def saldo_detalle(id_empleado, hoy=None):
        """
        El saldo partido en dos, porque "saldo: -40 min" no le dice nada a
        nadie parado frente al celular.

          tiene_minutos : lo que tiene a favor
          debe_minutos  : lo que se llevo por adelantado y todavia no repone
          vence_el      : hasta cuando tiene para reponerlo

        Solo uno de los dos es distinto de cero: el saldo es una suma con
        signo, asi que o esta en verde o esta en rojo. Las horas extras que
        haga despues suben ese mismo numero: por eso reponer la deuda
        trabajando no necesita ningun mecanismo aparte, es la misma cuenta.
        """
        hoy = hoy or ahora_lima().date()
        neto, primera_fecha, _activas = deuda_activa_de(id_empleado, hoy)
        debe = max(0, -neto)
        d = {
            "saldo_minutos": neto,
            "tiene_minutos": max(0, neto),
            "tiene_texto": texto_minutos(max(0, neto)),
            "debe_minutos": debe,
            "debe_texto": texto_minutos(debe),
            "vence_el": None,
            "dias_para_reponer": None,
            "vencida": False,
        }
        if not debe:
            return d
        # El plazo se cuenta desde la PRIMERA deuda del ciclo actual sin reponer
        # (desde el último cruce en que el saldo fue >= 0).
        plazo = int(reglas().get("DEUDA_PLAZO_DIAS") or 0)
        if primera_fecha is not None and plazo:
            tope = primera_fecha + timedelta(days=plazo)
            d["vence_el"] = tope.strftime("%Y-%m-%d")
            d["dias_para_reponer"] = (tope - hoy).days
            d["vencida"] = tope < hoy
        return d

    def deuda_de_permiso(id_permiso):
        """Cuanto de ESE permiso quedo a deber. 0 si no se aprobo a cuenta."""
        try:
            filas = BancoHoras.query.filter_by(id_permiso=id_permiso, tipo="DEUDA").all()
        except Exception:
            db.session.rollback()
            return 0
        return sum(-int(f.minutos or 0) for f in filas)

    def borrar_deuda_de_permiso(id_permiso):
        """
        Quita la deuda de un permiso para volver a anotarla. Hace falta
        porque RRHH puede cambiar de opinion sobre un permiso ya resuelto, y
        si no, cada vez que lo vuelve a guardar le cobraria otra vez.
        """
        try:
            n = BancoHoras.query.filter_by(id_permiso=id_permiso, tipo="DEUDA").delete()
        except Exception:
            db.session.rollback()
            return 0
        return int(n or 0)

    def anotar_deuda(id_empleado, minutos, permiso, quien, fecha=None, nota=None):
        """
        Lo que se llevo sin tenerlo queda anotado: una fila NEGATIVA de tipo
        DEUDA. No hay contabilidad nueva, es el mismo banco de horas.

        Entra RATIFICADA de una vez, a diferencia del sobretiempo: el
        sobretiempo espera el visto bueno del supervisor porque es un
        beneficio; la deuda no espera nada, porque el tiempo ya se lo llevo.

        Y no vence NUNCA (vence=None). Lo ganado caduca a los 90 dias; lo
        debido no, porque si venciera bastaria con esperar.
        """
        minutos = max(0, int(minutos or 0))
        if not minutos:
            return None
        ahora = ahora_lima()
        fila = BancoHoras(
            id_empleado=id_empleado,
            fecha=(fecha or (permiso.desde.date() if permiso is not None else ahora.date())),
            minutos=-minutos, tipo="DEUDA", estado="RATIFICADO", vence=None,
            id_permiso=(permiso.id if permiso is not None else None),
            registrado_por=quien, registrado_el=ahora,
            ratificado_por=quien, ratificado_el=ahora,
            nota=(nota or "Se fue a cuenta de horas que todavia no tenia"))
        db.session.add(fila)
        return fila

    def puede_deber(id_empleado, minutos, c=None, hoy=None):
        """
        Si se le puede aprobar este permiso a cuenta. Devuelve (True, None)
        o (False, motivo en palabras).

        El tope existe para que esto no se vuelva un sueldo adelantado en
        horas: sin tope, alguien puede deber una semana entera y nadie se
        entera hasta el cierre.
        """
        c = c or reglas()
        minutos = max(0, int(minutos or 0))
        if not int(c.get("DEUDA_PERMITIDA", 1)):
            return False, ("Esta empresa no aprueba permisos a cuenta de horas que "
                           "todavia no tienes.")
        det = saldo_detalle(id_empleado, hoy)
        if det["vencida"]:
            return False, ("Debes %s desde hace mas de %s dias. Repon eso antes de pedir mas."
                           % (det["debe_texto"], int(c.get("DEUDA_PLAZO_DIAS") or 0)))
        tope = int(c.get("DEUDA_MAXIMA_MIN") or 0)
        if tope and det["debe_minutos"] + minutos > tope:
            return False, ("Con esto pasarias de %s debiendo, que es el tope. Ahora debes %s."
                           % (texto_minutos(tope), det["debe_texto"]))
        return True, None

    def cercas_activas():
        try:
            filas = Geocerca.query.filter(Geocerca.activo.is_(True)).all()
        except Exception:
            db.session.rollback()
            return []
        return [{"id": g.id, "nombre": g.nombre, "tipo": g.tipo, "lat": g.lat, "lon": g.lon,
                 "radio_m": g.radio_m, "areas": g.areas, "localidad": g.localidad,
                 "pasajes": float(g.pasajes) if g.pasajes is not None else None,
                 "viaticos": float(g.viaticos) if g.viaticos is not None else None} for g in filas]

    def rastro_cerca(id_usuario, momento, minutos):
        """Puntos de ubicacion_operario alrededor de esa hora (los que ya manda la app)."""
        desde = momento - timedelta(minutes=minutos)
        hasta = momento + timedelta(minutes=minutos)
        try:
            filas = db.session.execute(text(
                "SELECT fecha_hora, lat, lon FROM ubicacion_operario "
                "WHERE id_usuario = :u AND fecha_hora BETWEEN :d AND :h "
                "ORDER BY fecha_hora"), {"u": id_usuario, "d": desde, "h": hasta}).all()
        except Exception:
            db.session.rollback()
            return []
        return [{"fecha_hora": f[0], "lat": float(f[1]), "lon": float(f[2])} for f in filas]

    def asegurar_vinculo():
        """
        La tabla vinculo_dispositivo la crea monitoreo.py. Si ese módulo no corrió
        todavía, la creamos aquí: sin ella no hay cómo saber de qué celular viene
        la marcación, y ese es el cimiento de todo lo demás.
        Se usa una MetaData aparte para no chocar con el modelo de monitoreo.py.
        """
        try:
            from sqlalchemy import (Column, DateTime, Integer, MetaData, String,
                                    Table, inspect)
            if inspect(db.engine).has_table("vinculo_dispositivo"):
                return True
            propia = MetaData()
            Table("vinculo_dispositivo", propia,
                  Column("id_usuario", Integer, primary_key=True, autoincrement=False),
                  Column("device_id", String(120), nullable=False),
                  Column("modelo", String(80)),
                  Column("vinculado_el", DateTime),
                  Column("ultimo_acceso", DateTime))
            propia.create_all(bind=db.engine, checkfirst=True)
            return True
        except Exception:
            log.exception("Asistencia: no se pudo verificar vinculo_dispositivo")
            return False

    def revisar_vinculo(id_usuario, device_id, modelo=None):
        """
        Un celular por cuenta. El primer equipo donde se usa queda vinculado.
        Devuelve 'nuevo', 'ok' o 'otro' (y en 'otro' el modelo registrado).

        Ojo: si no hay vínculo, se crea. Antes esto se saltaba la revisión y
        entonces cualquiera con la contraseña podía marcar desde otro teléfono,
        que es justo lo que este módulo tiene que impedir.
        """
        device_id = str(device_id or "").strip()
        if not device_id:
            return "falta", None
        asegurar_vinculo()
        try:
            fila = db.session.execute(text(
                "SELECT device_id, modelo FROM vinculo_dispositivo WHERE id_usuario = :u"),
                {"u": id_usuario}).first()
            ahora = ahora_lima()
            if fila is None:
                db.session.execute(text(
                    "INSERT INTO vinculo_dispositivo (id_usuario, device_id, modelo, "
                    "vinculado_el, ultimo_acceso) VALUES (:u, :d, :m, :v, :v)"),
                    {"u": id_usuario, "d": device_id, "m": (str(modelo)[:80] if modelo else None),
                     "v": ahora})
                db.session.commit()
                log.info("[ASISTENCIA] cuenta %s vinculada al celular %s", id_usuario, modelo or device_id)
                return "nuevo", None
            if fila[0] != device_id:
                return "otro", fila[1]
            db.session.execute(text(
                "UPDATE vinculo_dispositivo SET ultimo_acceso = :a WHERE id_usuario = :u"),
                {"a": ahora, "u": id_usuario})
            db.session.commit()
            return "ok", fila[1]
        except Exception:
            db.session.rollback()
            log.error("Asistencia: error revisando el vínculo:\n%s", traceback.format_exc())
            # Ante una falla del servidor no se inventa un vínculo: se avisa.
            return "error", None

    def tiene_monitoreo(id_usuario):
        """¿Este usuario manda ubicación desde la app? Si no, no se le exige rastro."""
        try:
            fila = db.session.execute(text(
                "SELECT 1 FROM estado_dispositivo WHERE id_usuario = :u"),
                {"u": id_usuario}).first()
        except Exception:
            db.session.rollback()
            return False
        return fila is not None

    def celular_en_alerta(id_usuario):
        try:
            fila = db.session.execute(text(
                "SELECT alerta FROM estado_dispositivo WHERE id_usuario = :u"),
                {"u": id_usuario}).first()
        except Exception:
            db.session.rollback()
            return False
        return bool(fila[0]) if fila else False

    def guardar_selfie(id_empleado, fecha, tipo, selfie_b64):
        """Guarda la foto de evidencia fuera de /static/ validando cabecera JPEG."""
        if not selfie_b64 or not isinstance(selfie_b64, str):
            return None
        try:
            datos = selfie_b64.split(",", 1)[-1].strip()
            # Límite previo a decodificar (~3 MB binarios ≈ 4.2 MB base64)
            if not datos or len(datos) > 4_400_000:
                log.warning("Asistencia: selfie demasiado grande (base64) de empleado %s", id_empleado)
                return None
            crudo = base64.b64decode(datos, validate=True)
            if len(crudo) < 4 or len(crudo) > 3 * 1024 * 1024:
                log.warning("Asistencia: selfie tamaño inválido (%s B) de empleado %s", len(crudo), id_empleado)
                return None
            # Validación estricta de magic bytes JPEG (SOI + marcador 0xFF)
            if crudo[:3] != b"\xff\xd8\xff":
                log.warning("Asistencia: selfie rechazada (no es JPEG válido) de empleado %s", id_empleado)
                return None
            carpeta = os.path.join(CARPETA_SELFIES, "%04d" % fecha.year, "%02d" % fecha.month)
            os.makedirs(carpeta, exist_ok=True)
            nombre = "%s_%s_%s.jpg" % (id_empleado, fecha.strftime("%Y%m%d"),
                                       (tipo + "_" + str(int(time.time()))).lower())
            with open(os.path.join(carpeta, nombre), "wb") as f:
                f.write(crudo)
            return "uploads/asistencia/%04d/%02d/%s" % (fecha.year, fecha.month, nombre)
        except Exception:
            log.warning("Asistencia: selfie inválida o no se pudo guardar para empleado %s", id_empleado)
            return None

    def recalcular_dia(emp, fecha, c=None):
        """Recalcula jornada_dia desde las marcaciones. Devuelve el objeto JornadaDia."""
        c = c or reglas()
        prog = programacion(emp, fecha)
        marcas = [{"tipo": m.tipo, "fecha_hora": m.fecha_hora} for m in marcaciones_de(emp.id_empleado, fecha)]
        calc = calcular_jornada(fecha, prog, marcas, permisos_de(emp.id_empleado, fecha),
                                es_feriado=bool(feriado_de(fecha)), cfg=c)
        fila = JornadaDia.query.filter_by(id_empleado=emp.id_empleado, fecha=fecha).first()
        if fila is None:
            fila = JornadaDia(id_empleado=emp.id_empleado, fecha=fecha)
            db.session.add(fila)
        fila.area = emp.area
        fila.laborable = calc["laborable"]
        fila.hora_prog_ingreso = calc["hora_prog_ingreso"]
        fila.hora_prog_salida = calc["hora_prog_salida"]
        fila.hora_entrada = calc["hora_entrada"]
        fila.hora_salida = calc["hora_salida"]
        fila.minutos_trabajados = calc["minutos_trabajados"]
        fila.minutos_refrigerio = calc["minutos_refrigerio"]
        fila.minutos_tardanza = calc["minutos_tardanza"]
        fila.minutos_salida_antes = calc["minutos_salida_antes"]
        fila.minutos_sobretiempo = calc["minutos_sobretiempo"]
        fila.estado_sugerido = calc["estado_sugerido"]
        motivo_rev = calc["motivo_revision"]
        req_rev = calc["requiere_revision"]
        if calc["minutos_sobretiempo"] and motivo_rev and "por ratificar" in motivo_rev:
            try:
                st = BancoHoras.query.filter_by(
                    id_empleado=emp.id_empleado, fecha=fecha, tipo="SOBRETIEMPO"
                ).first()
                if st is not None and st.estado in ("RATIFICADO", "RECHAZADO"):
                    partes = [pt.strip() for pt in motivo_rev.split(";")
                              if pt.strip() and "por ratificar" not in pt]
                    motivo_rev = "; ".join(partes)[:255] or None
                    req_rev = bool(partes)
            except Exception:
                db.session.rollback()
        fila.requiere_revision = req_rev
        fila.motivo_revision = motivo_rev
        fila.calculado_el = ahora_lima()
        return fila

    def anotar_sobretiempo(emp, fecha, minutos, id_marcacion, c):
        """Deja el sobretiempo en el banco. Queda PENDIENTE hasta que lo ratifiquen."""
        if minutos < int(c["SOBRETIEMPO_MINIMO_MIN"]):
            return None
        ya = BancoHoras.query.filter_by(id_empleado=emp.id_empleado, fecha=fecha,
                                        tipo="SOBRETIEMPO").first()
        vence = None
        if int(c["SALDO_VENCE_DIAS"]):
            vence = fecha + timedelta(days=int(c["SALDO_VENCE_DIAS"]))
        estado = "PENDIENTE" if int(c["SOBRETIEMPO_REQUIERE_OK"]) else "RATIFICADO"
        if ya is not None:
            if ya.estado == "PENDIENTE":
                ya.minutos = minutos
                ya.id_marcacion = id_marcacion
                ya.vence = vence
            return ya
        fila = BancoHoras(id_empleado=emp.id_empleado, fecha=fecha, minutos=minutos,
                          tipo="SOBRETIEMPO", estado=estado, vence=vence,
                          id_marcacion=id_marcacion, registrado_el=ahora_lima(),
                          nota="Detectado al marcar la salida")
        db.session.add(fila)
        return fila

    def sincronizar_sobretiempo(emp, fecha, j, c, quien_id=None, id_marcacion=None):
        """
        Mantiene banco_horas alineado cuando cambia o se anula la salida del día.
        - Si desaparece el sobretiempo: rechaza el PENDIENTE o registra AJUSTE
          negativo por el saldo neto si ya había sido RATIFICADO.
        - Si surge o cambia el sobretiempo: crea/actualiza el registro PENDIENTE.
        """
        if emp is None or j is None:
            return
        minimo = int(c["SOBRETIEMPO_MINIMO_MIN"])
        ya = BancoHoras.query.filter_by(id_empleado=emp.id_empleado, fecha=fecha,
                                        tipo="SOBRETIEMPO").first()
        if j.minutos_sobretiempo >= minimo:
            if ya is None:
                anotar_sobretiempo(emp, fecha, j.minutos_sobretiempo, id_marcacion, c)
            elif ya.estado == "PENDIENTE":
                ya.minutos = j.minutos_sobretiempo
                if id_marcacion is not None:
                    ya.id_marcacion = id_marcacion
            elif ya.estado == "RATIFICADO":
                ajustes = (BancoHoras.query
                           .filter_by(id_empleado=emp.id_empleado, fecha=fecha,
                                      tipo="AJUSTE", id_marcacion=ya.id_marcacion,
                                      estado="RATIFICADO").all())
                neto_actual = int(ya.minutos or 0) + sum(int(a.minutos or 0) for a in ajustes)
                diff = int(j.minutos_sobretiempo) - neto_actual
                if diff != 0:
                    ahora = ahora_lima()
                    db.session.add(BancoHoras(
                        id_empleado=emp.id_empleado, fecha=fecha, minutos=diff,
                        tipo="AJUSTE", estado="RATIFICADO", vence=None,
                        id_marcacion=ya.id_marcacion,
                        registrado_por=quien_id, registrado_el=ahora,
                        ratificado_por=quien_id, ratificado_el=ahora,
                        nota="Ajuste por recálculo tras modificar marcación"))
        else:
            if ya is None:
                return
            if ya.estado == "PENDIENTE":
                ya.estado = "RECHAZADO"
                ya.ratificado_por = quien_id
                ya.ratificado_el = ahora_lima()
                ya.nota = ((ya.nota or "Sobretiempo") + " | Anulada marcación de salida")[:255]
            elif ya.estado == "RATIFICADO":
                ajustes = (BancoHoras.query
                           .filter_by(id_empleado=emp.id_empleado, fecha=fecha,
                                      tipo="AJUSTE", id_marcacion=ya.id_marcacion,
                                      estado="RATIFICADO").all())
                neto_actual = int(ya.minutos or 0) + sum(int(a.minutos or 0) for a in ajustes)
                if neto_actual > 0:
                    ahora = ahora_lima()
                    db.session.add(BancoHoras(
                        id_empleado=emp.id_empleado, fecha=fecha, minutos=-neto_actual,
                        tipo="AJUSTE", estado="RATIFICADO", vence=None,
                        id_marcacion=ya.id_marcacion,
                        registrado_por=quien_id, registrado_el=ahora,
                        ratificado_por=quien_id, ratificado_el=ahora,
                        nota="Reverso: se anuló la marcación de salida que originó el sobretiempo"))

    def marcacion_a_dict(m, con_evidencia=False):
        d = {
            "id": m.id, "tipo": m.tipo, "fecha": m.fecha.strftime("%Y-%m-%d"),
            "hora": m.fecha_hora.strftime("%H:%M"),
            "fecha_hora": m.fecha_hora.strftime("%Y-%m-%d %H:%M:%S"),
            "metodo": m.metodo, "diferida": bool(m.diferida),
            "dentro_zona": None if m.dentro_zona is None else bool(m.dentro_zona),
            "banderas": [b for b in (m.banderas or "").split(",") if b],
            "anulada": bool(m.anulada),
        }
        if con_evidencia:
            selfie_url = None
            if m.selfie:
                rel = str(m.selfie).lstrip("/")
                if rel.startswith("uploads/asistencia/"):
                    rel = rel[len("uploads/asistencia/"):]
                selfie_url = "/api/asistencia/selfie/" + rel
            d.update({"lat": m.lat, "lon": m.lon, "precision_m": m.precision_m,
                      "distancia_m": m.distancia_m, "selfie": m.selfie,
                      "selfie_url": selfie_url,
                      "firma_ok": m.firma_ok, "nota": m.nota,
                      "registrado_por": m.registrado_por,
                      "anulada_por": m.anulada_por,
                      "anulada_el": (m.anulada_el.strftime("%Y-%m-%d %H:%M") if m.anulada_el else None),
                      "anulada_motivo": m.anulada_motivo,
                      "avisos": [BANDERAS.get(b, b) for b in (m.banderas or "").split(",") if b]})
        return d

    def jornada_a_dict(j):
        if j is None:
            return None
        return {
            "fecha": j.fecha.strftime("%Y-%m-%d"),
            "laborable": bool(j.laborable),
            "programado": {
                "ingreso": j.hora_prog_ingreso.strftime("%H:%M") if j.hora_prog_ingreso else None,
                "salida": j.hora_prog_salida.strftime("%H:%M") if j.hora_prog_salida else None,
            },
            "entrada": j.hora_entrada.strftime("%H:%M") if j.hora_entrada else None,
            "salida": j.hora_salida.strftime("%H:%M") if j.hora_salida else None,
            "minutos_trabajados": j.minutos_trabajados,
            "minutos_refrigerio": j.minutos_refrigerio,
            "minutos_tardanza": j.minutos_tardanza,
            "minutos_salida_antes": j.minutos_salida_antes,
            "minutos_sobretiempo": j.minutos_sobretiempo,
            "estado_sugerido": j.estado_sugerido,
            "estado_final": j.estado_final,
            "requiere_revision": bool(j.requiere_revision),
            "motivo_revision": j.motivo_revision,
        }

    # ---------------------------------------------------------------- planilla
    # Las 9 tablas de área (empleado_lectura, empleado_catastro, ...) siguen siendo
    # LA planilla. Este módulo no las reemplaza: le pasa la letra cuando el
    # supervisor la confirma, y nada más. Pasajes, ruta y viáticos los sigue
    # manejando la pantalla de asistencia de siempre, que ya tiene esa lógica.
    def cfg_area(clave):
        """La configuración de una de las 9 áreas, por su clave ('lecturas', ...)."""
        if not areas:
            return None
        return areas.get(str(clave or "").strip().lower())

    def areas_de(c):
        return [str(a).strip().upper() for a in ((c or {}).get("areas") or []) if a]

    def nomina(c, fecha):
        """Los empleados de esa área que no están cesados a esa fecha."""
        lista = areas_de(c)
        if not lista:
            return []
        try:
            filas = Empleado.query.filter(db.func.upper(Empleado.area).in_(lista)).all()
        except Exception:
            db.session.rollback()
            return []
        return [e for e in filas if not esta_cesado(e, fecha)]

    def saldos_de(ids, hoy):
        """El saldo de horas de varios empleados de una sola vez (misma regla que saldo_minutos)."""
        if not ids:
            return {}
        try:
            filas = (BancoHoras.query
                     .filter(BancoHoras.id_empleado.in_(list(ids)),
                             BancoHoras.estado == "RATIFICADO").all())
        except Exception:
            db.session.rollback()
            return {}
        total = {}
        for f in filas:
            if f.minutos > 0 and f.vence and f.vence < hoy:
                continue
            total[int(f.id_empleado)] = total.get(int(f.id_empleado), 0) + int(f.minutos or 0)
        return total

    def permisos_varios(ids, fecha):
        """Permisos que tocan ese día, de varios empleados, en cualquier estado."""
        if not ids:
            return {}
        inicio = datetime.combine(fecha, hora_t(0, 0))
        fin = datetime.combine(fecha, hora_t(23, 59, 59))
        try:
            filas = (Permiso.query
                     .filter(Permiso.id_empleado.in_(list(ids)),
                             Permiso.hasta >= inicio, Permiso.desde <= fin).all())
        except Exception:
            db.session.rollback()
            return {}
        salida = {}
        for pp in filas:
            salida.setdefault(int(pp.id_empleado), []).append(permiso_a_dict(pp))
        return salida

    def permiso_a_dict(pp):
        return {
            "id": pp.id, "id_empleado": pp.id_empleado, "tipo": pp.tipo,
            "desde": pp.desde.strftime("%Y-%m-%d %H:%M") if pp.desde else None,
            "hasta": pp.hasta.strftime("%Y-%m-%d %H:%M") if pp.hasta else None,
            "minutos": minutos_entre(pp.desde, pp.hasta) if (pp.desde and pp.hasta) else 0,
            "con_goce": bool(pp.con_goce),
            "minutos_compensados": int(pp.minutos_compensados or 0),
            "estado_planilla": pp.estado_planilla, "motivo": pp.motivo,
            "minutos_deuda": deuda_de_permiso(pp.id),
            "estado": pp.estado, "origen": pp.origen,
            "solicitado_el": pp.solicitado_el.strftime("%Y-%m-%d %H:%M") if pp.solicitado_el else None,
            "respuesta": pp.respuesta,
        }

    def letras_en_planilla(c, fecha, ids):
        """Qué letra tiene ya cada empleado en la tabla de planilla de su área."""
        M = (c or {}).get("modelo")
        if M is None or not ids:
            return {}
        try:
            filas = M.query.filter(M.fec_asist == fecha, M.id_empleado.in_(list(ids))).all()
        except Exception:
            db.session.rollback()
            return {}
        salida = {}
        for f in filas:
            if f.id_empleado is None:
                continue
            salida[int(f.id_empleado)] = {
                "estado": f.estado,
                "justificacion": getattr(f, "justificacion", None),
                "pasajes": f.pasajes, "ruta": f.ruta,
                "viaticos": (float(f.viaticos) if f.viaticos is not None else None),
            }
        return salida

    def conflicto_otra_area(c, id_empleado, fecha):
        """¿Ya tiene asistencia ese día en otra área? Misma regla que la pantalla de siempre."""
        if not c or not c.get("valida_otras", True):
            return None
        for T in (c.get("otras_tablas") or ()):
            try:
                hay = T.query.filter(T.fec_asist == fecha, T.id_empleado == id_empleado).first()
            except Exception:
                db.session.rollback()
                continue
            if hay is not None:
                return T.__name__
        return None

    def escribir_planilla(c, emp, fecha, letra, justificacion=None):
        """
        Pasa la letra a la tabla de planilla del área. Si la fila ya existe solo
        cambia la letra: pasajes, ruta y viáticos NO se tocan, porque esos los
        llena la pantalla de asistencia y tienen sus propias reglas.
        """
        M = (c or {}).get("modelo")
        if M is None:
            return None
        fila = M.query.filter(M.fec_asist == fecha, M.id_empleado == emp.id_empleado).first()
        if fila is None:
            campos = dict(id_empleado=emp.id_empleado, nombres=emp.nombre_completo, dni=emp.dni,
                          cargo=emp.cargo, area=emp.area,
                          mes=MESES[fecha.month - 1], fec_asist=fecha, estado=letra)
            if hasattr(M, "cod_ope"):
                campos["cod_ope"] = getattr(emp, "cod_ope", None)
            if justificacion is not None and hasattr(M, "justificacion"):
                campos["justificacion"] = justificacion[:250] or None
            fila = M(**campos)
            db.session.add(fila)
        else:
            fila.estado = letra
            if justificacion is not None and hasattr(M, "justificacion"):
                fila.justificacion = justificacion[:250] or None
        return fila

    def resolver_area_planilla(emp, clave_area=None):
        """Resuelve la configuración de planilla del empleado priorizando area_filtro."""
        if not areas:
            return None
        ca = cfg_area(clave_area)
        if ca is not None:
            return ca
        if emp is None:
            return None
        suya = str(getattr(emp, "area", "") or "").strip().upper()
        if not suya:
            return None
        for posible in areas.values():
            filtro = str(posible.get("area_filtro") or "").strip().upper()
            if filtro and suya == filtro:
                return posible
        for posible in areas.values():
            if suya in areas_de(posible):
                return posible
        return None

    def sincronizar_planilla_auto(emp, fecha, j, clave_area=None):
        """
        Guarda directamente en la tabla de planilla del área la letra sugerida
        (A, T, MJ, DT, FT, etc.) al registrar una marcación o recalcular el día.
        - No sobreescribe una letra ya confirmada manualmente por RRHH (estado_final).
        - No bloquea la marcación si el periodo 26->25 está cerrado o hay choque en otra área.
        - No toca pasajes, ruta ni viáticos si la fila ya existía.
        """
        if emp is None or j is None or not areas:
            return None
        if j.estado_final:
            return None
        letra = j.estado_sugerido
        if not letra or letra not in LETRAS_VALIDAS:
            return None
        ca = resolver_area_planilla(emp, clave_area)
        if ca is None:
            return None
        if bloqueo_periodo is not None:
            try:
                if bloqueo_periodo({fecha}):
                    return None
            except Exception:
                return None
        if conflicto_otra_area(ca, emp.id_empleado, fecha):
            log.warning("[ASISTENCIA] auto-planilla omitida: empleado %s ya tiene asistencia el %s en otra área",
                        emp.id_empleado, fecha)
            return None
        return escribir_planilla(ca, emp, fecha, letra)

    def _puede_sup(yo, c=None, accion="ver"):
        if validador_permiso is not None:
            try:
                return bool(validador_permiso(yo, accion))
            except TypeError:
                return bool(validador_permiso(yo))
        return puede_supervisar(yo, c)

    def _puede_area(yo, clave_area):
        if validador_area is not None:
            return bool(validador_area(yo, clave_area))
        return True

    def _claves_permitidas(yo):
        if not areas:
            return []
        return [k for k in areas.keys() if _puede_area(yo, k)]

    def _nombres_areas_permitidas(yo):
        """None = sin restricción de áreas; set() = no tiene áreas permitidas."""
        if validador_area is None or not areas:
            return None
        permitidas = set()
        for k in _claves_permitidas(yo):
            permitidas.update(areas_de(areas[k]))
        return permitidas

    def _puede_empleado(yo, emp):
        if validador_area is None or not areas:
            return True
        if emp is None:
            return False
        claves_ok = _claves_permitidas(yo)
        if len(claves_ok) == len(areas):
            return True
        permitidas = set()
        for k in claves_ok:
            permitidas.update(areas_de(areas[k]))
        area_emp = str(getattr(emp, "area", "") or "").strip().upper()
        return bool(area_emp and area_emp in permitidas)

    def sin_permiso():
        return jsonify({"success": False, "error": "No tienes permiso para ver o corregir asistencia."}), 403

    # =========================================================================
    #  APP MÓVIL
    # =========================================================================
    @app.route("/api/movil/asistencia/sesion", methods=["POST"])
    def asistencia_movil_sesion():
        """Pase para marcar asistencia. Se pide al iniciar sesión en la app."""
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
            asegurar_tablas()

            emp = empleado_de(u)
            if emp is None:
                return jsonify({"success": False,
                                "error": "Tu cuenta no está ligada a una ficha de empleado. Avisa a Recursos Humanos."}), 409

            # Un celular por cuenta. Para marcar asistencia esto NO es opcional:
            # sin saber de qué equipo viene, la marcación no prueba nada.
            enviado = str(datos.get("device_id") or "").strip()
            if not enviado:
                return jsonify({"success": False,
                                "error": "La app no envió el identificador del celular. Actualízala."}), 400
            estado_v, modelo_v = revisar_vinculo(u.id_usuario, enviado, datos.get("modelo"))
            if estado_v == "otro":
                return jsonify({"success": False, "estado": "otro", "modelo": modelo_v,
                                "error": ("Tu cuenta está registrada en otro celular%s. "
                                          "Pide a tu supervisor que la libere."
                                          % ((" (" + modelo_v + ")") if modelo_v else ""))}), 403

            c = reglas()
            token = firmador.dumps({"u": u.id_usuario, "h": huella_clave(u)})
            llave = LlaveBiometrica.query.get(u.id_usuario)
            log.info("[ASISTENCIA] pase entregado a %s (empleado %s)", u.user, emp.id_empleado)
            return jsonify({
                "success": True, "token": token,
                "user_id": u.id_usuario, "id_empleado": emp.id_empleado,
                "necesita_llave": llave is None or (enviado and llave.device_id != enviado),
                "reglas": {
                    "tolerancia_ingreso_min": int(c["TOLERANCIA_INGRESO_MIN"]),
                    "tolerancia_salida_min": int(c["TOLERANCIA_SALIDA_MIN"]),
                    "sobretiempo_minimo_min": int(c["SOBRETIEMPO_MINIMO_MIN"]),
                    "precision_max_m": int(c["PRECISION_MAX_M"]),
                    "rechaza_fuera_de_zona": bool(int(c["RECHAZA_FUERA_DE_ZONA"])),
                    "exige_firma": bool(int(c["RECHAZA_SIN_FIRMA"])),
                    "max_dias_atras": int(c["MAX_DIAS_ATRAS"]),
                },
                "geocercas": [{"id": g["id"], "nombre": g["nombre"], "lat": g["lat"],
                               "lon": g["lon"], "radio_m": g["radio_m"]} for g in cercas_activas()],
            }), 200
        except Exception:
            db.session.rollback()
            log.error("Asistencia: error entregando el pase:\n%s", traceback.format_exc())
            return jsonify({"success": False, "error": "No se pudo activar la asistencia."}), 500

    @app.route("/api/movil/asistencia/llave", methods=["POST"])
    def asistencia_movil_llave():
        """
        La app registra UNA VEZ la llave pública que creó en el celular atada a la
        huella del trabajador. Desde ahí, cada marcación viene firmada con ella.
        Si el trabajador registra otra huella, Android invalida la llave y la app
        tiene que registrar una nueva: eso queda contado en 'reemplazos'.
        """
        u = usuario_movil()
        if u is None:
            return jsonify({"success": False, "sesion": False,
                            "error": "Pase vencido: inicia sesión de nuevo en la app."}), 401
        if not asegurar_tablas():
            return jsonify({"success": False, "error": "El servidor no tiene listas las tablas."}), 503
        try:
            datos = request.get_json(silent=True) or {}
            publica = str(datos.get("llave_publica") or "").strip()
            device_id = str(datos.get("device_id") or "").strip()
            if not publica or not device_id:
                return jsonify({"success": False, "error": "Falta la llave o el identificador del celular."}), 400
            try:
                base64.b64decode(publica)
            except Exception:
                return jsonify({"success": False, "error": "La llave no es válida."}), 400

            fila = LlaveBiometrica.query.get(u.id_usuario)
            if fila is None:
                fila = LlaveBiometrica(id_usuario=u.id_usuario, reemplazos=0)
                db.session.add(fila)
            elif fila.llave_publica != publica:
                fila.reemplazos = int(fila.reemplazos or 0) + 1
                log.warning("[ASISTENCIA] %s registró una llave biométrica nueva (reemplazo %s)",
                            u.user, fila.reemplazos)
            fila.llave_publica = publica
            fila.device_id = device_id
            fila.algoritmo = str(datos.get("algoritmo") or "SHA256withECDSA")[:30]
            fila.registrada_el = ahora_lima()
            db.session.commit()
            return jsonify({"success": True, "reemplazos": fila.reemplazos}), 200
        except Exception:
            db.session.rollback()
            log.error("Asistencia: error registrando la llave:\n%s", traceback.format_exc())
            return jsonify({"success": False, "error": "No se pudo registrar la llave."}), 500

    @app.route("/api/movil/asistencia/estado", methods=["GET"])
    def asistencia_movil_estado():
        """Qué le toca marcar, su horario de hoy, su saldo de horas y sus permisos."""
        u = usuario_movil()
        if u is None:
            return jsonify({"success": False, "sesion": False,
                            "error": "Pase vencido: inicia sesión de nuevo en la app."}), 401
        if not asegurar_tablas():
            return jsonify({"success": False, "error": "El servidor no tiene listas las tablas."}), 503
        try:
            emp = empleado_de(u)
            if emp is None:
                return jsonify({"success": False, "error": "Tu cuenta no tiene ficha de empleado."}), 409
            ahora = ahora_lima()
            hoy = ahora.date()
            c = reglas()
            prog = programacion(emp, hoy)
            marcas = marcaciones_de(emp.id_empleado, hoy)
            hechas = [m.tipo for m in marcas]
            con_refrigerio = bool(prog.get("refrigerio_inicio"))
            jornada = recalcular_dia(emp, hoy, c)
            db.session.commit()

            # Si quisiera irse ahora, ¿cuánto le falta y qué puede compensar?
            h_ing = parse_hora(prog.get("ingreso"))
            h_sal = parse_hora(prog.get("salida"))
            h_ref_ini = parse_hora(prog.get("refrigerio_inicio"))
            h_ref_fin = parse_hora(prog.get("refrigerio_fin"))
            nocturno = bool(h_ing and h_sal and h_sal <= h_ing)
            falta = 0
            if h_sal:
                falta = max(0, minutos_entre(ahora, unir(hoy, h_sal, dia_siguiente=nocturno)))
            saldo = saldo_minutos(emp.id_empleado, hoy)
            det_saldo = saldo_detalle(emp.id_empleado, hoy)

            return jsonify({
                "success": True,
                "ahora": ahora.strftime("%Y-%m-%d %H:%M:%S"),
                "empleado": {"id_empleado": emp.id_empleado,
                             "nombres": emp.nombre_completo,
                             "area": emp.area, "cargo": emp.cargo},
                "hoy": {
                    "laborable": bool(prog.get("laborable")) and not feriado_de(hoy),
                    "feriado": bool(feriado_de(hoy)),
                    "ingreso": h_ing.strftime("%H:%M") if h_ing else None,
                    "salida": h_sal.strftime("%H:%M") if h_sal else None,
                    "refrigerio": ("%s - %s" % (h_ref_ini.strftime("%H:%M"), h_ref_fin.strftime("%H:%M")))
                                  if (h_ref_ini and h_ref_fin) else None,
                    "origen_horario": prog.get("origen"),
                },
                "siguiente": siguiente_tipo(
                    hechas, con_refrigerio,
                    tipo_por_permiso(permisos_de(emp.id_empleado, hoy), ahora_lima())),
                "marcaciones": [marcacion_a_dict(m) for m in marcas],
                "jornada": jornada_a_dict(jornada),
                "saldo_minutos": saldo,
                "debe_minutos": det_saldo["debe_minutos"],
                "debe_texto": det_saldo["debe_texto"],
                "deuda_vence_el": det_saldo["vence_el"],
                "deuda_vencida": det_saldo["vencida"],
                "saldo_texto": texto_minutos(saldo),
                "permisos_hoy": permisos_a_dict(permisos_de(emp.id_empleado, hoy)),
                "salida_temprana": opciones_salida_temprana(saldo, falta, c),
            }), 200
        except Exception:
            db.session.rollback()
            log.error("Asistencia: error armando el estado de %s:\n%s", u.user, traceback.format_exc())
            return jsonify({"success": False, "error": "No se pudo consultar tu asistencia."}), 500

    @app.route("/api/movil/asistencia/marcar", methods=["POST"])
    def asistencia_movil_marcar():
        """
        Registra una marcación. Acepta una sola o un lote (las que se guardaron
        sin señal). Nunca borra nada: si algo no cuadra, lo deja anotado para que
        el supervisor lo revise.

        Cuerpo: {tipo, t, lat, lon, acc, mock, device_id, firma, selfie, nota}
                o  {marcaciones: [ {…}, {…} ]}
        """
        u = usuario_movil()
        if u is None:
            return jsonify({"success": False, "sesion": False,
                            "error": "Pase vencido: inicia sesión de nuevo en la app."}), 401
        if not asegurar_tablas():
            return jsonify({"success": False, "error": "El servidor no tiene listas las tablas."}), 503
        try:
            cuerpo = request.get_json(silent=True) or {}
            lote = cuerpo.get("marcaciones")
            if not isinstance(lote, list) or not lote:
                lote = [cuerpo]

            emp = empleado_de(u)
            if emp is None:
                return jsonify({"success": False, "error": "Tu cuenta no tiene ficha de empleado."}), 409

            c = reglas()
            ahora = ahora_lima()
            ahora_ms = time.time() * 1000.0

            if celular_en_alerta(u.id_usuario):
                return jsonify({"success": False,
                                "error": "Este celular está reportado. Habla con tu supervisor."}), 403

            # El vínculo se comprueba UNA vez por llamada (no por marcación):
            # así no se mezcla su commit con el de las marcaciones del lote.
            device_envio = str(cuerpo.get("device_id") or "").strip()
            if not device_envio:
                for item in lote:
                    if isinstance(item, dict) and item.get("device_id"):
                        device_envio = str(item["device_id"]).strip()
                        break
            if not device_envio:
                return jsonify({"success": False,
                                "error": "La app no envió el identificador del celular. Actualízala."}), 400
            estado_v, modelo_v = revisar_vinculo(u.id_usuario, device_envio, cuerpo.get("modelo"))
            if estado_v == "otro":
                log.warning("[ASISTENCIA] %s intentó marcar desde otro celular (registrado: %s)",
                            u.user, modelo_v)
                return jsonify({"success": False, "estado": "otro",
                                "error": "Esta marcación no vino del celular registrado a tu nombre."}), 403
            if estado_v == "error":
                return jsonify({"success": False,
                                "error": "No se pudo comprobar tu celular. Intenta de nuevo."}), 503

            llave = LlaveBiometrica.query.get(u.id_usuario)
            cercas = cercas_activas()
            con_rastro = tiene_monitoreo(u.id_usuario)
            resultados = []
            fechas_tocadas = set()

            for item in lote[:50]:
                if not isinstance(item, dict):
                    continue
                tipo = str(item.get("tipo") or "").strip().upper()
                device_id = str(item.get("device_id") or device_envio).strip()
                banderas = []

                # Dentro del lote tampoco se mezclan celulares distintos.
                if device_id != device_envio:
                    resultados.append({"tipo": tipo, "ok": False,
                                       "error": "Esta marcación no vino del celular registrado a tu nombre."})
                    continue

                # --- ubicación simulada ---------------------------------------
                if bool(item.get("mock")):
                    banderas.append("gps_falso")
                    if int(c["RECHAZA_MOCK"]):
                        log.warning("[ASISTENCIA] %s intentó marcar con ubicación simulada", u.user)
                        resultados.append({"tipo": tipo, "ok": False,
                                           "error": "Tienes activada una ubicación simulada en el celular. "
                                                    "Desactívala para poder marcar."})
                        continue

                # --- hora: la oficial es la del servidor -----------------------
                t_ms = num(item.get("t"))
                fh_disp = ms_a_lima(t_ms) if t_ms else None
                if t_ms:
                    desfase = ahora_ms - float(t_ms)
                    if abs(desfase) > float(c["DESFASE_RELOJ_MS"]):
                        banderas.append("reloj_desfasado")
                    if desfase < -10 * 60000:
                        fecha_hora = ahora            # el celular dice el futuro: no se le cree
                    elif desfase > float(c["DESFASE_RELOJ_MS"]):
                        fecha_hora = fh_disp          # marcación diferida: se respeta cuándo marcó
                    else:
                        fecha_hora = ahora
                else:
                    fecha_hora = ahora
                fecha_hora = fecha_hora.replace(microsecond=0)

                diferida = bool(item.get("diferida")) or minutos_entre(fecha_hora, ahora) > 5
                if diferida:
                    banderas.append("diferida")
                dias_atras = (ahora.date() - fecha_hora.date()).days
                if dias_atras > int(c["MAX_DIAS_ATRAS"]):
                    resultados.append({"tipo": tipo, "ok": False,
                                       "error": "Esta marcación es de hace %s días: ya no se puede registrar. "
                                                "Pídele a tu supervisor que la regularice." % dias_atras})
                    continue
                fecha = fecha_hora.date()

                if esta_cesado(emp, fecha):
                    resultados.append({"tipo": tipo, "ok": False,
                                       "error": "Tu ficha está dada de baja. Habla con Recursos Humanos."})
                    continue

                # --- orden lógico ---------------------------------------------
                previas = marcaciones_de(emp.id_empleado, fecha)
                hechas = [m.tipo for m in previas]
                ok, mensaje = validar_orden(tipo, hechas)
                if not ok:
                    # ¿Es el mismo toque repetido? Entonces no es un error, ya estaba.
                    repetida = next((m for m in previas if m.tipo == tipo and
                                     abs(minutos_entre(m.fecha_hora, fecha_hora)) <= int(c["IDEMPOTENCIA_MIN"])), None)
                    if repetida is not None:
                        resultados.append({"tipo": tipo, "ok": True, "repetida": True,
                                           "marcacion": marcacion_a_dict(repetida)})
                        continue
                    resultados.append({"tipo": tipo, "ok": False, "error": mensaje})
                    continue

                # --- ubicación y geocerca -------------------------------------
                lat = num(item.get("lat"), -90, 90)
                lon = num(item.get("lon"), -180, 180)
                acc = num(item.get("acc"), 0, 100000)
                if lat is None or lon is None or (lat == 0 and lon == 0):
                    lat = lon = None
                    banderas.append("sin_gps")
                elif acc is not None and acc > float(c["PRECISION_MAX_M"]):
                    banderas.append("precision_mala")

                cerca, distancia, dentro = geocerca_mas_cercana(lat, lon, cercas, emp.area)
                if cercas and lat is not None and not dentro:
                    banderas.append("fuera_de_zona")
                    if int(c["RECHAZA_FUERA_DE_ZONA"]):
                        if cerca is not None:
                            aviso = ("Estás a %s m de %s. Acércate a la zona autorizada para marcar."
                                     % (distancia, cerca["nombre"]))
                        else:
                            aviso = ("No hay ninguna zona autorizada para tu área. "
                                     "Avisa a tu supervisor.")
                        resultados.append({"tipo": tipo, "ok": False, "error": aviso})
                        continue

                # --- firma biométrica del celular -----------------------------
                firma_ok = None
                firma = str(item.get("firma") or "").strip()
                if llave is not None and t_ms:
                    msg = mensaje_canonico(u.id_usuario, tipo, int(t_ms), lat, lon, device_id)
                    firma_ok = verificar_firma(msg, firma, llave.llave_publica)
                    if firma_ok is False:
                        banderas.append("firma_invalida")
                        if int(c["RECHAZA_SIN_FIRMA"]):
                            log.warning("[ASISTENCIA] firma inválida de %s (%s)", u.user, tipo)
                            resultados.append({"tipo": tipo, "ok": False,
                                               "error": "No se pudo comprobar tu huella. Vuelve a intentar."})
                            continue
                    if int(llave.reemplazos or 0) > 0:
                        banderas.append("llave_reemplazada")
                else:
                    banderas.append("sin_firma")
                    if int(c["RECHAZA_SIN_FIRMA"]):
                        resultados.append({"tipo": tipo, "ok": False,
                                           "error": "Tu celular todavía no registró la huella para marcar. "
                                                    "Cierra y vuelve a abrir la app."})
                        continue

                # --- ¿calza con el rastro que ya manda la app? -----------------
                # Solo a quien tiene monitoreo activo: al administrativo que marca
                # en el kiosco no se le puede pedir un rastro que nunca manda.
                if lat is not None and con_rastro:
                    banderas += revisar_rastro(
                        {"fecha_hora": fecha_hora, "lat": lat, "lon": lon},
                        rastro_cerca(u.id_usuario, fecha_hora, int(c["CORROBORA_VENTANA_MIN"])), c)

                # --- evidencia -------------------------------------------------
                ruta_selfie = guardar_selfie(emp.id_empleado, fecha, tipo, item.get("selfie"))
                if not ruta_selfie:
                    banderas.append("sin_selfie")

                fila = Marcacion(
                    id_empleado=emp.id_empleado, id_usuario=u.id_usuario, area=emp.area,
                    fecha=fecha, tipo=tipo, fecha_hora=fecha_hora,
                    fecha_hora_dispositivo=fh_disp, recibido=ahora, diferida=diferida,
                    metodo="APP_BIOMETRIA", lat=lat, lon=lon, precision_m=acc,
                    id_geocerca=(cerca["id"] if cerca else None), distancia_m=distancia,
                    dentro_zona=dentro, device_id=device_id or None, firma_ok=firma_ok,
                    selfie=ruta_selfie, banderas=",".join(sorted(set(banderas)))[:500] or None,
                    nota=(str(item.get("nota"))[:255] if item.get("nota") else None),
                    anulada=False)
                db.session.add(fila)
                db.session.flush()                   # para tener el id
                fechas_tocadas.add(fecha)
                resultados.append({"tipo": tipo, "ok": True,
                                   "marcacion": marcacion_a_dict(fila),
                                   "avisos": [BANDERAS.get(b, b) for b in banderas]})

            # --- recalcular los días tocados y anotar el sobretiempo ----------
            jornadas = {}
            for fecha in sorted(fechas_tocadas):
                j = recalcular_dia(emp, fecha, c)
                db.session.flush()
                sincronizar_planilla_auto(emp, fecha, j)
                if j.minutos_sobretiempo:
                    ultima_salida = next((m for m in reversed(marcaciones_de(emp.id_empleado, fecha))
                                          if m.tipo == "SALIDA"), None)
                    anotar_sobretiempo(emp, fecha, j.minutos_sobretiempo,
                                       ultima_salida.id if ultima_salida else None, c)
                jornadas[fecha.strftime("%Y-%m-%d")] = jornada_a_dict(j)
            db.session.commit()

            hoy = ahora.date()
            prog = programacion(emp, hoy)
            hechas_hoy = [m.tipo for m in marcaciones_de(emp.id_empleado, hoy)]
            algo_ok = any(r.get("ok") for r in resultados)
            return jsonify({
                "success": algo_ok,
                "resultados": resultados,
                "jornadas": jornadas,
                "siguiente": siguiente_tipo(
                    hechas_hoy, bool(prog.get("refrigerio_inicio")),
                    tipo_por_permiso(permisos_de(emp.id_empleado, hoy), ahora_lima())),
                "saldo_minutos": saldo_minutos(emp.id_empleado, hoy),
            }), (200 if algo_ok else 409)
        except Exception:
            db.session.rollback()
            log.error("Asistencia: error marcando (%s):\n%s", u.user, traceback.format_exc())
            return jsonify({"success": False, "error": "No se pudo registrar tu marcación."}), 500

    @app.route("/api/movil/asistencia/permiso", methods=["POST"])
    def asistencia_movil_permiso():
        """
        El trabajador pide permiso. Si quiere salir temprano y tiene saldo de
        horas, el sistema le descuenta lo que alcance; lo que falte queda
        SOLICITADO para que Recursos Humanos lo autorice.
        """
        u = usuario_movil()
        if u is None:
            return jsonify({"success": False, "sesion": False,
                            "error": "Pase vencido: inicia sesión de nuevo en la app."}), 401
        if not asegurar_tablas():
            return jsonify({"success": False, "error": "El servidor no tiene listas las tablas."}), 503
        try:
            datos = request.get_json(silent=True) or {}
            emp = empleado_de(u)
            if emp is None:
                return jsonify({"success": False, "error": "Tu cuenta no tiene ficha de empleado."}), 409

            tipo, motivo_tipo = tipo_permiso_ok(datos.get("tipo"))
            if tipo is None:
                return jsonify({"success": False, "error": motivo_tipo}), 400
            desde = parse_fecha_hora(datos.get("desde"))
            hasta = parse_fecha_hora(datos.get("hasta"))
            if desde is None or hasta is None or hasta <= desde:
                return jsonify({"success": False, "error": "Las horas del permiso no son válidas."}), 400

            c = reglas()
            pedidos = minutos_entre(desde, hasta)
            saldo = saldo_minutos(emp.id_empleado)
            det_saldo = saldo_detalle(emp.id_empleado)
            quiere_compensar = bool(datos.get("compensar"))
            opcion = opciones_salida_temprana(
                saldo, pedidos, c,
                debe_minutos=det_saldo["debe_minutos"], deuda_vencida=det_saldo["vencida"])
            compensar_solicitado = opcion["minutos_compensables"] if quiere_compensar else 0

            estado = "SOLICITADO"
            if compensar_solicitado >= pedidos and opcion["automatico"]:
                estado = "APROBADO"                 # le alcanzó el saldo y la política lo permite
            # Solo se registra en minutos_compensados lo que efectivamente se
            # descontó del banco de horas (estado == APROBADO). Si queda SOLICITADO
            # debe guardarse en 0 para evitar que resolver_permiso asuma un cobro
            # previo inexistente o acredite devoluciones falsas al rechazarlo.
            compensar = compensar_solicitado if estado == "APROBADO" else 0

            p = Permiso(id_empleado=emp.id_empleado, tipo=tipo, desde=desde, hasta=hasta,
                        con_goce=bool(datos.get("con_goce", True)),
                        minutos_compensados=compensar,
                        estado_planilla=("DC" if (estado == "APROBADO" and compensar >= pedidos) else None),
                        motivo=(str(datos.get("motivo"))[:255] if datos.get("motivo") else None),
                        estado=estado, origen="APP",
                        solicitado_por=u.id_usuario, solicitado_el=ahora_lima(),
                        resuelto_por=(u.id_usuario if estado == "APROBADO" else None),
                        resuelto_el=(ahora_lima() if estado == "APROBADO" else None),
                        respuesta=("Compensado con tu saldo de horas" if estado == "APROBADO" else None))
            db.session.add(p)
            db.session.flush()

            if estado == "APROBADO":
                if compensar:
                    db.session.add(BancoHoras(
                        id_empleado=emp.id_empleado, fecha=desde.date(), minutos=-compensar,
                        tipo="COMPENSACION", estado="RATIFICADO", id_permiso=p.id,
                        registrado_por=u.id_usuario, registrado_el=ahora_lima(),
                        ratificado_por=u.id_usuario, ratificado_el=ahora_lima(),
                        nota="Salida temprana compensada desde la app"))
                db.session.flush()
                f_dia = desde.date()
                ultimo = hasta.date()
                if (ultimo - f_dia).days <= 31:
                    while f_dia <= ultimo:
                        j_p = recalcular_dia(emp, f_dia, c)
                        sincronizar_planilla_auto(emp, f_dia, j_p)
                        f_dia = f_dia + timedelta(days=1)
            db.session.commit()

            return jsonify({
                "success": True, "id_permiso": p.id, "estado": p.estado,
                "minutos_pedidos": pedidos,
                "minutos_compensados": compensar,
                "minutos_a_rrhh": max(0, pedidos - compensar),
                "saldo_minutos": saldo_minutos(emp.id_empleado),
                "mensaje": (p.respuesta or
                            "Tu solicitud quedó registrada. Recursos Humanos la revisará."),
            }), 200
        except Exception:
            db.session.rollback()
            log.error("Asistencia: error pidiendo permiso (%s):\n%s", u.user, traceback.format_exc())
            return jsonify({"success": False, "error": "No se pudo registrar tu solicitud."}), 500

    @app.route("/api/movil/asistencia/mis_marcaciones", methods=["GET"])
    def asistencia_movil_mis_marcaciones():
        """
        El trabajador ve su propio registro. No es un lujo: el registro de control
        de asistencia tiene que estar a disposición del trabajador (D.S. 004-2006-TR),
        y el que ve sus marcaciones reclama el mismo día, no al cierre de planilla.
        """
        u = usuario_movil()
        if u is None:
            return jsonify({"success": False, "sesion": False,
                            "error": "Pase vencido: inicia sesión de nuevo en la app."}), 401
        if not asegurar_tablas():
            return jsonify({"success": False, "error": "El servidor no tiene listas las tablas."}), 503
        try:
            emp = empleado_de(u)
            if emp is None:
                return jsonify({"success": False, "error": "Tu cuenta no tiene ficha de empleado."}), 409
            hoy = ahora_lima().date()
            desde = parse_fecha(request.args.get("desde")) or (hoy - timedelta(days=30))
            hasta = parse_fecha(request.args.get("hasta")) or hoy
            if (hasta - desde).days > 120:
                desde = hasta - timedelta(days=120)

            marcas = (Marcacion.query
                      .filter(Marcacion.id_empleado == emp.id_empleado,
                              Marcacion.fecha >= desde, Marcacion.fecha <= hasta)
                      .order_by(Marcacion.fecha_hora.asc()).all())
            jornadas = (JornadaDia.query
                        .filter(JornadaDia.id_empleado == emp.id_empleado,
                                JornadaDia.fecha >= desde, JornadaDia.fecha <= hasta)
                        .order_by(JornadaDia.fecha.asc()).all())
            return jsonify({
                "success": True,
                "desde": desde.strftime("%Y-%m-%d"), "hasta": hasta.strftime("%Y-%m-%d"),
                "marcaciones": [marcacion_a_dict(m) for m in marcas if not m.anulada],
                "dias": [jornada_a_dict(j) for j in jornadas],
                "totales": {
                    "minutos_tardanza": sum(j.minutos_tardanza for j in jornadas),
                    "minutos_sobretiempo": sum(j.minutos_sobretiempo for j in jornadas),
                    "dias_con_marcacion": sum(1 for j in jornadas if j.hora_entrada),
                },
                "saldo_minutos": saldo_minutos(emp.id_empleado, hoy),
            }), 200
        except Exception:
            db.session.rollback()
            log.error("Asistencia: error listando marcaciones (%s):\n%s", u.user, traceback.format_exc())
            return jsonify({"success": False, "error": "No se pudo consultar tu registro."}), 500

    # =========================================================================
    #  WEB (supervisor / RRHH)
    # =========================================================================
    @app.route("/api/asistencia/catalogo", methods=["GET"])
    def asistencia_catalogo():
        """Áreas, letras de planilla y reglas vigentes: con esto se arma la pantalla."""
        yo = usuario_web()
        if yo is None:
            return jsonify({"success": False, "error": "Sesión expirada. Inicia sesión nuevamente."}), 401
        if not _puede_sup(yo, reglas()):
            return sin_permiso()
        c = reglas()
        lista = []
        for clave, ca in (areas or {}).items():
            if not _puede_area(yo, clave):
                continue
            lista.append({"clave": clave, "nombre": ca.get("nombre") or clave,
                          "areas": areas_de(ca)})
        lista.sort(key=lambda x: x["nombre"])
        return jsonify({
            "success": True,
            "areas": lista,
            "letras": [{"codigo": k, "nombre": v} for k, v in LETRAS],
            "tipos": list(TIPOS),
            "banderas": BANDERAS,
            "puede_planilla": bool(areas),
            "puede_gestionar": _puede_sup(yo, c, "gestionar"),
            "reglas": {
                "tolerancia_ingreso_min": int(c["TOLERANCIA_INGRESO_MIN"]),
                "tolerancia_salida_min": int(c["TOLERANCIA_SALIDA_MIN"]),
                "tolerancia_refrigerio_min": int(c.get("TOLERANCIA_REFRIGERIO_MIN", 10)),
                "refrigerio_min": int(c["REFRIGERIO_MIN"]),
                "sobretiempo_minimo_min": int(c["SOBRETIEMPO_MINIMO_MIN"]),
                "sobretiempo_requiere_ok": bool(int(c["SOBRETIEMPO_REQUIERE_OK"])),
                "compensacion_automatica": bool(int(c["COMPENSACION_AUTOMATICA"])),
                "media_jornada_porcentaje": int(c["MEDIA_JORNADA_PORCENTAJE"]),
                "exige_firma": bool(int(c["RECHAZA_SIN_FIRMA"])),
                "rechaza_fuera_de_zona": bool(int(c["RECHAZA_FUERA_DE_ZONA"])),
            },
        }), 200

    @app.route("/api/asistencia/dia", methods=["GET"])
    def asistencia_dia():
        """
        El día de un área para revisar: una fila por empleado, con sus marcaciones
        y los avisos de cada una, su saldo de horas, sus permisos y la letra que ya
        tiene (o no) en la planilla.

        El que no marcó nada TAMBIÉN aparece, sin letra y marcado como "no marcó".
        No se le pone falta: eso lo decide una persona.
        """
        yo = usuario_web()
        if yo is None:
            return jsonify({"success": False, "error": "Sesión expirada. Inicia sesión nuevamente."}), 401
        if not _puede_sup(yo, reglas()):
            return sin_permiso()
        if not asegurar_tablas():
            return jsonify({"success": False, "error": "El servidor no tiene listas las tablas."}), 503
        try:
            fecha = parse_fecha(request.args.get("fecha")) or ahora_lima().date()
            clave = (request.args.get("area") or "").strip().lower()
            if clave and not _puede_area(yo, clave):
                return sin_permiso()
            ca = cfg_area(clave)
            permitidas_usuario = _nombres_areas_permitidas(yo)

            # Toda la nómina del área (así se ve quién no marcó), más cualquiera
            # que tenga jornada calculada ese día aunque haya cambiado de área.
            empleados = {}
            if ca is not None:
                for e in nomina(ca, fecha):
                    empleados[e.id_empleado] = e
            elif permitidas_usuario is not None:
                for k_ok in _claves_permitidas(yo):
                    for e in nomina(areas[k_ok], fecha):
                        empleados[e.id_empleado] = e

            q = JornadaDia.query.filter(JornadaDia.fecha == fecha)
            if ca is not None:
                q = q.filter(db.func.upper(JornadaDia.area).in_(areas_de(ca)))
            elif permitidas_usuario is not None:
                if permitidas_usuario:
                    q = q.filter(db.func.upper(JornadaDia.area).in_(permitidas_usuario))
                else:
                    q = q.filter(db.text("1 = 0"))
            jornadas = {j.id_empleado: j for j in q.all()}

            faltan = [i for i in jornadas.keys() if i not in empleados]
            if faltan:
                try:
                    for e in Empleado.query.filter(Empleado.id_empleado.in_(faltan)).all():
                        empleados[e.id_empleado] = e
                except Exception:
                    db.session.rollback()

            ids = list(empleados.keys())
            marcas_por_emp = {}
            if ids:
                marcas = (Marcacion.query
                          .filter(Marcacion.fecha == fecha, Marcacion.id_empleado.in_(ids))
                          .order_by(Marcacion.fecha_hora.asc()).all())
                for m in marcas:
                    marcas_por_emp.setdefault(m.id_empleado, []).append(m)

            saldos = saldos_de(ids, ahora_lima().date())
            permisos = permisos_varios(ids, fecha)
            planilla = letras_en_planilla(ca, fecha, ids) if ca is not None else {}
            feriado = feriado_de(fecha)

            filas = []
            for id_emp, e in empleados.items():
                j = jornadas.get(id_emp)
                mm = marcas_por_emp.get(id_emp, [])
                vivas = [m for m in mm if not m.anulada]
                prog = programacion(e, fecha)
                filas.append({
                    "id_empleado": id_emp,
                    "nombre": ("%s %s" % (e.apellidos or "", e.nombres or "")).strip(),
                    "dni": e.dni, "cargo": e.cargo, "area": e.area,
                    "horario": {"ingreso": hhmm(prog.get("ingreso")),
                                "salida": hhmm(prog.get("salida")),
                                "refrigerio": ("%s - %s" % (hhmm(prog.get("refrigerio_inicio")),
                                                            hhmm(prog.get("refrigerio_fin"))))
                                              if (prog.get("refrigerio_inicio") and
                                                  prog.get("refrigerio_fin")) else None,
                                "refrigerio_min": (minutos_entre(
                                    unir(fecha, parse_hora(prog.get("refrigerio_inicio"))),
                                    unir(fecha, parse_hora(prog.get("refrigerio_fin"))))
                                    if (prog.get("refrigerio_inicio") and
                                        prog.get("refrigerio_fin")) else 0),
                                "laborable": bool(prog.get("laborable")) and not feriado,
                                "origen": prog.get("origen")},
                    "jornada": jornada_a_dict(j),
                    "marcaciones": [marcacion_a_dict(m, con_evidencia=True) for m in mm],
                    "siguiente": siguiente_tipo([m.tipo for m in vivas],
                                                bool(prog.get("refrigerio_inicio"))),
                    "saldo_minutos": saldos.get(id_emp, 0),
                    "saldo_texto": texto_minutos(saldos.get(id_emp, 0)),
                    "permisos": permisos.get(id_emp, []),
                    "en_planilla": planilla.get(id_emp),
                    "sin_marcar": not vivas,
                })
            filas.sort(key=lambda x: x["nombre"])

            pendientes = []
            if ids:
                try:
                    pendientes = (BancoHoras.query
                                  .filter(BancoHoras.fecha == fecha,
                                          BancoHoras.estado == "PENDIENTE",
                                          BancoHoras.id_empleado.in_(ids)).all())
                except Exception:
                    db.session.rollback()
            nombres = {f["id_empleado"]: f["nombre"] for f in filas}

            sobretiempo_items = []
            for b in pendientes:
                j_b = jornadas.get(b.id_empleado)
                emp_b = empleados.get(b.id_empleado)
                prog_b = programacion(emp_b, fecha) if emp_b else {}
                h_prog_sal = (j_b.hora_prog_salida if (j_b and j_b.hora_prog_salida)
                              else parse_hora(prog_b.get("salida")))
                h_sal = j_b.hora_salida if j_b else None
                evidencia = None
                if evidencia_sobretiempo is not None:
                    try:
                        evidencia = evidencia_sobretiempo(b.id_empleado, b.fecha, h_prog_sal, h_sal)
                    except Exception:
                        db.session.rollback()
                        log.warning("Asistencia: fallo evidencia_sobretiempo emp %s:\n%s",
                                    b.id_empleado, traceback.format_exc())
                sobretiempo_items.append({
                    "id": b.id, "id_empleado": b.id_empleado,
                    "nombre": nombres.get(b.id_empleado, ""),
                    "minutos": b.minutos, "texto": texto_minutos(b.minutos),
                    "nota": b.nota,
                    "hora_prog_salida": hhmm(h_prog_sal),
                    "hora_salida": h_sal.strftime("%H:%M") if h_sal else None,
                    "digitacion": evidencia,
                })

            return jsonify({
                "success": True,
                "fecha": fecha.strftime("%Y-%m-%d"),
                "area": clave or None,
                "feriado": bool(feriado),
                "empleados": filas,
                "resumen": {
                    "total": len(filas),
                    "marcaron": sum(1 for f in filas if not f["sin_marcar"]),
                    "sin_marcar": sum(1 for f in filas if f["sin_marcar"]),
                    "por_revisar": sum(1 for f in filas
                                       if f["jornada"] and f["jornada"]["requiere_revision"]),
                    "con_tardanza": sum(1 for f in filas
                                        if f["jornada"] and f["jornada"]["minutos_tardanza"]),
                    "en_planilla": sum(1 for f in filas
                                       if f["en_planilla"] and f["en_planilla"]["estado"]),
                    "permisos_pendientes": sum(1 for f in filas for pp in f["permisos"]
                                               if pp["estado"] == "SOLICITADO"),
                },
                "sobretiempo_pendiente": sobretiempo_items,
            }), 200
        except Exception:
            db.session.rollback()
            log.error("Asistencia: error armando el día:\n%s", traceback.format_exc())
            return jsonify({"success": False, "error": "No se pudo consultar el día."}), 500

    @app.route("/api/asistencia/pendientes", methods=["GET"])
    def asistencia_pendientes():
        """
        Lo que está esperando a que alguien lo resuelva. Es un conteo barato,
        pensado para consultarse cada minuto desde la pantalla web.

        Hace falta porque el circuito quedaba abierto: el trabajador pide su
        permiso de pie frente al celular de la caseta, Recursos Humanos está
        en otra oficina, y nadie le avisa. El permiso se queda ahí y el
        trabajador se va sin respuesta (o se va igual, que es peor).

        Devuelve, además del número, el caso más antiguo de cada cosa: un "3
        pendientes" no mueve a nadie, pero "la más antigua lleva 2 días
        esperando" sí.
        """
        yo = usuario_web()
        if yo is None:
            return jsonify({"success": False, "error": "Sesión expirada. Inicia sesión nuevamente."}), 401
        if not _puede_sup(yo, reglas()):
            return sin_permiso()
        if not asegurar_tablas():
            return jsonify({"success": False, "error": "El servidor no tiene listas las tablas."}), 503
        try:
            ahora = ahora_lima()
            hoy = ahora.date()
            clave = (request.args.get("area") or "").strip().lower()
            if clave and not _puede_area(yo, clave):
                return sin_permiso()
            ca = cfg_area(clave)
            permitidas = areas_de(ca) if ca is not None else _nombres_areas_permitidas(yo)

            def del_area(ids):
                """Filtra por área. Sin área pedida, pasan todos."""
                if permitidas is None or not ids:
                    return set(ids or ())
                buenos = set()
                try:
                    for e in Empleado.query.filter(Empleado.id_empleado.in_(sorted(ids))).all():
                        if str(getattr(e, "area", "") or "").strip().upper() in permitidas:
                            buenos.add(int(e.id_empleado))
                except Exception:
                    db.session.rollback()
                    return set(ids)
                return buenos

            # --- permisos esperando respuesta --------------------------------
            # Se mira un mes atrás: más viejo que eso ya no es "pendiente",
            # es basura que alguien tiene que limpiar.
            desde = datetime.combine(hoy - timedelta(days=30), hora_t(0, 0))
            try:
                pers = (Permiso.query
                        .filter(Permiso.estado == "SOLICITADO", Permiso.desde >= desde)
                        .order_by(Permiso.solicitado_el.asc()).all())
            except Exception:
                db.session.rollback()
                pers = []
            buenos = del_area({int(p.id_empleado) for p in pers})
            pers = [p for p in pers if int(p.id_empleado) in buenos]

            mas_viejo = None
            horas_esperando = 0
            if pers:
                p0 = pers[0]
                cuando = p0.solicitado_el or p0.desde
                horas_esperando = max(0, int(minutos_entre(cuando, ahora) / 60))
                e0 = Empleado.query.get(p0.id_empleado)
                mas_viejo = {
                    "id_permiso": int(p0.id),
                    "nombre": ("%s %s" % (getattr(e0, "nombres", "") or "",
                                          getattr(e0, "apellidos", "") or "")).strip() or "—",
                    "tipo": p0.tipo,
                    "nombre_tipo": NOMBRE_PERMISO.get(p0.tipo, p0.tipo),
                    "desde": p0.desde.strftime("%d/%m %H:%M") if p0.desde else None,
                    "origen": p0.origen,
                    "horas_esperando": horas_esperando,
                    "texto_espera": texto_minutos(
                        minutos_entre(cuando, ahora)) if cuando else None,
                }

            # --- sobretiempo que nadie ratifica ------------------------------
            try:
                extras = (BancoHoras.query
                          .filter(BancoHoras.estado == "PENDIENTE",
                                  BancoHoras.tipo == "SOBRETIEMPO",
                                  BancoHoras.minutos > 0,
                                  BancoHoras.fecha >= hoy - timedelta(days=60)).all())
            except Exception:
                db.session.rollback()
                extras = []
            buenos = del_area({int(x.id_empleado) for x in extras})
            extras = [x for x in extras if int(x.id_empleado) in buenos]
            minutos_extras = sum(int(x.minutos or 0) for x in extras)

            # --- dias que el sistema pide revisar ----------------------------
            try:
                dias = (JornadaDia.query
                        .filter(JornadaDia.requiere_revision.is_(True),
                                JornadaDia.confirmado_el.is_(None),
                                JornadaDia.fecha >= hoy - timedelta(days=30)).all())
            except Exception:
                db.session.rollback()
                dias = []
            buenos = del_area({int(x.id_empleado) for x in dias})
            dias = [x for x in dias if int(x.id_empleado) in buenos]

            # --- deudas que ya se pasaron del plazo --------------------------
            vencidas = 0
            minutos_vencidos = 0
            try:
                con_deuda = {int(x.id_empleado) for x in
                             BancoHoras.query.filter(BancoHoras.tipo == "DEUDA").all()}
            except Exception:
                db.session.rollback()
                con_deuda = set()
            for i in sorted(del_area(con_deuda)):
                dd = saldo_detalle(i, hoy)
                if dd["debe_minutos"] and dd["vencida"]:
                    vencidas += 1
                    minutos_vencidos += dd["debe_minutos"]

            total = len(pers) + len(extras) + len(dias) + vencidas
            return jsonify({
                "success": True,
                "total": total,
                "permisos": len(pers),
                "sobretiempo": len(extras),
                "sobretiempo_minutos": minutos_extras,
                "sobretiempo_texto": texto_minutos(minutos_extras),
                "dias_por_revisar": len(dias),
                "deudas_vencidas": vencidas,
                "deuda_vencida_minutos": minutos_vencidos,
                "deuda_vencida_texto": texto_minutos(minutos_vencidos),
                "permiso_mas_viejo": mas_viejo,
                # Lo que se le dice a quien abre la pantalla, ya armado.
                "aviso": (
                    None if not pers else
                    ("%d trabajador(es) esperan tu respuesta a un permiso. "
                     "El más antiguo lleva %s esperando."
                     % (len(pers), texto_minutos(horas_esperando * 60)))
                    if horas_esperando >= 1 else
                    ("%d trabajador(es) esperan tu respuesta a un permiso."
                     % len(pers))
                ),
            }), 200
        except Exception:
            db.session.rollback()
            log.error("Asistencia: error contando pendientes:\n%s", traceback.format_exc())
            return jsonify({"success": False, "error": "No se pudo contar lo pendiente."}), 500

    @app.route("/api/asistencia/deudas", methods=["GET"])
    def asistencia_deudas():
        """
        Quien debe tiempo. Es la pantalla del cierre de planilla: aqui se ve
        quien se fue a cuenta de horas y no las repuso.

        Un trabajador aparece aqui solo si su saldo esta en ROJO hoy. Si se
        llevo una hora el martes y el jueves se quedo una hora de mas, su
        saldo volvio a cero y no sale en esta lista: ya la repuso. Esa es la
        gracia de que la deuda y el sobretiempo vivan en la misma cuenta.
        """
        yo = usuario_web()
        if yo is None:
            return jsonify({"success": False, "error": "Sesión expirada. Inicia sesión nuevamente."}), 401
        if not _puede_sup(yo, reglas()):
            return sin_permiso()
        if not asegurar_tablas():
            return jsonify({"success": False, "error": "El servidor no tiene listas las tablas."}), 503
        try:
            hoy = ahora_lima().date()
            clave = (request.args.get("area") or "").strip().lower()
            if clave and not _puede_area(yo, clave):
                return sin_permiso()
            ca = cfg_area(clave)
            permitidas = areas_de(ca) if ca is not None else _nombres_areas_permitidas(yo)

            # Solo hay que mirar a quien alguna vez se fue a cuenta.
            try:
                filas = BancoHoras.query.filter(BancoHoras.tipo == "DEUDA").all()
            except Exception:
                db.session.rollback()
                filas = []
            ids = sorted({int(f.id_empleado) for f in filas})
            if not ids:
                return jsonify({"success": True, "deudores": [], "total": 0,
                                "minutos": 0, "texto": texto_minutos(0)}), 200

            netos = saldos_de(ids, hoy)
            try:
                gente = {int(e.id_empleado): e for e in
                         Empleado.query.filter(Empleado.id_empleado.in_(ids)).all()}
            except Exception:
                db.session.rollback()
                gente = {}

            plazo = int(reglas().get("DEUDA_PLAZO_DIAS") or 0)
            deudores = []
            for i in ids:
                neto, primera_fecha, _activas = deuda_activa_de(i, hoy)
                debe = max(0, -neto)
                if not debe:
                    continue                     # ya la repuso: no es deudor
                e = gente.get(i)
                if permitidas is not None:
                    if e is None or str(getattr(e, "area", "") or "").strip().upper() not in permitidas:
                        continue
                vence = (primera_fecha + timedelta(days=plazo)) if (plazo and primera_fecha) else None
                deudores.append({
                    "id_empleado": i,
                    "nombre": ("%s %s" % (getattr(e, "nombres", "") or "",
                                          getattr(e, "apellidos", "") or "")).strip() or "—",
                    "area": getattr(e, "area", None),
                    "debe_minutos": debe,
                    "debe_texto": texto_minutos(debe),
                    "desde": primera_fecha.strftime("%Y-%m-%d") if primera_fecha else None,
                    "vence_el": vence.strftime("%Y-%m-%d") if vence else None,
                    "dias_para_reponer": (vence - hoy).days if vence else None,
                    "vencida": bool(vence and vence < hoy),
                })
            # Primero los que ya se pasaron del plazo, y de esos el que mas debe.
            deudores.sort(key=lambda d: (not d["vencida"], -d["debe_minutos"]))
            total = sum(d["debe_minutos"] for d in deudores)
            return jsonify({
                "success": True,
                "deudores": deudores,
                "total": len(deudores),
                "vencidas": sum(1 for d in deudores if d["vencida"]),
                "minutos": total,
                "texto": texto_minutos(total),
            }), 200
        except Exception:
            db.session.rollback()
            log.error("Asistencia: error listando deudas:\n%s", traceback.format_exc())
            return jsonify({"success": False, "error": "No se pudo listar las deudas."}), 500

    @app.route("/api/asistencia/saldar_deuda", methods=["POST"])
    def asistencia_saldar_deuda():
        """
        Cerrar la deuda de un trabajador, de una de dos maneras:

          descontar -> se le descuenta de la planilla. Los permisos que la
                       originaron quedan marcados SIN GOCE, y la deuda sale
                       del banco porque ya se cobro (en plata, no en tiempo).
          perdonar  -> se le condona. Sale del banco y los permisos quedan
                       con goce.

        En los dos casos entra un AJUSTE positivo con la nota de quien y por
        que. El saldo no se edita a mano nunca: se le agrega el movimiento,
        y asi siempre se puede reconstruir de donde salio cada minuto.

        LO QUE ESTO NO HACE: no calcula plata. Este sistema escribe una
        LETRA por dia en la planilla, no minutos. Para un dia entero sin
        goce existe la letra LSG; para unas horas sueltas no hay letra, asi
        que los minutos quedan informados aqui y los aplica quien corre la
        planilla.
        """
        yo = usuario_web()
        if yo is None:
            return jsonify({"success": False, "error": "Sesión expirada. Inicia sesión nuevamente."}), 401
        if not _puede_sup(yo, reglas(), "gestionar"):
            return sin_permiso()
        if not asegurar_tablas():
            return jsonify({"success": False, "error": "El servidor no tiene listas las tablas."}), 503
        try:
            datos = request.get_json(silent=True) or {}
            emp = Empleado.query.get(int(datos.get("id_empleado") or 0))
            if emp is None:
                return jsonify({"success": False, "error": "No se encontró al empleado."}), 404
            if not _puede_empleado(yo, emp):
                return sin_permiso()
            como = str(datos.get("como") or "").strip().lower()
            if como not in ("descontar", "perdonar"):
                return jsonify({"success": False,
                                "error": "Di qué hacer con la deuda: descontar o perdonar."}), 400

            ahora = ahora_lima()
            neto_act, _primera_act, deudas_activas = deuda_activa_de(emp.id_empleado, ahora.date())
            debe = max(0, -neto_act)
            if not debe:
                return jsonify({"success": False,
                                "error": "Este trabajador no debe horas."}), 400
            pedido = int(datos.get("minutos") or 0)
            minutos = min(pedido, debe) if pedido > 0 else debe

            nota = str(datos.get("nota") or "").strip()[:200]
            permisos_tocados = []
            if como == "descontar":
                # Solo se marcan SIN GOCE los permisos que pertenecen a la deuda
                # VIGENTE (no deudas históricas ya repuestas), y en proporción
                # FIFO hasta cubrir los minutos que se están descontando.
                tocados = []
                restante = minutos
                for d in deudas_activas:
                    if restante <= 0:
                        break
                    monto_d = -int(d.minutos or 0)
                    if d.id_permiso:
                        pp = Permiso.query.get(d.id_permiso)
                        if pp is not None and pp.con_goce:
                            pp.con_goce = False
                            if pp.tipo == "DIA_COMPLETO":
                                pp.estado_planilla = "LSG"
                            tocados.append(int(pp.id))
                            permisos_tocados.append(pp)
                    restante -= max(0, monto_d)
                texto = ("Descontado de planilla por %s%s"
                         % (yo.user, (": " + nota) if nota else ""))
            else:
                tocados = []
                texto = ("Condonado por %s%s" % (yo.user, (": " + nota) if nota else ""))

            db.session.add(BancoHoras(
                id_empleado=emp.id_empleado, fecha=ahora.date(), minutos=minutos,
                tipo="AJUSTE", estado="RATIFICADO", vence=None,
                registrado_por=yo.id_usuario, registrado_el=ahora,
                ratificado_por=yo.id_usuario, ratificado_el=ahora,
                nota=texto[:255]))
            db.session.flush()
            if permisos_tocados:
                c = reglas()
                fechas_recalc = set()
                for pp in permisos_tocados:
                    f_dia = pp.desde.date()
                    ultimo = pp.hasta.date()
                    if (ultimo - f_dia).days <= 31:
                        while f_dia <= ultimo:
                            fechas_recalc.add(f_dia)
                            f_dia = f_dia + timedelta(days=1)
                for f_dia in sorted(fechas_recalc):
                    recalcular_dia(emp, f_dia, c)
            db.session.commit()

            log.info("[ASISTENCIA] %s %s %s min de deuda del empleado %s",
                     yo.user, como, minutos, emp.id_empleado)
            nuevo = saldo_detalle(emp.id_empleado)
            return jsonify({
                "success": True,
                "minutos": minutos,
                "texto": texto_minutos(minutos),
                "permisos_sin_goce": tocados,
                "saldo": nuevo,
                "mensaje": (("Se le descuentan %s de planilla." if como == "descontar"
                             else "Se le condonan %s.") % texto_minutos(minutos)),
            }), 200
        except (TypeError, ValueError):
            db.session.rollback()
            return jsonify({"success": False, "error": "Datos no válidos."}), 400
        except Exception:
            db.session.rollback()
            log.error("Asistencia: error saldando deuda:\n%s", traceback.format_exc())
            return jsonify({"success": False, "error": "No se pudo guardar."}), 500

    @app.route("/api/asistencia/ratificar_sobretiempo", methods=["POST"])
    def asistencia_ratificar_sobretiempo():
        """
        El supervisor confirma (o no) el sobretiempo. Si no lo confirma, NO se
        borra: queda rechazado y a la vista, porque si hubo trabajo efectivo el
        tema se resuelve con el trabajador, no haciéndolo desaparecer.
        """
        yo = usuario_web()
        if yo is None:
            return jsonify({"success": False, "error": "Sesión expirada. Inicia sesión nuevamente."}), 401
        if not _puede_sup(yo, reglas(), "gestionar"):
            return sin_permiso()
        if not asegurar_tablas():
            return jsonify({"success": False, "error": "El servidor no tiene listas las tablas."}), 503
        try:
            datos = request.get_json(silent=True) or {}
            fila = BancoHoras.query.get(int(datos.get("id") or 0))
            if fila is None:
                return jsonify({"success": False, "error": "No se encontró ese sobretiempo."}), 404
            emp = Empleado.query.get(fila.id_empleado)
            if not _puede_empleado(yo, emp):
                return sin_permiso()
            if fila.tipo != "SOBRETIEMPO":
                return jsonify({"success": False,
                                "error": "Solo se pueden ratificar o rechazar registros de sobretiempo."}), 400
            if fila.estado != "PENDIENTE":
                return jsonify({"success": False,
                                "error": "Ese sobretiempo ya fue resuelto anteriormente."}), 409
            aprueba = bool(datos.get("aprueba", True))
            fila.estado = "RATIFICADO" if aprueba else "RECHAZADO"
            fila.ratificado_por = yo.id_usuario
            fila.ratificado_el = ahora_lima()
            if datos.get("nota"):
                fila.nota = str(datos.get("nota"))[:255]
            db.session.flush()
            emp = Empleado.query.get(fila.id_empleado)
            if emp is not None and fila.fecha is not None:
                recalcular_dia(emp, fila.fecha, reglas())
            db.session.commit()
            log.info("[ASISTENCIA] %s %s sobretiempo %s del empleado %s", yo.user,
                     "ratificó" if aprueba else "rechazó", fila.id, fila.id_empleado)
            return jsonify({"success": True, "estado": fila.estado,
                            "saldo_minutos": saldo_minutos(fila.id_empleado)}), 200
        except (TypeError, ValueError):
            return jsonify({"success": False, "error": "Datos no válidos."}), 400
        except Exception:
            db.session.rollback()
            log.error("Asistencia: error ratificando sobretiempo:\n%s", traceback.format_exc())
            return jsonify({"success": False, "error": "No se pudo guardar."}), 500

    @app.route("/api/asistencia/marcar_por_tercero", methods=["POST"])
    def asistencia_marcar_por_tercero():
        """
        Para cuando al trabajador se le quedó o se le descargó el celular.
        Queda registrado como marcación de tercero, con quién la hizo y por qué:
        visible, nunca disfrazada de marcación propia.
        """
        yo = usuario_web()
        if yo is None:
            return jsonify({"success": False, "error": "Sesión expirada. Inicia sesión nuevamente."}), 401
        if not _puede_sup(yo, reglas(), "gestionar"):
            return sin_permiso()
        if not asegurar_tablas():
            return jsonify({"success": False, "error": "El servidor no tiene listas las tablas."}), 503
        try:
            datos = request.get_json(silent=True) or {}
            emp = Empleado.query.get(int(datos.get("id_empleado") or 0))
            if emp is None:
                return jsonify({"success": False, "error": "No se encontró al empleado."}), 404
            if not _puede_empleado(yo, emp):
                return sin_permiso()
            tipo = str(datos.get("tipo") or "").strip().upper()
            if tipo not in TIPOS:
                return jsonify({"success": False, "error": "Tipo de marcación no válido."}), 400
            fecha_hora = parse_fecha_hora(datos.get("fecha_hora")) or ahora_lima()
            motivo = str(datos.get("motivo") or "").strip()
            if not motivo:
                return jsonify({"success": False, "error": "Escribe el motivo: queda en el registro."}), 400

            fecha = fecha_hora.date()
            ok, mensaje = validar_orden(tipo, [m.tipo for m in marcaciones_de(emp.id_empleado, fecha)])
            if not ok:
                return jsonify({"success": False, "error": mensaje}), 409

            c = reglas()
            fila = Marcacion(
                id_empleado=emp.id_empleado, id_usuario=None, area=emp.area, fecha=fecha,
                tipo=tipo, fecha_hora=fecha_hora.replace(microsecond=0), recibido=ahora_lima(),
                diferida=False, metodo=("MANUAL_RRHH" if datos.get("rrhh") else "TERCERO"),
                banderas="por_tercero", nota=motivo[:255],
                registrado_por=yo.id_usuario, anulada=False)
            db.session.add(fila)
            db.session.flush()
            j = recalcular_dia(emp, fecha, c)
            sincronizar_planilla_auto(emp, fecha, j)
            if tipo == "SALIDA" and j.minutos_sobretiempo:
                anotar_sobretiempo(emp, fecha, j.minutos_sobretiempo, fila.id, c)
            db.session.commit()
            log.warning("[ASISTENCIA] %s marcó %s por el empleado %s (%s)",
                        yo.user, tipo, emp.id_empleado, motivo)
            return jsonify({"success": True, "marcacion": marcacion_a_dict(fila, con_evidencia=True),
                            "jornada": jornada_a_dict(j)}), 200
        except (TypeError, ValueError):
            return jsonify({"success": False, "error": "Datos no válidos."}), 400
        except Exception:
            db.session.rollback()
            log.error("Asistencia: error marcando por tercero:\n%s", traceback.format_exc())
            return jsonify({"success": False, "error": "No se pudo registrar la marcación."}), 500

    @app.route("/api/asistencia/anular_marcacion", methods=["POST"])
    def asistencia_anular_marcacion():
        """Una marcación nunca se borra: se anula, con autor y motivo."""
        yo = usuario_web()
        if yo is None:
            return jsonify({"success": False, "error": "Sesión expirada. Inicia sesión nuevamente."}), 401
        if not _puede_sup(yo, reglas(), "gestionar"):
            return sin_permiso()
        if not asegurar_tablas():
            return jsonify({"success": False, "error": "El servidor no tiene listas las tablas."}), 503
        try:
            datos = request.get_json(silent=True) or {}
            fila = Marcacion.query.get(int(datos.get("id") or 0))
            if fila is None:
                return jsonify({"success": False, "error": "No se encontró la marcación."}), 404
            emp = Empleado.query.get(fila.id_empleado)
            if not _puede_empleado(yo, emp):
                return sin_permiso()
            motivo = str(datos.get("motivo") or "").strip()
            if not motivo:
                return jsonify({"success": False, "error": "Escribe el motivo de la anulación."}), 400
            fila.anulada = True
            fila.anulada_por = yo.id_usuario
            fila.anulada_el = ahora_lima()
            fila.anulada_motivo = motivo[:255]
            db.session.flush()
            c = reglas()
            emp = Empleado.query.get(fila.id_empleado)
            j = recalcular_dia(emp, fila.fecha, c) if emp else None
            if emp is not None and j is not None:
                sincronizar_sobretiempo(emp, fila.fecha, j, c,
                                        quien_id=yo.id_usuario, id_marcacion=fila.id)
                j = recalcular_dia(emp, fila.fecha, c)
                sincronizar_planilla_auto(emp, fila.fecha, j)
            db.session.commit()
            log.warning("[ASISTENCIA] %s anuló la marcación %s (%s)", yo.user, fila.id, motivo)
            return jsonify({"success": True, "jornada": jornada_a_dict(j)}), 200
        except (TypeError, ValueError):
            return jsonify({"success": False, "error": "Datos no válidos."}), 400
        except Exception:
            db.session.rollback()
            log.error("Asistencia: error anulando marcación:\n%s", traceback.format_exc())
            return jsonify({"success": False, "error": "No se pudo anular."}), 500

    @app.route("/api/asistencia/permisos", methods=["GET"])
    def asistencia_permisos():
        """
        Los permisos que RRHH tiene que resolver. Por defecto los SOLICITADOS,
        que son los que esperan respuesta; con ?estado=TODOS salen todos.
        """
        yo = usuario_web()
        if yo is None:
            return jsonify({"success": False, "error": "Sesión expirada. Inicia sesión nuevamente."}), 401
        if not _puede_sup(yo, reglas()):
            return sin_permiso()
        if not asegurar_tablas():
            return jsonify({"success": False, "error": "El servidor no tiene listas las tablas."}), 503
        try:
            c = reglas()
            hoy = ahora_lima().date()
            estado = (request.args.get("estado") or "SOLICITADO").strip().upper()
            desde = parse_fecha(request.args.get("desde")) or (hoy - timedelta(days=30))
            hasta = parse_fecha(request.args.get("hasta")) or (hoy + timedelta(days=30))
            clave = (request.args.get("area") or "").strip().lower()
            if clave and not _puede_area(yo, clave):
                return sin_permiso()
            ca = cfg_area(clave)
            permitidas = areas_de(ca) if ca is not None else _nombres_areas_permitidas(yo)

            q = Permiso.query.filter(Permiso.desde >= datetime.combine(desde, hora_t(0, 0)),
                                     Permiso.desde <= datetime.combine(hasta, hora_t(23, 59, 59)))
            if estado and estado != "TODOS":
                q = q.filter(Permiso.estado == estado)
            filas = q.order_by(Permiso.desde.desc(), Permiso.id.desc()).limit(500).all()

            ids = sorted({f.id_empleado for f in filas})
            empleados = {}
            if ids:
                try:
                    for e in Empleado.query.filter(Empleado.id_empleado.in_(ids)).all():
                        empleados[e.id_empleado] = e
                except Exception:
                    db.session.rollback()
            if permitidas is not None:
                filas = [f for f in filas
                         if str(getattr(empleados.get(f.id_empleado), "area", "") or "").strip().upper()
                         in permitidas]
            saldos = saldos_de([f.id_empleado for f in filas], hoy)

            salida = []
            for f in filas:
                e = empleados.get(f.id_empleado)
                d = permiso_a_dict(f)
                saldo = saldos.get(f.id_empleado, 0)
                d["nombre"] = ("%s %s" % (getattr(e, "apellidos", "") or "",
                                          getattr(e, "nombres", "") or "")).strip()
                d["area"] = getattr(e, "area", None)
                d["cargo"] = getattr(e, "cargo", None)
                det = saldo_detalle(f.id_empleado, hoy)
                d["saldo_minutos"] = saldo
                d["saldo_texto"] = texto_minutos(saldo)
                d["debe_minutos"] = det["debe_minutos"]
                d["debe_texto"] = det["debe_texto"]
                d["deuda_vencida"] = det["vencida"]
                d["deuda_vence_el"] = det["vence_el"]
                d["opciones"] = opciones_salida_temprana(
                    saldo, d["minutos"], c,
                    debe_minutos=det["debe_minutos"], deuda_vencida=det["vencida"])
                salida.append(d)

            return jsonify({"success": True, "estado": estado,
                            "desde": desde.strftime("%Y-%m-%d"),
                            "hasta": hasta.strftime("%Y-%m-%d"),
                            "permisos": salida}), 200
        except Exception:
            db.session.rollback()
            log.error("Asistencia: error listando permisos:\n%s", traceback.format_exc())
            return jsonify({"success": False, "error": "No se pudieron consultar los permisos."}), 500

    @app.route("/api/asistencia/resolver_permiso", methods=["POST"])
    def asistencia_resolver_permiso():
        """
        RRHH aprueba o rechaza un permiso. Si decide compensarlo con el saldo de
        horas del trabajador, el descuento entra al banco como un movimiento
        negativo: no se edita el saldo a mano, se le agrega el movimiento, y así
        queda de dónde salió cada minuto.
        """
        yo = usuario_web()
        if yo is None:
            return jsonify({"success": False, "error": "Sesión expirada. Inicia sesión nuevamente."}), 401
        if not _puede_sup(yo, reglas(), "gestionar"):
            return sin_permiso()
        if not asegurar_tablas():
            return jsonify({"success": False, "error": "El servidor no tiene listas las tablas."}), 503
        try:
            datos = request.get_json(silent=True) or {}
            pp = Permiso.query.get(int(datos.get("id") or 0))
            if pp is None:
                return jsonify({"success": False, "error": "No se encontró ese permiso."}), 404

            c = reglas()
            ahora = ahora_lima()
            aprueba = bool(datos.get("aprueba", True))
            respuesta = str(datos.get("respuesta") or "").strip()[:255]
            pedidos = minutos_entre(pp.desde, pp.hasta)
            antes = int(pp.minutos_compensados or 0)
            emp = Empleado.query.get(pp.id_empleado)
            if not _puede_empleado(yo, emp):
                return sin_permiso()

            # Las cuatro salidas cuando el saldo no alcanza. Antes habia una
            # sola, y era la mas cara: se aprobaba y el tiempo salia gratis.
            #   compensar : usa el saldo que tiene; lo que sobre, con goce
            #   deber     : usa el saldo y el resto queda DEBIENDO (lo repone
            #               con horas extras)
            #   sin_goce  : usa el saldo y el resto se le descuenta
            #   con_goce  : no toca el saldo y se le regala (lo de antes)
            como = str(datos.get("como") or "").strip().lower()
            if not como:
                como = "compensar" if datos.get("compensar") else "con_goce"
            if como not in ("compensar", "deber", "sin_goce", "con_goce"):
                return jsonify({"success": False,
                                "error": ("No se entiende que hacer con este permiso. "
                                          "Usa: compensar, deber, sin_goce o con_goce.")}), 400
            quiere_compensar = como != "con_goce"

            if aprueba:
                saldo = saldo_minutos(pp.id_empleado)
                # Lo ya compensado por este permiso no se le vuelve a cobrar,
                # y la deuda anterior de ESTE permiso tampoco cuenta contra el
                # tope: se borra abajo y se vuelve a anotar.
                saldo = saldo + deuda_de_permiso(pp.id)
                compensables = max(0, min(saldo + antes, pedidos)) if quiere_compensar else 0
                diferencia = compensables - antes
                if diferencia > 0:
                    db.session.add(BancoHoras(
                        id_empleado=pp.id_empleado, fecha=pp.desde.date(), minutos=-diferencia,
                        tipo="COMPENSACION", estado="RATIFICADO", id_permiso=pp.id,
                        registrado_por=yo.id_usuario, registrado_el=ahora,
                        ratificado_por=yo.id_usuario, ratificado_el=ahora,
                        nota="Permiso compensado con su saldo de horas"))
                elif diferencia < 0:
                    db.session.add(BancoHoras(
                        id_empleado=pp.id_empleado, fecha=pp.desde.date(), minutos=-diferencia,
                        tipo="AJUSTE", estado="RATIFICADO", id_permiso=pp.id,
                        registrado_por=yo.id_usuario, registrado_el=ahora,
                        ratificado_por=yo.id_usuario, ratificado_el=ahora,
                        nota="Devolución: se redujo la compensación de este permiso"))
                # Lo que el saldo no cubrio. Aqui se decide si se regala,
                # si queda debiendo o si se descuenta.
                borrar_deuda_de_permiso(pp.id)
                resto = max(0, pedidos - compensables)
                pp.con_goce = True
                deuda = 0
                if resto and como == "deber":
                    sepuede, porque = puede_deber(pp.id_empleado, resto, c)
                    if not sepuede:
                        db.session.rollback()
                        return jsonify({"success": False, "error": porque}), 400
                    anotar_deuda(pp.id_empleado, resto, pp, yo.id_usuario,
                                 nota="Permiso aprobado a cuenta: queda debiendo este tiempo")
                    deuda = resto
                elif resto and como == "sin_goce":
                    pp.con_goce = False

                pp.estado = "APROBADO"
                pp.minutos_compensados = compensables
                if compensables and compensables >= pedidos:
                    pp.estado_planilla = "DC"
                elif not pp.con_goce and pp.tipo == "DIA_COMPLETO":
                    # Un dia entero sin goce SI cabe en una letra de planilla.
                    # Unas horas sueltas no: la planilla lleva una letra por
                    # dia, no minutos. Esas se informan en la pantalla de
                    # deudas y las aplica quien corre la planilla.
                    pp.estado_planilla = "LSG"
                else:
                    pp.estado_planilla = None
                if respuesta:
                    pp.respuesta = respuesta
                elif deuda:
                    pp.respuesta = ("Aprobado a cuenta: quedas debiendo %s. Reponlas con "
                                    "horas extras." % texto_minutos(deuda))
                elif not pp.con_goce:
                    pp.respuesta = ("Aprobado, pero sin goce: se te descuentan %s."
                                    % texto_minutos(resto))
                elif compensables:
                    pp.respuesta = "Compensado con tu saldo de horas"
                else:
                    pp.respuesta = "Permiso aprobado"
            else:
                if antes > 0:
                    # Se rechaza algo que ya estaba compensado: se le devuelven los minutos
                    db.session.add(BancoHoras(
                        id_empleado=pp.id_empleado, fecha=pp.desde.date(), minutos=antes,
                        tipo="AJUSTE", estado="RATIFICADO", id_permiso=pp.id,
                        registrado_por=yo.id_usuario, registrado_el=ahora,
                        ratificado_por=yo.id_usuario, ratificado_el=ahora,
                        nota="Devolución: el permiso quedó rechazado"))
                # Rechazado es rechazado: no se fue, no debe nada.
                borrar_deuda_de_permiso(pp.id)
                pp.estado = "RECHAZADO"
                pp.minutos_compensados = 0
                pp.estado_planilla = None
                pp.con_goce = True
                pp.respuesta = respuesta or "Permiso rechazado"
            pp.resuelto_por = yo.id_usuario
            pp.resuelto_el = ahora
            db.session.flush()

            # El permiso cambia la tardanza y la salida temprana de esos días
            jornadas = {}
            if emp is not None:
                fecha = pp.desde.date()
                ultimo = pp.hasta.date()
                while fecha <= ultimo and (ultimo - pp.desde.date()).days <= 31:
                    j = recalcular_dia(emp, fecha, c)
                    sincronizar_planilla_auto(emp, fecha, j)
                    jornadas[fecha.strftime("%Y-%m-%d")] = jornada_a_dict(j)
                    fecha = fecha + timedelta(days=1)
            db.session.commit()

            log.info("[ASISTENCIA] %s %s el permiso %s del empleado %s (compensado %s min)",
                     yo.user, "aprobó" if aprueba else "rechazó", pp.id, pp.id_empleado,
                     pp.minutos_compensados)
            det = saldo_detalle(pp.id_empleado)
            return jsonify({"success": True, "permiso": permiso_a_dict(pp),
                            "jornadas": jornadas,
                            "saldo_minutos": det["saldo_minutos"],
                            "saldo_texto": texto_minutos(det["saldo_minutos"]),
                            "saldo": det}), 200
        except (TypeError, ValueError):
            db.session.rollback()
            return jsonify({"success": False, "error": "Datos no válidos."}), 400
        except Exception:
            db.session.rollback()
            log.error("Asistencia: error resolviendo permiso:\n%s", traceback.format_exc())
            return jsonify({"success": False, "error": "No se pudo guardar."}), 500

    @app.route("/api/asistencia/confirmar_dia", methods=["POST"])
    def asistencia_confirmar_dia():
        """
        El paso que une las dos mitades: el supervisor confirma la letra del día y,
        si quiere, la pasa a la tabla de planilla de su área.

        Respeta el cierre del periodo 26->25 igual que la pantalla de siempre, y
        no toca pasajes, ruta ni viáticos: esos los sigue llenando esa pantalla,
        que ya tiene sus reglas.
        """
        yo = usuario_web()
        if yo is None:
            return jsonify({"success": False, "error": "Sesión expirada. Inicia sesión nuevamente."}), 401
        if not _puede_sup(yo, reglas(), "gestionar"):
            return sin_permiso()
        if not asegurar_tablas():
            return jsonify({"success": False, "error": "El servidor no tiene listas las tablas."}), 503
        try:
            datos = request.get_json(silent=True) or {}
            emp = Empleado.query.get(int(datos.get("id_empleado") or 0))
            if emp is None:
                return jsonify({"success": False, "error": "No se encontró al empleado."}), 404
            if not _puede_empleado(yo, emp):
                return sin_permiso()
            fecha = parse_fecha(datos.get("fecha"))
            if fecha is None:
                return jsonify({"success": False, "error": "Falta la fecha."}), 400

            letra = str(datos.get("letra") or "").strip().upper()
            if letra and letra not in LETRAS_VALIDAS:
                return jsonify({"success": False, "error": "Esa letra no está en la leyenda."}), 400
            justificacion = str(datos.get("justificacion") or "").strip()
            a_planilla = bool(datos.get("a_planilla"))
            if a_planilla and not letra:
                return jsonify({"success": False,
                                "error": "Elige la letra antes de pasarla a la planilla."}), 400

            c = reglas()
            j = recalcular_dia(emp, fecha, c)
            j.estado_final = letra or None
            j.confirmado_por = yo.id_usuario
            j.confirmado_el = ahora_lima()

            escrito = None
            if a_planilla:
                if not areas:
                    db.session.rollback()
                    return jsonify({"success": False,
                                    "error": "Este servidor no tiene conectadas las tablas de planilla."}), 503
                clave_dest = (str(datos.get("area") or "").strip().lower() or None)
                ca = cfg_area(clave_dest)
                if ca is None:
                    suya = str(emp.area or "").strip().upper()
                    for clave_k, posible in areas.items():
                        if suya in areas_de(posible):
                            ca = posible
                            clave_dest = clave_k
                            break
                if ca is None:
                    db.session.rollback()
                    return jsonify({"success": False,
                                    "error": "No se pudo saber a qué área de planilla pertenece "
                                             "este empleado. Elige el área arriba."}), 400
                if clave_dest and not _puede_area(yo, clave_dest):
                    db.session.rollback()
                    return sin_permiso()

                if bloqueo_periodo is not None:
                    aviso = bloqueo_periodo({fecha})
                    if aviso:
                        db.session.rollback()
                        return jsonify({"success": False, "bloqueado": True, "message": aviso,
                                        "error": aviso}), 403

                choque = conflicto_otra_area(ca, emp.id_empleado, fecha)
                if choque:
                    db.session.rollback()
                    return jsonify({"success": False,
                                    "error": ("Este empleado ya tiene asistencia ese día en otra área (%s). "
                                              "Quítala de ahí primero." % choque)}), 409

                fila = escribir_planilla(ca, emp, fecha, letra, justificacion or None)
                if fila is None:
                    db.session.rollback()
                    return jsonify({"success": False, "error": "No se pudo escribir en la planilla."}), 500
                escrito = {"area": ca.get("nombre"), "estado": letra,
                           "tabla": ca["modelo"].__tablename__}

            db.session.commit()
            log.info("[ASISTENCIA] %s confirmó %s para el empleado %s el %s%s", yo.user,
                     letra or "(sin letra)", emp.id_empleado, fecha,
                     " y la pasó a planilla" if escrito else "")
            return jsonify({"success": True, "jornada": jornada_a_dict(j),
                            "planilla": escrito}), 200
        except (TypeError, ValueError):
            db.session.rollback()
            return jsonify({"success": False, "error": "Datos no válidos."}), 400
        except Exception:
            db.session.rollback()
            log.error("Asistencia: error confirmando el día:\n%s", traceback.format_exc())
            return jsonify({"success": False, "error": "No se pudo confirmar el día."}), 500

    @app.route("/api/asistencia/guardar_gastos", methods=["POST"])
    def asistencia_guardar_gastos():
        """
        Registra o actualiza pasajes, viáticos y motivo/ruta directamente desde
        Control de Asistencia (pensado para que RRHH registre movilidad puntual
        de administrativos o ajustes rápidos sin salir de Control de Asistencia).
        """
        yo = usuario_web()
        if yo is None:
            return jsonify({"success": False, "error": "Sesión expirada. Inicia sesión nuevamente."}), 401
        if not _puede_sup(yo, reglas(), "gestionar"):
            return sin_permiso()
        if not asegurar_tablas():
            return jsonify({"success": False, "error": "El servidor no tiene listas las tablas."}), 503
        try:
            datos = request.get_json(silent=True) or {}
            emp = Empleado.query.get(int(datos.get("id_empleado") or 0))
            if emp is None:
                return jsonify({"success": False, "error": "No se encontró al empleado."}), 404
            if not _puede_empleado(yo, emp):
                return sin_permiso()
            fecha = parse_fecha(datos.get("fecha"))
            if fecha is None:
                return jsonify({"success": False, "error": "Falta la fecha."}), 400

            if not areas:
                return jsonify({"success": False, "error": "Este servidor no tiene conectadas las tablas de planilla."}), 503

            clave_dest = (str(datos.get("area") or "").strip().lower() or None)
            ca = resolver_area_planilla(emp, clave_dest)
            if ca is None:
                return jsonify({
                    "success": False,
                    "error": "No se pudo identificar el área de planilla del colaborador. Selecciona un área arriba."
                }), 400

            # Verificar permiso sobre el área destino
            for ck, posible in areas.items():
                if posible is ca:
                    if not _puede_area(yo, ck):
                        return sin_permiso()
                    break

            if bloqueo_periodo is not None:
                aviso = bloqueo_periodo({fecha})
                if aviso:
                    return jsonify({"success": False, "bloqueado": True, "message": aviso, "error": aviso}), 403

            choque = conflicto_otra_area(ca, emp.id_empleado, fecha)
            if choque:
                return jsonify({
                    "success": False,
                    "error": "Este colaborador ya tiene registro ese día en otra área (%s)." % choque
                }), 409

            raw_pas = datos.get("pasajes")
            raw_via = datos.get("viaticos")
            pas_val = num(raw_pas, minimo=0, maximo=9999) if str(raw_pas if raw_pas is not None else "").strip() != "" else 0.0
            via_val = num(raw_via, minimo=0, maximo=9999) if str(raw_via if raw_via is not None else "").strip() != "" else 0.0
            if pas_val is None or via_val is None:
                return jsonify({"success": False, "error": "Los montos de pasajes y viáticos deben ser números válidos (≥ 0)."}), 400
            ruta_txt = str(datos.get("ruta") or "").strip()[:250] or None

            M = ca.get("modelo")
            fila = M.query.filter(M.fec_asist == fecha, M.id_empleado == emp.id_empleado).first()
            if fila is None:
                # Si aún no existe fila en planilla para ese día, usar la letra de la jornada o 'A'
                j_ex = JornadaDia.query.filter_by(id_empleado=emp.id_empleado, fecha=fecha).first()
                letra_base = (j_ex.estado_final or j_ex.estado_sugerido) if j_ex else None
                if not letra_base or letra_base not in LETRAS_VALIDAS:
                    letra_base = "A"
                fila = escribir_planilla(ca, emp, fecha, letra_base)

            # Guardar pasajes respetando tipo de columna (Numeric en empleado_administrativo vs String en otras)
            try:
                col_pas = M.__table__.columns.get("pasajes")
                es_num_pas = col_pas is not None and ("NUMERIC" in str(col_pas.type).upper() or "DECIMAL" in str(col_pas.type).upper() or "FLOAT" in str(col_pas.type).upper())
            except Exception:
                es_num_pas = False

            if es_num_pas:
                fila.pasajes = round(pas_val, 2) if pas_val > 0 else 0.0
            else:
                fila.pasajes = (f"{pas_val:.2f}" if pas_val % 1 else str(int(pas_val))) if pas_val > 0 else None

            fila.viaticos = round(via_val, 2) if via_val > 0 else None
            if hasattr(fila, "ruta"):
                fila.ruta = ruta_txt

            db.session.commit()
            log.info("[ASISTENCIA] %s registró gastos (pasajes=%.2f, viaticos=%.2f) para emp %s el %s",
                     yo.user, pas_val, via_val, emp.id_empleado, fecha)
            return jsonify({
                "success": True,
                "gastos": {
                    "pasajes": round(pas_val, 2),
                    "viaticos": round(via_val, 2),
                    "ruta": ruta_txt or "",
                    "estado": fila.estado,
                }
            }), 200
        except (TypeError, ValueError):
            db.session.rollback()
            return jsonify({"success": False, "error": "Datos no válidos."}), 400
        except Exception:
            db.session.rollback()
            log.error("Asistencia: error guardando pasajes/viáticos:\n%s", traceback.format_exc())
            return jsonify({"success": False, "error": "No se pudieron guardar los pasajes/viáticos."}), 500

    @app.route("/api/asistencia/selfie/<path:ruta>", methods=["GET"])
    def asistencia_ver_selfie(ruta):
        """Sirve una selfie de marcación solo a usuarios autenticados con RBAC y permiso sobre el área."""
        yo = usuario_web()
        if yo is None:
            return jsonify({"success": False, "error": "Sesión expirada. Inicia sesión nuevamente."}), 401
        if not _puede_sup(yo, reglas(), "ver"):
            return sin_permiso()
        if not asegurar_tablas():
            return jsonify({"success": False, "error": "El servidor no tiene listas las tablas."}), 503
        try:
            limpia = str(ruta or "").replace("\\", "/").lstrip("/")
            if limpia.startswith("uploads/asistencia/"):
                limpia = limpia[len("uploads/asistencia/"):]
            partes = [pt for pt in limpia.split("/") if pt]
            if not partes or any(pt in (".", "..") for pt in partes):
                return jsonify({"success": False, "error": "Ruta de imagen no válida."}), 400
            rel_norm = "/".join(partes)
            clave_bd = "uploads/asistencia/" + rel_norm

            marca = Marcacion.query.filter(Marcacion.selfie == clave_bd).first()
            if marca is None:
                return jsonify({"success": False, "error": "Foto no encontrada."}), 404
            emp = Empleado.query.get(marca.id_empleado)
            if not _puede_empleado(yo, emp):
                return sin_permiso()

            archivo = None
            for base in (CARPETA_SELFIES, CARPETA_SELFIES_LEGACY):
                candidato = os.path.abspath(os.path.join(base, *partes))
                if (candidato == base or candidato.startswith(base + os.sep)) and os.path.isfile(candidato):
                    archivo = candidato
                    break
            if archivo is None:
                return jsonify({"success": False, "error": "Archivo de foto no encontrado."}), 404

            resp = send_file(archivo, mimetype="image/jpeg")
            resp.headers["Cache-Control"] = "private, max-age=300"
            return resp
        except Exception:
            db.session.rollback()
            log.error("Asistencia: error sirviendo selfie:\n%s", traceback.format_exc())
            return jsonify({"success": False, "error": "No se pudo cargar la foto."}), 500

    @app.context_processor
    def _contexto_asistencia():
        try:
            return {"puede_asistencia": _puede_sup(usuario_web(), conf)}
        except Exception:
            return {"puede_asistencia": False}

    # ---------------------------------------------- consultas en rango (Gerencia)
    def _min_hora(v):
        h = parse_hora(v)
        return (h.hour * 60 + h.minute) if h else None

    def _min_dt(dt):
        return (dt.hour * 60 + dt.minute) if dt else None

    def asistencia_rango_varios(ids_empleados, desde_date, hasta_date):
        """
        Devuelve la asistencia real (horario programado, marcaciones, jornada
        calculada y permisos aprobados) para un lote de empleados en un rango
        de fechas. Pensado para cruzar Control de Asistencia con Gerencia /
        Digitación en pocas consultas SQL, sin N+1.

        Formato: { id_empleado: { "DD/MM/YYYY": { ... } } }
        """
        ids = sorted({int(x) for x in (ids_empleados or []) if x})
        if not ids or not desde_date or not hasta_date or hasta_date < desde_date:
            return {}
        try:
            emps = {e.id_empleado: e
                    for e in Empleado.query.filter(Empleado.id_empleado.in_(ids)).all()}
            if not emps:
                return {}

            # 1) Fechas del rango en que el sistema de marcación tuvo actividad global
            #    (evita falsas alertas "sin marcación" en meses previos al despliegue)
            fechas_activas = {
                r[0] for r in (db.session.query(Marcacion.fecha)
                               .filter(Marcacion.fecha >= desde_date,
                                       Marcacion.fecha <= hasta_date,
                                       Marcacion.anulada.is_(False))
                               .distinct().all())
                if r and r[0] is not None
            }

            # 2) Marcaciones del lote
            marcas_map = {}
            marcas = (Marcacion.query
                      .filter(Marcacion.id_empleado.in_(ids),
                              Marcacion.fecha >= desde_date,
                              Marcacion.fecha <= hasta_date,
                              Marcacion.anulada.is_(False))
                      .order_by(Marcacion.fecha_hora.asc()).all())
            for m in marcas:
                marcas_map.setdefault((m.id_empleado, m.fecha), []).append(m)

            # 3) Jornadas calculadas
            jornadas_map = {}
            for j in (JornadaDia.query
                      .filter(JornadaDia.id_empleado.in_(ids),
                              JornadaDia.fecha >= desde_date,
                              JornadaDia.fecha <= hasta_date).all()):
                jornadas_map[(j.id_empleado, j.fecha)] = j

            # 4) Permisos aprobados que intersectan el rango
            ini_rango = datetime.combine(desde_date, datetime.min.time())
            fin_rango = datetime.combine(hasta_date, datetime.max.time())
            perms_por_emp = {}
            for p in (Permiso.query
                      .filter(Permiso.id_empleado.in_(ids),
                              Permiso.estado == "APROBADO",
                              Permiso.hasta >= ini_rango,
                              Permiso.desde <= fin_rango)
                      .order_by(Permiso.desde.asc()).all()):
                perms_por_emp.setdefault(p.id_empleado, []).append(p)

            # 5) Horarios vigentes (propios + generales) en lote
            horarios_emp = {}
            horarios_gen = []
            cabs = (Horario.query
                    .filter(Horario.activo.is_(True),
                            Horario.desde <= hasta_date,
                            or_(Horario.hasta.is_(None), Horario.hasta >= desde_date),
                            or_(Horario.id_empleado.in_(ids), Horario.id_empleado.is_(None)))
                    .order_by(Horario.desde.desc()).all())
            cab_ids = [c.id for c in cabs]
            det_map = {}
            if cab_ids:
                for det in HorarioDetalle.query.filter(HorarioDetalle.id_horario.in_(cab_ids)).all():
                    det_map[(det.id_horario, det.dia_semana)] = det
            for c in cabs:
                if c.id_empleado is None:
                    horarios_gen.append(c)
                else:
                    horarios_emp.setdefault(c.id_empleado, []).append(c)

            def _prog_lote(emp, d):
                dia_sem = d.weekday()
                for lista_cabs in (horarios_emp.get(emp.id_empleado, ()), horarios_gen):
                    for c in lista_cabs:
                        if c.desde <= d and (c.hasta is None or c.hasta >= d):
                            det = det_map.get((c.id, dia_sem))
                            if det is not None:
                                return {
                                    "laborable": bool(det.laborable),
                                    "ingreso": det.hora_ingreso,
                                    "salida": det.hora_salida,
                                    "refrigerio_inicio": det.refrigerio_inicio,
                                    "refrigerio_fin": det.refrigerio_fin,
                                }
                            break
                return {
                    "laborable": dia_sem != 6,
                    "ingreso": parse_hora(emp.hora_ingreso),
                    "salida": parse_hora(emp.hora_salida),
                    "refrigerio_inicio": parse_hora(emp.refrigerio_inicio),
                    "refrigerio_fin": parse_hora(emp.refrigerio_fin),
                }

            salida = {}
            for id_emp, emp in emps.items():
                por_dia = {}
                cursor = desde_date
                while cursor <= hasta_date:
                    prog = _prog_lote(emp, cursor)
                    mm = marcas_map.get((id_emp, cursor), [])
                    j = jornadas_map.get((id_emp, cursor))

                    entrada = next((m for m in mm if m.tipo == "ENTRADA"), None)
                    sal_list = [m for m in mm if m.tipo == "SALIDA"]
                    sal = sal_list[-1] if sal_list else None
                    sal_r = next((m for m in mm if m.tipo == "SAL_REFRIG"), None)
                    ret_r_list = [m for m in mm if m.tipo == "RET_REFRIG"]
                    ret_r = ret_r_list[-1] if ret_r_list else None

                    # Emparejar SAL_PERMISO -> RET_PERMISO
                    pares_perm = []
                    abierto_p = None
                    for m in mm:
                        if m.tipo == "SAL_PERMISO":
                            abierto_p = m.fecha_hora
                        elif m.tipo == "RET_PERMISO" and abierto_p is not None:
                            if m.fecha_hora > abierto_p:
                                pares_perm.append({
                                    "desde": abierto_p.strftime("%H:%M"),
                                    "hasta": m.fecha_hora.strftime("%H:%M"),
                                    "desde_min": _min_dt(abierto_p),
                                    "hasta_min": _min_dt(m.fecha_hora),
                                })
                            abierto_p = None

                    # Permisos aprobados que caen en este día
                    d_ini = datetime.combine(cursor, datetime.min.time())
                    d_fin = datetime.combine(cursor, datetime.max.time())
                    perms_dia = []
                    for p in perms_por_emp.get(id_emp, ()):
                        if p.hasta < d_ini or p.desde > d_fin:
                            continue
                        pi = max(p.desde, d_ini)
                        pf = min(p.hasta, d_fin)
                        perms_dia.append({
                            "tipo": p.tipo,
                            "desde": pi.strftime("%H:%M"),
                            "hasta": pf.strftime("%H:%M"),
                            "desde_min": _min_dt(pi),
                            "hasta_min": _min_dt(pf),
                            "motivo": p.motivo or "",
                        })

                    clave_dia = cursor.strftime("%d/%m/%Y")
                    por_dia[clave_dia] = {
                        "fecha": cursor.strftime("%Y-%m-%d"),
                        "asistencia_vigente": cursor in fechas_activas,
                        "tiene_marcaciones": bool(mm),
                        "horario": {
                            "laborable": bool(prog["laborable"]) and not feriado_de(cursor),
                            "ingreso": hhmm(prog["ingreso"]),
                            "salida": hhmm(prog["salida"]),
                            "ingreso_min": _min_hora(prog["ingreso"]),
                            "salida_min": _min_hora(prog["salida"]),
                            "refrigerio_inicio": hhmm(prog["refrigerio_inicio"]),
                            "refrigerio_fin": hhmm(prog["refrigerio_fin"]),
                            "refrigerio_inicio_min": _min_hora(prog["refrigerio_inicio"]),
                            "refrigerio_fin_min": _min_hora(prog["refrigerio_fin"]),
                        },
                        "marcaciones": {
                            "entrada": entrada.fecha_hora.strftime("%H:%M") if entrada else None,
                            "entrada_min": _min_dt(entrada.fecha_hora) if entrada else None,
                            "salida": sal.fecha_hora.strftime("%H:%M") if sal else None,
                            "salida_min": _min_dt(sal.fecha_hora) if sal else None,
                            "sal_refrig": sal_r.fecha_hora.strftime("%H:%M") if sal_r else None,
                            "sal_refrig_min": _min_dt(sal_r.fecha_hora) if sal_r else None,
                            "ret_refrig": ret_r.fecha_hora.strftime("%H:%M") if ret_r else None,
                            "ret_refrig_min": _min_dt(ret_r.fecha_hora) if ret_r else None,
                            "permisos_marcados": pares_perm,
                        },
                        "jornada": {
                            "estado": (j.estado_final or j.estado_sugerido),
                            "minutos_tardanza": int(j.minutos_tardanza or 0),
                            "minutos_refrigerio": int(j.minutos_refrigerio or 0),
                            "minutos_sobretiempo": int(j.minutos_sobretiempo or 0),
                            "minutos_trabajados": int(j.minutos_trabajados or 0),
                        } if j else None,
                        "permisos": perms_dia,
                    }
                    cursor += timedelta(days=1)
                salida[id_emp] = por_dia
            return salida
        except Exception:
            db.session.rollback()
            log.warning("Asistencia: fallo asistencia_rango_varios:\n%s", traceback.format_exc())
            return {}

    def asistencia_rango_empleado(id_empleado, desde_date, hasta_date):
        if not id_empleado:
            return {}
        return asistencia_rango_varios([id_empleado], desde_date, hasta_date).get(int(id_empleado), {})

    # -------------------------------------------------------------- quiosco
    # Un solo celular en la caseta para todos los administrativos. Ahi la
    # huella del telefono no identifica a nadie (Android no dice CUAL huella
    # coincidio), asi que ese caso se resuelve con PIN propio + foto. Va en
    # su propio archivo para no mezclar las dos formas de marcar:
    # ver asistencia_kiosco.py.
    piezas_kiosco = None
    try:
        try:
            from .asistencia_kiosco import registrar_kiosco
        except ImportError:
            # Cargado suelto (verificar_asistencia.py), sin paquete.
            from asistencia_kiosco import registrar_kiosco
        piezas_kiosco = registrar_kiosco(app, db, {
            "Usuario": Usuario, "Empleado": Empleado, "Marcacion": Marcacion,
            "reglas": reglas, "asegurar_tablas": asegurar_tablas,
            "permisos_para_ver": permisos_para_ver, "permisos_de": permisos_de,
            "olvidar_reglas": olvidar_reglas,
            "check_password_hash": check_password_hash, "huella_clave": huella_clave,
            "usuario_web": usuario_web, "puede_supervisar": _puede_sup,
            "puede_area": _puede_area, "puede_empleado": _puede_empleado,
            "claves_permitidas": _claves_permitidas,
            "tiene_restriccion_area": (validador_area is not None and bool(areas)),
            "sin_permiso": sin_permiso, "revisar_vinculo": revisar_vinculo,
            "esta_cesado": esta_cesado, "marcaciones_de": marcaciones_de,
            "validar_orden": validar_orden, "recalcular_dia": recalcular_dia,
            "anotar_sobretiempo": anotar_sobretiempo,
            "sincronizar_planilla_auto": sincronizar_planilla_auto,
            "guardar_selfie": guardar_selfie, "marcacion_a_dict": marcacion_a_dict,
            "jornada_a_dict": jornada_a_dict, "programacion": programacion,
            "hhmm": hhmm, "cercas_activas": cercas_activas,
            "nomina": nomina, "cfg_area": cfg_area,
            "Permiso": Permiso, "BancoHoras": BancoHoras,
            "saldo_minutos": saldo_minutos,
            "saldo_detalle": saldo_detalle,
            "anotar_deuda": anotar_deuda,
            "puede_deber": puede_deber,
            "deuda_de_permiso": deuda_de_permiso,
        })
    except Exception:
        # Si el quiosco falla al registrarse, la asistencia normal sigue andando.
        log.error("Asistencia: no se pudo registrar el quiosco:\n%s",
                  traceback.format_exc())

    def resumen_asistencia_empleados(ids_empleados, dias=30):
        """
        Resumen compacto de Control de Asistencia por empleado (últimos N días)
        para mostrar en Gestión de Empleados: acceso Quiosco/PIN, huella,
        saldo/deuda de banco de horas, asistencia/tardanzas y última marcación.
        Todo en lote (sin N+1) y tolerante a tablas vacías.
        """
        ids = sorted({int(x) for x in (ids_empleados or []) if x})
        if not ids:
            return {}
        try:
            ahora = ahora_lima()
            hoy = ahora.date()
            desde = hoy - timedelta(days=max(int(dias or 30) - 1, 0))

            # 1) Estado de PIN de quiosco
            pins = {}
            if piezas_kiosco and piezas_kiosco.get("PinEmpleado"):
                PinEmpleado = piezas_kiosco["PinEmpleado"]
                try:
                    for p in PinEmpleado.query.filter(PinEmpleado.id_empleado.in_(ids)).all():
                        if p.bloqueado_hasta and p.bloqueado_hasta > ahora:
                            est = "bloqueado"
                        elif p.debe_cambiar:
                            est = "temporal"
                        else:
                            est = "activo"
                        pins[p.id_empleado] = est
                except Exception:
                    db.session.rollback()

            # 2) Llaves biométricas activas (app móvil)
            huellas = set()
            try:
                for row in (db.session.query(LlaveBiometrica.id_empleado)
                            .filter(LlaveBiometrica.id_empleado.in_(ids),
                                    LlaveBiometrica.activa.is_(True))
                            .distinct().all()):
                    if row and row[0]:
                        huellas.add(int(row[0]))
            except Exception:
                db.session.rollback()

            # 3) Saldos y sobretiempo pendiente en BancoHoras
            saldos = saldos_de(ids, hoy)
            st_pend = {}
            try:
                for b in (BancoHoras.query
                          .filter(BancoHoras.id_empleado.in_(ids),
                                  BancoHoras.tipo == "SOBRETIEMPO",
                                  BancoHoras.estado == "PENDIENTE").all()):
                    st_pend[b.id_empleado] = st_pend.get(b.id_empleado, 0) + int(b.minutos or 0)
            except Exception:
                db.session.rollback()

            # 4) Jornadas últimos N días (asistidos y tardanzas)
            asist_30 = {}
            tard_cnt = {}
            tard_min = {}
            try:
                for j in (JornadaDia.query
                          .filter(JornadaDia.id_empleado.in_(ids),
                                  JornadaDia.fecha >= desde,
                                  JornadaDia.fecha <= hoy).all()):
                    est_j = (j.estado_final or j.estado_sugerido or "").upper()
                    if est_j in ("A", "T", "DT", "FT", "MJ"):
                        asist_30[j.id_empleado] = asist_30.get(j.id_empleado, 0) + 1
                    mt = int(j.minutos_tardanza or 0)
                    if mt > 0 or est_j == "T":
                        tard_cnt[j.id_empleado] = tard_cnt.get(j.id_empleado, 0) + 1
                        tard_min[j.id_empleado] = tard_min.get(j.id_empleado, 0) + mt
            except Exception:
                db.session.rollback()

            # 5) Permisos pendientes
            perm_pend = {}
            try:
                for p in (Permiso.query
                          .filter(Permiso.id_empleado.in_(ids),
                                  Permiso.estado == "SOLICITADO").all()):
                    perm_pend[p.id_empleado] = perm_pend.get(p.id_empleado, 0) + 1
            except Exception:
                db.session.rollback()

            # 6) Última marcación no anulada (últimos 60 días)
            ult_marca = {}
            try:
                desde_m = hoy - timedelta(days=60)
                for m in (Marcacion.query
                          .filter(Marcacion.id_empleado.in_(ids),
                                  Marcacion.fecha >= desde_m,
                                  Marcacion.anulada.is_(False))
                          .order_by(Marcacion.fecha_hora.desc()).all()):
                    if m.id_empleado not in ult_marca:
                        ult_marca[m.id_empleado] = (
                            m.fecha_hora.strftime("%d/%m/%Y %H:%M") if m.fecha_hora else None,
                            m.tipo,
                        )
            except Exception:
                db.session.rollback()

            out = {}
            for i in ids:
                saldo_m = int(saldos.get(i, 0))
                pin_est = pins.get(i, "sin_pin")
                um = ult_marca.get(i)
                out[i] = {
                    "pin_estado": pin_est,
                    "tiene_pin": pin_est in ("activo", "temporal"),
                    "tiene_huella": i in huellas,
                    "saldo_minutos": saldo_m,
                    "saldo_texto": texto_minutos(saldo_m),
                    "debe_minutos": max(0, -saldo_m),
                    "dias_asistidos_30d": asist_30.get(i, 0),
                    "tardanzas_30d": tard_cnt.get(i, 0),
                    "minutos_tardanza_30d": tard_min.get(i, 0),
                    "sobretiempo_pendiente_min": st_pend.get(i, 0),
                    "permisos_pendientes": perm_pend.get(i, 0),
                    "ultima_marcacion": um[0] if um else None,
                    "ultima_marcacion_tipo": um[1] if um else None,
                }
            return out
        except Exception:
            db.session.rollback()
            log.warning("Asistencia: fallo resumen_asistencia_empleados:\n%s", traceback.format_exc())
            return {}

    def record_asistencia_empleado(id_empleado, desde_date, hasta_date):
        """
        Historial detallado de Control de Asistencia de un empleado en un rango:
        jornadas reales, marcaciones (entrada/salida/refrigerio), permisos y
        movimientos de banco de horas + saldo vigente.
        """
        if not id_empleado or not desde_date or not hasta_date or hasta_date < desde_date:
            return {
                "jornadas": {}, "permisos": [], "banco_horas": [],
                "saldo": saldo_detalle(id_empleado) if id_empleado else None,
            }
        try:
            id_emp = int(id_empleado)
            ini_dt = datetime.combine(desde_date, datetime.min.time())
            fin_dt = datetime.combine(hasta_date, datetime.max.time())

            jornadas_db = (JornadaDia.query
                           .filter(JornadaDia.id_empleado == id_emp,
                                   JornadaDia.fecha >= desde_date,
                                   JornadaDia.fecha <= hasta_date)
                           .order_by(JornadaDia.fecha.desc()).all())

            marcas_por_dia = {}
            for m in (Marcacion.query
                      .filter(Marcacion.id_empleado == id_emp,
                              Marcacion.fecha >= desde_date,
                              Marcacion.fecha <= hasta_date,
                              Marcacion.anulada.is_(False))
                      .order_by(Marcacion.fecha_hora.asc()).all()):
                marcas_por_dia.setdefault(m.fecha, []).append(m)

            jornadas_map = {}
            for j in jornadas_db:
                f_iso = j.fecha.strftime("%Y-%m-%d")
                mm = marcas_por_dia.get(j.fecha, [])
                sal_r = next((m for m in mm if m.tipo == "SAL_REFRIG"), None)
                ret_r_l = [m for m in mm if m.tipo == "RET_REFRIG"]
                ret_r = ret_r_l[-1] if ret_r_l else None
                jornadas_map[f_iso] = {
                    "fecha": f_iso,
                    "estado_sugerido": j.estado_sugerido,
                    "estado_final": j.estado_final,
                    "entrada": j.hora_entrada.strftime("%H:%M") if j.hora_entrada else None,
                    "salida": j.hora_salida.strftime("%H:%M") if j.hora_salida else None,
                    "sal_refrig": sal_r.fecha_hora.strftime("%H:%M") if sal_r else None,
                    "ret_refrig": ret_r.fecha_hora.strftime("%H:%M") if ret_r else None,
                    "minutos_trabajados": int(j.minutos_trabajados or 0),
                    "minutos_refrigerio": int(j.minutos_refrigerio or 0),
                    "minutos_tardanza": int(j.minutos_tardanza or 0),
                    "minutos_salida_antes": int(j.minutos_salida_antes or 0),
                    "minutos_sobretiempo": int(j.minutos_sobretiempo or 0),
                    "requiere_revision": bool(j.requiere_revision),
                    "motivo_revision": j.motivo_revision or "",
                }

            for f_d, mm in marcas_por_dia.items():
                f_iso = f_d.strftime("%Y-%m-%d")
                if f_iso in jornadas_map:
                    continue
                ent = next((m for m in mm if m.tipo == "ENTRADA"), None)
                sal_l = [m for m in mm if m.tipo == "SALIDA"]
                sal = sal_l[-1] if sal_l else None
                sal_r = next((m for m in mm if m.tipo == "SAL_REFRIG"), None)
                ret_r_l = [m for m in mm if m.tipo == "RET_REFRIG"]
                ret_r = ret_r_l[-1] if ret_r_l else None
                jornadas_map[f_iso] = {
                    "fecha": f_iso,
                    "estado_sugerido": None,
                    "estado_final": None,
                    "entrada": ent.fecha_hora.strftime("%H:%M") if ent else None,
                    "salida": sal.fecha_hora.strftime("%H:%M") if sal else None,
                    "sal_refrig": sal_r.fecha_hora.strftime("%H:%M") if sal_r else None,
                    "ret_refrig": ret_r.fecha_hora.strftime("%H:%M") if ret_r else None,
                    "minutos_trabajados": 0,
                    "minutos_refrigerio": 0,
                    "minutos_tardanza": 0,
                    "minutos_salida_antes": 0,
                    "minutos_sobretiempo": 0,
                    "requiere_revision": False,
                    "motivo_revision": "",
                }

            perms_out = []
            for p in (Permiso.query
                      .filter(Permiso.id_empleado == id_emp,
                              Permiso.hasta >= ini_dt,
                              Permiso.desde <= fin_dt)
                      .order_by(Permiso.desde.desc()).all()):
                perms_out.append({
                    "id": p.id,
                    "tipo": p.tipo,
                    "desde": p.desde.strftime("%d/%m/%Y %H:%M") if p.desde else "",
                    "hasta": p.hasta.strftime("%d/%m/%Y %H:%M") if p.hasta else "",
                    "con_goce": bool(p.con_goce),
                    "minutos_compensados": int(p.minutos_compensados or 0),
                    "estado_planilla": p.estado_planilla,
                    "estado": p.estado,
                    "motivo": p.motivo or "",
                    "respuesta": p.respuesta or "",
                })

            banco_out = []
            for b in (BancoHoras.query
                      .filter(BancoHoras.id_empleado == id_emp,
                              BancoHoras.fecha >= desde_date,
                              BancoHoras.fecha <= hasta_date)
                      .order_by(BancoHoras.fecha.desc(), BancoHoras.id.desc()).all()):
                banco_out.append({
                    "id": b.id,
                    "fecha": b.fecha.strftime("%d/%m/%Y") if b.fecha else "",
                    "tipo": b.tipo,
                    "minutos": int(b.minutos or 0),
                    "texto": texto_minutos(int(b.minutos or 0)),
                    "estado": b.estado,
                    "vence": b.vence.strftime("%d/%m/%Y") if b.vence else None,
                    "nota": b.nota or "",
                })

            return {
                "jornadas": jornadas_map,
                "permisos": perms_out,
                "banco_horas": banco_out,
                "saldo": saldo_detalle(id_emp),
            }
        except Exception:
            db.session.rollback()
            log.warning("Asistencia: fallo record_asistencia_empleado:\n%s", traceback.format_exc())
            return {"jornadas": {}, "permisos": [], "banco_horas": [], "saldo": None}

    def resumen_gerencial_asistencia(desde_date, hasta_date, id_empleado=None):
        """
        Indicadores agregados de Control de Asistencia para el Dashboard Gerencial
        (minutos de tardanza, sobretiempo ratificado/pendiente, deuda vigente y permisos).
        """
        vacio = {
            "minutos_tardanza": 0, "minutos_trabajados": 0,
            "sobretiempo_pendiente_min": 0, "sobretiempo_ratificado_min": 0,
            "deuda_total_min": 0, "permisos_pendientes": 0, "permisos_aprobados": 0,
        }
        if not desde_date or not hasta_date or hasta_date < desde_date:
            return vacio
        try:
            emp_id = int(id_empleado) if id_empleado else None
            ini_dt = datetime.combine(desde_date, datetime.min.time())
            fin_dt = datetime.combine(hasta_date, datetime.max.time())

            qj = JornadaDia.query.filter(JornadaDia.fecha >= desde_date, JornadaDia.fecha <= hasta_date)
            if emp_id:
                qj = qj.filter(JornadaDia.id_empleado == emp_id)
            min_tard = 0
            min_trab = 0
            for j in qj.all():
                min_tard += int(j.minutos_tardanza or 0)
                min_trab += int(j.minutos_trabajados or 0)

            qb = BancoHoras.query.filter(
                BancoHoras.fecha >= desde_date, BancoHoras.fecha <= hasta_date,
                BancoHoras.tipo == "SOBRETIEMPO"
            )
            if emp_id:
                qb = qb.filter(BancoHoras.id_empleado == emp_id)
            st_pend = 0
            st_rat = 0
            for b in qb.all():
                if b.estado == "PENDIENTE":
                    st_pend += int(b.minutos or 0)
                elif b.estado == "RATIFICADO":
                    st_rat += int(b.minutos or 0)

            # Deuda vigente actual
            hoy = ahora_lima().date()
            if emp_id:
                saldos_m = saldos_de([emp_id], hoy)
            else:
                activos_ids = [r[0] for r in db.session.query(Empleado.id_empleado).filter(Empleado.estado == "ACTIVO").all()]
                saldos_m = saldos_de(activos_ids, hoy)
            deuda_tot = sum(max(0, -int(v or 0)) for v in saldos_m.values())

            qp = Permiso.query.filter(Permiso.hasta >= ini_dt, Permiso.desde <= fin_dt)
            if emp_id:
                qp = qp.filter(Permiso.id_empleado == emp_id)
            p_pend = 0
            p_ap = 0
            for p in qp.all():
                if p.estado == "SOLICITADO":
                    p_pend += 1
                elif p.estado == "APROBADO":
                    p_ap += 1

            return {
                "minutos_tardanza": min_tard,
                "minutos_trabajados": min_trab,
                "sobretiempo_pendiente_min": st_pend,
                "sobretiempo_ratificado_min": st_rat,
                "deuda_total_min": deuda_tot,
                "permisos_pendientes": p_pend,
                "permisos_aprobados": p_ap,
            }
        except Exception:
            db.session.rollback()
            log.warning("Asistencia: fallo resumen_gerencial_asistencia:\n%s", traceback.format_exc())
            return vacio

    log.info("Asistencia: módulo de marcación registrado")
    return {
        "Marcacion": Marcacion, "JornadaDia": JornadaDia, "Permiso": Permiso,
        "BancoHoras": BancoHoras, "Horario": Horario, "HorarioDetalle": HorarioDetalle,
        "Geocerca": Geocerca, "AsistenciaConfig": AsistenciaConfig,
        "LlaveBiometrica": LlaveBiometrica,
        "recalcular_dia": recalcular_dia, "saldo_minutos": saldo_minutos,
        "saldo_detalle": saldo_detalle, "anotar_deuda": anotar_deuda,
        "puede_deber": puede_deber, "deuda_de_permiso": deuda_de_permiso,
        "Empleado": Empleado, "programacion": programacion, "hhmm": hhmm,
        "asegurar_tablas": asegurar_tablas, "reglas": reglas,
        "permisos_para_ver": permisos_para_ver,
        "tipo_permiso_ok": tipo_permiso_ok, "TIPOS_PERMISO": TIPOS_PERMISO,
        "olvidar_reglas": olvidar_reglas,
        "asistencia_rango_empleado": asistencia_rango_empleado,
        "asistencia_rango_varios": asistencia_rango_varios,
        "resumen_asistencia_empleados": resumen_asistencia_empleados,
        "record_asistencia_empleado": record_asistencia_empleado,
        "resumen_gerencial_asistencia": resumen_gerencial_asistencia,
        "kiosco": piezas_kiosco,
    }
