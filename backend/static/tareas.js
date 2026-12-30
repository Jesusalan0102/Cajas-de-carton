/* Tareas y evidencias */
VISTAS.tareas = async raiz => {
  const filas = await api('tareas');
  const jefe = ['admin', 'lider', 'calidad', 'planeacion'].includes(window.role);
  raiz.innerHTML = `<div class="barra">${jefe ? boton('Asignar tarea', 'nueva', 0) : ''}</div>` + (filas.map(t =>
    `<div class="tarjeta"><h3>${e(t.titulo)} ${chip(t.estado)}</h3><p>${e(t.descripcion || '')}</p>
      <p>${e(t.asignado)}${t.vence ? ' · Vence ' + e(t.vence) : ''} · Evidencias: <b>${num(t.evidencias)}</b></p>
      ${t.comentario ? `<p>Revisión: ${e(t.comentario)}</p>` : ''}
      ${boton('Evidencias', 'fotos', t.id, 'sec')}
      ${t.asignado === window.username && ['pendiente', 'rechazada'].includes(t.estado) ? boton('Enviar a revisión', 'enviar', t.id, 'ok') : ''}
      ${jefe && t.estado === 'en_revision' ? boton('Aprobar', 'aprobar', t.id, 'ok') + boton('Rechazar', 'rechazar', t.id, 'mal') : ''}</div>`
  ).join('') || '<p>No hay tareas.</p>');
  enlazar(raiz, {
    nueva: async () => {
      const t = await api('tareas/tecnicos');
      await formulario('Asignar tarea', [F('titulo', 'Tarea', 'texto', { req: true }), F('asignado', 'Técnico', 'opciones', { req: true, opciones: t.map(u => [u.username, u.username]) }),
        F('vence', 'Fecha límite', 'fecha'), F('descripcion', 'Instrucciones', 'largo')], {},
        v => api('tareas', 'POST', { ...v, descripcion: v.descripcion || '' }));
    },
    fotos: id => verFotos('tarea', id),
    enviar: async id => { try { await api(`tareas/${id}/enviar`, 'POST', {}); await mostrar(); } catch (err) { aviso(err.message, true); } },
    aprobar: async id => { await api(`tareas/${id}/revisar`, 'POST', { aprobar: true }); await mostrar(); },
    rechazar: id => formulario('Rechazar evidencia', [F('comentario', 'Motivo', 'largo', { req: true })], {},
      v => api(`tareas/${id}/revisar`, 'POST', { aprobar: false, comentario: v.comentario }))
  });
};

/* Reduce la foto del celular antes de subirla (el límite es 4 MB) */
async function reducirFoto(archivo) {
  const img = await createImageBitmap(archivo);
  const k = Math.min(1, 1600 / Math.max(img.width, img.height));
  const c = Object.assign(document.createElement('canvas'), { width: img.width * k, height: img.height * k });
  c.getContext('2d').drawImage(img, 0, 0, c.width, c.height);
  return new Promise(ok => c.toBlob(ok, 'image/jpeg', 0.85));
}
