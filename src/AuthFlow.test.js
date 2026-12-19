import { act, fireEvent, render, screen } from '@testing-library/react';
import App from './App';
import LoginShowcase from './components/auth/LoginShowcase';
import { installFakeBackend } from './testing/fakeBackend';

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

const flush = async (ms = 0) => { await act(async () => { jest.advanceTimersByTime(ms); }); };

async function signIn(username, password) {
  fireEvent.change(screen.getByLabelText('Usuario'), { target: { value: username } });
  fireEvent.change(screen.getByLabelText('Contraseña'), { target: { value: password } });
  fireEvent.click(screen.getByRole('button', { name: 'Iniciar sesión' }));
  await flush();
}

test('rechaza credenciales incorrectas, entra con las correctas y cierra sesión', async () => {
  installFakeBackend();
  render(<App />);
  await flush();
  expect(screen.getByRole('heading', { name: /Qué bueno/ })).toBeInTheDocument();
  await signIn('eduardo', 'mala');
  expect(screen.getByRole('alert')).toHaveTextContent('Usuario o contraseña incorrectos.');
  expect(screen.queryByRole('navigation')).not.toBeInTheDocument();

  await signIn('eduardo', 'correcta');
  await flush(2520);
  await flush(350);
  expect(screen.getByRole('heading', { name: /Todo bajo control/ })).toBeInTheDocument();
  expect(JSON.stringify(localStorage) + JSON.stringify(sessionStorage)).not.toContain('correcta');

  fireEvent.click(screen.getByRole('button', { name: 'Abrir perfil de Eduardo Fijo' }));
  fireEvent.click(screen.getByRole('button', { name: 'Cerrar sesión' }));
  await flush();
  expect(screen.getByRole('heading', { name: /Qué bueno/ })).toBeInTheDocument();
});

test('muestra y oculta la contraseña', async () => {
  installFakeBackend();
  render(<App />);
  await flush();
  const password = screen.getByLabelText('Contraseña');
  expect(password).toHaveAttribute('type', 'password');
  fireEvent.click(screen.getByRole('button', { name: 'Mostrar contraseña' }));
  expect(password).toHaveAttribute('type', 'text');
  fireEvent.click(screen.getByRole('button', { name: 'Ocultar contraseña' }));
  expect(password).toHaveAttribute('type', 'password');
});

test('una sesión vigente entra directo al panel', async () => {
  installFakeBackend({ loggedIn: true });
  render(<App />);
  await flush();
  await flush();
  expect(screen.getByRole('heading', { name: /Todo bajo control/ })).toBeInTheDocument();
});

test('automatically changes the photographs without playback buttons or carousel dots', () => {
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
  } finally {
    window.matchMedia = original;
  }
});
