// Replace this adapter with authenticated backend calls. Never store tax credentials in the browser.
const KEY = 'fijo-demo-v1';
const seed = {
  clients: [{
    id: '1',
    name: 'Comercial Los Andes',
    rut: '76.123.450-6',
    initials: 'CA',
    color: 'purple',
    active: true
  }, {
    id: '2',
    name: 'Transportes del Sur',
    rut: '77.234.560-8',
    initials: 'TS',
    color: 'orange',
    active: true
  }, {
    id: '3',
    name: 'Inversiones Pacífico',
    rut: '76.345.670-1',
    initials: 'IP',
    color: 'blue',
    active: true
  }, {
    id: '4',
    name: 'Servicios Austral',
    rut: '78.456.780-3',
    initials: 'SA',
    color: 'pink',
    active: true
  }, {
    id: '5',
    name: 'Constructora Horizonte',
    rut: '76.567.890-5',
    initials: 'CH',
    color: 'mint',
    active: true
  }, {
    id: '6',
    name: 'Agrícola Santa Elena',
    rut: '77.678.900-7',
    initials: 'AE',
    color: 'orange',
    active: true
  }, {
    id: '7',
    name: 'Estudio Norte',
    rut: '76.789.010-9',
    initials: 'EN',
    color: 'purple',
    active: true
  }, {
    id: '8',
    name: 'Distribuidora Central',
    rut: '78.890.120-2',
    initials: 'DC',
    color: 'blue',
    active: true
  }],
  periods: {
    '2026-11': {
      '1': {
        status: 'completed',
        documents: 286,
        loaded: 286,
        api: 640,
        difference: 0
      },
      '2': {
        status: 'review',
        documents: 420,
        loaded: 384,
        api: 1720,
        difference: 24580
      },
      '3': {
        status: 'pending',
        documents: 128,
        loaded: 0,
        api: 180,
        difference: 0
      },
      '4': {
        status: 'blocked',
        documents: 94,
        loaded: 0,
        api: 320,
        difference: 0
      },
      '5': {
        status: 'pending',
        documents: 215,
        loaded: 0,
        api: 980,
        difference: 0
      },
      '6': {
        status: 'completed',
        documents: 164,
        loaded: 164,
        api: 418,
        difference: 0
      },
      '7': {
        status: 'completed',
        documents: 78,
        loaded: 78,
        api: 196,
        difference: 0
      },
      '8': {
        status: 'completed',
        documents: 347,
        loaded: 347,
        api: 812,
        difference: 0
      }
    }
  },
  history: [{
    id: 'initial',
    name: 'Comercial Los Andes',
    period: '2026-11',
    documents: 286,
    date: '2026-12-02T13:42:00Z',
    message: 'Carga completada'
  }],
  schedules: [{
    id: 'first',
    date: '2026-12-15',
    time: '09:00',
    label: 'Segunda pasada de compras pendientes',
    enabled: true
  }]
};
export const emptyRecord = () => ({
  status: 'pending',
  documents: 48,
  loaded: 0,
  api: 0,
  difference: 0
});
export const dashboardService = {
  async getDashboard() {
    await new Promise(resolve => setTimeout(resolve, 350));
    try {
      const saved = JSON.parse(localStorage.getItem(KEY));
      if (saved?.clients && saved?.periods && saved?.history && saved?.schedules) return saved;
    } catch {/* Start with demo data if storage is unavailable. */}
    return JSON.parse(JSON.stringify(seed));
  },
  save(data) {
    try {
      localStorage.setItem(KEY, JSON.stringify(data));
    } catch {/* Session remains usable without storage. */}
  },
  async runLoad(onProgress) {
    for (let step = 1; step <= 4; step += 1) {
      await new Promise(resolve => setTimeout(resolve, 600));
      onProgress(step);
    }
  }
};
