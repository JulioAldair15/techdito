/* =============================================================================
 * TECHDITO UNIVERSAL SEARCHABLE SELECT
 * Mejora automáticamente los <select> de todo el sistema (estáticos y dinámicos)
 * convirtiéndolos en selectores con buscador rápido, multi-palabra y sin tildes.
 * 100% compatible con onchange, addEventListener, Select2, TomSelect y Choices.
 * ============================================================================= */
(function () {
    'use strict';

    // IDs que ya usan Select2 o TomSelect en script.js (no tocar)
    const EXCLUIDOS_ID = new Set([
        'select-empleado',
        'sel-cat-producto',
        'ent-sel-producto',
        'ent-sel-proveedor',
        'ent-sel-empleado-recupero',
        'sal-sel-producto',
        'sal-sel-empleado',
        'operario-select',
        'avance-operario',
        'reporte-operarios',
    ]);

    const MIN_OPCIONES = 4; // Selectores con >= 4 opciones (o multiple) llevan buscador
    const INSTANCIAS = new WeakMap();
    let abiertaActual = null;
    let escaneoProgramado = false;

    function norm(txt) {
        return String(txt || '')
            .normalize('NFD')
            .replace(/[\u0300-\u036f]/g, '')
            .toLowerCase()
            .trim();
    }

    function escHtml(v) {
        return String(v == null ? '' : v)
            .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
    }

    function resaltar(texto, tokens) {
        const s = String(texto || '');
        const limpios = tokens.filter(t => t && t.length >= 2);
        if (!limpios.length) return escHtml(s);
        // Resaltado seguro en una sola pasada sobre texto sin escapar (nunca toca etiquetas HTML)
        const sNorm = norm(s);
        const rangos = [];
        limpios.forEach(tok => {
            let pos = 0;
            while (pos < sNorm.length) {
                const idx = sNorm.indexOf(tok, pos);
                if (idx < 0) break;
                rangos.push([idx, idx + tok.length]);
                pos = idx + tok.length;
            }
        });
        if (!rangos.length || sNorm.length !== s.length) {
            return escHtml(s);
        }
        rangos.sort((a, b) => a[0] - b[0]);
        const unidos = [];
        rangos.forEach(([ini, fin]) => {
            if (!unidos.length || ini > unidos[unidos.length - 1][1]) unidos.push([ini, fin]);
            else if (fin > unidos[unidos.length - 1][1]) unidos[unidos.length - 1][1] = fin;
        });
        let html = '';
        let cursor = 0;
        unidos.forEach(([ini, fin]) => {
            if (ini > cursor) html += escHtml(s.slice(cursor, ini));
            html += '<mark class="td-cs-hl">' + escHtml(s.slice(ini, fin)) + '</mark>';
            cursor = fin;
        });
        if (cursor < s.length) html += escHtml(s.slice(cursor));
        return html;
    }

    function esExcluido(sel) {
        if (!sel || sel.tagName !== 'SELECT') return true;
        if (sel.id && EXCLUIDOS_ID.has(sel.id)) return true;
        if (sel.dataset && sel.dataset.tdSelect === 'off') return true;
        if (sel.classList.contains('no-td-select') ||
            sel.classList.contains('select2-hidden-accessible') ||
            sel.classList.contains('tomselected') ||
            sel.classList.contains('choices__input')) return true;
        if (sel.name && /_length$/i.test(sel.name)) return true;
        if (sel.closest('.ts-wrapper, .choices, .select2, .dataTables_length')) return true;
        if (sel.style && sel.style.display === 'none' && !sel.classList.contains('td-cs-native')) return true;
        if (sel.hidden) return true;
        if (window.jQuery && window.jQuery(sel).data && window.jQuery(sel).data('select2')) return true;
        return false;
    }

    function debeActivar(sel) {
        if (esExcluido(sel)) return false;
        if (sel.multiple) return true;
        if (sel.dataset && sel.dataset.tdSearch === '1') return true;
        return sel.options.length >= MIN_OPCIONES;
    }

    function cerrarActual(devolverFoco) {
        if (!abiertaActual) return;
        const inst = abiertaActual;
        abiertaActual = null;
        inst.cerrar(devolverFoco);
    }

    class TdSelect {
        constructor(sel) {
            this.sel = sel;
            this.abierto = false;
            this.hiIdx = -1;
            this.drop = null;
            this.searchInp = null;
            this.listEl = null;
            this.countEl = null;
            this.optsVisibles = [];
            this._mo = null;
            this._construir();
        }

        _construir() {
            const sel = this.sel;
            const wrap = document.createElement('div');
            wrap.className = 'td-cs-wrap';
            // Detectar selects compactos (ej. dentro de tarjetas de historial o barras chicas)
            const hStyle = sel.style && sel.style.height ? parseInt(sel.style.height, 10) : 0;
            if (hStyle && hStyle <= 29) wrap.classList.add('is-mini');
            else if ((hStyle && hStyle <= 33) || sel.closest('.em-tr-fields, .em-tr-up-box, .em-tr-inc-bar')) {
                wrap.classList.add('is-compact');
            }
            if (sel.style && sel.style.minWidth) wrap.style.minWidth = sel.style.minWidth;
            if (sel.style && sel.style.maxWidth) wrap.style.maxWidth = sel.style.maxWidth;
            if (sel.style && sel.style.width && sel.style.width !== '100%') wrap.style.width = sel.style.width;

            const btn = document.createElement('button');
            btn.type = 'button';
            btn.className = 'td-cs-btn';
            btn.setAttribute('aria-haspopup', 'listbox');
            btn.setAttribute('aria-expanded', 'false');

            const valSpan = document.createElement('span');
            valSpan.className = 'td-cs-val';

            const icons = document.createElement('span');
            icons.className = 'td-cs-icons';

            const clearBtn = document.createElement('span');
            clearBtn.setAttribute('role', 'button');
            clearBtn.tabIndex = -1;
            clearBtn.className = 'td-cs-clear';
            clearBtn.title = 'Limpiar selección';
            clearBtn.innerHTML = '<i class="fas fa-times"></i>';
            clearBtn.style.display = 'none';

            const arrow = document.createElement('i');
            arrow.className = 'fas fa-chevron-down td-cs-arrow';

            icons.appendChild(clearBtn);
            icons.appendChild(arrow);
            btn.appendChild(valSpan);
            btn.appendChild(icons);
            wrap.appendChild(btn);

            this.wrap = wrap;
            this.btn = btn;
            this.valSpan = valSpan;
            this.clearBtn = clearBtn;

            // Insertar justo después del select original
            sel.classList.add('td-cs-native');
            sel.tabIndex = -1;
            sel.parentNode.insertBefore(wrap, sel.nextSibling);

            // Eventos
            btn.addEventListener('click', (e) => {
                if (e.target.closest('.td-cs-clear')) return;
                e.preventDefault();
                if (sel.disabled) return;
                if (this.abierto) cerrarActual(true);
                else this.abrir();
            });

            btn.addEventListener('keydown', (e) => {
                if (sel.disabled) return;
                if (e.key === 'ArrowDown' || e.key === 'Enter' || e.key === ' ') {
                    e.preventDefault();
                    if (!this.abierto) this.abrir();
                } else if (e.key.length === 1 && !e.ctrlKey && !e.metaKey && !e.altKey) {
                    // Empezar a escribir directamente sobre el selector abre el buscador con esa tecla
                    e.preventDefault();
                    this.abrir(e.key);
                }
            });

            clearBtn.addEventListener('click', (e) => {
                e.preventDefault();
                e.stopPropagation();
                if (sel.disabled) return;
                if (sel.multiple) {
                    Array.from(sel.options).forEach(o => { o.selected = false; });
                } else {
                    const emptyOpt = Array.from(sel.options).find(o => o.value === '');
                    if (emptyOpt) sel.value = '';
                }
                this._dispararCambio();
                this.sincronizar();
            });

            this._onNativeChange = () => this.sincronizar();
            sel.addEventListener('change', this._onNativeChange);

            // Observar cambios de opciones o atributos (disabled, select2/tomselect tardío)
            this._mo = new MutationObserver(() => {
                if (esExcluido(sel)) {
                    this.destruir();
                    return;
                }
                this.sincronizar();
                if (this.abierto) this._pintarOpciones(this.searchInp ? this.searchInp.value : '');
            });
            this._mo.observe(sel, { childList: true, subtree: true, attributes: true, attributeFilter: ['disabled', 'class', 'hidden', 'style'] });

            this.sincronizar();
        }

        sincronizar() {
            const sel = this.sel;
            if (!sel.isConnected) {
                this.destruir();
                return;
            }
            this.wrap.classList.toggle('is-disabled', !!sel.disabled);
            this.btn.disabled = !!sel.disabled;

            if (sel.multiple) {
                const sels = Array.from(sel.selectedOptions || []);
                if (!sels.length) {
                    this.valSpan.className = 'td-cs-val is-placeholder';
                    this.valSpan.textContent = sel.dataset.placeholder || 'Seleccionar uno o más...';
                    this.clearBtn.style.display = 'none';
                } else if (sels.length <= 2) {
                    this.valSpan.className = 'td-cs-chips';
                    this.valSpan.innerHTML = sels.map(o => `<span class="td-cs-chip">${escHtml(o.textContent.trim())}</span>`).join('');
                    this.clearBtn.style.display = sel.disabled ? 'none' : 'inline-flex';
                } else {
                    this.valSpan.className = 'td-cs-chips';
                    this.valSpan.innerHTML = `<span class="td-cs-chip">${sels.length} seleccionados</span><span class="td-cs-chip" style="background:#f1f5f9;border-color:#cbd5e1;color:#334155">${escHtml(sels[0].textContent.trim())}</span>`;
                    this.clearBtn.style.display = sel.disabled ? 'none' : 'inline-flex';
                }
                return;
            }

            const opt = sel.options[sel.selectedIndex] || null;
            const txt = opt ? opt.textContent.trim() : '';
            const tieneVacia = Array.from(sel.options).some(o => o.value === '');
            const esPlaceholder = !opt || opt.value === '';

            this.valSpan.className = 'td-cs-val' + (esPlaceholder ? ' is-placeholder' : '');
            this.valSpan.textContent = txt || sel.dataset.placeholder || 'Seleccionar...';
            this.valSpan.title = txt;
            this.clearBtn.style.display = (!sel.disabled && tieneVacia && opt && opt.value !== '') ? 'inline-flex' : 'none';
        }

        abrir(textoInicial) {
            cerrarActual(false);
            if (this.sel.disabled) return;
            this.abierto = true;
            abiertaActual = this;
            this.wrap.classList.add('is-open');
            this.btn.setAttribute('aria-expanded', 'true');

            const drop = document.createElement('div');
            drop.className = 'td-cs-drop';
            drop.setAttribute('role', 'listbox');
            if (this.sel.multiple) drop.setAttribute('aria-multiselectable', 'true');

            drop.innerHTML = `
                <div class="td-cs-search-box">
                    <i class="fas fa-search"></i>
                    <input type="text" class="td-cs-search" placeholder="Escribir para buscar..." autocomplete="off" spellcheck="false">
                    <span class="td-cs-count"></span>
                </div>
                <div class="td-cs-list"></div>
                ${this.sel.multiple ? `
                    <div class="td-cs-foot">
                        <span class="td-cs-foot-txt">Clic para marcar varios</span>
                        <button type="button" class="td-cs-foot-btn">Listo</button>
                    </div>` : ''}
            `;

            document.body.appendChild(drop);
            let maxZ = 2147483000;
            let anc = this.wrap.parentElement;
            while (anc && anc !== document.body) {
                const zi = parseInt(window.getComputedStyle(anc).zIndex, 10);
                if (!Number.isNaN(zi) && zi >= maxZ) maxZ = Math.min(2147483640, zi + 10);
                anc = anc.parentElement;
            }
            drop.style.zIndex = String(maxZ);
            this.drop = drop;
            this.searchInp = drop.querySelector('.td-cs-search');
            this.listEl = drop.querySelector('.td-cs-list');
            this.countEl = drop.querySelector('.td-cs-count');

            if (textoInicial) this.searchInp.value = textoInicial;
            this._pintarOpciones(this.searchInp.value);
            this._posicionar();

            this.searchInp.addEventListener('input', () => {
                this._pintarOpciones(this.searchInp.value);
                this._posicionar();
            });

            this.searchInp.addEventListener('keydown', (e) => {
                if (e.key === 'ArrowDown') {
                    e.preventDefault();
                    this._moverHi(1);
                } else if (e.key === 'ArrowUp') {
                    e.preventDefault();
                    this._moverHi(-1);
                } else if (e.key === 'Enter') {
                    e.preventDefault();
                    if (this.hiIdx >= 0 && this.optsVisibles[this.hiIdx]) {
                        this._elegir(this.optsVisibles[this.hiIdx]);
                    }
                } else if (e.key === 'Escape') {
                    e.preventDefault();
                    cerrarActual(true);
                } else if (e.key === 'Tab') {
                    cerrarActual(false);
                }
            });

            const btnListo = drop.querySelector('.td-cs-foot-btn');
            if (btnListo) btnListo.onclick = () => cerrarActual(true);

            // Enfocar el buscador inmediatamente
            requestAnimationFrame(() => {
                if (this.searchInp) {
                    this.searchInp.focus({ preventScroll: true });
                    const len = this.searchInp.value.length;
                    try { this.searchInp.setSelectionRange(len, len); } catch (_) {}
                }
            });
        }

        _posicionar() {
            if (!this.drop || !this.btn) return;
            const r = this.btn.getBoundingClientRect();
            const vw = window.innerWidth;
            const vh = window.innerHeight;
            const minW = Math.max(r.width, 230);
            const width = Math.min(Math.max(minW, r.width), vw - 16);
            let left = r.left;
            if (left + width > vw - 8) left = Math.max(8, vw - width - 8);

            this.drop.style.width = `${width}px`;
            this.drop.style.left = `${left}px`;

            const dropH = Math.min(this.drop.offsetHeight || 310, 340);
            const espAbajo = vh - r.bottom - 10;
            const espArriba = r.top - 10;

            if (espAbajo >= dropH || espAbajo >= espArriba) {
                this.drop.style.top = `${Math.min(vh - 40, r.bottom + 4)}px`;
                this.drop.style.bottom = 'auto';
            } else {
                this.drop.style.top = 'auto';
                this.drop.style.bottom = `${Math.max(8, vh - r.top + 4)}px`;
            }
        }

        _pintarOpciones(q) {
            const sel = this.sel;
            const tokens = norm(q).split(/\s+/).filter(Boolean);
            const todas = Array.from(sel.options);
            const esMult = !!sel.multiple;

            this.listEl.innerHTML = '';
            this.optsVisibles = [];
            let ultimoGrupo = null;

            todas.forEach((opt) => {
                const txt = opt.textContent.trim();
                const txtNorm = norm(txt + ' ' + (opt.value || ''));
                const ok = !tokens.length || tokens.every(t => txtNorm.includes(t));
                if (!ok) return;

                const parent = opt.parentElement;
                if (parent && parent.tagName === 'OPTGROUP' && parent.label !== ultimoGrupo) {
                    ultimoGrupo = parent.label;
                    const gEl = document.createElement('div');
                    gEl.className = 'td-cs-group';
                    gEl.textContent = parent.label;
                    this.listEl.appendChild(gEl);
                }

                const idxVis = this.optsVisibles.length;
                this.optsVisibles.push(opt);

                const item = document.createElement('div');
                item.className = 'td-cs-opt' + (opt.selected ? ' is-sel' : '') + (opt.disabled ? ' is-opt-disabled' : '');
                item.dataset.idx = String(idxVis);

                if (esMult) {
                    item.innerHTML = `<span class="td-cs-opt-chk">${opt.selected ? '<i class="fas fa-check"></i>' : ''}</span><span>${resaltar(txt, tokens)}</span>`;
                } else {
                    item.innerHTML = `<span>${resaltar(txt, tokens)}</span>${opt.selected ? '<i class="fas fa-check td-cs-opt-mark"></i>' : ''}`;
                }

                item.addEventListener('mousedown', (e) => {
                    e.preventDefault();
                    if (!opt.disabled) this._elegir(opt);
                });
                item.addEventListener('mouseenter', () => {
                    this.hiIdx = idxVis;
                    this._actualizarHi();
                });
                this.listEl.appendChild(item);
            });

            if (!this.optsVisibles.length) {
                this.listEl.innerHTML = '<div class="td-cs-empty"><i class="fas fa-search" style="display:block;margin-bottom:4px;opacity:.5"></i>Sin coincidencias</div>';
                this.hiIdx = -1;
            } else {
                const selIdx = this.optsVisibles.findIndex(o => o.selected);
                this.hiIdx = tokens.length ? 0 : (selIdx >= 0 ? selIdx : 0);
                this._actualizarHi(true);
            }

            if (this.countEl) {
                this.countEl.textContent = tokens.length ? `${this.optsVisibles.length}/${todas.length}` : `${todas.length}`;
            }
            if (esMult && this.drop) {
                const ft = this.drop.querySelector('.td-cs-foot-txt');
                if (ft) ft.textContent = `${sel.selectedOptions.length} seleccionado(s)`;
            }
        }

        _moverHi(delta) {
            if (!this.optsVisibles.length) return;
            this.hiIdx = (this.hiIdx + delta + this.optsVisibles.length) % this.optsVisibles.length;
            this._actualizarHi(true);
        }

        _actualizarHi(scroll) {
            if (!this.listEl) return;
            const els = this.listEl.querySelectorAll('.td-cs-opt');
            els.forEach((el, i) => {
                const act = i === this.hiIdx;
                el.classList.toggle('is-hi', act);
                if (act && scroll) {
                    try { el.scrollIntoView({ block: 'nearest' }); } catch (_) {}
                }
            });
        }

        _elegir(opt) {
            const sel = this.sel;
            if (sel.multiple) {
                opt.selected = !opt.selected;
                this._dispararCambio();
                this.sincronizar();
                this._pintarOpciones(this.searchInp ? this.searchInp.value : '');
                return;
            }
            const cambio = sel.value !== opt.value || sel.selectedIndex !== opt.index;
            sel.selectedIndex = opt.index;
            this.sincronizar();
            cerrarActual(true);
            if (cambio) this._dispararCambio();
        }

        _dispararCambio() {
            const sel = this.sel;
            sel.dispatchEvent(new Event('input', { bubbles: true }));
            sel.dispatchEvent(new Event('change', { bubbles: true }));
            if (window.jQuery) {
                try { window.jQuery(sel).triggerHandler('change'); } catch (_) {}
            }
        }

        cerrar(devolverFoco) {
            this.abierto = false;
            this.wrap.classList.remove('is-open');
            this.btn.setAttribute('aria-expanded', 'false');
            if (this.drop && this.drop.parentNode) this.drop.parentNode.removeChild(this.drop);
            this.drop = null;
            this.searchInp = null;
            this.listEl = null;
            this.countEl = null;
            if (devolverFoco && this.btn && this.btn.isConnected) {
                try { this.btn.focus({ preventScroll: true }); } catch (_) {}
            }
        }

        destruir() {
            if (abiertaActual === this) abiertaActual = null;
            this.cerrar(false);
            if (this._mo) this._mo.disconnect();
            this.sel.removeEventListener('change', this._onNativeChange);
            this.sel.classList.remove('td-cs-native');
            this.sel.removeAttribute('tabindex');
            if (this.wrap && this.wrap.parentNode) this.wrap.parentNode.removeChild(this.wrap);
            INSTANCIAS.delete(this.sel);
        }
    }

    function mejorarSelect(sel) {
        if (!sel || sel.tagName !== 'SELECT' || !sel.isConnected) return;
        const existente = INSTANCIAS.get(sel);
        if (esExcluido(sel)) {
            if (existente) existente.destruir();
            return;
        }
        if (existente) {
            existente.sincronizar();
            return;
        }
        if (!debeActivar(sel)) return;
        try {
            const inst = new TdSelect(sel);
            INSTANCIAS.set(sel, inst);
        } catch (_) {}
    }

    function escanear(root) {
        const base = root && root.querySelectorAll ? root : document;
        base.querySelectorAll('select').forEach(mejorarSelect);
    }

    function programarEscaneo() {
        if (escaneoProgramado) return;
        escaneoProgramado = true;
        requestAnimationFrame(() => {
            escaneoProgramado = false;
            escanear(document);
        });
    }

    // Interceptar cambios programáticos de sel.value / sel.selectedIndex para reflejar al instante
    try {
        const descVal = Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, 'value');
        if (descVal && descVal.set) {
            Object.defineProperty(HTMLSelectElement.prototype, 'value', {
                configurable: true,
                enumerable: descVal.enumerable,
                get: function () { return descVal.get.call(this); },
                set: function (v) {
                    descVal.set.call(this, v);
                    const inst = INSTANCIAS.get(this);
                    if (inst) inst.sincronizar();
                },
            });
        }
        const descIdx = Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, 'selectedIndex');
        if (descIdx && descIdx.set) {
            Object.defineProperty(HTMLSelectElement.prototype, 'selectedIndex', {
                configurable: true,
                enumerable: descIdx.enumerable,
                get: function () { return descIdx.get.call(this); },
                set: function (v) {
                    descIdx.set.call(this, v);
                    const inst = INSTANCIAS.get(this);
                    if (inst) inst.sincronizar();
                },
            });
        }
    } catch (_) {}

    // Cerrar al hacer clic fuera o redimensionar/hacer scroll externo
    document.addEventListener('mousedown', (e) => {
        if (!abiertaActual) return;
        if (abiertaActual.wrap.contains(e.target)) return;
        if (abiertaActual.drop && abiertaActual.drop.contains(e.target)) return;
        cerrarActual(false);
    }, true);

    window.addEventListener('resize', () => {
        if (abiertaActual) abiertaActual._posicionar();
    });

    window.addEventListener('scroll', (e) => {
        if (!abiertaActual) return;
        if (abiertaActual.drop && (e.target === abiertaActual.drop || abiertaActual.drop.contains(e.target))) return;
        abiertaActual._posicionar();
    }, true);

    function iniciar() {
        escanear(document);
        const mo = new MutationObserver((muts) => {
            for (let i = 0; i < muts.length; i++) {
                const m = muts[i];
                if (m.target && m.target.tagName === 'SELECT') {
                    programarEscaneo();
                    return;
                }
                if (m.addedNodes && m.addedNodes.length) {
                    for (let j = 0; j < m.addedNodes.length; j++) {
                        const n = m.addedNodes[j];
                        if (n.nodeType === 1 && (n.tagName === 'SELECT' || (n.querySelector && n.querySelector('select')))) {
                            programarEscaneo();
                            return;
                        }
                    }
                }
            }
        });
        mo.observe(document.body, { childList: true, subtree: true });
    }

    window.tdSelectRefresh = () => escanear(document);

    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', iniciar);
    else iniciar();
})();
