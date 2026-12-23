/* =============================================================================
 * MÓDULO: GESTIÓN DE EQUIPOS MÓVILES Y ACTIVOS TI — TECHDITO
 * Control integral de celulares, cargadores portátiles, líneas/chips,
 * asignaciones, actas PDF oficiales, incidencias (Flujo 7 Pasos POL-TI-001),
 * soporte técnico, descuentos en planilla e integración con Empleados.
 * ============================================================================= */
(function () {
    'use strict';

    const PASOS_ANEXO = [
        { n: 1, tit: 'Ocurrencia', sub: 'Evento en campo' },
        { n: 2, tit: 'Notificación', sub: 'Aviso supervisor' },
        { n: 3, tit: 'Denuncia', sub: 'Comisaría (si aplica)' },
        { n: 4, tit: 'Declaración', sub: 'Formato incidente' },
        { n: 5, tit: 'Correo Formal', sub: 'Sistemas + Adm/RRHH' },
        { n: 6, tit: 'Informe TI', sub: 'Evaluación técnica' },
        { n: 7, tit: 'Resolución', sub: 'Descuento / Sanción' },
    ];

    const TIPOS_EQUIPO = {
        CELULAR: 'Celular',
        CARGADOR_PORTATIL: 'Cargador Portátil',
        TABLET: 'Tablet',
        OTRO: 'Otro TI',
    };

    const ESTADOS_EQUIPO = {
        DISPONIBLE: { txt: 'Disponible', cls: 'em-b-ok' },
        ASIGNADO: { txt: 'Asignado', cls: 'em-b-blue' },
        EN_CUSTODIA_VACACIONES: { txt: 'Custodia Vacaciones', cls: 'em-b-purple' },
        EN_SOPORTE: { txt: 'En Soporte TI', cls: 'em-b-amber' },
        ROBADO: { txt: 'Robado', cls: 'em-b-red' },
        PERDIDO: { txt: 'Perdido', cls: 'em-b-red' },
        DE_BAJA: { txt: 'De Baja', cls: 'em-b-gray' },
    };

    const TIPOS_INC = {
        DANO_CAMPO: { txt: 'Daño en Campo', cls: 'em-b-amber' },
        REPARACION: { txt: 'Reparación / Soporte', cls: 'em-b-cyan' },
        PERDIDA: { txt: 'Pérdida / Extravío', cls: 'em-b-red' },
        ROBO: { txt: 'Robo / Hurto', cls: 'em-b-red' },
        INTERVENCION_NO_AUTORIZADA: { txt: 'Intervención No Autorizada', cls: 'em-b-purple' },
    };

    const ESTADOS_DESC = {
        NO_APLICA: { txt: 'No aplica', cls: 'em-b-gray' },
        PENDIENTE: { txt: 'Pendiente RRHH', cls: 'em-b-amber' },
        EN_PLANILLA: { txt: 'En Planilla', cls: 'em-b-blue' },
        DESCONTADO: { txt: 'Descontado', cls: 'em-b-ok' },
        EXONERADO: { txt: 'Exonerado', cls: 'em-b-purple' },
    };

    const SUBTIPOS_DANO = [
        ['PANTALLA_ROTA', 'Pantalla rota / quebrada'],
        ['CAMARA_DANADA', 'Cámara rota / lente dañado'],
        ['PANTALLA_Y_CAMARA', 'Pantalla y cámara rota'],
        ['TACTIL_FALLA', 'Falla de táctil / display'],
        ['BATERIA', 'Batería inflada / falla carga'],
        ['MOJADO', 'Daño por agua / humedad'],
        ['PUERTO_CARGA', 'Puerto de carga / placa'],
        ['CARGADOR_ACCESORIO', 'Cargador / cable / accesorio'],
        ['ROBO_VIA_PUBLICA', 'Robo / asalto en vía pública'],
        ['EXTRAVIO', 'Extravío / pérdida en ruta'],
        ['MANIPULACION_TERCEROS', 'Reparación / intervención no autorizada'],
        ['OTRO', 'Otro accidente / falla'],
    ];

    const TIPOS_DOC_ADJ = [
        ['ACTA_ENTREGA_FIRMADA', 'Acta de Entrega Firmada'],
        ['ACTA_CAMBIO_FIRMADA', 'Acta de Cambio Firmada'],
        ['ACTA_DEVOLUCION_FIRMADA', 'Acta de Devolución Firmada'],
        ['ACTA_CARGADOR_FIRMADA', 'Acta de Cargador Portátil Firmada'],
        ['DECLARACION_JURADA_FIRMADA', 'Declaración Jurada Firmada'],
        ['DECLARACION_INCIDENTE_FIRMADA', 'Declaración de Incidente Firmada'],
        ['DENUNCIA_POLICIAL', 'Denuncia Policial (Comisaría)'],
        ['FOTO_EVIDENCIA', 'Foto de Evidencia (Daño / Equipo)'],
        ['FICHA_SOPORTE', 'Ficha de Soporte Técnico Firmada'],
        ['FICHA_PERDIDA_ROBO', 'Ficha de Pérdida o Robo Firmada'],
        ['FICHA_VACACIONES', 'Ficha de Custodia Vacaciones Firmada'],
        ['FICHA_INTERVENCION', 'Ficha de Intervención No Autorizada'],
        ['INFORME_TECNICO_TI', 'Informe Técnico de TI'],
        ['COTIZACION_COMPROBANTE', 'Cotización / Boleta de Reparación'],
        ['OTRO', 'Otro Documento'],
    ];

    function esc(v) {
        return String(v == null ? '' : v)
            .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
    }

    function normBusq(v) {
        return String(v == null ? '' : v)
            .normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
    }

    function matchBusq(blob, q) {
        const tokens = normBusq(q).trim().split(/\s+/).filter(Boolean);
        if (!tokens.length) return true;
        const h = normBusq(blob);
        return tokens.every(t => h.includes(t));
    }

    function fmtSoles(v) {
        const n = Number(v || 0);
        return 'S/ ' + n.toLocaleString('es-PE', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    }

    function fmtFecha(iso) {
        if (!iso || !iso.includes('-')) return iso || '—';
        const p = iso.slice(0, 10).split('-');
        return `${p[2]}/${p[1]}/${p[0]}`;
    }

    function hoyIso() {
        const d = new Date();
        return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
    }

    function tienePermiso(cod) {
        const p = window.PERMISOS_USUARIO || [];
        return p.includes(cod);
    }

    async function api(url, opts) {
        const resp = await fetch(url, Object.assign({ credentials: 'same-origin' }, opts || {}));
        const ct = resp.headers.get('content-type') || '';
        const data = ct.includes('application/json') ? await resp.json() : null;
        if (!resp.ok) {
            throw new Error((data && (data.error || data.mensaje)) || `Error HTTP ${resp.status}`);
        }
        return data;
    }

    function toast(msg, tipo) {
        const t = document.createElement('div');
        t.className = 'em-toast ' + (tipo || '');
        t.innerHTML = `<i class="fas ${tipo === 'mal' ? 'fa-circle-exclamation' : 'fa-circle-check'}"></i><span>${esc(msg)}</span>`;
        document.body.appendChild(t);
        setTimeout(() => { if (t.parentNode) t.parentNode.removeChild(t); }, 3800);
    }

    function abrirModal(titulo, icono, cuerpoHtml, botonesHtml, anchoGrande) {
        const bg = document.createElement('div');
        bg.className = 'em-modal-bg';
        bg.innerHTML = `
            <div class="em-modal ${anchoGrande ? 'wide' : ''}">
                <div class="em-modal-hd">
                    <h3><i class="fas ${icono}"></i> ${titulo}</h3>
                    <button type="button" class="em-modal-x" aria-label="Cerrar"><i class="fas fa-times"></i></button>
                </div>
                <div class="em-modal-bd">${cuerpoHtml}</div>
                <div class="em-modal-ft">${botonesHtml || '<button type="button" class="em-btn em-m-close">Cerrar</button>'}</div>
            </div>`;
        const cerrar = () => {
            if (bg.parentNode) bg.parentNode.removeChild(bg);
            document.removeEventListener('keydown', onEsc);
        };
        const onEsc = (e) => { if (e.key === 'Escape') cerrar(); };
        bg.querySelector('.em-modal-x').onclick = cerrar;
        bg.querySelectorAll('.em-m-close').forEach(b => b.onclick = cerrar);
        bg.addEventListener('click', e => { if (e.target === bg) cerrar(); });
        document.addEventListener('keydown', onEsc);
        document.body.appendChild(bg);
        return { bg, cerrar };
    }

    function badge(map, key) {
        const it = map[key] || { txt: key || '—', cls: 'em-b-gray' };
        return `<span class="em-badge ${it.cls}">${esc(it.txt)}</span>`;
    }

    // =========================================================================
    // APLICACIÓN PRINCIPAL DEL MÓDULO
    // =========================================================================
    const EM = {
        listo: false,
        tab: 'resumen',
        empleados: [],
        equipos: [],
        lineas: [],
        correos: [],
        subTabLin: 'lineas',
        asignaciones: [],
        incidencias: [],
        resumen: null,
        filtros: {
            eqTipo: '', eqEstado: '', eqQ: '', eqAlerta: false,
            asEstado: 'ACTIVA', asTipoEq: '', asQ: '',
            incTipo: '', incEstado: '', incQ: '',
            descEstado: '', descQ: '',
            linEstado: '', linQ: '',
            corEstado: '', corQ: '',
        },

        puedeGestionar() { return tienePermiso('equipos_moviles.gestionar'); },
        puedeDescuentos() { return tienePermiso('equipos_moviles.descuentos'); },

        async iniciar() {
            const root = document.getElementById('em-app');
            if (!root) return;
            this.listo = true;
            this.pintarShell(root);
            await this.cargarEmpleados();
            await this.cargarTab(this.tab);
        },

        async cargarEmpleados() {
            try {
                const r = await api('/api/empleados/select');
                this.empleados = Array.isArray(r) ? r : (r.empleados || []);
            } catch (_) {
                this.empleados = [];
            }
        },

        pintarShell(root) {
            const g = this.puedeGestionar();
            root.innerHTML = `
                <div class="em-wrap">
                    <div class="em-cab">
                        <div class="em-cab-izq">
                            <div class="em-cab-ico"><i class="fas fa-mobile-screen-button"></i></div>
                            <div>
                                <h2 class="em-cab-tit">Gestión de Equipos Móviles</h2>
                                <p class="em-cab-sub">Celulares corporativos, cargadores portátiles, líneas, actas PDF, soporte TI y descuentos en planilla.</p>
                            </div>
                        </div>
                        <div class="em-cab-acc">
                            ${g ? `
                                <button type="button" class="em-btn em-btn-prim" id="em-btn-entregar"><i class="fas fa-hand-holding-heart"></i> Entregar Equipo</button>
                                <button type="button" class="em-btn em-btn-warn" id="em-btn-incidencia"><i class="fas fa-triangle-exclamation"></i> Reportar Incidencia</button>
                                <button type="button" class="em-btn" id="em-btn-importar"><i class="fas fa-file-import"></i> Importar Excel</button>
                                <button type="button" class="em-btn" id="em-btn-ota" title="Subir APK firmado y publicar actualización OTA de la App TECHDITO"><i class="fab fa-android" style="color:#16a34a;font-size:.95rem"></i> App OTA</button>
                            ` : ''}
                            <a href="/api/equipos_moviles/exportar_excel" class="em-btn"><i class="fas fa-file-excel" style="color:#059669"></i> Exportar</a>
                            <button type="button" class="em-btn em-btn-ico" id="em-btn-refrescar" title="Actualizar"><i class="fas fa-rotate"></i></button>
                        </div>
                    </div>

                    <div class="em-tabs-bar">
                        <div class="em-tabs" id="em-tabs">
                            <button type="button" class="em-tab active" data-tab="resumen"><i class="fas fa-chart-pie"></i> Resumen</button>
                            <button type="button" class="em-tab" data-tab="inventario"><i class="fas fa-mobile-screen"></i> Inventario</button>
                            <button type="button" class="em-tab" data-tab="asignaciones"><i class="fas fa-file-signature"></i> Asignaciones y Actas</button>
                            <button type="button" class="em-tab" data-tab="incidencias"><i class="fas fa-screwdriver-wrench"></i> Incidencias y Soporte <span class="em-tab-badge" id="em-b-inc" style="display:none">0</span></button>
                            <button type="button" class="em-tab" data-tab="descuentos"><i class="fas fa-file-invoice-dollar"></i> Descuentos RRHH <span class="em-tab-badge amber" id="em-b-desc" style="display:none">0</span></button>
                            <button type="button" class="em-tab" data-tab="lineas"><i class="fas fa-sim-card"></i> Líneas y Correos</button>
                        </div>
                    </div>

                    <div id="em-body"></div>
                </div>
            `;

            root.querySelectorAll('#em-tabs .em-tab').forEach(btn => {
                btn.onclick = () => this.cambiarTab(btn.dataset.tab);
            });
            const bRef = document.getElementById('em-btn-refrescar');
            if (bRef) bRef.onclick = () => this.cargarTab(this.tab);
            const bEnt = document.getElementById('em-btn-entregar');
            if (bEnt) bEnt.onclick = () => this.modalEntregar();
            const bInc = document.getElementById('em-btn-incidencia');
            if (bInc) bInc.onclick = () => this.modalNuevaIncidencia();
            const bImp = document.getElementById('em-btn-importar');
            if (bImp) bImp.onclick = () => this.modalImportarExcel();
            const bOta = document.getElementById('em-btn-ota');
            if (bOta) bOta.onclick = () => this.modalAppOta();
        },

        cambiarTab(tab) {
            this.tab = tab;
            document.querySelectorAll('#em-tabs .em-tab').forEach(b => {
                b.classList.toggle('active', b.dataset.tab === tab);
            });
            this.cargarTab(tab);
        },

        async cargarTab(tab) {
            const body = document.getElementById('em-body');
            if (!body) return;
            body.innerHTML = `<div class="em-card"><div class="em-vacio"><i class="fas fa-circle-notch fa-spin" style="color:#0891b2"></i><b>Cargando información...</b></div></div>`;
            try {
                if (tab === 'resumen') await this.renderResumen(body);
                else if (tab === 'inventario') await this.renderInventario(body);
                else if (tab === 'asignaciones') await this.renderAsignaciones(body);
                else if (tab === 'incidencias') await this.renderIncidencias(body);
                else if (tab === 'descuentos') await this.renderDescuentos(body);
                else if (tab === 'lineas') await this.renderLineas(body);
            } catch (e) {
                body.innerHTML = `<div class="em-alert-banner"><i class="fas fa-circle-exclamation"></i><div><b>Error al cargar:</b> ${esc(e.message)}</div></div>`;
            }
        },

        actualizarBadges(k) {
            const bInc = document.getElementById('em-b-inc');
            const bDesc = document.getElementById('em-b-desc');
            if (bInc) {
                bInc.textContent = k.incidencias_abiertas || 0;
                bInc.style.display = k.incidencias_abiertas > 0 ? 'inline-block' : 'none';
            }
            if (bDesc) {
                bDesc.textContent = k.descuentos_pendientes_count || 0;
                bDesc.style.display = k.descuentos_pendientes_count > 0 ? 'inline-block' : 'none';
            }
        },

        // =====================================================================
        // TAB 1: RESUMEN / DASHBOARD
        // =====================================================================
        async renderResumen(body) {
            const d = await api('/api/equipos_moviles/resumen');
            this.resumen = d;
            const k = d.kpis;
            this.actualizarBadges(k);

            const cesados = d.cesados_sin_devolver || [];
            const alertaCesadosHtml = cesados.length ? `
                <div class="em-alert-banner">
                    <i class="fas fa-user-slash"></i>
                    <div style="flex:1">
                        <b>¡Atención! ${cesados.length} colaborador(es) cesado(s) todavía figuran con equipo activo sin devolver:</b>
                        <div style="margin-top:8px;display:flex;flex-direction:column;gap:6px">
                            ${cesados.slice(0, 8).map(c => `
                                <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap;background:#fff;padding:7px 10px;border-radius:8px;border:1px solid #fecaca">
                                    <div>
                                        <b>${esc(c.colaborador)}</b> (${esc(c.dni)}) · <span class="em-badge em-b-red">${esc(c.estado_empleado)}</span>
                                        <span class="em-sub">${esc(c.equipo)} · IMEI/Serie: ${esc(c.imei_serie)} ${c.linea ? '· Línea: ' + esc(c.linea) : ''}</span>
                                    </div>
                                    ${this.puedeGestionar() ? `<button type="button" class="em-btn em-btn-sm em-btn-bad em-dev-rap" data-asig="${c.asignacion_id}"><i class="fas fa-rotate-left"></i> Registrar Devolución</button>` : ''}
                                </div>
                            `).join('')}
                        </div>
                    </div>
                </div>` : '';

            // Integración 3: Auditoría POL-TI-001 (Discrepancias de modelo / GPS activo en robados o cesados)
            const discs = d.discrepancias_monitoreo || [];
            const alertaMonHtml = (discs.length || k.equipos_en_modo_robo > 0) ? `
                <div class="em-alert-banner ${discs.some(x => x.tipo_alerta !== 'MODELO_DISTINTO') || k.equipos_en_modo_robo > 0 ? '' : 'amber'}">
                    <i class="fas fa-satellite-dish"></i>
                    <div style="flex:1">
                        <div style="display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap">
                            <b>Auditoría Monitoreo GPS (POL-TI-001): ${discs.length} discrepancia(s) detectada(s)${k.equipos_en_modo_robo > 0 ? ` · ${k.equipos_en_modo_robo} en Modo Robo activo` : ''}</b>
                            <button type="button" class="em-btn em-btn-sm" id="em-ver-disc-inv"><i class="fas fa-filter"></i> Ver alertas en Inventario</button>
                        </div>
                        ${discs.length ? `
                            <div class="em-mon-list" style="margin-top:8px">
                                ${discs.slice(0, 8).map((x, idx) => `
                                    <div class="em-mon-item ${x.tipo_alerta === 'MODELO_DISTINTO' ? 'warn' : 'danger'}">
                                        <div>
                                            <b>${esc(x.colaborador)}</b> ${x.area ? `<span class="em-sub" style="display:inline">(${esc(x.area)})</span>` : ''}
                                            ${x.tipo_alerta === 'MODELO_DISTINTO'
                                                ? `<span class="em-badge em-b-amber" style="margin-left:6px">OTRO CELULAR EN APP</span>`
                                                : `<span class="em-badge em-b-red" style="margin-left:6px">GPS ACTIVO EN ${esc(x.estado_equipo || x.estado_empleado || 'INACTIVO')}</span>`}
                                            ${x.alerta_robo ? '<span class="em-badge em-b-red" style="margin-left:4px">MODO ROBO</span>' : ''}
                                            <span class="em-sub">Asignado: <b>${esc(x.equipo_asignado)}</b> · App Monitoreo reporta: <b>${esc(x.modelo_app || 'Sin modelo')}</b> ${x.ultimo_contacto ? '· Últ. señal: ' + esc(x.ultimo_contacto) : ''}</span>
                                        </div>
                                        <div class="em-acc-row">
                                            ${x.lat != null && x.lon != null ? `<button type="button" class="em-btn em-btn-sm em-disc-mapa" data-idx="${idx}"><i class="fas fa-map-location-dot" style="color:#0891b2"></i> Mapa</button>` : ''}
                                        </div>
                                    </div>
                                `).join('')}
                            </div>
                        ` : ''}
                    </div>
                </div>` : '';

            // Integración 6: Sugerencias de Cargador Portátil (Monitoreo — Batería <= 15%)
            const candsPb = d.candidatos_powerbank || [];
            const candPbHtml = `
                <div class="em-card">
                    <div class="em-card-head">
                        <h3 class="em-card-tit"><i class="fas fa-battery-quarter" style="color:#d97706"></i> Sugerencias de Cargador Portátil (Monitoreo GPS — Batería ≤ 15%)</h3>
                        <span class="em-badge ${candsPb.length ? 'em-b-amber' : 'em-b-ok'}">${candsPb.length} colaborador(es) sin Power Bank</span>
                    </div>
                    ${candsPb.length ? `
                        <div class="em-mon-list">
                            ${candsPb.map(c => `
                                <div class="em-mon-item ${c.en_vivo_bajo ? 'danger' : 'warn'}">
                                    <div>
                                        <b>${esc(c.colaborador)}</b> ${c.dni ? `<span class="em-mono" style="font-size:.73rem;color:#64748b">(${esc(c.dni)})</span>` : ''}
                                        ${c.en_vivo_bajo ? `<span class="em-badge em-b-red" style="margin-left:6px"><i class="fas fa-bolt"></i> Ahora: ${c.bateria_actual}%</span>` : ''}
                                        <span class="em-sub">${esc(c.area || 'Sin área')} ${c.equipo_actual ? '· Celular: ' + esc(c.equipo_actual) : ''} · <b>${c.dias_bateria_baja} día(s)</b> con batería baja en 14d (mín. ${c.bateria_min ?? '-'}%)</span>
                                    </div>
                                    ${this.puedeGestionar() ? `<button type="button" class="em-btn em-btn-sm em-btn-prim em-pb-asig" data-emp="${c.empleado_id}"><i class="fas fa-battery-full"></i> Asignar Power Bank</button>` : ''}
                                </div>
                            `).join('')}
                        </div>
                    ` : '<div class="em-vacio" style="padding:18px"><i class="fas fa-battery-full" style="color:#10b981;font-size:1.6rem"></i><b>Sin alertas recurrentes de batería baja</b><p>Los colaboradores con celular que hayan reportado ≤ 15% en Monitoreo sin Power Bank asignado aparecerán aquí.</p></div>'}
                </div>`;

            const alertaCalidad = (k.alertas_series_genericas > 0 || k.asignaciones_sin_dj > 0) ? `
                <div class="em-alert-banner amber">
                    <i class="fas fa-shield-halved"></i>
                    <div style="flex:1;display:flex;flex-wrap:wrap;gap:14px;align-items:center;justify-content:space-between">
                        <div>
                            <b>Alertas de control y trazabilidad:</b>
                            ${k.asignaciones_sin_dj > 0 ? `<span style="margin-left:8px">• <b>${k.asignaciones_sin_dj}</b> asignación(es) sin Declaración Jurada firmada.</span>` : ''}
                            ${k.alertas_series_genericas > 0 ? `<span style="margin-left:8px">• <b>${k.alertas_series_genericas}</b> equipo(s) con código de modelo/EAN en lugar de serie real.</span>` : ''}
                        </div>
                        <button type="button" class="em-btn em-btn-sm" id="em-ver-alertas-inv">Revisar inventario</button>
                    </div>
                </div>` : '';

            const marcas = d.por_marca_celular || [];
            const maxMarca = Math.max(1, ...marcas.map(m => m[1]));
            const incTipos = Object.entries(d.por_tipo_incidencia || {});
            const maxInc = Math.max(1, ...incTipos.map(x => x[1]));

            body.innerHTML = `
                <div class="em-kpis">
                    <div class="em-kpi">
                        <div class="em-kpi-ico blue"><i class="fas fa-mobile-screen-button"></i></div>
                        <div class="em-kpi-info">
                            <div class="em-kpi-lbl">Celulares</div>
                            <div class="em-kpi-val">${k.celulares_total}</div>
                            <div class="em-kpi-sub">${k.celulares_asignados} en uso · ${k.celulares_disponibles} disp. · ${k.celulares_soporte} soporte</div>
                        </div>
                    </div>
                    <div class="em-kpi">
                        <div class="em-kpi-ico cyan"><i class="fas fa-battery-full"></i></div>
                        <div class="em-kpi-info">
                            <div class="em-kpi-lbl">Cargadores Portátiles</div>
                            <div class="em-kpi-val">${k.powerbanks_total}</div>
                            <div class="em-kpi-sub">${k.powerbanks_asignados} asignados · ${k.powerbanks_disponibles} en stock</div>
                        </div>
                    </div>
                    <div class="em-kpi">
                        <div class="em-kpi-ico green"><i class="fas fa-sim-card"></i></div>
                        <div class="em-kpi-info">
                            <div class="em-kpi-lbl">Líneas Empresariales</div>
                            <div class="em-kpi-val">${k.lineas_total}</div>
                            <div class="em-kpi-sub">${k.lineas_asignadas} activas · ${k.lineas_bloqueadas} bloqueadas</div>
                        </div>
                    </div>
                    <div class="em-kpi">
                        <div class="em-kpi-ico amber"><i class="fas fa-screwdriver-wrench"></i></div>
                        <div class="em-kpi-info">
                            <div class="em-kpi-lbl">Incidencias / Soporte</div>
                            <div class="em-kpi-val">${k.incidencias_abiertas} <span style="font-size:.82rem;color:#64748b;font-weight:500">/ ${k.incidencias_total}</span></div>
                            <div class="em-kpi-sub">Costo reparaciones: ${fmtSoles(k.costo_reparaciones)}</div>
                        </div>
                    </div>
                    <div class="em-kpi">
                        <div class="em-kpi-ico red"><i class="fas fa-file-invoice-dollar"></i></div>
                        <div class="em-kpi-info">
                            <div class="em-kpi-lbl">Descuentos Planilla</div>
                            <div class="em-kpi-val">${fmtSoles(k.descuentos_aplicados_monto)}</div>
                            <div class="em-kpi-sub">${k.descuentos_pendientes_count} pend. (${fmtSoles(k.descuentos_pendientes_monto)})</div>
                        </div>
                    </div>
                    <div class="em-kpi">
                        <div class="em-kpi-ico purple"><i class="fas fa-umbrella-beach"></i></div>
                        <div class="em-kpi-info">
                            <div class="em-kpi-lbl">Custodia / Baja</div>
                            <div class="em-kpi-val">${k.celulares_vacaciones} / ${k.celulares_robados_perdidos}</div>
                            <div class="em-kpi-sub">Vacaciones · Robados/Perdidos</div>
                        </div>
                    </div>
                </div>

                ${alertaCesadosHtml}
                ${alertaMonHtml}
                ${alertaCalidad}

                <div class="em-dash-grid">
                    <div class="em-card">
                        <div class="em-card-head">
                            <h3 class="em-card-tit"><i class="fas fa-ranking-star"></i> Flota de Celulares por Marca</h3>
                        </div>
                        ${marcas.length ? marcas.map(([m, c]) => `
                            <div class="em-bar-row">
                                <span class="em-bar-lbl">${esc(m)}</span>
                                <div class="em-bar-track"><div class="em-bar-fill" style="width:${Math.round((c / maxMarca) * 100)}%"></div></div>
                                <span class="em-bar-num">${c}</span>
                            </div>
                        `).join('') : '<div class="em-vacio"><i class="fas fa-mobile-screen"></i><b>Aún no hay celulares cargados</b><p>Usa "Importar Excel" para migrar tu archivo o crea equipos manualmente.</p></div>'}
                    </div>

                    <div class="em-card">
                        <div class="em-card-head">
                            <h3 class="em-card-tit"><i class="fas fa-shield-cat"></i> Incidencias por Categoría (POL-TI-001)</h3>
                        </div>
                        ${incTipos.length ? incTipos.map(([t, c]) => `
                            <div class="em-bar-row">
                                <span class="em-bar-lbl">${esc((TIPOS_INC[t] && TIPOS_INC[t].txt) || t)}</span>
                                <div class="em-bar-track"><div class="em-bar-fill" style="width:${Math.round((c / maxInc) * 100)}%;background:linear-gradient(90deg,#f59e0b,#ef4444)"></div></div>
                                <span class="em-bar-num">${c}</span>
                            </div>
                        `).join('') : '<div class="em-vacio"><i class="fas fa-circle-check" style="color:#10b981"></i><b>Sin incidencias registradas</b><p>Todo daño en campo, robo, pérdida o reparación aparecerá aquí con su flujo de 7 pasos.</p></div>'}
                    </div>
                </div>

                ${candPbHtml}

                <div class="em-card">
                    <div class="em-card-head">
                        <h3 class="em-card-tit"><i class="fas fa-diagram-project"></i> Flujo Oficial de Incidencias (Anexo I — POL-TI-001)</h3>
                        <span style="font-size:.76rem;color:#64748b">Trazabilidad completa desde el reporte en campo hasta el descuento en planilla</span>
                    </div>
                    <div class="em-steps-full">
                        ${PASOS_ANEXO.map(p => `
                            <div class="em-step-box done" style="cursor:default">
                                <strong>PASO ${p.n}: ${esc(p.tit)}</strong>
                                <span>${esc(p.sub)}</span>
                            </div>
                        `).join('')}
                    </div>
                </div>
            `;

            body.querySelectorAll('.em-dev-rap').forEach(btn => {
                btn.onclick = () => this.modalDevolver(Number(btn.dataset.asig));
            });
            const bAl = document.getElementById('em-ver-alertas-inv');
            if (bAl) bAl.onclick = () => { this.filtros.eqAlerta = true; this.cambiarTab('inventario'); };
            const bDisc = document.getElementById('em-ver-disc-inv');
            if (bDisc) bDisc.onclick = () => { this.filtros.eqAlerta = true; this.cambiarTab('inventario'); };
            body.querySelectorAll('.em-disc-mapa').forEach(btn => {
                btn.onclick = () => {
                    const item = discs[Number(btn.dataset.idx)];
                    if (item) this.modalMapaEquipo({
                        codigo_interno: item.equipo_codigo || 'GPS',
                        marca_modelo: item.equipo_asignado,
                        titular: item.colaborador,
                        monitoreo: {
                            lat: item.lat, lon: item.lon, estado: item.estado_gps,
                            ultimo_contacto: item.ultimo_contacto, modelo_app: item.modelo_app,
                            alerta: item.alerta_robo,
                        },
                    });
                };
            });
            body.querySelectorAll('.em-pb-asig').forEach(btn => {
                btn.onclick = () => this.modalEntregar(null, Number(btn.dataset.emp), 'CARGADOR_PORTATIL');
            });
        },

        // =====================================================================
        // TAB 2: INVENTARIO DE EQUIPOS
        // =====================================================================
        async renderInventario(body) {
            const f = this.filtros;
            const qs = new URLSearchParams();
            if (f.eqTipo) qs.set('tipo', f.eqTipo);
            if (f.eqEstado) qs.set('estado', f.eqEstado);
            if (f.eqAlerta) qs.set('solo_alerta', '1');
            const d = await api(`/api/equipos_moviles/equipos?${qs.toString()}`);
            this.equipos = d.equipos || [];

            body.innerHTML = `
                <div class="em-barra">
                    <div class="em-campo">
                        <label>Tipo de Equipo</label>
                        <select class="em-sel" id="em-f-eq-tipo">
                            <option value="">Todos</option>
                            ${Object.entries(TIPOS_EQUIPO).map(([k, v]) => `<option value="${k}" ${f.eqTipo === k ? 'selected' : ''}>${v}</option>`).join('')}
                        </select>
                    </div>
                    <div class="em-campo">
                        <label>Estado</label>
                        <select class="em-sel" id="em-f-eq-est">
                            <option value="">Todos</option>
                            ${Object.entries(ESTADOS_EQUIPO).map(([k, v]) => `<option value="${k}" ${f.eqEstado === k ? 'selected' : ''}>${v.txt}</option>`).join('')}
                        </select>
                    </div>
                    <div class="em-campo grow">
                        <label>Buscar en vivo (IMEI, serie, marca, modelo, titular, DNI, línea)</label>
                        <input type="search" class="em-inp" id="em-f-eq-q" value="${esc(f.eqQ)}" placeholder="Escribe cualquier letra, IMEI, modelo, DNI...">
                    </div>
                    <label style="display:inline-flex;align-items:center;gap:6px;font-size:.79rem;font-weight:600;color:#b45309;height:37px;cursor:pointer">
                        <input type="checkbox" id="em-f-eq-al" ${f.eqAlerta ? 'checked' : ''}> Solo alertas
                    </label>
                    ${this.puedeGestionar() ? `<button type="button" class="em-btn em-btn-ok" id="em-btn-nuevo-eq"><i class="fas fa-plus"></i> Nuevo Equipo</button>` : ''}
                </div>

                <div class="em-table-wrap" id="em-eq-wrap"></div>
            `;

            const wrap = document.getElementById('em-eq-wrap');
            const pintarTabla = () => {
                const q = this.filtros.eqQ || '';
                const filtrados = this.equipos.filter(e => {
                    const monMod = (e.monitoreo && e.monitoreo.modelo_app) || '';
                    const corsTxt = (e.correos_activos || []).map(c => c.correo).join(' ');
                    const blob = `${e.codigo_interno} ${e.marca_modelo} ${e.especificaciones} ${e.imei1} ${e.imei2} ${e.numero_serie} ${e.titular} ${e.ultimo_titular || ''} ${e.titular_dni} ${e.linea_numero} ${e.titular_area} ${e.correo_corporativo} ${corsTxt} ${monMod}`;
                    return matchBusq(blob, q);
                });

                wrap.innerHTML = filtrados.length ? `
                    <table class="em-table">
                        <thead>
                            <tr>
                                <th>Código / Tipo (${filtrados.length})</th>
                                <th>Marca y Modelo</th>
                                <th>IMEI / Serie</th>
                                <th>Estado / Condición</th>
                                <th>Titular Actual y Línea</th>
                                <th>Monitoreo GPS</th>
                                <th>Incid.</th>
                                <th>Acciones</th>
                            </tr>
                        </thead>
                        <tbody>
                            ${filtrados.map(e => {
                                const m = e.monitoreo;
                                const estGpsTxt = m ? (m.estado === 'en_linea' ? 'En línea' : (m.estado === 'reciente' ? 'Reciente' : 'Sin señal')) : '';
                                const monHtml = m ? `
                                    <div class="em-gps-cell">
                                        <div class="em-gps-row">
                                            <span class="em-gps-dot ${esc(m.estado || 'sin_senal')}"></span>
                                            <b>${estGpsTxt}</b>
                                            ${m.bateria != null ? `<span class="em-bat-pill ${m.bateria <= 15 && !m.cargando ? 'low' : ''}">${m.cargando ? '<i class="fas fa-bolt"></i>' : '<i class="fas fa-battery-half"></i>'} ${m.bateria}%</span>` : ''}
                                        </div>
                                        ${m.modelo_app ? `<span class="em-sub" title="Modelo reportado por app TECHDITO">App: <b>${esc(m.modelo_app)}</b></span>` : ''}
                                        ${m.ultimo_contacto ? `<span class="em-sub">${esc(m.ultimo_contacto)}</span>` : ''}
                                        <div class="em-gps-row">
                                            ${m.alerta ? '<span class="em-badge em-b-red">MODO ROBO</span>' : ''}
                                            ${e.alerta_discrepancia_modelo ? '<span class="em-badge em-b-amber" title="La marca asignada no coincide con el celular de la app">OTRO EQUIPO</span>' : ''}
                                            ${e.alerta_gps_inactivo ? '<span class="em-badge em-b-red" title="Transmitió GPS en las últimas 24h estando cesado/robado/inactivo">GPS ACTIVO</span>' : ''}
                                            ${m.lat != null && m.lon != null ? `<button type="button" class="em-btn em-btn-sm em-act-mapa" data-id="${e.id}" style="height:22px;padding:0 7px;font-size:.69rem" title="Ver última ubicación en mapa"><i class="fas fa-map-pin" style="color:#0891b2"></i> Mapa</button>` : ''}
                                        </div>
                                    </div>` : (e.tipo === 'CELULAR' ? '<span class="em-sub">Sin app GPS</span>' : '<span class="em-sub">—</span>');
                                const rowWarn = e.alerta_cesado_sin_devolver || e.alerta_gps_inactivo || (m && m.alerta);
                                return `
                                <tr class="${rowWarn ? 'em-row-warn' : ''}">
                                    <td>
                                        <b>${esc(e.codigo_interno)}</b>
                                        <span class="em-sub">${esc(TIPOS_EQUIPO[e.tipo] || e.tipo)}</span>
                                    </td>
                                    <td>
                                        <b>${esc(e.marca_modelo)}</b>
                                        ${e.especificaciones ? `<span class="em-sub">${esc(e.especificaciones)}</span>` : ''}
                                        ${e.valor_referencial ? `<span class="em-sub">Ref: ${fmtSoles(e.valor_referencial)}</span>` : ''}
                                    </td>
                                    <td class="em-mono">
                                        ${e.imei1 ? `<div>I1: ${esc(e.imei1)}</div>` : ''}
                                        ${e.imei2 ? `<div style="color:#64748b">I2: ${esc(e.imei2)}</div>` : ''}
                                        ${e.numero_serie ? `<div>S/N: ${esc(e.numero_serie)} ${e.alerta_serie_generica ? '<span class="em-badge em-b-amber" title="Código de modelo/EAN en vez de serie única">EAN/Genérico</span>' : ''}</div>` : ''}
                                    </td>
                                    <td>
                                        ${badge(ESTADOS_EQUIPO, e.estado)}
                                        <span class="em-sub">${esc(e.condicion)}</span>
                                    </td>
                                    <td>
                                        ${e.titular ? `
                                            <b>${esc(e.titular)}</b>
                                            ${e.alerta_cesado_sin_devolver ? '<span class="em-badge em-b-red">CESADO SIN DEVOLVER</span>' : ''}
                                            <span class="em-sub">${esc(e.titular_dni || '')} ${e.titular_area ? '· ' + esc(e.titular_area) : ''} ${e.linea_numero ? '· <i class="fas fa-phone"></i> ' + esc(e.linea_numero) : ''}</span>
                                            ${(e.correos_activos && e.correos_activos.length) ? `<span class="em-sub" style="color:#0369a1"><i class="fas fa-envelope"></i> ${e.correos_activos.map(c => esc(c.correo)).join(', ')}</span>` : ''}
                                        ` : (() => {
                                            const lblSin = e.estado === 'ROBADO'
                                                ? '<span class="em-sub" style="color:#dc2626;font-weight:600"><i class="fas fa-shield-exclamation"></i> Reportado como robado (fuera de flota)</span>'
                                                : e.estado === 'PERDIDO'
                                                    ? '<span class="em-sub" style="color:#dc2626;font-weight:600"><i class="fas fa-circle-question"></i> Reportado como perdido (fuera de flota)</span>'
                                                    : e.estado === 'EN_SOPORTE'
                                                        ? '<span class="em-sub" style="color:#d97706;font-weight:600"><i class="fas fa-screwdriver-wrench"></i> En soporte técnico TI</span>'
                                                        : e.estado === 'DE_BAJA'
                                                            ? '<span class="em-sub" style="color:#64748b;font-weight:600"><i class="fas fa-ban"></i> Dado de baja</span>'
                                                            : '<span class="em-sub">En almacén / sin asignar</span>';
                                            const ultTxt = e.ultimo_titular
                                                ? `<span class="em-sub">Últ. titular: <b>${esc(e.ultimo_titular)}</b>${e.ultimo_titular_fecha ? ' (' + fmtFecha(e.ultimo_titular_fecha) + ')' : ''}</span>`
                                                : '';
                                            const corTxt = (e.correos_activos && e.correos_activos.length)
                                                ? `<span class="em-sub" style="color:#b45309"><i class="fas fa-envelope-open-text"></i> Correo aún activo: ${e.correos_activos.map(c => esc(c.correo)).join(', ')}</span>`
                                                : '';
                                            return lblSin + ultTxt + corTxt;
                                        })()}
                                    </td>
                                    <td>${monHtml}</td>
                                    <td>
                                        ${e.incidencias_count > 0 ? `<span class="em-badge em-b-red">${e.incidencias_count}</span>` : '<span style="color:#94a3b8">0</span>'}
                                    </td>
                                    <td>
                                        <div class="em-acc-row">
                                            <button type="button" class="em-btn em-btn-sm em-act-hist" data-id="${e.id}" title="Ver trazabilidad completa"><i class="fas fa-clock-rotate-left"></i></button>
                                            ${this.puedeGestionar() ? `
                                                <button type="button" class="em-btn em-btn-sm em-act-edit" data-id="${e.id}" title="Editar equipo"><i class="fas fa-pen"></i></button>
                                                ${e.estado === 'DISPONIBLE' ? `<button type="button" class="em-btn em-btn-sm em-btn-prim em-act-ent" data-id="${e.id}" title="Entregar equipo"><i class="fas fa-hand-holding"></i></button>` : ''}
                                                ${e.estado === 'ASIGNADO' ? `<button type="button" class="em-btn em-btn-sm em-btn-warn em-act-inc" data-id="${e.id}" title="Reportar incidente"><i class="fas fa-triangle-exclamation"></i></button>` : ''}
                                            ` : ''}
                                        </div>
                                    </td>
                                </tr>`;
                            }).join('')}
                        </tbody>
                    </table>
                ` : '<div class="em-vacio"><i class="fas fa-mobile-screen"></i><b>No se encontraron equipos</b><p>Prueba otra palabra o ajusta los filtros.</p></div>';

                wrap.querySelectorAll('.em-act-hist').forEach(b => b.onclick = () => this.modalHistorialEquipo(Number(b.dataset.id)));
                wrap.querySelectorAll('.em-act-edit').forEach(b => b.onclick = () => this.modalEquipo(this.equipos.find(x => x.id === Number(b.dataset.id))));
                wrap.querySelectorAll('.em-act-ent').forEach(b => b.onclick = () => this.modalEntregar(Number(b.dataset.id)));
                wrap.querySelectorAll('.em-act-inc').forEach(b => b.onclick = () => this.modalNuevaIncidencia(Number(b.dataset.id)));
                wrap.querySelectorAll('.em-act-mapa').forEach(b => b.onclick = () => this.modalMapaEquipo(this.equipos.find(x => x.id === Number(b.dataset.id))));
            };

            const recargar = () => {
                this.filtros.eqTipo = document.getElementById('em-f-eq-tipo').value;
                this.filtros.eqEstado = document.getElementById('em-f-eq-est').value;
                this.filtros.eqAlerta = document.getElementById('em-f-eq-al').checked;
                this.renderInventario(body);
            };
            document.getElementById('em-f-eq-tipo').onchange = recargar;
            document.getElementById('em-f-eq-est').onchange = recargar;
            document.getElementById('em-f-eq-al').onchange = recargar;
            const inpQ = document.getElementById('em-f-eq-q');
            inpQ.oninput = () => { this.filtros.eqQ = inpQ.value; pintarTabla(); };

            const bNuevo = document.getElementById('em-btn-nuevo-eq');
            if (bNuevo) bNuevo.onclick = () => this.modalEquipo(null);

            pintarTabla();
        },

        modalMapaEquipo(eq) {
            if (!eq || !eq.monitoreo || eq.monitoreo.lat == null || eq.monitoreo.lon == null) {
                return toast('Este equipo aún no tiene coordenadas GPS registradas en Monitoreo.', 'mal');
            }
            const m = eq.monitoreo;
            const mapId = 'em-mini-map-' + Date.now();
            const gUrl = `https://www.google.com/maps?q=${m.lat},${m.lon}`;
            const html = `
                <div class="em-emp-resumen">
                    <div class="em-emp-tile"><span>Colaborador</span><b>${esc(eq.titular || '—')}</b></div>
                    <div class="em-emp-tile"><span>Equipo Inventario</span><b>${esc(eq.marca_modelo || '—')}</b></div>
                    <div class="em-emp-tile"><span>Modelo App GPS</span><b>${esc(m.modelo_app || '—')}</b></div>
                    <div class="em-emp-tile"><span>Batería / Señal</span><b>${m.bateria != null ? m.bateria + '%' : '—'} · ${esc(m.ultimo_contacto || '—')}</b></div>
                </div>
                ${m.alerta ? '<div class="em-alert-banner"><i class="fas fa-shield-exclamation"></i><div><b>MODO ROBO ACTIVO:</b> El dispositivo está configurado para reportar ubicación GPS cada 20 segundos.</div></div>' : ''}
                <div id="${mapId}" class="em-gps-map" style="height:340px"></div>
                <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;font-size:.78rem;color:#475569">
                    <span class="em-mono">Lat: ${Number(m.lat).toFixed(6)}, Lon: ${Number(m.lon).toFixed(6)} ${m.precision_m ? `(±${m.precision_m} m)` : ''}</span>
                    <a href="${gUrl}" target="_blank" rel="noopener" class="em-btn em-btn-sm em-btn-prim"><i class="fas fa-arrow-up-right-from-square"></i> Abrir en Google Maps</a>
                </div>
            `;
            abrirModal(`Ubicación GPS — ${esc(eq.codigo_interno || eq.marca_modelo)}`, 'fa-map-location-dot', html, '<button type="button" class="em-btn em-m-close">Cerrar</button>', true);
            setTimeout(() => {
                const el = document.getElementById(mapId);
                if (!el || typeof window.L === 'undefined') return;
                const map = window.L.map(el).setView([m.lat, m.lon], 16);
                window.L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', { maxZoom: 19 }).addTo(map);
                window.L.marker([m.lat, m.lon]).addTo(map)
                    .bindPopup(`<b>${esc(eq.titular || eq.marca_modelo)}</b><br>${esc(eq.marca_modelo)}<br>${esc(m.ultimo_contacto || '')}`)
                    .openPopup();
                if (m.precision_m && m.precision_m > 0 && m.precision_m < 1000) {
                    window.L.circle([m.lat, m.lon], { radius: m.precision_m, color: m.alerta ? '#ef4444' : '#0891b2', fillOpacity: 0.14 }).addTo(map);
                }
            }, 60);
        },

        // =====================================================================
        // TAB 3: ASIGNACIONES Y ACTAS
        // =====================================================================
        async renderAsignaciones(body) {
            const f = this.filtros;
            const qs = new URLSearchParams();
            if (f.asEstado) qs.set('estado', f.asEstado);
            if (f.asTipoEq) qs.set('tipo_equipo', f.asTipoEq);
            const d = await api(`/api/equipos_moviles/asignaciones?${qs.toString()}`);
            this.asignaciones = d.asignaciones || [];

            const estMap = {
                ACTIVA: { txt: 'Activa', cls: 'em-b-ok' },
                EN_VACACIONES: { txt: 'Custodia Vacaciones', cls: 'em-b-purple' },
                DEVUELTA: { txt: 'Devuelta', cls: 'em-b-gray' },
                CAMBIADA: { txt: 'Cambiada', cls: 'em-b-blue' },
                CERRADA_INCIDENTE: { txt: 'Cerrada x Incidente', cls: 'em-b-red' },
            };

            const agrupar = (f.asEstado === 'ACTIVA' || f.asEstado === 'EN_VACACIONES');

            body.innerHTML = `
                <div class="em-barra">
                    <div class="em-campo">
                        <label>Estado Asignación</label>
                        <select class="em-sel" id="em-f-as-est">
                            <option value="">Todas</option>
                            <option value="ACTIVA" ${f.asEstado === 'ACTIVA' ? 'selected' : ''}>Activas (agrupado por colaborador)</option>
                            <option value="EN_VACACIONES" ${f.asEstado === 'EN_VACACIONES' ? 'selected' : ''}>En Custodia Vacaciones</option>
                            <option value="DEVUELTA" ${f.asEstado === 'DEVUELTA' ? 'selected' : ''}>Devueltas</option>
                            <option value="CAMBIADA" ${f.asEstado === 'CAMBIADA' ? 'selected' : ''}>Cambiadas</option>
                            <option value="CERRADA_INCIDENTE" ${f.asEstado === 'CERRADA_INCIDENTE' ? 'selected' : ''}>Cerradas por Incidente</option>
                        </select>
                    </div>
                    <div class="em-campo">
                        <label>Tipo de Equipo</label>
                        <select class="em-sel" id="em-f-as-teq">
                            <option value="">Todos</option>
                            <option value="CELULAR" ${f.asTipoEq === 'CELULAR' ? 'selected' : ''}>Celular</option>
                            <option value="CARGADOR_PORTATIL" ${f.asTipoEq === 'CARGADOR_PORTATIL' ? 'selected' : ''}>Cargador Portátil</option>
                        </select>
                    </div>
                    <div class="em-campo grow">
                        <label>Buscar en vivo por colaborador, DNI, acta, IMEI, línea</label>
                        <input type="search" class="em-inp" id="em-f-as-q" value="${esc(f.asQ)}" placeholder="Escribe cualquier letra, nombre, DNI, IMEI...">
                    </div>
                </div>

                <div class="em-table-wrap" id="em-as-wrap"></div>
            `;

            const wrap = document.getElementById('em-as-wrap');
            const pintarTabla = () => {
                const q = this.filtros.asQ || '';
                const base = this.asignaciones.filter(a => {
                    const blob = `${a.codigo_acta} ${a.colaborador} ${a.dni} ${a.area} ${a.equipo_marca_modelo} ${a.equipo_imei} ${a.equipo_serie} ${a.linea_numero} ${a.motivo}`;
                    return matchBusq(blob, q);
                });

                if (!base.length) {
                    wrap.innerHTML = '<div class="em-vacio"><i class="fas fa-file-signature"></i><b>Sin asignaciones coincidentes</b><p>Prueba otra palabra o ajusta el filtro de estado.</p></div>';
                    return;
                }

                if (agrupar) {
                    const grupos = [];
                    const mapaG = new Map();
                    base.forEach(a => {
                        const key = a.empleado_id ? `E:${a.empleado_id}` : (a.dni ? `D:${a.dni}` : `N:${(a.colaborador || '').toUpperCase()}`);
                        if (!mapaG.has(key)) {
                            mapaG.set(key, {
                                key, rep: a, colaborador: a.colaborador, dni: a.dni, area: a.area,
                                alerta_cesado: a.alerta_cesado, es_externo: a.es_externo,
                                historial_titular_total: a.historial_titular_total || 1, equipos: [],
                            });
                            grupos.push(mapaG.get(key));
                        }
                        const g = mapaG.get(key);
                        g.equipos.push(a);
                        if (a.alerta_cesado) g.alerta_cesado = true;
                        if ((a.historial_titular_total || 0) > g.historial_titular_total) g.historial_titular_total = a.historial_titular_total;
                    });
                    const prioTipo = t => (t === 'CELULAR' ? 0 : (t === 'TABLET' ? 1 : (t === 'CARGADOR_PORTATIL' ? 2 : 3)));
                    grupos.forEach(g => {
                        g.equipos.sort((x, y) => prioTipo(x.equipo_tipo) - prioTipo(y.equipo_tipo) || y.id - x.id);
                        g.rep = g.equipos[0];
                    });
                    grupos.sort((x, y) => (x.colaborador || '').localeCompare(y.colaborador || '', 'es'));

                    wrap.innerHTML = `
                        <table class="em-table em-table-grouped">
                            <thead>
                                <tr>
                                    <th style="width:270px">Colaborador / Área (${grupos.length})</th>
                                    <th>Equipos Activos Asignados (Celular + Cargador Portátil), Actas y Acciones</th>
                                </tr>
                            </thead>
                            <tbody>
                                ${grupos.map(g => {
                                    const nCel = g.equipos.filter(x => x.equipo_tipo === 'CELULAR').length;
                                    const nPb = g.equipos.filter(x => x.equipo_tipo === 'CARGADOR_PORTATIL').length;
                                    return `
                                    <tr class="${g.alerta_cesado ? 'em-row-warn' : ''}">
                                        <td style="vertical-align:top">
                                            <b>${esc(g.colaborador)}</b>
                                            ${g.alerta_cesado ? '<span class="em-badge em-b-red">CESADO</span>' : ''}
                                            ${g.es_externo ? '<span class="em-badge em-b-cyan">EXTERNO</span>' : ''}
                                            <span class="em-sub">${esc(g.dni)} ${g.area ? '· ' + esc(g.area) : ''}</span>
                                            <div style="display:flex;gap:4px;flex-wrap:wrap;margin-top:5px">
                                                ${nCel ? `<span class="em-badge em-b-blue"><i class="fas fa-mobile-screen-button"></i> ${nCel} Cel.</span>` : ''}
                                                ${nPb ? `<span class="em-badge em-b-cyan"><i class="fas fa-battery-full"></i> ${nPb} Power Bank</span>` : ''}
                                            </div>
                                            <div style="display:flex;gap:5px;flex-wrap:wrap;margin-top:6px">
                                                <button type="button" class="em-btn em-btn-sm em-as-histtit" data-id="${g.rep.id}" style="height:25px;font-size:.7rem;color:#0891b2;border-color:#bae6fd;background:#f0f9ff" title="Ver y editar trazabilidad, fechas y PDF físicos de este colaborador">
                                                    <i class="fas fa-timeline"></i> ${g.historial_titular_total > 1 ? `Historial (${g.historial_titular_total})` : 'Trazabilidad'}
                                                </button>
                                                ${this.puedeGestionar() ? `
                                                    <button type="button" class="em-btn em-btn-sm em-as-cese" data-id="${g.rep.id}" style="height:25px;font-size:.7rem;color:#b91c1c;border-color:#fecaca;background:#fef2f2" title="Retiro / Cese: devolver celular y cargador portátil juntos (incluye daño, pérdida o robo)">
                                                        <i class="fas fa-user-slash"></i> Retiro / Cese
                                                    </button>
                                                ` : ''}
                                            </div>
                                        </td>
                                        <td>
                                            <div class="em-as-eq-stack">
                                                ${g.equipos.map(a => {
                                                    const esPb = a.equipo_tipo === 'CARGADOR_PORTATIL';
                                                    return `
                                                    <div class="em-as-eq-item ${esPb ? 'is-pb' : 'is-cel'}">
                                                        <div class="em-as-eq-main">
                                                            <div class="em-as-eq-ico ${esPb ? 'pb' : ''}">
                                                                <i class="fas ${esPb ? 'fa-battery-full' : 'fa-mobile-screen-button'}"></i>
                                                            </div>
                                                            <div style="min-width:0;flex:1">
                                                                <div class="em-as-eq-tit">
                                                                    <b>${esc(a.equipo_marca_modelo)}</b>
                                                                    <span class="em-badge ${esPb ? 'em-b-cyan' : 'em-b-blue'}">${esc(TIPOS_EQUIPO[a.equipo_tipo] || a.equipo_tipo)}</span>
                                                                    <span class="em-mono" style="font-size:.71rem;color:#64748b">${esc(a.codigo_acta)} · ${fmtFecha(a.fecha_entrega)}</span>
                                                                </div>
                                                                <span class="em-sub em-mono">${esc(a.equipo_imei || a.equipo_serie || '—')} ${a.linea_numero ? '· <i class="fas fa-phone"></i> ' + esc(a.linea_numero) : ''}</span>
                                                                ${(a.correos_activos && a.correos_activos.length) ? `<span class="em-sub" style="color:#0369a1"><i class="fas fa-envelope"></i> ${a.correos_activos.map(c => esc(c.correo)).join(', ')}</span>` : ''}
                                                                ${a.equipo_anterior_desc ? `<span class="em-sub" style="color:#0e7490"><i class="fas fa-arrow-turn-up"></i> Reemplazó a: ${esc(a.equipo_anterior_desc)}</span>` : ''}
                                                            </div>
                                                        </div>
                                                        <div class="em-as-eq-meta">
                                                            ${badge(estMap, a.estado)}
                                                            ${a.declaracion_jurada_firmada
                                                                ? '<span class="em-badge em-b-ok"><i class="fas fa-check"></i> DJ Firmada</span>'
                                                                : `<span class="em-badge em-b-amber" style="cursor:pointer" title="Clic para marcar Declaración Jurada firmada" data-dj="${a.id}"><i class="fas fa-clock"></i> DJ Pendiente</span>`}
                                                        </div>
                                                        <div class="em-acc-row">
                                                            <button type="button" class="em-btn em-btn-sm em-as-pdfs" data-id="${a.id}" title="Generar Actas PDF oficiales"><i class="fas fa-file-pdf" style="color:#dc2626"></i> Actas</button>
                                                            <button type="button" class="em-btn em-btn-sm em-as-doc" data-id="${a.id}" title="Adjuntar acta firmada"><i class="fas fa-paperclip"></i> ${a.docs_count || 0}</button>
                                                            ${this.puedeGestionar() && a.estado === 'ACTIVA' ? `
                                                                <button type="button" class="em-btn em-btn-sm em-as-camb" data-id="${a.id}" title="Cambiar este ${esPb ? 'cargador portátil' : 'celular'}"><i class="fas fa-right-left"></i></button>
                                                                <button type="button" class="em-btn em-btn-sm em-as-vac" data-id="${a.id}" title="Custodia temporal por vacaciones"><i class="fas fa-umbrella-beach"></i></button>
                                                                <button type="button" class="em-btn em-btn-sm em-btn-bad em-as-dev" data-id="${a.id}" title="Registrar devolución"><i class="fas fa-rotate-left"></i></button>
                                                            ` : ''}
                                                            ${this.puedeGestionar() && a.estado === 'EN_VACACIONES' ? `
                                                                <button type="button" class="em-btn em-btn-sm em-btn-ok em-as-retvac" data-id="${a.id}"><i class="fas fa-undo"></i> Reentregar</button>
                                                            ` : ''}
                                                        </div>
                                                    </div>`;
                                                }).join('')}
                                            </div>
                                        </td>
                                    </tr>`;
                                }).join('')}
                            </tbody>
                        </table>`;
                } else {
                    wrap.innerHTML = `
                        <table class="em-table">
                            <thead>
                                <tr>
                                    <th>Acta / Fecha (${base.length})</th>
                                    <th>Colaborador / Área</th>
                                    <th>Equipo y Línea</th>
                                    <th>Estado / Decl. Jurada</th>
                                    <th>Actas PDF y Adjuntos</th>
                                    <th>Acciones</th>
                                </tr>
                            </thead>
                            <tbody>
                                ${base.map(a => `
                                    <tr class="${a.alerta_cesado ? 'em-row-warn' : ''}">
                                        <td>
                                            <b>${esc(a.codigo_acta)}</b>
                                            <span class="em-sub">${esc(a.tipo_movimiento)} · ${fmtFecha(a.fecha_entrega)}</span>
                                            ${a.fecha_devolucion ? `<span class="em-sub">Dev: ${fmtFecha(a.fecha_devolucion)}</span>` : ''}
                                        </td>
                                        <td>
                                            <b>${esc(a.colaborador)}</b>
                                            ${a.alerta_cesado ? '<span class="em-badge em-b-red">CESADO</span>' : ''}
                                            ${a.es_externo ? '<span class="em-badge em-b-cyan">EXTERNO</span>' : ''}
                                            <span class="em-sub">${esc(a.dni)} ${a.area ? '· ' + esc(a.area) : ''}</span>
                                            <button type="button" class="em-btn em-btn-sm em-as-histtit" data-id="${a.id}" style="margin-top:4px;height:24px;font-size:.7rem;color:#0891b2;border-color:#bae6fd;background:#f0f9ff" title="Ver y editar trazabilidad, fechas y PDF físicos de este colaborador">
                                                <i class="fas fa-timeline"></i> ${a.historial_titular_total > 1 ? `Historial / Trazabilidad (${a.historial_titular_total} equipos)` : 'Trazabilidad y PDF (1 equipo)'}
                                            </button>
                                        </td>
                                        <td>
                                            <b>${esc(a.equipo_marca_modelo)}</b> <span class="em-badge em-b-gray">${esc(TIPOS_EQUIPO[a.equipo_tipo] || a.equipo_tipo)}</span>
                                            <span class="em-sub em-mono">${esc(a.equipo_imei || a.equipo_serie)} ${a.linea_numero ? '· 📱 ' + esc(a.linea_numero) : ''}</span>
                                            ${a.equipo_anterior_desc ? `<span class="em-sub" style="color:#0e7490"><i class="fas fa-arrow-turn-up"></i> Reemplazó a: ${esc(a.equipo_anterior_desc)}</span>` : ''}
                                            ${a.motivo ? `<span class="em-sub">${esc(a.motivo)}</span>` : ''}
                                        </td>
                                        <td>
                                            ${badge(estMap, a.estado)}
                                            <div style="margin-top:4px">
                                                ${a.declaracion_jurada_firmada
                                                    ? '<span class="em-badge em-b-ok"><i class="fas fa-check"></i> DJ Firmada</span>'
                                                    : `<span class="em-badge em-b-amber" style="cursor:pointer" title="Clic para marcar Declaración Jurada firmada" data-dj="${a.id}"><i class="fas fa-clock"></i> DJ Pendiente</span>`}
                                            </div>
                                        </td>
                                        <td>
                                            <div class="em-acc-row">
                                                <button type="button" class="em-btn em-btn-sm em-as-pdfs" data-id="${a.id}" title="Generar Actas PDF oficiales"><i class="fas fa-file-pdf" style="color:#dc2626"></i> Actas PDF</button>
                                                <button type="button" class="em-btn em-btn-sm em-as-doc" data-id="${a.id}" title="Adjuntar acta firmada"><i class="fas fa-paperclip"></i> ${a.docs_count || 0}</button>
                                            </div>
                                        </td>
                                        <td>
                                            <div class="em-acc-row">
                                                ${this.puedeGestionar() && a.estado === 'ACTIVA' ? `
                                                    <button type="button" class="em-btn em-btn-sm em-as-camb" data-id="${a.id}" title="Cambiar por otro equipo (Acta de Cambio)"><i class="fas fa-right-left"></i></button>
                                                    <button type="button" class="em-btn em-btn-sm em-as-vac" data-id="${a.id}" title="Custodia temporal por vacaciones"><i class="fas fa-umbrella-beach"></i></button>
                                                    <button type="button" class="em-btn em-btn-sm em-btn-bad em-as-dev" data-id="${a.id}" title="Registrar devolución"><i class="fas fa-rotate-left"></i></button>
                                                ` : ''}
                                                ${this.puedeGestionar() && a.estado === 'EN_VACACIONES' ? `
                                                    <button type="button" class="em-btn em-btn-sm em-btn-ok em-as-retvac" data-id="${a.id}"><i class="fas fa-undo"></i> Reentregar</button>
                                                ` : ''}
                                            </div>
                                        </td>
                                    </tr>
                                `).join('')}
                            </tbody>
                        </table>`;
                }

                wrap.querySelectorAll('.em-as-pdfs').forEach(b => b.onclick = () => this.modalPdfsAsignacion(this.asignaciones.find(x => x.id === Number(b.dataset.id))));
                wrap.querySelectorAll('.em-as-histtit').forEach(b => b.onclick = () => this.modalHistorialTitular(this.asignaciones.find(x => x.id === Number(b.dataset.id))));
                wrap.querySelectorAll('.em-as-doc').forEach(b => b.onclick = () => this.modalDocumentos({ asignacion_id: Number(b.dataset.id) }));
                wrap.querySelectorAll('.em-as-dev').forEach(b => b.onclick = () => this.modalDevolver(Number(b.dataset.id), { modoCese: false }));
                wrap.querySelectorAll('.em-as-cese').forEach(b => b.onclick = () => this.modalDevolver(Number(b.dataset.id), { modoCese: true }));
                wrap.querySelectorAll('.em-as-camb').forEach(b => b.onclick = () => this.modalCambiar(this.asignaciones.find(x => x.id === Number(b.dataset.id))));
                wrap.querySelectorAll('.em-as-vac').forEach(b => b.onclick = () => this.modalVacaciones(this.asignaciones.find(x => x.id === Number(b.dataset.id))));
                wrap.querySelectorAll('.em-as-retvac').forEach(b => b.onclick = async () => {
                    if (!confirm('¿Confirmar reentrega del equipo al colaborador tras sus vacaciones?')) return;
                    try {
                        await api(`/api/equipos_moviles/asignaciones/${b.dataset.id}/retornar_vacaciones`, { method: 'POST' });
                        toast('Equipo reentregado correctamente', 'ok');
                        this.renderAsignaciones(body);
                    } catch (e) { toast(e.message, 'mal'); }
                });
                wrap.querySelectorAll('[data-dj]').forEach(el => {
                    if (!this.puedeGestionar()) return;
                    el.onclick = async () => {
                        if (!confirm('¿Confirmar que el colaborador firmó la Declaración Jurada (POL-TI-001)?')) return;
                        try {
                            await api(`/api/equipos_moviles/asignaciones/${el.dataset.dj}/marcar_dj`, {
                                method: 'POST', headers: { 'Content-Type': 'application/json' },
                                body: JSON.stringify({ firmada: true }),
                            });
                            toast('Declaración Jurada marcada como firmada', 'ok');
                            this.renderAsignaciones(body);
                        } catch (e) { toast(e.message, 'mal'); }
                    };
                });
            };

            const recargar = () => {
                this.filtros.asEstado = document.getElementById('em-f-as-est').value;
                this.filtros.asTipoEq = document.getElementById('em-f-as-teq').value;
                this.renderAsignaciones(body);
            };
            document.getElementById('em-f-as-est').onchange = recargar;
            document.getElementById('em-f-as-teq').onchange = recargar;
            const inpQ = document.getElementById('em-f-as-q');
            inpQ.oninput = () => { this.filtros.asQ = inpQ.value; pintarTabla(); };

            pintarTabla();
        },

        // =====================================================================
        // TAB 4: INCIDENCIAS Y SOPORTE TI (Flujo 7 Pasos Anexo I)
        // =====================================================================
        async renderIncidencias(body) {
            const f = this.filtros;
            const qs = new URLSearchParams();
            if (f.incTipo) qs.set('tipo', f.incTipo);
            if (f.incEstado) qs.set('estado', f.incEstado);
            const d = await api(`/api/equipos_moviles/incidencias?${qs.toString()}`);
            this.incidencias = d.incidencias || [];

            const estIncMap = {
                REPORTADO: { txt: 'Reportado', cls: 'em-b-amber' },
                EN_EVALUACION_TI: { txt: 'Evaluación TI', cls: 'em-b-cyan' },
                EN_SOPORTE: { txt: 'En Soporte Técnico', cls: 'em-b-blue' },
                EN_EVALUACION_RRHH: { txt: 'Evaluación RRHH', cls: 'em-b-purple' },
                CERRADO: { txt: 'Cerrado', cls: 'em-b-ok' },
            };

            body.innerHTML = `
                <div class="em-barra">
                    <div class="em-campo">
                        <label>Tipo de Incidencia</label>
                        <select class="em-sel" id="em-f-inc-tipo">
                            <option value="">Todas</option>
                            ${Object.entries(TIPOS_INC).map(([k, v]) => `<option value="${k}" ${f.incTipo === k ? 'selected' : ''}>${v.txt}</option>`).join('')}
                        </select>
                    </div>
                    <div class="em-campo">
                        <label>Estado del Caso</label>
                        <select class="em-sel" id="em-f-inc-est">
                            <option value="">Todos</option>
                            ${Object.entries(estIncMap).map(([k, v]) => `<option value="${k}" ${f.incEstado === k ? 'selected' : ''}>${v.txt}</option>`).join('')}
                        </select>
                    </div>
                    <div class="em-campo grow">
                        <label>Buscar en vivo (código, colaborador, IMEI, pantalla/cámara, proveedor)</label>
                        <input type="search" class="em-inp" id="em-f-inc-q" value="${esc(f.incQ)}" placeholder="Escribe cualquier letra, código, nombre, daño...">
                    </div>
                </div>

                <div class="em-table-wrap" id="em-inc-wrap"></div>
            `;

            const wrap = document.getElementById('em-inc-wrap');
            const pintarTabla = () => {
                const q = this.filtros.incQ || '';
                const filtradas = this.incidencias.filter(i => {
                    const blob = `${i.codigo_incidencia} ${i.colaborador} ${i.dni} ${i.area} ${i.equipo_marca_modelo} ${i.equipo_imei} ${i.equipo_serie} ${i.subtipo_dano} ${i.descripcion_hechos} ${i.soporte_proveedor}`;
                    return matchBusq(blob, q);
                });

                wrap.innerHTML = filtradas.length ? `
                    <table class="em-table">
                        <thead>
                            <tr>
                                <th>Código / Fecha (${filtradas.length})</th>
                                <th>Tipo y Daño</th>
                                <th>Colaborador / Equipo</th>
                                <th>Flujo Anexo I (7 Pasos)</th>
                                <th>Soporte / Costo</th>
                                <th>Descuento</th>
                                <th>Fichas PDF y Gestión</th>
                            </tr>
                        </thead>
                        <tbody>
                            ${filtradas.map(i => `
                                <tr>
                                    <td>
                                        <b>${esc(i.codigo_incidencia)}</b>
                                        <span class="em-sub">${fmtFecha(i.fecha_incidente)}</span>
                                        ${badge(estIncMap, i.estado)}
                                    </td>
                                    <td>
                                        ${badge(TIPOS_INC, i.tipo)}
                                        ${i.subtipo_dano ? `<span class="em-sub"><b>${esc(i.subtipo_dano.replace(/_/g, ' '))}</b></span>` : ''}
                                        ${i.denuncia_policial === 'SI' ? '<span class="em-sub" style="color:#166534"><i class="fas fa-shield-halved"></i> Con Denuncia</span>' : ''}
                                    </td>
                                    <td>
                                        <b>${esc(i.colaborador || 'Sin titular')}</b>
                                        <span class="em-sub">${esc(i.equipo_marca_modelo)} · ${esc(i.equipo_imei || i.equipo_serie)}</span>
                                    </td>
                                    <td>
                                        <div class="em-steps-mini" title="Paso ${i.paso_actual} de 7 (Anexo I)">
                                            ${PASOS_ANEXO.map(p => `<span class="em-step-dot ${p.n < i.paso_actual ? 'done' : (p.n === i.paso_actual ? 'curr' : '')}">${p.n}</span>`).join('')}
                                        </div>
                                        <span class="em-sub">Paso ${i.paso_actual}/7: ${esc(PASOS_ANEXO[Math.max(0, i.paso_actual - 1)].tit)}</span>
                                    </td>
                                    <td>
                                        ${i.soporte_costo != null ? `<b>${fmtSoles(i.soporte_costo)}</b>` : '<span class="em-sub">—</span>'}
                                        ${i.soporte_proveedor ? `<span class="em-sub">${esc(i.soporte_proveedor)}</span>` : ''}
                                    </td>
                                    <td>
                                        ${badge(ESTADOS_DESC, i.estado_descuento)}
                                        ${i.monto_descuento ? `<span class="em-sub"><b>${fmtSoles(i.monto_descuento)}</b></span>` : ''}
                                    </td>
                                    <td>
                                        <div class="em-acc-row">
                                            <button type="button" class="em-btn em-btn-sm em-btn-prim em-inc-edit" data-id="${i.id}" title="Gestionar expediente y flujo 7 pasos"><i class="fas fa-sliders"></i> Gestionar</button>
                                            <button type="button" class="em-btn em-btn-sm em-inc-pdfs" data-id="${i.id}" title="Fichas Técnicas PDF oficiales"><i class="fas fa-file-pdf" style="color:#dc2626"></i></button>
                                            <button type="button" class="em-btn em-btn-sm em-inc-docs" data-id="${i.id}" title="Fotos y evidencias adjuntas"><i class="fas fa-camera"></i> ${(i.documentos || []).length}</button>
                                        </div>
                                    </td>
                                </tr>
                            `).join('')}
                        </tbody>
                    </table>
                ` : '<div class="em-vacio"><i class="fas fa-shield-check" style="color:#10b981"></i><b>No hay incidencias coincidentes</b><p>Registra aquí daños de pantalla/cámara, reparaciones, pérdidas, robos o intervenciones no autorizadas.</p></div>';

                wrap.querySelectorAll('.em-inc-edit').forEach(b => b.onclick = () => this.modalGestionarIncidencia(this.incidencias.find(x => x.id === Number(b.dataset.id))));
                wrap.querySelectorAll('.em-inc-pdfs').forEach(b => b.onclick = () => this.modalPdfsIncidencia(this.incidencias.find(x => x.id === Number(b.dataset.id))));
                wrap.querySelectorAll('.em-inc-docs').forEach(b => b.onclick = () => this.modalDocumentos({ incidencia_id: Number(b.dataset.id) }));
            };

            const recargar = () => {
                this.filtros.incTipo = document.getElementById('em-f-inc-tipo').value;
                this.filtros.incEstado = document.getElementById('em-f-inc-est').value;
                this.renderIncidencias(body);
            };
            document.getElementById('em-f-inc-tipo').onchange = recargar;
            document.getElementById('em-f-inc-est').onchange = recargar;
            const inpQ = document.getElementById('em-f-inc-q');
            inpQ.oninput = () => { this.filtros.incQ = inpQ.value; pintarTabla(); };

            pintarTabla();
        },

        // =====================================================================
        // TAB 5: DESCUENTOS Y RRHH (Integrado con tabla `descuentos` Empleados)
        // =====================================================================
        async renderDescuentos(body) {
            const f = this.filtros;
            const qs = new URLSearchParams({ solo_descuentos: '1' });
            if (f.descEstado) qs.set('estado_descuento', f.descEstado);
            const d = await api(`/api/equipos_moviles/incidencias?${qs.toString()}`);
            const lista = d.incidencias || [];

            const totPend = lista.filter(x => x.estado_descuento === 'PENDIENTE').reduce((s, x) => s + Number(x.monto_descuento || 0), 0);
            const totPlan = lista.filter(x => x.estado_descuento === 'EN_PLANILLA').reduce((s, x) => s + Number(x.monto_descuento || 0), 0);
            const totDesc = lista.filter(x => x.estado_descuento === 'DESCONTADO').reduce((s, x) => s + Number(x.monto_descuento || 0), 0);

            body.innerHTML = `
                <div class="em-kpis">
                    <div class="em-kpi"><div class="em-kpi-ico amber"><i class="fas fa-hourglass-half"></i></div><div class="em-kpi-info"><div class="em-kpi-lbl">Pendiente Aprobación</div><div class="em-kpi-val">${fmtSoles(totPend)}</div></div></div>
                    <div class="em-kpi"><div class="em-kpi-ico blue"><i class="fas fa-paper-plane"></i></div><div class="em-kpi-info"><div class="em-kpi-lbl">Enviado a Planilla</div><div class="em-kpi-val">${fmtSoles(totPlan)}</div></div></div>
                    <div class="em-kpi"><div class="em-kpi-ico green"><i class="fas fa-circle-check"></i></div><div class="em-kpi-info"><div class="em-kpi-lbl">Descontado</div><div class="em-kpi-val">${fmtSoles(totDesc)}</div></div></div>
                </div>

                <div class="em-barra">
                    <div class="em-campo">
                        <label>Estado Descuento</label>
                        <select class="em-sel" id="em-f-d-est">
                            <option value="">Todos</option>
                            <option value="PENDIENTE" ${f.descEstado === 'PENDIENTE' ? 'selected' : ''}>Pendiente RRHH</option>
                            <option value="EN_PLANILLA" ${f.descEstado === 'EN_PLANILLA' ? 'selected' : ''}>En Planilla</option>
                            <option value="DESCONTADO" ${f.descEstado === 'DESCONTADO' ? 'selected' : ''}>Descontado</option>
                            <option value="EXONERADO" ${f.descEstado === 'EXONERADO' ? 'selected' : ''}>Exonerado</option>
                        </select>
                    </div>
                    <div class="em-campo grow">
                        <label>Buscar en vivo por colaborador, DNI o código de incidencia</label>
                        <input type="search" class="em-inp" id="em-f-d-q" value="${esc(f.descQ)}" placeholder="Escribe cualquier letra, nombre, DNI, INC-2026...">
                    </div>
                </div>

                <div class="em-table-wrap" id="em-desc-wrap"></div>
            `;

            const wrap = document.getElementById('em-desc-wrap');
            const pintarTabla = () => {
                const q = this.filtros.descQ || '';
                const filtrados = lista.filter(i => {
                    const blob = `${i.codigo_incidencia} ${i.colaborador} ${i.dni} ${i.area} ${i.equipo_marca_modelo} ${i.subtipo_dano} ${i.estado_descuento}`;
                    return matchBusq(blob, q);
                });

                wrap.innerHTML = filtrados.length ? `
                    <table class="em-table">
                        <thead>
                            <tr>
                                <th>Incidencia (${filtrados.length})</th>
                                <th>Colaborador / Área</th>
                                <th>Motivo y Equipo</th>
                                <th>Negligencia / Sanción</th>
                                <th>Monto / Cuotas</th>
                                <th>Estado Planilla</th>
                                <th>Acción RRHH</th>
                            </tr>
                        </thead>
                        <tbody>
                            ${filtrados.map(i => `
                                <tr>
                                    <td><b>${esc(i.codigo_incidencia)}</b><span class="em-sub">${fmtFecha(i.fecha_incidente)}</span></td>
                                    <td><b>${esc(i.colaborador)}</b><span class="em-sub">${esc(i.dni)} · ${esc(i.area)}</span></td>
                                    <td>
                                        ${badge(TIPOS_INC, i.tipo)}
                                        <span class="em-sub">${esc(i.equipo_marca_modelo)} ${i.subtipo_dano ? '· ' + esc(i.subtipo_dano.replace(/_/g, ' ')) : ''}</span>
                                    </td>
                                    <td>
                                        <span class="em-badge ${i.hubo_negligencia === 'SI' ? 'em-b-red' : 'em-b-gray'}">Negligencia: ${esc(i.hubo_negligencia)}</span>
                                        <span class="em-sub">${esc((i.medida_disciplinaria || 'NINGUNA').replace(/_/g, ' '))}</span>
                                    </td>
                                    <td>
                                        <b>${fmtSoles(i.monto_descuento || i.soporte_costo || 0)}</b>
                                        <span class="em-sub">${i.cuotas_descuento || 1} cuota(s)</span>
                                    </td>
                                    <td>
                                        ${badge(ESTADOS_DESC, i.estado_descuento)}
                                        ${i.descuento_empleado_id ? '<span class="em-sub" style="color:#059669"><i class="fas fa-link"></i> En legajo empleado</span>' : ''}
                                    </td>
                                    <td>
                                        ${this.puedeDescuentos()
                                            ? `<button type="button" class="em-btn em-btn-sm em-btn-prim em-desc-eval" data-id="${i.id}"><i class="fas fa-gavel"></i> Resolver</button>`
                                            : '<span class="em-sub">Solo lectura</span>'}
                                    </td>
                                </tr>
                            `).join('')}
                        </tbody>
                    </table>
                ` : '<div class="em-vacio"><i class="fas fa-file-invoice-dollar"></i><b>No hay descuentos coincidentes</b><p>Cuando una incidencia marque "Aplica descuento" o "Hubo negligencia", aparecerá aquí para aprobación de RRHH.</p></div>';

                wrap.querySelectorAll('.em-desc-eval').forEach(b => b.onclick = () => this.modalResolverDescuento(lista.find(x => x.id === Number(b.dataset.id))));
            };

            const recargar = () => {
                this.filtros.descEstado = document.getElementById('em-f-d-est').value;
                this.renderDescuentos(body);
            };
            document.getElementById('em-f-d-est').onchange = recargar;
            const inpQ = document.getElementById('em-f-d-q');
            inpQ.oninput = () => { this.filtros.descQ = inpQ.value; pintarTabla(); };

            pintarTabla();
        },

        // =====================================================================
        // TAB 6: LÍNEAS, CHIPS Y CORREOS CORPORATIVOS
        // =====================================================================
        async renderLineas(body) {
            const f = this.filtros;
            const [dLin, dCor] = await Promise.all([
                api(`/api/equipos_moviles/lineas${f.linEstado ? '?estado=' + encodeURIComponent(f.linEstado) : ''}`),
                api(`/api/equipos_moviles/correos${f.corEstado ? '?estado=' + encodeURIComponent(f.corEstado) : ''}`),
            ]);
            this.lineas = dLin.lineas || [];
            this.correos = dCor.correos || [];

            const linMap = {
                DISPONIBLE: { txt: 'Disponible', cls: 'em-b-ok' },
                ASIGNADA: { txt: 'Asignada', cls: 'em-b-blue' },
                BLOQUEADA: { txt: 'Bloqueada', cls: 'em-b-red' },
                SUSPENDIDA: { txt: 'Suspendida', cls: 'em-b-amber' },
                DE_BAJA: { txt: 'De Baja', cls: 'em-b-gray' },
            };
            const corMap = {
                EN_USO: { txt: 'En uso (abierto)', cls: 'em-b-blue' },
                DISPONIBLE: { txt: 'Disponible (libre)', cls: 'em-b-ok' },
                BLOQUEADO: { txt: 'Bloqueado', cls: 'em-b-red' },
                DE_BAJA: { txt: 'De Baja', cls: 'em-b-gray' },
            };

            const esCor = this.subTabLin === 'correos';

            body.innerHTML = `
                <div class="em-subtabs">
                    <button type="button" class="em-subtab ${!esCor ? 'active' : ''}" data-st="lineas">
                        <i class="fas fa-sim-card"></i> Líneas y Chips <span class="em-subtab-cnt">${this.lineas.length}</span>
                    </button>
                    <button type="button" class="em-subtab ${esCor ? 'active' : ''}" data-st="correos">
                        <i class="fas fa-envelope"></i> Correos Corporativos <span class="em-subtab-cnt">${this.correos.length}</span>
                    </button>
                    <span class="em-sub" style="margin-left:auto;margin-top:0">
                        <i class="fas fa-right-left" style="color:#0891b2"></i> Mueve cualquier línea o correo entre celulares en 1 clic con historial completo.
                    </span>
                </div>

                ${!esCor ? `
                    <div class="em-barra">
                        <div class="em-campo">
                            <label>Estado de Línea</label>
                            <select class="em-sel" id="em-f-l-est">
                                <option value="">Todas</option>
                                ${Object.entries(linMap).map(([k, v]) => `<option value="${k}" ${f.linEstado === k ? 'selected' : ''}>${v.txt}</option>`).join('')}
                            </select>
                        </div>
                        <div class="em-campo grow">
                            <label>Buscar en vivo por número, ICCID, celular o titular</label>
                            <input type="search" class="em-inp" id="em-f-l-q" value="${esc(f.linQ)}" placeholder="Escribe número 908..., ICCID, celular o nombre...">
                        </div>
                        ${this.puedeGestionar() ? `<button type="button" class="em-btn em-btn-ok" id="em-btn-nueva-lin"><i class="fas fa-plus"></i> Nueva Línea</button>` : ''}
                    </div>
                    <div class="em-table-wrap" id="em-lin-wrap"></div>
                ` : `
                    <div class="em-barra">
                        <div class="em-campo">
                            <label>Estado del Correo</label>
                            <select class="em-sel" id="em-f-c-est">
                                <option value="">Todos</option>
                                ${Object.entries(corMap).map(([k, v]) => `<option value="${k}" ${f.corEstado === k ? 'selected' : ''}>${v.txt}</option>`).join('')}
                            </select>
                        </div>
                        <div class="em-campo grow">
                            <label>Buscar en vivo por correo, celular, IMEI o titular</label>
                            <input type="search" class="em-inp" id="em-f-c-q" value="${esc(f.corQ)}" placeholder="Escribe correo sistemas.radian..., celular o colaborador...">
                        </div>
                        ${this.puedeGestionar() ? `<button type="button" class="em-btn em-btn-ok" id="em-btn-nuevo-cor"><i class="fas fa-plus"></i> Nuevo Correo</button>` : ''}
                    </div>
                    <div class="em-table-wrap" id="em-cor-wrap"></div>
                `}
            `;

            body.querySelectorAll('.em-subtab').forEach(btn => {
                btn.onclick = () => {
                    this.subTabLin = btn.dataset.st;
                    this.renderLineas(body);
                };
            });

            if (!esCor) {
                const wrap = document.getElementById('em-lin-wrap');
                const pintarLineas = () => {
                    const q = this.filtros.linQ || '';
                    const filtradas = this.lineas.filter(l => {
                        const blob = `${l.numero} ${l.iccid} ${l.operador} ${l.plan} ${l.correo_corporativo} ${l.titular} ${l.equipo} ${l.equipo_codigo} ${l.equipo_imei}`;
                        return matchBusq(blob, q);
                    });

                    wrap.innerHTML = filtradas.length ? `
                        <table class="em-table">
                            <thead>
                                <tr>
                                    <th>N° Celular (${filtradas.length})</th>
                                    <th>Operador / Plan</th>
                                    <th>ICCID (Chip SIM)</th>
                                    <th>Celular Actual y Titular</th>
                                    <th>Estado</th>
                                    <th>Acciones</th>
                                </tr>
                            </thead>
                            <tbody>
                                ${filtradas.map(l => {
                                    const eqAlerta = l.equipo_estado && ['EN_SOPORTE', 'ROBADO', 'PERDIDO', 'DE_BAJA'].includes(l.equipo_estado);
                                    return `
                                    <tr class="${eqAlerta ? 'em-row-warn' : ''}">
                                        <td class="em-mono"><b>${esc(l.numero)}</b></td>
                                        <td><b>${esc(l.operador)}</b>${l.plan ? `<span class="em-sub">${esc(l.plan)}</span>` : ''}</td>
                                        <td class="em-mono">${esc(l.iccid || '—')}</td>
                                        <td>
                                            ${l.equipo ? `
                                                <b>${esc(l.equipo_codigo ? l.equipo_codigo + ' · ' : '')}${esc(l.equipo)}</b>
                                                ${eqAlerta ? `<span class="em-badge em-b-amber" title="El celular está en ${esc(l.equipo_estado)}: puedes mover la línea a otro equipo">Equipo ${esc(l.equipo_estado.replace(/_/g, ' '))}</span>` : ''}
                                                <span class="em-sub">${esc(l.titular || 'Sin titular')} ${l.equipo_imei ? '· <span class="em-mono">' + esc(l.equipo_imei) + '</span>' : ''}</span>
                                            ` : '<span class="em-sub">Sin celular asignado</span>'}
                                        </td>
                                        <td>${badge(linMap, l.estado)}</td>
                                        <td>
                                            <div class="em-acc-row">
                                                ${this.puedeGestionar() ? `<button type="button" class="em-btn em-btn-sm em-btn-prim em-lin-mov" data-id="${l.id}" title="Mover línea a otro celular, liberar o bloquear"><i class="fas fa-right-left"></i> Mover</button>` : ''}
                                                <button type="button" class="em-btn em-btn-sm em-lin-hist" data-id="${l.id}" title="Ver historial de celulares por donde pasó esta línea"><i class="fas fa-clock-rotate-left"></i>${l.movimientos_count ? ' ' + l.movimientos_count : ''}</button>
                                                ${this.puedeGestionar() ? `<button type="button" class="em-btn em-btn-sm em-lin-edit" data-id="${l.id}" title="Editar datos de la línea"><i class="fas fa-pen"></i></button>` : ''}
                                            </div>
                                        </td>
                                    </tr>`;
                                }).join('')}
                            </tbody>
                        </table>
                    ` : '<div class="em-vacio"><i class="fas fa-sim-card"></i><b>Sin líneas coincidentes</b><p>Prueba otra palabra o registra una nueva línea.</p></div>';

                    wrap.querySelectorAll('.em-lin-mov').forEach(b => b.onclick = () => this.modalMoverLinea(this.lineas.find(x => x.id === Number(b.dataset.id))));
                    wrap.querySelectorAll('.em-lin-hist').forEach(b => b.onclick = () => this.modalHistorialRecurso('LINEA', Number(b.dataset.id)));
                    wrap.querySelectorAll('.em-lin-edit').forEach(b => b.onclick = () => this.modalLinea(this.lineas.find(x => x.id === Number(b.dataset.id))));
                };

                document.getElementById('em-f-l-est').onchange = () => {
                    this.filtros.linEstado = document.getElementById('em-f-l-est').value;
                    this.renderLineas(body);
                };
                const inpQ = document.getElementById('em-f-l-q');
                inpQ.oninput = () => { this.filtros.linQ = inpQ.value; pintarLineas(); };
                const bNL = document.getElementById('em-btn-nueva-lin');
                if (bNL) bNL.onclick = () => this.modalLinea(null);
                pintarLineas();
            } else {
                const wrap = document.getElementById('em-cor-wrap');
                const pintarCorreos = () => {
                    const q = this.filtros.corQ || '';
                    const filtrados = this.correos.filter(c => {
                        const blob = `${c.correo} ${c.equipo} ${c.equipo_codigo} ${c.equipo_imei} ${c.titular} ${c.observaciones}`;
                        return matchBusq(blob, q);
                    });

                    wrap.innerHTML = filtrados.length ? `
                        <table class="em-table">
                            <thead>
                                <tr>
                                    <th>Correo Corporativo (${filtrados.length})</th>
                                    <th>Celular donde está abierto</th>
                                    <th>Colaborador Actual</th>
                                    <th>Estado</th>
                                    <th>Acciones</th>
                                </tr>
                            </thead>
                            <tbody>
                                ${filtrados.map(c => {
                                    const eqAlerta = c.equipo_estado && ['EN_SOPORTE', 'ROBADO', 'PERDIDO', 'DE_BAJA'].includes(c.equipo_estado);
                                    return `
                                    <tr class="${eqAlerta ? 'em-row-warn' : ''}">
                                        <td>
                                            <b><i class="fas fa-envelope" style="color:#0891b2;margin-right:5px"></i>${esc(c.correo)}</b>
                                            ${c.observaciones ? `<span class="em-sub">${esc(c.observaciones)}</span>` : ''}
                                        </td>
                                        <td>
                                            ${c.equipo ? `
                                                <b>${esc(c.equipo_codigo ? c.equipo_codigo + ' · ' : '')}${esc(c.equipo)}</b>
                                                ${eqAlerta ? `<span class="em-badge em-b-red" title="El celular está en ${esc(c.equipo_estado)}: cierra sesión o mueve este correo a otro equipo">Equipo ${esc(c.equipo_estado.replace(/_/g, ' '))}</span>` : ''}
                                                <span class="em-sub em-mono">${esc(c.equipo_imei || '—')}</span>
                                            ` : '<span class="em-sub">Sin sesión activa en celular</span>'}
                                        </td>
                                        <td>${c.titular ? `<b>${esc(c.titular)}</b>` : '<span class="em-sub">—</span>'}</td>
                                        <td>${badge(corMap, c.estado)}</td>
                                        <td>
                                            <div class="em-acc-row">
                                                ${this.puedeGestionar() ? `<button type="button" class="em-btn em-btn-sm em-btn-prim em-cor-mov" data-id="${c.id}" title="Mover correo a otro celular o cerrar sesión"><i class="fas fa-right-left"></i> Mover</button>` : ''}
                                                <button type="button" class="em-btn em-btn-sm em-cor-hist" data-id="${c.id}" title="Ver historial de celulares donde estuvo abierto este correo"><i class="fas fa-clock-rotate-left"></i>${c.movimientos_count ? ' ' + c.movimientos_count : ''}</button>
                                                ${this.puedeGestionar() ? `<button type="button" class="em-btn em-btn-sm em-cor-edit" data-id="${c.id}" title="Editar correo"><i class="fas fa-pen"></i></button>` : ''}
                                            </div>
                                        </td>
                                    </tr>`;
                                }).join('')}
                            </tbody>
                        </table>
                    ` : '<div class="em-vacio"><i class="fas fa-envelope"></i><b>Sin correos corporativos coincidentes</b><p>Registra cuentas corporativas con "+ Nuevo Correo" para controlar en qué celular están abiertas.</p></div>';

                    wrap.querySelectorAll('.em-cor-mov').forEach(b => b.onclick = () => this.modalMoverCorreo(this.correos.find(x => x.id === Number(b.dataset.id))));
                    wrap.querySelectorAll('.em-cor-hist').forEach(b => b.onclick = () => this.modalHistorialRecurso('CORREO', Number(b.dataset.id)));
                    wrap.querySelectorAll('.em-cor-edit').forEach(b => b.onclick = () => this.modalCorreo(this.correos.find(x => x.id === Number(b.dataset.id))));
                };

                document.getElementById('em-f-c-est').onchange = () => {
                    this.filtros.corEstado = document.getElementById('em-f-c-est').value;
                    this.renderLineas(body);
                };
                const inpQ = document.getElementById('em-f-c-q');
                inpQ.oninput = () => { this.filtros.corQ = inpQ.value; pintarCorreos(); };
                const bNC = document.getElementById('em-btn-nuevo-cor');
                if (bNC) bNC.onclick = () => this.modalCorreo(null);
                pintarCorreos();
            }
        },

        // =====================================================================
        // MODALES OPERATIVOS
        // =====================================================================
        modalEquipo(eq) {
            const e = eq || {};
            const html = `
                <div class="em-grid-3">
                    <div class="em-campo"><label>Tipo *</label>
                        <select class="em-sel" id="m-eq-tipo">
                            ${Object.entries(TIPOS_EQUIPO).map(([k, v]) => `<option value="${k}" ${(e.tipo || 'CELULAR') === k ? 'selected' : ''}>${v}</option>`).join('')}
                        </select>
                    </div>
                    <div class="em-campo"><label>Marca *</label><input class="em-inp" id="m-eq-marca" value="${esc(e.marca || '')}" placeholder="Ej: XIAOMI, MOTOROLA, SAMSUNG"></div>
                    <div class="em-campo"><label>Modelo *</label><input class="em-inp" id="m-eq-modelo" value="${esc(e.modelo || '')}" placeholder="Ej: REDMI NOTE 13 / 33W POWER BANK"></div>
                    <div class="em-campo"><label>IMEI 1</label><input class="em-inp" id="m-eq-im1" value="${esc(e.imei1 || '')}" placeholder="15 dígitos"></div>
                    <div class="em-campo"><label>IMEI 2</label><input class="em-inp" id="m-eq-im2" value="${esc(e.imei2 || '')}" placeholder="15 dígitos (opcional)"></div>
                    <div class="em-campo"><label>Número de Serie (S/N)</label><input class="em-inp" id="m-eq-ser" value="${esc(e.numero_serie || '')}" placeholder="Serie única real del equipo"></div>
                    <div class="em-campo"><label>Especificaciones</label><input class="em-inp" id="m-eq-esp" value="${esc(e.especificaciones || '')}" placeholder="Ej: 20000 mAH / 8GB 256GB"></div>
                    <div class="em-campo"><label>Condición</label>
                        <select class="em-sel" id="m-eq-cond">
                            ${['NUEVO_EN_CAJA', 'NUEVO', 'USADO', 'REPARADO', 'DANADO', 'INOPERATIVO'].map(c => `<option value="${c}" ${(e.condicion || 'NUEVO') === c ? 'selected' : ''}>${c.replace(/_/g, ' ')}</option>`).join('')}
                        </select>
                    </div>
                    <div class="em-campo"><label>Estado</label>
                        <select class="em-sel" id="m-eq-est">
                            ${Object.entries(ESTADOS_EQUIPO).map(([k, v]) => `<option value="${k}" ${(e.estado || 'DISPONIBLE') === k ? 'selected' : ''}>${v.txt}</option>`).join('')}
                        </select>
                    </div>
                    <div class="em-campo"><label>Valor Referencial (S/)</label><input type="number" step="0.01" class="em-inp" id="m-eq-val" value="${esc(e.valor_referencial ?? '')}" placeholder="Para referencia de descuento"></div>
                    <div class="em-campo"><label>Cargador Marca</label><input class="em-inp" id="m-eq-cm" value="${esc(e.cargador_marca || '')}" placeholder="Ej: XIAOMI / SAMSUNG"></div>
                    <div class="em-campo"><label>Cargador Serie</label><input class="em-inp" id="m-eq-cs" value="${esc(e.cargador_serie || '')}" placeholder="Serie del adaptador"></div>
                    <div class="em-campo em-span-3"><label>Observaciones</label><textarea class="em-ta" id="m-eq-obs">${esc(e.observaciones || '')}</textarea></div>
                </div>
            `;
            const { bg, cerrar } = abrirModal(
                eq ? `Editar Equipo ${esc(eq.codigo_interno)}` : 'Registrar Nuevo Equipo / Power Bank',
                'fa-mobile-screen-button',
                html,
                `<button type="button" class="em-btn em-m-close">Cancelar</button><button type="button" class="em-btn em-btn-prim" id="m-eq-save"><i class="fas fa-save"></i> Guardar</button>`
            );
            bg.querySelector('#m-eq-save').onclick = async () => {
                const payload = {
                    tipo: bg.querySelector('#m-eq-tipo').value,
                    marca: bg.querySelector('#m-eq-marca').value,
                    modelo: bg.querySelector('#m-eq-modelo').value,
                    imei1: bg.querySelector('#m-eq-im1').value,
                    imei2: bg.querySelector('#m-eq-im2').value,
                    numero_serie: bg.querySelector('#m-eq-ser').value,
                    especificaciones: bg.querySelector('#m-eq-esp').value,
                    condicion: bg.querySelector('#m-eq-cond').value,
                    estado: bg.querySelector('#m-eq-est').value,
                    valor_referencial: bg.querySelector('#m-eq-val').value,
                    cargador_marca: bg.querySelector('#m-eq-cm').value,
                    cargador_serie: bg.querySelector('#m-eq-cs').value,
                    observaciones: bg.querySelector('#m-eq-obs').value,
                };
                try {
                    if (eq) await api(`/api/equipos_moviles/equipos/${eq.id}`, { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) });
                    else await api('/api/equipos_moviles/equipos', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) });
                    toast('Equipo guardado correctamente', 'ok');
                    cerrar();
                    this.cargarTab(this.tab);
                } catch (err) { toast(err.message, 'mal'); }
            };
        },

        async modalEntregar(preEquipoId, preEmpleadoId, preTipo) {
            const qsEq = preTipo ? `?estado=DISPONIBLE&tipo=${encodeURIComponent(preTipo)}` : '?estado=DISPONIBLE';
            const [eqResp, linResp] = await Promise.all([
                api(`/api/equipos_moviles/equipos${qsEq}`),
                api('/api/equipos_moviles/lineas?estado=DISPONIBLE'),
            ]);
            const disp = eqResp.equipos || [];
            const lins = linResp.lineas || [];
            const autoEqId = preEquipoId || (preTipo === 'CARGADOR_PORTATIL' && disp.length ? disp[0].id : null);

            const html = `
                <div class="em-sec-tit"><i class="fas fa-user"></i> 1. Destinatario</div>
                <div class="em-grid-2">
                    <div class="em-campo em-span-2">
                        <label style="display:flex;justify-content:space-between">
                            <span>Colaborador de TechDito</span>
                            <span style="text-transform:none;font-weight:600;color:#0891b2;cursor:pointer"><input type="checkbox" id="m-ent-ext"> Es titular externo (ej. SEDALIB)</span>
                        </label>
                        <select class="em-sel" id="m-ent-emp">
                            <option value="">-- Seleccionar colaborador --</option>
                            ${this.empleados.map(em => `<option value="${em.id}" ${preEmpleadoId && Number(em.id) === Number(preEmpleadoId) ? 'selected' : ''}>${esc(em.nombre || em.text)} ${em.dni ? '(' + esc(em.dni) + ')' : ''}</option>`).join('')}
                        </select>
                    </div>
                </div>
                <div id="m-ent-ext-box" class="em-grid-2" style="display:none">
                    <div class="em-campo"><label>Nombre Titular Externo *</label><input class="em-inp" id="m-ent-ext-nom" placeholder="Ej: HUMBERTO GONZALES (SEDALIB)"></div>
                    <div class="em-campo"><label>DNI</label><input class="em-inp" id="m-ent-ext-dni"></div>
                    <div class="em-campo"><label>Cargo</label><input class="em-inp" id="m-ent-ext-car" value="SUPERVISOR SEDALIB"></div>
                    <div class="em-campo"><label>Área / Entidad</label><input class="em-inp" id="m-ent-ext-are" value="SEDALIB"></div>
                </div>

                <div class="em-sec-tit"><i class="fas fa-mobile-screen-button"></i> 2. Equipo(s) y Línea a Entregar</div>
                ${preTipo === 'CARGADOR_PORTATIL' && !disp.length ? '<div class="em-alert-banner amber"><i class="fas fa-battery-empty"></i><div>No hay Cargadores Portátiles (Power Banks) en estado <b>DISPONIBLE</b> en este momento. Registra stock en Inventario primero.</div></div>' : ''}
                <div class="em-grid-2">
                    <div class="em-campo em-span-2">
                        <label>Equipo(s) Disponibles * <small style="text-transform:none;font-weight:500">(puedes seleccionar varios Power Banks manteniendo Ctrl para entrega en lote)</small></label>
                        <select class="em-sel" id="m-ent-eqs" multiple size="5" style="height:auto;padding:6px">
                            ${disp.map(e => `<option value="${e.id}" ${autoEqId === e.id ? 'selected' : ''}>[${esc(TIPOS_EQUIPO[e.tipo] || e.tipo)}] ${esc(e.codigo_interno)} — ${esc(e.marca_modelo)} · ${esc(e.imei1 || e.numero_serie || 'Sin IMEI/Serie')}</option>`).join('')}
                        </select>
                    </div>
                    <div class="em-campo"><label>Línea Empresarial (opcional)</label>
                        <select class="em-sel" id="m-ent-lin">
                            <option value="">-- Sin línea --</option>
                            ${lins.map(l => `<option value="${l.id}">${esc(l.numero)} (${esc(l.operador)}) ${l.correo_corporativo ? '· ' + esc(l.correo_corporativo) : ''}</option>`).join('')}
                        </select>
                    </div>
                    <div class="em-campo"><label>Fecha de Entrega *</label><input type="date" class="em-inp" id="m-ent-fec" value="${hoyIso()}"></div>
                    <div class="em-campo"><label>Condición de Entrega</label>
                        <select class="em-sel" id="m-ent-cond">
                            <option value="NUEVO EN CAJA">NUEVO EN CAJA</option>
                            <option value="NUEVO">NUEVO</option>
                            <option value="USADO" selected>USADO</option>
                            <option value="REPARADO">REPARADO</option>
                        </select>
                    </div>
                    <div class="em-campo"><label>Motivo</label><input class="em-inp" id="m-ent-mot" value="Entrega de equipo corporativo"></div>
                    <div class="em-campo"><label>Cargador de Pared (Marca)</label><input class="em-inp" id="m-ent-cm" placeholder="Ej: SAMSUNG / XIAOMI"></div>
                    <div class="em-campo"><label>Cargador de Pared (Serie)</label><input class="em-inp" id="m-ent-cs" placeholder="Ej: R37X7HWE0B1SEB"></div>
                </div>

                <div class="em-sec-tit"><i class="fas fa-box-open"></i> 3. Accesorios y Compromiso</div>
                <div class="em-check-grid">
                    <label><input type="checkbox" id="acc-adap" checked> Adaptador de energía</label>
                    <label><input type="checkbox" id="acc-cab" checked> Cable USB-C</label>
                    <label><input type="checkbox" id="acc-case" checked> Case / Funda</label>
                    <label><input type="checkbox" id="acc-chip" checked> Chip SIM</label>
                    <label><input type="checkbox" id="acc-mica"> Mica protectora</label>
                    <label style="color:#0891b2;font-weight:700"><input type="checkbox" id="m-ent-dj"> Declaración Jurada (POL-TI-001) firmada</label>
                </div>
                <div class="em-campo"><label>Observaciones</label><textarea class="em-ta" id="m-ent-obs" placeholder="Detalles adicionales para el acta..."></textarea></div>
            `;

            const { bg, cerrar } = abrirModal(
                'Registrar Entrega de Equipo / Cargador Portátil',
                'fa-hand-holding-heart',
                html,
                `<button type="button" class="em-btn em-m-close">Cancelar</button><button type="button" class="em-btn em-btn-prim" id="m-ent-save"><i class="fas fa-check"></i> Registrar Entrega</button>`,
                true
            );

            const chkExt = bg.querySelector('#m-ent-ext');
            chkExt.onchange = () => {
                bg.querySelector('#m-ent-ext-box').style.display = chkExt.checked ? 'grid' : 'none';
                bg.querySelector('#m-ent-emp').disabled = chkExt.checked;
            };

            bg.querySelector('#m-ent-save').onclick = async () => {
                const eqIds = Array.from(bg.querySelector('#m-ent-eqs').selectedOptions).map(o => Number(o.value));
                if (!eqIds.length) return toast('Seleccione al menos un equipo disponible', 'mal');
                const payload = {
                    equipo_ids: eqIds,
                    es_externo: chkExt.checked,
                    empleado_id: chkExt.checked ? null : (bg.querySelector('#m-ent-emp').value || null),
                    titular_externo: bg.querySelector('#m-ent-ext-nom').value,
                    titular_dni: bg.querySelector('#m-ent-ext-dni').value,
                    titular_cargo: bg.querySelector('#m-ent-ext-car').value,
                    titular_area: bg.querySelector('#m-ent-ext-are').value,
                    linea_id: bg.querySelector('#m-ent-lin').value || null,
                    fecha_entrega: bg.querySelector('#m-ent-fec').value,
                    condicion_entrega: bg.querySelector('#m-ent-cond').value,
                    motivo: bg.querySelector('#m-ent-mot').value,
                    cargador_marca: bg.querySelector('#m-ent-cm').value,
                    cargador_serie: bg.querySelector('#m-ent-cs').value,
                    declaracion_jurada_firmada: bg.querySelector('#m-ent-dj').checked,
                    observaciones: bg.querySelector('#m-ent-obs').value,
                    accesorios: {
                        adaptador: bg.querySelector('#acc-adap').checked,
                        cable_usbc: bg.querySelector('#acc-cab').checked,
                        case: bg.querySelector('#acc-case').checked,
                        chip: bg.querySelector('#acc-chip').checked,
                        mica: bg.querySelector('#acc-mica').checked,
                    },
                };
                try {
                    const r = await api('/api/equipos_moviles/asignaciones/entregar', {
                        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload),
                    });
                    toast('Entrega registrada. Ya puedes imprimir el Acta PDF en Asignaciones.', 'ok');
                    cerrar();
                    this.cambiarTab('asignaciones');
                } catch (err) { toast(err.message, 'mal'); }
            };
        },

        modalDevolver(asigId, opts) {
            const modoCese = !!(opts && opts.modoCese);
            const a0 = (this.asignaciones || []).find(x => x.id === Number(asigId));
            // Reunir todos los equipos activos (Celular + Cargador Portátil) del mismo colaborador
            const activosColab = a0
                ? (this.asignaciones || []).filter(x => {
                    if (!['ACTIVA', 'EN_VACACIONES'].includes(x.estado)) return false;
                    if (a0.empleado_id && x.empleado_id) return Number(x.empleado_id) === Number(a0.empleado_id);
                    if (a0.dni && x.dni) return String(x.dni).trim() === String(a0.dni).trim();
                    return String(x.colaborador || '').trim() === String(a0.colaborador || '').trim();
                })
                : [];
            const listaEq = activosColab.length ? activosColab : (a0 ? [a0] : [{ id: asigId, equipo_marca_modelo: 'Equipo asignado', equipo_tipo: 'CELULAR', colaborador: '' }]);
            const prioT = t => (t === 'CELULAR' ? 0 : (t === 'TABLET' ? 1 : 2));
            listaEq.sort((x, y) => prioT(x.equipo_tipo) - prioT(y.equipo_tipo) || (x.id === Number(asigId) ? -1 : 1));

            const colabNombre = a0 ? a0.colaborador : '';
            const colabSub = a0 ? `${a0.dni || ''}${a0.area ? ' · ' + a0.area : ''}` : '';

            const cardEquipo = (eq, idx) => {
                const esPb = eq.equipo_tipo === 'CARGADOR_PORTATIL';
                const marcado = modoCese || eq.id === Number(asigId) || listaEq.length === 1;
                const valRef = Number(eq.equipo_valor_referencial || 0);
                return `
                    <div class="m-dev-item" data-asig-id="${eq.id}" data-tipo="${esc(eq.equipo_tipo || 'CELULAR')}" data-valref="${valRef}" style="border:1.5px solid ${marcado ? '#cbd5e1' : '#e2e8f0'};border-radius:11px;padding:11px 13px;background:${marcado ? '#fff' : '#f8fafc'};opacity:${marcado ? '1' : '.68'};transition:.15s">
                        <div style="display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap">
                            <label style="display:flex;align-items:center;gap:9px;cursor:pointer;min-width:0;flex:1">
                                ${listaEq.length > 1 ? `<input type="checkbox" class="js-dev-inc" ${marcado ? 'checked' : ''}>` : `<input type="hidden" class="js-dev-inc" value="1">`}
                                <span style="width:32px;height:32px;border-radius:9px;background:${esPb ? '#ecfeff;color:#0891b2' : '#eff6ff;color:#2563eb'};display:inline-flex;align-items:center;justify-content:center;flex-shrink:0">
                                    <i class="fas ${esPb ? 'fa-battery-full' : 'fa-mobile-screen-button'}"></i>
                                </span>
                                <span style="min-width:0">
                                    <b style="color:#0f172a;font-size:.84rem">${esc(eq.equipo_marca_modelo)}</b>
                                    <span class="em-badge ${esPb ? 'em-b-cyan' : 'em-b-blue'}" style="margin-left:5px">${esc(TIPOS_EQUIPO[eq.equipo_tipo] || eq.equipo_tipo)}</span>
                                    <div style="font-size:.72rem;color:#64748b" class="em-mono">${esc(eq.equipo_imei || eq.equipo_serie || eq.codigo_acta || '')}${eq.linea_numero ? ' · 📱 ' + esc(eq.linea_numero) : ''}${valRef > 0 ? ` · Valor ref.: S/ ${valRef.toFixed(2)}` : ''}</div>
                                </span>
                            </label>
                            <div style="min-width:265px">
                                <select class="em-sel js-dev-res" data-td-select="off" style="height:33px;font-size:.77rem;font-weight:700">
                                    <option value="CONFORME">✅ Devuelto conforme (Completo)</option>
                                    <option value="FALTANTE_ACCESORIO">🔌 Equipo OK — Falta cable / adaptador / cargador</option>
                                    <option value="DANADO">🔧 Devuelto con daño físico (y/o faltantes)</option>
                                    <option value="PERDIDO">🚨 No devuelve — Alega Pérdida</option>
                                    <option value="ROBADO">🚨 No devuelve — Alega Robo</option>
                                    <option value="NO_DEVUELTO">⛔ No devuelve / Retención al cese</option>
                                </select>
                            </div>
                        </div>

                        <div class="js-dev-det" style="margin-top:10px;padding-top:9px;border-top:1px dashed #e2e8f0;display:${marcado ? 'block' : 'none'}">
                            <!-- Campos para CONFORME / DANADO -->
                            <div class="js-dev-blk-ok" style="display:grid;grid-template-columns:1fr 1.4fr;gap:8px">
                                <div class="em-campo">
                                    <label>Destino en inventario</label>
                                    <select class="em-sel js-dev-dest" data-td-select="off" style="height:33px;font-size:.77rem">
                                        <option value="DISPONIBLE">Disponible en Almacén</option>
                                        <option value="EN_SOPORTE">Enviar a Soporte Técnico</option>
                                        <option value="DE_BAJA">Dar de Baja</option>
                                    </select>
                                </div>
                                <div class="em-campo">
                                    <label>Condición / Detalle de recepción</label>
                                    <input class="em-inp js-dev-cond" value="BUEN ESTADO" placeholder="Ej: PANTALLA ROTA, SIN CARGADOR, GOLPEADO..." style="height:33px;font-size:.77rem">
                                </div>
                            </div>

                            <!-- Campos extra para INCIDENCIA (DANADO / PERDIDO / ROBADO / NO_DEVUELTO) -->
                            <div class="js-dev-blk-inc" style="display:none;margin-top:8px;background:#fef2f2;border:1px solid #fecaca;border-radius:9px;padding:9px 11px">
                                <div style="font-size:.73rem;font-weight:700;color:#991b1b;margin-bottom:7px">
                                    <i class="fas fa-triangle-exclamation"></i> Se creará automáticamente una Incidencia y (si ingresas monto) el Descuento para Liquidación / Planilla
                                </div>
                                <div class="js-dev-acc-wrap" style="display:none;margin-bottom:8px;padding:7px 9px;background:#fff;border:1px solid #fed7aa;border-radius:8px">
                                    <div style="font-size:.71rem;font-weight:700;color:#9a3412;margin-bottom:5px"><i class="fas fa-plug"></i> Marca los accesorios NO devueltos (aplica descuento):</div>
                                    <div style="display:flex;flex-wrap:wrap;gap:10px;font-size:.75rem;color:#1e293b">
                                        <label style="display:inline-flex;align-items:center;gap:4px;cursor:pointer;font-weight:600"><input type="checkbox" class="js-dev-acc" value="Cable USB / Tipo C"> Cable USB</label>
                                        <label style="display:inline-flex;align-items:center;gap:4px;cursor:pointer;font-weight:600"><input type="checkbox" class="js-dev-acc" value="Adaptador de energía (cubo)"> Adaptador de energía</label>
                                        <label style="display:inline-flex;align-items:center;gap:4px;cursor:pointer;font-weight:600"><input type="checkbox" class="js-dev-acc" value="Cargador completo (cubo + cable)"> Cargador completo</label>
                                        <label style="display:inline-flex;align-items:center;gap:4px;cursor:pointer;font-weight:600"><input type="checkbox" class="js-dev-acc" value="Funda / Carcasa"> Funda / Carcasa</label>
                                        <label style="display:inline-flex;align-items:center;gap:4px;cursor:pointer;font-weight:600"><input type="checkbox" class="js-dev-acc" value="Caja / Otros accesorios"> Caja / Otros</label>
                                    </div>
                                </div>
                                <div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:8px">
                                    <div class="em-campo">
                                        <label>Descuento a aplicar (S/)</label>
                                        <input type="number" step="0.01" min="0" class="em-inp js-dev-monto" value="0" placeholder="0.00" style="height:33px;font-size:.78rem;background:#fff">
                                    </div>
                                    <div class="em-campo">
                                        <label>Cuotas</label>
                                        <input type="number" min="1" max="12" class="em-inp js-dev-cuotas" value="1" style="height:33px;font-size:.78rem;background:#fff">
                                    </div>
                                    <div class="em-campo js-dev-den-wrap" style="display:none">
                                        <label>Denuncia policial</label>
                                        <select class="em-sel js-dev-den" data-td-select="off" style="height:33px;font-size:.76rem;background:#fff">
                                            <option value="NO_PRESENTADA">No presentada</option>
                                            <option value="EN_TRAMITE">En trámite</option>
                                            <option value="PRESENTADA">Presentada</option>
                                        </select>
                                    </div>
                                </div>
                                <div class="em-campo js-dev-nroh-wrap" style="display:none;margin-top:7px">
                                    <label>N° Denuncia / Comisaría (si aplica)</label>
                                    <input class="em-inp js-dev-nroden" placeholder="Ej: Comisaría Ayacucho — Denuncia N° 1234-2026" style="height:32px;font-size:.76rem;background:#fff">
                                </div>
                                <div class="em-campo" style="margin-top:7px">
                                    <label>Accesorios faltantes / Observación de daño o alegato</label>
                                    <input class="em-inp js-dev-obs" placeholder="Ej: Devuelve sin cargador original / Alega pérdida en ruta / Pantalla trizada..." style="height:32px;font-size:.76rem;background:#fff">
                                </div>
                            </div>

                            <!-- Opciones de línea / monitoreo -->
                            <div style="display:flex;gap:14px;flex-wrap:wrap;margin-top:8px;font-size:.76rem">
                                ${!esPb && eq.linea_numero ? `
                                    <label class="js-dev-lin-ok-lbl" style="display:inline-flex;align-items:center;gap:5px;font-weight:600;cursor:pointer">
                                        <input type="checkbox" class="js-dev-lin" checked> Liberar línea (${esc(eq.linea_numero)}) a Disponible
                                    </label>
                                    <label class="js-dev-lin-blq-lbl" style="display:none;align-items:center;gap:5px;font-weight:600;color:#b91c1c;cursor:pointer">
                                        <input type="checkbox" class="js-dev-blq" checked> Bloquear línea (${esc(eq.linea_numero)})
                                    </label>
                                ` : ''}
                                ${!esPb ? `
                                    <label class="js-dev-unv-lbl" style="display:inline-flex;align-items:center;gap:5px;font-weight:600;color:#0891b2;cursor:pointer">
                                        <input type="checkbox" class="js-dev-unv" checked> Desvincular app en Monitoreo
                                    </label>
                                    <label class="js-dev-robo-lbl" style="display:none;align-items:center;gap:5px;font-weight:600;color:#dc2626;cursor:pointer">
                                        <input type="checkbox" class="js-dev-robo"> Activar Modo Robo GPS (Monitoreo)
                                    </label>
                                ` : ''}
                            </div>
                        </div>
                    </div>
                `;
            };

            const html = `
                <div style="display:flex;flex-direction:column;gap:11px">
                    ${colabNombre ? `
                        <div style="background:#f8fafc;border:1px solid #e2e8f0;border-radius:10px;padding:9px 13px;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px">
                            <div>
                                <b style="color:#0f172a;font-size:.88rem">${esc(colabNombre)}</b>
                                ${colabSub ? `<div style="font-size:.74rem;color:#64748b">${esc(colabSub)}</div>` : ''}
                            </div>
                            <span style="font-size:.74rem;font-weight:700;color:#0369a1;background:#e0f2fe;padding:3px 9px;border-radius:999px">
                                ${listaEq.length} equipo(s) activo(s)
                            </span>
                        </div>
                    ` : ''}

                    <div style="display:grid;grid-template-columns:1.4fr 1fr;gap:10px">
                        <div class="em-campo">
                            <label>Motivo de Devolución / Retiro *</label>
                            <select class="em-sel" id="m-dev-mot-tipo" data-td-select="off" style="height:35px;font-size:.8rem;font-weight:600">
                                <option value="Renuncia voluntaria" ${modoCese ? 'selected' : ''}>Renuncia voluntaria (Cese)</option>
                                <option value="No renovación / Término de contrato">No renovación / Término de contrato (Cese)</option>
                                <option value="Despido / Cese laboral">Despido / Cese laboral (Cese)</option>
                                <option value="Cambio de área / puesto">Cambio de área / puesto</option>
                                <option value="Devolución regular a almacén" ${!modoCese ? 'selected' : ''}>Devolución regular a almacén</option>
                            </select>
                        </div>
                        <div class="em-campo">
                            <label>Fecha de Devolución / Cese *</label>
                            <input type="date" class="em-inp" id="m-dev-fec" value="${hoyIso()}" style="height:35px">
                        </div>
                    </div>

                    <div style="display:flex;flex-direction:column;gap:9px" id="m-dev-lista">
                        ${listaEq.map((e, i) => cardEquipo(e, i)).join('')}
                    </div>

                    <div class="em-campo">
                        <label>Observación general (se imprime en el Acta de Devolución)</label>
                        <textarea class="em-ta" id="m-dev-obs-gen" rows="2" placeholder="Notas adicionales de recepción o cierre de equipos por cese..."></textarea>
                    </div>

                    <div id="m-dev-resumen" style="background:#f0fdf4;border:1px solid #86efac;border-radius:10px;padding:9px 13px;font-size:.78rem;color:#166534;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px"></div>
                </div>
            `;

            const { bg, cerrar } = abrirModal(
                modoCese ? 'Retiro / Liquidación de Equipos por Cese' : 'Devolución / Retiro de Equipos Corporativos',
                'fa-rotate-left',
                html,
                `<button type="button" class="em-btn em-m-close">Cancelar</button>
                 <button type="button" class="em-btn em-btn-bad" id="m-dev-ok"><i class="fas fa-check"></i> Confirmar Devolución</button>`,
                true
            );

            const selMot = bg.querySelector('#m-dev-mot-tipo');
            const esMotivoCese = () => {
                const v = (selMot?.value || '').toLowerCase();
                return v.includes('renuncia') || v.includes('renovaci') || v.includes('despido') || v.includes('cese');
            };

            const actualizarResumen = () => {
                let nSel = 0, nInc = 0, totDesc = 0;
                bg.querySelectorAll('.m-dev-item').forEach(card => {
                    const chk = card.querySelector('.js-dev-inc');
                    const activo = chk.type === 'checkbox' ? chk.checked : true;
                    if (!activo) return;
                    nSel++;
                    const res = card.querySelector('.js-dev-res').value;
                    if (res !== 'CONFORME') {
                        nInc++;
                        totDesc += Math.max(0, Number(card.querySelector('.js-dev-monto')?.value || 0));
                    }
                });
                const box = bg.querySelector('#m-dev-resumen');
                if (!box) return;
                if (nInc > 0) {
                    box.style.background = '#fef2f2';
                    box.style.borderColor = '#fca5a5';
                    box.style.color = '#991b1b';
                    box.innerHTML = `
                        <div>
                            <b><i class="fas fa-file-invoice-dollar"></i> ${nSel} equipo(s) · ${nInc} incidencia(s) automática(s)</b>
                            ${totDesc > 0 ? `<div style="font-size:.72rem;margin-top:2px">Este monto aparecerá automáticamente en <b>Descuentos RRHH</b> y en <b>Liquidaciones por Cese (Planilla)</b>.</div>` : ''}
                        </div>
                        <div style="font-size:.95rem;font-weight:800">Descuento total: S/ ${totDesc.toFixed(2)}</div>
                    `;
                } else {
                    box.style.background = '#f0fdf4';
                    box.style.borderColor = '#86efac';
                    box.style.color = '#166534';
                    box.innerHTML = `
                        <div><b><i class="fas fa-circle-check"></i> ${nSel} equipo(s) devueltos conformes (Sin adeudo)</b></div>
                        <div style="font-weight:700">Descuento: S/ 0.00</div>
                    `;
                }
            };

            const syncCard = (card) => {
                const chk = card.querySelector('.js-dev-inc');
                const activo = chk.type === 'checkbox' ? chk.checked : true;
                const det = card.querySelector('.js-dev-det');
                card.style.opacity = activo ? '1' : '.62';
                card.style.background = activo ? '#fff' : '#f8fafc';
                if (det) det.style.display = activo ? 'block' : 'none';
                if (!activo) { actualizarResumen(); return; }

                const res = card.querySelector('.js-dev-res').value;
                const blkOk = card.querySelector('.js-dev-blk-ok');
                const blkInc = card.querySelector('.js-dev-blk-inc');
                const selDest = card.querySelector('.js-dev-dest');
                const inpCond = card.querySelector('.js-dev-cond');
                const inpMonto = card.querySelector('.js-dev-monto');
                const inpCuotas = card.querySelector('.js-dev-cuotas');
                const denWrap = card.querySelector('.js-dev-den-wrap');
                const nroWrap = card.querySelector('.js-dev-nroh-wrap');
                const accWrap = card.querySelector('.js-dev-acc-wrap');
                const linOk = card.querySelector('.js-dev-lin-ok-lbl');
                const linBlq = card.querySelector('.js-dev-lin-blq-lbl');
                const unvLbl = card.querySelector('.js-dev-unv-lbl');
                const roboLbl = card.querySelector('.js-dev-robo-lbl');
                const valRef = Number(card.dataset.valref || 0);

                const esPerdidaRobo = ['PERDIDO', 'ROBADO', 'NO_DEVUELTO'].includes(res);
                if (blkOk) blkOk.style.display = esPerdidaRobo ? 'none' : 'grid';
                if (blkInc) blkInc.style.display = res === 'CONFORME' ? 'none' : 'block';
                if (accWrap) accWrap.style.display = ['FALTANTE_ACCESORIO', 'DANADO'].includes(res) ? 'block' : 'none';
                if (denWrap) denWrap.style.display = esPerdidaRobo ? 'flex' : 'none';
                if (nroWrap) nroWrap.style.display = esPerdidaRobo ? 'flex' : 'none';
                if (linOk) linOk.style.display = esPerdidaRobo ? 'none' : 'inline-flex';
                if (linBlq) linBlq.style.display = esPerdidaRobo ? 'inline-flex' : 'none';
                if (unvLbl) unvLbl.style.display = esPerdidaRobo ? 'none' : 'inline-flex';
                if (roboLbl) roboLbl.style.display = esPerdidaRobo ? 'inline-flex' : 'none';

                if (res === 'CONFORME') {
                    if (selDest && selDest.value === 'EN_SOPORTE') selDest.value = 'DISPONIBLE';
                    if (inpCond && (!inpCond.value.trim() || inpCond.value.includes('DAÑO') || inpCond.value.includes('FALTA'))) inpCond.value = 'BUEN ESTADO';
                    card.style.borderColor = '#cbd5e1';
                } else if (res === 'FALTANTE_ACCESORIO') {
                    if (selDest) selDest.value = 'DISPONIBLE';
                    const faltSel = Array.from(card.querySelectorAll('.js-dev-acc:checked')).map(c => c.value);
                    if (inpCond) inpCond.value = faltSel.length ? `EQUIPO OK — FALTA: ${faltSel.join(', ').toUpperCase()}` : 'EQUIPO OK — FALTAN ACCESORIOS';
                    card.style.borderColor = '#f59e0b';
                } else if (res === 'DANADO') {
                    if (selDest) selDest.value = 'EN_SOPORTE';
                    if (inpCond && (inpCond.value.trim().toUpperCase() === 'BUEN ESTADO' || inpCond.value.startsWith('EQUIPO OK'))) inpCond.value = 'DEVUELTO CON DAÑO / FALTANTE';
                    card.style.borderColor = '#f59e0b';
                } else {
                    if (inpMonto && Number(inpMonto.value || 0) === 0 && valRef > 0) inpMonto.value = valRef.toFixed(2);
                    card.style.borderColor = '#ef4444';
                }
                if (inpCuotas && esMotivoCese()) inpCuotas.value = '1';
                actualizarResumen();
            };

            bg.querySelectorAll('.m-dev-item').forEach(card => {
                const chk = card.querySelector('.js-dev-inc');
                if (chk && chk.type === 'checkbox') chk.onchange = () => syncCard(card);
                card.querySelector('.js-dev-res').onchange = () => syncCard(card);
                const inpM = card.querySelector('.js-dev-monto');
                if (inpM) inpM.oninput = () => actualizarResumen();
                card.querySelectorAll('.js-dev-acc').forEach(cb => {
                    cb.onchange = () => {
                        if (card.querySelector('.js-dev-res').value === 'FALTANTE_ACCESORIO') {
                            const falt = Array.from(card.querySelectorAll('.js-dev-acc:checked')).map(c => c.value);
                            const inpCond = card.querySelector('.js-dev-cond');
                            if (inpCond) inpCond.value = falt.length ? `EQUIPO OK — FALTA: ${falt.join(', ').toUpperCase()}` : 'EQUIPO OK — FALTAN ACCESORIOS';
                        }
                    };
                });
                syncCard(card);
            });
            if (selMot) selMot.onchange = () => {
                if (esMotivoCese()) {
                    bg.querySelectorAll('.js-dev-cuotas').forEach(c => { c.value = '1'; });
                }
                actualizarResumen();
            };

            bg.querySelector('#m-dev-ok').onclick = async () => {
                const items = [];
                const obsGen = (bg.querySelector('#m-dev-obs-gen')?.value || '').trim();
                bg.querySelectorAll('.m-dev-item').forEach(card => {
                    const chk = card.querySelector('.js-dev-inc');
                    const activo = chk.type === 'checkbox' ? chk.checked : true;
                    if (!activo) return;
                    const res = card.querySelector('.js-dev-res').value;
                    const monto = Math.max(0, Number(card.querySelector('.js-dev-monto')?.value || 0));
                    const obsItem = (card.querySelector('.js-dev-obs')?.value || '').trim();
                    const accFalt = Array.from(card.querySelectorAll('.js-dev-acc:checked')).map(c => c.value).join(', ');
                    items.push({
                        asignacion_id: Number(card.dataset.asigId),
                        resultado: res,
                        estado_equipo_destino: card.querySelector('.js-dev-dest')?.value || 'DISPONIBLE',
                        condicion_devolucion: (card.querySelector('.js-dev-cond')?.value || '').trim(),
                        accesorios_afectados: accFalt,
                        observaciones: [obsItem, obsGen].filter(Boolean).join(' · '),
                        aplica_descuento: res !== 'CONFORME' && monto > 0,
                        monto_descuento: res !== 'CONFORME' ? monto : 0,
                        cuotas_descuento: Number(card.querySelector('.js-dev-cuotas')?.value || 1),
                        denuncia_policial: card.querySelector('.js-dev-den')?.value || 'NO_PRESENTADA',
                        nro_denuncia_comisaria: (card.querySelector('.js-dev-nroden')?.value || '').trim(),
                        liberar_linea: card.querySelector('.js-dev-lin') ? card.querySelector('.js-dev-lin').checked : true,
                        bloquear_linea: card.querySelector('.js-dev-blq') ? card.querySelector('.js-dev-blq').checked : true,
                        desvincular_app: card.querySelector('.js-dev-unv') ? card.querySelector('.js-dev-unv').checked : true,
                        activar_modo_robo: card.querySelector('.js-dev-robo') ? card.querySelector('.js-dev-robo').checked : false,
                    });
                });

                if (!items.length) {
                    toast('Marca al menos un equipo para procesar.', 'mal');
                    return;
                }

                try {
                    const r = await api('/api/equipos_moviles/asignaciones/devolver_lote', {
                        method: 'POST', headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({
                            fecha_devolucion: bg.querySelector('#m-dev-fec').value,
                            motivo: selMot ? selMot.value : 'Devolución de equipo corporativo',
                            es_cese: esMotivoCese(),
                            items,
                        }),
                    });
                    const extraInc = (r.incidencias && r.incidencias.length)
                        ? ` · Incidencia(s): ${r.incidencias.join(', ')}`
                        : '';
                    const extraDesc = r.total_descuento > 0
                        ? ` · Descuento registrado: S/ ${Number(r.total_descuento).toFixed(2)}`
                        : '';
                    toast(`Proceso completado (${r.procesados} equipo(s))${extraInc}${extraDesc}`, 'ok');
                    cerrar();
                    this.cargarTab(this.tab);
                } catch (e) { toast(e.message, 'mal'); }
            };
        },

        async modalCambiar(asig) {
            if (!asig) return;
            const qsHist = new URLSearchParams();
            if (asig.empleado_id) qsHist.set('empleado_id', asig.empleado_id);
            else if (asig.dni) qsHist.set('dni', asig.dni);
            else qsHist.set('nombre', asig.colaborador || '');
            const [eqResp, histResp] = await Promise.all([
                api('/api/equipos_moviles/equipos?estado=DISPONIBLE'),
                api(`/api/equipos_moviles/historial_titular?${qsHist.toString()}`),
            ]);
            const dispTodos = eqResp.equipos || [];
            let activasColab = (histResp.asignaciones || []).filter(a => a.estado === 'ACTIVA' || a.estado === 'EN_VACACIONES');
            if (!activasColab.some(a => a.id === asig.id)) activasColab.unshift(asig);
            const prioTipo = t => (t === 'CELULAR' ? 0 : (t === 'TABLET' ? 1 : (t === 'CARGADOR_PORTATIL' ? 2 : 3)));
            activasColab.sort((x, y) => prioTipo(x.equipo_tipo) - prioTipo(y.equipo_tipo) || y.id - x.id);

            const html = `
                <div class="em-alert-banner amber">
                    <i class="fas fa-right-left"></i>
                    <div><b>Cambio de equipo para ${esc(asig.colaborador)}</b>${activasColab.length > 1 ? ` · Tiene <b>${activasColab.length} equipos activos</b>; elige abajo cuál deseas cambiar.` : ''}</div>
                </div>
                <div class="em-grid-2">
                    <div class="em-campo em-span-2">
                        <label>1. Equipo Actual del Colaborador a Cambiar *</label>
                        <select class="em-sel" id="m-cmb-orig">
                            ${activasColab.map(a => `<option value="${a.id}" ${a.id === asig.id ? 'selected' : ''}>[${esc(TIPOS_EQUIPO[a.equipo_tipo] || a.equipo_tipo)}] ${esc(a.equipo_marca_modelo)} · ${esc(a.equipo_imei || a.equipo_serie || 'Sin IMEI/Serie')}${a.linea_numero ? ' · Línea ' + esc(a.linea_numero) : ''} (${esc(a.codigo_acta)})</option>`).join('')}
                        </select>
                    </div>
                    <div class="em-campo em-span-2">
                        <label style="display:flex;justify-content:space-between;align-items:center;gap:8px">
                            <span>2. Nuevo Equipo de Reemplazo (Disponible) *</span>
                            <span style="text-transform:none;font-weight:600;color:#0891b2;cursor:pointer"><input type="checkbox" id="m-cmb-alltipos"> Mostrar todos los tipos</span>
                        </label>
                        <select class="em-sel" id="m-cmb-eq"></select>
                    </div>
                    <div class="em-campo"><label>Fecha del Cambio</label><input type="date" class="em-inp" id="m-cmb-fec" value="${hoyIso()}"></div>
                    <div class="em-campo"><label>Estado destino del equipo devuelto</label>
                        <select class="em-sel" id="m-cmb-estant">
                            <option value="EN_SOPORTE">Enviar a Soporte Técnico</option>
                            <option value="DISPONIBLE">Disponible en Almacén</option>
                            <option value="DE_BAJA">De Baja</option>
                        </select>
                    </div>
                    <div class="em-campo"><label>Condición del Equipo Devuelto</label><input class="em-inp" id="m-cmb-cdev" value="" placeholder="Ej: PANTALLA ROTA, FALLA BATERÍA"></div>
                    <div class="em-campo"><label>Condición del Equipo Nuevo</label><input class="em-inp" id="m-cmb-cent" value="USADO" placeholder="Ej: NUEVO, USADO, PANTALLA REPARADA"></div>
                    <div class="em-campo em-span-2"><label>Motivo / Observaciones</label><input class="em-inp" id="m-cmb-mot" value="Cambio de equipo por avería / reposición"></div>
                    <label id="m-cmb-lin-wrap" style="font-size:.82rem;font-weight:600"><input type="checkbox" id="m-cmb-lin" checked> <span id="m-cmb-lin-txt">Mantener la misma línea empresarial</span></label>
                    <label id="m-cmb-unv-wrap" style="font-size:.82rem;font-weight:600;color:#0891b2"><input type="checkbox" id="m-cmb-unv" checked> Desvincular app móvil en Monitoreo (permitir login en el celular nuevo)</label>
                </div>
            `;
            const { bg, cerrar } = abrirModal(
                'Registrar Cambio de Equipo (Genera Acta de Cambio)', 'fa-right-left', html,
                `<button type="button" class="em-btn em-m-close">Cancelar</button><button type="button" class="em-btn em-btn-prim" id="m-cmb-ok"><i class="fas fa-check"></i> Ejecutar Cambio</button>`
            );

            const selOrig = bg.querySelector('#m-cmb-orig');
            const selEq = bg.querySelector('#m-cmb-eq');
            const chkAll = bg.querySelector('#m-cmb-alltipos');
            const inpCdev = bg.querySelector('#m-cmb-cdev');
            const linWrap = bg.querySelector('#m-cmb-lin-wrap');
            const linTxt = bg.querySelector('#m-cmb-lin-txt');
            const chkLin = bg.querySelector('#m-cmb-lin');
            const unvWrap = bg.querySelector('#m-cmb-unv-wrap');
            const chkUnv = bg.querySelector('#m-cmb-unv');

            const getOrig = () => activasColab.find(a => a.id === Number(selOrig.value)) || asig;

            const actualizarPorOrigen = (tocarCond) => {
                const orig = getOrig();
                const esCel = orig.equipo_tipo === 'CELULAR' || orig.equipo_tipo === 'TABLET';
                const listaDisp = chkAll.checked
                    ? dispTodos
                    : dispTodos.filter(e => e.tipo === orig.equipo_tipo);

                selEq.innerHTML = `<option value="">-- Seleccionar ${esc((TIPOS_EQUIPO[orig.equipo_tipo] || 'equipo').toLowerCase())} disponible (${listaDisp.length}) --</option>` +
                    listaDisp.map(e => `<option value="${e.id}">[${esc(TIPOS_EQUIPO[e.tipo] || e.tipo)}] ${esc(e.codigo_interno)} — ${esc(e.marca_modelo)} · ${esc(e.imei1 || e.numero_serie || '')} (${esc(e.condicion)})</option>`).join('');

                if (tocarCond) {
                    inpCdev.value = esCel ? 'PANTALLA / AVERÍA EN CAMPO' : 'FALLA DE CARGA / DESGASTE';
                }
                if (orig.linea_numero) {
                    linWrap.style.display = 'inline-flex';
                    linTxt.textContent = `Mantener la misma línea empresarial (${orig.linea_numero})`;
                    chkLin.checked = true;
                } else {
                    linWrap.style.display = esCel ? 'inline-flex' : 'none';
                    linTxt.textContent = 'Mantener la misma línea empresarial (sin línea)';
                    chkLin.checked = false;
                }
                unvWrap.style.display = esCel ? 'inline-flex' : 'none';
                chkUnv.checked = esCel;
            };

            selOrig.onchange = () => actualizarPorOrigen(true);
            chkAll.onchange = () => actualizarPorOrigen(false);
            actualizarPorOrigen(true);

            bg.querySelector('#m-cmb-ok').onclick = async () => {
                const orig = getOrig();
                const nid = selEq.value;
                if (!nid) return toast('Seleccione el equipo de reemplazo', 'mal');
                try {
                    const r = await api(`/api/equipos_moviles/asignaciones/${orig.id}/cambiar`, {
                        method: 'POST', headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({
                            nuevo_equipo_id: Number(nid),
                            fecha_cambio: bg.querySelector('#m-cmb-fec').value,
                            estado_anterior_destino: bg.querySelector('#m-cmb-estant').value,
                            condicion_devolucion: inpCdev.value,
                            condicion_entrega: bg.querySelector('#m-cmb-cent').value,
                            motivo: bg.querySelector('#m-cmb-mot').value,
                            mantener_linea: chkLin.checked,
                            desvincular_app: chkUnv.checked,
                        }),
                    });
                    toast(`Cambio ejecutado (${r.codigo_acta})` + (r.app_desvinculada ? ' y app desvinculada para el nuevo celular.' : '. Descarga el Acta de Cambio PDF.'), 'ok');
                    cerrar();
                    this.cargarTab(this.tab);
                } catch (e) { toast(e.message, 'mal'); }
            };
        },

        modalVacaciones(asig) {
            if (!asig) return;
            const html = `
                <div class="em-grid-2">
                    <div class="em-campo"><label>Inicio de Vacaciones</label><input type="date" class="em-inp" id="m-vac-ini" value="${hoyIso()}"></div>
                    <div class="em-campo"><label>Fin de Vacaciones</label><input type="date" class="em-inp" id="m-vac-fin"></div>
                    <div class="em-campo em-span-2"><label>Observaciones técnicas al recibir en custodia</label><textarea class="em-ta" id="m-vac-obs" placeholder="Buen estado, entrega cargador y chip..."></textarea></div>
                    <label class="em-span-2" style="font-size:.82rem;font-weight:600;color:#0891b2"><input type="checkbox" id="m-vac-unv" checked> Desvincular app móvil en Monitoreo mientras el equipo está en custodia</label>
                </div>
            `;
            const { bg, cerrar } = abrirModal(
                `Custodia Temporal por Vacaciones — ${esc(asig.colaborador)}`, 'fa-umbrella-beach', html,
                `<button type="button" class="em-btn em-m-close">Cancelar</button><button type="button" class="em-btn em-btn-prim" id="m-vac-ok"><i class="fas fa-check"></i> Pasar a Custodia</button>`
            );
            bg.querySelector('#m-vac-ok').onclick = async () => {
                try {
                    const r = await api(`/api/equipos_moviles/asignaciones/${asig.id}/vacaciones`, {
                        method: 'POST', headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({
                            fecha_vac_inicio: bg.querySelector('#m-vac-ini').value,
                            fecha_vac_fin: bg.querySelector('#m-vac-fin').value,
                            observaciones: bg.querySelector('#m-vac-obs').value,
                            desvincular_app: bg.querySelector('#m-vac-unv').checked,
                        }),
                    });
                    toast('Equipo registrado en custodia por vacaciones' + (r.app_desvinculada ? ' y app desvinculada.' : '. Ya puedes generar la Ficha PDF.'), 'ok');
                    cerrar();
                    this.cargarTab(this.tab);
                } catch (e) { toast(e.message, 'mal'); }
            };
        },

        modalPdfsAsignacion(a) {
            if (!a) return;
            const base = `/api/equipos_moviles/pdf/asignacion/${a.id}`;
            const cards = [
                { url: `${base}/entrega_celular`, tit: 'Acta de Entrega de Celular', sub: 'Carta compromiso + Cuadro oficial (2 págs.)' },
                { url: `${base}/entrega_cargador`, tit: 'Acta de Entrega de Cargador Portátil', sub: 'Carta compromiso + Cuadro Power Bank(s)' },
                { url: `${base}/declaracion_jurada`, tit: 'Declaración Jurada + Anexos I y II', sub: 'Compromiso, Flujograma 7 Pasos y Política POL-TI-001 completa' },
                { url: `${base}/politica_ti`, tit: 'Política de Seguridad TI (POL-TI-001)', sub: 'Normas de confidencialidad, custodia y sanciones RIT (solo política)' },
                { url: `${base}/cambio`, tit: 'Acta de Cambio de Equipo', sub: 'Tabla equipo devuelto + equipo entregado' },
                { url: `${base}/devolucion`, tit: 'Acta de Devolución de Equipo', sub: 'Constancia de devolución a Sistemas/Almacén' },
                { url: `${base}/vacaciones`, tit: 'Ficha de Custodia por Vacaciones', sub: 'Entrega y devolución temporal por vacaciones' },
            ];
            const html = `
                <div style="font-size:.83rem;color:#475569">Selecciona el formato oficial de <b>Consorcio ECMAN - RADIAN</b> a generar en PDF para <b>${esc(a.colaborador)}</b> (${esc(a.equipo_marca_modelo)}):</div>
                <div class="em-pdf-grid">
                    ${cards.map(c => `<a class="em-pdf-card" href="${c.url}" target="_blank" rel="noopener"><i class="fas fa-file-pdf"></i><div><b>${esc(c.tit)}</b><span>${esc(c.sub)}</span></div></a>`).join('')}
                </div>
            `;
            abrirModal(`Actas Oficiales PDF — ${esc(a.codigo_acta)}`, 'fa-file-pdf', html);
        },

        async modalAppOta() {
            const fmtMB = (bytes) => {
                const n = Number(bytes) || 0;
                if (n <= 0) return '0 MB';
                return (n / (1024 * 1024)).toFixed(2) + ' MB';
            };
            const normTxt = (s) => String(s || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
            const linkWa = (tel, vName, url) => {
                const dig = String(tel || '').replace(/\D+/g, '');
                if (!dig) return '';
                const fono = dig.startsWith('51') ? dig : '51' + dig;
                const msg = `Hola, ya está disponible la actualización de la App TECHDITO (v${vName}). Descárgala e instálala aquí: ${url}`;
                return `https://wa.me/${fono}?text=${encodeURIComponent(msg)}`;
            };

            const { bg } = abrirModal(
                'Actualización App Móvil TECHDITO (OTA)',
                'fa-mobile-screen-button',
                `<div class="em-vacio" style="padding:26px"><i class="fas fa-circle-notch fa-spin" style="color:#0891b2"></i><b>Consultando versión OTA publicada...</b></div>`,
                `<button type="button" class="em-btn em-m-close">Cerrar</button>
                 <button type="button" class="em-btn em-btn-prim" id="m-ota-pub" disabled><i class="fas fa-cloud-arrow-up"></i> Publicar Actualización</button>`,
                true
            );
            const bd = bg.querySelector('.em-modal-bd');
            const btnPub = bg.querySelector('#m-ota-pub');

            let estado = null;
            let apkFile = null;
            let alcanceActual = 'TODOS';
            let seleccionados = new Set(); // Set de id_usuario (number)
            let catalogoUsuarios = [];
            let tabOta = 'publicar';
            let segCache = null;
            let segFiltroEst = 'TODOS';
            let segFiltroArea = '';
            let segFiltroQ = '';

            const pintar = (st) => {
                estado = st;
                apkFile = null;
                alcanceActual = 'TODOS';
                seleccionados = new Set();
                if (Array.isArray(st.usuarios)) catalogoUsuarios = st.usuarios;

                const gen = st.general && st.general.activa ? st.general : null;
                const dirg = st.dirigida && st.dirigida.activa ? st.dirigida : null;
                const vcSug = (Number(st.versionCode) || 0) + 1;
                const apks = Array.isArray(st.apks) ? st.apks : [];

                const cardGeneral = gen
                    ? `
                        <div style="background:#f0fdf4;border:1px solid #86efac;border-radius:12px;padding:11px 14px;display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap">
                            <div>
                                <div style="display:flex;align-items:center;gap:7px;flex-wrap:wrap">
                                    <span style="background:#16a34a;color:#fff;font-size:.69rem;font-weight:700;padding:2px 8px;border-radius:999px"><i class="fas fa-globe"></i> TODOS</span>
                                    <b style="color:#0f172a;font-size:.9rem">v${esc(gen.versionName)} · versionCode ${esc(gen.versionCode)}</b>
                                    <span style="background:${gen.obligatoria ? '#fee2e2;color:#b91c1c' : '#e0f2fe;color:#0369a1'};font-size:.68rem;font-weight:700;padding:2px 7px;border-radius:999px">
                                        ${gen.obligatoria ? 'OBLIGATORIA' : 'Opcional'}
                                    </span>
                                </div>
                                <div style="font-size:.75rem;color:#334155;margin-top:3px">
                                    <b>APK:</b> <code>${esc(gen.archivo)}</code> (${fmtMB(gen.tamano_bytes)})
                                    ${gen.actualizado_en ? ` · ${esc(gen.actualizado_en)}` : ''}
                                    ${gen.actualizado_por ? ` por <b>${esc(gen.actualizado_por)}</b>` : ''}
                                </div>
                                ${gen.notas ? `<div style="font-size:.74rem;color:#475569;margin-top:3px"><i>"${esc(gen.notas)}"</i></div>` : ''}
                            </div>
                            <div style="display:flex;gap:6px;flex-wrap:wrap">
                                <button type="button" class="em-btn" id="m-ota-reenviar-gen" style="height:30px;font-size:.74rem;color:#6d28d9;border-color:#ddd6fe;background:#f5f3ff" title="Enviar esta misma versión ya subida a 1 o varios usuarios específicos (con botón directo de WhatsApp)"><i class="fas fa-paper-plane"></i> Enviar a usuario</button>
                                <a href="${esc(gen.url)}" class="em-btn" style="height:30px;font-size:.74rem"><i class="fas fa-download" style="color:#0891b2"></i> APK</a>
                                <button type="button" class="em-btn js-ota-copy" data-url="${esc(gen.url)}" style="height:30px;font-size:.74rem"><i class="fas fa-link"></i> Copiar link</button>
                                <button type="button" class="em-btn" id="m-ota-edit-gen" style="height:30px;font-size:.74rem"><i class="fas fa-pen"></i> Editar</button>
                            </div>
                        </div>
                    `
                    : '';

                const destsDirg = dirg && Array.isArray(dirg.destinatarios) ? dirg.destinatarios : [];
                const cardDirigida = dirg
                    ? `
                        <div style="background:#f5f3ff;border:1px solid #c4b5fd;border-radius:12px;padding:11px 14px;display:flex;flex-direction:column;gap:8px">
                            <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap">
                                <div>
                                    <div style="display:flex;align-items:center;gap:7px;flex-wrap:wrap">
                                        <span style="background:#7c3aed;color:#fff;font-size:.69rem;font-weight:700;padding:2px 8px;border-radius:999px"><i class="fas fa-user-check"></i> ENVÍO DIRIGIDO (${destsDirg.length})</span>
                                        <b style="color:#0f172a;font-size:.9rem">v${esc(dirg.versionName)} · versionCode ${esc(dirg.versionCode)}</b>
                                        <span style="background:${dirg.obligatoria ? '#fee2e2;color:#b91c1c' : '#ede9fe;color:#5b21b6'};font-size:.68rem;font-weight:700;padding:2px 7px;border-radius:999px">
                                            ${dirg.obligatoria ? 'OBLIGATORIA' : 'Opcional'}
                                        </span>
                                    </div>
                                    <div style="font-size:.75rem;color:#334155;margin-top:3px">
                                        <b>APK:</b> <code>${esc(dirg.archivo)}</code> (${fmtMB(dirg.tamano_bytes)})
                                        ${dirg.actualizado_en ? ` · ${esc(dirg.actualizado_en)}` : ''}
                                    </div>
                                    ${dirg.notas ? `<div style="font-size:.74rem;color:#475569;margin-top:3px"><i>"${esc(dirg.notas)}"</i></div>` : ''}
                                </div>
                                <div style="display:flex;gap:6px;flex-wrap:wrap">
                                    <button type="button" class="em-btn em-btn-prim" id="m-ota-promover" style="height:30px;font-size:.74rem;background:#16a34a;border-color:#16a34a" title="Liberar esta versión para TODOS los usuarios"><i class="fas fa-bullhorn"></i> Liberar a Todos</button>
                                    <button type="button" class="em-btn" id="m-ota-edit-dir" style="height:30px;font-size:.74rem"><i class="fas fa-users-gear"></i> Editar usuarios</button>
                                    <button type="button" class="em-btn" id="m-ota-cancel-dir" style="height:30px;font-size:.74rem;color:#dc2626" title="Desactivar envío dirigido"><i class="fas fa-xmark"></i></button>
                                </div>
                            </div>
                            <div style="display:flex;flex-wrap:wrap;gap:6px">
                                ${destsDirg.map(u => {
                                    const wa = linkWa(u.telefono, dirg.versionName, dirg.url);
                                    return `
                                        <span style="display:inline-flex;align-items:center;gap:6px;background:#fff;border:1px solid #ddd6fe;border-radius:999px;padding:3px 9px;font-size:.73rem;color:#3b0764">
                                            <b>${esc(u.nombre || u.user)}</b>
                                            <span style="color:#64748b">@${esc(u.user)}</span>
                                            ${wa ? `<a href="${wa}" target="_blank" rel="noopener" title="Enviar enlace directo por WhatsApp a ${esc(u.nombre)}" style="color:#16a34a;text-decoration:none;font-size:.85rem"><i class="fab fa-whatsapp"></i></a>` : ''}
                                        </span>
                                    `;
                                }).join('')}
                            </div>
                        </div>
                    `
                    : '';

                const bannerVacio = (!gen && !dirg)
                    ? `<div style="background:#fffbeb;border:1px solid #fcd34d;border-radius:12px;padding:11px 14px;font-size:.8rem;color:#92400e">
                            <i class="fas fa-circle-info"></i> <b>Aún no hay una actualización OTA publicada.</b>
                            Sube un APK firmado abajo y elige si deseas enviarlo a <b>Todos</b> o solo a <b>usuarios específicos</b>.
                       </div>`
                    : '';

                const listaApksHtml = apks.length
                    ? `
                        <div style="border:1px solid #e2e8f0;border-radius:10px;overflow:hidden">
                            <div style="background:#f8fafc;padding:7px 12px;font-size:.74rem;font-weight:700;color:#475569;border-bottom:1px solid #e2e8f0;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:6px">
                                <span><i class="fas fa-box-archive"></i> APKs en el servidor (${apks.length})</span>
                                <span style="font-weight:500;color:#64748b">Reutiliza un APK ya subido para enviarlo a usuarios específicos o a todos</span>
                            </div>
                            <div style="max-height:140px;overflow-y:auto">
                                ${apks.map(a => `
                                    <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;padding:7px 12px;border-bottom:1px solid #f1f5f9;font-size:.76rem">
                                        <div style="min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">
                                            ${a.es_actual ? '<span style="background:#dcfce7;color:#15803d;font-weight:700;font-size:.65rem;padding:1px 6px;border-radius:999px;margin-right:6px">EN USO</span>' : ''}
                                            <b style="color:#0f172a">${esc(a.nombre)}</b>
                                            ${a.versionCode ? `<span style="background:#e0f2fe;color:#0369a1;font-weight:700;font-size:.66rem;padding:1px 6px;border-radius:999px;margin-left:5px">v${esc(a.versionName)} · code ${esc(a.versionCode)}</span>` : ''}
                                            <span style="color:#64748b;margin-left:6px">${fmtMB(a.tamano_bytes)} · ${esc(a.fecha_mod)}</span>
                                        </div>
                                        <div style="display:flex;gap:5px;flex-shrink:0">
                                            <button type="button" class="em-btn js-ota-usar-u" data-apk="${esc(a.nombre)}" style="height:26px;padding:0 8px;font-size:.71rem;color:#6d28d9;border-color:#ddd6fe;background:#f5f3ff" title="Enviar este APK a 1 o varios usuarios específicos"><i class="fas fa-user-check"></i> A usuarios</button>
                                            <button type="button" class="em-btn js-ota-usar-all" data-apk="${esc(a.nombre)}" style="height:26px;padding:0 8px;font-size:.71rem" title="Usar este APK para todos">A todos</button>
                                            <a href="${esc(a.url)}" class="em-btn" style="height:26px;padding:0 7px;font-size:.71rem" title="Descargar"><i class="fas fa-download"></i></a>
                                            ${a.es_actual ? '' : `<button type="button" class="em-btn js-ota-del" data-apk="${esc(a.nombre)}" style="height:26px;padding:0 7px;font-size:.71rem;color:#dc2626" title="Eliminar APK antiguo"><i class="fas fa-trash"></i></button>`}
                                        </div>
                                    </div>
                                `).join('')}
                            </div>
                        </div>
                    `
                    : '';

                bd.innerHTML = `
                    <div style="display:flex;flex-direction:column;gap:11px">
                        <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;border-bottom:1px solid #e2e8f0;padding-bottom:8px;flex-wrap:wrap">
                            <div style="display:inline-flex;background:#f1f5f9;padding:3px;border-radius:10px;gap:4px">
                                <button type="button" class="em-btn js-ota-tab" data-otab="publicar" style="height:31px;padding:0 13px;font-size:.77rem;border-radius:8px;background:#0891b2;color:#fff;border-color:transparent">
                                    <i class="fas fa-rocket"></i> Publicar y Enviar
                                </button>
                                <button type="button" class="em-btn js-ota-tab" data-otab="seguimiento" style="height:31px;padding:0 13px;font-size:.77rem;border-radius:8px;background:transparent;color:#475569;border-color:transparent">
                                    <i class="fas fa-chart-line"></i> Seguimiento de Usuarios
                                    <span id="m-ota-seg-badge" style="display:none;background:#16a34a;color:#fff;font-size:.66rem;font-weight:700;padding:1px 6px;border-radius:999px;margin-left:4px">0/0</span>
                                </button>
                            </div>
                        </div>

                        <div id="m-ota-pane-pub" style="display:flex;flex-direction:column;gap:11px">
                        ${bannerVacio}
                        ${cardGeneral}
                        ${cardDirigida}

                        <div style="border:1px solid #e2e8f0;border-radius:12px;padding:14px;background:#fff">
                            <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:10px">
                                <div style="font-size:.83rem;font-weight:700;color:#0f172a;display:flex;align-items:center;gap:7px" id="m-ota-form-tit">
                                    <i class="fas fa-rocket" style="color:#0891b2"></i> Publicar / Enviar actualización OTA
                                </div>
                                <div style="display:inline-flex;background:#f1f5f9;padding:3px;border-radius:9px;gap:3px" id="m-ota-alcance-tabs">
                                    <button type="button" class="em-btn js-ota-alc" data-alc="TODOS" style="height:28px;padding:0 11px;font-size:.74rem;border-radius:7px;background:#0891b2;color:#fff;border-color:transparent">
                                        <i class="fas fa-globe"></i> Todos los usuarios
                                    </button>
                                    <button type="button" class="em-btn js-ota-alc" data-alc="USUARIOS" style="height:28px;padding:0 11px;font-size:.74rem;border-radius:7px;background:transparent;color:#475569;border-color:transparent">
                                        <i class="fas fa-user-check"></i> Solo usuarios específicos
                                    </button>
                                </div>
                            </div>

                            <!-- Franja compacta cuando se reutiliza un APK ya subido (evita que parezca una versión nueva) -->
                            <div id="m-ota-reuso-bar" style="display:none;background:#f5f3ff;border:1px solid #c4b5fd;border-radius:10px;padding:9px 12px;margin-bottom:10px;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap">
                                <div style="font-size:.78rem;color:#3b0764">
                                    <i class="fas fa-check-circle" style="color:#7c3aed"></i>
                                    <b>Usando APK ya subido:</b> <code id="m-ota-reuso-apk"></code>
                                    <span id="m-ota-reuso-ver" style="background:#7c3aed;color:#fff;font-size:.69rem;font-weight:700;padding:1px 7px;border-radius:999px;margin-left:5px"></span>
                                </div>
                                <div style="display:flex;gap:6px">
                                    <button type="button" class="em-btn" id="m-ota-toggle-meta" style="height:26px;padding:0 9px;font-size:.71rem"><i class="fas fa-sliders"></i> Editar versión/notas</button>
                                    <button type="button" class="em-btn" id="m-ota-nueva-ver" style="height:26px;padding:0 9px;font-size:.71rem"><i class="fas fa-upload"></i> Subir APK nuevo</button>
                                </div>
                            </div>

                            <!-- Bloque de metadatos + archivo (oculto por defecto en modo envío rápido de APK existente) -->
                            <div id="m-ota-meta-wrap">
                                <div style="display:grid;grid-template-columns:120px 140px 1fr;gap:10px;align-items:end">
                                    <div class="em-campo">
                                        <label>versionCode *</label>
                                        <input type="number" min="1" step="1" class="em-inp" id="m-ota-vc" value="${vcSug}" placeholder="Ej: 3">
                                    </div>
                                    <div class="em-campo">
                                        <label>versionName *</label>
                                        <input type="text" class="em-inp" id="m-ota-vn" value="" placeholder="Ej: 1.2">
                                    </div>
                                    <div class="em-campo">
                                        <label style="display:flex;align-items:center;gap:7px;cursor:pointer;height:36px;font-weight:600;color:#0f172a;text-transform:none;letter-spacing:0">
                                            <input type="checkbox" id="m-ota-obl">
                                            <span>Obligatoria <span style="font-weight:400;color:#64748b">(oculta "Ahora no")</span></span>
                                        </label>
                                    </div>
                                </div>

                                <div class="em-campo" style="margin-top:10px">
                                    <label>Notas de la versión</label>
                                    <textarea class="em-inp" id="m-ota-notas" rows="2" style="height:auto;padding:8px 10px" placeholder="Ej: Nuevo ícono y Login mejorado, fotos corregidas en Revalidación, contador de progreso y botón Saltar."></textarea>
                                </div>

                                <div style="margin-top:10px;border:2px dashed #cbd5e1;border-radius:10px;padding:10px 14px;background:#f8fafc;display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap" id="m-ota-drop">
                                    <div style="min-width:0">
                                        <div style="font-size:.79rem;font-weight:700;color:#0f172a" id="m-ota-apk-lbl">Ningún APK nuevo seleccionado</div>
                                        <div style="font-size:.72rem;color:#64748b" id="m-ota-apk-sub">Sube un <code>.apk</code> firmado nuevo o haz clic en <b>A usuarios / A todos</b> en un APK ya subido abajo.</div>
                                    </div>
                                    <div style="display:flex;gap:8px;align-items:center">
                                        <input type="file" id="m-ota-file" accept=".apk,application/vnd.android.package-archive" style="display:none">
                                        <input type="hidden" id="m-ota-existente" value="">
                                        <button type="button" class="em-btn" id="m-ota-elegir"><i class="fas fa-folder-open"></i> Seleccionar .apk</button>
                                    </div>
                                </div>
                            </div>

                            <!-- Bloque de selección de usuarios específicos -->
                            <div id="m-ota-usuarios-box" style="display:none;margin-top:10px;border:1px solid #ddd6fe;background:#faf5ff;border-radius:10px;padding:10px 12px">
                                <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:7px">
                                    <b style="font-size:.77rem;color:#5b21b6"><i class="fas fa-users"></i> Destinatarios seleccionados (<span id="m-ota-u-cnt">0</span>)</b>
                                    <div style="display:flex;gap:6px;align-items:center">
                                        <input type="text" class="em-inp" id="m-ota-u-buscar" placeholder="Buscar por nombre, usuario, DNI o área..." style="height:30px;width:250px;font-size:.76rem;background:#fff">
                                        <button type="button" class="em-btn" id="m-ota-u-clear" style="height:30px;padding:0 9px;font-size:.72rem">Limpiar</button>
                                    </div>
                                </div>
                                <div id="m-ota-u-chips" style="display:flex;flex-wrap:wrap;gap:5px;margin-bottom:7px"></div>
                                <div id="m-ota-u-lista" style="max-height:175px;overflow-y:auto;background:#fff;border:1px solid #e2e8f0;border-radius:8px"></div>
                                <div style="font-size:.71rem;color:#6b21a8;margin-top:6px">
                                    <i class="fas fa-circle-info"></i> Al seleccionar al usuario puedes enviarle el link directo por <b>WhatsApp</b> de inmediato o pulsar <b>Enviar a Usuarios Seleccionados</b> para activarle el canal dirigido.
                                </div>
                            </div>

                            <div id="m-ota-prog-wrap" style="display:none;margin-top:10px">
                                <div style="display:flex;justify-content:space-between;font-size:.74rem;font-weight:600;color:#0369a1;margin-bottom:4px">
                                    <span id="m-ota-prog-txt">Subiendo APK al servidor...</span>
                                    <span id="m-ota-prog-pct">0%</span>
                                </div>
                                <div style="height:8px;background:#e2e8f0;border-radius:999px;overflow:hidden">
                                    <div id="m-ota-prog-bar" style="height:100%;width:0%;background:linear-gradient(90deg,#0891b2,#2563eb);transition:width .15s"></div>
                                </div>
                            </div>
                        </div>

                        ${listaApksHtml}

                        <details style="font-size:.74rem;color:#475569;background:#f8fafc;border:1px solid #e2e8f0;border-radius:10px;padding:7px 12px">
                            <summary style="cursor:pointer;font-weight:700;color:#334155">Ver respuesta JSON de <code>GET /api/movil/version</code></summary>
                            <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:8px;margin-top:8px">
                                <div>
                                    <div style="font-weight:700;color:#15803d;margin-bottom:4px">Canal General (otros usuarios):</div>
                                    <pre style="margin:0;padding:8px 10px;background:#0f172a;color:#e2e8f0;border-radius:8px;overflow:auto;font-size:.7rem">${esc(JSON.stringify(st.json_publico_general || { versionCode: 0 }, null, 2))}</pre>
                                </div>
                                <div>
                                    <div style="font-weight:700;color:#6d28d9;margin-bottom:4px">Canal Dirigido (usuarios seleccionados):</div>
                                    <pre style="margin:0;padding:8px 10px;background:#0f172a;color:#e2e8f0;border-radius:8px;overflow:auto;font-size:.7rem">${esc(JSON.stringify(st.json_publico_dirigida || { versionCode: 0 }, null, 2))}</pre>
                                </div>
                            </div>
                        </details>
                        </div>

                        <div id="m-ota-pane-seg" style="display:none;flex-direction:column;gap:10px"></div>
                    </div>
                `;

                btnPub.disabled = false;

                const inpFile = bd.querySelector('#m-ota-file');
                const inpEx = bd.querySelector('#m-ota-existente');
                const lblApk = bd.querySelector('#m-ota-apk-lbl');
                const subApk = bd.querySelector('#m-ota-apk-sub');
                const drop = bd.querySelector('#m-ota-drop');
                const uBox = bd.querySelector('#m-ota-usuarios-box');
                const uBuscar = bd.querySelector('#m-ota-u-buscar');
                const uLista = bd.querySelector('#m-ota-u-lista');
                const uChips = bd.querySelector('#m-ota-u-chips');
                const uCnt = bd.querySelector('#m-ota-u-cnt');
                const reusoBar = bd.querySelector('#m-ota-reuso-bar');
                const reusoApk = bd.querySelector('#m-ota-reuso-apk');
                const reusoVer = bd.querySelector('#m-ota-reuso-ver');
                const metaWrap = bd.querySelector('#m-ota-meta-wrap');
                const apksMap = new Map(apks.map(a => [a.nombre, a]));

                const activarModoReuso = (nomApk, meta, ocultarMeta) => {
                    const m = meta || apksMap.get(nomApk) || {};
                    const vcReal = m.versionCode || (gen && gen.archivo === nomApk ? gen.versionCode : 0) || (dirg && dirg.archivo === nomApk ? dirg.versionCode : 0) || vcSug;
                    const vnReal = m.versionName || (gen && gen.archivo === nomApk ? gen.versionName : '') || (dirg && dirg.archivo === nomApk ? dirg.versionName : '');
                    const notasReal = m.notas !== undefined ? m.notas : ((gen && gen.archivo === nomApk ? gen.notas : '') || '');
                    const oblReal = m.obligatoria !== undefined ? !!m.obligatoria : (gen && gen.archivo === nomApk ? !!gen.obligatoria : false);

                    apkFile = null;
                    inpFile.value = '';
                    inpEx.value = nomApk;
                    bd.querySelector('#m-ota-vc').value = vcReal;
                    bd.querySelector('#m-ota-vn').value = vnReal || (nomApk.match(/v?(\d+\.\d+(?:\.\d+)?)/i)?.[1] || '');
                    bd.querySelector('#m-ota-notas').value = notasReal;
                    bd.querySelector('#m-ota-obl').checked = oblReal;

                    lblApk.textContent = `Usando APK existente: ${nomApk}`;
                    subApk.textContent = 'No volverá a subir el archivo; reutiliza exactamente este APK.';
                    drop.style.borderColor = '#7c3aed';
                    drop.style.background = '#faf5ff';

                    if (reusoBar) reusoBar.style.display = 'flex';
                    if (reusoApk) reusoApk.textContent = nomApk;
                    if (reusoVer) reusoVer.textContent = `v${bd.querySelector('#m-ota-vn').value || '?'} · code ${vcReal}`;
                    if (metaWrap) metaWrap.style.display = ocultarMeta ? 'none' : 'block';
                };

                const volverModoNuevo = () => {
                    apkFile = null;
                    inpFile.value = '';
                    inpEx.value = '';
                    bd.querySelector('#m-ota-vc').value = vcSug;
                    bd.querySelector('#m-ota-vn').value = '';
                    bd.querySelector('#m-ota-notas').value = '';
                    bd.querySelector('#m-ota-obl').checked = false;
                    lblApk.textContent = 'Ningún APK nuevo seleccionado';
                    subApk.textContent = 'Sube un .apk firmado nuevo o elige uno existente abajo.';
                    drop.style.borderColor = '#cbd5e1';
                    drop.style.background = '#f8fafc';
                    if (reusoBar) reusoBar.style.display = 'none';
                    if (metaWrap) metaWrap.style.display = 'block';
                };

                const btnTogMeta = bd.querySelector('#m-ota-toggle-meta');
                if (btnTogMeta) {
                    btnTogMeta.onclick = () => {
                        if (!metaWrap) return;
                        metaWrap.style.display = metaWrap.style.display === 'none' ? 'block' : 'none';
                    };
                }
                const btnNuevaVer = bd.querySelector('#m-ota-nueva-ver');
                if (btnNuevaVer) btnNuevaVer.onclick = () => volverModoNuevo();

                const pintarChipsYLista = () => {
                    const q = normTxt(uBuscar ? uBuscar.value : '');
                    const mapaU = new Map(catalogoUsuarios.map(u => [u.id_usuario, u]));
                    if (uCnt) uCnt.textContent = String(seleccionados.size);
                    if (uChips) {
                        uChips.innerHTML = seleccionados.size
                            ? Array.from(seleccionados).map(id => {
                                const u = mapaU.get(id);
                                if (!u) return '';
                                const apkActualObj = apksMap.get(inpEx.value) || gen || dirg;
                                const waChip = (apkActualObj && apkActualObj.url)
                                    ? linkWa(u.telefono, bd.querySelector('#m-ota-vn')?.value || apkActualObj.versionName || '', apkActualObj.url)
                                    : '';
                                return `<span style="display:inline-flex;align-items:center;gap:5px;background:#7c3aed;color:#fff;padding:2px 8px;border-radius:999px;font-size:.72rem;font-weight:600">
                                    ${esc(u.nombre)} <small style="opacity:.85">@${esc(u.user)}</small>
                                    ${waChip ? `<a href="${waChip}" target="_blank" rel="noopener" title="Enviar enlace directo del APK por WhatsApp" style="color:#bbf7d0;text-decoration:none;font-size:.82rem"><i class="fab fa-whatsapp"></i></a>` : ''}
                                    <button type="button" class="js-ota-rm-u" data-uid="${id}" style="background:none;border:none;color:#fff;cursor:pointer;padding:0;font-size:.82rem;line-height:1">&times;</button>
                                </span>`;
                            }).join('')
                            : `<span style="font-size:.72rem;color:#7e22ce">Marca uno o varios usuarios de la lista abajo.</span>`;
                        uChips.querySelectorAll('.js-ota-rm-u').forEach(b => {
                            b.onclick = () => {
                                seleccionados.delete(Number(b.dataset.uid));
                                pintarChipsYLista();
                            };
                        });
                    }
                    if (uLista) {
                        const filtrados = catalogoUsuarios.filter(u => {
                            if (!q) return true;
                            return normTxt(`${u.nombre} ${u.user} ${u.dni} ${u.area} ${u.rol}`).includes(q);
                        });
                        if (!filtrados.length) {
                            uLista.innerHTML = `<div style="padding:12px;text-align:center;font-size:.76rem;color:#64748b">Sin coincidencias para "${esc(uBuscar.value)}".</div>`;
                        } else {
                            uLista.innerHTML = filtrados.slice(0, 120).map(u => {
                                const chk = seleccionados.has(u.id_usuario);
                                return `
                                    <label style="display:flex;align-items:center;justify-content:space-between;gap:8px;padding:6px 10px;border-bottom:1px solid #f1f5f9;cursor:pointer;font-size:.76rem;background:${chk ? '#f5f3ff' : '#fff'}">
                                        <span style="display:flex;align-items:center;gap:8px;min-width:0">
                                            <input type="checkbox" class="js-ota-chk-u" data-uid="${u.id_usuario}" ${chk ? 'checked' : ''}>
                                            <span style="min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">
                                                <b style="color:#0f172a">${esc(u.nombre)}</b>
                                                <span style="color:#64748b;margin-left:5px">@${esc(u.user)}</span>
                                                ${u.dni ? `<span style="color:#94a3b8;margin-left:5px">${esc(u.dni)}</span>` : ''}
                                            </span>
                                        </span>
                                        <span style="font-size:.68rem;color:#64748b;background:#f1f5f9;padding:1px 7px;border-radius:999px;flex-shrink:0">${esc(u.area || u.rol || 'App')}</span>
                                    </label>
                                `;
                            }).join('');
                            uLista.querySelectorAll('.js-ota-chk-u').forEach(cb => {
                                cb.onchange = () => {
                                    const id = Number(cb.dataset.uid);
                                    if (cb.checked) seleccionados.add(id);
                                    else seleccionados.delete(id);
                                    pintarChipsYLista();
                                };
                            });
                        }
                    }
                };

                const setAlcance = (nuevo) => {
                    alcanceActual = nuevo === 'USUARIOS' ? 'USUARIOS' : 'TODOS';
                    bd.querySelectorAll('.js-ota-alc').forEach(b => {
                        const act = b.dataset.alc === alcanceActual;
                        b.style.background = act ? (alcanceActual === 'USUARIOS' ? '#7c3aed' : '#0891b2') : 'transparent';
                        b.style.color = act ? '#fff' : '#475569';
                    });
                    if (uBox) uBox.style.display = alcanceActual === 'USUARIOS' ? 'block' : 'none';
                    btnPub.innerHTML = alcanceActual === 'USUARIOS'
                        ? '<i class="fas fa-paper-plane"></i> Enviar a Usuarios Seleccionados'
                        : '<i class="fas fa-cloud-arrow-up"></i> Publicar para Todos';
                    if (alcanceActual === 'USUARIOS') pintarChipsYLista();
                };

                bd.querySelectorAll('.js-ota-alc').forEach(b => {
                    b.onclick = () => setAlcance(b.dataset.alc);
                });
                if (uBuscar) uBuscar.oninput = () => pintarChipsYLista();
                const btnClr = bd.querySelector('#m-ota-u-clear');
                if (btnClr) btnClr.onclick = () => { seleccionados.clear(); pintarChipsYLista(); };

                bd.querySelector('#m-ota-elegir').onclick = () => inpFile.click();
                inpFile.onchange = () => {
                    const f = inpFile.files && inpFile.files[0];
                    if (!f) return;
                    if (!f.name.toLowerCase().endsWith('.apk')) {
                        toast('Solo se permiten archivos con extensión .apk', 'mal');
                        inpFile.value = '';
                        return;
                    }
                    apkFile = f;
                    inpEx.value = '';
                    lblApk.textContent = `${f.name} (${fmtMB(f.size)})`;
                    subApk.textContent = 'APK nuevo listo para subir al servidor.';
                    drop.style.borderColor = '#0891b2';
                    drop.style.background = '#f0f9ff';
                    const vnEl = bd.querySelector('#m-ota-vn');
                    if (vnEl && !vnEl.value.trim()) {
                        const m = f.name.match(/v?(\d+\.\d+(?:\.\d+)?)/i);
                        if (m) vnEl.value = m[1];
                    }
                };

                bd.querySelectorAll('.js-ota-copy').forEach(b => {
                    b.onclick = async () => {
                        const u = b.dataset.url;
                        try {
                            await navigator.clipboard.writeText(u);
                            toast('Enlace del APK copiado al portapapeles.', 'ok');
                        } catch (_) {
                            window.prompt('Copia el enlace del APK:', u);
                        }
                    };
                });

                const cargarEnFormulario = (canalObj, modoAlcance, ocultarMeta) => {
                    activarModoReuso(canalObj.archivo || '', canalObj, !!ocultarMeta);
                    seleccionados = new Set((canalObj.destinatarios || []).map(d => Number(d.id_usuario)).filter(Boolean));
                    setAlcance(modoAlcance);
                };

                const btnReenviarGen = bd.querySelector('#m-ota-reenviar-gen');
                if (btnReenviarGen && gen) {
                    btnReenviarGen.onclick = () => {
                        activarModoReuso(gen.archivo, gen, true);
                        seleccionados = new Set((dirg && dirg.archivo === gen.archivo ? (dirg.destinatarios || []) : []).map(d => Number(d.id_usuario)).filter(Boolean));
                        setAlcance('USUARIOS');
                        if (uBuscar) uBuscar.focus();
                    };
                }
                const btnEditGen = bd.querySelector('#m-ota-edit-gen');
                if (btnEditGen && gen) btnEditGen.onclick = () => cargarEnFormulario(gen, 'TODOS', false);
                const btnEditDir = bd.querySelector('#m-ota-edit-dir');
                if (btnEditDir && dirg) btnEditDir.onclick = () => cargarEnFormulario(dirg, 'USUARIOS', true);

                const btnProm = bd.querySelector('#m-ota-promover');
                if (btnProm && dirg) {
                    btnProm.onclick = async () => {
                        if (!confirm(`¿Liberar la versión v${dirg.versionName} (code ${dirg.versionCode}) para TODOS los usuarios de la app?`)) return;
                        try {
                            const r = await api('/api/movil/ota/promover', { method: 'POST' });
                            toast(`¡v${dirg.versionName} liberada para todos los usuarios!`, 'ok');
                            pintar(r);
                        } catch (e) { toast(e.message, 'mal'); }
                    };
                }

                const btnCancDir = bd.querySelector('#m-ota-cancel-dir');
                if (btnCancDir && dirg) {
                    btnCancDir.onclick = async () => {
                        if (!confirm('¿Desactivar el envío dirigido a usuarios específicos? (La versión general no se afecta.)')) return;
                        try {
                            const r = await api('/api/movil/ota/dirigida', { method: 'DELETE' });
                            toast('Envío dirigido desactivado.', 'ok');
                            pintar(r);
                        } catch (e) { toast(e.message, 'mal'); }
                    };
                }

                const usarApkExistente = (nom, modoAlc) => {
                    const meta = apksMap.get(nom) || {};
                    activarModoReuso(nom, meta, modoAlc === 'USUARIOS');
                    setAlcance(modoAlc);
                    if (modoAlc === 'USUARIOS' && uBuscar) uBuscar.focus();
                };

                bd.querySelectorAll('.js-ota-usar-u').forEach(b => {
                    b.onclick = () => usarApkExistente(b.dataset.apk, 'USUARIOS');
                });
                bd.querySelectorAll('.js-ota-usar-all').forEach(b => {
                    b.onclick = () => usarApkExistente(b.dataset.apk, 'TODOS');
                });

                bd.querySelectorAll('.js-ota-del').forEach(b => {
                    b.onclick = async () => {
                        const nom = b.dataset.apk;
                        if (!confirm(`¿Eliminar el archivo antiguo "${nom}" del servidor?`)) return;
                        try {
                            const r = await api(`/api/movil/ota/apk/${encodeURIComponent(nom)}`, { method: 'DELETE' });
                            toast(`Archivo ${nom} eliminado.`, 'ok');
                            pintar(r);
                        } catch (e) { toast(e.message, 'mal'); }
                    };
                });

                setAlcance('TODOS');

                // ---------- PESTAÑA SEGUIMIENTO DE USUARIOS ----------
                const panePub = bd.querySelector('#m-ota-pane-pub');
                const paneSeg = bd.querySelector('#m-ota-pane-seg');
                const segBadge = bd.querySelector('#m-ota-seg-badge');

                const renderSeguimiento = () => {
                    if (!paneSeg) return;
                    if (!segCache) {
                        paneSeg.innerHTML = `<div class="em-vacio" style="padding:26px"><i class="fas fa-circle-notch fa-spin" style="color:#0891b2"></i><b>Cargando seguimiento de instalaciones...</b></div>`;
                        return;
                    }
                    const k = segCache.kpis || { total: 0, actualizados: 0, descargados: 0, pendientes: 0, sin_conexion: 0 };
                    if (segBadge) {
                        segBadge.style.display = 'inline-block';
                        segBadge.textContent = `${k.actualizados}/${k.total}`;
                    }
                    const lista = (segCache.usuarios || []).filter(u => {
                        if (segFiltroEst !== 'TODOS' && u.estado !== segFiltroEst) return false;
                        if (segFiltroArea && u.area !== segFiltroArea) return false;
                        if (segFiltroQ && !normTxt(`${u.nombre} ${u.user} ${u.dni} ${u.area}`).includes(normTxt(segFiltroQ))) return false;
                        return true;
                    });

                    const badgeEst = (est) => {
                        if (est === 'ACTUALIZADO') return '<span style="background:#dcfce7;color:#15803d;font-weight:700;font-size:.7rem;padding:2px 8px;border-radius:999px;white-space:nowrap"><i class="fas fa-circle-check"></i> Actualizado</span>';
                        if (est === 'DESCARGADO') return '<span style="background:#e0f2fe;color:#0369a1;font-weight:700;font-size:.7rem;padding:2px 8px;border-radius:999px;white-space:nowrap"><i class="fas fa-download"></i> Descargó</span>';
                        if (est === 'PENDIENTE') return '<span style="background:#fef3c7;color:#b45309;font-weight:700;font-size:.7rem;padding:2px 8px;border-radius:999px;white-space:nowrap"><i class="fas fa-clock"></i> Pendiente</span>';
                        return '<span style="background:#f1f5f9;color:#64748b;font-weight:700;font-size:.7rem;padding:2px 8px;border-radius:999px;white-space:nowrap"><i class="far fa-circle"></i> Sin abrir</span>';
                    };

                    const kpiBtn = (key, num, lbl, color, bgAct) => `
                        <button type="button" class="js-seg-kpi" data-est="${key}" style="flex:1;min-width:110px;border:1.5px solid ${segFiltroEst === key ? color : '#e2e8f0'};background:${segFiltroEst === key ? bgAct : '#fff'};border-radius:10px;padding:8px 10px;cursor:pointer;text-align:center;transition:.15s">
                            <div style="font-size:1.18rem;font-weight:800;color:${color};line-height:1.1">${num}</div>
                            <div style="font-size:.69rem;font-weight:700;color:#475569;margin-top:2px">${lbl}</div>
                        </button>
                    `;

                    paneSeg.innerHTML = `
                        <div style="display:flex;gap:8px;flex-wrap:wrap">
                            ${kpiBtn('TODOS', k.total, 'TOTAL USUARIOS', '#0f172a', '#f8fafc')}
                            ${kpiBtn('ACTUALIZADO', k.actualizados, 'ACTUALIZADOS', '#16a34a', '#f0fdf4')}
                            ${kpiBtn('DESCARGADO', k.descargados, 'DESCARGÓ (FALTA ABRIR)', '#0284c7', '#f0f9ff')}
                            ${kpiBtn('PENDIENTE', k.pendientes, 'PENDIENTES', '#d97706', '#fffbeb')}
                            ${kpiBtn('SIN_CONEXION', k.sin_conexion, 'SIN ABRIR APP', '#64748b', '#f1f5f9')}
                        </div>

                        <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;justify-content:space-between">
                            <div style="display:flex;gap:8px;flex:1;min-width:240px;flex-wrap:wrap">
                                <input type="text" class="em-inp" id="m-seg-q" value="${esc(segFiltroQ)}" placeholder="Buscar por nombre, usuario o DNI..." style="height:33px;flex:1;min-width:190px;font-size:.77rem">
                                <select class="em-inp" id="m-seg-area" data-td-select="off" style="height:33px;width:180px;font-size:.77rem">
                                    <option value="">Todas las áreas</option>
                                    ${(segCache.areas || []).map(ar => `<option value="${esc(ar)}" ${segFiltroArea === ar ? 'selected' : ''}>${esc(ar)}</option>`).join('')}
                                </select>
                            </div>
                            <div style="display:flex;gap:6px">
                                <button type="button" class="em-btn" id="m-seg-ref" style="height:33px;font-size:.75rem"><i class="fas fa-rotate"></i> Actualizar</button>
                                <a href="/api/movil/ota/seguimiento/excel" class="em-btn" style="height:33px;font-size:.75rem"><i class="fas fa-file-excel" style="color:#059669"></i> Excel</a>
                            </div>
                        </div>

                        <div style="border:1px solid #e2e8f0;border-radius:10px;overflow:auto;max-height:360px">
                            <table style="width:100%;border-collapse:collapse;font-size:.76rem">
                                <thead>
                                    <tr style="background:#f8fafc;color:#475569;text-align:left;position:sticky;top:0;z-index:2">
                                        <th style="padding:8px 10px;border-bottom:1px solid #e2e8f0">Colaborador / Usuario</th>
                                        <th style="padding:8px 10px;border-bottom:1px solid #e2e8f0">Versión Instalada</th>
                                        <th style="padding:8px 10px;border-bottom:1px solid #e2e8f0">Estado</th>
                                        <th style="padding:8px 10px;border-bottom:1px solid #e2e8f0">Última Descarga</th>
                                        <th style="padding:8px 10px;border-bottom:1px solid #e2e8f0">Última Conexión</th>
                                        <th style="padding:8px 10px;border-bottom:1px solid #e2e8f0;text-align:center">Aviso</th>
                                    </tr>
                                </thead>
                                <tbody>
                                    ${lista.length ? lista.map(u => {
                                        const vInst = u.version_instalada_code
                                            ? `<b>v${esc(u.version_instalada_name || '?')}</b> <span style="color:#64748b">(code ${u.version_instalada_code})</span>`
                                            : `<span style="color:#94a3b8">Sin reporte</span>`;
                                        const wa = u.objetivo_url ? linkWa(u.telefono, u.objetivo_name, u.objetivo_url) : '';
                                        return `
                                            <tr style="border-bottom:1px solid #f1f5f9">
                                                <td style="padding:7px 10px">
                                                    <b style="color:#0f172a">${esc(u.nombre)}</b>
                                                    ${u.canal === 'DIRIGIDA' ? '<span style="background:#ede9fe;color:#6d28d9;font-size:.64rem;font-weight:700;padding:1px 5px;border-radius:999px;margin-left:4px">DIRIGIDA</span>' : ''}
                                                    <div style="font-size:.7rem;color:#64748b">@${esc(u.user)}${u.area ? ` · ${esc(u.area)}` : ''}${u.modelo_equipo ? ` · ${esc(u.modelo_equipo)}` : ''}</div>
                                                </td>
                                                <td style="padding:7px 10px;white-space:nowrap">${vInst}</td>
                                                <td style="padding:7px 10px">${badgeEst(u.estado)}</td>
                                                <td style="padding:7px 10px;white-space:nowrap">
                                                    ${u.ultima_descarga_en ? `<b>${esc(u.ultima_descarga_en)}</b><div style="font-size:.68rem;color:#64748b">${esc(u.ultima_descarga_apk)}</div>` : '<span style="color:#94a3b8">—</span>'}
                                                </td>
                                                <td style="padding:7px 10px;white-space:nowrap;color:#475569">${esc(u.ultima_consulta_en || '—')}</td>
                                                <td style="padding:7px 10px;text-align:center">
                                                    ${wa ? `<a href="${wa}" target="_blank" rel="noopener" title="Enviar enlace de actualización por WhatsApp" style="display:inline-flex;align-items:center;justify-content:center;width:28px;height:28px;border-radius:7px;background:#dcfce7;color:#15803d;text-decoration:none;font-size:.9rem"><i class="fab fa-whatsapp"></i></a>` : '<span style="color:#cbd5e1">—</span>'}
                                                </td>
                                            </tr>
                                        `;
                                    }).join('') : `<tr><td colspan="6" style="padding:20px;text-align:center;color:#64748b">No hay usuarios que coincidan con el filtro.</td></tr>`}
                                </tbody>
                            </table>
                        </div>

                        <div style="font-size:.71rem;color:#475569;background:#f8fafc;border:1px solid #e2e8f0;border-radius:9px;padding:7px 11px">
                            <i class="fas fa-circle-info" style="color:#0891b2"></i>
                            <b>Descargó</b> se registra automáticamente apenas el celular baja el APK.
                            <b>Actualizado</b> se confirma en cuanto el usuario instala y abre la app enviando <code>&amp;v=versionCode&amp;vname=versionName</code> a <code>/api/movil/version</code>.
                        </div>
                    `;

                    paneSeg.querySelectorAll('.js-seg-kpi').forEach(b => {
                        b.onclick = () => { segFiltroEst = b.dataset.est; renderSeguimiento(); };
                    });
                    const inpQ = paneSeg.querySelector('#m-seg-q');
                    if (inpQ) {
                        inpQ.oninput = () => {
                            segFiltroQ = inpQ.value;
                            renderSeguimiento();
                            const nInp = paneSeg.querySelector('#m-seg-q');
                            if (nInp) { nInp.focus(); nInp.setSelectionRange(nInp.value.length, nInp.value.length); }
                        };
                    }
                    const selA = paneSeg.querySelector('#m-seg-area');
                    if (selA) selA.onchange = () => { segFiltroArea = selA.value; renderSeguimiento(); };
                    const btnR = paneSeg.querySelector('#m-seg-ref');
                    if (btnR) btnR.onclick = () => cargarSeguimiento(true);
                };

                const cargarSeguimiento = async (forzar) => {
                    if (segCache && !forzar) { renderSeguimiento(); return; }
                    segCache = null;
                    renderSeguimiento();
                    try {
                        segCache = await api('/api/movil/ota/seguimiento');
                        renderSeguimiento();
                    } catch (e) {
                        if (paneSeg) paneSeg.innerHTML = `<div class="em-alert-banner"><i class="fas fa-circle-exclamation"></i><div><b>Error:</b> ${esc(e.message)}</div></div>`;
                    }
                };

                const cambiarTabOta = (t) => {
                    tabOta = t === 'seguimiento' ? 'seguimiento' : 'publicar';
                    bd.querySelectorAll('.js-ota-tab').forEach(b => {
                        const act = b.dataset.otab === tabOta;
                        b.style.background = act ? '#0891b2' : 'transparent';
                        b.style.color = act ? '#fff' : '#475569';
                    });
                    if (panePub) panePub.style.display = tabOta === 'publicar' ? 'flex' : 'none';
                    if (paneSeg) paneSeg.style.display = tabOta === 'seguimiento' ? 'flex' : 'none';
                    if (btnPub) btnPub.style.display = tabOta === 'publicar' ? 'inline-flex' : 'none';
                    if (tabOta === 'seguimiento') cargarSeguimiento(true);
                };

                bd.querySelectorAll('.js-ota-tab').forEach(b => {
                    b.onclick = () => cambiarTabOta(b.dataset.otab);
                });
                cambiarTabOta(tabOta);
            };

            btnPub.onclick = () => {
                const vc = Number(bd.querySelector('#m-ota-vc')?.value || 0);
                const vn = (bd.querySelector('#m-ota-vn')?.value || '').trim();
                const notas = (bd.querySelector('#m-ota-notas')?.value || '').trim();
                const obl = !!bd.querySelector('#m-ota-obl')?.checked;
                const ex = (bd.querySelector('#m-ota-existente')?.value || '').trim();

                if (!vc || vc < 1) { toast('Ingresa un versionCode válido (ej. 3).', 'mal'); return; }
                if (!vn) { toast('Ingresa un versionName válido (ej. 1.2).', 'mal'); return; }
                if (!apkFile && !ex) { toast('Selecciona un archivo .apk nuevo o elige uno existente del servidor.', 'mal'); return; }
                if (alcanceActual === 'USUARIOS' && seleccionados.size === 0) {
                    toast('Selecciona al menos 1 usuario destinatario.', 'mal');
                    return;
                }

                const fd = new FormData();
                fd.append('versionCode', String(vc));
                fd.append('versionName', vn);
                fd.append('notas', notas);
                fd.append('obligatoria', obl ? '1' : '0');
                fd.append('alcance', alcanceActual);
                if (alcanceActual === 'USUARIOS') {
                    fd.append('destinatarios', JSON.stringify(Array.from(seleccionados)));
                }
                if (apkFile) fd.append('archivo_apk', apkFile);
                else fd.append('archivo_existente', ex);

                const progWrap = bd.querySelector('#m-ota-prog-wrap');
                const progBar = bd.querySelector('#m-ota-prog-bar');
                const progPct = bd.querySelector('#m-ota-prog-pct');
                const progTxt = bd.querySelector('#m-ota-prog-txt');
                if (progWrap) progWrap.style.display = 'block';
                btnPub.disabled = true;

                const xhr = new XMLHttpRequest();
                xhr.open('POST', '/api/movil/ota/publicar', true);
                xhr.withCredentials = true;
                xhr.upload.onprogress = (ev) => {
                    if (!ev.lengthComputable) return;
                    const pct = Math.min(100, Math.round((ev.loaded / ev.total) * 100));
                    if (progBar) progBar.style.width = pct + '%';
                    if (progPct) progPct.textContent = pct + '%';
                    if (progTxt) progTxt.textContent = `Subiendo APK (${fmtMB(ev.loaded)} / ${fmtMB(ev.total)})...`;
                };
                xhr.onload = () => {
                    btnPub.disabled = false;
                    let data = {};
                    try { data = JSON.parse(xhr.responseText || '{}'); } catch (_) {}
                    if (xhr.status >= 200 && xhr.status < 300 && data.success) {
                        const msg = alcanceActual === 'USUARIOS'
                            ? `¡Versión v${vn} (code ${vc}) activada solo para ${seleccionados.size} usuario(s)!`
                            : `¡Versión v${vn} (code ${vc}) publicada para TODOS los usuarios!`;
                        toast(msg, 'ok');
                        pintar(data);
                    } else if (xhr.status === 413) {
                        if (progWrap) progWrap.style.display = 'none';
                        toast('El APK supera el límite de subida de Nginx (client_max_body_size). Aumenta el límite en Nginx a 120M.', 'mal');
                    } else {
                        if (progWrap) progWrap.style.display = 'none';
                        toast(data.error || `Error al publicar (HTTP ${xhr.status})`, 'mal');
                    }
                };
                xhr.onerror = () => {
                    btnPub.disabled = false;
                    if (progWrap) progWrap.style.display = 'none';
                    toast('Error de red al subir el APK.', 'mal');
                };
                xhr.send(fd);
            };

            try {
                const st = await api('/api/movil/ota/estado?con_usuarios=1');
                pintar(st);
            } catch (e) {
                bd.innerHTML = `<div class="em-alert-banner"><i class="fas fa-circle-exclamation"></i><div><b>Error:</b> ${esc(e.message)}</div></div>`;
            }
        },

        async modalNuevaIncidencia(preEquipoId, preCtx) {
            const ctx = preCtx || {};
            const eqResp = await api('/api/equipos_moviles/equipos');
            const eqs = eqResp.equipos || [];
            const tipoPre = ctx.tipo || 'DANO_CAMPO';
            const subPre = ctx.subtipo_dano || (tipoPre === 'ROBO' ? 'ROBO_VIA_PUBLICA' : (tipoPre === 'PERDIDA' ? 'EXTRAVIO' : 'PANTALLA_ROTA'));
            const fecPre = ctx.fecha_incidente || hoyIso();
            const denPre = (tipoPre === 'ROBO' || tipoPre === 'PERDIDA') ? 'EN_TRAMITE' : 'NO_APLICA';
            const html = `
                ${ctx.titular_nombre ? `
                    <div class="em-alert-banner amber" style="margin-bottom:4px">
                        <i class="fas fa-link"></i>
                        <div><b>Vinculado al historial de ${esc(ctx.titular_nombre)}</b> · Este expediente quedará enlazado automáticamente a la tarjeta del historial y actualizará el estado en Inventario.</div>
                    </div>
                ` : ''}
                <div class="em-sec-tit"><i class="fas fa-mobile-screen"></i> 1. Equipo y Tipo de Incidencia</div>
                <div class="em-grid-3">
                    <div class="em-campo em-span-2"><label>Equipo Afectado *</label>
                        <select class="em-sel" id="m-inc-eq">
                            <option value="">-- Seleccionar equipo --</option>
                            ${eqs.map(e => `<option value="${e.id}" ${Number(preEquipoId) === e.id ? 'selected' : ''}>${esc(e.codigo_interno)} · ${esc(e.marca_modelo)} (${esc(e.imei1 || e.numero_serie || '')}) ${e.titular ? '— ' + esc(e.titular) : ''}</option>`).join('')}
                        </select>
                    </div>
                    <div class="em-campo"><label>Tipo de Incidencia *</label>
                        <select class="em-sel" id="m-inc-tipo">
                            ${Object.entries(TIPOS_INC).map(([k, v]) => `<option value="${k}" ${tipoPre === k ? 'selected' : ''}>${v.txt}</option>`).join('')}
                        </select>
                    </div>
                    <div class="em-campo"><label>Daño / Motivo específico</label>
                        <select class="em-sel" id="m-inc-sub">
                            ${SUBTIPOS_DANO.map(([k, v]) => `<option value="${k}" ${subPre === k ? 'selected' : ''}>${v}</option>`).join('')}
                        </select>
                    </div>
                    <div class="em-campo"><label>Fecha del Incidente *</label><input type="date" class="em-inp" id="m-inc-fec" value="${esc(fecPre)}"></div>
                    <div class="em-campo"><label>Hora aproximada</label><input class="em-inp" id="m-inc-hor" placeholder="Ej: 10:30 am"></div>
                </div>
                <div id="m-inc-rec-box"></div>

                <div class="em-sec-tit"><i class="fas fa-location-dot"></i> 2. Declaración del Hecho (Campo)</div>
                <div class="em-grid-3">
                    <div class="em-campo"><label>Supervisor Inmediato</label><input class="em-inp" id="m-inc-sup" placeholder="Nombre del supervisor"></div>
                    <div class="em-campo"><label>Lugar / Dirección</label><input class="em-inp" id="m-inc-lug" placeholder="Calle / Urb. donde ocurrió"></div>
                    <div class="em-campo"><label>Distrito</label><input class="em-inp" id="m-inc-dis" placeholder="Ej: Trujillo, La Esperanza"></div>
                    <div class="em-campo"><label>Ruta Asignada</label><input class="em-inp" id="m-inc-rut"></div>
                    <div class="em-campo"><label>Zona Asignada</label><input class="em-inp" id="m-inc-zon"></div>
                    <div class="em-campo"><label>¿Equipo Operativo?</label>
                        <select class="em-sel" id="m-inc-op"><option value="NO">No</option><option value="SI">Sí</option></select>
                    </div>
                    <div class="em-campo em-span-3"><label>Descripción detallada de los hechos *</label><textarea class="em-ta" id="m-inc-desc" placeholder="Indique cómo, cuándo y dónde ocurrió el accidente, robo o pérdida...">${esc(ctx.descripcion || '')}</textarea></div>
                    <div class="em-campo em-span-3"><label>Acciones realizadas después del incidente</label><textarea class="em-ta" id="m-inc-acc" placeholder="Comunicación al supervisor, búsqueda, denuncia policial..."></textarea></div>
                </div>

                <div class="em-sec-tit"><i class="fas fa-shield-halved"></i> 3. Denuncia, Bloqueos TI, Soporte y Descuento Inicial</div>
                <div class="em-grid-3">
                    <div class="em-campo"><label>Denuncia Policial</label>
                        <select class="em-sel" id="m-inc-den">
                            <option value="NO_APLICA" ${denPre === 'NO_APLICA' ? 'selected' : ''}>No aplica</option>
                            <option value="EN_TRAMITE" ${denPre === 'EN_TRAMITE' ? 'selected' : ''}>En trámite</option>
                            <option value="SI" ${denPre === 'SI' ? 'selected' : ''}>Sí presentada</option>
                            <option value="NO" ${denPre === 'NO' ? 'selected' : ''}>No presentada</option>
                        </select>
                    </div>
                    <div class="em-campo em-span-2"><label>N° Denuncia / Comisaría</label><input class="em-inp" id="m-inc-nden" placeholder="Ej: Comisaría Ayacucho - N° 12345"></div>
                    <div class="em-campo"><label>Bloqueo de Línea</label><select class="em-sel" id="m-inc-bl"><option value="N/A">N/A</option><option value="SI">Sí bloqueada</option><option value="NO">No</option></select></div>
                    <div class="em-campo"><label>Bloqueo IMEI</label><select class="em-sel" id="m-inc-bi"><option value="N/A">N/A</option><option value="SI">Sí bloqueado</option><option value="NO">No</option></select></div>
                    <div class="em-campo"><label>Costo Estimado / Rep. (S/)</label><input type="number" step="0.01" class="em-inp" id="m-inc-costo" placeholder="0.00"></div>
                    <div class="em-campo"><label>¿Propone Descuento?</label><select class="em-sel" id="m-inc-apdesc"><option value="0">Por evaluar</option><option value="1">Sí (enviar a bandeja RRHH)</option></select></div>
                    <div class="em-campo"><label>Monto Descuento Sugerido (S/)</label><input type="number" step="0.01" class="em-inp" id="m-inc-mdesc" placeholder="0.00"></div>
                    <div class="em-campo"><label>Cuotas</label><input type="number" min="1" class="em-inp" id="m-inc-cuo" value="1"></div>
                </div>
                <div style="display:flex;flex-direction:column;gap:6px">
                    <label style="font-size:.82rem;font-weight:600;color:#0891b2"><input type="checkbox" id="m-inc-env-sop" ${tipoPre === 'REPARACION' || ctx.enviar_a_soporte ? 'checked' : ''}> Marcar equipo en estado "En Soporte Técnico" inmediatamente</label>
                    <label id="m-inc-mr-wrap" style="display:none;font-size:.82rem;font-weight:600;color:#dc2626;background:#fef2f2;padding:8px 10px;border-radius:8px;border:1px solid #fecaca">
                        <input type="checkbox" id="m-inc-mr" checked> <i class="fas fa-satellite-dish"></i> Activar <b>Modo Robo</b> en Monitoreo (GPS cada 20s) y capturar última ubicación en el Informe TI y PDF
                    </label>
                </div>
            `;
            const { bg, cerrar } = abrirModal(
                'Reportar Incidencia de Equipo Móvil', 'fa-triangle-exclamation', html,
                `<button type="button" class="em-btn em-m-close">Cancelar</button><button type="button" class="em-btn em-btn-warn" id="m-inc-save"><i class="fas fa-save"></i> Registrar Incidencia</button>`,
                true
            );
            const selEqInc = bg.querySelector('#m-inc-eq');
            const recBox = bg.querySelector('#m-inc-rec-box');
            const pintarRecursosEq = () => {
                const eqSel = eqs.find(x => x.id === Number(selEqInc.value));
                const cors = (eqSel && eqSel.correos_activos) || [];
                if (!eqSel || (!eqSel.linea_id && !cors.length)) {
                    recBox.innerHTML = '';
                    return;
                }
                recBox.innerHTML = `
                    <div class="em-alert-banner amber" style="margin:0;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:8px">
                        <div style="display:flex;align-items:center;gap:8px;flex:1;min-width:220px">
                            <i class="fas fa-sim-card"></i>
                            <div>
                                <b>Recursos activos en este equipo:</b>
                                ${eqSel.linea_numero ? `<span style="margin-left:6px">📱 Línea <b>${esc(eqSel.linea_numero)}</b></span>` : ''}
                                ${cors.length ? `<span style="margin-left:8px">✉️ Correo(s): <b>${cors.map(c => esc(c.correo)).join(', ')}</b></span>` : ''}
                                <div class="em-sub" style="margin:0">Si este celular entra a reparación o fue robado, puedes mover su línea o correo a otro celular ahora mismo.</div>
                            </div>
                        </div>
                        <div class="em-acc-row">
                            ${eqSel.linea_id ? `<button type="button" class="em-btn em-btn-sm em-btn-prim" id="m-inc-mov-lin"><i class="fas fa-right-left"></i> Mover Línea</button>` : ''}
                            ${cors.map((c, idx) => `<button type="button" class="em-btn em-btn-sm em-inc-mov-cor" data-idx="${idx}"><i class="fas fa-envelope"></i> Mover ${esc(c.correo.split('@')[0])}</button>`).join('')}
                        </div>
                    </div>
                `;
                const bMl = recBox.querySelector('#m-inc-mov-lin');
                if (bMl) bMl.onclick = () => this.modalMoverLinea({
                    id: eqSel.linea_id, numero: eqSel.linea_numero, operador: '', estado: 'ASIGNADA',
                    equipo_id: eqSel.id, equipo_codigo: eqSel.codigo_interno, equipo: eqSel.marca_modelo, titular: eqSel.titular,
                });
                recBox.querySelectorAll('.em-inc-mov-cor').forEach(bc => {
                    bc.onclick = () => {
                        const c = cors[Number(bc.dataset.idx)];
                        if (c) this.modalMoverCorreo({
                            id: c.id, correo: c.correo, estado: c.estado,
                            equipo_id: eqSel.id, equipo_codigo: eqSel.codigo_interno, equipo: eqSel.marca_modelo, titular: eqSel.titular,
                        });
                    };
                });
            };
            selEqInc.onchange = pintarRecursosEq;
            pintarRecursosEq();

            const selTipo = bg.querySelector('#m-inc-tipo');
            const mrWrap = bg.querySelector('#m-inc-mr-wrap');
            const toggleMr = () => {
                const esRoboPerd = selTipo.value === 'ROBO' || selTipo.value === 'PERDIDA';
                mrWrap.style.display = esRoboPerd ? 'block' : 'none';
            };
            selTipo.onchange = toggleMr;
            toggleMr();
            bg.querySelector('#m-inc-save').onclick = async () => {
                const eid = bg.querySelector('#m-inc-eq').value;
                if (!eid) return toast('Seleccione el equipo afectado', 'mal');
                try {
                    const r = await api('/api/equipos_moviles/incidencias', {
                        method: 'POST', headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({
                            equipo_id: Number(eid),
                            asignacion_id: ctx.asignacion_id || null,
                            empleado_id: ctx.empleado_id || null,
                            titular_nombre: ctx.titular_nombre || null,
                            titular_dni: ctx.titular_dni || null,
                            titular_area: ctx.titular_area || null,
                            tipo: bg.querySelector('#m-inc-tipo').value,
                            subtipo_dano: bg.querySelector('#m-inc-sub').value,
                            fecha_incidente: bg.querySelector('#m-inc-fec').value,
                            hora_incidente: bg.querySelector('#m-inc-hor').value,
                            supervisor_nombre: bg.querySelector('#m-inc-sup').value,
                            lugar_hechos: bg.querySelector('#m-inc-lug').value,
                            distrito: bg.querySelector('#m-inc-dis').value,
                            ruta_asignada: bg.querySelector('#m-inc-rut').value,
                            zona_asignada: bg.querySelector('#m-inc-zon').value,
                            equipo_operativo: bg.querySelector('#m-inc-op').value,
                            descripcion_hechos: bg.querySelector('#m-inc-desc').value,
                            acciones_colaborador: bg.querySelector('#m-inc-acc').value,
                            denuncia_policial: bg.querySelector('#m-inc-den').value,
                            nro_denuncia_comisaria: bg.querySelector('#m-inc-nden').value,
                            bloqueo_linea: bg.querySelector('#m-inc-bl').value,
                            bloqueo_imei: bg.querySelector('#m-inc-bi').value,
                            soporte_costo: bg.querySelector('#m-inc-costo').value,
                            aplica_descuento: bg.querySelector('#m-inc-apdesc').value === '1',
                            monto_descuento: bg.querySelector('#m-inc-mdesc').value,
                            cuotas_descuento: bg.querySelector('#m-inc-cuo').value,
                            enviar_a_soporte: bg.querySelector('#m-inc-env-sop').checked,
                            activar_modo_robo: bg.querySelector('#m-inc-mr').checked,
                        }),
                    });
                    toast(`Incidencia ${r.codigo_incidencia} registrada` + (r.modo_robo_activado ? ' y Modo Robo activado en Monitoreo (GPS 20s).' : ' correctamente'), 'ok');
                    cerrar();
                    if (typeof ctx.onGuardado === 'function') {
                        await ctx.onGuardado(r);
                    } else {
                        this.cambiarTab('incidencias');
                    }
                } catch (e) { toast(e.message, 'mal'); }
            };
        },

        modalGestionarIncidencia(inc) {
            if (!inc) return;
            const tipo = String(inc.tipo || 'DANO_CAMPO').toUpperCase();
            const paso3NoAplica = (tipo === 'DANO_CAMPO' || tipo === 'REPARACION');
            let pasoAvance = Math.max(1, Math.min(7, Number(inc.paso_actual || 1)));
            let pasoVista = pasoAvance;
            let verTodo = false;
            const pdfBase = `/api/equipos_moviles/pdf/incidencia/${inc.id}`;
            const docsList = Array.isArray(inc.documentos) ? inc.documentos : [];

            const html = `
                <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;padding-bottom:6px">
                    <div>
                        <b>${esc(inc.colaborador)}</b> (${esc(inc.dni || '—')}) · <b>${esc(inc.equipo_marca_modelo)}</b>
                        <span class="em-mono">${esc(inc.equipo_imei || inc.equipo_serie)}</span>
                    </div>
                    <div style="display:flex;gap:6px;align-items:center;flex-wrap:wrap">
                        ${badge(TIPOS_INC, inc.tipo)} ${badge(ESTADOS_DESC, inc.estado_descuento)}
                    </div>
                </div>

                <div class="em-step-topbar">
                    <div class="em-step-topbar-left">
                        <span style="font-size:.76rem;font-weight:800;color:#0e7490;text-transform:uppercase;letter-spacing:.03em">
                            <i class="fas fa-diagram-project"></i> Flujo Oficial de 7 Pasos
                        </span>
                        <span class="em-step-prog-pill" id="m-gi-prog-pill">
                            <i class="fas fa-flag-checkered"></i> Avance: Paso ${pasoAvance} de 7
                        </span>
                        <label style="font-size:.73rem;color:#475569;display:inline-flex;align-items:center;gap:5px;margin:0">
                            Marcar avance:
                            <select class="em-sel" id="m-gi-paso-sel" style="height:26px;padding:2px 8px;font-size:.73rem;width:auto">
                                ${PASOS_ANEXO.map(p => `<option value="${p.n}" ${p.n === pasoAvance ? 'selected' : ''}>Paso ${p.n}: ${esc(p.tit)}</option>`).join('')}
                            </select>
                        </label>
                    </div>
                    <div class="em-step-mode-toggle">
                        <button type="button" class="em-step-mode-btn active" id="m-gi-mode-step"><i class="fas fa-layer-group"></i> Paso a paso</button>
                        <button type="button" class="em-step-mode-btn" id="m-gi-mode-all"><i class="fas fa-list"></i> Ver todos</button>
                    </div>
                </div>

                <div class="em-steps-full" id="m-gi-steps">
                    ${PASOS_ANEXO.map(p => {
                        const esNa = (p.n === 3 && paso3NoAplica);
                        return `
                            <div class="em-step-box ${esNa ? 'na' : ''}" data-paso="${p.n}" title="Clic para abrir el Paso ${p.n}: ${esc(p.tit)}">
                                <strong>PASO ${p.n}<span class="em-step-chk" style="display:none"><i class="fas fa-check-circle"></i></span></strong>
                                <span>${esc(p.tit)}</span>
                                ${esNa ? '<em class="em-step-na-tag">No aplica</em>' : ''}
                            </div>
                        `;
                    }).join('')}
                </div>

                <!-- ==================== PASO 1: OCURRENCIA ==================== -->
                <div class="em-step-panel" data-step="1">
                    <div class="em-step-guide">
                        <div>
                            <div class="em-step-guide-tit"><i class="fas fa-bolt" style="color:#2563eb"></i> Paso 1 — Ocurrencia del Incidente</div>
                            <div class="em-step-guide-sub">Datos exactos de cuándo, dónde y cómo ocurrió el evento en campo con el equipo asignado.</div>
                        </div>
                    </div>
                    <div class="em-grid-3">
                        <div class="em-campo"><label>Fecha del Incidente</label><input type="date" class="em-inp" id="m-gi-finc" value="${esc(inc.fecha_incidente || '')}"></div>
                        <div class="em-campo"><label>Hora aproximada</label><input type="text" class="em-inp" id="m-gi-hinc" value="${esc(inc.hora_incidente || '')}" placeholder="Ej: 09:50"></div>
                        <div class="em-campo"><label>¿Equipo quedó operativo?</label>
                            <select class="em-sel" id="m-gi-op">
                                <option value="NO" ${inc.equipo_operativo === 'NO' ? 'selected' : ''}>No operativo</option>
                                <option value="SI" ${inc.equipo_operativo === 'SI' ? 'selected' : ''}>Sí operativo</option>
                                <option value="PARCIAL" ${inc.equipo_operativo === 'PARCIAL' ? 'selected' : ''}>Parcialmente operativo</option>
                            </select>
                        </div>
                        <div class="em-campo"><label>Lugar de los Hechos</label><input class="em-inp" id="m-gi-lug" value="${esc(inc.lugar_hechos || '')}" placeholder="Dirección / referencia"></div>
                        <div class="em-campo"><label>Distrito</label><input class="em-inp" id="m-gi-dis" value="${esc(inc.distrito || '')}"></div>
                        <div class="em-campo"><label>Ruta / Zona Asignada</label><input class="em-inp" id="m-gi-rut" value="${esc(inc.ruta_asignada || '')}" placeholder="Ej: Ruta / Zona"></div>
                        <div class="em-campo em-span-3"><label>Accesorios Afectados</label><input class="em-inp" id="m-gi-acc" value="${esc(inc.accesorios_afectados || '')}" placeholder="Ej: Solo celular / Cable USB / Power Bank..."></div>
                        <div class="em-campo em-span-3"><label>Descripción Detallada de los Hechos</label><textarea class="em-ta" id="m-gi-des" rows="3">${esc(inc.descripcion_hechos || '')}</textarea></div>
                        <div class="em-campo em-span-3"><label>Acciones Inmediatas del Colaborador</label><textarea class="em-ta" id="m-gi-aco" rows="2">${esc(inc.acciones_colaborador || '')}</textarea></div>
                    </div>
                </div>

                <!-- ==================== PASO 2: NOTIFICACIÓN Y RECEPCIÓN TI ==================== -->
                <div class="em-step-panel" data-step="2">
                    <div class="em-step-guide">
                        <div>
                            <div class="em-step-guide-tit"><i class="fas fa-bell" style="color:#2563eb"></i> Paso 2 — Notificación al Supervisor y Recepción TI</div>
                            <div class="em-step-guide-sub">Registra la notificación formal al supervisor, el estado del caso y la verificación física al recibir el equipo en Sistemas.</div>
                        </div>
                        <button type="button" class="em-btn em-btn-sm" id="m-gi-btn-docs-2">
                            <i class="fas fa-paperclip"></i> Fotos / Evidencias (${docsList.length})
                        </button>
                    </div>
                    <div class="em-grid-3">
                        <div class="em-campo"><label>Fecha de Reporte</label><input type="date" class="em-inp" id="m-gi-frep" value="${esc(inc.fecha_reporte || '')}"></div>
                        <div class="em-campo"><label>Supervisor Notificado</label><input class="em-inp" id="m-gi-sup" value="${esc(inc.supervisor_nombre || '')}" placeholder="Nombre del supervisor"></div>
                        <div class="em-campo"><label>Estado del Caso</label>
                            <select class="em-sel" id="m-gi-est">
                                ${['REPORTADO', 'EN_EVALUACION_TI', 'EN_SOPORTE', 'EN_EVALUACION_RRHH', 'CERRADO'].map(x => `<option value="${x}" ${inc.estado === x ? 'selected' : ''}>${x.replace(/_/g, ' ')}</option>`).join('')}
                            </select>
                        </div>
                        <div class="em-campo"><label>Recep. Pantalla</label><select class="em-sel" id="m-gi-rp"><option value="">—</option><option value="OK" ${inc.recepcion_pantalla === 'OK' ? 'selected' : ''}>OK</option><option value="DANADA" ${inc.recepcion_pantalla === 'DANADA' ? 'selected' : ''}>Dañada</option></select></div>
                        <div class="em-campo"><label>Recep. Táctil</label><select class="em-sel" id="m-gi-rt"><option value="">—</option><option value="OK" ${inc.recepcion_tactil === 'OK' ? 'selected' : ''}>OK</option><option value="FALLA" ${inc.recepcion_tactil === 'FALLA' ? 'selected' : ''}>Falla</option></select></div>
                        <div class="em-campo"><label>Recep. Enciende / Batería</label>
                            <div style="display:flex;gap:6px">
                                <select class="em-sel" id="m-gi-re"><option value="">Enc.</option><option value="SI" ${inc.recepcion_enciende === 'SI' ? 'selected' : ''}>Sí</option><option value="NO" ${inc.recepcion_enciende === 'NO' ? 'selected' : ''}>No</option></select>
                                <select class="em-sel" id="m-gi-rb"><option value="">Bat.</option><option value="OK" ${inc.recepcion_bateria === 'OK' ? 'selected' : ''}>OK</option><option value="FALLA" ${inc.recepcion_bateria === 'FALLA' ? 'selected' : ''}>Falla</option></select>
                            </div>
                        </div>
                        <div class="em-campo em-span-3"><label>Actualizar Estado del Equipo en Inventario (opcional)</label>
                            <select class="em-sel" id="m-gi-eqest">
                                <option value="">(No cambiar estado actual del equipo)</option>
                                ${Object.entries(ESTADOS_EQUIPO).map(([k, v]) => `<option value="${k}">${v.txt}</option>`).join('')}
                            </select>
                        </div>
                    </div>
                </div>

                <!-- ==================== PASO 3: DENUNCIA POLICIAL Y BLOQUEOS TI ==================== -->
                <div class="em-step-panel" data-step="3">
                    <div class="em-step-guide">
                        <div>
                            <div class="em-step-guide-tit"><i class="fas fa-shield-halved" style="color:#2563eb"></i> Paso 3 — Denuncia Policial, Bloqueos TI e Intervención</div>
                            <div class="em-step-guide-sub">Obligatorio para <b>Robo</b>, <b>Pérdida</b> o <b>Intervención No Autorizada</b>: denuncia en comisaría, bloqueo de línea/IMEI y Modo Robo GPS.</div>
                        </div>
                        <div style="display:flex;gap:6px;flex-wrap:wrap">
                            <a class="em-btn em-btn-sm" href="${pdfBase}/${tipo === 'INTERVENCION' ? 'ficha_intervencion' : 'ficha_perdida_robo'}" target="_blank" rel="noopener">
                                <i class="fas fa-file-pdf" style="color:#dc2626"></i> ${tipo === 'INTERVENCION' ? 'PDF Intervención' : 'PDF Pérdida / Robo'}
                            </a>
                            <button type="button" class="em-btn em-btn-sm" id="m-gi-btn-docs-3"><i class="fas fa-upload"></i> Adjuntar Denuncia</button>
                        </div>
                    </div>
                    ${paso3NoAplica ? `
                        <div class="em-alert-banner" style="background:#f0f9ff;border-color:#bae6fd;color:#0c4a6e;margin-bottom:10px" id="m-gi-p3-na-banner">
                            <i class="fas fa-circle-info" style="color:#0284c7"></i>
                            <div style="flex:1">
                                <b>No obligatorio para ${esc((TIPOS_INC[tipo] && TIPOS_INC[tipo].txt) || tipo)}:</b>
                                este paso aplica principalmente a casos de Robo o Pérdida. Puedes pasar directamente al <b>Paso 4 (Declaración)</b>.
                                <div class="em-step-actions" style="margin-top:8px">
                                    <button type="button" class="em-btn em-btn-sm em-btn-prim" id="m-gi-skip-p4">Ir al Paso 4 (Declaración) <i class="fas fa-arrow-right"></i></button>
                                    <button type="button" class="em-btn em-btn-sm" id="m-gi-toggle-p3">Mostrar campos igualmente</button>
                                </div>
                            </div>
                        </div>
                    ` : ''}
                    <div id="m-gi-p3-fields" style="${paso3NoAplica ? 'display:none' : ''}">
                        <div class="em-grid-3">
                            <div class="em-campo"><label>Denuncia Policial</label>
                                <select class="em-sel" id="m-gi-den">
                                    ${['NO_APLICA', 'EN_TRAMITE', 'SI', 'NO'].map(x => `<option value="${x}" ${inc.denuncia_policial === x ? 'selected' : ''}>${x.replace(/_/g, ' ')}</option>`).join('')}
                                </select>
                            </div>
                            <div class="em-campo em-span-2"><label>N° Denuncia / Comisaría</label><input class="em-inp" id="m-gi-nden" value="${esc(inc.nro_denuncia_comisaria || '')}" placeholder="Ej: Denuncia N° 12345 - Comisaría Ayacucho"></div>
                            <div class="em-campo"><label>Bloqueo Línea</label><select class="em-sel" id="m-gi-bl">${['N/A', 'SI', 'NO'].map(x => `<option value="${x}" ${inc.bloqueo_linea === x ? 'selected' : ''}>${x}</option>`).join('')}</select></div>
                            <div class="em-campo"><label>Fecha/Hora Bloqueo Línea</label><input class="em-inp" id="m-gi-blf" value="${esc(inc.bloqueo_linea_fecha || '')}" placeholder="Ej: 22/12/2026 10:30"></div>
                            <div class="em-campo"><label>Responsable TI (Línea)</label><input class="em-inp" id="m-gi-blr" value="${esc(inc.bloqueo_linea_resp || '')}"></div>
                            <div class="em-campo"><label>Bloqueo IMEI</label><select class="em-sel" id="m-gi-bi">${['N/A', 'SI', 'NO'].map(x => `<option value="${x}" ${inc.bloqueo_imei === x ? 'selected' : ''}>${x}</option>`).join('')}</select></div>
                            <div class="em-campo"><label>Fecha/Hora Bloqueo IMEI</label><input class="em-inp" id="m-gi-bif" value="${esc(inc.bloqueo_imei_fecha || '')}" placeholder="Ej: 22/12/2026 10:35"></div>
                            <div class="em-campo"><label>Responsable TI (IMEI)</label><input class="em-inp" id="m-gi-bir" value="${esc(inc.bloqueo_imei_resp || '')}"></div>
                            <div class="em-campo"><label>Tipo Intervención No Aut.</label><input class="em-inp" id="m-gi-itipo" value="${esc(inc.intervencion_tipo || '')}" placeholder="Solo si aplica"></div>
                            <div class="em-campo"><label>Lugar de Intervención</label><input class="em-inp" id="m-gi-ilug" value="${esc(inc.intervencion_lugar || '')}"></div>
                            <div class="em-campo"><label>Modo Robo (Monitoreo GPS)</label>
                                <select class="em-sel" id="m-gi-mr">
                                    <option value="">(No cambiar)</option>
                                    <option value="activar">Activar Modo Robo (GPS 20s)</option>
                                    <option value="desactivar">Desactivar Modo Robo (caso resuelto)</option>
                                </select>
                            </div>
                        </div>
                    </div>
                </div>

                <!-- ==================== PASO 4: DECLARACIÓN DE INCIDENTE ==================== -->
                <div class="em-step-panel" data-step="4">
                    <div class="em-step-guide">
                        <div>
                            <div class="em-step-guide-tit"><i class="fas fa-file-signature" style="color:#2563eb"></i> Paso 4 — Formato Oficial de Declaración de Incidente</div>
                            <div class="em-step-guide-sub">Genera el PDF de Declaración de Incidente para firma del colaborador y su supervisor, y sube el documento escaneado o evidencias.</div>
                        </div>
                    </div>
                    <div class="em-step-summary-box" id="m-gi-p4-resumen"></div>
                    <div class="em-step-actions">
                        <a class="em-btn em-btn-prim" href="${pdfBase}/declaracion_incidente" target="_blank" rel="noopener">
                            <i class="fas fa-file-pdf"></i> Generar PDF Declaración de Incidente
                        </a>
                        <button type="button" class="em-btn" id="m-gi-btn-docs-4">
                            <i class="fas fa-cloud-arrow-up"></i> Subir Declaración Firmada / Adjuntos (${docsList.length})
                        </button>
                        <button type="button" class="em-btn em-btn-sm" id="m-gi-edit-p1">
                            <i class="fas fa-pen"></i> Editar hechos (Paso 1)
                        </button>
                    </div>
                    ${docsList.length ? `
                        <div style="margin-top:10px;font-size:.77rem;color:#334155">
                            <b>Documentos ya adjuntos en este expediente:</b>
                            <div style="display:flex;flex-wrap:wrap;gap:6px;margin-top:6px">
                                ${docsList.map(d => `<a href="${esc(d.url)}" target="_blank" rel="noopener" class="em-btn em-btn-sm"><i class="fas fa-paperclip" style="color:#0891b2"></i> ${esc(d.tipo_documento.replace(/_/g, ' '))}: ${esc(d.nombre_original)}</a>`).join('')}
                            </div>
                        </div>
                    ` : '<div class="em-sub" style="margin-top:10px"><i class="fas fa-info-circle"></i> Aún no se ha subido la Declaración firmada ni fotos adjuntas.</div>'}
                </div>

                <!-- ==================== PASO 5: CORREO FORMAL ==================== -->
                <div class="em-step-panel" data-step="5">
                    <div class="em-step-guide">
                        <div>
                            <div class="em-step-guide-tit"><i class="fas fa-envelope-open-text" style="color:#2563eb"></i> Paso 5 — Comunicación Formal a Sistemas, Administración y RRHH</div>
                            <div class="em-step-guide-sub">Registra la fecha en que se remitió el correo formal con la declaración y evidencias, o copia el resumen listo para enviar.</div>
                        </div>
                        <button type="button" class="em-btn em-btn-sm em-btn-prim" id="m-gi-copy-mail">
                            <i class="fas fa-copy"></i> Copiar resumen para correo
                        </button>
                    </div>
                    <div class="em-grid-3">
                        <div class="em-campo"><label>¿Correo formal enviado?</label>
                            <select class="em-sel" id="m-gi-cor">
                                <option value="0" ${!inc.correo_formal_enviado ? 'selected' : ''}>Pendiente</option>
                                <option value="1" ${inc.correo_formal_enviado ? 'selected' : ''}>Sí enviado</option>
                            </select>
                        </div>
                        <div class="em-campo"><label>Fecha de Envío de Correo Formal</label>
                            <input type="date" class="em-inp" id="m-gi-corf" value="${esc(inc.correo_formal_fecha || '')}">
                        </div>
                        <div class="em-campo"><label>Estado del Caso</label>
                            <input class="em-inp" id="m-gi-est-p5-ro" value="${esc((inc.estado || 'REPORTADO').replace(/_/g, ' '))}" disabled style="background:#f8fafc">
                        </div>
                    </div>
                    <div class="em-step-summary-box" id="m-gi-mail-prev" style="margin-top:10px;white-space:pre-line;font-family:inherit"></div>
                </div>

                <!-- ==================== PASO 6: INFORME TÉCNICO TI + SOPORTE + GPS ==================== -->
                <div class="em-step-panel" data-step="6">
                    <div class="em-step-guide">
                        <div>
                            <div class="em-step-guide-tit"><i class="fas fa-screwdriver-wrench" style="color:#2563eb"></i> Paso 6 — Soporte Técnico, Contraste GPS e Informe TI</div>
                            <div class="em-step-guide-sub">Documenta el envío a reparación y su costo real, contrasta el recorrido GPS de Monitoreo y emite el Informe Técnico TI sobre negligencia.</div>
                        </div>
                        <a class="em-btn em-btn-sm" href="${pdfBase}/ficha_soporte" target="_blank" rel="noopener">
                            <i class="fas fa-file-pdf" style="color:#dc2626"></i> PDF Ficha de Soporte Técnico
                        </a>
                    </div>

                    <div class="em-sec-tit" style="margin-top:4px"><i class="fas fa-toolbox"></i> Ficha de Soporte Técnico / Reparación</div>
                    <div class="em-grid-3">
                        <div class="em-campo"><label>Fecha Envío Soporte</label><input type="date" class="em-inp" id="m-gi-sfe" value="${esc(inc.soporte_fecha_envio || '')}"></div>
                        <div class="em-campo"><label>Proveedor / Técnico</label><input class="em-inp" id="m-gi-spr" value="${esc(inc.soporte_proveedor || '')}" placeholder="Ej: Servicio Técnico Externo"></div>
                        <div class="em-campo"><label>Costo Reparación (S/)</label><input type="number" step="0.01" class="em-inp" id="m-gi-sco" value="${esc(inc.soporte_costo ?? '')}"></div>
                        <div class="em-campo"><label>Diagnóstico Técnico</label><input class="em-inp" id="m-gi-sdi" value="${esc(inc.soporte_diagnostico || '')}"></div>
                        <div class="em-campo"><label>Reparación Realizada</label><input class="em-inp" id="m-gi-sre" value="${esc(inc.soporte_reparacion || '')}"></div>
                        <div class="em-campo"><label>Repuestos Utilizados</label><input class="em-inp" id="m-gi-srp" value="${esc(inc.soporte_repuestos || '')}"></div>
                        <div class="em-campo"><label>Fecha Retorno</label><input type="date" class="em-inp" id="m-gi-sfr" value="${esc(inc.soporte_fecha_retorno || '')}"></div>
                        <div class="em-campo"><label>Estado Final Soporte</label>
                            <select class="em-sel" id="m-gi-sef">
                                ${['PENDIENTE', 'CONFORME', 'OBSERVADO'].map(x => `<option value="${x}" ${inc.soporte_estado_final === x ? 'selected' : ''}>${x}</option>`).join('')}
                            </select>
                        </div>
                        <div class="em-campo"><label>Fecha Entrega Conforme</label><input type="date" class="em-inp" id="m-gi-sfent" value="${esc(inc.soporte_fecha_entrega || '')}"></div>
                    </div>

                    <div class="em-sec-tit"><i class="fas fa-route"></i> Contraste con Recorrido GPS de Monitoreo (Evidencia TI)</div>
                    <div class="em-gps-panel">
                        <div style="display:flex;align-items:flex-end;gap:10px;flex-wrap:wrap">
                            <div class="em-campo" style="max-width:170px">
                                <label>Fecha a contrastar</label>
                                <input type="date" class="em-inp" id="m-gi-gps-fec" value="${esc(inc.fecha_incidente || hoyIso())}">
                            </div>
                            <button type="button" class="em-btn em-btn-prim" id="m-gi-gps-btn"><i class="fas fa-satellite-dish"></i> Consultar Recorrido GPS</button>
                            <button type="button" class="em-btn em-btn-ok" id="m-gi-gps-ins" style="display:none"><i class="fas fa-paste"></i> Insertar evidencia en Informe TI</button>
                            <span class="em-sub" style="margin:0 0 6px 0">Hora declarada: <b>${esc(inc.hora_incidente || 'No indicada')}</b> · Lugar: <b>${esc(inc.lugar_hechos || '—')}</b></span>
                        </div>
                        <div id="m-gi-gps-res"></div>
                    </div>

                    <div class="em-sec-tit"><i class="fas fa-file-contract"></i> Informe Técnico de Investigación TI</div>
                    <div class="em-grid-3">
                        <div class="em-campo em-span-3"><label>Conclusión e Informe Técnico TI</label><textarea class="em-ta" id="m-gi-inf" rows="3" placeholder="Detalle técnico del hallazgo, evidencia GPS y conclusión sobre responsabilidad...">${esc(inc.informe_tecnico_ti || '')}</textarea></div>
                        <div class="em-campo"><label>¿Existió Negligencia?</label>
                            <select class="em-sel" id="m-gi-neg">
                                ${['PENDIENTE', 'SI', 'NO'].map(x => `<option value="${x}" ${inc.hubo_negligencia === x ? 'selected' : ''}>${x}</option>`).join('')}
                            </select>
                        </div>
                    </div>
                </div>

                <!-- ==================== PASO 7: RESOLUCIÓN RRHH / DESCUENTO Y CIERRE ==================== -->
                <div class="em-step-panel" data-step="7">
                    <div class="em-step-guide">
                        <div>
                            <div class="em-step-guide-tit"><i class="fas fa-gavel" style="color:#2563eb"></i> Paso 7 — Resolución Final RRHH / Administración (Descuento y Cierre)</div>
                            <div class="em-step-guide-sub">Define si aplica descuento por planilla, número de cuotas, medida disciplinaria (RIT) y el cierre definitivo del expediente.</div>
                        </div>
                        ${badge(ESTADOS_DESC, inc.estado_descuento)}
                    </div>
                    <div class="em-grid-3">
                        <div class="em-campo"><label>¿Aplica Descuento?</label>
                            <select class="em-sel" id="m-gi-apd">
                                <option value="0" ${!inc.aplica_descuento ? 'selected' : ''}>No</option>
                                <option value="1" ${inc.aplica_descuento ? 'selected' : ''}>Sí</option>
                            </select>
                        </div>
                        <div class="em-campo"><label>Monto Descuento (S/)</label><input type="number" step="0.01" class="em-inp" id="m-gi-md" value="${esc(inc.monto_descuento ?? inc.soporte_costo ?? '')}"></div>
                        <div class="em-campo"><label>N° de Cuotas</label><input type="number" min="1" class="em-inp" id="m-gi-cuo" value="${esc(inc.cuotas_descuento || 1)}"></div>
                        <div class="em-campo"><label>Medida Disciplinaria (RIT)</label>
                            <select class="em-sel" id="m-gi-med">
                                ${['NINGUNA', 'LLAMADA_ATENCION_VERBAL', 'AMONESTACION_ESCRITA', 'MEMORANDUM', 'SUSPENSION', 'OTRO'].map(m => `<option value="${m}" ${inc.medida_disciplinaria === m ? 'selected' : ''}>${m.replace(/_/g, ' ')}</option>`).join('')}
                            </select>
                        </div>
                        <div class="em-campo"><label>Estado Final del Caso</label>
                            <select class="em-sel" id="m-gi-est-7">
                                ${['REPORTADO', 'EN_EVALUACION_TI', 'EN_SOPORTE', 'EN_EVALUACION_RRHH', 'CERRADO'].map(x => `<option value="${x}" ${inc.estado === x ? 'selected' : ''}>${x.replace(/_/g, ' ')}</option>`).join('')}
                            </select>
                        </div>
                        <div class="em-campo"><label>Estado Final del Equipo</label>
                            <select class="em-sel" id="m-gi-eqest-7">
                                <option value="">(No cambiar estado actual)</option>
                                ${Object.entries(ESTADOS_EQUIPO).map(([k, v]) => `<option value="${k}">${v.txt}</option>`).join('')}
                            </select>
                        </div>
                        <div class="em-campo em-span-3"><label>Observación de RRHH / Administración</label><textarea class="em-ta" id="m-gi-orrhh" rows="2" placeholder="Acuerdo de cuotas, exoneración o sustento de resolución...">${esc(inc.observacion_rrhh || '')}</textarea></div>
                    </div>
                    ${(this.puedeDescuentos() || this.puedeGestionar()) ? `
                        <div class="em-step-actions" style="justify-content:flex-end;margin-top:12px">
                            <button type="button" class="em-btn em-btn-ok" id="m-gi-open-res">
                                <i class="fas fa-gavel"></i> Guardar y Aplicar Resolución / Enviar a Planilla
                            </button>
                        </div>
                    ` : ''}
                </div>
            `;

            const footerHtml = `
                <div class="em-step-ft-wrap">
                    <div class="em-step-ft-grp">
                        <button type="button" class="em-btn em-btn-sm" id="m-gi-prev"><i class="fas fa-arrow-left"></i> Anterior</button>
                        <button type="button" class="em-btn em-btn-sm" id="m-gi-next">Siguiente <i class="fas fa-arrow-right"></i></button>
                    </div>
                    <div class="em-step-ft-grp">
                        <button type="button" class="em-btn em-m-close">Cancelar</button>
                        ${this.puedeGestionar() ? `
                            <button type="button" class="em-btn em-btn-ok" id="m-gi-save-next"><i class="fas fa-forward"></i> Guardar y avanzar</button>
                            <button type="button" class="em-btn em-btn-prim" id="m-gi-save"><i class="fas fa-save"></i> Guardar Cambios</button>
                        ` : ''}
                    </div>
                </div>
            `;

            const { bg, cerrar } = abrirModal(
                `Expediente de Incidencia ${esc(inc.codigo_incidencia)}`, 'fa-sliders', html, footerHtml, true
            );

            const bodyEl = bg.querySelector('.em-modal-bd');
            const selPaso = bg.querySelector('#m-gi-paso-sel');
            const progPill = bg.querySelector('#m-gi-prog-pill');
            const btnPrev = bg.querySelector('#m-gi-prev');
            const btnNext = bg.querySelector('#m-gi-next');
            const btnSaveNext = bg.querySelector('#m-gi-save-next');
            const btnModeStep = bg.querySelector('#m-gi-mode-step');
            const btnModeAll = bg.querySelector('#m-gi-mode-all');
            const selEst2 = bg.querySelector('#m-gi-est');
            const selEst7 = bg.querySelector('#m-gi-est-7');
            const selEq2 = bg.querySelector('#m-gi-eqest');
            const selEq7 = bg.querySelector('#m-gi-eqest-7');

            const construirTextoCorreo = () => {
                const desc = (bg.querySelector('#m-gi-des').value || '').trim() || 'Sin detalle';
                const lug = (bg.querySelector('#m-gi-lug').value || '').trim() || '—';
                const fec = bg.querySelector('#m-gi-finc').value || '—';
                const hra = (bg.querySelector('#m-gi-hinc').value || '').trim() || '—';
                const sup = (bg.querySelector('#m-gi-sup').value || '').trim() || '—';
                const costo = bg.querySelector('#m-gi-sco').value;
                return [
                    `ASUNTO: Reporte Formal de Incidencia ${inc.codigo_incidencia} — ${inc.colaborador}`,
                    ``,
                    `Estimados Administración / RRHH / Sistemas:`,
                    `Se remite el reporte formal de la incidencia registrada:`,
                    `• Código: ${inc.codigo_incidencia} (${(TIPOS_INC[tipo] && TIPOS_INC[tipo].txt) || tipo})`,
                    `• Colaborador: ${inc.colaborador} (DNI: ${inc.dni || '—'} · Área: ${inc.area || '—'})`,
                    `• Equipo: ${inc.equipo_marca_modelo} · IMEI/Serie: ${inc.equipo_imei || inc.equipo_serie || '—'}`,
                    `• Fecha/Hora y Lugar: ${fec} ${hra} · ${lug}`,
                    `• Supervisor notificado: ${sup}`,
                    `• Resumen de hechos: ${desc}`,
                    costo ? `• Costo estimado / reparación: S/ ${Number(costo).toFixed(2)}` : null,
                ].filter(x => x !== null).join('\n');
            };

            const refrescarResumenes = () => {
                const p4 = bg.querySelector('#m-gi-p4-resumen');
                if (p4) {
                    const fec = bg.querySelector('#m-gi-finc').value || '—';
                    const hra = bg.querySelector('#m-gi-hinc').value || '—';
                    const lug = bg.querySelector('#m-gi-lug').value || '—';
                    const sup = bg.querySelector('#m-gi-sup').value || '—';
                    const desc = (bg.querySelector('#m-gi-des').value || '').trim() || 'Sin descripción registrada en Paso 1.';
                    const aco = (bg.querySelector('#m-gi-aco').value || '').trim() || '—';
                    p4.innerHTML = `
                        <div><b>Fecha / Hora:</b> ${esc(fec)} · ${esc(hra)} &nbsp;|&nbsp; <b>Lugar:</b> ${esc(lug)} &nbsp;|&nbsp; <b>Supervisor:</b> ${esc(sup)}</div>
                        <div style="margin-top:5px"><b>Descripción de hechos:</b> ${esc(desc)}</div>
                        <div style="margin-top:3px"><b>Acciones del colaborador:</b> ${esc(aco)}</div>
                    `;
                }
                const mp = bg.querySelector('#m-gi-mail-prev');
                if (mp) mp.textContent = construirTextoCorreo();
                const ro5 = bg.querySelector('#m-gi-est-p5-ro');
                if (ro5 && selEst2) ro5.value = selEst2.value.replace(/_/g, ' ');
            };

            const siguientePasoLogico = (n) => {
                if (n === 2 && paso3NoAplica) return 4;
                return Math.min(7, n + 1);
            };

            const renderizarPasos = () => {
                const cerrado = selEst2 && selEst2.value === 'CERRADO';
                if (selPaso) selPaso.value = String(pasoAvance);
                if (progPill) {
                    progPill.innerHTML = cerrado && pasoAvance === 7
                        ? '<i class="fas fa-check-circle" style="color:#059669"></i> Expediente cerrado (7/7)'
                        : `<i class="fas fa-flag-checkered"></i> Avance: Paso ${pasoAvance} de 7`;
                }

                bg.querySelectorAll('#m-gi-steps .em-step-box').forEach(b => {
                    const n = Number(b.dataset.paso);
                    const done = (n < pasoAvance) || (cerrado && n === 7 && pasoAvance === 7);
                    const curr = !done && (n === pasoAvance);
                    b.classList.toggle('done', done);
                    b.classList.toggle('curr', curr);
                    b.classList.toggle('viewing', !verTodo && n === pasoVista);
                    const chk = b.querySelector('.em-step-chk');
                    if (chk) chk.style.display = done ? 'inline-block' : 'none';
                });

                bg.querySelectorAll('.em-step-panel').forEach(pnl => {
                    const n = Number(pnl.dataset.step);
                    pnl.classList.toggle('hidden', !verTodo && n !== pasoVista);
                });

                if (btnModeStep) btnModeStep.classList.toggle('active', !verTodo);
                if (btnModeAll) btnModeAll.classList.toggle('active', verTodo);

                if (btnPrev) {
                    btnPrev.style.display = verTodo ? 'none' : 'inline-flex';
                    btnPrev.disabled = (pasoVista <= 1);
                }
                if (btnNext) {
                    btnNext.style.display = verTodo ? 'none' : 'inline-flex';
                    btnNext.disabled = (pasoVista >= 7);
                    const nxt = Math.min(7, pasoVista + 1);
                    btnNext.innerHTML = pasoVista < 7
                        ? `Paso ${nxt}: ${esc(PASOS_ANEXO[nxt - 1].tit)} <i class="fas fa-arrow-right"></i>`
                        : `Último paso`;
                }
                if (btnSaveNext) {
                    if (pasoVista >= 7) {
                        btnSaveNext.style.display = 'none';
                    } else {
                        const dest = siguientePasoLogico(pasoVista);
                        btnSaveNext.style.display = 'inline-flex';
                        btnSaveNext.innerHTML = `<i class="fas fa-forward"></i> Guardar y avanzar al Paso ${dest}`;
                    }
                }
                refrescarResumenes();
            };

            const irAPaso = (n, scrollTop = true) => {
                pasoVista = Math.max(1, Math.min(7, Number(n)));
                renderizarPasos();
                if (scrollTop && bodyEl) bodyEl.scrollTop = 0;
            };

            // Clic en cada caja del stepper -> abre ese paso inmediatamente
            bg.querySelectorAll('#m-gi-steps .em-step-box').forEach(box => {
                box.onclick = () => {
                    const n = Number(box.dataset.paso);
                    verTodo = false;
                    irAPaso(n);
                };
            });

            if (selPaso) selPaso.onchange = () => {
                pasoAvance = Number(selPaso.value);
                renderizarPasos();
            };
            if (btnModeStep) btnModeStep.onclick = () => { verTodo = false; renderizarPasos(); };
            if (btnModeAll) btnModeAll.onclick = () => { verTodo = true; renderizarPasos(); };
            if (btnPrev) btnPrev.onclick = () => { if (pasoVista > 1) irAPaso(pasoVista - 1); };
            if (btnNext) btnNext.onclick = () => { if (pasoVista < 7) irAPaso(pasoVista + 1); };

            // Sincronizar selects compartidos entre Paso 2 y Paso 7
            if (selEst2 && selEst7) {
                const syncEst = (val) => {
                    selEst2.value = val;
                    selEst7.value = val;
                    if (val === 'CERRADO') pasoAvance = 7;
                    renderizarPasos();
                };
                selEst2.onchange = () => syncEst(selEst2.value);
                selEst7.onchange = () => syncEst(selEst7.value);
            }
            if (selEq2 && selEq7) {
                selEq2.onchange = () => { selEq7.value = selEq2.value; };
                selEq7.onchange = () => { selEq2.value = selEq7.value; };
            }

            // Paso 3: omitir a Paso 4 o expandir campos
            const bSkip4 = bg.querySelector('#m-gi-skip-p4');
            if (bSkip4) bSkip4.onclick = () => {
                if (pasoAvance < 4) pasoAvance = 4;
                irAPaso(4);
            };
            const bTogP3 = bg.querySelector('#m-gi-toggle-p3');
            if (bTogP3) bTogP3.onclick = () => {
                const f3 = bg.querySelector('#m-gi-p3-fields');
                if (!f3) return;
                const open = f3.style.display === 'none';
                f3.style.display = open ? '' : 'none';
                bTogP3.textContent = open ? 'Ocultar campos' : 'Mostrar campos igualmente';
            };

            // Paso 4: editar hechos y adjuntos
            const bEdP1 = bg.querySelector('#m-gi-edit-p1');
            if (bEdP1) bEdP1.onclick = () => irAPaso(1);
            ['#m-gi-btn-docs-2', '#m-gi-btn-docs-3', '#m-gi-btn-docs-4'].forEach(sel => {
                const btn = bg.querySelector(sel);
                if (btn) btn.onclick = () => this.modalDocumentos({ incidencia_id: inc.id, equipo_id: inc.equipo_id });
            });

            // Paso 5: auto-llenar fecha correo y copiar resumen
            const selCor = bg.querySelector('#m-gi-cor');
            const inpCorF = bg.querySelector('#m-gi-corf');
            if (selCor && inpCorF) {
                selCor.onchange = () => {
                    if (selCor.value === '1' && !inpCorF.value) inpCorF.value = hoyIso();
                };
            }
            const bCopyMail = bg.querySelector('#m-gi-copy-mail');
            if (bCopyMail) bCopyMail.onclick = async () => {
                const txt = construirTextoCorreo();
                try {
                    await navigator.clipboard.writeText(txt);
                    toast('Resumen copiado al portapapeles para pegar en tu correo', 'ok');
                } catch (_) {
                    toast('No se pudo copiar automáticamente; selecciona el texto del recuadro', 'info');
                }
            };

            // Paso 6/7: sugerir monto descuento desde costo reparación si estaba vacío
            const inpSco = bg.querySelector('#m-gi-sco');
            const selApd = bg.querySelector('#m-gi-apd');
            const inpMd = bg.querySelector('#m-gi-md');
            if (selApd && inpMd && inpSco) {
                selApd.onchange = () => {
                    if (selApd.value === '1' && !inpMd.value && inpSco.value) {
                        inpMd.value = inpSco.value;
                    }
                };
            }

            // Integración 5: Contraste de Recorrido GPS en Paso 6
            let ultimoTextoGps = '';
            const btnGps = bg.querySelector('#m-gi-gps-btn');
            const btnIns = bg.querySelector('#m-gi-gps-ins');
            const resGps = bg.querySelector('#m-gi-gps-res');
            if (btnGps) btnGps.onclick = async () => {
                const fec = bg.querySelector('#m-gi-gps-fec').value || inc.fecha_incidente || '';
                btnGps.disabled = true;
                resGps.innerHTML = '<span class="em-sub"><i class="fas fa-circle-notch fa-spin"></i> Consultando recorrido GPS en Monitoreo...</span>';
                try {
                    const ev = await api(`/api/equipos_moviles/incidencias/${inc.id}/evidencia_gps?fecha=${encodeURIComponent(fec)}`);
                    ultimoTextoGps = ev.texto_informe || '';
                    if (btnIns) btnIns.style.display = ultimoTextoGps ? 'inline-flex' : 'none';
                    if (!ev.tiene_datos) {
                        resGps.innerHTML = `<div class="em-alert-banner amber" style="margin:0"><i class="fas fa-location-crosshairs"></i><div>${esc(ev.mensaje || ev.texto_informe || 'Sin puntos GPS registrados en esta fecha.')}</div></div>`;
                    } else {
                        const r = ev.resumen || {};
                        const pc = ev.punto_cercano;
                        const mapId = 'em-inc-map-' + Date.now();
                        resGps.innerHTML = `
                            <div class="em-emp-resumen" style="margin-bottom:8px">
                                <div class="em-emp-tile"><span>Ventana GPS</span><b>${esc(r.inicio || '—')} – ${esc(r.fin || '—')}</b></div>
                                <div class="em-emp-tile"><span>Distancia / Puntos</span><b>${esc(r.distancia_km ?? 0)} km · ${esc(r.puntos ?? 0)} pts</b></div>
                                <div class="em-emp-tile"><span>Paradas / Batería</span><b>${(r.paradas || []).length} par. · ${r.bateria_min ?? '-'}%–${r.bateria_max ?? '-'}%</b></div>
                                <div class="em-emp-tile"><span>Punto más cercano</span><b>${pc ? esc(pc.hora) + (pc.diferencia_min != null ? ` (±${pc.diferencia_min}m)` : '') : '—'}</b></div>
                            </div>
                            <div id="${mapId}" class="em-gps-map"></div>
                            ${pc ? `<div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin-top:6px;font-size:.76rem">
                                <span class="em-mono">Coord. cercana: ${pc.lat.toFixed(6)}, ${pc.lon.toFixed(6)} · Bat: ${pc.bateria ?? '-'}%</span>
                                <a href="${esc(pc.maps_url)}" target="_blank" rel="noopener" class="em-btn em-btn-sm"><i class="fas fa-map-pin" style="color:#dc2626"></i> Ver punto en Google Maps</a>
                            </div>` : ''}
                        `;
                        setTimeout(() => {
                            const el = document.getElementById(mapId);
                            if (!el || typeof window.L === 'undefined' || !(ev.puntos || []).length) return;
                            const map = window.L.map(el);
                            window.L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', { maxZoom: 19 }).addTo(map);
                            const latlngs = ev.puntos.map(p => [p.lat, p.lon]);
                            const poly = window.L.polyline(latlngs, { color: '#2563eb', weight: 3.5, opacity: 0.85 }).addTo(map);
                            window.L.circleMarker(latlngs[0], { radius: 6, color: '#059669', fillColor: '#10b981', fillOpacity: 1 })
                                .addTo(map).bindPopup(`Inicio recorrido: ${esc(ev.puntos[0].h)}`);
                            window.L.circleMarker(latlngs[latlngs.length - 1], { radius: 6, color: '#475569', fillColor: '#64748b', fillOpacity: 1 })
                                .addTo(map).bindPopup(`Fin recorrido: ${esc(ev.puntos[ev.puntos.length - 1].h)}`);
                            (r.paradas || []).forEach(p => {
                                if (p.lat != null && p.lon != null) {
                                    window.L.circleMarker([p.lat, p.lon], { radius: 6, color: '#d97706', fillColor: '#fbbf24', fillOpacity: 0.9 })
                                        .addTo(map).bindPopup(`Parada: ${esc(p.desde)} – ${esc(p.hasta)} (${p.minutos} min)`);
                                }
                            });
                            if (pc) {
                                window.L.marker([pc.lat, pc.lon]).addTo(map)
                                    .bindPopup(`<b>Punto más cercano al incidente</b><br>Hora GPS: ${esc(pc.hora)}<br>Batería: ${pc.bateria ?? '-'}%`)
                                    .openPopup();
                            }
                            map.fitBounds(poly.getBounds(), { padding: [22, 22], maxZoom: 16 });
                        }, 60);
                    }
                } catch (e) {
                    resGps.innerHTML = `<div class="em-alert-banner" style="margin:0"><i class="fas fa-circle-exclamation"></i><div>${esc(e.message)}</div></div>`;
                }
                btnGps.disabled = false;
            };
            if (btnIns) btnIns.onclick = () => {
                if (!ultimoTextoGps) return;
                const ta = bg.querySelector('#m-gi-inf');
                ta.value = ((ta.value || '').trim() ? ta.value.trim() + '\n\n' : '') + ultimoTextoGps;
                ta.focus();
                toast('Evidencia GPS insertada en el Informe Técnico TI', 'ok');
            };

            const recogerPayload = (pasoFinal) => ({
                paso_actual: pasoFinal,
                estado: selEst2.value,
                actualizar_estado_equipo: selEq2.value || null,
                // Paso 1
                fecha_incidente: bg.querySelector('#m-gi-finc').value,
                hora_incidente: bg.querySelector('#m-gi-hinc').value,
                equipo_operativo: bg.querySelector('#m-gi-op').value,
                lugar_hechos: bg.querySelector('#m-gi-lug').value,
                distrito: bg.querySelector('#m-gi-dis').value,
                ruta_asignada: bg.querySelector('#m-gi-rut').value,
                accesorios_afectados: bg.querySelector('#m-gi-acc').value,
                descripcion_hechos: bg.querySelector('#m-gi-des').value,
                acciones_colaborador: bg.querySelector('#m-gi-aco').value,
                // Paso 2
                fecha_reporte: bg.querySelector('#m-gi-frep').value,
                supervisor_nombre: bg.querySelector('#m-gi-sup').value,
                recepcion_pantalla: bg.querySelector('#m-gi-rp').value,
                recepcion_tactil: bg.querySelector('#m-gi-rt').value,
                recepcion_enciende: bg.querySelector('#m-gi-re').value,
                recepcion_bateria: bg.querySelector('#m-gi-rb').value,
                // Paso 3
                denuncia_policial: bg.querySelector('#m-gi-den').value,
                nro_denuncia_comisaria: bg.querySelector('#m-gi-nden').value,
                bloqueo_linea: bg.querySelector('#m-gi-bl').value,
                bloqueo_linea_fecha: bg.querySelector('#m-gi-blf').value,
                bloqueo_linea_resp: bg.querySelector('#m-gi-blr').value,
                bloqueo_imei: bg.querySelector('#m-gi-bi').value,
                bloqueo_imei_fecha: bg.querySelector('#m-gi-bif').value,
                bloqueo_imei_resp: bg.querySelector('#m-gi-bir').value,
                intervencion_tipo: bg.querySelector('#m-gi-itipo').value,
                intervencion_lugar: bg.querySelector('#m-gi-ilug').value,
                modo_robo_accion: bg.querySelector('#m-gi-mr').value || null,
                // Paso 5
                correo_formal_enviado: bg.querySelector('#m-gi-cor').value === '1',
                correo_formal_fecha: bg.querySelector('#m-gi-corf').value,
                // Paso 6
                soporte_fecha_envio: bg.querySelector('#m-gi-sfe').value,
                soporte_proveedor: bg.querySelector('#m-gi-spr').value,
                soporte_costo: bg.querySelector('#m-gi-sco').value,
                soporte_diagnostico: bg.querySelector('#m-gi-sdi').value,
                soporte_reparacion: bg.querySelector('#m-gi-sre').value,
                soporte_repuestos: bg.querySelector('#m-gi-srp').value,
                soporte_fecha_retorno: bg.querySelector('#m-gi-sfr').value,
                soporte_estado_final: bg.querySelector('#m-gi-sef').value,
                soporte_fecha_entrega: bg.querySelector('#m-gi-sfent').value,
                informe_tecnico_ti: bg.querySelector('#m-gi-inf').value,
                hubo_negligencia: bg.querySelector('#m-gi-neg').value,
                // Paso 7
                aplica_descuento: bg.querySelector('#m-gi-apd').value === '1',
                monto_descuento: bg.querySelector('#m-gi-md').value,
                cuotas_descuento: bg.querySelector('#m-gi-cuo').value,
                medida_disciplinaria: bg.querySelector('#m-gi-med').value,
                observacion_rrhh: bg.querySelector('#m-gi-orrhh').value,
            });

            const guardarCambios = async (pasoFinal) => {
                await api(`/api/equipos_moviles/incidencias/${inc.id}`, {
                    method: 'PUT',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify(recogerPayload(pasoFinal)),
                });
                Object.assign(inc, {
                    paso_actual: pasoFinal,
                    estado: selEst2.value,
                    soporte_costo: bg.querySelector('#m-gi-sco').value ? Number(bg.querySelector('#m-gi-sco').value) : inc.soporte_costo,
                    monto_descuento: bg.querySelector('#m-gi-md').value ? Number(bg.querySelector('#m-gi-md').value) : inc.monto_descuento,
                    cuotas_descuento: Number(bg.querySelector('#m-gi-cuo').value || 1),
                    medida_disciplinaria: bg.querySelector('#m-gi-med').value,
                    observacion_rrhh: bg.querySelector('#m-gi-orrhh').value,
                });
            };

            const bSave = bg.querySelector('#m-gi-save');
            if (bSave) bSave.onclick = async () => {
                try {
                    const pasoFinal = Math.max(pasoAvance, Number(selPaso ? selPaso.value : pasoAvance));
                    await guardarCambios(pasoFinal);
                    toast(`Expediente actualizado (Paso ${pasoFinal}/7)`, 'ok');
                    cerrar();
                    this.cargarTab(this.tab);
                } catch (e) { toast(e.message, 'mal'); }
            };

            if (btnSaveNext) btnSaveNext.onclick = async () => {
                try {
                    const dest = siguientePasoLogico(pasoVista);
                    // Sugerir estado del caso coherente al avanzar si aún estaba en REPORTADO
                    if (dest === 6 && selEst2.value === 'REPORTADO') {
                        selEst2.value = bg.querySelector('#m-gi-sfe').value ? 'EN_SOPORTE' : 'EN_EVALUACION_TI';
                        selEst7.value = selEst2.value;
                    } else if (dest === 7 && (selEst2.value === 'REPORTADO' || selEst2.value === 'EN_EVALUACION_TI')) {
                        selEst2.value = 'EN_EVALUACION_RRHH';
                        selEst7.value = selEst2.value;
                    }
                    pasoAvance = Math.max(pasoAvance, dest);
                    await guardarCambios(pasoAvance);
                    toast(`Guardado · Avanzaste al Paso ${dest} (${PASOS_ANEXO[dest - 1].tit})`, 'ok');
                    irAPaso(dest);
                    this.cargarTab(this.tab);
                } catch (e) { toast(e.message, 'mal'); }
            };

            const bOpenRes = bg.querySelector('#m-gi-open-res');
            if (bOpenRes) bOpenRes.onclick = async () => {
                try {
                    pasoAvance = 7;
                    await guardarCambios(7);
                    cerrar();
                    this.modalResolverDescuento(inc);
                } catch (e) { toast(e.message, 'mal'); }
            };

            renderizarPasos();
        },

        modalPdfsIncidencia(inc) {
            if (!inc) return;
            const base = `/api/equipos_moviles/pdf/incidencia/${inc.id}`;
            const cards = [
                { url: `${base}/declaracion_incidente`, tit: 'Declaración de Incidente – Celular', sub: 'Formato oficial del colaborador y supervisor' },
                { url: `${base}/ficha_soporte`, tit: 'Ficha Técnica – Soporte Técnico', sub: 'Recepción, reparación, costo S/, conformidad + fotos' },
                { url: `${base}/ficha_perdida_robo`, tit: 'Ficha Técnica – Pérdida o Robo', sub: 'Denuncia policial + Bloqueo línea e IMEI' },
                { url: `${base}/ficha_intervencion`, tit: 'Ficha Técnica – Intervención No Autorizada', sub: 'Observaciones, impactos, riesgos y recomendaciones' },
            ];
            const html = `
                <div style="font-size:.83rem;color:#475569">Genera las fichas técnicas oficiales de <b>Consorcio ECMAN - RADIAN</b> para <b>${esc(inc.codigo_incidencia)}</b> (${esc(inc.colaborador)}):</div>
                <div class="em-pdf-grid">
                    ${cards.map(c => `<a class="em-pdf-card" href="${c.url}" target="_blank" rel="noopener"><i class="fas fa-file-pdf"></i><div><b>${esc(c.tit)}</b><span>${esc(c.sub)}</span></div></a>`).join('')}
                </div>
            `;
            abrirModal(`Fichas Técnicas PDF — ${esc(inc.codigo_incidencia)}`, 'fa-file-pdf', html);
        },

        modalResolverDescuento(inc) {
            if (!inc) return;
            const html = `
                <div class="em-alert-banner amber">
                    <i class="fas fa-link"></i>
                    <div><b>Sincronización automática con Gestión de Empleados:</b><br>
                    Al aprobar "Enviar a Planilla" o "Marcar Descontado", el sistema registrará automáticamente el descuento en la ficha del empleado <b>${esc(inc.colaborador)}</b> (tabla <code>descuentos</code>).</div>
                </div>
                <div class="em-grid-2">
                    <div class="em-campo"><label>Resolución RRHH / Administración *</label>
                        <select class="em-sel" id="m-rd-acc">
                            <option value="EN_PLANILLA" ${inc.estado_descuento === 'EN_PLANILLA' ? 'selected' : ''}>Aprobar y Enviar a Descuento en Planilla</option>
                            <option value="DESCONTADO" ${inc.estado_descuento === 'DESCONTADO' ? 'selected' : ''}>Marcar como Ya Descontado</option>
                            <option value="EXONERADO" ${inc.estado_descuento === 'EXONERADO' ? 'selected' : ''}>Exonerar (Sin Descuento)</option>
                        </select>
                    </div>
                    <div class="em-campo"><label>Monto a Descontar (S/)</label><input type="number" step="0.01" class="em-inp" id="m-rd-mon" value="${esc(inc.monto_descuento ?? inc.soporte_costo ?? '')}"></div>
                    <div class="em-campo"><label>Número de Cuotas</label><input type="number" min="1" class="em-inp" id="m-rd-cuo" value="${esc(inc.cuotas_descuento || 1)}"></div>
                    <div class="em-campo"><label>Medida Disciplinaria (RIT)</label>
                        <select class="em-sel" id="m-rd-med">
                            ${['NINGUNA', 'LLAMADA_ATENCION_VERBAL', 'AMONESTACION_ESCRITA', 'MEMORANDUM', 'SUSPENSION', 'OTRO'].map(m => `<option value="${m}" ${inc.medida_disciplinaria === m ? 'selected' : ''}>${m.replace(/_/g, ' ')}</option>`).join('')}
                        </select>
                    </div>
                    <div class="em-campo em-span-2"><label>Observación de RRHH / Administración</label><textarea class="em-ta" id="m-rd-obs">${esc(inc.observacion_rrhh || '')}</textarea></div>
                    <label style="font-size:.82rem;font-weight:600"><input type="checkbox" id="m-rd-cer" checked> Cerrar expediente de incidencia (Paso 7 completado)</label>
                </div>
            `;
            const { bg, cerrar } = abrirModal(
                `Resolución de Descuento — ${esc(inc.codigo_incidencia)}`, 'fa-gavel', html,
                `<button type="button" class="em-btn em-m-close">Cancelar</button><button type="button" class="em-btn em-btn-ok" id="m-rd-ok"><i class="fas fa-check"></i> Aplicar Resolución</button>`
            );
            bg.querySelector('#m-rd-ok').onclick = async () => {
                try {
                    const r = await api(`/api/equipos_moviles/incidencias/${inc.id}/aplicar_descuento`, {
                        method: 'POST', headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({
                            accion: bg.querySelector('#m-rd-acc').value,
                            monto_descuento: bg.querySelector('#m-rd-mon').value,
                            cuotas_descuento: bg.querySelector('#m-rd-cuo').value,
                            medida_disciplinaria: bg.querySelector('#m-rd-med').value,
                            observacion_rrhh: bg.querySelector('#m-rd-obs').value,
                            cerrar_incidencia: bg.querySelector('#m-rd-cer').checked,
                        }),
                    });
                    toast(r.registrado_en_empleados ? 'Descuento aprobado y registrado en el legajo del empleado' : 'Resolución aplicada correctamente', 'ok');
                    cerrar();
                    this.cargarTab(this.tab);
                } catch (e) { toast(e.message, 'mal'); }
            };
        },

        async modalDocumentos(filtro) {
            const qs = new URLSearchParams();
            Object.entries(filtro || {}).forEach(([k, v]) => { if (v) qs.set(k, v); });
            const cargar = async (wrap) => {
                const d = await api(`/api/equipos_moviles/documentos?${qs.toString()}`);
                const docs = d.documentos || [];
                wrap.innerHTML = docs.length ? docs.map(doc => `
                    <div class="em-emp-card">
                        <div>
                            <b>${esc(doc.tipo_documento.replace(/_/g, ' '))}</b> — ${esc(doc.nombre_original)}
                            <span class="em-sub">${esc(doc.descripcion || '')} · Subido por ${esc(doc.subido_por)} (${esc(doc.creado_en)})</span>
                        </div>
                        <div class="em-acc-row">
                            <a href="${esc(doc.url)}" target="_blank" rel="noopener" class="em-btn em-btn-sm em-btn-prim"><i class="fas fa-eye"></i> Ver</a>
                            ${this.puedeGestionar() ? `<button type="button" class="em-btn em-btn-sm em-btn-bad em-doc-del" data-id="${doc.id}"><i class="fas fa-trash"></i></button>` : ''}
                        </div>
                    </div>
                `).join('') : '<div class="em-vacio" style="padding:18px"><i class="fas fa-folder-open"></i><b>Sin documentos adjuntos todavía</b></div>';
                wrap.querySelectorAll('.em-doc-del').forEach(b => b.onclick = async () => {
                    if (!confirm('¿Eliminar este documento adjunto?')) return;
                    await api(`/api/equipos_moviles/documentos/${b.dataset.id}`, { method: 'DELETE' });
                    toast('Documento eliminado', 'ok');
                    cargar(wrap);
                });
            };

            const html = `
                ${this.puedeGestionar() ? `
                    <div class="em-sec-tit"><i class="fas fa-cloud-arrow-up"></i> Subir Acta Firmada, Denuncia Policial o Foto de Daño (PDF / JPG / PNG)</div>
                    <div class="em-grid-3">
                        <div class="em-campo"><label>Tipo de Documento</label>
                            <select class="em-sel" id="m-doc-tipo">
                                ${TIPOS_DOC_ADJ.map(([k, v]) => `<option value="${k}">${v}</option>`).join('')}
                            </select>
                        </div>
                        <div class="em-campo"><label>Archivo (máx. 12 MB)</label><input type="file" class="em-inp" id="m-doc-file" accept=".pdf,.jpg,.jpeg,.png,.webp" style="padding-top:6px"></div>
                        <div class="em-campo"><label>Descripción breve</label><input class="em-inp" id="m-doc-desc" placeholder="Ej: Foto pantalla rota / Denuncia..."></div>
                    </div>
                    <div><button type="button" class="em-btn em-btn-prim" id="m-doc-up"><i class="fas fa-upload"></i> Subir Archivo</button></div>
                ` : ''}
                <div class="em-sec-tit"><i class="fas fa-folder-tree"></i> Expediente Documental Adjunto</div>
                <div id="m-doc-lista" style="display:flex;flex-direction:column;gap:8px"></div>
            `;
            const { bg } = abrirModal('Documentos y Evidencias Adjuntas', 'fa-paperclip', html, '<button type="button" class="em-btn em-m-close">Cerrar</button>', true);
            const listaEl = bg.querySelector('#m-doc-lista');
            await cargar(listaEl);

            const bUp = bg.querySelector('#m-doc-up');
            if (bUp) bUp.onclick = async () => {
                const file = bg.querySelector('#m-doc-file').files[0];
                if (!file) return toast('Seleccione un archivo primero', 'mal');
                const fd = new FormData();
                fd.append('archivo', file);
                fd.append('tipo_documento', bg.querySelector('#m-doc-tipo').value);
                fd.append('descripcion', bg.querySelector('#m-doc-desc').value);
                Object.entries(filtro || {}).forEach(([k, v]) => { if (v) fd.append(k, v); });
                bUp.disabled = true;
                try {
                    await api('/api/equipos_moviles/documentos/subir', { method: 'POST', body: fd });
                    toast('Documento subido al expediente', 'ok');
                    bg.querySelector('#m-doc-file').value = '';
                    bg.querySelector('#m-doc-desc').value = '';
                    await cargar(listaEl);
                    this.cargarTab(this.tab);
                } catch (e) { toast(e.message, 'mal'); }
                bUp.disabled = false;
            };
        },

        async modalHistorialEquipo(eqId) {
            const d = await api(`/api/equipos_moviles/equipos/${eqId}/historial`);
            const eq = d.equipo;
            const html = `
                <div class="em-emp-resumen">
                    <div class="em-emp-tile"><span>Equipo</span><b>${esc(eq.marca_modelo)}</b></div>
                    <div class="em-emp-tile"><span>IMEI / Serie</span><b class="em-mono">${esc(eq.imei1 || eq.numero_serie || '—')}</b></div>
                    <div class="em-emp-tile"><span>Estado Actual</span><b>${esc(eq.estado)}</b></div>
                    <div class="em-emp-tile"><span>Línea / Correos</span><b>${esc(eq.linea_numero || 'Sin línea')}</b>${(eq.correos_activos && eq.correos_activos.length) ? `<span style="color:#0369a1;font-weight:600">${eq.correos_activos.map(c => esc(c.correo)).join(', ')}</span>` : ''}</div>
                </div>
                ${(d.movimientos_recursos || []).length ? `
                    <div class="em-sec-tit"><i class="fas fa-sim-card"></i> Movimientos de Líneas y Correos en este Equipo</div>
                    <div class="em-timeline">
                        ${d.movimientos_recursos.map(m => `
                            <div class="em-tl-item" style="border-left-color:${m.direccion === 'INGRESÓ' ? '#0891b2' : '#94a3b8'}">
                                <b><i class="fas ${m.tipo_recurso === 'CORREO' ? 'fa-envelope' : 'fa-sim-card'}" style="color:#0891b2"></i> ${esc(m.recurso_label)}</b>
                                <span class="em-badge ${m.direccion === 'INGRESÓ' ? 'em-b-ok' : 'em-b-amber'}">${esc(m.direccion)} (${esc(m.accion)})</span>
                                <span class="em-sub">${fmtFecha(m.fecha)} ${m.motivo ? '· ' + esc(m.motivo) : ''} ${m.usuario ? '· Reg: ' + esc(m.usuario) : ''}</span>
                            </div>
                        `).join('')}
                    </div>
                ` : ''}
                <div class="em-sec-tit"><i class="fas fa-users"></i> Historial de Titulares y Movimientos</div>
                <div class="em-timeline">
                    ${(d.asignaciones || []).length ? d.asignaciones.map(a => `
                        <div class="em-tl-item">
                            <b>${esc(a.codigo_acta)} (${esc(a.tipo_movimiento)})</b> · ${esc(a.colaborador)} (${esc(a.dni)})
                            <span class="em-sub">Entrega: ${fmtFecha(a.fecha_entrega)} ${a.fecha_devolucion ? '· Devolución: ' + fmtFecha(a.fecha_devolucion) : '· VIGENTE'} · Estado: ${esc(a.estado)} ${a.linea_numero ? '· Línea: ' + esc(a.linea_numero) : ''}</span>
                            ${a.condicion_devolucion ? `<span class="em-sub">Condición devolución: <b>${esc(a.condicion_devolucion)}</b></span>` : ''}
                        </div>
                    `).join('') : '<span class="em-sub">Sin asignaciones registradas.</span>'}
                </div>
                <div class="em-sec-tit"><i class="fas fa-triangle-exclamation"></i> Historial de Incidencias, Reparaciones y Descuentos</div>
                <div class="em-timeline">
                    ${(d.incidencias || []).length ? d.incidencias.map(i => `
                        <div class="em-tl-item inc">
                            <b>${esc(i.codigo_incidencia)}</b> · ${badge(TIPOS_INC, i.tipo)} · ${esc(i.colaborador)}
                            <span class="em-sub">Fecha: ${fmtFecha(i.fecha_incidente)} · Paso ${i.paso_actual}/7 · Costo rep.: ${fmtSoles(i.soporte_costo)} · Descuento: ${fmtSoles(i.monto_descuento)} (${esc(i.estado_descuento)})</span>
                            ${i.descripcion_hechos ? `<span class="em-sub">${esc(i.descripcion_hechos)}</span>` : ''}
                        </div>
                    `).join('') : '<span class="em-sub">Sin incidencias registradas.</span>'}
                </div>
                ${(d.documentos || []).length ? `
                    <div class="em-sec-tit"><i class="fas fa-paperclip"></i> Documentos del Equipo</div>
                    <div style="display:flex;flex-direction:column;gap:6px">
                        ${d.documentos.map(doc => `<a href="${esc(doc.url)}" target="_blank" rel="noopener" class="em-emp-card" style="text-decoration:none;color:inherit"><span><b>${esc(doc.tipo_documento.replace(/_/g, ' '))}</b> — ${esc(doc.nombre_original)}</span><i class="fas fa-arrow-up-right-from-square" style="color:#2563eb"></i></a>`).join('')}
                    </div>
                ` : ''}
            `;
            abrirModal(`Trazabilidad 360° — ${esc(eq.codigo_interno)}`, 'fa-clock-rotate-left', html, '<button type="button" class="em-btn em-m-close">Cerrar</button>', true);
        },

        modalLinea(lin) {
            const l = lin || {};
            const html = `
                <div class="em-grid-2">
                    <div class="em-campo"><label>Número Celular (9 dígitos) *</label><input class="em-inp" id="m-l-num" value="${esc(l.numero || '')}" placeholder="908946..."></div>
                    <div class="em-campo"><label>Operador</label>
                        <select class="em-sel" id="m-l-op">
                            ${['ENTEL', 'CLARO', 'MOVISTAR', 'BITEL', 'OTRO'].map(x => `<option value="${x}" ${(l.operador || 'ENTEL') === x ? 'selected' : ''}>${x}</option>`).join('')}
                        </select>
                    </div>
                    <div class="em-campo"><label>ICCID (Chip SIM - 20 dígitos)</label><input class="em-inp" id="m-l-icc" value="${esc(l.iccid || '')}" placeholder="89511710..."></div>
                    <div class="em-campo"><label>Estado</label>
                        <select class="em-sel" id="m-l-est">
                            ${['DISPONIBLE', 'ASIGNADA', 'BLOQUEADA', 'SUSPENDIDA', 'DE_BAJA'].map(x => `<option value="${x}" ${(l.estado || 'DISPONIBLE') === x ? 'selected' : ''}>${x}</option>`).join('')}
                        </select>
                    </div>
                    <div class="em-campo"><label>Correo Corporativo Asociado</label><input class="em-inp" id="m-l-cor" value="${esc(l.correo_corporativo || '')}" placeholder="sistemas.radian...@gmail.com"></div>
                    <div class="em-campo"><label>Plan</label><input class="em-inp" id="m-l-pln" value="${esc(l.plan || '')}" placeholder="Ej: Corporativo Ilimitado"></div>
                    <div class="em-campo em-span-2"><label>Observaciones (no guardar contraseñas en texto plano)</label><textarea class="em-ta" id="m-l-obs">${esc(l.observaciones || '')}</textarea></div>
                </div>
            `;
            const { bg, cerrar } = abrirModal(
                lin ? `Editar Línea ${esc(lin.numero)}` : 'Registrar Nueva Línea / Chip', 'fa-sim-card', html,
                `<button type="button" class="em-btn em-m-close">Cancelar</button><button type="button" class="em-btn em-btn-prim" id="m-l-save"><i class="fas fa-save"></i> Guardar</button>`
            );
            bg.querySelector('#m-l-save').onclick = async () => {
                const payload = {
                    numero: bg.querySelector('#m-l-num').value,
                    operador: bg.querySelector('#m-l-op').value,
                    iccid: bg.querySelector('#m-l-icc').value,
                    estado: bg.querySelector('#m-l-est').value,
                    correo_corporativo: bg.querySelector('#m-l-cor').value,
                    plan: bg.querySelector('#m-l-pln').value,
                    observaciones: bg.querySelector('#m-l-obs').value,
                };
                try {
                    if (lin) await api(`/api/equipos_moviles/lineas/${lin.id}`, { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) });
                    else await api('/api/equipos_moviles/lineas', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) });
                    toast('Línea guardada', 'ok');
                    cerrar();
                    this.cargarTab('lineas');
                } catch (e) { toast(e.message, 'mal'); }
            };
        },

        async modalMoverLinea(lin) {
            if (!lin) return;
            const eqResp = await api('/api/equipos_moviles/equipos?tipo=CELULAR');
            const cels = (eqResp.equipos || []).filter(e => e.asignacion_activa_id && e.id !== lin.equipo_id);
            const html = `
                <div class="em-alert-banner amber">
                    <i class="fas fa-sim-card"></i>
                    <div>
                        <b>Línea ${esc(lin.numero)} (${esc(lin.operador)})</b><br>
                        Ubicación actual: <b>${lin.equipo ? esc((lin.equipo_codigo ? lin.equipo_codigo + ' · ' : '') + lin.equipo + (lin.titular ? ' — ' + lin.titular : '')) : 'Sin celular asignado (' + esc(lin.estado) + ')'}</b>
                    </div>
                </div>
                <div class="em-grid-2">
                    <div class="em-campo em-span-2">
                        <label>Acción a realizar *</label>
                        <select class="em-sel" id="m-ml-acc">
                            <option value="MOVER_A_EQUIPO">Trasladar chip/línea a otro celular activo</option>
                            <option value="LIBERAR">Retirar chip del celular y dejar línea Disponible</option>
                            <option value="BLOQUEAR">Bloquear línea (por robo / pérdida)</option>
                        </select>
                    </div>
                    <div class="em-campo em-span-2" id="m-ml-dest-wrap">
                        <label>Celular Destino (con titular activo) *</label>
                        <select class="em-sel" id="m-ml-dest">
                            <option value="">-- Buscar y seleccionar celular destino --</option>
                            ${cels.map(e => `<option value="${e.id}">${esc(e.codigo_interno)} · ${esc(e.marca_modelo)} (${esc(e.imei1 || e.numero_serie || '')}) — ${esc(e.titular || 'Sin titular')}${e.linea_numero ? ' [hoy tiene ' + esc(e.linea_numero) + ']' : ''}</option>`).join('')}
                        </select>
                    </div>
                    <div class="em-campo"><label>Fecha del Movimiento</label><input type="date" class="em-inp" id="m-ml-fec" value="${hoyIso()}"></div>
                    <div class="em-campo"><label>Motivo</label><input class="em-inp" id="m-ml-mot" value="Traslado por reparación / cambio de equipo" placeholder="Ej: Celular ingresó por ruptura de pantalla"></div>
                </div>
            `;
            const { bg, cerrar } = abrirModal(
                `Mover Línea ${esc(lin.numero)}`, 'fa-right-left', html,
                `<button type="button" class="em-btn em-m-close">Cancelar</button><button type="button" class="em-btn em-btn-prim" id="m-ml-ok"><i class="fas fa-check"></i> Aplicar Movimiento</button>`
            );
            const selAcc = bg.querySelector('#m-ml-acc');
            const destWrap = bg.querySelector('#m-ml-dest-wrap');
            const toggleDest = () => { destWrap.style.display = selAcc.value === 'MOVER_A_EQUIPO' ? 'flex' : 'none'; };
            selAcc.onchange = toggleDest;
            toggleDest();

            bg.querySelector('#m-ml-ok').onclick = async () => {
                const accion = selAcc.value;
                const eqDest = bg.querySelector('#m-ml-dest').value;
                if (accion === 'MOVER_A_EQUIPO' && !eqDest) return toast('Seleccione el celular destino', 'mal');
                try {
                    await api(`/api/equipos_moviles/lineas/${lin.id}/mover`, {
                        method: 'POST', headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({
                            accion,
                            equipo_destino_id: eqDest ? Number(eqDest) : null,
                            fecha_movimiento: bg.querySelector('#m-ml-fec').value,
                            motivo: bg.querySelector('#m-ml-mot').value,
                        }),
                    });
                    toast('Movimiento de línea registrado en el historial', 'ok');
                    cerrar();
                    this.cargarTab(this.tab);
                } catch (e) { toast(e.message, 'mal'); }
            };
        },

        async modalCorreo(cor) {
            const c = cor || {};
            let cels = [];
            if (!cor) {
                const eqResp = await api('/api/equipos_moviles/equipos?tipo=CELULAR');
                cels = eqResp.equipos || [];
            }
            const html = `
                <div class="em-grid-2">
                    <div class="em-campo em-span-2"><label>Correo Corporativo *</label><input class="em-inp" id="m-c-mail" value="${esc(c.correo || '')}" placeholder="sistemas.radian...@gmail.com"></div>
                    ${!cor ? `
                        <div class="em-campo em-span-2">
                            <label>Celular donde está abierto actualmente (opcional)</label>
                            <select class="em-sel" id="m-c-eq">
                                <option value="">-- Sin asignar a celular todavía (Disponible) --</option>
                                ${cels.map(e => `<option value="${e.id}">${esc(e.codigo_interno)} · ${esc(e.marca_modelo)} (${esc(e.imei1 || e.numero_serie || '')}) ${e.titular ? '— ' + esc(e.titular) : '[' + esc(e.estado) + ']'}</option>`).join('')}
                            </select>
                        </div>
                    ` : `
                        <div class="em-campo em-span-2">
                            <label>Estado</label>
                            <select class="em-sel" id="m-c-est">
                                ${['EN_USO', 'DISPONIBLE', 'BLOQUEADO', 'DE_BAJA'].map(x => `<option value="${x}" ${(c.estado || 'DISPONIBLE') === x ? 'selected' : ''}>${x.replace(/_/g, ' ')}</option>`).join('')}
                            </select>
                        </div>
                    `}
                    <div class="em-campo em-span-2"><label>Observaciones (no guardar contraseñas en texto plano)</label><textarea class="em-ta" id="m-c-obs">${esc(c.observaciones || '')}</textarea></div>
                </div>
            `;
            const { bg, cerrar } = abrirModal(
                cor ? `Editar Correo ${esc(cor.correo)}` : 'Registrar Correo Corporativo', 'fa-envelope', html,
                `<button type="button" class="em-btn em-m-close">Cancelar</button><button type="button" class="em-btn em-btn-prim" id="m-c-save"><i class="fas fa-save"></i> Guardar</button>`
            );
            bg.querySelector('#m-c-save').onclick = async () => {
                const payload = {
                    correo: bg.querySelector('#m-c-mail').value,
                    observaciones: bg.querySelector('#m-c-obs').value,
                };
                if (!cor) payload.equipo_id = bg.querySelector('#m-c-eq').value || null;
                else payload.estado = bg.querySelector('#m-c-est').value;
                try {
                    if (cor) await api(`/api/equipos_moviles/correos/${cor.id}`, { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) });
                    else await api('/api/equipos_moviles/correos', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) });
                    toast('Correo corporativo guardado', 'ok');
                    cerrar();
                    this.subTabLin = 'correos';
                    this.cargarTab('lineas');
                } catch (e) { toast(e.message, 'mal'); }
            };
        },

        async modalMoverCorreo(cor) {
            if (!cor) return;
            const eqResp = await api('/api/equipos_moviles/equipos?tipo=CELULAR');
            const cels = (eqResp.equipos || []).filter(e => e.id !== cor.equipo_id && !['ROBADO', 'PERDIDO', 'DE_BAJA'].includes(e.estado));
            const html = `
                <div class="em-alert-banner amber">
                    <i class="fas fa-envelope-open-text"></i>
                    <div>
                        <b>${esc(cor.correo)}</b><br>
                        Celular actual: <b>${cor.equipo ? esc((cor.equipo_codigo ? cor.equipo_codigo + ' · ' : '') + cor.equipo + (cor.titular ? ' — ' + cor.titular : '')) : 'Sin sesión activa (' + esc(cor.estado) + ')'}</b>
                    </div>
                </div>
                <div class="em-grid-2">
                    <div class="em-campo em-span-2">
                        <label>Acción a realizar *</label>
                        <select class="em-sel" id="m-mc-acc">
                            <option value="MOVER_A_EQUIPO">Cerrar en celular anterior e ingresar en nuevo celular</option>
                            <option value="CERRAR_SESION">Cerrar sesión y dejar correo Disponible</option>
                            <option value="BLOQUEAR">Bloquear / suspender correo</option>
                        </select>
                    </div>
                    <div class="em-campo em-span-2" id="m-mc-dest-wrap">
                        <label>Celular Destino donde ingresa el correo *</label>
                        <select class="em-sel" id="m-mc-dest">
                            <option value="">-- Buscar y seleccionar celular destino --</option>
                            ${cels.map(e => `<option value="${e.id}">${esc(e.codigo_interno)} · ${esc(e.marca_modelo)} (${esc(e.imei1 || e.numero_serie || '')}) — ${esc(e.titular || e.estado)}</option>`).join('')}
                        </select>
                    </div>
                    <div class="em-campo"><label>Fecha del Cambio</label><input type="date" class="em-inp" id="m-mc-fec" value="${hoyIso()}"></div>
                    <div class="em-campo"><label>Motivo</label><input class="em-inp" id="m-mc-mot" value="Cambio de equipo / traslado de sesión" placeholder="Ej: Ingresó a celular temporal mientras se repara"></div>
                </div>
            `;
            const { bg, cerrar } = abrirModal(
                `Mover Correo Corporativo`, 'fa-envelope', html,
                `<button type="button" class="em-btn em-m-close">Cancelar</button><button type="button" class="em-btn em-btn-prim" id="m-mc-ok"><i class="fas fa-check"></i> Aplicar Cambio</button>`
            );
            const selAcc = bg.querySelector('#m-mc-acc');
            const destWrap = bg.querySelector('#m-mc-dest-wrap');
            const toggleDest = () => { destWrap.style.display = selAcc.value === 'MOVER_A_EQUIPO' ? 'flex' : 'none'; };
            selAcc.onchange = toggleDest;
            toggleDest();

            bg.querySelector('#m-mc-ok').onclick = async () => {
                const accion = selAcc.value;
                const eqDest = bg.querySelector('#m-mc-dest').value;
                if (accion === 'MOVER_A_EQUIPO' && !eqDest) return toast('Seleccione el celular destino', 'mal');
                try {
                    await api(`/api/equipos_moviles/correos/${cor.id}/mover`, {
                        method: 'POST', headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({
                            accion,
                            equipo_destino_id: eqDest ? Number(eqDest) : null,
                            fecha_movimiento: bg.querySelector('#m-mc-fec').value,
                            motivo: bg.querySelector('#m-mc-mot').value,
                        }),
                    });
                    toast('Cambio de celular del correo registrado en el historial', 'ok');
                    cerrar();
                    this.cargarTab(this.tab);
                } catch (e) { toast(e.message, 'mal'); }
            };
        },

        async modalHistorialRecurso(tipo, id) {
            const url = tipo === 'CORREO'
                ? `/api/equipos_moviles/correos/${id}/historial`
                : `/api/equipos_moviles/lineas/${id}/historial`;
            const d = await api(url);
            const rec = d.recurso || {};
            const movs = d.movimientos || [];
            const asigs = d.asignaciones || [];
            const html = `
                <div class="em-emp-resumen">
                    <div class="em-emp-tile"><span>${tipo === 'CORREO' ? 'Correo Corporativo' : 'Línea Móvil'}</span><b>${esc(rec.titulo || '')}</b></div>
                    <div class="em-emp-tile"><span>Detalle</span><b>${esc(rec.subtitulo || '—')}</b></div>
                    <div class="em-emp-tile"><span>Estado</span><b>${esc(rec.estado || '—')}</b></div>
                    <div class="em-emp-tile"><span>Movimientos</span><b style="color:#0891b2">${movs.length}</b></div>
                </div>
                <div class="em-sec-tit"><i class="fas fa-timeline"></i> Trazabilidad de Celulares (del más reciente al más antiguo)</div>
                <div class="em-timeline">
                    ${movs.length ? movs.map(m => `
                        <div class="em-tl-item" style="border-left-color:${m.accion === 'BLOQUEADO' ? '#ef4444' : (m.accion === 'TRASLADO' ? '#2563eb' : '#0891b2')}">
                            <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap">
                                <b><span class="em-badge ${m.accion === 'BLOQUEADO' ? 'em-b-red' : 'em-b-blue'}">${esc(m.accion.replace(/_/g, ' '))}</span> · ${fmtFecha(m.fecha)}</b>
                                <span class="em-sub" style="margin:0">${esc(m.usuario || '')}</span>
                            </div>
                            ${m.equipo_origen ? `<span class="em-sub"><b>Salió de:</b> ${esc(m.equipo_origen)} ${m.titular_origen ? '— ' + esc(m.titular_origen) : ''}</span>` : ''}
                            ${m.equipo_destino ? `<span class="em-sub" style="color:#0e7490"><b>Ingresó a:</b> ${esc(m.equipo_destino)} ${m.titular_destino ? '— ' + esc(m.titular_destino) : ''}</span>` : ''}
                            ${m.motivo ? `<span class="em-sub">${esc(m.motivo)}</span>` : ''}
                        </div>
                    `).join('') : '<span class="em-sub">Aún no se registran traslados manuales para este recurso.</span>'}
                </div>
                ${asigs.length ? `
                    <div class="em-sec-tit"><i class="fas fa-file-signature"></i> Actas donde estuvo vinculada esta línea</div>
                    <div class="em-timeline">
                        ${asigs.map(a => `
                            <div class="em-tl-item">
                                <b>${esc(a.codigo_acta)}</b> · ${esc(a.equipo)} <span class="em-badge em-b-gray">${esc(a.estado)}</span>
                                <span class="em-sub">${esc(a.titular)} · Entrega: ${fmtFecha(a.fecha_entrega)}${a.fecha_devolucion ? ' · Fin: ' + fmtFecha(a.fecha_devolucion) : ''}</span>
                            </div>
                        `).join('')}
                    </div>
                ` : ''}
            `;
            abrirModal(`Historial — ${esc(rec.titulo || tipo)}`, 'fa-clock-rotate-left', html, '<button type="button" class="em-btn em-m-close">Cerrar</button>', true);
        },

        async modalHistorialTitular(asig) {
            if (!asig) return;
            const qs = new URLSearchParams();
            if (asig.empleado_id) qs.set('empleado_id', asig.empleado_id);
            else if (asig.dni) qs.set('dni', asig.dni);
            else qs.set('nombre', asig.colaborador || '');

            const d = await api(`/api/equipos_moviles/historial_titular?${qs.toString()}`);
            const tit = d.titular || {};
            const incs = d.incidencias || [];
            const DEST_INC_OPT = [
                ['ROBADO', 'Robado'],
                ['PERDIDO', 'Perdido / Extraviado'],
                ['EN_SOPORTE', 'En Soporte Técnico'],
                ['DE_BAJA', 'De Baja'],
            ];
            const DEST_INC_SET = new Set(DEST_INC_OPT.map(x => x[0]));
            let items = (d.asignaciones || []).map(x => {
                const destIni = DEST_INC_SET.has(x.equipo_estado) ? x.equipo_estado : 'ROBADO';
                return Object.assign({}, x, {
                    documentos: (x.documentos || []).slice(),
                    equipo_estado_destino: destIni,
                });
            });
            const puedeEdit = this.puedeGestionar();
            let filtroTipo = 'TODOS';
            let hayCambios = false;
            let upAbiertoId = null;
            let dragSrcId = null;

            const EST_OPT = [
                ['ACTIVA', 'Equipo Actual (Activa)'],
                ['CAMBIADA', 'Cambiada'],
                ['DEVUELTA', 'Devuelta'],
                ['EN_VACACIONES', 'Custodia Vacaciones'],
                ['CERRADA_INCIDENTE', 'Cerrada x Incidente'],
            ];

            const EST_BADGE = {
                ACTIVA: { txt: 'EQUIPO ACTUAL', cls: 'em-b-ok', card: 'is-activa' },
                CAMBIADA: { txt: 'CAMBIADA', cls: 'em-b-blue', card: 'is-cambiada' },
                DEVUELTA: { txt: 'DEVUELTA', cls: 'em-b-gray', card: '' },
                EN_VACACIONES: { txt: 'VACACIONES', cls: 'em-b-purple', card: 'is-vacaciones' },
                CERRADA_INCIDENTE: { txt: 'CERRADA x INCIDENTE', cls: 'em-b-red', card: 'is-incidente' },
            };

            const totalCel = items.filter(x => x.equipo_tipo === 'CELULAR').length;
            const totalPb = items.filter(x => x.equipo_tipo === 'CARGADOR_PORTATIL').length;

            const html = `
                <div class="em-emp-resumen">
                    <div class="em-emp-tile"><span>Colaborador</span><b>${esc(tit.nombre || asig.colaborador)}</b></div>
                    <div class="em-emp-tile"><span>DNI / Área</span><b>${esc(tit.dni || '—')} · ${esc(tit.area || '—')}</b></div>
                    <div class="em-emp-tile"><span>Equipos en Historial</span><b style="color:#0891b2">${items.length} <small style="font-weight:500;color:#64748b">(${totalCel} cel · ${totalPb} PB)</small></b></div>
                    <div class="em-emp-tile"><span>Incidencias</span><b style="color:${incs.length ? '#dc2626' : '#059669'}">${incs.length}</b></div>
                </div>

                <div class="em-tr-toolbar">
                    <div class="em-tr-hint">
                        <i class="fas fa-arrows-up-down-left-right"></i>
                        <span>${puedeEdit
                            ? 'Arrastra las tarjetas (o usa ↑ ↓) para definir la trazabilidad real del 1ro al actual. Edita fechas y adjunta los PDF físicos firmados.'
                            : 'Línea de tiempo cronológica de equipos entregados y actas escaneadas.'}</span>
                    </div>
                    <div class="em-tr-pills" id="m-ht-pills">
                        <button type="button" class="em-tr-pill active" data-f="TODOS">Todos (${items.length})</button>
                        ${totalCel ? `<button type="button" class="em-tr-pill" data-f="CELULAR">Celulares (${totalCel})</button>` : ''}
                        ${totalPb ? `<button type="button" class="em-tr-pill" data-f="CARGADOR_PORTATIL">Power Banks (${totalPb})</button>` : ''}
                    </div>
                </div>

                <div class="em-tr-list" id="m-ht-lista"></div>

                ${incs.length ? `
                    <div class="em-sec-tit"><i class="fas fa-triangle-exclamation"></i> Incidencias / Reparaciones / Descuentos</div>
                    <div class="em-timeline">
                        ${incs.map(i => `
                            <div class="em-tl-item inc">
                                <b>${esc(i.codigo_incidencia)}</b> · ${badge(TIPOS_INC, i.tipo)} · ${badge(ESTADOS_DESC, i.estado_descuento)}
                                <span class="em-sub">${fmtFecha(i.fecha_incidente)} · ${esc(i.descripcion_hechos || '')}</span>
                            </div>
                        `).join('')}
                    </div>
                ` : ''}
            `;

            const ftHtml = `
                <div class="em-tr-ft">
                    <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap">
                        ${puedeEdit ? `
                            <label style="font-size:.76rem;font-weight:600;color:#334155;display:inline-flex;align-items:center;gap:6px;cursor:pointer">
                                <input type="checkbox" id="m-ht-recalc" checked> Enlazar cadena de cambios automáticamente según el orden
                            </label>
                            <span id="m-ht-dirty" class="em-dirty-pill" style="display:none"><i class="fas fa-pen-to-square"></i> Cambios sin guardar</span>
                        ` : '<span></span>'}
                    </div>
                    <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
                        <button type="button" class="em-btn em-m-close">Cerrar</button>
                        ${puedeEdit ? `<button type="button" class="em-btn em-btn-prim" id="m-ht-guardar"><i class="fas fa-floppy-disk"></i> Guardar Trazabilidad</button>` : ''}
                    </div>
                </div>
            `;

            const { bg } = abrirModal(
                `Historial y Trazabilidad — ${esc(tit.nombre || asig.colaborador)}`,
                'fa-timeline', html, ftHtml, true
            );

            const listaEl = bg.querySelector('#m-ht-lista');
            const dirtyEl = bg.querySelector('#m-ht-dirty');
            const btnGuardar = bg.querySelector('#m-ht-guardar');

            const marcarDirty = () => {
                hayCambios = true;
                if (dirtyEl) dirtyEl.style.display = 'inline-flex';
            };

            const visibles = () => filtroTipo === 'TODOS' ? items : items.filter(x => x.equipo_tipo === filtroTipo);

            const tipoDocPorDefecto = (x) => {
                if (x.equipo_tipo === 'CARGADOR_PORTATIL') return 'ACTA_CARGADOR_FIRMADA';
                if (x.estado === 'DEVUELTA') return 'ACTA_DEVOLUCION_FIRMADA';
                if (x.tipo_movimiento === 'CAMBIO') return 'ACTA_CAMBIO_FIRMADA';
                return 'ACTA_ENTREGA_FIRMADA';
            };

            const moverItem = (fromId, toId, despues) => {
                const iFrom = items.findIndex(x => x.id === fromId);
                const iTo = items.findIndex(x => x.id === toId);
                if (iFrom < 0 || iTo < 0 || iFrom === iTo) return;
                const [movido] = items.splice(iFrom, 1);
                let idxDest = items.findIndex(x => x.id === toId);
                if (despues) idxDest += 1;
                items.splice(idxDest, 0, movido);
                marcarDirty();
                pintar();
            };

            const moverPaso = (id, dir) => {
                const vis = visibles();
                const pos = vis.findIndex(x => x.id === id);
                const destPos = pos + dir;
                if (pos < 0 || destPos < 0 || destPos >= vis.length) return;
                moverItem(id, vis[destPos].id, dir > 0);
            };

            const pintar = () => {
                const vis = visibles();
                // Calcular vista previa de cadena por tipo de equipo en base al orden actual
                const prevPorTipo = {};
                const cadenaPrev = {};
                items.forEach(it => {
                    const t = it.equipo_tipo || 'CELULAR';
                    if (prevPorTipo[t] && prevPorTipo[t].equipo_id !== it.equipo_id) {
                        cadenaPrev[it.id] = `${prevPorTipo[t].equipo_marca_modelo} (${prevPorTipo[t].equipo_imei || prevPorTipo[t].equipo_serie || '—'})`;
                    } else {
                        cadenaPrev[it.id] = '';
                    }
                    prevPorTipo[t] = it;
                });

                if (!vis.length) {
                    listaEl.innerHTML = '<div class="em-vacio" style="padding:20px"><i class="fas fa-timeline"></i><b>Sin equipos en esta vista</b></div>';
                    return;
                }

                listaEl.innerHTML = vis.map((x, idx) => {
                    const eb = EST_BADGE[x.estado] || { txt: x.estado, cls: 'em-b-gray', card: '' };
                    const esPb = x.equipo_tipo === 'CARGADOR_PORTATIL';
                    const prevDesc = cadenaPrev[x.id] || '';
                    const docs = x.documentos || [];
                    const upOpen = upAbiertoId === x.id;
                    const defTipoDoc = tipoDocPorDefecto(x);

                    return `
                        <div class="em-tr-card ${eb.card}" data-id="${x.id}" ${puedeEdit ? 'draggable="true"' : ''}>
                            <span class="em-tr-num">${idx + 1}</span>
                            <div class="em-tr-head">
                                <div class="em-tr-head-izq">
                                    ${puedeEdit ? '<span class="em-tr-grip" title="Arrastra para reordenar"><i class="fas fa-grip-vertical"></i></span>' : ''}
                                    <div class="em-tr-tipo-ico ${esPb ? 'pb' : ''}" title="${esc(TIPOS_EQUIPO[x.equipo_tipo] || x.equipo_tipo)}">
                                        <i class="fas ${esPb ? 'fa-battery-full' : 'fa-mobile-screen-button'}"></i>
                                    </div>
                                    <div style="min-width:0;flex:1">
                                        <div class="em-tr-title">
                                            <b>${esc(x.equipo_marca_modelo)}</b>
                                            <span class="em-badge ${eb.cls}">${esc(eb.txt)}</span>
                                            <span class="em-badge em-b-gray">${esc(TIPOS_EQUIPO[x.equipo_tipo] || x.equipo_tipo)}</span>
                                        </div>
                                        <div class="em-sub em-mono">
                                            ${esc(x.codigo_acta)} · IMEI/Serie: <b>${esc(x.equipo_imei || x.equipo_serie || '—')}</b>
                                            ${x.linea_numero ? ` · <i class="fas fa-phone"></i> ${esc(x.linea_numero)}` : ''}
                                        </div>
                                    </div>
                                </div>
                                <div class="em-tr-head-der">
                                    <button type="button" class="em-btn em-btn-sm em-tr-actas" data-id="${x.id}" style="height:26px;font-size:.7rem" title="Generar formatos PDF del sistema">
                                        <i class="fas fa-file-pdf" style="color:#dc2626"></i> Actas
                                    </button>
                                    ${puedeEdit ? `
                                        <button type="button" class="em-tr-move-btn em-tr-up" data-id="${x.id}" ${idx === 0 ? 'disabled' : ''} title="Subir un puesto"><i class="fas fa-arrow-up"></i></button>
                                        <button type="button" class="em-tr-move-btn em-tr-dn" data-id="${x.id}" ${idx === vis.length - 1 ? 'disabled' : ''} title="Bajar un puesto"><i class="fas fa-arrow-down"></i></button>
                                        <button type="button" class="em-tr-move-btn em-tr-del" data-id="${x.id}" title="Eliminar esta tarjeta del historial"><i class="fas fa-trash"></i></button>
                                    ` : ''}
                                </div>
                            </div>

                            ${prevDesc ? `<div class="em-tr-chain"><i class="fas fa-arrow-turn-up"></i> Reemplazó a: <b>${esc(prevDesc)}</b></div>` : ''}

                            ${puedeEdit ? `
                                <div class="em-tr-fields">
                                    <div class="em-campo">
                                        <label>Fecha de Entrega</label>
                                        <input type="date" class="em-inp em-tr-fent" data-id="${x.id}" value="${esc(x.fecha_entrega || '')}">
                                    </div>
                                    <div class="em-campo">
                                        <label>Fecha Cambio / Dev.</label>
                                        <input type="date" class="em-inp em-tr-fdev" data-id="${x.id}" value="${esc(x.fecha_devolucion || '')}" ${x.estado === 'ACTIVA' ? 'disabled title="Limpia cuando es Equipo Actual"' : ''}>
                                    </div>
                                    <div class="em-campo">
                                        <label>Estado</label>
                                        <select class="em-sel em-tr-est" data-id="${x.id}">
                                            ${EST_OPT.map(([k, v]) => `<option value="${k}" ${x.estado === k ? 'selected' : ''}>${v}</option>`).join('')}
                                        </select>
                                    </div>
                                    <div class="em-campo">
                                        <label>Motivo / Detalle</label>
                                        <input type="text" class="em-inp em-tr-mot" data-id="${x.id}" value="${esc(x.motivo || '')}" placeholder="Ej: 1ra Entrega, Cambio por pantalla rota...">
                                    </div>
                                </div>
                            ` : `
                                <div class="em-sub">
                                    <b>Entrega:</b> ${fmtFecha(x.fecha_entrega)}
                                    ${x.fecha_devolucion ? ` · <b>Devolución/Cambio:</b> ${fmtFecha(x.fecha_devolucion)}` : ''}
                                    ${x.motivo ? ` · ${esc(x.motivo)}` : ''}
                                </div>
                            `}

                            ${x.estado === 'CERRADA_INCIDENTE' ? (() => {
                                const incA = x.incidencia_asociada;
                                const destSel = x.equipo_estado_destino || (DEST_INC_SET.has(x.equipo_estado) ? x.equipo_estado : 'ROBADO');
                                const desincronizado = !DEST_INC_SET.has(x.equipo_estado);
                                return `
                                    <div class="em-tr-inc-bar">
                                        <div class="em-tr-inc-izq">
                                            <i class="fas fa-shield-exclamation" style="color:#dc2626"></i>
                                            <label style="font-size:.71rem;font-weight:700;color:#7f1d1d">Estado en Inventario:</label>
                                            ${puedeEdit ? `
                                                <select class="em-sel em-tr-eqdest" data-id="${x.id}" style="height:28px;font-size:.73rem;width:auto;min-width:155px">
                                                    ${DEST_INC_OPT.map(([k, v]) => `<option value="${k}" ${destSel === k ? 'selected' : ''}>${v}</option>`).join('')}
                                                </select>
                                            ` : `<span class="em-badge em-b-red">${esc(x.equipo_estado || destSel)}</span>`}
                                            ${desincronizado && puedeEdit ? '<span style="font-size:.69rem;color:#b45309;font-weight:600">(Guarda para actualizar en Inventario)</span>' : ''}
                                        </div>
                                        <div class="em-tr-inc-der">
                                            ${incA ? `
                                                <span class="em-badge em-b-ok" title="Incidencia vinculada"><i class="fas fa-check-circle"></i> ${esc(incA.codigo_incidencia)} · ${esc((TIPOS_INC[incA.tipo] && TIPOS_INC[incA.tipo].txt) || incA.tipo)} (Paso ${incA.paso_actual}/7)</span>
                                                <button type="button" class="em-btn em-btn-sm em-tr-inc-ver" data-id="${x.id}" style="height:26px;font-size:.7rem"><i class="fas fa-sliders"></i> Gestionar</button>
                                            ` : `
                                                <span class="em-badge em-b-amber"><i class="fas fa-exclamation-circle"></i> Sin ficha de incidencia</span>
                                                ${puedeEdit ? `<button type="button" class="em-btn em-btn-sm em-btn-warn em-tr-inc-crear" data-id="${x.id}" style="height:26px;font-size:.7rem"><i class="fas fa-file-medical"></i> Completar Incidencia</button>` : ''}
                                            `}
                                        </div>
                                    </div>`;
                            })() : ''}

                            <div class="em-tr-docs-bar">
                                <div class="em-tr-docs-list">
                                    <span style="font-size:.7rem;font-weight:700;color:#64748b"><i class="fas fa-paperclip"></i> Evidencia física:</span>
                                    ${docs.length ? docs.map(doc => `
                                        <span class="em-doc-chip" title="${esc(doc.tipo_documento.replace(/_/g, ' '))} — ${esc(doc.nombre_original)}">
                                            <i class="fas ${String(doc.mime_type || '').includes('pdf') ? 'fa-file-pdf' : 'fa-file-image'}"></i>
                                            <a href="${esc(doc.url)}" target="_blank" rel="noopener">${esc(doc.nombre_original)}</a>
                                            ${puedeEdit ? `<button type="button" class="em-doc-chip-x em-tr-doc-del" data-asig="${x.id}" data-doc="${doc.id}" title="Eliminar archivo">&times;</button>` : ''}
                                        </span>
                                    `).join('') : '<span class="em-sub" style="margin:0">Sin PDF adjunto</span>'}
                                </div>
                                ${puedeEdit ? `
                                    <button type="button" class="em-btn em-btn-sm em-tr-up-tog" data-id="${x.id}" style="height:26px;font-size:.71rem;color:#0891b2;border-color:#bae6fd;background:#f0f9ff">
                                        <i class="fas fa-file-arrow-up"></i> ${upOpen ? 'Ocultar' : 'Adjuntar PDF'}
                                    </button>
                                ` : ''}
                            </div>

                            ${upOpen && puedeEdit ? `
                                <div class="em-tr-up-box" data-id="${x.id}">
                                    <select class="em-sel em-tr-up-tipo" style="min-width:185px">
                                        ${TIPOS_DOC_ADJ.map(([k, v]) => `<option value="${k}" ${k === defTipoDoc ? 'selected' : ''}>${v}</option>`).join('')}
                                    </select>
                                    <input type="file" class="em-inp em-tr-up-file" accept=".pdf,.jpg,.jpeg,.png,.webp" style="flex:1;min-width:190px;padding-top:4px">
                                    <input type="text" class="em-inp em-tr-up-desc" placeholder="Nota opcional (ej: Acta firmada)" style="min-width:150px">
                                    <button type="button" class="em-btn em-btn-sm em-btn-prim em-tr-up-go" data-id="${x.id}"><i class="fas fa-upload"></i> Subir</button>
                                </div>
                            ` : ''}
                        </div>
                    `;
                }).join('');

                // Eventos Drag & Drop
                if (puedeEdit) {
                    listaEl.querySelectorAll('.em-tr-card').forEach(card => {
                        const cid = Number(card.dataset.id);
                        card.addEventListener('dragstart', ev => {
                            if (ev.target && ev.target.closest('input, select, textarea, button, a')) {
                                ev.preventDefault();
                                return;
                            }
                            dragSrcId = cid;
                            card.classList.add('is-dragging');
                            try { ev.dataTransfer.effectAllowed = 'move'; ev.dataTransfer.setData('text/plain', String(cid)); } catch (_) {}
                        });
                        card.addEventListener('dragend', () => {
                            dragSrcId = null;
                            listaEl.querySelectorAll('.em-tr-card').forEach(c => c.classList.remove('is-dragging', 'over-top', 'over-bot'));
                        });
                        card.addEventListener('dragover', ev => {
                            if (!dragSrcId || dragSrcId === cid) return;
                            ev.preventDefault();
                            const rect = card.getBoundingClientRect();
                            const mitad = rect.top + rect.height / 2;
                            card.classList.toggle('over-top', ev.clientY < mitad);
                            card.classList.toggle('over-bot', ev.clientY >= mitad);
                        });
                        card.addEventListener('dragleave', () => {
                            card.classList.remove('over-top', 'over-bot');
                        });
                        card.addEventListener('drop', ev => {
                            ev.preventDefault();
                            const rect = card.getBoundingClientRect();
                            const despues = ev.clientY >= (rect.top + rect.height / 2);
                            const origen = dragSrcId;
                            dragSrcId = null;
                            card.classList.remove('over-top', 'over-bot');
                            if (origen && origen !== cid) moverItem(origen, cid, despues);
                        });
                    });

                    listaEl.querySelectorAll('.em-tr-up').forEach(b => b.onclick = () => moverPaso(Number(b.dataset.id), -1));
                    listaEl.querySelectorAll('.em-tr-dn').forEach(b => b.onclick = () => moverPaso(Number(b.dataset.id), 1));
                    listaEl.querySelectorAll('.em-tr-del').forEach(b => {
                        b.onclick = async () => {
                            const id = Number(b.dataset.id);
                            const it = items.find(x => x.id === id);
                            if (!it) return;
                            const msg = `¿Eliminar la tarjeta "${it.equipo_marca_modelo}" (${it.codigo_acta}) del historial?\n\nSi estaba activa, el equipo y la línea quedarán disponibles en inventario.`;
                            if (!confirm(msg)) return;
                            b.disabled = true;
                            try {
                                await api(`/api/equipos_moviles/asignaciones/${id}`, { method: 'DELETE' });
                                items = items.filter(x => x.id !== id);
                                const cCel = items.filter(x => x.equipo_tipo === 'CELULAR').length;
                                const cPb = items.filter(x => x.equipo_tipo === 'CARGADOR_PORTATIL').length;
                                const pills = bg.querySelector('#m-ht-pills');
                                if (pills) {
                                    pills.innerHTML = `
                                        <button type="button" class="em-tr-pill ${filtroTipo === 'TODOS' ? 'active' : ''}" data-f="TODOS">Todos (${items.length})</button>
                                        ${cCel ? `<button type="button" class="em-tr-pill ${filtroTipo === 'CELULAR' ? 'active' : ''}" data-f="CELULAR">Celulares (${cCel})</button>` : ''}
                                        ${cPb ? `<button type="button" class="em-tr-pill ${filtroTipo === 'CARGADOR_PORTATIL' ? 'active' : ''}" data-f="CARGADOR_PORTATIL">Power Banks (${cPb})</button>` : ''}
                                    `;
                                    pills.querySelectorAll('.em-tr-pill').forEach(btn => {
                                        btn.onclick = () => {
                                            filtroTipo = btn.dataset.f;
                                            pills.querySelectorAll('.em-tr-pill').forEach(p => p.classList.toggle('active', p === btn));
                                            pintar();
                                        };
                                    });
                                }
                                toast('Tarjeta eliminada del historial', 'ok');
                                pintar();
                                this.cargarTab(this.tab);
                            } catch (e) {
                                toast(e.message, 'mal');
                                b.disabled = false;
                            }
                        };
                    });

                    listaEl.querySelectorAll('.em-tr-fent').forEach(inp => {
                        inp.onchange = () => {
                            const it = items.find(x => x.id === Number(inp.dataset.id));
                            if (it) { it.fecha_entrega = inp.value; marcarDirty(); }
                        };
                    });
                    listaEl.querySelectorAll('.em-tr-fdev').forEach(inp => {
                        inp.onchange = () => {
                            const it = items.find(x => x.id === Number(inp.dataset.id));
                            if (it) { it.fecha_devolucion = inp.value; marcarDirty(); }
                        };
                    });
                    listaEl.querySelectorAll('.em-tr-est').forEach(sel => {
                        sel.onchange = () => {
                            const it = items.find(x => x.id === Number(sel.dataset.id));
                            if (!it) return;
                            it.estado = sel.value;
                            if (it.estado === 'ACTIVA') it.fecha_devolucion = '';
                            if (it.estado === 'CERRADA_INCIDENTE' && !DEST_INC_SET.has(it.equipo_estado_destino)) {
                                it.equipo_estado_destino = 'ROBADO';
                            }
                            marcarDirty();
                            pintar();
                        };
                    });
                    listaEl.querySelectorAll('.em-tr-eqdest').forEach(sel => {
                        sel.onchange = () => {
                            const it = items.find(x => x.id === Number(sel.dataset.id));
                            if (!it) return;
                            it.equipo_estado_destino = sel.value;
                            marcarDirty();
                        };
                    });
                    listaEl.querySelectorAll('.em-tr-inc-crear').forEach(b => {
                        b.onclick = () => {
                            const it = items.find(x => x.id === Number(b.dataset.id));
                            if (!it) return;
                            const dest = it.equipo_estado_destino || 'ROBADO';
                            const tipoSug = dest === 'PERDIDO' ? 'PERDIDA' : (dest === 'EN_SOPORTE' ? 'REPARACION' : (dest === 'DE_BAJA' ? 'DANO_CAMPO' : 'ROBO'));
                            this.modalNuevaIncidencia(it.equipo_id, {
                                asignacion_id: it.id,
                                empleado_id: tit.empleado_id || it.empleado_id || null,
                                titular_nombre: tit.nombre || it.colaborador || '',
                                titular_dni: tit.dni || it.dni || '',
                                titular_area: tit.area || it.area || '',
                                tipo: tipoSug,
                                fecha_incidente: it.fecha_devolucion || hoyIso(),
                                descripcion: it.motivo || '',
                                enviar_a_soporte: dest === 'EN_SOPORTE',
                                onGuardado: async () => {
                                    const fresh = await api(`/api/equipos_moviles/historial_titular?${qs.toString()}`);
                                    const byId = {};
                                    (fresh.asignaciones || []).forEach(a => { byId[a.id] = a; });
                                    items.forEach(x => {
                                        if (byId[x.id]) {
                                            x.equipo_estado = byId[x.id].equipo_estado;
                                            x.incidencia_asociada = byId[x.id].incidencia_asociada;
                                            if (DEST_INC_SET.has(x.equipo_estado)) x.equipo_estado_destino = x.equipo_estado;
                                        }
                                    });
                                    pintar();
                                    this.cargarTab(this.tab);
                                },
                            });
                        };
                    });
                    listaEl.querySelectorAll('.em-tr-mot').forEach(inp => {
                        inp.oninput = () => {
                            const it = items.find(x => x.id === Number(inp.dataset.id));
                            if (it) { it.motivo = inp.value; marcarDirty(); }
                        };
                    });

                    listaEl.querySelectorAll('.em-tr-up-tog').forEach(b => {
                        b.onclick = () => {
                            const id = Number(b.dataset.id);
                            upAbiertoId = (upAbiertoId === id) ? null : id;
                            pintar();
                        };
                    });

                    listaEl.querySelectorAll('.em-tr-up-go').forEach(b => {
                        b.onclick = async () => {
                            const id = Number(b.dataset.id);
                            const box = b.closest('.em-tr-up-box');
                            const file = box.querySelector('.em-tr-up-file').files[0];
                            if (!file) return toast('Seleccione un archivo PDF o imagen escaneada', 'mal');
                            const tipoDoc = box.querySelector('.em-tr-up-tipo').value;
                            const desc = box.querySelector('.em-tr-up-desc').value;
                            const it = items.find(x => x.id === id);
                            const fd = new FormData();
                            fd.append('archivo', file);
                            fd.append('asignacion_id', id);
                            if (it && it.equipo_id) fd.append('equipo_id', it.equipo_id);
                            if (tit.empleado_id) fd.append('empleado_id', tit.empleado_id);
                            fd.append('tipo_documento', tipoDoc);
                            fd.append('descripcion', desc);
                            b.disabled = true;
                            try {
                                const r = await api('/api/equipos_moviles/documentos/subir', { method: 'POST', body: fd });
                                if (it) {
                                    it.documentos = it.documentos || [];
                                    it.documentos.unshift({
                                        id: r.id,
                                        tipo_documento: tipoDoc,
                                        nombre_original: r.nombre_original || file.name,
                                        mime_type: file.type || (file.name.toLowerCase().endsWith('.pdf') ? 'application/pdf' : 'image/jpeg'),
                                        url: r.url,
                                    });
                                    it.docs_count = it.documentos.length;
                                }
                                upAbiertoId = null;
                                toast('Evidencia PDF adjuntada correctamente', 'ok');
                                pintar();
                                this.cargarTab(this.tab);
                            } catch (e) {
                                toast(e.message, 'mal');
                                b.disabled = false;
                            }
                        };
                    });

                    listaEl.querySelectorAll('.em-tr-doc-del').forEach(b => {
                        b.onclick = async () => {
                            if (!confirm('¿Eliminar este PDF/evidencia adjunta?')) return;
                            const aid = Number(b.dataset.asig);
                            const did = Number(b.dataset.doc);
                            try {
                                await api(`/api/equipos_moviles/documentos/${did}`, { method: 'DELETE' });
                                const it = items.find(x => x.id === aid);
                                if (it) {
                                    it.documentos = (it.documentos || []).filter(doc => doc.id !== did);
                                    it.docs_count = it.documentos.length;
                                }
                                toast('Documento eliminado', 'ok');
                                pintar();
                                this.cargarTab(this.tab);
                            } catch (e) { toast(e.message, 'mal'); }
                        };
                    });
                }

                listaEl.querySelectorAll('.em-tr-actas').forEach(b => {
                    b.onclick = () => this.modalPdfsAsignacion(items.find(x => x.id === Number(b.dataset.id)));
                });
                listaEl.querySelectorAll('.em-tr-inc-ver').forEach(b => {
                    b.onclick = () => {
                        const it = items.find(x => x.id === Number(b.dataset.id));
                        if (it && it.incidencia_asociada) this.modalGestionarIncidencia(it.incidencia_asociada);
                    };
                });
            };

            // Filtros de vista (Todos / Celulares / Power Banks)
            bg.querySelectorAll('#m-ht-pills .em-tr-pill').forEach(btn => {
                btn.onclick = () => {
                    filtroTipo = btn.dataset.f;
                    bg.querySelectorAll('#m-ht-pills .em-tr-pill').forEach(p => p.classList.toggle('active', p === btn));
                    pintar();
                };
            });

            if (btnGuardar) {
                btnGuardar.onclick = async () => {
                    btnGuardar.disabled = true;
                    try {
                        const recalc = bg.querySelector('#m-ht-recalc')?.checked ?? true;
                        const payload = {
                            recalcular_cadena: recalc,
                            items: items.map((x, idx) => ({
                                asignacion_id: x.id,
                                orden: idx + 1,
                                fecha_entrega: x.fecha_entrega || '',
                                fecha_devolucion: x.fecha_devolucion || '',
                                estado: x.estado,
                                equipo_estado_destino: x.estado === 'CERRADA_INCIDENTE' ? (x.equipo_estado_destino || 'ROBADO') : null,
                                motivo: x.motivo || '',
                            })),
                        };
                        await api('/api/equipos_moviles/historial_titular/guardar_trazabilidad', {
                            method: 'POST',
                            headers: { 'Content-Type': 'application/json' },
                            body: JSON.stringify(payload),
                        });
                        hayCambios = false;
                        if (dirtyEl) dirtyEl.style.display = 'none';
                        items.forEach(x => {
                            if (x.estado === 'CERRADA_INCIDENTE') x.equipo_estado = x.equipo_estado_destino || 'ROBADO';
                            else if (x.estado === 'ACTIVA') x.equipo_estado = 'ASIGNADO';
                        });
                        pintar();
                        toast('Trazabilidad, fechas y estado en Inventario actualizados', 'ok');
                        this.cargarTab(this.tab);
                    } catch (e) {
                        toast(e.message, 'mal');
                    }
                    btnGuardar.disabled = false;
                };
            }

            pintar();
        },

        modalImportarExcel() {
            const html = `
                <div class="em-alert-banner amber">
                    <i class="fas fa-file-excel"></i>
                    <div><b>Importador con Trazabilidad Histórica Completa (<code>LSTADO_CELULARES_COMPLETO.xlsx</code>):</b><br>
                    • Ignora automáticamente <b>TEMPORA</b>, <b>Hoja1</b> y <b>CHIPS</b>.<br>
                    • Lee <b>TODOS los bloques históricos</b> de cada fila (<code>1ra Entrega -> 2da Entrega -> Cambio 1..4</code>), dejando el <b>último equipo como ACTIVO</b> y los anteriores en el historial enlazados con su cadena de cambios.<br>
                    • Si ya importaste antes, <b>completa automáticamente el historial faltante sin duplicar</b> las asignaciones activas.</div>
                </div>
                <div class="em-grid-2">
                    <div class="em-campo em-span-2"><label>Seleccionar archivo Excel (.xlsx)</label><input type="file" class="em-inp" id="m-imp-file" accept=".xlsx" style="padding-top:6px"></div>
                    <label style="font-size:.81rem;font-weight:600"><input type="checkbox" id="m-imp-rojos" checked> Incluir historial de personal cesado (filas rojas -> estado Devuelto)</label>
                    <label style="font-size:.81rem;font-weight:600"><input type="checkbox" id="m-imp-incs" checked> Importar reparaciones, pérdidas y descuentos (cols. AN–AR)</label>
                </div>
                <div id="m-imp-prev"></div>
            `;
            const { bg, cerrar } = abrirModal(
                'Importar Inventario e Historial desde Excel', 'fa-file-import', html,
                `<button type="button" class="em-btn em-m-close">Cancelar</button>
                 <button type="button" class="em-btn" id="m-imp-bprev"><i class="fas fa-eye"></i> 1. Previsualizar</button>
                 <button type="button" class="em-btn em-btn-prim" id="m-imp-bconf" disabled><i class="fas fa-check"></i> 2. Confirmar Importación</button>`,
                true
            );
            const enviar = async (modo) => {
                const file = bg.querySelector('#m-imp-file').files[0];
                if (!file) return toast('Seleccione un archivo .xlsx', 'mal');
                const fd = new FormData();
                fd.append('archivo', file);
                fd.append('modo', modo);
                fd.append('incluir_rojos', bg.querySelector('#m-imp-rojos').checked ? '1' : '0');
                fd.append('importar_incidencias', bg.querySelector('#m-imp-incs').checked ? '1' : '0');
                try {
                    const r = await api('/api/equipos_moviles/importar_excel', { method: 'POST', body: fd });
                    if (modo === 'previsualizar') {
                        bg.querySelector('#m-imp-prev').innerHTML = `
                            <div class="em-emp-resumen">
                                <div class="em-emp-tile"><span>Equipos físicos únicos</span><b>${r.total_equipos_detectados}</b><span style="font-weight:400">${r.celulares} cel. · ${r.cargadores_portatiles} PB</span></div>
                                <div class="em-emp-tile"><span>Asignaciones vigentes</span><b style="color:#059669">${r.asignaciones_vigentes}</b></div>
                                <div class="em-emp-tile"><span>Historial (cambios previos)</span><b style="color:#0891b2">${r.asignaciones_historicas}</b></div>
                                <div class="em-emp-tile"><span>Incidencias AN–AR</span><b style="color:#d97706">${r.incidencias_detectadas || 0}</b></div>
                                <div class="em-emp-tile"><span>Empleados enlazados</span><b>${r.enlazados_con_empleados}</b></div>
                            </div>
                            <div style="font-size:.78rem;color:#475569">
                                <b>Hojas procesadas:</b> ${(r.hojas_leidas || []).join(', ')} · <b>Rotaciones entre titulares detectadas:</b> ${r.duplicados_resueltos}
                            </div>
                        `;
                        bg.querySelector('#m-imp-bconf').disabled = false;
                        toast('Previsualización lista. Revisa equipos + historial y confirma.', 'ok');
                    } else {
                        toast(`Importación completa: +${r.equipos_creados} equipos, +${r.asignaciones_historicas_creadas} registros históricos, +${r.asignaciones_vigentes_creadas} vigentes, ${r.asignaciones_actualizadas} actualizadas y +${r.incidencias_creadas} incidencias.`, 'ok');
                        cerrar();
                        this.cargarTab('resumen');
                    }
                } catch (e) { toast(e.message, 'mal'); }
            };
            bg.querySelector('#m-imp-bprev').onclick = () => enviar('previsualizar');
            bg.querySelector('#m-imp-bconf').onclick = () => enviar('confirmar');
        },
    };

    window.emApp = EM;

    // Integración 4: Salto directo desde Monitoreo GPS -> Reportar Incidencia de un equipo
    window.emAbrirIncidenciaDesdeMonitoreo = async function (equipoId) {
        if (typeof window.mostrarSeccion === 'function') {
            window.mostrarSeccion('equipos_moviles');
        } else {
            const link = document.querySelector('[onclick*="equipos_moviles"]');
            if (link) link.click();
        }
        if (!EM.listo) await EM.iniciar();
        EM.tab = 'incidencias';
        document.querySelectorAll('#em-tabs .em-tab').forEach(b => {
            b.classList.toggle('active', b.dataset.tab === 'incidencias');
        });
        await EM.cargarTab('incidencias');
        await EM.modalNuevaIncidencia(equipoId ? Number(equipoId) : null);
    };

    // =========================================================================
    // INTEGRACIÓN CON GESTIÓN DE EMPLEADOS (Perfil del Empleado)
    // =========================================================================
    window.emCargarEnPerfilEmpleado = async function (empleadoId) {
        const box = document.getElementById('perfil-equipos-box');
        if (!box || !empleadoId) return;
        box.innerHTML = '<span class="ge-vacio-mini">Consultando equipos móviles asignados...</span>';
        try {
            const d = await api(`/api/equipos_moviles/por_empleado/${empleadoId}`);
            const r = d.resumen || {};
            const act = d.activas || [];
            const hist = d.historial || [];
            const incs = d.incidencias || [];
            box.innerHTML = `
                <div class="em-emp-resumen">
                    <div class="em-emp-tile"><span>Equipos Activos</span><b style="color:#0891b2">${r.equipos_activos || 0}</b></div>
                    <div class="em-emp-tile"><span>Equipos Anteriores</span><b>${r.equipos_anteriores || hist.length}</b></div>
                    <div class="em-emp-tile"><span>Incidencias</span><b style="color:${r.total_incidencias ? '#d97706' : '#0f172a'}">${r.total_incidencias || 0}</b></div>
                    <div class="em-emp-tile"><span>Descuento Planilla</span><b style="color:${r.descuentos_aplicados > 0 ? '#dc2626' : '#059669'}">${fmtSoles(r.descuentos_aplicados)}</b></div>
                </div>
                ${act.length ? `
                    <div style="display:flex;flex-direction:column;gap:6px;margin-bottom:8px">
                        ${act.map(a => `
                            <div class="em-emp-card" style="border-left:3px solid #10b981">
                                <div>
                                    <b><i class="fas ${a.equipo_tipo === 'CARGADOR_PORTATIL' ? 'fa-battery-full' : 'fa-mobile-screen-button'}" style="color:#0891b2"></i> ${esc(a.equipo_marca_modelo)}</b>
                                    <span class="em-badge em-b-ok" style="margin-left:5px">ACTUAL</span>
                                    <span class="em-sub em-mono">${esc(a.equipo_imei || a.equipo_serie)} ${a.linea_numero ? '· 📱 ' + esc(a.linea_numero) : ''} · Entrega: ${fmtFecha(a.fecha_entrega)}</span>
                                </div>
                                <a href="/api/equipos_moviles/pdf/asignacion/${a.id}/${a.equipo_tipo === 'CARGADOR_PORTATIL' ? 'entrega_cargador' : 'entrega_celular'}" target="_blank" rel="noopener" class="em-btn em-btn-sm">
                                    <i class="fas fa-file-pdf" style="color:#dc2626"></i> Acta PDF
                                </a>
                            </div>
                        `).join('')}
                    </div>
                ` : '<div class="ge-vacio-mini" style="margin-bottom:6px">Sin celulares ni cargadores portátiles asignados actualmente.</div>'}
                ${hist.length ? `
                    <details style="margin:6px 0 8px">
                        <summary style="cursor:pointer;font-size:.76rem;font-weight:700;color:#0891b2;user-select:none">
                            <i class="fas fa-clock-rotate-left"></i> Historial de equipos anteriores (${hist.length})
                        </summary>
                        <div style="display:flex;flex-direction:column;gap:5px;margin-top:6px">
                            ${hist.map(h => `
                                <div class="em-emp-card" style="background:#f8fafc;border-left:3px solid #94a3b8">
                                    <div>
                                        <b>${esc(h.equipo_marca_modelo)}</b> <span class="em-badge em-b-gray">${esc(h.estado)}</span>
                                        <span class="em-sub em-mono">${esc(h.equipo_imei || h.equipo_serie || '—')} ${h.linea_numero ? '· 📱 ' + esc(h.linea_numero) : ''}</span>
                                        ${h.motivo ? `<span class="em-sub">${esc(h.motivo)}</span>` : ''}
                                    </div>
                                </div>
                            `).join('')}
                        </div>
                    </details>
                ` : ''}
                ${incs.length ? `
                    <div style="font-size:.74rem;font-weight:700;color:#64748b;margin:6px 0 4px">Últimas incidencias de equipo:</div>
                    <div style="display:flex;flex-direction:column;gap:5px">
                        ${incs.slice(0, 4).map(i => `
                            <div class="em-emp-card" style="border-left:3px solid #f59e0b">
                                <div>
                                    <b>${esc(i.codigo_incidencia)}</b> · ${esc((TIPOS_INC[i.tipo] && TIPOS_INC[i.tipo].txt) || i.tipo)} (${fmtFecha(i.fecha_incidente)})
                                    <span class="em-sub">${esc(i.equipo_marca_modelo)} ${i.monto_descuento ? '· Descuento: ' + fmtSoles(i.monto_descuento) + ' (' + esc(i.estado_descuento) + ')' : ''}</span>
                                </div>
                                <a href="/api/equipos_moviles/pdf/incidencia/${i.id}/${i.tipo === 'ROBO' || i.tipo === 'PERDIDA' ? 'ficha_perdida_robo' : 'ficha_soporte'}" target="_blank" rel="noopener" class="em-btn em-btn-sm">
                                    <i class="fas fa-file-pdf" style="color:#dc2626"></i> Ficha
                                </a>
                            </div>
                        `).join('')}
                    </div>
                ` : ''}
            `;
        } catch (_) {
            box.innerHTML = '<span class="ge-vacio-mini">Sin datos de equipos móviles disponibles.</span>';
        }
    };

    // Inicialización automática al abrir la sección #equipos_moviles
    function vigilar() {
        const sec = document.getElementById('equipos_moviles');
        if (!sec) return;
        const revisar = () => {
            const visible = sec.style.display === 'block' || sec.classList.contains('active');
            if (!visible) return;
            if (!EM.listo) EM.iniciar();
            else EM.cargarTab(EM.tab);
        };
        new MutationObserver(revisar).observe(sec, { attributes: true, attributeFilter: ['style', 'class'] });
        revisar();
    }

    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', vigilar);
    else vigilar();
})();
