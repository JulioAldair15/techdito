/* ============================================================================
   AUTO-LECTURA IA — MÓDULO REVALIDACIÓN (AISLADO)
   - No interfiere con script.js ni con las tablas/flujos actuales.
   - Procesa lotes de 4-8 fotos por llamada (compatible con Gemini Free Tier).
   - Permite revisar discrepancias con foto al costado y enviar SOLO registros
     PENDIENTES a revisión manual (POR MODIFICAR), sin tocar órdenes en campo.
   ============================================================================ */

(function () {
    "use strict";

    const STORAGE_KEY_API = "techdito_rev_ia_api_key";
    const STORAGE_KEY_MODEL = "techdito_rev_ia_model";

    const state = {
        filas: [],
        kpis: {},
        filtroResultado: "TODOS",
        seleccionados: new Set(),
        filaActivaId: null,
        fotoIdx: 0,
        rotacion: 0,
        zoom: 1,
        ejecutando: false,
        pausarSolicitado: false,
        filtrosCargados: false,
        tieneKeyServidor: false,
    };

    function esc(val) {
        return String(val ?? "").replace(/[&<>"']/g, (c) => ({
            "&": "&amp;",
            "<": "&lt;",
            ">": "&gt;",
            '"': "&quot;",
            "'": "&#39;",
        }[c]));
    }

    function dormir(ms) {
        return new Promise((resolve) => setTimeout(resolve, ms));
    }

    function construirModalDOM() {
        if (document.getElementById("modal-revalidacion-ia")) return;

        const overlay = document.createElement("div");
        overlay.id = "modal-revalidacion-ia";
        overlay.className = "rev-ia-overlay";
        overlay.innerHTML = `
            <div class="rev-ia-dialog" role="dialog" aria-modal="true" aria-label="Auto-Lectura IA de Revalidación">
                <div class="rev-ia-header">
                    <div class="rev-ia-header-izq">
                        <div class="rev-ia-header-ico"><i class="fas fa-robot"></i></div>
                        <div>
                            <h3>Auto-Lectura IA · Detector de Discrepancias</h3>
                            <p>Lee fotos de medidores de la carga CSV (lógica /buscar), detecta discrepancias y las pasa a revisión manual sin afectar a los operarios en campo.</p>
                        </div>
                    </div>
                    <button type="button" class="rev-ia-close" id="rev-ia-btn-cerrar" title="Cerrar"><i class="fas fa-times"></i></button>
                </div>

                <div class="rev-ia-body">
                    <!-- Filtros de carga + Configuración Gemini Free Tier -->
                    <div class="rev-ia-panel">
                        <div class="rev-ia-row">
                            <div class="rev-ia-field">
                                <label for="rev-ia-fecha">Fecha CSV (FECLEC)</label>
                                <select id="rev-ia-fecha"><option value="">Todas</option></select>
                            </div>
                            <div class="rev-ia-field">
                                <label for="rev-ia-periodo">Periodo</label>
                                <select id="rev-ia-periodo"><option value="TODOS">Todos</option></select>
                            </div>
                            <div class="rev-ia-field">
                                <label for="rev-ia-ciclo">Ciclo</label>
                                <select id="rev-ia-ciclo"><option value="TODOS">Todos</option></select>
                            </div>
                            <div class="rev-ia-field grow">
                                <label for="rev-ia-operario">Operario</label>
                                <select id="rev-ia-operario"><option value="TODOS">Todos</option></select>
                            </div>
                            <div class="rev-ia-field">
                                <label for="rev-ia-estado-campo">Estado Campo</label>
                                <select id="rev-ia-estado-campo">
                                    <option value="PENDIENTE" selected>PENDIENTE (solo gabinete)</option>
                                    <option value="TODOS">TODOS (solo consulta)</option>
                                    <option value="DESCARGADO">DESCARGADO</option>
                                    <option value="POR MODIFICAR">POR MODIFICAR</option>
                                    <option value="VALIDADO">VALIDADO</option>
                                </select>
                            </div>
                            <button type="button" class="rev-ia-btn rev-ia-btn-dark" id="rev-ia-btn-cargar">
                                <i class="fas fa-sync-alt"></i> Cargar Lote
                            </button>
                        </div>

                        <div class="rev-ia-row">
                            <div class="rev-ia-field grow">
                                <label for="rev-ia-apikey">
                                    API Key Google AI Studio (Gratis, sin tarjeta)
                                    <a class="rev-ia-help-link" href="https://aistudio.google.com/apikey" target="_blank" rel="noopener">Obtener clave gratis ↗</a>
                                </label>
                                <div class="rev-ia-key-wrap">
                                    <input type="password" id="rev-ia-apikey" placeholder="Pega tu clave AIza... (se guarda solo en este navegador)" autocomplete="off">
                                    <button type="button" class="rev-ia-btn rev-ia-btn-ghost" id="rev-ia-toggle-key" title="Mostrar/ocultar"><i class="fas fa-eye"></i></button>
                                </div>
                            </div>
                            <div class="rev-ia-field">
                                <label for="rev-ia-model">Modelo Gratis</label>
                                <div class="rev-ia-key-wrap">
                                    <select id="rev-ia-model">
                                        <option value="gemini-3.5-flash-lite">gemini-3.5-flash-lite (Rápido / Free)</option>
                                        <option value="gemma-3-27b-it">gemma-3-27b-it (Alta cuota Free)</option>
                                        <option value="gemini-3.5-flash">gemini-3.5-flash (Máxima precisión)</option>
                                        <option value="gemini-2.5-flash">gemini-2.5-flash (Alternativa)</option>
                                    </select>
                                    <button type="button" class="rev-ia-btn rev-ia-btn-ghost" id="rev-ia-btn-detectar-modelos" title="Detectar modelos habilitados en tu API Key"><i class="fas fa-sync-alt"></i></button>
                                </div>
                            </div>
                            <div class="rev-ia-field" style="min-width:85px;">
                                <label for="rev-ia-batch">Fotos / lote</label>
                                <select id="rev-ia-batch">
                                    <option value="4">4 fotos</option>
                                    <option value="6" selected>6 fotos</option>
                                    <option value="8">8 fotos</option>
                                </select>
                            </div>
                            <div class="rev-ia-field" style="min-width:95px;">
                                <label for="rev-ia-delay">Pausa (seg)</label>
                                <input type="number" id="rev-ia-delay" value="4" min="1" max="30" title="Pausa entre lotes para respetar el límite gratuito (RPM)">
                            </div>
                            <label class="rev-ia-check" title="Si está activo, toda discrepancia en estado PENDIENTE pasa directo a POR MODIFICAR. Nunca toca órdenes descargadas o validadas en campo.">
                                <input type="checkbox" id="rev-ia-auto-enviar">
                                Auto-pasar discrepancias PENDIENTES
                            </label>
                            <label class="rev-ia-check" title="Reprocesa también los registros ya analizados en este lote.">
                                <input type="checkbox" id="rev-ia-reanalizar">
                                Re-analizar todo
                            </label>
                            <button type="button" class="rev-ia-btn rev-ia-btn-primary" id="rev-ia-btn-iniciar">
                                <i class="fas fa-play"></i> Iniciar Auto-Lectura IA
                            </button>
                            <button type="button" class="rev-ia-btn rev-ia-btn-warn" id="rev-ia-btn-pausar" style="display:none;">
                                <i class="fas fa-pause"></i> Pausar
                            </button>
                        </div>
                    </div>

                    <!-- Barra de progreso en vivo -->
                    <div class="rev-ia-progress-box" id="rev-ia-progress-box">
                        <i class="fas fa-spinner fa-spin" id="rev-ia-progress-ico"></i>
                        <span id="rev-ia-progress-txt">Listo para iniciar...</span>
                        <div class="rev-ia-progress-track"><div class="rev-ia-progress-fill" id="rev-ia-progress-fill"></div></div>
                        <strong id="rev-ia-progress-pct">0%</strong>
                    </div>

                    <!-- KPIs filtrables + Acciones masivas -->
                    <div class="rev-ia-kpis">
                        <div class="rev-ia-pills" id="rev-ia-pills">
                            <button type="button" class="rev-ia-pill active" data-filtro="TODOS">Todos <strong id="ia-kpi-total">0</strong></button>
                            <button type="button" class="rev-ia-pill pill-disc" data-filtro="DISCREPANCIA"><i class="fas fa-exclamation-triangle"></i> Discrepancias <strong id="ia-kpi-disc">0</strong></button>
                            <button type="button" class="rev-ia-pill pill-ok" data-filtro="COINCIDE"><i class="fas fa-check"></i> Coinciden <strong id="ia-kpi-ok">0</strong></button>
                            <button type="button" class="rev-ia-pill pill-warn" data-filtro="SIN_LECTURA_FOTO">Ilegible / Fachada <strong id="ia-kpi-sinlec">0</strong></button>
                            <button type="button" class="rev-ia-pill" data-filtro="SIN_FOTO">Sin Foto <strong id="ia-kpi-sinfoto">0</strong></button>
                            <button type="button" class="rev-ia-pill" data-filtro="PENDIENTE_IA">Pendientes IA <strong id="ia-kpi-pend">0</strong></button>
                        </div>
                        <div class="rev-ia-actions-bar">
                            <button type="button" class="rev-ia-btn rev-ia-btn-danger" id="rev-ia-btn-enviar-disc" disabled title="Pasa a POR MODIFICAR solo registros PENDIENTES (protege campo)">
                                <i class="fas fa-paper-plane"></i> Pasar Discrepancias a Revisión Manual (<span id="ia-cnt-enviar">0</span>)
                            </button>
                            <button type="button" class="rev-ia-btn rev-ia-btn-success" id="rev-ia-btn-excel" disabled>
                                <i class="fas fa-file-excel"></i> Exportar Excel
                            </button>
                        </div>
                    </div>

                    <!-- Grid principal: Tabla + Visor -->
                    <div class="rev-ia-main">
                        <div class="rev-ia-card">
                            <div class="rev-ia-table-wrap">
                                <table class="rev-ia-table">
                                    <thead>
                                        <tr>
                                            <th style="width:30px;"><input type="checkbox" id="rev-ia-chk-all" title="Seleccionar visibles"></th>
                                            <th>Suministro</th>
                                            <th>Lect. CSV</th>
                                            <th>Lect. IA (m³)</th>
                                            <th>Dif.</th>
                                            <th>Medidor IA</th>
                                            <th>Resultado</th>
                                            <th>Estado Campo</th>
                                            <th>Foto</th>
                                        </tr>
                                    </thead>
                                    <tbody id="rev-ia-tbody">
                                        <tr>
                                            <td colspan="9" style="text-align:center; padding:34px; color:#64748b;">
                                                Selecciona los filtros de tu carga CSV y presiona <strong>Cargar Lote</strong>.
                                            </td>
                                        </tr>
                                    </tbody>
                                </table>
                            </div>
                        </div>

                        <div class="rev-ia-card">
                            <div class="rev-ia-visor-head">
                                <span><i class="fas fa-camera text-blue"></i> Contraste Fotográfico</span>
                                <span id="rev-ia-visor-sum" style="color:#0891b2;">Sin selección</span>
                            </div>
                            <div class="rev-ia-visor-stage" id="rev-ia-visor-stage">
                                <div class="rev-ia-visor-empty">
                                    <i class="fas fa-image"></i>
                                    Haz clic en una fila para ver la foto del medidor y corregir o enviar a revisión.
                                </div>
                            </div>
                            <div class="rev-ia-visor-tools">
                                <div>
                                    <button type="button" id="rev-ia-foto-prev"><i class="fas fa-chevron-left"></i></button>
                                    <span id="rev-ia-foto-idx" style="font-size:0.75rem; font-weight:600; margin:0 4px;">0/0</span>
                                    <button type="button" id="rev-ia-foto-next"><i class="fas fa-chevron-right"></i></button>
                                </div>
                                <div>
                                    <button type="button" id="rev-ia-zoom-out" title="Alejar"><i class="fas fa-search-minus"></i></button>
                                    <button type="button" id="rev-ia-zoom-reset" title="100%">100%</button>
                                    <button type="button" id="rev-ia-zoom-in" title="Acercar"><i class="fas fa-search-plus"></i></button>
                                    <button type="button" id="rev-ia-rotar" title="Rotar 90°"><i class="fas fa-sync-alt"></i> 90°</button>
                                    <button type="button" id="rev-ia-rotar-180" title="Voltear 180°">180°</button>
                                </div>
                            </div>
                            <div class="rev-ia-edit-box" id="rev-ia-edit-box">
                                <div class="rev-ia-meta-line" id="rev-ia-meta-info">
                                    <span>CSV: <strong>-</strong></span>
                                    <span>Completa IA: <strong>-</strong></span>
                                    <span>Confianza: <strong>-</strong></span>
                                </div>
                                <div class="rev-ia-edit-grid">
                                    <div class="rev-ia-field">
                                        <label for="rev-ia-edit-lect">Lectura Entera (m³)</label>
                                        <input type="text" id="rev-ia-edit-lect" placeholder="Ej. 479">
                                    </div>
                                    <div class="rev-ia-field">
                                        <label for="rev-ia-edit-med">N° Medidor</label>
                                        <input type="text" id="rev-ia-edit-med" placeholder="Ej. DA23126825">
                                    </div>
                                </div>
                                <div class="rev-ia-field">
                                    <label for="rev-ia-edit-obs">Observación IA / Gabinete</label>
                                    <input type="text" id="rev-ia-edit-obs" placeholder="Observación...">
                                </div>
                                <div style="display:flex; gap:8px; flex-wrap:wrap;">
                                    <button type="button" class="rev-ia-btn rev-ia-btn-dark" id="rev-ia-btn-guardar-manual" style="flex:1;" disabled>
                                        <i class="fas fa-save"></i> Guardar Corrección
                                    </button>
                                    <button type="button" class="rev-ia-btn rev-ia-btn-danger" id="rev-ia-btn-enviar-uno" style="flex:1;" disabled>
                                        <i class="fas fa-paper-plane"></i> Pasar a Revisión
                                    </button>
                                </div>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        `;

        document.body.appendChild(overlay);
        enlazarEventosModal();
    }

    function enlazarEventosModal() {
        const overlay = document.getElementById("modal-revalidacion-ia");
        const inputKey = document.getElementById("rev-ia-apikey");
        const selModel = document.getElementById("rev-ia-model");

        const savedKey = localStorage.getItem(STORAGE_KEY_API) || "";
        const savedModel = localStorage.getItem(STORAGE_KEY_MODEL) || "";
        if (savedKey) inputKey.value = savedKey;
        if (savedModel && savedModel !== "gemini-2.5-flash-lite" && selModel.querySelector(`option[value="${savedModel}"]`)) {
            selModel.value = savedModel;
        } else if (savedModel === "gemini-2.5-flash-lite") {
            localStorage.setItem(STORAGE_KEY_MODEL, "gemini-3.5-flash-lite");
        }

        document.getElementById("rev-ia-btn-detectar-modelos").addEventListener("click", async () => {
            const key = inputKey.value.trim();
            const btn = document.getElementById("rev-ia-btn-detectar-modelos");
            btn.disabled = true;
            try {
                const resp = await fetch("/api/revalidacion_ia/modelos", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ api_key: key }),
                });
                const data = await resp.json();
                if (!data.success || !data.modelos?.length) {
                    alert("No se pudieron listar modelos: " + (data.error || "Sin resultados"));
                    return;
                }
                const actual = selModel.value;
                selModel.innerHTML = data.modelos
                    .map((m) => `<option value="${esc(m.id)}">${esc(m.id)}</option>`)
                    .join("");
                const preferido = data.modelos.find((m) => m.id === actual)
                    || data.modelos.find((m) => m.id.includes("flash-lite"))
                    || data.modelos.find((m) => m.id.includes("flash"))
                    || data.modelos[0];
                if (preferido) selModel.value = preferido.id;
                localStorage.setItem(STORAGE_KEY_MODEL, selModel.value);
                alert(`Se detectaron ${data.modelos.length} modelos activos en tu clave. Seleccionado: ${selModel.value}`);
            } catch (err) {
                alert("Error de conexión consultando modelos.");
            } finally {
                btn.disabled = false;
            }
        });

        inputKey.addEventListener("change", () => {
            localStorage.setItem(STORAGE_KEY_API, inputKey.value.trim());
        });
        selModel.addEventListener("change", () => {
            localStorage.setItem(STORAGE_KEY_MODEL, selModel.value);
        });

        document.getElementById("rev-ia-toggle-key").addEventListener("click", () => {
            inputKey.type = inputKey.type === "password" ? "text" : "password";
        });

        document.getElementById("rev-ia-btn-cerrar").addEventListener("click", cerrarModal);
        overlay.addEventListener("click", (e) => {
            if (e.target === overlay && !state.ejecutando) cerrarModal();
        });

        document.getElementById("rev-ia-btn-cargar").addEventListener("click", cargarLote);
        document.getElementById("rev-ia-btn-iniciar").addEventListener("click", iniciarProcesoIA);
        document.getElementById("rev-ia-btn-pausar").addEventListener("click", () => {
            state.pausarSolicitado = true;
            mostrarProgreso(true, "Pausando al terminar el lote actual...", null, true);
        });

        document.getElementById("rev-ia-pills").addEventListener("click", (e) => {
            const btn = e.target.closest(".rev-ia-pill");
            if (!btn) return;
            document.querySelectorAll("#rev-ia-pills .rev-ia-pill").forEach((b) => b.classList.remove("active"));
            btn.classList.add("active");
            state.filtroResultado = btn.dataset.filtro || "TODOS";
            renderizarTabla();
        });

        document.getElementById("rev-ia-chk-all").addEventListener("change", (e) => {
            const checked = e.target.checked;
            obtenerFilasVisibles().forEach((f) => {
                if (checked && !f.protegido_campo) {
                    state.seleccionados.add(f.id_matriz);
                } else {
                    state.seleccionados.delete(f.id_matriz);
                }
            });
            renderizarTabla();
            actualizarBotonEnviar();
        });

        document.getElementById("rev-ia-btn-enviar-disc").addEventListener("click", enviarDiscrepanciasMasivo);
        document.getElementById("rev-ia-btn-excel").addEventListener("click", exportarExcel);
        document.getElementById("rev-ia-btn-guardar-manual").addEventListener("click", guardarCorreccionManual);
        document.getElementById("rev-ia-btn-enviar-uno").addEventListener("click", enviarFilaActivaARevision);

        // Controles de foto
        document.getElementById("rev-ia-foto-prev").addEventListener("click", () => cambiarFoto(-1));
        document.getElementById("rev-ia-foto-next").addEventListener("click", () => cambiarFoto(1));
        document.getElementById("rev-ia-zoom-in").addEventListener("click", () => { state.zoom = Math.min(4, state.zoom + 0.25); aplicarTransformFoto(); });
        document.getElementById("rev-ia-zoom-out").addEventListener("click", () => { state.zoom = Math.max(0.5, state.zoom - 0.25); aplicarTransformFoto(); });
        document.getElementById("rev-ia-zoom-reset").addEventListener("click", () => { state.zoom = 1; state.rotacion = 0; aplicarTransformFoto(); });
        document.getElementById("rev-ia-rotar").addEventListener("click", () => { state.rotacion = (state.rotacion + 90) % 360; aplicarTransformFoto(); });
        document.getElementById("rev-ia-rotar-180").addEventListener("click", () => { state.rotacion = (state.rotacion + 180) % 360; aplicarTransformFoto(); });
    }

    async function abrirModal() {
        construirModalDOM();
        const overlay = document.getElementById("modal-revalidacion-ia");
        overlay.style.display = "flex";
        if (!state.filtrosCargados) {
            await cargarFiltros();
        }
    }

    function cerrarModal() {
        if (state.ejecutando) {
            if (!confirm("La Auto-Lectura IA está procesando. ¿Deseas pausar y cerrar? Todo lo procesado ya está guardado.")) {
                return;
            }
            state.pausarSolicitado = true;
        }
        const overlay = document.getElementById("modal-revalidacion-ia");
        if (overlay) overlay.style.display = "none";
    }

    async function cargarFiltros() {
        try {
            const resp = await fetch("/api/revalidacion_ia/filtros");
            const data = await resp.json();
            if (!data.success) return;

            state.filtrosCargados = true;
            state.tieneKeyServidor = !!data.tiene_api_key_servidor;

            const selFecha = document.getElementById("rev-ia-fecha");
            selFecha.innerHTML = '<option value="">Todas</option>' +
                (data.fechas || []).map((f) => `<option value="${esc(f)}">${esc(f)}</option>`).join("");

            const selPeriodo = document.getElementById("rev-ia-periodo");
            selPeriodo.innerHTML = '<option value="TODOS">Todos</option>' +
                (data.periodos || []).map((p) => `<option value="${esc(p)}">${esc(p)}</option>`).join("");

            const selCiclo = document.getElementById("rev-ia-ciclo");
            selCiclo.innerHTML = '<option value="TODOS">Todos</option>' +
                (data.ciclos || []).map((c) => `<option value="${esc(c)}">${esc(c)}</option>`).join("");

            const selOp = document.getElementById("rev-ia-operario");
            selOp.innerHTML = '<option value="TODOS">Todos</option>' +
                (data.operarios || []).map((o) => `<option value="${esc(o)}">${esc(o)}</option>`).join("");

            if (state.tieneKeyServidor) {
                const inputKey = document.getElementById("rev-ia-apikey");
                if (!inputKey.value) {
                    inputKey.placeholder = "Configurada en servidor (opcional sobreescribir aquí)";
                }
            }

            // Si en la pantalla principal ya habían elegido una fecha, preseleccionarla
            const fechaMain = document.getElementById("fecha-lectura")?.value;
            if (fechaMain) {
                const partes = fechaMain.split("-");
                if (partes.length === 3) {
                    const fmt = `${partes[2]}/${partes[1]}/${partes[0]}`;
                    if ([...selFecha.options].some((o) => o.value === fmt)) {
                        selFecha.value = fmt;
                    }
                }
            }
        } catch (err) {
            console.error("[REV-IA] Error cargando filtros:", err);
        }
    }

    function obtenerParamsFiltro() {
        const p = new URLSearchParams();
        const fecha = document.getElementById("rev-ia-fecha").value;
        const periodo = document.getElementById("rev-ia-periodo").value;
        const ciclo = document.getElementById("rev-ia-ciclo").value;
        const operario = document.getElementById("rev-ia-operario").value;
        const estadoCampo = document.getElementById("rev-ia-estado-campo").value;
        if (fecha) p.set("fecha", fecha);
        if (periodo) p.set("periodo", periodo);
        if (ciclo) p.set("ciclo", ciclo);
        if (operario) p.set("operario", operario);
        if (estadoCampo) p.set("estado_campo", estadoCampo);
        return p;
    }

    async function cargarLote() {
        const tbody = document.getElementById("rev-ia-tbody");
        tbody.innerHTML = `<tr><td colspan="9" style="text-align:center; padding:28px; color:#0891b2;"><i class="fas fa-spinner fa-spin"></i> Buscando suministros y fotografías en bloque...</td></tr>`;
        try {
            const params = obtenerParamsFiltro();
            const resp = await fetch(`/api/revalidacion_ia/lote?${params.toString()}`);
            const data = await resp.json();
            if (!data.success) {
                tbody.innerHTML = `<tr><td colspan="9" style="text-align:center; padding:24px; color:#dc2626;">Error: ${esc(data.error || "No se pudo cargar")}</td></tr>`;
                return;
            }
            state.filas = data.filas || [];
            state.seleccionados.clear();
            recalcularKpisLocal();
            renderizarTabla();
            document.getElementById("rev-ia-btn-excel").disabled = state.filas.length === 0;
            if (data.truncado) {
                mostrarProgreso(true, `Mostrando los primeros ${state.filas.length} de ${data.kpis.total_en_bd} registros (filtra por ciclo o fecha para lotes menores).`, 100, false);
            } else {
                mostrarProgreso(false);
            }
        } catch (err) {
            console.error("[REV-IA] Error cargando lote:", err);
            tbody.innerHTML = `<tr><td colspan="9" style="text-align:center; padding:24px; color:#dc2626;">Error de conexión con el servidor.</td></tr>`;
        }
    }

    function recalcularKpisLocal() {
        const k = { total: state.filas.length, disc: 0, ok: 0, sinlec: 0, sinfoto: 0, pend: 0 };
        state.filas.forEach((f) => {
            if (f.resultado === "DISCREPANCIA") k.disc++;
            else if (f.resultado === "COINCIDE") k.ok++;
            else if (f.resultado === "SIN_LECTURA_FOTO" || f.resultado === "ERROR") k.sinlec++;
            else if (f.resultado === "SIN_FOTO") k.sinfoto++;
            else k.pend++;
        });
        document.getElementById("ia-kpi-total").textContent = k.total;
        document.getElementById("ia-kpi-disc").textContent = k.disc;
        document.getElementById("ia-kpi-ok").textContent = k.ok;
        document.getElementById("ia-kpi-sinlec").textContent = k.sinlec;
        document.getElementById("ia-kpi-sinfoto").textContent = k.sinfoto;
        document.getElementById("ia-kpi-pend").textContent = k.pend;
        actualizarBotonEnviar();
    }

    function obtenerFilasVisibles() {
        if (state.filtroResultado === "TODOS") return state.filas;
        if (state.filtroResultado === "SIN_LECTURA_FOTO") {
            return state.filas.filter((f) => f.resultado === "SIN_LECTURA_FOTO" || f.resultado === "ERROR");
        }
        return state.filas.filter((f) => f.resultado === state.filtroResultado);
    }

    function badgeResultado(f) {
        switch (f.resultado) {
            case "COINCIDE":
                return `<span class="ia-badge ia-badge-ok"><i class="fas fa-check"></i> COINCIDE</span>`;
            case "DISCREPANCIA":
                return `<span class="ia-badge ia-badge-disc"><i class="fas fa-exclamation-triangle"></i> DISCREPANCIA</span>`;
            case "SIN_LECTURA_FOTO":
                return `<span class="ia-badge ia-badge-warn">${esc(f.tipo_foto || "SIN LECTURA")}</span>`;
            case "SIN_FOTO":
                return `<span class="ia-badge ia-badge-gray">SIN FOTO</span>`;
            case "ERROR":
                return `<span class="ia-badge ia-badge-warn" title="${esc(f.error_detalle)}">ERROR</span>`;
            default:
                return `<span class="ia-badge ia-badge-blue">PENDIENTE IA</span>`;
        }
    }

    function badgeEstadoCampo(f) {
        if (f.enviado_revision) {
            return `<span class="ia-badge ia-badge-blue">EN REVISIÓN</span>`;
        }
        if (f.protegido_campo) {
            return `<span class="ia-badge ia-badge-shield" title="Protegido: ya gestionado por operario en campo"><i class="fas fa-shield-alt"></i> ${esc(f.estado_campo)}</span>`;
        }
        return `<span class="ia-badge ia-badge-gray">${esc(f.estado_campo)}</span>`;
    }

    function renderizarTabla() {
        const tbody = document.getElementById("rev-ia-tbody");
        const visibles = obtenerFilasVisibles();

        if (!visibles.length) {
            tbody.innerHTML = `<tr><td colspan="9" style="text-align:center; padding:28px; color:#64748b;">No hay registros en esta vista.</td></tr>`;
            return;
        }

        const frag = document.createDocumentFragment();
        visibles.forEach((f) => {
            const tr = document.createElement("tr");
            tr.dataset.id = f.id_matriz;
            if (f.id_matriz === state.filaActivaId) tr.classList.add("ia-row-active");
            if (f.resultado === "DISCREPANCIA") tr.classList.add("ia-row-disc");
            if (f.resultado === "COINCIDE") tr.classList.add("ia-row-ok");

            const diffTxt = f.diferencia_m3 === null || f.diferencia_m3 === undefined
                ? "-"
                : (f.diferencia_m3 > 0 ? `+${f.diferencia_m3}` : String(f.diferencia_m3));
            const diffStyle = f.diferencia_m3 && f.diferencia_m3 !== 0 ? "color:#dc2626; font-weight:700;" : "color:#64748b;";
            const checked = state.seleccionados.has(f.id_matriz) ? "checked" : "";
            const chkDisabled = f.protegido_campo ? "disabled title='Protegido: en campo'" : "";

            tr.innerHTML = `
                <td><input type="checkbox" class="rev-ia-row-chk" data-id="${f.id_matriz}" ${checked} ${chkDisabled}></td>
                <td><strong>${esc(f.suministro)}</strong><div style="font-size:0.69rem;color:#64748b;">C${esc(f.ciclo)} · ${esc(f.feclec)}</div></td>
                <td>${esc(f.lectura_csv || "-")}</td>
                <td style="font-weight:700; color:#0f172a;">${f.lectura_ia_m3 !== null && f.lectura_ia_m3 !== undefined ? esc(f.lectura_ia_m3) : "-"}</td>
                <td style="${diffStyle}">${diffTxt}</td>
                <td style="font-size:0.74rem; color:#334155;">${esc(f.nro_medidor_ia || f.medcodygo || "-")}</td>
                <td>${badgeResultado(f)}</td>
                <td>${badgeEstadoCampo(f)}</td>
                <td style="text-align:center;">${f.total_fotos > 0 ? `<span style="color:#0891b2; font-weight:700;"><i class="fas fa-camera"></i> ${f.total_fotos}</span>` : `<span style="color:#cbd5e1;">0</span>`}</td>
            `;

            tr.addEventListener("click", (e) => {
                if (e.target.classList.contains("rev-ia-row-chk")) {
                    const idNum = Number(e.target.dataset.id);
                    if (e.target.checked) state.seleccionados.add(idNum);
                    else state.seleccionados.delete(idNum);
                    actualizarBotonEnviar();
                    return;
                }
                seleccionarFilaVisor(f.id_matriz);
            });

            frag.appendChild(tr);
        });

        tbody.innerHTML = "";
        tbody.appendChild(frag);
    }

    function seleccionarFilaVisor(idMatriz) {
        state.filaActivaId = idMatriz;
        state.fotoIdx = 0;
        state.rotacion = 0;
        state.zoom = 1;

        document.querySelectorAll("#rev-ia-tbody tr").forEach((tr) => {
            tr.classList.toggle("ia-row-active", Number(tr.dataset.id) === idMatriz);
        });

        const fila = state.filas.find((x) => x.id_matriz === idMatriz);
        if (!fila) return;

        document.getElementById("rev-ia-visor-sum").textContent = `${fila.suministro} (${fila.estado_campo})`;
        document.getElementById("rev-ia-meta-info").innerHTML = `
            <span>CSV: <strong>${esc(fila.lectura_csv || "-")}</strong></span>
            <span>Completa IA: <strong>${esc(fila.lectura_ia_completa || "-")}</strong></span>
            <span>Confianza: <strong>${esc(fila.confianza || "-")}</strong></span>
        `;
        document.getElementById("rev-ia-edit-lect").value = fila.lectura_ia_m3 ?? "";
        document.getElementById("rev-ia-edit-med").value = fila.nro_medidor_ia || fila.medcodygo || "";
        document.getElementById("rev-ia-edit-obs").value = fila.observacion_ia || "";

        document.getElementById("rev-ia-btn-guardar-manual").disabled = false;
        const btnEnviarUno = document.getElementById("rev-ia-btn-enviar-uno");
        btnEnviarUno.disabled = fila.protegido_campo;
        btnEnviarUno.title = fila.protegido_campo
            ? `Protegido: el registro ya está en estado ${fila.estado_campo} en campo`
            : "Enviar este registro PENDIENTE a Revisión Manual (POR MODIFICAR)";

        // Si ya tenemos foto principal elegida por la IA, mostrarla primero
        if (fila.fotos && fila.fotos.length && fila.archivo_foto) {
            const idx = fila.fotos.findIndex((x) => x.archivo === fila.archivo_foto);
            if (idx >= 0) state.fotoIdx = idx;
        }
        renderizarFotoVisor(fila);
    }

    function renderizarFotoVisor(fila) {
        const stage = document.getElementById("rev-ia-visor-stage");
        const idxLbl = document.getElementById("rev-ia-foto-idx");
        const fotos = fila?.fotos || [];

        if (!fotos.length) {
            idxLbl.textContent = "0/0";
            stage.innerHTML = `<div class="rev-ia-visor-empty"><i class="fas fa-eye-slash"></i>No se encontró fotografía para este suministro/mes.</div>`;
            return;
        }

        const f = fotos[state.fotoIdx] || fotos[0];
        idxLbl.textContent = `${state.fotoIdx + 1}/${fotos.length}`;
        const urlPrimaria = f.url_publica || f.url_local;
        const urlRespaldo = f.url_local || f.url_publica;
        stage.innerHTML = `<img id="rev-ia-img" src="${esc(urlPrimaria)}" alt="${esc(f.archivo)}" onerror="if(!this.dataset.fb){this.dataset.fb='1';this.src='${esc(urlRespaldo)}';}">`;
        aplicarTransformFoto();
    }

    function cambiarFoto(delta) {
        const fila = state.filas.find((x) => x.id_matriz === state.filaActivaId);
        if (!fila || !fila.fotos || fila.fotos.length < 2) return;
        state.fotoIdx = (state.fotoIdx + delta + fila.fotos.length) % fila.fotos.length;
        state.rotacion = 0;
        state.zoom = 1;
        renderizarFotoVisor(fila);
    }

    function aplicarTransformFoto() {
        const img = document.getElementById("rev-ia-img");
        if (img) {
            img.style.transform = `scale(${state.zoom}) rotate(${state.rotacion}deg)`;
        }
        document.getElementById("rev-ia-zoom-reset").textContent = `${Math.round(state.zoom * 100)}%`;
    }

    function mostrarProgreso(visible, texto = "", pct = null, spinning = true) {
        const box = document.getElementById("rev-ia-progress-box");
        box.classList.toggle("visible", !!visible);
        if (!visible) return;
        document.getElementById("rev-ia-progress-txt").textContent = texto;
        const ico = document.getElementById("rev-ia-progress-ico");
        ico.className = spinning ? "fas fa-spinner fa-spin" : "fas fa-check-circle";
        if (pct !== null) {
            const p = Math.max(0, Math.min(100, Math.round(pct)));
            document.getElementById("rev-ia-progress-fill").style.width = `${p}%`;
            document.getElementById("rev-ia-progress-pct").textContent = `${p}%`;
        }
    }

    function actualizarBotonEnviar() {
        const btn = document.getElementById("rev-ia-btn-enviar-disc");
        const cntSpan = document.getElementById("ia-cnt-enviar");

        let candidatos;
        if (state.seleccionados.size > 0) {
            candidatos = state.filas.filter((f) => state.seleccionados.has(f.id_matriz) && !f.protegido_campo);
        } else {
            candidatos = state.filas.filter((f) => f.resultado === "DISCREPANCIA" && !f.protegido_campo && !f.enviado_revision);
        }
        cntSpan.textContent = candidatos.length;
        btn.disabled = candidatos.length === 0 || state.ejecutando;
    }

    async function iniciarProcesoIA() {
        if (state.ejecutando) return;
        if (!state.filas.length) {
            alert("Primero carga un lote presionando 'Cargar Lote'.");
            return;
        }

        const apiKey = document.getElementById("rev-ia-apikey").value.trim();
        if (!apiKey && !state.tieneKeyServidor) {
            alert("Ingresa tu API Key gratuita de Google AI Studio (aistudio.google.com/apikey).");
            document.getElementById("rev-ia-apikey").focus();
            return;
        }
        if (apiKey) localStorage.setItem(STORAGE_KEY_API, apiKey);

        const model = document.getElementById("rev-ia-model").value;
        const batchSize = Number(document.getElementById("rev-ia-batch").value) || 6;
        const delaySec = Math.max(1, Number(document.getElementById("rev-ia-delay").value) || 4);
        const autoEnviar = document.getElementById("rev-ia-auto-enviar").checked;
        const reanalizarTodo = document.getElementById("rev-ia-reanalizar").checked;

        // Procesar los que tienen foto (pendientes/error, o todos si marcó Re-analizar todo)
        const pendientes = state.filas.filter((f) => f.total_fotos > 0 && (reanalizarTodo || !f.analizado || f.resultado === "ERROR"));
        if (!pendientes.length) {
            alert("No hay registros pendientes con fotografía en este lote. (Marca 'Re-analizar todo' si deseas volver a leerlos).");
            return;
        }

        state.ejecutando = true;
        state.pausarSolicitado = false;
        document.getElementById("rev-ia-btn-iniciar").style.display = "none";
        document.getElementById("rev-ia-btn-pausar").style.display = "inline-flex";
        document.getElementById("rev-ia-btn-cargar").disabled = true;

        const total = pendientes.length;
        let procesados = 0;
        let idx = 0;
        let reintentosSeguidos = 0;

        try {
            while (idx < total && !state.pausarSolicitado) {
                const chunk = pendientes.slice(idx, idx + batchSize);
                const ids = chunk.map((x) => x.id_matriz);
                mostrarProgreso(
                    true,
                    `Analizando ${Math.min(idx + chunk.length, total)} de ${total} con ${model} (${chunk.length} fotos en 1 llamada)...`,
                    (procesados / total) * 100,
                    true
                );

                const resp = await fetch("/api/revalidacion_ia/procesar_lote", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({
                        ids,
                        api_key: apiKey,
                        model,
                        auto_enviar_pendientes: autoEnviar,
                    }),
                });
                const data = await resp.json();

                if (resp.status === 429 || resp.status === 503 || data.rate_limited || data.retryable) {
                    reintentosSeguidos++;
                    if (reintentosSeguidos > 6) {
                        mostrarProgreso(true, `Pausado tras varios reintentos: ${data.error || "Servidor saturado"}. Presiona Iniciar para continuar donde quedó.`, (procesados / total) * 100, false);
                        break;
                    }
                    const baseEspera = Number(data.retry_after_sec || 10);
                    const espera = Math.min(60, baseEspera + (reintentosSeguidos - 1) * 5);
                    const motivo = resp.status === 429 || data.rate_limited
                        ? "Límite gratuito (429)"
                        : `Alta demanda Gemini (${resp.status || "red"})`;
                    for (let s = espera; s > 0 && !state.pausarSolicitado; s--) {
                        mostrarProgreso(true, `${motivo}. Reintento ${reintentosSeguidos}/6 automáticamente en ${s}s...`, (procesados / total) * 100, true);
                        await dormir(1000);
                    }
                    continue; // Reintenta el mismo bloque sin perder avance
                }

                reintentosSeguidos = 0;

                if (!resp.ok || !data.success) {
                    mostrarProgreso(true, `Detenido: ${data.error || "Error en API"}`, (procesados / total) * 100, false);
                    alert("Error IA: " + (data.error || "No se pudo procesar el lote."));
                    break;
                }

                // Actualizar filas en memoria con la respuesta del servidor
                (data.filas || []).forEach((nueva) => {
                    const pos = state.filas.findIndex((x) => x.id_matriz === nueva.id_matriz);
                    if (pos >= 0) state.filas[pos] = nueva;
                });

                procesados += chunk.length;
                idx += batchSize;
                recalcularKpisLocal();
                renderizarTabla();

                if (idx < total && !state.pausarSolicitado) {
                    mostrarProgreso(
                        true,
                        `Procesados ${procesados}/${total} · Esperando ${delaySec}s (ritmo gratuito)...`,
                        (procesados / total) * 100,
                        true
                    );
                    await dormir(delaySec * 1000);
                }
            }

            if (state.pausarSolicitado) {
                mostrarProgreso(true, `Pausado (${procesados}/${total} guardados). Puedes reanudar en cualquier momento.`, (procesados / total) * 100, false);
            } else if (procesados >= total) {
                mostrarProgreso(true, `¡Completado! ${procesados} registros analizados y guardados.`, 100, false);
                // Refrescar tabla principal de Revalidación si se enviaron discrepancias automáticamente
                if (autoEnviar && typeof window.cargarLecturasRevalidacion === "function") {
                    window.cargarLecturasRevalidacion(1);
                }
            }
        } catch (err) {
            console.error("[REV-IA] Error en bucle:", err);
            mostrarProgreso(true, "Error de red. Todo lo procesado hasta ahora quedó guardado.", (procesados / total) * 100, false);
        } finally {
            state.ejecutando = false;
            document.getElementById("rev-ia-btn-iniciar").style.display = "inline-flex";
            document.getElementById("rev-ia-btn-pausar").style.display = "none";
            document.getElementById("rev-ia-btn-cargar").disabled = false;
            actualizarBotonEnviar();
        }
    }

    async function guardarCorreccionManual() {
        if (!state.filaActivaId) return;
        const btn = document.getElementById("rev-ia-btn-guardar-manual");
        btn.disabled = true;
        try {
            const resp = await fetch("/api/revalidacion_ia/actualizar_manual", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    id_matriz: state.filaActivaId,
                    lectura_ia_m3: document.getElementById("rev-ia-edit-lect").value.trim(),
                    nro_medidor_ia: document.getElementById("rev-ia-edit-med").value.trim(),
                    observacion_ia: document.getElementById("rev-ia-edit-obs").value.trim(),
                }),
            });
            const data = await resp.json();
            if (!data.success) {
                alert("Error: " + (data.error || "No se pudo guardar."));
                return;
            }
            const pos = state.filas.findIndex((x) => x.id_matriz === data.fila.id_matriz);
            if (pos >= 0) state.filas[pos] = data.fila;
            recalcularKpisLocal();
            renderizarTabla();
            seleccionarFilaVisor(data.fila.id_matriz);
        } finally {
            btn.disabled = false;
        }
    }

    async function enviarIdsARevision(ids) {
        if (!ids.length) return;
        const resp = await fetch("/api/revalidacion_ia/enviar_revision", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ ids }),
        });
        const data = await resp.json();
        if (!data.success) {
            alert("Error: " + (data.error || "No se pudo enviar a revisión."));
            return;
        }
        alert(data.mensaje);
        await cargarLote();
        if (typeof window.cargarLecturasRevalidacion === "function") {
            window.cargarLecturasRevalidacion(1);
        }
    }

    async function enviarFilaActivaARevision() {
        if (!state.filaActivaId) return;
        if (!confirm("¿Pasar este suministro (PENDIENTE) a Revisión Manual (POR MODIFICAR) con la lectura digitada?")) return;
        await guardarCorreccionManual();
        await enviarIdsARevision([state.filaActivaId]);
    }

    async function enviarDiscrepanciasMasivo() {
        let ids;
        if (state.seleccionados.size > 0) {
            ids = state.filas.filter((f) => state.seleccionados.has(f.id_matriz) && !f.protegido_campo).map((f) => f.id_matriz);
        } else {
            ids = state.filas.filter((f) => f.resultado === "DISCREPANCIA" && !f.protegido_campo && !f.enviado_revision).map((f) => f.id_matriz);
        }
        if (!ids.length) return;
        if (!confirm(`Se enviarán ${ids.length} registro(s) en estado PENDIENTE a Revisión Manual (POR MODIFICAR).\n\nLos registros ya descargados o validados en campo NO serán tocados. ¿Continuar?`)) {
            return;
        }
        await enviarIdsARevision(ids);
    }

    function exportarExcel() {
        const params = obtenerParamsFiltro();
        if (state.filtroResultado && state.filtroResultado !== "TODOS") {
            params.set("filtro_ia", state.filtroResultado);
        }
        window.location.href = `/api/revalidacion_ia/exportar_excel?${params.toString()}`;
    }

    window.abrirModalRevalidacionIA = abrirModal;
})();
