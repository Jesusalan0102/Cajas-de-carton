'use strict';
/* Pantallas de la planta. Todo texto que viene del servidor pasa por e() antes de insertarse. */
const $ = s => document.querySelector(s);
const e = v => String(v ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const es = (...r) => r.includes(window.role);
let META = null, PISO = null;

async function api(ruta, metodo = 'GET', cuerpo) {
  const op = { method: metodo };
  if (cuerpo instanceof FormData) op.body = cuerpo;
  else if (cuerpo !== undefined) { op.body = JSON.stringify(cuerpo); op.headers = { 'Content-Type': 'application/json' }; }
  const r = await fetchAuth(ruta.startsWith('/') ? ruta : '/api/cajas/' + ruta, op);
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(Array.isArray(j.detail) ? 'Revisa los campos capturados' : (j.detail || 'No se pudo completar'));
  return j;
}
function aviso(texto, mal) {
  $('#toast')?.remove();
  const d = document.createElement('div'); d.id = 'toast'; d.textContent = texto; if (mal) d.className = 'mal';
  document.body.appendChild(d); setTimeout(() => d.remove(), mal ? 6000 : 3000);
}

/* ── formato ── */
const ESTADOS = {
  confirmado:'azul', en_produccion:'ambar', listo:'verde', parcial:'ambar', embarcado:'verde', cancelado:'', planeada:'azul', surtida:'azul',
  en_proceso:'ambar', en_calidad:'ambar', liberada:'verde', rechazada:'rojo', pendiente:'', pausada:'rojo', terminada:'verde',
  cuarentena:'ambar', liberado:'verde', rechazado:'rojo', aprobado:'verde', abierta:'ambar', cerrada:'verde', recibida:'verde',
  borrador:'', enviada:'azul', aceptada:'verde', rechazada_c:'rojo', preparado:'azul', en_ruta:'ambar', entregado:'verde'
};
const chip = v => v == null ? '' : `<span class="chip ${ESTADOS[v] || ''}">${e(String(v).replaceAll('_', ' '))}</span>`;
const num = v => v == null || v === '' ? '' : Number(v).toLocaleString('es-MX', { maximumFractionDigits: 3 });
const dinero = v => v == null ? '' : Number(v).toLocaleString('es-MX', { style: 'currency', currency: 'MXN', maximumFractionDigits: 4 });
const fecha = v => v ? String(v).replace('T', ' ').slice(0, 16) : '';
const proceso = v => e(META.procesos[v] || v);

/* columnas: [titulo, campo | función] */
function tabla(cols, filas, acciones) {
  if (!filas.length) return '<p style="color:var(--text-secondary)">Sin registros todavía.</p>';
  return `<div class="tabla"><table><thead><tr>${cols.map(c => `<th>${e(c[0])}</th>`).join('')}${acciones ? '<th></th>' : ''}</tr></thead><tbody>${
    filas.map((f, i) => `<tr>${cols.map(c => `<td>${typeof c[1] === 'function' ? c[1](f) : e(f[c[1]])}</td>`).join('')}${
      acciones ? `<td>${acciones(f, i)}</td>` : ''}</tr>`).join('')}</tbody></table></div>`;
}
const boton = (texto, accion, id, clase = '') => `<button class="b mini ${clase}" data-a="${accion}" data-id="${id}">${e(texto)}</button>`;

/* Enlaza los botones data-a de un contenedor a sus funciones. */
function enlazar(raiz, acciones) {
  raiz.querySelectorAll('[data-a]').forEach(b => b.onclick = async () => {
    const fn = acciones[b.dataset.a]; if (!fn) return;
    b.disabled = true;
    try { await fn(Number(b.dataset.id), b); } catch (err) { aviso(err.message, true); }
    finally { b.disabled = false; }
  });
}

/* ── formularios ── */
function control(c, valor) {
  const v = valor ?? c.defecto ?? '', req = c.req ? 'required' : '', n = `name="${c.nombre}" id="f_${c.nombre}"`;
  if (c.tipo === 'opciones') return `<select ${n} ${req}><option value="">—</option>${c.opciones.map(o =>
    `<option value="${e(o[0])}" ${String(o[0]) === String(v) ? 'selected' : ''}>${e(o[1])}</option>`).join('')}</select>`;
  if (c.tipo === 'bool') return `<input type="checkbox" ${n} ${Number(v) || v === true ? 'checked' : ''}>`;
  if (c.tipo === 'largo') return `<textarea ${n} ${req} rows="3">${e(v)}</textarea>`;
  const tipo = { entero: 'number', numero: 'number', fecha: 'date', clave: 'password' }[c.tipo] || 'text';
  return `<input type="${tipo}" ${n} ${req} value="${e(v)}" ${c.tipo === 'numero' ? 'step="any" min="0"' : ''} ${c.tipo === 'entero' ? 'step="1" min="0"' : ''}>`;
}
async function campoConOpciones(c) {
  if (c.tipo !== 'ref') return c;
  const lista = await api('opciones/' + c.ref);
  return { ...c, tipo: 'opciones', opciones: lista.map(x => [x.id, x.texto]) };
}
function cerrar() { $('#modal').style.display = 'none'; document.body.classList.remove('imprimiendo'); }
function modal(html) {
  $('#modalCuerpo').innerHTML = html + '<div class="barra" style="margin-top:12px"><button class="b sec" data-cerrar>Cerrar</button></div>';
  $('#modal').style.display = 'flex';
  $('#modalCuerpo').querySelector('[data-cerrar]').onclick = cerrar;
}
/* Muestra un formulario y llama a alGuardar(valores). */
async function formulario(titulo, campos, valores, alGuardar) {
  campos = await Promise.all(campos.map(campoConOpciones));
  modal(`<h2 style="margin-top:0">${e(titulo)}</h2><form><div class="form">${campos.map(c =>
    `<div class="${c.tipo === 'largo' ? 'ancho' : ''}"><label for="f_${c.nombre}">${e(c.etiqueta)}${c.req ? ' *' : ''}</label>${control(c, valores[c.nombre])}${
      c.ayuda ? `<small>${e(c.ayuda)}</small>` : ''}</div>`).join('')}</div><button class="b" type="submit">Guardar</button></form>`);
  const form = $('#modalCuerpo form');
  form.onsubmit = async ev => {
    ev.preventDefault();
    const datos = {};
    for (const c of campos) {
      const el = form.elements[c.nombre];
      if (c.tipo === 'bool') datos[c.nombre] = el.checked;
      else datos[c.nombre] = el.value === '' ? null : (['entero', 'numero'].includes(c.tipo) ? Number(el.value) : el.value);
    }
    const b = form.querySelector('button'); b.disabled = true;
    try {
      const r = await alGuardar(datos);
      if (r !== false) { cerrar(); aviso('Guardado'); await mostrar(); }
    } catch (err) { aviso(err.message, true); }
    finally { b.disabled = false; }
  };
}
const F = (nombre, etiqueta, tipo = 'texto', extra = {}) => ({ nombre, etiqueta, tipo, ...extra });
const excel = nombre => `<button class="b sec" data-a="excel" data-id="0" data-n="${nombre}">Excel</button>`;
async function descargar(_, b) {
  const r = await fetchAuth('/api/cajas/exportar/' + b.dataset.n);
  if (!r.ok) throw new Error('No se pudo exportar');
  const a = document.createElement('a'); a.href = URL.createObjectURL(await r.blob());
  a.download = b.dataset.n + '.xlsx'; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 5000);
}

