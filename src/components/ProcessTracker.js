import Icon from './Icon';
import { useDashboard } from '../context/DashboardContext';
export default function ProcessTracker() {
  const {
    job
  } = useDashboard();
  return <section className={`process-panel ${job ? 'is-processing' : ''}`} aria-live="polite"><div className="process-title"><span className="process-symbol"><Icon name="spark" size={19} /></span><div><strong>{job ? `Cargando ${job.name}` : 'De principio a fin, conectado'}</strong><small>{job ? 'Puedes seguir navegando mientras procesamos.' : 'Así viajan tus documentos del SII a Laudus.'}</small></div></div><div className="process-steps">{['Descarga RCV', 'Validación', 'Cuadratura', 'Carga en Laudus'].map((label, i) => <div className={`process-step ${job && job.step === i ? 'current' : ''} ${job && job.step > i ? 'done' : ''}`} key={label}><span>{job && job.step > i ? <Icon name="check" size={12} /> : i + 1}</span><small>{label}</small>{i < 3 && <i />}</div>)}</div><span className="process-state"><span className={job ? 'pulsing-dot' : 'status-dot'} />{job ? 'En proceso' : 'Listo para comenzar'}</span></section>;
}
