import { useState } from 'react';
import { useDashboard } from '../context/DashboardContext';
import Icon from '../components/Icon';

export default function SettingsView() {
  const { settings, saveLaudus, saveSettings } = useDashboard();
  const [laudus, setLaudus] = useState({ user: '', password: '' });
  const [emails, setEmails] = useState((settings.alertEmails || []).join(', '));
  const [day, setDay] = useState(settings.secondPassDay || 10);
  const [error, setError] = useState('');
  const guard = fn => async e => {
    e.preventDefault();
    setError('');
    try { await fn(); } catch (err) { setError(err.message); }
  };
  return <div className="view-enter"><div className="page-heading"><div><h1>Ajustes<span className="heading-dot">.</span></h1><p>Cuenta de Laudus, alertas y segunda pasada.</p></div></div>
    {error && <p className="error-text" role="alert">{error}</p>}
    <div className="schedules-grid">
      <section className="panel schedule-entry"><span className="stat-icon mint"><Icon name="lock" /></span><span className={`badge ${settings.laudusConfigured ? 'completed' : 'review'}`}>{settings.laudusConfigured ? `Configurada · ${settings.laudusUser}` : 'Sin configurar'}</span><h2>Cuenta de Laudus</h2><p className="muted">Usuario con acceso a las empresas de los clientes. Se guarda cifrada y no se vuelve a mostrar.</p>
        <form onSubmit={guard(async () => { await saveLaudus(laudus); setLaudus({ user: '', password: '' }); })}><label className="field">Usuario<input value={laudus.user} autoComplete="off" onChange={e => setLaudus({ ...laudus, user: e.target.value })} /></label><label className="field">Contraseña<input type="password" autoComplete="new-password" value={laudus.password} onChange={e => setLaudus({ ...laudus, password: e.target.value })} /></label><div className="modal-actions"><button className="button primary" disabled={!laudus.user || !laudus.password}>Guardar cuenta</button></div></form></section>
      <section className="panel schedule-entry"><span className="stat-icon mint"><Icon name="bell" /></span><h2>Alertas y segunda pasada</h2><p className="muted">Correos que reciben el resumen de cada carga y sus alertas, y día del mes en que se cargan las facturas atrasadas.</p>
        <form onSubmit={guard(() => saveSettings({ alertEmails: emails.split(/[,;\s]+/).filter(Boolean), secondPassDay: Number(day) }))}><label className="field">Correos de alerta (separados por coma)<input value={emails} onChange={e => setEmails(e.target.value)} placeholder="eduardo@fijo.cl, equipo@fijo.cl" /></label><label className="field">Día de la segunda pasada<input type="number" min={2} max={28} value={day} onChange={e => setDay(e.target.value)} /></label><div className="modal-actions"><button className="button primary">Guardar ajustes</button></div></form></section>
    </div></div>;
}
