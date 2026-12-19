import { createApiClient } from './apiClient';
import { createIntegrationService } from './integrationService';

// Sesión real: la cookie HttpOnly la maneja el navegador; aquí solo vive el token CSRF en memoria.
let csrfToken = null;
let unauthorizedHandler = () => {};

export const setCsrfToken = token => { csrfToken = token || null; };
export const onUnauthorized = handler => { unauthorizedHandler = handler || (() => {}); };

export const api = createIntegrationService(createApiClient({
  getCsrfToken: () => csrfToken,
  onUnauthorized: () => unauthorizedHandler(),
}));

export const newKey = () => (window.crypto?.randomUUID?.() || `${Date.now()}-${Math.random().toString(16).slice(2)}`);
