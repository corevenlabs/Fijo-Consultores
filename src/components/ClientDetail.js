import { useState } from 'react';
import Modal from './Modal';
import StatusBadge from './StatusBadge';
import Icon from './Icon';
import { useDashboard } from '../context/DashboardContext';
import { money, number, periodLabel } from '../utils/format';

const ALERTS = {
  falla_sii: 'SII',
  archivo: 'Archivo',
  falla_laudus: 'Laudus',
  diferencias: 'Cuadratura',
  rechazados: 'Rechazados',
  cuota: 'Cuota',
  impuestos: 'Impuestos',
  no_ejecutada: 'Corrida',
};

export default function ClientDetail({ clientId, onClose, onLoad }) {
  const { clients, period, toggleClient, job, revertClient, uploadRcv, updateClient } = useDashboard();
  const [mode, setMode] = useState(null); // 'revert' | 'upload' | 'password'
  const [files, setFiles] = useState({});
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const client = clients.find(c => c.id === clientId);
  if (!client) return null;
  const busy = !!job;
  const suppliers = Object.entries(client.newSuppliers || {});
  const alerts = client.alerts || [];
  const sim = client.simulation;
  const issues = client.issuesDocs || [];
  const docLabel = key => { const [op, type, folio] = key.split('|'); return `${op === 'COMPRA' ? 'Compra' : 'Venta'} tipo ${type} folio ${folio}`; };

  const savePassword = async e => {
    e.preventDefault();
    if (!password) return;
    try {
      await updateClient(client.id, { siiPassword: password });
      setPassword('');
      setMode(null);
    } catch (err) {
      setError(err.message);
    }
  };

  return <Modal title="Detalle del cliente" onClose={onClose}>
    <div className={`detail-identity ${!client.active ? 'inactive-client-identity' : ''}`}><span className={`avatar ${client.active ? client.color : 'inactive'}`}>{client.initials}</span><div><h3>{client.name}</h3><p>{client.rut}{client.laudusVatId ? ` · Laudus ${client.laudusVatId}` : ''}</p>{!client.active && <StatusBadge status="inactive" />}</div></div>
    <div className="detail-period"><span>{periodLabel(period)}</span><StatusBadge status={client.status} /></div>
    <div className="detail-grid"><div><small>Documentos en el RCV</small><strong>{number(client.documents)}</strong></div><div><small>Documentos en Laudus</small><strong>{number(client.loaded)}</strong></div><div><small>Diferencia por revisar</small><strong>{money(client.difference)}</strong></div><div><small>Llamadas API del mes</small><strong>{number(client.api)} <small>/ 2.000</small></strong></div></div>
    {client.active && !client.siiConfigured && <div className="callout warning"><Icon name="lock" /><p>Falta la clave del SII. Sin ella no se puede descargar su RCV.</p></div>}
    {alerts.map((a, i) => <div className="callout warning" key={i}><Icon name={a.tipo === 'falla_laudus' && /bloque/i.test(a.mensaje) ? 'lock' : 'alert'} /><p><strong>{ALERTS[a.tipo] || a.tipo}:</strong> {a.mensaje}</p></div>)}
    {sim && (sim.alerts || []).map((a, i) => <div className="callout warning" key={`sim-${i}`}><Icon name="alert" /><p><strong>Simulación · {ALERTS[a.tipo] || a.tipo}:</strong> {a.mensaje}</p></div>)}
    {sim && !(sim.alerts || []).some(a => ['falla_sii', 'falla_laudus', 'no_ejecutada', 'archivo'].includes(a.tipo)) && <div className="callout"><Icon name="spark" /><p><strong>Última simulación:</strong> {number(sim.documents)} documento(s) en el RCV, {number(sim.toLoad || 0)} se cargarían y {number(sim.loaded)} ya estaban en Laudus.{(sim.issuesCount || 0) > 0 ? ` ${sim.issuesCount} no se podrían cargar automáticamente: ${(sim.issuesDocs || []).slice(0, 3).map(d => `${docLabel(d.key)} (${d.message})`).join('; ')}${sim.issuesCount > 3 ? '…' : ''}` : ''}</p></div>}
    {issues.length > 0 && <div className="callout warning"><Icon name="alert" /><div><p><strong>{client.issuesCount} documento(s) para revisar o cargar a mano:</strong></p><ul className="issue-list">{issues.slice(0, 8).map(d => <li key={d.key}>{docLabel(d.key)}: {d.message}</li>)}</ul>{client.issuesCount > 8 && <p className="muted small">Y {client.issuesCount - 8} más en el historial.</p>}</div></div>}
    {suppliers.length > 0 && <div className="callout"><Icon name="users" /><p><strong>{suppliers.length} proveedor(es) nuevo(s) sin cuenta contable</strong>: {suppliers.slice(0, 5).map(([rut, name]) => `${name || rut}`).join(', ')}{suppliers.length > 5 ? '…' : ''}. Asígnales la cuenta en Laudus.</p></div>}

    {mode === 'revert' && <div className="callout warning"><Icon name="alert" /><p>Se quitarán de Laudus <strong>solo los documentos que cargó el sistema</strong> para {periodLabel(period)}: las compras se eliminan y las ventas se anulan (Laudus no permite borrarlas). Lo ingresado a mano no se toca. Los documentos con pagos o de un mes bloqueado no se eliminan.</p></div>}
    {mode === 'upload' && <div className="upload-fields"><label className="field">RCV de compras (CSV del SII)<input type="file" accept=".csv,text/csv" onChange={e => setFiles({ ...files, purchases: e.target.files[0] })} /></label><label className="field">RCV de ventas (CSV del SII)<input type="file" accept=".csv,text/csv" onChange={e => setFiles({ ...files, sales: e.target.files[0] })} /></label></div>}
    {mode === 'password' && <form onSubmit={savePassword}><label className="field">Nueva clave del SII<input type="password" autoComplete="new-password" value={password} onChange={e => setPassword(e.target.value)} /></label></form>}
    {error && <p className="error-text" role="alert">{error}</p>}

    <p className="muted small">Desactivar un cliente elimina su clave del SII y conserva sus cargas y su historial.</p>
    <div className="modal-actions">
      {!mode && <>
        <button className="button secondary" disabled={busy} onClick={() => toggleClient(client.id)}>{client.active ? 'Desactivar cliente' : 'Reactivar cliente'}</button>
        {client.active && <button className="button secondary" disabled={busy} onClick={() => setMode('password')}>{client.siiConfigured ? 'Cambiar clave SII' : 'Agregar clave SII'}</button>}
        {client.active && <button className="button secondary" disabled={busy} onClick={() => setMode('upload')}>Subir CSV</button>}
        {client.active && client.loaded > 0 && <button className="button secondary" disabled={busy} onClick={() => setMode('revert')}>Revertir carga</button>}
        {client.active && client.siiConfigured && <button className="button primary" disabled={busy} onClick={() => onLoad([client.id])}>{client.status === 'pending' ? 'Preparar carga' : 'Volver a cargar'}<Icon name="arrow" size={17} /></button>}
      </>}
      {mode && <button className="button secondary" onClick={() => { setMode(null); setError(''); }}>Cancelar</button>}
      {mode === 'revert' && <button className="button primary" disabled={busy} onClick={() => { setMode(null); revertClient(client.id); onClose(); }}>Confirmar reversa</button>}
      {mode === 'upload' && <button className="button primary" disabled={busy || (!files.purchases && !files.sales)} onClick={() => { setMode(null); uploadRcv(client.id, files); onClose(); }}>Cargar archivos<Icon name="arrow" size={17} /></button>}
      {mode === 'password' && <button className="button primary" disabled={!password} onClick={savePassword}>Guardar clave</button>}
    </div>
  </Modal>;
}
