import { useDashboard } from '../context/DashboardContext';
import StatsGrid from '../components/StatsGrid';
import ProcessTracker from '../components/ProcessTracker';
import ClientTable from '../components/ClientTable';
import Icon from '../components/Icon';
import { dateLabel, number } from '../utils/format';
export default function OverviewView({
  onLoad,
  onDetail,
  navigate
}) {
  const {
    clients,
    job,
    history,
    schedules
  } = useDashboard();
  const alerts = clients.filter(c => c.active && ['review', 'blocked'].includes(c.status));
  const next = schedules.filter(s => s.enabled).sort((a, b) => `${a.date}T${a.time}`.localeCompare(`${b.date}T${b.time}`))[0];
  return <div className="view-enter"><div className="page-heading"><div><h1>Todo bajo control<span className="heading-dot">.</span></h1><p>Menos trabajo manual. Más tranquilidad para tu equipo.</p></div><button className="button primary" onClick={() => onLoad()} disabled={!!job}><Icon name="plus" size={18} />Preparar carga</button></div><StatsGrid /><ProcessTracker /><div className="dashboard-grid"><ClientTable onDetail={onDetail} onLoad={onLoad} /><aside className="insights-column"><section className="panel attention-panel"><div className="panel-heading compact"><h2>Un poco de atención</h2><span className="attention-number">{alerts.length}</span></div><p className="panel-subtitle">Nosotros lo detectamos. Tú decides.</p>{alerts.length ? alerts.map(c => <button className="alert-item" key={c.id} onClick={() => onDetail(c.id)}><span className={`alert-icon ${c.status === 'blocked' ? 'pink' : 'orange'}`}><Icon name={c.status === 'blocked' ? 'lock' : 'alert'} size={18} /></span><span><strong>{c.status === 'blocked' ? 'Período bloqueado' : 'Diferencia por cuadrar'}</strong><small>{c.name}</small><span className="alert-link">{c.status === 'blocked' ? 'Ver cómo resolverlo' : 'Revisar diferencia'}<Icon name="arrow" size={12} /></span></span><Icon name="chevron" size={15} /></button>) : <div className="all-clear"><Icon name="check" /><p>¡Todo en orden! No hay alertas.</p></div>}<div className="quota-tip"><Icon name="shield" size={16} /><span>También revisamos tu cuota API antes de cada carga.</span></div></section><section className="schedule-card"><div className="schedule-card-top"><span className="schedule-icon"><Icon name="calendar" size={20} /></span><span className="schedule-label">AUTOMATIZA TU MES</span><span className="decorative-orbit" /></div><h2>{next ? 'Tu próxima pasada' : 'Deja tu mes preparado'}</h2>{next ? <><div className="next-date">{new Date(`${next.date}T12:00:00`).toLocaleDateString('es-CL', {
                day: 'numeric',
                month: 'short'
              }).replace('.', '')}<span>· {next.time}</span></div><p>{next.label}</p><span className="schedule-demo"><span className="status-dot" />Programación activa</span></> : <p>Define cuándo volver a revisar las compras pendientes.</p>}<button onClick={() => navigate('schedule')}>Ver programación<Icon name="arrow" size={17} /></button></section></aside></div><section className="panel activity-panel"><div className="panel-heading compact"><div className="activity-title"><span className="activity-dot" /><h2>Lo último que pasó</h2></div><button className="text-button" onClick={() => navigate('history')}>Ver historial<Icon name="arrow" size={15} /></button></div>{history.length ? <div className="activity-row"><span className="activity-check"><Icon name="check" size={17} /></span><div><strong>{history[0].name}</strong><span>{history[0].message} · {number(history[0].documents)} documentos</span></div><time>{dateLabel(history[0].date)}</time><span className="activity-success">{history[0].status === 'completed' ? 'Completado' : 'Por revisar'}</span></div> : <p className="muted">Las nuevas cargas aparecerán aquí.</p>}</section></div>;
}
