"""Pantallas de asistencia (control del administrador y registro del operador)."""
from fastapi import APIRouter
from fastapi.responses import HTMLResponse

from cajas.layout import pagina_con_menu

router = APIRouter()


@router.get("/app/asistencia", response_class=HTMLResponse)
async def asistencia_admin():
    contenido = """
    <script>if (window.role !== 'admin' && window.role !== 'visor') { window.location.href = '/app/planta#piso'; }</script>
    <script src="https://cdn.jsdelivr.net/npm/qrcodejs@1.0.0/qrcode.min.js"></script>
    <style>
        .tab-btn { background:white; border:1.5px solid #e5e7eb; border-radius:10px; padding:10px 24px; font-weight:600; font-size:.9rem; color:#6b7280; cursor:pointer; transition:.2s; }
        .tab-btn.active { background:#002B5B; color:white; border-color:#002B5B; }
        .tab-panel { display:none; }
        .tab-panel.active { display:block; }
        .horario-tbl { width:100%; border-collapse:collapse; background:white; border-radius:12px; overflow:hidden; box-shadow:0 2px 12px rgba(0,43,91,0.08); font-size:.85rem; }
        .horario-tbl th { background:#002B5B; color:white; padding:10px 12px; text-align:center; white-space:nowrap; }
        .horario-tbl th:first-child { text-align:left; }
        .horario-tbl td { padding:8px 12px; border-bottom:1px solid #f0f2f5; text-align:center; }
        .horario-tbl td:first-child { font-weight:600; text-align:left; }
        .horario-tbl input[type=time] { border:1px solid #d1d5db; border-radius:6px; padding:4px 8px; font-size:.82rem; width:90px; margin-bottom:0; }
        .est-completo  { background:#dcfce7; color:#16a34a; padding:3px 10px; border-radius:12px; font-size:.78rem; font-weight:600; }
        .est-retardo   { background:#fef3c7; color:#d97706; padding:3px 10px; border-radius:12px; font-size:.78rem; font-weight:600; }
        .est-ausente   { background:#fee2e2; color:#dc2626; padding:3px 10px; border-radius:12px; font-size:.78rem; font-weight:600; }
        .est-libre     { background:#f3f4f6; color:#9ca3af; padding:3px 10px; border-radius:12px; font-size:.78rem; font-weight:600; }
        .est-sin_salida { background:#fef3c7; color:#92400e; padding:3px 10px; border-radius:12px; font-size:.78rem; font-weight:600; }
        .hor-input.dirty { border-color:#f59e0b !important; background:#fffbeb; }
        .hor-skel { border-radius:12px; overflow:hidden; background:white; box-shadow:0 2px 12px rgba(0,43,91,0.08); padding:16px; }
        .hor-skel-row { display:flex; gap:8px; margin-bottom:10px; }
        .hor-skel-cell { height:34px; border-radius:6px; background:linear-gradient(90deg,#eef1f5 25%,#e2e6ec 37%,#eef1f5 63%); background-size:400% 100%; animation:hor-shimmer 1.3s ease infinite; }
        @keyframes hor-shimmer { 0%{background-position:100% 0} 100%{background-position:0 0} }
        .hor-save-bar { display:flex; align-items:center; gap:10px; font-size:.82rem; color:#6b7280; }
        .hor-save-bar.dirty { color:#d97706; font-weight:600; }
    </style>

    <!-- Tabs -->
    <div style="display:flex; gap:10px; margin-bottom:28px; flex-wrap:wrap;">
        <button class="tab-btn active" onclick="switchTab('tab-qr',this)">📲 QR de Asistencia</button>
        <button class="tab-btn" onclick="switchTab('tab-horarios',this)">📅 Horario Semanal</button>
        <button class="tab-btn" onclick="switchTab('tab-registros',this)">📋 Registros del Día</button>
    </div>

    <!-- TAB 1: QR -->
    <div id="tab-qr" class="tab-panel active">
        <div class="evidencia-info" style="margin-bottom:20px;">
            <b>📍 Geoposición del punto de asistencia</b><br>
            <span style="font-size:.85rem;">Define las coordenadas del lugar de trabajo. El técnico deberá estar dentro del radio al escanear.</span>
        </div>
        <div style="display:grid; grid-template-columns:1fr 1fr 1fr; gap:16px; margin-bottom:20px;">
            <div><label style="font-size:.82rem; font-weight:600; color:#374151;">Latitud</label><input type="number" id="latFija" step="0.000001" value="32.5027"></div>
            <div><label style="font-size:.82rem; font-weight:600; color:#374151;">Longitud</label><input type="number" id="lonFija" step="0.000001" value="-117.0037"></div>
            <div><label style="font-size:.82rem; font-weight:600; color:#374151;">Radio (metros)</label><input type="number" id="radioMetros" value="200" min="10" max="5000"></div>
        </div>
        <div style="display:flex; gap:12px; margin-bottom:28px; flex-wrap:wrap;">
            <button class="btn-primary" style="width:auto; padding:12px 24px;" onclick="generarQR()">🔄 Generar QR</button>
            <button class="btn-warning" style="width:auto; padding:12px 24px;" onclick="usarUbicacionActual()">📡 Usar mi ubicación</button>
        </div>
        <div id="qrSection" style="display:none; margin-bottom:32px;">
            <div class="section-title">📲 QR Generado</div>
            <div style="display:flex; gap:32px; align-items:flex-start; flex-wrap:wrap;">
                <div style="background:white; padding:24px; border-radius:16px; box-shadow:0 4px 20px rgba(0,43,91,0.1); text-align:center;">
                    <div id="qrCanvas"></div>
                    <p style="font-size:.78rem; color:#6b7280; margin-top:12px;">Expira en <b id="qrTimer">05:00</b></p>
                    <button class="btn-primary" style="width:auto; padding:10px 20px; font-size:.85rem; margin-top:8px;" onclick="generarQR()">🔁 Regenerar</button>
                </div>
                <div style="flex:1; min-width:220px;">
                    <div class="inv-info-bar" style="margin-bottom:12px;">📍 Punto configurado</div>
                    <p style="font-size:.9rem;"><b>Lat:</b> <span id="qrLatLabel"></span></p>
                    <p style="font-size:.9rem;"><b>Lon:</b> <span id="qrLonLabel"></span></p>
                    <p style="font-size:.9rem;"><b>Radio:</b> <span id="qrRadioLabel"></span> m</p>
                    <div id="mapaLink" style="margin-top:8px;"></div>
                </div>
            </div>
        </div>
    </div>

    <!-- TAB 2: HORARIO SEMANAL -->
    <div id="tab-horarios" class="tab-panel">
        <div style="display:flex; gap:12px; align-items:center; margin-bottom:20px; flex-wrap:wrap;">
            <label style="font-weight:600; font-size:.9rem;">Semana del lunes:</label>
            <input type="date" id="semanaInput" style="width:auto; margin-bottom:0;" onchange="onCambioSemana()">
            <button class="btn-primary" id="btnGuardarHorarios" style="width:auto; padding:10px 22px;" onclick="guardarHorarios()">💾 Guardar Horarios</button>
            <button class="btn-success" style="width:auto; padding:10px 22px;" onclick="abrirModalImportacion()">📂 Importar Excel</button>
            <span id="horDirtyIndicator" class="hor-save-bar"></span>
        </div>
        <div id="tablaHorarios" style="overflow-x:auto;"></div>

        <div style="display:flex; align-items:center; justify-content:space-between; margin-top:32px; flex-wrap:wrap; gap:10px;">
            <div class="section-title" style="margin:0;">📊 Resumen Semanal de Asistencia</div>
            <button class="btn-primary" style="width:auto; padding:8px 18px; font-size:.85rem;" onclick="exportarResumenSemanalExcel()">📊 Exportar Excel</button>
        </div>
        <div id="resumenSemanalWrap" style="overflow-x:auto; background:white; padding:4px;">
            <div id="resumenSemanal" style="overflow-x:auto;"></div>
        </div>
    </div>

    <!-- MODAL: Importar Horarios desde Excel -->
    <div id="modalImportacion" style="display:none; position:fixed; inset:0; background:rgba(0,0,0,0.55); z-index:9999; overflow-y:auto;">
      <div style="background:white; margin:30px auto; max-width:960px; border-radius:16px; padding:32px; box-shadow:0 8px 40px rgba(0,43,91,0.18);">
        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:20px;">
          <h2 style="margin:0; font-size:1.2rem; color:#002B5B;"><i class="ti ti-file-import" aria-hidden="true" style="vertical-align:-2px;margin-right:6px;"></i>Importar Horarios desde Excel</h2>
          <button onclick="cerrarModalImportacion()" style="background:none; border:none; font-size:1.5rem; cursor:pointer; color:#6b7280;">✕</button>
        </div>

        <!-- Paso 1: Seleccionar archivo -->
        <div id="imp-paso1">
          <p style="color:#374151; margin-bottom:14px;">Selecciona un archivo <b>.xlsx</b> con el formato de horarios semanal. La columna <code>Técnico (username)</code> puede estar vacía — el sistema intentará identificar a cada técnico por su nombre completo.</p>
          <div style="display:flex; gap:12px; align-items:center; flex-wrap:wrap;">
            <input type="file" id="impFile" accept=".xlsx" style="width:auto; margin-bottom:0;">
            <button class="btn-primary" style="width:auto; padding:10px 20px;" onclick="procesarExcel()">🔍 Procesar</button>
          </div>
          <div id="impError" style="color:#dc2626; margin-top:12px; display:none;"></div>
        </div>

        <!-- Paso 2: Preview -->
        <div id="imp-paso2" style="display:none;">
          <div id="impAvisoSinMatch" style="display:none; background:#fef3c7; border:1px solid #fde68a; border-radius:8px; padding:12px 16px; margin-bottom:16px; color:#92400e;">
            ⚠️ Los siguientes nombres no se identificaron automáticamente. Asigna el username manualmente en la tabla:
            <span id="impListaSinMatch"></span>
          </div>
          <p style="color:#374151; margin-bottom:12px; font-size:.9rem;">Revisa el mapeo <b>Nombre → Username</b>. Puedes corregir el username si es incorrecto. Las filas sin username <b>no se importarán</b>.</p>
          <div style="overflow-x:auto;">
            <table style="width:100%; border-collapse:collapse; font-size:.82rem;">
              <thead>
                <tr style="background:#002B5B; color:white;">
                  <th style="padding:8px 12px; text-align:left;">Nombre en Excel</th>
                  <th style="padding:8px 12px; text-align:left;">Username</th>
                  <th style="padding:8px 12px; text-align:center;">Confianza</th>
                  <th style="padding:8px 12px; text-align:center;">Lu Ent</th>
                  <th style="padding:8px 12px; text-align:center;">Lu Sal</th>
                  <th style="padding:8px 12px; text-align:center;">Ma Ent</th>
                  <th style="padding:8px 12px; text-align:center;">Ma Sal</th>
                  <th style="padding:8px 12px; text-align:center;">Mi Ent</th>
                  <th style="padding:8px 12px; text-align:center;">Mi Sal</th>
                  <th style="padding:8px 12px; text-align:center;">Ju Ent</th>
                  <th style="padding:8px 12px; text-align:center;">Ju Sal</th>
                  <th style="padding:8px 12px; text-align:center;">Vi Ent</th>
                  <th style="padding:8px 12px; text-align:center;">Vi Sal</th>
                  <th style="padding:8px 12px; text-align:center;">Sá Ent</th>
                  <th style="padding:8px 12px; text-align:center;">Sá Sal</th>
                </tr>
              </thead>
              <tbody id="impTableBody"></tbody>
            </table>
          </div>
          <div style="display:flex; gap:12px; margin-top:20px; justify-content:flex-end; flex-wrap:wrap;">
            <button onclick="cerrarModalImportacion()" style="padding:10px 22px; background:#f3f4f6; border:1px solid #d1d5db; border-radius:8px; cursor:pointer; font-weight:600;">Cancelar</button>
            <button class="btn-primary" style="width:auto; padding:10px 24px;" onclick="confirmarImportacion()">✅ Confirmar e Importar</button>
          </div>
          <div id="impResultado" style="display:none; margin-top:16px; background:#dcfce7; border:1px solid #bbf7d0; border-radius:8px; padding:12px 16px; color:#166534; font-weight:600;"></div>
        </div>
      </div>
    </div>

    <!-- TAB 3: REGISTROS DEL DÍA -->
    <div id="tab-registros" class="tab-panel">
        <div style="display:flex; gap:12px; margin-bottom:12px; flex-wrap:wrap; align-items:center;">
            <input type="date" id="fechaFiltro" style="width:auto; margin-bottom:0;" onchange="cargarRegistros()">
            <button class="btn-primary" style="width:auto; padding:10px 20px; font-size:.85rem;" onclick="cargarRegistros()">🔄 Actualizar</button>
            <button class="btn-success" style="width:auto; padding:10px 20px; font-size:.85rem;" onclick="exportarCSV()">📥 Exportar CSV</button>
        </div>
        <div id="tablaAsistencia" style="overflow-x:auto;"></div>
    </div>

    <script>
        // Tabs --------------------------------------------------------------
        function switchTab(id, btn) {
            document.querySelectorAll('.tab-panel').forEach(p => p.classList.remove('active'));
            document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
            document.getElementById(id).classList.add('active');
            btn.classList.add('active');
        }

        // -- Init fechas -------------------------------------------------------
        // FIX: toISOString() devuelve fecha UTC; en Tijuana (UTC-7) puede ser
        // el día siguiente desde las 17:00. Usar Intl.DateTimeFormat en-CA
        // para obtener siempre la fecha local en Tijuana (formato YYYY-MM-DD).
        function fechaTijuana(d) {
            return new Intl.DateTimeFormat('en-CA', { timeZone: 'America/Tijuana' }).format(d || new Date());
        }
        const hoy = new Date();
        document.getElementById('fechaFiltro').value = fechaTijuana(hoy);
        // Calcular lunes de la semana usando la fecha local Tijuana (no UTC)
        const hoyTJ = new Date(fechaTijuana(hoy) + 'T12:00:00');
        const lunes = new Date(hoyTJ); lunes.setDate(hoyTJ.getDate() - (hoyTJ.getDay() === 0 ? 6 : hoyTJ.getDay()-1));
        document.getElementById('semanaInput').value = fechaTijuana(lunes);

        // -- Horarios Semanales: estado (debe declararse antes de las llamadas
        //    de abajo, ya que cargarHorarios() usa estas variables `let` de
        //    inmediato y de lo contrario cae en su temporal dead zone) --------
        let tecnicosData = [];
        let horariosData = {};
        const diasSemana = ['Lunes','Martes','Miércoles','Jueves','Viernes','Sábado'];

        // Cache en memoria por semana: evita re-descargar todo al ir y venir
        // entre semanas ya visitadas -> la tabla aparece instantánea y de
        // fondo se refresca por si hubo cambios (stale-while-revalidate).
        let horCache = {};
        let horSemanaActual = null;
        let horDirty = false;
        let horCargaId = 0; // evita que una respuesta vieja pise una más nueva

        cargarRegistros();
        cargarHorarios();

        // -- QR ----------------------------------------------------------------
        let timerInterval = null; let segundosRestantes = 0;

        function usarUbicacionActual() {
            if (!navigator.geolocation) return alert('Tu navegador no soporta geolocalización.');
            navigator.geolocation.getCurrentPosition(pos => {
                document.getElementById('latFija').value = pos.coords.latitude.toFixed(6);
                document.getElementById('lonFija').value = pos.coords.longitude.toFixed(6);
                alert('✅ Coordenadas actualizadas.');
            }, () => alert('No se pudo obtener la ubicación.'));
        }

        function generarQR() {
            const lat = parseFloat(document.getElementById('latFija').value);
            const lon = parseFloat(document.getElementById('lonFija').value);
            const radio = parseInt(document.getElementById('radioMetros').value);
            if (isNaN(lat)||isNaN(lon)||isNaN(radio)) return alert('Completa todos los campos.');
            const token = btoa(`asistencia:${lat}:${lon}:${radio}:${Date.now()}`);
            const url = `${window.location.origin}/app/checkin?token=${encodeURIComponent(token)}&lat=${lat}&lon=${lon}&radio=${radio}`;
            document.getElementById('qrCanvas').innerHTML = '';
            new QRCode(document.getElementById('qrCanvas'), {text:url, width:220, height:220, colorDark:'#002B5B', colorLight:'#ffffff', correctLevel:QRCode.CorrectLevel.H});
            document.getElementById('qrLatLabel').textContent = lat;
            document.getElementById('qrLonLabel').textContent = lon;
            document.getElementById('qrRadioLabel').textContent = radio;
            document.getElementById('mapaLink').innerHTML = `<a href="https://www.google.com/maps?q=${lat},${lon}" target="_blank" style="color:#0057A8; font-size:.85rem;">🗺 Ver en Google Maps</a>`;
            document.getElementById('qrSection').style.display = 'block';
            if (timerInterval) clearInterval(timerInterval);
            segundosRestantes = 300;
            actualizarTimer();
            timerInterval = setInterval(() => {
                segundosRestantes--;
                actualizarTimer();
                if (segundosRestantes <= 0) {
                    clearInterval(timerInterval);
                    document.getElementById('qrCanvas').innerHTML = '<p style="color:#dc2626;font-weight:600;">⏱ QR expirado. Regenera.</p>';
                }
            }, 1000);
        }

        function actualizarTimer() {
            const m = String(Math.floor(segundosRestantes/60)).padStart(2,'0');
            const s = String(segundosRestantes%60).padStart(2,'0');
            const el = document.getElementById('qrTimer');
            if (el) el.textContent = m+':'+s;
        }

        // -- Horarios Semanales ------------------------------------------------
        // (declaraciones movidas arriba, antes de cargarHorarios())

        function getLunes(semanaStr) {
            return semanaStr; // ya viene como YYYY-MM-DD del lunes
        }

        function fechasDeSemana(lunesStr) {
            const lunes = new Date(lunesStr + 'T12:00:00');
            return Array.from({length:6}, (_,i) => {
                const d = new Date(lunes); d.setDate(lunes.getDate()+i);
                // FIX: usar Tijuana timezone, no UTC (toISOString puede dar día anterior)
                return new Intl.DateTimeFormat('en-CA', { timeZone: 'America/Tijuana' }).format(d);
            });
        }

        function onCambioSemana() {
            if (horDirty && !confirm('Tienes cambios de horario sin guardar. Si cambias de semana se perderán. ¿Continuar de todos modos?')) {
                document.getElementById('semanaInput').value = horSemanaActual || document.getElementById('semanaInput').value;
                return;
            }
            cargarHorarios();
        }

        function marcarHorDirty(inputEl) {
            if (inputEl) inputEl.classList.add('dirty');
            if (horDirty) return;
            horDirty = true;
            const ind = document.getElementById('horDirtyIndicator');
            if (ind) { ind.textContent = '● Cambios sin guardar'; ind.classList.add('dirty'); }
        }

        function limpiarHorDirty() {
            horDirty = false;
            const ind = document.getElementById('horDirtyIndicator');
            if (ind) { ind.textContent = ''; ind.classList.remove('dirty'); }
            document.querySelectorAll('.hor-input.dirty').forEach(el => el.classList.remove('dirty'));
        }

        function mostrarSkeletonHorarios() {
            let filas = '';
            for (let i = 0; i < 5; i++) {
                filas += '<div class="hor-skel-row"><div class="hor-skel-cell" style="width:140px;"></div>'
                    + Array.from({length:6}).map(() => '<div class="hor-skel-cell" style="flex:1;"></div>').join('')
                    + '</div>';
            }
            document.getElementById('tablaHorarios').innerHTML = `<div class="hor-skel">${filas}</div>`;
        }

        async function cargarHorarios() {
            const semana = document.getElementById('semanaInput').value;
            if (!semana) return;
            horSemanaActual = semana;
            limpiarHorDirty();
            const miCargaId = ++horCargaId;

            // 1. Si ya tenemos esta semana en cache, renderizar de inmediato
            //    (percepción de carga instantánea) y refrescar en segundo plano.
            const cacheado = horCache[semana];
            if (cacheado) {
                renderHorarios(semana, cacheado);
            } else {
                mostrarSkeletonHorarios();
            }

            try {
                const [tecRes, horRes, resRes, comRes] = await Promise.all([
                    fetchAuth('/api/usuarios/'),
                    fetchAuth(`/api/horarios/?semana=${semana}`),
                    fetchAuth(`/api/horarios/resumen?semana=${semana}`),
                    fetchAuth(`/api/horarios/comentarios?semana=${semana}`)
                ]);
                const tecRaw = await tecRes.json();
                const horarios = await horRes.json();
                const resumen = await resRes.json();
                const comentarios = comRes.ok ? await comRes.json() : {};

                // Si el usuario ya cambió de semana mientras esto cargaba, descartar.
                if (miCargaId !== horCargaId) return;

                const datos = {
                    tecnicos: (Array.isArray(tecRaw) ? tecRaw : []).filter(u => u.role === 'tecnico' || u.role === 'lider'),
                    horarios, resumen, comentarios
                };
                horCache[semana] = datos;
                renderHorarios(semana, datos);
            } catch(e) {
                console.error('Error cargando horarios:', e);
                if (miCargaId === horCargaId && !cacheado) {
                    document.getElementById('tablaHorarios').innerHTML = '<p style="color:#dc2626;">Error al cargar horarios.</p>';
                }
            }
        }

        function renderHorarios(semana, datos) {
            tecnicosData = datos.tecnicos;
            horariosData = {};
            datos.horarios.forEach(h => { horariosData[h.username+'_'+h.fecha] = h; });

            const fechas = fechasDeSemana(semana);

            // Tabla editable de horarios
            let html = '<table class="horario-tbl"><thead><tr><th>Técnico</th>';
            fechas.forEach((f,i) => { html += `<th>${diasSemana[i]}<br><small style="font-weight:400;opacity:.8;">${f.slice(5)}</small></th>`; });
            html += '</tr></thead><tbody>';
            tecnicosData.forEach(tec => {
                html += `<tr><td>${tec.nombre_completo || tec.username}</td>`;
                fechas.forEach(f => {
                    const h = horariosData[tec.username+'_'+f] || {};
                    html += `<td>
                        <div style="display:flex;flex-direction:column;gap:4px;align-items:center;">
                            <input type="time" class="hor-input" data-user="${tec.username}" data-fecha="${f}" data-tipo="entrada" value="${h.hora_entrada||''}" title="Entrada" oninput="marcarHorDirty(this)">
                            <input type="time" class="hor-input" data-user="${tec.username}" data-fecha="${f}" data-tipo="salida"  value="${h.hora_salida||''}"  title="Salida" oninput="marcarHorDirty(this)">
                        </div>
                    </td>`;
                });
                html += '</tr>';
            });
            html += '</tbody></table>';
            document.getElementById('tablaHorarios').innerHTML = html;

            // Tabla de resumen de asistencia real
            const nombreMap = {};
            tecnicosData.forEach(t => { nombreMap[t.username] = t.nombre_completo || t.username; });
            renderResumen(datos.resumen, fechas, datos.comentarios, semana, nombreMap);
        }

        function renderResumen(resumen, fechas, comentarios, semana, nombreMap) {
            comentarios = comentarios || {};
            nombreMap = nombreMap || {};
            if (!resumen.length) {
                document.getElementById('resumenSemanal').innerHTML = '<p style="color:#6b7280; padding:12px;">No hay registros de asistencia para esta semana.</p>';
                return;
            }
            const estadoLabel = {completo:'✅ Completo', retardo:'⚠️ Retardo', ausente:'❌ Ausente', libre:'🏖 Libre', sin_salida:'⚠️ Sin salida', sin_entrada:'⚠️ Sin entrada'};
            const estadoClass = {completo:'est-completo', retardo:'est-retardo', ausente:'est-ausente', libre:'est-libre', sin_salida:'est-sin_salida', sin_entrada:'est-retardo'};
            const tecnicos = [...new Set(resumen.map(r=>r.username))].sort();
            let html = '<table class="horario-tbl"><thead><tr><th>Técnico</th>';
            fechas.forEach((f,i) => { html += `<th>${diasSemana[i]}<br><small style="font-weight:400;opacity:.8;">${f.slice(5)}</small></th>`; });
            html += '<th>Hrs. trabajadas</th><th>Horas extra</th><th>Retardos</th><th>Comentarios</th></tr></thead><tbody>';
            tecnicos.forEach(tec => {
                const filas = resumen.filter(r=>r.username===tec);
                let totalHrs = 0;
                let numRetardos = 0;
                let minRetardos = 0;
                filas.forEach(r => {
                    if (r.retardo_min > 0) { numRetardos++; minRetardos += r.retardo_min; }
                });
                html += `<tr><td>${nombreMap[tec] || tec}</td>`;
                fechas.forEach(f => {
                    const r = filas.find(x=>x.fecha===f);
                    if (!r) { html += '<td><span class="est-libre">Libre</span></td>'; return; }
                    if (r.horas_trabajadas) totalHrs += parseFloat(r.horas_trabajadas);
                    const est = r.retardo_min > 0 ? 'retardo' : r.estado;
                    const badge = `<span class="${estadoClass[r.estado]||'est-libre'}">${estadoLabel[r.estado]||r.estado}</span>`;
                    const detalle = r.hora_entrada_real ? `<br><small style="color:#6b7280;">${r.hora_entrada_real||'—'} → ${r.hora_salida_real||'—'}</small>` : '';
                    const ret = r.retardo_min > 0 ? `<br><small style="color:#d97706;">+${r.retardo_min}min retardo</small>` : '';
                    html += `<td>${badge}${detalle}${ret}</td>`;
                });
                // Jornada ordinaria semanal = 48 h (LFT). Todo lo que exceda cuenta como hora extra.
                const horasExtra = Math.max(0, totalHrs - 48);
                const extraTxt = horasExtra > 0
                    ? `<b style="color:#d97706;">+${horasExtra.toFixed(1)} h</b>`
                    : `<span style="color:#9ca3af;">—</span>`;
                const comentarioVal = (comentarios[tec] || '').replace(/"/g, '&quot;');
                const retardosTxt = numRetardos > 0
                    ? `<span class="est-retardo">${numRetardos} ${numRetardos===1?'retardo':'retardos'}</span><br><small style="color:#d97706;">${minRetardos} min</small>`
                    : `<span style="color:#9ca3af;">—</span>`;
                html += `<td><b>${totalHrs.toFixed(1)} h</b></td><td>${extraTxt}</td><td>${retardosTxt}</td>`;
                html += `<td><textarea class="coment-input" data-user="${tec}" data-semana="${semana}"
                            placeholder="Sin comentarios..."
                            style="width:160px;min-height:44px;font-size:0.8rem;padding:6px;border:1px solid #e2e8f0;border-radius:8px;resize:vertical;font-family:inherit;"
                            onblur="guardarComentario(this)">${comentarioVal}</textarea></td></tr>`;
            });
            html += '</tbody></table>';
            document.getElementById('resumenSemanal').innerHTML = html;
        }

        async function exportarResumenSemanalExcel() {
            const el = document.getElementById('resumenSemanalWrap');
            if (!el || !el.querySelector('table')) {
                alert('No hay datos de resumen semanal para exportar.');
                return;
            }
            const semana = document.getElementById('semanaInput').value;
            if (!semana) {
                alert('Selecciona primero la semana.');
                return;
            }
            const btn = event && event.target ? event.target.closest('button') : null;
            const textoOriginal = btn ? btn.innerHTML : null;
            if (btn) { btn.disabled = true; btn.innerHTML = '⏳ Generando...'; }
            try {
                const res = await fetchAuth(`/api/horarios/resumen/excel?semana=${semana}`);
                if (!res.ok) throw new Error('Respuesta no exitosa del servidor');
                const blob = await res.blob();
                const url = window.URL.createObjectURL(blob);
                const link = document.createElement('a');
                link.href = url;
                link.download = `resumen_semanal_asistencia_${semana}.xlsx`;
                document.body.appendChild(link);
                link.click();
                link.remove();
                window.URL.revokeObjectURL(url);
            } catch (e) {
                console.error('Error exportando Excel del resumen semanal:', e);
                alert('No se pudo generar el Excel. Intenta nuevamente.');
            } finally {
                if (btn) { btn.disabled = false; btn.innerHTML = textoOriginal; }
            }
        }

        let _comentarioTimers = {};
        async function guardarComentario(el) {
            const username = el.dataset.user;
            const semana = el.dataset.semana;
            const comentario = el.value;
            const key = username + '_' + semana;
            // pequeño feedback visual mientras guarda
            el.style.borderColor = '#93c5fd';
            try {
                const res = await fetchAuth('/api/horarios/comentarios', {
                    method: 'POST',
                    headers: {'Content-Type':'application/json'},
                    body: JSON.stringify({ semana, comentarios: [{ username, comentario }] })
                });
                if (res.ok) {
                    el.style.borderColor = '#86efac';
                } else {
                    el.style.borderColor = '#fca5a5';
                }
            } catch(e) {
                el.style.borderColor = '#fca5a5';
            }
            setTimeout(() => { el.style.borderColor = '#e2e8f0'; }, 1200);
        }

        function _horarioToast(texto, tipo) {
            const t = document.createElement('div');
            const bg = tipo === 'error' ? '#dc2626' : '#16a34a';
            t.style.cssText = `position:fixed;bottom:28px;left:50%;transform:translateX(-50%);background:${bg};color:white;padding:14px 28px;border-radius:50px;font-weight:700;font-size:0.95rem;box-shadow:0 4px 20px rgba(0,0,0,0.2);z-index:600;`;
            t.textContent = texto;
            document.body.appendChild(t);
            setTimeout(() => t.remove(), 4000);
        }

        async function guardarHorarios() {
            const semana = document.getElementById('semanaInput').value;
            const inputs = document.querySelectorAll('.hor-input');
            const registros = [];
            const map = {};
            inputs.forEach(inp => {
                const key = inp.dataset.user+'_'+inp.dataset.fecha;
                if (!map[key]) map[key] = {username:inp.dataset.user, fecha:inp.dataset.fecha, semana, hora_entrada:null, hora_salida:null};
                if (inp.dataset.tipo==='entrada') map[key].hora_entrada = inp.value||null;
                else map[key].hora_salida = inp.value||null;
            });
            Object.values(map).forEach(r => registros.push(r));

            const btn = document.getElementById('btnGuardarHorarios');
            const textoOriginal = btn ? btn.innerHTML : null;
            if (btn) { btn.disabled = true; btn.innerHTML = '⏳ Guardando...'; }

            try {
                const res = await fetchAuth('/api/horarios/', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({registros})});
                const data = await res.json();
                if (data.ok) {
                    delete horCache[semana]; // invalidar cache: hay cambios reales
                    limpiarHorDirty();
                    let msg = `✅ Guardado: ${data.guardados} horarios, ${data.eliminados} días libres.`;
                    if (data.notificados > 0) {
                        msg += ` 📅 Se notificó a ${data.notificados} técnico${data.notificados === 1 ? '' : 's'}.`;
                    }
                    _horarioToast(msg, 'ok');
                    cargarHorarios();
                } else {
                    _horarioToast('❌ Error al guardar el horario.', 'error');
                }
            } catch(e) {
                _horarioToast('❌ Error al guardar horarios.', 'error');
            } finally {
                if (btn) { btn.disabled = false; btn.innerHTML = textoOriginal; }
            }
        }

        // -- Importar Excel ----------------------------------------------------
        let _impPreview = null;
        let _impTecnicos = [];

        function abrirModalImportacion() {
            document.getElementById('modalImportacion').style.display = 'block';
            document.getElementById('imp-paso1').style.display = '';
            document.getElementById('imp-paso2').style.display = 'none';
            document.getElementById('impError').style.display = 'none';
            document.getElementById('impFile').value = '';
            document.getElementById('impResultado').style.display = 'none';
            _impPreview = null;
        }

        function cerrarModalImportacion() {
            document.getElementById('modalImportacion').style.display = 'none';
        }

        async function procesarExcel() {
            const semana = document.getElementById('semanaInput').value;
            if (!semana) { alert('Selecciona la semana primero.'); return; }
            const file = document.getElementById('impFile').files[0];
            if (!file) { alert('Selecciona un archivo .xlsx'); return; }

            const errEl = document.getElementById('impError');
            errEl.style.display = 'none';

            const fd = new FormData();
            fd.append('file', file);

            try {
                // Usar fetch directo (NO fetchAuth) para que el browser
                // ponga Content-Type: multipart/form-data con el boundary correcto.
                // Solo agregamos Authorization manualmente.
                const res = await fetch(`/api/horarios/importar-excel?semana=${semana}`, {
                    method: 'POST',
                    headers: { 'Authorization': 'Bearer ' + window.token },
                    body: fd
                });
                if (!res.ok) {
                    const err = await res.json().catch(()=>({}));
                    errEl.textContent = '❌ ' + (err.detail || 'Error ' + res.status + ' procesando el archivo.');
                    errEl.style.display = '';
                    return;
                }
                const data = await res.json();
                _impPreview = data;
                _impTecnicos = data.tecnicos_disponibles || [];
                renderPreview(data);
            } catch(e) {
                errEl.textContent = '❌ Error de red: ' + e.message;
                errEl.style.display = '';
            }
        }

        function renderPreview(data) {
            const tbody = document.getElementById('impTableBody');
            tbody.innerHTML = '';

            const badgeConf = {
                auto:      '<span style="background:#dcfce7;color:#166534;padding:2px 8px;border-radius:10px;font-size:.75rem;">Auto ✓</span>',
                manual:    '<span style="background:#dbeafe;color:#1d4ed8;padding:2px 8px;border-radius:10px;font-size:.75rem;">Excel</span>',
                sin_match: '<span style="background:#fee2e2;color:#dc2626;padding:2px 8px;border-radius:10px;font-size:.75rem;">Sin match ⚠</span>',
            };

            data.preview.forEach((row, idx) => {
                const diasCells = row.horarios.map(d =>
                    `<td style="padding:6px 8px;text-align:center;border-bottom:1px solid #f0f2f5;">${d.hora_entrada||'—'}</td>
                     <td style="padding:6px 8px;text-align:center;border-bottom:1px solid #f0f2f5;">${d.hora_salida||'—'}</td>`
                ).join('');

                const selectOptions = ['<option value="">-- sin asignar --</option>'].concat(
                    _impTecnicos.map(u => `<option value="${u}" ${u===row.username?'selected':''}>${u}</option>`)
                ).join('');

                tbody.innerHTML += `<tr>
                    <td style="padding:6px 12px;border-bottom:1px solid #f0f2f5;white-space:nowrap;">${row.nombre_excel}</td>
                    <td style="padding:6px 8px;border-bottom:1px solid #f0f2f5;">
                        <select id="imp-usr-${idx}" style="font-size:.8rem;padding:3px 6px;border:1px solid #d1d5db;border-radius:6px;">
                            ${selectOptions}
                        </select>
                    </td>
                    <td style="padding:6px 8px;text-align:center;border-bottom:1px solid #f0f2f5;">${badgeConf[row.confianza]||row.confianza}</td>
                    ${diasCells}
                </tr>`;
            });

            // Aviso sin match
            const avisoEl = document.getElementById('impAvisoSinMatch');
            if (data.sin_match && data.sin_match.length) {
                avisoEl.style.display = '';
                document.getElementById('impListaSinMatch').textContent = ' ' + data.sin_match.join(', ');
            } else {
                avisoEl.style.display = 'none';
            }

            document.getElementById('imp-paso1').style.display = 'none';
            document.getElementById('imp-paso2').style.display = '';
        }

        async function confirmarImportacion() {
            if (!_impPreview) return;
            const semana = _impPreview.semana;

            const registros = _impPreview.preview.map((row, idx) => {
                const username = document.getElementById('imp-usr-'+idx)?.value || '';
                return {
                    username,
                    horarios: row.horarios.map(d => ({
                        fecha:        d.fecha,
                        hora_entrada: d.hora_entrada || null,
                        hora_salida:  d.hora_salida  || null,
                    }))
                };
            }).filter(r => r.username);

            if (!registros.length) {
                alert('No hay filas con username asignado para importar.');
                return;
            }

            try {
                const res = await fetchAuth('/api/horarios/confirmar-importacion', {
                    method: 'POST',
                    headers: {'Content-Type':'application/json'},
                    body: JSON.stringify({semana, registros})
                });
                const data = await res.json();
                if (data.ok) {
                    delete horCache[semana]; // invalidar cache: hay cambios reales
                    const el = document.getElementById('impResultado');
                    let msg = `✅ Importación exitosa: ${data.guardados} horarios guardados, ${data.eliminados} eliminados.`;
                    if (data.notificados > 0) {
                        msg += ` 📅 Se notificó a ${data.notificados} técnico${data.notificados === 1 ? '' : 's'}.`;
                    }
                    el.textContent = msg;
                    el.style.display = '';
                    cargarHorarios();
                    setTimeout(() => cerrarModalImportacion(), 2500);
                } else {
                    alert('Error al confirmar importación.');
                }
            } catch(e) {
                alert('Error de red al importar: ' + e.message);
            }
        }

        // -- Registros del día -------------------------------------------------
        async function cargarRegistros() {
            const fecha = document.getElementById('fechaFiltro').value;
            try {
                const res = await fetchAuth(`/api/asistencia/registros?fecha=${fecha}`);
                if (!res.ok) { document.getElementById('tablaAsistencia').innerHTML = '<p style="color:#6b7280; padding:12px;">Sin registros para esta fecha.</p>'; return; }
                const data = await res.json();
                if (!data.length) { document.getElementById('tablaAsistencia').innerHTML = '<p style="color:#6b7280; padding:12px;">No hay registros para esta fecha.</p>'; return; }
                let html = `<table><thead><tr><th>#</th><th>Técnico</th><th>Tipo</th><th>Hora</th><th>Latitud</th><th>Longitud</th><th>Distancia</th><th>Retardo</th><th>Estado</th></tr></thead><tbody>`;
                data.forEach((r,i) => {
                    const badge = r.aprobado
                        ? '<span class="badge" style="background:#dcfce7;color:#16a34a;">✅ Dentro</span>'
                        : '<span class="badge" style="background:#fee2e2;color:#dc2626;">❌ Fuera</span>';
                    const tipo  = r.tipo === 'entrada' ? '🟢 Entrada' : r.tipo === 'salida' ? '🔴 Salida' : (r.tipo || '—');
                    const hora  = r.hora_checkin ? r.hora_checkin.slice(0,5) : '—';
                    const lat   = r.latitud   != null ? parseFloat(r.latitud).toFixed(5)   : '—';
                    const lon   = r.longitud  != null ? parseFloat(r.longitud).toFixed(5)  : '—';
                    const dist  = r.distancia_metros != null ? r.distancia_metros + ' m' : '—';
                    const ret   = r.retardo_min > 0 ? '<span style="color:#d97706;">+' + r.retardo_min + ' min</span>' : '<span style="color:#6b7280;">—</span>';
                    html += `<tr><td>${i+1}</td><td><b>${r.username||'—'}</b></td><td>${tipo}</td><td>${hora}</td><td>${lat}</td><td>${lon}</td><td>${dist}</td><td>${ret}</td><td>${badge}</td></tr>`;
                });
                html += '</tbody></table>';
                document.getElementById('tablaAsistencia').innerHTML = html;
            } catch(e) {
                document.getElementById('tablaAsistencia').innerHTML = '<p style="color:#dc2626;">Error al cargar registros.</p>';
            }
        }

        function exportarCSV() {
            const tabla = document.querySelector('#tablaAsistencia table');
            if (!tabla) return alert('No hay datos para exportar.');
            let csv = '';
            tabla.querySelectorAll('tr').forEach(row => {
                const cols = [...row.querySelectorAll('th,td')].map(c => '"'+c.innerText.replace(/"/g,'""')+'"');
                csv += cols.join(',') + String.fromCharCode(10);
            });
            const blob = new Blob([csv], {type:'text/csv'});
            const a = document.createElement('a'); a.href=URL.createObjectURL(blob);
            a.download=`asistencia_${document.getElementById('fechaFiltro').value}.csv`; a.click();
        }
    </script>
    """
    return HTMLResponse(content=pagina_con_menu("Control de Asistencia", contenido, "asistencia", icono="map-pin"))


