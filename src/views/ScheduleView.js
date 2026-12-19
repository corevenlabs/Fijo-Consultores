import { useState } from 'react';
import { useDashboard } from '../context/DashboardContext';
import Icon from '../components/Icon';
import Modal from '../components/Modal';
export default function ScheduleView() {
  const {
    schedules,
    addSchedule,
    toggleSchedule
  } = useDashboard();
  const [adding, setAdding] = useState(false);
  const [form, setForm] = useState({
    label: '',
    date: '',
    time: '09:00'
  });
  return <div className="view-enter"><div className="page-heading"><div><h1>Un paso por delante<span className="heading-dot">.</span></h1><p>Organiza las próximas revisiones de compras pendientes.</p></div><button className="button primary" onClick={() => setAdding(true)}><Icon name="plus" size={18} />Nueva programación</button></div><div className="callout schedule-disclaimer"><Icon name="help" /><p>El día 1 y el día de la segunda pasada (ver Ajustes) la carga parte sola. Aquí puedes agregar pasadas extra: a la hora indicada se carga el mes anterior para todos los clientes activos, solo con lo nuevo.</p></div><div className="schedules-grid">{schedules.map(s => <section className="panel schedule-entry" key={s.id}><span className="stat-icon mint"><Icon name="calendar" /></span><span className={`badge ${s.executed ? 'completed' : s.enabled ? 'completed' : 'pending'}`}>{s.executed ? 'Ejecutada' : s.enabled ? 'Activa' : 'Pausada'}</span><h2>{s.label}</h2><p>{new Date(`${s.date}T12:00:00`).toLocaleDateString('es-CL', {
            day: 'numeric',
            month: 'long',
            year: 'numeric'
          })} · {s.time}</p><div className="entry-footer"><small>{s.period ? `Período ${s.period}` : 'Mes anterior'}</small><button className="text-button" onClick={() => toggleSchedule(s.id)}>{s.enabled ? 'Pausar' : 'Reactivar'}<Icon name={s.enabled ? 'clock' : 'arrow'} size={16} /></button></div></section>)}</div>{adding && <Modal title="Programa una revisión" onClose={() => setAdding(false)}><form onSubmit={e => {
        e.preventDefault();
        if (!form.label.trim()) return;
        addSchedule({
          ...form,
          label: form.label.trim()
        });
        setAdding(false);
        setForm({
          label: '',
          date: '',
          time: '09:00'
        });
      }}><label className="field">Nombre de la revisión<input required maxLength={100} value={form.label} onChange={e => setForm({
            ...form,
            label: e.target.value
          })} placeholder="Segunda pasada de compras pendientes" /></label><div className="form-row"><label className="field">Fecha<input type="date" required value={form.date} onChange={e => setForm({
              ...form,
              date: e.target.value
            })} /></label><label className="field">Hora de Chile<input type="time" required value={form.time} onChange={e => setForm({
              ...form,
              time: e.target.value
            })} /></label></div><p className="muted small">Se ejecutará automáticamente a esa hora (hora de Chile).</p><div className="modal-actions"><button type="button" className="button secondary" onClick={() => setAdding(false)}>Cancelar</button><button className="button primary">Guardar programación</button></div></form></Modal>}</div>;
}
