// --- VARIABLES GLOBALES ---
const menuToggle = document.getElementById('menu-toggle');
const sidebar = document.getElementById('sidebar');
const content = document.querySelector('.content');
const welcomeMessage = document.getElementById('welcome-message');

document.addEventListener('DOMContentLoaded', () => {
    // 1. Validación de Login (Si existe el form)
    const form = document.querySelector('form');
    if (form) {
        form.addEventListener('submit', (event) => {
            const user = document.getElementById('user').value.trim();
            const password = document.getElementById('password').value.trim();
            if (!user || !password) {
                event.preventDefault();
                alert('Por favor, complete todos los campos.');
            }
        });
    }

    // 2. Inicialización de navegación
    adjustContentWidth();
});

// --- MENÚ LATERAL ---
menuToggle.addEventListener('click', () => {
    sidebar.classList.toggle('active');
    adjustContentWidth();
});

function adjustContentWidth() {
    // Ajuste dinámico de ancho para evitar que el contenido se corte
    if (sidebar.classList.contains('active')) {
        content.style.width = '100%';
        content.style.marginLeft = '0';
    } else {
        // Solo aplicar margen si no estamos en móvil
        if (window.innerWidth > 768) {
            content.style.width = `calc(100% - 260px)`;
        } else {
            content.style.width = '100%';
        }
    }
}

// --- LÓGICA DE SECCIONES (CORE) ---
function showSection(sectionId) {
    // 🛡️ Verificación de permisos en cliente (el backend además valida cada petición)
    if (Array.isArray(window.SECCIONES_PERMITIDAS) && !window.SECCIONES_PERMITIDAS.includes(sectionId)) {
        const avisoPrev = document.getElementById('toast-sin-permiso');
        if (avisoPrev) avisoPrev.remove();
        const toast = document.createElement('div');
        toast.id = 'toast-sin-permiso';
        toast.textContent = 'Acceso denegado: no tienes permiso para ingresar a este módulo.';
        Object.assign(toast.style, {
            position: 'fixed', left: '50%', bottom: '26px', transform: 'translateX(-50%)',
            zIndex: '99999', background: '#b91c1c', color: '#fff', fontSize: '0.86rem',
            fontWeight: '600', padding: '12px 20px', borderRadius: '10px',
            boxShadow: '0 12px 30px rgba(15,23,42,.35)'
        });
        document.body.appendChild(toast);
        setTimeout(() => toast.remove(), 3500);
        return;
    }

    // ⚡ ALMACÉN: carga diferida. Solo se piden los datos la PRIMERA vez que se entra al módulo
    if (sectionId === 'almacen' && typeof window.cargarAlmacenInicial === 'function') {
        window.cargarAlmacenInicial();
    }

    const sections = document.querySelectorAll('.section');

    // 🔁 Ocultar TODO primero
    sections.forEach(section => {
        section.classList.remove('active');
        section.style.display = 'none'; 
    });

    // Mostrar la sección seleccionada
    const target = document.getElementById(sectionId);
    if (target) {
        target.classList.add('active');
        target.style.display = 'block';
    }

    // 🔁 Manejo específico de Asistencias y sus submódulos
    const subAsistencias = [
        'recaudacion', 'lecturas', 'distribucion', 'catastro',
        'inspecciones', 'medidores', 'persuasivas', 'norte', 'administrativo_1'
    ];

    // Si entramos a CUALQUIER sección que no sea asistencias, limpiamos los submódulos
    if (sectionId !== 'asistencias') {
        subAsistencias.forEach(id => {
            const div = document.getElementById(id);
            if (div) div.style.display = 'none';
        });
        const asistenciasDiv = document.getElementById('asistencias');
        if (asistenciasDiv) asistenciasDiv.style.display = 'none';
    } else {
        const asistenciasDiv = document.getElementById('asistencias');
        if (asistenciasDiv) asistenciasDiv.style.display = 'block';
    }

    // Ocultar mensaje de bienvenida
    if (welcomeMessage) {
        welcomeMessage.style.display = 'none';
    }

    // Sincronizar enlace activo del sidebar
    document.querySelectorAll('.sidebar ul li a').forEach(l => {
        l.classList.toggle('active-link', l.dataset.section === sectionId);
    });

    // Registrar acceso reciente en BD y actualizar tarjetas "Visitados recientemente"
    if (typeof registrarModuloReciente === 'function') {
        registrarModuloReciente(sectionId);
    }

    // Cerrar sidebar en móvil automáticamente al elegir sección
    if (window.innerWidth <= 768) {
        sidebar.classList.remove('active');
    }
}

// --- EVENTOS DE ENLACES SIDEBAR ---
const sidebarLinks = document.querySelectorAll('.sidebar ul li a');
sidebarLinks.forEach(link => {
    link.addEventListener('click', (e) => {
        const sectionId = link.dataset.section;

        if (sectionId) {
            e.preventDefault();
            showSection(sectionId);
        }
    });
});

// --- SELECT DE ASISTENCIAS ---
const asistenciaSelect = document.getElementById('tipo-asistencia-select');
if (asistenciaSelect) {
    asistenciaSelect.addEventListener('change', (e) => {
        const secciones = ['recaudacion', 'lecturas', 'distribucion', 'catastro', 'inspecciones', 'medidores', 'persuasivas', 'norte', 'administrativo_1'];

        secciones.forEach(id => {
            const el = document.getElementById(id);
            if (el) el.style.display = 'none';
        });

        const seleccion = e.target.value;
        const titulo = document.querySelector('#asistencias h2');
        
        if (titulo) {
            const texto = e.target.options[e.target.selectedIndex].text;
            titulo.textContent = seleccion ? `ASISTENCIA DE PERSONAL: ${texto.toUpperCase()}` : 'ASISTENCIA DE PERSONAL';
        }

        if (seleccion) {
            const mostrar = document.getElementById(seleccion);
            if (mostrar) mostrar.style.display = 'block';
            registrarAcceso(`asistencias_${seleccion}`);
        }
    });
}

// --- FUNCIÓN REGISTRO FETCH Y MÓDULOS RECIENTES ---
const _ultimoRegistroModulo = {};

function renderizarModulosRecientes() {
    const bloque = document.getElementById('bloque-recientes');
    const grid = document.getElementById('recent-cards-grid');
    if (!bloque || !grid) return;
    const lista = Array.isArray(window.MODULOS_RECIENTES) ? window.MODULOS_RECIENTES : [];
    if (!lista.length) {
        bloque.style.display = 'none';
        return;
    }
    bloque.style.display = '';
    grid.innerHTML = '';
    lista.slice(0, 6).forEach(m => {
        const card = document.createElement('div');
        card.className = 'recent-card';
        card.addEventListener('click', () => showSection(m.seccion));

        const icoWrap = document.createElement('div');
        icoWrap.className = 'recent-card-ico';
        const ico = document.createElement('i');
        ico.className = 'fas ' + (m.icono || 'fa-cube');
        icoWrap.appendChild(ico);

        const info = document.createElement('div');
        info.className = 'recent-card-info';
        const b = document.createElement('b');
        b.textContent = m.nombre || m.seccion;
        const sp = document.createElement('span');
        sp.textContent = m.hace || 'Hace un momento';
        info.appendChild(b);
        info.appendChild(sp);

        const arrow = document.createElement('i');
        arrow.className = 'fas fa-chevron-right recent-card-arrow';

        card.appendChild(icoWrap);
        card.appendChild(info);
        card.appendChild(arrow);
        grid.appendChild(card);
    });
}

function registrarModuloReciente(sectionId) {
    const subAsist = ['recaudacion', 'lecturas', 'distribucion', 'catastro', 'inspecciones', 'medidores', 'persuasivas', 'norte', 'administrativo_1'];
    const clave = subAsist.includes(sectionId) ? 'asistencias' : sectionId;
    const cat = window.CATALOGO_MODULOS || {};
    const meta = cat[clave];
    if (!meta) return;

    // Actualizar lista en memoria al instante (para que al volver al inicio ya salga primero)
    const actuales = Array.isArray(window.MODULOS_RECIENTES) ? window.MODULOS_RECIENTES : [];
    const filtrados = actuales.filter(x => x.seccion !== clave);
    filtrados.unshift({
        seccion: meta.seccion,
        nombre: meta.nombre,
        categoria: meta.categoria,
        icono: meta.icono,
        hace: 'Hace un momento'
    });
    window.MODULOS_RECIENTES = filtrados.slice(0, 6);
    renderizarModulosRecientes();

    // Anti-rebote de 15 s para no duplicar registros en BD al hacer clic repetido
    const ahora = Date.now();
    if (_ultimoRegistroModulo[clave] && (ahora - _ultimoRegistroModulo[clave]) < 15000) {
        return;
    }
    _ultimoRegistroModulo[clave] = ahora;
    registrarAcceso(clave);
}

function registrarAcceso(nombreModulo) {
    fetch('/registrar-modulo', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ modulo: nombreModulo })
    }).catch(err => console.error('Error al registrar acceso:', err));
}

// --- LOGO / HOME ---
const logoLink = document.getElementById('logo-link');
if (logoLink) {
    logoLink.addEventListener('click', (e) => {
        e.preventDefault();
        const sections = document.querySelectorAll('.section');
        sections.forEach(section => {
            section.classList.remove('active');
            section.style.display = 'none';
        });

        document.querySelectorAll('.sidebar ul li a').forEach(l => l.classList.remove('active-link'));
        renderizarModulosRecientes();
        if (welcomeMessage) welcomeMessage.style.display = 'flex';
        
        const asistencias = document.getElementById('asistencias');
        if (asistencias) asistencias.style.display = 'none';
    });
}

// --- PASSWORD TOGGLE ---
function togglePassword() {
        const passwordInput = document.getElementById('password');
        const eyeIcon = document.getElementById('eye-icon');
        if (passwordInput.type === 'password') {
            passwordInput.type = 'text';
            eyeIcon.classList.replace('fa-eye', 'fa-eye-slash');
        } else {
            passwordInput.type = 'password';
            eyeIcon.classList.replace('fa-eye-slash', 'fa-eye');
        }
    }

// --- CONTROL DE INACTIVIDAD ---
let inactivityTime = function () {
    let time;
    const maxIdleTime = 30 * 60 * 1000; 

    function logout() { window.location.href = '/logout'; }

    function resetTimer() {
        clearTimeout(time);
        time = setTimeout(logout, maxIdleTime);
    }

    window.onload = resetTimer;
    document.onmousemove = resetTimer;
    document.onkeypress = resetTimer;
    document.onclick = resetTimer;
    document.onscroll = resetTimer;
};
inactivityTime();


document.querySelector('form').addEventListener('submit', function(e) {
        const container = document.querySelector('.login-container');

        container.classList.add('animate-out');

        const form = this;
        e.preventDefault(); 
        setTimeout(() => {
            form.submit(); 
        }, 300); 
    });

document.addEventListener('DOMContentLoaded', function() {
    const menuToggle = document.getElementById('menu-toggle');
    const closeSidebar = document.getElementById('close-sidebar');
    const sidebar = document.getElementById('sidebar');

    // 1. Al cargar: Si es móvil, colapsar. Si es PC, asegurar que NO esté colapsado.
    if (window.innerWidth <= 768) {
        sidebar.classList.add('collapsed');
    } else {
        sidebar.classList.remove('collapsed');
    }

    // 2. Función para alternar (Funciona para ambos botones)
    function toggleMenu() {
        sidebar.classList.toggle('collapsed');
    }

    if (menuToggle) menuToggle.addEventListener('click', toggleMenu);
    if (closeSidebar) closeSidebar.addEventListener('click', toggleMenu);

    // 3. Ajuste opcional: Si el usuario cambia el tamaño de la ventana (Resizing)
    window.addEventListener('resize', function() {
        if (window.innerWidth > 768) {
            sidebar.classList.remove('collapsed');
        } else {
            sidebar.classList.add('collapsed');
        }
    });
});


function formatearNombreVisual(nombreCompleto) {
    if (!nombreCompleto) return "";

    // 1. Limpiamos espacios extra
    let nombreLimpio = nombreCompleto.trim().replace(/\s+/g, ' ');
    let partes = nombreLimpio.split(' ');

    // Si tiene 1 o 2 palabras, no hay mucho que reordenar de forma segura
    if (partes.length < 3) return nombreLimpio;

    // 2. Diccionario de nombres de pila masculinos y femeninos muy comunes
    // Puedes agregar más según la recurrencia en tu personal
    const nombresComunes = [
        'JUAN', 'JOSE', 'LUIS', 'CARLOS', 'JULIO', 'JORGE', 'VICTOR', 'ROBERTO', 
        'MIGUEL', 'CESAR', 'PEDRO', 'MANUEL', 'JESUS', 'FRANCISCO', 'ALDAIR', 
        'KEVIN', 'BRAYAN', 'DIEGO', 'RENZO', 'EDGAR', 'OSCAR', 'FERNANDO', 
        'CRISTIAN', 'CHRISTIAN', 'MARIA', 'ROSA', 'ANA', 'CARMEN', 'LUZ', 
        'FLOR', 'RUTH', 'DIANA', 'CLAUDIA', 'MILAGROS', 'LEYSER', 'OSMAN', 
        'EDINSON', 'YERSON', 'JEFERSON', 'ERIKA', 'EVA', 'MARIBEL', 'JAIME',
        'RAUL', 'JERRY', 'DANTE', 'ADRIANA', 'ISABEL'
    ];

    // Evaluamos si la PRIMERA palabra es un nombre común
    let empiezaConNombre = nombresComunes.includes(partes[0].toUpperCase());

    if (empiezaConNombre) {
        // Asumimos formato: [Nombres] [Apellidos] -> Lo pasamos a: [Apellidos] [Nombres]
        if (partes.length === 3) {
            // Ej: JULIO RODRIGUEZ MARQUINA -> RODRIGUEZ MARQUINA JULIO
            return `${partes[1]} ${partes[2]} ${partes[0]}`;
        } else if (partes.length === 4) {
            // Ej: JULIO ALDAIR RODRIGUEZ MARQUINA -> RODRIGUEZ MARQUINA JULIO ALDAIR
            return `${partes[2]} ${partes[3]} ${partes[0]} ${partes[1]}`;
        } else {
            // Si tiene 5 o más palabras (ej. nombres largos o apellidos compuestos)
            // Asumimos que las últimas dos son los apellidos
            let nombres = partes.slice(0, partes.length - 2).join(' ');
            let apellidos = partes.slice(partes.length - 2).join(' ');
            return `${apellidos} ${nombres}`;
        }
    }

    // Si no empezó con un nombre común, asumimos que ya es [Apellidos] [Nombres]
    // Ej: SANCHEZ CARRASCO JOSE MANUEL
    return nombreLimpio;
}


// ====================================================================
// LÓGICA DEL MAPA DE CALOR (LUNES A DOMINGO + FERIADOS)
// ====================================================================
document.addEventListener('DOMContentLoaded', () => {
    const areaSelect = document.getElementById('smart-attn-area');
    const mesInput = document.getElementById('smart-attn-mes');
    const heatmapContainer = document.getElementById('smart-attn-heatmap-container');
    const grid = document.getElementById('smart-attn-grid');

    // Lunes al inicio, Domingo como última columna
    const diasSemana = ['Lun', 'Mar', 'Mié', 'Jue', 'Vie', 'Sáb', 'Dom'];
    const nombresMeses = ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"];

    const hoy = new Date();
    mesInput.value = `${hoy.getFullYear()}-${(hoy.getMonth() + 1).toString().padStart(2, '0')}`;

    async function generarCalendario() {
        const area = areaSelect.value;
        if (!area) {
            heatmapContainer.style.display = 'none';
            return;
        }

        heatmapContainer.style.display = 'block';
        grid.innerHTML = '<div style="grid-column: span 7; text-align: center; color: #94a3b8; padding: 20px;">Cargando calendario...</div>';
        
        const [year, month] = mesInput.value.split('-');
        const mesIndex = parseInt(month) - 1;
        const diasEnMes = new Date(year, month, 0).getDate();

        document.getElementById('smart-attn-mes-titulo').innerHTML = `${nombresMeses[mesIndex]} ${year} <span class="smart-attn-badge" id="smart-attn-dias-badge">${diasEnMes} Días</span>`;

        let diasConAsistencia = [];
        let diasFeriados = [];
        
        try {
            const response = await fetch(`/verificar-asistencias-mes?area=${area}&anio=${year}&mes=${month}`);
            if (response.ok) {
                const data = await response.json();
                diasConAsistencia = data.dias || [];
                diasFeriados = data.feriados || [];
            }
        } catch (error) {
            console.error("Error al consultar asistencias:", error);
        }

        grid.innerHTML = ''; 

        // 📌 Alinear el primer día del mes con la columna correcta de la semana (Lunes = 0, Domingo = 6)
        const primerDiaMes = new Date(year, mesIndex, 1);
        let diaInicioIndex = (primerDiaMes.getDay() + 6) % 7; 

        // Crear celdas vacías de relleno si el mes no empieza en Lunes
        for (let p = 0; p < diaInicioIndex; p++) {
            const emptyDiv = document.createElement('div');
            emptyDiv.style.visibility = 'hidden';
            emptyDiv.style.pointerEvents = 'none';
            grid.appendChild(emptyDiv);
        }

        // Generar los días del mes
        for (let i = 1; i <= diasEnMes; i++) {
            const fechaActual = new Date(year, mesIndex, i);
            const diaSemanaIndex = (fechaActual.getDay() + 6) % 7; // 6 es Domingo
            
            const div = document.createElement('div');
            div.className = 'smart-attn-day';
            
            // 🎨 Jerarquía de colores: Feriado > Domingo > Asistido > Vacío
            if (diasFeriados.includes(i)) {
                div.classList.add('status-feriado'); // 🟠 Feriado
            } else if (diaSemanaIndex === 6) {
                div.classList.add('status-domingo'); // 🔴 Domingo
            } else if (diasConAsistencia.includes(i)) {
                div.classList.add('status-completo'); // 🟢 Con asistencia guardada
            } else {
                div.classList.add('status-vacio'); // ⚪ Sin registro
            }

            div.innerHTML = `
                <span class="smart-attn-day-name">${diasSemana[diaSemanaIndex]}</span>
                <span>${i}</span>
            `;

            // 🔥 Evento click para abrir la tabla del día
            div.addEventListener('click', () => {
                const fechaString = `${year}-${month}-${i.toString().padStart(2, '0')}`;
                const nombreMes = nombresMeses[mesIndex];
                const seccionDestino = document.getElementById(area);
                
                if (seccionDestino) {
                    const contenedorAsistencias = document.getElementById('asistencias');
                    if (contenedorAsistencias) {
                        contenedorAsistencias.style.display = 'none';
                        contenedorAsistencias.classList.remove('active');
                    }
                    
                    seccionDestino.style.display = 'block';
                    seccionDestino.classList.add('active');
                    
                    if(area === 'lecturas') {
                        document.getElementById('mes-lecturas').value = nombreMes;
                        const inputFecha = document.getElementById('fecha-lecturas');
                        inputFecha.value = fechaString;
                        inputFecha.dispatchEvent(new Event('change'));
                    } 
                    else if(area === 'recaudacion') {
                        document.getElementById('mes').value = nombreMes;
                        const inputFecha = document.getElementById('fecha');
                        inputFecha.value = fechaString;
                        inputFecha.dispatchEvent(new Event('change')); 
                    }
                    else if(area === 'distribucion') {
                        document.getElementById('mes-distribucion').value = nombreMes;
                        const inputFecha = document.getElementById('fecha-distribucion');
                        inputFecha.value = fechaString;
                        inputFecha.dispatchEvent(new Event('change')); 
                    }
                    else if(area === 'catastro') {
                        document.getElementById('mes-catastro').value = nombreMes;
                        const inputFecha = document.getElementById('fecha-catastro');
                        inputFecha.value = fechaString;
                        inputFecha.dispatchEvent(new Event('change')); 
                    }
                    else if(area === 'inspecciones') {
                        document.getElementById('mes-inspecciones').value = nombreMes;
                        const inputFecha = document.getElementById('fecha-inspecciones');
                        inputFecha.value = fechaString;
                        inputFecha.dispatchEvent(new Event('change')); 
                    }
                    else if(area === 'medidores') {
                        document.getElementById('mes-medidores').value = nombreMes;
                        const inputFecha = document.getElementById('fecha-medidores');
                        inputFecha.value = fechaString;
                        inputFecha.dispatchEvent(new Event('change')); 
                    }
                    else if(area === 'persuasivas') {
                        document.getElementById('mes-persuasivas').value = nombreMes;
                        const inputFecha = document.getElementById('fecha-persuasivas');
                        inputFecha.value = fechaString;
                        inputFecha.dispatchEvent(new Event('change')); 
                    }
                    else if(area === 'norte') {
                        document.getElementById('mes-norte').value = nombreMes;
                        const inputFecha = document.getElementById('fecha-norte');
                        inputFecha.value = fechaString;
                        inputFecha.dispatchEvent(new Event('change')); 
                    }
                    else if(area === 'administrativo_1') {
                        document.getElementById('mes-administrativo_1').value = nombreMes;
                        const inputFecha = document.getElementById('fecha-administrativo_1');
                        inputFecha.value = fechaString;
                        inputFecha.dispatchEvent(new Event('change')); 
                    }
                }
            });

            grid.appendChild(div);
        }
    }

    window.actualizarCalendario = generarCalendario;

    areaSelect.addEventListener('change', generarCalendario);
    mesInput.addEventListener('change', generarCalendario);
});

function volverAlCalendario(seccionActual) {
    const seccion = document.getElementById(seccionActual);
    const asistencias = document.getElementById('asistencias');

    if (seccion) {
        seccion.style.display = 'none';
        seccion.classList.remove('active');
    }
    if (asistencias) {
        asistencias.style.display = 'block';
        asistencias.classList.add('active');

        if (typeof window.actualizarCalendario === 'function') {
            window.actualizarCalendario();
        }
    }
}

// Funciones para abrir y cerrar los modales de leyendas
function abrirModalLeyendas(modalId) {
    const modal = document.getElementById(modalId);
    if (modal) modal.classList.add('active');
}

function cerrarModalLeyendas() {
    // Busca directamente el ID de tu único modal y lo cierra
    document.getElementById('modal-leyendas').classList.remove('active');
}

// Cerrar modal si el usuario hace clic fuera de la caja blanca
document.addEventListener('click', function(event) {
    if (event.target.classList.contains('smart-modal-overlay')) {
        event.target.classList.remove('active');
    }
});

(function () {
    'use strict';
 
    // ------------------------------------------------------------------------
    // CATÁLOGOS
    // ------------------------------------------------------------------------
    const ESTADOS = [
        ['A', 'DÍA ASISTIDO'], ['MJ', 'MEDIA JORNADA'], ['DT', 'DOMINGO TRABAJADO'], ['FT', 'FERIADO TRABAJADO'],
        ['LG', 'LICENCIA CON GOCE DE HABER'], ['DM', 'DESCANSO MÉDICO'], ['V', 'VACACIONES'],
        ['LSG', 'LICENCIA SIN GOCE DE HABER'], ['F', 'FALTA'], ['R', 'RENUNCIÓ'],
        ['SU', 'SUSP. PERFECTA LABORES'], ['CE', 'CESE'], ['FG', 'FERIADO GANADO'],
        ['LD', 'LICENCIA POR DEFUNCION'], ['DC', 'DIA COMPENSADO'], ['AP', 'ASISTENCIA PROYECTADA'],
        ['LP', 'LICENCIA PATERNIDAD'], ['TC', 'TERMINO DE CONTRATO'],
    ];
    const TITULO_ESTADO = Object.fromEntries(ESTADOS);
    const ESTADOS_DOMINGO = ['DT', 'DC', 'FT'];
    const ESTADOS_HABILITAN = ['A', 'DT', 'FT', 'DC'];   // estados que permiten pasajes/viáticos/ruta
 
    // ------------------------------------------------------------------------
    // CONFIGURACIÓN POR ÁREA  (clave = id de la <div class="section">)
    //   sufijo       -> ids del HTML: mes<sufijo>, fecha<sufijo>, nuevo-empleado-selector<sufijo>
    //   api          -> URLs: /cargar-asistencia<api>, /guardar-asistencia-detalle<api>, /eliminar-asistencia<api>
    //   modulo       -> nombre para /registrar-modulo
    //   domingo      -> estados permitidos en domingo      (por defecto ESTADOS_DOMINGO)
    //   habilitan    -> estados que habilitan los campos   (null = sin restricción)
    //   btnAgregar   -> id del botón "+" si no sigue el patrón
    // ------------------------------------------------------------------------
    const AREAS = {
        recaudacion:      { sufijo: '',                  api: '',                  modulo: 'asistencias_recaudacion', domingo: ['DT'], habilitan: null },
        lecturas:         { sufijo: '-lecturas',         api: '-lectura',          modulo: 'asistencias_lecturas', btnAgregar: 'agregar-empleado-btn-lectura' },
        distribucion:     { sufijo: '-distribucion',     api: '-distribucion',     modulo: 'asistencias_distribucion' },
        catastro:         { sufijo: '-catastro',         api: '-catastro',         modulo: 'asistencias_catastro' },
        inspecciones:     { sufijo: '-inspecciones',     api: '-inspecciones',     modulo: 'asistencias_inspecciones' },
        medidores:        { sufijo: '-medidores',        api: '-medidores',        modulo: 'asistencias_medidores' },
        persuasivas:      { sufijo: '-persuasivas',      api: '-persuasivas',      modulo: 'asistencias_persuasivas' },
        norte:            { sufijo: '-norte',            api: '-norte',            modulo: 'asistencias_norte', habilitan: ['A', 'DT', 'FT'] },
        administrativo_1: { sufijo: '-administrativo_1', api: '-administrativo_1', modulo: 'asistencias_administrativo' },
    };
 
    const UI = {};              // estado por área: { choices }
    const cargaActual = {};     // evita que una carga vieja pise a una nueva
    let catalogoPromise = null; // /añadir-empleados se pide UNA sola vez para las 9 áreas
 
    // ------------------------------------------------------------------------
    // UTILIDADES
    // ------------------------------------------------------------------------
    const $ = (id) => document.getElementById(id);
 
    function esc(v) {
        return String(v ?? '').replace(/[&<>"']/g, (c) =>
            ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
    }
 
    function postJSON(url, body) {
        return fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
    }
 
    function enSegundoPlano(promesa) {
        promesa.catch((err) => console.warn('Petición secundaria falló:', err));
    }
 
    function diaSemana(fechaStr) {
        return fechaStr ? new Date(fechaStr + 'T00:00:00').getDay() : null;
    }
 
    function nombreVisual(nombre) {
        return typeof window.formatearNombreVisual === 'function' ? window.formatearNombreVisual(nombre) : (nombre || '');
    }
 
    function renumerar(tbody) {
        Array.from(tbody.children).forEach((fila, i) => {
            const td = fila.querySelector('td:first-child');
            if (td) td.textContent = i + 1;
        });
    }
 
    function fechaISO(d) {
        return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
    }
 
    function refs(area) {
        const cfg = AREAS[area];
        const s = cfg.sufijo;
        const sec = $(area);
        return {
            cfg,
            sec,
            mes: $('mes' + s),
            fecha: $('fecha' + s),
            tbody: sec ? sec.querySelector('table tbody') : null,
            selector: $('nuevo-empleado-selector' + s),
            btnAgregar: $(cfg.btnAgregar || ('agregar-empleado-btn' + s)),
            btnGuardar: sec ? sec.querySelector('.smart-btn-guardar-principal') : null,
        };
    }
 
    function obtenerCatalogo() {
        if (!catalogoPromise) {
            catalogoPromise = fetch('/añadir-empleados')
                .then((r) => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
                .catch((err) => { catalogoPromise = null; throw err; });
        }
        return catalogoPromise;
    }
 
    // ------------------------------------------------------------------------
    // FILA DE LA TABLA
    // ------------------------------------------------------------------------
    function opcionesEstado(cfg, dia, seleccionado) {
        const actual = (seleccionado || '').trim();
        const codigos = dia === 0 ? [...(cfg.domingo || ESTADOS_DOMINGO)] : ESTADOS.map((e) => e[0]);
        if (actual && !codigos.includes(actual)) codigos.push(actual);   // nunca perder un estado ya guardado
        const estilo = 'style="color: #1e293b; font-weight: 500; background: #ffffff;"';
        let html = `<option value=" " ${estilo} title="Sin Asignar"> </option>`;
        codigos.forEach((c) => {
            html += `<option value="${c}" ${estilo} title="${esc(TITULO_ESTADO[c] || c)}"${c === actual ? ' selected' : ''}>${c}</option>`;
        });
        return html;
    }
 
    function crearFila(area, emp, numero, esExtra, dia) {
        const { cfg } = refs(area);
        const esPR = emp.pasajes === 'PR';
        const pasajes = !esPR && emp.pasajes ? emp.pasajes : '';
 
        const tr = document.createElement('tr');
        tr.dataset.idEmpleado = String(emp.id_empleado);
        if (esExtra) tr.dataset.extra = '1';
 
        tr.innerHTML = `
            <td style="color: #94a3b8; font-weight: bold; font-size: 14px;">${numero}</td>
            <td><span style="background: #f8fafc; padding: 4px 8px; border-radius: 4px; font-family: monospace; color: #64748b;">${esc(emp.dni)}</span></td>
            <td style="color: #0369a1; font-weight: 700;">${esc(emp.nombre_visual || nombreVisual(emp.nombres))}</td>
            <td style="color: #64748b; font-size: 12px; letter-spacing: 0.3px;">${esc(emp.cargo)}</td>
            <td style="width: 130px;">
                <select name="estado">${opcionesEstado(cfg, dia, emp.estado)}</select>
                <input type="hidden" name="id_empleado" value="${esc(emp.id_empleado)}">
            </td>
            <td style="width: 170px;">
                <div class="ui-merged-group">
                    <input type="number" name="pasajes" class="pasajes-input" step="0.01" min="0" placeholder="0.00"
                        value="${esc(pasajes)}" ${esPR ? 'disabled' : ''} style="width: 60%;">
                    <select name="pasajes" class="pasajes-select" style="width: 40%; padding-left: 5px !important;">
                        <option value="">Sel.</option>
                        <option value="PR" ${esPR ? 'selected' : ''}>PR</option>
                    </select>
                </div>
            </td>
            <td style="width: 110px;">
                <div style="position: relative;">
                    <span style="position: absolute; left: 12px; top: 11px; color: #94a3b8; font-weight: bold; font-size: 12px; pointer-events: none;">S/</span>
                    <input type="number" name="viaticos" step="0.01" min="0" placeholder="0.00" value="${esc(emp.viaticos || '')}" style="padding-left: 30px !important;">
                </div>
            </td>
            <td><input type="text" name="ruta" placeholder="Destino..." value="${esc(emp.ruta || '')}"></td>
            <td style="text-align: center; width: 60px;">
                <button type="button" class="eliminar-fila-btn js-eliminar ui-btn-delete-icon" title="Eliminar Registro">
                    <i class="far fa-trash-alt"></i>
                </button>
            </td>`;
 
        const sEstado = tr.querySelector('select[name="estado"]');
        const iPasajes = tr.querySelector('.pasajes-input');
        const sPasajes = tr.querySelector('.pasajes-select');
        const iViaticos = tr.querySelector('input[name="viaticos"]');
        const iRuta = tr.querySelector('input[name="ruta"]');
 
        // 🔹 Auditoría de cambios (mismo formato que antes)
        const auditar = (el, tipo, { anterior = true, trim = false } = {}) => {
            let previo = el.value;
            el.addEventListener('change', () => {
                const nuevo = trim ? el.value.trim() : el.value;
                if (nuevo === previo) return;
                const body = { id_empleado: emp.id_empleado, tipo, nuevo_valor: nuevo };
                if (anterior) body.valor_anterior = previo;
                previo = nuevo;
                enSegundoPlano(postJSON('/auditar-cambio-pasajes', body));
            });
        };
        auditar(sEstado, 'estado');
        auditar(iPasajes, 'monto', { trim: true });
        auditar(sPasajes, 'select', { anterior: false });
        auditar(iViaticos, 'viaticos');
        auditar(iRuta, 'ruta', { trim: true });
 
        // 🔹 "PR" bloquea el monto
        sPasajes.addEventListener('change', () => {
            if (sPasajes.value === 'PR') { iPasajes.value = ''; iPasajes.disabled = true; }
            else { iPasajes.disabled = false; }
        });
 
        // 🔹 Solo ciertos estados permiten pasajes / viáticos / ruta
        const habilitan = 'habilitan' in cfg ? cfg.habilitan : ESTADOS_HABILITAN;
        if (habilitan) {
            const aplicar = () => {
                const ok = habilitan.includes(sEstado.value.trim());
                [iPasajes, iViaticos, iRuta].forEach((c) => { c.disabled = !ok; if (!ok) c.value = ''; });
                if (ok && sPasajes.value === 'PR') iPasajes.disabled = true;
            };
            sEstado.addEventListener('change', aplicar);
            aplicar();
        }
 
        tr.querySelector('.js-eliminar').addEventListener('click', () => eliminarFila(area, tr, emp));
        return tr;
    }
 
    // ------------------------------------------------------------------------
    // ACCIONES
    // ------------------------------------------------------------------------
    async function cargarEmpleados(area) {
        const r = refs(area);
        const fechaStr = r.fecha.value;
        if (!fechaStr) { alert('Seleccione una fecha válida.'); return; }
 
        const token = (cargaActual[area] = (cargaActual[area] || 0) + 1);
        r.tbody.innerHTML = '<tr><td colspan="9" style="text-align:center; color:#94a3b8; padding:20px;">Cargando...</td></tr>';
 
        try {
            const resp = await fetch(`/cargar-asistencia${r.cfg.api}?fecha=${encodeURIComponent(fechaStr)}`);
            const data = await resp.json().catch(() => ({}));
            if (token !== cargaActual[area]) return;          // llegó una carga más reciente
            r.tbody.innerHTML = '';
            if (UI[area]) UI[area].tipoHoja = data.tipo || null;
 
            if (!resp.ok) { alert(data.mensaje || data.error || 'No se pudieron cargar los empleados.'); return; }
 
            // 🔒 Defensa: una sola fila por empleado
            const vistos = new Set();
            const empleados = (Array.isArray(data.datos) ? data.datos : []).filter((e) => {
                const id = String(e.id_empleado);
                if (vistos.has(id)) return false;
                vistos.add(id);
                return true;
            });
 
            if (!empleados.length) { alert('No hay empleados sin asistencia para esta fecha.'); return; }
 
            empleados.forEach((e) => { e.nombre_visual = nombreVisual(e.nombres); });
            empleados.sort((a, b) => a.nombre_visual.localeCompare(b.nombre_visual));
 
            const dia = diaSemana(fechaStr);
            const frag = document.createDocumentFragment();
            empleados.forEach((e, i) => frag.appendChild(crearFila(area, e, i + 1, false, dia)));
            r.tbody.appendChild(frag);
            actualizarContexto(area);
        } catch (err) {
            if (token !== cargaActual[area]) return;
            r.tbody.innerHTML = '';
            console.error(`[${area}] Error al cargar empleados:`, err);
            alert('Ocurrió un error al cargar los empleados.');
        }
    }
 
    async function agregarExtra(area) {
        const r = refs(area);
        const ui = UI[area];
        const valor = ui.choices ? ui.choices.getValue(true) : r.selector.value;
        if (!valor) { alert('Seleccione un empleado válido.'); return; }
 
        let catalogo;
        try { catalogo = await obtenerCatalogo(); }
        catch (err) { alert('No se pudieron cargar los empleados.'); return; }
 
        const emp = catalogo.find((e) => String(e.id_empleado) === String(valor));
        if (!emp) { alert('Empleado no válido.'); return; }
 
        const yaEsta = Array.from(r.tbody.querySelectorAll('tr[data-id-empleado]'))
            .some((tr) => tr.dataset.idEmpleado === String(emp.id_empleado));
        if (yaEsta) { alert('El empleado ya está en la tabla.'); return; }
 
        const fila = crearFila(area, { ...emp, nombre_visual: nombreVisual(emp.nombres) },
            r.tbody.querySelectorAll('tr[data-id-empleado]').length + 1, true, diaSemana(r.fecha.value));
        r.tbody.appendChild(fila);
        renumerar(r.tbody);
 
        enSegundoPlano(postJSON('/auditar-agregar-empleado', { id_empleado: emp.id_empleado }));
    }
 
    async function eliminarFila(area, tr, emp) {
        const r = refs(area);
 
        // Extra aún no guardado: solo se quita de la tabla
        if (tr.dataset.extra === '1') { tr.remove(); renumerar(r.tbody); return; }
 
        const fechaStr = r.fecha.value;
        if (!confirm(`¿Estás seguro de eliminar a ${emp.nombres} de la asistencia del ${fechaStr}?`)) return;
 
        try {
            const resp = await postJSON(`/eliminar-asistencia${r.cfg.api}`, { id_empleado: emp.id_empleado, fecha: fechaStr });
            const data = await resp.json().catch(() => ({}));
            // 404 = nunca se guardó (hoja nueva): igual se quita de la tabla
            if (resp.ok || resp.status === 404) {
                tr.remove();
                renumerar(r.tbody);
            } else {
                alert(data.message || 'No se pudo eliminar el registro.');
                if (data.bloqueado) actualizarBloqueoSeccion(area, true);
            }
        } catch (err) {
            console.error(`[${area}] Error al eliminar:`, err);
            alert('Fallo de conexión con el servidor.');
        }
    }
 
    async function guardarAsistencia(area) {
        const r = refs(area);
        const filas = Array.from(r.tbody.querySelectorAll('tr[data-id-empleado]'));
        if (!filas.length) { alert('No hay empleados añadidos.'); return; }
 
        const fechaStr = r.fecha.value;
        if (!fechaStr) { alert('Seleccione una fecha válida.'); return; }
 
        const vistos = new Set();
        const asistencias = [];
        filas.forEach((f) => {
            const id = f.dataset.idEmpleado;
            if (vistos.has(id)) return;            // nunca enviar el mismo empleado dos veces
            vistos.add(id);
 
            const estado = (f.querySelector('select[name="estado"]').value || '').trim();
            const sPasajes = f.querySelector('.pasajes-select');
            const iPasajes = f.querySelector('.pasajes-input');
            let pasajes = 0;
            if (sPasajes && sPasajes.value === 'PR') pasajes = 'PR';
            else if (iPasajes && iPasajes.value.trim() !== '') pasajes = parseFloat(iPasajes.value) || 0;
            const ruta = (f.querySelector('input[name="ruta"]').value || '').trim();
            const viaticos = parseFloat(f.querySelector('input[name="viaticos"]').value) || 0;
 
            if (!estado && pasajes === 0 && viaticos === 0 && !ruta) return;   // fila vacía
 
            asistencias.push({
                mes: r.mes.value, fecha: fechaStr, estado, pasajes, ruta, viaticos,
                id_empleado: id, es_extra: f.dataset.extra === '1',
            });
        });
 
        if (!asistencias.length) { alert('No hay asistencias registradas para guardar.'); return; }
 
        if (r.btnGuardar) r.btnGuardar.disabled = true;   // evita doble clic = doble envío
        try {
            const resp = await postJSON(`/guardar-asistencia-detalle${r.cfg.api}`, { asistencias });
            const data = await resp.json().catch(() => ({}));
            if (!resp.ok) {
                alert(data.message || 'Error al guardar la asistencia');
                if (data.bloqueado) actualizarBloqueoSeccion(area, true);
                return;
            }
 
            alert(data.message || 'Asistencia guardada correctamente.');
            enSegundoPlano(postJSON('/auditar-guardar-asistencia', { fecha: fechaStr }));
 
            // Los extras que se guardaron ya son registros normales (eliminar => borra en BD)
            const guardados = new Set(asistencias.map((a) => a.id_empleado));
            filas.forEach((f) => { if (guardados.has(f.dataset.idEmpleado)) delete f.dataset.extra; });
        } catch (err) {
            console.error(`[${area}] Error al guardar:`, err);
            alert('Fallo de conexión con el servidor.');
        } finally {
            if (r.btnGuardar) r.btnGuardar.disabled = false;
        }
    }
 
 
    // ------------------------------------------------------------------------
    // CONTROL DE PERIODOS (26 al 25) — el backend decide; aquí solo se muestra
    // ------------------------------------------------------------------------
    const MESES = ['Enero', 'Febrero', 'Marzo', 'Abril', 'Mayo', 'Junio', 'Julio', 'Agosto', 'Septiembre', 'Octubre', 'Noviembre', 'Diciembre'];
    const MESES_CORTOS = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic'];
    const cachePeriodo = {};          // periodo -> { ts, data }
    let datosPanel = null, panelTs = 0, panelToken = 0;
 
    function periodoDeFecha(fechaStr) {
        let [y, m, d] = fechaStr.split('-').map(Number);
        if (d >= 26) { m += 1; if (m === 13) { m = 1; y += 1; } }
        return `${y}-${String(m).padStart(2, '0')}`;
    }
 
    const fechaCorta = (iso) => { const [, m, d] = iso.split('-'); return `${Number(d)} ${MESES_CORTOS[Number(m) - 1]}`; };
    const nombrePeriodo = (p) => { const [y, m] = p.split('-'); return `${MESES[Number(m) - 1]} ${y}`; };
    const fmtHasta = (s) => { const [f, h] = s.split(' '); const [y, m, d] = f.split('-'); return `${d}/${m}/${y} ${h}`; };
 
    function claseEstado(st) {
        if (st.modo === 'reabierto') return 'reabierto';
        return st.abierto ? 'abierto' : 'cerrado';
    }
 
    function textoEstado(st) {
        const rango = `${fechaCorta(st.inicio)} al ${fechaCorta(st.fin)}`;
        const quien = st.actualizado_por ? ` por ${esc(st.actualizado_por)}` : '';
        const motivo = st.motivo ? ` · Motivo: ${esc(st.motivo)}` : '';
        if (st.modo === 'reabierto') return `🔓 Periodo reabierto (${rango}) hasta el <b>${fmtHasta(st.abierto_hasta)}</b>${quien}${motivo}`;
        if (st.abierto) return `🟢 Periodo abierto (${rango})`;
        const base = `🔒 Periodo cerrado (${rango})${st.modo === 'cerrado_manual' ? ' manualmente' + quien : ''}${motivo}`;
        return st.puede_registrar
            ? `${base} · <b>Como administrador puedes registrar igualmente.</b>`
            : `${base} · <b>Solo lectura.</b> Solicita la reapertura a un administrador de periodos.`;
    }
 
    async function obtenerEstadoPeriodo(fechaStr, forzar = false) {
        const p = periodoDeFecha(fechaStr);
        const c = cachePeriodo[p];
        if (!forzar && c && Date.now() - c.ts < 30000) return c.data;
        const resp = await fetch(`/asistencia/periodo?fecha=${encodeURIComponent(fechaStr)}`);
        if (!resp.ok) throw new Error('HTTP ' + resp.status);
        const data = await resp.json();
        cachePeriodo[p] = { ts: Date.now(), data };
        return data;
    }
 
    async function actualizarBloqueoSeccion(area, forzar = false) {
        const r = refs(area);
        if (!r.sec || !r.fecha.value) return;
        let st;
        try { st = await obtenerEstadoPeriodo(r.fecha.value, forzar); }
        catch (err) { console.warn('No se pudo consultar el periodo:', err); return; }
 
        let banner = r.sec.querySelector('.asis-periodo-banner');
        if (!banner) {
            banner = document.createElement('div');
            const tabla = r.sec.querySelector('.smart-table-scroll-container');
            tabla ? tabla.parentNode.insertBefore(banner, tabla) : r.sec.prepend(banner);
        }
        banner.className = 'asis-periodo-banner ' + claseEstado(st);
        banner.innerHTML = textoEstado(st);
 
        const bloqueado = !st.puede_registrar;
        r.sec.classList.toggle('asis-solo-lectura', bloqueado);
        [r.btnGuardar, r.btnAgregar].forEach((b) => { if (b) b.disabled = bloqueado; });
        const ui = UI[area];
        if (ui && ui.choices && typeof ui.choices.disable === 'function') bloqueado ? ui.choices.disable() : ui.choices.enable();
 
        r.tbody.querySelectorAll('input, select, button').forEach((el) => {
            if (bloqueado && !el.disabled) { el.dataset.asisLock = '1'; el.disabled = true; }
            else if (!bloqueado && el.dataset.asisLock) { el.disabled = false; delete el.dataset.asisLock; }
        });
    }
 
    // ----- Panel en el calendario -----
    async function refrescarPanelPeriodos() {
        const cont = $('smart-attn-heatmap-container');
        const mesInput = $('smart-attn-mes');
        if (!cont || !mesInput || !mesInput.value) return;
 
        let panel = $('asis-periodos-panel');
        if (!panel) {
            panel = document.createElement('div');
            panel.id = 'asis-periodos-panel';
            const header = cont.querySelector('.smart-attn-heatmap-header');
            header ? header.insertAdjacentElement('afterend', panel) : cont.prepend(panel);
        }
 
        const mes = mesInput.value;
        const token = ++panelToken;
        let data;
        try {
            const resp = await fetch(`/asistencia/periodos-mes?mes=${encodeURIComponent(mes)}`);
            if (!resp.ok) throw new Error('HTTP ' + resp.status);
            data = await resp.json();
        } catch (err) {
            console.warn('No se pudo consultar periodos:', err);
            return;
        }
        if (token !== panelToken) return;
 
        datosPanel = { mes, ...data };
        panelTs = Date.now();
        data.periodos.forEach((st) => { cachePeriodo[st.periodo] = { ts: panelTs, data: st }; });
 
        panel.innerHTML = data.periodos.map((st) => {
            let acciones = '';
            if (data.es_admin) {
                const horas = data.horas_reapertura.map((h) => `<option value="${h}">${h} h</option>`).join('');
                if (!st.abierto || st.modo === 'reabierto') {
                    acciones += `<select class="asis-horas" title="Duración">${horas}</select>
                                 <button type="button" data-accion="reabrir">${st.modo === 'reabierto' ? 'Ampliar' : 'Reabrir'}</button>`;
                }
                if (st.abierto) acciones += `<button type="button" data-accion="cerrar">Cerrar ahora</button>`;
                if (st.modo !== 'automatico') acciones += `<button type="button" data-accion="automatico" title="Quitar la excepción y seguir el calendario 26–25">Automático</button>`;
            }
            return `<div class="asis-periodo-card ${claseEstado(st)}" data-periodo="${st.periodo}">
                        <div class="asis-periodo-info">
                            <strong>Periodo ${nombrePeriodo(st.periodo)}${st.en_curso ? ' · en curso' : ''}</strong>
                            <span>${textoEstado(st)}</span>
                        </div>
                        ${acciones ? `<div class="asis-periodo-acciones">${acciones}</div>` : ''}
                    </div>`;
        }).join('');
 
        panel.querySelectorAll('button[data-accion]').forEach((btn) => {
            btn.addEventListener('click', () => {
                const card = btn.closest('.asis-periodo-card');
                const horasSel = card.querySelector('.asis-horas');
                cambiarPeriodo(card.dataset.periodo, btn.dataset.accion, horasSel ? Number(horasSel.value) : null, btn);
            });
        });
 
        marcarDiasCalendario();
    }
 
    async function cambiarPeriodo(periodo, accion, horas, btn) {
        const textos = {
            reabrir: `¿Reabrir el periodo ${nombrePeriodo(periodo)} por ${horas} horas?`,
            cerrar: `¿Cerrar ahora el periodo ${nombrePeriodo(periodo)}? Los supervisores ya no podrán registrar ni eliminar.`,
            automatico: `¿Volver el periodo ${nombrePeriodo(periodo)} a modo automático (26 al 25)?`,
        };
        if (!confirm(textos[accion])) return;
        let motivo = '';
        if (accion !== 'automatico') {
            motivo = prompt('Motivo (opcional, queda en la auditoría):', '');
            if (motivo === null) return;
        }
 
        btn.disabled = true;
        try {
            const resp = await postJSON('/asistencia/periodo', { periodo, accion, horas, motivo });
            const data = await resp.json().catch(() => ({}));
            if (!resp.ok) { alert(data.message || 'No se pudo cambiar el periodo.'); return; }
            Object.keys(cachePeriodo).forEach((k) => delete cachePeriodo[k]);
            await refrescarPanelPeriodos();
            Object.keys(AREAS).forEach((a) => { const sec = $(a); if (sec && sec.querySelector('.asis-periodo-banner')) actualizarBloqueoSeccion(a, true); });
        } catch (err) {
            console.error('Error al cambiar periodo:', err);
            alert('Fallo de conexión con el servidor.');
        } finally {
            btn.disabled = false;
        }
    }
 
    function marcarDiasCalendario() {
        const grid = $('smart-attn-grid');
        const mesInput = $('smart-attn-mes');
        if (!grid || !datosPanel || !mesInput || datosPanel.mes !== mesInput.value) return;
        const [p1, p2] = datosPanel.periodos;          // días 1–25 | días 26–fin
        grid.querySelectorAll('.smart-attn-day').forEach((cell) => {
            const numero = cell.querySelector('span:last-child');
            const dia = numero ? parseInt(numero.textContent, 10) : NaN;
            if (!dia) return;
            const st = dia >= 26 ? p2 : p1;
            cell.classList.toggle('asis-dia-bloqueado', !st.abierto);
            cell.classList.toggle('asis-dia-reabierto', st.modo === 'reabierto');
            cell.title = st.abierto ? (st.modo === 'reabierto' ? 'Periodo reabierto' : 'Periodo abierto') : 'Periodo cerrado (solo lectura)';
        });
    }
 
    function observarCalendario() {
        const grid = $('smart-attn-grid');
        if (!grid) return;
        let t;
        new MutationObserver(() => {
            clearTimeout(t);
            t = setTimeout(() => {
                const mes = $('smart-attn-mes') ? $('smart-attn-mes').value : '';
                if (datosPanel && datosPanel.mes === mes && Date.now() - panelTs < 30000) marcarDiasCalendario();
                else refrescarPanelPeriodos();
            }, 60);
        }).observe(grid, { childList: true });
        if (grid.querySelector('.smart-attn-day')) refrescarPanelPeriodos();   // calendario ya pintado
    }
 
    function inyectarEstilosPeriodo() {
        if ($('asis-periodo-css')) return;
        const css = document.createElement('style');
        css.id = 'asis-periodo-css';
        css.textContent = `
            #asis-periodos-panel { display:flex; flex-wrap:wrap; gap:10px; margin:10px 0 14px; }
            .asis-periodo-card { flex:1 1 300px; display:flex; flex-wrap:wrap; justify-content:space-between; align-items:center;
                gap:8px; padding:10px 14px; border-radius:10px; border:1px solid #e2e8f0; background:#fff; font-size:13px; color:#1e293b; }
            .asis-periodo-card.abierto   { border-color:#86efac; background:#f0fdf4; }
            .asis-periodo-card.reabierto { border-color:#93c5fd; background:#eff6ff; }
            .asis-periodo-card.cerrado   { border-color:#fca5a5; background:#fef2f2; }
            .asis-periodo-info { display:flex; flex-direction:column; gap:3px; min-width:0; }
            .asis-periodo-info span { color:#475569; font-size:12px; }
            .asis-periodo-acciones { display:flex; gap:6px; align-items:center; flex-wrap:wrap; }
            .asis-periodo-acciones select, .asis-periodo-acciones button { font-size:12px; padding:5px 10px; border-radius:6px;
                border:1px solid #cbd5e1; background:#fff; color:#1e293b; cursor:pointer; width:auto; }
            .asis-periodo-acciones button[data-accion="reabrir"] { background:#2563eb; border-color:#2563eb; color:#fff; }
            .asis-periodo-acciones button[data-accion="cerrar"]  { background:#dc2626; border-color:#dc2626; color:#fff; }
            .asis-periodo-acciones button:disabled { opacity:.6; cursor:wait; }
            .smart-attn-day.asis-dia-bloqueado, .smart-attn-day.asis-dia-reabierto { position:relative; }
            .smart-attn-day.asis-dia-bloqueado { opacity:.6; }
            .smart-attn-day.asis-dia-bloqueado::after { content:'🔒'; position:absolute; top:2px; right:4px; font-size:10px; }
            .smart-attn-day.asis-dia-reabierto::after { content:'🔓'; position:absolute; top:2px; right:4px; font-size:10px; }
            .asis-periodo-banner { margin:0 0 12px; padding:10px 14px; border-radius:8px; font-size:13px; border:1px solid; }
            .asis-periodo-banner.abierto   { background:#f0fdf4; border-color:#86efac; color:#166534; }
            .asis-periodo-banner.reabierto { background:#eff6ff; border-color:#93c5fd; color:#1e40af; }
            .asis-periodo-banner.cerrado   { background:#fef2f2; border-color:#fca5a5; color:#991b1b; }
            .asis-solo-lectura .smart-btn-guardar-principal:disabled,
            .asis-solo-lectura .smart-btn-icon-add:disabled { opacity:.5; cursor:not-allowed; }
        `;
        document.head.appendChild(css);
    }

    const FERIADOS_PERU = {
    1: [1], 5: [1], 6: [29], 7: [23, 28, 29], 8: [6, 30],
    10: [8], 11: [1], 12: [8, 9, 25],
};
 
function esFeriado(fechaStr) {
    const [, m, d] = fechaStr.split('-').map(Number);
    return (FERIADOS_PERU[m] || []).includes(d);
}
 
function fechaLarga(fechaStr) {
    const f = new Date(fechaStr + 'T00:00:00');
    return f.toLocaleDateString('es-PE', {
        weekday: 'long', day: 'numeric', month: 'long', year: 'numeric',
    });
}
 
function moneda(n) {
    return 'S/ ' + (Number(n) || 0).toFixed(2);
}
 
/** Crea (una sola vez) el contenedor de la barra, arriba de la tabla. */
function contenedorContexto(area) {
    const r = refs(area);
    if (!r.sec) return null;
 
    let barra = r.sec.querySelector('.asis-contexto');
    if (!barra) {
        barra = document.createElement('div');
        barra.className = 'asis-contexto';
        const tabla = r.sec.querySelector('.smart-table-scroll-container');
        const banner = r.sec.querySelector('.asis-periodo-banner');
        // Va debajo del banner de periodo y encima de la tabla
        if (banner) banner.insertAdjacentElement('afterend', barra);
        else if (tabla) tabla.parentNode.insertBefore(barra, tabla);
        else r.sec.prepend(barra);
    }
    return barra;
}
 
/** Repinta la barra con la fecha y los contadores actuales. */
function actualizarContexto(area) {
    const r = refs(area);
    const barra = contenedorContexto(area);
    if (!barra || !r.tbody) return;
 
    const fechaStr = r.fecha ? r.fecha.value : '';
 
    // ---------- Sin fecha seleccionada ----------
    if (!fechaStr) {
        barra.innerHTML = `
            <div class="asis-contexto-fecha">
                <i class="far fa-calendar acf-icono"></i>
                <span class="acf-sin-fecha">Seleccione un día en el calendario</span>
            </div>`;
        return;
    }
 
    // ---------- Etiquetas del día ----------
    const hoyStr = fechaISO(new Date());
    const dia = diaSemana(fechaStr);
    const etiquetas = [];
    if (fechaStr === hoyStr) etiquetas.push('<span class="asis-chip chip-hoy"><i class="fas fa-star"></i> Hoy</span>');
    if (dia === 0) etiquetas.push('<span class="asis-chip chip-domingo"><i class="fas fa-bed"></i> Domingo</span>');
    if (esFeriado(fechaStr)) etiquetas.push('<span class="asis-chip chip-feriado"><i class="fas fa-flag"></i> Feriado</span>');
 
    // ---------- Contadores en vivo ----------
    const filas = Array.from(r.tbody.querySelectorAll('tr[data-id-empleado]'));
    let conEstado = 0, pasajes = 0, viaticos = 0, conPR = 0;
 
    filas.forEach((f) => {
        const estado = (f.querySelector('select[name="estado"]')?.value || '').trim();
        if (estado) conEstado++;
 
        const sel = f.querySelector('.pasajes-select');
        const inp = f.querySelector('.pasajes-input');
        if (sel && sel.value === 'PR') conPR++;
        else if (inp && inp.value.trim() !== '') pasajes += parseFloat(inp.value) || 0;
 
        viaticos += parseFloat(f.querySelector('input[name="viaticos"]')?.value) || 0;
    });
 
    const pendientes = filas.length - conEstado;
 
    // ---------- Estado de la hoja (lo informa el backend) ----------
    const tipoHoja = (UI[area] && UI[area].tipoHoja) || null;
    let chipHoja = '';
    if (tipoHoja === 'modificacion') {
        chipHoja = `<span class="asis-chip chip-guardada" title="Este día ya tiene asistencia guardada: al guardar se actualizarán los registros existentes">
                        <i class="fas fa-circle-check"></i> Ya registrada
                    </span>`;
    } else if (tipoHoja === 'nueva_asistencia') {
        chipHoja = `<span class="asis-chip chip-nueva" title="Aún no hay asistencia guardada para este día">
                        <i class="far fa-file"></i> Sin registrar
                    </span>`;
    }
 
    const chipPendientes = pendientes > 0
        ? `<span class="asis-chip chip-pendiente" title="Empleados sin estado asignado">
               <i class="fas fa-circle-exclamation"></i> <b>${pendientes}</b> sin marcar
           </span>`
        : (filas.length
            ? `<span class="asis-chip chip-guardada"><i class="fas fa-check"></i> Todos marcados</span>`
            : '');
 
    barra.innerHTML = `
        <div class="asis-contexto-fecha">
            <i class="far fa-calendar-check acf-icono"></i>
            <span class="acf-texto">${fechaLarga(fechaStr)}</span>
            ${etiquetas.join('')}
        </div>
        <div class="asis-contexto-datos">
            ${chipHoja}
            <span class="asis-chip"><i class="fas fa-users"></i> <b>${filas.length}</b> empleados</span>
            ${chipPendientes}
            <span class="asis-chip chip-dinero" title="${conPR} con pase de ruta (PR)">
                <i class="fas fa-bus"></i> ${moneda(pasajes)}${conPR ? ` · ${conPR} PR` : ''}
            </span>
            <span class="asis-chip chip-dinero"><i class="fas fa-utensils"></i> ${moneda(viaticos)}</span>
        </div>`;
}
 
    // ------------------------------------------------------------------------
    // INICIALIZACIÓN
    // ------------------------------------------------------------------------
    function initArea(area) {
        const r = refs(area);
        if (!r.sec || !r.fecha || !r.tbody) return;        // esta página no tiene esa sección
 
        UI[area] = { choices: null };
        if (r.selector && typeof window.Choices === 'function') {
            UI[area].choices = new window.Choices(r.selector, {
                searchEnabled: true, removeItemButton: true, placeholder: true,
                noResultsText: 'No se encontraron empleados',
            });
        }
 
        r.fecha.addEventListener('change', () => {
            actualizarContexto(area);                              // 👈 pinta la fecha de inmediato
            cargarEmpleados(area).then(() => {
                actualizarBloqueoSeccion(area);
                actualizarContexto(area);                          // 👈 ya con los datos cargados
            });
            if (r.fecha.value) {
                enSegundoPlano(postJSON('/registrar-modulo', {
                    modulo: r.cfg.modulo, detalle: `Fecha seleccionada: ${r.fecha.value}`,
                }));
            }
        });
 
        if (r.btnAgregar) r.btnAgregar.addEventListener('click', (e) => { e.preventDefault(); agregarExtra(area); });
        if (r.btnGuardar) r.btnGuardar.addEventListener('click', (e) => { e.preventDefault(); guardarAsistencia(area); });
    
        if (r.tbody) {
            let t;
            const refrescar = () => { clearTimeout(t); t = setTimeout(() => actualizarContexto(area), 120); };
            r.tbody.addEventListener('change', refrescar);
            r.tbody.addEventListener('input', refrescar);
            r.tbody.addEventListener('click', refrescar);   // eliminar fila
        }
 
        actualizarContexto(area);
    }
 
    async function llenarSelectores() {
        const conChoices = Object.values(UI).filter((ui) => ui.choices);
        if (!conChoices.length) return;
        try {
            const catalogo = await obtenerCatalogo();
            const opciones = catalogo
                .map((e) => ({ value: e.id_empleado, label: nombreVisual(e.nombres), customProperties: { dni: e.dni, cargo: e.cargo } }))
                .sort((a, b) => a.label.localeCompare(b.label));
            conChoices.forEach((ui) => {
                ui.choices.clearChoices();
                ui.choices.setChoices(opciones.map((o) => ({ ...o })), 'value', 'label', false);
            });
        } catch (err) {
            console.error('Error al cargar el selector de empleados:', err);
            alert('No se pudieron cargar los empleados en el selector.');
        }
    }
 
    function iniciar() {
        inyectarEstilosPeriodo();
        Object.keys(AREAS).forEach(initArea);
        llenarSelectores();
        observarCalendario();
    }
 
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', iniciar);
    else iniciar();
 
    // ------------------------------------------------------------------------
    // COMPATIBILIDAD con código existente que llame a las funciones antiguas
    // ------------------------------------------------------------------------
    window.Asistencias = { AREAS, cargarEmpleados, guardarAsistencia, agregarExtra };
    const nombresAntiguos = {
        recaudacion: 'Recaudacion', lecturas: 'Lecturas', distribucion: 'Distribucion',
        catastro: 'Catastro', inspecciones: 'Inspecciones', medidores: 'Medidores',
        persuasivas: 'Persuasivas', norte: 'Norte', administrativo_1: 'administrativo_1',
    };
    Object.entries(nombresAntiguos).forEach(([area, n]) => {
        window['cargarEmpleados' + n] = () => cargarEmpleados(area);
    });
    if (typeof window.actualizarNumeracion !== 'function') window.actualizarNumeracion = renumerar;
    if (typeof window.esDomingo !== 'function') window.esDomingo = (f) => new Date(f).getDay() === 0;
})();


// ==========================================================================
// ADMINISTRATIVO — Consulta de asistencias, pasajes, viáticos y consolidados
// ==========================================================================
let empleadosData = [];        // datos actualmente cargados
let origenDatos = null;        // 'area' | 'consolidado' | 'consolidado_pasajes'
let modoActual = null;         // vista que se está mostrando
let rangoActual = null;        // { inicio: Date, fin: Date, fechas: [...] }

const LIMITE_DIAS_AVISO = 62;

const coloresAreas = {
    "TOMA DE ESTADO": "#DFFFD6",
    "CATASTRO": "#FFF4C2",
    "PERSUASIVAS": "#d6e1ffff",
    "INSPECCIONES": "#D6F0FF",
    "DISTRIBUCION": "#F0D6FF",
    "MEDICION": "#d3d2cfff",
    "NORTE": "#D6FFF6"
};

// --------------------------------------------------------------------------
// UTILIDADES DE FECHA (siempre en hora local, nunca UTC)
// --------------------------------------------------------------------------
function aISO(d) {
    return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
}

function esDomingoISO(fechaStr) {
    return new Date(fechaStr + "T00:00:00").getDay() === 0;
}

/**
 * Lee los inputs, ordena las fechas si vienen invertidas y arma la lista de
 * días. Devuelve null (y avisa) si falta algo.
 */
function obtenerRango({ avisar = true } = {}) {
    const vIni = document.getElementById('fechainicio').value;
    const vFin = document.getElementById('fechafin').value;

    if (!vIni || !vFin) {
        if (avisar) alert("Por favor, selecciona un intervalo de fechas.");
        return null;
    }

    let inicio = new Date(vIni + "T00:00:00");
    let fin = new Date(vFin + "T00:00:00");
    if (inicio > fin) [inicio, fin] = [fin, inicio];   // 🔧 intercambio único

    const fechas = [];
    for (let d = new Date(inicio); d <= fin; d.setDate(d.getDate() + 1)) {
        fechas.push(aISO(d));
    }

    return { inicio, fin, fechas };
}

// --------------------------------------------------------------------------
// PETICIONES
// --------------------------------------------------------------------------
function auditar(accion) {
    const cuerpo = {
        fecha_inicio: document.getElementById('fechainicio').value,
        fecha_fin: document.getElementById('fechafin').value,
        area: document.getElementById('areas-administrativo').value,
    };
    if (accion) cuerpo.accion = accion;

    fetch('/auditar-busqueda-fecha', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(cuerpo)
    }).catch((err) => console.warn('No se pudo registrar la auditoría:', err));
}

/** fetch + JSON con mensajes claros (sesión expirada, HTML inesperado...). */
async function pedirJSON(url, cuerpo) {
    const resp = await fetch(url, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(cuerpo),
    });

    if (resp.status === 401 || resp.status === 403) {
        throw new Error('Su sesión expiró o no tiene permisos. Vuelva a iniciar sesión.');
    }

    const texto = await resp.text();
    if (!resp.ok) {
        throw new Error(`Error del servidor (${resp.status}). ${texto.slice(0, 120)}`);
    }

    try {
        return JSON.parse(texto);
    } catch {
        throw new Error('El servidor no devolvió datos válidos. Es posible que la sesión haya expirado.');
    }
}

function formatearYOrdenar(lista) {
    lista.forEach((emp) => {
        emp.nombre_visual = (typeof formatearNombreVisual === 'function')
            ? formatearNombreVisual(emp.nombres)
            : (emp.nombres || '');
    });
    lista.sort((a, b) => a.nombre_visual.localeCompare(b.nombre_visual));
    return lista;
}

// --------------------------------------------------------------------------
// BÚSQUEDA POR ÁREA
// --------------------------------------------------------------------------
document.querySelector('.btn-buscar').addEventListener('click', async () => {
    const areaSeleccionada = document.getElementById('areas-administrativo').value;

    const rango = obtenerRango({ avisar: false });
    if (!areaSeleccionada || !rango) {
        alert("Por favor, selecciona un área y un intervalo de fechas.");
        return;
    }

    if (rango.fechas.length > LIMITE_DIAS_AVISO) {
        const seguir = confirm(`El rango tiene ${rango.fechas.length} días y la tabla será muy ancha.\n¿Desea continuar?`);
        if (!seguir) return;
    }

    auditar();   // 🔧 después de validar

    const btn = document.querySelector('.btn-buscar');
    btn.disabled = true;

    try {
        const datos = await pedirJSON('/api/getAsistencia', {
            area: areaSeleccionada,
            fechaInicio: aISO(rango.inicio),
            fechaFin: aISO(rango.fin),
        });

        if (!Array.isArray(datos) || datos.length === 0) {
            alert("No se encontraron registros para el intervalo de fechas seleccionado.");
            return;
        }

        empleadosData = formatearYOrdenar(datos);
        origenDatos = 'area';
        rangoActual = rango;

        actualizarTabla('asistencias');

    } catch (error) {
        console.error('Error obteniendo datos:', error);
        alert(error.message || "Hubo un error obteniendo los datos.");
    } finally {
        btn.disabled = false;
    }
});

// --------------------------------------------------------------------------
// CONSOLIDADOS
// --------------------------------------------------------------------------
async function cargarConsolidado(tipo) {
    const rango = obtenerRango();
    if (!rango) return;

    try {
        const datos = await pedirJSON('/api/getConsolidado', {
            fechaInicio: aISO(rango.inicio),
            fechaFin: aISO(rango.fin),
            tipo,                       // "asistencias" o "pasajes"
        });

        if (!Array.isArray(datos) || datos.length === 0) {
            alert("No se encontraron registros para el intervalo seleccionado.");
            return;
        }

        empleadosData = formatearYOrdenar(datos);
        rangoActual = rango;
        origenDatos = tipo === 'asistencias' ? 'consolidado' : 'consolidado_pasajes';

        actualizarTabla(origenDatos);

    } catch (error) {
        console.error('Error obteniendo consolidado:', error);
        alert(error.message || "Hubo un error obteniendo el consolidado.");
    }
}

// --------------------------------------------------------------------------
// TABLA
// --------------------------------------------------------------------------
function actualizarTabla(modo) {
    const tabla = document.getElementById('tabla-asistencia-administrativo');
    const thead = tabla.querySelector('thead');
    const tbody = tabla.querySelector('tbody');

    const rango = rangoActual || obtenerRango();
    if (!rango) return;

    modoActual = modo;
    marcarBotonActivo(modo);

    thead.innerHTML = '';
    tbody.innerHTML = '';

    const esConsolidado = (modo === 'consolidado' || modo === 'consolidado_pasajes');

    // ---------- Cabecera ----------
    const trHead = document.createElement('tr');
    const cabecerasFijas = ['#', 'DNI', 'Nombres', 'Cargo'];
    if (esConsolidado) cabecerasFijas.push('Área Global', 'Área');

    cabecerasFijas.forEach((texto) => {
        const th = document.createElement('th');
        th.textContent = texto;
        trHead.appendChild(th);
    });

    rango.fechas.forEach((fecha) => {
        const fechaObj = new Date(fecha + "T00:00:00");
        const mes = fechaObj.toLocaleString('es-ES', { month: 'short' }).toUpperCase();
        const th = document.createElement('th');
        th.innerHTML = `${fechaObj.getDate()}<br>${mes}`;
        if (fechaObj.getDay() === 0) th.classList.add('sunday-column');   // 🔧 getDay
        trHead.appendChild(th);
    });

    if (modo === 'pasajes' || modo === 'viaticos' || modo === 'consolidado_pasajes') {
        const thTotal = document.createElement('th');
        thTotal.textContent = 'TOTAL';
        trHead.appendChild(thTotal);
    }

    thead.appendChild(trHead);

    // ---------- Filas ----------
    empleadosData.forEach((empleado, index) => {
        const tr = document.createElement('tr');
        tr.dataset.indice = index;

        const celdaTexto = (valor) => {
            const td = document.createElement('td');
            td.textContent = valor ?? '';        // 🔧 sin innerHTML
            return td;
        };

        tr.appendChild(celdaTexto(index + 1));
        tr.appendChild(celdaTexto(empleado.dni));
        tr.appendChild(celdaTexto(empleado.nombre_visual));
        tr.appendChild(celdaTexto(empleado.cargo));
        if (esConsolidado) {
            tr.appendChild(celdaTexto(empleado.area_global || ''));
            tr.appendChild(celdaTexto(empleado.area || ''));
        }

        let totalPasajes = 0;
        let totalViaticos = 0;

        rango.fechas.forEach((fecha) => {
            const td = document.createElement('td');
            td.classList.add('celda-dia');       // 👈 marca las celdas de día

            if (modo === 'asistencias') {
                td.textContent = empleado.asistencia?.[fecha] || '';

            } else if (modo === 'viaticos') {
                const viatico = empleado.viaticos?.[fecha] || 0;
                const ruta = empleado.rutas?.[fecha] || '';
                td.innerHTML = `<b>V:</b> s/${Number(viatico) || 0}<br><b>R:</b> `;
                td.appendChild(document.createTextNode(ruta));
                totalViaticos += parseFloat(viatico) || 0;

            } else if (modo === 'pasajes') {
                const pasaje = empleado.pasajes?.[fecha] || 0;
                td.textContent = pasaje;
                totalPasajes += parseFloat(pasaje) || 0;

            } else if (modo === 'consolidado') {
                const datoDia = empleado[fecha];
                if (datoDia && datoDia.estado) {
                    td.textContent = datoDia.estado;
                    td.style.backgroundColor = coloresAreas[datoDia.area_dia?.toUpperCase()] || "#FFFFFF";
                } else {
                    td.style.backgroundColor = "#FFFFFF";
                }

            } else if (modo === 'consolidado_pasajes') {
                const datoDia = empleado[fecha];
                if (datoDia && datoDia.pasajes) {
                    td.textContent = datoDia.pasajes;
                    totalPasajes += parseFloat(datoDia.pasajes) || 0;
                    td.style.backgroundColor = coloresAreas[datoDia.area_dia?.toUpperCase()] || "#FFFFFF";
                } else {
                    td.style.backgroundColor = "#FFFFFF";
                }
            }

            if (esDomingoISO(fecha)) {            // 🔧 getDay, no getUTCDay
                td.style.backgroundColor = "#FFD6D6";
                td.classList.add('sunday-column');
            }

            tr.appendChild(td);
        });

        if (modo === 'pasajes' || modo === 'consolidado_pasajes') {
            tr.appendChild(celdaTexto(totalPasajes.toFixed(2)));
        }
        if (modo === 'viaticos') {
            tr.appendChild(celdaTexto(totalViaticos.toFixed(2)));
        }

        tbody.appendChild(tr);
    });
}

// --------------------------------------------------------------------------
// SELECCIÓN DE FILA
//   Resalta la fila sin tocar el fondo de las celdas de día, para que los
//   colores de área del consolidado sigan viéndose.
// --------------------------------------------------------------------------
function inyectarEstilosTabla() {
    if (document.getElementById('admin-tabla-css')) return;
    const css = document.createElement('style');
    css.id = 'admin-tabla-css';
    css.textContent = `
        /* ---------- FILA SELECCIONADA ----------
           Líneas finas en gris pizarra (el azul marino del sistema), nunca
           un color de fondo sobre .celda-dia, para no tapar el color del área. */
        #tabla-asistencia-administrativo tbody tr.fila-activa > td {
            box-shadow: inset 0 1px 0 0 rgba(30, 41, 59, .32),
                        inset 0 -1px 0 0 rgba(30, 41, 59, .32);
        }
        /* Barra indicadora al inicio de la fila */
        #tabla-asistencia-administrativo tbody tr.fila-activa > td:first-child {
            box-shadow: inset 4px 0 0 0 #1e293b,
                        inset 0 1px 0 0 rgba(30, 41, 59, .32),
                        inset 0 -1px 0 0 rgba(30, 41, 59, .32);
        }
        /* Las celdas fijas (N°, DNI, nombre, cargo, área) sí se tintan */
        #tabla-asistencia-administrativo tbody tr.fila-activa > td:not(.celda-dia) {
            background-color: #eef2f7 !important;
            color: #0f172a;
            font-weight: 600;
        }

        #tabla-asistencia-administrativo tbody tr { cursor: pointer; }
        #tabla-asistencia-administrativo tbody tr:hover > td:not(.celda-dia) {
            background-color: #f8fafc;
        }

        /* ---------- BOTÓN DE LA VISTA ACTIVA ----------
           Mismo lenguaje que el botón principal: relleno sólido, texto blanco. */
        .btn-vista-activa {
            background-color: #1e293b !important;
            border-color: #1e293b !important;
            color: #ffffff !important;
            font-weight: 600 !important;
        }
        /* Los consolidados conservan su familia ámbar */
        .btn-vista-activa.btn-vista-activa--ambar {
            background-color: #b45309 !important;
            border-color: #b45309 !important;
            color: #ffffff !important;
        }
    `;
    document.head.appendChild(css);
}

function marcarBotonActivo(modo) {
    const mapa = {
        asistencias: 'btn-asistencias',
        pasajes: 'btn-pasajes',
        viaticos: 'btn-viaticos',
        consolidado: 'btn-consolidado',
        consolidado_pasajes: 'btn-consolidado-pasajes',
    };
    Object.values(mapa).forEach((id) => {
        const b = document.getElementById(id);
        if (b) b.classList.remove('btn-vista-activa', 'btn-vista-activa--ambar');
    });

    const activo = document.getElementById(mapa[modo]);
    if (activo) {
        activo.classList.add('btn-vista-activa');
        // Los consolidados ya usan ámbar en tu diseño: se mantiene esa familia
        if (modo === 'consolidado' || modo === 'consolidado_pasajes') {
            activo.classList.add('btn-vista-activa--ambar');
        }
    }
}

function renumerarFilas(tbody) {
    Array.from(tbody.querySelectorAll('tr')).forEach((tr, i) => {
        if (tr.children[0]) tr.children[0].textContent = i + 1;
    });
}

// --------------------------------------------------------------------------
// ORDENAMIENTO + SELECCIÓN
// --------------------------------------------------------------------------
document.addEventListener('DOMContentLoaded', () => {
    inyectarEstilosTabla();

    const tabla = document.getElementById('tabla-asistencia-administrativo');
    if (!tabla) return;

    const thead = tabla.querySelector('thead');
    const tbody = tabla.querySelector('tbody');
    let columnaActual = -1;
    let ordenAscendente = true;

    // Marca las cabeceras como ordenables (el thead se reescribe dinámicamente)
    new MutationObserver(() => {
        thead.querySelectorAll('th').forEach((th) => th.classList.add('th-sortable'));
    }).observe(thead, { childList: true, subtree: true });

    // ----- Clic en una fila: seleccionarla -----
    tbody.addEventListener('click', (e) => {
        const fila = e.target.closest('tr');
        if (!fila || !tbody.contains(fila)) return;

        const yaEstaba = fila.classList.contains('fila-activa');
        tbody.querySelectorAll('tr.fila-activa').forEach((tr) => tr.classList.remove('fila-activa'));
        if (!yaEstaba) fila.classList.add('fila-activa');   // segundo clic = deseleccionar
    });

    // ----- Clic en una cabecera: ordenar -----
    thead.addEventListener('click', (e) => {
        const th = e.target.closest('th');
        if (!th) return;
        if (!tbody.querySelectorAll('tr').length) return;

        const indexColumna = Array.from(th.parentElement.children).indexOf(th);

        if (columnaActual === indexColumna) {
            ordenAscendente = !ordenAscendente;
        } else {
            ordenAscendente = true;
            columnaActual = indexColumna;
        }

        thead.querySelectorAll('th').forEach((c) => c.classList.remove('asc', 'desc'));
        th.classList.add(ordenAscendente ? 'asc' : 'desc');

        const valorDe = (tr) => (tr.children[indexColumna]?.innerText || '').trim();

        const filasOrdenadas = Array.from(tbody.querySelectorAll('tr')).sort((a, b) => {
            const valA = valorDe(ordenAscendente ? a : b);
            const valB = valorDe(ordenAscendente ? b : a);
            if (valA !== '' && valB !== '' && !isNaN(valA) && !isNaN(valB)) {
                return parseFloat(valA) - parseFloat(valB);
            }
            return valA.localeCompare(valB);
        });

        filasOrdenadas.forEach((tr) => tbody.appendChild(tr));
        renumerarFilas(tbody);        // 🔧 la columna "#" vuelve a ser 1,2,3...
    });
});

// --------------------------------------------------------------------------
// BOTONES DE VISTA
//   Si los datos cargados no sirven para el modo pedido, se recargan.
// --------------------------------------------------------------------------
function cambiarVistaArea(modo) {
    if (origenDatos !== 'area' || !empleadosData.length) {
        alert('Primero pulse "Buscar" para cargar los datos del área y el rango de fechas.');
        return;
    }
    actualizarTabla(modo);
}

document.getElementById('btn-asistencias').addEventListener('click', () => cambiarVistaArea('asistencias'));
document.getElementById('btn-pasajes').addEventListener('click', () => cambiarVistaArea('pasajes'));
document.getElementById('btn-viaticos').addEventListener('click', () => cambiarVistaArea('viaticos'));

document.getElementById('btn-consolidado').addEventListener('click', () => {
    cargarConsolidado('asistencias');
    mostrarLeyenda();
});

document.getElementById('btn-consolidado-pasajes').addEventListener('click', () => {
    cargarConsolidado('pasajes');
    mostrarLeyenda();
});

// --------------------------------------------------------------------------
// LEYENDA DE COLORES (ventana arrastrable)
// --------------------------------------------------------------------------
function mostrarLeyenda() {
    const ventana = document.getElementById("ventanaConsolidado");
    const contenido = document.getElementById("contenidoLeyenda");
    if (!ventana || !contenido) return;

    contenido.innerHTML = "";

    Object.entries(coloresAreas).forEach(([nombre, color]) => {
        const divItem = document.createElement("div");
        divItem.className = "leyenda-item";

        const colorBox = document.createElement("div");
        colorBox.className = "color-cuadro";
        colorBox.style.background = color;

        const texto = document.createElement("span");
        texto.textContent = nombre;

        divItem.appendChild(colorBox);
        divItem.appendChild(texto);
        contenido.appendChild(divItem);
    });

    ventana.style.display = "block";
}

const btnCerrarVentana = document.getElementById("cerrarVentana");
if (btnCerrarVentana) {
    btnCerrarVentana.addEventListener("click", () => {
        document.getElementById("ventanaConsolidado").style.display = "none";
    });
}

function dragElement(elmnt, barra) {
    if (!elmnt || !barra) return;
    let pos1 = 0, pos2 = 0, pos3 = 0, pos4 = 0;

    const elementDrag = (e) => {
        e.preventDefault();
        pos1 = pos3 - e.clientX;
        pos2 = pos4 - e.clientY;
        pos3 = e.clientX;
        pos4 = e.clientY;
        elmnt.style.top = (elmnt.offsetTop - pos2) + "px";
        elmnt.style.left = (elmnt.offsetLeft - pos1) + "px";
    };

    const closeDragElement = () => {          // 🔧 no pisa handlers globales
        document.removeEventListener('mousemove', elementDrag);
        document.removeEventListener('mouseup', closeDragElement);
    };

    barra.addEventListener('mousedown', (e) => {
        e.preventDefault();
        pos3 = e.clientX;
        pos4 = e.clientY;
        document.addEventListener('mousemove', elementDrag);
        document.addEventListener('mouseup', closeDragElement);
    });
}

dragElement(document.getElementById("ventanaConsolidado"), document.getElementById("barraTitulo"));

// --------------------------------------------------------------------------
// DESCARGAR EXCEL (vista actual del área)
// --------------------------------------------------------------------------
document.querySelector('.btn-admin').addEventListener('click', () => {
    const rango = obtenerRango();
    if (!rango) return;

    if (!empleadosData.length) {
        alert("No hay datos para exportar.");
        return;
    }

    if (origenDatos !== 'area') {
        alert('Esta descarga usa los datos del área. Pulse "Buscar" antes de exportar.');
        return;
    }

    auditar('descargar_actual');

    const areaSeleccionada = document.getElementById('areas-administrativo').value || "GENERAL";
    const startDate = aISO(rango.inicio).split("-").reverse().join("-");
    const endDate = aISO(rango.fin).split("-").reverse().join("-");
    const nombreArchivo = `PLANILLA - ${areaSeleccionada.toUpperCase()} _ ${startDate} - ${endDate}.xlsx`;

    const wb = XLSX.utils.book_new();

    function crearHoja(modo) {
        const encabezados = ["#", "DNI", "Nombres", "Cargo"];
        rango.fechas.forEach((f) => {
            encabezados.push(f.split('-')[2]);      // día
        });
        if (modo !== "asistencias") encabezados.push("TOTAL");

        const datos = [encabezados];

        empleadosData.forEach((empleado, index) => {
            const fila = [
                index + 1,
                empleado.dni,
                empleado.nombre_visual,            // 🔧 igual que en pantalla
                empleado.cargo,
            ];

            let total = 0;

            rango.fechas.forEach((fecha) => {
                let valor = "";
                if (modo === "pasajes") {
                    valor = empleado.pasajes?.[fecha] || 0;
                    total += parseFloat(valor) || 0;
                } else if (modo === "viaticos") {
                    const viatico = empleado.viaticos?.[fecha] || 0;
                    const ruta = empleado.rutas?.[fecha] || "";
                    valor = `V: S/${viatico} - R: ${ruta}`;
                    total += parseFloat(viatico) || 0;
                } else if (modo === "asistencias") {
                    valor = empleado.asistencia?.[fecha] || "";
                }
                fila.push(valor);
            });

            if (modo !== "asistencias") fila.push(total.toFixed(2));

            datos.push(fila);
        });

        return XLSX.utils.aoa_to_sheet(datos);
    }

    XLSX.utils.book_append_sheet(wb, crearHoja("asistencias"), "Asistencias");
    XLSX.utils.book_append_sheet(wb, crearHoja("pasajes"), "Pasajes");
    XLSX.utils.book_append_sheet(wb, crearHoja("viaticos"), "Viáticos y Rutas");

    XLSX.writeFile(wb, nombreArchivo);
});

// --------------------------------------------------------------------------
// DESCARGAR EXCEL COMPLETO (lo genera el backend)
// --------------------------------------------------------------------------
document.querySelector('.btn-completo').addEventListener('click', async () => {
    const rango = obtenerRango();
    if (!rango) return;

    auditar('descargar_completo');

    const spinner = document.getElementById('spinner');
    if (spinner) spinner.style.display = "block";

    const fechaInicio = aISO(rango.inicio);
    const fechaFin = aISO(rango.fin);

    try {
        const response = await fetch('/api/getAsistenciaCompleta', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ fechaInicio, fechaFin }),
        });

        if (response.status === 401 || response.status === 403) {
            throw new Error('Su sesión expiró o no tiene permisos. Vuelva a iniciar sesión.');
        }
        if (!response.ok) {
            throw new Error(`Error en la API: ${response.statusText}`);
        }

        const blob = await response.blob();
        const url = window.URL.createObjectURL(blob);

        const a = document.createElement('a');
        a.href = url;
        a.download = `Reporte_Completo_Asistencia_${fechaInicio.replace(/-/g, '')}_${fechaFin.replace(/-/g, '')}.xlsx`;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        window.URL.revokeObjectURL(url);          // libera memoria

    } catch (error) {
        console.error('Error obteniendo el reporte:', error);
        alert(error.message || "Hubo un error generando el reporte.");
    } finally {
        if (spinner) spinner.style.display = "none";
    }
});


//GENERAR BOLETAS
document.getElementById('boleta-btn').addEventListener('click', async (e) => {
    e.preventDefault();

    const mes = document.getElementById('boleta-mes').value;
    const fecha = document.getElementById('boleta-fecha').value;
    const fileInput = document.getElementById('boleta-file');
    const file = fileInput.files[0];
    const spinner = document.getElementById('spinner-boleta');

    if (!mes || !fecha || !file) {
        alert('Por favor, completa todos los campos.');
        return;
    }

    const formData = new FormData();
    formData.append('mes', mes);
    formData.append('fecha', fecha);
    formData.append('file', file);

    console.log("Mostrando spinner...");
    spinner.style.display = "block";

    try {
        const response = await fetch('/generar_boletas', {
            method: 'POST',
            body: formData,
        });

        if (response.ok) {
            const blob = await response.blob();
            const pdfUrl = URL.createObjectURL(blob);

            // Mostrar la previsualización del PDF en el contenedor
            const previewContainer = document.getElementById('boleta-preview');
            previewContainer.innerHTML = `<iframe src="${pdfUrl}" type="application/pdf" style="width: 100%; height: 800px; border: none;"></iframe>`;

            // Mostrar botón de descarga
            const downloadBtn = document.getElementById('download-btn');
            downloadBtn.style.display = 'block';
            downloadBtn.onclick = () => {
                const link = document.createElement('a');
                link.href = pdfUrl;
                link.download = 'boletas_pago.pdf';
                document.body.appendChild(link);
                link.click();
                document.body.removeChild(link);
            };

        } else {
            alert('Error al generar las boletas. Inténtalo de nuevo.');
        }

    } catch (error) {
        console.error('Error:', error);
        alert('Ocurrió un error al procesar las boletas.');
    } finally {
        console.log("Ocultando spinner...");
        spinner.style.display = "none"
    }
});


//REPORTES LECTURAS
document.addEventListener('DOMContentLoaded', () => {
  const generarBtn = document.querySelector('.btn-generar');
  if (!generarBtn) {
    console.error('No se encontró el botón .btn-generar');
    return;
  }

  generarBtn.addEventListener('click', () => {
    const archivoInput = document.getElementById('subir_archivo');
    const areaSelect = document.getElementById('areas-administrativo');
    const spinner = document.getElementById('spinner-boleta');
    const downloadBtn = document.getElementById('download-btn-1');
    const preview = document.getElementById('reporte-preview');

    const area = areaSelect.value;
    const files = archivoInput.files;

    if (!area) {
      alert('Por favor selecciona un área.');
      return;
    }

    if (!files.length) {
      alert('Por favor selecciona al menos un archivo Excel.');
      return;
    }

    const formData = new FormData();
    formData.append('areas', area);

    for (let i = 0; i < files.length; i++) {
      formData.append('file', files[i]);
    }

    spinner.style.display = 'block';
    preview.innerHTML = '';
    downloadBtn.style.display = 'none';

    fetch('/upload', {
  method: 'POST',
  body: formData
})
  .then(response => {
    spinner.style.display = 'none';

    if (!response.ok) {
      return response.text().then(text => { throw new Error(text); });
    }

    return response.json(); // Esperamos una respuesta JSON del backend
  })
  .then(data => {
    if (data.error) {
      alert(`⚠️ ${data.error}`);
      preview.innerHTML = `<p style="color: orange;">⚠️ ${data.error}</p>`;
      return;
    }

    preview.innerHTML = '<p>✅ Análisis generado correctamente.</p>';
    downloadBtn.style.display = 'block';

    downloadBtn.onclick = () => {
      window.location.href = data.download_url;
    };
  })
  .catch(error => {
    spinner.style.display = 'none';
    preview.innerHTML = `<p style="color: red;">❌ Error: ${error.message}</p>`;
  });
  });
});


//FOTOCONSULTA
document.addEventListener("DOMContentLoaded", () => {
  const inputCodigo = document.getElementById("fc-codigo-input");
  const btnBuscar = document.getElementById("fc-buscar-btn");
  const opcionesScroll = document.querySelector(".fc-opciones-scroll");
  const opcionesDiv = document.querySelector(".fc-opciones");
  const seccionDerecha = document.getElementById("fc-seccion-derecha");

  // Variables para control de carrusel de imágenes
  let imagenesActuales = [];
  let indiceImagenActual = 0;
  let rotacionActual = 0;

  btnBuscar.addEventListener("click", async () => {
    const codigo = inputCodigo.value.trim();
    if (!codigo) {
      alert("Por favor ingresa un código");
      return;
    }

    console.log("Buscando imágenes para el código:", codigo);

    // Mostrar "Buscando..."
    opcionesScroll.innerHTML = `<div class="fc-opcion">Buscando...</div>`;
    opcionesDiv.innerHTML = "";
    seccionDerecha.innerHTML = "";

    try {
      const response = await fetch("/buscar", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ codigo }),
      });

      if (!response.ok) {
        throw new Error(`Error en la respuesta: ${response.status}`);
      }

      const data = await response.json();
      console.log("Respuesta recibida:", data);

      if (data.error) {
        opcionesScroll.innerHTML = `<div class="fc-opcion">Error: ${data.error}</div>`;
        return;
      }

      opcionesScroll.innerHTML = "";
      opcionesDiv.innerHTML = "";
      seccionDerecha.innerHTML = "";

      // Para que al hacer click en la cabecera se carguen las imágenes en la derecha
      data.resultados.forEach(carpetaData => {
        const leyenda = carpetaData.leyenda;

        const cabeceraDiv = document.createElement("div");
        cabeceraDiv.className = "fc-opcion";
        cabeceraDiv.textContent = leyenda;
        opcionesScroll.appendChild(cabeceraDiv);

        opcionesDiv.style.maxHeight = "620px";
        opcionesDiv.style.overflowY = "auto";

        cabeceraDiv.addEventListener("click", () => {
            opcionesDiv.innerHTML = "";

            if (leyenda !== "LECTURAS") {
                // Caso normal: muestra imágenes directo
                if (carpetaData.imagenes) {
                if (carpetaData.imagenes.length === 0) {
                    const mensaje = document.createElement("div");
                    mensaje.className = "fc-opcion";
                    mensaje.textContent = "No hay imágenes en esta categoría.";
                    opcionesDiv.appendChild(mensaje);
                    return;
                }

                carpetaData.imagenes.forEach((imgNombre, index) => {
                    crearOpcionImagen(opcionesDiv, imgNombre, index, carpetaData.carpeta, carpetaData);
                });

                imagenesActuales = carpetaData.imagenes.map(nombre => ({ nombre, carpeta: carpetaData.carpeta, categoria: "ordenes" }));
                indiceImagenActual = 0;
                rotacionActual = 0;
                mostrarImagen();
                

                } else {
                // Si no hay imágenes ni subgrupos
                const mensaje = document.createElement("div");
                mensaje.className = "fc-opcion";
                mensaje.textContent = "No hay imágenes en esta categoría.";
                opcionesDiv.appendChild(mensaje);
                }

            } else {
                // Ordenar subgrupos por carpeta AAAAMM ascendente
                const subgruposOrdenados = carpetaData.subgrupos.slice().sort((a, b) => {
                    const extraerAAAAMM = carpeta => carpeta.split('/')[0];
                    return extraerAAAAMM(b.carpeta).localeCompare(extraerAAAAMM(a.carpeta));
                });

                subgruposOrdenados.forEach((subgrupo, index)=> {
                    const fechaDiv = document.createElement("div");
                    fechaDiv.textContent = subgrupo.leyenda;
                    fechaDiv.style.fontWeight = "bold";
                    fechaDiv.style.border = "none";
                    fechaDiv.style.background = "none";
                    fechaDiv.style.borderRadius = "0";
                    fechaDiv.style.marginTop = index === 0 ? "1px" : "15px";
                    fechaDiv.style.marginBottom = "5px";
                    opcionesDiv.appendChild(fechaDiv);
                    

                    if (subgrupo.imagenes && subgrupo.imagenes.length > 0) {
                        subgrupo.imagenes.forEach((imgNombre, index) => {
                            const opcionImg = document.createElement("div");
                            opcionImg.className = "fc-opcion fc-imagen";
                            opcionImg.style.marginLeft = "0";
                            opcionImg.style.cursor = "pointer";
                            opcionImg.textContent = imgNombre;

                            opcionImg.addEventListener("click", () => {
                                imagenesActuales = subgrupo.imagenes.map(nombre => ({ nombre, carpeta: subgrupo.carpeta, categoria: "lecturas" }));
                                indiceImagenActual = index;
                                rotacionActual = 0;
                                mostrarImagen();

                            });

                            opcionesDiv.appendChild(opcionImg);
                        });
                    } else {
                        const mensaje = document.createElement("div");
                        mensaje.className = "fc-opcion";
                        mensaje.style.marginLeft = "0";
                        mensaje.textContent = "No hay imágenes para esta fecha.";
                        opcionesDiv.appendChild(mensaje);
                    }
                });
            }

            
            });

        });

        // Función auxiliar para crear la opción de imagen y manejar evento click
        function crearOpcionImagen(contenedor, imgNombre, index, carpeta, carpetaData) {
        const opcionImg = document.createElement("div");
        const carpetaUrl = carpeta.replace(/\\/g, "/");
        opcionImg.className = "fc-opcion";
        opcionImg.style.display = "flex";
        opcionImg.style.alignItems = "center";
        opcionImg.style.gap = "10px";
        opcionImg.style.padding = "5px 10px";
        opcionImg.style.marginBottom = "8px";

        const miniatura = document.createElement("img");
        miniatura.src = `http://200.233.44.171/app_oraclesedalib/public/storage/images/ordenes/${carpetaUrl}/${imgNombre}`;
        miniatura.style.width = "60px";
        miniatura.style.height = "60px";
        miniatura.style.objectFit = "cover";
        miniatura.style.borderRadius = "5px";
        miniatura.style.border = "1px solid #ccc";

        const nombreArchivo = document.createElement("span");
        nombreArchivo.textContent = imgNombre;
        nombreArchivo.style.whiteSpace = "nowrap";
        nombreArchivo.style.overflow = "hidden";
        nombreArchivo.style.textOverflow = "ellipsis";

        opcionImg.appendChild(miniatura);
        opcionImg.appendChild(nombreArchivo);

        opcionImg.addEventListener("click", () => {
            imagenesActuales = carpetaData.imagenes
            ? carpetaData.imagenes.map(nombre => ({ nombre, carpeta, categoria: carpetaData.categoria }))
            : carpetaData.subgrupos && carpetaData.subgrupos.length > 0
            ? carpetaData.subgrupos.flatMap(sub =>
                sub.imagenes.map(nombre => ({ nombre, carpeta: sub.carpeta, categoria: sub.categoria }))
                )
            : [];

            indiceImagenActual = index;
            rotacionActual = 0;
            mostrarImagen();
        });

        contenedor.appendChild(opcionImg);
        }


      // Si no hay resultados
      if (data.resultados.length === 0) {
        opcionesScroll.innerHTML = `<div class="fc-opcion">No se encontraron imágenes para el código ${codigo}</div>`;
      }
    } catch (error) {
      console.error("Error buscando imágenes:", error);
      opcionesScroll.innerHTML = `<div class="fc-opcion">Error buscando imágenes: ${error.message}</div>`;
      opcionesDiv.innerHTML = "";
      seccionDerecha.innerHTML = "";
    }
  });

let zoomActual = 1;

function mostrarImagen(leyendaAux) {
  if (imagenesActuales.length === 0) {
    seccionDerecha.innerHTML = "<p>No hay imágenes para mostrar.</p>";
    return;
  }

  let { nombre, carpeta, categoria } = imagenesActuales[indiceImagenActual];

  if (categoria == undefined){
    categoria = "ordenes"
  }


  const carpetaUrl = carpeta.replace(/\\/g, "/");

    // Codificar cada segmento para URL segura
  const segmentos = carpetaUrl.split("/").map(encodeURIComponent);
  const nombreUrl = encodeURIComponent(nombre);

  console.log()
  const urlImagen = `http://200.233.44.171/app_oraclesedalib/public/storage/images/${categoria}/${segmentos.join("/")}/${nombreUrl}`;
  
  console.log("URL imagen formada:", urlImagen);

  seccionDerecha.innerHTML = "";

  // Crear contenedor para imagen y controles
  const contenedorImagen = document.createElement("div");
  contenedorImagen.style.display = "flex";
  contenedorImagen.style.flexDirection = "column";
  contenedorImagen.style.alignItems = "center";
  contenedorImagen.style.justifyContent = "center";

  // Crear contenedor fijo para imagen con tamaño definido
  const marcoImagen = document.createElement("div");
  marcoImagen.style.width = "1000px"; // Ajusta a lo que necesites
  marcoImagen.style.height = "780px"; // Ajusta a lo que necesites
  marcoImagen.style.overflow = "hidden";
  marcoImagen.style.display = "flex";
  marcoImagen.style.alignItems = "center";
  marcoImagen.style.justifyContent = "center";
  marcoImagen.style.border = "1px solid #ccc";
  marcoImagen.style.background = "#fff";
  marcoImagen.style.borderRadius = "15px";

  const img = document.createElement("img");
  console.log("Cargando imagen:", `/imagen/${carpeta}/${nombre}`);
  console.log("carpeta original:", carpeta);
  console.log("carpeta URL limpia:", carpetaUrl);
  console.log("Imagen:", nombre);
  console.log("Ruta completa para la imagen:", `/imagen/${carpetaUrl}/${nombre}`);
  img.src = `http://200.233.44.171/app_oraclesedalib/public/storage/images/${categoria}/${carpetaUrl}/${nombre}`; // ✅ Ruta correcta
  img.style.maxWidth = "100%";
  img.style.maxHeight = "100%";
  img.style.transform = `rotate(${rotacionActual}deg) scale(${zoomActual})`;  // agrego zoom aquí
  img.style.transition = "transform 0.3s ease";

  // Agrego el listener para zoom con scroll del mouse
  img.addEventListener("wheel", (e) => {
    e.preventDefault();
    if (e.deltaY < 0) {
      zoomActual = Math.min(zoomActual + 0.1, 3); // máximo 3x
    } else {
      zoomActual = Math.max(zoomActual - 0.1, 0.5); // mínimo 0.5x
    }
    img.style.transform = `rotate(${rotacionActual}deg) scale(${zoomActual})`;
  });

  marcoImagen.appendChild(img);
  contenedorImagen.appendChild(marcoImagen);

  // Crear contenedor de botones
  const controlesDiv = document.createElement("div");
  controlesDiv.style.textAlign = "center";
  controlesDiv.style.marginTop = "10px";

  // Botón Anterior
  const btnAnterior = document.createElement("button");
  btnAnterior.textContent = "Anterior";
  btnAnterior.style.margin = "0 5px";
  btnAnterior.style.backgroundColor = "#184875"; // azul bootstrap
  btnAnterior.style.color = "white";
  btnAnterior.style.border = "none";
  btnAnterior.style.padding = "8px 16px";
  btnAnterior.style.borderRadius = "5px";
  btnAnterior.style.cursor = "pointer";
  btnAnterior.disabled = indiceImagenActual === 0;
  btnAnterior.style.opacity = btnAnterior.disabled ? "0.5" : "1";

  btnAnterior.addEventListener("click", () => {
    if (indiceImagenActual > 0) {
      indiceImagenActual--;
      rotacionActual = 0;
      zoomActual = 1;  // reinicio zoom al cambiar imagen
      mostrarImagen();
    }
  });

  // Botón Siguiente
  const btnSiguiente = document.createElement("button");
  btnSiguiente.textContent = "Siguiente";
  btnSiguiente.style.margin = "0 5px";
  btnSiguiente.style.backgroundColor = "#184875"; // verde bootstrap
  btnSiguiente.style.color = "white";
  btnSiguiente.style.border = "none";
  btnSiguiente.style.padding = "8px 16px";
  btnSiguiente.style.borderRadius = "5px";
  btnSiguiente.style.cursor = "pointer";
  btnSiguiente.disabled = indiceImagenActual === imagenesActuales.length - 1;
  btnSiguiente.style.opacity = btnSiguiente.disabled ? "0.5" : "1";

  btnSiguiente.addEventListener("click", () => {
    if (indiceImagenActual < imagenesActuales.length - 1) {
      indiceImagenActual++;
      rotacionActual = 0;
      zoomActual = 1;  // reinicio zoom al cambiar imagen
      mostrarImagen();
    }
  });

  // Botón Rotar
  const btnRotar = document.createElement("button");
  btnRotar.textContent = "Rotar";
  btnRotar.style.margin = "0 5px";
  btnRotar.style.backgroundColor = "#184875"; // amarillo bootstrap
  btnRotar.style.color = "#ffffff";
  btnRotar.style.border = "none";
  btnRotar.style.padding = "8px 16px";
  btnRotar.style.borderRadius = "5px";
  btnRotar.style.cursor = "pointer";

  btnRotar.addEventListener("click", () => {
    rotacionActual = (rotacionActual + 90) % 360;
    img.style.transform = `rotate(${rotacionActual}deg) scale(${zoomActual})`;
  });

  controlesDiv.appendChild(btnAnterior);
  controlesDiv.appendChild(btnRotar);
  controlesDiv.appendChild(btnSiguiente);

  contenedorImagen.appendChild(controlesDiv);
  seccionDerecha.appendChild(contenedorImagen);
}

document.addEventListener("keydown", (event) => {
  if (imagenesActuales.length === 0) return;

  switch(event.key) {
    case "ArrowRight":
    case "ArrowDown":
      if (indiceImagenActual < imagenesActuales.length - 1) {
        indiceImagenActual++;
        rotacionActual = 0;
        zoomActual = 1;
        mostrarImagen();
      }
      event.preventDefault();
      break;

    case "ArrowLeft":
    case "ArrowUp":
      if (indiceImagenActual > 0) {
        indiceImagenActual--;
        rotacionActual = 0;
        zoomActual = 1;
        mostrarImagen();
      }
      break;
    case "Tab":
      event.preventDefault();  // evita que el navegador cambie el foco
      rotacionActual = (rotacionActual + 90) % 360;
      mostrarImagen();
      break;
  }
});

});


// GENERADOR DE FICHAS
document.addEventListener("DOMContentLoaded", function () {
    const selector = document.getElementById("selector-actividad");
    const contenedor = document.querySelector(".contenedor-opciones-actividad");
    const inputExcel = document.getElementById("cargador-reporte");
    const botonSubir = document.getElementById("boton-subir-reporte");

    selector.addEventListener("change", function () {
        const actividad = selector.value;
        contenedor.innerHTML = "";
        if (!actividad) return;

        const pdfUrl = `/static/plantillas/${actividad}.pdf`;
        const visor = document.createElement("iframe");
        visor.id = "visor-pdf";
        visor.src = pdfUrl;
        visor.width = "100%";
        visor.height = "800";
        visor.style.border = "1px solid #ccc";

        // Mostrar el visor en el nuevo div
        const contenedorDerecha = document.getElementById("modulo-actividad-derecha");
        contenedorDerecha.innerHTML = "";
        contenedorDerecha.appendChild(visor);

        // Solo el formulario en el contenedor original
        contenedor.innerHTML = `<div id="formulario-mapeo"></div>`;

    });

    botonSubir.addEventListener("click", async function (e) {
        e.preventDefault();

        const actividad = selector.value;
        const archivo = inputExcel.files[0];

        if (!archivo) return alert("Primero sube un archivo Excel.");
        if (!actividad) return alert("Selecciona una actividad primero.");

        if (actividad === "COORDENADAS_CATASTRO") {
            const formData = new FormData();
            formData.append("reporte", archivo);

            try {
                const response = await fetch('/procesar-coordenadas', {
                    method: 'POST',
                    body: formData
                });

                if (!response.ok) {
                    const error = await response.text();
                    throw new Error(error);
                }

                const data = await response.json(); // { pdfs: [...] }

                const contenedor = document.getElementById('modulo-actividad-derecha');
                contenedor.innerHTML = `
                    <h3>Vista previa de PDFs generados:</h3>
                    <div id="pdf-visor-container" style="
                        border: 1px solid #ccc;
                        padding: 10px;
                        background: #f9f9f9;
                    ">
                        <iframe id="pdf-visor" src="" width="100%" height="600px" style="border: 1px solid #999;"></iframe>
                    </div>

                    <div style="margin-top: 10px; text-align: center;">
                        <button id="btn-anterior" class="boton-azul">Anterior</button>
                        <span id="contador-pagina" style="margin: 0 10px;"></span>
                        <button id="btn-siguiente" class="boton-azul">Siguiente</button>
                    </div>

                    <div style="text-align: center; margin-top: 20px;">
                        <button id="btn-descargar-zip" class="boton-verde">Descargar ZIP con todos los PDFs</button>
                    </div>
                `;

                let indiceActual = 0;
                const totalPDFs = data.pdfs.length;
                const visor = document.getElementById('pdf-visor');
                const contador = document.getElementById('contador-pagina');

                function mostrarPDF(index) {
                    const nombre = data.pdfs[index];
                    visor.src = `/ver-pdf-generado/${encodeURIComponent(nombre)}`;
                    contador.textContent = `PDF ${index + 1} de ${totalPDFs}`;
                }

                document.getElementById('btn-anterior').addEventListener('click', () => {
                    if (indiceActual > 0) {
                        indiceActual--;
                        mostrarPDF(indiceActual);
                    }
                });

                document.getElementById('btn-siguiente').addEventListener('click', () => {
                    if (indiceActual < totalPDFs - 1) {
                        indiceActual++;
                        mostrarPDF(indiceActual);
                    }
                });

                document.getElementById('btn-descargar-zip').addEventListener('click', () => {
                    window.location.href = '/descargar-coordenadas-zip';
                });

                mostrarPDF(indiceActual); // mostrar el primero

            } catch (err) {
                alert("Error: " + err.message);
            }
        }
        else if (actividad === "RENOMBRARLEVANTAMIENTO") {
            const formData = new FormData();
            formData.append("reporte", archivo);

            try {
                const response = await fetch('/procesar-levantamiento', {
                    method: 'POST',
                    body: formData
                });

                if (!response.ok) throw new Error("Error procesando Excel");

                const registros = await response.json();
                window.datosExcelLevantamiento = registros;

                document.getElementById("modal-renombrar").style.display = "flex";

            } catch (err) {
                alert("Error: " + err.message);
            }
         } 
         else {
            // Flujo para plantillas normales
            const formData = new FormData();
            formData.append("reporte", archivo);
            formData.append("actividad", actividad);

            fetch("/subir-excel", {
                method: "POST",
                body: formData
            })
            .then(response => {
                if (!response.ok) throw new Error("Error al subir el archivo");
                return response.json();
            })
            .then(data => {
                if (data.columnas && Array.isArray(data.columnas)) {
                    esperarElemento("formulario-mapeo", () => {
                        mostrarFormularioMapeo(data.columnas);
                    });
                } else {
                    alert("No se pudieron obtener las columnas del Excel.");
                }
            })
            .catch(error => {
                console.error("Error:", error);
                alert("Hubo un problema al subir el archivo.");
            });
        }
    });

    // Botón cerrar modal
    document.getElementById("btn-cerrar-modal").addEventListener("click", () => {
        document.getElementById("modal-renombrar").style.display = "none";
    });

    // Botón renombrar y descargar
    document.getElementById("btn-renombrar").addEventListener("click", async () => {
        const input = document.getElementById("input-jpgs");
        const archivos = input.files;
        if (!archivos.length) return alert("Primero selecciona imágenes JPG.");

        const registros = window.datosExcelLevantamiento || [];
        if (!registros.length) return alert("No hay datos del Excel cargado.");

        const zip = new JSZip();

        for (let archivo of archivos) {

            let nombreConExtension = archivo.name.replace(/\.[^/.]+$/, "");
            let nombreBase = nombreConExtension.split('_')[0]; 

            let coincidencia = registros.find(r => r.NEX_CLI === nombreBase);

            if (!coincidencia) {
                console.warn(`No se encontró NEX CLI ${nombreBase} en el Excel. Nombre original: ${archivo.name}`);
                continue;
            }

            const nuevoNombre = `${coincidencia.NEX_CLI}_${coincidencia.CODIGO_INSP}.jpg`;
            const contenido = await archivo.arrayBuffer();
            zip.file(nuevoNombre, contenido);
        }

        const contenidoZip = await zip.generateAsync({ type: "blob" });
        const url = URL.createObjectURL(contenidoZip);
        const a = document.createElement("a");
        a.href = url;
        a.download = "imagenes_renombradas.zip";
        document.body.appendChild(a);
        a.click();
        a.remove();
        URL.revokeObjectURL(url);

        document.getElementById("modal-renombrar").style.display = "none";
    });


    function esperarElemento(id, callback, intentos = 10) {
        const intento = () => {
            const el = document.getElementById(id);
            if (el) {
                callback(el);
            } else if (intentos > 0) {
                setTimeout(() => intento(), 100);
                intentos--;
            } else {
                alert("No se pudo cargar el formulario de mapeo. Asegúrate de seleccionar una actividad.");
            }
        };
        intento();
    }

    // Evento para botón Descargar fichas
    document.body.addEventListener("click", function (e) {
        if (e.target && e.target.id === "boton-descargar-fichas") {
            const actividad = selector.value;
            if (!actividad) return alert("Selecciona una actividad.");

            const spinnerDescarga = document.getElementById("spinner-descarga");
            if (spinnerDescarga) spinnerDescarga.style.display = "block";

            fetch('/descargar-zip', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({ actividad })
            })
            .then(response => {
                if (!response.ok) throw new Error("Error al descargar el ZIP.");
                return response.blob();
            })
            .then(blob => {
                const url = window.URL.createObjectURL(blob);
                const a = document.createElement("a");
                a.href = url;
                a.download = "fichas_imagenes.zip";
                document.body.appendChild(a);
                a.click();
                a.remove();
                window.URL.revokeObjectURL(url);
            })
            .catch(error => {
                console.error("Error al descargar ZIP:", error);
                alert("Hubo un problema al descargar el ZIP.");
            })
            .finally(() => {
                if (spinnerDescarga) spinnerDescarga.style.display = "none";
            });
        }
    });

    function mostrarFormularioMapeo(columnas) {

        // REEMPLAZA el objeto original con este:
        const mapeoAutomatico = {
            "SUMINISTRO": ["NEX CLI", "SUMINISTRO"],
            "NRCX_NRO": ["NEX NRO", "NRCX_NRO"],
            "NEX_NRO": ["NEX NRO", "NRCX_NRO"],
            "DIRECCIÓN": ["NEX DIR", "DIRECCIÓN", "DOMICILIO", "DIRECCION"], // Añadido "DIRECCION" sin tilde
            "MEDIDOR": ["NEX MED", "MEDIDOR"], // Añadido "MEDIDOR"
            "CICLO": ["NEX CIC", "CICLO"], // Añadido "CICLO"
            "USUARIO": ["NEX NOM", "USUARIO"], // Añadido "USUARIO"
            "FECHA": ["NEX FEC", "FECHA EJECUCIÓN", "FECHA"], // Añadido "FECHA"
            "HORA": ["NEX HRA", "HORA"], // Añadido "HORA"
            "CODIGO": ["NRCX OPECX", "CODIGO", "CODIGO INSP"], // Añadido "CODIGO INSP"
            "CARGARD": ["CARGA", "CARGARD", "N CARGA"], // Añadido "N CARGA"
            "ORDENRD": ["ORDEN", "N° ORDEN", "ORDENRD", "N ORDEN"], // Añadido "N ORDEN"
            "TECNICO": ["NOMBRE OPERADOR", "OPERARIO"], // Añadido "OPERARIO"
            "DNI": ["DNI OPERADOR"],
            "MATERIALES": ["MATERIAL", "MATERIALES"],
            "DEUDA": ["NEX DEU", "DEUDA"],
            "MES DEUDA": ["NEX MES", "MES DEUDA"]
        };


        const formulario = document.getElementById("formulario-mapeo");
        if (!formulario) return;

        const actividadSeleccionada = selector.value;

        let camposPlantilla = [];

        // Plantillas de reapertura
        const reaperturas = [
            "REAPERTURASIMPLE",
            "REAPERTURAALCANTARILLADO",
            "REAPERTURADRASTICA_CONPAVIMENTO",
            "REAPERTURADRASTICA_SINPAVIMENTO"
        ];

        // Plantillas de cierre drástico con/sin pavimento
        const cierresDrasticos = [
            "CIERREDRASTICOCONPAVIMENTO",
            "CIERREDRASTICOSINPAVIMENTO"
        ];

        // Plantillas de VERIFICACION DE ACCION COARCITIVA
        const accionCoarcitiva = [
            "VERIFICACIONACCIONCOARCITIVA"
        ];

        // Plantillas de LEVANTAMIENTO
        const levantamiento_1 = [
            "LEVANTAMIENTO"
        ];

        // Plantillas de SELLADO DE ALCANTARILLADO
        const sellado = [
            "SELLADOALCANTARILLADO"
        ];


        if (reaperturas.includes(actividadSeleccionada)) {
            camposPlantilla = [
                "USUARIO", "DIRECCIÓN", "MEDIDOR", "CICLO", "FECHA", "HORA",
                "MATERIALES", "SUMINISTRO", "NRCX_NRO", "CARGARD", "ORDENRD",
                "CODIGO", "DNI", "TECNICO"
            ];
        } else if (cierresDrasticos.includes(actividadSeleccionada)) {
            camposPlantilla = [
                "USUARIO", "DIRECCIÓN", "FECHA", "HORA", "SUMINISTRO",
                "MEDIDOR", "NEX_NRO", "CARGARD", "ORDENRD", "CICLO", "DEUDA",
                "MES DEUDA", "MATERIALES", "CODIGO", "TECNICO", "DNI"
            ];

        } else if (accionCoarcitiva.includes(actividadSeleccionada)) {
            camposPlantilla = [
                "USUARIO", "DIRECCIÓN", "SUMINISTRO",
                "MEDIDOR", "NEX_NRO", "CARGARD", "ORDENRD", "CICLO"
            ];

        } else if (levantamiento_1.includes(actividadSeleccionada)) {
            camposPlantilla = [
                "USUARIO", "DIRECCIÓN", "FECHA", "HORA", "SUMINISTRO",
                "MEDIDOR", "NEX_NRO", "CARGARD", "ORDENRD", "CICLO", "DEUDA",
                "MES DEUDA", "MATERIALES", "CODIGO", "TECNICO", "DNI"
            ];

        } else if (sellado.includes(actividadSeleccionada)) {
            camposPlantilla = [
                "USUARIO", "DIRECCIÓN", "FECHA", "HORA", "SUMINISTRO",
                "MEDIDOR", "NEX_NRO", "CARGARD", "ORDENRD", "CICLO", "DEUDA",
                "MES DEUDA", "MATERIALES", "CODIGO", "TECNICO", "DNI"
            ];

        } else {
            // Plantillas por defecto (CIERRESIMPLE, etc.)
            camposPlantilla = [
                "USUARIO", "DIRECCIÓN", "FECHA", "MEDIDOR", "HORA",
                "SUMINISTRO", "NEX_NRO", "CARGARD", "ORDENRD", "CICLO",
                "CODIGO", "DNI", "TECNICO"
            ];
        }

        let html = `
            <h4>MAPEO DE COLUMNAS:</h4>
            <form id="form-mapeo" class="form-mapeo">
                <div class="grid-mapeo">
        `;

        camposPlantilla.forEach(campo => {
            html += `
                <div class="campo-mapeo">
                    <label class="label-mapeo">${campo}:</label>
                    <select name="${campo}" class="select-mapeo">
                        <option value="">-- Seleccione columna --</option>
                        ${columnas.map(col => {
                            const posibles = mapeoAutomatico[campo] || [];
                            const selected = posibles.includes(col) ? "selected" : "";
                            return `<option value="${col}" ${selected}>${col}</option>`;
                        }).join('')}
                    </select>
                </div>
            `;
        });

        html += `
                </div>
                <button type="submit" class="btn-generar">Generar fichas</button>
                <div id="spinner-carga" style="display: none; margin-top: 20px; text-align: center;">
                <div class="loader"></div>
                <p style="margin-top: 10px; font-size: 14px; color: #444;">Generando fichas, por favor espere...</p>
                </div>
                <div id="spinner-descarga" style="display: none; margin-top: 20px; text-align: center;">
                    <div class="loader"></div>
                    <p style="margin-top: 10px; font-size: 14px; color: #444;">Descargando ZIP, por favor espere...</p>
                </div>
            </form>
        `;


        formulario.innerHTML = html;

        // Conectar evento submit luego de insertar el HTML
        const formGenerar = document.getElementById("form-mapeo");
        const spinner = document.getElementById("spinner-carga");

        if (formGenerar && spinner) {
            formGenerar.addEventListener("submit", function () {
                spinner.style.display = "block";
            });
        }


        formulario.querySelector("#form-mapeo").addEventListener("submit", function (e) {
            e.preventDefault();

            const selects = e.target.querySelectorAll("select");
            const mapeo = {};

            selects.forEach(select => {
                const nombreCampo = select.name;
                const valorColumna = select.value;
                if (valorColumna) {
                    mapeo[nombreCampo] = valorColumna;
                }
            });

            // Enviar datos para generar fichas
            const archivo = inputExcel.files[0];
            if (!archivo) return alert("Archivo Excel no disponible.");

            const formData = new FormData();
            formData.append("archivo_excel", archivo);
            formData.append("actividad", selector.value);
            formData.append("mapeo", JSON.stringify(mapeo));

            fetch("/generar-fichas", {
                method: "POST",
                body: formData
            })
            .then(res => {
                if (!res.ok) throw new Error("Error generando fichas");
                return res.blob();
            })
            .then(blob => {
                const url = URL.createObjectURL(blob);

                // Reemplazar el visor PDF existente
                const visor = document.getElementById("visor-pdf");
                if (visor) {
                    visor.src = url;
                    visor.height = "800px";
                } else {
                    const contenedorDerecha = document.getElementById("modulo-actividad-derecha");
                    const iframe = document.createElement("iframe");
                    iframe.id = "visor-pdf";
                    iframe.src = url;
                    iframe.width = "100%";
                    iframe.height = "800";
                    iframe.style.border = "1px solid #ccc";
                    contenedorDerecha.innerHTML = "";
                    contenedorDerecha.appendChild(iframe);
                }


                // Añadir botón para descargar ZIP, si aún no existe
                const formMapeo = document.getElementById("form-mapeo");
                if (formMapeo && !document.getElementById("boton-descargar-fichas")) {
                    const btnDescargar = document.createElement("button");
                    btnDescargar.id = "boton-descargar-fichas";
                    btnDescargar.textContent = "Descargar imágenes en ZIP";
                    btnDescargar.type = "button"; // importante: que no dispare submit
                    btnDescargar.className = "btn-descargar";
                    btnDescargar.style.marginLeft = "10px";

                    // Agregar junto al botón de generar fichas
                    const btnGenerar = formMapeo.querySelector(".btn-generar");
                    if (btnGenerar) {
                        btnGenerar.parentNode.insertBefore(btnDescargar, btnGenerar.nextSibling);
                    }
                }

            })
            .catch(err => {
                console.error(err);
                alert("Error al generar las fichas.");
                spinner.style.display = "none"; 
            });
        });
    }
});


let jsonDataOriginal = [];
//reporte de analisis de lecturas
document.getElementById("boton-subir-reporte-2").addEventListener("click", function () {

    if (!document.getElementById("estilo-resaltado-rojo")) {
        const estilo = document.createElement("style");
        estilo.id = "estilo-resaltado-rojo";
        estilo.innerHTML = `
            tr.resaltado td.negrita-roja {
                color: red !important;
                font-weight: bold !important;
            }
            tr.fila-marcada {
                background-color: #fef9c3 !important;  /* Amarillo claro */
            }
        `;
        document.head.appendChild(estilo);
    }

    const input = document.getElementById("cargador-reporte-2");
    const file = input.files[0];
    if (!file) {
        alert("Selecciona un archivo Excel.");
        return;
    }

    const reader = new FileReader();
    reader.onload = function (e) {

        window.marcarFila = function (fila) {
            const clave = JSON.stringify(fila);
            const index = filasMarcadas.findIndex(f => JSON.stringify(f) === clave);
            if (index !== -1) {
                filasMarcadas.splice(index, 1);
            } else {
                filasMarcadas.push(fila);
            }
            renderTabla(paginaActual);
        };

        window.descargarRevisadas = function () {
            if (filasMarcadas.length === 0) {
                alert("No hay filas marcadas.");
                return;
            }
            const ws = XLSX.utils.json_to_sheet(filasMarcadas);
            const wb = XLSX.utils.book_new();
            XLSX.utils.book_append_sheet(wb, ws, "Revisadas");
            XLSX.writeFile(wb, "filas_revisadas.xlsx");
        };


        const data = new Uint8Array(e.target.result);
        const workbook = XLSX.read(data, { type: "array" });
        const sheet = workbook.Sheets[workbook.SheetNames[0]];
        jsonDataOriginal = XLSX.utils.sheet_to_json(sheet);

        console.log("Nombres de columnas detectados en el archivo:", Object.keys(jsonDataOriginal[0]));
        console.log("Primer objeto de datos (primera fila):", jsonDataOriginal[0]);

        if (jsonDataOriginal.length === 0) {
            alert("El archivo no contiene datos.");
            return;
        }

        const mesesMapa = {
            "ENERO": ["ENERO", "ENE"],
            "FEBRERO": ["FEBRERO", "FEB"],
            "MARZO": ["MARZO", "MAR"],
            "ABRIL": ["ABRIL", "ABR"],
            "MAYO": ["MAYO", "MAY"],
            "JUNIO": ["JUNIO", "JUN"],
            "JULIO": ["JULIO", "JUL"],
            "AGOSTO": ["AGOSTO", "AGO"],
            "SEPTIEMBRE": ["SEPTIEMBRE", "SETIEMBRE", "SEP", "SET"],
            "OCTUBRE": ["OCTUBRE", "OCT"],
            "NOVIEMBRE": ["NOVIEMBRE", "NOV"],
            "DICIEMBRE": ["DICIEMBRE", "DIC"]
        };

        const mesActual = new Date().getMonth();
        const ultimosMeses = [];
        for (let i = 3; i >= 0; i--) {
            const index = (mesActual - i + 12) % 12;
            ultimosMeses.push(Object.keys(mesesMapa)[index]);
        }

        const columnas = Object.keys(jsonDataOriginal[0]).filter(col => {
            const upper = col.toUpperCase().trim();

            if (upper === "CLICODFAC" || upper === "VARI%" || upper === "MEDCODYGO") {
                return true;
            }

            const contieneMesValido = ultimosMeses.some(nombreMes => {
                const variaciones = mesesMapa[nombreMes];
                return variaciones.some(variacion => upper.includes(variacion));
            });

            const esLectura = upper.includes("LECTURA") && !upper.includes("TIPOLECTURA");
            const esObs1 = upper.includes("OBS1");

            return (esLectura || esObs1) && contieneMesValido;
        });
        
        const idxVariporc = columnas.findIndex(col => col.toUpperCase().trim() === "VARI%");
        const idxMedcodygo = columnas.findIndex(col => col.toUpperCase().trim() === "MEDCODYGO");

        if (idxVariporc !== -1 && idxMedcodygo !== -1 && idxMedcodygo < idxVariporc - 1) {
            const [medCol] = columnas.splice(idxMedcodygo, 1); // quitar de su posición
            columnas.splice(idxVariporc - 1, 0, medCol);       // insertar antes de VARI%
        }

        // Ordenar por VARI% de mayor a menor como porcentaje real
        const jsonData = [...jsonDataOriginal].sort((a, b) => {
            function aValorNumerico(valor) {
                if (!valor) return NaN;
                // El valor viene como string con %, como "-2499975%"
                const limpio = parseFloat(valor.toString().replace("%", "").replace(",", "."));
                // ⚠️ Dividir entre 100 para convertir a valor real
                return limpio / 100;
            }

            const valorA = aValorNumerico(a["VARI%"]);
            const valorB = aValorNumerico(b["VARI%"]);
            if (isNaN(valorA) && isNaN(valorB)) return 0;        // ambos vacíos
            if (isNaN(valorA)) return 1;                         // A está vacío → va después
            if (isNaN(valorB)) return -1;                        // B está vacío → va después
            return valorA - valorB;                              // orden normal
        });


        const filtrosActivos = {};
        const filasPorPagina = 300;
        let paginaActual = 1;

        function aplicarFiltros(data) {
            return data.filter(fila => {
                return Object.entries(filtrosActivos).every(([col, val]) => {
                    if (col === "CLICODFAC") {
                        return fila[col]?.toString().toLowerCase().includes(val.toLowerCase());
                    }

                    if (col === "VARI%") {
                        const raw = fila[col];
                        const num = parseFloat((raw ?? "").toString().replace("%", "").replace(",", "."));
                        if (isNaN(num)) return false;

                        if (val === "menos100") return num < -100;
                        if (val === "0a100") return num >= 0 && num <= 100;
                        if (val === "mas100") return num > 100;

                        return true;
                    }

                    return fila[col] === val;
                });
            });
        }


        function obtenerValoresUnicos(col) {
            const conjunto = new Set();
            jsonData.forEach(f => conjunto.add(f[col] ?? ""));
            return Array.from(conjunto).sort();
        }

        let filasMarcadas = [];

        function renderTabla(pagina) {
            const filtrado = aplicarFiltros(jsonData);

            let inputClicodfac = document.getElementById("filtro-clicodfac");
            let valorPrevio = inputClicodfac?.value || "";
            let cursorPos = inputClicodfac?.selectionStart || 0;
            let tieneFoco = document.activeElement === inputClicodfac;


            const totalPaginas = Math.ceil(filtrado.length / filasPorPagina);
            const inicio = (pagina - 1) * filasPorPagina;
            const fin = inicio + filasPorPagina;
            const datosPagina = filtrado.slice(inicio, fin);

            let thead = "<thead style='position: sticky; top: 0; background: #f0f0f0; z-index: 1;'><tr>";
            thead += `<th style='
                        font-size: 12px;
                        border: 1px solid #999;
                        text-align: center;
                        padding: 4px;
                        width: 40px;       /* ancho más pequeño */
                        min-width: 40px;
                        max-width: 40px;
                    '>N°</th>`;


            columnas.forEach(col => {
                const upperCol = col.toUpperCase();
                thead += `<th style='
                                font-size: 12px;
                                border: 1px solid #999;
                                text-align: center;
                                padding: 4px;
                            '>
                            ${col}<br>`;
                if (upperCol === "CLICODFAC") {
                    const valorActual = filtrosActivos[col] || "";
                    thead += `<input id="filtro-clicodfac" type="text" placeholder="Buscar..." 
                                    oninput="filtrarTexto('${col}', this.value)" 
                                    style='font-size: 11px; width: 90%; padding: 2px;' />
                                `;
                } else {
                    let opciones = `<option value="">-- Todos --</option>`;
                    if (upperCol === "VARI%") {
                        const opcionesVari = [
                            { label: "❌ Menor a -100%", value: "menos100" },
                            { label: "🔵 Entre 0% y 100%", value: "0a100" },
                            { label: "🟢 Mayor a 100%", value: "mas100" }
                        ];
                        opcionesVari.forEach(opt => {
                            const selected = filtrosActivos[col] === opt.value ? "selected" : "";
                            opciones += `<option value="${opt.value}" ${selected}>${opt.label}</option>`;
                        });
                    } else {
                        const valores = obtenerValoresUnicos(col);
                        valores.forEach(val => {
                            const selected = filtrosActivos[col] === val ? "selected" : "";
                            opciones += `<option value="${val}" ${selected}>${val}</option>`;
                        });
                    }

                    thead += `<select onchange="filtrarColumna('${col}', this.value)" style='font-size: 11px; width: 90%;'>
                                    ${opciones}
                                </select>`;
                }
                thead += `</th>`;
            });
            thead += `<th style='
                font-size: 12px;
                border: 1px solid #999;
                text-align: center;
                padding: 2px;
                width: 30px;
                min-width: 30px;
                max-width: 30px;
            '>✔</th>`;


            let tbody = "<tbody>";
            datosPagina.forEach(fila => {
                // 🔹 Primero determina si la fila está marcada
                const claveFila = JSON.stringify(fila);
                const marcada = filasMarcadas.some(f => JSON.stringify(f) === claveFila);

                // 🔸 Luego abre la fila aplicando la clase si está marcada
                tbody += `<tr class="${marcada ? 'fila-marcada' : ''}">`;

                // Columna de número de fila
                tbody += `<td style='
                    font-size: 12px;
                    border: 1px solid #ccc;
                    text-align: center;
                    padding: 4px;
                    width: 40px;
                    min-width: 40px;
                    max-width: 40px;
                '>${jsonData.indexOf(fila) + 1}</td>`;


                // Detectar columnas para estilos especiales
                // 🔹 CORRECCIÓN: Detectar el mes actual real
                const fechaHoy = new Date();
                const mesesNombres = ["ENERO", "FEBRERO", "MARZO", "ABRIL", "MAYO", "JUNIO", "JULIO", "AGOSTO", "SEPTIEMBRE", "OCTUBRE", "NOVIEMBRE", "DICIEMBRE"];
                const nombreMesActual = mesesNombres[fechaHoy.getMonth()]; // Ej: "ENERO"

                // Detectar columnas para estilos especiales
                const columnasLectura = columnas.filter(c => c.toUpperCase().includes("LECTURA") && !c.toUpperCase().includes("TIPOLECTURA"));
                
                // Buscamos la columna que contenga el NOMBRE DEL MES ACTUAL. Si no la encuentra, usa la última por defecto.
                const columnaUltimaLectura = columnasLectura.find(c => c.toUpperCase().includes(nombreMesActual)) || columnasLectura[columnasLectura.length - 1];

                const columnasObs1 = columnas.filter(c => c.toUpperCase().includes("OBS1"));
                
                // Lo mismo para OBS1
                const columnaUltimaObs1 = columnasObs1.find(c => c.toUpperCase().includes(nombreMesActual)) || columnasObs1[columnasObs1.length - 1];

                // Celdas normales
                columnas.forEach(col => {
                    const upper = col.toUpperCase();
                    const esCLICODFAC = upper === 'CLICODFAC';
                    const esMEDCODYGO = upper === 'MEDCODYGO';
                    const esUltimaLectura = col === columnaUltimaLectura;
                    const esUltimaObs1 = col === columnaUltimaObs1;

                    const claseNegritaRoja = (esMEDCODYGO || esUltimaLectura || esUltimaObs1) ? "negrita-roja" : "";

                    tbody += `<td style='
                                    font-size: 12px;
                                    border: 1px solid #ccc;
                                    text-align: ${esCLICODFAC ? 'left' : 'center'};
                                    padding: 4px;
                                    cursor: ${esCLICODFAC ? 'pointer' : 'default'};
                                ' class="${esCLICODFAC ? 'clicodfac' : ''} ${claseNegritaRoja}">
                                ${fila[col] ?? ""}
                            </td>`;
                });

                tbody += `<td style='text-align: center; border: 1px solid #ccc; width: 30px; min-width: 30px; max-width: 30px;'>
                    <button onclick='marcarFila(${JSON.stringify(fila)})' 
                        style='
                            width: 16px;
                            height: 16px;
                            background-color: ${marcada ? "#6dd96d" : "#ccc"};
                            border: none;
                            border-radius: 3px;
                            cursor: pointer;
                            display: block;
                            padding: 0;
                            margin: 0 auto;
                        '>
                    </button>
                </td>`;
                tbody += "</tr>";
            });
            tbody += "</tbody>";


            const tablaHtml = `
                <div style='max-height: 700px; overflow-y: auto; border: 1px solid #ccc; position: relative;'>
                    <table style='border-collapse: collapse; width: 100%; table-layout: fixed;'>
                        ${thead}
                        ${tbody}
                    </table>
                </div>
                
                <div style="
                    display: flex;
                    justify-content: center;
                    align-items: center;
                    margin-top: 10px;
                    font-family: Arial, sans-serif;
                    font-size: 14px;
                    position: relative;
                ">
                    <div>
                        <button onclick="cambiarPagina(1)" style="margin: 0 4px; padding: 6px 10px; font-size: 14px; border: none; background-color: #184875; color: white; border-radius: 4px; cursor: pointer;">⏮</button>
                        <button onclick="cambiarPagina(${pagina - 1})" ${pagina === 1 ? "disabled" : ""} 
                            style="margin: 0 4px; padding: 6px 10px; font-size: 14px; border: none; background-color: ${pagina === 1 ? '#ccc' : '#a1c0dd'}; color: white; border-radius: 4px; cursor: ${pagina === 1 ? 'not-allowed' : 'pointer'};">
                            ◀
                        </button>
                        <span style="margin: 0 10px; font-weight: bold;">Página ${pagina} de ${totalPaginas}</span>
                        <button onclick="cambiarPagina(${pagina + 1})" ${pagina === totalPaginas ? "disabled" : ""} 
                            style="margin: 0 4px; padding: 6px 10px; font-size: 14px; border: none; background-color: ${pagina === totalPaginas ? '#ccc' : '#a1c0dd'}; color: white; border-radius: 4px; cursor: ${pagina === totalPaginas ? 'not-allowed' : 'pointer'};">
                            ▶
                        </button>
                        <button onclick="cambiarPagina(${totalPaginas})" style="margin: 0 4px; padding: 6px 10px; font-size: 14px; border: none; background-color: #184875; color: white; border-radius: 4px; cursor: pointer;">⏭</button>
                    </div>

                    <div style="
                        position: absolute;
                        right: 0;
                    ">
                        <button onclick="descargarRevisadas()" style="
                            padding: 8px 12px;
                            background-color: #2d974d;
                            color: white;
                            font-weight: bold;
                            border: none;
                            border-radius: 4px;
                            cursor: pointer;
                            margin-left: auto;
                        ">
                            Descargar revisadas
                        </button>
                    </div>
                </div>
            `;
            document.getElementById("contenedor-tabla-reporte-2").innerHTML = tablaHtml;

            // Restaurar valor, foco y posición del cursor
            setTimeout(() => {
                let nuevoInput = document.getElementById("filtro-clicodfac");
                if (nuevoInput) {
                    nuevoInput.value = valorPrevio; // restaurar texto
                    if (tieneFoco) {
                        nuevoInput.focus();
                        nuevoInput.setSelectionRange(cursorPos, cursorPos);
                    }
                }
            }, 0);

        }


        window.filtrarColumna = function (columna, valor) {
            if (valor) {
                filtrosActivos[columna] = valor;
            } else {
                delete filtrosActivos[columna];
            }
            paginaActual = 1;
            renderTabla(paginaActual);
        };

        let debounceTimer;
        window.filtrarTexto = function(columna, valor) {
            clearTimeout(debounceTimer);
            debounceTimer = setTimeout(() => {
                if (valor.trim()) {
                    filtrosActivos[columna] = valor;
                } else {
                    delete filtrosActivos[columna];
                }
                paginaActual = 1;
                renderTabla(paginaActual);
            }, 300); // espera 300ms después de dejar de escribir
        };


        window.cambiarPagina = function (nuevaPagina) {
            paginaActual = nuevaPagina;
            renderTabla(paginaActual);

            // Esperar al siguiente "tick" del DOM
            setTimeout(() => {
                clicodfacCeldas = Array.from(document.querySelectorAll(".clicodfac"));
                indiceActualClicodfac = -1;
            }, 0); // puede usar 100ms si lo ves más estable: setTimeout(..., 100)
        };

        renderTabla(paginaActual);
    };

    reader.readAsArrayBuffer(file);
});


document.addEventListener("DOMContentLoaded", () => {
    const derecha = document.getElementById("fc-seccion-derecha-2");

    document.body.addEventListener("click", async (e) => {
        const celda = e.target.closest(".clicodfac");
        if (celda) {
            const codigo = celda.textContent.trim();
            // Quitar resaltado previo
            document.querySelectorAll("tr.resaltado").forEach(tr => tr.classList.remove("resaltado"));

            // Resaltar la fila actual
            const fila = celda.closest("tr");
            if (fila) fila.classList.add("resaltado");

            // 🔄 Actualiza el índice actual para la navegación con Espacio
            clicodfacCeldas = Array.from(document.querySelectorAll(".clicodfac"));
            indiceActualClicodfac = clicodfacCeldas.indexOf(celda);

            derecha.innerHTML = "<p>Cargando imágenes...</p>";

            try {
                const resp = await fetch("/buscar", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ codigo })
                });
                const data = await resp.json();

                if (data.resultados) {
                    renderizarResultados(data.resultados, codigo);
                    setTimeout(() => {
                        const primeraSubopcion = document.querySelector(".fc-subopcion");
                        if (primeraSubopcion) primeraSubopcion.click();
                    }, 100);
                } else {
                    derecha.innerHTML = "<p>No se encontraron imágenes.</p>";
                }
            } catch (error) {
                derecha.innerHTML = "<p>Error al buscar imágenes.</p>";
                console.error(error);
            }
        }

    });

    let clicodfacCeldas = [];
    let indiceActualClicodfac = -1;

    document.addEventListener("keydown", async (event) => {
    if (["ArrowDown", "ArrowUp"].includes(event.code)) {
        event.preventDefault();

        clicodfacCeldas = Array.from(document.querySelectorAll(".clicodfac"));
        if (clicodfacCeldas.length === 0) return;

        // Ajustar índice según dirección
        if (event.code === "ArrowDown") {
            indiceActualClicodfac++;
        } else if (event.code === "ArrowUp") {
            indiceActualClicodfac--;
        }

        // Verificar si debemos cambiar de página
        if (indiceActualClicodfac >= clicodfacCeldas.length) {
            if (typeof cambiarPagina === "function" && paginaActual < totalPaginas) {
                paginaActual++;
                indiceActualClicodfac = -1;
                await new Promise(resolve => setTimeout(resolve, 300));
                cambiarPagina(paginaActual);

                setTimeout(() => {
                    clicodfacCeldas = Array.from(document.querySelectorAll(".clicodfac"));
                    if (clicodfacCeldas.length > 0) {
                        indiceActualClicodfac = 0;
                        const celda = clicodfacCeldas[indiceActualClicodfac];
                        celda.scrollIntoView({ behavior: "smooth", block: "center" });
                        celda.click();
                    }
                }, 500);
            } else {
                indiceActualClicodfac = clicodfacCeldas.length - 1;
            }
        } else if (indiceActualClicodfac < 0) {
            if (typeof cambiarPagina === "function" && paginaActual > 1) {
                paginaActual--;
                indiceActualClicodfac = clicodfacCeldas.length; // provisional
                await new Promise(resolve => setTimeout(resolve, 300));
                cambiarPagina(paginaActual);

                setTimeout(() => {
                    clicodfacCeldas = Array.from(document.querySelectorAll(".clicodfac"));
                    if (clicodfacCeldas.length > 0) {
                        indiceActualClicodfac = clicodfacCeldas.length - 1;
                        const celda = clicodfacCeldas[indiceActualClicodfac];
                        celda.scrollIntoView({ behavior: "smooth", block: "center" });
                        celda.click();
                    }
                }, 500);
            } else {
                indiceActualClicodfac = 0;
            }
        } else {
            const celda = clicodfacCeldas[indiceActualClicodfac];
            if (celda) {
                celda.scrollIntoView({ behavior: "smooth", block: "center" });
                celda.click();
            }
        }
    }
});


    function renderizarResultados(grupos, codigo) {
        const derecha = document.getElementById("fc-seccion-derecha-2");
        derecha.innerHTML = "";

        let imagenesActuales = [];
        let indiceImagenActual = 0;
        let rotacionActual = 0;
        let zoomActual = 1;
        let grupoActual = null;
        let categoria = "lecturas";

        const contenedorPrincipal = document.createElement("div");

        const tabs = document.createElement("div");
        tabs.style.border = "2px solid #ccc";
        tabs.style.borderRadius = "10px";
        tabs.style.padding = "10px";
        tabs.style.marginBottom = "10px";
        tabs.style.display = "flex";
        tabs.style.justifyContent = "space-between";
        tabs.style.alignItems = "center";

        // Texto del CLICODFAC
        const filaSeleccionada = jsonDataOriginal.find(f => f["CLICODFAC"]?.toString().trim() === codigo);
        const medcodygo = filaSeleccionada?.MEDCODYGO?.toString().trim() ?? "No disponible";

        // --- INICIO CORRECCIÓN ---

        // 1. Definimos la lista maestra de meses y obtenemos la fecha real de hoy
        const listaMeses = ["ENERO", "FEBRERO", "MARZO", "ABRIL", "MAYO", "JUNIO", "JULIO", "AGOSTO", "SEPTIEMBRE", "OCTUBRE", "NOVIEMBRE", "DICIEMBRE"];
        // Alias extra por si en el Excel dice "SETIEMBRE" en vez de "SEPTIEMBRE"
        const aliasMeses = { "SETIEMBRE": "SEPTIEMBRE", "SEPTEMBER": "SEPTIEMBRE" };
        
        const fechaHoy = new Date();
        const mesActualIdx = fechaHoy.getMonth(); // 0 = Enero, 1 = Febrero...

        // Variables para guardar el resultado
        let ultimaLectura = "No disponible";
        let ultimaObs1 = "No disponible";

        if (filaSeleccionada) {
            // Obtenemos todas las claves (columnas) de la fila
            const llavesFila = Object.keys(filaSeleccionada);

            // --- BUSCAR LECTURA ---
            // Recorremos desde el mes actual hacia atrás (hasta 12 meses)
            for (let i = 0; i < 12; i++) {
                // Fórmula circular: Hoy es 0 (Enero). i=0 -> Enero. i=1 -> Diciembre.
                const indiceBusqueda = (mesActualIdx - i + 12) % 12;
                const nombreMesBusqueda = listaMeses[indiceBusqueda];

                // Buscamos si existe una columna que sea LECTURA + EL MES CALCULADO
                const columnaEncontrada = llavesFila.find(k => {
                    const upper = k.toUpperCase();
                    // Normalizamos SETIEMBRE a SEPTIEMBRE si fuera necesario
                    let upperNormalizado = upper;
                    for (const [alias, original] of Object.entries(aliasMeses)) {
                        upperNormalizado = upperNormalizado.replace(alias, original);
                    }

                    return upperNormalizado.includes("LECTURA") && 
                           upperNormalizado.includes(nombreMesBusqueda) && 
                           !upperNormalizado.includes("TIPOLECTURA");
                });

                // Si encontramos la columna y tiene valor, guardamos y ROMPEMOS el ciclo
                if (columnaEncontrada && filaSeleccionada[columnaEncontrada] != null) {
                    ultimaLectura = filaSeleccionada[columnaEncontrada];
                    break; // ¡Ya encontramos la más reciente! Dejamos de buscar.
                }
            }

            // --- BUSCAR OBS1 (Misma lógica) ---
            for (let i = 0; i < 12; i++) {
                const indiceBusqueda = (mesActualIdx - i + 12) % 12;
                const nombreMesBusqueda = listaMeses[indiceBusqueda];

                const columnaEncontrada = llavesFila.find(k => {
                    const upper = k.toUpperCase();
                    let upperNormalizado = upper;
                    for (const [alias, original] of Object.entries(aliasMeses)) {
                        upperNormalizado = upperNormalizado.replace(alias, original);
                    }

                    return upperNormalizado.includes("OBS1") && 
                           upperNormalizado.includes(nombreMesBusqueda);
                });

                if (columnaEncontrada && filaSeleccionada[columnaEncontrada] != null) {
                    ultimaObs1 = filaSeleccionada[columnaEncontrada];
                    break; 
                }
            }
        }

        const textoCodigo = document.createElement("div");
        textoCodigo.innerHTML = `
            <span style="font-weight: bold;">SUMINISTRO:</span> ${codigo} &nbsp;&nbsp;
            <span style="font-weight: bold;">MEDIDOR:</span> ${medcodygo} &nbsp;&nbsp;
            <span style="font-weight: bold;">LECTURA:</span>
            <span style="color: red; font-weight: bold;">${ultimaLectura}</span>
            <span style="font-weight: bold;">&nbsp;&nbsp;OBS1:</span>
            <span style="color: red; font-weight: bold;">${ultimaObs1}</span>
        `;
        textoCodigo.style.fontSize = "15px";
        textoCodigo.style.fontFamily = "Arial, sans-serif";


        // Botones LECTURAS y ORDENES
        const grupoBotones = document.createElement("div");
        grupoBotones.style.display = "flex";
        grupoBotones.style.gap = "10px";

        const btnLecturas = document.createElement("button");
        btnLecturas.textContent = "LECTURAS";
        estiloBoton(btnLecturas);

        const btnOrdenes = document.createElement("button");
        btnOrdenes.textContent = "ORDENES";
        estiloBoton(btnOrdenes);

        grupoBotones.appendChild(btnLecturas);
        grupoBotones.appendChild(btnOrdenes);

        // Añadir ambos al contenedor
        tabs.appendChild(textoCodigo);
        tabs.appendChild(grupoBotones);
        contenedorPrincipal.appendChild(tabs);


        const contenedorOpciones = document.createElement("div");
        contenedorOpciones.style.border = "2px solid #ccc";
        contenedorOpciones.style.borderRadius = "10px";
        contenedorOpciones.style.padding = "10px";
        contenedorOpciones.style.marginBottom = "10px";
        contenedorOpciones.style.display = "flex";
        contenedorOpciones.style.flexWrap = "nowrap";
        contenedorOpciones.style.gap = "10px";
        contenedorOpciones.style.overflowX = "auto";
        contenedorOpciones.style.overflowY = "hidden";
        contenedorOpciones.style.whiteSpace = "nowrap";
        contenedorOpciones.style.maxWidth = "100%";
        contenedorOpciones.style.boxSizing = "border-box";
        contenedorOpciones.style.width = "900px";

        contenedorPrincipal.appendChild(contenedorOpciones);

        const contenedorImagen = document.createElement("div");
        contenedorImagen.style.marginTop = "20px";
        contenedorPrincipal.appendChild(contenedorImagen);

        derecha.appendChild(contenedorPrincipal);

        const grupoLecturas = grupos.find(g => g.leyenda === "LECTURAS");
        const grupoOrdenes = grupos.filter(g => g.leyenda !== "LECTURAS");

        function ordenarSubgruposPorFecha(subgrupos) {
            const meses = {
                "ENERO": 1, "FEBRERO": 2, "MARZO": 3, "ABRIL": 4, "MAYO": 5, "JUNIO": 6,
                "JULIO": 7, "AGOSTO": 8, "SETIEMBRE": 9, "SEPTIEMBRE": 9,
                "OCTUBRE": 10, "NOVIEMBRE": 11, "DICIEMBRE": 12,
                "JANUARY": 1, "FEBRUARY": 2, "MARCH": 3, "APRIL": 4, "MAY": 5, "JUNE": 6,
                "JULY": 7, "AUGUST": 8, "SEPTEMBER": 9, "OCTOBER": 10, "NOVEMBER": 11, "DECEMBER": 12
            };
            const parseFecha = (leyenda) => {
                const partes = leyenda.toUpperCase().split(/[\s\-]+/);
                const mes = meses[partes[0]] || 0;
                const anio = parseInt(partes[1]) || 0;
                return anio * 100 + mes;
            };
            return [...subgrupos].sort((a, b) => parseFecha(b.leyenda) - parseFecha(a.leyenda));
        }

        function mostrarOpciones(lista, carpetaPadre = null) {
            contenedorOpciones.innerHTML = "";
            contenedorImagen.innerHTML = "";

            // 🗓 Obtener los últimos 4 meses en formato "Month - YYYY"
            const formatter = new Intl.DateTimeFormat("en-US", { month: "long", year: "numeric" });
            const ultimos4Meses = [];

            for (let i = 3; i >= 0; i--) {
                const fecha = new Date();
                fecha.setMonth(fecha.getMonth() - i);
                ultimos4Meses.push(formatter.format(fecha)); // Ej: "July 2025"
            }

            // Reemplazar espacio con " - " para que coincida con el formato de leyenda
            const ultimos4MesesFormateados = ultimos4Meses.map(m => m.replace(" ", " - "));

            // Colores asociados (último → rojo, penúltimo → naranja, etc.)
            const coloresPorMes = {
                [ultimos4MesesFormateados[3]]: "#ff7575",  // rojo suave
                [ultimos4MesesFormateados[2]]: "#ffa550",  // naranja
                [ultimos4MesesFormateados[1]]: "#b5d87f",  // verde claro
                [ultimos4MesesFormateados[0]]: "#efe69d"   // amarillo suave
            };


            ordenarSubgruposPorFecha(lista).forEach((grupo) => {
                const btn = document.createElement("button");
                btn.textContent = grupo.leyenda;
                btn.classList.add("fc-subopcion");
                estiloBoton(btn);

                const leyenda = grupo.leyenda.trim();
                const color = coloresPorMes[leyenda];
                if (color) {
                    btn.style.backgroundColor = color;
                    btn.style.color = "black";
                    btn.style.fontWeight = "bold";
                }

                btn.onclick = () => {
                    grupoActual = carpetaPadre
                        ? { ...grupo, carpeta: carpetaPadre }
                        : grupo;
                    mostrarImagen(grupoActual);
                };

                contenedorOpciones.appendChild(btn);
            });

        }

        function mostrarImagen(grupo) {
            imagenesActuales = grupo.imagenes;
            indiceImagenActual = 0;
            rotacionActual = 0;
            zoomActual = 1;
            contenedorImagen.innerHTML = "";

            // Contenedor general centrado
            contenedorImagen.style.display = "flex";
            contenedorImagen.style.flexDirection = "column";
            contenedorImagen.style.alignItems = "center";
            contenedorImagen.style.justifyContent = "center";

            // Marco fijo
            const marcoImagen = document.createElement("div");
            marcoImagen.style.width = "800px";
            marcoImagen.style.height = "630px";
            marcoImagen.style.overflow = "hidden";
            marcoImagen.style.display = "flex";
            marcoImagen.style.alignItems = "center";
            marcoImagen.style.justifyContent = "center";
            marcoImagen.style.border = "1px solid #ccc";
            marcoImagen.style.background = "#fff";
            marcoImagen.style.borderRadius = "15px";

            // Imagen fija dentro del marco
            const img = document.createElement("img");
            img.style.width = "100%";   // Ajusta a tu gusto (o usa fixed como 900px)
            img.style.height = "100%";  // O usa 'auto' si quieres que respete proporción
            img.style.objectFit = "contain";
            img.style.transformOrigin = "center";

            let isDragging = false;
            let startX = 0, startY = 0;
            let offsetX = 0, offsetY = 0;

            // Estilo inicial del cursor
            img.style.cursor = "default";

            // Mostrar cursor tipo 'mano' si se puede arrastrar
            img.addEventListener("mousemove", () => {
                img.style.cursor = zoomActual > 1 ? (isDragging ? "grabbing" : "grab") : "default";
            });

            // Iniciar arrastre
            img.addEventListener("mousedown", (e) => {
                if (zoomActual <= 1) return;
                isDragging = true;
                startX = e.clientX - offsetX;
                startY = e.clientY - offsetY;
                img.style.cursor = "grabbing";
            });

            // Mover imagen mientras se arrastra
            window.addEventListener("mousemove", (e) => {
                if (!isDragging) return;
                offsetX = e.clientX - startX;
                offsetY = e.clientY - startY;
                img.style.transform = `rotate(${rotacionActual}deg) scale(${zoomActual}) translate(${offsetX}px, ${offsetY}px)`;
            });

            // Soltar imagen
            window.addEventListener("mouseup", () => {
                if (isDragging) {
                    isDragging = false;
                    img.style.cursor = zoomActual > 1 ? "grab" : "default";
                }
            });


            img.addEventListener("wheel", (event) => {
                event.preventDefault();
                const zoomDelta = event.deltaY < 0 ? 0.1 : -0.1;
                zoomActual = Math.max(0.1, Math.min(3, zoomActual + zoomDelta)); // límites de zoom
                mostrar();
            });


            marcoImagen.appendChild(img);
            contenedorImagen.appendChild(marcoImagen);


            const mostrar = () => {
                const ruta = `http://200.233.44.171/app_oraclesedalib/public/storage/images/${categoria}/${grupo.carpeta}/${imagenesActuales[indiceImagenActual]}`;
                img.src = ruta;
                offsetX = 0;
                offsetY = 0;
                img.style.cursor = zoomActual > 1 ? "grab" : "default";
                img.style.transform = `rotate(${rotacionActual}deg) scale(${zoomActual}) translate(0px, 0px)`;
            };


            const controlesDiv = document.createElement("div");
            controlesDiv.style.textAlign = "center";
            controlesDiv.style.marginTop = "10px";

            const btnAnterior = document.createElement("button");
            btnAnterior.textContent = "Anterior";
            estiloBoton(btnAnterior);
            btnAnterior.onclick = () => {
                if (indiceImagenActual > 0) {
                    indiceImagenActual--;
                    rotacionActual = 0;
                    zoomActual = 1;
                    mostrar();
                }
            };

            const btnRotar = document.createElement("button");
            btnRotar.textContent = "Rotar";
            estiloBoton(btnRotar);
            btnRotar.onclick = () => {
                rotacionActual = (rotacionActual + 90) % 360;
                mostrar();
            };

            const btnSiguiente = document.createElement("button");
            btnSiguiente.textContent = "Siguiente";
            estiloBoton(btnSiguiente);
            btnSiguiente.onclick = () => {
                if (indiceImagenActual < imagenesActuales.length - 1) {
                    indiceImagenActual++;
                    rotacionActual = 0;
                    zoomActual = 1;
                    mostrar();
                }
            };

            controlesDiv.appendChild(btnAnterior);
            controlesDiv.appendChild(btnRotar);
            controlesDiv.appendChild(btnSiguiente);
            contenedorImagen.appendChild(controlesDiv);

            mostrar();
        }

        function estiloBoton(btn) {
            btn.style.padding = "8px 16px";
            btn.style.backgroundColor = "#f1f1f1";
            btn.style.color = "#000052";
            btn.style.border = "2px solid #cccccc";
            btn.style.borderRadius = "6px";
            btn.style.cursor = "pointer";
        }

        document.addEventListener("keydown", (event) => {
            if (!imagenesActuales.length) return;

            switch (event.key) {
                case "ArrowRight":
                case "ArrowDown":
                    if (indiceImagenActual < imagenesActuales.length - 1) {
                        indiceImagenActual++;
                        rotacionActual = 0;
                        zoomActual = 1;
                        mostrar(); // solo actualiza imagen, no reconstruye todo
                    }
                    event.preventDefault();
                    break;
                case "ArrowLeft":
                case "ArrowUp":
                    if (indiceImagenActual > 0) {
                        indiceImagenActual--;
                        rotacionActual = 0;
                        zoomActual = 1;
                        mostrar();
                    }
                    event.preventDefault();
                    break;
                case "Tab":
                    rotacionActual = (rotacionActual + 90) % 360;
                    mostrar();
                    event.preventDefault();
                    break;
            }
        });


        btnLecturas.onclick = () => {
            if (grupoLecturas?.subgrupos?.length) {
                const subgruposOrdenados = ordenarSubgruposPorFecha(grupoLecturas.subgrupos);
                mostrarOpciones(subgruposOrdenados, grupoLecturas.carpeta);
                grupoActual = { ...subgruposOrdenados[0], carpeta: grupoLecturas.carpeta };
                imagenesActuales = grupoActual.imagenes;
                indiceImagenActual = 0;
                rotacionActual = 0;
                zoomActual = 1;
                categoria = "lecturas"

                mostrarImagen(grupoActual);
            }
        };

        btnOrdenes.onclick = () => {
            if (grupoOrdenes.length) {
                categoria = "ordenes"

                mostrarOpciones(grupoOrdenes);
            }
        };

        if (grupoLecturas?.subgrupos?.length) {
            const subgruposOrdenados = ordenarSubgruposPorFecha(grupoLecturas.subgrupos);
            mostrarOpciones(subgruposOrdenados, grupoLecturas.carpeta);
            grupoActual = { ...subgruposOrdenados[0], carpeta: grupoLecturas.carpeta };
            imagenesActuales = grupoActual.imagenes;
            indiceImagenActual = 0;
            rotacionActual = 0;
            zoomActual = 1;
            categoria = "lecturas";
            mostrarImagen(grupoActual);
        } else if (grupoOrdenes.length) {
            categoria = "ordenes";
            mostrarOpciones(grupoOrdenes);
        }
        

    }
});

//MAPAS
let INDEX_IMAGENES = [];
let datosFiltrados = [];

function iniciarMonitoreoOperario() {
    const archivo = document.getElementById('cargador-mapa-2').files[0];
    const esteStr = document.getElementById('fc-este-input-2').value.trim();   // → LATITUD
    const norteStr = document.getElementById('fc-norte-input-2').value.trim(); // → LONGITUD

    const lat = parseFloat(esteStr.replace(",", ".")); // ← Asegura punto decimal
    const lon = parseFloat(norteStr.replace(",", ".")); // ← Asegura punto decimal

    // ✅ CASO: Coordenadas manuales (lat/lon directo)
    if (!archivo && !isNaN(lat) && !isNaN(lon)) {
        // Crear o limpiar el contenedor del mapa
        const contenedor = document.getElementById("fc-seccion-mapa-2");
        contenedor.innerHTML = `
            <div style="background-color: white; border: 2px solid #ccc; border-radius: 10px; padding: 10px 15px; margin-bottom: 10px;">
                <div style="font-weight: bold; text-transform: uppercase; font-size: 16px;">COORDENADA INGRESADA</div>
                <div><strong>Latitud (Este):</strong> ${lat}, <strong>Longitud (Norte):</strong> ${lon}</div>
            </div>
            <div id="mapa-operario" style="width: 100%; height: 570px; border-radius: 10px;"></div>
        `;

        setTimeout(() => {
            const mapa = L.map('mapa-operario');

            L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
                maxZoom: 19,
                attribution: '© OpenStreetMap'
            }).addTo(mapa);

            L.circleMarker([lat, lon], {
                radius: 10,
                color: '#0077ff',
                weight: 3,
                fillColor: '#00ccff',
                fillOpacity: 0.8
            }).addTo(mapa)
            .bindPopup(`<b>Coordenada ingresada</b><br>Lat: ${lat.toFixed(6)}<br>Lon: ${lon.toFixed(6)}`)
            .openPopup();

            mapa.setView([lat, lon], 17);
        }, 0);

        return; // 👈 Salimos porque es coordenada manual
    }


    const lector = new FileReader();
    lector.onload = function (evt) {
        const data = new Uint8Array(evt.target.result);
        const workbook = XLSX.read(data, { type: 'array' });
        const hoja = workbook.Sheets[workbook.SheetNames[0]];

        // Convertimos a arreglo de arreglos (raw)
        let json = XLSX.utils.sheet_to_json(hoja, { header: 1 });

        // Eliminar columnas A y B (índices 0 y 1)
        json = json.map(fila => fila.slice(2));

        // Eliminar primeras 5 filas
        json = json.slice(5);

        // Obtener encabezados
        const headers = json[0];
        const registros = json.slice(1).map(fila => {
            const obj = {};
            headers.forEach((col, i) => {
                obj[col] = fila[i];
            });
            return obj;
        });

        datosFiltrados = registros;

        // Mostrar selector de fecha dinámicamente
        const contenedor = document.querySelector(".fc-opciones-operario");
        contenedor.innerHTML = `
            <label for="fecha-trabajada">Fecha trabajada:</label>
            <input type="date" id="fecha-trabajada">
            <div id="lista-operarios" style="margin-top: 10px;"></div>
        `;

        document.getElementById('fecha-trabajada').addEventListener('change', function () {
            const fechaSeleccionada = this.value; // formato: yyyy-mm-dd
            if (!fechaSeleccionada || datosFiltrados.length === 0) return;

            const empleados = datosFiltrados.filter(fila => {
                let valorFecha = fila["FECHA INI EJECUCION"];
                if (!valorFecha) return false;

                let fechaFormateada = "";

                // Si es número (número serial Excel)
                if (typeof valorFecha === "number") {
                    const fechaExcel = XLSX.SSF.parse_date_code(valorFecha);
                    const yyyy = fechaExcel.y;
                    const mm = String(fechaExcel.m).padStart(2, '0');
                    const dd = String(fechaExcel.d).padStart(2, '0');
                    fechaFormateada = `${yyyy}-${mm}-${dd}`;
                }
                // Si es texto (ej: "01/07/2025" o "1-7-2025")
                else if (typeof valorFecha === "string") {
                    const partes = valorFecha.split(/[\/\-]/);
                    if (partes.length === 3) {
                        const dd = partes[0].padStart(2, '0');
                        const mm = partes[1].padStart(2, '0');
                        const yyyy = partes[2];
                        fechaFormateada = `${yyyy}-${mm}-${dd}`;
                    }
                }

                return fechaFormateada === fechaSeleccionada;
            });

            const listaContenedor = document.getElementById('lista-operarios');
            listaContenedor.innerHTML = "";

            if (empleados.length === 0) {
                listaContenedor.textContent = "No se encontraron operarios para esa fecha.";
                return;
            }

            // Contar cantidad por operario
            const contador = {};
            empleados.forEach(fila => {
                const nombre = fila["OPERARIO"];
                if (!nombre) return;
                if (!contador[nombre]) {
                    contador[nombre] = 1;
                } else {
                    contador[nombre]++;
                }
            });

            const ul = document.createElement("ul");

            Object.keys(contador).forEach(op => {
            const li = document.createElement("li");
            li.style.display = "flex";
            li.style.justifyContent = "space-between";
            li.style.alignItems = "center";
            li.style.gap = "10px";

            // Texto clickeable (nombre del operario)
            const nombreSpan = document.createElement("span");
            nombreSpan.textContent = op;
            nombreSpan.style.flex = "1";
            nombreSpan.style.cursor = "pointer";
            
            nombreSpan.title = "Ver trabajos en el mapa";

            nombreSpan.addEventListener("click", () => {
                // Remover clase de todos los <li>
                document.querySelectorAll("#lista-operarios li").forEach(el => {
                    el.classList.remove("operario-seleccionado");
                });

                // Agregar clase al padre del span (el <li>)
                nombreSpan.parentElement.classList.add("operario-seleccionado");

                const trabajos = empleados.filter(f => f["OPERARIO"] === op);
                const pares = trabajos.map(f => ({
                    suministro: String(f["SUMINISTRO"] || "").trim(),
                    inspeccion: String(f["CODIGO INSPECCION PERDIDAS"] || "").trim()
                }));


                const mapaContenedor = document.getElementById("fc-seccion-mapa-2");

                let horaInicioGlobal = null;
                let horaFinGlobal = null;

                trabajos.forEach(f => {
                    const horaIni = f["HORA INI"];
                    const horaFin = f["HORA"];

                    if (typeof horaIni === "string" && typeof horaFin === "string") {
                        const [h1, m1] = horaIni.trim().split(":").map(Number);
                        const [h2, m2] = horaFin.trim().split(":").map(Number);

                        const inicio = new Date(0, 0, 0, h1, m1);
                        const fin = new Date(0, 0, 0, h2, m2);

                        if (!horaInicioGlobal || inicio < horaInicioGlobal) horaInicioGlobal = inicio;
                        if (!horaFinGlobal || fin > horaFinGlobal) horaFinGlobal = fin;
                    }
                });

                let horasTrabajadasTexto = "0 horas";

                if (horaInicioGlobal && horaFinGlobal) {
                    const diffMs = horaFinGlobal - horaInicioGlobal;
                    const totalMinutos = Math.floor(diffMs / 1000 / 60);

                    const horas = Math.floor(totalMinutos / 60);
                    const minutos = totalMinutos % 60;

                    horasTrabajadasTexto = `${horas} ${horas === 1 ? "hora" : "horas"} y ${minutos} ${minutos === 1 ? "minuto" : "minutos"}`;
                }
                
                // Calcular promedio por ejecución (solo duración > 0)
                let totalMinutosEjecucion = 0;
                let ejecucionesValidas = 0;

                trabajos.forEach(f => {
                    const horaIniStr = String(f["HORA INI"] || "").trim();
                    const horaFinStr = String(f["HORA"] || "").trim();

                    if (horaIniStr && horaFinStr) {
                        const [h1, m1] = horaIniStr.split(":").map(Number);
                        const [h2, m2] = horaFinStr.split(":").map(Number);

                        if (!isNaN(h1) && !isNaN(m1) && !isNaN(h2) && !isNaN(m2)) {
                            const ini = h1 * 60 + m1;
                            const fin = h2 * 60 + m2;

                            const duracion = fin - ini;
                            if (duracion > 0) {
                                totalMinutosEjecucion += duracion;
                                ejecucionesValidas++;
                            }
                        }
                    }
                });

                let promedioMinutos = ejecucionesValidas > 0
                    ? Math.round(totalMinutosEjecucion / ejecucionesValidas)
                    : 0;

                const promHoras = Math.floor(promedioMinutos / 60);
                const promMin = promedioMinutos % 60;

                const promTexto = promHoras > 0
                    ? `${promHoras} h ${promMin} min`
                    : `${promMin} min`;


                mapaContenedor.innerHTML = `
                    <div style="background-color: white; border: 2px solid #ccc; border-radius: 10px; padding: 10px 15px; margin-bottom: 10px;">
                        <div style="display: flex; justify-content: space-between; align-items: center;">
                            <div>
                                <div style="font-weight: bold; text-transform: uppercase; font-size: 16px;">${op}</div>
                                <div><strong>ACTIVIDAD:</strong> ${trabajos[0]?.ACTIVIDAD || "Sin dato"}</div>
                            </div>
                            <div style="text-align: right;">
                                <div><strong>Horas trabajadas:</strong> ${horasTrabajadasTexto}</div>
                                <div><strong>Prom. por ejecución:</strong> ${promTexto}</div>
                            </div>
                        </div>
                    </div>
                    <div id="mapa-operario" style="width: 100%; height: 570px; border-radius: 10px;"></div>
                `;


                setTimeout(() => {
                    const mapa = L.map('mapa-operario');

                    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
                        maxZoom: 19,
                        attribution: '© OpenStreetMap'
                    }).addTo(mapa);

                    const projUTM = "+proj=utm +zone=17 +south +ellps=WGS84 +datum=WGS84 +units=m +no_defs";
                    const projLatLon = "+proj=longlat +datum=WGS84 +no_defs";

                    const puntos = [];

                    const iconoVerde = L.icon({
                        iconUrl: 'https://cdn-icons-png.flaticon.com/512/190/190411.png', // Verde
                        iconSize: [30, 30],
                        iconAnchor: [30, 30]
                    });

                    const iconoCeleste = L.icon({
                        iconUrl: 'https://cdn-icons-png.flaticon.com/512/684/684908.png', // Celeste
                        iconSize: [30, 30],
                        iconAnchor: [30, 30]
                    });

                    trabajos.forEach((f, i) => {
                        let lat = f["LATITUD"];
                        let lon = f["LONGITUD"];

                        // Normalizar si vienen como string
                        if (typeof lat === "string") lat = lat.replace(",", ".").trim();
                        if (typeof lon === "string") lon = lon.replace(",", ".").trim();

                        lat = parseFloat(lat);
                        lon = parseFloat(lon);

                        // Si lat/lon no son válidos, usar coordenadas UTM
                        if (isNaN(lat) || isNaN(lon)) {
                            let este = f["ESTE"];
                            let norte = f["NORTE"];

                            if (typeof este === "string") este = este.replace(",", ".").trim();
                            if (typeof norte === "string") norte = norte.replace(",", ".").trim();

                            este = parseFloat(este);
                            norte = parseFloat(norte);

                            if (!isNaN(este) && !isNaN(norte)) {
                                const [convertedLon, convertedLat] = proj4(projUTM, projLatLon, [este, norte]);
                                lat = convertedLat;
                                lon = convertedLon;
                            }
                        }


                        if (!isNaN(lat) && !isNaN(lon)) {
                            puntos.push([lat, lon]);

                            const esInicio = i === 0;
                            const esFin = i === trabajos.length - 1;

                            const fillColor = (esInicio || esFin) ? '#7ad9ff' : '#49ff00';
                            const borderColor = (esInicio || esFin) ? '#49a1c3' : '#6eae6e';
                            const label = esInicio ? "Inicio" : (esFin ? "Fin" : "");

                            const marcador = L.circleMarker([lat, lon], {
                                radius: 6,
                                color: borderColor,
                                weight: 2,
                                fillColor: fillColor,
                                fillOpacity: 1
                            }).addTo(mapa)
                            .bindPopup(`<strong>${label}</strong><br>${f["NOMBRE"] || ""}<br>${f["CALLE2"] || ""}`);

                            // ✅ Evento al hacer clic en el marcador
                            marcador.on("click", () => {
                                // Remover resaltado de todas las tarjetas
                                document.querySelectorAll(".tarjeta-detalle").forEach(t => t.classList.remove("resaltada"));

                                // Aplicar resaltado a la tarjeta correspondiente
                                const idTarjeta = `tarjeta-${lat.toFixed(6)}-${lon.toFixed(6)}`;
                                const tarjeta = document.getElementById(idTarjeta);
                                if (tarjeta) {
                                    tarjeta.classList.add("resaltada");
                                    tarjeta.scrollIntoView({ behavior: "smooth", block: "center" }); // ← Opcional: desplazar a la tarjeta
                                }
                            });

                        }

                    });


                    if (puntos.length > 1) {
                        for (let i = 0; i < puntos.length - 1; i++) {
                            const p1 = puntos[i];
                            const p2 = puntos[i + 1];

                            let horaFin = trabajos[i]?.["HORA"]?.trim();
                            let horaIniSiguiente = trabajos[i + 1]?.["HORA INI"]?.trim();

                            let minutosDiferencia = 0;

                            if (horaFin && horaIniSiguiente && horaFin.includes(":") && horaIniSiguiente.includes(":")) {
                                const [h1, m1] = horaFin.split(":").map(Number);
                                const [h2, m2] = horaIniSiguiente.split(":").map(Number);

                                if (!isNaN(h1) && !isNaN(m1) && !isNaN(h2) && !isNaN(m2)) {
                                    const t1 = h1 * 60 + m1;
                                    const t2 = h2 * 60 + m2;
                                    minutosDiferencia = t2 - t1;
                                }
                            }

                            const esLineaRoja = minutosDiferencia > 60;
                            const colorLinea = esLineaRoja ? '#e74c3c' : '#4678a6';

                            const linea = L.polyline([p1, p2], {
                                color: colorLinea,
                                weight: esLineaRoja ? 4 : 1 // ← más gruesa si es roja
                            }).addTo(mapa);


                        }


                        const polylinePrincipal = L.polyline(puntos, {
                            color: "#00000000" // Invisible (usamos solo para el fitBounds)
                        }).addTo(mapa);

                        // Añadir flechas decorativas a la ruta general
                        L.polylineDecorator(polylinePrincipal, {
                            patterns: [
                                {
                                    offset: '2%',
                                    repeat: '4%',
                                    symbol: L.Symbol.arrowHead({
                                        pixelSize: 8,
                                        polygon: false,
                                        pathOptions: { stroke: true, color: '#c0392b', weight: 2 }
                                    })
                                }
                            ]
                        }).addTo(mapa);

                        mapa.fitBounds(polylinePrincipal.getBounds());

                    } else if (puntos.length === 1) {
                        mapa.setView(puntos[0], 17);
                    } else {
                        alert("Este operario no tiene coordenadas válidas.");
                    }
                }, 0); // Espera DOM render del contenedor

                // Crear contenedor inferior con scroll horizontal
                const detalleDiv = document.createElement("div");
                detalleDiv.id = "fc-mapa-detalle-operario";

                const fila = document.createElement("div");
                fila.className = "fila-detalle";

                // Crear tarjeta para cada punto
                trabajos.forEach((f, i) => {
                    let lat = f["LATITUD"];
                    let lon = f["LONGITUD"];

                    if (typeof lat === "string") lat = lat.replace(",", ".").trim();
                    if (typeof lon === "string") lon = lon.replace(",", ".").trim();

                    lat = parseFloat(lat);
                    lon = parseFloat(lon);

                    if (isNaN(lat) || isNaN(lon)) {
                        let este = f["ESTE"];
                        let norte = f["NORTE"];

                        if (typeof este === "string") este = este.replace(",", ".").trim();
                        if (typeof norte === "string") norte = norte.replace(",", ".").trim();

                        este = parseFloat(este);
                        norte = parseFloat(norte);

                        if (!isNaN(este) && !isNaN(norte)) {
                            const [convertedLon, convertedLat] = proj4(projUTM, projLatLon, [este, norte]);
                            lat = convertedLat;
                            lon = convertedLon;
                        }
                    }

                    if (!isNaN(lat) && !isNaN(lon)) {
                        const tarjeta = document.createElement("div");
                        tarjeta.className = "tarjeta-detalle";
                        tarjeta.id = `tarjeta-${lat.toFixed(6)}-${lon.toFixed(6)}`; // ← ID único usando coordenadas

                        const iconoGeo = document.createElement("div");
                        iconoGeo.className = "icono-circulo";
                        iconoGeo.innerHTML = `<i class="fas fa-map-marker-alt"></i>`;
                        iconoGeo.addEventListener("click", () => {
                            const suministro = f["SUMINISTRO"]?.toString().trim();
                            const codigoInspeccion = f["CODIGO INSPECCION PERDIDAS"]?.toString().trim();

                            // Crear ventana flotante
                            const ventana = document.createElement("div");
                            ventana.style.position = "fixed";
                            ventana.style.top = "50%";
                            ventana.style.left = "50%";
                            ventana.style.transform = "translate(-50%, -50%)";
                            ventana.style.zIndex = "9999";
                            ventana.style.background = "white";
                            ventana.style.border = "2px solid #ccc";
                            ventana.style.borderRadius = "10px";
                            ventana.style.padding = "20px";
                            ventana.style.width = "1000px";
                            ventana.style.height = "970px";
                            ventana.style.maxWidth = "1000px";
                            ventana.style.maxHeight = "970px";
                            ventana.style.overflowY = "auto";
                            ventana.style.boxShadow = "0 0 15px rgba(0,0,0,0.2)";

                            // Botón cerrar
                            const cerrarBtn = document.createElement("button");
                            cerrarBtn.textContent = "x";
                            cerrarBtn.style.position = "absolute";
                            cerrarBtn.style.top = "8px";
                            cerrarBtn.style.right = "8px";
                            cerrarBtn.style.fontSize = "22px";
                            cerrarBtn.style.fontWeight = "bold";
                            cerrarBtn.style.color = "black";     // ← X negra
                            cerrarBtn.style.background = "transparent"; // ← sin fondo
                            cerrarBtn.style.border = "none";     // ← sin borde
                            cerrarBtn.style.cursor = "pointer";  // ← cursor en forma de mano

                            cerrarBtn.addEventListener("click", () => {
                                ventana.remove();
                                overlay.remove();
                            });


                            // Texto
                            const direccion = `${f["URBA"] || ""} ${f["CALLE2"] || ""} ${f["NROMUNI"] || ""}`.trim();
                            const infoHTML = `
                                <div><strong>Suministro:</strong> ${suministro}</div>
                                <div style="margin-top: 5px;"><strong>Dirección:</strong> ${direccion}</div>
                                <div style="margin-top: 5px;">
                                    <strong>Hora Inicio:</strong> ${f["HORA INI"] || "-"} &nbsp;&nbsp;
                                    <strong>Hora Fin:</strong> ${f["HORA"] || "-"}
                                </div>
                                <div id="contenedor-carrusel" style="margin-top: 15px;"></div>
                            `;

                            ventana.innerHTML += infoHTML;
                            ventana.appendChild(cerrarBtn);
                            // Fondo oscuro
                            const overlay = document.createElement("div");
                            overlay.style.position = "fixed";
                            overlay.style.top = "0";
                            overlay.style.left = "0";
                            overlay.style.width = "100vw";
                            overlay.style.height = "100vh";
                            overlay.style.backgroundColor = "rgba(0, 0, 0, 0.6)";
                            overlay.style.zIndex = "9998";
                            overlay.id = "overlay-imagenes";

                            document.body.appendChild(overlay);

                            document.body.appendChild(ventana);

                            const contenedorCarrusel = ventana.querySelector("#contenedor-carrusel");
                            // Spinner HTML
                            contenedorCarrusel.innerHTML = `
                                <div id="spinner-carga" style="text-align: center; margin-top: 100px;">
                                    <div class="loader2"></div>
                                    <p>Cargando imágenes...</p>
                                </div>
                            `;

                            // Buscar imágenes por código
                            fetch("/buscar-multiples-coincidencias", {
                                method: "POST",
                                headers: { "Content-Type": "application/json" },
                                body: JSON.stringify({ pares })
                            })


                            .then(res => res.json())
                            .then(data => {
                                let imagenes = [];

                                if (Array.isArray(data.resultados)) {
                                    data.resultados.forEach(grupo => {
                                        if (grupo.subgrupos) {
                                            grupo.subgrupos.forEach(sg => {
                                                imagenes.push(...sg.imagenes.map(img => ({ carpeta: sg.carpeta, archivo: img })));
                                            });
                                        } else if (grupo.imagenes) {
                                            imagenes.push(...grupo.imagenes.map(img => ({ carpeta: grupo.carpeta, archivo: img })));
                                        }
                                    });
                                }

                                // Filtrar imágenes que contengan suministro o código de inspección
                                const coincidentes = imagenes.filter(img =>
                                    img.archivo.includes(suministro) || img.archivo.includes(codigoInspeccion)
                                );

                                const contenedorCarrusel = ventana.querySelector("#contenedor-carrusel");

                                if (coincidentes.length === 0) {
                                    contenedorCarrusel.innerHTML = "<p>No se encontraron imágenes.</p>";
                                    return;
                                }

                                let index = 0;

                                const carruselContenedor = document.createElement("div");
                                carruselContenedor.style.position = "relative";
                                carruselContenedor.style.width = "100%";
                                carruselContenedor.style.height = "100%";
                                carruselContenedor.style.display = "flex";
                                carruselContenedor.style.justifyContent = "center";
                                carruselContenedor.style.alignItems = "center";

                                // Imagen con tamaño fijo
                                const img = document.createElement("img");
                                img.src = `http://200.233.44.171/app_oraclesedalib/public/storage/images/ordenes/${coincidentes[0].carpeta}/${coincidentes[0].archivo}`;
                                img.style.width = "1000px";      // Tamaño fijo
                                img.style.height = "850px";     // Tamaño fijo
                                img.style.objectFit = "contain";
                                img.style.border = "1px solid #aaa";
                                img.style.borderRadius = "8px";
                                img.style.zIndex = "0";

                                // Flechas con posición fija
                                const btnIzq = document.createElement("button");
                                btnIzq.textContent = "❮";
                                btnIzq.style.position = "absolute";
                                btnIzq.style.left = "20px";
                                btnIzq.style.top = "50%";
                                btnIzq.style.transform = "translateY(-50%)";
                                btnIzq.style.fontSize = "32px";
                                btnIzq.style.padding = "10px 15px";
                                btnIzq.style.borderRadius = "50%";
                                btnIzq.style.border = "none";
                                btnIzq.style.background = "rgba(0, 0, 0, 0.5)";
                                btnIzq.style.color = "white";
                                btnIzq.style.cursor = "pointer";
                                btnIzq.style.zIndex = "2";
                                btnIzq.style.width = "80px";     // Ancho del botón
                                btnIzq.style.height = "80px";    // Alto del botón

                                btnIzq.onclick = () => {
                                    index = (index - 1 + coincidentes.length) % coincidentes.length;
                                    img.src = `http://200.233.44.171/app_oraclesedalib/public/storage/images/ordenes/${coincidentes[index].carpeta}/${coincidentes[index].archivo}`;
                                };

                                const btnDer = document.createElement("button");
                                btnDer.textContent = "❯";
                                btnDer.style.position = "absolute";
                                btnDer.style.right = "20px";
                                btnDer.style.top = "50%";
                                btnDer.style.transform = "translateY(-50%)";
                                btnDer.style.fontSize = "32px";
                                btnDer.style.padding = "10px 15px";
                                btnDer.style.borderRadius = "50%";
                                btnDer.style.border = "none";
                                btnDer.style.background = "rgba(0, 0, 0, 0.5)";
                                btnDer.style.color = "white";
                                btnDer.style.cursor = "pointer";
                                btnDer.style.zIndex = "2";
                                btnDer.style.width = "80px";     // Ancho del botón
                                btnDer.style.height = "80px";    // Alto del botón


                                btnDer.onclick = () => {
                                    index = (index + 1) % coincidentes.length;
                                    img.src = `http://200.233.44.171/app_oraclesedalib/public/storage/images/ordenes/${coincidentes[index].carpeta}/${coincidentes[index].archivo}`;
                                };

                                // Ensamblar carrusel
                                carruselContenedor.appendChild(btnIzq);
                                carruselContenedor.appendChild(img);
                                carruselContenedor.appendChild(btnDer);

                                contenedorCarrusel.innerHTML = "";
                                contenedorCarrusel.appendChild(carruselContenedor);

                            })
                            .catch(err => {
                                console.error("Error al buscar imágenes:", err);
                                const contenedorCarrusel = ventana.querySelector("#contenedor-carrusel");
                                contenedorCarrusel.innerHTML = "<p>Error al cargar imágenes.</p>";
                            });
                        });

                        const suministro = document.createElement("div");
                        suministro.textContent = f["SUMINISTRO"] || "-";
                        suministro.style.fontWeight = "bold";

                        const fecha = document.createElement("div");
                        fecha.textContent = f["FECHA INI EJECUCION"] || "-";

                        const horaIni = document.createElement("div");
                        horaIni.innerHTML = `Inicio: <strong>${f["HORA INI"] || "-"}</strong>`;

                        const horaFin = document.createElement("div");
                        horaFin.innerHTML = `Fin: <strong>${f["HORA"] || "-"}</strong>`;

                        tarjeta.appendChild(iconoGeo);
                        tarjeta.appendChild(suministro);
                        tarjeta.appendChild(fecha);
                        tarjeta.appendChild(horaIni);
                        tarjeta.appendChild(horaFin);

                        fila.appendChild(tarjeta);

                        if (i < trabajos.length - 1) {
                            const flecha = document.createElement("div");
                            flecha.className = "flecha-detalle";
                            flecha.innerHTML = `<i class="fas fa-arrow-right"></i>`;
                            fila.appendChild(flecha);
                        }
                    }
                });

                // Agregar fila al contenedor
                detalleDiv.appendChild(fila);

                // Agregar todo debajo del mapa
                document.getElementById("fc-seccion-mapa-2").appendChild(detalleDiv);

            });

            // Icono Excel (ventana flotante de detalle)
            const icono = document.createElement("span");
            icono.innerHTML = "📄";
            icono.style.cursor = "pointer";
            icono.title = "Ver detalle en tabla";

            icono.addEventListener("click", () => {
                const trabajos = empleados.filter(f => f["OPERARIO"] === op);

                const columnas = ["NOMBRE", "LOCALIDAD", "URBA", "CALLE2", "NROMUNI", "ACTIVIDAD"];
                const tabla = document.createElement("table");

                const thead = document.createElement("thead");
                const filaCabecera = document.createElement("tr");
                columnas.forEach(col => {
                    const th = document.createElement("th");
                    th.textContent = col;
                    filaCabecera.appendChild(th);
                });
                thead.appendChild(filaCabecera);
                tabla.appendChild(thead);

                const tbody = document.createElement("tbody");
                trabajos.forEach(f => {
                    const fila = document.createElement("tr");
                    columnas.forEach(col => {
                        const td = document.createElement("td");
                        td.textContent = f[col] || "";
                        fila.appendChild(td);
                    });
                    tbody.appendChild(fila);
                });
                tabla.appendChild(tbody);

                const contenedorTabla = document.getElementById("tabla-detalle-container");
                contenedorTabla.innerHTML = "";
                contenedorTabla.appendChild(tabla);
                document.getElementById("ventana-detalle").style.display = "flex";
            });

            // Cantidad
            const cantidad = document.createElement("span");
            cantidad.textContent = `${contador[op]} trabajos`;
            cantidad.style.fontWeight = "bold";

            // Ensamblar
            li.appendChild(nombreSpan);
            li.appendChild(cantidad);
            li.appendChild(icono);
            ul.appendChild(li);
        });


            listaContenedor.appendChild(ul);
        });
    };

    lector.readAsArrayBuffer(archivo);
}

let datosFiltradosPorCarga = {}; // Guardará los datos agrupados por CARGA
let mapaCarga;
let capaMarcadores;

function generarRutas() {
    const archivo = document.getElementById('cargador-mapa-2').files[0];
    if (!archivo) {
        alert("Por favor, sube un archivo Excel primero.");
        return;
    }

    const lector = new FileReader();
    lector.onload = function (evt) {
        const data = new Uint8Array(evt.target.result);
        const workbook = XLSX.read(data, { type: 'array' });
        const hoja = workbook.Sheets[workbook.SheetNames[0]];

        const registros = XLSX.utils.sheet_to_json(hoja, { defval: "" });

        if (registros.length === 0) {
            alert("El archivo no tiene datos.");
            return;
        }

        const normalizar = (texto) => texto ? texto.toString().trim().toUpperCase() : "";

        // Filtrar solo filas válidas
        const datosCarga = registros
            .filter(fila =>
                normalizar(fila["CARGA"]) !== "" &&
                fila["ORDEN"] !== "" &&
                fila["LATITUD"] !== "" &&
                fila["LONGITUD"] !== ""
            )
            .map(fila => ({
                carga: normalizar(fila["CARGA"]),
                orden: fila["ORDEN"],
                lat: parseFloat(String(fila["LATITUD"]).replace(",", ".")),
                lng: parseFloat(String(fila["LONGITUD"]).replace(",", ".")),
                NEX_CLI: fila["NEX_CLI"] || "",
                NEX_DIR: fila["NEX_DIR"] || "",
                NEX_MED: fila["NEX_MED"] || "",
                NEX_CIC: fila["NEX_CIC"] || "",
                NEX_NOM: fila["NEX_NOM"] || ""
            }));


        if (datosCarga.length === 0) {
            alert("No se encontraron datos con CARGA, ORDEN, LATITUD y LONGITUD.");
            return;
        }

        // Agrupar datos por carga
        datosFiltradosPorCarga = datosCarga.reduce((acc, fila) => {
            if (!acc[fila.carga]) acc[fila.carga] = [];
            acc[fila.carga].push(fila);
            return acc;
        }, {});

        const cargasUnicas = Object.keys(datosFiltradosPorCarga);

        // Mostrar lista de cargas en el panel
        const contenedor = document.querySelector(".fc-opciones-operario");
        contenedor.innerHTML = "<h4>CARGAS DISPONIBLES</h4>";

        const lista = document.createElement("ul");
        lista.style.listStyle = "none";
        lista.style.padding = "0";

        cargasUnicas.forEach(carga => {
            const li = document.createElement("li");
            li.textContent = carga;
            li.style.cursor = "pointer";
            li.style.padding = "8px 10px";
            li.style.marginBottom = "5px";
            li.style.background = "#f8f8f8";
            li.style.border = "1px solid #ccc";
            li.style.borderRadius = "6px";

            li.addEventListener("click", () => {
                mostrarMapaPorCarga(carga);
            });

            lista.appendChild(li);
        });

        contenedor.appendChild(lista);
    };

    lector.readAsArrayBuffer(archivo);
}

function mostrarMapaPorCarga(cargaSeleccionada) {
    const contenedorMapa = document.getElementById("fc-seccion-mapa-2");

    // Obtener puntos antes de renderizar el HTML
    const puntos = datosFiltradosPorCarga[cargaSeleccionada];
    if (!puntos || puntos.length === 0) {
        alert("No hay puntos para esta carga.");
        return;
    }

    // Si el mapa no existe, inicializarlo UNA SOLA VEZ
    if (!mapaCarga) {
        contenedorMapa.innerHTML = `
            <div style="background-color: white; border: 2px solid #ccc; border-radius: 10px; padding: 10px 15px; margin-bottom: 10px;">
                <div id="titulo-carga" style="font-size: 16px; text-transform: uppercase;">
                    <strong>CARGA SELECCIONADA:</strong> ${cargaSeleccionada}
                </div>
                <div id="cantidad-registros" style="font-size: 14px; color: #333; margin-top: 5px;">
                    <strong>CANTIDAD DE REGISTROS:</strong> ${puntos.length}
                </div>
            </div>
            <div id="mapa-carga" style="width: 100%; height: 680px; border-radius: 10px;"></div>
        
            <div style="text-align:center; margin-top:10px;">
                <button id="btn-generar-ruta" style="padding:10px 20px; background:#184875; color:white; border:none; border-radius:10px; font-size:14px; cursor:pointer;">
                    GENERAR RUTA
                </button>
            </div>

        `;

        mapaCarga = L.map('mapa-carga').setView([0, 0], 2);
        L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
            maxZoom: 19,
            attribution: '© OpenStreetMap'
        }).addTo(mapaCarga);
    } else {
        // Actualizar textos sin destruir el mapa
        document.getElementById("titulo-carga").innerHTML = `<strong>CARGA SELECCIONADA:</strong> ${cargaSeleccionada}`;
        document.getElementById("cantidad-registros").innerHTML = `<strong>CANTIDAD DE REGISTROS:</strong> ${puntos.length}`;
    }

    // Limpiar marcadores anteriores
    if (capaMarcadores) capaMarcadores.clearLayers();
    capaMarcadores = L.layerGroup().addTo(mapaCarga);

    const bounds = [];

    puntos.forEach(p => {
        // Crear marcador con círculo y texto centrado
        const iconHtml = `
            <div style="
                width: 30px;
                height: 30px;
                background-color: #007bff;
                border: 2px solid #004080;
                border-radius: 50%;
                display: flex;
                align-items: center;
                justify-content: center;
                color: white;
                font-weight: bold;
                font-size: 12px;">
                ${p.orden}
            </div>
        `;
        const icon = L.divIcon({
            html: iconHtml,
            className: '',
            iconSize: [30, 30]
        });

        L.marker([p.lat, p.lng], { icon }).addTo(capaMarcadores);
        bounds.push([p.lat, p.lng]);
    });

    if (bounds.length > 0) {
        mapaCarga.fitBounds(bounds, { padding: [20, 20] });
    }
}


// ✅ 2. Botón original: abre el modal
document.getElementById('boton-subir-mapa-2').addEventListener('click', function () {
    document.getElementById('modal-opciones').style.display = 'flex';
});

// ✅ 3. Botón del modal: ejecuta la lógica
document.getElementById('btn-monitoreo-operario').addEventListener('click', function () {
    document.getElementById('modal-opciones').style.display = 'none';
    iniciarMonitoreoOperario();
});

// Botón: GENERAR RUTAS
document.getElementById('btn-generar-rutas').addEventListener('click', function () {
    document.getElementById('modal-opciones').style.display = 'none';

    // Mostrar spinner
    document.getElementById('spinner-mapa').style.display = 'block';

    // Ejecutar generarRutas después de permitir que el navegador pinte el spinner
    setTimeout(() => {
        try {
            generarRutas(); // tu función de generación de rutas
        } catch (err) {
            console.error("Error al generar rutas:", err);
        } finally {
            document.getElementById('spinner-mapa').style.display = 'none';
        }
    }, 50); // 50 ms es suficiente
});

// Cerrar modal
function cerrarModal() {
    document.getElementById('modal-pdf').style.display = 'none';
}

// Evento botón GENERAR RUTA
document.addEventListener("click", function (e) {
    if (e.target && e.target.id === "btn-generar-ruta") {

        // Mostrar spinner
        document.getElementById('spinner-mapa').style.display = 'block';

        // Ejecutar la generación del PDF después de que el navegador pinte el spinner
        setTimeout(async () => {
            try {
                await generarPDFTodasLasCargas(); // función que genera el PDF
            } catch (err) {
                console.error("Error al generar PDF:", err);
            } finally {
                // Ocultar spinner cuando termine
                document.getElementById('spinner-mapa').style.display = 'none';
            }
        }, 50); // 50ms es suficiente para que se renderice el spinner
    }
});


async function generarPDFTodasLasCargas() {
    const { jsPDF } = window.jspdf;
    const pdf = new jsPDF({ orientation: 'landscape', unit: 'pt', format: 'a4' });

    const cargas = Object.keys(datosFiltradosPorCarga);

    const imgWidth = 1280; // resolución solicitada a Mapbox
    const imgHeight = 1280;

    for (let i = 0; i < cargas.length; i++) {
        const carga = cargas[i];
        const puntos = datosFiltradosPorCarga[carga];

        // ✅ 1. Calcular bounding box base
        const bboxCoords = calcularBoundingBox(puntos);

        // ✅ 2. Ajustar bbox para que coincida con la proporción de la imagen
        const bboxAjustado = ajustarBBoxParaAspectRatio(bboxCoords, imgWidth, imgHeight);
        console.log(`Carga ${carga} - BBox ajustado:`, bboxAjustado);

        // ✅ 3. Descargar imagen desde Mapbox usando bbox ajustado
        let base64Mapa;
        try {
            base64Mapa = await getMapboxImageByBounds(bboxAjustado, imgWidth, imgHeight);
        } catch (err) {
            console.error(`Error descargando mapa para carga ${carga}:`, err);
            continue; // saltamos esta carga si falla
        }

        if (i > 0) pdf.addPage();

        // ✅ 4. Insertar mapa en el PDF
        const pageWidth = pdf.internal.pageSize.getWidth();
        const pageHeight = pdf.internal.pageSize.getHeight();
        pdf.addImage(base64Mapa, "PNG", 0, 0, pageWidth, pageHeight);

        // Título sobre el mapa
        pdf.setFontSize(18);
        pdf.setTextColor(0, 0, 0); // Negro
        pdf.setFont("helvetica", "bold"); // Negrita
        pdf.text(`Mapa de CARGA: ${carga}`, 40, 40);


        // ✅ 5. Dibujar puntos ajustados al bbox corregido
        puntos.forEach((p, index) => {
            const lat = Number(p.lat);
            const lng = Number(p.lng);

            const coords = latLngToPixel(lat, lng, bboxAjustado, imgWidth, imgHeight);
            const px = (coords.x / imgWidth) * pageWidth;
            const py = (coords.y / imgHeight) * pageHeight;

            console.log(`Punto ${p.orden} (${lat}, ${lng}) -> px:${px}, py:${py}`);

            const hue = (index * 40) % 360;
            const rgb = hslToRgb(hue / 360, 0.7, 0.5);
            pdf.setFillColor(rgb[0], rgb[1], rgb[2]);
            pdf.circle(px, py, 6, 'F');

            // Texto sobre el punto
            pdf.setTextColor(255, 255, 255);
            pdf.setFontSize(8);
            const text = p.orden.toString();
            const textWidth = pdf.getTextWidth(text);
            pdf.text(text, px - textWidth / 2, py + 3);
        });

        // ✅ 6. Página 2: Tabla con detalles
        pdf.addPage();
        pdf.setFontSize(16);
        pdf.setTextColor(0, 0, 0);
        pdf.text(`Detalle de CARGA: ${carga}`, 40, 40);

        const columnas = ["NEX_CLI", "NEX_DIR", "NEX_MED", "NEX_CIC", "NEX_NOM", "CARGA", "ORDEN"];
        const filas = puntos.map(p => [
            p.NEX_CLI || "",
            p.NEX_DIR || "",
            p.NEX_MED || "",
            p.NEX_CIC || "",
            p.NEX_NOM || "",
            p.carga || "",
            p.orden || ""
        ]);

        pdf.autoTable({
            startY: 60,
            head: [columnas],
            body: filas,
            theme: 'striped',
            styles: { fontSize: 8 }
        });
    }

    const pdfUrl = pdf.output('bloburl');
    document.getElementById('visor-pdf').src = pdfUrl;
    document.getElementById('modal-pdf').style.display = 'flex';
}

/* ---------- FUNCIONES AUXILIARES ---------- */
function calcularBoundingBox(puntos) {
    let minLat = Infinity, maxLat = -Infinity;
    let minLng = Infinity, maxLng = -Infinity;

    puntos.forEach(p => {
        const lat = parseFloat(p.lat || p.LATITUD);
        const lng = parseFloat(p.lng || p.LONGITUD);
        if (!isNaN(lat) && !isNaN(lng)) {
            if (lat < minLat) minLat = lat;
            if (lat > maxLat) maxLat = lat;
            if (lng < minLng) minLng = lng;
            if (lng > maxLng) maxLng = lng;
        }
    });

    // Convertir a Mercator
    const sw = latLngToMercator(minLat, minLng);
    const ne = latLngToMercator(maxLat, maxLng);

    return {
        minX: sw.x,
        minY: sw.y,
        maxX: ne.x,
        maxY: ne.y
    };
}


// ✅ Ajuste del BBox para mantener proporción correcta con la imagen solicitada
function ajustarBBoxParaAspectRatio(bbox, imgWidth, imgHeight) {
    let minX = bbox.minX, maxX = bbox.maxX, minY = bbox.minY, maxY = bbox.maxY;
    const spanX = maxX - minX;
    const spanY = maxY - minY;

    const bboxAspect = spanX / spanY;
    const imgAspect = imgWidth / imgHeight;

    if (bboxAspect > imgAspect) {
        // bbox más ancho → expandir Y
        const newSpanY = spanX / imgAspect;
        const extra = (newSpanY - spanY) / 2;
        minY -= extra;
        maxY += extra;
    } else {
        // bbox más alto → expandir X
        const newSpanX = spanY * imgAspect;
        const extra = (newSpanX - spanX) / 2;
        minX -= extra;
        maxX += extra;
    }

    const swDeg = mercatorToLatLng(minX, minY);
    const neDeg = mercatorToLatLng(maxX, maxY);

    return {
        minX, maxX, minY, maxY,
        minLat: swDeg.lat, minLng: swDeg.lng,
        maxLat: neDeg.lat, maxLng: neDeg.lng
    };
}

// ✅ Descargar imagen de MAPBOX usando bbox ajustado
async function getMapboxImageByBounds(bbox, width = 1280, height = 1280) {
    const token = "pk.eyJ1IjoianVsaW9hbGRhaXIxNSIsImEiOiJjbWVybmluZnIwODZkMmlvYjE1eXFtbjd5In0.0ZyKo-JHlHZ26_L1NwTiSw";
    const url = `https://api.mapbox.com/styles/v1/mapbox/streets-v11/static/[${bbox.minLng},${bbox.minLat},${bbox.maxLng},${bbox.maxLat}]/${width}x${height}?access_token=${token}`;

    const response = await fetch(url);
    if (!response.ok) throw new Error("Error descargando mapa de Mapbox");
    const blob = await response.blob();

    return new Promise((resolve) => {
        const reader = new FileReader();
        reader.onloadend = () => resolve(reader.result);
        reader.readAsDataURL(blob);
    });
}

// ✅ Conversión lat/lng a pixel
function latLngToPixel(lat, lng, bbox, imgWidth, imgHeight) {
    const p = latLngToMercator(lat, lng);
    const spanX = (bbox.maxX - bbox.minX) || 1;
    const spanY = (bbox.maxY - bbox.minY) || 1;

    const x = ((p.x - bbox.minX) / spanX) * imgWidth;
    const y = ((bbox.maxY - p.y) / spanY) * imgHeight; // invertimos Y
    return { x, y };
}

// ✅ Conversión HSL a RGB
function hslToRgb(h, s, l) {
    let r, g, b;
    if (s === 0) {
        r = g = b = l;
    } else {
        const hue2rgb = (p, q, t) => {
            if (t < 0) t += 1;
            if (t > 1) t -= 1;
            if (t < 1 / 6) return p + (q - p) * 6 * t;
            if (t < 1 / 2) return q;
            if (t < 2 / 3) return p + (q - p) * (2 / 3 - t) * 6;
            return p;
        };
        const q = l < 0.5 ? l * (1 + s) : l + s - l * s;
        const p = 2 * l - q;
        r = hue2rgb(p, q, h + 1 / 3);
        g = hue2rgb(p, q, h);
        b = hue2rgb(p, q, h - 1 / 3);
    }
    return [Math.round(r * 255), Math.round(g * 255), Math.round(b * 255)];
}

// ✅ Proyección Mercator
const RADIUS = 6378137.0;
function latLngToMercator(lat, lng) {
    const x = RADIUS * lng * Math.PI / 180.0;
    const y = RADIUS * Math.log(Math.tan(Math.PI / 4 + (lat * Math.PI / 360)));
    return { x, y };
}
function mercatorToLatLng(x, y) {
    const lng = (x / RADIUS) * 180.0 / Math.PI;
    const lat = (2 * Math.atan(Math.exp(y / RADIUS)) - Math.PI / 2) * 180.0 / Math.PI;
    return { lat, lng };
}


document.getElementById("cerrar-ventana").addEventListener("click", () => {
    document.getElementById("ventana-detalle").style.display = "none";
});

document.getElementById("cerrar-detalle").addEventListener("click", () => {
    document.getElementById("ventana-flotante-detalle").style.display = "none";
});


// ============================================================================
// MÓDULO RENOMBRADO INTELIGENTE DE FICHAS (COMUNICACIONES / CATASTRO)
// ============================================================================
(function initModuloRenombrado() {
    const form = document.getElementById('renombrar-form');
    if (!form) return;

    const selectActividad = document.getElementById('renombrar-actividad-select');
    const cardsActividad = document.querySelectorAll('#renombrado .renom-activity-card');
    const reglaActivaEl = document.getElementById('renom-regla-activa');
    const inputRuta = document.getElementById('actividad-input');
    const btnLimpiar = document.getElementById('btn-limpiar-ruta');
    const btnRenombrar = document.getElementById('btn-renombrar_1');
    const resultadosDiv = document.getElementById('resultado-log');
    const kpiGrid = document.getElementById('renom-kpi-grid');
    const toolbar = document.getElementById('renom-toolbar');
    const filterPills = document.querySelectorAll('#renom-filter-pills .renom-pill');
    const searchInput = document.getElementById('renom-search-input');
    const btnExportExcel = document.getElementById('btn-exportar-renom-excel');

    let filasActuales = [];
    let filtroActivo = 'ALL';
    let actividadActual = selectActividad ? selectActividad.value : 'COMUNICACIONES';

    const escapeHtml = (str) => String(str || '')
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;');

    const actualizarTextoRegla = (act) => {
        if (!reglaActivaEl) return;
        if (act === 'CATASTRO') {
            reglaActivaEl.innerHTML = '<i class="fas fa-info-circle"></i> <strong>CATASTRO:</strong> Barras y manuscrito en cabecera sin P · Duplicados con consecutivo (<strong>_2</strong>, <strong>_3</strong>...).';
        } else {
            reglaActivaEl.innerHTML = '<i class="fas fa-info-circle"></i> <strong>COMUNICACIONES:</strong> Barras e impreso (7 u 11 díg.) sin P · Manuscritos terminan en <strong>P</strong>.';
        }
    };

    cardsActividad.forEach(card => {
        card.addEventListener('click', () => {
            const act = card.dataset.actividad || 'COMUNICACIONES';
            actividadActual = act;
            if (selectActividad) selectActividad.value = act;
            cardsActividad.forEach(c => {
                const activo = c === card;
                c.classList.toggle('is-active', activo);
                c.setAttribute('aria-pressed', activo ? 'true' : 'false');
            });
            actualizarTextoRegla(act);
        });
    });

    if (btnLimpiar && inputRuta) {
        btnLimpiar.addEventListener('click', () => {
            inputRuta.value = '';
            inputRuta.focus();
        });
    }

    const clasificarFila = (log) => {
        const tipo = (log.tipo || '').toUpperCase();
        if (tipo === 'EXITO' || tipo === 'CONSECUTIVO') return 'SUCCESS';
        if (tipo === 'YA_RENOMBRADO') return 'YA_RENOMBRADO';
        if (tipo === 'ILEGIBLE') return 'ILEGIBLE';
        if (tipo === 'DUPLICADO' || tipo === 'ERROR') return 'ERROR';
        if (log.status === 'SUCCESS') return 'SUCCESS';
        if (log.status === 'ERROR' || log.status === 'WARNING') return 'ERROR';
        return 'INFO';
    };

    const obtenerBadge = (log) => {
        const tipo = (log.tipo || '').toUpperCase();
        if (tipo === 'CONSECUTIVO') {
            return `<span class="renom-badge b-consecutivo"><i class="fas fa-copy"></i> CONSECUTIVO #${log.consecutivo || 2}</span>`;
        }
        if (tipo === 'EXITO' || log.status === 'SUCCESS') {
            return '<span class="renom-badge b-exito"><i class="fas fa-check"></i> ÉXITO</span>';
        }
        if (tipo === 'YA_RENOMBRADO') {
            return '<span class="renom-badge b-ya"><i class="fas fa-shield-alt"></i> YA RENOMBRADO</span>';
        }
        if (tipo === 'ILEGIBLE') {
            return '<span class="renom-badge b-ilegible"><i class="fas fa-eye-slash"></i> ILEGIBLE</span>';
        }
        if (tipo === 'DUPLICADO') {
            return '<span class="renom-badge b-error"><i class="fas fa-clone"></i> DUPLICADO</span>';
        }
        return `<span class="renom-badge b-error"><i class="fas fa-times-circle"></i> ${escapeHtml(log.status || 'ERROR')}</span>`;
    };

    const renderizarTabla = () => {
        const termino = (searchInput ? searchInput.value : '').trim().toLowerCase();
        const filtradas = filasActuales.filter(item => {
            if (filtroActivo !== 'ALL' && clasificarFila(item) !== filtroActivo) {
                return false;
            }
            if (termino) {
                const texto = `${item.archivo_origen || ''} ${item.archivo_destino || ''} ${item.metodo || ''} ${item.message || ''}`.toLowerCase();
                return texto.includes(termino);
            }
            return true;
        });

        if (filtradas.length === 0) {
            resultadosDiv.innerHTML = `
                <div class="renom-empty-state">
                    <div class="renom-empty-icon"><i class="fas fa-filter"></i></div>
                    <h3>Sin coincidencias</h3>
                    <p>No hay registros que coincidan con el filtro o búsqueda actual.</p>
                </div>`;
            return;
        }

        const filasHtml = filtradas.map((log, idx) => {
            const origen = log.archivo_origen ? `<span class="renom-mono">${escapeHtml(log.archivo_origen)}</span>` : '—';
            const destino = log.archivo_destino
                ? `<span class="renom-dest-code ${log.tipo === 'CONSECUTIVO' ? 'is-consecutivo' : ''}">${escapeHtml(log.archivo_destino)}</span>`
                : '<span style="color:#94a3b8;">—</span>';
            const detalle = log.metodo
                ? `<span class="renom-method-chip">${escapeHtml(log.metodo)}</span>`
                : `<span>${escapeHtml(log.message)}</span>`;
            const mostrarMensajeCompleto = !log.archivo_origen;

            return `
                <tr>
                    <td style="color:#94a3b8;font-weight:600;">${idx + 1}</td>
                    <td>${obtenerBadge(log)}</td>
                    <td>${mostrarMensajeCompleto ? escapeHtml(log.message) : origen}</td>
                    <td>${mostrarMensajeCompleto ? '—' : destino}</td>
                    <td>${mostrarMensajeCompleto ? '' : detalle}</td>
                </tr>`;
        }).join('');

        resultadosDiv.innerHTML = `
            <table class="renom-table">
                <thead>
                    <tr>
                        <th style="width:48px;">#</th>
                        <th style="width:165px;">Estado</th>
                        <th>Archivo Original</th>
                        <th>Nuevo Nombre</th>
                        <th>Método / Detalle</th>
                    </tr>
                </thead>
                <tbody>${filasHtml}</tbody>
            </table>`;
    };

    filterPills.forEach(pill => {
        pill.addEventListener('click', () => {
            filtroActivo = pill.dataset.filter || 'ALL';
            filterPills.forEach(p => p.classList.toggle('is-active', p === pill));
            renderizarTabla();
        });
    });

    if (searchInput) {
        searchInput.addEventListener('input', renderizarTabla);
    }

    if (btnExportExcel) {
        btnExportExcel.addEventListener('click', () => {
            if (!filasActuales.length || typeof XLSX === 'undefined') return;
            const rows = filasActuales.map((log, i) => ({
                '#': i + 1,
                'Actividad': actividadActual,
                'Estado': log.tipo || log.status || '',
                'Archivo Original': log.archivo_origen || '',
                'Nuevo Nombre': log.archivo_destino || '',
                'Método': log.metodo || '',
                'Detalle': log.message || ''
            }));
            const ws = XLSX.utils.json_to_sheet(rows);
            const wb = XLSX.utils.book_new();
            XLSX.utils.book_append_sheet(wb, ws, 'Renombrado');
            const fecha = new Date().toISOString().slice(0, 10);
            XLSX.writeFile(wb, `Reporte_Renombrado_${actividadActual}_${fecha}.xlsx`);
        });
    }

    form.addEventListener('submit', async function() {
        const inputPath = inputRuta ? inputRuta.value.trim() : '';
        actividadActual = selectActividad ? selectActividad.value : 'COMUNICACIONES';

        if (!inputPath) {
            if (kpiGrid) kpiGrid.style.display = 'none';
            if (toolbar) toolbar.style.display = 'none';
            resultadosDiv.innerHTML = `
                <div class="renom-empty-state">
                    <div class="renom-empty-icon" style="background:#fef2f2;color:#dc2626;"><i class="fas fa-folder-minus"></i></div>
                    <h3>Ruta requerida</h3>
                    <p>Ingresa la ruta local de la carpeta con las fichas escaneadas antes de iniciar.</p>
                </div>`;
            if (inputRuta) inputRuta.focus();
            return;
        }

        if (btnRenombrar) {
            btnRenombrar.disabled = true;
            btnRenombrar.innerHTML = '<i class="fas fa-spinner fa-spin"></i><span>PROCESANDO...</span>';
        }
        if (kpiGrid) kpiGrid.style.display = 'none';
        if (toolbar) toolbar.style.display = 'none';
        resultadosDiv.innerHTML = `
            <div class="renom-loading-state">
                <div class="renom-empty-icon"><i class="fas fa-microchip fa-pulse"></i></div>
                <h3>Analizando fichas de ${escapeHtml(actividadActual)}...</h3>
                <p>Ejecutando detección de códigos de barras, reconstrucción 1D y reconocimiento OCR.</p>
                <div class="renom-progress-track"><div class="renom-progress-bar"></div></div>
            </div>`;

        try {
            const response = await fetch('/renombrar', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ path: inputPath, actividad: actividadActual })
            });

            const resultados = await response.json();

            const resumenItem = resultados.find(r => r.tipo === 'RESUMEN' && r.resumen);
            filasActuales = resultados.filter(r => r.tipo !== 'INICIO' && r.tipo !== 'RESUMEN');

            // Actualizar KPIs
            if (resumenItem && resumenItem.resumen && kpiGrid) {
                const r = resumenItem.resumen;
                document.getElementById('kpi-renombrados').textContent = r.renombrados;
                document.getElementById('kpi-ya-renombrados').textContent = r.ya_renombrados;
                document.getElementById('kpi-ilegibles').textContent = r.ilegibles;
                document.getElementById('kpi-errores').textContent = r.errores;

                const partes = [`Barras: ${r.por_barras}`];
                if (r.por_ocr_impreso) partes.push(`Impreso: ${r.por_ocr_impreso}`);
                if (r.por_ocr_manuscrito) partes.push(`Mano: ${r.por_ocr_manuscrito}`);
                if (r.con_consecutivo) partes.push(`Consec.: ${r.con_consecutivo}`);
                document.getElementById('kpi-desglose').textContent = partes.join(' · ');
                kpiGrid.style.display = 'grid';
            }

            // Actualizar contadores de filtros
            const cSuccess = filasActuales.filter(x => clasificarFila(x) === 'SUCCESS').length;
            const cYa = filasActuales.filter(x => clasificarFila(x) === 'YA_RENOMBRADO').length;
            const cIlegible = filasActuales.filter(x => clasificarFila(x) === 'ILEGIBLE').length;
            const cError = filasActuales.filter(x => clasificarFila(x) === 'ERROR').length;

            const setCnt = (id, val) => { const el = document.getElementById(id); if (el) el.textContent = val; };
            setCnt('cnt-all', filasActuales.length);
            setCnt('cnt-success', cSuccess);
            setCnt('cnt-ya', cYa);
            setCnt('cnt-ilegible', cIlegible);
            setCnt('cnt-error', cError);

            filtroActivo = 'ALL';
            filterPills.forEach(p => p.classList.toggle('is-active', p.dataset.filter === 'ALL'));
            if (searchInput) searchInput.value = '';
            if (toolbar) toolbar.style.display = filasActuales.length ? 'flex' : 'none';

            renderizarTabla();
        } catch (error) {
            resultadosDiv.innerHTML = `
                <div class="renom-empty-state">
                    <div class="renom-empty-icon" style="background:#fef2f2;color:#dc2626;"><i class="fas fa-plug"></i></div>
                    <h3>Error de conexión</h3>
                    <p>Ocurrió un error al conectar con el servidor: ${escapeHtml(error.message)}</p>
                </div>`;
        } finally {
            if (btnRenombrar) {
                btnRenombrar.disabled = false;
                btnRenombrar.innerHTML = '<i class="fas fa-wand-magic-sparkles"></i><span>RENOMBRAR</span>';
            }
        }
    });
})();


function showMainTab(tabId) {
            // Oculta todos los contenidos de las pestañas principales
            const tabContents = document.querySelectorAll('.main-tab-content');
            tabContents.forEach(content => {
                content.classList.remove('active');
            });

            // Muestra el contenido de la pestaña seleccionada
            document.getElementById(tabId).classList.add('active');

            // Actualiza el estado activo de los botones de las pestañas
            const tabButtons = document.querySelectorAll('.main-tab-button');
            tabButtons.forEach(button => {
                button.classList.remove('active');
            });
            // Busca el botón que corresponde al tabId y lo marca como activo
            const activeButton = document.querySelector(`.main-tab-button[onclick="showMainTab('${tabId}')"]`);
            if (activeButton) {
                activeButton.classList.add('active');
            }
        }

        // Asegurarse de que al cargar la página se muestre la primera pestaña activa
        document.addEventListener('DOMContentLoaded', () => {
            showMainTab('asignacion-tab-content');
        });


// ----------------------------------------------------------------------
// 1. VARIABLES GLOBALES
// ----------------------------------------------------------------------
// Almacena los datos previsualizados (común para Carga y Trabajo Diario)
let previewData = [];
// Lee el valor inicial de la acción al cargar el script
let currentAction = document.getElementById('accion-asignacion')?.value || 'subir-carga'; 

// ----------------------------------------------------------------------
// 2. FUNCIONES DE UTILIDAD Y CONTROLADORAS
// ----------------------------------------------------------------------

/** Actualiza dinámicamente las cabeceras de la tabla de previsualización. */
function updatePreviewTableHeaders(headersArray) {
    const tableHead = document.querySelector('#preview-asignacion-table thead tr');
    if (tableHead) {
        tableHead.innerHTML = '';
        headersArray.forEach(headerText => {
            const th = document.createElement('th');
            th.textContent = headerText;
            tableHead.appendChild(th);
        });
    }
}

/** Gestiona el cambio en el selector de acción. */
function changeAction() {
    const accionSelect = document.getElementById('accion-asignacion');
    const tableBody = document.querySelector('#preview-asignacion-table tbody');

    currentAction = accionSelect ? accionSelect.value : 'subir-carga';
    
    if (tableBody) tableBody.innerHTML = '';
    previewData = [];         
    
    // Adaptar las cabeceras al cambiar la acción
    if (currentAction === 'subir-carga') {
         updatePreviewTableHeaders(['Suministro', 'Dirección', 'Actividad', 'Operario']);
    } else if (currentAction === 'subir-trabajo-diario') {
         updatePreviewTableHeaders(['NEX CLI', 'Material', 'Cantidad', 'Operario', 'Descripción Nuevo', 'Estado']);
    } else {
         updatePreviewTableHeaders([]);
    }
}

/** Controlador para el botón SUBIR (Previsualización). */
function handleUpload() {
    if (currentAction === 'subir-carga') {
        uploadCarga();
    } else if (currentAction === 'subir-trabajo-diario') {
        uploadTrabajoDiario();
    } else {
        alert('Por favor, selecciona una acción válida (Subir Carga o Subir Trabajo Diario).');
    }
}

/** Controlador para el botón GUARDAR (Envío al backend). */
function handleSave() {
    if (previewData.length === 0) {
        alert('No hay datos cargados para guardar. Sube y previsualiza un archivo primero.');
        return;
    }
    
    if (currentAction === 'subir-carga') {
        saveCarga();
    } else if (currentAction === 'subir-trabajo-diario') {
        saveTrabajoDiario();
    } else {
        alert('No se puede guardar. Selecciona una acción primero.');
    }
}

// ----------------------------------------------------------------------
// 3. LÓGICA ESPECÍFICA: SUBIR CARGA (Planificación)
// ----------------------------------------------------------------------

function uploadCarga() {
    const fileInput = document.getElementById('seleccionar-archivo');
    const file = fileInput.files[0];
    const tableBody = document.querySelector('#preview-asignacion-table tbody');
    
    tableBody.innerHTML = '';
    previewData = [];

    if (!file) {
        alert('Por favor, selecciona un archivo Excel.');
        return;
    }

    const reader = new FileReader();

    reader.onload = function(e) {
        const data = new Uint8Array(e.target.result);
        const workbook = XLSX.read(data, { type: 'array' });
        const worksheet = workbook.Sheets[workbook.SheetNames[0]];
        const rawData = XLSX.utils.sheet_to_json(worksheet, { header: 1 });

        if (rawData.length <= 1) { 
            alert('El archivo Excel está vacío o solo contiene cabeceras.');
            return;
        }

        const headers = rawData[0];
        const dataRows = rawData.slice(1);

        // Mapeo: [Cabecera del Excel] -> [Nombre de la columna en la DB]
        const headerMapping = {
            'NEX CLI': 'suministro',
            'NEX DIR': 'direccion',
            'DESCRIPCION NUEVO': 'actividad',
            'NOMBRE OPERADOR': 'operario'
        };
        
        const headerIndices = {};
        
        // Mapear los nombres de las columnas del Excel a sus índices
        Object.keys(headerMapping).forEach(excelHeader => {
            const index = headers.findIndex(h => h && h.toUpperCase().trim() === excelHeader.toUpperCase().trim());
            if (index !== -1) {
                headerIndices[excelHeader] = index;
            }
        });
        
        // Verificar que las 4 columnas mínimas existan
        if (Object.keys(headerIndices).length < 4) {
             alert('Error: El archivo Excel no contiene todas las columnas requeridas para CARGA DÍA (NEX CLI, NEX DIR, DESCRIPCION NUEVO, NOMBRE OPERADOR).');
             return;
        }

        // Procesar y previsualizar
        dataRows.forEach(row => {
            const rowData = {};
            const tableRow = document.createElement('tr');
            
            // Extraer solo las columnas requeridas y construir la fila de previsualización
            let columnsExtracted = 0;
            Object.keys(headerMapping).forEach(excelHeader => {
                const dbKey = headerMapping[excelHeader];
                const colIndex = headerIndices[excelHeader];
                const cellValue = (colIndex !== undefined && row[colIndex] !== undefined) ? row[colIndex] : ''; 
                
                rowData[dbKey] = cellValue.toString().trim(); 
                columnsExtracted++;

                const tableCell = document.createElement('td');
                tableCell.textContent = rowData[dbKey];
                tableRow.appendChild(tableCell);
            });
            
            if (columnsExtracted > 0) { // Solo si se extrajo algo
                tableBody.appendChild(tableRow);
                previewData.push(rowData);
            }
        });

        alert(`Previsualización cargada con ${previewData.length} filas.`);
    };

    reader.readAsArrayBuffer(file);
}

async function saveCarga() {
    if (previewData.length === 0) return alert('No hay datos para guardar.');
    
    const fechaEjecutar = document.getElementById('fecha-ejecutar').value;
    if (!fechaEjecutar) return alert('Por favor, selecciona una Fecha a Ejecutar.');

    const payload = {
        fecha_ejecutar: fechaEjecutar,
        cargas: previewData
    };
    
    try {
        const response = await fetch('/api/guardar_carga_dia', { // Endpoint de Flask para CargaDia
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });

        const result = await response.json();

        if (response.ok) {
            alert(`¡Éxito! ${result.count} registros guardados en carga_dia (Planificación).`);
            // Limpiar
            document.querySelector('#preview-asignacion-table tbody').innerHTML = '';
            previewData = [];
            document.getElementById('seleccionar-archivo').value = '';
        } else {
            alert(`Error al guardar: ${result.error || 'Ocurrió un error en el servidor.'}`);
        }
    } catch (error) {
        console.error('Error de red al guardar:', error);
        alert('Error de conexión al intentar guardar los datos.');
    }
}

// ----------------------------------------------------------------------
// 4. LÓGICA ESPECÍFICA: SUBIR TRABAJO DIARIO (Ejecución)
// ----------------------------------------------------------------------

function uploadTrabajoDiario() {
    const fileInput = document.getElementById('seleccionar-archivo');
    const file = fileInput.files[0];
    const tableBody = document.querySelector('#preview-asignacion-table tbody');

    tableBody.innerHTML = '';
    previewData = [];

    if (!file) {
        alert('Por favor, selecciona un archivo Excel.');
        return;
    }

    const reader = new FileReader();

    reader.onload = function(e) {
        const data = new Uint8Array(e.target.result);
        const workbook = XLSX.read(data, { type: 'array' });
        const worksheet = workbook.Sheets[workbook.SheetNames[0]];
        const rawData = XLSX.utils.sheet_to_json(worksheet, { header: 1 });

        if (rawData.length <= 1) { 
            alert('El archivo Excel está vacío o solo contiene cabeceras.');
            return;
        }

        const headers = rawData[0]; 
        const dataRows = rawData.slice(1);

        // Mapeo: [Cabecera del Excel] -> [Nombre de la columna para envío]
        const requiredColumns = {
            'NEX CLI': 'nex_cli',
            'MATERIAL': 'material',
            'CANTIDAD': 'cantidad',
            'NOMBRE OPERADOR': 'operario',
            'DESCRIPCION NUEVO': 'actividad' // Usado para coincidir con carga_dia.actividad
        };
        
        const headerIndices = {};

        Object.keys(requiredColumns).forEach(excelHeader => {
            const index = headers.findIndex(h => h && h.toUpperCase().trim() === excelHeader.toUpperCase().trim());
            if (index !== -1) {
                headerIndices[excelHeader] = index;
            }
        });
        
        // Verificar que las 5 columnas mínimas existan
        if (Object.keys(headerIndices).length < 5) {
             alert('Error: El archivo Excel no contiene todas las columnas requeridas para TRABAJO DIARIO (NEX CLI, MATERIAL, CANTIDAD, OPERARIO, DESCRIPCION NUEVO).');
             return;
        }

        // Procesar y previsualizar
        dataRows.forEach(row => {
            const rowData = {};
            const tableRow = document.createElement('tr');
            
            // Extraer solo las columnas requeridas
            Object.keys(requiredColumns).forEach(excelHeader => {
                const dbKey = requiredColumns[excelHeader];
                const colIndex = headerIndices[excelHeader];
                const cellValue = (colIndex !== undefined && row[colIndex] !== undefined) ? row[colIndex] : ''; 
                
                rowData[dbKey] = cellValue.toString().trim();

                const tableCell = document.createElement('td');
                tableCell.textContent = rowData[dbKey];
                tableRow.appendChild(tableCell);
            });
            
            // Columna de estado para la validación (Visual)
            const statusCell = document.createElement('td');
            statusCell.textContent = "Pendiente de Validación";
            statusCell.style.color = "blue";
            tableRow.appendChild(statusCell);
            
            tableBody.appendChild(tableRow);
            previewData.push(rowData);
        });

        alert(`Previsualización cargada con ${previewData.length} filas listas para validar.`);
    };

    reader.readAsArrayBuffer(file);
}

async function saveTrabajoDiario() {
    if (previewData.length === 0) return alert('No hay datos para guardar.');
    
    const fechaEjecutar = document.getElementById('fecha-ejecutar').value;
    if (!fechaEjecutar) return alert('Por favor, selecciona una Fecha a Ejecutar.');

    const payload = {
        fecha_ejecucion: fechaEjecutar,
        trabajos: previewData
    };
    
    try {
        const response = await fetch('/api/guardar_trabajo_diario', { // Endpoint de Flask para CargaEjecutada
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });

        const result = await response.json();

        if (response.ok) {
            alert(`¡Éxito! ${result.saved_count} registros de ejecución guardados después de validar la planificación.`);
            // Limpiar
            document.querySelector('#preview-asignacion-table tbody').innerHTML = '';
            previewData = [];
            document.getElementById('seleccionar-archivo').value = '';
        } else {
            alert(`Error al guardar: ${result.error || 'Ocurrió un error en el servidor.'}`);
        }
    } catch (error) {
        console.error('Error de red al guardar:', error);
        alert('Error de conexión al intentar guardar los datos.');
    }
}


// ----------------------------------------------------------------------
// 5. INICIALIZACIÓN DE EVENTOS
// ----------------------------------------------------------------------
document.addEventListener('DOMContentLoaded', () => {
    // 1. Asignar controlador principal a los botones
    document.querySelector('.upload-btn').addEventListener('click', handleUpload);
    document.querySelector('.save-btn').addEventListener('click', handleSave);
    
    // 2. Asignar controlador al selector de acción
    const accionSelect = document.getElementById('accion-asignacion');
    if (accionSelect) {
        accionSelect.addEventListener('change', changeAction);
    }
    
    // 3. Inicializar la tabla y el estado al cargar la página
    changeAction();
});


//CONVERTIR A DBF
// --- 1. Lógica para mostrar/ocultar campos ---
function verificarActividad() {
    const selector = document.getElementById('selector-actividad-1');
    const camposInspecciones = document.getElementById('campos-inspecciones');
    const camposPersuasivas = document.getElementById('campos-persuasivas');
    const camposCierres = document.getElementById('campos-cierres'); // Nuevo
    const resultado = document.getElementById('contenedor-resultado');

    camposInspecciones.style.display = 'none';
    camposPersuasivas.style.display = 'none';
    camposCierres.style.display = 'none'; // Nuevo
    if (resultado) resultado.style.display = 'none';

    if (selector.value === 'INSPECCIONES') {
        camposInspecciones.style.display = 'flex';
    } else if (selector.value === 'PERSUASIVAS') {
        camposPersuasivas.style.display = 'flex';
    } else if (selector.value === 'CIERRES') {
        camposCierres.style.display = 'flex'; // Mostrar nuevo
    }
}

// --- 2. FUNCIÓN DINÁMICA: Detecta el esquema y pinta la tabla correspondiente ---
function renderTablaGrupo(data) {
    const contenedorResultado = document.getElementById('contenedor-resultado');
    const thead = contenedorResultado.querySelector('table thead');
    const tbody = contenedorResultado.querySelector('table tbody');

    thead.innerHTML = '';
    tbody.innerHTML = '';

    if (!data || data.length === 0) {
        tbody.innerHTML = '<tr><td colspan="100%">Este grupo no tiene datos.</td></tr>';
        return;
    }

    // Definición de las columnas de cada área para respetar el orden exacto
    const headersInspecciones = [
        'CLICODFAC', 'NACTINT', 'NACTEXT', 'CICLOREAL', 'FECNOTIMED',
        'HORANOTI', 'FCHINSREAL', 'HREAL', 'LECTURA', 'OBS', 'FUGAINT',
        'FUGAEXT', 'FUGANOVIS', 'AUSENTE', 'DCLAJUDA', 'USACEPCONS', 'OBSERS', 'NUU', 'USOINM'
    ];

    const headersPersuasivas = [
        'NRCX_OFI', 'NRCX_AGE', 'NRCX_NRO', 'NRCX_CLI', 'NRCX_NOM', 
        'NRCX_DIR', 'NRCX_MED', 'NRCX_TAR', 'NRCX_OBS', 'NRCX_FOB', 'NRCX_HOB', 'NRCX_GLO'
    ];

    const headersCierres = [
        'NEX_CLI', 'NEX_NOM', 'NRCX_OPECX', 'NRX_AMB', 'CODPRECINT', 
        'TIPODISPCX', 'NEX_GLO', 'NEX_FEC', 'NEX_HRA', 'SERVIDOR'
    ];

    // Mapeo dinámico: Evalúa el primer registro para saber qué juego de cabeceras usar
    let headersToShow = [];
    if ('CLICODFAC' in data[0]) {
        headersToShow = headersInspecciones;
    } else if ('NRCX_FOB' in data[0] || 'NRCX_OBS' in data[0]) { 
        headersToShow = headersPersuasivas;
    } else if ('TIPODISPCX' in data[0] && 'NEX_CLI' in data[0]) {
        // Detecta que son Cierres por la combinación de estas columnas
        headersToShow = headersCierres;
    } else {
        headersToShow = Object.keys(data[0]);
    }
    
    // --- Crear Cabecera (Thead) ---
    const headerRow = document.createElement('tr');
    headersToShow.forEach(headerText => {
        const th = document.createElement('th');
        th.textContent = headerText;
        headerRow.appendChild(th);
    });
    thead.appendChild(headerRow);

    // --- Crear Cuerpo (Tbody) ---
    data.forEach(rowData => {
        const row = document.createElement('tr');
        headersToShow.forEach(headerText => {
            const td = document.createElement('td');
            let value = rowData[headerText];
            if (value === null || value === undefined || value === '') {
                value = '---';
            }
            td.textContent = value;
            row.appendChild(td);
        });
        tbody.appendChild(row);
    });
}

// --- 3. Construcción de Pestañas (Tabs) ---
function construirTabsYTabla(dataPorGrupo) {
    const contenedorResultado = document.getElementById('contenedor-resultado');
    const tabsContainer = document.getElementById('tabla-tabs-container');
    tabsContainer.innerHTML = ''; 

    const grupos = Object.keys(dataPorGrupo);

    if (grupos.length === 0) {
        renderTablaGrupo(null); 
        contenedorResultado.style.display = 'block';
        return;
    }

    grupos.forEach((grupo, index) => {
        const tabButton = document.createElement('button');
        tabButton.className = 'tab-button';
        tabButton.textContent = `Grupo ${grupo} (${dataPorGrupo[grupo].length} filas)`;
        tabButton.dataset.grupo = grupo;

        tabButton.addEventListener('click', () => {
            tabsContainer.querySelectorAll('.tab-button').forEach(btn => {
                btn.classList.remove('active');
            });
            tabButton.classList.add('active');
            renderTablaGrupo(dataPorGrupo[grupo]);
        });

        tabsContainer.appendChild(tabButton);
    });

    contenedorResultado.style.display = 'block';
    
    if (tabsContainer.firstChild) {
        tabsContainer.firstChild.click();
    }
}

// --- 4. MÓDULO INSPECCIONES: Previsualizar ---
async function previsualizarConversion() {
    const fechaInput = document.getElementById('fecha-input');
    const archivoInput = document.getElementById('archivo-input');
    const btnConvertir = document.getElementById('btn-convertir');

    if (!fechaInput.value) { alert('Por favor, seleccione una fecha.'); return; }
    if (archivoInput.files.length === 0) { alert('Por favor, seleccione un archivo Excel.'); return; }

    const formData = new FormData();
    formData.append('fecha', fechaInput.value);
    formData.append('archivo', archivoInput.files[0]);

    btnConvertir.textContent = 'CARGANDO VISTA...';
    btnConvertir.disabled = true;

    try {
        const response = await fetch('/previsualizar-dbf', {
            method: 'POST',
            body: formData
        });

        if (!response.ok) {
            const errorData = await response.json();
            throw new Error(errorData.error || 'Error en el servidor');
        }

        const dataPorGrupo = await response.json();
        construirTabsYTabla(dataPorGrupo);

    } catch (error) {
        console.error(error);
        alert(`Error: ${error.message}`);
        document.getElementById('contenedor-resultado').style.display = 'none';
    } finally {
        btnConvertir.textContent = 'CONVERTIR';
        btnConvertir.disabled = false;
    }
}

// --- 5. MÓDULO PERSUASIVAS: Previsualizar entregable ---
async function generarEntregable() {
    const archivosInput = document.getElementById('archivos-dbf-cdx');
    const reporteInput = document.getElementById('archivo-reporte');
    const btnGenerar = document.getElementById('btn-generar-entregable');

    if (archivosInput.files.length === 0) { alert('Por favor, cargue los archivos .dbf y .cdx originales.'); return; }
    if (reporteInput.files.length === 0) { alert('Por favor, cargue el reporte Excel de su sistema.'); return; }

    const formData = new FormData();
    for (let i = 0; i < archivosInput.files.length; i++) {
        formData.append('archivos_base', archivosInput.files[i]);
    }
    formData.append('reporte', reporteInput.files[0]);

    btnGenerar.textContent = 'PROCESANDO VISTA...';
    btnGenerar.disabled = true;

    try {
        const response = await fetch('/api/persuasivas/previsualizar', {
            method: 'POST',
            body: formData
        });

        if (!response.ok) {
            const errorData = await response.json();
            throw new Error(errorData.error || 'Error procesando archivos.');
        }

        const dataPorServidor = await response.json();
        construirTabsYTabla(dataPorServidor);

    } catch (error) {
        console.error(error);
        alert(`Error: ${error.message}`);
    } finally {
        btnGenerar.textContent = 'GENERAR ENTREGABLE';
        btnGenerar.disabled = false;
    }
}

// --- 5B. NUEVO MÓDULO CIERRES: Previsualizar entregable ---
async function generarEntregableCierres() {
    const archivosInput = document.getElementById('archivos-dbf-cdx-cierres');
    const reporteInput = document.getElementById('archivo-reporte-cierres');
    const btnGenerar = document.getElementById('btn-generar-cierres');

    if (archivosInput.files.length === 0) { alert('Cargue los archivos .dbf y .cdx originales.'); return; }
    if (reporteInput.files.length === 0) { alert('Cargue el reporte Excel de cierres.'); return; }

    const formData = new FormData();
    for (let i = 0; i < archivosInput.files.length; i++) {
        formData.append('archivos_base', archivosInput.files[i]);
    }
    formData.append('reporte', reporteInput.files[0]);

    btnGenerar.textContent = 'PROCESANDO...';
    btnGenerar.disabled = true;

    try {
        const response = await fetch('/api/cierres/previsualizar', {
            method: 'POST',
            body: formData
        });

        if (!response.ok) {
            const errorData = await response.json();
            throw new Error(errorData.error || 'Error procesando archivos.');
        }

        const dataPorServidor = await response.json();
        construirTabsYTabla(dataPorServidor);

    } catch (error) {
        console.error(error);
        alert(`Error: ${error.message}`);
    } finally {
        btnGenerar.textContent = 'GENERAR CIERRES';
        btnGenerar.disabled = false;
    }
}

// --- 6. FUNCIÓN DE DESCARGA: Discrimina la ruta según el selector activo ---
async function ejecutarDescargaZip() {
    const actividad = document.getElementById('selector-actividad-1').value;
    const btnDescargar = document.getElementById('btn-descargar-1');
    const formData = new FormData();
    let endpoint = '';
    let nombreBase = ''; // Usamos nombreBase sin el ".zip" para poder concatenarle la fecha

    // --- GENERADOR DE FECHA Y HORA (Formato: YYYYMMDD_HHMMSS) ---
    const ahora = new Date();
    const timestamp = ahora.getFullYear().toString() +
                      String(ahora.getMonth() + 1).padStart(2, '0') +
                      String(ahora.getDate()).padStart(2, '0') + '_' +
                      String(ahora.getHours()).padStart(2, '0') +
                      String(ahora.getMinutes()).padStart(2, '0') +
                      String(ahora.getSeconds()).padStart(2, '0');

    if (actividad === 'INSPECCIONES') {
        const fechaInput = document.getElementById('fecha-input');
        const archivoInput = document.getElementById('archivo-input');
        if (!fechaInput.value || archivoInput.files.length === 0) { alert('Faltan datos de inspecciones.'); return; }
        
        formData.append('fecha', fechaInput.value);
        formData.append('archivo', archivoInput.files[0]);
        endpoint = '/descargar-dbf';
        nombreBase = 'conversiones_inspecciones';
        
    } else if (actividad === 'PERSUASIVAS') {
        const archivosInput = document.getElementById('archivos-dbf-cdx');
        const reporteInput = document.getElementById('archivo-reporte');
        if (archivosInput.files.length === 0 || reporteInput.files.length === 0) { alert('Faltan archivos de persuasivas.'); return; }

        for (let i = 0; i < archivosInput.files.length; i++) {
            formData.append('archivos_base', archivosInput.files[i]);
        }
        formData.append('reporte', reporteInput.files[0]);
        endpoint = '/api/persuasivas/descargar';
        nombreBase = 'entregable_persuasivas';
        
    } else if (actividad === 'CIERRES') {
        const archivosInput = document.getElementById('archivos-dbf-cdx-cierres');
        const reporteInput = document.getElementById('archivo-reporte-cierres');
        if (archivosInput.files.length === 0 || reporteInput.files.length === 0) { alert('Faltan archivos de cierres.'); return; }

        for (let i = 0; i < archivosInput.files.length; i++) {
            formData.append('archivos_base', archivosInput.files[i]);
        }
        formData.append('reporte', reporteInput.files[0]);
        endpoint = '/api/cierres/descargar';
        nombreBase = 'entregable_cierres';
    }

    btnDescargar.textContent = 'GENERANDO ZIP...';
    btnDescargar.disabled = true;

    try {
        const response = await fetch(endpoint, {
            method: 'POST',
            body: formData
        });

        if (!response.ok) throw new Error('Error al generar el archivo ZIP.');

        const blob = await response.blob();
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        
        // CORRECCIÓN AQUÍ: Usamos la variable combinada en lugar del ternario quemado en duro
        a.download = `${nombreBase}_${timestamp}.zip`; 
        
        document.body.appendChild(a);
        a.click();
        window.URL.revokeObjectURL(url);
        document.body.removeChild(a);

    } catch (error) {
        alert(error.message);
    } finally {
        btnDescargar.textContent = 'DESCARGAR ZIP';
        btnDescargar.disabled = false;
    }
}


// --- 7. Inicialización de Eventos de Escucha ---
document.addEventListener('DOMContentLoaded', () => {
    // Evento para Inspecciones
    const btnConvertir = document.getElementById('btn-convertir');
    if (btnConvertir) {
        btnConvertir.onclick = null;
        btnConvertir.addEventListener('click', previsualizarConversion);
    }

    // Evento para Persuasivas
    const btnGenerarEntregable = document.getElementById('btn-generar-entregable');
    if (btnGenerarEntregable) {
        btnGenerarEntregable.addEventListener('click', generarEntregable);
    }

    // Reasociación unificada del botón Descargar
    const btnDescargar = document.getElementById('btn-descargar-1');
    if (btnDescargar) {
        btnDescargar.replaceWith(btnDescargar.cloneNode(true)); 
        document.getElementById('btn-descargar-1').addEventListener('click', ejecutarDescargaZip);
    }
});


// --- 6. Asignar los eventos a los botones (sin cambios) ---
document.addEventListener('DOMContentLoaded', () => {
    
    const btnConvertir = document.getElementById('btn-convertir');
    if (btnConvertir) {
        btnConvertir.onclick = null; // Limpiar 'onclick' del HTML
        btnConvertir.addEventListener('click', previsualizarConversion);
    }

    const btnDescargar = document.getElementById('btn-descargar-1');
    if (btnDescargar) {
        btnDescargar.addEventListener('click', descargarZip);
    }
});


/// GENERAR CARGAS
// --- 1. FUNCIÓN (NUEVA): Construye la previsualización (UNA SOLA TABLA) ---
function construirPrevisualizacion_1(data) {
    const contenedorResultado = document.getElementById('contenedor-resultado-1');
    const tabsContainer = document.getElementById('tabla-tabs-container-1');
    const thead = contenedorResultado.querySelector('.tabla-estilo-1 thead');
    const tbody = contenedorResultado.querySelector('.tabla-estilo-1 tbody');

    // Limpiar contenido anterior
    thead.innerHTML = '';
    tbody.innerHTML = '';
    tabsContainer.innerHTML = ''; 

    // --- INICIO MODIFICACIÓN: Leer 'columns' y 'rows' del objeto 'data' ---
    const headers = data.columns; // <-- Lista ordenada desde Python
    const rowsData = data.rows;   // <-- Lista de datos
    // --- FIN MODIFICACIÓN ---

    if (!rowsData || rowsData.length === 0) {
        tbody.innerHTML = '<tr><td colspan="100%">No se encontraron datos para procesar.</td></tr>';
        contenedorResultado.style.display = 'block';
        return;
    }

    // --- Crear Cabecera (Thead) ---
    const headerRow = document.createElement('tr');
    
    headers.forEach(headerText => {
        const th = document.createElement('th');
        
        // --- ARREGLO DE BUG ---
        // Tu código anterior ( .replace('_COPIA') ) era incorrecto.
        if (headerText.endsWith('_COPIA')) {
            th.textContent = headerText.replace('_COPIA', ' (Obs Nueva)');
        } else {
            th.textContent = headerText;
        }
        // --- FIN ARREGLO DE BUG ---

        // (Tu lógica para la clase angosta está perfecta)
        if (headerText === 'nrcx_med' || headerText === 'nex_med' || headerText === 'MEDIDOR'|| headerText === 'nex_cic'|| headerText === 'nrcx_cic') {
            th.classList.add('col-angosta');
        }

        headerRow.appendChild(th);
    });
    thead.appendChild(headerRow);

    // --- Crear Cuerpo (Tbody) ---
    // Usamos 'rowsData' y 'headers' para garantizar el orden
    rowsData.forEach(rowData => {
        const row = document.createElement('tr');
        headers.forEach(headerText => { // Iteramos sobre 'headers' para mantener el orden
            const td = document.createElement('td');
            let value = rowData[headerText]; // Buscamos el valor por el nombre del header
            
            if (value === null || value === undefined || value === '') {
                value = '---';
            }

            // (Tu lógica para la clase angosta está perfecta)
            if (headerText === 'nrcx_med' || headerText === 'nex_med' || headerText === 'MEDIDOR'|| headerText === 'nex_cic'|| headerText === 'nrcx_cic') {
                td.classList.add('col-angosta');
            }
            
            td.textContent = value;
            row.appendChild(td);
        });
        tbody.appendChild(row);
    });
    
    contenedorResultado.style.display = 'block';
}

// --- 2. Función para PREVISUALIZAR (Botón "GENERAR") ---
// (Esta función es la misma que me diste, solo asegúrate 
// de que llame a la 'construirPrevisualizacion_1' actualizada)
async function previsualizarCarga() {
    const archivoInput = document.getElementById('archivo-input-1');
    const btnConvertir = document.getElementById('btn-convertir-1');
    const selectorActividad = document.getElementById('selector-actividad-2');

    if (selectorActividad.value === "") { alert('Por favor, seleccione una Actividad.'); return; }
    if (archivoInput.files.length === 0) { alert('Por favor, seleccione un archivo Excel.'); return; }

    const formData = new FormData();
    formData.append('archivo', archivoInput.files[0]);
    formData.append('actividad', selectorActividad.value);

    btnConvertir.textContent = 'PROCESANDO...';
    btnConvertir.disabled = true;

    try {
        const response = await fetch('/previsualizar-carga', {
            method: 'POST',
            body: formData
        });

        if (!response.ok) {
            const errorData = await response.json();
            throw new Error(errorData.error || 'Error desconocido en el servidor');
        }

        const data = await response.json(); // data ahora es { columns: [...], rows: [...] }
        
        construirPrevisualizacion_1(data); // Llamamos a la función actualizada

    } catch (error) {
        console.error('Error en la previsualización:', error);
        alert(`Error: ${error.message}`);
        document.getElementById('contenedor-resultado-1').style.display = 'none';
    } finally {
        btnConvertir.textContent = 'GENERAR';
        btnConvertir.disabled = false;
    }
}

// --- 3. Función para DESCARGAR (Botón "DESCARGAR" - ACTUALIZADA) ---
async function descargarCarga() {
    const archivoInput = document.getElementById('archivo-input-1');
    const btnDescargar = document.getElementById('btn-descargar-2');
    const selectorActividad = document.getElementById('selector-actividad-2');

    if (selectorActividad.value === "" || archivoInput.files.length === 0) {
        alert('Faltan la Actividad o el Archivo para descargar.');
        return;
    }

    // --- INICIO DE LA MODIFICACIÓN ---
    const archivo = archivoInput.files[0];
    const nombreOriginal = archivo.name;
    // --- FIN DE LA MODIFICACIÓN ---

    const formData = new FormData();
    formData.append('archivo', archivo);
    formData.append('actividad', selectorActividad.value);
    
    // --- AÑADIDO: Enviamos el nombre original al backend ---
    formData.append('nombre_original', nombreOriginal);

    btnDescargar.textContent = 'GENERANDO EXCEL...';
    btnDescargar.disabled = true;

    try {
        const response = await fetch('/descargar-carga', {
            method: 'POST',
            body: formData
        });

        if (!response.ok) {
            const errorData = await response.json();
            throw new Error(errorData.error || 'Error al generar el Excel');
        }

        const blob = await response.blob();
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.style.display = 'none';
        a.href = url;
        
        // (El nombre del archivo lo determinará el backend,
        // pero establecemos el nombre modificado aquí como respaldo)
        const nombreBase = nombreOriginal.substring(0, nombreOriginal.lastIndexOf('.')) || nombreOriginal;
        a.download = `${nombreBase}.xlsx`;
        
        document.body.appendChild(a);
        a.click();
        
        window.URL.revokeObjectURL(url);
        document.body.removeChild(a);

    } catch (error) {
        console.error('Error en la descarga:', error);
        alert(`Error: ${error.message}`);
    } finally {
        btnDescargar.textContent = 'DESCARGAR';
        btnDescargar.disabled = false;
    }
}

// --- 4. Asignar los eventos a los botones ---
document.addEventListener('DOMContentLoaded', () => {
    
    const btnConvertir = document.getElementById('btn-convertir-1');
    if (btnConvertir) {
        btnConvertir.onclick = null; // Limpiar 'onclick' del HTML
        btnConvertir.addEventListener('click', previsualizarCarga);
    }

    const btnDescargar = document.getElementById('btn-descargar-2');
    if (btnDescargar) {
        btnDescargar.addEventListener('click', descargarCarga);
    }
});


// DASHBOARD
document.addEventListener('DOMContentLoaded', function() {
    // Poner fecha de hoy por defecto en el input
    const today = new Date().toISOString().split('T')[0];
    document.getElementById('filtro-fecha').value = today;
    
    // Cargar datos iniciales
    loadData();
});

function loadData() {
    // 1. Obtener valores de los filtros
    const fecha = document.getElementById('filtro-fecha').value;
    const zona = document.getElementById('filtro-zona').value;

    // 2. Llamar al Backend con parámetros
    fetch(`/api/dashboard-data?fecha=${fecha}&zona=${zona}`)
        .then(response => response.json())
        .then(data => {
            updateDashboard(data);
        })
        .catch(err => console.error("Error:", err));
}

function updateDashboard(data) {
    // KPIs
    document.getElementById('val-total').innerText = data.kpis.total;
    document.getElementById('val-sla').innerText = data.kpis.sla + " días";
    document.getElementById('val-efectividad').innerText = data.kpis.efectividad + "%";

    // Timeline
    renderTimeline(data.timeline);

    // Anomalías
    renderAnomalies(data.anomalies);
}

function renderTimeline(seriesData) {
    // Si no hay datos, mostrar mensaje
    if (!seriesData || seriesData.length === 0) {
        document.querySelector("#timeline-chart").innerHTML = "<div style='text-align:center; padding:40px; color:#999'>No hay datos para esta fecha. Intenta cambiar el filtro.</div>";
        return;
    }

    var options = {
        series: [{ data: seriesData }],
        chart: { type: 'rangeBar', height: 350, toolbar: {show:false} },
        plotOptions: {
            bar: { horizontal: true, rangeBarGroupRows: true, barHeight: '50%' }
        },
        xaxis: {
            type: 'datetime',
            labels: { datetimeFormatter: { hour: 'HH:mm' } }
        },
        tooltip: {
            custom: function({series, seriesIndex, dataPointIndex, w}) {
                var data = w.globals.initialSeries[seriesIndex].data[dataPointIndex];
                var start = new Date(data.y[0]).toLocaleTimeString([], {hour:'2-digit', minute:'2-digit'});
                var end = new Date(data.y[1]).toLocaleTimeString([], {hour:'2-digit', minute:'2-digit'});
                return `<div style="padding:10px; border:1px solid #ccc; background:white">
                        <b>${data.meta}</b><br>
                        ${start} - ${end}
                        </div>`;
            }
        }
    };

    document.querySelector("#timeline-chart").innerHTML = "";
    new ApexCharts(document.querySelector("#timeline-chart"), options).render();
}

function renderAnomalies(list) {
    const tbody = document.getElementById('anomalies-body');
    tbody.innerHTML = "";
    
    if(!list || list.length === 0) {
        tbody.innerHTML = "<tr><td colspan='4' style='text-align:center; padding:20px; color:green'><i class='fas fa-check-circle'></i> Sin tiempos muertos</td></tr>";
        return;
    }

    list.forEach(item => {
        tbody.innerHTML += `
            <tr>
                <td><strong>${item.operario}</strong></td>
                <td>${item.hora_fin}</td>
                <td>${item.hora_inicio}</td>
                <td><span class="badge-time">${item.duracion} min</span></td>
            </tr>`;
    });
}


document.getElementById('formCartas').addEventListener('submit', async function(e) {
            e.preventDefault(); // Evitar recarga normal
            
            const btn = document.getElementById('btnGenerar');
            const status = document.getElementById('statusMessage');
            const iframe = document.getElementById('pdfFrame');
            const formData = new FormData(this);

            // Validar que haya 2 archivos
            if (document.getElementById('excelFiles').files.length < 2) {
                alert("Debe seleccionar al menos 2 archivos.");
                return;
            }

            // UI Loading
            btn.disabled = true;
            btn.innerText = "PROCESANDO...";
            status.innerText = "El servidor está procesando los archivos y generando el PDF...";
            status.style.color = "#2d3748";
            iframe.style.display = 'none';

            try {
                // Enviar a la ruta Flask
                const response = await fetch('/generar_cartas_pdf', {
                    method: 'POST',
                    body: formData
                });

                if (!response.ok) {
                    const errorData = await response.json();
                    throw new Error(errorData.error || "Error en el servidor");
                }

                // Convertir respuesta a Blob (Archivo en memoria del navegador)
                const blob = await response.blob();
                const url = URL.createObjectURL(blob);

                // Mostrar en Iframe
                iframe.src = url;
                iframe.style.display = 'block';
                status.style.display = 'none'; // Ocultar mensaje

            } catch (error) {
                console.error(error);
                status.innerText = "Error: " + error.message;
                status.style.color = "red";
                status.style.display = 'block';
            } finally {
                btn.disabled = false;
                btn.innerText = "GENERAR";
            }
        });

function openSubTab(evt, tabId) {

    const parentSection = document.getElementById('cartas');
    const tabContents = parentSection.getElementsByClassName("sub-tab-content");
    
    for (let i = 0; i < tabContents.length; i++) {
        tabContents[i].classList.remove("active");
    }

    // 2. Quitar clase "active" de los botones
    const tabLinks = parentSection.getElementsByClassName("tab-link");
    for (let i = 0; i < tabLinks.length; i++) {
        tabLinks[i].classList.remove("active");
    }

    // 3. Mostrar el tab seleccionado
    document.getElementById(tabId).classList.add("active");
    
    // 4. Activar visualmente el botón clickeado
    evt.currentTarget.classList.add("active");
}


// 1. BASE DE DATOS DE EMPLEADOS (Tu lista completa)
const EMPLEADOS_DB = [
    "64 ABANTO RODRIGUEZ LILY JANINA", "65 ACEVEDO BOBADILLA GLADYS MAXIMINA", "3 ACOSTA OCAS FERNANDO MIGUEL",
    "304 ALAN PEDRO ORTIZ BOCANEGRA", "30 ALEJO PINEDO JUAN JULIO", "49 ALFARO ANDRADE RAUL GREGORIO",
    "50 ALVA ANGULO VICTOR JAVIER", "149 ALVA MORALES NATALIE LISETH", "67 ARCE RODRIGUEZ GLENDY MARIVEL",
    "291 AREDO VELASQUEZ DAVID RICARDO", "184 ARGOMEDO GUZMAN DIEGO ARTURO", "148 AVALOS VELASQUEZ JESUS BRAYAN",
    "68 BARRIOS VENEGAS RUTH ALEXANDRA", "4 BAZAN TELLO FRANK ALBERTO", "31 BLAS MENDOZA ANDERSON DAVID",
    "5 BURGOS ARGOMEDO IVAN EDUARDO", "6 CAHUAZA BORDOY MILTON GABRIEL", "116 CALLE CARREÑO WILMER EMILIO",
    "32 CAMPOS CAHUACHI MARLITA SELDITA", "52 CAPA DOMINGUEZ CARLOS ENRIQUE", "69 CASANOVA CORREA ELEANA FABIOLA",
    "70 CASTILLO GOMEZ ANTONY FABRICIO", "71 CASTILLO PEREZ RICARDO", "86 CASTRO MORENO JHONATAN ELMER",
    "53 CHARCAPE PAREDES OSCAR ENRIQUE", "34 CHAVEZ MONZON LUIS DAVID", "35 CHICLAYO GUARNIZ JULIO ALBERTO",
    "7 CHOTON CIPRIANO ERIC ALEXANDER", "178 CIPIRAN BARRIOS EDERSON MISURO", "54 CONTRERAS ULLOA ALVARO JOVANNY",
    "87 CRUZ POLO CARLOS ALBERTO", "88 CRUZADO PINEDO JUAN ANDRES", "299 DIAZ ROJAS JAVIER",
    "286 EDINSON JAIR BERNABE MEDINA", "118 ESPINALES MANOSALVA ROBERTO CARLOS", "72 ESPINOZA MORENO FREDDY GONZALO",
    "8 FERNANDEZ DIAZ MARCOS ENRIQUE", "73 FLORES GARCIA ROSARIO ELIAS", "36 FLORES VASQUEZ VICTOR RICARDO",
    "37 FLORIANO MENDOZA YONN MELER", "89 GAMBOA ANGASPILCO CESAR IVAN", "119 GARCIA DE LA CRUZ OSCAR ENRIQUE",
    "315 GILMER REMIGIO JACINTO", "9 GONZALES GARCIA JOSBER EDWIN", "109 GONZALES RODRIGUEZ PIERO",
    "62 GRADOS JARA CARLOS ALBERTO", "185 GUAILUPO ALVA CARLOS ALBERTO", "55 GUTIERREZ REYES RODOLFO",
    "38 HERNANDEZ PINEDO PAUL HENRY", "112 HERNANDEZ TICLEA ANGEL GIOVANY", "297 HINOSTROZA PLASENCIA MARTIN",
    "90 HURTADO PAREDES SANTOS CLEMENTE", "91 HURTADO RODRIGUEZ HENRY ENRIQUE", "110 JAIME LAIZA CRISPIN",
    "320 JORGE MIGUEL SEGURA AGURTO", "321 JUAN CARLOS  ARAMBULO TUCTO", "164 LAYZA FALLA ABNER ABEL",
    "56 LAYZA JAIME ELMO JOEL", "57 LECCA SANDOVAL CESAR AUGUSTO", "11 LEON SILVA FERNANDO", "12 LIZARZABURU LOZANO JUAN RICARDO", "92 LUCIANO VARAS RAFAEL DURAN",
    "76 MANNUCCI FASABI ROSA ESTHER YOLANDA", "322 MARCOS MIULER MERCEDES DIESTRA", "39 MARTINEZ BECERRA ZAIDA MARGOT",
    "58 MEDINA SALINAS LEONCIO JOSE GABRIEL", "13 MENDOZA DE LA CRUZ HORACIO ESTEBAN", "93 MENDOZA MARTINEZ JOSE CARLOS",
    "77 MENDOZA NACARINO ALEXANDER JUNIOR", "78 MERINO VARGAS JESICA ELISABETH", "40 MIRANDA CHAVEZ JHUDY JHANNET",
    "120 MONDRAGON LOPEZ ROGER", "183 MONTES VALLES RAQUEL", "301 MONZON POZO ANDERSON ALEJANDRO",
    "94 MORAN ROJAS MARIO EDHITSON", "79 MORENO CRUZ MAGGALY", "15 NEGREIROS VALDERRAMA WILFREDO OCTVIO",
    "16 ORBEGOSO DE LA CRUZ MARIA MARIBEL", "17 ORTIZ CHERREZ JESUS DE LOS MILAGROS", "18 ORTIZ REYNA HUIMAN HEBELIO",
    "59 PAOLI MIRANDA CARLOS GABRIEL", "42 PAREDES BURGOS SANTOS GLORIA", "121 PAREDES TOLEDO JOHAN MAX",
    "96 PARIMANGO ROJAS MIGUEL GIOVANNI", "97 PLASENCIA BERMUDEZ ANTHONY JOEL", "60 POLO GALLARDO HUBERT ALFREDO",
    "43 POZO SILVA YANE MARIELA", "117 PRINCIPE ROJAS VICTOR", "44 QUEZADA GARCIA ROCIO YOVANNA",
    "45 QUIROZ AGUIRRE CAROLAYNE JACKELYNE", "122 RISCO CHAVEZ JOSUE ISAI", "294 RISCO PEÑA ELI JHONATAN",
    "174 ROBLES SANCHEZ DIANA ALEIDA", "63 RODRIGUEZ ALVA JEAN CARLO", "99 RODRIGUEZ CRUZADO JHEAR JHONATAN",
    "19 RODRIGUEZ CUEVA CESAR CARLOS", "46 ROMERO QUIROZ LUIS LEONARDO", "20 ROMERO REYNA LEYSER OSMAN",
    "21 RUBIO GERONIMO MARCO FAVIO", "285 RUFASTO DIAZ  YURI PAVEL", "80 RUIZ GONZALES DIEGO FERNANDO",
    "61 RUIZ ROJAS WILMER EDWARD", "162 SALAVERRY NEIRA DANIEL", "47 SALAZAR VALDIVIA LUIS ALBERTO",
    "22 SANCHEZ CHAFLOQUE ALEXANDER JHONATAN", "123 SANCHEZ ESQUIVEL EVER MILCIADES", "300 SANCHEZ VASQUEZ JUNIOR EDUARDO",
    "101 SEGURA AGURTO ROBERTO RICARDO", "181 SIAPO RODRIGUEZ  JUNIOR ALEXIS", "160 SILVESTRE OTINIANO CESAR",
    "103 SOLANO CALDERON JAIME RAUL", "319 STECK JACKSON AQUINO AGUIRRE", "104 SULUCO CARREÑO ANTONY YOEL",
    "163 TISNADO JAIME ROSAS VICO", "106 TUCTO JULCA JORGE ROLANDO", "25 TUFINIO LOPEZ WILDER ELI",
    "26 VASQUEZ FERNANDEZ JUAN CARLOS", "82 VASQUEZ SALAS ANA CECILIA", "27 VEGA QUISPE EDWARD WILLIAM",
    "83 VILLACORTA ROBLES KEVIN ALONSO", "29 VILLACORTA RODRIGUEZ WALDIR", "107 YBAÑEZ ROJAS LUIS ALEXANDER",
    "48 ZUMAETA BORDOY JUDY DEL CARMEN", "506 CONTRERAS SANTA CRUZ MARCO NOE", "488 MONTES VALLES NAZIA", "487 ORTIZA BAZAN ANDERSON", "486 TERRONES BARRIOS TATIANA JUDITH", "426 AGUILAR MENDOZA JEYSON ABIMAEL",
    "706 PEREZ ZAVALETA ROXANA GERALDINE", "726 BAUTISTA DELCY ROSALES", "746 CASTILLA TORRES ROBERTO CARLOS","407 CRUZ SUAREZ SAYDI",
    "408 MARTINEZ SANTOS XIOMARA BRIGITTE",
    "426 AGUILAR MENDOZA JEYSON ABIMAEL",
    "446 ESTRADA VILLANUEVA HAROLD",
    "466 AGUILAR ALEGRE HENRY DANIEL",
    "486 TERRONES BARRIOS TATINA JUDITH",
    "487 ORTIZ BAZAN ANDERSON",
    "488 MONTES VALLES NAZIA",
    "506 CONTRERAS SANTA CRUZ MARCO NOE",
    "526 GONZALES DIAZ ARNOI YANPOL SANDRO",
    "527 AGUILAR CENTENO STEPHANY LISSETH",
    "546 CORREA CUEVA SANTOS PABLO",
    "566 LEYDDY YANELI CHUQUIVIGUEL CRISOLOGO",
    "567 MENDOZA NACARINO AARON FRANCO",
    "568 VARGAS ZAVALETA ROGER BRANDY",
    "586 MENDOZA RIVAS ALEXANDER MICHAEL",
    "606 CHUNGA SAONA EMMANUEL SALVADOR",
    "626 BRIONES CASTILLO ANGEL VICTOR",
    "627 CHARCAPE HUERTAS RONALD JOSE",
    "325 RUIZ CHIGUALA SERGIO",
    "926 LAGUNA MENGOLE CARLOS ENRIQUE",
    "826 VASQUEZ RODRIGO PECHE", 
    "827 RUIZ ESPINOZA ANABELLA AZUCENA", 
    "828 SIAPO ALARCON JORDY", 
    "906 CARRION ESQUIVEL ANDREA CELESTE"
    

    


];

// 1. FUNCIÓN PARA CREAR EL DATALIST (Solo una vez)
function setupDatalist() {
    if (document.getElementById('listaEmpleados')) return;
    
    console.log("Configurando datalist de empleados...");
    const datalist = document.createElement('datalist');
    datalist.id = 'listaEmpleados';
    
    let options = '';
    EMPLEADOS_DB.forEach(emp => {
        options += `<option value="${emp}">`; 
    });
    
    datalist.innerHTML = options;
    document.body.appendChild(datalist);
}

// 2. FUNCIÓN ANALIZAR (CORREGIDA PARA LEER EXCEL EN AMBOS MODOS)
function analizarCargas() {
    console.log("--- INICIANDO analizarCargas() ---");
    setupDatalist();

    const fileInput = document.getElementById('archivoCarga');
    const fCalendario = document.getElementById('fechaCalendario');
    const fEjecucion = document.getElementById('fechaEjecucion');
    const subActividad = document.getElementById('subActividad').value; 
    const grid = document.getElementById('loadsGrid');
    const area = document.getElementById('areaAsignacion');
    const tituloOperarios = document.getElementById('tituloOperarios');

    console.log("Sub-Actividad seleccionada:", subActividad);

    if (!fileInput.files.length || !fCalendario.value || !fEjecucion.value || !subActividad) {
        alert("Por favor, complete todos los campos obligatorios.");
        return;
    }

    // Aseguramos mostrar el contenedor de UI de operarios
    if (tituloOperarios) tituloOperarios.style.display = 'block'; 

    console.log("Iniciando lectura del archivo Excel...");
    const file = fileInput.files[0];
    const reader = new FileReader();
    reader.readAsArrayBuffer(file);

    reader.onload = function(e) {
        console.log("Excel leído en memoria. Procesando datos con SheetJS...");
        const data = new Uint8Array(e.target.result);
        const workbook = XLSX.read(data, {type: 'array'});
        const worksheet = workbook.Sheets[workbook.SheetNames[0]];
        
        const rawData = XLSX.utils.sheet_to_json(worksheet, { header: 1, defval: "" });
        if (rawData.length === 0) return;

        let colCargard = -1;
        let colFciclo = -1;
        let headerRow = -1;

        // Buscar columnas clave
        for (let r = 0; r < Math.min(rawData.length, 10); r++) {
            const row = rawData[r];
            for (let c = 0; c < row.length; c++) {
                const valor = String(row[c]).toLowerCase().trim();
                if (valor === 'cargard') colCargard = c;
                if (valor === 'fciclo') colFciclo = c;
            }
            if (colCargard !== -1) { headerRow = r; break; }
        }

        if (colCargard === -1) {
            alert("No se encontró la columna 'cargard'.");
            return;
        }

        const cargasSimuladas = new Set();

        // --- BIFURCACIÓN DE LÓGICA SEGÚN SUB-ACTIVIDAD ---
        if (subActividad === 'CONTINUOS') {
            console.log("Modo CONTINUOS: Aplicando regla de partición límite 528...");
            const limite = 528;
            const filasPorCiclo = {};

            for (let i = headerRow + 1; i < rawData.length; i++) {
                const row = rawData[i];
                const ciclo = colFciclo !== -1 ? String(row[colFciclo]).trim() : "unico";
                if (!filasPorCiclo[ciclo]) filasPorCiclo[ciclo] = [];
                filasPorCiclo[ciclo].push(row[colCargard]);
            }

            Object.keys(filasPorCiclo).forEach(ciclo => {
                const filas = filasPorCiclo[ciclo];
                if (filas.length === 0) return;
                const cargaBase = parseInt(filas[0]) || 0;

                filas.forEach((_, index) => {
                    const nuevaCarga = cargaBase + Math.floor(index / limite);
                    cargasSimuladas.add(nuevaCarga.toString());
                });
            });

        } else if (subActividad === 'DISPERSOS') {
            console.log("Modo DISPERSOS: Extrayendo cargas únicas sin partición...");
            // Solo extraemos las cargas que ya vienen por defecto en el archivo
            for (let i = headerRow + 1; i < rawData.length; i++) {
                const row = rawData[i];
                const valorCarga = row[colCargard];
                if (valorCarga !== undefined && valorCarga !== "") {
                    // Limpiamos la carga a enteros si es posible, para mantener uniformidad
                    const numCarga = parseInt(valorCarga);
                    if (!isNaN(numCarga)) {
                        cargasSimuladas.add(numCarga.toString());
                    } else {
                        cargasSimuladas.add(String(valorCarga).trim());
                    }
                }
            }
        }

        // --- GENERACIÓN DE TARJETAS UI (PARA AMBOS MODOS) ---
        grid.innerHTML = ''; 
        
        // Ordenamos numéricamente
        const sortedCargas = Array.from(cargasSimuladas).sort((a, b) => {
            const numA = parseInt(a), numB = parseInt(b);
            if (!isNaN(numA) && !isNaN(numB)) return numA - numB;
            return a.localeCompare(b);
        });

        console.log("Cargas generadas para UI:", sortedCargas);

        sortedCargas.forEach(carga => {
            const card = document.createElement('div');
            card.className = 'load-card';
            card.innerHTML = `
                <span class="load-title">Carga n° ${carga}</span>
                <input type="text" class="operario-input" name="carga_${carga}" 
                       list="listaEmpleados" placeholder="Asignar operario..." autocomplete="off">
            `;
            grid.appendChild(card);
        });

        console.log("Tarjetas renderizadas en pantalla.");
        area.style.display = 'block';
    };
}

// 3. FUNCIÓN GENERAR FINAL (CORREGIDA PARA ENVIAR OPERARIOS EN AMBOS MODOS)
async function generarAsignacionFinal() {
    console.log("--- INICIANDO generarAsignacionFinal() ---");
    const inputs = document.querySelectorAll('.operario-input');
    const subActividad = document.getElementById('subActividad').value; 
    const mapping = {};
    let faltantes = 0;

    console.log("Recopilando asignaciones de operarios para modo:", subActividad);
    
    // AHORA RECOPILAMOS LOS INPUTS SIN IMPORTAR SI ES CONTINUOS O DISPERSOS
    inputs.forEach(inp => {
        const cargaName = inp.name.replace('carga_', '');
        const val = inp.value;

        if (val) {
            const match = val.match(/^(\d+)/);
            if (match) {
                mapping[cargaName] = match[1]; 
            } else {
                mapping[cargaName] = val; 
            }
        } else {
            faltantes++;
        }
    });

    console.log("Mapeo recopilado:", mapping);

    if (faltantes > 0) {
        console.warn(`Faltan ${faltantes} cargas por asignar.`);
        if (!confirm(`Hay ${faltantes} cargas sin operario asignado. ¿Desea continuar?`)) {
            return;
        }
    }

    const formData = new FormData();
    formData.append('archivo', document.getElementById('archivoCarga').files[0]);
    formData.append('fecha_calendario', document.getElementById('fechaCalendario').value);
    formData.append('fecha_ejecucion', document.getElementById('fechaEjecucion').value);
    formData.append('sub_actividad', subActividad); 
    formData.append('mapping', JSON.stringify(mapping)); // Ahora siempre enviará datos

    try {
        const btn = document.querySelector('#areaAsignacion button');
        const originalText = btn.innerText;
        btn.disabled = true;
        btn.innerText = "PROCESANDO...";

        const response = await fetch('/procesar_asignacion', {
            method: 'POST',
            body: formData
        });

        if (!response.ok) {
            const err = await response.json();
            throw new Error(err.error || "Error en el servidor");
        }

        const blob = await response.blob();
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = "Asignacion_Cargas.zip";
        document.body.appendChild(a);
        a.click();
        a.remove();

        btn.disabled = false;
        btn.innerText = originalText;

    } catch (error) {
        alert("Error: " + error.message);
        const btn = document.querySelector('#areaAsignacion button');
        btn.disabled = false;
        btn.innerText = "📥 GENERAR ASIGNACIÓN";
    }
}

let datosOriginalesExcel = []; // Almacenará el Excel subido en memoria
let datosLimpiosFinales = []; // Lo que enviaremos al ZIP

// Diccionario de sinónimos para autodetectar columnas
const diccionariosDetect = {
    'map_suministro': ['suministro', 'codigo', 'clicodfac', 'codigo cliente', 'número de suministro', 'numero de suministro'],
    'map_nombre': ['nombre completo', 'nombre', 'nombre del usuario que solicita la verificación', 'clinombre', 'cl nombre'],
    'map_localidad': ['localidad', 'distrito'],
    'map_urbanizacion': ['urbanizacion', 'urbanización', 'urbanizac', 'dirección donde se encuentra el medidor', 'urbaniza'],
    'map_calle': ['calle', 'direccion', 'dirección'],
    'map_numero': ['numero', 'número', 'nummun', 'n°', 'n'],
    'map_ciclo': ['ciclo', 'cicloreal'],
    'map_medidor': ['medcodigo', 'medidor', 'n° de serie del medidor', 'serie'],
    'map_documento': ['carta', 'conact', 'secuencia', 'n° reclamo', 'reclamo', 'item']
};

// Función auxiliar para detectar datos basura (Vacíos o Errores de Excel)
function esCeldaVaciaOError(celda) {
    if (celda === undefined || celda === null) return true;
    const val = String(celda).trim().toUpperCase();
    return val === "" || val === "N/D" || val === "#N/D" || val === "N/A" || val === "#N/A";
}

// 1. LEE EL ARCHIVO, IGNORA HOJAS CON #N/D MASIVOS Y ENCUENTRA LA HOJA REAL
function procesarExcelTransformacion(event) {
    const file = event.target.files[0];
    if (!file) return;

    const reader = new FileReader();
    reader.onload = function(e) {
        const data = new Uint8Array(e.target.result);
        const workbook = XLSX.read(data, {type: 'array'});
        
        let sheetEncontrada = false;
        let cabecerasDetectadas = [];
        datosOriginalesExcel = []; 

        console.log("Iniciando escaneo inteligente de hojas...");

        // PASO 1: Recorrer TODAS las hojas del libro de Excel
        for (let s = 0; s < workbook.SheetNames.length; s++) {
            const sheetName = workbook.SheetNames[s];
            const worksheet = workbook.Sheets[sheetName];
            
            const rawData = XLSX.utils.sheet_to_json(worksheet, { header: 1, defval: "" });
            if (rawData.length === 0) continue; 

            let headerRowIndex = -1;

            // PASO 2: Buscar la fila de cabeceras (máximo hasta la fila 20)
            for (let r = 0; r < Math.min(rawData.length, 20); r++) {
                const row = rawData[r];
                
                // Extraemos dinámicamente TODAS tus palabras clave del diccionario principal
                const todasLasPalabrasClave = Object.values(diccionariosDetect).flat();

                const pareceCabecera = row.some(celda => {
                    const val = String(celda).toLowerCase().trim();
                    return todasLasPalabrasClave.includes(val);
                });

                if (pareceCabecera) {
                    headerRowIndex = r;
                    break; 
                }
            }

            // PASO 3: Evaluar si la hoja tiene DATOS REALES debajo de la cabecera
            if (headerRowIndex !== -1) {
                let tieneDatosReales = false;
                
                // Detectar qué columnas son "ITEM" o correlativos para IGNORARLAS en la validación
                const cabecerasHoja = rawData[headerRowIndex].map(c => String(c).toLowerCase().trim());
                const indicesAIgnorar = [];
                cabecerasHoja.forEach((cab, idx) => {
                    if (cab === 'item' || cab === 'n°' || cab === 'nro') {
                        indicesAIgnorar.push(idx);
                    }
                });
                
                // Revisamos las filas que están justo debajo de las cabeceras
                for (let d = headerRowIndex + 1; d < rawData.length; d++) {
                    const rowData = rawData[d];
                    
                    // Comprobamos si esta fila tiene al menos UNA celda válida (y que no pertenezca a la columna ITEM)
                    const esFilaValida = rowData.some((celda, idx) => {
                        if (indicesAIgnorar.includes(idx)) return false; // Ignoramos si es la columna ITEM
                        return !esCeldaVaciaOError(celda);
                    });

                    if (esFilaValida) {
                        tieneDatosReales = true;
                        break; // Encontramos datos, detenemos la búsqueda en esta hoja
                    }
                }

                // PASO 4: Procesar solo si la hoja demostró tener datos reales
                if (tieneDatosReales) {
                    console.log(`✅ Hoja válida encontrada: "${sheetName}". Extrayendo datos...`);
                    
                    cabecerasDetectadas = rawData[headerRowIndex].map((c, index) => String(c).trim() || `Columna_Vacia_${index}`);
                    
                    // Extraer los datos, omitiendo también las filas individuales que sean puro #N/D
                    for (let i = headerRowIndex + 1; i < rawData.length; i++) {
                        const rawRow = rawData[i];
                        
                        // Si la fila solo tiene un correlativo en ITEM pero el resto es basura, se ignora
                        const esFilaTotalmenteBasura = !rawRow.some((celda, idx) => {
                            if (indicesAIgnorar.includes(idx)) return false; // Ignoramos si es la columna ITEM
                            return !esCeldaVaciaOError(celda);
                        });
                        
                        if (esFilaTotalmenteBasura) continue; 

                        const objFila = {};
                        cabecerasDetectadas.forEach((cabecera, idx) => {
                            const valorCelda = rawRow[idx];
                            objFila[cabecera] = esCeldaVaciaOError(valorCelda) ? "" : valorCelda;
                        });
                        
                        datosOriginalesExcel.push(objFila);
                    }
                    
                    sheetEncontrada = true;
                    break; // Salimos del bucle principal de hojas
                } else {
                    console.log(`⚠️ Hoja descartada: "${sheetName}". Solo contiene correlativos en ITEM y el resto es basura o #N/D.`);
                }
            }
        }

        // Validación final si el Excel entero era pura basura
        if (!sheetEncontrada || datosOriginalesExcel.length === 0) {
            alert("No se encontró ninguna hoja válida. El archivo parece estar completamente vacío o solo contiene correlativos con errores como #N/D.");
            document.getElementById('panelTransformacion').style.display = 'none';
            return;
        }

        llenarSelectores(cabecerasDetectadas);
        document.getElementById('panelTransformacion').style.display = 'flex';
        actualizarPrevisualizacion();
    };
    
    reader.readAsArrayBuffer(file);
}

// 2. AUTO-MAPPING INTELIGENTE
function llenarSelectores(cabeceras) {
    const selectsIds = Object.keys(diccionariosDetect);
    
    selectsIds.forEach(idSelect => {
        const selectElement = document.getElementById(idSelect);
        selectElement.innerHTML = '<option value="">-- No existe --</option>'; // Opción por defecto
        
        let mejorCoincidencia = "";

        // Llenar opciones
        cabeceras.forEach(cabecera => {
            const cabeceraLimpia = cabecera.toLowerCase().trim();
            const option = document.createElement('option');
            option.value = cabecera;
            option.text = cabecera;
            selectElement.appendChild(option);

            // Buscar si coincide con el diccionario
            if (diccionariosDetect[idSelect].includes(cabeceraLimpia)) {
                mejorCoincidencia = cabecera;
            }
        });

        // Si encontró una columna que se llama igual, la selecciona automáticamente
        if (mejorCoincidencia !== "") {
            selectElement.value = mejorCoincidencia;
        }
    });
}

// Función auxiliar para crear exactamente 11 dígitos
function generarSuministroAleatorio() {
    let codigo = '';
    
    // Generamos el primer dígito (del 1 al 9 para asegurar que no empiece con cero)
    codigo += Math.floor(Math.random() * 9) + 1;
    
    // Generamos los 10 dígitos restantes (del 0 al 9)
    for (let i = 0; i < 10; i++) {
        codigo += Math.floor(Math.random() * 10);
    }
    
    return codigo;
}

// 3. REGLAS DE LIMPIEZA
function limpiarSuministro(val) {
    // Si la celda viene completamente nula o indefinida desde el Excel
    if (!val) return generarSuministroAleatorio();
    
    // Elimina TODO lo que no sea un número (letras, espacios, guiones, etc.)
    const num = String(val).replace(/\D/g, ''); 
    
    // Si después de quitar las letras el resultado quedó vacío, genera el aleatorio
    return num === "" ? generarSuministroAleatorio() : num;
}

function limpiarTexto(val) {
    if (!val) return "-";
    // Convertimos a mayúsculas, quitamos espacios extra y saltos de línea
    let txt = String(val).toUpperCase().trim().replace(/[\r\n\t]/g, ' '); 
    
    // Si es mayor a 50 caracteres, lo recortamos inteligentemente
    if (txt.length > 50) {
        let truncado = txt.substring(0, 50);
        // Buscamos el último espacio para no cortar una palabra por la mitad
        let ultimoEspacio = truncado.lastIndexOf(" ");
        if (ultimoEspacio > 0) {
            truncado = truncado.substring(0, ultimoEspacio);
        }
        return truncado + "...";
    }
    return txt;
}

// Función exclusiva para limpiar el NOMBRE (Sin puntos, ni comas)
function limpiarNombre(val) {
    if (!val) return "-";
    
    // 1. Convertimos a mayúsculas, quitamos saltos de línea y espacios extra
    let txt = String(val).toUpperCase().trim().replace(/[\r\n\t]/g, ' '); 
    
    // 2. NUEVA REGLA: Eliminamos puntos, comas, puntos y comas, y dos puntos
    txt = txt.replace(/[.,;:]/g, '');
    
    // 3. Aplicamos el recorte inteligente si pasa de 50 caracteres
    if (txt.length > 50) {
        let truncado = txt.substring(0, 50);
        let ultimoEspacio = truncado.lastIndexOf(" ");
        if (ultimoEspacio > 0) {
            truncado = truncado.substring(0, ultimoEspacio);
        }
        return truncado + "...";
    }
    
    // Si al quitar los puntos/comas se quedó completamente vacío
    return txt.trim() === "" ? "-" : txt;
}

// Función para eliminar la urbanización si está duplicada al inicio de la calle
function limpiarCalleDuplicada(urb, calle) {
    // Si alguno está vacío o tiene el guion por defecto, devolvemos la calle (en mayúsculas si existe)
    if (!urb || !calle || urb === "-" || calle === "-") {
        return calle && calle !== "-" ? String(calle).toUpperCase() : calle;
    }

    // Normalizamos a mayúsculas (y las usaremos para el resultado final)
    const urbNorm = urb.toUpperCase().trim();
    const calleNorm = calle.toUpperCase().trim();

    if (calleNorm.startsWith(urbNorm) && urbNorm.length > 3) {
        // Cortamos usando la versión que ya está en mayúsculas (calleNorm)
        let nuevaCalle = calleNorm.substring(urbNorm.length).trim();

        nuevaCalle = nuevaCalle.replace(/^[.,\-;:_]\s*/, '').trim();

        return nuevaCalle === "" ? "-" : nuevaCalle;
    }

    // Retornamos la versión en mayúsculas directamente
    return calleNorm;
}

// Función exclusiva para limpiar el CICLO (Solo números, por defecto 1)
function limpiarCiclo(val) {
    // Si la celda viene completamente vacía o nula desde el Excel
    if (val === undefined || val === null || String(val).trim() === "") {
        return "1";
    }
    
    // Elimina cualquier carácter que no sea un dígito (borra guiones, letras, espacios)
    const num = String(val).replace(/\D/g, ''); 
    
    // Si después de la limpieza el resultado quedó vacío, se coloca un "1"
    return num === "" ? "1" : num;
}

// Función exclusiva para limpiar el NÚMERO (Máximo 8 caracteres)
function limpiarNumero(val) {
    if (!val) return "-";
    
    // 1. Quitamos saltos de línea y espacios extra
    let txt = String(val).trim().replace(/[\r\n\t]/g, ' '); 
    
    // 2. Si el texto tiene más de 8 caracteres, lo cortamos
    if (txt.length > 8) {
        // Cortamos exactamente a los 8 caracteres y quitamos espacios que queden en los bordes
        txt = txt.substring(0, 8).trim();
    }
    
    // 3. Si después de todo se quedó vacío, devolvemos el guion por defecto
    return txt === "" ? "-" : txt;
}

// Función para voltear la fecha a DD/MM/YYYY
function formatearFechaDDMMYYYY(fechaInput) {
    if (!fechaInput) return "-";
    // El input devuelve YYYY-MM-DD, lo separamos por el guion
    const partes = fechaInput.split('-'); 
    if (partes.length !== 3) return fechaInput; // Por si acaso
    
    // Lo rearmamos al revés
    return `${partes[2]}/${partes[1]}/${partes[0]}`; 
}

// 4. GENERAR LA VISTA PREVIA Y APLICAR REGLAS DE NEGOCIO
function actualizarPrevisualizacion() {
    if (datosOriginalesExcel.length === 0) return;

    // Capturar configuraciones
    const subActElement = document.getElementById('subActividadTransform');
    const tipoOrden = subActElement.value;
    const nombreSubAct = subActElement.options[subActElement.selectedIndex].text;
    
    // Capturar fechas y darles el formato DD/MM/YYYY
    const rawEmision = document.getElementById('fechaEmisionTransform').value;
    const rawEnvio = document.getElementById('fechaEnvioTransform').value;
    
    const fEmision = formatearFechaDDMMYYYY(rawEmision);
    const fEnvio = formatearFechaDDMMYYYY(rawEnvio);

    // Capturar mapeo actual
    const map = {
        suministro: document.getElementById('map_suministro').value,
        nombre: document.getElementById('map_nombre').value,
        localidad: document.getElementById('map_localidad').value,
        urbanizacion: document.getElementById('map_urbanizacion').value,
        calle: document.getElementById('map_calle').value,
        numero: document.getElementById('map_numero').value,
        ciclo: document.getElementById('map_ciclo').value,
        medidor: document.getElementById('map_medidor').value,
        documento: document.getElementById('map_documento').value
    };

    const tbody = document.querySelector('#tablaPreview tbody');
    tbody.innerHTML = '';
    datosLimpiosFinales = []; // Reiniciamos el arreglo final

    // Procesar fila por fila (Limitar preview a 100 filas para que no se congele el navegador)
    const limitePreview = Math.min(datosOriginalesExcel.length, 100);

    for (let i = 0; i < datosOriginalesExcel.length; i++) {
        const filaExcel = datosOriginalesExcel[i];
        
        // 1. Limpiamos individualmente Urbanización y Calle
        let urbLimpia = limpiarTexto(filaExcel[map.urbanizacion]);
        let calleLimpia = limpiarTexto(filaExcel[map.calle]);

        // 2. Aplicamos la regla de duplicidad (compara y corta si es necesario)
        calleLimpia = limpiarCalleDuplicada(urbLimpia, calleLimpia);

        // 3. Construimos la nueva fila limpia
        const filaLimpia = {
            'ITEM': i + 1,
            'SUMINISTRO': limpiarSuministro(filaExcel[map.suministro]),
            'NOMBRE': limpiarNombre(filaExcel[map.nombre]),
            'LOCALIDAD': limpiarTexto(filaExcel[map.localidad]),
            'URBANIZACION': urbLimpia, // Usamos la variable ya procesada
            'CALLE': calleLimpia,      // Usamos la variable sin el duplicado
            'NUMERO': limpiarNumero(filaExcel[map.numero]),
            'CICLO': limpiarCiclo(filaExcel[map.ciclo]),
            'MEDIDOR': limpiarTexto(filaExcel[map.medidor]),
            'N° DOCUMENTO': '', 
            'FECHA EMISION': fEmision,
            'FECHA ENVIO': fEnvio,
            'CARGA_RD': '',
            'ORDEN_RD': '',
            'TIPO_ORDEN': tipoOrden
        };

        // --- LÓGICA ESPECIAL PARA N° DOCUMENTO ---
        let numDocFinal = "";

        if (nombreSubAct === 'COMUNICACIÓN TARIFA' && map.documento === '') {
            numDocFinal = filaExcel['ITEM'] || filaExcel['item'] || (i + 1);
        } else if (nombreSubAct.includes('RESOLUCION')) {
            let rec = String(filaExcel['RECLAMO'] || filaExcel['reclamo'] || '').replace(/[a-zA-Z]/g, '');
            let res = String(filaExcel['RESOLUCION'] || filaExcel['resolucion'] || '').replace(/[a-zA-Z]/g, '');
            numDocFinal = `${rec}-${res}`;
        } else if (map.documento && filaExcel[map.documento]) {
            numDocFinal = String(filaExcel[map.documento]).trim();
        } else {
            numDocFinal = i + 1;
        }

        // NUEVA REGLA ESTRICTA: Reemplazar cualquier cosa que NO sea un dígito (\d) o un guion (-) por vacío
        numDocFinal = String(numDocFinal).replace(/[^\d-]/g, '');

        // Regla final: Nunca debe ir vacío. Si al limpiarle las letras/puntos quedó vacío, le asignamos el correlativo
        filaLimpia['N° DOCUMENTO'] = numDocFinal === "" ? (i + 1) : numDocFinal;

        // Guardamos en la memoria total
        datosLimpiosFinales.push(filaLimpia);

        // Solo dibujamos hasta el límite en el HTML para evitar lag
        if (i < limitePreview) {
            const tr = document.createElement('tr');
            Object.values(filaLimpia).forEach(valor => {
                const td = document.createElement('td');
                td.innerText = valor;
                tr.appendChild(td);
            });
            tbody.appendChild(tr);
        }
    }
}

// 5. ENVIAR A PYTHON PARA DESCARGAR
async function generarZipTransformado() {
    if (datosLimpiosFinales.length === 0) return alert("No hay datos para procesar");

    const btn = document.querySelector('.btn-descarga-premium');
    btn.innerHTML = "Generando...";
    btn.disabled = true;

    // Nombre del archivo base solicitado
    const subActElement = document.getElementById('subActividadTransform');
    const nombreSubAct = subActElement.options[subActElement.selectedIndex].text;
    const fechaActual = new Date().toISOString().split('T')[0];
    const nombreBase = `${nombreSubAct}_${fechaActual}`;

    // Como ya limpiamos TODO en Javascript, solo le mandamos el JSON resultante al Backend
    // para que lo empaquete en un ZIP (Es mucho más eficiente).
    
    const formData = new FormData();
    formData.append('datos_limpios', JSON.stringify(datosLimpiosFinales));
    formData.append('nombre_base', nombreBase);

    try {
        const response = await fetch('/descargar_transformado', {
            method: 'POST',
            body: formData
        });

        if (!response.ok) throw new Error("Error generando el archivo");

        const blob = await response.blob();
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `${nombreBase}.zip`;
        document.body.appendChild(a);
        a.click();
        a.remove();

    } catch (error) {
        alert("Error: " + error.message);
    } finally {
        btn.innerHTML = `<svg width="18" height="18" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4"></path></svg> DESCARGAR ZIP FINAL`;
        btn.disabled = false;
    }
}


/////// GESTIÓN DE EMPLEADOS ///////
document.addEventListener('DOMContentLoaded', function() {
    
    // Variables globales para la paginación
    let empleadosData = []; // Guardará todos los datos originales
    let empleadosFiltrados = []; // Guardará los datos después de buscar
    let paginaActual = 1;
    const registrosPorPagina = 10; // <--- Cambia esto si quieres más registros por página

    const tbody = document.getElementById('tbody-empleados');
    const infoPaginacion = document.getElementById('info-paginacion');
    const controlesPaginacion = document.getElementById('controles-paginacion');

    // 1. FUNCIÓN PARA CARGAR LOS EMPLEADOS DESDE LA API
    function cargarListaEmpleados() {
        tbody.innerHTML = '<tr><td colspan="7" style="text-align:center; padding: 20px;">Cargando empleados...</td></tr>';

        fetch('/api/empleados/listar')
            .then(response => response.json())
            .then(data => {
                empleadosData = data;
                empleadosFiltrados = data; // Al inicio, los filtrados son todos
                renderizarTabla();
            })
            .catch(error => {
                console.error("Error al cargar:", error);
                tbody.innerHTML = '<tr><td colspan="7" style="text-align:center; color:red; padding: 20px;">Error al cargar los datos.</td></tr>';
            });
    }

    // 2. FUNCIÓN PARA DIBUJAR LA TABLA SEGÚN LA PÁGINA
    function renderizarTabla() {
        tbody.innerHTML = '';

        // Calcular índices para cortar el arreglo
        const inicio = (paginaActual - 1) * registrosPorPagina;
        const fin = inicio + registrosPorPagina;
        const datosPagina = empleadosFiltrados.slice(inicio, fin);

        if (datosPagina.length === 0) {
            tbody.innerHTML = '<tr><td colspan="7" style="text-align:center; padding: 20px;">No se encontraron registros.</td></tr>';
        } else {
            // Iteramos solo los datos de la página actual
            datosPagina.forEach(emp => {
                const rowClass = emp.estado !== 'ACTIVO' ? 'row-inactive' : '';
                const badgeClass = emp.estado === 'ACTIVO' ? 'badge-success' : 'badge-danger';
                
                const tr = document.createElement('tr');
                if(rowClass) tr.className = rowClass;
                
                tr.innerHTML = `
                    <td class="col-checkbox"><input type="checkbox" class="check-item" value="${emp.id}"></td>
                    <td class="fw-bold">${emp.dni || '-'}</td>
                    <td><div class="user-name">${emp.apellidos_nombres || '-'}</div></td>
                    <td>${emp.area || '-'}</td>
                    <td class="text-muted">${emp.cargo || '-'}</td>
                    <td><span class="badge ${badgeClass}">${emp.estado || 'DESCONOCIDO'}</span></td>
                    <td class="col-actions">
                        <button class="action-btn view-btn" data-id="${emp.id}" title="Ver Detalles">
                            <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/></svg>
                        </button>

                        <button class="action-btn edit-btn" data-id="${emp.id}" title="Editar">
                            <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"/><path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z"/></svg>
                        </button>
                        <button class="action-btn delete-btn" data-id="${emp.id}" title="Eliminar">
                            <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="3 6 5 6 21 6"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/><line x1="10" y1="11" x2="10" y2="17"/><line x1="14" y1="11" x2="14" y2="17"/></svg>
                        </button>
                    </td>
                `;
                tbody.appendChild(tr);
            });
        }

        actualizarPaginacion();
    }

    // 3. FUNCIÓN PARA DIBUJAR LOS BOTONES DE PAGINACIÓN (Estilo: Anterior | pag. X de Y | Siguiente)
    function actualizarPaginacion() {
        const totalRegistros = empleadosFiltrados.length;
        // Si no hay registros, asumimos al menos 1 página vacía para que no diga "pag. 1 de 0"
        const totalPaginas = Math.max(1, Math.ceil(totalRegistros / registrosPorPagina)); 
        
        // Texto informativo de la izquierda (Opcional, lo mantenemos por si te gusta)
        const inicioInfo = totalRegistros === 0 ? 0 : ((paginaActual - 1) * registrosPorPagina) + 1;
        const finInfo = Math.min(paginaActual * registrosPorPagina, totalRegistros);
        infoPaginacion.textContent = `Mostrando ${inicioInfo} a ${finInfo} de ${totalRegistros} registros`;

        // Limpiar controles de la derecha
        controlesPaginacion.innerHTML = '';

        // Botón "Anterior"
        const btnPrev = document.createElement('button');
        btnPrev.className = 'page-btn';
        btnPrev.textContent = 'Anterior';
        btnPrev.disabled = paginaActual === 1 || totalRegistros === 0;
        btnPrev.onclick = () => { 
            if (paginaActual > 1) {
                paginaActual--; 
                renderizarTabla(); 
            }
        };
        controlesPaginacion.appendChild(btnPrev);

        // Texto "pag. X de Y"
        const textPage = document.createElement('span');
        textPage.style.padding = '6px 12px';
        textPage.style.fontSize = '13px';
        textPage.style.color = '#475569';
        textPage.style.fontWeight = '500';
        textPage.textContent = `pag. ${paginaActual} de ${totalPaginas}`;
        controlesPaginacion.appendChild(textPage);

        // Botón "Siguiente"
        const btnNext = document.createElement('button');
        btnNext.className = 'page-btn';
        btnNext.textContent = 'Siguiente';
        btnNext.disabled = paginaActual >= totalPaginas || totalRegistros === 0;
        btnNext.onclick = () => { 
            if (paginaActual < totalPaginas) {
                paginaActual++; 
                renderizarTabla(); 
            }
        };
        controlesPaginacion.appendChild(btnNext);
    }

    // 4. BÚSQUEDA EN TIEMPO REAL RE-ADAPTADA
    const searchInput = document.getElementById('buscar-empleado');
    if (searchInput) {
        searchInput.addEventListener('input', function(e) {
            const searchTerm = e.target.value.toLowerCase().trim();
            
            // Filtramos el arreglo original directamente
            empleadosFiltrados = empleadosData.filter(emp => {
                const filaTexto = `${emp.dni} ${emp.apellidos_nombres} ${emp.area} ${emp.cargo} ${emp.estado}`.toLowerCase();
                return filaTexto.includes(searchTerm);
            });
            
            // Regresamos a la página 1 cuando se busca algo nuevo
            paginaActual = 1;
            renderizarTabla();
        });
    }

    // 5. ESCUCHA DE ACCIONES EN LA TABLA (Ver, Editar, Eliminar)
    tbody.addEventListener('click', function(e) {
        // 5a. Lógica para VER PERFIL
        const btnVer = e.target.closest('.view-btn');
        if (btnVer) {
            const idEmpleado = btnVer.getAttribute('data-id');
            abrirPerfil(idEmpleado);
        }

        // 5b. Lógica para ELIMINAR (CESAR) <--- INSERTA ESTO AQUÍ
        const btnEliminar = e.target.closest('.delete-btn');
        if (btnEliminar) {
            const idEmpleado = btnEliminar.getAttribute('data-id');
            
            // Usamos una confirmación simple del navegador
            if (confirm('¿Estás seguro de que deseas cambiar el estado de este empleado a CESADO?')) {
                
                fetch(`/empleado/cesar/${idEmpleado}`, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' }
                })
                .then(response => response.json())
                .then(data => {
                    if (data.success) {
                        alert('Empleado cesado correctamente.');
                        cargarListaEmpleados(); // Recarga los datos de la API para actualizar la tabla
                    } else {
                        alert('Error al procesar: ' + data.message);
                    }
                })
                .catch(error => {
                    console.error("Error:", error);
                    alert('Ocurrió un error en la comunicación con el servidor.');
                });
            }
        }
    });

    // Función que divide la pantalla y llena los datos
    function abrirPerfil(id_empleado) {
        const tabla = document.getElementById('columna-tabla');
        const perfil = document.getElementById('columna-perfil');
        
        // Animamos la vista (encogemos tabla y mostramos perfil)
        tabla.classList.add('comprimida');
        perfil.classList.add('abierto');
        
        // Buscamos al empleado en tu arreglo de datos que ya está cargado en memoria
        const emp = empleadosFiltrados.find(e => e.id == id_empleado);
        
        if(emp) {
            // Llenamos los datos en el HTML
            document.getElementById('perfil-nombre').textContent = emp.apellidos_nombres || 'Sin Nombre';
            document.getElementById('perfil-cargo').textContent = emp.cargo || 'Sin Cargo asignado';
            document.getElementById('perfil-dni').textContent = emp.dni || '-';
            document.getElementById('perfil-area').textContent = emp.area || '-';
            
            document.getElementById('perfil-ingreso').textContent = emp.fecha_ingreso || '-';
            document.getElementById('perfil-cese').textContent = emp.fecha_cese || '-';
            document.getElementById('perfil-fecha-nac').textContent = emp.fecha_nacimiento || '-';
            document.getElementById('perfil-sueldo').textContent = emp.sueldo_basico || '0.00';
            document.getElementById('perfil-banco').textContent = emp.banco || '-';
            document.getElementById('perfil-cuenta').textContent = emp.numero_cuenta || '-';
            document.getElementById('perfil-cci').textContent = emp.cci || '-';
            
            // Horarios
            document.getElementById('perfil-hora-ingreso').textContent = emp.hora_ingreso || '-';
            document.getElementById('perfil-hora-salida').textContent = emp.hora_salida || '-';
            
            // Actualizar el estado y sus colores
            const badgeEstado = document.getElementById('perfil-estado');
            badgeEstado.textContent = emp.estado || 'DESCONOCIDO';
            badgeEstado.className = 'badge ' + (emp.estado === 'ACTIVO' ? 'badge-success' : 'badge-danger');
            
            // Actualizar la foto
            const imgFoto = document.getElementById('perfil-foto');
            imgFoto.src = emp.foto_url ? emp.foto_url : 'https://cdn-icons-png.flaticon.com/512/149/149071.png';
        }
    }

    // Exponemos la función cerrarPerfil a "window" para que el botón HTML la pueda ejecutar
    window.cerrarPerfil = function() {
        const tabla = document.getElementById('columna-tabla');
        const perfil = document.getElementById('columna-perfil');
        
        tabla.classList.remove('comprimida');
        perfil.classList.remove('abierto');
    };

    // 6. LÓGICA PARA EL MODAL DE REPORTES (ACTUALIZADO CON FECHAS)
    const modal = document.getElementById('modal-reportes');
    const btnReporte = document.getElementById('btn-generar-reporte');

    if (btnReporte) {
        btnReporte.onclick = function() {
            modal.style.display = "flex";
            cargarEmpleadosSelect();

            document.getElementById('tipo-dashboard').value = 'todos';
            document.getElementById('tipo-dashboard').dispatchEvent(new Event('change'));
            
            // AUTOCOMPLETAR FECHAS: 1er y último día del mes actual
            const inputInicio = document.getElementById('fecha-inicio');
            const inputFin = document.getElementById('fecha-fin');
            
            if (!inputInicio.value || !inputFin.value) {
                const hoy = new Date();
                // Formato YYYY-MM-DD
                const primerDia = new Date(hoy.getFullYear(), hoy.getMonth(), 1).toISOString().split('T')[0];
                const ultimoDia = new Date(hoy.getFullYear(), hoy.getMonth() + 1, 0).toISOString().split('T')[0];
                
                inputInicio.value = primerDia;
                inputFin.value = ultimoDia;
            }

            // Dibuja Áreas y Estados
            inicializarGraficos();
            
            // Dibuja Asistencias automáticamente con las fechas por defecto
            if(window.actualizarReportesPorFecha) {
                window.actualizarReportesPorFecha();
            }
        }
    }

    // Función global para cerrar el modal
    window.cerrarModalReportes = function() {
        modal.style.display = "none";
    };

    // Cerrar si hacen clic fuera del fondo oscuro
    window.onclick = function(event) {
        if (event.target == modal) {
            modal.style.display = "none";
        }
    };

    // 7. FUNCIÓN PARA PROCESAR DATOS Y CREAR GRÁFICOS (Áreas y Estados)
    function inicializarGraficos() {
        if (empleadosData.length === 0) return;

        const conteoAreas = {};
        const conteoEstados = { 'ACTIVO': 0, 'CESADO': 0 };

        empleadosData.forEach(emp => {
            const area = emp.area || 'Sin Área';
            conteoAreas[area] = (conteoAreas[area] || 0) + 1;
            
            const estado = emp.estado || 'DESCONOCIDO';
            if (conteoEstados.hasOwnProperty(estado)) {
                conteoEstados[estado]++;
            }
        });

        const ctxAreas = document.getElementById('chartAreas').getContext('2d');
        if (window.myChart1) window.myChart1.destroy();
        window.myChart1 = new Chart(ctxAreas, {
            type: 'doughnut',
            data: {
                labels: Object.keys(conteoAreas),
                datasets: [{
                    data: Object.values(conteoAreas),
                    backgroundColor: ['#0f172a', '#1e3a8a', '#3b82f6', '#94a3b8', '#cbd5e1']
                }]
            },
            options: { responsive: true, maintainAspectRatio: false }
        });

        const ctxEstados = document.getElementById('chartEstados').getContext('2d');
        if (window.myChart2) window.myChart2.destroy();
        window.myChart2 = new Chart(ctxEstados, {
            type: 'bar',
            data: {
                labels: ['Activos', 'Cesados'],
                datasets: [{
                    label: 'Personal',
                    data: [conteoEstados['ACTIVO'], conteoEstados['CESADO']],
                    backgroundColor: ['#10b981', '#ef4444']
                }]
            },
            options: { responsive: true, maintainAspectRatio: false, scales: { y: { beginAtZero: true } } }
        });
    }

    // 8. LÓGICA PARA EL GRÁFICO DE ASISTENCIAS Y GERENCIALES CON FILTRO DE FECHAS
    window.actualizarReportesPorFecha = function() {
        const fInicio = document.getElementById('fecha-inicio').value;
        const fFin = document.getElementById('fecha-fin').value;
        const tipo = document.getElementById('tipo-dashboard').value; // Leemos el tipo seleccionado
        const empleado = document.getElementById('select-empleado').value;

        if (!fInicio || !fFin) {
            alert("Por favor selecciona ambos rangos de fecha.");
            return;
        }

        // =========================================================
        // A. LÓGICA DE VISIBILIDAD (Solo ocurre al hacer clic)
        // =========================================================
        const contAreas = document.getElementById('container-areas');
        const contEstados = document.getElementById('container-estados');
        const contAsistencias = document.getElementById('container-asistencias');
        const contIncidencias = document.getElementById('container-incidencias');
        const contGastos = document.getElementById('container-gastos');

        // Ocultamos todos por defecto
        contAreas.style.display = 'none';
        contEstados.style.display = 'none';
        contAsistencias.style.display = 'none';
        contIncidencias.style.display = 'none';
        contGastos.style.display = 'none';

        // Mostramos según selección
        if (tipo === 'todos') {
            contAreas.style.display = 'block';
            contEstados.style.display = 'block';
            contAsistencias.style.display = 'block';
            contIncidencias.style.display = 'block';
            contGastos.style.display = 'block';
        } else if (tipo === 'operativo') {
            contAreas.style.display = 'block';
            contEstados.style.display = 'block';
        } else if (tipo === 'asistencias') {
            contAsistencias.style.display = 'block';
        } else if (tipo === 'gerencial') {
            contIncidencias.style.display = 'block';
            contGastos.style.display = 'block';
        }

        // =========================================================
        // B. ACTUALIZACIÓN DE DATOS (Las gráficas ocultas igual se actualizan en memoria)
        // =========================================================
        
        // 1. Llamamos a la API para el Gráfico de Asistencias
        fetch(`/api/reportes/asistencia?inicio=${fInicio}&fin=${fFin}&empleado=${empleado}`)
            .then(res => res.json())
            .then(data => {
                renderizarGraficoAsistencia(data);
            })
            .catch(err => {
                console.error("Error obteniendo asistencias:", err);
                renderizarGraficoAsistencia({ A: 180, F: 12, DM: 4, LSG: 2 }); 
            });

        // 2. Llamamos a las gráficas gerenciales
        cargarGraficasGerenciales(fInicio, fFin, empleado);
    };

    function renderizarGraficoAsistencia(data) {
        const ctx = document.getElementById('chartAsistencias').getContext('2d');
        
        if (window.myChartAsistencia) window.myChartAsistencia.destroy();

        window.myChartAsistencia = new Chart(ctx, {
            type: 'bar',
            data: {
                // Ponemos todas las descripciones de tu tabla como etiquetas
                labels: [
                    'Día Asistido (A)', 'Dom. Trabajado (DT)', 'Fer. Trabajado (FT)', 
                    'Lic. con Goce (LG)', 'Descanso Médico (DM)', 'Vacaciones (V)', 
                    'Lic. sin Goce (LSG)', 'Falta (F)', 'Renunció (R)', 
                    'Susp. Perfecta (SU)', 'Cese (CE)', 'Feriado Ganado (FG)', 
                    'Lic. Defunción (LD)', 'Día Compensado (DC)', 'Asist. Proyectada (AP)', 
                    'Lic. Paternidad (LP)', 'Térm. Contrato (TC)'
                ],
                datasets: [{
                    label: 'Total de Registros',
                    // Mapeamos exactamente las 17 claves que envía Python
                    data: [
                        data.A || 0, data.DT || 0, data.FT || 0, data.LG || 0, 
                        data.DM || 0, data.V || 0, data.LSG || 0, data.F || 0, 
                        data.R || 0, data.SU || 0, data.CE || 0, data.FG || 0, 
                        data.LD || 0, data.DC || 0, data.AP || 0, data.LP || 0, 
                        data.TC || 0
                    ],
                    // Añadimos una paleta de 17 colores para diferenciar las barras
                    backgroundColor: [
                        '#10b981', '#059669', '#047857', '#3b82f6', 
                        '#f59e0b', '#8b5cf6', '#6366f1', '#ef4444', 
                        '#b91c1c', '#7f1d1d', '#111827', '#14b8a6', 
                        '#6b7280', '#0ea5e9', '#84cc16', '#d946ef', 
                        '#4b5563'
                    ],
                    borderRadius: 4
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    title: { display: true, text: 'Récord General de Eventos (Periodo Seleccionado)' },
                    legend: { display: false } // Ocultamos la leyenda para no saturar la vista con 17 items
                },
                scales: {
                    x: {
                        ticks: {
                            font: { size: 10 },
                            maxRotation: 45, // Inclinamos el texto para que quepan las 17 etiquetas
                            minRotation: 45
                        }
                    }
                }
            }
        });
    }

    async function cargarGraficasGerenciales(inicio, fin, empleado) {
    try {
        const response = await fetch(`/api/reportes/gastos_incidencias?inicio=${inicio}&fin=${fin}&empleado=${empleado}`);
        const data = await response.json();
    
            // ----------------------------------------------------
            // A. LLENAR TABLAS DE RANKING (NUEVO)
            // ----------------------------------------------------
            const tbodyGastos = document.getElementById('listado-gastos');
            if (tbodyGastos && data.ranking_gastos) {
                tbodyGastos.innerHTML = '';
                data.ranking_gastos.slice(0, 10).forEach(emp => {
                    tbodyGastos.innerHTML += `
                        <tr>
                            <td style="text-align: left; font-weight: 500;">${emp.nombre}</td>
                            <td style="text-align: left;">${emp.area}</td> <td style="text-align: right;">S/ ${parseFloat(emp.pasajes).toFixed(2)}</td>
                            <td style="text-align: right; font-weight: bold;">S/ ${parseFloat(emp.viaticos).toFixed(2)}</td>
                        </tr>
                    `;
                });
            }

            const tbodyIncidencias = document.getElementById('listado-incidencias');
            if (tbodyIncidencias && data.ranking_incidencias) {
                tbodyIncidencias.innerHTML = '';
                data.ranking_incidencias.slice(0, 10).forEach(emp => {
                    tbodyIncidencias.innerHTML += `
                        <tr>
                            <td style="text-align: left;">${emp.nombre}</td>
                            <td style="text-align: left;">${emp.area}</td> <td style="text-align: center;"><span class="ranking-badge" style="background: #ffebee; color: #c62828;">${emp.faltas}</span></td>
                            <td style="text-align: center;"><span class="ranking-badge" style="background: #fff3e0; color: #ef6c00;">${emp.dm}</span></td>
                        </tr>
                    `;
                });
            }

            

        // ----------------------------------------------------
        // B. GRÁFICA DE INCIDENCIAS POR DÍA (Faltas y DM)
        // ----------------------------------------------------
        const ctxIncidencias = document.getElementById('chartIncidencias').getContext('2d');
        if (window.myChartIncidencias) window.myChartIncidencias.destroy();

        window.myChartIncidencias = new Chart(ctxIncidencias, {
            type: 'bar',
            data: {
                labels: Object.keys(data.incidencias), // ['Lunes', 'Martes'...]
                datasets: [{
                    label: 'Cantidad de Inasistencias (Faltas/DM)',
                    data: Object.values(data.incidencias),
                    // Usamos colores cálidos (rojo/naranja) para simular el "calor" de la incidencia
                    backgroundColor: 'rgba(239, 68, 68, 0.8)', 
                    borderColor: 'rgba(220, 38, 38, 1)',
                    borderWidth: 1,
                    borderRadius: 4
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    title: { display: true, text: 'Frecuencia de Incidencias por Día (Mapa de Faltas)' }
                }
            }
        });

        // ----------------------------------------------------
        // C. PROYECCIÓN DE GASTOS (Viáticos y Pasajes)
        // ----------------------------------------------------
        const ctxGastos = document.getElementById('chartGastos').getContext('2d');
        if (window.myChartGastos) window.myChartGastos.destroy();

        window.myChartGastos = new Chart(ctxGastos, {
            type: 'bar',
            data: {
                labels: data.gastos.areas,
                datasets: [
                    {
                        label: 'Viáticos (S/)',
                        data: data.gastos.viaticos,
                        backgroundColor: '#3b82f6', // Azul
                        borderRadius: 4
                    },
                    {
                        label: 'Pasajes (S/)',
                        data: data.gastos.pasajes,
                        backgroundColor: '#10b981', // Verde esmeralda
                        borderRadius: 4
                    }
                ]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    title: { display: true, text: 'Proyección de Gastos Operativos por Área' },
                    tooltip: {
                        callbacks: {
                            label: function(context) {
                                return context.dataset.label + ': S/ ' + context.parsed.y.toFixed(2);
                            }
                        }
                    }
                },
                scales: {
                    x: { stacked: true }, // Apila los pasajes encima de los viáticos
                    y: { stacked: true }
                }
            }
        });

    } catch (error) {
        console.error('Error cargando gráficas gerenciales:', error);
    }
}

// =================================================================
    // NUEVO: LÓGICA PARA OCULTAR/MOSTRAR GRÁFICAS SEGÚN EL SELECTOR
    // =================================================================
    const selectorDashboard = document.getElementById('tipo-dashboard');
    
    if (selectorDashboard) {
        selectorDashboard.addEventListener('change', function() {
            const tipo = this.value; // 'todos', 'asistencias', 'operativo', 'gerencial'
            
            // Referencias a los contenedores
            const contAreas = document.getElementById('container-areas');
            const contEstados = document.getElementById('container-estados');
            const contAsistencias = document.getElementById('container-asistencias');
            const contIncidencias = document.getElementById('container-incidencias');
            const contGastos = document.getElementById('container-gastos');
            const contRankingIncidencias = document.getElementById('container-ranking-incidencias');
            const contRankingGastos = document.getElementById('container-ranking-gastos');

            // 1. Ocultamos todos por defecto
            contAreas.style.display = 'none';
            contEstados.style.display = 'none';
            contAsistencias.style.display = 'none';
            contIncidencias.style.display = 'none';
            contGastos.style.display = 'none';
            if(contRankingIncidencias) contRankingIncidencias.style.display = 'none';
            if(contRankingGastos) contRankingGastos.style.display = 'none';

            // 2. Mostramos los correspondientes según el tipo seleccionado
            if (tipo === 'todos') {
                contAreas.style.display = 'block';
                contEstados.style.display = 'block';
                contAsistencias.style.display = 'block';
                contIncidencias.style.display = 'block';
                contGastos.style.display = 'block';
                if(contRankingIncidencias) contRankingIncidencias.style.display = 'block';
                if(contRankingGastos) contRankingGastos.style.display = 'block';
            } 
            else if (tipo === 'operativo') {
                contAreas.style.display = 'block';
                contEstados.style.display = 'block';
            } 
            else if (tipo === 'asistencias') {
                contAsistencias.style.display = 'block';
            } 
            else if (tipo === 'gerencial') {
                contIncidencias.style.display = 'block';
                contGastos.style.display = 'block';
                if(contRankingIncidencias) contRankingIncidencias.style.display = 'block';
                if(contRankingGastos) contRankingGastos.style.display = 'block'
            }
        });
    }

    let selectEmpleadoInstance = null;

    // ===============================
    // CARGAR EMPLEADOS AL SELECT
    // ===============================
    function cargarEmpleadosSelect() {

        fetch('/api/empleados/select')
            .then(response => {
                if (!response.ok) throw new Error('Error al obtener empleados');
                return response.json();
            })
            .then(data => {

                const select = document.getElementById('select-empleado');

                // Limpiar por si se vuelve a abrir el modal
                select.innerHTML = '<option value="">Todos</option>';

                data.forEach(emp => {
                    const option = document.createElement('option');
                    option.value = emp.id;
                    option.textContent = `${emp.nombre} (${emp.dni})`;
                    select.appendChild(option);
                });

                // Destruir si ya existe (evita duplicados)
                if (selectEmpleadoInstance) {
                    selectEmpleadoInstance.destroy();
                }

                // Inicializar TomSelect
                selectEmpleadoInstance = new TomSelect('#select-empleado', {
                    create: false,
                    sortField: {
                        field: "text",
                        direction: "asc"
                    },
                    placeholder: "Buscar empleado..."
                });

            })
            .catch(error => {
                console.error('Error cargando empleados:', error);
            });
    }

    // INICIAR
    cargarListaEmpleados();
});

// Función para Exportar a EXCEL Profesional
function exportarExcel() {
    const inicio = document.getElementById('fecha-inicio').value;
    const fin = document.getElementById('fecha-fin').value;
    const tipo = document.getElementById('tipo-dashboard').value;
    const empleado = document.getElementById('select-empleado').value;

    if (!inicio || !fin) return alert("Seleccione fechas");

    window.location.href = `/api/exportar/excel?inicio=${inicio}&fin=${fin}&tipo=${tipo}&empleado=${empleado}`;
}

// Función para Exportar a PDF tipo Informe
function exportarPDF() {
    const inicio = document.getElementById('fecha-inicio').value;
    const fin = document.getElementById('fecha-fin').value;
    const tipo = document.getElementById('tipo-dashboard').value;

    if (!inicio || !fin) return alert("Seleccione fechas");

    window.location.href = `/api/exportar/pdf?inicio=${inicio}&fin=${fin}&tipo=${tipo}`;
}

// ==========================================
// LÓGICA DE LA VISTA DIVIDIDA (PERFIL)
// ==========================================
function abrirPerfil(id_empleado) {
        const tabla = document.getElementById('columna-tabla');
        const perfil = document.getElementById('columna-perfil');
        
        tabla.classList.add('comprimida');
        perfil.classList.add('abierto');
        
        const emp = empleadosFiltrados.find(e => e.id == id_empleado);
        
        if(emp) {
            // -- Cabecera --
            document.getElementById('perfil-nombre').textContent = emp.apellidos_nombres || 'Sin Nombre';
            document.getElementById('perfil-cargo').textContent = emp.cargo || 'Sin Cargo';
            
            const badgeEstado = document.getElementById('perfil-estado');
            badgeEstado.textContent = emp.estado || 'DESCONOCIDO';
            badgeEstado.className = 'badge ' + (emp.estado === 'ACTIVO' ? 'badge-success' : 'badge-danger');
            
            document.getElementById('perfil-foto').src = emp.foto_url ? emp.foto_url : 'https://cdn-icons-png.flaticon.com/512/149/149071.png';

            // -- Datos Personales --
            document.getElementById('p-dni').textContent = emp.dni || '-';
            document.getElementById('p-fnac').textContent = emp.fecha_nac || '-';
            document.getElementById('p-sexo').textContent = emp.sexo || '-';
            document.getElementById('p-ecivil').textContent = emp.estado_civil || '-';
            document.getElementById('p-tel').textContent = emp.telefono || '-';
            document.getElementById('p-correo').textContent = emp.correo || '-';
            document.getElementById('p-dir').textContent = emp.direccion || '-';

            // -- Datos Laborales --
            document.getElementById('p-area').textContent = emp.area || '-';
            document.getElementById('p-contrato').textContent = emp.tipo_contrato || '-';
            document.getElementById('p-regimen').textContent = emp.regimen || '-';
            document.getElementById('p-jornada').textContent = emp.jornada || '-';
            document.getElementById('p-fingreso').textContent = emp.fecha_ingreso || '-';
            document.getElementById('p-fcese').textContent = emp.fecha_cese || '-';
            
            document.getElementById('p-hingreso').textContent = emp.hora_ingreso || '-';
            document.getElementById('p-hsalida').textContent = emp.hora_salida || '-';
            document.getElementById('p-href-ini').textContent = emp.ref_inicio || '-';
            document.getElementById('p-href-fin').textContent = emp.ref_fin || '-';

            // -- Remuneración --
            document.getElementById('p-sueldo').textContent = emp.sueldo ? `${emp.moneda === 'USD' ? '$' : 'S/'} ${emp.sueldo}` : '-';
            document.getElementById('p-moneda').textContent = emp.moneda || '-';
            document.getElementById('p-asigfam').textContent = emp.asig_fam || '0.00';
            document.getElementById('p-bono').textContent = emp.bono || '0.00';

            // -- Datos Bancarios --
            document.getElementById('p-banco').textContent = emp.banco || '-';
            document.getElementById('p-tipocta').textContent = emp.tipo_cuenta || '-';
            document.getElementById('p-cuenta').textContent = emp.numero_cuenta || '-';
            document.getElementById('p-cci').textContent = emp.cci || '-';
        }
    }

// Función para cerrar el panel
function cerrarPerfil() {
    const tabla = document.getElementById('columna-tabla');
    const perfil = document.getElementById('columna-perfil');
    
    tabla.classList.remove('comprimida');
    perfil.classList.remove('abierto');
}

// Escuchar los clics de la tabla de forma inteligente (Delegación de eventos)
// Asumiendo que tu <tbody> tiene un ID, si no, usa document.querySelector('tbody')
document.querySelector('tbody').addEventListener('click', function(e) {
    // Si se hace clic en el botón del ojito o su ícono SVG
    const btnVer = e.target.closest('.view-btn');
    
    if (btnVer) {
        const idEmpleado = btnVer.getAttribute('data-id');
        abrirPerfil(idEmpleado);
    }
});


document.addEventListener('DOMContentLoaded', function() {
    
    // VARIABLE GLOBAL: Nos dice si estamos creando o editando
    let empleadoIdEnEdicion = null;

    let visorDocumentosArray = []; // Guardará los documentos actuales
    let visorIndexActual = 0;      // Saber qué documento estamos viendo

    // --- LÓGICA DEL MODAL Y PESTAÑAS ---
    const modalEmpleado = document.getElementById('modal-nuevo-empleado');
    const btnAbrirModal = document.getElementById('btn-nuevo-empleado');
    const btnCerrarModalX = document.getElementById('btn-close-modal');
    const btnCerrarModalFoot = document.getElementById('btn-cancelar-modal');
    const btnGuardarFinal = document.getElementById('btn-guardar-final');

    // Función para abrir (Creación Nueva)
    if (btnAbrirModal) {
        btnAbrirModal.addEventListener('click', () => {
            empleadoIdEnEdicion = null; // Modo Creación
            document.querySelector('#modal-nuevo-empleado h2').innerText = "Nuevo Empleado";
            btnGuardarFinal.innerText = "Guardar Empleado";
            
            // Ocultar y limpiar la zona de documentos al crear nuevo
            const seccionDocs = document.getElementById('seccion-documentos-actuales');
            const listaDocs = document.getElementById('lista-documentos');
            if(seccionDocs) seccionDocs.style.display = 'none';
            if(listaDocs) listaDocs.innerHTML = '';
            
            modalEmpleado.classList.add('mostrar-modal');
        });
    }

    // Funciones para cerrar
    const cerrarModal = () => {
        modalEmpleado.classList.remove('mostrar-modal');
        document.getElementById('form-empleado').reset(); 
        empleadoIdEnEdicion = null; // Reiniciamos la variable
        
        // Limpiamos la lista visual de documentos
        const seccionDocs = document.getElementById('seccion-documentos-actuales');
        const listaDocs = document.getElementById('lista-documentos');
        if(seccionDocs) seccionDocs.style.display = 'none';
        if(listaDocs) listaDocs.innerHTML = '';
    };
    
    if (btnCerrarModalX) btnCerrarModalX.addEventListener('click', cerrarModal);
    if (btnCerrarModalFoot) btnCerrarModalFoot.addEventListener('click', cerrarModal);

    // Navegación por pestañas
    const tabBtns = document.querySelectorAll('.tab-btn');
    const tabPanes = document.querySelectorAll('.tab-pane');

    tabBtns.forEach(btn => {
        btn.addEventListener('click', (e) => {
            e.preventDefault();
            tabBtns.forEach(b => b.classList.remove('active'));
            tabPanes.forEach(p => p.classList.remove('active'));
            
            const targetId = btn.getAttribute('data-target');
            btn.classList.add('active');
            document.getElementById(targetId).classList.add('active');
        });
    });

    // --- MODO EDICIÓN: CAPTURAR CLIC EN LA TABLA ---
    const tablaEmpleados = document.getElementById('tabla-empleados') || document.querySelector('table');
    if (tablaEmpleados) {
        tablaEmpleados.addEventListener('click', async (e) => {
            const btnEditar = e.target.closest('.edit-btn');
            
            if (btnEditar) {
                e.preventDefault();
                empleadoIdEnEdicion = btnEditar.getAttribute('data-id');
                
                document.querySelector('#modal-nuevo-empleado h2').innerText = "Editar Empleado";
                btnGuardarFinal.innerText = "Actualizar Cambios";
                
                try {
                    const respuesta = await fetch(`/api/empleados/${empleadoIdEnEdicion}`);
                    const datos = await respuesta.json();
                    
                    if (respuesta.ok) {
                        // Llenar campos
                        document.getElementById('emp_nombres').value = datos.nombres || "";
                        document.getElementById('emp_apellidos').value = datos.apellidos || "";
                        document.getElementById('emp_dni').value = datos.dni || "";
                        document.getElementById('emp_fecha_nac').value = datos.fecha_nacimiento || "";
                        document.getElementById('emp_sexo').value = datos.sexo || "";
                        document.getElementById('emp_estado_civil').value = datos.estado_civil || "";
                        document.getElementById('emp_direccion').value = datos.direccion || "";
                        document.getElementById('emp_telefono').value = datos.telefono || "";
                        document.getElementById('emp_correo').value = datos.correo || "";
                        
                        document.getElementById('emp_area').value = datos.area || "";
                        document.getElementById('emp_cargo').value = datos.cargo || "";
                        document.getElementById('emp_tipo_contrato').value = datos.tipo_contrato || "";
                        document.getElementById('emp_jornada').value = datos.jornada_laboral || "";
                        document.getElementById('emp_hora_ingreso').value = datos.hora_ingreso || "";
                        document.getElementById('emp_hora_salida').value = datos.hora_salida || "";
                        document.getElementById('emp_ref_inicio').value = datos.refrigerio_inicio || "";
                        document.getElementById('emp_ref_fin').value = datos.refrigerio_fin || "";
                        document.getElementById('emp_regimen').value = datos.regimen_laboral || "";
                        document.getElementById('emp_estado').value = datos.estado || "ACTIVO";
                        document.getElementById('emp_fecha_ingreso').value = datos.fecha_ingreso || "";
                        document.getElementById('emp_fecha_cese').value = datos.emp_fecha_cese || "";
                        
                        if(document.getElementById('rem_sueldo')) document.getElementById('rem_sueldo').value = datos.sueldo_basico || "";
                        if(document.getElementById('rem_moneda')) document.getElementById('rem_moneda').value = datos.moneda || "PEN";

                        // --- NUEVA LÓGICA DE DOCUMENTOS (LISTA MULTIPLE) ---
                        const seccionDocs = document.getElementById('seccion-documentos-actuales');
                        const listaDocs = document.getElementById('lista-documentos');

                        if (seccionDocs && listaDocs) {
                            listaDocs.innerHTML = '';
                            
                            if (datos.documentos && datos.documentos.length > 0) {
                                seccionDocs.style.display = 'block';
                                
                                // ¡IMPORTANTE! Guardamos el array para usarlo en el visor
                                visorDocumentosArray = datos.documentos; 
                                
                                // Agregamos el parámetro 'index' al forEach
                                datos.documentos.forEach((doc, index) => {
                                    const itemDoc = document.createElement('div');
                                    itemDoc.className = 'emp-doc-row';
                                    
                                    let iconoDoc = "📄"; 
                                    if (doc.tipo.toLowerCase().includes("foto")) iconoDoc = "🖼️";
                                    if (doc.tipo.toLowerCase().includes("dni")) iconoDoc = "🪪";

                                    // CAMBIO: La etiqueta <a> de Ver ahora es un <button> con data-index
                                    itemDoc.innerHTML = `
                                        <div class="emp-doc-left">
                                            <span class="emp-doc-icon">${iconoDoc}</span>
                                            <div class="emp-doc-texts">
                                                <span class="emp-doc-title">${doc.tipo}</span>
                                                <span class="emp-doc-date">Subido: ${doc.fecha}</span>
                                            </div>
                                        </div>
                                        <div class="emp-doc-actions">
                                            <button type="button" class="emp-doc-btn emp-btn-view btn-ver-doc" data-index="${index}" title="Ver archivo">
                                                <i class="fas fa-eye"></i> 
                                            </button>
                                            
                                            <button type="button" class="emp-doc-btn emp-btn-delete btn-borrar-doc" data-id="${doc.id_doc}" title="Eliminar">
                                                <i class="fas fa-trash-alt"></i>
                                            </button>
                                        </div>
                                    `;
                                    listaDocs.appendChild(itemDoc);
                                });
                            } else {
                                seccionDocs.style.display = 'none';
                                visorDocumentosArray = []; // Vaciamos si no hay
                            }
                        }
                        
                        // Reiniciamos el select de "Nuevo Documento" para que esté en "Seleccione..."
                        if (document.getElementById('doc_tipo')) {
                            document.getElementById('doc_tipo').value = "";
                        }
                        
                        modalEmpleado.classList.add('mostrar-modal');
                    } else {
                        alert("Error al obtener datos: " + datos.error);
                    }
                } catch (error) {
                    console.error("Error:", error);
                    alert("Error de conexión al cargar datos.");
                }
            }
        });
    }

    // --- LÓGICA DEL VISOR Y BORRADO DE DOCUMENTOS ---
    const seccionDocsActuales = document.getElementById('seccion-documentos-actuales');
    
    // Elementos del visor en el DOM
    const visorOverlay = document.getElementById('visor-documentos-overlay');
    const visorContentArea = document.getElementById('visor-content-area');
    const visorTitulo = document.getElementById('visor-titulo');
    const visorFecha = document.getElementById('visor-fecha');
    const visorContador = document.getElementById('visor-contador');
    const btnVisorPrev = document.getElementById('visor-btn-prev');
    const btnVisorNext = document.getElementById('visor-btn-next');
    const btnVisorCerrar = document.getElementById('visor-btn-cerrar');
    const btnVisorBorrar = document.getElementById('visor-btn-borrar');

    // Función para renderizar el documento actual en el visor
    const renderizarVisor = () => {
        if (visorDocumentosArray.length === 0) return;
        
        const docActual = visorDocumentosArray[visorIndexActual];
        visorTitulo.innerText = docActual.tipo;
        visorFecha.innerText = "Subido el: " + docActual.fecha;
        visorContador.innerText = `${visorIndexActual + 1} / ${visorDocumentosArray.length}`;

        // Limpiamos el area
        visorContentArea.innerHTML = '';

        // Detectar si es imagen o PDF basándonos en la ruta (URL)
        const rutaLower = docActual.ruta.toLowerCase();
        if (rutaLower.endsWith('.jpg') || rutaLower.endsWith('.jpeg') || rutaLower.endsWith('.png') || rutaLower.endsWith('.gif') || rutaLower.endsWith('.webp')) {
            visorContentArea.innerHTML = `<img src="${docActual.ruta}" alt="${docActual.tipo}">`;
        } else {
            // Si es PDF u otro, usamos iframe
            visorContentArea.innerHTML = `<iframe src="${docActual.ruta}#toolbar=0" title="${docActual.tipo}"></iframe>`;
        }

        // Controlar estado de flechas
        btnVisorPrev.disabled = visorIndexActual === 0;
        btnVisorNext.disabled = visorIndexActual === visorDocumentosArray.length - 1;
        
        // Asignar ID al botón de borrar del visor
        btnVisorBorrar.setAttribute('data-id', docActual.id_doc);
    };

    // Navegación
    if(btnVisorPrev) btnVisorPrev.addEventListener('click', () => { if (visorIndexActual > 0) { visorIndexActual--; renderizarVisor(); } });
    if(btnVisorNext) btnVisorNext.addEventListener('click', () => { if (visorIndexActual < visorDocumentosArray.length - 1) { visorIndexActual++; renderizarVisor(); } });
    
    // Cerrar visor
    const cerrarVisor = () => { visorOverlay.classList.remove('activo'); visorContentArea.innerHTML = ''; };
    if(btnVisorCerrar) btnVisorCerrar.addEventListener('click', cerrarVisor);

    // FUNCIÓN CENTRAL PARA BORRAR API (Reutilizable)
    const eliminarDocumentoAPI = async (idDoc, botonReferencia) => {
        if (!confirm("¿Estás seguro de que quieres eliminar este documento permanentemente?")) return false;
        
        botonReferencia.disabled = true;
        try {
            const respuesta = await fetch(`/api/documentos/${idDoc}`, { method: 'DELETE' });
            const data = await respuesta.json();

            if (respuesta.ok) {
                alert("¡" + data.mensaje + "!");
                return true; // Borrado exitoso
            } else {
                alert("Error: " + data.error);
                botonReferencia.disabled = false;
                return false;
            }
        } catch (error) {
            console.error("Error al borrar documento:", error);
            alert("Error de conexión al intentar eliminar.");
            botonReferencia.disabled = false;
            return false;
        }
    };

    // Delegación de eventos en la lista de documentos (Ver y Borrar)
    if (seccionDocsActuales) {
        seccionDocsActuales.addEventListener('click', async (e) => {
            // Acción: VER DOCUMENTO (Ojito)
            const btnVer = e.target.closest('.btn-ver-doc');
            if (btnVer) {
                e.preventDefault();
                visorIndexActual = parseInt(btnVer.getAttribute('data-index'));
                renderizarVisor();
                visorOverlay.classList.add('activo');
            }

            // Acción: BORRAR DESDE LA LISTA
            const btnBorrarFila = e.target.closest('.btn-borrar-doc');
            if (btnBorrarFila) {
                e.preventDefault();
                const idDoc = btnBorrarFila.getAttribute('data-id');
                const exito = await eliminarDocumentoAPI(idDoc, btnBorrarFila);
                
                if (exito) {
                    const filaDoc = btnBorrarFila.closest('.emp-doc-row');
                    filaDoc.style.transition = 'all 0.3s ease';
                    filaDoc.style.opacity = '0';
                    filaDoc.style.transform = 'scale(0.8)';
                    setTimeout(() => filaDoc.remove(), 300);
                    
                    // Actualizamos nuestro array interno sacando el borrado
                    visorDocumentosArray = visorDocumentosArray.filter(d => d.id_doc != idDoc);
                    if(visorDocumentosArray.length === 0) seccionDocsActuales.style.display = 'none';
                }
            }
        });
    }

    // Acción: BORRAR DESDE ADENTRO DEL VISOR
    if (btnVisorBorrar) {
        btnVisorBorrar.addEventListener('click', async (e) => {
            const idDoc = btnVisorBorrar.getAttribute('data-id');
            const exito = await eliminarDocumentoAPI(idDoc, btnVisorBorrar);
            
            if (exito) {
                // Sacar del array
                visorDocumentosArray = visorDocumentosArray.filter(d => d.id_doc != idDoc);
                
                // Remover la fila visual del fondo
                const botonEnLista = document.querySelector(`.btn-borrar-doc[data-id="${idDoc}"]`);
                if(botonEnLista) botonEnLista.closest('.emp-doc-row').remove();

                if (visorDocumentosArray.length === 0) {
                    // Ya no quedan documentos, cerramos visor y ocultamos sección
                    cerrarVisor();
                    seccionDocsActuales.style.display = 'none';
                } else {
                    // Quedan documentos, ajustamos el índice si borramos el último
                    if (visorIndexActual >= visorDocumentosArray.length) {
                        visorIndexActual = visorDocumentosArray.length - 1;
                    }
                    renderizarVisor();
                    btnVisorBorrar.disabled = false; // Reactivar el botón para el siguiente doc
                }
            }
        });
    }
    

    // --- LÓGICA DE GUARDADO (CREAR O ACTUALIZAR) ---
    if (btnGuardarFinal) {
        btnGuardarFinal.addEventListener('click', async (e) => {
            e.preventDefault(); 

            // 1. Recolectamos obligatorios
            const inputNombres = document.getElementById('emp_nombres').value.trim();
            const inputDni = document.getElementById('emp_dni').value.trim();
            const inputCargo = document.getElementById('emp_cargo').value.trim();
            const inputArea = document.getElementById('emp_area').value.trim();
            const inputFechaIngreso = document.getElementById('emp_fecha_ingreso').value; 
            const inputFechaCese = document.getElementById('emp_fecha_cese').value;

            if (!inputNombres || !inputDni || !inputCargo || !inputArea || !inputFechaIngreso) {
                alert("Por favor, completa los campos obligatorios.");
                return;
            }

            // 2. Armamos el FormData
            const formData = new FormData();
            formData.append('nombres', inputNombres);
            formData.append('apellidos', document.getElementById('emp_apellidos').value.trim());
            formData.append('dni', inputDni);
            formData.append('fecha_nacimiento', document.getElementById('emp_fecha_nac').value);
            formData.append('sexo', document.getElementById('emp_sexo').value);
            formData.append('estado_civil', document.getElementById('emp_estado_civil').value);
            formData.append('direccion', document.getElementById('emp_direccion').value);
            formData.append('telefono', document.getElementById('emp_telefono').value);
            formData.append('correo', document.getElementById('emp_correo').value);
            
            formData.append('area', inputArea);
            formData.append('cargo', inputCargo);
            formData.append('tipo_contrato', document.getElementById('emp_tipo_contrato').value);
            formData.append('jornada_laboral', document.getElementById('emp_jornada').value);
            formData.append('hora_ingreso', document.getElementById('emp_hora_ingreso').value);
            formData.append('hora_salida', document.getElementById('emp_hora_salida').value);
            formData.append('refrigerio_inicio', document.getElementById('emp_ref_inicio').value);
            formData.append('refrigerio_fin', document.getElementById('emp_ref_fin').value);
            formData.append('regimen_laboral', document.getElementById('emp_regimen').value);
            formData.append('estado', document.getElementById('emp_estado').value);
            formData.append('fecha_ingreso', inputFechaIngreso);
            formData.append('fecha_cese', inputFechaCese);
            
            const remSueldo = document.getElementById('rem_sueldo');
            const remMoneda = document.getElementById('rem_moneda');
            formData.append('sueldo_basico', remSueldo ? remSueldo.value : "");
            formData.append('moneda', remMoneda ? remMoneda.value : "PEN");

            const docArchivo = document.getElementById('doc_archivo');
            const docTipo = document.getElementById('doc_tipo');
            if (docArchivo && docArchivo.files.length > 0) {
                formData.append('archivo', docArchivo.files[0]);
                formData.append('tipo_documento', docTipo ? docTipo.value : "");
            }

            // 3. Decidimos qué ruta usar
            const urlFetch = empleadoIdEnEdicion ? `/api/empleados/actualizar/${empleadoIdEnEdicion}` : '/api/empleados/registrar_todo';
            const metodoFetch = empleadoIdEnEdicion ? 'PUT' : 'POST';

            try {
                btnGuardarFinal.disabled = true;
                btnGuardarFinal.innerText = "Guardando...";

                const respuesta = await fetch(urlFetch, {
                    method: metodoFetch,
                    body: formData 
                });

                const data = await respuesta.json();

                if (respuesta.ok) {
                    alert("¡" + data.mensaje + "!");
                    cerrarModal();
                    // window.location.reload(); // Descomenta si quieres que recargue la página para ver los cambios
                } else {
                    alert("Error: " + data.error);
                }
            } catch (error) {
                console.error("Error:", error);
                alert("Error de conexión con el servidor.");
            } finally {
                btnGuardarFinal.disabled = false;
                btnGuardarFinal.innerText = empleadoIdEnEdicion ? "Actualizar Cambios" : "Guardar Empleado";
            }
        });
    }

    // --- RESTRICCIÓN: SOLO NÚMEROS EN DNI Y TELÉFONO ---
    const inputDni = document.getElementById('emp_dni');
    const inputTelefono = document.getElementById('emp_telefono');

    // Función que reemplaza cualquier carácter que no sea dígito (0-9) por nada ('')
    const forzarSoloNumeros = function(e) {
        this.value = this.value.replace(/[^0-9]/g, '');
    };

    if (inputDni) {
        inputDni.addEventListener('input', forzarSoloNumeros);
    }
    
    if (inputTelefono) {
        inputTelefono.addEventListener('input', forzarSoloNumeros);
    }

    // --- CONVERTIR TODO A MAYÚSCULAS MIENTRAS SE ESCRIBE ---
    // Seleccionamos todos los inputs y textareas de tu formulario
    const inputsFormulario = document.querySelectorAll('#form-empleado input, #form-empleado textarea');
    
    inputsFormulario.forEach(input => {
        // Filtramos para aplicar esto solo a los campos de texto
        // (no queremos estropear campos de tipo fecha, números o contraseñas)
        if (input.type === 'text' || input.tagName.toLowerCase() === 'textarea') {
            input.addEventListener('input', function() {
                // Posición del cursor para que no salte al final al editar texto en el medio
                const start = this.selectionStart;
                const end = this.selectionEnd;
                
                // Convertimos el valor a mayúsculas
                this.value = this.value.toUpperCase();
                
                // Restauramos la posición del cursor
                this.setSelectionRange(start, end);
            });
        }
    });
});


///////// GESTION DE ALMACEN //////////
async function agregarNuevaUnidad() {
    const nuevaUnidad = prompt("Ingrese el nombre de la nueva unidad de medida (ej. KILOS, LITROS):");
    
    if (!nuevaUnidad || nuevaUnidad.trim() === "") return; 

    const nombreUnidad = nuevaUnidad.trim().toUpperCase();
    const select = document.getElementById('sel-unidad-prod');

    // Comprobar si ya está visualmente en el select
    for (let i = 0; i < select.options.length; i++) {
        if (select.options[i].value === nombreUnidad) {
            alert("Esta unidad ya existe en la lista.");
            select.value = nombreUnidad;
            return;
        }
    }

    try {
        // Enviar a Flask
        const response = await fetch('/almacen/api/unidades', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ nombre: nombreUnidad })
        });

        const data = await response.json();

        if (response.ok) {
            // Se guardó en la BD, la añadimos al desplegable
            const opcion = document.createElement('option');
            opcion.value = nombreUnidad;
            opcion.text = nombreUnidad;
            select.add(opcion);
            select.value = nombreUnidad; // Dejarla seleccionada
            
        } else {
            // Si el servidor (Flask) manda error, te lo muestra aquí:
            alert("No se pudo guardar: " + data.error);
        }
    } catch (error) {
        console.error("Error Fetch:", error);
        alert("Ocurrió un error al intentar comunicarse con el servidor.");
    }
}

document.addEventListener("DOMContentLoaded", async () => {
    try {
        const response = await fetch('/almacen/api/unidades');
        if (response.ok) {
            const unidades = await response.json();
            const select = document.getElementById('sel-unidad-prod');
            
            // Si la base de datos trae unidades, limpiamos el select y las metemos
            if (unidades.length > 0) {
                select.innerHTML = ''; // Limpiamos las opciones fijas (BIDÓN, CAJA...)
                
                unidades.forEach(u => {
                    const opcion = document.createElement('option');
                    opcion.value = u.nombre;
                    opcion.text = u.nombre;
                    select.add(opcion);
                });
            }
        }
    } catch (error) {
        console.error("Error al cargar las unidades de medida:", error);
    }
});

function duplicarCampos(btn) {
    const filaActual = btn.closest('tr');
    const tabla = btn.closest('table');
    const filasDeDatos = tabla.querySelectorAll('tbody tr:not(.alm-entry-row)');
    
    if (filasDeDatos.length > 0) {
        const ultimaFilaGuardada = filasDeDatos[0]; 
        const celdasGuardadas = ultimaFilaGuardada.cells;
        const inputsActuales = filaActual.querySelectorAll('.alm-input');

        if (tabla.closest('.alm-card').innerHTML.includes('Registro de Entradas')) {
            inputsActuales[0].value = celdasGuardadas[0].innerText.split('/').reverse().join('-'); 
            inputsActuales[1].value = celdasGuardadas[1].innerText.split('/').reverse().join('-');
            inputsActuales[2].value = celdasGuardadas[2].innerText;
            inputsActuales[3].value = celdasGuardadas[3].innerText;
            
            const selectProv = inputsActuales[6];
            Array.from(selectProv.options).forEach(opt => {
                if(opt.text === celdasGuardadas[7].innerText) selectProv.value = opt.value;
            });
        } else {
            inputsActuales[0].value = celdasGuardadas[0].innerText.split('/').reverse().join('-');
            const selectEmp = inputsActuales[4];
            Array.from(selectEmp.options).forEach(opt => {
                if(opt.text === celdasGuardadas[4].innerText) selectEmp.value = opt.value;
            });
            inputsActuales[5].value = celdasGuardadas[5].innerText; 
        }
    }
}

function toggleListadoProductos() {
    const btn = document.getElementById('btn-toggle-listado');
    const panel = document.getElementById('panel-listado-productos');
    
    if (panel.style.display === 'none') {
        panel.style.display = 'table-row';
        btn.classList.add('open');
        document.getElementById('filtro-busqueda').focus();
    } else {
        panel.style.display = 'none';
        btn.classList.remove('open');
    }
}

function filtrarProductos() {
    const textoBuscado = document.getElementById('filtro-busqueda').value.toUpperCase();
    const catSeleccionada = document.getElementById('filtro-categoria-lista').value.toUpperCase();
    const filas = document.querySelectorAll('.fila-producto-item');

    filas.forEach(fila => {
        const codigo = fila.querySelector('.codigo-item').innerText.toUpperCase();
        const nombre = fila.querySelector('.nombre-item').innerText.toUpperCase();
        const categoria = fila.querySelector('.categoria-item').innerText.toUpperCase();

        const coincideTexto = codigo.includes(textoBuscado) || nombre.includes(textoBuscado);
        const coincideCat = (catSeleccionada === "TODOS") || (categoria === catSeleccionada);

        if (coincideTexto && coincideCat) {
            fila.style.display = ''; 
        } else {
            fila.style.display = 'none'; 
        }
    });
}

// ==================================================
// FUNCIONES CRUD Y MODO EDICIÓN
// ==================================================

function cargarDatosParaEditar(idProducto, idCat, codigo, nombre, unidad) {
    
    const btnGuardar = document.getElementById('btn-guardar-prod');
    btnGuardar.innerHTML = '<i class="fas fa-save"></i>';
    btnGuardar.classList.replace('alm-bg-green', 'alm-bg-accent');
    
    document.getElementById('btn-cancelar-edicion').style.display = 'inline-flex';

    document.getElementById('id-producto-editar').value = idProducto;
    $('#sel-cat-producto').val(idCat).trigger('change'); 
    document.getElementById('txt-codigo-generado').value = codigo; 
    document.getElementById('txt-nombre-prod').value = nombre;
    document.getElementById('sel-unidad-prod').value = unidad;
}

function cancelarEdicion() {
    
    const btnGuardar = document.getElementById('btn-guardar-prod');
    btnGuardar.innerHTML = '<i class="fas fa-plus"></i>';
    btnGuardar.classList.replace('alm-bg-accent', 'alm-bg-green');
    
    document.getElementById('btn-cancelar-edicion').style.display = 'none';

    document.getElementById('id-producto-editar').value = "";
    $('#sel-cat-producto').val("").trigger('change');
    document.getElementById('txt-codigo-generado').value = "";
    document.getElementById('txt-nombre-prod').value = "";
    document.getElementById('sel-unidad-prod').value = "UND";
}

function editarDesdeLista(idProducto, idCat, codigo, nombre, unidad) {
    cargarDatosParaEditar(idProducto, idCat, codigo, nombre, unidad);
    toggleListadoProductos();
    
    const formulario = document.getElementById('txt-nombre-prod');
    formulario.scrollIntoView({ behavior: 'smooth', block: 'center' });
    
    const filaEdicion = formulario.closest('tr');
    filaEdicion.style.backgroundColor = '#fef2f2'; 
    setTimeout(() => { filaEdicion.style.backgroundColor = 'var(--active-bg)'; }, 800);
}

async function eliminarProducto(idProducto, codigo) {
    if (!confirm(`¿Eliminar el producto ${codigo}?\n\nEsta acción no se puede deshacer.`)) return;

    try {
        const res = await fetch('/almacen/eliminar-producto', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ id_producto: idProducto })
        });
        const data = await res.json();

        if (!res.ok || !data.success) {
            alert(data.message || 'No se pudo eliminar el producto.');
            return;
        }

        alert(data.message);

        // Si justo lo estabas editando, salimos del modo edición
        if (String(document.getElementById('id-producto-editar').value) === String(idProducto)) {
            cancelarEdicion();
        }
        cargarDatosMaestros();   // refresca la tabla y también los selects de inventario, entradas y salidas
    } catch (error) {
        console.error('Error al eliminar producto:', error);
        alert('Ocurrió un error al comunicarse con el servidor.');
    }
}

function guardarCategoria() {
    const inputNombre = document.getElementById('txt-nueva-cat');
    const nombre = inputNombre.value.toUpperCase();

    fetch('/almacen/crear-categoria', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ tipo_categoria: nombre })
    })
    .then(res => res.json())
    .then(data => {
        if(data.success) {
            alert('Categoría creada exitosamente: ' + data.prefijo);
            // 1. Limpiamos la caja de texto
            inputNombre.value = '';
            // 2. ACTUALIZAMOS LOS DATOS SIN RECARGAR LA PÁGINA
            cargarDatosMaestros(); 
        } else {
            alert(data.message); 
        }
    });
}

function guardarProducto() {
    const idCat = document.getElementById('sel-cat-producto').value;
    const nombre = document.getElementById('txt-nombre-prod').value.toUpperCase();
    const unidad = document.getElementById('sel-unidad-prod').value;
    const idEdicion = document.getElementById('id-producto-editar').value; 

    const endpoint = idEdicion ? '/almacen/editar-producto' : '/almacen/crear-producto';
    const payload = { id_categoria: idCat, nombre_prod: nombre, unidad_medida: unidad };
    
    if (idEdicion) { payload.id_producto = idEdicion; }

    fetch(endpoint, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
    })
    .then(res => {
        if (!res.ok) { return res.json().then(err => { throw err; }); }
        return res.json();
    })
    .then(data => {
        const mensaje = idEdicion ? 'Producto actualizado correctamente.' : ('Producto guardado correctamente. Código: ' + data.codigo);
        alert(mensaje);
        // 1. Limpiamos los campos y salimos del modo edición
        cancelarEdicion();
        // 2. ACTUALIZAMOS LA TABLA SIN RECARGAR LA PÁGINA
        cargarDatosMaestros();
    })
    .catch(err => {
        alert(err.message);
    });
}

function guardarProveedor() {
    const idEdicion = document.getElementById('id-proveedor-editar').value;
    const endpoint = idEdicion ? '/almacen/editar-proveedor' : '/almacen/crear-proveedor';

    const payload = {
        ruc: document.getElementById('prov-ruc').value,
        razon_social: document.getElementById('prov-razon').value,
        nombre_comercial: document.getElementById('prov-comercial').value,
        celular: document.getElementById('prov-celular').value,
        correo: document.getElementById('prov-correo').value,
        direccion: document.getElementById('prov-dir').value
    };

    if (idEdicion) { payload.id_proveedor = idEdicion; }

    fetch(endpoint, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
    })
    .then(res => {
        if (!res.ok) { return res.json().then(err => { throw err; }); }
        return res.json();
    })
    .then(data => {
        const mensaje = idEdicion ? 'Proveedor actualizado correctamente.' : 'Proveedor guardado correctamente.';
        alert(mensaje);
        cancelarEdicionProveedor(); // Limpia campos visualmente
        cargarDatosMaestros();      // Actualiza las tablas por detrás
    })
    .catch(err => {
        alert(err.message);
    });
}

// ⚡ CARGA DIFERIDA DE ALMACÉN (se ejecuta una sola vez, al entrar por primera vez al módulo)
window.cargarAlmacenInicial = function () {
    if (window._almacenCargado) return;
    window._almacenCargado = true;
    cargarDatosMaestros();
    cargarHistorialKardex(1);
};

// CARGA DE DATOS ASÍNCRONA VÍA AJAX
function cargarDatosMaestros() {
    fetch('/almacen/api/listar-datos')
        .then(res => {
            // 🛡️ ESCUDO PROTECTOR: Si el servidor falla (Error 500, 404, etc.)
            if (!res.ok) {
                throw new Error(`Error del servidor: ${res.status}`);
            }
            return res.json();
        })
        .then(data => {
            if (!data.categorias) throw new Error("El servidor no envió las categorías");
            window.productosData = data.productos;
            window.historicoEntradas = data.entradas;
            window.historicoSalidas = data.salidas;
            window.empleadosData = data.empleados;
            window.lotesData = data.lotes_disponibles;
            
            const selectCrear = document.getElementById('sel-cat-producto');
            const selectFiltro = document.getElementById('filtro-categoria-lista');
            
            // IMPORTANTE: Limpiar los options antes de llenarlos para que no se dupliquen
            selectCrear.innerHTML = '<option value="">Seleccione Categoría...</option>';
            selectFiltro.innerHTML = '<option value="TODOS">Todas las Categorías</option>';
            
            data.categorias.forEach(cat => {
                selectCrear.add(new Option(cat.texto_select, cat.id));
                selectFiltro.add(new Option(cat.nombre, cat.nombre));
            });

            // --- Cargar tabla de PRODUCTOS ---
            const tbodyProductos = document.getElementById('body-tabla-productos');
            if(!tbodyProductos) return; 
            
            tbodyProductos.innerHTML = ''; 

            if (data.productos.length === 0) {
                // Cambiamos a colspan="6" porque ahora hay 6 columnas
                tbodyProductos.innerHTML = `<tr><td colspan="6" class="alm-text-center" style="color: #94a3b8; padding: 20px;">No hay productos registrados aún.</td></tr>`;
                return;
            }

            data.productos.forEach(p => {
                
                const filaHTML = `
                    <tr class="fila-producto-item">
                        <td><span class="alm-badge alm-badge-outline codigo-item">${p.codigo}</span></td>
                        <td class="alm-bold nombre-item" style="color: #475569;">${p.nombre}</td>
                        <td class="categoria-item">${p.categoria_nombre}</td>
                        <td>${p.unidad}</td>
                        <td class="alm-text-center"> <div class="alm-action-group">
                                <button type="button" class="alm-icon-btn" title="Editar Producto" 
                                    onclick="editarDesdeLista('${p.id_producto}', '${p.id_categoria}', '${p.codigo}', '${p.nombre}', '${p.unidad}')">
                                    <i class="fas fa-pencil-alt"></i>
                                </button>

                                <button type="button" class="alm-icon-btn" style="color: #ef4444;" title="Eliminar Producto"
                                    onclick="eliminarProducto('${p.id_producto}', '${p.codigo}')">
                                    <i class="fas fa-trash-alt"></i>
                                </button>
                            </div>
                        </td>
                    </tr>
                `;
                tbodyProductos.insertAdjacentHTML('beforeend', filaHTML);
            });
            filtrarProductos();
            $('#sel-cat-producto').trigger('change');

            // --- Cargar tabla de PROVEEDORES ---
            const tbodyProveedores = document.getElementById('body-tabla-proveedores');
            if(tbodyProveedores) {
                tbodyProveedores.innerHTML = '';
                
                if (data.proveedores.length === 0) {
                    tbodyProveedores.innerHTML = `<tr><td colspan="7" class="alm-text-center" style="color: #94a3b8; padding: 20px;">No hay proveedores registrados aún.</td></tr>`;
                } else {
                    data.proveedores.forEach(pr => {
                        // Determinar si es inactivo
                        const estado = pr.estado || 'ACTIVO';
                        const esInactivo = (estado === 'INACTIVO');
                        
                        // Estilos visuales para inactivos (Fila opaca y etiqueta roja)
                        const rowStyle = esInactivo ? 'background-color: #f8fafc; opacity: 0.65;' : '';
                        const badge = esInactivo ? '<span style="background: #ef4444; color: white; padding: 2px 6px; border-radius: 4px; font-size: 11px; margin-left: 8px; font-weight: bold;">INACTIVO</span>' : '';
                        
                        // Si es inactivo, solo mostramos el botón de Reactivar. Si es activo, Editar e Inactivar.
                        let botones = '';
                        if (esInactivo) {
                            botones = `
                                <button type="button" class="alm-icon-btn" title="Reactivar Proveedor" style="color: #10b981;"
                                    onclick="reactivarProveedor('${pr.id_proveedor}', '${pr.razon_social.replace(/'/g, "&#39;")}')">
                                    <i class="fas fa-undo"></i>
                                </button>
                            `;
                        } else {
                            botones = `
                                <button type="button" class="alm-icon-btn" title="Editar Proveedor" 
                                    onclick="editarDesdeListaProveedor('${pr.id_proveedor}', '${pr.ruc}', '${pr.razon_social.replace(/'/g, "&#39;")}', '${pr.nombre_comercial.replace(/'/g, "&#39;")}', '${pr.celular}', '${pr.correo}', '${pr.direccion}')">
                                    <i class="fas fa-pencil-alt"></i>
                                </button>
                                <button type="button" class="alm-icon-btn" title="Inactivar Proveedor" style="color: #ef4444;"
                                    onclick="eliminarProveedor('${pr.id_proveedor}', '${pr.razon_social.replace(/'/g, "&#39;")}')">
                                    <i class="fas fa-ban"></i>
                                </button>
                            `;
                        }

                        // Atributo data-estado añadido al <tr> para usarlo en el filtro
                        const filaHTML = `
                            <tr class="fila-proveedor-item" data-estado="${estado}" style="${rowStyle}">
                                <td class="alm-bold prov-ruc-item">${pr.ruc}</td>
                                <td class="prov-razon-item" style="color: #475569;">${pr.razon_social} ${badge}</td>
                                <td>${pr.nombre_comercial}</td>
                                <td>${pr.celular}</td>
                                <td>${pr.correo}</td>
                                <td>${pr.direccion}</td>
                                <td class="alm-text-center">
                                    <div class="alm-action-group">
                                        ${botones}
                                    </div>
                                </td>
                            </tr>
                        `;
                        tbodyProveedores.insertAdjacentHTML('beforeend', filaHTML);
                    });

                    // DESPUÉS DE DIBUJAR, EJECUTAMOS EL FILTRO PARA OCULTAR LOS INACTIVOS POR DEFECTO
                    filtrarProveedores();
                }
            }

            // --- LLENAR SELECTS DEL INVENTARIO ---
            const invSelProducto = document.getElementById('inv-sel-producto');
            const invSelProv = document.getElementById('inv-sel-proveedor');
            const invSelCat = document.getElementById('inv-sel-categoria');

            if(invSelProducto) {
                invSelProducto.innerHTML = '<option value="">Buscar producto...</option>';
                data.productos.forEach(p => invSelProducto.add(new Option(p.nombre, p.id_producto)));
            }

            if(invSelProv) {
                invSelProv.innerHTML = '<option value="">Buscar proveedor...</option>';
                data.proveedores.forEach(pr => invSelProv.add(new Option(pr.razon_social, pr.id_proveedor)));
            }

            if(invSelCat) {
                invSelCat.innerHTML = '<option value="">Buscar categoría...</option>';
                data.categorias.forEach(c => invSelCat.add(new Option(c.nombre, c.id)));
            }

            // --- LLENAR LA TABLA INTERACTIVA DE INVENTARIO ---
            const tbodyInventario = document.getElementById('body-tabla-inventario');
            if(tbodyInventario) {
                tbodyInventario.innerHTML = '';

                let sumaPrecio = 0;
                let sumaTotal = 0;
                
                if (!data.inventario_fisico || data.inventario_fisico.length === 0) {
                    tbodyInventario.innerHTML = `<tr><td colspan="13" class="alm-text-center" style="color: #94a3b8; padding: 40px;">No hay movimientos de ingreso registrados.</td></tr>`;
                } else {
                    data.inventario_fisico.forEach(m => {
                        const idMov = m.id_movimiento; 
                        
                        // Hacemos el cálculo matemático puro
                        const totalMatematico = m.cantidad * m.precio_igv;

                        // Sumamos a los totales globales
                        sumaPrecio += parseFloat(m.precio_igv) || 0;
                        sumaTotal += totalMatematico;

                        const stockActual = parseFloat(m.cantidad) || 0;
                        
                        let atributoValue = '';
                        let atributoDisabled = ''; 
                        let estiloInput = 'width: 80px; text-align: center; border-color: #0ea5e9; font-weight: bold; background-color: #ffffff;'; 
                        let textoDif = '-';
                        let colorDif = '#94a3b8'; 

                        if (m.conteo_fisico !== "") {
                            const conteoNum = parseFloat(m.conteo_fisico);
                            atributoValue = `value="${conteoNum}"`;
                            
                            atributoDisabled = 'disabled';
                            estiloInput = 'width: 80px; text-align: center; border-color: transparent; font-weight: bold; background-color: #f1f5f9;';
                            
                            const dif = conteoNum - stockActual;
                            textoDif = dif >= 0 ? `+${dif}` : dif;
                            
                            if (dif > 0) colorDif = '#10b981'; 
                            else if (dif < 0) colorDif = '#ef4444'; 
                            else colorDif = '#f59e0b'; 
                        }

                        tbodyInventario.insertAdjacentHTML('beforeend', `
                            <tr class="fila-inv-item">
                                <td class="alm-bold">${m.fecha_ingreso}</td>
                                <td><span class="alm-badge alm-badge-outline inv-codigo-item">${m.codigo}</span></td>
                                <td class="inv-nombre-item" style="color: #475569; font-weight: 600;">${m.nombre}</td>
                                
                                <td style="color: #8b5cf6; font-weight: bold; text-align: center;">${m.talla}</td>
                                
                                <td>${m.proveedor}</td>
                                <td>${m.categoria}</td>
                                <td>${m.unidad}</td>
                                <td class="alm-bold" id="stock-${idMov}">${m.cantidad}</td>
                                
                                <td>${formatearMoneda(m.precio_igv)}</td>
                                <td style="color: #0369a1; font-weight: bold;">${formatearMoneda(totalMatematico)}</td>
                                
                                <td>
                                    <input type="number" id="conteo-${idMov}" class="alm-input" ${atributoValue} ${atributoDisabled} placeholder="-" 
                                        style="${estiloInput}"
                                        onkeyup="calcularDiferenciaInline('${idMov}')" 
                                        onchange="guardarConteoInline('${idMov}')">
                                </td>
                                
                                <td><span id="dif-${idMov}" style="font-weight: bold; font-size: 1.1rem; color: ${colorDif};">${textoDif}</span></td>
                                
                                <td class="alm-text-center">
                                    <div class="alm-action-group" style="min-width: 40px;">
                                        <button type="button" id="btn-edit-${idMov}" class="alm-icon-btn" title="Editar" 
                                            onclick="habilitarEdicionConteo('${idMov}')">
                                            <i class="fas fa-pencil-alt"></i>
                                        </button>
                                        <span id="status-${idMov}" style="font-size: 1rem; color: #10b981; display: none;">
                                            <i class="fas fa-check-circle"></i>
                                        </span>
                                    </div>
                                </td>
                            </tr>
                        `);
                    });
                }
                
                // 🚨 APLICAMOS EL FORMATO A LOS TOTALES GENERALES DEL FOOTER
                const elSumaPrecio = document.getElementById('inv-total-precio');
                const elSumaTotal = document.getElementById('inv-total-general');
                
                if(elSumaPrecio) elSumaPrecio.innerText = `S/ ${formatearMoneda(sumaPrecio)}`;
                if(elSumaTotal) elSumaTotal.innerText = `S/ ${formatearMoneda(sumaTotal)}`;
            }

            const entSelProducto = document.getElementById('ent-sel-producto');
            const entSelProv = document.getElementById('ent-sel-proveedor');
            
            if(entSelProducto) {
                entSelProducto.innerHTML = '<option value="">Buscar producto...</option>';
                data.productos.forEach(p => entSelProducto.add(new Option(p.nombre, p.id_producto)));
            }
            if(entSelProv) {
                entSelProv.innerHTML = '<option value="">Buscar proveedor...</option>';
                data.proveedores.forEach(pr => entSelProv.add(new Option(pr.razon_social, pr.id_proveedor)));
            }

            // PINTAR HISTORIAL DE ENTRADAS
            const tbodyEntradas = document.getElementById('body-tabla-entradas');
            if(tbodyEntradas && data.entradas) {
                tbodyEntradas.innerHTML = '';
                
                if(data.entradas.length === 0) {
                    tbodyEntradas.innerHTML = `<tr><td colspan="13" class="alm-text-center" style="color: #94a3b8; padding: 20px;">No hay entradas registradas.</td></tr>`;
                } else {
                    data.entradas.forEach(e => {
                        const precioFormateado = e.precio ? parseFloat(e.precio).toFixed(2) : '0.00';
                        
                        // 🚨 Guardamos TODOS los datos originales en los data-attributes
                        tbodyEntradas.insertAdjacentHTML('beforeend', `
                            <tr id="fila-mov-${e.id_mov}" 
                                data-fechafac="${e.fecha_fac}" 
                                data-fechaing="${e.fecha_ing}" 
                                data-factura="${e.factura}" 
                                data-guia="${e.guia}" 
                                data-talla="${e.talla}" 
                                data-cant="${e.cantidad}" 
                                data-precio="${e.precio || 0}" 
                                data-obs="${e.obs || ''}">
                                
                                <td id="td-fechafac-${e.id_mov}">${e.fecha_fac}</td> 
                                <td id="td-fechaing-${e.id_mov}">${e.fecha_ing}</td>
                                <td id="td-factura-${e.id_mov}">${e.factura}</td>
                                <td id="td-guia-${e.id_mov}">${e.guia}</td>
                                
                                <td><span class="alm-badge alm-badge-outline">${e.codigo}</span></td>
                                <td style="color: #475569; font-weight: 600;">${e.producto}</td>
                                
                                <td id="td-talla-${e.id_mov}" style="color: #8b5cf6; font-weight: bold; text-align: center;">${e.talla ? e.talla : '-'}</td>
                                
                                <td style="font-size: 0.85rem; color: #475569;">${e.empleado_recupero ? e.empleado_recupero : '-'}</td>
                                
                                <td class="alm-text-green alm-bold" id="td-cant-${e.id_mov}">+${e.cantidad}</td>
                                <td class="alm-bold" id="td-precio-${e.id_mov}">S/ ${precioFormateado}</td>
                                <td>${e.proveedor}</td>
                                <td id="td-obs-${e.id_mov}" class="alm-truncate-obs" title="${e.obs && e.obs !== '-' ? e.obs : 'Sin observaciones'}">
                                    ${e.obs && e.obs !== '-' ? e.obs : '-'}
                                </td>
                                
                                <td class="alm-text-center">
                                    <div class="alm-action-group" id="btn-normal-${e.id_mov}">
                                        <button type="button" class="alm-icon-btn" style="color: #3b82f6;" title="Editar Movimiento" onclick="habilitarEdicionInline(${e.id_mov}, 'ENTRADA')">
                                            <i class="fas fa-pencil-alt"></i>
                                        </button>
                                        <button type="button" class="alm-icon-btn" style="color: #ef4444;" title="Eliminar Movimiento" onclick="eliminarMovimientoBd(${e.id_mov})">
                                            <i class="fas fa-trash-alt"></i>
                                        </button>
                                    </div>
                                    
                                    <div class="alm-action-group" id="btn-edit-${e.id_mov}" style="display: none; justify-content: center; gap: 8px;">
                                        <button type="button" class="alm-icon-btn" style="color: #10b981;" title="Guardar Cambios" onclick="guardarEdicionInline(${e.id_mov}, 'ENTRADA')">
                                            <i class="fas fa-save"></i>
                                        </button>
                                        <button type="button" class="alm-icon-btn" style="color: #64748b;" title="Cancelar" onclick="cancelarEdicionInline(${e.id_mov})">
                                            <i class="fas fa-times"></i>
                                        </button>
                                    </div>
                                </td>
                            </tr>
                        `);
                    });
                }
            }
            // 1. Llenar Select de Productos para Salidas
            const salSelProducto = document.getElementById('sal-sel-producto');
            if(salSelProducto && data.lotes_disponibles) {
                salSelProducto.innerHTML = '<option value="">Buscar producto (Nombre - Prov - Fecha)...</option>';
                
                data.lotes_disponibles.forEach(lote => {
                    // 1. Separamos la talla en dos versiones
                    const textoTallaPlano = lote.talla && lote.talla !== '-' ? ` | TALLA: ${lote.talla}` : '';
                    const textoTallaHtml = lote.talla && lote.talla !== '-' ? ` | <b>TALLA:</b> ${lote.talla}` : '';
                    
                    // 2. A. Texto PLANO (usa obligatoriamente 'textoTallaPlano')
                    const textoPlano = `${lote.nombre}${textoTallaPlano} | PROV: ${lote.proveedor} | INGRESÓ: ${lote.fecha_ingreso} | STOCK: ${lote.stock_restante}`;
                    
                    // 2. B. Texto HTML (usa obligatoriamente 'textoTallaHtml')
                    const textoHtml = `<span>${lote.nombre}${textoTallaHtml} | <b>PROV:</b> ${lote.proveedor} | <b>INGRESÓ:</b> ${lote.fecha_ingreso} | <b>STOCK:</b> ${lote.stock_restante}</span>`;
                    
                    // C. Crear la opción insertando la magia en el 'data-html'
                    const option = document.createElement('option');
                    option.value = lote.id_lote;
                    option.text = textoPlano; 
                    option.setAttribute('data-html', textoHtml);
                    
                    salSelProducto.appendChild(option);
                });
            }
            // 2. Llenar Select de Empleados (Buscador por nombres)
            const salSelEmpleado = document.getElementById('sal-sel-empleado');
            if(salSelEmpleado && data.empleados) {
                salSelEmpleado.innerHTML = '<option value="">Buscar empleado...</option>';
                data.empleados.forEach(emp => {
                    salSelEmpleado.add(new Option(emp.nombres, emp.id_empleado));
                });
            }

            // 3. Pintar Historial de Salidas
            const tbodySalidas = document.getElementById('body-tabla-salidas');
            if(tbodySalidas && data.salidas) {
                tbodySalidas.innerHTML = ''; // Limpiamos
                
                if(data.salidas.length === 0) {
                    tbodySalidas.innerHTML = `<tr><td colspan="8" class="alm-text-center" style="color: #94a3b8; padding: 20px;">No hay salidas registradas.</td></tr>`;
                } else {
                    data.salidas.forEach(s => {
                        tbodySalidas.insertAdjacentHTML('beforeend', `
                            <!-- 🚨 AGREGAMOS data-talla AQUÍ -->
                            <tr id="fila-mov-${s.id_mov}" data-cant="${s.cantidad}" data-obs="${s.obs || ''}" data-talla="${s.talla || '-'}" data-fecha="${s.fecha_salida}">
                                <td id="td-fecha-${s.id_mov}">${s.fecha_salida}</td>
                                
                                <td class="alm-text-red alm-bold" id="td-cant-${s.id_mov}">-${s.cantidad}</td>
                                
                                <td><span class="alm-badge alm-badge-outline">${s.codigo}</span></td>
                                <td style="color: #475569; font-weight: 600;">${s.producto}</td>
                                
                                <td>${s.empleado}</td>
                                <td>${s.area}</td>

                                <td id="td-talla-${s.id_mov}">${s.talla ? s.talla : '-'}</td>
                                
                                <td id="td-obs-${s.id_mov}" class="alm-truncate-obs" title="${s.obs && s.obs !== '-' ? s.obs : 'Sin observaciones'}">
                                    ${s.obs && s.obs !== '-' ? s.obs : '-'}
                                </td>
                                
                                <td class="alm-text-center">
                                    <div class="alm-action-group" id="btn-normal-${s.id_mov}">
                                        <a href="#" class="alm-icon-btn" title="Ver Adjunto"><i class="fas fa-paperclip"></i></a>
                                        <button type="button" class="alm-icon-btn" style="color: #3b82f6;" title="Editar Movimiento" onclick="habilitarEdicionInline(${s.id_mov}, 'SALIDA')">
                                            <i class="fas fa-pencil-alt"></i>
                                        </button>
                                        <button type="button" class="alm-icon-btn" style="color: #ef4444;" title="Eliminar Movimiento" onclick="eliminarMovimientoBd(${s.id_mov})">
                                            <i class="fas fa-trash-alt"></i>
                                        </button>
                                    </div>
                                    
                                    <div class="alm-action-group" id="btn-edit-${s.id_mov}" style="display: none; justify-content: center; gap: 8px;">
                                        <button type="button" class="alm-icon-btn" style="color: #10b981;" title="Guardar Cambios" onclick="guardarEdicionInline(${s.id_mov}, 'SALIDA')">
                                            <i class="fas fa-save"></i>
                                        </button>
                                        <button type="button" class="alm-icon-btn" style="color: #64748b;" title="Cancelar" onclick="cancelarEdicionInline(${s.id_mov})">
                                            <i class="fas fa-times"></i>
                                        </button>
                                    </div>
                                </td>
                            </tr>
                        `);
                    });
                }
            }

            // Llenar empleados para recupero en Entradas
            const entSelEmpleadoRec = document.getElementById('ent-sel-empleado-recupero');
            if(entSelEmpleadoRec && data.empleados) {
                entSelEmpleadoRec.innerHTML = '<option value="">- No aplica -</option>';
                data.empleados.forEach(emp => {
                    entSelEmpleadoRec.add(new Option(emp.nombres, emp.id_empleado));
                });
            }
        })
        .catch(error => {
            console.error("Error cargando los datos:", error);
            const tbodyProductos = document.getElementById('body-tabla-productos');
            if(tbodyProductos) {
                tbodyProductos.innerHTML = `<tr><td colspan="6" class="alm-text-center" style="color: #ef4444; padding: 20px;">Error al cargar los datos.</td></tr>`;
            }
        });
}


// ==================================================
// LÓGICA DE EDICIÓN EN LÍNEA (INLINE EDITING)
// ==================================================

function formatearFechaParaInput(fechaStr) {
    if (!fechaStr || fechaStr === '-') return '';
    const partes = fechaStr.split('-');
    if (partes.length === 3) return `${partes[2]}-${partes[1]}-${partes[0]}`;
    return '';
}

function habilitarEdicionInline(idMov, tipo) {
    const fila = document.getElementById(`fila-mov-${idMov}`);
    
    // 1. Extraemos los valores originales de los atributos data-*
    const cantActual = fila.getAttribute('data-cant');
    const obsActual = fila.getAttribute('data-obs') === '-' ? '' : fila.getAttribute('data-obs');
    const tallaActual = fila.getAttribute('data-talla') === '-' ? '' : fila.getAttribute('data-talla');

    // 2. Transformamos Cantidad, Observaciones y Talla
    document.getElementById(`td-cant-${idMov}`).innerHTML = `<input type="number" id="edit-cant-${idMov}" value="${cantActual}" class="alm-input" style="width: 70px; text-align: center; padding: 4px;" step="0.01">`;
    document.getElementById(`td-obs-${idMov}`).innerHTML = `<input type="text" id="edit-obs-${idMov}" value="${obsActual}" class="alm-input" style="width: 100px; padding: 4px;" placeholder="Obs...">`;
    document.getElementById(`td-talla-${idMov}`).innerHTML = `<input type="text" id="edit-talla-${idMov}" value="${tallaActual}" class="alm-input" style="width: 50px; text-align: center; padding: 4px;">`;

    // 3. Transformamos los datos que solo existen en ENTRADAS
    if (tipo === 'ENTRADA') {
        const precioActual = fila.getAttribute('data-precio');
        const facturaActual = fila.getAttribute('data-factura') === '-' ? '' : fila.getAttribute('data-factura');
        const guiaActual = fila.getAttribute('data-guia') === '-' ? '' : fila.getAttribute('data-guia');
        
        const fechaFacFormateada = formatearFechaParaInput(fila.getAttribute('data-fechafac'));
        const fechaIngFormateada = formatearFechaParaInput(fila.getAttribute('data-fechaing'));

        document.getElementById(`td-fechafac-${idMov}`).innerHTML = `<input type="date" id="edit-fechafac-${idMov}" value="${fechaFacFormateada}" class="alm-input" style="width: 110px; padding: 2px;" onblur="this.value = this.value">`;
        document.getElementById(`td-fechaing-${idMov}`).innerHTML = `<input type="date" id="edit-fechaing-${idMov}" value="${fechaIngFormateada}" class="alm-input" style="width: 110px; padding: 2px;" onblur="this.value = this.value">`;
        document.getElementById(`td-factura-${idMov}`).innerHTML = `<input type="text" id="edit-factura-${idMov}" value="${facturaActual}" class="alm-input" style="width: 80px; padding: 4px;">`;
        document.getElementById(`td-guia-${idMov}`).innerHTML = `<input type="text" id="edit-guia-${idMov}" value="${guiaActual}" class="alm-input" style="width: 80px; padding: 4px;">`;
        document.getElementById(`td-precio-${idMov}`).innerHTML = `<input type="number" id="edit-precio-${idMov}" value="${precioActual}" class="alm-input" style="width: 70px; text-align: center; padding: 4px;" step="0.01">`;
    }

    else if (tipo === 'SALIDA') {
        const fechaActual = fila.getAttribute('data-fecha');
        const fechaFormateada = formatearFechaParaInput(fechaActual);
        
        document.getElementById(`td-fecha-${idMov}`).innerHTML = `<input type="date" id="edit-fecha-${idMov}" value="${fechaFormateada}" class="alm-input" style="width: 110px; padding: 2px;" onblur="this.value = this.value">`;
    }

    // Ocultar botones normales, mostrar botones de edición
    document.getElementById(`btn-normal-${idMov}`).style.display = 'none';
    document.getElementById(`btn-edit-${idMov}`).style.display = 'flex';
}

function cancelarEdicionInline(idMov) {
    if (typeof cargarDatosMaestros === 'function') {
        cargarDatosMaestros(); 
    }
}

function guardarEdicionInline(idMov, tipo) {
    const inputCant = document.getElementById(`edit-cant-${idMov}`);
    
    if (!inputCant || parseFloat(inputCant.value) <= 0) {
        alert("La cantidad debe ser mayor a 0");
        return;
    }

    // Preparamos el paquete de datos a enviar
    const payload = {
        id_mov: idMov,
        tipo: tipo,
        cantidad: parseFloat(inputCant.value),
        obs: document.getElementById(`edit-obs-${idMov}`).value.trim(),
        talla: document.getElementById(`edit-talla-${idMov}`).value.trim().toUpperCase()
    };

    // Si es ENTRADA, adjuntamos todos los campos nuevos
    if (tipo === 'ENTRADA') {
        payload.precio = parseFloat(document.getElementById(`edit-precio-${idMov}`).value) || 0;
        payload.fecha_fac = document.getElementById(`edit-fechafac-${idMov}`).value;
        payload.fecha_ing = document.getElementById(`edit-fechaing-${idMov}`).value;
        payload.factura = document.getElementById(`edit-factura-${idMov}`).value.trim().toUpperCase();
        payload.guia = document.getElementById(`edit-guia-${idMov}`).value.trim().toUpperCase();
    }

    else if (tipo === 'SALIDA') {
        // Extraemos la fecha del input y la agregamos al paquete
        payload.fecha_salida = document.getElementById(`edit-fecha-${idMov}`).value;
    }

    // Efecto de carga
    document.getElementById(`btn-edit-${idMov}`).innerHTML = '<i class="fas fa-spinner fa-spin" style="color: #3b82f6;"></i>';

    fetch('/almacen/editar-movimiento', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
    })
    .then(res => res.json())
    .then(data => {
        if (data.success) {
            // 1. Actualizamos Entradas y Salidas
            cargarDatosMaestros(); 
            
            // 2. 🚨 NUEVO: Actualizamos el Kardex manteniendo la página actual
            if (typeof historialCurrentPage !== 'undefined') {
                cargarHistorialKardex(historialCurrentPage);
            } else {
                cargarHistorialKardex(1); // Por si la variable global no existe
            }
            
        } else {
            alert("Error al guardar: " + data.message);
            cancelarEdicionInline(idMov);
        }
    })
}

// Variables globales para la tabla de Inventario Físico
let invSortCol = -1;
let invSortAsc = true;

function ordenarTablaInventario(colIndex, tipoDato) {
    const tbody = document.getElementById('body-tabla-inventario');
    
    // Usamos la clase específica para evitar intentar ordenar la fila de "Cargando..." o "Vacío"
    const filas = Array.from(tbody.querySelectorAll('tr.fila-inv-item'));
    
    if (filas.length === 0) return;

    // Determinar la dirección del orden
    if (invSortCol === colIndex) {
        invSortAsc = !invSortAsc;
    } else {
        invSortAsc = true;
        invSortCol = colIndex;
    }

    // Actualizar los iconos (triangulitos)
    const iconos = document.querySelectorAll('.inv-sort-icon');
    iconos.forEach((icono, index) => {
        if (index === colIndex) {
            icono.className = invSortAsc ? 'fas fa-caret-down inv-sort-icon' : 'fas fa-caret-up inv-sort-icon';
            icono.style.color = '#0ea5e9'; 
        } else {
            icono.className = 'fas fa-sort inv-sort-icon';
            icono.style.color = '#94a3b8';
        }
    });

    // Ordenar las filas
    filas.sort((a, b) => {
        let valA, valB;

        // 🚨 CASO ESPECIAL: Si es el Conteo Físico, leemos el <input>
        if (tipoDato === 'input-numero') {
            const inputA = a.cells[colIndex].querySelector('input');
            const inputB = b.cells[colIndex].querySelector('input');
            
            // Si el input está vacío, le damos un valor muy bajo para que se vaya al fondo
            valA = (inputA && inputA.value !== "") ? parseFloat(inputA.value) : -999999;
            valB = (inputB && inputB.value !== "") ? parseFloat(inputB.value) : -999999;
        } else {
            valA = a.cells[colIndex].innerText.trim();
            valB = b.cells[colIndex].innerText.trim();
        }

        // Lógica de conversión según el tipo de dato
        if (tipoDato === 'fecha') {
            const parsearFecha = (str) => {
                if (!str || str === '-') return 0;
                const partes = str.split('-');
                if (partes.length === 3) return new Date(partes[2], partes[1] - 1, partes[0]).getTime();
                return 0;
            };
            valA = parsearFecha(valA);
            valB = parsearFecha(valB);
            
        } else if (tipoDato === 'numero') {
            // Limpia todo menos números, puntos y signo negativo real
            valA = parseFloat(valA.replace(/[^+0-9.-]+/g, "")) || 0;
            valB = parseFloat(valB.replace(/[^+0-9.-]+/g, "")) || 0;
            
        } else if (tipoDato !== 'input-numero') {
            valA = valA.toLowerCase();
            valB = valB.toLowerCase();
        }

        // Comparar
        if (valA === valB) return 0;
        let comparacion = valA > valB ? 1 : -1;
        
        return invSortAsc ? comparacion : -comparacion;
    });

    // Reinyectar ordenado
    filas.forEach(fila => tbody.appendChild(fila));
}

// Variable global para recordar si estamos en orden ascendente o descendente en SALIDAS
let ordenSalidaDescendente = true; 

function ordenarPorFechaSalida() {
    const tbody = document.getElementById('body-tabla-salidas');
    const filas = Array.from(tbody.querySelectorAll('tr'));
    
    // Si la tabla está vacía o tiene el mensaje de "No hay salidas", no hacemos nada
    if (filas.length === 0 || (filas.length === 1 && filas[0].cells.length === 1)) return;

    // Invertimos el orden actual
    ordenSalidaDescendente = !ordenSalidaDescendente;
    
    // Cambiamos el triangulito visualmente
    const icono = document.getElementById('icono-sort-salida');
    if (icono) {
        icono.className = ordenSalidaDescendente ? 'fas fa-caret-down' : 'fas fa-caret-up';
        icono.style.color = '#0ea5e9'; 
    }

    // Ordenamos las filas
    filas.sort((a, b) => {
        // La fecha de salida está en la primera columna (índice 0)
        const textoA = a.cells[0].innerText.trim();
        const textoB = b.cells[0].innerText.trim();
        
        // Función interna para convertir "DD-MM-YYYY" a milisegundos
        const parsearFecha = (fechaStr) => {
            if (!fechaStr || fechaStr === '-') return 0;
            const partes = fechaStr.split('-');
            if (partes.length === 3) {
                // Formato: año, mes (base 0), día
                return new Date(partes[2], partes[1] - 1, partes[0]).getTime();
            }
            return 0;
        };

        const valorA = parsearFecha(textoA);
        const valorB = parsearFecha(textoB);

        if (valorA === valorB) return 0;
        
        if (ordenSalidaDescendente) {
            return valorA < valorB ? 1 : -1; // Más recientes primero
        } else {
            return valorA > valorB ? 1 : -1; // Más antiguos primero
        }
    });

    // Reinsertamos las filas ya ordenadas
    filas.forEach(fila => tbody.appendChild(fila));
}

function filtrarProveedores() {
    const textoBuscado = document.getElementById('filtro-busqueda-prov').value.toUpperCase();
    const mostrarInactivos = document.getElementById('chk-mostrar-inactivos').checked;
    const filas = document.querySelectorAll('.fila-proveedor-item');

    filas.forEach(fila => {
        const ruc = fila.querySelector('.prov-ruc-item').innerText.toUpperCase();
        const razon = fila.querySelector('.prov-razon-item').innerText.toUpperCase();
        const estado = fila.getAttribute('data-estado');

        // Validaciones
        const coincideTexto = ruc.includes(textoBuscado) || razon.includes(textoBuscado);
        const coincideEstado = mostrarInactivos ? true : (estado === 'ACTIVO');

        if (coincideTexto && coincideEstado) {
            fila.style.display = ''; 
        } else {
            fila.style.display = 'none'; 
        }
    });
}

// Función para formatear números a moneda (Ej: 108988.39 -> 108,988.39)
const formatearMoneda = (numero) => {
    return parseFloat(numero).toLocaleString('en-US', {
        minimumFractionDigits: 2,
        maximumFractionDigits: 2
    });
};


// ==================================================
// LÓGICA INTERACTIVA DEL INVENTARIO FÍSICO
// ==================================================
function calcularDiferenciaInline(idMov) { // Cambiamos idProducto por idMov para que coincida con el HTML
    // Buscamos los elementos usando el ID único del movimiento (lote)
    const inputConteo = document.getElementById(`conteo-${idMov}`);
    const spanDiferencia = document.getElementById(`dif-${idMov}`);
    
    // Obtenemos el stock RESTANTE del HTML (que ya viene actualizado del backend)
    const stockActual = parseFloat(document.getElementById(`stock-${idMov}`).innerText) || 0;
    
    // Si la caja está vacía, reiniciamos visualmente
    if (inputConteo.value === "") {
        spanDiferencia.innerText = "-"; // Volvemos al estado inicial
        spanDiferencia.style.color = '#94a3b8';
        return;
    }

    const conteo = parseFloat(inputConteo.value) || 0;
    const diferencia = conteo - stockActual;

    // Formateamos la diferencia: si es positiva, agregamos el signo '+'
    spanDiferencia.innerText = diferencia >= 0 ? `+${diferencia}` : diferencia;

    // Colores dinámicos
    if (diferencia > 0) {
        spanDiferencia.style.color = '#10b981'; // Verde (Sobra)
    } else if (diferencia < 0) {
        spanDiferencia.style.color = '#ef4444'; // Rojo (Falta)
    } else {
        spanDiferencia.style.color = '#f59e0b'; // Naranja (Exacto/Cuadrado)
    }
}


function guardarConteoInline(idMov) {
    const inputConteo = document.getElementById(`conteo-${idMov}`);
    const valor = inputConteo.value;

    if (valor === "") return;

    // 🚨 CORRECCIÓN AQUÍ: Los IDs deben coincidir exactamente con el HTML
    const statusIcon = document.getElementById(`status-${idMov}`);
    const btnEdit = document.getElementById(`btn-edit-${idMov}`);
    
    // Bloquear visualmente el input
    inputConteo.disabled = true; 
    inputConteo.style.backgroundColor = '#f1f5f9'; // Fondo gris claro
    inputConteo.style.borderColor = 'transparent';
    
    // Ocultar el lápiz temporalmente
    if (btnEdit) btnEdit.style.display = 'none';

    // Petición AJAX
    fetch('/almacen/guardar-conteo-fisico', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ id_producto: idMov, conteo_fisico: valor }) 
        // Nota: Enviamos idMov bajo la llave 'id_producto' porque así lo configuramos en Python
    })
    .then(res => res.json())
    .then(data => {
        if(data.success) {
            // Mostrar check verde de éxito
            if (statusIcon) statusIcon.style.display = 'inline-block';
            
            // Después de 2 segundos, quitar el check verde y regresar el lápiz
            setTimeout(() => {
                if (statusIcon) statusIcon.style.display = 'none';
                if (btnEdit) btnEdit.style.display = 'inline-block';
            }, 2000);
        } else {
            alert(data.message);
            inputConteo.disabled = false;
            if (btnEdit) btnEdit.style.display = 'inline-block';
        }
    })
    .catch(error => {
        console.error("Error al guardar conteo:", error);
        inputConteo.disabled = false;
        if (btnEdit) btnEdit.style.display = 'inline-block';
    });
}

function habilitarEdicionConteo(idProducto) {
    const inputConteo = document.getElementById(`conteo-${idProducto}`);
    
    // Desbloquear input
    inputConteo.disabled = false;
    inputConteo.style.backgroundColor = '#ffffff';
    inputConteo.style.borderColor = '#0ea5e9'; // Borde azul indicando que está activo
    
    // Poner el cursor de escritura automáticamente adentro
    inputConteo.focus();
    
    // Seleccionar todo el número que haya adentro para borrarlo rápido si escribe
    inputConteo.select();
}


// ==================================================
// FUNCIONALIDAD PARA PROVEEDORES
// ==================================================

function toggleListadoProveedores() {
    const btn = document.getElementById('btn-toggle-listado-prov');
    const panel = document.getElementById('panel-listado-proveedores');
    
    if (panel.style.display === 'none') {
        panel.style.display = 'table-row';
        btn.classList.add('open');
        document.getElementById('filtro-busqueda-prov').focus();
    } else {
        panel.style.display = 'none';
        btn.classList.remove('open');
    }
}

// 🚨 ESTA DEBE SER LA ÚNICA FUNCIÓN "filtrarProveedores" EN TODO TU ARCHIVO
function filtrarProveedores() {
    const textoBuscado = document.getElementById('filtro-busqueda-prov').value.toUpperCase();
    
    // Verificamos si el checkbox existe para evitar errores si aún no lo agregaste al HTML
    const chkInactivos = document.getElementById('chk-mostrar-inactivos');
    const mostrarInactivos = chkInactivos ? chkInactivos.checked : false;
    
    const filas = document.querySelectorAll('.fila-proveedor-item');

    filas.forEach(fila => {
        const ruc = fila.querySelector('.prov-ruc-item').innerText.toUpperCase();
        const razon = fila.querySelector('.prov-razon-item').innerText.toUpperCase();
        const estado = fila.getAttribute('data-estado');

        // Validaciones
        const coincideTexto = ruc.includes(textoBuscado) || razon.includes(textoBuscado);
        const coincideEstado = mostrarInactivos ? true : (estado === 'ACTIVO');

        if (coincideTexto && coincideEstado) {
            fila.style.display = ''; 
        } else {
            fila.style.display = 'none'; 
        }
    });
}

// 🚨 ESTA DEBE SER LA ÚNICA FUNCIÓN "eliminarProveedor" EN TODO TU ARCHIVO
function eliminarProveedor(id, razonSocial) {
    if (!confirm(`¿Deseas pasar a INACTIVO al proveedor "${razonSocial}"?\nYa no aparecerá en las opciones de almacén.`)) return;

    fetch('/almacen/eliminar-proveedor', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ id_proveedor: id })
    })
    .then(res => res.json())
    .then(data => {
        if(data.error) throw new Error(data.error);
        cargarDatosMaestros();
        const idEdicion = document.getElementById('id-proveedor-editar').value;
        if (idEdicion == id) cancelarEdicionProveedor();
    })
    .catch(err => alert('Error: ' + err.message));
}

function reactivarProveedor(id, razonSocial) {
    if (!confirm(`¿Deseas REACTIVAR al proveedor "${razonSocial}"?`)) return;

    fetch('/almacen/reactivar-proveedor', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ id_proveedor: id })
    })
    .then(res => res.json())
    .then(data => {
        if(data.error) throw new Error(data.error);
        cargarDatosMaestros();
    })
    .catch(err => alert('Error: ' + err.message));
}

function cargarDatosParaEditarProveedor(id, ruc, razon, comercial, celular, correo, dir) {
    const btnGuardar = document.getElementById('btn-guardar-prov');
    btnGuardar.innerHTML = '<i class="fas fa-save"></i>';
    document.getElementById('btn-cancelar-edicion-prov').style.display = 'inline-flex';

    document.getElementById('id-proveedor-editar').value = id;
    document.getElementById('prov-ruc').value = ruc;
    document.getElementById('prov-razon').value = razon;
    document.getElementById('prov-comercial').value = comercial;
    document.getElementById('prov-celular').value = celular;
    document.getElementById('prov-correo').value = correo;
    document.getElementById('prov-dir').value = dir;
}

function cancelarEdicionProveedor() {
    const btnGuardar = document.getElementById('btn-guardar-prov');
    btnGuardar.innerHTML = '<i class="fas fa-plus"></i>';
    document.getElementById('btn-cancelar-edicion-prov').style.display = 'none';

    document.getElementById('id-proveedor-editar').value = "";
    document.getElementById('prov-ruc').value = "";
    document.getElementById('prov-razon').value = "";
    document.getElementById('prov-comercial').value = "";
    document.getElementById('prov-celular').value = "";
    document.getElementById('prov-correo').value = "";
    document.getElementById('prov-dir').value = "";
}

function editarDesdeListaProveedor(id, ruc, razon, comercial, celular, correo, dir) {
    cargarDatosParaEditarProveedor(id, ruc, razon, comercial, celular, correo, dir);
    toggleListadoProveedores();
    
    const formulario = document.getElementById('prov-ruc');
    formulario.scrollIntoView({ behavior: 'smooth', block: 'center' });
    
    const filaEdicion = formulario.closest('tr');
    filaEdicion.style.backgroundColor = '#fef2f2';
    setTimeout(() => { filaEdicion.style.backgroundColor = '#fffbeb'; }, 800);
}


// Variable global para guardar los datos y consultarlos rápido sin saturar la red
window.productosData = [];
document.addEventListener('DOMContentLoaded', function() {
    
    // ==========================================
    // 1. MANEJO DE VISTAS (Pestañas principales y subpestañas)
    // ==========================================
    const mainTabs = document.querySelectorAll('#almacen .alm-main-tab');
    const views = document.querySelectorAll('#almacen .alm-view-content');

    mainTabs.forEach(tab => {
        tab.addEventListener('click', () => {
            mainTabs.forEach(t => t.classList.remove('active'));
            views.forEach(v => { v.classList.remove('active'); v.style.display = 'none'; });
            
            tab.classList.add('active');
            const targetView = document.getElementById(tab.getAttribute('data-view'));
            targetView.style.display = 'block';
            setTimeout(() => { targetView.classList.add('active'); }, 10);
        });
    });

    const subTabs = document.querySelectorAll('#almacen .alm-sub-tab');
    subTabs.forEach(tab => {
        tab.addEventListener('click', () => {
            subTabs.forEach(t => t.classList.remove('active'));
            tab.classList.add('active');
        });
    });

    const activeTabId = sessionStorage.getItem('activeAlmacenTab');
    if (activeTabId) {
        const tabToActivate = document.querySelector(`[data-view="${activeTabId}"]`);
        if (tabToActivate) { tabToActivate.click(); }
        sessionStorage.removeItem('activeAlmacenTab'); 
    }

    // ==========================================
    // 2. INICIALIZAR CATÁLOGOS MAESTROS (Categorías y Productos)
    // ==========================================
    $('#sel-cat-producto').select2({
        placeholder: "Buscar categoría...",
        allowClear: true,
        width: '100%'
    });

    $('#sel-cat-producto').on('change', function() {
        const idCat = $(this).val();
        const inputCodigo = document.getElementById('txt-codigo-generado');
        const idEdicion = document.getElementById('id-producto-editar').value;
        
        if (!idCat) {
            inputCodigo.value = "";
            return;
        }

        if (idEdicion !== "") { return; }

        fetch(`/almacen/siguiente-codigo/${idCat}`)
            .then(res => res.json())
            .then(data => {
                if(data.success) { inputCodigo.value = data.codigo; }
            });
    });

    $('#ent-sel-producto, #ent-sel-proveedor, #ent-sel-empleado-recupero').select2({
        placeholder: "Buscar...",
        allowClear: true,
        width: '100%'
    });

    // ==========================================
    // 3. INICIALIZAR MÓDULO DE ENTRADAS
    // ==========================================
    $('#ent-sel-producto, #ent-sel-proveedor').select2({
        placeholder: "Buscar...",
        allowClear: true,
        width: '100%'
    });

    const hoy = new Date().toISOString().split('T')[0];
    document.getElementById('ent-fecha-fac').value = hoy;
    document.getElementById('ent-fecha-ing').value = hoy;

    // 🚨 CORRECCIÓN: DELEGACIÓN DE EVENTOS PARA EVITAR EL BLOQUEO ZOMBIE
    $(document).on('change', '#ent-sel-producto', function() {
        const idProd = $(this).val();
        const inputTalla = document.getElementById('ent-talla');
        
        if (!idProd) {
            document.getElementById('ent-codigo').value = '';
            // Reset al estado bloqueado
            inputTalla.disabled = true;
            inputTalla.value = '';
            inputTalla.placeholder = '-';
            inputTalla.style.backgroundColor = '#cbd5e1';
            inputTalla.style.borderColor = 'transparent';
            return;
        }
        
        const prod = window.productosData.find(p => p.id_producto == idProd);
        if (prod) { 
            document.getElementById('ent-codigo').value = prod.codigo; 
            
            // Verificamos de forma segura si la propiedad existe
            const categoria = (prod.categoria_nombre || '').toUpperCase();
            
            if (categoria.includes('UNIFORME') || categoria.includes('ROPA')) {
                // 🔓 DESBLOQUEAR
                inputTalla.disabled = false;
                inputTalla.placeholder = "S, M...";
                inputTalla.style.backgroundColor = "#f5f3ff";
                inputTalla.style.borderColor = "#8b5cf6";
                inputTalla.focus();
            } else {
                // 🔒 BLOQUEAR
                inputTalla.disabled = true;
                inputTalla.value = '';
                inputTalla.placeholder = '-';
                inputTalla.style.backgroundColor = '#cbd5e1';
                inputTalla.style.borderColor = 'transparent';
            }
        }
    });

    // 🚨 EL EVENTO MÁGICO DEL RECUPERO Y DEVOLUCIÓN DINEÁMICO 🚨
    $(document).on('change', '#ent-sel-proveedor', function() {
        const provTexto = $(this).find("option:selected").text().toUpperCase();
        const esRecupero = provTexto.includes('RECUPERO') || provTexto.includes('DEVOLUCION');
        
        // 🚨 NUEVA VERIFICACIÓN: Identificamos si es específicamente una Devolución
        const esDevolucion = provTexto.includes('DEVOLUCION');
        
        const inFactura = document.getElementById('ent-factura');
        const inGuia = document.getElementById('ent-guia');
        const inPrecio = document.getElementById('ent-precio');
        const selEmpleado = $('#ent-sel-empleado-recupero'); 

        if (esRecupero) {
            // 🚨 CONFIGURACIÓN DINÁMICA: Asignamos prefijos y guías según el caso
            const prefijo = esDevolucion ? 'DEV-' : 'REC-';
            const textoGuia = esDevolucion ? 'DEVOLUCION' : 'RECUPERO';

            // 🔒 BLOQUEAR COMPRAS CON DATOS AUTOGENERADOS
            inFactura.value = prefijo + Date.now().toString().slice(-6); 
            inFactura.disabled = true;
            inFactura.style.backgroundColor = '#e2e8f0';
            
            inGuia.value = textoGuia;
            inGuia.disabled = true;
            inGuia.style.backgroundColor = '#e2e8f0';
            
            inPrecio.value = '0.00';
            inPrecio.disabled = true;
            inPrecio.style.backgroundColor = '#e2e8f0';

            // 🔓 DESBLOQUEAR EMPLEADO
            selEmpleado.prop('disabled', false);
            selEmpleado.next('.select2-container').find('.select2-selection').css({
                'background-color': '#f5f3ff',
                'border-color': '#8b5cf6'
            });
            
        } else {
            // 🔓 DEVOLVER A LA NORMALIDAD (Compras regulares)
            
            // 🚨 LIMPIEZA ADAPTADA: Borramos la factura si empezó con REC- o con DEV-
            if (inFactura.value.startsWith('REC-') || inFactura.value.startsWith('DEV-')) { 
                inFactura.value = ''; 
            }
            inFactura.disabled = false;
            inFactura.style.backgroundColor = '#ffffff';
            
            // Borramos la guía si contenía cualquiera de los dos textos automáticos
            if (inGuia.value === 'RECUPERO' || inGuia.value === 'DEVOLUCION') { 
                inGuia.value = ''; 
            }
            inGuia.disabled = false;
            inGuia.style.backgroundColor = '#ffffff';
            
            if (inPrecio.value === '0.00') { inPrecio.value = ''; }
            inPrecio.disabled = false;
            inPrecio.style.backgroundColor = '#ffffff';

            // 🔒 BLOQUEAR EMPLEADO
            selEmpleado.val('').trigger('change'); 
            selEmpleado.prop('disabled', true);
            selEmpleado.next('.select2-container').find('.select2-selection').css({
                'background-color': '#cbd5e1',
                'border-color': 'transparent'
            });
        }
    });

    // INICIALIZAR SELECTS DE SALIDAS
    $('#sal-sel-producto').select2({
        placeholder: "Buscar producto (Nombre - Prov - Fecha)...",
        allowClear: true,
        width: '100%',
        templateResult: function (data) {
            if (!data.id) { return data.text; }
            return $(data.element.getAttribute('data-html'));
        },
        templateSelection: function (data) {
            if (!data.id) { return data.text; }
            return $(data.element.getAttribute('data-html'));
        }
    });

    $('#sal-sel-empleado').select2({
        placeholder: "Buscar empleado...",
        allowClear: true,
        width: '100%'
    });

    // Poner la fecha de hoy por defecto en salidas
    const hoySalida = new Date().toISOString().split('T')[0];
    const inputSalFecha = document.getElementById('sal-fecha');
    if(inputSalFecha) inputSalFecha.value = hoySalida;

    // Auto-completar el código del producto al seleccionarlo en SALIDAS
    $('#sal-sel-producto').on('change', function() {
        const idLote = $(this).val(); // 🚨 Esto ahora es un id_lote
        
        if (!idLote) {
            document.getElementById('sal-codigo').value = '';
            return;
        }
        
        // 🚨 Buscamos en lotesData, NO en productosData
        const lote = window.lotesData.find(l => l.id_lote == idLote);
        if (lote) { 
            document.getElementById('sal-codigo').value = lote.codigo; 
        }
    });

    $('#sal-sel-empleado').on('change', function() {
        const idEmp = $(this).val();
        const inputArea = document.getElementById('sal-area');
        
        // Si borra el empleado, limpiamos el área
        if (!idEmp) {
            inputArea.value = '';
            return;
        }
        
        // Buscar empleado en la memoria y extraer su área
        const empleado = window.empleadosData.find(e => e.id_empleado == idEmp);
        if (empleado) {
            inputArea.value = empleado.area;
        }
    });


    // ⚡ ANTES aquí se llamaba cargarDatosMaestros() y cargarHistorialKardex(1) al abrir el sistema,
    //    aunque el usuario nunca entrara a Almacén. Ahora se cargan en cargarAlmacenInicial() (ver showSection).
    
    // 1. Detectar cuando el contenedor del Select2 recibe el foco y forzar su apertura
    $(document).on('focus', '.select2-selection.select2-selection--single', function() {
        $(this).closest('.select2-container').siblings('select:enabled').select2('open');
    });

    // 2. Asegurar que el cursor parpadee inmediatamente dentro de la caja de búsqueda
    $(document).on('select2:open', () => {
        setTimeout(() => {
            const searchField = document.querySelector('.select2-container--open .select2-search__field');
            if (searchField) searchField.focus();
        }, 10);
    });
});

// MATEMÁTICA EN TIEMPO REAL
function calcularInventario() {
    const stock = parseFloat(document.getElementById('inv-stock').value) || 0;
    const precio = parseFloat(document.getElementById('inv-precio').value) || 0;
    const conteo = parseFloat(document.getElementById('inv-conteo').value) || 0;

    const total = stock * precio;
    const diferencia = conteo - stock;

    document.getElementById('inv-total').value = total.toFixed(2);
    
    const inputDiferencia = document.getElementById('inv-diferencia');
    inputDiferencia.value = diferencia;

    // Colorear diferencia para feedback visual
    if (diferencia > 0) {
        inputDiferencia.style.color = '#10b981'; // Verde (Sobra)
    } else if (diferencia < 0) {
        inputDiferencia.style.color = '#ef4444'; // Rojo (Falta)
    } else {
        inputDiferencia.style.color = '#475569'; // Gris (Cuadrado)
    }
}


// ==================================================
// GUARDAR Y ACORDEÓN DE INVENTARIO
// ==================================================

function guardarInventario() {
    const idProd = document.getElementById('inv-sel-producto').value;
    const stock = document.getElementById('inv-stock').value;
    const precio = document.getElementById('inv-precio').value;

    if (!idProd) {
        alert("Debe seleccionar un producto primero.");
        return;
    }

    fetch('/almacen/guardar-inventario', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
            id_producto: idProd,
            stock: stock,
            precio_igv: precio
        })
    })
    .then(res => res.json())
    .then(data => {
        if(data.success) {
            alert(data.message);
            // Limpiamos la pantalla
            $('#inv-sel-producto').val('').trigger('change');
            document.getElementById('inv-conteo').value = '';
            
            sessionStorage.setItem('activeAlmacenTab', 'alm-view-inventario');
            location.reload(); 
        } else {
            alert(data.message);
        }
    });
}

function toggleListadoInventario() {
    const btn = document.getElementById('btn-toggle-listado-inv');
    const panel = document.getElementById('panel-listado-inventario');
    
    if (panel.style.display === 'none') {
        panel.style.display = 'table-row';
        btn.classList.add('open');
        document.getElementById('filtro-busqueda-inv').focus();
    } else {
        panel.style.display = 'none';
        btn.classList.remove('open');
    }
}

function filtrarInventario() {
    const inputBuscado = document.getElementById('filtro-busqueda-inv').value.toUpperCase().trim();
    
    // 1. Separamos lo que el usuario escribió por espacios. 
    // .filter(Boolean) elimina espacios en blanco adicionales si el usuario pone doble espacio.
    const palabras = inputBuscado.split(/\s+/).filter(Boolean);
    
    const filas = document.querySelectorAll('.fila-inv-item');

    // Variables para los totales
    let sumaPrecioFiltrado = 0;
    let sumaTotalFiltrado = 0;

    filas.forEach(fila => {
        const celdas = fila.getElementsByTagName('td');
        
        const fecha = celdas[0].textContent.toUpperCase();
        const codigo = celdas[1].textContent.toUpperCase();
        const nombre = celdas[2].textContent.toUpperCase();
        const proveedor = celdas[4].textContent.toUpperCase();
        const categoria = celdas[5].textContent.toUpperCase();

        // 2. Unimos todo el texto relevante de la fila en un solo "bloque" de texto
        const contenidoFila = `${fecha} ${codigo} ${nombre} ${proveedor} ${categoria}`;

        // 3. Magia del filtro: Verificamos si TODAS las palabras buscadas están incluidas en el contenido
        // Si el usuario no escribió nada (palabras está vacío), .every() retorna true y muestra todo.
        const coincide = palabras.every(palabra => contenidoFila.includes(palabra));

        if (coincide) {
            fila.style.display = ''; // Mostramos la fila
            
            // 🚨 MEJORA DE SEGURIDAD: 
            // Usamos una expresión regular /[^0-9.-]+/g que elimina TODO lo que no sea número o punto.
            // Así, si el texto dice "S/ 1,200.50", lo limpia dejando solo "1200.50" para sumar sin errores (NaN).
            const textoPrecio = celdas[8].textContent.replace(/[^0-9.-]+/g, "");
            const textoTotal = celdas[9].textContent.replace(/[^0-9.-]+/g, "");
            
            const precioFila = parseFloat(textoPrecio) || 0;
            const totalFila = parseFloat(textoTotal) || 0;
            
            sumaPrecioFiltrado += precioFila;
            sumaTotalFiltrado += totalFila;
            
        } else {
            fila.style.display = 'none'; // Ocultamos la fila
        }
    });

    // 🚨 ACTUALIZAMOS EL FOOTER AL TERMINAR DE FILTRAR
    const elSumaPrecio = document.getElementById('inv-total-precio');
    const elSumaTotal = document.getElementById('inv-total-general');
    
    if(elSumaPrecio) elSumaPrecio.innerText = `S/ ${formatearMoneda(sumaPrecioFiltrado)}`;
    if(elSumaTotal) elSumaTotal.innerText = `S/ ${formatearMoneda(sumaTotalFiltrado)}`;
}


function exportarExcelInventario() {
    const search = document.getElementById('filtro-busqueda-inv').value;
    const url = `/almacen/api/exportar-excel-inventario?search=${encodeURIComponent(search)}`;
    window.open(url, '_blank');
}

// ==================================================
// FUNCIONES DEL KARDEX DE ENTRADAS (RETENCIÓN)
// ==================================================

let listaEntradasTemporales = [];

function agregarFilaTemporal() {
    const fechaFac = document.getElementById('ent-fecha-fac').value;
    const fechaIng = document.getElementById('ent-fecha-ing').value;
    const factura = document.getElementById('ent-factura').value.toUpperCase();
    const guia = document.getElementById('ent-guia').value.toUpperCase();
    const idProv = document.getElementById('ent-sel-proveedor').value;
    const proveedorTexto = $("#ent-sel-proveedor option:selected").text();

    const esRecupero = proveedorTexto.includes('RECUPERO') || proveedorTexto.includes('DEVOLUCION');
    const idEmpRec = document.getElementById('ent-sel-empleado-recupero').value;
    const empRecTexto = $("#ent-sel-empleado-recupero option:selected").text();
    
    const idProd = document.getElementById('ent-sel-producto').value;
    const productoTexto = $("#ent-sel-producto option:selected").text();
    const codigoProd = document.getElementById('ent-codigo').value;
    const cantidad = parseFloat(document.getElementById('ent-cantidad').value);
    let precio = parseFloat(document.getElementById('ent-precio').value);
    if (esRecupero) precio = 0.00;
    const obs = document.getElementById('ent-obs').value;

    const inputTalla = document.getElementById('ent-talla');
    const talla = inputTalla.value.trim().toUpperCase();

    // 1. Validaciones generales mínimas para cualquier tipo de ingreso
    if (!idProv || !idProd || isNaN(cantidad) || cantidad <= 0) {
        alert("Proveedor, Producto y Cantidad son obligatorios y deben ser válidos.");
        return;
    }

    // 2. Si es un proceso de RECUPERO o DEVOLUCIÓN
    if (esRecupero) {
        if (!idEmpRec) {
            alert("Debe seleccionar al Empleado que entrega el material recuperado/devuelto.");
            return;
        }
    } 
    // 3. Si es un INGRESO NORMAL (Compra comercial regular)
    else {
        if (!factura || factura.trim() === "") {
            alert("El Nro de Factura es obligatorio para ingresos normales.");
            return;
        }
        if (isNaN(precio) || precio < 0) {
            alert("El Precio es obligatorio y debe ser un número válido para ingresos normales.");
            return;
        }

    }

    if (listaEntradasTemporales.length === 0) {
        document.querySelectorAll('.alm-input-lock').forEach(input => {
            input.disabled = true;
            input.style.backgroundColor = '#e2e8f0';
        });
        $('#ent-sel-proveedor').prop('disabled', true);
        
        // 🚨 También bloqueamos al empleado para que todo el lote pertenezca a la misma persona
        $('#ent-sel-empleado-recupero').prop('disabled', true); 
    }

    listaEntradasTemporales.push({
        idTemporal: Date.now(), 
        fecha_fac: fechaFac,
        fecha_ing: fechaIng,
        factura: factura,
        guia: guia,
        id_proveedor: idProv,
        proveedor_nombre: proveedorTexto,
        id_producto: idProd,
        producto_nombre: productoTexto,
        codigo: codigoProd,
        cantidad: cantidad,
        precio: precio,
        talla: talla !== "" ? talla : '-',
        id_empleado_recupero: esRecupero ? idEmpRec : null,
        empleado_recupero_nombre: esRecupero ? empRecTexto : '-',
        obs: obs
    });

    $('#ent-sel-producto').val('').trigger('change');
    document.getElementById('ent-cantidad').value = '';
    
    if (!esRecupero) { // Solo limpiamos el precio si no es recupero
        document.getElementById('ent-precio').value = '';
    }
    
    document.getElementById('ent-obs').value = '';
    inputTalla.value = '';
    
    $('#ent-sel-producto').select2('open');

    renderizarTablaTemporales();
}

function renderizarTablaTemporales() {
    const tbody = document.getElementById('body-tabla-entradas');
    tbody.innerHTML = '';

    // 1. Si el usuario ESTÁ DIGITANDO
    if (listaEntradasTemporales.length > 0) {
        listaEntradasTemporales.forEach(item => {
            // Evaluamos la observación para evitar errores si viene vacía
            const observacion = item.obs ? item.obs : '-';

            const fila = `
                <tr style="background-color: #fffbeb;">
                    <td>${item.fecha_fac}</td>
                    <td>${item.fecha_ing}</td>
                    <td>${item.factura}</td>
                    <td>${item.guia}</td>
                    <td><span class="alm-badge alm-badge-outline">${item.codigo}</span></td>
                    <td style="color: #475569; font-weight: 600;">${item.producto_nombre}</td>
                    
                    <td style="color: #8b5cf6; font-weight: bold; text-align: center;">${item.talla}</td>
                    
                    <td style="font-size: 0.85rem; color: #475569;">${item.empleado_recupero_nombre}</td>
                    
                    <td class="alm-text-green alm-bold">+${item.cantidad}</td>
                    <td class="alm-bold">S/ ${item.precio.toFixed(2)}</td>
                    <td>${item.proveedor_nombre}</td>
                    <!-- CORRECCIÓN AQUÍ: Usamos la variable 'observacion' -->
                    <td class="alm-truncate-obs" title="${observacion !== '-' ? observacion : 'Sin observaciones'}">${observacion}</td>
                    <td class="alm-text-center">
                        <button class="alm-icon-btn" style="color: #ef4444;" onclick="eliminarFilaTemporal(${item.idTemporal})" title="Eliminar fila (Temporal)"><i class="fas fa-trash-alt"></i></button>
                    </td>
                </tr>
            `;
            tbody.insertAdjacentHTML('beforeend', fila);
        });
    } 
    // 2. Si la memoria está VACÍA (HISTÓRICO BD)
    else {
        if (!window.historicoEntradas || window.historicoEntradas.length === 0) {
            tbody.innerHTML = `<tr><td colspan="13" class="alm-text-center" style="color: #94a3b8; padding: 20px;">No hay historial de entradas. Agregue productos a la lista con el botón (+).</td></tr>`;
        } else {
            window.historicoEntradas.forEach(e => {
                // Evaluamos la observación para el histórico
                const observacion = e.obs ? e.obs : '-';

                const fila = `
                    <tr>
                        <td>${e.fecha_fac}</td>
                        <td>${e.fecha_ing}</td>
                        <td>${e.factura}</td>
                        <td>${e.guia}</td>
                        <td><span class="alm-badge alm-badge-outline">${e.codigo}</span></td>
                        <td style="color: #475569; font-weight: 600;">${e.producto}</td>
                        
                        <td style="color: #8b5cf6; font-weight: bold; text-align: center;">${e.talla ? e.talla : '-'}</td>
                        
                        <td style="font-size: 0.85rem; color: #475569;">${e.empleado_recupero ? e.empleado_recupero : '-'}</td>
                        
                        <td class="alm-text-green alm-bold">+${e.cantidad}</td>
                        <td>S/ ${e.precio ? e.precio.toFixed(2) : '0.00'}</td>
                        <td>${e.proveedor}</td>
                        <!-- CORRECCIÓN AQUÍ: Usamos la variable 'observacion' -->
                        <td id="td-obs-${e.id_mov}" class="alm-truncate-obs" title="${observacion !== '-' ? observacion : 'Sin observaciones'}">${observacion}</td>
                        <td class="alm-text-center">
                            <button type="button" class="alm-icon-btn" style="color: #ef4444;" title="Eliminar Movimiento" onclick="eliminarMovimientoBd(${e.id_mov})">
                                <i class="fas fa-trash-alt"></i>
                            </button>
                        </td>
                    </tr>
                `;
                tbody.insertAdjacentHTML('beforeend', fila);
            });
        }

        // Desbloquear cabeceras
        document.querySelectorAll('.alm-input-lock').forEach(input => {
            input.disabled = false;
            input.style.backgroundColor = '#ffffff';
        });
        $('#ent-sel-proveedor').prop('disabled', false);
        $('#ent-sel-empleado-recupero').prop('disabled', false);
    }
}

function eliminarFilaTemporal(idTemp) {
    listaEntradasTemporales = listaEntradasTemporales.filter(item => item.idTemporal !== idTemp);
    renderizarTablaTemporales();
}

function guardarEntradasLote() {
    if (listaEntradasTemporales.length === 0) {
        alert("No hay productos en la lista para guardar.");
        return;
    }

    const confirmacion = confirm(`¿Está seguro de GUARDAR ESTA FACTURA con ${listaEntradasTemporales.length} producto(s)?\n\nEsto actualizará automáticamente el stock en el Inventario Físico.`);
    if (!confirmacion) return;

    const primerItem = listaEntradasTemporales[0];
    const payload = {
        cabecera: {
            fecha_fac: primerItem.fecha_fac,
            fecha_ing: primerItem.fecha_ing,
            factura: primerItem.factura,
            guia: primerItem.guia,
            id_proveedor: primerItem.id_proveedor
        },
        detalles: listaEntradasTemporales.map(item => ({
            id_producto: item.id_producto,
            cantidad: item.cantidad,
            precio: item.precio,
            talla: item.talla,
            id_empleado_recupero: item.id_empleado_recupero,
            obs: item.obs
        }))
    };

    const btnGuardar = document.getElementById('btn-guardar-lote');
    btnGuardar.innerHTML = '<i class="fas fa-spinner fa-spin"></i>'; 
    btnGuardar.disabled = true;

    fetch('/almacen/guardar-entrada-lote', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
    })
    .then(res => res.json())
    .then(data => {
        if(data.success) {
            alert("¡Factura guardada y stock actualizado exitosamente!");
            listaEntradasTemporales = [];
            renderizarTablaTemporales();
            
            document.getElementById('ent-factura').value = '';
            document.getElementById('ent-guia').value = '';
            $('#ent-sel-proveedor').val('').trigger('change');
            $('#ent-sel-producto').val('').trigger('change');
            $('#ent-sel-empleado-recupero').val('').trigger('change');
            
            cargarDatosMaestros();
            cargarHistorialKardex(1); 
        } else {
            alert(data.message);
        }
    })
    .finally(() => {
        btnGuardar.innerHTML = '<i class="fas fa-save"></i>';
        btnGuardar.disabled = false;
    });
}


// Variable global para recordar si estamos en orden ascendente o descendente
let ordenFechaDescendente = true; 

function ordenarPorFechaFactura() {
    const tbody = document.getElementById('body-tabla-entradas');
    const filas = Array.from(tbody.querySelectorAll('tr'));
    
    // Si la tabla está vacía (o tiene el mensaje de "No hay entradas"), no hacemos nada
    if (filas.length === 0 || (filas.length === 1 && filas[0].cells.length === 1)) return;

    // Invertimos el orden actual
    ordenFechaDescendente = !ordenFechaDescendente;
    
    // Cambiamos el triangulito visualmente (Arriba / Abajo) y lo pintamos de azul
    const icono = document.getElementById('icono-sort-fecha');
    if (icono) {
        icono.className = ordenFechaDescendente ? 'fas fa-caret-down' : 'fas fa-caret-up';
        icono.style.color = '#0ea5e9'; 
    }

    // Ordenamos las filas
    filas.sort((a, b) => {
        // La fecha de factura está en la primera columna (índice 0)
        const textoA = a.cells[0].innerText.trim();
        const textoB = b.cells[0].innerText.trim();
        
        // Función interna para convertir "DD-MM-YYYY" a milisegundos para comparar
        const parsearFecha = (fechaStr) => {
            if (!fechaStr || fechaStr === '-') return 0; // Si no hay fecha, se va al fondo
            const partes = fechaStr.split('-');
            if (partes.length === 3) {
                // Formato: año, mes (base 0), día
                return new Date(partes[2], partes[1] - 1, partes[0]).getTime();
            }
            return 0;
        };

        const valorA = parsearFecha(textoA);
        const valorB = parsearFecha(textoB);

        if (valorA === valorB) return 0;
        
        if (ordenFechaDescendente) {
            return valorA < valorB ? 1 : -1; // Más recientes primero
        } else {
            return valorA > valorB ? 1 : -1; // Más antiguos primero
        }
    });

    // Reinsertamos las filas en el tbody ya ordenadas (JavaScript las mueve, no las duplica)
    filas.forEach(fila => tbody.appendChild(fila));
}


// Variable global para las salidas
let listaSalidasTemporales = [];
function agregarFilaTemporalSalida() {
    const fecha = document.getElementById('sal-fecha').value;
    const idEmp = document.getElementById('sal-sel-empleado').value;
    const empTexto = $("#sal-sel-empleado option:selected").text();
    const area = document.getElementById('sal-area').value;
    
    // 🚨 AQUÍ ESTABA EL ERROR: Declaramos idLote en lugar del antiguo idProd
    const idLote = document.getElementById('sal-sel-producto').value;
    const prodTexto = $("#sal-sel-producto option:selected").html();
    const codigoProd = document.getElementById('sal-codigo').value;
    const cantidad = parseFloat(document.getElementById('sal-cantidad').value);
    const obs = document.getElementById('sal-obs').value;

    if (!fecha || !idEmp || !idLote || isNaN(cantidad) || cantidad <= 0) {
        alert("Faltan datos: Fecha, Empleado, Producto y Cantidad son obligatorios.");
        return;
    }

    // VALIDACIÓN INTELIGENTE: Ahora sí idLote existe y coincide con la búsqueda
    //const loteRef = window.lotesData.find(l => l.id_lote == idLote);
    //if (loteRef && cantidad > loteRef.stock_restante) {
        //alert(`¡Alerta! Stock insuficiente. Solo quedan ${loteRef.stock_restante} unidades disponibles para este registro consolidado.`);
        //return;
    //}

    const loteRef = window.lotesData.find(l => l.id_lote == idLote);
    const tallaProd = loteRef && loteRef.talla ? loteRef.talla : '-'

    // Bloquear los datos de cabecera en el primer item ingresado
    if (listaSalidasTemporales.length === 0) {
        document.querySelectorAll('.alm-input-lock-sal').forEach(input => {
            input.disabled = true;
            input.style.backgroundColor = '#e2e8f0';
        });
        $('#sal-sel-empleado').prop('disabled', true);
    }

    listaSalidasTemporales.push({
        idTemporal: Date.now(),
        fecha: fecha,
        id_empleado: idEmp,
        empleado_nombre: empTexto,
        area: area,
        id_lote: idLote, // Guardamos el ID combinado (ej: "1,4,5")
        producto_nombre: prodTexto,
        codigo: codigoProd,
        talla: tallaProd,
        cantidad: cantidad,
        obs: obs
    });

    // Limpiar para seguir "bipeando" o digitando productos
    $('#sal-sel-producto').val('').trigger('change');
    document.getElementById('sal-cantidad').value = '';
    document.getElementById('sal-obs').value = '';
    $('#sal-sel-producto').select2('open');

    renderizarTablaTemporalesSalida();
}

// ==================================================
// RENDERIZAR TABLA TEMPORAL DE SALIDAS
// ==================================================
function renderizarTablaTemporalesSalida() {
    const tbody = document.getElementById('body-tabla-salidas'); // 🚨 Apunta a la tabla correcta
    tbody.innerHTML = '';

    // 1. Si el usuario ESTÁ DIGITANDO (Temporales)
    if (listaSalidasTemporales.length > 0) {
        listaSalidasTemporales.forEach(item => {
            const obsTexto = item.obs && item.obs.trim() !== '' ? item.obs : '-';
            const fila = `
                <tr style="background-color: #fef2f2;"> <!-- Fondo rojito sutil para temporales -->
                    <td>${item.fecha}</td>
                    <td class="alm-text-red alm-bold">-${item.cantidad}</td>
                    <td><span class="alm-badge alm-badge-outline">${item.codigo}</span></td>
                    <td class="alm-truncate-prod" title="${item.producto_nombre}" style="color: #475569; font-weight: 600;">${item.producto_nombre}</td>
                    <td>${item.empleado_nombre}</td>
                    <td>${item.area}</td>
                    <td style="color: #8b5cf6; font-weight: bold; text-align: center;">${item.talla}</td>
                    <td class="alm-truncate-obs" title="${obsTexto !== '-' ? obsTexto : 'Sin observaciones'}">${obsTexto}</td>
                    <td class="alm-text-center">
                        <button class="alm-icon-btn" style="color: #ef4444;" onclick="eliminarFilaTemporalSalida(${item.idTemporal})" title="Eliminar fila (Temporal)">
                            <i class="fas fa-trash-alt"></i>
                        </button>
                    </td>
                </tr>
            `;
            tbody.insertAdjacentHTML('beforeend', fila);
        });
    } 
    // 2. Si la memoria está VACÍA (Cargamos el HISTÓRICO BD)
    else {
        if (!window.historicoSalidas || window.historicoSalidas.length === 0) {
            tbody.innerHTML = `<tr><td colspan="9" class="alm-text-center" style="color: #94a3b8; padding: 20px;">No hay historial de salidas. Agregue productos a la lista con el botón (+).</td></tr>`;
        } else {
            window.historicoSalidas.forEach(s => {
                const obsTexto = s.obs && s.obs !== '-' ? s.obs : '-';
                const fila = `
                    <tr id="fila-mov-${s.id_mov}" data-cant="${s.cantidad}" data-obs="${s.obs || ''}" data-talla="${s.talla || '-'}" data-fecha="${s.fecha_salida}">
                        <td id="td-fecha-${s.id_mov}">${s.fecha_salida}</td>
                        <td class="alm-text-red alm-bold" id="td-cant-${s.id_mov}">-${s.cantidad}</td>
                        <td><span class="alm-badge alm-badge-outline">${s.codigo}</span></td>
                        <td style="color: #475569; font-weight: 600;">${s.producto}</td>
                        <td>${s.empleado}</td>
                        <td>${s.area}</td>
                        <td id="td-talla-${s.id_mov}" style="color: #8b5cf6; font-weight: bold; text-align: center;">${s.talla ? s.talla : '-'}</td>
                        <td id="td-obs-${s.id_mov}" class="alm-truncate-obs" title="${obsTexto !== '-' ? obsTexto : 'Sin observaciones'}">${obsTexto}</td>
                        <td class="alm-text-center">
                            <div class="alm-action-group" id="btn-normal-${s.id_mov}">
                                <a href="#" class="alm-icon-btn" title="Ver Adjunto"><i class="fas fa-paperclip"></i></a>
                                <button type="button" class="alm-icon-btn" style="color: #3b82f6;" title="Editar Movimiento" onclick="habilitarEdicionInline(${s.id_mov}, 'SALIDA')">
                                    <i class="fas fa-pencil-alt"></i>
                                </button>
                                <button type="button" class="alm-icon-btn" style="color: #ef4444;" title="Eliminar Movimiento" onclick="eliminarMovimientoBd(${s.id_mov})">
                                    <i class="fas fa-trash-alt"></i>
                                </button>
                            </div>
                            
                            <div class="alm-action-group" id="btn-edit-${s.id_mov}" style="display: none; justify-content: center; gap: 8px;">
                                <button type="button" class="alm-icon-btn" style="color: #10b981;" title="Guardar Cambios" onclick="guardarEdicionInline(${s.id_mov}, 'SALIDA')">
                                    <i class="fas fa-save"></i>
                                </button>
                                <button type="button" class="alm-icon-btn" style="color: #64748b;" title="Cancelar" onclick="cancelarEdicionInline(${s.id_mov})">
                                    <i class="fas fa-times"></i>
                                </button>
                            </div>
                        </td>
                    </tr>
                `;
                tbody.insertAdjacentHTML('beforeend', fila);
            });
        }

        // Desbloquear cabeceras cuando se queda vacío
        document.querySelectorAll('.alm-input-lock-sal').forEach(input => {
            input.disabled = false;
            input.style.backgroundColor = '#ffffff';
        });
        $('#sal-sel-empleado').prop('disabled', false);
    }
}

function eliminarFilaTemporalSalida(idTemp) {
    listaSalidasTemporales = listaSalidasTemporales.filter(item => item.idTemporal !== idTemp);
    renderizarTablaTemporalesSalida();
}

function guardarSalidasLote() {
    if (listaSalidasTemporales.length === 0) {
        alert("No hay productos en la lista para despachar.");
        return;
    }

    const confirmacion = confirm(`¿Está seguro de REGISTRAR LA SALIDA de ${listaSalidasTemporales.length} producto(s)?`);
    if (!confirmacion) return;

    const primerItem = listaSalidasTemporales[0];
    const payload = {
        cabecera: {
            fecha: primerItem.fecha,
            id_empleado: primerItem.id_empleado,
            area: primerItem.area
        },
        detalles: listaSalidasTemporales.map(item => ({
            id_lote: item.id_lote,
            cantidad: item.cantidad,
            obs: item.obs
        }))
    };

    const btnGuardar = document.getElementById('btn-guardar-lote-salida');
    btnGuardar.innerHTML = '<i class="fas fa-spinner fa-spin"></i>'; 
    btnGuardar.disabled = true;

    fetch('/almacen/guardar-salida-lote', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
    })
    .then(res => res.json())
    .then(data => {
        if(data.success) {
            alert("¡Salida registrada y stock actualizado exitosamente!");
            listaSalidasTemporales = [];
            renderizarTablaTemporalesSalida();
            
            // Limpiar área
            document.getElementById('sal-area').value = '';
            $('#sal-sel-empleado').val('').trigger('change');
            
            cargarDatosMaestros(); 
            cargarHistorialKardex(1);
        } else {
            alert(data.message);
        }
    })
    .catch(err => {
        console.error("Error:", err);
        alert("Error de conexión al intentar guardar la salida.");
    })
    .finally(() => {
        btnGuardar.innerHTML = '<i class="fas fa-save"></i>';
        btnGuardar.disabled = false;
    });
}


let historialCurrentPage = 1;
let historialCurrentTipo = 'TODO';
let debounceTimerHistorial;

function filtrarHistorial(tipo) {
    historialCurrentTipo = tipo;
    
    // Cambiar clase activa en las pestañas
    document.querySelectorAll('.alm-header-tabs .alm-sub-tab').forEach(btn => btn.classList.remove('active'));
    document.querySelector(`.alm-header-tabs .alm-sub-tab[data-target="${tipo}"]`).classList.add('active');
    
    cargarHistorialKardex(1); // Volver a la página 1 al cambiar de filtro
}

function ejecutarBusquedaHistorial() {
    clearTimeout(debounceTimerHistorial);
    debounceTimerHistorial = setTimeout(() => {
        cargarHistorialKardex(1);
    }, 400); // 400ms de retraso para no saturar el servidor mientras tipea
}

// ==========================================================================
// ⚡ KARDEX - LISTA VIRTUAL
// Todos los movimientos se guardan en memoria (kardexFilas) y solo se dibujan en el DOM las filas
// que caben en pantalla (+ un margen). Así el listado completo se ve igual, pero el navegador
// maneja ~60 filas en vez de miles. Con <= KARDEX_UMBRAL_VIRTUAL filas se dibuja todo como siempre.
// ==========================================================================
const KARDEX_UMBRAL_VIRTUAL = 400;   // a partir de cuántas filas se activa la lista virtual
const KARDEX_BUFFER = 15;            // filas extra dibujadas arriba y abajo de lo visible
let kardexFilas = [];                // TODOS los movimientos (datos, no DOM)
let kardexVirtual = false;
let kardexAltoFila = 48;             // se mide solo con la primera fila dibujada
let kardexVentana = { ini: -1, fin: -1 };
let kardexRaf = 0;

// Con muchas filas se usa 'table-layout: fixed' (clase .alm-kardex-fijo en inicio.css): columnas estables al hacer scroll.
function aplicarLayoutKardex(activo) {
    const tabla = document.getElementById('body-tabla-historico').closest('table');
    if (tabla) tabla.classList.toggle('alm-kardex-fijo', !!activo);
}

function kardexOnScroll() {
    if (!kardexVirtual || kardexRaf) return;
    kardexRaf = requestAnimationFrame(() => { kardexRaf = 0; kardexPintarVentana(false); });
}

function kardexScroller() {
    const sc = document.getElementById('body-tabla-historico').closest('.alm-table-scroll');
    if (sc && !sc._kardexScroll) {
        sc._kardexScroll = true;
        sc.style.overflowAnchor = 'none';
        sc.addEventListener('scroll', kardexOnScroll, { passive: true });
    }
    return sc;
}

// HTML de UNA fila del kardex (es el mismo markup de siempre: las funciones de edición/eliminar no cambian)
function kardexFilaHTML(m) {
            const isEntrada = m.tipo === 'ENTRADA';
            const badgeTipo = isEntrada ? `<span class="alm-badge alm-badge-entrada"><i class="fas fa-arrow-down"></i> ENTRADA</span>` : `<span class="alm-badge alm-badge-salida"><i class="fas fa-arrow-up"></i> SALIDA</span>`;
            const colorCant = isEntrada ? '#16a34a' : '#ef4444';
            const signoCant = isEntrada ? '+' : '-';
            
            // 🚨 Preparamos el texto de la observación para el tooltip
            const obsTexto = m.obs && m.obs !== '-' ? m.obs : '-';

            return `
                <tr id="fila-kardex-${m.id_mov}" 
                    data-tipo="${m.tipo}"
                    data-cant="${m.cantidad}"
                    data-talla="${m.talla || '-'}"
                    data-obs="${m.obs || '-'}"
                    data-fecha="${m.fecha}"
                    data-factura="${m.documento || '-'}"
                    data-fechafac="${m.fecha_factura || '-'}"
                    data-guia="${m.guia || '-'}"
                    data-precio="${m.precio || 0}"> 
                    
                    <td class="alm-bold" id="k-td-fecha-${m.id_mov}">${m.fecha}</td>
                    <td class="alm-text-center">${badgeTipo}</td>
                    <td><span class="alm-badge alm-badge-outline">${m.codigo}</span></td>
                    
                    <!-- 🚨 Aplicamos truncado al Producto -->
                    <td class="alm-truncate-prod" title="${m.producto}" style="color: #475569; font-weight: 600;">${m.producto}</td>
                    
                    <td id="k-td-talla-${m.id_mov}" style="color: #8b5cf6; font-weight: bold; text-align: center;">${m.talla ? m.talla : '-'}</td>
                    <td>${m.unidad}</td>
                    <td>${m.categoria}</td>
                    
                    <td class="alm-text-center alm-bold" id="k-td-cant-${m.id_mov}" style="color: ${colorCant}; font-size:1.1rem;">${signoCant}${m.cantidad}</td>
                    
                    <td class="alm-bold">${m.stock_actual}</td>
                    <td>${m.proveedor}</td>
                    <td style="color: #0369a1; font-weight: 500;">${m.empleado_recupero ? m.empleado_recupero : '-'}</td>
                    <td>${m.empleado}</td>
                    <td>${m.area}</td>
                    <td>${m.cargo}</td>
                    
                    <td id="k-td-factura-${m.id_mov}">${m.documento ? m.documento : '-'}</td>
                    <td id="k-td-fechafac-${m.id_mov}">${m.fecha_factura ? m.fecha_factura : '-'}</td>
                    <td id="k-td-guia-${m.id_mov}">${m.guia ? m.guia : '-'}</td>
                    
                    <!-- 🚨 Aplicamos truncado a la Observación -->
                    <td id="k-td-obs-${m.id_mov}" class="alm-truncate-obs" title="${obsTexto !== '-' ? obsTexto : 'Sin observaciones'}">${obsTexto}</td>
                    
                    <td class="alm-text-center">
                        <div class="alm-action-group" id="k-btn-normal-${m.id_mov}">
                            <a href="#" class="alm-icon-btn" title="Ver Adjunto"><i class="fas fa-paperclip"></i></a>
                            <button type="button" class="alm-icon-btn" style="color: #3b82f6;" title="Editar Movimiento" onclick="habilitarEdicionKardex(${m.id_mov})">
                                <i class="fas fa-pencil-alt"></i>
                            </button>
                            <button type="button" class="alm-icon-btn" style="color: #ef4444;" title="Eliminar Movimiento" onclick="eliminarMovimientoBd(${m.id_mov})">
                                <i class="fas fa-trash-alt"></i>
                            </button>
                        </div>
                        
                        <div class="alm-action-group" id="k-btn-edit-${m.id_mov}" style="display: none; justify-content: center; gap: 8px;">
                            <button type="button" class="alm-icon-btn" style="color: #10b981;" title="Guardar Cambios" onclick="guardarEdicionKardex(${m.id_mov})">
                                <i class="fas fa-save"></i>
                            </button>
                            <button type="button" class="alm-icon-btn" style="color: #64748b;" title="Cancelar" onclick="cargarHistorialKardex()">
                                <i class="fas fa-times"></i>
                            </button>
                        </div>
                    </td>
                </tr>
            `;
}

// Texto de cada columna (solo se usa para ordenar cuando la lista es virtual)
function kardexTextoCelda(m, col) {
    const isEntrada = m.tipo === 'ENTRADA';
    switch (col) {
        case 0:  return String(m.fecha);
        case 1:  return String(m.tipo);
        case 2:  return String(m.codigo);
        case 3:  return String(m.producto);
        case 4:  return String(m.talla ? m.talla : '-');
        case 5:  return String(m.unidad);
        case 6:  return String(m.categoria);
        case 7:  return (isEntrada ? '+' : '-') + m.cantidad;
        case 8:  return String(m.stock_actual);
        case 9:  return String(m.proveedor);
        case 10: return String(m.empleado_recupero ? m.empleado_recupero : '-');
        case 11: return String(m.empleado);
        case 12: return String(m.area);
        case 13: return String(m.cargo);
        case 14: return String(m.documento ? m.documento : '-');
        case 15: return String(m.fecha_factura ? m.fecha_factura : '-');
        case 16: return String(m.guia ? m.guia : '-');
        case 17: return String(m.obs && m.obs !== '-' ? m.obs : '-');
        default: return '';
    }
}

// Dibuja solo la ventana de filas visible, con dos filas "espaciadoras" que mantienen el alto total del scroll
function kardexPintarVentana(forzar, yaMedido) {
    const tbody = document.getElementById('body-tabla-historico');
    const sc = kardexScroller();
    if (!tbody || !sc) return;
    const total = kardexFilas.length;
    const cab = tbody.closest('table').tHead;
    const altoCab = cab ? cab.offsetHeight : 0;
    const altoVista = sc.clientHeight || 700;
    const v0 = Math.max(0, Math.floor((sc.scrollTop - altoCab) / kardexAltoFila));
    const v1 = Math.min(total, v0 + Math.ceil(altoVista / kardexAltoFila) + 1);
    const w = kardexVentana;

    if (!forzar && w.ini >= 0) {
        const faltaArriba = v0 < w.ini + 2 && w.ini > 0;
        const faltaAbajo = v1 > w.fin - 2 && w.fin < total;
        if (!faltaArriba && !faltaAbajo) return;                         // lo visible ya está dibujado
        const activo = document.activeElement;                           // no redibujar mientras se escribe en una fila en edición
        if (activo && activo.tagName === 'INPUT' && tbody.contains(activo)) return;
    }

    const ini = Math.max(0, v0 - KARDEX_BUFFER);
    const fin = Math.min(total, v1 + KARDEX_BUFFER);
    kardexVentana = { ini, fin };

    const espaciador = (n) => n > 0
        ? `<tr class="kardex-espaciador" aria-hidden="true"><td colspan="19" style="height:${n * kardexAltoFila}px"></td></tr>`
        : '';
    let html = espaciador(ini);
    for (let i = ini; i < fin; i++) html += kardexFilaHTML(kardexFilas[i]);
    html += espaciador(total - fin);
    tbody.innerHTML = html;

    // Medir el alto real de una fila (la primera vez) y reajustar los espaciadores si hace falta
    if (!yaMedido) {
        const f = tbody.querySelector('tr[id^="fila-kardex-"]');
        const h = f ? f.getBoundingClientRect().height : 0;
        if (h > 0 && Math.abs(h - kardexAltoFila) >= 0.5) {
            kardexAltoFila = h;
            kardexPintarVentana(true, true);
        }
    }
}

function cargarHistorialKardex() {
    const tbody = document.getElementById('body-tabla-historico');
    const search = document.getElementById('filtro-hist-texto').value;
    
    // 1. CAPTURAMOS LAS FECHAS DEL HTML
    const fechaInicio = document.getElementById('filtro-hist-inicio').value;
    const fechaFin = document.getElementById('filtro-hist-fin').value;
    
    tbody.innerHTML = `<tr><td colspan="19" class="alm-text-center" style="padding: 30px;"><i class="fas fa-spinner fa-spin fa-lg"></i> Cargando todos los movimientos...</td></tr>`;
    kardexFilas = [];          // ⚡ se limpia el estado de la lista virtual hasta que lleguen los datos nuevos
    kardexVirtual = false;

    // 2. CONSTRUIMOS LA URL (Sin page ni limit)
    let url = `/almacen/api/historico-kardex?tipo=${historialCurrentTipo}&search=${encodeURIComponent(search)}`;
    
    if (fechaInicio) url += `&fecha_inicio=${fechaInicio}`;
    if (fechaFin) url += `&fecha_fin=${fechaFin}`;
    
    // Deshabilitamos el caché en los headers
    fetch(url, {
        method: 'GET',
        headers: {
            'Cache-Control': 'no-cache, no-store, must-revalidate',
            'Pragma': 'no-cache',
            'Expires': '0'
        },
        cache: 'no-store'
    })
    .then(res => res.json())
    .then(response => {
        if(!response.success) throw new Error(response.error);
        
        tbody.innerHTML = '';
        
        if(response.data.length === 0) {
            tbody.innerHTML = `<tr><td colspan="19" class="alm-text-center" style="color: #94a3b8; padding: 30px;">No se encontraron movimientos.</td></tr>`;
            return;
        }

        // ⚡ ANTES: se creaba el <tr> de TODAS las filas en el DOM (miles de filas = navegador congelado).
        //    AHORA: todos los movimientos quedan en memoria y solo se dibujan las filas que se ven en pantalla
        //    (lista virtual). El usuario sigue viendo TODO el listado en una sola lista, con su scroll normal.
        kardexFilas = response.data;
        kardexVirtual = kardexFilas.length > KARDEX_UMBRAL_VIRTUAL;
        aplicarLayoutKardex(kardexVirtual);
        if (kardexVirtual) {
            kardexScroller().scrollTop = 0;
            kardexVentana = { ini: -1, fin: -1 };
            kardexPintarVentana(true);
        } else {
            tbody.innerHTML = kardexFilas.map(kardexFilaHTML).join('');   // pocas filas: se dibujan todas como antes
        }
    })
    .catch(err => {
        console.error("Error cargando historial:", err);
        tbody.innerHTML = `<tr><td colspan="19" class="alm-text-center" style="color: #ef4444; padding: 20px;">Error al cargar los datos.</td></tr>`;
    });
}

function habilitarEdicionKardex(idMov) {
    const fila = document.getElementById(`fila-kardex-${idMov}`);
    const tipo = fila.getAttribute('data-tipo');

    // Extraer datos comunes
    const cant = fila.getAttribute('data-cant');
    const obs = fila.getAttribute('data-obs') === '-' ? '' : fila.getAttribute('data-obs');
    const talla = fila.getAttribute('data-talla') === '-' ? '' : fila.getAttribute('data-talla');
    
    // Limpiamos la fecha principal (ingreso o salida)
    const fecha = (fila.getAttribute('data-fecha') || '').split(' ')[0];
    const fechaFormat = formatearFechaParaInput(fecha);

    // Convertir celdas comunes a Inputs
    document.getElementById(`k-td-cant-${idMov}`).innerHTML = `<input type="number" id="k-edit-cant-${idMov}" value="${cant}" class="alm-input" style="width: 70px; text-align: center; padding: 4px;" step="0.01">`;
    document.getElementById(`k-td-talla-${idMov}`).innerHTML = `<input type="text" id="k-edit-talla-${idMov}" value="${talla}" class="alm-input" style="width: 50px; text-align: center; padding: 4px;">`;
    document.getElementById(`k-td-obs-${idMov}`).innerHTML = `<input type="text" id="k-edit-obs-${idMov}" value="${obs}" class="alm-input" style="width: 100px; padding: 4px;">`;
    document.getElementById(`k-td-fecha-${idMov}`).innerHTML = `<input type="date" id="k-edit-fecha-${idMov}" value="${fechaFormat || fecha}" class="alm-input" style="width: 110px; padding: 2px;" onblur="this.value = this.value">`;

    // Si es entrada, también abrimos los datos de la factura
    if (tipo === 'ENTRADA') {
        const fac = fila.getAttribute('data-factura') === '-' ? '' : fila.getAttribute('data-factura');
        const guia = fila.getAttribute('data-guia') === '-' ? '' : fila.getAttribute('data-guia');
        const fechafac = (fila.getAttribute('data-fechafac') || '').split(' ')[0];
        const fechafacFormat = formatearFechaParaInput(fechafac);

        document.getElementById(`k-td-factura-${idMov}`).innerHTML = `<input type="text" id="k-edit-factura-${idMov}" value="${fac}" class="alm-input" style="width: 80px; padding: 4px;">`;
        document.getElementById(`k-td-fechafac-${idMov}`).innerHTML = `<input type="date" id="k-edit-fechafac-${idMov}" value="${fechafacFormat || fechafac}" class="alm-input" style="width: 110px; padding: 2px;" onblur="this.value = this.value">`;
        document.getElementById(`k-td-guia-${idMov}`).innerHTML = `<input type="text" id="k-edit-guia-${idMov}" value="${guia}" class="alm-input" style="width: 80px; padding: 4px;">`;
    }

    // Intercambiar botones
    document.getElementById(`k-btn-normal-${idMov}`).style.display = 'none';
    document.getElementById(`k-btn-edit-${idMov}`).style.display = 'flex';
}

function guardarEdicionKardex(idMov) {
    const fila = document.getElementById(`fila-kardex-${idMov}`);
    const tipo = fila.getAttribute('data-tipo');
    const inputCant = document.getElementById(`k-edit-cant-${idMov}`);

    if (!inputCant || parseFloat(inputCant.value) <= 0) {
        alert("La cantidad debe ser mayor a 0");
        return;
    }

    // Armar el paquete base
    const payload = {
        id_mov: idMov,
        tipo: tipo,
        cantidad: parseFloat(inputCant.value),
        obs: document.getElementById(`k-edit-obs-${idMov}`).value.trim(),
        talla: document.getElementById(`k-edit-talla-${idMov}`).value.trim().toUpperCase()
    };

    const fechaIngresada = document.getElementById(`k-edit-fecha-${idMov}`).value;

    // Agregar datos específicos según el tipo
    if (tipo === 'ENTRADA') {
        payload.precio = parseFloat(fila.getAttribute('data-precio')) || 0; 
        payload.fecha_ing = fechaIngresada;
        payload.factura = document.getElementById(`k-edit-factura-${idMov}`).value.trim().toUpperCase();
        payload.fecha_fac = document.getElementById(`k-edit-fechafac-${idMov}`).value;
        payload.guia = document.getElementById(`k-edit-guia-${idMov}`).value.trim().toUpperCase();
    } else {
        payload.fecha_salida = fechaIngresada;
    }

    document.getElementById(`k-btn-edit-${idMov}`).innerHTML = '<i class="fas fa-spinner fa-spin" style="color: #3b82f6;"></i>';

    // Enviar al Backend
    fetch('/almacen/editar-movimiento', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
    })
    .then(res => res.json())
    .then(data => {
        if (data.success) {
            cargarDatosMaestros(); 
            cargarHistorialKardex(); // 🚨 Corregido: Sin variable de paginación
        } else {
            alert("Error al guardar: " + data.message);
            cargarHistorialKardex(); // 🚨 Corregido: Sin variable de paginación
        }
    })
    .catch(error => {
        console.error("Error:", error);
        alert("Error de red al guardar.");
        cargarHistorialKardex(); // 🚨 Corregido: Sin variable de paginación
    });
}
// Variables globales para guardar el estado del ordenamiento
let kardexSortCol = -1;
let kardexSortAsc = true;

function ordenarTablaKardex(colIndex, tipoDato) {
    const tbody = document.getElementById('body-tabla-historico');
    // ⚡ Lista virtual: se ordenan los DATOS en memoria; si no, las filas del DOM como siempre
    const filas = kardexVirtual ? kardexFilas.slice() : Array.from(tbody.querySelectorAll('tr'));
    
    // Evitar errores si la tabla dice "Cargando..." o "No hay movimientos"
    if (filas.length === 0 || (!kardexVirtual && filas.length === 1 && filas[0].cells.length === 1)) return;

    // Determinar dirección del orden
    if (kardexSortCol === colIndex) {
        kardexSortAsc = !kardexSortAsc; // Invertir si es la misma columna
    } else {
        kardexSortAsc = true; // Empezar ascendente si es nueva columna
        kardexSortCol = colIndex;
    }

    // Actualizar TODOS los triangulitos de la cabecera
    const iconos = document.querySelectorAll('.kardex-sort-icon');
    iconos.forEach((icono, index) => {
        if (index === colIndex) {
            // Activar el icono de la columna clickeada
            icono.className = kardexSortAsc ? 'fas fa-caret-down kardex-sort-icon' : 'fas fa-caret-up kardex-sort-icon';
            icono.style.color = '#0ea5e9'; 
        } else {
            // Apagar los demás
            icono.className = 'fas fa-sort kardex-sort-icon';
            icono.style.color = '#94a3b8';
        }
    });

    // Ordenar mágicamente
    // ⚡ ANTES: innerText dentro del sort (miles de reflows). AHORA: el texto de cada fila se lee una sola vez.
    const textosCelda = new Map();
    filas.forEach(f => textosCelda.set(f, kardexVirtual ? kardexTextoCelda(f, colIndex) : f.cells[colIndex].textContent.trim()));

    filas.sort((a, b) => {
        let valA = textosCelda.get(a);
        let valB = textosCelda.get(b);

        if (tipoDato === 'fecha') {
            const parsearFecha = (str) => {
                if (!str || str === '-') return 0;
                // Si la fecha tiene hora "14-03-2026 15:30", la separamos
                const partes = str.split(' ')[0].split('-');
                if (partes.length === 3) return new Date(partes[2], partes[1] - 1, partes[0]).getTime();
                return 0;
            };
            valA = parsearFecha(valA);
            valB = parsearFecha(valB);
            
        } else if (tipoDato === 'numero') {
            // Limpia todo menos números, puntos y el signo negativo real
            valA = parseFloat(valA.replace(/[^+0-9.-]+/g, "")) || 0;
            valB = parseFloat(valB.replace(/[^+0-9.-]+/g, "")) || 0;
            
        } else {
            // Texto por defecto
            valA = valA.toLowerCase();
            valB = valB.toLowerCase();
        }

        // Comparación final
        if (valA === valB) return 0;
        let comparacion = valA > valB ? 1 : -1;
        
        return kardexSortAsc ? comparacion : -comparacion;
    });

    // Reinyectar las filas ordenadas al instante
    if (kardexVirtual) {
        kardexFilas = filas;
        kardexScroller().scrollTop = 0;
        kardexVentana = { ini: -1, fin: -1 };
        kardexPintarVentana(true);
    } else {
        filas.forEach(fila => tbody.appendChild(fila));
    }
}

function eliminarMovimientoBd(idMovimiento) {
    const confirmar = confirm("¿Está seguro de ELIMINAR definitivamente este registro?\n\nEl stock regresará a su estado anterior. Esta acción borrará la información de la base de datos permanentemente.");
    
    if (!confirmar) return;

    fetch('/almacen/eliminar-movimiento', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ id_mov: idMovimiento })
    })
    .then(res => res.json())
    .then(data => {
        if (data.success) {
            alert(data.message);
            cargarHistorialKardex(historialCurrentPage); // Recarga la tabla en la misma página
            cargarDatosMaestros(); // Actualiza el stock global de la SPA
        } else {
            alert("Error: " + data.message);
        }
    })
    .catch(err => {
        console.error("Error eliminando:", err);
        alert("Ocurrió un error de conexión al intentar eliminar el registro.");
    });
}

function actualizarPaginacionUI(pagData) {
    historialCurrentPage = pagData.current_page;
    
    // Textos informativos
    const inicioRec = (pagData.current_page - 1) * pagData.per_page + 1;
    const finRec = Math.min(pagData.current_page * pagData.per_page, pagData.total_records);
    document.getElementById('hist-pag-info').innerText = pagData.total_records > 0 
        ? `Mostrando ${inicioRec} a ${finRec} de ${pagData.total_records} registros`
        : `Mostrando 0 registros`;

    // Botones
    const divControles = document.getElementById('hist-pag-controles');
    divControles.innerHTML = '';

    if (pagData.total_pages <= 1) return;

    // Botón Anterior
    divControles.insertAdjacentHTML('beforeend', `<button class="alm-btn-page" ${pagData.current_page === 1 ? 'disabled' : ''} onclick="cargarHistorialKardex(${pagData.current_page - 1})"><i class="fas fa-chevron-left"></i></button>`);

    // Lógica simple para mostrar números (En un sistema masivo se usa "1 ... 4 5 6 ... 10", pero esto cubre la funcionalidad base)
    let startPage = Math.max(1, pagData.current_page - 2);
    let endPage = Math.min(pagData.total_pages, pagData.current_page + 2);

    for (let i = startPage; i <= endPage; i++) {
        const activeClass = i === pagData.current_page ? 'active' : '';
        divControles.insertAdjacentHTML('beforeend', `<button class="alm-btn-page ${activeClass}" onclick="cargarHistorialKardex(${i})">${i}</button>`);
    }

    // Botón Siguiente
    divControles.insertAdjacentHTML('beforeend', `<button class="alm-btn-page" ${pagData.current_page === pagData.total_pages ? 'disabled' : ''} onclick="cargarHistorialKardex(${pagData.current_page + 1})"><i class="fas fa-chevron-right"></i></button>`);
}


function exportarExcelKardex() {
    // 1. Capturamos los mismos filtros que el usuario ve en pantalla
    const search = document.getElementById('filtro-hist-texto').value;
    const fechaInicio = document.getElementById('filtro-hist-inicio').value;
    const fechaFin = document.getElementById('filtro-hist-fin').value;
    const tipo = historialCurrentTipo; // Variable global que ya tienes
    
    // 2. Construimos la URL de descarga
    let url = `/almacen/api/exportar-excel-kardex?tipo=${tipo}&search=${encodeURIComponent(search)}`;
    
    if (fechaInicio) url += `&fecha_inicio=${fechaInicio}`;
    if (fechaFin) url += `&fecha_fin=${fechaFin}`;
    
    // 3. Redirigimos al usuario (esto fuerza la descarga del archivo)
    window.open(url, '_blank');
}


/* =========================================
       REVALIDACION DE LECTURAS
    ========================================= */

function switchTabPro(event, tabId) {
    // Quitamos la clase 'active' de todos los botones y contenidos
    document.querySelectorAll('.tab-btn-clean').forEach(btn => btn.classList.remove('active'));
    document.querySelectorAll('.tab-content-clean').forEach(tab => tab.classList.remove('active'));
    
    // Agregamos la clase 'active' al botón clicado y a su contenedor correspondiente
    event.currentTarget.classList.add('active');
    document.getElementById(tabId).classList.add('active');
}

document.addEventListener("DOMContentLoaded", () => {
    const csvInput = document.getElementById('csv-upload');
    const fileNameDisplay = document.querySelector('.file-name-clean');
    const previewBody = document.getElementById('preview-tbody');
    const btnSubirData = document.getElementById('btn-accion-matriz'); // Capturamos el botón de subir

    // ==========================================
    // 1. PREVISUALIZAR EL CSV AL SELECCIONARLO
    // ==========================================
    csvInput.addEventListener('change', function(e) {
        const file = e.target.files[0];

        if (!file) {
            fileNameDisplay.textContent = 'Ningún archivo seleccionado...';
            fileNameDisplay.style.color = '';
            // CAMBIO: colspan="12"
            previewBody.innerHTML = '<tr><td colspan="12" class="text-center text-muted py-20"><i class="fas fa-file-csv" style="font-size: 2rem; color: #ccc; margin-bottom: 10px; display:block;"></i>La data del CSV aparecerá aquí antes de subir.</td></tr>';
            return;
        }

        // Mostrar nombre del archivo con estilo de éxito
        fileNameDisplay.textContent = file.name;
        fileNameDisplay.style.color = 'var(--c-blue)';
        fileNameDisplay.style.fontWeight = '600';

        const reader = new FileReader();
        
        reader.onload = function(event) {
            const text = event.target.result;
            // Detectar delimitador: Algunos Excel guardan CSV con ';' en lugar de ','
            const delimiter = text.indexOf(';') !== -1 ? ';' : ',';
            
            // Separar por saltos de línea y eliminar líneas vacías (también las de puros ";" o "," que deja Excel)
            const todas = text.split(/\r?\n/).filter(row => row.replace(/[;,\t"\s]/g, '') !== '');
            // La cabecera puede no estar en la 1ra fila: se empieza desde la fila que trae CLICODFAC
            const iCabecera = todas.findIndex(row => row.toUpperCase().includes('CLICODFAC'));
            const rows = iCabecera > 0 ? todas.slice(iCabecera) : todas;
            
            if (rows.length <= 1) {
                // CAMBIO: colspan="12"
                previewBody.innerHTML = '<tr><td colspan="12" class="text-center text-danger py-20 fw-600">El archivo CSV está vacío o no contiene registros válidos.</td></tr>';
                return;
            }

            previewBody.innerHTML = ''; // Limpiar estado inicial

            // Límite visual de 50 filas para no colgar el DOM
            const limit = Math.min(rows.length, 51); 

            // Empezamos desde i=1 para omitir la fila de cabeceras del CSV
            for (let i = 1; i < limit; i++) {
                // Separar celdas respetando comillas si existieran
                const cols = rows[i].split(new RegExp(`${delimiter}(?=(?:(?:[^"]*"){2})*[^"]*$)`));
                
                let tr = document.createElement('tr');
                
                // CAMBIO CLAVE AQUÍ: Iterar sobre las 12 columnas requeridas (antes era 9)
                for (let j = 0; j < 12; j++) {
                    let td = document.createElement('td');
                    let cellData = cols[j] ? cols[j].trim().replace(/^"|"$/g, '') : '-';
                    td.textContent = cellData || '-';
                    tr.appendChild(td);
                }
                previewBody.appendChild(tr);
            }

            // Si hay más de 50 registros, mostrar un aviso
            if (rows.length > 51) {
                let infoRow = document.createElement('tr');
                // CAMBIO: colspan="12"
                infoRow.innerHTML = `<td colspan="12" class="text-center py-10 text-muted" style="background: var(--c-gray-bg); font-weight: 600;">
                    Mostrando previsualización de 50 filas (Total de registros a subir: ${rows.length - 1})
                </td>`;
                previewBody.appendChild(infoRow);
            }
        };

        reader.onerror = function() {
            // CAMBIO: colspan="12"
            previewBody.innerHTML = '<tr><td colspan="12" class="text-center text-danger py-20 fw-600">Error al leer el archivo. Verifique el formato.</td></tr>';
        };

        // Leer el archivo como texto UTF-8
        reader.readAsText(file, 'UTF-8');
    });

    // ==========================================
    // 2. ENVIAR EL CSV AL BACKEND AL HACER CLIC
    // ==========================================
    if (btnSubirData) {
        btnSubirData.addEventListener('click', async () => {
            const file = csvInput.files[0];
            
            if (!file) {
                alert("Por favor, seleccione un archivo CSV primero.");
                return;
            }

            // Cambiar estado del botón para evitar múltiples clics
            const originalText = btnSubirData.innerHTML;
            btnSubirData.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Procesando...';
            btnSubirData.disabled = true;

            try {
                // Si el archivo trae registros que ya existen, el servidor no guarda nada y
                // pide decidir: reemplazar los pendientes, omitirlos o cancelar.
                let modo = '';
                let response, result;
                while (true) {
                    const formData = new FormData();
                    formData.append('archivo_csv', file);
                    if (modo) formData.append('modo', modo);

                    response = await fetch('/subir_matriz_csv', {
                        method: 'POST',
                        body: formData
                    });
                    result = await response.json();

                    if (!result.requiere_decision || modo) break;
                    modo = await preguntarDuplicadosMatriz(result);   // 'reemplazar' | 'omitir' | null
                    if (!modo) return;                                // canceló: no se sube nada
                }

                if (response.ok) {
                    // Éxito: Mostrar alerta, cerrar modal y limpiar el input
                    alert(result.mensaje); 
                    document.getElementById('modal-gestion').style.display = 'none';
                    
                    // Limpiar el estado del modal de subida
                    csvInput.value = ''; 
                    cargarLecturasGestion(1);
                    fileNameDisplay.textContent = 'Ningún archivo seleccionado...';
                    fileNameDisplay.style.color = '';
                    // CAMBIO: colspan="12"
                    previewBody.innerHTML = '<tr><td colspan="12" class="text-center text-muted py-20"><i class="fas fa-file-csv" style="font-size: 2rem; color: #ccc; margin-bottom: 10px; display:block;"></i>La data del CSV aparecerá aquí antes de subir.</td></tr>';
                    

                    // Operarios que no se pudieron enlazar: confirmarlos con un clic (sin volver a subir)
                    if (result.pendientes_por_confirmar && result.pendientes_por_confirmar.length) {
                        abrirPanelOperadoresSinEnlazar(result.pendientes_por_confirmar);
                    }
                } else {
                    // Error del servidor
                    alert("Error: " + result.error);
                }
            } catch (error) {
                console.error("Error en la petición:", error);
                alert("Ocurrió un error de conexión al intentar subir el archivo.");
            } finally {
                // Restaurar el botón
                btnSubirData.innerHTML = originalText;
                btnSubirData.disabled = false;
            }
        });
    }
});

// ==========================================
// REGISTROS QUE YA EXISTEN: ¿REEMPLAZAR U OMITIR?
// (se abre al subir un CSV con suministros que ya están en el mismo periodo)
// ==========================================
function preguntarDuplicadosMatriz(info) {
    return new Promise(resolve => {
        const anterior = document.getElementById('panel-duplicados-matriz');
        if (anterior) anterior.remove();

        const n = v => Number(v) || 0;
        const periodos = (info.periodos || []).map(escaparHtmlMatriz).join(', ') || '-';
        const textoOmitir = n(info.nuevos)
            ? `Omitir y subir solo los ${n(info.nuevos)} nuevos`
            : 'Omitir (no hay registros nuevos)';

        const overlay = document.createElement('div');
        overlay.id = 'panel-duplicados-matriz';
        overlay.className = 'modal-overlay-clean';
        overlay.style.display = 'flex';
        overlay.style.zIndex = '10060';
        overlay.innerHTML = `
            <div class="modal-dialog-clean" style="max-width:640px; width:95%;">
                <div class="modal-header-clean">
                    <h3>Registros que ya existen</h3>
                </div>
                <p style="margin:0 0 12px;">
                    <b>${n(info.existentes)}</b> de los ${n(info.total_archivo)} registros de este archivo
                    ya están en el sistema para el periodo <b>${periodos}</b>. ¿Qué deseas hacer?
                </p>
                <table class="table-pro" style="width:100%; margin-bottom:12px;">
                    <tbody>
                        <tr><td>Registros nuevos</td>
                            <td style="text-align:right; font-weight:600;">${n(info.nuevos)}</td></tr>
                        <tr><td>Ya existen y siguen pendientes (se pueden reemplazar)</td>
                            <td style="text-align:right; font-weight:600;">${n(info.reemplazables)}</td></tr>
                        <tr><td>Ya existen y están en el celular o validados (no se tocan)</td>
                            <td style="text-align:right; font-weight:600;">${n(info.protegidos)}</td></tr>
                    </tbody>
                </table>
                <div class="modal-footer-clean" style="flex-wrap:wrap; gap:8px;">
                    <button class="btn-clean-ghost" type="button" data-modo="">Cancelar</button>
                    <button class="btn-clean-ghost" type="button" data-modo="omitir">${textoOmitir}</button>
                    <button class="btn-clean-primary" type="button" data-modo="reemplazar"
                            ${n(info.reemplazables) ? '' : 'disabled title="Ninguno sigue pendiente"'}>
                        Reemplazar ${n(info.reemplazables)} y subir los nuevos
                    </button>
                </div>
            </div>`;
        document.body.appendChild(overlay);

        overlay.querySelectorAll('[data-modo]').forEach(boton => boton.addEventListener('click', () => {
            overlay.remove();
            resolve(boton.dataset.modo || null);
        }));
    });
}

// ==========================================
// OPERARIOS DEL CSV SIN EMPLEADO: CONFIRMAR CON UN CLIC
// (se abre solo al subir la matriz si alguno no se pudo enlazar, o con el
//  botón "Operarios sin asignar". No hace falta volver a subir el CSV.)
// ==========================================
function escaparHtmlMatriz(texto) {
    return String(texto ?? '').replace(/[&<>"']/g, c => ({
        '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
    }[c]));
}

async function revisarOperadoresSinEnlazar() {
    try {
        const response = await fetch('/api/matriz/operadores_sin_enlazar');
        const data = await response.json();
        if (!response.ok || !data.success) {
            alert(data.message || data.error || 'No se pudo consultar los operarios sin asignar.');
            return;
        }
        if (!data.operadores.length) {
            alert('✅ Todas las órdenes pendientes tienen un operario asignado.');
            return;
        }
        abrirPanelOperadoresSinEnlazar(data.operadores);
    } catch (error) {
        console.error('Error consultando operarios sin asignar:', error);
        alert('Ocurrió un error de conexión al consultar los operarios sin asignar.');
    }
}

function abrirPanelOperadoresSinEnlazar(operadores) {
    const anterior = document.getElementById('panel-operadores-sin-enlazar');
    if (anterior) anterior.remove();

    const filas = operadores.map((op, i) => {
        const opciones = (op.sugerencias || []).map(s => `
            <option value="${s.id_empleado}">
                ${escaparHtmlMatriz(s.nombre)} (${s.puntaje}%)${s.activo ? '' : ' · CESADO'}
            </option>`).join('');
        const ayuda = (op.sugerencias || []).length ? '' :
            `<small style="display:block; margin-top:4px; color:#94a3b8;">
                Sin parecidos: registra al empleado (o corrige su nombre) y vuelve a revisar.
             </small>`;
        return `
            <tr>
                <td style="padding:8px; font-weight:600;">${escaparHtmlMatriz(op.operador)}</td>
                <td style="padding:8px; text-align:center;">${op.ordenes}</td>
                <td style="padding:8px; min-width:260px;">
                    <select class="control-pro" data-idx="${i}" style="width:100%;">
                        <option value="">— Elegir empleado (o dejar sin asignar) —</option>
                        ${opciones}
                    </select>
                    ${ayuda}
                </td>
            </tr>`;
    }).join('');

    const overlay = document.createElement('div');
    overlay.id = 'panel-operadores-sin-enlazar';
    overlay.className = 'modal-overlay-clean';
    overlay.style.display = 'flex';
    overlay.style.zIndex = '10050';
    overlay.innerHTML = `
        <div class="modal-dialog-clean" style="max-width:820px; width:95%;">
            <button class="btn-close-clean" type="button" data-cerrar><i class="fas fa-times"></i></button>
            <div class="modal-header-clean">
                <h3>Operarios sin asignar</h3>
            </div>
            <p style="margin:0 0 12px; color:#64748b;">
                Estos nombres del CSV no coinciden con ningún empleado. Elige a quién corresponde cada uno:
                sus órdenes se le asignan al instante y, desde la próxima carga, ese nombre se enlaza solo.
            </p>
            <div class="table-scroll-clean" style="max-height:360px;">
                <table class="table-pro table-preview" style="width:100%;">
                    <thead>
                        <tr>
                            <th>Nombre en el CSV</th>
                            <th style="text-align:center;">Órdenes</th>
                            <th>Empleado</th>
                        </tr>
                    </thead>
                    <tbody>${filas}</tbody>
                </table>
            </div>
            <div class="modal-footer-clean">
                <button class="btn-clean-ghost" type="button" data-cerrar>Revisar después</button>
                <button class="btn-clean-primary" type="button" id="btn-confirmar-operadores">
                    <i class="fas fa-check"></i> Confirmar
                </button>
            </div>
        </div>`;
    document.body.appendChild(overlay);

    overlay.querySelectorAll('[data-cerrar]').forEach(b => b.addEventListener('click', () => overlay.remove()));

    const btnConfirmar = overlay.querySelector('#btn-confirmar-operadores');
    btnConfirmar.addEventListener('click', async () => {
        const asignaciones = [...overlay.querySelectorAll('select[data-idx]')]
            .filter(sel => sel.value)
            .map(sel => ({
                operador: operadores[Number(sel.dataset.idx)].operador,
                id_empleado: Number(sel.value)
            }));

        if (!asignaciones.length) {
            overlay.remove();
            return;
        }

        const textoOriginal = btnConfirmar.innerHTML;
        btnConfirmar.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Guardando...';
        btnConfirmar.disabled = true;

        try {
            const response = await fetch('/api/matriz/confirmar_operadores', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ asignaciones })
            });
            const data = await response.json();
            if (response.ok && data.success) {
                alert(data.mensaje);
                overlay.remove();
                if (typeof cargarLecturasGestion === 'function') cargarLecturasGestion(1);
            } else {
                alert('Error: ' + (data.error || data.message || 'No se pudo confirmar.'));
            }
        } catch (error) {
            console.error('Error confirmando operarios:', error);
            alert('Ocurrió un error de conexión al confirmar los operarios.');
        } finally {
            btnConfirmar.innerHTML = textoOriginal;
            btnConfirmar.disabled = false;
        }
    });
}

// Variable global
let paginaActualGestion = 1;

// ==========================================
// 1. CARGAR LISTA DINÁMICA DE OPERARIOS
// ==========================================
async function cargarOperariosDatalist() {
    try {
        const response = await fetch('/obtener_operarios_matriz');
        const data = await response.json();
        
        if (data.success) {
            const datalist = document.getElementById('lista-operarios-gestion');
            datalist.innerHTML = '<option value="TODOS"></option>'; // Opción base
            
            data.operarios.forEach(op => {
                const option = document.createElement('option');
                option.value = op;
                datalist.appendChild(option);
            });
        }
    } catch (error) {
        console.error("Error al cargar la lista de operarios:", error);
    }
}

// ==========================================
// 2. CARGAR TABLA CON FILTROS (MODAL DE GESTIÓN)
// ==========================================
async function cargarLecturasGestion(page = 1) {
    paginaActualGestion = page;
    const operadorInput = document.getElementById('filtro-operario-gestion').value;
    const fechaInput = document.getElementById('filtro-fecha-gestion').value; 
    
    const tbody = document.getElementById('tbody-gestion-lecturas');
    const paginationContainer = document.querySelector('.pagination-pro');

    // CAMBIO: colspan="8"
    tbody.innerHTML = '<tr><td colspan="8" class="text-center py-20"><i class="fas fa-spinner fa-spin text-blue"></i> Cargando datos...</td></tr>';

    try {
        // Volvemos a la URL original, SIN el parámetro de estado
        const response = await fetch(`/obtener_lecturas?page=${page}&operador=${encodeURIComponent(operadorInput)}&fecha=${encodeURIComponent(fechaInput)}`);
        const data = await response.json();

        tbody.innerHTML = '';

        if (data.lecturas.length === 0) {
            // CAMBIO: colspan="8"
            tbody.innerHTML = '<tr><td colspan="8" class="text-center text-muted py-20">No se encontraron registros para esta fecha/operario.</td></tr>';
            paginationContainer.style.display = 'none';
            return;
        }

        // Pintar filas sin la columna acción
        data.lecturas.forEach(lec => {
            let statusDot = lec.estado === 'PENDIENTE' ? 'dot-warning' : 'bg-green';
            const tr = document.createElement('tr');
            
            // CAMBIO: Agregados los campos ciclo, carga y periodo
            tr.innerHTML = `
                <td><span class="badge-code">${lec.clicodfac}</span></td>
                <td class="text-muted">${lec.ciclo || '-'}</td>
                <td class="text-muted">${lec.carga || '-'}</td>
                <td class="fw-600">${lec.periodo || '-'}</td>
                <td>${lec.medcodygo}</td>
                <td class="fw-600">${lec.lectura}</td>
                <td>${lec.feclec}</td>
                <td><span class="status-dot ${statusDot}"></span> ${lec.estado}</td>
            `;
            tbody.appendChild(tr);
        });

        // Pintar paginación
        paginationContainer.style.display = 'flex';
        let startRecord = ((data.current_page - 1) * data.per_page) + 1;
        let endRecord = Math.min(data.current_page * data.per_page, data.total);
        
        let paginationHTML = `
            <span class="text-sm text-muted">Mostrando <span class="fw-600 text-dark">${startRecord}</span> a <span class="fw-600 text-dark">${endRecord}</span> de <span class="fw-600 text-dark">${data.total}</span></span>
            <div class="pagination-buttons">
                <button class="btn-page" ${data.current_page === 1 ? 'disabled' : ''} onclick="cargarLecturasGestion(${data.current_page - 1})"><i class="fas fa-chevron-left"></i></button>
        `;

        let startPage = Math.max(1, data.current_page - 2);
        let endPage = Math.min(data.pages, data.current_page + 2);

        for (let i = startPage; i <= endPage; i++) {
            let activeClass = i === data.current_page ? 'active' : '';
            paginationHTML += `<button class="btn-page ${activeClass}" onclick="cargarLecturasGestion(${i})">${i}</button>`;
        }

        paginationHTML += `
                <button class="btn-page" ${data.current_page === data.pages ? 'disabled' : ''} onclick="cargarLecturasGestion(${data.current_page + 1})"><i class="fas fa-chevron-right"></i></button>
            </div>
        `;
        paginationContainer.innerHTML = paginationHTML;

    } catch (error) {
        console.error("Error al cargar lecturas:", error);
        // CAMBIO: colspan="8"
        tbody.innerHTML = '<tr><td colspan="8" class="text-center text-danger py-20">Error al consultar los datos.</td></tr>';
    }
}

// ==========================================
// 3. EVENTOS
// ==========================================
document.addEventListener("DOMContentLoaded", () => {
    const btnBuscarGestion = document.getElementById('btn-buscar-gestion');
    if (btnBuscarGestion) {
        btnBuscarGestion.addEventListener('click', () => {
            cargarLecturasGestion(1);
        });
    }

    const tabGestionBtn = document.querySelector('button[onclick*="tab-gestion"]');
    if (tabGestionBtn) {
        tabGestionBtn.addEventListener('click', () => {
            cargarOperariosDatalist(); // Cargar la lista del datalist dinámicamente
            cargarLecturasGestion(1);  // Cargar la tabla
        }, { once: true });
    }

    // Lógica para el botón 'X' del buscador de operarios
    const inputOperario = document.getElementById('filtro-operario-gestion');
    const clearOperarioBtn = document.getElementById('clear-operario-gestion');

    if (inputOperario && clearOperarioBtn) {
        // Mostrar/ocultar la 'X' según si hay texto o no
        inputOperario.addEventListener('input', () => {
            clearOperarioBtn.style.display = inputOperario.value.length > 0 ? 'block' : 'none';
        });

        // Limpiar el input al hacer clic en la 'X'
        clearOperarioBtn.addEventListener('click', () => {
            inputOperario.value = '';
            clearOperarioBtn.style.display = 'none';
            inputOperario.focus(); // Devuelve el cursor al input
            // Opcional: cargarLecturasGestion(1); // Descomenta esto si quieres que al limpiar se actualice la tabla automáticamente
        });
    }
});


/* =========================================
   NUEVO MÓDULO: VALIDACIÓN DE LECTURAS (REVISIÓN)
   ========================================= */

let paginaActualRevalidacion = 1; // Variable global para saber en qué página estamos

// 👇 NUEVA FUNCIÓN QUE HACE EL FETCH Y DIBUJA LA PAGINACIÓN 👇
async function cargarLecturasRevalidacion(page = 1) {
    paginaActualRevalidacion = page;

    const fecha = document.getElementById('fecha-lectura').value;
    const operario = $('#operario-select').val() || ''; 
    const estadoSelect = document.getElementById('estado-select');
    const estado = estadoSelect ? estadoSelect.value : '';

    const tbody = document.querySelector('#revalidacion .table-pro tbody');
    const paginationContainer = document.getElementById('pagination-revalidacion'); // Contenedor de paginación
    
    if(!tbody) return;

    // CAMBIO: colspan="9"
    tbody.innerHTML = '<tr><td colspan="9" class="text-center py-20"><i class="fas fa-spinner fa-spin text-blue"></i> Buscando suministros...</td></tr>';

    try {
        // LLAMAMOS A LA API (Ahora le pasamos el &page=...)
        const response = await fetch(`/api/matriz_revision?page=${page}&fecha=${encodeURIComponent(fecha)}&operario=${encodeURIComponent(operario)}&estado=${encodeURIComponent(estado)}`);
        const data = await response.json();

        tbody.innerHTML = '';

        if (!data.success || data.data.length === 0) {
            const textoEstado = estado ? estado : "POR MODIFICAR";
            // CAMBIO: colspan="9"
            tbody.innerHTML = `<tr><td colspan="9" class="text-center text-muted py-20">No hay suministros "${textoEstado}" para esta fecha y operario.</td></tr>`;
            if (paginationContainer) paginationContainer.style.display = 'none';
            return;
        }

        // Dibujamos las filas con tu semáforo de colores
        data.data.forEach(item => {
            const tr = document.createElement('tr');
            
            let statusDot = '';
            switch (item.estado.toUpperCase()) {
                case 'PENDIENTE': 
                    statusDot = 'dot-warning'; 
                    break;
                case 'POR MODIFICAR': 
                    statusDot = 'bg-blue'; 
                    break;
                case 'MODIFICADO': 
                case 'VALIDADO': 
                    statusDot = 'bg-green'; 
                    break;
                case 'RECHAZADO': 
                    statusDot = 'bg-red'; 
                    break;
                case 'DESCARGADO':
                    statusDot = 'bg-purple'; 
                    break;
                default: 
                    statusDot = 'bg-gray'; 
            }
            
            tr.innerHTML = `
                <td><span class="badge-code">${item.suministro}</span></td>
                <td class="text-muted">${item.ciclo || '-'}</td>
                <td class="text-muted">${item.carga || '-'}</td>
                <td class="fw-600">${item.periodo || '-'}</td>
                <td class="text-green fw-600">${item.lectura_nueva}</td>
                <td class="text-muted">${item.observacion_nueva}</td>
                <td class="text-muted">${item.newmed}</td>
                <td><span class="status-dot ${statusDot}"></span> ${item.estado}</td>
                <td class="action-cells">
                    <button class="btn-square bg-blue btn-ver-foto" data-suministro="${item.suministro}" data-feclec="${item.feclec}" title="Ver Foto">
                        <i class="fas fa-camera"></i>
                    </button>
                    <button class="btn-square bg-green btn-aceptar-mod" data-id="${item.id_matriz}" title="Validar"><i class="fas fa-check"></i></button>
                    <button class="btn-square bg-red btn-rechazar-mod" data-id="${item.id_matriz}" title="Rechazar"><i class="fas fa-times"></i></button>
                </td>
            `;
            tbody.appendChild(tr);
        });

        // 👇 LÓGICA DE DIBUJAR LOS BOTONES DE PAGINACIÓN 👇
        if (paginationContainer && data.total) {
            paginationContainer.style.display = 'flex';
            let startRecord = ((data.current_page - 1) * data.per_page) + 1;
            let endRecord = Math.min(data.current_page * data.per_page, data.total);
            
            let paginationHTML = `
                <span class="text-sm text-muted">Mostrando <span class="fw-600 text-dark">${startRecord}</span> a <span class="fw-600 text-dark">${endRecord}</span> de <span class="fw-600 text-dark">${data.total}</span></span>
                <div class="pagination-buttons">
                    <button class="btn-page" ${data.current_page === 1 ? 'disabled' : ''} onclick="cargarLecturasRevalidacion(${data.current_page - 1})"><i class="fas fa-chevron-left"></i></button>
            `;

            let startPage = Math.max(1, data.current_page - 2);
            let endPage = Math.min(data.pages, data.current_page + 2);

            for (let i = startPage; i <= endPage; i++) {
                let activeClass = i === data.current_page ? 'active' : '';
                paginationHTML += `<button class="btn-page ${activeClass}" onclick="cargarLecturasRevalidacion(${i})">${i}</button>`;
            }

            paginationHTML += `
                    <button class="btn-page" ${data.current_page === data.pages ? 'disabled' : ''} onclick="cargarLecturasRevalidacion(${data.current_page + 1})"><i class="fas fa-chevron-right"></i></button>
                </div>
            `;
            paginationContainer.innerHTML = paginationHTML;
        } else if (paginationContainer) {
            paginationContainer.style.display = 'none';
        }

    } catch (error) {
        console.error("Error al cargar la matriz de revisión:", error);
        // CAMBIO: colspan="9"
        tbody.innerHTML = '<tr><td colspan="9" class="text-center text-danger py-20">Error al consultar los datos.</td></tr>';
    }
}

// Convertimos la función a global para que el HTML pueda ejecutarla al dar clic en los números
window.cargarLecturasRevalidacion = cargarLecturasRevalidacion;


document.addEventListener("DOMContentLoaded", () => {
    // 1. Convertir el select normal en un buscador Select2
    if (window.jQuery && $.fn.select2) {
        $('#operario-select').select2({
            placeholder: "Buscar operario...",
            allowClear: true,
            width: '100%'
        });
    }

    // 2. Evento: Al elegir una fecha, buscar los operarios de ese día
    $('#fecha-lectura').on('change', async function() {
        const fecha = $(this).val(); 
        const selectOperario = $('#operario-select');
        
        selectOperario.empty().append('<option value="">Buscar operario...</option>');

        if (!fecha) return;

        try {
            const response = await fetch(`/api/operarios_por_fecha?fecha=${fecha}`);
            const operarios = await response.json();

            operarios.forEach(op => {
                selectOperario.append(new Option(op, op));
            });
            selectOperario.trigger('change');
        } catch (error) {
            console.error("Error cargando operarios:", error);
        }
    });

    // 3. Evento: Al dar clic en "Buscar"
    const btnBuscarLecturas = document.getElementById('btn-buscar-lecturas');
    
    if (btnBuscarLecturas) {
        btnBuscarLecturas.addEventListener('click', () => {
            // Ya no hacemos el fetch aquí, solo llamamos a la función iniciando en la página 1
            cargarLecturasRevalidacion(1);
        });
    }
});

/* =========================================
   LÓGICA DEL VISOR FOTOGRÁFICO
   ========================================= */

// Variables globales para el visor
let imagenesVisor = [];
let indiceImagenActual = 0;
let rotacionActual = 0;

document.addEventListener("DOMContentLoaded", () => {
    
    const tbodyValidacion = document.querySelector('#revalidacion .table-pro tbody');
    const photoFrame = document.querySelector('.photo-frame-pro');
    const labelSuministro = document.getElementById('visor-suministro-codigo');

    // 1. Escuchar clics en el botón de la cámara dentro de la tabla
    if (tbodyValidacion) {
        tbodyValidacion.addEventListener('click', async (e) => {
            const btnCamara = e.target.closest('.btn-ver-foto');
            if (!btnCamara) return; 

            // 1. Quitamos la clase 'fila-activa' de todas las filas
            tbodyValidacion.querySelectorAll('tr').forEach(tr => tr.classList.remove('fila-activa'));
            // 2. Le ponemos la clase solo a la fila donde hicimos clic
            const filaActual = btnCamara.closest('tr');
            if (filaActual) filaActual.classList.add('fila-activa');

            const suministro = btnCamara.getAttribute('data-suministro');
            const feclec = btnCamara.getAttribute('data-feclec'); // Ej: "12/05/2026"
            labelSuministro.textContent = suministro;

            // Lógica para extraer "YYYYMM" de la fecha "DD/MM/YYYY" o "DD-MM-YYYY"
            let prefijoBuscado = "";
            if (feclec) {
                const partes = feclec.split(/[-/]/); 
                if (partes.length >= 3) {
                    prefijoBuscado = partes[2] + partes[1]; // Junta "2026" + "05" -> "202605"
                }
            }

            // Reiniciar estado del visor
            imagenesVisor = [];
            indiceImagenActual = 0;
            rotacionActual = 0;

            photoFrame.innerHTML = `
                <div style="display: flex; flex-direction: column; align-items: center; justify-content: center; height: 100%; width: 100%; color: var(--c-blue); gap: 12px;">
                    <i class="fas fa-spinner fa-spin fa-2x"></i>
                    <p style="margin: 0; font-weight: 600; font-size: 0.95rem;">Buscando fotos en el servidor...</p>
                </div>
            `;

            try {
                const response = await fetch('/buscar', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ codigo: suministro })
                });
                
                const data = await response.json();

                if (data.resultados && data.resultados.length > 0) {
                    const bloqueLecturas = data.resultados.find(r => r.leyenda === "LECTURAS");
                    
                    if (bloqueLecturas && bloqueLecturas.subgrupos) {
                        bloqueLecturas.subgrupos.forEach(subgrupo => {
                            // ✅ FILTRO MÁGICO: Solo toma la carpeta si empieza con "202605"
                            if (prefijoBuscado === "" || subgrupo.carpeta.startsWith(prefijoBuscado)) {
                                subgrupo.imagenes.forEach(img => {
                                    const rutaCarpeta = subgrupo.carpeta.replace(/\\/g, '/');
                                    
                                    // ✅ CORREGIDO: Ruta absoluta apuntando al servidor de almacenamiento real
                                    const BASE_IMAGE_URL = "http://200.233.44.171/app_oraclesedalib/public/storage/images/lecturas";
                                    imagenesVisor.push(`${BASE_IMAGE_URL}/${rutaCarpeta}/${img}`);
                                });
                            }
                        });
                    }
                }

                if (imagenesVisor.length > 0) {
                    renderizarImagen();
                } else {
                    photoFrame.innerHTML = `
                        <div class="no-photo-placeholder">
                            <i class="fas fa-image-slash" style="font-size: 3rem; color: #ccc;"></i>
                            <p style="margin-top:10px; color: #888;">No hay fotos para el mes de esta lectura.</p>
                        </div>
                    `;
                }

            } catch (error) {
                console.error("Error al buscar imágenes:", error);
                photoFrame.innerHTML = `
                    <div class="no-photo-placeholder text-danger">
                        <i class="fas fa-exclamation-triangle" style="font-size: 2rem;"></i>
                        <p>Error de conexión al buscar las fotos.</p>
                    </div>
                `;
            }
        });
    }

    // 4. Escuchar clics para los botones Validar (Verde) y Rechazar (Rojo)
    if (tbodyValidacion) {
        tbodyValidacion.addEventListener('click', async (e) => {
            const btnAceptar = e.target.closest('.btn-aceptar-mod');
            const btnRechazar = e.target.closest('.btn-rechazar-mod');
            
            // Si el clic no fue en ninguno de los dos botones de acción, ignorar
            if (!btnAceptar && !btnRechazar) return;
            
            const btnActual = btnAceptar || btnRechazar;
            const idMatriz = btnActual.getAttribute('data-id');
            const nuevoEstado = btnAceptar ? 'MODIFICADO' : 'RECHAZADO';
            const fila = btnActual.closest('tr');

            // Ventana de confirmación sutil para evitar errores accidentales en oficina
            if (!confirm(`¿Está seguro de marcar este suministro como ${nuevoEstado}?`)) return;

            // Deshabilitar temporalmente los botones de la fila para evitar doble clic erróneo
            fila.querySelectorAll('.btn-square').forEach(b => b.disabled = true);

            try {
                // Enviar la petición POST a Flask
                const response = await fetch('/api/cambiar_estado_revision', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ 
                        id_matriz: idMatriz, 
                        estado: nuevoEstado 
                    })
                });
                
                const result = await response.json();

                if (result.success) {
                    // Animación sutil de desvanecimiento para remover la fila
                    if (fila) {
                        fila.style.transition = 'all 0.4s ease';
                        fila.style.opacity = '0';
                        fila.style.background = nuevoEstado === 'MODIFICADO' ? '#d1fae5' : '#fee2e2'; // Destello verde o rojo
                        
                        setTimeout(() => {
                            fila.remove();
                            
                            // Si la tabla se queda completamente vacía tras remover la fila, mostrar mensaje limpia
                            if (tbodyValidacion.querySelectorAll('tr').length === 0) {
                                // CAMBIO: colspan="9"
                                tbodyValidacion.innerHTML = `<tr><td colspan="9" class="text-center text-muted py-20">No quedan más registros pendientes en esta búsqueda.</td></tr>`;
                            }
                        }, 400);
                    }
                } else {
                    alert("Error: " + result.message);
                    fila.querySelectorAll('.btn-square').forEach(b => b.disabled = false); // Reactivar si falla
                }

            } catch (error) {
                console.error("Error al actualizar el estado de revisión:", error);
                alert("Ocurrió un error de conexión con el servidor.");
                fila.querySelectorAll('.btn-square').forEach(b => b.disabled = false); // Reactivar si falla
            }
        });
    }

    // 2. Función para dibujar la imagen actual en el marco
    function renderizarImagen() {
        // Un contenedor negro con overflow hidden para que la imagen no se salga al rotar
        photoFrame.innerHTML = `
            <div style="position: relative; width: 100%; height: 100%; display: flex; align-items: center; justify-content: center; overflow: hidden; background-color: #0f172a; border-radius: 8px;">
                <img id="img-visor-activa" src="${imagenesVisor[indiceImagenActual]}" 
                     style="max-width: 100%; max-height: 100%; object-fit: contain; transform: rotate(${rotacionActual}deg); transition: transform 0.2s ease-in-out;">
                
                <div style="position: absolute; bottom: 12px; background: rgba(0,0,0,0.7); color: white; padding: 4px 12px; border-radius: 20px; font-size: 12px; font-weight: bold; letter-spacing: 1px;">
                    ${indiceImagenActual + 1} / ${imagenesVisor.length}
                </div>
            </div>
        `;
    }

    // 3. Controles del Visor
    const btnPrev = document.getElementById('btn-foto-prev');
    const btnNext = document.getElementById('btn-foto-next');
    const btnRotar = document.getElementById('btn-foto-rotar');

    if (btnPrev) {
        btnPrev.addEventListener('click', () => {
            if (imagenesVisor.length <= 1) return;
            indiceImagenActual = (indiceImagenActual === 0) ? imagenesVisor.length - 1 : indiceImagenActual - 1;
            rotacionActual = 0; // Reiniciar rotación al cambiar de foto
            renderizarImagen();
        });
    }

    if (btnNext) {
        btnNext.addEventListener('click', () => {
            if (imagenesVisor.length <= 1) return;
            indiceImagenActual = (indiceImagenActual === imagenesVisor.length - 1) ? 0 : indiceImagenActual + 1;
            rotacionActual = 0; // Reiniciar rotación al cambiar de foto
            renderizarImagen();
        });
    }

    if (btnRotar) {
        btnRotar.addEventListener('click', () => {
            if (imagenesVisor.length === 0) return;
            rotacionActual += 90;
            if (rotacionActual >= 360) rotacionActual = 0;
            
            const imgElement = document.getElementById('img-visor-activa');
            if (imgElement) {
                imgElement.style.transform = `rotate(${rotacionActual}deg)`;
            }
        });
    }
});


/* =========================================
   MÓDULO: AVANCE DE VALIDACIÓN DINÁMICO
   ========================================= */

document.addEventListener("DOMContentLoaded", () => {
    const btnBuscarAvance = document.getElementById('btn-buscar-avance');
    const contenedorBarras = document.getElementById('contenedor-barras-avance');
    const fechaInputAvance = document.getElementById('avance-fecha');
    const operarioInputAvance = document.getElementById('avance-operario');

    // 1. Inicializar Select2 en el Modal (El dropdownParent es vital para que no quede oculto detrás del modal)
    if (window.jQuery && $.fn.select2) {
        $('#avance-operario').select2({
            placeholder: "Ej. TODOS, o escriba un operario...",
            allowClear: true,
            dropdownParent: $('#modal-gestion') // Conecta el buscador a tu modal
        });
    }

    // 2. Llenar la lista de operarios dinámicamente cuando la fecha cambie
    $('#avance-fecha').on('change', async function() {
        const fecha = $(this).val(); 
        const selectOp = $('#avance-operario');
        
        // Limpiamos opciones anteriores
        selectOp.empty().append('<option value="">Ej. TODOS, o escriba un operario...</option>');

        if (!fecha) return;

        try {
            // Reutilizamos tu API existente
            const response = await fetch(`/api/operarios_por_fecha?fecha=${fecha}`);
            const operarios = await response.json();

            operarios.forEach(op => {
                selectOp.append(new Option(op, op));
            });
            
            // Actualizar diseño de Select2
            selectOp.trigger('change');
        } catch (error) {
            console.error("Error cargando operarios para avance:", error);
        }
    });

    // 3. Establecer la fecha de hoy por defecto al abrir y disparar el llenado de operarios
    const hoy = new Date().toISOString().split('T')[0];
    if (fechaInputAvance) {
        fechaInputAvance.value = hoy;
        $('#avance-fecha').trigger('change'); // Forzamos la búsqueda de operarios de hoy
    }

    // 4. Lógica de tu botón BUSCAR
    if (btnBuscarAvance) {
        btnBuscarAvance.addEventListener('click', async () => {
            const fecha = fechaInputAvance.value;
            const operario = $('#avance-operario').val() || ''; // Capturamos el valor de Select2

            // Validación estricta: La fecha es obligatoria
            if (!fecha) {
                alert("Por favor, seleccione una fecha. Es obligatoria para medir el avance.");
                fechaInputAvance.focus();
                return;
            }

            // Estado de carga
            contenedorBarras.innerHTML = `
                <div style="margin: auto; text-align: center; padding: 40px;">
                    <i class="fas fa-spinner fa-spin text-blue fa-2x"></i>
                    <p style="margin-top: 15px; font-weight: 600; color: var(--c-blue);">Calculando avance en tiempo real...</p>
                </div>
            `;

            try {
                // Llamamos a nuestra nueva API
                const response = await fetch(`/api/avance_validacion?fecha=${encodeURIComponent(fecha)}&operario=${encodeURIComponent(operario)}`);
                const data = await response.json();

                contenedorBarras.innerHTML = ''; // Limpiamos

                if (!data.success) {
                    contenedorBarras.innerHTML = `<div class="text-center text-danger py-20 fw-600">${data.error}</div>`;
                    return;
                }

                if (data.data.length === 0) {
                    contenedorBarras.innerHTML = `
                        <div style="margin: auto; text-align: center; padding: 40px;">
                            <i class="fas fa-folder-open" style="font-size: 3rem; color: #cbd5e1; margin-bottom: 15px; display: block;"></i>
                            <p style="margin: 0; font-size: 1rem; font-weight: 600; color: #64748b;">No hay registros cargados ni avance para esta fecha.</p>
                        </div>
                    `;
                    return;
                }

                // Dibujamos tarjetas con diseño premium y colores térmicos
                data.data.forEach(item => {
                    let porcentaje = 0;
                    if (item.total > 0) {
                        porcentaje = Math.round((item.procesados / item.total) * 100);
                    }
                    
                    // 🌟 RECOMENDACIÓN INTEGRADA: Regla de semáforo inteligente 🌟
                    let colorBarra = '';
                    let colorFondoTag = '';
                    let colorBordeTag = '';

                    if (porcentaje <= 30) {
                        // Crítico (Rojo)
                        colorBarra = '#ef4444';
                        colorFondoTag = '#fef2f2';
                        colorBordeTag = '#fee2e2';
                    } else if (porcentaje <= 70) {
                        // En Progreso Medio (Naranja)
                        colorBarra = '#f97316';
                        colorFondoTag = '#fff7ed';
                        colorBordeTag = '#ffedd5';
                    } else if (porcentaje < 100) {
                        // Avanzado (Azul Oficina)
                        colorBarra = '#3b82f6';
                        colorFondoTag = '#eff6ff';
                        colorBordeTag = '#dbeafe';
                    } else {
                        // Completado al 100% (Verde Éxito)
                        colorBarra = '#10b981';
                        colorFondoTag = '#ecfdf5';
                        colorBordeTag = '#d1fae5';
                    }

                    const div = document.createElement('div');
                    // Diseño fino: Bordes más delgados, fuentes elegantes, barras estilizadas
                    div.innerHTML = `
                        <div style="padding: 12px 16px; border: 1px solid #f1f5f9; border-radius: 8px; background: #ffffff; box-shadow: 0 1px 2px rgba(0,0,0,0.01); transition: transform 0.2s;">
                            
                            <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px;">
                                <span style="font-weight: 600; color: #475569; font-size: 0.88rem; letter-spacing: -0.01em;">
                                    ${item.operario}
                                </span>
                                
                                <div style="display: flex; align-items: center; gap: 10px;">
                                    <span style="font-size: 0.8rem; font-weight: 500; color: #94a3b8;">
                                        ${item.procesados} de ${item.total}
                                    </span>
                                    <span style="color: ${colorBarra}; background: ${colorFondoTag}; padding: 2px 8px; border-radius: 6px; border: 1px solid ${colorBordeTag}; font-size: 0.78rem; font-weight: 700; min-width: 38px; text-align: center;">
                                        ${porcentaje}%
                                    </span>
                                </div>
                            </div>

                            <div style="height: 5px; background: #f8fafc; border-radius: 10px; width: 100%; border: 1px solid #f1f5f9;">
                                <div style="height: 100%; width: ${porcentaje}%; background-color: ${colorBarra}; border-radius: 10px; transition: width 0.8s cubic-bezier(0.25, 1, 0.5, 1);"></div>
                            </div>
                            
                        </div>
                    `;
                    contenedorBarras.appendChild(div);
                });

            } catch (error) {
                console.error("Error al cargar el avance:", error);
                contenedorBarras.innerHTML = `
                    <div style="margin: auto; text-align: center; padding: 40px;">
                        <i class="fas fa-spinner fa-spin text-blue fa-2x"></i>
                        <p style="margin-top: 15px; font-weight: 600; color: var(--c-blue);">Calculando avance en tiempo real...</p>
                    </div>
                `;
            }
        });
    }
});


document.addEventListener("DOMContentLoaded", () => {
    
    const inputFecha = document.getElementById('reporte-fecha');
    const selectOperarios = $('#reporte-operarios');
    const btnPrevisualizar = document.getElementById('btn-previsualizar-reporte');
    const btnDescargar = document.getElementById('btn-descargar-excel');

    // Inicializar Select2
    if (selectOperarios.length > 0) {
        selectOperarios.select2({
            placeholder: "Seleccione fecha primero...",
            allowClear: true,
            width: '100%',
            dropdownParent: $('#modal-gestion') 
        });
    }

    // ==========================================
    // MAGIA: Llenar operarios al cambiar la fecha
    // ==========================================
    if (inputFecha) {
        inputFecha.addEventListener('change', async () => {
            const fecha = inputFecha.value;
            
            console.log("🗓️ 1. Se seleccionó la fecha en el input:", fecha); // DEBUG
            
            selectOperarios.empty();
            selectOperarios.append(new Option("TODOS", "TODOS", true, true));

            if (!fecha) return; 

            try {
                console.log(`🌐 2. Consultando al servidor: /api/operarios_por_fecha?fecha=${fecha}`); // DEBUG
                
                const response = await fetch(`/api/operarios_por_fecha?fecha=${fecha}`);
                const listaOperarios = await response.json();

                console.log("✅ 3. El servidor respondió con esta lista:", listaOperarios); // DEBUG

                if (listaOperarios.length > 0) {
                    listaOperarios.forEach(op => {
                        selectOperarios.append(new Option(op, op, false, false));
                    });
                } else {
                    console.warn("⚠️ 4. La lista llegó vacía. Asegúrate de que existan registros en la base de datos para esa fecha exacta.");
                }
                
                selectOperarios.trigger('change'); 

            } catch (error) {
                console.error("❌ Error al cargar operarios:", error);
            }
        });
    }

    // ==========================================
    // PREVISUALIZAR
    // ==========================================
    if (btnPrevisualizar) {
        btnPrevisualizar.addEventListener('click', async () => {
            const fecha = document.getElementById('reporte-fecha').value;
            let operarios = selectOperarios.val() || [];
            if (operarios.includes("TODOS")) operarios = ["TODOS"];
            const estado = document.getElementById('reporte-estado').value;
            
            const tbody = document.getElementById('tbody-reportes');

            if (!fecha) {
                alert("Por favor, seleccione una Fecha de Lectura primero.");
                return;
            }

            // CAMBIO: colspan="11"
            tbody.innerHTML = `<tr><td colspan="11" class="text-center py-20"><i class="fas fa-spinner fa-spin text-muted"></i> Cargando data...</td></tr>`;

            try {
                const response = await fetch('/api/reportes/previsualizar', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ fecha, operarios, estado })
                });
                
                const result = await response.json();

                if (result.success && result.data.length > 0) {
                    document.getElementById('reporte-contador').textContent = `PREVISUALIZACIÓN DE REPORTE (${result.total} registros)`;
                    
                    // CAMBIO: Agregamos ciclo, carga y periodo a la tabla
                    tbody.innerHTML = result.data.map(r => `
                        <tr>
                            <td><strong>${r.clicodfac}</strong></td>
                            <td class="text-muted">${r.ciclo || '-'}</td>
                            <td class="text-muted">${r.carga || '-'}</td>
                            <td class="fw-600">${r.periodo || '-'}</td>
                            <td>${r.medcodygo}</td>
                            <td>${r.lectura}</td>
                            <td>${r.feclec}</td>
                            <td>${r.operador}</td>
                            <td><span class="badge" style="background:#e2e8f0; color:#334155; padding: 4px 8px; border-radius: 4px; font-size:10px; font-weight:bold;">${r.estado}</span></td>
                            <td style="color:#10b981; font-weight:bold;">${r.nueva_lect || '-'}</td>
                            <td style="color:#ef4444; font-weight:bold;">${r.nuevo_med || '-'}</td>
                        </tr>
                    `).join('');
                } else {
                    // CAMBIO: colspan="11"
                    tbody.innerHTML = `<tr><td colspan="11" class="text-center text-muted py-20">No se encontraron registros.</td></tr>`;
                    document.getElementById('reporte-contador').textContent = `PREVISUALIZACIÓN DE REPORTE (0 registros)`;
                }
            } catch (error) {
                console.error(error);
            }
        });
    }

    // ==========================================
    // DESCARGAR EXCEL
    // ==========================================
    if (btnDescargar) {
        btnDescargar.addEventListener('click', async () => {
            const fecha = document.getElementById('reporte-fecha').value;
            let operarios = selectOperarios.val() || [];
            if (operarios.includes("TODOS")) operarios = ["TODOS"];
            const estado = document.getElementById('reporte-estado').value;

            if (!fecha) {
                alert("Por favor, seleccione una Fecha de Lectura primero.");
                return;
            }

            const originalHTML = btnDescargar.innerHTML;
            btnDescargar.innerHTML = '<i class="fas fa-spinner fa-spin"></i> ...';
            btnDescargar.disabled = true;

            try {
                // ENVIAMOS LA FECHA TAMBIÉN AL BACKEND EXCEL
                const response = await fetch('/api/reportes/descargar', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ fecha, operarios, estado })
                });

                if (!response.ok) throw new Error("Error en la descarga");

                const blob = await response.blob();
                const url = window.URL.createObjectURL(blob);
                
                const a = document.createElement('a');
                a.href = url;
                a.download = `Reporte_${fecha}.xlsx`; // Nombre con la fecha exacta
                document.body.appendChild(a);
                a.click();
                a.remove();
                window.URL.revokeObjectURL(url);

            } catch (error) {
                alert("Ocurrió un error al intentar generar el archivo Excel.");
            } finally {
                btnDescargar.innerHTML = originalHTML;
                btnDescargar.disabled = false;
            }
        });
    }
});


//// GESTION DE CARTAS ////
let cartasGlobalesBD = []; 

// =========================================================
// 1. CONTROL DE VISTAS Y MODALES
// =========================================================
function cambiarPestanaCartas(idVista, boton) {
    document.querySelectorAll('#cartas_1 .crt-main-tab').forEach(b => b.classList.remove('active'));
    document.querySelectorAll('#cartas_1 .crt-view-content').forEach(v => v.classList.remove('active'));
    boton.classList.add('active');
    document.getElementById('vista-' + idVista).classList.add('active');
}

function abrirModalCarta() {
    document.getElementById('modalCarta').classList.add('active');
    cargarOpcionesBuscador(); 
}

function cerrarModalCarta() {
    document.getElementById('modalCarta').classList.remove('active');
    document.getElementById('formRegistrarCarta').reset();
    
    // Limpiamos los chips y el input oculto al cerrar
    document.getElementById('carta_referencia_id').value = '';
    const contenedorChips = document.getElementById('contenedor-chips');
    if(contenedorChips) contenedorChips.innerHTML = '';
    
    const listaResultados = document.getElementById('lista_resultados_cartas');
    if(listaResultados) listaResultados.style.display = 'none';
}

//document.addEventListener('DOMContentLoaded', () => {
    //const inputPdf = document.getElementById('input_archivo_pdf');
    //const loadingDiv = document.getElementById('ocr-loading');
    
    //if(inputPdf) {
        //inputPdf.addEventListener('change', async function() {
            //const file = this.files[0];
            //if (!file) return;

            // Mostrar el loader
            //loadingDiv.style.display = 'flex';

            //const formData = new FormData();
            //formData.append('archivo_pdf', file);

            //try {
                //const response = await fetch('/api/cartas/analizar-pdf', {
                    //method: 'POST',
                    //body: formData
                //});

                //const result = await response.json();

                //if (result.exito) {
                    //if (result.datos.numero_carta) {
                        //document.getElementById('input_numero_carta').value = result.datos.numero_carta;
                    //}
                    //if (result.datos.asunto) {
                        //document.getElementById('input_asunto').value = result.datos.asunto;
                    //}
                //} else {
                    //console.error("No se pudo extraer texto: ", result.error);
                //}
            //} catch (error) {
                //console.error("Error de conexión con el OCR:", error);
            //} finally {
                //loadingDiv.style.display = 'none';
            //}
        //});
    //}
//});

// =========================================================
// 3. FORMATEO Y GUARDADO DE CARTA (Al darle a Guardar)
// =========================================================
async function guardarCartaFormateada(event) {
    event.preventDefault(); // Detenemos el envío normal

    const form = event.target;
    const formData = new FormData(form);
    const btnSubmit = form.querySelector('button[type="submit"]');

    // Cambiar estado del botón a cargando
    const textoOriginalBtn = btnSubmit.innerHTML;
    btnSubmit.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Guardando...';
    btnSubmit.disabled = true;

    // 1. FORMATEAR EL NÚMERO DE CARTA (Respeta la digitación manual del año)
    let numCarta = document.getElementById('input_numero_carta').value.trim();
    if (numCarta) {
        formData.set('numero_carta', numCarta);
    }

    // 2. FORMATEAR ASUNTO A MAYÚSCULAS
    let asunto = document.getElementById('input_asunto').value.toUpperCase();
    formData.set('asunto', asunto);

    // El ID de referencia se captura automáticamente porque el input "hidden" 
    // tiene el atributo name="carta_referencia_id".

    // 3. ENVIAR A FLASK
    try {
        const response = await fetch('/api/cartas/registrar', {
            method: 'POST',
            body: formData
        });
        const result = await response.json();

        if (result.exito) {
            cerrarModalCarta();
            cargarTablaCartas(1); // Recargamos la tabla visual
        } else {
            alert("Error al guardar: " + result.error);
        }
    } catch (error) {
        console.error("Fallo de red:", error);
        alert("Ocurrió un error de red al intentar guardar.");
    } finally {
        // Restaurar botón
        btnSubmit.innerHTML = textoOriginalBtn;
        btnSubmit.disabled = false;
    }
}


// =========================================================
// 4. FUNCIONES DE ACCIÓN: DESCARGAR, ELIMINAR Y ACTUALIZAR
// =========================================================

// --- DESCARGAR CARTA ---
// Esta función abre la URL de descarga en una nueva pestaña
function descargarCarta(cartaId) {
    if (!cartaId) return;
    // Abrimos la ruta GET en una nueva pestaña, el backend se encargará del redirect a GCS
    window.open(`/api/cartas/descargar/${cartaId}`, '_blank');
}

// --- ELIMINAR CARTA ---
async function eliminarCarta(cartaId) {
    if (!cartaId) return;
    
    // Confirmación de seguridad
    if (!confirm("¿Estás seguro de que deseas eliminar este documento? Esta acción no se puede deshacer y eliminará el archivo adjunto.")) {
        return;
    }

    try {
        const response = await fetch(`/api/cartas/eliminar/${cartaId}`, {
            method: 'DELETE'
        });
        
        const result = await response.json();

        if (result.exito) {
            alert("Documento eliminado correctamente.");
            // Recargar la tabla (asegúrate de que esta función exista en tu código base)
            if (typeof cargarTablaCartas === 'function') {
                cargarTablaCartas(1); 
            }
        } else {
            alert("Error al eliminar: " + result.error);
        }
    } catch (error) {
        console.error("Error de red al eliminar:", error);
        alert("Ocurrió un error de red al intentar eliminar el documento.");
    }
}

// --- ACTUALIZAR CARTA ---
// Función asíncrona para enviar los datos de edición al servidor
async function guardarEdicionCarta(event, cartaId) {
    event.preventDefault();

    const form = event.target;
    const formData = new FormData(form);
    const btnSubmit = form.querySelector('button[type="submit"]');
    const textoOriginalBtn = btnSubmit.innerHTML;

    btnSubmit.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Actualizando...';
    btnSubmit.disabled = true;

    // Formatear asunto a mayúsculas si existe en el formulario
    let inputAsunto = document.getElementById('input_asunto_editar');
    if (inputAsunto) {
        formData.set('asunto', inputAsunto.value.toUpperCase());
    }

    try {
        const response = await fetch(`/api/cartas/actualizar/${cartaId}`, {
            method: 'PUT',
            body: formData
        });
        
        const result = await response.json();

        if (result.exito) {
            // Cerrar modal de edición (debes tener una función similar en tu código)
            if (typeof cerrarModalEditarCarta === 'function') {
                cerrarModalEditarCarta();
            }
            // Recargar tabla
            if (typeof cargarTablaCartas === 'function') {
                cargarTablaCartas(1);
            }
            alert("Documento actualizado correctamente.");
        } else {
            alert("Error al actualizar: " + result.error);
        }
    } catch (error) {
        console.error("Fallo de red al actualizar:", error);
        alert("Ocurrió un error de red al intentar actualizar.");
    } finally {
        btnSubmit.innerHTML = textoOriginalBtn;
        btnSubmit.disabled = false;
    }
}


// =========================================================
// 4. LÓGICA DEL BUSCADOR INTERACTIVO PERSONALIZADO
// =========================================================
let cartasSeleccionadasChips = []; // Arreglo para manejar los objetos seleccionados

async function cargarOpcionesBuscador() {
    try {
        const response = await fetch('/api/cartas/todas-basico'); 
        const result = await response.json();
        
        if (result.exito) {
            cartasGlobalesBD = result.datos;
            renderizarListaBuscador(cartasGlobalesBD);
        }
    } catch (e) {
        console.error("Error cargando cartas previas:", e);
    }
}

function renderizarListaBuscador(listaCartas) {
    const contenedor = document.getElementById('lista_resultados_cartas');
    if (!contenedor) return;
    
    contenedor.innerHTML = '';
    
    if(listaCartas.length === 0) {
        contenedor.innerHTML = '<div style="padding: 10px; color: #94a3b8; font-size: 0.85rem; text-align: center;">No hay coincidencias</div>';
        return;
    }

    listaCartas.forEach(carta => {
        // Evitamos renderizar en la lista cartas que ya fueron seleccionadas (chips)
        if (cartasSeleccionadasChips.some(c => c.id === carta.id)) return;

        const item = document.createElement('div');
        item.style.cssText = "padding: 10px; cursor: pointer; border-bottom: 1px solid #f1f5f9; font-size: 0.85rem; color: #334155; transition: background 0.2s;";
        item.innerHTML = `<strong style="color: #0f172a;">${carta.numero_carta}</strong><br><span style="color: #64748b;">${carta.asunto}</span>`;
        
        item.onmouseover = () => item.style.backgroundColor = '#f8fafc';
        item.onmouseout = () => item.style.backgroundColor = 'transparent';
        
        item.onclick = () => {
            agregarChipReferencia(carta);
            document.getElementById('buscador_referencia').value = ''; // Limpiamos el buscador
            contenedor.style.display = 'none';
        };
        
        contenedor.appendChild(item);
    });
}

// --- NUEVAS FUNCIONES PARA MANEJAR LAS ETIQUETAS (CHIPS) ---
function agregarChipReferencia(carta) {
    // Evitar duplicados por seguridad
    if (cartasSeleccionadasChips.some(c => c.id === carta.id)) return;

    cartasSeleccionadasChips.push(carta);
    actualizarVistaChips();
}

function eliminarChipReferencia(id) {
    cartasSeleccionadasChips = cartasSeleccionadasChips.filter(c => c.id !== id);
    actualizarVistaChips();
    // Volver a renderizar la lista por si el usuario quiere buscar la que acaba de borrar
    filtrarOpcionesBuscador();
}

function actualizarVistaChips() {
    const contenedorChips = document.getElementById('contenedor-chips');
    const inputOculto = document.getElementById('carta_referencia_id');
    
    contenedorChips.innerHTML = '';
    
    // Generar el HTML de las etiquetas
    cartasSeleccionadasChips.forEach(carta => {
        const chip = document.createElement('div');
        // CSS en línea para no tocar tus hojas de estilo
        chip.style.cssText = "display: inline-flex; align-items: center; background-color: #e0f2fe; color: #0284c7; border: 1px solid #bae6fd; font-size: 0.80rem; padding: 4px 10px; border-radius: 16px; font-weight: 600;";
        chip.innerHTML = `
            ${carta.numero_carta}
            <i class="fas fa-times" style="margin-left: 8px; cursor: pointer; color: #0369a1;" onclick="eliminarChipReferencia(${carta.id})" title="Quitar"></i>
        `;
        contenedorChips.appendChild(chip);
    });

    // Generar el string de IDs separados por coma (Ej: "12,45,8")
    const idsString = cartasSeleccionadasChips.map(c => c.id).join(',');
    inputOculto.value = idsString;
}
// -----------------------------------------------------------

function mostrarOpcionesBuscador() {
    const contenedor = document.getElementById('lista_resultados_cartas');
    if(contenedor) {
        contenedor.style.display = 'block';
        filtrarOpcionesBuscador(); // Refresca la lista sin las ya seleccionadas
    }
}

function filtrarOpcionesBuscador() {
    const texto = document.getElementById('buscador_referencia').value.toLowerCase();
    const cartasFiltradas = cartasGlobalesBD.filter(c => 
        c.numero_carta.toLowerCase().includes(texto) || 
        c.asunto.toLowerCase().includes(texto)
    );
    renderizarListaBuscador(cartasFiltradas);
}

// Ocultar la lista flotante si el usuario hace clic fuera de ella (Se mantiene igual)
document.addEventListener('click', function(e) {
    // Para el modal
    const containerModal = document.getElementById('contenedor-buscador');
    const listaModal = document.getElementById('lista_resultados_cartas');
    if (containerModal && listaModal && !containerModal.contains(e.target)) {
        listaModal.style.display = 'none';
    }

    // Para la barra principal (Tu código existente en la sección 5)
    const containerFiltro = document.getElementById('contenedor-filtro-buscador');
    const listaFiltro = document.getElementById('lista_resultados_filtro');
    if (containerFiltro && listaFiltro && !containerFiltro.contains(e.target)) {
        listaFiltro.style.display = 'none';
    }
});


// =====================================================================
// 5. PAGINACIÓN Y CARGA DE LA BANDEJA PRINCIPAL
// =====================================================================
document.addEventListener('DOMContentLoaded', () => {
    cargarTablaCartas(1);
});

// Variable global para no saturar el servidor al teclear rápido
let temporizadorFiltro = null;

function aplicarFiltrosCartas() {
    clearTimeout(temporizadorFiltro);
    // Espera 400ms después de que el usuario deje de escribir para hacer la búsqueda
    temporizadorFiltro = setTimeout(() => {
        cargarTablaCartas(1); // Siempre que filtramos, volvemos a la página 1
    }, 400);
}

// =========================================================
// VARIABLES GLOBALES PARA EL ORDENAMIENTO
// =========================================================
let columnaOrdenActual = 'fecha'; // Columna por defecto
let direccionOrdenActual = 'desc'; // Por defecto, los más recientes primero

// Función para cambiar el orden al hacer clic en las cabeceras
function cambiarOrden(columna) {
    if (columnaOrdenActual === columna) {
        // Si clicamos la misma columna, invertimos la dirección
        direccionOrdenActual = direccionOrdenActual === 'asc' ? 'desc' : 'asc';
    } else {
        // Si es una columna nueva, por defecto la ordenamos ascendente
        columnaOrdenActual = columna;
        direccionOrdenActual = 'asc';
    }
    
    // Actualizar íconos visuales
    const todasLasColumnas = ['numero_carta', 'tipo', 'asunto', 'fecha', 'fecha_limite', 'estado'];
    todasLasColumnas.forEach(col => {
        const iconSpan = document.getElementById(`sort_icon_${col}`);
        if(iconSpan) {
            if (col === columnaOrdenActual) {
                iconSpan.innerHTML = direccionOrdenActual === 'asc' ? '<i class="fas fa-sort-up"></i>' : '<i class="fas fa-sort-down"></i>';
                iconSpan.style.color = '#0f172a'; // Color más oscuro para la columna activa
            } else {
                iconSpan.innerHTML = '<i class="fas fa-sort"></i>';
                iconSpan.style.color = '#cbd5e1'; // Color gris para las inactivas
            }
        }
    });

    // Recargar tabla desde la página 1 con el nuevo orden
    cargarTablaCartas(1);
}

// =========================================================
// TU FUNCIÓN MODIFICADA PARA ENVIAR EL ORDEN EN LA URL
// =========================================================
async function cargarTablaCartas(pagina) {
    const tbody = document.querySelector('#vista-bandeja .crt-table tbody');
    const paginadorContainer = document.querySelector('.crt-pagination');
    
    if(!tbody) return;

    tbody.innerHTML = `<tr><td colspan="7" class="crt-text-center" style="padding: 20px;"><i class="fas fa-spinner fa-spin"></i> Cargando documentos...</td></tr>`;

    // 1. CAPTURAR LOS VALORES DE LOS FILTROS
    const search = document.getElementById('filtro_buscar') ? document.getElementById('filtro_buscar').value : '';
    const tipo = document.getElementById('filtro_tipo') ? document.getElementById('filtro_tipo').value : '';
    const estado = document.getElementById('filtro_estado') ? document.getElementById('filtro_estado').value : '';

    // 2. CONSTRUIR LA URL CON BÚSQUEDA Y ORDENAMIENTO
    let url = `/api/cartas/listar?page=${pagina}&sort_by=${columnaOrdenActual}&sort_dir=${direccionOrdenActual}`;
    
    if (search) url += `&search=${encodeURIComponent(search)}`;
    if (tipo) url += `&tipo=${encodeURIComponent(tipo)}`;
    if (estado) url += `&estado=${encodeURIComponent(estado)}`;

    try {
        const response = await fetch(url);
        const result = await response.json();

        if (result.exito) {
            tbody.innerHTML = ''; 
            
            if (result.datos.length === 0) {
                tbody.innerHTML = `<tr><td colspan="7" class="crt-text-center" style="padding: 20px; color: #64748b;">No se encontraron documentos con esos filtros.</td></tr>`;
            } else {
                result.datos.forEach(carta => {
                    let badgeFlujo = carta.tipo === 'RECIBIDA' 
                        ? '<span class="crt-badge crt-badge-entrada"><i class="fas fa-arrow-down"></i> RECIBIDA</span>'
                        : '<span class="crt-badge crt-badge-salida"><i class="fas fa-arrow-up"></i> EMITIDA</span>';
                        
                    let badgeEstado = carta.estado === 'PENDIENTE'
                        ? '<span class="crt-badge crt-badge-pendiente">PENDIENTE</span>'
                        : '<span class="crt-badge crt-badge-atendida">' + carta.estado + '</span>';

                    let badgeVencimiento = carta.fecha_limite === '-' 
                        ? '<span style="color: #94a3b8;">-</span>' 
                        : `<span style="color: #ef4444; font-weight: 600;"><i class="far fa-calendar-times"></i> ${carta.fecha_limite}</span>`;

                    let btnVerPDF = `<button onclick="abrirVisorPDF('${carta.ruta_pdf}', '${carta.numero_carta}')" title="Ver Documento" style="background: transparent; border: 1px solid #cbd5e1; color: #3b82f6; padding: 6px 10px; border-radius: 4px; cursor: pointer; transition: all 0.2s;" onmouseover="this.style.background='#eff6ff'; this.style.borderColor='#3b82f6';" onmouseout="this.style.background='transparent'; this.style.borderColor='#cbd5e1';"><i class="fas fa-eye"></i></button>`;
                    let btnDescargar = `<button onclick="descargarCarta(${carta.id})" title="Descargar Documento" style="background: transparent; border: 1px solid #cbd5e1; color: #10b981; padding: 6px 10px; border-radius: 4px; cursor: pointer; transition: all 0.2s;" onmouseover="this.style.background='#ecfdf5'; this.style.borderColor='#10b981';" onmouseout="this.style.background='transparent'; this.style.borderColor='#cbd5e1';"><i class="fas fa-download"></i></button>`;
                    let btnEditar = `<button onclick="abrirModalEditarCarta(${carta.id})" title="Editar Registro" style="background: transparent; border: 1px solid #cbd5e1; color: #f59e0b; padding: 6px 10px; border-radius: 4px; cursor: pointer; transition: all 0.2s;" onmouseover="this.style.background='#fffbeb'; this.style.borderColor='#f59e0b';" onmouseout="this.style.background='transparent'; this.style.borderColor='#cbd5e1';"><i class="fas fa-edit"></i></button>`;
                    let btnEliminar = `<button onclick="eliminarCarta(${carta.id})" title="Eliminar Registro" style="background: transparent; border: 1px solid #cbd5e1; color: #ef4444; padding: 6px 10px; border-radius: 4px; cursor: pointer; transition: all 0.2s;" onmouseover="this.style.background='#fef2f2'; this.style.borderColor='#ef4444';" onmouseout="this.style.background='transparent'; this.style.borderColor='#cbd5e1';"><i class="fas fa-trash"></i></button>`;

                    tbody.innerHTML += `
                        <tr style="transition: background 0.2s;" onmouseover="this.style.backgroundColor='#f8fafc'" onmouseout="this.style.backgroundColor='transparent'">
                            <td style="color: var(--crt-accent); font-weight: 600;">${carta.numero_carta}</td>
                            <td>${badgeFlujo}</td>
                            <td title="${carta.asunto}">${carta.asunto}</td>
                            <td>${carta.fecha}</td>
                            <td>${badgeVencimiento}</td>
                            <td>${badgeEstado}</td>
                            
                            <td style="text-align: center; vertical-align: middle;">
                                <div style="display: flex; justify-content: center; align-items: center; gap: 6px;">
                                    ${btnVerPDF}
                                    ${btnDescargar}
                                    ${btnEditar}
                                    ${btnEliminar}
                                </div>
                            </td>
                        </tr>
                    `;
                });
            }
            // Asegúrate de que tienes la función optimizada de paginación que te pasé antes
            dibujarControlesPaginacion(result.meta, paginadorContainer);
        } else {
            tbody.innerHTML = `<tr><td colspan="7" class="crt-text-center" style="color: red;">Error: ${result.error}</td></tr>`;
        }
    } catch (error) {
        console.error("Error cargando la tabla:", error);
        tbody.innerHTML = `<tr><td colspan="7" class="crt-text-center" style="color: red;">Error de conexión.</td></tr>`;
    }
}


// =====================================================================
// AUTOLOAD (Al abrir la página, cargamos la tabla y las opciones del buscador)
// =====================================================================
document.addEventListener('DOMContentLoaded', () => {
    cargarTablaCartas(1);
    cargarOpcionesBuscador(); // Carga las cartas globales en la variable cartasGlobalesBD
});

// =====================================================================
// LÓGICA DEL BUSCADOR/SELECCIONADOR PRINCIPAL DE LA TABLA
// =====================================================================
function mostrarOpcionesFiltro() {
    filtrarOpcionesFiltro(); // Al hacer clic, evalúa si debe mostrar algo
}

function filtrarOpcionesFiltro() {
    const texto = document.getElementById('filtro_buscar').value.toLowerCase();
    const contenedor = document.getElementById('lista_resultados_filtro');
    
    // 1. Disparamos la búsqueda real en la tabla de fondo
    aplicarFiltrosCartas();

    if (!contenedor) return;

    // 2. Si el texto está vacío, ocultamos la lista flotante
    if (texto.trim() === '') {
        contenedor.style.display = 'none';
        return;
    }

    // 3. Mostramos y llenamos la lista
    contenedor.style.display = 'block';
    contenedor.innerHTML = '';
    
    // Filtramos de la variable global y limitamos a 10 resultados para no saturar la pantalla
    const cartasFiltradas = cartasGlobalesBD.filter(c => 
        c.numero_carta.toLowerCase().includes(texto) || 
        c.asunto.toLowerCase().includes(texto)
    ).slice(0, 10); 

    if(cartasFiltradas.length === 0) {
        contenedor.innerHTML = '<div style="padding: 10px; color: #94a3b8; font-size: 0.85rem; text-align: center;">No hay coincidencias</div>';
        return;
    }

    cartasFiltradas.forEach(carta => {
        const item = document.createElement('div');
        item.style.cssText = "padding: 10px; cursor: pointer; border-bottom: 1px solid #f1f5f9; font-size: 0.85rem; color: #334155; transition: background 0.2s;";
        item.innerHTML = `<strong style="color: #0f172a;">${carta.numero_carta}</strong><br><span style="color: #64748b;">${carta.asunto}</span>`;
        
        item.onmouseover = () => item.style.backgroundColor = '#f8fafc';
        item.onmouseout = () => item.style.backgroundColor = 'transparent';
        
        // 4. AL SELECCIONAR: Autocompleta el input y oculta la lista
        item.onclick = () => {
            document.getElementById('filtro_buscar').value = carta.numero_carta;
            contenedor.style.display = 'none';
            aplicarFiltrosCartas(); // Fuerza la recarga de la tabla con la carta exacta
        };
        
        contenedor.appendChild(item);
    });
}

// 5. CERRAR LISTAS AL HACER CLIC AFUERA
document.addEventListener('click', function(e) {
    // Para el modal
    const containerModal = document.getElementById('contenedor-buscador');
    const listaModal = document.getElementById('lista_resultados_cartas');
    if (containerModal && listaModal && !containerModal.contains(e.target)) {
        listaModal.style.display = 'none';
    }

    // Para la barra principal
    const containerFiltro = document.getElementById('contenedor-filtro-buscador');
    const listaFiltro = document.getElementById('lista_resultados_filtro');
    if (containerFiltro && listaFiltro && !containerFiltro.contains(e.target)) {
        listaFiltro.style.display = 'none';
    }
});

function dibujarControlesPaginacion(meta, container) {
    // Estilos generales del contenedor para alinearlo todo a la derecha
    container.style.display = 'flex';
    container.style.justifyContent = 'flex-end';
    container.style.alignItems = 'center';
    container.style.gap = '20px';
    container.style.marginTop = '20px';
    container.style.paddingTop = '15px';
    container.style.borderTop = '1px solid #e2e8f0';

    if (!meta || meta.total_items === 0) {
        container.innerHTML = '<div style="color: #64748b; font-size: 0.85rem;">No hay documentos para mostrar.</div>';
        return;
    }

    let inicio = ((meta.current_page - 1) * 10) + 1;
    let fin = Math.min(meta.current_page * 10, meta.total_items);

    // Texto de información
    let html = `<div style="color: #64748b; font-size: 0.85rem;">Mostrando <strong>${inicio}</strong> a <strong>${fin}</strong> de <strong>${meta.total_items}</strong> documentos</div>`;
    
    // Contenedor de los botones (le agregué align-items: center por si los "..." se desalinean)
    html += `<div style="display: flex; gap: 5px; align-items: center;">`;

    // Variables de diseño para los botones
    const btnBase = "padding: 6px 12px; border: 1px solid #cbd5e1; background: white; color: #475569; border-radius: 4px; cursor: pointer; font-size: 0.85rem; font-weight: 500; transition: all 0.2s;";
    const btnActive = "padding: 6px 12px; border: 1px solid #0f172a; background: #0f172a; color: white; border-radius: 4px; font-size: 0.85rem; font-weight: 600;";
    const btnDisabled = "padding: 6px 12px; border: 1px solid #e2e8f0; background: #f8fafc; color: #94a3b8; border-radius: 4px; cursor: not-allowed; font-size: 0.85rem;";
    const spanEllipsis = "padding: 6px 4px; color: #94a3b8; font-size: 0.85rem; font-weight: 600;";

    // Botón "Anterior"
    if (meta.has_prev) {
        html += `<button style="${btnBase}" onmouseover="this.style.background='#f1f5f9'" onmouseout="this.style.background='white'" onclick="cargarTablaCartas(${meta.current_page - 1})"><i class="fas fa-chevron-left"></i></button>`;
    } else {
        html += `<button style="${btnDisabled}" disabled><i class="fas fa-chevron-left"></i></button>`;
    }

    // --- LÓGICA DE VENTANA DESLIZANTE (Para evitar botones infinitos) ---
    let startPage = Math.max(1, meta.current_page - 2);
    let endPage = Math.min(meta.total_pages, meta.current_page + 2);

    // Ajuste para mantener siempre 5 botones visibles si es posible
    if (endPage - startPage < 4) {
        if (startPage === 1) {
            endPage = Math.min(5, meta.total_pages);
        } else if (endPage === meta.total_pages) {
            startPage = Math.max(1, meta.total_pages - 4);
        }
    }

    // Botón 1 y puntos suspensivos iniciales (Si la ventana está muy adelante)
    if (startPage > 1) {
        html += `<button style="${btnBase}" onmouseover="this.style.background='#f1f5f9'" onmouseout="this.style.background='white'" onclick="cargarTablaCartas(1)">1</button>`;
        if (startPage > 2) {
            html += `<span style="${spanEllipsis}">...</span>`;
        }
    }

    // Botones numéricos de la ventana central
    for (let i = startPage; i <= endPage; i++) {
        if (i === meta.current_page) {
            html += `<button style="${btnActive}">${i}</button>`;
        } else {
            html += `<button style="${btnBase}" onmouseover="this.style.background='#f1f5f9'" onmouseout="this.style.background='white'" onclick="cargarTablaCartas(${i})">${i}</button>`;
        }
    }

    // Puntos suspensivos finales y botón de la última página (Si la ventana no ha llegado al final)
    if (endPage < meta.total_pages) {
        if (endPage < meta.total_pages - 1) {
            html += `<span style="${spanEllipsis}">...</span>`;
        }
        html += `<button style="${btnBase}" onmouseover="this.style.background='#f1f5f9'" onmouseout="this.style.background='white'" onclick="cargarTablaCartas(${meta.total_pages})">${meta.total_pages}</button>`;
    }
    // ------------------------------------------------------------------

    // Botón "Siguiente"
    if (meta.has_next) {
        html += `<button style="${btnBase}" onmouseover="this.style.background='#f1f5f9'" onmouseout="this.style.background='white'" onclick="cargarTablaCartas(${meta.current_page + 1})"><i class="fas fa-chevron-right"></i></button>`;
    } else {
        html += `<button style="${btnDisabled}" disabled><i class="fas fa-chevron-right"></i></button>`;
    }

    html += `</div>`;
    container.innerHTML = html;
}

// =====================================================================
// LÓGICA DEL VISOR DE PDF
// =====================================================================
// IVARGAS - 11/07/2026
// =====================================
async function abrirVisorPDF(rutaPDF, tituloCarta) {
    if (!rutaPDF || rutaPDF === 'null') {
        alert("El archivo PDF no se encuentra disponible.");
        return;
    }

    document.getElementById('tituloVisorPDF').innerHTML = `<i class="far fa-file-pdf" style="color: #ef4444; margin-right: 8px;"></i> ${tituloCarta}`;
    document.getElementById('pdfLoadingSpinner').style.display = 'block';
    document.getElementById('modalVisorPDF').classList.add('active');

    try {
        const response = await fetch(rutaPDF);
        const data = await response.json();

        if (!response.ok || !data.exito) {
            throw new Error(data.error || 'No se pudo obtener la URL del documento.');
        }

        const signedUrl = data.url;
        document.getElementById('btnDescargarPDF').href = signedUrl;
        document.getElementById('iframePDF').src = signedUrl;
    } catch (error) {
        console.error('Error al obtener documento:', error);
        document.getElementById('pdfLoadingSpinner').style.display = 'none';
        alert('No se pudo cargar el documento. Intente nuevamente.');
        document.getElementById('modalVisorPDF').classList.remove('active');
    }
}
// =====================================

function cerrarVisorPDF() {
    document.getElementById('modalVisorPDF').classList.remove('active');
    // Limpiamos el iframe por seguridad y rendimiento de memoria
    setTimeout(() => { document.getElementById('iframePDF').src = ''; }, 300);
}

// =====================================================================
// LÓGICA DE LA PESTAÑA DE HILOS / EXPEDIENTES
// =====================================================================

// 1. Buscador Inteligente para Hilos
function mostrarOpcionesHilo() {
    filtrarOpcionesHilo();
}

function filtrarOpcionesHilo() {
    const texto = document.getElementById('filtro_hilo').value.toLowerCase();
    const contenedor = document.getElementById('lista_resultados_hilo');
    
    if (!contenedor) return;

    if (texto.trim() === '') {
        contenedor.style.display = 'none';
        return;
    }

    contenedor.style.display = 'block';
    contenedor.innerHTML = '';
    
    const cartasFiltradas = cartasGlobalesBD.filter(c => 
        c.numero_carta.toLowerCase().includes(texto) || 
        c.asunto.toLowerCase().includes(texto)
    ).slice(0, 10); 

    if(cartasFiltradas.length === 0) {
        contenedor.innerHTML = '<div style="padding: 10px; color: #94a3b8; font-size: 0.85rem; text-align: center;">No hay coincidencias</div>';
        return;
    }

    cartasFiltradas.forEach(carta => {
        const item = document.createElement('div');
        item.style.cssText = "padding: 10px; cursor: pointer; border-bottom: 1px solid #f1f5f9; font-size: 0.85rem; color: #334155; transition: background 0.2s;";
        item.innerHTML = `<strong style="color: #0f172a;">${carta.numero_carta}</strong><br><span style="color: #64748b;">${carta.asunto}</span>`;
        
        item.onmouseover = () => item.style.backgroundColor = '#f8fafc';
        item.onmouseout = () => item.style.backgroundColor = 'transparent';
        
        item.onclick = () => {
            document.getElementById('filtro_hilo').value = carta.numero_carta;
            document.getElementById('hilo_carta_id').value = carta.id;
            contenedor.style.display = 'none';
        };
        
        contenedor.appendChild(item);
    });
}

// Agregar al EventListener global de clics para cerrar esta lista también
document.addEventListener('click', function(e) {
    const containerHilo = document.getElementById('contenedor-filtro-hilo');
    const listaHilo = document.getElementById('lista_resultados_hilo');
    if (containerHilo && listaHilo && !containerHilo.contains(e.target)) {
        listaHilo.style.display = 'none';
    }
});


// 2. Trazabilidad: Obtener y dibujar la línea de tiempo
async function rastrearExpediente() {
    const cartaId = document.getElementById('hilo_carta_id').value;
    const timelineContainer = document.getElementById('contenedor_timeline');
    
    if (!cartaId) {
        alert("Por favor, selecciona una carta de la lista sugerida.");
        return;
    }

    timelineContainer.innerHTML = '<div style="text-align: center; padding: 20px;"><i class="fas fa-spinner fa-spin"></i> Rastreando historial...</div>';

    try {
        // Llamamos al backend para que nos arme la rama completa
        const response = await fetch(`/api/cartas/hilo/${cartaId}`);
        const result = await response.json();

        if (result.exito) {
            timelineContainer.innerHTML = '';
            const hilo = result.datos; // Array ordenado cronológicamente

            if (hilo.length === 0) {
                timelineContainer.innerHTML = '<div style="color: red;">No se encontró información.</div>';
                return;
            }

            // Actualizamos el resumen izquierdo
            document.getElementById('resumen_expediente').style.display = 'block';
            document.getElementById('resumen_inicio').textContent = hilo[0].numero_carta;
            document.getElementById('resumen_total').textContent = hilo.length;

            // Dibujamos cada ítem de la línea de tiempo
            hilo.forEach(carta => {
                let colorMarker = carta.tipo === 'RECIBIDA' ? 'received' : 'emitted';
                let iconMarker = carta.tipo === 'RECIBIDA' ? 'fa-arrow-down' : 'fa-arrow-up';
                
                let badgeFlujo = carta.tipo === 'RECIBIDA' 
                    ? '<span class="crt-badge crt-badge-entrada">RECIBIDA</span>'
                    : '<span class="crt-badge crt-badge-salida">EMITIDA</span>';
                
                let badgeEstado = carta.estado === 'PENDIENTE'
                    ? '<span class="crt-badge crt-badge-pendiente" style="margin-left: 5px;">PENDIENTE</span>'
                    : `<span class="crt-badge crt-badge-atendida" style="margin-left: 5px;">${carta.estado}</span>`;

                timelineContainer.innerHTML += `
                    <div class="crt-timeline-item">
                        <div class="crt-timeline-marker ${colorMarker}"><i class="fas ${iconMarker}"></i></div>
                        <div class="crt-timeline-content">
                            <div class="crt-timeline-header">
                                <span style="color: var(--crt-accent); font-weight: 600; font-size: 1.05rem;">${carta.numero_carta}</span>
                                <span style="color: var(--crt-text-muted); font-size: 0.85rem;">${carta.fecha}</span>
                            </div>
                            <p style="margin: 0 0 8px 0; font-size: 0.95rem; color: var(--crt-text-main);"><strong>Asunto:</strong> ${carta.asunto}</p>
                            <div style="display: flex; justify-content: space-between; align-items: center;">
                                <div>${badgeFlujo} ${badgeEstado}</div>
                                <!-- Inyectamos tu maravilloso visor de PDF directo en la línea de tiempo -->
                                <button onclick="abrirVisorPDF('${carta.ruta_pdf}', '${carta.numero_carta}')" class="crt-btn" style="padding: 4px 10px; font-size: 0.75rem; background: transparent; color: #3b82f6; border: 1px solid #cbd5e1;">
                                    <i class="fas fa-eye"></i> Leer PDF
                                </button>
                            </div>
                        </div>
                    </div>
                `;
            });

        } else {
            timelineContainer.innerHTML = `<div style="color: red;">Error: ${result.error}</div>`;
        }
    } catch (error) {
        console.error(error);
        timelineContainer.innerHTML = '<div style="color: red;">Error de conexión.</div>';
    }
}


// =========================================================
// FUNCIONES DEL MODAL DE EDICIÓN
// =========================================================
let cartasSeleccionadasChipsEditar = [];

// Convierte cualquier fecha a AAAA-MM-DD, que es lo único que acepta <input type="date">
function aFechaISO(valor) {
    if (!valor || valor === '-') return '';
    const v = String(valor).trim();
 
    // Ya viene bien: 2026-09-15
    if (/^\d{4}-\d{2}-\d{2}/.test(v)) return v.substring(0, 10);
 
    // Formato de pantalla: 15-09-2026  o  15/09/2026
    const m = v.match(/^(\d{2})[-\/](\d{2})[-\/](\d{4})$/);
    if (m) return `${m[3]}-${m[2]}-${m[1]}`;
 
    return '';
}
 
function abrirModalEditarCarta(cartaId) {
    const modal = document.getElementById('modalEditarCarta');
    modal.style.display = 'flex';
    document.getElementById('formEditarCarta').reset();
    document.getElementById('input_id_editar').value = cartaId;
 
    // Limpiar chips del modal de edición
    cartasSeleccionadasChipsEditar = [];
    actualizarVistaChipsEditar();
 
    document.getElementById('input_numero_carta_editar').value = "Cargando...";
    document.getElementById('input_asunto_editar').value = "Cargando...";
 
    fetch(`/api/cartas/detalle/${cartaId}`)
        .then(res => res.json())
        .then(data => {
            if (data.exito && data.datos) {
                const carta = data.datos;
 
                // 👀 Útil mientras pruebas: muestra TODO lo que devuelve el backend
                console.log('Detalle de carta recibido:', carta);
 
                document.getElementById('input_numero_carta_editar').value = carta.numero_carta || '';
                document.getElementById('input_asunto_editar').value = carta.asunto || '';
 
                // ---------- FECHAS ----------
                // Usa la clave nueva (fecha_input) y, si no existe, convierte la de pantalla
                document.getElementById('input_fecha_editar').value =
                    carta.fecha_input || aFechaISO(carta.fecha) || aFechaISO(carta.fecha_emision) || aFechaISO(carta.fecha_recepcion);
 
                document.getElementById('input_fecha_limite_editar').value =
                    carta.fecha_limite_input || aFechaISO(carta.fecha_limite);
 
                document.getElementById('input_tipo_editar').value = carta.tipo || '';
                document.getElementById('input_estado_editar').value = carta.estado || 'PENDIENTE';
 
                // ---------- REFERENCIAS (CHIPS) ----------
                const refs = carta.referencias || carta.referencias_pasadas || [];
                refs.forEach(ref => {
                    let obj = ref;
 
                    // Si el backend manda solo el ID o solo el número, lo buscamos en la lista global
                    if (typeof ref !== 'object') {
                        obj = (cartasGlobalesBD || []).find(c => c.id == ref || c.numero_carta == ref);
                    }
                    // Si manda un objeto sin numero_carta, lo completamos
                    else if (!ref.numero_carta) {
                        obj = (cartasGlobalesBD || []).find(c => c.id == ref.id) || ref;
                    }
 
                    if (obj && obj.id) {
                        // Evitamos el alert de "no puede referenciarse a sí misma" al precargar
                        if (obj.id == cartaId) return;
                        if (cartasSeleccionadasChipsEditar.some(c => c.id === obj.id)) return;
                        cartasSeleccionadasChipsEditar.push(obj);
                    }
                });
                actualizarVistaChipsEditar();
 
            } else {
                alert("No se pudieron cargar los datos de la carta.");
                cerrarModalEditarCarta();
            }
        })
        .catch(err => {
            console.error("Error al cargar datos para editar:", err);
            alert("Error de conexión al intentar cargar los datos.");
            cerrarModalEditarCarta();
        });
}

function cerrarModalEditarCarta() {
    document.getElementById('modalEditarCarta').style.display = 'none';
    document.getElementById('formEditarCarta').reset();
    
    // Limpiar chips
    cartasSeleccionadasChipsEditar = [];
    actualizarVistaChipsEditar();
    
    const listaResultados = document.getElementById('lista_resultados_cartas_editar');
    if(listaResultados) listaResultados.style.display = 'none';
}

function ejecutarGuardarEdicion(event) {
    const cartaId = document.getElementById('input_id_editar').value;
    guardarEdicionCarta(event, cartaId);
    return false;
}

// --- FUNCIONES DE CHIPS PARA EL MODAL DE EDICIÓN ---
function agregarChipReferenciaEditar(carta) {
    // Evitar que el usuario se referencie a sí mismo
    const idActual = document.getElementById('input_id_editar').value;
    if (carta.id == idActual) {
        alert("Una carta no puede referenciarse a sí misma.");
        return;
    }

    if (cartasSeleccionadasChipsEditar.some(c => c.id === carta.id)) return;
    cartasSeleccionadasChipsEditar.push(carta);
    actualizarVistaChipsEditar();
}

function eliminarChipReferenciaEditar(id) {
    cartasSeleccionadasChipsEditar = cartasSeleccionadasChipsEditar.filter(c => c.id !== id);
    actualizarVistaChipsEditar();
    filtrarOpcionesBuscadorEditar();
}

function actualizarVistaChipsEditar() {
    const contenedorChips = document.getElementById('contenedor-chips_editar');
    const inputOculto = document.getElementById('carta_referencia_id_editar');
    contenedorChips.innerHTML = '';
    
    cartasSeleccionadasChipsEditar.forEach(carta => {
        const chip = document.createElement('div');
        chip.style.cssText = "display: inline-flex; align-items: center; background-color: #fef3c7; color: #b45309; border: 1px solid #fde68a; font-size: 0.80rem; padding: 4px 10px; border-radius: 16px; font-weight: 600;";
        chip.innerHTML = `
            ${carta.numero_carta}
            <i class="fas fa-times" style="margin-left: 8px; cursor: pointer; color: #92400e;" onclick="eliminarChipReferenciaEditar(${carta.id})" title="Quitar"></i>
        `;
        contenedorChips.appendChild(chip);
    });

    const idsString = cartasSeleccionadasChipsEditar.map(c => c.id).join(',');
    inputOculto.value = idsString;
}

// --- BUSCADOR DEL MODAL DE EDICIÓN ---
function mostrarOpcionesBuscadorEditar() {
    const contenedor = document.getElementById('lista_resultados_cartas_editar');
    if(contenedor) {
        contenedor.style.display = 'block';
        filtrarOpcionesBuscadorEditar();
    }
}

function filtrarOpcionesBuscadorEditar() {
    const texto = document.getElementById('buscador_referencia_editar').value.toLowerCase();
    const idActual = document.getElementById('input_id_editar').value; // Para evitar que se busque a sí misma
    
    const cartasFiltradas = cartasGlobalesBD.filter(c => 
        (c.numero_carta.toLowerCase().includes(texto) || c.asunto.toLowerCase().includes(texto)) &&
        c.id != idActual // Excluye la carta que se está editando
    );
    renderizarListaBuscadorEditar(cartasFiltradas);
}

function renderizarListaBuscadorEditar(listaCartas) {
    const contenedor = document.getElementById('lista_resultados_cartas_editar');
    if (!contenedor) return;
    
    contenedor.innerHTML = '';
    
    if(listaCartas.length === 0) {
        contenedor.innerHTML = '<div style="padding: 10px; color: #94a3b8; font-size: 0.85rem; text-align: center;">No hay coincidencias</div>';
        return;
    }

    listaCartas.forEach(carta => {
        if (cartasSeleccionadasChipsEditar.some(c => c.id === carta.id)) return;

        const item = document.createElement('div');
        item.style.cssText = "padding: 10px; cursor: pointer; border-bottom: 1px solid #f1f5f9; font-size: 0.85rem; color: #334155; transition: background 0.2s;";
        item.innerHTML = `<strong style="color: #0f172a;">${carta.numero_carta}</strong><br><span style="color: #64748b;">${carta.asunto}</span>`;
        
        item.onmouseover = () => item.style.backgroundColor = '#f8fafc';
        item.onmouseout = () => item.style.backgroundColor = 'transparent';
        
        item.onclick = () => {
            agregarChipReferenciaEditar(carta);
            document.getElementById('buscador_referencia_editar').value = ''; 
            contenedor.style.display = 'none';
        };
        
        contenedor.appendChild(item);
    });
}

// Actualizamos el EventListener Global para cerrar la lista del modal de edición al hacer clic fuera
document.addEventListener('click', function(e) {
    // Para el modal de Registro
    const containerModal = document.getElementById('contenedor-buscador');
    const listaModal = document.getElementById('lista_resultados_cartas');
    if (containerModal && listaModal && !containerModal.contains(e.target)) {
        listaModal.style.display = 'none';
    }

    // Para el modal de Edición
    const containerModalEditar = document.getElementById('contenedor-buscador_editar');
    const listaModalEditar = document.getElementById('lista_resultados_cartas_editar');
    if (containerModalEditar && listaModalEditar && !containerModalEditar.contains(e.target)) {
        listaModalEditar.style.display = 'none';
    }

    // Para la barra principal (Tu código existente en la sección 5)
    const containerFiltro = document.getElementById('contenedor-filtro-buscador');
    const listaFiltro = document.getElementById('lista_resultados_filtro');
    if (containerFiltro && listaFiltro && !containerFiltro.contains(e.target)) {
        listaFiltro.style.display = 'none';
    }
});


/* ==========================================
   LÓGICA DE PRODUCCIÓN
========================================== */
window.datosLimpiosParaSubir = [];
window.destinoSubida = '/cargar_produccion_csv';
window.origenSubida = null;
 
const TAM_LOTE_CSV = 3000;
 
 
function abrirModalSubida() {
    document.getElementById('archivo-produccion-modal').value = "";
 
    const filenameSpan = document.getElementById('prod-modal-filename');
    filenameSpan.innerText = "Ningún archivo seleccionado";
    filenameSpan.classList.remove('active');
 
    document.getElementById('prod-modal-filas-info').innerText = "";
    document.getElementById('thead-preview-csv').innerHTML = "";
    document.getElementById('tbody-preview-csv').innerHTML = "";
 
    document.getElementById('btn-confirmar-modal').disabled = true;
    document.getElementById('prod-modal-csv').style.display = 'flex';
 
    window.datosLimpiosParaSubir = [];
    window.destinoSubida = '/cargar_produccion_csv';
    window.origenSubida = null;
}
 
 
function manejarSubidaArchivo(input) {
    const file = input.files[0];
    if (!file) return;
 
    const extension = file.name.split('.').pop().toLowerCase();
    if (extension !== 'csv') {
        alert("Por favor, seleccione un archivo .csv");
        abrirModalSubida();
        return;
    }
 
    const filenameSpan = document.getElementById('prod-modal-filename');
    filenameSpan.innerText = file.name;
    filenameSpan.classList.add('active');
 
    const reader = new FileReader();
    reader.onload = function (e) {
        procesarPrevisualizacionCSV(e.target.result);
        document.getElementById('btn-confirmar-modal').disabled =
            window.datosLimpiosParaSubir.length === 0;
    };
    reader.readAsText(file, 'UTF-8');
}
 
 
/* --------------------------------------------------------------------------
   Separa una línea respetando el texto entre comillas.
   "AV. LIMA, 123";"RODRIGUEZ, JULIO"  ->  ['AV. LIMA, 123', 'RODRIGUEZ, JULIO']
   -------------------------------------------------------------------------- */
function partirLineaCSV(linea, separador) {
    const celdas = [];
    let actual = "";
    let dentroComillas = false;
 
    for (let i = 0; i < linea.length; i++) {
        const caracter = linea[i];
 
        if (caracter === '"') {
            // Dos comillas seguidas dentro del texto = una comilla literal
            if (dentroComillas && linea[i + 1] === '"') {
                actual += '"';
                i++;
            } else {
                dentroComillas = !dentroComillas;
            }
        } else if (caracter === separador && !dentroComillas) {
            celdas.push(actual);
            actual = "";
        } else {
            actual += caracter;
        }
    }
    celdas.push(actual);
 
    return celdas.map(c => c.trim());
}
 
 
/** Deja el encabezado comparable: sin comillas, sin espacios dobles, en mayúsculas. */
function normalizarEncabezado(texto) {
    return String(texto || "")
        .replace(/["']/g, "")
        .replace(/\s+/g, " ")
        .trim()
        .toUpperCase();
}
 
 
/** Elige el separador contando cuál aparece más veces fuera de comillas. */
function detectarSeparador(linea) {
    let comas = 0, puntoComas = 0, dentroComillas = false;
 
    for (const c of linea) {
        if (c === '"') dentroComillas = !dentroComillas;
        else if (!dentroComillas && c === ',') comas++;
        else if (!dentroComillas && c === ';') puntoComas++;
    }
    return puntoComas > comas ? ';' : ',';
}
 
 
function procesarPrevisualizacionCSV(csvString) {
    const lineas = csvString.split(/\r\n|\n/).filter(l => l.trim() !== '');
    if (lineas.length === 0) return;
 
    // ----------------------------------------------------------------------
    // 1. DICCIONARIOS DE EQUIVALENCIAS
    // ----------------------------------------------------------------------
    const formatoOriginal = {
        "SUMINISTRO": "suministro", "CICLO": "ciclo", "LOCALIDAD": "localidad",
        "URBA": "urba", "CALLE2": "calle", "NROMUNI": "nromuni",
        "OPERARIO": "operario_csv", "FECHA INI EJECUCION": "fecha_inicio",
        "HORA INI": "hora_ini", "FECHA EJECUCION": "fecha_fin", "HORA": "hora_fin",
        "ACTIVIDAD": "actividad", "ESTE": "este", "NORTE": "norte",
        "LATITUD": "latitud", "LONGITUD": "longitud",
        "CODIGO INSPECCION PERDIDAS": "cod_perd",
 
        "FECHA INI DIG": "fecha_ini_dig",
        "FECHA INICIO DIG": "fecha_ini_dig",
        "FECHA INI DIGITACION": "fecha_ini_dig",
        "FECHA INI DIGITACIÓN": "fecha_ini_dig",
        "FECHA FIN DIG": "fecha_fin_dig",
        "FECHA FIN DIGITACION": "fecha_fin_dig",
        "FECHA FIN DIGITACIÓN": "fecha_fin_dig",
        "NOMBRE ANALISTA": "analista",
        "ANALISTA": "analista"
    };
 
    const formatoLecturas = {
        "CLICODFAC": "suministro", "CICLO": "ciclo", "URBANIZAC": "urba",
        "CALLE": "calle", "CLIMUNRO": "nromuni", "NOMBRE OPERADOR": "operario_csv",
        "FECLEC": "fecha_inicio", "HORALEC": "hora_ini",
        "TIPO LECTURA TP": "actividad", "LECTURAID": "cod_perd",
        "LATITUD": "latitud", "LONGITUD": "longitud"
    };
 
    const formatoCatastroDig = {
        "DIGITADOR": "analista",
        "NOMBRE DIGITADOR": "analista",
        "ANALISTA": "analista",
 
        "FECHA": "fecha_dig",
        "FECHA DIGITACION": "fecha_dig",
        "FECHA DIGITACIÓN": "fecha_dig",
        "FECHA DIG": "fecha_dig",
 
        "CODIGO CLIENTE": "suministro",
        "CÓDIGO CLIENTE": "suministro",
        "CODIGO_CLIENTE": "suministro",
        "CLICODFAC": "suministro",
 
        "COD CAT NUEVO CLIENTE": "cod_catastral",
        "CÓD CAT NUEVO CLIENTE": "cod_catastral",
        "COD CAT NUEVO": "cod_catastral",
        "CODIGO CATASTRAL NUEVO CLIENTE": "cod_catastral",
        "COD CATASTRAL": "cod_catastral"
    };
 
    let indiceCabecera = -1;
    let mapeoColumnas = {};
    let formatoDetectado = null;
    let diccionarioActivo = null;
    let separador = ',';
    let destino = '/cargar_produccion_csv';
    let origen = null;
 
    // ----------------------------------------------------------------------
    // 2. DETECCIÓN AUTOMÁTICA DEL FORMATO
    // ----------------------------------------------------------------------
    let encabezadosLeidos = [];
 
    for (let i = 0; i < Math.min(lineas.length, 20); i++) {
        const sep = detectarSeparador(lineas[i]);
        const celdas = partirLineaCSV(lineas[i], sep).map(normalizarEncabezado);
 
        if (celdas.includes("SUMINISTRO") && celdas.includes("OPERARIO")) {
            formatoDetectado = "ORIGINAL (Inspecciones/Catastro)";
            diccionarioActivo = formatoOriginal;
        }
        else if (celdas.includes("CLICODFAC") && celdas.includes("NOMBRE OPERADOR")) {
            formatoDetectado = "NUEVO (Lecturas)";
            diccionarioActivo = formatoLecturas;
        }
        else if (celdas.includes("DIGITADOR") &&
                 celdas.some(c => c.includes("CODIGO CLIENTE") ||
                                  c.includes("CÓDIGO CLIENTE") ||
                                  c.includes("COD CAT"))) {
            formatoDetectado = "DIGITACIÓN DE CATASTRO";
            diccionarioActivo = formatoCatastroDig;
            destino = '/cargar_digitacion_catastro';
            origen = 'CATASTRO';
        }
 
        if (formatoDetectado) {
            indiceCabecera = i;
            separador = sep;
            encabezadosLeidos = celdas;
 
            celdas.forEach((nombreColumna, index) => {
                if (diccionarioActivo[nombreColumna] && mapeoColumnas[index] === undefined) {
                    mapeoColumnas[index] = diccionarioActivo[nombreColumna];
                }
            });
            break;
        }
    }
 
    if (indiceCabecera === -1) {
        alert("Error: El archivo no coincide con ninguno de los formatos permitidos.\n\n"
            + "Se esperan las columnas:\n"
            + "  • SUMINISTRO y OPERARIO  (producción de campo)\n"
            + "  • CLICODFAC y NOMBRE OPERADOR  (lecturas)\n"
            + "  • DIGITADOR y CODIGO CLIENTE  (digitación de catastro)");
        abrirModalSubida();
        return;
    }
 
    // Aviso en consola cuando dos columnas comparten destino: es lo que
    // provocaba que una vacía borrara a la que sí traía el dato.
    const destinos = Object.values(mapeoColumnas);
    const repetidos = destinos.filter((d, i) => destinos.indexOf(d) !== i);
    if (repetidos.length) {
        console.warn('⚠️ [CSV] Hay columnas que apuntan al mismo campo:',
                     [...new Set(repetidos)],
                     '· Se conservará el primer valor que venga con contenido.');
    }
 
    window.destinoSubida = destino;
    window.origenSubida = origen;
 
    const thead = document.getElementById('thead-preview-csv');
    const tbody = document.getElementById('tbody-preview-csv');
    thead.innerHTML = "";
    tbody.innerHTML = "";
    window.datosLimpiosParaSubir = [];
 
    // ----------------------------------------------------------------------
    // 3. CABECERAS DE LA PREVISUALIZACIÓN (sin repetir destinos)
    // ----------------------------------------------------------------------
    const columnasEncontradas = [...new Set(Object.values(mapeoColumnas))];
    const trHead = document.createElement('tr');
 
    columnasEncontradas.forEach(col => {
        const th = document.createElement('th');
        th.innerText = col.toUpperCase();
        if (['fecha_ini_dig', 'fecha_fin_dig', 'analista', 'fecha_dig', 'cod_catastral'].includes(col)) {
            th.style.background = '#ecfdf5';
            th.style.color = '#047857';
        }
        trHead.appendChild(th);
    });
    thead.appendChild(trHead);
 
    // ----------------------------------------------------------------------
    // 4. EXTRAER LOS DATOS
    // ----------------------------------------------------------------------
    const lineasDatos = lineas.slice(indiceCabecera + 1);
    const MAX_PREVIEW = 200;
    let dibujadas = 0;
    let conDatosDigitacion = 0;
    let descartadasSinDigitar = 0;
 
    for (let i = 0; i < lineasDatos.length; i++) {
        const columnas = partirLineaCSV(lineasDatos[i], separador)
            .map(c => c.replace(/^["']|["']$/g, "").trim());
 
        if (columnas.join('') === '') continue;
 
        const primeraNormalizada = normalizarEncabezado(columnas[0]);
        if (['SUMINISTRO', 'CLICODFAC', 'DIGITADOR'].includes(primeraNormalizada)) continue;
 
        // ------------------------------------------------------------------
        // 🔑 LA CORRECCIÓN: un valor vacío no sobrescribe uno con contenido
        // ------------------------------------------------------------------
        const filaDataObjeto = {};
        Object.keys(mapeoColumnas).forEach(idx => {
            const campo = mapeoColumnas[idx];
            const valor = (columnas[idx] || "").trim();
 
            if (valor !== "" || filaDataObjeto[campo] === undefined) {
                filaDataObjeto[campo] = valor;
            }
        });
 
        // El formato de Lecturas no trae fecha/hora de fin: se clonan
        if (formatoDetectado.includes("NUEVO")) {
            filaDataObjeto["fecha_fin"] = filaDataObjeto["fecha_inicio"];
            filaDataObjeto["hora_fin"] = filaDataObjeto["hora_ini"];
        }
 
        // Si no vino el código de cliente, se usa el catastral
        if (!filaDataObjeto["suministro"] && filaDataObjeto["cod_catastral"]) {
            filaDataObjeto["suministro"] = filaDataObjeto["cod_catastral"];
        }
 
        if (origen === 'CATASTRO') {
            const tieneFecha = !!filaDataObjeto["fecha_dig"];
            const tieneDigitador = !!filaDataObjeto["analista"];
 
            if (!tieneFecha || !tieneDigitador) {
                descartadasSinDigitar++;
                continue;                      // no se envía
            }
        }
 
        if (filaDataObjeto["analista"] || filaDataObjeto["fecha_ini_dig"] || filaDataObjeto["fecha_dig"]) {
            conDatosDigitacion++;
        }
 
        window.datosLimpiosParaSubir.push(filaDataObjeto);
 
        if (dibujadas < MAX_PREVIEW) {
            const trBody = document.createElement('tr');
            columnasEncontradas.forEach(col => {
                const td = document.createElement('td');
                td.innerText = filaDataObjeto[col] || "";
                trBody.appendChild(td);
            });
            tbody.appendChild(trBody);
            dibujadas++;
        }
    }

    // ----------------------------------------------------------------------
    // 5. DIAGNÓSTICO EN CONSOLA
    // ----------------------------------------------------------------------
    console.log('📄 [CSV] Formato:', formatoDetectado,
                '| Separador:', separador === ';' ? 'punto y coma' : 'coma');
    console.log('📄 [CSV] Encabezados leídos:', encabezadosLeidos);
    console.log('📄 [CSV] Mapeo columna → campo:', mapeoColumnas);
    console.log('📄 [CSV] Primera fila que se enviará:', window.datosLimpiosParaSubir[0]);
    if (descartadasSinDigitar > 0) {
        console.log(`📄 [CSV] ${descartadasSinDigitar} filas sin digitar: no se envían.`);
    }
 
    // ----------------------------------------------------------------------
    // 6. RESUMEN BAJO LA TABLA
    // ----------------------------------------------------------------------
    const total = window.datosLimpiosParaSubir.length;
    const info = document.getElementById('prod-modal-filas-info');
 
    const destinoTexto = origen === 'CATASTRO'
        ? 'Se cargará en <b>Digitación de Catastro</b>. No modifica la producción de campo.'
        : 'Se cargará en <b>Producción</b>.';
 
    let extra = '';
    if (origen === 'CATASTRO') {
        const ejemplo = window.datosLimpiosParaSubir[0]?.fecha_dig || '';
        extra = ejemplo ? ` · Primera fecha: <b>${ejemplo}</b>` : '';
        if (descartadasSinDigitar > 0) {
            extra += ` · <b>${descartadasSinDigitar}</b> predios aún sin digitar (no se suben)`;
        }
    } else if (columnasEncontradas.includes('analista')) {
        extra = ` · Digitación: ${conDatosDigitacion} filas con analista`;
    } else if (formatoDetectado.includes("ORIGINAL")) {
        extra = ` · ⚠️ Sin columnas de digitación`;
    }
 
    info.innerHTML = `Formato: <b>${formatoDetectado}</b> | Se subirán <b>${total}</b> filas${extra}`
                   + `<div style="margin-top:4px; color:#475569;">${destinoTexto}</div>`;
}
 
 
function cerrarModalCsv() {
    document.getElementById('prod-modal-csv').style.display = 'none';
}
 
 
/* --------------------------------------------------------------------------
   SUBIDA POR LOTES
   Cada lote viaja en su propia petición. El servidor decide fila por fila
   si toca insertarla o completar el registro que ya existe.
   -------------------------------------------------------------------------- */
async function confirmarSubidaCsv() {
    const btn = document.getElementById('btn-confirmar-modal');
    const btnTextOriginal = btn.innerHTML;
    const filas = window.datosLimpiosParaSubir;
    const destino = window.destinoSubida || '/cargar_produccion_csv';
 
    if (!filas || filas.length === 0) {
        alert("No hay filas para subir.");
        return;
    }
 
    btn.disabled = true;
 
    const totales = {
        insertados: 0, actualizados: 0, sin_cambios: 0,
        ambiguas: 0, descartadas: 0
    };
    const totalLotes = Math.ceil(filas.length / TAM_LOTE_CSV);
    let ordenFecha = null;
 
    try {
        for (let numeroLote = 0; numeroLote < totalLotes; numeroLote++) {
            const desde = numeroLote * TAM_LOTE_CSV;
            const lote = filas.slice(desde, desde + TAM_LOTE_CSV);
            const avance = Math.round(((numeroLote + 1) / totalLotes) * 100);
 
            btn.innerHTML = `Subiendo ${avance}% (${numeroLote + 1}/${totalLotes})`;
 
            const cuerpo = { filas: lote, sobrescribir: false };
            if (window.origenSubida) cuerpo.origen = window.origenSubida;
 
            const respuesta = await fetch(destino, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(cuerpo)
            });
 
            const data = await respuesta.json().catch(() => ({}));
 
            if (!respuesta.ok || data.status === "error") {
                throw new Error(data.error || `El servidor respondió ${respuesta.status}`);
            }
 
            Object.keys(totales).forEach(k => { totales[k] += (data[k] || 0); });
            if (data.orden_fecha) ordenFecha = data.orden_fecha;
        }
 
        let resumen = `✅ Carga finalizada\n\n`
                    + `Registros nuevos: ${totales.insertados}\n`;
 
        if (totales.actualizados) {
            resumen += `Completados con datos de digitación: ${totales.actualizados}\n`;
        }
        resumen += `Ya estaban cargados: ${totales.sin_cambios}`;
 
        if (ordenFecha) {
            resumen += `\n\nLas fechas se leyeron en formato `
                     + `${ordenFecha === 'MDY' ? 'mm/dd/yyyy' : 'dd/mm/yyyy'}.`;
        }
        if (totales.ambiguas > 0) {
            resumen += `\n\n⚠️ ${totales.ambiguas} filas no se pudieron identificar.`;
        }
        if (totales.descartadas > 0) {
            resumen += `\n${totales.descartadas} filas se descartaron por venir incompletas.`;
        }
 
        alert(resumen);
        cerrarModalCsv();
 
        const inicio = document.getElementById('filtro-prod-inicio');
        if (inicio && inicio.value && typeof generarProduccionSegunModo === 'function') {
            generarProduccionSegunModo();
        }
 
    } catch (error) {
        console.error('Error subiendo el CSV:', error);
        alert(`Hubo un error al guardar la información.\n\n${error.message}\n\n`
            + `Lo procesado hasta ahora sí quedó guardado. `
            + `Puedes volver a subir el mismo archivo, no se duplicará.`);
    } finally {
        btn.innerHTML = btnTextOriginal;
        btn.disabled = false;
    }
}

/* ==========================================
   GENERADOR DE TABLA MATRIZ (PRODUCCIÓN)
========================================== */
// Variable global para que el Panel pueda leer los datos sin volver a consultar al servidor
window.matrizGlobalData = { fechas: [], operarios: [] };

function generarTablaProduccion() {
    const fInicio = document.getElementById('filtro-prod-inicio').value;
    const fFin = document.getElementById('filtro-prod-fin').value;
    const areas = obtenerAreasSeleccionadas();
    const actividad = document.getElementById('filtro-prod-actividad').value;
    const operario = document.getElementById('filtro-prod-operario').value;

    if (!fInicio || !fFin) {
        alert("Por favor, seleccione un rango de fechas.");
        return;
    }

    const btn = document.querySelector('.prod-btn-search');
    btn.innerHTML = `<i class="fas fa-spinner fa-spin"></i> Generando...`;

    fetch('/api/generar_matriz', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        // 🔥 NUEVO: Enviamos el área en el cuerpo de la petición JSON
                body: JSON.stringify({
            fecha_inicio: fInicio, fecha_fin: fFin,
            areas: areas,
            area: areas.length === 1 ? areas[0] : 'TODAS',
            actividad: actividad, operario: operario
        })
    })
    .then(response => response.json())
    .then(data => {
        // 🔥 GUARDAMOS EN MEMORIA GLOBAL
        window.matrizGlobalData.fechas = data.fechas;
        window.matrizGlobalData.operarios = data.operarios;
        
        dibujarMatriz(data.fechas, data.operarios);
        
        // Si el panel estaba abierto, lo cerramos al generar una nueva tabla
        cerrarPanelOperario(); 
        
        btn.innerHTML = `<i class="fas fa-search"></i> <span>Generar Tabla</span>`;
    })
    .catch(err => {
        console.error(err);
        alert("Error al generar la matriz.");
        btn.innerHTML = `<i class="fas fa-search"></i> <span>Generar Tabla</span>`;
    });
}

const ESTADOS_ASISTENCIA = {
    // ---- Presente: debería tener producción ----
    'A':   { nombre: 'Día asistido',                   trabaja: true  },
    'MJ':  { nombre: 'Media jornada',                  trabaja: true  },
    'DT':  { nombre: 'Domingo trabajado',              trabaja: true  },
    'FT':  { nombre: 'Feriado trabajado',              trabaja: true  },
 
    // ---- No debería estar trabajando ----
    'LG':  { nombre: 'Licencia con goce de haber',     trabaja: false },
    'DM':  { nombre: 'Descanso médico',                trabaja: false },
    'V':   { nombre: 'Vacaciones',                     trabaja: false },
    'LSG': { nombre: 'Licencia sin goce de haber',     trabaja: false },
    'F':   { nombre: 'Falta',                          trabaja: false },
    'R':   { nombre: 'Renunció',                       trabaja: false },
    'SU':  { nombre: 'Suspensión perfecta de labores', trabaja: false },
    'CE':  { nombre: 'Cese',                           trabaja: false },
    'FG':  { nombre: 'Feriado ganado',                 trabaja: false },
    'LD':  { nombre: 'Licencia por defunción',         trabaja: false },
    'DC':  { nombre: 'Día compensado',                 trabaja: false },
    'LP':  { nombre: 'Licencia por paternidad',        trabaja: false },
    'TC':  { nombre: 'Término de contrato',            trabaja: false },
 
    // ---- Neutro: aún no es un hecho, no se evalúa ----
    'AP':  { nombre: 'Asistencia proyectada',          trabaja: null  }
};
 
/* Marcar también en domingos y feriados.
   En false por defecto: si el supervisor marca asistencia los domingos por
   costumbre, se encenderían decenas de celdas sin nada que revisar.
   Ojo: DT (domingo trabajado) y FT (feriado trabajado) SÍ se evalúan
   siempre, porque esos estados afirman que la persona trabajó ese día. */
const ALERTAR_EN_NO_LABORABLES = false;
 
/* Por si este archivo se pega antes que el de digitación */
if (typeof escaparAtributo !== 'function') {
    window.escaparAtributo = function (texto) {
        return String(texto || '')
            .replace(/&/g, '&amp;').replace(/"/g, '&quot;')
            .replace(/'/g, '&#39;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
            .replace(/\n/g, '&#10;');
    };
}
 
/** Datos del estado, o null si es una letra que no está en la tabla. */
function infoEstadoAsistencia(estado) {
    const clave = String(estado || '').trim().toUpperCase();
    return ESTADOS_ASISTENCIA[clave] || null;
}
 
 
function dibujarMatriz(fechas, operarios) {
    const thead = document.querySelector('#tabla-produccion thead tr');
    const tbody = document.getElementById('body-tabla-produccion');
 
    operarios.sort((a, b) => a.nombre.localeCompare(b.nombre, 'es', { sensitivity: 'base' }));
 
    const fInicio = document.getElementById('filtro-prod-inicio').value;
    let anioActual = fInicio ? parseInt(fInicio.split('-')[0]) : new Date().getFullYear();
    let mesAnterior = fInicio ? parseInt(fInicio.split('-')[1]) : new Date().getMonth() + 1;
 
    const esDomingoMapa = {};
    const esFeriadoMapa = {};
    let diasLaborables = 0;
 
    const feriadosPeru = {
        "01/01": "Año Nuevo",
        "02/04": "Jueves Santo",  // Dinámico (2026)
        "03/04": "Viernes Santo", // Dinámico (2026)
        "01/05": "Día del Trabajo",
        "07/06": "Día de la Bandera",
        "29/06": "San Pedro y San Pablo",
        "23/07": "Día de la FAP",
        "28/07": "Fiestas Patrias",
        "29/07": "Fiestas Patrias",
        "06/08": "Batalla de Junín",
        "30/08": "Santa Rosa de Lima",
        "08/10": "Combate de Angamos",
        "01/11": "Todos los Santos",
        "08/12": "Inmaculada Concepción",
        "09/12": "Batalla de Ayacucho",
        "25/12": "Navidad"
    };
 
    tbody.innerHTML = '';
    limpiarPieTabla();
 
    // ----------------------------------------------------------------------
    // CABECERA
    // ----------------------------------------------------------------------
    const partesHead = [`<th class="col-sticky-left" title="Nombres y Apellidos">Colaborador</th>`];
 
    fechas.forEach(fecha => {
        const [diaStr, mesStr] = fecha.split('/');
        const mes = parseInt(mesStr);
        if (mes < mesAnterior) anioActual++;
        mesAnterior = mes;
 
        const fechaObj = new Date(anioActual, mes - 1, parseInt(diaStr));
        const esDomingo = fechaObj.getDay() === 0;
        esDomingoMapa[fecha] = esDomingo;
 
        const nombreFeriado = feriadosPeru[`${diaStr}/${mesStr}`];
        const esFeriado = !!nombreFeriado;
        esFeriadoMapa[fecha] = esFeriado;
 
        if (!esDomingo && !esFeriado) diasLaborables++;
 
        const claseExtra = esDomingo ? 'col-domingo' : (esFeriado ? 'col-feriado' : '');
        const tituloCol = esFeriado ? `${fecha} - ${nombreFeriado}` : fecha;
 
        partesHead.push(`<th class="text-center col-dia ${claseExtra}" title="${tituloCol}">${diaStr}</th>`);
    });
 
    if (diasLaborables === 0) diasLaborables = 1;
 
    partesHead.push(`
        <th class="text-center" style="background-color: #f8fafc; min-width: 45px; border-left: 2px solid var(--prod-border); font-size: 0.8rem; color: #64748b;">Pts.</th>
        <th class="text-center" style="background-color: #f8fafc; min-width: 60px; font-size: 0.8rem; color: #64748b;">Base</th>
        <th class="col-sticky-right text-center" style="background-color: #f1f5f9; min-width: 70px; font-size: 0.85rem; color: #475569;">Total (S/)</th>
    `);
    thead.innerHTML = partesHead.join('');
 
    // ----------------------------------------------------------------------
    // FILAS
    // ----------------------------------------------------------------------
    const filas = [];
    let totalDiscrepancias = 0;
 
    operarios.forEach((op, index) => {
        let filaHtml = `<tr id="fila-operario-${index}" class="fila-operario-matriz">
            <td class="col-sticky-left font-bold prod-celda-click" title="Ver detalle de ${escaparAtributo(op.nombre)}" onclick="abrirPanelOperario(${index})">
                <div style="display: flex; justify-content: space-between; align-items: center;">
                    <span style="overflow: hidden; text-overflow: ellipsis; white-space: nowrap;">${op.nombre}</span>
                    <i class="fas fa-chevron-right prod-icon-click"></i>
                </div>
            </td>`;
 
        let puntajeRealCalculado = 0;
 
        fechas.forEach(fecha => {
            const dataDia = op.dias[fecha];
            const esDomingo = esDomingoMapa[fecha];
            const esFeriado = esFeriadoMapa[fecha];
 
            const claseExtra = esDomingo ? 'col-domingo' : (esFeriado ? 'col-feriado' : '');
            const diaLaborable = !esDomingo && !esFeriado;
 
            if (dataDia && dataDia.tipo === "produccion") {
                puntajeRealCalculado += dataDia.ratio;
 
                let claseAlerta = '';
                let tituloCelda = `${fecha}: ${dataDia.ejecutado} regs`;
 
                const info = infoEstadoAsistencia(dataDia.estado_asistencia);
 
                // ----------------------------------------------------------
                // Ejecutó, pero su asistencia dice que no debía trabajar
                // ----------------------------------------------------------
                if (info && info.trabaja === false) {
                    claseAlerta = ' badge-discrepancia';
                    totalDiscrepancias++;
                    tituloCelda = `⚠ Trabajo en un día no laborable para esta persona\n\n`
                        + `${fecha}: ${dataDia.ejecutado} registros ejecutados, `
                        + `pero su asistencia figura como "${dataDia.estado_asistencia} — ${info.nombre}".\n\n`
                        + `O la asistencia está mal registrada, o el trabajo se le atribuyó por error.`;
 
                // ----------------------------------------------------------
                // Ejecutó y nadie marcó su asistencia
                // (solo se evalúa si el backend mandó el dato)
                // ----------------------------------------------------------
                } else if (dataDia.tiene_asistencia === false
                           && (ALERTAR_EN_NO_LABORABLES || diaLaborable)) {
                    claseAlerta = ' badge-discrepancia';
                    totalDiscrepancias++;
                    tituloCelda = `⚠ Trabajo sin asistencia registrada\n\n`
                        + `${fecha}: ${dataDia.ejecutado} registros ejecutados, `
                        + `pero ningún supervisor marcó su asistencia ese día.`;
 
                } else if (info) {
                    // Todo en orden: el tooltip igual informa el estado
                    tituloCelda = `${fecha}: ${dataDia.ejecutado} regs · `
                                + `${dataDia.estado_asistencia} (${info.nombre})`;
                }
 
                const claseBg = dataDia.ratio < 1.0 ? "bg-alerta" : (dataDia.ratio === 1.0 ? "bg-meta" : "bg-sobre");
 
                filaHtml += `<td class="col-dia ${claseExtra}">
                    <div class="prod-badge-mini ${claseBg}${claseAlerta}" title="${escaparAtributo(tituloCelda)}">${dataDia.ratio.toFixed(2)}</div>
                </td>`;
 
            } else if (dataDia && dataDia.tipo === "asistencia") {
                const estado = String(dataDia.estado || '').trim().toUpperCase();
                const info = infoEstadoAsistencia(estado);
                const esFalta = (estado === 'F' || estado === 'LSG');
 
                let claseAlerta = '';
                let tituloCelda = info
                    ? `${fecha}: ${estado} — ${info.nombre}\nRegistrada por el supervisor de ${dataDia.origen}`
                    : `Asistencia origen: Supervisor de ${dataDia.origen}`;
 
                // ----------------------------------------------------------
                // Figura presente, pero no hay nada ejecutado
                // DT y FT se evalúan siempre: afirman que trabajó ese día.
                // ----------------------------------------------------------
                const evaluarEsteDia = ALERTAR_EN_NO_LABORABLES
                                     || diaLaborable
                                     || estado === 'DT' || estado === 'FT';
 
                if (info && info.trabaja === true && evaluarEsteDia) {
                    claseAlerta = ' badge-discrepancia';
                    totalDiscrepancias++;
                    tituloCelda = `⚠ Asistencia sin producción\n\n`
                        + `${fecha}: figura como "${estado} — ${info.nombre}" `
                        + `pero no tiene ningún trabajo registrado en el sistema.\n\n`
                        + `Asistencia registrada por el supervisor de ${dataDia.origen}.`;
                }
 
                filaHtml += `<td class="col-dia text-center ${claseExtra}">
                    <div class="prod-badge-mini badge-asistencia ${esFalta ? 'bg-ausente' : ''}${claseAlerta}" title="${escaparAtributo(tituloCelda)}">${dataDia.estado}</div>
                </td>`;
 
            } else {
                filaHtml += `<td class="col-dia text-center ${claseExtra}"><span class="bg-vacio">-</span></td>`;
            }
        });
 
        const sueldoContrato = op.sueldo_contrato || 0;
        const sueldoPagar = (sueldoContrato / 26) * puntajeRealCalculado;
 
        const rendimiento = puntajeRealCalculado / diasLaborables;
        let bgColorTotal, colorTextoTotal;
 
        if (rendimiento >= 0.95) {
            bgColorTotal = "#f0fdf4"; colorTextoTotal = "#15803d"; // Verde
        } else if (rendimiento >= 0.60) {
            bgColorTotal = "#fefce8"; colorTextoTotal = "#a16207"; // Amarillo
        } else {
            bgColorTotal = "#fef2f2"; colorTextoTotal = "#b91c1c"; // Rojo
        }
 
        filaHtml += `
            <td class="text-center" style="background-color: #f8fafc; border-left: 2px solid var(--prod-border); color: #64748b; font-size: 0.8rem;">${puntajeRealCalculado.toFixed(2)}</td>
            <td class="text-center" style="background-color: #f8fafc; color: #94a3b8; font-size: 0.8rem;">${sueldoContrato.toFixed(0)}</td>
            <td class="col-sticky-right text-center" style="background-color: ${bgColorTotal}; color: ${colorTextoTotal}; font-size: 0.85rem;">${sueldoPagar.toFixed(2)}</td>
        </tr>`;
 
        filas.push(filaHtml);
    });
 
    tbody.innerHTML = filas.join('');
 
    // ----------------------------------------------------------------------
    // Resumen de discrepancias en el pie
    // ----------------------------------------------------------------------
    if (totalDiscrepancias > 0) {
        const tfoot = document.getElementById('foot-tabla-produccion');
        if (tfoot) {
            tfoot.innerHTML = `<tr>
                <td class="col-sticky-left" style="font-weight:700; color:#b45309; font-size:0.78rem;">
                    <i class="fas fa-triangle-exclamation" style="margin-right:4px;"></i>
                    ${totalDiscrepancias} día${totalDiscrepancias > 1 ? 's' : ''} por revisar
                </td>
                <td colspan="${fechas.length + 3}" style="color:#475569; font-size:0.78rem; padding:6px 10px;">
                    Recuadros con borde ámbar: la asistencia y lo ejecutado no coinciden.
                    Pase el cursor sobre uno para ver el detalle.
                </td>
            </tr>`;
        }
    }
 
    console.log(`📊 [MATRIZ] ${operarios.length} colaboradores · ${fechas.length} días · `
              + `${totalDiscrepancias} discrepancias detectadas`);
}

document.addEventListener('DOMContentLoaded', function() {
    cargarAreasSelect();
});

window.listaAreas = [];          // todas las áreas disponibles
window.areasSeleccionadas = [];  // vacío = todas

function cargarAreasSelect() {
    fetch('/api/obtener_areas')
    .then(response => response.json())
    .then(data => {
        if (data.status !== 'success') return;

        window.listaAreas = (data.areas || []).filter(Boolean);
        construirPanelAreas();
        sincronizarAreas();
        llenarSelectAreasModal();
    })
    .catch(err => console.error("❌ Error al cargar las áreas:", err));
}

// ==========================================
// LÓGICA DEL PANEL DIVIDIDO Y MAPAS 
// ==========================================
window.datosDetalleOperario = []; 
window.mapaOperarioInstancia = null;

function abrirPanelOperario(indexOperario) {
    const layout = document.getElementById('prod-split-layout');
    const panel = document.getElementById('prod-side-panel');
    const op = window.matrizGlobalData.operarios[indexOperario];

    if (!op) return;

    // 🔥 AGREGAR AQUÍ: Limpia la selección previa y resalta la fila actual en la matriz
    document.querySelectorAll('.fila-operario-matriz').forEach(fila => fila.classList.remove('fila-activa-matriz'));
    const filaSeleccionada = document.getElementById(`fila-operario-${indexOperario}`);
    if (filaSeleccionada) filaSeleccionada.classList.add('fila-activa-matriz');

    layout.classList.add('panel-open');
    panel.innerHTML = `
        <div class="panel-header" style="padding:15px 20px;">
            <div class="panel-header-info"><h3 style="font-size:1.1rem; font-weight:700;"><i class="fas fa-user-tie" style="color:var(--c-blue); margin-right:6px;"></i>${op.nombre}</h3></div>
            <button class="panel-close-btn" onclick="cerrarPanelOperario()">×</button>
        </div>
        <div style="flex:1; display:flex; flex-direction:column; justify-content:center; align-items:center; color:#64748b;">
            <div class="loader2" style="margin-bottom:15px;"></div>
            <p style="font-size:0.85rem;">Descargando métricas...</p>
        </div>
    `;

    const fInicio = document.getElementById('filtro-prod-inicio').value;
    const fFin = document.getElementById('filtro-prod-fin').value;

    console.log("🚀 [FRONTEND] Pidiendo datos para:", op.nombre, "| Rango:", fInicio, "a", fFin);

    fetch('/api/obtener_detalle_rango_operario', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ id_empleado: op.id, operario_csv: op.nombre_original || op.nombre, fecha_inicio: fInicio, fecha_fin: fFin })
    })
    .then(res => res.json())
    .then(data => {
        if (data.error) throw new Error(data.error);
        
        window.datosDetalleOperario = data.trabajos;
        const cargasAsignadas = data.cargas_asignadas || {};
        
        const diasMap = {};
        window.datosDetalleOperario.forEach((t, i) => {
            const fecha = t["FECHA EJECUCION"] || t["FECHA INI EJECUCION"];
            if(!fecha || fecha.trim() === "") return;
            if(!diasMap[fecha]) diasMap[fecha] = [];
            diasMap[fecha].push(t);
        });

        const fechasOrdenadas = Object.keys(diasMap).sort((a,b) => {
            try {
                const partsA = a.includes('/') ? a.split('/') : a.split('-');
                const partsB = b.includes('/') ? b.split('/') : b.split('-');
                return new Date(partsA[2], partsA[1]-1, partsA[0]) - new Date(partsB[2], partsB[1]-1, partsB[0]);
            } catch(e) { return 0; }
        });

        if (fechasOrdenadas.length === 0) {
            panel.innerHTML = `<div class="panel-header"><div class="panel-header-info"><h3><i class="fas fa-user-tie"></i> ${op.nombre}</h3></div><button class="panel-close-btn" onclick="cerrarPanelOperario()">×</button></div><div style="padding:40px; text-align:center; color:#64748b;"><i class="fas fa-folder-open fa-2x"></i><p>No hay producción registrada.</p></div>`;
            return;
        }

        try {
            const mesesTexto = ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"];
            let htmlListaDias = '';
            
            fechasOrdenadas.forEach((fecha, index) => {
                const trabajosDia = diasMap[fecha];
                let dia = "--", mesIndice = 0;
                if(fecha && (fecha.includes('/') || fecha.includes('-'))) {
                    const partes = fecha.includes('/') ? fecha.split('/') : fecha.split('-');
                    dia = partes[0];
                    mesIndice = parseInt(partes[1], 10) - 1;
                }
                const textoMes = mesesTexto[mesIndice] || "Mes";
                
                let horaInicioGlobal = null, horaFinGlobal = null;
                let totalMinutosEjecucion = 0, ejecucionesValidas = 0;

                trabajosDia.forEach(f => {
                    const hIniStr = f["HORA INI"], hFinStr = f["HORA"];
                    if (hIniStr && hFinStr && hIniStr.trim() !== "" && hFinStr.trim() !== "") {
                        try {
                            const [h1, m1] = hIniStr.trim().split(":").map(Number);
                            const [h2, m2] = hFinStr.trim().split(":").map(Number);
                            if (!isNaN(h1) && !isNaN(m1) && !isNaN(h2) && !isNaN(m2)) {
                                const inicio = new Date(0, 0, 0, h1, m1), fin = new Date(0, 0, 0, h2, m2);
                                if (!horaInicioGlobal || inicio < horaInicioGlobal) horaInicioGlobal = inicio;
                                if (!horaFinGlobal || fin > horaFinGlobal) horaFinGlobal = fin;
                                const duracion = (h2 * 60 + m2) - (h1 * 60 + m1);
                                if (duracion > 0) { totalMinutosEjecucion += duracion; ejecucionesValidas++; }
                            }
                        } catch(errorHora) {}
                    }
                });

                let horasTrabajadasTexto = "0h 0m";
                if (horaInicioGlobal && horaFinGlobal) {
                    const diffMin = Math.floor((horaFinGlobal - horaInicioGlobal) / 60000);
                    horasTrabajadasTexto = `${Math.floor(diffMin / 60)}h ${diffMin % 60}m`;
                }
                let promMin = ejecucionesValidas > 0 ? Math.round(totalMinutosEjecucion / ejecucionesValidas) : 0;
                const promTexto = promMin >= 60 ? `${Math.floor(promMin/60)}h ${promMin%60}m` : `${promMin}m`;
                
                const actividadCruda = trabajosDia[0].ACTIVIDAD || "Varios";
                const actividadCorta = actividadCruda.substring(0, 15);

                const metaDia = cargasAsignadas[fecha] || 0; 
                const fichasLevantadas = trabajosDia.filter(t =>
                    String(t["ACTIVIDAD"] || "").trim().toUpperCase() === "CATASTRO-FICHA LEVANTADA"
                ).length;

                const registrosEjecutados = trabajosDia.length - fichasLevantadas;
                let porcentajeTexto = "-";
                let colorAvance = "#64748b";

                if (metaDia > 0) {
                    const pct = Math.round((trabajosDia.length / metaDia) * 100);
                    porcentajeTexto = pct > 999 ? `+999%` : `${pct}%`;
                    colorAvance = pct >= 100 ? "#16a34a" : (pct >= 50 ? "#d97706" : "#dc2626");
                } else {
                    porcentajeTexto = "Sin Meta";
                }

                htmlListaDias += `
                    <div class="row-dia" id="row-dia-${index}" onclick="dibujarMapaDeDia('${fecha}', ${index})" style="padding: 10px 12px; gap: 8px; display: flex; align-items: center; border-bottom: 1px solid #e2e8f0; cursor: pointer; transition: 0.2s; background: white;" onmouseover="this.style.background='#f8fafc'" onmouseout="this.style.background='white'">
                        
                        <div class="row-dia-fecha" style="width: 38px; min-width: 38px; margin-right: 5px; padding-right: 8px; border-right: 1px solid #e2e8f0; text-align: center;">
                            <strong style="display: block; font-size: 1.1rem; color: #1e293b; font-weight: 700; line-height: 1;">${dia}</strong>
                            <span style="font-size: 0.65rem; color: #64748b; text-transform: uppercase; margin-top: 3px; display: block;">${textoMes}</span>
                        </div>

                        <div class="row-dia-stats-compact" style="flex: 1; display: grid; grid-template-columns: 1.1fr 1fr 1.1fr; gap: 8px 10px; font-size: 0.75rem; color: #475569;">
                            <div title="Actividad" style="white-space: nowrap; overflow: hidden; text-overflow: ellipsis;"><i class="fas fa-clipboard-check" style="color:#94a3b8; margin-right:4px;"></i> <span style="color:#334155;">${actividadCorta}</span></div>
                            <div title="Tiempo Total" style="white-space: nowrap; overflow: hidden; text-overflow: ellipsis;"><i class="far fa-clock" style="color:#94a3b8; margin-right:4px;"></i> <span style="color:#334155;">${horasTrabajadasTexto}</span></div>
                            <div title="Promedio" style="white-space: nowrap; overflow: hidden; text-overflow: ellipsis;"><i class="fas fa-bolt" style="color:#94a3b8; margin-right:4px;"></i> <span style="color:#334155;">${promTexto}</span></div>
                            <div title="Meta Asignada" style="white-space: nowrap; overflow: hidden; text-overflow: ellipsis;"><i class="fas fa-bullseye" style="color:#94a3b8; margin-right:4px;"></i> <span style="color:#334155;">${metaDia} meta</span></div>
                            <div title="Registros Ejecutados" style="white-space: nowrap; overflow: hidden; text-overflow: ellipsis;"><i class="fas fa-map-pin" style="color:#94a3b8; margin-right:4px;"></i> <span style="color:#334155;">${registrosEjecutados} regs</span></div>
                            ${fichasLevantadas > 0 ? `
                            <div title="Fichas Levantadas" style="white-space: nowrap; overflow: hidden; text-overflow: ellipsis;"><i class="fas fa-file-signature" style="color:#f97316; margin-right:4px;"></i> <span style="color:#c2410c; font-weight:700;">Ficha: ${fichasLevantadas}</span></div>
                            ` : ''}
                            <div title="Avance de Meta" style="white-space: nowrap; overflow: hidden; text-overflow: ellipsis;"><i class="fas fa-chart-line" style="color:#94a3b8; margin-right:4px;"></i> <span style="color:${colorAvance}; font-weight:700;">${porcentajeTexto}</span></div>
                        </div>

                        <div class="row-dia-arrow" style="color:#cbd5e1; font-size:0.9rem; margin-left:auto;"><i class="fas fa-chevron-right"></i></div>
                    </div>
                `;
            });

            panel.innerHTML = `
                <div class="panel-header" style="padding:15px 20px;">
                    <div class="panel-header-info"><h3 style="font-size:1.1rem; font-weight:700;"><i class="fas fa-user-tie" style="color:var(--c-blue); margin-right:6px;"></i>${op.nombre}</h3></div>
                    <button class="panel-close-btn" onclick="cerrarPanelOperario()">×</button>
                </div>
                <div class="panel-content-wrapper">
                    <div class="panel-lista-dias">${htmlListaDias}</div>
                    <div class="panel-mapa-view" id="panel-mapa-view"></div>
                </div>
            `;

            dibujarMapaDeDia(fechasOrdenadas[0], 0);

        } catch (errorRender) {
            console.error("❌ [FRONTEND RENDER ERROR]:", errorRender);
            throw errorRender;
        }

    }).catch(err => {
        console.error("❌ [FRONTEND ERROR FATAL]:", err);
        panel.innerHTML = `<div class="panel-header"><button class="panel-close-btn" onclick="cerrarPanelOperario()">×</button></div><div style="padding: 20px; text-align:center; color: #e74c3c;">Error visualizando los datos del operario. Revisa la consola.</div>`;
    });
}

function cerrarPanelOperario() {
    document.getElementById('prod-split-layout').classList.remove('panel-open');
    if (window.mapaOperarioInstancia) { window.mapaOperarioInstancia.remove(); window.mapaOperarioInstancia = null; }

    document.querySelectorAll('.fila-operario-matriz').forEach(fila => fila.classList.remove('fila-activa-matriz'));
}


function dibujarMapaDeDia(fecha, indexFila) {
    console.log(`🗺️ [MAPA] Dibujando ruta para el día: ${fecha}`);
 
    document.querySelectorAll('.row-dia').forEach(el => el.classList.remove('activo'));
    const filaDOM = document.getElementById(`row-dia-${indexFila}`);
    if (filaDOM) filaDOM.classList.add('activo');
 
    const trabajos = window.datosDetalleOperario.filter(t => (t["FECHA EJECUCION"] || t["FECHA INI EJECUCION"]) === fecha);
    const contenedor = document.getElementById('panel-mapa-view');
 
    if (!contenedor) return;
 
    // ======================================================================
    // 🏷️ CICLOS DEL DÍA
    // ======================================================================
    const ciclosDelDia = [...new Set(
        trabajos.map(t => String(t["CICLO"] ?? t["Ciclo"] ?? t["ciclo"] ?? "").trim())
                .filter(c => c !== "" && c !== "0")
    )].sort((a, b) => a.localeCompare(b, 'es', { numeric: true }));
 
    let chipCiclo = '';
    if (ciclosDelDia.length === 1) {
        chipCiclo = `<span class="chip-ciclo" title="Ciclo de facturación de los suministros de esta ruta">
                         <i class="fas fa-layer-group"></i> Ciclo ${ciclosDelDia[0]}
                     </span>`;
    } else if (ciclosDelDia.length > 1) {
        const resto = ciclosDelDia.length - 1;
        chipCiclo = `<span class="chip-ciclo" title="Ciclos de esta ruta: ${ciclosDelDia.join(', ')}">
                         <i class="fas fa-layer-group"></i> Ciclos ${ciclosDelDia[0]}
                         <span class="cc-extra">+${resto}</span>
                     </span>`;
    }
 
    contenedor.innerHTML = `
        <style>
            #cinta-scroll-tarjetas {
                display: flex !important; overflow-x: auto !important; gap: 4px !important;
                padding: 6px 12px 6px 12px !important; align-items: center !important;
                background: white !important; border-top: 1px solid #cbd5e1 !important;
                scrollbar-width: thin !important; scrollbar-color: #cbd5e1 transparent !important;
            }
            #cinta-scroll-tarjetas::-webkit-scrollbar { height: 5px !important; }
            #cinta-scroll-tarjetas::-webkit-scrollbar-track { background: transparent !important; }
            #cinta-scroll-tarjetas::-webkit-scrollbar-thumb { background: #94a3b8 !important; border-radius: 10px !important; }
 
            /* ---------- CHIP DEL CICLO (contexto, no alerta) ---------- */
            .chip-ciclo {
                display: inline-flex; align-items: center; gap: 4px; white-space: nowrap;
                font-size: 0.68rem; font-weight: 600; color: #475569;
                background: #f1f5f9; border: 1px solid #e2e8f0;
                border-radius: 5px; padding: 2px 7px; cursor: help; flex-shrink: 0;
            }
            .chip-ciclo i { font-size: 0.6rem; color: #94a3b8; }
            .chip-ciclo .cc-extra { color: #94a3b8; font-weight: 500; }
 
            .mini-tarjeta {
                background: white; border: 1px solid #e2e8f0; border-radius: 6px;
                min-width: 195px; max-width: 215px; padding: 6px 10px; flex-shrink: 0; cursor: pointer; transition: all 0.2s; box-shadow: 0 1px 2px rgba(0,0,0,0.03);
            }
            .mini-tarjeta:hover { border-color: #cbd5e1; box-shadow: 0 3px 6px rgba(0,0,0,0.06); }
            .mini-tarjeta.activa { border-color: #3b82f6; background-color: #eff6ff; transform: translateY(-2px); box-shadow: 0 4px 8px rgba(59,130,246,0.15); }
 
            .mini-tarjeta.ficha-levantada { background-color: #fff7ed !important; border: 1px solid #fed7aa !important; }
            .mini-tarjeta.ficha-levantada:hover { border-color: #f97316 !important; }
            .mini-tarjeta.ficha-levantada.activa { border-color: #ea580c !important; background-color: #ffedd5 !important; transform: translateY(-2px); box-shadow: 0 4px 8px rgba(234, 88, 12, 0.2) !important; }
 
            /* ---------- SEPARADOR COMPACTO ENTRE TARJETAS ---------- */
            .separador-traslado {
                display: flex; align-items: center; justify-content: center;
                flex-shrink: 0; padding: 0; margin: 0 1px;
            }
            .separador-traslado .st-linea {
                display: flex; align-items: center; gap: 2px;
                padding: 1px 5px; border-radius: 9px; white-space: nowrap;
                font-size: 0.58rem; font-weight: 700; line-height: 1.2;
            }
            .separador-traslado .st-linea i { font-size: 0.52rem; }
            .st-ok    .st-linea { background: transparent; color: #94a3b8; border: none; font-weight: 500; }
            .st-aviso .st-linea { background: #fffbeb; color: #b45309; border: 1px solid #fde68a; }
            .st-alto  .st-linea { background: #fee2e2; color: #b91c1c; border: 1px solid #fecaca; }
            .st-alto  .st-linea i { color: #dc2626; }
 
            @keyframes pulsoAlerta {
                0%   { transform: scale(1);    box-shadow: 0 0 0 0 rgba(220,38,38,0.55); }
                60%  { transform: scale(1.25); box-shadow: 0 0 0 9px rgba(220,38,38,0); }
                100% { transform: scale(1);    box-shadow: 0 0 0 0 rgba(220,38,38,0); }
            }
            .separador-traslado.destacado .st-linea { animation: pulsoAlerta 1.1s ease-out 2; }
 
            /* ---------- BARRA DE ALERTAS (cabecera) ---------- */
            .alerta-barra {
                display: flex; align-items: center; gap: 8px; min-width: 0;
                background: #fef2f2; border: 1px solid #fecaca; border-radius: 999px;
                padding: 3px 6px 3px 11px;
            }
            .alerta-resumen {
                display: flex; align-items: baseline; gap: 6px; white-space: nowrap; flex-shrink: 0;
                font-size: 0.72rem; color: #b91c1c;
            }
            .alerta-resumen .ar-conteo { font-weight: 700; }
            .alerta-resumen .ar-sep    { color: #fca5a5; }
            .alerta-resumen .ar-perdido { color: #7f1d1d; font-weight: 600; }
            .alerta-resumen .ar-etiqueta { color: #9f6b6b; font-weight: 400; font-size: 0.66rem; }
 
            .alerta-divisor { width: 1px; height: 16px; background: #fecaca; flex-shrink: 0; }
 
            .chip-alerta {
                width: 18px; height: 18px; border-radius: 50%; border: none; cursor: pointer;
                background: #ef4444; color: white; font-size: 0.56rem; font-weight: 700;
                display: inline-flex; align-items: center; justify-content: center;
                flex-shrink: 0; padding: 0; transition: transform 0.15s, background 0.15s;
            }
            .chip-alerta:hover  { transform: scale(1.2); background: #dc2626; }
            .chip-alerta.activo { background: #7f1d1d; transform: scale(1.15); }
 
            #chips-alertas { display: flex; gap: 4px; overflow-x: auto; padding: 2px 0; scrollbar-width: none; }
            #chips-alertas::-webkit-scrollbar { display: none; }
 
            .nav-alerta-btn {
                background: transparent; border: none; color: #b91c1c; cursor: pointer;
                width: 18px; height: 18px; border-radius: 50%; font-size: 0.65rem; line-height: 1;
                flex-shrink: 0; padding: 0; display: flex; align-items: center; justify-content: center;
                transition: background 0.15s;
            }
            .nav-alerta-btn:hover { background: #fee2e2; }
 
            .sin-alertas {
                display: flex; align-items: center; gap: 5px; white-space: nowrap;
                font-size: 0.72rem; color: #047857; background: #ecfdf5;
                border: 1px solid #a7f3d0; border-radius: 999px; padding: 3px 11px;
            }
 
            .mini-tarjeta.resaltada-alerta { box-shadow: 0 0 0 2px #ef4444 !important; }
        </style>
 
        <div style="padding: 10px 15px; background: white; border-bottom: 1px solid #e2e8f0; display:flex; justify-content:space-between; align-items:center; gap:12px; z-index:10; box-shadow: 0 1px 3px rgba(0,0,0,0.02);">
            <div style="display:flex; align-items:center; gap:8px; flex-shrink:0;">
                <div style="font-weight:600; font-size:0.9rem; color:#334155; white-space:nowrap;">
                    <i class="fas fa-route" style="color:var(--c-blue); margin-right:4px;"></i> Ruta del ${fecha}
                </div>
                ${chipCiclo}
            </div>
            <div id="resumen-ruta" style="display:flex; align-items:center; min-width:0; flex:1; justify-content:flex-end; flex-wrap:nowrap;">
                <div id="panel-alertas" style="display:flex; align-items:center; min-width:0;"></div>
            </div>
        </div>
        <div id="mapa-operario" style="flex-grow:1; width:100%; z-index:1; background:#f8fafc;"></div>
        <div id="cinta-scroll-tarjetas" style="z-index:10;"></div>
    `;
 
    if (window.mapaOperarioInstancia) { window.mapaOperarioInstancia.remove(); }
 
    setTimeout(() => {
        try {
            const mapa = L.map('mapa-operario');
            window.mapaOperarioInstancia = mapa;
            L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', { maxZoom: 19 }).addTo(mapa);
            mapa.invalidateSize();
 
            const projUTM = "+proj=utm +zone=17 +south +ellps=WGS84 +datum=WGS84 +units=m +no_defs";
            const projLatLon = "+proj=longlat +datum=WGS84 +no_defs";
            const puntos = [];
            const marcadores = [];
            const filaTarjetas = document.getElementById("cinta-scroll-tarjetas");
 
            const resaltarMarcador = (marcadorSeleccionado) => {
                marcadores.forEach(m => { m.setStyle(m.estiloOriginal); });
                marcadorSeleccionado.setStyle({
                    radius: 10, fillColor: '#3b82f6', color: '#1d4ed8', weight: 3, fillOpacity: 1
                });
                marcadorSeleccionado.bringToFront();
                marcadorSeleccionado.openPopup();
            };
 
            // ==============================================================
            // ⏱️ CONFIGURACIÓN DE SOBRETIEMPOS
            // ==============================================================
            const UMBRAL_LECTURA_MIN = 10;   // minutos permitidos entre lecturas
            const UMBRAL_GENERAL_MIN = 30;   // minutos permitidos en el resto
 
            const aMinutos = (txt) => {
                const s = (txt || "").toString().trim();
                if (!s.includes(":")) return null;
                const [h, m] = s.split(":").map(Number);
                if (isNaN(h) || isNaN(m)) return null;
                return h * 60 + m;
            };
 
            const esLectura = (trabajo) =>
                (trabajo?.["ACTIVIDAD"] || "").toString().trim().toUpperCase().startsWith("LECTURA");
 
            const umbralEntre = (a, b) =>
                (esLectura(a) || esLectura(b)) ? UMBRAL_LECTURA_MIN : UMBRAL_GENERAL_MIN;
 
            // Formato ultracompacto para no alargar la cinta: 4m / 1h5m
            const compacto = (min) => {
                if (min < 60) return `${min}m`;
                const h = Math.floor(min / 60), m = min % 60;
                return m > 0 ? `${h}h${m}m` : `${h}h`;
            };
            const formatoLargo = (min) => {
                if (min < 60) return `${min} min`;
                const h = Math.floor(min / 60), m = min % 60;
                return m > 0 ? `${h}h ${m}m` : `${h}h`;
            };
 
            const tarjetasCreadas = [];   // { trabajo, el, lat, lon, marcador }
 
            trabajos.forEach((f, i) => {
                let lat = parseFloat(String(f["LATITUD"] || "").replace(",", "."));
                let lon = parseFloat(String(f["LONGITUD"] || "").replace(",", "."));
 
                if (isNaN(lat) || isNaN(lon)) {
                    let este = parseFloat(String(f["ESTE"] || "").replace(",", "."));
                    let norte = parseFloat(String(f["NORTE"] || "").replace(",", "."));
                    if (!isNaN(este) && !isNaN(norte)) {
                        const [cLon, cLat] = proj4(projUTM, projLatLon, [este, norte]);
                        lat = cLat; lon = cLon;
                    }
                }
 
                if (!isNaN(lat) && !isNaN(lon)) {
                    puntos.push([lat, lon]);
                    const esInicio = i === 0, esFin = i === trabajos.length - 1;
                    const fillColor = (esInicio || esFin) ? '#7ad9ff' : '#49ff00';
                    const borderColor = (esInicio || esFin) ? '#49a1c3' : '#6eae6e';
                    const label = esInicio ? "Inicio" : (esFin ? "Fin" : "");
 
                    const marcador = L.circleMarker([lat, lon], {
                        radius: 5, color: borderColor, weight: 2, fillColor: fillColor, fillOpacity: 1
                    }).addTo(mapa).bindPopup(`<strong>${label || 'Suministro'}</strong><br>${f["SUMINISTRO"] || ""}`);
 
                    marcador.estiloOriginal = { radius: 5, color: borderColor, weight: 2, fillColor: fillColor, fillOpacity: 1 };
                    marcadores.push(marcador);
 
                    const actividadNombre = (f["ACTIVIDAD"] || f["ACTIVIDAD REAL"] || f["DESCRIPCION"] || "").toString().trim().toUpperCase();
                    const esFichaLevantada = actividadNombre.includes("FICHA LEVANTADA");
 
                    let duracionTexto = "-";
                    const hIniStr = (f["HORA INI"] || "").toString().trim();
                    const hFinStr = (f["HORA"] || "").toString().trim();
 
                    if (hIniStr.includes(":") && hFinStr.includes(":")) {
                        const [h1, m1] = hIniStr.split(":").map(Number);
                        const [h2, m2] = hFinStr.split(":").map(Number);
 
                        if (!isNaN(h1) && !isNaN(m1) && !isNaN(h2) && !isNaN(m2)) {
                            let totalMinutos = (h2 * 60 + m2) - (h1 * 60 + m1);
                            if (totalMinutos < 0) totalMinutos += 1440;
 
                            const hrs = Math.floor(totalMinutos / 60);
                            const mins = totalMinutos % 60;
 
                            duracionTexto = hrs > 0 ? `${hrs}h ${mins}m` : `${mins} min`;
                        }
                    }
 
                    const tarjeta = document.createElement("div");
                    tarjeta.className = `mini-tarjeta ${esFichaLevantada ? 'ficha-levantada' : ''}`;
                    tarjeta.id = `tarjeta-${lat.toFixed(6)}-${lon.toFixed(6)}`;
 
                    const tagFicha = esFichaLevantada
                        ? `<span style="font-size:0.55rem; background:#c2410c; color:white; padding:1px 4px; border-radius:3px; font-weight:bold; margin-left:4px;">FICHA</span>`
                        : '';
 
                    tarjeta.innerHTML = `
                        <div style="display:flex; justify-content:space-between; align-items:center; border-bottom:1px dashed #e2e8f0; padding-bottom:4px; margin-bottom:4px;">
                            <strong style="font-size:0.8rem; color:#1e293b; display:flex; align-items:center;">
                                <i class="fas fa-file-invoice" style="color:${esFichaLevantada ? '#c2410c' : '#94a3b8'}; margin-right:3px;"></i>${f["SUMINISTRO"] || "-"} ${tagFicha}
                            </strong>
                            <button class="btn-abrir-fotos" style="background:#f1f5f9; color:#3b82f6; border:1px solid #e2e8f0; border-radius:4px; width:22px; height:22px; cursor:pointer; display:flex; justify-content:center; align-items:center; font-size:10px;"><i class="fas fa-camera"></i></button>
                        </div>
                        <div style="font-size:0.65rem; color:#64748b; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; margin-bottom:5px;"><i class="fas fa-map-marker-alt"></i> ${f["URBA"] || ""} ${f["CALLE2"] || ""}</div>
 
                        <div style="display:flex; justify-content:space-between; align-items:center; padding-top:4px; border-top:1px solid #f1f5f9;">
                            <div style="white-space:nowrap; font-size:0.65rem; color:#1e293b; display:flex; align-items:center;">
                                <i class="far fa-clock" style="color:#94a3b8; font-size:0.6rem; margin-right:4px;"></i>
                                <span style="font-weight:normal; margin-right:2px;">INI:</span>
                                <b>${hIniStr || "-"}</b>
 
                                <span style="margin: 0 4px;">-</span>
 
                                <span style="font-weight:normal; margin-right:2px;">FIN:</span>
                                <b>${hFinStr || "-"}</b>
                            </div>
 
                            <div style="background:${esFichaLevantada ? '#ffedd5' : '#f1f5f9'}; padding:1px 5px; border-radius:4px; border:1px solid ${esFichaLevantada ? '#fed7aa' : '#e2e8f0'}; white-space:nowrap;">
                                <b style="color:${esFichaLevantada ? '#c2410c' : '#2563eb'}; font-size:0.62rem; display:flex; align-items:center;">
                                    <i class="fas fa-hourglass-half" style="margin-right:3px; color:#64748b; font-weight:normal;"></i>
                                    ${duracionTexto}
                                </b>
                            </div>
                        </div>
                    `;
 
                    marcador.on("click", () => {
                        document.querySelectorAll(".mini-tarjeta").forEach(t => t.classList.remove("activa"));
                        tarjeta.classList.add("activa");
                        tarjeta.scrollIntoView({ behavior: "smooth", inline: "center", block: "nearest" });
                        resaltarMarcador(marcador);
                    });
 
                    tarjeta.addEventListener("click", (e) => {
                        if (e.target.closest('.btn-abrir-fotos')) return;
 
                        document.querySelectorAll(".mini-tarjeta").forEach(t => t.classList.remove("activa"));
                        tarjeta.classList.add("activa");
 
                        mapa.flyTo([lat, lon], Math.max(mapa.getZoom(), 16), { duration: 0.8 });
                        resaltarMarcador(marcador);
                    });
 
                    // =========================================================
                    // 📸 LÓGICA DE FOTOS FILTRADAS POR FECHA DE EJECUCIÓN
                    // =========================================================
                    const btnFotos = tarjeta.querySelector('.btn-abrir-fotos');
                    btnFotos.addEventListener("click", async (e) => {
                        e.stopPropagation();
 
                        console.log(`\n---------------- [DEBUG CLICK BOTÓN FOTOS] ----------------`);
                        console.log(`📄 Fila Completa de Trabajo:`, f);
 
                        const rawSuministro = f["SUMINISTRO"];
                        const rawInspeccion = f["CODIGO INSPECCION PERDIDAS"];
                        const actividadActual = String(f["ACTIVIDAD"] || "").trim().toUpperCase();
                        const rawFechaEjecucion = f["FECHA EJECUCION"] || f["FECHA INI EJECUCION"] || "";
 
                        const sanitizarYValidar = (valor) => {
                            if (valor === null || valor === undefined) return null;
                            const str = String(valor).trim();
                            const soloDigitos = str.replace(/\D/g, '');
                            return (soloDigitos !== "" && !/^0+$/.test(soloDigitos)) ? str : null;
                        };
 
                        const obtenerPartesFecha = (strFecha) => {
                            if (!strFecha) return null;
                            const limpia = String(strFecha).trim();
                            let m = limpia.match(/^(\d{1,2})[\/\-](\d{1,2})[\/\-](\d{4})/);
                            if (m) {
                                return { dia: m[1].padStart(2, '0'), mes: m[2].padStart(2, '0'), anio: m[3] };
                            }
                            m = limpia.match(/^(\d{4})[\/\-](\d{1,2})[\/\-](\d{1,2})/);
                            if (m) {
                                return { dia: m[3].padStart(2, '0'), mes: m[2].padStart(2, '0'), anio: m[1] };
                            }
                            return null;
                        };
 
                        const targetFechaPartes = obtenerPartesFecha(rawFechaEjecucion);
                        console.log(`📅 Fecha de ejecución objetivo:`, targetFechaPartes || rawFechaEjecucion);
 
                        const suministroValido = sanitizarYValidar(rawSuministro);
                        const inspeccionValida = sanitizarYValidar(rawInspeccion);
 
                        if (!suministroValido && !inspeccionValida) {
                            alert("Este registro no cuenta con un Suministro o Código de Inspección válido.");
                            return;
                        }
 
                        const ventana = document.createElement("div");
                        ventana.style.cssText = "position:fixed; top:50%; left:50%; transform:translate(-50%, -50%); z-index:99999; background:white; border-radius:10px; padding:20px; width:90%; max-width:1050px; height:90vh; display:flex; flex-direction:column; box-shadow:0 10px 25px rgba(0,0,0,0.5);";
 
                        const cerrarBtn = document.createElement("button");
                        cerrarBtn.innerHTML = "×";
                        cerrarBtn.style.cssText = "position:absolute; top:10px; right:15px; font-size:28px; background:transparent; border:none; cursor:pointer; color:#333;";
 
                        const overlay = document.createElement("div");
                        overlay.style.cssText = "position:fixed; top:0; left:0; width:100vw; height:100vh; background:rgba(0,0,0,0.7); z-index:99998;";
 
                        cerrarBtn.addEventListener("click", () => { ventana.remove(); overlay.remove(); });
 
                        const direccion = `${f["URBA"] || ""} ${f["CALLE2"] || ""} ${f["NROMUNI"] || ""}`.trim();
                        const tituloCodigo = suministroValido || inspeccionValida;
 
                        ventana.innerHTML = `
                            <div style="border-bottom: 1px solid #e2e8f0; padding-bottom: 10px; margin-bottom: 10px; flex-shrink: 0;">
                                <div style="display:flex; justify-content:space-between; align-items:center;">
                                    <h3 style="margin:0; color:#1e293b;"><i class="fas fa-file-invoice"></i> Código: ${tituloCodigo}</h3>
                                    <span style="background:#e0f2fe; color:#0369a1; padding:4px 10px; border-radius:12px; font-size:0.85rem; font-weight:600; margin-right:30px;">
                                        📅 Fecha: ${rawFechaEjecucion || "Sin Fecha"}
                                    </span>
                                </div>
                                <div style="color:#64748b; font-size: 0.9rem; margin-top:3px;"><i class="fas fa-map-marker-alt"></i> ${direccion}</div>
                            </div>
                            <div id="fc-pestanias-container" style="display:flex; gap:8px; overflow-x:auto; padding-bottom:8px; border-bottom:1px solid #cbd5e1; margin-bottom:10px; flex-shrink:0;"></div>
                            <div id="contenedor-carrusel" style="flex:1; display:flex; justify-content:center; align-items:center; overflow:hidden; background:#f8fafc; border-radius:8px;"></div>
                        `;
                        ventana.appendChild(cerrarBtn);
                        document.body.appendChild(overlay);
                        document.body.appendChild(ventana);
 
                        const pestaniasContainer = ventana.querySelector("#fc-pestanias-container");
                        const contenedorCarrusel = ventana.querySelector("#contenedor-carrusel");
                        contenedorCarrusel.innerHTML = `<div style="text-align:center;"><div class="loader2"></div><p>Filtrando imágenes para la fecha ${rawFechaEjecucion}...</p></div>`;
 
                        const construirUrlImagen = (nombre, carpeta, categoria) => {
                            let cat = (categoria && String(categoria).trim()) ? String(categoria).trim().toLowerCase() : "ordenes";
                            let carpetaLimpia = (carpeta || "").toString().replace(/\\/g, "/").trim();
                            carpetaLimpia = carpetaLimpia.replace(/^\/+|\/+$/g, "");
 
                            const segmentos = carpetaLimpia ? carpetaLimpia.split("/").map(s => encodeURIComponent(s)) : [];
                            const nombreUrl = encodeURIComponent((nombre || "").toString().trim());
 
                            const rutaCarpeta = segmentos.length > 0 ? segmentos.join("/") + "/" : "";
                            return `http://200.233.44.171/app_oraclesedalib/public/storage/images/${cat}/${rutaCarpeta}${nombreUrl}`;
                        };
 
                        const coincideConFechaTarget = (item, sub, nombre) => {
                            if (!targetFechaPartes && !inspeccionValida) return true;
 
                            const carpetaStr = String(sub?.carpeta || item?.carpeta || "");
                            const nombreStr = String(nombre || "");
                            const textoCombinado = `${carpetaStr}/${nombreStr}`;
 
                            if (inspeccionValida) {
                                const camposInspeccion = [
                                    item?.inspeccion, item?.codigo_inspeccion, item?.id_inspeccion, item?.orden, item?.num_orden,
                                    sub?.inspeccion, sub?.codigo_inspeccion, sub?.id_inspeccion, sub?.orden, sub?.num_orden
                                ].map(v => v ? String(v).trim() : null).filter(Boolean);
 
                                if (camposInspeccion.some(val => val === inspeccionValida || val.includes(inspeccionValida))) {
                                    return true;
                                }
 
                                if (textoCombinado.includes(inspeccionValida)) {
                                    return true;
                                }
                            }
 
                            if (targetFechaPartes) {
                                const { dia, mes, anio } = targetFechaPartes;
                                const yyyymmdd = `${anio}${mes}${dia}`;
                                const ddmmyyyy = `${dia}${mes}${anio}`;
                                const slashDD = `${dia}/${mes}/${anio}`;
                                const dashDD = `${dia}-${mes}-${anio}`;
                                const dashYY = `${anio}-${mes}-${dia}`;
 
                                const posiblesFechas = [
                                    item?.fecha, item?.fecha_ejecucion, item?.fecha_registro, item?.fec_ejec, item?.fec_reg, item?.created_at,
                                    sub?.fecha, sub?.fecha_ejecucion, sub?.fecha_registro, sub?.fec_ejec, sub?.fec_reg
                                ].filter(Boolean);
 
                                for (const fVal of posiblesFechas) {
                                    const p = obtenerPartesFecha(fVal);
                                    if (p) {
                                        if (p.anio === anio && p.mes === mes && p.dia === dia) return true;
                                    } else {
                                        const strF = String(fVal);
                                        if (strF.includes(slashDD) || strF.includes(dashDD) || strF.includes(dashYY) || strF.includes(yyyymmdd)) {
                                            return true;
                                        }
                                    }
                                }
 
                                if (textoCombinado.includes(yyyymmdd) ||
                                    textoCombinado.includes(ddmmyyyy) ||
                                    textoCombinado.includes(slashDD) ||
                                    textoCombinado.includes(dashDD) ||
                                    textoCombinado.includes(dashYY)) {
                                    return true;
                                }
 
                                const matchCarpetaAnioMes = carpetaStr.match(/(\d{4})(\d{2})/);
                                if (matchCarpetaAnioMes) {
                                    const cAnio = matchCarpetaAnioMes[1];
                                    const cMes = matchCarpetaAnioMes[2];
                                    if (cAnio === anio && cMes === mes) {
                                        return true;
                                    }
                                }
                            }
 
                            return false;
                        };
 
                        const consultarBackend = async (codigo) => {
                            if (!codigo) return [];
                            try {
                                console.log(`🚀 [PETICIÓN HTTP] Solicitando /buscar para código: "${codigo}"`);
                                const res = await fetch("/buscar", {
                                    method: "POST",
                                    headers: { "Content-Type": "application/json" },
                                    body: JSON.stringify({ codigo })
                                });
 
                                if (!res.ok) return [];
                                const data = await res.json();
                                console.log(`📦 [DATOS RECIBIDOS SIN FILTRAR] para "${codigo}":`, data);
 
                                const grupos = [];
                                let totalFotosDescartadas = 0;
 
                                if (data && Array.isArray(data.resultados)) {
                                    data.resultados.forEach((item) => {
                                        const leyendaUpper = String(item.leyenda || "").toUpperCase();
                                        const esLecturaFoto = leyendaUpper.includes("LECTURA") || item.categoria === "lecturas";
                                        const catGrupo = esLecturaFoto ? "lecturas" : (item.categoria || "ordenes");
 
                                        const fotosGrupo = [];
 
                                        if (Array.isArray(item.imagenes)) {
                                            item.imagenes.forEach(nombre => {
                                                if (coincideConFechaTarget(item, null, nombre)) {
                                                    fotosGrupo.push({ nombre, carpeta: item.carpeta, categoria: catGrupo, leyenda: item.leyenda });
                                                } else {
                                                    totalFotosDescartadas++;
                                                }
                                            });
                                        }
 
                                        if (Array.isArray(item.subgrupos)) {
                                            item.subgrupos.forEach(sub => {
                                                if (Array.isArray(sub.imagenes)) {
                                                    sub.imagenes.forEach(nombre => {
                                                        if (coincideConFechaTarget(item, sub, nombre)) {
                                                            fotosGrupo.push({
                                                                nombre,
                                                                carpeta: sub.carpeta,
                                                                categoria: esLecturaFoto ? "lecturas" : (sub.categoria || catGrupo),
                                                                leyenda: sub.leyenda || item.leyenda
                                                            });
                                                        } else {
                                                            totalFotosDescartadas++;
                                                        }
                                                    });
                                                }
                                            });
                                        }
 
                                        if (fotosGrupo.length > 0) {
                                            grupos.push({
                                                leyenda: item.leyenda || "VARIOS",
                                                categoria: catGrupo,
                                                fotos: fotosGrupo
                                            });
                                        }
                                    });
                                }
 
                                console.log(`🧹 [FILTRADO POR FECHA] Fotos conservadas en fecha ${rawFechaEjecucion}: ${grupos.reduce((acc, g) => acc + g.fotos.length, 0)} | Fotos descartadas de otras fechas: ${totalFotosDescartadas}`);
 
                                return grupos;
                            } catch (err) {
                                console.error(`❌ Error consultando código ${codigo}:`, err);
                                return [];
                            }
                        };
 
                        let gruposEncontrados = await consultarBackend(suministroValido);
 
                        if (gruposEncontrados.length === 0 && inspeccionValida && inspeccionValida !== suministroValido) {
                            console.log(`⚠️ Sin fotos por Suministro. Intentando con Inspección: "${inspeccionValida}"`);
                            gruposEncontrados = await consultarBackend(inspeccionValida);
                        }
 
                        if (gruposEncontrados.length === 0) {
                            contenedorCarrusel.innerHTML = `
                                <div style="text-align:center; padding:30px; color:#64748b;">
                                    <i class="fas fa-calendar-times" style="font-size:40px; margin-bottom:10px; color:#94a3b8;"></i>
                                    <p style="margin:0; font-size:1.1rem; color:#334155;">No se encontraron fotos registradas para la fecha: <strong>${rawFechaEjecucion}</strong></p>
                                </div>
                            `;
                            return;
                        }
 
                        let grupoActivoIndex = 0;
 
                        const matchIndex = gruposEncontrados.findIndex(g => {
                            const ley = String(g.leyenda).toUpperCase();
                            return ley.includes(actividadActual) || actividadActual.includes(ley);
                        });
 
                        if (matchIndex !== -1) {
                            grupoActivoIndex = matchIndex;
                        }
 
                        const renderizarCarruselGrupo = (indexGrupo) => {
                            grupoActivoIndex = indexGrupo;
                            const grupo = gruposEncontrados[indexGrupo];
                            const fotos = grupo.fotos;
 
                            pestaniasContainer.querySelectorAll(".fc-tab-btn").forEach((btn, i) => {
                                if (i === indexGrupo) {
                                    btn.style.background = "#1e40af";
                                    btn.style.color = "white";
                                    btn.style.fontWeight = "bold";
                                } else {
                                    btn.style.background = "#e2e8f0";
                                    btn.style.color = "#334155";
                                    btn.style.fontWeight = "normal";
                                }
                            });
 
                            let indexImg = 0;
                            const mostrarFotoActual = () => {
                                const itemImg = fotos[indexImg];
                                const urlFinal = construirUrlImagen(itemImg.nombre, itemImg.carpeta, itemImg.categoria);
                                console.log(`🔗 [CARGANDO FOTO DE ${rawFechaEjecucion} ${indexImg + 1}/${fotos.length}]: ${urlFinal}`);
 
                                contenedorCarrusel.innerHTML = `
                                    <div style="position:relative; width:100%; height:100%; display:flex; flex-direction:column; justify-content:center; align-items:center;">
                                        <div style="position:absolute; top:10px; left:15px; background:rgba(0,0,0,0.7); color:white; padding:5px 12px; border-radius:5px; font-size:0.85rem; z-index:3;">
                                            ${indexImg + 1} / ${fotos.length}
                                        </div>
 
                                        ${fotos.length > 1 ? `<button id="btn-izq" style="position:absolute; left:10px; top:50%; transform:translateY(-50%); background:rgba(0,0,0,0.6); color:white; border:none; border-radius:50%; width:45px; height:45px; font-size:20px; cursor:pointer; z-index:3;">❮</button>` : ''}
 
                                        <div id="wrapper-imagen" style="width:100%; height:100%; display:flex; justify-content:center; align-items:center;">
                                            <img id="img-carrusel-actual" src="${urlFinal}" style="max-width:100%; max-height:100%; object-fit:contain; border-radius:8px;">
                                        </div>
 
                                        ${fotos.length > 1 ? `<button id="btn-der" style="position:absolute; right:10px; top:50%; transform:translateY(-50%); background:rgba(0,0,0,0.6); color:white; border:none; border-radius:50%; width:45px; height:45px; font-size:20px; cursor:pointer; z-index:3;">❯</button>` : ''}
                                    </div>
                                `;
 
                                const imgElement = document.getElementById("img-carrusel-actual");
                                const wrapper = document.getElementById("wrapper-imagen");
 
                                imgElement.onerror = () => {
                                    console.error(`❌ [ERROR 404]: ${urlFinal}`);
                                    wrapper.innerHTML = `
                                        <div style="text-align:center; color:#e74c3c; padding:20px; background:white; border:1px solid #fee2e2; border-radius:8px; max-width:80%;">
                                            <i class="fas fa-exclamation-triangle" style="font-size:32px; margin-bottom:8px; color:#ef4444;"></i>
                                            <p style="margin:0; font-weight:bold;">Imagen no disponible (404)</p>
                                            <small style="color:#64748b; word-break:break-all; display:block; margin-top:5px;">${urlFinal}</small>
                                        </div>
                                    `;
                                };
 
                                if (fotos.length > 1) {
                                    document.getElementById("btn-izq").onclick = () => { indexImg = (indexImg - 1 + fotos.length) % fotos.length; mostrarFotoActual(); };
                                    document.getElementById("btn-der").onclick = () => { indexImg = (indexImg + 1) % fotos.length; mostrarFotoActual(); };
                                }
                            };
 
                            mostrarFotoActual();
                        };
 
                        pestaniasContainer.innerHTML = "";
                        gruposEncontrados.forEach((grupo, idx) => {
                            const btnTab = document.createElement("button");
                            btnTab.className = "fc-tab-btn";
                            btnTab.style.cssText = "padding:6px 14px; border:none; border-radius:6px; cursor:pointer; font-size:0.85rem; white-space:nowrap; transition:all 0.2s;";
                            btnTab.innerHTML = `${grupo.leyenda} <span style="background:rgba(0,0,0,0.15); padding:2px 6px; border-radius:10px; font-size:0.75rem;">${grupo.fotos.length}</span>`;
 
                            btnTab.onclick = () => renderizarCarruselGrupo(idx);
                            pestaniasContainer.appendChild(btnTab);
                        });
 
                        renderizarCarruselGrupo(grupoActivoIndex);
                    });
 
                    filaTarjetas.appendChild(tarjeta);
                    tarjetasCreadas.push({ trabajo: f, el: tarjeta, lat, lon, marcador });
                }
            });
 
            // ==============================================================
            // ⏱️ SEPARADORES CON EL TIEMPO DE TRASLADO
            // ==============================================================
            const alertas = [];
            let maxTraslado = 0;
            let conHoras = 0;
 
            for (let k = 0; k < tarjetasCreadas.length - 1; k++) {
                const actual = tarjetasCreadas[k];
                const siguiente = tarjetasCreadas[k + 1];
 
                const finActual = aMinutos(actual.trabajo["HORA"]);
                const iniSiguiente = aMinutos(siguiente.trabajo["HORA INI"]);
 
                const sep = document.createElement("div");
                sep.className = "separador-traslado";
 
                if (finActual === null || iniSiguiente === null) {
                    sep.classList.add("st-ok");
                    sep.innerHTML = `<div class="st-linea"><i class="fas fa-angle-right"></i></div>`;
                } else {
                    conHoras++;
                    const diferencia = iniSiguiente - finActual;
                    const umbral = umbralEntre(actual.trabajo, siguiente.trabajo);
 
                    if (diferencia < 0) {
                        sep.classList.add("st-ok");
                        sep.title = "Los horarios se superponen";
                        sep.innerHTML = `<div class="st-linea"><i class="fas fa-angle-right"></i></div>`;
                    } else {
                        if (diferencia > maxTraslado) maxTraslado = diferencia;
 
                        let nivel = "st-ok", icono = "fa-angle-right";
                        if (diferencia > umbral) {
                            nivel = "st-alto";
                            icono = "fa-triangle-exclamation";
                        } else if (diferencia > umbral * 0.7) {
                            nivel = "st-aviso";
                            icono = "fa-clock";
                        }
 
                        sep.classList.add(nivel);
                        sep.title = `${actual.trabajo["HORA"]} → ${siguiente.trabajo["HORA INI"]}`
                                  + ` · ${formatoLargo(diferencia)} (límite ${umbral} min)`;
                        sep.innerHTML = `<div class="st-linea"><i class="fas ${icono}"></i>${compacto(diferencia)}</div>`;
 
                        if (diferencia > umbral) {
                            alertas.push({ indiceDestino: k + 1, minutos: diferencia, umbral, sepEl: sep });
                        }
                    }
                }
 
                actual.el.insertAdjacentElement("afterend", sep);
            }
 
            console.log(`⏱️ [TRASLADOS] tarjetas: ${tarjetasCreadas.length} | con horas válidas: ${conHoras} `
                      + `| traslado máximo: ${maxTraslado} min | sobretiempos: ${alertas.length}`);
            if (alertas.length === 0 && conHoras === 0) {
                console.warn('⚠️ [TRASLADOS] Ninguna tarjeta tiene "HORA INI" y "HORA" válidas: no se puede calcular el tiempo entre registros.');
            }
 
            // ==============================================================
            // 🔴 PANEL DE ALERTAS EN LA CABECERA
            // ==============================================================
            // Se busca DENTRO del contenedor, no en todo el documento: si el id
            // existiera en otra vista oculta, getElementById devolvía ese y el
            // panel quedaba vacío sin avisar.
            let panelAlertas = contenedor.querySelector("#panel-alertas");
 
            // Respaldo: si por lo que sea no está, se crea al vuelo en la cabecera
            if (!panelAlertas) {
                console.warn('⚠️ [ALERTAS] No se encontró #panel-alertas; se crea automáticamente.');
                const resumen = contenedor.querySelector("#resumen-ruta") || contenedor.firstElementChild;
                if (resumen) {
                    panelAlertas = document.createElement("div");
                    panelAlertas.id = "panel-alertas";
                    panelAlertas.style.cssText = "display:flex; align-items:center; gap:6px; min-width:0;";
                    resumen.prepend(panelAlertas);
                }
            }
 
            if (panelAlertas) {
                if (alertas.length === 0) {
                    panelAlertas.innerHTML = `
                        <span class="sin-alertas">
                            <i class="fas fa-circle-check"></i> Sin sobretiempos
                        </span>`;
                } else {
                    // Tiempo perdido = minutos por encima del límite permitido
                    const minutosPerdidos = alertas.reduce((acc, a) => acc + (a.minutos - a.umbral), 0);
                    const esperaTotal = alertas.reduce((acc, a) => acc + a.minutos, 0);
 
                    // 🔎 Desglose para verificar el cálculo
                    console.table(alertas.map((a, i) => ({
                        "#": i + 1,
                        "Desde (fin)": tarjetasCreadas[a.indiceDestino - 1].trabajo["HORA"],
                        "Hasta (ini)": tarjetasCreadas[a.indiceDestino].trabajo["HORA INI"],
                        "Actividad": tarjetasCreadas[a.indiceDestino].trabajo["ACTIVIDAD"],
                        "Espera (min)": a.minutos,
                        "Límite (min)": a.umbral,
                        "Exceso (min)": a.minutos - a.umbral,
                        "Suministro": tarjetasCreadas[a.indiceDestino].trabajo["SUMINISTRO"]
                    })));
                    console.log(`🧮 [TOTALES] Espera acumulada: ${esperaTotal} min | `
                              + `Exceso sobre el límite (tiempo perdido): ${minutosPerdidos} min`);
 
                    panelAlertas.innerHTML = `
                        <div class="alerta-barra">
                            <div class="alerta-resumen"
                                 title="Suma del tiempo transcurrido entre registros en las paradas que superan el límite (10 min entre lecturas, 30 min en otras actividades).&#10;Solo el excedente sobre el límite: ${formatoLargo(minutosPerdidos)}">
                                <i class="fas fa-triangle-exclamation" style="font-size:0.7rem;"></i>
                                <span class="ar-conteo">${alertas.length} sobretiempo${alertas.length > 1 ? 's' : ''}</span>
                                <span class="ar-sep">·</span>
                                <span class="ar-perdido">${formatoLargo(esperaTotal)}</span>
                                <span class="ar-etiqueta">perdidos</span>
                            </div>
                            <div class="alerta-divisor"></div>
                            <button class="nav-alerta-btn" id="alerta-anterior" title="Sobretiempo anterior">❮</button>
                            <div id="chips-alertas"></div>
                            <button class="nav-alerta-btn" id="alerta-siguiente" title="Sobretiempo siguiente">❯</button>
                        </div>`;
 
                    // Referencias dentro del propio panel (evita ids repetidos)
                    const chipsCont = panelAlertas.querySelector("#chips-alertas");
                    const btnAnterior = panelAlertas.querySelector("#alerta-anterior");
                    const btnSiguiente = panelAlertas.querySelector("#alerta-siguiente");
                    let alertaActual = -1;
 
                    const irAAlerta = (idx) => {
                        if (idx < 0 || idx >= alertas.length) return;
                        alertaActual = idx;
 
                        const alerta = alertas[idx];
                        const destino = tarjetasCreadas[alerta.indiceDestino];
 
                        chipsCont.querySelectorAll(".chip-alerta")
                                 .forEach((c, i) => c.classList.toggle("activo", i === idx));
                        const chipActivo = chipsCont.children[idx];
                        if (chipActivo) chipActivo.scrollIntoView({ behavior: "smooth", inline: "center", block: "nearest" });
 
                        document.querySelectorAll(".mini-tarjeta").forEach(t => {
                            t.classList.remove("activa");
                            t.classList.remove("resaltada-alerta");
                        });
                        destino.el.classList.add("activa", "resaltada-alerta");
                        destino.el.scrollIntoView({ behavior: "smooth", inline: "center", block: "nearest" });
 
                        alerta.sepEl.classList.remove("destacado");
                        void alerta.sepEl.offsetWidth;
                        alerta.sepEl.classList.add("destacado");
 
                        mapa.flyTo([destino.lat, destino.lon], Math.max(mapa.getZoom(), 16), { duration: 0.8 });
                        resaltarMarcador(destino.marcador);
                    };
 
                    alertas.forEach((alerta, idx) => {
                        const chip = document.createElement("button");
                        chip.className = "chip-alerta";
                        chip.textContent = idx + 1;
                        chip.title = `${formatoLargo(alerta.minutos)} de espera (límite ${alerta.umbral} min)`
                                   + ` · antes de ${tarjetasCreadas[alerta.indiceDestino].trabajo["SUMINISTRO"] || "-"}`;
                        chip.onclick = () => irAAlerta(idx);
                        chipsCont.appendChild(chip);
                    });
 
                    btnAnterior.onclick = () =>
                        irAAlerta(alertaActual <= 0 ? alertas.length - 1 : alertaActual - 1);
                    btnSiguiente.onclick = () =>
                        irAAlerta(alertaActual >= alertas.length - 1 ? 0 : alertaActual + 1);
 
                    console.log(`🔴 [ALERTAS] Panel dibujado con ${alertas.length} círculos.`);
                }
            }
 
            // ==============================================================
            // DIBUJAR LÍNEAS DE RUTA EN EL MAPA (mismo umbral que las tarjetas)
            // ==============================================================
            if (puntos.length > 1) {
                for (let i = 0; i < puntos.length - 1; i++) {
                    const finActual = aMinutos(tarjetasCreadas[i]?.trabajo["HORA"]);
                    const iniSig = aMinutos(tarjetasCreadas[i + 1]?.trabajo["HORA INI"]);
                    const umbral = umbralEntre(tarjetasCreadas[i]?.trabajo, tarjetasCreadas[i + 1]?.trabajo);
 
                    let colorLinea = '#4678a6';
                    if (finActual !== null && iniSig !== null && (iniSig - finActual) > umbral) {
                        colorLinea = '#e74c3c';
                    }
 
                    L.polyline([puntos[i], puntos[i + 1]], {
                        color: colorLinea, weight: colorLinea === '#e74c3c' ? 3 : 2
                    }).addTo(mapa);
                }
 
                const rutaTotal = L.polyline(puntos, { color: "#00000000" }).addTo(mapa);
                if (L.polylineDecorator) {
                    L.polylineDecorator(rutaTotal, { patterns: [{ offset: '2%', repeat: '8%', symbol: L.Symbol.arrowHead({ pixelSize: 7, pathOptions: { color: '#c0392b', weight: 2 } }) }] }).addTo(mapa);
                }
                mapa.fitBounds(rutaTotal.getBounds(), { padding: [20, 20] });
            } else if (puntos.length === 1) {
                mapa.setView(puntos[0], 17);
            }
 
        } catch (errorMapa) {
            console.error("❌ [ERROR RENDERIZANDO MAPA]:", errorMapa);
        }
    }, 300);
}

/* ==========================================
   LLENADO DINÁMICO DE FILTROS (PRODUCCIÓN)
========================================== */

// 1. Asignar los "escuchadores" a los campos de fecha
document.getElementById('filtro-prod-inicio').addEventListener('change', cargarFiltrosDinamicos);
document.getElementById('filtro-prod-fin').addEventListener('change', cargarFiltrosDinamicos);

function cargarFiltrosDinamicos() {
    const fInicio = document.getElementById('filtro-prod-inicio').value;
    const fFin = document.getElementById('filtro-prod-fin').value;

    const selectActividad = document.getElementById('filtro-prod-actividad');
    const selectOperario = document.getElementById('filtro-prod-operario');

    // Si falta alguna fecha, no hacemos la consulta al servidor
    if (!fInicio || !fFin) {
        selectActividad.innerHTML = '<option value="TODAS">-- Todas las actividades --</option>';
        selectOperario.innerHTML = '<option value="TODOS">-- Todos los operarios --</option>';
        return;
    }

    // Opcional: Mostrar un estado de "Cargando..." en los selectores
    selectActividad.innerHTML = '<option value="TODAS">Cargando actividades...</option>';
    selectOperario.innerHTML = '<option value="TODOS">Cargando operarios...</option>';

    // 2. Hacer la petición a nuestra nueva ruta en Flask
    fetch('/api/obtener_filtros_produccion', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ 
            fecha_inicio: fInicio, 
            fecha_fin: fFin 
        })
    })
    .then(response => response.json())
    .then(data => {
        if (data.error) throw new Error(data.error);

        // 3. Llenar el selector de Actividades
        selectActividad.innerHTML = '<option value="TODAS">-- Todas las actividades --</option>';
        data.actividades.forEach(act => {
            selectActividad.innerHTML += `<option value="${act}">${act}</option>`;
        });

        // 4. Llenar el selector de Operarios
        selectOperario.innerHTML = '<option value="TODOS">-- Todos los operarios --</option>';
        data.operarios.forEach(ope => {
            selectOperario.innerHTML += `<option value="${ope}">${ope}</option>`;
        });
    })
    .catch(err => {
        console.error("Error cargando filtros dinámicos:", err);
        selectActividad.innerHTML = '<option value="TODAS">-- Error al cargar --</option>';
        selectOperario.innerHTML = '<option value="TODOS">-- Error al cargar --</option>';
    });
}


function abrirModalCargas() {
    try {
        console.log("1. Botón clickeado. Buscando modal...");
        const modal = document.getElementById('modal-cargas');
        
        if (!modal) {
            alert("Error crítico: El navegador no encuentra el HTML con id='modal-cargas'. Revisa que el código HTML del modal esté pegado correctamente.");
            return;
        }
        
        modal.style.display = 'flex';
        console.log("2. Modal hecho visible. Buscando selects...");

                // Las áreas se piden al servidor, no se copian de otro elemento.
        // Así el modal también funciona para los supervisores limitados,
        // que no ven la barra de filtros.
        if (window.listaAreas.length === 0) {
            fetch('/api/obtener_areas')
                .then(r => r.json())
                .then(data => {
                    if (data.status === 'success') {
                        window.listaAreas = (data.areas || []).filter(Boolean);
                        llenarSelectAreasModal();
                    }
                })
                .catch(err => console.error("Error cargando áreas:", err));
        } else {
            llenarSelectAreasModal();
        }
        
        console.log("3. Seteando fechas e inicializando lista...");
        const inputFecha = document.getElementById('cargas-input-fecha');
        if (inputFecha) inputFecha.value = new Date().toISOString().split('T')[0];
        
        const lista = document.getElementById('cargas-body-lista');
        if (lista) {
            lista.innerHTML = `<div style="text-align: center; padding: 40px 20px; color: #94a3b8;">Selecciona un área para ver a los colaboradores.</div>`;
        }
        
        const suma = document.getElementById('cargas-total-suma');
        if (suma) suma.innerText = "0";

        console.log("4. Proceso de apertura finalizado con éxito.");

    } catch (error) {
        console.error("❌ ERROR CRÍTICO AL ABRIR EL MODAL:", error);
        alert("El código falló al intentar abrir el modal. Presiona F12 y revisa la consola.");
    }
}

/* ==========================================================================
   COMPONENTE DE SELECCIÓN MÚLTIPLE DE ÁREAS
   ========================================================================== */

function construirPanelAreas() {
    const lista = document.getElementById('ms-area-lista');
    if (!lista) return;

    if (window.listaAreas.length === 0) {
        lista.innerHTML = `<div class="ms-area-vacio">No hay áreas registradas</div>`;
        return;
    }

    lista.innerHTML = window.listaAreas.map((area, i) => `
        <label class="ms-area-item">
            <input type="checkbox" value="${escaparAtributo(area)}"
                   id="ms-area-chk-${i}" onchange="alternarArea(this)">
            <span title="${escaparAtributo(area)}">${area}</span>
        </label>
    `).join('');
}

function alternarPanelAreas(evento) {
    if (evento) evento.stopPropagation();
    const caja = document.getElementById('ms-area');
    if (!caja) return;
    const abierto = caja.classList.toggle('abierto');
    document.getElementById('ms-area-boton')?.setAttribute('aria-expanded', abierto ? 'true' : 'false');
}

function alternarArea(checkbox) {
    const area = checkbox.value;
    if (checkbox.checked) {
        if (!window.areasSeleccionadas.includes(area)) window.areasSeleccionadas.push(area);
    } else {
        window.areasSeleccionadas = window.areasSeleccionadas.filter(a => a !== area);
    }
    sincronizarAreas();
}

function marcarTodasLasAreas(marcar) {
    window.areasSeleccionadas = marcar ? [...window.listaAreas] : [];
    document.querySelectorAll('#ms-area-lista input[type="checkbox"]')
            .forEach(chk => { chk.checked = marcar; });
    sincronizarAreas();
}

function limpiarAreas() { marcarTodasLasAreas(false); }

/** Refresca el texto del botón, el contador y el input oculto. */
function sincronizarAreas() {
    const caja    = document.getElementById('ms-area');
    const texto   = document.getElementById('ms-area-texto');
    const oculto  = document.getElementById('filtro-prod-area');
    const conteo  = document.getElementById('ms-area-conteo');
    const chkTodas = document.getElementById('ms-area-chk-todas');

    const n = window.areasSeleccionadas.length;
    const total = window.listaAreas.length;

    if (texto) {
        if (n === 0)                        texto.innerText = '-- Todas las áreas --';
        else if (n === 1)                   texto.innerText = window.areasSeleccionadas[0];
        else if (n === total && total > 0)  texto.innerText = '-- Todas las áreas --';
        else                                texto.innerText = `${n} áreas seleccionadas`;
    }

    if (caja) caja.classList.toggle('con-seleccion', n > 0 && n < total);

    if (conteo) {
        conteo.innerText = n === 0 ? 'Sin filtro: se muestran todas'
                                   : `${n} de ${total} seleccionadas`;
    }

    if (chkTodas) {
        chkTodas.checked = (n === total && total > 0);
        chkTodas.indeterminate = (n > 0 && n < total);
    }

    if (oculto) {
        oculto.value = (n === 0 || n === total) ? 'TODAS'
                                                : window.areasSeleccionadas.join(',');
    }
}

/** Lo que se manda al servidor: [] significa todas. */
function obtenerAreasSeleccionadas() {
    const n = window.areasSeleccionadas.length;
    return (n === 0 || n === window.listaAreas.length) ? [] : [...window.areasSeleccionadas];
}

/** El <select> del modal de Cargas, que sigue siendo de una sola área. */
function llenarSelectAreasModal() {
    const select = document.getElementById('cargas-select-area');
    if (!select || window.listaAreas.length === 0) return;
    if (select.options.length > 1) return;

    select.innerHTML = '<option value="">-- Seleccione un área --</option>';
    window.listaAreas.forEach(area => {
        const op = document.createElement('option');
        op.value = area;
        op.textContent = area;
        select.appendChild(op);
    });
}

// Cerrar el panel al hacer clic fuera
document.addEventListener('click', function (e) {
    const caja = document.getElementById('ms-area');
    if (caja && caja.classList.contains('abierto') && !caja.contains(e.target)) {
        caja.classList.remove('abierto');
        document.getElementById('ms-area-boton')?.setAttribute('aria-expanded', 'false');
    }
});

// Cerrar con Escape
document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape') document.getElementById('ms-area')?.classList.remove('abierto');
});

function cerrarModalCargas() {
    document.getElementById('modal-cargas').style.display = 'none';
}

function cargarEmpleadosParaCarga() {
    const area = document.getElementById('cargas-select-area').value;
    const contenedor = document.getElementById('cargas-body-lista');

    if (!area || area === "TODAS") {
        contenedor.innerHTML = `<div style="text-align: center; padding: 40px 20px; color: #94a3b8; font-size: 0.85rem;">Por favor, selecciona un área específica.</div>`;
        document.getElementById('cargas-total-suma').innerText = "0";
        return;
    }
    
    contenedor.innerHTML = `<div style="text-align: center; padding: 30px;"><div class="loader2"></div><p style="font-size: 0.85rem; color:#64748b; margin-top:10px;">Cargando colaboradores...</p></div>`;

    fetch('/api/empleados_por_area', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ area: area })
    })
    .then(res => res.json())
    .then(data => {
        if (data.error) throw new Error(data.error);
        if (data.empleados.length === 0) {
            contenedor.innerHTML = `<div style="text-align: center; padding: 40px 20px; color: #ef4444; font-size: 0.85rem;">No hay colaboradores activos en esta área.</div>`;
            return;
        }

        let htmlLista = "";
        data.empleados.forEach(emp => {
            htmlLista += `
                <div style="display: flex; justify-content: space-between; align-items: center; padding: 8px 15px; border-bottom: 1px solid #f1f5f9; transition: background 0.2s;" onmouseover="this.style.background='#f8fafc'" onmouseout="this.style.background='white'">
                    <div style="font-size: 0.85rem; color: #334155; font-weight: 500; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; padding-right: 15px;" title="${emp.nombre}">
                        ${emp.nombre}
                    </div>
                    <input type="number" class="input-carga-dinamico" data-id="${emp.id_empleado}" min="0" placeholder="0" oninput="sumarCargasTotales()" style="width: 70px; padding: 6px; text-align: center; border: 1px solid #cbd5e1; border-radius: 4px; font-size: 0.9rem; color: #0f172a; outline: none; flex-shrink: 0;" onfocus="this.style.borderColor='var(--c-blue)'" onblur="this.style.borderColor='#cbd5e1'">
                </div>
            `;
        });
        
        contenedor.innerHTML = htmlLista;
        sumarCargasTotales();
        habilitarNavegacionTeclas();
    })
    .catch(err => {
        console.error(err);
        contenedor.innerHTML = `<div style="text-align: center; padding: 40px 20px; color: #ef4444; font-size: 0.85rem;">Error al cargar los empleados.</div>`;
    });
}

function habilitarNavegacionTeclas() {
    const contenedor = document.getElementById('cargas-body-lista');
    contenedor.removeEventListener('keydown', handleTeclasCargas);
    contenedor.addEventListener('keydown', handleTeclasCargas);
}

function handleTeclasCargas(e) {
    if (!e.target.classList.contains('input-carga-dinamico')) return;
    const inputs = Array.from(document.querySelectorAll('.input-carga-dinamico'));
    const index = inputs.indexOf(e.target);
    
    if (e.key === 'ArrowDown' || e.key === 'Enter') {
        e.preventDefault();
        if (index > -1 && index < inputs.length - 1) {
            inputs[index + 1].focus();
            inputs[index + 1].select();
        }
    } else if (e.key === 'ArrowUp') {
        e.preventDefault();
        if (index > 0) {
            inputs[index - 1].focus();
            inputs[index - 1].select();
        }
    }
}

function sumarCargasTotales() {
    const inputs = document.querySelectorAll('.input-carga-dinamico');
    let total = 0;
    inputs.forEach(input => { total += parseInt(input.value) || 0; });
    document.getElementById('cargas-total-suma').innerText = total;
}

window.empleadosExternosMemoria = []; // Variable global para la búsqueda

function cargarEmpleadosParaCarga() {
    const area = document.getElementById('cargas-select-area').value;
    const fecha = document.getElementById('cargas-input-fecha').value; // 🔥 Capturamos fecha
    const contenedor = document.getElementById('cargas-body-lista');

    if (!area || area === "TODAS" || !fecha) {
        contenedor.innerHTML = `<div style="text-align: center; padding: 40px 20px; color: #94a3b8; font-size: 0.85rem;">Por favor, selecciona un área específica.</div>`;
        return;
    }
    
    contenedor.innerHTML = `<div style="text-align: center; padding: 30px;"><div class="loader2"></div></div>`;

    fetch('/api/empleados_por_area', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, 
        body: JSON.stringify({ area: area, fecha: fecha }) // 🔥 Enviamos fecha
    }).then(res => res.json()).then(data => {
        let htmlLista = "";
        data.empleados.forEach(emp => {
            htmlLista += generarFilaEmpleado(emp.id_empleado, emp.nombre, emp.area_origen, emp.carga);
        });
        contenedor.innerHTML = htmlLista || `<div style="text-align: center; padding: 40px; color: #ef4444;">Sin colaboradores.</div>`;
        
        sumarCargasTotales();
        habilitarNavegacionTeclas();
        cargarApoyosExternos(area);
    });
}

function cargarApoyosExternos(areaActual) {
    fetch('/api/empleados_externos', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ area: areaActual })
    }).then(res => res.json()).then(data => {
        window.empleadosExternosMemoria = data.empleados;
        renderizarDropdownExternos(); // Dibujamos la lista inicial
    });
}

// Función que dibuja el menú desplegable
function renderizarDropdownExternos(filtro = "") {
    const dropdown = document.getElementById('cargas-dropdown-externo');
    dropdown.innerHTML = "";
    
    let filtrados = window.empleadosExternosMemoria;
    
    // Si el usuario escribió algo, filtramos ignorando mayúsculas/minúsculas
    if (filtro) {
        const txt = filtro.toLowerCase();
        filtrados = filtrados.filter(e => e.nombre.toLowerCase().includes(txt));
    }

    if (filtrados.length === 0) {
        dropdown.innerHTML = `<div style="padding: 10px; color: #ef4444; font-size: 0.8rem; text-align: center;">No se encontraron colaboradores.</div>`;
        return;
    }

    // Dibujamos las coincidencias
    filtrados.forEach(emp => {
        const div = document.createElement('div');
        div.style.cssText = "padding: 8px 12px; font-size: 0.8rem; color: #334155; cursor: pointer; border-bottom: 1px solid #f1f5f9; transition: background 0.2s;";
        div.innerHTML = `<strong>${emp.nombre}</strong> <span style="color:#94a3b8; font-size:0.7rem;">(${emp.area_origen})</span>`;
        
        div.onmouseover = () => div.style.background = "#f8fafc";
        div.onmouseout = () => div.style.background = "white";
        
        // Al hacer clic, pasamos el nombre al input visual y el ID al input oculto
        div.onclick = () => {
            document.getElementById('cargas-search-externo').value = emp.nombre;
            document.getElementById('cargas-val-externo').value = emp.id_empleado;
            dropdown.style.display = 'none';
        };
        dropdown.appendChild(div);
    });
}

function filtrarApoyosExternos() {
    const texto = document.getElementById('cargas-search-externo').value;
    document.getElementById('cargas-val-externo').value = ""; // Limpiamos el ID oculto por si borra
    renderizarDropdownExternos(texto);
    document.getElementById('cargas-dropdown-externo').style.display = 'block';
}

// Cierra el menú desplegable si el usuario hace clic en otra parte de la pantalla
document.addEventListener('click', function(e) {
    const searchInput = document.getElementById('cargas-search-externo');
    const dropdown = document.getElementById('cargas-dropdown-externo');
    if (searchInput && dropdown) {
        if (!searchInput.contains(e.target) && !dropdown.contains(e.target)) {
            dropdown.style.display = 'none';
        }
    }
});

function agregarEmpleadoExterno() {
    const idEmp = document.getElementById('cargas-val-externo').value;
    
    if (!idEmp) {
        alert("Por favor, busca y selecciona un colaborador de la lista desplegable.");
        return;
    }

    if (document.querySelector(`.input-carga-dinamico[data-id="${idEmp}"]`)) {
        alert("Este colaborador ya fue añadido a la lista.");
        return;
    }

    const emp = window.empleadosExternosMemoria.find(e => e.id_empleado == idEmp);
    const contenedor = document.getElementById('cargas-body-lista');
    
    // Inyectamos de forma segura sin borrar lo digitado
    contenedor.insertAdjacentHTML('beforeend', generarFilaEmpleado(emp.id_empleado, emp.nombre, emp.area_origen, 0));
    
    // Lo sacamos de la memoria para que no aparezca más en el buscador
    window.empleadosExternosMemoria = window.empleadosExternosMemoria.filter(e => e.id_empleado != idEmp);
    
    // Reseteamos el buscador
    document.getElementById('cargas-search-externo').value = "";
    document.getElementById('cargas-val-externo').value = "";
    renderizarDropdownExternos(); 
    
    habilitarNavegacionTeclas();
}

// 🔥 ACTUALIZADO: Recibe la carga de la base de datos
function generarFilaEmpleado(id, nombre, areaApoyo, cargaActual = 0) {
    let badgeApoyo = areaApoyo ? `<span style="font-size:0.6rem; color:#f97316; background:#fff7ed; padding:2px 5px; border-radius:4px; margin-left:6px; border: 1px solid #ffedd5;">Apoyo: ${areaApoyo}</span>` : "";
    let valueAttr = cargaActual > 0 ? `value="${cargaActual}"` : ""; // Si es 0, dejamos placeholder
    
    return `
        <div style="display: flex; justify-content: space-between; align-items: center; padding: 8px 15px; border-bottom: 1px solid #f1f5f9; transition: 0.2s;" onmouseover="this.style.background='#f8fafc'" onmouseout="this.style.background='white'">
            <div style="font-size: 0.85rem; color: #334155; font-weight: 500; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; padding-right: 15px;" title="${nombre}">
                ${nombre} ${badgeApoyo}
            </div>
            <input type="number" class="input-carga-dinamico" data-id="${id}" min="0" placeholder="0" ${valueAttr} oninput="sumarCargasTotales()" style="width: 70px; padding: 6px; text-align: center; border: 1px solid #cbd5e1; border-radius: 4px; font-size: 0.9rem; color: #0f172a; outline: none; flex-shrink: 0;" onfocus="this.style.borderColor='var(--c-blue)'" onblur="this.style.borderColor='#cbd5e1'">
        </div>
    `;
}

function guardarCargasDiarias() {
    const fecha = document.getElementById('cargas-input-fecha').value;
    const area = document.getElementById('cargas-select-area').value;
    const inputs = document.querySelectorAll('.input-carga-dinamico');
    const btnGuardar = document.getElementById('btn-guardar-cargas');
    
    if (!fecha || !area) { alert("Debes seleccionar una fecha y un área."); return; }
    
    let asignaciones = [];
    inputs.forEach(input => {
        let cantidad = parseInt(input.value) || 0;
        if (cantidad > 0) asignaciones.push({ id_empleado: input.getAttribute('data-id'), carga: cantidad });
    });
    
    if (asignaciones.length === 0) { alert("No has asignado carga a ningún empleado."); return; }

    btnGuardar.disabled = true;
    btnGuardar.innerHTML = `<i class="fas fa-spinner fa-spin"></i>`;

    fetch('/api/guardar_cargas', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ fecha: fecha, area: area, asignaciones: asignaciones })
    })
    .then(res => res.json())
    .then(data => {
        if (data.error) {
            alert("⚠️ " + data.error);
            return;
        }
        alert("✅ " + data.mensaje);
        // Se quitó la línea cerrarModalCargas() para mantener la lista visible
    })
    .catch(() => alert("Error de conexión."))
    .finally(() => {
        btnGuardar.disabled = false;
        btnGuardar.innerHTML = `Guardar Cargas`;
    });
}


window.modoProduccion = 'campo';          // 'campo' | 'digitacion'
window.digitacionData = null;             // respuesta de /api/matriz_digitacion
window.digitacionDetalle = [];            // fichas del analista abierto
 
/* Escala secuencial de un solo tono para el volumen diario.
   Texto oscuro sobre los pasos claros y blanco solo en el más oscuro,
   para que el número siempre se lea. */
const ESCALA_DIG = [
    { fondo: '#eff6ff', texto: '#1e3a8a' },
    { fondo: '#dbeafe', texto: '#1e3a8a' },
    { fondo: '#bfdbfe', texto: '#1e40af' },
    { fondo: '#93c5fd', texto: '#172554' },
    { fondo: '#1d4ed8', texto: '#ffffff' }
];
 
 
/* ==========================================================================
   CAMBIO DE MODO
   ========================================================================== */
function cambiarModoProduccion(modo) {
    window.modoProduccion = modo;
 
    document.querySelectorAll('.btn-modo-prod').forEach(btn => {
        const activo = btn.dataset.modo === modo;
        btn.classList.toggle('btn-modo-activo', activo);
        btn.setAttribute('aria-pressed', activo ? 'true' : 'false');
 
        // Respaldo por si el CSS externo no está cargando
        btn.style.background  = activo ? '#1e293b' : '#ffffff';
        btn.style.borderColor = activo ? '#1e293b' : '#cbd5e1';
        btn.style.color       = activo ? '#ffffff' : '#475569';
    });
 
    const esDig = modo === 'digitacion';
 
    const grupoActividad = document.getElementById('filtro-prod-actividad')?.closest('div');
    if (grupoActividad) grupoActividad.style.display = esDig ? 'none' : '';
 
    const selectPersona = document.getElementById('filtro-prod-operario');
    const labelPersona = selectPersona?.closest('div')?.querySelector('label');
    if (labelPersona) labelPersona.innerText = esDig ? 'Analista' : 'Operario';
    if (selectPersona) {
        selectPersona.innerHTML = esDig
            ? '<option value="TODOS">-- Todos los analistas --</option>'
            : '<option value="TODOS">-- Todos los operarios --</option>';
    }
 
    cerrarPanelOperario();
    if (typeof cerrarPanelAnalista === 'function') cerrarPanelAnalista();
 
    const thead = document.querySelector('#tabla-produccion thead tr');
    const tbody = document.getElementById('body-tabla-produccion');
    if (thead) thead.innerHTML = `<th class="col-sticky-left" style="min-width:140px;">${esDig ? 'Analista' : 'Colaborador'}</th>
        <th class="text-center" style="width:100%; color:#94a3b8; font-weight:normal;">Esperando generación...</th>`;
    if (tbody) tbody.innerHTML = `<tr><td colspan="2" class="text-center" style="padding:40px; color:#64748b;">
        <i class="fas ${esDig ? 'fa-keyboard' : 'fa-calendar-alt'}" style="font-size:2.5rem; margin-bottom:12px; color:#cbd5e1; display:block;"></i>
        Seleccione un rango de fechas y pulse <b>Generar Tabla</b>.</td></tr>`;
    limpiarPieTabla();
    const fIni = document.getElementById('filtro-prod-inicio')?.value;
    const fFin = document.getElementById('filtro-prod-fin')?.value;
    if (fIni && fFin) {
        if (esDig) cargarFiltrosDigitacion();
        else if (typeof cargarFiltrosDinamicos === 'function') cargarFiltrosDinamicos();
    }
}
 
 
/** El botón "Generar Tabla" llama a esta, que reparte según el modo. */
function generarProduccionSegunModo() {
    if (window.modoProduccion === 'digitacion') generarTablaDigitacion();
    else generarTablaProduccion();
}
 
 
function cargarFiltrosDigitacion() {
    const fIni = document.getElementById('filtro-prod-inicio').value;
    const fFin = document.getElementById('filtro-prod-fin').value;
    const select = document.getElementById('filtro-prod-operario');
    if (!fIni || !fFin || !select) return;
 
    fetch('/api/filtros_digitacion', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ fecha_inicio: fIni, fecha_fin: fFin })
    })
    .then(r => r.json())
    .then(data => {
        select.innerHTML = '<option value="TODOS">-- Todos los analistas --</option>';
        (data.analistas || []).forEach(nombre => {
            const op = document.createElement('option');
            op.value = nombre;
            op.textContent = nombre;
            select.appendChild(op);
        });
    })
    .catch(err => console.error('Error cargando analistas:', err));
}
 
 
/* ==========================================================================
   GENERAR LA MATRIZ
   ========================================================================== */
 
function generarTablaDigitacion() {
    const fIni = document.getElementById('filtro-prod-inicio').value;
    const fFin = document.getElementById('filtro-prod-fin').value;
    const areas = obtenerAreasSeleccionadas();
    const analista = document.getElementById('filtro-prod-operario').value;
 
    if (!fIni || !fFin) {
        alert('Por favor, seleccione un rango de fechas.');
        return;
    }
 
    const btn = document.querySelector('.prod-btn-search');
    const btnOriginal = `<i class="fas fa-search"></i> <span>Generar Tabla</span>`;
    btn.innerHTML = `<i class="fas fa-spinner fa-spin"></i> Generando...`;
 
    fetch('/api/matriz_digitacion', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
            fecha_inicio: fIni, fecha_fin: fFin,
            areas: areas,
            area: areas.length === 1 ? areas[0] : 'TODAS',
            analista: analista
        })
    })
    .then(r => r.json())
    .then(data => {
        if (data.error) throw new Error(data.error);
        window.digitacionData = data;
        dibujarMatrizDigitacion(data.fechas, data.analistas, data.resumen);
        cerrarPanelAnalista();
        btn.innerHTML = btnOriginal;
    })
    .catch(err => {
        console.error(err);
        alert('Error al generar la matriz de digitación.\n\n' + err.message);
        btn.innerHTML = btnOriginal;
    });
}
 
 
function dibujarMatrizDigitacion(fechas, analistas, resumen) {
    const thead = document.querySelector('#tabla-produccion thead tr');
    const tbody = document.getElementById('body-tabla-produccion');

    limpiarPieTabla();  
 
    if (!analistas || analistas.length === 0) {
        thead.innerHTML = `<th class="col-sticky-left">Analista</th>`;
        tbody.innerHTML = `<tr><td class="text-center" style="padding:40px; color:#64748b;">
            <i class="fas fa-inbox" style="font-size:2.5rem; color:#cbd5e1; display:block; margin-bottom:12px;"></i>
            No hay digitación registrada en este rango.</td></tr>`;
        return;
    }
 
    // ----------------------------------------------------------------------
    // Escala: el corte más alto es el mejor día del rango
    // ----------------------------------------------------------------------
    let maximoDia = 0;
    analistas.forEach(a => Object.values(a.dias).forEach(d => {
        if (d.fichas > maximoDia) maximoDia = d.fichas;
    }));
    const paso = Math.max(maximoDia / ESCALA_DIG.length, 1);
 
    const nivelDe = (fichas) =>
        Math.min(Math.floor((fichas - 0.0001) / paso), ESCALA_DIG.length - 1);
 
    // ----------------------------------------------------------------------
    // Cabecera
    // ----------------------------------------------------------------------
    const feriados = {
        "01/01": "Año Nuevo", "01/05": "Día del Trabajo", "07/06": "Día de la Bandera",
        "29/06": "San Pedro y San Pablo", "23/07": "Día de la FAP",
        "28/07": "Fiestas Patrias", "29/07": "Fiestas Patrias",
        "06/08": "Batalla de Junín", "30/08": "Santa Rosa de Lima",
        "08/10": "Combate de Angamos", "01/11": "Todos los Santos",
        "08/12": "Inmaculada Concepción", "09/12": "Batalla de Ayacucho", "25/12": "Navidad"
    };
 
    const fIniValor = document.getElementById('filtro-prod-inicio').value;
    let anio = fIniValor ? parseInt(fIniValor.split('-')[0]) : new Date().getFullYear();
    let mesPrevio = fIniValor ? parseInt(fIniValor.split('-')[1]) : 1;
 
    const domingos = {};
    let partesHead = [`<th class="col-sticky-left" title="Analista que digitó">Analista</th>`];
 
    fechas.forEach(fecha => {
        const [diaStr, mesStr] = fecha.split('/');
        const mes = parseInt(mesStr);
        if (mes < mesPrevio) anio++;
        mesPrevio = mes;
 
        const esDomingo = new Date(anio, mes - 1, parseInt(diaStr)).getDay() === 0;
        const feriado = feriados[fecha];
        domingos[fecha] = esDomingo;
 
        const clase = esDomingo ? 'col-domingo' : (feriado ? 'col-feriado' : '');
        partesHead.push(`<th class="text-center col-dia ${clase}" title="${feriado ? fecha + ' - ' + feriado : fecha}">${diaStr}</th>`);
    });
 
    partesHead.push(`
        <th class="text-center dig-col-total" title="Fichas digitadas en el rango">Fichas</th>
        <th class="text-center dig-col-total" title="Promedio por día trabajado">Prom.</th>
        <th class="text-center dig-col-total" title="Fichas por hora efectiva (jornada menos pausas)">F/h</th>
        <th class="col-sticky-right text-center dig-col-muerto" title="Tiempo muerto acumulado: pausas de más de ${resumen.umbral_pausa} min entre fichas">Muerto</th>`);
    thead.innerHTML = partesHead.join('');
 
    // ----------------------------------------------------------------------
    // Filas (se arma todo en memoria y se asigna una sola vez)
    // ----------------------------------------------------------------------
    const filas = [];
 
    analistas.forEach((a, index) => {
        const etiquetaSinEnlazar = a.enlazado ? '' :
            `<span class="dig-chip-aviso" title="Este nombre no coincide con ningún empleado: no se puede cruzar con asistencia">sin enlazar</span>`;
 
        let fila = `<tr id="fila-analista-${index}" class="fila-operario-matriz">
            <td class="col-sticky-left font-bold prod-celda-click" title="Ver detalle de ${escaparAtributo(a.nombre)}" onclick="abrirPanelAnalista(${index})">
                <div style="display:flex; justify-content:space-between; align-items:center; gap:6px;">
                    <span style="overflow:hidden; text-overflow:ellipsis; white-space:nowrap;">${a.nombre}${etiquetaSinEnlazar}</span>
                    <i class="fas fa-chevron-right prod-icon-click"></i>
                </div>
            </td>`;
 
        let minutosEfectivos = 0;
 
        fechas.forEach(fecha => {
            const d = a.dias[fecha];
            const clase = domingos[fecha] ? 'col-domingo' : '';
 
            if (!d) {
                fila += `<td class="col-dia text-center ${clase}"><span class="bg-vacio">-</span></td>`;
                return;
            }
 
            minutosEfectivos += d.minutos_efectivos || 0;
 
            const nivel = ESCALA_DIG[nivelDe(d.fichas)];
            const tieneMuerto = d.pausas > 0;
 
            const detalle = `${fecha} · ${d.fichas} fichas`
                + `\nJornada: ${d.primera} a ${d.ultima}`
                + (d.fichas_hora ? `\nRitmo: ${d.fichas_hora} fichas/hora` : '')
                + (tieneMuerto ? `\n⚠ ${d.pausas} pausa(s), ${formatoMinutosDig(d.minutos_perdidos)} sin actividad` : '');
 
            fila += `<td class="col-dia ${clase}">
                <div class="dig-celda ${tieneMuerto ? 'dig-celda-muerto' : ''}"
                     style="background:${nivel.fondo}; color:${nivel.texto};"
                     title="${escaparAtributo(detalle)}">${d.fichas}</div>
            </td>`;
        });
 
        const fichasHora = minutosEfectivos >= 30
            ? (a.total / (minutosEfectivos / 60)).toFixed(1) : '-';
 
        // El tiempo muerto es un estado, no una serie: ámbar reservado + icono
        const muertoAlto = a.minutos_perdidos >= 120;
        const claseMuerto = a.minutos_perdidos === 0 ? 'dig-muerto-cero'
                          : (muertoAlto ? 'dig-muerto-alto' : 'dig-muerto-medio');
 
        fila += `
            <td class="text-center dig-col-total" style="font-weight:700; color:#1e293b;">${a.total}</td>
            <td class="text-center dig-col-total">${a.promedio_diario}</td>
            <td class="text-center dig-col-total">${fichasHora}</td>
            <td class="col-sticky-right text-center ${claseMuerto}"
                title="${a.pausas} pausa(s) de más de ${resumen.umbral_pausa} minutos">
                ${a.minutos_perdidos > 0
                    ? `<i class="fas fa-hourglass-half" style="font-size:0.6rem; margin-right:3px;"></i>${formatoMinutosDig(a.minutos_perdidos)}`
                    : '—'}
            </td>
        </tr>`;
 
        filas.push(fila);
    });
 
    tbody.innerHTML = filas.join('');
 
    // ----------------------------------------------------------------------
    // Pie con los totales del rango
    // ----------------------------------------------------------------------
    const tfoot = document.getElementById('foot-tabla-produccion');
    if (tfoot) {
        tfoot.innerHTML = `<tr>
            <td class="col-sticky-left" style="font-weight:700; color:#1e293b;">
                ${resumen.total_fichas} fichas · ${resumen.analistas} analistas
            </td>
            <td colspan="${fechas.length + 4}" style="color:#475569; font-size:0.78rem; padding:6px 10px;">
                Promedio ${resumen.promedio_diario} fichas por día
                ${resumen.sin_enlazar > 0
                    ? ` · <span style="color:#b45309;">${resumen.sin_enlazar} analista(s) sin enlazar a un empleado</span>`
                    : ''}
            </td>
        </tr>`;
    }
}

function limpiarPieTabla() {
    const tfoot = document.getElementById('foot-tabla-produccion');
    if (tfoot) tfoot.innerHTML = '';
}
 
 
/* ==========================================================================
   HORARIO DE LA OPERACIÓN
   Ajusta estos valores si cambia la jornada.
   ========================================================================== */
const JORNADA_DIG = {
    inicio: 8 * 60 + 30,        // 08:30 — entrada
    fin:    17 * 60 + 30,       // 17:30 — salida: a partir de aquí es hora extra
 
    // Ventana donde buscar el refrigerio. No se fija a una hora concreta
    // porque unos lo toman 13:00-14:00 y otros 13:30-14:30.
    refriDesde: 12 * 60 + 30,   // 12:30
    refriHasta: 15 * 60,        // 15:00
    refriMin: 35,               // una pausa más corta no es un almuerzo
    refriMax: 95                // una más larga ya es otra cosa
};
 
 
/* ==========================================================================
   ANÁLISIS DE UN DÍA
   Una sola función calcula todo; la usan la lista de días y la línea de
   tiempo, así no hay dos cuentas distintas del mismo número.
   ========================================================================== */
function analizarDiaDigitacion(fichasDia, umbral) {
    const fichas = (fichasDia || [])
        .filter(f => f.minuto_ini != null)
        .slice()
        .sort((a, b) => a.minuto_ini - b.minuto_ini);
 
    if (fichas.length === 0) return null;
 
    const finDe = (f) => f.minuto_fin ?? f.minuto_ini;
 
    // ----------------------------------------------------------------------
    // Pausas entre fichas
    // ----------------------------------------------------------------------
    const pausas = [];
    for (let i = 1; i < fichas.length; i++) {
        const desde = finDe(fichas[i - 1]);
        const hasta = fichas[i].minuto_ini;
        const minutos = hasta - desde;
        if (minutos <= 0) continue;
        pausas.push({ indice: i, desde, hasta, minutos, tipo: null });
    }
 
    // ----------------------------------------------------------------------
    // El refrigerio: la pausa más larga dentro de la ventana del mediodía
    // ----------------------------------------------------------------------
    let refrigerio = null;
    pausas.forEach(p => {
        const enVentana = p.desde >= JORNADA_DIG.refriDesde && p.desde <= JORNADA_DIG.refriHasta;
        const duracionPlausible = p.minutos >= JORNADA_DIG.refriMin && p.minutos <= JORNADA_DIG.refriMax;
        if (enVentana && duracionPlausible && (!refrigerio || p.minutos > refrigerio.minutos)) {
            refrigerio = p;
        }
    });
    if (refrigerio) refrigerio.tipo = 'refrigerio';
 
    // El resto de pausas largas sí son tiempo muerto
    pausas.forEach(p => {
        if (p.tipo !== 'refrigerio' && p.minutos > umbral) p.tipo = 'muerta';
    });
 
    // ----------------------------------------------------------------------
    // Clasificar cada ficha por tramo horario
    // ----------------------------------------------------------------------
    fichas.forEach(f => {
        const fin = finDe(f);
        f._extra = fin >= JORNADA_DIG.fin;
        f._antes = f.minuto_ini < JORNADA_DIG.inicio;
    });
 
    const primera = fichas[0].minuto_ini;
    const ultima = finDe(fichas[fichas.length - 1]);
 
    const fichasExtra = fichas.filter(f => f._extra);
    const fichasAntes = fichas.filter(f => f._antes);
    const fichasJornada = fichas.filter(f => !f._extra && !f._antes);
 
    // ----------------------------------------------------------------------
    // Tiempo muerto, separado por tramo
    // ----------------------------------------------------------------------
    const muertas = pausas.filter(p => p.tipo === 'muerta');
    const muertasExtra = muertas.filter(p => p.desde >= JORNADA_DIG.fin);
    const muertasJornada = muertas.filter(p => p.desde < JORNADA_DIG.fin);
 
    const minutosMuertoExtra = muertasExtra.reduce((s, p) => s + p.minutos, 0);
    const minutosMuertoJornada = muertasJornada.reduce((s, p) => s + p.minutos, 0);
 
    // ----------------------------------------------------------------------
    // Permanencia y ritmo
    // ----------------------------------------------------------------------
    const minutosExtra = ultima > JORNADA_DIG.fin ? (ultima - JORNADA_DIG.fin) : 0;
    const finJornadaReal = Math.min(ultima, JORNADA_DIG.fin);
    const minutosJornada = Math.max(finJornadaReal - primera, 0);
 
    const efectivosJornada = Math.max(
        minutosJornada - minutosMuertoJornada - (refrigerio ? refrigerio.minutos : 0), 0);
    const efectivosExtra = Math.max(minutosExtra - minutosMuertoExtra, 0);
 
    const ritmo = (cantidad, minutos) =>
        minutos >= 15 ? +(cantidad / (minutos / 60)).toFixed(1) : null;
 
    const ritmoJornada = ritmo(fichasJornada.length + fichasAntes.length, efectivosJornada);
    const ritmoExtra = ritmo(fichasExtra.length, efectivosExtra);
 
    // El dato que permite decidir: ¿la hora extra rinde como la jornada?
    const eficienciaExtra = (ritmoJornada && ritmoExtra)
        ? Math.round((ritmoExtra / ritmoJornada) * 100)
        : null;
 
    return {
        fichas,
        pausas,
        refrigerio,
        primera,
        ultima,
        totalFichas: fichas.length,
 
        fichasJornada: fichasJornada.length,
        fichasExtra: fichasExtra.length,
        fichasAntes: fichasAntes.length,
 
        minutosJornada,
        minutosExtra,
        efectivosJornada,
        efectivosExtra,
 
        minutosMuertoJornada,
        minutosMuertoExtra,
        minutosMuertoTotal: minutosMuertoJornada + minutosMuertoExtra,
        conteoPausas: muertas.length,
 
        ritmoJornada,
        ritmoExtra,
        eficienciaExtra,
 
        salioTarde: minutosExtra > 0
    };
}
 
 
/** 870 -> "14:30" */
function minutoATexto(minuto) {
    const h = Math.floor(minuto / 60), m = minuto % 60;
    return `${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}`;
}
 
 
/* ==========================================================================
   PANEL DEL ANALISTA
   ========================================================================== */
function abrirPanelAnalista(index) {
    const layout = document.getElementById('prod-split-layout');
    const panel = document.getElementById('prod-side-panel');
    const a = window.digitacionData?.analistas?.[index];
    if (!a) return;
 
    document.querySelectorAll('.fila-operario-matriz').forEach(f => f.classList.remove('fila-activa-matriz'));
    document.getElementById(`fila-analista-${index}`)?.classList.add('fila-activa-matriz');
 
    layout.classList.add('panel-open');
    panel.innerHTML = `
        <div class="panel-header" style="padding:15px 20px;">
            <div class="panel-header-info">
                <h3 style="font-size:1.1rem; font-weight:700;">
                    <i class="fas fa-keyboard" style="color:#1d4ed8; margin-right:6px;"></i>${a.nombre}
                </h3>
            </div>
            <button class="panel-close-btn" onclick="cerrarPanelAnalista()">×</button>
        </div>
        <div style="flex:1; display:flex; flex-direction:column; justify-content:center; align-items:center; color:#64748b;">
            <div class="loader2" style="margin-bottom:15px;"></div>
            <p style="font-size:0.85rem;">Cargando la jornada...</p>
        </div>`;
 
    const fIni = document.getElementById('filtro-prod-inicio').value;
    const fFin = document.getElementById('filtro-prod-fin').value;
 
    fetch('/api/detalle_digitacion', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
            id_analista: a.id,
            analista: a.nombre,
            fecha_inicio: fIni,
            fecha_fin: fFin
        })
    })
    .then(r => r.json())
    .then(data => {
        if (data.error) throw new Error(data.error);
        window.digitacionDetalle = data.fichas || [];
        window.digitacionUmbral = data.umbral_pausa || 15;
 
        if (window.digitacionDetalle.length === 0) {
            panel.innerHTML = `
                <div class="panel-header" style="padding:15px 20px;">
                    <div class="panel-header-info"><h3><i class="fas fa-keyboard"></i> ${a.nombre}</h3></div>
                    <button class="panel-close-btn" onclick="cerrarPanelAnalista()">×</button>
                </div>
                <div style="padding:40px; text-align:center; color:#64748b;">
                    <i class="fas fa-folder-open fa-2x"></i><p>Sin fichas digitadas en el rango.</p>
                </div>`;
            return;
        }
 
        // ------------------------------------------------------------------
        // Agrupar por día y analizar cada uno
        // ------------------------------------------------------------------
        const porDia = {};
        window.digitacionDetalle.forEach(f => {
            (porDia[f.dia] = porDia[f.dia] || []).push(f);
        });
 
        const dias = Object.keys(porDia).sort((x, y) => {
            const a1 = x.split('/'), b1 = y.split('/');
            return new Date(a1[2], a1[1] - 1, a1[0]) - new Date(b1[2], b1[1] - 1, b1[0]);
        });
 
        window.digitacionPorDia = porDia;
        window.digitacionAnalisis = {};
        dias.forEach(d => {
            window.digitacionAnalisis[d] = analizarDiaDigitacion(porDia[d], window.digitacionUmbral);
        });
 
        // ------------------------------------------------------------------
        // Resumen de horas extras de todo el rango
        // ------------------------------------------------------------------
        const resumenHE = {
            dias: 0, minutos: 0, fichas: 0, muerto: 0,
            efectivosExtra: 0, fichasJornada: 0, efectivosJornada: 0
        };
 
        dias.forEach(d => {
            const an = window.digitacionAnalisis[d];
            if (!an) return;
            resumenHE.fichasJornada += an.fichasJornada + an.fichasAntes;
            resumenHE.efectivosJornada += an.efectivosJornada;
            if (an.salioTarde) {
                resumenHE.dias++;
                resumenHE.minutos += an.minutosExtra;
                resumenHE.fichas += an.fichasExtra;
                resumenHE.muerto += an.minutosMuertoExtra;
                resumenHE.efectivosExtra += an.efectivosExtra;
            }
        });
 
        const ritmoGlobalJornada = resumenHE.efectivosJornada >= 30
            ? resumenHE.fichasJornada / (resumenHE.efectivosJornada / 60) : null;
        const ritmoGlobalExtra = resumenHE.efectivosExtra >= 30
            ? resumenHE.fichas / (resumenHE.efectivosExtra / 60) : null;
        const eficienciaGlobal = (ritmoGlobalJornada && ritmoGlobalExtra)
            ? Math.round((ritmoGlobalExtra / ritmoGlobalJornada) * 100) : null;
 
        let chipResumenHE = '';
        if (resumenHE.dias > 0) {
            const pctFichas = Math.round((resumenHE.fichas / (a.total || 1)) * 100);
            const detalle = `Horas extras en el rango (desde las ${minutoATexto(JORNADA_DIG.fin)})\n\n`
                + `${resumenHE.dias} día(s) con permanencia extra\n`
                + `${formatoMinutosDig(resumenHE.minutos)} en total\n`
                + `${resumenHE.fichas} fichas digitadas (${pctFichas}% de su producción)\n`
                + (resumenHE.muerto > 0 ? `${formatoMinutosDig(resumenHE.muerto)} de tiempo muerto dentro de esas horas\n` : '')
                + (eficienciaGlobal != null
                    ? `\nRinde al ${eficienciaGlobal}% de su ritmo en jornada normal`
                    : '');
 
            chipResumenHE = `<span class="dig-resumen-extra" title="${escaparAtributo(detalle)}">
                    <i class="fas fa-moon"></i> ${formatoMinutosDig(resumenHE.minutos)} extra · ${resumenHE.fichas} fichas
                 </span>`;
        }
 
        // ------------------------------------------------------------------
        // Perfil por hora (igual que antes, pero guardando el tramo)
        // ------------------------------------------------------------------
        const perfilPorDia = {};
        const acumuladoRango = {};
        let horaMin = 23, horaMax = 0, maximoBarra = 0;
 
        dias.forEach(dia => {
            const conteo = {};
            porDia[dia].forEach(f => {
                if (f.minuto_fin == null) return;
                const h = Math.floor(f.minuto_fin / 60);
                conteo[h] = (conteo[h] || 0) + 1;
                acumuladoRango[h] = (acumuladoRango[h] || 0) + 1;
                if (h < horaMin) horaMin = h;
                if (h > horaMax) horaMax = h;
            });
            perfilPorDia[dia] = conteo;
            Object.values(conteo).forEach(v => { if (v > maximoBarra) maximoBarra = v; });
        });
 
        const promedioRango = {};
        Object.keys(acumuladoRango).forEach(h => {
            promedioRango[h] = acumuladoRango[h] / dias.length;
        });
 
        window.digPerfil = {
            porDia: perfilPorDia,
            promedio: promedioRango,
            horaMin: horaMin <= horaMax ? horaMin : 6,
            horaMax: horaMin <= horaMax ? horaMax : 18,
            maximo: Math.max(maximoBarra, 1),
            dias: dias.length
        };
 
        // ------------------------------------------------------------------
        // Lista de días
        // ------------------------------------------------------------------
        const meses = ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"];
        let listaDias = '';
 
        dias.forEach((dia, i) => {
            const an = window.digitacionAnalisis[dia];
            if (!an) return;
 
            const partes = dia.split('/');
            const numeroDia = partes[0];
            const textoMes = meses[parseInt(partes[1], 10) - 1] || '';
 
            const rezagos = porDia[dia].map(f => f.dias_rezago).filter(v => v != null);
            const rezagoMedio = rezagos.length
                ? (rezagos.reduce((s, v) => s + v, 0) / rezagos.length).toFixed(1) : null;
 
            listaDias += `
                <div class="row-dia" id="row-dia-dig-${i}" onclick="dibujarTimelineDia('${dia}', ${i})">
                    <div class="row-dia-fecha">
                        <strong>${numeroDia}</strong>
                        <span>${textoMes}</span>
                    </div>
                    <div class="dig-stats">
                        <div title="Fichas digitadas"><i class="fas fa-keyboard"></i> <b>${an.totalFichas}</b> fichas</div>
                        <div title="Primera y última ficha"><i class="far fa-clock"></i> ${minutoATexto(an.primera)} - ${minutoATexto(an.ultima)}</div>
 
                        ${an.minutosMuertoTotal > 0
                            ? `<div title="${an.conteoPausas} pausa(s) de más de ${window.digitacionUmbral} min, sin contar el refrigerio" style="color:#b45309; font-weight:700;">
                                   <i class="fas fa-hourglass-half"></i> ${formatoMinutosDig(an.minutosMuertoTotal)} muerto</div>`
                            : `<div style="color:#047857;"><i class="fas fa-circle-check"></i> sin pausas</div>`}
 
                        ${an.salioTarde
                            ? `<div class="dig-dato-extra" title="Permanencia después de las ${minutoATexto(JORNADA_DIG.fin)}: ${formatoMinutosDig(an.minutosExtra)} · ${an.fichasExtra} fichas">
                                   <i class="fas fa-moon"></i> ${formatoMinutosDig(an.minutosExtra)} extra</div>`
                            : ''}
 
                        ${rezagoMedio != null
                            ? `<div title="Días promedio entre la ejecución en campo y la digitación"><i class="fas fa-clock-rotate-left"></i> ${rezagoMedio} d de rezago</div>`
                            : ''}
                    </div>
                    <div class="row-dia-arrow"><i class="fas fa-chevron-right"></i></div>
                </div>`;
        });
 
        panel.innerHTML = `
            <div class="panel-header" style="padding:15px 20px;">
                <div class="panel-header-info">
                    <h3 style="font-size:1.1rem; font-weight:700;">
                        <i class="fas fa-keyboard" style="color:#1d4ed8; margin-right:6px;"></i>${a.nombre}
                    </h3>
                    <div style="font-size:0.72rem; color:#64748b; margin-top:2px;">
                        ${a.total} fichas · ${a.dias_activos} días · promedio ${a.promedio_diario}/día
                        ${chipResumenHE}
                    </div>
                </div>
                <button class="panel-close-btn" onclick="cerrarPanelAnalista()">×</button>
            </div>
 
            <div class="dig-perfil" id="dig-perfil-host"></div>
 
            <div class="panel-content-wrapper">
                <div class="panel-lista-dias">${listaDias}</div>
                <div class="panel-mapa-view" id="panel-timeline-view"></div>
            </div>`;
 
        dibujarTimelineDia(dias[0], 0);
    })
    .catch(err => {
        console.error('Error en el detalle de digitación:', err);
        panel.innerHTML = `
            <div class="panel-header">
                <button class="panel-close-btn" onclick="cerrarPanelAnalista()">×</button>
            </div>
            <div style="padding:20px; text-align:center; color:#e74c3c;">
                No se pudo cargar el detalle. ${err.message}
            </div>`;
    });
}

function dibujarPerfilHoras(dia) {
    const host = document.getElementById('dig-perfil-host');
    const perfil = window.digPerfil;
    if (!host || !perfil) return;
 
    const delDia = perfil.porDia[dia] || {};
    const totalDia = Object.values(delDia).reduce((s, v) => s + v, 0);
    const horaExtraDesde = Math.floor(JORNADA_DIG.fin / 60);
 
    let barras = '';
    let hayExtra = false;
 
    for (let h = perfil.horaMin; h <= perfil.horaMax; h++) {
        const valorDia = delDia[h] || 0;
        const valorProm = perfil.promedio[h] || 0;
        const esExtra = h >= horaExtraDesde;
        if (esExtra && valorDia > 0) hayExtra = true;
 
        const altoDia = Math.round((valorDia / perfil.maximo) * 100);
        const altoProm = Math.round((valorProm / perfil.maximo) * 100);
 
        const detalle = `${String(h).padStart(2, '0')}:00 — ${valorDia} ficha(s) este día`
            + `\nPromedio del rango a esa hora: ${valorProm.toFixed(1)}`
            + (esExtra ? `\nFuera de la jornada` : '');
 
        const color = valorDia > 0 ? (esExtra ? '#7c3aed' : '#1d4ed8') : 'transparent';
 
        barras += `
            <div class="dig-barra-hora" title="${escaparAtributo(detalle)}">
                <div class="dig-barra-pila">
                    <div class="dig-barra-prom" style="height:${Math.max(altoProm, valorProm > 0 ? 3 : 0)}%;"></div>
                    <div class="dig-barra-relleno" style="height:${Math.max(altoDia, valorDia > 0 ? 6 : 0)}%; background:${color};"></div>
                </div>
                <span class="dig-barra-etiqueta" style="${esExtra ? 'color:#7c3aed; font-weight:700;' : ''}">${h}</span>
            </div>`;
    }
 
    host.innerHTML = `
        <div class="dig-perfil-cabecera">
            <div class="dig-perfil-titulo">Fichas por hora · ${dia}</div>
            <div class="dig-perfil-leyenda">
                <span><i class="dig-punto" style="background:#1d4ed8;"></i> Este día (${totalDia})</span>
                ${hayExtra ? `<span><i class="dig-punto" style="background:#7c3aed;"></i> Fuera de jornada</span>` : ''}
                <span><i class="dig-punto" style="background:#e2e8f0;"></i> Promedio del rango</span>
            </div>
        </div>
        <div class="dig-perfil-barras">${barras}</div>`;
}
 
 
function cerrarPanelAnalista() {
    document.getElementById('prod-split-layout')?.classList.remove('panel-open');
    document.querySelectorAll('.fila-operario-matriz').forEach(f => f.classList.remove('fila-activa-matriz'));
}
 
 
/* --------------------------------------------------------------------------
   LÍNEA DE TIEMPO DE UN DÍA
   Cada ficha es un bloque sobre el eje de horas; los huecos por encima del
   umbral se marcan en rojo con los minutos.
   -------------------------------------------------------------------------- */
function dibujarTimelineDia(dia, indexFila) {
    const contenedor = document.getElementById('panel-timeline-view');
    if (!contenedor) return;
 
    document.querySelectorAll('.row-dia').forEach(el => el.classList.remove('activo'));
    document.getElementById(`row-dia-dig-${indexFila}`)?.classList.add('activo');
 
    dibujarPerfilHoras(dia);
 
    const umbral = window.digitacionUmbral || 15;
    const an = window.digitacionAnalisis?.[dia]
            || analizarDiaDigitacion(window.digitacionPorDia?.[dia], umbral);
 
    if (!an) {
        contenedor.innerHTML = `<div style="padding:30px; text-align:center; color:#64748b;">
            Este día no tiene horas registradas.</div>`;
        return;
    }
 
    const fichas = an.fichas;
    const finDe = (f) => f.minuto_fin ?? f.minuto_ini;
 
    // ----------------------------------------------------------------------
    // Eje: siempre incluye la hora de salida, para que la franja de horas
    // extras se vea aunque ese día nadie se haya quedado
    // ----------------------------------------------------------------------
    const horaDesde = Math.floor(Math.min(an.primera, JORNADA_DIG.inicio) / 60);
    const horaHasta = Math.min(Math.ceil(Math.max(an.ultima, JORNADA_DIG.fin) / 60), 24);
    const inicioEje = horaDesde * 60;
    const anchoEje = Math.max((horaHasta - horaDesde) * 60, 60);
 
    const posicion = (minuto) => ((minuto - inicioEje) / anchoEje) * 100;
 
    let reglas = '';
    for (let h = horaDesde; h <= horaHasta; h++) {
        reglas += `<div class="dig-tl-hora" style="left:${posicion(h * 60)}%;">
                <span>${String(h).padStart(2, '0')}</span>
            </div>`;
    }
 
    // Franja de fuera de jornada
    const izqExtra = posicion(JORNADA_DIG.fin);
    const zonaExtra = izqExtra < 100
        ? `<div class="dig-tl-zona-extra" style="left:${izqExtra}%; right:0;"><span>EXTRA</span></div>`
        : '';
 
    // ----------------------------------------------------------------------
    // Bloques de ficha
    // ----------------------------------------------------------------------
    let bloques = '';
    fichas.forEach(f => {
        const fin = finDe(f) === f.minuto_ini ? f.minuto_ini + 1 : finDe(f);
        const izq = posicion(f.minuto_ini);
        const ancho = Math.max(posicion(fin) - izq, 0.4);
 
        const detalle = `${f.hora_ini} - ${f.hora_fin} · ${f.suministro}`
            + `\n${f.actividad}`
            + (f.minutos_ficha != null ? `\nDuración: ${f.minutos_ficha} min` : '')
            + (f._extra ? `\n⏱ Fuera de la jornada` : '')
            + (f.dias_rezago != null ? `\nEjecutado en campo el ${f.fecha_campo} (${f.dias_rezago} d antes)` : '');
 
        bloques += `<div class="dig-tl-bloque${f._extra ? ' es-extra' : ''}"
                         style="left:${izq}%; width:${ancho}%;"
                         title="${escaparAtributo(detalle)}"></div>`;
    });
 
    // ----------------------------------------------------------------------
    // Pausas: el refrigerio en gris, el tiempo muerto en rojo
    // ----------------------------------------------------------------------
    let pausasHtml = '';
    an.pausas.forEach(p => {
        if (!p.tipo) return;
 
        const izq = posicion(p.desde);
        const ancho = Math.max(posicion(p.hasta) - izq, 0.3);
        const rotulo = `${minutoATexto(p.desde)} a ${minutoATexto(p.hasta)}`;
 
        if (p.tipo === 'refrigerio') {
            pausasHtml += `<div class="dig-tl-refrigerio" style="left:${izq}%; width:${ancho}%;"
                                title="${rotulo} · Refrigerio (${p.minutos} min). No cuenta como tiempo muerto.">
                    ${ancho > 5 ? `<span>REFRIGERIO</span>` : ''}
                </div>`;
        } else {
            const enExtra = p.desde >= JORNADA_DIG.fin;
            pausasHtml += `<div class="dig-tl-pausa" style="left:${izq}%; width:${ancho}%;"
                                title="${rotulo} · ${p.minutos} min sin digitar${enExtra ? ' (en horas extras)' : ''}">
                    ${ancho > 4 ? `<span>${p.minutos}m</span>` : ''}
                </div>`;
        }
    });
 
    // ----------------------------------------------------------------------
    // Chip de horas extras en la cabecera
    // ----------------------------------------------------------------------
    let chipExtra = '';
    if (an.salioTarde) {
        const rindePoco = an.eficienciaExtra != null && an.eficienciaExtra < 70;
 
        const detalle = `Horas extras del ${dia}\n\n`
            + `Salida: ${minutoATexto(JORNADA_DIG.fin)} · última ficha: ${minutoATexto(an.ultima)}\n`
            + `Permanencia extra: ${formatoMinutosDig(an.minutosExtra)}\n`
            + `Fichas en ese tramo: ${an.fichasExtra}\n`
            + (an.ritmoExtra != null ? `Ritmo: ${an.ritmoExtra}/h` : 'Ritmo: sin datos suficientes')
            + (an.ritmoJornada != null ? ` (en jornada: ${an.ritmoJornada}/h)` : '')
            + (an.eficienciaExtra != null ? `\n\nRinde al ${an.eficienciaExtra}% de su ritmo normal` : '')
            + (an.minutosMuertoExtra > 0
                ? `\n⚠ ${formatoMinutosDig(an.minutosMuertoExtra)} de tiempo muerto dentro de las horas extras` : '');
 
        chipExtra = `<span class="dig-chip-extra ${rindePoco ? 'rinde-poco' : ''}" title="${escaparAtributo(detalle)}">
                <i class="fas fa-moon"></i>
                ${formatoMinutosDig(an.minutosExtra)} extra · ${an.fichasExtra} fichas${an.eficienciaExtra != null ? ` · ${an.eficienciaExtra}%` : ''}
             </span>`;
    }
 
    const ritmoTexto = an.ritmoJornada != null ? `${an.ritmoJornada}/h` : '-';
 
    contenedor.innerHTML = `
        <div class="dig-tl-cabecera">
            <div style="font-weight:600; font-size:0.9rem; color:#334155; white-space:nowrap;">
                <i class="fas fa-timeline" style="color:#1d4ed8; margin-right:4px;"></i> Jornada del ${dia}
            </div>
            <div class="dig-tl-resumen">
                <span title="Primera y última ficha del día"><i class="far fa-clock"></i> ${minutoATexto(an.primera)} - ${minutoATexto(an.ultima)}</span>
                <span title="Fichas digitadas"><i class="fas fa-keyboard"></i> ${an.totalFichas}</span>
                <span title="Fichas por hora efectiva dentro de la jornada"><i class="fas fa-bolt"></i> ${ritmoTexto}</span>
                ${chipExtra}
                ${an.minutosMuertoTotal > 0
                    ? `<span class="dig-tl-alerta" title="${an.conteoPausas} pausa(s) de más de ${umbral} minutos, sin contar el refrigerio">
                           <i class="fas fa-hourglass-half"></i> ${an.conteoPausas} pausas · ${formatoMinutosDig(an.minutosMuertoTotal)}</span>`
                    : `<span class="dig-tl-ok"><i class="fas fa-circle-check"></i> sin pausas</span>`}
            </div>
        </div>
 
        <div class="dig-tl-lienzo">
            <div class="dig-tl-pista">
                ${reglas}
                ${zonaExtra}
                ${pausasHtml}
                ${bloques}
            </div>
            <div class="dig-tl-leyenda">
                <span><i class="dig-punto" style="background:#1d4ed8;"></i> Ficha digitada</span>
                ${an.fichasExtra > 0 ? `<span><i class="dig-punto" style="background:#7c3aed;"></i> Hora extra</span>` : ''}
                ${an.refrigerio ? `<span><i class="dig-punto" style="background:#e2e8f0; border:1px dashed #cbd5e1;"></i> Refrigerio</span>` : ''}
                <span><i class="dig-punto" style="background:#fca5a5; border:1px solid #dc2626;"></i> Pausa mayor a ${umbral} min</span>
            </div>
        </div>
 
        <div class="dig-tl-tabla-wrap">
            <table class="dig-tl-tabla">
                <thead>
                    <tr><th>#</th><th>Hora</th><th>Suministro</th><th>Actividad</th><th>Min</th><th>Pausa</th></tr>
                </thead>
                <tbody>
                    ${fichas.map((f, i) => {
                        const pausaDeEsta = an.pausas.find(p => p.indice === i);
                        const esMuerta = pausaDeEsta && pausaDeEsta.tipo === 'muerta';
                        const esRefri = pausaDeEsta && pausaDeEsta.tipo === 'refrigerio';
 
                        let celdaPausa = '-';
                        if (esMuerta) {
                            celdaPausa = `<b style="color:#b91c1c;">${pausaDeEsta.minutos} min</b>`;
                        } else if (esRefri) {
                            celdaPausa = `<span style="color:#64748b;" title="Refrigerio">${pausaDeEsta.minutos} min 🍽</span>`;
                        } else if (pausaDeEsta) {
                            celdaPausa = `${pausaDeEsta.minutos} min`;
                        }
 
                        return `
                        <tr class="${f._extra ? 'dig-fila-extra ' : ''}${esMuerta ? 'dig-fila-pausa' : ''}">
                            <td>${i + 1}</td>
                            <td>${f.hora_ini} - ${f.hora_fin}${f._extra ? `<span class="dig-tl-etiqueta-he">HE</span>` : ''}</td>
                            <td>${f.suministro}</td>
                            <td title="${escaparAtributo(f.actividad)}">${(f.actividad || '').substring(0, 28)}</td>
                            <td>${f.minutos_ficha != null ? f.minutos_ficha : '-'}</td>
                            <td>${celdaPausa}</td>
                        </tr>`;
                    }).join('')}
                </tbody>
            </table>
        </div>`;
}
 
 
/* ==========================================================================
   AUXILIARES
   ========================================================================== */
 
function formatoMinutosDig(min) {
    if (!min || min <= 0) return '0m';
    if (min < 60) return `${min}m`;
    const h = Math.floor(min / 60), m = min % 60;
    return m > 0 ? `${h}h ${m}m` : `${h}h`;
}
 
/** Evita que un apóstrofo o una comilla rompa un atributo HTML. */
function escaparAtributo(texto) {
    return String(texto || '')
        .replace(/&/g, '&amp;').replace(/"/g, '&quot;')
        .replace(/'/g, '&#39;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
        .replace(/\n/g, '&#10;');
}
 


//////////////// SISTEMA DE ALERTAS //////////////////

// 1. Lógica del Menú Desplegable (Cierra al hacer clic afuera)
function toggleAlertas(event) {
    const panelAlertas = document.getElementById('panel-alertas');
    const campanaContainer = document.getElementById('campana-noti'); // Importante: Asegúrate de que el div de tu campana tenga id="campana-noti"
    
    if (!panelAlertas || !campanaContainer) return;

    const isVisible = panelAlertas.style.display === 'block';
    panelAlertas.style.display = isVisible ? 'none' : 'block';
    
    if (!isVisible) {
        campanaContainer.classList.add('active');
    } else {
        campanaContainer.classList.remove('active');
    }
    
    if (event) {
        event.stopPropagation(); // Detiene el clic para que el document no lo detecte y lo cierre al instante
    }
}

// Listener global para cerrar la campana al hacer clic en CUALQUIER lugar
document.addEventListener('click', function(event) {
    const panelAlertas = document.getElementById('panel-alertas');
    const campanaContainer = document.getElementById('campana-noti');
    
    if (panelAlertas && campanaContainer) {
        // Si el panel está abierto y el clic no fue ni en la campana ni dentro del panel
        if (panelAlertas.style.display === 'block' && !campanaContainer.contains(event.target) && !panelAlertas.contains(event.target)) {
            panelAlertas.style.display = 'none';
            campanaContainer.classList.remove('active');
        }
    }
});

// 2. Lógica del Sistema de Toasts Flotantes Futuristas
function mostrarToast(alertaData, duracion = 5000) {
    const container = document.getElementById('toast-container');
    if (!container) return;
    
    // Verificamos si recibimos el objeto completo (alerta real) o solo un texto (mensaje de excedente)
    const esObjeto = typeof alertaData === 'object';
    const textoMensaje = esObjeto ? alertaData.mensaje : alertaData;
    
    // Crear el elemento toast
    const toast = document.createElement('div');
    toast.className = 'toast-alerta';
    toast.innerHTML = `
        <div class="toast-icon">
            <i class="fa-solid fa-bell-slash"></i>
        </div>
        <div class="toast-content">
            ${textoMensaje}
        </div>
    `;
    
    // ---> AQUÍ AGREGAMOS EL CLIC Y LOS DATOS <---
    if (esObjeto && alertaData.id_empleado && alertaData.fecha_cruda) {
        toast.style.cursor = 'pointer'; // Manito para indicar que es clickeable
        toast.onclick = function() {
            abrirDetalleAlerta(alertaData.id_empleado, alertaData.fecha_cruda);
        };
        // Efecto hover sutil con CSS en línea para que se vea más interactivo
        toast.onmouseover = () => toast.style.transform = 'scale(1.02)';
        toast.onmouseout = () => toast.style.transform = 'scale(1)';
        toast.style.transition = 'transform 0.2s ease';
    }
    
    // Agregar al contenedor (la animación CSS se encarga de la entrada)
    container.appendChild(toast);
    
    // Temporizador para la animación de salida (hacia arriba)
    setTimeout(() => {
        toast.style.animation = 'slideOutUp 0.5s ease forwards';
        // Eliminar del DOM después de que termine la animación
        setTimeout(() => {
            toast.remove();
        }, 500);
    }, duracion);
}

// 3. Disparador Automático de Alertas al iniciar la app
window.addEventListener('DOMContentLoaded', () => {
    // Leemos la variable global creada en el HTML
    const alertasPendientes = window.alertasSistema || [];
    
    if (alertasPendientes.length > 0) {
        // Límite de 3 notificaciones flotantes (Regla UX para no saturar)
        const maxToasts = Math.min(alertasPendientes.length, 3);
        
        for(let i = 0; i < maxToasts; i++) {
            // Efecto cascada visual
            setTimeout(() => {
                mostrarToast(alertasPendientes[i], 6000 + (i * 1000));
            }, i * 600); 
        }

        // Si exceden el límite, mostramos un mensaje aglomerado final
        if (alertasPendientes.length > 3) {
            setTimeout(() => {
                const excedente = alertasPendientes.length - 3;
                mostrarToast(`... y ${excedente} alertas más. Revisa la campana para ver el detalle completo.`, 8000);
            }, maxToasts * 600);
        }
    }
});


// Función para abrir el modal y consultar datos
function abrirDetalleAlerta(id_empleado, fecha_cruda) {
    // 1. Mostrar el modal inmediatamente
    document.getElementById('modalDetalleAlerta').style.display = 'flex';
    document.getElementById('modalNombre').innerText = "Cargando...";
    document.getElementById('modalArea').innerText = "Buscando...";
    
    // 2. Extraer el "Diagnóstico Inteligente" directamente de los datos que ya cargó Jinja2
    let alertaSeleccionada = window.alertasSistema.find(a => a.id_empleado === id_empleado && a.fecha_cruda === fecha_cruda);
    let mensajeReal = alertaSeleccionada ? alertaSeleccionada.mensaje : "Verificando incidencias...";
    
    // Inyectar el texto real en el HTML (¡Adiós al "Falta o registro vacío"!)
    document.getElementById('modalEstado').innerText = mensajeReal;
    document.getElementById('modalFecha').innerText = fecha_cruda;
    
    // 3. Consultar la API para traer datos personales y activar WhatsApp
    fetch(`/api/detalle_alerta?id=${id_empleado}&fecha=${fecha_cruda}`)
    .then(response => response.json())
    .then(data => {
        if (data.error) return;
        
        // Llenar tarjeta personal
        document.getElementById('modalNombre').innerText = data.nombre_completo;
        document.getElementById('modalArea').innerText = data.area;
        document.getElementById('modalAvatar').innerText = data.nombre_completo.charAt(0).toUpperCase();
        
        // Activar Botón de WhatsApp
        let btnWsp = document.getElementById('modalWhatsApp');
        if (data.telefono && data.telefono !== '') {
            btnWsp.style.display = 'block';
            btnWsp.href = `https://wa.me/${data.telefono}`;
            btnWsp.innerText = "Contactar por WhatsApp";
            btnWsp.style.background = "rgba(37, 211, 102, 0.8)";
            btnWsp.style.pointerEvents = "auto";
        } else {
            // Si el operario no tiene teléfono en la BD, deshabilitamos el botón pero lo mostramos
            btnWsp.style.display = 'block';
            btnWsp.href = "#";
            btnWsp.innerText = "Sin número registrado";
            btnWsp.style.background = "rgba(100, 100, 100, 0.8)";
            btnWsp.style.pointerEvents = "none";
        }
    })
    .catch(error => {
        console.error('Error al cargar la API:', error);
    });
}

// Función para cerrar
function cerrarModalAlerta() {
    document.getElementById('modalDetalleAlerta').style.display = 'none';
}

// Vinculamos el click a las alertas existentes (Suponiendo que tu div de alerta tiene una clase 'toast-alerta')
// Asegúrate de imprimir en tu HTML atributos data (data-id y data-fecha) en el div de la alerta.
document.addEventListener("DOMContentLoaded", function() {
    // Si estás renderizando las alertas con un bucle Jinja en tu HTML, asegúrate de que el contenedor 
    // de la alerta tenga el evento onclick="abrirDetalleAlerta('{{ alerta.id_empleado }}', '{{ alerta.fecha_cruda }}')"
});


////////RUTAS///////

const rtApp = {
    datosRutas: [],
    resumen: null,
    noProgramados: [],
    planPersonal: null,
    asignacion: null,
    modo: null,
    archivoPrincipal: null,
    colCruce: null,
    coordsObservadas: [],  // coordenadas de catastro que no cuadraban
    tecnicosDia: 0,        // lo dice el usuario en cada corrida, no hay defecto
    UMBRAL_CARGAS: 18,     // hasta aqui esta bien; por encima se ofrece editar
    seleccion: null,       // franja marcada con clic
    arrastre: null,        // franja que se esta arrastrando
    historial: [],         // para deshacer
    vistaMapa: 'carga',    // 'carga' = solo la activa | 'dia' = todas las del dia
    fechaActiva: null,
    COLORES: ['#10b981', '#3b82f6', '#f59e0b', '#8b5cf6', '#ec4899', '#0ea5e9',
              '#ef4444', '#14b8a6', '#a855f7', '#f97316'],

    // Actividades que van al motor masivo (sin franjas horarias)
    MASIVAS: ['ACCIONES PERSUASIVAS', 'COMUNICACIONES',
              'GESTION DE LA MEDICION', 'LECTURAS'],
    columnasExcel: [],
    map: null,
    capaRuta: null,
    _marcadores: [],
    _rutaActiva: null,
    TIMEOUT_MS: 5 * 60 * 1000,

    // ---------------------------------------------------------------- utils
    _esc: function (v) {
        return String(v === null || v === undefined ? '' : v)
            .replace(/[&<>"']/g, function (c) {
                return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
            });
    },

    _el: function (tag, attrs, hijos) {
        const n = document.createElement(tag);
        if (attrs) {
            for (const k in attrs) {
                if (k === 'style') { n.style.cssText = attrs[k]; }
                else if (k === 'text') { n.textContent = attrs[k]; }
                else if (k === 'class') { n.className = attrs[k]; }
                else if (k.indexOf('on') === 0 && typeof attrs[k] === 'function') {
                    n.addEventListener(k.slice(2), attrs[k]);
                } else if (attrs[k] !== null && attrs[k] !== undefined) {
                    n.setAttribute(k, attrs[k]);
                }
            }
        }
        (hijos || []).forEach(function (h) {
            if (h) { n.appendChild(typeof h === 'string' ? document.createTextNode(h) : h); }
        });
        return n;
    },

    _num: function (v) {
        const n = parseFloat(v);
        return Number.isFinite(n) ? n : null;
    },

    // --------------------------------------------------------------- modal
    abrirModal: function () {
        const m = document.getElementById('rt-modal-upload');
        if (m) m.style.display = 'flex';
    },

    cerrarModal: function () {
        const m = document.getElementById('rt-modal-upload');
        if (m) m.style.display = 'none';
        const form = document.getElementById('rt-form-upload');
        if (form) form.reset();

        this._resetLabel('rt-file-name-1', 'Subir Excel Principal');
        this._resetLabel('rt-file-name-2', 'Subir Excel Secundario (opcional)');

        const panel = document.getElementById('panel-mapeo-manual');
        if (panel) panel.style.display = 'none';
        this.cambiarActividad();
        this.columnasExcel = [];
    },

    _resetLabel: function (id, texto) {
        const el = document.getElementById(id);
        if (!el) return;
        el.textContent = texto;
        el.style.color = '#334155';
    },

    esMasiva: function (actividad) {
        return this.MASIVAS.indexOf(actividad) !== -1;
    },

    cambiarActividad: function () {
        const select = document.getElementById('rt-actividad-select');
        if (!select) return;
        const act = select.value;
        const pide2 = act === 'ACCIONES PERSUASIVAS';

        const box2 = document.getElementById('rt-box-file-2');
        const input2 = document.getElementById('rt-file-input-2');
        if (box2) box2.style.display = pide2 ? 'block' : 'none';
        if (input2) {
            // El segundo archivo (obturacion / desague) es OPCIONAL: con el
            // principal solo ya se genera el ruteo. Nunca se marca 'required':
            // el input esta oculto y el navegador bloquearia el envio sin avisar.
            input2.removeAttribute('required');
            if (!pide2) {
                input2.value = '';
                this._resetLabel('rt-file-name-2', 'Subir Excel Secundario (opcional)');
            }
        }

        // Panel de cruce agua / desague: solo persuasivas
        const boxCruce = document.getElementById('rt-box-cruce');
        if (boxCruce) {
            boxCruce.style.display = pide2 ? 'block' : 'none';
            if (pide2) this.poblarCruce();
        }

        const masiva = this.esMasiva(act);

        // Tecnicos disponibles: TODAS las actividades. La cuadrilla de
        // inspecciones no es la misma que la de lecturas ni la de gestion de
        // la medicion, asi que no hay valor por defecto: se escribe cada vez.
        const wrapT = document.getElementById('rt-wrap-tecnicos');
        const ayudaT = document.getElementById('rt-tecnicos-ayuda');
        if (wrapT) wrapT.style.display = act ? 'block' : 'none';
        if (ayudaT) {
            ayudaT.textContent = masiva
                ? 'Cuantas personas van a ejecutar esta orden de trabajo. Es el techo ' +
                  'de cargas del dia; si eliges repartir entre los tecnicos, es ademas ' +
                  'la cantidad exacta de cargas que se generan.'
                : 'Cuantas personas van a ejecutar esta orden de trabajo. Es un techo, ' +
                  'no una meta: si el trabajo alcanza para menos cargas, se generan menos.';
        }

        // Criterio de reparto: solo en masivas, donde el limite de registros y
        // la cantidad de tecnicos compiten por decidir cuantas cargas salen.
        const wrapC = document.getElementById('rt-wrap-criterio');
        if (wrapC) wrapC.style.display = masiva ? 'block' : 'none';
        if (!masiva) {
            const rl = document.querySelector('input[name="criterio_reparto"][value="limite"]');
            if (rl) rl.checked = true;
        }

        // Limite de registros por carga: SOLO para las actividades masivas.
        // Inspecciones comerciales no lo usa: su capacidad la decide el reloj
        // (franja horaria + traslado), igual que siempre.
        const wrap = document.getElementById('rt-wrap-limite');
        const input = document.getElementById('rt-limite-input');
        if (wrap) wrap.style.display = masiva ? 'block' : 'none';
        if (input && masiva && !input.value) input.value = '25';

        this.cambiarCriterio();
    },

    criterioActual: function () {
        const marcado = document.querySelector('input[name="criterio_reparto"]:checked');
        return marcado ? marcado.value : 'limite';
    },

    // Deja en claro cual de los dos campos manda: el que no manda se pone gris
    // y se desactiva, para que nadie escriba un numero que el motor va a ignorar.
    cambiarCriterio: function () {
        const select = document.getElementById('rt-actividad-select');
        const act = select ? select.value : '';
        const masiva = this.esMasiva(act);
        const criterio = this.criterioActual();
        const porTecnicos = masiva && criterio === 'tecnicos';

        const input = document.getElementById('rt-limite-input');
        const ayuda = document.getElementById('rt-limite-ayuda');
        const wrap = document.getElementById('rt-wrap-limite');

        if (input) {
            input.disabled = porTecnicos;
            input.style.background = porTecnicos ? '#e2e8f0' : '#ffffff';
            input.style.color = porTecnicos ? '#94a3b8' : '#2563eb';
        }
        if (wrap) wrap.style.opacity = porTecnicos ? '0.55' : '1';
        if (ayuda) {
            ayuda.textContent = porTecnicos
                ? 'No se usa con este criterio: el tamano de cada carga sale de dividir ' +
                  'el trabajo entre los tecnicos.'
                : 'Tope duro por carga. Manda sobre la jornada: si el limite deja la ' +
                  'carga en menos de 6 h, se genera igual y se avisa.';
        }

        const prev = document.getElementById('rt-reparto-preview');
        if (prev) {
            if (!masiva) {
                prev.style.display = 'none';
            } else {
                prev.style.display = 'block';
                prev.textContent = porTecnicos
                    ? 'Saldran tantas cargas como tecnicos indiques, con los registros ' +
                      'repartidos parejo entre ellas.'
                    : 'Saldran las cargas que hagan falta para respetar el limite, sin ' +
                      'pasar de la cantidad de tecnicos.';
            }
        }
    },

    poblarCruce: function () {
        const sel = document.getElementById('rt-col-cruce');
        if (!sel) return;
        const previo = sel.value;
        sel.innerHTML = '';
        sel.appendChild(this._el('option', { value: '', text: '-- Elegir columna --' }));
        this.columnasExcel.forEach((col) => {
            const opt = this._el('option', { value: col, text: String(col) });
            const cu = String(col).toUpperCase();
            if (col === previo ||
                (!previo && (cu.indexOf('SUMINISTRO') !== -1 || cu.indexOf('CLICOD') !== -1))) {
                opt.selected = true;
            }
            sel.appendChild(opt);
        });
    },

    actualizarNombreArchivo: function (input, labelId) {
        if (!input || !input.files || !input.files.length) return;
        const file = input.files[0];
        const label = document.getElementById(labelId);
        if (label) {
            label.textContent = file.name;
            label.style.color = '#2563eb';
        }
        if (input.id !== 'rt-file-input-1' || typeof XLSX === 'undefined') return;

        const reader = new FileReader();
        reader.onload = (e) => {
            try {
                // sheetRows: 1 -> solo se parsea la cabecera, no el archivo entero
                const wb = XLSX.read(new Uint8Array(e.target.result),
                                     { type: 'array', sheetRows: 1 });
                const ws = wb.Sheets[wb.SheetNames[0]];
                this.columnasExcel = (XLSX.utils.sheet_to_json(ws, { header: 1 })[0] || [])
                    .filter(Boolean);
                const manual = document.querySelector('input[name="tipo_mapeo"][value="manual"]');
                if (manual && manual.checked) this.poblarSelects();
                this.poblarCamposDireccion();
                const boxCruce = document.getElementById('rt-box-cruce');
                if (boxCruce && boxCruce.style.display !== 'none') this.poblarCruce();
            } catch (err) {
                console.warn('No se pudieron leer las cabeceras del Excel', err);
                this.columnasExcel = [];
            }
        };
        reader.readAsArrayBuffer(file);
    },

    toggleMapeoManual: function () {
        const radio = document.querySelector('input[name="tipo_mapeo"][value="manual"]');
        const esManual = !!(radio && radio.checked);
        const panel = document.getElementById('panel-mapeo-manual');
        if (panel) panel.style.display = esManual ? 'block' : 'none';
        if (esManual && this.columnasExcel.length) {
            this.poblarSelects();
            this.poblarCamposDireccion();
        }
    },


    _camposDireccion: function () {
        const cont = document.getElementById('rt-dir-campos');
        if (!cont) return [];
        const marcadas = [];
        // se respeta el orden del Excel, no el orden en que se hizo clic
        this.columnasExcel.forEach((col) => {
            const inputs = cont.querySelectorAll('input[type="checkbox"]');
            for (let i = 0; i < inputs.length; i++) {
                if (inputs[i].value === String(col) && inputs[i].checked) {
                    marcadas.push(String(col));
                    break;
                }
            }
        });
        return marcadas;
    },

    _previewDireccion: function () {
        const box = document.getElementById('rt-dir-preview');
        if (!box) return;
        const campos = this._camposDireccion();
        if (!campos.length) {
            box.style.display = 'none';
            return;
        }
        box.style.display = 'block';
        box.textContent = 'Se buscará así:  ' + campos.join(' + ') +
                          '  +  distrito  +  "La Libertad, Perú"';
    },

    poblarSelects: function () {
        document.querySelectorAll('#panel-mapeo-manual select').forEach((select) => {
            const ideal = (select.getAttribute('data-ideal') || '').toUpperCase();
            select.innerHTML = '';
            select.appendChild(this._el('option', { value: '', text: '-- No usar (Vacio) --' }));
            this.columnasExcel.forEach((col) => {
                const opt = this._el('option', { value: col, text: String(col) });
                if (ideal && String(col).toUpperCase().indexOf(ideal) !== -1) opt.selected = true;
                select.appendChild(opt);
            });
        });
    },

    // ------------------------------------------------------------ procesar
    procesarArchivo: async function (e) {
        e.preventDefault();
        const form = e.target;
        const btn = document.getElementById('rt-btn-submit');

        const radioManual = document.querySelector('input[name="tipo_mapeo"][value="manual"]');
        if (radioManual && radioManual.checked) {
            const sel = form.querySelector('select[name="col_suministro"]');
            if (!sel || !sel.value) {
                alert('Debes seleccionar la columna de Suministro.');
                return;
            }
        }

        // El Excel principal se valida aqui y no con 'required': el input esta
        // oculto y el navegador cancelaria el envio sin mostrar ningun aviso.
        const inputPrincipal = document.getElementById('rt-file-input-1');
        if (!(inputPrincipal && inputPrincipal.files && inputPrincipal.files.length)) {
            alert('Sube el Excel principal.');
            return;
        }

        const selAct = document.getElementById('rt-actividad-select');
        const actividad = selAct ? selAct.value : '';
        if (!actividad) { alert('Selecciona la actividad.'); return; }

        const masiva = this.esMasiva(actividad);

        // Tecnicos: obligatorio en todas las actividades y sin valor por defecto.
        const inputTec = document.getElementById('rt-tecnicos-input');
        const tecnicos = inputTec ? parseInt(inputTec.value, 10) : 0;
        if (!(tecnicos > 0)) {
            alert('Indica cuantos tecnicos hay disponibles para esta orden de trabajo.');
            if (inputTec) inputTec.focus();
            return;
        }

        const criterio = masiva ? this.criterioActual() : 'limite';
        const inputLimite = document.getElementById('rt-limite-input');
        const limite = inputLimite ? parseInt(inputLimite.value, 10) : 0;
        if (masiva && criterio === 'limite' && !(limite > 0)) {
            alert('Indica el limite de registros por carga, o cambia el criterio a ' +
                  'repartir entre los tecnicos disponibles.');
            if (inputLimite) inputLimite.focus();
            return;
        }

        const selCruce = document.getElementById('rt-col-cruce');
        const colCruce = (actividad === 'ACCIONES PERSUASIVAS' && selCruce)
            ? selCruce.value : '';
        const input2 = document.getElementById('rt-file-input-2');
        const hay2 = !!(input2 && input2.files && input2.files.length);
        if (actividad === 'ACCIONES PERSUASIVAS' && hay2 && !colCruce) {
            alert('Selecciona la columna de cruce entre los dos archivos.');
            return;
        }

        const formData = new FormData(form);
        formData.set('tecnicos', String(tecnicos));
        formData.set('criterio_reparto', criterio);
        // El campo deshabilitado no viaja solo; y si manda el criterio de
        // tecnicos, el limite no se manda en absoluto para que no confunda.
        if (masiva && criterio === 'limite' && limite > 0) {
            formData.set('limite_carga', String(limite));
        } else if (criterio !== 'limite') {
            formData.delete('limite_carga');
        }
        // Una casilla sin marcar NO viaja en el FormData, y aqui la ausencia
        // significa "usa el valor por defecto", que es encendido. Asi que se
        // manda siempre explicito.
        const chkCoords = document.getElementById('rt-chk-coords');
        formData.set('validar_coordenadas',
                     (!chkCoords || chkCoords.checked) ? '1' : '0');
        const chkDir = document.getElementById('rt-chk-direcciones');
        formData.set('validar_direcciones', (!chkDir || chkDir.checked) ? '1' : '0');
        if (!formData.has('actividad')) formData.append('actividad', actividad);
        if (colCruce) formData.set('col_cruce', colCruce);

        // columnas que forman la direccion (una sola o varias, en orden)
        const camposDir = this._camposDireccion();
        if (camposDir.length) formData.set('cols_direccion', camposDir.join('|'));

        const input1 = document.getElementById('rt-file-input-1');
        this.archivoPrincipal = (input1 && input1.files && input1.files[0]) || null;
        this.colCruce = colCruce;
        this.actividad = actividad;

        const url = masiva ? '/api/generar_rutas_masivas' : '/api/generar_rutas';
        const ctrl = new AbortController();
        const t = setTimeout(() => ctrl.abort(), this.TIMEOUT_MS);

        try {
            if (btn) {
                btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Procesando...';
                btn.disabled = true;
            }
            const resp = await fetch(url,
                                     { method: 'POST', body: formData, signal: ctrl.signal });
            const data = await resp.json().catch(() => ({}));
            if (!resp.ok) throw new Error(data.error || ('Error ' + resp.status));

            this.datosRutas = Array.isArray(data.rutas) ? data.rutas : [];
            this.resumen = data.resumen || null;
            this.noProgramados = Array.isArray(data.no_programados) ? data.no_programados : [];
            this.planPersonal = data.plan_personal || null;
            this.asignacion = data.asignacion || null;
            this.modo = (data.config || {}).modo || (masiva ? 'masiva' : 'inspecciones');
            this.tecnicosDia = (data.config || {}).tecnicos_por_dia || tecnicos;
            this.historial = [];
            this.seleccion = null;
            this._toggleBotonExport();
            this.cerrarModal();
            this.renderizarResumen(data);
            this.renderizarBarraEdicion();
            this.renderizarListaCargas();
            this.cerrarDetalle();
        } catch (err) {
            alert(err.name === 'AbortError'
                ? 'El proceso tardo demasiado. Reduce el archivo o revisa el servidor.'
                : ('Error al procesar: ' + err.message));
        } finally {
            clearTimeout(t);
            if (btn) {
                btn.innerHTML = '<i class="fas fa-magic"></i> Procesar Data';
                btn.disabled = false;
            }
        }
    },

    // ------------------------------------------------------------- resumen
    renderizarResumen: function (data) {
        const cont = document.getElementById('rt-resumen');
        if (!cont) return;
        cont.innerHTML = '';
        const r = data.resumen || {};
        const cfg = data.config || {};
        const chips = [
            ['Filas en Excel', r.total_excel, false],
            ['Duplicados quitados', r.duplicados_eliminados, false],
            ['Programados', r.programados, false],
            ['Geocodificados', r.geocodificados, false],
            ['Sin coordenada', r.sin_coordenadas, r.sin_coordenadas > 0],
            ['Enganchados por direccion', r.sin_coordenada_enganchados, false],
            ['No programados', r.no_programados, r.no_programados > 0],
            ['Cargas', r.total_cargas_generadas, false],
            ['Nombres absorbidos', (r.absorcion_localidades || {}).nombres || null, false],
            ['Tecnicos/dia', cfg.tecnicos_por_dia, false],
            ['Reparto', cfg.criterio_reparto === 'tecnicos'
                ? 'entre los tecnicos'
                : (cfg.criterio_reparto ? 'por limite de registros' : null), false]
        ];
        const fila = this._el('div', {
            style: 'display:flex;flex-wrap:wrap;gap:8px;padding:10px 14px;'
        });
        chips.forEach(([k, v, alerta]) => {
            if (v === undefined || v === null) return;
            fila.appendChild(this._el('div', {
                style: 'background:' + (alerta ? '#fef2f2' : '#f1f5f9') +
                       ';border:1px solid ' + (alerta ? '#fecaca' : '#e2e8f0') +
                       ';color:' + (alerta ? '#b91c1c' : '#475569') +
                       ';border-radius:6px;padding:4px 10px;font-size:0.72rem;font-weight:600;'
            }, [k + ': ' + v]));
        });
        cont.appendChild(fila);

        const vdir = r.validacion_direcciones || {};
        if (vdir.activa) cont.appendChild(this._resumenDirecciones(vdir));
        const gis = r.gis_sedalib || {};
        if (gis.activo || gis.error) cont.appendChild(this._resumenGis(gis));

        // Plan de personal por dia: cuantos pidio cada localidad y cuantos recibio
        const plan = data.plan_personal || {};
        Object.keys(plan).forEach((fecha) => {
            const p = plan[fecha];
            const falta = p.tecnicos_requeridos > p.tecnicos_disponibles;
            const caja = this._el('div', {
                style: 'margin:0 14px 8px;padding:8px 10px;border-radius:6px;font-size:0.72rem;' +
                       'background:' + (falta ? '#fffbeb' : '#f8fafc') +
                       ';border:1px solid ' + (falta ? '#fde68a' : '#e2e8f0') + ';'
            });
            const libres = p.tecnicos_libres;
            const faltan = p.tecnicos_faltantes || 0;
            caja.appendChild(this._el('div', {
                style: 'font-weight:700;color:' + (falta ? '#92400e' : '#334155') + ';',
                text: fecha + ' — ' + (p.tecnicos_usados !== undefined
                            ? p.tecnicos_usados + ' cargas'
                            : p.tecnicos_requeridos + ' necesarias') +
                      ' de ' + p.tecnicos_disponibles + ' tecnicos' +
                      (faltan
                        ? '   ⚠ faltan ' + faltan + ' tecnico' + (faltan > 1 ? 's' : '') +
                          ' (ninguna orden se descarto)'
                        : (libres ? '   ✓ ' + libres + ' tecnico' + (libres > 1 ? 's' : '') +
                                    ' sin carga' : '   ✓ todos con carga'))
            }));
            // El desglose por localidad puede tener cientos de entradas. Volcarlo
            // entero tapa las cargas, que es lo que el supervisor vino a mirar:
            // se muestran las de mas peso y el resto queda a un clic.
            const items = Object.keys(p.asignacion || {}).map((b) => {
                const a = p.asignacion[b];
                return { nom: b, txt: b + ' ' + a.recibe +
                                      (a.recibe < a.pide ? '/' + a.pide : ''),
                         n: a.recibe };
            }).sort((x, y) => y.n - x.n || x.nom.localeCompare(y.nom));

            if (items.length) {
                const TOPE = 10;
                const cabeza = items.slice(0, TOPE);
                const resto = items.slice(TOPE);
                const linea = this._el('div', {
                    style: 'margin-top:4px;color:#64748b;',
                    text: cabeza.map((x) => x.txt).join('   ·   ')
                });
                caja.appendChild(linea);

                if (resto.length) {
                    const sueltas = resto.filter((x) => x.n === 1).length;
                    const det = this._el('details', { style: 'margin-top:4px;' });
                    det.appendChild(this._el('summary', {
                        style: 'cursor:pointer;color:#475569;font-weight:700;',
                        text: 'y ' + resto.length + ' localidades mas' +
                              (sueltas ? ' (' + sueltas + ' con una sola carga)' : '')
                    }));
                    det.appendChild(this._el('div', {
                        style: 'margin-top:4px;color:#64748b;max-height:150px;' +
                               'overflow-y:auto;line-height:1.7;',
                        text: resto.map((x) => x.txt).join('   ·   ')
                    }));
                    caja.appendChild(det);
                }
            }
            cont.appendChild(caja);
        });

        // Suministros que no se pudieron ubicar, CON el motivo de cada uno:
        // el supervisor necesita saber si fue por falta de direccion en el
        // Excel, porque el geocodificador no la encontro, o porque devolvio
        // un punto sospechoso que se descarto.
        const sc = r.suministros_sin_coordenada;
        if (r.sin_coordenadas > 0 && Array.isArray(sc) && sc.length) {
            if (typeof sc[0] === 'string') {
                cont.appendChild(this._detalle(
                    'Ver suministros sin coordenada (' + r.sin_coordenadas + ')',
                    sc.join(', ')));
            } else {
                cont.appendChild(this._tablaSinCoordenada(sc, r.sin_coordenadas));
            }
        }

        // Nombres sueltos (AAHH, urbanizaciones, sectores) que se absorbieron en
        // su distrito. Se deja a la vista porque toca la regla de localidades y
        // el supervisor tiene derecho a revisar cada fusion.
        const abs = r.absorcion_localidades || {};
        if (abs.nombres > 0) {
            cont.appendChild(this._panelAbsorcion(abs));
        }

        // Coordenadas de catastro que no podian ser ciertas
        this.coordsObservadas = Array.isArray(data.coordenadas_observadas)
            ? data.coordenadas_observadas : [];
        const aud = r.auditoria_coordenadas || {};
        if ((aud.activa || vdir.activa) && this.coordsObservadas.length) {
            cont.appendChild(this._panelCoordenadas(aud, this.coordsObservadas));
        }
        this._toggleBotonCoords();

        const np = Array.isArray(data.no_programados) ? data.no_programados : [];
        if (np.length) {
            const det = this._el('details', {
                style: 'padding:0 14px 12px;font-size:0.72rem;color:#64748b;'
            });
            det.appendChild(this._el('summary', {
                style: 'cursor:pointer;font-weight:700;color:#b91c1c;',
                text: 'Ver ' + np.length + ' registros que NO entraron con el personal disponible'
            }));
            const tabla = this._el('table', {
                style: 'width:100%;margin-top:8px;border-collapse:collapse;font-size:0.68rem;'
            });
            const thead = this._el('tr', {});
            ['Suministro', 'Fecha', 'Localidad', 'Franja', 'Motivo'].forEach((h) => {
                thead.appendChild(this._el('th', {
                    style: 'text-align:left;padding:4px 6px;border-bottom:1px solid #e2e8f0;' +
                           'color:#475569;font-weight:700;', text: h
                }));
            });
            tabla.appendChild(thead);
            np.slice(0, 400).forEach((x) => {
                const tr = this._el('tr', {});
                [x.suministro, x.fecha, x.localidad, x.franja_horaria, x.motivo].forEach((v) => {
                    tr.appendChild(this._el('td', {
                        style: 'padding:3px 6px;border-bottom:1px solid #f1f5f9;',
                        text: v || ''
                    }));
                });
                tabla.appendChild(tr);
            });
            det.appendChild(tabla);
            if (np.length > 400) {
                det.appendChild(this._el('div', {
                    style: 'margin-top:6px;font-style:italic;',
                    text: 'Se muestran los primeros 400. Descarga el Excel para verlos todos.'
                }));
            }
            cont.appendChild(det);
        }
    },

    /**
     * Panel de coordenadas observadas. No es una lista de errores del sistema:
     * es una lista de errores DE LA BASE que el sistema esquivo, y por eso
     * arranca con lo que se hizo con cada uno.
     */
    _panelAbsorcion: function (abs) {
        const det = this._el('details', {
            style: 'padding:0 14px 12px;font-size:0.72rem;color:#64748b;'
        });
        det.appendChild(this._el('summary', {
            style: 'cursor:pointer;font-weight:700;color:#0369a1;',
            text: 'Ver ' + abs.nombres + ' nombres (AAHH, urbanizaciones, sectores) ' +
                  'que se rutearon dentro de su distrito'
        }));
        det.appendChild(this._el('p', {
            style: 'margin:6px 0 8px 0;font-size:0.68rem;line-height:1.5;',
            text: 'Son ' + abs.registros + ' registros. Un AAHH no es un distrito: ' +
                  'esta dentro de uno. Si cada nombre arma su propia localidad, ' +
                  'termina cerrando una carga suelta de dos o tres registros. Cada ' +
                  'nombre se midio con la mediana de sus predios y entro al distrito ' +
                  'reconocido mas cercano. Los distritos de verdad no se tocan: ' +
                  'SALAVERRY sigue sin poder mezclarse con TRUJILLO.' +
                  (abs.sin_absorber
                    ? ' Quedaron ' + abs.sin_absorber + ' nombres sin absorber, por ' +
                      'estar lejos de todo distrito conocido: esos se rutean aparte.'
                    : '')
        }));

        const tabla = this._el('table', {
            style: 'width:100%;border-collapse:collapse;font-size:0.68rem;'
        });
        const th = this._el('tr', {});
        ['Nombre en el Excel', 'Se ruteo dentro de', 'Distancia', 'Registros']
            .forEach((h) => {
                th.appendChild(this._el('th', {
                    style: 'text-align:left;padding:4px 6px;border-bottom:1px solid ' +
                           '#e2e8f0;color:#475569;font-weight:700;', text: h
                }));
            });
        tabla.appendChild(th);
        (abs.detalle || []).forEach((x) => {
            const tr = this._el('tr', {});
            [[x.origen, '#334155', true], [x.destino, '#0369a1', true],
             [x.km + ' km', '#64748b', false],
             [String(x.registros), '#64748b', false]].forEach(([v, col, fuerte]) => {
                tr.appendChild(this._el('td', {
                    style: 'padding:4px 6px;border-bottom:1px solid #f1f5f9;color:' +
                           col + ';' + (fuerte ? 'font-weight:700;' : ''),
                    text: String(v === undefined || v === null ? '' : v)
                }));
            });
            tabla.appendChild(tr);
        });
        const caja = this._el('div', {
            style: 'max-height:220px;overflow-y:auto;border:1px solid #e2e8f0;' +
                   'border-radius:5px;'
        });
        caja.appendChild(tabla);
        det.appendChild(caja);
        return det;
    },

    _panelCoordenadas: function (aud, filas) {
        const ETIQUETA = {
            corregida: ['Corregidas solas (ejes invertidos)', '#065f46', '#ecfdf5', '#a7f3d0'],
            reemplazada: ['Reubicadas por su direccion', '#065f46', '#ecfdf5', '#a7f3d0'],
            sin_reemplazo: ['Sin ubicacion: van al final de su carga', '#b91c1c', '#fef2f2', '#fecaca'],
            descartada: ['Descartadas', '#b91c1c', '#fef2f2', '#fecaca'],
            corregida_direccion: ['Corregidas: no correspondían a su dirección', '#065f46', '#ecfdf5', '#a7f3d0'],
            ubicada_direccion: ['Ubicadas por su dirección', '#065f46', '#ecfdf5', '#a7f3d0'],
            revisar_direccion: ['No cuadran con su dirección: revisar', '#b45309', '#fffbeb', '#fde68a'],
            corregida_supervisor: ['Corregidas por el supervisor', '#065f46', '#ecfdf5', '#a7f3d0'],
            mantenida_supervisor: ['El supervisor mantuvo la original', '#475569', '#f1f5f9', '#e2e8f0'],
        };
        const det = this._el('details', {
            style: 'padding:0 14px 12px;font-size:0.72rem;color:#64748b;'
        });
        det.appendChild(this._el('summary', {
            style: 'cursor:pointer;font-weight:700;color:#b45309;',
            text: 'Ver ' + filas.length + ' coordenadas de catastro que no cuadran ' +
                  '(ninguna se quedo sin programar)'
        }));

        const conteo = {};
        filas.forEach((f) => {
            const e = f.estado || 'descartada';
            conteo[e] = (conteo[e] || 0) + 1;
        });
        const chips = this._el('div', {
            style: 'display:flex;flex-wrap:wrap;gap:6px;margin:8px 0;'
        });
        Object.keys(conteo).forEach((e) => {
            const m = ETIQUETA[e] || [e, '#475569', '#f1f5f9', '#e2e8f0'];
            chips.appendChild(this._el('span', {
                style: 'background:' + m[2] + ';border:1px solid ' + m[3] + ';color:' +
                       m[1] + ';border-radius:4px;padding:2px 8px;font-size:0.68rem;' +
                       'font-weight:700;',
                text: conteo[e] + ' · ' + m[0]
            }));
        });
        det.appendChild(chips);

        const nota = this._el('p', {
            style: 'margin:0 0 8px 0;font-size:0.68rem;color:#64748b;line-height:1.5;'
        });
        nota.textContent = 'Se comparo cada coordenada con la nube de predios de su ' +
            'misma localidad; no se consulto ninguna direccion salvo para las que hubo ' +
            'que reubicar. Revisadas: ' + (aud.revisadas || 0) + '. Fuera de la region: ' +
            (aud.fuera_region || 0) + '. De relleno: ' + (aud.relleno || 0) +
            '. Lejos de su localidad: ' + (aud.lejos || 0) + '.';
        det.appendChild(nota);

        const tabla = this._el('table', {
            style: 'width:100%;border-collapse:collapse;font-size:0.68rem;'
        });
        const th = this._el('tr', {});
        ['Suministro', 'Localidad', 'Que se hizo', 'Por que'].forEach((h) => {
            th.appendChild(this._el('th', {
                style: 'text-align:left;padding:4px 6px;border-bottom:1px solid #e2e8f0;' +
                       'color:#475569;font-weight:700;', text: h
            }));
        });
        tabla.appendChild(th);
        filas.slice(0, 300).forEach((f) => {
            const m = ETIQUETA[f.estado || 'descartada'] ||
                      [f.estado, '#475569', '#f1f5f9', '#e2e8f0'];
            const tr = this._el('tr', {});
            [[f.suministro, '#334155', true], [f.localidad, '#64748b', false],
             [m[0], m[1], true], [f.motivo, '#64748b', false]].forEach(([v, col, fuerte]) => {
                tr.appendChild(this._el('td', {
                    style: 'padding:4px 6px;border-bottom:1px solid #f1f5f9;color:' + col +
                           ';' + (fuerte ? 'font-weight:700;' : ''),
                    text: v === undefined || v === null ? '' : String(v)
                }));
            });
            tabla.appendChild(tr);
        });
        det.appendChild(tabla);
        if (filas.length > 300) {
            det.appendChild(this._el('p', {
                style: 'margin:6px 0 0 0;font-size:0.66rem;color:#94a3b8;',
                text: 'Se muestran las primeras 300. El Excel las trae todas.'
            }));
        }
        return det;
    },

    _toggleBotonCoords: function () {
        const b = document.getElementById('rt-btn-coords-excel');
        if (b) {
            b.style.display = (this.coordsObservadas && this.coordsObservadas.length)
                ? 'inline-flex' : 'none';
            b.innerHTML = '<i class="fas fa-map-pin"></i> Coordenadas a corregir (' +
                          (this.coordsObservadas || []).length + ')';
        }
    },

    /**
     * Excel para el area que mantiene catastro. El ruteo del dia ya se arreglo
     * solo, pero mientras nadie corrija la base el problema vuelve en la
     * siguiente orden.
     */
    exportarCoordenadas: async function () {
        if (!this.coordsObservadas || !this.coordsObservadas.length) {
            alert('No hay coordenadas observadas en esta corrida.');
            return;
        }
        const btn = document.getElementById('rt-btn-coords-excel');
        const previo = btn ? btn.innerHTML : '';
        try {
            if (btn) {
                btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Generando...';
                btn.disabled = true;
            }
            const fd = new FormData();
            fd.append('coordenadas', JSON.stringify(this.coordsObservadas));
            const resp = await fetch('/api/exportar_coordenadas_catastro',
                                     { method: 'POST', body: fd });
            if (!resp.ok) {
                const e = await resp.json().catch(() => ({}));
                throw new Error(e.error || ('Error ' + resp.status));
            }
            const blob = await resp.blob();
            const url = URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = 'coordenadas_catastro.xlsx';
            document.body.appendChild(a);
            a.click();
            document.body.removeChild(a);
            setTimeout(() => URL.revokeObjectURL(url), 4000);
        } catch (err) {
            alert('No se pudo generar el Excel: ' + err.message);
        } finally {
            if (btn) { btn.innerHTML = previo; btn.disabled = false; }
            this._toggleBotonCoords();
        }
    },

    _tablaSinCoordenada: function (filas, total) {
        const det = this._el('details', {
            style: 'padding:0 14px 12px;font-size:0.72rem;color:#64748b;'
        });
        det.appendChild(this._el('summary', {
            style: 'cursor:pointer;font-weight:700;color:#b45309;',
            text: 'Ver los ' + total + ' suministros sin ubicacion y por que ' +
                  '(igual salen en las cargas, por direccion)'
        }));

        // resumen por motivo: lo primero que quiere saber el supervisor es si
        // el problema es del Excel o del geocodificador
        const conteo = {};
        filas.forEach((f) => {
            const m = (f.motivo || 'sin motivo').split(':')[0].split('(')[0].trim();
            conteo[m] = (conteo[m] || 0) + 1;
        });
        const chips = this._el('div', {
            style: 'display:flex;flex-wrap:wrap;gap:6px;margin:8px 0;'
        });
        Object.keys(conteo).sort((a, b) => conteo[b] - conteo[a]).forEach((m) => {
            chips.appendChild(this._el('span', {
                style: 'background:#fffbeb;border:1px solid #fde68a;color:#92400e;' +
                       'border-radius:4px;padding:2px 8px;font-size:0.68rem;font-weight:700;',
                text: conteo[m] + ' · ' + m
            }));
        });
        det.appendChild(chips);

        const tabla = this._el('table', {
            style: 'width:100%;border-collapse:collapse;font-size:0.68rem;'
        });
        const th = this._el('tr', {});
        ['Suministro', 'Localidad', 'Direccion que se intento', 'Motivo'].forEach((h) => {
            th.appendChild(this._el('th', {
                style: 'text-align:left;padding:4px 6px;border-bottom:1px solid #e2e8f0;' +
                       'color:#475569;font-weight:700;', text: h
            }));
        });
        tabla.appendChild(th);
        filas.slice(0, 400).forEach((f) => {
            const tr = this._el('tr', {});
            [f.suministro, f.localidad, f.direccion || '—', f.motivo].forEach((v, i) => {
                tr.appendChild(this._el('td', {
                    style: 'padding:3px 6px;border-bottom:1px solid #f1f5f9;' +
                           (i === 3 ? 'color:#92400e;' : ''),
                    text: v || ''
                }));
            });
            tabla.appendChild(tr);
        });
        det.appendChild(tabla);
        if (total > filas.length) {
            det.appendChild(this._el('div', {
                style: 'margin-top:6px;font-style:italic;',
                text: 'Se listan los primeros ' + filas.length + ' de ' + total + '.'
            }));
        }
        return det;
    },

    _detalle: function (titulo, texto) {
        const det = this._el('details', {
            style: 'padding:0 14px 10px;font-size:0.72rem;color:#64748b;'
        });
        det.appendChild(this._el('summary', { style: 'cursor:pointer;font-weight:600;', text: titulo }));
        det.appendChild(this._el('div', {
            style: 'margin-top:6px;line-height:1.6;word-break:break-all;', text: texto
        }));
        return det;
    },

    // -------------------------------------------------------------- lista
    renderizarListaCargas: function () {
        const cont = document.getElementById('rt-lista-cargas');
        if (!cont) return;
        cont.innerHTML = '';

        const badge = document.getElementById('rt-badge-total');
        if (badge) badge.textContent = this.datosRutas.length + ' Cargas';

        if (!this.datosRutas.length) {
            cont.appendChild(this._el('div', {
                style: 'padding:30px;text-align:center;color:#94a3b8;font-size:0.85rem;',
                text: 'No se genero ninguna carga.'
            }));
            return;
        }

        const frag = document.createDocumentFragment();
        let fechaPrevia = null;

        this.datosRutas.forEach((ruta, i) => {
            if (ruta.fecha !== fechaPrevia) {
                fechaPrevia = ruta.fecha;
                frag.appendChild(this._el('div', {
                    style: 'background:#f8fafc;border-bottom:1px solid #e2e8f0;padding:6px 15px;' +
                           'font-size:0.7rem;font-weight:800;color:#64748b;letter-spacing:.04em;',
                    text: String(ruta.fecha || 'Sin fecha').toUpperCase()
                }));
            }

            const color = this.COLORES[i % this.COLORES.length];
            const activa = !!(this._rutaActiva && this._rutaActiva.id === ruta.id);
            const row = this._el('div', {
                class: 'rt-row-hover',
                id: 'rt-row-' + ruta.id,
                style: 'display:flex;align-items:center;padding:12px 15px;' +
                       'border-bottom:1px solid #e2e8f0;cursor:pointer;' +
                       (activa ? 'background:#f0f9ff;box-shadow:inset 4px 0 0 ' + color + ';'
                               : (ruta.excede_personal ? 'background:#fffbeb;' : '')),
                onclick: () => {
                    // si hay un rango seleccionado, este clic es el destino
                    if (this.seleccion && this.seleccion.cargaId !== ruta.id) {
                        this.moverFranja(this.seleccion.cargaId,
                                         this.seleccion.franja, ruta.id);
                        return;
                    }
                    if (this.seleccion) {
                        this.seleccion = null;
                        this.renderizarListaCargas();
                        this.renderizarBarraEdicion();
                        this.pintarMapa(false);
                        return;
                    }
                    this.abrirDetalleMapa(ruta.id);
                }
            });

            if (this.modo === 'inspecciones') {
                row.addEventListener('dragover', (ev) => {
                    if (!this.arrastre || this.arrastre.cargaId === ruta.id) return;
                    ev.preventDefault();
                    ev.dataTransfer.dropEffect = 'move';
                    row.style.outline = '2px dashed #2563eb';
                    row.style.outlineOffset = '-3px';
                });
                row.addEventListener('dragleave', () => { row.style.outline = 'none'; });
                row.addEventListener('drop', (ev) => {
                    ev.preventDefault();
                    row.style.outline = 'none';
                    if (!this.arrastre || this.arrastre.cargaId === ruta.id) return;
                    const mov = this.arrastre;
                    this.arrastre = null;
                    this.moverFranja(mov.cargaId, mov.franja, ruta.id);
                });
            }

            row.appendChild(this._el('div', {
                style: 'width:40px;height:40px;border-radius:8px;display:flex;align-items:center;' +
                       'justify-content:center;font-weight:bold;margin-right:15px;font-size:1rem;' +
                       'background:' + color + '15;color:' + color + ';flex-shrink:0;',
                text: 'C' + ruta.id
            }));

            const medio = this._el('div', { style: 'flex:1;overflow:hidden;min-width:0;' });
            medio.appendChild(this._el('div', {
                style: 'font-weight:700;color:#1e293b;font-size:0.88rem;',
                text: ruta.cantidad + ' suministros · ' + (ruta.localidad || ruta.zona || '')
            }));
            medio.appendChild(this._el('div', {
                style: 'color:#64748b;font-size:0.74rem;white-space:nowrap;overflow:hidden;' +
                       'text-overflow:ellipsis;margin-top:2px;',
                text: '⏱ ' + (ruta.hora || '') +
                      '   ·   ' + (ruta.km_total !== undefined ? ruta.km_total + ' km' : '') +
                      (ruta.duracion_min ? '   ·   ' +
                          (Math.round(ruta.duracion_min / 60 * 10) / 10) + ' h' : '')
            }));
            const cinta = this._cintaFranjas(ruta);
            if (cinta) medio.appendChild(cinta);
            if (ruta.alertas && ruta.alertas.length) {
                medio.appendChild(this._el('div', {
                    style: 'color:#b45309;font-size:0.66rem;margin-top:4px;',
                    text: '⚠ ' + ruta.alertas.join(' · ')
                }));
            }
            row.appendChild(medio);
            row.appendChild(this._el('i', {
                class: 'fas fa-chevron-right',
                style: 'color:#cbd5e1;font-size:0.85rem;margin-left:8px;'
            }));
            frag.appendChild(row);
        });

        cont.appendChild(frag);
    },

    // ============================================================ CINTA
    // Las franjas llegan del backend ya ordenadas por hora real (lista, no
    // objeto: un objeto JSON se ordena alfabeticamente y "02:00 PM" salia
    // antes que "07:00 AM"). Aqui se reordena igual por si acaso.
    _franjasOrdenadas: function (ruta) {
        const f = ruta.franjas;
        if (!f) return [];
        const lista = Array.isArray(f)
            ? f.slice()
            : Object.keys(f).map((k) => ({ franja: k, cantidad: f[k],
                                           inicio_min: this._minutos(k) }));
        return lista.sort((a, b) =>
            (a.inicio_min - b.inicio_min) || String(a.franja).localeCompare(b.franja));
    },

    _minutos: function (txt) {
        const m = String(txt || '').toUpperCase()
            .match(/(\d{1,2}):(\d{2})(?::\d{2})?\s*(A\.?M\.?|P\.?M\.?)?/);
        if (!m) return 9999;
        let h = parseInt(m[1], 10);
        const mn = parseInt(m[2], 10);
        const mer = (m[3] || '').replace(/[.\s]/g, '');
        if (mer === 'PM' && h < 12) h += 12;
        else if (mer === 'AM' && h === 12) h = 0;
        else if (!mer && h < 7) h += 12;
        return h * 60 + mn;
    },

    _cintaFranjas: function (ruta) {
        const lista = this._franjasOrdenadas(ruta);
        if (!lista.length) return null;
        const editable = this.modo === 'inspecciones';
        const cinta = this._el('div', {
            style: 'display:flex;flex-wrap:wrap;gap:4px;margin-top:6px;'
        });

        lista.forEach((f) => {
            const sel = this.seleccion &&
                        this.seleccion.cargaId === ruta.id &&
                        this.seleccion.franja === f.franja;
            const chip = this._el('span', {
                'data-franja': f.franja,
                'data-carga': ruta.id,
                title: editable ? 'Arrastra este rango a otra carga, o haz clic '
                                  + 'para seleccionarlo y luego clic en la carga destino'
                                : '',
                style: 'display:inline-flex;align-items:center;gap:4px;font-size:0.64rem;' +
                       'padding:2px 7px;border-radius:4px;font-weight:700;' +
                       'border:1px solid ' + (sel ? '#2563eb' : '#e2e8f0') + ';' +
                       'background:' + (sel ? '#dbeafe' : '#f1f5f9') + ';' +
                       'color:' + (sel ? '#1d4ed8' : '#475569') + ';' +
                       (editable ? 'cursor:grab;' : ''),
                text: (editable ? '⠿ ' : '') + f.franja + ' ×' + f.cantidad
            });

            if (editable) {
                chip.setAttribute('draggable', 'true');
                chip.addEventListener('dragstart', (ev) => {
                    ev.stopPropagation();
                    this.arrastre = { cargaId: ruta.id, franja: f.franja };
                    try {
                        ev.dataTransfer.effectAllowed = 'move';
                        ev.dataTransfer.setData('text/plain', f.franja);
                    } catch (e) { /* navegadores quisquillosos */ }
                });
                chip.addEventListener('dragend', () => { this.arrastre = null; });
                chip.addEventListener('click', (ev) => {
                    ev.stopPropagation();
                    this.seleccionarFranja(ruta.id, f.franja);
                });
            }
            cinta.appendChild(chip);
        });
        return cinta;
    },

    seleccionarFranja: function (cargaId, franja) {
        if (this.seleccion && this.seleccion.cargaId === cargaId &&
            this.seleccion.franja === franja) {
            this.seleccion = null;
        } else {
            this.seleccion = { cargaId: cargaId, franja: franja };
            // al marcar un rango se abre el mapa en vista de dia: es el momento
            // en que el supervisor necesita ver donde esta todo lo demas
            const ruta = this.datosRutas.find((r) => r.id === cargaId);
            if (ruta) {
                this._rutaActiva = ruta;
                this.fechaActiva = ruta.fecha_iso;
                this.vistaMapa = 'dia';
                this._abrirPanel();
                this.pintarMapa(true);
            }
        }
        this.renderizarListaCargas();
        this.renderizarBarraEdicion();
    },

    // ---- distancia aproximada en km entre dos lat/lon (suficiente para rankear)
    _km: function (a, b) {
        const R = 111.32;
        const dy = (a[0] - b[0]) * R;
        const dx = (a[1] - b[1]) * R * Math.cos(a[0] * Math.PI / 180);
        return Math.sqrt(dx * dx + dy * dy);
    },

    _centroide: function (registros) {
        let sx = 0, sy = 0, n = 0;
        registros.forEach((r) => {
            const p = this._latLng(r);
            if (p) { sx += p[0]; sy += p[1]; n += 1; }
        });
        return n ? [sx / n, sy / n] : null;
    },

    /**
     * Para el rango seleccionado, ordena las demas cargas del mismo dia por
     * cercania real. Responde la pregunta que importa: "¿a donde conviene
     * mover esto?" en vez de dejar que el supervisor adivine.
     */
    _sugerenciasDestino: function (cargaId, franja) {
        const origen = this.datosRutas.find((r) => r.id === cargaId);
        if (!origen) return [];
        const mueven = origen.registros.filter((r) => r.franja_horaria === franja);
        const centro = this._centroide(mueven);
        if (!centro) return [];

        return this.datosRutas
            .filter((r) => r.id !== cargaId && r.fecha_iso === origen.fecha_iso)
            .map((r) => {
                const c = this._centroide(r.registros);
                const locs = [];
                r.registros.forEach((x) => {
                    if (x.localidad && locs.indexOf(x.localidad) === -1) locs.push(x.localidad);
                });
                return {
                    ruta: r,
                    km: c ? this._km(centro, c) : 9999,
                    mismaLocalidad: locs.length === 1 &&
                                    mueven.length && locs[0] === mueven[0].localidad,
                    enFranja: r.registros.filter((x) => x.franja_horaria === franja).length
                };
            })
            .sort((a, b) => a.km - b.km)
            .slice(0, 4);
    },

    /**
     * Mueve un rango horario COMPLETO (con todos sus registros) de una carga a
     * otra. El servidor revalida el muro de localidades y recalcula orden,
     * horas y km. Si rechaza el movimiento, se revierte.
     */
    moverFranja: async function (origenId, franja, destinoId) {
        if (!origenId || !destinoId || origenId === destinoId) return;
        const origen = this.datosRutas.find((r) => r.id === origenId);
        const destino = this.datosRutas.find((r) => r.id === destinoId);
        if (!origen || !destino) return;

        if (origen.fecha_iso !== destino.fecha_iso) {
            alert('No se puede mover trabajo entre dias distintos ('
                  + origen.fecha + ' → ' + destino.fecha + ').');
            return;
        }

        const mueven = origen.registros.filter((r) => r.franja_horaria === franja);
        if (!mueven.length) return;

        const respaldo = JSON.parse(JSON.stringify(this.datosRutas));
        origen.registros = origen.registros.filter((r) => r.franja_horaria !== franja);
        destino.registros = destino.registros.concat(mueven);
        this.seleccion = null;

        await this._recalcular(respaldo,
            mueven.length + ' predios de ' + franja + ' movidos a la carga ' + destinoId);
    },


    _localidadesDe: function (estado, cargaId) {
        const c = (estado || []).find((x) => x.id === cargaId);
        if (!c) return [];
        const s = [];
        c.registros.forEach((r) => {
            if (r.localidad && s.indexOf(r.localidad) === -1) s.push(r.localidad);
        });
        return s;
    },

    /**
     * Pregunta antes de juntar localidades distintas, nombrando la localidad
     * que se esta agregando y el costo real (km y minutos). Solo aparece por
     * mezclas NUEVAS: una que ya aprobaste no se vuelve a preguntar.
     */
    _confirmarMezcla: function (consultas) {
        if (!consultas.length) return true;
        const rank = { aviso: 1, riesgo: 2, inviable: 3 };
        const peor = consultas.reduce(
            (a, b) => ((rank[b.nivel] || 0) > (rank[a.nivel] || 0) ? b : a));

        const encabezado = {
            aviso: 'Este movimiento junta localidades distintas.',
            riesgo: 'ATENCION: las zonas que estas juntando quedan lejos.',
            inviable: 'ESTE MOVIMIENTO NO SE PUEDE EJECUTAR EN UNA JORNADA.'
        }[peor.nivel] || 'Este movimiento junta localidades distintas.';

        const detalle = consultas.map((c) => {
            const nuevas = (c.nuevas && c.nuevas.length)
                ? c.nuevas.join(' y ') : (c.localidades || []).join(' y ');
            const previas = (c.existentes && c.existentes.length)
                ? ' a una carga de ' + c.existentes.join(' y ') : '';
            const marca = { aviso: '', riesgo: '⚠ ', inviable: '⛔ ' }[c.nivel] || '';
            return marca + 'Carga ' + c.carga + ': agregas ' + nuevas + previas +
                   '.\n   ' + c.mensaje;
        }).join('\n\n');

        const cierre = peor.nivel === 'inviable'
            ? '\n\n¿Aun asi quieres aplicarlo? La carga quedara marcada como inviable.'
            : '\n\n¿Aplico el movimiento?';

        return window.confirm(encabezado + '\n\n' + detalle + cierre);
    },

    /**
     * Tras recalcular, los ids se renumeran. Se vuelve a enganchar la carga
     * activa por contenido: la que se quedo con mas predios de la anterior.
     */
    _reanclarActiva: function (previa) {
        if (!previa) return null;
        const sums = {};
        previa.registros.forEach((r) => { sums[r.suministro] = 1; });
        let mejor = null, mejorN = 0;
        this.datosRutas.forEach((c) => {
            let n = 0;
            c.registros.forEach((r) => { if (sums[r.suministro]) n += 1; });
            if (n > mejorN) { mejorN = n; mejor = c; }
        });
        return mejor || this.datosRutas[0] || null;
    },


    // Tras cada edicion se rehace el mapa suministro -> carga/orden, para que
    // el Excel que descargues refleje exactamente lo que ves en pantalla.
    _reconstruirAsignacion: function () {
        const a = {};
        this.datosRutas.forEach((c) => {
            c.registros.forEach((r) => {
                a[r.suministro] = { carga: c.id, orden: r.orden,
                                    tipo: r.tipo_servicio || '' };
            });
        });
        this.asignacion = a;
        this._toggleBotonExport();
    },

    _aviso: function (texto) {
        const cont = document.getElementById('rt-aviso');
        if (!cont) return;
        cont.textContent = '✓ ' + texto;
        cont.style.display = 'block';
        clearTimeout(this._avisoTimer);
        this._avisoTimer = setTimeout(() => { cont.style.display = 'none'; }, 4000);
    },


        // Clave gratuita de CARTO. Vacía = se usa OpenStreetMap, que no pide clave.
    CARTO_KEY: '',

    _capasBase: function () {
        const capas = {};
        const osm = '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors';
        const key = this.CARTO_KEY || window.RT_CARTO_KEY || '';
        if (key) {
            capas['Calles (CARTO)'] = L.tileLayer(
                'https://basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}{r}.png?key=' +
                    encodeURIComponent(key),
                { maxZoom: 19, attribution: osm + ' &copy; <a href="https://carto.com/attributions">CARTO</a>' });
        }
        capas['Calles (OpenStreetMap)'] = L.tileLayer(
            'https://tile.openstreetmap.org/{z}/{x}/{y}.png',
            { maxZoom: 19, attribution: osm });
        return capas;
    },

    inicializarMapa: function () {
        const div = document.getElementById('mapa-visor');
        if (!div || typeof L === 'undefined') return false;

        if (!this.map) {
            if (typeof proj4 !== 'undefined') {
                proj4.defs('EPSG:32717', '+proj=utm +zone=17 +south +datum=WGS84 +units=m +no_defs');
            }
            // preferCanvas: los círculos se dibujan en canvas; con cientos de puntos va más fluido
            this.map = L.map('mapa-visor', { preferCanvas: true, maxZoom: 19 })
                .setView([-8.11599, -79.02998], 13);

            const capas = this._capasBase();
            const nombres = Object.keys(capas);
            let elegida = nombres[0];
            try {
                const guardada = localStorage.getItem('rt-capa-base');
                if (guardada && capas[guardada]) elegida = guardada;
            } catch (e) { /* sin almacenamiento: se usa la primera */ }
            capas[elegida].addTo(this.map);

            if (nombres.length > 1) {
                L.control.layers(capas, null, { position: 'topright' }).addTo(this.map);
                this.map.on('baselayerchange', (ev) => {
                    try { localStorage.setItem('rt-capa-base', ev.name); } catch (e) { }
                });
            }
            this.capaRuta = L.featureGroup().addTo(this.map);
        }
        setTimeout(() => { if (this.map) this.map.invalidateSize(); }, 350);
        return true;
    },

    // Devuelve [lat, lon] o null. Prioriza lo que ya manda el backend.
    _latLng: function (item) {
        let lat = this._num(item.lat);
        let lon = this._num(item.lon);

        if (lat === null || lon === null) {
            const x = this._num(item.coord_x);
            const y = this._num(item.coord_y);
            if (x === null || y === null) return null;
            if (y < 0 && y > -20) { lat = y; lon = x; }
            else if (typeof proj4 !== 'undefined') {
                const c = proj4('EPSG:32717', 'EPSG:4326', [x, y]);
                lon = this._num(c[0]); lat = this._num(c[1]);
            } else { return null; }
        }
        if (lat === null || lon === null) return null;
        if (lat > 0 || lat < -20 || lon > -65 || lon < -85) return null;   // fuera de Peru
        return [lat, lon];
    },

    _colorDe: function (ruta) {
        const i = this.datosRutas.findIndex((r) => r.id === ruta.id);
        return this.COLORES[(i < 0 ? 0 : i) % this.COLORES.length];
    },

    abrirDetalleMapa: function (id) {
        const ruta = this.datosRutas.find((r) => r.id === id);
        if (!ruta) return;
        this.cancelarMovimiento();
        this._rutaActiva = ruta;
        this.fechaActiva = ruta.fecha_iso;
        this._abrirPanel();
        this.pintarMapa(true);
    },

    _abrirPanel: function () {
        const layout = document.getElementById('rt-layout');
        if (layout) layout.classList.add('rt-open');
        const izq = document.querySelector('.rt-panel-izq') || document.getElementById('rt-panel-izq');
        const der = document.querySelector('.rt-panel-der') || document.getElementById('rt-panel-der');
        if (izq) { izq.style.width = '38%'; izq.style.borderRight = '3px solid #cbd5e1'; }
        if (der) { der.style.width = '62%'; der.style.opacity = '1'; }
    },

    cambiarVistaMapa: function (modo) {
        this.vistaMapa = modo;
        this.pintarMapa(true);
    },

    /**
     * Dibuja el mapa segun la vista activa.
     *   'carga' -> solo la carga seleccionada, con numeros de orden
     *   'dia'   -> TODAS las cargas del dia, cada una en su color. Es la vista
     *              util para decidir fusiones: dos nubes de puntos que se
     *              entrelazan son candidatas obvias a juntarse.
     * Nunca reencuadra salvo que se pida (ajustar=true), para no marear al
     * usuario en cada movimiento.
     */
    // 'catastro' es la posicion tal cual la trajo la base. Cualquier otra cosa
    // (geocodificada, corregida o con los ejes dados vuelta) es una posicion
    // que dedujo el sistema y conviene que se vea distinta en el mapa.
    _coordDeducida: function (item) {
        const o = String((item && item.origen_coord) || '').toLowerCase();
        return !!o && o !== 'catastro' && o !== 'catastro_v2' && o !== 'desconocido' &&
               o !== 'manual' && o !== 'gis_sedalib';
    },

    pintarMapa: function (ajustar) {
        if (!this.inicializarMapa() || !this.capaRuta) return;
        this.capaRuta.clearLayers();
        this._marcadores = [];

        const activa = this._rutaActiva;
        const dia = this.fechaActiva || (activa && activa.fecha_iso);
        const verDia = this.vistaMapa === 'dia';
        const lista = verDia
            ? this.datosRutas.filter((r) => r.fecha_iso === dia)
            : (activa ? [activa] : []);

        this._cabeceraDetalle(lista, verDia, dia);

        const sel = this.seleccion;
        const bounds = [];

        lista.forEach((ruta) => {
            const esActiva = !!(activa && ruta.id === activa.id);
            const color = this._colorDe(ruta);
            const puntos = [];

            (ruta.registros || []).forEach((item) => {
                const pos = this._latLng(item);
                if (!pos) return;
                puntos.push(pos);
                bounds.push(pos);

                const marcado = !!(sel && sel.cargaId === ruta.id &&
                                   sel.franja === item.franja_horaria);
                const destacar = esActiva || !verDia;

                // Un punto que NO viene tal cual de catastro se dibuja con
                // borde punteado oscuro: el supervisor tiene que poder mirar el
                // mapa y saber de un vistazo cuales posiciones son deducidas y
                // cuales salieron de la base.
                                
                const deducida = this._coordDeducida(item);
                const revisar = item.estado_direccion === 'revisar';
                const manual = item.origen_coord === 'manual';      // fijada por el supervisor
                const m = L.circleMarker(pos, {
                    radius: marcado ? 11 : (destacar ? 8 : 5),
                    fillColor: color,
                    color: marcado ? '#1d4ed8' : (revisar ? '#d97706' :
                           (manual ? '#1d4ed8' : (deducida ? '#0f172a' : '#ffffff'))),
                    weight: (marcado || revisar || manual) ? 3 : 2,
                    dashArray: deducida && !marcado && !revisar ? '3, 3' : null,
                    fillOpacity: destacar ? 1 : 0.55
                });
                if (destacar) this._pintarCorreccion(item, pos);

                if (destacar) {
                    m.bindTooltip(String(item.orden || ''), {
                        permanent: true, direction: 'center', className: 'map-label-orden'
                    });
                }
                m.bindPopup(this._popup(item, ruta, color));
                if (esActiva) this._marcadores.push(m);
                this.capaRuta.addLayer(m);
            });

            if (puntos.length > 1) {
                L.polyline(puntos, {
                    color: color,
                    weight: esActiva || !verDia ? 3 : 1.5,
                    opacity: esActiva || !verDia ? 0.8 : 0.35,
                    dashArray: '8, 8'
                }).addTo(this.capaRuta);
            }
        });

        this._tiraInferior(lista, verDia);

        if (ajustar && bounds.length > 1) {
            this.map.fitBounds(L.latLngBounds(bounds), { padding: [45, 45] });
        } else if (ajustar && bounds.length === 1) {
            this.map.setView(bounds[0], 17);
        }
    },


    _cabeceraDetalle: function (lista, verDia, dia) {
        const titulo = document.getElementById('rt-detalle-titulo');
        const sub = document.getElementById('rt-detalle-sub');
        const activa = this._rutaActiva;

        if (titulo) {
            titulo.innerHTML = '';
            const fila = this._el('div', {
                style: 'display:flex;align-items:center;gap:10px;flex-wrap:wrap;'
            });
            fila.appendChild(this._el('span', {
                style: 'font-size:1.05rem;font-weight:700;color:#1e293b;',
                text: verDia
                    ? 'Día completo · ' + lista.length + ' cargas'
                    : 'Carga N° ' + (activa ? activa.id : '') +
                      ' · ' + (activa ? activa.localidad : '')
            }));

            const grupo = this._el('div', {
                style: 'display:flex;border:1px solid #cbd5e1;border-radius:6px;overflow:hidden;'
            });
            [['carga', 'Esta carga'], ['dia', 'Todo el día']].forEach(([modo, txt]) => {
                const on = (this.vistaMapa === modo);
                grupo.appendChild(this._el('button', {
                    style: 'border:none;padding:4px 10px;font-size:0.7rem;font-weight:700;' +
                           'cursor:pointer;background:' + (on ? '#2563eb' : '#ffffff') +
                           ';color:' + (on ? '#ffffff' : '#475569') + ';',
                    text: txt,
                    onclick: () => this.cambiarVistaMapa(modo)
                }));
            });
            fila.appendChild(grupo);
            titulo.appendChild(fila);
        }

        if (sub) {
            if (verDia) {
                const n = lista.reduce((a, r) => a + r.cantidad, 0);
                const km = lista.reduce((a, r) => a + (r.km_total || 0), 0);
                sub.textContent = (lista[0] ? lista[0].fecha : dia) + '  ·  ' + n +
                    ' predios  ·  ' + km.toFixed(1) + ' km en total  ·  ' +
                    'clic en un color para ver esa carga';
            } else if (activa) {
                sub.textContent = (activa.hora || '') + '  ·  ' + activa.cantidad +
                    ' predios  ·  ' + (activa.km_total || 0) + ' km  ·  ' + (activa.fecha || '');
            }
        }
    },

    // Franja inferior: en vista de carga son las tarjetas de predios; en vista
    // de dia es la leyenda de colores para saber cual es cual.
    _tiraInferior: function (lista, verDia) {
        const cont = document.getElementById('rt-scroll-tarjetas');
        if (!cont) return;
        cont.innerHTML = '';
        const frag = document.createDocumentFragment();

        if (verDia) {
            lista.forEach((ruta) => {
                const color = this._colorDe(ruta);
                const on = !!(this._rutaActiva && this._rutaActiva.id === ruta.id);
                frag.appendChild(this._el('div', {
                    style: 'display:flex;align-items:center;gap:8px;flex-shrink:0;cursor:pointer;' +
                           'padding:7px 11px;border-radius:6px;background:#fff;' +
                           'border:2px solid ' + (on ? color : '#e2e8f0') + ';',
                    onclick: () => { this._rutaActiva = ruta; this.pintarMapa(false);
                                     this.renderizarListaCargas(); }
                }, [
                    this._el('span', {
                        style: 'width:12px;height:12px;border-radius:50%;background:' + color + ';'
                    }),
                    this._el('span', {
                        style: 'font-size:0.72rem;font-weight:800;color:#1e293b;',
                        text: 'C' + ruta.id
                    }),
                    this._el('span', {
                        style: 'font-size:0.68rem;color:#64748b;white-space:nowrap;',
                        text: ruta.cantidad + ' pred · ' + (ruta.localidad || '').slice(0, 18)
                    })
                ]));
            });
        } else if (this._rutaActiva) {
            const color = this._colorDe(this._rutaActiva);
            let idx = 0;
            (this._rutaActiva.registros || []).forEach((item, i) => {
                const pintable = !!this._latLng(item);
                frag.appendChild(this._tarjeta(item, item.orden || (i + 1), color,
                                               pintable ? idx : -1));
                if (pintable) idx += 1;
            });
        }
        cont.appendChild(frag);
    },

    _direccion: function (item) {
        const num = (item.numero && item.numero !== 'S/N') ? item.numero : '';
        return ((item.via || '') + ' ' + num).trim() || 'Sin direccion';
    },

    _tarjeta: function (item, orden, color, idxMarcador) {
        const pintable = idxMarcador >= 0;
        const card = this._el('div', {
            class: 'rt-card-hover',
            style: 'min-width:225px;max-width:250px;background:#fff;border:1px solid ' +
                   (pintable ? '#cbd5e1' : '#fecaca') + ';border-radius:6px;padding:12px;' +
                   'flex-shrink:0;cursor:' + (pintable ? 'pointer' : 'default') + ';',
            onclick: pintable ? () => this.centrarMapaEnPunto(idxMarcador) : null
        });

        const top = this._el('div', {
            style: 'display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;gap:6px;'
        });
        top.appendChild(this._el('span', {
            style: 'font-weight:800;font-size:0.85rem;color:#1e293b;',
            text: item.suministro || ''
        }));
        top.appendChild(this._el('span', {
            style: 'background:' + color + ';color:#fff;padding:2px 6px;border-radius:4px;' +
                   'font-weight:bold;font-size:0.7rem;flex-shrink:0;',
            text: '#' + orden
        }));
        card.appendChild(top);

        if (item.hora_estimada) {
            card.appendChild(this._el('div', {
                style: 'font-size:0.78rem;font-weight:700;color:#0f766e;margin-bottom:4px;',
                text: '⏱ ' + item.hora_estimada +
                      (item.km_desde_anterior ? '   (+' + item.km_desde_anterior + ' km)' : '')
            }));
        }

        const dir = this._direccion(item);
        card.appendChild(this._el('div', {
            title: dir,
            style: 'font-size:0.7rem;color:#64748b;white-space:nowrap;overflow:hidden;' +
                   'text-overflow:ellipsis;margin-bottom:3px;',
            text: '📍 ' + dir
        }));
        card.appendChild(this._el('div', {
            style: 'font-size:0.65rem;color:#94a3b8;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;',
            text: '🏙 ' + (item.urbanizacion || '') + (item.localidad ? ' · ' + item.localidad : '')
        }));
        const etiquetas = this._el('div', {
            style: 'display:flex;flex-wrap:wrap;gap:4px;margin-top:5px;'
        });
        if (item.franja_horaria) {
            etiquetas.appendChild(this._el('span', {
                style: 'background:#f1f5f9;border:1px solid #cbd5e1;color:#475569;font-size:0.62rem;' +
                       'padding:2px 6px;border-radius:4px;font-weight:600;',
                text: item.franja_horaria
            }));
        }
        if (item.tipo_servicio) {
            const dual = item.tipo_servicio === 'AGUA Y DESAGUE';
            etiquetas.appendChild(this._el('span', {
                style: 'background:' + (dual ? '#eef2ff' : '#ecfeff') +
                       ';border:1px solid ' + (dual ? '#c7d2fe' : '#a5f3fc') +
                       ';color:' + (dual ? '#3730a3' : '#155e75') +
                       ';font-size:0.62rem;padding:2px 6px;border-radius:4px;font-weight:700;',
                text: item.tipo_servicio
            }));
        }
                const metaDir = this.ESTADOS_DIR[item.estado_direccion];
        if (metaDir) {
            etiquetas.appendChild(this._el('span', {
                title: item.nota_direccion || '',
                style: 'background:' + metaDir.fondo + ';border:1px solid ' + metaDir.borde +
                       ';color:' + metaDir.texto + ';font-size:0.62rem;padding:2px 6px;' +
                       'border-radius:4px;font-weight:700;',
                text: metaDir.chip
            }));
        }
        if (etiquetas.childNodes.length) card.appendChild(etiquetas);
        if (!pintable) {
            card.appendChild(this._el('div', {
                style: 'color:#b91c1c;font-size:0.62rem;margin-top:5px;font-weight:700;',
                text: '⚠ Sin ubicacion en el mapa'
            }));
            card.appendChild(this._el('button', {
                type: 'button',
                style: 'margin-top:6px;width:100%;padding:5px 8px;border-radius:5px;cursor:pointer;' +
                       'font-size:0.7rem;font-weight:700;background:#1d4ed8;color:#fff;border:1px solid #1d4ed8;',
                text: '📍 Ubicar en el mapa',
                onclick: (ev) => {
                    ev.stopPropagation();
                    if (this._rutaActiva) this.iniciarMovimiento(this._rutaActiva.id, item.suministro);
                }
            }));
        }
        return card;
    },

    centrarMapaEnPunto: function (idx) {
        const m = this._marcadores[idx];
        if (!m || !this.map) return;
        this.map.setView(m.getLatLng(), 18, { animate: true, duration: 0.5 });
        m.openPopup();
    },

    cerrarDetalle: function () {
        this.cancelarMovimiento();
        const layout = document.getElementById('rt-layout');
        if (layout) layout.classList.remove('rt-open');
        const izq = document.querySelector('.rt-panel-izq') || document.getElementById('rt-panel-izq');
        const der = document.querySelector('.rt-panel-der') || document.getElementById('rt-panel-der');
        if (izq) { izq.style.width = '100%'; izq.style.borderRight = '1px solid transparent'; }
        if (der) { der.style.width = '0%'; der.style.opacity = '0'; }
        document.querySelectorAll('.rt-row-hover').forEach((el) => el.classList.remove('rt-row-active'));
        if (this.capaRuta) this.capaRuta.clearLayers();
        this._marcadores = [];
        this._rutaActiva = null;
    },

    // ------------------------------------------- exportar la ruta al Excel
    // El Excel de ruta aplica a TODAS las actividades, inspecciones incluida.
    _toggleBotonExport: function () {
        const b = document.getElementById('rt-btn-ruta-excel');
        if (b) b.style.display = (this.asignacion && this.archivoPrincipal)
            ? 'inline-flex' : 'none';
    },

    /**
     * Devuelve el MISMO Excel que subiste, con 'tecnico' (vacia), 'carga' y
     * 'orden' al inicio y 'tipo' (AGUA / AGUA Y DESAGUE) al final.
     * Se reenvia el archivo original para no depender de estado en el servidor.
     */
    generarRutaExcel: async function () {
        if (!this.asignacion || !this.archivoPrincipal) {
            alert('Primero genera las cargas.');
            return;
        }
        const btn = document.getElementById('rt-btn-ruta-excel');
        const html = btn ? btn.innerHTML : '';
        const fd = new FormData();
        fd.append('archivo', this.archivoPrincipal);
        fd.append('asignacion', JSON.stringify(this.asignacion));
        if (this.colCruce) fd.append('col_cruce', this.colCruce);

        try {
            if (btn) { btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Generando...'; btn.disabled = true; }
            const resp = await fetch('/api/exportar_ruta_excel', { method: 'POST', body: fd });
            if (!resp.ok) {
                const e = await resp.json().catch(() => ({}));
                throw new Error(e.error || ('Error ' + resp.status));
            }
            const blob = await resp.blob();
            const a = document.createElement('a');
            a.href = URL.createObjectURL(blob);
            a.download = 'ruta_' + new Date().toISOString().slice(0, 10) + '.xlsx';
            document.body.appendChild(a);
            a.click();
            setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 1500);
        } catch (err) {
            alert('No se pudo generar el Excel de ruta: ' + err.message);
        } finally {
            if (btn) { btn.innerHTML = html; btn.disabled = false; }
        }
    },

    // =====================================================================
    //  DIRECCIÓN ↔ COORDENADA
    //  Pegar estos miembros dentro de `const rtApp = { ... }`. Los que ya
    //  existen (_popup, poblarCamposDireccion, _recalcular, deshacer,
    //  renderizarBarraEdicion) se REEMPLAZAN por estas versiones.
    // =====================================================================

    // Cómo se muestra cada estado que devuelve el validador.
    ESTADOS_DIR: {
        corregida: { titulo: 'Coordenada corregida por la dirección',
                     chip: '✓ Corregida por dirección',
                     fondo: '#ecfdf5', borde: '#a7f3d0', texto: '#065f46' },
        ubicada:   { titulo: 'Ubicada por la dirección (no tenía coordenada)',
                     chip: '✓ Ubicada por dirección',
                     fondo: '#ecfdf5', borde: '#a7f3d0', texto: '#065f46' },
        revisar:   { titulo: 'La coordenada no cuadra con la dirección',
                     chip: '⚠ Revisar dirección',
                     fondo: '#fffbeb', borde: '#fde68a', texto: '#92400e' },
        manual:    { titulo: 'Ubicación fijada por el supervisor',
                     chip: '📌 Fijada por supervisor',
                     fondo: '#eff6ff', borde: '#bfdbfe', texto: '#1d4ed8' },
        gis:       { titulo: 'Ubicado en su lote exacto',
                     chip: '🎯 Lote exacto',
                     fondo: '#f0fdfa', borde: '#99f6e4', texto: '#0f766e' }
    },
    actividad: '',
    _ocupado: false,

    _par: function (lat, lon) {
        const a = this._num(lat), b = this._num(lon);
        return (a === null || b === null) ? null : [a, b];
    },

    // En el mapa, la coordenada descartada (gris) o la propuesta (ámbar), unida
    // con una línea punteada a la posición con la que se rutea el predio.
    _pintarCorreccion: function (item, pos) {
        const est = item.estado_direccion;
        let otro = null, color = null, texto = '';
        if (est === 'corregida' || est === 'manual' || est === 'gis') {
            otro = this._par(item.lat_original, item.lon_original);
            color = '#94a3b8';
            texto = est === 'manual' ? 'Donde estaba antes de moverlo'
                  : (est === 'gis' ? 'Coordenada anterior (catastro)' : 'Coordenada original (descartada)');
        } else if (est === 'revisar') {
            otro = this._par(item.lat_propuesta, item.lon_propuesta);
            color = '#d97706';
            texto = 'Ubicación propuesta por la dirección';
        }
        if (!otro) return;
        L.polyline([otro, pos], {
            color: color, weight: 2, dashArray: '4, 6', opacity: 0.9, interactive: false
        }).addTo(this.capaRuta);
        L.circleMarker(otro, {
            radius: 6, color: color, weight: 2, fillColor: '#ffffff', fillOpacity: 1
        }).bindTooltip(texto + ' · ' + (item.suministro || '')).addTo(this.capaRuta);
    },

    // REEMPLAZA a _popup: ahora se arma con nodos (sin innerHTML) y trae los
    // botones para que el supervisor decida sobre las coordenadas dudosas.
    _popup: function (item, ruta, color) {
        const caja = this._el('div', { style: 'text-align:center;min-width:190px;max-width:270px;' });
        caja.appendChild(this._el('div', {
            style: 'color:' + color + ';font-size:1.05rem;font-weight:700;',
            text: 'Carga ' + ruta.id + ' · Orden #' + (item.orden || '')
        }));
        caja.appendChild(this._el('div', { style: 'font-weight:700;', text: 'SUM: ' + (item.suministro || '') }));
        caja.appendChild(this._el('div', { style: 'color:#64748b;margin:4px 0;', text: this._direccion(item) }));
        if (item.hora_estimada) {
            caja.appendChild(this._el('div', { style: 'font-weight:700;', text: 'Llega ~ ' + item.hora_estimada }));
        }
        if (item.franja_horaria) {
            caja.appendChild(this._el('div', { style: 'font-size:.8em;color:#475569;', text: item.franja_horaria }));
        }

        const meta = this.ESTADOS_DIR[item.estado_direccion];
        if (meta) {
            caja.appendChild(this._el('div', {
                style: 'margin-top:7px;padding:6px 8px;border-radius:5px;text-align:left;' +
                       'font-size:.75em;line-height:1.45;background:' + meta.fondo +
                       ';border:1px solid ' + meta.borde + ';color:' + meta.texto + ';'
            }, [this._el('strong', { text: meta.titulo }), this._el('br'),
                item.nota_direccion || '']));
        }
        const boton = (txt, fn, principal) => this._el('button', {
            type: 'button',
            style: 'margin-top:6px;width:100%;padding:5px 8px;border-radius:5px;cursor:pointer;' +
                   'font-size:.75em;font-weight:700;' +
                   (principal ? 'background:#2563eb;color:#fff;border:1px solid #2563eb;'
                              : 'background:#fff;color:#475569;border:1px solid #cbd5e1;'),
            text: txt,
            onclick: fn
        });
        if (item.estado_direccion === 'revisar' && this._par(item.lat_propuesta, item.lon_propuesta)) {
            caja.appendChild(boton('Usar la ubicación propuesta',
                () => this.aplicarPropuesta(ruta.id, item.suministro, false), true));
        }
        if (item.estado_direccion === 'corregida' && this._par(item.lat_original, item.lon_original)) {
            caja.appendChild(boton('Volver a la coordenada original',
                () => this.aplicarPropuesta(ruta.id, item.suministro, true), false));
        }
        // Mover el punto a mano (queda guardado para los próximos ruteos)
        const hayPropuesta = item.estado_direccion === 'revisar' &&
                             !!this._par(item.lat_propuesta, item.lon_propuesta);
        caja.appendChild(boton('📍 Mover este punto',
            () => this.iniciarMovimiento(ruta.id, item.suministro), !hayPropuesta));
        if (item.estado_direccion !== 'gis') {
            caja.appendChild(boton('🎯 Buscar el lote exacto',
                () => this.iniciarMovimiento(ruta.id, item.suministro, true), false));
        }
        const pos = this._par(item.lat, item.lon);
        const enlaces = this._el('div', {
            style: 'margin-top:6px;font-size:.72em;display:flex;justify-content:center;gap:10px;flex-wrap:wrap;'
        });
        enlaces.appendChild(this._el('a', {
            href: this._urlGoogleMaps(item), target: '_blank', rel: 'noopener',
            text: 'Dirección en Google Maps ↗'
        }));
        if (pos) {
            enlaces.appendChild(this._el('a', {
                href: this._urlGoogleMapsPunto(pos[0], pos[1]), target: '_blank', rel: 'noopener',
                text: 'Este punto en Google Maps ↗'
            }));
        }
        caja.appendChild(enlaces);
        return caja;
    },

    /**
     * El supervisor decide sobre una coordenada: usa la ubicación que propuso
     * la dirección, o vuelve a la original si la corrección automática no le
     * convence. La carga se recalcula en el servidor (orden, horas y km), y la
     * decisión queda en el Excel de coordenadas para catastro.
     */
    aplicarPropuesta: async function (cargaId, suministro, revertir) {
        if (this._ocupado) return;
        const carga = this.datosRutas.find((r) => r.id === cargaId);
        const reg = carga && (carga.registros || [])
            .find((x) => String(x.suministro) === String(suministro));
        if (!reg) return;
        const destino = revertir ? this._par(reg.lat_original, reg.lon_original)
                                 : this._par(reg.lat_propuesta, reg.lon_propuesta);
        if (!destino) return;

        const respaldo = JSON.parse(JSON.stringify(this.datosRutas));
        const obsPrevias = JSON.parse(JSON.stringify(this.coordsObservadas || []));
        respaldo._observadas = obsPrevias;          // para que "Deshacer" también las vuelva
        const actual = this._par(reg.lat, reg.lon);
        const notaBase = String(reg.nota_direccion || '').replace(/^El supervisor [^.]*\.\s*/, '');
        const previaManual = reg.origen_coord === 'manual' ? actual : null;
        const origenAntes = reg.origen_coord || '';

        reg.lat = destino[0];
        reg.lon = destino[1];
        reg.coord_x = destino[1];
        reg.coord_y = destino[0];
        if (revertir) {
            reg.estado_direccion = 'revisar';
            reg.lat_propuesta = actual ? actual[0] : null;
            reg.lon_propuesta = actual ? actual[1] : null;
            reg.lat_original = null;
            reg.lon_original = null;
            reg.origen_coord = reg.origen_original || 'catastro';
            reg.nota_direccion = 'El supervisor mantuvo la coordenada original. ' + notaBase;
            this._marcarObservada(suministro, 'mantenida_supervisor', null);
        } else {
            reg.estado_direccion = 'corregida';
            reg.lat_original = actual ? actual[0] : null;
            reg.lon_original = actual ? actual[1] : null;
            reg.lat_propuesta = null;
            reg.lon_propuesta = null;
            reg.origen_coord = 'corregida por el supervisor';
            reg.nota_direccion = 'El supervisor aceptó la ubicación propuesta. ' + notaBase;
            this._marcarObservada(suministro, 'corregida_supervisor', destino);
        }
        if (this.map) this.map.closePopup();

        this._ocupado = true;
        let ok = false;
        try {
            // La decisión del supervisor se guarda: en el próximo ruteo este
            // suministro sale directo en esta ubicación.
            respaldo._coordManual = { suministro: String(suministro), previa: previaManual };
            const guardado = await this._guardarCoordenadaManual({
                accion: 'guardar', suministro: String(suministro),
                lat: destino[0], lon: destino[1],
                lat_anterior: actual ? actual[0] : null, lon_anterior: actual ? actual[1] : null,
                origen_anterior: origenAntes, direccion: this._direccion(reg),
                localidad: reg.localidad || ''
            });
            if (!guardado) {
                this._restaurar(respaldo);
                return;
            }
            ok = await this._recalcular(respaldo,
                (revertir ? 'Se restauró la coordenada original de ' : 'Se reubicó ') +
                suministro + ' y se recalculó la carga');
            if (!ok) await this._revertirCoordManual(respaldo._coordManual);
        } finally {
            this._ocupado = false;
            if (!ok) {
                this.coordsObservadas = obsPrevias;
                this._toggleBotonCoords();
            }
        }
    },

    // Deja registrada la decisión del supervisor en la lista que va a catastro.
    _marcarObservada: function (suministro, estado, destino) {
        const lista = this.coordsObservadas || [];
        for (let i = lista.length - 1; i >= 0; i--) {
            if (String(lista[i].suministro) !== String(suministro)) continue;
            lista[i].estado = estado;
            if (destino) {
                lista[i].lat_corregida = destino[0];
                lista[i].lon_corregida = destino[1];
            }
            break;
        }
        this._toggleBotonCoords();
    },

    // Vuelve al estado anterior a un movimiento rechazado o fallido, sin
    // dejar el mapa ni la barra mostrando el cambio que no se aplicó.
    _restaurar: function (respaldo) {
        const id = this._rutaActiva && this._rutaActiva.id;
        this.datosRutas = respaldo;
        this._rutaActiva = this.datosRutas.find((r) => r.id === id) || null;
        this.renderizarListaCargas();
        this.renderizarBarraEdicion();
        if (this._rutaActiva) this.pintarMapa(false);
    },

    // REEMPLAZA a _recalcular: manda modo y actividad (las masivas se
    // recalculan con su propio tiempo por registro) y restaura bien si falla.
    _recalcular: async function (respaldo, mensajeOk, confirmado) {
        const btnBar = document.getElementById('rt-barra-edicion');
        try {
            if (btnBar) btnBar.style.opacity = '0.5';
            const resp = await fetch('/api/recalcular_cargas', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    tecnicos: this.tecnicosDia,
                    confirmado: !!confirmado,
                    modo: this.modo,
                    actividad: this.actividad || '',
                    cargas: this.datosRutas.map((r) => ({
                        id: r.id, fecha: r.fecha, fecha_iso: r.fecha_iso,
                        localidad: r.localidad, registros: r.registros,
                        localidades_previas: this._localidadesDe(respaldo, r.id)
                    }))
                })
            });
            const data = await resp.json().catch(() => ({}));

            if (resp.status === 409 && data.status === 'requiere_confirmacion') {
                if (btnBar) btnBar.style.opacity = '1';
                if (this._confirmarMezcla(data.confirmaciones || [])) {
                    return await this._recalcular(respaldo, mensajeOk, true);
                }
                this._restaurar(respaldo);
                return false;
            }
            if (!resp.ok) throw new Error(data.error || ('Error ' + resp.status));

            this.historial.push(respaldo);
            if (this.historial.length > 30) this.historial.shift();
            const previaActiva = this._rutaActiva;
            this.datosRutas = data.rutas;
            this.planPersonal = data.plan_personal || this.planPersonal;
            this._reconstruirAsignacion();
            this._rutaActiva = this._reanclarActiva(previaActiva);
            this.renderizarListaCargas();
            this.renderizarBarraEdicion();
            if (this._rutaActiva) this.pintarMapa(false);
            if (mensajeOk) this._aviso(mensajeOk);
            return true;
        } catch (err) {
            alert('No se pudo recalcular: ' + err.message);
            this._restaurar(respaldo);
            return false;
        } finally {
            if (btnBar) btnBar.style.opacity = '1';
        }
    },

    // REEMPLAZA a deshacer: no corre mientras hay un recálculo en curso y
    // también devuelve la lista de coordenadas observadas a como estaba.
    deshacer: function () {
        if (this._ocupado || !this.historial.length) return;
        const previaActiva = this._rutaActiva;
        const previo = this.historial.pop();
        // Si el paso que se deshace guardó una ubicación, la base vuelve también.
        if (previo._coordManual) this._revertirCoordManual(previo._coordManual);
        if (previo._observadas) {
            this.coordsObservadas = previo._observadas;
            this._toggleBotonCoords();
        }
        this.datosRutas = previo;
        this.seleccion = null;
        this._reconstruirAsignacion();
        this._rutaActiva = this._reanclarActiva(previaActiva);
        this.renderizarListaCargas();
        this.renderizarBarraEdicion();
        if (this._rutaActiva) this.pintarMapa(false);
    },

    // REEMPLAZA a renderizarBarraEdicion: "Deshacer" aparece siempre que haya
    // algo que deshacer, en cualquier actividad, no solo con más de 18 cargas.
    renderizarBarraEdicion: function () {
        const cont = document.getElementById('rt-barra-edicion');
        if (!cont) return;
        cont.innerHTML = '';

        const insp = this.modo === 'inspecciones';
        const porDia = {};
        this.datosRutas.forEach((c) => { porDia[c.fecha] = (porDia[c.fecha] || 0) + 1; });
        const excedidos = insp
            ? Object.keys(porDia).filter((f) => porDia[f] > this.UMBRAL_CARGAS) : [];
        const haySeleccion = !!(this.seleccion && insp);
        const hayHistorial = this.historial.length > 0;

        if (!excedidos.length && !haySeleccion && !hayHistorial) {
            cont.style.display = 'none';
            return;
        }
        cont.style.display = 'block';

        // --- panel del rango seleccionado, con los destinos más cercanos ----
        if (haySeleccion) {
            const sel = this.seleccion;
            const origen = this.datosRutas.find((r) => r.id === sel.cargaId);
            const n = origen
                ? origen.registros.filter((r) => r.franja_horaria === sel.franja).length : 0;
            const panel = this._el('div', {
                style: 'padding:10px 14px;background:#eff6ff;border-bottom:1px solid #bfdbfe;'
            });
            panel.appendChild(this._el('div', {
                style: 'font-weight:700;color:#1d4ed8;font-size:0.78rem;',
                text: 'Seleccionado: ' + sel.franja + ' de la carga ' + sel.cargaId +
                      '  (' + n + ' predios, resaltados en el mapa)'
            }));
            panel.appendChild(this._el('div', {
                style: 'color:#1e40af;font-size:0.71rem;margin:4px 0 7px;',
                text: 'Destinos más cercanos — clic para mover, o clic en cualquier ' +
                      'carga de la lista:'
            }));
            const fila = this._el('div', { style: 'display:flex;flex-wrap:wrap;gap:6px;' });
            this._sugerenciasDestino(sel.cargaId, sel.franja).forEach((s) => {
                const color = this._colorDe(s.ruta);
                fila.appendChild(this._el('button', {
                    type: 'button',
                    title: s.ruta.localidad + ' · ' + s.ruta.cantidad + ' predios · ' + s.ruta.hora,
                    style: 'display:flex;align-items:center;gap:6px;background:#fff;' +
                           'border:1px solid ' + (s.mismaLocalidad ? color : '#cbd5e1') +
                           ';border-left:4px solid ' + color + ';border-radius:5px;' +
                           'padding:4px 9px;font-size:0.71rem;font-weight:700;' +
                           'color:#1e293b;cursor:pointer;',
                    text: '→ C' + s.ruta.id + '  ' + s.km.toFixed(1) + ' km' +
                          (s.enFranja ? '  (ya tiene ' + s.enFranja + ' en ese rango)' : '') +
                          (s.mismaLocalidad ? '  ✓ misma localidad' : ''),
                    onclick: () => this.moverFranja(sel.cargaId, sel.franja, s.ruta.id)
                }));
            });
            fila.appendChild(this._el('button', {
                type: 'button',
                style: 'background:#fff;border:1px solid #cbd5e1;color:#64748b;' +
                       'border-radius:5px;padding:4px 9px;font-size:0.71rem;cursor:pointer;',
                text: '✕ Cancelar',
                onclick: () => this.seleccionarFranja(sel.cargaId, sel.franja)
            }));
            panel.appendChild(fila);
            cont.appendChild(panel);
        }

        if (excedidos.length) {
            const caja = this._el('div', {
                style: 'padding:10px 14px;background:#fffbeb;border-bottom:1px solid #fde68a;'
            });
            caja.appendChild(this._el('div', {
                style: 'font-weight:700;color:#92400e;font-size:0.78rem;',
                text: '⚠ ' + excedidos.map((f) => f + ': ' + porDia[f] + ' cargas').join('  ·  ') +
                      '  (deseado: hasta ' + this.UMBRAL_CARGAS + ')'
            }));
            caja.appendChild(this._el('div', {
                style: 'color:#a16207;font-size:0.72rem;margin-top:4px;line-height:1.5;',
                text: 'Arrastra un rango horario de una carga a otra para juntarlos, o ' +
                      'haz clic en el rango y luego en la carga destino. Cuando una carga ' +
                      'queda vacía desaparece sola.'
            }));
            cont.appendChild(caja);
        }

        if (hayHistorial) {
            const fila = this._el('div', {
                style: 'display:flex;gap:8px;padding:8px 14px;background:#f8fafc;' +
                       'border-bottom:1px solid #e2e8f0;'
            });
            fila.appendChild(this._el('button', {
                type: 'button',
                style: 'background:#fff;border:1px solid #d97706;color:#b45309;padding:4px 10px;' +
                       'border-radius:4px;font-size:0.72rem;font-weight:700;cursor:pointer;',
                text: '↶ Deshacer (' + this.historial.length + ')',
                onclick: () => this.deshacer()
            }));
            cont.appendChild(fila);
        }
    },

    // Resumen de la validación, debajo de los chips del resumen general.
    // =====================================================================
    //  UBICAR / MOVER UN PUNTO A MANO
    //  El supervisor arrastra el pin (o hace clic en el mapa) hasta donde
    //  está el predio. La ubicación se guarda en el servidor por suministro y
    //  manda sobre catastro en los próximos ruteos.
    // =====================================================================
    _mov: null,

    // Texto de búsqueda: dirección + urbanización + localidad, sin repetir.
    _textoBusqueda: function (item) {
        const loc = String(item.localidad || item.distrito || '').replace(/^OTRA:\s*/i, '');
        const partes = [];
        [this._direccion(item), item.urbanizacion, loc].forEach((p) => {
            p = String(p || '').trim();
            if (!p || /^(sin direccion|direccion no especificada|sin localidad)$/i.test(p)) return;
            if (partes.some((q) => q.toUpperCase().indexOf(p.toUpperCase()) >= 0)) return;
            partes.push(p);
        });
        partes.push('La Libertad', 'Perú');
        return partes.join(', ');
    },

    // Enlaces de Google Maps (solo se abre Google Maps para mirar; no se
    // traen datos de Google al sistema).
    _urlGoogleMaps: function (item) {
        return 'https://www.google.com/maps/search/?api=1&query=' +
               encodeURIComponent(this._textoBusqueda(item));
    },

    _urlGoogleMapsPunto: function (lat, lon) {
        return 'https://www.google.com/maps/search/?api=1&query=' +
               encodeURIComponent(Number(lat).toFixed(6) + ',' + Number(lon).toFixed(6));
    },

    _buscarRegistro: function (cargaId, suministro) {
        const carga = this.datosRutas.find((r) => r.id === cargaId) || null;
        const reg = carga && (carga.registros || [])
            .find((x) => String(x.suministro) === String(suministro));
        return { carga: carga, reg: reg || null };
    },

    iniciarMovimiento: function (cargaId, suministro, conGis) {
        if (this._ocupado || !this.inicializarMapa()) return;
        this.cancelarMovimiento();
        const { carga, reg } = this._buscarRegistro(cargaId, suministro);
        if (!reg) return;
        this.map.closePopup();

        const actual = this._latLng(reg);              // null si no tenía ubicación
        const c = this.map.getCenter();
        const inicio = actual || this._centroide(carga.registros || []) || [c.lat, c.lng];
        const icono = L.divIcon({
            className: 'rt-pin-mover',
            html: '<div style="width:28px;height:28px;border-radius:50% 50% 50% 0;' +
                  'transform:rotate(-45deg);background:#1d4ed8;border:3px solid #fff;' +
                  'box-shadow:0 2px 7px rgba(0,0,0,.5);"></div>',
            iconSize: [28, 28],
            iconAnchor: [14, 30]
        });
        const marker = L.marker(inicio, {
            draggable: true, autoPan: true, icon: icono, zIndexOffset: 2000,
            title: 'Arrástrame hasta el predio'
        }).addTo(this.map);
        const linea = actual
            ? L.polyline([actual, inicio], {
                color: '#1d4ed8', weight: 2, dashArray: '4, 6', interactive: false
            }).addTo(this.map)
            : null;

        const alClic = (ev) => { marker.setLatLng(ev.latlng); this._actualizarMovimiento(); };
        // Mientras se mueve un punto, los popups de los otros estorban.
        const sinPopups = () => { setTimeout(() => { if (this.map) this.map.closePopup(); }, 0); };
        marker.on('drag dragend', () => this._actualizarMovimiento());
        this.map.on('click', alClic);
        this.map.on('popupopen', sinPopups);

        const barra = this._barraMovimiento(reg, !actual);
        this._mov = {
            cargaId: cargaId, suministro: String(reg.suministro), marker: marker,
            linea: linea, actual: actual, alClic: alClic, sinPopups: sinPopups, barra: barra
        };
        this._actualizarMovimiento();
        this.map.setView(inicio, Math.max(this.map.getZoom(), 17));
        if (conGis) this.buscarEnGisSedalib();
    },

    // Pide al servidor el punto del lote en el GIS de Sedalib y lleva el pin
    // ahí. No guarda nada: el supervisor lo mira y decide con "Guardar".
    buscarEnGisSedalib: async function () {
        const mov = this._mov;
        if (!mov || mov.buscandoGis) return;
        const aviso = document.getElementById('rt-mover-gis-msg');
        const btn = document.getElementById('rt-mover-gis');
        const decir = (txt, color) => {
            if (aviso) { aviso.textContent = txt; aviso.style.color = color || '#475569'; }
        };
        mov.buscandoGis = true;
        if (btn) btn.disabled = true;
        decir('Buscando el suministro ' + mov.suministro + ' en el plano de lotes…');
        try {
            const resp = await fetch('/api/rutas/gis_sedalib', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ suministro: mov.suministro })
            });
            const data = await resp.json().catch(() => ({}));
            if (this._mov !== mov) return;                  // se canceló mientras buscaba
            if (resp.status === 401) { decir('Tu sesión expiró. Inicia sesión otra vez.', '#b91c1c'); return; }
            const lat = this._num(data.lat), lon = this._num(data.lon);
            if (!resp.ok || !data.success || lat === null || lon === null) {
                decir(data.error || ('No se pudo consultar el plano de lotes (error ' + resp.status + ').'),
                      '#b45309');
                return;
            }
            mov.marker.setLatLng([lat, lon]);
            this._actualizarMovimiento();
            this.map.setView([lat, lon], Math.max(this.map.getZoom(), 18));
            decir('✓ El plano de lotes ubica el lote aquí. Revísalo y pulsa "Guardar ubicación".',
                  '#0f766e');
        } catch (err) {
            if (this._mov === mov) decir('No hay conexión con el servidor.', '#b91c1c');
        } finally {
            mov.buscandoGis = false;
            if (btn) btn.disabled = false;
        }
    },

    _barraMovimiento: function (reg, sinUbicacion) {
        const barra = this._el('div', {
            id: 'rt-barra-mover',
            style: 'position:absolute;top:10px;left:50%;transform:translateX(-50%);z-index:1000;' +
                   'background:#fff;border:2px solid #1d4ed8;border-radius:8px;padding:10px 12px;' +
                   'box-shadow:0 4px 14px rgba(0,0,0,.25);width:min(560px,92%);' +
                   'font-size:.78rem;color:#1e293b;cursor:default;'
        });
        barra.appendChild(this._el('div', {
            style: 'font-weight:800;color:#1d4ed8;margin-bottom:3px;',
            text: '📍 ' + (sinUbicacion ? 'Ubicar' : 'Mover') + ' el suministro ' + reg.suministro
        }));
        barra.appendChild(this._el('div', { style: 'color:#475569;', text: this._textoBusqueda(reg) }));
        barra.appendChild(this._el('div', {
            style: 'margin-top:4px;color:#64748b;',
            text: 'Arrastra el pin azul o haz clic en el mapa donde está el predio. ' +
                  'Si dudas, compáralo en Google Maps.'
        }));
        barra.appendChild(this._el('div', {
            id: 'rt-mover-coords',
            style: 'margin-top:4px;font-family:monospace;font-size:.72rem;color:#334155;'
        }));
        barra.appendChild(this._el('div', {
            id: 'rt-mover-gis-msg',
            style: 'margin-top:3px;font-size:.72rem;font-weight:600;'
        }));

        const fila = this._el('div', {
            style: 'display:flex;flex-wrap:wrap;align-items:center;gap:8px;margin-top:8px;'
        });
        const enlace = (id, href, txt) => this._el('a', {
            id: id, href: href, target: '_blank', rel: 'noopener',
            style: 'color:#1d4ed8;font-weight:700;font-size:.72rem;text-decoration:underline;',
            text: txt
        });
        fila.appendChild(enlace('rt-mover-gmaps-dir', this._urlGoogleMaps(reg),
                                'Buscar la dirección en Google Maps ↗'));
        fila.appendChild(enlace('rt-mover-gmaps-punto', '#', 'Ver el pin en Google Maps ↗'));
        fila.appendChild(this._el('span', { style: 'flex:1;' }));
        const boton = (txt, estilo, fn) => this._el('button', {
            type: 'button', text: txt, onclick: fn,
            style: 'padding:6px 12px;border-radius:5px;cursor:pointer;font-weight:700;' +
                   'font-size:.75rem;' + estilo
        });
        const btnGis = boton('🎯 Lote exacto', 'background:#f0fdfa;color:#0f766e;border:1px solid #5eead4;',
                             () => this.buscarEnGisSedalib());
        btnGis.id = 'rt-mover-gis';
        btnGis.title = 'Lleva el pin al lote del suministro según el plano de lotes';
        fila.appendChild(btnGis);
        fila.appendChild(boton('Cancelar', 'background:#fff;color:#475569;border:1px solid #cbd5e1;',
                               () => this.cancelarMovimiento()));
        fila.appendChild(boton('Guardar ubicación', 'background:#1d4ed8;color:#fff;border:1px solid #1d4ed8;',
                               () => this.guardarMovimiento()));
        barra.appendChild(fila);

        const cont = document.getElementById('mapa-visor');
        if (cont) cont.appendChild(barra);
        if (typeof L !== 'undefined' && L.DomEvent) {
            L.DomEvent.disableClickPropagation(barra);
            L.DomEvent.disableScrollPropagation(barra);
        }
        return barra;
    },

    _actualizarMovimiento: function () {
        const mov = this._mov;
        if (!mov) return;
        const ll = mov.marker.getLatLng();
        if (mov.linea && mov.actual) mov.linea.setLatLngs([mov.actual, ll]);
        const txt = document.getElementById('rt-mover-coords');
        if (txt) {
            let t = 'Nueva ubicación: ' + ll.lat.toFixed(6) + ', ' + ll.lng.toFixed(6);
            if (mov.actual) {
                t += '  ·  a ' + Math.round(this._km(mov.actual, [ll.lat, ll.lng]) * 1000) +
                     ' m de donde estaba';
            }
            txt.textContent = t;
        }
        const link = document.getElementById('rt-mover-gmaps-punto');
        if (link) link.href = this._urlGoogleMapsPunto(ll.lat, ll.lng);
    },

    _quitarMovimiento: function () {
        const mov = this._mov;
        if (!mov) return;
        if (this.map) {
            this.map.off('click', mov.alClic);
            this.map.off('popupopen', mov.sinPopups);
            this.map.removeLayer(mov.marker);
            if (mov.linea) this.map.removeLayer(mov.linea);
        }
        if (mov.barra && mov.barra.parentNode) mov.barra.parentNode.removeChild(mov.barra);
        this._mov = null;
    },

    cancelarMovimiento: function () {
        this._quitarMovimiento();
    },

    guardarMovimiento: async function () {
        const mov = this._mov;
        if (!mov || this._ocupado) return;
        const { reg } = this._buscarRegistro(mov.cargaId, mov.suministro);
        if (!reg) { this._quitarMovimiento(); return; }

        const ll = mov.marker.getLatLng();
        const nuevo = [Math.round(ll.lat * 1e7) / 1e7, Math.round(ll.lng * 1e7) / 1e7];
        const actual = this._latLng(reg);
        const respaldo = JSON.parse(JSON.stringify(this.datosRutas));
        const obsPrevias = JSON.parse(JSON.stringify(this.coordsObservadas || []));
        respaldo._observadas = obsPrevias;
        // Para "Deshacer": si ya estaba fijada a mano se vuelve a esa; si no, se borra.
        respaldo._coordManual = {
            suministro: String(reg.suministro),
            previa: reg.origen_coord === 'manual' ? actual : null
        };

        this._ocupado = true;
        try {
            const guardado = await this._guardarCoordenadaManual({
                accion: 'guardar', suministro: String(reg.suministro),
                lat: nuevo[0], lon: nuevo[1],
                lat_anterior: actual ? actual[0] : null, lon_anterior: actual ? actual[1] : null,
                origen_anterior: reg.origen_coord || '',
                direccion: this._direccion(reg), localidad: reg.localidad || ''
            });
            if (!guardado) return;          // el pin queda para reintentar

            this._quitarMovimiento();
            if (reg.origen_coord !== 'manual') reg.origen_original = reg.origen_coord || '';
            reg.lat = nuevo[0];
            reg.lon = nuevo[1];
            reg.coord_x = nuevo[1];
            reg.coord_y = nuevo[0];
            reg.sin_ubicacion = false;
            reg.origen_coord = 'manual';
            reg.estado_direccion = 'manual';
            reg.lat_original = actual ? actual[0] : null;
            reg.lon_original = actual ? actual[1] : null;
            reg.lat_propuesta = null;
            reg.lon_propuesta = null;
            reg.nota_direccion = 'Ubicación fijada por el supervisor: se usará en los próximos ruteos.';
            this._registrarObservada(reg, actual, nuevo);

            const ok = await this._recalcular(respaldo, 'Se guardó la ubicación de ' +
                                              reg.suministro + ' y se recalculó la carga');
            if (!ok) {
                // La pantalla volvió atrás: la base también, para que no queden distintas.
                this.coordsObservadas = obsPrevias;
                this._toggleBotonCoords();
                await this._revertirCoordManual(respaldo._coordManual);
            }
        } finally {
            this._ocupado = false;
        }
    },

    _guardarCoordenadaManual: async function (datos) {
        try {
            const resp = await fetch('/api/rutas/coordenada_manual', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(datos)
            });
            const data = await resp.json().catch(() => ({}));
            if (resp.status === 401) {
                alert('Tu sesión expiró. Inicia sesión otra vez para guardar ubicaciones.');
                return false;
            }
            if (!resp.ok || !data.success) {
                alert('No se pudo guardar la ubicación: ' + (data.error || ('error ' + resp.status)));
                return false;
            }
            return true;
        } catch (err) {
            alert('No se pudo guardar la ubicación: no hay conexión con el servidor.');
            return false;
        }
    },

    _revertirCoordManual: function (info) {
        if (!info || !info.suministro) return Promise.resolve(true);
        const datos = info.previa
            ? { accion: 'guardar', suministro: info.suministro, lat: info.previa[0],
                lon: info.previa[1], origen_anterior: 'deshacer' }
            : { accion: 'eliminar', suministro: info.suministro };
        return this._guardarCoordenadaManual(datos);
    },

    // Deja la corrección en la lista "Coordenadas a corregir" que va a catastro.
    _registrarObservada: function (reg, actual, nuevo) {
        if (!this.coordsObservadas) this.coordsObservadas = [];
        const lista = this.coordsObservadas;
        let fila = null;
        for (let i = lista.length - 1; i >= 0; i--) {
            if (String(lista[i].suministro) === String(reg.suministro)) { fila = lista[i]; break; }
        }
        if (!fila) {
            fila = {
                suministro: String(reg.suministro), localidad: reg.localidad || '',
                direccion: this._direccion(reg),
                lon_registrada: actual ? actual[1] : null, lat_registrada: actual ? actual[0] : null
            };
            lista.push(fila);
        }
        fila.estado = 'corregida_supervisor';
        fila.lon_corregida = nuevo[1];
        fila.lat_corregida = nuevo[0];
        fila.motivo = 'Ubicado a mano por el supervisor en el mapa de Rutas';
        this._toggleBotonCoords();
    },

    // Qué hizo el GIS de Sedalib en este proceso (o por qué no se usó).
    _resumenGis: function (g) {
        const falla = !!g.error;
        const caja = this._el('div', {
            style: 'margin:0 14px 8px;padding:8px 10px;border-radius:6px;font-size:0.72rem;' +
                   'background:' + (falla ? '#fffbeb' : '#f0fdfa') + ';border:1px solid ' +
                   (falla ? '#fde68a' : '#99f6e4') + ';color:' + (falla ? '#92400e' : '#0f766e') + ';'
        });
        caja.appendChild(this._el('div', { style: 'font-weight:700;', text: '🎯 Lote exacto (plano de lotes)' }));
        const partes = [];
        if (g.activo) {
            partes.push((g.ubicados || 0) + ' predios ubicados en su lote exacto');
            if (g.desde_cache) partes.push(g.desde_cache + ' ya estaban consultados');
            if (g.consultados) partes.push(g.consultados + ' consultados ahora');
            if (g.pendientes) partes.push(g.pendientes + ' quedaron para el próximo proceso');
        }
        if (partes.length) caja.appendChild(this._el('div', { text: partes.join(' · ') }));
        if (falla) {
            caja.appendChild(this._el('div', {
                text: (g.activo ? 'No se pudo usar del todo: ' : 'No se usó: ') + g.error
            }));
        }
        return caja;
    },

    _resumenDirecciones: function (vd) {
        const caja = this._el('div', {
            style: 'margin:0 14px 8px;padding:8px 10px;border-radius:6px;font-size:0.72rem;' +
                   'background:#f8fafc;border:1px solid #e2e8f0;'
        });
        caja.appendChild(this._el('div', {
            style: 'font-weight:700;color:#334155;', text: 'Dirección vs. coordenada'
        }));
        const fila = this._el('div', { style: 'display:flex;flex-wrap:wrap;gap:12px;margin-top:4px;' });
        [
            [(vd.verificadas || 0) + (vd.aproximadas || 0), 'coinciden', '#065f46'],
            [vd.corregidas || 0, 'corregidas', '#065f46'],
            [vd.ubicadas || 0, 'ubicadas por dirección', '#065f46'],
            [vd.revisar || 0, 'por revisar (en ámbar en el mapa)', '#b45309'],
            [vd.fuera_de_localidad || 0, 'propuestas fuera de su localidad (no se movieron)', '#b45309'],
            [vd.fijadas_supervisor || 0, 'fijadas por el supervisor', '#1d4ed8'],
            [vd.gis_sedalib || 0, 'ubicadas en su lote exacto', '#0f766e'],
            [vd.sin_verificar || 0, 'sin con qué comparar', '#64748b']
        ].filter((p) => p[0] > 0).forEach(([n, txt, col]) => {
            fila.appendChild(this._el('span', {
                style: 'color:' + col + ';font-weight:700;', text: n + ' ' + txt
            }));
        });
        caja.appendChild(fila);

        const mapa = vd.mapa || {};
        let nota = '', colorNota = '#94a3b8';
        if (!mapa.disponible) {
            nota = 'Falta el mapa de calles en el servidor (ejecuta descargar_calles_osm.py): ' +
                   'solo se comparó cada predio con los de su misma calle.';
            colorNota = '#b45309';
        } else if (mapa.generado) {
            const dias = Math.floor((Date.now() - Date.parse(mapa.generado)) / 86400000);
            nota = 'Calles de OpenStreetMap del ' + String(mapa.generado).slice(0, 10) +
                   (dias > 60 ? ' (tiene ' + dias + ' días: conviene actualizarlo).' : '.') +
                   ' Haz clic en un punto para moverlo; los ámbar traen una ubicación propuesta.';
            if (dias > 60) colorNota = '#b45309';
        }
        if (nota) {
            caja.appendChild(this._el('div', { style: 'margin-top:4px;color:' + colorNota + ';', text: nota }));
        }
        return caja;
    },

    // REEMPLAZA a poblarCamposDireccion: sugiere UNA columna de dirección
    // completa si existe; si no, solo las de urbanización, vía y número
    // municipal. Nunca medidor, recibo, documento, ruta, etc.
    poblarCamposDireccion: function () {
        const cont = document.getElementById('rt-dir-campos');
        if (!cont) return;
        cont.innerHTML = '';
        if (!this.columnasExcel.length) {
            cont.appendChild(this._el('span', {
                style: 'font-size:0.7rem;color:#94a3b8;',
                text: 'Sube primero el Excel principal.'
            }));
            this._previewDireccion();
            return;
        }

        const U = (c) => String(c).toUpperCase().normalize('NFD')
            .replace(/[̀-ͯ]/g, '').replace(/[_\.\s]+/g, ' ').trim();
        const NO = /MEDIDOR|RECIBO|SUMINISTRO|DOC|TELEF|CELUL|ORDEN|FECHA|CORREO|EMAIL|RUTA|CICLO|LECTUR|REFEREN/;
        const cols = this.columnasExcel.map(String);
        const completas = cols.filter((c) => /DIRECC|DOMICILIO/.test(U(c)) && !NO.test(U(c)));
        const partes = cols.filter((c) => !NO.test(U(c)) &&
            /^(URB|URBANIZ|HABILIT|VIA|NOMBRE VIA|TIPO VIA|CALLE|AVENIDA|JIRON|NRO MUNIC|NUM MUNIC|NUMERO MUNIC|N MUNICIPAL|MUNICIPAL)/.test(U(c)));
        const sugeridas = new Set(completas.length ? completas.slice(0, 1) : partes);

        cols.forEach((col, k) => {
            const sugerida = sugeridas.has(col);
            const id = 'rt-dir-' + k;
            const chk = this._el('input', {
                type: 'checkbox', id: id, value: col,
                style: 'accent-color:#2563eb;cursor:pointer;'
            });
            if (sugerida) chk.checked = true;
            chk.addEventListener('change', () => this._previewDireccion());
            const lab = this._el('label', {
                for: id,
                style: 'display:inline-flex;align-items:center;gap:5px;background:#fff;' +
                       'border:1px solid ' + (sugerida ? '#93c5fd' : '#e2e8f0') + ';' +
                       'border-radius:5px;padding:3px 8px;font-size:0.7rem;' +
                       'color:#334155;cursor:pointer;font-weight:600;'
            });
            lab.appendChild(chk);
            lab.appendChild(document.createTextNode(col));
            cont.appendChild(lab);
        });
        this._previewDireccion();
    },

    // ------------------------------------- exportar el resumen de trabajo
    exportarExcel: function () {
        if (!this.datosRutas.length) { alert('No hay cargas que exportar.'); return; }
        if (typeof XLSX === 'undefined') { alert('Falta la libreria XLSX.'); return; }

        const filas = [];
        this.datosRutas.forEach((r) => {
            (r.registros || []).forEach((it) => {
                filas.push({
                    CARGA: r.id,
                    FECHA: r.fecha,
                    LOCALIDAD: r.localidad,
                    HORARIO_CARGA: r.hora,
                    ORDEN: it.orden,
                    SUMINISTRO: it.suministro,
                    FRANJA: it.franja_horaria,
                    HORA_ESTIMADA: it.hora_estimada,
                    DISTRITO: it.distrito,
                    URBANIZACION: it.urbanizacion,
                    VIA: it.via,
                    NUMERO: it.numero,
                    TIPO: it.tipo_servicio || '',
                    LATITUD: it.lat,
                    LONGITUD: it.lon,
                    KM_DESDE_ANTERIOR: it.km_desde_anterior,
                    ORIGEN_COORDENADA: it.origen_coord === 'gis_sedalib' ? 'lote exacto' : it.origen_coord
                });
            });
        });
        const wb = XLSX.utils.book_new();
        XLSX.utils.book_append_sheet(wb, XLSX.utils.json_to_sheet(filas), 'Cargas');

        if (this.noProgramados.length) {
            XLSX.utils.book_append_sheet(wb,
                XLSX.utils.json_to_sheet(this.noProgramados.map((x) => ({
                    SUMINISTRO: x.suministro, FECHA: x.fecha, LOCALIDAD: x.localidad,
                    FRANJA: x.franja_horaria, DISTRITO: x.distrito,
                    VIA: x.via, NUMERO: x.numero, MOTIVO: x.motivo
                }))), 'No programados');
        }
        if (this.planPersonal) {
            const plan = [];
            Object.keys(this.planPersonal).forEach((f) => {
                const p = this.planPersonal[f];
                Object.keys(p.asignacion || {}).forEach((b) => {
                    plan.push({
                        FECHA: f, LOCALIDAD: b,
                        TECNICOS_NECESARIOS: p.asignacion[b].pide,
                        TECNICOS_ASIGNADOS: p.asignacion[b].recibe,
                        DISPONIBLES_DIA: p.tecnicos_disponibles,
                        REQUERIDOS_DIA: p.tecnicos_requeridos
                    });
                });
            });
            XLSX.utils.book_append_sheet(wb, XLSX.utils.json_to_sheet(plan), 'Personal');
        }
        XLSX.writeFile(wb, 'cargas_' + new Date().toISOString().slice(0, 10) + '.xlsx');
    }
};

// =============================================================== PANTALLA DE INICIO
// Lo primero que se ve al entrar a Rutas: el mapa de la zona y un panel
// "Empieza aquí" (arrastrar el Excel, elegir quién arma el ruteo, ayuda de
// columnas y un Excel de ejemplo). Cuando ya hay cargas, todo funciona como antes.
(function () {
    'use strict';
    if (typeof rtApp === 'undefined') return;
    const A = rtApp;
    const orig = {
        cerrarDetalle: A.cerrarDetalle,
        renderizarListaCargas: A.renderizarListaCargas,
        _toggleBotonExport: A._toggleBotonExport,
        inicializarMapa: A.inicializarMapa
    };

    A.CENTRO_INICIO = [-8.11599, -79.02998];   // Trujillo
    A._enInicio = false;

    const CSS = [
        '.rt-inicio{padding:18px;display:flex;flex-direction:column;gap:14px}',
        '.rt-inicio-zona{border:2px dashed #cbd5e1;border-radius:10px;padding:22px 14px;text-align:center;' +
            'cursor:pointer;background:#f8fafc;transition:all .15s}',
        '.rt-inicio-zona:hover,.rt-inicio-zona:focus{border-color:#2563eb;background:#eff6ff;outline:none}',
        '.rt-inicio-zona.rt-sobre{border-color:#16a34a;background:#f0fdf4}',
        '.rt-inicio-zona-t{font-weight:700;color:#1e293b;margin-top:8px;font-size:.92rem}',
        '.rt-inicio-zona-s{color:#64748b;font-size:.76rem;margin-top:2px}',
        '.rt-inicio-etq{font-size:.72rem;font-weight:800;color:#64748b;letter-spacing:.04em}',
        '.rt-inicio-modos{display:flex;flex-direction:column;gap:8px}',
        '.rt-inicio-modo{display:flex;gap:12px;align-items:flex-start;text-align:left;width:100%;background:#fff;' +
            'border:1px solid #e2e8f0;border-radius:8px;padding:11px 12px;cursor:pointer;font:inherit}',
        '.rt-inicio-modo:hover{border-color:#93c5fd;background:#f8fbff}',
        '.rt-inicio-modo.rt-sel{border:2px solid #2563eb;padding:10px 11px;background:#eff6ff}',
        '.rt-inicio-modo i{color:#2563eb;font-size:1rem;margin-top:2px;width:18px;text-align:center}',
        '.rt-inicio-modo b{display:block;color:#1e293b;font-size:.85rem}',
        '.rt-inicio-modo span{display:block;color:#64748b;font-size:.74rem;margin-top:2px}',
        '.rt-inicio-pasos{display:flex;flex-direction:column;gap:7px;padding-top:12px;border-top:1px solid #e2e8f0}',
        '.rt-inicio-paso{display:flex;align-items:center;gap:9px;color:#475569;font-size:.8rem}',
        '.rt-inicio-paso em{font-style:normal;width:22px;height:22px;border-radius:50%;background:#dbeafe;' +
            'color:#1d4ed8;display:flex;align-items:center;justify-content:center;font-size:.72rem;' +
            'font-weight:800;flex-shrink:0}',
        '.rt-inicio-ayuda{border:1px solid #e2e8f0;border-radius:8px;padding:10px 12px;background:#fff;' +
            'font-size:.78rem;color:#475569}',
        '.rt-inicio-ayuda summary{cursor:pointer;font-weight:700;color:#1e293b}',
        '.rt-inicio-ayuda ul{margin:8px 0;padding-left:18px;line-height:1.55}',
        '.rt-inicio-ayuda button{margin-top:4px;background:#f1f5f9;border:1px solid #cbd5e1;color:#1e293b;' +
            'border-radius:6px;padding:6px 10px;cursor:pointer;font-size:.76rem;font-weight:600}',
        '.rt-inicio-ayuda button:hover{background:#e2e8f0}',
        '.rt-leyenda{background:#fff;border:1px solid #cbd5e1;border-radius:8px;padding:6px 10px;' +
            'font-size:11px;color:#334155;box-shadow:0 1px 4px rgba(0,0,0,.15);line-height:1.3}',
        '.rt-leyenda summary{cursor:pointer;font-weight:700}',
        '.rt-leyenda .rt-ley-fila{display:flex;align-items:center;gap:6px;margin-top:4px}'
    ].join('\n');

    function ponerEstilos() {
        if (document.getElementById('rt-inicio-css')) return;
        const st = document.createElement('style');
        st.id = 'rt-inicio-css';
        st.textContent = CSS;
        document.head.appendChild(st);
    }

    // Ya hay algo procesado (aunque no haya salido ninguna carga)
    A._hayResultado = function () {
        return (this.datosRutas && this.datosRutas.length > 0) || !!this.resumen;
    };

    A.mostrarInicio = function () {
        const cont = document.getElementById('rt-lista-cargas');
        if (!cont || this._hayResultado()) return;
        ponerEstilos();
        this._enInicio = true;
        cont.innerHTML = '';
        cont.appendChild(this._panelInicio());

        const fijar = (id, prop, valor) => {
            const el = document.getElementById(id);
            if (el) el[prop] = valor;
        };
        fijar('rt-titulo-lista', 'textContent', 'EMPIEZA AQUÍ');
        fijar('rt-detalle-titulo', 'textContent', 'Mapa de la zona');
        fijar('rt-detalle-sub', 'textContent',
              'Cuando generes el ruteo, aquí verás cada carga con sus puntos.');
        ['rt-badge-total', 'rt-btn-cerrar-detalle', 'rt-scroll-tarjetas'].forEach((id) => {
            const el = document.getElementById(id);
            if (!el) return;
            if (el.getAttribute('data-rt-display') === null) {
                el.setAttribute('data-rt-display', el.style.display || '');   // para dejarlo como estaba
            }
            el.style.display = 'none';
        });

        this._abrirPanel();
        this._vigilarMapa();
        if (this.map) {
            if (this.capaRuta) this.capaRuta.clearLayers();
            this.map.setView(this.CENTRO_INICIO, 13);
        }
    };

    A._salirDeInicio = function () {
        if (!this._enInicio) return;
        this._enInicio = false;
        const t = document.getElementById('rt-titulo-lista');
        if (t) t.textContent = 'CARGAS OPTIMIZADAS';
        ['rt-badge-total', 'rt-btn-cerrar-detalle', 'rt-scroll-tarjetas'].forEach((id) => {
            const el = document.getElementById(id);
            if (el) el.style.display = el.getAttribute('data-rt-display') || '';
        });
    };

    // El mapa se crea recién cuando la sección Rutas se ve en pantalla (Leaflet
    // no se puede dibujar en un contenedor oculto). Además, cada vez que el
    // panel cambia de tamaño se reacomoda solo.
    A._vigilarMapa = function () {
        if (this._observador) return;
        const div = document.getElementById('mapa-visor');
        if (!div) return;
        const revisar = () => {
            if (!div.offsetWidth || !div.offsetHeight) return;
            if (!this.map) {
                if (this._enInicio && this.inicializarMapa()) this.map.setView(this.CENTRO_INICIO, 13);
            } else {
                this.map.invalidateSize();
            }
        };
        if (typeof ResizeObserver === 'undefined') {
            setTimeout(revisar, 400);
            return;
        }
        let pendiente = false;
        this._observador = new ResizeObserver(() => {
            if (pendiente) return;
            pendiente = true;
            requestAnimationFrame(() => { pendiente = false; revisar(); });
        });
        this._observador.observe(div);
    };

    A._panelInicio = function () {
        const el = this._el.bind(this);
        const caja = el('div', { class: 'rt-inicio' });

        // --- zona para arrastrar o elegir el Excel
        const input = el('input', {
            type: 'file', accept: '.xlsx,.xls,.csv', style: 'display:none;',
            onchange: (ev) => {
                const f = ev.target.files && ev.target.files[0];
                ev.target.value = '';
                if (f) this._archivoDesdeInicio(f);
            }
        });
        const zona = el('div', {
            class: 'rt-inicio-zona', role: 'button', tabindex: '0',
            title: 'Arrastra tu Excel aquí o haz clic para elegirlo',
            onclick: () => input.click(),
            onkeydown: (ev) => {
                if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); input.click(); }
            },
            ondragover: (ev) => { ev.preventDefault(); zona.classList.add('rt-sobre'); },
            ondragleave: () => zona.classList.remove('rt-sobre'),
            ondrop: (ev) => {
                ev.preventDefault();
                zona.classList.remove('rt-sobre');
                const f = ev.dataTransfer && ev.dataTransfer.files && ev.dataTransfer.files[0];
                if (f) this._archivoDesdeInicio(f);
            }
        }, [
            el('i', { class: 'fas fa-file-excel', style: 'font-size:1.9rem;color:#16a34a;' }),
            el('div', { class: 'rt-inicio-zona-t', text: 'Arrastra aquí tu Excel' }),
            el('div', { class: 'rt-inicio-zona-s', text: 'o haz clic para elegirlo (.xlsx, .xls o .csv)' }),
            input
        ]);
        caja.appendChild(zona);

        // --- quién arma el ruteo (solo si el modal tiene esa opción)
        if (document.querySelector('input[name="modo_ruteo"]')) {
            const actual = typeof this.modoRuteo === 'function' ? this.modoRuteo() : 'sistema';
            const modos = el('div', { class: 'rt-inicio-modos' });
            [
                { modo: 'sistema', icono: 'fa-magic', t: 'El sistema arma el ruteo',
                  s: 'Agrupa los suministros por cercanía y reparte las cargas.' },
                { modo: 'excel', icono: 'fa-table', t: 'Ya viene armado en mi Excel',
                  s: 'Tu Excel trae la carga y el orden; el sistema arma los planos.' }
            ].forEach((m) => {
                modos.appendChild(el('button', {
                    type: 'button', 'data-modo': m.modo,
                    class: 'rt-inicio-modo' + (m.modo === actual ? ' rt-sel' : ''),
                    onclick: () => this._elegirModoInicio(m.modo)
                }, [
                    el('i', { class: 'fas ' + m.icono }),
                    el('div', {}, [el('b', { text: m.t }), el('span', { text: m.s })])
                ]));
            });
            caja.appendChild(el('div', { class: 'rt-inicio-etq', text: '¿QUIÉN ARMA EL RUTEO?' }));
            caja.appendChild(modos);
        }

        // --- los pasos
        const pasos = el('div', { class: 'rt-inicio-pasos' });
        ['Sube tu Excel y elige la actividad',
         'Revisa las cargas en el mapa y corrige los puntos que estén mal',
         'Imprime los planos o exporta las cargas'].forEach((txt, i) => {
            pasos.appendChild(el('div', { class: 'rt-inicio-paso' },
                                 [el('em', { text: String(i + 1) }), el('span', { text: txt })]));
        });
        caja.appendChild(pasos);

        // --- ayuda de columnas + Excel de ejemplo
        const ayuda = el('details', { class: 'rt-inicio-ayuda' });
        ayuda.appendChild(el('summary', { text: '¿Qué columnas necesita mi Excel?' }));
        const lista = el('ul');
        [
            ['SUMINISTRO', ' (obligatoria). También sirve CLICODFAC.'],
            ['LOCALIDAD o DISTRITO', ': recomendada, ayuda a ubicar mejor cada punto.'],
            ['Dirección', ': una o varias columnas (vía, número, urbanización). Las eliges al subir.'],
            ['FECHA y FRANJA HORARIA', ': solo para inspecciones con cita, por ejemplo 08:00 AM - 10:00 AM.'],
            ['Coordenadas', ': no hacen falta. Se toman de catastro, del plano de lotes o de la dirección.'],
            ['Si el ruteo ya viene armado', ': una columna con la CARGA y, si quieres, otra con el ORDEN.']
        ].forEach((p) => lista.appendChild(el('li', {}, [el('b', { text: p[0] }), p[1]])));
        ayuda.appendChild(lista);
        ayuda.appendChild(el('button', {
            type: 'button', onclick: () => this.descargarEjemploRutas()
        }, [el('i', { class: 'fas fa-download', style: 'margin-right:6px;' }), 'Descargar Excel de ejemplo']));
        caja.appendChild(ayuda);

        return caja;
    };

    A._elegirModoInicio = function (modo) {
        const r = document.querySelector('input[name="modo_ruteo"][value="' + modo + '"]');
        if (r) r.checked = true;
        document.querySelectorAll('.rt-inicio-modo').forEach((b) => {
            b.classList.toggle('rt-sel', b.getAttribute('data-modo') === modo);
        });
        this.abrirModal();
        if (typeof this.cambiarActividad === 'function') this.cambiarActividad();
    };

    // El archivo soltado en la pantalla pasa directo a la ventana de siempre.
    A._archivoDesdeInicio = function (file) {
        if (!/\.(xlsx|xls|csv)$/i.test(file.name || '')) {
            alert('Ese archivo no es un Excel. Usa un archivo .xlsx, .xls o .csv.');
            return;
        }
        this.abrirModal();
        if (typeof this.cambiarActividad === 'function') this.cambiarActividad();
        const input = document.getElementById('rt-file-input-1');
        if (!input) return;
        try {
            const dt = new DataTransfer();
            dt.items.add(file);
            input.files = dt.files;
        } catch (err) {
            alert('No se pudo poner el archivo solo. Elígelo en la ventana que se abrió.');
            return;
        }
        // igual que si el usuario lo hubiera elegido: lee las columnas, etc.
        input.dispatchEvent(new Event('change', { bubbles: true }));
    };

    A.descargarEjemploRutas = function () {
        if (typeof XLSX === 'undefined') { alert('Falta la librería XLSX.'); return; }
        const wb = XLSX.utils.book_new();
        const hoja = (filas, anchos) => {
            const ws = XLSX.utils.aoa_to_sheet(filas);
            ws['!cols'] = anchos.map((w) => ({ wch: w }));
            return ws;
        };
        XLSX.utils.book_append_sheet(wb, hoja([
            ['SUMINISTRO', 'FECHA', 'FRANJA HORARIA', 'LOCALIDAD', 'URBANIZACION', 'DIRECCION', 'NUMERO'],
            ['12345678901', '25/11/2026', '08:00 AM - 10:00 AM', 'TRUJILLO', 'URB. EJEMPLO', 'JR. EJEMPLO', '123'],
            ['12345678902', '25/11/2026', '10:00 AM - 12:00 PM', 'MOCHE', '', 'AV. EJEMPLO', '456'],
            ['12345678903', '25/11/2026', '02:00 PM - 04:00 PM', 'EL PORVENIR', 'URB. EJEMPLO', 'CA. EJEMPLO', '789']
        ], [14, 12, 22, 14, 16, 18, 9]), 'Lo arma el sistema');
        XLSX.utils.book_append_sheet(wb, hoja([
            ['CARGA', 'ORDEN', 'SUMINISTRO', 'LOCALIDAD', 'DIRECCION', 'NUMERO'],
            ['1', '1', '12345678901', 'TRUJILLO', 'JR. EJEMPLO', '123'],
            ['1', '2', '12345678902', 'TRUJILLO', 'AV. EJEMPLO', '456'],
            ['2', '1', '12345678903', 'MOCHE', 'CA. EJEMPLO', '789']
        ], [8, 8, 14, 14, 18, 9]), 'Ya viene armado');
        XLSX.utils.book_append_sheet(wb, hoja([
            ['Cómo llenar el Excel para Rutas'],
            [''],
            ['SUMINISTRO: obligatoria (también sirve CLICODFAC).'],
            ['LOCALIDAD o DISTRITO: recomendada, ayuda a ubicar mejor cada punto.'],
            ['Dirección: una o varias columnas (vía, número, urbanización). Se eligen al subir el archivo.'],
            ['FECHA y FRANJA HORARIA: solo para inspecciones con cita (ejemplo: 08:00 AM - 10:00 AM).'],
            ['Coordenadas: no hacen falta. Se toman de catastro, del plano de lotes o de la dirección.'],
            ['Si el ruteo ya viene armado: una columna con la CARGA y, opcional, otra con el ORDEN de visita.'],
            [''],
            ['Los suministros y direcciones de estas hojas son solo de ejemplo.']
        ], [95]), 'Léeme');
        XLSX.writeFile(wb, 'ejemplo_rutas.xlsx');
    };

    // Leyenda: el color del punto es la carga; el borde dice de dónde salió.
    A._controlLeyenda = function () {
        const c = L.control({ position: 'bottomleft' });
        c.onAdd = () => {
            const d = L.DomUtil.create('div', 'rt-leyenda');
            L.DomEvent.disableClickPropagation(d);
            L.DomEvent.disableScrollPropagation(d);
            const punto = (borde, grosor, guion) =>
                '<svg width="16" height="16" aria-hidden="true"><circle cx="8" cy="8" r="5.5" fill="#64748b" ' +
                'stroke="' + borde + '" stroke-width="' + grosor + '"' +
                (guion ? ' stroke-dasharray="2,2"' : '') + '/></svg>';
            const colores = ['#10b981', '#3b82f6', '#f59e0b', '#8b5cf6'].map((c2) =>
                '<svg width="10" height="10" aria-hidden="true"><circle cx="5" cy="5" r="4.5" fill="' + c2 +
                '"/></svg>').join('');
            d.innerHTML =
                '<details open><summary>Leyenda</summary>' +
                '<div class="rt-ley-fila">' + colores + ' Cada color es una carga</div>' +
                '<div class="rt-ley-fila">' + punto('#ffffff', 2, false) + ' Catastro o lote exacto</div>' +
                '<div class="rt-ley-fila">' + punto('#0f172a', 2, true) + ' Ubicado por su dirección</div>' +
                '<div class="rt-ley-fila">' + punto('#d97706', 3, false) + ' Por revisar</div>' +
                '<div class="rt-ley-fila">' + punto('#1d4ed8', 3, false) + ' Fijado a mano</div>' +
                '</details>';
            return d;
        };
        return c;
    };

    A.inicializarMapa = function () {
        const ok = orig.inicializarMapa.apply(this, arguments);
        if (ok && this.map && !this._leyenda) {
            ponerEstilos();
            this._leyenda = this._controlLeyenda();
            this._leyenda.addTo(this.map);
        }
        return ok;
    };

    A.renderizarListaCargas = function () {
        if (this._hayResultado()) this._salirDeInicio();
        const out = orig.renderizarListaCargas.apply(this, arguments);
        const b = document.getElementById('rt-btn-resumen-excel');
        if (b) b.style.display = this.datosRutas.length ? '' : 'none';
        return out;
    };

    A._toggleBotonExport = function () {
        const out = orig._toggleBotonExport.apply(this, arguments);
        const b = document.getElementById('rt-btn-resumen-excel');
        if (b) b.style.display = this.datosRutas.length ? '' : 'none';
        return out;
    };

    A.cerrarDetalle = function () {
        const out = orig.cerrarDetalle.apply(this, arguments);
        if (!this._hayResultado()) this.mostrarInicio();
        return out;
    };

    const arrancar = () => {
        try { A.mostrarInicio(); } catch (err) { console.warn('Rutas: no se pudo mostrar el inicio', err); }
    };
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', arrancar);
    else arrancar();
})();
