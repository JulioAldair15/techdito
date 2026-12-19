/* =============================================================================
 * MÓDULO: VACACIONES, DESCANSOS MÉDICOS Y LICENCIAS — TECHDITO RRHH
 * Integrado en Gestión de Empleados, Planilla de Asistencias y Equipos Móviles.
 * ============================================================================= */
(function () {
    'use strict';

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
        const toks = normBusq(q).trim().split(/\s+/).filter(Boolean);
        if (!toks.length) return true;
        const h = normBusq(blob);
        return toks.every(t => h.includes(t));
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

    function sumarDiasIso(iso, dias) {
        if (!iso) return '';
        const p = iso.split('-').map(Number);
        const dt = new Date(p[0], p[1] - 1, p[2]);
        dt.setDate(dt.getDate() + Math.max(0, Number(dias || 1) - 1));
        return `${dt.getFullYear()}-${String(dt.getMonth() + 1).padStart(2, '0')}-${String(dt.getDate()).padStart(2, '0')}`;
    }

    function diffDias(ini, fin) {
        if (!ini || !fin) return 0;
        const a = new Date(ini + 'T00:00:00');
        const b = new Date(fin + 'T00:00:00');
        return Math.round((b - a) / 86400000) + 1;
    }

    function fmtBytes(b) {
        if (!b || b < 1024) return `${b || 0} B`;
        if (b < 1024 * 1024) return `${(b / 1024).toFixed(0)} KB`;
        return `${(b / (1024 * 1024)).toFixed(1)} MB`;
    }

    function iconoArchivo(nombre, mime) {
        const n = String(nombre || '').toLowerCase();
        const m = String(mime || '').toLowerCase();
        if (m.includes('pdf') || n.endsWith('.pdf')) return { cls: 'fa-file-pdf', color: '#dc2626' };
        if (m.includes('image') || /\.(png|jpe?g|webp|gif|bmp)$/.test(n)) return { cls: 'fa-file-image', color: '#0891b2' };
        if (n.endsWith('.doc') || n.endsWith('.docx') || m.includes('word')) return { cls: 'fa-file-word', color: '#2563eb' };
        if (n.endsWith('.xls') || n.endsWith('.xlsx') || m.includes('excel') || m.includes('sheet')) return { cls: 'fa-file-excel', color: '#059669' };
        return { cls: 'fa-file', color: '#64748b' };
    }

    const ACCEPT_SUSTENTOS = '.pdf,.png,.jpg,.jpeg,.webp,.gif,.bmp,.doc,.docx,.xls,.xlsx';

    function montarSelectorMultifile(containerEl) {
        const archivos = [];
        containerEl.innerHTML = `
            <div class="ra-dropzone">
                <div class="ra-drop-top">
                    <div class="ra-drop-info">
                        <i class="fas fa-cloud-arrow-up"></i>
                        <span>Selecciona o arrastra varios archivos (PDF, PNG, JPG, Word, Excel — máx. 15 MB c/u)</span>
                    </div>
                    <button type="button" class="ra-btn ra-btn-sm ra-dz-btn"><i class="fas fa-folder-open"></i> Elegir archivos</button>
                    <input type="file" class="ra-dz-inp" multiple accept="${ACCEPT_SUSTENTOS}" style="display:none">
                </div>
                <div class="ra-file-list"></div>
            </div>
        `;
        const dz = containerEl.querySelector('.ra-dropzone');
        const inp = containerEl.querySelector('.ra-dz-inp');
        const btn = containerEl.querySelector('.ra-dz-btn');
        const listEl = containerEl.querySelector('.ra-file-list');

        const pintar = () => {
            if (!archivos.length) {
                listEl.innerHTML = '';
                return;
            }
            listEl.innerHTML = archivos.map((f, idx) => {
                const ic = iconoArchivo(f.name, f.type);
                return `
                    <span class="ra-file-chip" title="${esc(f.name)}">
                        <i class="fas ${ic.cls}" style="color:${ic.color}"></i>
                        <span>${esc(f.name)}</span>
                        <small>${fmtBytes(f.size)}</small>
                        <button type="button" data-idx="${idx}" title="Quitar">&times;</button>
                    </span>`;
            }).join('');
            listEl.querySelectorAll('button[data-idx]').forEach(b => {
                b.onclick = () => {
                    archivos.splice(Number(b.dataset.idx), 1);
                    pintar();
                };
            });
        };

        const agregarLista = (fileList) => {
            Array.from(fileList || []).forEach(f => {
                const dup = archivos.some(x => x.name === f.name && x.size === f.size && x.lastModified === f.lastModified);
                if (!dup) archivos.push(f);
            });
            pintar();
        };

        btn.onclick = () => inp.click();
        inp.onchange = () => {
            agregarLista(inp.files);
            inp.value = '';
        };
        dz.addEventListener('dragover', e => { e.preventDefault(); dz.classList.add('is-drag'); });
        dz.addEventListener('dragleave', () => dz.classList.remove('is-drag'));
        dz.addEventListener('drop', e => {
            e.preventDefault();
            dz.classList.remove('is-drag');
            agregarLista(e.dataTransfer && e.dataTransfer.files);
        });

        return { getFiles: () => archivos.slice() };
    }

    function tienePermiso(cod) {
        return (window.PERMISOS_USUARIO || []).includes(cod);
    }

    async function api(url, opts) {
        const resp = await fetch(url, Object.assign({ credentials: 'same-origin' }, opts || {}));
        const ct = resp.headers.get('content-type') || '';
        const data = ct.includes('application/json') ? await resp.json() : null;
        if (!resp.ok) throw new Error((data && (data.error || data.mensaje)) || `Error HTTP ${resp.status}`);
        return data;
    }

    function toast(msg, tipo) {
        const t = document.createElement('div');
        t.className = 'ra-toast ' + (tipo || '');
        t.innerHTML = `<i class="fas ${tipo === 'mal' ? 'fa-circle-exclamation' : 'fa-circle-check'}"></i><span>${esc(msg)}</span>`;
        document.body.appendChild(t);
        setTimeout(() => { if (t.parentNode) t.parentNode.removeChild(t); }, 4000);
    }

    function abrirModal(titulo, icono, cuerpoHtml, ftHtml) {
        const bg = document.createElement('div');
        bg.className = 'ra-modal-bg';
        bg.innerHTML = `
            <div class="ra-modal">
                <div class="ra-modal-hd">
                    <h3><i class="fas ${icono}"></i> ${titulo}</h3>
                    <button type="button" class="ra-modal-x" aria-label="Cerrar"><i class="fas fa-times"></i></button>
                </div>
                <div class="ra-modal-bd">${cuerpoHtml}</div>
                <div class="ra-modal-ft">${ftHtml || '<button type="button" class="ra-btn ra-m-close">Cerrar</button>'}</div>
            </div>`;
        const cerrar = () => {
            if (bg.parentNode) bg.parentNode.removeChild(bg);
            document.removeEventListener('keydown', onEsc);
        };
        const onEsc = e => { if (e.key === 'Escape') cerrar(); };
        bg.querySelector('.ra-modal-x').onclick = cerrar;
        bg.querySelectorAll('.ra-m-close').forEach(b => b.onclick = cerrar);
        bg.addEventListener('click', e => { if (e.target === bg) cerrar(); });
        document.addEventListener('keydown', onEsc);
        document.body.appendChild(bg);
        return { bg, cerrar };
    }

    const ESTADOS_META = {
        PROGRAMADA: { txt: 'Programada', cls: 'ra-b-blue' },
        EN_CURSO:   { txt: 'En Curso', cls: 'ra-b-green' },
        COMPLETADA: { txt: 'Completada', cls: 'ra-b-gray' },
        ANULADA:    { txt: 'Anulada', cls: 'ra-b-red' },
    };

    const ORDEN_TIPOS = [
        'VACACIONES', 'DM', 'MATERNIDAD', 'PATERNIDAD',
        'FALLECIMIENTO', 'FAMILIAR_GRAVE', 'LIC_GOCE', 'LIC_SIN_GOCE',
        'COMPENSACION', 'SUSPENSION', 'LACTANCIA',
    ];

    // Esquema dinámico de campos (visibilidad, etiqueta, placeholder y obligatoriedad) por tipo
    const CAMPOS_POR_TIPO = {
        VACACIONES: {
            ndoc: { show: true,  req: false, lbl: 'N° Papeleta / Solicitud', ph: 'Ej: PAP-VAC-2026-001 (opcional)' },
            ent:  { show: true,  req: false, lbl: 'Autorizado por / Jefatura', ph: 'Ej: Jefe de Área / RRHH' },
            mot:  { show: true,  req: false, lbl: 'Nota breve (opcional)', ph: 'Ej: Vacaciones programadas de diciembre' },
            sust: 'Papeleta o solicitud de vacaciones firmada (opcional)',
        },
        DM: {
            ndoc: { show: true,  req: true,  lbl: 'N° CITT o Certificado Médico (CMP)', ph: 'Ej: A-207-00012345-26 / CMP 45812' },
            ent:  { show: true,  req: true,  lbl: 'Centro de Salud / Médico', ph: 'Ej: Hospital Lazarte EsSalud / Dr. Pérez' },
            mot:  { show: true,  req: false, lbl: 'Diagnóstico / CIE-10', ph: 'Ej: J06.9 / Lumbalgia aguda' },
            sust: 'CITT de EsSalud o Certificado Médico Particular + receta/boleta',
        },
        MATERNIDAD: {
            ndoc: { show: true,  req: true,  lbl: 'N° CITT de Maternidad (EsSalud)', ph: 'Ej: CITT-M-2026-00451' },
            ent:  { show: true,  req: true,  lbl: 'Establecimiento EsSalud / Médico', ph: 'Ej: Hospital Víctor Lazarte - EsSalud' },
            mot:  { show: true,  req: false, lbl: 'Modalidad (Pre/Post natal)', ph: 'Ej: 49 pre + 49 post natal (98 días)' },
            sust: 'CITT de Maternidad emitido por EsSalud',
        },
        PATERNIDAD: {
            ndoc: { show: true,  req: true,  lbl: 'N° Cert. Nacido Vivo / Partida', ph: 'Ej: CNV-2026-88412 / Acta RENIEC' },
            ent:  { show: true,  req: false, lbl: 'Centro de Nacimiento / RENIEC', ph: 'Ej: Hospital Belén / Clínica San Pablo' },
            mot:  { show: true,  req: false, lbl: 'Tipo de parto / Detalle', ph: 'Ej: Parto normal (10d) / Múltiple (20d)' },
            sust: 'Certificado de Nacido Vivo o Partida de Nacimiento',
        },
        FALLECIMIENTO: {
            mot:  { show: true,  req: true,  lbl: 'Parentesco con el fallecido', ph: 'Ej: Padre, Madre, Cónyuge, Hijo(a), Hermano(a)' },
            ndoc: { show: true,  req: false, lbl: 'N° Acta / Cert. de Defunción', ph: 'Ej: Acta RENIEC N° ...' },
            ent:  { show: true,  req: false, lbl: 'Lugar / Término de distancia', ph: 'Ej: Trujillo / Otra provincia' },
            sust: 'Acta o Certificado de Defunción y sustento de vínculo',
        },
        FAMILIAR_GRAVE: {
            mot:  { show: true,  req: true,  lbl: 'Familiar afectado y diagnóstico', ph: 'Ej: Madre - Hospitalización UCI' },
            ndoc: { show: true,  req: true,  lbl: 'N° Certificado Médico (Ley 30012)', ph: 'Ej: Anexo Ley 30012 / CMP' },
            ent:  { show: true,  req: true,  lbl: 'Establecimiento de Salud', ph: 'Ej: Hospital Regional / Clínica' },
            sust: 'Certificado médico oficial del familiar (Anexo Ley 30012)',
        },
        LIC_GOCE: {
            mot:  { show: true,  req: true,  lbl: 'Motivo de la licencia', ph: 'Ej: Onomástico, Citación judicial, Capacitación' },
            ent:  { show: true,  req: false, lbl: 'Autorizado por / Entidad', ph: 'Ej: Jefatura / Poder Judicial' },
            ndoc: { show: true,  req: false, lbl: 'N° Oficio / Citación / Constancia', ph: 'Ej: Oficio N° ... (opcional)' },
            sust: 'Citación, constancia o autorización de jefatura',
        },
        LIC_SIN_GOCE: {
            mot:  { show: true,  req: true,  lbl: 'Motivo personal', ph: 'Ej: Asuntos personales / Viaje familiar' },
            ent:  { show: true,  req: true,  lbl: 'Autorizado por / Jefatura', ph: 'Ej: Supervisor / RRHH' },
            ndoc: { show: false, req: false, lbl: '', ph: '' },
            sust: 'Solicitud firmada y aprobada por jefatura/RRHH',
        },
        SUSPENSION: {
            ndoc: { show: true,  req: true,  lbl: 'N° Memorándum / Carta Suspensión', ph: 'Ej: MEMO-RRHH-2026-014' },
            mot:  { show: true,  req: true,  lbl: 'Falta disciplinaria / Motivo RIT', ph: 'Ej: Incumplimiento de procedimiento' },
            ent:  { show: true,  req: false, lbl: 'Emitido por', ph: 'Ej: Jefatura de RRHH / Operaciones' },
            sust: 'Memorándum o Carta de Suspensión firmada',
        },
        COMPENSACION: {
            mot:  { show: true,  req: true,  lbl: 'Feriado o jornada que compensa', ph: 'Ej: Domingo/Feriado trabajado 08/12' },
            ent:  { show: true,  req: false, lbl: 'Autorizado por / Jefatura', ph: 'Ej: Supervisor de Área' },
            ndoc: { show: false, req: false, lbl: '', ph: '' },
            sust: 'Autorización de compensación / banco de horas (opcional)',
        },
        LACTANCIA: {
            mot:  { show: true,  req: true,  lbl: 'Horario de la hora de lactancia', ph: 'Ej: Ingreso 09:30 AM o Salida 04:30 PM' },
            ndoc: { show: true,  req: false, lbl: 'N° Partida de Nacimiento del menor', ph: 'Ej: Acta RENIEC / Fecha nac. bebé' },
            ent:  { show: false, req: false, lbl: '', ph: '' },
            sust: 'Partida de nacimiento del menor',
        },
    };

    function esquemaTipo(tipo) {
        return CAMPOS_POR_TIPO[tipo] || {
            ndoc: { show: true, req: false, lbl: 'N° Documento / Sustento', ph: 'Opcional' },
            ent:  { show: true, req: false, lbl: 'Entidad / Autorizado por', ph: 'Opcional' },
            mot:  { show: true, req: false, lbl: 'Motivo breve', ph: 'Detalle corto' },
            sust: 'PDF, PNG, JPG, Word, Excel',
        };
    }

    function aplicarCamposDinamicos(bg, prefix, tipo) {
        const esq = esquemaTipo(tipo);
        const specs = [
            { k: 'ndoc', wrap: `#${prefix}-w-ndoc`, lbl: `#${prefix}-l-ndoc`, inp: `#${prefix}-ndoc` },
            { k: 'ent',  wrap: `#${prefix}-w-ent`,  lbl: `#${prefix}-l-ent`,  inp: `#${prefix}-ent` },
            { k: 'mot',  wrap: `#${prefix}-w-mot`,  lbl: `#${prefix}-l-mot`,  inp: `#${prefix}-mot` },
        ];
        specs.forEach(s => {
            const cfg = esq[s.k] || { show: false, req: false, lbl: '', ph: '' };
            const wEl = bg.querySelector(s.wrap);
            const lEl = bg.querySelector(s.lbl);
            const iEl = bg.querySelector(s.inp);
            if (!wEl) return;
            wEl.style.display = cfg.show ? '' : 'none';
            wEl.classList.remove('has-error');
            if (iEl) {
                iEl.classList.remove('ra-invalid');
                iEl.placeholder = cfg.ph || '';
                iEl.required = !!(cfg.show && cfg.req);
                if (!cfg.show) iEl.value = '';
            }
            if (lEl && cfg.show) {
                lEl.innerHTML = `${esc(cfg.lbl)}${cfg.req ? '<span class="ra-req">*</span>' : ''}`;
            }
        });
        const sustLbl = bg.querySelector(`#${prefix}-l-files`);
        if (sustLbl && esq.sust) {
            sustLbl.textContent = `Sustentos físicos — ${esq.sust} (multiselección: PDF, PNG, JPG, Word, Excel)`;
        }
    }

    function marcarErrorCampo(campoEl, inputEl, msg) {
        if (campoEl) {
            campoEl.classList.add('has-error');
            let err = campoEl.querySelector('.ra-err-msg');
            if (!err) {
                err = document.createElement('span');
                err.className = 'ra-err-msg';
                campoEl.appendChild(err);
            }
            err.textContent = msg || 'Campo obligatorio';
        }
        if (inputEl) {
            inputEl.classList.add('ra-invalid');
            const csWrap = inputEl.nextElementSibling;
            if (csWrap && csWrap.classList && csWrap.classList.contains('td-cs-wrap')) {
                csWrap.classList.add('ra-invalid');
            }
        }
    }

    function limpiarErrorCampo(campoEl, inputEl) {
        if (campoEl) campoEl.classList.remove('has-error');
        if (inputEl) {
            inputEl.classList.remove('ra-invalid');
            const csWrap = inputEl.nextElementSibling;
            if (csWrap && csWrap.classList && csWrap.classList.contains('td-cs-wrap')) {
                csWrap.classList.remove('ra-invalid');
            }
        }
    }

    function opcionesPeriodosVac(periodos, selVal) {
        const cumpl = (periodos || []).filter(p => p.es_cumplido);
        const sel = String(selVal || '').trim();
        let html = `<option value="">Automático (más antiguo · FIFO)</option>`;
        cumpl.forEach(p => {
            const extra = p.estado === 'COMPLETO'
                ? 'Completo'
                : (p.estado === 'VENCIDO' ? `${p.pendientes}d disp. · Vencido` : `${p.pendientes}d disp.`);
            html += `<option value="${esc(p.label)}" ${sel === p.label ? 'selected' : ''}>${esc(p.label)} (${extra})</option>`;
        });
        if (sel && !cumpl.some(p => p.label === sel)) {
            html += `<option value="${esc(sel)}" selected>${esc(sel)}</option>`;
        }
        return html;
    }

    const ESTADO_VAC_META = {
        EN_VACACIONES:     { txt: 'En Vacaciones Hoy', cls: 'ra-b-purple', ico: 'fa-umbrella-beach' },
        VENCIDAS:          { txt: '¡Vencidas (Riesgo)!', cls: 'ra-b-red', ico: 'fa-triangle-exclamation' },
        POR_VENCER:        { txt: 'Por Vencer', cls: 'ra-b-amber', ico: 'fa-clock' },
        SIN_TOMAR:         { txt: 'Aún No Toma', cls: 'ra-b-amber', ico: 'fa-calendar-xmark' },
        PENDIENTE:         { txt: 'Con Saldo Pendiente', cls: 'ra-b-blue', ico: 'fa-calendar-day' },
        AL_DIA:            { txt: 'Al Día', cls: 'ra-b-green', ico: 'fa-check-circle' },
        SIN_FECHA_INGRESO: { txt: 'Sin Fecha Ingreso', cls: 'ra-b-gray', ico: 'fa-circle-question' },
    };

    const RA = {
        vistaActual: 'directorio',
        cargadoUnaVez: false,
        tipos: {},
        empleados: [],
        ausencias: [],
        kpis: {},
        alertas: {},
        fechaCorteAlertas: '',
        filtros: { tipo: '', estado: '', anio: String(new Date().getFullYear()), q: '', kpi: '' },
        vacData: { empleados: [], areas: [], kpis: {} },
        vacFiltros: { area: '', estado: '', q: '', kpi: '', incluirCesados: false },

        puedeGestionar() { return tienePermiso('empleados.gestionar'); },

        iniciar() {
            const tabs = document.getElementById('ge-subtabs');
            const btnNueva = document.getElementById('ra-btn-nueva-global');
            const btnCorte = document.getElementById('ra-btn-corte-global');
            if (!tabs) return;
            if (btnNueva) {
                btnNueva.style.display = this.puedeGestionar() ? 'inline-flex' : 'none';
                btnNueva.onclick = () => this.modalRegistrar(null, null, this.vistaActual === 'vacaciones' ? { tipo: 'VACACIONES' } : null);
            }
            if (btnCorte) {
                btnCorte.style.display = 'none';
                btnCorte.onclick = () => this.modalConfigurarCorte();
            }
            tabs.querySelectorAll('.ra-tab').forEach(btn => {
                btn.onclick = () => this.cambiarVista(btn.dataset.geTab);
            });
            this.cargarBadgeSilencioso();
        },

        async cargarBadgeSilencioso() {
            try {
                const [d, v] = await Promise.all([
                    api('/api/empleados/ausencias'),
                    api('/api/empleados/ausencias/vacaciones').catch(() => null),
                ]);
                this.tipos = d.tipos || this.tipos;
                this.fechaCorteAlertas = d.fecha_corte_alertas || this.fechaCorteAlertas;
                this.actualizarBadge(d.kpis || {});
                if (v && v.kpis) this.actualizarBadgeVac(v.kpis);
            } catch (_) {}
        },

        actualizarBadge(k) {
            const b = document.getElementById('ra-tab-badge');
            if (!b) return;
            const n = (k.pendientes_custodia || 0) + (k.sin_sustento_pdf || 0) + (k.subsidio_essalud || 0) + (k.pendientes_asistencia || 0);
            b.textContent = n;
            b.style.display = n > 0 ? 'inline-block' : 'none';
        },

        actualizarBadgeVac(kv) {
            const b = document.getElementById('ra-vac-badge');
            if (!b) return;
            const n = (kv.en_riesgo || 0);
            b.textContent = n;
            b.style.display = n > 0 ? 'inline-block' : 'none';
        },

        cambiarVista(vista) {
            this.vistaActual = vista;
            document.querySelectorAll('#ge-subtabs .ra-tab').forEach(b => {
                b.classList.toggle('active', b.dataset.geTab === vista);
            });
            const vDir = document.getElementById('ge-vista-directorio');
            const vVac = document.getElementById('ge-vista-vacaciones');
            const vAus = document.getElementById('ge-vista-ausencias');
            const btnCorte = document.getElementById('ra-btn-corte-global');
            if (vDir) vDir.style.display = vista === 'directorio' ? '' : 'none';
            if (vVac) vVac.style.display = vista === 'vacaciones' ? '' : 'none';
            if (vAus) vAus.style.display = vista === 'ausencias' ? '' : 'none';
            if (btnCorte) btnCorte.style.display = (this.puedeGestionar() && vista === 'ausencias') ? 'inline-flex' : 'none';
            if (vista === 'vacaciones') this.cargarVacaciones();
            if (vista === 'ausencias') this.cargarBandeja();
        },

        async cargarEmpleados() {
            if (this.empleados.length) return this.empleados;
            try {
                const r = await api('/api/empleados/select');
                this.empleados = Array.isArray(r) ? r : (r.empleados || []);
            } catch (_) {
                this.empleados = [];
            }
            return this.empleados;
        },

        async cargarBandeja() {
            const root = document.getElementById('ra-app');
            if (!root) return;
            root.innerHTML = '<div class="ra-table-wrap"><div class="ra-vacio"><i class="fas fa-circle-notch fa-spin" style="color:#0891b2"></i><b>Cargando vacaciones, descansos médicos y licencias...</b></div></div>';

            try {
                const qs = new URLSearchParams();
                if (this.filtros.tipo) qs.set('tipo', this.filtros.tipo);
                if (this.filtros.estado) qs.set('estado', this.filtros.estado);
                if (this.filtros.anio) qs.set('anio', this.filtros.anio);

                const [d] = await Promise.all([
                    api(`/api/empleados/ausencias?${qs.toString()}`),
                    this.cargarEmpleados(),
                ]);
                this.ausencias = d.ausencias || [];
                this.kpis = d.kpis || {};
                this.alertas = d.alertas || {};
                this.tipos = d.tipos || this.tipos;
                this.fechaCorteAlertas = d.fecha_corte_alertas || this.fechaCorteAlertas;
                this.cargadoUnaVez = true;
                this.actualizarBadge(this.kpis);
                this.pintarBandeja(root);
            } catch (e) {
                root.innerHTML = `<div class="ra-alert"><i class="fas fa-circle-exclamation"></i><div><b>Error al cargar:</b> ${esc(e.message)}</div></div>`;
            }
        },

        pintarBandeja(root) {
            const k = this.kpis;
            const al = this.alertas;
            const f = this.filtros;
            const anioAct = new Date().getFullYear();
            const anios = [anioAct + 1, anioAct, anioAct - 1, anioAct - 2];

            const alCustodia = (al.custodia_pendiente || []).length ? `
                <div class="ra-alert amber">
                    <i class="fas fa-mobile-screen-button"></i>
                    <div style="flex:1">
                        <b>${al.custodia_pendiente.length} colaborador(es) salen o están de vacaciones con celular/Power Bank aún activo (sin custodia):</b>
                        <div class="ra-alert-list">
                            ${al.custodia_pendiente.map(c => `
                                <div class="ra-alert-item">
                                    <div>
                                        <b>${esc(c.colaborador)}</b> · ${esc(c.area)}
                                        <span class="ra-sub">Vacaciones: ${fmtFecha(c.fecha_inicio)} al ${fmtFecha(c.fecha_fin)} · Equipos: <b>${esc(c.equipos.join(', '))}</b></span>
                                    </div>
                                    ${this.puedeGestionar() ? `<button type="button" class="ra-btn ra-btn-sm ra-btn-prim ra-act-cust" data-id="${c.ausencia_id}" data-acc="custodiar"><i class="fas fa-umbrella-beach"></i> Pasar a Custodia</button>` : ''}
                                </div>
                            `).join('')}
                        </div>
                    </div>
                </div>` : '';

            const alRetorno = (al.retornos_proximos || []).length ? `
                <div class="ra-alert cyan">
                    <i class="fas fa-undo"></i>
                    <div style="flex:1">
                        <b>${al.retornos_proximos.length} colaborador(es) terminan vacaciones pronto y tienen equipo en custodia para reentregar:</b>
                        <div class="ra-alert-list">
                            ${al.retornos_proximos.map(c => `
                                <div class="ra-alert-item">
                                    <div>
                                        <b>${esc(c.colaborador)}</b> · Fin vacaciones: <b>${fmtFecha(c.fecha_fin)}</b>
                                        <span class="ra-sub">En custodia: ${esc(c.equipos.join(', '))}</span>
                                    </div>
                                    ${this.puedeGestionar() ? `<button type="button" class="ra-btn ra-btn-sm ra-btn-ok ra-act-cust" data-id="${c.ausencia_id}" data-acc="reentregar"><i class="fas fa-hand-holding"></i> Reentregar Equipo</button>` : ''}
                                </div>
                            `).join('')}
                        </div>
                    </div>
                </div>` : '';

            const alEssalud = (al.subsidio_essalud || []).length ? `
                <div class="ra-alert">
                    <i class="fas fa-hospital-user"></i>
                    <div style="flex:1">
                        <b>Alerta Subsidio EsSalud (Ley 26790 — más de 20 días de DM en el año):</b>
                        <div class="ra-alert-list">
                            ${al.subsidio_essalud.map(c => `
                                <div class="ra-alert-item">
                                    <div>
                                        <b>${esc(c.colaborador)}</b> (${esc(c.dni)}) · ${esc(c.area)}
                                        <span class="ra-sub">Año ${c.anio}: <b>${c.dias_dm_anio} días</b> de DM acumulados (20d empleador + <b style="color:#dc2626">${c.dias_subsidio} días Subsidio EsSalud</b>)</span>
                                    </div>
                                    <span class="ra-badge ra-b-red">Tramitar reembolso EsSalud</span>
                                </div>
                            `).join('')}
                        </div>
                    </div>
                </div>` : '';

            const pendAsist = al.pendientes_asistencia || [];
            let mostrarTodosPend = false;

            root.innerHTML = `
                <div class="ra-kpis">
                    <button type="button" class="ra-kpi ${f.kpi === 'vac_hoy' ? 'active' : ''}" data-kpi="vac_hoy">
                        <div class="ra-kpi-ico purple"><i class="fas fa-umbrella-beach"></i></div>
                        <div><div class="ra-kpi-lbl">Vacaciones Hoy</div><div class="ra-kpi-val">${k.en_vacaciones_hoy || 0}</div></div>
                    </button>
                    <button type="button" class="ra-kpi ${f.kpi === 'dm_hoy' ? 'active' : ''}" data-kpi="dm_hoy">
                        <div class="ra-kpi-ico red"><i class="fas fa-notes-medical"></i></div>
                        <div><div class="ra-kpi-lbl">Descanso Médico Hoy</div><div class="ra-kpi-val">${k.en_dm_hoy || 0}</div></div>
                    </button>
                    <button type="button" class="ra-kpi ${f.kpi === 'lic_hoy' ? 'active' : ''}" data-kpi="lic_hoy">
                        <div class="ra-kpi-ico cyan"><i class="fas fa-id-card-clip"></i></div>
                        <div><div class="ra-kpi-lbl">Licencias Hoy</div><div class="ra-kpi-val">${k.en_licencia_hoy || 0}</div></div>
                    </button>
                    <button type="button" class="ra-kpi" id="ra-kpi-pend-asist" style="${pendAsist.length ? 'border-color:#f59e0b;background:#fffbeb' : ''}">
                        <div class="ra-kpi-ico amber"><i class="fas fa-clipboard-check"></i></div>
                        <div><div class="ra-kpi-lbl">Pend. Asistencias</div><div class="ra-kpi-val" style="${pendAsist.length ? 'color:#b45309' : ''}">${k.pendientes_asistencia || 0}</div></div>
                    </button>
                    <button type="button" class="ra-kpi ${f.kpi === 'essalud' ? 'active' : ''}" data-kpi="essalud">
                        <div class="ra-kpi-ico amber"><i class="fas fa-hospital"></i></div>
                        <div><div class="ra-kpi-lbl">Subsidio EsSalud (>20d)</div><div class="ra-kpi-val">${k.subsidio_essalud || 0}</div></div>
                    </button>
                    <button type="button" class="ra-kpi ${f.kpi === 'sin_doc' ? 'active' : ''}" data-kpi="sin_doc">
                        <div class="ra-kpi-ico blue"><i class="fas fa-file-circle-exclamation"></i></div>
                        <div><div class="ra-kpi-lbl">Sin Sustento PDF</div><div class="ra-kpi-val">${k.sin_sustento_pdf || 0}</div></div>
                    </button>
                </div>

                <div class="ra-corte-strip">
                    <div>
                        <i class="fas fa-shield-halved" style="color:#0891b2;margin-right:5px"></i>
                        <b>Control de alertas de Asistencias activo desde:</b> <span style="color:#0f172a;font-weight:700">${fmtFecha(this.fechaCorteAlertas)}</span>
                        <span style="color:#64748b"> · Las marcas anteriores se consideran histórico ya gestionado manualmente (y siguen contando en Control de Vacaciones).</span>
                    </div>
                    ${this.puedeGestionar() ? '<button type="button" class="ra-btn ra-btn-sm" id="ra-corte-inline"><i class="fas fa-sliders"></i> Cambiar fecha</button>' : ''}
                </div>
                <div id="ra-pend-asist-wrap"></div>
                ${alCustodia}
                ${alRetorno}
                ${alEssalud}

                <div class="ra-barra">
                    <div class="ra-campo">
                        <label>Tipo de Registro</label>
                        <select class="ra-sel" id="ra-f-tipo">
                            <option value="">Todos los tipos</option>
                            ${Object.entries(this.tipos).map(([tk, tv]) => `<option value="${tk}" ${f.tipo === tk ? 'selected' : ''}>${esc(tv.nombre)} (${esc(tv.codigo_asistencia)})</option>`).join('')}
                        </select>
                    </div>
                    <div class="ra-campo">
                        <label>Estado</label>
                        <select class="ra-sel" id="ra-f-est">
                            <option value="">Todos</option>
                            ${Object.entries(ESTADOS_META).map(([ek, ev]) => `<option value="${ek}" ${f.estado === ek ? 'selected' : ''}>${ev.txt}</option>`).join('')}
                        </select>
                    </div>
                    <div class="ra-campo" style="min-width:110px">
                        <label>Año</label>
                        <select class="ra-sel" id="ra-f-anio">
                            <option value="">Todos</option>
                            ${anios.map(y => `<option value="${y}" ${String(f.anio) === String(y) ? 'selected' : ''}>${y}</option>`).join('')}
                        </select>
                    </div>
                    <div class="ra-campo grow">
                        <label>Buscar en vivo (colaborador, DNI, CITT, entidad, motivo)</label>
                        <input type="search" class="ra-inp" id="ra-f-q" value="${esc(f.q)}" placeholder="Escribe cualquier letra, nombre, DNI o N° CITT...">
                    </div>
                </div>

                <div class="ra-table-wrap" id="ra-tbl-wrap"></div>
            `;

            const wrap = document.getElementById('ra-tbl-wrap');
            const pintarTabla = () => {
                const q = this.filtros.q || '';
                const kpi = this.filtros.kpi || '';
                const filas = this.ausencias.filter(a => {
                    if (kpi === 'vac_hoy' && !(a.estado === 'EN_CURSO' && a.tipo === 'VACACIONES')) return false;
                    if (kpi === 'dm_hoy' && !(a.estado === 'EN_CURSO' && a.tipo === 'DM')) return false;
                    if (kpi === 'lic_hoy' && !(a.estado === 'EN_CURSO' && a.tipo !== 'VACACIONES' && a.tipo !== 'DM')) return false;
                    if (kpi === 'essalud' && !a.es_subsidio_essalud) return false;
                    if (kpi === 'sin_doc' && !a.falta_sustento) return false;
                    const blob = `${a.codigo} ${a.colaborador} ${a.dni} ${a.area} ${a.tipo_nombre} ${a.codigo_asistencia} ${a.nro_documento_medico} ${a.entidad_emisora} ${a.motivo}`;
                    return matchBusq(blob, q);
                });

                wrap.innerHTML = filas.length ? `
                    <table class="ra-table">
                        <thead>
                            <tr>
                                <th>Colaborador / Área (${filas.length})</th>
                                <th>Tipo y Base</th>
                                <th>Periodo y Días</th>
                                <th>Sustento Físico (PDF / CITT)</th>
                                <th>Planilla / Custodia Equipo</th>
                                <th>Estado / Acciones</th>
                            </tr>
                        </thead>
                        <tbody>
                            ${filas.map(a => {
                                const em = ESTADOS_META[a.estado] || { txt: a.estado, cls: 'ra-b-gray' };
                                const docs = a.documentos || [];
                                const eqVac = (a.equipos_empleado || []).find(x => x.estado_asignacion === 'EN_VACACIONES');
                                return `
                                <tr class="${a.estado === 'ANULADA' ? 'is-anulada' : ''}">
                                    <td data-lbl="Colaborador">
                                        <b>${esc(a.colaborador)}</b>
                                        <span class="ra-sub">${esc(a.dni)} ${a.area ? '· ' + esc(a.area) : ''}</span>
                                        <span class="ra-sub" style="font-family:monospace;font-size:.69rem">${esc(a.codigo)}</span>
                                    </td>
                                    <td data-lbl="Tipo">
                                        <span class="ra-badge ra-b-${esc(a.tipo_color)}"><i class="fas ${esc(a.tipo_icono)}"></i> ${esc(a.tipo_nombre)} (${esc(a.codigo_asistencia)})</span>
                                        <span class="ra-sub">${a.con_goce ? 'Con goce de haber' : '<b style="color:#b45309">Sin goce de haber</b>'}</span>
                                        ${a.motivo ? `<span class="ra-sub">${esc(a.motivo)}</span>` : ''}
                                    </td>
                                    <td data-lbl="Periodo">
                                        <b>${fmtFecha(a.fecha_inicio)} → ${fmtFecha(a.fecha_fin)}</b>
                                        <span class="ra-sub"><b>${a.dias_totales} día(s)</b> calendario</span>
                                        ${a.tipo === 'DM' && a.dm_dias_acumulados_anio != null ? `
                                            <span class="ra-badge ${a.dm_dias_acumulados_anio > 20 ? 'ra-b-red' : 'ra-b-gray'}" style="margin-top:3px">
                                                ${a.dm_dias_acumulados_anio > 20 ? `EsSalud Subsidio (${a.dm_dias_acumulados_anio}d/año)` : `DM año: ${a.dm_dias_acumulados_anio}/20d`}
                                            </span>` : ''}
                                        ${a.tipo === 'MATERNIDAD' ? '<span class="ra-badge ra-b-pink" style="margin-top:3px">Subsidio EsSalud</span>' : ''}
                                    </td>
                                    <td data-lbl="Sustento Físico">
                                        ${a.nro_documento_medico ? `<div><b>N° ${esc(a.nro_documento_medico)}</b> ${a.entidad_emisora ? `<span style="color:#64748b">(${esc(a.entidad_emisora)})</span>` : ''}</div>` : ''}
                                        <div>
                                            ${docs.map(doc => {
                                                const ic = iconoArchivo(doc.nombre_original, doc.mime_type);
                                                return `
                                                <span class="ra-doc-chip" title="${esc(doc.nombre_original)}">
                                                    <i class="fas ${ic.cls}" style="color:${ic.color}"></i>
                                                    <a href="${esc(doc.url)}" target="_blank" rel="noopener">${esc(doc.nombre_original)}</a>
                                                    ${this.puedeGestionar() ? `<button type="button" class="ra-doc-del" data-doc="${doc.id}" title="Eliminar">&times;</button>` : ''}
                                                </span>`;
                                            }).join('')}
                                            ${a.falta_sustento ? '<span class="ra-badge ra-b-amber"><i class="fas fa-exclamation-triangle"></i> Falta sustento</span>' : ''}
                                            ${this.puedeGestionar() && a.estado !== 'ANULADA' ? `<button type="button" class="ra-btn ra-btn-sm ra-doc-up" data-id="${a.id}" style="height:24px;font-size:.69rem;margin-top:3px"><i class="fas fa-paperclip"></i> Adjuntar archivos</button>` : ''}
                                        </div>
                                    </td>
                                    <td data-lbl="Planilla / Equipo">
                                        <div style="display:flex;gap:4px;flex-wrap:wrap;align-items:center">
                                            ${a.sincronizado_planilla
                                                ? `<span class="ra-badge ra-b-green"><i class="fas fa-check"></i> Asist. y Planilla (${a.dias_planilla_escritos}d)</span>`
                                                : `<span class="ra-sub" style="margin:0">Sin marca en planilla</span>${this.puedeGestionar() && a.tipo !== 'LACTANCIA' && a.estado !== 'ANULADA' ? `<button type="button" class="ra-btn ra-btn-sm ra-act-sync" data-id="${a.id}" style="height:24px;font-size:.69rem" title="Registrar ahora en Asistencias, Planilla y Control de Asistencia"><i class="fas fa-rotate"></i> Sync Planilla</button>` : ''}`}
                                        </div>
                                        ${a.custodia_equipo_estado === 'PENDIENTE' ? `
                                            <div style="margin-top:4px">
                                                <span class="ra-badge ra-b-amber"><i class="fas fa-mobile-screen"></i> Celular sin custodia</span>
                                                ${this.puedeGestionar() ? `<button type="button" class="ra-btn ra-btn-sm ra-btn-prim ra-act-cust" data-id="${a.id}" data-acc="custodiar" style="height:24px;font-size:.69rem;margin-top:3px">Custodiar</button>` : ''}
                                            </div>` : ''}
                                        ${a.custodia_equipo_estado === 'EN_CUSTODIA' ? `
                                            <div style="margin-top:4px;display:flex;gap:4px;flex-wrap:wrap;align-items:center">
                                                <span class="ra-badge ra-b-purple"><i class="fas fa-lock"></i> En Custodia</span>
                                                ${eqVac ? `<a href="${esc(eqVac.pdf_vacaciones_url)}" target="_blank" rel="noopener" class="ra-btn ra-btn-sm" style="height:24px;font-size:.69rem"><i class="fas fa-file-pdf" style="color:#dc2626"></i> Ficha</a>` : ''}
                                                ${this.puedeGestionar() ? `<button type="button" class="ra-btn ra-btn-sm ra-btn-ok ra-act-cust" data-id="${a.id}" data-acc="reentregar" style="height:24px;font-size:.69rem">Reentregar</button>` : ''}
                                            </div>` : ''}
                                        ${a.custodia_equipo_estado === 'REENTREGADO' ? '<span class="ra-badge ra-b-green" style="margin-top:4px"><i class="fas fa-check"></i> Equipo reentregado</span>' : ''}
                                    </td>
                                    <td data-lbl="Estado y Acciones">
                                        <div style="margin-bottom:5px"><span class="ra-badge ${em.cls}">${esc(em.txt)}</span></div>
                                        ${this.puedeGestionar() && a.estado !== 'ANULADA' ? `
                                            <div class="ra-acc">
                                                <button type="button" class="ra-btn ra-btn-sm ra-act-edit" data-id="${a.id}" title="Editar fechas o documento"><i class="fas fa-pen"></i></button>
                                                <button type="button" class="ra-btn ra-btn-sm ra-btn-bad ra-act-anul" data-id="${a.id}" title="Anular registro y limpiar planilla"><i class="fas fa-ban"></i></button>
                                            </div>` : ''}
                                    </td>
                                </tr>`;
                            }).join('')}
                        </tbody>
                    </table>
                ` : '<div class="ra-vacio"><i class="fas fa-umbrella-beach"></i><b>Sin registros con estos filtros</b><p>Usa "Registrar Vacación / DM / Licencia" para cargar vacaciones, descansos médicos o permisos con su sustento PDF.</p></div>';

                wrap.querySelectorAll('.ra-doc-up').forEach(b => b.onclick = () => this.modalSubirDoc(Number(b.dataset.id)));
                wrap.querySelectorAll('.ra-doc-del').forEach(b => b.onclick = () => this.eliminarDoc(Number(b.dataset.doc)));
                wrap.querySelectorAll('.ra-act-edit').forEach(b => b.onclick = () => this.modalEditar(this.ausencias.find(x => x.id === Number(b.dataset.id))));
                wrap.querySelectorAll('.ra-act-anul').forEach(b => b.onclick = () => this.anularRegistro(Number(b.dataset.id)));
                wrap.querySelectorAll('.ra-act-cust').forEach(b => b.onclick = () => this.accionCustodia(Number(b.dataset.id), b.dataset.acc));
                wrap.querySelectorAll('.ra-act-sync').forEach(b => b.onclick = () => this.resincronizarPlanilla(Number(b.dataset.id)));
            };

            const pendWrap = document.getElementById('ra-pend-asist-wrap');
            const pintarPendientes = () => {
                if (!pendWrap) return;
                if (!pendAsist.length) { pendWrap.innerHTML = ''; return; }
                const q = this.filtros.q || '';
                const filt = pendAsist.filter(p => matchBusq(`${p.colaborador} ${p.dni} ${p.area} ${p.area_asistencia} ${p.tipo_nombre} ${p.codigo_asistencia}`, q));
                if (!filt.length) { pendWrap.innerHTML = ''; return; }
                const visibles = mostrarTodosPend ? filt : filt.slice(0, 5);
                pendWrap.innerHTML = `
                    <div class="ra-alert amber" style="margin-bottom:10px">
                        <i class="fas fa-clipboard-check"></i>
                        <div style="flex:1">
                            <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap">
                                <b>${filt.length} ausencia(s) marcadas por supervisores en Asistencias pendientes de formalizar en RRHH:</b>
                                ${filt.length > 5 ? `<button type="button" class="ra-btn ra-btn-sm" id="ra-pend-toggle" style="height:26px;font-size:.72rem">${mostrarTodosPend ? 'Ver menos' : `Ver todos (${filt.length})`}</button>` : ''}
                            </div>
                            <div class="ra-sub" style="margin-top:2px;color:#92400e">Aún no descuentan vacaciones, ni acumulan el tope de 20 días DM, ni registran sustento físico o custodia de celular hasta formalizarse.</div>
                            <div class="ra-alert-list">
                                ${visibles.map((p, idx) => `
                                    <div class="ra-alert-item">
                                        <div>
                                            <b>${esc(p.colaborador)}</b> ${p.dni ? `<span style="color:#64748b">(${esc(p.dni)})</span>` : ''} · ${esc(p.area || p.area_asistencia)}
                                            <span class="ra-badge ra-b-${esc(p.tipo_color)}" style="margin-left:5px"><i class="fas ${esc(p.tipo_icono)}"></i> ${esc(p.tipo_nombre)} (${esc(p.codigo_asistencia)})</span>
                                            <span class="ra-sub">
                                                Del <b>${fmtFecha(p.fecha_inicio)}</b> al <b>${fmtFecha(p.fecha_fin)}</b> (${p.dias_totales}d calendario · ${p.dias_marcados} día(s) marcados en ${esc(p.area_asistencia)})
                                                ${(p.equipos_activos || []).length ? ` · <b style="color:#b45309"><i class="fas fa-mobile-screen"></i> Celular activo sin custodia: ${esc(p.equipos_activos.join(', '))}</b>` : ''}
                                            </span>
                                        </div>
                                        ${this.puedeGestionar() ? `
                                            <div style="display:flex;gap:5px;flex-wrap:wrap">
                                                <button type="button" class="ra-btn ra-btn-sm ra-btn-prim ra-act-formalizar" data-idx="${idx}"><i class="fas fa-file-signature"></i> Formalizar</button>
                                                <button type="button" class="ra-btn ra-btn-sm ra-act-descartar" data-idx="${idx}" title="Cerrar este aviso sin borrar la marca de Asistencias"><i class="fas fa-check-double"></i> Ya gestionado</button>
                                            </div>` : ''}
                                    </div>
                                `).join('')}
                            </div>
                        </div>
                    </div>
                `;
                const btnTog = pendWrap.querySelector('#ra-pend-toggle');
                if (btnTog) btnTog.onclick = () => { mostrarTodosPend = !mostrarTodosPend; pintarPendientes(); };
                pendWrap.querySelectorAll('.ra-act-formalizar').forEach(b => {
                    b.onclick = () => {
                        const p = visibles[Number(b.dataset.idx)];
                        if (!p) return;
                        this.modalRegistrar(p.empleado_id, null, {
                            tipo: p.tipo,
                            fecha_inicio: p.fecha_inicio,
                            fecha_fin: p.fecha_fin,
                            dias_totales: p.dias_totales,
                            area_asistencia: p.area_asistencia,
                            codigo_asistencia: p.codigo_asistencia,
                        });
                    };
                });
                pendWrap.querySelectorAll('.ra-act-descartar').forEach(b => {
                    b.onclick = () => {
                        const p = visibles[Number(b.dataset.idx)];
                        if (p) this.descartarPendiente(p);
                    };
                });
            };

            const btnCorteIn = document.getElementById('ra-corte-inline');
            if (btnCorteIn) btnCorteIn.onclick = () => this.modalConfigurarCorte();

            const btnKpiPend = document.getElementById('ra-kpi-pend-asist');
            if (btnKpiPend) {
                btnKpiPend.onclick = () => {
                    if (pendWrap && pendWrap.innerHTML) {
                        pendWrap.scrollIntoView({ behavior: 'smooth', block: 'center' });
                    } else {
                        toast('No hay marcas de supervisores pendientes de formalizar', 'ok');
                    }
                };
            }

            root.querySelectorAll('.ra-kpi[data-kpi]').forEach(btn => {
                btn.onclick = () => {
                    const v = btn.dataset.kpi;
                    this.filtros.kpi = (this.filtros.kpi === v) ? '' : v;
                    root.querySelectorAll('.ra-kpi[data-kpi]').forEach(x => x.classList.toggle('active', x.dataset.kpi === this.filtros.kpi));
                    pintarTabla();
                };
            });
            root.querySelectorAll('.ra-alert .ra-act-cust').forEach(b => {
                b.onclick = () => this.accionCustodia(Number(b.dataset.id), b.dataset.acc);
            });

            document.getElementById('ra-f-tipo').onchange = e => { this.filtros.tipo = e.target.value; this.cargarBandeja(); };
            document.getElementById('ra-f-est').onchange = e => { this.filtros.estado = e.target.value; this.cargarBandeja(); };
            document.getElementById('ra-f-anio').onchange = e => { this.filtros.anio = e.target.value; this.cargarBandeja(); };
            const inpQ = document.getElementById('ra-f-q');
            inpQ.oninput = () => { this.filtros.q = inpQ.value; pintarPendientes(); pintarTabla(); };

            pintarPendientes();
            pintarTabla();
        },

        async modalRegistrar(preEmpleadoId, onGuardado, prefill) {
            await this.cargarEmpleados();
            if (!Object.keys(this.tipos).length) {
                try {
                    const cat = await api('/api/empleados/ausencias/catalogo');
                    this.tipos = cat.tipos || {};
                } catch (_) {}
            }
            const pf = prefill || null;
            let tipoSel = (pf && pf.tipo && this.tipos[pf.tipo]) ? pf.tipo : 'VACACIONES';
            const tiposEntries = Object.entries(this.tipos).sort((a, b) => {
                const ia = ORDEN_TIPOS.indexOf(a[0]);
                const ib = ORDEN_TIPOS.indexOf(b[0]);
                return (ia === -1 ? 99 : ia) - (ib === -1 ? 99 : ib);
            });
            const hoy = hoyIso();
            const fiInit = (pf && pf.fecha_inicio) || hoy;
            const ffInit = (pf && pf.fecha_fin) || sumarDiasIso(fiInit, (this.tipos[tipoSel] && this.tipos[tipoSel].dias_sugeridos) || 15);
            const diasInit = (pf && pf.dias_totales) || diffDias(fiInit, ffInit);

            const html = `
                ${pf && pf.area_asistencia ? `
                    <div class="ra-alert amber" style="padding:9px 12px;margin:0">
                        <i class="fas fa-clipboard-check"></i>
                        <div>
                            <b>Formalizando marca registrada en Asistencias (${esc(pf.area_asistencia)}):</b>
                            Código <b>${esc(pf.codigo_asistencia || '')}</b> del <b>${fmtFecha(fiInit)}</b> al <b>${fmtFecha(ffInit)}</b> (${diasInit} día(s)).
                            Completa los datos obligatorios, adjunta los sustentos físicos y guarda.
                        </div>
                    </div>` : ''}
                <div class="ra-sec-tit"><i class="fas fa-user"></i> 1. Colaborador y Tipo de Registro</div>
                <div class="ra-campo" id="ra-m-w-emp">
                    <label>Colaborador <span class="ra-req">*</span></label>
                    <select class="ra-sel" id="ra-m-emp" required>
                        <option value="">-- Buscar y seleccionar colaborador --</option>
                        ${this.empleados.map(em => `<option value="${em.id}" ${preEmpleadoId && Number(em.id) === Number(preEmpleadoId) ? 'selected' : ''}>${esc(em.nombre || em.text)} ${em.dni ? '(' + esc(em.dni) + ')' : ''}</option>`).join('')}
                    </select>
                </div>

                <div id="ra-m-ctx-wrap"></div>

                <div class="ra-tipo-grid" id="ra-m-tipos">
                    ${tiposEntries.map(([tk, tv]) => `
                        <button type="button" class="ra-tipo-card ${tk === tipoSel ? 'active' : ''}" data-t="${tk}">
                            <i class="fas ${esc(tv.icono)}"></i>
                            <div><b>${esc(tv.nombre)}</b><span>Cód: ${esc(tv.codigo_asistencia)} · ${tv.dias_sugeridos}d sug.</span></div>
                        </button>
                    `).join('')}
                </div>

                <div id="ra-m-legal" class="ra-alert cyan" style="padding:9px 12px;margin:0"></div>

                <div class="ra-sec-tit"><i class="fas fa-calendar-days"></i> 2. Fechas, Datos del Tipo Seleccionado y Sustentos</div>
                <div class="ra-grid-3">
                    <div class="ra-campo" id="ra-m-w-fi"><label>Fecha Inicio <span class="ra-req">*</span></label><input type="date" class="ra-inp" id="ra-m-fi" value="${esc(fiInit)}" required></div>
                    <div class="ra-campo" id="ra-m-w-ff"><label>Fecha Fin <span class="ra-req">*</span></label><input type="date" class="ra-inp" id="ra-m-ff" value="${esc(ffInit)}" required></div>
                    <div class="ra-campo" id="ra-m-w-dias">
                        <label>Duración (días) <span class="ra-req">*</span></label>
                        <div style="display:flex;gap:6px;align-items:center">
                            <input type="number" min="1" max="366" step="1" class="ra-inp" id="ra-m-dias" value="${diasInit}" placeholder="Días..." required style="font-weight:700;color:#0891b2">
                            <button type="button" class="ra-btn ra-btn-sm" id="ra-m-sug" title="Aplicar fecha fin y duración sugerida por ley" style="height:37px">Ley</button>
                        </div>
                        <span class="ra-dias-hint" id="ra-m-dias-hint"></span>
                    </div>
                    <div class="ra-campo" id="ra-m-w-per" style="display:none">
                        <label>Periodo a descontar</label>
                        <select class="ra-sel" id="ra-m-per" data-no-search="1">
                            <option value="">Automático (más antiguo · FIFO)</option>
                        </select>
                    </div>
                    <div class="ra-campo" id="ra-m-w-ndoc"><label id="ra-m-l-ndoc">N° Documento</label><input class="ra-inp" id="ra-m-ndoc"></div>
                    <div class="ra-campo" id="ra-m-w-ent"><label id="ra-m-l-ent">Entidad / Jefatura</label><input class="ra-inp" id="ra-m-ent"></div>
                    <div class="ra-campo" id="ra-m-w-mot"><label id="ra-m-l-mot">Motivo</label><input class="ra-inp" id="ra-m-mot"></div>
                    <div class="ra-campo ra-span-3">
                        <label id="ra-m-l-files">Sustentos físicos (multiselección: PDF, PNG, JPG, Word, Excel)</label>
                        <div id="ra-m-files-box"></div>
                    </div>
                    <div class="ra-campo ra-span-3"><label>Observaciones RRHH</label><textarea class="ra-ta" id="ra-m-obs" placeholder="Notas adicionales..."></textarea></div>
                </div>

                <div style="display:flex;flex-direction:column;gap:6px">
                    <label id="ra-m-plan-wrap" style="font-size:.8rem;font-weight:600;color:#059669"><input type="checkbox" id="ra-m-plan" checked> Registrar automáticamente en <b>Asistencias, Planilla Diaria y Control de Asistencia</b> (Lunes a Sábado)</label>
                    <label id="ra-m-dom-wrap" style="font-size:.77rem;font-weight:500;color:#64748b;margin-left:18px"><input type="checkbox" id="ra-m-dom"> Incluir también domingos en planilla</label>
                    <div id="ra-m-cust-wrap" style="display:none;background:#f5f3ff;border:1px solid #ddd6fe;border-radius:9px;padding:9px 11px">
                        <label style="font-size:.8rem;font-weight:700;color:#6d28d9"><input type="checkbox" id="ra-m-cust" checked> <i class="fas fa-mobile-screen-button"></i> Pasar celular/Power Bank activo a <b>Custodia por Vacaciones</b> y desvincular app en Monitoreo</label>
                        <div id="ra-m-cust-eqs" class="ra-sub" style="margin-left:20px;color:#5b21b6"></div>
                    </div>
                </div>
            `;

            const { bg, cerrar } = abrirModal(
                'Registrar Vacaciones, Descanso Médico o Licencia', 'fa-calendar-plus', html,
                `<button type="button" class="ra-btn ra-m-close">Cancelar</button><button type="button" class="ra-btn ra-btn-prim" id="ra-m-save"><i class="fas fa-check"></i> Guardar Registro</button>`
            );

            const selEmp = bg.querySelector('#ra-m-emp');
            const inpFi = bg.querySelector('#ra-m-fi');
            const inpFf = bg.querySelector('#ra-m-ff');
            const inpDias = bg.querySelector('#ra-m-dias');
            const selPer = bg.querySelector('#ra-m-per');
            const wrapPer = bg.querySelector('#ra-m-w-per');
            const inpNdoc = bg.querySelector('#ra-m-ndoc');
            const inpEnt = bg.querySelector('#ra-m-ent');
            const inpMot = bg.querySelector('#ra-m-mot');
            const hintDias = bg.querySelector('#ra-m-dias-hint');
            const ctxWrap = bg.querySelector('#ra-m-ctx-wrap');
            const custWrap = bg.querySelector('#ra-m-cust-wrap');
            const custEqs = bg.querySelector('#ra-m-cust-eqs');
            const picker = montarSelectorMultifile(bg.querySelector('#ra-m-files-box'));
            let empCtxData = null;

            const sincronizarDiasDesdeFechas = () => {
                const n = diffDias(inpFi.value, inpFf.value);
                if (n > 0) {
                    inpDias.value = String(n);
                    hintDias.textContent = `Autocompletado por rango (${n} día${n === 1 ? '' : 's'}) · editable manualmente`;
                    limpiarErrorCampo(bg.querySelector('#ra-m-w-fi'), inpFi);
                    limpiarErrorCampo(bg.querySelector('#ra-m-w-ff'), inpFf);
                    limpiarErrorCampo(bg.querySelector('#ra-m-w-dias'), inpDias);
                } else {
                    inpDias.value = '';
                    hintDias.textContent = 'La fecha fin debe ser igual o posterior a la de inicio';
                }
            };

            const actualizarCustodiaUI = () => {
                const info = this.tipos[tipoSel] || {};
                const eqsAct = (empCtxData && empCtxData.equipos_activos || []).filter(x => x.estado_asignacion === 'ACTIVA');
                if (info.custodia_equipo && eqsAct.length) {
                    custWrap.style.display = 'block';
                    custEqs.textContent = 'Equipos que pasarán a custodia: ' + eqsAct.map(x => `${x.codigo_interno} (${x.marca_modelo})`).join(', ');
                } else {
                    custWrap.style.display = 'none';
                }
            };

            const actualizarTipoUI = (ajustarFin) => {
                const info = this.tipos[tipoSel] || {};
                bg.querySelector('#ra-m-legal').innerHTML = `
                    <i class="fas ${esc(info.icono || 'fa-circle-info')}"></i>
                    <div><b>${esc(info.nombre || tipoSel)}:</b> ${esc(info.base_legal || '')}<br>
                    <span style="font-size:.73rem"><b>Sustento sugerido:</b> ${esc(info.sustento || 'Opcional')}</span></div>
                `;
                aplicarCamposDinamicos(bg, 'ra-m', tipoSel);
                if (ajustarFin && inpFi.value) {
                    inpFf.value = sumarDiasIso(inpFi.value, info.dias_sugeridos || 1);
                }
                const esLact = tipoSel === 'LACTANCIA';
                if (wrapPer) wrapPer.style.display = tipoSel === 'VACACIONES' ? '' : 'none';
                bg.querySelector('#ra-m-plan-wrap').style.display = esLact ? 'none' : 'block';
                bg.querySelector('#ra-m-dom-wrap').style.display = esLact ? 'none' : 'block';
                sincronizarDiasDesdeFechas();
                actualizarCustodiaUI();
            };

            const cargarContextoEmp = async () => {
                const eid = selEmp.value;
                limpiarErrorCampo(bg.querySelector('#ra-m-w-emp'), selEmp);
                if (!eid) {
                    empCtxData = null;
                    ctxWrap.innerHTML = '';
                    if (selPer) selPer.innerHTML = opcionesPeriodosVac([], '');
                    actualizarCustodiaUI();
                    return;
                }
                try {
                    const d = await api(`/api/empleados/ausencias/por_empleado/${eid}`);
                    empCtxData = d;
                    const v = d.vacaciones || {};
                    const dm = d.dm_anio || {};
                    const eqAct = (d.equipos_activos || []).filter(x => x.estado_asignacion === 'ACTIVA');
                    if (selPer) selPer.innerHTML = opcionesPeriodosVac(v.periodos || [], (pf && pf.periodo_vacacional) || selPer.value);
                    ctxWrap.innerHTML = `
                        <div class="ra-emp-ctx">
                            <div class="ra-ctx-tile"><span>Saldo Vacaciones (${v.regimen_dias_anio || 30}d/año)</span><b style="color:${v.disponibles > 0 ? '#059669' : '#d97706'}">${v.disponibles ?? 0} días disp.</b><small style="color:#64748b;font-size:.68rem">Gozados: ${v.gozados || 0}d · Ingreso: ${fmtFecha(v.fecha_ingreso)}</small></div>
                            <div class="ra-ctx-tile"><span>DM Acumulado (${dm.anio})</span><b style="color:${dm.supera_tope_20 ? '#dc2626' : '#0f172a'}">${dm.dias_acumulados || 0} / 20 días</b><small style="color:${dm.supera_tope_20 ? '#dc2626' : '#64748b'};font-size:.68rem">${dm.supera_tope_20 ? `¡${dm.dias_subsidio_essalud}d ya en Subsidio EsSalud!` : 'Aún dentro del tope empleador'}</small></div>
                            <div class="ra-ctx-tile"><span>Equipos Móviles Activos</span><b>${eqAct.length ? eqAct.length + ' asignado(s)' : 'Ninguno'}</b><small style="color:#64748b;font-size:.68rem">${eqAct.map(x => x.marca_modelo).join(', ') || 'Sin equipo a custodiar'}</small></div>
                        </div>
                    `;
                    actualizarCustodiaUI();
                } catch (_) {
                    empCtxData = null;
                    ctxWrap.innerHTML = '';
                }
            };

            // Limpiar marcas de error en vivo al escribir
            [
                ['#ra-m-w-dias', inpDias],
                ['#ra-m-w-ndoc', inpNdoc],
                ['#ra-m-w-ent', inpEnt],
                ['#ra-m-w-mot', inpMot],
            ].forEach(([wSel, el]) => {
                el.addEventListener('input', () => limpiarErrorCampo(bg.querySelector(wSel), el));
            });

            bg.querySelectorAll('#ra-m-tipos .ra-tipo-card').forEach(btn => {
                btn.onclick = () => {
                    tipoSel = btn.dataset.t;
                    bg.querySelectorAll('#ra-m-tipos .ra-tipo-card').forEach(x => x.classList.toggle('active', x === btn));
                    actualizarTipoUI(true);
                };
            });
            bg.querySelector('#ra-m-sug').onclick = () => {
                const info = this.tipos[tipoSel] || {};
                const sug = info.dias_sugeridos || 1;
                if (inpFi.value) inpFf.value = sumarDiasIso(inpFi.value, sug);
                sincronizarDiasDesdeFechas();
            };
            inpFi.onchange = sincronizarDiasDesdeFechas;
            inpFf.onchange = sincronizarDiasDesdeFechas;
            selEmp.onchange = cargarContextoEmp;

            actualizarTipoUI(false);
            if (preEmpleadoId) cargarContextoEmp();

            bg.querySelector('#ra-m-save').onclick = async () => {
                const errores = [];
                let primerEl = null;
                const agregarErr = (wSel, el, msg) => {
                    marcarErrorCampo(bg.querySelector(wSel), el, msg);
                    errores.push(msg);
                    if (!primerEl) primerEl = el;
                };

                const eid = selEmp.value;
                if (!eid) agregarErr('#ra-m-w-emp', selEmp, 'Seleccione un colaborador');
                if (!inpFi.value) agregarErr('#ra-m-w-fi', inpFi, 'Indique la fecha de inicio');
                if (!inpFf.value) agregarErr('#ra-m-w-ff', inpFf, 'Indique la fecha de fin');
                if (inpFi.value && inpFf.value && diffDias(inpFi.value, inpFf.value) <= 0) {
                    agregarErr('#ra-m-w-ff', inpFf, 'La fecha fin debe ser igual o mayor a inicio');
                }
                const diasNum = parseInt(inpDias.value, 10);
                if (!diasNum || diasNum < 1 || diasNum > 366) {
                    agregarErr('#ra-m-w-dias', inpDias, 'Ingrese una duración válida (1 a 366 días)');
                }

                // Validar campos obligatorios dinámicos según el tipo elegido
                const esq = esquemaTipo(tipoSel);
                [
                    { k: 'ndoc', w: '#ra-m-w-ndoc', el: inpNdoc },
                    { k: 'ent',  w: '#ra-m-w-ent',  el: inpEnt },
                    { k: 'mot',  w: '#ra-m-w-mot',  el: inpMot },
                ].forEach(c => {
                    const cfg = esq[c.k];
                    if (cfg && cfg.show && cfg.req && !c.el.value.trim()) {
                        agregarErr(c.w, c.el, `Complete: ${cfg.lbl}`);
                    }
                });

                if (errores.length) {
                    toast(`Faltan campos obligatorios: ${errores[0]}`, 'mal');
                    if (primerEl) {
                        const targetFocus = (primerEl.nextElementSibling && primerEl.nextElementSibling.classList && primerEl.nextElementSibling.classList.contains('td-cs-wrap'))
                            ? primerEl.nextElementSibling.querySelector('.td-cs-btn')
                            : primerEl;
                        if (targetFocus && targetFocus.scrollIntoView) targetFocus.scrollIntoView({ behavior: 'smooth', block: 'center' });
                        if (targetFocus && targetFocus.focus) targetFocus.focus();
                    }
                    return;
                }

                const btnS = bg.querySelector('#ra-m-save');
                btnS.disabled = true;
                try {
                    const fd = new FormData();
                    fd.append('empleado_id', eid);
                    fd.append('tipo', tipoSel);
                    fd.append('fecha_inicio', inpFi.value);
                    fd.append('fecha_fin', inpFf.value);
                    fd.append('dias_totales', String(diasNum));
                    if (tipoSel === 'VACACIONES' && selPer) fd.append('periodo_vacacional', selPer.value);
                    fd.append('nro_documento_medico', inpNdoc.value);
                    fd.append('entidad_emisora', inpEnt.value);
                    fd.append('motivo', inpMot.value);
                    fd.append('observaciones', bg.querySelector('#ra-m-obs').value);
                    fd.append('aplicar_planilla', bg.querySelector('#ra-m-plan').checked ? '1' : '0');
                    fd.append('incluir_domingos', bg.querySelector('#ra-m-dom').checked ? '1' : '0');
                    fd.append('custodiar_equipo', (custWrap.style.display !== 'none' && bg.querySelector('#ra-m-cust').checked) ? '1' : '0');
                    picker.getFiles().forEach(f => fd.append('archivos', f));

                    const r = await api('/api/empleados/ausencias', { method: 'POST', body: fd });
                    let msg = `Registro ${r.codigo} guardado (${r.dias_totales || diasNum}d)`;
                    if (r.dias_planilla_escritos > 0) msg += ` · ${r.dias_planilla_escritos}d en Asistencias/Planilla${r.area_planilla ? ' (' + r.area_planilla + ')' : ''}`;
                    if (r.docs_subidos > 0) msg += ` · ${r.docs_subidos} archivo(s) adjunto(s)`;
                    if (r.equipos_custodiados > 0) msg += ` · ${r.equipos_custodiados} equipo(s) en Custodia`;
                    if (r.es_subsidio_essalud) msg += ' · ¡Superó 20 días DM (Subsidio EsSalud)!';
                    toast(msg, 'ok');
                    cerrar();
                    if (typeof onGuardado === 'function') await onGuardado(r);
                    if (this.vistaActual === 'ausencias') await this.cargarBandeja();
                    else if (this.vistaActual === 'vacaciones') await this.cargarVacaciones();
                    else this.cargarBadgeSilencioso();
                } catch (e) {
                    toast(e.message, 'mal');
                    btnS.disabled = false;
                }
            };
        },

        modalEditar(a) {
            if (!a) return;
            const html = `
                <div class="ra-grid-3">
                    <div class="ra-campo" id="ra-e-w-fi"><label>Fecha Inicio <span class="ra-req">*</span></label><input type="date" class="ra-inp" id="ra-e-fi" value="${esc(a.fecha_inicio)}" required></div>
                    <div class="ra-campo" id="ra-e-w-ff"><label>Fecha Fin <span class="ra-req">*</span></label><input type="date" class="ra-inp" id="ra-e-ff" value="${esc(a.fecha_fin)}" required></div>
                    <div class="ra-campo" id="ra-e-w-dias">
                        <label>Duración (días) <span class="ra-req">*</span></label>
                        <input type="number" min="1" max="366" step="1" class="ra-inp" id="ra-e-dias" value="${esc(a.dias_totales)}" required style="font-weight:700;color:#0891b2">
                        <span class="ra-dias-hint" id="ra-e-dias-hint">Autocompleta al cambiar fechas · editable</span>
                    </div>
                    ${a.tipo === 'VACACIONES' ? `
                        <div class="ra-campo" id="ra-e-w-per">
                            <label>Periodo a descontar</label>
                            <select class="ra-sel" id="ra-e-per" data-no-search="1">
                                <option value="">Automático (más antiguo · FIFO)</option>
                            </select>
                        </div>` : ''}
                    <div class="ra-campo" id="ra-e-w-ndoc"><label id="ra-e-l-ndoc">N° Documento</label><input class="ra-inp" id="ra-e-ndoc" value="${esc(a.nro_documento_medico)}"></div>
                    <div class="ra-campo" id="ra-e-w-ent"><label id="ra-e-l-ent">Entidad Emisora</label><input class="ra-inp" id="ra-e-ent" value="${esc(a.entidad_emisora)}"></div>
                    <div class="ra-campo" id="ra-e-w-mot"><label id="ra-e-l-mot">Motivo</label><input class="ra-inp" id="ra-e-mot" value="${esc(a.motivo)}"></div>
                    <div class="ra-campo ra-span-3"><label>Observaciones</label><textarea class="ra-ta" id="ra-e-obs">${esc(a.observaciones)}</textarea></div>
                    ${a.tipo !== 'LACTANCIA' ? '<label class="ra-span-3" style="font-size:.8rem;font-weight:600;color:#059669"><input type="checkbox" id="ra-e-plan" checked> Actualizar también las marcas en Asistencias, Planilla Diaria y Control de Asistencia</label>' : ''}
                </div>
            `;
            const { bg, cerrar } = abrirModal(
                `Editar ${esc(a.codigo)} (${esc(a.tipo_nombre)}) — ${esc(a.colaborador)}`, 'fa-pen', html,
                `<button type="button" class="ra-btn ra-m-close">Cancelar</button><button type="button" class="ra-btn ra-btn-prim" id="ra-e-ok"><i class="fas fa-save"></i> Guardar</button>`
            );
            aplicarCamposDinamicos(bg, 'ra-e', a.tipo);

            const inpFi = bg.querySelector('#ra-e-fi');
            const inpFf = bg.querySelector('#ra-e-ff');
            const inpDias = bg.querySelector('#ra-e-dias');
            const inpNdoc = bg.querySelector('#ra-e-ndoc');
            const inpEnt = bg.querySelector('#ra-e-ent');
            const inpMot = bg.querySelector('#ra-e-mot');
            const selPerE = bg.querySelector('#ra-e-per');
            if (selPerE && a.tipo === 'VACACIONES') {
                api(`/api/empleados/ausencias/por_empleado/${a.empleado_id}`).then(d => {
                    const pers = (d && d.vacaciones && d.vacaciones.periodos) || [];
                    selPerE.innerHTML = opcionesPeriodosVac(pers, a.periodo_vacacional || '');
                }).catch(() => {});
            }

            const syncEditDias = () => {
                const n = diffDias(inpFi.value, inpFf.value);
                if (n > 0) {
                    inpDias.value = String(n);
                    limpiarErrorCampo(bg.querySelector('#ra-e-w-fi'), inpFi);
                    limpiarErrorCampo(bg.querySelector('#ra-e-w-ff'), inpFf);
                    limpiarErrorCampo(bg.querySelector('#ra-e-w-dias'), inpDias);
                }
            };
            inpFi.onchange = syncEditDias;
            inpFf.onchange = syncEditDias;
            [
                ['#ra-e-w-dias', inpDias],
                ['#ra-e-w-ndoc', inpNdoc],
                ['#ra-e-w-ent', inpEnt],
                ['#ra-e-w-mot', inpMot],
            ].forEach(([wSel, el]) => {
                el.addEventListener('input', () => limpiarErrorCampo(bg.querySelector(wSel), el));
            });

            bg.querySelector('#ra-e-ok').onclick = async () => {
                const errores = [];
                let primerEl = null;
                const agregarErr = (wSel, el, msg) => {
                    marcarErrorCampo(bg.querySelector(wSel), el, msg);
                    errores.push(msg);
                    if (!primerEl) primerEl = el;
                };
                if (!inpFi.value) agregarErr('#ra-e-w-fi', inpFi, 'Indique fecha de inicio');
                if (!inpFf.value) agregarErr('#ra-e-w-ff', inpFf, 'Indique fecha de fin');
                if (inpFi.value && inpFf.value && diffDias(inpFi.value, inpFf.value) <= 0) {
                    agregarErr('#ra-e-w-ff', inpFf, 'Fecha fin inválida');
                }
                const diasNum = parseInt(inpDias.value, 10);
                if (!diasNum || diasNum < 1 || diasNum > 366) {
                    agregarErr('#ra-e-w-dias', inpDias, 'Duración inválida (1 a 366 días)');
                }
                const esq = esquemaTipo(a.tipo);
                [
                    { k: 'ndoc', w: '#ra-e-w-ndoc', el: inpNdoc },
                    { k: 'ent',  w: '#ra-e-w-ent',  el: inpEnt },
                    { k: 'mot',  w: '#ra-e-w-mot',  el: inpMot },
                ].forEach(c => {
                    const cfg = esq[c.k];
                    if (cfg && cfg.show && cfg.req && !c.el.value.trim()) {
                        agregarErr(c.w, c.el, `Complete: ${cfg.lbl}`);
                    }
                });
                if (errores.length) {
                    toast(`Faltan campos obligatorios: ${errores[0]}`, 'mal');
                    if (primerEl && primerEl.focus) primerEl.focus();
                    return;
                }
                try {
                    const chkPlan = bg.querySelector('#ra-e-plan');
                    const r = await api(`/api/empleados/ausencias/${a.id}`, {
                        method: 'PUT', headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({
                            fecha_inicio: inpFi.value,
                            fecha_fin: inpFf.value,
                            dias_totales: diasNum,
                            periodo_vacacional: selPerE ? selPerE.value : undefined,
                            nro_documento_medico: inpNdoc.value,
                            entidad_emisora: inpEnt.value,
                            motivo: inpMot.value,
                            observaciones: bg.querySelector('#ra-e-obs').value,
                            resincronizar_planilla: chkPlan ? chkPlan.checked : false,
                        }),
                    });
                    toast(`Registro actualizado${r.dias_planilla_escritos ? ` · ${r.dias_planilla_escritos}d sincronizados en Planilla` : ''}`, 'ok');
                    cerrar();
                    this.cargarBandeja();
                } catch (e) { toast(e.message, 'mal'); }
            };
        },

        async resincronizarPlanilla(ausId) {
            try {
                const r = await api(`/api/empleados/ausencias/${ausId}`, {
                    method: 'PUT', headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ resincronizar_planilla: true }),
                });
                toast(`Sincronizado en Asistencias y Planilla: ${r.dias_planilla_escritos || 0} día(s)${r.area_planilla ? ' (' + r.area_planilla + ')' : ''}`, 'ok');
                this.cargarBandeja();
            } catch (e) { toast(e.message, 'mal'); }
        },

        modalSubirDoc(ausId) {
            const html = `
                <div class="ra-grid-2">
                    <div class="ra-campo">
                        <label>Tipo de Documento Físico</label>
                        <select class="ra-sel" id="ra-d-tipo">
                            <option value="CITT_ESSALUD">CITT (EsSalud)</option>
                            <option value="CMP_CERTIFICADO_MEDICO">Certificado Médico Particular (CMP)</option>
                            <option value="PAPELETA_VACACIONES">Papeleta de Vacaciones Firmada</option>
                            <option value="ACTA_DEFUNCION">Acta / Certificado de Defunción</option>
                            <option value="CERTIFICADO_NACIDO_VIVO">Certificado Nacido Vivo / Partida</option>
                            <option value="MEMORANDUM_SUSPENSION">Memorándum / Sanción</option>
                            <option value="OTRO_SUSTENTO">Otro Sustento Físico</option>
                        </select>
                    </div>
                    <div class="ra-campo"><label>Descripción breve</label><input class="ra-inp" id="ra-d-desc" placeholder="Ej: CITT + receta + foto boleta"></div>
                    <div class="ra-campo ra-span-2">
                        <label>Archivos a adjuntar (multiselección: PDF, PNG, JPG, Word, Excel) *</label>
                        <div id="ra-d-files-box"></div>
                    </div>
                </div>
            `;
            const { bg, cerrar } = abrirModal(
                'Adjuntar Sustentos Físicos (Multiselección)', 'fa-paperclip', html,
                `<button type="button" class="ra-btn ra-m-close">Cancelar</button><button type="button" class="ra-btn ra-btn-prim" id="ra-d-up"><i class="fas fa-upload"></i> Subir Archivos</button>`
            );
            const picker = montarSelectorMultifile(bg.querySelector('#ra-d-files-box'));
            bg.querySelector('#ra-d-up').onclick = async () => {
                const files = picker.getFiles();
                if (!files.length) return toast('Seleccione uno o más archivos', 'mal');
                const btnUp = bg.querySelector('#ra-d-up');
                btnUp.disabled = true;
                const fd = new FormData();
                files.forEach(f => fd.append('archivos', f));
                fd.append('tipo_documento', bg.querySelector('#ra-d-tipo').value);
                fd.append('descripcion', bg.querySelector('#ra-d-desc').value);
                try {
                    const r = await api(`/api/empleados/ausencias/${ausId}/documentos`, { method: 'POST', body: fd });
                    toast(`${r.total_subidos || files.length} archivo(s) adjuntado(s) correctamente`, 'ok');
                    cerrar();
                    this.cargarBandeja();
                } catch (e) {
                    toast(e.message, 'mal');
                    btnUp.disabled = false;
                }
            };
        },

        async eliminarDoc(docId) {
            if (!confirm('¿Eliminar este documento adjunto?')) return;
            try {
                await api(`/api/empleados/ausencias/documentos/${docId}`, { method: 'DELETE' });
                toast('Documento eliminado', 'ok');
                this.cargarBandeja();
            } catch (e) { toast(e.message, 'mal'); }
        },

        async anularRegistro(ausId) {
            if (!confirm('¿Anular este registro de ausencia/licencia?\n\nLas marcas automáticas generadas en la planilla diaria serán eliminadas.')) return;
            try {
                const r = await api(`/api/empleados/ausencias/${ausId}/anular`, { method: 'POST' });
                toast(`Registro anulado (${r.dias_planilla_limpiados || 0} marcas revertidas en planilla)`, 'ok');
                this.cargarBandeja();
            } catch (e) { toast(e.message, 'mal'); }
        },

        async accionCustodia(ausId, accion) {
            const msg = accion === 'custodiar'
                ? '¿Pasar el celular y/o Power Bank activo de este colaborador a CUSTODIA POR VACACIONES y desvincular su app en Monitoreo?'
                : '¿Confirmar la REENTREGA del equipo al colaborador tras sus vacaciones?';
            if (!confirm(msg)) return;
            try {
                const r = await api(`/api/empleados/ausencias/${ausId}/custodia_equipo`, {
                    method: 'POST', headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ accion }),
                });
                toast(accion === 'custodiar'
                    ? `${r.equipos_afectados} equipo(s) pasados a Custodia por Vacaciones. Ya puedes imprimir la Ficha PDF.`
                    : `${r.equipos_afectados} equipo(s) reentregados al colaborador.`, 'ok');
                this.cargarBandeja();
            } catch (e) { toast(e.message, 'mal'); }
        },

        async descartarPendiente(p) {
            if (!confirm(`¿Marcar como "Ya gestionado" el aviso de ${p.colaborador} (${p.tipo_nombre} · ${fmtFecha(p.fecha_inicio)} al ${fmtFecha(p.fecha_fin)})?\n\nEsto solo oculta la alerta en RRHH; las marcas en Asistencias y Planilla NO se borran.`)) return;
            try {
                await api('/api/empleados/ausencias/pendientes/descartar', {
                    method: 'POST', headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({
                        empleado_id: p.empleado_id,
                        tipo: p.tipo,
                        fecha_inicio: p.fecha_inicio,
                        fecha_fin: p.fecha_fin,
                        motivo: 'Ya gestionado manualmente fuera del sistema',
                    }),
                });
                toast('Aviso cerrado como ya gestionado', 'ok');
                if (this.vistaActual === 'ausencias') await this.cargarBandeja();
                else this.cargarBadgeSilencioso();
            } catch (e) { toast(e.message, 'mal'); }
        },

        async modalConfigurarCorte() {
            let fechaAct = this.fechaCorteAlertas || hoyIso();
            try {
                const cfg = await api('/api/empleados/ausencias/config');
                if (cfg && cfg.fecha_corte_alertas) fechaAct = cfg.fecha_corte_alertas;
            } catch (_) {}

            const html = `
                <div class="ra-alert cyan" style="margin:0">
                    <i class="fas fa-circle-info"></i>
                    <div>
                        <b>¿Para qué sirve la Fecha de Corte de Alertas?</b><br>
                        Las marcas <b>V, DM, LP, LD, LG, LSG, SU, DC</b> que los supervisores ya pusieron en <b>Asistencias</b> <u>antes</u> de esta fecha se consideran histórico ya gestionado manualmente y <b>no generan alertas</b>.<br>
                        <span style="font-size:.74rem">Nota: El histórico de <b>Control de Vacaciones</b> sigue leyendo todos los días <b>V</b> desde el ingreso de cada colaborador sin perder ningún dato.</span>
                    </div>
                </div>
                <div class="ra-campo">
                    <label>Alertar marcas de supervisores desde la fecha <span class="ra-req">*</span></label>
                    <input type="date" class="ra-inp" id="ra-cfg-corte" value="${esc(fechaAct)}" required>
                </div>
            `;
            const { bg, cerrar } = abrirModal(
                'Configurar Fecha de Corte de Alertas', 'fa-sliders', html,
                `<button type="button" class="ra-btn ra-m-close">Cancelar</button><button type="button" class="ra-btn ra-btn-prim" id="ra-cfg-save"><i class="fas fa-save"></i> Guardar Fecha</button>`
            );
            bg.querySelector('#ra-cfg-save').onclick = async () => {
                const val = bg.querySelector('#ra-cfg-corte').value;
                if (!val) return toast('Seleccione una fecha válida', 'mal');
                try {
                    const r = await api('/api/empleados/ausencias/config', {
                        method: 'POST', headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ fecha_corte_alertas: val }),
                    });
                    this.fechaCorteAlertas = r.fecha_corte_alertas || val;
                    toast(`Fecha de corte actualizada al ${fmtFecha(this.fechaCorteAlertas)}`, 'ok');
                    cerrar();
                    if (this.vistaActual === 'ausencias') await this.cargarBandeja();
                    else this.cargarBadgeSilencioso();
                } catch (e) { toast(e.message, 'mal'); }
            };
        },

        // =====================================================================
        // SECCIÓN DEDICADA: CONTROL DE VACACIONES (KARDEX D.L. 713 + HISTÓRICO)
        // =====================================================================
        async cargarVacaciones() {
            const root = document.getElementById('ra-vac-app');
            if (!root) return;
            root.innerHTML = '<div class="ra-table-wrap"><div class="ra-vacio"><i class="fas fa-circle-notch fa-spin" style="color:#0891b2"></i><b>Calculando kardex de vacaciones desde Asistencias y RRHH...</b></div></div>';
            try {
                const inc = this.vacFiltros.incluirCesados ? '1' : '0';
                const d = await api(`/api/empleados/ausencias/vacaciones?incluir_cesados=${inc}`);
                this.vacData = {
                    empleados: d.empleados || [],
                    areas: d.areas || [],
                    kpis: d.kpis || {},
                };
                this.actualizarBadgeVac(this.vacData.kpis);
                this.pintarVacaciones(root);
            } catch (e) {
                root.innerHTML = `<div class="ra-alert"><i class="fas fa-circle-exclamation"></i><div><b>Error al cargar Control de Vacaciones:</b> ${esc(e.message)}</div></div>`;
            }
        },

        pintarVacaciones(root) {
            const kv = this.vacData.kpis || {};
            const vf = this.vacFiltros;

            root.innerHTML = `
                <div class="ra-kpis">
                    <button type="button" class="ra-kpi ${vf.kpi === 'en_vac' ? 'active' : ''}" data-vkpi="en_vac">
                        <div class="ra-kpi-ico purple"><i class="fas fa-umbrella-beach"></i></div>
                        <div><div class="ra-kpi-lbl">De Vacaciones Hoy</div><div class="ra-kpi-val">${kv.en_vacaciones_hoy || 0}</div></div>
                    </button>
                    <button type="button" class="ra-kpi ${vf.kpi === 'riesgo' ? 'active' : ''}" data-vkpi="riesgo" style="${kv.en_riesgo ? 'border-color:#fca5a5;background:#fef2f2' : ''}">
                        <div class="ra-kpi-ico red"><i class="fas fa-triangle-exclamation"></i></div>
                        <div><div class="ra-kpi-lbl">Vencidas / Por Vencer</div><div class="ra-kpi-val" style="${kv.en_riesgo ? 'color:#dc2626' : ''}">${kv.en_riesgo || 0}</div></div>
                    </button>
                    <button type="button" class="ra-kpi ${vf.kpi === 'sin_tomar' ? 'active' : ''}" data-vkpi="sin_tomar">
                        <div class="ra-kpi-ico amber"><i class="fas fa-calendar-xmark"></i></div>
                        <div><div class="ra-kpi-lbl">Aún No Toman (≥1 año)</div><div class="ra-kpi-val">${kv.sin_tomar || 0}</div></div>
                    </button>
                    <button type="button" class="ra-kpi ${vf.kpi === 'pendiente' ? 'active' : ''}" data-vkpi="pendiente">
                        <div class="ra-kpi-ico blue"><i class="fas fa-calendar-day"></i></div>
                        <div><div class="ra-kpi-lbl">Con Saldo Pendiente</div><div class="ra-kpi-val">${kv.con_saldo_pendiente || 0}</div></div>
                    </button>
                    <button type="button" class="ra-kpi ${vf.kpi === '' ? '' : ''}" data-vkpi="">
                        <div class="ra-kpi-ico cyan"><i class="fas fa-layer-group"></i></div>
                        <div><div class="ra-kpi-lbl">Días Cumplidos Pend.</div><div class="ra-kpi-val">${kv.dias_pendientes_totales || 0}</div></div>
                    </button>
                </div>

                <div class="ra-corte-strip">
                    <div>
                        <i class="fas fa-calculator" style="color:#0891b2;margin-right:5px"></i>
                        <b>Cálculo automático sin importar Excel:</b> cruza la fecha de ingreso (D.L. 713 · 30d/15d) con todas las marcas históricas <b>V</b> de Asistencias + registros de RRHH (sin duplicar fechas), aplicando los días gozados al periodo más antiguo primero.
                    </div>
                </div>

                <div class="ra-barra">
                    <div class="ra-campo">
                        <label>Área</label>
                        <select class="ra-sel" id="ra-vf-area">
                            <option value="">Todas las áreas</option>
                            ${(this.vacData.areas || []).map(ar => `<option value="${esc(ar)}" ${vf.area === ar ? 'selected' : ''}>${esc(ar)}</option>`).join('')}
                        </select>
                    </div>
                    <div class="ra-campo">
                        <label>Estado Vacacional</label>
                        <select class="ra-sel" id="ra-vf-est">
                            <option value="">Todos los estados</option>
                            ${Object.entries(ESTADO_VAC_META).map(([ek, ev]) => `<option value="${ek}" ${vf.estado === ek ? 'selected' : ''}>${ev.txt}</option>`).join('')}
                        </select>
                    </div>
                    <div class="ra-campo grow">
                        <label>Buscar colaborador en vivo (nombre, DNI, cargo, área)</label>
                        <input type="search" class="ra-inp" id="ra-vf-q" value="${esc(vf.q)}" placeholder="Escribe cualquier letra, nombre o DNI...">
                    </div>
                    <label style="display:flex;align-items:center;gap:6px;font-size:.78rem;font-weight:600;color:#475569;height:37px;cursor:pointer">
                        <input type="checkbox" id="ra-vf-ces" ${vf.incluirCesados ? 'checked' : ''}> Incluir cesados
                    </label>
                </div>

                <div class="ra-table-wrap" id="ra-vac-tbl-wrap"></div>
            `;

            const wrap = document.getElementById('ra-vac-tbl-wrap');
            const pintarTablaVac = () => {
                const q = this.vacFiltros.q || '';
                const areaF = this.vacFiltros.area || '';
                const estF = this.vacFiltros.estado || '';
                const kpiF = this.vacFiltros.kpi || '';

                const filas = (this.vacData.empleados || []).filter(e => {
                    if (areaF && e.area !== areaF) return false;
                    if (estF && e.estado_vac !== estF) return false;
                    if (kpiF === 'en_vac' && !e.en_vacaciones_hoy) return false;
                    if (kpiF === 'riesgo' && !(e.tiene_vencidas || e.tiene_por_vencer)) return false;
                    if (kpiF === 'sin_tomar' && e.estado_vac !== 'SIN_TOMAR') return false;
                    if (kpiF === 'pendiente' && !(e.pendientes_cumplidos > 0)) return false;
                    return matchBusq(`${e.colaborador} ${e.dni} ${e.area} ${e.cargo}`, q);
                });

                wrap.innerHTML = filas.length ? `
                    <table class="ra-table">
                        <thead>
                            <tr>
                                <th>Colaborador / Ingreso (${filas.length})</th>
                                <th>Periodos Laborales (FIFO)</th>
                                <th>Ganados</th>
                                <th>Gozados / Prog.</th>
                                <th>Disponibles</th>
                                <th>Estado / Equipo</th>
                                <th>Acciones</th>
                            </tr>
                        </thead>
                        <tbody>
                            ${filas.map(e => {
                                const em = ESTADO_VAC_META[e.estado_vac] || { txt: e.estado_vac, cls: 'ra-b-gray', ico: 'fa-calendar' };
                                const pers = e.periodos || [];
                                const dispColor = e.tiene_vencidas ? '#dc2626' : (e.pendientes_cumplidos > 0 ? '#059669' : '#0f172a');
                                const desgloseGoz = [];
                                if (e.gozados_asistencia > 0) desgloseGoz.push(`${e.gozados_asistencia}d Asist. V`);
                                if (e.gozados_rrhh > 0) desgloseGoz.push(`${e.gozados_rrhh}d RRHH`);
                                if (e.ajustes_consumidos) desgloseGoz.push(`${e.ajustes_consumidos > 0 ? '+' : ''}${e.ajustes_consumidos}d Aj.`);

                                return `
                                <tr>
                                    <td data-lbl="Colaborador">
                                        <b>${esc(e.colaborador)}</b>
                                        ${e.estado_empleado === 'CESADO' ? '<span class="ra-badge ra-b-gray" style="margin-left:4px">Cesado</span>' : ''}
                                        <span class="ra-sub">${esc(e.dni)} ${e.area ? '· ' + esc(e.area) : ''}</span>
                                        <span class="ra-sub">
                                            ${e.fecha_ingreso
                                                ? `Ingreso: <b>${fmtFecha(e.fecha_ingreso)}</b> (${e.anios_servicio} año(s) · ${e.regimen_dias_anio}d/año)`
                                                : '<span style="color:#dc2626">Sin fecha de ingreso registrada</span>'}
                                        </span>
                                    </td>
                                    <td data-lbl="Periodos (FIFO)">
                                        ${pers.length ? `
                                            <div class="ra-per-list">
                                                ${pers.map(p => {
                                                    const clsP = String(p.estado || 'EN_CURSO').toLowerCase();
                                                    const icoP = p.estado === 'COMPLETO' ? '✓' : (p.estado === 'VENCIDO' ? '!' : '');
                                                    const txtP = p.es_cumplido
                                                        ? `${p.label}: ${p.gozados}/${p.ganados}d ${icoP}`
                                                        : `En curso (${p.label}): ${p.ganados}d`;
                                                    return `<span class="ra-per-pill ${clsP}" title="Del ${fmtFecha(p.inicio)} al ${fmtFecha(p.fin)} · Pendiente: ${p.pendientes}d${p.fecha_limite_goce ? ' · Límite goce: ' + fmtFecha(p.fecha_limite_goce) : ''}">${esc(txtP)}</span>`;
                                                }).join('')}
                                            </div>
                                        ` : '<span class="ra-sub">—</span>'}
                                        ${e.ultima_vacacion ? `<span class="ra-sub">Última vac.: <b>${fmtFecha(e.ultima_vacacion.fecha_inicio)} → ${fmtFecha(e.ultima_vacacion.fecha_fin)}</b> (${e.ultima_vacacion.dias}d)</span>` : ''}
                                    </td>
                                    <td data-lbl="Ganados">
                                        <div class="ra-vac-num">
                                            <b>${e.ganados_cumplidos} d</b>
                                            <span class="ra-sub" style="margin:0">${e.periodos_cumplidos} periodo(s) cumpl.</span>
                                            <span class="ra-sub" style="margin:0">Trunco: ${e.ganados_truncos}d</span>
                                        </div>
                                    </td>
                                    <td data-lbl="Gozados / Prog.">
                                        <div class="ra-vac-num">
                                            <b style="color:#2563eb">${e.gozados} d</b>
                                            <span class="ra-sub" style="margin:0">${desgloseGoz.length ? esc(desgloseGoz.join(' + ')) : 'Sin días tomados'}</span>
                                            ${e.programados > 0 ? `<span class="ra-badge ra-b-purple" style="margin-top:2px">${e.programados}d programado(s)</span>` : ''}
                                        </div>
                                    </td>
                                    <td data-lbl="Disponibles">
                                        <div class="ra-vac-num">
                                            <b style="color:${dispColor};font-size:1rem">${e.disponibles} d</b>
                                            <span class="ra-sub" style="margin:0;color:${e.disponibles < 0 ? '#dc2626' : (e.disponibles > 0 ? '#b45309' : '#64748b')}">
                                                ${e.disponibles > 0
                                                    ? 'Por gozar (cumplidos)'
                                                    : (e.disponibles < 0
                                                        ? 'Adelanto a cuenta'
                                                        : (e.periodos_cumplidos > 0 ? 'Periodos al día' : 'Aún no cumple 1 año'))}
                                            </span>
                                        </div>
                                    </td>
                                    <td data-lbl="Estado">
                                        <span class="ra-badge ${em.cls}"><i class="fas ${em.ico}"></i> ${em.txt}</span>
                                        ${e.en_vacaciones_hoy && (e.equipos_activos || []).length
                                            ? `<span class="ra-badge ra-b-amber" style="margin-top:4px"><i class="fas fa-mobile-screen"></i> Celular sin custodia</span>` : ''}
                                        ${(e.equipos_en_custodia || []).length
                                            ? `<span class="ra-badge ra-b-purple" style="margin-top:4px"><i class="fas fa-lock"></i> Equipo en custodia</span>` : ''}
                                    </td>
                                    <td data-lbl="Acciones">
                                        <div class="ra-acc">
                                            <button type="button" class="ra-btn ra-btn-sm ra-vac-hist" data-emp="${e.id_empleado}" title="Ver kardex, periodos e histórico completo"><i class="fas fa-clock-rotate-left"></i> Histórico</button>
                                            ${this.puedeGestionar() ? `<button type="button" class="ra-btn ra-btn-sm ra-btn-prim ra-vac-prog" data-emp="${e.id_empleado}" title="Programar vacaciones"><i class="fas fa-plus"></i></button>` : ''}
                                        </div>
                                    </td>
                                </tr>`;
                            }).join('')}
                        </tbody>
                    </table>
                ` : '<div class="ra-vacio"><i class="fas fa-umbrella-beach"></i><b>Sin colaboradores con estos filtros</b><p>Prueba cambiando el área, estado o búsqueda.</p></div>';

                wrap.querySelectorAll('.ra-vac-hist').forEach(b => b.onclick = () => this.modalHistoricoVacaciones(Number(b.dataset.emp)));
                wrap.querySelectorAll('.ra-vac-prog').forEach(b => b.onclick = () => this.modalRegistrar(Number(b.dataset.emp), () => this.cargarVacaciones(), { tipo: 'VACACIONES' }));
            };

            root.querySelectorAll('.ra-kpi[data-vkpi]').forEach(btn => {
                btn.onclick = () => {
                    const v = btn.dataset.vkpi;
                    this.vacFiltros.kpi = (this.vacFiltros.kpi === v) ? '' : v;
                    root.querySelectorAll('.ra-kpi[data-vkpi]').forEach(x => x.classList.toggle('active', x.dataset.vkpi && x.dataset.vkpi === this.vacFiltros.kpi));
                    pintarTablaVac();
                };
            });
            document.getElementById('ra-vf-area').onchange = e => { this.vacFiltros.area = e.target.value; pintarTablaVac(); };
            document.getElementById('ra-vf-est').onchange = e => { this.vacFiltros.estado = e.target.value; pintarTablaVac(); };
            document.getElementById('ra-vf-q').oninput = e => { this.vacFiltros.q = e.target.value; pintarTablaVac(); };
            document.getElementById('ra-vf-ces').onchange = e => { this.vacFiltros.incluirCesados = e.target.checked; this.cargarVacaciones(); };

            pintarTablaVac();
        },

        async modalHistoricoVacaciones(empId) {
            const { bg, cerrar } = abrirModal(
                'Histórico y Kardex de Vacaciones', 'fa-umbrella-beach',
                '<div class="ra-vacio"><i class="fas fa-circle-notch fa-spin" style="color:#0891b2"></i><b>Cargando kardex del colaborador...</b></div>',
                `<button type="button" class="ra-btn ra-m-close">Cerrar</button>`
            );
            const bd = bg.querySelector('.ra-modal-bd');
            const ft = bg.querySelector('.ra-modal-ft');
            const hdTit = bg.querySelector('.ra-modal-hd h3');

            const cargar = async () => {
                try {
                    const d = await api(`/api/empleados/ausencias/vacaciones/${empId}/historico`);
                    const emp = d.empleado || {};
                    const k = d.kardex || {};
                    const pers = k.periodos || [];
                    const hist = k.historial || [];
                    const ajs = k.ajustes || [];

                    hdTit.innerHTML = `<i class="fas fa-umbrella-beach"></i> Kardex de Vacaciones — ${esc(emp.colaborador)}`;
                    ft.innerHTML = `
                        <button type="button" class="ra-btn ra-m-close">Cerrar</button>
                        ${this.puedeGestionar() ? '<button type="button" class="ra-btn ra-btn-prim" id="ra-kdx-prog"><i class="fas fa-calendar-plus"></i> Programar Vacaciones</button>' : ''}
                    `;
                    ft.querySelectorAll('.ra-m-close').forEach(b => b.onclick = cerrar);
                    const bProg = ft.querySelector('#ra-kdx-prog');
                    if (bProg) {
                        bProg.onclick = () => {
                            cerrar();
                            this.modalRegistrar(empId, () => {
                                if (this.vistaActual === 'vacaciones') this.cargarVacaciones();
                                if (typeof window.rrhhCargarEnPerfilEmpleado === 'function') window.rrhhCargarEnPerfilEmpleado(empId);
                            }, { tipo: 'VACACIONES' });
                        };
                    }

                    const estPerBadge = est => {
                        if (est === 'COMPLETO') return '<span class="ra-badge ra-b-green">Completo</span>';
                        if (est === 'VENCIDO') return '<span class="ra-badge ra-b-red">¡Vencido (Riesgo)!</span>';
                        if (est === 'POR_VENCER') return '<span class="ra-badge ra-b-amber">Por Vencer</span>';
                        if (est === 'PENDIENTE') return '<span class="ra-badge ra-b-blue">Pendiente</span>';
                        return '<span class="ra-badge ra-b-gray">En curso (Trunco)</span>';
                    };

                    bd.innerHTML = `
                        <div class="ra-emp-ctx" style="grid-template-columns:repeat(auto-fit,minmax(150px,1fr))">
                            <div class="ra-ctx-tile"><span>Ingreso / Régimen</span><b>${fmtFecha(emp.fecha_ingreso)}</b><small style="color:#64748b;font-size:.69rem">${esc(emp.area)} · ${k.regimen_dias_anio || 30}d/año (${k.anios_servicio || 0}a)</small></div>
                            <div class="ra-ctx-tile"><span>Días Ganados (Cumplidos)</span><b>${k.ganados_cumplidos || 0} días</b><small style="color:#64748b;font-size:.69rem">${k.periodos_cumplidos || 0} periodo(s) · Trunco en curso: ${k.ganados_truncos || 0}d</small></div>
                            <div class="ra-ctx-tile"><span>Días Gozados</span><b style="color:#2563eb">${k.gozados || 0} días</b><small style="color:#64748b;font-size:.69rem">Asist. V: ${k.gozados_asistencia || 0}d · RRHH: ${k.gozados_rrhh || 0}d${k.ajustes_consumidos ? ` · Aj.: ${k.ajustes_consumidos}d` : ''}</small></div>
                            <div class="ra-ctx-tile"><span>Saldo Disponible</span><b style="color:${k.tiene_vencidas ? '#dc2626' : '#059669'}">${k.disponibles ?? 0} días</b><small style="color:#64748b;font-size:.69rem">Periodos cumplidos · Prog.: ${k.programados || 0}d</small></div>
                        </div>

                        <div class="ra-sec-tit"><i class="fas fa-table-list"></i> 1. Desglose por Periodo Laboral (D.L. 713 — FIFO)</div>
                        ${pers.length ? `
                            <div style="overflow-x:auto">
                                <table class="ra-mini-tbl">
                                    <thead>
                                        <tr><th>Periodo</th><th>Rango Laboral</th><th>Ganados</th><th>Gozados</th><th>Prog.</th><th>Pendiente</th><th>Límite Goce</th><th>Estado</th></tr>
                                    </thead>
                                    <tbody>
                                        ${pers.map(p => `
                                            <tr>
                                                <td><b>${esc(p.label)}</b></td>
                                                <td>${fmtFecha(p.inicio)} → ${fmtFecha(p.fin)}</td>
                                                <td><b>${p.ganados}d</b></td>
                                                <td style="color:#2563eb"><b>${p.gozados}d</b></td>
                                                <td>${p.programados}d</td>
                                                <td><b style="color:${p.pendientes > 0 && p.es_cumplido ? '#dc2626' : '#0f172a'}">${p.pendientes}d</b></td>
                                                <td>${p.fecha_limite_goce ? fmtFecha(p.fecha_limite_goce) : '—'}</td>
                                                <td>${estPerBadge(p.estado)}</td>
                                            </tr>
                                        `).join('')}
                                    </tbody>
                                </table>
                            </div>
                        ` : '<div class="ra-alert amber" style="margin:0"><i class="fas fa-triangle-exclamation"></i><div>Este colaborador no tiene <b>Fecha de Ingreso</b> registrada en su ficha. Edita su perfil en el Directorio para calcular sus periodos.</div></div>'}

                        <div class="ra-sec-tit"><i class="fas fa-timeline"></i> 2. Histórico de Vacaciones Tomadas (${hist.length} bloque(s))</div>
                        ${hist.length ? `
                            <div class="ra-kdx-tl">
                                ${hist.map((h, idx) => `
                                    <div class="ra-kdx-item ${h.origen === 'ASISTENCIA_V' ? 'asist' : ''}">
                                        <div>
                                            <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap">
                                                <b>${fmtFecha(h.fecha_inicio)} → ${fmtFecha(h.fecha_fin)}</b>
                                                <span class="ra-badge ${h.origen === 'ASISTENCIA_V' ? 'ra-b-purple' : 'ra-b-cyan'}">${h.origen === 'ASISTENCIA_V' ? 'Histórico Asistencias (V)' : esc(h.codigo)}</span>
                                                <span class="ra-badge ra-b-gray"><b>${h.dias} día(s)</b>${h.origen === 'ASISTENCIA_V' && h.dias_marcados !== h.dias ? ` · ${h.dias_marcados} marcas V` : ''}</span>
                                                ${h.periodo_aplicado ? `<span class="ra-badge ${h.periodo_modo === 'MANUAL' ? 'ra-b-blue' : 'ra-b-gray'}" title="Periodo laboral al que se imputaron estos días"><i class="fas fa-calendar-check"></i> ${esc(h.periodo_aplicado)}${h.periodo_modo === 'FIFO' ? ' (FIFO)' : ''}</span>` : ''}
                                            </div>
                                            <span class="ra-sub">${esc(h.motivo || 'Vacaciones')}${h.nro_documento ? ' · Doc: ' + esc(h.nro_documento) : ''}</span>
                                        </div>
                                        <div style="display:flex;gap:5px;align-items:center;flex-wrap:wrap">
                                            ${(h.documentos || []).map(doc => {
                                                const ic = iconoArchivo(doc.nombre_original, doc.mime_type);
                                                return `<a href="${esc(doc.url)}" target="_blank" rel="noopener" class="ra-btn ra-btn-sm" style="height:26px;font-size:.71rem"><i class="fas ${ic.cls}" style="color:${ic.color}"></i> ${esc(doc.nombre_original)}</a>`;
                                            }).join('')}
                                            ${h.origen === 'ASISTENCIA_V' && this.puedeGestionar() ? `<button type="button" class="ra-btn ra-btn-sm ra-kdx-form" data-idx="${idx}" style="height:26px;font-size:.71rem" title="Crear expediente formal con papeleta PDF"><i class="fas fa-file-signature"></i> Formalizar</button>` : ''}
                                        </div>
                                    </div>
                                `).join('')}
                            </div>
                        ` : '<span class="ge-vacio-mini">Este colaborador aún no registra vacaciones tomadas ni en Asistencias (V) ni en RRHH.</span>'}

                        <div class="ra-sec-tit"><i class="fas fa-scale-balanced"></i> 3. Ajustes Puntuales (Venta de Vacaciones / Días Previos al Sistema)</div>
                        ${ajs.length ? `
                            <div class="ra-kdx-tl" style="margin-bottom:8px">
                                ${ajs.map(aj => `
                                    <div class="ra-kdx-item ajuste">
                                        <div>
                                            <b>${aj.dias_consumidos >= 0 ? `-${aj.dias_consumidos} día(s) descontados` : `+${Math.abs(aj.dias_consumidos)} día(s) a favor`}</b>
                                            <span class="ra-badge ra-b-amber" style="margin-left:5px">${esc(aj.tipo_ajuste.replace('_', ' '))}${aj.periodo_label ? ' · ' + esc(aj.periodo_label) : ''}</span>
                                            <span class="ra-sub">${esc(aj.motivo)} · Registrado por ${esc(aj.creado_por)} (${esc(aj.creado_en)})</span>
                                        </div>
                                        ${this.puedeGestionar() ? `<button type="button" class="ra-btn ra-btn-sm ra-btn-bad ra-aj-del" data-id="${aj.id}" title="Eliminar ajuste"><i class="fas fa-trash"></i></button>` : ''}
                                    </div>
                                `).join('')}
                            </div>
                        ` : '<span class="ge-vacio-mini" style="margin-bottom:6px;display:block">Sin ajustes manuales. Solo úsalo si hubo venta/compra de vacaciones o días tomados antes de existir Asistencias.</span>'}

                        ${this.puedeGestionar() ? `
                            <div class="ra-aj-form">
                                <div class="ra-campo" style="min-width:0">
                                    <label>Tipo de Ajuste</label>
                                    <select class="ra-sel" id="ra-aj-tipo" data-no-search="1">
                                        <option value="GOZADO_PREVIO">Descontar días ya gozados</option>
                                        <option value="COMPRA_VENTA">Venta/Compra de vacaciones (-)</option>
                                        <option value="BONIFICACION">Sumar días a favor (+)</option>
                                    </select>
                                </div>
                                <div class="ra-campo" style="min-width:0"><label>Días *</label><input type="number" min="0.5" max="180" step="0.5" class="ra-inp" id="ra-aj-dias" placeholder="Ej: 15"></div>
                                <div class="ra-campo" style="min-width:0"><label>Periodo</label><select class="ra-sel" id="ra-aj-per" data-no-search="1">${opcionesPeriodosVac(pers, '')}</select></div>
                                <div class="ra-campo" style="min-width:0"><label>Motivo *</label><input class="ra-inp" id="ra-aj-mot" placeholder="Ej: Gozó 15d en 2025 antes del sistema"></div>
                                <button type="button" class="ra-btn ra-btn-prim" id="ra-aj-add" style="height:37px"><i class="fas fa-plus"></i> Aplicar</button>
                            </div>
                        ` : ''}
                    `;

                    bd.querySelectorAll('.ra-kdx-form').forEach(b => {
                        b.onclick = () => {
                            const h = hist[Number(b.dataset.idx)];
                            if (!h) return;
                            cerrar();
                            this.modalRegistrar(empId, () => {
                                if (this.vistaActual === 'vacaciones') this.cargarVacaciones();
                                if (typeof window.rrhhCargarEnPerfilEmpleado === 'function') window.rrhhCargarEnPerfilEmpleado(empId);
                            }, {
                                tipo: 'VACACIONES',
                                fecha_inicio: h.fecha_inicio,
                                fecha_fin: h.fecha_fin,
                                dias_totales: h.dias,
                                area_asistencia: h.area,
                                codigo_asistencia: 'V',
                            });
                        };
                    });

                    bd.querySelectorAll('.ra-aj-del').forEach(b => {
                        b.onclick = async () => {
                            if (!confirm('¿Eliminar este ajuste de vacaciones?')) return;
                            try {
                                await api(`/api/empleados/ausencias/vacaciones/ajuste/${Number(b.dataset.id)}`, { method: 'DELETE' });
                                toast('Ajuste eliminado', 'ok');
                                await cargar();
                                if (this.vistaActual === 'vacaciones') this.cargarVacaciones();
                            } catch (err) { toast(err.message, 'mal'); }
                        };
                    });

                    const btnAj = bd.querySelector('#ra-aj-add');
                    if (btnAj) {
                        btnAj.onclick = async () => {
                            const dias = parseFloat(bd.querySelector('#ra-aj-dias').value);
                            const mot = bd.querySelector('#ra-aj-mot').value.trim();
                            if (!dias || dias <= 0) return toast('Ingrese una cantidad de días válida', 'mal');
                            if (!mot) return toast('Indique el motivo del ajuste', 'mal');
                            btnAj.disabled = true;
                            try {
                                await api(`/api/empleados/ausencias/vacaciones/${empId}/ajuste`, {
                                    method: 'POST', headers: { 'Content-Type': 'application/json' },
                                    body: JSON.stringify({
                                        tipo_ajuste: bd.querySelector('#ra-aj-tipo').value,
                                        dias,
                                        periodo_label: bd.querySelector('#ra-aj-per').value.trim(),
                                        motivo: mot,
                                    }),
                                });
                                toast('Ajuste aplicado al kardex de vacaciones', 'ok');
                                await cargar();
                                if (this.vistaActual === 'vacaciones') this.cargarVacaciones();
                                if (typeof window.rrhhCargarEnPerfilEmpleado === 'function') window.rrhhCargarEnPerfilEmpleado(empId);
                            } catch (err) {
                                toast(err.message, 'mal');
                                btnAj.disabled = false;
                            }
                        };
                    }
                } catch (e) {
                    bd.innerHTML = `<div class="ra-alert"><i class="fas fa-circle-exclamation"></i><div><b>Error:</b> ${esc(e.message)}</div></div>`;
                }
            };
            cargar();
        },
    };

    window.rrhhAusencias = RA;

    // =========================================================================
    // INTEGRACIÓN DENTRO DEL PERFIL DEL EMPLEADO (#perfil-ausencias-box)
    // =========================================================================
    window.rrhhCargarEnPerfilEmpleado = async function (empleadoId) {
        const box = document.getElementById('perfil-ausencias-box');
        if (!box || !empleadoId) return;
        box.innerHTML = '<span class="ge-vacio-mini">Consultando saldo de vacaciones, DM y licencias...</span>';
        try {
            const d = await api(`/api/empleados/ausencias/por_empleado/${empleadoId}`);
            const v = d.vacaciones || {};
            const dm = d.dm_anio || {};
            const lista = (d.ausencias || []).filter(x => x.estado !== 'ANULADA');
            const pendEmp = d.pendientes_asistencia || [];
            box.innerHTML = `
                <div class="ra-perf-grid">
                    <div class="ra-perf-tile"><span>Vacac. Disponibles</span><b style="color:${v.tiene_vencidas ? '#dc2626' : (v.disponibles > 0 ? '#059669' : '#d97706')}">${v.disponibles ?? 0} d</b></div>
                    <div class="ra-perf-tile"><span>Vacac. Gozadas</span><b>${v.gozados || 0} d</b></div>
                    <div class="ra-perf-tile"><span>DM ${dm.anio} (Tope 20d)</span><b style="color:${dm.supera_tope_20 ? '#dc2626' : '#0f172a'}">${dm.dias_acumulados || 0} / 20 d</b></div>
                    <div class="ra-perf-tile"><span>Registros Totales</span><b>${lista.length}</b></div>
                </div>
                ${dm.supera_tope_20 ? `<div class="ra-alert" style="padding:7px 10px;margin-bottom:7px;font-size:.73rem"><i class="fas fa-hospital"></i><div>Acumula <b>${dm.dias_acumulados} días</b> de DM en ${dm.anio} (<b>${dm.dias_subsidio_essalud} días</b> corresponden a Subsidio EsSalud).</div></div>` : ''}
                ${pendEmp.length ? `
                    <div class="ra-alert amber" style="padding:8px 10px;margin-bottom:8px;font-size:.73rem">
                        <i class="fas fa-clipboard-check"></i>
                        <div style="flex:1">
                            <b>${pendEmp.length} marca(s) en Asistencias sin formalizar en RRHH:</b>
                            <div style="display:flex;flex-direction:column;gap:5px;margin-top:5px">
                                ${pendEmp.slice(0, 4).map((p, idx) => `
                                    <div style="display:flex;align-items:center;justify-content:space-between;gap:6px;flex-wrap:wrap;background:#fff;border-radius:7px;padding:5px 8px;border:1px solid #fde68a">
                                        <div>
                                            <span class="ra-badge ra-b-${esc(p.tipo_color)}">${esc(p.tipo_nombre)}</span>
                                            <span class="ra-sub" style="margin-top:2px"><b>${fmtFecha(p.fecha_inicio)} → ${fmtFecha(p.fecha_fin)}</b> (${p.dias_totales}d)</span>
                                        </div>
                                        ${RA.puedeGestionar() ? `<button type="button" class="ra-btn ra-btn-sm ra-btn-prim ra-perf-form" data-idx="${idx}" style="height:24px;font-size:.69rem">Formalizar</button>` : ''}
                                    </div>
                                `).join('')}
                            </div>
                        </div>
                    </div>
                ` : ''}
                <div style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:8px">
                    <button type="button" class="ra-btn ra-btn-sm" id="ra-perf-kdx-btn" style="flex:1">
                        <i class="fas fa-clock-rotate-left"></i> Kardex Vacaciones
                    </button>
                    ${RA.puedeGestionar() ? `
                        <button type="button" class="ra-btn ra-btn-sm ra-btn-prim" id="ra-perf-add-btn" style="flex:1">
                            <i class="fas fa-calendar-plus"></i> Registrar
                        </button>
                    ` : ''}
                </div>
                ${lista.length ? `
                    <div style="display:flex;flex-direction:column;gap:5px">
                        ${lista.slice(0, 6).map(a => `
                            <div class="ra-perf-card">
                                <div>
                                    <span class="ra-badge ra-b-${esc(a.tipo_color)}">${esc(a.tipo_nombre)}</span>
                                    <span class="ra-sub"><b>${fmtFecha(a.fecha_inicio)} → ${fmtFecha(a.fecha_fin)}</b> (${a.dias_totales}d) ${a.nro_documento_medico ? '· ' + esc(a.nro_documento_medico) : ''}</span>
                                </div>
                                <div style="display:flex;gap:4px;align-items:center;flex-wrap:wrap">
                                    ${(a.documentos || []).length
                                        ? (a.documentos || []).map((doc, idx) => {
                                            const ic = iconoArchivo(doc.nombre_original, doc.mime_type);
                                            return `<a href="${esc(doc.url)}" target="_blank" rel="noopener" class="ra-btn ra-btn-sm" style="height:24px;font-size:.69rem" title="${esc(doc.nombre_original)}"><i class="fas ${ic.cls}" style="color:${ic.color}"></i> ${a.documentos.length > 1 ? idx + 1 : 'Ver'}</a>`;
                                        }).join('')
                                        : (a.falta_sustento ? '<span class="ra-badge ra-b-amber">Sin sustento</span>' : '')}
                                </div>
                            </div>
                        `).join('')}
                    </div>
                ` : '<span class="ge-vacio-mini">Sin vacaciones, descansos médicos ni licencias registradas.</span>'}
            `;
            const bKdx = document.getElementById('ra-perf-kdx-btn');
            if (bKdx) bKdx.onclick = () => RA.modalHistoricoVacaciones(empleadoId);
            const bAdd = document.getElementById('ra-perf-add-btn');
            if (bAdd) {
                bAdd.onclick = () => RA.modalRegistrar(empleadoId, () => window.rrhhCargarEnPerfilEmpleado(empleadoId));
            }
            box.querySelectorAll('.ra-perf-form').forEach(btn => {
                btn.onclick = () => {
                    const p = pendEmp[Number(btn.dataset.idx)];
                    if (!p) return;
                    RA.modalRegistrar(empleadoId, () => window.rrhhCargarEnPerfilEmpleado(empleadoId), {
                        tipo: p.tipo,
                        fecha_inicio: p.fecha_inicio,
                        fecha_fin: p.fecha_fin,
                        dias_totales: p.dias_totales,
                        area_asistencia: p.area_asistencia,
                        codigo_asistencia: p.codigo_asistencia,
                    });
                };
            });
        } catch (_) {
            box.innerHTML = '<span class="ge-vacio-mini">No se pudo cargar el historial de ausencias.</span>';
        }
    };

    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', () => RA.iniciar());
    else RA.iniciar();
})();
