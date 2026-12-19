import { useEffect, useState } from 'react';
import { AuthProvider, useAuth } from './context/AuthContext';
import LoginView from './views/LoginView';
import { DashboardProvider, useDashboard } from './context/DashboardContext';
import Layout from './components/Layout';
import LoadModal from './components/LoadModal';
import ClientDetail from './components/ClientDetail';
import Modal from './components/Modal';
import Icon from './components/Icon';
import OverviewView from './views/OverviewView';
import ClientsView from './views/ClientsView';
import InactiveClientsView from './views/InactiveClientsView';
import ScheduleView from './views/ScheduleView';
import HistoryView from './views/HistoryView';
import SettingsView from './views/SettingsView';
import './App.css';
const getView = () => ['overview', 'clients', 'inactive-clients', 'schedule', 'history', 'settings'].includes(window.location.hash.slice(1)) ? window.location.hash.slice(1) : 'overview';
function Dashboard() {
  const {
    loading,
    error,
    notice
  } = useDashboard();
  const [view, setView] = useState(getView);
  const [load, setLoad] = useState(null);
  const [detail, setDetail] = useState(null);
  const [help, setHelp] = useState(false);
  useEffect(() => {
    const handler = () => {
      setView(getView());
      setDetail(null);
      setLoad(null);
    };
    window.addEventListener('hashchange', handler);
    return () => window.removeEventListener('hashchange', handler);
  }, []);
  const navigate = target => {
    window.location.hash = target;
  };
  const onLoad = ids => {
    setDetail(null);
    setLoad({
      ids
    });
  };
  const views = {
    overview: <OverviewView onLoad={onLoad} onDetail={setDetail} navigate={navigate} />,
    clients: <ClientsView onLoad={onLoad} onDetail={setDetail} />,
    'inactive-clients': <InactiveClientsView onDetail={setDetail} />,
    schedule: <ScheduleView />,
    history: <HistoryView />,
    settings: <SettingsView />
  };
  return <Layout view={view} navigate={navigate} onHelp={() => setHelp(true)}>{loading ? <div className="loading-state" role="status"><span className="spinner" /><h2>Preparando tu espacio…</h2><p>Todo lo que necesitas, en un solo lugar.</p></div> : error ? <div className="empty" role="alert"><Icon name="alert" size={32} /><h2>No pudimos cargar tu espacio</h2><p>{error}</p><button className="button primary" onClick={() => window.location.reload()}>Volver a intentar</button></div> : views[view]}{load && <LoadModal ids={load.ids} onClose={() => setLoad(null)} />}{detail && <ClientDetail clientId={detail} onClose={() => setDetail(null)} onLoad={onLoad} />}{help && <Modal title="Te acompañamos en cada paso" onClose={() => setHelp(false)}><p className="muted">Así funciona la carga automática del RCV en Laudus.</p><div className="help-steps"><div><span>1</span><p><strong>Elige el período</strong>Usa el selector superior para trabajar en un mes.</p></div><div><span>2</span><p><strong>Prepara una carga</strong>Pulsa “Cargar mes” junto a un cliente, o selecciona varios.</p></div><div><span>3</span><p><strong>Revisa y confirma</strong>Lo ya cargado nunca se duplica: puedes volver a cargar un mes sin riesgo.</p></div><div><span>4</span><p><strong>Consulta el resultado</strong>Las alertas explican los problemas y el historial registra las cargas.</p></div></div><div className="callout"><Icon name="shield" /><p>El día 1 de cada mes la carga parte sola para todos los clientes activos. Si algo sale mal, puedes revertir la carga de un cliente desde su detalle y volver a cargarla.</p></div></Modal>}{notice && <div className="toast" role="status"><span className="toast-icon"><Icon name="check" size={18} /></span>{notice}</div>}</Layout>;
}
function AuthGate() {
  const { authenticated, checking } = useAuth();
  if (checking) return <div className="loading-state" role="status"><span className="spinner" /><h2>Preparando tu espacio…</h2></div>;
  return authenticated ? <DashboardProvider><Dashboard /></DashboardProvider> : <LoginView />;
}

export default function App() {
  return <AuthProvider><AuthGate /></AuthProvider>;
}
