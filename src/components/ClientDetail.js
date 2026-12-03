import Modal from './Modal';
import StatusBadge from './StatusBadge';
import Icon from './Icon';
import { useDashboard } from '../context/DashboardContext';
import { money, number, periodLabel } from '../utils/format';
export default function ClientDetail({
  clientId,
  onClose,
  onLoad
}) {
  const {
    clients,
    period,
    toggleClient,
    job
  } = useDashboard();
  const client = clients.find(c => c.id === clientId);
  if (!client) return null;
  return <Modal title="Detalle del cliente" onClose={onClose}><div className={`detail-identity ${!client.active ? 'inactive-client-identity' : ''}`}><span className={`avatar ${client.active ? client.color : 'inactive'}`}>{client.initials}</span><div><h3>{client.name}</h3><p>{client.rut}</p>{!client.active && <StatusBadge status="inactive" />}</div></div><div className="detail-period"><span>{periodLabel(period)}</span><StatusBadge status={client.status} /></div><div className="detail-grid"><div><small>Documentos encontrados</small><strong>{number(client.documents)}</strong></div><div><small>Documentos cargados</small><strong>{number(client.loaded)}</strong></div><div><small>Diferencia por revisar</small><strong>{money(client.difference)}</strong></div><div><small>Llamadas API del mes</small><strong>{number(client.api)} <small>/ 2.000</small></strong></div></div>{client.status === 'review' && <div className="callout warning"><Icon name="alert" /><p>Hay una diferencia de {money(client.difference)}. La carga está pausada hasta revisar los documentos con el equipo contable. Esta demostración no incluye documentos tributarios reales.</p></div>}{client.status === 'blocked' && <div className="callout warning"><Icon name="lock" /><p>El período está cerrado en Laudus. Solicita su apertura y vuelve a verificar antes de cargar. No se han enviado documentos.</p></div>}<p className="muted small">Desactivar un cliente conserva sus cargas y su historial.</p><div className="modal-actions"><button className="button secondary" disabled={!!job} onClick={() => toggleClient(client.id)}>{client.active ? 'Desactivar cliente' : 'Reactivar cliente'}</button>{client.active && client.status === 'pending' && <button className="button primary" disabled={!!job} onClick={() => onLoad([client.id])}>Preparar carga<Icon name="arrow" size={17} /></button>}</div></Modal>;
}