@router.get("/app/checkin", response_class=HTMLResponse)
async def checkin_tecnico():
    contenido = """
    <script>if (window.role !== 'tecnico' && window.role !== 'admin' && window.role !== 'lider') { window.location.href = '/app/planta#tablero'; }</script>

    <style>
      /* ── Variables ── */
      :root {
        --ct-blue:       #004B87;
        --ct-blue-light: #0066BB;
        --ct-blue-dim:   #E8F0F8;
        --ct-green:      #16A34A;
        --ct-green-dim:  #DCFCE7;
        --ct-amber:      #D97706;
        --ct-amber-dim:  #FEF3C7;
        --ct-red:        #DC2626;
        --ct-red-dim:    #FEE2E2;
        --ct-bg:         #F2F1ED;
        --ct-card:       #FFFFFF;
        --ct-border:     rgba(0,0,0,0.07);
        --ct-text:       #111827;
        --ct-muted:      #6B7280;
        --ct-radius:     16px;
      }

      .ct-wrap { width:100%; max-width:460px; margin:0 auto; padding-bottom:2rem; }

      /* Greeting */
      .ct-greeting {
        background: var(--ct-blue);
        border-radius: var(--ct-radius);
        padding: 1.25rem 1.5rem;
        color: white;
        margin-bottom: 1rem;
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 12px;
      }
      .ct-greeting-left h2 { font-size:18px; font-weight:600; }
      .ct-greeting-left p  { font-size:13px; opacity:0.75; margin-top:2px; }
      .ct-greeting-time {
        font-family: 'DM Mono', monospace;
        font-size: 28px; font-weight: 500;
        letter-spacing: -1px; white-space: nowrap;
      }

      /* Today card */
      .ct-today {
        background: var(--ct-card);
        border: 1px solid var(--ct-border);
        border-radius: var(--ct-radius);
        padding: 1.25rem;
        margin-bottom: 1rem;
      }
      .ct-today-label {
        font-size:11px; font-weight:600; letter-spacing:0.08em;
        text-transform:uppercase; color:var(--ct-muted); margin-bottom:14px;
      }
      .ct-times { display:grid; grid-template-columns:1fr 1fr; gap:10px; margin-bottom:16px; }
      .ct-time-box {
        background: var(--ct-bg); border-radius:12px; padding:14px; text-align:center;
      }
      .ct-time-box .label { font-size:11px; color:var(--ct-muted); margin-bottom:6px; }
      .ct-time-box .value {
        font-family: 'DM Mono', monospace;
        font-size:24px; font-weight:500; color:var(--ct-text);
      }
      .ct-time-box .value.registered { color:var(--ct-green); }

      /* GPS pill */
      .ct-gps-pill {
        display:inline-flex; align-items:center; gap:6px;
        background:var(--ct-bg); border-radius:20px;
        padding:6px 12px; font-size:12px; color:var(--ct-muted);
        margin-bottom:16px;
      }
      .ct-gps-pill .dot {
        width:8px; height:8px; border-radius:50%;
        background:var(--ct-muted); flex-shrink:0; transition:background 0.3s;
      }
      .ct-gps-pill .dot.ok   { background:var(--ct-green); }
      .ct-gps-pill .dot.warn { background:var(--ct-amber); }
      .ct-gps-pill .dot.bad  { background:var(--ct-red); }

      /* Action buttons */
      .ct-actions { display:grid; grid-template-columns:1fr 1fr; gap:10px; }
      .ct-btn {
        padding:14px 10px; border:none; border-radius:12px;
        font-family:inherit; font-size:14px; font-weight:600;
        cursor:pointer; display:flex; align-items:center;
        justify-content:center; gap:7px;
        transition:opacity 0.15s, transform 0.1s;
      }
      .ct-btn:active { transform:scale(0.97); opacity:0.85; }
      .ct-btn-entrada { background:var(--ct-blue); color:white; }
      .ct-btn-salida  { background:var(--ct-blue-dim); color:var(--ct-blue); }
      .ct-btn:disabled { opacity:0.4; pointer-events:none; }

      /* History */
      .ct-history {
        background:var(--ct-card);
        border:1px solid var(--ct-border);
        border-radius:var(--ct-radius);
        overflow:hidden; margin-bottom:1rem;
      }
      .ct-history-header {
        padding:1rem 1.25rem 0.75rem;
        font-size:11px; font-weight:600; letter-spacing:0.08em;
        text-transform:uppercase; color:var(--ct-muted);
        border-bottom:1px solid var(--ct-border);
      }
      .ct-history-row {
        display:grid; grid-template-columns:1fr 80px 80px;
        padding:11px 1.25rem;
        border-bottom:1px solid var(--ct-border);
        align-items:center; font-size:14px;
      }
      .ct-history-row:last-child { border-bottom:none; }
      .ct-history-row .fecha { color:var(--ct-muted); font-size:13px; }
      .ct-history-row .mono  { font-family:'DM Mono',monospace; font-size:13px; font-weight:500; }
      .ct-history-row .mono.ok  { color:var(--ct-green); }
      .ct-history-row .mono.dim { color:var(--ct-muted); }

      /* Modal overlay */
      .ct-modal-overlay {
        position:fixed; inset:0;
        background:rgba(0,0,0,0.55);
        backdrop-filter:blur(4px);
        z-index:999;
        display:none; align-items:flex-end; justify-content:center;
      }
      .ct-modal-overlay.open { display:flex; }
      .ct-modal {
        background:var(--ct-card);
        border-radius:24px 24px 0 0;
        width:100%; max-width:480px;
        max-height:92vh; overflow-y:auto;
        animation:ctSlideUp 0.28s cubic-bezier(0.34,1.3,0.64,1);
      }
      @keyframes ctSlideUp {
        from { transform:translateY(60px); opacity:0; }
        to   { transform:translateY(0);    opacity:1; }
      }

      /* Progress steps */
      .ct-steps {
        display:flex; align-items:center; justify-content:center;
        gap:8px; padding:20px 24px 0;
      }
      .ct-step-dot {
        width:8px; height:8px; border-radius:50%;
        background:#E5E7EB; transition:all 0.3s;
      }
      .ct-step-dot.active  { background:var(--ct-blue); width:24px; border-radius:4px; }
      .ct-step-dot.done    { background:var(--ct-green); }

      .ct-modal-drag {
        width:40px; height:4px; background:#E5E7EB;
        border-radius:2px; margin:12px auto 0;
      }
      .ct-modal-head {
        display:flex; align-items:center; justify-content:space-between;
        padding:16px 20px 12px;
      }
      .ct-modal-head h3 { font-size:17px; font-weight:600; }
      .ct-modal-head p  { font-size:13px; color:var(--ct-muted); margin-top:2px; }
      .ct-modal-close {
        width:32px; height:32px; border-radius:50%;
        background:var(--ct-bg); border:none; cursor:pointer;
        font-size:16px; display:flex; align-items:center; justify-content:center;
        color:var(--ct-muted); flex-shrink:0;
      }
      .ct-paso { padding:0 20px 24px; }

      /* Scanner */
      .ct-scanner-wrap {
        position:relative; background:#0A1521;
        border-radius:16px; overflow:hidden; aspect-ratio:1/1;
      }
      #ct-qr-video { width:100%; height:100%; object-fit:cover; display:block; }
      .ct-scanner-frame {
        position:absolute; inset:0;
        display:flex; align-items:center; justify-content:center;
      }
      .ct-scanner-frame svg { width:65%; height:65%; opacity:0.6; }
      .ct-scan-line {
        position:absolute; left:12%; right:12%;
        height:2px;
        background:linear-gradient(90deg,transparent,#00FFCC,#00FFCC,transparent);
        animation:ctScanMove 2s ease-in-out infinite;
      }
      @keyframes ctScanMove { 0%{top:20%} 50%{top:80%} 100%{top:20%} }
      #ct-qr-status { text-align:center; font-size:13px; color:var(--ct-muted); margin-top:12px; min-height:20px; }
      .ct-qr-ok {
        background:var(--ct-green-dim); color:var(--ct-green);
        border-radius:8px; padding:8px 14px;
        font-size:13px; font-weight:500;
        text-align:center; display:none; margin-top:10px;
      }

      /* Selfie paso 2 */
      .ct-selfie-area { text-align:center; padding:10px 0 6px; }
      .ct-selfie-icon {
        width:80px; height:80px; border-radius:50%;
        background:var(--ct-blue-dim);
        display:flex; align-items:center; justify-content:center;
        margin:0 auto 16px; font-size:36px; color:var(--ct-blue);
      }
      .ct-selfie-area h4 { font-size:16px; font-weight:600; margin-bottom:6px; }
      .ct-selfie-area p  { font-size:13px; color:var(--ct-muted); line-height:1.5; }

      /* Confirm paso 3 */
      #ct-preview-img {
        width:100%; border-radius:14px; margin-bottom:14px; display:none;
        max-height:240px; object-fit:cover;
      }
      .ct-confirm-info {
        background:var(--ct-bg); border-radius:12px;
        padding:14px; margin-bottom:16px;
        display:grid; grid-template-columns:1fr 1fr; gap:10px;
      }
      .ct-confirm-info .item .k { font-size:11px; color:var(--ct-muted); text-transform:uppercase; letter-spacing:0.05em; }
      .ct-confirm-info .item .v { font-size:14px; font-weight:600; margin-top:2px; }

      /* Modal button */
      .ct-modal-btn {
        width:100%; padding:15px; border:none; border-radius:12px;
        background:var(--ct-blue); color:white;
        font-family:inherit; font-size:15px; font-weight:600;
        cursor:pointer; display:flex; align-items:center;
        justify-content:center; gap:8px;
        transition:opacity 0.15s, transform 0.1s;
      }
      .ct-modal-btn:active  { transform:scale(0.98); opacity:0.9; }
      .ct-modal-btn:disabled { opacity:0.4; pointer-events:none; }
      .ct-modal-btn.success { background:var(--ct-green); }

      /* Toast */
      .ct-toast {
        position:fixed; bottom:80px; left:50%; transform:translateX(-50%) translateY(20px);
        background:#111; color:white; border-radius:12px;
        padding:12px 20px; font-size:14px; font-weight:500;
        white-space:nowrap; opacity:0; pointer-events:none;
        transition:all 0.3s; z-index:1100;
      }
      .ct-toast.show { opacity:1; transform:translateX(-50%) translateY(0); }
      .ct-toast.green { background:var(--ct-green); }
      .ct-toast.red   { background:var(--ct-red); }

      /* Banner de alerta de horario actualizado */
      .ct-horario-banner {
        display:none;
        align-items:center; gap:12px;
        background:#eff6ff; border:1px solid #bfdbfe; color:#1e40af;
        border-radius:14px; padding:14px 16px; margin-bottom:16px;
        font-size:14px; line-height:1.4;
      }
      .ct-horario-banner.show { display:flex; }
      .ct-horario-banner .ct-hb-icon { font-size:22px; flex-shrink:0; }
      .ct-horario-banner .ct-hb-text { flex:1; }
      .ct-horario-banner .ct-hb-close {
        background:none; border:none; color:#1e40af; font-size:18px;
        cursor:pointer; padding:4px 8px; flex-shrink:0; opacity:.7;
      }
      .ct-horario-banner .ct-hb-close:hover { opacity:1; }
    </style>

    <div class="ct-wrap">

      <!-- Alerta: tu horario cambió -->
      <div class="ct-horario-banner" id="ctHorarioBanner">
        <span class="ct-hb-icon">📅</span>
        <span class="ct-hb-text" id="ctHorarioBannerTexto">Tu horario fue actualizado.</span>
        <button class="ct-hb-close" onclick="_ctCerrarAlertaHorario()" title="Entendido">✕</button>
      </div>


      <!-- Saludo / hora -->
      <div class="ct-greeting">
        <div class="ct-greeting-left">
          <h2 id="ct-saludo">Hola 👋</h2>
          <p id="ct-fecha">—</p>
        </div>
        <div class="ct-greeting-time" id="ct-hora-actual">--:--</div>
      </div>

      <!-- Turno de hoy -->
      <div class="ct-today">
        <div class="ct-today-label">Turno de hoy</div>
        <div class="ct-times">
          <div class="ct-time-box">
            <div class="label">↪ Entrada</div>
            <div class="value" id="p-hora-entrada">--:--</div>
          </div>
          <div class="ct-time-box">
            <div class="label">↩ Salida</div>
            <div class="value" id="p-hora-salida">--:--</div>
          </div>
        </div>

        <div class="ct-gps-pill">
          <div class="dot" id="ct-gps-dot"></div>
          <span id="ct-gps-label">Obteniendo ubicación...</span>
        </div>

        <div class="ct-actions">
          <button class="ct-btn ct-btn-entrada" onclick="abrirModalQR('entrada')">
            ↪ Entrada
          </button>
          <button class="ct-btn ct-btn-salida" onclick="abrirModalQR('salida')">
            ↩ Salida
          </button>
        </div>
      </div>

      <!-- Historial reciente -->
      <div class="ct-history">
        <div class="ct-history-header">📋 Historial reciente</div>
        <div id="ct-historial-body">
          <div style="padding:20px;text-align:center;color:var(--ct-muted);font-size:13px;">Cargando...</div>
        </div>
      </div>

    </div>

    <!-- ===== MODAL 3 PASOS ===== -->
    <div class="ct-modal-overlay" id="ct-modal-overlay">
      <div class="ct-modal">
        <div class="ct-modal-drag"></div>

        <div class="ct-steps">
          <div class="ct-step-dot active" id="dot1"></div>
          <div class="ct-step-dot" id="dot2"></div>
          <div class="ct-step-dot" id="dot3"></div>
        </div>

        <div class="ct-modal-head">
          <div>
            <h3 id="ct-modal-title">Escanear QR</h3>
            <p id="ct-modal-subtitle">Apunta la cámara al código QR</p>
          </div>
          <button class="ct-modal-close" onclick="cerrarModalQR()">✕</button>
        </div>

        <!-- Paso 1: QR Scanner -->
        <div id="ct-paso1" class="ct-paso">
          <div class="ct-scanner-wrap">
            <video id="ct-qr-video" playsinline autoplay muted></video>
            <canvas id="ct-qr-canvas" style="display:none;"></canvas>
            <div class="ct-scanner-frame">
              <svg viewBox="0 0 200 200" fill="none" xmlns="http://www.w3.org/2000/svg">
                <path d="M20 60V20H60" stroke="white" stroke-width="6" stroke-linecap="round"/>
                <path d="M140 20H180V60" stroke="white" stroke-width="6" stroke-linecap="round"/>
                <path d="M180 140V180H140" stroke="white" stroke-width="6" stroke-linecap="round"/>
                <path d="M60 180H20V140" stroke="white" stroke-width="6" stroke-linecap="round"/>
              </svg>
            </div>
            <div class="ct-scan-line"></div>
          </div>
          <div id="ct-qr-status">Buscando código QR...</div>
          <div class="ct-qr-ok" id="ct-qr-result">✅ QR válido detectado</div>
        </div>

        <!-- Paso 2: Selfie -->
        <div id="ct-paso2" class="ct-paso" style="display:none;">
          <div class="ct-selfie-area">
            <div class="ct-selfie-icon">📸</div>
            <h4>Confirma tu identidad</h4>
            <p>Toma una foto para verificar<br>que eres tú quien registra la asistencia</p>
          </div>
          <div style="height:16px;"></div>
          <button class="ct-modal-btn" onclick="ct_lanzarFotoConfirmacion()">
            📷 Tomar selfie
          </button>
          <input type="file" id="ct-input-selfie" accept="image/*" capture="user"
                 style="display:none;" onchange="ct_onSelfieSeleccionada(this)">
        </div>

        <!-- Paso 3: Confirmar -->
        <div id="ct-paso3" class="ct-paso" style="display:none;">
          <img id="ct-preview-img" alt="Selfie">
          <div class="ct-confirm-info">
            <div class="item"><div class="k">Tipo</div><div class="v" id="ct-paso3-tipo">—</div></div>
            <div class="item"><div class="k">Hora</div><div class="v" id="ct-paso3-hora">—</div></div>
            <div class="item"><div class="k">GPS</div><div class="v" id="ct-paso3-gps">—</div></div>
            <div class="item"><div class="k">Usuario</div><div class="v" id="ct-paso3-user">—</div></div>
          </div>
          <button id="ct-btn-confirmar" class="ct-modal-btn" onclick="ct_confirmarRegistro()">
            ✅ Confirmar registro
          </button>
        </div>

      </div>
    </div>

    <!-- Toast -->
    <div class="ct-toast" id="ct-toast"></div>

    <script src="https://cdn.jsdelivr.net/npm/jsqr@1.4.0/dist/jsQR.js"></script>
    <script>
    // ── Estado global ──────────────────────────────────────────────────────────
    var _ctTipo        = null;   // 'entrada' | 'salida'
    var _ctStream      = null;   // MediaStream de la cámara
    var _ctScanLoop    = null;   // setInterval del scanner
    var _ctSelfieB64   = null;   // foto base64
    var _ctGeocoords   = null;   // { lat, lon, accuracy }
    var _ctGpsWatchId  = null;   // watchPosition ID para limpiar al salir
    var _ctGpsErr      = null;   // código de error GPS de la última lectura (1 = permiso denegado)
    var _ctGeocerca    = null;   // { lat_fija, lon_fija, radio_metros }
    var CT_GPS_MAX_ACC = 50;     // metros; mismo límite que valida el servidor

    // ── Toast ──────────────────────────────────────────────────────────────────
    function ctToast(msg, type) {
      var t = document.getElementById('ct-toast');
      t.textContent = msg;
      t.className = 'ct-toast show ' + (type || '');
      setTimeout(function() { t.className = 'ct-toast'; }, 3200);
    }

    // ── Hora / Saludo ──────────────────────────────────────────────────────────
    function _ctActualizarHora() {
      var hora = new Intl.DateTimeFormat('es-MX', { timeZone:'America/Tijuana', hour:'2-digit', minute:'2-digit', hour12:false }).format(new Date());
      var el = document.getElementById('ct-hora-actual');
      if (el) el.textContent = hora;
    }
    setInterval(_ctActualizarHora, 15000);
    _ctActualizarHora();

    (function() {
      var ahora = new Date();
      var fechaEl = document.getElementById('ct-fecha');
      if (fechaEl) fechaEl.textContent = ahora.toLocaleDateString('es-MX', { weekday:'long', day:'numeric', month:'long' });
      var h = parseInt(new Date().toLocaleString('es-MX', { timeZone:'America/Tijuana', hour:'numeric', hour12:false }));
      var saludo = h < 12 ? '¡Buenos días 👋' : h < 19 ? '¡Buenas tardes 👋' : '¡Buenas noches 👋';
      var saludoEl = document.getElementById('ct-saludo');
      if (saludoEl) saludoEl.textContent = saludo;
    })();

    // ── Carga de datos ─────────────────────────────────────────────────────────
    async function _ctCargarHorarioHoy() {
      try {
        var hoy = new Intl.DateTimeFormat('en-CA', { timeZone:'America/Tijuana' }).format(new Date());
        var username = window.username || '';
        var res = await window.fetchAuth('/api/horarios/hoy?username=' + username + '&fecha=' + hoy);
        var data = await res.json();
        var h = data.horario || {};
        var eEl = document.getElementById('p-hora-entrada');
        var sEl = document.getElementById('p-hora-salida');
        if (h.hora_entrada) { eEl.textContent = h.hora_entrada.slice(0,5); eEl.classList.add('registered'); }
        if (h.hora_salida)  { sEl.textContent = h.hora_salida.slice(0,5);  sEl.classList.add('registered'); }
      } catch(e) {}
    }

    async function _ctCargarHistorial() {
      try {
        var res = await window.fetchAuth('/api/horarios/mios');
        var data = await res.json();
        var body = document.getElementById('ct-historial-body');
        if (!data || data.length === 0) {
          body.innerHTML = '<div style="padding:20px;text-align:center;color:var(--ct-muted);font-size:13px;">Sin registros recientes</div>';
          return;
        }
        body.innerHTML = data.slice(0, 7).map(function(h) {
          var entrada = h.hora_entrada ? '<span class="mono ok">' + h.hora_entrada.slice(0,5) + '</span>' : '<span class="mono dim">—</span>';
          var salida  = h.hora_salida  ? '<span class="mono ok">' + h.hora_salida.slice(0,5)  + '</span>' : '<span class="mono dim">—</span>';
          return '<div class="ct-history-row"><span class="fecha">' + h.fecha + '</span>' + entrada + salida + '</div>';
        }).join('');
      } catch(e) {}
    }

    // ── Alerta de horario actualizado (in-app, persiste hasta que se cierre) ──
    var _ctAlertasHorarioIds = [];

    async function _ctCargarAlertaHorario() {
      try {
        var res = await window.fetchAuth('/api/horarios/alertas');
        var alertas = await res.json();
        if (!alertas || !alertas.length) return;
        _ctAlertasHorarioIds = alertas.map(function(a){ return a.id; });
        var semanas = alertas.map(function(a){ return a.semana; })
          .filter(function(v,i,arr){ return arr.indexOf(v)===i; });
        var texto = semanas.length === 1
          ? 'Tu horario para la semana del ' + semanas[0] + ' fue actualizado.'
          : 'Tu horario fue actualizado para ' + semanas.length + ' semanas.';
        document.getElementById('ctHorarioBannerTexto').textContent = texto;
        document.getElementById('ctHorarioBanner').classList.add('show');
      } catch(e) {}
    }

    async function _ctCerrarAlertaHorario() {
      document.getElementById('ctHorarioBanner').classList.remove('show');
      if (!_ctAlertasHorarioIds.length) return;
      try {
        await window.fetchAuth('/api/horarios/alertas/marcar-visto', {
          method: 'POST',
          headers: {'Content-Type':'application/json'},
          body: JSON.stringify({ ids: _ctAlertasHorarioIds })
        });
      } catch(e) {}
      _ctAlertasHorarioIds = [];
    }

    _ctCargarAlertaHorario();

    // ── Geocerca ───────────────────────────────────────────────────────────────
    async function _ctCargarGeocerca() {
      // 1. Primero intentar parámetros URL (QR dinámico del admin)
      var params = new URLSearchParams(window.location.search);
      if (params.has('lat') && params.has('lon') && params.has('radio')) {
        _ctGeocerca = {
          lat_fija:    parseFloat(params.get('lat')),
          lon_fija:    parseFloat(params.get('lon')),
          radio_metros: parseInt(params.get('radio'))
        };
        return;
      }
      // 2. Sin parámetros: cargar del servidor (QR fijo impreso)
      try {
        var res = await window.fetchAuth('/api/asistencia/configuracion');
        if (res.ok) _ctGeocerca = await res.json();
      } catch(e) {}
    }

    // ── GPS badge ──────────────────────────────────────────────────────────────
    function _ctGPSBadge(accuracy) {
      var dot   = document.getElementById('ct-gps-dot');
      var label = document.getElementById('ct-gps-label');
      if (!dot) return;
      if (accuracy <= 50) {
        dot.className = 'dot ok';
        label.textContent = 'Ubicación precisa (±' + Math.round(accuracy) + 'm)';
      } else if (accuracy <= 120) {
        dot.className = 'dot warn';
        label.textContent = 'Ubicación aceptable (±' + Math.round(accuracy) + 'm)';
      } else {
        dot.className = 'dot bad';
        label.textContent = 'Señal GPS débil (±' + Math.round(accuracy) + 'm)';
      }
    }

    // ── GPS: se pide una ubicación NUEVA en cada registro ──────────────────────
    function _ctDetenerGPS() {
      if (_ctGpsWatchId !== null && navigator.geolocation) {
        navigator.geolocation.clearWatch(_ctGpsWatchId);
      }
      _ctGpsWatchId = null;
    }

    function _ctOnGPSUpdate(pos) {
      _ctGpsErr = null;
      var acc = pos.coords.accuracy;
      // Dentro de esta captura, conservar la lectura más precisa
      if (!_ctGeocoords || acc < _ctGeocoords.accuracy) {
        _ctGeocoords = { lat: pos.coords.latitude, lon: pos.coords.longitude, accuracy: acc, ts: pos.timestamp };
      }
      _ctGPSBadge(_ctGeocoords.accuracy);
      // Con buena precisión, cancelar el watch para ahorrar batería
      if (_ctGeocoords.accuracy <= CT_GPS_MAX_ACC) _ctDetenerGPS();
    }

    function _ctOnGPSError(err) {
      _ctGpsErr = err.code;
      var dot   = document.getElementById('ct-gps-dot');
      var label = document.getElementById('ct-gps-label');
      if (dot)   dot.className   = 'dot bad';
      if (label) label.textContent = err.code === 1 ? 'Sin permiso de ubicación' : 'GPS no disponible';
      // Permiso denegado con el modal abierto: no se puede registrar asistencia
      var overlay = document.getElementById('ct-modal-overlay');
      if (err.code === 1 && overlay && overlay.classList.contains('open')) {
        cerrarModalQR();
        ctToast('❌ Debes permitir el acceso a tu ubicación para registrar asistencia', 'red');
      }
    }

    // Inicia una captura de GPS desde cero. Descarta cualquier lectura previa
    // para que nunca se reutilice una ubicación de un registro anterior.
    function _ctIniciarGPS() {
      _ctDetenerGPS();
      _ctGeocoords = null;
      _ctGpsErr    = null;
      var dot   = document.getElementById('ct-gps-dot');
      var label = document.getElementById('ct-gps-label');
      if (dot)   dot.className = 'dot';
      if (label) label.textContent = 'Obteniendo ubicación...';
      if (!navigator.geolocation) {
        _ctGpsErr = 0;
        if (dot)   dot.className = 'dot bad';
        if (label) label.textContent = 'GPS no disponible en este dispositivo';
        return;
      }
      var opts = { enableHighAccuracy: true, timeout: 15000, maximumAge: 0 };
      navigator.geolocation.getCurrentPosition(_ctOnGPSUpdate, _ctOnGPSError, opts);
      _ctGpsWatchId = navigator.geolocation.watchPosition(_ctOnGPSUpdate, _ctOnGPSError, opts);
    }

    // ── Init ───────────────────────────────────────────────────────────────────
    document.addEventListener('DOMContentLoaded', function() {
      _ctCargarHorarioHoy();
      _ctCargarHistorial();

      // Deshabilitar botones hasta que la geocerca esté lista
      var btnE = document.querySelector('.ct-btn-entrada');
      var btnS = document.querySelector('.ct-btn-salida');
      if (btnE) btnE.disabled = true;
      if (btnS) btnS.disabled = true;

      _ctCargarGeocerca().then(function() {
        if (_ctGeocerca) {
          if (btnE) btnE.disabled = false;
          if (btnS) btnS.disabled = false;
        } else {
          var gpsLabel = document.getElementById('ct-gps-label');
          if (gpsLabel) gpsLabel.textContent = '⚠️ Sin configuración de geocerca';
        }
      });

      // Lectura inicial para mostrar el estado del GPS en la tarjeta.
      // Cada registro vuelve a pedir una ubicación nueva (ver abrirModalQR).
      _ctIniciarGPS();
    });

    // ── Modal QR ───────────────────────────────────────────────────────────────
    function abrirModalQR(tipo) {
      _ctTipo      = tipo;
      _ctSelfieB64 = null;

      var label = tipo === 'entrada' ? 'Entrada' : 'Salida';
      document.getElementById('ct-modal-overlay').classList.add('open');

      // Validación GPS: en cada intento de registro se descarta la ubicación
      // anterior y se pide una nueva (si el permiso está pendiente o se negó,
      // el navegador vuelve a preguntar / se avisa al usuario).
      _ctIniciarGPS();

      // Si la geocerca ya está cargada (QR fijo del PDF o QR dinámico con params URL)
      // → saltar el scanner y ir directo a selfie
      if (_ctGeocerca) {
        _ctIrPaso(2);
        document.getElementById('ct-modal-title').textContent    = 'Foto de verificación — ' + label;
        document.getElementById('ct-modal-subtitle').textContent = 'Toma una selfie para verificar tu identidad';
      } else {
        // Geocerca aún no cargada → mostrar scanner QR
        _ctIrPaso(1);
        document.getElementById('ct-modal-title').textContent    = 'Escanear QR — ' + label;
        document.getElementById('ct-modal-subtitle').textContent = 'Apunta la cámara al código QR';
        _ctIniciarScanner();
      }
    }

    function cerrarModalQR() {
      document.getElementById('ct-modal-overlay').classList.remove('open');
      _ctDetenerCamara();
      // Liberar el watchPosition al cerrar el modal
      _ctDetenerGPS();
    }

    // ── Paso 1: Scanner QR ─────────────────────────────────────────────────────
    function _ctIniciarScanner() {
      document.getElementById('ct-qr-status').textContent = 'Solicitando cámara...';
      document.getElementById('ct-qr-result').style.display = 'none';

      navigator.mediaDevices.getUserMedia({ video: { facingMode: 'environment' } })
        .then(function(stream) {
          _ctStream = stream;
          var video = document.getElementById('ct-qr-video');
          video.srcObject = stream;
          video.play();
          document.getElementById('ct-qr-status').textContent = '🔍 Apunta al código QR...';
          _ctScanLoop = setInterval(_ctEscanearFrame, 300);
        })
        .catch(function() {
          // Si no hay cámara, intentar con parámetros de URL o geocerca cargada
          document.getElementById('ct-qr-status').textContent = '⚠️ Sin cámara — usando configuración del servidor';
          if (_ctGeocerca) {
            setTimeout(function() {
              document.getElementById('ct-qr-result').style.display = 'block';
              document.getElementById('ct-qr-result').textContent = '✅ Geocerca cargada correctamente';
              setTimeout(function() { _ctIrPaso(2); }, 900);
            }, 600);
          } else {
            document.getElementById('ct-qr-status').textContent = '❌ No hay cámara ni configuración. Recarga la página.';
          }
        });
    }

    function _ctEscanearFrame() {
      var video  = document.getElementById('ct-qr-video');
      var canvas = document.getElementById('ct-qr-canvas');
      if (!video || video.readyState !== video.HAVE_ENOUGH_DATA) return;
      canvas.width  = video.videoWidth;
      canvas.height = video.videoHeight;
      var ctx = canvas.getContext('2d');
      ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
      var imageData = ctx.getImageData(0, 0, canvas.width, canvas.height);
      var code = jsQR(imageData.data, imageData.width, imageData.height);
      if (!code) return;

      // QR detectado — parsear
      clearInterval(_ctScanLoop);
      try {
        var url = new URL(code.data);
        var p   = url.searchParams;
        var lat  = parseFloat(p.get('lat'));
        var lon  = parseFloat(p.get('lon'));
        var rad  = parseInt(p.get('radio'));
        if (isNaN(lat) || isNaN(lon)) throw new Error('sin coordenadas');
        _ctGeocerca = { lat_fija: lat, lon_fija: lon, radio_metros: rad };
        document.getElementById('ct-qr-result').style.display = 'block';
        document.getElementById('ct-qr-status').textContent   = '✅ QR reconocido';
        _ctDetenerCamara();
        setTimeout(function() { _ctIrPaso(2); }, 700);
      } catch(e) {
        document.getElementById('ct-qr-status').textContent = '❌ QR no reconocido. Intenta de nuevo.';
        _ctScanLoop = setInterval(_ctEscanearFrame, 300);
      }
    }

    // ── Paso 2: Selfie ─────────────────────────────────────────────────────────
    function ct_lanzarFotoConfirmacion() {
      document.getElementById('ct-input-selfie').click();
    }

    function ct_onSelfieSeleccionada(input) {
      if (!input.files || !input.files[0]) return;
      var file = input.files[0];
      // Comprimir con Canvas antes de guardar — máx 800px, calidad 0.65 (~150KB)
      var blobURL = URL.createObjectURL(file);
      var tempImg = new Image();
      tempImg.onload = function() {
        URL.revokeObjectURL(blobURL);
        var MAX = 800;
        var w = tempImg.width, h = tempImg.height;
        if (w > MAX || h > MAX) {
          var ratio = Math.min(MAX / w, MAX / h);
          w = Math.round(w * ratio);
          h = Math.round(h * ratio);
        }
        var canvas = document.createElement('canvas');
        canvas.width = w; canvas.height = h;
        canvas.getContext('2d').drawImage(tempImg, 0, 0, w, h);
        _ctSelfieB64 = canvas.toDataURL('image/jpeg', 0.65);
        _ctMostrarPaso3();
      };
      tempImg.onerror = function() {
        // Fallback: usar FileReader directo si canvas falla
        var reader = new FileReader();
        reader.onload = function(e) { _ctSelfieB64 = e.target.result; _ctMostrarPaso3(); };
        reader.readAsDataURL(file);
      };
      tempImg.src = blobURL;
    }

    function _ctMostrarPaso3() {
        _ctIrPaso(3);
        var img = document.getElementById('ct-preview-img');
        img.src = _ctSelfieB64;
        img.style.display = 'block';
        var hora = new Intl.DateTimeFormat('es-MX', { timeZone:'America/Tijuana', hour:'2-digit', minute:'2-digit', hour12:false }).format(new Date());
        document.getElementById('ct-paso3-tipo').textContent = _ctTipo === 'entrada' ? 'Entrada' : 'Salida';
        document.getElementById('ct-paso3-hora').textContent = hora;
        document.getElementById('ct-paso3-user').textContent = window.username || '—';
        if (_ctGeocoords) {
          document.getElementById('ct-paso3-gps').textContent = '±' + Math.round(_ctGeocoords.accuracy || 0) + 'm';
        } else {
          document.getElementById('ct-paso3-gps').textContent = 'Se verifica al confirmar';
        }
    }

    // ── GPS: captura NUEVA al confirmar (nunca reutiliza lecturas previas) ─────
    // Espera hasta timeoutMs a una lectura con precisión <= CT_GPS_MAX_ACC; si
    // no la logra, entrega la mejor de ESTA captura. Rechaza (reject) con
    // { code, message } si no hay permiso, no hay GPS o no llegó ninguna lectura.
    function _ctCapturarGPSFresco(timeoutMs) {
      return new Promise(function(resolve, reject) {
        if (!navigator.geolocation) {
          reject({ code: 0, message: 'Tu dispositivo no soporta geolocalización.' });
          return;
        }
        _ctDetenerGPS();   // detener cualquier watch previo
        var best = null, lastErr = null, done = false, watchId = null, timer = null;

        function terminar(fn, valor) {
          if (done) return;
          done = true;
          clearTimeout(timer);
          if (watchId !== null) navigator.geolocation.clearWatch(watchId);
          fn(valor);
        }

        function onPos(pos) {
          var c = { lat: pos.coords.latitude, lon: pos.coords.longitude,
                    accuracy: pos.coords.accuracy, ts: pos.timestamp };
          if (!best || c.accuracy < best.accuracy) best = c;
          _ctGPSBadge(best.accuracy);
          if (best.accuracy <= CT_GPS_MAX_ACC) terminar(resolve, best);
        }

        function onErr(err) {
          lastErr = err;
          // Permiso denegado: no tiene sentido seguir esperando
          if (err.code === 1) {
            terminar(reject, { code: 1, message: 'Debes permitir el acceso a tu ubicación para registrar asistencia.' });
          }
        }

        timer = setTimeout(function() {
          if (best) { terminar(resolve, best); }
          else {
            terminar(reject, { code: lastErr ? lastErr.code : 3,
                               message: 'No se pudo obtener tu ubicación GPS. Verifica que el GPS esté activo e inténtalo de nuevo.' });
          }
        }, timeoutMs);

        var opts = { enableHighAccuracy: true, timeout: timeoutMs, maximumAge: 0 };
        navigator.geolocation.getCurrentPosition(onPos, onErr, opts);
        watchId = navigator.geolocation.watchPosition(onPos, onErr, opts);
      });
    }

    // ── Paso 3: Confirmar ──────────────────────────────────────────────────────
    async function ct_confirmarRegistro() {
      var btn = document.getElementById('ct-btn-confirmar');
      btn.disabled = true;
      btn.textContent = '⏳ Verificando ubicación GPS...';

      // Validación GPS en cada registro: lectura nueva, sin usar la de la carga
      // de la página ni la de un registro anterior.
      var gps;
      try {
        gps = await _ctCapturarGPSFresco(15000);
      } catch (e) {
        ctToast('❌ ' + ((e && e.message) || 'No se pudo obtener tu ubicación GPS.'), 'red');
        _ctGpsErr = e && e.code;
        btn.disabled = false;
        btn.textContent = '✅ Confirmar registro';
        return;
      }
      _ctGeocoords = gps;
      document.getElementById('ct-paso3-gps').textContent = '±' + Math.round(gps.accuracy || 0) + 'm';

      // Pre-chequeo de precisión para no enviar la selfie si el servidor la va a rechazar
      if (!gps.accuracy || gps.accuracy > CT_GPS_MAX_ACC) {
        ctToast('❌ Precisión GPS baja (±' + Math.round(gps.accuracy || 0) + 'm, máximo ' + CT_GPS_MAX_ACC +
                'm). Sal a un lugar más despejado e inténtalo de nuevo.', 'red');
        btn.disabled = false;
        btn.textContent = '✅ Confirmar registro';
        return;
      }

      btn.textContent = '⏳ Enviando...';

      // Antigüedad de la lectura al momento de enviar (el servidor la valida)
      var gpsEdadSeg = Math.max(0, (Date.now() - gps.ts) / 1000);

      try {
        var res = await window.fetchAuth('/api/asistencia/registrar', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            tipo:         _ctTipo,
            lat:          gps.lat,
            lon:          gps.lon,
            accuracy:     gps.accuracy,
            gps_edad_seg: gpsEdadSeg,
            foto_base64:  _ctSelfieB64 || null
          })
        });
        var data = await res.json();

        if (res.ok && data.ok) {
          btn.textContent = '✅ ¡Registrado!';
          btn.classList.add('success');
          ctToast(data.mensaje || '✅ Asistencia registrada', 'green');
          // Actualizar horario de hoy en la tarjeta
          _ctCargarHorarioHoy();
          _ctCargarHistorial();
          setTimeout(function() { cerrarModalQR(); }, 1500);
        } else {
          var detalle = data.detail || {};
          var msg = (typeof detalle === 'string') ? detalle : (detalle.mensaje || JSON.stringify(detalle));
          ctToast('❌ ' + msg, 'red');
          btn.disabled = false;
          btn.textContent = '✅ Confirmar registro';
        }
      } catch(e) {
        ctToast('❌ Error de conexión. Intenta de nuevo.', 'red');
        btn.disabled = false;
        btn.textContent = '✅ Confirmar registro';
      }
    }

    // ── Navegación pasos ───────────────────────────────────────────────────────
    function _ctIrPaso(n) {
      [1,2,3].forEach(function(i) {
        document.getElementById('ct-paso' + i).style.display = i === n ? 'block' : 'none';
        var dot = document.getElementById('dot' + i);
        dot.className = 'ct-step-dot' + (i < n ? ' done' : i === n ? ' active' : '');
      });
      var titulos = ['Escanear QR', 'Foto de verificación', 'Confirmar registro'];
      var subtitulos = ['Apunta la cámara al código QR', 'Toma una selfie para verificar tu identidad', 'Revisa los datos y confirma'];
      document.getElementById('ct-modal-title').textContent    = titulos[n-1];
      document.getElementById('ct-modal-subtitle').textContent = subtitulos[n-1];
    }

    function _ctDetenerCamara() {
      if (_ctScanLoop) { clearInterval(_ctScanLoop); _ctScanLoop = null; }
      if (_ctStream)   { _ctStream.getTracks().forEach(function(t){ t.stop(); }); _ctStream = null; }
    }
    </script>
    """
    return HTMLResponse(content=pagina_con_menu("Registrar Asistencia", contenido, "checkin", icono="map-pin"))
