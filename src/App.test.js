import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import App from './App';
import { DEMO_SESSION_KEY } from './context/AuthContext';
import { dashboardService } from './services/dashboardService';
import { DashboardProvider, useDashboard } from './context/DashboardContext';
beforeEach(() => {
  localStorage.clear();
  sessionStorage.clear();
  sessionStorage.setItem(DEMO_SESSION_KEY, 'active');
  window.location.hash = '';
});
afterEach(() => {
  jest.restoreAllMocks();
});
test('shows the dashboard and opens a review with a concrete explanation', async () => {
  render(<App />);
  await screen.findByRole('heading', {
    name: /Todo bajo control/
  });
  fireEvent.click(screen.getByRole('button', {
    name: /Diferencia por cuadrar/
  }));
  expect(await screen.findByRole('heading', {
    name: 'Detalle del cliente'
  })).toBeInTheDocument();
  expect(screen.getByText(/La carga está pausada/)).toBeInTheDocument();
});
function ContextProbe({
  expose
}) {
  const state = useDashboard();
  expose(state);
  return <div>{state.loading ? 'loading' : 'ready'}</div>;
}
test('loads pending clients once, preserves period history, and refuses blocked clients', async () => {
  let state;
  jest.spyOn(dashboardService, 'runLoad').mockImplementation(async progress => progress(4));
  render(<DashboardProvider><ContextProbe expose={value => {
      state = value;
    }} /></DashboardProvider>);
  await screen.findByText('ready');
  await act(async () => {
    await state.loadClients(['3', '4']);
  });
  expect(state.clients.find(c => c.id === '3').status).toBe('completed');
  expect(state.clients.find(c => c.id === '4').status).toBe('blocked');
  expect(state.history).toHaveLength(2);
  const api = state.clients.find(c => c.id === '3').api;
  await act(async () => {
    await state.loadClients(['3']);
  });
  expect(state.history).toHaveLength(2);
  expect(state.clients.find(c => c.id === '3').api).toBe(api);
  act(() => state.setPeriod('2026-10'));
  expect(state.clients.find(c => c.id === '3').status).toBe('pending');
  act(() => state.setPeriod('2026-11'));
  expect(state.clients.find(c => c.id === '3').status).toBe('completed');
  act(() => state.toggleClient('3'));
  expect(state.clients.find(c => c.id === '3').active).toBe(false);
  expect(state.history).toHaveLength(2);
  expect(state.clients.find(c => c.id === '3').loaded).toBe(128);
});
test('rejects duplicate RUTs and keeps newly created clients in the selected period', async () => {
  let state;
  render(<DashboardProvider><ContextProbe expose={value => {
      state = value;
    }} /></DashboardProvider>);
  await screen.findByText('ready');
  expect(() => state.addClient({
    name: 'Duplicado',
    rut: '761234506'
  })).toThrow('Ya existe un cliente con ese RUT.');
  act(() => state.addClient({
    name: 'Cliente Nuevo',
    rut: '76.123.456-0'
  }));
  expect(state.clients.find(c => c.name === 'Cliente Nuevo').status).toBe('pending');
  await waitFor(() => expect(JSON.parse(localStorage.getItem('fijo-demo-v1')).clients).toHaveLength(9));
});

test('navigates to deactivated clients from the sidebar and restores a client without losing history', async () => {
  window.location.hash = 'clients';
  render(<App />);
  const activeSection = await screen.findByRole('region', { name: 'Clientes activos' });
  expect(screen.queryByRole('region', { name: 'Clientes desactivados' })).not.toBeInTheDocument();

  fireEvent.click(within(activeSection).getByRole('button', { name: /Comercial Los Andes/ }));
  fireEvent.click(screen.getByRole('button', { name: 'Desactivar cliente' }));
  const dialog = screen.getByRole('dialog');
  expect(within(dialog).getByText('Desactivado')).toHaveClass('inactive');
  fireEvent.click(within(dialog).getByRole('button', { name: 'Cerrar ventana' }));
  expect(within(activeSection).queryByRole('button', { name: /Comercial Los Andes/ })).not.toBeInTheDocument();

  const inactiveLink = screen.getByRole('link', { name: /Clientes desactivados/ });
  expect(within(inactiveLink).getByText('1')).toBeInTheDocument();
  fireEvent.click(inactiveLink);
  const inactiveSection = await screen.findByRole('region', { name: 'Clientes desactivados' });
  expect(window.location.hash).toBe('#inactive-clients');
  expect(inactiveLink).toHaveAttribute('aria-current', 'page');
  expect(screen.queryByRole('region', { name: 'Clientes activos' })).not.toBeInTheDocument();
  const inactiveClient = within(inactiveSection).getByText('Comercial Los Andes').closest('button');
  expect(inactiveClient.closest('tr')).toHaveClass('inactive-client-row');
  expect(within(inactiveSection).getByText('Desactivado')).toHaveClass('inactive');
  expect(within(inactiveSection).queryByRole('checkbox')).not.toBeInTheDocument();
  const stored = JSON.parse(localStorage.getItem('fijo-demo-v1'));
  expect(stored.history).toHaveLength(1);
  expect(stored.periods['2026-11']['1'].loaded).toBe(286);

  fireEvent.click(within(inactiveSection).getByRole('button', { name: 'Reactivar Comercial Los Andes' }));
  expect(within(inactiveSection).getByText('No hay clientes desactivados')).toBeInTheDocument();
  expect(within(inactiveLink).getByText('0')).toBeInTheDocument();
  fireEvent.click(screen.getByRole('link', { name: /^Clientes \d/ }));
  const restoredSection = await screen.findByRole('region', { name: 'Clientes activos' });
  expect(within(restoredSection).getByRole('button', { name: /Comercial Los Andes/ })).toBeInTheDocument();
  expect(JSON.parse(localStorage.getItem('fijo-demo-v1')).history).toHaveLength(1);
});
