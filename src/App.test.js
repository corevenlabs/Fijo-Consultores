import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import App from './App';
import { installFakeBackend } from './testing/fakeBackend';

let backend;
beforeEach(() => {
  window.location.hash = '';
  backend = installFakeBackend({ loggedIn: true });
});
afterEach(() => jest.restoreAllMocks());

test('muestra el panel con datos del servidor y explica la alerta de un cliente', async () => {
  render(<App />);
  await screen.findByRole('heading', { name: /Todo bajo control/ });
  fireEvent.click(screen.getByRole('button', { name: /Diferencia por cuadrar/ }));
  const dialog = await screen.findByRole('dialog');
  expect(within(dialog).getByText(/no cuadra con el RCV/)).toBeInTheDocument();
  expect(within(dialog).getByRole('button', { name: 'Revertir carga' })).toBeInTheDocument();
});

test('carga un cliente y luego revierte su carga desde el detalle', async () => {
  window.location.hash = 'clients';
  render(<App />);
  const section = await screen.findByRole('region', { name: 'Clientes activos' });
  fireEvent.click(within(section).getByRole('button', { name: 'Cargar mes' }));
  fireEvent.click(await screen.findByRole('button', { name: /Confirmar carga/ }));
  expect(await screen.findByText(/Carga completada/)).toBeInTheDocument();
  const load = backend.calls.find(c => c.path === '/loads');
  expect(load.headers['Idempotency-Key']).toBeTruthy();
  expect(load.body.clientIds).toEqual(['761234501']);

  fireEvent.click(within(section).getByRole('button', { name: /Comercial Los Andes/ }));
  fireEvent.click(await screen.findByRole('button', { name: 'Revertir carga' }));
  expect(screen.getByText(/solo los documentos que cargó el sistema/)).toBeInTheDocument();
  fireEvent.click(screen.getByRole('button', { name: 'Confirmar reversa' }));
  expect(await screen.findByText(/Reversa terminada: 10 documento/)).toBeInTheDocument();
});

test('agrega un cliente con clave del SII y rechaza un RUT duplicado', async () => {
  window.location.hash = 'clients';
  render(<App />);
  await screen.findByRole('region', { name: 'Clientes activos' });
  const open = () => fireEvent.click(screen.getByRole('button', { name: /Nuevo cliente/ }));
  const fill = (name, rut) => {
    fireEvent.change(screen.getByLabelText('Nombre o razón social'), { target: { value: name } });
    fireEvent.change(screen.getByLabelText('RUT de la empresa'), { target: { value: rut } });
    fireEvent.change(screen.getByLabelText('Clave del SII'), { target: { value: 'clave-sii' } });
    fireEvent.click(screen.getByRole('button', { name: /Agregar cliente/ }));
  };
  open();
  fill('Duplicado', '76.123.450-1');
  expect(await screen.findByText('Ya existe un cliente con ese RUT.')).toBeInTheDocument();
  fireEvent.click(screen.getByRole('button', { name: 'Cancelar' }));
  open();
  fill('Cliente Nuevo', '76.123.456-0');
  await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
  const post = backend.calls.filter(c => c.path === '/clients' && c.method === 'POST').at(-1);
  expect(post.body).toMatchObject({ name: 'Cliente Nuevo', siiPassword: 'clave-sii', laudusVatId: '76.123.456-0' });
  expect(await screen.findByRole('button', { name: /Cliente Nuevo/ })).toBeInTheDocument();
});

test('desactiva un cliente (borra su clave) y lo reactiva desde clientes desactivados', async () => {
  window.location.hash = 'clients';
  render(<App />);
  const section = await screen.findByRole('region', { name: 'Clientes activos' });
  fireEvent.click(within(section).getByRole('button', { name: /Comercial Los Andes/ }));
  fireEvent.click(screen.getByRole('button', { name: 'Desactivar cliente' }));
  await waitFor(() => expect(backend.clients[0].active).toBe(false));
  expect(backend.clients[0].siiConfigured).toBe(false);
  fireEvent.click(screen.getByRole('button', { name: 'Cerrar ventana' }));
  fireEvent.click(screen.getByRole('link', { name: /Clientes desactivados/ }));
  const inactive = await screen.findByRole('region', { name: 'Clientes desactivados' });
  fireEvent.click(within(inactive).getByRole('button', { name: 'Reactivar Comercial Los Andes' }));
  await waitFor(() => expect(within(inactive).getByText('No hay clientes desactivados')).toBeInTheDocument());
});
