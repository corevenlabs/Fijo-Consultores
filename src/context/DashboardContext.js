import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react';
import { api, newKey } from '../services/api';

const DashboardContext = createContext(null);
const STAGES = { queued: 0, download: 0, validation: 1, upload: 2, reconciliation: 3, done: 4 };
const POLL_MS = 2000;
const FINAL = ['completed', 'partial', 'failed'];
export const emptyRecord = () => ({ status: 'pending', documents: 0, loaded: 0, api: 0, difference: 0 });

export const previousPeriod = (date = new Date()) => {
  const d = new Date(date.getFullYear(), date.getMonth() - 1, 1);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}`;
};

export const recentPeriods = (count = 12, date = new Date()) => Array.from({ length: count }, (_, i) => {
  const d = new Date(date.getFullYear(), date.getMonth() - i, 1);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}`;
});

const wait = ms => new Promise(resolve => setTimeout(resolve, ms));

export function DashboardProvider({ children, pollMs = POLL_MS }) {
  const [data, setData] = useState(null);
  const [error, setError] = useState('');
  const [period, setPeriodState] = useState(previousPeriod);
  const [job, setJob] = useState(null);
  const [notice, setNotice] = useState('');
  const running = useRef(false);
  const mounted = useRef(true);
  const periodRef = useRef(period);

  const refresh = useCallback(async (target = periodRef.current) => {
    const snapshot = await api.dashboard.get(target);
    if (mounted.current && target === periodRef.current) setData(snapshot);
    return snapshot;
  }, []);

  useEffect(() => {
    mounted.current = true;
    return () => { mounted.current = false; };
  }, []);

  useEffect(() => {
    periodRef.current = period;
    setError('');
    refresh(period).catch(() => {
      if (mounted.current) setError('No pudimos obtener los datos. Recarga la página para volver a intentar.');
    });
  }, [period, refresh]);

  useEffect(() => {
    if (!notice) return undefined;
    const timer = setTimeout(() => setNotice(''), 6000);
    return () => clearTimeout(timer);
  }, [notice]);

  const setPeriod = value => { if (!running.current) setPeriodState(value); };

  const clients = useMemo(() => (data?.clients || []).map(client => ({
    ...client,
    ...(data.periods?.[period]?.[client.id] || emptyRecord()),
  })), [data, period]);

  const stats = useMemo(() => {
    const active = clients.filter(c => c.active);
    return {
      active: active.length,
      completed: active.filter(c => c.status === 'completed').length,
      attention: active.filter(c => ['review', 'blocked'].includes(c.status)).length,
      documents: active.reduce((sum, c) => sum + c.loaded, 0),
      pending: active.filter(c => c.status === 'pending').length,
    };
  }, [clients]);

  // Sigue una carga del servidor hasta que termina y refleja la etapa en el seguimiento.
  const follow = async (start, label) => {
    if (running.current) return null;
    running.current = true;
    const targetPeriod = periodRef.current;
    try {
      const { id } = await start();
      let load;
      for (;;) {
        load = await api.loads.get(id);
        const current = load.clients.find(c => c.status === 'running') || load.clients.find(c => c.status === 'queued') || load.clients[0];
        if (mounted.current) setJob({ clientId: current?.id, name: current?.name || label, step: STAGES[load.stage] ?? 0, period: targetPeriod });
        if (FINAL.includes(load.status)) break;
        await wait(pollMs);
      }
      await refresh(targetPeriod);
      return load;
    } finally {
      running.current = false;
      if (mounted.current) setJob(null);
    }
  };

  const describe = load => {
    if (!load) return '';
    if (load.status === 'failed') return `No se pudo ejecutar: ${(load.issues || []).join(' ') || 'revisa la configuración.'}`;
    const ok = load.clients.filter(c => c.status === 'completed').length;
    const attention = load.clients.length - ok;
    return attention ? `${ok} cliente(s) sin problemas y ${attention} por revisar. Revisa el detalle de cada uno.` : `${ok === 1 ? 'Carga completada' : `${ok} cargas completadas`}. Puedes revisar el resultado en el historial.`;
  };

  const run = async (start, label, success) => {
    try {
      const load = await follow(start, label);
      if (load) setNotice(success ? success(load) : describe(load));
    } catch (err) {
      setNotice(err.message || 'La operación no pudo completarse. Vuelve a intentarlo.');
    }
  };

  const describeSimulation = load => {
    if (load.status === 'failed') return describe(load);
    const toLoad = load.clients.reduce((sum, c) => sum + (c.toLoad || 0), 0);
    const problems = load.clients.flatMap(c => (c.alerts || []).map(a => `${c.name}: ${a.mensaje}`));
    if (problems.length) return `Simulación con problemas. ${problems.slice(0, 2).join(' · ')}${problems.length > 2 ? '…' : ''} Revisa el detalle del cliente.`;
    return `Simulación terminada: ${toLoad} documento(s) se cargarían. No se escribió nada en Laudus.`;
  };

  const loadClients = (ids, simulate = false) => {
    const candidates = clients.filter(c => ids.includes(c.id) && c.active && c.siiConfigured);
    if (!candidates.length) {
      setNotice('No hay clientes aptos. Revisa que estén activos y tengan su clave del SII.');
      return Promise.resolve();
    }
    const body = { clientIds: candidates.map(c => c.id), period: periodRef.current, ...(simulate ? { simulate: true } : {}) };
    return run(() => api.loads.create(body, newKey()), candidates[0].name, simulate ? describeSimulation : undefined);
  };

  const revertClient = id => {
    const client = clients.find(c => c.id === id);
    return run(() => api.loads.revert({ clientId: id, period: periodRef.current }, newKey()), client?.name, load => {
      const c = load.clients[0] || {};
      const not = (c.notReverted || []).length;
      return `Reversa terminada: ${c.reverted || 0} documento(s) quitados de Laudus${not ? `, ${not} no se pudieron (con pagos o mes bloqueado)` : ''}.`;
    });
  };

  const uploadRcv = (id, files) => {
    const client = clients.find(c => c.id === id);
    return run(() => api.clients.uploadRcv(id, { period: periodRef.current, ...files }), client?.name);
  };

  const addClient = async form => {
    const created = await api.clients.create(form);
    await refresh();
    const warnings = created.warnings || [];
    setNotice(`Cliente ${created.name} agregado${warnings.length ? `. Ojo: ${warnings.join(' ')}` : '. La clave del SII y el acceso a Laudus se comprobaron.'}`);
    return created;
  };

  const updateClient = async (id, changes) => {
    const updated = await api.clients.update(id, changes);
    await refresh();
    if (changes.siiPassword) {
      const warnings = updated.warnings || [];
      setNotice(warnings.length ? `Clave guardada. Ojo: ${warnings.join(' ')}` : 'Clave del SII comprobada y guardada.');
    }
    return updated;
  };

  const toggleClient = async id => {
    if (running.current) return;
    const client = clients.find(c => c.id === id);
    if (!client) return;
    try {
      await api.clients.setActive(id, !client.active);
      await refresh();
      if (client.active) setNotice('Cliente desactivado. Su clave del SII se eliminó y su historial se conserva.');
    } catch (err) {
      setNotice(err.message);
    }
  };

  const addSchedule = async schedule => {
    await api.schedules.create({ ...schedule, timeZone: 'America/Santiago' });
    await refresh();
    setNotice('Programación guardada.');
  };

  const toggleSchedule = async id => {
    const s = (data?.schedules || []).find(item => item.id === id);
    if (!s) return;
    await api.schedules.setEnabled(id, !s.enabled);
    await refresh();
  };

  const saveSettings = async changes => {
    await api.settings.update(changes);
    await refresh();
    setNotice('Ajustes guardados.');
  };

  const saveLaudus = async credentials => {
    await api.settings.setLaudus(credentials);
    await refresh();
    setNotice('Cuenta de Laudus guardada de forma segura.');
  };

  return <DashboardContext.Provider value={{
    clients,
    stats,
    period,
    setPeriod,
    loading: !data && !error,
    error,
    job,
    notice,
    history: data?.history || [],
    schedules: data?.schedules || [],
    settings: data?.settings || {},
    loadClients,
    revertClient,
    uploadRcv,
    addClient,
    updateClient,
    toggleClient,
    addSchedule,
    toggleSchedule,
    saveSettings,
    saveLaudus,
  }}>{children}</DashboardContext.Provider>;
}

export function useDashboard() {
  const context = useContext(DashboardContext);
  if (!context) throw new Error('useDashboard requires DashboardProvider');
  return context;
}
