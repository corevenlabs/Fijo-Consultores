/* global globalThis */
import { integrationConfig } from '../config/integrations';

export class ApiError extends Error {
  constructor(message, { status = 0, code = 'REQUEST_FAILED', details = null } = {}) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

// Shared HTTP transport for future backend integration. It never stores credentials.
export function createApiClient({
  baseUrl = integrationConfig.apiBaseUrl,
  timeoutMs = integrationConfig.timeoutMs,
  fetchImpl = (...args) => globalThis.fetch(...args),
  getCsrfToken = () => null,
  onUnauthorized = () => {},
} = {}) {
  if (!baseUrl || (!/^https?:\/\//.test(baseUrl) && !/^\/(?!\/)/.test(baseUrl))) {
    throw new Error('La URL de la API debe ser absoluta HTTP(S) o una ruta como /api.');
  }
  const base = baseUrl.replace(/\/+$/, '');

  return {
    async request(path, { method = 'GET', body, query, signal, headers = {} } = {}) {
      if (!/^\/(?!\/)/.test(path)) throw new Error('La ruta de la API debe comenzar con /.');
      const parameters = new URLSearchParams();
      Object.entries(query || {}).forEach(([key, value]) => {
        if (value !== undefined && value !== null && value !== '') parameters.set(key, String(value));
      });
      const encodedQuery = parameters.toString();
      const suffix = encodedQuery ? `?${encodedQuery}` : '';
      const controller = new AbortController();
      let timedOut = false;
      const cancel = () => controller.abort();
      if (signal?.aborted) cancel();
      signal?.addEventListener('abort', cancel, { once: true });
      const timer = setTimeout(() => { timedOut = true; controller.abort(); }, timeoutMs);
      try {
        const csrf = getCsrfToken();
        const isForm = typeof FormData !== 'undefined' && body instanceof FormData;
        const response = await fetchImpl(`${base}${path}${suffix}`, {
          method,
          credentials: 'include',
          signal: controller.signal,
          headers: {
            Accept: 'application/json',
            ...(body !== undefined && !isForm ? { 'Content-Type': 'application/json' } : {}),
            ...(csrf && !['GET', 'HEAD'].includes(method.toUpperCase()) ? { 'X-CSRF-Token': csrf } : {}),
            ...headers,
          },
          ...(body !== undefined ? { body: isForm ? body : JSON.stringify(body) } : {}),
        });
        const text = response.status === 204 ? '' : await response.text();
        let payload = null;
        if (text) {
          try { payload = JSON.parse(text); } catch {
            throw new ApiError('La API devolvió una respuesta no válida.', { status: response.status, code: 'INVALID_RESPONSE' });
          }
        }
        if (!response.ok) {
          if (response.status === 401) onUnauthorized();
          throw new ApiError(payload?.message || 'No pudimos completar la solicitud.', {
            status: response.status,
            code: payload?.code || 'HTTP_ERROR',
            details: payload?.errors || null,
          });
        }
        return payload;
      } catch (error) {
        if (error instanceof ApiError) throw error;
        if (controller.signal.aborted) {
          throw new ApiError(timedOut ? 'La API tardó demasiado en responder.' : 'Solicitud cancelada.', {
            code: timedOut ? 'TIMEOUT' : 'ABORTED',
          });
        }
        throw new ApiError('No pudimos conectar con la API.', { code: 'NETWORK_ERROR' });
      } finally {
        clearTimeout(timer);
        signal?.removeEventListener('abort', cancel);
      }
    },
  };
}

export const apiClient = createApiClient();
