/* =============================================================================
 * CONTROL DE ASISTENCIA  (supervisor / RRHH)
 * -----------------------------------------------------------------------------
 * Lo que el trabajador marcó de verdad desde la app: hora, lugar, evidencia.
 *   - Día:         una fila por empleado del área, con sus marcaciones y avisos.
 *                  El que no marcó también sale, sin letra. Una falta no se pone
 *                  sola: la pone una persona.
 *   - Permisos:    los que esperan respuesta. Si el trabajador tiene saldo de
 *                  horas, aquí se decide si se le compensa.
 *   - Sobretiempo: las horas extras quedan pendientes hasta que el supervisor
 *                  las ratifique. Si no las ratifica, no desaparecen: quedan
 *                  rechazadas y a la vista.
 * Se alimenta de /api/asistencia/*. No toca pasajes, ruta ni viáticos: eso lo
 * sigue llenando la pantalla de asistencia de siempre.
 * Se inicia solo la primera vez que se abre la sección #asistencia_control.
 * ============================================================================= */
(function () {
    'use strict';

    const TIPOS_NOMBRE = {
        ENTRADA: 'Entrada',
        SAL_REFRIG: 'Sale a refrigerio',
        RET_REFRIG: 'Vuelve de refrigerio',
        SALIDA: 'Salida',
        SAL_PERMISO: 'Sale con permiso',
        RET_PERMISO: 'Vuelve del permiso'
    };
    const TIPOS_ICONO = {
        ENTRADA: 'fa-right-to-bracket',
        SAL_REFRIG: 'fa-utensils',
        RET_REFRIG: 'fa-mug-hot',
        SALIDA: 'fa-right-from-bracket',
        SAL_PERMISO: 'fa-person-walking-arrow-right',
        RET_PERMISO: 'fa-arrow-rotate-left'
    };
    const METODOS_NOMBRE = {
        APP_BIOMETRIA: 'App con huella',
        KIOSCO: 'Kiosco',
        TERCERO: 'La marcó un tercero',
        MANUAL_RRHH: 'La puso RRHH'
    };

    // ------------------------------------------------------------- estilos
    const CSS = `
#as-app{font-family:inherit;color:#1e293b}
.as-wrap{display:flex;flex-direction:column;gap:14px;min-height:calc(100vh - 100px)}
.as-cab{display:flex;align-items:center;gap:16px;flex-wrap:wrap;background:#fff;border:1px solid #e2e8f0;border-radius:12px;padding:16px 18px}
.as-cab-tit{display:flex;align-items:center;gap:12px;min-width:230px;flex:1}
.as-logo{width:44px;height:44px;border-radius:12px;background:linear-gradient(135deg,#0891b2,#2563eb);color:#fff;display:flex;
  align-items:center;justify-content:center;font-size:1.15rem;flex-shrink:0;box-shadow:0 6px 16px rgba(8,145,178,.25)}
.as-cab h2{margin:0;font-size:1.35rem;font-weight:700;color:#1e293b}
.as-cab p{margin:2px 0 0;font-size:.82rem;color:#64748b}
.as-tabs{display:flex;background:#f1f5f9;border-radius:10px;padding:4px;gap:4px}
/* La franja de aviso. Ambar, no roja: es trabajo pendiente, no una falla. */
.as-pend{display:flex;align-items:center;gap:10px;background:#fffbeb;border:1px solid #fcd34d;border-left:4px solid #f59e0b;border-radius:10px;padding:11px 14px;color:#78350f;font-size:.82rem}
.as-pend b{color:#92400e}
.as-pend-ir{margin-left:auto;background:#f59e0b;color:#fff;border:0;border-radius:8px;padding:7px 13px;font-size:.78rem;font-weight:600;cursor:pointer}
.as-pend-ir:hover{background:#d97706}
/* La deuda de horas: roja, porque es plata del trabajador. */
.as-debe{display:inline-flex;align-items:center;gap:6px;background:#fef2f2;border:1px solid #fecaca;color:#991b1b;border-radius:8px;padding:3px 9px;font-size:.74rem;font-weight:600}
.as-debe.as-tarde{background:#991b1b;border-color:#991b1b;color:#fff}
.as-deudor{display:flex;align-items:center;gap:12px;padding:11px 14px;border:1px solid #e2e8f0;border-radius:10px;background:#fff;margin-bottom:8px}
.as-deudor b{font-size:.86rem}
.as-deudor .as-acc{margin-left:auto;gap:6px}
.as-tab{border:none;background:transparent;color:#475569;font:inherit;font-size:.82rem;font-weight:600;padding:8px 14px;border-radius:8px;
  cursor:pointer;display:flex;align-items:center;gap:7px;transition:all .15s;white-space:nowrap}
.as-tab:hover{color:#1e293b}
.as-tab.as-activo{background:#fff;color:#0891b2;box-shadow:0 1px 4px rgba(15,23,42,.12)}
.as-tab b{background:#dc2626;color:#fff;border-radius:999px;font-size:.62rem;padding:1px 6px;min-width:17px;text-align:center}
.as-ico{width:36px;height:36px;border-radius:9px;border:1px solid #e2e8f0;background:#fff;color:#475569;cursor:pointer;display:inline-flex;
  align-items:center;justify-content:center;transition:all .15s;flex-shrink:0}
.as-ico:hover{background:#f1f5f9;color:#1e293b}
.as-ico.as-girando i{animation:as-giro .8s linear infinite}
@keyframes as-giro{to{transform:rotate(360deg)}}
.as-barra{display:flex;align-items:flex-end;gap:10px;flex-wrap:wrap;background:#fff;border:1px solid #e2e8f0;border-radius:12px;padding:12px 14px}
.as-campo{display:flex;flex-direction:column;gap:4px;min-width:0}
.as-campo label{font-size:.64rem;font-weight:800;color:#64748b;letter-spacing:.06em;text-transform:uppercase}
.as-sel,.as-fecha,.as-txt{box-sizing:border-box;height:38px;border:1px solid #cbd5e1;border-radius:9px;padding:0 10px;font:inherit;
  font-size:.85rem;background:#fff;color:#0f172a;outline:none;max-width:100%}
.as-sel:focus,.as-fecha:focus,.as-txt:focus{border-color:#0891b2;box-shadow:0 0 0 4px rgba(8,145,178,.12)}
.as-buscar{display:flex;align-items:center;gap:8px;border:1px solid #cbd5e1;border-radius:999px;padding:0 12px;height:38px;min-width:200px}
.as-buscar:focus-within{border-color:#0891b2;box-shadow:0 0 0 4px rgba(8,145,178,.12)}
.as-buscar i{color:#94a3b8;font-size:.8rem}
.as-buscar input{border:none;outline:none;flex:1;min-width:0;font:inherit;font-size:.85rem;background:transparent}
.as-crece{flex:1;min-width:120px}
.as-stats{display:grid;grid-template-columns:repeat(6,1fr);gap:8px}
.as-stat{border:1px solid #e2e8f0;background:#fff;border-radius:10px;padding:10px 8px;text-align:center;cursor:pointer;transition:all .15s}
.as-stat:hover{border-color:#94a3b8}
.as-stat.as-activo{border-color:#0891b2;box-shadow:0 0 0 3px rgba(8,145,178,.12)}
.as-stat b{display:block;font-size:1.35rem;line-height:1.1;font-variant-numeric:tabular-nums}
.as-stat span{display:block;font-size:.62rem;font-weight:700;color:#64748b;letter-spacing:.02em;margin-top:2px}
.as-caja{background:#fff;border:1px solid #e2e8f0;border-radius:12px;overflow:hidden;flex:1;min-height:0}
.as-tabla{width:100%;border-collapse:collapse;font-size:.84rem}
.as-tabla th{background:#f8fafc;border-bottom:1px solid #e2e8f0;padding:9px 10px;text-align:left;font-size:.64rem;font-weight:800;
  color:#64748b;letter-spacing:.06em;text-transform:uppercase;white-space:nowrap;position:sticky;top:0;z-index:2}
.as-tabla td{border-bottom:1px solid #f1f5f9;padding:8px 10px;vertical-align:middle}
.as-tabla tbody tr.as-emp{cursor:pointer}
.as-tabla tbody tr.as-emp:hover{background:#f8fafc}
.as-tabla tbody tr.as-emp.as-abierto{background:#ecfeff}
.as-tabla tbody tr.as-sin td{color:#94a3b8}
.as-nom{display:flex;align-items:center;gap:10px;min-width:220px}
.as-av{width:34px;height:34px;border-radius:50%;display:flex;align-items:center;justify-content:center;font-weight:700;font-size:.74rem;
  color:#fff;flex-shrink:0}
.as-nom-t b{display:block;font-size:.84rem;color:#0f172a;line-height:1.25}
.as-nom-t span{display:block;font-size:.7rem;color:#64748b}
.as-num{font-variant-numeric:tabular-nums;white-space:nowrap}
.as-etq{display:inline-block;font-size:.64rem;font-weight:800;padding:2px 8px;border-radius:999px;letter-spacing:.02em;white-space:nowrap}
.as-letra{display:inline-flex;align-items:center;justify-content:center;min-width:34px;height:26px;padding:0 7px;border-radius:7px;
  font-weight:800;font-size:.78rem;border:1px solid transparent}
.as-letra-sug{background:#f1f5f9;color:#475569;border-color:#e2e8f0}
.as-letra-ok{background:#dcfce7;color:#166534;border-color:#bbf7d0}
.as-letra-no{background:#fff;color:#cbd5e1;border-color:#e2e8f0;border-style:dashed}
.as-alerta{color:#b45309}
.as-mal{color:#dc2626}
.as-bien{color:#16a34a}
.as-det{background:#f8fafc}
.as-det-caja{padding:14px 16px 18px;display:flex;flex-direction:column;gap:14px}
.as-det-tit{font-size:.66rem;font-weight:800;color:#64748b;letter-spacing:.06em;text-transform:uppercase;margin:0}
.as-linea{display:flex;flex-wrap:wrap;gap:10px}
.as-marca{border:1px solid #e2e8f0;background:#fff;border-radius:10px;padding:10px 12px;min-width:210px;flex:1;max-width:320px}
.as-marca-cab{display:flex;align-items:center;gap:8px}
.as-marca-cab i{width:26px;height:26px;border-radius:7px;background:#ecfeff;color:#0891b2;display:flex;align-items:center;justify-content:center;font-size:.75rem}
.as-marca-cab b{font-size:.84rem;color:#0f172a}
.as-marca-cab em{font-style:normal;font-size:.78rem;font-weight:800;color:#0891b2;margin-left:auto;font-variant-numeric:tabular-nums}
.as-marca-d{font-size:.72rem;color:#64748b;margin-top:6px;line-height:1.5}
.as-marca.as-anulada{opacity:.6}
.as-marca.as-anulada .as-marca-cab b{text-decoration:line-through}
.as-avisos{display:flex;flex-wrap:wrap;gap:4px;margin-top:7px}
.as-aviso{font-size:.62rem;font-weight:700;background:#fef3c7;color:#92400e;border:1px solid #fde68a;border-radius:6px;padding:2px 6px}
.as-aviso.as-aviso-gris{background:#f1f5f9;color:#475569;border-color:#e2e8f0}
.as-selfie{width:100%;height:92px;object-fit:cover;border-radius:8px;margin-top:8px;border:1px solid #e2e8f0;cursor:pointer;background:#f1f5f9}
.as-acc{display:flex;flex-wrap:wrap;gap:7px}
.as-b{height:34px;border-radius:8px;border:1px solid #cbd5e1;background:#fff;color:#1e293b;font:inherit;font-size:.74rem;font-weight:700;
  cursor:pointer;display:inline-flex;align-items:center;justify-content:center;gap:6px;padding:0 12px;transition:all .15s}
.as-b:hover{background:#f1f5f9}
.as-b:disabled{opacity:.5;cursor:default}
.as-b.as-prim{background:#0891b2;border-color:#0891b2;color:#fff}
.as-b.as-prim:hover{background:#0e7490}
.as-b.as-ok{background:#16a34a;border-color:#16a34a;color:#fff}
.as-b.as-ok:hover{background:#15803d}
.as-b.as-peligro{background:#fff;border-color:#fecaca;color:#dc2626}
.as-b.as-peligro:hover{background:#fef2f2}
.as-b.as-chico{height:28px;font-size:.68rem;padding:0 9px}
.as-vacio{padding:56px 24px;text-align:center;color:#94a3b8}
.as-vacio i{font-size:2.6rem;opacity:.5;margin-bottom:12px;display:block}
.as-vacio b{display:block;color:#475569;margin-bottom:6px;font-size:.95rem}
.as-vacio p{margin:0 auto;font-size:.8rem;line-height:1.6;max-width:460px}
.as-tarjetas{display:grid;grid-template-columns:repeat(auto-fill,minmax(330px,1fr));gap:12px;padding:14px}
.as-tarjeta{border:1px solid #e2e8f0;border-radius:12px;background:#fff;padding:14px;display:flex;flex-direction:column;gap:10px}
.as-tarjeta.as-pend{border-color:#fde68a;background:#fffbeb}
.as-tarjeta-cab{display:flex;align-items:center;gap:10px}
.as-tarjeta-cab .as-nom-t{flex:1;min-width:0}
.as-datos{display:grid;grid-template-columns:1fr 1fr;gap:7px}
.as-dato{background:#f8fafc;border:1px solid #eef2f7;border-radius:8px;padding:6px 9px}
.as-dato em{display:block;font-style:normal;font-size:.6rem;font-weight:800;color:#94a3b8;letter-spacing:.04em;text-transform:uppercase}
.as-dato span{font-size:.82rem;font-weight:600;color:#1e293b}
.as-nota{background:#f1f5f9;border-left:3px solid #0891b2;border-radius:0 8px 8px 0;padding:8px 11px;font-size:.78rem;color:#334155;line-height:1.5}
.as-fondo{position:fixed;inset:0;background:rgba(15,23,42,.55);z-index:4000;display:flex;align-items:center;justify-content:center;padding:20px}
.as-modal{background:#fff;border-radius:14px;width:100%;max-width:480px;max-height:90vh;overflow:auto;box-shadow:0 24px 60px rgba(15,23,42,.35)}
.as-modal-cab{display:flex;align-items:center;gap:10px;padding:16px 18px;border-bottom:1px solid #eef2f7}
.as-modal-cab h3{margin:0;font-size:1.02rem;color:#0f172a;flex:1}
.as-modal-cue{padding:16px 18px;display:flex;flex-direction:column;gap:12px}
.as-modal-pie{padding:13px 18px;border-top:1px solid #eef2f7;display:flex;gap:8px;justify-content:flex-end;background:#f8fafc;
  border-radius:0 0 14px 14px}
.as-modal-cue label{font-size:.64rem;font-weight:800;color:#64748b;letter-spacing:.06em;text-transform:uppercase;display:block;margin-bottom:4px}
.as-modal-cue .as-sel,.as-modal-cue .as-txt,.as-modal-cue .as-fecha{width:100%}
.as-check{display:flex;align-items:flex-start;gap:9px;font-size:.82rem;color:#334155;line-height:1.45;cursor:pointer}
.as-check input{margin-top:2px;width:16px;height:16px;flex-shrink:0;accent-color:#0891b2}
.as-img-grande{max-width:min(90vw,640px);max-height:80vh;border-radius:12px;display:block}
.as-aviso-flot{position:fixed;left:50%;bottom:26px;transform:translateX(-50%);z-index:4100;background:#0f172a;color:#fff;font-size:.85rem;
  font-weight:600;padding:12px 18px;border-radius:10px;box-shadow:0 12px 32px rgba(15,23,42,.35);max-width:90vw;text-align:center}
.as-aviso-flot.as-aviso-mal{background:#b91c1c}
.as-aviso-flot.as-aviso-bien{background:#15803d}
.as-cargando{padding:48px;text-align:center;color:#94a3b8;font-size:.85rem}
.as-cargando i{font-size:1.6rem;display:block;margin-bottom:10px;animation:as-giro 1s linear infinite}
@media (max-width:1100px){
  .as-stats{grid-template-columns:repeat(3,1fr)}
  .as-caja{overflow-x:auto}
  .as-tabla{min-width:900px}
}
.as-paneles{display:flex;flex-direction:column;gap:14px}
.as-panel{background:#fff;border:1px solid #e2e8f0;border-radius:12px;padding:16px 18px}
.as-panel h3{margin:0 0 4px;font-size:.98rem;color:#0f172a}
.as-panel .as-sub{margin:0 0 14px;font-size:.78rem;color:#64748b;line-height:1.5}
.as-puesto{display:flex;align-items:center;gap:12px;flex-wrap:wrap;border:1px solid #e2e8f0;border-radius:10px;
  padding:10px 12px;margin-bottom:8px}
.as-puesto-t{flex:1;min-width:180px}
.as-puesto-t b{display:block;font-size:.88rem;color:#0f172a}
.as-puesto-t span{display:block;font-size:.72rem;color:#64748b}
.as-pin-grande{font-family:ui-monospace,Consolas,monospace;font-size:2.6rem;font-weight:800;letter-spacing:.34em;
  text-align:center;color:#0f172a;background:#f1f5f9;border:2px dashed #cbd5e1;border-radius:12px;padding:16px 10px 16px 24px;
  margin:10px 0 4px}
.as-nota{font-size:.78rem;color:#475569;line-height:1.55;background:#f8fafc;border-left:3px solid #0891b2;
  padding:10px 12px;border-radius:0 8px 8px 0}
.as-nota.as-ojo{border-left-color:#b45309;background:#fffbeb;color:#92400e}
@media (max-width:640px){
  .as-stats{grid-template-columns:repeat(2,1fr)}
  .as-tarjetas{grid-template-columns:1fr}
}`;

    // ------------------------------------------------------------- utilidades
    function el(tag, attrs, hijos) {
        const n = document.createElement(tag);
        if (attrs) {
            Object.keys(attrs).forEach(function (k) {
                const v = attrs[k];
                if (v === undefined || v === null || v === false) return;
                if (k === 'text') n.textContent = v;
                else if (k === 'html') n.innerHTML = v;
                else if (k === 'class') n.className = v;
                else if (k === 'style') n.style.cssText = v;
                else if (k.indexOf('on') === 0 && typeof v === 'function') n.addEventListener(k.slice(2), v);
                else n.setAttribute(k, v === true ? '' : v);
            });
        }
        (hijos || []).forEach(function (h) {
            if (h === null || h === undefined || h === false) return;
            n.appendChild(typeof h === 'string' ? document.createTextNode(h) : h);
        });
        return n;
    }
    function icono(c) { return el('i', { class: 'fas ' + c, 'aria-hidden': 'true' }); }
    function iniciales(nombre) {
        const p = String(nombre || '?').trim().split(/\s+/);
        return ((p[0] || '?')[0] + (p.length > 1 ? p[1][0] : '')).toUpperCase();
    }
    function colorDe(id) {
        const paleta = ['#0891b2', '#2563eb', '#7c3aed', '#059669', '#d97706', '#db2777', '#4f46e5', '#0d9488', '#ea580c', '#9333ea'];
        return paleta[Math.abs(Number(id) || 0) % paleta.length];
    }
    function hoyISO() {
        const d = new Date();
        return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
    }
    function sumarDias(iso, n) {
        const p = String(iso).split('-').map(Number);
        const d = new Date(p[0], p[1] - 1, p[2] + n);
        return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
    }
    function fechaBonita(iso) {
        const dias = ['domingo', 'lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábado'];
        const meses = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'setiembre', 'octubre', 'noviembre', 'diciembre'];
        const p = String(iso).split('-').map(Number);
        if (p.length !== 3 || !p[0]) return String(iso || '');
        const d = new Date(p[0], p[1] - 1, p[2]);
        return dias[d.getDay()] + ' ' + p[2] + ' de ' + meses[p[1] - 1];
    }
    function minutosTexto(m) {
        m = Number(m || 0);
        if (m <= 0) return '—';
        if (m < 60) return m + ' min';
        const h = Math.floor(m / 60), r = m % 60;
        return r ? h + ' h ' + r + ' min' : h + ' h';
    }
    function horaCorta(fh) {
        if (!fh) return '—';
        const m = String(fh).match(/(\d{2}:\d{2})/);
        return m ? m[1] : String(fh);
    }
    async function pedir(url, opciones) {
        const r = await fetch(url, Object.assign(
            { credentials: 'same-origin', headers: { 'Content-Type': 'application/json' } }, opciones || {}));
        let datos = null;
        try { datos = await r.json(); } catch (e) { datos = null; }
        if (!r.ok || !datos || datos.success === false) {
            const msg = (datos && (datos.error || datos.message)) || ('Error del servidor (' + r.status + ')');
            const err = new Error(msg);
            err.status = r.status;
            throw err;
        }
        return datos;
    }

    // ------------------------------------------------------------- módulo
    const A = {
        listo: false,
        vista: 'dia',
        fecha: hoyISO(),
        area: '',
        catalogo: null,
        dia: null,
        permisos: [],
        filtroTexto: '',
        filtroEstado: 'todos',
        filtroPermiso: 'SOLICITADO',
        kioscos: [],
        pines: [],
        areaPin: '',
        abierto: null,
        cargando: false,

        iniciar: function () {
            if (this.listo) return;
            const raiz = document.getElementById('as-app');
            if (!raiz) return;
            this.listo = true;
            if (!document.getElementById('as-estilos')) {
                document.head.appendChild(el('style', { id: 'as-estilos', text: CSS }));
            }
            this.construir(raiz);
            this.arrancar();
        },

        // ---------------------------------------------------------- estructura
        construir: function (raiz) {
            const self = this;
            raiz.innerHTML = '';

            this.tabDia = el('button', { type: 'button', class: 'as-tab as-activo', onclick: () => self.cambiarVista('dia') },
                [icono('fa-user-clock'), 'Día']);
            this.tabPermisos = el('button', { type: 'button', class: 'as-tab', onclick: () => self.cambiarVista('permisos') },
                [icono('fa-file-signature'), 'Permisos']);
            this.tabExtras = el('button', { type: 'button', class: 'as-tab', onclick: () => self.cambiarVista('extras') },
                [icono('fa-hourglass-half'), 'Sobretiempo']);
            this.tabQuiosco = el('button', { type: 'button', class: 'as-tab', onclick: () => self.cambiarVista('quiosco') },
                [icono('fa-id-card'), 'Quiosco y PIN']);
            this.btnRefrescar = el('button', { type: 'button', class: 'as-ico', title: 'Actualizar', onclick: () => self.recargar() },
                [icono('fa-sync-alt')]);

            const cab = el('div', { class: 'as-cab' }, [
                el('div', { class: 'as-cab-tit' }, [
                    el('div', { class: 'as-logo' }, [icono('fa-fingerprint')]),
                    el('div', {}, [
                        el('h2', { text: 'Control de Asistencia' }),
                        el('p', { text: 'Lo que marcó cada trabajador: hora, lugar y evidencia' })
                    ])
                ]),
                el('div', { class: 'as-tabs' }, [this.tabDia, this.tabPermisos, this.tabExtras, this.tabQuiosco]),
                this.btnRefrescar
            ]);

            this.selArea = el('select', { class: 'as-sel', onchange: function () { self.area = this.value; self.recargar(); } });
            this.inpFecha = el('input', {
                type: 'date', class: 'as-fecha', value: this.fecha,
                onchange: function () { self.fecha = this.value || hoyISO(); self.recargar(); }
            });
            this.inpBuscar = el('input', {
                type: 'search', placeholder: 'Buscar por nombre o DNI…',
                oninput: function () { self.filtroTexto = this.value.trim().toLowerCase(); self.pintar(); }
            });
            this.txtFecha = el('span', { style: 'font-size:.78rem;color:#64748b' });

            this.barra = el('div', { class: 'as-barra' }, [
                el('div', { class: 'as-campo' }, [
                    el('label', { text: 'Fecha' }),
                    el('div', { style: 'display:flex;gap:6px;align-items:center' }, [
                        el('button', {
                            type: 'button', class: 'as-ico', title: 'Día anterior',
                            onclick: () => { self.fecha = sumarDias(self.fecha, -1); self.inpFecha.value = self.fecha; self.recargar(); }
                        }, [icono('fa-chevron-left')]),
                        this.inpFecha,
                        el('button', {
                            type: 'button', class: 'as-ico', title: 'Día siguiente',
                            onclick: () => { self.fecha = sumarDias(self.fecha, 1); self.inpFecha.value = self.fecha; self.recargar(); }
                        }, [icono('fa-chevron-right')]),
                        el('button', {
                            type: 'button', class: 'as-b as-chico',
                            onclick: () => { self.fecha = hoyISO(); self.inpFecha.value = self.fecha; self.recargar(); }
                        }, ['Hoy'])
                    ])
                ]),
                el('div', { class: 'as-campo' }, [el('label', { text: 'Área' }), this.selArea]),
                this.campoBuscar = el('div', { class: 'as-campo as-crece' }, [
                    el('label', { text: 'Buscar' }),
                    el('div', { class: 'as-buscar' }, [icono('fa-search'), this.inpBuscar])
                ]),
                el('div', { class: 'as-campo' }, [el('label', { text: 'Día' }), this.txtFecha])
            ]);

            this.stats = el('div', { class: 'as-stats' });
            this.cuerpo = el('div', { class: 'as-caja' });
            // La franja de pendientes vive arriba de todo y arranca oculta.
            this.pend = el('div', { class: 'as-pend', style: 'display:none' });

            raiz.appendChild(el('div', { class: 'as-wrap' }, [cab, this.pend, this.barra, this.stats, this.cuerpo]));
        },

        puedeGestionar: function () {
            if (this.catalogo && typeof this.catalogo.puede_gestionar === 'boolean') {
                return this.catalogo.puede_gestionar;
            }
            if (typeof window.tienePermiso === 'function') {
                return !!window.tienePermiso('asistencia_control.gestionar');
            }
            return false;
        },

        arrancar: async function () {
            this.cuerpo.innerHTML = '';
            this.cuerpo.appendChild(el('div', { class: 'as-cargando' }, [icono('fa-circle-notch'), 'Cargando…']));
            try {
                this.catalogo = await pedir('/api/asistencia/catalogo');
            } catch (e) {
                this.cuerpo.innerHTML = '';
                this.cuerpo.appendChild(this.vacio('fa-triangle-exclamation', 'No se pudo cargar', e.message));
                return;
            }
            const areas = this.catalogo.areas || [];
            this.selArea.innerHTML = '';
            this.selArea.appendChild(el('option', { value: '', text: 'Todas (solo quienes marcaron)' }));
            areas.forEach(function (a) {
                this.selArea.appendChild(el('option', { value: a.clave, text: a.nombre }));
            }, this);
            if (areas.length) {
                this.area = areas[0].clave;
                this.selArea.value = this.area;
            }
            this.recargar();
            // Y a partir de aqui, solo: cada minuto, sin que nadie pulse nada.
            this.pendientes();
            const self = this;
            if (this.latido) clearInterval(this.latido);
            this.latido = setInterval(function () { self.pendientes(); }, 60000);
        },

        // ------------------------------------------------- lo pendiente
        // Esto cierra el circuito que quedaba abierto: el trabajador pedia su
        // permiso desde el celular de la caseta y nadie le avisaba a Recursos
        // Humanos, que esta en otra oficina. El permiso dormia en el panel.
        pendientes: async function () {
            // Se pide desde varios lados a la vez; con esto solo viaja una.
            if (this.pidiendoPend) return;
            this.pidiendoPend = true;
            const self = this;
            let d;
            try {
                d = await pedir('/api/asistencia/pendientes?area=' +
                    encodeURIComponent(this.area || ''));
            } catch (e) {
                return;        // si falla, no se estorba: es un aviso, no el dato
            } finally {
                this.pidiendoPend = false;
            }
            this.marcarPendientes(d.permisos || 0);
            this.marcarExtras(d.sobretiempo || 0);

            if (!d.permisos) {
                this.pend.style.display = 'none';
                return;
            }
            const v = d.permiso_mas_viejo || {};
            const hijos = [
                icono('fa-bell'),
                el('div', {}, [
                    el('div', {}, [
                        el('b', { text: String(d.permisos) }),
                        document.createTextNode(d.permisos === 1
                            ? ' trabajador esta esperando tu respuesta a un permiso.'
                            : ' trabajadores estan esperando tu respuesta a un permiso.')
                    ]),
                    el('div', { style: 'font-size:.75rem;opacity:.85;margin-top:2px' }, [
                        document.createTextNode(v.nombre
                            ? ('El mas antiguo: ' + v.nombre + ', ' + (v.nombre_tipo || '') +
                               (v.desde ? ' del ' + v.desde : '') +
                               (v.texto_espera ? ' — lleva ' + v.texto_espera + ' esperando' : ''))
                            : '')
                    ])
                ]),
                el('button', {
                    type: 'button', class: 'as-pend-ir',
                    onclick: () => self.cambiarVista('permisos')
                }, ['Resolverlos ahora'])
            ];
            this.pend.innerHTML = '';
            hijos.forEach(function (h) { self.pend.appendChild(h); });
            this.pend.style.display = '';
        },

        cambiarVista: function (v) {
            this.vista = v;
            this.tabDia.classList.toggle('as-activo', v === 'dia');
            this.tabPermisos.classList.toggle('as-activo', v === 'permisos');
            this.tabExtras.classList.toggle('as-activo', v === 'extras');
            this.tabQuiosco.classList.toggle('as-activo', v === 'quiosco');
            this.barra.style.display = (v === 'dia' || v === 'extras') ? '' : 'none';
            this.campoBuscar.style.display = (v === 'dia') ? '' : 'none';
            this.stats.style.display = (v === 'dia') ? '' : 'none';
            this.recargar();
        },

        recargar: function () {
            this.pendientes();
            if (this.vista === 'extras') this.cargarDeudas();
            if (this.vista === 'permisos') return this.cargarPermisos();
            if (this.vista === 'quiosco') return this.cargarQuiosco();
            return this.cargarDia();
        },

        // ---------------------------------------------------------- datos
        cargarDia: async function () {
            const self = this;
            this.cargando = true;
            this.btnRefrescar.classList.add('as-girando');
            this.cuerpo.innerHTML = '';
            this.cuerpo.appendChild(el('div', { class: 'as-cargando' }, [icono('fa-circle-notch'), 'Cargando el día…']));
            try {
                this.dia = await pedir('/api/asistencia/dia?fecha=' + encodeURIComponent(this.fecha) +
                    '&area=' + encodeURIComponent(this.area || ''));
            } catch (e) {
                this.dia = null;
                this.cuerpo.innerHTML = '';
                this.cuerpo.appendChild(this.vacio('fa-triangle-exclamation', 'No se pudo cargar el día', e.message));
                this.stats.innerHTML = '';
                return;
            } finally {
                self.cargando = false;
                self.btnRefrescar.classList.remove('as-girando');
            }
            this.txtFecha.textContent = fechaBonita(this.dia.fecha) + (this.dia.feriado ? ' · feriado' : '');
            this.pendientes();   // un solo origen para el contador
            this.pintar();
        },

        cargarPermisos: async function () {
            this.cargando = true;
            this.btnRefrescar.classList.add('as-girando');
            this.cuerpo.innerHTML = '';
            this.cuerpo.appendChild(el('div', { class: 'as-cargando' }, [icono('fa-circle-notch'), 'Cargando permisos…']));
            try {
                const r = await pedir('/api/asistencia/permisos?estado=' +
                    encodeURIComponent(this.filtroPermiso) +
                    '&area=' + encodeURIComponent(this.area || ''));
                this.permisos = r.permisos || [];
            } catch (e) {
                this.permisos = [];
                this.cuerpo.innerHTML = '';
                this.cuerpo.appendChild(this.vacio('fa-triangle-exclamation', 'No se pudieron cargar', e.message));
                return;
            } finally {
                this.cargando = false;
                this.btnRefrescar.classList.remove('as-girando');
            }
            this.pendientes();   // y aqui tampoco: el filtro de pantalla no es el total
            this.pintar();
        },

        marcarPendientes: function (n) {
            this.rotular(this.tabPermisos, 'fa-file-signature', 'Permisos', n);
        },

        marcarExtras: function (n) {
            this.rotular(this.tabExtras, 'fa-hourglass-half', 'Sobretiempo', n);
        },

        // El contador va dentro de la pestaña, con el <b> que ya usaba el
        // resto de la pantalla. Reconstruirla entera es lo mas simple: asi
        // no quedan dos numeros pegados, uno de ellos viejo.
        rotular: function (tab, ico, texto, n) {
            if (!tab) return;
            tab.innerHTML = '';
            tab.appendChild(icono(ico));
            tab.appendChild(document.createTextNode(texto));
            if (n > 0) {
                tab.appendChild(el('b', {
                    text: (n > 99 ? '99+' : String(n)),
                    title: n + ' por resolver'
                }));
            }
        },

        // ---------------------------------------------------------- pintado
        pintar: function () {
            if (this.vista === 'permisos') return this.pintarPermisos();
            if (this.vista === 'extras') return this.pintarExtras();
            if (this.vista === 'quiosco') return this.pintarQuiosco();
            return this.pintarDia();
        },

        filas: function () {
            const t = this.filtroTexto;
            let filas = ((this.dia && this.dia.empleados) || []).slice();
            if (t) {
                filas = filas.filter(function (f) {
                    return String(f.nombre || '').toLowerCase().indexOf(t) >= 0 ||
                        String(f.dni || '').indexOf(t) >= 0;
                });
            }
            if (this.filtroEstado === 'sin_marcar') filas = filas.filter(function (f) { return f.sin_marcar; });
            else if (this.filtroEstado === 'por_revisar') filas = filas.filter(function (f) { return f.jornada && f.jornada.requiere_revision; });
            else if (this.filtroEstado === 'tardanza') filas = filas.filter(function (f) { return f.jornada && f.jornada.minutos_tardanza; });
            else if (this.filtroEstado === 'marcaron') filas = filas.filter(function (f) { return !f.sin_marcar; });
            else if (this.filtroEstado === 'en_planilla') filas = filas.filter(function (f) { return f.en_planilla && f.en_planilla.estado; });
            return filas;
        },

        pintarDia: function () {
            const self = this;
            const r = (this.dia && this.dia.resumen) || {};
            const tarjetas = [
                ['todos', r.total || 0, 'EN EL ÁREA', '#0f172a'],
                ['marcaron', r.marcaron || 0, 'MARCARON', '#16a34a'],
                ['sin_marcar', r.sin_marcar || 0, 'NO MARCÓ', '#dc2626'],
                ['por_revisar', r.por_revisar || 0, 'POR REVISAR', '#b45309'],
                ['tardanza', r.con_tardanza || 0, 'CON TARDANZA', '#d97706'],
                ['en_planilla', r.en_planilla || 0, 'EN PLANILLA', '#0891b2']
            ];
            this.stats.innerHTML = '';
            tarjetas.forEach(function (t) {
                self.stats.appendChild(el('div', {
                    class: 'as-stat' + (self.filtroEstado === t[0] ? ' as-activo' : ''),
                    onclick: function () { self.filtroEstado = t[0]; self.pintarDia(); }
                }, [
                    el('b', { text: String(t[1]), style: 'color:' + t[3] }),
                    el('span', { text: t[2] })
                ]));
            });

            const filas = this.filas();
            this.cuerpo.innerHTML = '';
            if (!filas.length) {
                this.cuerpo.appendChild(this.vacio('fa-user-slash', 'No hay nadie que mostrar',
                    this.area ? 'Prueba con otra fecha, otra área o quita el filtro de arriba.'
                        : 'Elige un área para ver a toda su gente, incluida la que no marcó.'));
                return;
            }

            const cuerpoTabla = el('tbody');
            filas.forEach(function (f) { self.filaEmpleado(cuerpoTabla, f); });

            this.cuerpo.appendChild(el('table', { class: 'as-tabla' }, [
                el('thead', {}, [el('tr', {}, [
                    el('th', { text: 'Trabajador' }),
                    el('th', { text: 'Horario' }),
                    el('th', { text: 'Entrada' }),
                    el('th', { text: 'Refrigerio' }),
                    el('th', { text: 'Salida' }),
                    el('th', { text: 'Trabajado' }),
                    el('th', { text: 'Tardanza' }),
                    el('th', { text: 'Sobretiempo' }),
                    el('th', { text: 'Saldo' }),
                    el('th', { text: 'Sugerida' }),
                    el('th', { text: 'En planilla' }),
                    el('th', { text: '' })
                ])]),
                cuerpoTabla
            ]));
        },

        filaEmpleado: function (tbody, f) {
            const self = this;
            const j = f.jornada || {};
            const abierto = this.abierto === f.id_empleado;
            const pendientes = (f.permisos || []).filter(function (p) { return p.estado === 'SOLICITADO'; }).length;
            const marcasVivas = (f.marcaciones || []).filter(function (m) { return !m.anulada; });
            const salRef = marcasVivas.find(function (m) { return m.tipo === 'SAL_REFRIG'; });
            const retRef = marcasVivas.find(function (m) { return m.tipo === 'RET_REFRIG'; });
            const refMin = j.minutos_refrigerio || 0;
            const reglasCat = (this.catalogo && this.catalogo.reglas) || {};
            const refProg = (f.horario && f.horario.refrigerio_min) || reglasCat.refrigerio_min || 60;
            const refTol = (reglasCat.tolerancia_refrigerio_min !== undefined) ? reglasCat.tolerancia_refrigerio_min : 10;
            const refExcedido = (salRef && retRef && refProg && refMin > refProg + refTol);
            const refExcesoMin = refExcedido ? (refMin - refProg) : 0;

            let celdaRef;
            if (salRef && retRef) {
                celdaRef = el('td', {
                    class: 'as-num' + (refExcedido ? ' as-mal' : ''),
                    title: refExcedido
                        ? ('Refrigerio excedido en ' + minutosTexto(refExcesoMin) + ' (se suma a tardanza)')
                        : 'Refrigerio dentro del tiempo permitido'
                }, [
                    el('div', { text: minutosTexto(refMin) }),
                    el('div', {
                        style: 'font-size:.70rem;color:' + (refExcedido ? '#dc2626' : '#94a3b8'),
                        text: (salRef.hora || '') + ' – ' + (retRef.hora || '')
                    })
                ]);
            } else if (salRef) {
                celdaRef = el('td', {
                    class: 'as-num',
                    title: 'Salió a refrigerio y todavía no marca su retorno'
                }, [
                    el('div', { style: 'font-size:.78rem;color:#d97706;font-weight:600', text: (salRef.hora || '') + ' – …' })
                ]);
            } else {
                celdaRef = el('td', { class: 'as-num', text: '—' });
            }

            const celdaHorario = (f.horario && f.horario.ingreso)
                ? el('td', { class: 'as-num', style: 'font-size:.78rem;color:#64748b' }, [
                    el('div', { text: f.horario.ingreso + ' – ' + (f.horario.salida || '?') }),
                    f.horario.refrigerio ? el('div', {
                        style: 'font-size:.69rem;color:#94a3b8',
                        text: 'Ref. ' + f.horario.refrigerio
                    }) : null
                ])
                : el('td', { class: 'as-num', style: 'font-size:.78rem;color:#64748b' }, [
                    el('span', { class: 'as-alerta', title: 'La ficha del empleado no tiene horario: sin eso no se puede calcular tardanza ni sobretiempo', text: 'sin horario' })
                ]);

            const tr = el('tr', {
                class: 'as-emp' + (abierto ? ' as-abierto' : '') + (f.sin_marcar ? ' as-sin' : ''),
                onclick: function () {
                    self.abierto = abierto ? null : f.id_empleado;
                    self.pintarDia();
                }
            }, [
                el('td', {}, [el('div', { class: 'as-nom' }, [
                    el('div', { class: 'as-av', style: 'background:' + colorDe(f.id_empleado), text: iniciales(f.nombre) }),
                    el('div', { class: 'as-nom-t' }, [
                        el('b', { text: f.nombre || ('ID ' + f.id_empleado) }),
                        el('span', { text: (f.cargo || '') + (f.dni ? ' · ' + f.dni : '') })
                    ]),
                    pendientes ? el('span', {
                        class: 'as-etq', style: 'background:#fef3c7;color:#92400e',
                        title: 'Tiene permiso por resolver',
                        text: pendientes + (pendientes === 1 ? ' permiso' : ' permisos')
                    }) : null
                ])]),
                celdaHorario,
                el('td', { class: 'as-num' }, [j.entrada || '—']),
                celdaRef,
                el('td', { class: 'as-num' }, [j.salida || '—']),
                el('td', { class: 'as-num', text: minutosTexto(j.minutos_trabajados) }),
                el('td', { class: 'as-num' + (j.minutos_tardanza ? ' as-mal' : ''), text: minutosTexto(j.minutos_tardanza) }),
                el('td', { class: 'as-num' + (j.minutos_sobretiempo ? ' as-bien' : ''), text: minutosTexto(j.minutos_sobretiempo) }),
                el('td', {
                    class: 'as-num' + ((f.saldo_minutos || 0) < 0 ? ' as-mal' : ''),
                    style: (f.saldo_minutos || 0) < 0 ? 'font-size:.78rem' : 'font-size:.78rem;color:#64748b',
                    text: f.saldo_minutos ? f.saldo_texto : '—'
                }),
                el('td', {}, [this.letraSugerida(f)]),
                el('td', {}, [this.letraPlanilla(f)]),
                el('td', { style: 'text-align:right;white-space:nowrap' }, [
                    j.requiere_revision ? el('span', {
                        class: 'as-etq', style: 'background:#fef3c7;color:#92400e;margin-right:6px',
                        title: j.motivo_revision || 'Requiere revisión', text: 'revisar'
                    }) : null,
                    icono(abierto ? 'fa-chevron-up' : 'fa-chevron-down')
                ])
            ]);
            tbody.appendChild(tr);
            if (abierto) tbody.appendChild(el('tr', { class: 'as-det' }, [el('td', { colspan: 12 }, [this.detalle(f)])]));
        },

        letraSugerida: function (f) {
            const j = f.jornada || {};
            const letra = j.estado_final || j.estado_sugerido;
            if (!letra) return el('span', { class: 'as-letra as-letra-no', title: 'Sin letra: nadie la ha puesto', text: '—' });
            const confirmada = !!j.estado_final;
            return el('span', {
                class: 'as-letra ' + (confirmada ? 'as-letra-ok' : 'as-letra-sug'),
                title: (confirmada ? 'Confirmada: ' : 'Sugerida por el sistema: ') + this.nombreLetra(letra),
                text: letra
            });
        },

        letraPlanilla: function (f) {
            const p = f.en_planilla;
            if (!p || !p.estado) {
                return el('span', { class: 'as-letra as-letra-no', title: 'Todavía no está en la planilla', text: '—' });
            }
            const pas = parseFloat(p.pasajes) || 0;
            const via = parseFloat(p.viaticos) || 0;
            const nodos = [el('span', {
                class: 'as-letra as-letra-ok',
                title: 'En la planilla: ' + this.nombreLetra(p.estado), text: p.estado
            })];
            if (pas > 0 || via > 0) {
                const det = [];
                if (pas > 0) det.push('Pas. S/ ' + pas.toFixed(2));
                if (via > 0) det.push('Viát. S/ ' + via.toFixed(2));
                nodos.push(el('div', {
                    style: 'margin-top:3px;font-size:.69rem;font-weight:700;color:#0369a1;white-space:nowrap',
                    title: det.join(' · ') + (p.ruta ? ' — ' + p.ruta : ''),
                    text: 'S/ ' + (pas + via).toFixed(2)
                }));
            }
            return el('div', { style: 'display:flex;flex-direction:column;align-items:center' }, nodos);
        },

        nombreLetra: function (codigo) {
            const lista = (this.catalogo && this.catalogo.letras) || [];
            for (let i = 0; i < lista.length; i++) if (lista[i].codigo === codigo) return lista[i].nombre;
            return codigo;
        },

        // ---------------------------------------------------------- detalle
        detalle: function (f) {
            const self = this;
            const j = f.jornada || {};
            const partes = [];

            if (j.motivo_revision) {
                partes.push(el('div', { class: 'as-nota', style: 'border-left-color:#d97706' },
                    [icono('fa-circle-exclamation'), ' ' + j.motivo_revision]));
            }
            if (f.sin_marcar) {
                partes.push(el('div', { class: 'as-nota' }, [
                    icono('fa-circle-info'),
                    ' No marcó nada este día. El sistema NO le pone falta: si corresponde una letra, ponla tú con ' +
                    '"Confirmar letra", y si marcó y el celular no pudo enviarlo, usa "Marcar por él".'
                ]));
            }

            const marcas = (f.marcaciones || []);
            if (marcas.length) {
                partes.push(el('p', { class: 'as-det-tit', text: 'Marcaciones del día' }));
                const linea = el('div', { class: 'as-linea' });
                marcas.forEach(function (m) { linea.appendChild(self.tarjetaMarcacion(m, f)); });
                partes.push(linea);
            }

            if ((f.permisos || []).length) {
                partes.push(el('p', { class: 'as-det-tit', text: 'Permisos de este día' }));
                const linea = el('div', { class: 'as-linea' });
                (f.permisos || []).forEach(function (p) { linea.appendChild(self.tarjetaPermiso(p, true)); });
                partes.push(linea);
            }

            if (f.en_planilla && ((parseFloat(f.en_planilla.pasajes) || 0) > 0 || (parseFloat(f.en_planilla.viaticos) || 0) > 0 || f.en_planilla.ruta)) {
                const pas = parseFloat(f.en_planilla.pasajes) || 0;
                const via = parseFloat(f.en_planilla.viaticos) || 0;
                const rutaTxt = f.en_planilla.ruta ? (' · Motivo/Ruta: ' + f.en_planilla.ruta) : '';
                partes.push(el('div', { class: 'as-nota', style: 'border-left-color:#0891b2;background:#f0f9ff;color:#0c4a6e' }, [
                    icono('fa-wallet'),
                    ' Gastos registrados en planilla: Pasajes S/ ' + pas.toFixed(2) + ' · Viáticos S/ ' + via.toFixed(2) + rutaTxt
                ]));
            }

            if (this.puedeGestionar()) {
                partes.push(el('div', { class: 'as-acc' }, [
                    el('button', { type: 'button', class: 'as-b as-prim', onclick: function (ev) { ev.stopPropagation(); self.modalLetra(f); } },
                        [icono('fa-stamp'), 'Confirmar letra']),
                    el('button', { type: 'button', class: 'as-b', onclick: function (ev) { ev.stopPropagation(); self.modalTercero(f); } },
                        [icono('fa-user-pen'), 'Marcar por él']),
                    el('button', { type: 'button', class: 'as-b', style: 'border-color:#0891b2;color:#0369a1;background:#f0f9ff', onclick: function (ev) { ev.stopPropagation(); self.modalGastos(f); } },
                        [icono('fa-wallet'), 'Pasajes / Viáticos']),
                ]));
            }

            const caja = el('div', { class: 'as-det-caja', onclick: function (ev) { ev.stopPropagation(); } }, partes);
            return caja;
        },

        tarjetaMarcacion: function (m, f) {
            const self = this;
            const avisos = el('div', { class: 'as-avisos' });
            (m.avisos || m.banderas || []).forEach(function (a) {
                avisos.appendChild(el('span', { class: 'as-aviso', text: a }));
            });
            if (m.firma_ok === true) avisos.appendChild(el('span', { class: 'as-aviso as-aviso-gris', text: 'huella comprobada' }));
            if (m.dentro_zona === true) avisos.appendChild(el('span', { class: 'as-aviso as-aviso-gris', text: 'en zona' }));

            const detalles = [];
            detalles.push(METODOS_NOMBRE[m.metodo] || m.metodo || '');
            if (m.distancia_m !== null && m.distancia_m !== undefined) detalles.push('a ' + m.distancia_m + ' m de la zona');
            if (m.precision_m) detalles.push('precisión ' + Math.round(m.precision_m) + ' m');
            if (m.registrado_por && m.metodo !== 'KIOSCO') detalles.push('la registró otra persona');

            const hijos = [
                el('div', { class: 'as-marca-cab' }, [
                    icono(TIPOS_ICONO[m.tipo] || 'fa-clock'),
                    el('b', { text: TIPOS_NOMBRE[m.tipo] || m.tipo }),
                    el('em', { text: m.hora || horaCorta(m.fecha_hora) })
                ]),
                el('div', { class: 'as-marca-d', text: detalles.filter(Boolean).join(' · ') })
            ];
            if (m.nota) hijos.push(el('div', { class: 'as-marca-d', style: 'color:#334155', text: '“' + m.nota + '”' }));
            hijos.push(avisos);
            if (m.selfie) {
                const urlFoto = m.selfie_url || ('/api/asistencia/selfie/' + String(m.selfie).replace(/^\/?uploads\/asistencia\//, ''));
                hijos.push(el('img', {
                    class: 'as-selfie', src: urlFoto, alt: 'Foto de la marcación', loading: 'lazy',
                    onclick: function (ev) { ev.stopPropagation(); self.modalImagen(urlFoto); }
                }));
            }
            if (m.lat && m.lon) {
                hijos.push(el('div', { style: 'margin-top:7px' }, [
                    el('a', {
                        class: 'as-b as-chico', target: '_blank', rel: 'noopener',
                        href: 'https://www.google.com/maps?q=' + m.lat + ',' + m.lon
                    }, [icono('fa-location-dot'), 'Ver dónde marcó'])
                ]));
            }
            if (!m.anulada) {
                if (this.puedeGestionar()) {
                    hijos.push(el('div', { style: 'margin-top:7px' }, [
                        el('button', {
                            type: 'button', class: 'as-b as-chico as-peligro',
                            onclick: function (ev) { ev.stopPropagation(); self.modalAnular(m, f); }
                        }, [icono('fa-ban'), 'Anular'])
                    ]));
                }
            } else {
                hijos.push(el('div', {
                    class: 'as-marca-d', style: 'color:#dc2626',
                    text: 'Anulada' + (m.anulada_motivo ? ': ' + m.anulada_motivo : '')
                }));
            }

            return el('div', { class: 'as-marca' + (m.anulada ? ' as-anulada' : '') }, hijos);
        },

        // ---------------------------------------------------------- permisos
        pintarPermisos: function () {
            const self = this;
            this.cuerpo.innerHTML = '';
            const filtros = el('div', { class: 'as-barra', style: 'border:none;border-bottom:1px solid #eef2f7;border-radius:0' }, [
                el('div', { class: 'as-campo' }, [
                    el('label', { text: 'Mostrar' }),
                    (function () {
                        const s = el('select', {
                            class: 'as-sel',
                            onchange: function () { self.filtroPermiso = this.value; self.cargarPermisos(); }
                        });
                        [['SOLICITADO', 'Por resolver'], ['APROBADO', 'Aprobados'],
                            ['RECHAZADO', 'Rechazados'], ['TODOS', 'Todos']].forEach(function (o) {
                                s.appendChild(el('option', { value: o[0], text: o[1] }));
                            });
                        s.value = self.filtroPermiso;
                        return s;
                    })()
                ])
            ]);
            this.cuerpo.appendChild(filtros);

            if (!this.permisos.length) {
                this.cuerpo.appendChild(this.vacio('fa-circle-check', 'No hay permisos por resolver',
                    'Cuando un trabajador pida salir antes o entrar después desde la app, aparecerá aquí con su saldo de horas.'));
                return;
            }
            const grid = el('div', { class: 'as-tarjetas' });
            this.permisos.forEach(function (p) { grid.appendChild(self.tarjetaPermiso(p, false)); });
            this.cuerpo.appendChild(grid);
        },

        tarjetaPermiso: function (p, compacta) {
            const self = this;
            const pendiente = p.estado === 'SOLICITADO';
            const op = p.opciones || {};
            const hijos = [];

            if (!compacta) {
                hijos.push(el('div', { class: 'as-tarjeta-cab' }, [
                    el('div', { class: 'as-av', style: 'background:' + colorDe(p.id_empleado), text: iniciales(p.nombre) }),
                    el('div', { class: 'as-nom-t' }, [
                        el('b', { text: p.nombre || ('ID ' + p.id_empleado) }),
                        el('span', { text: (p.cargo || '') + (p.area ? ' · ' + p.area : '') })
                    ]),
                    el('span', { class: 'as-etq', style: self.colorEstado(p.estado), text: p.estado })
                ]));
            } else {
                hijos.push(el('div', { class: 'as-marca-cab' }, [
                    icono('fa-file-signature'),
                    el('b', { text: (p.tipo || '').replace(/_/g, ' ') }),
                    el('span', { class: 'as-etq', style: self.colorEstado(p.estado) + ';margin-left:auto', text: p.estado })
                ]));
            }

            hijos.push(el('div', { class: 'as-datos' }, [
                el('div', { class: 'as-dato' }, [el('em', { text: 'Desde' }), el('span', { text: horaCorta(p.desde) })]),
                el('div', { class: 'as-dato' }, [el('em', { text: 'Hasta' }), el('span', { text: horaCorta(p.hasta) })]),
                el('div', { class: 'as-dato' }, [el('em', { text: 'Pide' }), el('span', { text: minutosTexto(p.minutos) })]),
                el('div', { class: 'as-dato' }, compacta
                    ? [el('em', { text: 'Compensado' }), el('span', { text: minutosTexto(p.minutos_compensados) })]
                    : [el('em', { text: 'Su saldo' }), el('span', { text: p.saldo_texto || minutosTexto(p.saldo_minutos) })])
            ]));

            if (p.debe_minutos) {
                hijos.push(el('div', { style: 'padding:0 2px 2px' }, [
                    el('span', {
                        class: 'as-debe' + (p.deuda_vencida ? ' as-tarde' : ''),
                        title: p.deuda_vence_el ? ('Vence el ' + p.deuda_vence_el) : ''
                    }, [icono('fa-hand-holding-dollar'),
                        'Ya debe ' + (p.debe_texto || minutosTexto(p.debe_minutos)) +
                        (p.deuda_vencida ? ' · fuera de plazo' : '')])
                ]));
            }
            if (p.motivo) hijos.push(el('div', { class: 'as-nota', text: '“' + p.motivo + '”' }));
            if (p.minutos_compensados) {
                hijos.push(el('div', { class: 'as-nota', style: 'border-left-color:#16a34a' },
                    ['Se le compensaron ' + minutosTexto(p.minutos_compensados) +
                    (p.estado_planilla ? ' · letra ' + p.estado_planilla : '')]));
            }
            if (p.respuesta && !pendiente) hijos.push(el('div', { class: 'as-nota', text: p.respuesta }));

            if (pendiente && !compacta) {
                if (op.mensaje) hijos.push(el('div', { class: 'as-nota', style: 'border-left-color:#0891b2', text: op.mensaje }));
                if (op.mensaje_deuda) hijos.push(el('div', { class: 'as-nota', style: 'border-left-color:#dc2626', text: op.mensaje_deuda }));
                if (this.puedeGestionar()) {
                    const acc = el('div', { class: 'as-acc' });
                    // Cuatro maneras de aprobar, que no son lo mismo: con su
                    // saldo, a cuenta (queda debiendo), con descuento, o
                    // regalado. Antes solo existian la primera y la ultima.
                    if (op.puede_compensar) {
                        acc.appendChild(el('button', {
                            type: 'button', class: 'as-b as-ok',
                            onclick: function () { self.resolver(p, true, 'compensar'); }
                        }, [icono('fa-right-left'), 'Compensar ' + minutosTexto(op.minutos_compensables) + ' y aprobar']));
                    }
                    if (op.puede_deber) {
                        acc.appendChild(el('button', {
                            type: 'button', class: 'as-b as-prim',
                            title: 'Se va igual, pero queda debiendo ese tiempo y lo repone con horas extras',
                            onclick: function () { self.resolver(p, true, 'deber'); }
                        }, [icono('fa-hand-holding-dollar'),
                            'A cuenta: queda debiendo ' + minutosTexto(op.minutos_a_deber)]));
                    }
                    if (op.minutos_a_rrhh > 0) {
                        acc.appendChild(el('button', {
                            type: 'button', class: 'as-b',
                            title: 'Se aprueba, pero ese tiempo se le descuenta de la planilla',
                            onclick: function () { self.resolver(p, true, 'sin_goce'); }
                        }, [icono('fa-scissors'),
                            'Sin goce: descontar ' + minutosTexto(op.minutos_a_rrhh)]));
                    }
                    acc.appendChild(el('button', {
                        type: 'button', class: 'as-b as-prim',
                        title: 'Se aprueba y el tiempo corre por cuenta de la empresa',
                        onclick: function () { self.resolver(p, true, 'con_goce'); }
                    }, [icono('fa-check'), 'Con goce']));
                    acc.appendChild(el('button', {
                        type: 'button', class: 'as-b as-peligro',
                        onclick: function () { self.resolver(p, false, 'con_goce'); }
                    }, [icono('fa-xmark'), 'Rechazar']));
                    hijos.push(acc);
                }
            }

            return el('div', {
                class: compacta ? 'as-marca' : ('as-tarjeta' + (pendiente ? ' as-pend' : '')),
                style: compacta ? 'max-width:340px' : ''
            }, hijos);
        },

        colorEstado: function (estado) {
            if (estado === 'APROBADO') return 'background:#dcfce7;color:#166534';
            if (estado === 'RECHAZADO') return 'background:#fee2e2;color:#991b1b';
            if (estado === 'USADO') return 'background:#e0e7ff;color:#3730a3';
            return 'background:#fef3c7;color:#92400e';
        },

        resolver: function (p, aprueba, como) {
            const self = this;
            const op = p.opciones || {};
            // Que va a pasar de verdad, dicho antes de pulsar. Lo que no se
            // explica aqui se descubre en la boleta, que es tarde.
            const QUE = {
                compensar: 'Se le descontarán ' + minutosTexto(op.minutos_compensables || 0) +
                           ' de su saldo de horas.',
                deber: 'Se va igual, pero queda DEBIENDO ' + minutosTexto(op.minutos_a_deber || 0) +
                       '. Las repone quedándose horas de más; si no las repone, en el cierre ' +
                       'se le descuentan.',
                sin_goce: 'Se le descuentan ' + minutosTexto(op.minutos_a_rrhh || 0) +
                          ' de la planilla. La planilla lleva una letra por día, no minutos: ' +
                          'los minutos quedan informados y los aplica quien la corre.',
                con_goce: 'El tiempo corre por cuenta de la empresa: no se le descuenta nada ' +
                          'ni queda debiendo.'
            };
            const campo = el('textarea', {
                class: 'as-txt', rows: 3, style: 'height:auto;padding:8px 10px',
                placeholder: aprueba ? 'Lo que verá el trabajador (opcional)' : 'Por qué se rechaza (lo verá el trabajador)'
            });
            const cuerpo = [
                el('div', { class: 'as-nota' }, [
                    (p.nombre || 'El trabajador') + ' pide ' + minutosTexto(p.minutos) +
                    ' (' + horaCorta(p.desde) + ' a ' + horaCorta(p.hasta) + ').'
                ]),
                aprueba ? el('div', {
                    class: 'as-nota',
                    style: 'border-left-color:' + (como === 'con_goce' ? '#16a34a' : '#dc2626'),
                    text: QUE[como] || ''
                }) : null,
                (aprueba && p.debe_minutos) ? el('div', {
                    class: 'as-nota', style: 'border-left-color:#dc2626',
                    text: 'Ojo: ya debe ' + (p.debe_texto || minutosTexto(p.debe_minutos)) +
                          ' de permisos anteriores.'
                }) : null,
                el('div', {}, [el('label', { text: 'Respuesta' }), campo])
            ].filter(Boolean);
            this.modal(aprueba ? 'Aprobar el permiso' : 'Rechazar el permiso', cuerpo,
                aprueba ? 'Aprobar' : 'Rechazar', aprueba ? 'as-ok' : 'as-peligro',
                async function () {
                    await pedir('/api/asistencia/resolver_permiso', {
                        method: 'POST',
                        body: JSON.stringify({
                            id: p.id, aprueba: aprueba, como: como,
                            respuesta: campo.value.trim()
                        })
                    });
                    self.aviso(aprueba ? 'Permiso aprobado' : 'Permiso rechazado', 'bien');
                    self.cargarPermisos();
                });
        },

        // ---------------------------------------------------------- sobretiempo
        // El banco de horas tiene dos lados y hasta ahora solo se veia uno.
        cargarDeudas: async function () {
            try {
                this.deudas = await pedir('/api/asistencia/deudas?area=' +
                    encodeURIComponent(this.area || ''));
            } catch (e) {
                this.deudas = null;
                return;
            }
            if (this.vista === 'extras') this.pintar();
        },

        // Quien se llevo tiempo y todavia no lo repone. Sale aqui y no en
        // una pantalla aparte porque es la misma cuenta que el sobretiempo:
        // las horas extras que este ratificando ahora mismo pueden ser las
        // que saldan esta deuda.
        pintarDeudas: function () {
            const self = this;
            const d = this.deudas;
            if (!d || !(d.deudores || []).length) return null;
            const caja = el('div', { style: 'padding:14px 16px 0' });
            caja.appendChild(el('div', { class: 'as-nota', style: 'border-left-color:#dc2626' }, [
                el('b', { text: d.total + (d.total === 1 ? ' trabajador debe ' : ' trabajadores deben ') + d.texto }),
                document.createTextNode(d.vencidas
                    ? ('. ' + d.vencidas + ' ya pasó del plazo: o se le cobra o se le condona, ' +
                       'pero decidirlo es parte del cierre.')
                    : '. Lo reponen quedándose horas de más; lo que no repongan, se descuenta en el cierre.')
            ]));
            const gestionar = this.puedeGestionar();
            (d.deudores || []).forEach(function (x) {
                const nodosDeudor = [
                    el('div', { class: 'as-av', style: 'background:' + colorDe(x.id_empleado), text: iniciales(x.nombre) }),
                    el('div', { class: 'as-nom-t' }, [
                        el('b', { text: x.nombre }),
                        el('span', {
                            text: (x.area || '') +
                                  (x.desde ? ' · desde el ' + x.desde : '') +
                                  (x.vence_el ? (x.vencida ? ' · venció el ' + x.vence_el
                                                           : ' · hasta el ' + x.vence_el) : '')
                        })
                    ]),
                    el('span', {
                        class: 'as-debe' + (x.vencida ? ' as-tarde' : ''),
                        text: x.debe_texto
                    })
                ];
                if (gestionar) {
                    nodosDeudor.push(el('div', { class: 'as-acc' }, [
                        el('button', {
                            type: 'button', class: 'as-b as-peligro',
                            title: 'Se le descuenta de la planilla y sale del banco de horas',
                            onclick: function () { self.saldar(x, 'descontar'); }
                        }, [icono('fa-scissors'), 'Descontar']),
                        el('button', {
                            type: 'button', class: 'as-b',
                            title: 'Se le condona: sale del banco y no se le descuenta nada',
                            onclick: function () { self.saldar(x, 'perdonar'); }
                        }, [icono('fa-hand-holding-heart'), 'Condonar'])
                    ]));
                }
                caja.appendChild(el('div', { class: 'as-deudor' }, nodosDeudor));
            });
            return caja;
        },

        saldar: function (x, como) {
            const self = this;
            const campo = el('input', {
                type: 'text', class: 'as-txt',
                placeholder: como === 'descontar' ? 'Referencia para la planilla (opcional)'
                                                  : 'Por qué se le condona'
            });
            this.modal(como === 'descontar' ? 'Descontar la deuda' : 'Condonar la deuda',
                [
                    el('div', { class: 'as-nota' }, [
                        x.nombre + ' debe ' + x.debe_texto +
                        (x.desde ? ', desde el ' + x.desde : '') + '.'
                    ]),
                    el('div', { class: 'as-nota', style: 'border-left-color:#dc2626' }, [
                        como === 'descontar'
                            ? ('Los permisos que la originaron quedan SIN GOCE y la deuda sale ' +
                               'del banco de horas. Ojo: el sistema no calcula plata. La planilla ' +
                               'lleva una letra por día, no minutos: estos ' + x.debe_texto +
                               ' quedan informados aquí y los aplica quien corre la planilla.')
                            : ('La deuda sale del banco de horas y no se le descuenta nada. ' +
                               'Queda la nota de quién lo decidió.')
                    ]),
                    el('div', {}, [el('label', { text: 'Nota' }), campo])
                ],
                como === 'descontar' ? 'Descontar' : 'Condonar',
                como === 'descontar' ? 'as-peligro' : 'as-ok',
                async function () {
                    const r = await pedir('/api/asistencia/saldar_deuda', {
                        method: 'POST',
                        body: JSON.stringify({
                            id_empleado: x.id_empleado, como: como,
                            nota: campo.value.trim()
                        })
                    });
                    self.aviso(r.mensaje || 'Listo', 'bien');
                    self.cargarDeudas();
                    self.pendientes();
                });
        },

        pintarExtras: function () {
            const self = this;
            const lista = (this.dia && this.dia.sobretiempo_pendiente) || [];
            this.cuerpo.innerHTML = '';
            const deudas = this.pintarDeudas();
            if (deudas) this.cuerpo.appendChild(deudas);
            const nota = el('div', { style: 'padding:14px 16px 0' }, [
                el('div', { class: 'as-nota' }, [
                    'El sobretiempo queda PENDIENTE hasta que lo ratifiques. Lo que no ratifiques no desaparece: ' +
                    'queda rechazado y a la vista, porque si hubo trabajo efectivo el tema se conversa con el trabajador.'
                ])
            ]);
            this.cuerpo.appendChild(nota);
            if (!lista.length) {
                this.cuerpo.appendChild(this.vacio('fa-circle-check', 'No hay sobretiempo pendiente de este día',
                    'Cambia la fecha arriba para revisar otro día.'));
                return;
            }
            const gestionar = this.puedeGestionar();
            const grid = el('div', { class: 'as-tarjetas' });
            lista.forEach(function (b) {
                const sub = 'Sobretiempo del ' + fechaBonita(self.fecha)
                    + (b.hora_prog_salida && b.hora_salida
                        ? ' · Salida ' + b.hora_salida + ' (prog. ' + b.hora_prog_salida + ')'
                        : '');

                let bloqueDig = null;
                const d = b.digitacion;
                if (d && d.es_digitador) {
                    const esCrit = d.nivel === 'critico';
                    const esAlert = d.nivel === 'alerta';
                    const bColor = esCrit ? '#dc2626' : (esAlert ? '#d97706' : '#0284c7');
                    const bgColor = esCrit ? '#fef2f2' : (esAlert ? '#fffbeb' : '#f0f9ff');
                    const txtColor = esCrit ? '#991b1b' : (esAlert ? '#92400e' : '#075985');

                    const lineas = [
                        el('div', { style: 'font-weight:700; display:flex; align-items:center; gap:6px; margin-bottom:3px;' }, [
                            icono(esCrit ? 'fa-triangle-exclamation' : 'fa-keyboard'),
                            'Evidencia de Digitación (desde ' + (d.corte_extra || 'salida prog.') + ')'
                        ])
                    ];

                    if (d.fichas_extra > 0) {
                        const rango = (d.primera_extra && d.ultima_extra)
                            ? ' (' + d.primera_extra + ' – ' + d.ultima_extra + ')' : '';
                        lineas.push(el('div', {}, [
                            el('b', { text: d.fichas_extra + ' ficha' + (d.fichas_extra === 1 ? '' : 's') }),
                            ' en sobretiempo' + rango + ' · total del día: ' + d.fichas_dia
                        ]));
                        const partesMet = [];
                        if (d.ritmo_extra != null) {
                            partesMet.push('Ritmo: ' + d.ritmo_extra + '/h'
                                + (d.eficiencia_extra != null ? ' (' + d.eficiencia_extra + '% de su ritmo normal)' : ''));
                        }
                        partesMet.push(d.minutos_muertos_extra > 0
                            ? 'Inactividad: ' + minutosTexto(d.minutos_muertos_extra)
                            : 'Sin pausas largas en sobretiempo');
                        lineas.push(el('div', { style: 'opacity:.92; margin-top:2px;', text: partesMet.join(' · ') }));
                        if (d.alerta) {
                            lineas.push(el('div', { style: 'font-weight:700; margin-top:3px;', text: '⚠ ' + d.alerta }));
                        }
                    } else {
                        lineas.push(el('div', {
                            style: 'font-weight:600;',
                            text: d.alerta || ('0 fichas digitadas después de las ' + (d.corte_extra || 'salida prog.') + ' (día: ' + d.fichas_dia + ').')
                        }));
                    }

                    bloqueDig = el('div', {
                        style: 'margin:8px 0; padding:9px 11px; border-radius:8px; font-size:12.5px; line-height:1.4;'
                            + ' border-left:3px solid ' + bColor + '; background:' + bgColor + '; color:' + txtColor + ';'
                    }, lineas);
                }

                grid.appendChild(el('div', { class: 'as-tarjeta as-pend' }, [
                    el('div', { class: 'as-tarjeta-cab' }, [
                        el('div', { class: 'as-av', style: 'background:' + colorDe(b.id_empleado), text: iniciales(b.nombre) }),
                        el('div', { class: 'as-nom-t' }, [
                            el('b', { text: b.nombre || ('ID ' + b.id_empleado) }),
                            el('span', { text: sub })
                        ]),
                        el('span', { class: 'as-letra as-letra-sug', text: b.texto || minutosTexto(b.minutos) })
                    ]),
                    b.nota ? el('div', { class: 'as-nota', text: b.nota }) : null,
                    bloqueDig,
                    gestionar ? el('div', { class: 'as-acc' }, [
                        el('button', {
                            type: 'button', class: 'as-b as-ok',
                            onclick: function () { self.ratificar(b, true); }
                        }, [icono('fa-check'), 'Ratificar']),
                        el('button', {
                            type: 'button', class: 'as-b as-peligro',
                            onclick: function () { self.ratificar(b, false); }
                        }, [icono('fa-xmark'), 'No ratificar'])
                    ]) : null
                ]));
            });
            this.cuerpo.appendChild(grid);
        },

        ratificar: function (b, aprueba) {
            const self = this;
            const campo = el('input', {
                type: 'text', class: 'as-txt',
                placeholder: aprueba ? 'Para qué fue (opcional)' : 'Por qué no se ratifica'
            });
            this.modal(aprueba ? 'Ratificar el sobretiempo' : 'No ratificar el sobretiempo',
                [
                    el('div', { class: 'as-nota' }, [
                        (b.nombre || 'El trabajador') + ': ' + (b.texto || minutosTexto(b.minutos)) + '. ' +
                        (aprueba ? 'Entran a su saldo de horas y las podrá compensar.'
                            : 'Quedará RECHAZADO y visible en el registro. No se borra.')
                    ]),
                    el('div', {}, [el('label', { text: 'Nota' }), campo])
                ],
                aprueba ? 'Ratificar' : 'No ratificar', aprueba ? 'as-ok' : 'as-peligro',
                async function () {
                    await pedir('/api/asistencia/ratificar_sobretiempo', {
                        method: 'POST',
                        body: JSON.stringify({ id: b.id, aprueba: aprueba, nota: campo.value.trim() })
                    });
                    self.aviso(aprueba ? 'Sobretiempo ratificado' : 'Sobretiempo rechazado', 'bien');
                    self.cargarDeudas();
                    self.cargarDia();
                });
        },

        // ---------------------------------------------------------- modales
        modalLetra: function (f) {
            const self = this;
            const j = f.jornada || {};
            const sugerida = j.estado_final || j.estado_sugerido || '';
            const sel = el('select', { class: 'as-sel' });
            sel.appendChild(el('option', { value: '', text: '— sin letra —' }));
            ((this.catalogo && this.catalogo.letras) || []).forEach(function (l) {
                sel.appendChild(el('option', { value: l.codigo, text: l.codigo + ' · ' + l.nombre }));
            });
            sel.value = sugerida;

            const just = el('input', { type: 'text', class: 'as-txt', placeholder: 'Justificación (opcional)' });
            if (f.en_planilla && f.en_planilla.justificacion) just.value = f.en_planilla.justificacion;

            const chk = el('input', { type: 'checkbox', checked: true });
            const puede = !!(this.catalogo && this.catalogo.puede_planilla) && !!this.area;
            if (!puede) chk.checked = false;

            const cuerpo = [
                el('div', { class: 'as-nota' }, [
                    (f.nombre || '') + ' · ' + fechaBonita(this.fecha) + '. ' +
                    (j.estado_sugerido ? 'El sistema sugiere "' + j.estado_sugerido + '" (' + this.nombreLetra(j.estado_sugerido) + ').'
                        : 'El sistema no sugiere ninguna letra para este día.')
                ]),
                el('div', {}, [el('label', { text: 'Letra del día' }), sel]),
                el('div', {}, [el('label', { text: 'Justificación' }), just]),
                el('label', { class: 'as-check' }, [
                    chk,
                    el('span', {
                        text: puede
                            ? 'Pasarla también a la planilla del área (' +
                            ((this.catalogo.areas.filter(function (a) { return a.clave === self.area; })[0] || {}).nombre || self.area) +
                            '). No toca pasajes, ruta ni viáticos.'
                            : 'Para pasarla a la planilla elige un área arriba.'
                    })
                ])
            ];
            if (!puede) chk.disabled = true;

            this.modal('Confirmar la letra del día', cuerpo, 'Confirmar', 'as-prim', async function () {
                const r = await pedir('/api/asistencia/confirmar_dia', {
                    method: 'POST',
                    body: JSON.stringify({
                        id_empleado: f.id_empleado, fecha: self.fecha,
                        letra: sel.value, justificacion: just.value.trim(),
                        a_planilla: !!chk.checked, area: self.area
                    })
                });
                self.aviso(r.planilla ? 'Letra confirmada y pasada a la planilla' : 'Letra confirmada', 'bien');
                self.cargarDia();
            });
        },

        modalGastos: function (f) {
            const self = this;
            const p = f.en_planilla || {};
            const pasActual = parseFloat(p.pasajes) || 0;
            const viaActual = parseFloat(p.viaticos) || 0;

            const inpPas = el('input', {
                type: 'number', class: 'as-txt', min: '0', step: '0.50',
                value: pasActual > 0 ? pasActual.toFixed(2) : '',
                placeholder: '0.00'
            });
            const inpVia = el('input', {
                type: 'number', class: 'as-txt', min: '0', step: '0.50',
                value: viaActual > 0 ? viaActual.toFixed(2) : '',
                placeholder: '0.00'
            });
            const inpRuta = el('input', {
                type: 'text', class: 'as-txt',
                value: p.ruta || '',
                placeholder: 'Ej: Trámite SUNAT / Banco / Comisión de servicio'
            });

            const chipsPas = el('div', { style: 'display:flex;gap:6px;flex-wrap:wrap;margin-top:6px' });
            [0, 5, 10, 15, 20, 30].forEach(function (m) {
                chipsPas.appendChild(el('button', {
                    type: 'button', class: 'as-b as-chico',
                    onclick: function () { inpPas.value = m > 0 ? m.toFixed(2) : '0.00'; },
                    text: 'S/ ' + m
                }));
            });

            const cuerpo = [
                el('div', { class: 'as-nota', style: 'border-left-color:#0891b2' }, [
                    icono('fa-wallet'),
                    ' ' + (f.nombre || '') + ' · ' + fechaBonita(this.fecha) +
                    '. Los montos se guardan directo en la planilla de asistencia y se consolidan en Reportes y Planilla de Pagos.'
                ]),
                el('div', { style: 'display:grid;grid-template-columns:1fr 1fr;gap:12px' }, [
                    el('div', {}, [el('label', { text: 'Pasajes (S/)' }), inpPas]),
                    el('div', {}, [el('label', { text: 'Viáticos (S/)' }), inpVia]),
                ]),
                el('div', {}, [el('label', { text: 'Acceso rápido pasajes' }), chipsPas]),
                el('div', {}, [el('label', { text: 'Motivo / Ruta / Destino (opcional)' }), inpRuta]),
            ];

            this.modal('Registrar Pasajes y Viáticos', cuerpo, 'Guardar gastos', 'as-prim', async function () {
                const pas = parseFloat(inpPas.value || '0') || 0;
                const via = parseFloat(inpVia.value || '0') || 0;
                if (pas < 0 || via < 0) throw new Error('Los montos no pueden ser negativos.');
                await pedir('/api/asistencia/guardar_gastos', {
                    method: 'POST',
                    body: JSON.stringify({
                        id_empleado: f.id_empleado,
                        fecha: self.fecha,
                        area: self.area,
                        pasajes: pas,
                        viaticos: via,
                        ruta: inpRuta.value.trim()
                    })
                });
                self.aviso('Pasajes / Viáticos guardados correctamente', 'bien');
                self.cargarDia();
            });
        },

        modalTercero: function (f) {
            const self = this;
            const sel = el('select', { class: 'as-sel' });
            ((this.catalogo && this.catalogo.tipos) || Object.keys(TIPOS_NOMBRE)).forEach(function (t) {
                sel.appendChild(el('option', { value: t, text: TIPOS_NOMBRE[t] || t }));
            });
            if (f.siguiente) sel.value = f.siguiente;

            const hora = el('input', { type: 'time', class: 'as-fecha', value: (f.horario && f.horario.ingreso) || '08:00' });
            const motivo = el('input', {
                type: 'text', class: 'as-txt',
                placeholder: 'Ej: se le descargó el celular en campo'
            });
            const rrhh = el('input', { type: 'checkbox' });

            this.modal('Marcar por el trabajador', [
                el('div', { class: 'as-nota', style: 'border-left-color:#d97706' }, [
                    icono('fa-triangle-exclamation'),
                    ' Esto queda registrado como marcación de tercero, con tu nombre y el motivo. ' +
                    'Nunca se disfraza de marcación propia. Úsalo solo cuando el trabajador no pudo marcar él mismo.'
                ]),
                el('div', {}, [el('label', { text: 'Qué se marca' }), sel]),
                el('div', {}, [el('label', { text: 'Hora (del ' + self.fecha + ')' }), hora]),
                el('div', {}, [el('label', { text: 'Motivo (obligatorio)' }), motivo]),
                el('label', { class: 'as-check' }, [rrhh, el('span', { text: 'La registra Recursos Humanos (no el supervisor)' })])
            ], 'Registrar', 'as-prim', async function () {
                if (!motivo.value.trim()) throw new Error('Escribe el motivo: queda en el registro.');
                await pedir('/api/asistencia/marcar_por_tercero', {
                    method: 'POST',
                    body: JSON.stringify({
                        id_empleado: f.id_empleado, tipo: sel.value,
                        fecha_hora: self.fecha + ' ' + (hora.value || '08:00'),
                        motivo: motivo.value.trim(), rrhh: !!rrhh.checked
                    })
                });
                self.aviso('Marcación registrada', 'bien');
                self.cargarDia();
            });
        },

        modalAnular: function (m, f) {
            const self = this;
            const motivo = el('input', { type: 'text', class: 'as-txt', placeholder: 'Por qué se anula' });
            this.modal('Anular la marcación', [
                el('div', { class: 'as-nota' }, [
                    'La marcación NO se borra: queda anulada con tu nombre y el motivo, y deja de contar para la jornada. ' +
                    'Así se puede responder un reclamo después.'
                ]),
                el('div', { class: 'as-datos' }, [
                    el('div', { class: 'as-dato' }, [el('em', { text: 'Qué' }), el('span', { text: TIPOS_NOMBRE[m.tipo] || m.tipo })]),
                    el('div', { class: 'as-dato' }, [el('em', { text: 'Hora' }), el('span', { text: m.hora || horaCorta(m.fecha_hora) })])
                ]),
                el('div', {}, [el('label', { text: 'Motivo (obligatorio)' }), motivo])
            ], 'Anular', 'as-peligro', async function () {
                if (!motivo.value.trim()) throw new Error('Escribe el motivo de la anulación.');
                await pedir('/api/asistencia/anular_marcacion', {
                    method: 'POST',
                    body: JSON.stringify({ id: m.id, motivo: motivo.value.trim() })
                });
                self.aviso('Marcación anulada', 'bien');
                self.cargarDia();
            });
        },

        modalImagen: function (src) {
            this.modal('Foto de la marcación', [
                el('div', { style: 'text-align:center' }, [el('img', { class: 'as-img-grande', src: src, alt: '' })])
            ], null, null, null, 700);
        },

        /** modal(titulo, nodos, textoAceptar, claseAceptar, alAceptar, ancho) */
        // ------------------------------------------------- quiosco y PIN
        // El celular de la caseta es uno para todos, asi que ahi la huella del
        // telefono no identifica a nadie. Lo que identifica es el PIN propio del
        // trabajador mas la foto. Desde aqui se entrega el PIN temporal: el
        // propio trabajador esta obligado a cambiarlo la primera vez, y desde
        // ese momento Recursos Humanos ya no lo sabe.
        cargarQuiosco: async function () {
            const self = this;
            this.cargando = true;
            this.btnRefrescar.classList.add('as-girando');
            this.cuerpo.innerHTML = '';
            this.cuerpo.appendChild(el('div', { class: 'as-cargando' }, [icono('fa-circle-notch'), 'Cargando…']));
            try {
                const dos = await Promise.all([
                    pedir('/api/asistencia/kioscos'),
                    pedir('/api/asistencia/pines?area=' + encodeURIComponent(this.areaPin || ''))
                ]);
                this.kioscos = dos[0].kioscos || [];
                this.areasPorDefecto = dos[0].areas_por_defecto || '';
                this.pines = dos[1].empleados || [];
                this.pinLargo = dos[1].pin_largo || 6;
            } catch (e) {
                this.kioscos = [];
                this.pines = [];
                this.cuerpo.innerHTML = '';
                this.cuerpo.appendChild(this.vacio('fa-triangle-exclamation', 'No se pudo cargar', e.message));
                return;
            } finally {
                self.cargando = false;
                self.btnRefrescar.classList.remove('as-girando');
            }
            this.pintar();
        },

        pintarQuiosco: function () {
            const self = this;
            this.cuerpo.innerHTML = '';
            const envoltura = el('div', { class: 'as-paneles' });

            // ---- los puestos -------------------------------------------
            const pan1 = el('div', { class: 'as-panel' });
            pan1.appendChild(el('h3', { text: 'Puestos de marcación' }));
            pan1.appendChild(el('p', {
                class: 'as-sub',
                text: 'Un puesto es una cuenta de usuario que vive en el celular de la caseta. ' +
                      'Ese celular queda atado a la cuenta: si alguien intenta usarla en otro ' +
                      'equipo, no entra.'
            }));
            if (!this.kioscos.length) {
                pan1.appendChild(el('div', { class: 'as-nota' }, [
                    'Todavía no hay ningún puesto. Crea en el sistema una cuenta para la caseta ' +
                    '(por ejemplo "vigilancia"), y regístrala aquí.'
                ]));
            }
            const gestionar = this.puedeGestionar();
            this.kioscos.forEach(function (k) {
                const nodosPuesto = [
                    el('div', { class: 'as-av', style: 'background:#ecfeff;color:#0891b2' }, [icono('fa-shield-halved')]),
                    el('div', { class: 'as-puesto-t' }, [
                        el('b', { text: k.nombre }),
                        el('span', {
                            text: 'cuenta ' + (k.user || '?') +
                                  ' · áreas: ' + ((k.areas || []).join(', ') || '(las de por defecto)') +
                                  (k.ultimo_uso ? ' · usado ' + k.ultimo_uso : ' · nunca usado')
                        })
                    ]),
                    el('span', {
                        class: 'as-etq',
                        style: k.activo ? 'background:#dcfce7;color:#166534' : 'background:#f1f5f9;color:#64748b',
                        text: k.activo ? 'activo' : 'apagado'
                    }),
                    el('span', {
                        class: 'as-etq',
                        style: k.device_id ? 'background:#e0f2fe;color:#075985' : 'background:#fffbeb;color:#92400e',
                        text: k.device_id ? ('celular …' + k.device_id) : 'sin celular'
                    })
                ];
                if (gestionar) {
                    nodosPuesto.push(
                        el('button', {
                            type: 'button', class: 'as-b as-chico',
                            onclick: function () { self.modalPuesto(k); }
                        }, [icono('fa-pen'), 'Editar']),
                        el('button', {
                            type: 'button', class: 'as-b as-chico as-peligro',
                            onclick: function () { self.soltarCelular(k); }
                        }, [icono('fa-mobile-screen'), 'Soltar celular'])
                    );
                }
                pan1.appendChild(el('div', { class: 'as-puesto' }, nodosPuesto));
            });
            if (gestionar) {
                pan1.appendChild(el('button', {
                    type: 'button', class: 'as-b as-prim',
                    onclick: function () { self.modalPuesto(null); }
                }, [icono('fa-plus'), 'Registrar un puesto']));
            }
            envoltura.appendChild(pan1);

            // ---- los PIN -----------------------------------------------
            const pan2 = el('div', { class: 'as-panel' });
            pan2.appendChild(el('h3', { text: 'PIN de los trabajadores' }));
            pan2.appendChild(el('p', {
                class: 'as-sub',
                text: 'Entrega un PIN temporal y el trabajador está obligado a cambiarlo la ' +
                      'primera vez que marque. Desde ese momento solo él lo sabe: ni tú ni ' +
                      'Recursos Humanos pueden marcar por él.'
            }));
            pan2.appendChild(el('div', { class: 'as-nota as-ojo' }, [
                'El PIN es una barrera contra el compañero de al lado, no un secreto a prueba ' +
                'de todo. La prueba de verdad en el quiosco es la FOTO: lleva la hora y el lugar ' +
                'quemados encima, y si marcó otro, se ve la cara equivocada.'
            ]));

            const sel = el('select', { class: 'as-sel', style: 'margin:12px 0' });
            sel.appendChild(el('option', { value: '', text: 'Áreas del quiosco (por defecto)' }));
            ((this.catalogo && this.catalogo.areas) || []).forEach(function (a) {
                sel.appendChild(el('option', { value: a.clave, text: a.nombre }));
            });
            sel.value = this.areaPin || '';
            sel.addEventListener('change', function () { self.areaPin = this.value; self.cargarQuiosco(); });
            pan2.appendChild(sel);

            if (!this.pines.length) {
                pan2.appendChild(this.vacio('fa-users-slash', 'No hay trabajadores en esa área',
                    'Revisa que el área tenga fichas activas.'));
                envoltura.appendChild(pan2);
                this.cuerpo.appendChild(envoltura);
                return;
            }

            const cuerpoTabla = el('tbody');
            const ETIQUETAS = {
                sin_pin: ['sin PIN', 'background:#fff;color:#94a3b8;border:1px dashed #cbd5e1'],
                temporal: ['temporal', 'background:#fffbeb;color:#92400e'],
                activo: ['suyo', 'background:#dcfce7;color:#166534'],
                bloqueado: ['bloqueado', 'background:#fef2f2;color:#b91c1c']
            };
            this.pines.forEach(function (p) {
                const etq = ETIQUETAS[p.pin] || ETIQUETAS.sin_pin;
                const acciones = el('td', { style: 'text-align:right;white-space:nowrap' });
                if (gestionar) {
                    acciones.appendChild(el('button', {
                        type: 'button', class: 'as-b as-chico' + (p.pin === 'sin_pin' ? ' as-prim' : ''),
                        onclick: function () { self.generarPin(p); }
                    }, [icono('fa-key'), p.pin === 'sin_pin' ? 'Dar PIN' : 'Reponer']));
                    if (p.pin === 'bloqueado') {
                        acciones.appendChild(document.createTextNode(' '));
                        acciones.appendChild(el('button', {
                            type: 'button', class: 'as-b as-chico as-prim',
                            onclick: function () {
                                self.accionPin(p, 'desbloquear', 'PIN desbloqueado').catch(function (e) {
                                    self.aviso(e.message || 'No se pudo desbloquear', 'mal');
                                });
                            }
                        }, [icono('fa-lock-open'), 'Desbloquear']));
                    }
                    if (p.pin !== 'sin_pin') {
                        acciones.appendChild(document.createTextNode(' '));
                        acciones.appendChild(el('button', {
                            type: 'button', class: 'as-b as-chico as-peligro',
                            onclick: function () { self.quitarPin(p); }
                        }, [icono('fa-trash')]));
                    }
                }
                cuerpoTabla.appendChild(el('tr', {}, [
                    el('td', {}, [el('div', { class: 'as-nom' }, [
                        el('div', { class: 'as-av', style: 'background:#f1f5f9;color:#475569', text: iniciales(p.nombres) }),
                        el('div', { class: 'as-nom-t' }, [
                            el('b', { text: p.nombres || '(sin nombre)' }),
                            el('span', { text: (p.cod_ope ? 'cód. ' + p.cod_ope + ' · ' : '') + (p.area || '') })
                        ])
                    ])]),
                    el('td', {}, [el('span', { class: 'as-etq', style: etq[1], text: etq[0] })]),
                    el('td', { class: 'as-num', style: 'font-size:.76rem;color:#64748b' }, [
                        p.pin === 'bloqueado' && p.minutos_bloqueo
                            ? el('span', { class: 'as-mal', text: 'se libera en ' + p.minutos_bloqueo + ' min' })
                            : el('span', { text: p.cambiado_el ? ('lo cambió el ' + p.cambiado_el) : (p.creado_el ? ('entregado el ' + p.creado_el) : '—') })
                    ]),
                    el('td', { class: 'as-num', style: 'font-size:.76rem;color:#64748b' },
                        [el('span', { text: p.ultimo_uso ? ('marcó ' + p.ultimo_uso) : 'todavía no marcó' })]),
                    acciones
                ]));
            });

            const tabla = el('table', { class: 'as-tabla' }, [
                el('thead', {}, [el('tr', {}, [
                    el('th', { text: 'Trabajador' }), el('th', { text: 'PIN' }),
                    el('th', { text: 'Estado' }), el('th', { text: 'Último uso' }),
                    el('th', { text: '' })
                ])]),
                cuerpoTabla
            ]);
            pan2.appendChild(el('div', { class: 'as-caja', style: 'margin-top:10px' }, [tabla]));
            envoltura.appendChild(pan2);
            this.cuerpo.appendChild(envoltura);
        },

        modalPuesto: function (k) {
            const self = this;
            const esNuevo = !k;
            const inpUser = el('input', {
                class: 'as-txt', style: 'width:100%',
                placeholder: 'usuario del sistema, por ejemplo: vigilancia',
                value: (k && k.user) || ''
            });
            const inpNombre = el('input', {
                class: 'as-txt', style: 'width:100%',
                placeholder: 'Caseta de vigilancia',
                value: (k && k.nombre) || ''
            });
            const inpAreas = el('input', {
                class: 'as-txt', style: 'width:100%',
                placeholder: 'administrativo_1',
                value: (k && (k.areas || []).join(',')) || ''
            });
            const chkActivo = el('input', { type: 'checkbox' });
            chkActivo.checked = k ? !!k.activo : true;

            const claves = ((this.catalogo && this.catalogo.areas) || [])
                .map(function (a) { return a.clave; }).join(', ');

            this.modal(esNuevo ? 'Registrar un puesto' : 'Editar el puesto', [
                el('div', { class: 'as-nota' }, [
                    'Esa cuenta de usuario se usa SOLO en el celular de la caseta. No la uses ' +
                    'como cuenta de una persona: las marcaciones del puesto quedan a nombre del ' +
                    'trabajador que pone su PIN, no de la cuenta.'
                ]),
                el('div', { class: 'as-campo', style: 'margin-top:12px' },
                    [el('label', { text: 'Cuenta de usuario' }), inpUser]),
                el('div', { class: 'as-campo', style: 'margin-top:10px' },
                    [el('label', { text: 'Nombre del puesto' }), inpNombre]),
                el('div', { class: 'as-campo', style: 'margin-top:10px' },
                    [el('label', { text: 'Áreas que marcan ahí (separadas por coma)' }), inpAreas]),
                el('p', { style: 'font-size:.72rem;color:#64748b;margin:6px 0 0', text: 'Disponibles: ' + claves }),
                el('label', { style: 'display:flex;align-items:center;gap:8px;margin-top:12px;font-size:.84rem' },
                    [chkActivo, 'Puesto activo'])
            ], 'Guardar', 'as-prim', async function () {
                const cuerpo = {
                    user: inpUser.value.trim(),
                    nombre: inpNombre.value.trim(),
                    areas: inpAreas.value.trim(),
                    activo: chkActivo.checked
                };
                if (!cuerpo.user) throw new Error('Escribe la cuenta de usuario del puesto.');
                const r = await pedir('/api/asistencia/kiosco',
                    { method: 'POST', body: JSON.stringify(cuerpo) });
                self.aviso(r.mensaje || 'Puesto guardado', 'bien');
                self.cargarQuiosco();
            }, 560);
        },

        soltarCelular: function (k) {
            const self = this;
            this.modal('Soltar el celular del puesto', [
                el('p', {
                    style: 'font-size:.86rem;color:#334155;line-height:1.6',
                    text: 'El puesto "' + k.nombre + '" va a quedar sin celular registrado. ' +
                          'El PRÓXIMO equipo que inicie sesión con esa cuenta queda registrado ' +
                          'como el puesto. Hazlo solo si cambiaste de teléfono.'
                })
            ], 'Soltar el celular', 'as-peligro', async function () {
                const r = await pedir('/api/asistencia/kiosco',
                    { method: 'POST', body: JSON.stringify({ user: k.user, soltar_celular: true }) });
                self.aviso(r.mensaje || 'Celular liberado', 'bien');
                self.cargarQuiosco();
            }, 520);
        },

        generarPin: function (emp) {
            const self = this;
            const rehacer = emp.pin !== 'sin_pin';
            this.modal(rehacer ? 'Reponer el PIN' : 'Dar un PIN', [
                el('p', { style: 'font-size:.9rem;color:#0f172a;margin:0 0 4px' }, [
                    el('b', { text: emp.nombres || '' })
                ]),
                el('p', {
                    style: 'font-size:.84rem;color:#334155;line-height:1.6',
                    text: rehacer
                        ? 'Se le va a dar un PIN temporal nuevo. El que tenía deja de servir ' +
                          'al instante, así que avísale.'
                        : 'Se le va a dar un PIN temporal. La primera vez que marque, el sistema ' +
                          'lo obliga a cambiarlo: desde ahí, solo él lo sabe.'
                })
            ], rehacer ? 'Generar uno nuevo' : 'Generar el PIN', 'as-prim', async function () {
                const r = await pedir('/api/asistencia/pin', {
                    method: 'POST',
                    body: JSON.stringify({ id_empleado: emp.id_empleado, accion: 'generar' })
                });
                self.mostrarPin(emp, r.pin);
                self.cargarQuiosco();
            }, 520);
        },

        // El PIN se muestra UNA sola vez: no queda guardado en claro en ningun lado.
        mostrarPin: function (emp, pin) {
            this.modal('PIN temporal de ' + (emp.nombres || ''), [
                el('p', {
                    style: 'font-size:.84rem;color:#334155;line-height:1.6;margin:0',
                    text: 'Anótalo y entrégaselo a la persona. No se puede volver a ver: ' +
                          'el sistema no lo guarda en claro.'
                }),
                el('div', { class: 'as-pin-grande', text: String(pin || '') }),
                el('div', { class: 'as-nota' }, [
                    'La primera vez que marque en la caseta, el celular le va a pedir que cree ' +
                    'su propio PIN. Recién ahí el PIN es suyo y nadie más lo sabe.'
                ])
            ], null, null, null, 460);
        },

        quitarPin: function (emp) {
            const self = this;
            this.modal('Quitar el PIN', [
                el('p', {
                    style: 'font-size:.86rem;color:#334155;line-height:1.6',
                    text: (emp.nombres || 'Ese trabajador') + ' va a quedar sin PIN y no va a ' +
                          'poder marcar en la caseta hasta que le des uno nuevo. Las marcaciones ' +
                          'que ya hizo no se tocan.'
                })
            ], 'Quitar el PIN', 'as-peligro', async function () {
                await self.accionPin(emp, 'quitar', 'PIN borrado');
            }, 520);
        },

        accionPin: async function (emp, accion, textoOk) {
            const r = await pedir('/api/asistencia/pin', {
                method: 'POST',
                body: JSON.stringify({ id_empleado: emp.id_empleado, accion: accion })
            });
            this.aviso(r.mensaje || textoOk, 'bien');
            this.cargarQuiosco();
        },

        modal: function (titulo, nodos, textoAceptar, claseAceptar, alAceptar, ancho) {
            const self = this;
            const caja = el('div', { class: 'as-modal', style: ancho ? 'max-width:' + ancho + 'px' : '' });
            const fondo = el('div', { class: 'as-fondo', onclick: function (ev) { if (ev.target === fondo) cerrar(); } }, [caja]);
            function cerrar() { if (fondo.parentNode) fondo.parentNode.removeChild(fondo); }

            const btnCerrar = el('button', { type: 'button', class: 'as-ico', onclick: cerrar }, [icono('fa-xmark')]);
            caja.appendChild(el('div', { class: 'as-modal-cab' }, [el('h3', { text: titulo }), btnCerrar]));
            caja.appendChild(el('div', { class: 'as-modal-cue' }, nodos));

            const pie = el('div', { class: 'as-modal-pie' });
            pie.appendChild(el('button', { type: 'button', class: 'as-b', onclick: cerrar }, [textoAceptar ? 'Cancelar' : 'Cerrar']));
            if (textoAceptar && alAceptar) {
                const btn = el('button', { type: 'button', class: 'as-b ' + (claseAceptar || 'as-prim') }, [textoAceptar]);
                btn.addEventListener('click', async function () {
                    btn.disabled = true;
                    const antes = btn.innerHTML;
                    btn.innerHTML = '<i class="fas fa-circle-notch as-girando"></i> Guardando…';
                    try {
                        await alAceptar();
                        cerrar();
                    } catch (e) {
                        self.aviso(e.message || 'No se pudo guardar', 'mal');
                        btn.disabled = false;
                        btn.innerHTML = antes;
                    }
                });
                pie.appendChild(btn);
            }
            caja.appendChild(pie);
            document.body.appendChild(fondo);
            document.addEventListener('keydown', function esc(ev) {
                if (ev.key === 'Escape') { cerrar(); document.removeEventListener('keydown', esc); }
            });
            return cerrar;
        },

        aviso: function (texto, tipo) {
            const n = el('div', { class: 'as-aviso-flot' + (tipo ? ' as-aviso-' + tipo : ''), text: texto });
            document.body.appendChild(n);
            setTimeout(function () { if (n.parentNode) n.parentNode.removeChild(n); }, 3800);
        },

        vacio: function (ico, titulo, texto) {
            return el('div', { class: 'as-vacio' }, [icono(ico), el('b', { text: titulo }), el('p', { text: texto || '' })]);
        }
    };

    window.asApp = A;

    // Se inicia la primera vez que se muestra la sección (showSection la pone en display:block)
    function vigilar() {
        const s = document.getElementById('asistencia_control');
        if (!s) return;
        const revisar = function () {
            const visible = s.style.display === 'block' || s.classList.contains('active');
            if (!visible) return;
            if (!A.listo) A.iniciar();
            else if (!A.cargando) A.recargar();
        };
        new MutationObserver(revisar).observe(s, { attributes: true, attributeFilter: ['style', 'class'] });
        revisar();
    }
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', vigilar);
    else vigilar();
})();
