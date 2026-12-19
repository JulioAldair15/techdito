/* =============================================================================
 * CENTRO DE CONTROL EJECUTIVO (PANTALLA DE INICIO) — TECHDITO
 * Carga asíncrona (silenciosa, sin bloquear) de KPIs y pendientes en vivo
 * filtrados por RBAC + grilla simétrica de módulos autorizados con filtro.
 * ============================================================================= */
(function () {
    'use strict';

    function esc(v) {
        return String(v == null ? '' : v)
            .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
    }

    function abrirDestino(seccion, subtab) {
        if (typeof window.showSection === 'function') {
            window.showSection(seccion);
        }
        if (seccion === 'equipos_moviles' && subtab) {
            setTimeout(function () {
                if (window.emApp && typeof window.emApp.cambiarTab === 'function') {
                    window.emApp.cambiarTab(subtab);
                }
            }, 220);
        }
    }

    function renderAccesosRapidos(filtroTxt) {
        const grid = document.getElementById('hm-quick-grid');
        if (!grid) return;
        const cat = window.CATALOGO_MODULOS || {};
        const lista = Object.values(cat);
        if (!lista.length) return;

        const q = String(filtroTxt || '').trim().toLowerCase();
        const filtrados = q
            ? lista.filter(m => (`${m.nombre || ''} ${m.categoria || ''} ${m.seccion || ''}`).toLowerCase().includes(q))
            : lista;

        if (!filtrados.length) {
            grid.innerHTML = `<div style="grid-column:1/-1;text-align:center;padding:22px;color:#64748b;font-size:.82rem;">No se encontraron módulos para "<b>${esc(filtroTxt)}</b>".</div>`;
            return;
        }

        grid.innerHTML = filtrados.map(m => `
            <button type="button" class="hm-qcard" data-sec="${esc(m.seccion)}">
                <div class="hm-qcard-ico"><i class="fas ${esc(m.icono || 'fa-cube')}"></i></div>
                <div class="hm-qcard-txt">
                    <b>${esc(m.nombre)}</b>
                    <span>${esc(m.categoria || 'Módulo del sistema')}</span>
                </div>
            </button>
        `).join('');

        grid.querySelectorAll('.hm-qcard').forEach(btn => {
            btn.addEventListener('click', () => abrirDestino(btn.dataset.sec));
        });
    }

    async function cargarResumenInicio() {
        const btnRef = document.getElementById('hm-btn-refrescar');
        if (btnRef) btnRef.classList.add('girando');

        try {
            const resp = await fetch('/api/inicio/resumen?silencioso=1', { credentials: 'same-origin' });
            if (!resp.ok) return;
            const d = await resp.json();

            // 1. Saludo, fecha y periodo
            const elSal = document.getElementById('hm-saludo-prefijo');
            const elFec = document.getElementById('hm-fecha-hoy');
            const elPer = document.getElementById('hm-periodo-etiqueta');
            const elCie = document.getElementById('hm-periodo-cierre');
            if (elSal && d.saludo) elSal.textContent = d.saludo + ', ';
            if (elFec && d.fecha_texto) elFec.textContent = `${d.fecha_texto} · ${d.hora_lima || ''}`;
            if (d.periodo) {
                if (elPer) elPer.textContent = `Periodo ${d.periodo.etiqueta}`;
                if (elCie) {
                    elCie.textContent = d.periodo.dias_restantes === 0
                        ? `Cierra hoy (${d.periodo.fecha_cierre})`
                        : `Cierra en ${d.periodo.dias_restantes} día(s) (${d.periodo.fecha_cierre})`;
                }
            }

            // 2. KPIs en vivo
            const kpiBox = document.getElementById('hm-kpis');
            const kpis = d.kpis || [];
            if (kpiBox) {
                if (!kpis.length) {
                    kpiBox.style.display = 'none';
                } else {
                    kpiBox.style.display = 'grid';
                    kpiBox.innerHTML = kpis.map(k => `
                        <div class="hm-kpi" data-sec="${esc(k.seccion)}">
                            <div class="hm-kpi-ico ${esc(k.color || 'blue')}"><i class="fas ${esc(k.icono || 'fa-chart-line')}"></i></div>
                            <div class="hm-kpi-txt">
                                <div class="hm-kpi-lbl">${esc(k.titulo)}</div>
                                <div class="hm-kpi-val">${Number(k.valor || 0).toLocaleString('es-PE')}</div>
                                <div class="hm-kpi-sub">${esc(k.subtitulo || '')}</div>
                            </div>
                        </div>
                    `).join('');
                    kpiBox.querySelectorAll('.hm-kpi').forEach(el => {
                        el.addEventListener('click', () => abrirDestino(el.dataset.sec));
                    });
                }
            }

            // 3. Pendientes accionables en vivo
            const pendBox = document.getElementById('hm-pendientes-list');
            const pendBadge = document.getElementById('hm-pendientes-count');
            const pends = d.pendientes || [];
            if (pendBadge) {
                const totItems = pends.reduce((acc, x) => acc + Number(x.valor || 0), 0);
                pendBadge.textContent = pends.length ? `${pends.length} alerta(s) · ${totItems}` : 'Al día';
                pendBadge.className = 'hm-count-pill ' + (pends.length ? 'warn' : 'ok');
            }
            if (pendBox) {
                if (!pends.length) {
                    pendBox.innerHTML = `
                        <div class="hm-todo-ok">
                            <i class="fas fa-circle-check"></i>
                            <div>
                                <b>¡Todo al día!</b>
                                <span>No tienes pendientes urgentes en tus módulos autorizados en este momento.</span>
                            </div>
                        </div>`;
                } else {
                    pendBox.innerHTML = pends.map(p => `
                        <div class="hm-pend-item ${esc(p.nivel || 'info')}" data-sec="${esc(p.seccion)}" data-sub="${esc(p.subtab || '')}">
                            <div class="hm-pend-ico"><i class="fas ${esc(p.icono || 'fa-bell')}"></i></div>
                            <div class="hm-pend-body">
                                <b>${esc(p.titulo)}</b>
                                <span>${esc(p.detalle || '')}</span>
                            </div>
                            <div class="hm-pend-der">
                                <span class="hm-pend-num">${Number(p.valor || 0)}</span>
                                <span class="hm-pend-cta">${esc(p.accion || 'Atender')} <i class="fas fa-arrow-right"></i></span>
                            </div>
                        </div>
                    `).join('');
                    pendBox.querySelectorAll('.hm-pend-item').forEach(el => {
                        el.addEventListener('click', () => abrirDestino(el.dataset.sec, el.dataset.sub));
                    });
                }
            }
        } catch (_) {
            // Silencioso: nunca bloquea ni interrumpe la pantalla de inicio
        } finally {
            if (btnRef) btnRef.classList.remove('girando');
        }
    }

    function iniciarHome() {
        const welcome = document.getElementById('welcome-message');
        if (!welcome) return;

        renderAccesosRapidos('');

        const busc = document.getElementById('hm-buscar-modulo');
        if (busc) {
            busc.addEventListener('input', () => renderAccesosRapidos(busc.value));
        }

        const btnRef = document.getElementById('hm-btn-refrescar');
        if (btnRef) {
            btnRef.addEventListener('click', cargarResumenInicio);
        }

        cargarResumenInicio();

        // Refrescar pendientes silenciosamente cada vez que el usuario regrese a la pantalla de inicio
        new MutationObserver(() => {
            if (welcome.style.display !== 'none') {
                cargarResumenInicio();
            }
        }).observe(welcome, { attributes: true, attributeFilter: ['style', 'class'] });
    }

    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', iniciarHome);
    else iniciarHome();
})();
