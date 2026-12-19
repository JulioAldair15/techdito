/* =============================================================================
 * MÓDULO DE ROLES, PERMISOS Y ACCESOS (RBAC) — TECHDITO
 * -----------------------------------------------------------------------------
 * Interfaz de administración centralizada en #seguridad (#seg-app):
 *   - Pestaña 1: Usuarios y Accesos (crear usuario, asignar rol, acceso web,
 *                áreas autorizadas y permisos personalizados por módulo).
 *   - Pestaña 2: Roles y Matriz de Permisos (crear/editar/eliminar roles y
 *                definir exactamente qué módulos y acciones incluye cada rol).
 *   - Pestaña 3: Auditoría de Seguridad (intentos denegados y cambios RBAC).
 *
 * Se inicia automáticamente la primera vez que el usuario abre la sección
 * #seguridad desde el sidebar o las tarjetas rápidas.
 * ============================================================================= */
(function () {
    'use strict';

    const COLORES_ROL = [
        '#dc2626', // Rojo carmesí
        '#ea580c', // Naranja vivo
        '#d97706', // Ámbar dorado
        '#ca8a04', // Mostaza
        '#65a30d', // Verde lima
        '#059669', // Verde esmeralda
        '#0d9488', // Turquesa / Teal
        '#0891b2', // Cian
        '#2563eb', // Azul real
        '#1e3a8a', // Azul marino
        '#4f46e5', // Índigo
        '#7c3aed', // Violeta
        '#c026d3', // Fucsia / Magenta
        '#db2777', // Rosa fuerte
        '#92400e', // Terracota / Marrón
        '#334155'  // Grafito
    ];

    // --------------------------------------------------------------- estilos
    const CSS = `
#seg-app{font-family:inherit;color:#0f172a}
.seg-wrap{display:flex;flex-direction:column;gap:14px;min-height:calc(100vh - 105px)}
.seg-cab{display:flex;align-items:center;gap:16px;flex-wrap:wrap;background:#fff;border:1px solid #e2e8f0;border-radius:12px;padding:16px 18px;box-shadow:0 1px 3px rgba(15,23,42,.04)}
.seg-cab-tit{display:flex;align-items:center;gap:12px;min-width:240px;flex:1}
.seg-logo{width:46px;height:46px;border-radius:12px;background:linear-gradient(135deg,#0891b2,#2563eb);color:#fff;display:flex;align-items:center;justify-content:center;font-size:1.2rem;flex-shrink:0;box-shadow:0 6px 16px rgba(8,145,178,.25)}
.seg-cab h2{margin:0;font-size:1.32rem;font-weight:700;line-height:1.2;color:#0f172a;border-left:3px solid #2563eb;padding-left:10px}
.seg-cab p{margin:3px 0 0 13px;font-size:.82rem;color:#64748b}
.seg-cab-der{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.seg-tabs{display:flex;background:#f1f5f9;border-radius:10px;padding:4px;gap:4px;flex-wrap:wrap}
.seg-tab{border:none;background:transparent;color:#475569;font:inherit;font-size:.82rem;font-weight:600;padding:8px 14px;border-radius:8px;cursor:pointer;display:inline-flex;align-items:center;gap:7px;transition:all .15s;white-space:nowrap}
.seg-tab:hover{color:#0f172a}
.seg-tab.seg-activo{background:#fff;color:#0891b2;box-shadow:0 1px 4px rgba(15,23,42,.1)}
.seg-tab b{background:#e2e8f0;color:#334155;border-radius:999px;font-size:.66rem;padding:1px 7px;min-width:18px;text-align:center}
.seg-tab.seg-activo b{background:#ecfeff;color:#0891b2}

.seg-btn{height:38px;border-radius:9px;border:1px solid #cbd5e1;background:#fff;color:#1e293b;font:inherit;font-size:.82rem;font-weight:600;cursor:pointer;display:inline-flex;align-items:center;justify-content:center;gap:7px;padding:0 14px;transition:all .15s;white-space:nowrap}
.seg-btn:hover{background:#f8fafc;border-color:#94a3b8}
.seg-btn:disabled{opacity:.55;cursor:default}
.seg-btn.seg-prim{background:linear-gradient(135deg,#0891b2,#2563eb);border-color:transparent;color:#fff;box-shadow:0 4px 12px rgba(37,99,235,.22)}
.seg-btn.seg-prim:hover{background:linear-gradient(135deg,#0e7490,#1d4ed8);border-color:transparent}
.seg-btn.seg-ok{background:#16a34a;border-color:#16a34a;color:#fff}
.seg-btn.seg-ok:hover{background:#15803d}
.seg-btn.seg-peligro{background:#fff;border-color:#fecaca;color:#dc2626}
.seg-btn.seg-peligro:hover{background:#fef2f2}
.seg-btn.seg-chico{height:30px;font-size:.74rem;padding:0 10px;border-radius:7px}
.seg-ico{width:38px;height:38px;border-radius:9px;border:1px solid #e2e8f0;background:#fff;color:#475569;cursor:pointer;display:inline-flex;align-items:center;justify-content:center;transition:all .15s;flex-shrink:0}
.seg-ico:hover{background:#f1f5f9;color:#0f172a}
.seg-ico.seg-girando i{animation:seg-giro .8s linear infinite}
@keyframes seg-giro{to{transform:rotate(360deg)}}

/* KPIs */
.seg-kpis{display:grid;grid-template-columns:repeat(4,1fr);gap:10px}
.seg-kpi{background:#fff;border:1px solid #e2e8f0;border-radius:12px;padding:14px 16px;display:flex;align-items:center;gap:12px;cursor:pointer;transition:all .15s}
.seg-kpi:hover{border-color:#93c5fd;transform:translateY(-1px)}
.seg-kpi.seg-activo{border-color:#2563eb;box-shadow:0 0 0 3px rgba(37,99,235,.12)}
.seg-kpi-ico{width:40px;height:40px;border-radius:10px;display:flex;align-items:center;justify-content:center;font-size:1rem;flex-shrink:0}
.seg-kpi b{display:block;font-size:1.35rem;line-height:1.1;color:#0f172a;font-variant-numeric:tabular-nums}
.seg-kpi span{display:block;font-size:.73rem;font-weight:600;color:#64748b;margin-top:2px}

/* Barra de filtros */
.seg-barra{display:flex;align-items:center;gap:10px;flex-wrap:wrap;background:#fff;border:1px solid #e2e8f0;border-radius:12px;padding:12px 14px}
.seg-buscar{display:flex;align-items:center;gap:8px;border:1px solid #cbd5e1;border-radius:9px;padding:0 12px;height:38px;min-width:220px;flex:1;background:#fff}
.seg-buscar:focus-within{border-color:#2563eb;box-shadow:0 0 0 3px rgba(37,99,235,.12)}
.seg-buscar i{color:#94a3b8;font-size:.82rem}
.seg-buscar input{border:none;outline:none;flex:1;min-width:0;font:inherit;font-size:.85rem;background:transparent;color:#0f172a}
.seg-sel,.seg-txt{box-sizing:border-box;height:38px;border:1px solid #cbd5e1;border-radius:9px;padding:0 11px;font:inherit;font-size:.84rem;background:#fff;color:#0f172a;outline:none;max-width:100%}
.seg-sel:focus,.seg-txt:focus{border-color:#2563eb;box-shadow:0 0 0 3px rgba(37,99,235,.12)}

/* Tabla de usuarios */
.seg-caja{background:#fff;border:1px solid #e2e8f0;border-radius:12px;overflow:hidden;box-shadow:0 1px 3px rgba(15,23,42,.04)}
.seg-tabla-scroll{overflow-x:auto}
.seg-tabla{width:100%;border-collapse:collapse;font-size:.84rem}
.seg-tabla th{background:#f8fafc;border-bottom:1px solid #e2e8f0;padding:10px 12px;text-align:left;font-size:.68rem;font-weight:800;color:#64748b;letter-spacing:.05em;text-transform:uppercase;white-space:nowrap}
.seg-tabla td{border-bottom:1px solid #f1f5f9;padding:10px 12px;vertical-align:middle}
.seg-tabla tbody tr:hover{background:#f8fafc}
.seg-tabla tbody tr.seg-inactivo{opacity:.62;background:#fafafa}

.seg-usr{display:flex;align-items:center;gap:10px;min-width:210px}
.seg-av{width:36px;height:36px;border-radius:10px;display:flex;align-items:center;justify-content:center;font-weight:700;font-size:.78rem;color:#fff;flex-shrink:0}
.seg-usr b{display:block;font-size:.86rem;color:#0f172a;line-height:1.25}
.seg-usr span{display:block;font-size:.73rem;color:#64748b;margin-top:1px}
.seg-pill{display:inline-flex;align-items:center;gap:5px;font-size:.7rem;font-weight:700;padding:3px 9px;border-radius:999px;white-space:nowrap;border:1px solid transparent}
.seg-pill-web{background:#eff6ff;color:#1d4ed8;border-color:#bfdbfe}
.seg-pill-app{background:#f1f5f9;color:#475569;border-color:#e2e8f0}
.seg-pill-ok{background:#dcfce7;color:#166534;border-color:#bbf7d0}
.seg-pill-off{background:#fef2f2;color:#b91c1c;border-color:#fecaca}
.seg-pill-warn{background:#fef3c7;color:#92400e;border-color:#fde68a}
.seg-chips{display:flex;flex-wrap:wrap;gap:4px;max-width:300px}
.seg-chip{font-size:.67rem;font-weight:600;padding:2px 7px;border-radius:6px;background:#f1f5f9;color:#334155;border:1px solid #e2e8f0;white-space:nowrap}
.seg-chip-mas{background:#eff6ff;color:#2563eb;border-color:#bfdbfe}
.seg-chip-extra{background:#ecfdf5;color:#047857;border-color:#a7f3d0}

/* Layout de Roles (Maestro - Detalle) */
.seg-roles-grid{display:grid;grid-template-columns:310px 1fr;gap:14px;align-items:start}
.seg-roles-lista{display:flex;flex-direction:column;gap:8px}
.seg-rol-card{background:#fff;border:1px solid #e2e8f0;border-radius:12px;padding:13px 14px;cursor:pointer;transition:all .15s;display:flex;flex-direction:column;gap:6px}
.seg-rol-card:hover{border-color:#93c5fd}
.seg-rol-card.seg-activo{border-color:#2563eb;background:#f8fbff;box-shadow:0 0 0 3px rgba(37,99,235,.12)}
.seg-rol-top{display:flex;align-items:center;gap:9px}
.seg-rol-dot{width:12px;height:12px;border-radius:4px;flex-shrink:0}
.seg-rol-card b{font-size:.9rem;color:#0f172a;flex:1}
.seg-rol-card p{margin:0;font-size:.75rem;color:#64748b;line-height:1.4}
.seg-rol-meta{display:flex;align-items:center;gap:8px;font-size:.7rem;color:#475569;font-weight:600}

.seg-panel{background:#fff;border:1px solid #e2e8f0;border-radius:12px;padding:18px;display:flex;flex-direction:column;gap:16px}
.seg-panel-cab{display:flex;align-items:flex-start;justify-content:space-between;gap:12px;flex-wrap:wrap;padding-bottom:14px;border-bottom:1px solid #f1f5f9}
.seg-form-row{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px}
.seg-campo{display:flex;flex-direction:column;gap:5px}
.seg-campo label{font-size:.68rem;font-weight:800;color:#64748b;letter-spacing:.05em;text-transform:uppercase}
.seg-colores{display:flex;gap:6px;flex-wrap:wrap;align-items:center;min-height:38px}
.seg-color-btn{width:24px;height:24px;border-radius:7px;border:2px solid transparent;cursor:pointer;transition:transform .12s;flex-shrink:0}
.seg-color-btn:hover{transform:scale(1.12)}
.seg-color-btn.seg-sel-c{border-color:#0f172a;box-shadow:0 0 0 2px #fff inset}
.seg-color-custom{display:inline-flex;align-items:center;gap:5px;height:26px;padding:0 7px;border-radius:7px;border:1px dashed #94a3b8;background:#f8fafc;font-size:.7rem;font-weight:700;color:#475569;cursor:pointer}
.seg-color-custom:hover{border-color:#0891b2;color:#0891b2}
.seg-color-custom input[type="color"]{width:18px;height:18px;border:none;padding:0;background:transparent;cursor:pointer}

/* Matriz de módulos y permisos */
.seg-cat{border:1px solid #e2e8f0;border-radius:11px;overflow:hidden;background:#fff}
.seg-cat-cab{display:flex;align-items:center;justify-content:space-between;gap:10px;padding:10px 14px;background:#f8fafc;border-bottom:1px solid #e2e8f0;flex-wrap:wrap}
.seg-cat-cab h4{margin:0;font-size:.78rem;font-weight:800;color:#334155;text-transform:uppercase;letter-spacing:.05em}
.seg-mods-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(310px,1fr));gap:10px;padding:12px}
.seg-mod-card{border:1px solid #e2e8f0;border-radius:10px;padding:12px;background:#fff;display:flex;flex-direction:column;gap:8px;transition:border-color .15s}
.seg-mod-card.seg-mod-on{border-color:#93c5fd;background:#fcfdff}
.seg-mod-top{display:flex;align-items:center;gap:9px}
.seg-mod-ico{width:32px;height:32px;border-radius:8px;background:#eff6ff;color:#2563eb;display:flex;align-items:center;justify-content:center;font-size:.86rem;flex-shrink:0}
.seg-mod-top b{font-size:.86rem;color:#0f172a;display:block}
.seg-mod-top small{font-size:.71rem;color:#64748b;display:block;line-height:1.3}
.seg-perm-fila{display:flex;align-items:center;justify-content:space-between;gap:8px;padding:6px 8px;border-radius:8px;background:#f8fafc;border:1px solid #f1f5f9}
.seg-perm-txt{min-width:0;flex:1}
.seg-perm-txt span{display:block;font-size:.77rem;font-weight:600;color:#1e293b}
.seg-perm-txt em{display:block;font-style:normal;font-size:.68rem;color:#64748b;line-height:1.3}

/* Switch moderno */
.seg-sw{position:relative;display:inline-flex;align-items:center;cursor:pointer;flex-shrink:0}
.seg-sw input{opacity:0;width:0;height:0;position:absolute}
.seg-sw-track{width:38px;height:21px;background:#cbd5e1;border-radius:999px;transition:background .18s;position:relative}
.seg-sw-track:after{content:'';position:absolute;top:2px;left:2px;width:17px;height:17px;border-radius:50%;background:#fff;box-shadow:0 1px 3px rgba(15,23,42,.25);transition:transform .18s}
.seg-sw input:checked + .seg-sw-track{background:#2563eb}
.seg-sw input:checked + .seg-sw-track:after{transform:translateX(17px)}
.seg-sw input:disabled + .seg-sw-track{opacity:.55;cursor:not-allowed}

/* Selector 3 estados (Rol / Permitir / Bloquear) */
.seg-tri{display:inline-flex;background:#e2e8f0;border-radius:7px;padding:2px;gap:2px;flex-shrink:0}
.seg-tri button{border:none;background:transparent;font:inherit;font-size:.67rem;font-weight:700;padding:4px 7px;border-radius:5px;cursor:pointer;color:#475569;transition:all .12s;white-space:nowrap}
.seg-tri button:hover{color:#0f172a}
.seg-tri button.st-rol-si{background:#fff;color:#1d4ed8;box-shadow:0 1px 2px rgba(15,23,42,.12)}
.seg-tri button.st-rol-no{background:#fff;color:#64748b;box-shadow:0 1px 2px rgba(15,23,42,.12)}
.seg-tri button.st-allow{background:#16a34a;color:#fff}
.seg-tri button.st-deny{background:#dc2626;color:#fff}

/* Áreas clicables */
.seg-areas-grid{display:flex;flex-wrap:wrap;gap:7px}
.seg-area-chip{border:1px solid #cbd5e1;background:#fff;color:#334155;border-radius:8px;padding:6px 11px;font:inherit;font-size:.76rem;font-weight:600;cursor:pointer;display:inline-flex;align-items:center;gap:6px;transition:all .14s}
.seg-area-chip:hover{border-color:#2563eb}
.seg-area-chip.seg-on{background:#eff6ff;border-color:#2563eb;color:#1d4ed8}

/* Tarjeta toggle grande */
.seg-toggles{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:10px}
.seg-toggle-box{display:flex;align-items:center;justify-content:space-between;gap:10px;padding:11px 13px;border:1px solid #e2e8f0;border-radius:10px;background:#f8fafc}
.seg-toggle-box b{display:block;font-size:.8rem;color:#0f172a}
.seg-toggle-box small{display:block;font-size:.7rem;color:#64748b;margin-top:2px}

/* Modal */
.seg-fondo{position:fixed;inset:0;background:rgba(15,23,42,.58);z-index:12000;display:flex;align-items:center;justify-content:center;padding:16px}
.seg-modal{background:#fff;border-radius:14px;width:100%;max-width:940px;max-height:92vh;display:flex;flex-direction:column;box-shadow:0 24px 60px rgba(15,23,42,.35);overflow:hidden}
.seg-modal.seg-modal-sm{max-width:560px}
.seg-modal-cab{display:flex;align-items:center;gap:12px;padding:15px 20px;border-bottom:1px solid #e2e8f0;background:#fff}
.seg-modal-cab h3{margin:0;font-size:1.05rem;font-weight:700;color:#0f172a;flex:1}
.seg-modal-cab p{margin:2px 0 0;font-size:.76rem;color:#64748b}
.seg-modal-cue{padding:18px 20px;overflow-y:auto;display:flex;flex-direction:column;gap:16px;flex:1}
.seg-modal-pie{padding:13px 20px;border-top:1px solid #e2e8f0;display:flex;align-items:center;justify-content:space-between;gap:10px;background:#f8fafc;flex-wrap:wrap}
.seg-modal-sec{display:flex;flex-direction:column;gap:10px}
.seg-sec-tit{font-size:.74rem;font-weight:800;color:#475569;text-transform:uppercase;letter-spacing:.05em;display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap}

.seg-info-banner{display:flex;align-items:center;gap:10px;padding:11px 14px;border-radius:10px;background:#eff6ff;border:1px solid #bfdbfe;color:#1e40af;font-size:.8rem;line-height:1.45}
.seg-info-banner.seg-warn{background:#fffbeb;border-color:#fde68a;color:#92400e}

.seg-vacio{padding:48px 20px;text-align:center;color:#94a3b8}
.seg-vacio i{font-size:2.4rem;opacity:.5;margin-bottom:10px;display:block}
.seg-vacio b{display:block;color:#475569;margin-bottom:4px;font-size:.95rem}
.seg-vacio p{margin:0;font-size:.8rem}

.seg-toast{position:fixed;left:50%;bottom:26px;transform:translateX(-50%);z-index:13000;background:#0f172a;color:#fff;font-size:.85rem;font-weight:600;padding:12px 20px;border-radius:10px;box-shadow:0 12px 32px rgba(15,23,42,.35);max-width:90vw;text-align:center}
.seg-toast.seg-ok{background:#15803d}
.seg-toast.seg-mal{background:#b91c1c}

@media (max-width: 1024px){
  .seg-kpis{grid-template-columns:repeat(2,1fr)}
  .seg-roles-grid{grid-template-columns:1fr}
}
@media (max-width: 640px){
  .seg-kpis{grid-template-columns:1fr 1fr}
  .seg-mods-grid{grid-template-columns:1fr}
  .seg-cab{padding:13px}
  .seg-modal{max-height:96vh;border-radius:12px}
  .seg-modal-cue{padding:14px}
}
`;

    // ------------------------------------------------------------- helpers DOM
    function inyectarCSS() {
        if (document.getElementById('seg-estilos')) return;
        const st = document.createElement('style');
        st.id = 'seg-estilos';
        st.textContent = CSS;
        document.head.appendChild(st);
    }

    function el(tag, attrs, hijos) {
        const n = document.createElement(tag);
        if (attrs) {
            Object.keys(attrs).forEach(function (k) {
                const v = attrs[k];
                if (v == null || v === false) return;
                if (k === 'text') n.textContent = v;
                else if (k === 'html') n.innerHTML = v;
                else if (k === 'class') n.className = v;
                else if (k.startsWith('on') && typeof v === 'function') n.addEventListener(k.slice(2), v);
                else if (v === true) n.setAttribute(k, '');
                else n.setAttribute(k, v);
            });
        }
        (hijos || []).forEach(function (h) {
            if (h == null || h === false) return;
            n.appendChild(typeof h === 'string' ? document.createTextNode(h) : h);
        });
        return n;
    }

    function icono(fa) { return el('i', { class: 'fas ' + fa }); }

    function iniciales(texto) {
        const partes = String(texto || '?').trim().split(/\s+/).filter(Boolean);
        if (!partes.length) return '?';
        if (partes.length === 1) return partes[0].slice(0, 2).toUpperCase();
        return (partes[0][0] + partes[partes.length - 1][0]).toUpperCase();
    }

    async function pedir(url, opts) {
        const res = await fetch(url, Object.assign({
            headers: { 'Content-Type': 'application/json', 'Accept': 'application/json' },
            credentials: 'same-origin'
        }, opts || {}));
        let data = {};
        try { data = await res.json(); } catch (_) {}
        if (!res.ok || data.success === false) {
            throw new Error(data.error || data.message || ('Error HTTP ' + res.status));
        }
        return data;
    }

    // --------------------------------------------------------- aplicación RBAC
    const S = {
        listo: false,
        cargando: false,
        vista: 'usuarios',      // usuarios | roles | auditoria
        catalogo: { modulos: [], areas: [] },
        roles: [],
        usuarios: [],
        empleados: [],
        auditoria: [],
        filtroTexto: '',
        filtroRol: '',
        filtroTipo: 'todos',    // todos | web | app | inactivos
        filtroAudit: 'todos',
        rolSelId: null,

        iniciar: function () {
            if (this.listo) return;
            const raiz = document.getElementById('seg-app');
            if (!raiz) return;
            inyectarCSS();
            this.raiz = raiz;
            this.listo = true;
            this.armarEstructura();
            this.recargarTodo();
        },

        armarEstructura: function () {
            const self = this;
            this.raiz.innerHTML = '';

            this.tabUsuarios = el('button', { type: 'button', class: 'seg-tab seg-activo', onclick: function () { self.cambiarVista('usuarios'); } }, [
                icono('fa-users'), 'Usuarios y Accesos', el('b', { id: 'seg-cnt-usr', text: '0' })
            ]);
            this.tabRoles = el('button', { type: 'button', class: 'seg-tab', onclick: function () { self.cambiarVista('roles'); } }, [
                icono('fa-shield-halved'), 'Roles y Permisos', el('b', { id: 'seg-cnt-rol', text: '0' })
            ]);
            this.tabAuditoria = el('button', { type: 'button', class: 'seg-tab', onclick: function () { self.cambiarVista('auditoria'); } }, [
                icono('fa-clock-rotate-left'), 'Auditoría'
            ]);

            this.btnRecargar = el('button', { type: 'button', class: 'seg-ico', title: 'Actualizar datos', onclick: function () { self.recargarTodo(); } }, [
                icono('fa-rotate')
            ]);
            this.btnAccionPrincipal = el('button', { type: 'button', class: 'seg-btn seg-prim', onclick: function () { self.accionPrincipal(); } }, [
                icono('fa-user-plus'), 'Nuevo Usuario'
            ]);

            const cab = el('div', { class: 'seg-cab' }, [
                el('div', { class: 'seg-cab-tit' }, [
                    el('div', { class: 'seg-logo' }, [icono('fa-user-shield')]),
                    el('div', {}, [
                        el('h2', { text: 'Roles y Permisos' }),
                        el('p', { text: 'Controla qué módulos, acciones y áreas puede utilizar cada usuario con protección real en el servidor.' })
                    ])
                ]),
                el('div', { class: 'seg-cab-der' }, [
                    el('div', { class: 'seg-tabs' }, [this.tabUsuarios, this.tabRoles, this.tabAuditoria]),
                    this.btnRecargar,
                    this.btnAccionPrincipal
                ])
            ]);

            this.cuerpo = el('div', { style: 'display:flex;flex-direction:column;gap:14px;' });
            this.raiz.appendChild(el('div', { class: 'seg-wrap' }, [cab, this.cuerpo]));
        },

        accionPrincipal: function () {
            if (this.vista === 'roles') this.abrirModalNuevoRol();
            else this.abrirModalNuevoUsuario();
        },

        cambiarVista: function (v) {
            this.vista = v;
            this.tabUsuarios.classList.toggle('seg-activo', v === 'usuarios');
            this.tabRoles.classList.toggle('seg-activo', v === 'roles');
            this.tabAuditoria.classList.toggle('seg-activo', v === 'auditoria');

            if (v === 'roles') {
                this.btnAccionPrincipal.innerHTML = '<i class="fas fa-plus"></i> Nuevo Rol';
                this.btnAccionPrincipal.style.display = 'inline-flex';
                this.pintarRoles();
            } else if (v === 'auditoria') {
                this.btnAccionPrincipal.style.display = 'none';
                this.cargarAuditoria();
            } else {
                this.btnAccionPrincipal.innerHTML = '<i class="fas fa-user-plus"></i> Nuevo Usuario';
                this.btnAccionPrincipal.style.display = 'inline-flex';
                this.pintarUsuarios();
            }
        },

        recargarTodo: async function () {
            if (this.cargando) return;
            this.cargando = true;
            if (this.btnRecargar) this.btnRecargar.classList.add('seg-girando');
            try {
                const [cat, rRoles, rUsrs] = await Promise.all([
                    pedir('/api/seguridad/catalogo'),
                    pedir('/api/seguridad/roles'),
                    pedir('/api/seguridad/usuarios')
                ]);
                this.catalogo = { modulos: cat.modulos || [], areas: cat.areas || [] };
                this.roles = rRoles.roles || [];
                this.usuarios = rUsrs.usuarios || [];
                this.empleados = rUsrs.empleados || [];
                if (!this.rolSelId && this.roles.length) this.rolSelId = this.roles[0].id_rol;

                const cu = document.getElementById('seg-cnt-usr');
                const cr = document.getElementById('seg-cnt-rol');
                if (cu) cu.textContent = String(this.usuarios.length);
                if (cr) cr.textContent = String(this.roles.length);

                if (this.vista === 'roles') this.pintarRoles();
                else if (this.vista === 'auditoria') this.cargarAuditoria();
                else this.pintarUsuarios();
            } catch (e) {
                this.cuerpo.innerHTML = '';
                this.cuerpo.appendChild(el('div', { class: 'seg-caja' }, [
                    el('div', { class: 'seg-vacio' }, [
                        icono('fa-lock'),
                        el('b', { text: 'No se pudo cargar el módulo de seguridad' }),
                        el('p', { text: e.message || 'Verifica tus permisos o vuelve a iniciar sesión.' })
                    ])
                ]));
            } finally {
                this.cargando = false;
                if (this.btnRecargar) this.btnRecargar.classList.remove('seg-girando');
            }
        },

        // ====================================================== VISTA USUARIOS
        pintarUsuarios: function () {
            const self = this;
            this.cuerpo.innerHTML = '';

            const total = this.usuarios.length;
            const activosWeb = this.usuarios.filter(function (u) { return u.activo && u.permite_web; }).length;
            const soloApp = this.usuarios.filter(function (u) { return u.activo && !u.permite_web; }).length;
            const inactivos = this.usuarios.filter(function (u) { return !u.activo; }).length;

            // KPIs
            const kpis = el('div', { class: 'seg-kpis' }, [
                this.crearKpi('todos', 'fa-users', '#eff6ff', '#2563eb', total, 'Total de cuentas'),
                this.crearKpi('web', 'fa-desktop', '#dcfce7', '#16a34a', activosWeb, 'Activos en Panel Web'),
                this.crearKpi('app', 'fa-mobile-screen', '#f1f5f9', '#475569', soloApp, 'Operarios (Solo App)'),
                this.crearKpi('inactivos', 'fa-user-slash', '#fef2f2', '#dc2626', inactivos, 'Cuentas desactivadas')
            ]);
            this.cuerpo.appendChild(kpis);

            // Barra de filtros
            const inpBuscar = el('input', {
                type: 'text',
                placeholder: 'Buscar por usuario, nombre de empleado o DNI…',
                value: this.filtroTexto,
                oninput: function () { self.filtroTexto = this.value; self.pintarTablaUsuarios(); }
            });

            const selRol = el('select', {
                class: 'seg-sel',
                onchange: function () { self.filtroRol = this.value; self.pintarTablaUsuarios(); }
            }, [el('option', { value: '', text: 'Todos los roles' })].concat(
                this.roles.map(function (r) {
                    return el('option', { value: String(r.id_rol), text: r.nombre, selected: String(r.id_rol) === String(self.filtroRol) });
                })
            ));

            this.cuerpo.appendChild(el('div', { class: 'seg-barra' }, [
                el('div', { class: 'seg-buscar' }, [icono('fa-magnifying-glass'), inpBuscar]),
                selRol
            ]));

            this.contTablaUsuarios = el('div', { class: 'seg-caja' });
            this.cuerpo.appendChild(this.contTablaUsuarios);
            this.pintarTablaUsuarios();
        },

        crearKpi: function (clave, fa, bg, color, valor, texto) {
            const self = this;
            return el('div', {
                class: 'seg-kpi' + (this.filtroTipo === clave ? ' seg-activo' : ''),
                onclick: function () {
                    self.filtroTipo = clave;
                    self.pintarUsuarios();
                }
            }, [
                el('div', { class: 'seg-kpi-ico', style: 'background:' + bg + ';color:' + color }, [icono(fa)]),
                el('div', {}, [el('b', { text: String(valor) }), el('span', { text: texto })])
            ]);
        },

        pintarTablaUsuarios: function () {
            const self = this;
            if (!this.contTablaUsuarios) return;
            this.contTablaUsuarios.innerHTML = '';

            const q = (this.filtroTexto || '').trim().toLowerCase();
            const modNombres = {};
            this.catalogo.modulos.forEach(function (m) { modNombres[m.clave] = m.nombre; });
            const areaNombres = {};
            this.catalogo.areas.forEach(function (a) { areaNombres[a.clave] = a.nombre; });

            const filtrados = this.usuarios.filter(function (u) {
                if (self.filtroTipo === 'web' && !(u.activo && u.permite_web)) return false;
                if (self.filtroTipo === 'app' && !(u.activo && !u.permite_web)) return false;
                if (self.filtroTipo === 'inactivos' && u.activo) return false;
                if (self.filtroRol && String(u.id_rol || '') !== String(self.filtroRol)) return false;
                if (q) {
                    const txt = (u.user + ' ' + u.empleado_nombre + ' ' + u.empleado_dni + ' ' + u.rol_nombre).toLowerCase();
                    if (txt.indexOf(q) === -1) return false;
                }
                return true;
            });

            if (!filtrados.length) {
                this.contTablaUsuarios.appendChild(el('div', { class: 'seg-vacio' }, [
                    icono('fa-user-magnifying-glass'),
                    el('b', { text: 'No se encontraron usuarios con esos filtros' }),
                    el('p', { text: 'Prueba cambiando la búsqueda o crea un nuevo usuario con el botón superior.' })
                ]));
                return;
            }

            const tbody = el('tbody');
            filtrados.forEach(function (u) {
                const overridesCnt = Object.keys(u.overrides || {}).length;
                const chipsMod = [];
                if (!u.activo) {
                    chipsMod.push(el('span', { class: 'seg-pill seg-pill-off', text: 'Bloqueado' }));
                } else if (!u.permite_web) {
                    chipsMod.push(el('span', { class: 'seg-chip', text: 'Sin acceso al panel web' }));
                } else if (u.es_superadmin) {
                    chipsMod.push(el('span', { class: 'seg-chip seg-chip-mas', text: 'Acceso total (todos los módulos)' }));
                } else if (!u.modulos_activos.length) {
                    chipsMod.push(el('span', { class: 'seg-pill seg-pill-warn', text: 'Sin módulos asignados' }));
                } else {
                    u.modulos_activos.slice(0, 3).forEach(function (mc) {
                        chipsMod.push(el('span', { class: 'seg-chip', text: modNombres[mc] || mc }));
                    });
                    if (u.modulos_activos.length > 3) {
                        chipsMod.push(el('span', { class: 'seg-chip seg-chip-mas', text: '+' + (u.modulos_activos.length - 3) + ' más' }));
                    }
                    if (overridesCnt > 0) {
                        chipsMod.push(el('span', { class: 'seg-chip seg-chip-extra', text: overridesCnt + ' ajuste' + (overridesCnt === 1 ? '' : 's') }));
                    }
                }

                const chipsArea = [];
                if (u.todas_areas) {
                    chipsArea.push(el('span', { class: 'seg-chip seg-chip-mas', text: 'Todas las áreas' }));
                } else if (u.areas && u.areas.length) {
                    u.areas.slice(0, 2).forEach(function (ac) {
                        chipsArea.push(el('span', { class: 'seg-chip', text: (areaNombres[ac] || ac).split('(')[0].trim() }));
                    });
                    if (u.areas.length > 2) {
                        chipsArea.push(el('span', { class: 'seg-chip seg-chip-mas', text: '+' + (u.areas.length - 2) }));
                    }
                } else {
                    chipsArea.push(el('span', { style: 'font-size:.74rem;color:#94a3b8;', text: '—' }));
                }

                const tr = el('tr', { class: u.activo ? '' : 'seg-inactivo' }, [
                    el('td', {}, [
                        el('div', { class: 'seg-usr' }, [
                            el('div', { class: 'seg-av', style: 'background:' + (u.rol_color || '#2563eb') }, [
                                iniciales(u.empleado_nombre || u.user)
                            ]),
                            el('div', {}, [
                                el('b', { text: u.user }),
                                el('span', { text: u.empleado_nombre ? (u.empleado_nombre + (u.empleado_dni ? ' · ' + u.empleado_dni : '')) : 'Sin empleado vinculado' })
                            ])
                        ])
                    ]),
                    el('td', {}, [
                        el('span', {
                            class: 'seg-pill',
                            style: 'background:' + (u.rol_color || '#64748b') + '18;color:' + (u.rol_color || '#475569') + ';border-color:' + (u.rol_color || '#cbd5e1') + '44',
                            text: u.rol_nombre
                        })
                    ]),
                    el('td', {}, [
                        el('div', { style: 'display:flex;gap:5px;flex-wrap:wrap;' }, [
                            el('span', { class: 'seg-pill ' + (u.permite_web ? 'seg-pill-web' : 'seg-pill-app') }, [
                                icono(u.permite_web ? 'fa-globe' : 'fa-mobile-screen'),
                                u.permite_web ? 'Panel Web' : 'Solo App'
                            ]),
                            el('span', { class: 'seg-pill ' + (u.activo ? 'seg-pill-ok' : 'seg-pill-off'), text: u.activo ? 'Activo' : 'Inactivo' })
                        ])
                    ]),
                    el('td', {}, [el('div', { class: 'seg-chips' }, chipsMod)]),
                    el('td', {}, [el('div', { class: 'seg-chips' }, chipsArea)]),
                    el('td', { style: 'text-align:right;white-space:nowrap;' }, [
                        el('button', {
                            type: 'button',
                            class: 'seg-btn seg-chico seg-prim',
                            onclick: function () { self.abrirModalEditarUsuario(u); }
                        }, [icono('fa-sliders'), 'Permisos'])
                    ])
                ]);
                tbody.appendChild(tr);
            });

            const tabla = el('table', { class: 'seg-tabla' }, [
                el('thead', {}, [
                    el('tr', {}, [
                        el('th', { text: 'Usuario / Empleado' }),
                        el('th', { text: 'Rol' }),
                        el('th', { text: 'Acceso y Estado' }),
                        el('th', { text: 'Módulos habilitados' }),
                        el('th', { text: 'Áreas' }),
                        el('th', { style: 'text-align:right;', text: 'Acción' })
                    ])
                ]),
                tbody
            ]);
            this.contTablaUsuarios.appendChild(el('div', { class: 'seg-tabla-scroll' }, [tabla]));
        },

        // ========================================= MODAL CONFIGURAR USUARIO
        abrirModalEditarUsuario: function (u) {
            const self = this;
            const estado = {
                id_rol: u.id_rol || (this.roles[0] ? this.roles[0].id_rol : null),
                id_empleado: u.id_empleado || '',
                activo: !!u.activo,
                permite_web: !!u.permite_web,
                todas_areas: !!u.todas_areas,
                solo_cargas: !!u.solo_cargas,
                areas: new Set(u.areas || []),
                overrides: Object.assign({}, u.overrides || {}),
                password: '',
                filtroMod: ''
            };

            function rolActual() {
                return self.roles.find(function (r) { return String(r.id_rol) === String(estado.id_rol); }) || null;
            }

            const contModulos = el('div', { style: 'display:flex;flex-direction:column;gap:12px;' });
            const contAreas = el('div', { class: 'seg-areas-grid' });
            const lblResumen = el('span', { style: 'font-size:.76rem;font-weight:700;color:#2563eb;' });

            function pintarAreas() {
                contAreas.innerHTML = '';
                const r = rolActual();
                const todas = estado.todas_areas || (r && r.es_superadmin);
                self.catalogo.areas.forEach(function (a) {
                    const activo = todas || estado.areas.has(a.clave);
                    const b = el('button', {
                        type: 'button',
                        class: 'seg-area-chip' + (activo ? ' seg-on' : ''),
                        disabled: todas,
                        onclick: function () {
                            if (estado.areas.has(a.clave)) estado.areas.delete(a.clave);
                            else estado.areas.add(a.clave);
                            pintarAreas();
                        }
                    }, [icono(activo ? 'fa-circle-check' : 'fa-circle'), a.nombre]);
                    contAreas.appendChild(b);
                });
            }

            function pintarMatrizUsuario() {
                contModulos.innerHTML = '';
                const r = rolActual();
                if (r && r.es_superadmin) {
                    lblResumen.textContent = 'Super Administrador · Acceso total garantizado';
                    contModulos.appendChild(el('div', { class: 'seg-info-banner' }, [
                        icono('fa-crown'),
                        el('span', { text: 'Este rol es Super Administrador: tiene acceso automático e irrestricto a todos los módulos, acciones y áreas del sistema.' })
                    ]));
                    return;
                }

                const baseSet = new Set((r && r.permisos) || []);
                let totEf = 0;
                let totMods = 0;
                self.catalogo.modulos.forEach(function (m) {
                    let modOn = false;
                    m.permisos.forEach(function (p) {
                        const ov = estado.overrides[p.codigo];
                        const on = ov === 'ALLOW' ? true : (ov === 'DENY' ? false : baseSet.has(p.codigo));
                        if (on) totEf++;
                        if (on && p.es_acceso_modulo) modOn = true;
                    });
                    if (modOn) totMods++;
                });
                const ovCount = Object.keys(estado.overrides).length;
                lblResumen.textContent = totMods + ' módulos activos · ' + totEf + ' permisos efectivos' + (ovCount ? ' · ' + ovCount + ' personalizados' : '');

                const q = (estado.filtroMod || '').trim().toLowerCase();
                const porCat = {};
                self.catalogo.modulos.forEach(function (m) {
                    if (q && (m.nombre + ' ' + m.descripcion + ' ' + m.categoria).toLowerCase().indexOf(q) === -1) return;
                    (porCat[m.categoria] = porCat[m.categoria] || []).push(m);
                });

                Object.keys(porCat).forEach(function (cat) {
                    const grid = el('div', { class: 'seg-mods-grid' });
                    porCat[cat].forEach(function (m) {
                        const filas = [];
                        let modActivo = false;
                        m.permisos.forEach(function (p) {
                            const heredaSi = baseSet.has(p.codigo);
                            const ov = estado.overrides[p.codigo] || 'ROL';
                            const efectivo = ov === 'ALLOW' ? true : (ov === 'DENY' ? false : heredaSi);
                            if (efectivo && p.es_acceso_modulo) modActivo = true;

                            const btnRol = el('button', {
                                type: 'button',
                                class: ov === 'ROL' ? (heredaSi ? 'st-rol-si' : 'st-rol-no') : '',
                                title: 'Heredar del rol (' + (heredaSi ? 'Sí' : 'No') + ')',
                                text: 'Rol (' + (heredaSi ? 'Sí' : 'No') + ')',
                                onclick: function () { delete estado.overrides[p.codigo]; pintarMatrizUsuario(); }
                            });
                            const btnSi = el('button', {
                                type: 'button',
                                class: ov === 'ALLOW' ? 'st-allow' : '',
                                title: 'Permitir expresamente a este usuario',
                                text: 'Permitir',
                                onclick: function () { estado.overrides[p.codigo] = 'ALLOW'; pintarMatrizUsuario(); }
                            });
                            const btnNo = el('button', {
                                type: 'button',
                                class: ov === 'DENY' ? 'st-deny' : '',
                                title: 'Bloquear expresamente a este usuario',
                                text: 'Bloquear',
                                onclick: function () { estado.overrides[p.codigo] = 'DENY'; pintarMatrizUsuario(); }
                            });

                            filas.push(el('div', { class: 'seg-perm-fila' }, [
                                el('div', { class: 'seg-perm-txt' }, [
                                    el('span', { text: p.etiqueta }),
                                    el('em', { text: p.descripcion })
                                ]),
                                el('div', { class: 'seg-tri' }, [btnRol, btnSi, btnNo])
                            ]));
                        });

                        grid.appendChild(el('div', { class: 'seg-mod-card' + (modActivo ? ' seg-mod-on' : '') }, [
                            el('div', { class: 'seg-mod-top' }, [
                                el('div', { class: 'seg-mod-ico' }, [icono(m.icono || 'fa-cube')]),
                                el('div', {}, [el('b', { text: m.nombre }), el('small', { text: m.descripcion })])
                            ])
                        ].concat(filas)));
                    });

                    contModulos.appendChild(el('div', { class: 'seg-cat' }, [
                        el('div', { class: 'seg-cat-cab' }, [el('h4', { text: cat })]),
                        grid
                    ]));
                });
            }

            // Controles de cabecera del modal
            const selRol = el('select', {
                class: 'seg-sel',
                onchange: function () {
                    estado.id_rol = Number(this.value);
                    pintarAreas();
                    pintarMatrizUsuario();
                }
            }, this.roles.map(function (r) {
                return el('option', { value: String(r.id_rol), text: r.nombre, selected: String(r.id_rol) === String(estado.id_rol) });
            }));

            const selEmp = el('select', {
                class: 'seg-sel',
                onchange: function () { estado.id_empleado = this.value; }
            }, [el('option', { value: '', text: '-- Sin empleado vinculado --' })].concat(
                this.empleados.map(function (e) {
                    return el('option', {
                        value: String(e.id_empleado),
                        text: e.nombre + (e.dni ? ' (' + e.dni + ')' : '') + (e.area ? ' · ' + e.area : ''),
                        selected: String(e.id_empleado) === String(estado.id_empleado)
                    });
                })
            ));

            const inpClave = el('input', {
                type: 'password',
                class: 'seg-txt',
                placeholder: 'Dejar vacío para mantener la actual',
                autocomplete: 'new-password',
                oninput: function () { estado.password = this.value; }
            });

            function crearSwitchBox(titulo, desc, inicial, onChange) {
                const chk = el('input', {
                    type: 'checkbox',
                    checked: inicial,
                    onchange: function () { onChange(this.checked); }
                });
                return el('label', { class: 'seg-toggle-box' }, [
                    el('div', {}, [el('b', { text: titulo }), el('small', { text: desc })]),
                    el('span', { class: 'seg-sw' }, [chk, el('span', { class: 'seg-sw-track' })])
                ]);
            }

            const nodos = [
                el('div', { class: 'seg-modal-sec' }, [
                    el('div', { class: 'seg-sec-tit' }, [el('span', { text: '1. Rol y datos de cuenta' })]),
                    el('div', { class: 'seg-form-row' }, [
                        el('div', { class: 'seg-campo' }, [el('label', { text: 'Rol asignado' }), selRol]),
                        el('div', { class: 'seg-campo' }, [el('label', { text: 'Empleado vinculado' }), selEmp]),
                        el('div', { class: 'seg-campo' }, [el('label', { text: 'Restablecer contraseña (opcional)' }), inpClave])
                    ]),
                    el('div', { class: 'seg-toggles' }, [
                        crearSwitchBox('Cuenta activa', 'Si se apaga, el usuario no podrá entrar al sistema.', estado.activo, function (v) { estado.activo = v; }),
                        crearSwitchBox('Acceso al Panel Web', 'Desactívalo para cuentas exclusivas de App Móvil.', estado.permite_web, function (v) { estado.permite_web = v; }),
                        crearSwitchBox('Producción: Solo Cargas', 'Muestra únicamente asignación de cargas en Gerencia.', estado.solo_cargas, function (v) { estado.solo_cargas = v; })
                    ])
                ]),
                el('div', { class: 'seg-modal-sec' }, [
                    el('div', { class: 'seg-sec-tit' }, [
                        el('span', { text: '2. Áreas autorizadas (Asistencias, Alertas y Control)' }),
                        el('label', { style: 'display:inline-flex;align-items:center;gap:8px;font-size:.76rem;font-weight:600;color:#1e293b;text-transform:none;letter-spacing:0;cursor:pointer;' }, [
                            el('input', {
                                type: 'checkbox',
                                checked: estado.todas_areas,
                                onchange: function () { estado.todas_areas = this.checked; pintarAreas(); }
                            }),
                            'Todas las áreas'
                        ])
                    ]),
                    contAreas
                ]),
                el('div', { class: 'seg-modal-sec' }, [
                    el('div', { class: 'seg-sec-tit' }, [
                        el('span', { text: '3. Acceso por módulo y ajustes puntuales' }),
                        el('div', { style: 'display:flex;align-items:center;gap:10px;flex-wrap:wrap;' }, [
                            lblResumen,
                            el('button', {
                                type: 'button',
                                class: 'seg-btn seg-chico',
                                onclick: function () { estado.overrides = {}; pintarMatrizUsuario(); }
                            }, [icono('fa-rotate-left'), 'Usar solo permisos del rol'])
                        ])
                    ]),
                    el('div', { class: 'seg-buscar' }, [
                        icono('fa-magnifying-glass'),
                        el('input', {
                            type: 'text',
                            placeholder: 'Filtrar módulos por nombre o categoría…',
                            oninput: function () { estado.filtroMod = this.value; pintarMatrizUsuario(); }
                        })
                    ]),
                    contModulos
                ])
            ];

            pintarAreas();
            pintarMatrizUsuario();

            this.abrirModal(
                'Configurar accesos: ' + u.user,
                u.empleado_nombre ? ('Empleado: ' + u.empleado_nombre) : 'Cuenta sin empleado vinculado',
                nodos,
                'Guardar permisos',
                async function () {
                    const r = await pedir('/api/seguridad/usuarios/' + u.id_usuario, {
                        method: 'PUT',
                        body: JSON.stringify({
                            id_rol: estado.id_rol,
                            id_empleado: estado.id_empleado || null,
                            activo: estado.activo,
                            permite_web: estado.permite_web,
                            todas_areas: estado.todas_areas,
                            solo_cargas: estado.solo_cargas,
                            areas: Array.from(estado.areas),
                            overrides: estado.overrides,
                            password: estado.password || undefined
                        })
                    });
                    self.toast(r.mensaje || 'Permisos actualizados', 'ok');
                    await self.recargarTodo();
                },
                false
            );
        },

        // ========================================= MODAL NUEVO USUARIO
        abrirModalNuevoUsuario: function () {
            const self = this;
            const estado = {
                user: '',
                password: '',
                id_rol: this.roles.find(function (r) { return r.codigo === 'ANALISTA'; })?.id_rol || (this.roles[0]?.id_rol || null),
                id_empleado: '',
                permite_web: true,
                todas_areas: false,
                areas: new Set()
            };

            const contAreas = el('div', { class: 'seg-areas-grid' });
            function pintarAreas() {
                contAreas.innerHTML = '';
                self.catalogo.areas.forEach(function (a) {
                    const on = estado.todas_areas || estado.areas.has(a.clave);
                    contAreas.appendChild(el('button', {
                        type: 'button',
                        class: 'seg-area-chip' + (on ? ' seg-on' : ''),
                        disabled: estado.todas_areas,
                        onclick: function () {
                            if (estado.areas.has(a.clave)) estado.areas.delete(a.clave);
                            else estado.areas.add(a.clave);
                            pintarAreas();
                        }
                    }, [icono(on ? 'fa-circle-check' : 'fa-circle'), a.nombre]));
                });
            }

            const chkWeb = el('input', {
                type: 'checkbox',
                checked: true,
                onchange: function () { estado.permite_web = this.checked; }
            });

            const selRol = el('select', {
                class: 'seg-sel',
                onchange: function () {
                    estado.id_rol = Number(this.value);
                    const r = self.roles.find(function (x) { return x.id_rol === estado.id_rol; });
                    if (r && r.codigo === 'OPERARIO') {
                        estado.permite_web = false;
                        chkWeb.checked = false;
                    }
                }
            }, this.roles.map(function (r) {
                return el('option', { value: String(r.id_rol), text: r.nombre, selected: String(r.id_rol) === String(estado.id_rol) });
            }));

            const selEmp = el('select', {
                class: 'seg-sel',
                onchange: function () { estado.id_empleado = this.value; }
            }, [el('option', { value: '', text: '-- Sin empleado vinculado --' })].concat(
                this.empleados.map(function (e) {
                    return el('option', { value: String(e.id_empleado), text: e.nombre + (e.dni ? ' (' + e.dni + ')' : '') });
                })
            ));

            pintarAreas();

            const nodos = [
                el('div', { class: 'seg-form-row' }, [
                    el('div', { class: 'seg-campo' }, [
                        el('label', { text: 'Usuario de acceso *' }),
                        el('input', { type: 'text', class: 'seg-txt', placeholder: 'ej. jperez', oninput: function () { estado.user = this.value; } })
                    ]),
                    el('div', { class: 'seg-campo' }, [
                        el('label', { text: 'Contraseña *' }),
                        el('input', { type: 'password', class: 'seg-txt', placeholder: 'Mínimo 4 caracteres', autocomplete: 'new-password', oninput: function () { estado.password = this.value; } })
                    ])
                ]),
                el('div', { class: 'seg-form-row' }, [
                    el('div', { class: 'seg-campo' }, [el('label', { text: 'Rol inicial *' }), selRol]),
                    el('div', { class: 'seg-campo' }, [el('label', { text: 'Empleado vinculado' }), selEmp])
                ]),
                el('div', { class: 'seg-toggles' }, [
                    el('label', { class: 'seg-toggle-box' }, [
                        el('div', {}, [el('b', { text: 'Permitir ingreso Web' }), el('small', { text: 'Apagar si es operario solo App.' })]),
                        el('span', { class: 'seg-sw' }, [chkWeb, el('span', { class: 'seg-sw-track' })])
                    ]),
                    el('label', { class: 'seg-toggle-box' }, [
                        el('div', {}, [el('b', { text: 'Todas las áreas' }), el('small', { text: 'Para RRHH o administradores.' })]),
                        el('span', { class: 'seg-sw' }, [
                            el('input', { type: 'checkbox', onchange: function () { estado.todas_areas = this.checked; pintarAreas(); } }),
                            el('span', { class: 'seg-sw-track' })
                        ])
                    ])
                ]),
                el('div', { class: 'seg-modal-sec' }, [
                    el('div', { class: 'seg-sec-tit' }, [el('span', { text: 'Áreas asignadas (opcional)' })]),
                    contAreas
                ])
            ];

            this.abrirModal(
                'Crear nuevo usuario',
                'El usuario heredará solo los módulos del rol elegido (cerrado por defecto).',
                nodos,
                'Crear usuario',
                async function () {
                    const r = await pedir('/api/seguridad/usuarios', {
                        method: 'POST',
                        body: JSON.stringify({
                            user: estado.user,
                            password: estado.password,
                            id_rol: estado.id_rol,
                            id_empleado: estado.id_empleado || null,
                            permite_web: estado.permite_web,
                            todas_areas: estado.todas_areas,
                            areas: Array.from(estado.areas)
                        })
                    });
                    self.toast(r.mensaje || 'Usuario creado', 'ok');
                    await self.recargarTodo();
                },
                true
            );
        },

        // ========================================================= VISTA ROLES
        pintarRoles: function () {
            const self = this;
            this.cuerpo.innerHTML = '';

            if (!this.roles.length) {
                this.cuerpo.appendChild(el('div', { class: 'seg-caja' }, [
                    el('div', { class: 'seg-vacio' }, [icono('fa-shield-halved'), el('b', { text: 'No hay roles configurados' })])
                ]));
                return;
            }

            const rolSel = this.roles.find(function (r) { return r.id_rol === self.rolSelId; }) || this.roles[0];
            this.rolSelId = rolSel.id_rol;

            const lista = el('div', { class: 'seg-roles-lista' });
            this.roles.forEach(function (r) {
                lista.appendChild(el('div', {
                    class: 'seg-rol-card' + (r.id_rol === rolSel.id_rol ? ' seg-activo' : ''),
                    onclick: function () { self.rolSelId = r.id_rol; self.pintarRoles(); }
                }, [
                    el('div', { class: 'seg-rol-top' }, [
                        el('span', { class: 'seg-rol-dot', style: 'background:' + (r.color || '#2563eb') }),
                        el('b', { text: r.nombre }),
                        r.es_superadmin ? el('span', { class: 'seg-pill seg-pill-web', text: 'Total' }) : null
                    ]),
                    r.descripcion ? el('p', { text: r.descripcion }) : null,
                    el('div', { class: 'seg-rol-meta' }, [
                        el('span', {}, [icono('fa-users'), ' ' + r.total_usuarios + ' usuario' + (r.total_usuarios === 1 ? '' : 's')]),
                        el('span', { text: '·' }),
                        el('span', {}, [icono('fa-key'), ' ' + r.total_permisos + ' permisos'])
                    ])
                ]));
            });

            // Editor del rol seleccionado
            const borrador = {
                nombre: rolSel.nombre,
                descripcion: rolSel.descripcion || '',
                color: rolSel.color || '#2563eb',
                permisos: new Set(rolSel.permisos || [])
            };

            const panel = el('div', { class: 'seg-panel' });
            const contMatriz = el('div', { style: 'display:flex;flex-direction:column;gap:12px;' });
            const lblCont = el('span', { style: 'font-size:.78rem;font-weight:700;color:#0891b2;' });
            let filtroModTxt = '';

            function pintarMatrizRol() {
                contMatriz.innerHTML = '';
                lblCont.textContent = rolSel.es_superadmin
                    ? 'Todos los permisos activos'
                    : (borrador.permisos.size + ' de ' + (self.catalogo.total_permisos || 0) + ' permisos');

                if (rolSel.es_superadmin) {
                    contMatriz.appendChild(el('div', { class: 'seg-info-banner' }, [
                        icono('fa-crown'),
                        el('span', { text: 'El rol Super Administrador siempre conserva acceso completo a todos los módulos vigentes y no puede quedar restringido.' })
                    ]));
                }

                const qMod = filtroModTxt.trim().toLowerCase();
                const porCat = {};
                self.catalogo.modulos.forEach(function (m) {
                    if (qMod) {
                        const hay = (m.nombre + ' ' + m.descripcion + ' ' + m.categoria + ' ' +
                            m.permisos.map(function (p) { return p.etiqueta + ' ' + p.descripcion + ' ' + p.codigo; }).join(' ')).toLowerCase();
                        if (hay.indexOf(qMod) === -1) return;
                    }
                    (porCat[m.categoria] = porCat[m.categoria] || []).push(m);
                });

                Object.keys(porCat).forEach(function (cat) {
                    const mods = porCat[cat];
                    const codsCat = [];
                    mods.forEach(function (m) { m.permisos.forEach(function (p) { codsCat.push(p.codigo); }); });

                    const grid = el('div', { class: 'seg-mods-grid' });
                    mods.forEach(function (m) {
                        const modOn = m.permisos.some(function (p) { return rolSel.es_superadmin || borrador.permisos.has(p.codigo); });
                        const permBase = m.permisos.find(function (x) { return x.es_acceso_modulo; }) || m.permisos[0];
                        const filas = m.permisos.map(function (p) {
                            const checked = rolSel.es_superadmin || borrador.permisos.has(p.codigo);
                            const chk = el('input', {
                                type: 'checkbox',
                                checked: checked,
                                disabled: rolSel.es_superadmin,
                                onchange: function () {
                                    if (this.checked) {
                                        borrador.permisos.add(p.codigo);
                                        if (permBase && p.codigo !== permBase.codigo) {
                                            borrador.permisos.add(permBase.codigo);
                                        }
                                    } else {
                                        borrador.permisos.delete(p.codigo);
                                        if (permBase && p.codigo === permBase.codigo) {
                                            m.permisos.forEach(function (x) { borrador.permisos.delete(x.codigo); });
                                        }
                                    }
                                    pintarMatrizRol();
                                }
                            });
                            return el('label', { class: 'seg-perm-fila', style: 'cursor:pointer;' }, [
                                el('div', { class: 'seg-perm-txt' }, [
                                    el('span', { text: p.etiqueta }),
                                    el('em', { text: p.descripcion })
                                ]),
                                el('span', { class: 'seg-sw' }, [chk, el('span', { class: 'seg-sw-track' })])
                            ]);
                        });

                        grid.appendChild(el('div', { class: 'seg-mod-card' + (modOn ? ' seg-mod-on' : '') }, [
                            el('div', { class: 'seg-mod-top' }, [
                                el('div', { class: 'seg-mod-ico' }, [icono(m.icono || 'fa-cube')]),
                                el('div', {}, [el('b', { text: m.nombre }), el('small', { text: m.descripcion })])
                            ])
                        ].concat(filas)));
                    });

                    const accionesCat = rolSel.es_superadmin ? null : el('div', { style: 'display:flex;gap:6px;' }, [
                        el('button', {
                            type: 'button',
                            class: 'seg-btn seg-chico',
                            text: 'Activar grupo',
                            onclick: function () { codsCat.forEach(function (c) { borrador.permisos.add(c); }); pintarMatrizRol(); }
                        }),
                        el('button', {
                            type: 'button',
                            class: 'seg-btn seg-chico',
                            text: 'Desactivar',
                            onclick: function () { codsCat.forEach(function (c) { borrador.permisos.delete(c); }); pintarMatrizRol(); }
                        })
                    ]);

                    contMatriz.appendChild(el('div', { class: 'seg-cat' }, [
                        el('div', { class: 'seg-cat-cab' }, [el('h4', { text: cat }), accionesCat]),
                        grid
                    ]));
                });
            }

            const coloresBox = el('div', { class: 'seg-colores' });
            function pintarColores() {
                coloresBox.innerHTML = '';
                const actual = String(borrador.color || '#2563eb').toLowerCase();
                COLORES_ROL.forEach(function (c) {
                    coloresBox.appendChild(el('button', {
                        type: 'button',
                        class: 'seg-color-btn' + (actual === c.toLowerCase() ? ' seg-sel-c' : ''),
                        style: 'background:' + c,
                        title: c,
                        onclick: function () { borrador.color = c; pintarColores(); }
                    }));
                });
                const inpCustom = el('input', {
                    type: 'color',
                    value: /^#[0-9a-f]{6}$/i.test(actual) ? actual : '#2563eb',
                    oninput: function () { borrador.color = this.value; pintarColores(); }
                });
                coloresBox.appendChild(el('label', { class: 'seg-color-custom', title: 'Elegir cualquier color personalizado' }, [
                    inpCustom,
                    el('span', { text: 'Otro' })
                ]));
            }
            pintarColores();

            const btnGuardar = el('button', {
                type: 'button',
                class: 'seg-btn seg-prim',
                onclick: async function () {
                    btnGuardar.disabled = true;
                    try {
                        const r = await pedir('/api/seguridad/roles/' + rolSel.id_rol, {
                            method: 'PUT',
                            body: JSON.stringify({
                                nombre: borrador.nombre,
                                descripcion: borrador.descripcion,
                                color: borrador.color,
                                permisos: Array.from(borrador.permisos)
                            })
                        });
                        self.toast(r.mensaje || 'Rol guardado', 'ok');
                        await self.recargarTodo();
                    } catch (e) {
                        self.toast(e.message || 'No se pudo guardar el rol', 'mal');
                        btnGuardar.disabled = false;
                    }
                }
            }, [icono('fa-floppy-disk'), 'Guardar cambios del rol']);

            const btnEliminar = (!rolSel.es_sistema && !rolSel.es_superadmin)
                ? el('button', {
                    type: 'button',
                    class: 'seg-btn seg-peligro',
                    onclick: async function () {
                        if (!confirm('¿Eliminar el rol "' + rolSel.nombre + '"? Esta acción no se puede deshacer.')) return;
                        try {
                            const r = await pedir('/api/seguridad/roles/' + rolSel.id_rol, { method: 'DELETE' });
                            self.toast(r.mensaje || 'Rol eliminado', 'ok');
                            self.rolSelId = null;
                            await self.recargarTodo();
                        } catch (e) {
                            self.toast(e.message || 'No se pudo eliminar', 'mal');
                        }
                    }
                }, [icono('fa-trash'), 'Eliminar'])
                : null;

            panel.appendChild(el('div', { class: 'seg-panel-cab' }, [
                el('div', {}, [
                    el('h3', { style: 'margin:0;font-size:1.05rem;color:#0f172a;', text: rolSel.nombre }),
                    el('span', { style: 'font-size:.74rem;color:#64748b;', text: 'Código: ' + rolSel.codigo + ' · ' + rolSel.total_usuarios + ' usuario(s) asignado(s)' })
                ]),
                el('div', { style: 'display:flex;gap:8px;flex-wrap:wrap;align-items:center;' }, [lblCont, btnEliminar, btnGuardar])
            ]));

            panel.appendChild(el('div', { class: 'seg-form-row' }, [
                el('div', { class: 'seg-campo' }, [
                    el('label', { text: 'Nombre del rol' }),
                    el('input', { type: 'text', class: 'seg-txt', value: borrador.nombre, oninput: function () { borrador.nombre = this.value; } })
                ]),
                el('div', { class: 'seg-campo' }, [
                    el('label', { text: 'Descripción' }),
                    el('input', { type: 'text', class: 'seg-txt', value: borrador.descripcion, placeholder: '¿Qué perfil usa este rol?', oninput: function () { borrador.descripcion = this.value; } })
                ]),
                el('div', { class: 'seg-campo' }, [
                    el('label', { text: 'Color identificador' }),
                    coloresBox
                ])
            ]));

            panel.appendChild(el('div', { class: 'seg-buscar', style: 'max-width:380px;' }, [
                icono('fa-magnifying-glass'),
                el('input', {
                    type: 'text',
                    placeholder: 'Filtrar módulos o permisos (ej. Equipos Móviles, DBF)...',
                    oninput: function () { filtroModTxt = this.value; pintarMatrizRol(); }
                })
            ]));

            pintarMatrizRol();
            panel.appendChild(contMatriz);

            this.cuerpo.appendChild(el('div', { class: 'seg-roles-grid' }, [lista, panel]));
        },

        abrirModalNuevoRol: function () {
            const self = this;
            const borrador = { nombre: '', descripcion: '', color: '#2563eb' };
            const coloresBox = el('div', { class: 'seg-colores' });
            function pintarColores() {
                coloresBox.innerHTML = '';
                const actual = String(borrador.color || '#2563eb').toLowerCase();
                COLORES_ROL.forEach(function (c) {
                    coloresBox.appendChild(el('button', {
                        type: 'button',
                        class: 'seg-color-btn' + (actual === c.toLowerCase() ? ' seg-sel-c' : ''),
                        style: 'background:' + c,
                        title: c,
                        onclick: function () { borrador.color = c; pintarColores(); }
                    }));
                });
                const inpCustom = el('input', {
                    type: 'color',
                    value: /^#[0-9a-f]{6}$/i.test(actual) ? actual : '#2563eb',
                    oninput: function () { borrador.color = this.value; pintarColores(); }
                });
                coloresBox.appendChild(el('label', { class: 'seg-color-custom', title: 'Elegir cualquier color personalizado' }, [
                    inpCustom,
                    el('span', { text: 'Otro' })
                ]));
            }
            pintarColores();

            this.abrirModal(
                'Crear nuevo rol',
                'Después de crearlo podrás activar o desactivar cada módulo en su matriz.',
                [
                    el('div', { class: 'seg-campo' }, [
                        el('label', { text: 'Nombre del rol *' }),
                        el('input', { type: 'text', class: 'seg-txt', placeholder: 'ej. Supervisor de Lecturas', oninput: function () { borrador.nombre = this.value; } })
                    ]),
                    el('div', { class: 'seg-campo' }, [
                        el('label', { text: 'Descripción' }),
                        el('input', { type: 'text', class: 'seg-txt', placeholder: 'Describe brevemente el alcance de este rol', oninput: function () { borrador.descripcion = this.value; } })
                    ]),
                    el('div', { class: 'seg-campo' }, [
                        el('label', { text: 'Color' }),
                        coloresBox
                    ])
                ],
                'Crear rol',
                async function () {
                    const r = await pedir('/api/seguridad/roles', {
                        method: 'POST',
                        body: JSON.stringify({
                            nombre: borrador.nombre,
                            descripcion: borrador.descripcion,
                            color: borrador.color,
                            permisos: []
                        })
                    });
                    self.rolSelId = r.id_rol;
                    self.toast(r.mensaje || 'Rol creado', 'ok');
                    await self.recargarTodo();
                },
                true
            );
        },

        // ===================================================== VISTA AUDITORÍA
        cargarAuditoria: async function () {
            const self = this;
            this.cuerpo.innerHTML = '';
            try {
                const r = await pedir('/api/seguridad/auditoria?tipo=' + encodeURIComponent(this.filtroAudit));
                this.auditoria = r.eventos || [];
                this.pintarAuditoria();
            } catch (e) {
                this.toast(e.message || 'Error cargando auditoría', 'mal');
            }
        },

        pintarAuditoria: function () {
            const self = this;
            this.cuerpo.innerHTML = '';

            const barra = el('div', { class: 'seg-barra' }, [
                el('span', { style: 'font-size:.82rem;font-weight:700;color:#475569;', text: 'Filtrar eventos:' }),
                el('select', {
                    class: 'seg-sel',
                    onchange: function () { self.filtroAudit = this.value; self.cargarAuditoria(); }
                }, [
                    el('option', { value: 'todos', text: 'Todos los eventos de seguridad', selected: this.filtroAudit === 'todos' }),
                    el('option', { value: 'denegados', text: 'Solo intentos de acceso denegados', selected: this.filtroAudit === 'denegados' }),
                    el('option', { value: 'cambios', text: 'Solo cambios en roles y permisos', selected: this.filtroAudit === 'cambios' })
                ])
            ]);
            this.cuerpo.appendChild(barra);

            const caja = el('div', { class: 'seg-caja' });
            if (!this.auditoria.length) {
                caja.appendChild(el('div', { class: 'seg-vacio' }, [
                    icono('fa-shield-check'),
                    el('b', { text: 'Sin eventos registrados en este filtro' }),
                    el('p', { text: 'Aquí aparecerán los cambios de permisos y cualquier intento bloqueado por falta de acceso.' })
                ]));
                this.cuerpo.appendChild(caja);
                return;
            }

            const tbody = el('tbody');
            this.auditoria.forEach(function (ev) {
                let cls = 'seg-pill-app';
                let lbl = ev.evento;
                if (ev.evento === 'acceso_denegado') { cls = 'seg-pill-off'; lbl = 'Acceso denegado'; }
                else if (ev.evento === 'seguridad_cambio') { cls = 'seg-pill-web'; lbl = 'Cambio RBAC'; }
                else if (ev.evento === 'login') { cls = 'seg-pill-ok'; lbl = 'Inicio de sesión'; }
                else if (ev.evento === 'periodo_asistencia') { cls = 'seg-pill-warn'; lbl = 'Periodo'; }

                tbody.appendChild(el('tr', {}, [
                    el('td', { style: 'white-space:nowrap;font-variant-numeric:tabular-nums;color:#475569;', text: ev.fecha }),
                    el('td', {}, [el('b', { text: ev.usuario })]),
                    el('td', {}, [el('span', { class: 'seg-pill ' + cls, text: lbl })]),
                    el('td', { style: 'color:#334155;', text: ev.detalle || '—' })
                ]));
            });

            caja.appendChild(el('div', { class: 'seg-tabla-scroll' }, [
                el('table', { class: 'seg-tabla' }, [
                    el('thead', {}, [
                        el('tr', {}, [
                            el('th', { text: 'Fecha y hora' }),
                            el('th', { text: 'Usuario' }),
                            el('th', { text: 'Evento' }),
                            el('th', { text: 'Detalle' })
                        ])
                    ]),
                    tbody
                ])
            ]));
            this.cuerpo.appendChild(caja);
        },

        // ------------------------------------------------------------- modal
        abrirModal: function (titulo, subtitulo, nodos, textoAceptar, alAceptar, pequeno) {
            const self = this;
            const caja = el('div', { class: 'seg-modal' + (pequeno ? ' seg-modal-sm' : '') });
            const fondo = el('div', { class: 'seg-fondo', onclick: function (ev) { if (ev.target === fondo) cerrar(); } }, [caja]);
            function cerrar() {
                if (fondo.parentNode) fondo.parentNode.removeChild(fondo);
                document.removeEventListener('keydown', onEsc);
            }
            function onEsc(ev) { if (ev.key === 'Escape') cerrar(); }

            caja.appendChild(el('div', { class: 'seg-modal-cab' }, [
                el('div', { style: 'flex:1;min-width:0;' }, [
                    el('h3', { text: titulo }),
                    subtitulo ? el('p', { text: subtitulo }) : null
                ]),
                el('button', { type: 'button', class: 'seg-ico', onclick: cerrar }, [icono('fa-xmark')])
            ]));
            caja.appendChild(el('div', { class: 'seg-modal-cue' }, nodos));

            const btnOk = el('button', { type: 'button', class: 'seg-btn seg-prim' }, [icono('fa-check'), textoAceptar]);
            btnOk.addEventListener('click', async function () {
                btnOk.disabled = true;
                const antes = btnOk.innerHTML;
                btnOk.innerHTML = '<i class="fas fa-circle-notch seg-girando"></i> Guardando…';
                try {
                    await alAceptar();
                    cerrar();
                } catch (e) {
                    self.toast(e.message || 'No se pudo guardar', 'mal');
                    btnOk.disabled = false;
                    btnOk.innerHTML = antes;
                }
            });

            caja.appendChild(el('div', { class: 'seg-modal-pie' }, [
                el('span', { style: 'font-size:.74rem;color:#64748b;', text: 'Los cambios se aplican en el servidor de inmediato.' }),
                el('div', { style: 'display:flex;gap:8px;' }, [
                    el('button', { type: 'button', class: 'seg-btn', text: 'Cancelar', onclick: cerrar }),
                    btnOk
                ])
            ]));

            document.body.appendChild(fondo);
            document.addEventListener('keydown', onEsc);
        },

        toast: function (texto, tipo) {
            const n = el('div', { class: 'seg-toast' + (tipo ? ' seg-' + tipo : ''), text: texto });
            document.body.appendChild(n);
            setTimeout(function () { if (n.parentNode) n.parentNode.removeChild(n); }, 3800);
        }
    };

    window.segApp = S;

    function vigilar() {
        const s = document.getElementById('seguridad');
        if (!s) return;
        const revisar = function () {
            const visible = s.style.display === 'block' || s.classList.contains('active');
            if (!visible) return;
            if (!S.listo) S.iniciar();
            else if (!S.cargando) S.recargarTodo();
        };
        new MutationObserver(revisar).observe(s, { attributes: true, attributeFilter: ['style', 'class'] });
        revisar();
    }
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', vigilar);
    else vigilar();
})();
