import { useState } from 'react';
import { useAuth } from '../context/AuthContext';
import { useDashboard } from '../context/DashboardContext';
import Icon from './Icon';
import UserProfile from './UserProfile';
import { periodLabel } from '../utils/format';
import { recentPeriods } from '../context/DashboardContext';
const navigation = [['overview', 'Resumen', 'grid'], ['clients', 'Clientes', 'users'], ['inactive-clients', 'Clientes desactivados', 'users'], ['schedule', 'Programación', 'calendar'], ['history', 'Historial de cargas', 'history'], ['settings', 'Ajustes', 'shield']];
export default function Layout({
  view,
  navigate,
  children,
  onHelp
}) {
  const {
    period,
    setPeriod,
    job,
    stats,
    clients,
    settings
  } = useDashboard();
  const { user } = useAuth();
  const [open, setOpen] = useState(false);
  const current = navigation.find(n => n[0] === view);
  const go = target => {
    navigate(target);
    setOpen(false);
  };
  return <div className="app-shell"><a className="skip-link" href="#main">Ir al contenido</a>{open && <button aria-label="Cerrar menú" className="sidebar-scrim" onClick={() => setOpen(false)} />}<aside className={`sidebar ${open ? 'is-open' : ''}`}><a className="brand" href="#overview" onClick={() => setOpen(false)} aria-label="Fijo Consultores, inicio"><span className="brand-symbol"><i /><i /><i /></span><span>fijo<span className="brand-dot">.</span><small>CONSULTORES</small></span></a><div className="workspace"><span className="workspace-icon">F</span><span>Fijo Consultores<small>Espacio de trabajo</small></span><Icon name="down" size={14} /></div><span className="nav-label">PRINCIPAL</span><nav>{navigation.map(([id, label, icon]) => <a key={id} href={`#${id}`} onClick={e => {
          e.preventDefault();
          go(id);
        }} className={`nav-item ${view === id ? 'active' : ''} ${id === 'inactive-clients' ? 'nav-inactive-clients' : ''}`} aria-current={view === id ? 'page' : undefined}><Icon name={icon} size={19} /><span>{label}</span>{id === 'clients' && <small>{stats.active}</small>}{id === 'inactive-clients' && <small>{clients.filter(client => !client.active).length}</small>}</a>)}</nav><div className="sidebar-bottom"><div className="help-card"><span className="help-icon"><Icon name="spark" size={20} /></span><h3>Todo tiene su solución.</h3><p>Te acompañamos en cada carga.</p><button onClick={onHelp}>Centro de ayuda<Icon name="arrow" size={15} /></button></div><div className="secure-note"><Icon name="shield" size={17} /><span>Diseñado para proteger<br /><strong>tu información</strong></span></div><div className="profile"><span className="profile-avatar">{user.initials}<span /></span><span><strong>{user.name}</strong><small>{user.role}</small></span></div></div></aside><div className="main-shell"><header className="topbar"><div className="breadcrumb"><button className="icon-button mobile-menu" aria-label="Abrir menú" aria-expanded={open} onClick={() => setOpen(!open)}><Icon name="menu" /></button><span>Espacio de trabajo</span><Icon name="chevron" size={14} /><strong>{current?.[1]}</strong></div><div className="topbar-right"><button className="icon-button notification" aria-label={`Ver ${stats.attention} alertas`} onClick={() => go('overview')}><Icon name="bell" size={19} />{stats.attention > 0 && <i />}</button><UserProfile busy={!!job} /></div></header><main id="main" className="main-content"><div className="page-topline"><span className="eyebrow">TU OPERACIÓN, MÁS SIMPLE</span><label className="period-select"><Icon name="calendar" size={17} /><span className="sr-only">Seleccionar período</span><select value={period} disabled={!!job} onChange={e => setPeriod(e.target.value)}>{recentPeriods().map(p => <option key={p} value={p}>{periodLabel(p)}</option>)}</select></label></div>{children}<footer className="page-footer"><span>Hecho para que te enfoques en lo importante.</span><span>{settings.laudusConfigured ? <><span className="status-dot" />Laudus configurado</> : 'Falta configurar Laudus en Ajustes'}</span></footer></main></div></div>;
}