/* Vista estándar: barra con botones y buscador + tabla. */
function pintar(raiz, { botones = '', html, acciones = {} }) {
  raiz.innerHTML = `<div class="barra">${botones}<input type="search" placeholder="Filtrar en la tabla…" aria-label="Filtrar"></div>${html}`;
  raiz.querySelector('input[type=search]').oninput = ev => {
    const t = ev.target.value.toLowerCase();
    raiz.querySelectorAll('tbody tr').forEach(tr => tr.hidden = !tr.textContent.toLowerCase().includes(t));
  };
  enlazar(raiz, { excel: descargar, ...acciones });
}

/* ── fotos ── */
async function verFotos(entidad, id) {
  const lista = await api(`adjuntos/${entidad}/${id}`);
  modal(`<h2 style="margin-top:0">Fotos</h2><div class="fotos"></div>
    <input type="file" accept="image/*" capture="environment" id="nuevaFoto">`);
  for (const f of lista) {
    const r = await fetchAuth('/api/cajas/adjunto/' + f.id);
    const img = new Image(); img.src = URL.createObjectURL(await r.blob()); img.alt = f.nombre; img.title = f.usuario;
    $('.fotos').appendChild(img);
  }
  $('#nuevaFoto').onchange = async ev => {
    const fd = new FormData(); fd.append('entidad', entidad); fd.append('entidad_id', id); try { fd.append('archivo', await reducirFoto(ev.target.files[0]), 'evidencia.jpg'); } catch (err) { return aviso('No se pudo leer la foto', true); }
    try { await api('adjuntos', 'POST', fd); aviso('Foto guardada'); await verFotos(entidad, id); } catch (err) { aviso(err.message, true); }
  };
}

/* ═════════ vistas ═════════ */
const VISTAS = {};

function vistaCatalogo(nombre) {
  return async raiz => {
    const d = META.catalogos[nombre], filas = await api('catalogo/' + nombre);
    const refs = {};
    for (const c of d.campos.filter(c => c.tipo === 'ref'))
      refs[c.nombre] = Object.fromEntries((await api('opciones/' + c.ref)).map(o => [o.id, o.texto]));
    const columnas = d.campos.filter(c => c.tipo !== 'largo' && !(nombre === 'productos' &&
      ['material_id', 'troquel_id', 'grabado_id', 'piezas_por_hoja', 'union_tipo', 'piezas_atado', 'tintas', 'activo'].includes(c.nombre)))
      .map(c => [c.etiqueta, f => c.tipo === 'ref' ? e(refs[c.nombre][f[c.nombre]]) :
        c.tipo === 'bool' ? (f[c.nombre] ? 'Sí' : 'No') :
        c.tipo === 'opciones' ? e((c.opciones.find(o => o[0] === f[c.nombre]) || [0, f[c.nombre]])[1]) :
        c.tipo === 'numero' ? num(f[c.nombre]) : e(f[c.nombre])]);
    const editar = id => formulario(id ? 'Editar' : 'Nuevo registro', d.campos, filas.find(f => f.id === id) || {},
      v => api(`catalogo/${nombre}${id ? '/' + id : ''}`, id ? 'PUT' : 'POST', v));
    pintar(raiz, {
      botones: d.puede_editar ? '<button class="b" data-a="nuevo" data-id="0">+ Nuevo</button>' : '',
      html: tabla(columnas, filas, d.puede_editar || nombre === 'productos' ? f =>
        (d.puede_editar ? boton('Editar', 'editar', f.id, 'sec') : '') +
        (nombre === 'productos' ? boton('Fotos', 'fotos', f.id, 'sec') +
          (d.puede_editar ? boton('Materiales extra', 'bom', f.id, 'sec') : '') : '') : null),
      acciones: { nuevo: () => editar(0), editar, fotos: id => verFotos('producto', id), bom: id => listaMateriales(id) }
    });
  };
}
async function listaMateriales(productoId) {
  const lineas = await api(`productos/${productoId}/materiales`);
  modal(`<h2 style="margin-top:0">Materiales por caja</h2><p>Papeles, tinta, adhesivo, grapa o fleje además del material principal.</p>${
    tabla([['Material', 'material'], ['Consumo por caja', f => num(f.consumo_por_caja)], ['Unidad', 'unidad']], lineas,
      f => boton('Quitar', 'quitar', f.material_id, 'mal'))}<button class="b" data-a="agregar" data-id="0">+ Agregar</button>`);
  enlazar($('#modalCuerpo'), {
    quitar: async mid => { await api(`productos/${productoId}/materiales/${mid}`, 'DELETE'); await listaMateriales(productoId); },
    agregar: () => formulario('Agregar material', [F('material_id', 'Material', 'ref', { ref: 'materiales', req: true }),
      F('consumo_por_caja', 'Consumo por caja (en la unidad del material)', 'numero', { req: true })], {},
      v => api(`productos/${productoId}/materiales`, 'POST', v))
  });
}

