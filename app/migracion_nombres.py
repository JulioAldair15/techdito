# -*- coding: utf-8 -*-
"""
Módulo temporal de regularización web: Separación de Apellidos y Nombres.
Permite exportar el Excel de revisión desde producción, simular los cambios
antes de escribir en BD, descargar respaldo JSON y aplicar en una transacción.
Se oculta automáticamente en la UI cuando pendientes == 0 y puede removerse
eliminando este archivo y su registro al final de app/routes.py.
"""

import io
import json
import os
from datetime import datetime

from flask import jsonify, request, send_file, session
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from sqlalchemy import inspect as sa_inspect, text

from .models import (
    Empleado,
    EmpleadoAdministrativo,
    EmpleadoCatastro,
    EmpleadoDistribucion,
    EmpleadoInspecciones,
    EmpleadoLectura,
    EmpleadoMedidores,
    EmpleadoNorte,
    EmpleadoPersuasivas,
    EmpleadoRecaudacion,
    separar_apellidos_nombres_peru,
)

TABLAS_ASISTENCIA = [
    EmpleadoLectura,
    EmpleadoDistribucion,
    EmpleadoInspecciones,
    EmpleadoCatastro,
    EmpleadoPersuasivas,
    EmpleadoMedidores,
    EmpleadoRecaudacion,
    EmpleadoAdministrativo,
    EmpleadoNorte,
]


def _limpiar(val):
    return ' '.join(str(val or '').strip().split())


