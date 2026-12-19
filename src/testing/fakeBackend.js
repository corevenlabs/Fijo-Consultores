// Backend simulado para las pruebas: responde el contrato de /api con datos en memoria.
const json = (status, body) => Promise.resolve({
  ok: status < 400,
  status,
  text: () => Promise.resolve(body === undefined ? '' : JSON.stringify(body)),
});

export function installFakeBackend({ loggedIn = false } = {}) {
  const state = {
    session: loggedIn,
    user: { id: 'eduardo', name: 'Eduardo Fijo', initials: 'EF', role: 'Administrador' },
    clients: [
      { id: '761234501', name: 'Comercial Los Andes', rut: '76.123.450-1', initials: 'CA', color: 'purple', active: true, laudusVatId: '76123450-1', siiConfigured: true },
      { id: '772345608', name: 'Transportes del Sur', rut: '77.234.560-8', initials: 'TS', color: 'orange', active: true, laudusVatId: '77234560-8', siiConfigured: true },
    ],
    records: {
      '772345608': { status: 'review', documents: 420, loaded: 384, api: 900, difference: 24580,
        alerts: [{ tipo: 'diferencias', mensaje: 'la carga no cuadra con el RCV en los tipos [33]' }] },
    },
    history: [],
    loads: {},
    settings: { laudusConfigured: true, laudusUser: 'integracion', alertEmails: [], secondPassDay: 10 },
    calls: [],
  };
  const snapshot = period => ({
    clients: state.clients,
    periods: { [period]: Object.fromEntries(state.clients.map(c => [c.id, state.records[c.id] || { status: 'pending', documents: 0, loaded: 0, api: 0, difference: 0 }])) },
    history: state.history.filter(h => h.period === period),
    schedules: [],
    settings: state.settings,
  });
  global.fetch = jest.fn((url, options = {}) => {
    const u = new URL(url, 'http://localhost');
    const path = u.pathname.replace(/^\/api/, '');
    const method = (options.method || 'GET').toUpperCase();
    const body = options.body && typeof options.body === 'string' ? JSON.parse(options.body) : options.body;
    state.calls.push({ method, path, body, headers: options.headers || {} });
    if (path === '/auth/session') return state.session ? json(200, { user: state.user, csrfToken: 'csrf' }) : json(401, { code: 'UNAUTHORIZED', message: 'Sin sesión.' });
    if (path === '/auth/login') {
      if (body.username === 'eduardo' && body.password === 'correcta') { state.session = true; return json(200, { user: state.user, csrfToken: 'csrf' }); }
      return json(401, { code: 'INVALID_CREDENTIALS', message: 'Usuario o contraseña incorrectos.' });
    }
    if (path === '/auth/logout') { state.session = false; return json(204); }
    if (!state.session) return json(401, { code: 'UNAUTHORIZED', message: 'Sin sesión.' });
    if (method !== 'GET' && options.headers?.['X-CSRF-Token'] !== 'csrf') return json(403, { code: 'CSRF', message: 'CSRF' });
    if (path === '/dashboard') return json(200, snapshot(u.searchParams.get('period')));
    if (path === '/clients' && method === 'POST') {
      const id = body.rut.replace(/[^0-9kK]/g, '').toUpperCase();
      if (state.clients.some(c => c.id === id)) return json(409, { code: 'DUPLICATE_RUT', message: 'Ya existe un cliente con ese RUT.' });
      const c = { id, name: body.name, rut: body.rut, initials: 'CN', color: 'blue', active: true, laudusVatId: body.laudusVatId, siiConfigured: !!body.siiPassword };
      state.clients.push(c);
      return json(201, c);
    }
    const clientMatch = path.match(/^\/clients\/([^/]+)$/);
    if (clientMatch && method === 'PATCH') {
      const c = state.clients.find(x => x.id === clientMatch[1]);
      if ('active' in body) { c.active = body.active; if (!body.active) c.siiConfigured = false; }
      if (body.siiPassword) c.siiConfigured = true;
      return json(200, c);
    }
    if ((path === '/loads' || path === '/loads/revert') && method === 'POST') {
      const id = `load-${Object.keys(state.loads).length + 1}`;
      const ids = path === '/loads' ? body.clientIds : [body.clientId];
      state.loads[id] = { id, status: 'completed', stage: 'done', period: body.period, clients: ids.map(cid => ({ id: cid, name: state.clients.find(c => c.id === cid).name, status: 'completed', loaded: 10, reverted: 10, notReverted: [] })) };
      ids.forEach(cid => {
        const c = state.clients.find(x => x.id === cid);
        state.records[cid] = path === '/loads' ? { status: 'completed', documents: 10, loaded: 10, api: 30, difference: 0 } : { status: 'pending', documents: 10, loaded: 0, api: 40, difference: 0 };
        state.history.unshift({ id: `${id}-${cid}`, name: c.name, period: body.period, documents: 10, date: new Date().toISOString(), message: path === '/loads' ? 'Carga completada' : 'Reversa: 10 eliminados', status: 'completed' });
      });
      return json(202, { id, status: 'queued' });
    }
    const loadMatch = path.match(/^\/loads\/([^/]+)$/);
    if (loadMatch) return json(200, state.loads[loadMatch[1]]);
    if (path === '/settings/laudus') { state.settings = { ...state.settings, laudusConfigured: true, laudusUser: body.user }; return json(200, state.settings); }
    if (path === '/settings') { state.settings = { ...state.settings, ...body }; return json(200, state.settings); }
    return json(404, { code: 'NOT_FOUND', message: `Sin ruta ${method} ${path}` });
  });
  return state;
}