VISTAS.tablero = async raiz => {
  const [d, prev] = await Promise.all([api('tablero'), api('preventivos-vencidos')]);
  const kpi = (t, v, c = '') => `<div class="kpi-wrap ${c}"><div class="kpi-num">${v ?? '—'}</div><div class="kpi-lbl">${e(t)}</div></div>`;
  raiz.innerHTML = `<div class="kpis">${kpi('Pedidos abiertos', d.pedidos_abiertos)}${kpi('Pedidos atrasados', d.pedidos_atrasados, d.pedidos_atrasados ? 'red' : 'green')}
    ${kpi('Entregas a tiempo (30 días)', d.entregas_a_tiempo_pct == null ? null : d.entregas_a_tiempo_pct + '%', 'green')}
    ${kpi('Merma (30 días)', d.merma_pct == null ? null : d.merma_pct + '%', 'amber')}
    ${kpi('Órdenes en proceso', d.ordenes.en_proceso || 0)}${kpi('Esperando calidad', d.ordenes.en_calidad || 0, 'amber')}
    ${kpi('No conformidades abiertas', d.nc_abiertas, d.nc_abiertas ? 'red' : '')}${kpi('Mantenimientos abiertos', d.mtto_abiertos)}</div>
    <div class="section-title">OEE por máquina (30 días)</div>${tabla([['Máquina', 'maquina'], ['Buenas', f => num(f.buenas)], ['Merma', f => num(f.merma)],
      ['Disponibilidad %', 'disponibilidad'], ['Rendimiento %', 'rendimiento'], ['Calidad %', 'calidad'], ['OEE %', f => `<b>${e(f.oee)}</b>`]], d.maquinas)}
    <div class="section-title">Minutos de paro por motivo</div>${tabla([['Motivo', 'motivo'], ['Minutos', f => num(f.minutos)]], d.paros)}
    <div class="section-title">Material por pedir</div>${tabla([['Código', 'codigo'], ['Descripción', 'descripcion'], ['Libre', f => num(f.libre)],
      ['Por recibir', f => num(f.por_recibir)], ['Mínimo', f => num(f.stock_minimo)]], d.materiales_por_pedir)}
    <div class="section-title">Preventivos vencidos o de esta semana</div>${tabla([['Máquina', 'maquina'], ['Actividad', 'actividad'], ['Fecha', 'proxima']], prev)}
    <div class="section-title">Troqueles y grabados al 90 % de su vida</div>${tabla([['Código', 'codigo'], ['Golpes', f => num(f.golpes)], ['Vida útil', f => num(f.vida_util)]], d.herramentales_por_cambiar)}`;
};

VISTAS.cotizaciones = async raiz => {
  const filas = await api('cotizaciones'), puede = es('admin', 'ventas');
  const campos = [F('producto_id', 'Caja (ficha técnica)', 'ref', { ref: 'productos', req: true }), F('cantidad', 'Cantidad de cajas', 'entero', { req: true }),
    F('merma_pct', 'Merma %', 'numero', { defecto: 6 }), F('conversion_pza', 'Conversión por caja $', 'numero', { defecto: 0.9 }),
    F('costo_tinta_m2', 'Tinta por m² por color $', 'numero', { defecto: 0.35 }), F('costo_union', 'Unión por caja $', 'numero', { defecto: 0.25 }),
    F('preparacion', 'Preparación de máquina $', 'numero', { defecto: 600 }), F('herramental', 'Troquel / grabado $', 'numero', { defecto: 0 }),
    F('indirectos_pct', 'Indirectos %', 'numero', { defecto: 18 }), F('margen_pct', 'Margen sobre venta %', 'numero', { defecto: 25 })];
  pintar(raiz, {
    botones: (puede ? '<button class="b" data-a="nueva" data-id="0">+ Cotizar</button>' : '') + excel('cotizaciones'),
    html: tabla([['Folio', 'folio'], ['Cliente', 'cliente'], ['Caja', 'producto'], ['Cantidad', f => num(f.cantidad)], ['Costo', f => dinero(f.costo_total)],
      ['P. unitario', f => dinero(f.precio_unitario)], ['Total', f => dinero(f.precio_total)], ['Vigencia', 'vigencia'], ['Estado', f => chip(f.estado)]],
      filas, puede ? f => (f.estado === 'borrador' ? boton('Marcar enviada', 'enviada', f.id, 'sec') : '') +
        (f.estado === 'enviada' ? boton('Aceptada', 'aceptada', f.id, 'ok') + boton('Rechazada', 'rechazada', f.id, 'mal') : '') +
        (f.estado === 'aceptada' ? boton('Crear pedido', 'pedido', f.id) : '') : null),
    acciones: {
      nueva: () => formulario('Nueva cotización', campos, {}, async v => {
        Object.keys(v).forEach(k => v[k] == null && delete v[k]);
        const r = await api('cotizaciones', 'POST', v);
        await mostrar();
        modal(`<h2 style="margin-top:0">${e(r.folio)}</h2>${tabla([['Concepto', 'c'], ['Valor', 'v']], [
          ['Material', dinero(r.material)], ['Tinta', dinero(r.tinta)], ['Conversión', dinero(r.conversion)], ['Preparación', dinero(r.preparacion)],
          ['Herramental', dinero(r.herramental)], ['Indirectos', dinero(r.indirectos)], ['Costo total', dinero(r.costo_total)],
          ['Precio unitario', dinero(r.precio_unitario)], ['Precio total', dinero(r.precio_total)], ['Área por caja (m²)', r.area_m2_por_caja],
          ['Peso por caja (kg)', r.peso_kg_por_caja], ['Compresión estimada BCT (kgf)', r.bct_estimado_kgf || 'N/A']].map(([c, v]) => ({ c, v })))}`);
        return false;
      }),
      enviada: async id => { await api(`cotizaciones/${id}/estado`, 'PUT', { estado: 'enviada' }); await mostrar(); },
      aceptada: async id => { await api(`cotizaciones/${id}/estado`, 'PUT', { estado: 'aceptada' }); await mostrar(); },
      rechazada: async id => { await api(`cotizaciones/${id}/estado`, 'PUT', { estado: 'rechazada' }); await mostrar(); },
      pedido: id => formulario('Pedido desde cotización', [F('fecha_compromiso', 'Fecha compromiso', 'fecha', { req: true }), F('orden_cliente', 'Orden de compra del cliente')], {},
        v => api('pedidos', 'POST', { ...v, orden_cliente: v.orden_cliente || '', cotizacion_id: id }))
    }
  });
};

