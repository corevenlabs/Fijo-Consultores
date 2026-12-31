import { useMemo, useState } from 'react';
import { useDashboard } from '../context/DashboardContext';
import Icon from './Icon';
import StatusBadge from './StatusBadge';
import { number } from '../utils/format';
export default function ClientTable({
  onDetail,
  onLoad,
  management = false,
  inactive = false
}) {
  const {
    clients,
    job,
    period,
    toggleClient
  } = useDashboard();
  const [query, setQuery] = useState('');
  const noClients = !inactive && !query && !clients.some(c => c.active);
  const [filter, setFilter] = useState('all');
  const [selected, setSelected] = useState([]);
  const [page, setPage] = useState(1);
  const sectionClients = useMemo(() => clients.filter(c => inactive ? !c.active : c.active), [clients, inactive]);
  const filtered = useMemo(() => sectionClients.filter(c => `${c.name} ${c.rut}`.toLowerCase().includes(query.toLowerCase()) && (filter === 'all' || (filter === 'attention' ? ['review', 'blocked'].includes(c.status) : c.status === filter))), [sectionClients, query, filter]);
  const pages = Math.max(1, Math.ceil(filtered.length / 6));
  const current = Math.min(page, pages);
  const visible = filtered.slice((current - 1) * 6, current * 6);
  const selectable = filtered.filter(c => c.active && c.siiConfigured).map(c => c.id);
  const selectedEligible = selected.filter(id => selectable.includes(id));
  return <section className={`panel clients-panel ${inactive ? 'inactive-clients-panel' : ''}`} aria-label={inactive ? 'Clientes desactivados' : 'Clientes activos'}><div className="panel-heading"><div><h2>{inactive ? 'Clientes desactivados' : management ? 'Clientes activos' : 'Tus clientes, al día'}</h2><p>{inactive ? 'Su historial se conserva. Puedes reactivarlos cuando lo necesites.' : management ? 'Administra tu cartera sin perder su historial.' : 'Una vista clara de cada carga. Tú tienes el control.'}</p></div><span className="count-label">{sectionClients.length} clientes</span></div><div className="table-toolbar">{!inactive && <div className="tabs">{[['all', 'Todos'], ['attention', 'Por revisar'], ['pending', 'Por cargar'], ['completed', 'Completados']].map(([value, label]) => <button key={value} className={filter === value ? 'selected' : ''} onClick={() => {
          setFilter(value);
          setPage(1);
        }} aria-pressed={filter === value}>{label}{value === 'attention' && <span>{sectionClients.filter(c => ['review', 'blocked'].includes(c.status)).length}</span>}</button>)}</div>}<label className="search"><Icon name="search" size={17} /><input aria-label={inactive ? 'Buscar cliente desactivado por nombre o RUT' : 'Buscar cliente por nombre o RUT'} value={query} onChange={e => {
          setQuery(e.target.value);
          setPage(1);
        }} placeholder="Buscar cliente o RUT" /></label></div>{selectedEligible.length > 0 && <div className="selection-bar"><span>{selectedEligible.length} clientes seleccionados</span><button disabled={!!job} onClick={() => onLoad(selectedEligible)}>Preparar cargas <Icon name="arrow" size={15} /></button></div>}<div className="table-scroll"><table><thead><tr>{!inactive && <th className="checkbox-cell"><input type="checkbox" aria-label="Seleccionar clientes aptos" disabled={!selectable.length || !!job} checked={selectable.length > 0 && selectedEligible.length === selectable.length} onChange={e => setSelected(e.target.checked ? selectable : [])} /></th>}<th>CLIENTE</th><th>{inactive ? 'ESTADO' : 'ESTADO DE CARGA'}</th><th>DOCUMENTOS</th><th>ACCIÓN</th></tr></thead><tbody key={period}>{visible.map((c, i) => {
            const busy = job?.clientId === c.id && job.period === period;
            return <tr key={c.id} className={inactive ? 'inactive-client-row' : ''} style={{
              '--row': i
            }}>{!inactive && <td><input type="checkbox" aria-label={`Seleccionar ${c.name}`} disabled={!c.active || !c.siiConfigured || !!job} checked={selectedEligible.includes(c.id)} onChange={e => setSelected(prev => e.target.checked ? [...prev, c.id] : prev.filter(id => id !== c.id))} /></td>}<td><button className="client-name" onClick={() => onDetail(c.id)}><span className={`avatar ${inactive ? 'inactive' : c.color}`}>{c.initials}</span><span><strong>{c.name}</strong><small>{c.rut}</small></span></button></td><td>{inactive ? <StatusBadge status="inactive" /> : busy ? <span className="badge processing"><span className="spinner" />Procesando</span> : <StatusBadge status={c.status} />}</td><td><span className="doc-count">{number(c.loaded)} <span>/ {number(c.documents)}</span></span></td><td>{inactive ? <button className="row-action" disabled={!!job} onClick={() => toggleClient(c.id)} aria-label={`Reactivar ${c.name}`}>Reactivar<Icon name="history" size={15} /></button> : c.active && c.siiConfigured && c.status === 'pending' ? <button className="row-action" disabled={!!job} onClick={() => onLoad([c.id])}>{busy ? 'Cargando…' : 'Cargar mes'}<Icon name={busy ? 'clock' : 'arrow'} size={15} /></button> : <button className="row-action subtle" onClick={() => onDetail(c.id)}>{['review', 'blocked'].includes(c.status) ? 'Revisar' : 'Ver detalle'}<Icon name="chevron" size={15} /></button>}</td></tr>;
          })}</tbody></table></div>{!filtered.length && <div className="empty"><Icon name={inactive && !query ? 'users' : 'search'} size={28} /><h3>{inactive && !query ? 'No hay clientes desactivados' : noClients ? 'Aún no tienes clientes' : 'No encontramos clientes'}</h3><p>{inactive && !query ? 'Los clientes que desactives aparecerán aquí con su historial.' : noClients ? 'Agrega el primero en Clientes → Nuevo cliente, con su RUT y su clave del SII.' : 'Prueba con otro nombre o cambia el filtro.'}</p></div>}<div className="table-footer"><span>Mostrando {filtered.length ? (current - 1) * 6 + 1 : 0}–{Math.min(current * 6, filtered.length)} de {filtered.length} clientes</span><div><button className="pagination-arrow" disabled={current === 1} aria-label="Página anterior" onClick={() => setPage(current - 1)}>‹</button>{Array.from({
          length: pages
        }, (_, i) => <button key={i} className={`page-button ${current === i + 1 ? 'active' : ''}`} onClick={() => setPage(i + 1)} aria-label={`Página ${i + 1}`} aria-current={current === i + 1 ? 'page' : undefined}>{i + 1}</button>)}<button className="pagination-arrow" disabled={current === pages} aria-label="Página siguiente" onClick={() => setPage(current + 1)}>›</button></div></div></section>;
}
