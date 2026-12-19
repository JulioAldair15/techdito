/* ============================================================================
   PLANILLA DE PAGOS Y LIQUIDACIÓN DE VACACIONES — Frontend interactivo
   ============================================================================ */
(function () {
    const MESES = [
        'Enero', 'Febrero', 'Marzo', 'Abril', 'Mayo', 'Junio',
        'Julio', 'Agosto', 'Septiembre', 'Octubre', 'Noviembre', 'Diciembre'
    ];

    const state = {
        iniciado: false,
        periodos: [],
        periodoId: null,
        data: null,
        config: null,
        tab: 'general', // general | vacaciones | movilidad | comparativo_ca | equipos_areas | config
        busqueda: '',
        filtroArea: '',
        filtroPension: '',
        filtroModalidad: '',
        filtroCaSoloDif: true,
        filtroMovTipo: 'con_monto', // con_monto | viaticos | reg | alerta_tope | todos
    };

    function fmtMin(m) {
        const n = Math.max(0, Math.round(Number(m || 0)));
        if (!n) return '—';
        const h = Math.floor(n / 60);
        const r = n % 60;
        return h > 0 ? (r > 0 ? `${h}h ${r}m` : `${h}h`) : `${r}m`;
    }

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
        setTimeout(() => div.remove(), 3400);
    }

    async function apiJson(url, opts) {
        const res = await fetch(url, Object.assign({ headers: { 'Content-Type': 'application/json' } }, opts || {}));
        const body = await res.json().catch(() => ({}));
        if (!res.ok) throw new Error(body.error || body.mensaje || ('Error HTTP ' + res.status));
        return body;
    }

    function puedePerm(cod) {
        const p = window.__PERMISOS_USUARIO__ || window.PERMISOS_USUARIO;
        if (!p) return true;
        if (p.es_superadmin) return true;
        if (Array.isArray(p)) return p.includes(cod);
        if (Array.isArray(p.permisos)) return p.permisos.includes(cod);
        return true;
    }

    function getRoot() {
        return document.getElementById('planilla-root');
    }

    function renderCargando() {
        const root = getRoot();
        if (!root) return;
        root.innerHTML = `<div class="pl-wrap">
            <div class="pl-header">
                <div class="pl-title-box">
                    <div class="pl-icon-badge"><i class="fas fa-money-check-dollar"></i></div>
                    <div>
                        <h2>Planilla de Pagos y Liquidación de Vacaciones</h2>
                        <p>Cargando periodos, parámetros SBS y resumen de planilla...</p>
                    </div>
                </div>
            </div>
            <div class="pl-card">
                <div class="pl-empty" style="padding:36px 20px;">
                    <i class="fas fa-spinner fa-spin" style="font-size:2rem;"></i>
                    <h3 style="margin-top:10px;">Abriendo Planilla y Vacaciones...</h3>
                </div>
            </div>
        </div>`;
    }

    async function cargarPeriodos(seleccionarId) {
        const root = getRoot();
        if (!root) return;
        if (!state.data && !state.periodos.length) renderCargando();
        try {
            const pidQuery = seleccionarId ? ('?periodo_id=' + encodeURIComponent(seleccionarId)) : (state.periodoId ? ('?periodo_id=' + encodeURIComponent(state.periodoId)) : '');
            const res = await apiJson('/api/planilla/bootstrap' + pidQuery);
            state.periodos = res.periodos || [];
            state.config = res.config || {};
            state.periodoId = res.periodo_id || null;
            state.data = res.detalle || null;
            render();
        } catch (err) {
            toast(err.message, 'error');
            render();
        }
    }

    async function cargarDetallePeriodo(pid) {
        if (!pid) { state.data = null; render(); return; }
        state.periodoId = Number(pid);
        try {
            state.data = await apiJson('/api/planilla/periodos/' + pid);
            render();
        } catch (err) {
            toast(err.message, 'error');
        }
    }

    function render() {
        const root = getRoot();
        if (!root) return;
        const d = state.data;
        const per = d ? d.periodo : null;
        const tot = d ? d.totales : null;
        const esCerrada = per && per.estado === 'CERRADA';

        let html = `<div class="pl-wrap">
            <div class="pl-header">
                <div class="pl-title-box">
                    <div class="pl-icon-badge"><i class="fas fa-money-check-dollar"></i></div>
                    <div>
                        <h2>Planilla de Pagos y Liquidación de Vacaciones</h2>
                        <p>Ciclo 26→25 · Remuneraciones, Promedios 6m de Vacaciones, AFP/ONP, Renta 5ta, EsSalud 9% y Cuotas de Equipos</p>
                    </div>
                </div>
                <div class="pl-header-actions">
                    <button type="button" class="pl-btn pl-btn-primary" id="pl-btn-generar">
                        <i class="fas fa-sync-alt"></i> ${per && !esCerrada ? 'Sincronizar / Nuevo Periodo' : 'Generar Planilla'}
                    </button>
                    ${per ? `
                        <button type="button" class="pl-btn pl-btn-danger" id="pl-btn-boletas-masivo" title="Descargar todas las boletas del periodo en PDF (2 por hoja A4, Original+Cargo o ZIP)">
                            <i class="fas fa-file-pdf"></i> Boletas PDF
                        </button>
                        <button type="button" class="pl-btn pl-btn-success" id="pl-btn-exp-contable">
                            <i class="fas fa-file-excel"></i> Excel Contable
                        </button>
                        <button type="button" class="pl-btn" id="pl-btn-exp-banco">
                            <i class="fas fa-building-columns"></i> Archivo Banco
                        </button>
                    ` : ''}
                </div>
            </div>`;

        // Barra de periodo
        html += `<div class="pl-period-bar">
            <div class="pl-period-left">
                <label style="font-weight:700;font-size:.82rem;color:#475569;"><i class="fas fa-calendar-alt"></i> Periodo:</label>
                <select class="pl-select" id="pl-sel-periodo" style="min-width:210px;font-weight:700;">
                    ${state.periodos.length
                        ? state.periodos.map(p => `<option value="${p.id}" ${p.id === state.periodoId ? 'selected' : ''}>${esc(p.nombre)} (${p.estado}) — ${p.trabajadores} colab.</option>`).join('')
                        : '<option value="">Sin planillas generadas aún</option>'
                    }
                </select>
                ${per ? `
                    <span class="pl-badge ${esCerrada ? 'pl-badge-cerrada' : 'pl-badge-borrador'}">
                        <i class="fas ${esCerrada ? 'fa-lock' : 'fa-pen-to-square'}"></i> ${esc(per.estado)}
                    </span>
                    <span class="pl-badge pl-badge-info">
                        <i class="fas fa-clock"></i> Ciclo ${esc(per.fecha_inicio)} al ${esc(per.fecha_fin)}
                    </span>
                    <span class="pl-badge pl-badge-info" title="Regla para promedios 6 meses de vacaciones">
                        Vacaciones: ≥${per.vac_regularidad_min} mes(es)/6m
                    </span>
                ` : ''}
            </div>
            <div class="pl-header-actions">
                ${per ? (esCerrada
                    ? `<button type="button" class="pl-btn pl-btn-warn pl-btn-sm" id="pl-btn-reabrir"><i class="fas fa-lock-open"></i> Reabrir</button>`
                    : `<button type="button" class="pl-btn pl-btn-sm" id="pl-btn-resync-actual" title="Actualizar asistencias, AFP/ONP, sueldos y bancos de este periodo sin cambiar de mes"><i class="fas fa-arrows-rotate"></i> Actualizar este Periodo</button>
                       <button type="button" class="pl-btn pl-btn-success pl-btn-sm" id="pl-btn-cerrar"><i class="fas fa-lock"></i> Cerrar Planilla</button>
                       <button type="button" class="pl-btn pl-btn-danger pl-btn-sm" id="pl-btn-eliminar" title="Eliminar borrador"><i class="fas fa-trash"></i></button>`
                ) : ''}
            </div>
        </div>`;

        // KPIs
        if (tot) {
            const cfgAct = (d && d.config) || state.config || {};
            const movEnNeto = Number(cfgAct.incluir_movilidad_en_neto || 0) === 1;
            html += `<div class="pl-kpis">
                <div class="pl-kpi">
                    <span class="pl-kpi-lbl">Colaboradores (Planilla Única)</span>
                    <span class="pl-kpi-val">${tot.trabajadores}</span>
                    <span class="pl-kpi-sub">Oficina: ${tot.total_oficina || 0} · Campo: ${tot.total_campo || 0} · ${tot.con_vacaciones} vac. · Mov. ${movEnNeto ? '(en neto)' : '(aparte)'}: ${money(tot.pasajes + tot.viaticos)}</span>
                </div>
                <div class="pl-kpi kpi-ing">
                    <span class="pl-kpi-lbl">Total Ingresos Brutos</span>
                    <span class="pl-kpi-val">${money(tot.total_ingresos)}</span>
                    <span class="pl-kpi-sub">Base afecta: ${money(tot.base_afecta)}${tot.dm_monto > 0 ? ' · DM: ' + money(tot.dm_monto) : ''}</span>
                </div>
                <div class="pl-kpi kpi-desc">
                    <span class="pl-kpi-lbl">Descuentos de Ley</span>
                    <span class="pl-kpi-val">${money(tot.onp + tot.afp_total + tot.renta_5ta)}</span>
                    <span class="pl-kpi-sub">AFP ${money(tot.afp_total)} · ONP ${money(tot.onp)} · 5ta ${money(tot.renta_5ta)}</span>
                </div>
                <div class="pl-kpi kpi-eq">
                    <span class="pl-kpi-lbl">Desc. Equipos y Otros</span>
                    <span class="pl-kpi-val">${money(tot.total_descuentos - (tot.onp + tot.afp_total + tot.renta_5ta))}</span>
                    <span class="pl-kpi-sub">Equipos: ${money(tot.desc_equipos)}${tot.desc_dominical > 0 ? ' · Dom.: ' + money(tot.desc_dominical) : ''}</span>
                </div>
                <div class="pl-kpi kpi-net">
                    <span class="pl-kpi-lbl">Neto Fin de Mes</span>
                    <span class="pl-kpi-val">${money(tot.neto_fin_mes)}</span>
                    <span class="pl-kpi-sub">${tot.pago_cuenta_vac > 0 ? 'Adelanto Vac. descontado: ' + money(tot.pago_cuenta_vac) : 'Neto total contable (sin desc. Cta. Vac.)'}</span>
                </div>
                <div class="pl-kpi kpi-ess">
                    <span class="pl-kpi-lbl">EsSalud 9% Empleador</span>
                    <span class="pl-kpi-val">${money(tot.essalud)}</span>
                    <span class="pl-kpi-sub">Costo empresa: ${money(tot.costo_total_empresa)}</span>
                </div>
            </div>`;
        }

        // Tabs
        const nVac = tot ? tot.con_vacaciones : 0;
        const nMov = tot ? (tot.con_movilidad || 0) : 0;
        const nCa = tot ? (tot.ca_con_impacto || 0) : 0;
        const nEq = d ? (d.items || []).filter(x => x.desc_equipos_moviles > 0).length : 0;
        html += `<div class="pl-tabs">
            <button type="button" class="pl-tab ${state.tab === 'general' ? 'active' : ''}" data-pltab="general">
                <i class="fas fa-table-list"></i> Planilla General ${tot ? `<span class="pl-tab-count">${tot.trabajadores}</span>` : ''}
            </button>
            <button type="button" class="pl-tab ${state.tab === 'vacaciones' ? 'active' : ''}" data-pltab="vacaciones">
                <i class="fas fa-umbrella-beach"></i> Liquidación de Vacaciones <span class="pl-tab-count">${nVac}</span>
            </button>
            <button type="button" class="pl-tab ${state.tab === 'movilidad' ? 'active' : ''}" data-pltab="movilidad">
                <i class="fas fa-bus"></i> Pasajes y Viáticos <span class="pl-tab-count">${nMov}</span>
            </button>
            <button type="button" class="pl-tab ${state.tab === 'beneficios' ? 'active' : ''}" data-pltab="beneficios">
                <i class="fas fa-award"></i> Gratificaciones y CTS
            </button>
            <button type="button" class="pl-tab ${state.tab === 'liquidaciones' ? 'active' : ''}" data-pltab="liquidaciones">
                <i class="fas fa-scale-balanced"></i> Liquidaciones y Cese
            </button>
            <button type="button" class="pl-tab ${state.tab === 'comparativo_ca' ? 'active' : ''}" data-pltab="comparativo_ca">
                <i class="fas fa-stopwatch"></i> Comparativo Control Asist. <span class="pl-tab-count">${nCa}</span>
            </button>
            <button type="button" class="pl-tab ${state.tab === 'equipos_areas' ? 'active' : ''}" data-pltab="equipos_areas">
                <i class="fas fa-layer-group"></i> Cuotas Equipos y Áreas <span class="pl-tab-count">${nEq}</span>
            </button>
            <button type="button" class="pl-tab ${state.tab === 'config' ? 'active' : ''}" data-pltab="config">
                <i class="fas fa-building"></i> Empresa y Parámetros
            </button>
        </div>`;

        // Contenido por pestaña
        html += `<div class="pl-card" id="pl-tab-content">`;
        if (state.tab === 'config') {
            html += renderTabConfig();
        } else if (state.tab === 'beneficios' || state.tab === 'liquidaciones') {
            html += '<div class="pl-empty" style="padding:26px;"><i class="fas fa-spinner fa-spin"></i></div>';
        } else if (!d) {
            html += `<div class="pl-empty">
                <i class="fas fa-file-invoice-dollar"></i>
                <h3>Aún no hay una planilla generada</h3>
                <p>Pulsa <b>"Generar Planilla"</b> para consolidar automáticamente las asistencias del ciclo 26→25, pasajes/viáticos, promedios de vacaciones y cuotas de equipos móviles.</p>
                <button type="button" class="pl-btn pl-btn-primary" id="pl-btn-generar-empty" style="margin-top:10px;">
                    <i class="fas fa-bolt"></i> Generar primera planilla mensual
                </button>
            </div>`;
        } else if (state.tab === 'general') {
            html += renderTabGeneral(d);
        } else if (state.tab === 'vacaciones') {
            html += renderTabVacaciones(d);
        } else if (state.tab === 'movilidad') {
            html += renderTabMovilidad(d);
        } else if (state.tab === 'comparativo_ca') {
            html += renderTabComparativoCA(d);
        } else if (state.tab === 'equipos_areas') {
            html += renderTabEquiposAreas(d);
        }
        html += `</div></div>`;

        root.innerHTML = html;
        bindEvents();
        if (state.tab === 'beneficios' && window.PlanillaBeneficiosUI) {
            window.PlanillaBeneficiosUI.montarBeneficios(document.getElementById('pl-tab-content'));
        } else if (state.tab === 'liquidaciones' && window.PlanillaBeneficiosUI) {
            window.PlanillaBeneficiosUI.montarLiquidaciones(document.getElementById('pl-tab-content'));
        }
    }

    function filtrarItems(items) {
        const q = state.busqueda.trim().toLowerCase();
        return (items || []).filter(x => {
            if (state.filtroArea && x.area !== state.filtroArea) return false;
            if (state.filtroModalidad && (x.modalidad_asistencia || 'CAMPO') !== state.filtroModalidad) return false;
            if (state.filtroPension) {
                if (state.filtroPension === 'AFP' && !String(x.regimen_pension).startsWith('AFP')) return false;
                if (state.filtroPension !== 'AFP' && x.regimen_pension !== state.filtroPension) return false;
            }
            if (q) {
                const hay = (x.apellidos_nombres + ' ' + x.dni + ' ' + x.cargo + ' ' + x.area + ' ' + x.banco + ' ' + (x.modalidad_asistencia || '')).toLowerCase();
                if (!hay.includes(q)) return false;
            }
            return true;
        });
    }

    function renderTabGeneral(d) {
        const items = filtrarItems(d.items);
        const esCerrada = d.periodo.estado === 'CERRADA';
        const movEnNeto = Number((d.config && d.config.incluir_movilidad_en_neto) || 0) === 1;
        let sumBas = 0, sumProp = 0, sumDm = 0, sumAf = 0, sumHeDf = 0, sumVac = 0, sumBono = 0, sumMov = 0, sumIng = 0, sumLey = 0, sumEq = 0, sumNet = 0, sumEss = 0;

        const rowsHtml = items.map(x => {
            const heDf = (x.he_25_monto || 0) + (x.he_35_monto || 0) + (x.domingos_feriados_monto || 0);
            const mov = (x.pasajes || 0) + (x.viaticos || 0);
            const dmM = Number(x.dm_monto || 0);
            const diasLab = Math.max(0, (x.dias_base || 30) - (x.dias_faltas || 0) - (x.dias_vacaciones || 0) - (x.dias_dm || 0) - (x.dias_subsidio || 0));
            sumBas += x.sueldo_basico; sumProp += x.sueldo_proporcional; sumDm += dmM; sumAf += x.asig_familiar;
            sumHeDf += heDf; sumVac += x.vacaciones_bruto; sumBono += x.bono_gerencia;
            sumMov += mov; sumIng += x.total_ingresos; sumLey += x.total_descuentos_ley;
            sumEq += x.desc_equipos_moviles; sumNet += x.neto_fin_mes; sumEss += x.essalud_empleador;

            const penBadge = String(x.regimen_pension).startsWith('AFP') ? 'pl-badge-afp' : 'pl-badge-onp';
            const esOf = (x.modalidad_asistencia || 'CAMPO') === 'OFICINA';
            const modPill = esOf
                ? '<span style="display:inline-block;padding:1px 6px;border-radius:999px;font-size:.64rem;font-weight:700;background:#e0f2fe;color:#0369a1;margin-left:5px;vertical-align:middle;" title="Personal de Oficina: sujeto a Control de Asistencia">Oficina</span>'
                : '<span style="display:inline-block;padding:1px 6px;border-radius:999px;font-size:.64rem;font-weight:700;background:#f1f5f9;color:#475569;margin-left:5px;vertical-align:middle;" title="Personal de Campo: liquidado con Asistencias de Supervisor">Campo</span>';
            return `<tr>
                <td>
                    <div class="pl-emp-name">${esc(x.apellidos_nombres)}${modPill}</div>
                    <div class="pl-emp-sub" title="${esc(x.cargo)} · ${esc(x.area)}">${esc(x.dni)} · ${esc(x.area || '-')} · ${esc(x.cargo || '-')}</div>
                </td>
                <td class="ctr">
                    <span class="pl-badge ${penBadge}">${esc(x.regimen_pension_label)}</span>
                    ${x.exonerado_seguro_afp ? '<div style="font-size:.67rem;color:#b45309;font-weight:700;margin-top:2px;">Exon. Seguro</div>' : ''}
                </td>
                <td class="ctr" title="Base: ${x.dias_base} | Lab: ${diasLab} | DM: ${x.dias_dm || 0} | Vac: ${x.dias_vacaciones} | Faltas: ${x.dias_faltas} (Injust. F: ${x.dias_faltas_injust || 0}) | DT: ${x.domingos_trab} | FT: ${x.feriados_trab}">
                    <b>${diasLab}</b>/${x.dias_base}
                    ${x.dias_dm > 0 ? `<div style="font-size:.68rem;color:#7c3aed;font-weight:700;">DM:${x.dias_dm}d</div>` : ''}
                    ${x.dias_vacaciones > 0 ? `<div style="font-size:.68rem;color:#0e7490;font-weight:700;">V:${x.dias_vacaciones}d</div>` : ''}
                    ${x.dias_faltas > 0 ? `<div style="font-size:.68rem;color:#dc2626;font-weight:700;">F:${x.dias_faltas}d</div>` : ''}
                </td>
                <td class="num" title="Básico: ${money(x.sueldo_basico)} | Sueldo Prop.: ${money(x.sueldo_proporcional)}${dmM > 0 ? ' | Descanso Médico (DM): ' + money(dmM) : ''}">
                    ${money(x.sueldo_proporcional)}
                    ${dmM > 0 ? `<div style="font-size:.68rem;color:#7c3aed;font-weight:700;">+DM ${money(dmM)}</div>` : ''}
                </td>
                <td class="num">${x.asig_familiar > 0 ? money(x.asig_familiar) : '—'}</td>
                <td class="num" title="HE25: ${money(x.he_25_monto)} | HE35: ${money(x.he_35_monto)} | Feriados (3x): ${money(x.feriados_monto || 0)} | Domingos (2x): ${money(x.domingos_monto || 0)}">${heDf > 0 ? money(heDf) : '—'}</td>
                <td class="num pl-col-vac">${x.vacaciones_bruto > 0 ? money(x.vacaciones_bruto) : '—'}</td>
                <td class="num">${x.bono_gerencia > 0 ? money(x.bono_gerencia) : '—'}</td>
                <td class="num" style="${movEnNeto ? '' : 'color:#0f766e;'}" title="Pasajes: ${money(x.pasajes)} | Viáticos: ${money(x.viaticos)}${movEnNeto ? ' (Incluido en neto)' : ' (Informativo · pago aparte)'}">${mov > 0 ? money(mov) : '—'}</td>
                <td class="num pl-col-ing">${money(x.total_ingresos)}</td>
                <td class="num pl-col-desc" title="ONP: ${money(x.onp_monto)} | AFP Fondo: ${money(x.afp_fondo)} | Seguro: ${money(x.afp_seguro)} | Com: ${money(x.afp_comision)} | 5ta: ${money(x.renta_5ta)}">${money(x.total_descuentos_ley)}</td>
                <td class="num pl-col-desc" title="${esc(x.desc_equipos_detalle || '')}${x.desc_dominical > 0 ? ' | Dominical faltas F: ' + money(x.desc_dominical) : ''}${x.desc_tardanzas > 0 ? ' | Tardanzas/Permisos: ' + money(x.desc_tardanzas) : ''}">
                    ${x.desc_equipos_moviles > 0 ? money(x.desc_equipos_moviles) : '—'}
                    ${x.desc_dominical > 0 ? `<div style="font-size:.68rem;color:#b91c1c;font-weight:700;">Dom:${money(x.desc_dominical)}</div>` : ''}
                    ${x.desc_tardanzas > 0 ? `<div style="font-size:.68rem;color:#d97706;font-weight:700;">Tard:${money(x.desc_tardanzas)}</div>` : ''}
                </td>
                <td class="num pl-col-net" title="Neto total: ${money(x.neto_total)} | Cta Vac descontado: ${money(x.pago_cuenta_vacaciones)} | Total Desc.: ${money(x.total_descuentos)}">${money(x.neto_fin_mes)}</td>
                <td class="num">${money(x.essalud_empleador)}</td>
                <td class="ctr" style="white-space:nowrap;">
                    <button type="button" class="pl-btn pl-btn-sm pl-act-edit" data-id="${x.id}" title="${esCerrada ? 'Ver detalle' : 'Editar montos / bonos / HE'}">
                        <i class="fas ${esCerrada ? 'fa-eye' : 'fa-pen'}"></i>
                    </button>
                    <button type="button" class="pl-btn pl-btn-sm pl-act-boleta" data-id="${x.id}" title="Ver vista previa de Boleta de Pago PLAME R08">
                        <i class="fas fa-receipt"></i>
                    </button>
                    <button type="button" class="pl-btn pl-btn-sm pl-act-boleta-pdf" data-id="${x.id}" style="color:#dc2626;border-color:#fecaca;background:#fef2f2;" title="Descargar Boleta PDF individual (Formato R08)">
                        <i class="fas fa-file-pdf"></i>
                    </button>
                </td>
            </tr>`;
        }).join('');

        const tot = (d && d.totales) || {};
        return `
            <div class="pl-filters" style="justify-content:space-between;">
                <div style="display:flex;flex-wrap:wrap;gap:8px;flex:1;min-width:260px;">
                    <div class="pl-search-box">
                        <i class="fas fa-search"></i>
                        <input type="text" id="pl-buscar" placeholder="Buscar al instante por nombre, DNI, cargo, área o banco..." value="${esc(state.busqueda)}">
                    </div>
                    <select class="pl-select" id="pl-filtro-modalidad">
                        <option value="">Oficina + Campo (${tot.trabajadores || (d.items || []).length})</option>
                        <option value="OFICINA" ${state.filtroModalidad === 'OFICINA' ? 'selected' : ''}>Solo Oficina — Control Asist. (${tot.total_oficina || 0})</option>
                        <option value="CAMPO" ${state.filtroModalidad === 'CAMPO' ? 'selected' : ''}>Solo Campo — Supervisor (${tot.total_campo || 0})</option>
                    </select>
                    <select class="pl-select" id="pl-filtro-area">
                        <option value="">Todas las áreas (${(d.areas || []).length})</option>
                        ${(d.areas || []).map(a => `<option value="${esc(a)}" ${state.filtroArea === a ? 'selected' : ''}>${esc(a)}</option>`).join('')}
                    </select>
                    <select class="pl-select" id="pl-filtro-pension">
                        <option value="">Todos los regímenes</option>
                        <option value="ONP" ${state.filtroPension === 'ONP' ? 'selected' : ''}>Solo ONP</option>
                        <option value="AFP" ${state.filtroPension === 'AFP' ? 'selected' : ''}>Todas las AFP</option>
                        <option value="AFP_INTEGRA" ${state.filtroPension === 'AFP_INTEGRA' ? 'selected' : ''}>AFP Integra</option>
                        <option value="AFP_PRIMA" ${state.filtroPension === 'AFP_PRIMA' ? 'selected' : ''}>AFP Prima</option>
                        <option value="AFP_PROFUTURO" ${state.filtroPension === 'AFP_PROFUTURO' ? 'selected' : ''}>AFP Profuturo</option>
                        <option value="AFP_HABITAT" ${state.filtroPension === 'AFP_HABITAT' ? 'selected' : ''}>AFP Habitat</option>
                    </select>
                </div>
                ${!esCerrada ? `
                    <button type="button" class="pl-btn pl-btn-warn pl-btn-sm" id="pl-btn-bonos-rapido" title="Ingresar o modificar Bonos de Gerencia, Adelantos y Otros Descuentos en lote para toda la planilla">
                        <i class="fas fa-gift"></i> Bonos / Ajustes Rápidos${tot.con_bono > 0 ? ` (${tot.con_bono})` : ''}
                    </button>
                ` : ''}
            </div>
            <div class="pl-table-wrap">
                <table class="pl-table">
                    <thead>
                        <tr>
                            <th>Colaborador / Área</th>
                            <th class="ctr">Pensión</th>
                            <th class="ctr">Días</th>
                            <th class="num">Sueldo / DM</th>
                            <th class="num">Asig. Fam.</th>
                            <th class="num">HE + Dom/Fer</th>
                            <th class="num">Vac. Gozadas</th>
                            <th class="num">Bonos</th>
                            <th class="num" title="${movEnNeto ? 'Incluido en Total Ingresos y Neto' : 'Informativo: pago separado de la planilla contable'}">${movEnNeto ? 'Pas. + Viát.' : 'Pas.+Viát. (Inf.)'}</th>
                            <th class="num">Tot. Ingresos</th>
                            <th class="num">AFP/ONP/5ta</th>
                            <th class="num">Eq. / Dom.</th>
                            <th class="num">Neto Fin Mes</th>
                            <th class="num">EsSalud 9%</th>
                            <th class="ctr">Acciones</th>
                        </tr>
                    </thead>
                    <tbody id="pl-tbody-general">
                        ${rowsHtml || '<tr><td colspan="15" style="text-align:center;padding:28px;color:#64748b;">No hay colaboradores que coincidan con el filtro.</td></tr>'}
                    </tbody>
                    <tfoot>
                        <tr>
                            <td colspan="3">TOTALES VISIBLES (${items.length})</td>
                            <td class="num">${money(sumProp + sumDm)}${sumDm > 0 ? `<div style="font-size:.66rem;color:#7c3aed;">DM: ${money(sumDm)}</div>` : ''}</td>
                            <td class="num">${money(sumAf)}</td>
                            <td class="num">${money(sumHeDf)}</td>
                            <td class="num">${money(sumVac)}</td>
                            <td class="num">${money(sumBono)}</td>
                            <td class="num">${money(sumMov)}</td>
                            <td class="num">${money(sumIng)}</td>
                            <td class="num">${money(sumLey)}</td>
                            <td class="num">${money(sumEq)}</td>
                            <td class="num">${money(sumNet)}</td>
                            <td class="num">${money(sumEss)}</td>
                            <td></td>
                        </tr>
                    </tfoot>
                </table>
            </div>`;
    }

    function renderTabVacaciones(d) {
        const vacs = d.vacaciones || [];
        const etqs = (d.etiquetas_6m || []).join(' · ');
        let sumBruto = 0, sumVta = 0, sumDesc = 0, sumNeto = 0;

        const rows = vacs.map(x => {
            sumBruto += x.vacaciones_bruto;
            sumVta += x.venta_vac_monto;
            sumDesc += x.vac_desc_pension;
            sumNeto += x.vac_neto_adelanto;
            const diaria = (x.rem_computable_vac || 0) / 30;
            return `<tr>
                <td>
                    <div class="pl-emp-name">${esc(x.apellidos_nombres)}</div>
                    <div class="pl-emp-sub">${esc(x.dni)} · ${esc(x.area)} · Ing. ${esc(x.fecha_ingreso || '-')}</div>
                </td>
                <td class="ctr"><span class="pl-badge pl-badge-info">${x.dias_vacaciones}d</span>${x.dias_venta_vac > 0 ? ` <span class="pl-badge pl-badge-warn">Vta ${x.dias_venta_vac}d</span>` : ''}</td>
                <td class="num">${money(x.sueldo_basico)}</td>
                <td class="num">${x.asig_familiar > 0 ? money(x.asig_familiar) : '—'}</td>
                <td class="num" title="${x.meses_df_con_monto || 0} de 6 meses con monto">${x.prom_dom_fer_6m > 0 ? money(x.prom_dom_fer_6m) : '—'}</td>
                <td class="num" title="${x.meses_he_con_monto || 0} de 6 meses con monto">${x.prom_he_6m > 0 ? money(x.prom_he_6m) : '—'}</td>
                <td class="num"><b>${money(x.rem_computable_vac)}</b><div style="font-size:.7rem;color:#64748b;">${money(diaria)}/día</div></td>
                <td class="num pl-col-ing">${money(x.vacaciones_bruto)}</td>
                <td class="num">${x.venta_vac_monto > 0 ? money(x.venta_vac_monto) : '—'}</td>
                <td class="num pl-col-desc">${money(x.vac_desc_pension)}</td>
                <td class="num pl-col-net">${money(x.vac_neto_adelanto)}</td>
                <td><div style="font-size:.76rem;font-weight:700;">${esc(x.banco || 'Sin banco')}</div><div style="font-size:.72rem;color:#64748b;">${esc(x.numero_cuenta || x.cci || '-')}</div></td>
                <td class="ctr" style="white-space:nowrap;">
                    <button type="button" class="pl-btn pl-btn-sm pl-act-edit" data-id="${x.id}" title="Editar vacaciones / promedios"><i class="fas fa-pen"></i></button>
                    <button type="button" class="pl-btn pl-btn-sm pl-act-vac-pdf" data-id="${x.id}" style="color:#dc2626;border-color:#fecaca;background:#fef2f2;" title="Descargar Boleta de Vacaciones PDF (D.L. 713)"><i class="fas fa-file-pdf"></i></button>
                </td>
            </tr>`;
        }).join('');

        return `
            <div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:10px;margin-bottom:14px;">
                <div class="pl-note" style="flex:1;margin:0;">
                    <b>Cálculo D.L. 713:</b> Rem. Computable = <i>Básico + Asig. Familiar + Prom. Dom/Fer (6m) + Prom. Horas Extras (6m)</i> ÷ 30 × Días Gozados.
                    <br><small>Ventana de 6 meses previos evaluada: <b>${esc(etqs || 'Últimos 6 meses')}</b> · Regla activa: ≥${d.periodo.vac_regularidad_min} mes(es) con monto.</small>
                </div>
                <div style="display:flex;gap:8px;flex-wrap:wrap;">
                    <button type="button" class="pl-btn" id="pl-btn-hist-6m">
                        <i class="fas fa-clock-rotate-left"></i> Cargar Historial 6m Previo
                    </button>
                    <button type="button" class="pl-btn pl-btn-danger" id="pl-btn-exp-vac-pdf" title="Descargar todas las Boletas de Vacaciones (2 por hoja A4)">
                        <i class="fas fa-file-pdf"></i> Boletas Vacaciones PDF
                    </button>
                    <button type="button" class="pl-btn pl-btn-success" id="pl-btn-exp-vac">
                        <i class="fas fa-file-excel"></i> Exportar Planilla Vacaciones
                    </button>
                </div>
            </div>
            <div class="pl-table-wrap">
                <table class="pl-table">
                    <thead>
                        <tr>
                            <th>Colaborador</th>
                            <th class="ctr">Días Vac.</th>
                            <th class="num">Básico</th>
                            <th class="num">Asig. Fam.</th>
                            <th class="num">Prom. Dom/Fer 6m</th>
                            <th class="num">Prom. HE 6m</th>
                            <th class="num">Rem. Computable</th>
                            <th class="num">Vac. Gozadas Bruto</th>
                            <th class="num">Vta Vac.</th>
                            <th class="num">AFP/ONP Vac.</th>
                            <th class="num">Pago a Cta Neto (AO)</th>
                            <th>Cuenta Bancaria</th>
                            <th class="ctr">Editar</th>
                        </tr>
                    </thead>
                    <tbody>
                        ${rows || '<tr><td colspan="13" style="text-align:center;padding:30px;color:#64748b;">Ningún colaborador registró días de vacaciones (código V) en este ciclo.</td></tr>'}
                    </tbody>
                    ${vacs.length ? `<tfoot>
                        <tr>
                            <td colspan="7">TOTALES LIQUIDACIÓN DE VACACIONES (${vacs.length} colaboradores)</td>
                            <td class="num">${money(sumBruto)}</td>
                            <td class="num">${money(sumVta)}</td>
                            <td class="num">${money(sumDesc)}</td>
                            <td class="num">${money(sumNeto)}</td>
                            <td colspan="2"></td>
                        </tr>
                    </tfoot>` : ''}
                </table>
            </div>`;
    }

    function renderTabMovilidad(d) {
        const cfg = (d && d.config) || state.config || {};
        const tot = (d && d.totales) || {};
        const esCerrada = d.periodo.estado === 'CERRADA';
        const rmv = Number(cfg.rmv || 1130);
        const tope4 = Number((rmv * 0.04).toFixed(2));
        const q = state.busqueda.trim().toLowerCase();

        const excedeTope = (x) => {
            const dp = Number(x.dias_pasajes || 0);
            const pas = Number(x.pasajes || 0);
            return dp > 0 && pas > 0 && (pas / dp) > tope4 + 0.005;
        };

        const items = (d.items || []).filter(x => {
            if (state.filtroArea && x.area !== state.filtroArea) return false;
            const pas = Number(x.pasajes || 0);
            const via = Number(x.viaticos || 0);
            const reg = Number(x.regularizacion_movilidad || 0);
            const tm = Number(x.total_movilidad || (pas + via + reg));
            if (state.filtroMovTipo === 'con_monto' && !(pas > 0 || via > 0 || Math.abs(reg) > 0.005 || Math.abs(tm) > 0.005)) return false;
            if (state.filtroMovTipo === 'viaticos' && !(via > 0)) return false;
            if (state.filtroMovTipo === 'reg' && !(Math.abs(reg) > 0.005)) return false;
            if (state.filtroMovTipo === 'alerta_tope' && !excedeTope(x)) return false;
            if (q) {
                const hay = (x.apellidos_nombres + ' ' + x.dni + ' ' + x.cargo + ' ' + x.area + ' ' + (x.rutas_movilidad || '') + ' ' + (x.obs_movilidad || '')).toLowerCase();
                if (!hay.includes(q)) return false;
            }
            return true;
        });

        let sPas = 0, sVia = 0, sReg = 0, sTot = 0;
        const rowsHtml = items.map((x, idx) => {
            const pas = Number(x.pasajes || 0);
            const via = Number(x.viaticos || 0);
            const reg = Number(x.regularizacion_movilidad || 0);
            const tm = Number(x.total_movilidad != null ? x.total_movilidad : (pas + via + reg));
            const dp = Number(x.dias_pasajes || 0);
            const dv = Number(x.dias_viaticos || 0);
            const promD = (dp > 0 && pas > 0) ? (pas / dp) : 0;
            const alerta = excedeTope(x);

            sPas += pas; sVia += via; sReg += reg; sTot += tm;

            const badgeTope = pas <= 0
                ? '<span style="font-size:.7rem;color:#64748b;">Solo Viát./Reg.</span>'
                : (dp <= 0
                    ? '<span style="font-size:.7rem;color:#64748b;">Monto manual</span>'
                    : (alerta
                        ? `<span class="pl-badge pl-badge-warn" title="Promedio S/ ${promD.toFixed(2)}/día supera el 4% RMV (S/ ${tope4.toFixed(2)}/día)">⚠ ${money(promD)}/d</span>`
                        : `<span class="pl-badge" style="background:#dcfce7;color:#166534;" title="Dentro del límite tributario SUNAT 4% RMV (S/ ${tope4.toFixed(2)}/día)">✓ ${money(promD)}/d</span>`));

            return `<tr>
                <td class="ctr" style="color:#64748b;font-weight:700;">${idx + 1}</td>
                <td>
                    <div class="pl-emp-name">${esc(x.apellidos_nombres)}</div>
                    <div class="pl-emp-sub">${esc(x.dni)} · ${esc(x.cargo || '-')}</div>
                    ${(x.rutas_movilidad || x.obs_movilidad) ? `<div style="font-size:.69rem;color:#0f766e;margin-top:1px;" title="${esc(x.rutas_movilidad || '')} ${esc(x.obs_movilidad || '')}"><i class="fas fa-route"></i> ${esc((x.obs_movilidad || x.rutas_movilidad || '').slice(0, 56))}</div>` : ''}
                </td>
                <td><span class="pl-badge pl-badge-info">${esc(x.area || '-')}</span></td>
                <td class="num">
                    ${pas > 0 ? `<b>${money(pas)}</b>${dp > 0 ? `<div style="font-size:.68rem;color:#64748b;">${dp} día(s)</div>` : ''}` : '—'}
                </td>
                <td class="num">
                    ${via > 0 ? `<b>${money(via)}</b>${dv > 0 ? `<div style="font-size:.68rem;color:#64748b;">${dv} día(s)</div>` : ''}` : '—'}
                </td>
                <td class="num" style="color:${reg < 0 ? '#dc2626' : (reg > 0 ? '#0369a1' : '#64748b')};font-weight:${Math.abs(reg) > 0.005 ? '700' : '400'};" title="${esc(x.obs_movilidad || '')}">
                    ${Math.abs(reg) > 0.005 ? money(reg) : '—'}
                </td>
                <td class="num" style="font-weight:800;color:#0f766e;background:#f0fdfa;">${money(tm)}</td>
                <td class="ctr">${badgeTope}</td>
                <td>
                    <div style="font-size:.75rem;font-weight:700;">${esc(x.banco || 'Sin banco')}</div>
                    <div style="font-size:.71rem;color:#64748b;">${esc(x.numero_cuenta || x.cci || '-')}</div>
                </td>
                <td class="ctr" style="white-space:nowrap;">
                    <button type="button" class="pl-btn pl-btn-sm pl-act-mov-ver" data-id="${x.id}" title="Ver vista previa y opciones de Boleta de Pasajes / Viáticos">
                        <i class="fas fa-receipt"></i>
                    </button>
                    <button type="button" class="pl-btn pl-btn-sm pl-act-mov-pdf" data-id="${x.id}" style="color:#0f766e;border-color:#99f6e4;background:#f0fdfa;" title="Descargar Boleta PDF de Pasajes y Viáticos (Art. 37° LIR)">
                        <i class="fas fa-file-pdf"></i>
                    </button>
                </td>
            </tr>`;
        }).join('');

        return `
            <div class="pl-note" style="margin-bottom:14px;border-left-color:#0f766e;background:#f0fdfa;color:#115e59;">
                <i class="fas fa-bus"></i> <b>Planilla de Pasajes y Viáticos (Pago independiente al sueldo mensual):</b> Condición de trabajo no afecta a AFP/ONP/EsSalud/Renta 5ta (<i>Art. 37° inc. a1 TUO LIR</i>). Tope tributario referencial diario de movilidad sin comprobante (4% RMV): <b>${money(tope4)}/día</b>.
            </div>

            <div class="pl-kpis" style="margin-bottom:14px;">
                <div class="pl-kpi">
                    <span class="pl-kpi-lbl">Colab. con Movilidad</span>
                    <span class="pl-kpi-val">${tot.con_movilidad || 0}</span>
                    <span class="pl-kpi-sub">Orden alfabético A → Z por apellido</span>
                </div>
                <div class="pl-kpi kpi-ing">
                    <span class="pl-kpi-lbl">Total Pasajes</span>
                    <span class="pl-kpi-val">${money(tot.pasajes || 0)}</span>
                    <span class="pl-kpi-sub">Consolidado desde Asistencias</span>
                </div>
                <div class="pl-kpi kpi-eq">
                    <span class="pl-kpi-lbl">Total Viáticos</span>
                    <span class="pl-kpi-val">${money(tot.viaticos || 0)}</span>
                    <span class="pl-kpi-sub">Sustento de alimentación / ruta</span>
                </div>
                <div class="pl-kpi">
                    <span class="pl-kpi-lbl">Regularizaciones</span>
                    <span class="pl-kpi-val">${money(tot.regularizacion_movilidad || 0)}</span>
                    <span class="pl-kpi-sub">Reintegros / ajustes meses previos</span>
                </div>
                <div class="pl-kpi kpi-net" style="border-left-color:#0f766e;">
                    <span class="pl-kpi-lbl">Total a Pagar (Pago Aparte)</span>
                    <span class="pl-kpi-val" style="color:#0f766e;">${money(tot.total_movilidad || 0)}</span>
                    <span class="pl-kpi-sub">Pasajes + Viáticos + Regularización</span>
                </div>
            </div>

            <div class="pl-filters" style="justify-content:space-between;">
                <div style="display:flex;flex-wrap:wrap;gap:8px;flex:1;min-width:260px;">
                    <div class="pl-search-box" style="max-width:280px;">
                        <i class="fas fa-search"></i>
                        <input type="text" id="pl-buscar" placeholder="Buscar por apellido, DNI, área o ruta..." value="${esc(state.busqueda)}">
                    </div>
                    <select class="pl-select" id="pl-filtro-area">
                        <option value="">Todas las áreas (${(d.areas || []).length})</option>
                        ${(d.areas || []).map(a => `<option value="${esc(a)}" ${state.filtroArea === a ? 'selected' : ''}>${esc(a)}</option>`).join('')}
                    </select>
                    <select class="pl-select" id="pl-mov-filtro">
                        <option value="con_monto" ${state.filtroMovTipo === 'con_monto' ? 'selected' : ''}>Con Pasajes / Viáticos (${tot.con_movilidad || 0})</option>
                        <option value="viaticos" ${state.filtroMovTipo === 'viaticos' ? 'selected' : ''}>Solo con Viáticos</option>
                        <option value="reg" ${state.filtroMovTipo === 'reg' ? 'selected' : ''}>Solo con Regularización</option>
                        <option value="alerta_tope" ${state.filtroMovTipo === 'alerta_tope' ? 'selected' : ''}>Alerta Tope SUNAT 4% RMV</option>
                        <option value="todos" ${state.filtroMovTipo === 'todos' ? 'selected' : ''}>Todos los colaboradores (${(d.items || []).length})</option>
                    </select>
                </div>
                <div style="display:flex;flex-wrap:wrap;gap:6px;">
                    ${!esCerrada ? `
                        <button type="button" class="pl-btn pl-btn-warn pl-btn-sm" id="pl-btn-mov-rapido" title="Editar Pasajes, Viáticos, Regularizaciones y Motivos en lote">
                            <i class="fas fa-pen-to-square"></i> Regularizaciones / Editar
                        </button>
                    ` : ''}
                    <button type="button" class="pl-btn pl-btn-success pl-btn-sm" id="pl-btn-exp-mov-excel" title="Descargar Excel Planilla de Pasajes y Viáticos (Consolidado + Áreas + Banco)">
                        <i class="fas fa-file-excel"></i> Excel Pasajes y Viáticos
                    </button>
                    <button type="button" class="pl-btn pl-btn-danger pl-btn-sm" id="pl-btn-mov-boletas" title="Descargar Boletas / Sustentos SUNAT PDF (2 por hoja A4, Original+Cargo o ZIP)">
                        <i class="fas fa-file-pdf"></i> Boletas Movilidad PDF
                    </button>
                </div>
            </div>

            <div class="pl-table-wrap">
                <table class="pl-table">
                    <thead>
                        <tr>
                            <th class="ctr" style="width:38px;">N°</th>
                            <th>Colaborador / Cargo / Ruta</th>
                            <th>Área</th>
                            <th class="num">Pasajes</th>
                            <th class="num">Viáticos</th>
                            <th class="num">Regularización</th>
                            <th class="num">Total Pago</th>
                            <th class="ctr" title="Control referencial SUNAT: 4% RMV diario">Tope 4% RMV</th>
                            <th>Banco / Cuenta</th>
                            <th class="ctr">Boleta PDF</th>
                        </tr>
                    </thead>
                    <tbody>
                        ${rowsHtml || '<tr><td colspan="10" style="text-align:center;padding:28px;color:#64748b;">No hay registros de pasajes o viáticos para ese filtro.</td></tr>'}
                    </tbody>
                    ${items.length ? `<tfoot>
                        <tr>
                            <td colspan="3">TOTALES VISIBLES (${items.length} COLABORADORES)</td>
                            <td class="num">${money(sPas)}</td>
                            <td class="num">${money(sVia)}</td>
                            <td class="num">${money(sReg)}</td>
                            <td class="num" style="color:#0f766e;font-weight:800;">${money(sTot)}</td>
                            <td colspan="3"></td>
                        </tr>
                    </tfoot>` : ''}
                </table>
            </div>`;
    }

    function renderTabComparativoCA(d) {
        const cfg = (d && d.config) || state.config || {};
        const tot = (d && d.totales) || {};
        const esCerrada = d.periodo.estado === 'CERRADA';
        const swT = Number(cfg.ca_aplicar_tardanzas || 0) === 1;
        const swP = Number(cfg.ca_aplicar_permisos_deuda || 0) === 1;
        const swH = Number(cfg.ca_aplicar_he_banco || 0) === 1;

        const tieneEventoCA = (x) =>
            (Number(x.ca_min_tardanza || 0) + Number(x.ca_min_salida_antes || 0)
             + Number(x.ca_min_permiso_sg || 0) + Number(x.ca_min_deuda_vencida || 0)
             + Number(x.ca_min_compensados || 0)) > 0
            || (Number(x.ca_he_25_sug || 0) + Number(x.ca_he_35_sug || 0)) > 0
            || Math.abs(Number(x.ca_diferencia_neto || 0)) >= 0.01
            || Number(x.desc_tardanzas || 0) > 0;

        const soloOficinaTodos = (d.items || []).filter(x => (x.modalidad_asistencia || 'CAMPO') === 'OFICINA');
        const cantCampo = (d.items || []).length - soloOficinaTodos.length;
        const qCa = state.busqueda.trim().toLowerCase();
        let items = soloOficinaTodos.filter(x => {
            if (!qCa) return true;
            const hay = (x.apellidos_nombres + ' ' + x.dni + ' ' + x.cargo + ' ' + x.area).toLowerCase();
            return hay.includes(qCa);
        });
        if (state.filtroCaSoloDif) items = items.filter(tieneEventoCA);

        let sumTard = 0, sumPd = 0, sumOf = 0, sumSim = 0, sumDif = 0;
        const rowsHtml = items.map(x => {
            const minT = Number(x.ca_min_tardanza || 0);
            const minSa = Number(x.ca_min_salida_antes || 0);
            const minP = Number(x.ca_min_permiso_sg || 0);
            const minDv = Number(x.ca_min_deuda_vencida || 0);
            const minComp = Number(x.ca_min_compensados || 0);
            const dTard = Number(x.ca_desc_tard_sug || 0);
            const dPd = Number(x.ca_desc_perm_deuda_sug || 0);
            const h25 = Number(x.ca_he_25_sug || 0);
            const h35 = Number(x.ca_he_35_sug || 0);
            const dif = Number(x.ca_diferencia_neto || 0);

            sumTard += dTard;
            sumPd += dPd;
            sumOf += Number(x.neto_fin_mes || 0);
            sumSim += Number(x.ca_neto_simulado || 0);
            sumDif += dif;

            const difColor = Math.abs(dif) < 0.01 ? '#64748b' : (dif < 0 ? '#dc2626' : '#059669');
            const difSign = dif > 0.005 ? '+' : '';
            const tieneAlgo = tieneEventoCA(x);
            const yaIgualado = Math.abs(dif) < 0.01;

            return `<tr>
                <td>
                    <div class="pl-emp-name">${esc(x.apellidos_nombres)}</div>
                    <div class="pl-emp-sub">${esc(x.dni)} · ${esc(x.area || '-')}</div>
                </td>
                <td class="num" title="Tardanzas: ${minT} min | Salidas antes: ${minSa} min">
                    ${(minT + minSa) > 0
                        ? `<div style="font-weight:700;color:#b91c1c;">${money(dTard)}</div><div style="font-size:.7rem;color:#64748b;">Tard:${fmtMin(minT)}${minSa > 0 ? ' · Sal:' + fmtMin(minSa) : ''}</div>`
                        : '—'}
                </td>
                <td class="num" title="Permisos s/goce por horas: ${minP} min | Deuda vencida banco horas: ${minDv} min">
                    ${(minP + minDv) > 0
                        ? `<div style="font-weight:700;color:#c2410c;">${money(dPd)}</div><div style="font-size:.7rem;color:#64748b;">${minP > 0 ? 'Perm:' + fmtMin(minP) : ''}${minP > 0 && minDv > 0 ? ' · ' : ''}${minDv > 0 ? 'Deuda:' + fmtMin(minDv) : ''}</div>`
                        : '—'}
                </td>
                <td class="ctr" title="HE 25%: ${h25}h | HE 35%: ${h35}h | Compensado: ${minComp} min">
                    ${(h25 + h35) > 0
                        ? `<span class="pl-badge pl-badge-info">${h25 > 0 ? h25 + 'h@25%' : ''}${h25 > 0 && h35 > 0 ? ' + ' : ''}${h35 > 0 ? h35 + 'h@35%' : ''}</span>`
                        : '—'}
                    ${minComp > 0 ? `<div style="font-size:.69rem;color:#0f766e;margin-top:2px;">Comp: ${fmtMin(minComp)}</div>` : ''}
                </td>
                <td class="num">
                    <div style="font-size:.76rem;color:#334155;">Desc: <b>${money(x.desc_tardanzas || 0)}</b></div>
                    <div style="font-size:.71rem;color:#64748b;">HE: ${Number(x.horas_he_25 || 0)}h / ${Number(x.horas_he_35 || 0)}h</div>
                </td>
                <td class="num"><b>${money(x.neto_fin_mes)}</b></td>
                <td class="num" style="font-weight:700;color:#0f766e;">${money(x.ca_neto_simulado)}</td>
                <td class="num" style="font-weight:800;color:${difColor};">${difSign}${money(dif)}</td>
                <td class="ctr" style="white-space:nowrap;">
                    ${!esCerrada && !yaIgualado ? `
                        <button type="button" class="pl-btn pl-btn-primary pl-btn-sm pl-ca-apply-row" data-id="${x.id}" title="Aplicar descuentos y HE de Control de Asistencia a este colaborador">
                            <i class="fas fa-check"></i> Aplicar
                        </button>
                    ` : (tieneAlgo && yaIgualado ? '<span class="pl-badge pl-badge-info" style="background:#dcfce7;color:#166534;">✓ Igualado</span>' : '—')}
                    <button type="button" class="pl-btn pl-btn-sm pl-act-edit" data-id="${x.id}" title="Editar fila manual">
                        <i class="fas fa-pen"></i>
                    </button>
                </td>
            </tr>`;
        }).join('');

        const badgeSw = (on, lbl) => `<span class="pl-badge" style="background:${on ? '#dcfce7' : '#fef3c7'};color:${on ? '#166534' : '#92400e'};border:1px solid ${on ? '#bbf7d0' : '#fde68a'};">
            <i class="fas ${on ? 'fa-toggle-on' : 'fa-eye'}"></i> ${lbl}: <b>${on ? 'AUTOMÁTICO' : 'MARCHA BLANCA'}</b>
        </span>`;

        const difTot = Number(tot.ca_diferencia_neto || 0);
        const difTotColor = Math.abs(difTot) < 0.01 ? '#475569' : (difTot < 0 ? '#dc2626' : '#059669');

        return `
            <div class="pl-note" style="margin-bottom:12px;border-left-color:#0284c7;background:#f0f9ff;color:#0c4a6e;">
                <i class="fas fa-building-user"></i> <b>Alcance exclusivo Personal de Oficina (${soloOficinaTodos.length}):</b> Solo los colaboradores de <b>Oficina</b> (que marcan en Control de Asistencia) se evalúan aquí. Los <b>${cantCampo} colaboradores de Campo</b> se liquidan directamente en la misma <b>Planilla General</b> usando las asistencias del supervisor y bonos manuales de RRHH.
            </div>
            <div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:10px;margin-bottom:14px;padding:12px 14px;background:#f8fafc;border:1px solid #e2e8f0;border-radius:12px;">
                <div style="display:flex;flex-wrap:wrap;gap:6px;align-items:center;">
                    <span style="font-size:.78rem;font-weight:700;color:#334155;margin-right:4px;"><i class="fas fa-sliders"></i> Modo actual:</span>
                    ${badgeSw(swT, 'Tardanzas')}
                    ${badgeSw(swP, 'Permisos/Deuda')}
                    ${badgeSw(swH, 'HE Banco Horas')}
                </div>
                <button type="button" class="pl-btn pl-btn-sm" id="pl-ca-go-cfg">
                    <i class="fas fa-gear"></i> Configurar Interruptores
                </button>
            </div>

            <div class="pl-kpis" style="margin-bottom:14px;">
                <div class="pl-kpi">
                    <span class="pl-kpi-lbl">Colab. con Diferencia CA</span>
                    <span class="pl-kpi-val">${tot.ca_con_impacto || 0}</span>
                    <span class="pl-kpi-sub">Con tardanzas, permisos s/g, deuda o HE</span>
                </div>
                <div class="pl-kpi kpi-desc">
                    <span class="pl-kpi-lbl">Desc. Tardanzas + Sal. Antes</span>
                    <span class="pl-kpi-val">${money(tot.ca_desc_tard_sug || 0)}</span>
                    <span class="pl-kpi-sub">Tarifa legal: Básico ÷ 240h</span>
                </div>
                <div class="pl-kpi kpi-eq">
                    <span class="pl-kpi-lbl">Permisos S/G + Deuda Venc.</span>
                    <span class="pl-kpi-val">${money(tot.ca_desc_perm_deuda_sug || 0)}</span>
                    <span class="pl-kpi-sub">Horas sin goce / deudas &gt; plazo</span>
                </div>
                <div class="pl-kpi kpi-net">
                    <span class="pl-kpi-lbl">Impacto Neto (Real CA − Oficial)</span>
                    <span class="pl-kpi-val" style="color:${difTotColor};">${difTot > 0.005 ? '+' : ''}${money(difTot)}</span>
                    <span class="pl-kpi-sub">Oficial ${money(tot.neto_fin_mes || 0)} → Real ${money(tot.ca_neto_simulado || 0)}</span>
                </div>
            </div>

            <div class="pl-filters" style="justify-content:space-between;">
                <div style="display:flex;flex-wrap:wrap;gap:8px;flex:1;min-width:260px;">
                    <div class="pl-search-box" style="max-width:300px;">
                        <i class="fas fa-search"></i>
                        <input type="text" id="pl-buscar" placeholder="Buscar colaborador, DNI o área..." value="${esc(state.busqueda)}">
                    </div>
                    <select class="pl-select" id="pl-ca-solo-dif">
                        <option value="1" ${state.filtroCaSoloDif ? 'selected' : ''}>Solo Oficina con eventos / diferencias</option>
                        <option value="0" ${!state.filtroCaSoloDif ? 'selected' : ''}>Todo personal de Oficina (${soloOficinaTodos.length})</option>
                    </select>
                </div>
                ${!esCerrada ? `
                    <div style="display:flex;flex-wrap:wrap;gap:6px;">
                        <button type="button" class="pl-btn pl-btn-sm pl-ca-bulk" data-modo="descuentos" title="Aplica tardanzas, salidas antes, permisos sin goce y deuda vencida a todos los colaboradores">
                            <i class="fas fa-clock"></i> Aplicar Tard./Permisos
                        </button>
                        <button type="button" class="pl-btn pl-btn-sm pl-ca-bulk" data-modo="he" title="Aplica HE 25% y 35% netas (descontando compensaciones) del Banco de Horas">
                            <i class="fas fa-business-time"></i> Aplicar HE Netas
                        </button>
                        <button type="button" class="pl-btn pl-btn-primary pl-btn-sm pl-ca-bulk" data-modo="todo" title="Aplica todo Control de Asistencia (descuentos + HE netas) a la planilla oficial">
                            <i class="fas fa-bolt"></i> Aplicar Todo a Planilla
                        </button>
                        <button type="button" class="pl-btn pl-btn-danger pl-btn-sm pl-ca-bulk" data-modo="limpiar" title="Revierte descuentos por tardanza y horas extras a S/ 0.00">
                            <i class="fas fa-rotate-left"></i> Revertir a 0
                        </button>
                    </div>
                ` : ''}
            </div>

            <div class="pl-table-wrap">
                <table class="pl-table">
                    <thead>
                        <tr>
                            <th>Colaborador / Área</th>
                            <th class="num">Tard. + Sal. Antes</th>
                            <th class="num">Perm. S/G + Deuda</th>
                            <th class="ctr">HE Netas / Comp.</th>
                            <th class="num">Aplicado Oficial</th>
                            <th class="num">Neto Oficial</th>
                            <th class="num">Neto Real CA</th>
                            <th class="num">Diferencia</th>
                            <th class="ctr">Acción</th>
                        </tr>
                    </thead>
                    <tbody>
                        ${rowsHtml || '<tr><td colspan="9" style="text-align:center;padding:30px;color:#64748b;">No se registraron tardanzas, permisos por horas, deudas vencidas ni horas extras en Control de Asistencia para este periodo (o cambia el filtro a "Mostrar todos").</td></tr>'}
                    </tbody>
                    ${items.length ? `<tfoot>
                        <tr>
                            <td>TOTALES VISIBLES (${items.length})</td>
                            <td class="num">${money(sumTard)}</td>
                            <td class="num">${money(sumPd)}</td>
                            <td></td>
                            <td></td>
                            <td class="num">${money(sumOf)}</td>
                            <td class="num">${money(sumSim)}</td>
                            <td class="num" style="color:${Math.abs(sumDif) < 0.01 ? '#475569' : (sumDif < 0 ? '#dc2626' : '#059669')};">${sumDif > 0.005 ? '+' : ''}${money(sumDif)}</td>
                            <td></td>
                        </tr>
                    </tfoot>` : ''}
                </table>
            </div>`;
    }

    function renderTabEquiposAreas(d) {
        const items = d.items || [];
        const conEq = items.filter(x => x.desc_equipos_moviles > 0);
        const porArea = {};
        items.forEach(x => {
            const ar = x.area || 'SIN ÁREA';
            if (!porArea[ar]) porArea[ar] = { n: 0, ing: 0, mov: 0, vac: 0, ley: 0, eq: 0, net: 0, ess: 0 };
            const s = porArea[ar];
            s.n++;
            s.ing += x.total_ingresos;
            s.mov += x.pasajes + x.viaticos;
            s.vac += x.vacaciones_bruto;
            s.ley += x.total_descuentos_ley;
            s.eq += x.desc_equipos_moviles;
            s.net += x.neto_fin_mes;
            s.ess += x.essalud_empleador;
        });

        const eqRows = conEq.map(x => `<tr>
            <td><b>${esc(x.apellidos_nombres)}</b><div class="pl-emp-sub">${esc(x.dni)} · ${esc(x.area)}</div></td>
            <td style="font-size:.8rem;color:#334155;">${esc(x.desc_equipos_detalle || 'Descuento manual')}</td>
            <td class="num pl-col-desc">${money(x.desc_equipos_moviles)}</td>
            <td class="num pl-col-net">${money(x.neto_fin_mes)}</td>
        </tr>`).join('');

        const arRows = Object.keys(porArea).sort().map(ar => {
            const s = porArea[ar];
            return `<tr>
                <td><b>${esc(ar)}</b></td>
                <td class="ctr">${s.n}</td>
                <td class="num">${money(s.ing)}</td>
                <td class="num">${money(s.mov)}</td>
                <td class="num">${money(s.vac)}</td>
                <td class="num">${money(s.ley)}</td>
                <td class="num">${money(s.eq)}</td>
                <td class="num pl-col-net">${money(s.net)}</td>
                <td class="num">${money(s.ess)}</td>
                <td class="num"><b>${money(s.ing + s.ess)}</b></td>
            </tr>`;
        }).join('');

        return `
            <h4 style="margin:0 0 10px;color:#0f172a;font-size:.95rem;"><i class="fas fa-mobile-screen-button" style="color:#d97706;"></i> Cuotas de Equipos Móviles en este Periodo (${conEq.length})</h4>
            <div class="pl-table-wrap" style="margin-bottom:20px;">
                <table class="pl-table" style="min-width:680px;">
                    <thead><tr><th>Colaborador</th><th>Detalle de Incidencia y Cuota</th><th class="num">Descuento Periodo</th><th class="num">Neto Fin Mes</th></tr></thead>
                    <tbody>${eqRows || '<tr><td colspan="4" style="text-align:center;padding:20px;color:#64748b;">No hay descuentos pendientes de Equipos Móviles para este periodo.</td></tr>'}</tbody>
                </table>
            </div>
            <h4 style="margin:0 0 10px;color:#0f172a;font-size:.95rem;"><i class="fas fa-chart-pie" style="color:#0891b2;"></i> Resumen Financiero por Área</h4>
            <div class="pl-table-wrap">
                <table class="pl-table" style="min-width:860px;">
                    <thead>
                        <tr>
                            <th>Área</th><th class="ctr">Colab.</th><th class="num">Ingresos</th>
                            <th class="num">Pas.+Viát.</th><th class="num">Vac. Bruto</th>
                            <th class="num">AFP/ONP/5ta</th><th class="num">Desc. Eq.</th>
                            <th class="num">Neto Fin Mes</th><th class="num">EsSalud 9%</th><th class="num">Costo Empresa</th>
                        </tr>
                    </thead>
                    <tbody>${arRows}</tbody>
                </table>
            </div>`;
    }

    function renderTabConfig() {
        const c = state.config || {};
        const logoUrl = c.logo_empresa_ruta ? ('/static/' + String(c.logo_empresa_ruta).replace(/^\/+/, '')) : '';
        const firmaUrl = c.firma_empleador_ruta ? ('/static/' + String(c.firma_empleador_ruta).replace(/^\/+/, '')) : '';
        return `
            <div class="pl-note" style="margin-bottom:16px;">
                <i class="fas fa-building"></i> <b>Configuración Multi-Empresa:</b> Los datos corporativos, logo y firma que configures aquí se aplican automáticamente en las <b>Boletas de Pago PDF (R08)</b>, <b>Boletas de Vacaciones</b>, <b>Excel Contable / Banco</b> y <b>Actas de Equipos Móviles</b>.
            </div>
            <form id="pl-form-config">
                <div class="pl-form-sec">1. Datos de la Empresa e Identidad Corporativa</div>
                <div class="pl-grid-4" style="margin:12px 0 14px;">
                    <div class="pl-field" style="grid-column: span 2;">
                        <label>Razón Social *</label>
                        <input type="text" name="razon_social" value="${esc(c.razon_social || '')}" placeholder="Ej: CONSORCIO ECMAN - RADIAN S.A.C." required>
                    </div>
                    <div class="pl-field">
                        <label>Nombre Comercial (Opcional)</label>
                        <input type="text" name="nombre_comercial" value="${esc(c.nombre_comercial || '')}" placeholder="Ej: TECHDITO">
                    </div>
                    <div class="pl-field">
                        <label>RUC (11 dígitos) *</label>
                        <input type="text" name="ruc" maxlength="15" value="${esc(c.ruc || '')}" placeholder="Ej: 20613269381" required>
                    </div>
                    <div class="pl-field" style="grid-column: span 2;">
                        <label>Dirección Fiscal / Domicilio</label>
                        <input type="text" name="direccion_fiscal" value="${esc(c.direccion_fiscal || '')}" placeholder="Ej: JR. NICARAGUA N° 208">
                    </div>
                    <div class="pl-field">
                        <label>Ciudad / Sede</label>
                        <input type="text" name="ciudad" value="${esc(c.ciudad || '')}" placeholder="Ej: Trujillo">
                    </div>
                    <div class="pl-field">
                        <label>Régimen Laboral</label>
                        <select name="regimen_laboral">
                            <option value="GENERAL" ${(c.regimen_laboral || 'GENERAL') === 'GENERAL' ? 'selected' : ''}>Régimen General (30 días vac./año)</option>
                            <option value="MYPE_PEQUENA" ${c.regimen_laboral === 'MYPE_PEQUENA' ? 'selected' : ''}>MYPE — Pequeña Empresa (15 días vac.)</option>
                            <option value="MYPE_MICRO" ${c.regimen_laboral === 'MYPE_MICRO' ? 'selected' : ''}>MYPE — Microempresa (15 días vac.)</option>
                        </select>
                    </div>
                    <div class="pl-field">
                        <label>Teléfono / Celular Empresa</label>
                        <input type="text" name="telefono_empresa" value="${esc(c.telefono_empresa || '')}" placeholder="Ej: (044) 123456 / 999888777">
                    </div>
                    <div class="pl-field">
                        <label>Correo RRHH / Administración</label>
                        <input type="email" name="correo_empresa" value="${esc(c.correo_empresa || '')}" placeholder="Ej: rrhh@empresa.com.pe">
                    </div>
                    <div class="pl-field">
                        <label>Representante Legal / Firmante</label>
                        <input type="text" name="firmante_nombre" value="${esc(c.firmante_nombre || '')}" placeholder="Ej: JUAN PÉREZ LÓPEZ">
                    </div>
                    <div class="pl-field">
                        <label>Cargo del Firmante</label>
                        <input type="text" name="firmante_cargo" value="${esc(c.firmante_cargo || '')}" placeholder="Ej: GERENTE GENERAL">
                    </div>
                    <div class="pl-field">
                        <label>DNI del Firmante (Opcional)</label>
                        <input type="text" name="firmante_dni" maxlength="12" value="${esc(c.firmante_dni || '')}" placeholder="Ej: 12345678">
                    </div>
                </div>

                <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(290px,1fr));gap:12px;margin:0 0 20px;">
                    <div style="border:1.5px dashed #cbd5e1;border-radius:12px;padding:12px 14px;background:#f8fafc;display:flex;align-items:center;gap:14px;">
                        <div style="width:92px;height:64px;border-radius:8px;border:1px solid #e2e8f0;background:#fff;display:flex;align-items:center;justify-content:center;overflow:hidden;flex-shrink:0;">
                            ${logoUrl
                                ? `<img src="${esc(logoUrl)}" alt="Logo Empresa" style="max-width:86px;max-height:58px;object-fit:contain;">`
                                : `<span style="font-size:.7rem;color:#94a3b8;text-align:center;"><i class="fas fa-image" style="font-size:1.3rem;display:block;margin-bottom:3px;"></i>Sin logo</span>`}
                        </div>
                        <div style="flex:1;min-width:0;">
                            <div style="font-weight:700;font-size:.84rem;color:#0f172a;">Logo de la Empresa</div>
                            <div style="font-size:.73rem;color:#64748b;margin:2px 0 8px;">Aparece en las Boletas PDF y Actas corporativas (PNG, JPG o WEBP · máx. 4 MB).</div>
                            <div style="display:flex;flex-wrap:wrap;gap:6px;">
                                <input type="file" id="pl-inp-logo" accept="image/png,image/jpeg,image/webp" style="display:none;">
                                <button type="button" class="pl-btn pl-btn-primary pl-btn-sm" id="pl-btn-subir-logo">
                                    <i class="fas fa-upload"></i> ${logoUrl ? 'Cambiar Logo' : 'Adjuntar Logo'}
                                </button>
                                ${logoUrl ? `<button type="button" class="pl-btn pl-btn-danger pl-btn-sm" id="pl-btn-quitar-logo" title="Quitar logo"><i class="fas fa-trash"></i></button>` : ''}
                            </div>
                        </div>
                    </div>

                    <div style="border:1.5px dashed #cbd5e1;border-radius:12px;padding:12px 14px;background:#f8fafc;display:flex;align-items:center;gap:14px;">
                        <div style="width:92px;height:64px;border-radius:8px;border:1px solid #e2e8f0;background:#fff;display:flex;align-items:center;justify-content:center;overflow:hidden;flex-shrink:0;">
                            ${firmaUrl
                                ? `<img src="${esc(firmaUrl)}" alt="Firma Empleador" style="max-width:86px;max-height:58px;object-fit:contain;">`
                                : `<span style="font-size:.7rem;color:#94a3b8;text-align:center;"><i class="fas fa-signature" style="font-size:1.3rem;display:block;margin-bottom:3px;"></i>Sin firma</span>`}
                        </div>
                        <div style="flex:1;min-width:0;">
                            <div style="font-weight:700;font-size:.84rem;color:#0f172a;">Firma del Empleador (D.L. 1310)</div>
                            <div style="font-size:.73rem;color:#64748b;margin:2px 0 8px;">Se estampa sobre la línea de firma del empleador (ideal PNG con fondo transparente).</div>
                            <div style="display:flex;flex-wrap:wrap;gap:6px;">
                                <input type="file" id="pl-inp-firma" accept="image/png,image/jpeg,image/webp" style="display:none;">
                                <button type="button" class="pl-btn pl-btn-primary pl-btn-sm" id="pl-btn-subir-firma">
                                    <i class="fas fa-signature"></i> ${firmaUrl ? 'Cambiar Firma' : 'Adjuntar Firma'}
                                </button>
                                ${firmaUrl ? `<button type="button" class="pl-btn pl-btn-danger pl-btn-sm" id="pl-btn-quitar-firma" title="Quitar firma"><i class="fas fa-trash"></i></button>` : ''}
                            </div>
                        </div>
                    </div>
                </div>

                <div class="pl-form-sec">2. Parámetros Legales Perú (RMV, UIT, EsSalud, ONP, Vacaciones)</div>
                <div class="pl-grid-4" style="margin:12px 0 18px;">
                    <div class="pl-field"><label>RMV Vigente (S/)</label><input type="number" step="0.01" name="rmv" value="${c.rmv ?? 1130}"></div>
                    <div class="pl-field"><label>UIT Vigente (S/)</label><input type="number" step="0.01" name="uit" value="${c.uit ?? 5500}"></div>
                    <div class="pl-field"><label>EsSalud Empleador (%)</label><input type="number" step="0.01" name="essalud_pct" value="${c.essalud_pct ?? 9}"></div>
                    <div class="pl-field"><label>ONP (%)</label><input type="number" step="0.01" name="onp_pct" value="${c.onp_pct ?? 13}"></div>
                    <div class="pl-field"><label>Edad Exoneración Seguro AFP</label><input type="number" step="1" name="edad_exon_seguro" value="${c.edad_exon_seguro ?? 65}"></div>
                    <div class="pl-field" style="grid-column: span 3;">
                        <label>Regla Promedio 6m Vacaciones</label>
                        <select name="vac_regularidad_min_meses">
                            <option value="1" ${Number(c.vac_regularidad_min_meses || 1) === 1 ? 'selected' : ''}>Incluir desde 1 mes (Práctica actual RRHH)</option>
                            <option value="3" ${Number(c.vac_regularidad_min_meses || 1) === 3 ? 'selected' : ''}>Estricto ≥3 de 6 meses (D.S. 001-97-TR)</option>
                        </select>
                    </div>
                </div>

                <div class="pl-form-sec">3. Tasas SBS — AFP y Comisiones Flujo (%)</div>
                <div class="pl-grid-4" style="margin:12px 0 18px;">
                    <div class="pl-field"><label>Aporte Obligatorio Fondo (%)</label><input type="number" step="0.01" name="afp_fondo_pct" value="${c.afp_fondo_pct ?? 10}"></div>
                    <div class="pl-field"><label>Prima Seguro AFP (%)</label><input type="number" step="0.01" name="afp_seguro_pct" value="${c.afp_seguro_pct ?? 1.37}"></div>
                    <div class="pl-field"><label>Rem. Máxima Asegurable (S/)</label><input type="number" step="0.01" name="afp_tope_seguro" value="${c.afp_tope_seguro ?? 13391.47}"></div>
                    <div class="pl-field"><label>AFP Integra Flujo (%)</label><input type="number" step="0.01" name="afp_integra_flujo" value="${c.afp_integra_flujo ?? 1.55}"></div>
                    <div class="pl-field"><label>AFP Prima Flujo (%)</label><input type="number" step="0.01" name="afp_prima_flujo" value="${c.afp_prima_flujo ?? 1.60}"></div>
                    <div class="pl-field"><label>AFP Profuturo Flujo (%)</label><input type="number" step="0.01" name="afp_profuturo_flujo" value="${c.afp_profuturo_flujo ?? 1.69}"></div>
                    <div class="pl-field"><label>AFP Habitat Flujo (%)</label><input type="number" step="0.01" name="afp_habitat_flujo" value="${c.afp_habitat_flujo ?? 1.47}"></div>
                </div>

                <div class="pl-form-sec">4. Factores Feriados / Domingos y Reglas Contables RRHH</div>
                <div class="pl-grid-4" style="margin:12px 0 18px;">
                    <div class="pl-field"><label>Factor Feriado Trabajado (FT)</label><input type="number" step="0.1" name="feriado_factor" value="${c.feriado_factor ?? 3}"></div>
                    <div class="pl-field"><label>Factor Domingo Trabajado (DT)</label><input type="number" step="0.1" name="domingo_factor" value="${c.domingo_factor ?? 2}"></div>
                    <div class="pl-field">
                        <label>Cta. Vacaciones en Neto Fin de Mes</label>
                        <select name="descontar_cta_vacaciones_en_neto">
                            <option value="0" ${Number(c.descontar_cta_vacaciones_en_neto || 0) === 0 ? 'selected' : ''}>No descontar (Neto total, igual RRHH)</option>
                            <option value="1" ${Number(c.descontar_cta_vacaciones_en_neto || 0) === 1 ? 'selected' : ''}>Sí descontar adelanto AO del neto</option>
                        </select>
                    </div>
                    <div class="pl-field">
                        <label>Pasajes y Viáticos en Planilla</label>
                        <select name="incluir_movilidad_en_neto">
                            <option value="0" ${Number(c.incluir_movilidad_en_neto || 0) === 0 ? 'selected' : ''}>Separado / Informativo (Igual RRHH)</option>
                            <option value="1" ${Number(c.incluir_movilidad_en_neto || 0) === 1 ? 'selected' : ''}>Sumar a Total Ingresos y Neto</option>
                        </select>
                    </div>
                </div>

                <div class="pl-form-sec">5. Integración con Control de Asistencia (Marcha Blanca vs. Automático)</div>
                <div class="pl-note" style="margin:10px 0 12px;">
                    <b>¿Cómo funciona?</b> En modo <b>Marcha Blanca (Informativo)</b>, la planilla oficial se mantiene idéntica al proceso actual de RRHH, pero TechDito calcula en paralelo el impacto real en la pestaña <i>Comparativo Control Asist.</i> y en el Excel (hoja <i>AUDITORIA CONTROL ASIST</i>). Cuando Gerencia lo apruebe, cambia los interruptores a <b>Automático</b> y vuelve a sincronizar el periodo.
                </div>
                <div class="pl-grid-4" style="margin:10px 0 18px;">
                    <div class="pl-field">
                        <label>Tardanzas y Salidas Antes</label>
                        <select name="ca_aplicar_tardanzas">
                            <option value="0" ${Number(c.ca_aplicar_tardanzas || 0) === 0 ? 'selected' : ''}>Marcha Blanca (Solo auditoría)</option>
                            <option value="1" ${Number(c.ca_aplicar_tardanzas || 0) === 1 ? 'selected' : ''}>Automático (Descontar en planilla)</option>
                        </select>
                    </div>
                    <div class="pl-field">
                        <label>Permisos S/G (hrs) y Deuda Vencida</label>
                        <select name="ca_aplicar_permisos_deuda">
                            <option value="0" ${Number(c.ca_aplicar_permisos_deuda || 0) === 0 ? 'selected' : ''}>Marcha Blanca (Solo auditoría)</option>
                            <option value="1" ${Number(c.ca_aplicar_permisos_deuda || 0) === 1 ? 'selected' : ''}>Automático (Descontar en planilla)</option>
                        </select>
                    </div>
                    <div class="pl-field">
                        <label>Horas Extras Netas (Banco de Horas)</label>
                        <select name="ca_aplicar_he_banco">
                            <option value="0" ${Number(c.ca_aplicar_he_banco || 0) === 0 ? 'selected' : ''}>Marcha Blanca (Solo auditoría)</option>
                            <option value="1" ${Number(c.ca_aplicar_he_banco || 0) === 1 ? 'selected' : ''}>Automático (Pagar HE 25%/35% netas)</option>
                        </select>
                    </div>
                </div>

                <div style="display:flex;justify-content:flex-end;">
                    <button type="submit" class="pl-btn pl-btn-primary"><i class="fas fa-save"></i> Guardar Empresa y Parámetros</button>
                </div>
            </form>`;
    }

    function bindEvents() {
        const root = getRoot();
        if (!root) return;

        root.querySelectorAll('[data-pltab]').forEach(btn => {
            btn.addEventListener('click', () => {
                state.tab = btn.getAttribute('data-pltab');
                render();
            });
        });

        const selPer = document.getElementById('pl-sel-periodo');
        if (selPer) selPer.addEventListener('change', () => cargarDetallePeriodo(selPer.value));

        const btnGen = document.getElementById('pl-btn-generar');
        const btnGenEmpty = document.getElementById('pl-btn-generar-empty');
        if (btnGen) btnGen.addEventListener('click', abrirModalGenerar);
        if (btnGenEmpty) btnGenEmpty.addEventListener('click', abrirModalGenerar);

        const btnExpC = document.getElementById('pl-btn-exp-contable');
        if (btnExpC) btnExpC.addEventListener('click', () => window.open(`/api/planilla/periodos/${state.periodoId}/exportar_excel?tipo=contable`, '_blank'));

        const btnBolMas = document.getElementById('pl-btn-boletas-masivo');
        if (btnBolMas) btnBolMas.addEventListener('click', abrirModalBoletasMasivo);

        const btnExpB = document.getElementById('pl-btn-exp-banco');
        if (btnExpB) btnExpB.addEventListener('click', () => window.open(`/api/planilla/periodos/${state.periodoId}/exportar_excel?tipo=banco`, '_blank'));

        const btnExpV = document.getElementById('pl-btn-exp-vac');
        if (btnExpV) btnExpV.addEventListener('click', () => window.open(`/api/planilla/periodos/${state.periodoId}/exportar_excel?tipo=vacaciones`, '_blank'));

        const btnExpVPdf = document.getElementById('pl-btn-exp-vac-pdf');
        if (btnExpVPdf) btnExpVPdf.addEventListener('click', () => window.open(`/api/planilla/periodos/${state.periodoId}/boletas_pdf?tipo=vacaciones&modo=2x1`, '_blank'));

        const btnMovExcel = document.getElementById('pl-btn-exp-mov-excel');
        if (btnMovExcel) btnMovExcel.addEventListener('click', () => window.open(`/api/planilla/periodos/${state.periodoId}/exportar_excel?tipo=movilidad`, '_blank'));

        const btnMovBol = document.getElementById('pl-btn-mov-boletas');
        if (btnMovBol) btnMovBol.addEventListener('click', abrirModalBoletasMovilidad);

        const btnMovRap = document.getElementById('pl-btn-mov-rapido');
        if (btnMovRap) btnMovRap.addEventListener('click', abrirModalMovilidadRapida);

        const fMovTipo = document.getElementById('pl-mov-filtro');
        if (fMovTipo) fMovTipo.addEventListener('change', () => { state.filtroMovTipo = fMovTipo.value; render(); });

        const btnCerrar = document.getElementById('pl-btn-cerrar');
        if (btnCerrar) btnCerrar.addEventListener('click', () => cambiarEstadoPeriodo('CERRADA'));

        const btnResyncAct = document.getElementById('pl-btn-resync-actual');
        if (btnResyncAct) btnResyncAct.addEventListener('click', resincronizarPeriodoActual);

        const btnReabrir = document.getElementById('pl-btn-reabrir');
        if (btnReabrir) btnReabrir.addEventListener('click', () => cambiarEstadoPeriodo('BORRADOR'));

        const btnElim = document.getElementById('pl-btn-eliminar');
        if (btnElim) btnElim.addEventListener('click', eliminarBorrador);

        const btnHist = document.getElementById('pl-btn-hist-6m');
        if (btnHist) btnHist.addEventListener('click', abrirModalHistorial6m);

        // Filtros en vivo (sin presionar Enter)
        const inpBus = document.getElementById('pl-buscar');
        if (inpBus) {
            inpBus.addEventListener('input', () => {
                const pos = inpBus.selectionStart;
                state.busqueda = inpBus.value;
                render();
                const nuevo = document.getElementById('pl-buscar');
                if (nuevo) { nuevo.focus(); nuevo.setSelectionRange(pos, pos); }
            });
        }
        const fArea = document.getElementById('pl-filtro-area');
        if (fArea) fArea.addEventListener('change', () => { state.filtroArea = fArea.value; render(); });
        const fMod = document.getElementById('pl-filtro-modalidad');
        if (fMod) fMod.addEventListener('change', () => { state.filtroModalidad = fMod.value; render(); });
        const fPen = document.getElementById('pl-filtro-pension');
        if (fPen) fPen.addEventListener('change', () => { state.filtroPension = fPen.value; render(); });
        const btnBonos = document.getElementById('pl-btn-bonos-rapido');
        if (btnBonos) btnBonos.addEventListener('click', abrirModalBonosRapidos);

        // Controles de Comparativo Control de Asistencia
        const selCaDif = document.getElementById('pl-ca-solo-dif');
        if (selCaDif) selCaDif.addEventListener('change', () => { state.filtroCaSoloDif = selCaDif.value === '1'; render(); });
        const btnGoCfg = document.getElementById('pl-ca-go-cfg');
        if (btnGoCfg) btnGoCfg.addEventListener('click', () => { state.tab = 'config'; render(); });
        root.querySelectorAll('.pl-ca-bulk').forEach(btn => {
            btn.addEventListener('click', () => aplicarControlAsistencia(btn.getAttribute('data-modo'), null));
        });
        root.querySelectorAll('.pl-ca-apply-row').forEach(btn => {
            btn.addEventListener('click', () => aplicarControlAsistencia('todo', Number(btn.getAttribute('data-id'))));
        });

        // Botones de fila
        root.querySelectorAll('.pl-act-edit').forEach(btn => {
            btn.addEventListener('click', () => {
                const id = Number(btn.getAttribute('data-id'));
                const item = (state.data && state.data.items || []).find(x => x.id === id);
                if (item) abrirModalEditarFila(item);
            });
        });
        root.querySelectorAll('.pl-act-boleta').forEach(btn => {
            btn.addEventListener('click', () => {
                const id = Number(btn.getAttribute('data-id'));
                const item = (state.data && state.data.items || []).find(x => x.id === id);
                if (item) abrirBoletaPLAME(item);
            });
        });
        root.querySelectorAll('.pl-act-boleta-pdf').forEach(btn => {
            btn.addEventListener('click', () => {
                const id = Number(btn.getAttribute('data-id'));
                window.open(`/api/planilla/detalle/${id}/boleta_pdf`, '_blank');
            });
        });
        root.querySelectorAll('.pl-act-vac-pdf').forEach(btn => {
            btn.addEventListener('click', () => {
                const id = Number(btn.getAttribute('data-id'));
                window.open(`/api/planilla/detalle/${id}/boleta_pdf?tipo=vacaciones`, '_blank');
            });
        });
        root.querySelectorAll('.pl-act-mov-pdf').forEach(btn => {
            btn.addEventListener('click', () => {
                const id = Number(btn.getAttribute('data-id'));
                window.open(`/api/planilla/detalle/${id}/boleta_movilidad_pdf?subtipo=unificada`, '_blank');
            });
        });
        root.querySelectorAll('.pl-act-mov-ver').forEach(btn => {
            btn.addEventListener('click', () => {
                const id = Number(btn.getAttribute('data-id'));
                const item = (state.data && state.data.items || []).find(x => x.id === id);
                if (item) abrirBoletaMovilidadPreview(item);
            });
        });

        const formCfg = document.getElementById('pl-form-config');
        if (formCfg) {
            formCfg.addEventListener('submit', async (e) => {
                e.preventDefault();
                const fd = new FormData(formCfg);
                const payload = {};
                fd.forEach((v, k) => { payload[k] = v; });
                try {
                    const res = await apiJson('/api/planilla/config', { method: 'POST', body: JSON.stringify(payload) });
                    state.config = res.config;
                    if (state.data) state.data.config = res.config;
                    toast(res.mensaje || 'Parámetros guardados', 'success');
                } catch (err) {
                    toast(err.message, 'error');
                }
            });
        }

        // Subida / eliminación de Logo de Empresa y Firma del Empleador
        const btnSubLogo = document.getElementById('pl-btn-subir-logo');
        const inpLogo = document.getElementById('pl-inp-logo');
        if (btnSubLogo && inpLogo) {
            btnSubLogo.addEventListener('click', () => inpLogo.click());
            inpLogo.addEventListener('change', () => {
                if (inpLogo.files && inpLogo.files[0]) subirArchivoBranding('logo', inpLogo.files[0]);
            });
        }
        const btnQuitLogo = document.getElementById('pl-btn-quitar-logo');
        if (btnQuitLogo) btnQuitLogo.addEventListener('click', () => eliminarArchivoBranding('logo'));

        const btnSubFirma = document.getElementById('pl-btn-subir-firma');
        const inpFirma = document.getElementById('pl-inp-firma');
        if (btnSubFirma && inpFirma) {
            btnSubFirma.addEventListener('click', () => inpFirma.click());
            inpFirma.addEventListener('change', () => {
                if (inpFirma.files && inpFirma.files[0]) subirArchivoBranding('firma', inpFirma.files[0]);
            });
        }
        const btnQuitFirma = document.getElementById('pl-btn-quitar-firma');
        if (btnQuitFirma) btnQuitFirma.addEventListener('click', () => eliminarArchivoBranding('firma'));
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

    function cerrarModal() {
        const m = document.getElementById('pl-modal-activo');
        if (m) m.remove();
    }

    function abrirModalGenerar() {
        const hoy = new Date();
        const anioDef = hoy.getFullYear();
        const mesDef = hoy.getMonth() + 1;
        const calcRango = (a, m) => {
            const ini = m === 1 ? `${a - 1}-12-26` : `${a}-${String(m - 1).padStart(2, '0')}-26`;
            const fin = `${a}-${String(m).padStart(2, '0')}-25`;
            return [ini, fin];
        };
        const [ini0, fin0] = calcRango(anioDef, mesDef);
        const minDef = (state.config && state.config.vac_regularidad_min_meses) || 1;

        const cuerpo = `
            <div class="pl-note">
                El sistema consolidará automáticamente: <b>Asistencias (26→25)</b>, <b>Pasajes y Viáticos</b> (campo + Control de Asistencia), <b>Promedios 6m de Vacaciones</b>, <b>Cuotas de Equipos Móviles</b>, <b>AFP/ONP</b>, <b>Renta 5ta</b> y <b>EsSalud 9%</b>. Si el periodo ya existe en <i>BORRADOR</i>, se conservarán tus bonos ya ingresados.
            </div>
            <div class="pl-grid-2">
                <div class="pl-field">
                    <label>Año</label>
                    <input type="number" id="plg-anio" value="${anioDef}" min="2023" max="2035">
                </div>
                <div class="pl-field">
                    <label>Mes de Planilla</label>
                    <select id="plg-mes">
                        ${MESES.map((nm, i) => `<option value="${i + 1}" ${i + 1 === mesDef ? 'selected' : ''}>${nm}</option>`).join('')}
                    </select>
                </div>
                <div class="pl-field">
                    <label>Inicio de Ciclo Asistencia</label>
                    <input type="date" id="plg-ini" value="${ini0}">
                </div>
                <div class="pl-field">
                    <label>Cierre de Ciclo Asistencia</label>
                    <input type="date" id="plg-fin" value="${fin0}">
                </div>
                <div class="pl-field" style="grid-column:1 / -1;">
                    <label>Regla de Regularidad para Promedios 6m de Vacaciones</label>
                    <select id="plg-vac-reg">
                        <option value="1" ${Number(minDef) === 1 ? 'selected' : ''}>Incluir desde 1 mes con monto (Práctica actual RRHH)</option>
                        <option value="3" ${Number(minDef) === 3 ? 'selected' : ''}>Estricto ≥ 3 de 6 meses (D.S. 001-97-TR Art. 16)</option>
                    </select>
                </div>
            </div>`;

        const btns = `
            <button type="button" class="pl-btn" id="plg-cancel">Cancelar</button>
            <button type="button" class="pl-btn pl-btn-primary" id="plg-run"><i class="fas fa-bolt"></i> Generar / Sincronizar</button>`;

        abrirModal('Generar o Sincronizar Planilla Mensual', 'fa-calculator', cuerpo, btns, '560px');

        const updRango = () => {
            const a = Number(document.getElementById('plg-anio').value || anioDef);
            const m = Number(document.getElementById('plg-mes').value || mesDef);
            const [i, f] = calcRango(a, m);
            document.getElementById('plg-ini').value = i;
            document.getElementById('plg-fin').value = f;
        };
        document.getElementById('plg-anio').addEventListener('change', updRango);
        document.getElementById('plg-mes').addEventListener('change', updRango);
        document.getElementById('plg-cancel').addEventListener('click', cerrarModal);
        document.getElementById('plg-run').addEventListener('click', async () => {
            const btn = document.getElementById('plg-run');
            btn.disabled = true;
            btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Procesando...';
            try {
                const res = await apiJson('/api/planilla/generar', {
                    method: 'POST',
                    body: JSON.stringify({
                        anio: Number(document.getElementById('plg-anio').value),
                        mes: Number(document.getElementById('plg-mes').value),
                        fecha_inicio: document.getElementById('plg-ini').value,
                        fecha_fin: document.getElementById('plg-fin').value,
                        vac_regularidad_min: Number(document.getElementById('plg-vac-reg').value),
                    })
                });
                cerrarModal();
                toast(res.mensaje, 'success');
                await cargarPeriodos(res.periodo_id);
            } catch (err) {
                toast(err.message, 'error');
                btn.disabled = false;
                btn.innerHTML = '<i class="fas fa-bolt"></i> Generar / Sincronizar';
            }
        });
    }

    function abrirModalEditarFila(x) {
        const esCerrada = state.data && state.data.periodo && state.data.periodo.estado === 'CERRADA';
        const dis = esCerrada ? 'disabled' : '';
        const cuerpo = `
            <div style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:8px;background:#f8fafc;padding:10px 14px;border-radius:10px;border:1px solid #e2e8f0;">
                <div><b>${esc(x.apellidos_nombres)}</b><div style="font-size:.78rem;color:#64748b;">DNI ${esc(x.dni)} · ${esc(x.area)} · ${esc(x.cargo)}</div></div>
                <div style="text-align:right;">
                    <div style="font-size:.74rem;color:#64748b;">Neto Fin de Mes</div>
                    <b style="font-size:1.1rem;color:#1d4ed8;">${money(x.neto_fin_mes)}</b>
                </div>
            </div>

            <div class="pl-form-sec">1. Días, Asistencia y Régimen Pensionario</div>
            <div class="pl-grid-4">
                <div class="pl-field"><label>Días Base</label><input type="number" id="pe-dbase" value="${x.dias_base}" min="1" max="30" ${dis}></div>
                <div class="pl-field"><label>Días Vacaciones (V)</label><input type="number" id="pe-dvac" value="${x.dias_vacaciones}" min="0" max="30" ${dis}></div>
                <div class="pl-field"><label>Días DM (Empleador)</label><input type="number" id="pe-ddm" value="${x.dias_dm || 0}" min="0" max="20" ${dis}></div>
                <div class="pl-field"><label>Venta Vacac. (días)</label><input type="number" id="pe-dvta" value="${x.dias_venta_vac}" min="0" max="15" ${dis}></div>
                <div class="pl-field"><label>Total Faltas / LSG</label><input type="number" id="pe-dfal" value="${x.dias_faltas}" min="0" max="30" ${dis}></div>
                <div class="pl-field"><label>Faltas Injust. (F · Dominical)</label><input type="number" id="pe-dfinj" value="${x.dias_faltas_injust || 0}" min="0" max="30" ${dis}></div>
                <div class="pl-field"><label>Domingos Trab. (DT · 2x)</label><input type="number" id="pe-dt" value="${x.domingos_trab}" min="0" max="10" ${dis}></div>
                <div class="pl-field"><label>Feriados Trab. (FT · 3x)</label><input type="number" id="pe-ft" value="${x.feriados_trab}" min="0" max="10" ${dis}></div>
                <div class="pl-field">
                    <label>Régimen Pensión</label>
                    <select id="pe-pen" ${dis}>
                        ${['ONP', 'AFP_INTEGRA', 'AFP_PRIMA', 'AFP_PROFUTURO', 'AFP_HABITAT', 'SIN_REGIMEN'].map(r => `<option value="${r}" ${x.regimen_pension === r ? 'selected' : ''}>${r.replace('_', ' ')}</option>`).join('')}
                    </select>
                </div>
                <div class="pl-field">
                    <label>Comisión AFP</label>
                    <select id="pe-com" ${dis}>
                        <option value="MIXTA" ${x.tipo_comision === 'MIXTA' ? 'selected' : ''}>Mixta (0%)</option>
                        <option value="FLUJO" ${x.tipo_comision === 'FLUJO' ? 'selected' : ''}>Flujo</option>
                    </select>
                </div>
                <div class="pl-field">
                    <label>Modalidad Asistencia</label>
                    <select id="pe-mod" ${dis} title="Oficina: usa Control de Asistencia | Campo: solo Asistencias de Supervisor">
                        <option value="OFICINA" ${(x.modalidad_asistencia || 'CAMPO') === 'OFICINA' ? 'selected' : ''}>Oficina (Control Asist.)</option>
                        <option value="CAMPO" ${(x.modalidad_asistencia || 'CAMPO') !== 'OFICINA' ? 'selected' : ''}>Campo (Supervisor)</option>
                    </select>
                </div>
            </div>
            <div style="display:flex;flex-wrap:wrap;gap:8px;font-size:.76rem;color:#334155;background:#f8fafc;padding:8px 12px;border-radius:8px;border:1px solid #e2e8f0;margin-top:8px;">
                <span><b>DM Calc.:</b> ${money(x.dm_monto || 0)}</span> ·
                <span><b>Feriados 3x:</b> ${money(x.feriados_monto || 0)}</span> ·
                <span><b>Domingos 2x:</b> ${money(x.domingos_monto || 0)}</span> ·
                <span><b>Desc. Dominical (F):</b> ${money(x.desc_dominical || 0)}</span>
            </div>

            <div class="pl-form-sec">2. Ingresos Afectos, Promedios 6m y Horas Extras</div>
            <div class="pl-grid-4">
                <div class="pl-field"><label>Sueldo Básico (S/)</label><input type="number" step="0.01" id="pe-bas" value="${x.sueldo_basico}" ${dis}></div>
                <div class="pl-field"><label>Asig. Familiar (S/)</label><input type="number" step="0.01" id="pe-af" value="${x.asig_familiar}" ${dis}></div>
                <div class="pl-field"><label>Horas Extra 25% (hrs)</label><input type="number" step="0.25" id="pe-h25" value="${x.horas_he_25}" ${dis}></div>
                <div class="pl-field"><label>Horas Extra 35% (hrs)</label><input type="number" step="0.25" id="pe-h35" value="${x.horas_he_35}" ${dis}></div>
                <div class="pl-field"><label>Prom. Dom/Fer 6m (S/)</label><input type="number" step="0.01" id="pe-pdf" value="${x.prom_dom_fer_6m}" ${dis}></div>
                <div class="pl-field"><label>Prom. HE 6m (S/)</label><input type="number" step="0.01" id="pe-phe" value="${x.prom_he_6m}" ${dis}></div>
                <div class="pl-field"><label>Comisiones (S/)</label><input type="number" step="0.01" id="pe-comis" value="${x.comisiones}" ${dis}></div>
                <div class="pl-field"><label>Otros Afectos (S/)</label><input type="number" step="0.01" id="pe-oaf" value="${x.otros_ingresos_afectos}" ${dis}></div>
            </div>

            <div class="pl-form-sec">3. Bonos de Gerencia, Pasajes, Viáticos y Regularización Movilidad</div>
            <div class="pl-grid-4">
                <div class="pl-field"><label>Bono Gerencia (S/)</label><input type="number" step="0.01" id="pe-bono" value="${x.bono_gerencia}" ${dis}></div>
                <div class="pl-field"><label>Pasajes (S/)</label><input type="number" step="0.01" id="pe-pas" value="${x.pasajes}" ${dis}></div>
                <div class="pl-field"><label>Viáticos (S/)</label><input type="number" step="0.01" id="pe-via" value="${x.viaticos}" ${dis}></div>
                <div class="pl-field"><label>Regulariz. Movilidad (S/ ±)</label><input type="number" step="0.01" id="pe-regmov" value="${x.regularizacion_movilidad || 0}" ${dis}></div>
                <div class="pl-field"><label>Subsidio EsSalud (S/)</label><input type="number" step="0.01" id="pe-sub" value="${x.subsidio_monto}" ${dis}></div>
                <div class="pl-field" style="grid-column: span 3;"><label>Motivo Regularización / Rutas Movilidad</label><input type="text" id="pe-obsmov" value="${esc(x.obs_movilidad || '')}" placeholder="Ej: Reintegro pasajes 01/10/2025..." ${dis}></div>
            </div>

            <div class="pl-form-sec">4. Descuentos (Equipos Móviles, Renta 5ta, Adelantos)</div>
            <div class="pl-grid-4">
                <div class="pl-field"><label>Desc. Equipos Móviles (S/)</label><input type="number" step="0.01" id="pe-eq" value="${x.desc_equipos_moviles}" ${dis}></div>
                <div class="pl-field"><label>Desc. Tardanzas (S/)</label><input type="number" step="0.01" id="pe-tard" value="${x.desc_tardanzas}" ${dis}></div>
                <div class="pl-field"><label>Adelantos / Prést. (S/)</label><input type="number" step="0.01" id="pe-adel" value="${x.adelantos}" ${dis}></div>
                <div class="pl-field"><label>Renta 5ta (S/) ${x.renta_5ta_manual ? '(Manual)' : '(Auto)'}</label><input type="number" step="0.01" id="pe-r5" value="${x.renta_5ta}" ${dis}></div>
                <div class="pl-field"><label>EPS (S/)</label><input type="number" step="0.01" id="pe-eps" value="${x.eps_monto}" ${dis}></div>
                <div class="pl-field"><label>Retención Judicial (S/)</label><input type="number" step="0.01" id="pe-jud" value="${x.retencion_judicial}" ${dis}></div>
                <div class="pl-field"><label>Otros Descuentos (S/)</label><input type="number" step="0.01" id="pe-odesc" value="${x.otros_descuentos}" ${dis}></div>
                <div class="pl-field" style="justify-content:flex-end;">
                    <label style="display:flex;align-items:center;gap:6px;cursor:pointer;">
                        <input type="checkbox" id="pe-vac-adel" ${x.vac_pagada_adelantado ? 'checked' : ''} ${dis} style="width:auto;">
                        Descontar Cta. Vacaciones
                    </label>
                </div>
            </div>

            ${((x.modalidad_asistencia || 'CAMPO') === 'OFICINA' && (Number(x.ca_desc_tard_sug || 0) + Number(x.ca_desc_perm_deuda_sug || 0) + Number(x.ca_he_25_sug || 0) + Number(x.ca_he_35_sug || 0)) > 0) ? `
                <div class="pl-note" style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;border-left-color:#0891b2;background:#ecfeff;color:#155e75;">
                    <div>
                        <b><i class="fas fa-stopwatch"></i> Sugerencia Control de Asistencia:</b>
                        Tard./Sal.Antes: <b>${fmtMin((x.ca_min_tardanza || 0) + (x.ca_min_salida_antes || 0))} (${money(x.ca_desc_tard_sug || 0)})</b> ·
                        Perm. S/G + Deuda: <b>${fmtMin((x.ca_min_permiso_sg || 0) + (x.ca_min_deuda_vencida || 0))} (${money(x.ca_desc_perm_deuda_sug || 0)})</b> ·
                        HE Netas: <b>${Number(x.ca_he_25_sug || 0)}h@25% / ${Number(x.ca_he_35_sug || 0)}h@35%</b> ·
                        Neto Real CA: <b>${money(x.ca_neto_simulado)}</b>
                    </div>
                    ${!esCerrada ? `<button type="button" class="pl-btn pl-btn-sm" id="pe-ca-fill"><i class="fas fa-wand-magic-sparkles"></i> Copiar sugerido</button>` : ''}
                </div>
            ` : ''}
            ${x.desc_equipos_detalle ? `<div class="pl-note" style="border-left-color:#d97706;background:#fffbeb;color:#92400e;"><b>Cuotas Equipos:</b> ${esc(x.desc_equipos_detalle)}</div>` : ''}
            <div class="pl-field"><label>Observaciones de Planilla</label><input type="text" id="pe-obs" value="${esc(x.observaciones)}" placeholder="Notas para contabilidad o boleta..." ${dis}></div>`;

        const btns = `
            <button type="button" class="pl-btn" id="pe-cancel">Cerrar</button>
            ${!esCerrada ? '<button type="button" class="pl-btn pl-btn-primary" id="pe-save"><i class="fas fa-save"></i> Guardar y Recalcular</button>' : ''}`;

        abrirModal('Editar Registro de Planilla', 'fa-user-pen', cuerpo, btns, '840px');
        document.getElementById('pe-cancel').addEventListener('click', cerrarModal);

        const btnCaFill = document.getElementById('pe-ca-fill');
        if (btnCaFill) {
            btnCaFill.addEventListener('click', () => {
                const totDescSug = Number((Number(x.ca_desc_tard_sug || 0) + Number(x.ca_desc_perm_deuda_sug || 0)).toFixed(2));
                if (totDescSug > 0) document.getElementById('pe-tard').value = totDescSug;
                if (Number(x.ca_he_25_sug || 0) > 0 || Number(x.ca_he_35_sug || 0) > 0) {
                    document.getElementById('pe-h25').value = Number(x.ca_he_25_sug || 0);
                    document.getElementById('pe-h35').value = Number(x.ca_he_35_sug || 0);
                }
                toast('Valores sugeridos por Control de Asistencia copiados. Pulsa "Guardar y Recalcular".', 'info');
            });
        }

        const btnSave = document.getElementById('pe-save');
        if (btnSave) {
            btnSave.addEventListener('click', async () => {
                const r5Val = Number(document.getElementById('pe-r5').value || 0);
                const r5Cambio = Math.abs(r5Val - Number(x.renta_5ta || 0)) > 0.005;
                const payload = {
                    dias_base: document.getElementById('pe-dbase').value,
                    dias_vacaciones: document.getElementById('pe-dvac').value,
                    dias_dm: document.getElementById('pe-ddm').value,
                    dias_venta_vac: document.getElementById('pe-dvta').value,
                    dias_faltas: document.getElementById('pe-dfal').value,
                    dias_faltas_injust: document.getElementById('pe-dfinj').value,
                    domingos_trab: document.getElementById('pe-dt').value,
                    feriados_trab: document.getElementById('pe-ft').value,
                    regimen_pension: document.getElementById('pe-pen').value,
                    tipo_comision: document.getElementById('pe-com').value,
                    modalidad_asistencia: document.getElementById('pe-mod').value,
                    sueldo_basico: document.getElementById('pe-bas').value,
                    asig_familiar: document.getElementById('pe-af').value,
                    horas_he_25: document.getElementById('pe-h25').value,
                    horas_he_35: document.getElementById('pe-h35').value,
                    prom_dom_fer_6m: document.getElementById('pe-pdf').value,
                    prom_he_6m: document.getElementById('pe-phe').value,
                    comisiones: document.getElementById('pe-comis').value,
                    otros_ingresos_afectos: document.getElementById('pe-oaf').value,
                    bono_gerencia: document.getElementById('pe-bono').value,
                    pasajes: document.getElementById('pe-pas').value,
                    viaticos: document.getElementById('pe-via').value,
                    regularizacion_movilidad: document.getElementById('pe-regmov').value,
                    obs_movilidad: document.getElementById('pe-obsmov').value,
                    subsidio_monto: document.getElementById('pe-sub').value,
                    desc_equipos_moviles: document.getElementById('pe-eq').value,
                    desc_tardanzas: document.getElementById('pe-tard').value,
                    adelantos: document.getElementById('pe-adel').value,
                    eps_monto: document.getElementById('pe-eps').value,
                    retencion_judicial: document.getElementById('pe-jud').value,
                    otros_descuentos: document.getElementById('pe-odesc').value,
                    vac_pagada_adelantado: document.getElementById('pe-vac-adel').checked,
                    observaciones: document.getElementById('pe-obs').value,
                };
                if (r5Cambio || x.renta_5ta_manual) {
                    payload.renta_5ta = r5Val;
                    payload.renta_5ta_manual = true;
                }
                btnSave.disabled = true;
                try {
                    await apiJson('/api/planilla/detalle/' + x.id, { method: 'PUT', body: JSON.stringify(payload) });
                    cerrarModal();
                    toast('Registro actualizado y recalculado', 'success');
                    await cargarDetallePeriodo(state.periodoId);
                } catch (err) {
                    toast(err.message, 'error');
                    btnSave.disabled = false;
                }
            });
        }
    }

    function abrirModalBonosRapidos() {
        const d = state.data;
        if (!d || !d.items || !d.items.length) return;
        const originales = {};
        d.items.forEach(x => {
            originales[x.id] = {
                bono_gerencia: Number(x.bono_gerencia || 0),
                adelantos: Number(x.adelantos || 0),
                otros_descuentos: Number(x.otros_descuentos || 0),
                observaciones: String(x.observaciones || ''),
            };
        });
        const borrador = {};
        let fQ = '';
        let fArea = '';
        let fMod = '';
        let fSolo = false;

        const cuerpo = `
            <div class="pl-note" style="margin-bottom:12px;">
                <i class="fas fa-gift"></i> Asigna aquí los <b>Bonos de Gerencia</b> (campo u oficina), <b>Adelantos</b> u <b>Otros Descuentos</b> sin abrir colaborador por colaborador. Usa <b>Tab</b> o <b>Enter</b> para bajar rápido y guarda todo en un solo clic sobre la misma planilla.
            </div>
            <div style="display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-bottom:10px;">
                <div class="pl-search-box" style="flex:1;min-width:200px;">
                    <i class="fas fa-search"></i>
                    <input type="text" id="plbr-q" placeholder="Filtrar al instante por nombre, DNI o cargo...">
                </div>
                <select class="pl-select" id="plbr-mod">
                    <option value="">Oficina + Campo</option>
                    <option value="CAMPO">Solo Campo</option>
                    <option value="OFICINA">Solo Oficina</option>
                </select>
                <select class="pl-select" id="plbr-area">
                    <option value="">Todas las áreas</option>
                    ${(d.areas || []).map(a => `<option value="${esc(a)}">${esc(a)}</option>`).join('')}
                </select>
                <label style="display:flex;align-items:center;gap:5px;font-size:.8rem;font-weight:600;color:#334155;cursor:pointer;">
                    <input type="checkbox" id="plbr-solo" style="width:auto;"> Solo con monto
                </label>
            </div>
            <div style="max-height:54vh;overflow:auto;border:1px solid #e2e8f0;border-radius:10px;">
                <table class="pl-table" style="min-width:780px;margin:0;">
                    <thead style="position:sticky;top:0;z-index:2;background:#f8fafc;">
                        <tr>
                            <th>Colaborador / Área</th>
                            <th class="num" style="width:95px;">Básico</th>
                            <th class="num" style="width:130px;">Bono Gerencia (S/)</th>
                            <th class="num" style="width:120px;">Adelantos (S/)</th>
                            <th class="num" style="width:120px;">Otros Desc. (S/)</th>
                            <th style="width:200px;">Observación</th>
                        </tr>
                    </thead>
                    <tbody id="plbr-tbody"></tbody>
                </table>
            </div>
            <div id="plbr-resumen" style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:8px;margin-top:10px;padding:8px 12px;background:#f8fafc;border:1px solid #e2e8f0;border-radius:8px;font-size:.8rem;color:#334155;"></div>`;

        const btns = `
            <button type="button" class="pl-btn" id="plbr-cancel">Cancelar</button>
            <button type="button" class="pl-btn pl-btn-primary" id="plbr-save"><i class="fas fa-save"></i> Guardar y Recalcular Todo</button>`;

        abrirModal('Asignación Rápida de Bonos y Ajustes (Planilla Única)', 'fa-gift', cuerpo, btns, '1040px');

        const getVal = (id, campo) => {
            if (borrador[id] && campo in borrador[id]) return borrador[id][campo];
            return originales[id][campo];
        };

        const esModificado = (id) => {
            const b = borrador[id];
            if (!b) return false;
            const o = originales[id];
            return Number(b.bono_gerencia ?? o.bono_gerencia).toFixed(2) !== o.bono_gerencia.toFixed(2)
                || Number(b.adelantos ?? o.adelantos).toFixed(2) !== o.adelantos.toFixed(2)
                || Number(b.otros_descuentos ?? o.otros_descuentos).toFixed(2) !== o.otros_descuentos.toFixed(2)
                || String(b.observaciones ?? o.observaciones).trim() !== o.observaciones.trim();
        };

        const actualizarResumen = () => {
            let nMod = 0, totBono = 0, totAdel = 0, totOtros = 0;
            d.items.forEach(x => {
                if (esModificado(x.id)) nMod++;
                totBono += Number(getVal(x.id, 'bono_gerencia') || 0);
                totAdel += Number(getVal(x.id, 'adelantos') || 0);
                totOtros += Number(getVal(x.id, 'otros_descuentos') || 0);
            });
            const el = document.getElementById('plbr-resumen');
            if (el) {
                el.innerHTML = `
                    <span><b>Modificados sin guardar:</b> <span style="color:${nMod > 0 ? '#0284c7' : '#64748b'};font-weight:800;">${nMod}</span></span>
                    <span><b>Total Bonos:</b> ${money(totBono)} · <b>Adelantos:</b> ${money(totAdel)} · <b>Otros Desc.:</b> ${money(totOtros)}</span>`;
            }
        };

        const renderRows = () => {
            const tb = document.getElementById('plbr-tbody');
            if (!tb) return;
            const q = fQ.trim().toLowerCase();
            const vis = d.items.filter(x => {
                if (fMod && (x.modalidad_asistencia || 'CAMPO') !== fMod) return false;
                if (fArea && x.area !== fArea) return false;
                if (fSolo) {
                    const b = Number(getVal(x.id, 'bono_gerencia') || 0);
                    const a = Number(getVal(x.id, 'adelantos') || 0);
                    const o = Number(getVal(x.id, 'otros_descuentos') || 0);
                    if (b <= 0 && a <= 0 && o <= 0 && !esModificado(x.id)) return false;
                }
                if (q) {
                    const hay = (x.apellidos_nombres + ' ' + x.dni + ' ' + x.area + ' ' + x.cargo).toLowerCase();
                    if (!hay.includes(q)) return false;
                }
                return true;
            });

            tb.innerHTML = vis.map((x, idx) => {
                const mod = esModificado(x.id);
                const esOf = (x.modalidad_asistencia || 'CAMPO') === 'OFICINA';
                const bVal = getVal(x.id, 'bono_gerencia');
                const aVal = getVal(x.id, 'adelantos');
                const oVal = getVal(x.id, 'otros_descuentos');
                const obsVal = getVal(x.id, 'observaciones');
                return `<tr data-did="${x.id}" style="${mod ? 'background:#f0f9ff;' : ''}">
                    <td>
                        <div style="font-weight:700;font-size:.82rem;color:#0f172a;">
                            ${esc(x.apellidos_nombres)}
                            <span style="font-size:.64rem;padding:1px 5px;border-radius:999px;margin-left:4px;background:${esOf ? '#e0f2fe' : '#f1f5f9'};color:${esOf ? '#0369a1' : '#475569'};">${esOf ? 'Oficina' : 'Campo'}</span>
                        </div>
                        <div style="font-size:.71rem;color:#64748b;">${esc(x.dni)} · ${esc(x.area || '-')}</div>
                    </td>
                    <td class="num" style="font-size:.8rem;color:#475569;">${money(x.sueldo_basico)}</td>
                    <td><input type="number" step="0.01" min="0" class="plbr-inp" data-idx="${idx}" data-did="${x.id}" data-campo="bono_gerencia" value="${bVal}" style="width:100%;padding:5px 7px;border:1px solid ${Number(bVal) > 0 ? '#0284c7' : '#cbd5e1'};border-radius:6px;text-align:right;font-weight:${Number(bVal) > 0 ? '700' : '400'};"></td>
                    <td><input type="number" step="0.01" min="0" class="plbr-inp" data-idx="${idx}" data-did="${x.id}" data-campo="adelantos" value="${aVal}" style="width:100%;padding:5px 7px;border:1px solid #cbd5e1;border-radius:6px;text-align:right;"></td>
                    <td><input type="number" step="0.01" min="0" class="plbr-inp" data-idx="${idx}" data-did="${x.id}" data-campo="otros_descuentos" value="${oVal}" style="width:100%;padding:5px 7px;border:1px solid #cbd5e1;border-radius:6px;text-align:right;"></td>
                    <td><input type="text" class="plbr-inp" data-idx="${idx}" data-did="${x.id}" data-campo="observaciones" value="${esc(obsVal)}" placeholder="Motivo bono / nota..." style="width:100%;padding:5px 7px;border:1px solid #cbd5e1;border-radius:6px;font-size:.78rem;"></td>
                </tr>`;
            }).join('') || '<tr><td colspan="6" style="text-align:center;padding:24px;color:#64748b;">Sin colaboradores para ese filtro.</td></tr>';

            tb.querySelectorAll('.plbr-inp').forEach(inp => {
                inp.addEventListener('input', () => {
                    const did = Number(inp.getAttribute('data-did'));
                    const campo = inp.getAttribute('data-campo');
                    if (!borrador[did]) borrador[did] = { ...originales[did] };
                    borrador[did][campo] = campo === 'observaciones' ? inp.value : Math.max(0, Number(inp.value || 0));
                    const tr = inp.closest('tr');
                    if (tr) tr.style.background = esModificado(did) ? '#f0f9ff' : '';
                    actualizarResumen();
                });
                inp.addEventListener('keydown', (e) => {
                    if (e.key === 'Enter') {
                        e.preventDefault();
                        const nextIdx = Number(inp.getAttribute('data-idx')) + 1;
                        const campo = inp.getAttribute('data-campo');
                        const nextInp = tb.querySelector(`.plbr-inp[data-idx="${nextIdx}"][data-campo="${campo}"]`);
                        if (nextInp) { nextInp.focus(); if (nextInp.select) nextInp.select(); }
                    }
                });
            });
            actualizarResumen();
        };

        renderRows();
        document.getElementById('plbr-q').addEventListener('input', (e) => { fQ = e.target.value; renderRows(); });
        document.getElementById('plbr-mod').addEventListener('change', (e) => { fMod = e.target.value; renderRows(); });
        document.getElementById('plbr-area').addEventListener('change', (e) => { fArea = e.target.value; renderRows(); });
        document.getElementById('plbr-solo').addEventListener('change', (e) => { fSolo = e.target.checked; renderRows(); });
        document.getElementById('plbr-cancel').addEventListener('click', cerrarModal);

        document.getElementById('plbr-save').addEventListener('click', async () => {
            const lista = [];
            Object.keys(borrador).forEach(k => {
                const did = Number(k);
                if (esModificado(did)) {
                    lista.push({ det_id: did, ...borrador[did] });
                }
            });
            if (!lista.length) {
                toast('No realizaste cambios en ningún colaborador.', 'info');
                return;
            }
            const btn = document.getElementById('plbr-save');
            btn.disabled = true;
            btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Guardando y recalculando...';
            try {
                const res = await apiJson(`/api/planilla/periodos/${state.periodoId}/bonos_masivos`, {
                    method: 'POST',
                    body: JSON.stringify({ items: lista }),
                });
                cerrarModal();
                toast(res.mensaje || 'Bonos y ajustes guardados', 'success');
                await cargarDetallePeriodo(state.periodoId);
            } catch (err) {
                toast(err.message, 'error');
                btn.disabled = false;
                btn.innerHTML = '<i class="fas fa-save"></i> Guardar y Recalcular Todo';
            }
        });
    }

    function abrirModalHistorial6m() {
        const items = (state.data && state.data.items) || [];
        const per = state.data && state.data.periodo;
        const hoy = new Date();
        const cuerpo = `
            <div class="pl-note">
                Usa esta herramienta si deseas cargar importes de <b>Domingos/Feriados</b> o <b>Horas Extras</b> de meses anteriores a que se empezara a usar TechDito (por ejemplo Febrero–Julio). Una vez cargados, vuelve a pulsar <b>Sincronizar Periodo</b> para actualizar los promedios vacacionales.
            </div>
            <div class="pl-grid-2">
                <div class="pl-field" style="grid-column:1 / -1;">
                    <label>Colaborador</label>
                    <select id="plh-emp">
                        ${items.map(x => `<option value="${x.empleado_id}">${esc(x.apellidos_nombres)} (${esc(x.dni)})</option>`).join('')}
                    </select>
                </div>
                <div class="pl-field">
                    <label>Año Histórico</label>
                    <input type="number" id="plh-anio" value="${per ? per.anio : hoy.getFullYear()}" min="2023" max="2035">
                </div>
                <div class="pl-field">
                    <label>Mes Histórico</label>
                    <select id="plh-mes">
                        ${MESES.map((nm, i) => `<option value="${i + 1}">${nm}</option>`).join('')}
                    </select>
                </div>
                <div class="pl-field">
                    <label>Monto Domingos y Feriados (S/)</label>
                    <input type="number" step="0.01" id="plh-df" value="0.00" min="0">
                </div>
                <div class="pl-field">
                    <label>Monto Horas Extras (S/)</label>
                    <input type="number" step="0.01" id="plh-he" value="0.00" min="0">
                </div>
            </div>`;
        const btns = `
            <button type="button" class="pl-btn" id="plh-cancel">Cerrar</button>
            <button type="button" class="pl-btn pl-btn-primary" id="plh-save"><i class="fas fa-save"></i> Guardar Mes Histórico</button>`;

        abrirModal('Cargar Historial Variable (Promedios 6m)', 'fa-clock-rotate-left', cuerpo, btns, '560px');
        document.getElementById('plh-cancel').addEventListener('click', cerrarModal);
        document.getElementById('plh-save').addEventListener('click', async () => {
            try {
                await apiJson('/api/planilla/historial_variable', {
                    method: 'POST',
                    body: JSON.stringify({
                        empleado_id: Number(document.getElementById('plh-emp').value),
                        anio: Number(document.getElementById('plh-anio').value),
                        mes: Number(document.getElementById('plh-mes').value),
                        domingos_feriados: Number(document.getElementById('plh-df').value || 0),
                        horas_extras: Number(document.getElementById('plh-he').value || 0),
                    })
                });
                toast('Mes histórico guardado. Sincroniza el periodo para aplicar el promedio.', 'success');
            } catch (err) {
                toast(err.message, 'error');
            }
        });
    }

    function abrirBoletaPLAME(x) {
        const cfg = (state.data && state.data.config) || state.config || {};
        const per = (state.data && state.data.periodo) || {};
        const movEnNeto = Number(cfg.incluir_movilidad_en_neto || 0) === 1;
        const diasLab = Math.max(0, (x.dias_base || 30) - (x.dias_vacaciones || 0) - (x.dias_dm || 0) - (x.dias_subsidio || 0) - (x.dias_faltas || 0));
        const ingresos = [
            ['0121', 'REMUNERACIÓN O JORNAL BÁSICO', x.sueldo_proporcional],
            ['0916', 'DESCANSO MÉDICO EMPLEADOR (DM)', x.dm_monto],
            ['0201', 'ASIGNACIÓN FAMILIAR', x.asig_familiar],
            ['0105', 'TRABAJO EN SOBRETIEMPO (HORAS EXTRAS 25%)', x.he_25_monto],
            ['0106', 'TRABAJO EN SOBRETIEMPO (HORAS EXTRAS 35%)', x.he_35_monto],
            ['0107', 'TRABAJO EN DÍA FERIADO (FT · 3x)', x.feriados_monto],
            ['0107', 'TRABAJO EN DÍA DE DESCANSO / DOMINGO (DT · 2x)', x.domingos_monto],
            ['0118', 'REMUNERACIÓN VACACIONAL', x.vacaciones_bruto],
            ['0119', 'COMPENSACIÓN VACACIONAL (VENTA)', x.venta_vac_monto],
            ['0306', 'BONIFICACIÓN EXTRAORDINARIA / GERENCIA', x.bono_gerencia],
            ...(movEnNeto ? [
                ['0909', 'MOVILIDAD SUPEDITADA A ASISTENCIA (PASAJES)', x.pasajes],
                ['0917', 'VIÁTICOS / CONDICIÓN DE TRABAJO', x.viaticos],
            ] : []),
            ['0916', 'SUBSIDIO POR INCAPACIDAD / MATERNIDAD', x.subsidio_monto],
        ].filter(r => Number(r[2] || 0) > 0);

        const descuentos = [
            ['0607', 'SISTEMA NACIONAL DE PENSIONES (ONP 13%)', x.onp_monto],
            ['0608', 'SPP - APORTACIÓN OBLIGATORIA (10%)', x.afp_fondo],
            ['0606', 'SPP - PRIMA DE SEGURO AFP', x.afp_seguro],
            ['0601', 'SPP - COMISIÓN PORCENTUAL AFP', x.afp_comision],
            ['0605', 'RENTA QUINTA CATEGORÍA RETENCIONES', x.renta_5ta],
            ['0705', 'DESCUENTO POR TARDANZAS', x.desc_tardanzas],
            ['0705', 'DESCUENTO DOMINICAL POR INASISTENCIA (F)', x.desc_dominical],
            ['0706', 'DESCUENTO EQUIPOS MÓVILES / INCIDENCIA', x.desc_equipos_moviles],
            ['0701', 'ADELANTO DE REMUNERACIONES', x.adelantos],
            ['0703', 'RETENCIÓN JUDICIAL / EPS / OTROS', (x.eps_monto || 0) + (x.retencion_judicial || 0) + (x.otros_descuentos || 0)],
        ].filter(r => Number(r[2] || 0) > 0);

        const logoUrl = cfg.logo_empresa_ruta ? ('/static/' + String(cfg.logo_empresa_ruta).replace(/^\/+/, '')) : '';
        const firmaUrl = cfg.firma_empleador_ruta ? ('/static/' + String(cfg.firma_empleador_ruta).replace(/^\/+/, '')) : '';
        const firmante = String(cfg.firmante_nombre || '').trim();
        const firmanteCargo = String(cfg.firmante_cargo || '').trim();
        const ubicEmp = [cfg.direccion_fiscal, cfg.ciudad].filter(Boolean).join(' - ');
        const contEmp = [cfg.telefono_empresa ? ('Tel: ' + cfg.telefono_empresa) : '', cfg.correo_empresa || ''].filter(Boolean).join(' · ');
        const boletaHtml = `
            <div id="pl-boleta-print" style="font-family:Segoe UI,Arial,sans-serif;font-size:12px;color:#0f172a;border:1px solid #cbd5e1;border-radius:10px;padding:18px;background:#fff;">
                <div style="display:flex;justify-content:space-between;align-items:center;gap:12px;border-bottom:2px solid #0e7490;padding-bottom:8px;margin-bottom:12px;">
                    <div style="display:flex;align-items:center;gap:10px;">
                        ${logoUrl ? `<img src="${esc(logoUrl)}" alt="Logo" style="max-width:74px;max-height:46px;object-fit:contain;">` : ''}
                        <div>
                            <div style="font-size:15px;font-weight:800;color:#0e7490;">${esc(cfg.razon_social || 'CONSORCIO ECMAN - RADIAN')}${cfg.nombre_comercial ? ` <span style="font-size:11px;font-weight:600;color:#475569;">(${esc(cfg.nombre_comercial)})</span>` : ''}</div>
                            <div style="font-size:11.5px;">RUC: <b>${esc(cfg.ruc || '20613269381')}</b>${ubicEmp ? ` · ${esc(ubicEmp)}` : ''}</div>
                            ${contEmp ? `<div style="font-size:10.5px;color:#64748b;">${esc(contEmp)}</div>` : ''}
                        </div>
                    </div>
                    <div style="text-align:right;">
                        <div style="font-weight:800;font-size:13px;">BOLETA DE PAGO — R08</div>
                        <div>Periodo: <b>${esc(per.nombre || '')}</b></div>
                    </div>
                </div>
                <table style="width:100%;border-collapse:collapse;margin-bottom:12px;font-size:11.5px;">
                    <tr>
                        <td style="padding:4px 6px;border:1px solid #e2e8f0;"><b>Trabajador:</b> ${esc(x.apellidos_nombres)}</td>
                        <td style="padding:4px 6px;border:1px solid #e2e8f0;"><b>DNI:</b> ${esc(x.dni)}</td>
                        <td style="padding:4px 6px;border:1px solid #e2e8f0;"><b>Ingreso:</b> ${esc(x.fecha_ingreso || '-')}</td>
                    </tr>
                    <tr>
                        <td style="padding:4px 6px;border:1px solid #e2e8f0;"><b>Área / Cargo:</b> ${esc(x.area)} — ${esc(x.cargo)}</td>
                        <td style="padding:4px 6px;border:1px solid #e2e8f0;"><b>Régimen:</b> ${esc(x.regimen_pension_label)} (${esc(x.tipo_comision)})</td>
                        <td style="padding:4px 6px;border:1px solid #e2e8f0;"><b>CUSPP:</b> ${esc(x.cuspp || '—')}</td>
                    </tr>
                    <tr>
                        <td style="padding:4px 6px;border:1px solid #e2e8f0;"><b>Días Lab / DM / Vac / Fal:</b> ${diasLab} / ${x.dias_dm || 0} / ${x.dias_vacaciones} / ${x.dias_faltas}</td>
                        <td style="padding:4px 6px;border:1px solid #e2e8f0;"><b>Banco:</b> ${esc(x.banco || '-')}</td>
                        <td style="padding:4px 6px;border:1px solid #e2e8f0;"><b>Cuenta:</b> ${esc(x.numero_cuenta || '-')}</td>
                    </tr>
                </table>
                <table style="width:100%;border-collapse:collapse;font-size:11.5px;margin-bottom:10px;">
                    <thead>
                        <tr style="background:#f1f5f9;">
                            <th style="padding:6px;border:1px solid #cbd5e1;text-align:left;">Cód.</th>
                            <th style="padding:6px;border:1px solid #cbd5e1;text-align:left;">Concepto (PLAME)</th>
                            <th style="padding:6px;border:1px solid #cbd5e1;text-align:right;">Ingresos S/</th>
                            <th style="padding:6px;border:1px solid #cbd5e1;text-align:right;">Descuentos S/</th>
                        </tr>
                    </thead>
                    <tbody>
                        ${ingresos.map(r => `<tr>
                            <td style="padding:5px 6px;border:1px solid #e2e8f0;">${r[0]}</td>
                            <td style="padding:5px 6px;border:1px solid #e2e8f0;">${esc(r[1])}</td>
                            <td style="padding:5px 6px;border:1px solid #e2e8f0;text-align:right;">${Number(r[2]).toFixed(2)}</td>
                            <td style="padding:5px 6px;border:1px solid #e2e8f0;text-align:right;"></td>
                        </tr>`).join('')}
                        ${descuentos.map(r => `<tr>
                            <td style="padding:5px 6px;border:1px solid #e2e8f0;">${r[0]}</td>
                            <td style="padding:5px 6px;border:1px solid #e2e8f0;">${esc(r[1])}</td>
                            <td style="padding:5px 6px;border:1px solid #e2e8f0;text-align:right;"></td>
                            <td style="padding:5px 6px;border:1px solid #e2e8f0;text-align:right;color:#b91c1c;">${Number(r[2]).toFixed(2)}</td>
                        </tr>`).join('')}
                        <tr style="background:#f8fafc;font-weight:700;">
                            <td colspan="2" style="padding:6px;border:1px solid #cbd5e1;">TOTALES</td>
                            <td style="padding:6px;border:1px solid #cbd5e1;text-align:right;color:#047857;">${money(x.total_ingresos)}</td>
                            <td style="padding:6px;border:1px solid #cbd5e1;text-align:right;color:#b91c1c;">${money(x.total_descuentos)}</td>
                        </tr>
                    </tbody>
                </table>
                <div style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:10px;background:#f0f9ff;padding:10px 12px;border-radius:8px;border:1px solid #bae6fd;">
                    <div>
                        <div><b>Aporte Empleador (0804 EsSalud 9%):</b> ${money(x.essalud_empleador)}</div>
                        ${(!movEnNeto && ((x.pasajes || 0) + (x.viaticos || 0)) > 0) ? `<div style="font-size:11px;color:#0f766e;margin-top:3px;"><b>Movilidad (pago aparte):</b> Pasajes ${money(x.pasajes)} · Viáticos ${money(x.viaticos)}</div>` : ''}
                    </div>
                    <div style="text-align:right;">
                        <div><b>Neto Total del Mes:</b> ${money(x.neto_total)}</div>
                        ${x.pago_cuenta_vacaciones > 0 ? `<div style="font-size:11px;color:#0369a1;">(-) Pago a Cuenta Vacaciones: ${money(x.pago_cuenta_vacaciones)}</div>` : ''}
                        <div style="font-size:14px;font-weight:800;color:#1d4ed8;">NETO A PAGAR FIN DE MES: ${money(x.neto_fin_mes)}</div>
                    </div>
                </div>
                <div style="display:flex;justify-content:space-around;gap:24px;margin-top:20px;padding-top:6px;">
                    <div style="text-align:center;flex:1;">
                        <div style="height:44px;display:flex;align-items:flex-end;justify-content:center;">
                            ${firmaUrl ? `<img src="${esc(firmaUrl)}" alt="Firma Empleador" style="max-height:42px;max-width:150px;object-fit:contain;">` : ''}
                        </div>
                        <div style="border-top:1px solid #334155;padding-top:4px;font-size:10.5px;">
                            <b>${esc(firmante || firmanteCargo || cfg.razon_social || 'EMPLEADOR')}</b><br>
                            <span style="color:#64748b;">${(firmante && firmanteCargo) ? esc(firmanteCargo) + ' · ' : ((firmante || firmanteCargo) ? esc(cfg.razon_social || '') + ' · ' : 'EMPLEADOR · ')}RUC ${esc(cfg.ruc || '')}</span>
                        </div>
                    </div>
                    <div style="text-align:center;flex:1;">
                        <div style="height:44px;"></div>
                        <div style="border-top:1px solid #334155;padding-top:4px;font-size:10.5px;">
                            <b>${esc(x.apellidos_nombres)}</b><br>
                            <span style="color:#64748b;">RECIBÍ CONFORME · DNI ${esc(x.dni || '________')}</span>
                        </div>
                    </div>
                </div>
            </div>`;

        const btns = `
            <button type="button" class="pl-btn" id="plb-close">Cerrar</button>
            <button type="button" class="pl-btn pl-btn-danger" id="plb-pdf-1" title="Descargar PDF con 1 boleta (Original Trabajador)">
                <i class="fas fa-file-pdf"></i> PDF Individual
            </button>
            <button type="button" class="pl-btn pl-btn-warn" id="plb-pdf-2" title="Descargar 1 hoja A4 con Original arriba y Cargo Empleador abajo">
                <i class="fas fa-copy"></i> PDF Orig. + Cargo (A4)
            </button>
            <button type="button" class="pl-btn pl-btn-primary" id="plb-print"><i class="fas fa-print"></i> Imprimir</button>`;

        abrirModal('Boleta de Pago Individual (Formato PLAME R08)', 'fa-receipt', boletaHtml, btns, '780px');
        document.getElementById('plb-close').addEventListener('click', cerrarModal);
        document.getElementById('plb-pdf-1').addEventListener('click', () => window.open(`/api/planilla/detalle/${x.id}/boleta_pdf`, '_blank'));
        document.getElementById('plb-pdf-2').addEventListener('click', () => window.open(`/api/planilla/detalle/${x.id}/boleta_pdf?duplicado=1`, '_blank'));
        document.getElementById('plb-print').addEventListener('click', () => {
            const w = window.open('', '_blank', 'width=860,height=720');
            if (!w) return;
            w.document.write('<html><head><title>Boleta ' + esc(x.apellidos_nombres) + '</title></head><body style="padding:18px;">' +
                document.getElementById('pl-boleta-print').outerHTML +
                '<script>window.onload=function(){window.print();};<\/script></body></html>');
            w.document.close();
        });
    }

    function abrirBoletaMovilidadPreview(x) {
        const cfg = (state.data && state.data.config) || state.config || {};
        const per = (state.data && state.data.periodo) || {};
        const logoUrl = cfg.logo_empresa_ruta ? ('/static/' + String(cfg.logo_empresa_ruta).replace(/^\/+/, '')) : '';
        const firmaUrl = cfg.firma_empleador_ruta ? ('/static/' + String(cfg.firma_empleador_ruta).replace(/^\/+/, '')) : '';
        const firmante = String(cfg.firmante_nombre || '').trim();
        const firmanteCargo = String(cfg.firmante_cargo || '').trim();
        const pas = Number(x.pasajes || 0);
        const via = Number(x.viaticos || 0);
        const reg = Number(x.regularizacion_movilidad || 0);
        const totM = Number(x.total_movilidad != null ? x.total_movilidad : (pas + via + reg));
        const rango = `DEL ${per.fecha_inicio || ''} AL ${per.fecha_fin || ''}`;

        const filas = [];
        if (pas > 0) filas.push(['PASAJES — MOVILIDAD DE CAMPO', `${rango}${x.rutas_movilidad ? ' · ' + x.rutas_movilidad : ''}`, x.dias_pasajes ? `${x.dias_pasajes} d` : '—', pas]);
        if (via > 0) filas.push(['VIÁTICOS — COMISIÓN OPERATIVA', x.rutas_movilidad || rango, x.dias_viaticos ? `${x.dias_viaticos} d` : '—', via]);
        if (Math.abs(reg) > 0.005) filas.push(['REGULARIZACIÓN DE MOVILIDAD', x.obs_movilidad || 'Ajuste / reintegro periodo anterior', '—', reg]);

        const html = `
            <div style="font-family:Segoe UI,Arial,sans-serif;font-size:12px;color:#0f172a;border:1.5px solid #0f766e;border-radius:10px;padding:16px;background:#fff;">
                <div style="display:flex;justify-content:space-between;align-items:center;gap:12px;border-bottom:2px solid #0f766e;padding-bottom:8px;margin-bottom:10px;">
                    <div style="display:flex;align-items:center;gap:10px;">
                        ${logoUrl ? `<img src="${esc(logoUrl)}" alt="Logo" style="max-width:74px;max-height:46px;object-fit:contain;">` : ''}
                        <div>
                            <div style="font-size:14.5px;font-weight:800;color:#0f766e;">${esc(cfg.razon_social || 'CONSORCIO ECMAN - RADIAN')}</div>
                            <div style="font-size:11.5px;">RUC: <b>${esc(cfg.ruc || '')}</b>${cfg.direccion_fiscal ? ' · ' + esc(cfg.direccion_fiscal) : ''}</div>
                        </div>
                    </div>
                    <div style="text-align:right;">
                        <div style="font-weight:800;color:#0f766e;">BOLETA DE PASAJES Y VIÁTICOS</div>
                        <div>Periodo: <b>${esc(per.nombre || '')}</b></div>
                    </div>
                </div>
                <table style="width:100%;border-collapse:collapse;margin-bottom:10px;font-size:11.5px;">
                    <tr>
                        <td style="padding:5px 7px;border:1px solid #cbd5e1;"><b>Trabajador:</b> ${esc(x.apellidos_nombres)}</td>
                        <td style="padding:5px 7px;border:1px solid #cbd5e1;"><b>DNI:</b> ${esc(x.dni)}</td>
                        <td style="padding:5px 7px;border:1px solid #cbd5e1;"><b>Área:</b> ${esc(x.area)}</td>
                    </tr>
                    <tr>
                        <td style="padding:5px 7px;border:1px solid #cbd5e1;"><b>Cargo:</b> ${esc(x.cargo || '-')}</td>
                        <td colspan="2" style="padding:5px 7px;border:1px solid #cbd5e1;"><b>Periodo Desplazamiento:</b> ${esc(rango)}</td>
                    </tr>
                </table>
                <table style="width:100%;border-collapse:collapse;font-size:11.5px;margin-bottom:10px;">
                    <thead>
                        <tr style="background:#f0fdfa;color:#0f766e;">
                            <th style="padding:6px;border:1px solid #99f6e4;text-align:left;">Concepto / Motivo</th>
                            <th style="padding:6px;border:1px solid #99f6e4;text-align:left;">Destino / Periodo / Sustento</th>
                            <th style="padding:6px;border:1px solid #99f6e4;text-align:center;">Días</th>
                            <th style="padding:6px;border:1px solid #99f6e4;text-align:right;">Importe S/</th>
                        </tr>
                    </thead>
                    <tbody>
                        ${filas.length ? filas.map(r => `<tr>
                            <td style="padding:6px;border:1px solid #e2e8f0;font-weight:600;">${esc(r[0])}</td>
                            <td style="padding:6px;border:1px solid #e2e8f0;">${esc(r[1])}</td>
                            <td style="padding:6px;border:1px solid #e2e8f0;text-align:center;">${esc(r[2])}</td>
                            <td style="padding:6px;border:1px solid #e2e8f0;text-align:right;font-weight:700;color:#0f766e;">${money(r[3])}</td>
                        </tr>`).join('') : '<tr><td colspan="4" style="padding:12px;text-align:center;color:#64748b;">Sin montos registrados.</td></tr>'}
                        <tr style="background:#ccfbf1;font-weight:800;">
                            <td colspan="3" style="padding:7px;border:1px solid #0f766e;color:#0f766e;">TOTAL A PAGAR (NO REMUNERATIVO — PAGO APARTE)</td>
                            <td style="padding:7px;border:1px solid #0f766e;text-align:right;font-size:13.5px;color:#0f172a;">${money(totM)}</td>
                        </tr>
                    </tbody>
                </table>
                <div style="font-size:10.5px;color:#475569;background:#f8fafc;padding:7px 10px;border-radius:6px;border:1px solid #e2e8f0;margin-bottom:14px;">
                    <b>Base Legal:</b> Inciso a1) del artículo 37° del TUO de la Ley del Impuesto a la Renta e inciso v) del artículo 21° del Reglamento de la LIR.
                </div>
                <div style="display:flex;justify-content:space-around;gap:24px;">
                    <div style="text-align:center;flex:1;">
                        <div style="height:40px;display:flex;align-items:flex-end;justify-content:center;">
                            ${firmaUrl ? `<img src="${esc(firmaUrl)}" alt="Firma" style="max-height:38px;max-width:140px;object-fit:contain;">` : ''}
                        </div>
                        <div style="border-top:1px solid #334155;padding-top:4px;font-size:10.5px;">
                            <b>${esc(firmante || firmanteCargo || cfg.razon_social || 'EMPLEADOR')}</b>
                        </div>
                    </div>
                    <div style="text-align:center;flex:1;">
                        <div style="height:40px;"></div>
                        <div style="border-top:1px solid #334155;padding-top:4px;font-size:10.5px;">
                            <b>${esc(x.apellidos_nombres)}</b><br><span style="color:#64748b;">FIRMA DEL TRABAJADOR · DNI ${esc(x.dni || '')}</span>
                        </div>
                    </div>
                </div>
            </div>`;

        const btns = `
            <button type="button" class="pl-btn" id="plmv-close">Cerrar</button>
            ${pas > 0 ? `<button type="button" class="pl-btn" id="plmv-pas"><i class="fas fa-file-pdf"></i> Solo Pasajes</button>` : ''}
            ${via > 0 ? `<button type="button" class="pl-btn" id="plmv-via"><i class="fas fa-file-pdf"></i> Solo Viáticos</button>` : ''}
            <button type="button" class="pl-btn pl-btn-warn" id="plmv-dup"><i class="fas fa-copy"></i> Orig. + Cargo (A4)</button>
            <button type="button" class="pl-btn pl-btn-primary" id="plmv-uni"><i class="fas fa-file-pdf"></i> PDF Unificada</button>`;

        abrirModal('Boleta de Pasajes y Viáticos (Art. 37° inc. a1 LIR)', 'fa-bus', html, btns, '780px');
        document.getElementById('plmv-close').addEventListener('click', cerrarModal);
        document.getElementById('plmv-uni').addEventListener('click', () => window.open(`/api/planilla/detalle/${x.id}/boleta_movilidad_pdf?subtipo=unificada`, '_blank'));
        document.getElementById('plmv-dup').addEventListener('click', () => window.open(`/api/planilla/detalle/${x.id}/boleta_movilidad_pdf?subtipo=unificada&duplicado=1`, '_blank'));
        const bPas = document.getElementById('plmv-pas');
        if (bPas) bPas.addEventListener('click', () => window.open(`/api/planilla/detalle/${x.id}/boleta_movilidad_pdf?subtipo=pasajes`, '_blank'));
        const bVia = document.getElementById('plmv-via');
        if (bVia) bVia.addEventListener('click', () => window.open(`/api/planilla/detalle/${x.id}/boleta_movilidad_pdf?subtipo=viaticos`, '_blank'));
    }

    function abrirModalBoletasMovilidad() {
        const d = state.data;
        if (!d || !d.periodo) return;
        const per = d.periodo;
        const cuerpo = `
            <div class="pl-note" style="margin-bottom:12px;border-left-color:#0f766e;background:#f0fdfa;color:#115e59;">
                <i class="fas fa-bus"></i> Emite las <b>Boletas / Planillas de Sustento de Movilidad y Viáticos</b> (Base Legal: <i>Inciso a1 Art. 37° TUO LIR</i>) de <b>${esc(per.nombre)}</b> ordenadas de <b>A → Z por apellido</b>, con el Logo, RUC y Firma de la Empresa.
            </div>
            <div class="pl-grid-2" style="margin-bottom:12px;">
                <div class="pl-field">
                    <label>Tipo de Sustento SUNAT</label>
                    <select id="plbmv-subtipo">
                        <option value="unificada">Boleta Unificada (Pasajes + Viáticos + Reg.)</option>
                        <option value="pasajes">Solo Sustento de Pasajes / Movilidad (Sustento 1)</option>
                        <option value="viaticos">Solo Sustento de Viáticos (Sustento 2)</option>
                    </select>
                </div>
                <div class="pl-field">
                    <label>Área (opcional)</label>
                    <select id="plbmv-area">
                        <option value="">Todas las áreas</option>
                        ${(d.areas || []).map(a => `<option value="${esc(a)}">${esc(a)}</option>`).join('')}
                    </select>
                </div>
            </div>
            <div style="display:flex;flex-direction:column;gap:8px;">
                <label style="display:flex;align-items:flex-start;gap:10px;padding:10px 12px;border:1.5px solid #0f766e;background:#f0fdfa;border-radius:10px;cursor:pointer;">
                    <input type="radio" name="plbmv-modo" value="2x1" checked style="margin-top:3px;width:auto;">
                    <div>
                        <div style="font-weight:700;color:#0f172a;font-size:.86rem;">2 boletas por hoja A4 (Recomendado · Igual a tu Sustento)</div>
                        <div style="font-size:.76rem;color:#475569;">2 trabajadores distintos por cada hoja A4 con línea punteada de corte exacta al centro.</div>
                    </div>
                </label>
                <label style="display:flex;align-items:flex-start;gap:10px;padding:10px 12px;border:1px solid #cbd5e1;background:#fff;border-radius:10px;cursor:pointer;">
                    <input type="radio" name="plbmv-modo" value="duplicado" style="margin-top:3px;width:auto;">
                    <div>
                        <div style="font-weight:700;color:#0f172a;font-size:.86rem;">Original + Cargo en 1 hoja A4 (1 hoja por trabajador)</div>
                        <div style="font-size:.76rem;color:#475569;">Arriba Original Trabajador y abajo Cargo Empleador para archivo tributario.</div>
                    </div>
                </label>
                <label style="display:flex;align-items:flex-start;gap:10px;padding:10px 12px;border:1px solid #cbd5e1;background:#fff;border-radius:10px;cursor:pointer;">
                    <input type="radio" name="plbmv-modo" value="zip" style="margin-top:3px;width:auto;">
                    <div>
                        <div style="font-weight:700;color:#0f172a;font-size:.86rem;">Archivo ZIP (1 PDF individual por colaborador)</div>
                        <div style="font-size:.76rem;color:#475569;">Un PDF separado por trabajador para envío digital por WhatsApp o correo.</div>
                    </div>
                </label>
            </div>`;
        const btns = `
            <button type="button" class="pl-btn" id="plbmv-cancel">Cancelar</button>
            <button type="button" class="pl-btn pl-btn-danger" id="plbmv-run"><i class="fas fa-download"></i> Descargar Boletas Movilidad</button>`;
        abrirModal('Emitir Boletas de Pasajes y Viáticos (A4)', 'fa-bus', cuerpo, btns, '620px');
        document.getElementById('plbmv-cancel').addEventListener('click', cerrarModal);
        document.getElementById('plbmv-run').addEventListener('click', () => {
            const modoEl = document.querySelector('input[name="plbmv-modo"]:checked');
            const params = new URLSearchParams({
                subtipo: document.getElementById('plbmv-subtipo').value,
                modo: modoEl ? modoEl.value : '2x1',
            });
            const ar = document.getElementById('plbmv-area').value;
            if (ar) params.set('area', ar);
            window.open(`/api/planilla/periodos/${per.id}/boletas_movilidad_pdf?${params.toString()}`, '_blank');
            cerrarModal();
        });
    }

    function abrirModalMovilidadRapida() {
        const d = state.data;
        if (!d || !d.items || !d.items.length) return;
        const orig = {};
        d.items.forEach(x => {
            orig[x.id] = {
                pasajes: Number(x.pasajes || 0),
                viaticos: Number(x.viaticos || 0),
                regularizacion_movilidad: Number(x.regularizacion_movilidad || 0),
                obs_movilidad: String(x.obs_movilidad || ''),
            };
        });
        const bor = {};
        let fQ = '', fArea = '', fSolo = true;

        const cuerpo = `
            <div class="pl-note" style="margin-bottom:10px;">
                <i class="fas fa-bus"></i> Ajusta <b>Pasajes</b>, <b>Viáticos</b>, <b>Regularizaciones (±)</b> (ej. reintegros de meses pasados o correcciones) y su motivo en lote. Usa <b>Enter</b> o <b>Tab</b> para avanzar rápido.
            </div>
            <div style="display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-bottom:10px;">
                <div class="pl-search-box" style="flex:1;min-width:200px;">
                    <i class="fas fa-search"></i>
                    <input type="text" id="plmr-q" placeholder="Filtrar al instante por apellido, DNI o área...">
                </div>
                <select class="pl-select" id="plmr-area">
                    <option value="">Todas las áreas</option>
                    ${(d.areas || []).map(a => `<option value="${esc(a)}">${esc(a)}</option>`).join('')}
                </select>
                <label style="display:flex;align-items:center;gap:5px;font-size:.8rem;font-weight:600;color:#334155;cursor:pointer;">
                    <input type="checkbox" id="plmr-solo" checked style="width:auto;"> Solo con pasajes / viáticos
                </label>
            </div>
            <div style="max-height:54vh;overflow:auto;border:1px solid #e2e8f0;border-radius:10px;">
                <table class="pl-table" style="min-width:820px;margin:0;">
                    <thead style="position:sticky;top:0;z-index:2;background:#f8fafc;">
                        <tr>
                            <th>Colaborador / Área</th>
                            <th class="num" style="width:115px;">Pasajes (S/)</th>
                            <th class="num" style="width:115px;">Viáticos (S/)</th>
                            <th class="num" style="width:125px;">Regulariz. (S/ ±)</th>
                            <th class="num" style="width:105px;">Total Pago</th>
                            <th style="width:220px;">Motivo Regulariz. / Ruta</th>
                        </tr>
                    </thead>
                    <tbody id="plmr-tbody"></tbody>
                </table>
            </div>
            <div id="plmr-resumen" style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:8px;margin-top:10px;padding:8px 12px;background:#f0fdfa;border:1px solid #99f6e4;border-radius:8px;font-size:.8rem;color:#115e59;"></div>`;

        const btns = `
            <button type="button" class="pl-btn" id="plmr-cancel">Cancelar</button>
            <button type="button" class="pl-btn pl-btn-primary" id="plmr-save"><i class="fas fa-save"></i> Guardar Cambios Movilidad</button>`;

        abrirModal('Editar Pasajes, Viáticos y Regularizaciones en Lote', 'fa-bus', cuerpo, btns, '1040px');

        const gv = (id, c) => (bor[id] && c in bor[id]) ? bor[id][c] : orig[id][c];
        const esMod = (id) => {
            const b = bor[id];
            if (!b) return false;
            const o = orig[id];
            return Number(b.pasajes ?? o.pasajes).toFixed(2) !== o.pasajes.toFixed(2)
                || Number(b.viaticos ?? o.viaticos).toFixed(2) !== o.viaticos.toFixed(2)
                || Number(b.regularizacion_movilidad ?? o.regularizacion_movilidad).toFixed(2) !== o.regularizacion_movilidad.toFixed(2)
                || String(b.obs_movilidad ?? o.obs_movilidad).trim() !== o.obs_movilidad.trim();
        };

        const updRes = () => {
            let nM = 0, sP = 0, sV = 0, sR = 0;
            d.items.forEach(x => {
                if (esMod(x.id)) nM++;
                sP += Number(gv(x.id, 'pasajes') || 0);
                sV += Number(gv(x.id, 'viaticos') || 0);
                sR += Number(gv(x.id, 'regularizacion_movilidad') || 0);
            });
            const el = document.getElementById('plmr-resumen');
            if (el) el.innerHTML = `<span><b>Modificados:</b> ${nM}</span><span><b>Pasajes:</b> ${money(sP)} · <b>Viáticos:</b> ${money(sV)} · <b>Reg.:</b> ${money(sR)} · <b>TOTAL: ${money(sP + sV + sR)}</b></span>`;
        };

        const renderRows = () => {
            const tb = document.getElementById('plmr-tbody');
            if (!tb) return;
            const q = fQ.trim().toLowerCase();
            const vis = d.items.filter(x => {
                if (fArea && x.area !== fArea) return false;
                const p = Number(gv(x.id, 'pasajes') || 0);
                const v = Number(gv(x.id, 'viaticos') || 0);
                const r = Number(gv(x.id, 'regularizacion_movilidad') || 0);
                if (fSolo && p <= 0 && v <= 0 && Math.abs(r) <= 0.005 && !esMod(x.id)) return false;
                if (q && !(x.apellidos_nombres + ' ' + x.dni + ' ' + x.area).toLowerCase().includes(q)) return false;
                return true;
            });
            tb.innerHTML = vis.map((x, idx) => {
                const p = gv(x.id, 'pasajes'), v = gv(x.id, 'viaticos'), r = gv(x.id, 'regularizacion_movilidad'), ob = gv(x.id, 'obs_movilidad');
                const totR = Number(p || 0) + Number(v || 0) + Number(r || 0);
                return `<tr style="${esMod(x.id) ? 'background:#f0fdfa;' : ''}">
                    <td><div style="font-weight:700;font-size:.82rem;">${esc(x.apellidos_nombres)}</div><div style="font-size:.71rem;color:#64748b;">${esc(x.dni)} · ${esc(x.area)}</div></td>
                    <td><input type="number" step="0.01" min="0" class="plmr-inp" data-idx="${idx}" data-did="${x.id}" data-campo="pasajes" value="${p}" style="width:100%;padding:5px 7px;border:1px solid #cbd5e1;border-radius:6px;text-align:right;"></td>
                    <td><input type="number" step="0.01" min="0" class="plmr-inp" data-idx="${idx}" data-did="${x.id}" data-campo="viaticos" value="${v}" style="width:100%;padding:5px 7px;border:1px solid #cbd5e1;border-radius:6px;text-align:right;"></td>
                    <td><input type="number" step="0.01" class="plmr-inp" data-idx="${idx}" data-did="${x.id}" data-campo="regularizacion_movilidad" value="${r}" style="width:100%;padding:5px 7px;border:1px solid ${Math.abs(Number(r)) > 0.005 ? '#0284c7' : '#cbd5e1'};border-radius:6px;text-align:right;font-weight:${Math.abs(Number(r)) > 0.005 ? '700' : '400'};"></td>
                    <td class="num plmr-tot" data-did="${x.id}" style="font-weight:800;color:#0f766e;">${money(totR)}</td>
                    <td><input type="text" class="plmr-inp" data-idx="${idx}" data-did="${x.id}" data-campo="obs_movilidad" value="${esc(ob)}" placeholder="Ej: del 01.10.25 / ruta..." style="width:100%;padding:5px 7px;border:1px solid #cbd5e1;border-radius:6px;font-size:.78rem;"></td>
                </tr>`;
            }).join('') || '<tr><td colspan="6" style="text-align:center;padding:20px;color:#64748b;">Sin colaboradores. Desmarca "Solo con pasajes / viáticos" para agregar a alguien nuevo.</td></tr>';

            tb.querySelectorAll('.plmr-inp').forEach(inp => {
                inp.addEventListener('input', () => {
                    const did = Number(inp.getAttribute('data-did'));
                    const campo = inp.getAttribute('data-campo');
                    if (!bor[did]) bor[did] = { ...orig[did] };
                    bor[did][campo] = campo === 'obs_movilidad' ? inp.value : Number(inp.value || 0);
                    const tr = inp.closest('tr');
                    if (tr) {
                        tr.style.background = esMod(did) ? '#f0fdfa' : '';
                        const tdT = tr.querySelector('.plmr-tot');
                        if (tdT) tdT.textContent = money(Number(gv(did, 'pasajes') || 0) + Number(gv(did, 'viaticos') || 0) + Number(gv(did, 'regularizacion_movilidad') || 0));
                    }
                    updRes();
                });
                inp.addEventListener('keydown', (e) => {
                    if (e.key === 'Enter') {
                        e.preventDefault();
                        const nextInp = tb.querySelector(`.plmr-inp[data-idx="${Number(inp.getAttribute('data-idx')) + 1}"][data-campo="${inp.getAttribute('data-campo')}"]`);
                        if (nextInp) { nextInp.focus(); if (nextInp.select) nextInp.select(); }
                    }
                });
            });
            updRes();
        };

        renderRows();
        document.getElementById('plmr-q').addEventListener('input', e => { fQ = e.target.value; renderRows(); });
        document.getElementById('plmr-area').addEventListener('change', e => { fArea = e.target.value; renderRows(); });
        document.getElementById('plmr-solo').addEventListener('change', e => { fSolo = e.target.checked; renderRows(); });
        document.getElementById('plmr-cancel').addEventListener('click', cerrarModal);
        document.getElementById('plmr-save').addEventListener('click', async () => {
            const lista = Object.keys(bor).map(Number).filter(esMod).map(did => ({ det_id: did, ...bor[did] }));
            if (!lista.length) { toast('No hubo cambios por guardar.', 'info'); return; }
            const btn = document.getElementById('plmr-save');
            btn.disabled = true;
            btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Guardando...';
            try {
                const res = await apiJson(`/api/planilla/periodos/${state.periodoId}/movilidad_masiva`, {
                    method: 'POST',
                    body: JSON.stringify({ items: lista }),
                });
                cerrarModal();
                toast(res.mensaje || 'Actualizado', 'success');
                await cargarDetallePeriodo(state.periodoId);
            } catch (err) {
                toast(err.message, 'error');
                btn.disabled = false;
                btn.innerHTML = '<i class="fas fa-save"></i> Guardar Cambios Movilidad';
            }
        });
    }

    function abrirModalBoletasMasivo() {
        const d = state.data;
        if (!d || !d.periodo) return;
        const per = d.periodo;
        const tot = d.totales || {};
        const cfg = state.config || d.config || {};
        const tieneLogo = Boolean(cfg.logo_empresa_ruta);
        const tieneFirma = Boolean(cfg.firma_empleador_ruta);
        const cuerpo = `
            <div class="pl-note" style="margin-bottom:12px;">
                <i class="fas fa-file-pdf"></i> Genera las <b>Boletas de Pago Oficiales (Formato PLAME R08 — D.S. N° 001-98-TR / D.L. N° 1310)</b> de <b>${esc(per.nombre)}</b> ordenadas estrictamente de <b>A → Z por apellido</b>.
            </div>
            <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;padding:10px 12px;margin-bottom:12px;background:#f8fafc;border:1px solid #e2e8f0;border-radius:10px;font-size:.78rem;">
                <div>
                    <div style="font-weight:700;color:#0f172a;margin-bottom:2px;">${esc(cfg.razon_social || 'Sin Razón Social')} · RUC ${esc(cfg.ruc || '—')}</div>
                    <span style="margin-right:10px;"><i class="fas ${tieneLogo ? 'fa-check-circle' : 'fa-circle-exclamation'}" style="color:${tieneLogo ? '#059669' : '#d97706'};"></i> Logo: <b>${tieneLogo ? 'Cargado' : 'Sin cargar'}</b></span>
                    <span><i class="fas ${tieneFirma ? 'fa-check-circle' : 'fa-circle-exclamation'}" style="color:${tieneFirma ? '#059669' : '#d97706'};"></i> Firma Empleador: <b>${tieneFirma ? 'Cargada' : 'Sin cargar'}</b></span>
                </div>
                <button type="button" class="pl-btn pl-btn-sm" id="plbm-cfg-brand">
                    <i class="fas fa-building"></i> Editar Empresa / Logo / Firma
                </button>
            </div>
            <div style="display:flex;flex-direction:column;gap:8px;margin-bottom:14px;">
                <label style="display:flex;align-items:flex-start;gap:10px;padding:10px 12px;border:1.5px solid #0284c7;background:#f0f9ff;border-radius:10px;cursor:pointer;">
                    <input type="radio" name="plbm-modo" value="2x1" checked style="margin-top:3px;width:auto;">
                    <div>
                        <div style="font-weight:700;color:#0f172a;font-size:.86rem;">2 boletas por hoja A4 (Recomendado · Ahorro de papel)</div>
                        <div style="font-size:.76rem;color:#475569;">Un solo PDF con 2 colaboradores por cada hoja A4 y línea punteada de corte exacta al centro.</div>
                    </div>
                </label>
                <label style="display:flex;align-items:flex-start;gap:10px;padding:10px 12px;border:1px solid #cbd5e1;background:#fff;border-radius:10px;cursor:pointer;">
                    <input type="radio" name="plbm-modo" value="duplicado" style="margin-top:3px;width:auto;">
                    <div>
                        <div style="font-weight:700;color:#0f172a;font-size:.86rem;">Original + Cargo en la misma hoja A4 (1 hoja por trabajador)</div>
                        <div style="font-size:.76rem;color:#475569;">Arriba <b>Original Trabajador</b> y abajo <b>Cargo Empleador</b> con firma de recepción.</div>
                    </div>
                </label>
                <label style="display:flex;align-items:flex-start;gap:10px;padding:10px 12px;border:1px solid #cbd5e1;background:#fff;border-radius:10px;cursor:pointer;">
                    <input type="radio" name="plbm-modo" value="zip" style="margin-top:3px;width:auto;">
                    <div>
                        <div style="font-weight:700;color:#0f172a;font-size:.86rem;">Archivo ZIP (1 PDF individual por colaborador)</div>
                        <div style="font-size:.76rem;color:#475569;">Ideal para enviar boletas digitales por WhatsApp o correo (nombradas con DNI y apellidos).</div>
                    </div>
                </label>
            </div>
            <div class="pl-grid-2">
                <div class="pl-field">
                    <label>Modalidad</label>
                    <select id="plbm-mod">
                        <option value="">Toda la planilla (${tot.trabajadores || (d.items || []).length} colab.)</option>
                        <option value="OFICINA">Solo Oficina (${tot.total_oficina || 0})</option>
                        <option value="CAMPO">Solo Campo (${tot.total_campo || 0})</option>
                    </select>
                </div>
                <div class="pl-field">
                    <label>Área (opcional)</label>
                    <select id="plbm-area">
                        <option value="">Todas las áreas</option>
                        ${(d.areas || []).map(a => `<option value="${esc(a)}">${esc(a)}</option>`).join('')}
                    </select>
                </div>
            </div>`;

        const btns = `
            <button type="button" class="pl-btn" id="plbm-cancel">Cancelar</button>
            <button type="button" class="pl-btn pl-btn-danger" id="plbm-run"><i class="fas fa-download"></i> Descargar Boletas</button>`;

        abrirModal('Emitir Boletas de Pago del Periodo (A4)', 'fa-file-pdf', cuerpo, btns, '600px');
        document.getElementById('plbm-cancel').addEventListener('click', cerrarModal);
        const btnBrand = document.getElementById('plbm-cfg-brand');
        if (btnBrand) {
            btnBrand.addEventListener('click', () => {
                cerrarModal();
                state.tab = 'config';
                render();
            });
        }
        document.getElementById('plbm-run').addEventListener('click', () => {
            const modoEl = document.querySelector('input[name="plbm-modo"]:checked');
            const modo = modoEl ? modoEl.value : '2x1';
            const mod = document.getElementById('plbm-mod').value;
            const area = document.getElementById('plbm-area').value;
            const params = new URLSearchParams({ modo });
            if (mod) params.set('modalidad', mod);
            if (area) params.set('area', area);
            window.open(`/api/planilla/periodos/${per.id}/boletas_pdf?${params.toString()}`, '_blank');
            cerrarModal();
        });
    }

    async function subirArchivoBranding(tipo, file) {
        const fd = new FormData();
        fd.append('tipo', tipo);
        fd.append('archivo', file);
        try {
            const res = await fetch('/api/planilla/config/archivo', { method: 'POST', body: fd });
            const body = await res.json().catch(() => ({}));
            if (!res.ok) throw new Error(body.error || body.mensaje || ('Error HTTP ' + res.status));
            state.config = body.config || state.config;
            if (state.data && body.config) state.data.config = body.config;
            toast(body.mensaje || 'Imagen guardada correctamente', 'success');
            render();
        } catch (err) {
            toast(err.message, 'error');
        }
    }

    async function eliminarArchivoBranding(tipo) {
        const lbl = tipo === 'logo' ? 'el logo de la empresa' : 'la firma del empleador';
        if (!confirm(`¿Quitar ${lbl} de las boletas?`)) return;
        try {
            const res = await apiJson(`/api/planilla/config/archivo/${tipo}`, { method: 'DELETE' });
            state.config = res.config || state.config;
            if (state.data && res.config) state.data.config = res.config;
            toast(res.mensaje || 'Eliminado', 'success');
            render();
        } catch (err) {
            toast(err.message, 'error');
        }
    }

    async function resincronizarPeriodoActual() {
        const per = state.data && state.data.periodo;
        if (!per) return;
        const btn = document.getElementById('pl-btn-resync-actual');
        if (btn) {
            btn.disabled = true;
            btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Actualizando...';
        }
        try {
            const res = await apiJson('/api/planilla/generar', {
                method: 'POST',
                body: JSON.stringify({
                    anio: per.anio,
                    mes: per.mes,
                    fecha_inicio: per.fecha_inicio,
                    fecha_fin: per.fecha_fin,
                    vac_regularidad_min: per.vac_regularidad_min || 1,
                }),
            });
            toast(res.mensaje || 'Periodo actualizado correctamente', 'success');
            await cargarPeriodos(res.periodo_id);
        } catch (err) {
            toast(err.message, 'error');
            if (btn) {
                btn.disabled = false;
                btn.innerHTML = '<i class="fas fa-arrows-rotate"></i> Actualizar este Periodo';
            }
        }
    }

    async function aplicarControlAsistencia(modo, detId) {
        if (!state.periodoId) return;
        const msgs = {
            todo: detId
                ? '¿Aplicar los descuentos y horas extras de Control de Asistencia a este colaborador?'
                : '¿Aplicar TODOS los descuentos (tardanzas, permisos sin goce, deuda vencida) y Horas Extras netas de Control de Asistencia al personal de OFICINA? (El personal de Campo no se modifica).',
            descuentos: '¿Aplicar los descuentos sugeridos por tardanzas, salidas antes, permisos sin goce y deuda vencida al personal de OFICINA?',
            he: '¿Aplicar las Horas Extras netas (25% y 35% descontando compensaciones) del Banco de Horas al personal de OFICINA?',
            limpiar: '¿Revertir a S/ 0.00 los descuentos por tardanzas y las horas extras del personal de OFICINA?',
        };
        if (!confirm(msgs[modo] || '¿Confirmar acción?')) return;
        try {
            const payload = { modo };
            if (detId) payload.det_id = detId;
            const res = await apiJson(`/api/planilla/periodos/${state.periodoId}/aplicar_control_asistencia`, {
                method: 'POST',
                body: JSON.stringify(payload),
            });
            toast(res.mensaje || 'Actualizado', 'success');
            await cargarDetallePeriodo(state.periodoId);
        } catch (err) {
            toast(err.message, 'error');
        }
    }

    async function cambiarEstadoPeriodo(nuevoEstado) {
        const msg = nuevoEstado === 'CERRADA'
            ? '¿Cerrar esta planilla? Al cerrarla se aplicarán definitivamente las cuotas de Equipos Móviles y quedará lista para promedios históricos de 6 meses.'
            : '¿Reabrir esta planilla en estado BORRADOR para editar o resincronizar?';
        if (!confirm(msg)) return;
        try {
            const res = await apiJson(`/api/planilla/periodos/${state.periodoId}/estado`, {
                method: 'POST',
                body: JSON.stringify({ estado: nuevoEstado })
            });
            toast(res.mensaje, 'success');
            await cargarPeriodos(state.periodoId);
        } catch (err) {
            toast(err.message, 'error');
        }
    }

    async function eliminarBorrador() {
        if (!confirm('¿Eliminar completamente este borrador de planilla?')) return;
        try {
            const res = await apiJson(`/api/planilla/periodos/${state.periodoId}`, { method: 'DELETE' });
            toast(res.mensaje, 'success');
            state.periodoId = null;
            await cargarPeriodos();
        } catch (err) {
            toast(err.message, 'error');
        }
    }

    window.iniciarModuloPlanilla = function () {
        if (!state.iniciado) {
            state.iniciado = true;
            cargarPeriodos();
        } else {
            render();
        }
    };
})();
