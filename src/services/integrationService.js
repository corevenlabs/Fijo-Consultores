import { apiClient } from './apiClient';

const idPath = id => encodeURIComponent(String(id));

// Backend contract proposal. These methods are ready for HTTP calls but are not
// connected to the demo contexts until the real backend and auth are available.
export function createIntegrationService(client = apiClient) {
  return {
    auth: {
      session: options => client.request('/auth/session', options),
      signIn: (credentials, options) => client.request('/auth/login', { ...options, method: 'POST', body: credentials }),
      signOut: options => client.request('/auth/logout', { ...options, method: 'POST' }),
    },
    dashboard: {
      get: (period, options) => client.request('/dashboard', { ...options, query: { period } }),
    },
    clients: {
      list: (query, options) => client.request('/clients', { ...options, query }),
      create: (data, options) => client.request('/clients', { ...options, method: 'POST', body: data }),
      setActive: (id, active, options) => client.request(`/clients/${idPath(id)}`, { ...options, method: 'PATCH', body: { active } }),
      update: (id, data, options) => client.request(`/clients/${idPath(id)}`, { ...options, method: 'PATCH', body: data }),
      uploadRcv: (id, { period, purchases, sales }, options) => {
        const form = new FormData();
        form.append('period', period);
        if (purchases) form.append('compras', purchases);
        if (sales) form.append('ventas', sales);
        return client.request(`/clients/${idPath(id)}/rcv`, { ...options, method: 'POST', body: form });
      },
    },
    loads: {
      preview: (data, options) => client.request('/loads/preview', { ...options, method: 'POST', body: data }),
      create: (data, idempotencyKey, options) => {
        if (!idempotencyKey) throw new Error('Cada carga necesita una clave de idempotencia.');
        return client.request('/loads', { ...options, method: 'POST', body: data, headers: { ...options?.headers, 'Idempotency-Key': idempotencyKey } });
      },
      revert: (data, idempotencyKey, options) => client.request('/loads/revert', { ...options, method: 'POST', body: data, headers: { ...options?.headers, 'Idempotency-Key': idempotencyKey } }),
      get: (id, options) => client.request(`/loads/${idPath(id)}`, options),
      documents: (id, query, options) => client.request(`/loads/${idPath(id)}/documents`, { ...options, query }),
    },
    schedules: {
      list: options => client.request('/schedules', options),
      create: (data, options) => client.request('/schedules', { ...options, method: 'POST', body: data }),
      setEnabled: (id, enabled, options) => client.request(`/schedules/${idPath(id)}`, { ...options, method: 'PATCH', body: { enabled } }),
    },
    settings: {
      get: options => client.request('/settings', options),
      update: (data, options) => client.request('/settings', { ...options, method: 'PATCH', body: data }),
      setLaudus: (data, options) => client.request('/settings/laudus', { ...options, method: 'PUT', body: data }),
    },
    history: {
      list: (query, options) => client.request('/history', { ...options, query }),
    },
  };
}

export const integrationService = createIntegrationService();
