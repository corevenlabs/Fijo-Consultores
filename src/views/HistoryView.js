import { useState } from 'react';
import { useDashboard } from '../context/DashboardContext';
import Icon from '../components/Icon';
import { dateLabel, number, periodLabel } from '../utils/format';
export default function HistoryView() {
  const {
    history,
    period
  } = useDashboard();
  const [query, setQuery] = useState('');
  const filtered = history.filter(h => h.period === period && h.name.toLowerCase().includes(query.toLowerCase()));
  const exportHistory = () => {
    const escape = value => `"${String(value).replaceAll('"', '""')}"`;
    const csv = '\uFEFF' + [['Cliente', 'Período', 'Documentos', 'Fecha', 'Resultado'], ...filtered.map(h => [h.name, h.period, h.documents, dateLabel(h.date), h.message])].map(row => row.map(escape).join(';')).join('\r\n');
    const url = URL.createObjectURL(new Blob([csv], {
      type: 'text/csv;charset=utf-8;'
    }));
    const a = document.createElement('a');
    a.href = url;
    a.download = `historial-fijo-${period}.csv`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  };
  return <div className="view-enter"><div className="page-heading"><div><h1>Cada carga, registrada<span className="heading-dot">.</span></h1><p>Revisa lo que se hizo, para quién y en qué momento.</p></div><button className="button secondary" onClick={exportHistory} disabled={!filtered.length}><Icon name="download" size={18} />Exportar historial</button></div><section className="panel"><div className="panel-heading"><div><h2>Historial de cargas</h2><p>Operaciones de {periodLabel(period)}.</p></div><label className="search"><Icon name="search" size={17} /><input value={query} onChange={e => setQuery(e.target.value)} placeholder="Buscar cliente" aria-label="Buscar en historial" /></label></div><div className="table-scroll"><table><thead><tr><th>CLIENTE</th><th>DOCUMENTOS</th><th>FECHA DE CARGA</th><th>RESULTADO</th></tr></thead><tbody>{filtered.map(h => <tr key={h.id}><td><strong>{h.name}</strong></td><td>{number(h.documents)}</td><td>{dateLabel(h.date)}</td><td><span className={`badge ${h.status === 'completed' ? 'completed' : h.status === 'blocked' ? 'blocked' : 'review'}`}><Icon name={h.status === 'completed' ? 'check' : 'alert'} size={13} />{h.message}</span></td></tr>)}</tbody></table></div>{!filtered.length && <div className="empty"><Icon name="history" size={32} /><h3>Aún no hay cargas para mostrar</h3><p>Las cargas de este período aparecerán aquí.</p></div>}<div className="table-footer">{filtered.length} operaciones registradas</div></section></div>;
}
