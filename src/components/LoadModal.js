import { useState } from 'react';
import { useDashboard } from '../context/DashboardContext';
import Modal from './Modal';
import Icon from './Icon';
import { number, periodLabel } from '../utils/format';
export default function LoadModal({
  ids,
  onClose
}) {
  const {
    clients,
    period,
    loadClients,
    job
  } = useDashboard();
  const [chosen, setChosen] = useState(ids || []);
  const eligible = clients.filter(c => c.active && c.status === 'pending');
  const selected = eligible.filter(c => chosen.includes(c.id));
  const overQuota = selected.some(c => c.api + (c.documents - c.loaded) * 2 > 2000);
  const total = selected.reduce((sum, c) => sum + c.documents - c.loaded, 0);
  return <Modal title="Prepara tu carga" onClose={onClose}><p className="muted">Revisa los clientes y confirma antes de comenzar.</p><div className="period-summary"><Icon name="calendar" /><span>Período a cargar</span><strong>{periodLabel(period)}</strong></div><div className="load-options">{eligible.map(c => <label className="load-option" key={c.id}><input type="checkbox" checked={chosen.includes(c.id)} onChange={e => setChosen(prev => e.target.checked ? [...prev, c.id] : prev.filter(id => id !== c.id))} /><span className={`avatar small-avatar ${c.color}`}>{c.initials}</span><span><strong>{c.name}</strong><small>{number(c.documents - c.loaded)} documentos pendientes</small></span></label>)}{!eligible.length && <p className="empty">No hay clientes pendientes en este período.</p>}</div><div className="callout"><Icon name="shield" /><p>Los documentos ya cargados se excluyen en esta simulación. No se envía información a SII ni Laudus.</p></div>{overQuota && <p className="error-text">La estimación supera la cuota de un cliente. Desmárcalo para continuar.</p>}<div className="load-total"><span>{selected.length} cliente(s) seleccionados</span><strong>{number(total)} documentos</strong></div><div className="modal-actions"><button className="button secondary" onClick={onClose}>Cancelar</button><button className="button primary" disabled={!selected.length || overQuota || !!job} onClick={() => {
        loadClients(chosen);
        onClose();
      }}>Confirmar carga<Icon name="arrow" size={17} /></button></div><p className="demo-note">Modo demostración · Estimación de 2 llamadas por documento</p></Modal>;
}