VISTAS.pedidos = async raiz => {
  const filas = await api('pedidos'), vende = es('admin', 'ventas'), planea = es('admin', 'planeacion', 'lider');
  const cols = [['Folio', 'folio'], ['Cliente', 'cliente'], ['Caja', 'producto'], ['OC cliente', 'orden_cliente'], ['Cantidad', f => num(f.cantidad)],
    ['Embarcado', f => num(f.embarcado)], ['Compromiso', f => e(f.fecha_compromiso) + (f.atrasado ? ' <span class="chip rojo">atrasado</span>' : '')], ['Estado', f => chip(f.estado)]];
  if (es('admin', 'ventas', 'visor')) cols.splice(5, 0, ['P. unitario', f => dinero(f.precio_unitario)]);
  pintar(raiz, {
    botones: (vende ? '<button class="b" data-a="nuevo" data-id="0">+ Pedido</button>' : '') + excel('pedidos'),
    html: tabla(cols, filas, f => (planea && !['cancelado', 'embarcado'].includes(f.estado) ? boton('Generar OP', 'op', f.id) : '') +
      (vende && f.estado === 'confirmado' ? boton('Cancelar', 'cancelar', f.id, 'mal') : '')),
    acciones: {
      nuevo: () => formulario('Nuevo pedido', [F('producto_id', 'Caja (ficha técnica)', 'ref', { ref: 'productos', req: true }), F('cantidad', 'Cantidad', 'entero', { req: true }),
        F('precio_unitario', 'Precio unitario $', 'numero'), F('fecha_compromiso', 'Fecha compromiso', 'fecha', { req: true }), F('orden_cliente', 'Orden de compra del cliente')], {},
        v => api('pedidos', 'POST', { ...v, orden_cliente: v.orden_cliente || '' })),
      op: id => formulario('Orden de producción', [F('cantidad', 'Cantidad (vacío = lo que falta)', 'entero'), F('prioridad', 'Prioridad (1 urgente – 5 baja)', 'entero', { defecto: 3 }),
        F('merma_pct', 'Merma prevista %', 'numero', { defecto: 6 })], {},
        v => { Object.keys(v).forEach(k => v[k] == null && delete v[k]); return api('ordenes', 'POST', { ...v, pedido_id: id }); }),
      cancelar: async id => { if (confirm('¿Cancelar el pedido?')) { await api(`pedidos/${id}/cancelar`, 'PUT'); await mostrar(); } }
    }
  });
};

VISTAS.ordenes = async raiz => {
  const filas = await api('ordenes');
  async function ver(id) {
    const o = await api('ordenes/' + id);
    modal(`<h2 style="margin-top:0">${e(o.folio)} ${chip(o.estado)}</h2>
      <div class="section-title">Materiales</div>${tabla([['Material', 'material'], ['Requerido', f => num(f.requerido)], ['Surtido', f => num(f.surtido)], ['Unidad', 'unidad']], o.materiales)}
      <div class="section-title">Ruta</div>${tabla([['#', 'secuencia'], ['Proceso', f => proceso(f.proceso)], ['Máquina', 'maquina'], ['Operador', 'operador'],
        ['Buenas', f => num(f.buenas)], ['Merma', f => num(f.merma)], ['Estado', f => chip(f.estado)]], o.operaciones)}`);
  }
  pintar(raiz, {
    botones: excel('ordenes'),
    html: tabla([['OP', 'folio'], ['Pedido', 'pedido'], ['Cliente', 'cliente'], ['Caja', 'producto'], ['Cantidad', f => num(f.cantidad)],
      ['Liberadas', f => num(f.liberadas)], ['Prioridad', 'prioridad'], ['Compromiso', 'fecha_compromiso'], ['Procesos', 'avance'], ['Estado', f => chip(f.estado)]],
      filas, f => boton('Ver', 'ver', f.id, 'sec') +
        (es('admin', 'almacen') && ['planeada', 'en_proceso'].includes(f.estado) ? boton('Surtir material', 'surtir', f.id) : '') +
        (es('admin', 'planeacion', 'lider') && ['planeada', 'surtida'].includes(f.estado) ? boton('Cancelar', 'cancelar', f.id, 'mal') : '')),
    acciones: {
      ver,
      surtir: async id => {
        const r = await api(`ordenes/${id}/surtir`, 'POST'); await mostrar();
        modal(`<h2 style="margin-top:0">Vale de surtido</h2>${tabla([['Lote', 'lote'], ['Material', 'material'], ['Cantidad', f => num(f.cantidad)]], r.entregado)}${
          r.faltantes.length ? '<div class="aviso">Falta material: ' + r.faltantes.map(f => e(f.material) + ' (' + num(f.falta) + ')').join(', ') + '</div>' : ''}`);
      },
      cancelar: async id => { if (confirm('¿Cancelar la orden?')) { await api(`ordenes/${id}/cancelar`, 'PUT'); await mostrar(); } }
    }
  });
};

