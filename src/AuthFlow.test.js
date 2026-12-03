import { act, fireEvent, render, screen } from '@testing-library/react';
import App from './App';
import LoginShowcase from './components/auth/LoginShowcase';
import { DEMO_SESSION_KEY } from './context/AuthContext';

beforeEach(() => {
  localStorage.clear();
  sessionStorage.clear();
  window.location.hash = '';
  jest.spyOn(document, 'hidden', 'get').mockReturnValue(false);
  jest.useFakeTimers('modern');
});

afterEach(() => {
  jest.clearAllTimers();
  jest.useRealTimers();
  jest.restoreAllMocks();
});

test('enters with empty credentials, shows the animated transition, and signs out', async () => {
  render(<App />);
  expect(screen.getByRole('heading', { name: /Qué bueno/ })).toBeInTheDocument();
  expect(screen.queryByRole('navigation')).not.toBeInTheDocument();
  expect(localStorage.getItem('fijo-demo-v1')).toBeNull();

  const submit = screen.getByRole('button', { name: 'Iniciar sesión' });
  fireEvent.click(submit);
  fireEvent.click(submit);
  expect(screen.getByRole('status')).toHaveTextContent('Preparando tu espacio');
  expect(submit).toBeDisabled();
  expect(sessionStorage.getItem(DEMO_SESSION_KEY)).toBeNull();
  expect(screen.queryByRole('navigation')).not.toBeInTheDocument();

  await act(async () => { jest.advanceTimersByTime(2520); });
  await act(async () => { jest.advanceTimersByTime(350); });
  expect(screen.getByRole('heading', { name: /Todo bajo control/ })).toBeInTheDocument();
  expect(sessionStorage.getItem(DEMO_SESSION_KEY)).toBe('active');

  fireEvent.click(screen.getByRole('button', { name: 'Abrir perfil de Soledad C.' }));
  expect(screen.getByRole('region', { name: 'Perfil del usuario' })).toHaveTextContent('Soledad C.');
  fireEvent.click(screen.getByRole('button', { name: 'Cerrar sesión' }));
  expect(screen.getByRole('heading', { name: /Qué bueno/ })).toBeInTheDocument();
  expect(sessionStorage.getItem(DEMO_SESSION_KEY)).toBeNull();
  expect(screen.queryByRole('navigation')).not.toBeInTheDocument();
});

test('supports showing the password without persisting credentials', async () => {
  render(<App />);
  const username = screen.getByLabelText('Usuario');
  const password = screen.getByLabelText('Contraseña');
  fireEvent.change(username, { target: { value: 'demo-user' } });
  fireEvent.change(password, { target: { value: 'test-only-secret' } });
  expect(password).toHaveAttribute('type', 'password');
  fireEvent.click(screen.getByRole('button', { name: 'Mostrar contraseña' }));
  expect(password).toHaveAttribute('type', 'text');
  fireEvent.click(screen.getByRole('button', { name: 'Ocultar contraseña' }));
  expect(password).toHaveAttribute('type', 'password');

  fireEvent.click(screen.getByRole('button', { name: 'Iniciar sesión' }));
  await act(async () => { jest.advanceTimersByTime(2520); });
  await act(async () => { jest.advanceTimersByTime(350); });
  expect(sessionStorage.length).toBe(1);
  expect(sessionStorage.getItem(DEMO_SESSION_KEY)).toBe('active');
  expect(JSON.stringify(localStorage)).not.toContain('test-only-secret');
  expect(JSON.stringify(sessionStorage)).not.toContain('demo-user');
});

test('automatically changes the photographs without playback buttons or carousel dots', () => {
  jest.spyOn(document, 'hidden', 'get').mockReturnValue(false);
  render(<LoginShowcase />);
  expect(screen.getByRole('heading', { name: /Menos tareas manuales/ })).toBeInTheDocument();
  act(() => { jest.advanceTimersByTime(6500); });
  expect(screen.getByRole('heading', { name: /Cada cliente en su lugar/ })).toBeInTheDocument();
  act(() => { jest.advanceTimersByTime(6500); });
  expect(screen.getByRole('heading', { name: /Las cuentas claras/ })).toBeInTheDocument();
  expect(screen.queryByRole('tablist')).not.toBeInTheDocument();
  expect(screen.queryByRole('button')).not.toBeInTheDocument();
});

test('respects reduced motion by keeping the artwork static', () => {
  const original = window.matchMedia;
  window.matchMedia = jest.fn(() => ({ matches: true, addEventListener: jest.fn(), removeEventListener: jest.fn() }));
  try {
    render(<LoginShowcase />);
    act(() => { jest.advanceTimersByTime(20000); });
    expect(screen.getByRole('heading', { name: /Menos tareas manuales/ })).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Pausar animación' })).not.toBeInTheDocument();
  } finally {
    window.matchMedia = original;
  }
});

test('closes the profile with Escape or an outside click and restores keyboard focus', async () => {
  sessionStorage.setItem(DEMO_SESSION_KEY, 'active');
  render(<App />);
  await act(async () => { jest.advanceTimersByTime(350); });
  const profile = screen.getByRole('button', { name: 'Abrir perfil de Soledad C.' });
  fireEvent.click(profile);
  expect(profile).toHaveAttribute('aria-expanded', 'true');
  expect(screen.getByRole('button', { name: 'Cerrar sesión' })).toHaveFocus();
  fireEvent.keyDown(document, { key: 'Escape' });
  expect(screen.queryByRole('region', { name: 'Perfil del usuario' })).not.toBeInTheDocument();
  expect(profile).toHaveFocus();
  expect(profile).toHaveAttribute('aria-expanded', 'false');
  fireEvent.click(profile);
  fireEvent.pointerDown(screen.getByRole('heading', { name: /Todo bajo control/ }));
  expect(screen.queryByRole('region', { name: 'Perfil del usuario' })).not.toBeInTheDocument();
});

test.each(['clients', 'inactive-clients', 'schedule', 'history'])('opens Resumen after signing out from %s and signing in again', async previousView => {
  sessionStorage.setItem(DEMO_SESSION_KEY, 'active');
  window.location.hash = previousView;
  render(<App />);
  await act(async () => { jest.advanceTimersByTime(350); });
  expect(window.location.hash).toBe(`#${previousView}`);
  fireEvent.click(screen.getByRole('button', { name: 'Abrir perfil de Soledad C.' }));
  fireEvent.click(screen.getByRole('button', { name: 'Cerrar sesión' }));
  expect(window.location.hash).toBe('');
  expect(screen.getByRole('heading', { name: /Qué bueno/ })).toBeInTheDocument();

  fireEvent.click(screen.getByRole('button', { name: 'Iniciar sesión' }));
  await act(async () => { jest.advanceTimersByTime(2520); });
  await act(async () => { jest.advanceTimersByTime(350); });
  expect(window.location.hash).toBe('#overview');
  expect(screen.getByRole('heading', { name: /Todo bajo control/ })).toBeInTheDocument();
  expect(screen.getByRole('link', { name: 'Resumen' })).toHaveAttribute('aria-current', 'page');
});