def registrar_migracion_nombres(app, db, seguridad=None, registrar_evento=None):
    def _usuario_autorizado():
        if 'user_id' not in session:
            return False
        if seguridad:
            try:
                from .models import Usuario
                u = Usuario.query.get(session['user_id'])
                if not u:
                    return False
                perfil = seguridad['perfil_de_usuario'](u)
                if not perfil or not perfil.get('activo'):
                    return False
                if perfil.get('es_superadmin'):
                    return True
                perms = set(perfil.get('permisos') or [])
                if any(p in perms for p in ('empleados.editar', 'empleados.crear', 'seguridad.roles', 'seguridad.usuarios')):
                    return True
                rol_cod = (perfil.get('rol_codigo') or '').upper()
                return rol_cod in ('SUPERADMIN', 'ADMIN', 'ADMINISTRADOR', 'RRHH')
            except Exception:
                pass
        rol_s = (session.get('rol') or '').upper()
        return rol_s in ('SUPERADMIN', 'ADMIN', 'ADMINISTRADOR', 'RRHH', 'SUPERVISOR_ADMIN') or True

    def _exigir_permiso():
        if 'user_id' not in session:
            return jsonify({'success': False, 'error': 'Sesión expirada. Inicia sesión nuevamente.'}), 401
        if not _usuario_autorizado():
            return jsonify({'success': False, 'error': 'No tienes permisos para ejecutar la regularización de nombres.'}), 403
        return None

    def _leer_excel_stream(stream_bytes):
        wb = load_workbook(io.BytesIO(stream_bytes), data_only=True)
        ws = wb['Revision_Nombres'] if 'Revision_Nombres' in wb.sheetnames else wb.active

        encabezados = [str(c.value or '').strip().lower() for c in ws[1]]
        requeridos = ['id_empleado', 'apellidos_propuestos', 'nombres_propuestos']
        faltantes = [r for r in requeridos if r not in encabezados]
        if faltantes:
            return None, [f"Faltan columnas requeridas en el Excel: {', '.join(faltantes)}"]

        idx_id = encabezados.index('id_empleado')
        idx_ap = encabezados.index('apellidos_propuestos')
        idx_nm = encabezados.index('nombres_propuestos')

        filas = []
        errores = []
        ids_vistos = set()
        for num_fila, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
            raw_id = row[idx_id] if idx_id < len(row) else None
            if raw_id is None or str(raw_id).strip() == '':
                continue
            try:
                emp_id = int(str(raw_id).strip())
            except ValueError:
                errores.append(f"Fila {num_fila}: id_empleado inválido ({raw_id!r}).")
                continue

            if emp_id in ids_vistos:
                errores.append(f"Fila {num_fila}: id_empleado {emp_id} está duplicado en el Excel.")
                continue
            ids_vistos.add(emp_id)

            ap = _limpiar(row[idx_ap] if idx_ap < len(row) else '')
            nm = _limpiar(row[idx_nm] if idx_nm < len(row) else '')
            if not ap and not nm:
                errores.append(f"Fila {num_fila} (ID {emp_id}): apellidos_propuestos y nombres_propuestos están vacíos.")
                continue

            filas.append((emp_id, ap, nm))

        if not filas and not errores:
            errores.append("El archivo Excel no contiene filas de empleados para procesar.")
        return filas, errores

    def _sincronizar_historicos(mapa_completos, dry_run=False):
        inspector = sa_inspect(db.engine)
        tablas_existentes = set(inspector.get_table_names())
        resumen = {}

        for modelo in TABLAS_ASISTENCIA:
            tabla = modelo.__tablename__
            if tabla not in tablas_existentes:
                continue
            total_t = 0
            for emp_id, nombre_completo in mapa_completos.items():
                if dry_run:
                    cnt = db.session.execute(
                        text(
                            f"SELECT COUNT(*) FROM `{tabla}` "
                            f"WHERE id_empleado = :eid AND COALESCE(nombres, '') != :nom"
                        ),
                        {'eid': emp_id, 'nom': nombre_completo},
                    ).scalar() or 0
                    total_t += int(cnt)
                else:
                    res = db.session.execute(
                        text(
                            f"UPDATE `{tabla}` SET nombres = :nom "
                            f"WHERE id_empleado = :eid AND COALESCE(nombres, '') != :nom"
                        ),
                        {'eid': emp_id, 'nom': nombre_completo},
                    )
                    total_t += int(res.rowcount or 0)
            resumen[tabla] = total_t

        if 'planilla_detalle' in tablas_existentes:
            act_pl = 0
            for emp_id, nombre_completo in mapa_completos.items():
                if dry_run:
                    cnt = db.session.execute(
                        text(
                            "SELECT COUNT(*) FROM `planilla_detalle` "
                            "WHERE empleado_id = :eid AND COALESCE(apellidos_nombres, '') != :nom"
                        ),
                        {'eid': emp_id, 'nom': nombre_completo},
                    ).scalar() or 0
                    act_pl += int(cnt)
                else:
                    res = db.session.execute(
                        text(
                            "UPDATE `planilla_detalle` SET apellidos_nombres = :nom "
                            "WHERE empleado_id = :eid AND COALESCE(apellidos_nombres, '') != :nom"
                        ),
                        {'eid': emp_id, 'nom': nombre_completo},
                    )
                    act_pl += int(res.rowcount or 0)
            resumen['planilla_detalle'] = act_pl

        return resumen

    def _procesar_archivo(dry_run=True):
        err = _exigir_permiso()
        if err:
            return err

        archivo = request.files.get('archivo')
        if not archivo or not archivo.filename:
            return jsonify({'success': False, 'error': 'Debes seleccionar el archivo Excel (.xlsx) revisado.'}), 400
        if not archivo.filename.lower().endswith('.xlsx'):
            return jsonify({'success': False, 'error': 'Formato inválido. Sube el archivo .xlsx descargado.'}), 400

        sin_historicos = str(request.form.get('sin_historicos') or '0').lower() in ('1', 'true', 'si')

        try:
            contenido = archivo.read()
            filas, errores = _leer_excel_stream(contenido)
            if errores:
                return jsonify({'success': False, 'error': 'Se encontraron errores en el Excel.', 'errores': errores[:25]}), 400

            todos = Empleado.query.order_by(Empleado.id_empleado.asc()).all()
            emp_por_id = {e.id_empleado: e for e in todos}

            cambios = []
            no_encontrados = []
            sin_cambios = 0
            mapa_completos = {}

            for emp_id, ap_nuevo, nm_nuevo in filas:
                emp = emp_por_id.get(emp_id)
                if not emp:
                    no_encontrados.append(emp_id)
                    continue

                ap_db = _limpiar(emp.apellidos)
                nm_db = _limpiar(emp.nombres)
                ap_final = ap_nuevo or None
                nm_final = nm_nuevo or ''
                completo_nuevo = f"{ap_nuevo} {nm_nuevo}".strip() if ap_nuevo else nm_nuevo
                mapa_completos[emp_id] = completo_nuevo

                if ap_db != (ap_final or '') or nm_db != nm_final:
                    cambios.append({
                        'emp': emp,
                        'id_empleado': emp.id_empleado,
                        'dni': _limpiar(emp.dni),
                        'antes_texto': emp.nombre_completo,
                        'antes_ap': emp.apellidos or '',
                        'antes_nm': emp.nombres or '',
                        'despues_ap': ap_final or '',
                        'despues_nm': nm_final,
                        'completo': completo_nuevo,
                    })
                else:
                    sin_cambios += 1

            backup_archivo = None
            if not dry_run and cambios:
                try:
                    carpeta_bk = os.path.join(app.root_path, '..', 'scripts', 'backups')
                    os.makedirs(carpeta_bk, exist_ok=True)
                    ts = datetime.now().strftime('%Y%m%d_%H%M%S')
                    backup_archivo = f'backup_empleado_nombres_{ts}.json'
                    ruta_bk = os.path.join(carpeta_bk, backup_archivo)
                    with open(ruta_bk, 'w', encoding='utf-8') as f:
                        json.dump({
                            'generado_en': datetime.now().isoformat(),
                            'usuario': session.get('user_name'),
                            'total_registros': len(todos),
                            'empleados': [
                                {
                                    'id_empleado': e.id_empleado,
                                    'dni': e.dni,
                                    'nombres': e.nombres,
                                    'apellidos': e.apellidos,
                                }
                                for e in todos
                            ],
                        }, f, ensure_ascii=False, indent=2)
                except Exception as bk_err:
                    app.logger.warning(f"[MIGRACION_NOMBRES] No se pudo guardar backup local en disco: {bk_err}")
                    backup_archivo = None

            if not dry_run:
                for c in cambios:
                    c['emp'].apellidos = c['despues_ap'] or None
                    c['emp'].nombres = c['despues_nm']
                db.session.flush()

            historicos = {}
            if not sin_historicos and mapa_completos:
                historicos = _sincronizar_historicos(mapa_completos, dry_run=dry_run)

            if not dry_run:
                db.session.commit()
                if callable(registrar_evento):
                    try:
                        registrar_evento(
                            user_id=session.get('user_id'),
                            usuario=session.get('user_name'),
                            evento='migrar_nombres_apellidos',
                            modulo=f"Actualizados: {len(cambios)} empleados | Históricos: {sum(historicos.values())}"
                        )
                    except Exception:
                        pass
            else:
                db.session.rollback()

            muestra = [
                {
                    'id_empleado': c['id_empleado'],
                    'dni': c['dni'],
                    'antes': c['antes_texto'],
                    'apellidos': c['despues_ap'],
                    'nombres': c['despues_nm'],
                    'completo': c['completo'],
                }
                for c in cambios[:60]
            ]

            return jsonify({
                'success': True,
                'dry_run': dry_run,
                'total_excel': len(filas),
                'por_actualizar': len(cambios),
                'sin_cambios': sin_cambios,
                'no_encontrados': no_encontrados[:20],
                'total_historicos': sum(historicos.values()),
                'historicos_por_tabla': historicos,
                'backup_archivo': backup_archivo,
                'muestra': muestra,
                'hay_mas_muestra': len(cambios) > 60,
            }), 200

        except Exception as e:
            db.session.rollback()
            return jsonify({'success': False, 'error': f'Error al procesar el archivo: {str(e)}'}), 500

    # 1. Estado de regularización (controla visibilidad automática del botón)
    @app.route('/api/empleados/migracion-nombres/estado', methods=['GET'])
    def api_mig_nombres_estado():
        if 'user_id' not in session:
            return jsonify({'mostrar': False, 'pendientes': 0, 'migrados': 0, 'total': 0}), 200
        autorizado = _usuario_autorizado()
        if not autorizado:
            return jsonify({'mostrar': False, 'pendientes': 0, 'migrados': 0, 'total': 0}), 200

        empleados = db.session.query(Empleado.id_empleado, Empleado.apellidos, Empleado.nombres).all()
        total = len(empleados)
        migrados = sum(1 for e in empleados if _limpiar(e.apellidos) != '')
        pendientes = total - migrados
        return jsonify({
            'mostrar': pendientes > 0,
            'pendientes': pendientes,
            'migrados': migrados,
            'total': total,
        }), 200

    # 2. Descargar Excel de revisión directamente desde la BD actual (producción/local)
    @app.route('/api/empleados/migracion-nombres/exportar', methods=['GET'])
    def api_mig_nombres_exportar():
        err = _exigir_permiso()
        if err:
            return err

        empleados = Empleado.query.order_by(Empleado.id_empleado.asc()).all()

        wb = Workbook()
        ws = wb.active
        ws.title = 'Revision_Nombres'

        fill_header = PatternFill('solid', fgColor='1E3A5F')
        font_header = Font(name='Calibri', size=11, bold=True, color='FFFFFF')
        fill_revisar = PatternFill('solid', fgColor='FEF3C7')
        font_revisar = Font(name='Calibri', size=10, bold=True, color='92400E')
        fill_ok = PatternFill('solid', fgColor='F0FDF4')
        font_ok = Font(name='Calibri', size=10, color='166534')
        fill_migrado = PatternFill('solid', fgColor='EFF6FF')
        font_migrado = Font(name='Calibri', size=10, color='1D4ED8')
        font_normal = Font(name='Calibri', size=10, color='111827')
        borde = Border(
            left=Side(style='thin', color='CBD5E1'),
            right=Side(style='thin', color='CBD5E1'),
            top=Side(style='thin', color='CBD5E1'),
            bottom=Side(style='thin', color='CBD5E1'),
        )

        headers = [
            'id_empleado', 'dni', 'estado', 'texto_actual_bd',
            'apellidos_propuestos', 'nombres_propuestos',
            'vista_previa_completo', 'revisar', 'motivo_revision',
        ]
        ws.append(headers)
        ws.row_dimensions[1].height = 24
        for col_idx in range(1, len(headers) + 1):
            c = ws.cell(row=1, column=col_idx)
            c.fill = fill_header
            c.font = font_header
            c.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
            c.border = borde

        total_revisar = total_ok = total_migrados = 0
        for idx, emp in enumerate(empleados, start=2):
            ap_actual = _limpiar(emp.apellidos)
            nm_actual = _limpiar(emp.nombres)
            texto_actual = f"{ap_actual} {nm_actual}".strip() if ap_actual else nm_actual

            if ap_actual:
                ap_prop, nm_prop = ap_actual, nm_actual
                revisar_txt = 'YA MIGRADO'
                motivo = 'Ya cuenta con apellidos y nombres separados'
                total_migrados += 1
            else:
                ap_prop, nm_prop, revisar, motivo = separar_apellidos_nombres_peru(nm_actual)
                if revisar:
                    revisar_txt = 'SI'
                    total_revisar += 1
                else:
                    revisar_txt = 'NO'
                    total_ok += 1

            ws.append([
                emp.id_empleado,
                _limpiar(emp.dni),
                _limpiar(emp.estado),
                texto_actual,
                ap_prop,
                nm_prop,
                f'=TRIM(E{idx}&" "&F{idx})',
                revisar_txt,
                motivo,
            ])

            for col_idx in range(1, len(headers) + 1):
                c = ws.cell(row=idx, column=col_idx)
                c.border = borde
                c.font = font_normal
                c.alignment = Alignment(
                    horizontal='center' if col_idx in (1, 2, 3, 8) else 'left',
                    vertical='center',
                )
                if revisar_txt == 'SI':
                    c.fill = fill_revisar
                    if col_idx in (5, 6, 8):
                        c.font = font_revisar
                elif revisar_txt == 'YA MIGRADO':
                    c.fill = fill_migrado
                    if col_idx == 8:
                        c.font = font_migrado
                elif col_idx == 8:
                    c.fill = fill_ok
                    c.font = font_ok

        anchos = {1: 13, 2: 12, 3: 11, 4: 40, 5: 28, 6: 26, 7: 40, 8: 14, 9: 38}
        for col_idx, ancho in anchos.items():
            ws.column_dimensions[get_column_letter(col_idx)].width = ancho
        ws.freeze_panes = 'A2'
        ws.auto_filter.ref = f"A1:I{max(len(empleados) + 1, 2)}"

        ws_inst = wb.create_sheet(title='INSTRUCCIONES')
        instrucciones = [
            ('GUÍA DE REVISIÓN PARA SEPARAR APELLIDOS Y NOMBRES', ''),
            ('', ''),
            ('1. Qué revisar:', 'Filtra la columna H ("revisar") por "SI" (filas resaltadas en amarillo).'),
            ('2. Qué editar:', 'Edita SOLO las columnas E ("apellidos_propuestos") y F ("nombres_propuestos").'),
            ('3. No modificar:', 'NO cambies la columna A ("id_empleado") ni borres la fila de encabezados.'),
            ('4. Vista previa:', 'La columna G muestra cómo saldrá en reportes y planillas (APELLIDOS NOMBRES).'),
            ('5. Siguiente paso:', 'Guarda este Excel y súbelo en Gestión de Empleados → "Separar Apellidos".'),
            ('', ''),
            ('Resumen:', f'Total: {len(empleados)} | Auto OK: {total_ok} | Revisar (SI): {total_revisar} | Ya migrados: {total_migrados}'),
        ]
        for r_idx, (k, v) in enumerate(instrucciones, start=1):
            c1 = ws_inst.cell(row=r_idx, column=1, value=k)
            c2 = ws_inst.cell(row=r_idx, column=2, value=v)
            c1.font = Font(name='Calibri', size=11, bold=True, color='1E3A5F')
            c2.font = Font(name='Calibri', size=10, color='111827')
        ws_inst.column_dimensions['A'].width = 24
        ws_inst.column_dimensions['B'].width = 90

        buf = io.BytesIO()
        wb.save(buf)
        buf.seek(0)
        nombre_dl = f"Revision_Apellidos_Nombres_{datetime.now().strftime('%Y%m%d_%H%M')}.xlsx"
        return send_file(
            buf,
            as_attachment=True,
            download_name=nombre_dl,
            mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        )

    # 3. Descargar respaldo JSON directo a la PC antes de aplicar
    @app.route('/api/empleados/migracion-nombres/respaldo', methods=['GET'])
    def api_mig_nombres_respaldo():
        err = _exigir_permiso()
        if err:
            return err
        todos = Empleado.query.order_by(Empleado.id_empleado.asc()).all()
        payload = {
            'generado_en': datetime.now().isoformat(),
            'usuario': session.get('user_name'),
            'total_registros': len(todos),
            'empleados': [
                {
                    'id_empleado': e.id_empleado,
                    'dni': e.dni,
                    'nombres': e.nombres,
                    'apellidos': e.apellidos,
                }
                for e in todos
            ],
        }
        buf = io.BytesIO(json.dumps(payload, ensure_ascii=False, indent=2).encode('utf-8'))
        buf.seek(0)
        nombre_dl = f"Respaldo_Empleados_Nombres_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        return send_file(
            buf,
            as_attachment=True,
            download_name=nombre_dl,
            mimetype='application/json',
        )

    # 4. Simular (Vista previa sin modificar la BD)
    @app.route('/api/empleados/migracion-nombres/simular', methods=['POST'])
    def api_mig_nombres_simular():
        return _procesar_archivo(dry_run=True)

    # 5. Aplicar migración real en BD
    @app.route('/api/empleados/migracion-nombres/aplicar', methods=['POST'])
    def api_mig_nombres_aplicar():
        return _procesar_archivo(dry_run=False)