VISTAS.planeacion = async raiz => {
  const [filas, ops] = await Promise.all([api('planeacion'), api('operadores')]);
  const puede = es('admin', 'planeacion', 'lider');
  pintar(raiz, {
    botones: excel('planeacion'),
    html: tabla([['Fecha', 'fecha_programada'], ['Turno', 'turno'], ['OP', 'op'], ['Caja', 'producto'], ['Cantidad', f => num(f.cantidad)],
      ['Proceso', f => proceso(f.proceso)], ['Máquina', 'maquina'], ['Operador', 'operador'], ['Prioridad', 'prioridad'], ['Compromiso', 'fecha_compromiso'], ['Estado', f => chip(f.estado)]],
      filas, puede ? f => boton('Programar', 'programar', f.id, 'sec') : null),
    acciones: {
      programar: id => {
        const o = filas.find(f => f.id === id);
        const maquinas = PISO.maquinas.filter(m => o.proceso === 'retrabajo' || m.proceso === o.proceso).map(m => [m.id, m.codigo + ' · ' + m.nombre]);
        return formulario(`Programar ${o.op} · ${META.procesos[o.proceso]}`, [F('maquina_id', 'Máquina', 'opciones', { opciones: maquinas }),
          F('operador', 'Operador', 'opciones', { opciones: ops.map(u => [u.username, u.nombre]) }), F('fecha_programada', 'Fecha', 'fecha'),
          F('turno', 'Turno', 'opciones', { opciones: [['1', '1'], ['2', '2'], ['3', '3']] })], o,
          v => api(`operaciones/${id}/programar`, 'PUT', { ...v, maquina_id: v.maquina_id ? Number(v.maquina_id) : null }));
      }
    }
  });
};

VISTAS.piso = async raiz => {
  const filas = await api('mis-operaciones');
  raiz.innerHTML = `<div class="barra"><button class="b sec" data-a="refrescar" data-id="0">Actualizar</button>
    <button class="b mal" data-a="falla" data-id="0">Reportar falla de máquina</button></div>` + (filas.length ? filas.map(o => {
    const lista = o.secuencia === 1 || o.anterior === 'terminada';
    return `<div class="tarjeta"><h3>${e(o.op)} · ${proceso(o.proceso)} ${chip(o.estado)}</h3><p>${e(o.producto)}</p>
      <p>Orden: <b>${num(o.cantidad)}</b> cajas${o.recibidas != null && o.anterior === 'terminada' ? ` · Recibes: <b>${num(o.recibidas)}</b>` : ''} · Atados de ${num(o.piezas_atado)}</p>
      <p>${e(o.maquina || 'Sin máquina asignada')} · Entrega ${e(o.fecha_compromiso)}${lista ? '' : ' · <b>Esperando el proceso anterior</b>'}</p>
      ${o.estado === 'en_proceso' ? boton('Terminar', 'terminar', o.id, 'ok') + boton('Paro', 'paro', o.id, 'mal')
        : (lista ? boton(o.estado === 'pausada' ? 'Reanudar' : 'Iniciar', 'iniciar', o.id) : '')}
      ${boton('Fotos', 'fotos', o.id, 'sec')}${boton('Problema de calidad', 'nc', o.op_id, 'sec')}</div>`;
  }).join('') : '<p>No tienes operaciones pendientes.</p>');
  const op = id => filas.find(f => f.id === id);
  enlazar(raiz, {
    refrescar: () => mostrar(),
    iniciar: async id => {
      const o = op(id);
      if (o.maquina_id) { await api(`operaciones/${id}/iniciar`, 'POST', {}); return mostrar(); }
      await formulario('¿En qué máquina?', [F('maquina_id', 'Máquina', 'opciones', { req: true,
        opciones: PISO.maquinas.filter(m => o.proceso === 'retrabajo' || m.proceso === o.proceso).map(m => [m.id, m.codigo + ' · ' + m.nombre]) })], {},
        v => api(`operaciones/${id}/iniciar`, 'POST', { maquina_id: Number(v.maquina_id) }));
    },
    paro: id => formulario('Registrar paro', [F('motivo', 'Motivo', 'opciones', { req: true, opciones: Object.entries(PISO.motivos) }), F('detalle', 'Detalle')], {},
      v => api(`operaciones/${id}/pausar`, 'POST', { motivo: v.motivo, detalle: v.detalle || '' })),
    terminar: id => formulario('Terminar proceso', [F('buenas', 'Piezas buenas', 'entero', { req: true }), F('merma', 'Piezas de merma', 'entero', { defecto: 0 })], {},
      v => api(`operaciones/${id}/terminar`, 'POST', { buenas: v.buenas, merma: v.merma || 0 })),
    fotos: id => verFotos('operacion', id),
    nc: opId => formulario('Problema de calidad', [F('descripcion', '¿Qué pasa?', 'largo', { req: true })], {}, v => api('no-conformidades', 'POST', { ...v, op_id: opId })),
    falla: () => reportarFalla()
  });
};
function reportarFalla(datos = {}) {
  return formulario('Orden de mantenimiento', [F('maquina_id', 'Máquina', 'opciones', { req: true, opciones: PISO.maquinas.map(m => [m.id, m.codigo + ' · ' + m.nombre]) }),
    F('tipo', 'Tipo', 'opciones', { req: true, defecto: 'correctivo', opciones: [['correctivo', 'Correctivo'], ['preventivo', 'Preventivo']] }),
    F('prioridad', 'Prioridad', 'opciones', { req: true, defecto: 'media', opciones: [['alta', 'Alta'], ['media', 'Media'], ['baja', 'Baja']] }),
    F('descripcion', 'Descripción', 'largo', { req: true })], datos,
    v => api('mantenimientos', 'POST', { ...v, maquina_id: Number(v.maquina_id), plan_id: datos.plan_id || null }));
}

VISTAS.paros = async raiz => {
  const filas = await api('paros');
  pintar(raiz, { botones: excel('paros'), html: tabla([['Máquina', 'maquina'], ['OP', 'op'], ['Motivo', f => e(PISO.motivos[f.motivo] || f.motivo)], ['Detalle', 'detalle'],
    ['Reportó', 'usuario'], ['Inicio', f => fecha(f.inicio)], ['Fin', f => fecha(f.fin) || '<span class="chip rojo">detenida</span>'], ['Minutos', f => num(f.minutos)]], filas) });
};

