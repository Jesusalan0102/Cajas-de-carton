/* Galería de evidencias (sustituye a la ventana de fotos) */
verFotos = async function (entidad, id) {
  const lista = await api(`evidencias/${entidad}/${id}`);
  const secciones = ['material', 'ajuste', 'proceso', 'terminado'];
  const jefe = ['admin', 'lider', 'calidad'].includes(window.role);
  modal(`<h2 style="margin-top:0">Evidencias (${lista.length})</h2>
    <label>Sección <select id="evSec">${secciones.map(s => `<option ${s === 'proceso' ? 'selected' : ''}>${s}</option>`).join('')}</select></label>
    <div id="evZona" style="border:2px dashed var(--border-color);border-radius:12px;padding:14px;margin:10px 0">
      Arrastra, pega o elige fotos y videos <input type="file" id="evArch" multiple accept="image/*,video/*"></div>
    <div id="evVisor"></div>
    <div id="evNav">${lista.length ? '<button class="b sec" id="evAnt">‹</button> <span id="evInfo"></span> <button class="b sec" id="evSig">›</button>' : 'Sin evidencias.'}
      ${jefe && lista.length ? '<button class="b mal" id="evDel">Borrar</button> <button class="b sec" id="evZip">Descargar ZIP</button>' : ''}</div>`);
  const bajar = async url => { const r = await fetchAuth('/api/cajas/evidencias/' + url); if (!r.ok) throw new Error('No se pudo descargar'); return URL.createObjectURL(await r.blob()); };
  let i = 0;
  const ver = async () => {
    const f = lista[i]; if (!f) return;
    const el = document.createElement(f.mime.startsWith('video') ? 'video' : 'img');
    el.controls = true; el.style.cssText = 'max-width:100%;max-height:50vh'; el.src = await bajar('archivo/' + f.id);
    $('#evVisor').replaceChildren(el);
    $('#evInfo').textContent = `${i + 1} de ${lista.length} · ${f.seccion || 'sin sección'} · ${f.usuario}`;
  };
  const subir = async archivos => {
    const sec = $('#evSec').value;
    try {
      for (const a of archivos) {
        aviso('Subiendo…');
        const fd = new FormData();
        if (a.type.startsWith('video')) {
          const T = 2 * 1024 * 1024, n = Math.ceil(a.size / T), clave = crypto.randomUUID();
          if (n > 20) throw new Error('El video pesa más de 40 MB');
          for (let k = 0; k < n; k++) {
            const p = new FormData(); p.append('clave', clave); p.append('n', k); p.append('archivo', a.slice(k * T, (k + 1) * T), 'parte');
            await api('evidencias/video/parte', 'POST', p);
          }
          Object.entries({ clave, partes: n, entidad, entidad_id: id, seccion: sec }).forEach(([k, v]) => fd.append(k, v));
          await api('evidencias/video/terminar', 'POST', fd);
        } else {
          fd.append('entidad', entidad); fd.append('entidad_id', id); fd.append('archivo', await reducirFoto(a), 'evidencia.jpg');
          const r = await api('adjuntos', 'POST', fd);
          const s = new FormData(); s.append('seccion', sec); await api('evidencias/seccion/' + r.id, 'POST', s);
        }
      }
      aviso('Evidencia guardada'); await verFotos(entidad, id);
    } catch (err) { aviso(err.message, true); }
  };
  $('#evArch').onchange = ev => subir(ev.target.files);
  const z = $('#evZona');
  z.ondragover = ev => ev.preventDefault();
  z.ondrop = ev => { ev.preventDefault(); subir(ev.dataTransfer.files); };
  document.onpaste = ev => { if ($('#evZona') && ev.clipboardData.files.length) subir(ev.clipboardData.files); };
  if (!lista.length) return;
  $('#evAnt').onclick = () => { i = (i + lista.length - 1) % lista.length; ver(); };
  $('#evSig').onclick = () => { i = (i + 1) % lista.length; ver(); };
  if (jefe) {
    let seguro = false;
    $('#evDel').onclick = async () => {
      if (!seguro) { seguro = true; $('#evDel').textContent = '¿Seguro? Borrar'; return; }
      try { await api('evidencias/archivo/' + lista[i].id, 'DELETE'); await verFotos(entidad, id); } catch (err) { aviso(err.message, true); }
    };
    $('#evZip').onclick = async () => { const a = document.createElement('a'); a.href = await bajar(`zip/${entidad}/${id}`); a.download = `evidencias_${entidad}_${id}.zip`; a.click(); };
  }
  await ver();
};
