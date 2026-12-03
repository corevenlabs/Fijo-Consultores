import { ApiError, createApiClient } from './apiClient';
import { createIntegrationService } from './integrationService';
const response = (status, data) => ({ status, ok: status >= 200 && status < 300, text: async () => typeof data === 'string' ? data : JSON.stringify(data) });

test('encodes filters, includes session cookies, and sends JSON with CSRF on mutations', async () => {
  const fetchImpl = jest.fn().mockResolvedValue(response(200, { id: 'client-1' }));
  const client = createApiClient({ baseUrl: '/api/', fetchImpl, getCsrfToken: () => 'csrf-test' });
  await client.request('/clients', { query: { search: 'A & B', active: false, ignored: undefined } });
  expect(fetchImpl).toHaveBeenLastCalledWith('/api/clients?search=A+%26+B&active=false', expect.objectContaining({ credentials: 'include' }));
  await client.request('/clients', { method: 'POST', body: { name: 'Cliente' } });
  expect(fetchImpl).toHaveBeenLastCalledWith('/api/clients', expect.objectContaining({
    method: 'POST', body: '{"name":"Cliente"}', headers: expect.objectContaining({ 'X-CSRF-Token': 'csrf-test' }),
  }));
});

test('preserves structured API errors and handles expired sessions', async () => {
  const expired = jest.fn();
  const fetchImpl = jest.fn().mockResolvedValue(response(401, { code: 'SESSION_EXPIRED', message: 'Inicia sesión.' }));
  const client = createApiClient({ fetchImpl, onUnauthorized: expired });
  await expect(client.request('/auth/session')).rejects.toMatchObject({ status: 401, code: 'SESSION_EXPIRED' });
  expect(expired).toHaveBeenCalledTimes(1);
  fetchImpl.mockResolvedValueOnce(response(200, '<html>Unavailable</html>'));
  await expect(client.request('/clients')).rejects.toBeInstanceOf(ApiError);
  fetchImpl.mockResolvedValueOnce(response(204, ''));
  await expect(client.request('/auth/logout', { method: 'POST' })).resolves.toBeNull();
});

test('aborts slow requests and clears the timeout', async () => {
  jest.useFakeTimers();
  try {
    const fetchImpl = jest.fn((url, options) => new Promise((resolve, reject) => {
      options.signal.addEventListener('abort', () => reject(new Error('aborted')));
    }));
    const client = createApiClient({ fetchImpl, timeoutMs: 100 });
    const pending = client.request('/dashboard');
    const assertion = expect(pending).rejects.toMatchObject({ code: 'TIMEOUT' });
    jest.advanceTimersByTime(100);
    await assertion;
    expect(jest.getTimerCount()).toBe(0);
  } finally { jest.useRealTimers(); }
});

test('requires an idempotency key and encodes client IDs in the integration contract', async () => {
  const request = jest.fn().mockResolvedValue({ id: 'job-1' });
  const services = createIntegrationService({ request });
  expect(() => services.loads.create({ period: '2026-11' })).toThrow('idempotencia');
  await services.loads.create({ clientIds: ['1'], period: '2026-11' }, 'unique-test-key');
  expect(request).toHaveBeenCalledWith('/loads', expect.objectContaining({ headers: { 'Idempotency-Key': 'unique-test-key' } }));
  await services.clients.setActive('client/1', false);
  expect(request).toHaveBeenLastCalledWith('/clients/client%2F1', expect.objectContaining({ body: { active: false } }));
});