VISTAS.calidad = async raiz => {
  const [pend, insp, ncs] = await Promise.all([api('calidad/pendientes'), api('inspecciones'), api('no-conformidades')]);
  const puede = es('admin', 'calidad');
  const base = [F('resultado', 'Resultado', 'opciones', { req: true, opciones: [['aprobado', 'Aprobado'], ['rechazado', 'Rechazado']] })];
  const medidas = [F('gramaje', 'Gramaje g/m²', 'numero'), F('humedad', 'Humedad %', 'numero'), F('ect', 'ECT kN/m', 'numero'), F('bct_kgf', 'BCT kgf', 'numero')];
  const checks = [F('medidas_ok', 'Medidas correctas', 'bool'), F('impresion_ok', 'Impresión correcta', 'bool'), F('union_ok', 'Pegado / grapado correcto', 'bool')];
  const inspeccionar = (titulo, tipo, extra, campos) => formulario(titulo, [...base, ...campos, F('notas', 'Notas', 'largo')], {},
    v => api('inspecciones', 'POST', { ...v, notas: v.notas || '', tipo, ...extra }));
  pintar(raiz, {
    botones: excel('inspecciones') + excel('no-conformidades').replace('>Excel<', '>Excel NC<'),
    html: `<div class="section-title">Materia prima en cuarentena</div>${tabla([['Lote', 'folio'], ['Material', 'material'], ['Cantidad', f => num(f.cantidad_inicial)], ['Unidad', 'unidad'], ['Lote proveedor', 'lote_proveedor']],
        pend.lotes, puede ? f => boton('Inspeccionar', 'recepcion', f.id) : null)}
      <div class="section-title">Órdenes en planta</div>${tabla([['OP', 'folio'], ['Caja', 'producto'], ['Cantidad', f => num(f.cantidad)], ['Piezas', f => num(f.piezas)], ['Estado', f => chip(f.estado)]],
        pend.ordenes, puede ? f => f.estado === 'en_calidad' ? boton('Inspección final', 'final', f.id) : boton('Inspección en proceso', 'proceso', f.id, 'sec') : null)}
      <div class="section-title">No conformidades</div>${tabla([['Folio', 'folio'], ['OP', 'op'], ['Lote', 'lote'], ['Descripción', 'descripcion'], ['Disposición', 'disposicion'], ['Estado', f => chip(f.estado)]],
        ncs, puede ? f => f.estado === 'abierta' ? boton('Cerrar', 'disponer', f.id) : '' : null)}
      <div class="section-title">Historial de inspecciones</div>${tabla([['Fecha', f => fecha(f.fecha)], ['Tipo', 'tipo'], ['OP', 'op'], ['Lote', 'lote'], ['Resultado', f => chip(f.resultado)], ['Inspector', 'inspector'], ['Notas', 'notas']], insp)}`,
    acciones: {
      recepcion: id => inspeccionar('Inspección de recepción', 'recepcion', { lote_id: id }, medidas),
      proceso: id => inspeccionar('Inspección en proceso', 'proceso', { op_id: id }, [...checks, ...medidas]),
      final: id => inspeccionar('Inspección final', 'final', { op_id: id }, [...checks, ...medidas]),
      disponer: id => formulario('Disposición', [F('disposicion', '¿Qué se hace?', 'opciones', { req: true, opciones: [['retrabajo', 'Retrabajo'], ['desecho', 'Desecho'],
        ['concesion', 'Concesión (se acepta así)'], ['devolucion', 'Devolución al proveedor'], ['correccion', 'Corregido en proceso']] })], {},
        v => api(`no-conformidades/${id}/disposicion`, 'POST', v))
    }
  });
};

VISTAS.compras = async raiz => {
  const filas = await api('compras'), puede = es('admin', 'almacen');
  pintar(raiz, {
    botones: (puede ? '<button class="b" data-a="nueva" data-id="0">+ Orden de compra</button>' : '') + excel('compras'),
    html: tabla([['Folio', 'folio'], ['Proveedor', 'proveedor'], ['Material', 'material'], ['Cantidad', f => num(f.cantidad)], ['Recibido', f => num(f.recibido)],
      ['Unidad', 'unidad'], ['Costo', f => dinero(f.costo_unitario)], ['Requerida', 'fecha_requerida'], ['Estado', f => chip(f.estado)]], filas,
      puede ? f => ['abierta', 'parcial'].includes(f.estado) ? boton('Recibir', 'recibir', f.id, 'ok') + boton('Cerrar', 'cerrarOC', f.id, 'sec') : '' : null),
    acciones: {
      nueva: () => formulario('Orden de compra', [F('proveedor_id', 'Proveedor', 'ref', { ref: 'proveedores', req: true }), F('material_id', 'Material', 'ref', { ref: 'materiales', req: true }),
        F('cantidad', 'Cantidad', 'numero', { req: true }), F('costo_unitario', 'Costo unitario', 'numero', { defecto: 0 }), F('fecha_requerida', 'Fecha requerida', 'fecha')], {},
        v => api('compras', 'POST', { ...v, costo_unitario: v.costo_unitario || 0 })),
      recibir: id => formulario('Recepción de material', [F('cantidad', 'Cantidad recibida', 'numero', { req: true }), F('lote_proveedor', 'Lote o remisión del proveedor')], {},
        v => api(`compras/${id}/recibir`, 'POST', { cantidad: v.cantidad, lote_proveedor: v.lote_proveedor || '' })),
      cerrarOC: async id => { if (confirm('¿Cerrar la orden aunque falte material?')) { await api(`compras/${id}/cerrar`, 'PUT'); await mostrar(); } }
    }
  });
};

