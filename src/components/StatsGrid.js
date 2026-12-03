import { useDashboard } from '../context/DashboardContext';
import Icon from './Icon';
import { number } from '../utils/format';
export default function StatsGrid() {
  const {
    stats,
    job
  } = useDashboard();
  const items = [{
    label: 'Clientes activos',
    value: stats.active,
    icon: 'users',
    tone: 'purple',
    foot: 'Tu cartera en un solo lugar',
    tag: 'Este mes'
  }, {
    label: 'Cargas completadas',
    value: stats.completed,
    suffix: `/ ${stats.active}`,
    icon: 'check',
    tone: 'mint',
    foot: `${stats.active ? Math.round(stats.completed / stats.active * 100) : 0}% de tu cartera al día`,
    progress: stats.active ? stats.completed / stats.active * 100 : 0
  }, {
    label: 'Necesitan revisión',
    value: stats.attention,
    icon: 'alert',
    tone: 'orange',
    foot: stats.attention ? 'Algunos detalles por resolver' : 'Sin alertas en este período',
    tag: 'Por atender'
  }, {
    label: 'Documentos cargados',
    value: number(stats.documents),
    icon: 'file',
    tone: 'blue',
    foot: job ? 'Procesando una nueva carga…' : 'Registrados en este período',
    tag: 'RCV → Laudus'
  }];
  return <div className="stats-grid">{items.map((item, i) => <article key={item.label} className="stat-card" style={{
      '--row': i
    }}><div className="stat-top"><span>{item.label}</span><span className={`stat-icon ${item.tone}`}><Icon name={item.icon} size={18} /></span></div><div className="stat-value">{item.value}<span>{item.suffix}</span></div><div className="stat-bottom"><small>{item.foot}</small>{item.progress !== undefined ? <span className="mini-progress"><span style={{
            width: `${item.progress}%`
          }} /></span> : <span className={`stat-tag ${item.tone}`}>{item.tag}</span>}</div></article>)}</div>;
}
