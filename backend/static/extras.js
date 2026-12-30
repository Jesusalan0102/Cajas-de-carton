/* Documentos, muestras, avisos, QR y cola de fotos sin señal */
const abrir = async (tipo, id) => {
  const r = await fetchAuth(`/api/cajas/documento/${tipo}/${id}`);
  if (!r.ok) return aviso('No hay datos para ese documento', true);
  modal('<button class="b" id="impr">Imprimir o guardar PDF</button><iframe id="doc" style="width:100%;height:60vh;background:#fff"></iframe>');
  $('#doc').srcdoc = await r.text();
  $('#impr').onclick = () => $('#doc').contentWindow.print();
};

VISTAS.documentos = async raiz => {
  raiz.innerHTML = `<div class="tarjeta"><h3>Documentos, muestras y etiquetas</h3>
    <p><select id="dt"><option value="cotizacion">Cotización</option><option value="orden">Orden de producción</option><option value="remision">Remisión (ID de embarque)</option>
    <option value="certificado">Certificado (ID de orden)</option><option value="muestra">Enlace de muestra (ID de producto)</option><option value="qr">Etiqueta QR (ID de orden)</option></select>
    <input id="di" type="number" min="1" placeholder="ID"> <button class="b" id="dv">Generar</button></p></div>`;
  $('#dv').onclick = async () => {
    const t = $('#dt').value, id = Number($('#di').value);
    if (!id) return aviso('Escribe el ID', true);
    try {
      if (t === 'muestra') {
        const r = await api(`muestras/${id}/enlace`, 'POST', {});
        modal(`<p>Envía este enlace al cliente (vence en 15 días):</p><input style="width:100%" readonly value="${location.origin + r.url}">`);
      } else if (t === 'qr') {
        modal('<div id="qr" style="background:#fff;padding:16px;width:max-content"></div><button class="b" onclick="print()">Imprimir</button>');
        const s = document.createElement('script'); s.src = 'https://cdnjs.cloudflare.com/ajax/libs/qrcodejs/1.0.0/qrcode.min.js';
        s.onload = () => new QRCode($('#qr'), `${location.origin}/app/planta?op=${id}#documentos`);
        document.head.appendChild(s);
      } else await abrir(t, id);
    } catch (err) { aviso(err.message, true); }
  };
  const op = Number(new URLSearchParams(location.search).get('op'));
  if (op) { await abrir('orden', op); }
};

async function revisarAvisos() {
  try {
    const l = await api('avisos');
    let b = document.getElementById('campana');
    if (!b) { b = Object.assign(document.createElement('button'), { id: 'campana', className: 'b' }); b.style.cssText = 'position:fixed;right:16px;bottom:16px;z-index:40'; document.body.appendChild(b); }
    b.hidden = !l.length; b.textContent = `Avisos (${l.length})`;
    b.onclick = () => modal(`<h2>Avisos</h2>${l.map(x => `<p>${e(x)}</p>`).join('')}`);
  } catch (err) { /* sin señal: se reintenta */ }
}
setTimeout(revisarAvisos, 2000); setInterval(revisarAvisos, 60000);

/* Cola de fotos cuando no hay señal (IndexedDB) */
const bd = () => new Promise((ok, mal) => { const r = indexedDB.open('cola', 1); r.onupgradeneeded = () => r.result.createObjectStore('fotos', { autoIncrement: true }); r.onsuccess = () => ok(r.result); r.onerror = mal; });
const tx = async (modo, f) => { const d = await bd(); return new Promise(ok => { const t = d.transaction('fotos', modo), r = f(t.objectStore('fotos')); t.oncomplete = () => ok(r.result); }); };
const apiRed = api;
api = async (ruta, metodo, cuerpo) => {
  try { return await apiRed(ruta, metodo, cuerpo); } catch (err) {
    if (ruta !== 'adjuntos' || !(err instanceof TypeError)) throw err;
    await tx('readwrite', s => s.add({ usuario: window.username, campos: [...cuerpo.entries()] }));
    throw new Error('Sin señal: la foto quedó guardada y se enviará al reconectar');
  }
};
async function enviarCola() {
  for (const k of await tx('readonly', s => s.getAllKeys())) {
    const x = await tx('readonly', s => s.get(k));
    if (x.usuario !== window.username) continue;
    const fd = new FormData(); x.campos.forEach(([n, v]) => fd.append(n, v));
    try { await apiRed('adjuntos', 'POST', fd); await tx('readwrite', s => s.delete(k)); aviso('Foto pendiente enviada'); } catch (err) { return; }
  }
}
addEventListener('online', enviarCola); setTimeout(enviarCola, 3000);
if ('serviceWorker' in navigator) navigator.serviceWorker.register('/sw.js');
