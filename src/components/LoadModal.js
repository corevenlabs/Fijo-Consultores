import { useState } from 'react';
import { useDashboard } from '../context/DashboardContext';
import Modal from './Modal';
import Icon from './Icon';
import { number, periodLabel } from '../utils/format';

export default function LoadModal({ ids, onClose }) {
  const { clients, period, loadClients, job } = useDashboard();
  const eligible = clients.filter(c => c.active && c.siiConfigured);
  const [chosen, setChosen] = useState(ids || eligible.filter(c => c.status === 'pending').map(c => c.id));
  const selected = eligible.filter(c => chosen.includes(c.id));
  const nearQuota = selected.filter(c => c.api > 1900);
  return <Modal title="Prepara tu carga" onClose={onClose}>
    <p className="muted">Se descarga el RCV del SII y se carga en Laudus solo lo que falta.</p>
    <div className="period-summary"><Icon name="calendar" /><span>Período a cargar</span><strong>{periodLabel(period)}</strong></div>
    <div className="load-options">{eligible.map(c => <label className="load-option" key={c.id}><input type="checkbox" checked={chosen.includes(c.id)} onChange={e => setChosen(prev => e.target.checked ? [...prev, c.id] : prev.filter(id => id !== c.id))} /><span className={`avatar small-avatar ${c.color}`}>{c.initials}</span><span><strong>{c.name}</strong><small>{c.status === 'pending' ? 'Sin cargar' : `${number(c.loaded)} ya en Laudus · se agrega solo lo nuevo`} · {number(c.api)} llamadas usadas</small></span></label>)}{!eligible.length && <p className="empty">No hay clientes activos con clave del SII.</p>}</div>
    <div className="callout"><Icon name="shield" /><p>Lo ya cargado no se duplica. Antes de cargar se revisa la cuota de Laudus: si un cliente no alcanza, no se carga a medias y se avisa.</p></div>
    {nearQuota.length > 0 && <p className="error-text">{nearQuota.map(c => c.name).join(', ')}: cuota de Laudus casi agotada este mes.</p>}
    <div className="load-total"><span>{selected.length} cliente(s) seleccionados</span></div>
    <p className="muted small">Simular hace todo el proceso pero no escribe en Laudus: sirve para ver qué se cargaría.</p>
    <div className="modal-actions"><button className="button secondary" onClick={onClose}>Cancelar</button><button className="button secondary" disabled={!selected.length || !!job} onClick={() => { loadClients(selected.map(c => c.id), true); onClose(); }}>Simular</button><button className="button primary" disabled={!selected.length || !!job} onClick={() => { loadClients(selected.map(c => c.id)); onClose(); }}>Confirmar carga<Icon name="arrow" size={17} /></button></div>
  </Modal>;
}