VISTAS.inventario = async raiz => {
  const [ex, lotes] = await Promise.all([api('existencias'), api('lotes')]);
  const puede = es('admin', 'almacen');
  pintar(raiz, {
    botones: (es('admin') ? '<button class="b" data-a="inicial" data-id="0">+ Inventario inicial</button>' : '') + excel('existencias') + excel('lotes').replace('>Excel<', '>Excel lotes<'),
    html: `<div class="section-title">Existencias</div>${tabla([['Código', 'codigo'], ['Descripción', 'descripcion'], ['Unidad', 'unidad'], ['Disponible', f => num(f.disponible)],
        ['Comprometido', f => num(f.comprometido)], ['Libre', f => num(f.libre)], ['Cuarentena', f => num(f.cuarentena)], ['Por recibir', f => num(f.por_recibir)],
        ['', f => f.pedir ? '<span class="chip rojo">pedir</span>' : '']], ex)}
      <div class="section-title">Lotes</div>${tabla([['Lote', 'folio'], ['Material', 'material'], ['Proveedor', 'proveedor'], ['Lote prov.', 'lote_proveedor'],
        ['Recibido', f => num(f.cantidad_inicial)], ['Disponible', f => num(f.disponible)], ['Estado', f => chip(f.estado)], ['Fecha', f => fecha(f.fecha)]],
        lotes, puede ? f => boton('Ajustar', 'ajustar', f.id, 'sec') : null)}`,
    acciones: {
      inicial: () => formulario('Inventario inicial', [F('material_id', 'Material', 'ref', { ref: 'materiales', req: true }), F('cantidad', 'Cantidad', 'numero', { req: true }),
        F('lote_proveedor', 'Referencia')], {}, v => api('lotes', 'POST', { ...v, lote_proveedor: v.lote_proveedor || '' })),
      ajustar: id => formulario('Ajuste por conteo físico', [F('cantidad_real', 'Cantidad contada', 'numero', { req: true }), F('motivo', 'Motivo', 'texto', { req: true })], {},
        v => api(`lotes/${id}/ajustar`, 'POST', v))
    }
  });
};

VISTAS.embarques = async raiz => {
  const [pt, filas] = await Promise.all([api('producto-terminado'), api('embarques')]);
  const puede = es('admin', 'almacen');
  async function remision(id) {
    const r = await api('embarques/' + id);
    modal(`<h2 style="margin-top:0">Remisión ${e(r.folio)}</h2><p><b>${e(r.cliente)}</b> ${e(r.rfc)}<br>${e(r.direccion)}<br>
      Fecha: ${e(r.fecha)} · ${e(r.transporte)} · ${e(r.chofer)} · Placas ${e(r.placas)}</p>${tabla([['Pedido', 'pedido'], ['OC cliente', 'orden_cliente'], ['Código', 'codigo'],
      ['Descripción', 'nombre'], ['Piezas', f => num(f.cantidad)], ['Atados', f => num(Math.ceil(f.cantidad / (f.piezas_atado || 1)))]], r.lineas)}
      <p style="margin-top:40px">Recibió (nombre y firma): ____________________________</p><button class="b" data-a="imprimir" data-id="0">Imprimir</button>`);
    enlazar($('#modalCuerpo'), { imprimir: () => { document.body.classList.add('imprimiendo'); window.print(); } });
  }
  const cambiar = (id, estado, recibio = '') => api(`embarques/${id}/estado`, 'PUT', { estado, recibio }).then(mostrar);
  pintar(raiz, {
    botones: excel('embarques'),
    html: `<div class="section-title">Producto terminado disponible</div>${tabla([['Pedido', 'pedido'], ['Cliente', 'cliente'], ['Caja', 'producto'], ['Piezas', f => num(f.existencia)], ['Compromiso', 'fecha_compromiso']],
        pt, puede ? f => boton('Embarcar', 'embarcar', f.pedido_id) : null)}
      <div class="section-title">Embarques</div>${tabla([['Folio', 'folio'], ['Cliente', 'cliente'], ['Fecha', 'fecha'], ['Piezas', f => num(f.piezas)], ['Chofer', 'chofer'], ['Placas', 'placas'], ['Recibió', 'recibio'], ['Estado', f => chip(f.estado)]],
        filas, f => boton('Remisión', 'remision', f.id, 'sec') + (!puede ? '' : f.estado === 'preparado' ? boton('Salió', 'salir', f.id) + boton('Cancelar', 'cancelarE', f.id, 'mal')
          : f.estado === 'en_ruta' ? boton('Entregado', 'entregar', f.id, 'ok') + boton('Cancelar', 'cancelarE', f.id, 'mal') : ''))}`,
    acciones: {
      embarcar: pid => {
        const p = pt.find(x => x.pedido_id === pid);
        return formulario(`Embarcar ${p.pedido}`, [F('cantidad', 'Piezas', 'entero', { req: true, defecto: Number(p.existencia) }), F('fecha', 'Fecha', 'fecha', { req: true }),
          F('transporte', 'Transporte'), F('chofer', 'Chofer'), F('placas', 'Placas')], {},
          v => api('embarques', 'POST', { fecha: v.fecha, transporte: v.transporte || '', chofer: v.chofer || '', placas: v.placas || '', lineas: [{ pedido_id: pid, cantidad: v.cantidad }] }));
      },
      remision, salir: id => cambiar(id, 'en_ruta'),
      entregar: id => formulario('Confirmar entrega', [F('recibio', '¿Quién recibió?', 'texto', { req: true })], {}, v => api(`embarques/${id}/estado`, 'PUT', { estado: 'entregado', recibio: v.recibio })),
      cancelarE: id => confirm('¿Cancelar el embarque y regresar las piezas al almacén?') ? cambiar(id, 'cancelado') : null
    }
  });
};

