/* ============================================================================
   MÓDULO FOTOCHECK CORPORATIVO — CONSORCIO ECMAN - RADIAN (v2)
   ----------------------------------------------------------------------------
   - Medidas exactas: 5.4 cm × 8.5 cm (54 mm × 85 mm | 638 × 1004 px @ 300 DPI)
   - Datos 100% auto-cargados del sistema (sin tener que digitar nada)
   - Borrado de fondo calidad estudio a blanco puro (#FFFFFF):
       1) IA ISNet en navegador (@imgly/background-removal)
       2) Respaldo MediaPipe SelfieSegmentation corregido
       3) Respaldo servidor (/api/fotocheck/quitar-fondo rembg/OpenCV)
       + Filtro de componente conexo mayor (0 motas negras, 0 restos en bordes)
   - Ropa formal elegante automática (terno azul/negro varón, blazer azul/negro
     dama) alineada automáticamente a cabeza, mentón y cuello del operario
   - Descarga en PDF (Hoja A4 y Tarjeta 5.4×8.5 cm CR80) y PNG 300 DPI (pHYs)
   ============================================================================ */

(function () {
    'use strict';

    // Constantes físicas exactas (5.4 cm x 8.5 cm @ 300 DPI)
    const CARD_MM_W = 54.0;
    const CARD_MM_H = 85.0;
    const CARD_W = 638;
    const CARD_H = 1004;
    const DPI_PPM = 11811; // 300 DPI en píxeles por metro (para chunk PNG pHYs)

    // Caja de fotografía dentro del anverso (en px de 638x1004)
    const PHOTO_BOX = { x: 160, y: 334, w: 318, h: 356, r: 20 };
    const PORTRAIT_W = 480;
    const PORTRAIT_H = 537; // Exacta proporción 318:356

    const LS_CONTRATO_KEY = 'radian_fotocheck_contrato_v1';
    const CONTRATO_DEFAULT = 'CONTRATO N° 036 - 2024';

    // Catálogo de prendas formales fotorealistas (700x700 transparente con cuello calado)
    const TRAJES_CFG = {
        hombre_azul: {
            url: '/static/trajes/traje_hombre_azul.png?v=2',
            label: 'Terno Azul',
            knotFrac: 0.386,
            collarTopFrac: 0.275,
            collarHalfWFrac: 0.116,
            shoulderRatio: 3.05,
            isWoman: false,
        },
        hombre_negro: {
            url: '/static/trajes/traje_hombre_negro.png?v=2',
            label: 'Terno Negro',
            knotFrac: 0.369,
            collarTopFrac: 0.265,
            collarHalfWFrac: 0.116,
            shoulderRatio: 3.05,
            isWoman: false,
        },
        mujer_azul: {
            url: '/static/trajes/traje_mujer_azul.png?v=2',
            label: 'Blazer Azul',
            knotFrac: 0.560,
            collarTopFrac: 0.280,
            collarHalfWFrac: 0.106,
            shoulderRatio: 2.85,
            isWoman: true,
        },
        mujer_negro: {
            url: '/static/trajes/traje_mujer_negro.png?v=2',
            label: 'Blazer Negro',
            knotFrac: 0.538,
            collarTopFrac: 0.270,
            collarHalfWFrac: 0.106,
            shoulderRatio: 2.85,
            isWoman: true,
        },
    };

    const assets = {
        gota: null,
        sello: null,
        trajes: {},
        promesa: null,
    };

    // Estado del modal individual
    const state = {
        empleadoId: null,
        empleadoNombre: '',
        linea1: '',
        linea2: '',
        cargo: '',
        dni: '',
        sexo: '',
        contrato: localStorage.getItem(LS_CONTRATO_KEY) || CONTRATO_DEFAULT,
        bordeCorte: true,
        tieneFotoGuardada: false,
        fotoNuevaSinGuardar: false,

        // Imágenes de retrato
        fotoOriginalImg: null,      // HTMLImageElement original
        cutoutRgbaCanvas: null,     // Canvas RGBA limpio (fondo transparente, 0 motas)
        geometria: null,            // { faceCX, headTopY, headW, neckY, neckW, collarY }
        quitarFondo: true,
        traje: 'hombre_azul',       // 'hombre_azul' | 'hombre_negro' | 'mujer_azul' | 'mujer_negro' | 'ninguno'
        trajeOffsetY: 0,            // -60..60 px de retrato
        trajeEscala: 1.0,           // 0.75..1.35
        zoom: 1.0,                  // 0.7..2.0
        offsetX: 0,
        offsetY: 0,

        // Arrastrar para encuadrar
        arrastrando: false,
        dragStartX: 0,
        dragStartY: 0,
        dragInitOffX: 0,
        dragInitOffY: 0,
        ladoVista: 'ambos',
    };

    // Estado del modal por lote
    const loteState = {
        items: [],
        quitarFondo: true,
        trajeAuto: true,
        bordeCorte: true,
    };

    // Instancias lazy de IA
    let imglyModulePromise = null;
    let mpSegmenter = null;
    let mpLoadingPromise = null;
    let mpCallbackResolve = null;

    // =========================================================================
    // 1. UTILIDADES GENERALES (Imágenes, PNG 300 DPI pHYs, helpers)
    // =========================================================================
    function el(id) { return document.getElementById(id); }

    function cargarImagen(src) {
        return new Promise((resolve, reject) => {
            const img = new Image();
            img.crossOrigin = 'anonymous';
            img.onload = () => resolve(img);
            img.onerror = (e) => reject(e);
            img.src = src;
        });
    }

    function precargarAssets() {
        if (assets.promesa) return assets.promesa;
        const cargas = [
            cargarImagen('/static/fotocheck_gota.png').then(img => { assets.gota = img; }).catch(() => null),
            cargarImagen('/static/fotocheck_sello_firma.png').then(img => { assets.sello = img; }).catch(() => null),
        ];
        Object.keys(TRAJES_CFG).forEach(k => {
            cargas.push(
                cargarImagen(TRAJES_CFG[k].url).then(img => { assets.trajes[k] = img; }).catch(() => null)
            );
        });
        assets.promesa = Promise.all(cargas);
        return assets.promesa;
    }

    function trajePorDefectoSegunSexo(sexo) {
        const s = String(sexo || '').trim().toUpperCase();
        if (s.startsWith('F') || s.includes('MUJ') || s.includes('DAM')) {
            return 'mujer_azul';
        }
        return 'hombre_azul';
    }

    function dividirNombreLocal(apellidosNombres) {
        const completo = String(apellidosNombres || '').trim().toUpperCase();
        if (!completo) return ['', ''];
        const partes = completo.split(/\s+/).filter(Boolean);
        if (partes.length <= 1) return [completo, ''];
        if (partes.length === 2) return [partes[0], partes[1]];
        if (partes.length === 3) return [partes.slice(0, 2).join(' '), partes[2]];
        return [partes.slice(0, 2).join(' '), partes.slice(2).join(' ')];
    }

    function fileToDataURL(file) {
        return new Promise((resolve, reject) => {
            const reader = new FileReader();
            reader.onload = () => resolve(reader.result);
            reader.onerror = reject;
            reader.readAsDataURL(file);
        });
    }

    function nombreArchivoSeguro(txt) {
        return String(txt || 'empleado')
            .normalize('NFD').replace(/[\u0300-\u036f]/g, '')
            .replace(/[^a-zA-Z0-9_-]+/g, '_')
            .replace(/^_+|_+$/g, '')
            .slice(0, 60) || 'empleado';
    }

    function descargarBlob(blob, filename) {
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = filename;
        document.body.appendChild(a);
        a.click();
        setTimeout(() => {
            document.body.removeChild(a);
            URL.revokeObjectURL(url);
        }, 500);
    }

    // CRC32 + chunk pHYs (300 DPI exactos) para PNG
    const CRC_TABLE = (() => {
        const t = new Uint32Array(256);
        for (let n = 0; n < 256; n++) {
            let c = n;
            for (let k = 0; k < 8; k++) c = (c & 1) ? (0xedb88320 ^ (c >>> 1)) : (c >>> 1);
            t[n] = c >>> 0;
        }
        return t;
    })();

    function crc32(bytes) {
        let c = 0xffffffff;
        for (let i = 0; i < bytes.length; i++) c = CRC_TABLE[(c ^ bytes[i]) & 0xff] ^ (c >>> 8);
        return (c ^ 0xffffffff) >>> 0;
    }

    async function canvasToPng300DpiBlob(canvas) {
        const rawBlob = await new Promise(resolve => canvas.toBlob(resolve, 'image/png'));
        const buf = new Uint8Array(await rawBlob.arrayBuffer());
        if (buf.length < 33 || buf[0] !== 0x89 || buf[1] !== 0x50) return rawBlob;

        const phys = new Uint8Array(21);
        const dv = new DataView(phys.buffer);
        dv.setUint32(0, 9, false);
        phys[4] = 0x70; phys[5] = 0x48; phys[6] = 0x59; phys[7] = 0x73; // "pHYs"
        dv.setUint32(8, DPI_PPM, false);
        dv.setUint32(12, DPI_PPM, false);
        phys[16] = 1;
        dv.setUint32(17, crc32(phys.subarray(4, 17)), false);

        const out = new Uint8Array(buf.length + phys.length);
        out.set(buf.subarray(0, 33), 0);
        out.set(phys, 33);
        out.set(buf.subarray(33), 33 + phys.length);
        return new Blob([out], { type: 'image/png' });
    }

    // =========================================================================
    // 2. MOTOR DE BORRADO DE FONDO CALIDAD ESTUDIO (RGBA + 0 MOTAS + 0 RESTOS)
    // =========================================================================
    function prepararCanvasEntrada(imgEl, maxSide = 900) {
        let w = imgEl.naturalWidth || imgEl.width;
        let h = imgEl.naturalHeight || imgEl.height;
        if (Math.max(w, h) > maxSide) {
            const k = maxSide / Math.max(w, h);
            w = Math.round(w * k);
            h = Math.round(h * k);
        }
        const c = document.createElement('canvas');
        c.width = w;
        c.height = h;
        c.getContext('2d').drawImage(imgEl, 0, 0, w, h);
        return c;
    }

    /**
     * Limpia cualquier máscara RGBA de persona:
     *  - Conserva ÚNICAMENTE el componente conexo más grande (elimina motas negras
     *    flotantes arriba de la cabeza y restos de objetos en bordes izquierdo/derecho)
     *  - Elimina halos semitransparentes sucios en el contorno
     */
    function limpiarMascaraPersona(rgbaCanvas) {
        const w = rgbaCanvas.width;
        const h = rgbaCanvas.height;
        const ctx = rgbaCanvas.getContext('2d', { willReadFrequently: true });
        const imgData = ctx.getImageData(0, 0, w, h);
        const d = imgData.data;

        // 1. Etiquetado de componentes conexos sobre mapa binario (alpha >= 70)
        const total = w * h;
        const labels = new Int32Array(total);
        const queue = new Int32Array(total);
        let curLabel = 0;
        let bestLabel = 0;
        let bestCount = 0;

        for (let idx = 0; idx < total; idx++) {
            if (labels[idx] !== 0 || d[idx * 4 + 3] < 70) continue;
            curLabel++;
            let head = 0, tail = 0;
            labels[idx] = curLabel;
            queue[tail++] = idx;

            while (head < tail) {
                const p = queue[head++];
                const px = p % w;
                const py = (p - px) / w;
                if (px > 0) {
                    const n = p - 1;
                    if (labels[n] === 0 && d[n * 4 + 3] >= 70) { labels[n] = curLabel; queue[tail++] = n; }
                }
                if (px + 1 < w) {
                    const n = p + 1;
                    if (labels[n] === 0 && d[n * 4 + 3] >= 70) { labels[n] = curLabel; queue[tail++] = n; }
                }
                if (py > 0) {
                    const n = p - w;
                    if (labels[n] === 0 && d[n * 4 + 3] >= 70) { labels[n] = curLabel; queue[tail++] = n; }
                }
                if (py + 1 < h) {
                    const n = p + w;
                    if (labels[n] === 0 && d[n * 4 + 3] >= 70) { labels[n] = curLabel; queue[tail++] = n; }
                }
            }

            if (tail > bestCount) {
                bestCount = tail;
                bestLabel = curLabel;
            }
        }

        // 2. Dilatar ligeramente (2px) la región permitida alrededor del componente mayor
        //    para conservar suavizado de cabello, y borrar TODO lo demás (motas / basura)
        if (bestLabel > 0) {
            const keep = new Uint8Array(total);
            for (let i = 0; i < total; i++) {
                if (labels[i] === bestLabel) keep[i] = 1;
            }
            const keepDil = new Uint8Array(total);
            for (let y = 0; y < h; y++) {
                const y0 = Math.max(0, y - 2), y1 = Math.min(h - 1, y + 2);
                for (let x = 0; x < w; x++) {
                    const p = y * w + x;
                    if (keep[p]) { keepDil[p] = 1; continue; }
                    let near = 0;
                    const x0 = Math.max(0, x - 2), x1 = Math.min(w - 1, x + 2);
                    for (let yy = y0; yy <= y1 && !near; yy++) {
                        const row = yy * w;
                        for (let xx = x0; xx <= x1; xx++) {
                            if (keep[row + xx]) { near = 1; break; }
                        }
                    }
                    keepDil[p] = near;
                }
            }

            for (let i = 0; i < total; i++) {
                const off = i * 4;
                if (!keepDil[i]) {
                    d[off + 3] = 0;
                } else {
                    // Limpiar halos suaves muy tenues
                    const a = d[off + 3];
                    if (a < 28) d[off + 3] = 0;
                    else if (a > 235) d[off + 3] = 255;
                    else d[off + 3] = Math.round(((a - 28) / (235 - 28)) * 255);
                }
            }
        }

        ctx.putImageData(imgData, 0, 0);
        return rgbaCanvas;
    }

    // Tier 1: @imgly/background-removal (ISNet neural network - calidad remove.bg)
    async function cargarImglyBgRemoval() {
        if (imglyModulePromise) return imglyModulePromise;
        imglyModulePromise = (async () => {
            const mod = await import('https://esm.sh/@imgly/background-removal@1.5.5');
            if (!mod || typeof mod.removeBackground !== 'function') {
                throw new Error('removeBackground no disponible en módulo ISNet');
            }
            return mod;
        })().catch((err) => {
            imglyModulePromise = null;
            throw err;
        });
        return imglyModulePromise;
    }

    async function segmentarConImgly(imgEl, onProgress) {
        const mod = await cargarImglyBgRemoval();
        const inCanvas = prepararCanvasEntrada(imgEl, 900);
        const blobIn = await new Promise(resolve => inCanvas.toBlob(resolve, 'image/jpeg', 0.94));

        const blobOut = await mod.removeBackground(blobIn, {
            model: 'isnet_quint8',
            output: { format: 'image/png', quality: 1 },
            progress: (key, cur, tot) => {
                if (onProgress && tot > 0) {
                    onProgress(Math.round((cur / tot) * 100), key);
                }
            },
        });

        const url = URL.createObjectURL(blobOut);
        try {
            const imgCut = await cargarImagen(url);
            const out = document.createElement('canvas');
            out.width = imgCut.naturalWidth || imgCut.width;
            out.height = imgCut.naturalHeight || imgCut.height;
            out.getContext('2d').drawImage(imgCut, 0, 0);
            return limpiarMascaraPersona(out);
        } finally {
            URL.revokeObjectURL(url);
        }
    }

    // Tier 2: MediaPipe SelfieSegmentation (corregido lectura de canal alpha/R + limpieza)
    function cargarScriptDinamico(src) {
        return new Promise((resolve, reject) => {
            if (document.querySelector(`script[src="${src}"]`)) { resolve(); return; }
            const s = document.createElement('script');
            s.src = src;
            s.async = true;
            s.crossOrigin = 'anonymous';
            s.onload = () => resolve();
            s.onerror = () => reject(new Error('No se pudo cargar ' + src));
            document.head.appendChild(s);
        });
    }

    async function segmentarConMediaPipe(imgEl) {
        if (!mpSegmenter) {
            if (!mpLoadingPromise) {
                mpLoadingPromise = (async () => {
                    const base = 'https://cdn.jsdelivr.net/npm/@mediapipe/selfie_segmentation';
                    await cargarScriptDinamico(`${base}/selfie_segmentation.js`);
                    if (typeof window.SelfieSegmentation !== 'function') throw new Error('MediaPipe no disponible');
                    const seg = new window.SelfieSegmentation({ locateFile: (f) => `${base}/${f}` });
                    seg.setOptions({ modelSelection: 1, selfieMode: false });
                    seg.onResults((res) => {
                        if (mpCallbackResolve) { const cb = mpCallbackResolve; mpCallbackResolve = null; cb(res); }
                    });
                    if (typeof seg.initialize === 'function') await seg.initialize();
                    mpSegmenter = seg;
                    return seg;
                })().catch((e) => { mpLoadingPromise = null; throw e; });
            }
            await mpLoadingPromise;
        }

        const inCanvas = prepararCanvasEntrada(imgEl, 800);
        const w = inCanvas.width, h = inCanvas.height;

        const results = await new Promise((resolve, reject) => {
            const t = setTimeout(() => { mpCallbackResolve = null; reject(new Error('Timeout MediaPipe')); }, 12000);
            mpCallbackResolve = (res) => { clearTimeout(t); resolve(res); };
            mpSegmenter.send({ image: inCanvas }).catch((e) => { clearTimeout(t); mpCallbackResolve = null; reject(e); });
        });

        const maskCanvas = document.createElement('canvas');
        maskCanvas.width = w;
        maskCanvas.height = h;
        const mctx = maskCanvas.getContext('2d', { willReadFrequently: true });
        mctx.drawImage(results.segmentationMask, 0, 0, w, h);
        const mData = mctx.getImageData(0, 0, w, h).data;

        // Detectar si MediaPipe escribió la máscara en el canal Alpha o en R
        let minA = 255, maxA = 0, minR = 255, maxR = 0;
        for (let i = 0; i < mData.length; i += 40) {
            if (mData[i + 3] < minA) minA = mData[i + 3];
            if (mData[i + 3] > maxA) maxA = mData[i + 3];
            if (mData[i] < minR) minR = mData[i];
            if (mData[i] > maxR) maxR = mData[i];
        }
        const usarAlpha = (maxA - minA) > (maxR - minR);

        const out = document.createElement('canvas');
        out.width = w;
        out.height = h;
        const octx = out.getContext('2d', { willReadFrequently: true });
        octx.drawImage(inCanvas, 0, 0);
        const oImg = octx.getImageData(0, 0, w, h);
        const d = oImg.data;

        for (let i = 0; i < d.length; i += 4) {
            const p = (usarAlpha ? mData[i + 3] : mData[i]) / 255;
            let a;
            if (p <= 0.42) a = 0;
            else if (p >= 0.78) a = 255;
            else {
                const t = (p - 0.42) / 0.36;
                a = Math.round(t * t * (3 - 2 * t) * 255);
            }
            d[i + 3] = a;
        }
        octx.putImageData(oImg, 0, 0);
        return limpiarMascaraPersona(out);
    }

    // Tier 3: Respaldo servidor (/api/fotocheck/quitar-fondo rgba=true)
    async function segmentarEnServidor(imgEl) {
        const c = prepararCanvasEntrada(imgEl, 900);
        const resp = await fetch('/api/fotocheck/quitar-fondo', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ imagen_base64: c.toDataURL('image/jpeg', 0.92), rgba: true }),
        });
        const json = await resp.json();
        if (!resp.ok || !json.success || !json.imagen_base64) {
            throw new Error(json.error || 'Error en servidor al quitar fondo.');
        }
        const imgOut = await cargarImagen(json.imagen_base64);
        const out = document.createElement('canvas');
        out.width = imgOut.naturalWidth || imgOut.width;
        out.height = imgOut.naturalHeight || imgOut.height;
        out.getContext('2d').drawImage(imgOut, 0, 0);
        return limpiarMascaraPersona(out);
    }

    async function extraerPersonaRGBA(imgEl, onStatus) {
        // 1. Intentar ISNet (@imgly/background-removal) - calidad estudio
        try {
            if (onStatus) onStatus('Eliminando fondo con IA de estudio...');
            const cut = await segmentarConImgly(imgEl, (pct, key) => {
                if (onStatus && key && key.includes('fetch')) {
                    onStatus(`Cargando modelo IA de borrado de fondo (${pct}%)...`);
                } else if (onStatus) {
                    onStatus('Limpiando fondo a blanco puro...');
                }
            });
            return { cutout: cut, metodo: 'isnet_estudio' };
        } catch (errImgly) {
            console.warn('[Fotocheck] ISNet no disponible, probando MediaPipe limpio:', errImgly);
        }

        // 2. Fallback: MediaPipe corregido + componente conexo mayor
        try {
            if (onStatus) onStatus('Eliminando fondo (motor rápido)...');
            const cut = await segmentarConMediaPipe(imgEl);
            return { cutout: cut, metodo: 'mediapipe_limpio' };
        } catch (errMp) {
            console.warn('[Fotocheck] MediaPipe no disponible, usando servidor:', errMp);
        }

        // 3. Fallback offline: Servidor Python (rembg / OpenCV)
        if (onStatus) onStatus('Procesando fondo en el servidor...');
        const cut = await segmentarEnServidor(imgEl);
        return { cutout: cut, metodo: 'servidor' };
    }

    // =========================================================================
    // 3. ANALIZADOR AUTOMÁTICO DE ROSTRO / CUELLO (PIEL YCbCr + SILUETA)
    // =========================================================================
    function analizarGeometriaRetrato(cutoutCanvas) {
        const w = cutoutCanvas.width;
        const h = cutoutCanvas.height;
        const d = cutoutCanvas.getContext('2d', { willReadFrequently: true }).getImageData(0, 0, w, h).data;

        // 1. Parte superior de la cabeza (cabello)
        let headTopY = -1;
        const minHeadRow = Math.max(8, Math.round(w * 0.05));
        for (let y = 0; y < h && headTopY === -1; y++) {
            let cnt = 0;
            const rowOff = y * w * 4;
            for (let x = 0; x < w; x++) {
                if (d[rowOff + x * 4 + 3] >= 128) cnt++;
            }
            if (cnt >= minHeadRow) headTopY = y;
        }
        if (headTopY < 0) headTopY = Math.round(h * 0.08);

        // 2. Detección de rostro y cuello mediante píxeles de piel (YCbCr, inmune a polos/hombros)
        const maxScanY = Math.min(h, Math.round(h * 0.74));
        const skinCntRow = new Int32Array(h);
        const skinMinX = new Int32Array(h).fill(w);
        const skinMaxX = new Int32Array(h).fill(-1);

        for (let y = headTopY; y < maxScanY; y++) {
            let mn = w, mx = -1, c = 0;
            const rowOff = y * w * 4;
            for (let x = 0; x < w; x++) {
                const off = rowOff + x * 4;
                if (d[off + 3] < 160) continue;
                const r = d[off], g = d[off + 1], b = d[off + 2];
                const cb = 128 - 0.168736 * r - 0.331264 * g + 0.5 * b;
                const cr = 128 + 0.5 * r - 0.418688 * g - 0.081312 * b;
                if (cr >= 133 && cr <= 176 && cb >= 77 && cb <= 129 && r > 55) {
                    if (x < mn) mn = x;
                    if (x > mx) mx = x;
                    c++;
                }
            }
            skinCntRow[y] = c;
            skinMinX[y] = mn;
            skinMaxX[y] = mx;
        }

        const minRowSkin = Math.max(8, Math.round(w * 0.045));
        let faceSkinTop = -1;
        let peakSkinY = Math.min(h - 1, headTopY + Math.round(h * 0.22));
        let faceSkinMaxW = 0;

        for (let y = headTopY; y < maxScanY; y++) {
            if (skinCntRow[y] >= minRowSkin) {
                if (faceSkinTop === -1) faceSkinTop = y;
                const sw = skinMaxX[y] - skinMinX[y] + 1;
                if (sw > faceSkinMaxW) {
                    faceSkinMaxW = sw;
                    peakSkinY = y;
                }
            }
        }

        // Caminar hacia abajo desde peakSkinY siguiendo la piel hasta el borde exacto del cuello/cuello del polo
        let faceSkinBottom = peakSkinY;
        if (faceSkinMaxW > 12) {
            let gapRows = 0;
            const neckMinSkin = Math.max(6, Math.round(faceSkinMaxW * 0.22));
            for (let y = peakSkinY; y < maxScanY; y++) {
                if (skinCntRow[y] >= neckMinSkin) {
                    faceSkinBottom = y;
                    gapRows = 0;
                } else {
                    gapRows++;
                    if (gapRows >= 6) break;
                }
            }
        } else {
            // Respaldo si la imagen está muy oscura o en blanco y negro
            faceSkinTop = Math.min(h - 1, headTopY + Math.round(h * 0.10));
            faceSkinMaxW = w * 0.34;
            peakSkinY = Math.min(h - 1, headTopY + Math.round(h * 0.24));
            faceSkinBottom = Math.min(h - 1, headTopY + Math.round(h * 0.46));
        }

        // Centro horizontal exacto del rostro
        let fcxSum = 0, fcxCnt = 0;
        for (let y = Math.max(headTopY, faceSkinTop); y <= faceSkinBottom; y++) {
            if (skinCntRow[y] >= minRowSkin) {
                fcxSum += (skinMinX[y] + skinMaxX[y]) * 0.5 * skinCntRow[y];
                fcxCnt += skinCntRow[y];
            }
        }
        const faceCX = fcxCnt > 0 ? (fcxSum / fcxCnt) : (w * 0.5);

        // Ancho real de cabeza (oreja a oreja + cabello) a la altura de peakSkinY
        let hMin = w, hMax = -1;
        const peakOff = Math.min(h - 1, peakSkinY) * w * 4;
        for (let x = 0; x < w; x++) {
            if (d[peakOff + x * 4 + 3] >= 128) {
                if (x < hMin) hMin = x;
                if (x > hMax) hMax = x;
            }
        }
        const headW = (hMax > hMin)
            ? Math.max(faceSkinMaxW * 1.05, Math.min(faceSkinMaxW * 1.38, hMax - hMin + 1))
            : (faceSkinMaxW * 1.14);

        // Evitar que objetos detrás de la cabeza (ej. ventilador/cuadro) desplacen headTopY demasiado arriba
        const headTopSeguro = Math.max(headTopY, faceSkinTop - Math.round(headW * 0.56));

        // Base del cuello anclada a la piel real del rostro (inmune a objetos encima de la cabeza)
        const minNeckB = faceSkinTop + headW * 0.96;
        const maxNeckB = faceSkinTop + headW * 1.52;
        const neckBottomY = Math.max(minNeckB, Math.min(maxNeckB, faceSkinBottom));

        return { faceCX, headTopY: headTopSeguro, headW, peakSkinY, neckBottomY };
    }

    /**
     * Genera el retrato final de carnet (480 × 537 px) sobre fondo blanco puro #FFFFFF,
     * combinando opcionalmente:
     *   - Recorte limpio de la persona (fondo blanco)
     *   - Traje formal fotorealista (terno/blazer) ajustado automáticamente al cuello y hombros
     */
    function componerRetratoFinal(opts) {
        const out = document.createElement('canvas');
        out.width = PORTRAIT_W;
        out.height = PORTRAIT_H;
        const ctx = out.getContext('2d');

        // Fondo blanco puro garantizado
        ctx.fillStyle = '#FFFFFF';
        ctx.fillRect(0, 0, PORTRAIT_W, PORTRAIT_H);

        const zoom = opts.zoom || 1.0;
        const offX = (opts.offsetX || 0) * (PORTRAIT_W / PHOTO_BOX.w);
        const offY = (opts.offsetY || 0) * (PORTRAIT_H / PHOTO_BOX.h);

        const usarTraje = opts.traje && opts.traje !== 'ninguno' && assets.trajes[opts.traje] && opts.cutout;

        if (!usarTraje) {
            const src = (opts.quitarFondo && opts.cutout) ? opts.cutout : opts.originalImg;
            if (!src) return out;
            const iw = src.naturalWidth || src.width;
            const ih = src.naturalHeight || src.height;
            const baseScale = Math.max(PORTRAIT_W / iw, PORTRAIT_H / ih);
            const dw = iw * baseScale * zoom;
            const dh = ih * baseScale * zoom;
            const dx = (PORTRAIT_W - dw) / 2 + offX;
            const dy = (PORTRAIT_H - dh) * 0.30 + offY;
            ctx.drawImage(src, dx, dy, dw, dh);
            return out;
        }

        // === MODO ROPA FORMAL AUTOMÁTICA (Alineación precisa probada sobre retrato real) ===
        const cutout = opts.cutout;
        const geo = opts.geometria || analizarGeometriaRetrato(cutout);
        const tCfg = TRAJES_CFG[opts.traje];
        const tImg = assets.trajes[opts.traje];

        // 1. Escala ideal de foto carnet: ancho de cabeza ~37% del ancho del marco
        const targetHeadW = PORTRAIT_W * 0.37 * zoom;
        const scale = targetHeadW / Math.max(20, geo.headW);

        const destCenterX = PORTRAIT_W * 0.5 + offX;
        const destHeadTopY = PORTRAIT_H * 0.095 + offY;

        const imgDrawX = destCenterX - geo.faceCX * scale;
        const imgDrawY = destHeadTopY - geo.headTopY * scale;
        const imgDrawW = cutout.width * scale;
        const imgDrawH = cutout.height * scale;

        const destNeckBottomY = imgDrawY + geo.neckBottomY * scale;
        const destPeakSkinY = imgDrawY + geo.peakSkinY * scale;

        // 2. Tamaño y posición del traje formal alineado automáticamente al cuello
        const trajeEscala = opts.trajeEscala || 1.0;
        const trajeOffY = opts.trajeOffsetY || 0;
        const suitRatio = tCfg.isWoman ? 2.74 : 2.86;
        const suitDrawW = targetHeadW * suitRatio * trajeEscala;
        const suitDrawH = suitDrawW * (tImg.naturalHeight / tImg.naturalWidth);

        const anchorFracY = tCfg.isWoman ? (tCfg.collarTopFrac + 0.025) : (tCfg.knotFrac - 0.02);
        const suitDrawX = destCenterX - suitDrawW * 0.5;
        const suitDrawY = (destNeckBottomY + targetHeadW * 0.05 + trajeOffY) - suitDrawH * anchorFracY;

        const collarTopDestY = suitDrawY + suitDrawH * tCfg.collarTopFrac;
        const knotDestY = suitDrawY + suitDrawH * tCfg.knotFrac;
        const collarHalfDestW = suitDrawW * tCfg.collarHalfWFrac * 1.02;

        // 3. Recorte suave de cabeza + cuello: sigue dinámicamente la altura del traje
        const earCutY = Math.min(destPeakSkinY + targetHeadW * 0.14, collarTopDestY - targetHeadW * 0.10);
        const cheekHalfW = tCfg.isWoman ? (targetHeadW * 0.62) : (targetHeadW * 0.48);

        ctx.save();
        ctx.beginPath();
        ctx.moveTo(0, 0);
        ctx.lineTo(PORTRAIT_W, 0);
        ctx.lineTo(PORTRAIT_W, earCutY);
        ctx.lineTo(destCenterX + cheekHalfW, earCutY + targetHeadW * 0.08);
        ctx.lineTo(destCenterX + collarHalfDestW * 0.90, collarTopDestY + 8);
        ctx.lineTo(destCenterX + collarHalfDestW * 0.54, knotDestY + 12);
        ctx.lineTo(destCenterX - collarHalfDestW * 0.54, knotDestY + 12);
        ctx.lineTo(destCenterX - collarHalfDestW * 0.90, collarTopDestY + 8);
        ctx.lineTo(destCenterX - cheekHalfW, earCutY + targetHeadW * 0.08);
        ctx.lineTo(0, earCutY);
        ctx.closePath();
        ctx.clip();

        ctx.drawImage(cutout, imgDrawX, imgDrawY, imgDrawW, imgDrawH);
        ctx.restore();

        // 4. Dibujar el traje formal fotorealista encima (cuello blanco + corbata + saco)
        ctx.drawImage(tImg, suitDrawX, suitDrawY, suitDrawW, suitDrawH);

        return out;
    }

    // =========================================================================
    // 4. RENDERIZADOR DE ALTA RESOLUCIÓN (638 × 1004 px = 5.4 × 8.5 cm @ 300 DPI)
    // =========================================================================
    function trazarRectRedondeado(ctx, x, y, w, h, r) {
        const rad = Math.min(r, w / 2, h / 2);
        ctx.beginPath();
        ctx.moveTo(x + rad, y);
        ctx.lineTo(x + w - rad, y);
        ctx.quadraticCurveTo(x + w, y, x + w, y + rad);
        ctx.lineTo(x + w, y + h - rad);
        ctx.quadraticCurveTo(x + w, y + h, x + w - rad, y + h);
        ctx.lineTo(x + rad, y + h);
        ctx.quadraticCurveTo(x, y + h, x, y + h - rad);
        ctx.lineTo(x, y + rad);
        ctx.quadraticCurveTo(x, y, x + rad, y);
        ctx.closePath();
    }

    function ajustarFuente(ctx, texto, peso, sizeInicial, sizeMin, maxWidth, familia) {
        const fam = familia || '"Poppins", "Segoe UI", Arial, sans-serif';
        let sz = sizeInicial;
        while (sz > sizeMin) {
            ctx.font = `${peso} ${sz}px ${fam}`;
            if (ctx.measureText(texto).width <= maxWidth) return sz;
            sz -= 1.5;
        }
        ctx.font = `${peso} ${sizeMin}px ${fam}`;
        return sizeMin;
    }

    function dividirDosLineas(ctx, texto, maxWidth) {
        const palabras = String(texto || '').trim().split(/\s+/).filter(Boolean);
        if (palabras.length <= 1) return [texto];
        if (ctx.measureText(texto).width <= maxWidth) return [texto];
        let mejor = [texto], mejorDiff = Infinity;
        for (let i = 1; i < palabras.length; i++) {
            const a = palabras.slice(0, i).join(' ');
            const b = palabras.slice(i).join(' ');
            const wa = ctx.measureText(a).width;
            const wb = ctx.measureText(b).width;
            const diff = Math.abs(wa - wb) + (Math.max(wa, wb) > maxWidth ? 2000 : 0);
            if (diff < mejorDiff) { mejorDiff = diff; mejor = [a, b]; }
        }
        return mejor;
    }

    function dibujarAnverso(canvas, cfg) {
        canvas.width = CARD_W;
        canvas.height = CARD_H;
        const ctx = canvas.getContext('2d');
        ctx.clearRect(0, 0, CARD_W, CARD_H);

        ctx.save();
        trazarRectRedondeado(ctx, 2, 2, CARD_W - 4, CARD_H - 4, 28);
        ctx.fillStyle = '#FFFFFF';
        ctx.fill();
        ctx.clip();

        // Gota corporativa
        if (assets.gota) {
            const gH = 148;
            const gW = Math.round(gH * (assets.gota.naturalWidth / assets.gota.naturalHeight));
            ctx.drawImage(assets.gota, Math.round((CARD_W - gW) / 2), 40, gW, gH);
        }

        // Cabecera texto corporativo
        ctx.textAlign = 'center';
        ctx.textBaseline = 'middle';

        ctx.fillStyle = '#183457';
        ajustarFuente(ctx, 'CONSORCIO ECMAN - RADIAN', '700', 36, 28, CARD_W - 60);
        ctx.fillText('CONSORCIO ECMAN - RADIAN', CARD_W / 2, 224);

        ctx.fillStyle = '#1e293b';
        ajustarFuente(ctx, 'EMPRESA COLABORADORA DE SEDALIB S.A.', '500', 20.5, 16, CARD_W - 56);
        ctx.fillText('EMPRESA COLABORADORA DE SEDALIB S.A.', CARD_W / 2, 262);

        const contratoTxt = (cfg.contrato || CONTRATO_DEFAULT).trim().toUpperCase();
        ctx.fillStyle = '#1e293b';
        ajustarFuente(ctx, contratoTxt, '600', 24.5, 18, CARD_W - 70);
        ctx.fillText(contratoTxt, CARD_W / 2, 298);

        // Marco de fotografía
        const { x: px, y: py, w: pw, h: ph, r: pr } = PHOTO_BOX;
        ctx.save();
        trazarRectRedondeado(ctx, px, py, pw, ph, pr);
        ctx.fillStyle = '#FFFFFF';
        ctx.fill();
        ctx.clip();

        if (cfg.portraitCanvas) {
            ctx.drawImage(cfg.portraitCanvas, px, py, pw, ph);
        } else {
            ctx.fillStyle = '#f8fafc';
            ctx.fillRect(px, py, pw, ph);
            ctx.fillStyle = '#cbd5e1';
            ctx.beginPath();
            ctx.arc(px + pw / 2, py + ph * 0.38, 52, 0, Math.PI * 2);
            ctx.fill();
            ctx.beginPath();
            ctx.ellipse(px + pw / 2, py + ph * 0.86, 108, 78, 0, Math.PI, Math.PI * 2);
            ctx.fill();
            ctx.fillStyle = '#64748b';
            ctx.font = '600 21px "Poppins", Arial, sans-serif';
            ctx.fillText('ADJUNTAR FOTO', px + pw / 2, py + ph - 34);
        }
        ctx.restore();

        trazarRectRedondeado(ctx, px, py, pw, ph, pr);
        ctx.strokeStyle = '#3f5f8f';
        ctx.lineWidth = 5;
        ctx.stroke();

        // Franja inferior celeste con chevrones
        const banY = 716;
        const banH = CARD_H - banY;
        ctx.save();
        ctx.beginPath();
        ctx.rect(0, banY, CARD_W, banH);
        ctx.clip();

        ctx.fillStyle = '#9ac7e6';
        ctx.fillRect(0, banY, CARD_W, banH);

        ctx.fillStyle = '#5c9cd1';
        ctx.beginPath();
        ctx.moveTo(0, banY);
        ctx.lineTo(148, banY + 130);
        ctx.lineTo(0, banY + 260);
        ctx.closePath();
        ctx.fill();

        ctx.fillStyle = '#89bce2';
        ctx.beginPath();
        ctx.moveTo(0, banY + 46);
        ctx.lineTo(94, banY + 130);
        ctx.lineTo(0, banY + 214);
        ctx.closePath();
        ctx.fill();

        ctx.fillStyle = '#4e90c9';
        ctx.beginPath();
        ctx.moveTo(0, banY + 124);
        ctx.lineTo(54, banY + 174);
        ctx.lineTo(0, banY + 224);
        ctx.closePath();
        ctx.fill();

        const maxTxtW = CARD_W - 60;
        const l1 = (cfg.linea1 || '').trim().toUpperCase();
        const l2 = (cfg.linea2 || '').trim().toUpperCase();
        ctx.fillStyle = '#152f4e';

        if (l1 && l2) {
            ajustarFuente(ctx, l1, '700', 40, 24, maxTxtW);
            ctx.fillText(l1, CARD_W / 2, banY + 43);
            ajustarFuente(ctx, l2, '700', 40, 24, maxTxtW);
            ctx.fillText(l2, CARD_W / 2, banY + 89);
        } else {
            const solo = l1 || l2 || 'COLABORADOR';
            ajustarFuente(ctx, solo, '700', 42, 24, maxTxtW);
            ctx.fillText(solo, CARD_W / 2, banY + 66);
        }

        ctx.fillStyle = '#FFFFFF';
        ctx.fillRect(34, banY + 114, CARD_W - 68, 6);

        const cargoTxt = (cfg.cargo || 'OPERARIO').trim().toUpperCase();
        ctx.fillStyle = '#19395d';
        ctx.font = '700 32px "Poppins", "Segoe UI", Arial, sans-serif';
        if (ctx.measureText(cargoTxt).width <= maxTxtW) {
            ctx.fillText(cargoTxt, CARD_W / 2, banY + 166);
        } else {
            const szTry = ajustarFuente(ctx, cargoTxt, '700', 31, 24, maxTxtW);
            if (ctx.measureText(cargoTxt).width <= maxTxtW) {
                ctx.fillText(cargoTxt, CARD_W / 2, banY + 166);
            } else {
                ctx.font = '700 24px "Poppins", "Segoe UI", Arial, sans-serif';
                const lineasCargo = dividirDosLineas(ctx, cargoTxt, maxTxtW);
                if (lineasCargo.length === 2) {
                    ajustarFuente(ctx, lineasCargo[0], '700', 24, 18, maxTxtW);
                    ctx.fillText(lineasCargo[0], CARD_W / 2, banY + 150);
                    ajustarFuente(ctx, lineasCargo[1], '700', 24, 18, maxTxtW);
                    ctx.fillText(lineasCargo[1], CARD_W / 2, banY + 180);
                } else {
                    ajustarFuente(ctx, cargoTxt, '700', szTry, 18, maxTxtW);
                    ctx.fillText(cargoTxt, CARD_W / 2, banY + 166);
                }
            }
        }

        const dniTxt = `DNI: ${(cfg.dni || '--------').trim()}`;
        ctx.fillStyle = '#152f4e';
        ajustarFuente(ctx, dniTxt, '700', 34, 24, maxTxtW);
        ctx.fillText(dniTxt, CARD_W / 2, banY + 236);

        ctx.restore();
        ctx.restore();

        if (cfg.bordeCorte !== false) {
            trazarRectRedondeado(ctx, 2, 2, CARD_W - 4, CARD_H - 4, 28);
            ctx.strokeStyle = '#94a3b8';
            ctx.lineWidth = 2.5;
            ctx.stroke();
        }
    }

    function dibujarReverso(canvas, cfg) {
        canvas.width = CARD_W;
        canvas.height = CARD_H;
        const ctx = canvas.getContext('2d');
        ctx.clearRect(0, 0, CARD_W, CARD_H);

        ctx.save();
        trazarRectRedondeado(ctx, 2, 2, CARD_W - 4, CARD_H - 4, 28);
        ctx.fillStyle = '#FFFFFF';
        ctx.fill();
        ctx.clip();

        // Cabecera azul
        const topY = 48, topH = 248;
        ctx.save();
        ctx.beginPath();
        ctx.rect(0, topY, CARD_W, topH);
        ctx.clip();

        const grad = ctx.createLinearGradient(0, topY, CARD_W, topY + topH);
        grad.addColorStop(0, '#1c6fb6');
        grad.addColorStop(0.55, '#2b84ca');
        grad.addColorStop(1, '#3997d7');
        ctx.fillStyle = grad;
        ctx.fillRect(0, topY, CARD_W, topH);

        ctx.fillStyle = 'rgba(13, 74, 138, 0.42)';
        ctx.beginPath();
        ctx.moveTo(0, topY - 10);
        ctx.lineTo(175, topY + topH / 2);
        ctx.lineTo(0, topY + topH + 10);
        ctx.closePath();
        ctx.fill();

        ctx.fillStyle = 'rgba(34, 121, 193, 0.55)';
        ctx.beginPath();
        ctx.moveTo(0, topY + 38);
        ctx.lineTo(108, topY + topH / 2);
        ctx.lineTo(0, topY + topH - 38);
        ctx.closePath();
        ctx.fill();

        if (assets.gota) {
            const gH = 148;
            const gW = Math.round(gH * (assets.gota.naturalWidth / assets.gota.naturalHeight));
            ctx.drawImage(assets.gota, Math.round((CARD_W - gW) / 2), topY + 18, gW, gH);
        }

        ctx.textAlign = 'center';
        ctx.textBaseline = 'middle';
        ctx.fillStyle = '#153257';
        ajustarFuente(ctx, 'CONSORCIO ECMAN - RADIAN', '700', 35, 28, CARD_W - 60);
        ctx.fillText('CONSORCIO ECMAN - RADIAN', CARD_W / 2, topY + 208);
        ctx.restore();

        // Sello y firma
        if (assets.sello) {
            const maxW = 474, maxH = 236;
            const ratio = assets.sello.naturalWidth / assets.sello.naturalHeight;
            let sw = maxW, sh = Math.round(sw / ratio);
            if (sh > maxH) { sh = maxH; sw = Math.round(sh * ratio); }
            ctx.drawImage(assets.sello, Math.round((CARD_W - sw) / 2), 456, sw, sh);
        }

        // Sedes
        ctx.fillStyle = '#1e293b';
        ctx.textBaseline = 'middle';
        function lineaSubrayada(prefijo, resto, yPos, fontSize) {
            const fam = '"Poppins", "Segoe UI", Arial, sans-serif';
            ctx.font = `600 ${fontSize}px ${fam}`;
            const wPre = ctx.measureText(prefijo).width;
            ctx.font = `500 ${fontSize}px ${fam}`;
            const wRes = ctx.measureText(resto).width;
            const startX = (CARD_W - (wPre + wRes)) / 2;

            ctx.textAlign = 'left';
            ctx.font = `600 ${fontSize}px ${fam}`;
            ctx.fillText(prefijo, startX, yPos);
            ctx.fillRect(startX, yPos + fontSize * 0.56, wPre - 3, 1.8);

            ctx.font = `500 ${fontSize}px ${fam}`;
            ctx.fillText(resto, startX + wPre, yPos);
        }
        lineaSubrayada('SEDE PRINCIPAL:', ' Calle Nicaragua Nº 208 - 218 - 220 - Trujillo', 882, 18.5);
        lineaSubrayada('SEDE NORTE:', ' Urb. Pedro Merino', 926, 19.5);
        ctx.textAlign = 'center';
        ctx.font = '500 19.5px "Poppins", "Segoe UI", Arial, sans-serif';
        ctx.fillText('Prolongación Manco Capac S/N - Chepen', CARD_W / 2, 956);

        ctx.restore();

        if (cfg.bordeCorte !== false) {
            trazarRectRedondeado(ctx, 2, 2, CARD_W - 4, CARD_H - 4, 28);
            ctx.strokeStyle = '#94a3b8';
            ctx.lineWidth = 2.5;
            ctx.stroke();
        }
    }

    // =========================================================================
    // 5. PDF EXACTO (54 × 85 mm CR80 y HOJA A4)
    // =========================================================================
    function obtenerJsPDF() {
        if (window.jspdf && window.jspdf.jsPDF) return window.jspdf.jsPDF;
        if (window.jsPDF) return window.jsPDF;
        throw new Error('La librería jsPDF no está disponible.');
    }

    function dibujarMarcasCorte(doc, x, y, w, h) {
        const len = 3.2, gap = 1.2;
        doc.setDrawColor(148, 163, 184);
        doc.setLineWidth(0.2);
        doc.line(x - gap - len, y, x - gap, y); doc.line(x, y - gap - len, x, y - gap);
        doc.line(x + w + gap, y, x + w + gap + len, y); doc.line(x + w, y - gap - len, x + w, y - gap);
        doc.line(x - gap - len, y + h, x - gap, y + h); doc.line(x, y + h + gap, x, y + h + gap + len);
        doc.line(x + w + gap, y + h, x + w + gap + len, y + h); doc.line(x + w, y + h + gap, x + w, y + h + gap + len);
    }

    function generarPdfA4Pares(pares, nombreArchivo) {
        const JsPDF = obtenerJsPDF();
        const doc = new JsPDF({ orientation: 'portrait', unit: 'mm', format: 'a4' });
        const gapX = 6, startX = (210 - (CARD_MM_W * 2 + gapX)) / 2;
        const startY = 16, stepY = CARD_MM_H + 8, porPagina = 3;

        pares.forEach((par, idx) => {
            if (idx > 0 && idx % porPagina === 0) doc.addPage('a4', 'portrait');
            const fila = idx % porPagina;
            if (fila === 0) {
                doc.setFont('helvetica', 'normal');
                doc.setFontSize(7.5);
                doc.setTextColor(100, 116, 139);
                doc.text(
                    'CONSORCIO ECMAN - RADIAN · Fotocheck 5.4 × 8.5 cm (Escala 100% — Imprimir en tamaño real sin ajustar)',
                    105, 9, { align: 'center' }
                );
            }
            const y = startY + fila * stepY;
            doc.addImage(par.anversoCanvas.toDataURL('image/png'), 'PNG', startX, y, CARD_MM_W, CARD_MM_H, undefined, 'FAST');
            doc.addImage(par.reversoCanvas.toDataURL('image/png'), 'PNG', startX + CARD_MM_W + gapX, y, CARD_MM_W, CARD_MM_H, undefined, 'FAST');
            dibujarMarcasCorte(doc, startX, y, CARD_MM_W, CARD_MM_H);
            dibujarMarcasCorte(doc, startX + CARD_MM_W + gapX, y, CARD_MM_W, CARD_MM_H);
            if (par.etiqueta) {
                doc.setFontSize(6.5);
                doc.setTextColor(148, 163, 184);
                doc.text(par.etiqueta, 105, y + CARD_MM_H + 4.2, { align: 'center' });
            }
        });
        doc.save(nombreArchivo);
    }

    function generarPdfTarjetaCR80(pares, nombreArchivo) {
        const JsPDF = obtenerJsPDF();
        const doc = new JsPDF({ orientation: 'portrait', unit: 'mm', format: [CARD_MM_W, CARD_MM_H] });
        pares.forEach((par, idx) => {
            if (idx > 0) doc.addPage([CARD_MM_W, CARD_MM_H], 'portrait');
            doc.addImage(par.anversoCanvas.toDataURL('image/png'), 'PNG', 0, 0, CARD_MM_W, CARD_MM_H, undefined, 'FAST');
            doc.addPage([CARD_MM_W, CARD_MM_H], 'portrait');
            doc.addImage(par.reversoCanvas.toDataURL('image/png'), 'PNG', 0, 0, CARD_MM_W, CARD_MM_H, undefined, 'FAST');
        });
        doc.save(nombreArchivo);
    }

    // =========================================================================
    // 6. CONTROLADOR DEL MODAL INDIVIDUAL (#modal-fotocheck)
    // =========================================================================
    function mostrarEstadoFondo(tipo, texto) {
        const box = el('fc-bg-status');
        if (!box) return;
        if (!tipo) { box.className = 'fc-bg-status'; box.innerHTML = ''; return; }
        const ico = tipo === 'cargando'
            ? '<i class="fas fa-spinner fa-spin"></i>'
            : tipo === 'exito'
                ? '<i class="fas fa-wand-magic-sparkles"></i>'
                : '<i class="fas fa-triangle-exclamation"></i>';
        box.className = `fc-bg-status visible ${tipo}`;
        box.innerHTML = `${ico}<span>${texto}</span>`;
    }

    function sincronizarResumenDatos() {
        const nombreCompleto = `${state.linea1} ${state.linea2}`.trim() || 'Sin nombre';
        if (el('fc-head-sub')) el('fc-head-sub').textContent = `${nombreCompleto} · DNI ${state.dni || '-'}`;
        if (el('fc-auto-nombre')) el('fc-auto-nombre').textContent = nombreCompleto;
        if (el('fc-auto-cargo')) el('fc-auto-cargo').textContent = state.cargo || 'SIN CARGO';
        if (el('fc-auto-dni')) el('fc-auto-dni').textContent = state.dni || '-';
        if (el('fc-auto-contrato')) el('fc-auto-contrato').textContent = state.contrato || CONTRATO_DEFAULT;

        if (el('fc-in-linea1')) el('fc-in-linea1').value = state.linea1;
        if (el('fc-in-linea2')) el('fc-in-linea2').value = state.linea2;
        if (el('fc-in-cargo')) el('fc-in-cargo').value = state.cargo;
        if (el('fc-in-dni')) el('fc-in-dni').value = state.dni;
        if (el('fc-in-contrato')) el('fc-in-contrato').value = state.contrato;
    }

    function sincronizarPillsTraje() {
        document.querySelectorAll('#fc-traje-pills .fc-traje-pill').forEach(btn => {
            btn.classList.toggle('activo', btn.dataset.traje === state.traje);
        });
        const conTraje = state.traje !== 'ninguno';
        if (el('fc-traje-pos-row')) el('fc-traje-pos-row').style.display = conTraje ? 'grid' : 'none';
        if (el('fc-traje-escala-row')) el('fc-traje-escala-row').style.display = conTraje ? 'grid' : 'none';
        if (el('fc-traje-auto-hint')) {
            el('fc-traje-auto-hint').textContent = conTraje
                ? `${TRAJES_CFG[state.traje]?.label || 'Formal'} + fondo blanco`
                : 'Sin cambio de vestimenta';
        }
    }

    function actualizarBadgeFoto() {
        const badge = el('fc-estado-foto');
        const btnGuardar = el('fc-btn-guardar-foto');
        const hint = el('fc-drag-hint');
        const tiene = Boolean(state.fotoOriginalImg);
        if (badge) {
            if (tiene) {
                badge.className = 'fc-estado-foto ok';
                badge.textContent = state.fotoNuevaSinGuardar ? 'Foto lista (sin guardar)' : 'Foto cargada';
            } else {
                badge.className = 'fc-estado-foto warn';
                badge.textContent = 'Sin foto de perfil';
            }
        }
        if (hint) hint.style.display = tiene ? 'flex' : 'none';
        if (btnGuardar) btnGuardar.style.display = tiene ? 'inline-flex' : 'none';
    }

    function construirRetratoActual() {
        if (!state.fotoOriginalImg) return null;
        return componerRetratoFinal({
            originalImg: state.fotoOriginalImg,
            cutout: state.cutoutRgbaCanvas,
            geometria: state.geometria,
            quitarFondo: state.quitarFondo,
            traje: state.traje,
            trajeOffsetY: state.trajeOffsetY,
            trajeEscala: state.trajeEscala,
            zoom: state.zoom,
            offsetX: state.offsetX,
            offsetY: state.offsetY,
        });
    }

    function redibujarVistaPrevia() {
        const cFront = el('fc-canvas-anverso');
        const cBack = el('fc-canvas-reverso');
        if (!cFront || !cBack) return;

        const portrait = construirRetratoActual();
        const cfg = {
            linea1: state.linea1,
            linea2: state.linea2,
            cargo: state.cargo,
            dni: state.dni,
            contrato: state.contrato,
            bordeCorte: state.bordeCorte,
            portraitCanvas: portrait,
        };
        dibujarAnverso(cFront, cfg);
        dibujarReverso(cBack, cfg);
    }

    async function aplicarFotoImagen(imgEl, esNueva) {
        state.fotoOriginalImg = imgEl;
        state.cutoutRgbaCanvas = null;
        state.geometria = null;
        state.zoom = 1.0;
        state.offsetX = 0;
        state.offsetY = 0;
        state.trajeOffsetY = 0;
        state.trajeEscala = 1.0;
        state.fotoNuevaSinGuardar = Boolean(esNueva);

        if (el('fc-zoom')) el('fc-zoom').value = '100';
        if (el('fc-zoom-val')) el('fc-zoom-val').textContent = '100%';
        if (el('fc-traje-y')) el('fc-traje-y').value = '0';
        if (el('fc-traje-y-val')) el('fc-traje-y-val').textContent = '0';
        if (el('fc-traje-escala')) el('fc-traje-escala').value = '100';
        if (el('fc-traje-escala-val')) el('fc-traje-escala-val').textContent = '100%';

        actualizarBadgeFoto();
        redibujarVistaPrevia();

        if (state.quitarFondo || state.traje !== 'ninguno') {
            await ejecutarProcesamientoFoto();
        } else {
            mostrarEstadoFondo(null, '');
        }
    }

    async function ejecutarProcesamientoFoto() {
        if (!state.fotoOriginalImg) return;
        if (state.cutoutRgbaCanvas) {
            redibujarVistaPrevia();
            return;
        }
        mostrarEstadoFondo('cargando', 'Eliminando fondo a blanco puro y ajustando ropa formal...');
        try {
            const res = await extraerPersonaRGBA(state.fotoOriginalImg, (msg) => {
                mostrarEstadoFondo('cargando', msg);
            });
            state.cutoutRgbaCanvas = res.cutout;
            state.geometria = analizarGeometriaRetrato(res.cutout);
            redibujarVistaPrevia();

            const conTraje = state.traje !== 'ninguno';
            const txt = conTraje
                ? 'Fondo blanco puro y ropa formal aplicados automáticamente.'
                : 'Fondo blanco puro aplicado automáticamente.';
            mostrarEstadoFondo('exito', txt);
        } catch (err) {
            console.error('[Fotocheck] Error procesando fondo:', err);
            state.cutoutRgbaCanvas = null;
            redibujarVistaPrevia();
            mostrarEstadoFondo('error', 'No se pudo procesar el fondo automáticamente. Se muestra la foto original.');
        }
    }

    async function guardarFotoEnPerfil(silencioso = false) {
        if (!state.empleadoId || !state.fotoOriginalImg) return false;
        const btn = el('fc-btn-guardar-foto');
        if (btn) {
            btn.disabled = true;
            btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Guardando...';
        }
        try {
            const cFoto = construirRetratoActual();
            const b64 = cFoto.toDataURL('image/png');
            const resp = await fetch(`/api/empleados/${state.empleadoId}/foto`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ imagen_base64: b64 }),
            });
            const data = await resp.json();
            if (!resp.ok || !data.success) throw new Error(data.error || 'Error al guardar la foto');

            state.tieneFotoGuardada = true;
            state.fotoNuevaSinGuardar = false;
            actualizarBadgeFoto();
            mostrarEstadoFondo('exito', 'Foto formal guardada en el perfil del empleado.');

            if (typeof window.geActualizarFotoEmpleado === 'function') {
                window.geActualizarFotoEmpleado(state.empleadoId, data.foto_api_url || data.foto_url);
            }
            return true;
        } catch (err) {
            if (!silencioso) alert('No se pudo guardar la foto en el perfil: ' + err.message);
            return false;
        } finally {
            if (btn) {
                btn.disabled = false;
                btn.innerHTML = '<i class="fas fa-floppy-disk"></i> Guardar en perfil';
            }
        }
    }

    async function abrirModalIndividual(idEmpleado) {
        const modal = el('modal-fotocheck');
        if (!modal) return;

        // Ocultar siempre el panel opcional de edición al abrir
        if (el('fc-edicion-opcional')) el('fc-edicion-opcional').style.display = 'none';

        // Reset estado de foto
        state.empleadoId = idEmpleado;
        state.fotoOriginalImg = null;
        state.cutoutRgbaCanvas = null;
        state.geometria = null;
        state.fotoNuevaSinGuardar = false;
        state.zoom = 1.0;
        state.offsetX = 0;
        state.offsetY = 0;
        state.trajeOffsetY = 0;
        state.trajeEscala = 1.0;

        // 1) Prellenado INSTANTÁNEO (0 ms) desde caché local de Gestión de Empleados
        const cache = typeof window.geObtenerEmpleadoCache === 'function'
            ? window.geObtenerEmpleadoCache(idEmpleado) : null;
        if (cache) {
            const [l1, l2] = dividirNombreLocal(cache.apellidos_nombres);
            state.linea1 = l1;
            state.linea2 = l2;
            state.cargo = (cache.cargo || '').trim().toUpperCase();
            state.dni = (cache.dni || '').trim();
            state.sexo = (cache.sexo || '').trim().toUpperCase();
            state.traje = trajePorDefectoSegunSexo(state.sexo);
            sincronizarResumenDatos();
            sincronizarPillsTraje();
        }

        modal.classList.add('abierto');
        document.body.style.overflow = 'hidden';

        await precargarAssets();
        redibujarVistaPrevia();

        // 2) Carga fresca desde el servidor (foto + datos exactos de BD)
        mostrarEstadoFondo('cargando', 'Cargando datos y foto del colaborador...');
        try {
            const resp = await fetch(`/api/fotocheck/empleado/${idEmpleado}`);
            if (!resp.ok) throw new Error('No se pudo obtener datos del colaborador.');
            const d = await resp.json();

            state.linea1 = d.linea1 || state.linea1;
            state.linea2 = d.linea2 || state.linea2;
            state.cargo = d.cargo || state.cargo;
            state.dni = d.dni || state.dni;
            state.sexo = d.sexo || state.sexo;
            state.tieneFotoGuardada = Boolean(d.tiene_foto);
            state.traje = trajePorDefectoSegunSexo(state.sexo);

            if (el('fc-chk-quitar-fondo')) el('fc-chk-quitar-fondo').checked = state.quitarFondo;
            if (el('fc-chk-borde')) el('fc-chk-borde').checked = state.bordeCorte;

            sincronizarResumenDatos();
            sincronizarPillsTraje();
            actualizarBadgeFoto();
            redibujarVistaPrevia();

            if (d.tiene_foto && d.foto_url) {
                mostrarEstadoFondo('cargando', 'Cargando fotografía de perfil...');
                try {
                    const img = await cargarImagen(d.foto_url);
                    await aplicarFotoImagen(img, false);
                } catch (_) {
                    mostrarEstadoFondo(null, '');
                }
            } else {
                mostrarEstadoFondo(null, '');
            }
        } catch (err) {
            mostrarEstadoFondo('error', err.message);
        }
    }

    function cerrarModalIndividual() {
        const modal = el('modal-fotocheck');
        if (modal) modal.classList.remove('abierto');
        document.body.style.overflow = '';
    }

    async function asegurarFotoGuardadaSiMarcado() {
        const chk = el('fc-chk-guardar-auto');
        if (chk && chk.checked && state.fotoOriginalImg && state.fotoNuevaSinGuardar) {
            await guardarFotoEnPerfil(true);
        }
    }

    // =========================================================================
    // 7. CONTROLADOR DEL MODAL POR LOTE (#modal-fotocheck-lote)
    // =========================================================================
    async function abrirModalLote(ids) {
        if (!Array.isArray(ids) || !ids.length) {
            alert('Selecciona al menos un colaborador usando las casillas de la tabla.');
            return;
        }
        const modal = el('modal-fotocheck-lote');
        if (!modal) return;
        await precargarAssets();

        modal.classList.add('abierto');
        document.body.style.overflow = 'hidden';

        const lista = el('fc-lote-lista');
        if (lista) {
            lista.innerHTML = '<div style="grid-column:1/-1;text-align:center;padding:24px;color:#64748b;"><i class="fas fa-spinner fa-spin"></i> Cargando colaboradores seleccionados...</div>';
        }
        if (el('fc-lote-contrato')) el('fc-lote-contrato').value = state.contrato;
        if (el('fc-lote-quitar-fondo')) el('fc-lote-quitar-fondo').checked = loteState.quitarFondo;
        if (el('fc-lote-traje-auto')) el('fc-lote-traje-auto').checked = loteState.trajeAuto;
        if (el('fc-lote-borde')) el('fc-lote-borde').checked = loteState.bordeCorte;

        try {
            const resp = await fetch('/api/fotocheck/lote', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ ids }),
            });
            const data = await resp.json();
            loteState.items = (data.empleados || []).map(emp => ({
                ...emp,
                imgEl: null,
                cutout: null,
                geometria: null,
                previewCanvas: null,
                procesando: false,
            }));

            if (el('fc-lote-sub')) {
                el('fc-lote-sub').textContent = `${loteState.items.length} colaborador(es) seleccionado(s) · 5.4 × 8.5 cm`;
            }

            renderizarListaLote();
            await Promise.all(loteState.items.map(async (item) => {
                if (item.tiene_foto && item.foto_url) {
                    try { item.imgEl = await cargarImagen(item.foto_url); } catch (_) { item.imgEl = null; }
                }
            }));
            renderizarListaLote();
        } catch (err) {
            if (lista) lista.innerHTML = `<div style="color:#dc2626;padding:16px;">Error: ${err.message}</div>`;
        }
    }

    function cerrarModalLote() {
        const modal = el('modal-fotocheck-lote');
        if (modal) modal.classList.remove('abierto');
        document.body.style.overflow = '';
    }

    function renderizarListaLote() {
        const lista = el('fc-lote-lista');
        if (!lista) return;
        if (!loteState.items.length) {
            lista.innerHTML = '<div style="grid-column:1/-1;text-align:center;padding:24px;color:#64748b;">No hay colaboradores seleccionados.</div>';
            return;
        }
        const esc = (s) => String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
        lista.innerHTML = loteState.items.map((it, idx) => {
            const tiene = Boolean(it.imgEl || it.foto_url);
            const thumbSrc = it.previewCanvas
                ? it.previewCanvas.toDataURL('image/png')
                : (it.imgEl ? it.imgEl.src : (it.foto_url || ''));
            return `
                <div class="fc-lote-item ${tiene ? '' : 'sin-foto'}" data-idx="${idx}">
                    <div class="fc-lote-thumb">
                        ${thumbSrc ? `<img src="${esc(thumbSrc)}" alt="Foto">` : '<i class="fas fa-user"></i>'}
                    </div>
                    <div class="fc-lote-info">
                        <strong>${esc((it.linea1 + ' ' + it.linea2).trim())}</strong>
                        <small>DNI ${esc(it.dni || '-')} · ${esc(it.cargo || 'Sin cargo')}</small>
                        <div class="fc-lote-acciones">
                            ${it.procesando
                                ? '<span style="font-size:.7rem;color:#1d4ed8;"><i class="fas fa-spinner fa-spin"></i> Procesando...</span>'
                                : `<button type="button" class="fc-mini-btn fc-lote-subir" data-idx="${idx}">
                                        <i class="fas fa-camera"></i> ${tiene ? 'Cambiar foto' : 'Adjuntar foto'}
                                   </button>`
                            }
                            <button type="button" class="fc-mini-btn fc-lote-editar" data-id="${it.id}" title="Abrir vista individual">
                                <i class="fas fa-sliders"></i>
                            </button>
                        </div>
                    </div>
                </div>
            `;
        }).join('');
    }

    async function construirParesLote(progresoCb) {
        const quitar = el('fc-lote-quitar-fondo') ? el('fc-lote-quitar-fondo').checked : true;
        const trajeAuto = el('fc-lote-traje-auto') ? el('fc-lote-traje-auto').checked : true;
        const borde = el('fc-lote-borde') ? el('fc-lote-borde').checked : true;
        const contrato = (el('fc-lote-contrato') ? el('fc-lote-contrato').value : state.contrato).trim() || CONTRATO_DEFAULT;
        localStorage.setItem(LS_CONTRATO_KEY, contrato);

        const pares = [];
        for (let i = 0; i < loteState.items.length; i++) {
            const it = loteState.items[i];
            if (progresoCb) progresoCb(i + 1, loteState.items.length);

            if ((quitar || trajeAuto) && it.imgEl && !it.cutout) {
                try {
                    const r = await extraerPersonaRGBA(it.imgEl);
                    it.cutout = r.cutout;
                    it.geometria = analizarGeometriaRetrato(r.cutout);
                } catch (_) {
                    it.cutout = null;
                }
            }

            const portrait = it.imgEl ? componerRetratoFinal({
                originalImg: it.imgEl,
                cutout: it.cutout,
                geometria: it.geometria,
                quitarFondo: quitar,
                traje: trajeAuto ? trajePorDefectoSegunSexo(it.sexo) : 'ninguno',
                zoom: 1.0,
                offsetX: 0,
                offsetY: 0,
            }) : null;

            if (portrait) it.previewCanvas = portrait;

            const cFront = document.createElement('canvas');
            const cBack = document.createElement('canvas');
            const cfg = {
                linea1: it.linea1,
                linea2: it.linea2,
                cargo: it.cargo,
                dni: it.dni,
                contrato,
                bordeCorte: borde,
                portraitCanvas: portrait,
            };
            dibujarAnverso(cFront, cfg);
            dibujarReverso(cBack, cfg);
            pares.push({
                item: it,
                anversoCanvas: cFront,
                reversoCanvas: cBack,
                etiqueta: `${(it.linea1 + ' ' + it.linea2).trim()} — DNI ${it.dni || '-'}`,
            });
        }
        renderizarListaLote();
        return pares;
    }

    // =========================================================================
    // 8. ENLACE DE EVENTOS DEL DOM
    // =========================================================================
    function enlazarEventos() {
        el('fc-btn-cerrar')?.addEventListener('click', cerrarModalIndividual);
        el('modal-fotocheck')?.addEventListener('click', (e) => { if (e.target.id === 'modal-fotocheck') cerrarModalIndividual(); });
        el('fc-lote-cerrar')?.addEventListener('click', cerrarModalLote);
        el('modal-fotocheck-lote')?.addEventListener('click', (e) => { if (e.target.id === 'modal-fotocheck-lote') cerrarModalLote(); });
        document.addEventListener('keydown', (e) => {
            if (e.key === 'Escape') {
                if (el('modal-fotocheck')?.classList.contains('abierto')) cerrarModalIndividual();
                if (el('modal-fotocheck-lote')?.classList.contains('abierto')) cerrarModalLote();
            }
        });

        // Mostrar/ocultar edición manual opcional de textos
        el('fc-btn-toggle-editar')?.addEventListener('click', () => {
            const box = el('fc-edicion-opcional');
            if (!box) return;
            const abrir = box.style.display === 'none';
            box.style.display = abrir ? 'block' : 'none';
        });

        // Tabs vista: Ambos / Anverso / Reverso
        document.querySelectorAll('.fc-lado-tab').forEach(btn => {
            btn.addEventListener('click', () => {
                const lado = btn.dataset.lado || 'ambos';
                state.ladoVista = lado;
                document.querySelectorAll('.fc-lado-tab').forEach(b => b.classList.toggle('activo', b === btn));
                el('fc-slot-anverso')?.classList.toggle('oculto', lado === 'reverso');
                el('fc-slot-reverso')?.classList.toggle('oculto', lado === 'anverso');
            });
        });

        // Selector de ropa formal
        el('fc-traje-pills')?.addEventListener('click', async (e) => {
            const pill = e.target.closest('.fc-traje-pill');
            if (!pill) return;
            state.traje = pill.dataset.traje || 'hombre_azul';
            state.fotoNuevaSinGuardar = Boolean(state.fotoOriginalImg);
            sincronizarPillsTraje();
            if (state.traje !== 'ninguno' && state.fotoOriginalImg && !state.cutoutRgbaCanvas) {
                await ejecutarProcesamientoFoto();
            } else {
                redibujarVistaPrevia();
            }
            actualizarBadgeFoto();
        });

        // Dropzone de foto
        const dropzone = el('fc-dropzone');
        const inputFile = el('fc-input-foto');
        if (dropzone && inputFile) {
            dropzone.addEventListener('click', () => inputFile.click());
            dropzone.addEventListener('dragover', (e) => { e.preventDefault(); dropzone.classList.add('arrastrando'); });
            dropzone.addEventListener('dragleave', () => dropzone.classList.remove('arrastrando'));
            dropzone.addEventListener('drop', async (e) => {
                e.preventDefault();
                dropzone.classList.remove('arrastrando');
                const file = e.dataTransfer?.files?.[0];
                if (file && file.type.startsWith('image/')) {
                    const img = await cargarImagen(await fileToDataURL(file));
                    await aplicarFotoImagen(img, true);
                }
            });
            inputFile.addEventListener('change', async () => {
                const file = inputFile.files?.[0];
                inputFile.value = '';
                if (!file) return;
                const img = await cargarImagen(await fileToDataURL(file));
                await aplicarFotoImagen(img, true);
            });
        }

        // Quitar fondo toggle
        el('fc-chk-quitar-fondo')?.addEventListener('change', async (e) => {
            state.quitarFondo = e.target.checked;
            if (!state.quitarFondo && state.traje !== 'ninguno') {
                state.traje = 'ninguno';
                sincronizarPillsTraje();
            }
            if (state.quitarFondo && state.fotoOriginalImg && !state.cutoutRgbaCanvas) {
                await ejecutarProcesamientoFoto();
            } else {
                redibujarVistaPrevia();
            }
        });

        // Sliders de zoom y ajuste fino de traje
        el('fc-zoom')?.addEventListener('input', (e) => {
            state.zoom = (Number(e.target.value) || 100) / 100;
            if (el('fc-zoom-val')) el('fc-zoom-val').textContent = `${Math.round(state.zoom * 100)}%`;
            redibujarVistaPrevia();
        });
        el('fc-traje-y')?.addEventListener('input', (e) => {
            state.trajeOffsetY = Number(e.target.value) || 0;
            if (el('fc-traje-y-val')) el('fc-traje-y-val').textContent = `${state.trajeOffsetY > 0 ? '+' : ''}${state.trajeOffsetY}`;
            redibujarVistaPrevia();
        });
        el('fc-traje-escala')?.addEventListener('input', (e) => {
            state.trajeEscala = (Number(e.target.value) || 100) / 100;
            if (el('fc-traje-escala-val')) el('fc-traje-escala-val').textContent = `${Math.round(state.trajeEscala * 100)}%`;
            redibujarVistaPrevia();
        });
        el('fc-btn-centrar')?.addEventListener('click', () => {
            state.zoom = 1.0; state.offsetX = 0; state.offsetY = 0;
            state.trajeOffsetY = 0; state.trajeEscala = 1.0;
            if (el('fc-zoom')) el('fc-zoom').value = '100';
            if (el('fc-zoom-val')) el('fc-zoom-val').textContent = '100%';
            if (el('fc-traje-y')) el('fc-traje-y').value = '0';
            if (el('fc-traje-y-val')) el('fc-traje-y-val').textContent = '0';
            if (el('fc-traje-escala')) el('fc-traje-escala').value = '100';
            if (el('fc-traje-escala-val')) el('fc-traje-escala-val').textContent = '100%';
            redibujarVistaPrevia();
        });

        // Arrastrar sobre anverso para encuadrar
        const frameFront = el('fc-frame-anverso');
        if (frameFront) {
            const onDown = (cx, cy) => {
                if (!state.fotoOriginalImg) return;
                state.arrastrando = true;
                state.dragStartX = cx; state.dragStartY = cy;
                state.dragInitOffX = state.offsetX; state.dragInitOffY = state.offsetY;
            };
            const onMove = (cx, cy) => {
                if (!state.arrastrando) return;
                const rect = frameFront.getBoundingClientRect();
                const factor = CARD_W / Math.max(1, rect.width);
                state.offsetX = Math.max(-180, Math.min(180, state.dragInitOffX + (cx - state.dragStartX) * factor));
                state.offsetY = Math.max(-180, Math.min(180, state.dragInitOffY + (cy - state.dragStartY) * factor));
                redibujarVistaPrevia();
            };
            const onUp = () => { state.arrastrando = false; };
            frameFront.addEventListener('pointerdown', (e) => { frameFront.setPointerCapture?.(e.pointerId); onDown(e.clientX, e.clientY); });
            frameFront.addEventListener('pointermove', (e) => onMove(e.clientX, e.clientY));
            frameFront.addEventListener('pointerup', onUp);
            frameFront.addEventListener('pointercancel', onUp);
        }

        el('fc-btn-guardar-foto')?.addEventListener('click', () => guardarFotoEnPerfil(false));

        // Inputs opcionales de texto
        el('fc-in-linea1')?.addEventListener('input', (e) => { state.linea1 = e.target.value; sincronizarResumenDatos(); redibujarVistaPrevia(); });
        el('fc-in-linea2')?.addEventListener('input', (e) => { state.linea2 = e.target.value; sincronizarResumenDatos(); redibujarVistaPrevia(); });
        el('fc-in-cargo')?.addEventListener('input', (e) => { state.cargo = e.target.value; sincronizarResumenDatos(); redibujarVistaPrevia(); });
        el('fc-in-dni')?.addEventListener('input', (e) => { state.dni = e.target.value; sincronizarResumenDatos(); redibujarVistaPrevia(); });
        el('fc-in-contrato')?.addEventListener('input', (e) => {
            state.contrato = e.target.value;
            localStorage.setItem(LS_CONTRATO_KEY, state.contrato);
            sincronizarResumenDatos();
            redibujarVistaPrevia();
        });
        el('fc-chk-borde')?.addEventListener('change', (e) => { state.bordeCorte = e.target.checked; redibujarVistaPrevia(); });

        el('fc-btn-swap-nombre')?.addEventListener('click', () => {
            const tmp = state.linea1; state.linea1 = state.linea2; state.linea2 = tmp;
            sincronizarResumenDatos();
            redibujarVistaPrevia();
        });

        // Descargas individuales
        el('fc-btn-pdf-a4')?.addEventListener('click', async () => {
            await asegurarFotoGuardadaSiMarcado();
            const base = nombreArchivoSeguro(`Fotocheck_${state.dni}_${state.linea1}`);
            generarPdfA4Pares([{
                anversoCanvas: el('fc-canvas-anverso'),
                reversoCanvas: el('fc-canvas-reverso'),
                etiqueta: `${(state.linea1 + ' ' + state.linea2).trim()} — DNI ${state.dni || '-'}`,
            }], `${base}_A4.pdf`);
        });
        el('fc-btn-pdf-cr80')?.addEventListener('click', async () => {
            await asegurarFotoGuardadaSiMarcado();
            const base = nombreArchivoSeguro(`Fotocheck_${state.dni}_${state.linea1}`);
            generarPdfTarjetaCR80([{
                anversoCanvas: el('fc-canvas-anverso'),
                reversoCanvas: el('fc-canvas-reverso'),
            }], `${base}_5.4x8.5cm.pdf`);
        });
        el('fc-btn-png-anverso')?.addEventListener('click', async () => {
            await asegurarFotoGuardadaSiMarcado();
            const base = nombreArchivoSeguro(`Fotocheck_${state.dni}_${state.linea1}`);
            descargarBlob(await canvasToPng300DpiBlob(el('fc-canvas-anverso')), `${base}_ANVERSO_5.4x8.5cm_300dpi.png`);
        });
        el('fc-btn-png-reverso')?.addEventListener('click', async () => {
            await asegurarFotoGuardadaSiMarcado();
            const base = nombreArchivoSeguro(`Fotocheck_${state.dni}_${state.linea1}`);
            descargarBlob(await canvasToPng300DpiBlob(el('fc-canvas-reverso')), `${base}_REVERSO_5.4x8.5cm_300dpi.png`);
        });

        // Eventos del modal LOTE
        const inputLoteFile = el('fc-lote-input-foto');
        let idxLoteSubiendo = -1;

        el('fc-lote-lista')?.addEventListener('click', (e) => {
            const btnSub = e.target.closest('.fc-lote-subir');
            if (btnSub && inputLoteFile) { idxLoteSubiendo = Number(btnSub.dataset.idx); inputLoteFile.click(); return; }
            const btnEd = e.target.closest('.fc-lote-editar');
            if (btnEd) { cerrarModalLote(); abrirModalIndividual(btnEd.dataset.id); }
        });

        inputLoteFile?.addEventListener('change', async () => {
            const file = inputLoteFile.files?.[0];
            inputLoteFile.value = '';
            if (!file || idxLoteSubiendo < 0 || !loteState.items[idxLoteSubiendo]) return;

            const item = loteState.items[idxLoteSubiendo];
            item.procesando = true;
            renderizarListaLote();
            try {
                const img = await cargarImagen(await fileToDataURL(file));
                item.imgEl = img;
                item.tiene_foto = true;
                item.cutout = null;
                item.geometria = null;

                const quitar = el('fc-lote-quitar-fondo')?.checked !== false;
                const trajeAuto = el('fc-lote-traje-auto')?.checked !== false;
                if (quitar || trajeAuto) {
                    const r = await extraerPersonaRGBA(img);
                    item.cutout = r.cutout;
                    item.geometria = analizarGeometriaRetrato(r.cutout);
                }

                const portrait = componerRetratoFinal({
                    originalImg: item.imgEl,
                    cutout: item.cutout,
                    geometria: item.geometria,
                    quitarFondo: quitar,
                    traje: trajeAuto ? trajePorDefectoSegunSexo(item.sexo) : 'ninguno',
                    zoom: 1.0,
                    offsetX: 0,
                    offsetY: 0,
                });
                item.previewCanvas = portrait;

                const resp = await fetch(`/api/empleados/${item.id}/foto`, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ imagen_base64: portrait.toDataURL('image/png') }),
                });
                const d = await resp.json();
                if (resp.ok && d.success && typeof window.geActualizarFotoEmpleado === 'function') {
                    window.geActualizarFotoEmpleado(item.id, d.foto_api_url || d.foto_url);
                }
            } catch (err) {
                alert('Error al procesar la foto: ' + err.message);
            } finally {
                item.procesando = false;
                renderizarListaLote();
            }
        });

        async function ejecutarDescargaLote(modo, btnId) {
            const btn = el(btnId);
            const txtOrig = btn ? btn.innerHTML : '';
            if (btn) btn.disabled = true;
            try {
                const pares = await construirParesLote((i, tot) => {
                    if (btn) btn.innerHTML = `<i class="fas fa-spinner fa-spin"></i> Procesando ${i}/${tot}...`;
                });
                if (!pares.length) return;
                const fecha = new Date().toISOString().slice(0, 10);
                if (modo === 'a4') {
                    generarPdfA4Pares(pares, `Fotochecks_Lote_${pares.length}_A4_${fecha}.pdf`);
                } else if (modo === 'cr80') {
                    generarPdfTarjetaCR80(pares, `Fotochecks_Lote_${pares.length}_5.4x8.5cm_${fecha}.pdf`);
                } else if (modo === 'zip') {
                    if (typeof window.JSZip !== 'function') throw new Error('JSZip no está disponible.');
                    const zip = new window.JSZip();
                    for (const p of pares) {
                        const base = nombreArchivoSeguro(`${p.item.dni || p.item.id}_${p.item.linea1}`);
                        zip.file(`${base}_ANVERSO_5.4x8.5cm.png`, await canvasToPng300DpiBlob(p.anversoCanvas));
                        zip.file(`${base}_REVERSO_5.4x8.5cm.png`, await canvasToPng300DpiBlob(p.reversoCanvas));
                    }
                    descargarBlob(await zip.generateAsync({ type: 'blob' }), `Fotochecks_PNG_300dpi_${pares.length}_${fecha}.zip`);
                }
            } catch (err) {
                alert('No se pudo generar el lote: ' + err.message);
            } finally {
                if (btn) { btn.disabled = false; btn.innerHTML = txtOrig; }
            }
        }

        el('fc-lote-btn-a4')?.addEventListener('click', () => ejecutarDescargaLote('a4', 'fc-lote-btn-a4'));
        el('fc-lote-btn-cr80')?.addEventListener('click', () => ejecutarDescargaLote('cr80', 'fc-lote-btn-cr80'));
        el('fc-lote-btn-zip')?.addEventListener('click', () => ejecutarDescargaLote('zip', 'fc-lote-btn-zip'));
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', enlazarEventos);
    } else {
        enlazarEventos();
    }

    window.Fotocheck = {
        abrir: abrirModalIndividual,
        abrirLote: abrirModalLote,
    };
})();
