import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react';
import { dashboardService, emptyRecord } from '../services/dashboardService';
const DashboardContext = createContext(null);
export function DashboardProvider({
  children
}) {
  const [data, setData] = useState(null);
  const dataRef = useRef(null);
  const running = useRef(false);
  const [error, setError] = useState('');
  const [period, setPeriod] = useState('2026-11');
  const [job, setJob] = useState(null);
  const [notice, setNotice] = useState('');
  useEffect(() => {
    let active = true;
    dashboardService.getDashboard().then(result => {
      if (active) {
        dataRef.current = result;
        setData(result);
      }
    }).catch(() => {
      if (active) setError('No pudimos obtener los datos. Recarga la página para volver a intentar.');
    });
    return () => {
      active = false;
    };
  }, []);
  useEffect(() => {
    if (!notice) return;
    const timer = setTimeout(() => setNotice(''), 5000);
    return () => clearTimeout(timer);
  }, [notice]);
  const update = useCallback(fn => {
    const next = fn(dataRef.current);
    dataRef.current = next;
    setData(next);
    dashboardService.save(next);
  }, []);
  const clients = useMemo(() => data?.clients.map(client => ({
    ...client,
    ...(data.periods[period]?.[client.id] || emptyRecord())
  })) || [], [data, period]);
  const stats = useMemo(() => {
    const active = clients.filter(c => c.active);
    return {
      active: active.length,
      completed: active.filter(c => c.status === 'completed').length,
      attention: active.filter(c => ['review', 'blocked'].includes(c.status)).length,
      documents: active.reduce((sum, c) => sum + c.loaded, 0),
      pending: active.filter(c => c.status === 'pending').length
    };
  }, [clients]);
  const loadClients = async ids => {
    if (running.current) return;
    const targetPeriod = period;
    const candidates = clients.filter(c => ids.includes(c.id) && c.active && c.status === 'pending' && c.api + (c.documents - c.loaded) * 2 <= 2000);
    if (!candidates.length) {
      setNotice('No hay clientes aptos para cargar. Revisa su estado y cuota.');
      return;
    }
    running.current = true;
    try {
      for (const client of candidates) {
        setJob({
          clientId: client.id,
          name: client.name,
          step: 0,
          period: targetPeriod
        });
        await dashboardService.runLoad(step => setJob({
          clientId: client.id,
          name: client.name,
          step,
          period: targetPeriod
        }));
        update(prev => ({
          ...prev,
          periods: {
            ...prev.periods,
            [targetPeriod]: {
              ...prev.periods[targetPeriod],
              [client.id]: {
                status: 'completed',
                documents: client.documents,
                loaded: client.documents,
                api: client.api + (client.documents - client.loaded) * 2,
                difference: 0
              }
            }
          },
          history: [{
            id: `${Date.now()}-${client.id}`,
            name: client.name,
            period: targetPeriod,
            documents: client.documents - client.loaded,
            date: new Date().toISOString(),
            message: 'Carga completada'
          }, ...prev.history]
        }));
      }
      setNotice(`${candidates.length === 1 ? 'Carga completada' : `${candidates.length} cargas completadas`}. Puedes revisar el resultado en el historial.`);
    } catch {
      setNotice('La carga no pudo completarse. Vuelve a intentarlo.');
    } finally {
      running.current = false;
      setJob(null);
    }
  };
  const addClient = ({
    name,
    rut
  }) => {
    const normalizedRut = rut.replace(/[^0-9kK]/g, '').toUpperCase();
    if (dataRef.current.clients.some(c => c.rut.replace(/[^0-9kK]/g, '').toUpperCase() === normalizedRut)) throw new Error('Ya existe un cliente con ese RUT.');
    update(prev => ({
      ...prev,
      clients: [...prev.clients, {
        id: String(Date.now()),
        name: name.trim(),
        rut: rut.trim(),
        initials: name.trim().split(/\s+/).slice(0, 2).map(w => w[0]).join('').toUpperCase(),
        color: 'purple',
        active: true
      }]
    }));
    setNotice('Cliente agregado a la demostración.');
  };
  const toggleClient = id => {
    if (running.current) return;
    update(prev => ({
      ...prev,
      clients: prev.clients.map(c => c.id === id ? {
        ...c,
        active: !c.active
      } : c)
    }));
  };
  const addSchedule = schedule => {
    update(prev => ({
      ...prev,
      schedules: [...prev.schedules, {
        ...schedule,
        id: String(Date.now()),
        enabled: true
      }]
    }));
    setNotice('Programación guardada en esta demostración.');
  };
  const toggleSchedule = id => update(prev => ({
    ...prev,
    schedules: prev.schedules.map(s => s.id === id ? {
      ...s,
      enabled: !s.enabled
    } : s)
  }));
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
    loadClients,
    addClient,
    toggleClient,
    addSchedule,
    toggleSchedule
  }}>{children}</DashboardContext.Provider>;
}
export function useDashboard() {
  const context = useContext(DashboardContext);
  if (!context) throw new Error('useDashboard requires DashboardProvider');
  return context;
}
