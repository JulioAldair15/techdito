import os
from flask import Flask, after_this_request, render_template, request, redirect, url_for, flash, session, jsonify, send_file, current_app, send_from_directory, render_template, make_response
from .models import Usuario, Empleado, expr_nombre_empleado, separar_apellidos_nombres_peru, DataCatastroV2, RegistroTrabajo, EmpleadoLectura, EmpleadoDistribucion, EmpleadoInspecciones, EmpleadoCatastro, EmpleadoPersuasivas, EmpleadoMedidores, EmpleadoRecaudacion, EmpleadoAdministrativo, EmpleadoNorte, ReporteLectura, AuditoriaAcceso ,CargaDia, MaterialAsignado, CargaEjecutada, MaterialDevuelto,Remuneracion, DatosBancarios, BeneficioSocial, DocumentoEmpleado, Imagen, Categoria, Producto, Proveedor, Entrada, Salida, MovimientoDetalle, InventarioAuditoria, UnidadMedida, MatrizValidacion, Carta, Produccion, CoordenadasCatastro, CargaDiaria, BitacoraAlmacen, Digitacion, OperadorAlias, CoordenadaManual, CoordenadaGisSedalib, FotoFecha
from flask_bcrypt import check_password_hash 
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy import func, case
from app import app, db
from datetime import datetime, timedelta, date
from sqlalchemy import extract, or_, and_, text 
from calendar import monthrange
import traceback  # Importamos para imprimir detalles de errores
# from barcode import Code128
from openpyxl import Workbook 
from io import BytesIO
from openpyxl.styles import PatternFill, Font, Border, Side, Alignment, PatternFill 
from collections import defaultdict
from openpyxl.utils import get_column_letter, column_index_from_string 
from openpyxl.cell.cell import MergedCell
from openpyxl.utils.dataframe import dataframe_to_rows
from PyPDF2 import PdfMerger, PdfWriter, PdfReader
from collections import defaultdict
from openpyxl import load_workbook 
from io import BytesIO
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter 
import locale
import calendar
import tempfile
import subprocess
import time
import re
import pandas as pd
import io
import re
from dateutil.relativedelta import relativedelta
from dateutil.parser import parse
import json
from werkzeug.utils import secure_filename
import unicodedata
from pdf2image import convert_from_path
from reportlab.lib.utils import ImageReader
import barcode
from barcode.writer import ImageWriter
from PIL import ImageFont
import zipfile
from dateutil import parser
from PIL import Image

# IVARGAS 11/07/2026
# ====================================
try:
    import pymupdf as fitz
except ImportError:
    import fitz
# ====================================

from fpdf import FPDF
import numpy as np
import shutil
import atexit
from zipfile import ZipFile
import requests
from requests.auth import HTTPBasicAuth
from functools import wraps
from zoneinfo import ZoneInfo
from requests_ntlm import HttpNtlmAuth
import os
import cv2
import zxingcpp
import decimal
import dbf
from xhtml2pdf import pisa
from openpyxl.utils import get_column_letter
import zxingcpp
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from sqlalchemy.orm import aliased
import csv
from thefuzz import fuzz
import sys

# IVARGAS  11/07/2026
# ========================================
from google.cloud import storage
from google.oauth2.service_account import Credentials
# ========================================

from pdf2image import convert_from_path

import numpy as np
import math
from sklearn.cluster import KMeans
from geopy.geocoders import Nominatim
import codecs
codecs.register(lambda name: codecs.lookup('utf-8') if name == 'unknown_codepage_65001' else None)
import math

import click

from decimal import Decimal
from sqlalchemy import inspect as sa_inspect
from sqlalchemy.exc import IntegrityError

app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(minutes=30)
SEGURIDAD = None

LIMA_TZ = ZoneInfo("America/Lima")
def get_timestamp():
    """Devuelve fecha/hora actual en Lima (UTC-5)."""
    return datetime.now(LIMA_TZ)

app.config['MAX_CONTENT_LENGTH'] = 100 * 1024 * 1024

# Lista global de archivos a eliminar al finalizar
archivos_a_borrar = []

def marcar_para_borrar(path):
    archivos_a_borrar.append(path)

@atexit.register
def limpiar_archivos():
    for path in archivos_a_borrar:
        try:
            if os.path.exists(path):
                os.remove(path)
                print(f"🧹 Eliminado temporal: {path}")
        except Exception as e:
            print(f"⚠️ Error al borrar archivo temporal: {e}")


# Caché global
INDEX_CACHE = {
    "timestamp_1": 0,
    "timestamp_2": 0,
    "data": []
}

# Rutas a tus archivos
INDEX_PATH_1 = "index_archivos_1.json"
INDEX_PATH_2 = "index_archivos_2.json"

def obtener_index_actualizado():
    global INDEX_CACHE

    # Obtener timestamps actuales
    ts_1 = os.path.getmtime(INDEX_PATH_1)
    ts_2 = os.path.getmtime(INDEX_PATH_2)

    # Si alguno cambió, recargar
    if ts_1 != INDEX_CACHE["timestamp_1"] or ts_2 != INDEX_CACHE["timestamp_2"]:
        print("[LOG] Cambios detectados en los archivos de índice. Recargando...")
        with open(INDEX_PATH_1, "r", encoding="utf-8") as f1, \
             open(INDEX_PATH_2, "r", encoding="utf-8") as f2:
            data = json.load(f1) + json.load(f2)
            INDEX_CACHE = {
                "timestamp_1": ts_1,
                "timestamp_2": ts_2,
                "data": data
            }
    else:
        print("[LOG] Índice en caché utilizado (sin cambios en archivos).")

    return INDEX_CACHE["data"]

### AUDITORIA ###
def registrar_evento(user_id, usuario, evento, modulo=None, duracion_sesion=None):
    try:
        evento_obj = AuditoriaAcceso(
            id_usuario_a=user_id,
            usuario=usuario,
            evento=evento,
            modulo=modulo,
            duracion_sesion=duracion_sesion,
            timestamp=get_timestamp()
        )
        db.session.add(evento_obj)
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        print(f"❌ Error registrando evento: {e}")


def log_evento(nombre_modulo):
    def decorador(f):
        @wraps(f)
        def wrapper(*args, **kwargs):
            if 'user_id' in session:
                registrar_evento(
                    user_id=session['user_id'],
                    usuario=session['user_name'],
                    evento='acceso_modulo',
                    modulo=nombre_modulo
                )
            return f(*args, **kwargs)
        return wrapper
    return decorador

# Ruta raíz que redirige a la pantalla de login
@app.route('/')
def home():
    return redirect(url_for('login'))


@app.route('/add-or-update-imagenes', methods=['POST'])
def insertar_actualizar_imagenes():
    
    if not request.is_json:
        return jsonify({ "success": False, "message": "El contenido debe ser JSON" }), 400
    
    data = request.get_json()
    imagenes = data.get("imagenes")

    if not imagenes or not isinstance(imagenes, list):
        return jsonify({ "success": False, "message": "El campo 'imagenes' debe ser una lista" }), 400
    
    sql = text("""
        INSERT INTO imagenes (carpeta, filename, path, leyenda, origen)
        VALUES (:carpeta, :filename, :path, :leyenda, :origen)
        ON DUPLICATE KEY UPDATE
            path = VALUES(path),
            leyenda = VALUES(leyenda),
            origen = VALUES(origen),
            updated_at = CURRENT_TIMESTAMP
    """)

    try:
        for img in imagenes:
            if not img.get("carpeta") or not img.get("filename"):
                continue

            db.session.execute(sql, {
                "carpeta": img["carpeta"],
                "filename": img["filename"],
                "path": img.get("path"),
                "leyenda": img.get("leyenda"),
                "origen": img.get("origen")
            })

        db.session.commit()

        return jsonify({ "success": True, "total": len(imagenes) }), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({ "success": False, "message": str(e) }), 500


"""""""""""
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        user = request.form['user']
        password = request.form['password']
        usuario = Usuario.query.filter_by(user=user).first()

        if usuario and check_password_hash(usuario.contraseña, password):
            # Hacer la sesión permanente
            session.permanent = True

            # Guardar datos en sesión
            session['user_id'] = usuario.id_usuario
            session['user_name'] = usuario.user
            session['login_time'] = get_timestamp().isoformat()

            if usuario.empleado:
                nombre_real = usuario.empleado.nombres or ''
                session['nombre_completo'] = nombre_real.strip()
            else:
                session['nombre_completo'] = usuario.user

            # Auditoría login
            registrar_evento(usuario.id_usuario, usuario.user, 'login')

            return redirect(url_for('inicio'))

        flash('Usuario o contraseña incorrectos', 'error')
        return redirect(url_for('login'))

    return render_template('login.html')
"""""

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        # 1. Detectar si la petición es JSON (App Móvil) o Formulario (Web)
        es_app_movil = request.is_json

        if es_app_movil:
            data = request.get_json()
            username = data.get('user')
            password = data.get('password')
        else:
            username = request.form.get('user')
            password = request.form.get('password')

        # 2. Consulta a la tabla 'usuario'
        usuario = Usuario.query.filter_by(user=username).first()

        # 3. Verificación de credenciales
        if usuario and check_password_hash(usuario.contraseña, password):
            perfil = SEGURIDAD["perfil_de_usuario"](usuario) if SEGURIDAD else None

            # --- APP MÓVIL (JSON): NO crea cookie de sesión web ---
            if es_app_movil:
                if perfil and not perfil["activo"]:
                    return jsonify({"success": False, "message": "Tu cuenta está desactivada."}), 403
                nombre_display = perfil["nombre"] if perfil else usuario.user
                registrar_evento(usuario.id_usuario, usuario.user, 'login', modulo='app_movil')
                return jsonify({
                    "success": True,
                    "message": "Login correcto",
                    "user_id": usuario.id_usuario,
                    "user_name": usuario.user,
                    "nombres": nombre_display
                }), 200

            # --- LOGIN WEB: valida estado activo y permiso web (bloquea operarios) ---
            if SEGURIDAD:
                ok_web, err_web = SEGURIDAD["acceso_web_valido"](usuario)
                if not ok_web:
                    flash(err_web, 'error')
                    return redirect(url_for('login'))
            elif usuario.tipousu == 'operario':
                flash('Acceso denegado: Los operarios solo pueden ingresar mediante la App Móvil.', 'error')
                return redirect(url_for('login'))

            # 4. Configuración de sesión web
            session.clear()
            session.permanent = True
            session['user_id'] = usuario.id_usuario
            session['user_name'] = usuario.user
            session['login_time'] = datetime.now().isoformat()
            session['rol'] = perfil["rol_codigo"] if perfil else usuario.rol

            if perfil:
                session['nombre_completo'] = perfil["nombre"]
            elif usuario.empleado:
                nombre_display = usuario.empleado.nombre_completo
                session['nombre_completo'] = nombre_display if nombre_display else usuario.user
            else:
                session['nombre_completo'] = usuario.user

            registrar_evento(usuario.id_usuario, usuario.user, 'login')
            return redirect(url_for('inicio'))

        # 6. Manejo de errores de credenciales
        if es_app_movil:
            return jsonify({"success": False, "message": "Usuario o clave incorrectos"}), 401
            
        flash('Usuario o contraseña incorrectos', 'error')
        return redirect(url_for('login'))

    return render_template('login.html')



# Ruta para la pantalla inicial después de iniciar sesión
@app.route('/inicio')
@log_evento("pantalla_inicio")
def inicio():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    # Capturamos el usuario actual
    user_name = session.get('user_name')
    
    # ---> 1. GENERAMOS LAS ALERTAS AQUÍ <---
    # Llamamos a la función y le pasamos el usuario logueado
    alertas_hoy = generar_alertas_asistencia(user_name)

    return render_template(
        'inicio.html',
        user_name=user_name,
        nombre_completo=session.get('nombre_completo'),
        alertas=alertas_hoy  # ---> 2. ENVIAMOS LAS ALERTAS AL HTML <---
    )


# Ruta para cerrar sesión
@app.route('/logout')
def logout():
    user_id = session.get('user_id')
    usuario = session.get('user_name')
    login_time = session.get('login_time')

    if user_id and usuario and login_time:
        try:
            inicio = datetime.fromisoformat(login_time)
            fin = get_timestamp()
            duracion = int((fin - inicio).total_seconds())
            registrar_evento(user_id, usuario, 'logout', duracion_sesion=duracion)
        except Exception as e:
            print(f'Error al registrar logout: {e}')

    session.clear()
    return redirect(url_for('login'))

@app.before_request
def actualizar_timeout():
    session.modified = True

@app.route('/registrar-modulo', methods=['POST'])
def registrar_modulo():
    if 'user_id' in session:
        data = request.get_json()
        modulo = data.get('modulo', 'desconocido')
        detalle = data.get('detalle', None)

        registrar_evento(
            user_id=session['user_id'],
            usuario=session['user_name'],
            evento='acceso_modulo',
            modulo=modulo + (f" ({detalle})" if detalle else "")
        )
        return jsonify({'status': 'ok'})
    return jsonify({'status': 'no_session'}), 401


@app.route('/auditar-cambio-pasajes', methods=['POST'])
def auditar_cambio_pasajes():
    try:
        data = request.get_json()
        id_empleado = data.get('id_empleado')
        tipo = data.get('tipo')  # 'monto', 'select', 'viaticos', 'ruta'
        valor_anterior = data.get('valor_anterior')
        nuevo_valor = data.get('nuevo_valor')

        if not id_empleado:
            return jsonify({'success': False, 'message': 'ID de empleado faltante'}), 400

        empleado = Empleado.query.get(id_empleado)
        nombre_empleado = empleado.nombre_completo if empleado else f'ID {id_empleado}'

        if 'user_id' in session:
            detalle = (
                f"Empleado: {nombre_empleado} | "
                f"Tipo: {tipo} | "
                f"Anterior: {valor_anterior if valor_anterior else 'VACÍO'} | "
                f"Nuevo: {nuevo_valor if nuevo_valor else 'VACÍO'}"
            )

            evento = {
                'monto': 'modificar_pasajes_monto',
                'select': 'modificar_pasajes_select',
                'viaticos': 'modificar_viaticos',
                'ruta': 'modificar_ruta',
                'estado': 'modificar_asistencia'
            }.get(tipo, 'modificacion_desconocida')

            registrar_evento(
                user_id=session['user_id'],
                usuario=session['user_name'],
                evento=evento,
                modulo=detalle
            )

        return jsonify({'success': True})

    except Exception as e:
        print("❌ Error en auditar_cambio_pasajes:", str(e))
        return jsonify({'success': False, 'message': str(e)}), 500


@app.route('/auditar-agregar-empleado', methods=['POST'])
def auditar_agregar_empleado():
    try:
        data = request.get_json()
        id_empleado = data.get('id_empleado')

        if not id_empleado:
            return jsonify({'success': False, 'message': 'ID de empleado faltante'}), 400

        empleado = Empleado.query.get(id_empleado)
        nombre_empleado = empleado.nombre_completo if empleado else f'ID {id_empleado}'

        if 'user_id' in session:
            registrar_evento(
                user_id=session['user_id'],
                usuario=session['user_name'],
                evento='agregar_empleado_asistencia',
                modulo=f"Empleado añadido: {nombre_empleado}"
            )

        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


@app.route('/auditar-guardar-asistencia', methods=['POST'])
def auditar_guardar_asistencia():
    try:
        data = request.get_json()
        fecha = data.get('fecha')

        if 'user_id' in session:
            registrar_evento(
                user_id=session['user_id'],
                usuario=session['user_name'],
                evento='guardar_asistencia',
                modulo=f"Asistencia guardada para la fecha: {fecha}"
            )

        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


@app.route('/auditar-busqueda-fecha', methods=['POST'])
def auditar_busqueda_fecha():
    data = request.get_json()
    fecha_inicio = data.get('fecha_inicio')
    fecha_fin = data.get('fecha_fin')
    area = data.get('area')
    accion = data.get('accion', 'buscar')

    usuario_id = session.get('user_id')
    usuario_nombre = session.get('user_name')

    if not usuario_id or not usuario_nombre:
        return jsonify({"status": "error", "message": "Usuario no identificado"}), 400

    if accion == "buscar":
        evento = f"busqueda_reporte_{area}"
        modulo = f"Fechas: {fecha_inicio} a {fecha_fin}"
    elif accion == "descargar_actual":
        evento = f"descargar_reporte_actual_{area}"
        modulo = f"Fechas: {fecha_inicio} a {fecha_fin}"
    elif accion == "descargar_completo":
        evento = f"descargar_planilla_completa_{area}"
        modulo = f"Fechas: {fecha_inicio} a {fecha_fin}"
    else:
        evento = f"accion_desconocida_{area}"
        modulo = f"Fechas: {fecha_inicio} a {fecha_fin}"

    registrar_evento(
        user_id=usuario_id,
        usuario=usuario_nombre,
        evento=evento,
        modulo=modulo
    )

    return jsonify({"status": "ok"})


@app.route('/verificar-asistencias-mes', methods=['GET'])
def verificar_asistencias_mes():
    area = request.args.get('area')
    anio = request.args.get('anio', type=int)
    mes = request.args.get('mes', type=int)

    if not all([area, anio, mes]):
        return jsonify({"error": "Parámetros incompletos"}), 400

    modelos_map = {
        'lecturas': EmpleadoLectura,
        'recaudacion': EmpleadoRecaudacion,
        'distribucion': EmpleadoDistribucion,
        'inspecciones': EmpleadoInspecciones,
        'catastro': EmpleadoCatastro,
        'persuasivas': EmpleadoPersuasivas,
        'medidores': EmpleadoMedidores,
        'norte': EmpleadoNorte,
        'administrativo_1': EmpleadoAdministrativo
    }

    Modelo = modelos_map.get(area)
    if not Modelo:
        return jsonify({"error": "Área no válida"}), 400

    try:
        start_date = datetime(anio, mes, 1)
        last_day = calendar.monthrange(anio, mes)[1]
        end_date = datetime(anio, mes, last_day)
    except ValueError:
        return jsonify({"error": "Año o mes inválidos"}), 400

    # Consultar asistencias reales
    registros = db.session.query(Modelo.fec_asist).filter(
        Modelo.fec_asist >= start_date,
        Modelo.fec_asist <= end_date,
        Modelo.fec_asist.isnot(None)
    ).all()

    dias_asistencia = sorted(list(set(r.fec_asist.day for r in registros if r.fec_asist)))

    # Feriados nacionales oficiales (Perú) por mes (Días del mes)
    feriados_fijos = {
        1: [1],         # Año Nuevo
        5: [1],         # Día del Trabajador
        6: [29],        # San Pedro y San Pablo
        7: [23, 28, 29],# Día de la Fuerza Aérea y Fiestas Patrias
        8: [6, 30],     # Batalla de Junín y Santa Rosa de Lima
        10: [8],        # Combate de Angamos
        11: [1],        # Día de Todos los Santos
        12: [8, 9, 25]  # Inmaculada Concepción, Batalla de Ayacucho y Navidad
    }

    dias_feriados = feriados_fijos.get(mes, [])

    return jsonify({
        "dias": dias_asistencia,
        "feriados": dias_feriados
    })



ASISTENCIA_AREAS = {
    'recaudacion': dict(
        url='', ep='', modelo=EmpleadoRecaudacion, pk='id_recaudacion',
        areas=['RECAUDACION'], area_filtro='RECAUDACION',
        nombre='Recaudación', valida_otras=False),
    'lecturas': dict(
        url='-lectura', ep='_lectura', modelo=EmpleadoLectura, pk='id_lectura',
        areas=['TOMA DE ESTADO', 'DISTRIBUCION'], area_filtro='TOMA DE ESTADO',
        nombre='Lecturas'),
    'distribucion': dict(
        url='-distribucion', ep='_distribucion', modelo=EmpleadoDistribucion, pk='id_distribucion',
        areas=['DISTRIBUCION', 'TOMA DE ESTADO'], area_filtro='DISTRIBUCION',
        nombre='Distribución'),
    'inspecciones': dict(
        url='-inspecciones', ep='_inspecciones', modelo=EmpleadoInspecciones, pk='id_inspecciones',
        areas=['INSPECCIONES'], area_filtro='INSPECCIONES',
        nombre='Inspecciones Comerciales'),
    'catastro': dict(
        url='-catastro', ep='_catastro', modelo=EmpleadoCatastro, pk='id_catastro',
        areas=['CATASTRO'], area_filtro='CATASTRO',
        nombre='Gestión Catastral'),
    'medidores': dict(
        url='-medidores', ep='_medidores', modelo=EmpleadoMedidores, pk='id_medidores',
        areas=['MEDICION'], area_filtro='MEDICION',
        nombre='Gestión de Medidores'),
    'persuasivas': dict(
        url='-persuasivas', ep='_persuasivas', modelo=EmpleadoPersuasivas, pk='id_persuasivas',
        areas=['PERSUASIVAS'], area_filtro='PERSUASIVAS',
        nombre='Acciones Persuasivas'),
    'norte': dict(
        url='-norte', ep='_norte', modelo=EmpleadoNorte, pk='id_norte',
        areas=['NORTE'], area_filtro='NORTE',
        nombre='Zona Norte'),
    'administrativo_1': dict(
        url='-administrativo_1', ep='_administrativo_1', modelo=EmpleadoAdministrativo, pk='id_administrativo',
        areas=['ADMINSTRATIVO'], area_filtro='ADMINSTRATIVO',   # así está escrito en tu BD
        nombre='Administrativo', pasajes_num=True),
}
 
# Cada área guarda SU PROPIA lista de "otras tablas" (clases de modelo, no strings).
# Así no depende de variables globales que otra parte de routes.py pueda sobrescribir.
for _cfg in ASISTENCIA_AREAS.values():
    _cfg['otras_tablas'] = [c['modelo'] for c in ASISTENCIA_AREAS.values() if c['modelo'] is not _cfg['modelo']]
 
 
# ----------------------------------------------------------------------------
# HELPERS
# ----------------------------------------------------------------------------
def _empleado_basico(e):
    return {"id_empleado": e.id_empleado, "dni": e.dni, "nombres": e.nombre_completo,
            "cargo": e.cargo, "cod_ope": e.cod_ope}
 
 
def _normalizar_pasajes(valor, numerico=False):
    """'PR' se respeta (salvo columna numérica); números -> 8 / 8.5; vacío -> None/0."""
    vacio = 0.0 if numerico else None
    if valor is None:
        return vacio
    s = str(valor).strip().upper()
    if s == 'PR':
        return vacio if numerico else 'PR'
    try:
        v = float(s.replace(',', '.'))
    except ValueError:
        return vacio
    if v == 0:
        return vacio
    if numerico:
        return v
    return int(v) if v.is_integer() else v
 
 
def _puntaje(estado, pasajes, ruta, viaticos):
    """Cuánta información trae un registro (para quedarnos con el más completo)."""
    return sum([bool(estado), bool(pasajes), bool(ruta), bool(viaticos)])
 
 
def _puntaje_registro(r):
    return _puntaje(r.estado and str(r.estado).strip(), r.pasajes, r.ruta, r.viaticos)
 
 
def _registro_a_dict(r, cfg, emp_map=None):
    if cfg.get('pasajes_num'):
        pasajes = float(r.pasajes) if r.pasajes else 0.0
    else:
        pasajes = r.pasajes if r.pasajes is not None else ""
    emp_ref = emp_map.get(r.id_empleado) if emp_map else None
    nombre_mostrar = emp_ref.nombre_completo if emp_ref else r.nombres
    return {
        cfg['pk']: getattr(r, cfg['pk']),
        "id_empleado": r.id_empleado,
        "dni": r.dni,
        "nombres": nombre_mostrar,
        "cargo": r.cargo,
        "area": r.area,
        "mes": r.mes,
        "fec_asist": r.fec_asist.strftime("%Y-%m-%d"),
        "estado": r.estado,
        "justificacion": r.justificacion,
        "pasajes": pasajes,
        "viaticos": float(r.viaticos) if r.viaticos else 0.0,
        "ruta": r.ruta,
        "cod_ope": getattr(r, 'cod_ope', None),
    }
 
 
# ----------------------------------------------------------------------------
# VISTAS GENÉRICAS
# ----------------------------------------------------------------------------
def _filtrar_empleados(cfg):
    try:
        empleados = Empleado.query.filter(
            Empleado.area == cfg['area_filtro'],
            Empleado.estado != 'CESADO'
        ).order_by(Empleado.expr_nombre_completo().asc()).all()
        if not empleados:
            return jsonify({"mensaje": f"No se encontraron empleados en {cfg['area_filtro']}"}), 404
        return jsonify([_empleado_basico(e) for e in empleados])
    except Exception as e:
        return jsonify({"error": "Error al obtener empleados", "detalles": str(e)}), 500
 
 
def _cargar_asistencia(cfg):
    try:
        fecha_str = request.args.get('fecha')
        if not fecha_str:
            return jsonify({"error": "Debe proporcionar una fecha"}), 400
        try:
            fecha = datetime.strptime(fecha_str, "%Y-%m-%d").date()
        except ValueError:
            return jsonify({"error": "Formato de fecha inválido. Use 'YYYY-MM-DD'"}), 400
 
        M = cfg['modelo']
        registros = (M.query
                     .join(Empleado, Empleado.id_empleado == M.id_empleado)
                     .filter(M.fec_asist == fecha, Empleado.estado != 'CESADO')
                     .all())
 
        if registros:
            # 🔒 1 fila por empleado aunque en la BD haya duplicados
            mejores = {}
            for r in registros:
                previo = mejores.get(r.id_empleado)
                clave_r = (_puntaje_registro(r), getattr(r, cfg['pk']))
                if previo is None or clave_r > (_puntaje_registro(previo), getattr(previo, cfg['pk'])):
                    mejores[r.id_empleado] = r
            if len(mejores) < len(registros):
                print(f"⚠️ [{cfg['nombre']}] {fecha}: {len(registros) - len(mejores)} registros duplicados en BD "
                      f"(ejecuta: flask limpiar-duplicados-asistencia)")

            ids_m = [eid for eid in mejores.keys() if eid]
            emp_map = {e.id_empleado: e for e in Empleado.query.filter(Empleado.id_empleado.in_(ids_m)).all()} if ids_m else {}

            # Si todas las filas existentes del día son pre-marcas automáticas de RRHH
            # (Vacaciones / DM / Licencias), mezclamos la nómina completa del área para que
            # el supervisor vea a todo su personal y al trabajador ya marcado con V/DM/LP/etc.
            solo_rrhh = all(
                (getattr(r, 'justificacion', None) or '').strip().startswith('[')
                for r in mejores.values()
            )
            if solo_rrhh:
                empleados = Empleado.query.filter(
                    Empleado.area.in_(cfg['areas']),
                    Empleado.estado != 'CESADO'
                ).order_by(Empleado.expr_nombre_completo().asc()).all()
                datos_mix = []
                incluidos = set()
                for e in empleados:
                    incluidos.add(e.id_empleado)
                    if e.id_empleado in mejores:
                        datos_mix.append(_registro_a_dict(mejores[e.id_empleado], cfg, emp_map))
                    else:
                        datos_mix.append(_empleado_basico(e))
                for emp_id_m, reg_m in mejores.items():
                    if emp_id_m not in incluidos:
                        datos_mix.append(_registro_a_dict(reg_m, cfg, emp_map))
                datos_mix.sort(key=lambda x: (x.get("nombres") or "").upper())
                return jsonify({"tipo": "nueva_asistencia", "datos": datos_mix})

            datos_mod = [_registro_a_dict(r, cfg, emp_map) for r in mejores.values()]
            datos_mod.sort(key=lambda x: (x.get("nombres") or "").upper())
            return jsonify({"tipo": "modificacion", "datos": datos_mod})
 
        # Hoja nueva: personal activo del área
        empleados = Empleado.query.filter(
            Empleado.area.in_(cfg['areas']),
            Empleado.estado != 'CESADO'
        ).order_by(Empleado.expr_nombre_completo().asc()).all()
        if not empleados:
            return jsonify({"mensaje": "No hay personal activo en esta área"}), 404
        return jsonify({"tipo": "nueva_asistencia", "datos": [_empleado_basico(e) for e in empleados]})
 
    except Exception as e:
        return jsonify({"error": "Error al obtener asistencia", "detalles": str(e)}), 500
 
 
def _guardar_asistencia(cfg):
    M = cfg['modelo']
    numerico = cfg.get('pasajes_num', False)
    try:
        data = request.get_json(silent=True)
        if not data or "asistencias" not in data:
            return jsonify({'success': False, 'message': "Clave 'asistencias' no encontrada en JSON"}), 400
        crudas = data['asistencias']
        if not crudas:
            return jsonify({'success': False, 'message': "Lista de asistencias vacía"}), 400
 
        # 1. Normalizar, omitir vacías y deduplicar por (empleado, fecha)
        unicas, repetidas = {}, 0
        for a in crudas:
            if "fecha" not in a or "id_empleado" not in a or "mes" not in a:
                return jsonify({'success': False, 'message': "Faltan datos obligatorios (fecha, id_empleado, mes)"}), 400
            try:
                id_emp = int(a['id_empleado'])
                fecha = datetime.strptime(str(a['fecha']).strip(), '%Y-%m-%d').date()
            except (ValueError, TypeError):
                return jsonify({'success': False, 'message': f"Datos inválidos en asistencia: {a}"}), 400
            try:
                viaticos = float(a.get('viaticos') or 0)
            except (ValueError, TypeError):
                viaticos = 0.0
            r = {
                'id_empleado': id_emp, 'fecha': fecha, 'mes': a.get('mes'),
                'estado': (a.get('estado') or '').strip() or None,
                'pasajes': _normalizar_pasajes(a.get('pasajes'), numerico),
                'ruta': (a.get('ruta') or '').strip() or None,
                'viaticos': viaticos,
            }
            score = _puntaje(r['estado'], r['pasajes'], r['ruta'], r['viaticos'])
            if score == 0:
                continue
            clave = (id_emp, fecha)
            previo = unicas.get(clave)
            if previo is not None:
                repetidas += 1
                if score < _puntaje(previo['estado'], previo['pasajes'], previo['ruta'], previo['viaticos']):
                    continue
            unicas[clave] = r
 
        if not unicas:
            return jsonify({'success': False, 'message': 'No hay asistencias con datos válidos para guardar.'}), 400
        if repetidas:
            print(f"⚠️ [{cfg['nombre']}] {repetidas} filas repetidas en el JSON fueron ignoradas")
 
        validas = list(unicas.values())
        fechas = {r['fecha'] for r in validas}
 
        # 🔒 Periodo cerrado => no se registra (el backend manda, no el navegador)
        bloqueo = _mensaje_periodo_bloqueado(fechas)
        if bloqueo:
            return jsonify({'success': False, 'bloqueado': True, 'message': bloqueo}), 403
 
        ids = list({r['id_empleado'] for r in validas})
        dict_empleados = {e.id_empleado: e for e in Empleado.query.filter(Empleado.id_empleado.in_(ids)).all()}
 
        # 2. ¿Ya tiene asistencia en otra área ese mismo día?
        if cfg.get('valida_otras', True):
            conflictos = set()
            for T in cfg['otras_tablas']:
                for reg in T.query.filter(T.fec_asist.in_(fechas), T.id_empleado.in_(ids)).all():
                    if (reg.id_empleado, reg.fec_asist) in unicas:
                        conflictos.add((reg.id_empleado, reg.fec_asist, T.__name__))
            if conflictos:
                detalles = []
                for emp_id, fec, tabla in sorted(conflictos, key=lambda x: (x[1], x[0])):
                    emp = dict_empleados.get(emp_id)
                    detalles.append(f"{emp.nombre_completo if emp else f'ID {emp_id}'} ({fec}) en {tabla}")
                msg = "Los siguientes empleados ya cuentan con asistencia en otras áreas: " + ", ".join(detalles)
                print(f"🚨 [{cfg['nombre']}] {msg}")
                return jsonify({'success': False, 'message': msg}), 400
 
        # 3. Existentes en esta área
        existentes = {}
        for e in M.query.filter(M.fec_asist.in_(fechas), M.id_empleado.in_(ids)).all():
            existentes.setdefault((e.id_empleado, e.fec_asist), e)
 
        # 4. Actualizar o crear
        creados = actualizados = 0
        for r in validas:
            clave = (r['id_empleado'], r['fecha'])
            reg = existentes.get(clave)
            if reg:
                reg.estado, reg.pasajes, reg.ruta, reg.viaticos = r['estado'], r['pasajes'], r['ruta'], r['viaticos']
                actualizados += 1
                continue
            emp = dict_empleados.get(r['id_empleado'])
            if not emp:
                db.session.rollback()
                return jsonify({'success': False, 'message': f"Empleado {r['id_empleado']} no encontrado en la base maestra"}), 400
            campos = dict(
                id_empleado=emp.id_empleado, nombres=emp.nombre_completo, dni=emp.dni,
                cargo=emp.cargo, area=emp.area, mes=r['mes'], fec_asist=r['fecha'],
                estado=r['estado'], pasajes=r['pasajes'], ruta=r['ruta'], viaticos=r['viaticos'],
            )
            if hasattr(M, 'cod_ope'):
                campos['cod_ope'] = emp.cod_ope
            nuevo = M(**campos)
            db.session.add(nuevo)
            existentes[clave] = nuevo
            creados += 1
 
        db.session.commit()
        msg = f"{cfg['nombre']}: {creados} creados, {actualizados} actualizados."
        if repetidas:
            msg += f" ({repetidas} filas repetidas ignoradas)"
        print(f"✅ {msg}")
        return jsonify({'success': True, 'message': msg})
 
    except SQLAlchemyError as e:
        db.session.rollback()
        print(f"❌ [{cfg['nombre']}] ERROR SQL: {e}")
        return jsonify({'success': False, 'message': f"Error en la base de datos: {e}"}), 500
    except Exception as e:
        db.session.rollback()
        import traceback
        print(f"❌ [{cfg['nombre']}] ERROR: {e}")
        traceback.print_exc()
        return jsonify({'success': False, 'message': f"Error inesperado: {e}"}), 500
 
 
def _eliminar_asistencia(cfg):
    M = cfg['modelo']
    try:
        data = request.get_json(silent=True) or {}
        fecha_str = data.get('fecha')
        try:
            id_empleado = int(data.get('id_empleado'))
            fecha = datetime.strptime(str(fecha_str), '%Y-%m-%d').date()
        except (TypeError, ValueError):
            return jsonify({'success': False, 'message': 'Datos insuficientes'}), 400
 
        bloqueo = _mensaje_periodo_bloqueado({fecha})
        if bloqueo:
            return jsonify({'success': False, 'bloqueado': True, 'message': bloqueo}), 403
 
        # .all(): si hay duplicados se borran todos (antes solo el primero y "reaparecía")
        registros = M.query.filter_by(fec_asist=fecha, id_empleado=id_empleado).all()
        if not registros:
            return jsonify({'success': False, 'message': 'No se encontró el registro de asistencia'}), 404
 
        empleado = Empleado.query.get(id_empleado)
        nombre = empleado.nombre_completo if empleado else f'ID {id_empleado}'
 
        for r in registros:
            db.session.delete(r)
        db.session.commit()
 
        if 'user_id' in session:
            registrar_evento(
                user_id=session['user_id'],
                usuario=session['user_name'],
                evento='eliminar_asistencia',
                modulo=f"{cfg['nombre']} | Fecha: {fecha_str} | Empleado: {nombre}"
            )
        return jsonify({'success': True, 'message': 'Registro eliminado correctamente'})
 
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': f'Error al eliminar: {e}'}), 500
 
 
# ----------------------------------------------------------------------------
# REGISTRO DE RUTAS (mismas URLs y endpoints que antes)
# ----------------------------------------------------------------------------
def _registrar_rutas_asistencia():
    for clave, cfg in ASISTENCIA_AREAS.items():
        def filtrar(cfg=cfg):
            return _filtrar_empleados(cfg)
 
        def cargar(cfg=cfg):
            return _cargar_asistencia(cfg)
 
        def guardar(cfg=cfg):
            return _guardar_asistencia(cfg)
 
        def eliminar(cfg=cfg):
            return _eliminar_asistencia(cfg)
 
        if clave == 'recaudacion':
            filtrar = log_evento("acceso_modulo")(filtrar)   # como estaba antes
 
        app.add_url_rule(f"/filtrar-empleados{cfg['url']}", endpoint=f"filtrar_empleado{cfg['ep']}",
                         view_func=filtrar, methods=['GET'])
        app.add_url_rule(f"/cargar-asistencia{cfg['url']}", endpoint=f"cargar_asistencia{cfg['ep']}",
                         view_func=cargar, methods=['GET'])
        app.add_url_rule(f"/guardar-asistencia-detalle{cfg['url']}", endpoint=f"guardar_asistencia_detalle{cfg['ep']}",
                         view_func=guardar, methods=['POST'])
        app.add_url_rule(f"/eliminar-asistencia{cfg['url']}", endpoint=f"eliminar_asistencia{cfg['ep']}",
                         view_func=eliminar, methods=['POST'])
 
 
_registrar_rutas_asistencia()
 
 
@app.route('/añadir-empleados', methods=['GET'])
def filtrar_empleados_añadir():
    empleados = Empleado.query.filter(Empleado.estado != 'CESADO').all()
    return jsonify([_empleado_basico(e) for e in empleados])
 
 
# ============================================================================
# CONTROL DE PERIODOS DE REGISTRO (26 de un mes al 25 del siguiente)
# ----------------------------------------------------------------------------
# Regla automática: solo se puede registrar/eliminar asistencia de fechas que
# pertenecen al periodo EN CURSO (según la fecha de hoy en Lima).
# Excepciones (solo ADMINS_PERIODO):
#   - Reabrir un periodo por 24/48/72 h  -> se vuelve a cerrar solo.
#   - Cerrar un periodo antes de tiempo.
#   - Volver a automático.
#
# Nombre del periodo = mes en que TERMINA:  '2026-09' = 26/08/2026 al 25/09/2026
#
# Tabla necesaria (ejecutar una vez en MySQL):
#   CREATE TABLE periodo_asistencia (
#       id              INT AUTO_INCREMENT PRIMARY KEY,
#       periodo         CHAR(7)      NOT NULL UNIQUE,
#       modo            VARCHAR(10)  NOT NULL,          -- 'ABIERTO' | 'CERRADO'
#       abierto_hasta   DATETIME     NULL,
#       motivo          VARCHAR(255) NULL,
#       actualizado_por VARCHAR(100) NULL,
#       actualizado_en  DATETIME     NULL
#   ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
# ============================================================================
import re
from datetime import date, timedelta
try:
    from zoneinfo import ZoneInfo
except ImportError:          # Python < 3.9
    ZoneInfo = None
 
ADMINS_PERIODO = ('supervisor1', 'administrativo_yta')
ADMINS_SALTAN_BLOQUEO = True        # los admins pueden registrar aunque el periodo esté cerrado
DIAS_GRACIA = 0                     # días extra después del 25 (0 = cierra el 26 a las 00:00)
HORAS_REAPERTURA = (24, 48, 72)
 
 
class PeriodoAsistencia(db.Model):   # (si prefieres, muévelo a models.py)
    __tablename__ = 'periodo_asistencia'
    id = db.Column(db.Integer, primary_key=True)
    periodo = db.Column(db.String(7), unique=True, nullable=False)
    modo = db.Column(db.String(10), nullable=False)
    abierto_hasta = db.Column(db.DateTime, nullable=True)
    motivo = db.Column(db.String(255), nullable=True)
    actualizado_por = db.Column(db.String(100), nullable=True)
    actualizado_en = db.Column(db.DateTime, nullable=True)
 
 
def _ahora_lima():
    """Hora de Lima sin tzinfo (el servidor puede estar en UTC)."""
    if ZoneInfo:
        try:
            return datetime.now(ZoneInfo('America/Lima')).replace(tzinfo=None)
        except Exception:
            pass
    return datetime.utcnow() - timedelta(hours=5)
 
 
def periodo_de_fecha(d):
    """date -> 'YYYY-MM' del periodo al que pertenece."""
    y, m = d.year, d.month
    if d.day >= 26:
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return f"{y:04d}-{m:02d}"
 
 
def rango_periodo(periodo):
    y, m = map(int, periodo.split('-'))
    py, pm = (y - 1, 12) if m == 1 else (y, m - 1)
    return date(py, pm, 26), date(y, m, 25)
 
 
def _es_admin_periodo():
    if SEGURIDAD:
        return SEGURIDAD["tiene_permiso"]("asistencias.periodo_admin")
    return session.get('user_name') in ADMINS_PERIODO
 
 
def estado_periodo(periodo, ahora=None):
    ahora = ahora or _ahora_lima()
    inicio, fin = rango_periodo(periodo)
    automatico = inicio <= ahora.date() <= fin + timedelta(days=DIAS_GRACIA)
 
    fila = PeriodoAsistencia.query.filter_by(periodo=periodo).first()
    modo, abierto, hasta = 'automatico', automatico, None
    if fila:
        if fila.modo == 'CERRADO':
            modo, abierto = 'cerrado_manual', False
        elif fila.modo == 'ABIERTO' and fila.abierto_hasta and fila.abierto_hasta > ahora:
            modo, abierto, hasta = 'reabierto', True, fila.abierto_hasta
 
    es_admin = _es_admin_periodo()
    return {
        'periodo': periodo,
        'inicio': inicio.isoformat(),
        'fin': fin.isoformat(),
        'abierto': abierto,
        'modo': modo,                                   # automatico | reabierto | cerrado_manual
        'abierto_hasta': hasta.strftime('%Y-%m-%d %H:%M') if hasta else None,
        'en_curso': automatico,
        'motivo': fila.motivo if fila and modo != 'automatico' else None,
        'actualizado_por': fila.actualizado_por if fila and modo != 'automatico' else None,
        'es_admin': es_admin,
        'puede_registrar': abierto or (es_admin and ADMINS_SALTAN_BLOQUEO),
    }
 
 
def _mensaje_periodo_bloqueado(fechas):
    """None si todas las fechas se pueden registrar; si no, el mensaje de error."""
    if ADMINS_SALTAN_BLOQUEO and _es_admin_periodo():
        return None
    ahora = _ahora_lima()
    cerrados = []
    for p in sorted({periodo_de_fecha(f) for f in fechas}):
        st = estado_periodo(p, ahora)
        if not st['abierto']:
            cerrados.append(f"{st['inicio']} al {st['fin']}")
    if not cerrados:
        return None
    return ("🔒 El periodo de registro está cerrado (" + "; ".join(cerrados) + "). "
            "Solicita la reapertura a un administrador de periodos.")
 
 
@app.route('/asistencia/periodo', methods=['GET'])
def api_estado_periodo():
    """?fecha=YYYY-MM-DD  -> estado del periodo de esa fecha."""
    try:
        f = datetime.strptime(request.args.get('fecha', ''), '%Y-%m-%d').date()
    except ValueError:
        return jsonify({'error': "Parámetro 'fecha' inválido (YYYY-MM-DD)"}), 400
    return jsonify(estado_periodo(periodo_de_fecha(f)))
 
 
@app.route('/asistencia/periodos-mes', methods=['GET'])
def api_periodos_mes():
    """?mes=YYYY-MM (mes del calendario) -> los 2 periodos que se ven en ese mes."""
    mes = request.args.get('mes', '')
    if not re.fullmatch(r'\d{4}-\d{2}', mes):
        return jsonify({'error': "Parámetro 'mes' inválido (YYYY-MM)"}), 400
    y, m = map(int, mes.split('-'))
    siguiente = f"{y + 1:04d}-01" if m == 12 else f"{y:04d}-{m + 1:02d}"
    ahora = _ahora_lima()
    return jsonify({
        'es_admin': _es_admin_periodo(),
        'horas_reapertura': list(HORAS_REAPERTURA),
        'periodos': [estado_periodo(mes, ahora), estado_periodo(siguiente, ahora)],  # días 1-25, días 26-fin
    })
 
 
@app.route('/asistencia/periodo', methods=['POST'])
def api_cambiar_periodo():
    if not _es_admin_periodo():
        return jsonify({'success': False, 'message': 'No tienes permiso para cambiar periodos.'}), 403
 
    data = request.get_json(silent=True) or {}
    periodo = str(data.get('periodo', ''))
    accion = data.get('accion')
    motivo = (data.get('motivo') or '').strip()[:255] or None
    if not re.fullmatch(r'\d{4}-\d{2}', periodo) or not (1 <= int(periodo[5:]) <= 12):
        return jsonify({'success': False, 'message': 'Periodo inválido.'}), 400
    if accion not in ('reabrir', 'cerrar', 'automatico'):
        return jsonify({'success': False, 'message': 'Acción inválida.'}), 400
 
    try:
        ahora = _ahora_lima()
        usuario = session.get('user_name')
        fila = PeriodoAsistencia.query.filter_by(periodo=periodo).first()
        detalle = accion
 
        if accion == 'automatico':
            if fila:
                db.session.delete(fila)
        else:
            if not fila:
                fila = PeriodoAsistencia(periodo=periodo)
                db.session.add(fila)
            fila.motivo, fila.actualizado_por, fila.actualizado_en = motivo, usuario, ahora
            if accion == 'reabrir':
                try:
                    horas = int(data.get('horas', 24))
                except (TypeError, ValueError):
                    horas = 0
                if horas not in HORAS_REAPERTURA:
                    db.session.rollback()
                    return jsonify({'success': False, 'message': f'Horas permitidas: {HORAS_REAPERTURA}'}), 400
                fila.modo, fila.abierto_hasta = 'ABIERTO', ahora + timedelta(hours=horas)
                detalle = f"reabrir {horas}h (hasta {fila.abierto_hasta:%Y-%m-%d %H:%M})"
            else:
                fila.modo, fila.abierto_hasta = 'CERRADO', None
 
        db.session.commit()
 
        inicio, fin = rango_periodo(periodo)
        if 'user_id' in session:
            registrar_evento(
                user_id=session['user_id'], usuario=usuario, evento='periodo_asistencia',
                modulo=f"Periodo {inicio} al {fin} | {detalle} | Motivo: {motivo or '-'}"
            )
        return jsonify({'success': True, 'estado': estado_periodo(periodo)})
 
    except SQLAlchemyError as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': f'Error en la base de datos: {e}'}), 500
 
 
# ----------------------------------------------------------------------------
# LIMPIEZA DE DUPLICADOS (comando de consola, no es una ruta web)
#   Simulación:  flask limpiar-duplicados-asistencia
#   Aplicar:     flask limpiar-duplicados-asistencia --aplicar
# Conserva por cada (empleado, fecha) el registro más completo; si empatan,
# el más reciente (id más alto).
# ----------------------------------------------------------------------------
@app.cli.command('limpiar-duplicados-asistencia')
@click.option('--aplicar', is_flag=True, help='Borra de verdad (sin esto solo muestra lo que haría).')
def limpiar_duplicados_asistencia(aplicar):
    total = 0
    sentencias = []
    for clave, cfg in ASISTENCIA_AREAS.items():
        M, pk = cfg['modelo'], cfg['pk']
        grupos = (db.session.query(M.id_empleado, M.fec_asist, func.count())
                  .group_by(M.id_empleado, M.fec_asist)
                  .having(func.count() > 1)
                  .all())
        borrar_area = 0
        for id_emp, fec, _n in grupos:
            filas = M.query.filter_by(id_empleado=id_emp, fec_asist=fec).all()
            filas.sort(key=lambda r: (_puntaje_registro(r), getattr(r, pk)), reverse=True)
            for r in filas[1:]:
                borrar_area += 1
                if aplicar:
                    db.session.delete(r)
        if aplicar:
            db.session.commit()
        total += borrar_area
        print(f"{cfg['nombre']:<28} grupos duplicados: {len(grupos):>5}   registros a borrar: {borrar_area:>6}")
 
        tabla = M.__tablename__
        col_emp = M.id_empleado.expression.name
        col_fec = M.fec_asist.expression.name
        sentencias.append(f"ALTER TABLE `{tabla}` ADD UNIQUE KEY `uq_{tabla}_emp_fecha` (`{col_emp}`, `{col_fec}`);")
 
    print("-" * 70)
    print(f"TOTAL: {total} registros {'BORRADOS' if aplicar else 'se borrarían (simulación)'}")
    if aplicar:
        print("\nAhora ejecuta en MySQL para que no vuelva a pasar:\n")
        print("\n".join(sentencias))
    else:
        print("\nPara aplicar:  flask limpiar-duplicados-asistencia --aplicar")
 


##ADMINISTRATIVO
TABLAS_ASISTENCIA = {
    "RECAUDACION": EmpleadoRecaudacion,
    "TOMA DE ESTADO": EmpleadoLectura,
    "DISTRIBUCION": EmpleadoDistribucion,
    "CATASTRO": EmpleadoCatastro,
    "MEDICION": EmpleadoMedidores,
    "INSPECCIONES": EmpleadoInspecciones,
    "PERSUASIVAS": EmpleadoPersuasivas,
    "NORTE": EmpleadoNorte,
    "ADMINISTRATIVO": EmpleadoAdministrativo,
    "ADMINSTRATIVO": EmpleadoAdministrativo,
}

MESES_ES_NOMBRES = {
    1: "ENERO", 2: "FEBRERO", 3: "MARZO", 4: "ABRIL",
    5: "MAYO", 6: "JUNIO", 7: "JULIO", 8: "AGOSTO",
    9: "SEPTIEMBRE", 10: "OCTUBRE", 11: "NOVIEMBRE", 12: "DICIEMBRE",
}


def _mapa_origen_quiosco(ids_empleados, fecha_inicio_dt, fecha_fin_dt):
    """Devuelve {id_empleado: {'YYYY-MM-DD': {'entrada','salida','tardanza_min'}}} para días con marcación real en Quiosco/App."""
    if not ids_empleados or not ASISTENCIA:
        return {}
    try:
        d1 = fecha_inicio_dt.date() if isinstance(fecha_inicio_dt, datetime) else fecha_inicio_dt
        d2 = fecha_fin_dt.date() if isinstance(fecha_fin_dt, datetime) else fecha_fin_dt
        rango = ASISTENCIA["asistencia_rango_varios"](list(set(ids_empleados)), d1, d2) or {}
        out = {}
        for eid, dias_map in rango.items():
            for f_iso, info in (dias_map or {}).items():
                marcas = info.get("marcaciones") or []
                j = info.get("jornada") or {}
                if marcas or j.get("entrada") or j.get("salida"):
                    out.setdefault(int(eid), {})[f_iso] = {
                        "entrada": j.get("entrada"),
                        "salida": j.get("salida"),
                        "tardanza": int(j.get("minutos_tardanza") or 0),
                    }
        return out
    except Exception:
        return {}


@app.route('/api/getAsistencia', methods=['POST'])
def get_asistencia():
    try:
        # Obtener datos de la petición
        data = request.get_json() or {}
        area = (data.get('area') or '').strip()
        fecha_inicio = data.get("fechaInicio")
        fecha_fin = data.get("fechaFin")
        filtro_emp_id = data.get("id_empleado") or data.get("empleado_id")

        # Validar que se envíen área y fechas
        if not area or not fecha_inicio or not fecha_fin:
            return jsonify({"error": "Área y fechas son obligatorias"}), 400

        # Validar que el área sea correcta
        modelo_asistencia = TABLAS_ASISTENCIA.get(area.upper())
        if not modelo_asistencia:
            print(f"ERROR: Área no válida: {area}")
            return jsonify({"error": f"Área no válida: {area}"}), 400

        # Convertir fechas de string a objeto datetime
        fecha_inicio_dt = datetime.strptime(str(fecha_inicio)[:10], "%Y-%m-%d")
        fecha_fin_dt = datetime.strptime(str(fecha_fin)[:10], "%Y-%m-%d")

        if fecha_inicio_dt > fecha_fin_dt:
            return jsonify({"error": "La fecha de inicio no puede ser mayor que la fecha de fin"}), 400

        q = db.session.query(
            modelo_asistencia.id_empleado,
            modelo_asistencia.dni,
            modelo_asistencia.nombres,
            modelo_asistencia.cargo,
            modelo_asistencia.fec_asist,
            modelo_asistencia.estado,
            modelo_asistencia.pasajes,
            modelo_asistencia.viaticos,
            modelo_asistencia.ruta,
            modelo_asistencia.justificacion,
        ).filter(
            modelo_asistencia.fec_asist.between(fecha_inicio_dt.date(), fecha_fin_dt.date())
        )
        if filtro_emp_id and str(filtro_emp_id).isdigit():
            q = q.filter(modelo_asistencia.id_empleado == int(filtro_emp_id))

        empleados = q.all()
        ids_emp = [e.id_empleado for e in empleados if e.id_empleado]
        quiosco_map = _mapa_origen_quiosco(ids_emp, fecha_inicio_dt, fecha_fin_dt)
        emp_nombre_map = {
            e.id_empleado: e.nombre_completo
            for e in Empleado.query.filter(Empleado.id_empleado.in_(set(ids_emp))).all()
        } if ids_emp else {}

        # Estructurar los datos para el JSON de respuesta
        empleados_dict = {}

        for empleado in empleados:
            clave = empleado.id_empleado or empleado.dni
            if clave not in empleados_dict:
                empleados_dict[clave] = {
                    "id_empleado": empleado.id_empleado,
                    "dni": empleado.dni,
                    "nombres": emp_nombre_map.get(empleado.id_empleado) or empleado.nombres,
                    "cargo": empleado.cargo,
                    "asistencia": {},
                    "pasajes": {},
                    "viaticos": {},
                    "rutas": {},
                    "justificaciones": {},
                    "origen_dia": {},
                }

            if empleado.fec_asist:
                dia = empleado.fec_asist.strftime("%Y-%m-%d")
                empleados_dict[clave]["asistencia"][dia] = empleado.estado or ""
                empleados_dict[clave]["pasajes"][dia] = str(empleado.pasajes or "")
                empleados_dict[clave]["viaticos"][dia] = str(empleado.viaticos or "")
                empleados_dict[clave]["rutas"][dia] = empleado.ruta or ""
                if empleado.justificacion:
                    empleados_dict[clave]["justificaciones"][dia] = str(empleado.justificacion).strip()
                q_info = (quiosco_map.get(int(empleado.id_empleado), {}).get(dia)
                          if empleado.id_empleado else None)
                if q_info:
                    empleados_dict[clave]["origen_dia"][dia] = q_info

        lista_ordenada = sorted(empleados_dict.values(), key=lambda x: (x.get("nombres") or "").upper())
        return jsonify(lista_ordenada)

    except Exception as e:
        error_trace = traceback.format_exc()
        print(f"ERROR INTERNO DEL SERVIDOR:\n{error_trace}")
        return jsonify({"error": "Error interno del servidor", "detalle": str(e)}), 500
    

def formatear_nombre_visual(nombre_completo):
    if not nombre_completo:
        return ""

    # Limpiamos espacios extra
    nombre_limpio = " ".join(nombre_completo.split())
    partes = nombre_limpio.split(' ')

    # Si tiene 1 o 2 palabras, no hay mucho que reordenar
    if len(partes) < 3:
        return nombre_limpio

    nombres_comunes = [
        'JUAN', 'JOSE', 'LUIS', 'CARLOS', 'JULIO', 'JORGE', 'VICTOR', 'ROBERTO', 
        'MIGUEL', 'CESAR', 'PEDRO', 'MANUEL', 'JESUS', 'FRANCISCO', 'ALDAIR', 
        'KEVIN', 'BRAYAN', 'DIEGO', 'RENZO', 'EDGAR', 'OSCAR', 'FERNANDO', 
        'CRISTIAN', 'CHRISTIAN', 'MARIA', 'ROSA', 'ANA', 'CARMEN', 'LUZ', 
        'FLOR', 'RUTH', 'DIANA', 'CLAUDIA', 'MILAGROS', 'LEYSER', 'OSMAN', 
        'EDINSON', 'YERSON', 'JEFERSON', 'ERIKA', 'EVA', 'MARIBEL', 'JAIME',
        'RAUL', 'JERRY', 'DANTE', 'ADRIANA', 'ISABEL'
    ]

    # Evaluamos si la primera palabra es un nombre común
    empieza_con_nombre = partes[0].upper() in nombres_comunes

    if empieza_con_nombre:
        if len(partes) == 3:
            return f"{partes[1]} {partes[2]} {partes[0]}"
        elif len(partes) == 4:
            return f"{partes[2]} {partes[3]} {partes[0]} {partes[1]}"
        else:
            nombres = " ".join(partes[:-2])
            apellidos = " ".join(partes[-2:])
            return f"{apellidos} {nombres}"

    return nombre_limpio


@app.route('/api/getAsistenciaCompleta', methods=['POST'])
def get_asistencia_completa():
    data = request.get_json() or {}

    # Validación de parámetros requeridos
    if 'fechaInicio' not in data or 'fechaFin' not in data:
        return jsonify({"error": "Se requieren los campos 'fechaInicio' y 'fechaFin'"}), 400

    fechaInicio = str(data['fechaInicio'])[:10]
    fechaFin = str(data['fechaFin'])[:10]
    filtro_emp_id = data.get('id_empleado') or data.get('empleado_id')

    # Validar que la fecha de inicio no sea mayor a la fecha de fin
    d_ini = datetime.strptime(fechaInicio, "%Y-%m-%d").date()
    d_fin = datetime.strptime(fechaFin, "%Y-%m-%d").date()
    if d_ini > d_fin:
        return jsonify({"error": "La fecha de inicio no puede ser mayor que la fecha de fin"}), 400

    # Modelos por área (todas las 9 áreas)
    modelos = {
        "empleado_inspecciones": EmpleadoInspecciones,
        "empleado_lectura": EmpleadoLectura,
        "empleado_distribucion": EmpleadoDistribucion,
        "empleado_catastro": EmpleadoCatastro,
        "empleado_persuasivas": EmpleadoPersuasivas,
        "empleado_medidores": EmpleadoMedidores,
        "empleado_recaudacion": EmpleadoRecaudacion,
        "empleado_norte": EmpleadoNorte,
        "empleado_administrativo": EmpleadoAdministrativo
    }

    asistencia_completa = {}
    emp_map_completo = {e.id_empleado: e for e in Empleado.query.all()}

    for area, modelo in modelos.items():
        q = modelo.query.filter(modelo.fec_asist.between(d_ini, d_fin))
        if filtro_emp_id and str(filtro_emp_id).isdigit():
            q = q.filter(modelo.id_empleado == int(filtro_emp_id))
        registros = q.all()

        asistencia_completa[area] = []
        vistos = set()
        for registro in registros:
            fec_str = registro.fec_asist.strftime('%Y-%m-%d') if registro.fec_asist else None
            clave_dup = (registro.id_empleado or registro.dni, fec_str)
            if clave_dup in vistos:
                continue
            vistos.add(clave_dup)

            emp_ref = emp_map_completo.get(registro.id_empleado) if registro.id_empleado else None
            if emp_ref and (emp_ref.apellidos or "").strip():
                nombre_ordenado = emp_ref.nombre_completo
            else:
                nombre_ordenado = formatear_nombre_visual(
                    emp_ref.nombre_completo if emp_ref else registro.nombres
                )
            asistencia_completa[area].append({
                "id": getattr(registro, f"id_{area}", None),
                "id_empleado": registro.id_empleado,
                "nombres": nombre_ordenado,
                "dni": registro.dni,
                "cargo": registro.cargo,
                "area_global": area,
                "area": (registro.area or "").strip(),
                "mes": registro.mes,
                "fec_asist": fec_str,
                "estado": registro.estado or "-",
                "pasajes": registro.pasajes if registro.pasajes is not None else "0",
                "ruta": registro.ruta or "-",
                "viaticos": float(registro.viaticos) if registro.viaticos is not None else 0.0,
                "cod_ope": registro.cod_ope
            })

        asistencia_completa[area] = sorted(
            asistencia_completa[area],
            key=lambda x: ((x["nombres"] or "").upper(), x["fec_asist"] or "")
        )

    # Generar y devolver el archivo Excel
    return generar_reporte_excel(asistencia_completa, fechaInicio, fechaFin)

def safe_float(value):
    """Convierte un valor a float si es numérico, de lo contrario devuelve 0.0"""
    try:
        if isinstance(value, (int, float)):
            return float(value)
        elif isinstance(value, str):
            value = value.strip().replace(",", ".")  # Si tiene coma, la cambia por punto
            if value.replace('.', '', 1).isdigit():  # Verifica si es un número
                return float(value)
        return 0.0  # Si no es numérico, retorna 0.0
    except (ValueError, TypeError):
        return 0.0



def generar_reporte_excel(datos, fechaInicio, fechaFin):
    wb = Workbook()

    # Paleta de colores para cada área global
    colores_areas = {
        "empleado_catastro": "fff700",
        "empleado_distribucion": "8bff00",
        "empleado_inspecciones": "ffaa00",  
        "empleado_lectura": "00fff3",
        "empleado_medidores": "ffd586",        
        "empleado_persuasivas": "ff7fe6",    
        "empleado_recaudacion": "528cff",
        "empleado_norte": "95b8ee",  
        "empleado_administrativo": "bad931" 
    }

    # Paleta de colores para los estados en la hoja "Asistencias"
    colores_estados = {
        "A": "92D050",   # Verde claro clásico (Inconfundible)
        "T": "FFD966",   # Ámbar suave (Tardanza)
        "MJ": "FCE4D6",  # Durazno suave (Media Jornada)
        "F": "FF5050",   # Rojo coral suave (Salta a la vista)
        "DT": "FFC000",  # Naranja ámbar
        "FT": "FFFF00",  # Amarillo brillante
        "LG": "9BC2E6",  # Azul cielo pálido
        "DM": "B4A7D6",  # Morado lila (Suave pero claro)
        "V": "00B0F0",   # Celeste agua brillante (No se confunde con A)
        "LSG": "FF99CC", # Rosa chicle (Distinto de la F)
        "SU": "C4BD97",  # Ocre apagado / Verde oliva
        "CE": "D9D9D9",  # Gris plata (Neutro)
        "FG": "DA9694",  # Rosa viejo / Salmón oscuro
        "LD": "4BACC6",  # Azul acero 
        "DC": "FCD5B4",  # Melocotón pálido (Rompe con los azules y verdes)
        "AP": "E26B0A",  # Naranja ladrillo
        "LP": "B2A1C7",  # Lavanda oscuro
        "TC": "93CDDD"
    }

    # Diccionario de colores para empleados con área diferente a su área global
    colores_areas_especificas = {
        "CATASTRO": "ffe683",
        "PERSUASIVAS": "ffb5f1",
        "TOMA DE ESTADO": "a6eae7",
        "INSPECCIONES": "ffaa59",
        "DISTRIBUCION": "cae39c",
        "MEDICION": "cead6f",
        "RECAUDACION": "a2bbeb",
        "NORTE": "95b8ee",
        "ADMINISTRATIVO": "adb781",
        "ADMINSTRATIVO": "adb781",
    }
    
    orden_areas = [
    "empleado_lectura",
    "empleado_catastro",
    "empleado_persuasivas",
    "empleado_inspecciones",
    "empleado_distribucion",
    "empleado_medidores",
    "empleado_recaudacion",
    "empleado_norte",
    "empleado_administrativo"
]

    # Estilo de bordes negros
    borde_negro = Border(
        left=Side(style="thin", color="000000"),
        right=Side(style="thin", color="000000"),
        top=Side(style="thin", color="000000"),
        bottom=Side(style="thin", color="000000")
    )

    color_domingo = PatternFill(start_color="f17575", end_color="f17575", fill_type="solid")

    # Obtener fechas del rango
    fechas = []
    fecha_actual = datetime.strptime(fechaInicio, "%Y-%m-%d")
    fecha_fin = datetime.strptime(fechaFin, "%Y-%m-%d")

    while fecha_actual <= fecha_fin:
        fechas.append(fecha_actual.strftime("%Y-%m-%d"))
        fecha_actual += timedelta(days=1)

    # Crear hojas para cada tipo de datos
    hojas = {
        "Asistencias": "estado",
        "Pasajes": "pasajes",
        "Viáticos": "viaticos",
        "Rutas": "ruta"
    }

    for nombre_hoja, campo in hojas.items():
        ws = wb.create_sheet(title=nombre_hoja)


        # 🔹 Definir estilos para la cabecera
        cabecera_fill = PatternFill(start_color="0891B2", end_color="0891B2", fill_type="solid")
        cabecera_font = Font(bold=True, color="FFFFFF", size=10)
        cabecera_alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

        # 🔹 Agrupar las fechas por mes (portable en Windows y Linux, sin locale global)
        meses = defaultdict(list)
        for col_idx, fecha in enumerate(fechas, start=7):  # Desde la columna 7 en adelante
            f_dt = datetime.strptime(fecha, "%Y-%m-%d")
            mes_clave = f"{MESES_ES_NOMBRES.get(f_dt.month, '')} {f_dt.year}"
            meses[mes_clave].append(col_idx)

        # 🔹 Insertar fila para los nombres de los meses
        ws.insert_rows(1)

        # 🔹 Aplicar los nombres de los meses fusionando las celdas correspondientes
        mes_font = Font(bold=True, size=10, color="FFFFFF")
        mes_alignment = Alignment(horizontal="center", vertical="center")
        mes_fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")

        for mes, columnas in meses.items():
            inicio_c = get_column_letter(columnas[0])
            fin_c = get_column_letter(columnas[-1])
            if columnas[0] != columnas[-1]:
                ws.merge_cells(f"{inicio_c}1:{fin_c}1")
            celda_mes = ws[f"{inicio_c}1"]
            celda_mes.value = mes
            celda_mes.font = mes_font
            celda_mes.alignment = mes_alignment
            celda_mes.fill = mes_fill

        ws.row_dimensions[1].height = 22

        # 🔹 Encabezados en la segunda fila (incluyendo "Total" ANTES de escribir)
        encabezado = ["N°", "DNI", "NOMBRES", "CARGO", "ÁREA GLOBAL", "ÁREA"] + [f"{d[-2:]}/{d[5:7]}" for d in fechas]
        if campo in ["pasajes", "viaticos"]:
            encabezado.append("TOTAL")

        for col_idx, valor in enumerate(encabezado, start=1):
            cell = ws.cell(row=2, column=col_idx, value=valor)
            cell.fill = cabecera_fill
            cell.font = cabecera_font
            cell.alignment = cabecera_alignment
            cell.border = borde_negro

        ws.row_dimensions[2].height = 22
        ws.freeze_panes = "G3"

        # Pintar encabezados de domingo en rojo
        for col_idx, fecha in enumerate(fechas, start=7):
            if datetime.strptime(fecha, "%Y-%m-%d").weekday() == 6:
                ws.cell(row=2, column=col_idx).fill = color_domingo

        contador = 1
        
        for area in orden_areas:
            if area in datos:  # Solo iteramos si el área está en el diccionario
                empleados = datos[area]
                empleados_map = {}
                color_fondo = PatternFill(start_color=colores_areas.get(area, "FFFFFF"), 
                                        end_color=colores_areas.get(area, "FFFFFF"), 
                                        fill_type="solid")
                
            for empleado in empleados:
                clave = f"{empleado['dni']}-{area}"
                if clave not in empleados_map:
                    empleados_map[clave] = {
                        "dni": empleado["dni"],
                        "nombres": empleado["nombres"],
                        "cargo": empleado["cargo"],
                        "area_global": area,
                        "area": empleado["area"],
                        "fechas": {fecha: "" for fecha in fechas},
                        "totalMonto": 0
                    }

                emp_data = empleados_map[clave]
                fecha_registro = empleado["fec_asist"]

                if fecha_registro in fechas:
                    if campo == "estado":
                        emp_data["fechas"][fecha_registro] = empleado["estado"] or "-"
                    elif campo == "ruta":
                        emp_data["fechas"][fecha_registro] = empleado["ruta"] or ""
                    elif campo in ["pasajes", "viaticos"]:
                            valor = empleado.get(campo, "")
                            
                            # Verificar si el valor es numérico
                            try:
                                monto = float(valor)
                                es_numero = True
                            except (ValueError, TypeError):
                                es_numero = False

                            # Registrar el valor (número o texto) en la celda
                            if emp_data["fechas"][fecha_registro] == "":
                                emp_data["fechas"][fecha_registro] = valor
                                if es_numero:
                                    emp_data["totalMonto"] += monto
                            else:
                                # Si ya hay un valor y el nuevo es numérico mayor, se actualiza
                                valor_actual = emp_data["fechas"][fecha_registro]
                                try:
                                    monto_actual = float(valor_actual)
                                    if es_numero and monto > monto_actual:
                                        emp_data["totalMonto"] += (monto - monto_actual)
                                        emp_data["fechas"][fecha_registro] = monto
                                except (ValueError, TypeError):
                                    # Si el valor actual no es numérico y el nuevo sí, se mantiene el texto y solo se suma el número al total
                                    if es_numero:
                                        emp_data["totalMonto"] += monto


            for emp in empleados_map.values():
                fila = [
                    contador,
                    emp["dni"],
                    emp["nombres"],
                    emp["cargo"],
                    emp["area_global"],
                    emp["area"]
                ] + [emp["fechas"][fecha] for fecha in fechas]

                if campo in ["pasajes", "viaticos"]:
                    fila.append(emp["totalMonto"])

                ws.append(fila)

                fila_num = ws.max_row
                # Verificar si el empleado tiene un área diferente a su área global
                if emp["area_global"] != emp["area"]:
                    color_area = colores_areas_especificas.get(emp["area"], None)
                    if color_area:
                        color_fondo = PatternFill(start_color=color_area, end_color=color_area, fill_type="solid")
                        for col_idx in range(1, 7):  # Aplicar color a las primeras 6 columnas
                            cell = ws.cell(row=fila_num, column=col_idx)
                            cell.fill = color_fondo  
                            cell.border = borde_negro   # Aplicar borde negro

                contador += 1

        # Aplicar colores a los estados en la hoja "Asistencias"
        if nombre_hoja == "Asistencias":
            for row in ws.iter_rows(min_row=3, min_col=7, max_col=6 + len(fechas)):
                for cell in row:
                    estado = str(cell.value or "").strip().upper()
                    if estado in colores_estados:
                        color_hex = colores_estados[estado]
                        cell.fill = PatternFill(start_color=color_hex, end_color=color_hex, fill_type="solid")
                        cell.font = Font(bold=True, color="000000")
                        cell.alignment = Alignment(horizontal="center", vertical="center")

        # 🔹 Pintar de rojo las columnas de domingo (sin borrar color de DT/FT/A/T cuando sí trabajaron)
        for col_idx, fecha in enumerate(fechas, start=7):
            if datetime.strptime(fecha, "%Y-%m-%d").weekday() == 6:
                ws.cell(row=2, column=col_idx).fill = color_domingo
                for row in ws.iter_rows(min_row=3, max_row=ws.max_row, min_col=col_idx, max_col=col_idx):
                    for cell in row:
                        val_str = str(cell.value or "").strip().upper()
                        if nombre_hoja == "Asistencias" and val_str in colores_estados:
                            continue
                        cell.fill = color_domingo

        # Auto-ancho de columnas
        for col_idx in range(1, ws.max_column + 1):
            col_ltr = get_column_letter(col_idx)
            if col_idx >= 7 and col_idx < 7 + len(fechas):
                ws.column_dimensions[col_ltr].width = 6.5 if nombre_hoja != "Rutas" else 14
            else:
                max_len = max((len(str(ws.cell(row=r, column=col_idx).value or "")) for r in range(2, ws.max_row + 1)), default=8)
                ws.column_dimensions[col_ltr].width = min(max(max_len + 3, 8), 36)

    # Aplicar bordes a las 4 hojas base (Asistencias, Pasajes, Viáticos, Rutas)
    for hoja in list(wb.sheetnames):
        if hoja == "Sheet":
            continue
        ws = wb[hoja]
        for row in ws.iter_rows():
            for cell in row:
                cell.border = borde_negro
                cell.font = Font(
                    name=cell.font.name,
                    size=9,
                    bold=cell.font.bold,
                    italic=cell.font.italic,
                    color=cell.font.color
                )

    # Consolidar asistencias en UNA sola hoja "Consolidado" (fuera del bucle de hojas)
    if "Consolidado" in wb.sheetnames:
        del wb["Consolidado"]

    ws_consolidado = wb.create_sheet(title="Consolidado")

    encabezado_consolidado = ["N°", "DNI", "NOMBRES", "CARGO", "ÁREA GLOBAL", "ÁREA"] + [f"{d[-2:]}/{d[5:7]}" for d in fechas]
    cabecera_fill_cons = PatternFill(start_color="0891B2", end_color="0891B2", fill_type="solid")
    cabecera_font_cons = Font(bold=True, color="FFFFFF", size=9)
    cabecera_align_cons = Alignment(horizontal="center", vertical="center")

    for col_idx, valor in enumerate(encabezado_consolidado, start=1):
        cell = ws_consolidado.cell(row=1, column=col_idx, value=valor)
        cell.fill = cabecera_fill_cons
        cell.font = cabecera_font_cons
        cell.alignment = cabecera_align_cons
    ws_consolidado.freeze_panes = "G2"

    mapa_areas = {
        "empleado_lectura": "TOMA DE ESTADO",
        "empleado_catastro": "CATASTRO",
        "empleado_persuasivas": "PERSUASIVAS",
        "empleado_inspecciones": "INSPECCIONES",
        "empleado_distribucion": "DISTRIBUCION",
        "empleado_medidores": "MEDICION",
        "empleado_recaudacion": "RECAUDACION",
        "empleado_norte": "NORTE",
        "empleado_administrativo": "ADMINISTRATIVO"
    }

    consolidado_map = {}
    for area, empleados in datos.items():
        area_nombre = mapa_areas.get(area, area)
        for empleado in empleados:
            dni = empleado["dni"]
            clave = f"{dni}-{empleado['nombres']}"
            if clave not in consolidado_map:
                consolidado_map[clave] = {
                    "dni": dni,
                    "nombres": empleado["nombres"],
                    "cargo": empleado["cargo"],
                    "area_global": area_nombre,
                    "area": empleado["area"] or area_nombre,
                    "fechas": {fecha: "" for fecha in fechas}
                }
            fecha_registro = empleado["fec_asist"]
            if fecha_registro in fechas:
                estado = empleado["estado"] or "-"
                consolidado_map[clave]["fechas"][fecha_registro] = estado
            if area_nombre == (empleado["area"] or "").upper():
                consolidado_map[clave]["area"] = empleado["area"]

    consolidado_ordenado = sorted(consolidado_map.values(), key=lambda x: (x["area"] or "", x["nombres"] or ""))

    colores_estados_1 = dict(colores_estados)
    colores_areas_especificas_1 = dict(colores_areas_especificas)

    contador = 1
    for empleado in consolidado_ordenado:
        fila = [
            contador,
            empleado["dni"],
            empleado["nombres"],
            empleado["cargo"],
            empleado["area_global"],
            empleado["area"]
        ] + [empleado["fechas"][fecha] for fecha in fechas]
        ws_consolidado.append(fila)
        contador += 1

    for fila in ws_consolidado.iter_rows(min_row=2, max_row=ws_consolidado.max_row, min_col=7, max_col=6 + len(fechas)):
        for celda in fila:
            estado = str(celda.value or "").strip().upper()
            if estado in colores_estados_1:
                color_hex = colores_estados_1[estado]
                celda.fill = PatternFill(start_color=color_hex, end_color=color_hex, fill_type="solid")
                celda.font = Font(bold=True, size=9, color="000000")
                celda.alignment = Alignment(horizontal="center", vertical="center")

    for fila in ws_consolidado.iter_rows(min_row=2, max_row=ws_consolidado.max_row, min_col=1, max_col=6):
        area_v = str(fila[5].value or "").strip().upper()
        if area_v in colores_areas_especificas_1:
            color_hex = colores_areas_especificas_1[area_v]
            for celda in fila:
                celda.fill = PatternFill(start_color=color_hex, end_color=color_hex, fill_type="solid")

    rojo_domingo = PatternFill(start_color="E15858", end_color="E15858", fill_type="solid")
    for idx, fecha in enumerate(fechas):
        if datetime.strptime(fecha, "%Y-%m-%d").weekday() == 6:
            columna_domingo = 7 + idx
            ws_consolidado.cell(row=1, column=columna_domingo).fill = rojo_domingo
            for fila in ws_consolidado.iter_rows(min_row=2, max_row=ws_consolidado.max_row, min_col=columna_domingo, max_col=columna_domingo):
                for celda in fila:
                    if str(celda.value or "").strip().upper() in colores_estados_1:
                        continue
                    celda.fill = rojo_domingo

    for row in ws_consolidado.iter_rows():
        for cell in row:
            cell.border = borde_negro
            cell.font = Font(
                name=cell.font.name,
                size=9,
                bold=cell.font.bold,
                italic=cell.font.italic,
                color=cell.font.color
            )

    for col_idx, column_cells in enumerate(ws_consolidado.columns, start=1):
        col_ltr = get_column_letter(col_idx)
        if col_idx >= 7:
            ws_consolidado.column_dimensions[col_ltr].width = 6.5
        else:
            length = max((len(str(cell.value or "")) for cell in column_cells), default=8)
            ws_consolidado.column_dimensions[col_ltr].width = min(max(length + 3, 8), 36)
    

    # Crear una nueva hoja llamada "Consolidado_Pasajes"
    if "consolidado_pasajes" in wb.sheetnames:
        del wb["consolidado_pasajes"]
    ws_consolidado_pasajes = wb.create_sheet(title="consolidado_pasajes")

    # Definir encabezados para "consolidado_pasajes"
    encabezado_pasajes = ["N°", "DNI", "NOMBRES", "CARGO", "ÁREA GLOBAL", "ÁREA"] + [f"{d[-2:]}/{d[5:7]}" for d in fechas]
    encabezado_pasajes.append("Total Pasajes")

    # Estilo de encabezado
    cabecera_fill_pasajes = PatternFill(start_color="327BC0", end_color="327BC0", fill_type="solid")  # Color azul #327bc0
    cabecera_font_pasajes = Font(bold=True, color="FFFFFF")  # Texto blanco y en negrita
    cabecera_alignment_pasajes = Alignment(horizontal="center", vertical="center")

    # Aplicar encabezado con estilo
    for col_idx, valor in enumerate(encabezado_pasajes, start=1):
        cell = ws_consolidado_pasajes.cell(row=1, column=col_idx, value=valor)
        cell.fill = cabecera_fill_pasajes
        cell.font = Font(bold=True, color="FFFFFF", size=9)  # Negrita, blanco y tamaño 9
        cell.alignment = cabecera_alignment_pasajes
        cell.border = borde_negro

    # Ordenar las áreas alfabéticamente para el consolidado
    empleados_por_area_pasajes = defaultdict(list)
    for area, empleados in datos.items():
        for empleado in empleados:
            empleados_por_area_pasajes[empleado["area"]].append(empleado)

    areas_ordenadas_pasajes = sorted(empleados_por_area_pasajes.keys())

    contador = 1
    for area in areas_ordenadas_pasajes:
        empleados = empleados_por_area_pasajes[area]
        empleados_map = {}

        for empleado in empleados:
            clave = f"{empleado['dni']}-{empleado['area']}"
            if clave not in empleados_map:
                empleados_map[clave] = {
                    "dni": empleado["dni"],
                    "nombres": empleado["nombres"],
                    "cargo": empleado["cargo"],
                    "area_global": empleado["area_global"],
                    "area": empleado["area"],
                    "fechas": {fecha: 0.0 for fecha in fechas},
                    "totalMonto": 0.0
                }

            emp_data = empleados_map[clave]
            fecha_registro = empleado["fec_asist"]

            if fecha_registro in fechas:
                valor_pasaje = empleado.get("pasajes", "")
                fecha_registro = empleado["fec_asist"]

                # Intentar convertir a número, si no se puede, dejar como texto
                try:
                    monto = float(valor_pasaje)
                    es_numero = True
                except (ValueError, TypeError):
                    es_numero = False

                # Procesar el valor para la fecha correspondiente
                if emp_data["fechas"][fecha_registro] in [0.0, ""]:
                    emp_data["fechas"][fecha_registro] = valor_pasaje
                    if es_numero:
                        emp_data["totalMonto"] += monto
                else:
                    # Si ya hay un valor y el nuevo es numérico mayor, actualizar
                    valor_actual = emp_data["fechas"][fecha_registro]
                    try:
                        monto_actual = float(valor_actual)
                        if es_numero and monto > monto_actual:
                            emp_data["totalMonto"] += (monto - monto_actual)
                            emp_data["fechas"][fecha_registro] = monto
                    except (ValueError, TypeError):
                        # Si el valor actual es texto y el nuevo es numérico, sumar al total sin cambiar el texto
                        if es_numero:
                            emp_data["totalMonto"] += monto


        for emp in empleados_map.values():
            fila = [
                contador,
                emp["dni"],
                emp["nombres"],
                emp["cargo"],
                emp["area_global"],
                emp["area"]
            ] + [emp["fechas"][fecha] if emp["fechas"][fecha] != 0 else "" for fecha in fechas]

            fila.append(emp["totalMonto"] if emp["totalMonto"] != 0 else "")
            ws_consolidado_pasajes.append(fila)

            fila_num = ws_consolidado_pasajes.max_row
            # Aplicar color a las áreas específicas
            if emp["area_global"] != emp["area"]:
                color_area = colores_areas_especificas_1.get((emp["area"] or "").strip().upper(), None)
                if color_area:
                    color_fondo = PatternFill(start_color=color_area, end_color=color_area, fill_type="solid")
                    for col_idx in range(1, 7):
                        cell = ws_consolidado_pasajes.cell(row=fila_num, column=col_idx)
                        cell.fill = color_fondo
                        cell.border = borde_negro

            contador += 1

    # Pintar columnas de domingos en rojo
    for col_idx, fecha in enumerate(fechas, start=7):
        if datetime.strptime(fecha, "%Y-%m-%d").weekday() == 6:
            for row in ws_consolidado_pasajes.iter_rows(min_row=1, max_row=ws_consolidado_pasajes.max_row, min_col=col_idx, max_col=col_idx):
                for cell in row:
                    cell.fill = color_domingo

    # Bordes, fuente, inmovilizar paneles y auto-ancho
    ws_consolidado_pasajes.freeze_panes = "G2"
    for row in ws_consolidado_pasajes.iter_rows(min_row=2, max_row=ws_consolidado_pasajes.max_row, min_col=1, max_col=len(encabezado_pasajes)):
        for cell in row:
            cell.border = borde_negro
            cell.font = Font(size=9)
    for col_idx in range(1, len(encabezado_pasajes) + 1):
        col_ltr = get_column_letter(col_idx)
        if 7 <= col_idx < 7 + len(fechas):
            ws_consolidado_pasajes.column_dimensions[col_ltr].width = 7
        else:
            max_len = max((len(str(ws_consolidado_pasajes.cell(row=r, column=col_idx).value or "")) for r in range(1, ws_consolidado_pasajes.max_row + 1)), default=8)
            ws_consolidado_pasajes.column_dimensions[col_ltr].width = min(max(max_len + 3, 8), 36)



    # Eliminar la hoja vacía por defecto
    wb.remove(wb["Sheet"])

    # Guardar en memoria y devolver el archivo
    output = BytesIO()
    nombre_archivo = f"Reporte_Completo_{fechaInicio.replace('-', '')}_{fechaFin.replace('-', '')}.xlsx"
    wb.save(output)
    output.seek(0)

    return send_file(output, as_attachment=True, download_name=nombre_archivo, mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


@app.route('/api/getConsolidado', methods=['POST'])
def get_consolidado():
    db.session.expire_all()

    data = request.get_json() or {}
    if 'fechaInicio' not in data or 'fechaFin' not in data or 'tipo' not in data:
        return jsonify({"error": "Se requieren los campos 'fechaInicio', 'fechaFin' y 'tipo'"}), 400

    fechaInicio = str(data['fechaInicio'])[:10]
    fechaFin = str(data['fechaFin'])[:10]
    tipo = data['tipo']  # "asistencias" o "pasajes"
    filtro_emp_id = data.get('id_empleado') or data.get('empleado_id')

    if tipo not in ["asistencias", "pasajes"]:
        return jsonify({"error": "Tipo no válido"}), 400

    d_ini = datetime.strptime(fechaInicio, "%Y-%m-%d").date()
    d_fin = datetime.strptime(fechaFin, "%Y-%m-%d").date()
    if d_ini > d_fin:
        return jsonify({"error": "La fecha de inicio no puede ser mayor que la fecha de fin"}), 400

    area_nombre_map = {
        "lectura": "TOMA DE ESTADO",
        "catastro": "CATASTRO",
        "persuasivas": "PERSUASIVAS",
        "inspecciones": "INSPECCIONES",
        "distribucion": "DISTRIBUCION",
        "medidores": "MEDICION",
        "recaudacion": "RECAUDACION",
        "norte": "NORTE",
        "administrativo": "ADMINISTRATIVO",
    }

    modelos = [
        (EmpleadoLectura, "lectura"),
        (EmpleadoCatastro, "catastro"),
        (EmpleadoPersuasivas, "persuasivas"),
        (EmpleadoInspecciones, "inspecciones"),
        (EmpleadoDistribucion, "distribucion"),
        (EmpleadoMedidores, "medidores"),
        (EmpleadoRecaudacion, "recaudacion"),
        (EmpleadoNorte, "norte"),
        (EmpleadoAdministrativo, "administrativo"),
    ]

    fechas = [
        (d_ini + timedelta(days=i)).strftime("%Y-%m-%d")
        for i in range((d_fin - d_ini).days + 1)
    ]
    fechas_set = set(fechas)

    # Recolectar registros en lote sin N+1 sobre Empleado
    registros_todos = []
    emp_ids = set()
    for modelo, nombre_area in modelos:
        q = modelo.query.filter(modelo.fec_asist.between(d_ini, d_fin))
        if filtro_emp_id and str(filtro_emp_id).isdigit():
            q = q.filter(modelo.id_empleado == int(filtro_emp_id))
        filas = q.all()
        for r in filas:
            if r.id_empleado:
                emp_ids.add(r.id_empleado)
                registros_todos.append((nombre_area, r))

    emps_map = (
        {e.id_empleado: e for e in Empleado.query.filter(Empleado.id_empleado.in_(emp_ids)).all()}
        if emp_ids else {}
    )
    quiosco_map = _mapa_origen_quiosco(list(emp_ids), d_ini, d_fin) if tipo == "asistencias" else {}

    consolidado_map = {}
    for nombre_area, registro in registros_todos:
        empleado_actual = emps_map.get(registro.id_empleado)
        if not empleado_actual:
            continue

        clave = empleado_actual.id_empleado
        if clave not in consolidado_map:
            nom_full = (f"{empleado_actual.apellidos or ''} {empleado_actual.nombres or ''}".strip()
                        if empleado_actual.apellidos else (empleado_actual.nombres or ''))
            consolidado_map[clave] = {
                "id_empleado": empleado_actual.id_empleado,
                "dni": empleado_actual.dni,
                "nombres": nom_full,
                "cargo": empleado_actual.cargo,
                "area_global": empleado_actual.area or "-",
                "area": empleado_actual.area or "-",
                "estados": {fecha: "" for fecha in fechas},
                "pasajes": {fecha: "" for fecha in fechas},
                "viaticos": {fecha: 0.0 for fecha in fechas},
                "areas_dia": {fecha: empleado_actual.area or "-" for fecha in fechas},
                "origen_dia": {},
            }

        fecha_registro = registro.fec_asist.strftime('%Y-%m-%d') if registro.fec_asist else None
        if fecha_registro in fechas_set:
            est_val = (registro.estado or "").strip()
            if est_val:
                consolidado_map[clave]["estados"][fecha_registro] = est_val
            q_info = quiosco_map.get(int(empleado_actual.id_empleado), {}).get(fecha_registro)
            if q_info:
                consolidado_map[clave]["origen_dia"][fecha_registro] = q_info

            pas_raw = str(registro.pasajes).strip() if registro.pasajes not in (None, "", "None") else ""
            if pas_raw and pas_raw != "0":
                prev_pas = consolidado_map[clave]["pasajes"][fecha_registro]
                if not prev_pas or safe_float(pas_raw) > safe_float(prev_pas):
                    consolidado_map[clave]["pasajes"][fecha_registro] = pas_raw

            via_val = safe_float(registro.viaticos)
            if via_val > consolidado_map[clave]["viaticos"][fecha_registro]:
                consolidado_map[clave]["viaticos"][fecha_registro] = via_val

            consolidado_map[clave]["areas_dia"][fecha_registro] = area_nombre_map.get(nombre_area, nombre_area)

    consolidado_lista = []
    for idx, empleado in enumerate(sorted(consolidado_map.values(), key=lambda x: (x["area"] or "", x["nombres"] or "")), start=1):
        fila = {
            "n": idx,
            "id_empleado": empleado["id_empleado"],
            "dni": empleado["dni"],
            "nombres": empleado["nombres"],
            "cargo": empleado["cargo"],
            "area_global": empleado["area_global"],
            "area": empleado["area"],
            "origen_dia": empleado["origen_dia"],
        }
        for fecha in fechas:
            fila[fecha] = {
                "estado": empleado["estados"][fecha],
                "pasajes": empleado["pasajes"][fecha] or "0",
                "viaticos": round(empleado["viaticos"][fecha], 2),
                "area_dia": empleado["areas_dia"][fecha],
            }
        consolidado_lista.append(fila)

    return jsonify(consolidado_lista)

### CONSOLIDADO ###

@app.route('/api/getAsistenciaConsolidada', methods=['POST'])
def get_asistencia_consolidada():
    db.session.expire_all()  # refrescar datos

    data = request.get_json()
    if not data or 'fechaInicio' not in data or 'fechaFin' not in data:
        return jsonify({"error": "Se requieren los campos 'fechaInicio' y 'fechaFin'"}), 400

    fechaInicio = data['fechaInicio']
    fechaFin = data['fechaFin']

    if datetime.strptime(fechaInicio, "%Y-%m-%d") > datetime.strptime(fechaFin, "%Y-%m-%d"):
        return jsonify({"error": "La fecha de inicio no puede ser mayor que la fecha de fin"}), 400

    # 🔹 Mapeo para normalizar nombres de área según el frontend
    area_nombre_map = {
        "lectura": "TOMA DE ESTADO",
        "catastro": "CATASTRO",
        "persuasivas": "PERSUASIVAS",
        "inspecciones": "INSPECCIONES",
        "distribucion": "DISTRIBUCION",
        "medidores": "MEDICION",
        "norte": "NORTE"
    }

    modelos = [
        (EmpleadoLectura, "lectura"),
        (EmpleadoCatastro, "catastro"),
        (EmpleadoPersuasivas, "persuasivas"),
        (EmpleadoInspecciones, "inspecciones"),
        (EmpleadoDistribucion, "distribucion"),
        (EmpleadoMedidores, "medidores"),
        (EmpleadoNorte, "norte"),
    ]

    fechas = [
        (datetime.strptime(fechaInicio, "%Y-%m-%d") + timedelta(days=i)).strftime("%Y-%m-%d")
        for i in range((datetime.strptime(fechaFin, "%Y-%m-%d") - datetime.strptime(fechaInicio, "%Y-%m-%d")).days + 1)
    ]

    consolidado_map = {}

    for modelo, nombre_area in modelos:
        registros = modelo.query.filter(modelo.fec_asist.between(fechaInicio, fechaFin)).all()

        for registro in registros:
            empleado_actual = Empleado.query.filter_by(id_empleado=registro.id_empleado).first()
            if not empleado_actual:
                continue  # ignorar empleados eliminados

            nombre_emp = empleado_actual.nombre_completo
            clave = f"{empleado_actual.dni}-{empleado_actual.id_empleado}"
            if clave not in consolidado_map:
                consolidado_map[clave] = {
                    "dni": empleado_actual.dni,
                    "nombres": nombre_emp,
                    "cargo": empleado_actual.cargo,
                    "area_global": empleado_actual.area or "-",
                    "area": empleado_actual.area or "-",
                    "fechas": {fecha: "" for fecha in fechas},
                    "areas_dia": {fecha: empleado_actual.area or "-" for fecha in fechas}
                }

            fecha_registro = registro.fec_asist.strftime('%Y-%m-%d') if registro.fec_asist else None
            if fecha_registro in fechas:
                consolidado_map[clave]["fechas"][fecha_registro] = registro.estado or "-"
                # 🔹 Normalizar el área para que coincida con coloresAreas
                consolidado_map[clave]["areas_dia"][fecha_registro] = area_nombre_map.get(nombre_area, nombre_area)

    # Convertir a lista para el frontend
    consolidado_lista = []
    for idx, empleado in enumerate(sorted(consolidado_map.values(), key=lambda x: (x["area"], (x["nombres"] or "").upper())), start=1):
        fila = {
            "n": idx,
            "dni": empleado["dni"],
            "nombres": empleado["nombres"],
            "cargo": empleado["cargo"],
            "area_global": empleado["area_global"],
            "area": empleado["area"],
        }
        # Agregamos fechas y áreas por día
        for fecha in fechas:
            fila[fecha] = {
                "estado": empleado["fechas"][fecha],
                "area_dia": empleado["areas_dia"][fecha]
            }
        consolidado_lista.append(fila)

    return jsonify(consolidado_lista)


#############BOLETAS################
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
TEMPLATE_PATH = os.path.join(BASE_DIR, 'templates_excel', 'BOLETA.xlsx')
TEMP_PDF_DIR = os.path.join(BASE_DIR, 'static', 'temp_pdfs')
FINAL_PDF_DIR = os.path.join(BASE_DIR, 'static', 'pdfs')

os.makedirs(TEMP_PDF_DIR, exist_ok=True)
os.makedirs(FINAL_PDF_DIR, exist_ok=True)

def get_latest_pdf(directory):
    pdf_files = [f for f in os.listdir(directory) if f.endswith(".pdf")]
    if not pdf_files:
        return None
    pdf_files.sort(key=lambda f: os.path.getctime(os.path.join(directory, f)), reverse=True)
    return os.path.join(directory, pdf_files[0])

@app.route('/generar_boletas', methods=['POST'])
def generar_boletas():
    mes = request.form.get('mes')
    fecha_pago = request.form.get('fecha')
    file = request.files.get('file')

    if not mes or not fecha_pago or not file:
        return "Faltan datos requeridos.", 400

    if not os.path.exists(TEMPLATE_PATH):
        return "Plantilla no encontrada.", 404

    try:
        data_wb = load_workbook(BytesIO(file.read()))
        data_ws = data_wb.active

        temp_pdf_files = []

        for index, row in enumerate(data_ws.iter_rows(min_row=2, max_row=data_ws.max_row), start=1):
            wb = load_workbook(TEMPLATE_PATH)
            ws = wb.active

            periodo = f'PERIODO 2025 - {mes.upper()}'
            ws.merge_cells('B15:G15')
            ws.cell(row=15, column=2).value = periodo
            ws['H5'].value = fecha_pago

            data_map = {
                'C': 'C7', 'E': 'C8', 'F': 'C9', 'B': 'C10', 'D': 'C11',
                'G': 'G7','H': 'G8', 'N': 'G10', 'Y': 'G9', 'O': 'G9', 'Z': 'D17',
                'AM': 'D27', 'AW': 'D28', 'AX': 'D29', 'AU': ['G25', 'G29'], 'AY': ['H25', 'H29'], 'AW': ['H23', 'D28']
            }

            # Obtener los valores de las columnas necesarias
            col_aa_index = column_index_from_string('AA') - 1  # Índice de columna AA (Asignación Familiar)
            col_w_index = column_index_from_string('W') - 1    # Índice de columna W (Domingos Trabajados)
            col_al_index = column_index_from_string('AL') - 1  # Índice de columna AH (Monto Domingos)
            col_v_index = column_index_from_string('V') - 1    # Índice de columna V (Feriados Laborados)
            col_ak_index = column_index_from_string('AK') - 1  # Índice de columna AG (Monto Feriados)
            col_an_index = column_index_from_string('AN') - 1  # Índice de columna AJ (Bonificación Afecta)
            col_u_index = column_index_from_string('U') - 1  # Índice de columna AJ (Monto Horas extras)
            col_aj_index = column_index_from_string('AJ') - 1  # Índice de columna AJ (Horas extras)
            col_af_index = column_index_from_string('AF') - 1  # Índice de columna AF (GRATI TRUNCAS)
            col_ag_index = column_index_from_string('AG') - 1  # Índice de columna AG (VACAS TRUNCAS)
            col_ah_index = column_index_from_string('AH') - 1  # Índice de columna AH (CTS TRUNCAS)
            col_q_index = column_index_from_string('Q') - 1  # Índice de columna Q (DESCANSO MEDICO)
            col_r_index = column_index_from_string('R') - 1  # Índice de columna R (LICENCIA PATERNIDAD)
            col_s_index = column_index_from_string('S') - 1  # Índice de columna S (LICENCIA PATERNIDAD)

            col_ao_index = column_index_from_string('AO') - 1  # Índice de columna AO (Aport. Oblig. Prima)
            col_ap_index = column_index_from_string('AP') - 1  # Índice de columna AP (Seguro Oblig. Prima)
            col_ar_index = column_index_from_string('AR') - 1  # Índice de columna AR (Sist. Nac. Pens. DL 19990)
            col_as_index = column_index_from_string('AS') - 1  # Índice de columna AS (Rent. 5ta. Cat. Reten.)
            col_at_index = column_index_from_string('AT') - 1  # Índice de columna AT (Adelantos)

            asig_familiar = row[col_aa_index].value if col_aa_index < len(row) else None
            domingos_trabajados = row[col_w_index].value if col_w_index < len(row) else None
            monto_domingos = row[col_al_index].value if col_al_index < len(row) else None
            feriados_laborados = row[col_v_index].value if col_v_index < len(row) else None
            monto_feriados = row[col_ak_index].value if col_ak_index < len(row) else None
            bonificacion_afecta = row[col_an_index].value if col_an_index < len(row) else None
            monto_extras = row[col_u_index].value if col_u_index < len(row) else None
            horas_extras = row[col_aj_index].value if col_aj_index < len(row) else None
            grati_truncas = row[col_af_index].value if col_af_index < len(row) else None
            vacas_truncas = row[col_ag_index].value if col_ag_index < len(row) else None
            cts_truncas = row[col_ah_index].value if col_ah_index < len(row) else None
            descanso_medico = row[col_q_index].value if col_q_index < len(row) else None
            licencia_paternidad = row[col_r_index].value if col_r_index < len(row) else None
            fallecimiento = row[col_s_index].value if col_s_index < len(row) else None

            aport_oblig_prima = row[col_ao_index].value if col_ao_index < len(row) else 0
            seguro_oblig_prima = row[col_ap_index].value if col_ap_index < len(row) else 0
            sist_nac_pension = row[col_ar_index].value if col_ar_index < len(row) else 0
            renta_5ta = row[col_as_index].value if col_as_index < len(row) else None
            adelantos = row[col_at_index].value if col_at_index < len(row) else None

            # Validaciones para B, C y D (beneficios laborales)
            row_offset = 18  # Comenzamos en la fila 18

            if asig_familiar:  
                ws[f'B{row_offset}'].value = 'ASIG. FAMILIAR LEY NRO. 25129'
                ws[f'D{row_offset}'].value = asig_familiar
                row_offset += 1  

            if domingos_trabajados:  
                ws[f'B{row_offset}'].value = 'DOMINGOS TRABAJADOS'
                ws[f'C{row_offset}'].value = domingos_trabajados
                ws[f'D{row_offset}'].value = monto_domingos if monto_domingos else ""
                row_offset += 1  

            if feriados_laborados:  
                ws[f'B{row_offset}'].value = 'FERIADOS LABORADOS'
                ws[f'C{row_offset}'].value = feriados_laborados
                ws[f'D{row_offset}'].value = monto_feriados if monto_feriados else ""
                row_offset += 1  
            
            if horas_extras:  
                ws[f'B{row_offset}'].value = 'HORAS EXTRAS'
                ws[f'C{row_offset}'].value = horas_extras
                ws[f'D{row_offset}'].value = monto_extras if monto_extras else ""
                row_offset += 1 

            if bonificacion_afecta:  
                ws[f'B{row_offset}'].value = 'BONIFICACIÓN AFECTA'
                ws[f'D{row_offset}'].value = bonificacion_afecta
                row_offset += 1 

            if grati_truncas:  
                ws[f'B{row_offset}'].value = 'GRATIFICACIONES TRUNCAS'
                ws[f'D{row_offset}'].value = grati_truncas
                row_offset += 1

            if vacas_truncas:  
                ws[f'B{row_offset}'].value = 'VACACIONES TRUNCAS'
                ws[f'D{row_offset}'].value = vacas_truncas
                row_offset += 1

            if cts_truncas:  
                ws[f'B{row_offset}'].value = 'CTS TRUNCAS'
                ws[f'D{row_offset}'].value = cts_truncas
                row_offset += 1

            if descanso_medico:  
                ws[f'B{row_offset}'].value = 'DESCANSO MEDICO'
                ws[f'C{row_offset}'].value = descanso_medico
                row_offset += 1 
            
            if licencia_paternidad:  
                ws[f'B{row_offset}'].value = 'LIC. PATERNIDAD'
                ws[f'C{row_offset}'].value = licencia_paternidad
                row_offset += 1

            if fallecimiento:  
                ws[f'B{row_offset}'].value = 'DESC. FALLECIMIENTO'
                ws[f'C{row_offset}'].value = fallecimiento
                row_offset += 1


            # Validaciones para E y H (aportes y descuentos)
            row_e_offset = 17  # Empezamos en la fila 17 para la columna E y H

            if aport_oblig_prima and aport_oblig_prima != 0:  
                ws[f'E{row_e_offset}'].value = 'APORT. OBLIGT. PRIMA'
                ws[f'H{row_e_offset}'].value = aport_oblig_prima
                row_e_offset += 1  

            if seguro_oblig_prima and seguro_oblig_prima != 0:  
                ws[f'E{row_e_offset}'].value = 'SEGURO OBLIGT. PRIMA'
                ws[f'H{row_e_offset}'].value = seguro_oblig_prima
                row_e_offset += 1  

            if (not aport_oblig_prima or aport_oblig_prima == 0) and (not seguro_oblig_prima or seguro_oblig_prima == 0):  
                if sist_nac_pension and sist_nac_pension != 0:  
                    ws[f'E{row_e_offset}'].value = 'SIST. NAC. DE PENSI. DL 19990'
                    ws[f'H{row_e_offset}'].value = sist_nac_pension
                    row_e_offset += 1  

            if renta_5ta:  
                ws[f'E{row_e_offset}'].value = 'RENT. 5TA. CAT. RETEN.'
                ws[f'H{row_e_offset}'].value = renta_5ta
                row_e_offset += 1  

            if adelantos:  
                ws[f'E{row_e_offset}'].value = 'ADELANTOS'
                ws[f'H{row_e_offset}'].value = adelantos




            for col, target in data_map.items():
                col_index = column_index_from_string(col) - 1
                if col_index < len(row):  # Verificar que la columna existe en la fila
                    value = row[col_index].value
                    print(f"Columna: {col} (Índice {col_index}) -> Valor obtenido: {value}")
                    if value:
                        targets = target if isinstance(target, list) else [target]
                        for tgt in targets:
                            cell = ws[tgt]
                            if isinstance(cell, MergedCell):
                                for merged_range in ws.merged_cells.ranges:
                                    if tgt in merged_range.coord:
                                        top_left_cell = ws.cell(row=merged_range.min_row, column=merged_range.min_col)
                                        top_left_cell.value = value
                                        break
                            else:
                                cell.value = value

            with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as temp_excel:
                wb.save(temp_excel.name)
                temp_excel_path = temp_excel.name

            before_conversion = set(os.listdir(TEMP_PDF_DIR))
            subprocess.run([
                r'C:\Program Files\LibreOffice\program\soffice.exe',
                '--headless', '--convert-to', 'pdf:calc_pdf_Export', '--outdir',
                TEMP_PDF_DIR, temp_excel_path
            ], capture_output=True, text=True)

            time.sleep(2)
            after_conversion = set(os.listdir(TEMP_PDF_DIR))

            new_files = after_conversion - before_conversion
            if new_files:
                temp_pdf_path = os.path.join(TEMP_PDF_DIR, list(new_files)[0])
                temp_pdf_files.append(temp_pdf_path)
                print(f"✅ Archivo PDF generado: {temp_pdf_path}")
            else:
                print(f"❌ Error: No se generó el PDF para {temp_excel_path}")

            os.remove(temp_excel_path)

        final_pdf_path = os.path.join(FINAL_PDF_DIR, f'boletas_{mes}.pdf')
        merger = PdfMerger()

        for pdf_file in temp_pdf_files:
            if os.path.exists(pdf_file):
                merger.append(pdf_file)

        merger.write(final_pdf_path)
        merger.close()

        @after_this_request
        def remove_temp_files(response):
            try:
                for pdf_file in temp_pdf_files:
                    if os.path.exists(pdf_file):
                        os.remove(pdf_file)
            except Exception as e:
                print(f"❌ Error al eliminar archivos temporales: {e}")
            return response

        return send_file(
            final_pdf_path,
            download_name=f'boletas_{mes}.pdf',
            mimetype='application/pdf',
            as_attachment=False
        )

    except Exception as e:
        print(f"❌ Error en el procesamiento: {traceback.format_exc()}")
        return "Error en el procesamiento. Ver logs.", 500


####### REPORTE LECTURAS #######
COLUMNAS_REQUERIDAS = {
    'CLICODFAC': 2,
    'NOMBRE': 3,
    'URBANIZAC': 4,
    'CALLE': 5,
    'CLIMUNRO': 6,
    'MEDCODYGO': 7,
    'LECTURA': 8,
    'FECLEC': 9,
    'OBS1': 11,
    'OBS2': 12,
    'REFUBIME': 15,
    'NEWMED': 16,
    'CICLO': 18,
    'CARGA': 19,
    'ORDENRUTA': 20,
    'TIPOLECTURA': 21,
    'NOMBREOPERADOR': 26,
    'PROMEDIOSEDALIB': 34
}

# Intentamos usar locale en español
try:
    locale.setlocale(locale.LC_TIME, 'es_ES.UTF-8')  # Linux/macOS
except:
    try:
        locale.setlocale(locale.LC_TIME, 'Spanish_Spain.1252')  # Windows
    except:
        pass  # Si falla, usamos traducción manual

# Traducción manual de nombres de meses
MESES_ES = {
    1: 'ENERO', 2: 'FEBRERO', 3: 'MARZO', 4: 'ABRIL',
    5: 'MAYO', 6: 'JUNIO', 7: 'JULIO', 8: 'AGOSTO',
    9: 'SEPTIEMBRE', 10: 'OCTUBRE', 11: 'NOVIEMBRE', 12: 'DICIEMBRE'
}

def combinatoria_xlsx(dfs):
    # Datos fijos
    cols_fijas = ['CLICODFAC', 'NOMBRE', 'URBANIZAC', 'CALLE', 'CICLO', 'CLIMUNRO', 'MEDCODYGO']
    
    # Variables divididas por prioridad de orden
    campos_primero = ['LECTURA', 'OBS1']
    campos_restantes = ['OBS2', 'REFUBIME', 'NEWMED', 'CARGA', 'ORDENRUTA', 'TIPOLECTURA', 'NOMBREOPERADOR']

    meses_a_actualizar = set()

    # Extraer todos los meses y años de cada DataFrame nuevo que vas a subir
    for df in dfs:
        df['FECLEC'] = pd.to_datetime(df['FECLEC'], errors='coerce')
        df['MES'] = df['FECLEC'].dt.month
        df['ANIO'] = df['FECLEC'].dt.year
        meses_a_actualizar.update(set(zip(df['MES'], df['ANIO'])))

    # Diagnóstico antes de concatenar
    for i, df in enumerate(dfs):
        print(f"DataFrame {i}: total filas = {len(df)}, filas con CLICODFAC = {df['CLICODFAC'].notna().sum()}")
        print(f"DataFrame {i} valores únicos CLICODFAC (primeros 10):")
        print(df['CLICODFAC'].unique()[:10])

    df_all = pd.concat(dfs, ignore_index=True)
    base = df_all.dropna(subset=['CLICODFAC'])[cols_fijas].drop_duplicates(subset=['CLICODFAC']).set_index('CLICODFAC')

    # Aquí pones el bloque para debug
    print("Clientes únicos en df_all:", df_all['CLICODFAC'].nunique())
    print("Filas df_all:", df_all.shape[0])

    # Mostrar filas con valores nulos en cols_fijas
    print("Filas con valores nulos en columnas fijas:")
    print(df_all[df_all[cols_fijas].isnull().any(axis=1)][cols_fijas].head(10))

    # Procesar fechas
    df_all['FECLEC'] = pd.to_datetime(df_all['FECLEC'], errors='coerce')
    df_all['MES'] = df_all['FECLEC'].dt.month
    df_all['ANIO'] = df_all['FECLEC'].dt.year
    df_all['MES_NOMBRE'] = df_all['MES'].apply(lambda x: MESES_ES.get(x, ''))

    # Base con datos fijos
    base = df_all[cols_fijas].drop_duplicates(subset=['CLICODFAC'], keep='last')

    data_final = base.copy()

    # Obtener lista ordenada de meses
    meses_ordenados = df_all[['MES', 'ANIO', 'MES_NOMBRE']].drop_duplicates()
    meses_ordenados = meses_ordenados.sort_values(by=['ANIO', 'MES'])

    # Primero agregar campos LECTURA y OBS1 por mes
    for _, row in meses_ordenados.iterrows():
        mes = row['MES']
        anio = row['ANIO']
        mes_nombre = row['MES_NOMBRE']
        df_mes = df_all[(df_all['MES'] == mes) & (df_all['ANIO'] == anio)]

        for campo in campos_primero:
            pivot = df_mes.pivot_table(index='CLICODFAC', values=campo, aggfunc='first')
            if not pivot.empty and pivot.shape[1] == 1:
                pivot.columns = [f"{campo} {mes_nombre}"]
                
                # Si la columna ya existe en data_final, combínalas
                col = pivot.columns[0]
                if col in data_final.columns:
                    # Combina: tomar valores no nulos de pivot, si no usar data_final
                    data_final[col] = data_final[col].combine_first(pivot[col])
                else:
                    data_final = data_final.join(pivot, how='left')

            else:
                print(f"⚠️ Se omitió el campo {campo} para {mes_nombre} porque pivot está vacío o mal formado.")



    # Luego agregar el resto de campos por mes
    for _, row in meses_ordenados.iterrows():
        mes = row['MES']
        anio = row['ANIO']
        mes_nombre = row['MES_NOMBRE']
        df_mes = df_all[(df_all['MES'] == mes) & (df_all['ANIO'] == anio)]

        for campo in campos_restantes:
            pivot = df_mes.pivot_table(index='CLICODFAC', values=campo, aggfunc='first')
            if not pivot.empty and pivot.shape[1] == 1:
                pivot.columns = [f"{campo} {mes_nombre}"]
                
                col = pivot.columns[0]
                if col in data_final.columns:
                    data_final[col] = data_final[col].combine_first(pivot[col])
                else:
                    data_final = data_final.join(pivot, how='left')

            else:
                print(f"⚠️ Se omitió el campo {campo} para {mes_nombre} porque pivot está vacío o mal formado.")


    # --- PROMEDIOSEDALIB: Calcular promedio últimos 5 meses por cliente ---
    # Crear columna auxiliar año-mes para filtrar últimos 5 meses
    df_all['YM'] = df_all['FECLEC'].dt.to_period('M')
    meses_disponibles = df_all['YM'].dropna().unique()
    if len(meses_disponibles) > 0:
        mes_max = df_all['YM'].max()
        ultimos_5_meses = sorted([mes_max - i for i in range(5)])

        df_prom = df_all[df_all['YM'].isin(ultimos_5_meses)][['CLICODFAC', 'PROMEDIOSEDALIB', 'YM']]

        # Convertir PROMEDIOSEDALIB a numérico, ignorar errores
        df_prom['PROMEDIOSEDALIB'] = pd.to_numeric(df_prom['PROMEDIOSEDALIB'], errors='coerce')

        # Calcular promedio por CLICODFAC (ignorando NaN)
        prom_df = df_prom.groupby('CLICODFAC')['PROMEDIOSEDALIB'].mean().round(2).to_frame()

        # Unir al resultado final
        data_final = data_final.join(prom_df, how='left')
    else:
        # Si no hay meses, solo añadir columna vacía
        data_final['PROMEDIOSEDALIB'] = None


    ## --- Calcular CONSUMO/DF correctamente ---
    meses_ordenados_list = meses_ordenados.sort_values(by=['ANIO', 'MES']).reset_index(drop=True)

    for i in range(1, len(meses_ordenados_list)):
        mes_actual = meses_ordenados_list.loc[i, 'MES_NOMBRE']
        mes_anterior = meses_ordenados_list.loc[i - 1, 'MES_NOMBRE']

        lectura_actual_col = f"LECTURA {mes_actual}"
        lectura_anterior_col = f"LECTURA {mes_anterior}"

        if lectura_actual_col in data_final.columns and lectura_anterior_col in data_final.columns:
            print(f"Usando columnas: {lectura_anterior_col} → {lectura_actual_col}")

            # Asegurar valores numéricos
            lectura_actual = pd.to_numeric(data_final[lectura_actual_col], errors='coerce')
            lectura_anterior = pd.to_numeric(data_final[lectura_anterior_col], errors='coerce')

            consumo_df = lectura_actual - lectura_anterior

            print("Ejemplo de cálculo:")
            print(pd.DataFrame({
                lectura_anterior_col: lectura_anterior,
                lectura_actual_col: lectura_actual,
                'CONSUMO/DF': consumo_df
            }).head(10))

            # Borrar columna previa si existe
            if 'CONSUMO/DF' in data_final.columns:
                data_final.drop(columns=['CONSUMO/DF'], inplace=True)

            # Asegurar mínimo 56 columnas
            while len(data_final.columns) < 56:
                data_final[f'FILL_{len(data_final.columns)}'] = None

            # Insertar en posición exacta (índice 56 = columna 57 en Excel = BE)
            data_final.insert(56, 'CONSUMO/DF', consumo_df)

            break  # Solo una vez

    # Paso final: Eliminar columnas FILL_ si se crearon
    data_final = data_final.loc[:, ~data_final.columns.str.startswith('FILL_')]

    data_final.reset_index(inplace=True)

    print("data_final.shape:", data_final.shape)
    print(data_final.head())
    print(data_final.columns)

    
    return data_final

@app.route('/upload', methods=['POST'])
def upload_files():
    area = request.form.get('areas')
    if area != 'TOMA DE ESTADO':
        return "Área no soportada", 400

    files = request.files.getlist('file')
    if not files:
        return "No se subieron archivos", 400

    dfs = []
    total_registros = 0
    nuevos_o_cambios = 0

    for file in files:
        try:
            df = pd.read_excel(file, dtype=str, header=0)
        except Exception as e:
            return f"Error al leer archivo {file.filename}: {str(e)}", 400

        max_col = max(COLUMNAS_REQUERIDAS.values())
        if df.shape[1] < max_col:
            return f"Archivo {file.filename} no tiene suficientes columnas.", 400

        cols_indices = [i-1 for i in COLUMNAS_REQUERIDAS.values()]
        df_subset = df.iloc[:, cols_indices].copy()
        df_subset.columns = COLUMNAS_REQUERIDAS.keys()
        df_subset['FECLEC'] = pd.to_datetime(df_subset['FECLEC'], dayfirst=True, errors='coerce')

        dfs.append(df_subset)

        # -- NUEVO: Borrar registros antiguos del mismo mes/año antes de insertar --
        # Extraer todos los meses y años del df_subset
        meses_anios = df_subset['FECLEC'].dropna().dt.to_period('M').unique()
        for periodo in meses_anios:
            mes = periodo.month
            anio = periodo.year
            print(f"Eliminando registros previos de {mes}/{anio} para archivo {file.filename}")
            db.session.query(ReporteLectura).filter(
                db.extract('month', ReporteLectura.FECLEC) == mes,
                db.extract('year', ReporteLectura.FECLEC) == anio
            ).delete()
        db.session.commit()
        # -- FIN NUEVO --

        for _, row in df_subset.iterrows():
            total_registros += 1
            clean_row = {k: (None if pd.isna(v) else v) for k, v in row.items()}

            feclec = clean_row['FECLEC']
            clicodfac = str(clean_row['CLICODFAC']).strip() if clean_row['CLICODFAC'] else None

            if not feclec or not clicodfac:
                continue

            mes = feclec.month
            anio = feclec.year

            # Buscar si ya existe un registro con mismo CLICODFAC y MES/AÑO
            existente = db.session.query(ReporteLectura).filter(
                ReporteLectura.CLICODFAC == clicodfac,
                db.extract('month', ReporteLectura.FECLEC) == mes,
                db.extract('year', ReporteLectura.FECLEC) == anio
            ).first()

            print(f"Procesando: {clicodfac} - {feclec.strftime('%Y-%m-%d')}")

            if existente:
                hay_cambio = False
                for campo, valor_nuevo in clean_row.items():
                    valor_existente = getattr(existente, campo)
                    if str(valor_existente) != str(valor_nuevo):
                        setattr(existente, campo, valor_nuevo)
                        hay_cambio = True

                if hay_cambio:
                    nuevos_o_cambios += 1
                print("Ya existe registro, actualizando")

            else:
                nuevo = ReporteLectura(**clean_row)
                db.session.add(nuevo)
                nuevos_o_cambios += 1
                print("Nuevo registro, agregando")

        db.session.commit()

        hoy = datetime.now()
        fecha_limite = hoy - relativedelta(months=5)

        # Leer todos los datos desde la base de datos y convertirlos en un DataFrame
        registros = ReporteLectura.query.filter(ReporteLectura.FECLEC >= fecha_limite).all()
        df_db = pd.DataFrame([{
            'CLICODFAC': r.CLICODFAC,
            'NOMBRE': r.NOMBRE,
            'URBANIZAC': r.URBANIZAC,
            'CALLE': r.CALLE,
            'CLIMUNRO': r.CLIMUNRO,
            'MEDCODYGO': r.MEDCODYGO,
            'LECTURA': r.LECTURA,
            'FECLEC': r.FECLEC,
            'OBS1': r.OBS1,
            'OBS2': r.OBS2,
            'REFUBIME': r.REFUBIME,
            'NEWMED': r.NEWMED,
            'CICLO': r.CICLO,
            'CARGA': r.CARGA,
            'ORDENRUTA': r.ORDENRUTA,
            'TIPOLECTURA': r.TIPOLECTURA,
            'NOMBREOPERADOR': r.NOMBREOPERADOR,
            'PROMEDIOSEDALIB': r.PROMEDIOSEDALIB
        } for r in registros])

        # Asegurar que FECLEC sea datetime
        df_db['FECLEC'] = pd.to_datetime(df_db['FECLEC'], errors='coerce')

        # Crear columna auxiliar año-mes
        df_db['YM'] = df_db['FECLEC'].dt.to_period('M')

        # Identificar el mes más reciente
        mes_max = df_db['YM'].max()

        # Obtener los últimos 5 meses incluyendo el más reciente
        ultimos_5_meses = [(mes_max - i) for i in range(5)]
        ultimos_5_meses = sorted(ultimos_5_meses)

        # Filtrar el DataFrame
        df_filtrado = df_db[df_db['YM'].isin(ultimos_5_meses)].drop(columns='YM')

        # Generar análisis
        combined_df = combinatoria_xlsx([df_filtrado])
    
    # Agregar columna "FRECUENCIA LLEGADA"
    carga_cols = [col for col in combined_df.columns if col.startswith('CARGA ')]

    def obtener_frecuencia_llegada(row):
        meses_presentes = [col.replace('CARGA ', '') for col in carga_cols if pd.notna(row[col]) and str(row[col]).strip() != '']
        if not meses_presentes:
            return ''
        elif len(meses_presentes) == len(carga_cols):
            return 'COMPLETO'
        elif len(meses_presentes) == 1:
            return f"SOLO {meses_presentes[0]}"
        else:
            return f"SOLO {'-'.join(meses_presentes)}"

    combined_df['FRECUENCIA LLEGADA'] = combined_df.apply(obtener_frecuencia_llegada, axis=1)

    # 1. Detectar columnas tipo "LECTURA MES"
    lectura_cols = [col for col in combined_df.columns if re.match(r'^LECTURA\s+\w+', col)]

    # 2. Evaluar continuidad para cada fila
    def evaluar_continuidad(row):
        valores = [str(row[col]).strip() for col in lectura_cols]
        estados = [bool(v and v != 'nan') for v in valores]

        if all(estados):
            return "LECTURA CONTINUA"
        if not any(estados):
            return "SIN LECTURA"
        if estados[0] and not estados[1] and estados[2:4] == [True, True]:
            return "LECTURA CONTINUA 1"
        if not estados[0] and estados[1] and estados[2] == False:
            return "LECTURA DISCONTINUA 1"
        if estados[0] and estados[1] and not estados[2]:
            return "LECTURA DISCONTINUA 2"
        if not estados[0] and not estados[1] and estados[2]:
            return "PRIMERA LECTURA"
        if estados[0] and not estados[1] and not estados[2]:
            return "LECTURA SOLO FEBRERO"
        return "DISCONTINUO"

    # 3. Agregar la columna nueva
    combined_df["CONTINUIDAD TOMA"] = combined_df.apply(evaluar_continuidad, axis=1)

    # 1. Detectar columnas tipo "OBS1 MES"
    obs1_cols = [col for col in combined_df.columns if re.match(r'^OBS1\s+\w+', col)]

    # 2. Evaluar continuidad de anomalías para cada fila
    def evaluar_cont_anomalia(row):
        valores = [str(row[col]).strip() for col in obs1_cols if str(row[col]).strip() != "" and str(row[col]).strip().lower() != "nan"]
        if len(valores) == 0:
            return "UNICA"
        if all(v == valores[0] for v in valores):
            return "UNICA"
        return "DISTINTA"

    # 3. Agregar la columna nueva
    combined_df["CONTINUIDAD ANOMALIA"] = combined_df.apply(evaluar_cont_anomalia, axis=1)
    

    # --- Reubicar PROMEDIOSEDALIB y CONSUMO/DF correctamente ---
    if 'PROMEDIOSEDALIB' in combined_df.columns and 'CONSUMO/DF' in combined_df.columns:
        # Extraer las columnas que quieres mover
        promedio_col = combined_df['PROMEDIOSEDALIB']
        consumo_col = combined_df['CONSUMO/DF']

        # Eliminar las columnas del DataFrame
        combined_df = combined_df.drop(columns=['PROMEDIOSEDALIB', 'CONSUMO/DF'])

        # Insertar en la posición deseada
        insert_idx = min(55, len(combined_df.columns))
        combined_df.insert(insert_idx, 'PROMEDIOSEDALIB', promedio_col.reset_index(drop=True))

        combined_df.insert(len(combined_df.columns), 'CONSUMO/DF', consumo_col.reset_index(drop=True))
        # BE



    

    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        combined_df.to_excel(writer, index=False, sheet_name='REPORTE')
        workbook = writer.book
        worksheet = writer.sheets['REPORTE']

        # Ajustar ancho de columnas automáticamente según el contenido
        for i, column in enumerate(combined_df.columns, 1):
            max_length = max(
                combined_df[column].astype(str).map(len).max(),
                len(str(column))
            )
            worksheet.column_dimensions[get_column_letter(i)].width = max_length + 2  # Margen extra

        # Ocultar columnas de la R (col 18) a la AZ (col 52)
        for col_idx in range(18, 53):
            col_letter = get_column_letter(col_idx)
            worksheet.column_dimensions[col_letter].hidden = True

            # Mover columna una sola vez
            col_index = combined_df.columns.get_loc("CONTINUIDAD TOMA") + 1
            if col_index != 54:
                worksheet.move_range(
                    f"{get_column_letter(col_index)}1:{get_column_letter(col_index)}{combined_df.shape[0]+1}",
                    cols=54 - col_index
                )

    # Guardar archivo al disco
    output.seek(0)
    output_dir = r"C:\RADIAN\ASISTENCIAS\archivos_generados"
    os.makedirs(output_dir, exist_ok=True)
    output_path = os.path.join(output_dir, 'combinado_toma_de_estado.xlsx')
    with open(output_path, 'wb') as f:
        f.write(output.getvalue())

    return jsonify({
        'message': 'Análisis generado correctamente',
        'download_url': f'/descargar-analisis?archivo=combinado_toma_de_estado.xlsx'
    })


@app.route('/descargar-analisis')
def descargar_analisis():
    archivo = request.args.get('archivo')
    ruta = os.path.join(r"C:\RADIAN\ASISTENCIAS\archivos_generados", archivo)
    print("Buscando archivo en:", ruta)  # Para depuración en consola
    if os.path.exists(ruta):
        return send_file(ruta, as_attachment=True)
    return "Archivo no encontrado", 404


##FOTO CONSULTA
BASE_FOLDER_ORDENES = r"\\192.168.1.201\images\ordenes"
BASE_FOLDER_LECTURAS = r"\\192.168.1.201\images\lecturas"


# Leyenda completa
LEYENDA = {
    "29": "CIERRE ALCANTARILLADO",
    "63": "VERIFICACION ORDEN DRASTICO",
    "27": "CIERRE SIMPLE",
    "28": "CIERRE DRASTICO",
    "73": "VERIFICACION DE ACCION COERCITIVA",
    "64": "VERIFICACION ORDEN OBSTURACION",
    "30": "REAPERTURA SIMPLE",
    "37": "SELLADO DE ALCANTARILLADO",
    "39": "VERIFICACION DE ORDEN",
    "33": "LEVANTAMIENTO ALCANTARILLADO",
    "32": "REAPERTURA ALCANTARILLADO",
    "31": "REAPERTURA DRASTICA",
    "41": "LEVANTAMIENTO ACUEDUCTO",
    "10": "CATASTRO",
    "72": "CATASTRO-FICHA LEVANTADA",
    "22": "SUPERVISION TOMA DE ESTADO",
    "49": "INSTALACION MEDIDORES",
    "56": "NUEVOS SUMINISTROS",
    "45": "MANTENIMIENTO MEDIDORES",
    "47": "VERIFICACION POSTERIOR MEDIDORES",
    "12": "DISTRIBUCION DISPERSO",
    "46": "COMUNICACIÓN VERIFICACION POSTERIOR",
    "48": "COMUNICACIÓN INSTALACION MEDIDORES",
    "50": "COMUNICACION NUEVOS SUMINISTROS",
    "51": "COMUNICACION CARTA VP",
    "52": "COMUNICACION RESULTADO VP",
    "11": "DISTRIBUCION CONTINUO",
    "13": "COMUNICACIÓN TARIFA",
    "14": "COMUNICACIÓN ATENCION",
    "15": "COMUNICACIÓN CONSUMO",
    "16": "COMUNICACIÓN RECUPERO",
    "44": "COMUNICACION MANTENIMIENTO MEDIDORES",
    "17": "COMUNICACIÓN RESOLUCION",
    "23": "COMUNICACION ATIPICAS",
    "3": "INSPECCION",
    "7": "INSPECCION INTERNA ATIPICA USO MULTIPLE",
    "4": "INSPECCION INTERNA RECLAMO USO UNICO",
    "6": "INSPECCION INTERNA ATIPICA USO UNICO",
    "5": "INSPECCION INTERNA RECLAMO USO MULTIPLE",
    "66": "INSPECCION INTERNA TARIFA USO UNICO",
    "67": "INSPECCION INTERNA TARIFA USO MULTIPLE",
    "68": "INSPECCION INTERNA VERIFICACION USO UNICO",
    "69": "INSPECCION INTERNA VERIFICACION USO MULTIPLE",
    "70": "INSPECCION ESPECIAL GEOFONO USO UNICO",
    "71": "INSPECCION ESPECIAL GEOFONO USO MULTIPLE",
    "53": "INSPECCION INTERNA VERIFICACION",
    "59": "INSPECCION EXTERNA MEDICION",
    "55": "INSPECCION TARIFA POR SOLICITUD",
    "21": "INSPECCION EXTERNA RECLAMO",
    "24": "INSPECCION INTERNA TARIFA",
    "54": "INSPECCION EXTERNA VERIFICACION",
    "65": "INSPECCION EXTERNA LEVANTAMIENTO",
    "43": "INSPECCION EXTERNA",
    "19": "INSPECCION INTERNA RECLAMO",
    "18": "INSPECCION INTERNA ATIPICA",
    "9": "INSPECCION EXTERNA ATIPICA",
    "8": "INSPECCION ESPECIAL GEOFONO",
    "36": "REAPERTURA DRASTICA CON PAVIMIENTO",
    "35": "CIERRE DRASTICO SIN PAVIMIENTO",
    "40": "LEVANTAMIENTO ALCANTARILLADO CON PAVIMENTO",
    "34": "CIERRE DRASTICO CON PAVIMIENTO",
    "42": "LEVANTAMIENTO ALCANTARILLADO SIN PAVIMENTO",
    "38": "REAPERTURA DRASTICA SIN PAVIMENTO",
    "26": "LEVANTAMIENTO ACUEDUCTO SIN PAVIMENTO",
    "25": "LEVANTAMIENTO ACUEDUCTO CON PAVIMENTO",
    "928": "SUP CIERRE DRASTICO",
    "973": "SUP VERIFICACION CLIENTE MOROSOS",
    "964": "SUP VERIFICACION ORDEN OBSTURACION",
    "963": "SUP VERIFICACION ORDEN DRASTICO",
    "938": "SUP REAPERTURA DRASTICA SIN PAVIMENTO",
    "936": "SUP REAPERTURA DRASTICA CON PAVIMIENTO",
    "935": "SUP CIERRE DRASTICO SIN PAVIMIENTO",
    "934": "SUP CIERRE DRASTICO CON PAVIMIENTO",
    "941": "SUP LEVANTAMIENTO ACUEDUCTO",
    "939": "SUP VERIFICACION DE ORDEN",
    "937": "SUP SELLADO DE ALCANTARILLADO",
    "933": "SUP LEVANTAMIENTO ALCANTARILLADO",
    "932": "SUP REAPERTURA ALCANTARILLADO",
    "931": "SUP REAPERTURA DRASTICA",
    "930": "SUP REAPERTURA SIMPLE",
    "929": "SUP CIERRE ALCANTARILLADO",
    "927": "SUP CIERRE SIMPLE",
    "910": "SUP CATASTRO",
    "945": "SUP MANTENIMIENTO MEDIDORES",
    "949": "SUP INSTALACION MEDIDORES",
    "947": "SUP VERIFICACION MEDIDORES",
    "950": "SUP COMUNICACION NUEVOS SUMINISTROS",
    "948": "SUP COMUNICACIÓN INSTALACION MEDIDORES",
    "923": "SUP COMUNICACION ATIPICAS",
    "946": "SUP COMUNICACIÓN VERIFICACION POSTERIOR",
    "917": "SUP COMUNICACIÓN RESOLUCION",
    "916": "SUP COMUNICACIÓN RECUPERO",
    "915": "SUP COMUNICACIÓN CONSUMO",
    "914": "SUP COMUNICACIÓN ATENCION",
    "913": "SUP COMUNICACIÓN TARIFA",
    "951": "SUP CARTA VERIFICACION POSTERIOR",
    "952": "SUP RESULTADO VERIFICACION POSTERIOR",
    "911": "SUP DISTRIBUCION CONTINUO",
    "912": "SUP DISTRIBUCION DISPERSO",
    "944": "SUP COMUNICACION MANTENIMIENTO MEDIDORES",
    "943": "SUP INSPECCION EXTERNA",
    "953": "SUP INSPECCION INTERNA RECLAMO VERIFICACION",
    "954": "SUP INSPECCION EXTERNA RECLAMO VERIFICACION",
    "955": "SUP INSPECCION TARIFA POR SOLICITUD",
    "908": "SUP INSPECCION ESPECIAL GEOFONO",
    "909": "SUP INSPECCION EXTERNA ATIPICA",
    "918": "SUP INSPECCION INTERNA ATIPICA",
    "919": "SUP INSPECCION INTERNA RECLAMO",
    "921": "SUP INSPECCION EXTERNA RECLAMO",
    "959": "SUP INSPECCION EXTERNA MEDICION",
    "965": "SUP INSPECCION EXTERNA LEVANTAMIENTO",
    "904": "SUP INSPECCION INTERNA RECLAMO USO UNICO",
    "905": "SUP INSPECCION INTERNA RECLAMO USO MULTIPLE",
    "906": "SUP INSPECCION INTERNA USO UNICO",
    "907": "SUP INSPECCION INTERNA USO MULTIPLE",
    "924": "SUP INSPECCION INTERNA TARIFA",
    "57": "TOMA DE ESTADOS",
    "58": "RELECTURA",
    "60": "GENERICA",
    "956": "SUP NUEVOS SUMINISTROS",
    "957": "SUP TOMA DE ESTADO",
    "962": "SUP GENERICA",
    "960": "SUP GENERICA",
    "61": "GENERICA",
    "62": "GENERICA",
    "961": "SUP GENERICA",
    "958": "SUP RELECTURA"
}

def formato_fecha_lectura(carpeta):
    if carpeta.isdigit() and len(carpeta) == 6:
        anio = carpeta[:4]
        mes = carpeta[4:]
        mes_nombre = calendar.month_name[int(mes)]
        # Capitalizar solo primera letra y dejar resto en minúsculas
        mes_nombre = mes_nombre.capitalize()
        return f"{mes_nombre} - {anio}"
    return carpeta

def buscar_imagenes_por_codigo_v1(codigo):
    print(f"[LOG] Iniciando búsqueda en índice para código: {codigo}")
    resultados_por_carpeta = {}

    index_actual = obtener_index_actualizado()

    codigo = codigo.strip()
    codigo_sin_ceros = codigo.lstrip("0")

    for entry in index_actual:
        if codigo in entry["filename"] or codigo_sin_ceros in entry["filename"]:

            carpeta = entry["carpeta"]  # puede ser "202505" o "72"
            imagen = entry["filename"]

            if carpeta.isdigit() and len(carpeta) == 6:
                import re
                match = re.search(r'_C(\d+)_', imagen)
                if match:
                    subcarpeta = match.group(1)
                    carpeta_completa = os.path.normpath(os.path.join(carpeta, subcarpeta))
                else:
                    carpeta_completa = carpeta
                leyenda = formato_fecha_lectura(carpeta)  # Fecha con mes capitalizado
                clave_agrupacion = carpeta  # Para ordenamiento
            else:
                carpeta_completa = carpeta
                leyenda = entry.get("leyenda") or LEYENDA.get(carpeta) or carpeta
                clave_agrupacion = carpeta_completa

            if clave_agrupacion not in resultados_por_carpeta:
                resultados_por_carpeta[clave_agrupacion] = {
                    "carpeta": carpeta_completa,
                    "leyenda": leyenda,
                    "imagenes": []
                }

            resultados_por_carpeta[clave_agrupacion]["imagenes"].append(imagen)

    # Separar resultados en dos listas: ordenes (leyenda sin guion) y lecturas (leyenda con guion)
    ordenes = []
    lecturas_subgrupos = []
    for k, v in resultados_por_carpeta.items():
        if " - " in v["leyenda"]:
            lecturas_subgrupos.append(v)
        else:
            ordenes.append(v)

    ordenes.sort(key=lambda x: x["leyenda"])
    lecturas_subgrupos.sort(key=lambda x: x["leyenda"])

    resultados = []
    if lecturas_subgrupos:
        resultados.append({
            "leyenda": "LECTURAS",
            "subgrupos": lecturas_subgrupos
        })
    resultados.extend(ordenes)


    print(f"[LOG] Resultados finales ordenados: {resultados}")
    return resultados

def buscar_imagenes_por_codigo(codigo):
    print(f"[LOG] Buscando imágenes en BD para código: {codigo}")

    resultados_por_carpeta = {}

    codigo = codigo.strip()
    codigo_sin_ceros = codigo.lstrip("0")

    # Query a la base de datos
    imagenes = (
        db.session.query(Imagen)
        .filter(
            Imagen.suministro.in_([codigo, codigo_sin_ceros])
            # Imagen.filename.ilike(f"%{codigo}%") |
            # Imagen.filename.ilike(f"%{codigo_sin_ceros}%")
        )
        .all()
    )

    for img in imagenes:
        carpeta = img.carpeta
        imagen = img.filename

        if carpeta.isdigit() and len(carpeta) == 6:
            import re
            match = re.search(r'_C(\d+)_', imagen)
            if match:
                subcarpeta = match.group(1)
                carpeta_completa = os.path.normpath(os.path.join(carpeta, subcarpeta))
            else:
                carpeta_completa = carpeta

            leyenda = formato_fecha_lectura(carpeta)
            clave_agrupacion = carpeta
        else:
            carpeta_completa = carpeta
            leyenda = img.leyenda or LEYENDA.get(carpeta) or carpeta
            clave_agrupacion = carpeta_completa

        if clave_agrupacion not in resultados_por_carpeta:
            resultados_por_carpeta[clave_agrupacion] = {
                "carpeta": carpeta_completa,
                "leyenda": leyenda,
                "imagenes": []
            }

        resultados_por_carpeta[clave_agrupacion]["imagenes"].append(imagen)

    # Separar ordenes y lecturas
    ordenes = []
    lecturas_subgrupos = []

    for v in resultados_por_carpeta.values():
        if " - " in v["leyenda"]:
            lecturas_subgrupos.append(v)
        else:
            ordenes.append(v)

    ordenes.sort(key=lambda x: x["leyenda"])
    lecturas_subgrupos.sort(key=lambda x: x["leyenda"])

    resultados = []
    if lecturas_subgrupos:
        resultados.append({
            "leyenda": "LECTURAS",
            "subgrupos": lecturas_subgrupos
        })

    resultados.extend(ordenes)

    print(f"[LOG] Resultados finales: {resultados}")
    return resultados


@app.route("/buscar", methods=["POST"])
def buscar():
    data = request.get_json()
    codigo = data.get("codigo", "").strip()

    # completar con ceros a la izquierda hasta 11 dígitos
    codigo = codigo.zfill(11)

    print(f"[LOG] Request recibido para buscar código: {codigo}")

    try:
        resultados = buscar_imagenes_por_codigo(codigo)
        print(f"[LOG] Resultados obtenidos para código {codigo}: {resultados}")
        return jsonify({"resultados": resultados})
    except Exception as e:
        print(f"[ERROR] Error durante búsqueda: {e}")
        return jsonify({"error": str(e)}), 500
    

@app.route('/imagen/<path:subpath>/<archivo>')
def servir_imagen(subpath, archivo):
    # Detectar base_folder según subpath
    # Ejemplo: si subpath empieza con 6 dígitos, es lecturas
    if re.match(r'^\d{6}', subpath):
        base_folder = r"\\192.168.1.201\images\lecturas"
    else:
        base_folder = r"\\192.168.1.201\images\ordenes"

    ruta_absoluta = os.path.join(base_folder, subpath, archivo)
    print("Buscando archivo en:", ruta_absoluta)
    try:
        return send_file(ruta_absoluta)
    except FileNotFoundError:
        print("Archivo no encontrado:", ruta_absoluta)
        return "Imagen no encontrada", 404


## CODIGO PARA VER IMAGENES EN MAPA
@app.route("/buscar-multiples-coincidencias-v1", methods=["POST"])
def buscar_multiples_coincidencias_v1():
    import time
    inicio = time.time()

    data = request.get_json()
    pares = data.get("pares", [])

    if not pares or not isinstance(pares, list):
        return jsonify({"error": "Se requiere una lista de pares de códigos"}), 400

    print(f"[LOG] Búsqueda múltiple de coincidencias para {len(pares)} pares")

    index_actual = obtener_index_actualizado()
    resultados_por_carpeta = {}

    # 🔄 Preparamos todas las combinaciones de búsqueda válidas
    combinaciones = set()
    for par in pares:
        s = par.get("suministro", "").strip()
        i = par.get("inspeccion", "").strip()
        if not s or not i:
            continue
        combinaciones.add((s, i))
        combinaciones.add((s.lstrip("0"), i))
        combinaciones.add((s, i.lstrip("0")))
        combinaciones.add((s.lstrip("0"), i.lstrip("0")))

    for entry in index_actual:
        filename = entry["filename"]
        carpeta = entry["carpeta"]

        for suministro, inspeccion in combinaciones:
            if suministro in filename and inspeccion in filename:
                # Procesar carpeta (no se modifica)
                if carpeta.isdigit() and len(carpeta) == 6:
                    import re
                    match = re.search(r'_C(\d+)_', filename)
                    if match:
                        subcarpeta = match.group(1)
                        carpeta_completa = os.path.normpath(os.path.join(carpeta, subcarpeta))
                    else:
                        carpeta_completa = carpeta
                    leyenda = formato_fecha_lectura(carpeta)
                    clave_agrupacion = carpeta
                else:
                    carpeta_completa = carpeta
                    leyenda = entry.get("leyenda") or LEYENDA.get(carpeta) or carpeta
                    clave_agrupacion = carpeta_completa

                if clave_agrupacion not in resultados_por_carpeta:
                    resultados_por_carpeta[clave_agrupacion] = {
                        "carpeta": carpeta_completa,
                        "leyenda": leyenda,
                        "imagenes": []
                    }

                resultados_por_carpeta[clave_agrupacion]["imagenes"].append(filename)
                break  # no necesitas seguir más con este filename

    # Ordenar resultados
    ordenes = []
    lecturas_subgrupos = []
    for k, v in resultados_por_carpeta.items():
        if " - " in v["leyenda"]:
            lecturas_subgrupos.append(v)
        else:
            ordenes.append(v)

    ordenes.sort(key=lambda x: x["leyenda"])
    lecturas_subgrupos.sort(key=lambda x: x["leyenda"])

    resultados = []
    if lecturas_subgrupos:
        resultados.append({
            "leyenda": "LECTURAS",
            "subgrupos": lecturas_subgrupos
        })
    resultados.extend(ordenes)

    duracion = round(time.time() - inicio, 2)
    print(f"[LOG] Tiempo total de respuesta: {duracion}s")

    return jsonify({"resultados": resultados})

@app.route("/buscar-multiples-coincidencias", methods=["POST"])
def buscar_multiples_coincidencias():
    import time
    import re
    from sqlalchemy import and_, or_

    inicio = time.time()

    data = request.get_json()
    pares = data.get("pares", [])

    if not pares or not isinstance(pares, list):
        return jsonify({"error": "Se requiere una lista de pares de códigos"}), 400

    print(f"[LOG] Búsqueda múltiple BD para {len(pares)} pares")

    # 🔄 combinaciones válidas
    combinaciones = set()
    for par in pares:
        s = par.get("suministro", "").strip()
        i = par.get("inspeccion", "").strip()
        if not s or not i:
            continue

        combinaciones.add((s, i))
        combinaciones.add((s.lstrip("0"), i))
        combinaciones.add((s, i.lstrip("0")))
        combinaciones.add((s.lstrip("0"), i.lstrip("0")))

    if not combinaciones:
        return jsonify({"resultados": []})

    # 🔍 filtros SQL
    filtros = [
        and_(
            Imagen.filename.ilike(f"%{suministro}%"),
            Imagen.filename.ilike(f"%{inspeccion}%")
        )
        for suministro, inspeccion in combinaciones
    ]

    imagenes = (
        db.session.query(Imagen)
        .filter(or_(*filtros))
        .all()
    )

    resultados_por_carpeta = {}

    for img in imagenes:
        filename = img.filename
        carpeta = img.carpeta

        # Lógica original intacta
        if carpeta.isdigit() and len(carpeta) == 6:
            match = re.search(r'_C(\d+)_', filename)
            if match:
                subcarpeta = match.group(1)
                carpeta_completa = os.path.normpath(os.path.join(carpeta, subcarpeta))
            else:
                carpeta_completa = carpeta

            leyenda = formato_fecha_lectura(carpeta)
            clave_agrupacion = carpeta
        else:
            carpeta_completa = carpeta
            leyenda = img.leyenda or LEYENDA.get(carpeta) or carpeta
            clave_agrupacion = carpeta_completa

        if clave_agrupacion not in resultados_por_carpeta:
            resultados_por_carpeta[clave_agrupacion] = {
                "carpeta": carpeta_completa,
                "leyenda": leyenda,
                "imagenes": []
            }

        resultados_por_carpeta[clave_agrupacion]["imagenes"].append(filename)

    # 🔢 Ordenar resultados
    ordenes = []
    lecturas_subgrupos = []

    for v in resultados_por_carpeta.values():
        if " - " in v["leyenda"]:
            lecturas_subgrupos.append(v)
        else:
            ordenes.append(v)

    ordenes.sort(key=lambda x: x["leyenda"])
    lecturas_subgrupos.sort(key=lambda x: x["leyenda"])

    resultados = []
    if lecturas_subgrupos:
        resultados.append({
            "leyenda": "LECTURAS",
            "subgrupos": lecturas_subgrupos
        })

    resultados.extend(ordenes)

    duracion = round(time.time() - inicio, 2)
    print(f"[LOG] Tiempo total BD: {duracion}s")

    return jsonify({"resultados": resultados})


#############

UPLOAD_FOLDER = 'uploads'
PLANTILLAS = {
    'CIERRESIMPLE': r'C:\RADIAN\ASISTENCIAS\app\static\plantillas\CIERRESIMPLE.pdf',
    'CIERREALCANTARILLADO': r'C:\RADIAN\ASISTENCIAS\app\static\plantillas\CIERREALCANTARILLADO.pdf',
    'REAPERTURASIMPLE': r'C:\RADIAN\ASISTENCIAS\app\static\plantillas\REAPERTURASIMPLE.pdf',
    'REAPERTURAALCANTARILLADO': r'C:\RADIAN\ASISTENCIAS\app\static\plantillas\REAPERTURAALCANTARILLADO.pdf',
    'REAPERTURADRASTICA_CONPAVIMENTO': r'C:\RADIAN\ASISTENCIAS\app\static\plantillas\REAPERTURADRASTICA_CONPAVIMENTO.pdf',
    'REAPERTURADRASTICA_SINPAVIMENTO': r'C:\RADIAN\ASISTENCIAS\app\static\plantillas\REAPERTURADRASTICA_SINPAVIMENTO.pdf',
    'CIERREDRASTICOCONPAVIMENTO': r'C:\RADIAN\ASISTENCIAS\app\static\plantillas\CIERREDRASTICOCONPAVIMENTO.pdf',
    'CIERREDRASTICOSINPAVIMENTO': r'C:\RADIAN\ASISTENCIAS\app\static\plantillas\CIERREDRASTICOSINPAVIMENTO.pdf',
    'VERIFICACIONACCIONCOARCITIVA': r'C:\RADIAN\ASISTENCIAS\app\static\plantillas\VERIFICACIONACCIONCOARCITIVA.pdf',
    'LEVANTAMIENTO': r'C:\RADIAN\ASISTENCIAS\app\static\plantillas\LEVANTAMIENTO.pdf',
    'SELLADOALCANTARILLADO': r'C:\RADIAN\ASISTENCIAS\app\static\plantillas\SELLADOALCANTARILLADO.pdf',

}
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

FIRMA_DIGITAL_PATH = r'C:\RADIAN\ALDAIR\DOCUMENTOS ECMAN-RADIAN\RADIAN\persuasivas\2_ cierre simple\FIRMA DIGITAL'

MAPEO_REAPERTURA = {
    "NEX CLI": "SUMINISTRO",
    "NEX NRO": "NRCX_NRO",
    "NEX DIR": "DIRECCIÓN",
    "NEX MED": "MEDIDOR",
    "NEX CIC": "CICLO",
    "NEX NOM": "USUARIO",
    "NEX FEC": "FECHA",
    "NEX HRA": "HORA",
    "NEX OBS": "NEX OBS",          # 👈 Para las marcas rojas
    "NEX DEU": "DEUDA",            # 👈 si lo usas en cierres
    "NEX MES": "MES DEUDA",
    "NRCX OPECX": "CODIGO",
    "CARGA": "CARGARD",
    "ORDEN": "ORDENRD",
    "NOMBRE OPERADOR": "TECNICO",
    "DNI OPERADOR": "DNI",
    "MATERIAL": "MATERIALES",
    "LECTURA": "LECTURA",          # 👈 si lo dibujas en otra plantilla
    "CANTIDAD": "CANTIDAD"
}


def insertar_imagen_en_pdf(pdf_input_path, imagen_path, pdf_output_path, pagina=0, x=0, y=0, ancho=None, alto=None):
    from PIL import Image
    
    # USAR BLOQUE WITH PARA ASEGURAR EL CIERRE DEL ARCHIVO
    with open(pdf_input_path, 'rb') as f_in:
        lector = PdfReader(f_in)
        pagina_original = lector.pages[pagina]
        ancho_pagina = float(pagina_original.mediabox.width)
        alto_pagina = float(pagina_original.mediabox.height)

        # Crear un PDF temporal con la imagen
        temp_pdf_img = tempfile.NamedTemporaryFile(delete=False, suffix=".pdf")
        temp_pdf_img.close()

        c = canvas.Canvas(temp_pdf_img.name, pagesize=(ancho_pagina, alto_pagina))

        img = Image.open(imagen_path)
        if ancho is None and alto is None:
            ancho, alto = img.size
        elif ancho is None:
            proporción = float(alto) / img.height
            ancho = int(img.width * proporción)
        elif alto is None:
            proporción = float(ancho) / img.width
            alto = int(img.height * proporción)

        x = float(x)
        y = float(y)

        c.drawImage(imagen_path, x, y, width=float(70), height=float(120), preserveAspectRatio=True, mask='auto')
        c.save()

        # Leer PDF con imagen (también con with open)
        with open(temp_pdf_img.name, 'rb') as f_img:
            lector_img = PdfReader(f_img)
            pagina_img = lector_img.pages[0]
            
            # Fusionar página original con la página que contiene la imagen
            pagina_original.merge_page(pagina_img)

            # Guardar PDF resultante
            escritor = PdfWriter()
            escritor.add_page(pagina_original)

            # Copiar el resto de páginas
            for i in range(len(lector.pages)):
                if i != pagina:
                    escritor.add_page(lector.pages[i])

            with open(pdf_output_path, "wb") as f_out:
                escritor.write(f_out)

    # Borrar temporal de imagen con seguridad
    try:
        if os.path.exists(temp_pdf_img.name):
            os.remove(temp_pdf_img.name)
    except OSError as e:
        print(f"⚠️ No se pudo borrar temporal de imagen: {e}")


def generar_codigo_barras(valor):
    codigo = barcode.Code128(valor, writer=ImageWriter())
    output = io.BytesIO()
    codigo.write(output, {"module_width": 0.5, "module_height": 10.0})
    output.seek(0)

    # Opcional: Verifica si la fuente está disponible (puedes eliminar esto si no usas PIL aquí)
    try:
        font_path = "arial.ttf"
        ImageFont.truetype(font_path, 14)
    except OSError:
        print("⚠️ No se encontró la fuente 'arial.ttf', intenta incluirla en el ejecutable.")

    return output


def crear_capa_texto(datos, ancho, alto, actividad):
    ancho = float(ancho)
    alto = float(alto)

    packet = io.BytesIO()
    can = canvas.Canvas(packet, pagesize=(ancho, alto))

    can.setFont("Helvetica", 8)

    # --- AÑADE ESTE DICCIONARIO ---
    observaciones_map = {
        '0': 'NINGUNA',
        '1': 'CORTE EJECUTADO',
        '4': 'CONEXIÓN INUBICABLE',
        '3': 'FALTA DE SEGURIDAD',
        '6': 'CONEXIÓN INACTIVA',
        '18': 'CONEXIÓN ACTIVA',
        '8': 'DOBLE CONEXIÓN',
        '10': 'PAGO NO REPORTADO',
        '11': 'RECLAMO',
        '12': 'SUSPENDIDO',
        '13': 'PAGO AL DÍA',
        '17': 'OPOSICIÓN AL CORTE',
        '22': 'DIRECCIÓN INUBICABLE'
    }

    plantilla_actual = datos.get("__PLANTILLA__", "")

    if plantilla_actual in {
        "REAPERTURASIMPLE",
        "REAPERTURAALCANTARILLADO",
        "REAPERTURADRASTICA_CONPAVIMENTO",
        "REAPERTURADRASTICA_SINPAVIMENTO"
    }:
        print("Claves originales en datos:", list(datos.keys()))

        # Mapeo automático
        datos_mapeados = {}
        # En este punto los datos ya están mapeados, así que solo los limpiamos
        datos_mapeados = {k: str(v).strip() if v is not None else "" for k, v in datos.items()}


        # Sobrescribir datos originales con los mapeados
        datos.update(datos_mapeados)
        
        posiciones = {
            'USUARIO': (84, alto - 112),
            'DIRECCIÓN': (90, alto - 124),
            'MEDIDOR': (84, alto - 134),
            'FECHA': (478, alto - 112),
            'HORA': (424, alto - 123),
            'CICLO': (504, alto - 100),
            'MATERIALES': (125, alto - 322),
            'SUMINISTRO': (276, alto - 76),
            'NRCX_NRO': (422, alto - 89),
            'CARGARD': (450, alto - 89),
            'ORDENRD': (520, alto - 89),
            'CODIGO': (80, alto - 350),
            'DNI': (138, alto - 350),
            'TECNICO': (240, alto - 350),
        }
    
    elif plantilla_actual in {
        "CIERREDRASTICOCONPAVIMENTO",
        "CIERREDRASTICOSINPAVIMENTO"
    }:
        posiciones = {
            "USUARIO": (85, alto - 96),
            "DIRECCIÓN": (90, alto - 113),
            "FECHA": (398, alto - 80),
            "HORA": (485, alto - 80),
            "SUMINISTRO": (88, alto - 80),
            "MEDIDOR": (495, alto - 96),
            "NEX_NRO": (80, alto - 129),
            "CARGARD": (115, alto - 129),
            "ORDENRD": (398, alto - 129),
            "CICLO": (485, alto - 113),
            "DEUDA": (230, alto - 144),
            "MES DEUDA": (340, alto - 144),
            "MATERIALES": (128, alto - 176),
            "CODIGO": (73, alto - 351),
            "TECNICO": (220, alto - 351),
            "DNI": (135, alto - 351),
        }
    
    elif plantilla_actual == "VERIFICACIONACCIONCOARCITIVA":
        posiciones = {
            "USUARIO": (80, alto - 103),
            "DIRECCIÓN": (86, alto - 116),
            "SUMINISTRO": (88, alto - 91),
            "MEDIDOR": (515, alto - 103),
            "CARGARD": (80, alto - 131),
            "ORDENRD": (405, alto - 131),
            "CICLO": (500, alto - 116),
        }

    elif plantilla_actual == "LEVANTAMIENTO":
        posiciones = {
            "USUARIO": (79, alto - 103),
            "DIRECCIÓN": (88, alto - 116),
            "FECHA": (398, alto - 91),
            "HORA": (480, alto - 91),
            "SUMINISTRO": (88, alto - 91),
            "MEDIDOR": (495, alto - 103),
            "CARGARD": (79, alto - 129),
            "ORDENRD": (398, alto - 129),
            "CICLO": (480, alto - 116),
            "DEUDA": (225, alto - 142),
            "MES DEUDA": (315, alto - 142),
            "MATERIALES": (128, alto - 176),
            "CODIGO": (73, alto - 355),
            "TECNICO": (150, alto - 355),
            "DNI": (364, alto - 355),
        }

    elif plantilla_actual == "SELLADOALCANTARILLADO":
        posiciones = {
            "USUARIO": (79, alto - 103),
            "DIRECCIÓN": (88, alto - 117),
            "FECHA": (398, alto - 92),
            "HORA": (480, alto - 92),
            "SUMINISTRO": (88, alto - 92),
            "MEDIDOR": (495, alto - 103),
            "CARGARD": (80, alto - 131),
            "ORDENRD": (398, alto - 131),
            "CICLO": (480, alto - 116),
            "DEUDA": (225, alto - 143),
            "MES DEUDA": (315, alto - 143),
            "MATERIALES": (128, alto - 176),
            "CODIGO": (70, alto - 359),
            "TECNICO": (130, alto - 359),
            "DNI": (320, alto - 359),
        }

    else:
        posiciones = {
            'USUARIO': (82, alto - 128),
            'DIRECCIÓN': (88, alto - 138),
            'FECHA': (475, alto - 128),
            'MEDIDOR': (84, alto - 149),
            'HORA': (425, alto - 138),
            'SUMINISTRO': (290, alto - 81),
            'NEX_NRO': (380, alto - 104),
            'CARGARD': (410, alto - 104),
            'ORDENRD': (515, alto - 104),
            'CICLO': (420, alto - 116),
            'CODIGO': (75, alto - 360),
            'DNI': (125, alto - 360),
            'TECNICO': (215, alto - 360),
        }
    

    for campo, (x, y) in posiciones.items():
        texto = datos.get(campo, '')
        if campo == 'SUMINISTRO':
            can.setFont("Helvetica-Bold", 10)
        else:
            can.setFont("Helvetica", 8)
        can.drawString(x, y, texto)

    # Código de barras
    valor_codigo = datos.get('SUMINISTRO', '')
    if valor_codigo:
        imagen_codigo_barras_io = generar_codigo_barras(valor_codigo)
        imagen_codigo_barras = ImageReader(imagen_codigo_barras_io)
        barcode_x = 225
        barcode_y = alto - 45
        barcode_width = 144
        barcode_height = 24
        can.drawImage(imagen_codigo_barras, barcode_x, barcode_y, width=barcode_width, height=barcode_height)

    # Definir aquí coordenadas_x_roja para que 'alto' exista
        # Seleccionar coordenadas según la actividad
    if actividad in ['CIERREALCANTARILLADO', 'CIERRESIMPLE']:
        coordenadas_x_roja = {
            '1': (110, alto - 176),
            '2': (215, alto - 176),
            '3': (318, alto - 176),
            '4': (425, alto - 176),
            '6': (520, alto - 176),
            '7': (120, alto - 193),
            '8': (225, alto - 193),
            '9': (320, alto - 193),
            '10': (435, alto - 193),
            '11': (510, alto - 193),
            '12': (112, alto - 211),
            '13': (208, alto - 211),
            '17': (322, alto - 211),
            '22': (424, alto - 211),
            '29': (523, alto - 211),
            '0': (520, alto - 211),
        }
    elif actividad in [
        'REAPERTURASIMPLE',
        'REAPERTURAALCANTARILLADO',
        'REAPERTURADRASTICA_CONPAVIMENTO',
        'REAPERTURADRASTICA_SINPAVIMENTO'
    ]:
        coordenadas_x_roja = {
            '19': (78, alto - 161),
            '20': (156, alto - 161),
            '23': (275, alto - 161),
            '24': (350, alto - 161),
            '21': (435, alto - 161),
            '5': (520, alto - 161),
        }
    
    elif actividad in [
        'CIERREDRASTICOCONPAVIMENTO',
        'CIERREDRASTICOSINPAVIMENTO'
    ]:
        coordenadas_x_roja = {
            '1': (160, alto - 192),
        }
    else:
        coordenadas_x_roja = {}  # Por defecto
    
    x_marca_pavimento, y_marca_pavimento = None, None
    
    # 1. Definir coordenadas basadas en la actividad
    if actividad == 'CIERREDRASTICOCONPAVIMENTO':
        # 📌 COORDENADAS PARA "CON PAVIMENTO" (EJEMPLO - AJUSTA ESTOS VALORES)
        x_marca_pavimento = 92
        y_marca_pavimento = alto - 222
        
    elif actividad == 'CIERREDRASTICOSINPAVIMENTO':
        # 📌 COORDENADAS PARA "SIN PAVIMENTO" (EJEMPLO - AJUSTA ESTOS VALORES)
        x_marca_pavimento = 178
        y_marca_pavimento = alto - 222

    # 2. Dibujar la marca si se definieron coordenadas
    if x_marca_pavimento is not None:
        print(f"→ Marcando X por actividad de Cierre Drástico: {actividad}")
        
        can.setStrokeColorRGB(1, 0, 0)  # rojo
        can.setLineWidth(2)
        size = 8
        
        # Dibujar la 'X'
        can.line(x_marca_pavimento, y_marca_pavimento, x_marca_pavimento + size, y_marca_pavimento + size)
        can.line(x_marca_pavimento, y_marca_pavimento + size, x_marca_pavimento + size, y_marca_pavimento)
    
    

    # Dibujar X en coordenadas si valor_nex_obs está definido
    valor_nex_obs = str(datos.get('NEX OBS', '')).strip()

    print(f"DEBUG: Actividad actual: {actividad}")
    print(f"DEBUG: Valor de NEX OBS recibido: '{valor_nex_obs}'")
    print(f"DEBUG: Tipo de dato de NEX OBS: {type(valor_nex_obs)}")

    if plantilla_actual == "SELLADOALCANTARILLADO":
        
        if valor_nex_obs == '1':
            # ⚠️ ¡ACCIÓN REQUERIDA! ⚠️
            # Define las coordenadas (X, Y) donde debe ir la 'X' para la obs '1'
            x_mark, y_mark = (100, alto - 190)  # <-- CAMBIA ESTAS COORDENADAS
            
            print(f"→ Dibujando X para NEX OBS '1' en {x_mark}, {y_mark}")
            can.setStrokeColorRGB(1, 0, 0) # Rojo
            can.setLineWidth(2)
            size = 8
            can.line(x_mark, y_mark, x_mark + size, y_mark + size)
            can.line(x_mark, y_mark + size, x_mark + size, y_mark)

        elif valor_nex_obs in observaciones_map:
            # ⚠️ ¡ACCIÓN REQUERIDA! ⚠️
            # Define las coordenadas (X, Y) donde debe ir el TEXTO de la observación
            x_texto, y_texto = (200, alto - 295)  # <-- CAMBIA ESTAS COORDENADAS
            
            # Construye el texto: ej. "30 CARGO X LEVANTAMIENTO"
            texto_obs = f"{valor_nex_obs} {observaciones_map[valor_nex_obs]}"
            
            print(f"→ Escribiendo texto de OBS '{texto_obs}' en {x_texto}, {y_texto}")
            can.setFont("Helvetica", 8) # Define el tamaño de letra
            can.setStrokeColorRGB(0, 0, 0) # Color negro para el texto
            can.drawString(x_texto, y_texto, texto_obs)

    if valor_nex_obs in coordenadas_x_roja:
        x_mark, y_mark = coordenadas_x_roja[valor_nex_obs]
        print(f"→ Actividad: {actividad}")
        print(f"→ valor_nex_obs: '{valor_nex_obs}' en coordenadas_x_roja")

        can.setStrokeColorRGB(1, 0, 0)  # rojo
        can.setLineWidth(2)
        size = 8
        can.line(x_mark, y_mark, x_mark + size, y_mark + size)
        can.line(x_mark, y_mark + size, x_mark + size, y_mark)

    if plantilla_actual == "LEVANTAMIENTO":
        print(f"DEBUG (crear_capa): SÍ es LEVANTAMIENTO.")
        
        # --- CAMBIO: Buscamos 'DESCRIPCION NUEVO' y normalizamos a mayúsculas ---
        valor_descripcion = str(datos.get('DESCRIPCION NUEVO', 'NO_RECIBIDO')).strip().upper()
        print(f"DEBUG (crear_capa): Valor DESCRIPCION NUEVO a comparar: '{valor_descripcion}'")
        
        x_mark_niv, y_mark_niv = None, None
        
        # --- CAMBIO: Comparamos con el TEXTO en mayúsculas ---
        if valor_descripcion == 'LEVANTAMIENTO ACUEDUCTO CON PAVIMENTO':
            print("DEBUG (crear_capa): ¡COINCIDENCIA CON PAVIMENTO!")
            x_mark_niv = 146
            y_mark_niv = alto - 225
            
        elif valor_descripcion == 'LEVANTAMIENTO ACUEDUCTO SIN PAVIMENTO':
            print("DEBUG (crear_capa): ¡COINCIDENCIA SIN PAVIMENTO!")
            x_mark_niv = 198
            y_mark_niv = alto - 225
        
        else:
            # Esto es lo que seguirá pasando si no arreglas los datos:
            print(f"DEBUG (crear_capa): Sin coincidencia para '{valor_descripcion}'. No se dibuja 'X' de NIV.")

        # El resto del código para dibujar (que ya estaba bien)
        if x_mark_niv is not None:
            print(f"DEBUG (crear_capa): Dibujando X de NIV en X={x_mark_niv}, Y={y_mark_niv}")
            can.setStrokeColorRGB(1, 0, 0)  # rojo
            can.setLineWidth(2)
            size = 8
            can.line(x_mark_niv, y_mark_niv, x_mark_niv + size, y_mark_niv + size)
            can.line(x_mark_niv, y_mark_niv + size, x_mark_niv + size, y_mark_niv)
        else:
            print("DEBUG (crear_capa): x_mark_niv es None. No se dibuja.")
    
    # Dibujar marcas basadas en "MATERIAL" solo si la actividad lo permite
    if actividad in [
        'CIERRESIMPLE',
        'CIERREALCANTARILLADO'
    ]:
        materiales = str(datos.get("MATERIAL", "")).strip().upper()

        if "CONO" in materiales:
            x_cono, y_cono = 198, alto - 256  # Coordenadas para 'CONO'
            can.setStrokeColorRGB(1, 0, 0)  # rojo
            can.setLineWidth(1)
            size = 10
            can.line(x_cono, y_cono, x_cono + size, y_cono + size)
            can.line(x_cono, y_cono + size, x_cono + size, y_cono)

        if "TAPON" in materiales:
            x_tapon, y_tapon = 244, alto - 256  # Coordenadas para 'TAPON'
            can.setStrokeColorRGB(1, 0, 0)  # rojo
            can.setLineWidth(1)
            size = 10
            can.line(x_tapon, y_tapon, x_tapon + size, y_tapon + size)
            can.line(x_tapon, y_tapon + size, x_tapon + size, y_tapon)
        
        if "FICHA CIEGA" in materiales:
            x_tapon, y_tapon = 152, alto - 256  # Coordenadas para 'TAPON'
            can.setStrokeColorRGB(1, 0, 0)  # rojo
            can.setLineWidth(1)
            size = 10
            can.line(x_tapon, y_tapon, x_tapon + size, y_tapon + size)
            can.line(x_tapon, y_tapon + size, x_tapon + size, y_tapon)
        


    can.save()
    packet.seek(0)
    return packet


def generar_ficha_pdf(plantilla_path, datos, output_path, actividad):
    temp_sin_imagen = None # Inicializar variable
    try:
        if not os.path.exists(plantilla_path):
            raise FileNotFoundError(f"Plantilla no encontrada: {plantilla_path}")

        lector = PdfReader(plantilla_path)
        pagina = lector.pages[0]

        ancho = pagina.mediabox.width
        alto = pagina.mediabox.height

        print("🟢 Generando ficha con datos:", datos)
        datos['__PLANTILLA__'] = os.path.basename(plantilla_path).replace(".pdf", "")
        
        capa_texto = crear_capa_texto(datos, ancho, alto, actividad)
        
        # Leer capa texto con 'with' es difícil porque es BytesIO, pero PdfReader lo maneja bien en memoria
        lector_capa = PdfReader(capa_texto)
        pagina_capa = lector_capa.pages[0]

        escritor = PdfWriter()
        pagina.merge_page(pagina_capa)
        escritor.add_page(pagina)

        # Guardar PDF temporal sin firma
        temp_sin_imagen = tempfile.NamedTemporaryFile(delete=False, suffix='.pdf')
        temp_sin_imagen.close()
        
        # IMPORTANTE: No marques para borrar AÚN si lo vas a usar inmediatamente
        # marcar_para_borrar(temp_sin_imagen.name) 

        with open(temp_sin_imagen.name, "wb") as f_salida:
            escritor.write(f_salida)

        # Buscar firma
        valor_imagen = datos.get('CODIGO', '')
        imagen_path = None
        if valor_imagen:
            for ext in ['.png', '.jpg', '.jpeg']:
                posible_path = os.path.join(FIRMA_DIGITAL_PATH, f"{valor_imagen}{ext}")
                if os.path.exists(posible_path):
                    imagen_path = posible_path
                    break

        if imagen_path:
            # Coordenadas personalizadas
            if actividad in ['CIERREDRASTICOCONPAVIMENTO', 'CIERREDRASTICOSINPAVIMENTO']:
                x_firma, y_firma = 475, alto - 360
            else:
                x_firma, y_firma = 475, alto - 390

            insertar_imagen_en_pdf(temp_sin_imagen.name, imagen_path, output_path,
                                   pagina=0, x=x_firma, y=y_firma, ancho=100)
        else:
            shutil.copy(temp_sin_imagen.name, output_path)
            
        return output_path

    except Exception as e:
        print(f"❌ Error en generar_ficha_pdf: {e}")
        # Si falló, intentamos borrar el archivo destino corrupto
        try:
            if os.path.exists(output_path):
                os.remove(output_path)
        except: pass
        return None
        
    finally:
        # LIMPIEZA SEGURA EN EL FINALLY
        if temp_sin_imagen and os.path.exists(temp_sin_imagen.name):
            try:
                os.remove(temp_sin_imagen.name)
            except OSError:
                print(f"⚠️ No se pudo eliminar temporal: {temp_sin_imagen.name}")


@app.route("/procesar-levantamiento", methods=["POST"])
def procesar_levantamiento():
    try:
        # 1. Validar si se subió el archivo
        if "reporte" not in request.files:
            return jsonify({"error": "No se subió el archivo"}), 400

        archivo = request.files["reporte"]

        # 2. Cargar Excel en memoria
        in_memory_file = io.BytesIO(archivo.read())
        wb = load_workbook(in_memory_file, data_only=True)
        ws = wb.active  # Primera hoja

        # 3. Buscar cabeceras
        headers = [str(cell.value).strip() if cell.value else "" for cell in next(ws.iter_rows(min_row=1, max_row=1))]

        # 🔎 DEBUG: Imprimir cabeceras detectadas en consola
        print("📊 Encabezados detectados en el Excel:", headers, flush=True)

        try:
            idx_nex = headers.index("NEX CLI")
            idx_cod = headers.index("CODIGO INSP")
        except ValueError:
            return jsonify({
                "error": "El archivo no contiene las columnas requeridas (NEX CLI, CODIGO INSP)",
                "headers_detectados": headers  # también lo devolvemos en la respuesta
            }), 400

        # 4. Recorrer filas y guardar datos
        registros = []
        for row in ws.iter_rows(min_row=2, values_only=True):
            nex_cli = str(row[idx_nex]).strip() if row[idx_nex] else None
            codigo_insp = str(row[idx_cod]).strip() if row[idx_cod] else None

            if nex_cli and codigo_insp:
                registros.append({
                    "NEX_CLI": nex_cli,
                    "CODIGO_INSP": codigo_insp
                })

        return jsonify(registros)

    except Exception as e:
        print("❌ Error en procesar_levantamiento:", str(e), flush=True)
        return jsonify({"error": str(e)}), 500





# ======================= SUBIR EXCEL =======================
@app.route('/subir-excel', methods=['POST'])
def subir_excel():
    archivo = request.files.get('reporte')
    actividad = request.form.get("actividad")

    if not actividad or actividad not in PLANTILLAS:
        return "Actividad no válida", 400

    filename = secure_filename(archivo.filename)
    ruta = os.path.join(UPLOAD_FOLDER, filename)
    archivo.save(ruta)

    # Leer Excel
    df = pd.read_excel(ruta)
    if "CODIGO" in df.columns:
        df["CODIGO"] = df["CODIGO"].apply(
            lambda x: str(int(x)) if isinstance(x, float) and x.is_integer() else str(x)
        )

    # 🔍 Nuevo filtro por DESCRIPCION NUEVO si aplica
    filtros_descripcion = {
        'REAPERTURADRASTICA_CONPAVIMENTO': 'REAPERTURA DRASTICA CON PAVIMIENTO',
        'REAPERTURADRASTICA_SINPAVIMENTO': 'REAPERTURA DRASTICA SIN PAVIMENTO',
        'CIERREDRASTICOCONPAVIMENTO': 'CIERRE DRASTICO CON PAVIMIENTO',
        'CIERREDRASTICOSINPAVIMENTO': 'CIERRE DRASTICO SIN PAVIMIENTO'
    }

    if actividad in filtros_descripcion:
        valor_filtro = filtros_descripcion[actividad]
        if 'DESCRIPCION NUEVO' in df.columns:
            df = df[df['DESCRIPCION NUEVO'].astype(str).str.strip().str.upper() == valor_filtro.upper()]
        else:
            return jsonify({"error": "El Excel no contiene la columna 'DESCRIPCION NUEVO'"}), 400

    columnas = list(df.columns)
    app.config['DATAFRAME_TEMP'] = df

    return jsonify({"columnas": columnas})


def filtrar_por_actividad(df, actividad):
    """
    Filtra el DataFrame según la actividad seleccionada y la columna 'DESCRIPCION NUEVO'
    """
    filtros_descripcion = {
        'REAPERTURADRASTICA_CONPAVIMENTO': 'REAPERTURA DRASTICA CON PAVIMIENTO',
        'REAPERTURADRASTICA_SINPAVIMENTO': 'REAPERTURA DRASTICA SIN PAVIMENTO',
        'CIERREDRASTICOCONPAVIMENTO': 'CIERRE DRASTICO CON PAVIMIENTO',
        'CIERREDRASTICOSINPAVIMENTO': 'CIERRE DRASTICO SIN PAVIMIENTO'
    }

    if actividad in filtros_descripcion and 'DESCRIPCION NUEVO' in df.columns:
        valor_filtro = filtros_descripcion[actividad]
        # Normalizamos para evitar problemas de espacios y mayúsculas
        df_filtrado = df[df['DESCRIPCION NUEVO'].astype(str).str.strip().str.upper() == valor_filtro.upper()]
        return df_filtrado
    return df



def pdf_a_imagenes(ruta_pdf):
    doc = fitz.open(ruta_pdf)
    imagenes = []
    zoom = 2  # zoom 3x para mejorar resolución (puedes ajustar entre 2 y 4)
    mat = fitz.Matrix(zoom, zoom)

    for pagina_num in range(len(doc)):
        pagina = doc.load_page(pagina_num)
        pix = pagina.get_pixmap(matrix=mat, alpha=False)  # RGB sin canal alfa, mejor para JPG
        img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
        imagenes.append(img)
    
    doc.close()
    return imagenes

# Guardaremos el PDF generado temporalmente para reutilizarlo en /descargar-zip
pdf_generado_path = None


@app.route('/generar-fichas', methods=['POST'])
def generar_fichas():
    global pdf_generado_path

    actividad = request.form.get('actividad')
    if actividad not in PLANTILLAS:
        return "Actividad no válida", 400

    plantilla_path = PLANTILLAS[actividad]
    archivo_excel = request.files.get('archivo_excel')
    if not archivo_excel:
        return "No se subió archivo Excel", 400

    try:
        mapeo_str = request.form.get('mapeo')
        mapeo = json.loads(mapeo_str)
    except Exception as e:
        return f"Error leyendo mapeo: {str(e)}", 400

    # ✅ Leer Excel original
    df_original = pd.read_excel(archivo_excel)

    # ✅ Limpiar columna CODIGO si existe
    if "CODIGO" in df_original.columns:
        df_original["CODIGO"] = df_original["CODIGO"].apply(
            lambda x: str(int(x)) if isinstance(x, float) and x.is_integer() else str(x)
        )

    # ✅ Guardamos el DataFrame original para referencia
    app.config['DATAFRAME_TEMP_ORIGINAL'] = df_original.copy()

    # ✅ Aplicar filtro según la actividad
    df_filtrado = filtrar_por_actividad(df_original, actividad)

    # ✅ Validar si hay datos después del filtro
    if df_filtrado.empty:
        return jsonify({"error": f"No se encontraron registros para la actividad seleccionada ({actividad})"}), 400

    # ✅ Guardar el DataFrame filtrado para usarlo en descargar ZIP
    app.config['DATAFRAME_TEMP'] = df_filtrado.reset_index(drop=True)

    campos_plantilla = list(mapeo.keys())
    pdf_temporales = []
    filas_fallidas = []

    print(f"🔄 Iniciando generación de {len(df_filtrado)} fichas...", flush=True)

    # ✅ Recorrer registros filtrados
    for idx, fila in df_filtrado.iterrows():
        datos = {}
        texto_renombrar = '' # Variable para personalizar el nombre del archivo si fuera necesario

        # --- PREPARACIÓN DE DATOS ---
        for campo in campos_plantilla:
            columna = mapeo.get(campo, '')
            valor = fila.get(columna, '')

            # Formateo de fechas
            if isinstance(valor, datetime):
                valor = valor.strftime('%d/%m/%Y')

            if 'FEC' in campo.upper():
                datos[campo] = formatear_fecha(valor)
            
            # Formateo NEX CLI / NRCX CLI (padding de ceros)
            elif columna in ['NEX CLI', 'NRCX CLI']:
                if pd.notna(valor):
                    texto = str(int(valor))
                    if len(texto) < 7:
                        texto = texto.zfill(7)
                    elif 7 < len(texto) < 11:
                        texto = texto.zfill(11)
                else:
                    texto = ''
                datos[campo] = texto
            
            # Formateo general
            else:
                if pd.isna(valor):
                    datos[campo] = ''
                elif columna == "DNI OPERADOR":
                    if isinstance(valor, float) and valor.is_integer():
                        datos[campo] = str(int(valor))
                    else:
                        datos[campo] = str(valor).strip()
                elif campo == "CODIGO":
                    if isinstance(valor, float) and valor.is_integer():
                        datos[campo] = str(int(valor))
                    else:
                        datos[campo] = str(valor).strip()
                else:
                    datos[campo] = str(valor)

        # --- LIMPIEZA NEX OBS ---
        valor_nex_obs_crudo = fila.get('NEX OBS', '')
        valor_nex_obs_limpio = ''
        if pd.notna(valor_nex_obs_crudo):
            try:
                valor_entero = int(float(valor_nex_obs_crudo))
                valor_nex_obs_limpio = str(valor_entero)
            except (ValueError, TypeError):
                valor_nex_obs_limpio = str(valor_nex_obs_crudo).strip()
        datos['NEX OBS'] = valor_nex_obs_limpio

        # --- LIMPIEZA NEX NIV ---
        columna_nex_niv = 'NEX NIV'
        valor_nex_niv_crudo = fila.get(columna_nex_niv, 'COLUMNA_NO_ENCONTRADA')
        valor_nex_niv_limpio = ''
        if pd.notna(valor_nex_niv_crudo) and valor_nex_niv_crudo != 'COLUMNA_NO_ENCONTRADA':
            try:
                valor_entero = int(float(valor_nex_niv_crudo))
                valor_nex_niv_limpio = str(valor_entero)
            except (ValueError, TypeError):
                valor_nex_niv_limpio = str(valor_nex_niv_crudo).strip()
        datos['NEX NIV'] = valor_nex_niv_limpio

        # Otros campos
        datos['MATERIAL'] = str(fila.get('MATERIAL', '')).strip() if 'MATERIAL' in df_filtrado.columns else ''
        datos['DESCRIPCION NUEVO'] = str(fila.get('DESCRIPCION NUEVO', '')).strip()

        # Re-formatear fechas internas si es necesario
        for campo in datos:
            if 'FEC' in campo.upper() and datos[campo]:
                datos[campo] = formatear_fecha(datos[campo])

        # --- GENERACIÓN DE PDF (CORREGIDO) ---
        
        # 1. Crear temporal inicial (cerrado inmediatamente)
        temp_pdf = tempfile.NamedTemporaryFile(delete=False, suffix='.pdf')
        temp_pdf.close() # Importante cerrar para liberar el lock de Windows
        
        # NOTA: No llamamos a marcar_para_borrar(temp_pdf.name) aquí porque lo vamos a renombrar/mover
        
        try:
            # Generar el PDF en la ruta temporal
            generar_ficha_pdf(plantilla_path, datos, temp_pdf.name, actividad)
            
            # Validación básica
            if not os.path.exists(temp_pdf.name) or os.path.getsize(temp_pdf.name) == 0:
                raise ValueError("PDF generado está vacío o no existe")

            # 2. Construir nombre final y ruta
            nuevo_nombre_pdf = os.path.join(
                os.path.dirname(temp_pdf.name),
                f"ficha_{idx+1}.pdf" # Simplificado para evitar caracteres raros, puedes agregar texto_renombrar si quieres
            )

            # 3. Limpiar destino si ya existe (para evitar error en move)
            if os.path.exists(nuevo_nombre_pdf):
                try:
                    os.remove(nuevo_nombre_pdf)
                except OSError:
                    pass # Si falla, shutil intentará manejarlo o lanzará error controlable

            # 4. Mover (Renombrar) seguro
            shutil.move(temp_pdf.name, nuevo_nombre_pdf)
            
            # 5. Registrar el nuevo archivo para limpieza y fusión
            marcar_para_borrar(nuevo_nombre_pdf)
            pdf_temporales.append(nuevo_nombre_pdf)

        except Exception as e:
            print(f"❌ Error generando PDF en fila {idx + 1}: {e}")
            print(f"📄 Datos: {datos}")
            filas_fallidas.append(idx + 1)
            
            # Limpieza de emergencia del temporal inicial si falló
            try:
                if os.path.exists(temp_pdf.name):
                    os.remove(temp_pdf.name)
            except OSError:
                pass
            continue

    # --- FUSIÓN DE ARCHIVOS ---
    salida_pdf = tempfile.NamedTemporaryFile(delete=False, suffix='.pdf')
    salida_pdf.close()
    marcar_para_borrar(salida_pdf.name)

    merger = PdfMerger()
    archivos_validos = 0

    for pdf in pdf_temporales:
        try:
            if os.path.exists(pdf) and os.path.getsize(pdf) > 0:
                merger.append(pdf)
                archivos_validos += 1
            else:
                print(f"⚠️ Archivo omitido (vacío o no existe): {pdf}")
        except Exception as e:
            print(f"❌ Error al añadir {pdf} al merge: {e}")

    print(f"✅ PDFs válidos añadidos al merge: {archivos_validos}")

    if archivos_validos == 0:
        return "No se pudo generar ninguna ficha válida.", 500

    try:
        merger.write(salida_pdf.name)
        merger.close()
    except Exception as e:
        print(f"❌ Error al escribir el PDF final: {e}")
        return "Error al generar el PDF final compilado", 500

    # --- LIMPIEZA DE INDIVIDUALES ---
    for p in pdf_temporales:
        try:
            if os.path.exists(p):
                os.remove(p)
        except OSError:
            # Ignorar errores de borrado en limpieza, no detener el flujo
            pass

    # --- GESTIÓN DEL GLOBAL PDF ---
    if pdf_generado_path and os.path.exists(pdf_generado_path):
        try:
            os.remove(pdf_generado_path)
        except OSError:
            pass
            
    pdf_generado_path = salida_pdf.name
    marcar_para_borrar(pdf_generado_path)

    if filas_fallidas:
        print(f"⚠️ No se generaron fichas para las filas: {filas_fallidas}")
    else:
        print("✅ Todas las fichas se generaron correctamente.")

    return send_file(salida_pdf.name, mimetype='application/pdf', as_attachment=False)




@app.route('/descargar-zip', methods=['POST'])
def descargar_zip():
    global pdf_generado_path

    if not pdf_generado_path or not os.path.exists(pdf_generado_path):
        print("Error: No hay PDF generado o no existe en disco")
        return "No hay fichas generadas para descargar. Primero genera las fichas.", 400

    df = app.config.get('DATAFRAME_TEMP')
    if df is None:
        print("Error: No se encontró DataFrame temporal con datos del Excel")
        return "No se encontró el DataFrame con los datos del Excel. Primero sube el Excel.", 400

    imagenes = pdf_a_imagenes(pdf_generado_path)

    if len(imagenes) != len(df):
        print(f"Error: Número de imágenes {len(imagenes)} no coincide con filas Excel {len(df)}")
        return f"El número de imágenes ({len(imagenes)}) no coincide con el número de filas en Excel ({len(df)}).", 400

    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, 'w') as zip_file:
        for i, img in enumerate(imagenes):
            img_io = io.BytesIO()

            # dato columna 2 (índice 1)
            nombre_base_raw = str(df.iloc[i, 1]).strip()
            if nombre_base_raw.endswith('.0'):
                nombre_base_raw = nombre_base_raw[:-2]

            if len(nombre_base_raw) == 7 or len(nombre_base_raw) == 11:
                nombre_base = nombre_base_raw
            elif len(nombre_base_raw) < 7:
                nombre_base = nombre_base_raw.zfill(7)
            elif 7 < len(nombre_base_raw) < 11:
                nombre_base = nombre_base_raw.zfill(11)
            else:
                nombre_base = nombre_base_raw

            nombre_base = nombre_base.replace(" ", "_").replace("/", "_")

            # dato columna 1 (índice 0)
            dato_col1 = str(df.iloc[i, 0]).strip()
            if dato_col1.endswith('.0'):
                dato_col1 = dato_col1[:-2]

            dato_col1 = dato_col1.replace(" ", "_").replace("/", "_")

            # Concatenar con guion bajo
            nombre_archivo = f"{nombre_base}_{dato_col1}.jpg"

            img.save(img_io, format='JPEG', quality=90, optimize=True)
            img_io.seek(0)
            zip_file.writestr(nombre_archivo, img_io.read())



    zip_buffer.seek(0)

    return send_file(zip_buffer, mimetype='application/zip', as_attachment=True, download_name='fichas_jpg.zip')


def formatear_fecha(fecha_input):
    from datetime import datetime

    if not fecha_input or pd.isna(fecha_input):
        return ""

    # Si ya es un datetime
    if isinstance(fecha_input, datetime):
        return fecha_input.strftime("%d/%m/%Y")

    valor_str = str(fecha_input).strip()

    # Si contiene hora, quedarse solo con la parte de fecha
    if " " in valor_str:
        valor_str = valor_str.split(" ")[0]

    # Diccionario para traducir meses abreviados en español a inglés
    meses_es = {
        "ene": "jan", "feb": "feb", "mar": "mar", "abr": "apr", "may": "may", "jun": "jun",
        "jul": "jul", "ago": "aug", "sep": "sep", "oct": "oct", "nov": "nov", "dic": "dec"
    }

    # Reemplazar mes si está en español
    valor_lower = valor_str.lower()
    for mes_es, mes_en in meses_es.items():
        if f"-{mes_es}-" in valor_lower:
            valor_str = valor_lower.replace(f"-{mes_es}-", f"-{mes_en}-")
            break

    # Intentar varios formatos comunes
    formatos = ("%d-%b-%Y", "%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d")

    for fmt in formatos:
        try:
            fecha = datetime.strptime(valor_str, fmt)
            return fecha.strftime("%d/%m/%Y")
        except ValueError:
            continue

    return ""



@app.route('/procesar-coordenadas', methods=['POST'])
def procesar_coordenadas():
    archivo_excel = request.files.get('reporte')
    if not archivo_excel:
        return "No se subió archivo Excel", 400

    try:
        # Leer archivo sin encabezados
        df = pd.read_excel(archivo_excel, header=None)

        # Eliminar primeras 5 filas y primera columna (A) y tercera columna (C -> índice 2)
        df = df.iloc[5:, 1:].reset_index(drop=True)
        df = df.drop(df.columns[[1, 3, 11, 12]], axis=1)  # Eliminar columna C después del recorte

        # Fila 0 se convierte en cabecera
        df.columns = df.iloc[0]
        df = df.drop(df.index[0]).reset_index(drop=True)

        # Renombrar columnas para el PDF
        renombres = {
            'FECHA EMPADRONAMIENTO': 'FECHA',
            'CODIGO CLIENTE': 'SUMINISTRO',
            'COD CAT NUEVO CLIENTE': 'NUEVO SUM'
        }
        df = df.rename(columns={k: v for k, v in renombres.items() if k in df.columns})

        # Validación de columnas necesarias
        columnas_requeridas = ['CODIGO EMPADRONADOR', 'SECTOR', 'MANZANA', 'LOTE', 'FECHA']
        for col in columnas_requeridas:
            if col not in df.columns:
                return f"Falta columna requerida: {col}", 400


        # Ordenar SECTOR, MANZANA, LOTE descendente
        df[['SECTOR', 'MANZANA', 'LOTE']] = df[['SECTOR', 'MANZANA', 'LOTE']].apply(pd.to_numeric, errors='coerce')
        df = df.sort_values(by=['SECTOR', 'MANZANA', 'LOTE'], ascending=True)

        empadronadores = df['CODIGO EMPADRONADOR'].dropna().unique()
        pdf_paths = []

        for nombre in empadronadores:
            df_filtrado = df[df['CODIGO EMPADRONADOR'] == nombre].copy()
            df_filtrado = df_filtrado.drop(columns=['CODIGO EMPADRONADOR'])

            pdf = FPDF(orientation='P', unit='mm', format='A4')
            pdf.add_page()

            # Título de empadronador
            pdf.set_font("Arial", 'B', 12)
            pdf.cell(0, 10, f"EMPADRONADOR: {nombre}", ln=True, align='C')

            orden_deseado = ['FECHA', 'SUMINISTRO', 'NUEVO SUM', 'ESTE', 'NORTE', 'CICLO','SECTOR', 'MANZANA', 'LOTE']
            cols = [col for col in orden_deseado if col in df_filtrado.columns]

            n_cols = len(cols)
            page_width = 210 - 20  # A4 horizontal con márgenes
            cell_width = page_width / n_cols
            cell_height = 6

            # Cabecera
            pdf.set_fill_color(41, 128, 185)
            pdf.set_text_color(255, 255, 255)
            pdf.set_font("Arial", 'B', 8)

            for col in cols:
                pdf.cell(cell_width, cell_height, str(col).upper(), border=1, align='C', fill=True)
            pdf.ln(cell_height)

            # Cuerpo de la tabla
            pdf.set_font("Arial", '', 8)
            pdf.set_text_color(0, 0, 0)

            for _, row in df_filtrado.iterrows():
                for col in cols:
                    val = row[col]
                    text = str(val).strip() if pd.notna(val) else ""
                    pdf.cell(cell_width, cell_height, text[:40], border=1, align='L')
                pdf.ln(cell_height)

            # Guardar PDF
            nombre_sanitizado = nombre.replace(" ", "_").replace("/", "_")
            output_path = os.path.join(tempfile.gettempdir(), f"{nombre_sanitizado}.pdf")
            pdf.output(output_path)
            pdf_paths.append(output_path)



        # Guardar rutas para descarga posterior
        app.config['COORDENADAS_PDFS'] = pdf_paths

        nombres = [os.path.splitext(os.path.basename(p))[0] for p in pdf_paths]
        return jsonify({'pdfs': nombres})

    except Exception as e:
        return f"Error procesando archivo: {str(e)}", 500


@app.route('/ver-pdf-generado/<nombre>')
def ver_pdf_generado(nombre):
    path = os.path.join(tempfile.gettempdir(), f"{nombre}.pdf")
    if os.path.exists(path):
        return send_file(path, mimetype='application/pdf')
    return "Archivo no encontrado", 404


@app.route('/descargar-coordenadas-zip')
def descargar_coordenadas_zip():
    pdf_paths = app.config.get('COORDENADAS_PDFS', [])
    if not pdf_paths:
        return "No hay PDFs generados", 400

    zip_path = os.path.join(tempfile.gettempdir(), "coordenadas_empadronadores.zip")
    with zipfile.ZipFile(zip_path, 'w') as zipf:
        for pdf in pdf_paths:  # ← aquí corregido
            if os.path.exists(pdf):
                zipf.write(pdf, os.path.basename(pdf))

    return send_file(zip_path, as_attachment=True)

try:
    from .renombrador_fichas import renombrar_fichas_por_actividad
except Exception:
    try:
        from renombrador_fichas import renombrar_fichas_por_actividad
    except Exception:
        def renombrar_fichas_por_actividad(*args, **kwargs):
            return [{"status": "ERROR", "message": "⛔ Módulo renombrador_fichas no disponible en este servidor."}]


def renombrar_con_ia_total(folder_path, actividad='COMUNICACIONES'):
    return renombrar_fichas_por_actividad(folder_path, actividad=actividad)


@app.route('/renombrar', methods=['POST'])
def handle_renombrar():
    data = request.get_json(silent=True) or {}
    folder_path = (data.get('path') or '').strip()
    actividad = (data.get('actividad') or 'COMUNICACIONES').strip().upper()

    if actividad not in ('COMUNICACIONES', 'CATASTRO'):
        return jsonify([{
            "status": "ERROR",
            "message": f"⛔ ERROR: Actividad inválida ({actividad}). Use COMUNICACIONES o CATASTRO."
        }]), 400

    # --- PRINTS DE DEPURACIÓN ---
    print("----------------------------------------")
    print(f"[DEBUG] Actividad seleccionada: {actividad}")
    print(f"[DEBUG] Ruta recibida del cliente: {folder_path}")
    print(f"[DEBUG] ¿La ruta existe?: {os.path.exists(folder_path) if folder_path else False}")
    print(f"[DEBUG] ¿Es un directorio válido?: {os.path.isdir(folder_path) if folder_path else False}")
    print("----------------------------------------")

    if folder_path and os.path.isdir(folder_path):
        resultados = renombrar_con_ia_total(folder_path, actividad=actividad)
        return jsonify(resultados)
    else:
        return jsonify([{"status": "ERROR", "message": f"⛔ ERROR: Ruta inválida ({folder_path})."}])


@app.route('/api/guardar_carga_dia', methods=['POST'])
def guardar_carga_dia():
    try:
        data = request.get_json()
        
        if not data or 'fecha_ejecutar' not in data or 'cargas' not in data:
            return jsonify({'error': 'Faltan datos requeridos (fecha_ejecutar o cargas).'}), 400

        fecha_ejecutar_str = data.get('fecha_ejecutar')
        cargas_data = data.get('cargas')
        
        # Convertir la fecha de string a objeto Date para la DB
        # El formato esperado del input HTML es 'YYYY-MM-DD'
        fecha_ejecutar = datetime.strptime(fecha_ejecutar_str, '%Y-%m-%d').date()

        registros_guardados = 0
        
        for carga in cargas_data:
            # Crea una nueva instancia de CargaDia
            nueva_carga = CargaDia(
                suministro=carga.get('suministro'),
                direccion=carga.get('direccion'),
                actividad=carga.get('actividad'),
                # El campo fecha_ejecutar viene del formulario, no del Excel
                fecha_ejecutar=fecha_ejecutar,
                # El campo operario viene del Excel y ahora es un VARCHAR
                operario=carga.get('operario') 
            )
            
            db.session.add(nueva_carga)
            registros_guardados += 1
        
        # Confirmar todos los cambios
        db.session.commit()
        
        return jsonify({
            'message': 'Datos guardados con éxito.', 
            'count': registros_guardados
        }), 200

    except Exception as e:
        db.session.rollback() # Revierte cualquier cambio en caso de error
        print(f"Error al guardar datos de carga_dia: {e}")
        return jsonify({'error': f'Error interno del servidor: {str(e)}'}), 500
    


@app.route('/api/guardar_trabajo_diario', methods=['POST'])
def guardar_trabajo_diario():
    try:
        data = request.get_json()
        
        fecha_ejecucion_str = data.get('fecha_ejecucion')
        trabajos_data = data.get('trabajos')

        if not fecha_ejecucion_str or not trabajos_data or not isinstance(trabajos_data, list):
            return jsonify({'error': 'Faltan datos requeridos para el trabajo diario.'}), 400

        try:
            fecha_ejecucion_date = datetime.strptime(fecha_ejecucion_str, '%Y-%m-%d').date()
        except ValueError:
            return jsonify({'error': 'Formato de fecha de ejecución no válido. Se espera YYYY-MM-DD.'}), 400
        
        registros_guardados = 0
        
        for trabajo in trabajos_data:
            material = str(trabajo.get('material', '')).strip()
            cantidad_str = str(trabajo.get('cantidad', '')).strip() # Usamos string vacío como default
            actividad_excel = str(trabajo.get('actividad', '')).strip() # DESCRIPCION NUEVO
            
            # 1. Validaciones básicas de datos:
            if not material or not cantidad_str or not actividad_excel:
                print(f"[SKIP] Fila omitida: faltan datos clave (Material/Cantidad/Actividad). Material: '{material}', Actividad: '{actividad_excel}'.")
                continue

            try:
                # Usamos Decimal para mayor precisión y manejo robusto de strings
                cantidad = decimal.Decimal(cantidad_str)
                if cantidad <= 0:
                     print(f"[SKIP] Fila omitida: Cantidad es cero o negativa: {cantidad_str}.")
                     continue
            except Exception:
                print(f"[SKIP] Fila omitida: Cantidad '{cantidad_str}' no es un número válido.")
                continue
            
            # 2. BÚSQUEDA DE COINCIDENCIA EN CARGA_DIA (MÁS TOLERANTE)
            # Usamos ILIKE y LOWER() para ignorar mayúsculas/minúsculas y espacios
            
            # Nota: Algunos ORM (como Flask-SQLAlchemy) requieren el uso de .ilike() o .lower() para MySQL
            # Asegúrate de que el campo 'actividad' en la BD no sea NULL.
            
            carga_dia_match = CargaDia.query.filter(
                CargaDia.fecha_ejecutar == fecha_ejecucion_date,
                # Comparación flexible: Ignora mayúsculas/minúsculas y espacios extra en la búsqueda
                db.func.lower(CargaDia.actividad) == actividad_excel.lower() 
            ).first()

            if carga_dia_match:
                # 3. BÚSQUEDA DE MATERIAL_ASIGNADO
                # Si CargaDia coincide, buscamos cualquier asignación de material para esa carga
                material_asignado_match = MaterialAsignado.query.filter_by(
                    id_carga=carga_dia_match.id_carga
                ).first()
                
                if material_asignado_match:
                    # 4. INSERCIÓN EN CARGA_EJECUTADA
                    nueva_ejecucion = CargaEjecutada(
                        id_asignado=material_asignado_match.id_asignado,
                        fecha_ejecucion=fecha_ejecucion_date,
                        material_u=material,
                        cantidad_u=cantidad
                    )
                    
                    db.session.add(nueva_ejecucion)
                    registros_guardados += 1
                else:
                    print(f"[FAIL] CargaDia: '{actividad_excel}' ({carga_dia_match.id_carga}) encontrada, pero NO tiene material asignado. Omite guardar ejecución.")
            else:
                print(f"[FAIL] No se encontró CargaDia planeada para la actividad '{actividad_excel}' en la fecha {fecha_ejecucion_str}. Omite guardar ejecución.")
                
        
        db.session.commit()
        
        if registros_guardados == 0:
             # Este mensaje se enviará si la lógica de filtrado ha descartado todos los registros
             return jsonify({'message': 'Proceso completado. Ningún registro se guardó (falla en coincidencia de planificación/asignación).', 'saved_count': 0}), 200
             
        return jsonify({
            'message': 'Datos de ejecución validados y guardados con éxito.', 
            'saved_count': registros_guardados
        }), 200

    except Exception as e:
        db.session.rollback()
        print(f"ERROR: Fallo grave al guardar Trabajo Diario: {e}")
        return jsonify({'error': f'Error interno del servidor: {str(e)}'}), 500
    




# TEMPLATE_DBF_PATH = r'\templates_excel\PLANTILLA_VL229082023.dbf' 
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

TEMPLATE_DBF_PATH = os.path.join(
    BASE_DIR,
    'app',
    'templates_excel',
    'PLANTILLA_VL229082023.dbf'
)

# 2. Carpeta temporal para guardar los DBF antes de zippear
OUTPUT_DIR = 'temp_dbf_output'
if not os.path.exists(OUTPUT_DIR):
    os.makedirs(OUTPUT_DIR)

# --- RUTA 1 (NUEVA VERSIÓN): PREVISUALIZAR CON GRUPOS ---
@app.route('/previsualizar-dbf', methods=['POST'])
def previsualizar_dbf():
    try:
        if 'archivo' not in request.files:
            return jsonify({'error': 'No se encontró el archivo Excel.'}), 400
        
        file = request.files['archivo']
        fecha_seleccionada_str = request.form['fecha'] 
        
        # Leemos el Excel, forzando que TODO se lea como STRING (texto)
        df = pd.read_excel(file, skiprows=5, dtype=str)
        
        df = df.drop(columns=['T', 'U', 'V'], errors='ignore')
        df = df.dropna(how='all')

        # Convertimos la fecha seleccionada por el usuario a un string dd/mm/YYYY
        fecha_obj_seleccionada = datetime.strptime(fecha_seleccionada_str, '%Y-%m-%d')
        df['FECNOTIMED'] = fecha_obj_seleccionada.strftime('%d/%m/%Y')
        
        # --- LÓGICA DE AGRUPACIÓN (COMO EN LA FUNCIÓN DE DESCARGA) ---
        columna_filtro = 'CICLOREAL' # Basado en tus logs
        
        if columna_filtro not in df.columns:
             return jsonify({'error': f'No se encontró la columna de filtro "{columna_filtro}" en el Excel.'}), 400
        
        grupos_unicos = df[columna_filtro].dropna().unique()
        
        # ¡IMPORTANTE! Creamos un diccionario para guardar los datos por grupo
        data_por_grupo = {}

        for grupo in grupos_unicos:
            df_partido = df[df[columna_filtro] == grupo].copy()
            
            # --- Preparamos los datos para JSON ---
            df_partido['LECTURA'] = pd.to_numeric(df_partido['LECTURA'], errors='coerce')
            
            # Convertimos el DataFrame DE ESTE GRUPO a JSON
            data_para_json = df_partido.fillna('').to_dict(orient='records')
            
            # Lo añadimos al diccionario principal
            data_por_grupo[str(grupo)] = data_para_json # Usamos str(grupo) para la clave JSON
        
        # Devolvemos el diccionario de grupos
        # Ejemplo: {"21": [...datos...], "22": [...datos...]}
        return jsonify(data_por_grupo)

    except Exception as e:
        print(f"Error grave en /previsualizar-dbf: {e}")
        return jsonify({'error': str(e)}), 500




# --- RUTA 2 (MODIFICADA): TU CÓDIGO FUNCIONAL PARA DESCARGAR EL ZIP ---
@app.route('/descargar-dbf', methods=['POST'])
def descargar_dbf():
    # Este es el código que me enviaste y que funciona perfectamente
    try:
        if 'archivo' not in request.files:
            return jsonify({'error': 'No se encontró el archivo Excel.'}), 400
        
        file = request.files['archivo']
        fecha_seleccionada_str = request.form['fecha'] 
        
        if not os.path.exists(TEMPLATE_DBF_PATH):
             return jsonify({'error': 'No se encontró el archivo de plantilla DBF en el servidor.'}), 500

        # --- 1. PROCESAMIENTO DE EXCEL ---
        df = pd.read_excel(file, skiprows=5, dtype=str)
        
        print("\nDEBUG 1: Nombres de columna leídos del EXCEL:", list(df.columns))

        df = df.drop(columns=['T', 'U', 'V'], errors='ignore')
        df = df.dropna(how='all')

        fecha_obj_seleccionada = datetime.strptime(fecha_seleccionada_str, '%Y-%m-%d').date()
        df['FECNOTIMED'] = fecha_obj_seleccionada
        
        # --- 2. DIVISIÓN DEL EXCEL ---
        columna_filtro = 'CICLOREAL' 
        
        if columna_filtro not in df.columns:
             return jsonify({'error': f'No se encontró la columna de filtro "{columna_filtro}" en el Excel.'}), 400
        
        grupos_unicos = df[columna_filtro].dropna().unique()
        dataframes_partidos = {}
        for grupo in grupos_unicos:
            dataframes_partidos[grupo] = df[df[columna_filtro] == grupo].copy()

        archivos_dbf_generados = []

        # --- 3. LÓGICA DBF CON CORRECCIÓN DE TIPO ---
        with dbf.Table(TEMPLATE_DBF_PATH) as plantilla:
            lista_campos_dbf = [f.lower() for f in plantilla.field_names]

        print(f"DEBUG 2 (Simplificado): Campos detectados en DBF: {lista_campos_dbf}")

        for grupo, df_partido in dataframes_partidos.items():
            
            dbf_filename = f'resultado_{grupo}.dbf'
            dbf_filepath = os.path.join(OUTPUT_DIR, dbf_filename)
            
            shutil.copy(TEMPLATE_DBF_PATH, dbf_filepath)
            
            dbf_table = dbf.Table(dbf_filepath)
            dbf_table.open(dbf.READ_WRITE)
            dbf_table.zap()
            
            col_map = {}
            for col_excel in df_partido.columns:
                if col_excel.lower() in lista_campos_dbf:
                    col_map[col_excel.lower()] = col_excel

            print(f"\n--- DEBUG 3 (Grupo {grupo}): Mapeo de columnas (DBF -> Excel) ---")
            print(col_map)

            for index, fila_excel in df_partido.iterrows():
                
                nuevo_registro = {}
                
                for campo_dbf_lower, col_excel_original in col_map.items():
                    
                    valor = fila_excel[col_excel_original]
                    
                    if pd.isna(valor) or valor in (None, 'None', ''):
                        nuevo_registro[campo_dbf_lower] = None
                        continue

                    try:
                        if campo_dbf_lower == 'fecnotimed':
                            nuevo_registro[campo_dbf_lower] = valor
                        elif campo_dbf_lower == 'fchinsreal':
                            nuevo_registro[campo_dbf_lower] = datetime.strptime(str(valor), '%d/%m/%Y').date()
                        elif campo_dbf_lower == 'lectura':
                            nuevo_registro[campo_dbf_lower] = float(valor)
                        else:
                            # --- CORRECCIÓN AQUÍ ---
                            val_str = str(valor)
                            # Si el texto supera los 254 caracteres, lo cortamos
                            if len(val_str) > 254:
                                val_str = val_str[:254] 
                            
                            nuevo_registro[campo_dbf_lower] = val_str

                    except Exception as e:
                        print(f"  -> Advertencia: No se pudo convertir '{valor}' para el campo '{campo_dbf_lower}'. Error: {e}")
                        nuevo_registro[campo_dbf_lower] = None

                if nuevo_registro:
                    try:
                        dbf_table.append(nuevo_registro)
                    except Exception as e:
                        print(f"¡ERROR AL ANEXAR! {e}. Datos: {nuevo_registro}")

            dbf_table.close()
            archivos_dbf_generados.append(dbf_filepath)

        # 4. Comprimir y enviar
        if not archivos_dbf_generados:
            return jsonify({'error': 'No se generaron archivos, revise los datos del Excel.'}), 500

        zip_io = io.BytesIO()
        with zipfile.ZipFile(zip_io, 'w', zipfile.ZIP_DEFLATED) as zf:
            for f_path in archivos_dbf_generados:
                zf.write(f_path, os.path.basename(f_path))
                os.remove(f_path)
                
        zip_io.seek(0)

        return send_file(zip_io,
                         mimetype='application/zip',
                         as_attachment=True,
                         download_name='conversiones_dbf.zip')

    except Exception as e:
        print(f"Error grave en /descargar-dbf: {e}")
        return jsonify({'error': str(e)}), 500





# ==============================================================================

# LÓGICA CORREGIDA: EXCLUSIVA PARA ACCIONES PERSUASIVAS (PRODUCCIÓN REAPERTURAS)

# ==============================================================================



def seguro_parsear_fecha(valor):

    """

    Parsea de manera flexible y robusta fechas.

    Filtra estrictamente los objetos NaT de Pandas para no corromper el DBF.

    """

    if pd.isna(valor) or valor in (None, 'None', ''):

        return None

   

    # Si ya es un objeto datetime o Timestamp

    if isinstance(valor, (datetime, pd.Timestamp)):

        if pd.isna(valor): # Filtro extra por si el Timestamp es un NaT

            return None

        return valor.date()

   

    val_str = str(valor).strip()

    for formato in ('%d/%m/%Y', '%Y-%m-%d', '%d/%m/%Y %H:%M:%S', '%Y-%m-%d %H:%M:%S'):

        try:

            return datetime.strptime(val_str, formato).date()

        except ValueError:

            continue

           

    # Último recurso usando Pandas

    try:

        dt = pd.to_datetime(val_str, errors='coerce')

        if pd.isna(dt): # Si falla, retorna NaT, lo bloqueamos y retornamos None

            return None

        return dt.date()

    except:

        return None


def procesar_tablas_persuasivas(archivos_base, archivo_reporte_path):

    temp_dir = tempfile.mkdtemp()

    dbf_files = {}

    ahora_global = datetime.now()
    fecha_global = ahora_global.date()
    hora_global_str = ahora_global.strftime('%H:%M:%S')
    for f in archivos_base:
        f_path = os.path.join(temp_dir, f.filename.lower())
        f.save(f_path)
        if f.filename.lower().endswith('.dbf'):
            name_base = os.path.splitext(f.filename.lower())[0]
            dbf_files[name_base] = f_path

    df_raw = pd.read_excel(archivo_reporte_path, header=None)
    fila_cabecera_idx = 0

    for idx, fila in df_raw.iterrows():
        valores_celdas = [str(celda).strip().upper() for celda in fila.dropna()]
        if 'NRCX_CLI' in valores_celdas or 'NRCX_OBS' in valores_celdas:
            fila_cabecera_idx = idx
            break
    df_reporte = pd.read_excel(archivo_reporte_path, skiprows=fila_cabecera_idx)
    df_reporte.columns = df_reporte.columns.str.strip().str.upper()

    if 'NRCX_CLI' in df_reporte.columns:
        df_reporte['NRCX_CLI'] = df_reporte['NRCX_CLI'].astype(str).str.strip().str.zfill(11)

    registros_finales = []

    # 1. Modificar tabla secundaria/Detalles (nrcxobs1.dbf)
    tabla1_key = [k for k in dbf_files.keys() if 'obs1' in k]

    if tabla1_key:
        dbf1_path = dbf_files[tabla1_key[0]]
        table1 = dbf.Table(dbf1_path)
        table1.open(mode=dbf.READ_WRITE)

        for record in table1:
            cli_cod = str(record.nrcx_cli).strip().zfill(11)
            match = df_reporte[df_reporte['NRCX_CLI'] == cli_cod]

            if not match.empty:
                row = match.iloc[0]
                fecha_fob_limpia = seguro_parsear_fecha(row.get('NRCX_FOB'))

                dbf.write(record,
                    nrcx_obs=int(float(row['NRCX_OBS'])) if 'NRCX_OBS' in row and pd.notna(row['NRCX_OBS']) else record.nrcx_obs,
                    nrcx_glo=str(row['NRCX_GLO'])[:30].strip() if 'NRCX_GLO' in row and pd.notna(row['NRCX_GLO']) else record.nrcx_glo,
                    nrcx_fob=fecha_fob_limpia if fecha_fob_limpia is not None else record.nrcx_fob,
                    nrcx_hob=str(row['NRCX_HOB'])[:8].strip() if 'NRCX_HOB' in row and pd.notna(row['NRCX_HOB']) else record.nrcx_hob
                )
            registros_finales.append({
                'NRCX_OFI': record.nrcx_ofi,
                'NRCX_AGE': record.nrcx_age,
                'NRCX_NRO': record.nrcx_nro,
                'NRCX_CLI': cli_cod,
                'NRCX_NOM': str(record.nrcx_nom).strip(),
                'NRCX_DIR': str(record.nrcx_dir).strip(),
                'NRCX_MED': str(record.nrcx_med).strip(),
                'NRCX_TAR': str(record.nrcx_tar).strip(),
                'NRCX_OBS': record.nrcx_obs,
                'NRCX_FOB': str(record.nrcx_fob) if record.nrcx_fob else '',
                'NRCX_HOB': str(record.nrcx_hob).strip(),
                'NRCX_GLO': str(record.nrcx_glo).strip(),
                'SERVIDOR': str(record.servidor).strip()
            })
        table1.close()

    # 2. Modificar cabecera/Maestra de Carga (nrcxobs.dbf)
    tabla0_key = [k for k in dbf_files.keys() if 'obs1' not in k]
    if tabla0_key:
        dbf0_path = dbf_files[tabla0_key[0]]
        table0 = dbf.Table(dbf0_path)
        table0.open(mode=dbf.READ_WRITE)
        for record in table0:
            dbf.write(record,
                nrcx_fex=fecha_global,
                nrcx_hex=hora_global_str
            )
        table0.close()

    return temp_dir, registros_finales

@app.route('/api/persuasivas/previsualizar', methods=['POST'])
def previsualizar_persuasivas():
    if 'archivos_base' not in request.files or 'reporte' not in request.files:
        return jsonify({'error': 'Faltan archivos requeridos para Persuasivas.'}), 400
    
    archivos_base = request.files.getlist('archivos_base')
    reporte = request.files['reporte']

    with tempfile.NamedTemporaryFile(delete=False, suffix='.xlsx') as tmp:
        reporte.save(tmp.name)
        archivo_reporte_path = tmp.name
    try:
        _, registros = procesar_tablas_persuasivas(archivos_base, archivo_reporte_path)
        df = pd.DataFrame(registros)
        data_agrupada = {}

        if not df.empty:
            # SOLUCIÓN CRÍTICA PARA EL JSON: Reemplaza los NaN (flotantes) por strings vacíos.
            df = df.fillna('')
            for servidor, group in df.groupby('SERVIDOR'):
                data_agrupada[str(servidor)] = group.to_dict(orient='records')
        return jsonify(data_agrupada)

    except Exception as e:
        print(f"Error en previsualizar_persuasivas: {e}")
        return jsonify({'error': str(e)}), 500

    finally:
        if os.path.exists(archivo_reporte_path):
            os.remove(archivo_reporte_path)





@app.route('/api/persuasivas/descargar', methods=['POST'])
def descargar_persuasivas():
    if 'archivos_base' not in request.files or 'reporte' not in request.files:
        return jsonify({'error': 'Faltan archivos requeridos para Persuasivas.'}), 400

    archivos_base = request.files.getlist('archivos_base')
    reporte = request.files['reporte']

    with tempfile.NamedTemporaryFile(delete=False, suffix='.xlsx') as tmp:
        reporte.save(tmp.name)
        archivo_reporte_path = tmp.name

    try:
        temp_dir, _ = procesar_tablas_persuasivas(archivos_base, archivo_reporte_path)
        zip_output_path = os.path.join(temp_dir, 'entregable_persuasivas.zip')
        with zipfile.ZipFile(zip_output_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
            for root, _, files in os.walk(temp_dir):
                for file in files:
                    if file.endswith(('.dbf', '.cdx')):
                        zipf.write(os.path.join(root, file), file)

        return send_file(zip_output_path, as_attachment=True, download_name='entregable_persuasivas.zip')

    except Exception as e:
        print(f"Error en descargar_persuasivas: {e}")
        return jsonify({'error': str(e)}), 500

    finally:
        if os.path.exists(archivo_reporte_path):
            os.remove(archivo_reporte_path) 


# ==============================================================================
# LÓGICA EXCLUSIVA PARA CIERRES SIMPLES (NEXPACCI / NEXPACC1 / NEXPACC2 + .CDX)
# Genera exactamente el mismo formato FoxPro 2.x (0x03) que produce el supervisor
# manualmente (NEXPACCI.dbf 14 cols, NEXPACC1.dbf 32 cols, NEXPACC2.dbf 12 cols),
# manteniendo el orden físico y las claves de índice del archivo original para que
# los 3 archivos .CDX (INEXPACCCICLO, INEXPAC1, INEXPAC3) sigan 100% válidos.
# ==============================================================================

_ESQUEMA_NEXPACC1_FOX2X = [
    ('NEX_OFI',    'N',  3, 0),
    ('NEX_AGE',    'N',  2, 0),
    ('NEX_NRO',    'N',  9, 0),
    ('NEX_CLI',    'C', 11, 0),
    ('NEX_DIR',    'C', 70, 0),
    ('NEX_MED',    'C', 10, 0),
    ('NEX_CIC',    'N',  3, 0),
    ('NEX_TAR',    'C',  3, 0),
    ('NEX_NOM',    'C', 40, 0),
    ('NEX_DEU',    'N', 13, 0),
    ('NEX_MES',    'N',  7, 0),
    ('NEX_MCU',    'N', 13, 0),
    ('NEX_NCU',    'N',  7, 0),
    ('NEX_OLD',    'N',  5, 0),
    ('NEX_OBS',    'N',  3, 0),
    ('NEX_NIV',    'N',  3, 0),
    ('NEX_FEC',    'D',  8, 0),
    ('NEX_HRA',    'C',  8, 0),
    ('NEX_GLO',    'C', 50, 0),
    ('NRCX_OPECX', 'N',  5, 0),
    ('SERVIDOR',   'C', 15, 0),
    ('NRX_AMB',    'N',  3, 0),
    ('ECA',        'N',  2, 0),
    ('CODPRECINT', 'N',  3, 0),
    ('TIPODISPCX', 'N',  3, 0),
    ('GRUPO',      'N', 11, 0),
    ('SGRUPO',     'N', 11, 0),
    ('SECCEN',     'N', 11, 0),
    ('MANZCEN',    'N', 11, 0),
    ('LOTECEN',    'N', 11, 0),
    ('CARGA',      'N', 11, 0),
    ('ORDEN',      'N', 11, 0),
]


def _norm_num_clave_dbf(valor):
    """Normaliza claves numéricas (OFI, AGE, NRO) a string entero limpio."""
    if valor is None or pd.isna(valor):
        return ''
    s = str(valor).strip()
    if not s or s.lower() == 'nan':
        return ''
    try:
        return str(int(float(s)))
    except (ValueError, TypeError):
        return s


def _norm_cli_clave_dbf(valor):
    """
    Normaliza NEX_CLI quitando ceros a la izquierda para cruzar tanto
    suministros de 7 dígitos (0210816) como de 11 dígitos (09060110970),
    incluso si Excel los leyó como float/int.
    """
    if valor is None or pd.isna(valor):
        return ''
    s = str(valor).strip()
    if not s or s.lower() == 'nan':
        return ''
    if s.endswith('.0') and s[:-2].replace('-', '').isdigit():
        s = s[:-2]
    sin_ceros = s.lstrip('0')
    return sin_ceros if sin_ceros else s


def _parse_entero_dbf(valor, default=0, redondear=False):
    """Parsea un entero seguro para campos Numeric (0 decimales) del DBF Fox2x."""
    if valor is None or pd.isna(valor):
        return default
    s = str(valor).strip()
    if not s or s.lower() in ('nan', 'none'):
        return default
    try:
        f = float(s)
        if redondear:
            return int(f + 0.5) if f >= 0 else int(f - 0.5)
        return int(f)
    except (ValueError, TypeError):
        return default


def _parse_hora_dbf(valor):
    """Parsea hora a formato HH:MM:SS (máx 8 caracteres) para NEX_HRA."""
    if valor is None or pd.isna(valor):
        return ''
    if hasattr(valor, 'strftime'):
        return valor.strftime('%H:%M:%S')
    s = str(valor).strip()
    if not s or s.lower() in ('nan', 'none', 'nat'):
        return ''
    if ' ' in s:
        s = s.split(' ')[-1].strip()
    return s[:8]


def _sanitizar_texto_dbf(texto, max_len=None):
    """Elimina comillas y saltos de línea que rompen sentencias SQL en FoxPro (SQLEXEC CONXAGUA/CONXDESA)."""
    if not texto:
        return ''
    s = str(texto).replace('\r', ' ').replace('\n', ' ').replace('\t', ' ')
    for ch in ("'", '"', '’', '‘', '`'):
        if ch in s:
            s = s.replace(ch, '')
    s = s.rstrip()
    return s[:max_len] if max_len is not None else s


def _parse_texto_dbf(valor, max_len=50):
    """Parsea texto limpio para campos Character del DBF (sin comillas que rompan FoxPro/SQL)."""
    if valor is None or pd.isna(valor):
        return ''
    s = str(valor).strip()
    if not s or s.lower() in ('nan', 'none'):
        return ''
    return _sanitizar_texto_dbf(s, max_len=max_len)


def _convertir_vfp3_a_fox2x_bytes(raw_bytes, campos_cero_si_vacio=()):
    """
    Convierte un DBF Visual FoxPro 3.0 (0x30 con backlink de 263 bytes) a
    FoxPro 2.x (0x03) conservando exactamente los registros, el flag MDX (0x01)
    y el código de página (0x03), idéntico byte a byte a COPY TO ... TYPE FOX2X.
    """
    import struct
    ver, yy, mm, dd, nrec, hlen, rlen = struct.unpack('<BBBB I H H', raw_bytes[:12])
    pos = 32
    fields = []
    fbytes = bytearray()
    disp = 1
    while pos < hlen and raw_bytes[pos] != 0x0D:
        f = bytearray(raw_bytes[pos:pos + 32])
        name = f[:11].split(b'\x00')[0].decode('latin1').upper()
        ftype = chr(f[11])
        flen = f[16]
        fdec = f[17]
        struct.pack_into('<I', f, 12, disp)
        f[18] = 0x00
        fields.append((name, ftype, flen, fdec, disp))
        fbytes.extend(f)
        disp += flen
        pos += 32

    new_hlen = 32 + len(fbytes) + 1
    hdr = bytearray(raw_bytes[:32])
    hdr[0] = 0x03
    struct.pack_into('<H', hdr, 8, new_hlen)

    data = bytearray(raw_bytes[hlen:])
    if campos_cero_si_vacio:
        campos_set = {c.upper() for c in campos_cero_si_vacio}
        for i in range(nrec):
            base_off = i * rlen
            for name, ftype, flen, fdec, fdisp in fields:
                if name in campos_set:
                    sl = data[base_off + fdisp: base_off + fdisp + flen]
                    if sl.strip() == b'':
                        data[base_off + fdisp: base_off + fdisp + flen] = b'0'.rjust(flen, b' ')

    return bytes(hdr) + bytes(fbytes) + b'\x0d' + bytes(data)


def _leer_dbf_crudo_dicts(raw_bytes):
    """Lee un archivo DBF crudo (VFP3 o Fox2x) en lista de dicts preservando cp1252."""
    import struct
    ver, yy, mm, dd, nrec, hlen, rlen = struct.unpack('<BBBB I H H', raw_bytes[:12])
    pos = 32
    fields = []
    while pos < hlen and raw_bytes[pos] != 0x0D:
        f = raw_bytes[pos:pos + 32]
        name = f[:11].split(b'\x00')[0].decode('latin1').upper()
        ftype = chr(f[11])
        flen = f[16]
        fdec = f[17]
        fields.append((name, ftype, flen, fdec))
        pos += 32

    rows = []
    for i in range(nrec):
        off = hlen + i * rlen
        rec = raw_bytes[off:off + rlen]
        if len(rec) < rlen:
            break
        d = {'_DEL': rec[0:1]}
        c = 1
        for name, ftype, flen, fdec in fields:
            raw_val = rec[c:c + flen]
            d[name] = raw_val.decode('cp1252', errors='replace')
            c += flen
        rows.append(d)

    meta = {'yy': yy, 'mm': mm, 'dd': dd, 'mdx': raw_bytes[28], 'lang': raw_bytes[29]}
    return meta, rows


def _construir_nexpacc1_fox2x_bytes(meta, filas_32):
    """
    Construye NEXPACC1.dbf en formato FoxPro 2.x (0x03) con las 32 columnas
    exactas que genera el proceso manual del supervisor (hlen=1057, rlen=377,
    mdx=0x01, lang=0x03, EOF=0x1a).
    """
    import struct
    nrec = len(filas_32)
    fbytes = bytearray()
    disp = 1
    for name, ftype, flen, fdec in _ESQUEMA_NEXPACC1_FOX2X:
        desc = bytearray(32)
        nb = name.encode('ascii')[:11]
        desc[:len(nb)] = nb
        desc[11] = ord(ftype)
        struct.pack_into('<I', desc, 12, disp)
        desc[16] = flen
        desc[17] = fdec
        desc[18] = 0x00
        fbytes.extend(desc)
        disp += flen

    hlen = 32 + len(fbytes) + 1  # 1057
    rlen = disp                  # 377

    hdr = bytearray(32)
    hdr[0] = 0x03
    hdr[1] = meta.get('yy', 26)
    hdr[2] = meta.get('mm', 1)
    hdr[3] = meta.get('dd', 1)
    struct.pack_into('<I', hdr, 4, nrec)
    struct.pack_into('<H', hdr, 8, hlen)
    struct.pack_into('<H', hdr, 10, rlen)
    hdr[28] = meta.get('mdx', 0x01)
    hdr[29] = meta.get('lang', 0x03)

    out = bytearray(hdr)
    out.extend(fbytes)
    out.append(0x0D)

    for row in filas_32:
        out.extend(row.get('_DEL', b' ')[:1] or b' ')
        for name, ftype, flen, fdec in _ESQUEMA_NEXPACC1_FOX2X:
            val = row.get(name)
            if ftype == 'C':
                txt = '' if val is None else str(val)
                b = txt.encode('cp1252', errors='replace')[:flen].ljust(flen, b' ')
            elif ftype == 'D':
                txt = '' if val is None else str(val).strip()
                b = txt.encode('ascii', errors='replace')[:8].ljust(8, b' ') if len(txt) == 8 else b' ' * 8
            else:  # 'N' (0 decimales)
                if val is None or val == '':
                    b = b'0'.rjust(flen, b' ')
                else:
                    s_num = str(int(val))
                    b = s_num.encode('ascii')[-flen:].rjust(flen, b' ')
            out.extend(b)

    out.append(0x1A)
    return bytes(out)


def procesar_tablas_cierres(archivos_base, archivo_reporte_path):
    temp_dir = tempfile.mkdtemp()
    try:
        archivos_por_stem = {}

        for f in archivos_base:
            nombre_seguro = os.path.basename(f.filename or '').strip()
            if not nombre_seguro:
                continue
            ext = os.path.splitext(nombre_seguro)[1].lower()
            stem = os.path.splitext(nombre_seguro)[0].lower()
            f_path = os.path.join(temp_dir, nombre_seguro)
            f.save(f_path)
            archivos_por_stem[(stem, ext)] = f_path

        # Identificar los 3 DBF base (Nexpacci, Nexpacc1, Nexpacc2)
        key_acc1 = next((k for k in archivos_por_stem if k[1] == '.dbf' and 'acc1' in k[0]), None)
        if not key_acc1:
            raise ValueError('No se encontró el archivo Nexpacc1.DBF entre los archivos base cargados.')
        key_acci = next((k for k in archivos_por_stem if k[1] == '.dbf' and 'acci' in k[0]), None)
        key_acc2 = next((k for k in archivos_por_stem if k[1] == '.dbf' and 'acc2' in k[0]), None)

        # Leer reporte Excel detectando automáticamente la fila de encabezados (fila 1 o 2)
        df_raw = pd.read_excel(archivo_reporte_path, header=None)
        fila_cabecera_idx = 0
        for idx, fila in df_raw.iterrows():
            valores = {str(c).strip().upper() for c in fila.dropna()}
            if 'NEX_CLI' in valores and ('NEX_OBS' in valores or 'NEX_NRO' in valores or 'NEX_FEC' in valores):
                fila_cabecera_idx = idx
                break

        df_reporte = pd.read_excel(
            archivo_reporte_path,
            skiprows=fila_cabecera_idx,
            dtype={'NEX_CLI': str, 'nex_cli': str}
        )
        df_reporte.columns = df_reporte.columns.astype(str).str.strip().str.upper()

        if 'NEX_CLI' not in df_reporte.columns:
            raise ValueError('El reporte Excel de Cierres no contiene la columna obligatoria NEX_CLI.')

        # Índices de búsqueda O(1) para cruzar contra Nexpacc1.DBF
        idx_exacto = {}   # (ofi, age, nro, cli_norm) -> row_dict
        idx_nro_cli = {}  # (nro, cli_norm) -> row_dict
        idx_cli = {}      # cli_norm -> row_dict
        xl_servidores = set()
        xl_ofis = set()
        xl_nros = set()

        for xl_idx, (_, row) in enumerate(df_reporte.iterrows()):
            cli_norm = _norm_cli_clave_dbf(row.get('NEX_CLI'))
            if not cli_norm:
                continue
            ofi = _norm_num_clave_dbf(row.get('NEX_OFI'))
            age = _norm_num_clave_dbf(row.get('NEX_AGE'))
            nro = _norm_num_clave_dbf(row.get('NEX_NRO'))
            srv = _parse_texto_dbf(row.get('SERVIDOR'), 30)
            if srv:
                xl_servidores.add(srv)
            if ofi:
                xl_ofis.add(ofi)
            if nro:
                xl_nros.add(nro)
            row_dict = row.to_dict()
            row_dict['_xl_pos'] = xl_idx
            if ofi and age and nro:
                idx_exacto[(ofi, age, nro, cli_norm)] = row_dict
            if nro:
                idx_nro_cli[(nro, cli_norm)] = row_dict
            idx_cli[cli_norm] = row_dict

        # 1. Leer Nexpacc1.DBF original y construir NEXPACC1.dbf (Fox2x 0x03, 32 cols)
        #    ordenado exactamente como el Excel (igual al proceso manual) y reindexado
        #    en FoxPro 2.x puro (.CDX sin bits VFP3)
        raw_acc1 = open(archivos_por_stem[key_acc1], 'rb').read()
        meta_acc1, orig_rows_acc1 = _leer_dbf_crudo_dicts(raw_acc1)

        filas_con_orden = []
        coincidencias = 0
        dbf_servidores = set()
        dbf_ofis = set()
        dbf_nros = set()

        for orig_idx, orig in enumerate(orig_rows_acc1):
            ofi_str = _norm_num_clave_dbf(orig.get('NEX_OFI'))
            age_str = _norm_num_clave_dbf(orig.get('NEX_AGE'))
            nro_str = _norm_num_clave_dbf(orig.get('NEX_NRO'))
            cli_original = orig.get('NEX_CLI', '').strip()
            cli_norm = _norm_cli_clave_dbf(cli_original)
            srv_orig = orig.get('SERVIDOR', '').strip()
            if srv_orig:
                dbf_servidores.add(srv_orig)
            if ofi_str:
                dbf_ofis.add(ofi_str)
            if nro_str:
                dbf_nros.add(nro_str)

            xl = (
                idx_exacto.get((ofi_str, age_str, nro_str, cli_norm))
                or idx_nro_cli.get((nro_str, cli_norm))
                or idx_cli.get(cli_norm)
            )
            if xl is not None:
                coincidencias += 1

            # Fecha: Excel -> YYYYMMDD (o conservar original si existía)
            fec_dbf_str = orig.get('NEX_FEC', '').strip()
            fec_iso = ''
            if xl is not None:
                v_fec = seguro_parsear_fecha(xl.get('NEX_FEC'))
                if v_fec is not None:
                    fec_dbf_str = v_fec.strftime('%Y%m%d')
                    fec_iso = v_fec.strftime('%Y-%m-%d')
            elif len(fec_dbf_str) == 8:
                fec_iso = f"{fec_dbf_str[:4]}-{fec_dbf_str[4:6]}-{fec_dbf_str[6:8]}"

            hra_val = _parse_hora_dbf(xl.get('NEX_HRA')) if xl is not None else orig.get('NEX_HRA', '').strip()
            glo_val = _parse_texto_dbf(xl.get('NEX_GLO'), max_len=50) if xl is not None else _sanitizar_texto_dbf(orig.get('NEX_GLO', '').strip(), max_len=50)

            obs_val = _parse_entero_dbf(xl.get('NEX_OBS'), default=_parse_entero_dbf(orig.get('NEX_OBS'), 0)) if xl is not None else _parse_entero_dbf(orig.get('NEX_OBS'), 0)
            niv_val = _parse_entero_dbf(xl.get('NEX_NIV'), default=_parse_entero_dbf(orig.get('NEX_NIV'), 0)) if xl is not None else _parse_entero_dbf(orig.get('NEX_NIV'), 0)
            ope_val = _parse_entero_dbf(xl.get('NRCX_OPECX'), default=_parse_entero_dbf(orig.get('NRCX_OPECX'), 0)) if xl is not None else _parse_entero_dbf(orig.get('NRCX_OPECX'), 0)

            raw_amb = None
            if xl is not None:
                raw_amb = xl.get('NRX_AMB') if 'NRX_AMB' in xl else xl.get('NRCX_AMB')
            amb_orig = orig.get('NRCX_AMB', orig.get('NRX_AMB', ''))
            amb_val = _parse_entero_dbf(raw_amb, default=_parse_entero_dbf(amb_orig, 0)) if xl is not None else _parse_entero_dbf(amb_orig, 0)

            eca_val = _parse_entero_dbf(xl.get('ECA'), 0) if xl is not None else 0
            codprec_val = _parse_entero_dbf(xl.get('CODPRECINT'), 0) if xl is not None else 0
            tipodisp_val = _parse_entero_dbf(xl.get('TIPODISPCX'), 0) if xl is not None else 0
            grupo_val = _parse_entero_dbf(xl.get('GRUPO'), 0) if xl is not None else 0
            sgrupo_val = _parse_entero_dbf(xl.get('SGRUPO'), 0) if xl is not None else 0
            seccen_val = _parse_entero_dbf(xl.get('SECCEN'), 0) if xl is not None else 0
            manzcen_val = _parse_entero_dbf(xl.get('MANZCEN'), 0) if xl is not None else 0
            lotecen_val = _parse_entero_dbf(xl.get('LOTECEN'), 0) if xl is not None else 0
            carga_val = _parse_entero_dbf(xl.get('CARGA'), _parse_entero_dbf(orig.get('CARGARD'), 0)) if xl is not None else _parse_entero_dbf(orig.get('CARGARD'), 0)
            orden_val = _parse_entero_dbf(xl.get('ORDEN'), _parse_entero_dbf(orig.get('ORDENRD'), 0)) if xl is not None else _parse_entero_dbf(orig.get('ORDENRD'), 0)

            servidor_val = _sanitizar_texto_dbf(srv_orig, max_len=15) or (_parse_texto_dbf(xl.get('SERVIDOR'), 15) if xl is not None else '')

            fila_32 = {
                '_DEL': orig.get('_DEL', b' '),
                'NEX_OFI': _parse_entero_dbf(orig.get('NEX_OFI'), 0),
                'NEX_AGE': _parse_entero_dbf(orig.get('NEX_AGE'), 0),
                'NEX_NRO': _parse_entero_dbf(orig.get('NEX_NRO'), 0),
                'NEX_CLI': cli_original,
                'NEX_DIR': _sanitizar_texto_dbf(orig.get('NEX_DIR', ''), max_len=70),
                'NEX_MED': _sanitizar_texto_dbf(orig.get('NEX_MED', ''), max_len=10),
                'NEX_CIC': _parse_entero_dbf(orig.get('NEX_CIC'), 0),
                'NEX_TAR': _sanitizar_texto_dbf(orig.get('NEX_TAR', ''), max_len=3),
                'NEX_NOM': _sanitizar_texto_dbf(orig.get('NEX_NOM', ''), max_len=40),
                'NEX_DEU': _parse_entero_dbf(orig.get('NEX_DEU'), 0, redondear=True),
                'NEX_MES': _parse_entero_dbf(orig.get('NEX_MES'), 0),
                'NEX_MCU': _parse_entero_dbf(orig.get('NEX_MCU'), 0, redondear=True),
                'NEX_NCU': _parse_entero_dbf(orig.get('NEX_NCU'), 0),
                'NEX_OLD': _parse_entero_dbf(orig.get('NEX_OLD'), 0),
                'NEX_OBS': obs_val,
                'NEX_NIV': niv_val,
                'NEX_FEC': fec_dbf_str,
                'NEX_HRA': hra_val,
                'NEX_GLO': glo_val,
                'NRCX_OPECX': ope_val,
                'SERVIDOR': servidor_val,
                'NRX_AMB': amb_val,
                'ECA': eca_val,
                'CODPRECINT': codprec_val,
                'TIPODISPCX': tipodisp_val,
                'GRUPO': grupo_val,
                'SGRUPO': sgrupo_val,
                'SECCEN': seccen_val,
                'MANZCEN': manzcen_val,
                'LOTECEN': lotecen_val,
                'CARGA': carga_val,
                'ORDEN': orden_val,
            }
            reg_preview = {
                'NEX_OFI': fila_32['NEX_OFI'],
                'NEX_AGE': fila_32['NEX_AGE'],
                'NEX_NRO': fila_32['NEX_NRO'],
                'NEX_CLI': cli_original,
                'NEX_NOM': fila_32['NEX_NOM'],
                'NEX_OBS': obs_val,
                'NEX_NIV': niv_val,
                'NRCX_OPECX': ope_val,
                'NRX_AMB': amb_val,
                'CODPRECINT': codprec_val,
                'TIPODISPCX': tipodisp_val,
                'NEX_FEC': fec_iso,
                'NEX_HRA': hra_val,
                'NEX_GLO': glo_val,
                'CARGA': carga_val,
                'ORDEN': orden_val,
                'SERVIDOR': servidor_val or 'SIN SERVIDOR',
            }
            sort_key = (0, xl['_xl_pos']) if xl is not None else (1, orig_idx)
            filas_con_orden.append((sort_key, fila_32, reg_preview))

        # Ordenar filas exactamente en el orden del Excel (igual que MANUAL.zip)
        filas_con_orden.sort(key=lambda item: item[0])
        filas_fox2x = [item[1] for item in filas_con_orden]
        registros_finales = [item[2] for item in filas_con_orden]

        if orig_rows_acc1 and idx_cli and coincidencias == 0:
            dbf_srv_txt = ', '.join(sorted(dbf_servidores)) or 'N/D'
            xl_srv_txt = ', '.join(sorted(xl_servidores)) or 'N/D'
            dbf_ofi_txt = ', '.join(sorted(dbf_ofis)) or 'N/D'
            xl_ofi_txt = ', '.join(sorted(xl_ofis)) or 'N/D'
            dbf_nros_s = sorted(dbf_nros, key=lambda x: int(x) if x.isdigit() else 0)
            xl_nros_s = sorted(xl_nros, key=lambda x: int(x) if x.isdigit() else 0)
            dbf_nro_txt = ', '.join(dbf_nros_s[:6]) + ('...' if len(dbf_nros_s) > 6 else '')
            xl_nro_txt = ', '.join(xl_nros_s[:6]) + ('...' if len(xl_nros_s) > 6 else '')
            raise ValueError(
                f"No hubo ninguna coincidencia entre Nexpacc1.DBF ({len(orig_rows_acc1)} registros) "
                f"y el Excel ({len(idx_cli)} suministros). "
                f"Los archivos no corresponden al mismo lote/servidor: "
                f"DBF base [SERVIDOR: {dbf_srv_txt}, OFI: {dbf_ofi_txt}, NRO: {dbf_nro_txt}] vs "
                f"Excel [SERVIDOR: {xl_srv_txt}, OFI: {xl_ofi_txt}, NRO: {xl_nro_txt}]. "
                f"Verifica que los DBF/CDX origen y el Excel sean del mismo servidor y fecha."
            )

        from .cierres_cdx import (
            construir_nexpacci_cdx,
            construir_nexpacc1_cdx,
            construir_nexpacc2_cdx,
        )

        # Carpeta limpia de salida con exactamente los 6 archivos en formato FoxPro 2.x puro
        out_dir = os.path.join(temp_dir, 'salida_cierres')
        os.makedirs(out_dir, exist_ok=True)

        # 1) NEXPACC1.dbf + Nexpacc1.CDX (FoxPro 2.x 0x03, 32 cols, reindexado)
        with open(os.path.join(out_dir, 'NEXPACC1.dbf'), 'wb') as fw:
            fw.write(_construir_nexpacc1_fox2x_bytes(meta_acc1, filas_fox2x))
        with open(os.path.join(out_dir, 'Nexpacc1.CDX'), 'wb') as fw:
            fw.write(construir_nexpacc1_cdx(filas_fox2x))

        # 2) NEXPACCI.dbf + Nexpacci.CDX (FoxPro 2.x 0x03, NEX_GRA vacío -> 0, reindexado)
        if key_acci:
            raw_acci = open(archivos_por_stem[key_acci], 'rb').read()
            b_acci_fox2x = _convertir_vfp3_a_fox2x_bytes(raw_acci, campos_cero_si_vacio=('NEX_GRA',))
            with open(os.path.join(out_dir, 'NEXPACCI.dbf'), 'wb') as fw:
                fw.write(b_acci_fox2x)
            _, rows_acci = _leer_dbf_crudo_dicts(b_acci_fox2x)
            with open(os.path.join(out_dir, 'Nexpacci.CDX'), 'wb') as fw:
                fw.write(construir_nexpacci_cdx(rows_acci))

        # 3) NEXPACC2.dbf + Nexpacc2.CDX (FoxPro 2.x 0x03, reindexado)
        if key_acc2:
            raw_acc2 = open(archivos_por_stem[key_acc2], 'rb').read()
            b_acc2_fox2x = _convertir_vfp3_a_fox2x_bytes(raw_acc2)
            with open(os.path.join(out_dir, 'NEXPACC2.dbf'), 'wb') as fw:
                fw.write(b_acc2_fox2x)
            _, rows_acc2 = _leer_dbf_crudo_dicts(b_acc2_fox2x)
            with open(os.path.join(out_dir, 'Nexpacc2.CDX'), 'wb') as fw:
                fw.write(construir_nexpacc2_cdx(rows_acc2))

        return temp_dir, out_dir, registros_finales
    except Exception:
        shutil.rmtree(temp_dir, ignore_errors=True)
        raise


@app.route('/api/cierres/previsualizar', methods=['POST'])
def previsualizar_cierres():
    if 'archivos_base' not in request.files or 'reporte' not in request.files:
        return jsonify({'error': 'Faltan archivos requeridos para Cierres Simples.'}), 400

    archivos_base = request.files.getlist('archivos_base')
    reporte = request.files['reporte']

    with tempfile.NamedTemporaryFile(delete=False, suffix='.xlsx') as tmp:
        reporte.save(tmp.name)
        archivo_reporte_path = tmp.name

    temp_dir = None
    try:
        temp_dir, _, registros = procesar_tablas_cierres(archivos_base, archivo_reporte_path)
        df = pd.DataFrame(registros)
        data_agrupada = {}

        if not df.empty:
            df = df.fillna('')
            for servidor, group in df.groupby('SERVIDOR'):
                data_agrupada[str(servidor)] = group.to_dict(orient='records')
        return jsonify(data_agrupada)

    except ValueError as ve:
        return jsonify({'error': str(ve)}), 400

    except Exception as e:
        print(f"Error en previsualizar_cierres: {e}")
        return jsonify({'error': str(e)}), 500

    finally:
        if os.path.exists(archivo_reporte_path):
            os.remove(archivo_reporte_path)
        if temp_dir and os.path.isdir(temp_dir):
            shutil.rmtree(temp_dir, ignore_errors=True)


@app.route('/api/cierres/descargar', methods=['POST'])
def descargar_cierres():
    if 'archivos_base' not in request.files or 'reporte' not in request.files:
        return jsonify({'error': 'Faltan archivos requeridos para Cierres Simples.'}), 400

    archivos_base = request.files.getlist('archivos_base')
    reporte = request.files['reporte']

    with tempfile.NamedTemporaryFile(delete=False, suffix='.xlsx') as tmp:
        reporte.save(tmp.name)
        archivo_reporte_path = tmp.name

    temp_dir = None
    try:
        temp_dir, out_dir, _ = procesar_tablas_cierres(archivos_base, archivo_reporte_path)
        zip_buffer = io.BytesIO()
        with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zipf:
            for file in sorted(os.listdir(out_dir)):
                if file.lower().endswith(('.dbf', '.cdx')):
                    zipf.write(os.path.join(out_dir, file), file)

        zip_buffer.seek(0)
        return send_file(
            zip_buffer,
            mimetype='application/zip',
            as_attachment=True,
            download_name='entregable_cierres.zip'
        )

    except ValueError as ve:
        return jsonify({'error': str(ve)}), 400

    except Exception as e:
        print(f"Error en descargar_cierres: {e}")
        return jsonify({'error': str(e)}), 500

    finally:
        if os.path.exists(archivo_reporte_path):
            os.remove(archivo_reporte_path)
        if temp_dir and os.path.isdir(temp_dir):
            shutil.rmtree(temp_dir, ignore_errors=True)


###### GENERAR CARGAS ######
# --- RUTA 1 (ACTUALIZADA): PREVISUALIZAR LA CARGA (JSON Único) ---
@app.route('/previsualizar-carga', methods=['POST'])
def previsualizar_carga():
    try:
        if 'archivo' not in request.files:
            return jsonify({'error': 'No se encontró el archivo Excel.'}), 400
        
        file = request.files['archivo']
        actividad = request.form.get('actividad')

        if actividad == 'PERSUASIVAS':
            
            # --- SOLUCIÓN REQ 2 y 4: LEER TODO COMO TEXTO ---
            df = pd.read_excel(file, dtype=str)
            df = df.fillna('') # Reemplazamos NaN por strings vacíos

            # 1. Insertar columnas al inicio
            df.insert(0, 'TECNICO', '')
            df.insert(1, 'CARGA', '')
            df.insert(2, 'ORDEN', '')

            # 2. Duplicar columnas 'obs'
            new_obs_cols = []
            if 'nex_obs' in df.columns:
                idx = df.columns.get_loc('nex_obs')
                new_col_name = 'nex_obs_COPIA' # Nuevo nombre
                df.insert(idx + 1, new_col_name, '')
                new_obs_cols.append(new_col_name)

            if 'nrcx_obs' in df.columns:
                idx = df.columns.get_loc('nrcx_obs')
                new_col_name = 'nrcx_obs_COPIA' # Nuevo nombre
                df.insert(idx + 1, new_col_name, '')
                new_obs_cols.append(new_col_name)

            # 3. Añadir SECTOR y MANZANA
            df['SECTOR'] = ''
            df['MANZANA'] = ''
            
            # 4. Búsqueda en Base de Datos
            key_col = None
            if 'nex_cli' in df.columns: key_col = 'nex_cli'
            elif 'nrcx_cli' in df.columns: key_col = 'nrcx_cli'
            elif 'CODIGO' in df.columns: key_col = 'CODIGO'
            
            if not key_col:
                return jsonify({'error': 'No se encontró columna de suministro (nex_cli, nrcx_cli, o CODIGO)'}), 400

            keys_to_lookup = df[key_col].dropna().unique()
            
            lookup_results = db.session.query(
                DataCatastroV2.suministro_p,
                DataCatastroV2.sector,
                DataCatastroV2.manzana
            ).filter(
                DataCatastroV2.suministro_p.in_(keys_to_lookup)
            ).all()
            
            lookup_map = {res.suministro_p: (res.sector, res.manzana) for res in lookup_results}

            # 5. Poblar los datos en el DataFrame
            def get_data_from_map(key, part): # 0 = sector, 1 = manzana
                return lookup_map.get(str(key), ('', ''))[part]
            
            df['SECTOR'] = df[key_col].apply(lambda x: get_data_from_map(x, 0))
            df['MANZANA'] = df[key_col].apply(lambda x: get_data_from_map(x, 1))

            # 6. Ordenar por SECTOR y MANZANA
            df = df.sort_values(by=['SECTOR', 'MANZANA'], ascending=True)

            # 7. Definir las columnas que quieres MANTENER VISIBLES (ORDENADAS)
            visible_cols_list = [
                'TECNICO', 'CARGA', 'ORDEN', 
                'nex_cli', 'nex_dir', 'nex_med', 'nex_nom', 'nex_obs', 'nex_cic',
                'ITEM', 'CODIGO', 'NOMBRE', 'DIRECCION', 'MEDIDOR', 'CICLO',
                'nrcx_cli', 'nrcx_niv', 'nrcx_nom', 'nrcx_dir', 'nrcx_med', 'nrcx_cic', 'nrcx_obs',
                'acciones', 'servidor'
            ]
            visible_cols_list.extend(new_obs_cols) 
            visible_cols_list.extend(['SECTOR', 'MANZANA']) # <-- SECTOR Y MANZANA AL FINAL
            
            final_visible_cols = [col for col in visible_cols_list if col in df.columns]
            
            # 8. Crear el DataFrame de previsualización
            df_preview = df[final_visible_cols]

            # --- INICIO DE LA MODIFICACIÓN ---
            # Devolvemos un objeto con la lista de columnas (en orden)
            # y las filas de datos.
            data_to_send = {
                'columns': final_visible_cols,
                'rows': df_preview.to_dict(orient='records')
            }
            return jsonify(data_to_send)
            # --- FIN DE LA MODIFICACIÓN ---
        
        else:
            return jsonify({'error': f'Lógica para {actividad} aún no implementada.'}), 400

    except Exception as e:
        print(f"Error grave en /previsualizar-carga: {e}")
        return jsonify({'error': str(e)}), 500


@app.route('/descargar-carga', methods=['POST'])
def descargar_carga():
    try:
        if 'archivo' not in request.files:
            return jsonify({'error': 'No se encontró el archivo Excel.'}), 400
        
        file = request.files['archivo']
        actividad = request.form.get('actividad')
        
        # --- MODIFICACIÓN 1: Obtener el nombre original ---
        # Si no se envía, usamos 'carga_generada.xlsx' como respaldo
        nombre_original = request.form.get('nombre_original', 'carga_generada.xlsx')
        
        if actividad == 'PERSUASIVAS':
            
            # --- SOLUCIÓN REQ 2 y 4: LEER TODO COMO TEXTO ---
            df = pd.read_excel(file, dtype=str)
            df = df.fillna('') # Reemplazamos NaN por strings vacíos

            # ... (TODA TU LÓGICA DE PROCESAMIENTO VA AQUÍ) ...
            
            # 1. Insertar columnas
            df.insert(0, 'TECNICO', '')
            df.insert(1, 'CARGA', '')
            df.insert(2, 'ORDEN', '')

            # 2. Duplicar 'obs'
            new_obs_cols = []
            yellow_cols = [] 
            
            if 'nex_obs' in df.columns:
                idx = df.columns.get_loc('nex_obs')
                new_col_name = 'nex_obs_COPIA'
                df.insert(idx + 1, new_col_name, '')
                new_obs_cols.append(new_col_name)
                yellow_cols.append(new_col_name)

            if 'nrcx_obs' in df.columns:
                idx = df.columns.get_loc('nrcx_obs')
                new_col_name = 'nrcx_obs_COPIA'
                df.insert(idx + 1, new_col_name, '')
                new_obs_cols.append(new_col_name)
                yellow_cols.append(new_col_name)

            # 3. Añadir SECTOR y MANZANA
            df['SECTOR'] = ''
            df['MANZANA'] = ''
            yellow_cols.extend(['SECTOR', 'MANZANA'])
            
            # 4. Búsqueda en Base de Datos
            key_col = None
            if 'nex_cli' in df.columns: key_col = 'nex_cli'
            elif 'nrcx_cli' in df.columns: key_col = 'nrcx_cli'
            elif 'CODIGO' in df.columns: key_col = 'CODIGO'
            else:
                return jsonify({'error': 'No se encontró columna de suministro'}), 400

            keys_to_lookup = df[key_col].dropna().unique()
            lookup_results = db.session.query(DataCatastroV2.suministro_p, DataCatastroV2.sector, DataCatastroV2.manzana).filter(DataCatastroV2.suministro_p.in_(keys_to_lookup)).all()
            lookup_map = {res.suministro_p: (res.sector, res.manzana) for res in lookup_results}
            df['SECTOR'] = df[key_col].apply(lambda x: lookup_map.get(str(x), ('', ''))[0])
            df['MANZANA'] = df[key_col].apply(lambda x: lookup_map.get(str(x), ('', ''))[1])

            # 5. Ordenar
            df = df.sort_values(by=['SECTOR', 'MANZANA'], ascending=True)

            # 6. Definir columnas VISIBLES
            visible_cols_list = [
                'TECNICO', 'CARGA', 'ORDEN', 'SECTOR', 'MANZANA',
                'nex_cli', 'nex_dir', 'nex_med', 'nex_nom', 'nex_obs', 'nex_cic',
                'ITEM', 'CODIGO', 'NOMBRE', 'DIRECCION', 'MEDIDOR', 'CICLO',
                'nrcx_cli', 'nrcx_niv', 'nrcx_nom', 'nrcx_dir', 'nrcx_med', 'nrcx_cic', 'nrcx_obs',
                'acciones', 'servidor'
            ]
            visible_cols_list.extend(new_obs_cols) # Solución Req 3
            final_visible_cols = [col for col in visible_cols_list if col in df.columns]

            # --- 7. CREACIÓN DEL EXCEL FORMATEADO ---
            
            output_stream = BytesIO()
            wb = Workbook()
            ws = wb.active
            
            # Escribir los datos en la hoja
            for r in dataframe_to_rows(df, index=False, header=True):
                ws.append(r)

            # --- SOLUCIÓN REQ 5: APLICAR ESTILOS ---
            
            # Definir estilos
            header_fill = PatternFill(start_color="4F81BD", end_color="4F81BD", fill_type="solid") # Azul oscuro
            header_font = Font(color="FFFFFF", bold=True)
            yellow_fill = PatternFill(start_color="FFFFFF00", end_color="FFFFFF00", fill_type="solid") # Amarillo
            thin_border_side = Side(border_style="thin", color="000000")
            cell_border = Border(top=thin_border_side, left=thin_border_side, right=thin_border_side, bottom=thin_border_side)
            
            col_map = {name: get_column_letter(idx) for idx, name in enumerate(df.columns, 1)}

            # Aplicar estilos y formatos
            for col_name in df.columns:
                col_letter = col_map[col_name]
                
                # Ocultar columnas que NO están en la lista visible
                if col_name not in final_visible_cols:
                    ws.column_dimensions[col_letter].hidden = True
                else:
                    # Auto-ajustar las columnas visibles
                    max_length = max((len(str(s)) for s in df[col_name].dropna()), default=0)
                    max_length = max(len(col_name), max_length) + 3
                    ws.column_dimensions[col_letter].width = max_length

                # Pintar las columnas amarillas
                if col_name in yellow_cols:
                    for cell in ws[col_letter]:
                        cell.fill = yellow_fill

            # Aplicar estilo de cabecera y bordes a todo
            for row in ws.iter_rows(min_row=1, max_row=ws.max_row, min_col=1, max_col=ws.max_column):
                for cell in row:
                    # Aplicar bordes a todas las celdas
                    cell.border = cell_border
                    # Aplicar estilo de cabecera a la fila 1
                    if cell.row == 1:
                        cell.fill = header_fill
                        cell.font = header_font

            # Congelar la fila superior y añadir filtro
            ws.freeze_panes = 'A2'
            ws.auto_filter.ref = ws.dimensions
            
            # --- FIN DE ESTILOS ---
            
            # 8. Guardar el Excel en memoria
            wb.save(output_stream)
            output_stream.seek(0)
            
            # --- MODIFICACIÓN 2: Procesar y usar el nombre original ---
            
            # (Ej: "mi_archivo.xls" -> "mi_archivo_procesado.xlsx")
            nombre_base, _ = os.path.splitext(nombre_original)
            nuevo_nombre_descarga = f"{nombre_base}_procesado.xlsx"

            return send_file(
                output_stream,
                mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
                as_attachment=True,
                download_name=nuevo_nombre_descarga # <-- Usamos el nuevo nombre
            )
        
        else:
            return jsonify({'error': f'La descarga para {actividad} aún no está implementada.'}), 400

    except Exception as e:
        print(f"Error grave en /descargar-carga: {e}")
        return jsonify({'error': str(e)}), 500
    

### DASHBOARD ###
@app.route('/api/dashboard-data')
def get_dashboard_data():
    # 1. FILTROS DINÁMICOS (Recibe fecha del selector HTML)
    fecha_str = request.args.get('fecha')
    zona_filtro = request.args.get('zona') # Si quieres filtrar por zona

    # Si no envían fecha, usamos HOY por defecto
    if not fecha_str:
        fecha_str = str(date.today())

    # Consulta Base de Datos
    query = RegistroTrabajo.query.filter(RegistroTrabajo.fecha_ini_ejecucion == fecha_str)
    
    # Si quisieras filtrar por zona (asumiendo que tienes columna 'zona' o 'localidad')
    if zona_filtro and zona_filtro != "Todas":
        query = query.filter(RegistroTrabajo.localidad == zona_filtro)
        
    registros = query.all()

    # Si no hay datos, retornamos ceros
    if not registros:
        return jsonify({
            'kpis': {'total': 0, 'sla': 0, 'efectividad': 0},
            'timeline': [],
            'anomalies': []
        })

    # --- PROCESAMIENTO PANDAS (Igual que antes pero robusto) ---
    data_list = []
    for r in registros:
        if r.hora_ini_ejecucion and r.hora_fin_ejecucion:
            # Calcular duración real para eficiencia
            inicio = datetime.combine(r.fecha_ini_ejecucion, r.hora_ini_ejecucion)
            fin = datetime.combine(r.fecha_fin_ejecucion, r.hora_fin_ejecucion)
            duracion_min = (fin - inicio).total_seconds() / 60
            
            data_list.append({
                'operario': r.operario,
                'actividad': r.actividad,
                'fecha_cargue': r.fecha_cargue,
                'inicio_dt': inicio,
                'fin_dt': fin,
                'duracion': duracion_min
            })

    df = pd.DataFrame(data_list)
    if df.empty:
         return jsonify({'kpis': {'total': 0}, 'timeline': [], 'anomalies': []})

    # KPI 1: Total
    total_ordenes = len(df)
    
    # KPI 2: SLA (Promedio días)
    df['fecha_cargue'] = pd.to_datetime(df['fecha_cargue'])
    avg_sla = (df['inicio_dt'] - df['fecha_cargue']).dt.days.mean()

    # KPI 3: Tiempo Efectivo (Simplificado para el ejemplo)
    # Suponemos turno de 8 horas (480 min). Qué % del tiempo estuvieron en órdenes?
    tiempo_total_trabajado = df.groupby('operario')['duracion'].sum().mean()
    efectividad = (tiempo_total_trabajado / 480) * 100 

    # TIMELINE
    timeline_data = []
    colores = {'Corte': '#D7263D', 'Inspección': '#008FFB', 'Lectura': '#00E396', 'Mantenimiento': '#FEB019'}
    
    for _, row in df.iterrows():
        actividad = row['actividad'] or 'Generico'
        timeline_data.append({
            'x': row['operario'],
            'y': [row['inicio_dt'].timestamp() * 1000, row['fin_dt'].timestamp() * 1000],
            'fillColor': colores.get(actividad, '#775DD0'),
            'meta': actividad # Para el tooltip
        })

    # ANOMALÍAS (Huecos > 20 min)
    anomalias = []
    df = df.sort_values(by=['operario', 'inicio_dt'])
    for operario, grupo in df.groupby('operario'):
        grupo['fin_anterior'] = grupo['fin_dt'].shift(1)
        grupo['tiempo_muerto'] = grupo['inicio_dt'] - grupo['fin_anterior']
        
        huecos = grupo[grupo['tiempo_muerto'] > timedelta(minutes=20)] # Umbral 20 min
        for _, row in huecos.iterrows():
            anomalias.append({
                'operario': operario,
                'hora_fin': row['fin_anterior'].strftime('%H:%M'),
                'hora_inicio': row['inicio_dt'].strftime('%H:%M'),
                'duracion': int(row['tiempo_muerto'].total_seconds() / 60)
            })

    return jsonify({
        'kpis': {
            'total': total_ordenes,
            'sla': round(avg_sla, 1) if not pd.isna(avg_sla) else 0,
            'efectividad': int(efectividad) if not pd.isna(efectividad) else 0
        },
        'timeline': timeline_data,
        'anomalies': anomalias
    })



#### CARTAS ####
# --- FUNCIÓN AUXILIAR ROBUSTA PARA IMÁGENES ---
def procesar_imagen_para_pdf(nombre_archivo_sin_extension):
    """
    Busca la imagen directamente en la carpeta 'static' de la app.
    Soporta .png, .jpg, .jpeg.
    """
    try:
        # CORRECCIÓN: Apuntamos directamente a 'static', no a 'static/img'
        base_folder = os.path.join(current_app.root_path, 'static')
        
        ruta_encontrada = None
        # Busca probando extensiones comunes
        for ext in ['.png', '.jpg', '.jpeg', '.PNG', '.JPG', '.JPEG']:
            posible_ruta = os.path.join(base_folder, f"{nombre_archivo_sin_extension}{ext}")
            if os.path.exists(posible_ruta):
                ruta_encontrada = posible_ruta
                break
        
        if not ruta_encontrada:
            print(f"ERROR: No se encontró '{nombre_archivo_sin_extension}' en {base_folder}")
            return None

        # Procesar con Pillow (Quitar transparencia y convertir a RGB)
        img = Image.open(ruta_encontrada)
        if img.mode in ('RGBA', 'LA') or (img.mode == 'P' and 'transparency' in img.info):
            alpha = img.convert('RGBA').split()[-1]
            bg = Image.new("RGB", img.size, (255, 255, 255))
            bg.paste(img, mask=alpha)
            img = bg
        else:
            img = img.convert('RGB')

        # Guardar en temporal
        temp = tempfile.NamedTemporaryFile(delete=False, suffix='.jpg')
        img.save(temp, format='JPEG', quality=95)
        temp.close()
        return temp.name

    except Exception as e:
        print(f"Error procesando imagen: {str(e)}")
        return None

def normalizar_cols(df):
    df.columns = df.columns.astype(str).str.strip().str.upper()
    return df

# --- RUTA PRINCIPAL ---
@app.route('/generar_cartas_pdf', methods=['POST'])
def generar_cartas_pdf():
    temps_to_clean = [] 

    try:
        # 1. VALIDACIÓN
        files = request.files.getlist('excelFiles')
        fecha_emision = request.form.get('fechaEmision')

        if not files or len(files) < 2 or not fecha_emision:
            return jsonify({'error': 'Faltan archivos o fecha'}), 400

        # 2. PROCESAR EXCEL
        df_madre = None
        df_sec = None

        for f in files:
            df_temp = pd.read_excel(f, engine='openpyxl', dtype=str, keep_default_na=False)
            df_temp = normalizar_cols(df_temp)
            cols = df_temp.columns.tolist()
            
            if 'SUM. ENTIDAD' in cols and 'SUMINISTRO' in cols:
                df_madre = df_temp
            elif 'CLICODFAX' in cols and 'CARGARD' in cols:
                df_sec = df_temp

        if df_madre is None or df_sec is None:
            return jsonify({'error': 'No se identificaron los archivos requeridos.'}), 400

        df_madre['SUMINISTRO'] = df_madre['SUMINISTRO'].str.strip()
        df_sec['CLICODFAX'] = df_sec['CLICODFAX'].str.strip()

        merged = pd.merge(df_madre, df_sec, left_on='SUMINISTRO', right_on='CLICODFAX', how='inner')
        
        # --- [AGREGAR ESTA LÍNEA] ---
        # 1. Convertimos las columnas a NÚMEROS en columnas temporales
        # 'errors=coerce' transforma en 0 cualquier texto que no sea número para que no falle
        merged['SORT_CARGA'] = pd.to_numeric(merged['CARGARD'], errors='coerce').fillna(0)
        merged['SORT_ORDEN'] = pd.to_numeric(merged['ORDENRD'], errors='coerce').fillna(0)

        # 2. Ordenamos usando esas columnas numéricas
        merged = merged.sort_values(by=['SORT_CARGA', 'SORT_ORDEN'], ascending=[True, True])# ----------------------------

        grupos = merged.groupby('SUM. ENTIDAD')

        if grupos.ngroups == 0:
            return jsonify({'error': 'No hay coincidencias.'}), 400

        # 3. PREPARAR IMÁGENES
        ruta_logo_tmp = procesar_imagen_para_pdf('logo')
        ruta_firma_tmp = procesar_imagen_para_pdf('firma_distribucion')
        
        if ruta_logo_tmp: temps_to_clean.append(ruta_logo_tmp)
        if ruta_firma_tmp: temps_to_clean.append(ruta_firma_tmp)

        # 4. CONFIGURAR PDF
        pdf = FPDF(orientation='P', unit='mm', format='A4')
        pdf.set_auto_page_break(auto=True, margin=15)
        
        fecha_dt = datetime.strptime(fecha_emision, '%Y-%m-%d')
        dias = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
        meses = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
        fecha_texto = f"Trujillo, {dias[fecha_dt.weekday()]}, {fecha_dt.day} de {meses[fecha_dt.month-1]} de {fecha_dt.year}"

        for nombre_grupo, datos in grupos:
            pdf.add_page()
            cabecera = datos.iloc[0]
            
            # --- LOGO (SE MANTIENE ARRIBA: y=10) ---
            if ruta_logo_tmp:
                pdf.image(ruta_logo_tmp, x=10, y=10, w=20)

            # --- CÓDIGO DE BARRAS (BAJADO UN POCO: y=15) ---
            barcode_val = str(nombre_grupo)
            rv = io.BytesIO()
            Code128 = barcode.get_barcode_class('code128')
            Code128(barcode_val, writer=ImageWriter()).write(rv, options={"write_text": False}) 
            
            with tempfile.NamedTemporaryFile(delete=False, suffix='.png') as tmp_bar:
                tmp_bar.write(rv.getvalue())
                path_bar = tmp_bar.name
                temps_to_clean.append(path_bar)

            ancho_pag = 210
            ancho_bar = 50
            x_bar = (ancho_pag - ancho_bar) / 2
            
            # Ajuste de posición Y para bajarlo un poco (antes y=10)
            pdf.image(path_bar, x=x_bar, y=25, w=ancho_bar, h=10)
            
            # --- TEXTO DEBAJO BARCODE (BAJADO: y=27) ---
            pdf.set_y(37) # Antes 21
            pdf.set_font("Arial", 'B', size=8) 
            pdf.cell(0, 4, txt=barcode_val, ln=True, align='C')

            # --- CARTA N° Y FECHA (BAJADO: y=45) ---
            pdf.set_y(55) # Antes 35, bajamos 10mm más para separar del encabezado
            # CARTA EN NEGRITA
            pdf.set_font("Arial", 'B', size=10)
            pdf.cell(0, 4, txt=f"CARTA N° DRC {cabecera.get('ID.ENT.', 'S/N')} - {fecha_dt.year}", ln=True)
            
            # FECHA NORMAL
            pdf.set_font("Arial", size=9)
            pdf.ln(1)
            pdf.cell(0, 4, txt=fecha_texto, ln=True)
            pdf.ln(5)

            # --- DATOS DEL DESTINATARIO (Minimalista Size 9) ---
            
            def escribir_campo(etiqueta, valor):
                # Etiqueta en Negrita
                pdf.set_font("Arial", 'B', size=9)
                ancho_etiqueta = pdf.get_string_width(etiqueta) + 2
                pdf.cell(ancho_etiqueta, 4, txt=etiqueta, ln=0) 
                
                # Valor en Normal
                pdf.set_font("Arial", size=9)
                pdf.cell(0, 4, txt=str(valor), ln=1)

            escribir_campo("Señores:", cabecera.get('NOMBRE ENTIDAD', ''))
            escribir_campo("Asunto:", "Entrega de Recibos")
            escribir_campo("Dirección:", cabecera.get('DIRECCION ENTIDAD', ''))
            
            pdf.ln(5)
            pdf.multi_cell(0, 4, txt="De nuestra mayor consideración, hacemos entrega de los recibos de agua potable, perteneciente a SEDALIB S.A.")

            # ... (Línea ~139) ...
            pdf.ln(6)
            pdf.set_font("Arial", 'B', size=10) # Título un poco más grande
            pdf.cell(0, 4, txt="RELACIÓN DE RECIBOS", ln=True, align='C')
            pdf.ln(2)

            # --- CABECERA DE LA TABLA ---
            # Cambio 1: Letra tamaño 9 en negrita
            pdf.set_font("Arial", 'B', size=9) 
            pdf.set_fill_color(173, 216, 230)
            
            # Cambio 2: Columnas más anchas para que el texto respire
            # Antes sumaban 117mm, ahora suman 140mm (entra perfecto en A4)
            w_cols = [15, 45, 40, 40] 
            
            x_start = (ancho_pag - sum(w_cols)) / 2
            
            pdf.set_x(x_start)
            headers = ['N°', 'SUMINISTRO', 'CARGA', 'ORDEN']
            for i, h in enumerate(headers):
                pdf.cell(w_cols[i], 6, h, border=1, fill=True, align='C') # Altura 6 en cabecera
            pdf.ln()

            # --- CONTENIDO DE LA TABLA ---
            # Cambio 3: Letra tamaño 9 normal
            pdf.set_font("Arial", size=9)
            
            for _, row in datos.iterrows():
                pdf.set_x(x_start)
                
                # Cambio 4: Altura de fila a 6mm (antes era 4)
                # Esto es necesario porque la letra es más grande
                altura_fila = 6 
                
                pdf.cell(w_cols[0], altura_fila, str(row.get('ITEM', '')), border=1, align='C')
                pdf.cell(w_cols[1], altura_fila, str(row.get('SUMINISTRO', '')), border=1, align='C')
                pdf.cell(w_cols[2], altura_fila, str(row.get('CARGARD', '')), border=1, align='C')
                pdf.cell(w_cols[3], altura_fila, str(row.get('ORDENRD', '')), border=1, align='C')
                pdf.ln()

            # --- DESPEDIDA ---
            pdf.ln(6)
            pdf.set_font("Arial", size=9)
            pdf.cell(0, 4, txt="Sin otro particular, reciba usted las muestras de mi mayor estima personal.", ln=True)
            pdf.cell(0, 4, txt="Atentamente,", ln=True)

            # Verificar salto de página para firma
            if pdf.get_y() > 250: pdf.add_page()
            
            y_firma = pdf.get_y() + 20
            
            # --- FIRMA (Compacta) ---
            if ruta_firma_tmp:
                ancho_firma = 25
                x_firma = (ancho_pag - ancho_firma) / 2
                pdf.image(ruta_firma_tmp, x=x_firma, y=y_firma-20, w=ancho_firma)

            x_linea_start = (ancho_pag - 70) / 2 
            x_linea_end = x_linea_start + 70
            pdf.line(x_linea_start, y_firma, x_linea_end, y_firma)
            
            pdf.set_y(y_firma + 2)
            pdf.set_font("Arial", 'B', size=8)
            pdf.cell(0, 3, txt="PALACIOS RISCO JOSÉ MIGUEL", ln=True, align='C')
            pdf.set_font("Arial", size=6)
            pdf.cell(0, 3, txt="SUPERVISOR DE IMPRESIÓN Y DISTRIBUCIÓN DE RECIBOS Y COMUNICACIONES", ln=True, align='C')
            pdf.cell(0, 3, txt="CONSORCIO ECMAN - RADIAN", ln=True, align='C')

        out = pdf.output(dest='S')
        buffer = io.BytesIO(bytes(out))
        
        return send_file(buffer, mimetype='application/pdf', as_attachment=False, download_name=f'cartas_{fecha_emision}.pdf')

    except Exception as e:
        print(f"ERROR: {str(e)}")
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500
    
    finally:
        for tmp in temps_to_clean:
            if os.path.exists(tmp):
                try: os.unlink(tmp)
                except: pass


#### GENERAR ASIGNACIÓN ####
@app.route('/procesar_asignacion', methods=['POST'])
def procesar_asignacion():
    try:
        file = request.files['archivo']
        f_cal_input = request.form.get('fecha_calendario', '')
        f_exe_input = request.form.get('fecha_ejecucion', '')
        # 1. CAPTURAR EL NUEVO PARÁMETRO (Por defecto 'CONTINUOS' por seguridad)
        sub_actividad = request.form.get('sub_actividad', 'CONTINUOS') 
        mapping = json.loads(request.form.get('mapping', '{}'))

        # LEER EXCEL (dtype=str para no perder ceros en clicodfax o cargard)
        df = pd.read_excel(file, dtype=str)
        
        # Normalizar cabeceras a minúsculas inmediatamente
        df.columns = df.columns.str.lower().str.strip()

        # --- 2. LÓGICA CONDICIONAL SEGÚN SUB-ACTIVIDAD ---
        if sub_actividad == 'CONTINUOS':
            # LÓGICA DE RE-PARTICIÓN (528 REGISTROS)
            if 'fciclo' in df.columns and 'cargard' in df.columns:
                # Asegurar que cargard sea numérico para poder sumar
                df['cargard'] = pd.to_numeric(df['cargard'], errors='coerce').fillna(0).astype(int)
                
                nuevo_limite = 528
                df_reestructurado = pd.DataFrame()
                ciclos = df['fciclo'].unique()

                for ciclo in ciclos:
                    df_ciclo = df[df['fciclo'] == ciclo].copy().reset_index(drop=True)
                    
                    if not df_ciclo.empty:
                        # Tomamos la carga inicial del ciclo para mantener la correlación
                        carga_inicial = df_ciclo['cargard'].iloc[0]
                        # Aplicamos la nueva distribución
                        df_ciclo['cargard'] = df_ciclo.index.map(lambda x: carga_inicial + (x // nuevo_limite))
                    
                    df_reestructurado = pd.concat([df_reestructurado, df_ciclo], ignore_index=True)
                
                df = df_reestructurado

        # Si es 'DISPERSOS', el código ignora el bloque if anterior y el DataFrame 
        # mantiene sus cargas originales intactas.

        # --- 3. PROCESAR FECHAS Y ASIGNACIÓN ---
        def formatear_fecha(fecha_str):
            try:
                if not fecha_str: return ""
                return datetime.strptime(fecha_str, '%Y-%m-%d').strftime('%d/%m/%Y')
            except: return fecha_str

        df['fecha_cal'] = formatear_fecha(f_cal_input)
        df['fecha_Ejecucion'] = formatear_fecha(f_exe_input)

        df['cargard'] = df['cargard'].astype(str).str.replace(r'\.0$', '', regex=True)
        df['operario'] = df['cargard'].map(mapping).fillna("")

        # --- 4. ORDENAR COLUMNAS Y EXPORTAR ---
        nuevas_cols = ['fecha_cal', 'fecha_Ejecucion', 'operario']
        cols_base = [c for c in df.columns if c not in nuevas_cols]
        df = df[cols_base + nuevas_cols]

        # Generar archivos en memoria
        output_excel = io.BytesIO()
        with pd.ExcelWriter(output_excel, engine='openpyxl') as writer:
            df.to_excel(writer, index=False)
        
        output_csv = io.BytesIO()
        # utf-8-sig ayuda a que Excel reconozca tildes en el CSV automáticamente
        df.to_csv(output_csv, index=False, sep=';', encoding='utf-8-sig') 

        # --- 5. ZIPPEAR ---
        mem_zip = io.BytesIO()
        with zipfile.ZipFile(mem_zip, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("asignacion_procesada.xlsx", output_excel.getvalue())
            zf.writestr("asignacion_procesada.csv", output_csv.getvalue())
        
        mem_zip.seek(0)
        return send_file(mem_zip, mimetype='application/zip', as_attachment=True, download_name='Asignacion_Cargas.zip')

    except Exception as e:
        return {"error": str(e)}, 500


# ==========================================
# FUNCIONES AUXILIARES PARA LIMPIAR DATOS
# ==========================================
def to_date(f): 
    return datetime.strptime(f, '%Y-%m-%d').date() if f and str(f).strip() != "" else None

def to_num(n): 
    return float(n) if n and str(n).strip() != "" else 0.0

def to_time(t): 
    # Asegurarnos de que solo tome la parte de la hora (HH:MM) si viene con segundos o en otro formato
    if t and str(t).strip() != "":
        try:
            return datetime.strptime(t[:5], '%H:%M').time()
        except ValueError:
            return None
    return None


@app.route('/descargar_transformado', methods=['POST'])
def descargar_transformado():
    try:
        # 1. Obtener los datos enviados desde el frontend (FormData)
        datos_json = request.form.get('datos_limpios')
        nombre_base = request.form.get('nombre_base', 'Datos_Transformados')

        if not datos_json:
            return {"error": "No se recibieron datos"}, 400

        # Convertir el texto JSON a una lista de diccionarios en Python
        datos = json.loads(datos_json)

        # 2. Convertir directamente a DataFrame de Pandas
        df = pd.DataFrame(datos)

        # Garantizar el orden exacto de las columnas que solicitaste
        columnas_esperadas = [
            'ITEM', 'SUMINISTRO', 'NOMBRE', 'LOCALIDAD', 'URBANIZACION',
            'CALLE', 'NUMERO', 'CICLO', 'MEDIDOR', 'N° DOCUMENTO',
            'FECHA EMISION', 'FECHA ENVIO', 'CARGA_RD', 'ORDEN_RD', 'TIPO_ORDEN'
        ]
        
        # Filtramos y ordenamos el DataFrame
        # (Si por algún motivo llega una columna extra se descarta, y si falta se crea vacía)
        for col in columnas_esperadas:
            if col not in df.columns:
                df[col] = ""
                
        df = df[columnas_esperadas]

        # 3. Generar archivos en memoria (Excel y CSV)
        output_excel = io.BytesIO()
        with pd.ExcelWriter(output_excel, engine='openpyxl') as writer:
            df.to_excel(writer, index=False)
        
        output_csv = io.BytesIO()
        # utf-8-sig asegura que los acentos y las ñ (como en N° o URBANIZACIÓN) se vean bien en Excel
        df.to_csv(output_csv, index=False, sep=';', encoding='utf-8-sig') 

        # 4. Crear el archivo ZIP en memoria
        mem_zip = io.BytesIO()
        with zipfile.ZipFile(mem_zip, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
            # Insertamos ambos archivos generados con el nombre de la sub-actividad y fecha
            zf.writestr(f"{nombre_base}.xlsx", output_excel.getvalue())
            zf.writestr(f"{nombre_base}.csv", output_csv.getvalue())
        
        mem_zip.seek(0)

        # 5. Enviar el archivo ZIP descargable al cliente
        return send_file(
            mem_zip, 
            mimetype='application/zip', 
            as_attachment=True, 
            download_name=f'{nombre_base}.zip'
        )

    except Exception as e:
        return {"error": str(e)}, 500

###### GESTIÓN DE EMPLEADOS #####

def _campo_a_min(val):
    """Convierte time, timedelta o texto 'HH:MM[:SS]' a minutos desde 00:00 (0..1439)."""
    if val is None:
        return None
    if isinstance(val, timedelta):
        mins = int(val.total_seconds() // 60)
        return mins if 0 <= mins < 1440 else None
    if hasattr(val, 'hour') and hasattr(val, 'minute'):
        return int(val.hour) * 60 + int(val.minute)
    s = str(val).strip()
    if not s:
        return None
    m = re.match(r'^(\d{1,2}):(\d{2})', s)
    if m:
        hh, mm = int(m.group(1)), int(m.group(2))
        s_low = s.lower()
        if ('p' in s_low and 'm' in s_low) and hh < 12:
            hh += 12
        elif ('a' in s_low and 'm' in s_low) and hh == 12:
            hh = 0
        if 0 <= hh <= 23 and 0 <= mm <= 59:
            return hh * 60 + mm
    return None


def _min_a_hhmm(mins):
    if mins is None:
        return None
    mins = max(0, min(1439, int(mins)))
    return f"{mins // 60:02d}:{mins % 60:02d}"


def _fmt_hm_campo(mins):
    m = int(mins or 0)
    if m <= 0:
        return '0 h'
    h, r = divmod(m, 60)
    if h and r:
        return f"{h} h {r} min"
    return f"{h} h" if h else f"{r} min"


def _calcular_campo_lote(ids_empleados, desde_date, hasta_date, con_cargas=False):
    """
    Calcula actividad real en campo desde Gerencia (MatrizValidacion + Produccion + CargaDiaria),
    con la misma deduplicación de lecturas y fórmula de tiempo muerto (>30 min excluyendo
    almuerzo 12:30-14:30 hasta 105 min) usada en el módulo Gerencia -> Campo.
    Retorna: { id_empleado: { 'YYYY-MM-DD': {inicio, fin, minutos_trabajados,
               minutos_muertos, ordenes, meta, avance_pct, actividad} } }
    """
    resultado = {}
    if ids_empleados is not None and len(ids_empleados) == 0:
        return resultado
    try:
        # Estructura por (id_emp, fecha_iso): {'intervalos': [(ini, fin)], 'ordenes': int, 'acts': {act: cnt}}
        buckets = {}
        cobertura_matriz = set()

        # 1) MatrizValidacion (lecturas primero, idéntico a /api/generar_matriz)
        q_mat = db.session.query(
            MatrizValidacion.id_empleado,
            MatrizValidacion.fecha_lectura,
            MatrizValidacion.horalec,
        ).filter(
            MatrizValidacion.id_empleado.isnot(None),
            MatrizValidacion.fecha_lectura >= desde_date,
            MatrizValidacion.fecha_lectura <= hasta_date,
        )
        if ids_empleados is not None:
            q_mat = q_mat.filter(MatrizValidacion.id_empleado.in_(ids_empleados))

        for emp_id, fec, hlec in q_mat.all():
            if not emp_id or not fec:
                continue
            f_iso = fec.strftime('%Y-%m-%d') if hasattr(fec, 'strftime') else str(fec)[:10]
            clave = (int(emp_id), f_iso)
            cobertura_matriz.add(clave)
            b = buckets.setdefault(clave, {'intervalos': [], 'ordenes': 0, 'acts': {}})
            b['ordenes'] += 1
            b['acts']['LECTURA'] = b['acts'].get('LECTURA', 0) + 1
            m = _campo_a_min(hlec)
            if m is not None:
                b['intervalos'].append((m, m))

        # 2) Produccion (todas las actividades, omitiendo LECTURA* ya cubierta por MatrizValidacion)
        q_prod = db.session.query(
            Produccion.id_empleado,
            Produccion.fecha_fin,
            Produccion.hora_ini,
            Produccion.hora_fin,
            Produccion.actividad,
        ).filter(
            Produccion.id_empleado.isnot(None),
            Produccion.fecha_fin >= desde_date,
            Produccion.fecha_fin <= hasta_date,
        )
        if ids_empleados is not None:
            q_prod = q_prod.filter(Produccion.id_empleado.in_(ids_empleados))

        for emp_id, fec, h_ini, h_fin, act in q_prod.all():
            if not emp_id or not fec:
                continue
            f_iso = fec.strftime('%Y-%m-%d') if hasattr(fec, 'strftime') else str(fec)[:10]
            clave = (int(emp_id), f_iso)
            act_up = (act or '').strip().upper()
            if act_up.startswith('LECTURA') and clave in cobertura_matriz:
                continue
            b = buckets.setdefault(clave, {'intervalos': [], 'ordenes': 0, 'acts': {}})
            b['ordenes'] += 1
            act_lbl = act_up or 'CAMPO'
            b['acts'][act_lbl] = b['acts'].get(act_lbl, 0) + 1
            m_ini = _campo_a_min(h_ini)
            m_fin = _campo_a_min(h_fin)
            if m_ini is not None and m_fin is not None:
                if m_fin < m_ini:
                    m_fin = m_ini
                b['intervalos'].append((m_ini, m_fin))
            elif m_fin is not None:
                b['intervalos'].append((m_fin, m_fin))
            elif m_ini is not None:
                b['intervalos'].append((m_ini, m_ini))

        # 3) CargaDiaria (meta diaria asignada), solo si se solicita
        cargas_map = {}
        if con_cargas:
            q_cg = db.session.query(
                CargaDiaria.id_empleado,
                CargaDiaria.fecha,
                func.sum(CargaDiaria.cantidad).label('meta'),
            ).filter(
                CargaDiaria.id_empleado.isnot(None),
                CargaDiaria.fecha >= desde_date,
                CargaDiaria.fecha <= hasta_date,
            )
            if ids_empleados is not None:
                q_cg = q_cg.filter(CargaDiaria.id_empleado.in_(ids_empleados))
            for emp_id, fec, meta in q_cg.group_by(CargaDiaria.id_empleado, CargaDiaria.fecha).all():
                if emp_id and fec:
                    f_iso = fec.strftime('%Y-%m-%d') if hasattr(fec, 'strftime') else str(fec)[:10]
                    cargas_map[(int(emp_id), f_iso)] = int(meta or 0)

        # 4) Calcular tramo (1ra - última orden), horas trabajadas y tiempo muerto
        for (emp_id, f_iso), b in buckets.items():
            ivs = b['intervalos']
            inicio_min = None
            fin_min = None
            mins_trab = 0
            mins_muerto = 0
            if ivs:
                ivs.sort(key=lambda x: (x[0], x[1]))
                inicio_min = ivs[0][0]
                fin_min = max(x[1] for x in ivs)
                if fin_min > inicio_min:
                    mins_trab = fin_min - inicio_min
                prev_fin = ivs[0][1]
                for curr_ini, curr_fin in ivs[1:]:
                    gap = curr_ini - prev_fin
                    if gap > 30:
                        es_almuerzo = (750 <= prev_fin <= 870) and (gap <= 105)
                        if not es_almuerzo:
                            mins_muerto += gap
                    if curr_fin > prev_fin:
                        prev_fin = curr_fin

            meta = cargas_map.get((emp_id, f_iso), 0)
            ordenes = b['ordenes']
            avance_pct = round((ordenes * 100.0) / meta) if meta > 0 else None
            act_dom = max(b['acts'].items(), key=lambda x: x[1])[0] if b['acts'] else 'CAMPO'

            resultado.setdefault(emp_id, {})[f_iso] = {
                'inicio': _min_a_hhmm(inicio_min),
                'fin': _min_a_hhmm(fin_min),
                'minutos_trabajados': int(mins_trab),
                'minutos_muertos': int(mins_muerto),
                'ordenes': int(ordenes),
                'meta': int(meta),
                'avance_pct': avance_pct,
                'actividad': act_dom,
            }
    except Exception as e:
        app.logger.warning(f"[CAMPO LOTE] No se pudo calcular actividad de campo: {e}")
    return resultado


_CACHE_CAMPO_EMPLEADOS = {'ts': 0.0, 'dias': 30, 'data': {}}


def _resumen_campo_empleados(ids_empleados, dias=30, forzar=False):
    """Resumen de últimos N días de actividad en campo por empleado para Gestión de Empleados (con caché TTL 5 min)."""
    if not ids_empleados:
        return {}
    ahora_ts = time.time()
    if (not forzar
            and _CACHE_CAMPO_EMPLEADOS['dias'] == dias
            and (ahora_ts - _CACHE_CAMPO_EMPLEADOS['ts']) < 300
            and _CACHE_CAMPO_EMPLEADOS['data']):
        cache_data = _CACHE_CAMPO_EMPLEADOS['data']
        return {eid: cache_data[eid] for eid in ids_empleados if eid in cache_data}

    hoy = date.today()
    desde = hoy - timedelta(days=max(dias - 1, 0))
    lote = _calcular_campo_lote(None, desde, hoy, con_cargas=False)
    out = {}
    for emp_id, dias_map in lote.items():
        if not dias_map:
            continue
        fechas_ord = sorted(dias_map.keys())
        ult_f = fechas_ord[-1]
        ult = dias_map[ult_f]
        tot_trab = sum(d['minutos_trabajados'] for d in dias_map.values())
        tot_muerto = sum(d['minutos_muertos'] for d in dias_map.values())
        tot_ord = sum(d['ordenes'] for d in dias_map.values())
        try:
            ult_lbl = datetime.strptime(ult_f, '%Y-%m-%d').strftime('%d/%m/%Y')
        except Exception:
            ult_lbl = ult_f
        tramo = (f"{ult['inicio']}–{ult['fin']}" if (ult.get('inicio') and ult.get('fin') and ult['inicio'] != ult['fin'])
                 else (ult.get('inicio') or ''))
        out[emp_id] = {
            'dias_activos': len(dias_map),
            'ordenes': tot_ord,
            'minutos_trabajados': tot_trab,
            'trabajado_texto': _fmt_hm_campo(tot_trab),
            'minutos_muertos': tot_muerto,
            'muerto_texto': _fmt_hm_campo(tot_muerto),
            'ultimo_dia': ult_lbl,
            'ultimo_tramo': tramo,
        }
    _CACHE_CAMPO_EMPLEADOS['ts'] = ahora_ts
    _CACHE_CAMPO_EMPLEADOS['dias'] = dias
    _CACHE_CAMPO_EMPLEADOS['data'] = out
    ids_set = set(ids_empleados)
    return {eid: v for eid, v in out.items() if eid in ids_set}


def _fechas_campo_activas(desde_date, hasta_date):
    """Fechas 'YYYY-MM-DD' que tienen al menos 1 orden cargada en Gerencia (evita falsos positivos si aún no se sube CSV)."""
    fechas = set()
    try:
        for (f,) in (db.session.query(MatrizValidacion.fecha_lectura).distinct()
                     .filter(MatrizValidacion.fecha_lectura >= desde_date,
                             MatrizValidacion.fecha_lectura <= hasta_date).all()):
            if f:
                fechas.add(f.strftime('%Y-%m-%d') if hasattr(f, 'strftime') else str(f)[:10])
        for (f,) in (db.session.query(Produccion.fecha_fin).distinct()
                     .filter(Produccion.fecha_fin >= desde_date,
                             Produccion.fecha_fin <= hasta_date).all()):
            if f:
                fechas.add(f.strftime('%Y-%m-%d') if hasattr(f, 'strftime') else str(f)[:10])
    except Exception as e:
        app.logger.warning(f"[FECHAS CAMPO] Error consultando fechas activas: {e}")
    return fechas


def _totales_campo_periodo(desde_date, hasta_date, id_empleado=None):
    """Totales agregados de actividad en campo para Dashboard Gerencial y PDF ejecutivo."""
    ids_filtro = [int(id_empleado)] if id_empleado else None
    lote = _calcular_campo_lote(ids_filtro, desde_date, hasta_date, con_cargas=False)
    dias_op = 0
    ordenes = 0
    mins_trab = 0
    mins_muerto = 0
    for _, dias_map in lote.items():
        dias_op += len(dias_map)
        for d in dias_map.values():
            ordenes += d['ordenes']
            mins_trab += d['minutos_trabajados']
            mins_muerto += d['minutos_muertos']
    return {
        'operarios_activos': len(lote),
        'dias_operario': dias_op,
        'ordenes': ordenes,
        'minutos_trabajados': mins_trab,
        'trabajado_texto': _fmt_hm_campo(mins_trab),
        'minutos_muertos': mins_muerto,
        'muerto_texto': _fmt_hm_campo(mins_muerto),
    }


@app.route('/api/empleados/listar', methods=['GET'])
def listar_empleados():
    empleados = Empleado.query.order_by(Empleado.expr_nombre_completo().asc()).all()
    if request.args.get('basico') == '1':
        return jsonify([{
            'id': emp.id_empleado,
            'dni': emp.dni,
            'apellidos_nombres': emp.nombre_completo,
            'area': emp.area,
            'cargo': emp.cargo,
            'estado': emp.estado,
        } for emp in empleados])

    ids = [e.id_empleado for e in empleados]
    sin_campo = request.args.get('sin_campo') == '1'

    # Cargar remuneraciones, perfil pensionario, datos bancarios, foto carnet, usuarios, cargas y resumen de Control de Asistencia en lote
    from .models import CargaFamiliar, EmpleadoPlanillaPerfil
    if not getattr(EmpleadoPlanillaPerfil, '_tabla_creada_ok', False):
        try:
            _aseg_pl = app.extensions.get('planilla_asegurar_tablas')
            if callable(_aseg_pl):
                _aseg_pl()
            else:
                EmpleadoPlanillaPerfil.__table__.create(db.engine, checkfirst=True)
                EmpleadoPlanillaPerfil._tabla_creada_ok = True
        except Exception:
            pass
    rems_map = {}
    perfiles_plan_map = {}
    bancos_map = {}
    fotos_map = {}
    usuarios_map = {}
    cargas_map = {}
    if ids:
        for r in Remuneracion.query.filter(Remuneracion.empleado_id.in_(ids)).all():
            rems_map.setdefault(r.empleado_id, r)
        try:
            for pp in EmpleadoPlanillaPerfil.query.filter(EmpleadoPlanillaPerfil.empleado_id.in_(ids)).all():
                perfiles_plan_map[pp.empleado_id] = pp
        except Exception:
            db.session.rollback()
        for b in DatosBancarios.query.filter(DatosBancarios.empleado_id.in_(ids)).all():
            bancos_map.setdefault(b.empleado_id, b)
        for d in (DocumentoEmpleado.query
                  .filter(DocumentoEmpleado.empleado_id.in_(ids),
                          DocumentoEmpleado.tipo_documento_id == 4)
                  .order_by(DocumentoEmpleado.fecha_subida.desc()).all()):
            if d.empleado_id not in fotos_map and d.ruta_archivo:
                fotos_map[d.empleado_id] = "/" + d.ruta_archivo.replace("\\", "/").lstrip("/")
        for u in Usuario.query.filter(Usuario.id_empleado.in_(ids)).all():
            usuarios_map.setdefault(u.id_empleado, u)
        for cf in CargaFamiliar.query.filter(CargaFamiliar.empleado_id.in_(ids)).all():
            cargas_map.setdefault(cf.empleado_id, []).append({
                'nombres': cf.nombres or '',
                'parentesco': cf.parentesco or '',
                'fecha_nacimiento': cf.fecha_nacimiento.strftime('%d/%m/%Y') if cf.fecha_nacimiento else '-',
                'dni': cf.dni or '-',
            })

    asist_map = {}
    if ASISTENCIA and ids:
        asist_map = ASISTENCIA["resumen_asistencia_empleados"](ids, dias=30)

    campo_map = {} if sin_campo else (_resumen_campo_empleados(ids, dias=30) if ids else {})

    def format_time(t):
        if not t:
            return '-'
        if isinstance(t, str):
            s = t.strip()
            return s[:5] if len(s) >= 5 else (s or '-')
        if hasattr(t, 'seconds'):
            total_seconds = int(t.total_seconds())
            horas = total_seconds // 3600
            minutos = (total_seconds % 3600) // 60
            return f"{horas:02d}:{minutos:02d}"
        return t.strftime('%H:%M')

    hoy_edad = date.today()
    def _calc_edad(fn):
        if not fn:
            return None
        return hoy_edad.year - fn.year - ((hoy_edad.month, hoy_edad.day) < (fn.month, fn.day))

    lista_datos = []
    for emp in empleados:
        nombre_full = emp.nombre_completo
        rem = rems_map.get(emp.id_empleado)
        pplan = perfiles_plan_map.get(emp.id_empleado)
        ban = bancos_map.get(emp.id_empleado)
        usu = usuarios_map.get(emp.id_empleado)
        asist = asist_map.get(emp.id_empleado)

        lista_datos.append({
            'id': emp.id_empleado,
            'dni': emp.dni,
            'cod_ope': emp.cod_ope or '-',
            'apellidos_nombres': nombre_full,
            'area': emp.area,
            'cargo': emp.cargo,
            'estado': emp.estado,
            'sexo': emp.sexo or '-',
            'estado_civil': emp.estado_civil or '-',
            'direccion': emp.direccion or '-',
            'tipo_contrato': emp.tipo_contrato or '-',
            'jornada': emp.jornada_laboral or '-',
            'regimen': emp.regimen_laboral or '-',
            'fecha_ingreso': emp.fecha_ingreso.strftime('%d/%m/%Y') if emp.fecha_ingreso else '-',
            'fecha_cese': emp.fecha_cese.strftime('%d/%m/%Y') if emp.fecha_cese else '-',
            'fecha_nacimiento': emp.fecha_nacimiento.strftime('%d/%m/%Y') if emp.fecha_nacimiento else '-',
            'edad': _calc_edad(emp.fecha_nacimiento),
            'hora_ingreso': format_time(emp.hora_ingreso),
            'hora_salida': format_time(emp.hora_salida),
            'ref_inicio': format_time(emp.refrigerio_inicio),
            'ref_fin': format_time(emp.refrigerio_fin),
            'telefono': emp.telefono or '-',
            'correo': emp.correo or '-',
            'usuario_sistema': usu.user if usu else None,
            'usuario_rol': usu.rol if usu else None,
            'sueldo_basico': f"{float(rem.sueldo_basico):.2f}" if (rem and rem.sueldo_basico is not None) else '-',
            'moneda': rem.moneda if (rem and rem.moneda) else 'PEN',
            'asig_fam': f"{float(rem.asignacion_familiar):.2f}" if (rem and rem.asignacion_familiar is not None) else '0.00',
            'bono': f"{float(rem.bonificacion):.2f}" if (rem and rem.bonificacion is not None) else '0.00',
            'regimen_pension': pplan.regimen_pension if pplan else 'ONP',
            'tipo_comision': pplan.tipo_comision if pplan else 'MIXTA',
            'cuspp': (pplan.cuspp or '') if pplan else '',
            'exonerado_seguro_afp': bool(pplan.exonerado_seguro_afp) if pplan else False,
            'tiene_asignacion_familiar': bool(pplan.tiene_asignacion_familiar) if pplan else (bool(rem and float(rem.asignacion_familiar or 0) > 0)),
            'aplica_renta_5ta': bool(pplan.aplica_renta_5ta) if pplan else True,
            'banco': ban.banco if (ban and ban.banco) else '-',
            'tipo_cuenta': ban.tipo_cuenta if (ban and ban.tipo_cuenta) else '-',
            'numero_cuenta': ban.numero_cuenta if (ban and ban.numero_cuenta) else '-',
            'cci': ban.cci if (ban and ban.cci) else '-',
            'cargas': cargas_map.get(emp.id_empleado, []),
            'foto_url': fotos_map.get(emp.id_empleado),
            'asistencia': asist,
            'campo': campo_map.get(emp.id_empleado),
        })

    return jsonify(lista_datos)


@app.route('/api/empleados/resumen_campo', methods=['GET'])
def resumen_campo_empleados_api():
    """Carga asíncrona (en segundo plano, con caché TTL 5 min) de actividad de campo para Gestión de Empleados."""
    ids = [r[0] for r in db.session.query(Empleado.id_empleado).all()]
    forzar = request.args.get('forzar') == '1'
    datos = _resumen_campo_empleados(ids, dias=30, forzar=forzar)
    return jsonify({str(k): v for k, v in datos.items()})

# Configuración de carpeta de subida (colócalo arriba en tu archivo)
UPLOAD_FOLDER = 'uploads/documentos_empleados'
if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)

@app.route('/api/empleados/registrar_todo', methods=['POST'])
def registrar_empleado_completo():
    try:
        # --- CRUCIAL: Cambiamos get_json() por request.form ---
        # request.form recibe los textos y request.files recibe los archivos
        datos = request.form 

        # --- 1. VALIDACIÓN DE OBLIGATORIOS ---
        nombres_f = datos.get('nombres', '').strip()
        apellidos_f = datos.get('apellidos', '').strip()
        dni = datos.get('dni')
        cargo = datos.get('cargo')
        area = datos.get('area')
        fecha_ingreso = datos.get('fecha_ingreso')
        fecha_cese=datos.get('fecha_cese')

        if not nombres_f or not dni or not cargo or not area or not fecha_ingreso:
            return jsonify({'error': 'Faltan campos obligatorios (Nombres, DNI, Cargo, Área o Ingreso)'}), 400

        # --- 2. FUNCIONES DE LIMPIEZA ---
        def to_date(f): return datetime.strptime(f, '%Y-%m-%d').date() if f else None
        def to_num(n): return float(n) if n and str(n).strip() != "" else 0.0
        def to_time(t): return datetime.strptime(t, '%H:%M').time() if t and str(t).strip() != "" else None

        # --- 3. CREAR INSTANCIA DE EMPLEADO ---
        nuevo_empleado = Empleado(
            nombres=nombres_f,
            apellidos=apellidos_f or None,
            dni=dni,
            cargo=cargo,
            area=area,
            fecha_ingreso=to_date(fecha_ingreso),
            fecha_cese=to_date(fecha_cese),
            fecha_nacimiento=to_date(datos.get('fecha_nacimiento')),
            sexo=datos.get('sexo'),
            estado_civil=datos.get('estado_civil'),
            direccion=datos.get('direccion'),
            telefono=datos.get('telefono'),
            correo=datos.get('correo'),
            tipo_contrato=datos.get('tipo_contrato'),
            jornada_laboral=datos.get('jornada_laboral'),
            # Usando el formato TIME que definimos antes
            hora_ingreso=to_time(datos.get('hora_ingreso')),
            hora_salida=to_time(datos.get('hora_salida')),
            refrigerio_inicio=to_time(datos.get('refrigerio_inicio')),
            refrigerio_fin=to_time(datos.get('refrigerio_fin')),
            regimen_laboral=datos.get('regimen_laboral'),
            estado='ACTIVO'
        )

        db.session.add(nuevo_empleado)
        db.session.flush() 

        # ==========================================
        # 📎 NUEVA SECCIÓN: GUARDADO DE DOCUMENTO
        # ==========================================
        archivo = request.files.get('archivo') # Viene del input type="file"
        tipo_doc_id = datos.get('tipo_documento') # Viene del select

        if archivo and archivo.filename != '' and tipo_doc_id:
            nombre_original = secure_filename(archivo.filename)
            # Creamos un nombre único: emp_ID_FECHA_NOMBRE.ext
            nombre_final = f"emp_{nuevo_empleado.id_empleado}_{datetime.now().strftime('%Y%m%d%H%M%S')}_{nombre_original}"
            
            ruta_relativa = os.path.join(UPLOAD_FOLDER, nombre_final)
            archivo.save(ruta_relativa)
            
            # Guardamos en la tabla de documentos del empleado
            nuevo_doc = DocumentoEmpleado(
                empleado_id=nuevo_empleado.id_empleado,
                tipo_documento_id=int(tipo_doc_id),
                ruta_archivo=ruta_relativa
            )
            db.session.add(nuevo_doc)
        # ==========================================

        # --- 4. TABLA REMUNERACIONES ---
        if datos.get('sueldo_basico') or datos.get('asignacion_familiar') or datos.get('bonificacion'):
            nueva_rem = Remuneracion(
                empleado_id=nuevo_empleado.id_empleado,
                sueldo_basico=to_num(datos.get('sueldo_basico')),
                asignacion_familiar=to_num(datos.get('asignacion_familiar')),
                bonificacion=to_num(datos.get('bonificacion')),
                comisiones=to_num(datos.get('comisiones')),
                horas_extras=to_num(datos.get('horas_extras')),
                moneda=datos.get('moneda', 'PEN')
            )
            db.session.add(nueva_rem)

        # --- 4B. PERFIL PENSIONARIO / PLANILLA ---
        try:
            from .models import EmpleadoPlanillaPerfil
            if not getattr(EmpleadoPlanillaPerfil, '_tabla_creada_ok', False):
                EmpleadoPlanillaPerfil.__table__.create(db.engine, checkfirst=True)
                EmpleadoPlanillaPerfil._tabla_creada_ok = True
            reg_pen = (datos.get('regimen_pension') or 'ONP').strip().upper()
            tip_com = (datos.get('tipo_comision') or 'MIXTA').strip().upper()
            asig_val = to_num(datos.get('asignacion_familiar'))
            tiene_af = str(datos.get('tiene_asignacion_familiar') or '').lower() in ('1', 'true', 'si', 'on') or asig_val > 0
            perfil_p = EmpleadoPlanillaPerfil(
                empleado_id=nuevo_empleado.id_empleado,
                regimen_pension=reg_pen or 'ONP',
                tipo_comision=tip_com if tip_com in ('MIXTA', 'FLUJO') else 'MIXTA',
                cuspp=(datos.get('cuspp') or '').strip().upper() or None,
                exonerado_seguro_afp=str(datos.get('exonerado_seguro_afp') or '').lower() in ('1', 'true', 'si', 'on'),
                tiene_asignacion_familiar=tiene_af,
                aplica_renta_5ta=str(datos.get('aplica_renta_5ta', '1')).lower() not in ('0', 'false', 'no'),
                eps_mensual=to_num(datos.get('eps_mensual')),
                retencion_judicial_pct=to_num(datos.get('retencion_judicial_pct')),
                retencion_judicial_fija=to_num(datos.get('retencion_judicial_fija')),
            )
            db.session.add(perfil_p)
        except Exception:
            pass

        # --- 5. TABLA DATOS BANCARIOS ---
        if datos.get('numero_cuenta') or datos.get('banco'):
            nuevo_banco = DatosBancarios(
                empleado_id=nuevo_empleado.id_empleado,
                banco=datos.get('banco'),
                tipo_cuenta=datos.get('tipo_cuenta'),
                numero_cuenta=datos.get('numero_cuenta'),
                cci=datos.get('cci')
            )
            db.session.add(nuevo_banco)

        # --- 6. TABLA BENEFICIOS SOCIALES ---
        if datos.get('cts') or datos.get('gratificacion'):
            nuevo_ben = BeneficioSocial(
                empleado_id=nuevo_empleado.id_empleado,
                cts=to_num(datos.get('cts')),
                gratificacion=to_num(datos.get('gratificacion')),
                vacaciones_truncas=to_num(datos.get('vacaciones_truncas')),
                liquidacion=to_num(datos.get('liquidacion'))
            )
            db.session.add(nuevo_ben)

        # --- 7. FINALIZAR TRANSACCIÓN ---
        db.session.commit()

        return jsonify({
            'mensaje': 'Registro integral con documento completado',
            'id_empleado': nuevo_empleado.id_empleado
        }), 201

    except Exception as e:
        db.session.rollback()
        print(f"ERROR: {str(e)}")
        return jsonify({'error': 'Error al procesar el registro', 'detalle': str(e)}), 500
    

# ==============================================================
# 2. RUTA: OBTENER DATOS PARA EL MODAL (GET)
# ==============================================================
@app.route('/api/empleados/<int:id_empleado>', methods=['GET'])
def obtener_empleado(id_empleado):
    try:
        from .models import CargaFamiliar, EmpleadoPlanillaPerfil
        if not getattr(EmpleadoPlanillaPerfil, '_tabla_creada_ok', False):
            try:
                EmpleadoPlanillaPerfil.__table__.create(db.engine, checkfirst=True)
                EmpleadoPlanillaPerfil._tabla_creada_ok = True
            except Exception:
                pass
        empleado = Empleado.query.get_or_404(id_empleado)
        rem = Remuneracion.query.filter_by(empleado_id=id_empleado).first()
        pplan = EmpleadoPlanillaPerfil.query.filter_by(empleado_id=id_empleado).first()
        ban = DatosBancarios.query.filter_by(empleado_id=id_empleado).first()
        usu = Usuario.query.filter_by(id_empleado=id_empleado).first()
        cargas_db = CargaFamiliar.query.filter_by(empleado_id=id_empleado).all()

        def _fmt_hhmm(v):
            if not v:
                return ''
            if isinstance(v, str):
                s = v.strip()
                return s[:5] if len(s) >= 5 else s
            if hasattr(v, 'seconds'):
                tot = int(v.total_seconds())
                return f"{tot // 3600:02d}:{(tot % 3600) // 60:02d}"
            return v.strftime('%H:%M')
        
        # 1. Traemos TODOS los documentos del empleado (No solo el primero)
        documentos_db = DocumentoEmpleado.query.filter_by(empleado_id=id_empleado).order_by(DocumentoEmpleado.fecha_subida.desc()).all()
        
        # 2. Diccionario para mapear el ID del tipo con su nombre real
        nombres_tipos = {1: 'DNI Escaneado', 2: 'Currículum Vitae (CV)', 3: 'Contrato Firmado', 4: 'Foto Carnet'}
        
        # 3. Armamos la lista de documentos para el JavaScript
        lista_docs = []
        for d in documentos_db:
            lista_docs.append({
                # OJO: Cambia 'd.id' por el nombre real de tu llave primaria en la tabla DocumentoEmpleado si es diferente (ej. d.id_documento)
                'id_doc': d.id if hasattr(d, 'id') else getattr(d, 'id_documento', 0), 
                'tipo': nombres_tipos.get(d.tipo_documento_id, 'Documento Adjunto'),
                'ruta': f"/{d.ruta_archivo.replace('\\', '/')}",
                'fecha': d.fecha_subida.strftime('%d/%m/%Y') if hasattr(d, 'fecha_subida') and d.fecha_subida else 'Reciente'
            })
        
        if (empleado.apellidos or '').strip():
            nombres_modal = (empleado.nombres or '').strip()
            apellidos_modal = (empleado.apellidos or '').strip()
        else:
            apellidos_modal, nombres_modal, _, _ = separar_apellidos_nombres_peru(empleado.nombres or '')

        datos = {
            'id_empleado': empleado.id_empleado,
            'nombres': nombres_modal,
            'apellidos': apellidos_modal,
            'dni': empleado.dni,
            'cargo': empleado.cargo,
            'area': empleado.area,
            'fecha_ingreso': empleado.fecha_ingreso.strftime('%Y-%m-%d') if empleado.fecha_ingreso else '',
            'fecha_cese': empleado.fecha_cese.strftime('%Y-%m-%d') if empleado.fecha_cese else '',
            'fecha_nacimiento': empleado.fecha_nacimiento.strftime('%Y-%m-%d') if empleado.fecha_nacimiento else '',
            'sexo': empleado.sexo,
            'estado_civil': empleado.estado_civil,
            'direccion': empleado.direccion,
            'telefono': empleado.telefono,
            'correo': empleado.correo,
            'tipo_contrato': empleado.tipo_contrato,
            'jornada_laboral': empleado.jornada_laboral,
            'hora_ingreso': _fmt_hhmm(empleado.hora_ingreso),
            'hora_salida': _fmt_hhmm(empleado.hora_salida),
            'refrigerio_inicio': _fmt_hhmm(empleado.refrigerio_inicio),
            'refrigerio_fin': _fmt_hhmm(empleado.refrigerio_fin),
            'regimen_laboral': empleado.regimen_laboral,
            'estado': empleado.estado,
            'cod_ope': empleado.cod_ope or '',
            'usuario_sistema': usu.user if usu else '',
            'usuario_rol': usu.rol if usu else '',
            'cargas': [{
                'nombres': cf.nombres or '',
                'parentesco': cf.parentesco or '',
                'fecha_nacimiento': cf.fecha_nacimiento.strftime('%d/%m/%Y') if cf.fecha_nacimiento else '-',
                'dni': cf.dni or '-',
            } for cf in cargas_db],
            
            'sueldo_basico': rem.sueldo_basico if rem else '',
            'moneda': rem.moneda if rem else 'PEN',
            'asignacion_familiar': rem.asignacion_familiar if (rem and rem.asignacion_familiar is not None) else '',
            'bonificacion': rem.bonificacion if (rem and rem.bonificacion is not None) else '',
            'regimen_pension': pplan.regimen_pension if pplan else 'ONP',
            'tipo_comision': pplan.tipo_comision if pplan else 'MIXTA',
            'cuspp': (pplan.cuspp or '') if pplan else '',
            'exonerado_seguro_afp': bool(pplan.exonerado_seguro_afp) if pplan else False,
            'tiene_asignacion_familiar': bool(pplan.tiene_asignacion_familiar) if pplan else (bool(rem and float(rem.asignacion_familiar or 0) > 0)),
            'aplica_renta_5ta': bool(pplan.aplica_renta_5ta) if pplan else True,
            'eps_mensual': float(pplan.eps_mensual or 0) if pplan else 0.0,
            'retencion_judicial_pct': float(pplan.retencion_judicial_pct or 0) if pplan else 0.0,
            'retencion_judicial_fija': float(pplan.retencion_judicial_fija or 0) if pplan else 0.0,
            'banco': ban.banco if (ban and ban.banco) else '',
            'tipo_cuenta': ban.tipo_cuenta if (ban and ban.tipo_cuenta) else 'AHORROS',
            'numero_cuenta': ban.numero_cuenta if (ban and ban.numero_cuenta) else '',
            'cci': ban.cci if (ban and ban.cci) else '',
            
            # 4. Pasamos la lista completa al JSON en lugar de un solo objeto
            'documentos': lista_docs
        }
        return jsonify(datos), 200
    except Exception as e:
        return jsonify({'error': 'Error al cargar empleado', 'detalle': str(e)}), 500


# ==============================================================
# 3. RUTA: ACTUALIZAR EMPLEADO EXISTENTE (PUT)
# ==============================================================
@app.route('/api/empleados/actualizar/<int:id_empleado>', methods=['PUT'])
def actualizar_empleado_completo(id_empleado):
    try:
        empleado = Empleado.query.get_or_404(id_empleado)
        datos = request.form

        # Actualizamos datos básicos (guardamos nombres y apellidos separados)
        nombres_f = datos.get('nombres', '').strip()
        apellidos_f = datos.get('apellidos', '').strip()
        empleado.nombres = nombres_f
        empleado.apellidos = apellidos_f or None
        
        empleado.dni = datos.get('dni')
        empleado.cargo = datos.get('cargo')
        empleado.area = datos.get('area')
        
        # Guardamos directamente los datos sin conversiones extra
        empleado.fecha_ingreso = datos.get('fecha_ingreso') if datos.get('fecha_ingreso') else None
        empleado.fecha_cese = datos.get('fecha_cese') if datos.get('fecha_cese') else None
        empleado.fecha_nacimiento = datos.get('fecha_nacimiento') if datos.get('fecha_nacimiento') else None
        empleado.sexo = datos.get('sexo')
        empleado.estado_civil = datos.get('estado_civil')
        empleado.direccion = datos.get('direccion')
        empleado.telefono = datos.get('telefono')
        empleado.correo = datos.get('correo')
        empleado.tipo_contrato = datos.get('tipo_contrato')
        empleado.jornada_laboral = datos.get('jornada_laboral')
        
        empleado.hora_ingreso = datos.get('hora_ingreso') if datos.get('hora_ingreso') else None
        empleado.hora_salida = datos.get('hora_salida') if datos.get('hora_salida') else None
        empleado.refrigerio_inicio = datos.get('refrigerio_inicio') if datos.get('refrigerio_inicio') else None
        empleado.refrigerio_fin = datos.get('refrigerio_fin') if datos.get('refrigerio_fin') else None
        
        empleado.regimen_laboral = datos.get('regimen_laboral')
        empleado.estado = datos.get('estado')

        # --- ACTUALIZAR DOCUMENTO (Si sube uno nuevo) ---
        archivo = request.files.get('archivo')
        tipo_doc_id = datos.get('tipo_documento')

        # Esto solo agregará un documento nuevo a la lista, no borrará los anteriores
        if archivo and archivo.filename != '' and tipo_doc_id:
            nombre_original = secure_filename(archivo.filename)
            nombre_final = f"emp_{empleado.id_empleado}_{datetime.now().strftime('%Y%m%d%H%M%S')}_{nombre_original}"
            ruta_relativa = os.path.join(UPLOAD_FOLDER, nombre_final).replace('\\', '/')
            archivo.save(ruta_relativa)
            
            nuevo_doc = DocumentoEmpleado(
                empleado_id=empleado.id_empleado,
                tipo_documento_id=int(tipo_doc_id),
                ruta_archivo=ruta_relativa
            )
            db.session.add(nuevo_doc) 

        # --- ACTUALIZAR REMUNERACIÓN ---
        def _to_num_opt(v):
            return float(v) if v is not None and str(v).strip() != '' else 0.0

        if datos.get('sueldo_basico') or datos.get('asignacion_familiar') or datos.get('bonificacion'):
            rem = Remuneracion.query.filter_by(empleado_id=empleado.id_empleado).first()
            if rem:
                if datos.get('sueldo_basico'):
                    rem.sueldo_basico = _to_num_opt(datos.get('sueldo_basico'))
                rem.moneda = datos.get('moneda', rem.moneda or 'PEN')
                if 'asignacion_familiar' in datos:
                    rem.asignacion_familiar = _to_num_opt(datos.get('asignacion_familiar'))
                if 'bonificacion' in datos:
                    rem.bonificacion = _to_num_opt(datos.get('bonificacion'))
            else:
                nueva_rem = Remuneracion(
                    empleado_id=empleado.id_empleado,
                    sueldo_basico=_to_num_opt(datos.get('sueldo_basico')),
                    asignacion_familiar=_to_num_opt(datos.get('asignacion_familiar')),
                    bonificacion=_to_num_opt(datos.get('bonificacion')),
                    moneda=datos.get('moneda', 'PEN')
                )
                db.session.add(nueva_rem)

        # --- ACTUALIZAR PERFIL PENSIONARIO / PLANILLA ---
        if any(k in datos for k in ('regimen_pension', 'tipo_comision', 'cuspp', 'exonerado_seguro_afp', 'tiene_asignacion_familiar', 'aplica_renta_5ta', 'eps_mensual', 'retencion_judicial_pct', 'retencion_judicial_fija')):
            try:
                from .models import EmpleadoPlanillaPerfil
                if not getattr(EmpleadoPlanillaPerfil, '_tabla_creada_ok', False):
                    _aseg_pl = app.extensions.get('planilla_asegurar_tablas')
                    if callable(_aseg_pl):
                        _aseg_pl()
                    else:
                        EmpleadoPlanillaPerfil.__table__.create(db.engine, checkfirst=True)
                        EmpleadoPlanillaPerfil._tabla_creada_ok = True
                pplan = EmpleadoPlanillaPerfil.query.filter_by(empleado_id=empleado.id_empleado).first()
                if not pplan:
                    pplan = EmpleadoPlanillaPerfil(empleado_id=empleado.id_empleado)
                    db.session.add(pplan)
                if 'regimen_pension' in datos and datos.get('regimen_pension'):
                    pplan.regimen_pension = datos.get('regimen_pension').strip().upper()
                if 'tipo_comision' in datos and datos.get('tipo_comision'):
                    tc = datos.get('tipo_comision').strip().upper()
                    pplan.tipo_comision = tc if tc in ('MIXTA', 'FLUJO') else 'MIXTA'
                if 'cuspp' in datos:
                    pplan.cuspp = (datos.get('cuspp') or '').strip().upper() or None
                if 'exonerado_seguro_afp' in datos:
                    pplan.exonerado_seguro_afp = str(datos.get('exonerado_seguro_afp') or '').lower() in ('1', 'true', 'si', 'on')
                if 'tiene_asignacion_familiar' in datos:
                    pplan.tiene_asignacion_familiar = str(datos.get('tiene_asignacion_familiar') or '').lower() in ('1', 'true', 'si', 'on')
                elif 'asignacion_familiar' in datos:
                    pplan.tiene_asignacion_familiar = _to_num_opt(datos.get('asignacion_familiar')) > 0
                if 'aplica_renta_5ta' in datos:
                    pplan.aplica_renta_5ta = str(datos.get('aplica_renta_5ta') or '').lower() not in ('0', 'false', 'no')
                if 'eps_mensual' in datos:
                    pplan.eps_mensual = _to_num_opt(datos.get('eps_mensual'))
                if 'retencion_judicial_pct' in datos:
                    pplan.retencion_judicial_pct = _to_num_opt(datos.get('retencion_judicial_pct'))
                if 'retencion_judicial_fija' in datos:
                    pplan.retencion_judicial_fija = _to_num_opt(datos.get('retencion_judicial_fija'))
            except Exception:
                pass

        # --- ACTUALIZAR DATOS BANCARIOS ---
        if datos.get('banco') or datos.get('numero_cuenta') or datos.get('cci'):
            ban = DatosBancarios.query.filter_by(empleado_id=empleado.id_empleado).first()
            if ban:
                ban.banco = datos.get('banco') or ban.banco
                ban.tipo_cuenta = datos.get('tipo_cuenta') or ban.tipo_cuenta
                ban.numero_cuenta = datos.get('numero_cuenta') or ''
                ban.cci = datos.get('cci') or ''
            else:
                db.session.add(DatosBancarios(
                    empleado_id=empleado.id_empleado,
                    banco=datos.get('banco'),
                    tipo_cuenta=datos.get('tipo_cuenta') or 'AHORROS',
                    numero_cuenta=datos.get('numero_cuenta'),
                    cci=datos.get('cci'),
                ))

        db.session.commit()
        # Reflejar cambios (AFP/ONP, sueldo, asignación familiar, banco) en planillas en BORRADOR
        try:
            _sync_pl = app.extensions.get('planilla_sync_empleado')
            if callable(_sync_pl):
                _sync_pl(empleado.id_empleado)
        except Exception:
            pass
        return jsonify({'mensaje': 'Empleado actualizado correctamente'}), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'Error al actualizar', 'detalle': str(e)}), 500


@app.route('/api/documentos/<int:id_doc>', methods=['DELETE'])
def eliminar_documento(id_doc):
    try:
        # 1. Buscar el registro en la base de datos (usando DocumentoEmpleado)
        documento = DocumentoEmpleado.query.get(id_doc)

        if not documento:
            return jsonify({'success': False, 'message': 'No se encontró el documento'}), 404

        # ¡NOMBRES CORREGIDOS SEGÚN TU MODELO!
        ruta_archivo_fisico = documento.ruta_archivo
        id_empleado = documento.empleado_id 
        tipo_doc_id = documento.tipo_documento_id # Guarda el ID del tipo de documento

        # Obtener nombre del empleado para la auditoría
        empleado = Empleado.query.get(id_empleado)
        nombre_empleado = empleado.nombre_completo if empleado else f'ID {id_empleado}'

        # 2. Eliminar el registro de la base de datos
        db.session.delete(documento)
        db.session.commit()

        # 3. Eliminar el archivo físico del servidor
        if ruta_archivo_fisico:
            ruta_fisica = os.path.join(current_app.root_path, ruta_archivo_fisico.lstrip('/'))
            if os.path.exists(ruta_fisica):
                os.remove(ruta_fisica)
                print(f"Archivo físico eliminado: {ruta_fisica}")

        # 4. ✅ Registrar en la auditoría
        if 'user_id' in session:
            registrar_evento(
                user_id=session['user_id'],
                usuario=session['user_name'],
                evento='eliminar_documento',
                modulo=f"Documentos | Tipo ID: {tipo_doc_id} | Empleado: {nombre_empleado}"
            )

        return jsonify({
            'success': True, 
            'message': 'Documento eliminado correctamente'
        })

    except Exception as e:
        db.session.rollback()
        return jsonify({
            'success': False, 
            'message': f'Error al eliminar: {str(e)}'
        }), 500

@app.route('/empleado/cesar/<int:id>', methods=['POST'])
def cesar_empleado(id):
    try:
        empleado = Empleado.query.get_or_404(id)
        empleado.estado = 'CESADO'
        if not empleado.fecha_cese:
            empleado.fecha_cese = date.today()
        db.session.commit()
        return jsonify({'success': True, 'fecha_cese': empleado.fecha_cese.strftime('%d/%m/%Y')})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)})


@app.route('/api/empleados/<int:id_empleado>/record_asistencia', methods=['GET'])
def record_asistencia_por_empleado(id_empleado):
    """
    Récord consolidado de asistencia de un colaborador: cruza su planilla
    diaria (A, T, F, DM, MJ, V, LSG, LG, DT, FT, etc., pasajes, viáticos,
    justificación) con las marcaciones reales, horas trabajadas, tardanzas,
    sobretiempo, permisos y banco de horas de Control de Asistencia.
    """
    try:
        empleado = Empleado.query.get_or_404(id_empleado)

        # Periodo por defecto: ciclo de planilla vigente (26 del mes anterior -> 25 actual)
        hoy = date.today()
        def _parse_d(s, default_d):
            if not s:
                return default_d
            try:
                return datetime.strptime(str(s).strip()[:10], "%Y-%m-%d").date()
            except ValueError:
                return default_d

        if hoy.day >= 26:
            def_desde = date(hoy.year, hoy.month, 26)
            sig_mes = hoy.month + 1
            sig_anio = hoy.year + (1 if sig_mes > 12 else 0)
            sig_mes = 1 if sig_mes > 12 else sig_mes
            def_hasta = date(sig_anio, sig_mes, 25)
        else:
            prev_mes = hoy.month - 1
            prev_anio = hoy.year - (1 if prev_mes < 1 else 0)
            prev_mes = 12 if prev_mes < 1 else prev_mes
            def_desde = date(prev_anio, prev_mes, 26)
            def_hasta = date(hoy.year, hoy.month, 25)

        desde = _parse_d(request.args.get('desde'), def_desde)
        hasta = _parse_d(request.args.get('hasta'), def_hasta)
        if hasta < desde:
            desde, hasta = hasta, desde

        NOMBRES_ESTADO = {
            'A': 'Asistió', 'T': 'Tardanza', 'F': 'Falta injustificada',
            'DM': 'Descanso médico', 'MJ': 'Media jornada', 'V': 'Vacaciones',
            'LG': 'Licencia con goce', 'LSG': 'Licencia sin goce',
            'DT': 'Descanso trabajado', 'FT': 'Feriado trabajado',
            'R': 'Renuncia / Cese', 'SU': 'Suspensión', 'CE': 'Cese',
            'FG': 'Falta justificada', 'LD': 'Licencia por duelo',
            'DC': 'Descanso compensatorio', 'AP': 'Apoyo / Comisión',
            'LP': 'Licencia paternidad', 'TC': 'Trabajo de campo',
        }
        DIAS_SEM = ['Lun', 'Mar', 'Mié', 'Jue', 'Vie', 'Sáb', 'Dom']

        # 1) Registros de planilla en todas las tablas de área (por si rotó de área)
        planilla_por_fecha = {}
        for clave_area, cfg in ASISTENCIA_AREAS.items():
            modelo = cfg['modelo']
            filas_p = (modelo.query
                       .filter(modelo.id_empleado == id_empleado,
                               modelo.fec_asist >= desde,
                               modelo.fec_asist <= hasta)
                       .order_by(modelo.fec_asist.asc()).all())
            for r in filas_p:
                if not r.fec_asist:
                    continue
                est = str(r.estado or '').strip().upper()
                if not est or est in ('-', 'NULL'):
                    continue
                f_iso = r.fec_asist.strftime('%Y-%m-%d')
                # Si hubiera más de una tabla con el mismo día, priorizar la que coincida con su área
                prev = planilla_por_fecha.get(f_iso)
                es_su_area = (empleado.area or '').strip().upper() in [a.upper() for a in cfg.get('areas', [])]
                if prev is None or es_su_area:
                    planilla_por_fecha[f_iso] = {
                        'estado': est,
                        'area': cfg.get('nombre') or r.area or '',
                        'justificacion': (r.justificacion or '').strip(),
                        'pasajes': str(r.pasajes).strip() if getattr(r, 'pasajes', None) not in (None, '', 'None') else '',
                        'viaticos': float(r.viaticos) if getattr(r, 'viaticos', None) not in (None, '') else 0.0,
                        'ruta': (getattr(r, 'ruta', None) or '').strip(),
                    }

        # 2) Registros reales de Control de Asistencia (marcaciones, jornadas, permisos, banco de horas)
        asist_rec = (ASISTENCIA["record_asistencia_empleado"](id_empleado, desde, hasta)
                     if ASISTENCIA else {"jornadas": {}, "permisos": [], "banco_horas": [], "saldo": None})
        jornadas_map = asist_rec.get("jornadas") or {}

        # 2b) Actividad real en Campo (módulo Gerencia: MatrizValidacion + Produccion + CargaDiaria)
        campo_emp = _calcular_campo_lote([id_empleado], desde, hasta, con_cargas=True).get(id_empleado, {})
        es_admin = 'ADMIN' in (empleado.area or '').strip().upper()
        fechas_campo_global = _fechas_campo_activas(desde, hasta) if (not es_admin) else set()

        # 3) Unificar por fecha (Planilla + Reloj + Campo)
        fechas_todas = sorted(
            set(planilla_por_fecha.keys()) | set(jornadas_map.keys()) | set(campo_emp.keys()),
            reverse=True,
        )
        conteo_estados = {}
        dias_out = []
        tot_trabajados_min = 0
        tot_trabajados_reloj_min = 0
        tot_trabajados_campo_min = 0
        tot_ordenes_campo = 0
        tot_muertos_campo_min = 0
        tot_tardanza_min = 0
        tot_sobretiempo_min = 0
        dias_asistidos = 0
        dias_tardanza = 0
        dias_faltas = 0
        dias_licencias = 0
        dias_con_campo = 0
        alertas_cruce_cnt = 0

        for f_iso in fechas_todas:
            f_obj = datetime.strptime(f_iso, '%Y-%m-%d').date()
            pl = planilla_por_fecha.get(f_iso)
            jd = jornadas_map.get(f_iso)
            cp = campo_emp.get(f_iso)

            est = (pl['estado'] if pl else None) or (jd.get('estado_final') if jd else None) or (jd.get('estado_sugerido') if jd else None) or ''
            if est:
                conteo_estados[est] = conteo_estados.get(est, 0) + 1
            if est in ('A', 'T', 'DT', 'FT', 'MJ', 'TC', 'AP'):
                dias_asistidos += 1
            if est == 'T' or (jd and jd.get('minutos_tardanza', 0) > 0):
                dias_tardanza += 1
            if est in ('F', 'LSG', 'SU'):
                dias_faltas += 1
            if est in ('DM', 'V', 'LG', 'LP', 'LD', 'DC', 'FG'):
                dias_licencias += 1

            tiene_reloj_dia = bool(jd and (jd.get('entrada') or jd.get('salida') or jd.get('minutos_trabajados', 0) > 0))
            if tiene_reloj_dia:
                fuente_horas = 'reloj'
                ent_dia = jd.get('entrada')
                sal_dia = jd.get('salida')
                m_trab = jd.get('minutos_trabajados', 0)
                tot_trabajados_reloj_min += m_trab
            elif cp:
                fuente_horas = 'campo'
                ent_dia = cp.get('inicio')
                sal_dia = cp.get('fin')
                m_trab = cp.get('minutos_trabajados', 0)
                tot_trabajados_campo_min += m_trab
            else:
                fuente_horas = 'planilla'
                ent_dia = None
                sal_dia = None
                m_trab = 0

            ordenes_c = cp.get('ordenes', 0) if cp else 0
            meta_c = cp.get('meta', 0) if cp else 0
            avance_c = cp.get('avance_pct') if cp else None
            muertos_c = cp.get('minutos_muertos', 0) if cp else 0
            act_c = cp.get('actividad') if cp else None
            if cp:
                dias_con_campo += 1
                tot_ordenes_campo += ordenes_c
                tot_muertos_campo_min += muertos_c

            # Cruce automático Planilla vs. Campo (alerta para RRHH)
            alerta_cruce = None
            if est in ('F', 'DM', 'V', 'LSG', 'SU') and ordenes_c > 0:
                alerta_cruce = f"Ejecutó {ordenes_c} órdenes en campo pese a {est} en planilla"
                alertas_cruce_cnt += 1
            elif est in ('A', 'T') and (not es_admin) and (not tiene_reloj_dia) and ordenes_c == 0 and (f_iso in fechas_campo_global):
                alerta_cruce = "Asistió en planilla pero sin órdenes registradas en campo"
                alertas_cruce_cnt += 1

            m_tard = jd.get('minutos_tardanza', 0) if jd else 0
            m_st = jd.get('minutos_sobretiempo', 0) if jd else 0
            m_ref = jd.get('minutos_refrigerio', 0) if jd else 0
            tot_trabajados_min += m_trab
            tot_tardanza_min += m_tard
            tot_sobretiempo_min += m_st

            obs_partes = []
            if pl and pl['justificacion']:
                obs_partes.append(pl['justificacion'])
            if jd and jd.get('motivo_revision'):
                obs_partes.append(jd['motivo_revision'])

            dias_out.append({
                'fecha': f_obj.strftime('%d/%m/%Y'),
                'fecha_iso': f_iso,
                'dia_semana': DIAS_SEM[f_obj.weekday()],
                'estado': est,
                'estado_nombre': NOMBRES_ESTADO.get(est, est or 'Sin letra'),
                'en_planilla': bool(pl),
                'area_planilla': pl['area'] if pl else (empleado.area or ''),
                'fuente_horas': fuente_horas,
                'entrada': ent_dia,
                'salida': sal_dia,
                'sal_refrig': jd.get('sal_refrig') if jd else None,
                'ret_refrig': jd.get('ret_refrig') if jd else None,
                'minutos_refrigerio': m_ref,
                'minutos_trabajados': m_trab,
                'minutos_tardanza': m_tard,
                'minutos_sobretiempo': m_st,
                'ordenes_campo': ordenes_c,
                'meta_campo': meta_c,
                'avance_pct': avance_c,
                'minutos_muertos_campo': muertos_c,
                'actividad_campo': act_c,
                'alerta_cruce': alerta_cruce,
                'pasajes': pl['pasajes'] if pl else '',
                'viaticos': pl['viaticos'] if pl else 0.0,
                'ruta': pl['ruta'] if pl else '',
                'observacion': ' · '.join(obs_partes),
            })

        def _fmt_hm(m):
            m = int(m or 0)
            if m <= 0:
                return '0 h'
            h, r = divmod(m, 60)
            if h and r:
                return f"{h} h {r} min"
            return f"{h} h" if h else f"{r} min"

        nombre_full = f"{empleado.apellidos or ''} {empleado.nombres or ''}".strip() if empleado.apellidos else (empleado.nombres or '')
        permisos_lista = asist_rec.get("permisos") or []
        banco_lista = asist_rec.get("banco_horas") or []

        if tot_trabajados_reloj_min > 0 and tot_trabajados_campo_min > 0:
            fuente_resumen = 'mixto'
        elif tot_trabajados_campo_min > 0:
            fuente_resumen = 'campo'
        elif tot_trabajados_reloj_min > 0:
            fuente_resumen = 'reloj'
        else:
            fuente_resumen = 'campo' if (not es_admin) else 'reloj'

        return jsonify({
            'success': True,
            'empleado': {
                'id': empleado.id_empleado,
                'nombre': nombre_full,
                'dni': empleado.dni or '-',
                'area': empleado.area or '-',
                'cargo': empleado.cargo or '-',
                'estado': empleado.estado or '-',
                'es_campo': not es_admin,
            },
            'desde': desde.strftime('%Y-%m-%d'),
            'hasta': hasta.strftime('%Y-%m-%d'),
            'resumen': {
                'dias_registrados': len(dias_out),
                'dias_asistidos': dias_asistidos,
                'dias_tardanza': dias_tardanza,
                'minutos_tardanza': tot_tardanza_min,
                'tardanza_texto': _fmt_hm(tot_tardanza_min),
                'dias_faltas': dias_faltas,
                'dias_licencias': dias_licencias,
                'minutos_trabajados': tot_trabajados_min,
                'trabajado_texto': _fmt_hm(tot_trabajados_min),
                'minutos_trabajados_reloj': tot_trabajados_reloj_min,
                'minutos_trabajados_campo': tot_trabajados_campo_min,
                'fuente_horas': fuente_resumen,
                'dias_campo': dias_con_campo,
                'ordenes_campo': tot_ordenes_campo,
                'minutos_muertos_campo': tot_muertos_campo_min,
                'muerto_texto': _fmt_hm(tot_muertos_campo_min),
                'alertas_cruce': alertas_cruce_cnt,
                'minutos_sobretiempo': tot_sobretiempo_min,
                'sobretiempo_texto': _fmt_hm(tot_sobretiempo_min),
                'permisos_total': len(permisos_lista),
                'permisos_pendientes': sum(1 for p in permisos_lista if p.get('estado') == 'SOLICITADO'),
                'saldo_banco': asist_rec.get('saldo'),
            },
            'conteo_estados': [
                {'codigo': k, 'nombre': NOMBRES_ESTADO.get(k, k), 'cantidad': v}
                for k, v in sorted(conteo_estados.items(), key=lambda x: (-x[1], x[0]))
            ],
            'dias': dias_out,
            'permisos': permisos_lista,
            'banco_horas': banco_lista,
        }), 200
    except Exception as e:
        app.logger.exception(f"[RECORD ASISTENCIA] Error: {e}")
        return jsonify({'success': False, 'error': 'No se pudo cargar el récord de asistencia.'}), 500


@app.route('/api/empleados/<int:id_empleado>/ubicacion', methods=['GET'])
def ubicacion_actual_empleado(id_empleado):
    """
    Devuelve la ubicación actual o última conocida del colaborador para el mapa
    de Gestión de Empleados, en orden de prioridad:
      1) Monitoreo GPS en vivo (estado_dispositivo + recorrido de hoy en ubicacion_operario)
      2) Última marcación con GPS en Control de Asistencia (asistencia_marcacion)
      3) Última orden con GPS en Campo / Gerencia (MatrizValidacion / Produccion)
    """
    if not session.get('user_id'):
        return jsonify({'success': False, 'error': 'Sesión expirada. Inicia sesión nuevamente.'}), 401

    try:
        from .monitoreo import ahora_lima, estado_conexion, resumen_recorrido, CFG_MONITOREO

        empleado = Empleado.query.get_or_404(id_empleado)
        ahora = ahora_lima()
        nombre_full = (f"{empleado.apellidos or ''} {empleado.nombres or ''}".strip()
                       if empleado.apellidos else (empleado.nombres or ''))

        def _hace_texto(seg):
            if seg is None:
                return '—'
            seg = max(0, int(seg))
            if seg < 60:
                return 'hace unos seg.'
            mins = seg // 60
            if mins < 60:
                return f'hace {mins} min'
            hrs = mins // 60
            rem = mins % 60
            if hrs < 24:
                return f'hace {hrs} h {rem} min' if rem else f'hace {hrs} h'
            dias = hrs // 24
            return f'hace {dias} día{"s" if dias != 1 else ""}'

        def _coord_valida(lat, lon):
            try:
                la, lo = float(lat), float(lon)
            except (TypeError, ValueError):
                return None
            if la == 0 and lo == 0:
                return None
            if not (-90.0 <= la <= 90.0 and -180.0 <= lo <= 180.0):
                return None
            return (round(la, 7), round(lo, 7))

        usuarios = Usuario.query.filter(Usuario.id_empleado == id_empleado).all()
        user_ids = [u.id_usuario for u in usuarios]
        users_by_id = {u.id_usuario: u for u in usuarios}

        fuente = None
        est_con = 'sin_datos'
        ubic = None
        recorrido_hoy = None

        # ------------------------------------------------------------------
        # 1) MONITOREO GPS EN VIVO (estado_dispositivo + ubicacion_operario)
        # ------------------------------------------------------------------
        if user_ids:
            try:
                placeholders = ", ".join(f":u{i}" for i in range(len(user_ids)))
                params = {f"u{i}": uid for i, uid in enumerate(user_ids)}
                filas_ed = db.session.execute(
                    text(
                        "SELECT id_usuario, ultimo_contacto, fecha_ubicacion, lat, lon, "
                        "precision_m, velocidad, bateria, cargando, gps_activo, red, "
                        "version_app, modelo, alerta, alerta_desde "
                        f"FROM estado_dispositivo WHERE id_usuario IN ({placeholders}) "
                        "ORDER BY ultimo_contacto DESC"
                    ),
                    params,
                ).mappings().all()

                elegido = None
                for row in filas_ed:
                    if _coord_valida(row.get('lat'), row.get('lon')):
                        elegido = row
                        break

                if elegido:
                    c_ok = _coord_valida(elegido['lat'], elegido['lon'])
                    f_ubic = elegido.get('fecha_ubicacion')
                    f_cont = elegido.get('ultimo_contacto')
                    hace_u = int((ahora - f_ubic).total_seconds()) if f_ubic else None
                    hace_c = int((ahora - f_cont).total_seconds()) if f_cont else None
                    est_con = estado_conexion(f_cont, ahora, CFG_MONITOREO)
                    vel_ms = elegido.get('velocidad')
                    vel_kmh = round(float(vel_ms) * 3.6, 1) if vel_ms is not None else None
                    u_obj = users_by_id.get(elegido['id_usuario'])

                    fuente = 'monitoreo'
                    ubic = {
                        'lat': c_ok[0],
                        'lon': c_ok[1],
                        'precision_m': round(float(elegido['precision_m']), 1) if elegido.get('precision_m') is not None else None,
                        'velocidad_kmh': vel_kmh,
                        'fecha_ubicacion': f_ubic.strftime('%d/%m/%Y %H:%M:%S') if f_ubic else None,
                        'ultimo_contacto': f_cont.strftime('%d/%m/%Y %H:%M:%S') if f_cont else None,
                        'hace_s': hace_u if hace_u is not None else hace_c,
                        'hace_texto': _hace_texto(hace_u if hace_u is not None else hace_c),
                        'bateria': elegido.get('bateria'),
                        'cargando': bool(elegido.get('cargando')),
                        'gps_activo': elegido.get('gps_activo'),
                        'red': elegido.get('red'),
                        'modelo': elegido.get('modelo'),
                        'alerta': bool(elegido.get('alerta')),
                        'usuario_app': u_obj.user if u_obj else None,
                        'detalle': 'Señal GPS en vivo desde app TECHDITO',
                    }

                    # Recorrido de hoy (mismo cálculo que Monitoreo -> Recorrido)
                    try:
                        hoy_ini = ahora.replace(hour=0, minute=0, second=0, microsecond=0)
                        hoy_fin = hoy_ini + timedelta(days=1)
                        filas_rec = db.session.execute(
                            text(
                                "SELECT fecha_hora, lat, lon, precision_m, velocidad, bateria "
                                "FROM ubicacion_operario "
                                "WHERE id_usuario = :uid AND fecha_hora >= :d1 AND fecha_hora < :d2 "
                                "ORDER BY fecha_hora ASC"
                            ),
                            {'uid': elegido['id_usuario'], 'd1': hoy_ini, 'd2': hoy_fin},
                        ).mappings().all()
                        pts = [
                            {
                                'fecha_hora': r['fecha_hora'],
                                'lat': float(r['lat']),
                                'lon': float(r['lon']),
                                'precision_m': float(r['precision_m']) if r['precision_m'] is not None else None,
                                'velocidad': float(r['velocidad']) if r['velocidad'] is not None else None,
                                'bateria': r['bateria'],
                            }
                            for r in filas_rec
                            if r['fecha_hora'] and _coord_valida(r['lat'], r['lon'])
                        ]
                        if pts:
                            res_rec = resumen_recorrido(pts, CFG_MONITOREO)
                            # Si hay muchos puntos, muestrear manteniendo inicio y fin
                            paso = max(1, len(pts) // 400)
                            pts_out = pts[::paso]
                            if pts_out[-1] is not pts[-1]:
                                pts_out.append(pts[-1])
                            recorrido_hoy = {
                                'fecha': hoy_ini.strftime('%d/%m/%Y'),
                                'distancia_km': res_rec.get('distancia_km', 0),
                                'inicio': res_rec.get('inicio'),
                                'fin': res_rec.get('fin'),
                                'paradas': res_rec.get('paradas', []),
                                'total_puntos': len(pts),
                                'puntos': [
                                    {
                                        't': p['fecha_hora'].strftime('%H:%M'),
                                        'lat': p['lat'],
                                        'lon': p['lon'],
                                        'bat': p['bateria'],
                                    }
                                    for p in pts_out
                                ],
                            }
                    except Exception:
                        recorrido_hoy = None
            except Exception as e_mon:
                app.logger.debug(f"[UBICACION EMPLEADO] Sin tabla/datos de monitoreo: {e_mon}")

        # ------------------------------------------------------------------
        # 2) FALLBACK: Última marcación GPS en Control de Asistencia
        # ------------------------------------------------------------------
        if ubic is None:
            try:
                fila_m = db.session.execute(
                    text(
                        "SELECT tipo, fecha_hora, latitud, longitud, precision_m, metodo "
                        "FROM asistencia_marcacion "
                        "WHERE id_empleado = :eid AND (anulada = 0 OR anulada IS NULL) "
                        "AND latitud IS NOT NULL AND longitud IS NOT NULL "
                        "ORDER BY fecha_hora DESC LIMIT 1"
                    ),
                    {'eid': id_empleado},
                ).mappings().first()
                if fila_m:
                    c_ok = _coord_valida(fila_m.get('latitud'), fila_m.get('longitud'))
                    if c_ok:
                        fh = fila_m.get('fecha_hora')
                        hace_s = int((ahora - fh).total_seconds()) if fh else None
                        fuente = 'asistencia'
                        est_con = 'referencia'
                        ubic = {
                            'lat': c_ok[0],
                            'lon': c_ok[1],
                            'precision_m': round(float(fila_m['precision_m']), 1) if fila_m.get('precision_m') is not None else None,
                            'velocidad_kmh': None,
                            'fecha_ubicacion': fh.strftime('%d/%m/%Y %H:%M:%S') if fh else None,
                            'ultimo_contacto': fh.strftime('%d/%m/%Y %H:%M:%S') if fh else None,
                            'hace_s': hace_s,
                            'hace_texto': _hace_texto(hace_s),
                            'bateria': None,
                            'cargando': False,
                            'gps_activo': None,
                            'red': None,
                            'modelo': None,
                            'alerta': False,
                            'usuario_app': usuarios[0].user if usuarios else None,
                            'detalle': f"Última marcación de asistencia ({fila_m.get('tipo') or 'MARCACIÓN'} · {fila_m.get('metodo') or 'APP'})",
                        }
            except Exception as e_as:
                app.logger.debug(f"[UBICACION EMPLEADO] Sin marcación GPS: {e_as}")

        # ------------------------------------------------------------------
        # 3) FALLBACK: Última orden con GPS en Campo (Gerencia)
        # ------------------------------------------------------------------
        if ubic is None:
            candidatos = []
            try:
                r_mat = (MatrizValidacion.query
                         .filter(MatrizValidacion.id_empleado == id_empleado,
                                 MatrizValidacion.latitud.isnot(None),
                                 MatrizValidacion.longitud.isnot(None))
                         .order_by(MatrizValidacion.fecha_lectura.desc(),
                                   MatrizValidacion.id_matriz.desc())
                         .first())
                if r_mat:
                    c_ok = _coord_valida(r_mat.latitud, r_mat.longitud)
                    if c_ok and (-20.0 <= c_ok[0] <= 1.0 and -82.0 <= c_ok[1] <= -68.0):
                        m_h = _campo_a_min(r_mat.horalec)
                        hh, mm = divmod(m_h, 60) if m_h is not None else (12, 0)
                        fh = datetime(r_mat.fecha_lectura.year, r_mat.fecha_lectura.month, r_mat.fecha_lectura.day, hh, mm) if r_mat.fecha_lectura else None
                        dir_txt = ' '.join(x for x in [getattr(r_mat, 'urbanizacion', None), getattr(r_mat, 'calle', None)] if x)
                        candidatos.append((fh or datetime.min, c_ok, f"Última lectura en campo (Sum. {r_mat.clicodfac or '-'})" + (f" · {dir_txt}" if dir_txt else '')))
            except Exception:
                pass

            try:
                r_pr = (Produccion.query
                        .filter(Produccion.id_empleado == id_empleado,
                                Produccion.latitud.isnot(None),
                                Produccion.longitud.isnot(None))
                        .order_by(Produccion.fecha_fin.desc(),
                                  Produccion.hora_fin.desc())
                        .first())
                if r_pr:
                    c_ok = _coord_valida(r_pr.latitud, r_pr.longitud)
                    if c_ok and (-20.0 <= c_ok[0] <= 1.0 and -82.0 <= c_ok[1] <= -68.0):
                        m_h = _campo_a_min(r_pr.hora_fin or r_pr.hora_ini)
                        hh, mm = divmod(m_h, 60) if m_h is not None else (12, 0)
                        fh = datetime(r_pr.fecha_fin.year, r_pr.fecha_fin.month, r_pr.fecha_fin.day, hh, mm) if r_pr.fecha_fin else None
                        dir_txt = ' '.join(x for x in [r_pr.urba, r_pr.calle] if x)
                        candidatos.append((fh or datetime.min, c_ok, f"Última orden en campo ({r_pr.actividad or 'PRODUCCIÓN'} · Sum. {r_pr.suministro or '-'})" + (f" · {dir_txt}" if dir_txt else '')))
            except Exception:
                pass

            if candidatos:
                candidatos.sort(key=lambda x: x[0], reverse=True)
                fh, c_ok, det_txt = candidatos[0]
                fh_real = fh if fh != datetime.min else None
                hace_s = int((ahora - fh_real).total_seconds()) if fh_real else None
                fuente = 'campo'
                est_con = 'referencia'
                ubic = {
                    'lat': c_ok[0],
                    'lon': c_ok[1],
                    'precision_m': None,
                    'velocidad_kmh': None,
                    'fecha_ubicacion': fh_real.strftime('%d/%m/%Y %H:%M') if fh_real else None,
                    'ultimo_contacto': fh_real.strftime('%d/%m/%Y %H:%M') if fh_real else None,
                    'hace_s': hace_s,
                    'hace_texto': _hace_texto(hace_s),
                    'bateria': None,
                    'cargando': False,
                    'gps_activo': None,
                    'red': None,
                    'modelo': None,
                    'alerta': False,
                    'usuario_app': usuarios[0].user if usuarios else None,
                    'detalle': det_txt,
                }

        return jsonify({
            'success': True,
            'ahora': ahora.strftime('%d/%m/%Y %H:%M:%S'),
            'empleado': {
                'id': empleado.id_empleado,
                'nombre': nombre_full,
                'dni': empleado.dni or '-',
                'area': empleado.area or '-',
                'cargo': empleado.cargo or '-',
                'telefono': empleado.telefono or '-',
                'tiene_usuario': bool(usuarios),
                'usuario_app': usuarios[0].user if usuarios else None,
            },
            'tiene_ubicacion': ubic is not None,
            'fuente': fuente,
            'estado_conexion': est_con,
            'ubicacion': ubic,
            'recorrido_hoy': recorrido_hoy,
        }), 200
    except Exception as e:
        app.logger.exception(f"[UBICACION EMPLEADO] Error: {e}")
        return jsonify({'success': False, 'error': 'No se pudo consultar la ubicación del colaborador.'}), 500
    
    
@app.route('/api/reportes/asistencia', methods=['GET'])
def api_reporte_asistencia():
    inicio = request.args.get('inicio')
    fin = request.args.get('fin')
    empleado_id = request.args.get('empleado')

    if not inicio or not fin:
        return jsonify({'error': 'Faltan parámetros de fecha'}), 400

    tablas_asistencia = [
        EmpleadoLectura, EmpleadoDistribucion, EmpleadoInspecciones,
        EmpleadoCatastro, EmpleadoPersuasivas, EmpleadoMedidores,
        EmpleadoNorte, EmpleadoRecaudacion, EmpleadoAdministrativo
    ]

    # Diccionario con TODAS tus claves inicializadas en 0 (incluye T y MJ)
    conteo = {
        'A': 0, 'T': 0, 'MJ': 0, 'DT': 0, 'FT': 0, 'LG': 0, 'DM': 0, 'V': 0, 'LSG': 0,
        'F': 0, 'R': 0, 'SU': 0, 'CE': 0, 'FG': 0, 'LD': 0, 'DC': 0,
        'AP': 0, 'LP': 0, 'LM': 0, 'LFG': 0, 'TC': 0
    }

    for modelo in tablas_asistencia:
        query = db.session.query(modelo.estado, func.count(modelo.estado)) \
            .filter(modelo.fec_asist >= inicio, modelo.fec_asist <= fin)

        if empleado_id:
            try:
                empleado_id = int(empleado_id)
                query = query.filter(modelo.id_empleado == empleado_id)
            except ValueError:
                pass

        resultados = query.group_by(modelo.estado).all()

        for estado_db, cantidad in resultados:
            estado = (estado_db or '').strip().upper()
            # Si el estado de la BD existe en nuestro diccionario, le sumamos la cantidad
            if estado in conteo:
                conteo[estado] += cantidad

    # Enviamos el JSON con los 17 datos
    return jsonify(conteo)



@app.route('/api/reportes/gastos_incidencias', methods=['GET'])
def api_gastos_incidencias():
    inicio = request.args.get('inicio')
    fin = request.args.get('fin')
    empleado_id = request.args.get('empleado')

    if not inicio or not fin:
        return jsonify({'error': 'Faltan fechas'}), 400

    tablas = [
        ('Lectura', EmpleadoLectura), ('Distribucion', EmpleadoDistribucion),
        ('Inspecciones', EmpleadoInspecciones), ('Catastro', EmpleadoCatastro),
        ('Persuasivas', EmpleadoPersuasivas), ('Medidores', EmpleadoMedidores),
        ('Norte', EmpleadoNorte), ('Recaudacion', EmpleadoRecaudacion),
        ('Administrativo', EmpleadoAdministrativo)
    ]

    gastos_data = {'areas': [], 'viaticos': [], 'pasajes': []}
    incidencias_por_area = {'areas': [], 'faltas': [], 'dm': [], 'tardanzas': []}
    incidencias_dia = {'Lunes': 0, 'Martes': 0, 'Miércoles': 0, 'Jueves': 0, 'Viernes': 0, 'Sábado': 0, 'Domingo': 0}
    dias_semana = ['Lunes', 'Martes', 'Miércoles', 'Jueves', 'Viernes', 'Sábado', 'Domingo']
    tendencia_map = {}   # fecha_iso -> {'fecha': 'dd/mm', 'asistidos': 0, 'tardanzas': 0, 'incidencias': 0}

    # --- NUEVOS DICCIONARIOS PARA RANKING ---
    ranking_inc_map = {} # {id: {'nombre': '', 'area': '', 'faltas': 0, 'dm': 0, 'tardanzas': 0}}
    ranking_gastos_map = {} # {id: {'nombre': '', 'area': '', 'pasajes': 0, 'viaticos': 0}}
    total_pasajes_global = 0.0
    total_viaticos_global = 0.0

    for nombre_area, modelo in tablas:
        query = db.session.query(
            modelo.id_empleado,
            Empleado.expr_nombre_completo().label('nombre_empleado'),
            Empleado.area.label('area_real'),
            modelo.fec_asist,
            modelo.estado,
            modelo.viaticos,
            modelo.pasajes
        ).join(Empleado, Empleado.id_empleado == modelo.id_empleado).filter(
            modelo.fec_asist >= inicio,
            modelo.fec_asist <= fin
        )

        if empleado_id:
            try:
                emp_id_int = int(empleado_id)
                query = query.filter(modelo.id_empleado == emp_id_int)
            except ValueError:
                pass

        registros = query.all()
        suma_viaticos_area = 0.0
        suma_pasajes_area = 0.0
        faltas_area = 0
        dm_area = 0
        tard_area = 0

        for reg in registros:
            e_id = reg.id_empleado
            nombre = reg.nombre_empleado or f"Emp. {e_id}"
            area_empleado = reg.area_real or nombre_area

            # --- 1. PROCESAMIENTO DE GASTOS ---
            v_val = 0.0
            p_val = 0.0
            try:
                v_val = float(reg.viaticos or 0)
            except Exception:
                pass
            try:
                p_val = float(reg.pasajes or 0)
            except Exception:
                pass

            suma_viaticos_area += v_val
            suma_pasajes_area += p_val
            total_viaticos_global += v_val
            total_pasajes_global += p_val

            if v_val > 0 or p_val > 0:
                if e_id not in ranking_gastos_map:
                    ranking_gastos_map[e_id] = {'nombre': nombre, 'area': area_empleado, 'pasajes': 0.0, 'viaticos': 0.0}
                ranking_gastos_map[e_id]['pasajes'] += p_val
                ranking_gastos_map[e_id]['viaticos'] += v_val

            # --- 2. PROCESAMIENTO DE ASISTENCIA / INCIDENCIAS / TENDENCIA ---
            estado = (reg.estado or '').strip().upper()
            if reg.fec_asist and estado and estado not in ('-', 'NULL'):
                f_iso = reg.fec_asist.strftime('%Y-%m-%d')
                bucket = tendencia_map.setdefault(f_iso, {
                    'fecha': reg.fec_asist.strftime('%d/%m'),
                    'asistidos': 0, 'tardanzas': 0, 'incidencias': 0,
                })
                if estado in ('A', 'DT', 'FT', 'MJ', 'TC', 'AP'):
                    bucket['asistidos'] += 1
                elif estado == 'T':
                    bucket['asistidos'] += 1
                    bucket['tardanzas'] += 1
                elif estado in ('F', 'DM', 'LSG', 'SU'):
                    bucket['incidencias'] += 1

            if estado in ('F', 'DM', 'T'):
                if e_id not in ranking_inc_map:
                    ranking_inc_map[e_id] = {'nombre': nombre, 'area': area_empleado, 'faltas': 0, 'dm': 0, 'tardanzas': 0}

                if estado == 'F':
                    ranking_inc_map[e_id]['faltas'] += 1
                    faltas_area += 1
                elif estado == 'DM':
                    ranking_inc_map[e_id]['dm'] += 1
                    dm_area += 1
                elif estado == 'T':
                    ranking_inc_map[e_id]['tardanzas'] += 1
                    tard_area += 1

                if estado in ('F', 'DM') and reg.fec_asist:
                    try:
                        dia_idx = reg.fec_asist.weekday()
                        incidencias_dia[dias_semana[dia_idx]] += 1
                    except Exception:
                        pass

        gastos_data['areas'].append(nombre_area)
        gastos_data['viaticos'].append(round(suma_viaticos_area, 2))
        gastos_data['pasajes'].append(round(suma_pasajes_area, 2))

        incidencias_por_area['areas'].append(nombre_area)
        incidencias_por_area['faltas'].append(faltas_area)
        incidencias_por_area['dm'].append(dm_area)
        incidencias_por_area['tardanzas'].append(tard_area)

    incidencias_final = {dia: incidencias_dia[dia] for dia in dias_semana}
    tendencia_diaria = [tendencia_map[k] for k in sorted(tendencia_map.keys())]

    # --- 3. ORDENAR Y OBTENER TOP 10 ---
    lista_incidencias = sorted(
        ranking_inc_map.values(),
        key=lambda x: (x['faltas'] * 3 + x['dm'] * 2 + x['tardanzas']),
        reverse=True
    )[:10]

    lista_gastos = sorted(
        ranking_gastos_map.values(),
        key=lambda x: (x['pasajes'] + x['viaticos']),
        reverse=True
    )[:10]

    # --- 4. RESUMEN DE CONTROL DE ASISTENCIA Y ACTIVIDAD EN CAMPO (GERENCIA) ---
    control_asist = None
    campo_gerencial = None
    try:
        d_ini = datetime.strptime(str(inicio)[:10], '%Y-%m-%d').date()
        d_fin = datetime.strptime(str(fin)[:10], '%Y-%m-%d').date()
        if ASISTENCIA:
            control_asist = ASISTENCIA['resumen_gerencial_asistencia'](d_ini, d_fin, empleado_id or None)
        emp_id_f = int(empleado_id) if (empleado_id and str(empleado_id).isdigit()) else None
        campo_gerencial = _totales_campo_periodo(d_ini, d_fin, emp_id_f)
    except Exception:
        control_asist = control_asist or None
        campo_gerencial = None

    return jsonify({
        'gastos': gastos_data,
        'totales_gastos': {
            'pasajes': round(total_pasajes_global, 2),
            'viaticos': round(total_viaticos_global, 2),
            'total': round(total_pasajes_global + total_viaticos_global, 2),
        },
        'incidencias': incidencias_final,
        'incidencias_por_area': incidencias_por_area,
        'tendencia_diaria': tendencia_diaria,
        'ranking_incidencias': lista_incidencias,
        'ranking_gastos': lista_gastos,
        'control_asistencia': control_asist,
        'campo_gerencial': campo_gerencial,
    })





# =====================================================================
# 1. EXCEL ULTRA PROFESIONAL (Con Membrete, Filtros y Tablas Nativas)
# =====================================================================
@app.route('/api/exportar/excel', methods=['GET'])
def exportar_excel():
    inicio = request.args.get('inicio')
    fin = request.args.get('fin')
    tipo = request.args.get('tipo', 'todos')
    empleado_id = request.args.get('empleado')

    if not inicio or not fin:
        return "Faltan fechas", 400

    if tipo in ['asistencias', 'todos']:
        return generar_excel_record_asistencias(inicio, fin, empleado_id)
    
    return "Exportación para este tipo en desarrollo", 200


def generar_excel_record_asistencias(inicio, fin, empleado_id=None):
    wb = Workbook()
    ws = wb.active
    ws.title = "Récord de Asistencias"

    # ==========================================
    # 1. DISEÑO Y ESTILOS PROFESIONALES
    # ==========================================
    ws.merge_cells('A1:W1') 
    ws['A1'] = f"RÉCORD GENERAL DE ASISTENCIAS ({inicio} al {fin})"
    ws['A1'].font = Font(name='Arial', size=16, bold=True, color="FFFFFF")
    ws['A1'].fill = PatternFill(start_color="1F497D", end_color="1F497D", fill_type="solid")
    ws['A1'].alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 30

    borde_fino = Border(left=Side(style='thin'), right=Side(style='thin'), top=Side(style='thin'), bottom=Side(style='thin'))
    fill_grupo = PatternFill(start_color="4F81BD", end_color="4F81BD", fill_type="solid")
    fill_sub = PatternFill(start_color="DCE6F1", end_color="DCE6F1", fill_type="solid")
    font_blanca = Font(bold=True, color="FFFFFF", size=10)
    font_negra = Font(bold=True, color="000000", size=9)
    align_center = Alignment(horizontal="center", vertical="center", wrap_text=True)

    # ==========================================
    # 2. ESTRUCTURA DE CABECERAS
    # ==========================================
    cabeceras_info = ['N°', 'DNI', 'NOMBRES Y APELLIDOS', 'CARGO', 'ÁREA', 'FECHA INGRESO', 'FECHA CESE']
    for i, titulo in enumerate(cabeceras_info, start=1):
        col = ws.cell(row=3, column=i)
        ws.merge_cells(start_row=3, start_column=i, end_row=4, end_column=i)
        col.value = titulo
        col.fill = fill_grupo
        col.font = font_blanca
        col.alignment = align_center
        col.border = borde_fino

    grupos = [
        ('H3:J3', 'TAREO'),
        ('K3:N3', 'DESCANSOS'),
        ('O3:O3', 'FALTAS'),
        ('P3:Q3', 'TRABAJOS EXTRAS'),
        ('R3:V3', 'OTROS MOTIVOS'),
        ('W3:W4', 'TOTAL DÍAS')
    ]
    for rango, titulo in grupos:
        ws.merge_cells(rango)
        celda = ws[rango.split(':')[0]]
        celda.value = titulo
        celda.fill = PatternFill(start_color="244062", end_color="244062", fill_type="solid")
        celda.font = font_blanca
        celda.alignment = align_center
        celda.border = borde_fino

    sub_cabeceras = [
        ('H4', 'Días Laborados', 'A'), ('I4', 'Lic. Sin Goce', 'LSG'), ('J4', 'Suspensión', 'SU'),
        ('K4', 'Médicos', 'DM'), ('L4', 'Días Subsidiados', 'DS'), ('M4', 'Lic. Paternidad', 'LP'), ('N4', 'Fallecimiento', 'LD'),
        ('O4', 'Faltas', 'F'),
        ('P4', 'Feriados Trab.', 'FT'), ('Q4', 'Domingos Trab.', 'DT'), 
        ('R4', 'Lic. Con Goce', 'LG'), ('S4', 'Vacaciones', 'V'), ('T4', 'Día Compensado', 'DC'), 
        ('U4', 'Feriado Ganado', 'FG'), ('V4', 'Domingo Ganado', 'DG')
    ]
    
    mapa_columnas = {clave: ws[celda].column for celda, nombre, clave in sub_cabeceras}

    for celda, nombre, clave in sub_cabeceras:
        c = ws[celda]
        c.value = nombre
        c.fill = fill_sub
        c.font = font_negra
        c.alignment = align_center
        c.border = borde_fino

    # ==========================================
    # 3. PROCESAMIENTO DE DATOS EN BD Y FILTRADO
    # ==========================================
    # Convertimos las fechas del reporte a objetos 'date' desde el inicio
    inicio_dt = datetime.strptime(inicio, "%Y-%m-%d").date()
    fin_dt = datetime.strptime(fin, "%Y-%m-%d").date()

    query_empleados = Empleado.query
    if empleado_id and empleado_id != "":
        query_empleados = query_empleados.filter(Empleado.id_empleado == empleado_id)
    empleados_db = query_empleados.all()
    
    empleados = []
    for emp in empleados_db:
        if not emp.dni or not emp.fecha_ingreso:
            continue # Si no tiene DNI o fecha de ingreso registrada, lo omitimos
            
        # Aseguramos que la fecha sea objeto date para poder compararla
        emp_ingreso = emp.fecha_ingreso.date() if isinstance(emp.fecha_ingreso, datetime) else emp.fecha_ingreso
        
        # REGLA 1: Si ingresó DESPUÉS del fin del reporte, no debe salir en el Excel
        if emp_ingreso > fin_dt:
            continue
            
        # REGLA 2: Si tiene fecha de cese y cesó ANTES del inicio del reporte, tampoco sale
        if emp.fecha_cese:
            emp_cese = emp.fecha_cese.date() if isinstance(emp.fecha_cese, datetime) else emp.fecha_cese
            if emp_cese < inicio_dt:
                continue
                
        # Si sobrevive a los filtros, es un empleado válido para este mes
        empleados.append(emp)
    
    # Inicializamos el diccionario SOLO para los empleados válidos del periodo
    datos_asistencia = {
        emp.dni: {k: 0 for k in mapa_columnas.keys()} for emp in empleados
    }

    tablas_asistencia = [
        EmpleadoLectura, EmpleadoDistribucion, EmpleadoInspecciones,
        EmpleadoCatastro, EmpleadoPersuasivas, EmpleadoMedidores,
        EmpleadoNorte, EmpleadoRecaudacion, EmpleadoAdministrativo
    ]

    registros_diarios = defaultdict(dict)

    for modelo in tablas_asistencia:
        query = db.session.query(
            modelo.dni, 
            modelo.fec_asist, 
            modelo.estado
        ).filter(
            modelo.fec_asist >= inicio,
            modelo.fec_asist <= fin
        )

        if empleado_id and empleado_id != "":
            query = query.filter(modelo.id_empleado == empleado_id)

        resultados = query.all()

        for row in resultados:
            if not row.dni or not row.fec_asist:
                continue
            
            fecha_dt = row.fec_asist.date() if isinstance(row.fec_asist, datetime) else row.fec_asist
            estado_raw = row.estado if row.estado is not None else ""
            estado_limpio = estado_raw.strip().upper()
            
            registros_diarios[row.dni][fecha_dt] = estado_limpio

    # ==========================================
    # 3.1 CONTEO DE COLUMNAS (A, F, V, etc.)
    # ==========================================
    for dni, fechas in registros_diarios.items():
        if dni in datos_asistencia:
            for fecha, estado in fechas.items():
                if estado == 'T':
                    datos_asistencia[dni]['A'] += 1
                elif estado not in ['', '-', 'NULL'] and estado in datos_asistencia[dni]:
                    datos_asistencia[dni][estado] += 1

    # ==========================================
    # 3.2 DETECCIÓN INTELIGENTE DE FERIADOS
    # ==========================================
    inicio_dt = datetime.strptime(inicio, "%Y-%m-%d").date()
    fin_dt = datetime.strptime(fin, "%Y-%m-%d").date()
    
    feriados_dinamicos = set()
    dia_evaluacion = inicio_dt
    
    while dia_evaluacion <= fin_dt:
        if dia_evaluacion.weekday() < 6: # Solo Lunes a Sábado
            asistencias_normales = sum(
                1 for emp_fechas in registros_diarios.values() 
                if str(emp_fechas.get(dia_evaluacion, '')).strip() in ('A', 'T')
            )
            
            if asistencias_normales == 0: 
                feriados_dinamicos.add(dia_evaluacion)
                
        dia_evaluacion += timedelta(days=1)
        
    print(f"[SISTEMA] Feriados deducidos automáticamente: {feriados_dinamicos}")

    # ==========================================
    # 3.3 CÁLCULO DE DOMINGOS Y FERIADOS GANADOS
    # ==========================================
    for emp in empleados:
        if not emp.dni: continue

        emp_inicio = max(inicio_dt, emp.fecha_ingreso) if emp.fecha_ingreso else inicio_dt
        emp_fin = min(fin_dt, emp.fecha_cese) if emp.fecha_cese else fin_dt

        domingos_ganados = 0
        feriados_ganados = 0
        actual = emp_inicio

        while actual <= emp_fin:
            registro_dia = registros_diarios.get(emp.dni, {}).get(actual)
            es_vacio = registro_dia is None or str(registro_dia).strip() in ['', '-', 'NULL']

            if actual.weekday() == 6:  # Es domingo
                if es_vacio:
                    domingos_ganados += 1
            
            elif actual.weekday() < 6 and actual in feriados_dinamicos: # Es feriado inteligente
                if es_vacio:
                    feriados_ganados += 1
                    
            actual += timedelta(days=1)

        datos_asistencia[emp.dni]['DG'] = domingos_ganados
        datos_asistencia[emp.dni]['FG'] = feriados_ganados

    # ==========================================
    # 4. LLENADO DE FILAS
    # ==========================================
    empleados.sort(key=lambda e: (e.nombre_completo or '').upper())
    fila_actual = 5
    for idx, emp in enumerate(empleados, start=1):
        if not emp.dni:
            continue
            
        nombres_completos = emp.nombre_completo
        asist = datos_asistencia.get(emp.dni, {k: 0 for k in mapa_columnas.keys()})
        
        ws.cell(row=fila_actual, column=1, value=idx) 
        ws.cell(row=fila_actual, column=2, value=emp.dni)
        ws.cell(row=fila_actual, column=3, value=nombres_completos.upper())
        ws.cell(row=fila_actual, column=4, value=emp.cargo or '')
        ws.cell(row=fila_actual, column=5, value=emp.area or '')
        ws.cell(row=fila_actual, column=6, value=emp.fecha_ingreso.strftime("%d/%m/%Y") if emp.fecha_ingreso else "")
        ws.cell(row=fila_actual, column=7, value=emp.fecha_cese.strftime("%d/%m/%Y") if emp.fecha_cese else "")

        total_dias = 0
        for clave, col_idx in mapa_columnas.items():
            valor = asist.get(clave, 0)
            celda = ws.cell(row=fila_actual, column=col_idx, value=valor)
            celda.alignment = Alignment(horizontal="center")
            total_dias += valor

        celda_total = ws.cell(row=fila_actual, column=23, value=total_dias) # Columna W (23)
        celda_total.font = Font(bold=True)
        celda_total.alignment = Alignment(horizontal="center")

        for col in range(1, 24):
            ws.cell(row=fila_actual, column=col).border = borde_fino

        fila_actual += 1

    # ==========================================
    # 5. AJUSTES VISUALES
    # ==========================================
    for i, col in enumerate(ws.columns, start=1):
        max_length = 0
        column_letter = get_column_letter(i) 
        
        for cell in col[4:]: 
            try:
                if cell.value:
                    length = len(str(cell.value))
                    if length > max_length:
                        max_length = length
            except Exception:
                pass
        
        adjusted_width = max(max_length + 3, 10)
        ws.column_dimensions[column_letter].width = min(adjusted_width, 50)

    ws.freeze_panes = 'D5'
    ws.auto_filter.ref = f"A4:W{fila_actual-1}"

    # ==========================================
    # 6. DESCARGA
    # ==========================================
    excel_buffer = io.BytesIO()
    wb.save(excel_buffer)
    excel_buffer.seek(0)

    return send_file(
        excel_buffer,
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        as_attachment=True,
        download_name=f'Record_Asistencias_{inicio}_al_{fin}.xlsx'
    )

# =====================================================================
# 2. GENERACIÓN DE PDF EJECUTIVO (Informe Gerencial completo del Dashboard)
# =====================================================================
@app.route('/api/exportar/pdf', methods=['GET', 'POST'])
def exportar_pdf():
    from html import escape as _h

    payload = request.get_json(silent=True) if request.method == 'POST' else {}
    if not isinstance(payload, dict):
        payload = {}

    inicio = (payload.get('inicio') if request.method == 'POST' else request.args.get('inicio')) or ''
    fin = (payload.get('fin') if request.method == 'POST' else request.args.get('fin')) or ''
    tipo = (payload.get('tipo') if request.method == 'POST' else request.args.get('tipo')) or 'todos'
    empleado_id = payload.get('empleado') if request.method == 'POST' else request.args.get('empleado')
    graficas_raw = payload.get('graficas') if isinstance(payload.get('graficas'), dict) else {}

    if not inicio or not fin:
        return jsonify({'error': 'Faltan parámetros de fecha'}), 400

    # Validar imágenes base64 de gráficas enviadas desde el Dashboard (solo PNG válidos)
    graficas = {}
    for k in ('tendencia', 'asistencias', 'areas', 'incidencias', 'gastos'):
        val = graficas_raw.get(k)
        if isinstance(val, str) and val.startswith('data:image/png;base64,') and len(val) < 4_000_000:
            graficas[k] = val

    emp_id_int = None
    emp_obj = None
    if empleado_id:
        try:
            emp_id_int = int(empleado_id)
            emp_obj = Empleado.query.get(emp_id_int)
        except (TypeError, ValueError):
            emp_id_int = None

    # 1) Personal activo / cesado y distribución por área
    todos_emp = db.session.query(Empleado.estado, Empleado.area).all()
    total_activos = 0
    total_cesados = 0
    areas_personal = {}
    for est_e, area_e in todos_emp:
        est_u = (est_e or '').strip().upper()
        ar_n = (area_e or 'Sin Área').strip() or 'Sin Área'
        bucket_ar = areas_personal.setdefault(ar_n, {'activos': 0, 'cesados': 0})
        if est_u == 'ACTIVO':
            total_activos += 1
            bucket_ar['activos'] += 1
        elif est_u == 'CESADO':
            total_cesados += 1
            bucket_ar['cesados'] += 1
    areas_personal_ord = sorted(areas_personal.items(), key=lambda x: (-x[1]['activos'], x[0]))

    # 2) Asistencia, incidencias, tendencia y gastos en las 9 tablas de planilla
    tablas_pdf = [
        ('Lectura', EmpleadoLectura), ('Distribución', EmpleadoDistribucion),
        ('Inspecciones', EmpleadoInspecciones), ('Catastro', EmpleadoCatastro),
        ('Persuasivas', EmpleadoPersuasivas), ('Medidores', EmpleadoMedidores),
        ('Norte', EmpleadoNorte), ('Recaudación', EmpleadoRecaudacion),
        ('Administrativo', EmpleadoAdministrativo),
    ]
    NOMBRES_EST = {
        'A': 'Día Asistido', 'T': 'Tardanza', 'MJ': 'Media Jornada',
        'DT': 'Domingo Trabajado', 'FT': 'Feriado Trabajado', 'LG': 'Licencia con Goce',
        'DM': 'Descanso Médico', 'V': 'Vacaciones', 'LSG': 'Licencia sin Goce',
        'F': 'Falta Injustificada', 'R': 'Renunció', 'SU': 'Suspensión Perfecta',
        'CE': 'Cese', 'FG': 'Feriado Ganado', 'LD': 'Licencia por Defunción',
        'DC': 'Día Compensado', 'AP': 'Asistencia Proyectada',
        'LP': 'Licencia Paternidad', 'TC': 'Término de Contrato',
    }

    conteo = {k: 0 for k in NOMBRES_EST}
    gastos_area = []
    inc_area = []
    ranking_inc_map = {}
    ranking_gastos_map = {}
    total_pasajes = 0.0
    total_viaticos = 0.0

    for nombre_area, modelo in tablas_pdf:
        q = (db.session.query(
                modelo.id_empleado,
                Empleado.nombres.label('nombre_empleado'),
                Empleado.apellidos.label('apellidos_empleado'),
                Empleado.area.label('area_real'),
                modelo.fec_asist,
                modelo.estado,
                modelo.viaticos,
                modelo.pasajes)
             .join(Empleado, Empleado.id_empleado == modelo.id_empleado)
             .filter(modelo.fec_asist >= inicio, modelo.fec_asist <= fin))
        if emp_id_int:
            q = q.filter(modelo.id_empleado == emp_id_int)

        pas_a, via_a, f_a, dm_a, t_a = 0.0, 0.0, 0, 0, 0
        for reg in q.all():
            eid = reg.id_empleado
            nom = (f"{reg.apellidos_empleado or ''} {reg.nombre_empleado or ''}".strip()
                   if reg.apellidos_empleado else (reg.nombre_empleado or f"Emp. {eid}"))
            ar = reg.area_real or nombre_area

            try:
                v_val = float(reg.viaticos or 0)
            except Exception:
                v_val = 0.0
            try:
                p_val = float(reg.pasajes or 0)
            except Exception:
                p_val = 0.0
            via_a += v_val
            pas_a += p_val
            total_viaticos += v_val
            total_pasajes += p_val

            if v_val > 0 or p_val > 0:
                rg = ranking_gastos_map.setdefault(eid, {'nombre': nom, 'area': ar, 'pasajes': 0.0, 'viaticos': 0.0})
                rg['pasajes'] += p_val
                rg['viaticos'] += v_val

            est = (reg.estado or '').strip().upper()
            if est in conteo:
                conteo[est] += 1
            if est in ('F', 'DM', 'T'):
                ri = ranking_inc_map.setdefault(eid, {'nombre': nom, 'area': ar, 'faltas': 0, 'dm': 0, 'tardanzas': 0})
                if est == 'F':
                    ri['faltas'] += 1
                    f_a += 1
                elif est == 'DM':
                    ri['dm'] += 1
                    dm_a += 1
                elif est == 'T':
                    ri['tardanzas'] += 1
                    t_a += 1

        gastos_area.append({'area': nombre_area, 'pasajes': round(pas_a, 2), 'viaticos': round(via_a, 2), 'total': round(pas_a + via_a, 2)})
        inc_area.append({'area': nombre_area, 'faltas': f_a, 'dm': dm_a, 'tardanzas': t_a, 'total': f_a + dm_a + t_a})

    # 3) Control de Asistencia real (oficina/quiosco) y Actividad en Campo (Gerencia)
    ca = None
    campo_tot = None
    try:
        d_ini = datetime.strptime(str(inicio)[:10], '%Y-%m-%d').date()
        d_fin = datetime.strptime(str(fin)[:10], '%Y-%m-%d').date()
        if ASISTENCIA:
            ca = ASISTENCIA['resumen_gerencial_asistencia'](d_ini, d_fin, emp_id_int)
        campo_tot = _totales_campo_periodo(d_ini, d_fin, emp_id_int)
    except Exception:
        ca = ca or None
        campo_tot = None

    def _fmt_hm_pdf(m):
        m = int(m or 0)
        if m <= 0:
            return '0 min'
        h, r = divmod(m, 60)
        if h and r:
            return f"{h} h {r} min"
        return f"{h} h" if h else f"{r} min"

    def _fmt_fecha_pdf(iso):
        try:
            return datetime.strptime(str(iso)[:10], '%Y-%m-%d').strftime('%d/%m/%Y')
        except Exception:
            return str(iso)

    asistidos = conteo['A'] + conteo['T'] + conteo['DT'] + conteo['FT'] + conteo['MJ']
    faltas_tot = conteo['F'] + conteo['LSG'] + conteo['SU']
    dm_tot = conteo['DM']
    tard_tot = conteo['T']
    total_registros = sum(conteo.values())
    pct_asist = round((asistidos / total_registros) * 100, 1) if total_registros > 0 else 0.0
    total_gasto = round(total_pasajes + total_viaticos, 2)

    st_tot_min = ((ca.get('sobretiempo_ratificado_min', 0) + ca.get('sobretiempo_pendiente_min', 0)) if ca else 0)
    deuda_min = ca.get('deuda_total_min', 0) if ca else 0
    tard_min = ca.get('minutos_tardanza', 0) if ca else 0

    ranking_inc = sorted(ranking_inc_map.values(), key=lambda x: (x['faltas'] * 3 + x['dm'] * 2 + x['tardanzas']), reverse=True)[:10]
    ranking_gastos = sorted(ranking_gastos_map.values(), key=lambda x: (x['pasajes'] + x['viaticos']), reverse=True)[:10]
    gastos_area_ord = sorted(gastos_area, key=lambda x: -x['total'])
    inc_area_ord = sorted(inc_area, key=lambda x: -x['total'])
    eventos_activos = sorted([(k, NOMBRES_EST[k], v) for k, v in conteo.items() if v > 0], key=lambda x: -x[2])

    # Síntesis ejecutiva automática
    hallazgos = []
    if total_registros > 0:
        hallazgos.append(f"Se registraron <b>{total_registros}</b> jornadas en planilla, con <b>{asistidos}</b> asistencias efectivas (<b>{pct_asist}%</b> del periodo) y <b>{tard_tot}</b> tardanza(s).")
    else:
        hallazgos.append("No se registraron movimientos en planilla para el rango de fechas seleccionado.")

    top_inc_area = next((x for x in inc_area_ord if x['total'] > 0), None)
    if top_inc_area:
        hallazgos.append(f"El área con mayor concentración de incidencias fue <b>{_h(top_inc_area['area'])}</b> ({top_inc_area['faltas']} faltas, {top_inc_area['dm']} DM, {top_inc_area['tardanzas']} tardanzas).")
    else:
        hallazgos.append("No se reportaron faltas, descansos médicos ni tardanzas en el periodo.")

    top_gasto_area = next((x for x in gastos_area_ord if x['total'] > 0), None)
    if top_gasto_area and total_gasto > 0:
        pct_top_g = round((top_gasto_area['total'] / total_gasto) * 100, 1)
        hallazgos.append(f"El gasto operativo ascendió a <b>S/ {total_gasto:,.2f}</b> (Pasajes S/ {total_pasajes:,.2f} · Viáticos S/ {total_viaticos:,.2f}), liderado por <b>{_h(top_gasto_area['area'])}</b> ({pct_top_g}%).")

    if ca and (st_tot_min > 0 or deuda_min > 0 or tard_min > 0):
        hallazgos.append(
            f"Control de Asistencia acumula <b>{_fmt_hm_pdf(tard_min)}</b> en tardanzas, "
            f"<b>{_fmt_hm_pdf(st_tot_min)}</b> en sobretiempo ({_fmt_hm_pdf(ca.get('sobretiempo_pendiente_min', 0))} por ratificar) "
            f"y <b>{_fmt_hm_pdf(deuda_min)}</b> en deuda vigente de banco de horas."
        )

    if campo_tot and campo_tot.get('ordenes', 0) > 0:
        hallazgos.append(
            f"Actividad en Campo (Gerencia) registró <b>{campo_tot['ordenes']:,}</b> órdenes ejecutadas por "
            f"<b>{campo_tot['operarios_activos']}</b> operario(s) ({campo_tot['dias_operario']} jornadas-operario), "
            f"sumando <b>{_fmt_hm_pdf(campo_tot['minutos_trabajados'])}</b> trabajadas en ruta y "
            f"<b>{_fmt_hm_pdf(campo_tot['minutos_muertos'])}</b> de tiempo muerto."
        )

    TIPOS_TIT = {
        'todos': 'Informe Gerencial Completo',
        'asistencias': 'Informe de Asistencia y Puntualidad',
        'operativo': 'Informe de Distribución de Personal por Área',
        'gerencial': 'Informe de Gastos Operativos e Incidencias',
    }
    titulo_doc = TIPOS_TIT.get(tipo, 'Informe Gerencial')
    alcance_txt = (
        f"{(f'{emp_obj.apellidos or ''} {emp_obj.nombres or ''}'.strip() if emp_obj.apellidos else emp_obj.nombres)} "
        f"(DNI {emp_obj.dni or '-'} · {emp_obj.area or '-'})"
        if emp_obj else "Toda la empresa"
    )
    usuario_emisor = session.get('user_name') or 'Sistema TECHDITO'
    fecha_generacion = datetime.now().strftime("%d/%m/%Y %H:%M")

    # Construcción de secciones dinámicas según pestaña/tipo
    ver_todo = (tipo == 'todos')
    bloques_html = []

    def _img_bloque(clave, titulo_img):
        src = graficas.get(clave)
        if not src:
            return ''
        return f"""
        <div class="chart-box">
            <div class="chart-cap">{_h(titulo_img)}</div>
            <img src="{src}" class="chart-img" />
        </div>"""

    # SECCIÓN 1: Asistencia, Evolución y Control de Asistencia
    if ver_todo or tipo == 'asistencias':
        filas_ev = ''.join(
            f"<tr><td class='tc'><b>{_h(c)}</b></td><td>{_h(nom)}</td>"
            f"<td class='tr'><b>{val}</b></td>"
            f"<td class='tr'>{(round(val / total_registros * 100, 1) if total_registros else 0):.1f}%</td></tr>"
            for c, nom, val in eventos_activos
        ) or "<tr><td colspan='4' class='vacio'>Sin registros de asistencia en este periodo.</td></tr>"

        tabla_ca = ''
        if ca:
            tabla_ca = f"""
            <table class="data-table" style="margin-top:8px;">
                <thead><tr>
                    <th>Control de Asistencia (Reloj / Quiosco)</th>
                    <th class="tr">Valor en el Periodo</th>
                </tr></thead>
                <tbody>
                    <tr><td>Horas reales trabajadas registradas</td><td class="tr"><b>{_fmt_hm_pdf(ca.get('minutos_trabajados', 0))}</b></td></tr>
                    <tr><td>Minutos de tardanza acumulados</td><td class="tr" style="color:#b45309;"><b>{_fmt_hm_pdf(tard_min)}</b></td></tr>
                    <tr><td>Sobretiempo ratificado</td><td class="tr" style="color:#15803d;"><b>{_fmt_hm_pdf(ca.get('sobretiempo_ratificado_min', 0))}</b></td></tr>
                    <tr><td>Sobretiempo pendiente de ratificar</td><td class="tr" style="color:#0e7490;"><b>{_fmt_hm_pdf(ca.get('sobretiempo_pendiente_min', 0))}</b></td></tr>
                    <tr><td>Deuda vigente en Banco de Horas</td><td class="tr" style="color:#b91c1c;"><b>{_fmt_hm_pdf(deuda_min)}</b></td></tr>
                    <tr><td>Permisos aprobados / pendientes</td><td class="tr"><b>{ca.get('permisos_aprobados', 0)} aprobados · {ca.get('permisos_pendientes', 0)} pendientes</b></td></tr>
                </tbody>
            </table>"""

        tabla_campo = ''
        if campo_tot and campo_tot.get('ordenes', 0) > 0:
            tabla_campo = f"""
            <table class="data-table" style="margin-top:8px;">
                <thead><tr>
                    <th>Actividad en Campo (Módulo Gerencia — Personal Operativo)</th>
                    <th class="tr">Valor en el Periodo</th>
                </tr></thead>
                <tbody>
                    <tr><td>Operarios con actividad en campo / jornadas-operario</td><td class="tr"><b>{campo_tot['operarios_activos']} operarios · {campo_tot['dias_operario']} jornadas</b></td></tr>
                    <tr><td>Órdenes ejecutadas en campo (Lecturas + Producción)</td><td class="tr"><b>{campo_tot['ordenes']:,} órdenes</b></td></tr>
                    <tr><td>Horas trabajadas en campo (1ra a última orden)</td><td class="tr" style="color:#0e7490;"><b>{_fmt_hm_pdf(campo_tot['minutos_trabajados'])}</b></td></tr>
                    <tr><td>Tiempo muerto acumulado (&gt;30 min excl. almuerzo)</td><td class="tr" style="color:#b45309;"><b>{_fmt_hm_pdf(campo_tot['minutos_muertos'])}</b></td></tr>
                </tbody>
            </table>"""

        bloques_html.append(f"""
        <div class="sec">
            <div class="sec-tit">1. Asistencia, Evolución Diaria, Reloj y Campo</div>
            {_img_bloque('tendencia', 'Evolución diaria de Asistencia, Tardanzas e Incidencias')}
            {_img_bloque('asistencias', 'Récord de Eventos del Periodo')}
            <table class="data-table">
                <thead><tr>
                    <th class="tc" style="width:14%;">Código</th>
                    <th>Descripción del Evento</th>
                    <th class="tr" style="width:16%;">Registros</th>
                    <th class="tr" style="width:16%;">Participación</th>
                </tr></thead>
                <tbody>{filas_ev}</tbody>
            </table>
            {tabla_ca}
            {tabla_campo}
        </div>""")

    # SECCIÓN 2: Personal por Área
    if ver_todo or tipo == 'operativo':
        filas_ar = ''.join(
            f"<tr><td><b>{_h(ar)}</b></td>"
            f"<td class='tr' style='color:#15803d;'><b>{vals['activos']}</b></td>"
            f"<td class='tr' style='color:#64748b;'>{vals['cesados']}</td>"
            f"<td class='tr'>{(round(vals['activos'] / total_activos * 100, 1) if total_activos else 0):.1f}%</td></tr>"
            for ar, vals in areas_personal_ord if (vals['activos'] + vals['cesados']) > 0
        ) or "<tr><td colspan='4' class='vacio'>Sin personal registrado.</td></tr>"

        bloques_html.append(f"""
        <div class="sec">
            <div class="sec-tit">2. Distribución de Personal por Área</div>
            {_img_bloque('areas', 'Personal Activo por Área')}
            <table class="data-table">
                <thead><tr>
                    <th>Área / Departamento</th>
                    <th class="tr" style="width:16%;">Activos</th>
                    <th class="tr" style="width:16%;">Cesados</th>
                    <th class="tr" style="width:18%;">% Activos</th>
                </tr></thead>
                <tbody>
                    {filas_ar}
                    <tr class="fila-total">
                        <td>TOTAL GENERAL</td>
                        <td class="tr">{total_activos}</td>
                        <td class="tr">{total_cesados}</td>
                        <td class="tr">100.0%</td>
                    </tr>
                </tbody>
            </table>
        </div>""")

    # SECCIÓN 3: Incidencias y Tardanzas + Top 10
    if ver_todo or tipo in ('asistencias', 'gerencial'):
        filas_ia = ''.join(
            f"<tr><td><b>{_h(x['area'])}</b></td>"
            f"<td class='tc' style='color:#b91c1c;'><b>{x['faltas']}</b></td>"
            f"<td class='tc' style='color:#0369a1;'><b>{x['dm']}</b></td>"
            f"<td class='tc' style='color:#b45309;'><b>{x['tardanzas']}</b></td>"
            f"<td class='tc'><b>{x['total']}</b></td></tr>"
            for x in inc_area_ord if x['total'] > 0
        ) or "<tr><td colspan='5' class='vacio'>Sin faltas, DM ni tardanzas registradas en este periodo.</td></tr>"

        filas_top_inc = ''.join(
            f"<tr><td>{_h(e['nombre'])}</td><td>{_h(e['area'])}</td>"
            f"<td class='tc' style='color:#b91c1c;'><b>{e['faltas']}</b></td>"
            f"<td class='tc' style='color:#0369a1;'><b>{e['dm']}</b></td>"
            f"<td class='tc' style='color:#b45309;'><b>{e['tardanzas']}</b></td></tr>"
            for e in ranking_inc
        ) or "<tr><td colspan='5' class='vacio'>Sin colaboradores con incidencias en este periodo.</td></tr>"

        bloques_html.append(f"""
        <div class="sec">
            <div class="sec-tit">3. Incidencias y Tardanzas (Faltas, DM y Tardanzas)</div>
            {_img_bloque('incidencias', 'Incidencias y Tardanzas por Área')}
            <table class="data-table">
                <thead><tr>
                    <th>Área</th>
                    <th class="tc" style="width:14%;">Faltas (F)</th>
                    <th class="tc" style="width:14%;">DM</th>
                    <th class="tc" style="width:14%;">Tardanzas (T)</th>
                    <th class="tc" style="width:14%;">Total</th>
                </tr></thead>
                <tbody>{filas_ia}</tbody>
            </table>
            <div class="sub-tit">Top 10 Colaboradores con Incidencias / Tardanzas</div>
            <table class="data-table">
                <thead><tr>
                    <th>Colaborador</th>
                    <th style="width:24%;">Área</th>
                    <th class="tc" style="width:12%;">Faltas</th>
                    <th class="tc" style="width:12%;">DM</th>
                    <th class="tc" style="width:12%;">Tard.</th>
                </tr></thead>
                <tbody>{filas_top_inc}</tbody>
            </table>
        </div>""")

    # SECCIÓN 4: Gastos Operativos + Top 10
    if ver_todo or tipo == 'gerencial':
        filas_ga = ''.join(
            f"<tr><td><b>{_h(x['area'])}</b></td>"
            f"<td class='tr'>S/ {x['pasajes']:,.2f}</td>"
            f"<td class='tr'>S/ {x['viaticos']:,.2f}</td>"
            f"<td class='tr'><b>S/ {x['total']:,.2f}</b></td>"
            f"<td class='tr'>{(round(x['total'] / total_gasto * 100, 1) if total_gasto > 0 else 0):.1f}%</td></tr>"
            for x in gastos_area_ord if x['total'] > 0
        ) or "<tr><td colspan='5' class='vacio'>Sin gastos de pasajes ni viáticos registrados en este periodo.</td></tr>"

        filas_top_g = ''.join(
            f"<tr><td>{_h(e['nombre'])}</td><td>{_h(e['area'])}</td>"
            f"<td class='tr'>S/ {e['pasajes']:,.2f}</td>"
            f"<td class='tr'>S/ {e['viaticos']:,.2f}</td>"
            f"<td class='tr'><b>S/ {(e['pasajes'] + e['viaticos']):,.2f}</b></td></tr>"
            for e in ranking_gastos
        ) or "<tr><td colspan='5' class='vacio'>Sin colaboradores con gastos registrados en este periodo.</td></tr>"

        bloques_html.append(f"""
        <div class="sec">
            <div class="sec-tit">4. Gastos Operativos (Pasajes y Viáticos)</div>
            {_img_bloque('gastos', 'Gastos Operativos por Área (S/)')}
            <table class="data-table">
                <thead><tr>
                    <th>Área</th>
                    <th class="tr" style="width:18%;">Pasajes</th>
                    <th class="tr" style="width:18%;">Viáticos</th>
                    <th class="tr" style="width:18%;">Total</th>
                    <th class="tr" style="width:14%;">% Gasto</th>
                </tr></thead>
                <tbody>
                    {filas_ga}
                    <tr class="fila-total">
                        <td>TOTAL GASTOS OPERATIVOS</td>
                        <td class="tr">S/ {total_pasajes:,.2f}</td>
                        <td class="tr">S/ {total_viaticos:,.2f}</td>
                        <td class="tr">S/ {total_gasto:,.2f}</td>
                        <td class="tr">100.0%</td>
                    </tr>
                </tbody>
            </table>
            <div class="sub-tit">Top 10 Colaboradores por Gasto Operativo</div>
            <table class="data-table">
                <thead><tr>
                    <th>Colaborador</th>
                    <th style="width:22%;">Área</th>
                    <th class="tr" style="width:16%;">Pasajes</th>
                    <th class="tr" style="width:16%;">Viáticos</th>
                    <th class="tr" style="width:16%;">Total</th>
                </tr></thead>
                <tbody>{filas_top_g}</tbody>
            </table>
        </div>""")

    hallazgos_html = ''.join(f"<li>{h}</li>" for h in hallazgos)

    html_texto = f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8">
<style>
    @page {{
        size: A4;
        margin: 1.4cm 1.4cm 1.8cm 1.4cm;
        @frame footer {{
            -pdf-frame-content: footerContent;
            bottom: 0.7cm;
            margin-left: 1.4cm;
            margin-right: 1.4cm;
            height: 0.9cm;
        }}
    }}
    body {{ font-family: Helvetica, sans-serif; color: #1e293b; font-size: 9.5px; line-height: 1.38; }}
    .cab-banner {{ background-color: #0f172a; color: #ffffff; padding: 14px 16px; border-bottom: 4px solid #0891b2; margin-bottom: 12px; }}
    .cab-marca {{ font-size: 8px; letter-spacing: 1.5px; color: #38bdf8; font-weight: bold; text-transform: uppercase; }}
    .cab-titulo {{ font-size: 16px; font-weight: bold; color: #ffffff; margin: 3px 0 2px 0; }}
    .cab-sub {{ font-size: 9px; color: #cbd5e1; }}
    .meta-tbl {{ width: 100%; border-collapse: collapse; margin-bottom: 12px; background-color: #f8fafc; border: 1px solid #e2e8f0; }}
    .meta-tbl td {{ padding: 5px 8px; font-size: 8.5px; border-right: 1px solid #e2e8f0; }}
    .meta-lbl {{ color: #64748b; font-weight: bold; text-transform: uppercase; font-size: 7px; display: block; }}
    .kpi-tbl {{ width: 100%; border-collapse: separate; border-spacing: 5px; margin-bottom: 10px; }}
    .kpi-cell {{ width: 33.3%; background-color: #ffffff; border: 1px solid #cbd5e1; border-top: 3px solid #0891b2; padding: 8px 10px; vertical-align: top; }}
    .kpi-lbl {{ font-size: 7px; font-weight: bold; text-transform: uppercase; color: #64748b; }}
    .kpi-val {{ font-size: 14px; font-weight: bold; color: #0f172a; margin: 2px 0; }}
    .kpi-sub {{ font-size: 7.5px; color: #64748b; }}
    .sintesis {{ background-color: #f0f9ff; border: 1px solid #bae6fd; border-left: 4px solid #0891b2; padding: 8px 12px; margin-bottom: 14px; }}
    .sintesis-tit {{ font-size: 8.5px; font-weight: bold; color: #0e7490; text-transform: uppercase; margin-bottom: 4px; }}
    .sintesis ul {{ margin: 0; padding-left: 14px; }}
    .sintesis li {{ margin-bottom: 3px; font-size: 8.5px; color: #1e293b; }}
    .sec {{ margin-top: 12px; margin-bottom: 10px; }}
    .sec-tit {{ font-size: 11px; font-weight: bold; color: #0f172a; border-bottom: 2px solid #0891b2; padding-bottom: 3px; margin-bottom: 8px; }}
    .sub-tit {{ font-size: 9px; font-weight: bold; color: #0e7490; margin: 9px 0 4px 0; }}
    .chart-box {{ border: 1px solid #e2e8f0; background-color: #ffffff; padding: 6px; margin-bottom: 8px; text-align: center; }}
    .chart-cap {{ font-size: 8px; font-weight: bold; color: #475569; margin-bottom: 4px; text-align: left; }}
    .chart-img {{ width: 510px; height: auto; }}
    .data-table {{ width: 100%; border-collapse: collapse; margin-bottom: 6px; }}
    .data-table th {{ background-color: #1e293b; color: #ffffff; padding: 5px 7px; text-align: left; font-size: 7.8px; font-weight: bold; }}
    .data-table td {{ padding: 4.5px 7px; border-bottom: 1px solid #e2e8f0; font-size: 8.2px; }}
    .data-table tr.fila-total td {{ background-color: #f1f5f9; font-weight: bold; border-top: 1.5px solid #94a3b8; color: #0f172a; }}
    .tc {{ text-align: center; }}
    .tr {{ text-align: right; }}
    .vacio {{ text-align: center; color: #94a3b8; font-style: italic; padding: 10px; }}
    #footerContent {{ text-align: right; font-size: 7.5px; color: #64748b; border-top: 1px solid #cbd5e1; padding-top: 4px; }}
</style>
</head>
<body>
    <div class="cab-banner">
        <div class="cab-marca">TECHDITO · RADIAN — GESTIÓN DE PERSONAL Y ASISTENCIA</div>
        <div class="cab-titulo">{_h(titulo_doc)}</div>
        <div class="cab-sub">Período analizado: {_h(_fmt_fecha_pdf(inicio))} al {_h(_fmt_fecha_pdf(fin))}</div>
    </div>

    <table class="meta-tbl">
        <tr>
            <td><span class="meta-lbl">Alcance</span><b>{_h(alcance_txt)}</b></td>
            <td><span class="meta-lbl">Vista del Dashboard</span><b>{_h(titulo_doc)}</b></td>
            <td><span class="meta-lbl">Emitido por</span><b>{_h(usuario_emisor)}</b></td>
            <td style="border-right:none;"><span class="meta-lbl">Fecha de Emisión</span><b>{_h(fecha_generacion)}</b></td>
        </tr>
    </table>

    <table class="kpi-tbl">
        <tr>
            <td class="kpi-cell" style="border-top-color:#0f172a;">
                <div class="kpi-lbl">Personal Activo</div>
                <div class="kpi-val">{total_activos}</div>
                <div class="kpi-sub">{total_cesados} cesados · {total_activos + total_cesados} total</div>
            </td>
            <td class="kpi-cell" style="border-top-color:#16a34a;">
                <div class="kpi-lbl">Asistencia Efectiva</div>
                <div class="kpi-val" style="color:#15803d;">{pct_asist:.1f}%</div>
                <div class="kpi-sub">{asistidos} asistidos de {total_registros} reg.</div>
            </td>
            <td class="kpi-cell" style="border-top-color:#d97706;">
                <div class="kpi-lbl">Tardanzas (T)</div>
                <div class="kpi-val" style="color:#b45309;">{tard_tot}</div>
                <div class="kpi-sub">{_fmt_hm_pdf(tard_min)} acumulados en reloj</div>
            </td>
        </tr>
        <tr>
            <td class="kpi-cell" style="border-top-color:#dc2626;">
                <div class="kpi-lbl">Faltas y Desc. Médicos</div>
                <div class="kpi-val" style="color:#b91c1c;">{faltas_tot + dm_tot}</div>
                <div class="kpi-sub">{conteo['F']} Faltas · {dm_tot} DM</div>
            </td>
            <td class="kpi-cell" style="border-top-color:#0891b2;">
                <div class="kpi-lbl">Sobretiempo / Banco Horas</div>
                <div class="kpi-val" style="color:#0e7490;">{_fmt_hm_pdf(st_tot_min)}</div>
                <div class="kpi-sub">Deuda vigente: {_fmt_hm_pdf(deuda_min)}</div>
            </td>
            <td class="kpi-cell" style="border-top-color:#2563eb;">
                <div class="kpi-lbl">Gasto Operativo Total</div>
                <div class="kpi-val" style="color:#1d4ed8;">S/ {total_gasto:,.2f}</div>
                <div class="kpi-sub">Pasajes S/ {total_pasajes:,.2f} · Viát. S/ {total_viaticos:,.2f}</div>
            </td>
        </tr>
    </table>

    <div class="sintesis">
        <div class="sintesis-tit">Síntesis Ejecutiva del Periodo</div>
        <ul>{hallazgos_html}</ul>
    </div>

    {''.join(bloques_html)}

    <div id="footerContent">
        TECHDITO — Informe Gerencial ({_h(_fmt_fecha_pdf(inicio))} al {_h(_fmt_fecha_pdf(fin))}) | Página <pdf:pagenumber> de <pdf:pagecount>
    </div>
</body>
</html>"""

    pdf_buffer = io.BytesIO()
    pisa_status = pisa.CreatePDF(html_texto, dest=pdf_buffer, encoding='utf-8')
    if pisa_status.err:
        return jsonify({'error': 'Hubo un error al generar el PDF internamente'}), 500

    nombre_archivo = f"Informe_Gerencial_{inicio}_al_{fin}.pdf"
    response = make_response(pdf_buffer.getvalue())
    response.headers['Content-Type'] = 'application/pdf'
    response.headers['Content-Disposition'] = f'attachment; filename={nombre_archivo}'
    return response



@app.route('/api/empleados/select', methods=['GET'])
def listar_empleados_select():
    empleados = db.session.query(
        Empleado.id_empleado,
        Empleado.nombres,
        Empleado.apellidos,
        Empleado.dni
    ).order_by(Empleado.apellidos.asc()).all()

    data = []
    for emp in empleados:
        nombre_completo = f"{emp.apellidos or ''} {emp.nombres or ''}".strip()
        data.append({
            'id': emp.id_empleado,
            'nombre': nombre_completo,
            'dni': emp.dni or ''
        })

    return jsonify(data)


def ahora_lima():
    """Hora de Perú sin tzinfo (formato que espera MySQL DATETIME). Usa tu LIMA_TZ."""
    return datetime.now(LIMA_TZ).replace(tzinfo=None)

# --------------------------------------------------------------------------
# 👤 USUARIO ACTUAL (según tu login: session['user_id'] -> tabla usuario)
# --------------------------------------------------------------------------
def obtener_usuario_actual():
    """
    Devuelve {id_usuario, login, nombre, rol, id_empleado} o None si no hay sesión
    o si la cuenta está desactivada / sin acceso web.
    """
    if 'usuario_almacen' in g:
        return g.usuario_almacen
 
    usuario = None
    if SEGURIDAD:
        p = SEGURIDAD["perfil_actual"]()
        if p and p["activo"] and p["permite_web"]:
            usuario = {
                "id_usuario": p["id_usuario"],
                "login": p["user"],
                "nombre": p["nombre"],
                "rol": p["rol_codigo"],
                "id_empleado": p["id_empleado"],
            }
    else:
        id_usuario = session.get('user_id')
        if id_usuario:
            u = Usuario.query.get(id_usuario)
            if u:
                usuario = {
                    "id_usuario": u.id_usuario,
                    "login": u.user,
                    "nombre": session.get('nombre_completo') or u.user,
                    "rol": u.rol,
                    "id_empleado": u.id_empleado,
                }
 
    g.usuario_almacen = usuario
    return usuario
 
 
def id_empleado_actual():
    return (obtener_usuario_actual() or {}).get('id_empleado')
 
 
# --------------------------------------------------------------------------
# 🛡️ DECORADORES
# --------------------------------------------------------------------------
def requiere_login(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not obtener_usuario_actual():
            return jsonify({
                "success": False,
                "message": "Sesión expirada. Inicie sesión nuevamente.",
                "error": "Sesión expirada. Inicie sesión nuevamente."
            }), 401
        return f(*args, **kwargs)
    return wrapper
 
 
def requiere_rol(*roles_permitidos):
    """Uso: @requiere_rol('ADMIN', 'JEFE_ALMACEN')  (colócalo DEBAJO de @app.route)."""
    permitidos = {r.upper() for r in roles_permitidos}
 
    def decorador(f):
        @wraps(f)
        def wrapper(*args, **kwargs):
            usuario = obtener_usuario_actual()
            if not usuario:
                return jsonify({"success": False, "message": "Sesión expirada."}), 401
            if (usuario.get('rol') or '').upper() not in permitidos:
                registrar_bitacora('DENEGADO', 'SEGURIDAD', None,
                                   f"Intento sin permiso a {request.path}")
                db.session.commit()
                return jsonify({"success": False,
                                "message": "No tiene permisos para realizar esta acción."}), 403
            return f(*args, **kwargs)
        return wrapper
    return decorador
 
 
# --------------------------------------------------------------------------
# 📝 HELPERS DE BITÁCORA
# --------------------------------------------------------------------------
def _json_default(valor):
    if isinstance(valor, (datetime, date)):
        return valor.isoformat()
    if isinstance(valor, Decimal):
        return float(valor)
    return str(valor)
 
 
def _normalizar(datos):
    if datos is None:
        return None
    return json.loads(json.dumps(datos, default=_json_default))
 
 
def foto(obj):
    """Copia de todas las columnas de un registro SQLAlchemy (para 'antes' y 'después')."""
    if obj is None:
        return None
    return {attr.key: getattr(obj, attr.key) for attr in sa_inspect(obj).mapper.column_attrs}
 
 
def _ip_cliente():
    ip = request.headers.get('X-Forwarded-For', request.remote_addr or '')
    return ip.split(',')[0].strip()[:45]
 
 
def registrar_bitacora(accion, entidad, id_registro=None, descripcion="", antes=None, despues=None):
    """
    Agrega el registro a la sesión actual (NO hace commit).
    Si se pasan 'antes' y 'despues', guarda solo los campos que cambiaron;
    si no cambió nada, no registra.
    """
    antes_n, despues_n = _normalizar(antes), _normalizar(despues)
 
    if antes_n is not None and despues_n is not None:
        claves = set(antes_n) | set(despues_n)
        cambiados = sorted(k for k in claves if str(antes_n.get(k)) != str(despues_n.get(k)))
        if not cambiados:
            return None
        antes_n = {k: antes_n.get(k) for k in cambiados}
        despues_n = {k: despues_n.get(k) for k in cambiados}
 
    usuario = obtener_usuario_actual() or {}
    registro = BitacoraAlmacen(
        fecha=ahora_lima(),
        id_usuario=usuario.get('id_usuario'),
        usuario_login=usuario.get('login'),
        usuario_nombre=usuario.get('nombre'),
        ip=_ip_cliente(),
        accion=accion,
        entidad=entidad,
        id_registro=str(id_registro) if id_registro is not None else None,
        descripcion=(descripcion or '')[:500],
        datos_antes=json.dumps(antes_n, ensure_ascii=False) if antes_n is not None else None,
        datos_despues=json.dumps(despues_n, ensure_ascii=False) if despues_n is not None else None,
    )
    db.session.add(registro)
    return registro
 
 
def error_interno(e):
    """Rollback + log completo en servidor + mensaje genérico al cliente (no expone SQL)."""
    db.session.rollback()
    app.logger.exception(f"[ALMACEN] Error en {request.path}: {e}")
    msg = "Ocurrió un error interno. Intente nuevamente o contacte al administrador."
    return jsonify({"success": False, "message": msg, "error": msg}), 500
 
 
 
# ==========================================================================
# SECCIÓN C — RUTAS DE CONSULTA (misma lógica que ya tenías + @requiere_login)
# ==========================================================================
 
@app.route('/almacen/api/unidades', methods=['GET'])
@requiere_login
def obtener_unidades():
    try:
        unidades = UnidadMedida.query.order_by(UnidadMedida.nombre_unidad.asc()).all()
        lista_unidades = [{"nombre": u.nombre_unidad} for u in unidades]
        return jsonify(lista_unidades), 200
    except Exception as e:
        return error_interno(e)
 
 
def generar_prefijo_categoria(nombre_cat):
    """Genera prefijo de 3 letras ignorando conectores y manejando colisiones de forma dinámica"""
    texto = nombre_cat.upper().strip()
    texto_limpio = re.sub(r'\b(DE|DEL|EL|LA|LOS|LAS|Y|EN|PARA|CON|POR)\b', '', texto)
    palabras = texto_limpio.split()
 
    if len(palabras) >= 2:
        prefijo = palabras[0][0] + palabras[1][:2]
    elif len(palabras) == 1:
        prefijo = palabras[0][:3]
    else:
        prefijo = "CAT"
 
    prefijo = prefijo.ljust(3, 'X')[:3]
 
    base_prefijo = prefijo[:2]
    int_caracter = 65  # 'A'
    while Categoria.query.filter_by(codigo_prefijo=prefijo).first():
        prefijo = base_prefijo + chr(int_caracter)
        int_caracter += 1
        if int_caracter > 90:
            prefijo = base_prefijo + str(int_caracter)
            break
    return prefijo
 
 
@app.route('/almacen/siguiente-codigo/<int:id_cat>', methods=['GET'])
@requiere_login
def obtener_siguiente_codigo(id_cat):
    categoria = Categoria.query.get(id_cat)
    if not categoria:
        return jsonify({"success": False}), 404
 
    total_productos = Producto.query.filter_by(id_categoria=id_cat).count()
    codigo_final = f"{categoria.codigo_prefijo}-{str(total_productos + 1).zfill(4)}"
    return jsonify({"success": True, "codigo": codigo_final})

 
def _query_kardex_filtrada(tipo, search, fecha_inicio, fecha_fin):
    """Misma consulta para la pantalla y para el Excel del kardex."""
    EmpleadoSolicitante = aliased(Empleado)
    EmpleadoRetorno = aliased(Empleado)
 
    query = MovimientoDetalle.query.join(Producto)
    query = query.outerjoin(Categoria, Producto.id_categoria == Categoria.id_categoria)
    query = query.outerjoin(Entrada, MovimientoDetalle.id_entrada == Entrada.id_entrada)
    query = query.outerjoin(Proveedor, Entrada.id_proveedor == Proveedor.id_proveedor)
    query = query.outerjoin(Salida, MovimientoDetalle.id_salida == Salida.id_salida)
    query = query.outerjoin(EmpleadoSolicitante, Salida.id_empleado_solicitante == EmpleadoSolicitante.id_empleado)
    query = query.outerjoin(EmpleadoRetorno, MovimientoDetalle.id_empleado_recupero == EmpleadoRetorno.id_empleado)
 
    if tipo != 'TODO':
        query = query.filter(MovimientoDetalle.tipo_movimiento == tipo)
 
    if search:
        for palabra in search.split():
            search_term = f"%{palabra}%"
            query = query.filter(or_(
                Producto.codigo_identificador.ilike(search_term),
                Producto.nombre_prod.ilike(search_term),
                Categoria.tipo_categoria.ilike(search_term),
                Proveedor.razon_social.ilike(search_term),
                EmpleadoSolicitante.apellidos.ilike(search_term),
                EmpleadoSolicitante.nombres.ilike(search_term),
                EmpleadoSolicitante.area.ilike(search_term),
                EmpleadoRetorno.apellidos.ilike(search_term),
                EmpleadoRetorno.nombres.ilike(search_term)
            ))
 
    if fecha_inicio and fecha_inicio.strip():
        query = query.filter(or_(
            Entrada.fecha_ingreso >= f"{fecha_inicio} 00:00:00",
            Salida.fecha_salida >= f"{fecha_inicio} 00:00:00"
        ))
 
    if fecha_fin and fecha_fin.strip():
        query = query.filter(or_(
            Entrada.fecha_ingreso <= f"{fecha_fin} 23:59:59",
            Salida.fecha_salida <= f"{fecha_fin} 23:59:59"
        ))
 
    return query.order_by(MovimientoDetalle.id_movimiento.desc())
 
 
def _ultima_entrada_por_producto(ids_productos=None):
    """
    Devuelve {id_producto: fila} con la última entrada de cada producto.
    fila tiene: talla, fecha_factura, nro_factura, nro_guia, razon_social
    """
    sub = db.session.query(
        MovimientoDetalle.id_producto.label('id_producto'),
        func.max(MovimientoDetalle.id_movimiento).label('max_id')
    ).filter(MovimientoDetalle.tipo_movimiento == 'ENTRADA')
 
    if ids_productos is not None:
        if not ids_productos:
            return {}
        sub = sub.filter(MovimientoDetalle.id_producto.in_(list(ids_productos)))
 
    sub = sub.group_by(MovimientoDetalle.id_producto).subquery()
 
    filas = (db.session.query(
                MovimientoDetalle.id_producto,
                MovimientoDetalle.talla,
                Entrada.fecha_factura,
                Entrada.nro_factura,
                Entrada.nro_guia,
                Proveedor.razon_social)
             .join(sub, MovimientoDetalle.id_movimiento == sub.c.max_id)
             .outerjoin(Entrada, MovimientoDetalle.id_entrada == Entrada.id_entrada)
             .outerjoin(Proveedor, Entrada.id_proveedor == Proveedor.id_proveedor)
             .all())
 
    return {f.id_producto: f for f in filas}
 
 
def _fmt_fecha(valor):
    return valor.strftime('%d-%m-%Y') if valor else "-"
 
 
# ==========================================================================
# 📋 LISTAR DATOS (pantalla principal de almacén)
# ==========================================================================
@app.route('/almacen/api/listar-datos', methods=['GET'])
@requiere_login
def api_listar_datos():
    try:
        # ---------- 1. CATÁLOGOS ----------
        categorias = (db.session.query(Categoria.id_categoria, Categoria.tipo_categoria, Categoria.codigo_prefijo)
                      .order_by(Categoria.tipo_categoria.asc()).all())
        nombre_categoria = {c.id_categoria: c.tipo_categoria for c in categorias}
 
        proveedores = (db.session.query(Proveedor.id_proveedor, Proveedor.ruc, Proveedor.razon_social,
                                         Proveedor.nombre_comercial, Proveedor.celular, Proveedor.correo,
                                         Proveedor.direccion, Proveedor.estado)
                       .order_by(Proveedor.razon_social.asc()).all())
 
        empleados = (db.session.query(Empleado.id_empleado, Empleado.expr_nombre_completo().label('nombres'), Empleado.area)
                     .filter(Empleado.estado.in_(['ACTIVO', 'CESADO']))
                     .order_by(Empleado.expr_nombre_completo().asc()).all())
 
        # ---------- 2. PRODUCTOS + ÚLTIMO PROVEEDOR (2 consultas en total) ----------
        ultimas_entradas_prod = _ultima_entrada_por_producto()
 
        productos = (db.session.query(Producto.id_producto, Producto.id_categoria, Producto.codigo_identificador,
                                      Producto.nombre_prod, Producto.unidad_medida, Producto.precio_igv, Producto.stock)
                     .order_by(Producto.nombre_prod.asc()).all())
 
        lista_productos = []
        for p in productos:
            ult = ultimas_entradas_prod.get(p.id_producto)
            lista_productos.append({
                "id_producto": p.id_producto,
                "id_categoria": p.id_categoria,
                "codigo": p.codigo_identificador,
                "nombre": p.nombre_prod,
                "unidad": p.unidad_medida,
                "precio_igv": float(p.precio_igv or 0),
                "stock": float(p.stock or 0),
                "categoria_nombre": nombre_categoria.get(p.id_categoria, "-"),
                "ultimo_proveedor": (ult.razon_social if ult and ult.razon_social else "-"),
                "en_inventario": True
            })
 
        # ---------- 3. LOTES VIVOS: UNA consulta para inventario físico Y para salidas ----------
        lotes = (db.session.query(
                    MovimientoDetalle.id_movimiento,
                    MovimientoDetalle.id_producto,
                    MovimientoDetalle.talla,
                    MovimientoDetalle.precio_unitario,
                    MovimientoDetalle.stock_restante,
                    Producto.codigo_identificador,
                    Producto.nombre_prod,
                    Producto.unidad_medida,
                    Producto.precio_igv,
                    Producto.id_categoria,
                    Entrada.fecha_ingreso,
                    Proveedor.razon_social)
                 .join(Producto, MovimientoDetalle.id_producto == Producto.id_producto)
                 .outerjoin(Entrada, MovimientoDetalle.id_entrada == Entrada.id_entrada)
                 .outerjoin(Proveedor, Entrada.id_proveedor == Proveedor.id_proveedor)
                 .filter(MovimientoDetalle.tipo_movimiento == 'ENTRADA',
                         MovimientoDetalle.estado == 'ACTIVO',
                         MovimientoDetalle.stock_restante > 0)
                 .order_by(MovimientoDetalle.id_movimiento.asc())
                 .all())
 
        def _clave(l):
            talla = l.talla if l.talla else "-"
            prov = l.razon_social or "-"
            precio = float(l.precio_unitario or l.precio_igv or 0)
            return (l.id_producto, talla, prov, precio), talla, prov, precio
 
        # 3a. Inventario físico (del más nuevo al más antiguo, igual que antes)
        inventario_agrupado = {}
        for l in reversed(lotes):
            clave, talla, prov, precio = _clave(l)
            grupo = inventario_agrupado.get(clave)
            if grupo is None:
                inventario_agrupado[clave] = {
                    "codigo": l.codigo_identificador,
                    "nombre": l.nombre_prod,
                    "talla": talla,
                    "categoria": nombre_categoria.get(l.id_categoria, "-"),
                    "unidad": l.unidad_medida,
                    "precio_igv": precio,
                    "cantidad": float(l.stock_restante or 0),
                    "fecha_ingreso": _fmt_fecha(l.fecha_ingreso),
                    "proveedor": prov,
                    "ids_agrupados": [l.id_movimiento]
                }
            else:
                grupo["cantidad"] += float(l.stock_restante or 0)
                grupo["ids_agrupados"].append(l.id_movimiento)
 
        # 3b. Últimos conteos físicos: UNA consulta (antes era 1 LIKE por grupo)
        conteos = {}
        ids_prod_vivos = {l.id_producto for l in lotes}
        if ids_prod_vivos:
            auditorias = (db.session.query(InventarioAuditoria.observaciones, InventarioAuditoria.conteo_fisico)
                          .filter(InventarioAuditoria.id_producto.in_(list(ids_prod_vivos)),
                                  InventarioAuditoria.observaciones.like('%Lotes IDs:%'))
                          .order_by(InventarioAuditoria.id_auditoria.asc())
                          .all())
            for a in auditorias:
                ids_txt = a.observaciones.split('Lotes IDs:', 1)[1].strip().rstrip(')').strip()
                conteos[ids_txt] = float(a.conteo_fisico)  # al ir en orden, el último conteo gana
 
        lista_inventario = []
        for val in inventario_agrupado.values():
            ids = val.pop("ids_agrupados")
            val["id_movimiento"] = "_".join(map(str, ids))
            val["conteo_fisico"] = conteos.get(", ".join(map(str, ids)), "")
            lista_inventario.append(val)
 
        # 3c. Lotes disponibles para salidas (FIFO: del más antiguo al más nuevo)
        salidas_agrupadas = {}
        for l in lotes:
            clave, talla, prov, precio = _clave(l)
            grupo = salidas_agrupadas.get(clave)
            if grupo is None:
                salidas_agrupadas[clave] = {
                    "id_producto": l.id_producto,
                    "codigo": l.codigo_identificador,
                    "nombre": l.nombre_prod,
                    "talla": talla,
                    "proveedor": prov,
                    "fecha_ingreso": _fmt_fecha(l.fecha_ingreso),
                    "stock_restante": float(l.stock_restante or 0),
                    "precio": precio,
                    "ids_agrupados": [l.id_movimiento]
                }
            else:
                grupo["stock_restante"] += float(l.stock_restante or 0)
                grupo["ids_agrupados"].append(l.id_movimiento)
 
        lista_lotes_salida = []
        for val in salidas_agrupadas.values():
            val["id_lote"] = "_".join(map(str, val.pop("ids_agrupados")))
            lista_lotes_salida.append(val)
 
        # ---------- 4. ÚLTIMAS 100 ENTRADAS (1 consulta con todo unido) ----------
        EmpRecupero = aliased(Empleado)
        ultimas_entradas = (db.session.query(
                                MovimientoDetalle.id_movimiento,
                                MovimientoDetalle.talla,
                                MovimientoDetalle.cantidad,
                                MovimientoDetalle.precio_unitario,
                                MovimientoDetalle.observaciones,
                                Producto.codigo_identificador,
                                Producto.nombre_prod,
                                Producto.precio_igv,
                                Entrada.fecha_factura,
                                Entrada.fecha_ingreso,
                                Entrada.nro_factura,
                                Entrada.nro_guia,
                                Proveedor.razon_social,
                                expr_nombre_empleado(EmpRecupero).label('recupero_nombres'))
                            .join(Producto, MovimientoDetalle.id_producto == Producto.id_producto)
                            .join(Entrada, MovimientoDetalle.id_entrada == Entrada.id_entrada)
                            .outerjoin(Proveedor, Entrada.id_proveedor == Proveedor.id_proveedor)
                            .outerjoin(EmpRecupero, MovimientoDetalle.id_empleado_recupero == EmpRecupero.id_empleado)
                            .filter(MovimientoDetalle.tipo_movimiento == 'ENTRADA')
                            .order_by(MovimientoDetalle.id_movimiento.desc())
                            .limit(100).all())
 
        # ---------- 5. ÚLTIMAS 100 SALIDAS (1 consulta con todo unido) ----------
        ultimas_salidas = (db.session.query(
                               MovimientoDetalle.id_movimiento,
                               MovimientoDetalle.talla,
                               MovimientoDetalle.cantidad,
                               MovimientoDetalle.observaciones,
                               Producto.codigo_identificador,
                               Producto.nombre_prod,
                               Salida.fecha_salida,
                               Empleado.expr_nombre_completo().label('nombres'),
                               Empleado.area)
                           .join(Producto, MovimientoDetalle.id_producto == Producto.id_producto)
                           .outerjoin(Salida, MovimientoDetalle.id_salida == Salida.id_salida)
                           .outerjoin(Empleado, Salida.id_empleado_solicitante == Empleado.id_empleado)
                           .filter(MovimientoDetalle.tipo_movimiento == 'SALIDA')
                           .order_by(MovimientoDetalle.id_movimiento.desc())
                           .limit(100).all())
 
        # ---------- 6. RESPUESTA (mismas claves que antes) ----------
        data = {
            "categorias": [{
                "id": c.id_categoria,
                "texto_select": f"{c.tipo_categoria} ({c.codigo_prefijo})",
                "nombre": c.tipo_categoria
            } for c in categorias],
 
            "productos": lista_productos,
 
            "proveedores": [{
                "id_proveedor": pr.id_proveedor,
                "ruc": pr.ruc,
                "razon_social": pr.razon_social,
                "nombre_comercial": pr.nombre_comercial or "",
                "celular": pr.celular or "",
                "correo": pr.correo or "",
                "direccion": pr.direccion or "",
                "estado": pr.estado
            } for pr in proveedores],
 
            "inventario_fisico": lista_inventario,
 
            "entradas": [{
                "id_mov": e.id_movimiento,
                "fecha_fac": _fmt_fecha(e.fecha_factura),
                "fecha_ing": _fmt_fecha(e.fecha_ingreso),
                "factura": e.nro_factura,
                "guia": e.nro_guia or "-",
                "codigo": e.codigo_identificador,
                "producto": e.nombre_prod,
                "talla": e.talla if e.talla else "-",
                "empleado_recupero": e.recupero_nombres or "-",
                "cantidad": float(e.cantidad),
                "precio": float(e.precio_unitario or e.precio_igv or 0),
                "proveedor": e.razon_social or "-",
                "obs": e.observaciones if e.observaciones else "-"
            } for e in ultimas_entradas],
 
            "empleados": [{
                "id_empleado": emp.id_empleado,
                "nombres": emp.nombres or "SIN NOMBRE",
                "area": emp.area or ""
            } for emp in empleados],
 
            "salidas": [{
                "id_mov": s.id_movimiento,
                "fecha_salida": _fmt_fecha(s.fecha_salida),
                "cantidad": float(s.cantidad),
                "codigo": s.codigo_identificador,
                "producto": s.nombre_prod,
                "talla": s.talla if s.talla else "-",
                "empleado": s.nombres or "-",
                "area": s.area or "-",
                "obs": s.observaciones if s.observaciones else "-"
            } for s in ultimas_salidas],
 
            "lotes_disponibles": lista_lotes_salida
        }
        return jsonify(data)
    except Exception as e:
        return error_interno(e)
 
 
# ==========================================================================
# 📚 HISTÓRICO KARDEX
# ==========================================================================
def _kardex_filas(tipo, search, fecha_inicio, fecha_fin, page=None, limit=None):
    """
    Devuelve (lista_de_diccionarios, total).
    - Todo en 1 consulta con JOINs (antes: 1 consulta extra por cada fila).
    - La factura/guía/talla de una SALIDA se toman de su LOTE DE ORIGEN real
      (id_lote_origen). Solo si es una salida antigua sin lote, se usa la
      última entrada del producto, como hacía la versión anterior.
    """
    EmpSolicitante = aliased(Empleado)
    EmpRetorno = aliased(Empleado)
    LoteOrigen = aliased(MovimientoDetalle)
    EntradaOrigen = aliased(Entrada)
 
    q = (db.session.query(
            MovimientoDetalle.id_movimiento,
            MovimientoDetalle.tipo_movimiento,
            MovimientoDetalle.id_producto,
            MovimientoDetalle.talla,
            MovimientoDetalle.cantidad,
            MovimientoDetalle.stock_historico,
            MovimientoDetalle.observaciones,
            MovimientoDetalle.precio_unitario,
            MovimientoDetalle.id_lote_origen,
            Producto.codigo_identificador,
            Producto.nombre_prod,
            Producto.unidad_medida,
            Producto.stock.label('stock_producto'),
            Categoria.tipo_categoria,
            Entrada.fecha_ingreso,
            Entrada.fecha_factura,
            Entrada.nro_factura,
            Entrada.nro_guia,
            Proveedor.razon_social,
            Salida.fecha_salida,
            expr_nombre_empleado(EmpSolicitante).label('sol_nombres'),
            EmpSolicitante.area.label('sol_area'),
            EmpSolicitante.cargo.label('sol_cargo'),
            expr_nombre_empleado(EmpRetorno).label('ret_nombres'),
            LoteOrigen.talla.label('ori_talla'),
            EntradaOrigen.fecha_factura.label('ori_fecha_factura'),
            EntradaOrigen.nro_factura.label('ori_factura'),
            EntradaOrigen.nro_guia.label('ori_guia'))
         .select_from(MovimientoDetalle)
         .join(Producto, MovimientoDetalle.id_producto == Producto.id_producto)
         .outerjoin(Categoria, Producto.id_categoria == Categoria.id_categoria)
         .outerjoin(Entrada, MovimientoDetalle.id_entrada == Entrada.id_entrada)
         .outerjoin(Proveedor, Entrada.id_proveedor == Proveedor.id_proveedor)
         .outerjoin(Salida, MovimientoDetalle.id_salida == Salida.id_salida)
         .outerjoin(EmpSolicitante, Salida.id_empleado_solicitante == EmpSolicitante.id_empleado)
         .outerjoin(EmpRetorno, MovimientoDetalle.id_empleado_recupero == EmpRetorno.id_empleado)
         .outerjoin(LoteOrigen, MovimientoDetalle.id_lote_origen == LoteOrigen.id_movimiento)
         .outerjoin(EntradaOrigen, LoteOrigen.id_entrada == EntradaOrigen.id_entrada))
 
    # ----- Filtros (idénticos a la versión anterior) -----
    if tipo != 'TODO':
        q = q.filter(MovimientoDetalle.tipo_movimiento == tipo)
 
    if search:
        for palabra in search.split():
            t = f"%{palabra}%"
            q = q.filter(or_(
                Producto.codigo_identificador.ilike(t),
                Producto.nombre_prod.ilike(t),
                Categoria.tipo_categoria.ilike(t),
                Proveedor.razon_social.ilike(t),
                EmpSolicitante.apellidos.ilike(t),
                EmpSolicitante.nombres.ilike(t),
                EmpSolicitante.area.ilike(t),
                EmpRetorno.apellidos.ilike(t),
                EmpRetorno.nombres.ilike(t)
            ))
 
    if fecha_inicio and fecha_inicio.strip():
        q = q.filter(or_(Entrada.fecha_ingreso >= f"{fecha_inicio} 00:00:00",
                         Salida.fecha_salida >= f"{fecha_inicio} 00:00:00"))
    if fecha_fin and fecha_fin.strip():
        q = q.filter(or_(Entrada.fecha_ingreso <= f"{fecha_fin} 23:59:59",
                         Salida.fecha_salida <= f"{fecha_fin} 23:59:59"))
 
    # ----- Paginación opcional -----
    total = None
    if page and limit:
        total = q.count()
        q = q.order_by(MovimientoDetalle.id_movimiento.desc()).offset((page - 1) * limit).limit(limit)
    else:
        q = q.order_by(MovimientoDetalle.id_movimiento.desc())
 
    filas = q.all()
    if total is None:
        total = len(filas)
 
    # ----- Salidas antiguas sin lote de origen: 1 sola consulta de respaldo -----
    ids_sin_lote = {f.id_producto for f in filas if f.tipo_movimiento == 'SALIDA' and not f.id_lote_origen}
    respaldo = _ultima_entrada_por_producto(ids_sin_lote) if ids_sin_lote else {}
 
    lista = []
    for m in filas:
        es_entrada = m.tipo_movimiento == 'ENTRADA'
 
        if es_entrada:
            fecha = m.fecha_ingreso
            talla = m.talla
            f_fac = _fmt_fecha(m.fecha_factura)
            doc_ref = m.nro_factura or "-"
            guia = m.nro_guia or "-"
            prov = m.razon_social or "-"
            emp_retorno = m.ret_nombres or "-"
            emp = area = cargo = "-"
        else:
            fecha = m.fecha_salida
            if m.id_lote_origen:
                talla = m.talla or m.ori_talla
                f_fac = _fmt_fecha(m.ori_fecha_factura)
                doc_ref = m.ori_factura or "-"
                guia = m.ori_guia or "-"
            else:
                r = respaldo.get(m.id_producto)
                talla = m.talla or (r.talla if r else None)
                f_fac = _fmt_fecha(r.fecha_factura) if r else "-"
                doc_ref = (r.nro_factura if r else None) or "-"
                guia = (r.nro_guia if r else None) or "-"
            prov = "-"
            emp_retorno = "-"
            emp = m.sol_nombres or "-"
            area = m.sol_area or "-"
            cargo = m.sol_cargo or "-"
 
        stock_mostrar = m.stock_historico if m.stock_historico is not None else m.stock_producto
 
        lista.append({
            "id_mov": m.id_movimiento,
            "fecha": _fmt_fecha(fecha),
            "tipo": m.tipo_movimiento,
            "codigo": m.codigo_identificador,
            "producto": m.nombre_prod,
            "talla": talla if talla else "-",
            "unidad": m.unidad_medida or "-",
            "categoria": m.tipo_categoria or "-",
            "cantidad": float(m.cantidad),
            "stock_actual": float(stock_mostrar or 0),
            "proveedor": prov,
            "empleado_recupero": emp_retorno,
            "empleado": emp,
            "area": area,
            "cargo": cargo,
            "documento": doc_ref,
            "fecha_factura": f_fac,
            "guia": guia,
            "obs": m.observaciones if m.observaciones else "-",
            "precio": float(m.precio_unitario) if m.precio_unitario else 0.0
        })
 
    return lista, total
 
 
@app.route('/almacen/api/historico-kardex', methods=['GET'])
@requiere_login
def api_historico_kardex():
    """
    Sin cambios en el frontend: devuelve TODO igual que antes.
    Para paginar en el servidor (recomendado cuando haya miles de movimientos),
    el JS debe enviar  paginado=1&page=N&limit=50  y usar  total / pages.
    """
    try:
        tipo = request.args.get('tipo', 'TODO', type=str)
        search = request.args.get('search', '', type=str)
        fecha_inicio = request.args.get('fecha_inicio', '', type=str)
        fecha_fin = request.args.get('fecha_fin', '', type=str)
 
        paginado = request.args.get('paginado', '0') == '1'
        page = max(request.args.get('page', 1, type=int), 1) if paginado else None
        limit = min(max(request.args.get('limit', 50, type=int), 1), 500) if paginado else None
 
        lista, total = _kardex_filas(tipo, search, fecha_inicio, fecha_fin, page, limit)
 
        respuesta = {"success": True, "data": lista}
        if paginado:
            respuesta.update({
                "page": page,
                "limit": limit,
                "total": total,
                "pages": (total + limit - 1) // limit
            })
        return jsonify(respuesta)
 
    except Exception as e:
        return error_interno(e)
 
 
@app.route('/almacen/api/exportar-excel-kardex', methods=['GET'])
@requiere_login
def exportar_excel_kardex():
    tipo = request.args.get('tipo', 'TODO', type=str)
    search = request.args.get('search', '', type=str)
    fecha_inicio = request.args.get('fecha_inicio', '', type=str)
    fecha_fin = request.args.get('fecha_fin', '', type=str)
 
    movimientos = _query_kardex_filtrada(tipo, search, fecha_inicio, fecha_fin).all()
 
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Histórico de Movimientos"
 
    header_fill = PatternFill(start_color="0EA5E9", end_color="0EA5E9", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)
    align_center = Alignment(horizontal="center", vertical="center")
    align_left = Alignment(horizontal="left", vertical="center")
    border_thin = Border(left=Side(style='thin'), right=Side(style='thin'), top=Side(style='thin'), bottom=Side(style='thin'))
 
    headers = [
        "Fecha", "Tipo", "Cód. Producto", "Nombre Producto", "Talla", "Unidad", "Categoría",
        "Cantidad", "Stock Final", "Proveedor (Compras)", "Empleado (Retorno)", "Empleado Solicitante",
        "Área", "Cargo", "Doc. Referencia", "Fecha Factura", "Guía", "Observación"
    ]
    ws.append(headers)
    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = align_center
        cell.border = border_thin
 
    for m in movimientos:
        es_entrada = m.tipo_movimiento == 'ENTRADA'
        talla_val = m.talla
 
        if es_entrada:
            fecha = m.entrada_rel.fecha_ingreso.strftime('%d-%m-%Y') if m.entrada_rel and m.entrada_rel.fecha_ingreso else "-"
            prov = m.entrada_rel.proveedor.razon_social if m.entrada_rel and m.entrada_rel.proveedor else "-"
            doc = m.entrada_rel.nro_factura or "-"
            f_fac = m.entrada_rel.fecha_factura.strftime('%d-%m-%Y') if m.entrada_rel and m.entrada_rel.fecha_factura else "-"
            guia = m.entrada_rel.nro_guia or "-"
            obs = m.entrada_rel.obs_entrada or "-"
            emp_rec_obj = Empleado.query.get(m.id_empleado_recupero) if m.id_empleado_recupero else None
            emp_retorno = emp_rec_obj.nombre_completo if emp_rec_obj else "-"
            emp, area, cargo = "-", "-", "-"
            cantidad_str = f"+{m.cantidad}"
            cant_color = "16A34A"
        else:
            fecha = m.salida_rel.fecha_salida.strftime('%d-%m-%Y') if m.salida_rel and m.salida_rel.fecha_salida else "-"
            ultima_entrada = MovimientoDetalle.query.filter_by(id_producto=m.id_producto, tipo_movimiento='ENTRADA').order_by(MovimientoDetalle.id_movimiento.desc()).first()
            if not talla_val and ultima_entrada and ultima_entrada.talla:
                talla_val = ultima_entrada.talla
 
            f_fac = ultima_entrada.entrada_rel.fecha_factura.strftime('%d-%m-%Y') if (ultima_entrada and ultima_entrada.entrada_rel.fecha_factura) else "-"
            doc = ultima_entrada.entrada_rel.nro_factura if ultima_entrada else "-"
            guia = ultima_entrada.entrada_rel.nro_guia if ultima_entrada else "-"
            emp = m.salida_rel.empleado.nombre_completo if m.salida_rel and m.salida_rel.empleado else "-"
            area = m.salida_rel.empleado.area if m.salida_rel and m.salida_rel.empleado else "-"
            cargo = m.salida_rel.empleado.cargo if m.salida_rel and m.salida_rel.empleado else "-"
            obs = m.salida_rel.obs_salida or "-"
            prov = "-"
            emp_retorno = "-"
            cantidad_str = f"-{m.cantidad}"
            cant_color = "EF4444"
 
        talla_mostrar = talla_val if talla_val else "-"
        stock_kardex = float(m.stock_historico if m.stock_historico is not None else m.producto_rel.stock)
 
        row_data = [
            fecha, m.tipo_movimiento, m.producto_rel.codigo_identificador,
            m.producto_rel.nombre_prod, talla_mostrar, m.producto_rel.unidad_medida,
            m.producto_rel.categoria.tipo_categoria, cantidad_str, stock_kardex,
            prov, emp_retorno, emp, area, cargo, doc, f_fac, guia, obs
        ]
        ws.append(row_data)
 
        current_row = ws[ws.max_row]
        for idx, cell in enumerate(current_row):
            cell.border = border_thin
            cell.alignment = align_left if idx in [3, 9, 10, 11, 17] else align_center
            if idx == 7:
                cell.font = Font(color=cant_color, bold=True)
 
    column_widths = {
        'A': 12, 'B': 12, 'C': 15, 'D': 40, 'E': 10, 'F': 10, 'G': 18,
        'H': 12, 'I': 12, 'J': 35, 'K': 35, 'L': 35, 'M': 20,
        'N': 20, 'O': 18, 'P': 15, 'Q': 18, 'R': 40
    }
    for col, width in column_widths.items():
        ws.column_dimensions[col].width = width
 
    output = BytesIO()
    wb.save(output)
    output.seek(0)
 
    # 📝 Registrar quién descargó el reporte
    try:
        registrar_bitacora('EXPORTAR', 'KARDEX', None,
                           f"Exportó kardex ({len(movimientos)} filas | tipo={tipo} | búsqueda='{search}' | "
                           f"{fecha_inicio or '...'} a {fecha_fin or '...'})")
        db.session.commit()
    except Exception:
        db.session.rollback()
 
    return send_file(
        output,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        as_attachment=True,
        download_name="Reporte_Kardex.xlsx"
    )
 
 
@app.route('/almacen/api/exportar-excel-inventario', methods=['GET'])
@requiere_login
def exportar_excel_inventario():
    search = request.args.get('search', '', type=str).strip().upper()
    palabras_busqueda = search.split() if search else []
 
    movimientos = MovimientoDetalle.query.filter(
        MovimientoDetalle.tipo_movimiento == 'ENTRADA',
        MovimientoDetalle.stock_restante > 0,
        MovimientoDetalle.estado == 'ACTIVO'
    ).order_by(MovimientoDetalle.id_movimiento.desc()).all()
 
    inventario_agrupado = {}
    for m in movimientos:
        id_prod = m.id_producto
        talla_str = m.talla if m.talla else "-"
        prov_nombre = m.entrada_rel.proveedor.razon_social if (m.entrada_rel and m.entrada_rel.proveedor) else "-"
        precio_val = float(m.precio_unitario or m.producto_rel.precio_igv or 0.00)
        clave = (id_prod, talla_str, prov_nombre, precio_val)
 
        if clave not in inventario_agrupado:
            inventario_agrupado[clave] = {
                "codigo": m.producto_rel.codigo_identificador or "-",
                "nombre": m.producto_rel.nombre_prod or "-",
                "talla": talla_str,
                "proveedor": prov_nombre,
                "categoria": m.producto_rel.categoria.tipo_categoria or "-",
                "unidad": m.producto_rel.unidad_medida or "-",
                "stock": float(m.stock_restante or 0),
                "precio": precio_val,
                "fecha_ingreso": m.entrada_rel.fecha_ingreso.strftime('%d-%m-%Y') if m.entrada_rel and m.entrada_rel.fecha_ingreso else "-",
                "ids_agrupados": [m.id_movimiento]
            }
        else:
            inventario_agrupado[clave]["stock"] += float(m.stock_restante or 0)
            inventario_agrupado[clave]["ids_agrupados"].append(m.id_movimiento)
 
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Inventario Físico"
 
    header_fill = PatternFill(start_color="0EA5E9", end_color="0EA5E9", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)
    align_center = Alignment(horizontal="center", vertical="center")
    align_left = Alignment(horizontal="left", vertical="center")
    border_thin = Border(left=Side(style='thin'), right=Side(style='thin'), top=Side(style='thin'), bottom=Side(style='thin'))
 
    headers = [
        "Fecha Ingreso", "Cód. Identificador", "Nombre Producto", "Talla", "Proveedor",
        "Categoría", "Unidad", "Stock", "Precio (S/)", "Total (S/)",
        "Conteo Físico", "Diferencia"
    ]
    ws.append(headers)
    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = align_center
        cell.border = border_thin
 
    suma_precio = 0
    suma_total = 0
    filas_exportadas = 0
 
    for val in inventario_agrupado.values():
        if palabras_busqueda:
            fila_texto = f"{val['fecha_ingreso']} {val['codigo']} {val['nombre']} {val['talla']} {val['proveedor']} {val['categoria']}".upper()
            if not all(palabra in fila_texto for palabra in palabras_busqueda):
                continue
 
        texto_busqueda = f"%Lotes IDs: {', '.join(map(str, val['ids_agrupados']))}%"
        ultimo_conteo = InventarioAuditoria.query.filter(
            InventarioAuditoria.observaciones.like(texto_busqueda)
        ).order_by(InventarioAuditoria.id_auditoria.desc()).first()
 
        conteo_val = float(ultimo_conteo.conteo_fisico) if ultimo_conteo else ""
        stock_fila = val["stock"]
        precio_fila = val["precio"]
        total_fila = stock_fila * precio_fila
        diferencia = (conteo_val - stock_fila) if conteo_val != "" else ""
 
        suma_precio += precio_fila
        suma_total += total_fila
        filas_exportadas += 1
 
        dif_str = ""
        dif_color = "475569"
        if diferencia != "":
            dif_str = f"+{diferencia}" if diferencia >= 0 else str(diferencia)
            if diferencia > 0:
                dif_color = "10B981"
            elif diferencia < 0:
                dif_color = "EF4444"
 
        row_data = [
            val["fecha_ingreso"], val["codigo"], val["nombre"], val["talla"],
            val["proveedor"], val["categoria"], val["unidad"], stock_fila,
            precio_fila, total_fila, conteo_val, dif_str
        ]
        ws.append(row_data)
 
        current_row = ws[ws.max_row]
        for idx, cell in enumerate(current_row):
            cell.border = border_thin
            cell.alignment = align_left if idx in [2, 4] else align_center
            if idx in [8, 9]:
                cell.number_format = '"S/" #,##0.00'
            if idx == 11 and dif_str != "":
                cell.font = Font(color=dif_color, bold=True)
 
    ws.append(["", "", "", "", "", "", "", "TOTALES:", suma_precio, suma_total, "", ""])
    last_row = ws[ws.max_row]
    last_row[7].font = Font(bold=True)
    last_row[7].alignment = Alignment(horizontal="right")
    for idx in [8, 9]:
        last_row[idx].font = Font(color="0369A1", bold=True)
        last_row[idx].number_format = '"S/" #,##0.00'
        last_row[idx].border = border_thin
        last_row[idx].alignment = align_center
 
    column_widths = {
        'A': 15, 'B': 15, 'C': 40, 'D': 10, 'E': 35, 'F': 20,
        'G': 10, 'H': 10, 'I': 15, 'J': 15, 'K': 15, 'L': 15
    }
    for col, width in column_widths.items():
        ws.column_dimensions[col].width = width
 
    output = BytesIO()
    wb.save(output)
    output.seek(0)
 
    # 📝 Registrar quién descargó el reporte
    try:
        registrar_bitacora('EXPORTAR', 'INVENTARIO', None,
                           f"Exportó inventario físico ({filas_exportadas} filas | búsqueda='{search}')")
        db.session.commit()
    except Exception:
        db.session.rollback()
 
    return send_file(
        output,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        as_attachment=True,
        download_name="Reporte_Inventario_Fisico_Agrupado.xlsx"
    )
 
 
# ==========================================================================
# SECCIÓN B — RUTAS DE ESCRITURA CON AUDITORÍA (reemplazan a las actuales)
# ==========================================================================
 
# ------------------------------ PROVEEDORES ------------------------------
@app.route('/almacen/eliminar-proveedor', methods=['POST'])
@requiere_login
def eliminar_proveedor():
    try:
        data = request.get_json() or {}
        proveedor = Proveedor.query.get(data.get('id_proveedor'))
        if not proveedor:
            return jsonify({'error': 'Proveedor no encontrado'}), 404
 
        antes = {'estado': proveedor.estado}
        proveedor.estado = 'INACTIVO'
        registrar_bitacora('INACTIVAR', 'PROVEEDOR', proveedor.id_proveedor,
                           f"Inactivó al proveedor {proveedor.razon_social} (RUC {proveedor.ruc})",
                           antes=antes, despues={'estado': 'INACTIVO'})
        db.session.commit()
        return jsonify({'mensaje': 'Proveedor inactivado correctamente'})
    except Exception as e:
        return error_interno(e)
 
 
@app.route('/almacen/reactivar-proveedor', methods=['POST'])
@requiere_login
def reactivar_proveedor():
    try:
        data = request.get_json() or {}
        proveedor = Proveedor.query.get(data.get('id_proveedor'))
        if not proveedor:
            return jsonify({'error': 'Proveedor no encontrado'}), 404
 
        antes = {'estado': proveedor.estado}
        proveedor.estado = 'ACTIVO'
        registrar_bitacora('REACTIVAR', 'PROVEEDOR', proveedor.id_proveedor,
                           f"Reactivó al proveedor {proveedor.razon_social} (RUC {proveedor.ruc})",
                           antes=antes, despues={'estado': 'ACTIVO'})
        db.session.commit()
        return jsonify({'mensaje': 'Proveedor reactivado correctamente'})
    except Exception as e:
        return error_interno(e)
 
 
@app.route('/almacen/crear-proveedor', methods=['POST'])
@requiere_login
def crear_proveedor():
    try:
        data = request.get_json() or {}
        ruc_prov = (data.get('ruc') or '').strip()
        razon_social = (data.get('razon_social') or '').strip().upper()
 
        if not ruc_prov or not razon_social:
            return jsonify({"success": False, "message": "RUC y Razón Social son obligatorios."}), 400
 
        if Proveedor.query.filter_by(ruc=ruc_prov).first():
            return jsonify({"success": False, "message": f"El proveedor con RUC {ruc_prov} ya está registrado."}), 400
 
        nuevo_prov = Proveedor(
            ruc=ruc_prov,
            razon_social=razon_social,
            nombre_comercial=(data.get('nombre_comercial') or '').strip().upper() or None,
            celular=data.get('celular'),
            correo=data.get('correo'),
            direccion=data.get('direccion')
        )
        db.session.add(nuevo_prov)
        db.session.flush()  # obtener id_proveedor
 
        registrar_bitacora('CREAR', 'PROVEEDOR', nuevo_prov.id_proveedor,
                           f"Registró al proveedor {razon_social} (RUC {ruc_prov})",
                           despues=foto(nuevo_prov))
        db.session.commit()
        return jsonify({"success": True})
    except Exception as e:
        return error_interno(e)
 
 
@app.route('/almacen/editar-proveedor', methods=['POST'])
@requiere_login
def editar_proveedor():
    try:
        data = request.get_json() or {}
        id_prov = data.get('id_proveedor')
        ruc = (data.get('ruc') or '').strip()
        razon_social = (data.get('razon_social') or '').strip().upper()
 
        if not all([id_prov, ruc, razon_social]):
            return jsonify({"success": False, "message": "Faltan datos obligatorios (RUC o Razón Social)."}), 400
 
        prov_existente = Proveedor.query.filter(Proveedor.ruc == ruc, Proveedor.id_proveedor != id_prov).first()
        if prov_existente:
            return jsonify({"success": False, "message": f"¡Alerta! El RUC '{ruc}' ya pertenece a otro proveedor."}), 400
 
        proveedor = Proveedor.query.get(id_prov)
        if not proveedor:
            return jsonify({"success": False, "message": "Proveedor no encontrado."}), 404
 
        antes = foto(proveedor)
 
        proveedor.ruc = ruc
        proveedor.razon_social = razon_social
        proveedor.nombre_comercial = (data.get('nombre_comercial') or '').strip().upper() or None
        proveedor.celular = data.get('celular')
        proveedor.correo = data.get('correo')
        proveedor.direccion = data.get('direccion')
 
        registrar_bitacora('EDITAR', 'PROVEEDOR', proveedor.id_proveedor,
                           f"Editó al proveedor {razon_social} (RUC {ruc})",
                           antes=antes, despues=foto(proveedor))
        db.session.commit()
        return jsonify({"success": True})
    except Exception as e:
        return error_interno(e)
 
 
# ------------------------------ UNIDADES ------------------------------
@app.route('/almacen/api/unidades', methods=['POST'])
@requiere_login
def agregar_unidad():
    try:
        data = request.get_json() or {}
        nombre = (data.get('nombre') or '').strip().upper()
 
        if not nombre:
            return jsonify({'error': 'Nombre inválido'}), 400
 
        if UnidadMedida.query.filter_by(nombre_unidad=nombre).first():
            return jsonify({'error': 'La unidad ya existe'}), 400
 
        nueva_unidad = UnidadMedida(nombre_unidad=nombre)
        db.session.add(nueva_unidad)
        db.session.flush()
 
        registrar_bitacora('CREAR', 'UNIDAD', nombre,
                           f"Creó la unidad de medida {nombre}",
                           despues=foto(nueva_unidad))
        db.session.commit()
        return jsonify({'mensaje': 'Unidad guardada', 'unidad': nombre}), 201
    except Exception as e:
        return error_interno(e)


def _siguiente_codigo(prefijo):
    codigos = (db.session.query(Producto.codigo_identificador)
               .filter(Producto.codigo_identificador.like(f"{prefijo}-%")).all())
    mayor = 0
    for (cod,) in codigos:
        try:
            mayor = max(mayor, int(cod.rsplit('-', 1)[1]))
        except (ValueError, IndexError):
            continue
    return f"{prefijo}-{mayor + 1:04d}"

 
# ------------------------------ CATEGORÍAS ------------------------------
@app.route('/almacen/crear-categoria', methods=['POST'])
@requiere_login
def crear_categoria():
    try:
        data = request.get_json() or {}
        nombre = (data.get('tipo_categoria') or '').strip().upper()
 
        if not nombre:
            return jsonify({"success": False, "message": "El nombre de categoría es requerido"}), 400
 
        cat_existente = Categoria.query.filter_by(tipo_categoria=nombre).first()
        if cat_existente:
            return jsonify({
                "success": False,
                "message": f"¡Alerta! La categoría '{nombre}' ya existe con el prefijo {cat_existente.codigo_prefijo}."
            }), 400
 
        prefijo = generar_prefijo_categoria(nombre)
        nueva_cat = Categoria(tipo_categoria=nombre, codigo_prefijo=prefijo)
        db.session.add(nueva_cat)
        db.session.flush()
 
        registrar_bitacora('CREAR', 'CATEGORIA', nueva_cat.id_categoria,
                           f"Creó la categoría {nombre} ({prefijo})",
                           despues=foto(nueva_cat))
        db.session.commit()
 
        return jsonify({
            "success": True,
            "prefijo": prefijo,
            "categoria": {"id": nueva_cat.id_categoria, "texto": f"{nombre} ({prefijo})"}
        })
    except Exception as e:
        return error_interno(e)
 
 
# ------------------------------ PRODUCTOS ------------------------------
@app.route('/almacen/crear-producto', methods=['POST'])
@requiere_login
def crear_producto():
    try:
        data = request.get_json() or {}
        nombre = (data.get('nombre_prod') or '').strip().upper()
        id_cat = data.get('id_categoria')
        unidad = data.get('unidad_medida')
        precio = float(data.get('precio_igv') or 0.00)
 
        prod_existente = Producto.query.filter_by(nombre_prod=nombre).first()
        if prod_existente:
            cat_duplicada = Categoria.query.get(prod_existente.id_categoria)
            return jsonify({
                "success": False,
                "message": f"¡Alerta! El nombre '{nombre}' ya fue creado en la categoría '{cat_duplicada.tipo_categoria}'."
            }), 400
 
        categoria = Categoria.query.get(id_cat)
        if not categoria:
            return jsonify({"success": False, "message": "Categoría no válida."}), 400
 
        codigo_final = _siguiente_codigo(categoria.codigo_prefijo)
 
        nuevo_prod = Producto(id_categoria=id_cat, codigo_identificador=codigo_final,
                              nombre_prod=nombre, unidad_medida=unidad, precio_igv=precio)
        db.session.add(nuevo_prod)
        db.session.flush()
 
        registrar_bitacora('CREAR', 'PRODUCTO', nuevo_prod.id_producto,
                           f"Creó el producto {codigo_final} - {nombre} en {categoria.tipo_categoria}",
                           despues=foto(nuevo_prod))
        db.session.commit()
        return jsonify({"success": True, "codigo": codigo_final})
    except Exception as e:
        return error_interno(e)
 
 
@app.route('/almacen/editar-producto', methods=['POST'])
@requiere_login
def editar_producto():
    try:
        data = request.get_json() or {}
        id_prod = data.get('id_producto')
        id_cat = data.get('id_categoria')
        nombre = (data.get('nombre_prod') or '').strip().upper()
        unidad = data.get('unidad_medida')
        precio = float(data.get('precio_igv') or 0.00)
 
        if not all([id_prod, id_cat, nombre, unidad]):
            return jsonify({"success": False, "message": "Faltan datos obligatorios."}), 400
 
        producto = Producto.query.get(id_prod)
        if not producto:
            return jsonify({"success": False, "message": "Producto no encontrado en la base de datos."}), 404
 
        prod_existente = Producto.query.filter(Producto.nombre_prod == nombre, Producto.id_producto != id_prod).first()
        if prod_existente:
            cat_duplicada = Categoria.query.get(prod_existente.id_categoria)
            return jsonify({
                "success": False,
                "message": f"¡Alerta! El nombre '{nombre}' ya le pertenece a otro producto en la categoría '{cat_duplicada.tipo_categoria}'."
            }), 400
 
        antes = foto(producto)
 
        producto.id_categoria = id_cat
        producto.nombre_prod = nombre
        producto.unidad_medida = unidad
        producto.precio_igv = precio
 
        registrar_bitacora('EDITAR', 'PRODUCTO', producto.id_producto,
                           f"Editó el producto {producto.codigo_identificador} - {nombre}",
                           antes=antes, despues=foto(producto))
        db.session.commit()
        return jsonify({"success": True})
    except Exception as e:
        return error_interno(e)

@app.route('/almacen/eliminar-producto', methods=['POST'])
@requiere_login
def eliminar_producto():
    try:
        data = request.get_json() or {}
        id_prod = data.get('id_producto')

        producto = Producto.query.get(id_prod) if id_prod else None
        if not producto:
            return jsonify({"success": False, "message": "Producto no encontrado."}), 404

        # Solo se elimina si nunca tuvo movimientos ni stock
        if MovimientoDetalle.query.filter_by(id_producto=producto.id_producto).first() \
                or (producto.stock or 0) != 0:
            return jsonify({"success": False,
                            "message": f"No se puede eliminar {producto.codigo_identificador}: "
                                       f"ya tiene movimientos o stock en el kardex."}), 409

        id_producto = producto.id_producto
        codigo, nombre = producto.codigo_identificador, producto.nombre_prod
        antes = foto(producto)

        db.session.delete(producto)
        registrar_bitacora('ELIMINAR', 'PRODUCTO', id_producto,
                           f"Eliminó el producto {codigo} - {nombre}", antes=antes)
        db.session.commit()
        return jsonify({"success": True, "message": f"Producto {codigo} eliminado."})
    except IntegrityError:
        db.session.rollback()
        return jsonify({"success": False,
                        "message": "No se puede eliminar: el producto está referenciado en otros registros."}), 409
    except Exception as e:
        return error_interno(e)
 
 
# ------------------------------ INVENTARIO ------------------------------
@app.route('/almacen/guardar-inventario', methods=['POST'])
@requiere_login
def guardar_inventario():
    data = request.get_json() or {}
    id_prod = data.get('id_producto')
 
    if not id_prod:
        return jsonify({"success": False, "message": "Debe seleccionar un producto."}), 400
 
    producto = Producto.query.get(id_prod)
    if not producto:
        return jsonify({"success": False, "message": "Producto no encontrado."}), 404
 
    try:
        nuevo_stock = float(data.get('stock') or 0)
        nuevo_precio = float(data.get('precio_igv') or 0)
    except ValueError:
        return jsonify({"success": False, "message": "Valores de stock o precio inválidos."}), 400
 
    try:
        antes = {'stock': producto.stock, 'precio_igv': producto.precio_igv}
        producto.stock = nuevo_stock
        producto.precio_igv = nuevo_precio
 
        registrar_bitacora('AJUSTE', 'PRODUCTO', producto.id_producto,
                           f"Ajustó manualmente stock/precio de {producto.codigo_identificador} - {producto.nombre_prod}",
                           antes=antes, despues={'stock': nuevo_stock, 'precio_igv': nuevo_precio})
        db.session.commit()
        return jsonify({"success": True, "message": "Inventario actualizado correctamente."})
    except Exception as e:
        return error_interno(e)
 
 
@app.route('/almacen/guardar-conteo-fisico', methods=['POST'])
@requiere_login
def guardar_conteo_fisico():
    data = request.get_json() or {}
    id_grupo = str(data.get('id_producto') or '')  # El JS envía '14_15_16'
    conteo = data.get('conteo_fisico')
 
    if not id_grupo or conteo is None:
        return jsonify({"success": False, "message": "Datos incompletos."}), 400
 
    id_auditor = id_empleado_actual()
    if not id_auditor:
        return jsonify({"success": False, "message": "Su usuario no está vinculado a un empleado. Pida al administrador que lo asigne."}), 403
 
    try:
        conteo_float = float(conteo)
        lotes_ids = [int(x) for x in id_grupo.split('_')]
 
        lotes = MovimientoDetalle.query.filter(MovimientoDetalle.id_movimiento.in_(lotes_ids)).all()
        if not lotes:
            return jsonify({"success": False, "message": "Lotes no encontrados."}), 404
 
        stock_actual = sum(float(l.stock_restante or 0) for l in lotes)
        diferencia = conteo_float - stock_actual
 
        nueva_auditoria = InventarioAuditoria(
            id_producto=lotes[0].id_producto,
            id_empleado_auditor=id_auditor,            # ✅ usuario real
            stock_sistema=stock_actual,
            conteo_fisico=conteo_float,
            diferencia=diferencia,
            observaciones=f"Conteo físico agrupado (Lotes IDs: {', '.join(map(str, lotes_ids))})"
        )
        db.session.add(nueva_auditoria)
        db.session.flush()
 
        registrar_bitacora('CREAR', 'CONTEO_FISICO', nueva_auditoria.id_auditoria,
                           f"Registró conteo físico de {lotes[0].producto_rel.nombre_prod}: "
                           f"sistema {stock_actual}, físico {conteo_float}, diferencia {diferencia:+}",
                           despues=foto(nueva_auditoria))
        db.session.commit()
        return jsonify({"success": True})
 
    except ValueError:
        return jsonify({"success": False, "message": "El conteo debe ser un número válido."}), 400
    except Exception as e:
        return error_interno(e)
 
 
# ------------------------------ ENTRADAS ------------------------------
@app.route('/almacen/guardar-entrada-lote', methods=['POST'])
@requiere_login
def guardar_entrada_lote():
    data = request.get_json() or {}
    cabecera = data.get('cabecera')
    detalles = data.get('detalles')
 
    if not cabecera or not detalles or len(detalles) == 0:
        return jsonify({"success": False, "message": "No hay productos para guardar."}), 400
 
    id_receptor = id_empleado_actual()
    if not id_receptor:
        return jsonify({"success": False, "message": "Su usuario no está vinculado a un empleado. Pida al administrador que lo asigne."}), 403
 
    try:
        f_fac = datetime.strptime(cabecera['fecha_fac'], '%Y-%m-%d').date() if cabecera.get('fecha_fac') else None
        f_ing = datetime.strptime(cabecera['fecha_ing'], '%Y-%m-%d') if cabecera.get('fecha_ing') else ahora_lima()
        nro_factura = (cabecera.get('factura') or '').strip().upper()
        id_prov = cabecera.get('id_proveedor')
 
        entrada = Entrada.query.filter_by(nro_factura=nro_factura, id_proveedor=id_prov).first()
        if not entrada:
            entrada = Entrada(
                id_proveedor=id_prov,
                id_empleado_receptor=id_receptor,       # ✅ usuario real
                fecha_ingreso=f_ing,
                fecha_factura=f_fac,
                nro_factura=nro_factura,
                nro_guia=(cabecera.get('guia') or '').strip().upper(),
                obs_entrada=""
            )
            db.session.add(entrada)
            db.session.flush()
            registrar_bitacora('CREAR', 'ENTRADA', entrada.id_entrada,
                               f"Registró la factura {nro_factura or '(sin número)'} del proveedor ID {id_prov}",
                               despues=foto(entrada))
 
        for item in detalles:
            cant_float = float(item['cantidad'])
            precio_float = float(item['precio'])
 
            talla_val = item.get('talla')
            talla_val = None if (talla_val == '-' or not talla_val) else str(talla_val).strip().upper()
 
            id_emp_rec = item.get('id_empleado_recupero') or None
 
            movimiento = MovimientoDetalle(
                id_entrada=entrada.id_entrada,
                id_producto=item['id_producto'],
                tipo_movimiento='ENTRADA',
                cantidad=cant_float,
                precio_unitario=precio_float,
                stock_restante=cant_float,
                estado='ACTIVO',
                talla=talla_val,
                id_empleado_recupero=id_emp_rec,
                observaciones=item.get('obs', '')
            )
            db.session.add(movimiento)
 
            producto = Producto.query.get(item['id_producto'])
            if producto:
                producto.stock = float(producto.stock or 0) + cant_float
                movimiento.stock_historico = producto.stock
 
            db.session.flush()  # obtener id_movimiento
            nombre_prod = producto.nombre_prod if producto else f"producto ID {item['id_producto']}"
            registrar_bitacora('CREAR', 'MOVIMIENTO', movimiento.id_movimiento,
                               f"ENTRADA de {cant_float} x {nombre_prod} "
                               f"(Factura {nro_factura or '-'}, Talla {talla_val or '-'}, S/ {precio_float})",
                               despues=foto(movimiento))
 
        db.session.commit()
        return jsonify({"success": True})
 
    except Exception as e:
        return error_interno(e)
 
 
# ------------------------------ SALIDAS ------------------------------
@app.route('/almacen/guardar-salida-lote', methods=['POST'])
@requiere_login
def guardar_salida_lote():
    data = request.get_json() or {}
    cabecera = data.get('cabecera')
    detalles = data.get('detalles')
 
    if not cabecera or not detalles or len(detalles) == 0:
        return jsonify({"success": False, "message": "No hay productos para despachar."}), 400
 
    try:
        fecha_str = cabecera.get('fecha')
        fecha_salida = datetime.strptime(fecha_str, '%Y-%m-%d') if fecha_str else ahora_lima()
        id_emp = cabecera.get('id_empleado')
        empleado = Empleado.query.get(id_emp) if id_emp else None
        nombre_emp = empleado.nombre_completo if empleado else f"ID {id_emp}"
 
        nueva_salida = Salida(
            id_empleado_solicitante=id_emp,   # quien RECIBE el material
            fecha_salida=fecha_salida,
            obs_salida=cabecera.get('area', '')
        )
        db.session.add(nueva_salida)
        db.session.flush()
        registrar_bitacora('CREAR', 'SALIDA', nueva_salida.id_salida,
                           f"Registró salida para {nombre_emp}",
                           despues=foto(nueva_salida))
 
        for item in detalles:
            cant_a_restar = float(item['cantidad'])
            lotes_ids = [int(x) for x in str(item['id_lote']).split('_')]
 
            lotes_origen = (MovimientoDetalle.query
                            .filter(MovimientoDetalle.id_movimiento.in_(lotes_ids))
                            .order_by(MovimientoDetalle.id_movimiento.asc())
                            .with_for_update()
                            .all())
 
            stock_total_grupo = sum(float(l.stock_restante or 0) for l in lotes_origen)
            if cant_a_restar > stock_total_grupo:
                db.session.rollback()
                return jsonify({
                    "success": False,
                    "message": f"Stock insuficiente. Intentaste sacar {cant_a_restar}, pero solo quedan {stock_total_grupo} unidades disponibles."
                }), 400
 
            for lote in lotes_origen:
                if cant_a_restar <= 0:
                    break
                stock_lote = float(lote.stock_restante or 0)
                if stock_lote <= 0:
                    continue
 
                cantidad_lote = min(cant_a_restar, stock_lote)
                producto = Producto.query.get(lote.id_producto)
 
                movimiento = MovimientoDetalle(
                    id_salida=nueva_salida.id_salida,
                    id_producto=lote.id_producto,
                    tipo_movimiento='SALIDA',
                    cantidad=cantidad_lote,
                    precio_unitario=lote.precio_unitario,
                    estado='ACTIVO',
                    talla=lote.talla,
                    id_lote_origen=lote.id_movimiento,
                    observaciones=item.get('obs', '')
                )
                db.session.add(movimiento)
 
                lote.stock_restante = stock_lote - cantidad_lote
                if producto:
                    producto.stock = float(producto.stock or 0) - cantidad_lote
                    movimiento.stock_historico = producto.stock
 
                db.session.flush()
                registrar_bitacora('CREAR', 'MOVIMIENTO', movimiento.id_movimiento,
                                   f"SALIDA de {cantidad_lote} x {producto.nombre_prod if producto else lote.id_producto} "
                                   f"para {nombre_emp} (lote origen {lote.id_movimiento})",
                                   despues=foto(movimiento))
 
                cant_a_restar -= cantidad_lote
 
        db.session.commit()
        return jsonify({"success": True})
 
    except Exception as e:
        return error_interno(e)
 
 
# ------------------------------ ELIMINAR MOVIMIENTO ------------------------------
@app.route('/almacen/eliminar-movimiento', methods=['POST'])
@requiere_login
# @requiere_rol('ADMIN')   # 👈 descomenta si solo ciertos roles pueden eliminar
def eliminar_movimiento():
    data = request.get_json() or {}
    id_mov = data.get('id_mov')
 
    movimiento = MovimientoDetalle.query.get(id_mov)
    if not movimiento:
        return jsonify({"success": False, "message": "Movimiento no encontrado."}), 404
 
    producto = Producto.query.get(movimiento.id_producto)
 
    try:
        cant_float = float(movimiento.cantidad)
        foto_mov = foto(movimiento)                       # ✅ copia ANTES de borrar
        nombre_prod = producto.nombre_prod if producto else f"producto ID {movimiento.id_producto}"
 
        if movimiento.tipo_movimiento == 'SALIDA':
            producto.stock = float(producto.stock or 0) + cant_float
 
            if movimiento.id_lote_origen:
                lote_origen = MovimientoDetalle.query.get(movimiento.id_lote_origen)
                if lote_origen:
                    lote_origen.stock_restante = float(lote_origen.stock_restante or 0) + cant_float
 
            id_padre_salida = movimiento.id_salida
            registrar_bitacora('ELIMINAR', 'MOVIMIENTO', id_mov,
                               f"Eliminó SALIDA de {cant_float} x {nombre_prod} "
                               f"(stock devuelto al lote {movimiento.id_lote_origen or '-'})",
                               antes=foto_mov)
            db.session.delete(movimiento)
 
            detalles_restantes = MovimientoDetalle.query.filter_by(id_salida=id_padre_salida).count()
            if detalles_restantes == 0:
                padre_salida = Salida.query.get(id_padre_salida)
                if padre_salida:
                    registrar_bitacora('ELIMINAR', 'SALIDA', id_padre_salida,
                                       "Eliminó la cabecera de salida (sin detalles restantes)",
                                       antes=foto(padre_salida))
                    db.session.delete(padre_salida)
 
        elif movimiento.tipo_movimiento == 'ENTRADA':
            stock_restante = float(movimiento.stock_restante or 0)
            if stock_restante < cant_float:
                return jsonify({
                    "success": False,
                    "message": f"No se puede eliminar la entrada. Ya se han despachado productos de este lote (Quedan {stock_restante} de {cant_float}). Elimine primero las salidas vinculadas."
                }), 400
 
            if float(producto.stock or 0) < cant_float:
                return jsonify({
                    "success": False,
                    "message": f"No se puede eliminar. El stock actual de {producto.nombre_prod} es insuficiente para restar {cant_float}."
                }), 400
 
            producto.stock = float(producto.stock or 0) - cant_float
 
            id_padre_entrada = movimiento.id_entrada
            registrar_bitacora('ELIMINAR', 'MOVIMIENTO', id_mov,
                               f"Eliminó ENTRADA de {cant_float} x {nombre_prod}",
                               antes=foto_mov)
            db.session.delete(movimiento)
 
            detalles_restantes = MovimientoDetalle.query.filter_by(id_entrada=id_padre_entrada).count()
            if detalles_restantes == 0:
                padre_entrada = Entrada.query.get(id_padre_entrada)
                if padre_entrada:
                    registrar_bitacora('ELIMINAR', 'ENTRADA', id_padre_entrada,
                                       f"Eliminó la factura {padre_entrada.nro_factura or '-'} (sin detalles restantes)",
                                       antes=foto(padre_entrada))
                    db.session.delete(padre_entrada)
 
        db.session.commit()
        return jsonify({"success": True, "message": "Registro eliminado y stock recalculado correctamente."})
 
    except Exception as e:
        return error_interno(e)
 
 
# ------------------------------ EDITAR MOVIMIENTO ------------------------------
@app.route('/almacen/editar-movimiento', methods=['POST'])
@requiere_login
def editar_movimiento():
    data = request.get_json() or {}
    id_mov = data.get('id_mov')
 
    try:
        nueva_cantidad = float(data.get('cantidad', 0))
    except (TypeError, ValueError):
        return jsonify({"success": False, "message": "Cantidad inválida."}), 400
 
    nueva_talla = data.get('talla', '')
    nueva_obs = data.get('obs', '')
 
    movimiento = MovimientoDetalle.query.get(id_mov)
    if not movimiento:
        return jsonify({"success": False, "message": "Movimiento no encontrado."}), 404
 
    producto = Producto.query.get(movimiento.id_producto)
    cantidad_anterior = float(movimiento.cantidad)
    diferencia_cantidad = nueva_cantidad - cantidad_anterior
 
    try:
        # ✅ Fotos ANTES de modificar
        antes_mov = foto(movimiento)
        cabecera = (Entrada.query.get(movimiento.id_entrada) if movimiento.tipo_movimiento == 'ENTRADA'
                    else Salida.query.get(movimiento.id_salida))
        antes_cab = foto(cabecera)
 
        # --- 1. CANTIDADES Y STOCK ---
        if diferencia_cantidad != 0:
            if movimiento.tipo_movimiento == 'ENTRADA':
                nuevo_stock_restante = float(movimiento.stock_restante or 0) + diferencia_cantidad
                if nuevo_stock_restante < 0:
                    db.session.rollback()
                    return jsonify({"success": False, "message": "Stock insuficiente. Ya se despacharon productos de este lote."}), 400
                movimiento.stock_restante = nuevo_stock_restante
                producto.stock = float(producto.stock or 0) + diferencia_cantidad
 
            elif movimiento.tipo_movimiento == 'SALIDA':
                if float(producto.stock or 0) - diferencia_cantidad < 0:
                    db.session.rollback()
                    return jsonify({"success": False, "message": "Stock global insuficiente."}), 400
 
                lote_origen = MovimientoDetalle.query.get(movimiento.id_lote_origen) if movimiento.id_lote_origen else None
                if lote_origen and float(lote_origen.stock_restante or 0) - diferencia_cantidad < 0:
                    db.session.rollback()
                    return jsonify({"success": False, "message": "El lote de origen no tiene saldo suficiente."}), 400
 
                producto.stock = float(producto.stock or 0) - diferencia_cantidad
                if lote_origen:
                    lote_origen.stock_restante = float(lote_origen.stock_restante or 0) - diferencia_cantidad
 
        # --- 2. CAMPOS COMUNES ---
        movimiento.cantidad = nueva_cantidad
        movimiento.observaciones = nueva_obs
        movimiento.talla = nueva_talla if nueva_talla else None
 
        # --- 3. EXCLUSIVOS DE ENTRADA ---
        if movimiento.tipo_movimiento == 'ENTRADA':
            movimiento.precio_unitario = float(data.get('precio', 0))
            if cabecera:
                cabecera.nro_factura = (data.get('factura') or '').strip().upper()
                cabecera.nro_guia = (data.get('guia') or '').strip().upper()
                if data.get('fecha_fac'):
                    cabecera.fecha_factura = datetime.strptime(data['fecha_fac'], '%Y-%m-%d').date()
                if data.get('fecha_ing'):
                    cabecera.fecha_ingreso = datetime.strptime(data['fecha_ing'], '%Y-%m-%d')
 
        # --- 4. EXCLUSIVOS DE SALIDA ---
        elif movimiento.tipo_movimiento == 'SALIDA':
            if data.get('fecha_salida') and cabecera:
                cabecera.fecha_salida = datetime.strptime(data['fecha_salida'], '%Y-%m-%d')
 
        # --- 5. BITÁCORA (solo guarda los campos que realmente cambiaron) ---
        nombre_prod = producto.nombre_prod if producto else movimiento.id_producto
        registrar_bitacora('EDITAR', 'MOVIMIENTO', movimiento.id_movimiento,
                           f"Editó {movimiento.tipo_movimiento} de {nombre_prod}",
                           antes=antes_mov, despues=foto(movimiento))
        if cabecera:
            entidad_cab = 'ENTRADA' if movimiento.tipo_movimiento == 'ENTRADA' else 'SALIDA'
            id_cab = movimiento.id_entrada if entidad_cab == 'ENTRADA' else movimiento.id_salida
            registrar_bitacora('EDITAR', entidad_cab, id_cab,
                               f"Editó la cabecera de {entidad_cab.lower()} desde el movimiento {movimiento.id_movimiento}",
                               antes=antes_cab, despues=foto(cabecera))
 
        db.session.commit()
        return jsonify({"success": True, "message": "Movimiento editado correctamente."})
 
    except Exception as e:
        return error_interno(e)
 
 
# ------------------------------ CONSULTAR BITÁCORA ------------------------------
@app.route('/almacen/api/bitacora', methods=['GET'])
@requiere_login
def api_bitacora():
    """
    Ejemplos:
      /almacen/api/bitacora?page=1&limit=50
      /almacen/api/bitacora?entidad=MOVIMIENTO&id_registro=125     -> historial de un movimiento
      /almacen/api/bitacora?accion=ELIMINAR&fecha_inicio=2026-09-01
      /almacen/api/bitacora?usuario=JUAN
    """
    try:
        page = request.args.get('page', 1, type=int)
        limit = min(request.args.get('limit', 50, type=int), 500)
        entidad = request.args.get('entidad', '', type=str).strip().upper()
        accion = request.args.get('accion', '', type=str).strip().upper()
        id_registro = request.args.get('id_registro', '', type=str).strip()
        usuario = request.args.get('usuario', '', type=str).strip()
        fecha_inicio = request.args.get('fecha_inicio', '', type=str)
        fecha_fin = request.args.get('fecha_fin', '', type=str)
 
        q = BitacoraAlmacen.query
        if entidad:
            q = q.filter(BitacoraAlmacen.entidad == entidad)
        if accion:
            q = q.filter(BitacoraAlmacen.accion == accion)
        if id_registro:
            q = q.filter(BitacoraAlmacen.id_registro == id_registro)
        if usuario:
            q = q.filter(or_(BitacoraAlmacen.usuario_nombre.ilike(f"%{usuario}%"),
                             BitacoraAlmacen.usuario_login.ilike(f"%{usuario}%")))
        if fecha_inicio:
            q = q.filter(BitacoraAlmacen.fecha >= f"{fecha_inicio} 00:00:00")
        if fecha_fin:
            q = q.filter(BitacoraAlmacen.fecha <= f"{fecha_fin} 23:59:59")
 
        pag = q.order_by(BitacoraAlmacen.id_bitacora.desc()).paginate(page=page, per_page=limit, error_out=False)
 
        return jsonify({
            "success": True,
            "page": page,
            "pages": pag.pages,
            "total": pag.total,
            "data": [{
                "id": b.id_bitacora,
                "fecha": b.fecha.strftime('%d-%m-%Y %H:%M:%S') if b.fecha else "-",
                "usuario": b.usuario_nombre or "-",
                "login": b.usuario_login or "-",
                "ip": b.ip or "-",
                "accion": b.accion,
                "entidad": b.entidad,
                "id_registro": b.id_registro,
                "descripcion": b.descripcion,
                "antes": json.loads(b.datos_antes) if b.datos_antes else None,
                "despues": json.loads(b.datos_despues) if b.datos_despues else None,
            } for b in pag.items]
        })
    except Exception as e:
        return error_interno(e)
 


##### MODULO DE REVALIDACION DE LECTURAS #####
FORMATOS_FECHA = ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%d/%m/%y", "%Y/%m/%d", "%m/%d/%Y")
 
 
def parse_fecha_flexible(valor):
    """Convierte a date un texto de fecha en cualquiera de los formatos usuales."""
    if not valor:
        return None
    texto = str(valor).strip()
    if texto in ("", "-"):
        return None
 
    # Si trae hora ("25/12/2026 08:30"), nos quedamos con la fecha
    texto = texto.split(" ")[0].split("T")[0]
 
    for fmt in FORMATOS_FECHA:
        try:
            return datetime.strptime(texto, fmt).date()
        except ValueError:
            continue
    return None
 
 
# --------------------------------------------------------------------------
# EMPAREJAMIENTO DE NOMBRES: "NOMBRE OPERADOR" del CSV -> empleado
# El enlace se hace UNA vez al subir el CSV y queda guardado en id_empleado.
# La app móvil descarga por id_empleado, así que ya no depende de cómo vino
# escrito el nombre ese día ni de quién descargó primero.
# --------------------------------------------------------------------------
CONECTORES_NOMBRE = frozenset({'DE', 'DEL', 'LA', 'LAS', 'LOS', 'Y'})


def palabras_nombre(texto):
    """
    'Pérez García, Juan'  ->  {'PEREZ', 'GARCIA', 'JUAN'}
    Quita tildes (Ñ -> N), signos, basura de codificación (?, �) y conectores
    (DE, LA...). El orden no importa: se trabaja con un conjunto de palabras.
    """
    t = unicodedata.normalize('NFKD', str(texto or '').upper())
    t = ''.join(c for c in t if not unicodedata.combining(c))
    t = re.sub(r'[,.;:/_()\-]', ' ', t)   # separadores -> espacio
    t = re.sub(r'[^A-Z ]', '', t)         # todo lo demás (?, �, dígitos) -> fuera
    return frozenset(t.split()) - CONECTORES_NOMBRE


def clave_nombre(texto):
    """Clave estable de un nombre: palabras normalizadas y ordenadas."""
    return ' '.join(sorted(palabras_nombre(texto)))


def _difiere_en_una_letra(a, b):
    """True si a y b se diferencian en UNA letra (cambiada, sobrante o faltante)."""
    if a == b or min(len(a), len(b)) < 4 or abs(len(a) - len(b)) > 1:
        return False
    if len(a) == len(b):
        return sum(x != y for x, y in zip(a, b)) == 1
    corto, largo = (a, b) if len(a) < len(b) else (b, a)
    return any(largo[:i] + largo[i + 1:] == corto for i in range(len(largo)))


def cargar_memoria_empleados():
    """[{id, palabras, nombre, activo}]. Funciona aunque el nombre completo esté solo en 'nombres'."""
    memoria = []
    for emp in db.session.query(Empleado.id_empleado, Empleado.nombres,
                                Empleado.apellidos, Empleado.estado).all():
        nombre = ' '.join(f"{emp.nombres or ''} {emp.apellidos or ''}".split()).upper()
        palabras = palabras_nombre(nombre)
        if palabras:
            memoria.append({
                'id': emp.id_empleado,
                'palabras': palabras,
                'nombre': nombre,
                'activo': (emp.estado or 'ACTIVO').strip().upper() == 'ACTIVO',
            })
    return memoria


def cargar_alias():
    """{clave_nombre: id_empleado} de los operarios que el supervisor ya confirmó."""
    try:
        return {a.clave: a.id_empleado for a in OperadorAlias.query.all()}
    except SQLAlchemyError:
        db.session.rollback()
        app.logger.warning("[MATRIZ] Falta la tabla operador_alias: ejecuta "
                           "2026_11_23_CREATE_TABLE_operador_alias.sql")
        return {}


def _unico(candidatos):
    """Un solo candidato -> ese. Si empatan, gana el único ACTIVO. Si no, None (no adivina)."""
    if len(candidatos) == 1:
        return candidatos[0]['id']
    activos = [c for c in candidatos if c['activo']]
    return activos[0]['id'] if len(activos) == 1 else None


def resolver_operador(texto_operario, memoria_empleados, alias=None):
    """
    Devuelve (id_empleado, metodo). metodo indica cómo se enlazó:
      'alias'      -> el supervisor ya lo confirmó antes (tabla operador_alias).
      'exacto'     -> mismas palabras en cualquier orden ("PEREZ GARCIA, JUAN" = "JUAN PEREZ GARCIA").
      'parcial'    -> todas las palabras del nombre más corto están en el otro
                      ("PEREZ GARCIA JUAN CARLOS" encuentra a "JUAN CARLOS PEREZ").
      'aproximado' -> corrige UN tipeo de una letra, solo si además coinciden 3 palabras
                      exactas ("QISPE MAMANI PEDRO PABLO" -> "PEDRO PABLO QUISPE MAMANI").
                      Con solo 2 palabras exactas no se arriesga: MARIO y MARIA PEREZ GARCIA
                      podrían ser hermanos.
    Si no hay coincidencia o hay empate entre varios empleados: (None, None).
    """
    palabras = palabras_nombre(texto_operario)
    if len(palabras) < 2:
        return None, None

    if alias:
        id_alias = alias.get(' '.join(sorted(palabras)))
        if id_alias:
            return id_alias, 'alias'

    exactos = [e for e in memoria_empleados if e['palabras'] == palabras]
    if exactos:
        id_emp = _unico(exactos)
        return (id_emp, 'exacto') if id_emp else (None, None)

    mejor, candidatos = 0, []
    for emp in memoria_empleados:
        comunes = len(palabras & emp['palabras'])
        if comunes < 2 or comunes < min(len(palabras), len(emp['palabras'])):
            continue
        if comunes > mejor:
            mejor, candidatos = comunes, [emp]
        elif comunes == mejor:
            candidatos.append(emp)
    if candidatos:
        id_emp = _unico(candidatos)
        return (id_emp, 'parcial') if id_emp else (None, None)

    candidatos = []
    for emp in memoria_empleados:
        comunes = palabras & emp['palabras']
        if len(comunes) < 3:
            continue
        parejas = [(a, b) for a in palabras - comunes for b in emp['palabras'] - comunes
                   if _difiere_en_una_letra(a, b)]
        if len(parejas) == 1 and len(comunes) + 1 >= min(len(palabras), len(emp['palabras'])):
            candidatos.append(emp)
    if candidatos:
        id_emp = _unico(candidatos)
        if id_emp:
            return id_emp, 'aproximado'

    return None, None


def buscar_empleado_por_nombre(texto_operario, memoria_empleados, alias=None):
    """Devuelve solo el id_empleado (o None). Ver resolver_operador()."""
    return resolver_operador(texto_operario, memoria_empleados, alias)[0]


def sugerir_empleados(texto_operario, memoria_empleados, limite=5):
    """Empleados más parecidos a un operario que no se pudo enlazar, para confirmar con un clic."""
    clave = clave_nombre(texto_operario)
    if not clave:
        return []
    puntuados = []
    for emp in memoria_empleados:
        clave_emp = ' '.join(sorted(emp['palabras']))
        puntaje = round((fuzz.token_set_ratio(clave, clave_emp) +
                         fuzz.token_sort_ratio(clave, clave_emp)) / 2)
        if puntaje >= 60:
            puntuados.append({'id_empleado': emp['id'], 'nombre': emp['nombre'],
                              'activo': emp['activo'], 'puntaje': puntaje})
    puntuados.sort(key=lambda s: (-s['puntaje'], not s['activo'], s['nombre']))
    return puntuados[:limite]


def _clave_persona(id_empleado, nombre_texto):
    """
    Identifica a la misma persona aunque su nombre esté escrito distinto en
    cada tabla ("PEREZ, JUAN" y "JUAN PÉREZ" dan la misma clave).
    Si hay id_empleado, ese manda.
    """
    if id_empleado:
        return ('E', id_empleado)
    return ('N', tuple(sorted(palabras_nombre(nombre_texto))))


def _reenlazar_sin_empleado(memoria=None, alias=None, solo_pendientes=False):
    """
    Enlaza las lecturas que tienen id_empleado NULL (p. ej. después de registrar a un
    empleado, corregir su nombre o confirmar un operario). NO hace commit.
    Devuelve (enlazados, sin_enlazar).
    """
    memoria = cargar_memoria_empleados() if memoria is None else memoria
    alias = cargar_alias() if alias is None else alias

    q = (db.session.query(MatrizValidacion.operador)
         .filter(MatrizValidacion.id_empleado.is_(None),
                 MatrizValidacion.operador.isnot(None),
                 MatrizValidacion.operador != ''))
    if solo_pendientes:
        q = q.filter(MatrizValidacion.estado == 'PENDIENTE')

    enlazados, sin_enlazar = [], []
    for (operador,) in q.distinct().all():
        id_emp, metodo = resolver_operador(operador, memoria, alias)
        if not id_emp:
            sin_enlazar.append(operador)
            continue
        filas = (db.session.query(MatrizValidacion)
                 .filter(MatrizValidacion.operador == operador,
                         MatrizValidacion.id_empleado.is_(None))
                 .update({MatrizValidacion.id_empleado: id_emp}, synchronize_session=False))
        enlazados.append({'operador': operador, 'id_empleado': id_emp,
                          'metodo': metodo, 'filas_actualizadas': filas})
    return enlazados, sorted(sin_enlazar)


def _operadores_sin_enlazar_con_sugerencias(memoria=None, solo=None):
    """
    Operarios con órdenes PENDIENTES sin empleado, con sus sugerencias ordenadas.
    [{operador, ordenes, sugerencias}]. No se preselecciona ninguna: lo que llega aquí
    es justo lo dudoso (p. ej. MARIO vs MARIA PEREZ GARCIA), así que decide una persona.
    """
    if solo is not None and not solo:
        return []
    memoria = cargar_memoria_empleados() if memoria is None else memoria

    q = (db.session.query(MatrizValidacion.operador, func.count(MatrizValidacion.id_matriz))
         .filter(MatrizValidacion.id_empleado.is_(None),
                 MatrizValidacion.estado == 'PENDIENTE',
                 MatrizValidacion.operador.isnot(None),
                 MatrizValidacion.operador != ''))
    if solo is not None:
        q = q.filter(MatrizValidacion.operador.in_(list(solo)))

    resultado = []
    for operador, ordenes in q.group_by(MatrizValidacion.operador).all():
        resultado.append({'operador': operador, 'ordenes': ordenes,
                          'sugerencias': sugerir_empleados(operador, memoria)})
    resultado.sort(key=lambda r: -r['ordenes'])
    return resultado


# ==========================================================================
# SECCIÓN C — SUBIR CSV DE LECTURAS (ahora enlaza fecha y empleado)
# ==========================================================================
FILAS_BUSQUEDA_CABECERA = 10


def detectar_cabecera_csv(texto_csv, columnas_requeridas, max_filas=FILAS_BUSQUEDA_CABECERA):
    """
    Busca la fila de cabeceras del CSV dentro de las primeras `max_filas` filas, y con ella
    el delimitador (; , tabulador o |). Excel suele dejar filas en blanco antes de la cabecera.
    Devuelve (delimitador, indice_fila, cabeceras, faltantes). Si ninguna fila trae todas las
    columnas, devuelve la que trae más, con la lista de columnas que le faltan.
    """
    requeridas = list(columnas_requeridas)
    mejor = (-1, ',', 0, [], requeridas)
    for delimitador in (';', ',', '\t', '|'):
        try:
            lector = csv.reader(io.StringIO(texto_csv, newline=None), delimiter=delimitador)
            for indice, fila in enumerate(lector):
                if indice >= max_filas:
                    break
                cabeceras = [' '.join(str(c).replace('\ufeff', '').split()).upper() for c in fila]
                faltantes = [c for c in requeridas if c not in cabeceras]
                if not faltantes:
                    return delimitador, indice, cabeceras, []
                encontradas = len(requeridas) - len(faltantes)
                if encontradas > mejor[0]:
                    mejor = (encontradas, delimitador, indice, cabeceras, faltantes)
        except csv.Error:
            continue
    return mejor[1:]


@app.route('/subir_matriz_csv', methods=['POST'])
def subir_matriz_csv():
    if 'archivo_csv' not in request.files:
        return jsonify({'error': 'No se encontró el archivo en la petición.'}), 400
 
    file = request.files['archivo_csv']
    if file.filename == '':
        return jsonify({'error': 'No seleccionó ningún archivo.'}), 400
    if not file.filename.lower().endswith('.csv'):
        return jsonify({'error': 'El formato debe ser .csv estrictamente.'}), 400
 
    try:
        contenido = file.stream.read()
        try:
            texto_csv = contenido.decode("utf-8-sig")   # quita el BOM que agrega Excel
        except UnicodeDecodeError:
            texto_csv = contenido.decode("cp1252")      # CSV guardado como ANSI (Ñ, tildes)
        if not texto_csv.strip():
            return jsonify({'error': 'El archivo está vacío.'}), 400
 
        columnas_requeridas = {
            'CLICODFAC': 'clicodfac',
            'MEDCODYGO': 'medcodygo',
            'URBANIZAC': 'urbanizacion',
            'CALLE': 'calle',
            'CLIMUNRO': 'nromuni',
            'LECTURA': 'lectura',
            'FECLEC': 'feclec',
            'HORALEC': 'horalec',
            'OBS1': 'obs1',
            'OBS2': 'obs2',
            'NEWMED': 'newmed',
            'NOMBRE OPERADOR': 'operador',
            'CICLO': 'ciclo',
            'CARGA': 'carga',
            'PERIODO': 'periodo'
        }
 
        # 🗺️ NUEVO: columnas de geolocalización. Son OPCIONALES: si el CSV no
        # las trae, la carga sigue funcionando igual que antes.
        columnas_opcionales = {
            'LATITUD': 'latitud',
            'LONGITUD': 'longitud',
            'ESTE': 'este',
            'NORTE': 'norte'
        }
 
        # 🔎 La cabecera puede estar en la 1ra, 2da, 3ra... fila: Excel suele dejar filas
        # en blanco arriba. Se busca la fila que trae las columnas (y su delimitador).
        delimiter, fila_cabecera, headers, faltantes = detectar_cabecera_csv(
            texto_csv, columnas_requeridas.keys())
        if len(faltantes) == len(columnas_requeridas):
            return jsonify({'error': (f'No se encontró la fila de cabeceras en las primeras '
                                      f'{FILAS_BUSQUEDA_CABECERA} filas del CSV. Debe tener columnas '
                                      f'como CLICODFAC, MEDCODYGO, LECTURA, FECLEC.')}), 400
        if faltantes:
            return jsonify({'error': (f'Faltan columnas requeridas en la cabecera (fila {fila_cabecera + 1}): '
                                      f'{", ".join(faltantes)}')}), 400
 
        reader = csv.reader(io.StringIO(texto_csv, newline=None), delimiter=delimiter)
        for _ in range(fila_cabecera + 1):   # salta las filas en blanco de arriba y la cabecera
            next(reader, None)
 
        indices_col = {col_db: headers.index(col_csv) for col_csv, col_db in columnas_requeridas.items()}
 
        for col_csv, col_db in columnas_opcionales.items():
            if col_csv in headers:
                indices_col[col_db] = headers.index(col_csv)
 
        def clean_val(val):
            return val.strip() if val and val.strip() else None
 
        filas_csv = []
        periodos_en_csv = set()
 
        for row in reader:
            if not row or not any(c.strip() for c in row):
                continue
 
            datos_fila = {
                col_db: clean_val(row[idx]) if idx < len(row) else None
                for col_db, idx in indices_col.items()
            }
            filas_csv.append(datos_fila)
            if datos_fila['periodo']:
                periodos_en_csv.add(datos_fila['periodo'])
 
        # ----- Registros que ya existen (mismo suministro + periodo) -----
        existentes = defaultdict(list)    # (clicodfac, periodo) -> [(id_matriz, estado), ...]
        if periodos_en_csv:
            existentes_db = (db.session.query(MatrizValidacion.id_matriz, MatrizValidacion.clicodfac,
                                              MatrizValidacion.periodo, MatrizValidacion.estado)
                             .filter(MatrizValidacion.periodo.in_(periodos_en_csv)).all())
            for r in existentes_db:
                existentes[(r.clicodfac, r.periodo)].append((r.id_matriz, (r.estado or 'PENDIENTE').upper()))

        # ----- Si el archivo trae registros que ya existen, se pregunta qué hacer -----
        #   modo='reemplazar' -> actualiza los que siguen PENDIENTES. Los que ya están en el
        #                        celular o validados NO se tocan, para no perder ese trabajo.
        #   modo='omitir'     -> solo sube los nuevos.
        modo = (request.form.get('modo') or '').strip().lower()
        claves_archivo = list(dict.fromkeys((f['clicodfac'], f['periodo']) for f in filas_csv))
        claves_existentes = [c for c in claves_archivo if c in existentes]
        if claves_existentes and modo not in ('reemplazar', 'omitir'):
            reemplazables = sum(1 for c in claves_existentes
                                if any(est == 'PENDIENTE' for _, est in existentes[c]))
            periodos_dup = sorted({c[1] for c in claves_existentes if c[1]})
            return jsonify({
                'success': False,
                'requiere_decision': True,
                'mensaje': (f'{len(claves_existentes)} registros de este archivo ya están en el sistema '
                            f'para el periodo {", ".join(periodos_dup) or "-"}. Actualiza la página '
                            f'(Ctrl+F5) y vuelve a subirlo para elegir si reemplazarlos u omitirlos.'),
                'total_archivo': len(claves_archivo),
                'nuevos': len(claves_archivo) - len(claves_existentes),
                'existentes': len(claves_existentes),
                'reemplazables': reemplazables,
                'protegidos': len(claves_existentes) - reemplazables,
                'periodos': periodos_dup
            }), 200
 
        # 🔥 NUEVO: memoria de empleados y caché de operadores ya resueltos
        memoria_empleados = cargar_memoria_empleados()
        cache_operadores = {}
        alias_operadores = cargar_alias()
        operadores_aproximados = {}   # texto del CSV -> id_empleado (se corrigió una letra)
 
        registros_a_insertar = []
        actualizaciones = []              # filas PENDIENTES que se reemplazan
        claves_vistas = set()
        filas_reemplazadas = 0
        filas_omitidas = 0                # ya existían y se eligió omitir
        filas_protegidas = 0              # ya existían pero están en el celular o validadas
        filas_repetidas_archivo = 0       # mismo suministro + periodo dos veces en el CSV
        filas_sin_fecha = 0
        filas_sin_coordenada = 0
        operadores_sin_enlazar = set()
        ahora = datetime.now(LIMA_TZ).replace(tzinfo=None)
 
        for fila in filas_csv:
            clave = (fila['clicodfac'], fila['periodo'])
            if clave in claves_vistas:
                filas_repetidas_archivo += 1
                continue
            claves_vistas.add(clave)

            ids_a_reemplazar = []
            if clave in existentes:
                if modo != 'reemplazar':
                    filas_omitidas += 1
                    continue
                ids_a_reemplazar = [id_m for id_m, est in existentes[clave] if est == 'PENDIENTE']
                if not ids_a_reemplazar:
                    filas_protegidas += 1
                    continue
 
            # 🔥 NUEVO: fecha real a partir de feclec
            fecha_lectura = parse_fecha_flexible(fila['feclec'])
            if fila['feclec'] and not fecha_lectura:
                filas_sin_fecha += 1
 
            # 🔥 Enlazar el operador con un empleado (alias -> exacto -> parcial -> tipeo de 1 letra)
            operador = fila['operador']
            if operador not in cache_operadores:
                cache_operadores[operador] = resolver_operador(operador, memoria_empleados, alias_operadores)
            id_empleado, metodo_enlace = cache_operadores[operador]
            if operador and not id_empleado:
                operadores_sin_enlazar.add(operador)
            elif metodo_enlace == 'aproximado':
                operadores_aproximados[operador] = id_empleado
 
            # 🗺️ NUEVO: coordenadas del propio CSV.
            # Se reutilizan tus funciones: reparar_coordenada() arregla comas,
            # signos y números rotos por Excel; resolver_coordenadas() verifica
            # contra el UTM (Este/Norte) cuando el CSV lo trae.
            este = parse_decimal(fila.get('este'))
            norte = parse_decimal(fila.get('norte'))
            latitud, longitud = resolver_coordenadas(
                fila.get('latitud'), fila.get('longitud'), este, norte,
                ref=f"lectura suministro={fila['clicodfac']}")
 
            if latitud is None or longitud is None:
                filas_sin_coordenada += 1
 
            datos = dict(
                clicodfac=fila['clicodfac'],
                medcodygo=fila['medcodygo'],
                lectura=fila['lectura'],
                feclec=fila['feclec'],
                fecha_lectura=fecha_lectura,      # 🔥 NUEVO
                horalec=fila['horalec'],
                obs1=fila['obs1'],
                obs2=fila['obs2'],
                newmed=fila['newmed'],
                operador=operador,
                id_empleado=id_empleado,          # 🔥 NUEVO
                ciclo=fila['ciclo'],
                carga=fila['carga'],
                periodo=fila['periodo'],
                urbanizacion=fila.get('urbanizacion'),   # 🏠 NUEVO
                calle=fila.get('calle'),                 # 🏠 NUEVO
                nromuni=fila.get('nromuni'), 
                latitud=latitud,                  # 🗺️ NUEVO
                longitud=longitud,                # 🗺️ NUEVO
                este=este,                        # 🗺️ NUEVO (si el CSV lo trae)
                norte=norte,                      # 🗺️ NUEVO (si el CSV lo trae)
                fecha_subida=ahora
            )
            if ids_a_reemplazar:
                # Se actualiza la fila que ya existía: conserva su id_matriz y sigue PENDIENTE
                actualizaciones.extend({'id_matriz': id_m, **datos} for id_m in ids_a_reemplazar)
                filas_reemplazadas += 1
            else:
                registros_a_insertar.append(MatrizValidacion(estado='PENDIENTE', **datos))
 
        cantidad_insertados = len(registros_a_insertar)
        if registros_a_insertar or actualizaciones:
            if registros_a_insertar:
                db.session.bulk_save_objects(registros_a_insertar)
            if actualizaciones:
                db.session.bulk_update_mappings(MatrizValidacion, actualizaciones)

            registrar_bitacora('CREAR', 'MATRIZ_LECTURAS', None,
                               f"Subió {file.filename}: {cantidad_insertados} lecturas nuevas, "
                               f"{filas_reemplazadas} reemplazadas, {filas_omitidas} omitidas, "
                               f"{filas_protegidas} no reemplazadas (en campo o validadas) | Periodos: "
                               f"{', '.join(sorted(periodos_en_csv)) or '-'}")
            db.session.commit()

        mensaje = f'Se guardaron {cantidad_insertados} registros nuevos.'
        if filas_reemplazadas:
            mensaje += f' Se reemplazaron {filas_reemplazadas} que seguían pendientes.'
        if filas_protegidas:
            mensaje += (f' {filas_protegidas} no se reemplazaron porque ya fueron descargados '
                        f'o validados en campo.')
        if filas_omitidas:
            mensaje += f' Se omitieron {filas_omitidas} que ya existían para el mismo periodo.'
        if filas_repetidas_archivo:
            mensaje += (f' {filas_repetidas_archivo} filas venían repetidas en el archivo '
                        f'(mismo suministro y periodo); se tomó solo la primera.')
        if filas_sin_fecha:
            mensaje += f' ⚠️ {filas_sin_fecha} filas tienen FECLEC con un formato no reconocido.'
        if filas_sin_coordenada:
            mensaje += (f' ⚠️ {filas_sin_coordenada} filas quedaron sin coordenadas válidas '
                        f'(no se verán en el mapa).')
        if operadores_aproximados:
            nombres_por_id = {e['id']: e['nombre'] for e in memoria_empleados}
            corregidos = [f"{op} → {nombres_por_id.get(id_emp, id_emp)}"
                          for op, id_emp in sorted(operadores_aproximados.items())]
            mensaje += (f' ℹ️ {len(corregidos)} operadores se enlazaron corrigiendo una letra del nombre: '
                        f'{"; ".join(corregidos[:5])}{"..." if len(corregidos) > 5 else ""}.')
        if operadores_sin_enlazar:
            mensaje += (f' ⚠️ {len(operadores_sin_enlazar)} operadores no se pudieron enlazar '
                        f'con un empleado: {", ".join(sorted(operadores_sin_enlazar)[:5])}'
                        f'{"..." if len(operadores_sin_enlazar) > 5 else ""}. '
                        f'Confírmalos en la ventana que se abrirá (no hace falta volver a subir el archivo).')

        # Operarios sin empleado + sugerencias, para confirmarlos con un clic en la web
        try:
            pendientes_por_confirmar = _operadores_sin_enlazar_con_sugerencias(
                memoria_empleados, solo=operadores_sin_enlazar)
        except Exception:
            app.logger.exception("[MATRIZ CSV] No se pudieron calcular las sugerencias de operarios")
            pendientes_por_confirmar = []

        return jsonify({
            'success': True,
            'mensaje': mensaje,
            'insertados': cantidad_insertados,
            'duplicados': filas_omitidas + filas_repetidas_archivo,
            'reemplazados': filas_reemplazadas,
            'protegidos': filas_protegidas,
            'sin_fecha': filas_sin_fecha,
            'sin_coordenada': filas_sin_coordenada,
            'operadores_sin_enlazar': sorted(operadores_sin_enlazar),
            'operadores_aproximados': sorted(operadores_aproximados),
            'pendientes_por_confirmar': pendientes_por_confirmar
        }), 200
 
    except Exception as e:
        db.session.rollback()
        app.logger.exception(f"[MATRIZ CSV] Error procesando el archivo: {e}")
        return jsonify({'error': 'Ocurrió un error interno al procesar el CSV.'}), 500


@app.route('/obtener_operarios_matriz', methods=['GET'])
def obtener_operarios_matriz():
    try:
        # Consultar todos los nombres de operadores únicos que no sean nulos
        operarios_db = db.session.query(MatrizValidacion.operador).filter(MatrizValidacion.operador != None).distinct().all()
        # Convertir la lista de tuplas en una lista simple de strings limpios
        lista_operarios = sorted([op[0].strip() for op in operarios_db if op[0].strip()])
        return jsonify({'success': True, 'operarios': lista_operarios})
    except Exception as e:
        print(f"[ERROR] No se pudieron obtener los operarios: {e}")
        return jsonify({'success': False, 'operarios': []})


@app.route('/obtener_lecturas', methods=['GET'])
def obtener_lecturas():
    page = request.args.get('page', 1, type=int)
    operador_filtro = request.args.get('operador', '').strip()
    fecha_filtro = request.args.get('fecha', '').strip() # Viene en formato YYYY-MM-DD
    per_page = 10

    query = MatrizValidacion.query

    # 1. Aplicar filtro de operario
    if operador_filtro and operador_filtro.upper() != 'TODOS':
        query = query.filter(MatrizValidacion.operador.ilike(f'%{operador_filtro}%'))

    # 2. Aplicar filtro de fecha
    if fecha_filtro:
        try:
            # El input type="date" envía YYYY-MM-DD, pero en el CSV/BD está como DD/MM/YYYY
            fecha_obj = datetime.strptime(fecha_filtro, '%Y-%m-%d')
            fecha_formateada = fecha_obj.strftime('%d/%m/%Y')
            # Buscamos coincidencias exactas con la fecha del CSV
            query = query.filter(MatrizValidacion.feclec == fecha_formateada)
        except ValueError:
            pass # Si la fecha viene en un formato extraño, la ignoramos

    query = query.order_by(MatrizValidacion.id_matriz.desc())
    paginated = query.paginate(page=page, per_page=per_page, error_out=False)

    lecturas = []
    for item in paginated.items:
        lecturas.append({
            'id': item.id_matriz,
            'clicodfac': item.clicodfac or '-',
            'medcodygo': item.medcodygo or '-',
            'lectura': item.lectura or '-',
            'feclec': item.feclec or '-',
            'estado': item.estado or 'PENDIENTE'
        })

    return jsonify({
        'lecturas': lecturas,
        'total': paginated.total,
        'pages': paginated.pages,
        'current_page': page,
        'per_page': per_page
    })


DIAS_REENVIO_MATRIZ = 2   # lo DESCARGADO en estos días se reenvía si la respuesta anterior se perdió


@app.route('/api/descargar_matriz/<int:user_id>', methods=['GET'])
def descargar_matriz(user_id):
    """
    Entrega al operario SUS órdenes, buscando por id_empleado (se enlazó al subir el CSV).
    Ya no compara nombres aquí: el resultado no depende de cómo vino escrito el nombre
    ese día ni de quién descargó primero.
    Si una descarga anterior se cortó (mala señal, timeout), lo ya DESCARGADO en los
    últimos días se vuelve a enviar: la app debe guardarlo por id_matriz sin pisar lo
    que ya tenga trabajado.
    """
    try:
        usuario = Usuario.query.get(user_id)
        if not usuario:
            return jsonify({'success': False, 'message': 'Usuario no encontrado.'}), 404
        if not usuario.id_empleado:
            return jsonify({'success': False,
                            'message': 'Tu usuario no tiene un empleado asignado. Avisa al supervisor.'}), 404

        # Autocorrección: si el supervisor ya registró al empleado, corrigió su nombre o
        # confirmó el operario, las órdenes pendientes sin empleado se enlazan aquí mismo.
        try:
            hay_sin_enlazar = (db.session.query(MatrizValidacion.id_matriz)
                               .filter(MatrizValidacion.id_empleado.is_(None),
                                       MatrizValidacion.estado == 'PENDIENTE')
                               .first())
            if hay_sin_enlazar:
                _reenlazar_sin_empleado(solo_pendientes=True)
                db.session.commit()
        except Exception:
            db.session.rollback()
            app.logger.exception("[DESCARGA MATRIZ] No se pudo reenlazar (se continúa con la descarga)")

        desde = datetime.now(LIMA_TZ).replace(tzinfo=None) - timedelta(days=DIAS_REENVIO_MATRIZ)
        registros = (MatrizValidacion.query
                     .filter(MatrizValidacion.id_empleado == usuario.id_empleado)
                     .filter(or_(MatrizValidacion.estado == 'PENDIENTE',
                                 and_(MatrizValidacion.estado == 'DESCARGADO',
                                      MatrizValidacion.fecha_subida >= desde)))
                     .order_by(MatrizValidacion.id_matriz)
                     .all())

        if not registros:
            # No es un error: simplemente no hay órdenes para este operario.
            sin_asignar = (MatrizValidacion.query
                           .filter(MatrizValidacion.id_empleado.is_(None),
                                   MatrizValidacion.estado == 'PENDIENTE')
                           .count())
            mensaje = 'No tienes órdenes pendientes por ahora.'
            if sin_asignar:
                mensaje += (f' Hay {sin_asignar} órdenes cargadas sin operario asignado: '
                            f'si esperabas carga, avisa al supervisor.')
            app.logger.info(f"[DESCARGA MATRIZ] user={user_id} emp={usuario.id_empleado}: 0 órdenes "
                            f"(sin asignar en el sistema: {sin_asignar})")
            return jsonify({'success': True, 'data': [], 'message': mensaje}), 200

        nuevas = 0
        for registro in registros:
            if registro.estado == 'PENDIENTE':
                registro.estado = 'DESCARGADO'
                nuevas += 1
        db.session.commit()

        app.logger.info(f"[DESCARGA MATRIZ] user={user_id} emp={usuario.id_empleado}: "
                        f"{len(registros)} órdenes ({nuevas} nuevas, {len(registros) - nuevas} reenviadas)")

        data = [{
            'id_matriz': a.id_matriz,
            'clicodfac': a.clicodfac or '-',
            'medcodygo': a.medcodygo or '-',
            'lectura': a.lectura or '-',
            'feclec': a.feclec or '-',
            'estado': a.estado,
            'obs1': a.obs1 or '',
            'newmed': a.newmed or ''
        } for a in registros]

        return jsonify({
            'success': True,
            'data': data,
            'message': f'Se descargaron {len(data)} órdenes ({nuevas} nuevas).'
        }), 200

    except Exception:
        db.session.rollback()
        app.logger.exception(f"[DESCARGA MATRIZ] Error user={user_id}")
        return jsonify({'success': False,
                        'message': 'Error del servidor al descargar. Intenta de nuevo en un momento.'}), 500


@app.route('/api/actualizar_revalidacion', methods=['POST'])
def actualizar_revalidacion():
    try:
        data = request.get_json()
        
        if not data:
            return jsonify({'success': False, 'message': 'No se recibieron datos válidos.'}), 400

        # 1. Extraer los datos enviados desde la app móvil (Retrofit)
        id_matriz = data.get('idMatriz')
        estado = data.get('estado')
        nueva_lect = data.get('nuevaLec')
        nueva_obs = data.get('nuevaObs')
        nuevo_med = data.get('nuevoMed')
        fecha_validacion = data.get('fechaHoraCalculada')

        if not id_matriz or not estado:
            return jsonify({'success': False, 'message': 'Faltan parámetros obligatorios (idMatriz o estado).'}), 400

        # 2. Buscar el registro exacto en la base de datos usando SQLAlchemy
        registro = MatrizValidacion.query.get(id_matriz)
        
        if not registro:
            return jsonify({'success': False, 'message': f'El registro {id_matriz} no existe.'}), 404

        # 3. Lógica limpia para convertir strings vacíos ("") en NULL (None en Python)
        # Esto asegura que si el técnico no modificó nada, se guarde como NULL en MySQL/SQL Server
        registro.estado = estado.upper()
        registro.nueva_lect = nueva_lect.strip() if nueva_lect and nueva_lect.strip() != "" else None
        registro.nueva_obs = nueva_obs.strip() if nueva_obs and nueva_obs.strip() != "" else None
        registro.nuevo_med = nuevo_med.strip() if nuevo_med and nuevo_med.strip() != "" else None
        registro.fecha_validacion = fecha_validacion.strip() if fecha_validacion and fecha_validacion.strip() != "" else None

        # 4. Guardar los cambios definitivamente
        db.session.commit()
        print(f"[DEBUG] Suministro {id_matriz} actualizado correctamente a estado: {estado.upper()}")

        return jsonify({
            'success': True,
            'message': f'Registro actualizado exitosamente a {estado.upper()}.'
        }), 200

    except Exception as e:
        # 5. Si algo falla, revertimos el cambio para proteger la base de datos (igual que en tu código)
        db.session.rollback()
        print(f"[ERROR BACKEND] Error actualizando revalidación: {e}")
        return jsonify({'success': False, 'message': f'Error interno: {str(e)}'}), 500


@app.route('/api/operarios_por_fecha', methods=['GET'])
def get_operarios_por_fecha():
    fecha_html = request.args.get('fecha') # Viene como '2026-06-11'
    
    if not fecha_html:
        return jsonify([])

    try:
        # 1. Convertimos la fecha de 'YYYY-MM-DD' a 'DD/MM/YYYY' (el formato de tu CSV)
        fecha_obj = datetime.strptime(fecha_html, '%Y-%m-%d')
        fecha_db = fecha_obj.strftime('%d/%m/%Y') 
        
        # 2. Buscamos usando la fecha ya formateada
        operarios = db.session.query(MatrizValidacion.operador)\
            .filter(MatrizValidacion.feclec == fecha_db)\
            .distinct().all()

        # Convertir a lista de strings
        lista_operarios = [op[0] for op in operarios if op[0]]
        
        return jsonify(lista_operarios), 200

    except Exception as e:
        print(f"Error parseando fecha: {e}")
        return jsonify([])


@app.route('/api/matriz_revision', methods=['GET'])
def get_matriz_revision():
    fecha_html = request.args.get('fecha')
    operario = request.args.get('operario')
    estado_filtro = request.args.get('estado')
    page = request.args.get('page', 1, type=int) # Recibimos la página actual
    per_page = 15 # Cantidad de registros por página

    # Lógica de estado ('TODOS' devuelve todos los estados; vacío mantiene 'POR MODIFICAR')
    estado_clean = (estado_filtro or '').strip().upper()
    query = MatrizValidacion.query
    if estado_clean != 'TODOS':
        estado_busqueda = estado_clean if estado_clean else 'POR MODIFICAR'
        query = query.filter(MatrizValidacion.estado == estado_busqueda)

    if fecha_html:
        try:
            fecha_obj = datetime.strptime(fecha_html, '%Y-%m-%d')
            fecha_db = fecha_obj.strftime('%d/%m/%Y')
            query = query.filter(MatrizValidacion.feclec == fecha_db)
        except Exception as e:
            print(f"Error parseando fecha: {e}")
    
    if operario:
        query = query.filter(MatrizValidacion.operador == operario)

    # Ordenar y PAGINAR
    query = query.order_by(MatrizValidacion.id_matriz.desc())
    paginated = query.paginate(page=page, per_page=per_page, error_out=False)

    data = [{
        'id_matriz': r.id_matriz,
        'suministro': r.clicodfac or '-',
        # --- NUEVOS CAMPOS AGREGADOS ---
        'ciclo': r.ciclo or '-',
        'carga': r.carga or '-',
        'periodo': r.periodo or '-',
        # -------------------------------
        'newmed': r.newmed or '-',
        'lectura_nueva': r.nueva_lect or r.lectura or '-', 
        'observacion_nueva': r.nueva_obs or r.obs1 or 'SIN OBSERVACIÓN',
        'estado': r.estado,
        'feclec': r.feclec or ''
    } for r in paginated.items] # Extraemos solo los items de la página actual

    return jsonify({
        'success': True, 
        'data': data,
        'total': paginated.total,
        'pages': paginated.pages,
        'current_page': page,
        'per_page': per_page
    }), 200


@app.route('/api/cambiar_estado_revision', methods=['POST'])
def cambiar_estado_revision():
    try:
        data = request.get_json()
        id_matriz = data.get('id_matriz')
        nuevo_estado = data.get('estado') # Recibirá 'MODIFICADO' o 'RECHAZADO'

        if not id_matriz or not nuevo_estado:
            return jsonify({'success': False, 'message': 'Faltan parámetros obligatorios.'}), 400

        # Buscar el registro exacto en la tabla matriz_validacion
        registro = MatrizValidacion.query.get(id_matriz)
        if not registro:
            return jsonify({'success': False, 'message': 'El registro no existe en la base de datos.'}), 404

        # Actualizar el estado
        registro.estado = nuevo_estado.upper()
        
        # Guardar definitivamente en la BD
        db.session.commit()
        print(f"[DEBUG] Registro {id_matriz} actualizado exitosamente a: {nuevo_estado.upper()}")

        return jsonify({
            'success': True, 
            'message': f'Suministro actualizado correctamente a {nuevo_estado.upper()}.'
        }), 200

    except Exception as e:
        db.session.rollback()
        print(f"[ERROR] Error al cambiar estado en revisión: {e}")
        return jsonify({'success': False, 'message': f'Error interno: {str(e)}'}), 500


@app.route('/api/avance_validacion', methods=['GET'])
def get_avance_validacion():
    fecha_html = request.args.get('fecha')
    operario_filtro = request.args.get('operario', '').strip()

    if not fecha_html:
        return jsonify({'success': False, 'error': 'La fecha es obligatoria para calcular el avance.'}), 400

    try:
        # Transformar YYYY-MM-DD a DD/MM/YYYY para tu base de datos
        fecha_obj = datetime.strptime(fecha_html, '%Y-%m-%d')
        fecha_db = fecha_obj.strftime('%d/%m/%Y')
    except ValueError:
        return jsonify({'success': False, 'error': 'Formato de fecha inválido.'}), 400

    # Magia de SQLAlchemy: Contar total y contar solo los validados/modificados
    query = db.session.query(
        MatrizValidacion.operador,
        func.count(MatrizValidacion.id_matriz).label('total'),
        func.sum(
            case(
                (MatrizValidacion.estado.in_(['VALIDADO']), 1), 
                else_=0
            )
        ).label('procesados')
    ).filter(MatrizValidacion.feclec == fecha_db)

    # Si escribió un operario, filtramos. Si no, trae todos los del día.
    if operario_filtro and operario_filtro.upper() != 'TODOS':
        query = query.filter(MatrizValidacion.operador.ilike(f'%{operario_filtro}%'))

    # Agrupamos por el nombre del operario para sacar el resumen de cada uno
    query = query.group_by(MatrizValidacion.operador).order_by(MatrizValidacion.operador)

    resultados = query.all()

    datos_avance = []
    for row in resultados:
        datos_avance.append({
            'operario': row.operador or 'SIN ASIGNAR',
            'total': row.total or 0,
            'procesados': row.procesados or 0
        })

    return jsonify({'success': True, 'data': datos_avance})



# ==========================================
# 1. RUTA PARA PREVISUALIZAR EN LA WEB
# ==========================================
@app.route('/api/reportes/previsualizar', methods=['POST'])
def previsualizar_reporte():
    data = request.json
    operarios = data.get('operarios', [])
    estado = data.get('estado', 'TODOS')

    query = MatrizValidacion.query

    # Filtros
    if operarios and "TODOS" not in operarios:
        query = query.filter(MatrizValidacion.operador.in_(operarios))
    if estado and estado != "TODOS":
        query = query.filter(MatrizValidacion.estado == estado)

    # Limitamos a 50 para no colgar la web en la previsualización
    resultados = query.limit(50).all() 

    datos = [{
        "clicodfac": r.clicodfac or "-",
        # --- NUEVOS CAMPOS AGREGADOS ---
        "ciclo": r.ciclo or "-",
        "carga": r.carga or "-",
        "periodo": r.periodo or "-",
        # -------------------------------
        "medcodygo": r.medcodygo or "-",
        "lectura": r.lectura or "-",
        "feclec": r.feclec or "-",
        "operador": r.operador or "-",
        "estado": r.estado or "-",
        "nueva_lect": r.nueva_lect or "-",
        "nuevo_med": r.nuevo_med or "-"
    } for r in resultados]

    # Contamos el total real sin el límite
    total_registros = query.count()

    return jsonify({"success": True, "data": datos, "total": total_registros})

# ==========================================
# 2. RUTA PARA GENERAR EL EXCEL PROFESIONAL
# ==========================================
@app.route('/api/reportes/descargar', methods=['POST'])
def descargar_excel():
    data = request.json
    fecha_html = data.get('fecha') # Viene como 'YYYY-MM-DD'
    operarios = data.get('operarios', [])
    estado = data.get('estado', 'TODOS')

    query = MatrizValidacion.query

    # 1. Filtro de Fecha (Reutilizando tu lógica de conversión)
    if fecha_html:
        fecha_obj = datetime.strptime(fecha_html, '%Y-%m-%d')
        fecha_db = fecha_obj.strftime('%d/%m/%Y')
        query = query.filter(MatrizValidacion.feclec == fecha_db)

    # 2. Filtro de Operarios
    if operarios and "TODOS" not in operarios:
        query = query.filter(MatrizValidacion.operador.in_(operarios))
        
    # 3. Filtro de Estado
    if estado and estado != "TODOS":
        query = query.filter(MatrizValidacion.estado == estado)

    resultados = query.all()

    # Mapeo exacto solicitado
    df_data = []
    for r in resultados:
        df_data.append({
            "SUMINISTRO": r.clicodfac,
            # --- NUEVOS CAMPOS AGREGADOS ---
            "CICLO": r.ciclo,
            "CARGA": r.carga,
            "PERIODO": r.periodo,
            # -------------------------------
            "MEDIDOR": r.medcodygo,
            "FECHA LECTURA": r.feclec,
            "LECTURA DIGITADA": r.lectura,
            "OBS1 DIGITADA": r.obs1,
            "MEDIDOR DIGITADO": r.newmed,
            "LECTURISTA": r.operador,
            "FECHA REVALI": r.fecha_validacion.strftime('%Y-%m-%d %H:%M') if r.fecha_validacion else "",
            "ESTADO": r.estado,
            "NUEVA LECTURA": r.nueva_lect,
            "NUEVA OBS1": r.nueva_obs,
            "NUEVO MEDIDOR": r.nuevo_med
        })

    # Crear DataFrame de Pandas
    df = pd.DataFrame(df_data)

    # Generar Excel en Memoria
    output = BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, index=False, sheet_name='Data_Validacion')
        worksheet = writer.sheets['Data_Validacion']

        # Estilos corporativos (Cabecera Azul Oscuro, Letras Blancas)
        header_fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
        header_font = Font(color="FFFFFF", bold=True)
        thin_border = Border(left=Side(style='thin'), right=Side(style='thin'), top=Side(style='thin'), bottom=Side(style='thin'))

        # Aplicar estilos a la cabecera
        for col_num, cell in enumerate(worksheet[1], 1):
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal='center', vertical='center')
            cell.border = thin_border

        # Aplicar bordes a las filas y autoajustar el tamaño de las columnas mágicamente
        for column in worksheet.columns:
            max_length = 0
            col_letter = get_column_letter(column[0].column)
            
            for cell in column:
                cell.border = thin_border # Borde para toda la tabla
                try:
                    if len(str(cell.value)) > max_length:
                        max_length = len(str(cell.value))
                except:
                    pass
            
            # Ajuste de ancho con un poco de padding
            adjusted_width = (max_length + 3)
            worksheet.column_dimensions[col_letter].width = adjusted_width

    output.seek(0)
    
    # Retornar el archivo virtual como descarga
    return send_file(
        output, 
        download_name="Reporte_Operativo_Techdito.xlsx", 
        as_attachment=True, 
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )



# ==============================================================================
# MÓDULO: GESTIÓN DE CARTAS
# ==============================================================================

# Configuración de subidas (Crea la carpeta si no existe)
UPLOAD_FOLDER_CARTAS = os.path.join(app.root_path, 'static', 'uploads', 'cartas')
os.makedirs(UPLOAD_FOLDER_CARTAS, exist_ok=True)
ALLOWED_EXTENSIONS_CARTAS = {'pdf'}

def allowed_file_cartas(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS_CARTAS

# ==============================================================================
# GOOGLE CLOUD STORAGE HELPERS
# ==============================================================================
# IVARGAS - 11/07/2026
def get_gcs_client():
    if storage is None:
        raise RuntimeError("google-cloud-storage no está instalado. Instala google-cloud-storage en tu entorno.")

    credentials_file = app.config.get('GCS_CREDENTIALS_FILE')
    if credentials_file:
        if not os.path.exists(credentials_file):
            raise RuntimeError(f"Archivo de credenciales GCS no encontrado: {credentials_file}")
        credentials = Credentials.from_service_account_file(credentials_file)
        return storage.Client(credentials=credentials)

    return storage.Client()


def upload_pdf_to_gcs(local_path, blob_name):
    bucket_name = app.config.get('GCS_BUCKET_NAME')
    if not bucket_name:
        raise RuntimeError('La variable GCS_BUCKET_NAME no está configurada.')

    client = get_gcs_client()
    bucket = client.bucket(bucket_name)
    blob = bucket.blob(blob_name)
    blob.upload_from_filename(local_path, content_type='application/pdf')
    return blob.name


def get_signed_url(blob_name, as_attachment=False, filename=None):
    bucket_name = app.config.get('GCS_BUCKET_NAME')
    if not bucket_name:
        raise RuntimeError('La variable GCS_BUCKET_NAME no está configurada.')

    client = get_gcs_client()
    bucket = client.bucket(bucket_name)
    blob = bucket.blob(blob_name)
    expiration = timedelta(minutes=app.config.get('GCS_SIGNED_URL_EXPIRATION', 15))

    if as_attachment:
        if not filename:
            filename = os.path.basename(blob_name)
        return blob.generate_signed_url(
            expiration=expiration,
            version='v4',
            method='GET',
            response_disposition=f'attachment; filename="{filename}"'
        )

    return blob.generate_signed_url(
        expiration=expiration,
        version='v4',
        method='GET'
    )


def delete_blob_from_gcs(blob_name):
    """Elimina un archivo del bucket GCS."""
    bucket_name = app.config.get('GCS_BUCKET_NAME')
    if not bucket_name:
        raise RuntimeError('La variable GCS_BUCKET_NAME no está configurada.')

    try:
        client = get_gcs_client()
        bucket = client.bucket(bucket_name)
        blob = bucket.blob(blob_name)
        blob.delete()
        print(f"[OK] Eliminado de GCS: {blob_name}")
        return True
    except Exception as e:
        print(f"[AVISO] Error al eliminar de GCS: {e}")
        return False


def carta_to_dict(carta):
    datos = carta.to_dict()
    datos['ruta_pdf'] = url_for('obtener_documento_carta', carta_id=carta.id)
    datos['ruta_descarga'] = url_for('descargar_carta', carta_id=carta.id)
    return datos



# ========================================

# ==============================================================================
# 1. ANÁLISIS DE PDF LOCAL
# ==============================================================================
@app.route('/api/cartas/analizar-pdf', methods=['POST'])
def analizar_pdf_ocr():
    if 'archivo_pdf' not in request.files:
        return jsonify({"error": "No se adjuntó archivo"}), 400
        
    file = request.files['archivo_pdf']
    if file.filename == '':
        return jsonify({"error": "Archivo inválido"}), 400

    # --- ANÁLISIS DESHABILITADO TEMPORALMENTE ---
    # Se comenta la lógica de guardado temporal, lectura con PyMuPDF (fitz) y Regex.
    # Se retorna directamente los campos vacíos para forzar el llenado manual en el sistema.
    r"""
    temp_path = os.path.join(tempfile.gettempdir(), secure_filename(file.filename))
    file.save(temp_path)

    try:
        import fitz  
        import re
        
        doc = fitz.open(temp_path)
        texto_extraido = doc[0].get_text()
        doc.close()
        os.remove(temp_path)

        if len(texto_extraido.strip()) < 15:
            return jsonify({
                "exito": True, 
                "datos": {"numero_carta": "", "asunto": ""}, 
                "alerta": "Documento escaneado detectado. Por favor, digite el Número y Asunto manualmente."
            }), 200

        datos_sugeridos = {"numero_carta": "", "asunto": ""}
        
        match_carta = re.search(r'CARTA\s*(?:N[°|º|.]?|NRO[.]?)?\s*([0-9A-Za-z-]+)', texto_extraido, re.IGNORECASE)
        if match_carta:
            datos_sugeridos["numero_carta"] = "Carta N° " + match_carta.group(1).strip()

        match_asunto = re.search(r'Asunto[:\s]+([^\n]+)', texto_extraido, re.IGNORECASE)
        if match_asunto:
            datos_sugeridos["asunto"] = match_asunto.group(1).strip()

        return jsonify({"exito": True, "datos": datos_sugeridos}), 200

    except Exception as e:
        if os.path.exists(temp_path): os.remove(temp_path)
        print(f"⚠️ [AVISO] Fallo en la lectura del PDF local: {e}")
        return jsonify({"exito": True, "datos": {"numero_carta": "", "asunto": ""}}), 200
    """

    # Retorno directo que el frontend interpretará para abrir el formulario vacío
    return jsonify({"exito": True, "datos": {"numero_carta": "", "asunto": ""}}), 200

def _resumen_referencias(carta):
    """Devuelve {'ids': [...], 'numeros': 'C-001, C-002'} para la bitácora."""
    refs = list(carta.referencias_pasadas)
    return {
        "ids": sorted(r.id for r in refs),
        "numeros": ", ".join(r.numero_carta for r in refs) or "-"
    }

# ---------------------------------------------------------
# 2. GUARDAR CARTA Y ARMAR EL HILO
# ---------------------------------------------------------

# --ivargas 
@app.route('/api/cartas/registrar', methods=['POST'])
@requiere_login
def registrar_carta():
    temp_filepath = None
    try:
        numero_carta = (request.form.get('numero_carta') or '').strip()
        asunto = (request.form.get('asunto') or '').strip().upper()
        tipo = request.form.get('tipo')
        fecha_str = request.form.get('fecha')
        fecha_limite_str = request.form.get('fecha_limite')
        estado_form = request.form.get('estado')
        referencia_id = request.form.get('carta_referencia_id')
        file = request.files.get('archivo_pdf')
 
        if not numero_carta or not asunto or tipo not in ['EMITIDA', 'RECIBIDA']:
            return jsonify({"error": "Número, asunto y flujo son obligatorios."}), 400
 
        if not file or not allowed_file_cartas(file.filename):
            return jsonify({"error": "Debe adjuntar un documento PDF válido"}), 400
 
        # Aviso claro en vez del error de MySQL por el UNIQUE de numero_carta
        if Carta.query.filter_by(numero_carta=numero_carta).first():
            return jsonify({"error": f"Ya existe un documento registrado con el número '{numero_carta}'."}), 400
 
        fecha_obj = datetime.strptime(fecha_str, '%Y-%m-%d').date() if fecha_str else None
        fecha_limite_obj = datetime.strptime(fecha_limite_str, '%Y-%m-%d').date() if fecha_limite_str else None
 
        # ----- Subida a GCS -----
        filename = secure_filename(file.filename)
        nombre_unico = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{filename}"
        temp_filepath = os.path.join(tempfile.gettempdir(), nombre_unico)
        file.save(temp_filepath)
 
        blob_name = f"cartas/{nombre_unico}"
        upload_pdf_to_gcs(temp_filepath, blob_name)
 
        try:
            if os.path.exists(temp_filepath):
                os.remove(temp_filepath)
        except Exception as e_temp:
            app.logger.warning(f"[CARTAS] No se pudo eliminar el temporal: {e_temp}")
 
        # ----- Alta en BD -----
        nueva_carta = Carta(
            numero_carta=numero_carta,
            asunto=asunto,
            tipo=tipo,
            fecha_emision=fecha_obj if tipo == 'EMITIDA' else None,
            fecha_recepcion=fecha_obj if tipo == 'RECIBIDA' else None,
            fecha_limite=fecha_limite_obj,
            ruta_pdf=blob_name,
            estado=estado_form
        )
        db.session.add(nueva_carta)
        db.session.flush()
 
        # ----- Referencias -----
        if referencia_id:
            lista_ids = [r.strip() for r in referencia_id.split(',') if r.strip().isdigit()]
            for ref_id in lista_ids:
                carta_origen = Carta.query.get(int(ref_id))
                if not carta_origen:
                    continue
 
                nueva_carta.referencias_pasadas.append(carta_origen)
 
                if tipo == 'EMITIDA' and carta_origen.tipo == 'RECIBIDA' and carta_origen.estado == 'PENDIENTE':
                    carta_origen.estado = 'ATENDIDA'
                    registrar_bitacora('EDITAR', 'CARTA', carta_origen.id,
                                       f"Estado de {carta_origen.numero_carta} cambiado automáticamente al ser "
                                       f"respondida por {numero_carta}",
                                       antes={'estado': 'PENDIENTE'}, despues={'estado': 'ATENDIDA'})
 
        refs = _resumen_referencias(nueva_carta)
        datos_nuevos = foto(nueva_carta)
        datos_nuevos['referencias'] = refs['numeros']
 
        registrar_bitacora('CREAR', 'CARTA', nueva_carta.id,
                           f"Registró el documento {numero_carta} ({tipo}) — {asunto[:120]} "
                           f"| Referencias: {refs['numeros']}",
                           despues=datos_nuevos)
 
        db.session.commit()
        return jsonify({"exito": True, "mensaje": "Documento registrado correctamente"}), 201
 
    except Exception as e:
        if temp_filepath and os.path.exists(temp_filepath):
            try:
                os.remove(temp_filepath)
            except Exception:
                pass
        traceback.print_exc()
        return error_interno(e)


# ==============================================================================
# LISTAR CARTAS
# ==============================================================================
@app.route('/api/cartas/listar', methods=['GET'])
@requiere_login
def listar_cartas():
    try:
        page = request.args.get('page', 1, type=int)
        search = request.args.get('search', '').strip()
        tipo = request.args.get('tipo', '').strip()
        estado = request.args.get('estado', '').strip()
        solo_vencidas = request.args.get('solo_vencidas', '').strip() == '1'
        sort_by = request.args.get('sort_by', 'fecha').strip()
        sort_dir = request.args.get('sort_dir', 'desc').strip()

        hoy_crt = date.today()
        # Estadísticas globales rápidas para KPIs de Control Documental (1 sola consulta)
        st_row = db.session.query(
            func.count(Carta.id).label('total'),
            func.sum(case((Carta.tipo == 'RECIBIDA', 1), else_=0)).label('recibidas'),
            func.sum(case((Carta.tipo == 'EMITIDA', 1), else_=0)).label('emitidas'),
            func.sum(case((Carta.estado == 'PENDIENTE', 1), else_=0)).label('pendientes'),
            func.sum(case((Carta.estado == 'ATENDIDA', 1), else_=0)).label('atendidas'),
            func.sum(case((Carta.estado == 'ARCHIVADA', 1), else_=0)).label('archivadas'),
            func.sum(case((and_(Carta.estado == 'PENDIENTE', Carta.fecha_limite.isnot(None), Carta.fecha_limite < hoy_crt), 1), else_=0)).label('vencidas'),
        ).first()
        stats = {
            "total": int(st_row.total or 0),
            "recibidas": int(st_row.recibidas or 0),
            "emitidas": int(st_row.emitidas or 0),
            "pendientes": int(st_row.pendientes or 0),
            "atendidas": int(st_row.atendidas or 0),
            "archivadas": int(st_row.archivadas or 0),
            "vencidas": int(st_row.vencidas or 0),
        } if st_row else {"total": 0, "recibidas": 0, "emitidas": 0, "pendientes": 0, "atendidas": 0, "archivadas": 0, "vencidas": 0}

        query = Carta.query

        if search:
            query = query.filter(db.or_(
                Carta.numero_carta.ilike(f'%{search}%'),
                Carta.asunto.ilike(f'%{search}%')
            ))
        if tipo:
            query = query.filter(Carta.tipo == tipo)
        if estado:
            query = query.filter(Carta.estado == estado)
        if solo_vencidas:
            query = query.filter(
                Carta.estado == 'PENDIENTE',
                Carta.fecha_limite.isnot(None),
                Carta.fecha_limite < hoy_crt
            )

        if sort_by == 'fecha':
            columna_virtual_fecha = case(
                (Carta.tipo == 'EMITIDA', Carta.fecha_emision),
                else_=Carta.fecha_recepcion
            )
            query = query.order_by(columna_virtual_fecha.asc() if sort_dir == 'asc' else columna_virtual_fecha.desc())
        elif sort_by == 'fecha_limite':
            query = query.order_by(Carta.fecha_limite.asc() if sort_dir == 'asc' else Carta.fecha_limite.desc())
        elif hasattr(Carta, sort_by):
            columna = getattr(Carta, sort_by)
            query = query.order_by(columna.asc() if sort_dir == 'asc' else columna.desc())
        else:
            query = query.order_by(Carta.id.desc())

        paginacion = query.paginate(page=page, per_page=10, error_out=False)
        datos = [carta_to_dict(carta) for carta in paginacion.items]

        meta = {
            "total_items": paginacion.total,
            "total_pages": paginacion.pages,
            "current_page": paginacion.page,
            "has_next": paginacion.has_next,
            "has_prev": paginacion.has_prev
        }
        return jsonify({"exito": True, "datos": datos, "meta": meta, "stats": stats}), 200
 
    except Exception as e:
        return error_interno(e)
    
# ==============================================================================
# OBTENER CARTAS PARA EL BUSCADOR DEL MODAL
# ==============================================================================
@app.route('/api/cartas/todas-basico', methods=['GET'])
@requiere_login
def listar_cartas_basico():
    try:
        cartas = (db.session.query(Carta.id, Carta.numero_carta, Carta.asunto)
                  .order_by(Carta.id.desc()).all())
        datos = [{"id": c.id, "numero_carta": c.numero_carta, "asunto": c.asunto} for c in cartas]
        return jsonify({"exito": True, "datos": datos}), 200
    except Exception as e:
        return error_interno(e)


# IVARGAS - 11/07/2026
# ========================================
@app.route('/api/cartas/documento/<int:carta_id>', methods=['GET'])
@requiere_login
def obtener_documento_carta(carta_id):
    try:
        carta = Carta.query.get_or_404(carta_id)
        if not carta.ruta_pdf:
            return jsonify({"error": "No se encontró un documento asociado a esta carta."}), 404
 
        signed_url = get_signed_url(carta.ruta_pdf)
 
        # Si también quieres registrar cada VISUALIZACIÓN, descomenta estas líneas.
        # Genera bastantes registros, por eso viene apagado.
        # registrar_bitacora('VER', 'CARTA', carta.id, f"Abrió el PDF de {carta.numero_carta}")
        # db.session.commit()
 
        return jsonify({"exito": True, "url": signed_url}), 200
 
    except Exception as e:
        return error_interno(e)
    

@app.route('/api/cartas/descargar/<int:carta_id>', methods=['GET'])
@requiere_login
def descargar_carta(carta_id):
    try:
        carta = Carta.query.get_or_404(carta_id)
        if not carta.ruta_pdf:
            return jsonify({"error": "No se encontró un documento asociado a esta carta."}), 404
 
        filename = os.path.basename(carta.ruta_pdf)
        signed_url = get_signed_url(carta.ruta_pdf, as_attachment=True, filename=filename)
 
        registrar_bitacora('DESCARGAR', 'CARTA', carta.id,
                           f"Descargó el PDF de {carta.numero_carta}")
        db.session.commit()
 
        return redirect(signed_url)
 
    except Exception as e:
        return error_interno(e)
 


@app.route('/api/cartas/eliminar/<int:carta_id>', methods=['DELETE'])
@requiere_login
# @requiere_rol('ADMIN')   # 👈 descomenta si solo ciertos roles pueden eliminar
def eliminar_carta(carta_id):
    try:
        carta = Carta.query.get_or_404(carta_id)
 
        # 📸 Copia completa ANTES de borrar (queda guardada en la bitácora)
        datos_antes = foto(carta)
        refs = _resumen_referencias(carta)
        datos_antes['referencias'] = refs['numeros']
        ruta_pdf = carta.ruta_pdf
        numero = carta.numero_carta
 
        # Desvincular referencias en ambos sentidos
        carta.referencias_pasadas.clear()
        for hijo in carta.referencias_futuras.all():
            hijo.referencias_pasadas.remove(carta)
 
        registrar_bitacora('ELIMINAR', 'CARTA', carta_id,
                           f"Eliminó el documento {numero} (referencias: {refs['numeros']})",
                           antes=datos_antes)
 
        db.session.delete(carta)
        db.session.commit()
 
        # El archivo se borra de GCS solo si la BD confirmó el borrado
        if ruta_pdf:
            delete_blob_from_gcs(ruta_pdf)
 
        return jsonify({"exito": True, "mensaje": "Carta eliminada correctamente"}), 200
 
    except Exception as e:
        traceback.print_exc()
        return error_interno(e)


@app.route('/api/cartas/actualizar/<int:carta_id>', methods=['PUT'])
@requiere_login
def actualizar_carta(carta_id):
    temp_filepath = None
    try:
        carta = Carta.query.get_or_404(carta_id)
 
        # 📸 Foto ANTES de tocar nada
        antes = foto(carta)
        refs_antes = _resumen_referencias(carta)
        pdf_anterior = carta.ruta_pdf
 
        numero_carta = request.form.get('numero_carta')
        asunto = request.form.get('asunto')
        tipo = request.form.get('tipo')
        fecha_str = request.form.get('fecha')
        fecha_limite_str = request.form.get('fecha_limite')
        estado_form = request.form.get('estado')
        referencia_id = request.form.get('carta_referencia_id')
        file = request.files.get('archivo_pdf')
 
        if numero_carta:
            carta.numero_carta = numero_carta.strip()
        if asunto:
            carta.asunto = asunto.strip().upper()
        if tipo in ['EMITIDA', 'RECIBIDA']:
            carta.tipo = tipo
        if estado_form in ['PENDIENTE', 'ATENDIDA', 'ARCHIVADA']:
            carta.estado = estado_form
 
        if fecha_str:
            try:
                fecha_obj = datetime.strptime(fecha_str, '%Y-%m-%d').date()
                if carta.tipo == 'EMITIDA':
                    carta.fecha_emision = fecha_obj
                else:
                    carta.fecha_recepcion = fecha_obj
            except ValueError:
                app.logger.warning(f"[CARTAS] Formato de fecha inválido: {fecha_str}")
 
        if fecha_limite_str:
            try:
                carta.fecha_limite = datetime.strptime(fecha_limite_str, '%Y-%m-%d').date()
            except ValueError:
                app.logger.warning(f"[CARTAS] Formato de fecha límite inválido: {fecha_limite_str}")
 
        # ----- Referencias -----
        # El modal ya precarga los chips, así que lo que llegue aquí es la lista
        # completa y definitiva. Si llega vacía, el usuario quitó todas.
        if referencia_id is not None:
            carta.referencias_pasadas.clear()
 
            for ref_id in [r.strip() for r in referencia_id.split(',') if r.strip().isdigit()]:
                if int(ref_id) == carta.id:
                    continue  # una carta no puede referenciarse a sí misma
                carta_origen = Carta.query.get(int(ref_id))
                if not carta_origen:
                    continue
 
                carta.referencias_pasadas.append(carta_origen)
 
                if carta.tipo == 'EMITIDA' and carta_origen.tipo == 'RECIBIDA' and carta_origen.estado == 'PENDIENTE':
                    carta_origen.estado = 'ATENDIDA'
                    registrar_bitacora('EDITAR', 'CARTA', carta_origen.id,
                                       f"Estado de {carta_origen.numero_carta} cambiado automáticamente al ser "
                                       f"vinculada desde {carta.numero_carta}",
                                       antes={'estado': 'PENDIENTE'}, despues={'estado': 'ATENDIDA'})
 
        # ----- Reemplazo del PDF -----
        if file and allowed_file_cartas(file.filename):
            filename = secure_filename(file.filename)
            nombre_unico = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{filename}"
            temp_filepath = os.path.join(tempfile.gettempdir(), nombre_unico)
            file.save(temp_filepath)
 
            blob_name = f"cartas/{nombre_unico}"
            upload_pdf_to_gcs(temp_filepath, blob_name)
 
            try:
                if os.path.exists(temp_filepath):
                    os.remove(temp_filepath)
            except Exception as e_temp:
                app.logger.warning(f"[CARTAS] No se pudo eliminar el temporal: {e_temp}")
 
            carta.ruta_pdf = blob_name
 
            registrar_bitacora('EDITAR', 'CARTA', carta.id,
                               f"Reemplazó el PDF de {carta.numero_carta} por {file.filename}",
                               antes={'ruta_pdf': pdf_anterior},
                               despues={'ruta_pdf': blob_name})
 
        # ----- Bitácora de los campos y de las referencias -----
        refs_despues = _resumen_referencias(carta)
 
        registrar_bitacora('EDITAR', 'CARTA', carta.id,
                           f"Editó el documento {carta.numero_carta}",
                           antes=antes, despues=foto(carta))
 
        if refs_antes['ids'] != refs_despues['ids']:
            registrar_bitacora('EDITAR', 'CARTA_REFERENCIAS', carta.id,
                               f"Cambió las referencias de {carta.numero_carta}: "
                               f"antes [{refs_antes['numeros']}] → ahora [{refs_despues['numeros']}]",
                               antes={'referencias': refs_antes['numeros']},
                               despues={'referencias': refs_despues['numeros']})
 
        db.session.commit()
 
        # El PDF anterior se borra de GCS solo cuando el commit fue exitoso
        if file and allowed_file_cartas(file.filename) and pdf_anterior and pdf_anterior != carta.ruta_pdf:
            delete_blob_from_gcs(pdf_anterior)
 
        return jsonify({"exito": True, "mensaje": "Carta actualizada correctamente"}), 200
 
    except Exception as e:
        if temp_filepath and os.path.exists(temp_filepath):
            try:
                os.remove(temp_filepath)
            except Exception:
                pass
        traceback.print_exc()
        return error_interno(e)
# ========================================

# ==============================================================================
# OBTENER EL HILO COMPLETO DE UNA CARTA (EXPEDIENTE)
# ==============================================================================
@app.route('/api/cartas/hilo/<int:carta_id>', methods=['GET'])
@requiere_login
def obtener_hilo_carta(carta_id):
    try:
        carta_actual = Carta.query.get_or_404(carta_id)
        hilo_completo = [carta_actual]
        vistos = {carta_actual.id}
 
        def buscar_padres(carta):
            for padre in carta.referencias_pasadas:
                if padre.id not in vistos:
                    vistos.add(padre.id)
                    hilo_completo.append(padre)
                    buscar_padres(padre)
 
        def buscar_hijos(carta):
            # Antes se recorría TODA la tabla de cartas por cada nivel.
            # El backref 'referencias_futuras' hace la misma búsqueda en 1 consulta.
            for hijo in carta.referencias_futuras.all():
                if hijo.id not in vistos:
                    vistos.add(hijo.id)
                    hilo_completo.append(hijo)
                    buscar_hijos(hijo)
 
        buscar_padres(carta_actual)
        buscar_hijos(carta_actual)
 
        # Si una carta no tiene fecha, antes esto reventaba al ordenar
        def clave_fecha(c):
            f = c.fecha_emision if c.tipo == 'EMITIDA' else c.fecha_recepcion
            return f or date.min
 
        hilo_completo = sorted(hilo_completo, key=clave_fecha, reverse=True)
        datos = [carta_to_dict(c) for c in hilo_completo]
 
        return jsonify({"exito": True, "datos": datos}), 200
 
    except Exception as e:
        return error_interno(e)
    

@app.route('/api/cartas/detalle/<int:carta_id>', methods=['GET'])
@requiere_login
def obtener_detalle_carta(carta_id):
    try:
        carta = Carta.query.get_or_404(carta_id)
        datos = carta_to_dict(carta)
 
        fecha_registro = carta.fecha_emision if carta.tipo == 'EMITIDA' else carta.fecha_recepcion
        if not fecha_registro:
            fecha_registro = carta.fecha_emision or carta.fecha_recepcion
 
        datos['fecha_input'] = fecha_registro.strftime('%Y-%m-%d') if fecha_registro else ''
        datos['fecha_limite_input'] = carta.fecha_limite.strftime('%Y-%m-%d') if carta.fecha_limite else ''
 
        datos['referencias'] = [{
            "id": r.id,
            "numero_carta": r.numero_carta,
            "asunto": r.asunto or "",
            "tipo": r.tipo,
            "estado": r.estado
        } for r in carta.referencias_pasadas]
 
        return jsonify({"exito": True, "datos": datos}), 200
 
    except Exception as e:
        traceback.print_exc()
        return error_interno(e)


@app.route('/api/cartas/bitacora/<int:carta_id>', methods=['GET'])
@requiere_login
def bitacora_de_carta(carta_id):
    """Historial de quién creó, editó, descargó o eliminó este documento."""
    try:
        registros = (BitacoraAlmacen.query
                     .filter(BitacoraAlmacen.entidad.in_(['CARTA', 'CARTA_REFERENCIAS']),
                             BitacoraAlmacen.id_registro == str(carta_id))
                     .order_by(BitacoraAlmacen.id_bitacora.desc())
                     .limit(200).all())
 
        return jsonify({"exito": True, "datos": [{
            "fecha": b.fecha.strftime('%d-%m-%Y %H:%M:%S') if b.fecha else "-",
            "usuario": b.usuario_nombre or "-",
            "login": b.usuario_login or "-",
            "accion": b.accion,
            "descripcion": b.descripcion,
            "antes": json.loads(b.datos_antes) if b.datos_antes else None,
            "despues": json.loads(b.datos_despues) if b.datos_despues else None
        } for b in registros]}), 200
 
    except Exception as e:
        return error_interno(e)


######## PRODUCCION ########
def parse_fecha(fecha_str):
    if not fecha_str or str(fecha_str).strip() == "-":
        return None
    try:
        return datetime.strptime(str(fecha_str).strip(), "%d/%m/%Y").date()
    except ValueError:
        return None
 
 
def parse_hora(hora_str):
    if not hora_str or str(hora_str).strip() in ("-", ""):
        return None
    limpio = str(hora_str).strip()
    for formato in ("%H:%M:%S", "%H:%M"):
        try:
            return datetime.strptime(limpio, formato).time()
        except ValueError:
            pass
    return None
 
 
def parse_decimal(num_str):
    """Para ESTE, NORTE y otros decimales normales."""
    if num_str is None or str(num_str).strip() in ("-", ""):
        return None
    try:
        limpio = str(num_str).replace(",", ".").strip()
        limpio = re.sub(r'[^\d.-]', '', limpio)
        return float(limpio)
    except ValueError:
        return None
 
 
# ---------------------------------------------------------------------------
# COORDENADAS
# ---------------------------------------------------------------------------
def utm_a_latlon(este, norte, zona=17, hemisferio_sur=True):
    """Convierte UTM (WGS84) a (lat, lon). Sin librerías externas.
    Zona 17S = Chepén, Trujillo y toda la costa norte."""
    a = 6378137.0
    f = 1 / 298.257223563
    k0 = 0.9996
    e2 = f * (2 - f)
    ep2 = e2 / (1 - e2)
 
    x = este - 500000.0
    y = norte - 10000000.0 if hemisferio_sur else norte
 
    m = y / k0
    mu = m / (a * (1 - e2 / 4 - 3 * e2 ** 2 / 64 - 5 * e2 ** 3 / 256))
    e1 = (1 - math.sqrt(1 - e2)) / (1 + math.sqrt(1 - e2))
    phi1 = (mu
            + (3 * e1 / 2 - 27 * e1 ** 3 / 32) * math.sin(2 * mu)
            + (21 * e1 ** 2 / 16 - 55 * e1 ** 4 / 32) * math.sin(4 * mu)
            + (151 * e1 ** 3 / 96) * math.sin(6 * mu)
            + (1097 * e1 ** 4 / 512) * math.sin(8 * mu))
 
    sin1, cos1, tan1 = math.sin(phi1), math.cos(phi1), math.tan(phi1)
    n1 = a / math.sqrt(1 - e2 * sin1 ** 2)
    t1 = tan1 ** 2
    c1 = ep2 * cos1 ** 2
    r1 = a * (1 - e2) / (1 - e2 * sin1 ** 2) ** 1.5
    d = x / (n1 * k0)
 
    lat = phi1 - (n1 * tan1 / r1) * (
        d ** 2 / 2
        - (5 + 3 * t1 + 10 * c1 - 4 * c1 ** 2 - 9 * ep2) * d ** 4 / 24
        + (61 + 90 * t1 + 298 * c1 + 45 * t1 ** 2 - 252 * ep2 - 3 * c1 ** 2) * d ** 6 / 720)
    lon = (d
           - (1 + 2 * t1 + c1) * d ** 3 / 6
           + (5 - 2 * c1 + 28 * t1 - 3 * c1 ** 2 + 8 * ep2 + 24 * t1 ** 2) * d ** 5 / 120) / cos1
 
    lon0 = (zona - 1) * 6 - 180 + 3
    return round(math.degrees(lat), 8), round(lon0 + math.degrees(lon), 8)
 
 
def reparar_coordenada(valor, tipo):
    """Interpreta lat/lon escritas con coma, punto o rotas por Excel.
    Nunca devuelve un valor fuera de rango (en ese caso devuelve None)."""
    if valor is None:
        return None
    texto = str(valor).strip().replace('−', '-').replace('–', '-').replace('—', '-')
    if texto in ('', '-'):
        return None
 
    limite = 90 if tipo == 'latitud' else 180
 
    # 1) Intento directo: "-8.0815", "-8,0815", -8.0815 (número)
    try:
        v = float(texto.replace(',', '.'))
        if -limite <= v <= limite:
            return round(v, 8)
    except ValueError:
        pass
 
    # 2) Reconstrucción por dígitos (en Perú lat y lon siempre son negativas)
    digitos = re.sub(r'\D', '', texto)
    if not digitos:
        return None
    n_enteros = 2 if (tipo == 'longitud' or digitos.startswith('1')) else 1
    try:
        v = -float(f"{digitos[:n_enteros]}.{digitos[n_enteros:] or '0'}")
    except ValueError:
        return None
    return round(v, 8) if -limite <= v <= limite else None
 
 
def resolver_coordenadas(lat_txt, lon_txt, este, norte, ref=""):
    """Devuelve (lat, lon) confiables. Si hay UTM válido, se usa para verificar."""
    lat = reparar_coordenada(lat_txt, 'latitud')
    lon = reparar_coordenada(lon_txt, 'longitud')
 
    utm_valido = (este is not None and norte is not None
                  and 100000 <= este <= 900000 and 0 < norte < 10000000)
    if utm_valido:
        lat_utm, lon_utm = utm_a_latlon(este, norte)
        # Falta alguna o difiere más de ~1 km -> confiamos en el UTM
        if lat is None or lon is None or abs(lat - lat_utm) > 0.01 or abs(lon - lon_utm) > 0.01:
            if lat_txt not in (None, "", "-") or lon_txt not in (None, "", "-"):
                print(f"[produccion] {ref} coordenada corregida por UTM: "
                      f"{lat_txt!r},{lon_txt!r} -> {lat_utm},{lon_utm}")
            return lat_utm, lon_utm
 
    return lat, lon

def parse_fecha_hora(valor):
    """'15/09/2026 08:47' -> datetime. Si no trae hora, queda a las 00:00."""
    if valor is None or str(valor).strip() in ("", "-"):
        return None
 
    partes = str(valor).strip().replace("T", " ").split()
 
    fecha = parse_fecha(partes[0])
    if not fecha:
        return None
 
    hora = parse_hora(partes[1]) if len(partes) > 1 else None
    return datetime.combine(fecha, hora or time(0, 0))

def buscar_empleado_en_memoria(texto_nombre, memoria_empleados):
    """
    Devuelve el id_empleado cuyo nombre comparte al menos dos palabras con
    el texto. Si hay empate entre varios, devuelve None (no adivina).
 
    Es exactamente el criterio que ya usabas, solo extraído del bucle.
    """
    if not texto_nombre:
        return None
 
    palabras_csv = set(str(texto_nombre).upper().replace(',', ' ').split())
    if len(palabras_csv) < 2:
        return None
 
    mejor_coincidencia = 0
    candidatos = []
 
    for emp in memoria_empleados:
        coincidencias = len(palabras_csv & emp['palabras'])
        if coincidencias >= 2:
            if coincidencias > mejor_coincidencia:
                mejor_coincidencia = coincidencias
                candidatos = [emp['id']]
            elif coincidencias == mejor_coincidencia:
                candidatos.append(emp['id'])
 
    return candidatos[0] if len(candidatos) == 1 else None
 
# ---------------------------------------------------------------------------
# RUTA
# ---------------------------------------------------------------------------
@app.route('/cargar_produccion_csv', methods=['POST'])
def cargar_produccion_csv():
    try:
        datos_csv = request.get_json()
 
        # El JS envía por lotes como {"filas": [...]}. Se aceptan las dos
        # formas para no romper nada.
        if isinstance(datos_csv, dict):
            datos_csv = datos_csv.get('filas') or []
 
        if not datos_csv:
            return jsonify({"error": "No se recibieron datos"}), 400
 
        def txt(fila, clave):
            v = fila.get(clave)
            return "" if v is None else str(v).strip()
 
        # Nombre de la llave primaria, para el UPDATE masivo
        pk = Produccion.__mapper__.primary_key[0].name
 
        # ------------------------------------------------------------------
        # Registros que ya existen, buscados por código.
        # Se trae el id y los campos de digitación para poder completarlos,
        # y se guardan como diccionario para no depender de posiciones.
        # ------------------------------------------------------------------
        codigos_entrantes = [txt(f, "cod_perd") for f in datos_csv if txt(f, "cod_perd")]
 
        existentes_por_codigo = {}
        if codigos_entrantes:
            resultados = (db.session.query(
                              getattr(Produccion, pk),
                              Produccion.cod_perd,
                              Produccion.fecha_ini_dig,
                              Produccion.fecha_fin_dig,
                              Produccion.analista,
                              Produccion.id_analista)
                          .filter(Produccion.cod_perd.in_(codigos_entrantes)).all())
            for res in resultados:
                existentes_por_codigo[res[1]] = {
                    'id':            res[0],
                    'fecha_ini_dig': res[2],
                    'fecha_fin_dig': res[3],
                    'analista':      res[4],
                    'id_analista':   res[5],
                }
 
        # ------------------------------------------------------------------
        # Filas SIN cod_perd: se reconocen por suministro + actividad +
        # fecha + hora. Sin esto, resubir un mes las duplicaría todas.
        #
        # Solo se consulta si el archivo realmente trae filas sin código.
        # ------------------------------------------------------------------
        hay_filas_sin_codigo = any(not txt(f, "cod_perd") for f in datos_csv)
 
        existentes_por_clave = {}
        claves_repetidas = set()
 
        if hay_filas_sin_codigo:
            fechas_lote = [parse_fecha(f.get("fecha_fin")) for f in datos_csv]
            fechas_lote = [f for f in fechas_lote if f]
 
            if fechas_lote:
                filas_rango = (db.session.query(
                                   getattr(Produccion, pk),
                                   Produccion.suministro,
                                   Produccion.actividad,
                                   Produccion.fecha_fin,
                                   Produccion.hora_fin,
                                   Produccion.fecha_ini_dig,
                                   Produccion.fecha_fin_dig,
                                   Produccion.analista,
                                   Produccion.id_analista)
                               .filter(Produccion.fecha_fin.between(min(fechas_lote),
                                                                    max(fechas_lote))).all())
                for res in filas_rango:
                    clave = (str(res[1] or "").upper(), str(res[2] or "").upper(),
                             res[3], res[4])
                    if clave in existentes_por_clave:
                        claves_repetidas.add(clave)
                    else:
                        existentes_por_clave[clave] = {
                            'id':            res[0],
                            'fecha_ini_dig': res[5],
                            'fecha_fin_dig': res[6],
                            'analista':      res[7],
                            'id_analista':   res[8],
                        }
 
        # ------------------------------------------------------------------
        # Memoria de empleados (igual que tenías)
        # ------------------------------------------------------------------
        memoria_empleados = []
        for emp in Empleado.query.all():
            nombre_completo = f"{emp.nombres or ''} {emp.apellidos or ''}".upper().replace(',', ' ')
            memoria_empleados.append({'id': emp.id_empleado, 'palabras': set(nombre_completo.split())})
 
        # Para no repetir el emparejamiento del mismo nombre en cada fila
        cache_nombres = {}
 
        def id_por_nombre(nombre):
            if not nombre:
                return None
            clave_cache = nombre.strip().upper()
            if clave_cache not in cache_nombres:
                cache_nombres[clave_cache] = buscar_empleado_en_memoria(nombre, memoria_empleados)
            return cache_nombres[clave_cache]
 
        coordenadas_corregidas = 0
        nuevos_registros_a_guardar = []
 
        actualizaciones = []
        completados = 0
        ya_al_dia = 0
        no_identificadas = 0
        duplicados_archivo = 0
 
        # Códigos ya procesados en este mismo archivo (corrige el error A)
        codigos_de_este_lote = set()
 
        for fila in datos_csv:
            suministro = txt(fila, "suministro")
            if not suministro:
                continue
 
            cod_perd = txt(fila, "cod_perd")
 
            # Los tres campos de digitación (con hora)
            fecha_ini_dig = parse_fecha_hora(fila.get("fecha_ini_dig"))
            fecha_fin_dig = parse_fecha_hora(fila.get("fecha_fin_dig"))
            analista = txt(fila, "analista")
 
            fecha_fin_val = parse_fecha(fila.get("fecha_fin"))
            hora_fin_val = parse_hora(fila.get("hora_fin"))
 
            # --------------------------------------------------------------
            # ¿Este registro ya está en la base?
            # --------------------------------------------------------------
            existente = None
            if cod_perd:
                existente = existentes_por_codigo.get(cod_perd)
            else:
                clave = (suministro.upper(), txt(fila, "actividad").upper(),
                         fecha_fin_val, hora_fin_val)
                if clave in claves_repetidas:
                    # La misma combinación aparece más de una vez en la base:
                    # no se puede saber a cuál corresponde, se deja quieta.
                    no_identificadas += 1
                    continue
                existente = existentes_por_clave.get(clave)
 
            # --------------------------------------------------------------
            # YA EXISTE -> se completan los campos que están vacíos
            # --------------------------------------------------------------
            if existente:
                cambios = {}
 
                if fecha_ini_dig and existente['fecha_ini_dig'] is None:
                    cambios['fecha_ini_dig'] = fecha_ini_dig
 
                if fecha_fin_dig and existente['fecha_fin_dig'] is None:
                    cambios['fecha_fin_dig'] = fecha_fin_dig
 
                if analista and existente['analista'] in (None, ''):
                    cambios['analista'] = analista
                    id_a = id_por_nombre(analista)
                    if id_a:
                        cambios['id_analista'] = id_a
 
                # El nombre ya estaba guardado pero sin enlazar: pasa con
                # todo lo que se subió antes de crear la columna id_analista.
                elif existente['analista'] and existente['id_analista'] is None:
                    id_a = id_por_nombre(existente['analista'])
                    if id_a:
                        cambios['id_analista'] = id_a
 
                if cambios:
                    cambios[pk] = existente['id']
                    actualizaciones.append(cambios)
                    completados += 1
                else:
                    ya_al_dia += 1
                continue
 
            # --------------------------------------------------------------
            # El mismo código repetido dentro del propio archivo
            # --------------------------------------------------------------
            if cod_perd:
                if cod_perd in codigos_de_este_lote:
                    duplicados_archivo += 1
                    continue
                codigos_de_este_lote.add(cod_perd)
 
            # --------------------------------------------------------------
            # NO EXISTE -> se inserta
            # --------------------------------------------------------------
            operario_csv = txt(fila, "operario_csv").upper()
            empleado_id = id_por_nombre(operario_csv)
            id_analista_val = id_por_nombre(analista)
 
            este = parse_decimal(fila.get("este"))
            norte = parse_decimal(fila.get("norte"))
            lat_directa = reparar_coordenada(fila.get("latitud"), 'latitud')
            lon_directa = reparar_coordenada(fila.get("longitud"), 'longitud')
            latitud, longitud = resolver_coordenadas(
                fila.get("latitud"), fila.get("longitud"), este, norte,
                ref=f"suministro={suministro} cod_perd={cod_perd}")
            if (latitud, longitud) != (lat_directa, lon_directa):
                coordenadas_corregidas += 1
 
            nuevos_registros_a_guardar.append(Produccion(
                suministro=suministro,
                ciclo=txt(fila, "ciclo"),
                localidad=txt(fila, "localidad"),
                urba=txt(fila, "urba"),
                calle=txt(fila, "calle"),
                nromuni=txt(fila, "nromuni"),
 
                operario_csv=operario_csv,
                id_empleado=empleado_id,
 
                fecha_inicio=parse_fecha(fila.get("fecha_inicio")),
                hora_ini=parse_hora(fila.get("hora_ini")),
                fecha_fin=fecha_fin_val,
                hora_fin=hora_fin_val,
 
                actividad=txt(fila, "actividad"),
                cod_perd=cod_perd,
 
                este=este,
                norte=norte,
                latitud=latitud,
                longitud=longitud,
 
                fecha_ini_dig=fecha_ini_dig,
                fecha_fin_dig=fecha_fin_dig,
                analista=analista or None,
                id_analista=id_analista_val,
            ))
 
        # ------------------------------------------------------------------
        # Grabar
        # ------------------------------------------------------------------
        if nuevos_registros_a_guardar:
            db.session.bulk_save_objects(nuevos_registros_a_guardar)
        if actualizaciones:
            db.session.bulk_update_mappings(Produccion, actualizaciones)
        if nuevos_registros_a_guardar or actualizaciones:
            db.session.commit()
 
        # ------------------------------------------------------------------
        # Mensaje
        # ------------------------------------------------------------------
        mensaje_final = f"Se guardaron {len(nuevos_registros_a_guardar)} registros."
        if completados:
            mensaje_final += f" Se completaron {completados} registros existentes con los datos de digitación."
        if ya_al_dia:
            mensaje_final += f" {ya_al_dia} ya estaban al día."
        if duplicados_archivo:
            mensaje_final += f" {duplicados_archivo} filas venían repetidas en el archivo."
        if no_identificadas:
            mensaje_final += f" {no_identificadas} filas no se pudieron identificar."
        if coordenadas_corregidas:
            mensaje_final += f" Se corrigieron {coordenadas_corregidas} coordenadas usando Este/Norte."
 
        return jsonify({
            "status": "success",
            "mensaje": mensaje_final,
            # Contadores para que el JS sume los lotes
            "insertados": len(nuevos_registros_a_guardar),
            "actualizados": completados,
            "sin_cambios": ya_al_dia + duplicados_archivo,
            "ambiguas": no_identificadas,
            "duplicados_archivo": duplicados_archivo,
        }), 200
 
    except Exception as e:
        db.session.rollback()
        print(f"Error al guardar producción: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": "Hubo un error interno al guardar los datos."}), 500


@app.route('/api/obtener_areas', methods=['GET'])
def obtener_areas():
    try:
        # Buscamos todas las áreas únicas, ignorando las nulas o vacías
        areas_db = db.session.query(Empleado.area).filter(
            Empleado.area.isnot(None), 
            Empleado.area != ''
        ).distinct().all()
        
        # areas_db es una lista de tuplas: [('SISTEMAS',), ('COMERCIAL',), ...]
        # Lo convertimos a una lista simple plana: ['SISTEMAS', 'COMERCIAL', ...]
        lista_areas = sorted([area[0] for area in areas_db])
        
        return jsonify({"status": "success", "areas": lista_areas})
    except Exception as e:
        print(f"Error obteniendo áreas: {e}")
        return jsonify({"error": "Error interno"}), 500


# Pausa a partir de la cual se considera tiempo muerto entre dos fichas
UMBRAL_PAUSA_DIG_MIN = 15
 
# Las pausas que caen dentro del refrigerio no se cuentan como tiempo
# muerto. Pon None para contarlas todas.
REFRIGERIO_DIG = (13, 14)      # de 13:00 a 14:00
 
# Rango máximo consultable de una vez (para no traer medio año a memoria)
MAX_DIAS_RANGO_DIG = 92

# Referencia al módulo de Control de Asistencia (se inicializa al final del archivo)
ASISTENCIA = None
 
 
@app.route('/api/matriz_digitacion', methods=['POST'])
def api_matriz_digitacion():
    """
    Producción de DIGITACIÓN: una fila por analista, una columna por día,
    con fichas digitadas, jornada y tiempos muertos.
 
    Cuerpo: { fecha_inicio, fecha_fin, area, analista }
    """
    try:
        datos = request.get_json() or {}
 
        # Los <input type="date"> mandan yyyy-mm-dd
        try:
            fecha_inicio = datetime.strptime(str(datos.get('fecha_inicio')), "%Y-%m-%d")
            fecha_fin = datetime.strptime(str(datos.get('fecha_fin')), "%Y-%m-%d")
        except (ValueError, TypeError):
            return jsonify({"error": "Seleccione un rango de fechas válido."}), 400
 
        if fecha_fin < fecha_inicio:
            return jsonify({"error": "La fecha de fin es anterior a la de inicio."}), 400
 
        dias_rango = (fecha_fin.date() - fecha_inicio.date()).days + 1
        if dias_rango > MAX_DIAS_RANGO_DIG:
            return jsonify({"error": f"El rango es de {dias_rango} días. "
                                     f"Consulte hasta {MAX_DIAS_RANGO_DIG} días a la vez."}), 400
 
        areas = areas_del_filtro(datos)
        analista_filtro = (datos.get('analista') or 'TODOS').strip()
        origen_filtro = (datos.get('origen') or 'TODOS').strip().upper()
 
        # Hasta el final del último día, sin usar el nombre time()
        limite_superior = datetime.combine(fecha_fin.date(), datetime.max.time())
 
        # ------------------------------------------------------------------
        # Una sola consulta: se traen las marcas de tiempo y se calcula todo
        # en Python, que es lo que permite detectar las pausas entre fichas
        # consecutivas sin funciones de ventana.
        # ------------------------------------------------------------------
        consulta = (db.session.query(
                        Produccion.id_analista,
                        Produccion.analista,
                        Produccion.fecha_ini_dig,
                        Produccion.fecha_fin_dig,
                        Produccion.actividad)
                    .filter(Produccion.fecha_fin_dig.isnot(None))
                    .filter(Produccion.fecha_fin_dig >= fecha_inicio)
                    .filter(Produccion.fecha_fin_dig <= limite_superior))
 
        if areas:
            consulta = (consulta.join(Empleado, Empleado.id_empleado == Produccion.id_analista)
                                .filter(Empleado.area.in_(areas)))
 
        if analista_filtro and analista_filtro != 'TODOS':
            consulta = consulta.filter(Produccion.analista == analista_filtro)
 
        filas = consulta.order_by(Produccion.fecha_fin_dig.asc()).all()
        

        if origen_filtro in ('TODOS', 'CATASTRO'):
             consulta_otros = (db.session.query(
                                   Digitacion.id_analista,
                                   Digitacion.analista,
                                   Digitacion.fecha_dig,
                                   Digitacion.origen)
                               .filter(Digitacion.fecha_dig >= fecha_inicio)
                               .filter(Digitacion.fecha_dig <= limite_superior))

             if origen_filtro != 'TODOS':
                 consulta_otros = consulta_otros.filter(Digitacion.origen == origen_filtro)

             if areas:
                 consulta_otros = (consulta_otros
                                   .join(Empleado, Empleado.id_empleado == Digitacion.id_analista)
                                   .filter(Empleado.area.in_(areas)))

             if analista_filtro and analista_filtro != 'TODOS':
                 consulta_otros = consulta_otros.filter(Digitacion.analista == analista_filtro)

             filas = list(filas) + [
                 (r[0], r[1], r[2], r[2], f"{r[3]} (digitación)")
                 for r in consulta_otros.all()
             ]
 
        # ------------------------------------------------------------------
        # Agrupar por persona y día
        # ------------------------------------------------------------------
        personas = {}
        por_hora_global = {}
 
        for id_an, nombre_an, ini_dig, fin_dig, actividad in filas:
            clave = ('E', id_an) if id_an else ('N', (nombre_an or 'SIN ANALISTA').upper())
 
            persona = personas.setdefault(clave, {
                'id': id_an,
                'nombre': (nombre_an or 'SIN ANALISTA').strip(),
                'enlazado': bool(id_an),
                'dias': {},
                'fechas_dia': {},
            })
 
            etiqueta_dia = fin_dig.strftime('%d/%m')
            persona['fechas_dia'][etiqueta_dia] = fin_dig.strftime('%d/%m/%Y')
            persona['dias'].setdefault(etiqueta_dia, []).append({
                'ini': ini_dig,
                'fin': fin_dig,
                'actividad': actividad or '',
            })
 
            por_hora_global[fin_dig.hour] = por_hora_global.get(fin_dig.hour, 0) + 1
 
        # ------------------------------------------------------------------
        # Asistencia real del lote (horario, marcaciones y permisos aprobados)
        # ------------------------------------------------------------------
        asist_lote = {}
        ids_enlazados = [p['id'] for p in personas.values() if p['id']]
        if ASISTENCIA and ids_enlazados:
            asist_lote = ASISTENCIA["asistencia_rango_varios"](
                ids_enlazados, fecha_inicio.date(), fecha_fin.date()
            )

        # ------------------------------------------------------------------
        # Métricas por persona y día
        # ------------------------------------------------------------------
        def _en_refrigerio(momento):
            if not REFRIGERIO_DIG:
                return False
            return REFRIGERIO_DIG[0] <= momento.hour < REFRIGERIO_DIG[1]

        def _pausa_justificada(ini_min, fin_min, asist_dia):
            """True si el hueco corresponde a refrigerio real o permiso aprobado."""
            if not asist_dia:
                return False
            dur = max(fin_min - ini_min, 1)
            mc = asist_dia.get("marcaciones") or {}
            # 1) Refrigerio real marcado en quiosco/app
            sr, rr = mc.get("sal_refrig_min"), mc.get("ret_refrig_min")
            if sr is not None and rr is not None and rr > sr:
                solape = min(fin_min, rr + 5) - max(ini_min, sr - 5)
                if solape >= dur * 0.5:
                    return True
            # 2) Permisos marcados (SAL_PERMISO -> RET_PERMISO)
            for pm in (mc.get("permisos_marcados") or ()):
                a, b = pm.get("desde_min"), pm.get("hasta_min")
                if a is not None and b is not None and b > a:
                    solape = min(fin_min, b + 5) - max(ini_min, a - 5)
                    if solape >= dur * 0.5:
                        return True
            # 3) Permisos aprobados en RRHH
            for pp in (asist_dia.get("permisos") or ()):
                a, b = pp.get("desde_min"), pp.get("hasta_min")
                if a is not None and b is not None and b > a:
                    solape = min(fin_min, b + 5) - max(ini_min, a - 5)
                    if solape >= dur * 0.5:
                        return True
            return False
 
        analistas = []
        total_fichas_global = 0
 
        for persona in personas.values():
            dias_calculados = {}
            total_persona = 0
            minutos_perdidos_persona = 0
            pausas_persona = 0
            asist_persona = asist_lote.get(persona['id'], {}) if persona['id'] else {}
 
            for etiqueta_dia, marcas in persona['dias'].items():
                marcas.sort(key=lambda m: m['fin'])
                clave_fecha = persona['fechas_dia'].get(etiqueta_dia)
                asist_dia = asist_persona.get(clave_fecha) if clave_fecha else None
                mc = (asist_dia or {}).get("marcaciones") or {}
                tiene_refrig_real = (mc.get("sal_refrig_min") is not None
                                     and mc.get("ret_refrig_min") is not None)
 
                fichas = len(marcas)
                primera = marcas[0]['ini'] or marcas[0]['fin']
                ultima = marcas[-1]['fin']
                minutos_jornada = max(int((ultima - primera).total_seconds() // 60), 0)
 
                pausas = []
                for i in range(len(marcas) - 1):
                    fin_actual = marcas[i]['fin']
                    ini_siguiente = marcas[i + 1]['ini'] or marcas[i + 1]['fin']
                    minutos = int((ini_siguiente - fin_actual).total_seconds() // 60)
                    ini_m = fin_actual.hour * 60 + fin_actual.minute
                    fin_m = ini_siguiente.hour * 60 + ini_siguiente.minute

                    if minutos <= UMBRAL_PAUSA_DIG_MIN:
                        continue
                    if _pausa_justificada(ini_m, fin_m, asist_dia):
                        continue
                    if not tiene_refrig_real and _en_refrigerio(fin_actual):
                        continue
                    pausas.append({
                        'desde': fin_actual.strftime('%H:%M'),
                        'hasta': ini_siguiente.strftime('%H:%M'),
                        'minutos': minutos,
                        'indice': i + 1,
                    })
 
                minutos_perdidos = sum(p['minutos'] for p in pausas)
                minutos_efectivos = max(minutos_jornada - minutos_perdidos, 0)

                asist_resumen = None
                if asist_dia:
                    prim_m = primera.hour * 60 + primera.minute
                    ult_m = ultima.hour * 60 + ultima.minute
                    ent_m = mc.get("entrada_min")
                    sal_m = mc.get("salida_min")
                    hueco_ent = (prim_m - ent_m) if (ent_m is not None and prim_m - ent_m > UMBRAL_PAUSA_DIG_MIN) else 0
                    hueco_sal = (sal_m - ult_m) if (sal_m is not None and sal_m - ult_m > UMBRAL_PAUSA_DIG_MIN) else 0
                    dig_tras_sal = bool(sal_m is not None and ult_m > sal_m + 5)
                    sin_marc = bool(asist_dia.get("asistencia_vigente") and ent_m is None)
                    jd = asist_dia.get("jornada") or {}
                    asist_resumen = {
                        'estado': jd.get('estado'),
                        'entrada': mc.get('entrada'),
                        'salida': mc.get('salida'),
                        'tardanza': jd.get('minutos_tardanza', 0),
                        'sobretiempo': jd.get('minutos_sobretiempo', 0),
                        'hueco_entrada': hueco_ent,
                        'hueco_salida': hueco_sal,
                        'digito_tras_salida': dig_tras_sal,
                        'sin_marcacion': sin_marc,
                    }
 
                dias_calculados[etiqueta_dia] = {
                    'fichas': fichas,
                    'primera': primera.strftime('%H:%M'),
                    'ultima': ultima.strftime('%H:%M'),
                    'minutos_jornada': minutos_jornada,
                    'minutos_efectivos': minutos_efectivos,
                    'pausas': len(pausas),
                    'minutos_perdidos': minutos_perdidos,
                    'fichas_hora': round(fichas / (minutos_efectivos / 60), 1) if minutos_efectivos >= 15 else None,
                    'asistencia': asist_resumen,
                }
 
                total_persona += fichas
                minutos_perdidos_persona += minutos_perdidos
                pausas_persona += len(pausas)
 
            dias_activos = len(dias_calculados)
            analistas.append({
                'id': persona['id'],
                'nombre': persona['nombre'],
                'enlazado': persona['enlazado'],
                'dias': dias_calculados,
                'total': total_persona,
                'dias_activos': dias_activos,
                'promedio_diario': round(total_persona / dias_activos, 1) if dias_activos else 0,
                'pausas': pausas_persona,
                'minutos_perdidos': minutos_perdidos_persona,
            })
            total_fichas_global += total_persona
 
        analistas.sort(key=lambda a: a['nombre'])
 
        # ------------------------------------------------------------------
        # Etiquetas de los días del rango
        # ------------------------------------------------------------------
        fechas = []
        cursor = fecha_inicio.date()
        while cursor <= fecha_fin.date():
            fechas.append(cursor.strftime('%d/%m'))
            cursor += timedelta(days=1)
 
        dias_con_actividad = len({d for a in analistas for d in a['dias']})
 
        return jsonify({
            'fechas': fechas,
            'analistas': analistas,
            'resumen': {
                'total_fichas': total_fichas_global,
                'analistas': len(analistas),
                'sin_enlazar': sum(1 for a in analistas if not a['enlazado']),
                'dias_con_actividad': dias_con_actividad,
                'promedio_diario': round(total_fichas_global / dias_con_actividad, 1) if dias_con_actividad else 0,
                'por_hora': {str(h): por_hora_global.get(h, 0) for h in range(24)},
                'umbral_pausa': UMBRAL_PAUSA_DIG_MIN,
            },
        })
 
    except Exception:
        app.logger.exception("Error generando la matriz de digitación")
        return jsonify({"error": "No se pudo generar la matriz de digitación."}), 500
 
 
# ==========================================================================
# SECCIÓN D — DETALLE DE UN DÍA (alimenta la línea de tiempo)
# ==========================================================================
@app.route('/api/detalle_digitacion', methods=['POST'])
def api_detalle_digitacion():
    """
    Fichas digitadas por un analista en un rango, de las dos fuentes, con
    la pausa previa a cada una.
 
    Cuerpo: { id_analista, analista, fecha_inicio, fecha_fin, origen }
    """
    try:
        datos = request.get_json() or {}
        id_analista = datos.get('id_analista')
        nombre_analista = (datos.get('analista') or '').strip()
        origen_filtro = (datos.get('origen') or 'TODOS').strip().upper()
 
        try:
            desde = datetime.strptime(str(datos.get('fecha_inicio')), "%Y-%m-%d")
            hasta_dia = datetime.strptime(str(datos.get('fecha_fin')), "%Y-%m-%d")
        except (ValueError, TypeError):
            return jsonify({"error": "Rango de fechas inválido."}), 400
 
        hasta = datetime.combine(hasta_dia.date(), datetime.max.time())
 
        if not id_analista and not nombre_analista:
            return jsonify({"error": "Falta identificar al analista."}), 400
 
        crudas = []
        id_analista_resuelto = int(id_analista) if id_analista else None
 
        # ------------------------------------------------------------------
        # Fuente 1: la digitación que viene con la orden de trabajo
        # ------------------------------------------------------------------
        if origen_filtro in ('TODOS', 'INSPECCIONES'):
            consulta = (db.session.query(Produccion)
                        .filter(Produccion.fecha_fin_dig.isnot(None))
                        .filter(Produccion.fecha_fin_dig >= desde)
                        .filter(Produccion.fecha_fin_dig <= hasta))
 
            if id_analista:
                consulta = consulta.filter(Produccion.id_analista == id_analista)
            else:
                consulta = consulta.filter(Produccion.analista == nombre_analista)
 
            for r in consulta.all():
                if not id_analista_resuelto and r.id_analista:
                    id_analista_resuelto = int(r.id_analista)
                ini = r.fecha_ini_dig or r.fecha_fin_dig
                crudas.append({
                    'orden': r.fecha_fin_dig,
                    'ini': ini,
                    'fin': r.fecha_fin_dig,
                    'suministro': r.suministro or '',
                    'actividad': r.actividad or '',
                    'direccion': f"{r.urba or ''} {r.calle or ''} {r.nromuni or ''}".strip(),
                    'fecha_campo': r.fecha_fin,
                    'origen': 'ORDEN',
                })
 
        # ------------------------------------------------------------------
        # Fuente 2: la digitación suelta (catastro)
        # Cada ficha es un instante: no hay hora de inicio ni de fin.
        # ------------------------------------------------------------------
        if origen_filtro in ('TODOS', 'CATASTRO'):
            consulta_otros = (db.session.query(Digitacion)
                              .filter(Digitacion.fecha_dig >= desde)
                              .filter(Digitacion.fecha_dig <= hasta))
 
            if origen_filtro != 'TODOS':
                consulta_otros = consulta_otros.filter(Digitacion.origen == origen_filtro)
 
            if id_analista:
                consulta_otros = consulta_otros.filter(Digitacion.id_analista == id_analista)
            else:
                consulta_otros = consulta_otros.filter(Digitacion.analista == nombre_analista)
 
            for r in consulta_otros.all():
                if not id_analista_resuelto and r.id_analista:
                    id_analista_resuelto = int(r.id_analista)
                crudas.append({
                    'orden': r.fecha_dig,
                    'ini': r.fecha_dig,
                    'fin': r.fecha_dig,
                    'suministro': r.suministro or '',
                    'actividad': f"{r.origen} (digitación)",
                    'direccion': '',
                    'fecha_campo': None,
                    'origen': r.origen,
                })
 
        crudas.sort(key=lambda x: x['orden'])
 
        # ------------------------------------------------------------------
        # Pausas entre fichas consecutivas del mismo día
        # ------------------------------------------------------------------
        fichas = []
        anterior_fin = None
        anterior_dia = None
 
        for c in crudas:
            ini, fin = c['ini'], c['fin']
            dia = fin.strftime('%d/%m/%Y')
 
            pausa = None
            if anterior_fin and anterior_dia == dia:
                pausa = int((ini - anterior_fin).total_seconds() // 60)
 
            duracion = int((fin - ini).total_seconds() // 60)
 
            fichas.append({
                'dia': dia,
                'suministro': c['suministro'],
                'actividad': c['actividad'],
                'direccion': c['direccion'],
                'hora_ini': ini.strftime('%H:%M'),
                'hora_fin': fin.strftime('%H:%M'),
                # En los registros sin intervalo no hay duración que informar
                'minutos_ficha': duracion if duracion > 0 else None,
                'pausa_previa': pausa,
                'minuto_ini': ini.hour * 60 + ini.minute,
                'minuto_fin': fin.hour * 60 + fin.minute,
                'fecha_campo': c['fecha_campo'].strftime('%d/%m/%Y') if c['fecha_campo'] else '',
                'dias_rezago': (fin.date() - c['fecha_campo']).days if c['fecha_campo'] else None,
                'origen': c['origen'],
            })
 
            anterior_fin = fin
            anterior_dia = dia
 
        asistencia_por_dia = {}
        if ASISTENCIA and id_analista_resuelto:
            asistencia_por_dia = ASISTENCIA["asistencia_rango_empleado"](
                id_analista_resuelto, desde.date(), hasta_dia.date()
            )

        return jsonify({
            'fichas': fichas,
            'umbral_pausa': UMBRAL_PAUSA_DIG_MIN,
            'asistencia_por_dia': asistencia_por_dia,
        })
 
    except Exception:
        app.logger.exception("Error obteniendo el detalle de digitación")
        return jsonify({"error": "No se pudo obtener el detalle."}), 500


@app.route('/api/analistas_sin_enlazar', methods=['GET'])
def api_analistas_sin_enlazar():
    """Nombres de analista que no coincidieron con ningún empleado."""
    try:
        filas = (db.session.query(Produccion.analista, db.func.count().label('fichas'))
                 .filter(Produccion.analista.isnot(None))
                 .filter(Produccion.analista != '')
                 .filter(Produccion.id_analista.is_(None))
                 .group_by(Produccion.analista)
                 .order_by(db.func.count().desc()).all())
 
        return jsonify({
            'analistas': [{'nombre': f[0], 'fichas': f[1]} for f in filas]
        })
    except Exception:
        app.logger.exception("Error listando analistas sin enlazar")
        return jsonify({"error": "No se pudo consultar."}), 500
 
 
@app.route('/api/filtros_digitacion', methods=['POST'])
def api_filtros_digitacion():
    """Analistas que digitaron algo dentro del rango, para el desplegable."""
    try:
        datos = request.get_json() or {}
        try:
            desde = datetime.strptime(str(datos.get('fecha_inicio')), "%Y-%m-%d")
            hasta = datetime.combine(
                datetime.strptime(str(datos.get('fecha_fin')), "%Y-%m-%d").date(),
                time(23, 59, 59))
        except (ValueError, TypeError):
            return jsonify({'analistas': []})
 
        filas = (db.session.query(Produccion.analista)
                 .filter(Produccion.analista.isnot(None))
                 .filter(Produccion.analista != '')
                 .filter(Produccion.fecha_fin_dig >= desde)
                 .filter(Produccion.fecha_fin_dig <= hasta)
                 .distinct().order_by(Produccion.analista.asc()).all())

        otros = (db.session.query(Digitacion.analista)
                  .filter(Digitacion.fecha_dig >= desde)
                  .filter(Digitacion.fecha_dig <= hasta)
                  .distinct().all())
        nombres = sorted({f[0] for f in filas} | {o[0] for o in otros})
 
        return jsonify({'analistas': [f[0] for f in filas]})
    except Exception:
        app.logger.exception("Error cargando filtros de digitación")
        return jsonify({'analistas': []})


# ========================================================
# DICCIONARIO MAESTRO DE METAS POR ACTIVIDAD
# ========================================================
METAS_POR_ACTIVIDAD = {
    "CATASTRO": 35,
    "CATASTRO-FICHA LEVANTADA": 35,
    "CIERRE ALCANTARILLADO": 12,
    "CIERRE DRASTICO": 35,
    "CIERRE DRASTICO CON PAVIMENTO": 35,
    "CIERRE DRASTICO SIN PAVIMENTO": 35,
    "CIERRE SIMPLE": 35,
    "COMUNICACIÓN ATENCION": 48,
    "COMUNICACION ATIPICAS": 48,
    "COMUNICACION CARTA VP": 48,
    "COMUNICACIÓN CONSUMO": 48,
    "COMUNICACIÓN INSTALACION MEDIDORES": 48,
    "COMUNICACION MANTENIMIENTO MEDIDORES": 48,
    "COMUNICACION NUEVOS SUMINISTROS": 48,
    "COMUNICACIÓN RECUPERO": 48,
    "COMUNICACIÓN RESOLUCIÓN": 48,
    "COMUNICACION RESULTADO VP": 48,
    "COMUNICACIÓN TARIFA": 48,
    "COMUNICACIÓN VERIFICACION POSTERIOR": 48,
    "DISTRIBUCION CONTINUO": 480,
    "DISTRIBUCION DISPERSO": 150,
    "INSPECCION ESPECIAL GEOFONO": 8,
    "INSPECCION ESPECIAL GEOFONO IMPOSIBILIDAD": 8,
    "INSPECCION ESPECIAL GEOFONO USO MULTIPLE": 8,
    "INSPECCION ESPECIAL GEOFONO USO UNICO": 8,
    "INSPECCION EXTERNA": 48,
    "INSPECCION EXTERNA ATIPICA": 24,
    "INSPECCION EXTERNA COBRANZA MOROSA": 48,
    "INSPECCION EXTERNA LEVANTAMIENTO": 48,
    "INSPECCION EXTERNA MEDICION": 48,
    "INSPECCION EXTERNA RECLAMO": 12,
    "INSPECCION EXTERNA VERIFICACION": 12,
    "INSPECCION INTERNA ATIPICA": 24,
    "INSPECCION INTERNA ATIPICA IMPOSIBILIDAD": 24,
    "INSPECCION INTERNA ATIPICA USO MULTIPLE": 24,
    "INSPECCION INTERNA ATIPICA USO UNICO": 24,
    "INSPECCION INTERNA RECLAMO": 12,
    "INSPECCION INTERNA RECLAMO IMPOSIBILIDAD": 12,
    "INSPECCION INTERNA RECLAMO USO MULTIPLE": 12,
    "INSPECCION INTERNA RECLAMO USO UNICO": 12,
    "INSPECCION INTERNA TARIFA": 12,
    "INSPECCION INTERNA TARIFA IMPOSIBILIDAD": 12,
    "INSPECCION INTERNA TARIFA USO MULTIPLE": 12,
    "INSPECCION INTERNA TARIFA USO UNICO": 12,
    "INSPECCION INTERNA VERIFICACION": 12,
    "INSPECCION INTERNA VERIFICACION IMPOSIBILIDAD": 12,
    "INSPECCION INTERNA VERIFICACION USO MULTIPLE": 12,
    "INSPECCION INTERNA VERIFICACION USO UNICO": 12,
    "INSPECCION TARIFA POR SOLICITUD": 8,
    "INSPECCION TARIFA POR SOLICITUD IMPOSIBILIDAD": 8,
    "INSPECCION TARIFA POR SOLICITUD USO MULTIPLE": 8,
    "INSPECCION TARIFA POR SOLICITUD USO UNICO": 8,
    "INSTALACION MEDIDORES": 20,
    "LECTURA": 430,
    "LEVANTAMIENTO ACUEDUCTO": 4,
    "LEVANTAMIENTO ACUEDUCTO CON PAVIMENTO": 3,
    "LEVANTAMIENTO ACUEDUCTO SIN PAVIMENTO": 4,
    "LEVANTAMIENTO ALCANTARILLADO": 3,
    "LEVANTAMIENTO ALCANTARILLADO CON PAVIMENTO": 3,
    "LEVANTAMIENTO ALCANTARILLADO SIN PAVIMENTO": 3,
    "MANTENIMIENTO MEDIDORES": 25,
    "NOTIFICACIÓN FACTURACIÓN": 48,
    "NUEVOS SUMINISTROS": 15,
    "REAPERTURA ALCANTARILLADO": 10,
    "REAPERTURA DRASTICA": 10,
    "REAPERTURA DRASTICA CON PAVIMENTO": 10,
    "REAPERTURA DRASTICA SIN PAVIMENTO": 10,
    "REAPERTURA SIMPLE": 40,
    "SELLADO DE ALCANTARILLADO": 3,
    "VERIFICACIÓN DE ACCION COERCITIVA": 50,
    "VERIFICACION DE ORDEN": 50,
    "VERIFICACION ORDEN DRASTICO": 50,
    "VERIFICACION ORDEN OBSTRACION": 50,
    "VERIFICACION POSTERIOR MEDIDORES 1 REINSTALACION": 10,
    "VERIFICACION POSTERIOR MEDIDORES 1 RETIRO": 10,
    "VERIFICACION POSTERIOR MEDIDORES 1/2 REINSTALACION": 25,
    "VERIFICACION POSTERIOR MEDIDORES 1/2 RETIRO": 25,
    "VERIFICACION POSTERIOR MEDIDORES 3/4 REINSTALACION": 20,
    "VERIFICACION POSTERIOR MEDIDORES 3/4 RETIRO": 20
}

@app.route('/api/generar_matriz', methods=['POST'])
def generar_matriz():
    try:
        data = request.get_json() or {}
        fecha_inicio = datetime.strptime(data.get('fecha_inicio'), "%Y-%m-%d").date()
        fecha_fin = datetime.strptime(data.get('fecha_fin'), "%Y-%m-%d").date()
        areas = areas_del_filtro(data)
        actividad = data.get('actividad')
        operario = data.get('operario')
 
        filas = []   # estructura común: dicts con las mismas claves
 
        # ==================================================================
        # FUENTE 1: MATRIZ DE VALIDACIÓN (lecturas) — se consulta PRIMERO
        # ==================================================================
        # cobertura_matriz guarda los (persona, día) que la matriz ya resuelve.
        cobertura_matriz = set()
        incluir_lecturas = (not actividad) or actividad in ('TODAS', 'LECTURA')
 
        if incluir_lecturas:
            q_lec = db.session.query(
                MatrizValidacion.operador.label('operario_csv'),
                MatrizValidacion.id_empleado,
                MatrizValidacion.fecha_lectura.label('fecha'),
                func.count(MatrizValidacion.id_matriz).label('ejecutado')
            ).outerjoin(
                Empleado, MatrizValidacion.id_empleado == Empleado.id_empleado
            ).filter(
                MatrizValidacion.fecha_lectura >= fecha_inicio,
                MatrizValidacion.fecha_lectura <= fecha_fin
            )
 
            if areas:
                q_lec = q_lec.filter(Empleado.area.in_(areas))
            if operario and operario != 'TODOS':
                q_lec = q_lec.filter(MatrizValidacion.operador == operario)
 
            for r in q_lec.group_by(
                    MatrizValidacion.operador, MatrizValidacion.id_empleado,
                    MatrizValidacion.fecha_lectura).all():
 
                filas.append({
                    "operario_csv": r.operario_csv,
                    "id_empleado": r.id_empleado,
                    "actividad": "LECTURA",
                    "fecha": r.fecha,
                    "ejecutado": r.ejecutado
                })
                cobertura_matriz.add((_clave_persona(r.id_empleado, r.operario_csv), r.fecha))
 
        # ==================================================================
        # FUENTE 2: PRODUCCIÓN (todas las actividades)
        # ==================================================================
        # Ojo: ya NO se une Remuneracion aquí. Si un empleado tiene más de una
        # remuneración, ese JOIN duplicaba las filas y DOBLABA el ejecutado.
        q_prod = db.session.query(
            Produccion.operario_csv,
            Produccion.id_empleado,
            Produccion.actividad,
            func.date(Produccion.fecha_fin).label('fecha'),
            func.count(Produccion.id_produccion).label('ejecutado')
        ).outerjoin(
            Empleado, Produccion.id_empleado == Empleado.id_empleado
        ).filter(
            Produccion.fecha_fin >= fecha_inicio,
            Produccion.fecha_fin <= fecha_fin
        )
 
        if areas:
            q_prod = q_prod.filter(Empleado.area.in_(areas))
        if actividad and actividad != 'TODAS':
            q_prod = q_prod.filter(Produccion.actividad == actividad)
        if operario and operario != 'TODOS':
            q_prod = q_prod.filter(Produccion.operario_csv == operario)
 
        lecturas_omitidas = 0
 
        for r in q_prod.group_by(
                Produccion.operario_csv, Produccion.id_empleado,
                Produccion.actividad, func.date(Produccion.fecha_fin)).all():
 
            es_lectura = (r.actividad or '').strip().upper().startswith('LECTURA')
 
            # 🔑 Si la matriz ya cubre a esa persona ese día, producción se ignora
            if es_lectura and (_clave_persona(r.id_empleado, r.operario_csv), r.fecha) in cobertura_matriz:
                lecturas_omitidas += r.ejecutado
                continue
 
            filas.append({
                "operario_csv": r.operario_csv,
                "id_empleado": r.id_empleado,
                "actividad": r.actividad,
                "fecha": r.fecha,
                "ejecutado": r.ejecutado
            })
 
        if lecturas_omitidas:
            app.logger.info(
                f"[MATRIZ] Se ignoraron {lecturas_omitidas} lecturas de 'produccion' "
                f"porque esos días ya están en matriz_validacion."
            )
 
        # ==================================================================
        # DATOS DE APOYO: nombres y sueldos (1 consulta cada uno)
        # ==================================================================
        empleados_ids = sorted({f["id_empleado"] for f in filas if f["id_empleado"]})
 
        datos_empleado = {}
        sueldos = {}
        if empleados_ids:
            for e in db.session.query(Empleado.id_empleado, Empleado.nombres, Empleado.apellidos)\
                               .filter(Empleado.id_empleado.in_(empleados_ids)).all():
                datos_empleado[e.id_empleado] = f"{e.apellidos or ''}, {e.nombres or ''}".strip(" ,")
 
            # Si un empleado tiene varias remuneraciones se toma la mayor.
            # Si tienes una columna de fecha/vigencia, ordénalo por ella.
            for rem in db.session.query(Remuneracion.empleado_id, Remuneracion.sueldo_basico)\
                                 .filter(Remuneracion.empleado_id.in_(empleados_ids)).all():
                valor = float(rem.sueldo_basico or 0)
                if valor > sueldos.get(rem.empleado_id, 0):
                    sueldos[rem.empleado_id] = valor
 
        # ==================================================================
        # ASISTENCIAS (igual que antes)
        # ==================================================================
        asistencia_dict = {}
        if empleados_ids:
            tablas_asistencia = [
                EmpleadoLectura, EmpleadoDistribucion, EmpleadoInspecciones,
                EmpleadoCatastro, EmpleadoPersuasivas, EmpleadoMedidores,
                EmpleadoNorte, EmpleadoRecaudacion, EmpleadoAdministrativo
            ]
            for modelo in tablas_asistencia:
                nombre_modulo = modelo.__name__.replace('Empleado', '')
                asistencias = db.session.query(modelo.id_empleado, modelo.fec_asist, modelo.estado).filter(
                    modelo.id_empleado.in_(empleados_ids),
                    modelo.fec_asist >= fecha_inicio,
                    modelo.fec_asist <= fecha_fin
                ).all()
 
                for asist in asistencias:
                    if asist.id_empleado and asist.fec_asist and asist.estado:
                        fec = asist.fec_asist.strftime("%d/%m")
                        asistencia_dict.setdefault(asist.id_empleado, {})[fec] = {
                            "estado": asist.estado,
                            "origen": nombre_modulo
                        }
 
        # ==================================================================
        # RANGO DE FECHAS
        # ==================================================================
        fechas_rango = []
        fecha_actual = fecha_inicio
        while fecha_actual <= fecha_fin:
            fechas_rango.append(fecha_actual.strftime("%d/%m"))
            fecha_actual += timedelta(days=1)
 
        # ==================================================================
        # CONSTRUIR LA MATRIZ Y LOS RATIOS (misma lógica de siempre)
        # ==================================================================
        matriz = {}
 
        for f in filas:
            if not f["fecha"]:
                continue
 
            id_emp = f["id_empleado"]
            llave = id_emp if id_emp else f["operario_csv"]
 
            nombre_mostrar = (datos_empleado.get(id_emp)
                              if id_emp else f"⚠️ {f['operario_csv']} (No enlazado)")
            if not nombre_mostrar:
                nombre_mostrar = f"⚠️ {f['operario_csv']} (No enlazado)"
 
            fecha_str = f["fecha"].strftime("%d/%m")
            ejecutado = f["ejecutado"]
            actividad_real = (f["actividad"] or "").strip().upper()
 
            meta_diaria = METAS_POR_ACTIVIDAD.get(actividad_real, 500)
            if actividad_real == "LECTURA" and ejecutado < 100:
                meta_diaria = 100   # lectura dispersa
 
            ratio = round(ejecutado / meta_diaria, 2) if meta_diaria > 0 else 0.0
 
            if llave not in matriz:
                matriz[llave] = {
                    "id": id_emp,
                    "nombre": nombre_mostrar,
                    "sueldo_contrato": sueldos.get(id_emp, 0.0),
                    "puntaje_acumulado": 0.0,
                    "dias": {}
                }
 
            dia = matriz[llave]["dias"].get(fecha_str)
            if dia and dia["tipo"] == "produccion":
                dia["ejecutado"] += ejecutado
                dia["ratio"] += ratio
            else:
                dia_nuevo = {
                    "tipo": "produccion",
                    "ejecutado": ejecutado,
                    "ratio": ratio
                }

                if id_emp:
                    asist_dia = asistencia_dict.get(id_emp, {}).get(fecha_str)
                    dia_nuevo["tiene_asistencia"] = bool(asist_dia)
                    if asist_dia:
                        dia_nuevo["estado_asistencia"] = asist_dia["estado"]
                        dia_nuevo["origen_asistencia"] = asist_dia["origen"]
 
                matriz[llave]["dias"][fecha_str] = dia_nuevo
 
            matriz[llave]["puntaje_acumulado"] += ratio
 
        # ==================================================================
        # RELLENAR ASISTENCIAS
        # ==================================================================
        ASISTENCIAS_REMUNERADAS = ['A', 'T', 'DT', 'DM', 'FT', 'LG', 'V', 'LSG', 'F', 'R',
                                   'SU', 'CE', 'FG', 'LD', 'DC', 'AP', 'LP', 'TC']
 
        for data_op in matriz.values():
            emp_id = data_op["id"]
            for f in fechas_rango:
                if f in data_op["dias"]:
                    continue
 
                dict_asist = asistencia_dict.get(emp_id, {}).get(f) if emp_id else None
                if dict_asist:
                    data_op["dias"][f] = {
                        "tipo": "asistencia",
                        "estado": dict_asist["estado"],
                        "origen": dict_asist["origen"]
                    }
                    if dict_asist["estado"].upper() in ASISTENCIAS_REMUNERADAS:
                        data_op["puntaje_acumulado"] += 1.0
                else:
                    data_op["dias"][f] = {"tipo": "vacio"}
 
        return jsonify({
            "status": "success",
            "fechas": fechas_rango,
            "operarios": list(matriz.values())
        })
 
    except Exception as e:
        app.logger.exception(f"[MATRIZ] Error generando la matriz: {e}")
        return jsonify({"error": "Error interno"}), 500

def areas_del_filtro(data):
    """Lista de áreas a filtrar, o [] si no hay filtro.
    Acepta 'areas' (lista) y 'area' (texto) para no romper lo anterior."""
    areas = data.get('areas')
    if not areas:
        una = data.get('area')
        areas = [una] if una else []
    if isinstance(areas, str):
        areas = [a.strip() for a in areas.split(',')]
    return [a.strip() for a in areas
            if a and str(a).strip().upper() not in ('TODAS', 'TODOS', '')]

def detectar_orden_dig_fecha(muestras):
    """
    Deduce si las fechas del archivo son mm/dd/yyyy o dd/mm/yyyy.
 
    No se asume el orden, porque 09/03/2026 es válido en los dos y significa
    cosas distintas. Si en alguna fila el primer número pasa de 12, solo
    puede ser un día.
 
    Devuelve 'MDY', 'DMY' o 'MEZCLADO'.
    """
    primero_alto = False
    segundo_alto = False
 
    for texto in muestras:
        coincide = re.match(r'^\s*(\d{1,2})[/-](\d{1,2})[/-](\d{4})', str(texto or ''))
        if not coincide:
            continue
        if int(coincide.group(1)) > 12:
            primero_alto = True
        if int(coincide.group(2)) > 12:
            segundo_alto = True
 
    if primero_alto and segundo_alto:
        return 'MEZCLADO'          # el archivo trae los dos órdenes
    if primero_alto:
        return 'DMY'
    return 'MDY'                   # lo que declara este reporte
 
 
def parse_dig_fecha_hora(valor, orden='MDY'):
    """
    Fecha del reporte de digitación -> datetime.
 
    Acepta:
        9/14/2026 12:47:39 AM   ->  2026-09-14 00:47:39   (12 horas)
        9/14/2026 2:30 PM       ->  2026-09-14 14:30:00
        09/14/2026 14:47:39     ->  2026-09-14 14:47:39   (24 horas)
        9/14/2026               ->  2026-09-14 00:00:00
        2026-09-14 14:47:39
 
    No usa %p de strptime porque depende del idioma del servidor: el
    sufijo AM/PM se separa y se convierte a mano, que funciona siempre.
    """
    if valor is None:
        return None
 
    texto = str(valor).strip().upper().replace('T', ' ')
    if not texto or texto in ('-', 'NULL', 'NONE'):
        return None
 
    # El a. m. / p. m. se escribe de varias formas según quién exporte
    for viejo, nuevo in (('A. M.', 'AM'), ('P. M.', 'PM'),
                         ('A.M.', 'AM'), ('P.M.', 'PM'),
                         ('A. M', 'AM'), ('P. M', 'PM')):
        texto = texto.replace(viejo, nuevo)
    texto = re.sub(r'\s+', ' ', texto).strip()
 
    # El sufijo se aparta antes de parsear
    sufijo = None
    if texto.endswith(' AM'):
        sufijo, texto = 'AM', texto[:-3].strip()
    elif texto.endswith(' PM'):
        sufijo, texto = 'PM', texto[:-3].strip()
    elif texto.endswith('AM'):
        sufijo, texto = 'AM', texto[:-2].strip()
    elif texto.endswith('PM'):
        sufijo, texto = 'PM', texto[:-2].strip()
 
    dia_mes = '%m/%d/%Y' if orden == 'MDY' else '%d/%m/%Y'
    dia_mes_guion = dia_mes.replace('/', '-')
 
    formatos = (
        f'{dia_mes} %H:%M:%S',
        f'{dia_mes} %H:%M',
        dia_mes,
        f'{dia_mes_guion} %H:%M:%S',
        f'{dia_mes_guion} %H:%M',
        dia_mes_guion,
        '%Y-%m-%d %H:%M:%S',
        '%Y-%m-%d %H:%M',
        '%Y-%m-%d',
    )
 
    momento = None
    for formato in formatos:
        try:
            momento = datetime.strptime(texto, formato)
            break
        except ValueError:
            continue
 
    if momento is None:
        return None
 
    # 12:47:39 AM son las 00:47 · 2:30 PM son las 14:30
    if sufijo == 'AM' and momento.hour == 12:
        momento = momento.replace(hour=0)
    elif sufijo == 'PM' and momento.hour < 12:
        momento = momento.replace(hour=momento.hour + 12)
 
    return momento
 
 
@app.route('/cargar_digitacion_catastro', methods=['POST'])
def cargar_digitacion_catastro():
    """
    Carga el reporte de digitación de catastro.
 
    Cuerpo: { filas: [{analista, fecha_dig, suministro, cod_catastral}],
              origen: 'CATASTRO' }
 
    No toca la tabla produccion. Resubir el mismo archivo no duplica nada:
    la clave (origen, analista, fecha_dig, suministro) identifica cada fila.
    """
    try:
        payload = request.get_json(silent=True)
 
        if isinstance(payload, dict):
            filas_csv = payload.get('filas') or []
            origen = (payload.get('origen') or 'CATASTRO').strip().upper()[:30]
        else:
            filas_csv = payload or []
            origen = 'CATASTRO'
 
        if not isinstance(filas_csv, list) or not filas_csv:
            return jsonify({"status": "error",
                            "error": "No se recibió ninguna fila."}), 400
 
        # ------------------------------------------------------------------
        # 1. Deducir el orden de la fecha con todo el lote
        # ------------------------------------------------------------------
        muestras = [f.get('fecha_dig') for f in filas_csv if isinstance(f, dict)]
        orden = detectar_orden_dig_fecha(muestras)
 
        # Rastro en la consola de Flask: confirma que corre este parser.
        # Debe imprimir la fecha convertida, no None.
        primera_muestra = next((m for m in muestras if m), None)
        print(f">>> [DIGITACION] orden={orden} · muestra={primera_muestra!r} "
              f"-> {parse_dig_fecha_hora(primera_muestra, orden)}")
 
        if orden == 'MEZCLADO':
            return jsonify({
                "status": "error",
                "error": "El archivo trae fechas en dos formatos distintos "
                         "(unas dd/mm y otras mm/dd). Corrija el archivo antes "
                         "de subirlo: cargarlo así guardaría fechas erróneas."
            }), 400
 
        # ------------------------------------------------------------------
        # 2. Normalizar, contando por qué se cae cada fila
        # ------------------------------------------------------------------
        preparadas = []
        sin_analista = 0
        sin_fecha = 0
        ejemplos_fecha = []
        ejemplos_claves = []
 
        for fila in filas_csv:
            if not isinstance(fila, dict):
                sin_analista += 1
                continue
 
            if len(ejemplos_claves) < 1:
                ejemplos_claves.append(sorted(fila.keys()))
 
            analista = str(fila.get('analista') or '').strip()[:150]
            fecha_dig = parse_dig_fecha_hora(fila.get('fecha_dig'), orden)
 
            # El identificador del predio puede venir en cualquiera de los
            # dos códigos. Se conservan ambos y manda el de cliente.
            cod_cliente = str(fila.get('suministro') or '').strip()[:30]
            cod_catastral = str(fila.get('cod_catastral') or '').strip()[:30]
            suministro = cod_cliente or cod_catastral
 
            if not analista:
                sin_analista += 1
                continue
 
            if not fecha_dig:
                sin_fecha += 1
                if len(ejemplos_fecha) < 3:
                    bruto = fila.get('fecha_dig')
                    ejemplos_fecha.append(str(bruto)[:40] if bruto else '(vacío)')
                continue
 
            preparadas.append({
                'analista': analista.upper(),
                'fecha_dig': fecha_dig,
                'suministro': suministro,
                'cod_catastral': cod_catastral,
            })
 
        if not preparadas:
            detalle = []
            if sin_analista:
                detalle.append(f"{sin_analista} sin digitador")
            if sin_fecha:
                detalle.append(f"{sin_fecha} con fecha ilegible")
 
            mensaje = "No se pudo leer ninguna fila: " + ", ".join(detalle) + "."
            if ejemplos_fecha:
                mensaje += (" Ejemplos de fecha que no se entendieron: "
                            + " | ".join(ejemplos_fecha) + ".")
            if ejemplos_claves:
                mensaje += (" Columnas que llegaron: "
                            + ", ".join(ejemplos_claves[0]) + ".")
 
            return jsonify({"status": "error", "error": mensaje}), 400
 
        # ------------------------------------------------------------------
        # 3. Qué hay ya en la base, dentro del rango de este lote
        # ------------------------------------------------------------------
        fechas = [p['fecha_dig'] for p in preparadas]
        desde, hasta = min(fechas), max(fechas)
 
        existentes = set()
        for reg in (db.session.query(Digitacion.analista,
                                     Digitacion.fecha_dig,
                                     Digitacion.suministro)
                    .filter(Digitacion.origen == origen)
                    .filter(Digitacion.fecha_dig.between(desde, hasta)).all()):
            existentes.add((reg[0], reg[1], reg[2] or ''))
 
        # ------------------------------------------------------------------
        # 4. Memoria de empleados para enlazar al digitador
        # ------------------------------------------------------------------
        memoria_empleados = []
        for emp in Empleado.query.all():
            nombre_completo = f"{emp.nombres or ''} {emp.apellidos or ''}".upper().replace(',', ' ')
            memoria_empleados.append({'id': emp.id_empleado, 'palabras': set(nombre_completo.split())})
 
        cache_nombres = {}
 
        def id_por_nombre(nombre):
            if nombre not in cache_nombres:
                cache_nombres[nombre] = buscar_empleado_en_memoria(nombre, memoria_empleados)
            return cache_nombres[nombre]
 
        # ------------------------------------------------------------------
        # 5. Insertar solo lo que falta
        # ------------------------------------------------------------------
        ahora = datetime.now()
        usuario = session.get('user_name')
 
        nuevos = []
        repetidas = 0
        vistas_en_lote = set()
 
        for p in preparadas:
            clave = (p['analista'], p['fecha_dig'], p['suministro'])
 
            if clave in existentes or clave in vistas_en_lote:
                repetidas += 1
                continue
            vistas_en_lote.add(clave)
 
            nuevos.append(Digitacion(
                origen=origen,
                analista=p['analista'],
                id_analista=id_por_nombre(p['analista']),
                fecha_dig=p['fecha_dig'],
                suministro=p['suministro'],
                cod_catastral=p['cod_catastral'] or None,
                fecha_carga=ahora,
                usuario_carga=usuario,
            ))
 
        if nuevos:
            db.session.bulk_save_objects(nuevos)
            db.session.commit()
 
        # ------------------------------------------------------------------
        # 6. Respuesta
        # ------------------------------------------------------------------
        sin_enlazar = sum(1 for n in nuevos if n.id_analista is None)
        sin_codigo = sum(1 for p in preparadas if not p['suministro'])
        descartadas = sin_analista + sin_fecha
 
        partes = [f"{len(nuevos)} registros nuevos"]
        if repetidas:
            partes.append(f"{repetidas} ya estaban cargados")
        if sin_fecha:
            partes.append(f"{sin_fecha} con fecha ilegible")
        if sin_analista:
            partes.append(f"{sin_analista} sin digitador")
        if sin_enlazar:
            partes.append(f"{sin_enlazar} sin enlazar a un empleado")
        if sin_codigo:
            partes.append(f"{sin_codigo} sin código de predio")
 
        return jsonify({
            "status": "success",
            "mensaje": f"Digitación de {origen}: " + ", ".join(partes)
                       + f". Fechas leídas como {'mm/dd/yyyy' if orden == 'MDY' else 'dd/mm/yyyy'}.",
            "insertados": len(nuevos),
            "actualizados": 0,
            "sin_cambios": repetidas,
            "ambiguas": 0,
            "descartadas": descartadas,
            "orden_fecha": orden,
        }), 200
 
    except Exception:
        db.session.rollback()
        app.logger.exception("Error cargando la digitación de catastro")
        return jsonify({"status": "error",
                        "error": "No se pudo procesar el archivo."}), 500


@app.route('/api/obtener_filtros_produccion', methods=['POST'])
def obtener_filtros_produccion():
    try:
        data = request.get_json()
        fecha_inicio = data.get('fecha_inicio')
        fecha_fin = data.get('fecha_fin')

        if not fecha_inicio or not fecha_fin:
            return jsonify({"error": "Fechas incompletas"}), 400

        # Buscamos actividades únicas en ese rango de fechas
        actividades = db.session.query(Produccion.actividad)\
            .filter(Produccion.fecha_fin >= fecha_inicio, Produccion.fecha_fin <= fecha_fin)\
            .filter(Produccion.actividad != None, Produccion.actividad != '')\
            .distinct().all()

        # Buscamos operarios únicos en ese rango de fechas
        operarios = db.session.query(Produccion.operario_csv)\
            .filter(Produccion.fecha_fin >= fecha_inicio, Produccion.fecha_fin <= fecha_fin)\
            .filter(Produccion.operario_csv != None, Produccion.operario_csv != '')\
            .distinct().all()

        return jsonify({
            "status": "success",
            "actividades": [a[0] for a in actividades], # a[0] extrae el texto de la tupla de SQLAlchemy
            "operarios": [o[0] for o in operarios]
        }), 200

    except Exception as e:
        print(f"Error obteniendo filtros: {e}")
        return jsonify({"error": "Error interno del servidor"}), 500

@app.route('/api/matriz/reenlazar-operadores', methods=['POST'])
@requiere_login
def reenlazar_operadores_matriz():
    try:
        enlazados, sin_enlazar = _reenlazar_sin_empleado()
        total_filas = sum(e['filas_actualizadas'] for e in enlazados)

        if total_filas:
            registrar_bitacora('EDITAR', 'MATRIZ_LECTURAS', None,
                               f"Re-enlazó {len(enlazados)} operadores "
                               f"({total_filas} lecturas) con su empleado.")
        db.session.commit()

        return jsonify({
            "success": True,
            "mensaje": (f"Se enlazaron {len(enlazados)} operadores "
                        f"({total_filas} lecturas). "
                        f"Quedaron {len(sin_enlazar)} sin coincidencia."),
            "enlazados": enlazados,
            "sin_enlazar": sin_enlazar
        }), 200

    except Exception as e:
        db.session.rollback()
        app.logger.exception(f"[RE-ENLACE] Error: {e}")
        return jsonify({"error": "Error interno al re-enlazar operadores."}), 500


@app.route('/api/matriz/operadores_sin_enlazar', methods=['GET'])
@requiere_login
def matriz_operadores_sin_enlazar():
    """Operarios con órdenes pendientes sin empleado, con sugerencias para confirmar con un clic."""
    try:
        memoria = cargar_memoria_empleados()
        _reenlazar_sin_empleado(memoria, cargar_alias(), solo_pendientes=True)   # por si ya se corrigió algo
        db.session.commit()
        return jsonify({'success': True,
                        'operadores': _operadores_sin_enlazar_con_sugerencias(memoria)}), 200
    except Exception as e:
        db.session.rollback()
        app.logger.exception(f"[MATRIZ] Error listando operadores sin enlazar: {e}")
        return jsonify({'success': False, 'error': 'Error interno al consultar operarios sin asignar.'}), 500


@app.route('/api/matriz/confirmar_operadores', methods=['POST'])
@requiere_login
def matriz_confirmar_operadores():
    """
    Body: {"asignaciones": [{"operador": "QISPE MAMANI, PEDRO", "id_empleado": 12}, ...]}
    Guarda cómo viene escrito cada operario en el CSV (tabla operador_alias) y asigna
    sus órdenes al instante. No hace falta volver a subir el CSV, y en las próximas
    cargas ese nombre se enlaza solo.
    """
    try:
        data = request.get_json(silent=True) or {}
        ids_validos = {e.id_empleado for e in db.session.query(Empleado.id_empleado).all()}

        guardados = []
        for a in data.get('asignaciones') or []:
            clave = clave_nombre(a.get('operador'))
            try:
                id_emp = int(a.get('id_empleado'))
            except (TypeError, ValueError):
                continue
            if not clave or id_emp not in ids_validos:
                continue

            alias = OperadorAlias.query.get(clave)
            if alias:
                alias.id_empleado = id_emp
            else:
                db.session.add(OperadorAlias(clave=clave, id_empleado=id_emp))
            guardados.append(f"{a.get('operador')} -> {id_emp}")

        if not guardados:
            return jsonify({'success': False, 'error': 'No se recibió ninguna asignación válida.'}), 400

        db.session.flush()
        enlazados, _ = _reenlazar_sin_empleado()
        filas = sum(e['filas_actualizadas'] for e in enlazados)

        registrar_bitacora('EDITAR', 'MATRIZ_LECTURAS', None,
                           f"Confirmó {len(guardados)} operarios del CSV ({filas} órdenes asignadas): "
                           + '; '.join(guardados))
        db.session.commit()

        return jsonify({
            'success': True,
            'mensaje': (f'Se confirmaron {len(guardados)} operarios y se asignaron {filas} órdenes. '
                        f'Desde la próxima carga se enlazarán solos.'),
            'filas': filas
        }), 200

    except Exception as e:
        db.session.rollback()
        app.logger.exception(f"[MATRIZ] Error confirmando operadores: {e}")
        return jsonify({'success': False, 'error': 'Error interno al confirmar los operarios.'}), 500


@app.route('/api/obtener_detalle_rango_operario', methods=['POST'])
@requiere_login          # quítalo si este módulo aún no usa la bitácora
def obtener_detalle_rango_operario():
    try:
        data = request.get_json() or {}
        id_empleado = data.get('id_empleado')
        operario_csv = data.get('operario_csv')

        fecha_inicio = datetime.strptime(data.get('fecha_inicio'), "%Y-%m-%d").date()
        fecha_fin = datetime.strptime(data.get('fecha_fin'), "%Y-%m-%d").date()

        trabajos = []
        cobertura_matriz = set()   # (persona, día) que ya resuelve la matriz

        # ==================================================================
        # 1. LECTURAS (matriz_validacion)
        # ==================================================================
        q_lec = MatrizValidacion.query.filter(
            MatrizValidacion.fecha_lectura >= fecha_inicio,
            MatrizValidacion.fecha_lectura <= fecha_fin
        )

        if id_empleado:
            q_lec = q_lec.filter(MatrizValidacion.id_empleado == id_empleado)
        else:
            q_lec = q_lec.filter(MatrizValidacion.operador == operario_csv)

        lecturas = q_lec.order_by(MatrizValidacion.fecha_lectura,
                                  MatrizValidacion.horalec).all()

        # ------------------------------------------------------------------
        # 1a. DIRECCIÓN (y coordenadas de respaldo) DESDE PRODUCCION
        #     matriz_validacion no guarda dirección, así que se recupera del
        #     histórico cruzando clicodfac = suministro. Si no existe, los
        #     campos de dirección quedan VACÍOS (nunca se rellenan con otra
        #     cosa: poner ahí el ciclo o las observaciones confunde).
        # ------------------------------------------------------------------
        geo_por_suministro_fecha = {}   # (suministro, fecha) -> fila
        geo_por_suministro = {}         # suministro -> fila (cualquier fecha)

        suministros = {l.clicodfac for l in lecturas if l.clicodfac}
        if suministros:
            lista_sum = list(suministros)
            # En bloques de 1000 para no armar un IN gigantesco
            for i in range(0, len(lista_sum), 1000):
                bloque = lista_sum[i:i + 1000]
                filas_geo = db.session.query(
                    Produccion.suministro,
                    Produccion.fecha_fin,
                    Produccion.latitud,
                    Produccion.longitud,
                    Produccion.este,
                    Produccion.norte,
                    Produccion.localidad,
                    Produccion.urba,
                    Produccion.calle,
                    Produccion.nromuni
                ).filter(
                    Produccion.suministro.in_(bloque)
                ).all()

                for g in filas_geo:
                    geo_por_suministro.setdefault(g.suministro, g)
                    if g.fecha_fin:
                        geo_por_suministro_fecha.setdefault((g.suministro, g.fecha_fin), g)

        lecturas_sin_geo = 0

        for l in lecturas:
            hora_txt = ""
            if l.horalec:
                h = parse_hora(l.horalec)
                hora_txt = h.strftime("%H:%M") if h else str(l.horalec).strip()

            # 🗺️ Coordenadas propias de la lectura (las del CSV)
            lat_txt = str(l.latitud) if l.latitud is not None else ""
            lon_txt = str(l.longitud) if l.longitud is not None else ""
            este_txt = str(l.este) if getattr(l, 'este', None) is not None else ""
            norte_txt = str(l.norte) if getattr(l, 'norte', None) is not None else ""

            # Datos del mismo suministro en produccion: primero el mismo día
            g = (geo_por_suministro_fecha.get((l.clicodfac, l.fecha_lectura))
                 or geo_por_suministro.get(l.clicodfac))

            # Solo se usa como RESPALDO de coordenadas si la lectura no trae
            if g and (not lat_txt or not lon_txt):
                lat_txt = str(g.latitud) if g.latitud else ""
                lon_txt = str(g.longitud) if g.longitud else ""
                este_txt = este_txt or (str(g.este) if g.este else "")
                norte_txt = norte_txt or (str(g.norte) if g.norte else "")

            if not lat_txt or not lon_txt:
                lecturas_sin_geo += 1
 
            trabajos.append({
                # ----- Columnas que el frontend ya dibuja -----
                "SUMINISTRO": l.clicodfac or "",
                "CODIGO INSPECCION PERDIDAS": l.medcodygo or "",   # código del medidor
                # 🏠 Dirección: primero la del propio CSV de lecturas
                # (URBANIZAC, CALLE, CLIMUNRO); si falta, la de produccion.
                # Nunca se rellena con ciclo, carga ni observaciones.
                "NOMBRE": (g.localidad if g else "") or "",
                "URBA": getattr(l, 'urbanizacion', None) or (g.urba if g else "") or "",
                "CALLE2": getattr(l, 'calle', None) or (g.calle if g else "") or "",
                "NROMUNI": getattr(l, 'nromuni', None) or (g.nromuni if g else "") or "",
                "ACTIVIDAD": "LECTURA",
                "FECHA INI EJECUCION": l.fecha_lectura.strftime("%d/%m/%Y") if l.fecha_lectura else "",
                "FECHA EJECUCION": l.fecha_lectura.strftime("%d/%m/%Y") if l.fecha_lectura else "",
                "HORA INI": hora_txt,
                "HORA": hora_txt,
 
                # 🗺️ Coordenadas: las del CSV de lecturas (o el respaldo)
                "LATITUD": lat_txt,
                "LONGITUD": lon_txt,
                "ESTE": este_txt,
                "NORTE": norte_txt,
 
                # ----- Datos propios de la lectura -----
                # Si quieres verlos en pantalla, agrega estas columnas en el JS.
                "MEDIDOR": l.medcodygo or "",
                "LECTURA": l.lectura or "",
                "OBS1": l.obs1 or "",
                "OBS2": l.obs2 or "",
                "NUEVO_MEDIDOR": l.newmed or "",
                "CICLO": l.ciclo or "",
                "CARGA": l.carga or "",
                "PERIODO": l.periodo or "",
                "ESTADO_VALIDACION": l.estado or "",
 
                # ----- Auxiliares para ordenar -----
                "_fecha": l.fecha_lectura,
                "_hora": parse_hora(l.horalec) if l.horalec else None
            })
 
            cobertura_matriz.add(
                (_clave_persona(l.id_empleado, l.operador), l.fecha_lectura)
            )
 
        if lecturas_sin_geo:
            app.logger.info(
                f"[DETALLE OPERARIO] {lecturas_sin_geo} lecturas sin coordenadas: "
                f"ni el CSV las traía ni existe ese suministro en 'produccion'."
            )
 
        # ==================================================================
        # 2. PRODUCCIÓN (todas las demás actividades)
        # ==================================================================
        if id_empleado:
            filtro_operario = Produccion.id_empleado == id_empleado
        else:
            filtro_operario = Produccion.operario_csv == operario_csv
 
        registros = Produccion.query.filter(
            filtro_operario,
            Produccion.fecha_fin >= fecha_inicio,
            Produccion.fecha_fin <= fecha_fin
        ).order_by(Produccion.fecha_fin, Produccion.hora_fin).all()
 
        for r in registros:
            # 🔑 Si ese día ya lo cubre la matriz, no repetimos las lecturas
            es_lectura = (r.actividad or "").strip().upper().startswith("LECTURA")
            if es_lectura and (_clave_persona(r.id_empleado, r.operario_csv), r.fecha_fin) in cobertura_matriz:
                continue
 
            trabajos.append({
                "SUMINISTRO": r.suministro or "",
                "CODIGO INSPECCION PERDIDAS": r.cod_perd or "",
                "NOMBRE": r.localidad or "",
                "URBA": r.urba or "",
                "CALLE2": r.calle or "",
                "NROMUNI": r.nromuni or "",
                "ACTIVIDAD": r.actividad or "",
                "CICLO": r.ciclo or "", 
                "FECHA INI EJECUCION": r.fecha_inicio.strftime("%d/%m/%Y") if r.fecha_inicio else "",
                "FECHA EJECUCION": r.fecha_fin.strftime("%d/%m/%Y") if r.fecha_fin else "",
                "HORA INI": r.hora_ini.strftime("%H:%M") if r.hora_ini else "",
                "HORA": r.hora_fin.strftime("%H:%M") if r.hora_fin else "",
                "LATITUD": str(r.latitud) if r.latitud else "",
                "LONGITUD": str(r.longitud) if r.longitud else "",
                "ESTE": str(r.este) if r.este else "",
                "NORTE": str(r.norte) if r.norte else "",
 
                "_fecha": r.fecha_fin,
                "_hora": r.hora_fin
            })
 
        # ==================================================================
        # 3. ORDENAR TODO JUNTO Y LIMPIAR LOS AUXILIARES
        # ==================================================================
        trabajos.sort(key=lambda t: (t["_fecha"] or date.min, t["_hora"] or datetime.min.time()))
        for t in trabajos:
            t.pop("_fecha", None)
            t.pop("_hora", None)
 
        # ==================================================================
        # 4. CARGA PLANEADA (igual que antes)
        # ==================================================================
        cargas_asignadas = {}
        if id_empleado:
            cargas_bd = CargaDiaria.query.filter(
                CargaDiaria.id_empleado == id_empleado,
                CargaDiaria.fecha >= fecha_inicio,
                CargaDiaria.fecha <= fecha_fin
            ).all()
            for c in cargas_bd:
                cargas_asignadas[c.fecha.strftime("%d/%m/%Y")] = c.cantidad
 
        return jsonify({
            "status": "success",
            "trabajos": trabajos,
            "cargas_asignadas": cargas_asignadas
        })
 
    except Exception as e:
        app.logger.exception(f"[DETALLE OPERARIO] Error: {e}")
        return jsonify({"error": "Error interno"}), 500


@app.route('/api/empleados_por_area', methods=['POST'])
def empleados_por_area():
    try:
        data = request.get_json()
        area_seleccionada = data.get('area')
        fecha_str = data.get('fecha') # 🔥 Nuevo: Recibimos la fecha

        if not area_seleccionada:
            return jsonify({"error": "Falta el parámetro área"}), 400

        # 1. Buscamos empleados activos de esta área
        empleados_area = Empleado.query.filter(Empleado.area == area_seleccionada, Empleado.estado == 'ACTIVO').all()
        dict_empleados = {e.id_empleado: {"nombre": f"{e.apellidos or ''} {e.nombres or ''}".strip(), "area": e.area, "carga": 0} for e in empleados_area}

        # 2. Si hay fecha, buscamos qué se ha guardado
        if fecha_str:
            try:
                fecha_asignacion = datetime.strptime(fecha_str, "%Y-%m-%d").date()
                cargas_dia = CargaDiaria.query.filter_by(fecha=fecha_asignacion, area_asignadora=area_seleccionada).all()
                
                for c in cargas_dia:
                    if c.id_empleado in dict_empleados:
                        dict_empleados[c.id_empleado]["carga"] = c.cantidad
                    else:
                        # Si es un apoyo externo guardado en esta fecha, lo incluimos
                        emp_externo = Empleado.query.get(c.id_empleado)
                        if emp_externo:
                            dict_empleados[c.id_empleado] = {
                                "nombre": f"{emp_externo.apellidos or ''} {emp_externo.nombres or ''}".strip(),
                                "area": emp_externo.area,
                                "carga": c.cantidad
                            }
            except ValueError:
                pass

        lista = []
        for id_emp, info in dict_empleados.items():
            lista.append({
                "id_empleado": id_emp,
                "nombre": info["nombre"],
                "area_origen": info["area"] if info["area"] != area_seleccionada else None,
                "carga": info["carga"] # 🔥 Enviamos la carga actual
            })
        
        lista.sort(key=lambda x: x["nombre"])
        return jsonify({"status": "success", "empleados": lista})
    except Exception as e:
        print(f"Error consultando empleados por área: {e}")
        return jsonify({"error": "Error interno"}), 500


@app.route('/api/empleados_externos', methods=['POST'])
def empleados_externos():
    """Devuelve los empleados activos que NO pertenecen al área seleccionada"""
    area_actual = request.get_json().get('area')
    empleados = Empleado.query.filter(Empleado.area != area_actual, Empleado.estado == 'ACTIVO').order_by(Empleado.expr_nombre_completo().asc()).all()
    
    lista = []
    for e in empleados:
        lista.append({
            "id_empleado": e.id_empleado, 
            "nombre": f"{e.apellidos or ''} {e.nombres or ''}".strip(), 
            "area_origen": e.area
        })
    return jsonify({"status": "success", "empleados": lista})


@app.route('/api/guardar_cargas', methods=['POST'])
def guardar_cargas():
    try:
        data = request.get_json()
        fecha_str, area_actual, asignaciones = data.get('fecha'), data.get('area'), data.get('asignaciones')

        if not fecha_str or not asignaciones or not area_actual:
            return jsonify({"error": "Datos incompletos."}), 400
            
        fecha_asignacion = datetime.strptime(fecha_str, "%Y-%m-%d").date()
        registros_nuevos, registros_actualizados = 0, 0

        for item in asignaciones:
            emp_id = item.get('id_empleado')
            cantidad_carga = int(item.get('carga'))

            # 🔥 REGLA 1: Si no tiene carga (> 0), lo ignoramos
            if cantidad_carga <= 0: continue

            carga_existente = db.session.query(CargaDiaria).filter_by(id_empleado=emp_id, fecha=fecha_asignacion).first()

            if carga_existente:
                # 🔥 REGLA 2, 3 Y 4: Validar si otro supervisor ya le asignó carga
                if carga_existente.area_asignadora != area_actual:
                    empleado = Empleado.query.get(emp_id)
                    nombre_emp = f"{empleado.apellidos or ''} {empleado.nombres or ''}".strip()
                    db.session.rollback() # Abortamos todo
                    # Retornamos la alerta explícita
                    return jsonify({"error": f"El colaborador {nombre_emp} ya tiene carga asignada el {fecha_str} por el área: {carga_existente.area_asignadora}"})
                else:
                    # Es de la misma área, se permite actualizar
                    if carga_existente.cantidad != cantidad_carga:
                        carga_existente.cantidad = cantidad_carga
                        registros_actualizados += 1
            else:
                nueva_carga = CargaDiaria(id_empleado=emp_id, fecha=fecha_asignacion, cantidad=cantidad_carga, area_asignadora=area_actual)
                db.session.add(nueva_carga)
                registros_nuevos += 1
        
        db.session.commit()
        return jsonify({"status": "success", "mensaje": f"Se guardaron {registros_nuevos} nuevas cargas y se actualizaron {registros_actualizados}."})

    except Exception as e:
        db.session.rollback()
        print(f"❌ Error guardando cargas: {e}")
        return jsonify({"error": "Error interno del servidor."})
    


########## SISTEMA DE ALERTAS ###########
def es_feriado_peru(fecha):
    """ Función que verifica si una fecha específica es feriado nacional en Perú """
    # Feriados fijos (mes-dia)
    fijos = [
        '01-01', # Año Nuevo
        '05-01', # Día del Trabajo
        '06-07', # Batalla de Arica y Día de la Bandera
        '06-29', # San Pedro y San Pablo
        '07-23', # Día de la Fuerza Aérea
        '07-28', # Fiestas Patrias
        '07-29', # Fiestas Patrias
        '08-06', # Batalla de Junín
        '08-30', # Santa Rosa de Lima
        '10-08', # Combate de Angamos
        '11-01', # Todos los Santos
        '12-08', # Inmaculada Concepción
        '12-09', # Batalla de Ayacucho
        '12-25'  # Navidad
    ]
    
    # Feriados móviles (Jueves y Viernes Santo de los años más próximos)
    moviles = [
        '2024-03-28', '2024-03-29',
        '2025-04-17', '2025-04-18',
        '2026-04-02', '2026-04-03',
        '2027-03-25', '2027-03-26'
    ]
    
    if fecha.strftime('%m-%d') in fijos:
        return True
    if fecha.strftime('%Y-%m-%d') in moviles:
        return True
        
    return False


def obtener_areas_por_usuario(user_name):
    if SEGURIDAD:
        return SEGURIDAD["areas_bd_de"](user_name)
    return []


def generar_alertas_asistencia(user_name, fecha_consulta=None):
    print(f"🚀 [ALERTAS] Iniciando generación de alertas para '{user_name}'", flush=True)
    alertas = []
    
    try:
        if not fecha_consulta:
            fecha_consulta = datetime.now().date() 
            print(f"📅 [ALERTAS] Fecha de consulta no provista, usando la actual: {fecha_consulta}")
        else:
            print(f"📅 [ALERTAS] Fecha de consulta recibida: {fecha_consulta}")

        # ---------------------------------------------------------
        # 1. LÓGICA RRHH: PERIODO DE PLANILLA (26 al 25)
        # ---------------------------------------------------------
        es_rrhh_alertas = (
            SEGURIDAD["tiene_permiso"]("asistencias.periodo_admin")
            if SEGURIDAD else (user_name in ('supervisor1', 'administrativo_yta'))
        )
        if es_rrhh_alertas:
            print(f"👥 [ALERTAS - RRHH] Evaluando periodo de planilla (26 al 25) para: '{user_name}'.")
            
            año_actual = fecha_consulta.year
            mes_actual = fecha_consulta.month
            
            if fecha_consulta.day >= 26:
                fecha_inicio_rrhh = date(año_actual, mes_actual, 26)
                if mes_actual == 12:
                    fecha_fin_rrhh = date(año_actual + 1, 1, 25)
                else:
                    fecha_fin_rrhh = date(año_actual, mes_actual + 1, 25)
            else:
                fecha_fin_rrhh = date(año_actual, mes_actual, 25)
                if mes_actual == 1:
                    fecha_inicio_rrhh = date(año_actual - 1, 12, 26)
                else:
                    fecha_inicio_rrhh = date(año_actual, mes_actual - 1, 26)
                    
            print(f"📅 [ALERTAS - RRHH] Rango establecido: {fecha_inicio_rrhh} hasta {fecha_fin_rrhh}")
            
            acumulados_planilla = {}
            siglas_criticas = ['F', 'LG', 'LSG', 'DM']
            
            modelos_asistencia = [
                EmpleadoLectura, EmpleadoDistribucion, EmpleadoInspecciones, 
                EmpleadoCatastro, EmpleadoPersuasivas, EmpleadoMedidores, 
                EmpleadoNorte, EmpleadoRecaudacion, EmpleadoAdministrativo
            ]
            
            total_registros_encontrados = 0
            for modelo in modelos_asistencia:
                nombre_modelo = modelo.__name__
                registros = db.session.query(modelo.id_empleado, modelo.estado).filter(
                    modelo.fec_asist >= fecha_inicio_rrhh,
                    modelo.fec_asist <= fecha_fin_rrhh,
                    modelo.estado.isnot(None)
                ).all()
                
                print(f"🔍 [RRHH - {nombre_modelo}] Registros en rango: {len(registros)}")
                total_registros_encontrados += len(registros)
                
                for id_emp, estado in registros:
                    estado_limpio = str(estado).strip().upper()
                    if estado_limpio in siglas_criticas:
                        if id_emp not in acumulados_planilla:
                            acumulados_planilla[id_emp] = {s: 0 for s in siglas_criticas}
                        acumulados_planilla[id_emp][estado_limpio] += 1

            print(f"📊 [ALERTAS - RRHH] Total registros críticos: {total_registros_encontrados}")
            print(f"📋 [ALERTAS - RRHH] Empleados con incidencias: {len(acumulados_planilla)}")

            alertas_generadas_rrhh = 0
            for id_emp, cont in acumulados_planilla.items():
                motivos = []
                
                if cont['F'] >= 3: 
                    motivos.append(f"{cont['F']} Faltas")
                if cont['DM'] >= 3: 
                    motivos.append(f"{cont['DM']} días de Desc. Médico")
                if cont['LSG'] >= 3: 
                    motivos.append(f"{cont['LSG']} Licencias Sin Goce")
                if cont['LG'] >= 3: 
                    motivos.append(f"{cont['LG']} Licencias Con Goce")
                    
                if motivos:
                    print(f"⚠️ [RRHH] Empleado ID {id_emp} superó el límite. Contadores: {cont}")
                    emp = Empleado.query.filter_by(id_empleado=id_emp).first()
                    if emp:
                        nombres = emp.nombres or ''
                        apellidos = getattr(emp, 'apellidos', '') or ''
                        nombre_completo = f"{apellidos} {nombres}".strip()
                        motivos_str = " y ".join(motivos)
                        
                        alertas.append({
                            "tipo": "rrhh",
                            "id_empleado": id_emp,
                            "fecha_cruda": f"Planilla: {fecha_inicio_rrhh.strftime('%d/%m')} - {fecha_fin_rrhh.strftime('%d/%m')}", 
                            "mensaje": f"⚠️ ALERTA PLANILLA: {nombre_completo} acumula {motivos_str} en el periodo actual."
                        })
                        alertas_generadas_rrhh += 1
                    else:
                        print(f"❌ [RRHH] ID {id_emp} con infracción pero no existe en Empleados.")

            print(f"🏁 [ALERTAS - RRHH] Alertas añadidas: {alertas_generadas_rrhh}\n")

        # ---------------------------------------------------------
        # 2. LÓGICA SUPERVISORES: 10 días útiles
        # ---------------------------------------------------------
        print("🧑‍💼 [ALERTAS - SUPERVISOR] Preparando evaluación de 10 días útiles.")
        fechas_a_evaluar = []
        feriados_a_evaluar = [] 
        
        dias_atras = 1  
        dias_agregados = 0
        
        while dias_agregados < 10:
            fecha_eval = fecha_consulta - timedelta(days=dias_atras)
            
            if fecha_eval.weekday() == 6:
                pass 
            elif es_feriado_peru(fecha_eval):
                feriados_a_evaluar.append(fecha_eval)
            else:
                fechas_a_evaluar.append(fecha_eval)
                dias_agregados += 1
                
            dias_atras += 1

        print(f"📆 [ALERTAS] Días útiles: {[f.strftime('%d-%m') for f in fechas_a_evaluar]}")
        if feriados_a_evaluar:
            print(f"🎈 [ALERTAS] Feriados: {[f.strftime('%d-%m') for f in feriados_a_evaluar]}")

        areas_del_supervisor = obtener_areas_por_usuario(user_name)
        if not areas_del_supervisor:
            return alertas 

        empleados_a_cargo = Empleado.query.filter(
            Empleado.area.in_(areas_del_supervisor), 
            Empleado.estado == 'ACTIVO'
        ).all()
        
        ids_a_cargo = {emp.id_empleado for emp in empleados_a_cargo}
        
        modelos_asistencia = [
            EmpleadoLectura, EmpleadoDistribucion, EmpleadoInspecciones, 
            EmpleadoCatastro, EmpleadoPersuasivas, EmpleadoMedidores, 
            EmpleadoNorte, EmpleadoRecaudacion, EmpleadoAdministrativo
        ]
        
        todas_las_fechas = fechas_a_evaluar + feriados_a_evaluar
        asistencias_validas_por_fecha = {fecha: set() for fecha in todas_las_fechas}
        
        for modelo in modelos_asistencia:
            registros = db.session.query(modelo.fec_asist, modelo.id_empleado).filter(
                modelo.fec_asist.in_(todas_las_fechas),
                modelo.estado.isnot(None),       
                modelo.estado != '',             
                modelo.estado != ' '             
            ).all()
            
            for fecha_bd, emp_id in registros:
                if fecha_bd in asistencias_validas_por_fecha:
                    asistencias_validas_por_fecha[fecha_bd].add(emp_id)

        for fecha in fechas_a_evaluar:
            ids_con_asistencia = asistencias_validas_por_fecha[fecha]
            ids_faltantes = ids_a_cargo - ids_con_asistencia
            
            if ids_faltantes:
                str_fecha = fecha.strftime('%d-%m-%Y')
                for emp in empleados_a_cargo:
                    if emp.id_empleado in ids_faltantes:
                        nombres = emp.nombres or ''
                        apellidos = getattr(emp, 'apellidos', '') or ''
                        nombre_completo = f"{apellidos} {nombres}".strip()
                        
                        alertas.append({
                            "tipo": "advertencia",
                            "id_empleado": emp.id_empleado,
                            "fecha_cruda": fecha.strftime('%Y-%m-%d'),
                            "mensaje": f"Sin asistencia registrada el día {str_fecha} para {nombre_completo}."
                        })

        for fecha in feriados_a_evaluar:
            ids_con_asistencia = asistencias_validas_por_fecha[fecha]
            ids_presentes = ids_a_cargo.intersection(ids_con_asistencia)
            
            if ids_presentes:
                str_fecha = fecha.strftime('%d-%m-%Y')
                for emp in empleados_a_cargo:
                    if emp.id_empleado in ids_presentes:
                        nombres = emp.nombres or ''
                        apellidos = getattr(emp, 'apellidos', '') or ''
                        nombre_completo = f"{apellidos} {nombres}".strip()
                        
                        alertas.append({
                            "tipo": "advertencia", 
                            "id_empleado": emp.id_empleado,
                            "fecha_cruda": fecha.strftime('%Y-%m-%d'),
                            "mensaje": f"⚠️ Trabajó en Feriado: Asistencia registrada el {str_fecha} para {nombre_completo}."
                        })

        print(f"🏁 [ALERTAS] Proceso terminado. Total general de alertas: {len(alertas)}", flush=True)
        return alertas

    except Exception as e:
        print(f"❌ [ERROR CRÍTICO - ALERTAS] Hubo un fallo en generar_alertas_asistencia: {e}")
        traceback.print_exc()  
        return []


@app.route('/api/detalle_alerta')
def api_detalle_alerta():
    # ... Tu función api_detalle_alerta sigue igual ...
    print("\n--- 📞 [API] Petición a /api/detalle_alerta iniciada ---")
    try:
        id_empleado = request.args.get('id')
        fecha_str = request.args.get('fecha')
        
        if not id_empleado or not fecha_str:
            return jsonify({"error": "Faltan datos"}), 400
            
        empleado = Empleado.query.filter_by(id_empleado=id_empleado).first()
        
        if not empleado:
            return jsonify({"error": "Empleado no encontrado"}), 404
            
        nombres = empleado.nombres or ''
        apellidos = getattr(empleado, 'apellidos', '') or ''
        
        telefono = getattr(empleado, 'telefono', '') or ''
        telefono = telefono.strip()
        if telefono and not telefono.startswith('51') and not telefono.startswith('+51'):
            telefono = f"51{telefono}"
            
        data = {
            "nombre_completo": f"{apellidos} {nombres}".strip(),
            "area": empleado.area or "Sin área",
            "fecha_incidencia": fecha_str,
            "telefono": telefono
        }
        
        return jsonify(data)
        
    except Exception as e:
        print(f"❌ [ERROR CRÍTICO - API] Fallo al obtener detalles de alerta: {e}")
        traceback.print_exc()
        return jsonify({"error": "Error interno del servidor", "detalle": str(e)}), 500



########## RUTAS ###########
import io
import os
import json
import time
import math
import re
import logging
import unicodedata
import traceback
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd
from flask import request, jsonify, send_file, g   # 'g' se deja por si otra seccion lo usa
from sqlalchemy import or_
from sklearn.cluster import KMeans

# Validacion direccion <-> coordenada. routes.py vive dentro del paquete 'app',
# asi que el import es relativo (los dos archivos van en la carpeta app\).
# Si algun dia se ponen en la raiz del proyecto, el segundo intento los encuentra.
try:
    from .rutas_direcciones import (validar_df as _validar_direcciones_df,
                                    campos_direccion as _campos_direccion,
                                    alertas_direccion as _alertas_direccion,
                                    ETIQUETAS_EXPORT as _ETIQ_DIR,
                                    ESTADOS_VERDES as _DIR_VERDES,
                                    ESTADOS_ROJOS as _DIR_ROJOS)
except ImportError:
    from rutas_direcciones import (validar_df as _validar_direcciones_df,
                                   campos_direccion as _campos_direccion,
                                   alertas_direccion as _alertas_direccion,
                                   ETIQUETAS_EXPORT as _ETIQ_DIR,
                                   ESTADOS_VERDES as _DIR_VERDES,
                                   ESTADOS_ROJOS as _DIR_ROJOS)

log = logging.getLogger(__name__)

# Punto exacto del lote desde el GIS corporativo de Sedalib (ver gis_sedalib.py)
try:
    from . import gis_sedalib as _gis
except ImportError:
    import gis_sedalib as _gis

try:
    from scipy.spatial import cKDTree
except Exception:                                    # pragma: no cover
    cKDTree = None

try:
    from pyproj import Transformer
    _A_UTM = Transformer.from_crs("EPSG:4326", "EPSG:32717", always_xy=True)
    _A_GEO = Transformer.from_crs("EPSG:32717", "EPSG:4326", always_xy=True)
except Exception:                                    # pragma: no cover
    _A_UTM = _A_GEO = None
    log.warning("pyproj no esta instalado: se usan las formulas UTM propias (mismo resultado).")

# ---- UTM 17S <-> grados sin pyproj (formulas de Snyder, WGS84; error < 1 mm en la zona)
_WGS_A = 6378137.0
_WGS_E2 = (1 / 298.257223563) * (2 - 1 / 298.257223563)
_WGS_EP2 = _WGS_E2 / (1 - _WGS_E2)
_UTM_K0 = 0.9996
_UTM_LON0 = np.radians(-81.0)          # meridiano central de la zona 17
_UTM_FN = 10000000.0                   # falso norte del hemisferio sur


def _utm17s_desde_grados(lon, lat):
    a, e2, ep2, k0 = _WGS_A, _WGS_E2, _WGS_EP2, _UTM_K0
    e4, e6 = e2 * e2, e2 * e2 * e2
    phi = np.radians(lat)
    s, c, t = np.sin(phi), np.cos(phi), np.tan(phi)
    n = a / np.sqrt(1 - e2 * s * s)
    tt, cc = t * t, ep2 * c * c
    aa = c * (np.radians(lon) - _UTM_LON0)
    m = a * ((1 - e2 / 4 - 3 * e4 / 64 - 5 * e6 / 256) * phi
             - (3 * e2 / 8 + 3 * e4 / 32 + 45 * e6 / 1024) * np.sin(2 * phi)
             + (15 * e4 / 256 + 45 * e6 / 1024) * np.sin(4 * phi)
             - (35 * e6 / 3072) * np.sin(6 * phi))
    x = k0 * n * (aa + (1 - tt + cc) * aa ** 3 / 6
                  + (5 - 18 * tt + tt * tt + 72 * cc - 58 * ep2) * aa ** 5 / 120) + 500000.0
    y = k0 * (m + n * t * (aa * aa / 2 + (5 - tt + 9 * cc + 4 * cc * cc) * aa ** 4 / 24
                           + (61 - 58 * tt + tt * tt + 600 * cc - 330 * ep2) * aa ** 6 / 720))
    return x, y + _UTM_FN


def _grados_desde_utm17s(x, y):
    a, e2, ep2, k0 = _WGS_A, _WGS_E2, _WGS_EP2, _UTM_K0
    e1 = (1 - np.sqrt(1 - e2)) / (1 + np.sqrt(1 - e2))
    m = (np.asarray(y, dtype="float64") - _UTM_FN) / k0
    mu = m / (a * (1 - e2 / 4 - 3 * e2 * e2 / 64 - 5 * e2 ** 3 / 256))
    phi1 = (mu + (3 * e1 / 2 - 27 * e1 ** 3 / 32) * np.sin(2 * mu)
            + (21 * e1 ** 2 / 16 - 55 * e1 ** 4 / 32) * np.sin(4 * mu)
            + (151 * e1 ** 3 / 96) * np.sin(6 * mu)
            + (1097 * e1 ** 4 / 512) * np.sin(8 * mu))
    s, c, t = np.sin(phi1), np.cos(phi1), np.tan(phi1)
    n1 = a / np.sqrt(1 - e2 * s * s)
    r1 = a * (1 - e2) / (1 - e2 * s * s) ** 1.5
    t1, c1 = t * t, ep2 * c * c
    d = (np.asarray(x, dtype="float64") - 500000.0) / (n1 * k0)
    lat = phi1 - (n1 * t / r1) * (d * d / 2
                                  - (5 + 3 * t1 + 10 * c1 - 4 * c1 * c1 - 9 * ep2) * d ** 4 / 24
                                  + (61 + 90 * t1 + 298 * c1 + 45 * t1 * t1 - 252 * ep2
                                     - 3 * c1 * c1) * d ** 6 / 720)
    lon = _UTM_LON0 + (d - (1 + 2 * t1 + c1) * d ** 3 / 6
                       + (5 - 2 * c1 + 28 * t1 - 3 * c1 * c1 + 8 * ep2 + 24 * t1 * t1)
                       * d ** 5 / 120) / c
    return np.degrees(lon), np.degrees(lat)



# =============================================================================
#  CONFIGURACION OPERATIVA  (todo lo tuneable vive aqui)
# =============================================================================
CFG = {
    # --- Tiempos ---
    "MIN_INSPECCION":        20,      # minutos dentro del predio
    "VELOCIDAD_KMH":         15.0,    # velocidad urbana efectiva
    "FACTOR_RUTA":           1.35,    # euclidiano -> calle real
    "MIN_TRASLADO_FIJO":     2,       # estacionar / ubicar el predio
    "MIN_TRASLADO_CERCANO":  1,       # el mismo buffer si estan a menos de 200 m
    "TRASLADO_NOMINAL":      8,       # solo para estimar cuantas cargas abrir

    # --- Jornada ---
    "JORNADA_INICIO":        7 * 60,   # 07:00
    "JORNADA_FIN":           18 * 60,  # 18:00 (muro duro)
    "JORNADA_PREFERIDA_FIN": 14 * 60,  # 14:00 (preferencia blanda, inspecciones)
    "JORNADA_MASIVA_MIN_H":  6,        # actividades masivas: minimo deseado
    "JORNADA_MASIVA_MAX_H":  8,        # actividades masivas: maximo duro
    "MAX_TECNICOS_DIA":      16,       # SOLO respaldo para recalcular. La cuadrilla
                                       # real la escribe el usuario en el modal,
                                       # porque no es la misma para inspecciones
                                       # que para lecturas. Nunca es un muro: si el
                                       # trabajo no entra se abren mas cargas y se
                                       # avisa, antes que dejar registros fuera.
    "TOPE_DIARIO":           15,       # registros maximos por carga/dia
    "TOPE_POR_FRANJA_HORA":  3.0,      # techo: 3/hora -> hasta 6 en una franja de 2h.
                                       # Llegar a 5 o 6 solo pasa con predios pegados;
                                       # el reloj real es el que decide.
    "TOLERANCIA_FRANJA_MIN": 10,       # minutos de gracia al cierre de franja
    "DURACION_FRANJA_DEFECTO": 120,    # si la celda trae una sola hora

    # --- Geografia ---
    "RADIO_MISMA_LOCALIDAD_M": 6000,   # diametro max de una carga
    "RADIO_CONURBACION_M":     3000,   # max entre predios de distritos distintos
    "RADIO_MEZCLA_ACEPTABLE_M": 15000, # hasta aqui juntar localidades es razonable
                                       # (Moche-Salaverry son ~10 km); mas alla
                                       # se avisa mas fuerte, pero decide el usuario
    "CONURBACION_ACTIVA":      True,   # False = ni siquiera Trujillo metro se mezcla
    "UMBRAL_CONSOLIDACION":    4,      # se intenta disolver cargas de <= N registros
    "MAX_KM_INSERCION":        6.0,    # km extra maximos al reubicar un predio
    "MAX_RECEPTORAS_EVALUADAS": 12,    # vecinas evaluadas al consolidar
    "MAX_VUELTAS_CONSOLIDACION": 40,

    # --- Rendimiento ---
    "VECINOS_CANDIDATOS":      12,     # predios cercanos que evalua cada carga

    # --- Geocodificacion ---
    "MAX_GEOCODE_POR_PETICION": 800,
    "GEOCODE_WORKERS":          6,
    "GEOCODE_TIMEOUT":          6,
    "GEOCODE_RADIO_VALIDACION_M": 25000,
    "GEOCODE_SCORE_MINIMO":     80,     # precision minima aceptada de ArcGIS
    "GEOCODE_USAR_NOMINATIM":   True,   # segundo intento con OpenStreetMap
    "MAX_NOMINATIM_POR_PETICION": 150,  # va en serie: hay que acotarlo
    "NOMINATIM_USER_AGENT":     "radian-rutas/1.0",
    "NOMINATIM_PAUSA_S":        1.1,    # su politica de uso exige 1 req/segundo

    # --- Localidades que el diccionario no reconoce ---
    # Los AAHH, urbanizaciones y sectores no son distritos: estan DENTRO de uno.
    # Si cada nombre desconocido arma su propia localidad, la pared de
    # localidades le prohibe juntarse con el distrito que lo contiene y cada uno
    # termina cerrando una carga suelta de 2 o 3 registros. Por eso se miden
    # contra los distritos reconocidos y se absorben en el mas cercano.
    "ABSORBER_DESCONOCIDAS":  True,
    "RADIO_ABSORCION_M":      12000,   # un AAHH mas lejos que esto no se absorbe
    "MIN_MUESTRA_ABSORCION":  3,       # puntos minimos para ubicar un nombre

    # --- Auditoria de coordenadas de catastro ---
    # No todas las coordenadas que hay en la base son ciertas. Estas cifras
    # deciden cuando una se considera imposible. Todo se mide contra la nube de
    # predios de la MISMA localidad, que sale del propio Excel y no cuesta una
    # sola consulta a internet.
    "AUDITAR_COORDENADAS":    True,    # se puede apagar desde el modal
    "COORD_REGION_X":         (600000, 850000),      # UTM 17S, La Libertad holgada
    "COORD_REGION_Y":         (9000000, 9300000),
    "COORD_MIN_MUESTRA":      5,       # puntos minimos para opinar de una localidad
    "COORD_RADIO_PISO_M":     5000,    # nunca se marca por debajo de esto
    "COORD_RADIO_TECHO_M":    25000,   # ni se tolera por encima
    "COORD_MIN_LOCALIDADES_RELLENO": 3,  # misma coordenada en N localidades = relleno

    # --- Validacion direccion <-> coordenada (validador_direcciones.py) ---
    "VALIDAR_DIRECCIONES":  True,      # se puede apagar desde el modal
    "CALLES_OSM_ARCHIVO":   os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                         "data", "calles_osm.json"),
    "DIR_USAR_GEOCODER":    True,      # segunda opinion, solo para los dudosos
    "DIR_TOL_OK_M":         150,       # a esto de su calle: correcta
    "DIR_TOL_MAL_M":        400,       # mas lejos: no corresponde
    "DIR_ANCLA_MAX_M":      800,       # la calle debe pasar a esto de su urbanizacion
    "DIR_HAB_MAX_M":        1500,      # mas lejos de su urbanizacion: esta en otra
    "DIR_CONSENSO_MIN":     3,         # predios de la misma calle para comparar
    "DIR_MAX_GEOCODE":      150,       # consultas al geocodificador por proceso

    # --- Ubicacion acotada a la localidad y correcciones manuales ---
    "LOCALIDAD_MIN_PUNTOS":      5,     # puntos de catastro para calcular la zona con datos propios
    "LOCALIDAD_MARGEN_M":        800,   # se suma al percentil 90 de la nube de la localidad
    "LOCALIDAD_RADIO_MIN_M":     2000,
    "LOCALIDAD_RADIO_MAX_M":     8000,
    "LOCALIDAD_RADIO_DEFECTO_M": 5000,  # alrededor del centro OSM si hay pocos puntos
    "GEOCODE_CANDIDATOS":        6,     # candidatos del geocodificador que se evaluan

    # --- GIS de Sedalib (punto exacto del lote por suministro) ---
    # Solo funciona si el servidor tiene credenciales (ver gis_sedalib.py).
    "GIS_SEDALIB_ACTIVO":          True,
    "GIS_SEDALIB_HILOS":           4,     # consultas a la vez (no saturar a Sedalib)
    "GIS_SEDALIB_MAX_POR_PROCESO": 300,
    "GIS_SEDALIB_MAX_SEG":         15,    # tiempo maximo esperando a Sedalib por proceso
    "GIS_SEDALIB_CACHE_DIAS":      30,    # un lote encontrado se reutiliza 30 dias
    "GIS_SEDALIB_CACHE_NO_DIAS":   7,     # un "no lo tiene" se vuelve a preguntar a los 7

    # --- Buscador por suministro: fotos del historial ---
    # Servidor publico donde estan las fotos (el mismo que usa Fotoconsulta)
    "FOTOS_URL_BASE":     "http://200.233.44.171/app_oraclesedalib/public/storage/images",
    "FOTOS_HILOS":        8,      # fechas que se piden a la vez al servidor de fotos
    "FOTOS_MAX_SEG":      8,      # tiempo maximo pidiendo fechas en una busqueda
    "FOTOS_MAX_CONSULTA": 250,    # fotos nuevas por busqueda (el resto, en la siguiente)
    "RUTAS_MOVIL_HORAS":  16,     # cuanto dura el pase de la app movil al modulo Rutas
    "RUTAS_MOVIL_MAX_HORA": 300,  # busquedas por usuario y por hora desde la app

    # --- BD ---
    "DB_CHUNK": 900,
}

# =============================================================================
#  DICCIONARIO DE LOCALIDADES
# =============================================================================
ZONAS = {
    "EL MILAGRO":           ["EL MILAGRO", "MILAGRO"],
    "HUANCHACO":            ["HUANCHACO", "HUANCHAQUITO"],
    "MOCHE":                ["MOCHE", "LAS DELICIAS"],
    "SALAVERRY":            ["SALAVERRY"],
    "LAREDO":               ["LAREDO"],
    "CHEPEN":               ["CHEPEN"],
    "PACANGUILLA":          ["PACANGUILLA"],
    "PAIJAN":               ["PAIJAN"],
    "CHOCOPE":              ["CHOCOPE"],
    "PUERTO MALABRIGO":     ["PUERTO MALABRIGO", "MALABRIGO", "RAZURI"],
    "EL PORVENIR":          ["EL PORVENIR", "PORVENIR"],
    "LA ESPERANZA":         ["LA ESPERANZA", "ESPERANZA"],
    "FLORENCIA DE MORA":    ["FLORENCIA DE MORA", "FLORENCIA"],
    "VICTOR LARCO HERRERA": ["VICTOR LARCO HERRERA", "VICTOR LARCO", "BUENOS AIRES"],
    "TRUJILLO":             ["TRUJILLO"],
}

# Unicos distritos autorizados a compartir una misma carga (y aun asi solo si
# los predios estan a <= RADIO_CONURBACION_M entre si).
CONURBACION = {
    "TRUJILLO", "EL PORVENIR", "LA ESPERANZA",
    "FLORENCIA DE MORA", "VICTOR LARCO HERRERA",
}
BLOQUE_CONURBADO = "TRUJILLO METROPOLITANO"


# =============================================================================
#  UTILIDADES
# =============================================================================
def _norm(v):
    """Mayusculas, sin tildes, sin espacios repetidos."""
    if v is None:
        return ""
    t = str(v)
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode("ascii")
    t = " ".join(t.upper().strip().split())
    return "" if t in ("NAN", "NONE", "NULL", "-") else t


def _lotes(seq, n):
    seq = list(seq)
    for i in range(0, len(seq), n):
        yield seq[i:i + n]


def _dist(a, b):
    return math.hypot(a["math_x"] - b["math_x"], a["math_y"] - b["math_y"])


def _min_traslado(metros, cfg):
    """
    Minutos para ir de un predio al siguiente. El buffer fijo (estacionar,
    ubicar el predio) se reduce cuando los predios estan pegados: caminar a la
    casa de al lado no cuesta lo mismo que mover la moto y volver a parquear.
    Es lo que permite meter 5 o 6 inspecciones en una franja de 2 h cuando la
    manzana es la misma.
    """
    km = (metros / 1000.0) * cfg["FACTOR_RUTA"]
    fijo = cfg["MIN_TRASLADO_FIJO"]
    if metros < 200:
        fijo = cfg["MIN_TRASLADO_CERCANO"]
    return (km / cfg["VELOCIDAD_KMH"]) * 60.0 + fijo


def _serie_fechas(serie):
    """Convierte a datetime detectando si el formato es dd/mm o mm/dd, sin
    dejar que pandas adivine fila por fila."""
    import warnings
    s = serie.astype(str).str.strip()
    muestra = [v for v in s.head(300) if v and v.lower() != "nan"]
    dayfirst = False
    for v in muestra:
        m = re.match(r"^(\d{1,2})[/\-](\d{1,2})[/\-]\d{2,4}", v)
        if m and int(m.group(1)) > 12:
            dayfirst = True
            break
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return pd.to_datetime(s, errors="coerce", dayfirst=dayfirst)


def _hhmm(minutos):
    if minutos is None:
        return ""
    m = int(round(minutos)) % (24 * 60)
    h, mn = divmod(m, 60)
    suf = "AM" if h < 12 else "PM"
    h12 = h % 12 or 12
    return "%02d:%02d %s" % (h12, mn, suf)


# =============================================================================
#  PARSEO DE FRANJAS HORARIAS
# =============================================================================
_RE_HORA = re.compile(r"(\d{1,2})\s*[:\.]\s*(\d{2})(?:\s*[:\.]\s*\d{2})?\s*(A\.?\s?M\.?|P\.?\s?M\.?)?")


def _a_minutos(h, m, meridiem):
    h, m = int(h), int(m)
    if meridiem:
        pm = meridiem.replace(".", "").replace(" ", "").upper() == "PM"
        if pm and h < 12:
            h += 12
        if not pm and h == 12:
            h = 0
    elif h < 7:
        # En este negocio nadie trabaja a la 1 de la madrugada: 1:00 -> 13:00
        h += 12
    return h * 60 + m


def _parse_franja(texto, cfg):
    """
    '07:00 AM - 09:00 AM' -> (420, 540, '07:00 AM - 09:00 AM')
    Devuelve None si la celda no contiene ninguna hora reconocible.
    """
    s = _norm(texto)
    if not s:
        return None
    tk = _RE_HORA.findall(s)
    if not tk:
        m = re.findall(r"\b(\d{1,2})\b", s)
        if len(m) >= 2:
            ini = _a_minutos(m[0], 0, None)
            fin = _a_minutos(m[1], 0, None)
            if fin > ini:
                return ini, fin, s
        return None
    ini = _a_minutos(*tk[0])
    if len(tk) >= 2:
        fin = _a_minutos(*tk[1])
    else:
        fin = ini + cfg["DURACION_FRANJA_DEFECTO"]
    if fin <= ini:
        fin = ini + cfg["DURACION_FRANJA_DEFECTO"]
    ini = max(ini, cfg["JORNADA_INICIO"])
    fin = min(fin, cfg["JORNADA_FIN"])
    if fin <= ini:
        return None
    return ini, fin, s


# =============================================================================
#  IDENTIFICACION DE LOCALIDAD
# =============================================================================
def _match_zona(texto):
    if not texto:
        return None
    for zona, alias in ZONAS.items():
        if texto in alias:
            return zona
    for zona, alias in ZONAS.items():
        for a in alias:
            if re.search(r"\b%s\b" % re.escape(a), texto):
                return zona
    return None


def _identificar_localidad(distrito, urbanizacion, via):
    """
    Prioridad estricta: distrito > urbanizacion > via.
    La via SOLO se usa si distrito y urbanizacion vienen vacios, porque
    "AV. LARCO" o "URB. BUENOS AIRES" en pleno centro de Trujillo hacian que
    la version anterior mandara el predio a Victor Larco.
    """
    d, u, v = _norm(distrito), _norm(urbanizacion), _norm(via)
    for campo in (d, u):
        z = _match_zona(campo)
        if z:
            return z
    if not d and not u:
        z = _match_zona(v)
        if z:
            return z
    if d:
        return "OTRA: %s" % d
    if u:
        return "OTRA: %s" % u
    return "SIN LOCALIDAD"


def _bloque_de(localidad, cfg):
    if cfg["CONURBACION_ACTIVA"] and localidad in CONURBACION:
        return BLOQUE_CONURBADO
    return localidad


# =============================================================================
#  COORDENADAS
# =============================================================================
def _mascara_valida(x, y):
    """Vectorizado. Acepta WGS84 (Peru) o UTM 17S."""
    x = np.array(pd.to_numeric(x, errors="coerce"), dtype="float64", copy=True)
    y = np.array(pd.to_numeric(y, errors="coerce"), dtype="float64", copy=True)
    geo = (x >= -83) & (x <= -68) & (y >= -20) & (y <= 0)
    utm = (x >= 100000) & (x <= 900000) & (y >= 7500000) & (y <= 10000000)
    return x, y, (geo | utm)


def _auditar_coordenadas(df, conf, col_sum):
    """
    Busca coordenadas de catastro que NO pueden ser ciertas, sin salir a
    internet y sin comparar direccion por direccion (eso costaria una consulta
    por registro y mataria el tiempo de proceso).

    La idea: el Excel ya dice a que localidad pertenece cada suministro, y la
    nube de coordenadas de esa misma localidad es la referencia gratis. Si un
    predio dice SALAVERRY pero su coordenada cae a 30 km de donde estan los
    otros predios de Salaverry, esa coordenada esta mal, y para saberlo no hizo
    falta geocodificar nada.

    Tres capas, todas vectorizadas:
      1. FUERA DE LA REGION. La coordenada no cae ni en La Libertad ni cerca.
         No hay discusion posible: esta mal.
      2. RELLENO COMPARTIDO. La misma coordenada exacta repetida en TRES o mas
         localidades distintas es un valor por defecto que alguien cargo (la
         oficina, el centro del distrito), no la ubicacion del predio. Ojo: la
         misma coordenada repetida DENTRO de una localidad es legitima, son los
         departamentos de un edificio, y esos no se tocan.
      3. LEJOS DE SU PROPIA LOCALIDAD. Distancia a la mediana de su localidad
         mayor que un radio que se calcula con la dispersion real de esa
         localidad (mediana + 3 MAD), con piso y techo para que un distrito
         grande no sature de avisos ni uno chico se vuelva un colador.

    Antes de condenar una coordenada se intenta arreglarla gratis: si al
    intercambiar X con Y el punto cae dentro de su localidad, era una inversion
    de columnas al cargar la data y se corrige en el acto.

    Devuelve (detalle, contadores). NO borra nada: marca las filas malas
    poniendo cx/cy en NaN para que el paso de geocodificacion que viene despues
    intente ubicarlas por direccion, igual que a las que nunca tuvieron
    coordenada.
    """
    detalle, cont = [], {"revisadas": 0, "fuera_region": 0, "relleno": 0,
                         "lejos": 0, "corregidas_ejes": 0, "sospechosas": 0}
    # Las ubicaciones fijadas a mano por el supervisor no se auditan: son la verdad.
    con_coord = (df["cx"].notna() & (df["origen"].astype(str) != ORIGEN_MANUAL)).to_numpy()
    cont["revisadas"] = int(con_coord.sum())
    if cont["revisadas"] == 0:
        return detalle, cont

    idx = df.index[con_coord]
    cx = df.loc[idx, "cx"].to_numpy(dtype="float64")
    cy = df.loc[idx, "cy"].to_numpy(dtype="float64")
    ux, uy, lon, lat = _a_metros_y_grados(cx, cy)
    loc = df.loc[idx, "__loc__"].astype(str).to_numpy()

    # --- capa 1: fuera de la region ---------------------------------------
    # La Libertad entra holgada en esta ventana; se deja margen para no marcar
    # de mas a los predios de los limites provinciales.
    fuera = ~((conf["COORD_REGION_X"][0] <= ux) & (ux <= conf["COORD_REGION_X"][1]) &
              (conf["COORD_REGION_Y"][0] <= uy) & (uy <= conf["COORD_REGION_Y"][1]))
    fuera |= ~np.isfinite(ux) | ~np.isfinite(uy)

    # --- capa 2: relleno compartido entre localidades ---------------------
    relleno = np.zeros(len(idx), dtype=bool)
    clave = [(round(float(a), 0), round(float(b), 0)) if np.isfinite(a) and np.isfinite(b)
             else None for a, b in zip(ux, uy)]
    locs_por_punto = {}
    for k, l in zip(clave, loc):
        if k is not None:
            locs_por_punto.setdefault(k, set()).add(l)
    compartidos = {k for k, v in locs_por_punto.items()
                   if len(v) >= conf["COORD_MIN_LOCALIDADES_RELLENO"]}
    if compartidos:
        relleno = np.array([k in compartidos for k in clave], dtype=bool)

    # --- capa 3: lejos de su propia localidad -----------------------------
    # La mediana aguanta que hasta la mitad de los puntos de una localidad esten
    # mal; el promedio no, por eso no se usa promedio.
    lejos = np.zeros(len(idx), dtype=bool)
    dist_a_centro = np.full(len(idx), np.nan)
    sano = ~fuera & ~relleno
    centros, radios = {}, {}
    for l in np.unique(loc):
        sel = (loc == l) & sano
        n = int(sel.sum())
        if n < conf["COORD_MIN_MUESTRA"]:
            continue                      # muy pocos puntos para opinar
        mx = float(np.median(ux[sel]))
        my = float(np.median(uy[sel]))
        d = np.hypot(ux[sel] - mx, uy[sel] - my)
        med = float(np.median(d))
        mad = float(np.median(np.abs(d - med))) * 1.4826
        radio = med + 3.0 * mad
        radio = max(conf["COORD_RADIO_PISO_M"], min(conf["COORD_RADIO_TECHO_M"], radio))
        centros[l], radios[l] = (mx, my), radio

    for i in range(len(idx)):
        c = centros.get(loc[i])
        if not c:
            continue
        dist_a_centro[i] = math.hypot(ux[i] - c[0], uy[i] - c[1])
        if not fuera[i] and not relleno[i] and dist_a_centro[i] > radios[loc[i]]:
            lejos[i] = True

    # --- las que catastro devolvio pero ni siquiera parecen coordenadas ----
    # No entran en las capas de arriba porque ya venian en NaN, pero merecen el
    # mismo intento de reparacion: el este y el norte cambiados de columna dan
    # justamente un par que no pasa ningun filtro.
    _rescatar_ejes_invalidos(df, conf, col_sum, centros, radios, detalle, cont)

    sospechosa = fuera | relleno | lejos
    if not sospechosa.any():
        return detalle, cont

    # --- reparacion gratis: ejes intercambiados ---------------------------
    # Cargar el norte en la columna del este es el error mas comun al importar.
    # Solo se acepta la correccion si el punto corregido cae DENTRO del radio de
    # su localidad: si no lo verifica la nube, no se toca.
    for i in np.flatnonzero(sospechosa):
        c = centros.get(loc[i])
        if not c:
            continue
        sx, sy, _ok = _mascara_valida(np.array([cy[i]]), np.array([cx[i]]))
        if not bool(_ok[0]):
            continue
        vx, vy, _, _ = _a_metros_y_grados(sx, sy)
        if not (np.isfinite(vx[0]) and np.isfinite(vy[0])):
            continue
        if math.hypot(vx[0] - c[0], vy[0] - c[1]) <= radios[loc[i]]:
            j = idx[i]
            _, _, nlon, nlat = _a_metros_y_grados(sx, sy)
            df.at[j, "cx"], df.at[j, "cy"] = float(cy[i]), float(cx[i])
            df.at[j, "origen"] = "catastro (ejes corregidos)"
            sospechosa[i] = False
            cont["corregidas_ejes"] += 1
            detalle.append({
                "suministro": str(df.at[j, col_sum]),
                "localidad": loc[i], "estado": "corregida",
                "lon_registrada": _num(lon[i]), "lat_registrada": _num(lat[i]),
                "lon_corregida": _num(nlon[0]), "lat_corregida": _num(nlat[0]),
                "direccion": str(df.at[j, "__dir_txt__"] or ""),
                "motivo": "las columnas este y norte venian intercambiadas"})

    # --- las que siguen mal: se sueltan para que las ubique la direccion ---
    for i in np.flatnonzero(sospechosa):
        j = idx[i]
        if fuera[i]:
            motivo = "la coordenada cae fuera de la region"
        elif relleno[i]:
            motivo = ("coordenada de relleno: la misma esta repetida en varias "
                      "localidades distintas")
        else:
            motivo = ("cae a %.1f km del resto de predios de %s (el limite para "
                      "esa localidad es %.1f km)"
                      % (dist_a_centro[i] / 1000.0, loc[i],
                         radios[loc[i]] / 1000.0))
        detalle.append({
            "suministro": str(df.at[j, col_sum]),
            "localidad": loc[i], "estado": "descartada",
            "lon_registrada": _num(lon[i]), "lat_registrada": _num(lat[i]),
            "lon_corregida": None, "lat_corregida": None,
            "direccion": str(df.at[j, "__dir_txt__"] or ""),
            "motivo": motivo})
        df.at[j, "cx"], df.at[j, "cy"] = np.nan, np.nan
        df.at[j, "origen"] = None
        df.at[j, "__auditada__"] = motivo

    # Se suma, no se asigna: el rescate de ejes invalidos ya conto lo suyo.
    cont["fuera_region"] += int((fuera & sospechosa).sum())
    cont["relleno"] += int((relleno & sospechosa).sum())
    cont["lejos"] += int((lejos & sospechosa).sum())
    cont["sospechosas"] += int(sospechosa.sum())
    return detalle, cont


def _rescatar_ejes_invalidos(df, conf, col_sum, centros, radios, detalle, cont):
    """
    Catastro devolvio un par de numeros que no es una coordenada valida. Casi
    siempre es el norte cargado en la columna del este: 9'103.500 no puede ser
    un este, pero si un norte. Se prueba el intercambio y solo se acepta si el
    punto resultante cae dentro de la nube de su propia localidad.

    Lo que no se puede rescatar se reporta igual, para que quede claro que la
    base tenia un valor basura y no simplemente un campo vacio.
    """
    if "__cx_bruto__" not in df.columns:
        return
    bx = pd.to_numeric(df["__cx_bruto__"], errors="coerce").to_numpy(dtype="float64")
    by = pd.to_numeric(df["__cy_bruto__"], errors="coerce").to_numpy(dtype="float64")
    sin_coord = df["cx"].isna().to_numpy()
    hay_bruto = np.isfinite(bx) & np.isfinite(by)
    objetivo = np.flatnonzero(sin_coord & hay_bruto)
    if objetivo.size == 0:
        return

    filas = df.index.to_numpy()
    locs = df["__loc__"].astype(str).to_numpy()
    for k in objetivo:
        j = filas[k]
        loc = locs[k]
        cont["revisadas"] += 1
        motivo = "catastro devolvio una coordenada que no es valida"
        c = centros.get(loc)
        if c:
            sx, sy, ok = _mascara_valida(np.array([by[k]]), np.array([bx[k]]))
            if bool(ok[0]):
                vx, vy, nlon, nlat = _a_metros_y_grados(sx, sy)
                if (np.isfinite(vx[0]) and np.isfinite(vy[0]) and
                        math.hypot(vx[0] - c[0], vy[0] - c[1]) <= radios[loc]):
                    df.at[j, "cx"], df.at[j, "cy"] = float(by[k]), float(bx[k])
                    df.at[j, "origen"] = "catastro (ejes corregidos)"
                    cont["corregidas_ejes"] += 1
                    cont["sospechosas"] += 1
                    detalle.append({
                        "suministro": str(df.at[j, col_sum]),
                        "localidad": loc, "estado": "corregida",
                        "lon_registrada": _num(bx[k]), "lat_registrada": _num(by[k]),
                        "lon_corregida": _num(nlon[0]), "lat_corregida": _num(nlat[0]),
                        "direccion": str(df.at[j, "__dir_txt__"] or ""),
                        "motivo": "las columnas este y norte venian intercambiadas"})
                    continue
        cont["fuera_region"] += 1
        cont["sospechosas"] += 1
        detalle.append({
            "suministro": str(df.at[j, col_sum]),
            "localidad": loc, "estado": "descartada",
            "lon_registrada": _num(bx[k]), "lat_registrada": _num(by[k]),
            "lon_corregida": None, "lat_corregida": None,
            "direccion": str(df.at[j, "__dir_txt__"] or ""),
            "motivo": motivo})
        df.at[j, "__auditada__"] = motivo


def _es_desconocida(loc):
    """True si el nombre no corresponde a ningun distrito del diccionario."""
    s = str(loc or "")
    return s.startswith("OTRA: ") or s == "SIN LOCALIDAD" or s == ""


def _absorber_localidades(df, conf):
    """
    Un AAHH, una urbanizacion o un sector NO son un distrito: estan dentro de
    uno. Cuando el Excel trae ese nombre en el campo de distrito, el sistema no
    lo reconoce y lo trata como una localidad propia; la pared de localidades le
    prohibe entonces juntarse con el distrito que fisicamente lo contiene, y
    cada nombre termina cerrando una carga suelta de dos o tres registros. Con
    trescientos nombres asi, salen trescientas cargas de mas.

    Aqui cada nombre desconocido se ubica con la mediana de SUS predios y se
    compara con el centro de los distritos que si se reconocen. Si el mas
    cercano esta dentro del radio de absorcion, todos los registros de ese
    nombre pasan a ese distrito y se rutean junto al resto.

    La decision es por NOMBRE, no por registro: un AAHH es un lugar y todos sus
    predios van al mismo sitio, incluidos los que no tienen coordenada. Los
    distritos reconocidos no se tocan: SALAVERRY sigue sin poder mezclarse con
    TRUJILLO, que es la regla de siempre.
    """
    info = {"nombres": 0, "registros": 0, "detalle": [], "sin_absorber": 0}
    if not conf.get("ABSORBER_DESCONOCIDAS", True):
        return info

    loc = df["__loc__"].astype(str)
    desconocida = loc.map(_es_desconocida)
    if not desconocida.any():
        return info

    con_coord = df["cx"].notna() & df["cy"].notna()
    ux = np.full(len(df), np.nan)
    uy = np.full(len(df), np.nan)
    if con_coord.any():
        mx, my, _, _ = _a_metros_y_grados(df.loc[con_coord, "cx"].to_numpy(),
                                          df.loc[con_coord, "cy"].to_numpy())
        ux[con_coord.to_numpy()] = mx
        uy[con_coord.to_numpy()] = my

    minimo = conf["MIN_MUESTRA_ABSORCION"]
    centros, nombres = [], []
    for nom, g in df[~desconocida & con_coord].groupby(loc[~desconocida & con_coord]):
        pos = g.index.map(lambda i: df.index.get_loc(i))
        px, py = ux[list(pos)], uy[list(pos)]
        px, py = px[np.isfinite(px)], py[np.isfinite(py)]
        if len(px) < minimo:
            continue
        centros.append((float(np.median(px)), float(np.median(py))))
        nombres.append(str(nom))
    if not centros:
        return info

    arr = np.asarray(centros, dtype="float64")
    radio = float(conf["RADIO_ABSORCION_M"])
    cambios = {}
    for nom, g in df[desconocida].groupby(loc[desconocida]):
        pos = [df.index.get_loc(i) for i in g.index]
        px, py = ux[pos], uy[pos]
        ok = np.isfinite(px) & np.isfinite(py)
        if int(ok.sum()) < 1:
            info["sin_absorber"] += 1
            continue
        cx_, cy_ = float(np.median(px[ok])), float(np.median(py[ok]))
        d = np.hypot(arr[:, 0] - cx_, arr[:, 1] - cy_)
        k = int(np.argmin(d))
        if d[k] > radio:
            info["sin_absorber"] += 1
            continue
        cambios[str(nom)] = (nombres[k], float(d[k]), len(g))

    if not cambios:
        return info

    nuevo = loc.map(lambda s: cambios.get(s, (s,))[0])
    df["__loc__"] = nuevo
    df["__bloque__"] = [_bloque_de(l, conf) for l in nuevo]

    info["nombres"] = len(cambios)
    info["registros"] = int(sum(v[2] for v in cambios.values()))
    info["detalle"] = [
        {"origen": k, "destino": v[0], "km": round(v[1] / 1000.0, 1),
         "registros": v[2]}
        for k, v in sorted(cambios.items(), key=lambda kv: -kv[1][2])[:200]]
    return info


def _si_no(valor, por_defecto):
    """Lee una casilla del formulario. Si no vino, manda el valor por defecto."""
    if valor is None or str(valor).strip() == "":
        return bool(por_defecto)
    return str(valor).strip().lower() not in ("0", "false", "no", "off")


def _num(v):
    """float redondeado y serializable, o None si no es un numero util."""
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return round(f, 6) if np.isfinite(f) else None


def _a_metros_y_grados(x, y):
    """
    Recibe arrays mezclados (unos en grados, otros en UTM) y devuelve
    (utm_x, utm_y, lon, lat) completos.
    """
    x = np.asarray(x, dtype="float64")
    y = np.asarray(y, dtype="float64")
    es_geo = (y > -20) & (y < 0)

    utm_x = np.where(es_geo, np.nan, x)
    utm_y = np.where(es_geo, np.nan, y)
    lon = np.where(es_geo, x, np.nan)
    lat = np.where(es_geo, y, np.nan)

    if es_geo.any():
        if _A_UTM is not None:
            ux, uy = _A_UTM.transform(x[es_geo], y[es_geo])
        else:  # sin pyproj: formulas exactas (antes una aproximacion con ~1.5 km de error)
            ux, uy = _utm17s_desde_grados(x[es_geo], y[es_geo])
        utm_x[es_geo], utm_y[es_geo] = ux, uy

    inv = ~es_geo
    if inv.any():
        if _A_GEO is not None:
            lo, la = _A_GEO.transform(x[inv], y[inv])
        else:
            lo, la = _grados_desde_utm17s(x[inv], y[inv])
        lon[inv], lat[inv] = lo, la

    return utm_x, utm_y, lon, lat


# Centro de cada localidad, tomado de data/calles_osm.json (OpenStreetMap) y de
# la Plaza de Armas para Trujillo. Solo se usa cuando el Excel trae pocos puntos
# de catastro de esa localidad para calcular su zona con datos propios.
CENTROS_LOCALIDAD = {          # localidad -> (lon, lat)
    "TRUJILLO":             (-79.02867, -8.11167),
    "EL PORVENIR":          (-78.993097, -8.073836),
    "LA ESPERANZA":         (-79.040994, -8.082979),
    "FLORENCIA DE MORA":    (-79.02366, -8.082058),
    "VICTOR LARCO HERRERA": (-79.04484, -8.132002),
    "HUANCHACO":            (-79.120477, -8.080032),
    "EL MILAGRO":           (-79.063165, -8.033831),
    "MOCHE":                (-79.008936, -8.171415),
    "SALAVERRY":            (-78.976393, -8.224112),
    "LAREDO":               (-78.959412, -8.086455),
    "CHEPEN":               (-79.427775, -7.228521),
    "PACANGUILLA":          (-79.443577, -7.154641),
    "PAIJAN":               (-79.30328, -7.734257),
    "CHOCOPE":              (-79.222657, -7.791846),
    "PUERTO MALABRIGO":     (-79.437195, -7.702037),
}

ORIGEN_MANUAL = "manual"
ORIGEN_GIS = "gis_sedalib"


# =============================================================================
#  ZONA DE CADA LOCALIDAD (para que la direccion se busque DENTRO de ella)
# =============================================================================
def _areas_localidad(df, conf):
    """
    Zona de cada localidad del Excel: centro + radio, en UTM.

    Con datos propios cuando se puede: la mediana de los puntos de catastro (o
    fijados por el supervisor) de esa localidad, y como radio el percentil 90
    de sus distancias + un margen. Si hay pocos puntos, el centro de OSM de la
    localidad con un radio fijo. Las coordenadas geocodificadas NO cuentan:
    justamente son las que se quieren controlar.

    Devuelve {localidad: {"nombre", "ux", "uy", "lon", "lat", "radio", "fuente"}}.
    """
    areas = {}
    fiables = df["origen"].astype(str).str.match(r"^(catastro|manual)")
    con = df["cx"].notna() & df["cy"].notna() & fiables
    minimo = conf["LOCALIDAD_MIN_PUNTOS"]
    if con.any():
        ux, uy, _, _ = _a_metros_y_grados(df.loc[con, "cx"].to_numpy(dtype="float64"),
                                          df.loc[con, "cy"].to_numpy(dtype="float64"))
        locs = df.loc[con, "__loc__"].astype(str).to_numpy()
        for loc in np.unique(locs):
            sel = (locs == loc) & np.isfinite(ux) & np.isfinite(uy)
            if int(sel.sum()) < minimo:
                continue
            cx_, cy_ = float(np.median(ux[sel])), float(np.median(uy[sel]))
            d = np.hypot(ux[sel] - cx_, uy[sel] - cy_)
            radio = float(np.percentile(d, 90)) + conf["LOCALIDAD_MARGEN_M"]
            radio = max(conf["LOCALIDAD_RADIO_MIN_M"], min(conf["LOCALIDAD_RADIO_MAX_M"], radio))
            _, _, lo, la = _a_metros_y_grados(np.array([cx_]), np.array([cy_]))
            areas[loc] = {"nombre": loc, "ux": cx_, "uy": cy_, "lon": float(lo[0]),
                          "lat": float(la[0]), "radio": radio, "fuente": "catastro"}

    for loc in df["__loc__"].astype(str).unique():
        if loc in areas or loc not in CENTROS_LOCALIDAD:
            continue
        lon, lat = CENTROS_LOCALIDAD[loc]
        ux, uy, _, _ = _a_metros_y_grados(np.array([lon]), np.array([lat]))
        areas[loc] = {"nombre": loc, "ux": float(ux[0]), "uy": float(uy[0]), "lon": lon,
                      "lat": lat, "radio": float(conf["LOCALIDAD_RADIO_DEFECTO_M"]),
                      "fuente": "osm"}
    return areas


def _distancia_area(lon, lat, area):
    """Metros entre (lon, lat) y el centro de la zona."""
    ux, uy, _, _ = _a_metros_y_grados(np.array([lon]), np.array([lat]))
    return math.hypot(float(ux[0]) - area["ux"], float(uy[0]) - area["uy"])


# =============================================================================
#  UBICACIONES FIJADAS A MANO POR EL SUPERVISOR
# =============================================================================
# Cuando el supervisor arrastra un punto en el mapa de Rutas, esa ubicacion se
# guarda por suministro y manda sobre catastro en todos los ruteos siguientes.
_TABLA_MANUAL_OK = False


def _asegurar_tabla_manual():
    """Crea la tabla coordenada_manual la primera vez (si no existe)."""
    global _TABLA_MANUAL_OK
    if _TABLA_MANUAL_OK:
        return True
    try:
        CoordenadaManual.__table__.create(bind=db.engine, checkfirst=True)
        _TABLA_MANUAL_OK = True
    except Exception:
        log.exception("No se pudo crear/verificar la tabla coordenada_manual")
    return _TABLA_MANUAL_OK


_TABLA_GIS_OK = False


def _asegurar_tabla_gis():
    """Crea la tabla coordenada_gis_sedalib la primera vez (si no existe)."""
    global _TABLA_GIS_OK
    if _TABLA_GIS_OK:
        return True
    try:
        CoordenadaGisSedalib.__table__.create(bind=db.engine, checkfirst=True)
        _TABLA_GIS_OK = True
    except Exception:
        log.exception("No se pudo crear/verificar la tabla coordenada_gis_sedalib")
    return _TABLA_GIS_OK


def _puntos_gis_sedalib(suministros, conf, forzar=False, tope=None, segundos=None):
    """
    {suministro: (lon, lat)} segun el GIS de Sedalib (centro del lote).
    Usa la cache de la BD; solo consulta a Sedalib lo que no esta o ya vencio.
    forzar=True ignora la cache (boton del mapa: el supervisor pide ver ahora).
    Devuelve (puntos, info) con contadores y, si lo hubo, el error.
    """
    info = {"activo": True, "pedidos": 0, "desde_cache": 0, "consultados": 0,
            "pendientes": 0, "ubicados": 0, "segundos": 0.0, "error": ""}
    pedidos = [s for s in dict.fromkeys(str(x).strip() for x in suministros) if s]
    info["pedidos"] = len(pedidos)
    if not pedidos:
        return {}, info
    ahora = datetime.now(LIMA_TZ).replace(tzinfo=None)
    vida_si = timedelta(days=conf["GIS_SEDALIB_CACHE_DIAS"])
    vida_no = timedelta(days=conf["GIS_SEDALIB_CACHE_NO_DIAS"])
    utm, resueltos = {}, set()
    hay_tabla = _asegurar_tabla_gis()

    if hay_tabla and not forzar:
        try:
            for lote in _lotes(pedidos, conf["DB_CHUNK"]):
                for c in (CoordenadaGisSedalib.query
                          .filter(CoordenadaGisSedalib.suministro.in_(lote)).all()):
                    edad = ahora - (c.fecha or datetime.min)
                    if c.encontrado and c.este is not None and edad <= vida_si:
                        utm[c.suministro] = (float(c.este), float(c.norte))
                        resueltos.add(c.suministro)
                    elif not c.encontrado and edad <= vida_no:
                        resueltos.add(c.suministro)
        except SQLAlchemyError:
            db.session.rollback()
            log.exception("No se pudo leer la cache del GIS de Sedalib")
    info["desde_cache"] = len(resueltos)

    faltan = [s for s in pedidos if s not in resueltos]
    if faltan:
        t0 = time.time()
        respuestas, error = _gis.consultar(
            faltan, hilos=conf["GIS_SEDALIB_HILOS"],
            tope=conf["GIS_SEDALIB_MAX_POR_PROCESO"] if tope is None else tope,
            presupuesto_s=conf["GIS_SEDALIB_MAX_SEG"] if segundos is None else segundos)
        info["segundos"] = round(time.time() - t0, 1)
        info["consultados"], info["error"] = len(respuestas), error
        info["pendientes"] = len(faltan) - len(respuestas)
        for s, p in respuestas.items():
            if p:
                utm[s] = p
        if hay_tabla and respuestas:
            try:
                for s, p in respuestas.items():
                    db.session.merge(CoordenadaGisSedalib(
                        suministro=s, este=p[0] if p else None, norte=p[1] if p else None,
                        encontrado=bool(p), fecha=ahora))
                db.session.commit()
            except SQLAlchemyError:
                db.session.rollback()
                log.exception("No se pudo guardar la cache del GIS de Sedalib")

    puntos = {}
    if utm:
        claves = list(utm)
        _, _, lon, lat = _a_metros_y_grados(np.array([utm[k][0] for k in claves]),
                                            np.array([utm[k][1] for k in claves]))
        for k, lo, la in zip(claves, lon, lat):
            if np.isfinite(lo) and np.isfinite(la):
                puntos[k] = (float(lo), float(la))
    info["ubicados"] = len(puntos)
    return puntos, info


def _coordenadas_manuales(suministros, conf):
    """{suministro: (lon, lat)} de los que el supervisor ya ubico a mano."""
    if not suministros or not _asegurar_tabla_manual():
        return {}
    salida = {}
    try:
        for lote in _lotes(suministros, conf["DB_CHUNK"]):
            for r in db.session.query(CoordenadaManual.suministro, CoordenadaManual.lon,
                                      CoordenadaManual.lat) \
                    .filter(CoordenadaManual.suministro.in_(lote)).all():
                lon, lat = _num(r[1]), _num(r[2])
                if lon is not None and lat is not None:
                    salida[str(r[0]).strip()] = (lon, lat)
    except SQLAlchemyError:
        db.session.rollback()
        log.exception("No se pudieron leer las coordenadas manuales (se sigue sin ellas)")
        return {}
    return salida


# =============================================================================
#  CARGA (un tecnico, un dia)
# =============================================================================
class _Carga:
    __slots__ = ("items", "reloj", "pos", "cx", "cy", "bloque", "alertas")

    def __init__(self, bloque, cx=0.0, cy=0.0):
        self.items = []
        self.reloj = None          # minuto en que queda libre
        self.pos = None            # ultimo predio visitado
        self.cx, self.cy = cx, cy  # semilla geografica
        self.bloque = bloque
        self.alertas = []

    @property
    def n(self):
        return len(self.items)


def _cabe_lista(items, p, cfg):
    """
    Muro geografico. Se compara contra TODOS los predios ya asignados, no
    contra el centroide, para que el diametro de la carga quede acotado de
    verdad. Entre distritos distintos (solo posible dentro de la conurbacion)
    el radio es mas estrecho.
    """
    for q in items:
        radio = (cfg["RADIO_MISMA_LOCALIDAD_M"] if q["__loc__"] == p["__loc__"]
                 else cfg["RADIO_CONURBACION_M"])
        if _dist(p, q) > radio:
            return False
    return True


def _cabe_geograficamente(carga, p, cfg):
    return _cabe_lista(carga.items, p, cfg)


def _simular(carga, p, franja, cfg):
    """Devuelve (llegada, fin) si el predio cabe en el reloj; None si no."""
    ini_f, fin_f = franja[0], franja[1]
    if carga.reloj is None:
        salida = max(ini_f, cfg["JORNADA_INICIO"])
        traslado = 0.0
    else:
        salida = max(carga.reloj, ini_f)
        traslado = _min_traslado(_dist(carga.pos, p), cfg)
    llegada = salida + traslado
    fin = llegada + cfg["MIN_INSPECCION"]
    if fin > fin_f + cfg["TOLERANCIA_FRANJA_MIN"]:
        return None
    if fin > cfg["JORNADA_FIN"]:
        return None
    return llegada, fin


def _tope_franja(franja, cfg):
    """Tope duro de registros por franja: 2 por hora -> 4 en una de 07:00-09:00.
    Es un techo; el reloj real puede bajarlo a 3 o 2 si los predios estan lejos."""
    horas = (franja[1] - franja[0]) / 60.0
    return max(1, int(math.floor(horas * cfg["TOPE_POR_FRANJA_HORA"] + 1e-9)))


def _conteo_franja(carga, franja):
    return sum(1 for it in carga.items if it["__franja__"] == franja)


def _capacidad_nominal(franja, cfg):
    dur = franja[1] - franja[0]
    ciclo = cfg["MIN_INSPECCION"] + cfg["TRASLADO_NOMINAL"]
    return max(1, min(int(dur // ciclo), _tope_franja(franja, cfg)))


# =============================================================================
#  NUCLEO: genera las cargas de un (fecha, bloque)
# =============================================================================
def _cargas_ideales(puntos, cfg, tope_diario):
    """Cuantos tecnicos pediria este bloque si no hubiera limite de personal."""
    franjas = {(p["__f_ini__"], p["__f_fin__"]) for p in puntos}
    necesarias = math.ceil(len(puntos) / float(tope_diario))
    for f in franjas:
        n_f = sum(1 for p in puntos if (p["__f_ini__"], p["__f_fin__"]) == f)
        necesarias = max(necesarias, math.ceil(n_f / float(_capacidad_nominal(f, cfg))))
    return max(1, int(necesarias))


def _repartir_tecnicos(demanda, disponibles):
    """
    Reparte el personal del dia entre los bloques (localidades).
      * si alcanza para todos, cada bloque recibe lo que pidio;
      * si no alcanza, primero 1 tecnico a cada bloque empezando por los de
        mayor demanda, y los que sobren se van uno a uno al bloque peor
        servido (mayor demanda por tecnico);
      * si hay mas bloques que tecnicos, los bloques mas chicos se quedan en 0
        y todo su trabajo sale como no programado.
    """
    asign = {b: 0 for b in demanda}
    if disponibles <= 0 or not demanda:
        return asign
    if sum(demanda.values()) <= disponibles:
        return dict(demanda)

    orden = sorted(demanda, key=lambda b: (-demanda[b], str(b)))
    libres = disponibles
    for b in orden:
        if libres == 0:
            break
        asign[b] = 1
        libres -= 1
    while libres > 0:
        cand = [b for b in orden if 0 < asign[b] < demanda[b]]
        if not cand:
            break
        peor = max(cand, key=lambda b: (demanda[b] / float(asign[b]), demanda[b]))
        asign[peor] += 1
        libres -= 1
    return asign


def _repartir_por_volumen(volumen, disponibles):
    """
    Reparte los tecnicos del dia entre las localidades en proporcion a CUANTOS
    REGISTROS tiene cada una (no a cuantas cargas pediria). Es el reparto que
    corresponde cuando el usuario dice "tengo N tecnicos, divideme el trabajo
    entre ellos".
    Cada localidad con trabajo recibe al menos 1: si hay mas localidades que
    tecnicos se generan mas cargas que personal y se avisa, antes que dejar
    una localidad sin atender.
    """
    asign = {b: 0 for b in volumen}
    if not volumen:
        return asign
    orden = sorted(volumen, key=lambda b: (-volumen[b], str(b)))

    libres = max(0, int(disponibles))
    for b in orden:
        if libres == 0:
            break
        asign[b] = 1
        libres -= 1
    while libres > 0:
        cand = [b for b in orden if asign[b] > 0]
        if not cand:
            break
        peor = max(cand, key=lambda b: (volumen[b] / float(asign[b]), volumen[b]))
        asign[peor] += 1
        libres -= 1
    for b in orden:            # nadie se queda sin atender
        if asign[b] == 0:
            asign[b] = 1
    return asign


def _generar_cargas_bloque(puntos, cfg, tope_diario, max_cargas=None):
    """
    Devuelve (cargas, sobrantes).
    max_cargas = techo duro de tecnicos para este bloque. Lo que no entra sale
    en 'sobrantes' con su motivo, nunca se fuerza dentro de una carga.
    """
    franjas = sorted({(p["__f_ini__"], p["__f_fin__"]) for p in puntos})
    # techo = personal disponible. Si es None no hay limite y el bloque puede
    # abrir las cargas que la geometria pida; 'necesarias' es solo la semilla.
    techo = None if max_cargas is None else max(0, int(max_cargas))
    necesarias = _cargas_ideales(puntos, cfg, tope_diario)
    if techo is not None:
        necesarias = min(necesarias, techo)
    if (techo is not None and techo <= 0) or necesarias <= 0:
        for p in puntos:
            p["__motivo__"] = "sin tecnico disponible para esta localidad ese dia"
        return [], list(puntos)

    # --- Semillas geograficas ---------------------------------------------
    coords = np.array([[p["math_x"], p["math_y"]] for p in puntos], dtype="float64")
    cargas = []
    if necesarias > 1 and len(coords) > necesarias:
        n_init = 10 if necesarias <= 25 else 2
        km = KMeans(n_clusters=necesarias, n_init=n_init, random_state=42).fit(coords)
        for c in km.cluster_centers_:
            cargas.append(_Carga(puntos[0]["__bloque__"], float(c[0]), float(c[1])))
    else:
        for i in range(necesarias):
            base = coords[min(i, len(coords) - 1)]
            cargas.append(_Carga(puntos[0]["__bloque__"], float(base[0]), float(base[1])))

    # --- Asignacion franja por franja, en orden cronologico ----------------
    sobrantes = []
    for f in franjas:
        pendientes = [p for p in puntos if (p["__f_ini__"], p["__f_fin__"]) == f]
        sobrantes.extend(_asignar_franja(cargas, pendientes, f, cfg,
                                         tope_diario, techo))

    # --- Consolidacion y segundo intento con los sobrantes -----------------
    _consolidar(cargas, cfg, tope_diario)
    sobrantes = _reintentar_sobrantes(cargas, sobrantes, cfg, tope_diario)

    return [c for c in cargas if c.items], sobrantes


def _reintentar_sobrantes(cargas, sobrantes, cfg, tope_diario):
    """
    Tras consolidar quedan huecos: se vuelve a intentar colocar cada sobrante
    en cualquier posicion valida de cualquier carga. Lo que siga sin entrar se
    devuelve con el motivo real.
    """
    if not sobrantes:
        return []
    quedan = []
    for it in sorted(sobrantes, key=lambda p: p["__f_ini__"]):
        f = (it["__f_ini__"], it["__f_fin__"])
        candidato = dict(it)
        candidato["__franja__"] = f
        mejor = None
        for c in cargas:
            if not c.items or c.n >= tope_diario:
                continue
            if _conteo_franja(c, f) >= _tope_franja(f, cfg):
                continue
            if not _cabe_lista(c.items, candidato, cfg):
                continue
            base = _medir(c.items, cfg)[2]
            cand = _mejor_insercion(c.items, candidato, cfg, base)
            if cand is None:
                continue
            if mejor is None or cand[0] < mejor[0]:
                mejor = (cand[0], c, cand[1])
        if mejor is not None:
            mejor[1].items = mejor[2]
        else:
            quedan.append(it)
    return quedan


def _rango_insercion(items, it):
    """Posiciones donde el predio puede entrar sin romper el orden de franjas:
    dentro de su propio bloque horario, en cualquier punto."""
    f0 = it["__franja__"][0]
    ini = 0
    while ini < len(items) and items[ini]["__franja__"][0] < f0:
        ini += 1
    fin = ini
    while fin < len(items) and items[fin]["__franja__"][0] <= f0:
        fin += 1
    return ini, fin


def _mejor_insercion(items, it, cfg, base_km):
    """Prueba todas las posiciones validas y devuelve (extra_km, lista, km) de
    la mejor, o None si el predio no cabe en ninguna."""
    ini, fin = _rango_insercion(items, it)
    mejor = None
    for pos in range(ini, fin + 1):
        nueva = items[:pos] + [it] + items[pos:]
        ok, _, km = _medir(nueva, cfg)
        if not ok:
            continue
        extra = km - base_km
        if mejor is None or extra < mejor[0]:
            mejor = (extra, nueva, km)
    return mejor


def _consolidar(cargas, cfg, tope_diario):
    """
    Las restricciones de franja dejan colas: una carga de 1 o 2 registros que
    en realidad cabia en otra. Aqui se intenta disolver cada carga flaca
    repartiendo TODOS sus predios en las demas (o todos entran, o no se toca).
    Reduce el numero de tecnicos sin romper ninguna restriccion.
    """
    umbral = cfg["UMBRAL_CONSOLIDACION"]
    max_rec = cfg["MAX_RECEPTORAS_EVALUADAS"]
    hubo_cambio = True
    vueltas = 0
    while hubo_cambio and vueltas < cfg["MAX_VUELTAS_CONSOLIDACION"]:
        hubo_cambio = False
        vueltas += 1
        vivas = sorted([c for c in cargas if c.items], key=lambda c: c.n)
        for donante in vivas:
            if donante.n == 0 or donante.n > umbral:
                continue
            # solo se evaluan las cargas geograficamente vecinas: sin esto el
            # coste crece con el cuadrado del numero de cargas
            centro = _ref_pos(donante)
            receptoras = sorted(
                (c for c in cargas if c is not donante and c.items),
                key=lambda c: _dist(centro, _ref_pos(c)))[:max_rec]
            receptoras = [c for c in receptoras
                          if _dist(centro, _ref_pos(c)) <= cfg["RADIO_MISMA_LOCALIDAD_M"]]
            if not receptoras:
                continue
            plan = {id(r): list(r.items) for r in receptoras}
            ref = {id(r): r for r in receptoras}
            base_km = {id(r): _medir(r.items, cfg)[2] for r in receptoras}
            exito = True

            for it in donante.items:
                mejor = None
                for r in receptoras:
                    lista = plan[id(r)]
                    if len(lista) >= tope_diario:
                        continue
                    f = it["__franja__"]
                    if sum(1 for q in lista if q["__franja__"] == f) >= _tope_franja(f, cfg):
                        continue
                    if not _cabe_lista(lista, it, cfg):
                        continue
                    cand = _mejor_insercion(lista, it, cfg, base_km[id(r)])
                    if cand is None or cand[0] > cfg["MAX_KM_INSERCION"]:
                        continue
                    extra, nueva, km = cand
                    if mejor is None or extra < mejor[0]:
                        mejor = (extra, r, nueva, km)
                if mejor is None:
                    exito = False
                    break
                _, r, nueva, km = mejor
                plan[id(r)] = nueva
                base_km[id(r)] = km

            if exito:
                for k, lista in plan.items():
                    ref[k].items = lista
                donante.items = []
                donante.reloj, donante.pos = None, None
                hubo_cambio = True
                break


def _ref_pos(c):
    return c.pos if c.pos is not None else {"math_x": c.cx, "math_y": c.cy}


def _puede_recibir(c, franja, cfg, tope_diario):
    return (c.n < tope_diario and
            _conteo_franja(c, franja) < _tope_franja(franja, cfg))


def _asignar_franja(cargas, pendientes, franja, cfg, tope_diario, max_cargas=None):
    """
    Reparto por rondas dentro de una franja:
      * en cada ronda la carga con menos predios EN ESTA FRANJA elige primero
        (equidad) y se queda con el predio factible mas cercano a su posicion
        actual (compacidad);
      * la busqueda usa un KD-tree sobre los predios pendientes, asi que el
        costo no explota con miles de registros;
      * factible = cabe en el radio de la carga + termina dentro de la franja
        + termina dentro de la jornada + no supera el tope de la franja;
      * si nadie puede tomar un predio se abre una carga nueva, PERO solo
        mientras no se llegue a max_cargas (el personal disponible). Pasado
        ese techo el predio se devuelve como sobrante con su motivo: nunca se
        mete a la fuerza en una carga que no puede ejecutarlo.
    Devuelve la lista de sobrantes.
    """
    pendientes = list(pendientes)
    sobrantes = []
    if not pendientes:
        return sobrantes
    vecinos = min(len(pendientes), cfg["VECINOS_CANDIDATOS"])

    while pendientes:
        arr = np.asarray([[p["math_x"], p["math_y"]] for p in pendientes], dtype="float64")
        tree = cKDTree(arr) if (cKDTree is not None and len(arr) > 16) else None
        tomados = set()
        progreso = False

        orden = sorted(cargas, key=lambda c: (_conteo_franja(c, franja),
                                              c.reloj if c.reloj is not None else 0,
                                              c.n))
        for c in orden:
            if len(tomados) >= len(pendientes):
                break
            if not _puede_recibir(c, franja, cfg, tope_diario):
                continue
            ref = _ref_pos(c)
            if tree is not None:
                k = min(len(pendientes), max(vecinos, len(tomados) + vecinos))
                _, idx = tree.query([ref["math_x"], ref["math_y"]], k=k)
                cands = [int(i) for i in np.atleast_1d(idx) if int(i) not in tomados]
            else:
                cands = sorted((i for i in range(len(pendientes)) if i not in tomados),
                               key=lambda i: _dist(ref, pendientes[i]))
            for i in cands:
                p = pendientes[i]
                if not _cabe_geograficamente(c, p, cfg):
                    continue
                sim = _simular(c, p, franja, cfg)
                if sim is None:
                    continue
                _colocar(c, p, sim, franja)
                tomados.add(i)
                progreso = True
                break

        if tomados:
            pendientes = [p for i, p in enumerate(pendientes) if i not in tomados]
            continue

        # Nadie avanzo con los vecinos cercanos: barrido completo para el primero
        p = pendientes[0]
        mejor = None
        for c in cargas:
            if not _puede_recibir(c, franja, cfg, tope_diario):
                continue
            if not _cabe_geograficamente(c, p, cfg):
                continue
            sim = _simular(c, p, franja, cfg)
            if sim is None:
                continue
            d = _dist(_ref_pos(c), p)
            if sim[1] > cfg["JORNADA_PREFERIDA_FIN"]:
                d += 500.0          # preferencia blanda: cerrar antes de las 14:00
            if mejor is None or d < mejor[0]:
                mejor = (d, c, sim)
        if mejor is not None:
            _colocar(mejor[1], p, mejor[2], franja)
        elif max_cargas is None or len(cargas) < max_cargas:
            nueva = _Carga(p["__bloque__"], p["math_x"], p["math_y"])
            sim = _simular(nueva, p, franja, cfg)
            if sim is None:      # la franja es mas corta que una inspeccion
                arranque = max(franja[0], cfg["JORNADA_INICIO"])
                sim = (arranque, arranque + cfg["MIN_INSPECCION"])
                nueva.alertas.append("La franja %s no alcanza para una inspeccion completa"
                                     % p["__f_txt__"])
            _colocar(nueva, p, sim, franja)
            cargas.append(nueva)
        else:
            p["__motivo__"] = ("no alcanza el personal del dia para su franja %s"
                               % p.get("__f_txt__", ""))
            sobrantes.append(p)
        pendientes.pop(0)

    return sobrantes


def _colocar(carga, p, sim, franja):
    llegada, fin = sim
    item = dict(p)
    item["__llegada__"] = llegada
    item["__fin__"] = fin
    item["__franja__"] = franja
    carga.items.append(item)
    carga.reloj = fin
    carga.pos = p


# =============================================================================
#  SECUENCIACION FINAL (2-opt por franja) Y MEDICION
# =============================================================================
def _dos_opt(seq, ancla, max_pasadas=30):
    """
    2-opt sobre un camino abierto, evaluando solo el delta de las dos aristas
    que cambian (no el costo completo). Pasa de O(n^3) a O(n^2) por pasada, que
    es lo que permite usarlo en cargas masivas de 40 o 60 predios.
    'ancla' es la posicion desde la que se llega al primer predio (None si el
    tecnico arranca libremente en el primero).
    """
    n = len(seq)
    if n < 3:
        return list(seq)
    ruta = list(seq)
    for _ in range(max_pasadas):
        mejoro = False
        for i in range(n - 1):
            a = ancla if i == 0 else ruta[i - 1]
            for j in range(i + 1, n):
                b = ruta[j + 1] if j + 1 < n else None
                delta = 0.0
                if a is not None:
                    delta += _dist(a, ruta[j]) - _dist(a, ruta[i])
                if b is not None:
                    delta += _dist(ruta[i], b) - _dist(ruta[j], b)
                if delta < -1e-6:
                    ruta[i:j + 1] = ruta[i:j + 1][::-1]
                    mejoro = True
        if not mejoro:
            break
    return ruta


def _resecuenciar(carga, cfg):
    """Reordena dentro de cada franja y recalcula el reloj. Si el reordenado
    rompe alguna ventana, se conserva el orden original."""
    original = list(carga.items)

    bloques, actual, f_act = [], [], None
    for it in original:
        if it["__franja__"] != f_act:
            if actual:
                bloques.append((f_act, actual))
            f_act, actual = it["__franja__"], []
        actual.append(it)
    if actual:
        bloques.append((f_act, actual))

    propuesta, ancla = [], None
    for f, grupo in bloques:
        g = _dos_opt(grupo, ancla)
        propuesta.extend(g)
        ancla = g[-1]

    for candidata in (propuesta, original):
        ok, medidos, km = _medir(candidata, cfg)
        if ok:
            carga.items = medidos
            return km
    ok, medidos, km = _medir(original, cfg)
    carga.items = medidos
    carga.alertas.append("La secuencia no cabe completa en sus franjas")
    return km


def _medir(items, cfg):
    reloj, pos, km, ok = None, None, 0.0, True
    salida = []
    for it in items:
        f_ini, f_fin = it["__franja__"][0], it["__franja__"][1]
        if reloj is None:
            arranque, traslado, d = max(f_ini, cfg["JORNADA_INICIO"]), 0.0, 0.0
        else:
            d = _dist(pos, it)
            arranque = max(reloj, f_ini)
            traslado = _min_traslado(d, cfg)
        llegada = arranque + traslado
        fin = llegada + cfg["MIN_INSPECCION"]
        if fin > f_fin + cfg["TOLERANCIA_FRANJA_MIN"] or fin > cfg["JORNADA_FIN"]:
            ok = False
        nuevo = dict(it)
        nuevo["__llegada__"], nuevo["__fin__"] = llegada, fin
        nuevo["__km_prev__"] = (d / 1000.0) * cfg["FACTOR_RUTA"]
        km += nuevo["__km_prev__"]
        salida.append(nuevo)
        reloj, pos = fin, it
    return ok, salida, km


# =============================================================================
#  SALIDA JSON
# =============================================================================
def _construir_objeto_carga(carga, fecha_txt, fecha_iso, km, cols, cfg):
    col_sum, col_dis, col_urb, col_via, col_num, col_hor = cols
    registros, localidades, franjas_map = [], [], {}

    for i, it in enumerate(carga.items, start=1):
        loc = it["__loc__"]
        if loc not in localidades:
            localidades.append(loc)
        ftxt = it["__f_txt__"]
        # Se guarda el minuto de inicio junto al conteo: la cinta se ordena por
        # hora real, no alfabeticamente (si no, "02:00 PM" saldria antes que
        # "07:00 AM", que es justo lo que pasaba).
        if ftxt not in franjas_map:
            franjas_map[ftxt] = {"franja": ftxt, "cantidad": 0,
                                 "inicio_min": it["__franja__"][0],
                                 "fin_min": it["__franja__"][1]}
        franjas_map[ftxt]["cantidad"] += 1

        via = str(it.get(col_via, "") or "").strip() if col_via else ""
        num = str(it.get(col_num, "") or "").strip() if col_num else ""
        urb = str(it.get(col_urb, "") or "").strip() if col_urb else ""
        dis = str(it.get(col_dis, "") or "").strip() if col_dis else ""
        via = "" if via.lower() == "nan" else via
        num = "" if num.lower() in ("nan", "s/n") else num
        urb = "" if urb.lower() == "nan" else urb
        dis = "" if dis.lower() == "nan" else dis

        registros.append({
            "orden": i,
            "suministro": str(it.get(col_sum, "")),
            "distrito": dis,
            "urbanizacion": urb,
            "via": _via_mostrada(it, via),
            "numero": _numero_mostrado(it, num, _via_mostrada(it, via)),
            "localidad": loc,
            "lat": round(float(it["lat"]), 7),
            "lon": round(float(it["lon"]), 7),
            "coord_x": float(it["coord_x"]),      # compatibilidad
            "coord_y": float(it["coord_y"]),      # compatibilidad
            "origen_coord": it["__origen__"],
            "franja_horaria": ftxt,
            "hora_estimada": _hhmm(it["__llegada__"]),
            "minuto_estimado": int(round(it["__llegada__"])),
            "km_desde_anterior": round(float(it.get("__km_prev__", 0.0)), 2),
            **_campos_direccion(it),
        })

    ini = carga.items[0]["__llegada__"]
    fin = carga.items[-1]["__fin__"]
    alertas = list(carga.alertas)
    alertas.extend(_alertas_direccion(registros))
    # Solo se avisa si el retraso es "nuestro": si la ultima franja del Excel ya
    # empezaba despues de la hora preferida, cerrar tarde es inevitable.
    ultima_franja_ini = carga.items[-1]["__franja__"][0]
    if fin > cfg["JORNADA_PREFERIDA_FIN"] and ultima_franja_ini < cfg["JORNADA_PREFERIDA_FIN"]:
        alertas.append("Se extiende hasta %s (pasa la hora preferida de cierre, %s)" %
                       (_hhmm(fin), _hhmm(cfg["JORNADA_PREFERIDA_FIN"])))
    if len(localidades) > 1:
        alertas.append("Conurbacion: %s" % " + ".join(localidades))

    return {
        "id": 0,
        "fecha": fecha_txt,
        "fecha_iso": fecha_iso,
        "localidad": carga.bloque,
        "zona": " + ".join(localidades[:2]) + ("..." if len(localidades) > 2 else ""),
        "hora": "%s - %s" % (_hhmm(ini), _hhmm(fin)),
        "hora_inicio": _hhmm(ini),
        "hora_fin": _hhmm(fin),
        "minuto_inicio": int(round(ini)),
        "duracion_min": int(round(fin - ini)),
        "km_total": round(float(km), 2),
        "cantidad": len(registros),
        "franjas": sorted(franjas_map.values(),
                          key=lambda f: (f["inicio_min"], f["franja"])),
        "alertas": alertas,
        "registros": registros,
    }


# =============================================================================
#  GEOCODIFICACION
# =============================================================================
# Cache de direcciones VIVA ENTRE PETICIONES. El mismo Excel se reprocesa
# muchas veces mientras el supervisor ajusta; sin esto se vuelve a pagar el
# tiempo de geocodificacion cada vez.
_CACHE_GEO = {}
_CACHE_GEO_MAX = 20000


def _geocodificar(direcciones, cfg, areas=None):
    """
    Resuelve direcciones a coordenadas. Devuelve
        {direccion: {"coord": (lon, lat) | None, "motivo": str, "fuente": str}}
    para que el sistema pueda decirle al usuario POR QUE fallo cada una y no
    solo que fallo.

    areas: {direccion: zona de su localidad} (ver _areas_localidad). Si la
    direccion trae zona, la busqueda se hace DENTRO de ella: de todos los
    candidatos del geocodificador se toma el mejor que cae en la localidad, y
    si ninguno cae ahi la direccion se descarta (no se manda el predio a una
    calle con el mismo nombre en otro distrito).

    Estrategia:
      1. cache en memoria (gratis, instantaneo)
      2. ArcGIS en paralelo, descartando coincidencias de score bajo
      3. Nominatim (OpenStreetMap) en serie, solo para las que ArcGIS no pudo.
         Va secuencial y con pausa porque su politica de uso lo exige.
    """
    areas = areas or {}
    salida = {}
    restantes = []

    def clave(d):
        a = areas.get(d)
        return d if not a else "%s|%.3f,%.3f,%d" % (d, a["lon"], a["lat"], int(a["radio"]))

    for d in direcciones:
        c = _CACHE_GEO.get(clave(d))
        if c is not None:
            salida[d] = {"coord": c["coord"], "fuente": "cache", "motivo": c["motivo"]}
        else:
            restantes.append(d)

    tope = cfg["MAX_GEOCODE_POR_PETICION"]
    if len(restantes) > tope:
        for d in restantes[tope:]:
            salida[d] = {"coord": None, "fuente": "",
                         "motivo": "no se intento: se alcanzo el tope de %d "
                                   "direcciones por proceso" % tope}
        restantes = restantes[:tope]

    if not restantes:
        return salida

    def elegir(candidatos, area, score_min):
        """candidatos: [(lon, lat, score)] -> ((lon, lat) | None, motivo)."""
        validos = [c for c in candidatos if c[2] >= score_min]
        if not validos:
            if candidatos:
                return None, ("coincidencia dudosa (precision %.0f de 100)"
                              % max(c[2] for c in candidatos))
            return None, "la direccion no se encontro"
        if not area:
            mejor = max(validos, key=lambda c: c[2])
            return (mejor[0], mejor[1]), ""
        dentro = []
        for lon, lat, score in validos:
            dist = _distancia_area(lon, lat, area)
            if dist <= area["radio"]:
                dentro.append((score, -dist, lon, lat))
        if dentro:
            _, _, lon, lat = max(dentro)
            return (lon, lat), ""
        cerca = min(_distancia_area(c[0], c[1], area) for c in validos)
        return None, ("la direccion solo se encontro fuera de %s (a %.1f km de su zona)"
                      % (area["nombre"], cerca / 1000.0))

    # ---------------------------------------------------------- 1) ArcGIS
    try:
        from geopy.geocoders import ArcGIS
    except Exception:
        log.warning("geopy no esta instalado: no se puede geocodificar por direccion")
        for d in restantes:
            salida[d] = {"coord": None, "fuente": "",
                         "motivo": "geopy no esta instalado en el servidor"}
        return salida

    arc = ArcGIS(timeout=cfg["GEOCODE_TIMEOUT"])

    def con_arcgis(d):
        area = areas.get(d)
        try:
            locs = arc.geocode(d, exactly_one=False) if area else arc.geocode(d)
            if not locs:
                return d, None, "la direccion no se encontro"
            if not isinstance(locs, list):
                locs = [locs]
            candidatos = []
            for loc in locs[:cfg["GEOCODE_CANDIDATOS"]]:
                try:
                    score = float((loc.raw or {}).get("score", 100))
                except Exception:
                    score = 100.0
                candidatos.append((float(loc.longitude), float(loc.latitude), score))
            coord, motivo = elegir(candidatos, area, cfg["GEOCODE_SCORE_MINIMO"])
            return d, coord, motivo
        except Exception as e:
            return d, None, "error consultando el geocodificador (%s)" % type(e).__name__

    fallidas = []
    with ThreadPoolExecutor(max_workers=cfg["GEOCODE_WORKERS"]) as ex:
        for d, coord, motivo in ex.map(con_arcgis, restantes):
            if coord:
                salida[d] = {"coord": coord, "fuente": "arcgis", "motivo": ""}
            else:
                fallidas.append((d, motivo))

    # ------------------------------------------- 2) Nominatim para las sobras
    if fallidas and cfg.get("GEOCODE_USAR_NOMINATIM"):
        try:
            from geopy.geocoders import Nominatim
            nom = Nominatim(user_agent=cfg["NOMINATIM_USER_AGENT"],
                            timeout=cfg["GEOCODE_TIMEOUT"])
            limite = cfg["MAX_NOMINATIM_POR_PETICION"]
            for i, (d, motivo) in enumerate(fallidas):
                if i >= limite:
                    salida[d] = {"coord": None, "fuente": "",
                                 "motivo": motivo + " (segundo intento omitido "
                                                    "por tope de tiempo)"}
                    continue
                area = areas.get(d)
                try:
                    if area:
                        # caja alrededor de la localidad: OSM solo busca ahi dentro
                        dlat = area["radio"] / 111000.0
                        dlon = area["radio"] / (111000.0 * max(0.2, math.cos(math.radians(area["lat"]))))
                        locs = nom.geocode(d, exactly_one=False, limit=cfg["GEOCODE_CANDIDATOS"],
                                           country_codes="pe", bounded=True,
                                           viewbox=[(area["lat"] - dlat, area["lon"] - dlon),
                                                    (area["lat"] + dlat, area["lon"] + dlon)])
                        candidatos = [(float(l.longitude), float(l.latitude), 100.0)
                                      for l in (locs or [])]
                        coord, motivo_nom = elegir(candidatos, area, 0)
                    else:
                        loc = nom.geocode(d, country_codes="pe")
                        coord = (float(loc.longitude), float(loc.latitude)) if loc else None
                        motivo_nom = ""
                    if coord:
                        salida[d] = {"coord": coord, "fuente": "nominatim", "motivo": ""}
                    else:
                        # se conserva el motivo mas util: "no se encontro" no
                        # debe tapar un "solo se encontro fuera de MOCHE"
                        generico = (not motivo_nom or motivo_nom == "la direccion no se encontro")
                        salida[d] = {"coord": None, "fuente": "",
                                     "motivo": motivo if generico else motivo_nom}
                except Exception:
                    salida[d] = {"coord": None, "fuente": "",
                                 "motivo": motivo + " (error en el segundo intento)"}
                time.sleep(cfg["NOMINATIM_PAUSA_S"])
        except Exception:
            for d, motivo in fallidas:
                salida.setdefault(d, {"coord": None, "fuente": "", "motivo": motivo})
    else:
        for d, motivo in fallidas:
            salida[d] = {"coord": None, "fuente": "", "motivo": motivo}

    # --------------------------------------------------- guardar en el cache
    # Solo resultados firmes. Lo que no se intento (tope), lo que fallo por la
    # red o se corto por tiempo NO se guarda: si no, en la siguiente corrida
    # saldria como "no se encontro" y nunca se volveria a consultar.
    no_cachear = ("no se intento", "error consultando", "omitido por tope",
                  "error en el segundo intento")
    if len(_CACHE_GEO) > _CACHE_GEO_MAX:
        _CACHE_GEO.clear()
    for d, r in salida.items():
        if r["fuente"] == "cache" or any(m in (r["motivo"] or "") for m in no_cachear):
            continue
        _CACHE_GEO[clave(d)] = {"coord": r["coord"], "motivo": r["motivo"]}

    return salida


# =============================================================================
#  MOTOR MASIVO  (persuasivas, comunicaciones, gestion de medicion, lecturas)
# -----------------------------------------------------------------------------
#  Diferencias con inspecciones:
#    · No hay franjas horarias: la ruta es continua de 07:00 en adelante.
#    · El LIMITE de registros por carga es un tope duro puesto por el usuario.
#    · Se busca jornada de 6 a 8 horas. Si el limite deja la carga en 4 h, se
#      genera igual y se marca "jornada incompleta" (el limite manda).
#    · Las cargas se arman por encadenamiento de vecinos desde la periferia
#      hacia adentro, para que salgan compactas y consecutivas.
#    · El muro de localidades es identico: SALAVERRY nunca con CHEPEN, etc.
# =============================================================================
PERFILES_MASIVOS = {
    "ACCIONES PERSUASIVAS":   {"min_registro": 15, "etiqueta": "Accion persuasiva"},
    "COMUNICACIONES":         {"min_registro": 5,  "etiqueta": "Comunicacion"},
    "GESTION DE LA MEDICION": {"min_registro": 20, "etiqueta": "Gestion de medicion"},
    "LECTURAS":               {"min_registro": 3,  "etiqueta": "Lectura"},
}
PERFIL_MASIVO_DEFECTO = {"min_registro": 10, "etiqueta": "Actividad de campo"}


def _perfil_masivo(actividad):
    return dict(PERFILES_MASIVOS.get(actividad, PERFIL_MASIVO_DEFECTO))


def _duracion_masiva(items, perfil, cfg):
    """(duracion_min, km) de recorrer los items en ese orden."""
    if not items:
        return 0.0, 0.0
    total = float(perfil["min_registro"])
    km = 0.0
    for a, b in zip(items, items[1:]):
        d = _dist(a, b)
        total += _min_traslado(d, cfg) + perfil["min_registro"]
        km += (d / 1000.0) * cfg["FACTOR_RUTA"]
    return total, km


def _cargas_masivas(puntos, cap, perfil, cfg, max_cargas=None):
    """
    Arma cargas compactas por encadenamiento de vecinos.
      * arranca en el punto mas alejado del centro del bloque (periferia) para
        que las cargas no queden entrelazadas;
      * va tomando el vecino mas cercano al ultimo asignado mientras quepa en
        el limite, en el radio de la carga y en las 8 horas de jornada;
      * el limite de registros manda: si la carga llega al limite antes de las
        6 h se cierra igual y se marca "jornada incompleta".

    'cap' puede ser un numero (el mismo tope para todas las cargas, que es el
    modo de siempre) o una LISTA con el tamano exacto de cada carga, que es lo
    que se usa al repartir entre N tecnicos para que a nadie le toque una carga
    notoriamente mas chica que la del companero.
    Devuelve (lista_de_listas_de_puntos, sobrantes).
    """
    restantes = list(puntos)
    cargas, sobrantes = [], []
    caps = list(cap) if isinstance(cap, (list, tuple)) else None
    jornada_max = cfg["JORNADA_MASIVA_MAX_H"] * 60.0
    ventana = max(cfg["VECINOS_CANDIDATOS"], 40)

    while restantes:
        if max_cargas is not None and len(cargas) >= max_cargas:
            for p in restantes:
                p["__motivo__"] = "no alcanza el personal del dia para esta localidad"
            sobrantes.extend(restantes)
            break

        arr = np.asarray([[p["math_x"], p["math_y"]] for p in restantes], dtype="float64")
        centro = arr.mean(axis=0)
        # semilla: el mas lejano del centro -> se empieza por el borde y las
        # cargas no quedan entrelazadas
        i0 = int(np.argmax(((arr - centro) ** 2).sum(axis=1)))
        actual = [restantes.pop(i0)]
        arr = np.delete(arr, i0, axis=0)

        if caps is None:
            tope = cap
        elif len(cargas) < len(caps):
            tope = caps[len(cargas)]
        else:
            tope = caps[-1] if caps else 1
        tope = max(1, int(tope))

        # EL LIMITE MANDA: la carga se llena hasta 'cap' exacto mientras haya
        # predios en la localidad. El radio y las 8 h son preferencias: primero
        # se busca un vecino que cumpla las dos, y si ninguno cumple se toma el
        # mas cercano igual y la carga sale con alerta. Nunca se cierra una
        # carga corta teniendo trabajo pendiente al lado.
        while restantes and len(actual) < tope:
            ref = actual[-1]
            d2 = ((arr[:, 0] - ref["math_x"]) ** 2 + (arr[:, 1] - ref["math_y"]) ** 2)
            k = min(ventana, len(restantes))
            cercanos = np.argpartition(d2, k - 1)[:k]
            cercanos = cercanos[np.argsort(d2[cercanos])]

            elegido = None
            for i in cercanos:
                cand = restantes[int(i)]
                if not _cabe_lista(actual, cand, cfg):
                    continue
                if _duracion_masiva(actual + [cand], perfil, cfg)[0] > jornada_max:
                    continue
                elegido = int(i)
                break
            if elegido is None:
                elegido = int(cercanos[0])

            actual.append(restantes.pop(elegido))
            arr = np.delete(arr, elegido, axis=0)

        cargas.append(actual)

    return cargas, sobrantes


def _fusionar_masivas(cargas, cap, perfil, cfg):
    """
    Disuelve las cargas que quedaron por debajo de la jornada minima cuando sus
    predios caben en las vecinas. O entran todos, o la carga no se toca.
    """
    minimo = cfg["JORNADA_MASIVA_MIN_H"] * 60.0
    maximo = cfg["JORNADA_MASIVA_MAX_H"] * 60.0
    cambio = True
    vueltas = 0
    while cambio and vueltas < cfg["MAX_VUELTAS_CONSOLIDACION"]:
        cambio = False
        vueltas += 1
        orden = sorted(range(len(cargas)), key=lambda k: len(cargas[k]))
        for k in orden:
            donante = cargas[k]
            if not donante:
                continue
            if _duracion_masiva(donante, perfil, cfg)[0] >= minimo:
                continue
            plan = {j: list(g) for j, g in enumerate(cargas) if j != k and g}
            if not plan:
                continue
            exito = True
            for p in donante:
                mejor = None
                for j, lista in plan.items():
                    if len(lista) >= cap:
                        continue
                    if not _cabe_lista(lista, p, cfg):
                        continue
                    dur = _duracion_masiva(lista + [p], perfil, cfg)[0]
                    if dur > maximo:
                        continue
                    if mejor is None or dur < mejor[0]:
                        mejor = (dur, j, lista + [p])
                if mejor is None:
                    exito = False
                    break
                plan[mejor[1]] = mejor[2]
            if exito:
                nuevas = [plan[j] for j in sorted(plan)]
                cargas[:] = [g for g in nuevas if g]
                cambio = True
                break


def _construir_carga_masiva(items, fecha_txt, fecha_iso, bloque, perfil, cols, cfg):
    col_sum, col_dis, col_urb, col_via, col_num, _ = cols
    secuencia = _dos_opt(items, None)
    dur, km = _duracion_masiva(secuencia, perfil, cfg)

    reloj = float(cfg["JORNADA_INICIO"])
    registros, localidades = [], []
    prev = None
    for i, it in enumerate(secuencia, start=1):
        d = 0.0
        if prev is not None:
            d = _dist(prev, it)
            reloj += _min_traslado(d, cfg)
        loc = it["__loc__"]
        if loc not in localidades:
            localidades.append(loc)

        via = str(it.get(col_via, "") or "").strip() if col_via else ""
        num = str(it.get(col_num, "") or "").strip() if col_num else ""
        urb = str(it.get(col_urb, "") or "").strip() if col_urb else ""
        dis = str(it.get(col_dis, "") or "").strip() if col_dis else ""
        via = "" if via.lower() == "nan" else via
        num = "" if num.lower() in ("nan", "s/n") else num
        urb = "" if urb.lower() == "nan" else urb
        dis = "" if dis.lower() == "nan" else dis

        registros.append({
            "orden": i,
            "suministro": str(it.get(col_sum, "")),
            "distrito": dis,
            "urbanizacion": urb,
            "via": _via_mostrada(it, via),
            "numero": _numero_mostrado(it, num, _via_mostrada(it, via)),
            "localidad": loc,
            "lat": round(float(it["lat"]), 7),
            "lon": round(float(it["lon"]), 7),
            "coord_x": float(it["coord_x"]),
            "coord_y": float(it["coord_y"]),
            "origen_coord": it["__origen__"],
            "tipo_servicio": it.get("__tipo__", ""),
            "franja_horaria": "",
            "hora_estimada": _hhmm(reloj),
            "minuto_estimado": int(round(reloj)),
            "km_desde_anterior": round((d / 1000.0) * cfg["FACTOR_RUTA"], 2),
            **_campos_direccion(it),
        })
        reloj += perfil["min_registro"]
        prev = it

    ini = float(cfg["JORNADA_INICIO"])
    fin = ini + dur
    alertas = []
    alertas.extend(_alertas_direccion(registros))
    if dur < cfg["JORNADA_MASIVA_MIN_H"] * 60:
        alertas.append("Jornada incompleta: %.1f h (minimo deseado %d h)"
                       % (dur / 60.0, cfg["JORNADA_MASIVA_MIN_H"]))
    if dur > cfg["JORNADA_MASIVA_MAX_H"] * 60:
        alertas.append("Jornada larga: %.1f h para %d registros (el limite manda; "
                       "baja el limite si quieres cerrar en %d h)"
                       % (dur / 60.0, len(registros), cfg["JORNADA_MASIVA_MAX_H"]))
    if fin > cfg["JORNADA_FIN"]:
        alertas.append("Cierra %s, pasa el fin de jornada" % _hhmm(fin))
    if len(localidades) > 1:
        alertas.append("Conurbacion: %s" % " + ".join(localidades))

    return {
        "id": 0,
        "fecha": fecha_txt,
        "fecha_iso": fecha_iso,
        "localidad": bloque,
        "zona": " + ".join(localidades[:2]) + ("..." if len(localidades) > 2 else ""),
        "hora": "%s - %s" % (_hhmm(ini), _hhmm(fin)),
        "hora_inicio": _hhmm(ini),
        "hora_fin": _hhmm(fin),
        "minuto_inicio": int(round(ini)),
        "duracion_min": int(round(dur)),
        "duracion_h": round(dur / 60.0, 2),
        "km_total": round(float(km), 2),
        "cantidad": len(registros),
        "franjas": [],
        "alertas": alertas,
        "registros": registros,
    }


# =============================================================================
#  PREPARACION DE DATOS  (comun a los dos endpoints)
# =============================================================================
class _ErrorEntrada(Exception):
    def __init__(self, mensaje, codigo=400):
        Exception.__init__(self, mensaje)
        self.mensaje = mensaje
        self.codigo = codigo


def _texto_direccion(fila, cols_dir, col_via, col_num, col_urb, col_dis, loc):
    """
    Arma el texto de la direccion que se manda al geocodificador.

    Hay ordenes de trabajo donde la direccion viene COMPLETA en una sola
    columna ("AV. LARCO 500 URB. EL GOLF") y otras donde viene partida en
    via / numero / urbanizacion / distrito. Por eso el usuario elige que
    columnas la componen: si eligio una, se usa esa; si eligio varias, se
    concatenan en el orden del Excel.

    Los numeros sueltos se pegan con espacio a lo anterior ("AV LARCO 500")
    y el resto se separa con coma, para que salga una direccion natural.
    """
    if cols_dir:
        piezas = []
        for c in cols_dir:
            v = _norm(fila.get(c))
            if not v or v in ("S/N", "SN", "0"):
                continue
            if piezas and v.isdigit() and len(v) <= 6:
                piezas[-1] = piezas[-1] + " " + v      # numero municipal
            else:
                piezas.append(v)
    else:
        via = _norm(fila.get(col_via)) if col_via else ""
        if not via:
            return ""
        num = _norm(fila.get(col_num)) if col_num else ""
        num = "" if num in ("S/N", "SN") else num
        piezas = [("%s %s" % (via, num)).strip()]
        urb = _norm(fila.get(col_urb)) if col_urb else ""
        if urb:
            piezas.append(urb)

    if not piezas:
        return ""

    # referencia geografica: el distrito, o la localidad deducida
    texto = ", ".join(dict.fromkeys(piezas))
    dis = _norm(fila.get(col_dis)) if col_dis else ""
    ref = dis or (loc if loc and not str(loc).startswith(("OTRA", "SIN")) else "")
    if ref:
        # No se repite la referencia si el texto ya la nombra, aunque sea de
        # forma parcial: un campo libre que dice "VICTOR LARCO" no debe
        # terminar como "... VICTOR LARCO, VICTOR LARCO HERRERA".
        t_norm, r_norm = _norm(texto), _norm(ref)
        palabras = [w for w in r_norm.split() if len(w) > 2]
        ya_esta = (r_norm in t_norm or
                   (palabras and all(w in t_norm for w in palabras[:2])))
        if not ya_esta:
            texto += ", " + ref
    return texto


def _direccion_vista(fila, cols_dir):
    """
    La direccion que se MUESTRA (tarjetas, mapa, planos, Excel) cuando el usuario
    eligio que columnas forman la direccion: esas columnas, tal cual vienen en el
    Excel y en su orden. La localidad no entra aqui: es solo la referencia para
    buscar, y se muestra aparte.
    Si las columnas elegidas estan vacias en esta fila, lo dice con su nombre.
    """
    piezas = []
    for c in cols_dir:
        v = fila.get(c)
        v = "" if v is None else str(v).strip()
        if not v or v.lower() in ("nan", "none", "null", "-"):
            continue
        if piezas and v.isdigit() and len(v) <= 6:
            piezas[-1] = piezas[-1] + " " + v          # numero municipal suelto
        elif v not in piezas:
            piezas.append(v)
    if piezas:
        return ", ".join(piezas)
    return "Sin direccion (%s vacia%s en el Excel)" % (
        " / ".join(str(c) for c in cols_dir), "s" if len(cols_dir) > 1 else "")


def _via_mostrada(fila, via):
    """Si se eligieron columnas de direccion mandan ellas; si no, la via detectada."""
    vista = fila.get("__dir_vista__")
    if isinstance(vista, str) and vista.strip():
        return vista
    txt = fila.get("__dir_txt__")
    txt = txt if isinstance(txt, str) else ""
    return via or txt or "Sin direccion en el Excel"


def _numero_mostrado(fila, num, via=""):
    """Con columnas elegidas el numero ya va dentro de la direccion. Tampoco se
    repite si la via ya lo trae, ni se pega a un aviso de "sin direccion"."""
    vista = fila.get("__dir_vista__")
    if isinstance(vista, str) and vista.strip():
        return ""
    if num and via and (str(via).startswith("Sin direccion") or str(num) in str(via).split()):
        return ""
    return num or "S/N"


def _direccion_para_buscar(texto):
    """Le agrega la referencia regional para que el geocodificador no se vaya
    a otro departamento con el mismo nombre de calle."""
    if not texto:
        return ""
    t = texto if "LA LIBERTAD" in texto.upper() else texto + ", La Libertad"
    return t + ", Peru"


def _mapear_columnas(df, form, tipo_mapeo):
    columnas = [str(c) for c in df.columns]
    if tipo_mapeo == "manual":
        g = lambda k: (form.get(k) or "").strip() or None
        cols = {"sum": g("col_suministro"), "fec": g("col_fecha"), "hor": g("col_hora"),
                "dis": g("col_distrito"), "urb": g("col_urb"),
                "via": g("col_via"), "num": g("col_numero")}
    else:
        cols = {
            "sum": _detectar(columnas, ["SUMINISTRO", "CLICODFAC", "CLICOD"]),
            "hor": _detectar(columnas, ["RANGO", "FRANJA", "HORARIO", "HORA"],
                             excluir=["FECHA"]),
            "fec": _detectar(columnas, ["FECHA"]),
            "dis": _detectar(columnas, ["DISTRITO", "DISTRIT", "LOCALIDAD"]),
            "urb": _detectar(columnas, ["URBANIZACION", "URBANIZ", "SECTOR", "URB"]),
            "via": _detectar(columnas, ["DIRECCION", "VIA", "CALLE", "AVENIDA"]),
            "num": _detectar(columnas, ["NRO MUNICIPAL", "NUMERO MUNICIPAL",
                                        "MUNICIPAL", "NUMERO", "NRO"]),
        }
    for c in cols.values():
        if c and c not in df.columns:
            raise _ErrorEntrada("La columna '%s' no existe en el Excel." % c)
    if not cols["sum"]:
        raise _ErrorEntrada("No se detecto la columna Suministro.")

    # Columnas que componen la direccion. Puede ser UNA sola (el Excel trae la
    # direccion completa en un campo) o varias (via, numero, urbanizacion...).
    crudo = form.get("cols_direccion") or ""
    elegidas = []
    if crudo:
        try:
            posibles = json.loads(crudo) if crudo.strip().startswith("[") \
                else crudo.split("|")
        except ValueError:
            posibles = crudo.split("|")
        for c in posibles:
            c = str(c).strip()
            if not c:
                continue
            if c not in df.columns:
                raise _ErrorEntrada("La columna de direccion '%s' no existe "
                                    "en el Excel." % c)
            if c not in elegidas:
                elegidas.append(c)
    cols["dir"] = elegidas
    return cols


def _preparar_datos(contenido, form, conf, db, CoordenadasCatastro, DataCatastroV2,
                    usar_franjas, col_clave=None):
    """
    Lee el Excel, mapea columnas, identifica localidad, resuelve coordenadas
    (catastro -> catastro v2 -> geocodificacion) y deja todo listo para rutear.
    Devuelve un dict con df_val, cols y contadores.
    """
    df = pd.read_excel(io.BytesIO(contenido), dtype=str)
    total_original = len(df)
    cols = _mapear_columnas(df, form, form.get("tipo_mapeo", "auto"))
    col_sum = col_clave if (col_clave and col_clave in df.columns) else cols["sum"]
    col_fec, col_hor = cols["fec"], cols["hor"]
    col_dis, col_urb, col_via, col_num = cols["dis"], cols["urb"], cols["via"], cols["num"]
    cols_dir = cols.get("dir") or []

    # --- Limpieza ---------------------------------------------------------
    df = df.dropna(subset=[col_sum]).copy()
    df[col_sum] = df[col_sum].astype(str).str.strip()
    df = df[df[col_sum] != ""]
    antes = len(df)
    df = df.drop_duplicates(subset=[col_sum], keep="first")
    duplicados = antes - len(df)
    if df.empty:
        raise _ErrorEntrada("El Excel no tiene filas con suministro.")

    # --- Localidad (antes de geocodificar) --------------------------------
    ser = lambda c: (df[c].fillna("").astype(str).tolist() if c and c in df.columns
                     else [""] * len(df))
    # Si la direccion viene en una sola columna, ese texto es tambien lo unico
    # que puede delatar la localidad, asi que se usa como ultimo recurso.
    if cols_dir:
        libre = [" ".join(x for x in vals if x)
                 for vals in zip(*[ser(c) for c in cols_dir])]
    else:
        libre = ser(col_via)
    locs = [_identificar_localidad(d, u, v)
            for d, u, v in zip(ser(col_dis), ser(col_urb), libre)]
    df["__loc__"] = locs
    df["__bloque__"] = [_bloque_de(l, conf) for l in locs]

    # Texto de direccion legible: sirve para geocodificar y tambien para
    # mostrarlo en la carga cuando el Excel no trae via/numero por separado.
    df["__dir_txt__"] = [
        _texto_direccion(fila, cols_dir, col_via, col_num, col_urb, col_dis,
                         fila.get("__loc__"))
        for _, fila in df.iterrows()]
    # Lo que se MUESTRA como direccion: las columnas elegidas por el usuario.
    df["__dir_vista__"] = ([_direccion_vista(fila, cols_dir) for _, fila in df.iterrows()]
                           if cols_dir else "")

    # --- Ubicaciones fijadas a mano por el supervisor (mandan sobre todo) ---
    suministros = df[col_sum].unique().tolist()
    manuales = _coordenadas_manuales(suministros, conf)
    filas = [{"sum_db": s, "cx": lon, "cy": lat, "origen": ORIGEN_MANUAL}
             for s, (lon, lat) in manuales.items()]

    # --- Catastro por lotes ------------------------------------------------
    pendientes_cat = [s for s in suministros if s not in manuales]
    for lote in _lotes(pendientes_cat, conf["DB_CHUNK"]):
        for r in db.session.query(
                CoordenadasCatastro.clicodfac,
                CoordenadasCatastro.coord_x,
                CoordenadasCatastro.coord_y
        ).filter(CoordenadasCatastro.clicodfac.in_(lote)).all():
            filas.append({"sum_db": str(r[0]).strip(), "cx": r[1], "cy": r[2],
                          "origen": "catastro"})

    encontrados = {f["sum_db"] for f in filas}
    faltantes = [s for s in suministros if s not in encontrados]
    if faltantes:
        pend = set(faltantes)
        for lote in _lotes(faltantes, conf["DB_CHUNK"]):
            for r in db.session.query(
                    DataCatastroV2.agrupado, DataCatastroV2.suministro_p,
                    DataCatastroV2.este, DataCatastroV2.norte
            ).filter(or_(DataCatastroV2.agrupado.in_(lote),
                         DataCatastroV2.suministro_p.in_(lote))).all():
                ag = str(r[0]).strip() if r[0] is not None else ""
                sp = str(r[1]).strip() if r[1] is not None else ""
                clave = ag if ag in pend else (sp if sp in pend else None)
                if clave:
                    filas.append({"sum_db": clave, "cx": r[2], "cy": r[3],
                                  "origen": "catastro_v2"})

    df_coords = pd.DataFrame(filas, columns=["sum_db", "cx", "cy", "origen"])
    if not df_coords.empty:
        df_coords = df_coords.drop_duplicates(subset=["sum_db"], keep="first")
    df = df.merge(df_coords, left_on=col_sum, right_on="sum_db", how="left")

    x, y, ok = _mascara_valida(df["cx"], df["cy"])
    # Se guarda lo que catastro devolvio ANTES de descartarlo: un valor
    # imposible como coordenada puede seguir siendo util como pista (el caso
    # tipico es el este y el norte cargados al reves, que se arregla solo).
    df["__cx_bruto__"], df["__cy_bruto__"] = x.copy(), y.copy()
    x[~ok], y[~ok] = np.nan, np.nan
    df["cx"], df["cy"] = x, y
    df.loc[~ok, "origen"] = None

    # --- Auditoria de las coordenadas que SI trajo catastro ----------------
    # Una coordenada mala hace mas dano que una faltante: la faltante se nota y
    # se engancha al final, la mala se mete en medio de la ruta y arrastra al
    # tecnico 30 km. Aqui se sueltan las imposibles para que el paso siguiente
    # intente ubicarlas por direccion, que es el unico momento en que vale la
    # pena gastar una consulta al geocodificador.
    df["__auditada__"] = None
    audit_pedida = _si_no(form.get("validar_coordenadas"), conf["AUDITAR_COORDENADAS"])
    if audit_pedida:
        detalle_coords, auditoria = _auditar_coordenadas(df, conf, col_sum)
    else:
        detalle_coords, auditoria = [], {"revisadas": 0, "fuera_region": 0,
                                         "relleno": 0, "lejos": 0,
                                         "corregidas_ejes": 0, "sospechosas": 0}
    auditoria["activa"] = bool(audit_pedida)

    # --- Zona de cada localidad (la direccion se busca DENTRO de ella) ------
    areas = _areas_localidad(df, conf)

    # --- Geocodificacion de respaldo --------------------------------------
    geocodificados = 0
    recuperadas = set()          # sospechosas que la direccion si pudo ubicar
    motivos, direcciones_usadas = {}, {}

    # --- GIS de Sedalib: el lote exacto para los que siguen sin coordenada ---
    # (no tenian en catastro, o la auditoria descarto la que tenian). Va antes
    # que la busqueda por direccion porque es mucho mas exacto.
    usar_gis = _si_no(form.get("usar_gis_sedalib"), conf["GIS_SEDALIB_ACTIVO"])
    gis_info = {"activo": False, "ubicados": 0, "error": ""}
    if usar_gis and not _gis.disponible():
        gis_info["error"] = _gis.motivo_no_disponible()
    elif usar_gis:
        sin_coord = list(df.index[df["cx"].isna()])
        puntos_gis, gis_info = _puntos_gis_sedalib(
            [df.at[i, col_sum] for i in sin_coord], conf)
        for i in sin_coord:
            p = puntos_gis.get(str(df.at[i, col_sum]).strip())
            if not p:
                continue
            df.at[i, "cx"], df.at[i, "cy"] = p
            df.at[i, "origen"] = ORIGEN_GIS
            if df.at[i, "__auditada__"]:
                recuperadas.add(str(df.at[i, col_sum]))

    mask = df["cx"].isna()
    if mask.any():
        direcciones, idx_dir, areas_dir = {}, {}, {}
        for idx in df.index[mask]:
            d = _direccion_para_buscar(df.at[idx, "__dir_txt__"])
            if not d:
                motivos[idx] = ("sin direccion en el Excel: no se indico que "
                                "columnas forman la direccion, o estan vacias")
                continue
            direcciones[d] = None
            idx_dir[idx] = d
            area = areas.get(df.at[idx, "__loc__"])
            if area:
                areas_dir[d] = area
            direcciones_usadas[idx] = d

        resueltas = (_geocodificar(list(direcciones), conf, areas_dir)
                     if direcciones else {})

        # centro de referencia por localidad, con lo que SI vino del catastro
        centros = {}
        val = df[df["cx"].notna()]
        for loc, g in val.groupby("__loc__"):
            gx, gy, _, _ = _a_metros_y_grados(g["cx"].to_numpy(), g["cy"].to_numpy())
            centros[loc] = (float(np.nanmedian(gx)), float(np.nanmedian(gy)))

        for idx, d in idx_dir.items():
            r = resueltas.get(d) or {"coord": None, "motivo": "no se proceso"}
            if not r.get("coord"):
                motivos[idx] = r.get("motivo") or "la direccion no se encontro"
                continue
            lon, lat = r["coord"]
            if not (-83 <= lon <= -68 and -20 <= lat <= 0):
                motivos[idx] = "el geocodificador devolvio un punto fuera de la region"
                continue
            loc = df.at[idx, "__loc__"]
            area = areas.get(loc)
            if area:
                dist = _distancia_area(lon, lat, area)
                if dist > area["radio"]:
                    motivos[idx] = ("resultado descartado: cayo fuera de %s "
                                    "(a %.1f km de su zona)" % (loc, dist / 1000.0))
                    continue
            cen = None if area else centros.get(loc)
            if cen:
                ux, uy, _, _ = _a_metros_y_grados(np.array([lon]), np.array([lat]))
                dist = math.hypot(ux[0] - cen[0], uy[0] - cen[1])
                if dist > conf["GEOCODE_RADIO_VALIDACION_M"]:
                    motivos[idx] = ("resultado descartado: cayo a %.0f km del centro "
                                    "de %s (probable coincidencia generica)"
                                    % (dist / 1000.0, loc))
                    continue
            df.at[idx, "cx"], df.at[idx, "cy"] = lon, lat
            # Distinguir las dos historias: una nunca tuvo coordenada, la otra
            # tenia una mala y se acaba de reemplazar. Al supervisor le importa.
            rescatada = bool(df.at[idx, "__auditada__"])
            df.at[idx, "origen"] = "corregido" if rescatada else "geocodificado"
            geocodificados += 1
            if rescatada:
                recuperadas.add(str(df.at[idx, col_sum]))

    # Cerrar el parte de la auditoria: cuales de las descartadas se pudieron
    # reemplazar por una coordenada buena y cuales quedaron sin ubicacion fina.
    if detalle_coords:
        por_sum = {}
        for idx in df.index:
            por_sum[str(df.at[idx, col_sum])] = idx
        for d in detalle_coords:
            if d["estado"] != "descartada":
                continue
            if d["suministro"] in recuperadas:
                j = por_sum.get(d["suministro"])
                d["estado"] = "reemplazada"
                d["lon_corregida"] = _num(df.at[j, "cx"]) if j is not None else None
                d["lat_corregida"] = _num(df.at[j, "cy"]) if j is not None else None
            else:
                d["estado"] = "sin_reemplazo"
        auditoria["reemplazadas"] = len(recuperadas)
        auditoria["sin_reemplazo"] = sum(1 for d in detalle_coords
                                         if d["estado"] == "sin_reemplazo")

    # --- Validacion direccion <-> coordenada --------------------------------
    # Despues de geocodificar (tambien revisa lo que devolvio el geocodificador)
    # y antes de absorber localidades (que necesita las coordenadas corregidas).
    if _si_no(form.get("validar_direcciones"), conf["VALIDAR_DIRECCIONES"]):
        validacion_dir = _validar_direcciones_df(
            df, conf, col_sum, (cols_dir, col_urb, col_via, col_num),
            _a_metros_y_grados, _geocodificar_para_validacion(conf), detalle_coords,
            areas=areas)
    else:
        validacion_dir = {"activa": False}

    # --- GIS de Sedalib para lo que el validador dejo en duda -----------------
    # 'revisar' (no cuadra con su direccion) y 'corregida' (la movio por la
    # calle): si el GIS tiene el lote, ese punto manda.
    if (usar_gis and _gis.disponible() and "__dir_estado__" in df.columns):
        dudas = [i for i in df.index
                 if df.at[i, "__dir_estado__"] in ("revisar", "corregida")
                 and str(df.at[i, "origen"]) not in (ORIGEN_MANUAL, ORIGEN_GIS)]
        if dudas:
            puntos2, info2 = _puntos_gis_sedalib(
                [df.at[i, col_sum] for i in dudas], conf,
                tope=max(0, conf["GIS_SEDALIB_MAX_POR_PROCESO"] - gis_info.get("consultados", 0)),
                segundos=max(0.0, conf["GIS_SEDALIB_MAX_SEG"] - gis_info.get("segundos", 0.0)))
            gis_info["activo"] = True
            for k in ("pedidos", "desde_cache", "consultados", "pendientes", "segundos"):
                gis_info[k] = gis_info.get(k, 0) + info2.get(k, 0)
            gis_info["error"] = gis_info.get("error") or info2.get("error", "")
            reubicados = {}
            for i in dudas:
                s = str(df.at[i, col_sum]).strip()
                p = puntos2.get(s)
                if not p:
                    continue
                previo = df.at[i, "__dir_estado__"]
                if validacion_dir.get("activa"):
                    clave_res = "revisar" if previo == "revisar" else "corregidas"
                    validacion_dir[clave_res] = max(0, validacion_dir.get(clave_res, 0) - 1)
                    validacion_dir["gis_sedalib"] = validacion_dir.get("gis_sedalib", 0) + 1
                if previo == "revisar" and pd.notna(df.at[i, "cx"]):
                    _, _, lo0, la0 = _a_metros_y_grados(np.array([float(df.at[i, "cx"])]),
                                                        np.array([float(df.at[i, "cy"])]))
                    df.at[i, "__lon_orig__"], df.at[i, "__lat_orig__"] = lo0[0], la0[0]
                    df.at[i, "__origen_orig__"] = df.at[i, "origen"]
                df.at[i, "cx"], df.at[i, "cy"] = p
                df.at[i, "origen"] = ORIGEN_GIS
                df.at[i, "__dir_estado__"] = "gis"
                df.at[i, "__dir_nota__"] = ("Ubicado en el centro de su lote "
                                            "(plano de lotes).")
                df.at[i, "__lon_prop__"], df.at[i, "__lat_prop__"] = None, None
                reubicados[s] = p
            # deja la correccion en la lista que va a catastro
            for d in detalle_coords:
                p = reubicados.get(str(d.get("suministro")))
                if p:
                    d["estado"] = "corregida_gis"
                    d["lon_corregida"], d["lat_corregida"] = _num(p[0]), _num(p[1])
                    d["motivo"] = "Ubicado en su lote exacto (plano de lotes)"
    gis_info["ubicados"] = int((df["origen"].astype(str) == ORIGEN_GIS).sum())

    # --- Absorcion de localidades desconocidas -----------------------------
    # Va DESPUES de geocodificar porque necesita coordenadas definitivas para
    # medir a que distrito pertenece cada nombre.
    conf_abs = dict(conf)
    conf_abs["ABSORBER_DESCONOCIDAS"] = _si_no(form.get("absorber_localidades"),
                                               conf["ABSORBER_DESCONOCIDAS"])
    absorcion = _absorber_localidades(df, conf_abs)
    absorcion["activa"] = bool(conf_abs["ABSORBER_DESCONOCIDAS"])

    # --- Fecha para TODAS las filas (tambien las que no tienen coordenada,
    #     porque igual hay que entregarlas a un tecnico) --------------------
    if col_fec and col_fec in df.columns and df[col_fec].notna().any():
        f_txt = df[col_fec].astype(str).str.strip()
        f_dt = _serie_fechas(f_txt)
    else:
        f_txt = pd.Series(["Sin Fecha"] * len(df), index=df.index)
        f_dt = pd.Series([pd.NaT] * len(df), index=df.index)
    df["__fecha_txt__"] = f_txt
    df["__fecha_iso__"] = f_dt.dt.strftime("%Y-%m-%d").fillna("9999-12-31")

    # --- Coordenadas finales ----------------------------------------------
    df_val = df[df["cx"].notna() & df["cy"].notna()].copy()
    sin_coords = df[df["cx"].isna() | df["cy"].isna()].copy()
    if df_val.empty:
        raise _ErrorEntrada("Ningun suministro tiene coordenada valida. "
                            "Revisa el catastro o la columna de direccion.")

    mx, my, lon, lat = _a_metros_y_grados(df_val["cx"].to_numpy(), df_val["cy"].to_numpy())
    df_val["math_x"], df_val["math_y"] = mx, my
    df_val["lon"], df_val["lat"] = lon, lat
    df_val["coord_x"], df_val["coord_y"] = df_val["cx"], df_val["cy"]
    df_val["__origen__"] = df_val["origen"].fillna("desconocido")

    # --- Franja -------------------------------------------------------------
    jornada = (conf["JORNADA_INICIO"], conf["JORNADA_FIN"], "Jornada Completa")
    if usar_franjas and col_hor and col_hor in df_val.columns:
        parsed = [(_parse_franja(v, conf) or jornada) for v in df_val[col_hor]]
    else:
        parsed = [jornada] * len(df_val)
    df_val["__f_ini__"] = [p[0] for p in parsed]
    df_val["__f_fin__"] = [p[1] for p in parsed]
    df_val["__f_txt__"] = [p[2] for p in parsed]

    return {
        "df_val": df_val,
        "cols": (col_sum, col_dis, col_urb, col_via, col_num, col_hor),
        "total_original": total_original,
        "duplicados": duplicados,
        "sin_coords": sin_coords,
        # ya no es una lista de codigos: cada uno viene con la direccion que se
        # intento y el motivo exacto por el que no se pudo ubicar
        "lista_sin_coords": [
            {"suministro": str(fila.get(col_sum, "")),
             "localidad": fila.get("__loc__", ""),
             "direccion": direcciones_usadas.get(idx, ""),
             "motivo": motivos.get(idx, "sin coordenada en catastro y sin direccion util")}
            for idx, fila in sin_coords.head(400).iterrows()
        ],
        "geocodificados": geocodificados,
        # Auditoria de coordenadas: contadores para el resumen y el detalle
        # suministro por suministro para la tabla y el Excel de catastro.
        "auditoria_coords": auditoria,
        "detalle_coords": detalle_coords[:2000],
        "absorcion": absorcion,
        "validacion_dir": validacion_dir,
        "gis_sedalib": gis_info,
    }


def _leer_form_comun(conf):
    """
    Devuelve (actividad, tipo_mapeo, limite, tecnicos).
    'tecnicos' vale 0 si el formulario no lo mando: cada endpoint decide si lo
    exige. NO se asume una cuadrilla por defecto, porque el personal de
    inspecciones no es el mismo que el de lecturas.
    """
    tipo_mapeo = request.form.get("tipo_mapeo", "auto")
    actividad = (request.form.get("actividad") or "").strip().upper()
    try:
        limite = int(float(request.form.get("limite_carga") or 0))
    except (TypeError, ValueError):
        limite = 0
    try:
        tecnicos = int(float(request.form.get("tecnicos") or 0))
    except (TypeError, ValueError):
        tecnicos = 0
    return actividad, tipo_mapeo, limite, max(0, min(tecnicos, 500))


# =============================================================================
#  ENDPOINTS
# =============================================================================
# =============================================================================
#  CONSULTA POR SUMINISTRO  (buscador del modulo Rutas)
#  Junta en una sola respuesta todo lo que el sistema sabe de un predio:
#  donde esta (a mano > GIS Sedalib > catastro > catastro v2), sus datos de
#  catastro y el historial de fotos (lecturas y ordenes) ordenado por fecha.
# =============================================================================
_TABLA_FOTO_OK = False
_RE_FOTO = re.compile(r"_C(\d+)_(\d+)_(\d+)_(\d+)")      # sum_C17_29_1763741_0.jpg
_MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
          "septiembre", "octubre", "noviembre", "diciembre"]

# Familias para los filtros del historial (por palabras de la leyenda)
_FAMILIAS_FOTO = [
    ("lecturas", "Lecturas", ("TOMA DE ESTADO", "RELECTURA")),
    ("inspecciones", "Inspecciones", ("INSPECCION",)),
    ("comunicaciones", "Comunicaciones", ("COMUNICACI", "CARTA", "DISTRIBUCION",
                                          "RESULTADO VERIFICACION")),
    ("cortes", "Cortes y reaperturas", ("CIERRE", "REAPERTURA", "LEVANTAMIENTO", "SELLADO",
                                        "ORDEN DRASTICO", "OBSTURACION", "COERCITIVA",
                                        "VERIFICACION DE ORDEN", "MOROSOS")),
    ("catastro", "Catastro", ("CATASTRO",)),
    ("medidores", "Medidores", ("MEDIDOR", "NUEVOS SUMINISTROS")),
]


def _asegurar_tabla_foto():
    """Crea la tabla foto_fecha la primera vez (si no existe)."""
    global _TABLA_FOTO_OK
    if _TABLA_FOTO_OK:
        return True
    try:
        FotoFecha.__table__.create(bind=db.engine, checkfirst=True)
        _TABLA_FOTO_OK = True
    except Exception:
        log.exception("No se pudo crear/verificar la tabla foto_fecha")
    return _TABLA_FOTO_OK


def _variantes_suministro(s):
    s = str(s or "").strip()
    return [v for v in dict.fromkeys([s, s.zfill(11), s.lstrip("0")]) if v]


def _familia_foto(categoria, leyenda):
    if categoria == "lecturas":
        return "lecturas"
    ley = _norm(leyenda)
    for clave, _nombre, palabras in _FAMILIAS_FOTO:
        if any(p in ley for p in palabras):
            return clave
    return "otros"


def _punto_de(x, y):
    """(lon, lat) a partir de lo que tenga la BD (grados o UTM, o al reves)."""
    for a, b in ((x, y), (y, x)):
        a, b = _num(a), _num(b)
        if a is None or b is None:
            continue
        _, _, ok = _mascara_valida([a], [b])
        if ok[0]:
            _, _, lo, la = _a_metros_y_grados(np.array([a]), np.array([b]))
            if np.isfinite(lo[0]) and np.isfinite(la[0]):
                return float(lo[0]), float(la[0])
    return None


def _ubicacion_suministro(variantes, conf, CoordenadasCatastro, DataCatastroV2):
    """Todas las ubicaciones conocidas del suministro y sus datos de catastro."""
    puntos, datos = [], {}

    manual = _coordenadas_manuales(variantes, conf)
    for s, (lon, lat) in manual.items():
        puntos.append({"origen": "manual", "lon": lon, "lat": lat,
                       "nombre": "Fijado a mano por un supervisor"})
        break

    if _gis.disponible():
        try:
            gis, _info = _puntos_gis_sedalib([variantes[0]] if variantes[0].isdigit()
                                             else [], conf)
            for lon, lat in list(gis.values())[:1]:
                puntos.append({"origen": "gis_sedalib", "lon": lon, "lat": lat,
                               "nombre": "Lote exacto (centro del lote)"})
        except Exception:
            log.exception("Consulta: fallo el GIS de Sedalib")

    try:
        r = (CoordenadasCatastro.query
             .filter(CoordenadasCatastro.clicodfac.in_(variantes)).first())
        if r is not None:
            p = _punto_de(r.coord_x, r.coord_y)
            if p:
                puntos.append({"origen": "catastro", "lon": p[0], "lat": p[1],
                               "nombre": "Catastro"})
            datos.update({
                "titular": (r.nombre or "").strip(),
                "localidad": (r.localidad or "").strip(),
                "urbanizacion": (r.urbaniza or "").strip(),
                "calle": (r.calle or "").strip(),
                "numero": (r.nromuni or "").strip(),
                "medidor": (r.medidor or "").strip(),
                "ciclo": r.ciclo,
            })
    except SQLAlchemyError:
        db.session.rollback()
        log.exception("Consulta: no se pudo leer coordenadas_catastro")

    try:
        r = (DataCatastroV2.query
             .filter(or_(DataCatastroV2.agrupado.in_(variantes),
                         DataCatastroV2.suministro_p.in_(variantes))).first())
        if r is not None:
            p = _punto_de(r.este, r.norte)
            if p:
                puntos.append({"origen": "catastro_v2", "lon": p[0], "lat": p[1],
                               "nombre": "Catastro (padrón)"})
            if not datos.get("titular") and r.nombre:
                datos["titular"] = r.nombre.strip()
            datos.update({
                "sector": (r.sector or "").strip(),
                "manzana": (r.manzana or "").strip(),
                "lote": (r.lote or "").strip(),
            })
            if not datos.get("ciclo") and r.ciclo:
                datos["ciclo"] = r.ciclo
    except SQLAlchemyError:
        db.session.rollback()
        log.exception("Consulta: no se pudo leer data_catastro")

    # distancia de cada punto al que manda (el primero)
    if puntos:
        x0, y0, _, _ = _a_metros_y_grados(np.array([puntos[0]["lon"]]),
                                          np.array([puntos[0]["lat"]]))
        for p in puntos:
            x, y, _, _ = _a_metros_y_grados(np.array([p["lon"]]), np.array([p["lat"]]))
            p["distancia_m"] = int(round(float(np.hypot(x[0] - x0[0], y[0] - y0[0]))))
    return puntos, {k: v for k, v in datos.items() if v not in (None, "")}


def _fechas_fotos(urls, conf):
    """
    {url: datetime | None} con la fecha de cada foto (Last-Modified del servidor
    de imagenes, que es cuando se subio). Lo ya consultado sale de la tabla
    foto_fecha; lo nuevo se pregunta en paralelo y con tiempo limite.
    """
    import hashlib
    from email.utils import parsedate_to_datetime
    import requests as _rq

    def clave(u):
        return hashlib.sha1(u.encode("utf-8")).hexdigest()

    salida = {u: None for u in urls}
    claves = {clave(u): u for u in urls}
    ahora = datetime.now(LIMA_TZ).replace(tzinfo=None)
    hay_tabla = _asegurar_tabla_foto()
    resueltas = set()
    if hay_tabla and claves:
        try:
            for lote in _lotes(list(claves), conf["DB_CHUNK"]):
                for f in FotoFecha.query.filter(FotoFecha.clave.in_(lote)).all():
                    u = claves.get(f.clave)
                    if not u:
                        continue
                    if f.fecha is not None:
                        salida[u] = f.fecha
                        resueltas.add(u)
                    elif f.revisado and ahora - f.revisado < timedelta(days=1):
                        resueltas.add(u)        # no tenia fecha hace poco: no insistir hoy
        except SQLAlchemyError:
            db.session.rollback()
            log.exception("No se pudo leer la tabla foto_fecha")

    faltan = [u for u in urls if u not in resueltas][:conf["FOTOS_MAX_CONSULTA"]]
    if not faltan:
        return salida
    t0 = time.time()
    sesion = _rq.Session()

    def una(u):
        if time.time() - t0 > conf["FOTOS_MAX_SEG"]:
            return u, False, None
        try:
            r = sesion.head(u, timeout=4, allow_redirects=True)
            lm = r.headers.get("Last-Modified") if r.status_code == 200 else None
            if not lm:
                return u, True, None
            f = parsedate_to_datetime(lm).astimezone(LIMA_TZ).replace(tzinfo=None)
            return u, True, f
        except Exception:
            return u, False, None

    nuevas = []
    with ThreadPoolExecutor(max_workers=conf["FOTOS_HILOS"]) as ex:
        for u, respondio, f in ex.map(una, faltan):
            if f is not None:
                salida[u] = f
            if respondio:
                nuevas.append((u, f))
    if hay_tabla and nuevas:
        try:
            for u, f in nuevas:
                db.session.merge(FotoFecha(clave=clave(u), fecha=f, revisado=ahora))
            db.session.commit()
        except SQLAlchemyError:
            db.session.rollback()
            log.exception("No se pudo guardar la tabla foto_fecha")
    return salida


def _fotos_suministro(variantes, conf):
    """Historial de fotos del suministro agrupado en visitas, de la mas nueva a la mas vieja."""
    base = conf["FOTOS_URL_BASE"].rstrip("/")
    leyendas = globals().get("LEYENDA") or {}
    try:
        imagenes = Imagen.query.filter(Imagen.suministro.in_(variantes)).all()
    except SQLAlchemyError as e:
        db.session.rollback()
        if "1146" in str(e) or "doesn't exist" in str(e):
            # Pasa en las copias locales: el registro de fotos solo vive en la BD de produccion
            log.warning("Consulta: esta base de datos no tiene la tabla 'imagenes'")
            return [], ("Esta base de datos no tiene el registro de fotos (tabla imagenes). "
                        "Las fotos se ven en el servidor que sí lo tiene, como producción.")
        log.exception("Consulta: no se pudo leer la tabla imagenes")
        return [], "No se pudo leer el registro de fotos."

    visitas, vistas = {}, set()
    for img in imagenes:
        carpeta = str(img.carpeta or "").replace("\\", "/").strip("/")
        archivo = str(img.filename or "").strip()
        if not archivo or not carpeta:
            continue
        categoria = (img.origen or "").strip().lower()
        if categoria not in ("lecturas", "ordenes"):
            categoria = "lecturas" if re.match(r"^\d{6}(/|$)", carpeta) else "ordenes"
        m = _RE_FOTO.search(archivo)
        mes = None
        if categoria == "lecturas":
            mes = carpeta[:6] if carpeta[:6].isdigit() else None
            ciclo = re.search(r"_C(\d+)_", archivo)
            if "/" not in carpeta and ciclo:
                carpeta = carpeta + "/" + ciclo.group(1)    # 202505 -> 202505/17 (ciclo)
            leyenda = "Lectura"
            clave_visita = ("lecturas", mes or carpeta)
            tipo = "lectura"
            orden = None
        else:
            tipo = carpeta.split("/")[-1]
            leyenda = (img.leyenda or leyendas.get(tipo) or ("Orden tipo %s" % tipo)).strip()
            orden = m.group(3) if m else None
            clave_visita = ("ordenes", tipo, orden or archivo)
        url = base + "/" + categoria + "/" + "/".join(
            _urlquote(p, safe="") for p in carpeta.split("/")) + "/" + _urlquote(archivo, safe="")
        if url in vistas:
            continue
        vistas.add(url)
        v = visitas.setdefault(clave_visita, {
            "categoria": categoria, "tipo": tipo, "leyenda": leyenda, "orden": orden,
            "mes": mes, "supervision": leyenda.upper().startswith("SUP "),
            "familia": _familia_foto(categoria, leyenda), "fotos": []})
        v["fotos"].append({"url": url, "archivo": archivo})

    fechas = _fechas_fotos([f["url"] for v in visitas.values() for f in v["fotos"]], conf)
    salida = []
    for v in visitas.values():
        for f in v["fotos"]:
            fe = fechas.get(f["url"])
            f["fecha"] = fe.strftime("%Y-%m-%d %H:%M") if fe else None
        v["fotos"].sort(key=lambda f: (f["fecha"] or "", f["archivo"]))
        con_fecha = [f["fecha"] for f in v["fotos"] if f["fecha"]]
        if con_fecha:
            v["fecha"], v["precision"] = min(con_fecha), "dia"
        elif v["mes"]:
            v["fecha"], v["precision"] = v["mes"][:4] + "-" + v["mes"][4:6] + "-01 00:00", "mes"
        else:
            v["fecha"], v["precision"] = None, "ninguna"
        if v["categoria"] == "lecturas" and v["mes"]:
            v["leyenda"] = "Lectura de %s %s" % (_MESES[int(v["mes"][4:6]) - 1], v["mes"][:4])
        salida.append(v)
    salida.sort(key=lambda v: (v["fecha"] is not None, v["fecha"] or "", v["orden"] or ""),
                reverse=True)
    for i, v in enumerate(salida):
        v["id"] = i + 1
        v.pop("mes", None)
    return salida, ""


def _urlquote(texto, safe=""):
    from urllib.parse import quote
    return quote(str(texto), safe=safe)


def registrar_rutas(app, db, CoordenadasCatastro, DataCatastroV2, cfg=None):
    conf = dict(CFG)
    if cfg:
        conf.update(cfg)

    # -------------------------------------------------------------------------
    #  A) INSPECCIONES COMERCIALES  (con franjas horarias)
    # -------------------------------------------------------------------------
    @app.route("/api/generar_rutas", methods=["POST"])
    def generar_rutas():
        try:
            if "archivo" not in request.files:
                return jsonify({"error": "No se encontro ningun archivo excel."}), 400

            actividad, _tm, limite, tecnicos_dia = _leer_form_comun(conf)
            actividad = actividad or "INSPECCIONES COMERCIALES"
            if tecnicos_dia <= 0:
                return jsonify({"error": "Indica cuantos tecnicos hay disponibles "
                                         "para esta orden de trabajo."}), 400
            # INSPECCIONES no usa el limite del modal: su capacidad la decide
            # el reloj (franja + traslado) y el tope diario de CFG. Se deja
            # exactamente como estaba antes del motor masivo.
            tope_diario = conf["TOPE_DIARIO"]

            datos = _preparar_datos(request.files["archivo"].read(), request.form, conf,
                                    db, CoordenadasCatastro, DataCatastroV2,
                                    usar_franjas=True)
            df_val, cols = datos["df_val"], datos["cols"]

            cargas_json, resumen_bloques = [], {}
            no_programados, plan_personal = [], {}

            for (fecha_iso, fecha_txt), dia in df_val.groupby(
                    ["__fecha_iso__", "__fecha_txt__"], sort=True):

                bloques = {}
                for bloque, grupo in dia.groupby("__bloque__"):
                    puntos = grupo.to_dict("records")
                    for p in puntos:
                        p["math_x"] = float(p["math_x"])
                        p["math_y"] = float(p["math_y"])
                    bloques[bloque] = puntos

                # EN INSPECCIONES NO SE DESCARTA NADA. El personal disponible
                # es un objetivo que se reporta, no un muro: siempre se rutea
                # sin techo, y si hacen falta mas cargas que tecnicos, se
                # generan igual y se avisa cuantos faltan. Es preferible que el
                # supervisor vea "necesitas 18" a que se pierdan 20 ordenes.
                cargas_del_dia = 0
                demanda = {}
                for bloque, puntos in bloques.items():
                    cargas, sobrantes = _generar_cargas_bloque(
                        puntos, conf, tope_diario, max_cargas=None)
                    demanda[bloque] = len(cargas)
                    cargas_del_dia += len(cargas)
                    for c in cargas:
                        km = _resecuenciar(c, conf)
                        cargas_json.append(_construir_objeto_carga(
                            c, str(fecha_txt), str(fecha_iso), km, cols, conf))
                    resumen_bloques[bloque] = resumen_bloques.get(bloque, 0) + len(cargas)
                    # sin techo, _generar_cargas_bloque no devuelve sobrantes;
                    # si algun dia los devolviera, se reportan igual
                    no_programados.extend(_fila_no_programada(sobrantes, fecha_txt,
                                                              fecha_iso, cols))

                requeridos = int(sum(demanda.values()))
                plan_personal[str(fecha_txt)] = {
                    "tecnicos_disponibles": tecnicos_dia,
                    "tecnicos_requeridos": requeridos,
                    "tecnicos_usados": cargas_del_dia,
                    "tecnicos_libres": max(0, tecnicos_dia - cargas_del_dia),
                    "tecnicos_faltantes": max(0, cargas_del_dia - tecnicos_dia),
                    "asignacion": {b: {"pide": demanda[b], "recibe": demanda[b]}
                                   for b in sorted(demanda)},
                }

            # Los predios sin coordenada NO se descartan: se enganchan a la
            # carga de su localidad para que igual salgan a campo.
            adjuntados = _adjuntar_sin_coordenada(cargas_json, datos["sin_coords"],
                                                  cols, conf, cols[5])

            cargas_json.sort(key=lambda r: (r["fecha_iso"], r["minuto_inicio"],
                                            -r["cantidad"]))
            for i, r in enumerate(cargas_json, start=1):
                r["id"] = i
            _marcar_exceso_personal(cargas_json, tecnicos_dia)

            respuesta = _respuesta(datos, cargas_json, no_programados,
                                      plan_personal, resumen_bloques, {
                                          "actividad": actividad,
                                          "modo": "inspecciones",
                                          "min_inspeccion": conf["MIN_INSPECCION"],
                                          "velocidad_kmh": conf["VELOCIDAD_KMH"],
                                          "jornada": "%s - %s" % (
                                              _hhmm(conf["JORNADA_INICIO"]),
                                              _hhmm(conf["JORNADA_FIN"])),
                                          "tope_diario": tope_diario,
                                          "tecnicos_por_dia": tecnicos_dia,
                                          "max_por_franja_2h": int(
                                              2 * conf["TOPE_POR_FRANJA_HORA"]),
                                      })
            # En inspecciones el total programado incluye los enganchados sin
            # coordenada: la suma tiene que dar el 100% de las filas utiles.
            respuesta["resumen"]["programados"] = sum(c["cantidad"] for c in cargas_json)
            respuesta["resumen"]["sin_coordenada_enganchados"] = adjuntados
            respuesta["resumen"]["no_programados"] = len(no_programados)
            respuesta["resumen"]["total_cargas_generadas"] = len(cargas_json)
            # Inspecciones tambien exporta su Excel de ruta: suministro -> carga/orden
            respuesta["asignacion"] = {
                r["suministro"]: {"carga": c["id"], "orden": r["orden"], "tipo": ""}
                for c in cargas_json for r in c["registros"]}
            return jsonify(respuesta), 200

        except _ErrorEntrada as e:
            return jsonify({"error": e.mensaje}), e.codigo
        except Exception:
            db.session.rollback()
            log.error("Error generando rutas:\n%s", traceback.format_exc())
            return jsonify({"error": "No se pudo procesar el archivo. "
                                     "Revisa el log del servidor."}), 500

    # -------------------------------------------------------------------------
    #  B) ACTIVIDADES MASIVAS  (sin franjas, limite por carga, jornada 6-8 h)
    # -------------------------------------------------------------------------
    @app.route("/api/generar_rutas_masivas", methods=["POST"])
    def generar_rutas_masivas():
        try:
            if "archivo" not in request.files:
                return jsonify({"error": "No se encontro ningun archivo excel."}), 400

            actividad, _tm, limite, tecnicos_dia = _leer_form_comun(conf)
            if not actividad:
                return jsonify({"error": "Debes seleccionar la actividad."}), 400
            if tecnicos_dia <= 0:
                return jsonify({"error": "Indica cuantos tecnicos hay disponibles "
                                         "para esta orden de trabajo."}), 400

            # Que decide cuantas cargas salen: el limite de registros o la
            # cantidad de tecnicos. Son dos formas de repartir lo mismo y con
            # un volumen dado no pueden cumplirse las dos, asi que el usuario
            # elige en el modal cual manda.
            criterio = (request.form.get("criterio_reparto") or "limite").lower()
            if criterio not in ("limite", "tecnicos"):
                criterio = "limite"
            if criterio == "limite" and limite <= 0:
                return jsonify({"error": "Indica el limite de registros por carga, "
                                         "o cambia el criterio a repartir entre "
                                         "los tecnicos."}), 400
            limite = max(1, min(limite, 500)) if limite > 0 else 0
            perfil = _perfil_masivo(actividad)

            col_cruce = (request.form.get("col_cruce") or "").strip() or None
            es_persuasivas = actividad == "ACCIONES PERSUASIVAS"

            datos = _preparar_datos(request.files["archivo"].read(), request.form, conf,
                                    db, CoordenadasCatastro, DataCatastroV2,
                                    usar_franjas=False, col_clave=col_cruce)
            df_val, cols = datos["df_val"], datos["cols"]
            col_sum = cols[0]

            # --- Cruce con el archivo secundario (obturacion / desague) -----
            claves_desague, cruce_info = set(), None
            arch2 = request.files.get("archivo_secundario")
            if es_persuasivas and arch2 and arch2.filename:
                if not col_cruce:
                    return jsonify({"error": "Selecciona la columna de cruce entre "
                                             "los dos archivos."}), 400
                df2 = pd.read_excel(io.BytesIO(arch2.read()), dtype=str)
                if col_cruce not in df2.columns:
                    return jsonify({"error": "El archivo secundario no tiene la "
                                             "columna '%s'." % col_cruce}), 400
                claves_desague = {str(v).strip() for v in df2[col_cruce].dropna()
                                  if str(v).strip()}
                cruce_info = {
                    "columna": col_cruce,
                    "filas_secundario": int(len(df2)),
                    "claves_secundario": len(claves_desague),
                }
            df_val["__tipo__"] = [
                "AGUA Y DESAGUE" if str(v).strip() in claves_desague else "AGUA"
                for v in df_val[col_sum]
            ]
            if cruce_info:
                cruce_info["coincidencias"] = int(
                    (df_val["__tipo__"] == "AGUA Y DESAGUE").sum())

            # --- Ruteo ------------------------------------------------------
            cargas_json, resumen_bloques = [], {}
            no_programados, plan_personal = [], {}

            for (fecha_iso, fecha_txt), dia in df_val.groupby(
                    ["__fecha_iso__", "__fecha_txt__"], sort=True):

                bloques = {}
                for bloque, grupo in dia.groupby("__bloque__"):
                    puntos = grupo.to_dict("records")
                    for p in puntos:
                        p["math_x"] = float(p["math_x"])
                        p["math_y"] = float(p["math_y"])
                    bloques[bloque] = puntos

                # Igual que en inspecciones: no se descarta trabajo. El personal
                # se reporta; si hacen falta mas cargas, se generan y se avisa.
                # Si manda el numero de tecnicos, primero se reparten entre las
                # localidades segun su volumen y despues cada una divide su
                # trabajo en exactamente esa cantidad de cargas.
                cupos_dia = {}
                if criterio == "tecnicos":
                    cupos_dia = _repartir_por_volumen(
                        {b: len(p) for b, p in bloques.items()}, tecnicos_dia)

                cargas_del_dia, demanda = 0, {}
                for bloque, puntos in bloques.items():
                    if criterio == "tecnicos":
                        # Cupo de la localidad y tamano EXACTO de cada carga: el
                        # resto se reparte de a uno, no se acumula en la ultima.
                        # Con 152 registros y 7 tecnicos salen 22,22,22,22,22,21,21
                        # y no 22,22,22,22,22,22,20.
                        cupo = max(1, min(cupos_dia.get(bloque, 1), len(puntos)))
                        base, resto = divmod(len(puntos), cupo)
                        cap = [base + 1] * resto + [base] * (cupo - resto)
                        grupos, sobrantes = _cargas_masivas(
                            list(puntos), cap, perfil, conf, max_cargas=cupo)
                    else:
                        grupos, sobrantes = _cargas_masivas(
                            list(puntos), limite, perfil, conf, max_cargas=None)
                    demanda[bloque] = len(grupos)
                    cargas_del_dia += len(grupos)
                    for items in grupos:
                        cargas_json.append(_construir_carga_masiva(
                            items, str(fecha_txt), str(fecha_iso), bloque,
                            perfil, cols, conf))
                    resumen_bloques[bloque] = resumen_bloques.get(bloque, 0) + len(grupos)
                    no_programados.extend(_fila_no_programada(sobrantes, fecha_txt,
                                                              fecha_iso, cols))

                plan_personal[str(fecha_txt)] = {
                    "tecnicos_disponibles": tecnicos_dia,
                    "tecnicos_requeridos": int(sum(demanda.values())),
                    "tecnicos_usados": cargas_del_dia,
                    "tecnicos_libres": max(0, tecnicos_dia - cargas_del_dia),
                    "tecnicos_faltantes": max(0, cargas_del_dia - tecnicos_dia),
                    "asignacion": {b: {"pide": demanda[b], "recibe": demanda[b]}
                                   for b in sorted(demanda)},
                }

            adjuntados = _adjuntar_sin_coordenada(cargas_json, datos["sin_coords"],
                                                  cols, conf, None)
            if adjuntados:
                for c in cargas_json:
                    for reg in c["registros"]:
                        if reg.get("sin_ubicacion"):
                            reg["tipo_servicio"] = (
                                "AGUA Y DESAGUE"
                                if reg["suministro"] in claves_desague else "AGUA")
            # cargas mas grandes primero: las cortas quedan al final
            cargas_json.sort(key=lambda r: (r["fecha_iso"], -r["cantidad"],
                                            r["localidad"]))
            for i, r in enumerate(cargas_json, start=1):
                r["id"] = i
            _marcar_exceso_personal(cargas_json, tecnicos_dia)

            extra = {
                "actividad": actividad,
                "modo": "masiva",
                "min_por_registro": perfil["min_registro"],
                "velocidad_kmh": conf["VELOCIDAD_KMH"],
                "jornada": "%s - %s (objetivo %d a %d h)" % (
                    _hhmm(conf["JORNADA_INICIO"]), _hhmm(conf["JORNADA_FIN"]),
                    conf["JORNADA_MASIVA_MIN_H"], conf["JORNADA_MASIVA_MAX_H"]),
                "limite_por_carga": limite,
                "tecnicos_por_dia": tecnicos_dia,
                "criterio_reparto": criterio,
                "columna_clave": col_sum,
            }
            resp = _respuesta(datos, cargas_json, no_programados, plan_personal,
                              resumen_bloques, extra)
            resp["cruce"] = cruce_info
            resp["resumen"]["programados"] = sum(c["cantidad"] for c in cargas_json)
            resp["resumen"]["sin_coordenada_enganchados"] = adjuntados
            resp["resumen"]["total_cargas_generadas"] = len(cargas_json)
            resp["resumen"]["jornadas_incompletas"] = sum(
                1 for c in cargas_json
                if c.get("duracion_h", 0) < conf["JORNADA_MASIVA_MIN_H"])
            resp["resumen"]["jornadas_largas"] = sum(
                1 for c in cargas_json
                if c.get("duracion_h", 0) > conf["JORNADA_MASIVA_MAX_H"])
            resp["asignacion"] = {r["suministro"]: {"carga": c["id"], "orden": r["orden"],
                                                    "tipo": r.get("tipo_servicio", "")}
                                  for c in cargas_json for r in c["registros"]}
            return jsonify(resp), 200

        except _ErrorEntrada as e:
            return jsonify({"error": e.mensaje}), e.codigo
        except Exception:
            db.session.rollback()
            log.error("Error generando rutas masivas:\n%s", traceback.format_exc())
            return jsonify({"error": "No se pudo procesar el archivo. "
                                     "Revisa el log del servidor."}), 500

    # -------------------------------------------------------------------------
    #  C) RECALCULAR tras mover franjas entre cargas (edicion del supervisor)
    # -------------------------------------------------------------------------
    @app.route("/api/recalcular_cargas", methods=["POST"])
    def recalcular_cargas():
        """
        El supervisor mueve un rango horario (con sus registros) de una carga a
        otra y esto devuelve todo recalculado: orden de visita, horas estimadas,
        km y alertas. No inventa ni descarta registros: trabaja exactamente con
        los que le mandan.
        """
        try:
            datos = request.get_json(silent=True) or {}
            entrada = datos.get("cargas")
            if not isinstance(entrada, list) or not entrada:
                return jsonify({"error": "No se recibieron cargas que recalcular."}), 400
            try:
                tecnicos_dia = int(float(datos.get("tecnicos")
                                         or conf["MAX_TECNICOS_DIA"]))
            except (TypeError, ValueError):
                tecnicos_dia = conf["MAX_TECNICOS_DIA"]
            tecnicos_dia = max(1, min(tecnicos_dia, 200))

            # 1. Mezcla de localidades: ya NO se prohibe. Se mide lo que cuesta
            #    en km y minutos y se le devuelve al supervisor para que decida.
            #    Si vuelve con confirmado=true, se aplica tal cual.
            confirmado = bool(datos.get("confirmado"))
            consultas = []
            for c in entrada:
                if not (c.get("registros") or []):
                    continue
                mezcla = _evaluar_mezcla(c["registros"], conf)
                if not mezcla:
                    continue
                # Solo se pregunta por mezclas NUEVAS. Si la carga ya tenia esas
                # localidades antes del movimiento es porque el supervisor ya lo
                # aprobo: volver a preguntar en cada recalculo es ruido.
                previas = set(c.get("localidades_previas") or [])
                actuales = set(mezcla["localidades"])
                nuevas = sorted(actuales - previas)
                if previas and not nuevas:
                    continue
                consultas.append(dict(mezcla, carga=c.get("id"),
                                      nuevas=nuevas,
                                      existentes=sorted(actuales & previas)))
            if consultas and not confirmado:
                return jsonify({"status": "requiere_confirmacion",
                                "confirmaciones": consultas}), 409

            # 2. Recalcular. Las masivas usan su propio tiempo por registro.
            modo = str(datos.get("modo") or "").lower()
            perfil = (_perfil_masivo(str(datos.get("actividad") or "").strip().upper())
                      if modo == "masiva" else None)
            salida = []
            for c in entrada:
                if not (c.get("registros") or []):
                    continue      # carga vaciada por el supervisor: desaparece
                salida.append(_recomponer_carga_masiva(c, perfil, conf) if perfil
                              else _recomponer_carga(c, conf))

            if not salida:
                return jsonify({"error": "Todas las cargas quedaron vacias."}), 400

            salida.sort(key=lambda r: (r["fecha_iso"], r["minuto_inicio"],
                                       -r["cantidad"]))
            for i, r in enumerate(salida, start=1):
                r["id"] = i
            _marcar_exceso_personal(salida, tecnicos_dia)

            plan = {}
            for c in salida:
                p = plan.setdefault(c["fecha"], {
                    "tecnicos_disponibles": tecnicos_dia, "tecnicos_usados": 0,
                    "tecnicos_requeridos": 0, "asignacion": {}})
                p["tecnicos_usados"] += 1
                p["tecnicos_requeridos"] += 1
            for p in plan.values():
                p["tecnicos_libres"] = max(0, tecnicos_dia - p["tecnicos_usados"])
                p["tecnicos_faltantes"] = max(0, p["tecnicos_usados"] - tecnicos_dia)

            return jsonify({
                "status": "success",
                "rutas": salida,
                "plan_personal": plan,
                "resumen": {
                    "total_cargas_generadas": len(salida),
                    "programados": sum(c["cantidad"] for c in salida),
                },
            }), 200

        except Exception:
            log.error("Error recalculando cargas:\n%s", traceback.format_exc())
            return jsonify({"error": "No se pudo recalcular la distribucion."}), 500

    # -------------------------------------------------------------------------
    #  D) EXPORTAR EL EXCEL ORIGINAL CON tecnico / carga / orden / tipo
    # -------------------------------------------------------------------------
    @app.route("/api/exportar_ruta_excel", methods=["POST"])
    @app.route("/api/exportar_rutas_masivas", methods=["POST"])   # nombre anterior
    def exportar_rutas_masivas():
        """
        Recibe de nuevo el archivo original + la asignacion que devolvio el
        ruteo, y entrega el MISMO Excel con cuatro columnas agregadas:
        'tecnico' (vacia, para llenar a mano), 'carga', 'orden' al inicio y
        'tipo' al final. Se trabaja sobre el libro original con openpyxl para
        no perder formato.
        """
        try:
            from openpyxl import load_workbook

            if "archivo" not in request.files:
                return jsonify({"error": "Falta el archivo original."}), 400
            col_clave = (request.form.get("col_cruce") or "").strip()
            try:
                asignacion = json.loads(request.form.get("asignacion") or "{}")
            except ValueError:
                return jsonify({"error": "La asignacion enviada no es valida."}), 400
            if not asignacion:
                return jsonify({"error": "No hay ruteo que exportar."}), 400

            # La columna 'tipo' (AGUA / AGUA Y DESAGUE) solo tiene sentido cuando
            # hubo cruce con el archivo de obturaciones. En inspecciones y en las
            # demas actividades sin segundo archivo no se agrega.
            pedido_tipo = (request.form.get("incluir_tipo") or "auto").lower()
            if pedido_tipo == "auto":
                incluir_tipo = any((v or {}).get("tipo") for v in asignacion.values())
            else:
                incluir_tipo = pedido_tipo not in ("0", "false", "no")

            archivo = request.files["archivo"]
            contenido = archivo.read()
            if not contenido:
                return jsonify({"error": "El archivo llego vacio. Vuelve a "
                                         "seleccionarlo y genera de nuevo."}), 400

            # openpyxl SOLO abre .xlsx. Si el original es .xls o .csv revienta
            # con 'BadZipFile: File is not a zip file', asi que en ese caso se
            # reconstruye el libro con pandas. Se pierde el formato del archivo
            # de origen, pero los datos y las columnas nuevas salen igual.
            formato_original = True
            wb = ws = df_src = None
            try:
                wb = load_workbook(io.BytesIO(contenido))
                ws = wb.active
            except Exception:
                formato_original = False

            if ws is None:
                # Se prueba en cascada y sin fiarse de la extension: hay
                # sistemas que exportan un CSV y lo guardan como .xls.
                intentos = [
                    ("excel", lambda: pd.read_excel(io.BytesIO(contenido), dtype=str)),
                    ("csv",   lambda: pd.read_csv(io.BytesIO(contenido), dtype=str,
                                                  sep=None, engine="python")),
                    ("csv-latin", lambda: pd.read_csv(io.BytesIO(contenido), dtype=str,
                                                      sep=None, engine="python",
                                                      encoding="latin-1")),
                ]
                usado = None
                for nombre_modo, leer in intentos:
                    try:
                        candidato = leer()
                        if candidato is not None and len(candidato.columns):
                            df_src, usado = candidato, nombre_modo
                            break
                    except Exception:
                        continue
                if df_src is None:
                    log.error("No se pudo leer el archivo a exportar (%s):\n%s",
                              archivo.filename, traceback.format_exc())
                    return jsonify({
                        "error": "No se pudo leer el archivo original. Abrelo en "
                                 "Excel y guardalo como .xlsx (Libro de Excel), "
                                 "luego vuelve a generar las cargas."}), 400

                from openpyxl import Workbook
                wb = Workbook()
                ws = wb.active
                ws.append([str(c) for c in df_src.columns])
                for fila in df_src.itertuples(index=False, name=None):
                    ws.append(["" if (v is None or (isinstance(v, float) and v != v))
                               else v for v in fila])
                log.info("Export: el original no era .xlsx (leido como %s), "
                         "se reconstruyo el libro", usado)

            cabeceras = [(str(c.value).strip() if c.value is not None else "")
                         for c in ws[1]]
            if col_clave and col_clave in cabeceras:
                idx_clave = cabeceras.index(col_clave)
            else:
                idx_clave = None
                for i, h in enumerate(cabeceras):
                    hn = _norm(h)
                    if "SUMINISTRO" in hn or "CLICOD" in hn:
                        idx_clave = i
                        break
                if idx_clave is None:
                    return jsonify({"error": "No se pudo ubicar la columna de "
                                             "suministro en el Excel."}), 400

            ws.insert_cols(1, 3)                      # tecnico | carga | orden
            ws.cell(row=1, column=1, value="tecnico")
            ws.cell(row=1, column=2, value="carga")
            ws.cell(row=1, column=3, value="orden")
            col_tipo = ws.max_column + 1
            if incluir_tipo:
                ws.cell(row=1, column=col_tipo, value="tipo")

            sin_asignar = 0
            for fila in range(2, ws.max_row + 1):
                v = ws.cell(row=fila, column=idx_clave + 4).value   # +3 insertadas, +1 base
                clave = "" if v is None else str(v).strip()
                dato = asignacion.get(clave)
                if dato:
                    ws.cell(row=fila, column=2, value=dato.get("carga"))
                    ws.cell(row=fila, column=3, value=dato.get("orden"))
                    if incluir_tipo:
                        ws.cell(row=fila, column=col_tipo, value=dato.get("tipo") or "AGUA")
                else:
                    sin_asignar += 1
                    if incluir_tipo:
                        ws.cell(row=fila, column=col_tipo, value="")

            # --- Ordenar el Excel por carga y luego por orden -----------------
            # El archivo original viene en el orden que lo exporto el sistema
            # comercial. Para el supervisor no sirve: necesita carga 1 completa
            # (orden 1..n), luego carga 2, y asi. Se reordenan las filas
            # llevandose el formato de cada celda.
            ordenado = _ordenar_filas_por_carga(ws)

            salida = io.BytesIO()
            wb.save(salida)
            salida.seek(0)
            nombre = "ruta_%s.xlsx" % pd.Timestamp.now().strftime("%Y%m%d_%H%M")
            log.info("Excel de ruta exportado: %d filas sin asignacion | formato "
                     "original %s | filas %s", sin_asignar,
                     "conservado" if formato_original else "reconstruido",
                     "ordenadas por carga/orden" if ordenado
                     else "NO reordenadas (la hoja tiene celdas combinadas)")
            return send_file(salida, as_attachment=True, download_name=nombre,
                             mimetype="application/vnd.openxmlformats-officedocument."
                                      "spreadsheetml.sheet")

        except Exception:
            log.error("Error exportando ruta:\n%s", traceback.format_exc())
            return jsonify({"error": "No se pudo generar el Excel de ruta."}), 500

    @app.route("/api/exportar_coordenadas_catastro", methods=["POST"])
    def exportar_coordenadas_catastro():
        """
        Entrega la lista de coordenadas observadas durante el ruteo, para
        pasarsela al area que mantiene catastro. El ruteo del dia se arregla
        solo, pero mientras nadie corrija la base el problema vuelve en la
        siguiente orden de trabajo: este Excel es el que corta el ciclo.
        """
        try:
            from openpyxl import Workbook
            from openpyxl.styles import Font, PatternFill, Alignment

            try:
                filas = json.loads(request.form.get("coordenadas") or "[]")
            except ValueError:
                return jsonify({"error": "La lista enviada no es valida."}), 400
            if not isinstance(filas, list) or not filas:
                return jsonify({"error": "No hay coordenadas observadas que "
                                         "exportar."}), 400

            ETIQUETA = {
                "corregida": "CORREGIDA AUTOMATICAMENTE (ejes invertidos)",
                "reemplazada": "REEMPLAZADA POR LA DIRECCION",
                "sin_reemplazo": "SIN UBICACION: REVISAR EN CAMPO",
                "descartada": "DESCARTADA",
            }
            ETIQUETA.update(_ETIQ_DIR)
            CABECERA = ["SUMINISTRO", "LOCALIDAD", "DIRECCION EN EL EXCEL",
                        "LON REGISTRADA", "LAT REGISTRADA",
                        "LON PROPUESTA", "LAT PROPUESTA",
                        "QUE SE HIZO", "POR QUE"]

            wb = Workbook()
            ws = wb.active
            ws.title = "Coordenadas a revisar"
            ws.append(CABECERA)
            cab_fill = PatternFill("solid", fgColor="1E293B")
            for c in ws[1]:
                c.font = Font(bold=True, color="FFFFFF", size=10)
                c.fill = cab_fill
                c.alignment = Alignment(horizontal="center", vertical="center")
            ws.freeze_panes = "A2"

            rojo = PatternFill("solid", fgColor="FEE2E2")
            verde = PatternFill("solid", fgColor="DCFCE7")
            for f in filas:
                if not isinstance(f, dict):
                    continue
                estado = str(f.get("estado") or "descartada")
                ws.append([
                    str(f.get("suministro") or ""),
                    str(f.get("localidad") or ""),
                    str(f.get("direccion") or ""),
                    f.get("lon_registrada"), f.get("lat_registrada"),
                    f.get("lon_corregida"), f.get("lat_corregida"),
                    ETIQUETA.get(estado, estado),
                    str(f.get("motivo") or ""),
                ])
                relleno = rojo if estado in ({"sin_reemplazo"} | _DIR_ROJOS) else (
                    verde if estado in ({"corregida", "reemplazada"} | _DIR_VERDES) else None)
                if relleno:
                    for c in ws[ws.max_row]:
                        c.fill = relleno

            for col, ancho in zip("ABCDEFGHI", (16, 22, 46, 15, 15, 15, 15, 34, 62)):
                ws.column_dimensions[col].width = ancho
            for fila in ws.iter_rows(min_row=2, min_col=4, max_col=7):
                for c in fila:
                    c.number_format = "0.000000"

            salida = io.BytesIO()
            wb.save(salida)
            salida.seek(0)
            nombre = ("coordenadas_catastro_%s.xlsx"
                      % pd.Timestamp.now().strftime("%Y%m%d_%H%M"))
            log.info("Excel de coordenadas observadas: %d filas", len(filas))
            return send_file(salida, as_attachment=True, download_name=nombre,
                             mimetype="application/vnd.openxmlformats-officedocument."
                                      "spreadsheetml.sheet")

        except Exception:
            log.error("Error exportando coordenadas:\n%s", traceback.format_exc())
            return jsonify({"error": "No se pudo generar el Excel de "
                                     "coordenadas."}), 500

    # -------------------------------------------------------------------------
    #  G) BUSCADOR POR SUMINISTRO: ubicacion, datos de catastro y fotos
    # -------------------------------------------------------------------------
    @app.route("/api/rutas/consulta_suministro", methods=["POST"])
    @requiere_login
    def consulta_suministro():
        """Body: {"suministro": "..."} -> ubicaciones, datos y visitas con fotos."""
        try:
            datos = request.get_json(silent=True) or {}
            s = str(datos.get("suministro") or "").strip()
            if not re.fullmatch(r"\d{4,15}", s):
                return jsonify({"success": False,
                                "error": "Escribe un número de suministro (solo dígitos)."}), 400
            variantes = _variantes_suministro(s)
            puntos, ficha = _ubicacion_suministro(variantes, conf, CoordenadasCatastro,
                                                  DataCatastroV2)
            visitas, error_fotos = _fotos_suministro(variantes, conf)
            return jsonify({"success": True, "suministro": s, "ubicaciones": puntos,
                            "datos": ficha, "visitas": visitas,
                            "error_fotos": error_fotos}), 200
        except Exception:
            db.session.rollback()
            log.error("Error en la consulta por suministro:\n%s", traceback.format_exc())
            return jsonify({"success": False,
                            "error": "No se pudo consultar el suministro."}), 500

    # -------------------------------------------------------------------------
    #  G2) APP MOVIL - MODULO "RUTAS": la misma busqueda por suministro, desde el celular
    #      La app no guarda la cookie de sesion de la web, asi que entra con un pase
    #      firmado (token) que pide con su usuario y clave al iniciar sesion.
    #      El pase vence a las RUTAS_MOVIL_HORAS y deja de valer si cambia la clave.
    # -------------------------------------------------------------------------
    import hashlib as _hl
    from itsdangerous import URLSafeTimedSerializer as _Firmador, BadSignature as _FirmaMala
    _firmador_movil = _Firmador(app.secret_key, salt="techdito-rutas-movil")
    _busquedas_movil = {}          # id_usuario -> [instantes] (limite por hora)

    def _huella_clave(u):
        return _hl.sha1(str(u.contraseña or "").encode("utf-8")).hexdigest()[:12]

    def _usuario_movil():
        cab = request.headers.get("Authorization") or ""
        token = cab[7:].strip() if cab[:7].lower() == "bearer " else ""
        if not token:
            return None
        try:
            datos = _firmador_movil.loads(token, max_age=int(conf["RUTAS_MOVIL_HORAS"]) * 3600)
        except _FirmaMala:
            return None
        try:
            u = Usuario.query.get(int(datos.get("u")))
        except Exception:
            db.session.rollback()
            return None
        if u is None or datos.get("h") != _huella_clave(u):
            return None
        return u

    @app.route("/api/movil/rutas/sesion", methods=["POST"])
    def rutas_movil_sesion():
        """Body: {"user", "password"} -> {"token"} para usar el modulo Rutas de la app."""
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
            token = _firmador_movil.dumps({"u": u.id_usuario, "h": _huella_clave(u)})
            log.info("[RUTAS MOVIL] pase entregado a %s (id %s)", u.user, u.id_usuario)
            return jsonify({"success": True, "token": token, "user_id": u.id_usuario,
                            "horas": int(conf["RUTAS_MOVIL_HORAS"])}), 200
        except Exception:
            db.session.rollback()
            log.error("Error entregando el pase de Rutas a la app:\n%s", traceback.format_exc())
            return jsonify({"success": False, "error": "No se pudo iniciar Rutas."}), 500

    @app.route("/api/movil/rutas/consulta", methods=["POST"])
    def rutas_movil_consulta():
        """Header 'Authorization: Bearer <token>'; body {"suministro"} -> igual que la web."""
        usuario = _usuario_movil()
        if usuario is None:
            return jsonify({"success": False, "sesion": False,
                            "error": "Tu acceso a Rutas venció. Confirma tu contraseña."}), 401
        ahora = time.time()
        marcas = [t for t in _busquedas_movil.get(usuario.id_usuario, []) if ahora - t < 3600]
        if len(marcas) >= int(conf["RUTAS_MOVIL_MAX_HORA"]):
            return jsonify({"success": False,
                            "error": "Hiciste demasiadas búsquedas en la última hora. "
                                     "Espera unos minutos."}), 429
        marcas.append(ahora)
        _busquedas_movil[usuario.id_usuario] = marcas
        try:
            datos = request.get_json(silent=True) or {}
            s = str(datos.get("suministro") or "").strip()
            if not re.fullmatch(r"\d{4,15}", s):
                return jsonify({"success": False,
                                "error": "Escribe un número de suministro (solo dígitos)."}), 400
            variantes = _variantes_suministro(s)
            puntos, ficha = _ubicacion_suministro(variantes, conf, CoordenadasCatastro,
                                                  DataCatastroV2)
            visitas, error_fotos = _fotos_suministro(variantes, conf)
            log.info("[RUTAS MOVIL] %s (id %s) consultó el suministro %s",
                     usuario.user, usuario.id_usuario, s)
            return jsonify({"success": True, "suministro": s, "ubicaciones": puntos,
                            "datos": ficha, "visitas": visitas,
                            "error_fotos": error_fotos}), 200
        except Exception:
            db.session.rollback()
            log.error("Error en la consulta por suministro (app):\n%s", traceback.format_exc())
            return jsonify({"success": False,
                            "error": "No se pudo consultar el suministro."}), 500

    # -------------------------------------------------------------------------
    #  H) UNA FOTO DEL HISTORIAL, SERVIDA DESDE AQUI (para descargarla o compartirla)
    #     El servidor de fotos es de otro dominio: el navegador no deja descargarla
    #     con su nombre ni pasarla a WhatsApp si no viene de este mismo servidor.
    # -------------------------------------------------------------------------
    @app.route("/api/rutas/foto", methods=["GET"])
    @requiere_login
    def foto_de_consulta():
        import requests as _rq
        u = (request.args.get("u") or "").strip()
        base = conf["FOTOS_URL_BASE"].rstrip("/") + "/"
        # solo fotos del servidor de fotos (nada de pedir otras direcciones)
        if (not u.startswith(base) or len(u) > 700 or ".." in u or "\\" in u
                or "@" in u[len(base):]):
            return jsonify({"success": False, "error": "Foto no permitida."}), 400
        nombre = re.sub(r"[^\w.\-]+", "_", (request.args.get("n") or u.rsplit("/", 1)[-1]))[:120]
        if not re.search(r"\.(jpe?g|png)$", nombre, re.I):
            nombre += ".jpg"
        try:
            r = _rq.get(u, timeout=20, allow_redirects=False)
        except Exception:
            return jsonify({"success": False,
                            "error": "No se pudo traer la foto del servidor de fotos."}), 502
        tipo = (r.headers.get("Content-Type") or "image/jpeg").split(";")[0].strip()
        if r.status_code != 200 or not tipo.startswith("image/"):
            return jsonify({"success": False, "error": "El servidor de fotos no tiene esa foto."}), 404
        if len(r.content) > 25 * 1024 * 1024:
            return jsonify({"success": False, "error": "La foto es demasiado grande."}), 413
        resp = send_file(io.BytesIO(r.content), mimetype=tipo, as_attachment=True,
                         download_name=nombre)
        resp.headers["Cache-Control"] = "private, max-age=86400"
        return resp

    # -------------------------------------------------------------------------
    #  F) PUNTO DEL GIS DE SEDALIB PARA UN SUMINISTRO (boton del mapa)
    # -------------------------------------------------------------------------
    @app.route("/api/rutas/gis_sedalib", methods=["POST"])
    @requiere_login
    def ubicar_en_gis_sedalib():
        """Body: {"suministro": "..."} -> {"lat", "lon"} del centro de su lote."""
        try:
            datos = request.get_json(silent=True) or {}
            s = str(datos.get("suministro") or "").strip()
            if not s.isdigit():
                return jsonify({"success": False, "error": "Suministro no valido."}), 400
            if not _gis.disponible():
                return jsonify({"success": False, "error": _gis.motivo_no_disponible()}), 503
            puntos, info = _puntos_gis_sedalib([s], conf, forzar=True)
            p = puntos.get(s)
            if not p:
                if info.get("error"):
                    return jsonify({"success": False, "error": "No se pudo consultar el plano "
                                    "de lotes: %s" % info["error"]}), 502
                return jsonify({"success": False, "error": "El plano de lotes no tiene "
                                "ubicado el suministro %s." % s}), 404
            return jsonify({"success": True, "suministro": s, "lon": p[0], "lat": p[1]}), 200
        except Exception:
            db.session.rollback()
            log.error("Error consultando el GIS de Sedalib:\n%s", traceback.format_exc())
            return jsonify({"success": False,
                            "error": "No se pudo consultar el plano de lotes."}), 500

    # -------------------------------------------------------------------------
    #  E) UBICACION FIJADA A MANO (el supervisor arrastra el punto en el mapa)
    # -------------------------------------------------------------------------
    @app.route("/api/rutas/coordenada_manual", methods=["POST"])
    @requiere_login
    def guardar_coordenada_manual():
        """
        Body JSON:
          {"accion": "guardar", "suministro": "...", "lat": -8.1, "lon": -79.0,
           "lat_anterior": ..., "lon_anterior": ..., "origen_anterior": "...",
           "direccion": "...", "localidad": "..."}
          {"accion": "eliminar", "suministro": "..."}   (para "Deshacer")
        La ubicacion guardada manda sobre catastro en los siguientes ruteos.
        """
        try:
            datos = request.get_json(silent=True) or {}
            suministro = str(datos.get("suministro") or "").strip()
            accion = str(datos.get("accion") or "guardar").strip().lower()
            if not suministro or len(suministro) > 50:
                return jsonify({"success": False, "error": "Suministro no valido."}), 400
            if not _asegurar_tabla_manual():
                return jsonify({"success": False,
                                "error": "No se pudo preparar la tabla de ubicaciones."}), 500

            registro = CoordenadaManual.query.get(suministro)
            if accion == "eliminar":
                if registro:
                    db.session.delete(registro)
                    registrar_bitacora("ELIMINAR", "COORDENADA_MANUAL", suministro,
                                       "Quito la ubicacion fijada a mano de %s" % suministro)
                db.session.commit()
                return jsonify({"success": True, "suministro": suministro,
                                "eliminada": bool(registro)}), 200

            lat, lon = _num(datos.get("lat")), _num(datos.get("lon"))
            if lat is None or lon is None or not (-20 <= lat <= 0 and -83 <= lon <= -68):
                return jsonify({"success": False,
                                "error": "La ubicacion cae fuera de Peru."}), 400

            if registro is None:
                registro = CoordenadaManual(suministro=suministro)
                db.session.add(registro)
            registro.lat, registro.lon = lat, lon
            registro.lat_anterior = _num(datos.get("lat_anterior"))
            registro.lon_anterior = _num(datos.get("lon_anterior"))
            registro.origen_anterior = (str(datos.get("origen_anterior") or "")[:60]) or None
            registro.direccion = (str(datos.get("direccion") or "")[:300]) or None
            registro.localidad = (str(datos.get("localidad") or "")[:100]) or None
            usuario = obtener_usuario_actual() or {}
            registro.id_usuario = usuario.get("id_usuario")
            registro.usuario = (str(usuario.get("nombre") or usuario.get("login") or "")[:150]) or None
            registro.fecha = datetime.now(LIMA_TZ).replace(tzinfo=None)

            antes = ("%.6f, %.6f" % (registro.lat_anterior, registro.lon_anterior)
                     if registro.lat_anterior is not None and registro.lon_anterior is not None
                     else "sin coordenada")
            registrar_bitacora("EDITAR", "COORDENADA_MANUAL", suministro,
                               "Ubico %s en %.6f, %.6f (antes: %s)" % (suministro, lat, lon, antes))
            db.session.commit()
            return jsonify({"success": True, "suministro": suministro,
                            "lat": lat, "lon": lon}), 200

        except Exception:
            db.session.rollback()
            log.error("Error guardando coordenada manual:\n%s", traceback.format_exc())
            return jsonify({"success": False,
                            "error": "No se pudo guardar la ubicacion."}), 500

    return (generar_rutas, generar_rutas_masivas,
            recalcular_cargas, exportar_rutas_masivas,
            exportar_coordenadas_catastro)


# =============================================================================
#  AUXILIARES DE RESPUESTA
# =============================================================================
def _recomponer_carga(carga_in, cfg):
    """
    Recalcula una carga que el supervisor edito moviendo franjas.
    Reordena (franja cronologica -> vecino mas cercano -> 2-opt), vuelve a
    simular el reloj y devuelve el objeto de carga con horas, km y alertas
    actualizados. Los predios sin coordenada se mantienen al final.
    """
    entrada = carga_in.get("registros") or []
    ruteables, sin_ubic = [], []
    for r in entrada:
        lat, lon = r.get("lat"), r.get("lon")
        if r.get("sin_ubicacion") or lat is None or lon is None:
            sin_ubic.append(r)
            continue
        try:
            lat, lon = float(lat), float(lon)
        except (TypeError, ValueError):
            sin_ubic.append(r)
            continue
        f = _parse_franja(r.get("franja_horaria"), cfg)
        if not f:
            f = (cfg["JORNADA_INICIO"], cfg["JORNADA_FIN"],
                 r.get("franja_horaria") or "Jornada Completa")
        ux, uy, _lo, _la = _a_metros_y_grados(np.array([lon]), np.array([lat]))
        ruteables.append({
            "math_x": float(ux[0]), "math_y": float(uy[0]),
            "lat": lat, "lon": lon,
            "__franja__": (f[0], f[1]), "__f_txt__": f[2],
            "__loc__": r.get("localidad", "") or "",
            "__reg__": r,
        })

    # --- secuencia: franjas en orden, y dentro de cada una vecino mas cercano
    secuencia, ancla = [], None
    for f in sorted({p["__franja__"] for p in ruteables}):
        pend = [p for p in ruteables if p["__franja__"] == f]
        tramo = []
        pos = ancla
        while pend:
            if pos is None:
                i = max(range(len(pend)), key=lambda k: pend[k]["math_y"])
            else:
                i = min(range(len(pend)), key=lambda k: _dist(pos, pend[k]))
            pos = pend.pop(i)
            tramo.append(pos)
        tramo = _dos_opt(tramo, ancla)
        secuencia.extend(tramo)
        ancla = tramo[-1] if tramo else ancla

    ok, medidos, km = _medir(secuencia, cfg) if secuencia else (True, [], 0.0)

    registros, localidades, franjas_map = [], [], {}
    for i, it in enumerate(medidos, start=1):
        base = dict(it["__reg__"])
        base["orden"] = i
        base["hora_estimada"] = _hhmm(it["__llegada__"])
        base["minuto_estimado"] = int(round(it["__llegada__"]))
        base["km_desde_anterior"] = round(float(it.get("__km_prev__", 0.0)), 2)
        registros.append(base)
        loc = it["__loc__"]
        if loc and loc not in localidades:
            localidades.append(loc)
        ftxt = it["__f_txt__"]
        if ftxt not in franjas_map:
            franjas_map[ftxt] = {"franja": ftxt, "cantidad": 0,
                                 "inicio_min": it["__franja__"][0],
                                 "fin_min": it["__franja__"][1]}
        franjas_map[ftxt]["cantidad"] += 1

    for r in sin_ubic:
        base = dict(r)
        base["orden"] = len(registros) + 1
        base["hora_estimada"] = ""
        base["minuto_estimado"] = None
        base["km_desde_anterior"] = 0.0
        base["sin_ubicacion"] = True
        registros.append(base)
        loc = r.get("localidad", "")
        if loc and loc not in localidades:
            localidades.append(loc)

    alertas = []
    if medidos:
        ini = float(medidos[0]["__llegada__"])
        fin = float(medidos[-1]["__fin__"])
    else:
        ini = fin = float(cfg["JORNADA_INICIO"])
        alertas.append("Carga sin predios ubicables")

    if not ok:
        alertas.append("No alcanza el tiempo: algun predio se sale de su franja")
    for f in franjas_map.values():
        tope = _tope_franja((f["inicio_min"], f["fin_min"]), cfg)
        if f["cantidad"] > tope:
            alertas.append("%s tiene %d predios (maximo operativo %d)"
                           % (f["franja"], f["cantidad"], tope))
    if len(registros) > cfg["TOPE_DIARIO"]:
        alertas.append("Supera el tope diario de %d registros" % cfg["TOPE_DIARIO"])
    if fin > cfg["JORNADA_PREFERIDA_FIN"] and medidos and \
            medidos[-1]["__franja__"][0] < cfg["JORNADA_PREFERIDA_FIN"]:
        alertas.append("Se extiende hasta %s" % _hhmm(fin))
    if len(localidades) > 1:
        mezcla = _evaluar_mezcla(registros, cfg)
        if mezcla:
            etiqueta = {"aviso": "Mezcla aprobada",
                        "riesgo": "Mezcla lejana aprobada",
                        "inviable": "MEZCLA INVIABLE aprobada"}[mezcla["nivel"]]
            alertas.append("%s: %s" % (etiqueta, mezcla["mensaje"]))
        else:
            alertas.append("Conurbacion: %s" % " + ".join(localidades))
            peor = 0.0
            pts = []
            for r in registros:
                lat, lon = r.get("lat"), r.get("lon")
                if lat is None or lon is None:
                    continue
                ux, uy, _a, _b = _a_metros_y_grados(np.array([float(lon)]),
                                                    np.array([float(lat)]))
                pts.append((r.get("localidad", ""), float(ux[0]), float(uy[0])))
            for i in range(len(pts)):
                for j in range(i + 1, len(pts)):
                    if pts[i][0] == pts[j][0]:
                        continue
                    peor = max(peor, math.hypot(pts[i][1] - pts[j][1],
                                                pts[i][2] - pts[j][2]))
            if peor > cfg["RADIO_CONURBACION_M"]:
                alertas.append("Predios de distritos distintos separados hasta "
                               "%.1f km (lo recomendado son %.1f km)"
                               % (peor / 1000.0, cfg["RADIO_CONURBACION_M"] / 1000.0))
    if any(r.get("sin_ubicacion") for r in registros):
        alertas.append("Incluye predios sin coordenada (ubicar por direccion)")

    alertas.extend(_alertas_direccion(registros))
    return {
        "id": carga_in.get("id", 0),
        "fecha": carga_in.get("fecha", ""),
        "fecha_iso": carga_in.get("fecha_iso", "9999-12-31"),
        "localidad": carga_in.get("localidad", localidades[0] if localidades else ""),
        "zona": " + ".join(localidades[:2]) + ("..." if len(localidades) > 2 else ""),
        "hora": "%s - %s" % (_hhmm(ini), _hhmm(fin)),
        "hora_inicio": _hhmm(ini), "hora_fin": _hhmm(fin),
        "minuto_inicio": int(round(ini)),
        "duracion_min": int(round(fin - ini)),
        "km_total": round(float(km), 2),
        "cantidad": len(registros),
        "franjas": sorted(franjas_map.values(),
                          key=lambda f: (f["inicio_min"], f["franja"])),
        "alertas": alertas,
        "registros": registros,
    }


def _evaluar_mezcla(registros, cfg):
    """
    Mide lo que REALMENTE cuesta juntar localidades distintas en una carga.
    La regla no es el nombre de la localidad sino la distancia: Moche y
    Salaverry estan a ~10 km y se hacen en una jornada; Chepen y Salaverry
    estan a ~126 km y no se hacen ni con todo el dia. Por eso esto no prohibe:
    devuelve el costo en km y minutos para que el supervisor decida.

    Devuelve None si no hay nada que consultar, o un dict con:
      nivel  -> 'aviso'    : distancia razonable, cabe en la jornada
                'riesgo'   : lejos, se come buena parte del dia
                'inviable' : el puro traslado no entra en la jornada
      km, minutos_ida, localidades, mensaje
    """
    grupos = {}
    for r in registros:
        loc = r.get("localidad") or ""
        lat, lon = r.get("lat"), r.get("lon")
        if not loc or lat is None or lon is None:
            continue
        try:
            lat, lon = float(lat), float(lon)
        except (TypeError, ValueError):
            continue
        ux, uy, _a, _b = _a_metros_y_grados(np.array([lon]), np.array([lat]))
        grupos.setdefault(loc, []).append((float(ux[0]), float(uy[0])))

    if len(grupos) < 2:
        return None

    centros = {k: (sum(p[0] for p in v) / len(v), sum(p[1] for p in v) / len(v))
               for k, v in grupos.items()}
    peor = None
    nombres = sorted(centros)
    for i in range(len(nombres)):
        for j in range(i + 1, len(nombres)):
            a, b = nombres[i], nombres[j]
            d = math.hypot(centros[a][0] - centros[b][0],
                           centros[a][1] - centros[b][1])
            if peor is None or d > peor[0]:
                peor = (d, a, b)

    metros, la, lb = peor
    # Trujillo metropolitano es una sola mancha urbana: mezclar sus distritos
    # es lo normal y no se consulta nunca, para no preguntar lo mismo en cada
    # recalculo. La distancia interna se reporta como alerta, no como consulta.
    if all(l in CONURBACION for l in grupos):
        return None

    minutos = _min_traslado(metros, cfg)
    jornada = cfg["JORNADA_FIN"] - cfg["JORNADA_INICIO"]
    km = metros / 1000.0 * cfg["FACTOR_RUTA"]

    if (minutos * 2) > jornada * 0.5:
        nivel = "inviable"
        mensaje = ("%s y %s estan a %.0f km de ruta: solo el traslado son %.1f h "
                   "de ida (%.1f h ida y vuelta) y la jornada es de %.0f h. "
                   "Esta carga no se puede ejecutar en un dia."
                   % (la, lb, km, minutos / 60.0, minutos * 2 / 60.0, jornada / 60.0))
    elif metros > cfg["RADIO_MEZCLA_ACEPTABLE_M"]:
        nivel = "riesgo"
        mensaje = ("%s y %s estan a %.0f km: son %.0f min de traslado entre zonas, "
                   "buena parte de la jornada se va en el camino."
                   % (la, lb, km, minutos))
    else:
        nivel = "aviso"
        mensaje = ("%s y %s estan a %.0f km: son unos %.0f min de traslado entre "
                   "las dos zonas. Es factible en una jornada."
                   % (la, lb, km, minutos))

    return {"nivel": nivel, "km": round(km, 1), "minutos_ida": int(round(minutos)),
            "localidades": nombres, "mensaje": mensaje}


def _adjuntar_sin_coordenada(cargas_json, sin_coords, cols, conf, col_hor=None):
    """
    Un predio sin coordenada no se puede rutear, pero IGUAL hay que ejecutarlo.
    En vez de dejarlo fuera se engancha al final de la carga de su misma
    localidad y fecha (la que tenga menos registros), marcado 'sin ubicacion'
    para que el tecnico lo ubique por direccion. Si no existe ninguna carga de
    esa localidad ese dia, se crea una carga aparte solo con estos predios.
    Devuelve cuantos se engancharon.
    """
    if sin_coords is None or sin_coords.empty:
        return 0
    col_sum, col_dis, col_urb, col_via, col_num, _h = cols

    indice = {}
    for c in cargas_json:
        indice.setdefault((c["fecha_iso"], c["localidad"]), []).append(c)

    adjuntados = 0
    for _, fila in sin_coords.iterrows():
        loc = fila.get("__loc__", "SIN LOCALIDAD")
        bloque = fila.get("__bloque__", loc)
        fecha_iso = str(fila.get("__fecha_iso__", "9999-12-31"))
        fecha_txt = str(fila.get("__fecha_txt__", "Sin Fecha"))

        candidatas = indice.get((fecha_iso, bloque))
        if candidatas:
            destino = min(candidatas, key=lambda c: c["cantidad"])
        else:
            destino = {
                "id": 0, "fecha": fecha_txt, "fecha_iso": fecha_iso,
                "localidad": bloque, "zona": loc,
                "hora": "Sin ubicacion", "hora_inicio": "", "hora_fin": "",
                "minuto_inicio": conf["JORNADA_FIN"], "duracion_min": 0,
                "km_total": 0.0, "cantidad": 0, "franjas": [],
                "alertas": ["Predios sin coordenada: ubicar por direccion"],
                "registros": [],
            }
            cargas_json.append(destino)
            indice.setdefault((fecha_iso, bloque), []).append(destino)

        via = str(fila.get(col_via, "") or "").strip() if col_via else ""
        num = str(fila.get(col_num, "") or "").strip() if col_num else ""
        urb = str(fila.get(col_urb, "") or "").strip() if col_urb else ""
        dis = str(fila.get(col_dis, "") or "").strip() if col_dis else ""
        franja = ""
        if col_hor:
            franja = str(fila.get(col_hor, "") or "").strip()
            if franja.lower() == "nan":
                franja = ""

        destino["registros"].append({
            "orden": len(destino["registros"]) + 1,
            "suministro": str(fila.get(col_sum, "")),
            "distrito": "" if dis.lower() == "nan" else dis,
            "urbanizacion": "" if urb.lower() == "nan" else urb,
            "via": _via_mostrada(fila, "" if via.lower() == "nan" else via),
            "numero": _numero_mostrado(fila, "" if num.lower() in ("nan", "s/n") else num,
                                       _via_mostrada(fila, "" if via.lower() == "nan" else via)),
            "localidad": loc,
            "lat": None, "lon": None, "coord_x": None, "coord_y": None,
            "origen_coord": "sin coordenada",
            "tipo_servicio": "",
            "franja_horaria": franja,
            "hora_estimada": "",
            "minuto_estimado": None,
            "km_desde_anterior": 0.0,
            "sin_ubicacion": True,
        })
        destino["cantidad"] = len(destino["registros"])
        aviso = "Incluye predios sin coordenada (ubicar por direccion)"
        if aviso not in destino["alertas"]:
            destino["alertas"].append(aviso)
        adjuntados += 1
    return adjuntados


def _marcar_exceso_personal(cargas_json, tecnicos_dia):
    """Numera y avisa cuales cargas del dia pasan del personal disponible."""
    contador = {}
    for c in cargas_json:
        f = c["fecha_iso"]
        contador[f] = contador.get(f, 0) + 1
        c["indice_dia"] = contador[f]
        if contador[f] > tecnicos_dia:
            c["excede_personal"] = True
            c["alertas"].append(
                "Carga %d del dia: excede los %d tecnicos disponibles"
                % (contador[f], tecnicos_dia))
        else:
            c["excede_personal"] = False


def _ordenar_filas_por_carga(ws):
    """
    Reordena las filas de datos por (carga, orden), llevandose el valor Y el
    formato de cada celda. Las filas sin carga quedan al final.
    Devuelve False sin tocar nada si la hoja tiene celdas combinadas en el area
    de datos (moverlas romperia el archivo).
    """
    if ws.max_row < 3:
        return True
    for rango in list(ws.merged_cells.ranges):
        if rango.max_row > 1:
            return False

    ancho = ws.max_column
    filas = []
    for fila in range(2, ws.max_row + 1):
        celdas = [ws.cell(row=fila, column=col) for col in range(1, ancho + 1)]
        carga = celdas[1].value
        orden = celdas[2].value
        try:
            k_carga = int(carga)
        except (TypeError, ValueError):
            k_carga = 10 ** 9          # sin asignar -> al final
        try:
            k_orden = int(orden)
        except (TypeError, ValueError):
            k_orden = 10 ** 9
        dim = ws.row_dimensions.get(fila)
        filas.append({
            "clave": (k_carga, k_orden, fila),
            "valores": [c.value for c in celdas],
            "estilos": [c._style for c in celdas],
            "alto": getattr(dim, "height", None) if dim is not None else None,
        })

    filas.sort(key=lambda f: f["clave"])

    for i, datos in enumerate(filas):
        fila = 2 + i
        for col in range(1, ancho + 1):
            celda = ws.cell(row=fila, column=col)
            celda.value = datos["valores"][col - 1]
            celda._style = datos["estilos"][col - 1]
        if datos["alto"] is not None:
            ws.row_dimensions[fila].height = datos["alto"]
    return True


def _fila_no_programada(sobrantes, fecha_txt, fecha_iso, cols):
    col_sum, col_dis, _u, col_via, col_num, _h = cols
    salida = []
    for p in sobrantes:
        salida.append({
            "suministro": str(p.get(col_sum, "")),
            "fecha": str(fecha_txt),
            "fecha_iso": str(fecha_iso),
            "localidad": p.get("__loc__", ""),
            "franja_horaria": p.get("__f_txt__", ""),
            "distrito": str(p.get(col_dis, "") or "") if col_dis else "",
            "via": str(p.get(col_via, "") or "") if col_via else "",
            "numero": str(p.get(col_num, "") or "") if col_num else "",
            "motivo": p.get("__motivo__", "no alcanza el personal disponible"),
        })
    return salida


def _respuesta(datos, cargas_json, no_programados, plan_personal, resumen_bloques, extra):
    return {
        "status": "success",
        "config": extra,
        "resumen": {
            "total_excel": datos["total_original"],
            "duplicados_eliminados": datos["duplicados"],
            "con_coordenada": int(len(datos["df_val"])),
            "sin_coordenadas": int(len(datos["sin_coords"])),
            "geocodificados": datos["geocodificados"],
            "total_cargas_generadas": len(cargas_json),
            "programados": sum(c["cantidad"] for c in cargas_json),
            "no_programados": len(no_programados),
            "cargas_por_localidad": resumen_bloques,
            "suministros_sin_coordenada": datos["lista_sin_coords"],
            "auditoria_coordenadas": datos.get("auditoria_coords") or {},
            "absorcion_localidades": datos.get("absorcion") or {},
            "validacion_direcciones": datos.get("validacion_dir") or {},
            "gis_sedalib": datos.get("gis_sedalib") or {},
        },
        "plan_personal": plan_personal,
        "no_programados": no_programados,
        "coordenadas_observadas": datos.get("detalle_coords") or [],
        "rutas": cargas_json,
    }


def _detectar(columnas, patrones, excluir=None):
    """Detecta una columna por prioridad de patron; 'excluir' descarta falsos
    positivos (p.ej. que 'HORA' matchee 'FECHA_HORA')."""
    excluir = [e.upper() for e in (excluir or [])]
    for pat in patrones:
        for c in columnas:
            cu = _norm(c)
            if any(e in cu for e in excluir):
                continue
            if pat in cu:
                return c
    return None


# =============================================================================
#  VALIDACION DIRECCION <-> COORDENADA  (funciones que faltaban)
# =============================================================================
def _geocodificar_para_validacion(conf):
    """Adapta _geocodificar (con su cache) al formato que pide el validador:
    lista de textos -> {texto: (lon, lat) | None}."""
    def geo(textos):
        dirs = {t: _direccion_para_buscar(t) for t in textos}
        r = _geocodificar(sorted(set(d for d in dirs.values() if d)), conf)
        return {t: (r.get(d) or {}).get("coord") for t, d in dirs.items()}
    return geo


def _recomponer_carga_masiva(carga_in, perfil, cfg):
    """
    Recalcula una carga de actividad masiva (sin franjas) cuando el supervisor
    cambia la ubicacion de un predio. Mismo criterio que el motor masivo:
    vecino mas cercano + 2-opt, tiempo por registro del perfil, sin tope de
    franja ni el tope diario de inspecciones.
    """
    entrada = carga_in.get("registros") or []
    ruteables, sin_ubic = [], []
    for r in entrada:
        lat, lon = _num(r.get("lat")), _num(r.get("lon"))
        if r.get("sin_ubicacion") or lat is None or lon is None:
            sin_ubic.append(r)
            continue
        ux, uy, _a, _b = _a_metros_y_grados(np.array([lon]), np.array([lat]))
        ruteables.append({"math_x": float(ux[0]), "math_y": float(uy[0]), "__reg__": r})

    secuencia, pend, pos = [], list(ruteables), None
    while pend:
        if pos is None:
            i = max(range(len(pend)), key=lambda k: pend[k]["math_y"])
        else:
            i = min(range(len(pend)), key=lambda k: _dist(pos, pend[k]))
        pos = pend.pop(i)
        secuencia.append(pos)
    secuencia = _dos_opt(secuencia, None)

    ini = float(cfg["JORNADA_INICIO"])
    reloj, prev, km = ini, None, 0.0
    registros, localidades = [], []
    for i, it in enumerate(secuencia, start=1):
        d = 0.0
        if prev is not None:
            d = _dist(prev, it)
            reloj += _min_traslado(d, cfg)
        tramo = (d / 1000.0) * cfg["FACTOR_RUTA"]
        km += tramo
        base = dict(it["__reg__"])
        base.update(orden=i, hora_estimada=_hhmm(reloj),
                    minuto_estimado=int(round(reloj)),
                    km_desde_anterior=round(tramo, 2))
        registros.append(base)
        reloj += perfil["min_registro"]
        prev = it
        loc = base.get("localidad") or ""
        if loc and loc not in localidades:
            localidades.append(loc)
    dur = (reloj - ini) if secuencia else 0.0
    fin = ini + dur

    for r in sin_ubic:
        base = dict(r)
        base.update(orden=len(registros) + 1, hora_estimada="", minuto_estimado=None,
                    km_desde_anterior=0.0, sin_ubicacion=True)
        registros.append(base)
        loc = r.get("localidad") or ""
        if loc and loc not in localidades:
            localidades.append(loc)

    alertas = []
    if secuencia and dur < cfg["JORNADA_MASIVA_MIN_H"] * 60:
        alertas.append("Jornada incompleta: %.1f h (minimo deseado %d h)"
                       % (dur / 60.0, cfg["JORNADA_MASIVA_MIN_H"]))
    if dur > cfg["JORNADA_MASIVA_MAX_H"] * 60:
        alertas.append("Jornada larga: %.1f h para %d registros (el limite manda; "
                       "baja el limite si quieres cerrar en %d h)"
                       % (dur / 60.0, len(registros), cfg["JORNADA_MASIVA_MAX_H"]))
    if fin > cfg["JORNADA_FIN"]:
        alertas.append("Cierra %s, pasa el fin de jornada" % _hhmm(fin))
    if len(localidades) > 1:
        alertas.append("Conurbacion: %s" % " + ".join(localidades))
    if sin_ubic:
        alertas.append("Incluye predios sin coordenada (ubicar por direccion)")
    alertas.extend(_alertas_direccion(registros))

    return {
        "id": carga_in.get("id", 0),
        "fecha": carga_in.get("fecha", ""),
        "fecha_iso": carga_in.get("fecha_iso", "9999-12-31"),
        "localidad": carga_in.get("localidad", localidades[0] if localidades else ""),
        "zona": " + ".join(localidades[:2]) + ("..." if len(localidades) > 2 else ""),
        "hora": "%s - %s" % (_hhmm(ini), _hhmm(fin)),
        "hora_inicio": _hhmm(ini),
        "hora_fin": _hhmm(fin),
        "minuto_inicio": int(round(ini)),
        "duracion_min": int(round(dur)),
        "duracion_h": round(dur / 60.0, 2),
        "km_total": round(float(km), 2),
        "cantidad": len(registros),
        "franjas": [],
        "alertas": alertas,
        "registros": registros,
    }

registrar_rutas(app, db, CoordenadasCatastro, DataCatastroV2)

# Sistema unificado de Roles, Permisos y Control de Acceso (ver seguridad.py)
from .seguridad import registrar_seguridad
SEGURIDAD = registrar_seguridad(
    app, db, Usuario, Empleado,
    AuditoriaAcceso=AuditoriaAcceso,
    registrar_evento=registrar_evento,
)

# Monitoreo de operarios: ubicación que manda la app móvil (ver monitoreo.py)
from .monitoreo import registrar_monitoreo
registrar_monitoreo(
    app, db, Usuario,
    validador_permiso=lambda u, accion="ver": SEGURIDAD["tiene_permiso"](
        "monitoreo.gestionar" if accion == "gestionar" else ("monitoreo.ver", "monitoreo.gestionar"),
        usuario=u,
    ),
)

def _evidencia_digitacion_sobretiempo(id_empleado, fecha, hora_prog_salida=None, hora_salida=None):
    """
    Evidencia productiva del módulo de Digitación para respaldar (o alertar)
    la ratificación de sobretiempo en Control de Asistencia.
    Solo aplica a personal que digita (fichas hoy, últimos 30 días o cargo).
    """
    ini_dia = datetime.combine(fecha, datetime.min.time())
    fin_dia = datetime.combine(fecha, datetime.max.time())

    crudas = []
    for r in (db.session.query(Produccion.fecha_ini_dig, Produccion.fecha_fin_dig)
              .filter(Produccion.id_analista == id_empleado,
                      Produccion.fecha_fin_dig.isnot(None),
                      Produccion.fecha_fin_dig >= ini_dia,
                      Produccion.fecha_fin_dig <= fin_dia).all()):
        crudas.append((r[0] or r[1], r[1]))

    for r in (db.session.query(Digitacion.fecha_dig)
              .filter(Digitacion.id_analista == id_empleado,
                      Digitacion.fecha_dig >= ini_dia,
                      Digitacion.fecha_dig <= fin_dia).all()):
        if r[0] is not None:
            crudas.append((r[0], r[0]))

    es_digitador = bool(crudas)
    if not es_digitador:
        emp = Empleado.query.get(id_empleado)
        cargo = str(getattr(emp, "cargo", "") or "").upper()
        if any(k in cargo for k in ("DIGIT", "ANALISTA")):
            es_digitador = True
        else:
            hace_30 = datetime.combine(fecha - timedelta(days=30), datetime.min.time())
            tiene_prod = (db.session.query(Produccion.id_analista)
                          .filter(Produccion.id_analista == id_empleado,
                                  Produccion.fecha_fin_dig.isnot(None),
                                  Produccion.fecha_fin_dig >= hace_30,
                                  Produccion.fecha_fin_dig <= fin_dia).first())
            tiene_dig = None if tiene_prod else (
                db.session.query(Digitacion.id_analista)
                .filter(Digitacion.id_analista == id_empleado,
                        Digitacion.fecha_dig >= hace_30,
                        Digitacion.fecha_dig <= fin_dia).first()
            )
            es_digitador = bool(tiene_prod or tiene_dig)

    if not es_digitador:
        return {"es_digitador": False}

    crudas.sort(key=lambda x: x[1])
    if hora_prog_salida is not None:
        corte_extra = datetime.combine(fecha, hora_prog_salida)
    else:
        corte_extra = datetime.combine(fecha, datetime.strptime("17:30", "%H:%M").time())

    fichas_jornada = [c for c in crudas if c[1] < corte_extra]
    fichas_extra = [c for c in crudas if c[1] >= corte_extra]

    # Minutos muertos dentro de la franja de sobretiempo
    muertos_extra = 0
    for i in range(1, len(fichas_extra)):
        gap = int((fichas_extra[i][0] - fichas_extra[i - 1][1]).total_seconds() // 60)
        if gap > UMBRAL_PAUSA_DIG_MIN:
            muertos_extra += gap

    # Si hubo hueco grande entre el inicio de hora extra y la primera ficha extra
    if fichas_extra:
        ref_inicio_extra = max(corte_extra, fichas_jornada[-1][1]) if fichas_jornada else corte_extra
        gap_ini = int((fichas_extra[0][0] - ref_inicio_extra).total_seconds() // 60)
        if gap_ini > UMBRAL_PAUSA_DIG_MIN:
            muertos_extra += gap_ini
        # Si marcó salida mucho después de su última ficha extra
        if hora_salida is not None:
            gap_fin = int((hora_salida - fichas_extra[-1][1]).total_seconds() // 60)
            if gap_fin > UMBRAL_PAUSA_DIG_MIN:
                muertos_extra += gap_fin
    elif hora_salida is not None and hora_salida > corte_extra:
        muertos_extra = max(int((hora_salida - corte_extra).total_seconds() // 60), 0)

    # Ritmo normal vs ritmo en hora extra
    ritmo_jornada = None
    if len(fichas_jornada) >= 2:
        span_j = int((fichas_jornada[-1][1] - fichas_jornada[0][0]).total_seconds() // 60)
        pausas_j = 0
        for i in range(1, len(fichas_jornada)):
            g = int((fichas_jornada[i][0] - fichas_jornada[i - 1][1]).total_seconds() // 60)
            if g > UMBRAL_PAUSA_DIG_MIN:
                pausas_j += g
        ef_j = max(span_j - pausas_j, 0)
        if ef_j >= 15:
            ritmo_jornada = round(len(fichas_jornada) / (ef_j / 60.0), 1)

    fin_ref = hora_salida if (hora_salida and hora_salida > corte_extra) else (
        fichas_extra[-1][1] if fichas_extra else corte_extra
    )
    min_extra_total = max(int((fin_ref - corte_extra).total_seconds() // 60), 0)
    ef_extra = max(min_extra_total - muertos_extra, 0)
    ritmo_extra = round(len(fichas_extra) / (ef_extra / 60.0), 1) if (fichas_extra and ef_extra >= 15) else None
    eficiencia_extra = (
        round((ritmo_extra / ritmo_jornada) * 100)
        if (ritmo_jornada and ritmo_extra) else None
    )

    corte_txt = corte_extra.strftime("%H:%M")
    nivel = "ok"
    alerta = None
    if len(fichas_extra) == 0:
        nivel = "critico"
        alerta = f"0 fichas digitadas después de las {corte_txt} (hizo {len(crudas)} en jornada normal)."
    elif eficiencia_extra is not None and eficiencia_extra < 60:
        nivel = "alerta"
        alerta = f"Ritmo en hora extra al {eficiencia_extra}% de su jornada normal."
    elif muertos_extra >= 25:
        nivel = "alerta"
        alerta = f"{muertos_extra} min sin actividad durante el sobretiempo."

    return {
        "es_digitador": True,
        "corte_extra": corte_txt,
        "fichas_dia": len(crudas),
        "fichas_extra": len(fichas_extra),
        "primera_extra": fichas_extra[0][0].strftime("%H:%M") if fichas_extra else None,
        "ultima_extra": fichas_extra[-1][1].strftime("%H:%M") if fichas_extra else None,
        "minutos_muertos_extra": muertos_extra,
        "ritmo_jornada": ritmo_jornada,
        "ritmo_extra": ritmo_extra,
        "eficiencia_extra": eficiencia_extra,
        "nivel": nivel,
        "alerta": alerta,
    }


# Asistencia con marcación real: marcación desde la app, permisos y banco de horas
# (ver asistencia_movil.py). No reemplaza a las tablas de planilla: las alimenta.
from .asistencia_movil import registrar_asistencia
ASISTENCIA = registrar_asistencia(
    app, db, Usuario, Empleado, es_feriado=es_feriado_peru,
    areas=ASISTENCIA_AREAS, bloqueo_periodo=_mensaje_periodo_bloqueado,
    validador_permiso=lambda u, accion="ver": SEGURIDAD["tiene_permiso"](
        "asistencia_control.gestionar" if accion == "gestionar"
        else ("asistencia_control.ver", "asistencia_control.gestionar"),
        usuario=u,
    ),
    validador_area=lambda u, clave: SEGURIDAD["tiene_area"](clave, usuario=u),
    evidencia_sobretiempo=_evidencia_digitacion_sobretiempo,
)

# Gestión de Equipos Móviles, Cargadores Portátiles, Actas PDF, Incidencias y Descuentos
from .models import Descuento
from .equipos_moviles import registrar_equipos_moviles
EQUIPOS_MOVILES = registrar_equipos_moviles(
    app, db, Usuario, Empleado, Descuento=Descuento,
    validador_permiso=lambda u, accion="ver": SEGURIDAD["tiene_permiso"](
        "equipos_moviles.descuentos" if accion == "descuentos"
        else ("equipos_moviles.gestionar" if accion == "gestionar"
              else ("equipos_moviles.ver", "equipos_moviles.gestionar", "equipos_moviles.descuentos")),
        usuario=u,
    ),
)

# Vacaciones, Descansos Médicos (EsSalud 20d) y Licencias Laborales (en Gestión de Empleados)
from .empleados_ausencias import registrar_empleados_ausencias
EMPLEADOS_AUSENCIAS = registrar_empleados_ausencias(
    app, db, Usuario, Empleado, areas=ASISTENCIA_AREAS,
    validador_permiso=lambda u, accion="ver": SEGURIDAD["tiene_permiso"](
        "empleados.gestionar" if accion == "gestionar"
        else ("empleados.ver", "empleados.gestionar"),
        usuario=u,
    ),
)

# Planilla de Pagos y Liquidación de Vacaciones (Perú — Ciclo 26->25, AFP/ONP, Renta 5ta, EsSalud, Cuotas Equipos)
from .models import EmpleadoPlanillaPerfil
from .planilla_pagos import registrar_planilla_pagos
PLANILLA_PAGOS = registrar_planilla_pagos(
    app, db, Usuario, Empleado, Remuneracion, DatosBancarios, EmpleadoPlanillaPerfil,
    Descuento=Descuento, areas=ASISTENCIA_AREAS,
    validador_permiso=lambda u, accion="ver": SEGURIDAD["tiene_permiso"](
        "planilla.cerrar" if accion == "cerrar"
        else ("planilla.gestionar" if accion == "gestionar"
              else ("planilla.ver", "planilla.gestionar", "planilla.cerrar")),
        usuario=u,
    ),
)

# Beneficios Sociales (Gratificaciones Jul/Dic, CTS May/Nov) y Liquidaciones de Beneficios Sociales por Cese
from .planilla_beneficios import registrar_planilla_beneficios
PLANILLA_BENEFICIOS = registrar_planilla_beneficios(
    app, db, Usuario, Empleado, Remuneracion, DatosBancarios, EmpleadoPlanillaPerfil,
    areas=ASISTENCIA_AREAS,
    validador_permiso=lambda u, cod="planilla.ver": SEGURIDAD["tiene_permiso"](
        cod if cod != "planilla.ver" else ("planilla.ver", "planilla.gestionar", "planilla.cerrar"),
        usuario=u,
    ),
)


@app.route("/api/inicio/resumen", methods=["GET"])
def api_inicio_resumen():
    """
    Resumen ejecutivo en vivo para la Pantalla de Inicio (Centro de Control).
    Solo consulta métricas rápidas (COUNT) de los módulos autorizados por RBAC.
    """
    perfil = SEGURIDAD["perfil_actual"]() if SEGURIDAD else None
    if not perfil or not perfil.get("activo"):
        return jsonify({"error": "Sesión requerida"}), 401

    tiene = lambda *cods: SEGURIDAD["tiene_permiso"](cods[0] if len(cods) == 1 else cods)

    ahora = ahora_lima()
    hoy = ahora.date()
    hora_h = ahora.hour
    saludo = "Buenos días" if hora_h < 12 else ("Buenas tardes" if hora_h < 19 else "Buenas noches")

    dias_sem = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
    meses_nom = [
        "enero", "febrero", "marzo", "abril", "mayo", "junio",
        "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
    ]
    meses_cor = ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]
    fecha_texto = f"{dias_sem[hoy.weekday()]}, {hoy.day} de {meses_nom[hoy.month - 1]} de {hoy.year}"

    # Periodo de planilla vigente (26 al 25)
    if hoy.day >= 26:
        p_ini = date(hoy.year, hoy.month, 26)
        p_fin = date(hoy.year + 1, 1, 25) if hoy.month == 12 else date(hoy.year, hoy.month + 1, 25)
    else:
        p_ini = date(hoy.year - 1, 12, 26) if hoy.month == 1 else date(hoy.year, hoy.month - 1, 26)
        p_fin = date(hoy.year, hoy.month, 25)
    dias_cierre = max((p_fin - hoy).days, 0)
    periodo_info = {
        "etiqueta": f"{p_ini.day} {meses_cor[p_ini.month - 1]} – {p_fin.day} {meses_cor[p_fin.month - 1]} {p_fin.year}",
        "fecha_cierre": p_fin.strftime("%d/%m/%Y"),
        "dias_restantes": dias_cierre,
    }

    kpis = []
    pendientes = []

    # 1. Personal / Empleados
    if tiene("empleados.ver", "empleados.gestionar"):
        try:
            emp_act = int(db.session.query(func.count(Empleado.id_empleado)).filter(Empleado.estado == "ACTIVO").scalar() or 0)
            emp_tot = int(db.session.query(func.count(Empleado.id_empleado)).scalar() or 0)
            kpis.append({
                "titulo": "Personal Activo",
                "valor": emp_act,
                "subtitulo": f"{emp_tot} registrados en total",
                "icono": "fa-users",
                "color": "blue",
                "seccion": "empleados",
            })
        except Exception:
            db.session.rollback()

    # 2. Control de Asistencia (oficina/quiosco: marcaciones hoy, permisos, sobretiempo)
    if tiene("asistencia_control.ver", "asistencia_control.gestionar"):
        try:
            marc_hoy = int(db.session.execute(
                text("SELECT COUNT(DISTINCT id_empleado) FROM marcacion WHERE fecha = :hoy AND anulada = 0"),
                {"hoy": hoy},
            ).scalar() or 0)
            perm_pend = int(db.session.execute(
                text("SELECT COUNT(*) FROM permiso WHERE estado = 'SOLICITADO'")
            ).scalar() or 0)
            st_pend = int(db.session.execute(
                text("SELECT COUNT(*) FROM banco_horas WHERE tipo = 'SOBRETIEMPO' AND estado = 'PENDIENTE'")
            ).scalar() or 0)

            kpis.append({
                "titulo": "Marcaciones Hoy",
                "valor": marc_hoy,
                "subtitulo": f"{perm_pend} perm. · {st_pend} extra pend.",
                "icono": "fa-fingerprint",
                "color": "cyan",
                "seccion": "asistencia_control",
            })
            if perm_pend > 0:
                pendientes.append({
                    "titulo": "Permisos solicitados por aprobar",
                    "valor": perm_pend,
                    "detalle": "Solicitudes de permiso pendientes de respuesta en Control de Asistencia.",
                    "icono": "fa-envelope-open-text",
                    "nivel": "alerta",
                    "prioridad": 2,
                    "seccion": "asistencia_control",
                    "accion": "Revisar permisos",
                })
            if st_pend > 0:
                pendientes.append({
                    "titulo": "Horas extra por ratificar",
                    "valor": st_pend,
                    "detalle": "Sobretiempos pendientes de validación en Control de Asistencia.",
                    "icono": "fa-clock",
                    "nivel": "alerta",
                    "prioridad": 3,
                    "seccion": "asistencia_control",
                    "accion": "Ratificar horas",
                })
        except Exception:
            db.session.rollback()

    # 3. Equipos Móviles (celulares, cesados sin devolver, incidencias, descuentos RRHH)
    if tiene("equipos_moviles.ver", "equipos_moviles.gestionar", "equipos_moviles.descuentos"):
        try:
            eq_tot = int(db.session.execute(text("SELECT COUNT(*) FROM em_equipo WHERE estado <> 'DE_BAJA'")).scalar() or 0)
            eq_asig = int(db.session.execute(text("SELECT COUNT(*) FROM em_equipo WHERE estado = 'ASIGNADO'")).scalar() or 0)
            ces_sin_dev = int(db.session.execute(text(
                "SELECT COUNT(*) FROM em_asignacion a "
                "INNER JOIN empleado e ON e.id_empleado = a.empleado_id "
                "WHERE a.estado = 'ACTIVA' AND COALESCE(UPPER(e.estado), 'ACTIVO') <> 'ACTIVO'"
            )).scalar() or 0)
            inc_abiertas = int(db.session.execute(
                text("SELECT COUNT(*) FROM em_incidencia WHERE estado <> 'CERRADO'")
            ).scalar() or 0)
            desc_pend = int(db.session.execute(
                text("SELECT COUNT(*) FROM em_incidencia WHERE aplica_descuento = 1 AND estado_descuento = 'PENDIENTE'")
            ).scalar() or 0)

            kpis.append({
                "titulo": "Equipos Móviles",
                "valor": eq_tot,
                "subtitulo": f"{eq_asig} asignados · {inc_abiertas} incid.",
                "icono": "fa-mobile-screen-button",
                "color": "purple",
                "seccion": "equipos_moviles",
            })
            if ces_sin_dev > 0:
                pendientes.append({
                    "titulo": "Cesados con equipo sin devolver",
                    "valor": ces_sin_dev,
                    "detalle": "Colaboradores cesados que aún figuran con celular o power bank asignado.",
                    "icono": "fa-user-slash",
                    "nivel": "critico",
                    "prioridad": 1,
                    "seccion": "equipos_moviles",
                    "subtab": "resumen",
                    "accion": "Gestionar devolución",
                })
            if desc_pend > 0 and tiene("equipos_moviles.descuentos", "equipos_moviles.gestionar"):
                pendientes.append({
                    "titulo": "Descuentos de equipos pendientes RRHH",
                    "valor": desc_pend,
                    "detalle": "Incidencias evaluadas listas para aprobar descuento en planilla.",
                    "icono": "fa-file-invoice-dollar",
                    "nivel": "alerta",
                    "prioridad": 2,
                    "seccion": "equipos_moviles",
                    "subtab": "descuentos",
                    "accion": "Evaluar descuentos",
                })
            if inc_abiertas > 0:
                pendientes.append({
                    "titulo": "Incidencias de equipos móviles abiertas",
                    "valor": inc_abiertas,
                    "detalle": "Casos de reparación, daño en campo o robo/pérdida en seguimiento.",
                    "icono": "fa-screwdriver-wrench",
                    "nivel": "info",
                    "prioridad": 4,
                    "seccion": "equipos_moviles",
                    "subtab": "incidencias",
                    "accion": "Ver incidencias",
                })
        except Exception:
            db.session.rollback()

    # 4. Gestión de Cartas
    if tiene("cartas.ver", "cartas.gestionar"):
        try:
            cartas_pend = int(db.session.query(func.count(Carta.id)).filter(Carta.estado == "PENDIENTE").scalar() or 0)
            limite_3d = hoy + timedelta(days=3)
            cartas_vencer = int(
                db.session.query(func.count(Carta.id))
                .filter(Carta.estado == "PENDIENTE", Carta.fecha_limite.isnot(None), Carta.fecha_limite <= limite_3d)
                .scalar() or 0
            )
            kpis.append({
                "titulo": "Cartas Pendientes",
                "valor": cartas_pend,
                "subtitulo": f"{cartas_vencer} próximas a vencer / vencidas",
                "icono": "fa-file-alt",
                "color": "amber" if cartas_vencer > 0 else "green",
                "seccion": "cartas_1",
            })
            if cartas_vencer > 0:
                pendientes.append({
                    "titulo": "Cartas vencidas o por vencer (≤ 3 días)",
                    "valor": cartas_vencer,
                    "detalle": "Documentos con fecha límite cercana o superada en Gestión de Cartas.",
                    "icono": "fa-calendar-xmark",
                    "nivel": "critico",
                    "prioridad": 1,
                    "seccion": "cartas_1",
                    "accion": "Atender cartas",
                })
            elif cartas_pend > 0:
                pendientes.append({
                    "titulo": "Cartas pendientes de atención",
                    "valor": cartas_pend,
                    "detalle": "Cartas registradas aún en estado PENDIENTE.",
                    "icono": "fa-file-signature",
                    "nivel": "info",
                    "prioridad": 5,
                    "seccion": "cartas_1",
                    "accion": "Ver cartas",
                })
        except Exception:
            db.session.rollback()

    # 5. Almacén e Inventario
    if tiene("almacen.ver", "almacen.gestionar"):
        try:
            prod_act = int(db.session.query(func.count(Producto.id_producto)).filter(Producto.estado == "ACTIVO").scalar() or 0)
            stock_bajo = int(
                db.session.query(func.count(Producto.id_producto))
                .filter(Producto.estado == "ACTIVO", Producto.stock <= 5)
                .scalar() or 0
            )
            kpis.append({
                "titulo": "Productos Almacén",
                "valor": prod_act,
                "subtitulo": f"{stock_bajo} con stock bajo (≤ 5)",
                "icono": "fa-boxes-stacked",
                "color": "amber" if stock_bajo > 0 else "green",
                "seccion": "almacen",
            })
            if stock_bajo > 0:
                pendientes.append({
                    "titulo": "Productos con stock bajo en Almacén",
                    "valor": stock_bajo,
                    "detalle": "Ítems activos con 5 o menos unidades disponibles.",
                    "icono": "fa-box-open",
                    "nivel": "alerta",
                    "prioridad": 3,
                    "seccion": "almacen",
                    "accion": "Revisar stock",
                })
        except Exception:
            db.session.rollback()

    pendientes.sort(key=lambda x: (x["prioridad"], -x["valor"]))

    return jsonify({
        "saludo": saludo,
        "fecha_texto": fecha_texto,
        "hora_lima": ahora.strftime("%H:%M"),
        "periodo": periodo_info,
        "kpis": kpis,
        "pendientes": pendientes,
    })

# Generador de Fotocheck Corporativo (5.4 x 8.5 cm) y Foto Carnet
from .fotocheck import registrar_fotocheck
FOTOCHECK = registrar_fotocheck(app, db, Empleado, DocumentoEmpleado)

# Actualizador OTA (la app movil se actualiza sola)
from .actualizador import registrar_actualizador
registrar_actualizador(app, db=db, seguridad=SEGURIDAD, registrar_evento=registrar_evento)

# Auto-Lectura IA aislada para Revalidación (no modifica flujo existente ni trabajo en campo)
from .revalidacion_ia import registrar_revalidacion_ia
REVALIDACION_IA = registrar_revalidacion_ia(app, db, MatrizValidacion, Imagen)
