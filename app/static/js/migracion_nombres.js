/* ============================================================================
 * REGULARIZACIÓN TEMPORAL WEB: Separar Apellidos y Nombres (Producción / Local)
 * - Se muestra SOLO mientras existan empleados con apellidos vacíos (pendientes > 0)
 *   y el usuario tenga permiso de edición en Gestión de Empleados.
 * - Al completar la migración (pendientes == 0), el botón se oculta automáticamente.
 * ============================================================================ */
(function () {
    'use strict';

    const API = '/api/empleados/migracion-nombres';
    let archivoSeleccionado = null;
    let ultimaSimulacion = null;
    let modalCreado = false;

    function esc(s) {
        return String(s == null ? '' : s)
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;');
    }

    function inyectarEstilosYModal() {
        if (modalCreado) return;
        modalCreado = true;

        const style = document.createElement('style');
        style.id = 'mig-nom-styles';
        style.textContent = `
            .mn-overlay{position:fixed;inset:0;z-index:10050;background:rgba(15,23,42,.58);backdrop-filter:blur(3px);display:none;align-items:center;justify-content:center;padding:18px;box-sizing:border-box}
            .mn-overlay.mn-open{display:flex}
            .mn-box{background:#fff;width:min(860px,96vw);max-height:90vh;border-radius:16px;box-shadow:0 24px 60px rgba(15,23,42,.28);display:flex;flex-direction:column;overflow:hidden;font-family:inherit}
            .mn-head{background:linear-gradient(135deg,#0f4c81 0%,#0ea5e9 100%);color:#fff;padding:16px 22px;display:flex;align-items:center;justify-content:space-between;gap:12px}
            .mn-head h3{margin:0;font-size:17px;font-weight:700;display:flex;align-items:center;gap:10px}
            .mn-head p{margin:3px 0 0;font-size:12.5px;opacity:.92}
            .mn-close{background:rgba(255,255,255,.18);border:none;color:#fff;width:34px;height:34px;border-radius:10px;font-size:20px;cursor:pointer;display:flex;align-items:center;justify-content:center;flex-shrink:0}
            .mn-close:hover{background:rgba(255,255,255,.32)}
            .mn-body{padding:18px 22px;overflow-y:auto;display:flex;flex-direction:column;gap:16px}
            .mn-kpis{display:grid;grid-template-columns:repeat(3,1fr);gap:10px}
            .mn-kpi{background:#f8fafc;border:1px solid #e2e8f0;border-radius:12px;padding:11px 14px;text-align:center}
            .mn-kpi b{display:block;font-size:22px;line-height:1.15;color:#0f172a}
            .mn-kpi span{font-size:11.5px;color:#64748b;font-weight:600;text-transform:uppercase;letter-spacing:.3px}
            .mn-step{border:1px solid #e2e8f0;border-radius:12px;padding:14px 16px;background:#fff}
            .mn-step-tit{display:flex;align-items:center;gap:9px;font-weight:700;font-size:14px;color:#0f172a;margin-bottom:8px}
            .mn-num{width:24px;height:24px;border-radius:999px;background:#0ea5e9;color:#fff;display:inline-flex;align-items:center;justify-content:center;font-size:12.5px;font-weight:700;flex-shrink:0}
            .mn-desc{margin:0 0 10px;font-size:13px;color:#475569;line-height:1.45}
            .mn-actions{display:flex;flex-wrap:wrap;gap:10px;align-items:center}
            .mn-btn{display:inline-flex;align-items:center;gap:8px;padding:9px 15px;border-radius:10px;border:1px solid transparent;font-size:13px;font-weight:600;cursor:pointer;transition:.16s;text-decoration:none}
            .mn-btn:disabled{opacity:.5;cursor:not-allowed}
            .mn-btn-pri{background:#0284c7;color:#fff}
            .mn-btn-pri:hover:not(:disabled){background:#0369a1}
            .mn-btn-ok{background:#16a34a;color:#fff}
            .mn-btn-ok:hover:not(:disabled){background:#15803d}
            .mn-btn-sec{background:#f1f5f9;color:#334155;border-color:#cbd5e1}
            .mn-btn-sec:hover:not(:disabled){background:#e2e8f0}
            .mn-drop{border:2px dashed #94a3b8;border-radius:12px;padding:14px;background:#f8fafc;display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}
            .mn-drop.mn-has-file{border-color:#0ea5e9;background:#f0f9ff}
            .mn-alert{border-radius:10px;padding:11px 14px;font-size:13px;line-height:1.45}
            .mn-alert-warn{background:#fef3c7;border:1px solid #f59e0b;color:#92400e}
            .mn-alert-err{background:#fee2e2;border:1px solid #ef4444;color:#991b1b}
            .mn-alert-ok{background:#dcfce7;border:1px solid #22c55e;color:#166534}
            .mn-table-wrap{max-height:240px;overflow:auto;border:1px solid #e2e8f0;border-radius:10px;margin-top:10px}
            .mn-table{width:100%;border-collapse:collapse;font-size:12.5px}
            .mn-table th{position:sticky;top:0;background:#1e3a5f;color:#fff;text-align:left;padding:7px 9px;font-weight:600;white-space:nowrap}
            .mn-table td{padding:6px 9px;border-bottom:1px solid #f1f5f9;color:#1e293b}
            .mn-table tr:nth-child(even) td{background:#f8fafc}
            .mn-chips{display:flex;flex-wrap:wrap;gap:6px;margin-top:8px}
            .mn-chip{background:#e0f2fe;color:#075985;padding:3px 9px;border-radius:999px;font-size:11.5px;font-weight:600}
            .mn-foot{padding:12px 22px;border-top:1px solid #e2e8f0;background:#f8fafc;display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap}
            @media (max-width:640px){.mn-kpis{grid-template-columns:1fr}}
        `;
        document.head.appendChild(style);

        const overlay = document.createElement('div');
        overlay.id = 'modal-migrar-nombres';
        overlay.className = 'mn-overlay';
        overlay.innerHTML = `
            <div class="mn-box" role="dialog" aria-modal="true" aria-labelledby="mn-tit">
                <div class="mn-head">
                    <div>
                        <h3 id="mn-tit"><i class="fas fa-user-tag"></i> Regularizar Apellidos y Nombres</h3>
                        <p>Herramienta temporal para migrar el personal existente. Los nuevos ingresos ya se guardan separados.</p>
                    </div>
                    <button type="button" class="mn-close" id="mn-btn-cerrar" title="Cerrar">&times;</button>
                </div>
                <div class="mn-body">
                    <div class="mn-kpis">
                        <div class="mn-kpi"><b id="mn-kpi-total">-</b><span>Total Empleados</span></div>
                        <div class="mn-kpi"><b id="mn-kpi-pend" style="color:#d97706;">-</b><span>Pendientes de Separar</span></div>
                        <div class="mn-kpi"><b id="mn-kpi-ok" style="color:#16a34a;">-</b><span>Ya Separados</span></div>
                    </div>

                    <div class="mn-step">
                        <div class="mn-step-tit"><span class="mn-num">1</span> Descargar Excel de revisión desde esta base de datos</div>
                        <p class="mn-desc">
                            El sistema propone automáticamente la separación en <b>apellidos</b> y <b>nombres</b> respetando apellidos compuestos peruanos (<i>DE, DEL, LA, VDA.</i>) y detectando nombres invertidos.
                            En el Excel, filtra <b>revisar = SI</b> (filas en amarillo) y ajusta solo si algún caso lo requiere.
                        </p>
                        <div class="mn-actions">
                            <a class="mn-btn mn-btn-pri" id="mn-btn-exportar" href="${API}/exportar">
                                <i class="fas fa-file-excel"></i> Descargar Excel de Revisión (.xlsx)
                            </a>
                            <a class="mn-btn mn-btn-sec" id="mn-btn-respaldo" href="${API}/respaldo" title="Descarga una copia de seguridad de los nombres actuales a tu computadora">
                                <i class="fas fa-shield-halved"></i> Descargar Respaldo JSON
                            </a>
                        </div>
                    </div>

                    <div class="mn-step">
                        <div class="mn-step-tit"><span class="mn-num">2</span> Subir el Excel revisado y simular (sin modificar aún)</div>
                        <div class="mn-drop" id="mn-drop">
                            <div>
                                <strong id="mn-file-label" style="font-size:13px;color:#0f172a;">Ningún archivo seleccionado</strong>
                                <div style="font-size:12px;color:#64748b;margin-top:2px;">Selecciona el archivo <code>.xlsx</code> revisado por RRHH.</div>
                            </div>
                            <div class="mn-actions">
                                <input type="file" id="mn-input-file" accept=".xlsx" style="display:none;">
                                <button type="button" class="mn-btn mn-btn-sec" id="mn-btn-elegir">
                                    <i class="fas fa-folder-open"></i> Elegir Excel
                                </button>
                                <button type="button" class="mn-btn mn-btn-pri" id="mn-btn-simular" disabled>
                                    <i class="fas fa-magnifying-glass"></i> Simular y Ver Vista Previa
                                </button>
                            </div>
                        </div>
                        <label style="display:inline-flex;align-items:center;gap:8px;margin-top:10px;font-size:12.5px;color:#334155;cursor:pointer;">
                            <input type="checkbox" id="mn-chk-historicos" checked>
                            <span>Sincronizar también el texto <code>APELLIDOS NOMBRES</code> en asistencias históricas y planillas (recomendado)</span>
                        </label>
                    </div>

                    <div id="mn-resultado" style="display:none;"></div>
                </div>
                <div class="mn-foot">
                    <span style="font-size:12px;color:#64748b;">
                        <i class="fas fa-circle-info"></i> Al llegar a 0 pendientes, este botón se ocultará automáticamente.
                    </span>
                    <div class="mn-actions">
                        <button type="button" class="mn-btn mn-btn-sec" id="mn-btn-cancelar">Cerrar</button>
                        <button type="button" class="mn-btn mn-btn-ok" id="mn-btn-aplicar" disabled>
                            <i class="fas fa-check-double"></i> 3. Aplicar Migración Ahora
                        </button>
                    </div>
                </div>
            </div>
        `;
        document.body.appendChild(overlay);

        overlay.addEventListener('click', (e) => {
            if (e.target === overlay) cerrarModal();
        });
        document.getElementById('mn-btn-cerrar').addEventListener('click', cerrarModal);
        document.getElementById('mn-btn-cancelar').addEventListener('click', cerrarModal);

        const inputFile = document.getElementById('mn-input-file');
        const btnElegir = document.getElementById('mn-btn-elegir');
        const btnSimular = document.getElementById('mn-btn-simular');
        const btnAplicar = document.getElementById('mn-btn-aplicar');

        btnElegir.addEventListener('click', () => inputFile.click());
        inputFile.addEventListener('change', () => {
            archivoSeleccionado = inputFile.files && inputFile.files[0] ? inputFile.files[0] : null;
            ultimaSimulacion = null;
            btnAplicar.disabled = true;
            const lbl = document.getElementById('mn-file-label');
            const drop = document.getElementById('mn-drop');
            if (archivoSeleccionado) {
                lbl.textContent = archivoSeleccionado.name;
                drop.classList.add('mn-has-file');
                btnSimular.disabled = false;
            } else {
                lbl.textContent = 'Ningún archivo seleccionado';
                drop.classList.remove('mn-has-file');
                btnSimular.disabled = true;
            }
            const resDiv = document.getElementById('mn-resultado');
            resDiv.style.display = 'none';
            resDiv.innerHTML = '';
        });

        btnSimular.addEventListener('click', () => ejecutarSolicitud('simular'));
        btnAplicar.addEventListener('click', () => {
            if (!archivoSeleccionado || !ultimaSimulacion) return;
            const nEmp = ultimaSimulacion.por_actualizar || 0;
            const nHist = ultimaSimulacion.total_historicos || 0;
            const ok = window.confirm(
                `¿Confirmas aplicar la separación de apellidos y nombres?\n\n` +
                `• Empleados a actualizar: ${nEmp}\n` +
                `• Registros históricos a sincronizar: ${nHist}\n\n` +
                `Se guardará un respaldo JSON automático antes de actualizar.`
            );
            if (!ok) return;
            ejecutarSolicitud('aplicar');
        });
    }

    async function cargarEstado() {
        const btn = document.getElementById('btn-migrar-nombres');
        if (!btn) return;
        try {
            const resp = await fetch(`${API}/estado`, { credentials: 'same-origin' });
            if (!resp.ok) return;
            const data = await resp.json();
            if (data.mostrar && data.pendientes > 0) {
                btn.style.display = 'inline-flex';
                const badge = document.getElementById('mig-nom-badge');
                if (badge) badge.textContent = String(data.pendientes);
            } else {
                btn.style.display = 'none';
            }
            const kTot = document.getElementById('mn-kpi-total');
            const kPen = document.getElementById('mn-kpi-pend');
            const kOk = document.getElementById('mn-kpi-ok');
            if (kTot) kTot.textContent = data.total;
            if (kPen) kPen.textContent = data.pendientes;
            if (kOk) kOk.textContent = data.migrados;
        } catch (err) {
            // Silencioso si no hay sesión aún
        }
    }

    function abrirModal() {
        inyectarEstilosYModal();
        cargarEstado();
        const ov = document.getElementById('modal-migrar-nombres');
        if (ov) ov.classList.add('mn-open');
    }

    function cerrarModal() {
        const ov = document.getElementById('modal-migrar-nombres');
        if (ov) ov.classList.remove('mn-open');
    }

    async function ejecutarSolicitud(modo) {
        if (!archivoSeleccionado) return;
        const btnSim = document.getElementById('mn-btn-simular');
        const btnApl = document.getElementById('mn-btn-aplicar');
        const resDiv = document.getElementById('mn-resultado');
        const chkHist = document.getElementById('mn-chk-historicos');

        const fd = new FormData();
        fd.append('archivo', archivoSeleccionado);
        fd.append('sin_historicos', chkHist && !chkHist.checked ? '1' : '0');

        btnSim.disabled = true;
        btnApl.disabled = true;
        resDiv.style.display = 'block';
        resDiv.innerHTML = `<div class="mn-alert mn-alert-warn"><i class="fas fa-spinner fa-spin"></i> ${modo === 'simular' ? 'Validando Excel y simulando cambios...' : 'Aplicando migración y sincronizando registros...'}</div>`;

        try {
            const resp = await fetch(`${API}/${modo}`, {
                method: 'POST',
                body: fd,
                credentials: 'same-origin',
            });
            const data = await resp.json();

            if (!resp.ok || !data.success) {
                const errs = Array.isArray(data.errores) && data.errores.length
                    ? '<ul style="margin:6px 0 0 18px;padding:0;">' + data.errores.map(e => `<li>${esc(e)}</li>`).join('') + '</ul>'
                    : '';
                resDiv.innerHTML = `<div class="mn-alert mn-alert-err"><strong>${esc(data.error || 'Error en la operación')}</strong>${errs}</div>`;
                btnSim.disabled = false;
                return;
            }

            const chipsHist = Object.entries(data.historicos_por_tabla || {})
                .filter(([, cnt]) => cnt > 0)
                .map(([tab, cnt]) => `<span class="mn-chip">${esc(tab)}: ${cnt}</span>`)
                .join('');

            const tablaHtml = (data.muestra && data.muestra.length)
                ? `
                    <div class="mn-table-wrap">
                        <table class="mn-table">
                            <thead>
                                <tr>
                                    <th>ID</th>
                                    <th>Antes (BD actual)</th>
                                    <th>Apellidos (nuevo)</th>
                                    <th>Nombres (nuevo)</th>
                                </tr>
                            </thead>
                            <tbody>
                                ${data.muestra.map(r => `
                                    <tr>
                                        <td>${esc(r.id_empleado)}</td>
                                        <td>${esc(r.antes)}</td>
                                        <td><b>${esc(r.apellidos)}</b></td>
                                        <td>${esc(r.nombres)}</td>
                                    </tr>
                                `).join('')}
                            </tbody>
                        </table>
                    </div>
                    ${data.hay_mas_muestra ? '<div style="font-size:11.5px;color:#64748b;margin-top:4px;">Mostrando los primeros 60 registros de la vista previa.</div>' : ''}
                `
                : '';

            if (modo === 'simular') {
                ultimaSimulacion = data;
                resDiv.innerHTML = `
                    <div class="mn-alert mn-alert-warn">
                        <strong><i class="fas fa-eye"></i> Simulación lista (NO se ha modificado la base de datos):</strong><br>
                        • Filas válidas en Excel: <b>${data.total_excel}</b> | Empleados por actualizar: <b>${data.por_actualizar}</b> | Ya actualizados: <b>${data.sin_cambios}</b><br>
                        • Registros históricos por sincronizar: <b>${data.total_historicos}</b>
                        ${chipsHist ? `<div class="mn-chips">${chipsHist}</div>` : ''}
                    </div>
                    ${tablaHtml}
                `;
                btnSim.disabled = false;
                btnApl.disabled = (data.por_actualizar === 0 && data.total_historicos === 0);
            } else {
                ultimaSimulacion = null;
                resDiv.innerHTML = `
                    <div class="mn-alert mn-alert-ok">
                        <strong><i class="fas fa-circle-check"></i> ¡Migración aplicada correctamente!</strong><br>
                        • Empleados actualizados: <b>${data.por_actualizar}</b> | Sin cambios: <b>${data.sin_cambios}</b><br>
                        • Registros históricos sincronizados: <b>${data.total_historicos}</b>
                        ${data.backup_archivo ? `<br>• Respaldo guardado en servidor: <code>${esc(data.backup_archivo)}</code>` : ''}
                        ${chipsHist ? `<div class="mn-chips">${chipsHist}</div>` : ''}
                    </div>
                    ${tablaHtml}
                `;
                await cargarEstado();
                if (typeof window.recargarListaEmpleados === 'function') {
                    try { window.recargarListaEmpleados(); } catch (_) {}
                }
            }
        } catch (err) {
            resDiv.innerHTML = `<div class="mn-alert mn-alert-err">Error de conexión: ${esc(err.message || err)}</div>`;
            btnSim.disabled = false;
        }
    }

    document.addEventListener('DOMContentLoaded', () => {
        const btn = document.getElementById('btn-migrar-nombres');
        if (btn) {
            btn.addEventListener('click', abrirModal);
            cargarEstado();
        }
    });
})();
