/* ============================================================================
   BENEFICIOS SOCIALES (GRATIFICACIONES JUL/DIC, CTS MAY/NOV) Y LIQUIDACIONES POR CESE
   Se acopla de forma modular al módulo de Planilla (planilla_pagos.js)
   ============================================================================ */
(function () {
    const MOTIVOS_CESE = {
        RENUNCIA: 'Renuncia Voluntaria',
        VENCIMIENTO_CONTRATO: 'Vencimiento / No Renovación',
        MUTUO_DISENSO: 'Mutuo Disenso',
        DESPIDO_ARBITRARIO: 'Despido Arbitrario (Indemniz.)',
        DESPIDO_FALTA_GRAVE: 'Despido por Falta Grave',
        PERIODO_PRUEBA: 'No Superó Periodo Prueba',
        FALLECIMIENTO: 'Fallecimiento',
    };

    const st = {
        benCargado: false,
        benPeriodos: [],
        benPeriodoId: null,
        benData: null,
        benQ: '',
        benArea: '',
        liqCargado: false,
        liqItems: [],
        liqEmps: [],
        liqQ: '',
        liqMotivo: '',
    };

    function esc(s) {
        return String(s == null ? '' : s)
            .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
    }

    function money(n) {
        const v = Number(n || 0);
        return 'S/ ' + v.toLocaleString('es-PE', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    }

    function toast(msg, tipo) {
        if (typeof window.mostrarToast === 'function') {
            window.mostrarToast(msg, tipo || 'info');
            return;
        }
        const div = document.createElement('div');
        div.style.cssText = 'position:fixed;bottom:22px;right:22px;z-index:200000;padding:12px 18px;border-radius:11px;font-weight:600;font-size:.86rem;color:#fff;box-shadow:0 10px 28px rgba(0,0,0,.22);background:' +
            (tipo === 'error' ? '#dc2626' : (tipo === 'success' ? '#059669' : '#0284c7'));
        div.textContent = msg;
        document.body.appendChild(div);
        setTimeout(() => div.remove(), 3500);
    }

    async function apiJson(url, opts) {
        const res = await fetch(url, Object.assign({ headers: { 'Content-Type': 'application/json' } }, opts || {}));
        const body = await res.json().catch(() => ({}));
        if (!res.ok) throw new Error(body.error || body.mensaje || ('Error HTTP ' + res.status));
        return body;
    }

    function cerrarModal() {
        const m = document.getElementById('pl-modal-activo');
        if (m) m.remove();
    }

    function abrirModal(titulo, icono, cuerpoHtml, botonesHtml, maxWidth) {
        cerrarModal();
        const ov = document.createElement('div');
        ov.className = 'pl-modal-overlay';
        ov.id = 'pl-modal-activo';
        ov.innerHTML = `<div class="pl-modal" style="${maxWidth ? 'max-width:' + maxWidth : ''}">
            <div class="pl-modal-head">
                <h3><i class="fas ${icono}"></i> ${esc(titulo)}</h3>
                <button type="button" class="pl-modal-close" id="pl-modal-x">&times;</button>
            </div>
            <div class="pl-modal-body">${cuerpoHtml}</div>
            <div class="pl-modal-foot">${botonesHtml}</div>
        </div>`;
        document.body.appendChild(ov);
        document.getElementById('pl-modal-x').addEventListener('click', cerrarModal);
        ov.addEventListener('click', (e) => { if (e.target === ov) cerrarModal(); });
        return ov;
    }

    // =========================================================================
    // 1. PESTAÑA GRATIFICACIONES (JUL/DIC) Y CTS (MAY/NOV)
    // =========================================================================
    async function cargarBeneficios(selId, container) {
        const box = container || document.getElementById('pl-tab-content');
        if (!box) return;
        box.innerHTML = '<div class="pl-empty" style="padding:32px;"><i class="fas fa-spinner fa-spin" style="font-size:1.8rem;"></i><p>Cargando Gratificaciones y CTS...</p></div>';
        try {
            const res = await apiJson('/api/planilla/beneficios/periodos');
            st.benPeriodos = res.periodos || [];
            st.benCargado = true;
            const pid = selId || st.benPeriodoId || (st.benPeriodos[0] && st.benPeriodos[0].id) || null;
            st.benPeriodoId = pid;
            if (pid) {
                st.benData = await apiJson('/api/planilla/beneficios/periodos/' + pid);
            } else {
                st.benData = null;
            }
            renderBeneficios(box);
        } catch (err) {
            toast(err.message, 'error');
            box.innerHTML = `<div class="pl-empty"><p style="color:#dc2626;">${esc(err.message)}</p></div>`;
        }
    }

    function renderBeneficios(container) {
        const box = container || document.getElementById('pl-tab-content');
        if (!box) return;
        const d = st.benData;
        const per = d ? d.periodo : null;
        const tot = d ? d.totales : null;
        const esCts = per && per.tipo === 'CTS';
        const esCerrada = per && per.estado === 'CERRADA';

        let html = `
            <div class="pl-note" style="margin-bottom:14px;border-left-color:${esCts ? '#b45309' : '#3730a3'};background:${esCts ? '#fffbeb' : '#eef2ff'};color:${esCts ? '#92400e' : '#312e81'};">
                <i class="fas fa-award"></i> <b>Beneficios Sociales Semestrales (Perú):</b> Calcula automáticamente <b>Gratificaciones (Julio / Diciembre — Ley 27735 + Bonif. Extraord. 9% Ley 30334)</b> y <b>CTS (Mayo / Noviembre — D.S. 001-97-TR con 1/6 Gratificación)</b>, adaptándose al régimen configurado (General 100% / MYPE Pequeña 50%).
            </div>
            <div class="pl-period-bar" style="margin-bottom:14px;">
                <div class="pl-period-left">
                    <label style="font-weight:700;font-size:.82rem;color:#475569;"><i class="fas fa-calendar-check"></i> Beneficio:</label>
                    <select class="pl-select" id="plb-sel-per" style="min-width:240px;font-weight:700;">
                        ${st.benPeriodos.length
                            ? st.benPeriodos.map(p => `<option value="${p.id}" ${p.id === st.benPeriodoId ? 'selected' : ''}>${esc(p.nombre)} (${p.estado}) — ${money(p.neto_pagar)}</option>`).join('')
                            : '<option value="">Aún no hay Gratificaciones ni CTS generadas</option>'}
                    </select>
                    ${per ? `<span class="pl-badge ${esCerrada ? 'pl-badge-cerrada' : 'pl-badge-borrador'}">${esc(per.estado)}</span>
                             <span class="pl-badge pl-badge-info">Semestre ${esc(per.fecha_inicio)} al ${esc(per.fecha_fin)}</span>
                             <span class="pl-badge pl-badge-info">Régimen: ${esc(per.regimen_laboral)}</span>` : ''}
                </div>
                <div class="pl-header-actions">
                    <button type="button" class="pl-btn pl-btn-primary pl-btn-sm" id="plb-btn-gen">
                        <i class="fas fa-plus"></i> Generar Gratificación / CTS
                    </button>
                    ${per ? `
                        <button type="button" class="pl-btn pl-btn-success pl-btn-sm" id="plb-btn-excel"><i class="fas fa-file-excel"></i> Excel</button>
                        <button type="button" class="pl-btn pl-btn-danger pl-btn-sm" id="plb-btn-pdfs"><i class="fas fa-file-pdf"></i> Boletas PDF (2/hoja)</button>
                        ${esCerrada
                            ? `<button type="button" class="pl-btn pl-btn-warn pl-btn-sm" id="plb-btn-reabrir"><i class="fas fa-lock-open"></i> Reabrir</button>`
                            : `<button type="button" class="pl-btn pl-btn-success pl-btn-sm" id="plb-btn-cerrar"><i class="fas fa-lock"></i> Cerrar</button>
                               <button type="button" class="pl-btn pl-btn-danger pl-btn-sm" id="plb-btn-del" title="Eliminar borrador"><i class="fas fa-trash"></i></button>`}
                    ` : ''}
                </div>
            </div>`;

        if (!d) {
            html += `<div class="pl-empty">
                <i class="fas fa-award"></i>
                <h3>Sin planillas semestrales generadas</h3>
                <p>Genera en un clic la <b>Gratificación de Julio / Diciembre</b> o la <b>CTS de Mayo / Noviembre</b> para todos tus colaboradores activos.</p>
                <button type="button" class="pl-btn pl-btn-primary" id="plb-btn-gen-empty" style="margin-top:10px;"><i class="fas fa-bolt"></i> Generar primera Gratificación o CTS</button>
            </div>`;
            box.innerHTML = html;
            bindBeneficiosEvents(box);
            return;
        }

        const q = st.benQ.trim().toLowerCase();
        const items = (d.items || []).filter(x => {
            if (st.benArea && x.area !== st.benArea) return false;
            if (q && !(x.apellidos_nombres + ' ' + x.dni + ' ' + x.area + ' ' + x.cargo).toLowerCase().includes(q)) return false;
            return true;
        });

        let sBr = 0, sBo = 0, sNe = 0;
        const rowsHtml = items.map((x, idx) => {
            sBr += x.monto_bruto; sBo += (esCts ? x.descuentos : x.bonif_extra_monto); sNe += x.neto_pagar;
            return `<tr>
                <td class="ctr" style="color:#64748b;font-weight:700;">${idx + 1}</td>
                <td>
                    <div class="pl-emp-name">${esc(x.apellidos_nombres)}</div>
                    <div class="pl-emp-sub">${esc(x.dni)} · ${esc(x.area)} · Ing. ${esc(x.fecha_ingreso || '-')}</div>
                </td>
                <td class="ctr"><b>${x.meses_computables}m</b>${esCts && x.dias_computables > 0 ? ` ${x.dias_computables}d` : ''}${x.faltas_injust > 0 ? `<div style="font-size:.68rem;color:#dc2626;">F:${x.faltas_injust}d</div>` : ''}</td>
                <td class="num" title="Básico: ${money(x.sueldo_basico)} | Asig.Fam: ${money(x.asig_familiar)} | Prom.Var: ${money(x.prom_variables_6m)}${esCts ? ' | 1/6 Grati: ' + money(x.sexto_gratificacion) : ''}">
                    <b>${money(x.rem_computable)}</b>
                    ${esCts && x.sexto_gratificacion > 0 ? `<div style="font-size:.68rem;color:#b45309;">1/6 Grati: ${money(x.sexto_gratificacion)}</div>` : ''}
                </td>
                <td class="num pl-col-ing">${money(x.monto_bruto)}</td>
                <td class="num">${esCts ? (x.descuentos > 0 ? money(x.descuentos) : '—') : money(x.bonif_extra_monto)}</td>
                <td class="num pl-col-net">${money(x.neto_pagar)}</td>
                <td><div style="font-size:.75rem;font-weight:700;">${esc(x.banco || 'Sin banco')}</div><div style="font-size:.7rem;color:#64748b;">${esc(x.cuenta_cts || x.numero_cuenta || '-')}</div></td>
                <td class="ctr" style="white-space:nowrap;">
                    ${!esCerrada ? `<button type="button" class="pl-btn pl-btn-sm plb-act-edit" data-id="${x.id}" title="Editar fila"><i class="fas fa-pen"></i></button>` : ''}
                    <button type="button" class="pl-btn pl-btn-sm plb-act-pdf" data-id="${x.id}" style="color:#dc2626;border-color:#fecaca;background:#fef2f2;" title="Descargar Boleta / Constancia PDF individual"><i class="fas fa-file-pdf"></i></button>
                </td>
            </tr>`;
        }).join('');

        html += `
            <div class="pl-kpis" style="margin-bottom:14px;">
                <div class="pl-kpi"><span class="pl-kpi-lbl">Colaboradores</span><span class="pl-kpi-val">${tot.con_monto} / ${tot.trabajadores}</span><span class="pl-kpi-sub">Con derecho en este semestre</span></div>
                <div class="pl-kpi kpi-ing"><span class="pl-kpi-lbl">${esCts ? 'CTS Bruta' : 'Gratificación Bruta'}</span><span class="pl-kpi-val">${money(tot.monto_bruto)}</span><span class="pl-kpi-sub">Orden alfabético A → Z</span></div>
                <div class="pl-kpi kpi-eq"><span class="pl-kpi-lbl">${esCts ? 'Descuentos / Ret.' : 'Bonif. Extraord. 9%'}</span><span class="pl-kpi-val">${money(esCts ? tot.descuentos : tot.bonif_extra)}</span><span class="pl-kpi-sub">${esCts ? 'Retenciones judiciales' : 'Ley 30334 (inafecta AFP/ONP)'}</span></div>
                <div class="pl-kpi kpi-net"><span class="pl-kpi-lbl">${esCts ? 'Total Depósito CTS' : 'Total Neto Gratificación'}</span><span class="pl-kpi-val">${money(tot.neto_pagar)}</span><span class="pl-kpi-sub">Listo para pago bancario</span></div>
            </div>
            <div class="pl-filters">
                <div class="pl-search-box"><i class="fas fa-search"></i><input type="text" id="plb-q" placeholder="Buscar por apellido, DNI o área..." value="${esc(st.benQ)}"></div>
                <select class="pl-select" id="plb-area">
                    <option value="">Todas las áreas (${(d.areas || []).length})</option>
                    ${(d.areas || []).map(a => `<option value="${esc(a)}" ${st.benArea === a ? 'selected' : ''}>${esc(a)}</option>`).join('')}
                </select>
            </div>
            <div class="pl-table-wrap">
                <table class="pl-table">
                    <thead>
                        <tr>
                            <th class="ctr" style="width:36px;">N°</th>
                            <th>Colaborador / Ingreso</th>
                            <th class="ctr">Tiempo</th>
                            <th class="num">Rem. Computable</th>
                            <th class="num">${esCts ? 'CTS Bruta' : 'Gratificación'}</th>
                            <th class="num">${esCts ? 'Descuentos' : 'Bonif. 9%'}</th>
                            <th class="num">Neto a Pagar</th>
                            <th>Banco / Cuenta</th>
                            <th class="ctr">Acciones</th>
                        </tr>
                    </thead>
                    <tbody>${rowsHtml || '<tr><td colspan="9" style="text-align:center;padding:24px;color:#64748b;">Sin colaboradores para ese filtro.</td></tr>'}</tbody>
                    <tfoot>
                        <tr>
                            <td colspan="4">TOTALES VISIBLES (${items.length})</td>
                            <td class="num">${money(sBr)}</td>
                            <td class="num">${money(sBo)}</td>
                            <td class="num">${money(sNe)}</td>
                            <td colspan="2"></td>
                        </tr>
                    </tfoot>
                </table>
            </div>`;
        box.innerHTML = html;
        bindBeneficiosEvents(box);
    }

    function bindBeneficiosEvents(box) {
        const selP = document.getElementById('plb-sel-per');
        if (selP) selP.addEventListener('change', () => { st.benPeriodoId = Number(selP.value); cargarBeneficios(st.benPeriodoId, box); });
        const bGen = document.getElementById('plb-btn-gen');
        const bGenE = document.getElementById('plb-btn-gen-empty');
        if (bGen) bGen.addEventListener('click', () => abrirModalGenerarBeneficio(box));
        if (bGenE) bGenE.addEventListener('click', () => abrirModalGenerarBeneficio(box));

        const bEx = document.getElementById('plb-btn-excel');
        if (bEx) bEx.addEventListener('click', () => window.open(`/api/planilla/beneficios/periodos/${st.benPeriodoId}/excel`, '_blank'));
        const bPdf = document.getElementById('plb-btn-pdfs');
        if (bPdf) bPdf.addEventListener('click', abrirModalBoletasBeneficio);

        const bCer = document.getElementById('plb-btn-cerrar');
        if (bCer) bCer.addEventListener('click', async () => {
            if (!confirm('¿Cerrar esta planilla semestral?')) return;
            try { await apiJson(`/api/planilla/beneficios/periodos/${st.benPeriodoId}/estado`, { method: 'POST', body: JSON.stringify({ estado: 'CERRADA' }) }); toast('Planilla cerrada', 'success'); cargarBeneficios(st.benPeriodoId, box); }
            catch (e) { toast(e.message, 'error'); }
        });
        const bRea = document.getElementById('plb-btn-reabrir');
        if (bRea) bRea.addEventListener('click', async () => {
            if (!confirm('¿Reabrir esta planilla en borrador?')) return;
            try { await apiJson(`/api/planilla/beneficios/periodos/${st.benPeriodoId}/estado`, { method: 'POST', body: JSON.stringify({ estado: 'BORRADOR' }) }); toast('Planilla reabierta', 'success'); cargarBeneficios(st.benPeriodoId, box); }
            catch (e) { toast(e.message, 'error'); }
        });
        const bDel = document.getElementById('plb-btn-del');
        if (bDel) bDel.addEventListener('click', async () => {
            if (!confirm('¿Eliminar este borrador semestral?')) return;
            try { await apiJson(`/api/planilla/beneficios/periodos/${st.benPeriodoId}`, { method: 'DELETE' }); st.benPeriodoId = null; toast('Borrador eliminado', 'success'); cargarBeneficios(null, box); }
            catch (e) { toast(e.message, 'error'); }
        });

        const inpQ = document.getElementById('plb-q');
        if (inpQ) inpQ.addEventListener('input', () => {
            const p = inpQ.selectionStart; st.benQ = inpQ.value; renderBeneficios(box);
            const n = document.getElementById('plb-q'); if (n) { n.focus(); n.setSelectionRange(p, p); }
        });
        const fAr = document.getElementById('plb-area');
        if (fAr) fAr.addEventListener('change', () => { st.benArea = fAr.value; renderBeneficios(box); });

        box.querySelectorAll('.plb-act-pdf').forEach(b => b.addEventListener('click', () => {
            window.open(`/api/planilla/beneficios/detalle/${b.getAttribute('data-id')}/boleta_pdf`, '_blank');
        }));
        box.querySelectorAll('.plb-act-edit').forEach(b => b.addEventListener('click', () => {
            const id = Number(b.getAttribute('data-id'));
            const item = (st.benData && st.benData.items || []).find(x => x.id === id);
            if (item) abrirModalEditarBeneficio(item, box);
        }));
    }

    function abrirModalGenerarBeneficio(box) {
        const hoy = new Date();
        const cuerpo = `
            <div class="pl-note" style="margin-bottom:12px;">
                Consolida automáticamente sueldos, asignación familiar, promedios de variables (6m), faltas injustificadas (F) y 1/6 de gratificación (para CTS).
            </div>
            <div class="pl-grid-2">
                <div class="pl-field">
                    <label>Tipo de Beneficio *</label>
                    <select id="plbg-tipo">
                        <option value="GRATIFICACION">Gratificación (Julio / Diciembre)</option>
                        <option value="CTS">CTS (Mayo / Noviembre)</option>
                    </select>
                </div>
                <div class="pl-field">
                    <label>Año *</label>
                    <input type="number" id="plbg-anio" value="${hoy.getFullYear()}" min="2023" max="2035">
                </div>
                <div class="pl-field">
                    <label>Semestre *</label>
                    <select id="plbg-sem">
                        <option value="1">1.er Semestre (Julio Grati / Mayo CTS)</option>
                        <option value="2" ${hoy.getMonth() >= 6 ? 'selected' : ''}>2.do Semestre (Diciembre Grati / Noviembre CTS)</option>
                    </select>
                </div>
                <div class="pl-field">
                    <label>Régimen Laboral</label>
                    <select id="plbg-reg">
                        <option value="GENERAL">Régimen General (100%)</option>
                        <option value="MYPE_PEQUENA">MYPE Pequeña Empresa (50%)</option>
                        <option value="MYPE_MICRO">MYPE Microempresa (0%)</option>
                    </select>
                </div>
            </div>`;
        abrirModal('Generar Planilla de Gratificación o CTS', 'fa-award', cuerpo,
            '<button type="button" class="pl-btn" id="plbg-cancel">Cancelar</button><button type="button" class="pl-btn pl-btn-primary" id="plbg-run"><i class="fas fa-bolt"></i> Generar</button>', '560px');
        document.getElementById('plbg-cancel').addEventListener('click', cerrarModal);
        document.getElementById('plbg-run').addEventListener('click', async () => {
            const btn = document.getElementById('plbg-run'); btn.disabled = true; btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Calculando...';
            try {
                const res = await apiJson('/api/planilla/beneficios/generar', {
                    method: 'POST',
                    body: JSON.stringify({
                        tipo: document.getElementById('plbg-tipo').value,
                        anio: Number(document.getElementById('plbg-anio').value),
                        semestre: Number(document.getElementById('plbg-sem').value),
                        regimen_laboral: document.getElementById('plbg-reg').value,
                    }),
                });
                cerrarModal(); toast(res.mensaje, 'success'); cargarBeneficios(res.periodo_id, box);
            } catch (e) { toast(e.message, 'error'); btn.disabled = false; btn.innerHTML = '<i class="fas fa-bolt"></i> Generar'; }
        });
    }

    function abrirModalEditarBeneficio(x, box) {
        const esCts = st.benData && st.benData.periodo && st.benData.periodo.tipo === 'CTS';
        const cuerpo = `
            <div style="margin-bottom:10px;"><b>${esc(x.apellidos_nombres)}</b> · DNI ${esc(x.dni)} · ${esc(x.area)}</div>
            <div class="pl-grid-3">
                <div class="pl-field"><label>Sueldo Básico</label><input type="number" step="0.01" id="pbe-sb" value="${x.sueldo_basico}"></div>
                <div class="pl-field"><label>Asig. Familiar</label><input type="number" step="0.01" id="pbe-af" value="${x.asig_familiar}"></div>
                <div class="pl-field"><label>Prom. Variables 6m</label><input type="number" step="0.01" id="pbe-pv" value="${x.prom_variables_6m}"></div>
                ${esCts ? `<div class="pl-field"><label>1/6 Gratificación</label><input type="number" step="0.01" id="pbe-sg" value="${x.sexto_gratificacion}"></div>` : `<div class="pl-field"><label>Bonif. Extraord. (%)</label><input type="number" step="0.01" id="pbe-bp" value="${x.bonif_extra_pct}"></div>`}
                <div class="pl-field"><label>Meses Computables</label><input type="number" min="0" max="6" id="pbe-m" value="${x.meses_computables}"></div>
                ${esCts ? `<div class="pl-field"><label>Días Computables</label><input type="number" min="0" max="29" id="pbe-d" value="${x.dias_computables}"></div>` : `<div class="pl-field"><label>Faltas Injust. (F)</label><input type="number" min="0" max="180" id="pbe-f" value="${x.faltas_injust}"></div>`}
                <div class="pl-field"><label>Descuentos / Ret. Jud.</label><input type="number" step="0.01" id="pbe-desc" value="${x.descuentos}"></div>
                ${esCts ? `<div class="pl-field"><label>Cuenta CTS</label><input type="text" id="pbe-cts" value="${esc(x.cuenta_cts)}"></div>` : ''}
                <div class="pl-field" style="grid-column:1/-1;"><label>Observaciones</label><input type="text" id="pbe-obs" value="${esc(x.observaciones)}"></div>
            </div>`;
        abrirModal(`Editar ${esCts ? 'CTS' : 'Gratificación'}`, 'fa-pen', cuerpo,
            '<button type="button" class="pl-btn" id="pbe-cancel">Cancelar</button><button type="button" class="pl-btn pl-btn-primary" id="pbe-save"><i class="fas fa-save"></i> Guardar</button>', '640px');
        document.getElementById('pbe-cancel').addEventListener('click', cerrarModal);
        document.getElementById('pbe-save').addEventListener('click', async () => {
            const payload = {
                sueldo_basico: document.getElementById('pbe-sb').value,
                asig_familiar: document.getElementById('pbe-af').value,
                prom_variables_6m: document.getElementById('pbe-pv').value,
                meses_computables: document.getElementById('pbe-m').value,
                descuentos: document.getElementById('pbe-desc').value,
                observaciones: document.getElementById('pbe-obs').value,
            };
            if (esCts) {
                payload.sexto_gratificacion = document.getElementById('pbe-sg').value;
                payload.dias_computables = document.getElementById('pbe-d').value;
                payload.cuenta_cts = document.getElementById('pbe-cts').value;
            } else {
                payload.bonif_extra_pct = document.getElementById('pbe-bp').value;
                payload.faltas_injust = document.getElementById('pbe-f').value;
            }
            try {
                await apiJson(`/api/planilla/beneficios/detalle/${x.id}`, { method: 'PUT', body: JSON.stringify(payload) });
                cerrarModal(); toast('Actualizado', 'success'); cargarBeneficios(st.benPeriodoId, box);
            } catch (e) { toast(e.message, 'error'); }
        });
    }

    function abrirModalBoletasBeneficio() {
        const per = st.benData && st.benData.periodo;
        if (!per) return;
        const cuerpo = `
            <div class="pl-note" style="margin-bottom:12px;">Descarga masiva de <b>${esc(per.nombre)}</b> ordenadas de <b>A → Z</b> con Logo y Firma de la empresa.</div>
            <div style="display:flex;flex-direction:column;gap:8px;">
                <label style="display:flex;gap:10px;padding:10px;border:1.5px solid #0284c7;background:#f0f9ff;border-radius:10px;cursor:pointer;">
                    <input type="radio" name="pbbm" value="2x1" checked style="width:auto;">
                    <div><b>2 boletas por hoja A4</b><div style="font-size:.76rem;color:#475569;">2 colaboradores por hoja con línea punteada de corte al centro.</div></div>
                </label>
                <label style="display:flex;gap:10px;padding:10px;border:1px solid #cbd5e1;border-radius:10px;cursor:pointer;">
                    <input type="radio" name="pbbm" value="duplicado" style="width:auto;">
                    <div><b>Original + Cargo en 1 hoja A4</b><div style="font-size:.76rem;color:#475569;">1 hoja A4 por colaborador (arriba Original, abajo Cargo).</div></div>
                </label>
                <label style="display:flex;gap:10px;padding:10px;border:1px solid #cbd5e1;border-radius:10px;cursor:pointer;">
                    <input type="radio" name="pbbm" value="zip" style="width:auto;">
                    <div><b>Archivo ZIP (1 PDF por trabajador)</b><div style="font-size:.76rem;color:#475569;">Ideal para envío individual digital.</div></div>
                </label>
            </div>`;
        abrirModal(`Descargar Boletas PDF — ${per.nombre}`, 'fa-file-pdf', cuerpo,
            '<button type="button" class="pl-btn" id="pbbm-c">Cancelar</button><button type="button" class="pl-btn pl-btn-danger" id="pbbm-go"><i class="fas fa-download"></i> Descargar</button>', '540px');
        document.getElementById('pbbm-c').addEventListener('click', cerrarModal);
        document.getElementById('pbbm-go').addEventListener('click', () => {
            const m = (document.querySelector('input[name="pbbm"]:checked') || {}).value || '2x1';
            window.open(`/api/planilla/beneficios/periodos/${per.id}/boletas_pdf?modo=${m}`, '_blank');
            cerrarModal();
        });
    }

    // =========================================================================
    // 2. PESTAÑA LIQUIDACIONES DE BENEFICIOS SOCIALES POR CESE
    // =========================================================================
    async function cargarLiquidaciones(container) {
        const box = container || document.getElementById('pl-tab-content');
        if (!box) return;
        box.innerHTML = '<div class="pl-empty" style="padding:32px;"><i class="fas fa-spinner fa-spin" style="font-size:1.8rem;"></i><p>Cargando Liquidaciones de Cese...</p></div>';
        try {
            const res = await apiJson('/api/planilla/liquidaciones');
            st.liqItems = res.items || [];
            st.liqEmps = res.empleados || [];
            st.liqCargado = true;
            renderLiquidaciones(box);
        } catch (err) {
            toast(err.message, 'error');
            box.innerHTML = `<div class="pl-empty"><p style="color:#dc2626;">${esc(err.message)}</p></div>`;
        }
    }

    function renderLiquidaciones(container) {
        const box = container || document.getElementById('pl-tab-content');
        if (!box) return;
        const q = st.liqQ.trim().toLowerCase();
        const items = (st.liqItems || []).filter(x => {
            if (st.liqMotivo && x.motivo_cese !== st.liqMotivo) return false;
            if (q && !(x.apellidos_nombres + ' ' + x.dni + ' ' + x.codigo + ' ' + x.area).toLowerCase().includes(q)) return false;
            return true;
        });

        const totNeto = st.liqItems.filter(x => x.estado !== 'ANULADA').reduce((a, b) => a + Number(b.neto_liquidacion || 0), 0);
        const nBorr = st.liqItems.filter(x => x.estado === 'BORRADOR').length;
        const nPag = st.liqItems.filter(x => x.estado === 'PAGADA').length;

        const rowsHtml = items.map(x => {
            const estCls = x.estado === 'PAGADA' ? 'background:#dcfce7;color:#166534;' : (x.estado === 'ANULADA' ? 'background:#fee2e2;color:#991b1b;' : 'background:#fef3c7;color:#92400e;');
            return `<tr>
                <td>
                    <b>${esc(x.codigo)}</b>
                    <div style="font-size:.7rem;color:#64748b;">Cese: ${esc(x.fecha_cese)}</div>
                </td>
                <td>
                    <div class="pl-emp-name">${esc(x.apellidos_nombres)}</div>
                    <div class="pl-emp-sub">${esc(x.dni)} · ${esc(x.area)} · ${x.tiempo_servicio_anios}a ${x.tiempo_servicio_meses}m ${x.tiempo_servicio_dias}d</div>
                    ${x.equipos_pendientes_devolver ? `<div style="font-size:.69rem;color:#dc2626;font-weight:700;margin-top:2px;"><i class="fas fa-triangle-exclamation"></i> Equipos sin devolver: ${esc(x.equipos_pendientes_devolver.slice(0, 60))}</div>` : ''}
                </td>
                <td><span class="pl-badge pl-badge-info">${esc(MOTIVOS_CESE[x.motivo_cese] || x.motivo_cese)}</span></td>
                <td class="num" title="Vac. Venc: ${money(x.vac_vencidas_monto)} | Vac. Truncas: ${money(x.vac_truncas_monto)} | Grati+9%: ${money(x.grati_trunca_monto + x.grati_bonif_extra_monto)} | CTS: ${money(x.cts_trunca_monto)} | Indem: ${money(x.indemnizacion_despido)}">
                    ${money(x.total_ingresos)}
                    ${x.indemnizacion_despido > 0 ? `<div style="font-size:.68rem;color:#b45309;font-weight:700;">Indem: ${money(x.indemnizacion_despido)}</div>` : ''}
                </td>
                <td class="num pl-col-desc" title="AFP/ONP: ${money(x.vac_afp_onp_desc)} | Equipos: ${money(x.desc_equipos_moviles)} | Adelantos: ${money(x.desc_adelantos)}">
                    ${money(x.total_descuentos)}
                    ${x.desc_equipos_moviles > 0 ? `<div style="font-size:.68rem;color:#dc2626;">Eq: ${money(x.desc_equipos_moviles)}</div>` : ''}
                </td>
                <td class="num pl-col-net">${money(x.neto_liquidacion)}</td>
                <td class="ctr"><span class="pl-badge" style="${estCls}">${esc(x.estado)}</span></td>
                <td class="ctr" style="white-space:nowrap;">
                    <button type="button" class="pl-btn pl-btn-danger pl-btn-sm pll-pdf" data-id="${x.id}" data-doc="paquete" title="Descargar Paquete Completo de Cese (Liquidación + Certificado de Trabajo + Carta CTS en 1 PDF)"><i class="fas fa-folder-open"></i> 3-en-1</button>
                    <button type="button" class="pl-btn pl-btn-sm pll-pdf" data-id="${x.id}" data-doc="liquidacion" title="Hoja de Liquidación PDF"><i class="fas fa-file-invoice-dollar"></i></button>
                    <button type="button" class="pl-btn pl-btn-sm pll-pdf" data-id="${x.id}" data-doc="certificado" title="Certificado de Trabajo PDF"><i class="fas fa-certificate"></i></button>
                    <button type="button" class="pl-btn pl-btn-sm pll-pdf" data-id="${x.id}" data-doc="carta_cts" title="Carta de Liberación CTS PDF"><i class="fas fa-envelope-open-text"></i></button>
                    ${x.estado === 'BORRADOR' ? `
                        <button type="button" class="pl-btn pl-btn-success pl-btn-sm pll-pagar" data-id="${x.id}" title="Marcar como PAGADA (cierra deudas de equipos)"><i class="fas fa-check"></i></button>
                        <button type="button" class="pl-btn pl-btn-danger pl-btn-sm pll-del" data-id="${x.id}" title="Eliminar borrador"><i class="fas fa-trash"></i></button>
                    ` : ''}
                </td>
            </tr>`;
        }).join('');

        box.innerHTML = `
            <div class="pl-note" style="margin-bottom:14px;border-left-color:#dc2626;background:#fef2f2;color:#7f1d1d;">
                <i class="fas fa-scale-balanced"></i> <b>Liquidación de Beneficios Sociales por Cese (Plazo legal: 48 horas):</b> Contempla <b>Renuncia, Vencimiento de Contrato, Mutuo Disenso, Despido Arbitrario (con Indemnización legal), Falta Grave, Periodo de Prueba y Fallecimiento</b>. Cruza automáticamente <b>Equipos Móviles</b> sin devolver y cuotas pendientes, y emite el <b>Paquete Legal 3-en-1</b> (Hoja de Liquidación + Certificado de Trabajo + Carta de Liberación CTS).
            </div>
            <div class="pl-kpis" style="margin-bottom:14px;">
                <div class="pl-kpi"><span class="pl-kpi-lbl">Total Liquidaciones</span><span class="pl-kpi-val">${st.liqItems.length}</span><span class="pl-kpi-sub">Histórico de ceses registrados</span></div>
                <div class="pl-kpi kpi-eq"><span class="pl-kpi-lbl">En Borrador</span><span class="pl-kpi-val">${nBorr}</span><span class="pl-kpi-sub">Pendientes de pago / firma</span></div>
                <div class="pl-kpi kpi-ing"><span class="pl-kpi-lbl">Pagadas</span><span class="pl-kpi-val">${nPag}</span><span class="pl-kpi-sub">Liquidadas y cerradas</span></div>
                <div class="pl-kpi kpi-net"><span class="pl-kpi-lbl">Total Liquidado</span><span class="pl-kpi-val">${money(totNeto)}</span><span class="pl-kpi-sub">Suma neta de liquidaciones</span></div>
            </div>
            <div class="pl-filters" style="justify-content:space-between;">
                <div style="display:flex;flex-wrap:wrap;gap:8px;flex:1;min-width:260px;">
                    <div class="pl-search-box" style="max-width:290px;"><i class="fas fa-search"></i><input type="text" id="pll-q" placeholder="Buscar por apellido, DNI o código..." value="${esc(st.liqQ)}"></div>
                    <select class="pl-select" id="pll-motivo">
                        <option value="">Todos los motivos de cese</option>
                        ${Object.entries(MOTIVOS_CESE).map(([k, v]) => `<option value="${k}" ${st.liqMotivo === k ? 'selected' : ''}>${esc(v)}</option>`).join('')}
                    </select>
                </div>
                <button type="button" class="pl-btn pl-btn-primary" id="pll-btn-nueva">
                    <i class="fas fa-user-minus"></i> + Nueva Liquidación por Cese
                </button>
            </div>
            <div class="pl-table-wrap">
                <table class="pl-table">
                    <thead>
                        <tr>
                            <th>Código / Cese</th>
                            <th>Colaborador / Tiempo Servicio</th>
                            <th>Motivo de Cese</th>
                            <th class="num">Tot. Beneficios</th>
                            <th class="num">Descuentos</th>
                            <th class="num">Neto a Pagar</th>
                            <th class="ctr">Estado</th>
                            <th class="ctr">Documentos PDF y Acciones</th>
                        </tr>
                    </thead>
                    <tbody>${rowsHtml || '<tr><td colspan="8" style="text-align:center;padding:30px;color:#64748b;">Aún no hay liquidaciones por cese registradas. Pulsa <b>"+ Nueva Liquidación por Cese"</b> para calcular una en segundos.</td></tr>'}</tbody>
                </table>
            </div>`;

        const inpQ = document.getElementById('pll-q');
        if (inpQ) inpQ.addEventListener('input', () => {
            const p = inpQ.selectionStart; st.liqQ = inpQ.value; renderLiquidaciones(box);
            const n = document.getElementById('pll-q'); if (n) { n.focus(); n.setSelectionRange(p, p); }
        });
        const fMot = document.getElementById('pll-motivo');
        if (fMot) fMot.addEventListener('change', () => { st.liqMotivo = fMot.value; renderLiquidaciones(box); });
        const btnN = document.getElementById('pll-btn-nueva');
        if (btnN) btnN.addEventListener('click', () => abrirModalNuevaLiquidacion(box));

        box.querySelectorAll('.pll-pdf').forEach(b => b.addEventListener('click', () => {
            window.open(`/api/planilla/liquidaciones/${b.getAttribute('data-id')}/pdf/${b.getAttribute('data-doc')}`, '_blank');
        }));
        box.querySelectorAll('.pll-pagar').forEach(b => b.addEventListener('click', async () => {
            if (!confirm('¿Marcar esta liquidación como PAGADA? Si incluye descuentos de Equipos Móviles, esas incidencias se marcarán como DESCONTADO.')) return;
            try { await apiJson(`/api/planilla/liquidaciones/${b.getAttribute('data-id')}/estado`, { method: 'POST', body: JSON.stringify({ estado: 'PAGADA' }) }); toast('Liquidación marcada como PAGADA', 'success'); cargarLiquidaciones(box); }
            catch (e) { toast(e.message, 'error'); }
        }));
        box.querySelectorAll('.pll-del').forEach(b => b.addEventListener('click', async () => {
            if (!confirm('¿Eliminar este borrador de liquidación?')) return;
            try { await apiJson(`/api/planilla/liquidaciones/${b.getAttribute('data-id')}`, { method: 'DELETE' }); toast('Borrador eliminado', 'success'); cargarLiquidaciones(box); }
            catch (e) { toast(e.message, 'error'); }
        }));
    }

    const NOTAS_MOTIVO_CESE = {
        RENUNCIA: '<b>Renuncia Voluntaria:</b> Corresponden todos los beneficios devengados (Vacaciones vencidas y truncas, Gratificación trunca + 9% y CTS trunca). No genera indemnización.',
        VENCIMIENTO_CONTRATO: '<b>Vencimiento / No Renovación de Contrato:</b> Corresponden los mismos beneficios sociales devengados por el tiempo laborado. No genera indemnización.',
        MUTUO_DISENSO: '<b>Mutuo Disenso:</b> Beneficios sociales devengados. Si acordaron una <i>Suma Graciosa / Incentivo</i> (Art. 57° D.S. 001-97-TR, inafecta a AFP/ONP), ingrésala en <b>Otros Ingresos</b>.',
        DESPIDO_ARBITRARIO: '<b>Despido Arbitrario (Con Indemnización Legal):</b> Además de los beneficios devengados, suma automáticamente la <b>Indemnización por Despido Arbitrario</b> (1.5 sueldos/año en Indeterminado o 1.5 sueldos/mes restante en Plazo Fijo, tope 12 sueldos; si superó 3 meses de prueba).',
        DESPIDO_FALTA_GRAVE: '<b>Despido por Falta Grave:</b> Corresponden beneficios sociales devengados sin indemnización. (Art. 51° D.S. 001-97-TR: si hubo perjuicio económico y demanda en 30 días, puede retenerse la Carta de Liberación CTS).',
        PERIODO_PRUEBA: '<b>No Superación de Periodo de Prueba (&lt;3m):</b> Sin indemnización. Si laboró menos de 1 mes completo, solo corresponden días trabajados (sin CTS ni vacaciones truncas).',
        FALLECIMIENTO: '<b>Fallecimiento del Trabajador:</b> Beneficios sociales devengados entregados a herederos legales (sucesión intestada/testamento). Sin indemnización.',
    };

    function abrirModalNuevaLiquidacion(box) {
        const hoyIso = new Date().toISOString().slice(0, 10);
        let simActual = null;

        const cuerpo = `
            <div class="pl-grid-4" style="margin-bottom:10px;">
                <div class="pl-field" style="grid-column: span 2;">
                    <label>Colaborador *</label>
                    <select id="liq-emp-id">
                        <option value="">— Selecciona o busca colaborador —</option>
                        ${st.liqEmps.map(e => `<option value="${e.id}">${esc(e.nombre)} (${esc(e.dni)}) · ${esc(e.area)} [${esc(e.estado)}]</option>`).join('')}
                    </select>
                </div>
                <div class="pl-field">
                    <label>Motivo de Cese *</label>
                    <select id="liq-motivo">
                        ${Object.entries(MOTIVOS_CESE).map(([k, v]) => `<option value="${k}">${esc(v)}</option>`).join('')}
                    </select>
                </div>
                <div class="pl-field">
                    <label>Fecha de Cese *</label>
                    <input type="date" id="liq-fcese" value="${hoyIso}">
                </div>
                <div class="pl-field">
                    <label>Tipo de Contrato (Auto)</label>
                    <select id="liq-tcont">
                        <option value="PLAZO_FIJO">Plazo Fijo (Modalidad)</option>
                        <option value="INDETERMINADO">Plazo Indeterminado</option>
                    </select>
                </div>
                <div class="pl-field">
                    <label>Fin de Contrato (si Plazo Fijo)</label>
                    <input type="date" id="liq-ffin">
                </div>
                <div class="pl-field">
                    <label>Vac. Vencidas (Auto del Kardex)</label>
                    <input type="number" min="0" max="120" id="liq-vv-dias" value="" placeholder="Auto">
                </div>
                <div class="pl-field" style="justify-content:flex-end;">
                    <button type="button" class="pl-btn pl-btn-primary" id="liq-btn-sim"><i class="fas fa-calculator"></i> Recalcular</button>
                </div>
            </div>
            <div id="liq-motivo-info" class="pl-note" style="margin-bottom:10px;font-size:.78rem;">${NOTAS_MOTIVO_CESE.RENUNCIA}</div>
            <div id="liq-sim-box">
                <div class="pl-note">Selecciona un colaborador para autocompletar automáticamente su <b>Tipo de Contrato</b>, <b>Vacaciones Vencidas del Kardex</b>, <b>Beneficios Truncos</b> y <b>Cruce de Equipos Móviles</b>.</div>
            </div>`;

        abrirModal('Nueva Liquidación de Beneficios Sociales por Cese', 'fa-scale-balanced', cuerpo,
            '<button type="button" class="pl-btn" id="liq-cancel">Cancelar</button><button type="button" class="pl-btn pl-btn-success" id="liq-guardar" disabled><i class="fas fa-save"></i> Guardar Liquidación y Generar PDFs</button>', '940px');

        const selEmp = document.getElementById('liq-emp-id');
        const selMot = document.getElementById('liq-motivo');
        const selTc = document.getElementById('liq-tcont');
        const inpFcese = document.getElementById('liq-fcese');
        const inpFfin = document.getElementById('liq-ffin');
        const inpVv = document.getElementById('liq-vv-dias');

        const updNotaMotivo = () => {
            const boxM = document.getElementById('liq-motivo-info');
            if (boxM) boxM.innerHTML = NOTAS_MOTIVO_CESE[selMot.value] || '';
        };

        const recalcTotModal = () => {
            const g = id => Number((document.getElementById(id) || {}).value || 0);
            const ti = g('ls-vvm') + g('ls-vtm') + g('ls-gm') + g('ls-gb') + g('ls-cts') + g('ls-remp') + g('ls-movp') + g('ls-ind') + g('ls-otri');
            const td = g('ls-pen') + g('ls-eq') + g('ls-ad') + g('ls-jud') + g('ls-otrd');
            const nt = Math.max(0, ti - td);
            const el = document.getElementById('liq-tot-live');
            if (el) el.innerHTML = `<span><b>Ingresos:</b> ${money(ti)}</span> · <span><b>Descuentos:</b> ${money(td)}</span> · <span style="font-size:1.05rem;color:#1d4ed8;"><b>NETO A PAGAR: ${money(nt)}</b></span>`;
        };

        const ejecutarSim = async (usarVacAuto) => {
            const eid = selEmp.value;
            if (!eid) return;
            const sb = document.getElementById('liq-sim-box');
            sb.innerHTML = '<div style="padding:18px;text-align:center;color:#64748b;"><i class="fas fa-spinner fa-spin"></i> Autocompletando desde Kardex de Vacaciones, Planillas y Equipos Móviles...</div>';
            try {
                const bodyReq = {
                    empleado_id: Number(eid),
                    fecha_cese: inpFcese.value,
                    motivo_cese: selMot.value,
                    tipo_contrato: selTc.value,
                    fecha_fin_contrato: inpFfin.value || null,
                };
                if (!usarVacAuto && inpVv.value !== '') {
                    bodyReq.vac_vencidas_dias = Number(inpVv.value);
                }
                const res = await apiJson('/api/planilla/liquidaciones/simular', {
                    method: 'POST',
                    body: JSON.stringify(bodyReq),
                });
                const s = res.simulacion;
                simActual = s;
                if (usarVacAuto) {
                    inpVv.value = s.vac_vencidas_dias;
                }
                document.getElementById('liq-guardar').disabled = false;

                sb.innerHTML = `
                    <div style="display:flex;flex-wrap:wrap;gap:10px;background:#f8fafc;padding:9px 12px;border-radius:10px;border:1px solid #e2e8f0;font-size:.78rem;margin-bottom:10px;">
                        <span><b>Ingreso:</b> ${esc(s.fecha_ingreso)}</span> ·
                        <span><b>Tiempo servicio:</b> ${s.tiempo_servicio_anios}a ${s.tiempo_servicio_meses}m ${s.tiempo_servicio_dias}d</span> ·
                        <span><b>Rem. Computable:</b> ${money(s.rem_computable)}</span> ·
                        <span><b>Kardex Vac.:</b> ${s.vac_gozados_kardex || 0}d gozados / <b>${s.vac_vencidas_auto || 0}d vencidos pend.</b></span> ·
                        <span><b>Régimen:</b> ${esc(s.regimen_laboral)} / ${esc(s.regimen_pension)}</span>
                        ${!s.cumple_1_mes ? '<span style="color:#b45309;font-weight:700;">· Menos de 1 mes (sin CTS ni vac. truncas)</span>' : ''}
                    </div>
                    ${s.alerta_triple_vac ? `
                        <div class="pl-note" style="border-left-color:#d97706;background:#fffbeb;color:#92400e;margin-bottom:10px;">
                            <b><i class="fas fa-triangle-exclamation"></i> Alerta Triple Vacacional (Art. 23° D.L. 713):</b> Acumula <b>${s.vac_vencidas_auto} días</b> vencidos (&gt; 1 periodo sin gozar). Verifica si corresponde añadir indemnización vacacional en <b>Otros Ingresos</b>.
                        </div>` : ''}
                    ${(s.equipos_pendientes_lista && s.equipos_pendientes_lista.length) ? `
                        <div class="pl-note" style="border-left-color:#dc2626;background:#fef2f2;color:#991b1b;margin-bottom:10px;">
                            <b><i class="fas fa-mobile-screen-button"></i> ¡ATENCIÓN! Equipos Móviles aún asignados sin devolver:</b>
                            ${esc(s.equipos_pendientes_lista.join(' · '))}. Solicita la devolución antes de entregar la liquidación.
                        </div>` : ''}
                    <div class="pl-form-sec">Beneficios Sociales e Ingresos al Cese (editables antes de guardar)</div>
                    <div class="pl-grid-4" style="margin:8px 0 12px;">
                        <div class="pl-field"><label>Vac. Vencidas (${s.vac_vencidas_dias}d)</label><input type="number" step="0.01" class="ls-num" id="ls-vvm" value="${s.vac_vencidas_monto}"></div>
                        <div class="pl-field"><label>Vac. Truncas (${s.vac_truncas_meses}m ${s.vac_truncas_dias}d)</label><input type="number" step="0.01" class="ls-num" id="ls-vtm" value="${s.vac_truncas_monto}"></div>
                        <div class="pl-field"><label>Grati. Trunca (${s.grati_trunca_meses}m)</label><input type="number" step="0.01" class="ls-num" id="ls-gm" value="${s.grati_trunca_monto}"></div>
                        <div class="pl-field"><label>Bonif. Extraord. 9%</label><input type="number" step="0.01" class="ls-num" id="ls-gb" value="${s.grati_bonif_extra_monto}"></div>
                        <div class="pl-field"><label>CTS Trunca (${s.cts_trunca_meses}m ${s.cts_trunca_dias}d)</label><input type="number" step="0.01" class="ls-num" id="ls-cts" value="${s.cts_trunca_monto}"></div>
                        <div class="pl-field"><label>Indemnización Despido</label><input type="number" step="0.01" class="ls-num" id="ls-ind" value="${s.indemnizacion_despido}"></div>
                        <div class="pl-field"><label>Rem. Días Pendientes</label><input type="number" step="0.01" class="ls-num" id="ls-remp" value="${s.rem_pendiente_monto}"></div>
                        <div class="pl-field"><label>Pasajes/Viát. Pendientes</label><input type="number" step="0.01" class="ls-num" id="ls-movp" value="${s.movilidad_pendiente}"></div>
                        <div class="pl-field"><label>Otros Ingresos</label><input type="number" step="0.01" class="ls-num" id="ls-otri" value="${s.otros_ingresos}"></div>
                    </div>
                    <div class="pl-form-sec">Descuentos de Ley y Deducciones</div>
                    <div class="pl-grid-4" style="margin:8px 0 12px;">
                        <div class="pl-field"><label>AFP / ONP (sobre Vac.)</label><input type="number" step="0.01" class="ls-num" id="ls-pen" value="${s.vac_afp_onp_desc}"></div>
                        <div class="pl-field"><label>Saldo Equipos Móviles</label><input type="number" step="0.01" class="ls-num" id="ls-eq" value="${s.desc_equipos_moviles}"></div>
                        <div class="pl-field"><label>Adelantos Pendientes</label><input type="number" step="0.01" class="ls-num" id="ls-ad" value="${s.desc_adelantos}"></div>
                        <div class="pl-field"><label>Retención Judicial</label><input type="number" step="0.01" class="ls-num" id="ls-jud" value="${s.desc_retencion_judicial}"></div>
                        <div class="pl-field"><label>Otros Descuentos</label><input type="number" step="0.01" class="ls-num" id="ls-otrd" value="${s.otros_descuentos}"></div>
                        <div class="pl-field"><label>Banco CTS (Carta Lib.)</label><input type="text" id="ls-bcts" value="${esc(s.banco_cts)}" placeholder="Ej: BCP / BBVA / Interbank"></div>
                        <div class="pl-field" style="grid-column: span 2;"><label>Observaciones</label><input type="text" id="ls-obs" placeholder="Notas legales o detalle..."></div>
                    </div>
                    ${s.desc_equipos_detalle ? `<div style="font-size:.75rem;color:#92400e;margin-bottom:8px;"><b>Detalle cuotas equipos:</b> ${esc(s.desc_equipos_detalle)}</div>` : ''}
                    <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;padding:10px 14px;background:#e0f2fe;border:1px solid #7dd3fc;border-radius:10px;">
                        <label style="display:flex;align-items:center;gap:6px;font-size:.8rem;font-weight:700;color:#0f172a;cursor:pointer;">
                            <input type="checkbox" id="ls-marcar-cese" checked style="width:auto;"> Marcar colaborador como CESADO con esta fecha
                        </label>
                        <div id="liq-tot-live" style="font-size:.86rem;"></div>
                    </div>`;
                sb.querySelectorAll('.ls-num').forEach(inp => inp.addEventListener('input', recalcTotModal));
                recalcTotModal();
            } catch (e) {
                sb.innerHTML = `<div class="pl-note" style="border-left-color:#dc2626;background:#fef2f2;color:#991b1b;">${esc(e.message)}</div>`;
            }
        };

        let _syncingTc = false;
        document.getElementById('liq-btn-sim').addEventListener('click', () => ejecutarSim(false));
        selEmp.addEventListener('change', () => {
            if (!selEmp.value) return;
            const empObj = st.liqEmps.find(e => String(e.id) === String(selEmp.value));
            if (empObj && empObj.tipo_contrato) {
                _syncingTc = true;
                selTc.value = empObj.tipo_contrato;
                selTc.dispatchEvent(new Event('change', { bubbles: true }));
                _syncingTc = false;
            }
            ejecutarSim(true);
        });
        selMot.addEventListener('change', () => { updNotaMotivo(); if (selEmp.value) ejecutarSim(false); });
        inpFcese.addEventListener('change', () => { if (selEmp.value) ejecutarSim(true); });
        selTc.addEventListener('change', () => { if (!_syncingTc && selEmp.value) ejecutarSim(false); });
        inpFfin.addEventListener('change', () => { if (selEmp.value) ejecutarSim(false); });
        inpVv.addEventListener('change', () => { if (selEmp.value) ejecutarSim(false); });
        document.getElementById('liq-cancel').addEventListener('click', cerrarModal);

        document.getElementById('liq-guardar').addEventListener('click', async () => {
            if (!simActual) return;
            const btn = document.getElementById('liq-guardar');
            btn.disabled = true; btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Guardando...';
            try {
                const payload = {
                    empleado_id: Number(selEmp.value),
                    fecha_cese: document.getElementById('liq-fcese').value,
                    motivo_cese: document.getElementById('liq-motivo').value,
                    tipo_contrato: document.getElementById('liq-tcont').value,
                    fecha_fin_contrato: document.getElementById('liq-ffin').value || null,
                    vac_vencidas_dias: Number(document.getElementById('liq-vv-dias').value || 0),
                    vac_vencidas_monto: Number(document.getElementById('ls-vvm').value || 0),
                    vac_truncas_monto: Number(document.getElementById('ls-vtm').value || 0),
                    grati_trunca_monto: Number(document.getElementById('ls-gm').value || 0),
                    grati_bonif_extra_monto: Number(document.getElementById('ls-gb').value || 0),
                    cts_trunca_monto: Number(document.getElementById('ls-cts').value || 0),
                    indemnizacion_despido: Number(document.getElementById('ls-ind').value || 0),
                    rem_pendiente_monto: Number(document.getElementById('ls-remp').value || 0),
                    movilidad_pendiente: Number(document.getElementById('ls-movp').value || 0),
                    otros_ingresos: Number(document.getElementById('ls-otri').value || 0),
                    vac_afp_onp_desc: Number(document.getElementById('ls-pen').value || 0),
                    desc_equipos_moviles: Number(document.getElementById('ls-eq').value || 0),
                    desc_adelantos: Number(document.getElementById('ls-ad').value || 0),
                    desc_retencion_judicial: Number(document.getElementById('ls-jud').value || 0),
                    otros_descuentos: Number(document.getElementById('ls-otrd').value || 0),
                    banco_cts: document.getElementById('ls-bcts').value,
                    observaciones: document.getElementById('ls-obs').value,
                    marcar_cesado: document.getElementById('ls-marcar-cese').checked,
                };
                const res = await apiJson('/api/planilla/liquidaciones', { method: 'POST', body: JSON.stringify(payload) });
                cerrarModal();
                toast(res.mensaje || 'Liquidación creada', 'success');
                cargarLiquidaciones(box);
            } catch (e) {
                toast(e.message, 'error');
                btn.disabled = false; btn.innerHTML = '<i class="fas fa-save"></i> Guardar Liquidación y Generar PDFs';
            }
        });
    }

    // Exponer ganchos para planilla_pagos.js
    window.PlanillaBeneficiosUI = {
        montarBeneficios: function (box) {
            if (!st.benCargado) cargarBeneficios(null, box);
            else renderBeneficios(box);
        },
        montarLiquidaciones: function (box) {
            if (!st.liqCargado) cargarLiquidaciones(box);
            else renderLiquidaciones(box);
        },
    };
})();