VISTAS.mantenimiento = async raiz => {
  if (es('tecnico')) {
    raiz.innerHTML = '<button class="b mal" data-a="falla" data-id="0">Reportar falla de máquina</button>';
    return enlazar(raiz, { falla: () => reportarFalla() });
  }
  const [filas, prev] = await Promise.all([api('mantenimientos'), api('preventivos-vencidos')]);
  const atiende = es('admin', 'lider', 'planeacion');
  pintar(raiz, {
    botones: '<button class="b" data-a="nueva" data-id="0">+ Reportar falla</button>' + (atiende ? '<button class="b sec" data-a="planes" data-id="0">Planes preventivos</button>' : '') + excel('mantenimientos'),
    html: `<div class="section-title">Preventivos vencidos o de esta semana</div>${tabla([['Máquina', 'maquina'], ['Actividad', 'actividad'], ['Fecha', 'proxima']], prev, atiende ? f => boton('Abrir orden', 'abrirPrev', f.id) : null)}
      <div class="section-title">Órdenes</div>${tabla([['Folio', 'folio'], ['Máquina', 'maquina'], ['Tipo', 'tipo'], ['Prioridad', 'prioridad'], ['Descripción', 'descripcion'], ['Solución', 'solucion'], ['Abierta', f => fecha(f.creado_en)], ['Estado', f => chip(f.estado)]],
        filas, atiende ? f => f.estado === 'abierta' ? boton('Cerrar', 'resolver', f.id, 'ok') : '' : null)}`,
    acciones: {
      nueva: () => reportarFalla(),
      planes: () => { location.hash = 'planes'; },
      abrirPrev: id => { const p = prev.find(x => x.id === id); return reportarFalla({ maquina_id: p.maquina_id, tipo: 'preventivo', descripcion: p.actividad, plan_id: id }); },
      resolver: id => formulario('Cerrar mantenimiento', [F('solucion', '¿Qué se hizo?', 'largo', { req: true })], {}, v => api(`mantenimientos/${id}/cerrar`, 'POST', v))
    }
  });
};

VISTAS.trazabilidad = async raiz => {
  raiz.innerHTML = `<form class="barra"><input name="folio" required placeholder="OP-…, LOT-… o EMB-…" aria-label="Folio"><button class="b">Rastrear</button></form><div id="res"></div>`;
  raiz.querySelector('form').onsubmit = async ev => {
    ev.preventDefault();
    try {
      const r = await api('trazabilidad?folio=' + encodeURIComponent(ev.target.folio.value));
      $('#res').innerHTML = r.map(o => `<div class="tarjeta"><h3>${e(o.folio)} ${chip(o.estado)}</h3><p>${e(o.cliente)} · ${e(o.pedido)} · ${e(o.producto)}</p>
        <p>Ordenadas ${num(o.cantidad)} · Liberadas ${num(o.liberadas) || '—'}</p></div>
        ${tabla([['Lote', 'lote'], ['Material', 'material'], ['Proveedor', 'proveedor'], ['Lote prov.', 'lote_proveedor'], ['Usado', f => num(f.usado)]], o.lotes)}
        ${tabla([['Proceso', f => proceso(f.proceso)], ['Máquina', 'maquina'], ['Operador', 'operador'], ['Buenas', f => num(f.buenas)], ['Merma', f => num(f.merma)]], o.procesos)}
        ${tabla([['Fecha', f => fecha(f.fecha)], ['Inspección', 'tipo'], ['Resultado', f => chip(f.resultado)], ['Inspector', 'inspector'], ['Notas', 'notas']], o.inspecciones)}
        ${tabla([['Embarque', 'folio'], ['Fecha', 'fecha'], ['Piezas', f => num(f.cantidad)], ['Estado', f => chip(f.estado)], ['Recibió', 'recibio']], o.embarques)}`).join('');
    } catch (err) { $('#res').innerHTML = ''; aviso(err.message, true); }
  };
};

VISTAS.usuarios = async raiz => {
  const filas = await api('/api/usuarios/');
  pintar(raiz, {
    botones: '<button class="b" data-a="nuevo" data-id="0">+ Usuario</button>',
    html: tabla([['Usuario', 'username'], ['Nombre', 'nombre_completo'], ['Rol', f => e(ROLES[f.role] || f.role)]], filas,
      f => boton('Nombre', 'nombre', f.id, 'sec') + boton('Contraseña', 'clave', f.id, 'sec') + (f.username === window.username ? '' : boton('Eliminar', 'borrar', f.id, 'mal'))),
    acciones: {
      nuevo: () => formulario('Nuevo usuario', [F('username', 'Usuario', 'texto', { req: true }), F('nombre_completo', 'Nombre completo'), F('password', 'Contraseña (mín. 8)', 'clave', { req: true }),
        F('role', 'Rol', 'opciones', { req: true, opciones: Object.entries(ROLES) })], {}, v => api('/api/usuarios/', 'POST', { ...v, nombre_completo: v.nombre_completo || '' })),
      nombre: id => formulario('Nombre completo', [F('nombre_completo', 'Nombre', 'texto', { req: true })], filas.find(f => f.id === id), v => api(`/api/usuarios/${id}/nombre`, 'PUT', v)),
      clave: id => formulario('Cambiar contraseña', [F('new_password', 'Nueva contraseña (mín. 8)', 'clave', { req: true })], {}, v => api(`/api/usuarios/${id}/password`, 'PUT', v)),
      borrar: async id => { if (confirm('¿Eliminar el usuario?')) { await api('/api/usuarios/' + id, 'DELETE'); await mostrar(); } }
    }
  });
};

for (const n of ['clientes', 'proveedores', 'materiales', 'maquinas', 'herramentales', 'productos', 'planes']) VISTAS[n] = vistaCatalogo(n);

async function mostrar() {
  let id = location.hash.slice(1) || (es('tecnico') ? 'piso' : 'tablero');
  if (!VISTAS[id]) id = es('tecnico') ? 'piso' : 'tablero';
  const item = MENU.find(m => m.id === id) || (id === 'planes' ? { label: 'Planes preventivos' } : { label: 'Planta' });
  $('#tituloPagina').textContent = item.label; marcarMenu(id);
  const raiz = document.createElement('div');
  try { $('#vista').replaceChildren(raiz); await VISTAS[id](raiz); }
  catch (err) { raiz.innerHTML = `<div class="aviso">${e(err.message)}</div>`; }
}
(async () => {
  try {
    [META, PISO] = await Promise.all([api('meta'), api('listas-piso')]);
    addEventListener('hashchange', () => {
      cerrar(); mostrar();
      $('#sidebar').classList.remove('open'); $('#overlay').classList.remove('open');
    });
    await mostrar();
  } catch (err) { $('#vista').innerHTML = `<div class="aviso">${e(err.message)}</div>`; }
})();
